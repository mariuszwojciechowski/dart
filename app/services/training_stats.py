"""Statystyki treningowe i mapa pól (T19.1) — czyste funkcje na zwykłych rekordach."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from math import sqrt

from app.services.stats import _band

RING_ORDER = (20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5)


@dataclass(frozen=True)
class SessionRec:
    id: object
    game: str
    config: dict
    status: str
    summary: dict | None
    finished_at: datetime


@dataclass(frozen=True)
class TDartRec:
    session_id: object
    seg: int
    ring: str
    points: int
    is_bust: bool
    visit_no: int
    remaining_before: int
    target_seg: int | None
    target_ring: str | None
    target_inferred: bool


def variant_key(game: str, config: dict) -> str:
    return json.dumps(config, sort_keys=True)


def _pct(part: int, whole: int) -> float | None:
    return round(part / whole * 100, 2) if whole else None


def _mean(values: list) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def _hit(d: TDartRec) -> bool:
    return d.seg == d.target_seg and (d.target_ring == "ANY" or d.ring == d.target_ring)


def _aimed(darts: list[TDartRec]) -> list[TDartRec]:
    return [d for d in darts if d.target_seg is not None]


def _finished(sessions: list[SessionRec]) -> list[SessionRec]:
    return [s for s in sessions if s.status == "finished" and s.summary is not None]


def _neighbours(seg: int) -> tuple[int, int] | None:
    """(lewo, prawo) na tarczy; bull bez sąsiadów."""
    if seg not in RING_ORDER:
        return None
    i = RING_ORDER.index(seg)
    return RING_ORDER[(i - 1) % 20], RING_ORDER[(i + 1) % 20]


def _full_visits(darts: list[TDartRec]) -> list[list[TDartRec]]:
    visits: dict[tuple, list[TDartRec]] = {}
    for d in darts:
        visits.setdefault((d.session_id, d.visit_no), []).append(d)
    return [v for v in visits.values() if len(v) == 3]


def _around_clock(sessions, darts):
    done = sorted(_finished(sessions), key=lambda s: s.finished_at)
    counts = [s.summary["darts"] for s in done]
    per: dict[int, list[int]] = {}
    for d in _aimed(darts):
        cell = per.setdefault(d.target_seg, [0, 0])
        cell[0] += 1
        cell[1] += int(_hit(d))
    eligible = sorted(((_pct(h, a), seg) for seg, (a, h) in per.items() if a >= 3))
    return {
        "best_darts": min(counts) if counts else None,
        "avg_darts": _mean(counts),
        "trend": [[s.id, s.summary["darts"]] for s in done],
        "hit_pct": {seg: _pct(h, a) for seg, (a, h) in sorted(per.items())},
        "weakest": [seg for _, seg in eligible[:3]],
    }


def _target_practice(sessions, darts):
    aimed = _aimed(darts)
    n = len(aimed)
    wrong = right = left = hits = streak = best = 0
    current_session = None
    for d in aimed:
        if d.session_id != current_session:
            current_session, streak = d.session_id, 0
        if _hit(d):
            hits += 1
            streak += 1
            best = max(best, streak)
        else:
            streak = 0
            if d.seg == d.target_seg:
                wrong += 1
        near = _neighbours(d.target_seg)
        if near and d.seg == near[1]:
            right += 1
        elif near and d.seg == near[0]:
            left += 1
    return {
        "darts": n,
        "hit_pct": _pct(hits, n),
        "wrong_ring_pct": _pct(wrong, n),
        "left_pct": _pct(left, n),
        "right_pct": _pct(right, n),
        "longest_streak": best,
    }


def _bobs27(sessions, darts):
    done = _finished(sessions)
    scores = [s.summary["score"] for s in done]
    dropouts: dict[int, int] = {}
    for s in done:
        if not s.summary.get("completed"):
            dropouts[s.summary["rounds"]] = dropouts.get(s.summary["rounds"], 0) + 1
    worst = min(dropouts, key=lambda r: (-dropouts[r], r)) if dropouts else None
    per: dict[int, list[int]] = {}
    for d in _aimed(darts):
        if d.target_ring == "D":
            cell = per.setdefault(d.target_seg, [0, 0])
            cell[0] += 1
            cell[1] += int(_hit(d))
    return {
        "best_score": max(scores) if scores else None,
        "avg_score": _mean(scores),
        "completed_pct": _pct(sum(bool(s.summary.get("completed")) for s in done), len(done)),
        "dropouts": dropouts,
        "dropout_round": worst,
        "double_pct": {f"D{seg}": _pct(h, a) for seg, (a, h) in sorted(per.items())},
    }


def _scoring(sessions, darts):
    visits = _full_visits(darts)
    sums = [sum(d.points for d in v) for v in visits]
    bands = {180: 0, 171: 0, 140: 0, 100: 0, 60: 0}
    for total in sums:
        band = _band(total)
        if band:
            bands[band] += 1
    aimed = _aimed(darts)
    trebles = sum(d.ring == "T" and d.seg == d.target_seg for d in aimed)
    spread = None
    if sums:
        mean = sum(sums) / len(sums)
        spread = round(sqrt(sum((x - mean) ** 2 for x in sums) / len(sums)), 2)
    return {
        "avg3": _mean([d.points * 3 for d in darts]),
        "target_treble_pct": _pct(trebles, len(aimed)),
        "visit_bands": bands,
        "worst_visit": min(sums) if sums else None,
        "visit_spread": spread,
    }


def _checkout(sessions, darts):
    per: dict[str, list[int]] = {}
    hit_darts: list[int] = []
    levels = []
    for s in _finished(sessions):
        key = "121" if s.config.get("mode") == "121" else s.config.get("range")
        for a in s.summary.get("attempts", []):
            cell = per.setdefault(key, [0, 0])
            cell[0] += 1
            if a["success"]:
                cell[1] += 1
                hit_darts.append(a["darts"])
        if s.summary.get("max_level") is not None:
            levels.append(s.summary["max_level"])
    on_double = [d for d in _aimed(darts) if d.target_ring == "D"]
    return {
        "success_pct": {k: _pct(h, a) for k, (a, h) in per.items()},
        "darts_per_success": _mean(hit_darts),
        "max_level": max(levels) if levels else None,
        "double_pct": _pct(sum(_hit(d) for d in on_double), len(on_double)),
    }


def _x01_solo(sessions, darts):
    done = _finished(sessions)
    leg_darts = [s.summary["darts"] for s in done]
    double_out = {s.id for s in sessions if s.config.get("out_mode", "double") == "double"}
    attempts = hits = 0
    for d in darts:
        r = d.remaining_before
        if d.session_id in double_out and ((r % 2 == 0 and 2 <= r <= 40) or r == 50):
            attempts += 1
            hits += int(not d.is_bust and d.points == r)
    return {
        "best_leg": min(leg_darts) if leg_darts else None,
        "avg_leg_darts": _mean(leg_darts),
        "avg3": _mean([d.points * 3 for d in darts]),
        "checkout_pct": _pct(hits, attempts),
    }


_GAMES = {
    "around_clock": _around_clock,
    "target_practice": _target_practice,
    "bobs27": _bobs27,
    "scoring": _scoring,
    "checkout": _checkout,
    "x01_solo": _x01_solo,
}


def training_stats(game: str, sessions: list[SessionRec], darts: list[TDartRec]) -> dict:
    try:
        calc = _GAMES[game]
    except KeyError as exc:
        raise ValueError(f"unknown training game: {game}") from exc
    return calc(list(sessions), list(darts))


def field_map(darts: list[TDartRec]) -> dict:
    result: dict = {"known": {}, "inferred": {}}
    for d in darts:
        if d.target_seg is None or d.target_ring in (None, "ANY"):
            continue
        part = result["inferred" if d.target_inferred else "known"]
        cell = part.setdefault(f"{d.target_ring}{d.target_seg}", {"attempts": 0, "hits": 0})
        cell["attempts"] += 1
        cell["hits"] += int(_hit(d))
    for part in result.values():
        for cell in part.values():
            cell["pct"] = _pct(cell["hits"], cell["attempts"])
    return result
