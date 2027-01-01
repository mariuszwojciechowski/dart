"""T06 — strona główna za logowaniem. Zastępuje tests/test_soon.py z T01:
te same sprawdzenia strony, teraz po zalogowaniu.
Testy akceptacyjne z karty T06: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
import re

import pytest
from fastapi.testclient import TestClient

from app import auth
from app.config import APP_VERSION, BASE_DIR
from app.main import app
from app.models import User
from conftest import PASSWORD, login, register

PALETTE = ("#141414", "#262322", "#F1E4C3", "#B3202A", "#17703C", "#E5484D", "#4CB276")


@pytest.fixture
def page(client):
    register(client)
    r = client.get("/")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    return r.text


def test_version_file_is_x_y_z():
    assert re.fullmatch(r"\d+\.\d+\.\d+", APP_VERSION)
    assert (BASE_DIR / "VERSION").read_text() == APP_VERSION + "\n"


@pytest.mark.parametrize("accept", ["*/*", "text/html", "application/json"])
def test_home_without_session_redirects_to_login(accept):
    # deploy.sh sprawdza `/` przez `curl -f` (Accept: */*) — musi dostać 303, nie 401
    with TestClient(app, follow_redirects=False) as c:
        r = c.get("/", headers={"accept": accept})
    assert r.status_code == 303
    assert r.headers["location"] == "/login"


def test_home_with_session_of_deleted_account_redirects_to_login(client):
    register(client)
    db = client.session_factory()
    for row in db.query(User).all():
        db.delete(row)
    db.commit()
    db.close()
    assert client.get("/").headers["location"] == "/login"


def test_account_without_player_goes_to_nick_screen(client):
    # takie konto zakłada logowanie Google (T06b) — nick wybiera na /nick
    db = client.session_factory()
    db.add(User(email="bez@example.com", password_hash=auth.hash_password(PASSWORD)))
    db.commit()
    db.close()
    login(client, email="bez@example.com")
    r = client.get("/")
    assert r.status_code == 303 and r.headers["location"] == "/nick"


TABS = [("mecz", "Mecz"), ("trening", "Trening"), ("statystyki", "Statystyki"),
        ("gracze", "Gracze"), ("turniej", "Turniej")]


def test_app_shell_has_five_tabs(page):
    for tab, label in TABS:
        assert f'id="tab-{tab}"' in page, tab
        assert f'<a href="#{tab}" data-tab="{tab}">{label}</a>' in page, tab


def test_tournament_tab_is_a_stub(page):
    section = page.split('id="tab-turniej"', 1)[1].split("</section>", 1)[0]
    assert "po MVP" in section


def test_header_shows_initials_nick_and_logout(page):
    assert '<span class="avatar" aria-hidden="true">AL</span>' in page   # nick „Ala"
    assert "<span>Ala</span>" in page
    assert '<form method="post" action="/logout">' in page


def test_app_shell_basics(page):
    assert "<title>Dart Krasnal</title>" in page
    assert 'lang="pl"' in page
    assert 'src="/static/logo.svg"' in page
    assert re.search(r'<img [^>]*alt="[^"]+"', page), "logo musi mieć tekst alternatywny"
    assert 'href="/prywatnosc"' in page


def test_app_shell_is_installable(page):
    assert '<link rel="manifest" href="/manifest.webmanifest">' in page
    assert '<link rel="apple-touch-icon" href="/static/icons/apple-touch-icon.png">' in page
    assert '<meta name="apple-mobile-web-app-capable" content="yes">' in page
    assert '<meta name="apple-mobile-web-app-title" content="Dart">' in page
    assert 'navigator.serviceWorker.register("/sw.js"' in page


def test_app_shell_has_no_external_resources(page):
    assert "http://" not in page
    assert re.findall(r'(?:src|href)="(https://[^"]*)"', page) == ["https://krasnal.cc"]
    # Skrypty zewnętrzne to tylko pliki z własnej domeny: licznik X01 (T15b.2a) i geometria tarczy (T20).
    assert re.findall(r'<script[^>]*\bsrc="([^"]*)"', page) == ["/static/x01-offline.js", "/static/board.js"]

def test_home_shows_version(page):
    assert f"v{APP_VERSION}" in page


def test_home_uses_dartboard_palette(page):
    t = page.lower()
    for color in PALETTE:
        assert color.lower() in t, color
    assert '<meta name="theme-color" content="#141414">' in t


def test_logo_is_public_svg():
    r = TestClient(app).get("/static/logo.svg")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/svg+xml")


def test_api_docs_are_not_public():
    c = TestClient(app)
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert c.get(path).status_code == 404, path


def test_unknown_path_is_404():
    assert TestClient(app).get("/nie-ma-takiej-strony").status_code == 404


def test_logout_clears_shell_cache(client):
    """T17.5: wylogowanie czyści kopię powłoki z cache przeglądarki."""
    register(client)
    assert 'caches.delete("dart-shell")' in client.get("/").text


def test_header_logo_links_to_match_and_avatar_to_training(page):
    """T07.1: logo → #mecz, własny awatar → #trening."""
    assert re.search(r'<a href="#mecz"[^>]*><img src="/static/logo.svg"', page)
    m = re.search(r'<a href="#trening"[^>]*>(.*?)</a>', page, re.S)
    assert m and '<span class="avatar" aria-hidden="true">AL</span>' in m.group(1)
