"""T07 — PWA: manifest, service worker, ikony, inicjały.
Testy akceptacyjne z karty T07: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
import json
import os
import struct

import pytest
from fastapi.testclient import TestClient

from app.config import BASE_DIR
from app.deps import STATIC_DIR
from app.main import app
from app.services.players import initials

client = TestClient(app)     # bez logowania: pliki PWA są publiczne


def _png_size(data: bytes) -> tuple[int, int]:
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


def test_manifest():
    r = client.get("/manifest.webmanifest")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/manifest+json")
    m = json.loads(r.text)
    assert m["name"] == "Dart Krasnal" and m["short_name"] == "Dart"
    assert m["start_url"] == "/" and m["scope"] == "/"
    assert m["display"] == "standalone" and m["lang"] == "pl-PL"
    assert m["theme_color"] == m["background_color"] == "#141414"
    purposes = {(i["sizes"], i.get("purpose", "any")) for i in m["icons"]}
    assert {("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")} <= purposes


def test_manifest_icons_exist_with_declared_sizes():
    for icon in json.loads(client.get("/manifest.webmanifest").text)["icons"]:
        r = client.get(icon["src"])
        assert r.status_code == 200, icon["src"]
        w, h = _png_size(r.content)
        assert f"{w}x{h}" == icon["sizes"], icon["src"]


def test_favicon_and_apple_touch_icon():
    assert _png_size((STATIC_DIR / "icons" / "favicon-32.png").read_bytes()) == (32, 32)
    assert _png_size((STATIC_DIR / "icons" / "apple-touch-icon.png").read_bytes()) == (180, 180)


def test_service_worker():
    r = client.get("/sw.js")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/javascript")
    assert r.headers["service-worker-allowed"] == "/"
    assert 'method !== "GET"' in r.text      # duże POST-y idą poza workerem
    assert "caches" in r.text and "/api/" in r.text     # T15b.2: powłoka w cache, API nigdy
    assert 'pathname === "/"' in r.text                 # T17.5: do cache tylko `/` i /static/*


def test_icon_script_is_kept():
    script = BASE_DIR / "design" / "make-icons.sh"
    assert script.exists() and os.access(script, os.X_OK)


@pytest.mark.parametrize("nick, expected", [
    ("Ala", "AL"), ("Ala Kot", "AK"), ("  łukasz  wielki ", "ŁW"), ("x9", "X9"),
])
def test_initials(nick, expected):
    assert initials(nick) == expected
