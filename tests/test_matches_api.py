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
