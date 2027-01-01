"""Punktowanie treningowe na polu T20 lub T19."""
from __future__ import annotations

from dataclasses import dataclass

from app.games.x01 import Dart
from app.games.route import RoutePreferences
from app.games.training.base import Target, checked_config, is_int


@dataclass(frozen=True)
class State:
    target_seg: int
    visits: int
    darts: int = 0
    total: int = 0
    visit_scores: tuple[int, ...] = ()


def config(raw: dict) -> dict:
    values = checked_config(raw, {"target_seg", "visits"})
    target_seg = values.get("target_seg", 20)
    visits = values.get("visits", 10)
    if not is_int(target_seg) or not 1 <= target_seg <= 20:
        raise ValueError("target_seg must be between 1 and 20")
    if not is_int(visits) or not 1 <= visits <= 99:
        raise ValueError("visits must be between 1 and 99")
    return {"target_seg": target_seg, "visits": visits}


def start(game_config: dict, seed: int) -> State:
    return State(target_seg=game_config["target_seg"], visits=game_config["visits"])


def next_target(state: State, prefs: RoutePreferences | None = None) -> Target | None:
    return None if finished(state) else Target(state.target_seg, "T")


def apply(state: State, dart: Dart) -> State:
    if finished(state):
        raise ValueError("training game is finished")
    if not isinstance(dart, Dart):
        raise ValueError("dart must be a Dart")
    visit_scores = list(state.visit_scores)
    if state.darts % 3 == 0:
        visit_scores.append(dart.points)
    else:
        visit_scores[-1] += dart.points
    return State(
        target_seg=state.target_seg,
        visits=state.visits,
        darts=state.darts + 1,
        total=state.total + dart.points,
        visit_scores=tuple(visit_scores),
    )


def finished(state: State) -> bool:
    return state.darts >= state.visits * 3


def summary(state: State) -> dict:
    return {
        "total": state.total,
        "darts": state.darts,
        "avg3": state.total * 3 / state.darts if state.darts else 0,
        "visit_scores": list(state.visit_scores),
    }
