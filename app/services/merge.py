"""Scalanie gości i jego cofnięcie (T09.3). Warstwa bez FastAPI.

`PLAYER_COLUMNS` to rejestr kolumn wskazujących gracza, które przenosi scalenie;
`EXCLUDED` — jawnie pominięte. Test metadanych pilnuje, żeby nowa tabela z `player_id`
nie została pominięta."""
import json

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..db import Base
from ..models import Dart, DartSet, Player, PlayerMerge, utcnow
from .players import PlayerProblem, _log

PLAYER_COLUMNS = [
    ("component", "player_id"), ("dart_set", "player_id"),
    ("match", "winner_player_id"),
    ("match_player", "player_id"), ("leg_player_set", "player_id"), ("leg_place", "player_id"),
    ("leg", "starter_player_id"), ("leg", "winner_player_id"),
    ("dart", "player_id"), ("training_session", "player_id"),
]
EXCLUDED = {
    ("player_log", "player_id"), ("player_merge", "from_player_id"),
    ("player_merge", "into_player_id"), ("player", "merged_into_player_id"),
}


def unregistered_columns(metadata=None) -> list[str]:
    """Kolumny z FK do `player.id`, których nie ma ani w rejestrze, ani w `EXCLUDED`."""
    known = set(PLAYER_COLUMNS) | EXCLUDED
    missing = []
    for table in (metadata or Base.metadata).tables.values():
        for column in table.columns:
            if any(fk.column.table.name == "player" and fk.column.name == "id"
                   for fk in column.foreign_keys) and (table.name, column.name) not in known:
                missing.append(f"{table.name}.{column.name}")
    return sorted(missing)


def _pk_of(table, row) -> list | int:
    values = [row[column.name] for column in table.primary_key.columns]
    return values[0] if len(values) == 1 else values


def merge_players(db: Session, source: Player, target: Player, user_id: int) -> PlayerMerge:
    """Przenosi wszystko gościa `source` na `target`; commit zostaje wywołującemu."""
    moved: dict[str, list] = {}
    for table_name, column_name in PLAYER_COLUMNS:
        table = Base.metadata.tables[table_name]
        column = table.c[column_name]
        keys = [_pk_of(table, row._mapping) for row in db.execute(
            select(*table.primary_key.columns).where(column == source.id))]
        if keys:
            db.execute(update(table).where(column == source.id).values({column_name: target.id}))
            moved[f"{table_name}.{column_name}"] = keys
    moved_sets = moved.get("dart_set.player_id", [])
    defaults = list(db.scalars(select(DartSet.id).where(
        DartSet.id.in_(moved_sets), DartSet.is_default.is_(True)))) if moved_sets else []
    if defaults:                                   # domyślny zestaw zostaje tylko graczowi docelowemu
        db.execute(update(DartSet).where(DartSet.id.in_(defaults)).values(is_default=False))
        moved["dart_set.is_default"] = defaults
    source.merged_into_player_id = target.id
    record = PlayerMerge(from_player_id=source.id, into_player_id=target.id,
                         moved_rows=json.dumps(moved), by_user_id=user_id)
    db.add(record)
    _log(db, source.id, "merge", {"merged_into": None},
         {"merged_into": target.id, "nick": target.nick}, user_id)
    db.flush()
    return record


def undo_merge(db: Session, record: PlayerMerge, user_id: int) -> None:
    if record.undone_at is not None:
        raise PlayerProblem("already_undone", "To scalenie zostało już cofnięte.")
    later = db.scalar(select(PlayerMerge.id).where(PlayerMerge.from_player_id == record.into_player_id,
                                                   PlayerMerge.undone_at.is_(None)))
    if later is not None:
        raise PlayerProblem("merge_chain", "Gracz docelowy został scalony dalej — cofnij najpierw tamto scalenie.")
    moved = json.loads(record.moved_rows)
    for name, keys in moved.items():
        table_name, column_name = name.split(".")
        table = Base.metadata.tables[table_name]
        if column_name == "is_default":
            db.execute(update(table).where(table.c.id.in_(keys)).values(is_default=True))
            continue
        column = table.c[column_name]
        pk = list(table.primary_key.columns)
        for key in keys:                           # nieistniejące wiersze (np. cofnięta lotka) pomijamy
            values = key if isinstance(key, list) else [key]
            condition = [c == v for c, v in zip(pk, values)] + [column == record.into_player_id]
            db.execute(update(table).where(*condition).values({column_name: record.from_player_id}))
    source = db.get(Player, record.from_player_id)
    source.merged_into_player_id = None
    record.undone_at = utcnow()
    _log(db, source.id, "unmerge", {"merged_into": record.into_player_id}, {"merged_into": None}, user_id)
    db.flush()


def moved_count(record: PlayerMerge) -> int:
    return sum(len(keys) for name, keys in json.loads(record.moved_rows).items()
               if not name.endswith(".is_default"))


def list_merges(db: Session, limit: int = 50) -> list[dict]:
    rows = db.scalars(select(PlayerMerge).order_by(PlayerMerge.id.desc()).limit(limit)).all()
    nick = lambda pid: (db.get(Player, pid).nick if db.get(Player, pid) else "—")   # noqa: E731
    return [{"id": r.id, "from": {"id": r.from_player_id, "nick": nick(r.from_player_id)},
             "into": {"id": r.into_player_id, "nick": nick(r.into_player_id)},
             "moved": moved_count(r), "at": r.at.isoformat(),
             "undone_at": r.undone_at.isoformat() if r.undone_at else None} for r in rows]


def darts_of(db: Session, player_id: int) -> int:
    return db.scalar(select(func.count(Dart.id)).where(Dart.player_id == player_id)) or 0
