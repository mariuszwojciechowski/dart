"""Statystyki meczowe gracza — czyste funkcje na zwykłych rekordach (T16.1)."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from app.games.route import RoutePreferences, suggest_route
from app.games.x01 import Rules


@dataclass(frozen=True)
class MatchRec:
    id: int
    status: str  # finished / abandoned / in_progress
    out_mode: str
    winner_player_id: int | None
    player_ids: tuple[int, ...]
    sets_won: dict


@dataclass(frozen=True)
class LegRec:
    id: int
    match_id: int
    winner_player_id: int | None


@dataclass(frozen=True)
class DartRec:
    leg_id: int
    player_id: int
    set_id: int | None
    visit_no: int
    seg: int
    ring: str
    points: int
    is_bust: bool
    remaining_before: int
    target_seg: int | None
    target_ring: str | None


LEG_WITHIN = (9, 12, 15, 18)


def _pct(part: int, whole: int) -> float | None:
    return round(part / whole * 100, 2) if whole else None


def _avg3(darts: list[DartRec]) -> float | None:
    if not darts:
        return None
    return round(sum(d.points for d in darts) / len(darts) * 3, 2)


@lru_cache(maxsize=None)
def _one_visit_chance(score: int) -> bool:
    route = suggest_route(score, Rules(out_mode="double"), True, 0, RoutePreferences())
    return route is not None and route.total_visits == 1


def _is_closure(dart: DartRec) -> bool:
    return not dart.is_bust and dart.points == dart.remaining_before


def _band(total: int) -> int | None:
    for low in (180, 171, 140, 100, 60):
        if total >= low:
            return low
    return None


def _compute(pid: int, matches: list[MatchRec], legs: list[LegRec], darts: list[DartRec],
             balance_matches: list[MatchRec], leg_scope: set[int] | None) -> dict:
    """`darts` — lotki gracza; `balance_matches` i `leg_scope` ograniczają bilans i statystyki legowe."""
    match_by_id = {m.id: m for m in matches}
    leg_by_id = {leg.id: leg for leg in legs}
    in_scope = (lambda leg_id: True) if leg_scope is None else (lambda leg_id: leg_id in leg_scope)

    def out_mode_of(leg_id: int) -> str | None:
        leg = leg_by_id.get(leg_id)
        match = match_by_id.get(leg.match_id) if leg else None
        return match.out_mode if match else None

    visits: dict[tuple[int, int], list[DartRec]] = {}
    by_leg: dict[int, list[DartRec]] = {}
    for d in darts:
        visits.setdefault((d.leg_id, d.visit_no), []).append(d)
        by_leg.setdefault(d.leg_id, []).append(d)

    first9 = [d for leg_darts in by_leg.values() for d in leg_darts[:9]]
    won_ids = {l.id for l in legs if l.winner_player_id == pid and in_scope(l.id)}
    lost_ids = {l.id for l in legs
                if l.winner_player_id not in (None, pid) and in_scope(l.id)}

    # double out: próby na double i zamknięcia
    doubles: dict[str, dict[str, int]] = {}
    attempts = hits_total = 0
    for d in darts:
        if out_mode_of(d.leg_id) != "double":
            continue
        r = d.remaining_before
        if (r % 2 == 0 and 2 <= r <= 40) or r == 50:
            key = f"D{r // 2}"
            cell = doubles.setdefault(key, {"attempts": 0, "hits": 0})
            cell["attempts"] += 1
            attempts += 1
            if _is_closure(d):
                cell["hits"] += 1
                hits_total += 1
    finishing: dict[str, int] = {}
    for d in darts:
        if _is_closure(d) and d.ring == "D":
            key = f"D{d.seg}"
            finishing[key] = finishing.get(key, 0) + 1

    closing_visits = [sum(d.points for d in v) for v in visits.values()
                      if any(_is_closure(d) for d in v)]
    chances = closed = 0
    for v in visits.values():
        if out_mode_of(v[0].leg_id) != "double" or not _one_visit_chance(v[0].remaining_before):
            continue
        chances += 1
        closed += int(any(_is_closure(d) for d in v))

    sums = [sum(d.points for d in v) for v in visits.values()]
    bands = {180: 0, 171: 0, 140: 0, 100: 0, 60: 0}
    for total in sums:
        band = _band(total)
        if band:
            bands[band] += 1

    hit_counts: dict[str, int] = {}
    for d in darts:
        key = f"{d.ring[0]}{d.seg}"
        hit_counts[key] = hit_counts.get(key, 0) + 1
    aimed = [d for d in darts if d.target_seg is not None]
    followed = sum(d.seg == d.target_seg and d.ring == d.target_ring for d in aimed)

    won_darts = sorted(len(by_leg[i]) for i in won_ids if i in by_leg)

    # bilans — tylko mecze zakończone
    finished = [m for m in balance_matches if m.status == "finished" and pid in m.player_ids]
    finished_ids = {m.id for m in matches if m.status == "finished" and pid in m.player_ids}
    sets_won = sum(m.sets_won.get(pid, 0) for m in finished)
    sets_all = sum(sum(m.sets_won.values()) for m in finished)
    legs_won = legs_lost = 0
    for leg in legs:
        if leg.match_id in finished_ids and in_scope(leg.id) and leg.winner_player_id is not None:
            if leg.winner_player_id == pid:
                legs_won += 1
            else:
                legs_lost += 1
    h2h: dict[int, dict[str, int]] = {}
    for m in finished:
        if len(m.player_ids) != 2:
            continue
        rival = next(p for p in m.player_ids if p != pid)
        cell = h2h.setdefault(rival, {"won": 0, "lost": 0})
        cell["won" if m.winner_player_id == pid else "lost"] += 1

    return {
        "darts": len(darts),
        "matches": len({l.match_id for l in legs if l.id in by_leg and l.match_id in match_by_id}),
        "legs": len(by_leg),
        "avg3": _avg3(darts),
        "first9": _avg3(first9),
        "avg3_won": _avg3([d for d in darts if d.leg_id in won_ids]),
        "avg3_lost": _avg3([d for d in darts if d.leg_id in lost_ids]),
        "doubles": doubles,
        "checkout_pct": _pct(hits_total, attempts) if attempts else None,
        "checkout_visit_pct": _pct(closed, chances),
        "finishing_doubles": finishing,
        "best_checkout": max(closing_visits) if closing_visits else None,
        "best_leg": won_darts[0] if won_darts else None,
        "avg_leg_darts": round(sum(won_darts) / len(won_darts), 2) if won_darts else None,
        "legs_within": {n: sum(x <= n for x in won_darts) for n in LEG_WITHIN},
        "best_visit": max(sums) if sums else None,
        "busts": sum(any(d.is_bust for d in v) for v in visits.values()),
        "visit_bands": bands,
        "hits": hit_counts,
        "route_follow_pct": _pct(followed, len(aimed)),
        "matches_won": sum(m.winner_player_id == pid for m in finished),
        "matches_lost": sum(m.winner_player_id != pid for m in finished),
        "legs_won": legs_won,
        "legs_lost": legs_lost,
        "sets_won": sets_won,
        "sets_lost": sets_all - sets_won,
        "h2h": h2h,
    }


def player_stats(player_id: int, matches: list[MatchRec], legs: list[LegRec],
                 darts: list[DartRec]) -> dict:
    mine = [d for d in darts if d.player_id == player_id]
    return _compute(player_id, list(matches), list(legs), mine, list(matches), None)


def set_stats(player_id: int, set_id: int, matches: list[MatchRec], legs: list[LegRec],
              darts: list[DartRec]) -> dict:
    mine = [d for d in darts if d.player_id == player_id]
    leg_sets: dict[int, set] = {}
    for d in mine:
        leg_sets.setdefault(d.leg_id, set()).add(d.set_id)
    pure_legs = {i for i, s in leg_sets.items() if s == {set_id}}
    match_of = {l.id: l.match_id for l in legs}
    match_sets: dict[int, set] = {}
    for leg_id, sets in leg_sets.items():
        if leg_id in match_of:
            match_sets.setdefault(match_of[leg_id], set()).update(sets)
    pure_matches = [m for m in matches if match_sets.get(m.id) == {set_id}]
    mixed = sum(1 for s in match_sets.values() if set_id in s and s != {set_id})
    in_set = [d for d in mine if d.set_id == set_id]
    result = _compute(player_id, list(matches), list(legs), in_set, pure_matches, pure_legs)
    result["matches_mixed"] = mixed
    return result
