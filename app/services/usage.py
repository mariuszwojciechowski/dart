"""Dzienne liczniki użycia. Zapisujemy HMAC ID konta, bez e-maila i user_id."""
import hashlib
import hmac
import logging
from datetime import date, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import DEBUG, SECRET_KEY, USAGE_SALT
from ..models import UsageDaily

logger = logging.getLogger(__name__)
_FALLBACK = b"dart-krasnal-usage-v1"
EVENTS = {
    "login", "login_google", "register", "nick_chosen", "app_open",
    "tab_mecz", "tab_trening", "tab_statystyki", "tab_gracze", "tab_turniej",
}


def user_ref(user_id: int) -> str:
    salt = USAGE_SALT or (hashlib.sha256(SECRET_KEY.encode() + _FALLBACK).hexdigest() if DEBUG else "")
    if not salt:
        raise RuntimeError("DART_USAGE_SALT nie jest ustawiony")
    return hmac.new(salt.encode(), str(user_id).encode(), hashlib.sha256).hexdigest()[:12]


def bump(db: Session, user_id: int, event: str) -> None:
    try:
        if event not in EVENTS:
            logger.warning("usage.bump: nieznane zdarzenie %r", event)
            return
        ref, today = user_ref(user_id), date.today()
        row = db.scalar(select(UsageDaily).where(UsageDaily.user_ref == ref, UsageDaily.date == today, UsageDaily.event == event))
        if row is None:
            db.add(UsageDaily(user_ref=ref, date=today, event=event, count=1))
        else:
            row.count += 1
        db.commit()
    except Exception:
        db.rollback()
        logger.warning("usage.bump nie powiodło się (%s)", event, exc_info=True)


def purge_old(db: Session, keep_days: int = 180) -> int:
    result = db.execute(delete(UsageDaily).where(UsageDaily.date < date.today() - timedelta(days=keep_days)))
    db.commit()
    return result.rowcount or 0
