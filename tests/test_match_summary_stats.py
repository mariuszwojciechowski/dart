"""T24.3 — statystyki w podsumowaniu meczu i lista meczów w panelu admina.

Mecz 301, double out, 1 leg. A: T20 T20 T20; B: S1 S1 S1; A: T20 S11 D25 (koniec)."""
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.models import UsageDaily
from conftest import register

ADMIN = "admin@example.com"
RULES = {"start_score": 301, "out_mode": "double", "legs_best_of": 1}
SCRIPT = [(0, [(20, "T")] * 3), (1, [(1, "S")] * 3), (0, [(20, "T"), (11, "S"), (25, "D")])]


@pytest.fixture(autouse=True)
def _admin(monkeypatch):
    monkeypatch.setattr("app.deps.ADMIN_EMAIL", ADMIN)
    monkeypatch.setattr("app.services.players.ADMIN_EMAIL", ADMIN)


def _players(client):
    register(client)
    ids = {p["nick"]: p["id"] for p in client.get("/api/players").json()}
    ids["Bartek"] = client.post("/api/players", json={"nick": "Bartek"}).json()["id"]
    return ids["Ala"], ids["Bartek"]


def _start(client, a, b):
    body = {"client_id": str(uuid4()), "rules": RULES,
            "players": [{"player_id": pid,
                         "set_id": client.get(f"/api/players/{pid}/sets").json()[0]["id"]}
                        for pid in (a, b)]}
    r = client.post("/api/matches", json=body)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _play(client, mid, script, seq=0):
    for _seat, darts in script:
        for seg, ring in darts:
            seq += 1
            r = client.post(f"/api/matches/{mid}/darts", json={"seg": seg, "ring": ring, "client_seq": seq})
            assert r.status_code == 200, r.text
    return seq


@pytest.fixture
def world(client):
    a, b = _players(client)
    mid = _start(client, a, b)
    _play(client, mid, SCRIPT)
    return client, a, b, mid


def _admin_login(client):
    client.post("/logout")
    assert register(client, email=ADMIN, nick="Admin").status_code in (200, 303)


def _count(client, event):
    db = client.session_factory()
    try:
        return db.scalar(select(UsageDaily.count).where(UsageDaily.event == event)) or 0
    finally:
        db.close()


def _stats(client, mid, player_id):
    rows = client.get(f"/api/matches/{mid}/summary").json()["players"]
    return next(row for row in rows if row["player_id"] == player_id)["stats"]


def test_1_stats_of_winner(world):
    client, a, _b, mid = world
    assert _stats(client, mid, a) == {
        "first9": 150.5, "checkout_pct": 100.0, "checkout_hits": 1, "checkout_attempts": 1,
        "checkout_visit_pct": 100.0, "bands": {"60": 0, "100": 1, "140": 0, "180": 1}, "best_leg": 6}


def test_2_stats_of_loser(world):
    client, _a, b, mid = world
    assert _stats(client, mid, b) == {
        "first9": 3.0, "checkout_pct": None, "checkout_hits": 0, "checkout_attempts": 0,
        "checkout_visit_pct": None, "bands": {"60": 0, "100": 0, "140": 0, "180": 0}, "best_leg": None}


def test_3_admin_lists_finished_match(world):
    client, a, _b, mid = world
    _admin_login(client)
    r = client.get("/api/admin/matches")
    assert r.status_code == 200
    row = next(x for x in r.json() if x["id"] == mid)
    assert row["winner_nick"] == "Ala" and row["start_score"] == 301
    assert row["players"] == ["Ala", "Bartek"] and row["finished_at"]


def test_4_regular_user_gets_403(world):
    client = world[0]
    assert client.get("/api/admin/matches").status_code == 403


def test_5_voided_match_disappears(world):
    client, _a, _b, mid = world
    _admin_login(client)
    assert client.post(f"/api/admin/matches/{mid}/void").status_code == 200
    assert mid not in [x["id"] for x in client.get("/api/admin/matches").json()]


def test_6_in_progress_and_abandoned_are_not_listed(client):
    a, b = _players(client)
    running = _start(client, a, b)
    abandoned = _start(client, a, b)
    assert client.post(f"/api/matches/{abandoned}/abandon", json={"client_seq": 1}).status_code == 200
    _admin_login(client)
    assert client.get("/api/admin/matches").json() == []
    assert running != abandoned


def test_7_regular_user_page_has_no_void(world):
    client = world[0]
    html = client.get("/").text
    assert "/void" not in html and "Unieważnij" not in html


def test_8_admin_page_has_matches_panel(world):
    client = world[0]
    _admin_login(client)
    html = client.get("/").text
    assert 'id="adm-matches"' in html and "/api/admin/matches" in html


def test_9_usage_counts_admin_matches_view(world):
    client = world[0]
    _admin_login(client)
    client.get("/api/admin/matches")
    assert _count(client, "admin_matches_viewed") == 1


def test_summary_labels_in_page(world):
    client = world[0]
    html = client.get("/").text
    assert "Śr. 9 pierwszych" in html and "Najkrótszy leg" in html
    assert "innerHTML" not in html
