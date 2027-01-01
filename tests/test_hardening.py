"""T04 — utwardzenie (app/middleware.py, main.install_hardening): nagłówki
bezpieczeństwa, CSRF po origin, filtr Host, limit rozmiaru awatara.
Testy akceptacyjne z karty T04: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
import importlib
import re
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import install_hardening
from app.middleware import CSP

AVATAR = "/api/players/me/avatar"


def _mini(**kw):
    """Mała aplikacja z tym samym zestawem middleware co produkcyjna."""
    app = FastAPI()

    @app.get("/ping")
    def ping():
        return {"ok": True}

    @app.post("/api/thing")
    def post_thing():
        return {"ok": True}

    @app.post(AVATAR)
    async def avatar():
        return {"ok": True}

    defaults = dict(debug=True, allowed_hosts=["*"], avatar_limit=1024)
    defaults.update(kw)
    install_hardening(app, **defaults)
    return TestClient(app)


def test_security_headers_present_and_hsts_only_outside_debug():
    r = _mini(debug=True).get("/ping")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["referrer-policy"] == "same-origin"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["permissions-policy"] == "camera=(self), geolocation=()"
    assert r.headers["content-security-policy"] == CSP
    assert "strict-transport-security" not in r.headers
    r = _mini(debug=False).get("/ping")
    assert r.headers["strict-transport-security"] == "max-age=31536000; includeSubDomains"


def test_csp_allows_google_login_and_nothing_else_external():
    assert "frame-ancestors 'none'" in CSP
    assert "default-src 'self'" in CSP
    # POST /auth/google odpowiada 302 na accounts.google.com — form-action musi to dopuścić
    assert "form-action 'self' https://accounts.google.com" in CSP
    # jedynym hostem spoza serwisu w całej CSP jest logowanie Google (nie Strava jak w fit)
    assert re.findall(r"https://[^ ;]+", CSP) == ["https://accounts.google.com"]


def test_real_app_pages_have_headers():
    from app.main import app
    with TestClient(app, follow_redirects=False) as c:
        for path in ("/", "/static/logo.svg"):
            r = c.get(path)
            assert r.status_code < 400, path   # od T06 `/` bez sesji to 303 — też ma nagłówki
            assert r.headers["content-security-policy"] == CSP, path
            assert r.headers["x-frame-options"] == "DENY", path


@pytest.mark.parametrize("headers", [
    {"origin": "https://evil.example"},
    {"referer": "https://evil.example/page"},
    {"sec-fetch-site": "cross-site", "origin": "http://testserver"},
    {"sec-fetch-site": "same-site"},
])
def test_csrf_rejects_foreign_origin(headers):
    r = _mini().post("/api/thing", headers=headers)
    assert r.status_code == 403
    assert "odrzucone" in r.json()["detail"]


@pytest.mark.parametrize("headers", [
    {},                                                        # curl / TestClient
    {"origin": "http://testserver"},                           # ta sama strona
    {"origin": "http://testserver", "sec-fetch-site": "same-origin"},   # przeglądarka
    {"sec-fetch-site": "none"},                                # wpisanie adresu ręcznie
    {"referer": "http://testserver/"},
])
def test_csrf_allows_same_origin(headers):
    assert _mini().post("/api/thing", headers=headers).status_code == 200


def test_csrf_ignores_safe_methods():
    assert _mini().get("/ping", headers={"origin": "https://evil.example"}).status_code == 200


def test_trusted_host_filter():
    c = _mini(allowed_hosts=["dart.example"])
    assert c.get("/ping", headers={"host": "dart.example"}).status_code == 200
    assert c.get("/ping", headers={"host": "evil.example"}).status_code == 400
    assert _mini(allowed_hosts=["*"]).get("/ping", headers={"host": "anything"}).status_code == 200


def test_avatar_body_limit_by_content_length():
    c = _mini(avatar_limit=1024)
    r = c.post(AVATAR, content=b"x" * 2048,
               headers={"content-type": "application/octet-stream"})
    assert r.status_code == 413 and "za duży" in r.json()["detail"]
    r = c.post(AVATAR, content=b"x" * 100,
               headers={"content-type": "application/octet-stream"})
    assert r.status_code == 200
    # inne ścieżki bez limitu
    assert c.post("/api/thing", content=b"x" * 2048).status_code == 200


def test_avatar_limit_is_2_mb():
    from app.config import MAX_AVATAR_BYTES
    assert MAX_AVATAR_BYTES == 2 * 1024 * 1024


@pytest.mark.parametrize("raw, expected", [
    (None, ["*"]),
    ("", ["*"]),
    ("dart.krasnal.cc,localhost,127.0.0.1", ["dart.krasnal.cc", "localhost", "127.0.0.1"]),
    # Tak wygląda linia w /etc/dart/env z setup-vm.sh 0.1.x: systemd nie usuwa
    # komentarza z końca linii, więc trafia on do wartości zmiennej.
    ("dart.krasnal.cc,localhost,127.0.0.1   # localhost: health check deploy.sh",
     ["dart.krasnal.cc", "localhost", "127.0.0.1"]),
])
def test_allowed_hosts_parsing(monkeypatch, raw, expected):
    import app.config as config
    if raw is None:
        monkeypatch.delenv("DART_ALLOWED_HOSTS", raising=False)
    else:
        monkeypatch.setenv("DART_ALLOWED_HOSTS", raw)
    try:
        assert importlib.reload(config).ALLOWED_HOSTS == expected
    finally:
        monkeypatch.undo()
        importlib.reload(config)


def test_setup_vm_env_file_has_no_inline_comments():
    """Plik env czyta systemd: komentarz na końcu linii staje się częścią wartości."""
    setup = (Path(__file__).resolve().parent.parent / "deploy" / "setup-vm.sh").read_text()
    env_block = setup.split('cat > "$ENV_FILE" <<ENV', 1)[1].split("\nENV\n", 1)[0]
    for line in env_block.splitlines():
        if line.startswith("DART_"):
            assert "#" not in line, line
