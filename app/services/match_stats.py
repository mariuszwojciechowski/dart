"""Statystyki meczowe: zapytania do bazy, filtry i rekordy osobiste (T16.2a).

Liczby liczy wyłącznie silnik `app.services.stats`; ten plik zamienia wiersze na rekordy."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Dart, DartSet, Leg, Match, MatchPlayer, utcnow
from app.services import matches as match_service
from app.services import stats as engine
from app.services.stats import DartRec, LegRec, MatchRec


class StatsFilterError(Exception):
    code = "bad_filter"

    def __init__(self, message: str = "Nieprawidłowy filtr statystyk."):
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class Filters:
    days: int | None = None
    start_score: int | None = None
    out_mode: str | None = None
    opponent_id: int | None = None
    players: int | None = None


def _int(raw: str) -> int:
    try:
        return int(raw)
    except (TypeError, ValueError):
        raise StatsFilterError() from None


def parse_filters(raw: dict[str, str]) -> Filters:
    if set(raw) - {"days", "start_score", "out_mode", "opponent_id", "players"}:
        raise StatsFilterError()
    values: dict = {}
    if "days" in raw:
        values["days"] = _int(raw["days"])
        if values["days"] not in (7, 30, 90, 365):
            raise StatsFilterError()
    if "start_score" in raw:
        values["start_score"] = _int(raw["start_score"])
    if "out_mode" in raw:
        if raw["out_mode"] not in ("straight", "double", "master"):
            raise StatsFilterError()
        values["out_mode"] = raw["out_mode"]
    if "opponent_id" in raw:
        values["opponent_id"] = _int(raw["opponent_id"])
    if "players" in raw:
        values["players"] = _int(raw["players"])
        if values["players"] not in (2, 3, 4):
            raise StatsFilterError()
    return Filters(**values)


def _load(db: Session, player_id: int, filters: Filters):
    """(rekordy meczów, legów, lotek gracza, mecze wg id) po filtrach."""
    rows = db.scalars(select(Match).join(MatchPlayer, MatchPlayer.match_id == Match.id)
                      .where(MatchPlayer.player_id == player_id).order_by(Match.id)).all()
    since = utcnow() - timedelta(days=filters.days) if filters.days else None
    match_recs, by_id = [], {}
    for match in rows:
        rules = json.loads(match.rules)
        seats = [p.player_id for p in match_service._players(db, match.id)]
        if ((since and match.started_at < since)
                or (filters.start_score and rules["start_score"] != filters.start_score)
                or (filters.out_mode and rules["out_mode"] != filters.out_mode)
                or (filters.opponent_id and filters.opponent_id not in seats)
                or (filters.players and len(seats) != filters.players)):
            continue
        sets_won: dict = {}
        if rules.get("sets_to_win") is not None:
            snapshot = match_service.load_state(db, match).snapshot()
            sets_won = dict(zip(seats, snapshot["sets_won"]))
        match_recs.append(MatchRec(id=match.id, status=match.status, out_mode=rules["out_mode"],
                                   winner_player_id=match.winner_player_id,
                                   player_ids=tuple(seats), sets_won=sets_won))
        by_id[match.id] = match
    ids = list(by_id)
    leg_rows = db.scalars(select(Leg).where(Leg.match_id.in_(ids)).order_by(Leg.id)).all() if ids else []
    legs = [LegRec(id=leg.id, match_id=leg.match_id, winner_player_id=leg.winner_player_id)
            for leg in leg_rows]
    dart_rows = db.scalars(select(Dart).where(
        Dart.player_id == player_id, Dart.leg_id.in_([leg.id for leg in leg_rows]))
        .order_by(Dart.id)).all() if leg_rows else []
    darts = [DartRec(leg_id=d.leg_id, player_id=d.player_id, set_id=d.set_id, visit_no=d.visit_no,
                     seg=d.seg, ring=d.ring, points=d.points, is_bust=d.is_bust,
                     remaining_before=d.remaining_before if d.remaining_before is not None else 0,
                     target_seg=d.target_seg, target_ring=d.target_ring) for d in dart_rows]
    return match_recs, legs, darts, by_id


def _records(player_id: int, match_recs, legs, darts, by_id) -> dict:
    best: dict[str, tuple | None] = {"best_checkout": None, "best_leg": None,
                                     "best_visit": None, "best_avg3": None}
    for rec in match_recs:
        if rec.status != "finished":
            continue
        match_legs = [leg for leg in legs if leg.match_id == rec.id]
        leg_ids = {leg.id for leg in match_legs}
        s = engine.player_stats(player_id, [rec], match_legs,
                                [d for d in darts if d.leg_id in leg_ids])
        finished_at = by_id[rec.id].finished_at
        date = finished_at.isoformat() if finished_at else None
        for key, value, better in (("best_checkout", s["best_checkout"], max),
                                   ("best_leg", s["best_leg"], min),
                                   ("best_visit", s["best_visit"], max),
                                   ("best_avg3", s["avg3"], max)):
            if value is None:
                continue
            current = best[key]
            if current is None or better(value, current[0]) == value and value != current[0]:
                best[key] = (value, date, rec.id)
    return {key: (None if v is None else {"value": v[0], "date": v[1], "match_id": v[2]})
            for key, v in best.items()}


def summary_stats(db: Session, match: Match) -> dict[int, dict]:
    """Statystyki każdego gracza z samego meczu (wszystkie legi, także niedokończony) do podsumowania (T24.3)."""
    rules = json.loads(match.rules)
    seats = [p.player_id for p in match_service._players(db, match.id)]
    rec = MatchRec(id=match.id, status=match.status, out_mode=rules["out_mode"],
                   winner_player_id=match.winner_player_id, player_ids=tuple(seats), sets_won={})
    leg_rows = db.scalars(select(Leg).where(Leg.match_id == match.id).order_by(Leg.id)).all()
    legs = [LegRec(id=leg.id, match_id=leg.match_id, winner_player_id=leg.winner_player_id)
            for leg in leg_rows]
    dart_rows = db.scalars(select(Dart).where(Dart.leg_id.in_([leg.id for leg in leg_rows]))
                           .order_by(Dart.id)).all() if leg_rows else []
    darts = [DartRec(leg_id=d.leg_id, player_id=d.player_id, set_id=d.set_id, visit_no=d.visit_no,
                     seg=d.seg, ring=d.ring, points=d.points, is_bust=d.is_bust,
                     remaining_before=d.remaining_before if d.remaining_before is not None else 0,
                     target_seg=d.target_seg, target_ring=d.target_ring) for d in dart_rows]
    result = {}
    for player_id in seats:
        s = engine.player_stats(player_id, [rec], legs, darts)
        bands = s["visit_bands"]
        result[player_id] = {
            "first9": s["first9"],
            "checkout_pct": s["checkout_pct"],
            "checkout_hits": sum(c["hits"] for c in s["doubles"].values()),
            "checkout_attempts": sum(c["attempts"] for c in s["doubles"].values()),
            "checkout_visit_pct": s["checkout_visit_pct"],
            "bands": {"60": bands[60], "100": bands[100], "140": bands[140] + bands[171], "180": bands[180]},
            "best_leg": s["best_leg"],
        }
    return result


def start_scores(db: Session, player_id: int) -> list[dict]:
    """Starty z wszystkich meczów gracza (bez filtrów): więcej meczów pierwsze, przy remisie niższy start."""
    counts: dict[int, int] = {}
    for (rules,) in db.execute(select(Match.rules).join(MatchPlayer, MatchPlayer.match_id == Match.id)
                               .where(MatchPlayer.player_id == player_id)):
        start = json.loads(rules)["start_score"]
        counts[start] = counts.get(start, 0) + 1
    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [{"start_score": start, "matches": n} for start, n in ordered]


def player_report(db: Session, player_id: int, filters: Filters) -> dict:
    match_recs, legs, darts, by_id = _load(db, player_id, filters)
    return {"stats": engine.player_stats(player_id, match_recs, legs, darts),
            "records": _records(player_id, match_recs, legs, darts, by_id),
            "start_scores": start_scores(db, player_id)}


def set_report(db: Session, player_id: int, set_id: int, filters: Filters) -> dict:
    dart_set = db.get(DartSet, set_id)
    if dart_set is None or dart_set.player_id != player_id:
        raise LookupError("set does not belong to player")
    match_recs, legs, darts, _ = _load(db, player_id, filters)
    return engine.set_stats(player_id, set_id, match_recs, legs, darts)
