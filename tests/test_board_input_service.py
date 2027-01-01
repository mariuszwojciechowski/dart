"""Testy akceptacyjne wpisu lotki z tarczy w serwisach i preferencji `input` (karta T20a).

Serwisy wołane wprost, współrzędne z `tests/board_cases.json`. Przypadek 9 (port JS)
sprawdza `node tests/js/x01_offline.test.mjs`."""
import json
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.models import Dart, Match, Player, TrainingSession
from app.services import matches, players, trainings
from conftest import register

CASES = json.loads((Path(__file__).parent / "board_cases.json").read_text())


def case(seg, ring):
    return next(c for c in CASES if (c["seg"], c["ring"]) == (seg, ring))


T20 = case(20, "T")


@pytest.fixture
def env(client):
    register(client)
    a = {p["nick"]: p["id"] for p in client.get("/api/players").json()}["Ala"]
    b = client.post("/api/players", json={"nick": "Bartek"}).json()["id"]
    set_of = lambda pid: client.get(f"/api/players/{pid}/sets").json()[0]["id"]  # noqa: E731
    mid = client.post("/api/matches", json={
        "client_id": str(uuid4()), "rules": {"start_score": 501},
        "players": [{"player_id": a, "set_id": set_of(a)}, {"player_id": b, "set_id": set_of(b)}],
    }).json()["id"]
    tid = client.post("/api/trainings", json={
        "client_id": str(uuid4()), "player_id": a, "set_id": set_of(a),
        "game": "target_practice", "config": {"target": "T20", "darts": 30}}).json()["id"]
    db = client.session_factory()
    user_id = db.scalar(select(Player.user_id).where(Player.id == a))
    yield {"db": db, "match": db.get(Match, mid), "training": db.get(TrainingSession, tid),
           "user": user_id, "player": db.get(Player, a)}
    db.close()


def m_add(env, seg, ring, seq=1, mode="board", x=None, y=None):
    return matches.add_dart(env["db"], env["match"], seg=seg, ring=ring, client_seq=seq,
                            input_mode=mode, user_id=env["user"], x_mm=x, y_mm=y)


def t_add(env, seg, ring, seq=1, mode="board", x=None, y=None):
    return trainings.add_dart(env["db"], env["training"], seg=seg, ring=ring, client_seq=seq,
                              input_mode=mode, user_id=env["user"], x_mm=x, y_mm=y)


def darts(env, column):
    return env["db"].scalars(select(Dart).where(column == (
        env["match"].id if column is Dart.leg_id else env["training"].id))).all()


def count_darts(env):
    return len(env["db"].scalars(select(Dart)).all())


def test_1_match_dart_from_board_is_saved_with_coordinates(env):
    m_add(env, 20, "T", x=T20["x"], y=T20["y"])
    row = env["db"].scalars(select(Dart).where(Dart.leg_id.is_not(None))).one()
    assert (row.x_mm, row.y_mm) == (T20["x"], T20["y"]) and row.input_mode == "board"


def test_2_field_must_match_coordinates(env):
    with pytest.raises(matches.MatchProblem) as exc:
        m_add(env, 1, "S", x=T20["x"], y=T20["y"])
    assert exc.value.code == "bad_dart" and count_darts(env) == 0


@pytest.mark.parametrize("x, y", [(0, None), (None, 0), (300, 0), (0, -300)])
def test_3_board_needs_both_coordinates_within_range(env, x, y):
    with pytest.raises(matches.MatchProblem) as exc:
        m_add(env, 20, "T", x=x, y=y)
    assert exc.value.code == "bad_dart" and count_darts(env) == 0


def test_4_keys_input_refuses_coordinates(env):
    with pytest.raises(matches.MatchProblem) as exc:
        m_add(env, 20, "T", mode="keys", x=T20["x"], y=T20["y"])
    assert exc.value.code == "bad_dart"
    with pytest.raises(matches.MatchProblem):
        m_add(env, 20, "T", mode="keys", y=T20["y"])


def test_5_miss_outside_the_board_is_saved(env):
    m_add(env, 0, "MISS", x=200, y=200)
    row = env["db"].scalars(select(Dart)).one()
    assert (row.seg, row.ring, row.x_mm, row.y_mm) == (0, "MISS", 200, 200)


def test_6_training_accepts_and_refuses_like_match(env):
    t_add(env, 20, "T", x=T20["x"], y=T20["y"])
    row = env["db"].scalars(select(Dart).where(Dart.training_id.is_not(None))).one()
    assert (row.x_mm, row.y_mm) == (T20["x"], T20["y"])
    with pytest.raises(trainings.TrainingProblem) as exc:
        t_add(env, 1, "S", seq=2, x=T20["x"], y=T20["y"])
    assert exc.value.code == "bad_dart"
    assert len(env["db"].scalars(select(Dart)).all()) == 1


def test_7_prefs_input_validation_and_old_prefs(env):
    prefs = {"order": [], "doubles": [], "show_route": True, "input": "board"}
    assert players.validate_prefs(prefs)["input"] == "board"
    assert players.validate_prefs({"order": [], "doubles": [], "show_route": True})["input"] == "keys"
    old = env["player"]
    old.prefs = json.dumps({"order": ["nine_dart"], "doubles": [], "show_route": False})
    assert players.read_prefs(old) == {"order": ["nine_dart"], "doubles": [],
                                       "show_route": False, "input": "keys"}


def test_8_bad_input_preference_is_refused():
    with pytest.raises(ValueError):
        players.validate_prefs({"order": [], "doubles": [], "show_route": True, "input": "mouse"})
