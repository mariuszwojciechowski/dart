"""T19 — trasy statystyk treningowych i mapy pól. Liczby sprawdza T19a (`test_training_stats_db`);
tu: trasy, filtry, uprawnienia, zdarzenia. Dane wpisane przez API treningów (jak w T19a)."""
import json

import pytest
from sqlalchemy import select

from app.models import Player, UsageDaily, utcnow
from app.services.training_stats_db import (
    TrainingFilters, field_map_report, parse_training_filters, training_report,
)
from conftest import login, register
from test_training_stats_db import World


@pytest.fixture
def world(client):
    w = World(client)
    w.training([(20, "T")] * 3)                                   # 3 lotki = komplet, kończy się samo
    w.training([(20, "T"), (20, "S"), (5, "S")])
    w.training([(20, "T")])                                       # w toku
    w.training([(1, "S")], end=True)                              # przerwany
    return w


def _json(value):
    return json.loads(json.dumps(value))


def _count(world, event):
    db = world.c.session_factory()
    try:
        return db.scalar(select(UsageDaily.count).where(UsageDaily.event == event)) or 0
    finally:
        db.close()


def test_1_training_report_equals_service(world):
    db = world.c.session_factory()
    expected = _json(training_report(db, world.a, "target_practice", TrainingFilters()))
    db.close()
    body = world.c.get(f"/api/stats/players/{world.a}/trainings/target_practice").json()
    assert {k: v for k, v in body.items() if k not in ("player", "game", "filters")} == expected
    assert body["game"] == "target_practice" and body["player"]["id"] == world.a


def test_2_unknown_game_is_404(world):
    r = world.c.get(f"/api/stats/players/{world.a}/trainings/foo")
    assert r.status_code == 404 and r.json()["error"] == "unknown_game"


def test_3_bad_filters_are_422(world):
    base = f"/api/stats/players/{world.a}/trainings/target_practice"
    assert world.c.get(base + "?days=5").status_code == 422
    r = world.c.get(base + f"?set_id={world.set_b}")
    assert r.status_code == 422 and r.json()["error"] == "bad_filter"
    assert world.c.get(f"/api/stats/players/{world.a}/field-map?variant=x").status_code == 422


def test_4_other_user_can_see_stats(world):
    world.c.post("/logout")
    assert register(world.c, email="u2@example.com", nick="Ula").status_code in (200, 303)
    assert world.c.get(f"/api/stats/players/{world.a}/trainings/target_practice").status_code == 200
    assert world.c.get(f"/api/stats/players/{world.a}/field-map").status_code == 200


def test_5_merged_or_deleted_player_is_404(world):
    db = world.c.session_factory()
    db.get(Player, world.b).merged_into_player_id = world.a
    db.commit(); db.close()
    assert world.c.get(f"/api/stats/players/{world.b}/trainings/scoring").status_code == 404
    assert world.c.get(f"/api/stats/players/{world.b}/field-map").status_code == 404
    db = world.c.session_factory()
    db.get(Player, world.a).deleted_at = utcnow()
    db.commit(); db.close()
    assert world.c.get(f"/api/stats/players/{world.a}/trainings/scoring").status_code == 404


def test_6_field_map_equals_service(world):
    db = world.c.session_factory()
    expected = _json(field_map_report(db, world.a, parse_training_filters(db, world.a, {})))
    db.close()
    body = world.c.get(f"/api/stats/players/{world.a}/field-map").json()
    assert body["known"] == expected["known"] and body["inferred"] == expected["inferred"]
    assert body["known"]


def test_7_requires_login(client):
    assert client.get("/api/stats/players/1/trainings/scoring").status_code == 401
    assert client.get("/api/stats/players/1/field-map").status_code == 401


def test_8_events_are_counted(world):
    world.c.get(f"/api/stats/players/{world.a}/trainings/target_practice")
    world.c.get(f"/api/stats/players/{world.a}/field-map")
    world.c.get(f"/api/stats/players/{world.a}/trainings/foo")            # błąd nie liczy się
    assert _count(world, "stats_training_viewed") == 1
    assert _count(world, "field_map_viewed") == 1
