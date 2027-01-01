import os

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import DB_PATH, ensure_dirs


class Base(DeclarativeBase):
    pass


_engine = None
_SessionLocal: sessionmaker | None = None

# Czekanie na zwolnienie blokady zapisu, zanim SQLite zwróci "database is locked".
BUSY_TIMEOUT_MS = 10_000


def _sqlite_pragmas(dbapi_connection, _record) -> None:
    """PRAGMA ustawiane przy każdym nowym połączeniu.

    - `journal_mode=WAL`: czytający nie blokują piszącego i odwrotnie.
      Ustawienie jest trwałe w pliku bazy, ale ustawiamy je przy każdym połączeniu — jest
      idempotentne i obejmuje też bazy tworzone od zera (testy).
    - `busy_timeout`: patrz `BUSY_TIMEOUT_MS`; to ustawienie jest per
      połączenie, więc MUSI być tutaj, nie jednorazowo przy starcie.

    Świadomie NIE włączamy `foreign_keys=ON` (jak w fit): SQLite domyślnie
    kluczy obcych nie pilnuje, a włączenie zmienia zachowanie usuwania
    (T09: usunięcie konta → gracz zostaje gościem). Osobna decyzja, nie tutaj.
    """
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute(f"PRAGMA busy_timeout={BUSY_TIMEOUT_MS}")
    finally:
        cursor.close()


def get_engine():
    global _engine, _SessionLocal
    if _engine is None:
        ensure_dirs()
        _engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
        event.listen(_engine, "connect", _sqlite_pragmas)
        _SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False)
    return _engine


def init_db() -> None:
    from . import models  # noqa: F401 — rejestracja tabel

    engine = get_engine()
    Base.metadata.create_all(engine)
    _migrate(engine)
    # Higiena plików — plik bazy tylko dla właściciela procesu. Dopiero tu plik na pewno istnieje (SQLite tworzy go
    # leniwie, przy pierwszym połączeniu — create_all wyżej je wymusza).
    if os.name == "posix" and DB_PATH.exists():
        DB_PATH.chmod(0o600)
        # WAL tworzy obok bazy pliki -wal i -shm z tą samą treścią transakcji —
        # muszą mieć te same prawa co baza, inaczej higiena plików jest pozorna.
        for suffix in ("-wal", "-shm"):
            sidecar = DB_PATH.with_name(DB_PATH.name + suffix)
            if sidecar.exists():
                sidecar.chmod(0o600)


def _migrate(engine) -> None:
    """Migracje addytywne (create_all nie dodaje kolumn ani indeksów do
    istniejących tabel). Każdy krok jest idempotentny i sprawdza, czy jego
    tabela istnieje (`_columns`).

    Wzór na nową kolumnę (jak w fit):
        cols = _columns(conn, "player")
        if cols and "nowa" not in cols:
            conn.execute(text("ALTER TABLE player ADD COLUMN nowa VARCHAR"))
    Nowa kolumna musi umieć uzupełnić istniejące wiersze (wartość domyślna albo
    UPDATE w tym samym kroku). Bez Alembic.
    """
    with engine.begin() as conn:
        user_columns = _columns(conn, "user")
        if user_columns and "session_version" not in user_columns:
            conn.execute(text(
                'ALTER TABLE "user" ADD COLUMN session_version INTEGER NOT NULL DEFAULT 0'))
        if _columns(conn, "usage_daily"):
            _usage_daily_unique(conn)


def _columns(conn, table: str) -> list[str]:
    """Kolumny tabeli; pusta lista = tabeli nie ma."""
    return [row[1] for row in conn.execute(text(f'PRAGMA table_info("{table}")'))]


def _usage_daily_unique(conn) -> None:
    """T08b: scala duplikaty z czasu bez indeksu, potem zakłada unikalny indeks."""
    conn.execute(text("""
        UPDATE usage_daily SET count = (
            SELECT SUM(u2.count) FROM usage_daily AS u2
            WHERE u2.user_ref = usage_daily.user_ref
              AND u2.date = usage_daily.date AND u2.event = usage_daily.event)
        WHERE id IN (SELECT MIN(id) FROM usage_daily
                     GROUP BY user_ref, date, event HAVING COUNT(*) > 1)"""))
    conn.execute(text("""
        DELETE FROM usage_daily WHERE id NOT IN (
            SELECT MIN(id) FROM usage_daily GROUP BY user_ref, date, event)"""))
    conn.execute(text(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_usage_daily_ref_date_event "
        "ON usage_daily (user_ref, date, event)"))


def get_session() -> Session:
    get_engine()
    assert _SessionLocal is not None
    return _SessionLocal()


def db_session():
    """Zależność FastAPI: sesja bazy na czas requestu."""
    db = get_session()
    try:
        yield db
    finally:
        db.close()
