"""T06 — konta: rejestracja (konto + gracz z nickiem), logowanie, wylogowanie.
Testy akceptacyjne z karty T06: nie zmieniaj ich, żeby przeszły (CLAUDE.md).
Wzór: bilans-kcal tests/test_auth.py."""
import re

import pytest
from sqlalchemy import select

from app import auth
from app.config import PRIVACY_VERSION
from app.models import Player, User
from conftest import PASSWORD, login, register


def _rows(client):
    db = client.session_factory()
    try:
        return list(db.scalars(select(User))), list(db.scalars(select(Player)))
    finally:
        db.close()


def test_password_hash_roundtrip():
    hashed = auth.hash_password(PASSWORD)
    assert hashed != PASSWORD                           # nie trzymamy jawnego hasła
    assert auth.verify_password(PASSWORD, hashed)
    assert not auth.verify_password("zle", hashed)
    assert not auth.verify_password("cokolwiek", None)  # konto bez hasła


def test_register_creates_account_and_player_and_logs_in(client):
    r = register(client, email=" Ala@Example.com ", nick="  Ala   Kot ")
    assert r.status_code == 303 and r.headers["location"] == "/"
    users, players = _rows(client)
    assert len(users) == 1 and len(players) == 1
    user, player = users[0], players[0]
    assert user.email == "ala@example.com"
    assert user.password_hash and user.password_hash != PASSWORD
    assert user.google_sub is None
    assert user.privacy_version == PRIVACY_VERSION
    assert player.user_id == user.id and player.created_by_user_id == user.id
    assert player.nick == "Ala Kot" and player.nick_norm == "ala kot"
    assert client.get("/").status_code == 200           # sesja działa


def test_session_cookie_is_httponly_lax_14_days(client):
    cookie = register(client).headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert "max-age=1209600" in cookie


@pytest.mark.parametrize("kwargs, error", [
    ({"invite": "zly-kod"}, "invite"),
    ({"password": "krotkie"}, "short"),
    ({"password2": "inne-haslo"}, "mismatch"),
    ({"password": "x" * 73}, "long"),
    ({"nick": "A"}, "nick_length"),
    ({"nick": "x" * 21}, "nick_length"),
    ({"nick": "<b>Ala</b>"}, "nick_chars"),
    ({"privacy": False}, "privacy"),
])
def test_register_rejects_bad_input_and_creates_nothing(client, kwargs, error):
    r = register(client, **kwargs)
    assert r.status_code == 303
    assert r.headers["location"] == f"/register?error={error}"
    assert _rows(client) == ([], [])


def test_register_rejects_duplicate_email(client):
    register(client)
    client.cookies.clear()
    r = register(client, email="ALA@example.com", nick="Inny")
    assert r.headers["location"] == "/register?error=taken"
    assert len(_rows(client)[0]) == 1


def test_register_rejects_taken_nick_ignoring_case_and_polish_letters(client):
    register(client, nick="Łukasz")
    client.cookies.clear()
    r = register(client, email="ola@example.com", nick="lukasz")
    assert r.headers["location"] == "/register?error=nick_taken"
    users, players = _rows(client)
    assert len(users) == 1 and len(players) == 1        # bez gracza nie ma też konta


def test_register_disabled_without_invite_code(client, monkeypatch):
    monkeypatch.setattr("app.routers.auth.INVITE_CODE", "")
    assert client.get("/register").status_code == 503
    assert register(client).status_code == 503


def test_invite_code_guessing_is_throttled(client):
    for _ in range(auth.MAX_INVITE_ATTEMPTS):
        register(client, invite="zly-kod")
    # po limicie blokada działa nawet z dobrym kodem
    assert register(client).headers["location"] == "/register?error=locked"
    assert _rows(client) == ([], [])


def test_login_logout_roundtrip(client):
    register(client)
    r = client.post("/logout")
    assert r.status_code == 303 and r.headers["location"] == "/login"
    assert client.get("/").headers["location"] == "/login"
    r = login(client, email=" ALA@example.com")
    assert r.status_code == 303 and r.headers["location"] == "/"
    assert client.get("/").status_code == 200


def test_login_wrong_password(client):
    register(client)
    client.cookies.clear()
    assert login(client, password="zle-haslo").headers["location"] == "/login?error=bad"
    assert login(client, email="nikt@example.com").headers["location"] == "/login?error=bad"
    assert client.get("/").headers["location"] == "/login"


def test_login_lockout_after_failed_attempts(client):
    register(client)
    client.cookies.clear()
    for _ in range(auth.MAX_FAILED_ATTEMPTS):
        login(client, password="zle-haslo")
    assert login(client).headers["location"] == "/login?error=locked"


def test_passwordless_account_cannot_log_in_with_password(client):
    db = client.session_factory()
    db.add(User(email="g@example.com", password_hash=None, google_sub="g-1"))
    db.commit()
    db.close()
    r = login(client, email="g@example.com", password="cokolwiek1")
    assert r.headers["location"] == "/login?error=bad"


def test_login_page(client):
    t = client.get("/login").text
    assert client.get("/login").status_code == 200
    assert 'action="/login"' in t and 'href="/register"' in t
    assert 'href="/prywatnosc"' in t
    assert "Dart Krasnal — logowanie" in t


def test_login_page_shows_error_message(client):
    t = client.get("/login?error=bad").text
    assert "Nieprawidłowy e-mail lub hasło." in t


def test_register_page_asks_for_nick_and_privacy(client):
    t = client.get("/register").text
    for name in ("email", "nick", "password", "password2", "invite_code", "privacy"):
        assert f'name="{name}"' in t, name
    assert 'href="/prywatnosc"' in t


def test_auth_pages_use_palette_and_no_external_resources(client):
    for path in ("/login", "/register"):
        t = client.get(path).text
        assert "#141414" in t and "#F1E4C3" in t, path
        assert "<script src" not in t.lower(), path
        assert re.findall(r'(?:src|href|action)="(https?://[^"]*)"', t) == [], path
