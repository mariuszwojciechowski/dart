"""Konfiguracja testów — ładuje się przed importem `app.main`.

- `DART_DEBUG=1`: SessionMiddleware bez tego wymaga HTTPS, a TestClient po
  HTTP gubi ciasteczka `Secure` (każdy request po zalogowaniu dostaje 401).
- `DART_DATA` → katalog tymczasowy: start aplikacji (`with TestClient(app)`)
  tworzy bazę — nie w `data/` repo.

Fixture `client`: aplikacja na czystej bazie w `tmp_path` (podmiana
zależności `db_session`), kod zaproszenia `INVITE`, wyzerowane blokady.
`register` / `login` — pomocnicze, importowane przez testy z `conftest`.
"""
import os
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ.setdefault("DART_DEBUG", "1")
os.environ["DART_DATA"] = tempfile.mkdtemp(prefix="dart-test-")

INVITE = "test-invite-code"
PASSWORD = "tajnehaslo1"


@pytest.fixture
def client(tmp_path, monkeypatch):
    from app import auth
    from app.db import Base, db_session
    from app.main import app       # importuje też modele — create_all je widzi

    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr("app.routers.auth.INVITE_CODE", INVITE)
    auth._failed.clear()                      # blokady są globalne w procesie
    auth._invite_throttle.attempts.clear()

    def _override():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[db_session] = _override
    # follow_redirects=False: chcemy widzieć 303 i Location, nie stronę docelową
    with TestClient(app, follow_redirects=False) as c:
        c.session_factory = SessionLocal
        yield c
    app.dependency_overrides.clear()


def register(client, email="ala@example.com", nick="Ala", password=PASSWORD,
             password2=None, invite=INVITE, privacy=True):
    data = {"email": email, "nick": nick, "password": password,
            "password2": password if password2 is None else password2,
            "invite_code": invite}
    if privacy:
        data["privacy"] = "true"
    return client.post("/register", data=data)


def login(client, email="ala@example.com", password=PASSWORD):
    return client.post("/login", data={"email": email, "password": password})
