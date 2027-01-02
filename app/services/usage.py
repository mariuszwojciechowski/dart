"""Dzienne liczniki użycia (wzór: bilans-kcal services/usage.py, przycięty).

Wiersz = (pseudonim, dzień, zdarzenie, licznik). Pseudonim to HMAC numeru
konta z solą DART_USAGE_SALT — bez e-maila i bez user_id, nieodwracalny.
`bump` nigdy nie rzuca wyjątku: statystyki nie mogą zepsuć logowania ani
aplikacji — błąd idzie tylko do logu.
"""
import hashlib
import hmac
import logging
from datetime import date, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from ..config import DEBUG, SECRET_KEY, USAGE_SALT
from ..models import UsageDaily

logger = logging.getLogger(__name__)
_FALLBACK = b"dart-krasnal-usage-v1"
KEEP_DAYS = 180

EVENTS = {
    "login": "Logowanie hasłem",
    "login_google": "Logowanie Google",
    "register": "Rejestracja hasłem",
    "nick_chosen": "Wybór nicku (konto Google)",
    "app_open": "Otwarcie aplikacji",
    "tab_mecz": "Zakładka Mecz",
    "tab_trening": "Zakładka Trening",
    "tab_statystyki": "Zakładka Statystyki",
    "tab_gracze": "Zakładka Gracze",
    "tab_turniej": "Zakładka Turniej",
    "guest_added": "Dodanie gościa",
    "nick_changed": "Zmiana nicku",
    "component_created": "Nowy element w magazynie",
    "set_created": "Nowy zestaw",
    "slot_changed": "Wymiana elementu w zestawie",
    "match_started": "Nowy mecz",
    "match_finished": "Mecz zakończony",
    "dart_entered": "Wpisana lotka",
    "dart_retry": "Powtórzona lotka (client_seq)",
    "dart_undone": "Cofnięta lotka",
    "dart_corrected": "Poprawiona lotka",
    "dart_offline": "Lotka wpisana bez sieci",
    "offline_mismatch": "Rozbieżność licznika offline",
    "leg_unlocked": "Odblokowany leg",
    "match_set_changed": "Zmiana zestawu w meczu",
    "match_abandoned": "Przerwany mecz",
    "training_started": "Nowy trening",
    "training_finished": "Trening ukończony",
    "training_abandoned": "Trening przerwany",
    "training_dart": "Lotka treningowa",
    "training_dart_retry": "Powtórzona lotka treningu",
    "training_dart_undone": "Cofnięta lotka treningu",
    "route_prefs_changed": "Zmiana preferencji trasy",
    "guest_deleted": "Usunięcie gościa",
    "player_restored": "Przywrócenie gracza",
    "guest_taken_over": "Przejęcie gościa przez konto",
    "avatar_uploaded": "Wgranie zdjęcia awatara",
    "avatar_deleted": "Usunięcie zdjęcia awatara",
    "player_merged": "Scalenie gości",
    "player_merge_undone": "Cofnięte scalenie",
    "account_deleted": "Usunięcie konta",
    "ranking_viewed": "Otwarcie rankingu ELO",
    "match_voided": "Mecz unieważniony przez admina",
    "admin_matches_viewed": "Lista meczów w panelu admina",
    "stats_viewed": "Podgląd statystyk",
    "dart_board": "Lotka wpisana tarczą",
    "stats_training_viewed": "Podgląd statystyk treningu",
    "field_map_viewed": "Podgląd mapy pól",
    "board_stats_viewed": "Podgląd analizy tarczy",
    "sets_compared": "Porównanie zestawów",
}


def user_ref(user_id: int) -> str:
    salt = USAGE_SALT or (hashlib.sha256(SECRET_KEY.encode() + _FALLBACK).hexdigest() if DEBUG else "")
    if not salt:
        raise RuntimeError("DART_USAGE_SALT nie jest ustawiony")
    return hmac.new(salt.encode(), str(user_id).encode(), hashlib.sha256).hexdigest()[:12]


def bump(db: Session, user_id: int, event: str) -> None:
    """+1 do licznika we własnej sesji. Wywołuj po commicie wywołującego.

    Niezacommitowany zapis wywołującego może blokować licznik w SQLite do
    BUSY_TIMEOUT_MS; potem bump tylko loguje ostrzeżenie.
    """
    try:
        if event not in EVENTS:
            logger.warning("usage.bump: nieznane zdarzenie %r", event)
            return
        table = UsageDaily.__table__
        stmt = insert(table).values(user_ref=user_ref(user_id), date=date.today(),
                                    event=event, count=1)
        stmt = stmt.on_conflict_do_update(
            index_elements=["user_ref", "date", "event"],
            set_={"count": table.c.count + 1})
        own_db = Session(bind=db.get_bind())
        try:
            own_db.execute(stmt)
            own_db.commit()
        except Exception:
            own_db.rollback()
            logger.warning("usage.bump nie powiodło się (%s)", event, exc_info=True)
        finally:
            own_db.close()
    except Exception:
        logger.warning("usage.bump nie powiodło się (%s)", event, exc_info=True)


def active_users(db: Session, days: int) -> int:
    """Liczba różnych osób aktywnych w podanym okresie, łącznie z dziś."""
    since = date.today() - timedelta(days=days - 1)
    return db.scalar(select(func.count(func.distinct(UsageDaily.user_ref)))
                     .where(UsageDaily.date >= since)) or 0


def daily_summary(db: Session, days: int = 30) -> list[dict]:
    """Dni od najnowszego z liczbą osób i zagregowanymi zdarzeniami."""
    since = date.today() - timedelta(days=days - 1)
    active = dict(db.execute(
        select(UsageDaily.date, func.count(func.distinct(UsageDaily.user_ref)))
        .where(UsageDaily.date >= since).group_by(UsageDaily.date)).all())
    rows = db.execute(
        select(UsageDaily.date, UsageDaily.event, func.sum(UsageDaily.count),
               func.count(func.distinct(UsageDaily.user_ref)))
        .where(UsageDaily.date >= since)
        .group_by(UsageDaily.date, UsageDaily.event)).all()
    order = {name: i for i, name in enumerate(EVENTS)}
    out: dict = {}
    for day, event, total, people in rows:
        entry = out.setdefault(day, {"date": day, "active": active.get(day, 0), "events": []})
        entry["events"].append({"event": event, "label": EVENTS.get(event, event),
                                "total": int(total), "people": people})
    for entry in out.values():
        entry["events"].sort(key=lambda e: order.get(e["event"], len(order)))
    return [out[d] for d in sorted(out, reverse=True)]


def purge_old(db: Session, keep_days: int = KEEP_DAYS) -> int:
    result = db.execute(delete(UsageDaily).where(UsageDaily.date < date.today() - timedelta(days=keep_days)))
    db.commit()
    return result.rowcount or 0
