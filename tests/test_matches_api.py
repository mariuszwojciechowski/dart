"""T14.1 — start meczu, wpis lotek, stan i idempotencja."""
from uuid import uuid4

from sqlalchemy import func, select

from app.models import Dart, Leg, LegPlace, LegPlayerSet, Match, MatchPlayer, UsageDaily
from conftest import login, register


def _start(client, *, players=None, rules=None, client_id=None):
    client_id = client_id or str(uuid4())
    players = players or client.get("/api/players").json()
    selected = [{"player_id": row["id"],
                 "set_id": client.get(f"/api/players/{row['id']}/sets").json()[0]["id"]}
                for row in players]
    response = client.post("/api/matches", json={"client_id": client_id,
                                                   "players": selected, "rules": rules or {}})
    return response, selected


def _two_players(client):
    register(client)
    client.post("/api/players", json={"nick": "Tomek"})
    return client.get("/api/players").json()


def _dart(client, match_id, seg, ring="T", seq=1, **extra):
    return client.post(f"/api/matches/{match_id}/darts",
                       json={"seg": seg, "ring": ring, "client_seq": seq, **extra})


def test_match_api_requires_login(client):
    assert client.post("/api/matches", json={}).status_code == 401
    assert client.get("/api/matches/1").status_code == 401


def test_start_is_idempotent_and_returns_route_state(client):
    players = _two_players(client)
    response, _selected = _start(client, players=players)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "in_progress"
    assert body["state"]["scores"] == [501, 501] and body["state"]["active_seat"] == 0
    assert body["route"]["visits"][0]["darts"] == [
        {"seg": 20, "ring": "T"}, {"seg": 20, "ring": "T"}, {"seg": 20, "ring": "T"}]
    assert body["route"]["darts_left"] == 9
    again = client.post("/api/matches", json={"client_id": body["client_id"],
        "players": [{"player_id": 0, "set_id": 0}], "rules": {"start_score": 100}})
    assert again.status_code == 200 and again.json()["id"] == body["id"]
    assert again.json()["duplicate"] is True
    db = client.session_factory()
    assert db.scalar(select(func.count()).select_from(Match)) == 1
    assert db.scalar(select(UsageDaily.count).where(UsageDaily.event == "match_started")) == 1
    db.close()


def test_start_rejects_player_and_set_errors(client):
    players = _two_players(client)
    p1, p2 = players[:2]
    set1 = client.get(f"/api/players/{p1['id']}/sets").json()[0]["id"]
    set2 = client.get(f"/api/players/{p2['id']}/sets").json()[0]["id"]
    invalid = [
        [{"player_id": p1["id"], "set_id": set1}],
        [{"player_id": p1["id"], "set_id": set1}, {"player_id": p1["id"], "set_id": set1}],
        [{"player_id": p1["id"], "set_id": set1}, {"player_id": 9999, "set_id": set2}],
    ]
    for selected in invalid:
        response = client.post("/api/matches", json={"client_id": str(uuid4()), "players": selected})
        assert response.status_code == 422 and response.json()["error"] == "bad_players"
    wrong_set = client.post("/api/matches", json={"client_id": str(uuid4()), "players": [
        {"player_id": p1["id"], "set_id": set2}, {"player_id": p2["id"], "set_id": set2}]})
    assert wrong_set.status_code == 422 and wrong_set.json()["error"] == "bad_set"
    client.post(f"/api/players/{p2['id']}/sets", json={"name": "Drugi"})
    client.patch(f"/api/sets/{set2}", json={"archived": True})
    archived = client.post("/api/matches", json={"client_id": str(uuid4()), "players": [
        {"player_id": p1["id"], "set_id": set1}, {"player_id": p2["id"], "set_id": set2}]})
    assert archived.status_code == 422 and archived.json()["error"] == "bad_set"


def test_start_rejects_bad_rules(client):
    players = _two_players(client)
    for rules in ({"start_score": 100}, {"start_score": 1002}, {"in_mode": "x"},
                  {"leg_end": "placements"}, {"legs_best_of": 0}, {"legs_best_of": 2},
                  {"legs_best_of": 13}, {"sets_to_win": 0}, {"sets_to_win": 10}):
        response, _ = _start(client, players=players, rules=rules)
        assert response.status_code == 422 and response.json()["error"] == "bad_rules", rules


def test_dart_stores_annotation_target_and_entry_user(client):
    players = _two_players(client)
    started, selected = _start(client, players=players, rules={"start_score": 101})
    body = _dart(client, started.json()["id"], 20, seq=1).json()
    assert body["state"]["scores"] == [41, 101]
    db = client.session_factory()
    row = db.scalar(select(Dart))
    assert (row.player_id, row.seat, row.set_id, row.visit_no, row.dart_no,
            row.remaining_before, row.points, row.target_seg, row.target_ring,
            row.target_inferred, row.entered_by_user_id) == (
                selected[0]["player_id"], 0, selected[0]["set_id"], 1, 1, 101,
                60, 20, "T", True, 1)
    db.close()


def test_client_seq_duplicate_conflict_and_gap(client):
    players = _two_players(client)
    started, _ = _start(client, players=players)
    mid = started.json()["id"]
    first = _dart(client, mid, 20, seq=1)
    assert first.status_code == 200
    again = _dart(client, mid, 20, seq=1)
    assert again.status_code == 200 and again.json()["duplicate"]
    conflict = _dart(client, mid, 5, ring="S", seq=1)
    assert conflict.status_code == 409 and conflict.json()["error"] == "seq_conflict"
    gap = _dart(client, mid, 1, ring="S", seq=3)
    assert gap.status_code == 409 and gap.json()["expected"] == 2
    db = client.session_factory()
    assert db.scalar(select(func.count()).select_from(Dart)) == 1
    assert db.scalar(select(UsageDaily.count).where(UsageDaily.event == "dart_retry")) == 1
    db.close()


def test_bust_retroactively_zeros_whole_visit(client):
    players = _two_players(client)
    started, _ = _start(client, players=players, rules={"start_score": 101})
    mid = started.json()["id"]
    _dart(client, mid, 20, seq=1)
    result = _dart(client, mid, 20, seq=2).json()
    assert result["state"]["scores"] == [101, 101] and result["state"]["active_seat"] == 1
    db = client.session_factory()
    rows = list(db.scalars(select(Dart).order_by(Dart.id)))
    assert [(row.points, row.is_bust) for row in rows] == [(0, True), (0, True)]
    db.close()


def test_checkout_finishes_match_and_locks_more_darts(client):
    players = _two_players(client)
    started, _ = _start(client, players=players, rules={"start_score": 101})
    mid = started.json()["id"]
    _dart(client, mid, 20, seq=1)
    _dart(client, mid, 1, ring="S", seq=2)
    result = _dart(client, mid, 20, ring="D", seq=3)
    assert result.json()["status"] == "finished"
    assert _dart(client, mid, 1, ring="S", seq=4).status_code == 409
    db = client.session_factory()
    leg = db.scalar(select(Leg))
    assert leg.winner_player_id == players[0]["id"] and leg.finished_at is not None
    assert db.scalar(select(UsageDaily.count).where(UsageDaily.event == "match_finished")) == 1
    db.close()


def test_next_leg_copies_sets_and_rotates_starter(client):
    players = _two_players(client)
    started, selected = _start(client, players=players,
                               rules={"start_score": 101, "legs_best_of": 3})
    mid = started.json()["id"]
    for seq, (seg, ring) in enumerate(((20, "T"), (1, "S"), (20, "D")), 1):
        _dart(client, mid, seg, ring=ring, seq=seq)
    db = client.session_factory()
    legs = list(db.scalars(select(Leg).order_by(Leg.id)))
    assert len(legs) == 2 and legs[1].starter_player_id == players[1]["id"]
    sets = list(db.scalars(select(LegPlayerSet).where(LegPlayerSet.leg_id == legs[1].id)
                           .order_by(LegPlayerSet.seat)))
    assert [row.set_id for row in sets] == [item["set_id"] for item in selected]
    db.close()
    state = client.get(f"/api/matches/{mid}").json()
    assert state["state"]["leg_no"] == 2 and state["state"]["active_seat"] == 1
    assert state["leg_darts"] == []


def test_placements_create_leg_place_rows(client):
    players = _two_players(client)
    guest = client.post("/api/players", json={"nick": "Ola"}).json()
    players.append(guest)
    started, _ = _start(client, players=players,
                        rules={"start_score": 101, "leg_end": "placements"})
    mid = started.json()["id"]
    seq = 1
    for _seat in range(2):
        for seg, ring in ((20, "T"), (1, "S"), (20, "D")):
            _dart(client, mid, seg, ring=ring, seq=seq); seq += 1
    db = client.session_factory()
    leg = db.scalar(select(Leg))
    places = list(db.scalars(select(LegPlace).where(LegPlace.leg_id == leg.id).order_by(LegPlace.seat)))
    assert [(row.seat, row.place) for row in places] == [(0, 1), (1, 2), (2, 3)]
    db.close()


def test_another_account_can_enter_darts(client):
    players = _two_players(client)
    started, _ = _start(client, players=players)
    mid = started.json()["id"]
    client.post("/logout")
    register(client, email="ola@example.com", nick="Ola")
    assert _dart(client, mid, 20, seq=1).status_code == 200
    db = client.session_factory()
    assert db.scalar(select(Dart.entered_by_user_id)) == 2
    db.close()


def test_invalid_dart_and_missing_match(client):
    players = _two_players(client)
    started, _ = _start(client, players=players)
    mid = started.json()["id"]
    for body in ({"seg": 25, "ring": "T", "client_seq": 1},
                 {"seg": 21, "ring": "S", "client_seq": 1},
                 {"seg": 1, "ring": "MISS", "client_seq": 1},
                 {"seg": 1, "ring": "S", "client_seq": 1, "x_mm": 3}):
        response = client.post(f"/api/matches/{mid}/darts", json=body)
        assert response.status_code == 422
    missing = client.get("/api/matches/999")
    assert missing.status_code == 404 and missing.json()["error"] == "not_found"


# --- T14.2: korekty (cofnij, poprawka, zestaw między legami, przerwanie, wznowienie, podsumowanie) ---

R101 = {"start_score": 101}
CHECKOUT_101 = ((20, "T"), (1, "S"), (20, "D"))


def _post(client, mid, path, **body):
    return client.post(f"/api/matches/{mid}/{path}", json=body)


def _undo(client, mid, seq, **extra):
    return _post(client, mid, "undo", client_seq=seq, **extra)


def _patch(client, mid, dart_id, seg, ring, seq):
    return client.patch(f"/api/matches/{mid}/darts/{dart_id}",
                        json={"seg": seg, "ring": ring, "client_seq": seq})


def _put_set(client, mid, seat, set_id, seq):
    return client.put(f"/api/matches/{mid}/seats/{seat}/set",
                      json={"set_id": set_id, "client_seq": seq})


def _throw(client, mid, darts, first_seq=1):
    for offset, (seg, ring) in enumerate(darts):
        response = _dart(client, mid, seg, ring=ring, seq=first_seq + offset)
        assert response.status_code == 200, response.json()
    return response


def _match(client, rules=None, extra_players=0):
    players = _two_players(client)
    for index in range(extra_players):
        players.append(client.post("/api/players", json={"nick": f"Gosc{index}"}).json())
    started, selected = _start(client, players=players, rules=rules)
    return started.json()["id"], players, selected


def test_undo_removes_last_dart_and_is_idempotent(client):
    mid, _players, _sel = _match(client)
    _dart(client, mid, 20, seq=1)
    undone = _undo(client, mid, 2)
    assert undone.status_code == 200
    body = undone.json()
    assert body["leg_darts"] == [] and body["state"]["scores"] == [501, 501]
    assert body["last_client_seq"] == 2
    again = _undo(client, mid, 2)
    assert again.status_code == 200 and again.json()["duplicate"] is True
    assert again.json()["state"]["scores"] == [501, 501]
    db = client.session_factory()
    assert db.scalar(select(func.count()).select_from(Dart)) == 0
    db.close()


def test_undo_without_darts_is_rejected(client):
    mid, _players, _sel = _match(client)
    response = _undo(client, mid, 1)
    assert response.status_code == 409 and response.json()["error"] == "nothing_to_undo"


def test_undo_of_bust_restores_first_dart(client):
    mid, _players, _sel = _match(client, R101)
    _throw(client, mid, [(20, "T"), (20, "T")])
    body = _undo(client, mid, 3).json()
    assert body["state"]["scores"] == [41, 101] and body["state"]["active_seat"] == 0
    db = client.session_factory()
    row = db.scalar(select(Dart))
    assert (row.is_bust, row.points) == (False, 60)
    db.close()


def test_undo_of_leg_ending_dart_needs_unlock(client):
    mid, _players, _sel = _match(client, {**R101, "legs_best_of": 3})
    _throw(client, mid, CHECKOUT_101)
    locked = _undo(client, mid, 4)
    assert locked.status_code == 409 and locked.json()["error"] == "leg_locked"
    db = client.session_factory()
    assert db.scalar(select(func.count()).select_from(Leg)) == 2
    db.close()
    opened = _undo(client, mid, 4, unlock=True)
    assert opened.status_code == 200
    body = opened.json()
    assert len(body["leg_darts"]) == 2
    assert body["state"]["leg_no"] == 1 and body["state"]["active_seat"] == 0
    db = client.session_factory()
    leg = db.scalar(select(Leg))
    assert db.scalar(select(func.count()).select_from(Leg)) == 1
    assert leg.winner_player_id is None and leg.finished_at is None
    assert db.scalar(select(UsageDaily.count).where(UsageDaily.event == "leg_unlocked")) == 1
    assert db.scalar(select(UsageDaily.count).where(UsageDaily.event == "dart_undone")) == 1
    db.close()


def test_unlock_reopens_finished_match(client):
    mid, players, _sel = _match(client, R101)
    assert _throw(client, mid, CHECKOUT_101).json()["status"] == "finished"
    body = _undo(client, mid, 4, unlock=True).json()
    assert body["status"] == "in_progress"
    db = client.session_factory()
    match = db.get(Match, mid)
    assert match.winner_player_id is None and match.finished_at is None
    db.close()
    assert _dart(client, mid, 20, ring="D", seq=5).status_code == 200


def test_correction_recomputes_dart_and_keeps_target(client):
    mid, _players, _sel = _match(client)
    dart_id = _dart(client, mid, 20, seq=1).json()["leg_darts"][0]["id"]
    body = _patch(client, mid, dart_id, 20, "S", 2).json()
    assert body["state"]["scores"] == [481, 501]
    assert body["leg_darts"][0]["points"] == 20
    db = client.session_factory()
    row = db.scalar(select(Dart))
    assert (row.remaining_before, row.target_seg, row.target_ring) == (501, 20, "T")
    assert db.scalar(select(UsageDaily.count).where(UsageDaily.event == "dart_corrected")) == 1
    db.close()


def test_correction_of_finished_leg_is_locked(client):
    mid, _players, _sel = _match(client, {**R101, "legs_best_of": 3})
    _throw(client, mid, CHECKOUT_101)
    _dart(client, mid, 1, ring="S", seq=4)
    old = client.get(f"/api/matches/{mid}").json()
    db = client.session_factory()
    first_id = db.scalar(select(Dart.id).order_by(Dart.id))
    db.close()
    assert old["state"]["leg_no"] == 2
    response = _patch(client, mid, first_id, 19, "S", 5)
    assert response.status_code == 409 and response.json()["error"] == "leg_locked"


def test_correction_that_changes_visit_flow_is_a_conflict(client):
    mid, _players, _sel = _match(client, R101)
    _throw(client, mid, [(1, "S"), (1, "S"), (1, "S"), (1, "S")])
    ids = [row["id"] for row in client.get(f"/api/matches/{mid}").json()["leg_darts"]]
    first = _patch(client, mid, ids[0], 20, "T", 5)
    assert first.status_code == 200 and first.json()["state"]["scores"] == [39, 100]
    second = _patch(client, mid, ids[1], 20, "T", 6)
    assert second.status_code == 409 and second.json()["error"] == "patch_conflict"
    assert client.get(f"/api/matches/{mid}").json()["state"]["scores"] == [39, 100]


def test_correction_validates_dart_and_match(client):
    mid, _players, _sel = _match(client)
    dart_id = _dart(client, mid, 20, seq=1).json()["leg_darts"][0]["id"]
    bad = _patch(client, mid, dart_id, 25, "T", 2)
    assert bad.status_code == 422 and bad.json()["error"] == "bad_dart"
    assert _patch(client, mid, 9999, 20, "S", 2).status_code == 404


def test_set_can_change_before_first_dart_of_leg(client):
    mid, players, selected = _match(client)
    second = client.post(f"/api/players/{players[1]['id']}/sets", json={"name": "Drugi"}).json()
    response = _put_set(client, mid, 1, second["id"], 1)
    assert response.status_code == 200
    assert response.json()["players"][1]["set_id"] == second["id"]
    db = client.session_factory()
    assert db.scalar(select(UsageDaily.count).where(UsageDaily.event == "match_set_changed")) == 1
    db.close()


def test_set_change_is_blocked_after_first_dart(client):
    mid, players, _sel = _match(client)
    second = client.post(f"/api/players/{players[1]['id']}/sets", json={"name": "Drugi"}).json()
    _dart(client, mid, 20, seq=1)
    response = _put_set(client, mid, 1, second["id"], 2)
    assert response.status_code == 409 and response.json()["error"] == "leg_started"


def test_set_must_belong_to_the_seat_player(client):
    mid, players, selected = _match(client)
    response = _put_set(client, mid, 1, selected[0]["set_id"], 1)
    assert response.status_code == 422 and response.json()["error"] == "bad_set"
    assert _put_set(client, mid, 5, selected[0]["set_id"], 1).status_code == 404


def test_set_change_applies_to_next_leg_only(client):
    mid, players, selected = _match(client, {**R101, "legs_best_of": 3})
    second = client.post(f"/api/players/{players[1]['id']}/sets", json={"name": "Drugi"}).json()
    _throw(client, mid, CHECKOUT_101)
    assert _put_set(client, mid, 1, second["id"], 4).status_code == 200
    _dart(client, mid, 1, ring="S", seq=5)
    db = client.session_factory()
    assert db.scalar(select(Dart.set_id).order_by(Dart.id.desc())) == second["id"]
    legs = list(db.scalars(select(Leg).order_by(Leg.id)))
    old = db.get(LegPlayerSet, (legs[0].id, 1))
    assert old.set_id == selected[1]["set_id"]
    db.close()


def test_abandon_closes_match(client):
    mid, _players, _sel = _match(client)
    body = _post(client, mid, "abandon", client_seq=1).json()
    assert body["status"] == "abandoned"
    assert _dart(client, mid, 20, seq=2).status_code == 409
    assert _post(client, mid, "abandon", client_seq=1).json()["duplicate"] is True
    assert _post(client, mid, "abandon", client_seq=2).status_code == 409
    assert _undo(client, mid, 2).json()["error"] == "match_closed"
    db = client.session_factory()
    assert db.get(Match, mid).finished_at is not None
    assert db.scalar(select(UsageDaily.count).where(UsageDaily.event == "match_abandoned")) == 1
    db.close()


def test_list_of_matches_in_progress(client):
    first, players, _ = _match(client, R101)
    second = _start(client, players=players)[0].json()["id"]
    third = _start(client, players=players, rules=R101)[0].json()["id"]
    _throw(client, third, CHECKOUT_101)
    response = client.get("/api/matches?status=in_progress")
    assert response.status_code == 200
    items = response.json()
    assert [item["id"] for item in items] == [second, first]
    assert [row["nick"] for row in items[0]["players"]] == ["Ala", "Tomek"]
    assert items[0]["scores"] == [501, 501] and items[0]["legs_won"] == [0, 0]
    assert client.get("/api/matches?status=finished").status_code == 422


def test_second_account_resumes_with_last_client_seq(client):
    mid, _players, _sel = _match(client)
    _dart(client, mid, 20, seq=1)
    client.post("/logout")
    register(client, email="ola@example.com", nick="Ola")
    seq = client.get(f"/api/matches/{mid}").json()["last_client_seq"]
    assert _dart(client, mid, 20, seq=seq + 1).status_code == 200


def test_summary_of_finished_leg(client):
    mid, players, _sel = _match(client, R101)
    _throw(client, mid, CHECKOUT_101)
    body = client.get(f"/api/matches/{mid}/summary").json()
    assert body["status"] == "finished" and body["winner_player_id"] == players[0]["id"]
    ala, tomek = body["players"]
    assert (ala["place"], ala["legs_won"], ala["darts"], ala["avg3"], ala["best_visit"],
            ala["best_checkout"]) == (1, 1, 3, 101.0, 101, 101)
    assert (tomek["place"], tomek["darts"], tomek["avg3"], tomek["best_visit"],
            tomek["best_checkout"]) == (2, 0, 0, None, None)
    assert ala["nick"] == "Ala" and ala["seat"] == 0


def test_summary_ignores_bust_visits(client):
    mid, _players, _sel = _match(client, R101)
    _throw(client, mid, [(20, "T"), (20, "T")])
    ala = client.get(f"/api/matches/{mid}/summary").json()["players"][0]
    assert (ala["darts"], ala["avg3"], ala["best_visit"]) == (2, 0, None)
    assert client.get("/api/matches/999/summary").status_code == 404


def test_retry_of_match_ending_dart_is_a_duplicate(client):
    mid, _players, _sel = _match(client, R101)
    _throw(client, mid, CHECKOUT_101)
    again = _dart(client, mid, 20, ring="D", seq=3)
    assert again.status_code == 200 and again.json()["duplicate"] is True
    assert again.json()["status"] == "finished"
    assert _dart(client, mid, 1, ring="S", seq=4).json()["error"] == "match_closed"
    db = client.session_factory()
    assert db.scalar(select(func.count()).select_from(Dart)) == 3
    db.close()


# --- T15b.2: lotki bez sieci i rozbieżność licznika (testy z karty, nie zmieniaj) ---

def _usage_count(client, event):
    db = client.session_factory()
    try:
        return db.scalar(select(UsageDaily.count).where(UsageDaily.event == event)) or 0
    finally:
        db.close()


def _first_dart_row(client):
    db = client.session_factory()
    try:
        return db.scalar(select(Dart).order_by(Dart.id))
    finally:
        db.close()


def test_offline_dart_has_no_target(client):
    mid, _players, _sel = _match(client, R101)
    assert _dart(client, mid, 20, seq=1, offline=True).status_code == 200
    row = _first_dart_row(client)
    assert (row.target_seg, row.target_ring, row.target_inferred) == (None, None, False)
    assert _usage_count(client, "dart_offline") == 1


def test_online_dart_keeps_target_and_is_not_counted_offline(client):
    mid, _players, _sel = _match(client, R101)
    assert _dart(client, mid, 20, seq=1).status_code == 200
    row = _first_dart_row(client)
    assert (row.target_seg, row.target_ring, row.target_inferred) == (20, "T", True)
    assert _usage_count(client, "dart_offline") == 0


def _local(scores, **over):
    return {"scores": scores, "active_seat": 0, "set_no": 1, "leg_no": 1, "finished": False, **over}


def test_matching_local_state_is_not_a_mismatch(client):
    mid, _players, _sel = _match(client, R101)
    assert _dart(client, mid, 20, seq=1, local_state=_local([41, 101])).status_code == 200
    assert _usage_count(client, "offline_mismatch") == 0


def test_different_local_state_counts_mismatch_and_keeps_response(client):
    mid, _players, _sel = _match(client, R101)
    plain = _dart(client, mid, 20, seq=1)
    mid2, _p2, _s2 = _match(client, R101)
    body = _dart(client, mid2, 20, seq=1, local_state=_local([40, 101]))
    assert body.status_code == 200
    assert body.json()["state"] == plain.json()["state"]
    assert _usage_count(client, "offline_mismatch") == 1


def test_duplicate_ignores_offline_fields(client):
    mid, _players, _sel = _match(client, R101)
    assert _dart(client, mid, 20, seq=1).status_code == 200
    again = _dart(client, mid, 20, seq=1, offline=True, local_state=_local([0, 0]))
    assert again.status_code == 200 and again.json()["duplicate"] is True
    assert _usage_count(client, "dart_offline") == 0
    assert _usage_count(client, "offline_mismatch") == 0


def test_local_state_with_bad_shape_is_rejected(client):
    mid, _players, _sel = _match(client, R101)
    assert _dart(client, mid, 20, seq=1, local_state=_local("x")).status_code == 422
