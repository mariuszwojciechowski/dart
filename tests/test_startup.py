"""T06 — start aplikacji: sekret sesji i baza z prawami tylko dla właściciela.
Testy akceptacyjne z karty T06: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
import os
import sqlite3
import stat

import pytest
from fastapi.testclient import TestClient

from app.config import DATA_DIR, DB_PATH, DEV_SECRET_KEY
from app.main import app, check_secrets


def test_production_refuses_default_secret():
    with pytest.raises(RuntimeError, match="DART_SECRET_KEY"):
        check_secrets(debug=False, secret_key=DEV_SECRET_KEY)
    check_secrets(debug=False, secret_key="x" * 48)     # własny sekret — start
    check_secrets(debug=True, secret_key=DEV_SECRET_KEY)  # dev — start


def test_startup_creates_database_with_tables_and_private_permissions():
    with TestClient(app):
        pass
    assert DB_PATH.exists()
    with sqlite3.connect(DB_PATH) as conn:
        tables = {row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"user", "player"} <= tables
    if os.name == "posix":
        assert stat.S_IMODE(DB_PATH.stat().st_mode) == 0o600
        assert stat.S_IMODE(DATA_DIR.stat().st_mode) == 0o700
