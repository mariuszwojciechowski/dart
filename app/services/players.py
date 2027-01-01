"""Gracze i nicki. Warstwa wolna od FastAPI: błędy zgłasza wyjątkami
domenowymi, nigdy HTTPException."""
import json
import unicodedata

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.games.route import RoutePreferences
from ..config import ADMIN_EMAIL
from ..models import Player
from . import sets as sets_service

NICK_MIN = 2
NICK_MAX = 20


# Preferencje trasy (T13b): `player.prefs` to JSON {"order", "doubles", "show_route"}.
DEFAULT_PREFS = {"order": [], "doubles": [], "show_route": True}


def validate_prefs(data) -> dict:
    """Pełny, poprawny kształt preferencji albo ValueError (walidację listy robi silnik)."""
    if (not isinstance(data, dict) or set(data) != set(DEFAULT_PREFS)
            or not isinstance(data["show_route"], bool)
            or not isinstance(data["order"], list) or not isinstance(data["doubles"], list)
            or not all(isinstance(item, str) for item in data["order"] + data["doubles"])):
        raise ValueError("bad prefs shape")
    RoutePreferences(order=tuple(data["order"]), preferred_doubles=tuple(data["doubles"]))
    return {"order": list(data["order"]), "doubles": list(data["doubles"]),
            "show_route": data["show_route"]}


def read_prefs(player: Player) -> dict:
    """Preferencje gracza; puste albo zepsute dają domyślne, nigdy wyjątek."""
    try:
        return validate_prefs(json.loads(player.prefs)) if player.prefs else dict(DEFAULT_PREFS)
    except (ValueError, TypeError):
        return dict(DEFAULT_PREFS)


def route_preferences(player: Player) -> RoutePreferences:
    prefs = read_prefs(player)
    return RoutePreferences(order=tuple(prefs["order"]), preferred_doubles=tuple(prefs["doubles"]))


class NickTaken(Exception):
    """Nick (po normalizacji) ma już inny gracz — także gość albo usunięty gość."""


def clean_nick(nick: str) -> str:
    """Nick zapisany w NFC, bez spacji na brzegach i podwójnych w środku."""
    return " ".join(unicodedata.normalize("NFC", nick).split())


def nick_norm(nick: str) -> str:
    """Klucz unikalności: małe litery, bez znaków diakrytycznych, pojedyncze
    spacje. „Łukasz", „ŁUKASZ" i „lukasz" dają to samo."""
    s = clean_nick(nick).casefold().replace("ł", "l")
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c))


def nick_problem(nick: str) -> str | None:
    """Kod błędu do ?error=... albo None, gdy nick jest poprawny."""
    cleaned = clean_nick(nick)
    if not NICK_MIN <= len(cleaned) <= NICK_MAX:
        return "nick_length"
    if not all(
        (char.isascii() and (char.isalnum() or char in " _.-"))
        or (not char.isascii()
            and unicodedata.category(char).startswith("L")
            and unicodedata.name(char, "").startswith("LATIN "))
        for char in cleaned
    ):
        return "nick_chars"
    return None


def player_of_user(db: Session, user_id: int) -> Player | None:
    return db.scalar(select(Player).where(Player.user_id == user_id))


def can_edit_player(user, player: Player) -> bool:
    """Właściciel konta, każdy zalogowany dla gościa albo administrator."""
    return (user.email == ADMIN_EMAIL or player.user_id is None
            or player.user_id == user.id)


def create_player(db: Session, nick: str, *, user_id: int | None,
                  created_by_user_id: int | None) -> Player:
    """Dodaje gracza do sesji i robi `flush` (commit zostaje wywołującemu —
    rejestracja zapisuje konto i gracza w jednej transakcji). Nick musi być
    już sprawdzony przez `nick_problem`."""
    norm = nick_norm(nick)
    if db.scalar(select(Player.id).where(Player.nick_norm == norm)) is not None:
        raise NickTaken(nick)
    player = Player(nick=clean_nick(nick), nick_norm=norm, user_id=user_id,
                    created_by_user_id=created_by_user_id)
    db.add(player)
    try:
        db.flush()
    except IntegrityError as exc:       # wyścig: ktoś zajął nick w tej samej chwili
        db.rollback()
        raise NickTaken(nick) from exc
    by_user_id = created_by_user_id or user_id
    if by_user_id is not None:
        sets_service.create_default_set(db, player.id, by_user_id)
    return player


def initials(nick: str) -> str:
    """Inicjały do kółka awatara: pierwsze litery dwóch pierwszych słów,
    a przy jednym słowie — dwie pierwsze litery. Wielkie litery."""
    words = clean_nick(nick).split()
    if len(words) >= 2:
        return (words[0][0] + words[1][0]).upper()
    return words[0][:2].upper()
