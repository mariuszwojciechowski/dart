"""Jednoosobowy trening X01 korzystający z meczu i podpowiadacza trasy."""
from __future__ import annotations

from app.games.route import RoutePreferences, suggest_route
from app.games.training.base import Target, checked_config, is_int
from app.games.x01 import Dart, MatchState, Rules, initial_state, throw_dart


PREFERENCES = RoutePreferences()


def config(raw: dict) -> dict:
    values = checked_config(raw, {"start_score", "in_mode", "out_mode"})
    start_score = values.get("start_score", 501)
    in_mode = values.get("in_mode", "straight")
    out_mode = values.get("out_mode", "double")
    if not is_int(start_score) or not 101 <= start_score <= 1001:
        raise ValueError("start_score must be between 101 and 1001")
    if in_mode not in ("straight", "double", "master"):
        raise ValueError("invalid in_mode")
    if out_mode not in ("straight", "double", "master"):
        raise ValueError("invalid out_mode")
    return {"start_score": start_score, "in_mode": in_mode, "out_mode": out_mode}


def start(game_config: dict, seed: int) -> MatchState:
    rules = Rules(
        start_score=game_config["start_score"],
        in_mode=game_config["in_mode"],
        out_mode=game_config["out_mode"],
    )
    return initial_state(rules, players=1)


def next_target(state: MatchState, prefs: RoutePreferences | None = None) -> Target | None:
    if state.finished:
        return None
    route = suggest_route(
        state.scores[0], state.rules, state.opened[0], state.visit_darts,
        prefs or PREFERENCES,
    )
    if route is None or not route.darts:
        return None
    dart = route.darts[0]
    return Target(dart.seg, dart.ring)


def apply(state: MatchState, dart: Dart) -> MatchState:
    return throw_dart(state, dart)


def finished(state: MatchState) -> bool:
    return state.finished


def summary(state: MatchState) -> dict:
    start_score = state.rules.start_score
    points = start_score - state.scores[0]
    darts = state.darts_thrown
    return {
        "darts": darts,
        "points": points,
        "avg3": points * 3 / darts if darts else 0,
        "finished": state.finished,
    }
