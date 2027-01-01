"""T08c — podpisane sesje i ich unieważnianie."""
from types import SimpleNamespace

from sqlalchemy import create_engine, text

from app import auth
from app.db import _migrate
from app.models import User


def _create_user(client):
    db = client.session_factory()
    try:
        user = User(email="sesja@example.com", password_hash="hash")
        db.add(user)
        db.commit()
        return user.id
    finally:
        db.close()


def test_session_without_version_is_accepted_for_version_zero(client):
    user_id = _create_user(client)
    request = SimpleNamespace(session={"user_id": user_id})
    db = client.session_factory()
    try:
        user = auth.user_from_session(request, db)
    finally:
        db.close()
    assert user is not None and user.id == user_id
    assert request.session == {"user_id": user_id}


def test_end_other_sessions_invalidates_old_cookie_and_keeps_new_one(client):
    user_id = _create_user(client)
    old_request = SimpleNamespace(session={"user_id": user_id, "sv": 0})
    db = client.session_factory()
    try:
        user = db.get(User, user_id)
        auth.end_other_sessions(user)
        db.commit()
        assert user.session_version == 1
        assert auth.user_from_session(old_request, db) is None
        assert old_request.session == {}

        new_request = SimpleNamespace(session={"user_id": user_id, "sv": 1})
        assert auth.user_from_session(new_request, db).id == user_id
    finally:
        db.close()


def test_login_user_stores_user_id_and_session_version(client):
    user_id = _create_user(client)
    db = client.session_factory()
    try:
        user = db.get(User, user_id)
        user.session_version = 4
        request = SimpleNamespace(session={})
        auth.login_user(request, user)
    finally:
        db.close()
    assert request.session == {"user_id": user_id, "sv": 4}


def test_migration_adds_session_version_to_old_user_table_twice(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'old-user.db'}")
    with engine.begin() as conn:
        conn.execute(text('CREATE TABLE "user" (id INTEGER PRIMARY KEY, email VARCHAR)'))
        conn.execute(text('INSERT INTO "user" (id, email) VALUES (1, "old@example.com")'))

    _migrate(engine)
    _migrate(engine)

    with engine.connect() as conn:
        columns = [row[1] for row in conn.execute(text('PRAGMA table_info("user")'))]
        version = conn.execute(
            text('SELECT session_version FROM "user" WHERE id = 1')).scalar_one()
    assert "session_version" in columns
    assert version == 0
