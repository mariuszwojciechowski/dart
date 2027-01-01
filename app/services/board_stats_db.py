"""Analiza tarczy: zapytania do bazy (T21). Liczby liczy wyłącznie `app.services.board_stats`."""
from __future__ import annotations

from datetime import timedelta
from math import hypot

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.games.board import TRIPLE
from app.models import Dart, DartSet, utcnow
from app.services import board_stats, match_stats
from app.services.training_stats_db import TrainingFilters


def _rows(db: Session, player_id: int, days: int | None, set_id: int | None) -> list[Dart]:
    query = select(Dart).where(Dart.player_id == player_id, Dart.x_mm.is_not(None), Dart.y_mm.is_not(None))
    if days:
        query = query.where(Dart.created_at >= utcnow() - timedelta(days=days))
    if set_id:
        query = query.where(Dart.set_id == set_id)
    return list(db.scalars(query.order_by(Dart.id)))


def _to_board(d: Dart) -> board_stats.BoardDart:
    return board_stats.BoardDart(d.x_mm, d.y_mm, d.target_seg, d.target_ring, d.set_id)


def board_darts(db: Session, player_id: int, days: int | None = None,
                set_id: int | None = None) -> list[board_stats.BoardDart]:
    return [_to_board(d) for d in _rows(db, player_id, days, set_id)]


def board_report(db: Session, player_id: int, filters: TrainingFilters) -> dict:
    rows = _rows(db, player_id, filters.days, filters.set_id)
    darts = [_to_board(d) for d in rows]
    inner = sum(1 for d in rows if d.ring == "S" and 1 <= d.seg <= 20 and hypot(d.x_mm, d.y_mm) < TRIPLE[0])
    outer = sum(1 for d in rows if d.ring == "S" and 1 <= d.seg <= 20 and hypot(d.x_mm, d.y_mm) >= TRIPLE[0])
    return {"darts": len(darts), "group": board_stats.group(darts),
            "heatmap": board_stats.heatmap(darts, cell_mm=10),
            "singles": {"inner": inner, "outer": outer}}


def compare_report(db: Session, player_id: int, set_ids: list[int], filters: match_stats.Filters) -> list[dict]:
    """Zestawy muszą należeć do gracza (inaczej LookupError)."""
    sets = {}
    for set_id in set_ids:
        dart_set = db.get(DartSet, set_id)
        if dart_set is None or dart_set.player_id != player_id:
            raise LookupError("set does not belong to player")
        sets[set_id] = dart_set
    match_recs, legs, darts, _ = match_stats._load(db, player_id, filters)
    rows = board_stats.compare_sets(player_id, set_ids, match_recs, legs, darts,
                                    board_darts(db, player_id, filters.days))
    for row in rows:
        dart_set = sets[row["set_id"]]
        n = row["stats"]["darts"]
        t20 = row["stats"]["hits"].get("T20", 0) if n else 0
        row["name"] = dart_set.name
        row["archived"] = dart_set.archived_at is not None
        row["t20_pct"] = round(100 * t20 / n, 1) if n else None
    return rows
