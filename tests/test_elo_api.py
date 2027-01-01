"""T16b — ranking ELO, ELO gracza, elo_delta w meczu, unieważnienie meczu przez admina.
Testy akceptacyjne z karty T16b: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
import json
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.models import Leg, Match, MatchPlayer, PlayerLog, UsageDaily, utcnow
from app.services import elo_db, usage
from conftest import register

ADMIN = "admin@example.com"


@pytest.fixture(autouse=True)
def _admin(monkeypatch):
    monkeypatch.setattr("app.deps.ADMIN_EMAIL", ADMIN)
    monkeypatch.setattr("app.services.players.ADMIN_EMAIL", ADMIN)


def _setup(client, extra=("Tomek",)):
    register(client)
    for nick in extra:
        client.post("/api/players", json={"nick": nick})
    return {p["nick"]: p["id"] for p in client.get("/api/players").json()}


def _match(client, ids, rules=None):
    body = {"client_id": str(uuid4()), "rules": rules or {"start_score": 101},
            "players": [{"player_id": pid,
                         "set_id": client.get(f"/api/players/{pid}/sets").json()[0]["id"]}
                        for pid in ids]}
    return client.post("/api/matches", json=body).json()["id"]


def _win(client, mid, seq=1):
    """Seat 0 zamyka 101 w jednej wizycie: T20, S1, D20."""
    for offset, (seg, ring) in enumerate(((20, "T"), (1, "S"), (20, "D"))):
        r = client.post(f"/api/matches/{mid}/darts",
                        json={"seg": seg, "ring": ring, "client_seq": seq + offset})
        assert r.status_code == 200, r.text
    return r


def _finished(client, ids):
    mid = _match(client, ids)
    assert _win(client, mid).json()["status"] == "finished"
    return mid


def _admin_login(client):
    client.post("/logout")
    assert register(client, email=ADMIN, nick="Admin").status_code in (200, 303)


def _count(client, event):
    db = client.session_factory()
    try:
        return db.scalar(select(UsageDaily.count).where(UsageDaily.event == event)) or 0
    finally:
        db.close()


def test_ranking_after_one_match(client):
    ids = _setup(client)
    _finished(client, [ids["Ala"], ids["Tomek"]])
    rows = client.get("/api/elo").json()
    assert [(r["nick"], r["rating"], r["provisional"], r["matches"]) for r in rows] == [
        ("Ala", 1516, True, 1), ("Tomek", 1484, True, 1)]


def test_player_elo_history(client):
    ids = _setup(client)
    mid = _finished(client, [ids["Ala"], ids["Tomek"]])
    body = client.get(f"/api/players/{ids['Ala']}/elo").json()
    assert len(body["history"]) == 1
    assert body["history"][0]["match_id"] == mid
    assert body["history"][0]["delta"] == pytest.approx(16.0)
    assert body["history"][0]["rating_after"] == pytest.approx(1516.0)
    fresh = client.get(f"/api/players/{ids['Tomek']}/elo").json()
    assert fresh["matches"] == 1
    client.post("/api/players", json={"nick": "Nowy"})
    nid = {p["nick"]: p["id"] for p in client.get("/api/players").json()}["Nowy"]
    empty = client.get(f"/api/players/{nid}/elo").json()
    assert (empty["rating"], empty["provisional"], empty["matches"], empty["history"]) == (1500, True, 0, [])
    assert client.get("/api/players/9999/elo").status_code == 404


def test_records_count_sets_and_legs_without_replaying_darts(client):
    ids = _setup(client)
    a, b = ids["Ala"], ids["Tomek"]
    db = client.session_factory()
    match = Match(client_id="x", rules=json.dumps({"start_score": 501, "legs_best_of": 5,
                                                   "sets_to_win": 2}),
                  status="finished", winner_player_id=a, created_by_user_id=1,
                  finished_at=utcnow())
    db.add(match); db.flush()
    db.add_all([MatchPlayer(match_id=match.id, seat=0, player_id=a),
                MatchPlayer(match_id=match.id, seat=1, player_id=b)])
    plan = [(1, [b, b, b]), (2, [b, a, b, a, a]), (3, [a, b, a, b, a])]
    for set_no, winners in plan:
        for leg_no, winner in enumerate(winners, 1):
            db.add(Leg(match_id=match.id, set_no=set_no, leg_no=leg_no, starter_player_id=a,
                       winner_player_id=winner))
    db.commit()
    records = elo_db.match_records(db)
    assert len(records) == 1 and records[0].players == ((a, 2, 6), (b, 1, 7))
    db.close()
    rows = client.get("/api/elo").json()
    assert [r["nick"] for r in rows] == ["Ala", "Tomek"]        # A wyżej mimo mniejszej liczby legów


def test_unfinished_and_abandoned_matches_do_not_count(client):
    ids = _setup(client)
    _match(client, [ids["Ala"], ids["Tomek"]])                    # in_progress
    mid = _match(client, [ids["Ala"], ids["Tomek"]])
    client.post(f"/api/matches/{mid}/abandon", json={"client_seq": 1})
    assert client.get("/api/elo").json() == []
    assert client.get(f"/api/players/{ids['Ala']}/elo").json()["matches"] == 0


def test_merged_guest_is_replaced_by_target_in_ranking(client):
    ids = _setup(client, extra=("Tomek", "Cezary"))
    _finished(client, [ids["Ala"], ids["Tomek"]])
    assert client.post(f"/api/players/{ids['Tomek']}/merge", json={"into": ids["Cezary"]}).status_code == 200
    rows = client.get("/api/elo").json()
    assert sorted(r["nick"] for r in rows) == ["Ala", "Cezary"]
    assert next(r for r in rows if r["nick"] == "Cezary")["matches"] == 1


def test_accounts_only_filter(client):
    ids = _setup(client)
    _finished(client, [ids["Ala"], ids["Tomek"]])
    rows = client.get("/api/elo?accounts_only=1").json()
    assert [r["nick"] for r in rows] == ["Ala"]


def test_match_json_has_elo_delta_only_after_finish(client):
    ids = _setup(client)
    mid = _match(client, [ids["Ala"], ids["Tomek"]])
    assert [p["elo_delta"] for p in client.get(f"/api/matches/{mid}").json()["players"]] == [None, None]
    _win(client, mid)
    players = client.get(f"/api/matches/{mid}").json()["players"]
    assert [p["elo_delta"] for p in players] == [16, -16]


def test_admin_voids_finished_match(client):
    ids = _setup(client)
    mid = _finished(client, [ids["Ala"], ids["Tomek"]])
    _admin_login(client)
    r = client.post(f"/api/admin/matches/{mid}/void")
    assert r.status_code == 200 and r.json() == {"id": mid, "status": "abandoned"}
    assert client.get(f"/api/matches/{mid}").json()["status"] == "abandoned"
    assert client.get("/api/elo").json() == []
    db = client.session_factory()
    logs = list(db.scalars(select(PlayerLog).where(PlayerLog.action == "match_voided")))
    assert sorted(log.player_id for log in logs) == sorted([ids["Ala"], ids["Tomek"]])
    assert json.loads(logs[0].before) == {"match_id": mid, "status": "finished"}
    assert json.loads(logs[0].after) == {"status": "abandoned"}
    db.close()
    assert _count(client, "match_voided") == 1


def test_non_admin_cannot_void(client):
    ids = _setup(client)
    mid = _finished(client, [ids["Ala"], ids["Tomek"]])
    assert client.post(f"/api/admin/matches/{mid}/void").status_code == 403


def test_void_of_unfinished_match_is_409(client):
    ids = _setup(client)
    mid = _match(client, [ids["Ala"], ids["Tomek"]])
    _admin_login(client)
    r = client.post(f"/api/admin/matches/{mid}/void")
    assert r.status_code == 409 and r.json()["error"] == "not_finished"


def test_usage_events(client):
    assert "ranking_viewed" in usage.EVENTS and "match_voided" in usage.EVENTS
    _setup(client)
    client.get("/api/elo")
    assert _count(client, "ranking_viewed") == 1


def test_void_confirm_text_is_truthful():
    """T16b.3: komunikat przy unieważnianiu mówi, co się naprawdę stanie."""
    html = open("app/templates/app.html", encoding="utf-8").read()
    assert ("Mecz wypadnie z ELO i rankingu. Jego lotki zostaną w statystykach "
            "jak w przerwanym meczu.") in html
    assert "przestanie liczyć się do ELO i statystyk" not in html
