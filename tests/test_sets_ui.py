"""T11.2 — ekran zestawów i magazynu w profilu gracza.
Testy akceptacyjne z karty T11.2: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
from app.services import sets
from conftest import register


def _html(client):
    register(client)
    return client.get("/").text


def test_1_texts_are_present(client):
    html = _html(client)
    for text in ("Zestawy", "Magazyn", "Wymień", "Dodaj taki sam", "Historia"):
        assert text in html, text


def test_2_every_attr_key_is_in_html(client):
    html = _html(client)
    for kind, spec in sets.ATTRS.items():
        for key in spec:
            assert key in html, (kind, key)


def test_3_api_paths_are_used_in_js(client):
    html = _html(client)
    for path in ("/slots/", "/retire", "/components/suggest"):
        assert path in html, path
