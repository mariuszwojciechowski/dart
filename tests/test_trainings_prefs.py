"""T13c — preferencje trasy gracza w treningach X01 solo i checkout.
Testy akceptacyjne z karty T13c: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
from sqlalchemy import select

from app.models import Dart
from conftest import register
from test_trainings_api import _dart, _new

X01 = {"start_score": 101, "out_mode": "straight"}


def _set_prefs(client, order):
    pid = client.get("/api/players").json()[0]["id"]
    body = {"order": order, "doubles": [], "show_route": True}
    assert client.put(f"/api/players/{pid}/prefs", json=body).status_code == 200


def _three_darts(client, tid):
    for seq, (seg, ring) in enumerate([(1, "S"), (20, "S"), (20, "S")], 1):
        body = _dart(client, tid, seg, ring, seq=seq).json()
    return body


def test_nine_dart_player_gets_t20_target_and_stored_target(client):
    register(client)
    _set_prefs(client, ["nine_dart"])
    session = client.post("/api/trainings", json=_start_body(client, X01)).json()
    body = _three_darts(client, session["id"])
    assert body["target"] == {"seg": 20, "ring": "T"}
    _dart(client, session["id"], 20, "T", seq=4)
    db = client.session_factory()
    row = db.scalars(select(Dart).where(Dart.training_id == session["id"], Dart.client_seq == 4)).one()
    db.close()
    assert (row.target_seg, row.target_ring) == (20, "T")


def test_player_without_prefs_gets_s20_target(client):
    register(client)
    session = client.post("/api/trainings", json=_start_body(client, X01)).json()
    assert _three_darts(client, session["id"])["target"] == {"seg": 20, "ring": "S"}


def test_prefs_change_applies_to_next_target(client):
    register(client)
    session = client.post("/api/trainings", json=_start_body(client, X01)).json()
    assert _three_darts(client, session["id"])["target"] == {"seg": 20, "ring": "S"}
    _set_prefs(client, ["nine_dart"])
    assert client.get(f"/api/trainings/{session['id']}").json()["target"] == {"seg": 20, "ring": "T"}


def test_prefs_do_not_change_around_clock_targets(client):
    register(client)

    def targets():
        session = client.post("/api/trainings", json=_start_body(client, {}, "around_clock")).json()
        seen = [session["target"]]
        for seq in range(1, 5):
            seen.append(_dart(client, session["id"], seq, "S", seq=seq).json()["target"])
        return seen

    plain = targets()
    _set_prefs(client, ["nine_dart", "bull_finish"])
    assert targets() == plain


def _start_body(client, config, game="x01_solo"):
    from uuid import uuid4
    pid = client.get("/api/players").json()[0]["id"]
    set_id = client.get(f"/api/players/{pid}/sets").json()[0]["id"]
    return {"client_id": str(uuid4()), "player_id": pid, "set_id": set_id, "game": game,
            "config": config}
