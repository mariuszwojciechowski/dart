"""Statystyki treningowe: zapytania do bazy i filtry (T19a).

Liczby liczy wyłącznie silnik `app.services.training_stats`; ten plik zamienia wiersze na rekordy."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.games.training import GAMES
from app.models import Dart, DartSet, Leg, Match, TrainingSession, utcnow
from app.services import training_stats as engine
from app.services.match_stats import StatsFilterError
from app.services.training_stats import SessionRec, TDartRec


@dataclass(frozen=True)
class TrainingFilters:
    days: int | None = None
    set_id: int | None = None
    variant: str | None = None


def parse_training_filters(db: Session, player_id: int, raw: dict[str, str]) -> TrainingFilters:
    if set(raw) - {"days", "set_id", "variant"}:
        raise StatsFilterError()
    values: dict = {}
    if "days" in raw:
        try:
            values["days"] = int(raw["days"])
        except (TypeError, ValueError):
            raise StatsFilterError() from None
        if values["days"] not in (7, 30, 90, 365):
            raise StatsFilterError()
    if "set_id" in raw:
        try:
            set_id = int(raw["set_id"])
        except (TypeError, ValueError):
            raise StatsFilterError() from None
        dart_set = db.get(DartSet, set_id)
        if dart_set is None or dart_set.player_id != player_id:
            raise StatsFilterError()
        values["set_id"] = set_id
    if "variant" in raw:
        values["variant"] = raw["variant"]
    return TrainingFilters(**values)


_MODES = {"single": "tylko single", "double": "tylko doubly", "triple": "tylko triple"}


def variant_label(game: str, config: dict) -> str:
    """Czytelny opis wariantu gry po polsku."""
    c = config
    if game == "around_clock":
        parts = [_MODES[c["mode"]]] if c.get("mode") in _MODES else []
        if c.get("jumps"):
            parts.append("ze skokami")
        if c.get("with_bull") is False:
            parts.append("bez bulla")
        if c.get("darts_per_target"):
            parts.append(f"limit {c['darts_per_target']} lotek na pole")
        return " — ".join(["Dookoła zegara", *parts]) if parts else "Dookoła zegara"
    if game == "target_practice":
        target = "losowy double" if c.get("target") == "D*" else c.get("target")
        return f"Celność na polu — {target}, {c.get('darts')} lotek"
    if game == "bobs27":
        return "Bob's 27"
    if game == "scoring":
        return f"Punktowanie — pole {c.get('target_seg')}, {c.get('visits')} wizyt"
    if game == "checkout":
        out = {"straight": "bez podwójnego", "double": "double out", "master": "master out"}.get(
            c.get("out_mode"), c.get("out_mode"))
        scope = "tryb 121" if c.get("mode") == "121" else f"zakres {c.get('range')}"
        return f"Checkout — {scope}, {c.get('darts')} lotek, {c.get('attempts')} prób, {out}"
    if game == "x01_solo":
        return f"X01 solo — {c.get('start_score')}, {c.get('out_mode')} out"
    return game


def _session_rows(db: Session, player_id: int, game: str | None, filters: TrainingFilters):
    query = select(TrainingSession).where(TrainingSession.player_id == player_id)
    if game is not None:
        query = query.where(TrainingSession.game == game)
    if filters.days:
        query = query.where(TrainingSession.started_at >= utcnow() - timedelta(days=filters.days))
    if filters.set_id:
        query = query.where(TrainingSession.set_id == filters.set_id)
    return list(db.scalars(query.order_by(TrainingSession.id)))


def _to_session(row: TrainingSession) -> SessionRec:
    return SessionRec(id=row.id, game=row.game, config=json.loads(row.config), status=row.status,
                      summary=json.loads(row.summary) if row.summary else None,
                      finished_at=row.finished_at or row.started_at)


def _to_dart(row: Dart, session_id) -> TDartRec:
    return TDartRec(session_id=session_id, seg=row.seg, ring=row.ring, points=row.points,
                    is_bust=row.is_bust, visit_no=row.visit_no,
                    remaining_before=row.remaining_before if row.remaining_before is not None else 0,
                    target_seg=row.target_seg, target_ring=row.target_ring,
                    target_inferred=row.target_inferred)


def training_report(db: Session, player_id: int, game: str, filters: TrainingFilters) -> dict:
    if game not in GAMES:
        raise LookupError(f"unknown training game: {game}")
    rows = _session_rows(db, player_id, game, filters)
    counts: dict[str, dict] = {}
    for row in rows:
        config = json.loads(row.config)
        key = engine.variant_key(game, config)
        cell = counts.setdefault(key, {"key": key, "label": variant_label(game, config),
                                       "sessions": 0})
        cell["sessions"] += 1
    variants = sorted(counts.values(), key=lambda v: (-v["sessions"], v["key"]))
    chosen = [r for r in rows if filters.variant is None
              or engine.variant_key(game, json.loads(r.config)) == filters.variant]
    sessions = [_to_session(r) for r in chosen]
    ids = [r.id for r in chosen]
    dart_rows = list(db.scalars(select(Dart).where(Dart.training_id.in_(ids)).order_by(Dart.id))) if ids else []
    darts = [_to_dart(d, d.training_id) for d in dart_rows]
    return {
        "variants": variants,
        "sessions": {status: sum(r.status == status for r in chosen)
                     for status in ("finished", "abandoned", "in_progress")},
        "stats": engine.training_stats(game, sessions, darts),
    }


def field_map_report(db: Session, player_id: int, filters: TrainingFilters) -> dict:
    darts: list[TDartRec] = []
    sessions = _session_rows(db, player_id, None, TrainingFilters(filters.days, filters.set_id))
    ids = [r.id for r in sessions]
    if ids:
        for d in db.scalars(select(Dart).where(Dart.training_id.in_(ids), Dart.target_seg.is_not(None))
                            .order_by(Dart.id)):
            darts.append(_to_dart(d, d.training_id))
    query = (select(Dart).join(Leg, Dart.leg_id == Leg.id).join(Match, Leg.match_id == Match.id)
             .where(Dart.player_id == player_id, Dart.target_seg.is_not(None)))
    if filters.days:
        query = query.where(Match.started_at >= utcnow() - timedelta(days=filters.days))
    if filters.set_id:
        query = query.where(Dart.set_id == filters.set_id)
    for d in db.scalars(query.order_by(Dart.id)):
        darts.append(_to_dart(d, f"m{d.leg_id}"))
    return engine.field_map(darts)
