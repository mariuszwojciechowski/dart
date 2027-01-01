"""T06 — nicki i gracze (services/players.py, models.Player).
Testy akceptacyjne z karty T06: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.models import Player, User
from app.services import players


@pytest.fixture
def db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'players.db'}")
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    yield s
    s.close()


@pytest.mark.parametrize("raw, norm", [
    ("Łukasz", "lukasz"),
    ("ŁUKASZ", "lukasz"),
    ("  Zażółć   Gęślą ", "zazolc gesla"),
    ("Ala_Kot-2.0", "ala_kot-2.0"),
])
def test_nick_norm(raw, norm):
    assert players.nick_norm(raw) == norm


@pytest.mark.parametrize("nick, problem", [
    ("Al", None),
    ("x" * 20, None),
    ("Zażółć Gęślą", None),
    ("Ala Kot", None),
    ("A", "nick_length"),
    ("   A   ", "nick_length"),
    ("x" * 21, "nick_length"),
    ("ala@kot", "nick_chars"),
    ("<script>", "nick_chars"),
    ("a/b", "nick_chars"),
])
def test_nick_problem(nick, problem):
    assert players.nick_problem(nick) == problem


def test_create_player_and_find_by_user(db):
    user = User(email="a@example.com", password_hash="x")
    db.add(user)
    db.flush()
    p = players.create_player(db, "  Ala  ", user_id=user.id, created_by_user_id=user.id)
    db.commit()
    assert p.nick == "Ala" and p.nick_norm == "ala"
    assert players.player_of_user(db, user.id).id == p.id
    assert players.player_of_user(db, 999) is None


def test_guest_is_a_player_without_user(db):
    g = players.create_player(db, "Zenek", user_id=None, created_by_user_id=None)
    db.commit()
    assert g.id and g.user_id is None


def test_create_player_rejects_normalized_duplicate(db):
    players.create_player(db, "Łukasz", user_id=None, created_by_user_id=None)
    db.commit()
    with pytest.raises(players.NickTaken):
        players.create_player(db, "lukasz", user_id=None, created_by_user_id=None)


def test_database_enforces_unique_nick_norm(db):
    db.add(Player(nick="A", nick_norm="ab"))
    db.add(Player(nick="B", nick_norm="ab"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_database_enforces_one_player_per_user(db):
    user = User(email="a@example.com", password_hash="x")
    db.add(user)
    db.flush()
    db.add(Player(nick="A", nick_norm="a1", user_id=user.id))
    db.add(Player(nick="B", nick_norm="b1", user_id=user.id))
    with pytest.raises(IntegrityError):
        db.commit()


def test_models_have_columns_for_later_cards():
    assert {"id", "email", "password_hash", "google_sub", "privacy_version",
            "created_at"} <= set(User.__table__.c.keys())
    assert {"id", "nick", "nick_norm", "user_id", "created_by_user_id", "avatar_version",
            "prefs", "merged_into_player_id", "created_at",
            "deleted_at"} <= set(Player.__table__.c.keys())


@pytest.mark.parametrize("nick", ["Аla", "Ωla", "Al\u200b a", "Al١"])
def test_nick_problem_rejects_non_latin_and_invisible_characters(nick):
    assert players.nick_problem(nick) == "nick_chars"


@pytest.mark.parametrize("nick", ["Zoë", "José", "Müller", "Łukasz 2"])
def test_nick_problem_accepts_latin_letters_and_polish(nick):
    assert players.nick_problem(nick) is None


def test_clean_nick_normalizes_to_nfc():
    assert players.clean_nick("a\u0328la") == "\u0105la"
