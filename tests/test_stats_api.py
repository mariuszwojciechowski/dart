"""T16.2 — trasy statystyk meczowych i zakładka Statystyki. Liczby sprawdza T16.2a (`test_match_stats`),
tu: trasy, filtry, uprawnienia, zdarzenie i HTML. Dane: mecz M1 jak w `test_match_stats`."""
import json

import pytest
from sqlalchemy import select

from app.models import Player, UsageDaily
from app.services.match_stats import Filters, parse_filters, player_report, set_report
from test_match_stats import M1, World


@pytest.fixture
def world(client):
    w = World(client)
    w.mid, _ = w.match(M1)
    return w


def _json(value):
    """Jak w odpowiedzi HTTP: klucze słowników stają się napisami."""
    return json.loads(json.dumps(value))


def _views(world):
    db = world.client.session_factory()
    try:
        return db.scalar(select(UsageDaily.count).where(UsageDaily.event == "stats_viewed")) or 0
    finally:
        db.close()


def test_1_requires_login(client):
    assert client.get("/api/stats/players/1").status_code == 401
    assert client.get("/api/stats/players/1/sets/1").status_code == 401


def test_2_player_stats_equal_service_report(world):
    db = world.client.session_factory()
    expected = _json(player_report(db, world.a, Filters()))
    db.close()
    body = world.client.get(f"/api/stats/players/{world.a}").json()
    assert body["stats"] == expected["stats"] and body["records"] == expected["records"]
    assert body["player"] == {"id": world.a, "nick": "Ala"}


def test_3_filters_are_passed_to_service(world):
    db = world.client.session_factory()
    expected = _json(player_report(db, world.a, parse_filters({"days": "7", "opponent_id": str(world.b)})))
    db.close()
    body = world.client.get(f"/api/stats/players/{world.a}?days=7&opponent_id={world.b}").json()
    assert body["stats"] == expected["stats"] and body["records"] == expected["records"]
    assert body["filters"]["days"] == 7 and body["filters"]["opponent_id"] == world.b


@pytest.mark.parametrize("query", ["days=5", "out_mode=x", "foo=1"])
def test_4_bad_filters_are_422(world, query):
    r = world.client.get(f"/api/stats/players/{world.a}?{query}")
    assert r.status_code == 422 and r.json()["error"] == "bad_filter"


def test_5_set_stats(world):
    db = world.client.session_factory()
    expected = _json(set_report(db, world.a, world.set_a1, Filters()))
    db.close()
    body = world.client.get(f"/api/stats/players/{world.a}/sets/{world.set_a1}").json()
    assert body["stats"] == expected
    assert body["stats"]["darts"] == 5 and body["stats"]["matches_mixed"] == 1
    assert body["set"]["id"] == world.set_a1 and body["set"]["archived"] is False


def test_6_foreign_set_is_404(world):
    assert world.client.get(f"/api/stats/players/{world.a}/sets/{world.set_b}").status_code == 404


def test_7_deleted_or_merged_player_is_404(world):
    db = world.client.session_factory()
    bartek = db.get(Player, world.b)
    bartek.merged_into_player_id = world.a
    db.commit(); db.close()
    assert world.client.get(f"/api/stats/players/{world.b}").status_code == 404
    db = world.client.session_factory()
    ala = db.get(Player, world.a)
    from app.models import utcnow
    ala.deleted_at = utcnow()
    db.commit(); db.close()
    assert world.client.get(f"/api/stats/players/{world.a}").status_code == 404
    assert world.client.get("/api/stats/players/9999").status_code == 404


def test_8_successful_get_bumps_stats_viewed(world):
    assert _views(world) == 0
    world.client.get(f"/api/stats/players/{world.a}")
    world.client.get(f"/api/stats/players/{world.a}/sets/{world.set_a1}")
    world.client.get(f"/api/stats/players/{world.a}?days=5")       # błąd filtra nie liczy się
    assert _views(world) == 2


def test_9_html_has_stats_tab_without_placeholder(world):
    html = world.client.get("/").text
    tab = html.split('id="tab-statystyki"', 1)[1].split("</section>", 1)[0]
    assert "wkrótce" not in tab and 'id="stats-trainings"' in tab


def test_stats_functions_drop_late_responses():
    """T16.2b — każda funkcja zakładki porównuje swój numer żądania z licznikiem `.seq`."""
    html = open("app/templates/app.html", encoding="utf-8").read()
    for name in ("stRender", "stSetView", "sttRender", "fmLoad"):
        start = html.index(f"async function {name}(")
        end = html.index("\nasync function ", start + 1) if "\nasync function " in html[start + 1:] else len(html)
        end = min(end, html.index("\nfunction ", start + 1), html.index("\nconst ", start + 1))
        body = html[start:end]
        assert ".seq" in body and "seq !== " in body, name
