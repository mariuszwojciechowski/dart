"""T17.3 — API treningów: sesja, lotki z celem, cofnij, koniec.
Testy akceptacyjne z karty T17.3: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
from datetime import datetime
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.games import training
from app.games.training.base import Target
from app.models import Dart, DartSet, Player, TrainingSession, UsageDaily
from app.services import trainings
from conftest import register


def _player_and_set(client):
    players = client.get("/api/players").json()
    pid = players[0]["id"]
    return pid, client.get(f"/api/players/{pid}/sets").json()[0]["id"]


def _start(client, game="around_clock", config=None, **extra):
    pid, set_id = _player_and_set(client)
    body = {"client_id": str(uuid4()), "player_id": pid, "set_id": set_id,
            "game": game, "config": config if config is not None else {}}
    body.update(extra)
    return client.post("/api/trainings", json=body)


def _dart(client, tid, seg, ring="S", seq=1):
    return client.post(f"/api/trainings/{tid}/darts",
                       json={"seg": seg, "ring": ring, "client_seq": seq, "input_mode": "keys"})


def _undo(client, tid, seq):
    return client.post(f"/api/trainings/{tid}/undo", json={"client_seq": seq})


def _end(client, tid, seq):
    return client.post(f"/api/trainings/{tid}/end", json={"client_seq": seq})


def _new(client, game="around_clock", config=None):
    register(client)
    response = _start(client, game, config)
    assert response.status_code == 201, response.text
    return response.json()


def _db_darts(client, tid):
    db = client.session_factory()
    try:
        return list(db.scalars(select(Dart).where(Dart.training_id == tid).order_by(Dart.id)))
    finally:
        db.close()


def _usage(client):
    db = client.session_factory()
    try:
        return {row.event: row.count for row in db.scalars(select(UsageDaily))}
    finally:
        db.close()


# --- start i idempotencja -----------------------------------------------------

def test_requires_login(client):
    assert client.post("/api/trainings", json={}).status_code == 401
    assert client.get("/api/trainings").status_code == 401
    assert client.get("/api/trainings/1").status_code == 401


def test_start_target_practice_returns_target_and_progress(client):
    session = _new(client, "target_practice", {"preset": "t20"})
    assert session["target"] == {"seg": 20, "ring": "T"}
    assert session["progress"]["darts"] == 0
    assert session["status"] == "in_progress" and session["last_client_seq"] == 0
    assert session["set"]["name"] == "Domyślny" and session["player"]["nick"] == "Ala"


def test_start_is_idempotent(client):
    register(client)
    client_id = str(uuid4())
    first = _start(client, client_id=client_id)
    again = _start(client, client_id=client_id, game="scoring")
    assert first.status_code == 201 and again.status_code == 200
    assert again.json()["duplicate"] is True and again.json()["id"] == first.json()["id"]
    assert _usage(client).get("training_started") == 1


def test_start_rejects_unknown_game_and_bad_config(client):
    register(client)
    for game, config in (("cricket", {}), ("around_clock", {"mode": "bad"})):
        response = _start(client, game, config)
        assert response.status_code == 422 and response.json()["error"] == "bad_config"


def test_start_rejects_foreign_or_archived_set(client):
    register(client)
    pid, own_set = _player_and_set(client)
    guest = client.post("/api/players", json={"nick": "Tomek"}).json()
    guest_set = client.get(f"/api/players/{guest['id']}/sets").json()[0]["id"]
    response = _start(client, set_id=guest_set)
    assert response.status_code == 422 and response.json()["error"] == "bad_set"
    other = client.post(f"/api/players/{pid}/sets", json={"name": "Barowe"}).json()
    assert client.patch(f"/api/sets/{own_set}", json={"archived": True}).status_code == 200
    response = _start(client, set_id=own_set)
    assert response.status_code == 422 and response.json()["error"] == "bad_set"
    assert _start(client, set_id=other["id"]).status_code == 201


def test_start_rejects_deleted_player(client):
    register(client)
    guest = client.post("/api/players", json={"nick": "Tomek"}).json()
    guest_set = client.get(f"/api/players/{guest['id']}/sets").json()[0]["id"]
    db = client.session_factory()
    db.get(Player, guest["id"]).deleted_at = datetime(2027, 1, 1)
    db.commit(); db.close()
    response = _start(client, player_id=guest["id"], set_id=guest_set)
    assert response.status_code == 422 and response.json()["error"] == "bad_players"


def test_start_rejects_bad_client_id(client):
    register(client)
    assert _start(client, client_id="nie-uuid").status_code == 422


# --- lotki ---------------------------------------------------------------------

def test_dart_moves_target_and_stores_target_and_training_id(client):
    session = _new(client)
    assert session["target"] == {"seg": 1, "ring": "ANY"}
    after = _dart(client, session["id"], 1).json()
    assert after["target"] == {"seg": 2, "ring": "ANY"} and after["last_client_seq"] == 1
    assert after["darts"][-1]["target_seg"] == 1 and after["darts"][-1]["target_ring"] == "ANY"
    row = _db_darts(client, session["id"])[0]
    assert (row.target_seg, row.target_ring, row.training_id, row.leg_id) == (1, "ANY", session["id"], None)
    assert (row.visit_no, row.dart_no, row.seat, row.is_bust, row.points) == (1, 1, None, False, 1)
    assert row.target_inferred is False and row.remaining_before is None


def test_same_dart_same_seq_is_duplicate_and_other_field_conflicts(client):
    session = _new(client)
    _dart(client, session["id"], 1)
    again = _dart(client, session["id"], 1)
    assert again.status_code == 200 and again.json()["duplicate"] is True
    assert len(_db_darts(client, session["id"])) == 1
    conflict = _dart(client, session["id"], 5)
    assert conflict.status_code == 409 and conflict.json()["error"] == "seq_conflict"
    assert len(_db_darts(client, session["id"])) == 1


def test_seq_gap_reports_expected(client):
    session = _new(client)
    response = _dart(client, session["id"], 1, seq=3)
    assert response.status_code == 409
    assert response.json()["error"] == "seq_gap" and response.json()["expected"] == 1


def test_scoring_finishes_after_visits_and_closes(client):
    session = _new(client, "scoring", {"visits": 1})
    for seq, (seg, ring) in enumerate([(20, "T"), (5, "S"), (1, "D")], 1):
        response = _dart(client, session["id"], seg, ring, seq=seq)
    body = response.json()
    assert body["status"] == "finished" and body["summary"]["total"] == 60 + 5 + 2
    assert _usage(client).get("training_finished") == 1
    retry = _dart(client, session["id"], 1, "D", seq=3)
    assert retry.status_code == 200 and retry.json()["duplicate"] is True
    closed = _dart(client, session["id"], 1, "S", seq=4)
    assert closed.status_code == 409 and closed.json()["error"] == "closed"
    assert [row.visit_no for row in _db_darts(client, session["id"])] == [1, 1, 1]


def test_x01_solo_records_remaining_and_inferred_target(client):
    session = _new(client, "x01_solo", {"start_score": 101})
    _dart(client, session["id"], 20, "T")
    row = _db_darts(client, session["id"])[0]
    assert row.remaining_before == 101 and row.target_inferred is True
    assert row.target_seg is not None


def test_checkout_121_target_comes_from_route(client):
    session = _new(client, "checkout", {"mode": "121"})
    assert session["config"]["darts"] == 9
    assert session["target"] is not None and session["progress"]["current_number"] == 121
    _dart(client, session["id"], 25, "D")
    row = _db_darts(client, session["id"])[0]
    assert row.remaining_before == 121 and row.target_inferred is True


@pytest.mark.parametrize("seg,ring", [(20, "X"), (21, "S")])
def test_invalid_dart_is_rejected(client, seg, ring):
    session = _new(client)
    response = _dart(client, session["id"], seg, ring)
    assert response.status_code == 422 and response.json()["error"] == "bad_dart"
    assert _db_darts(client, session["id"]) == []


def test_unknown_training_is_404(client):
    register(client)
    assert client.get("/api/trainings/999").status_code == 404
    assert _dart(client, 999, 1).status_code == 404


def test_race_on_same_client_seq_stores_one_dart(client):
    session = _new(client)
    first, second = client.session_factory(), client.session_factory()
    a, b = first.get(TrainingSession, session["id"]), second.get(TrainingSession, session["id"])
    assert trainings.add_dart(first, a, seg=1, ring="S", client_seq=1, input_mode="keys", user_id=1)[0] is False
    first.commit()
    assert trainings.add_dart(second, b, seg=1, ring="S", client_seq=1, input_mode="keys", user_id=1)[0] is True
    second.commit()
    assert len(_db_darts(client, session["id"])) == 1


# --- cofnij i koniec -------------------------------------------------------------

def test_undo_removes_last_dart_and_restores_target(client):
    session = _new(client)
    _dart(client, session["id"], 1, seq=1)
    _dart(client, session["id"], 2, seq=2)
    undone = _undo(client, session["id"], 3).json()
    assert len(_db_darts(client, session["id"])) == 1
    assert undone["target"] == {"seg": 2, "ring": "ANY"}
    repeated = _undo(client, session["id"], 3)
    assert repeated.json()["duplicate"] is True and len(_db_darts(client, session["id"])) == 1


def test_undo_reopens_finished_training(client):
    session = _new(client, "scoring", {"visits": 1})
    for seq in (1, 2, 3):
        _dart(client, session["id"], 20, "S", seq=seq)
    body = _undo(client, session["id"], 4).json()
    assert body["status"] == "in_progress" and body["summary"] is None
    db = client.session_factory()
    assert db.get(TrainingSession, session["id"]).finished_at is None
    db.close()
    assert len(_db_darts(client, session["id"])) == 2


def test_undo_without_darts_is_rejected(client):
    session = _new(client)
    response = _undo(client, session["id"], 1)
    assert response.status_code == 409 and response.json()["error"] == "nothing_to_undo"


def test_end_abandons_with_summary_and_closes(client):
    session = _new(client, "scoring", {"visits": 5})
    for seq in range(1, 6):
        _dart(client, session["id"], 20, "S", seq=seq)
    body = _end(client, session["id"], 6).json()
    assert body["status"] == "abandoned" and body["summary"]["darts"] == 5
    for response in (_dart(client, session["id"], 1, seq=7), _undo(client, session["id"], 7),
                     _end(client, session["id"], 7)):
        assert response.status_code == 409 and response.json()["error"] == "closed"


def test_list_contains_only_in_progress(client):
    register(client)
    running = _start(client).json()
    finished = _start(client, "scoring", {"visits": 1}).json()
    for seq in (1, 2, 3):
        _dart(client, finished["id"], 1, seq=seq)
    abandoned = _start(client).json()
    _end(client, abandoned["id"], 1)
    rows = client.get("/api/trainings?status=in_progress").json()
    assert [row["id"] for row in rows] == [running["id"]]
    assert set(rows[0]) == {"id", "game", "player", "darts", "started_at"}
    assert client.get("/api/trainings?status=finished").status_code == 422


def test_targets_come_from_the_stored_seed(client):
    session = _new(client, "target_practice", {"preset": "d_random"})
    seen = []
    for seq in range(1, 7):
        seen.append(_dart(client, session["id"], 20, "D", seq=seq).json()["target"])
    db = client.session_factory()
    row = db.get(TrainingSession, session["id"])
    state = training.replay("target_practice", {"preset": "d_random"}, row.seed, [])
    expected = []
    from app.games.x01 import Dart as EngineDart
    for _ in range(6):
        state = training.GAMES["target_practice"].apply(state, EngineDart(20, "D"))
        target = training.GAMES["target_practice"].next_target(state)
        expected.append({"seg": target.seg, "ring": target.ring})
    db.close()
    assert seen == expected
    assert client.get(f"/api/trainings/{session['id']}").json()["target"] == expected[-1]


def test_usage_events_are_counted_and_errors_count_nothing(client):
    session = _new(client, "scoring", {"visits": 1})
    _dart(client, session["id"], 20, seq=1)
    _dart(client, session["id"], 20, seq=1)          # powtórka
    _undo(client, session["id"], 2)
    _dart(client, session["id"], 20, seq=3)
    _dart(client, session["id"], 20, seq=4)
    _dart(client, session["id"], 20, seq=5)          # kończy trening
    before = _usage(client)
    assert _dart(client, session["id"], 20, seq=9).status_code == 409
    assert _dart(client, session["id"], 21, seq=6).status_code in (409, 422)
    assert _usage(client) == before
    other = _start(client).json()
    _end(client, other["id"], 1)
    counts = _usage(client)
    assert counts["training_started"] == 2 and counts["training_dart"] == 4
    assert counts["training_dart_retry"] == 1 and counts["training_dart_undone"] == 1
    assert counts["training_finished"] == 1 and counts["training_abandoned"] == 1
