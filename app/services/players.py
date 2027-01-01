"""Gracze i nicki. Warstwa wolna od FastAPI: błędy zgłasza wyjątkami
domenowymi, nigdy HTTPException."""
import json
import unicodedata

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.games.route import RoutePreferences
from ..config import ADMIN_EMAIL
from ..models import (Component, Dart, DartSet, MatchPlayer, Player, PlayerLog, PlayerMerge, SetSlot,
                      TrainingSession, User, utcnow)
from . import sets as sets_service

NICK_MIN = 2
NICK_MAX = 20


# Preferencje trasy (T13b): `player.prefs` to JSON {"order", "doubles", "show_route"}.
DEFAULT_PREFS = {"order": [], "doubles": [], "show_route": True, "input": "keys"}


def validate_prefs(data) -> dict:
    """Pełny, poprawny kształt preferencji albo ValueError (walidację listy robi silnik)."""
    if (not isinstance(data, dict) or set(data) - set(DEFAULT_PREFS)
            or set(DEFAULT_PREFS) - {"input"} - set(data)
            or not isinstance(data["show_route"], bool)
            or data.get("input", "keys") not in ("keys", "board")
            or not isinstance(data["order"], list) or not isinstance(data["doubles"], list)
            or not all(isinstance(item, str) for item in data["order"] + data["doubles"])):
        raise ValueError("bad prefs shape")
    RoutePreferences(order=tuple(data["order"]), preferred_doubles=tuple(data["doubles"]))
    return {"order": list(data["order"]), "doubles": list(data["doubles"]),
            "show_route": data["show_route"], "input": data.get("input", "keys")}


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


def is_admin(user) -> bool:
    return user.email == ADMIN_EMAIL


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


# --- Usuwanie gości, przywracanie i przejęcie (T09.2) ---

class PlayerProblem(Exception):
    def __init__(self, code: str, message: str):
        self.code, self.message = code, message


def _is_active(player: Player | None) -> bool:
    return player is not None and player.deleted_at is None and player.merged_into_player_id is None


def _log(db: Session, player_id: int, action: str, before, after, user_id: int) -> None:
    db.add(PlayerLog(player_id=player_id, action=action, by_user_id=user_id,
                     before=json.dumps(before, ensure_ascii=False) if before is not None else None,
                     after=json.dumps(after, ensure_ascii=False) if after is not None else None))


def has_merged_guest(db: Session, player: Player) -> bool:
    """W gracza scalono gościa (niecofnięte scalenie): jego zestawy i elementy należą do gracza."""
    return db.scalar(select(PlayerMerge.id).where(
        PlayerMerge.into_player_id == player.id, PlayerMerge.undone_at.is_(None)).limit(1)
    ) is not None


def is_empty(db: Session, player: Player) -> bool:
    """Gracz, który jeszcze nie grał: bez lotek, udziału w meczu i treningu, bez scalonego
    gościa (jego zestawy są wtedy z konieczności nieużyte i nie pochodzą z scalenia)."""
    if has_merged_guest(db, player):
        return False
    for model in (Dart, MatchPlayer, TrainingSession):
        if db.scalar(select(model).where(model.player_id == player.id).limit(1)) is not None:
            return False
    return True


def delete_guest(db: Session, player: Player, user_id: int) -> None:
    """Gość znika z list (`deleted_at`), nick zostaje zajęty; konto → 403 u wywołującego."""
    player.deleted_at = utcnow()
    _log(db, player.id, "delete", {"nick": player.nick}, None, user_id)


def restore_player(db: Session, player: Player, user_id: int) -> None:
    if player.deleted_at is None:
        raise PlayerProblem("not_deleted", "Ten gracz nie jest usunięty.")
    player.deleted_at = None
    _log(db, player.id, "restore", None, {"nick": player.nick}, user_id)


def takeover(db: Session, guest: Player, account_player: Player, user_id: int) -> None:
    """Gość dostaje konto pustego gracza konta; pusty gracz jest usuwany na stałe
    razem z domyślnym zestawem. Jedna transakcja (commit u wywołującego)."""
    if (not _is_active(guest) or guest.user_id is not None
            or not _is_active(account_player) or account_player.user_id is None):
        raise PlayerProblem("bad_takeover", "Przejęcie: gość (bez konta) i gracz konta (aktywny).")
    if has_merged_guest(db, account_player):
        raise PlayerProblem("not_empty", "W to konto scalono gościa — użyj scalenia albo "
                                         "najpierw cofnij tamto scalenie.")
    if not is_empty(db, account_player):
        raise PlayerProblem("not_empty", "Konto już grało — użyj scalenia (T09.3).")
    account_user_id, removed = account_player.user_id, {"id": account_player.id,
                                                        "nick": account_player.nick}
    set_ids = list(db.scalars(select(DartSet.id).where(DartSet.player_id == account_player.id)))
    if set_ids:
        db.execute(SetSlot.__table__.delete().where(SetSlot.set_id.in_(set_ids)))
        db.execute(DartSet.__table__.delete().where(DartSet.id.in_(set_ids)))
    db.execute(Component.__table__.delete().where(Component.player_id == account_player.id))
    db.execute(PlayerLog.__table__.delete().where(PlayerLog.player_id == account_player.id))
    db.delete(account_player)
    db.flush()                                   # zwolnij unikalne user_id przed przypisaniem
    guest.user_id = account_user_id
    _log(db, guest.id, "takeover", {"user_id": None},
         {"user_id": account_user_id, "removed_player": removed}, user_id)
    db.flush()


def admin_list(db: Session) -> list[dict]:
    rows = db.scalars(select(Player).order_by(Player.nick_norm, Player.id)).all()
    return [{"id": p.id, "nick": p.nick, "is_guest": p.user_id is None,
             "deleted": p.deleted_at is not None, "merged_into": p.merged_into_player_id,
             "empty": is_empty(db, p) if p.user_id is not None and _is_active(p) else None}
            for p in rows]


def log_entries(db: Session, player_id: int, limit: int = 50) -> list[dict]:
    rows = db.scalars(select(PlayerLog).where(PlayerLog.player_id == player_id)
                      .order_by(PlayerLog.id.desc()).limit(limit)).all()
    authors = {row.by_user_id: player_of_user(db, row.by_user_id) for row in rows}
    return [{"action": row.action,
             "before": json.loads(row.before) if row.before else None,
             "after": json.loads(row.after) if row.after else None,
             "by": authors[row.by_user_id].nick if authors[row.by_user_id] else "—",
             "at": row.at.isoformat()} for row in rows]
