"""T15.1 — zakładka Mecz: formularz startu meczu i widok meczu.
Testy akceptacyjne z karty T15.1: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
from conftest import register


def test_home_has_match_setup_and_match_view(client):
    register(client)
    r = client.get("/")
    assert r.status_code == 200
    assert 'id="match-setup"' in r.text
    assert 'id="match-view"' in r.text
