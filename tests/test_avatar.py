"""T10 — awatar ze zdjęcia: przetwarzanie, serwowanie, usuwanie.
Testy akceptacyjne z karty T10: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
import io

import pytest
from PIL import Image
from sqlalchemy import select

from app.models import PlayerLog, UsageDaily
from conftest import login, register

ADMIN = "admin@example.com"
AVATAR = "/api/players/me/avatar"


@pytest.fixture(autouse=True)
def _env(client, tmp_path, monkeypatch):
    monkeypatch.setattr("app.config.DATA_DIR", tmp_path / "data")
    monkeypatch.setattr("app.deps.ADMIN_EMAIL", ADMIN)
    monkeypatch.setattr("app.services.players.ADMIN_EMAIL", ADMIN)
    return tmp_path / "data" / "avatars"


def _jpeg(size=(800, 600), exif=True, color=(200, 30, 30)) -> bytes:
    img = Image.new("RGB", size, color)
    buf = io.BytesIO()
    if exif:
        data = Image.Exif()
        data[0x010F] = "TestCam"
        data[0x8825] = {1: "N", 2: (52.0, 13.0, 0.0), 3: "E", 4: (21.0, 0.0, 0.0)}   # GPS
        img.save(buf, format="JPEG", exif=data)
    else:
        img.save(buf, format="JPEG")
    return buf.getvalue()


def _upload(client, data, name="a.jpg", mime="image/jpeg"):
    return client.post(AVATAR, files={"file": (name, data, mime)})


def _me(client):
    return next(p for p in client.get("/api/players").json() if p["is_me"])


def _count(client, event):
    db = client.session_factory()
    try:
        return db.scalar(select(UsageDaily.count).where(UsageDaily.event == event)) or 0
    finally:
        db.close()


def test_1_upload_is_square_webp_without_exif(client, _env):
    register(client)
    r = _upload(client, _jpeg())
    assert r.status_code == 200, r.text
    me = _me(client)
    assert r.json()["avatar_url"].endswith("?v=1") and me["avatar_url"].endswith("?v=1")
    path = _env / f"{me['id']}-1.webp"
    img = Image.open(path)
    assert img.format == "WEBP" and img.size == (256, 256)
    assert not img.getexif() and b"Exif" not in path.read_bytes()
    assert _count(client, "avatar_uploaded") == 1


def test_2_second_upload_bumps_version_and_removes_old_file(client, _env):
    register(client)
    _upload(client, _jpeg())
    pid = _me(client)["id"]
    assert _upload(client, _jpeg(color=(10, 10, 200))).status_code == 200
    assert _me(client)["avatar_url"].endswith("?v=2")
    assert not (_env / f"{pid}-1.webp").exists() and (_env / f"{pid}-2.webp").exists()


def test_3_serving_versions_and_login(client):
    register(client)
    _upload(client, _jpeg()); _upload(client, _jpeg())
    pid = _me(client)["id"]
    ok = client.get(f"/api/players/{pid}/avatar?v=2")
    assert ok.status_code == 200 and ok.headers["content-type"] == "image/webp"
    assert "immutable" in ok.headers["cache-control"]
    assert client.get(f"/api/players/{pid}/avatar?v=1").status_code == 404
    assert client.get(f"/api/players/{pid}/avatar").status_code == 404
    client.post("/logout")
    assert client.get(f"/api/players/{pid}/avatar?v=2").status_code == 401


def test_4_text_file_is_bad_image(client):
    register(client)
    r = _upload(client, b"to nie jest obraz", "a.txt", "text/plain")
    assert r.status_code == 422 and r.json()["error"] == "bad_image"


def test_5_body_over_limit_is_413_from_middleware(client):
    register(client)
    r = client.post(AVATAR, content=b"x" * (2 * 1024 * 1024 + 10),
                    headers={"content-type": "multipart/form-data; boundary=b"})
    assert r.status_code == 413


def test_6_heic(client):
    import pillow_heif  # noqa: F401  (rejestruje zapis HEIF)
    buf = io.BytesIO()
    try:
        Image.new("RGB", (300, 200), (0, 120, 0)).save(buf, format="HEIF")
    except Exception as exc:                      # pragma: no cover
        pytest.skip(f"pillow_heif nie zapisuje HEIC w tym środowisku: {exc}")
    register(client)
    assert _upload(client, buf.getvalue(), "a.heic", "image/heic").status_code == 200


def test_7_delete_own_avatar(client, _env):
    register(client)
    _upload(client, _jpeg())
    pid = _me(client)["id"]
    assert client.delete(AVATAR).status_code == 204
    assert not list(_env.glob(f"{pid}-*.webp"))
    assert _me(client)["avatar_url"] is None
    assert _count(client, "avatar_deleted") == 1


def test_8_admin_deletes_avatar(client, _env):
    register(client)
    _upload(client, _jpeg())
    ala = _me(client)["id"]
    client.post("/logout")
    register(client, email="bartek@example.com", nick="Bartek")
    bartek = _me(client)["id"]
    assert client.delete(f"/api/admin/players/{ala}/avatar").status_code == 404      # nie-admin
    client.post("/logout")
    register(client, email=ADMIN, nick="Szef")
    assert client.delete(f"/api/admin/players/{ala}/avatar").status_code == 204
    assert not list(_env.glob(f"{ala}-*.webp"))
    assert client.delete(f"/api/admin/players/{bartek}/avatar").status_code == 404   # bez zdjęcia
    db = client.session_factory()
    assert db.scalar(select(PlayerLog).where(PlayerLog.player_id == ala,
                                             PlayerLog.action == "avatar_delete")) is not None
    db.close()
    assert _count(client, "avatar_deleted") == 1


def test_9_guest_has_no_avatar(client):
    register(client)
    client.post("/api/players", json={"nick": "Tomek"})
    guest = next(p for p in client.get("/api/players").json() if p["is_guest"])
    assert guest["avatar_url"] is None


def test_10_privacy_note_drops_soon_marker(client):
    t = client.get("/prywatnosc").text
    assert "wkrótce, opcjonalnie" not in t and "(opcjonalnie)" in t


def test_oversized_pixels_are_rejected(client, monkeypatch):
    register(client)
    monkeypatch.setattr("app.services.avatars.Image.MAX_IMAGE_PIXELS", 1000)
    r = _upload(client, _jpeg((100, 100)))
    assert r.status_code == 422 and r.json()["error"] == "bad_image"


def test_match_players_carry_avatar_url(client):
    register(client)
    client.post("/api/players", json={"nick": "Tomek"})
    _upload(client, _jpeg())
    players = client.get("/api/players").json()
    body = {"client_id": "11111111-1111-1111-1111-111111111111", "rules": {},
            "players": [{"player_id": p["id"],
                         "set_id": client.get(f"/api/players/{p['id']}/sets").json()[0]["id"]}
                        for p in players]}
    match = client.post("/api/matches", json=body).json()
    by_id = {p["player_id"]: p for p in match["players"]}
    me = next(p for p in players if p["is_me"])
    assert by_id[me["id"]]["avatar_url"].endswith("?v=1")
