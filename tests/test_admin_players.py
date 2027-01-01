"""T09.2 — usuwanie gości, przywracanie i przejęcie przez puste konto (panel admina).
Testy akceptacyjne z karty T09.2: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
import json
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.models import Component, DartSet, Player, PlayerLog, UsageDaily
from conftest import login, register

ADMIN = "admin@example.com"


@pytest.fixture(autouse=True)
def _admin(monkeypatch):
    monkeypatch.setattr("app.deps.ADMIN_EMAIL", ADMIN)
    monkeypatch.setattr("app.services.players.ADMIN_EMAIL", ADMIN)


def _ids(client):
    return {p["nick"]: p["id"] for p in client.get("/api/players").json()}


def _guest(client, nick="Tomek"):
    return client.post("/api/players", json={"nick": nick}).json()["id"]


def _count(client, event):
    db = client.session_factory()
    try:
        return db.scalar(select(UsageDaily.count).where(UsageDaily.event == event)) or 0
    finally:
        db.close()


def _logs(client, player_id, action):
    db = client.session_factory()
    try:
        return list(db.scalars(select(PlayerLog).where(PlayerLog.player_id == player_id,
                                                       PlayerLog.action == action)))
    finally:
        db.close()


def _as(client, email, nick):
    client.post("/logout")
    r = register(client, email=email, nick=nick)
    assert r.status_code in (200, 303), r.text


def _play_dart(client, player_ids):
    """Mecz z podanymi graczami i jedna lotka — gracz przestaje być pusty."""
    body = {"client_id": str(uuid4()), "rules": {"start_score": 101},
            "players": [{"player_id": pid,
                         "set_id": client.get(f"/api/players/{pid}/sets").json()[0]["id"]}
                        for pid in player_ids]}
    mid = client.post("/api/matches", json=body).json()["id"]
    r = client.post(f"/api/matches/{mid}/darts", json={"seg": 20, "ring": "S", "client_seq": 1})
    assert r.status_code == 200, r.text


def test_1_3_4_delete_guest(client):
    register(client)
    tomek = _guest(client)
    assert client.delete(f"/api/players/{tomek}").status_code == 204
    assert "Tomek" not in _ids(client)
    log = _logs(client, tomek, "delete")
    assert len(log) == 1 and log[0].by_user_id == 1
    assert json.loads(log[0].before) == {"nick": "Tomek"}
    assert client.delete(f"/api/players/{tomek}").status_code == 404
    r = client.post("/api/players", json={"nick": "tomek"})
    assert r.status_code == 409 and r.json()["error"] == "nick_taken"
    assert _count(client, "guest_deleted") == 1


def test_2_account_player_cannot_be_deleted(client):
    register(client)
    client.post("/logout")
    register(client, email="bartek@example.com", nick="Bartek")
    bartek = _ids(client)["Bartek"]
    client.post("/logout")
    login(client)
    assert client.delete(f"/api/players/{bartek}").status_code == 403


def test_5_restore_is_admin_only(client):
    register(client)
    tomek = _guest(client)
    client.delete(f"/api/players/{tomek}")
    assert client.post(f"/api/admin/players/{tomek}/restore").status_code == 404
    _as(client, ADMIN, "Szef")
    assert client.post(f"/api/admin/players/{tomek}/restore").status_code == 200
    assert "Tomek" in _ids(client)
    assert len(_logs(client, tomek, "restore")) == 1
    again = client.post(f"/api/admin/players/{tomek}/restore")
    assert again.status_code == 409 and again.json()["error"] == "not_deleted"
    assert _count(client, "player_restored") == 1


def _setup_takeover(client):
    register(client)
    tomek = _guest(client)
    _as(client, "cezary@example.com", "Cezary")
    cezary = _ids(client)["Cezary"]
    _as(client, ADMIN, "Szef")
    return tomek, cezary


def test_6_takeover_gives_account_to_guest(client):
    tomek, cezary = _setup_takeover(client)
    r = client.post(f"/api/admin/players/{tomek}/takeover", json={"player_id": cezary})
    assert r.status_code == 200, r.text
    db = client.session_factory()
    cezary_user = db.scalar(select(Player.user_id).where(Player.id == tomek))
    assert cezary_user is not None and db.get(Player, cezary) is None
    assert db.scalar(select(func.count()).select_from(DartSet).where(DartSet.player_id == cezary)) == 0
    db.close()
    log = _logs(client, tomek, "takeover")[0]
    assert json.loads(log.before) == {"user_id": None}
    assert json.loads(log.after)["removed_player"] == {"id": cezary, "nick": "Cezary"}
    client.post("/logout")
    assert login(client, email="cezary@example.com").status_code in (200, 303)
    assert "Tomek" in client.get("/").text
    assert _count(client, "guest_taken_over") == 1


def test_7_takeover_of_player_who_played_is_refused(client):
    register(client)
    tomek = _guest(client)
    _as(client, "cezary@example.com", "Cezary")
    cezary = _ids(client)["Cezary"]
    other = _guest(client, "Dorota")
    _play_dart(client, [cezary, other])
    _as(client, ADMIN, "Szef")
    r = client.post(f"/api/admin/players/{tomek}/takeover", json={"player_id": cezary})
    assert r.status_code == 409 and r.json()["error"] == "not_empty"
    db = client.session_factory()
    assert db.get(Player, cezary) is not None and db.get(Player, tomek).user_id is None
    db.close()


def test_8_bad_takeover_targets(client):
    tomek, cezary = _setup_takeover(client)
    dorota = _guest(client, "Dorota")
    for guest, target in ((tomek, dorota), (cezary, cezary), (cezary, tomek)):
        r = client.post(f"/api/admin/players/{guest}/takeover", json={"player_id": target})
        assert r.status_code == 422 and r.json()["error"] == "bad_takeover", (guest, target)


def test_9_log_is_admin_only(client):
    register(client)
    tomek = _guest(client)
    assert client.get(f"/api/admin/players/{tomek}/log").status_code == 404
    assert client.get("/api/admin/players").status_code == 404
    _as(client, ADMIN, "Szef")
    assert client.get(f"/api/admin/players/{tomek}/log").json() == []


def test_10_admin_section_only_for_admin(client):
    register(client)
    # Tekst „Admin" występuje też w potwierdzeniu usunięcia gościa, więc sekcję poznajemy po id.
    assert 'id="admin-section"' not in client.get("/").text
    assert "adm-takeover" not in client.get("/").text
    _as(client, ADMIN, "Szef")
    html = client.get("/").text
    assert 'id="admin-section"' in html and "<h3>Admin</h3>" in html


def test_admin_list_shows_deleted_and_empty(client):
    tomek, cezary = _setup_takeover(client)
    rows = {row["nick"]: row for row in client.get("/api/admin/players").json()}
    assert rows["Tomek"]["is_guest"] is True and rows["Tomek"]["empty"] is None
    assert rows["Cezary"]["empty"] is True and rows["Szef"]["empty"] is True


def _merged_guest_into_account(client):
    """Konto A (Cezary), gość G scalony w A przez admina, gość H do przejęcia."""
    register(client)
    tomek = _guest(client)                      # H
    _as(client, "cezary@example.com", "Cezary")
    cezary = _ids(client)["Cezary"]
    gosia = _guest(client, "Gosia")             # G
    _as(client, ADMIN, "Szef")
    r = client.post(f"/api/players/{gosia}/merge", json={"into": cezary})
    assert r.status_code == 200, r.text
    return tomek, cezary, gosia


def _owned(client, cezary):
    db = client.session_factory()
    try:
        return (db.scalar(select(func.count()).select_from(DartSet).where(DartSet.player_id == cezary)),
                db.scalar(select(func.count()).select_from(Component).where(Component.player_id == cezary)))
    finally:
        db.close()


def test_t09_5_1_takeover_refused_after_guest_merged_into_account(client):
    tomek, cezary, gosia = _merged_guest_into_account(client)
    before = _owned(client, cezary)
    assert before[0] >= 2                       # zestaw domyślny Gosi jest teraz na koncie
    r = client.post(f"/api/admin/players/{tomek}/takeover", json={"player_id": cezary})
    assert r.status_code == 409 and r.json()["error"] == "not_empty"
    assert _owned(client, cezary) == before
    db = client.session_factory()
    assert db.get(Player, cezary) is not None and db.get(Player, tomek).user_id is None
    db.close()


def test_t09_5_2_undone_merge_does_not_block_takeover(client):
    tomek, cezary, gosia = _merged_guest_into_account(client)
    merge_id = client.get("/api/admin/merges").json()[0]["id"]
    assert client.post(f"/api/admin/merges/{merge_id}/undo").status_code == 200
    r = client.post(f"/api/admin/players/{tomek}/takeover", json={"player_id": cezary})
    assert r.status_code == 200, r.text
    db = client.session_factory()
    assert db.get(Player, tomek).user_id is not None
    assert db.scalar(select(func.count()).select_from(DartSet).where(DartSet.player_id == gosia)) >= 1
    db.close()


def test_t09_5_3_admin_list_shows_account_with_merged_guest_as_not_empty(client):
    tomek, cezary, gosia = _merged_guest_into_account(client)
    rows = {row["nick"]: row for row in client.get("/api/admin/players").json()}
    assert rows["Cezary"]["empty"] is False
