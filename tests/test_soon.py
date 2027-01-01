"""T01 — strona „Dart Krasnal — wkrótce". Testy akceptacyjne z karty T01:
nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
import re

from fastapi.testclient import TestClient

from app.config import APP_VERSION, BASE_DIR
from app.main import app

client = TestClient(app)

PALETTE = ("#141414", "#262322", "#F1E4C3", "#B3202A", "#17703C", "#E5484D", "#4CB276")


def test_version_file_is_x_y_z():
    assert re.fullmatch(r"\d+\.\d+\.\d+", APP_VERSION)
    assert (BASE_DIR / "VERSION").read_text() == APP_VERSION + "\n"


def test_home_is_public_html():
    r = client.get("/")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")


def test_home_says_what_it_is():
    t = client.get("/").text
    assert "<title>Dart Krasnal</title>" in t
    assert "<h1>Dart Krasnal</h1>" in t
    assert "wkrótce" in t
    assert 'lang="pl"' in t


def test_home_shows_version():
    assert f"v{APP_VERSION}" in client.get("/").text


def test_home_uses_dartboard_palette():
    t = client.get("/").text.lower()
    for color in PALETTE:
        assert color.lower() in t, color
    assert '<meta name="theme-color" content="#141414">' in t


def test_home_shows_logo():
    t = client.get("/").text
    assert 'src="/static/logo.svg"' in t
    assert re.search(r'<img [^>]*alt="[^"]+"', t), "logo musi mieć tekst alternatywny"


def test_logo_is_served_as_svg():
    r = client.get("/static/logo.svg")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/svg+xml")
    assert r.text.lstrip().startswith(("<svg", "<?xml"))


def test_no_external_resources_and_no_js():
    t = client.get("/").text
    assert "<script" not in t.lower()
    assert "http://" not in t
    # Jedyny adres zewnętrzny na stronie: link do krasnal.cc (bez CDN, fontów itp.).
    external = re.findall(r'(?:src|href)="(https://[^"]*)"', t)
    assert external == ["https://krasnal.cc"]


def test_api_docs_are_not_public():
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404, path


def test_unknown_path_is_404():
    assert client.get("/nie-ma-takiej-strony").status_code == 404
