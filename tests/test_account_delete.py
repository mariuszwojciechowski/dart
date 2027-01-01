"""T09.4 — usunięcie własnego konta: konto znika, gracz zostaje gościem.
Testy akceptacyjne z karty T09.4: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
import io
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select

from app.main import app
from app.models import Player, PlayerLog, UsageDaily, User
from conftest import login, register

ADMIN = "admin@example.com"


@pytest.fixture(autouse=True)
def _env(client, tmp_path, monkeypatch):
    monkeypatch.setattr("app.config.DATA_DIR", tmp_path / "data")
    monkeypatch.setattr("app.deps.ADMIN_EMAIL", ADMIN)
    monkeypatch.setattr("app.services.players.ADMIN_EMAIL", ADMIN)
    return tmp_path / "data" / "avatars"


def _delete(client, nick="Ala"):
    return client.post("/api/account/delete", json={"confirm_nick": nick})


def _player(client, nick):
    db = client.session_factory()
    try:
        return db.scalar(select(Player).where(Player.nick == nick))
    finally:
        db.close()


def _jpeg():
    buf = io.BytesIO()
    Image.new("RGB", (300, 300), (10, 120, 10)).save(buf, format="JPEG")
    return buf.getvalue()


def _play(client, ala_id):
    client.post("/api/players", json={"nick": "Tomek"})
    tomek = next(p["id"] for p in client.get("/api/players").json() if p["nick"] == "Tomek")
    body = {"client_id": str(uuid4()), "rules": {"start_score": 101},
            "players": [{"player_id": pid, "set_id": client.get(f"/api/players/{pid}/sets").json()[0]["id"]}
                        for pid in (ala_id, tomek)]}
    mid = client.post("/api/matches", json=body).json()["id"]
    client.post(f"/api/matches/{mid}/darts", json={"seg": 20, "ring": "S", "client_seq": 1})
    return mid


def test_1_2_4_delete_account_anonymizes_and_logs_out(client, _env):
    register(client)
    me = next(p for p in client.get("/api/players").json() if p["is_me"])
    client.post("/api/players/me/avatar", files={"file": ("a.jpg", _jpeg(), "image/jpeg")})
    _play(client, me["id"])
    assert list(_env.glob(f"{me['id']}-*.webp"))
    r = _delete(client)
    assert r.status_code == 200 and r.json() == {"redirect": "/login"}
    db = client.session_factory()
    user = db.scalar(select(User))
    assert user.email == f"deleted-{user.id}@invalid"
    assert user.password_hash is None and user.google_sub is None
    player = db.get(Player, me["id"])
    assert player.user_id is None and player.avatar_version is None
    assert db.scalar(select(PlayerLog).where(PlayerLog.action == "account_delete")) is not None
    db.close()
    assert not list(_env.glob(f"{me['id']}-*.webp"))
    assert client.get("/api/players").status_code == 401                      # test 2
    r = login(client)                                                        # test 4: jak złe hasło
    assert r.status_code == 303 and r.headers["location"] == "/login?error=bad"
    assert client.get("/api/players").status_code == 401


def test_3_other_browser_is_logged_out(client):
    register(client)
    second = TestClient(app, follow_redirects=False)
    second.session_factory = client.session_factory
    assert login(second).status_code == 303
    assert second.get("/api/players").status_code == 200
    assert _delete(client).status_code == 200
    assert second.get("/api/players").status_code == 401


def test_5_guest_remains_visible_with_history(client):
    register(client)
    me = next(p for p in client.get("/api/players").json() if p["is_me"])
    mid = _play(client, me["id"])
    _delete(client)
    client.post("/logout")
    register(client, email="bartek@example.com", nick="Bartek")
    ala = next(p for p in client.get("/api/players").json() if p["nick"] == "Ala")
    assert ala["is_guest"] is True and ala["id"] == me["id"]
    assert client.get(f"/api/matches/{mid}").status_code == 200


def test_6_old_email_can_register_again(client):
    register(client)
    old_id = _player(client, "Ala").id
    _delete(client)
    client.post("/logout")
    assert register(client, email="ala@example.com", nick="Ala2").status_code in (200, 303)
    assert _player(client, "Ala2").id != old_id


def test_7_wrong_confirm_changes_nothing(client):
    register(client)
    r = _delete(client, "ktos")
    assert r.status_code == 422 and r.json()["error"] == "bad_confirm"
    assert client.get("/api/players").status_code == 200
    db = client.session_factory()
    assert db.scalar(select(User)).email == "ala@example.com"
    db.close()


def test_8_google_account_without_password(client):
    register(client)
    db = client.session_factory()
    user = db.scalar(select(User))
    user.password_hash, user.google_sub = None, "sub-123"
    db.commit(); db.close()
    assert _delete(client).status_code == 200
    db = client.session_factory()
    assert db.scalar(select(User)).google_sub is None
    db.close()


def test_9_admin_cannot_delete_account(client):
    register(client, email=ADMIN, nick="Szef")
    r = _delete(client, "Szef")
    assert r.status_code == 409 and r.json()["error"] == "admin_account"
    assert client.get("/api/players").status_code == 200


def test_10_privacy_note_has_no_soon(client):
    assert "wkrótce" not in client.get("/prywatnosc").text


def test_11_counter(client):
    register(client)
    _delete(client)
    db = client.session_factory()
    assert db.scalar(select(UsageDaily.count).where(UsageDaily.event == "account_deleted")) == 1
    db.close()


def test_t09_6_delete_clears_shell_cache_once(client):
    """T09.6: usunięcie konta czyści cache powłoki (jedna funkcja, wspólna z „Wyloguj")."""
    register(client)
    page = client.get("/").text
    assert page.count('caches.delete("dart-shell")') == 1
    body = page.split("function deleteAccountSection", 1)[1].split("\nfunction ", 1)[0]
    assert "clearShellCache()" in body
    assert body.index("clearShellCache()") < body.index("location = result.redirect")
