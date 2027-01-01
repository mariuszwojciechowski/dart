"""T20 — wpis lotki z tarczy: trasy, preferencja `input`, zdarzenie, skrypt w HTML.
Walidację x/y sprawdza T20a (`test_board_input_service`); tu trasy i UI."""
import json
import re
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select

from app.models import Dart, UsageDaily
from conftest import register

CASES = json.loads((Path(__file__).parent / "board_cases.json").read_text())
T20 = next(c for c in CASES if (c["seg"], c["ring"]) == (20, "T"))


def _setup(client):
    register(client)
    ala = client.get("/api/players").json()[0]["id"]
    bob = client.post("/api/players", json={"nick": "Bartek"}).json()["id"]
    return ala, bob


def _match(client, ala, bob):
    body = {"client_id": str(uuid4()), "rules": {"start_score": 501},
            "players": [{"player_id": pid, "set_id": client.get(f"/api/players/{pid}/sets").json()[0]["id"]}
                        for pid in (ala, bob)]}
    return client.post("/api/matches", json=body).json()["id"]


def _training(client, ala):
    body = {"client_id": str(uuid4()), "player_id": ala,
            "set_id": client.get(f"/api/players/{ala}/sets").json()[0]["id"],
            "game": "target_practice", "config": {"target": "T20", "darts": 3}}
    r = client.post("/api/trainings", json=body)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _board(seg, ring, seq=1, case=T20):
    return {"seg": seg, "ring": ring, "client_seq": seq, "input_mode": "board",
            "x_mm": case["x"], "y_mm": case["y"]}


def _count(client, event):
    db = client.session_factory()
    try:
        return db.scalar(select(UsageDaily.count).where(UsageDaily.event == event)) or 0
    finally:
        db.close()


def test_1_match_dart_from_board_stores_xy(client):
    ala, bob = _setup(client)
    mid = _match(client, ala, bob)
    r = client.post(f"/api/matches/{mid}/darts", json=_board(20, "T"))
    assert r.status_code == 200, r.text
    db = client.session_factory()
    dart = db.scalar(select(Dart))
    assert (dart.x_mm, dart.y_mm) == (T20["x"], T20["y"]) and dart.input_mode == "board"
    db.close()


def test_2_field_not_matching_xy_is_422(client):
    ala, bob = _setup(client)
    mid = _match(client, ala, bob)
    r = client.post(f"/api/matches/{mid}/darts", json=_board(1, "S"))
    assert r.status_code == 422 and r.json()["error"] == "bad_dart"


def test_3_training_dart_from_board_stores_xy(client):
    ala, _ = _setup(client)
    tid = _training(client, ala)
    r = client.post(f"/api/trainings/{tid}/darts", json=_board(20, "T"))
    assert r.status_code == 200, r.text
    db = client.session_factory()
    dart = db.scalar(select(Dart))
    assert (dart.x_mm, dart.y_mm) == (T20["x"], T20["y"])
    db.close()


def test_4_prefs_input_board_is_saved(client):
    ala, _ = _setup(client)
    r = client.put(f"/api/players/{ala}/prefs",
                   json={"order": [], "doubles": [], "show_route": True, "input": "board"})
    assert r.status_code == 200, r.text
    me = next(p for p in client.get("/api/players").json() if p["id"] == ala)
    assert me["prefs"]["input"] == "board"


def test_5_prefs_bad_input_is_422(client):
    ala, _ = _setup(client)
    r = client.put(f"/api/players/{ala}/prefs",
                   json={"order": [], "doubles": [], "show_route": True, "input": "mouse"})
    assert r.status_code == 422 and r.json()["error"] == "bad_prefs"


def test_6_board_dart_bumps_dart_board(client):
    ala, bob = _setup(client)
    mid = _match(client, ala, bob)
    client.post(f"/api/matches/{mid}/darts", json=_board(20, "T"))
    tid = _training(client, ala)
    client.post(f"/api/trainings/{tid}/darts", json=_board(20, "T"))
    client.post(f"/api/trainings/{tid}/darts", json={"seg": 20, "ring": "T", "client_seq": 2})   # klawiatura: bez zdarzenia
    client.post(f"/api/matches/{mid}/darts", json=_board(1, "S", seq=2))                         # błąd: bez zdarzenia
    assert _count(client, "dart_board") == 2


def test_7_html_loads_board_script_before_main_script(client):
    register(client)
    html = client.get("/").text
    tag = html.index('<script src="/static/board.js">')
    assert tag < html.index("const mg = ") and "DartBoard.fieldAt" in html
