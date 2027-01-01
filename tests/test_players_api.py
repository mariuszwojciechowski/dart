"""T09.1 — API graczy i gości."""
import json

from sqlalchemy import select

from app.config import ADMIN_EMAIL
from app.models import Player, PlayerLog, UsageDaily
from app.services import players
from conftest import register


def _player(db, nick):
    return db.scalar(select(Player).where(Player.nick == nick))


def _register_ola(client):
    client.post("/logout")
    assert register(client, email="ola@example.com", nick="Ola").status_code == 303


def test_players_api_requires_login(client):
    assert client.get("/api/players").status_code == 401


def test_player_list_profile_and_guest_creation(client):
    register(client)
    response = client.get("/api/players")
    assert response.status_code == 200
    assert response.json() == [{"id": 1, "nick": "Ala", "initials": "AL",
                                "is_guest": False, "is_me": True, "can_edit": True,
                                "prefs": {"order": [], "doubles": [], "show_route": True, "input": "keys"},
                                "avatar_url": None}]
    created = client.post("/api/players", json={"nick": "Tomek"})
    assert created.status_code == 201
    guest = created.json()
    assert guest["is_guest"] and guest["can_edit"]
    db = client.session_factory()
    row = db.get(Player, guest["id"])
    assert row.user_id is None and row.created_by_user_id == 1
    db.close()
    assert client.get(f"/api/players/{guest['id']}").json() == guest


def test_guest_and_nick_validation_errors(client):
    register(client)
    assert client.post("/api/players", json={"nick": "Tomek"}).status_code == 201
    duplicate = client.post("/api/players", json={"nick": "tomek"})
    assert duplicate.status_code == 409
    assert duplicate.json() == {"error": "nick_taken", "message": "Ten nick jest już zajęty — wybierz inny."}
    short = client.post("/api/players", json={"nick": "T"})
    assert short.status_code == 422 and short.json()["error"] == "nick_length"
    cyrillic = client.post("/api/players", json={"nick": "Тимур"})
    assert cyrillic.status_code == 422 and cyrillic.json()["error"] == "nick_chars"
    assert len(client.get("/api/players").json()) == 2


def test_players_are_sorted_by_normalized_nick(client):
    register(client)
    for nick in ("Tomek", "bartek"):
        assert client.post("/api/players", json={"nick": nick}).status_code == 201
    assert [row["nick"] for row in client.get("/api/players").json()] == ["Ala", "bartek", "Tomek"]


def test_rename_logs_before_after_and_frees_old_nick(client):
    register(client)
    own_id = client.get("/api/players").json()[0]["id"]
    response = client.patch(f"/api/players/{own_id}", json={"nick": "Alicja"})
    assert response.status_code == 200 and response.json()["nick"] == "Alicja"
    db = client.session_factory()
    log = db.scalar(select(PlayerLog))
    assert log.action == "rename" and json.loads(log.before) == {"nick": "Ala"}
    assert json.loads(log.after) == {"nick": "Alicja"} and log.by_user_id == 1
    db.close()
    assert client.post("/api/players", json={"nick": "Ala"}).status_code == 201


def test_same_normalized_nick_is_allowed_and_logged_when_spelling_changes(client):
    register(client)
    own_id = client.get("/api/players").json()[0]["id"]
    assert client.patch(f"/api/players/{own_id}", json={"nick": "ALA"}).json()["nick"] == "ALA"
    db = client.session_factory()
    assert db.scalar(select(PlayerLog)).action == "rename"
    db.close()


def test_guest_edit_permissions_and_admin_override(client, monkeypatch):
    monkeypatch.setattr(players, "ADMIN_EMAIL", "admin@example.com")
    register(client)
    guest = client.post("/api/players", json={"nick": "Tomek"}).json()
    own_id = client.get("/api/players").json()[0]["id"]
    _register_ola(client)
    renamed = client.patch(f"/api/players/{guest['id']}", json={"nick": "Tomasz"})
    assert renamed.status_code == 200
    db = client.session_factory()
    logs = list(db.scalars(select(PlayerLog).order_by(PlayerLog.id)))
    assert logs[0].by_user_id == 2
    db.close()
    before = len(logs)
    denied = client.patch(f"/api/players/{own_id}", json={"nick": "Alicja"})
    assert denied.status_code == 403
    db = client.session_factory()
    assert len(list(db.scalars(select(PlayerLog)))) == before
    db.close()
    assert client.patch(f"/api/players/{guest['id']}", json={"nick": "Ala"}).status_code == 409
    client.post("/logout")
    register(client, email="admin@example.com", nick="Admin")
    assert client.patch(f"/api/players/{own_id}", json={"nick": "Ala2"}).status_code == 200


def test_deleted_or_merged_players_are_hidden_and_not_found(client):
    register(client)
    one = client.post("/api/players", json={"nick": "Jeden"}).json()
    two = client.post("/api/players", json={"nick": "Dwa"}).json()
    db = client.session_factory()
    p1, p2 = db.get(Player, one["id"]), db.get(Player, two["id"])
    from datetime import datetime
    p1.deleted_at = datetime(2027, 1, 1)
    p2.merged_into_player_id = one["id"]
    db.commit(); db.close()
    ids = {row["id"] for row in client.get("/api/players").json()}
    assert one["id"] not in ids and two["id"] not in ids
    for player in (one, two):
        assert client.get(f"/api/players/{player['id']}").status_code == 404
        assert client.patch(f"/api/players/{player['id']}", json={"nick": "Nowy"}).status_code == 404


def test_other_player_profile_is_readable_but_not_editable(client):
    register(client)
    own = client.get("/api/players").json()[0]
    _register_ola(client)
    response = client.get(f"/api/players/{own['id']}")
    assert response.status_code == 200
    assert not response.json()["is_me"] and not response.json()["can_edit"]


def test_usage_events_are_recorded(client):
    register(client)
    client.post("/api/players", json={"nick": "Tomek"})
    own_id = client.get("/api/players").json()[0]["id"]
    client.patch(f"/api/players/{own_id}", json={"nick": "Alicja"})
    db = client.session_factory()
    events = {row.event: row.count for row in db.scalars(select(UsageDaily))}
    db.close()
    assert events["guest_added"] == 1 and events["nick_changed"] == 1


def test_players_ui_and_privacy_note(client):
    register(client)
    home = client.get("/").text
    assert "Dodaj gościa" in home and "Lista graczy, goście i profile" not in home
    privacy = client.get("/prywatnosc").text
    assert '<h2 id="goscie">Goście</h2>' in privacy
    assert "w profilu." in privacy and "w profilu <span class=\"soon\">" not in privacy
    guests = privacy.split('<h2 id="goscie">', 1)[1].split("</p>", 1)[0]
    assert "Gości może edytować każdy" in guests and "(wkrótce)" not in guests   # T09.3 zdjęło znacznik
