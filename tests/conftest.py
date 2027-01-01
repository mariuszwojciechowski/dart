"""Konfiguracja testów — ładuje się przed importem `app.main`.

Ustawia `DART_DEBUG=1`: od T06 SessionMiddleware bez tego wymaga HTTPS,
a TestClient po HTTP gubi ciasteczka `Secure` (każdy request po zalogowaniu
dostaje wtedy 401)."""
import os

os.environ.setdefault("DART_DEBUG", "1")
