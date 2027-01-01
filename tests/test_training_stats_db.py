"""Testy akceptacyjne serwisu statystyk treningowych (karta T19a)."""
import json
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.models import Dart, TrainingSession
from app.services import training_stats as engine
from app.services.match_stats import StatsFilterError
from app.services.training_stats import SessionRec, TDartRec
from app.services.training_stats_db import (
    TrainingFilters, field_map_report, parse_training_filters, training_report,
)
from conftest import register

CONFIG = {"target": "T20", "darts": 3}


class World:
    def __init__(self, client):
        self.c = client
        register(client)
        ids = {p["nick"]: p["id"] for p in client.get("/api/players").json()}
        self.a = ids["Ala"]
        self.set_a = client.get(f"/api/players/{self.a}/sets").json()[0]["id"]
        self.b = client.post("/api/players", json={"nick": "Bartek"}).json()["id"]
        self.set_b = client.get(f"/api/players/{self.b}/sets").json()[0]["id"]

    def training(self, throws, game="target_practice", config=None, end=False):
        r = self.c.post("/api/trainings", json={
            "client_id": str(uuid4()), "player_id": self.a, "set_id": self.set_a,
            "game": game, "config": config or CONFIG})
        assert r.status_code == 201, r.text
        tid = r.json()["id"]
        for n, (seg, ring) in enumerate(throws, start=1):
            r = self.c.post(f"/api/trainings/{tid}/darts", json={"seg": seg, "ring": ring, "client_seq": n})
            assert r.status_code == 200, r.text
        if end:
            r = self.c.post(f"/api/trainings/{tid}/end", json={"client_seq": len(throws) + 1})
            assert r.status_code == 200, r.text
        return tid


@pytest.fixture
def world(client):
    return World(client)


def db_of(world):
    return world.c.session_factory()


THROWS = [(20, "T"), (20, "S"), (1, "T")]


def test_1_sessions_and_stats_from_engine(world):
    world.training(THROWS)
    world.training(THROWS)
    world.training([(20, "T")], end=True)          # przerwana
    db = db_of(world)
    report = training_report(db, world.a, "target_practice", TrainingFilters())
    assert report["sessions"] == {"finished": 2, "abandoned": 1, "in_progress": 0}
    rows = list(db.scalars(select(TrainingSession).order_by(TrainingSession.id)))
    sessions = [SessionRec(id=r.id, game=r.game, config=json.loads(r.config), status=r.status,
                           summary=json.loads(r.summary) if r.summary else None,
                           finished_at=r.finished_at or r.started_at) for r in rows]
    darts = [TDartRec(session_id=d.training_id, seg=d.seg, ring=d.ring, points=d.points,
                      is_bust=d.is_bust, visit_no=d.visit_no, remaining_before=d.remaining_before or 0,
                      target_seg=d.target_seg, target_ring=d.target_ring,
                      target_inferred=d.target_inferred)
             for d in db.scalars(select(Dart).where(Dart.training_id.is_not(None)).order_by(Dart.id))]
    assert report["stats"] == engine.training_stats("target_practice", sessions, darts)


def test_2_variant_filter(world):
    world.training(THROWS)
    world.training(THROWS)
    world.training([(20, "T")], end=True)
    db = db_of(world)
    full = training_report(db, world.a, "target_practice", TrainingFilters())
    key = full["variants"][0]["key"]
    report = training_report(db, world.a, "target_practice", TrainingFilters(variant=key))
    assert len(report["variants"]) == 1 and report["variants"][0]["sessions"] == 3
    assert report["stats"] == full["stats"]
    assert "T20" in report["variants"][0]["label"]


def test_3_unknown_game(world):
    with pytest.raises(LookupError):
        training_report(db_of(world), world.a, "foo", TrainingFilters())


def test_4_bad_filters(world):
    db = db_of(world)
    for raw in ({"days": "5"}, {"set_id": str(world.set_b)}, {"foo": "1"}):
        with pytest.raises(StatsFilterError):
            parse_training_filters(db, world.a, raw)
    assert parse_training_filters(db, world.a, {"days": "7", "set_id": str(world.set_a)}) == \
        TrainingFilters(days=7, set_id=world.set_a)


def test_5_field_map_from_training_and_match(world):
    world.training([(20, "T"), (20, "S")])
    body = {"client_id": str(uuid4()), "rules": {"start_score": 501},
            "players": [{"player_id": world.a, "set_id": world.set_a},
                        {"player_id": world.b, "set_id": world.set_b}]}
    mid = world.c.post("/api/matches", json=body).json()["id"]
    r = world.c.post(f"/api/matches/{mid}/darts", json={"seg": 20, "ring": "T", "client_seq": 1})
    assert r.status_code == 200, r.text
    result = field_map_report(db_of(world), world.a, TrainingFilters())
    assert result["known"] == {"T20": {"attempts": 2, "hits": 1, "pct": 50.0}}
    assert result["inferred"] == {"T20": {"attempts": 1, "hits": 1, "pct": 100.0}}
