"""T06b — logowanie Google (OIDC) i ekran „Wybierz nick".
Testy akceptacyjne z karty T06b: nie zmieniaj ich, żeby przeszły (CLAUDE.md).
Wzór: bilans-kcal tests/test_oidc.py (atrapa zamiast Google)."""
import pytest
from fastapi.responses import RedirectResponse
from sqlalchemy import select

from app.config import PRIVACY_VERSION
from app.models import Player, User
from app.routers import oidc
from conftest import register

ALLOWED = "ola@example.com"


class FakeGoogle:
    """Atrapa `oauth.google`: zamiast Google zwraca gotowe claims ID tokenu."""

    def __init__(self):
        self.claims = {"sub": "g-1", "email": ALLOWED, "email_verified": True}
        self.redirect_uri = None
        self.fail = False

    async def authorize_redirect(self, request, redirect_uri):
        self.redirect_uri = redirect_uri
        return RedirectResponse("https://accounts.google.com/o/oauth2/v2/auth?state=x",
                                status_code=302)

    async def authorize_access_token(self, request):
        if self.fail:
            raise ValueError("mismatching_state")
        return {"access_token": "t", "userinfo": dict(self.claims)}


@pytest.fixture
def google(client, monkeypatch):
    fake = FakeGoogle()
    monkeypatch.setattr(oidc, "AUTH_MODE", "both")
    monkeypatch.setattr("app.routers.auth.AUTH_MODE", "both")
    monkeypatch.setattr(oidc, "ALLOWED_EMAILS", frozenset({ALLOWED}))
    monkeypatch.setattr(oidc, "ALLOW_ANY_EMAIL", False)
    monkeypatch.setattr(oidc, "PUBLIC_URL", "https://example.test")
    monkeypatch.setattr(oidc, "google_client", lambda: fake)
    return fake


def _rows(client):
    db = client.session_factory()
    try:
        return list(db.scalars(select(User))), list(db.scalars(select(Player)))
    finally:
        db.close()


def _callback(client):
    return client.get("/auth/google/callback")


def test_start_redirects_to_google_with_callback_uri(client, google):
    r = client.get("/auth/google")
    assert r.status_code == 302
    assert r.headers["location"].startswith("https://accounts.google.com/")
    assert google.redirect_uri == "https://example.test/auth/google/callback"


def test_new_google_account_has_no_password_no_player_and_goes_to_nick(client, google):
    r = _callback(client)
    assert r.status_code == 303 and r.headers["location"] == "/"
    users, players = _rows(client)
    assert len(users) == 1 and players == []
    assert users[0].email == ALLOWED and users[0].google_sub == "g-1"
    assert users[0].password_hash is None
    assert users[0].privacy_version is None        # nota akceptowana dopiero na /nick
    assert client.get("/").headers["location"] == "/nick"


def test_choosing_nick_creates_player_and_records_privacy(client, google):
    _callback(client)
    assert 'name="nick"' in client.get("/nick").text
    r = client.post("/nick", data={"nick": " Ola ", "privacy": "true"})
    assert r.status_code == 303 and r.headers["location"] == "/"
    users, players = _rows(client)
    assert len(players) == 1
    assert players[0].nick == "Ola" and players[0].user_id == users[0].id
    assert players[0].created_by_user_id == users[0].id
    assert users[0].privacy_version == PRIVACY_VERSION
    t = client.get("/").text
    assert '<span class="avatar" aria-hidden="true">OL</span>' in t
    assert "<span>Ola</span>" in t


@pytest.mark.parametrize("data, error", [
    ({"nick": "O", "privacy": "true"}, "nick_length"),
    ({"nick": "Ola!", "privacy": "true"}, "nick_chars"),
    ({"nick": "Ola"}, "privacy"),
    ({"nick": "ALA", "privacy": "true"}, "nick_taken"),
])
def test_nick_errors_create_no_player(client, google, data, error):
    register(client, email="ala@example.com", nick="Ala")   # zajmuje nick „Ala"
    client.cookies.clear()
    _callback(client)
    r = client.post("/nick", data=data)
    assert r.headers["location"] == f"/nick?error={error}"
    assert len(_rows(client)[1]) == 1                        # tylko gracz Ali


def test_nick_page_shows_error_message(client, google):
    _callback(client)
    assert "Ten nick jest już zajęty" in client.get("/nick?error=nick_taken").text


def test_nick_screen_is_skipped_when_player_exists(client, google):
    _callback(client)
    client.post("/nick", data={"nick": "Ola", "privacy": "true"})
    assert client.get("/nick").headers["location"] == "/"
    r = client.post("/nick", data={"nick": "Inna", "privacy": "true"})
    assert r.headers["location"] == "/"
    assert [p.nick for p in _rows(client)[1]] == ["Ola"]


def test_nick_requires_login(client):
    r = client.get("/nick", headers={"accept": "text/html"})
    assert r.status_code == 303 and r.headers["location"] == "/login"
    assert client.get("/nick", headers={"accept": "application/json"}).status_code == 401
    assert client.post("/nick", data={"nick": "Ola", "privacy": "true"}).status_code == 401


def test_second_login_matches_by_sub_even_if_email_changed(client, google, monkeypatch):
    monkeypatch.setattr(oidc, "ALLOWED_EMAILS", frozenset({ALLOWED, "nowy@example.com"}))
    _callback(client)
    client.cookies.clear()
    google.claims["email"] = "nowy@example.com"
    assert _callback(client).headers["location"] == "/"
    assert len(_rows(client)[0]) == 1


def test_existing_password_account_gets_sub_and_drops_password(client, google):
    register(client, email=ALLOWED, nick="Ola")
    client.cookies.clear()
    assert _callback(client).headers["location"] == "/"
    users, players = _rows(client)
    assert len(users) == 1 and len(players) == 1
    assert users[0].google_sub == "g-1" and users[0].password_hash is None
    assert client.get("/").status_code == 200       # ma gracza — bez /nick


def test_google_takeover_expires_password_user_sessions(client, google):
    register(client, email=ALLOWED, nick="Ola")
    assert client.get("/").status_code == 200
    old_cookie = client.cookies.get("session")

    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app, follow_redirects=False) as owner:
        owner.session_factory = client.session_factory
        assert _callback(owner).headers["location"] == "/"
        users, players = _rows(owner)
        assert len(users) == 1 and len(players) == 1
        assert users[0].google_sub == "g-1" and users[0].password_hash is None
        assert owner.get("/").status_code == 200

    assert client.post("/api/usage/tab", json={"tab": "mecz"}).status_code == 401
    client.cookies.set("session", old_cookie)
    home = client.get("/")
    assert home.status_code == 303 and home.headers["location"] == "/login"
    client.cookies.clear()
    password_login = client.post(
        "/login", data={"email": ALLOWED, "password": "tajnehaslo1"})
    assert password_login.headers["location"] == "/login?error=bad"


def test_callback_denies_email_outside_allowlist(client, google):
    google.claims["email"] = "obcy@example.com"
    r = _callback(client)
    assert r.status_code == 403 and "nieuprawnione" in r.text
    assert _rows(client) == ([], [])


def test_callback_requires_verified_email(client, google):
    google.claims["email_verified"] = False
    assert _callback(client).status_code == 403
    assert _rows(client) == ([], [])


def test_callback_error_goes_back_to_login(client, google):
    google.fail = True
    r = _callback(client)
    assert r.status_code == 303 and r.headers["location"] == "/login?error=google"
    assert "Logowanie przez Google nie powiodło się" in client.get("/login?error=google").text


def test_open_mode_lets_any_verified_email_in_until_limit(client, google, monkeypatch):
    monkeypatch.setattr(oidc, "ALLOW_ANY_EMAIL", True)
    monkeypatch.setattr(oidc, "MAX_USERS", 1)
    google.claims.update(sub="g-2", email="ktos@example.com")
    assert _callback(client).headers["location"] == "/"        # pierwsze konto — jest miejsce
    client.cookies.clear()
    google.claims.update(sub="g-3", email="drugi@example.com")
    r = _callback(client)
    assert r.status_code == 403 and "brak wolnych miejsc" in r.text
    client.cookies.clear()
    google.claims.update(sub="g-2", email="ktos@example.com")
    assert _callback(client).headers["location"] == "/"        # istniejące wchodzi
    assert len(_rows(client)[0]) == 1


def test_oidc_mode_hides_password_routes(client, google, monkeypatch):
    monkeypatch.setattr(oidc, "AUTH_MODE", "oidc")
    monkeypatch.setattr("app.routers.auth.AUTH_MODE", "oidc")
    assert client.post("/login", data={"email": "a@b.c", "password": "x"}).status_code == 404
    assert client.get("/register").status_code == 404
    t = client.get("/login").text
    assert 'href="/auth/google"' in t and 'action="/login"' not in t


def test_password_mode_has_no_google_routes(client, google, monkeypatch):
    monkeypatch.setattr(oidc, "AUTH_MODE", "password")
    monkeypatch.setattr("app.routers.auth.AUTH_MODE", "password")
    assert client.get("/auth/google").status_code == 404
    assert client.get("/auth/google/callback").status_code == 404
    assert "/auth/google" not in client.get("/login").text


def test_both_mode_login_page_offers_both(client, google):
    t = client.get("/login").text
    assert 'action="/login"' in t and 'href="/auth/google"' in t


def test_deleted_accounts_do_not_count_to_user_limit(client, google, monkeypatch):
    """T09.4 (decyzja właściciela): zanonimizowane konta nie liczą się do DART_MAX_USERS."""
    monkeypatch.setattr(oidc, "ALLOW_ANY_EMAIL", True)
    monkeypatch.setattr(oidc, "MAX_USERS", 1)
    db = client.session_factory()
    db.add(User(email="deleted-7@invalid", password_hash=None, google_sub=None))
    db.commit(); db.close()
    google.claims.update(sub="g-9", email="nowy@example.com")
    assert _callback(client).headers["location"] == "/"
