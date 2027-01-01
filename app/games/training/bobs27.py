"""Bob's 27 — doubla i Bull."""
from __future__ import annotations

from dataclasses import dataclass

from app.games.x01 import Dart
from app.games.route import RoutePreferences
from app.games.training.base import Target, checked_config


@dataclass(frozen=True)
class State:
    score: int = 27
    round_no: int = 1
    round_darts: int = 0
    round_hits: int = 0
    round_points: int = 0
    rounds: int = 0
    hits: tuple[int, ...] = ()
    completed: bool = False
    is_finished: bool = False


def config(raw: dict) -> dict:
    return checked_config(raw, set())


def start(game_config: dict, seed: int) -> State:
    return State()


def next_target(state: State, prefs: RoutePreferences | None = None) -> Target | None:
    if state.is_finished:
        return None
    if state.round_no <= 20:
        return Target(state.round_no, "D")
    return Target(25, "D")


def apply(state: State, dart: Dart) -> State:
    if state.is_finished:
        raise ValueError("training game is finished")
    if not isinstance(dart, Dart):
        raise ValueError("dart must be a Dart")
    bull_round = state.round_no == 21
    if bull_round:
        hit = dart.seg == 25 and dart.ring in ("S", "D")
        points = (25 if dart.ring == "S" else 50) if hit else 0
    else:
        hit = dart.seg == state.round_no and dart.ring == "D"
        points = 2 * state.round_no if hit else 0
    round_hits = state.round_hits + int(hit)
    round_points = state.round_points + points
    round_darts = state.round_darts + 1
    if round_darts < 3:
        return State(
            score=state.score,
            round_no=state.round_no,
            round_darts=round_darts,
            round_hits=round_hits,
            round_points=round_points,
            rounds=state.rounds,
            hits=state.hits,
            completed=state.completed,
            is_finished=False,
        )

    delta = round_points if round_hits else (-50 if bull_round else -2 * state.round_no)
    score = state.score + delta
    rounds = state.rounds + 1
    hits = state.hits + (round_hits,)
    completed = bull_round and score > 0
    is_finished = score <= 0 or bull_round
    return State(
        score=score,
        round_no=state.round_no + 1,
        round_darts=0,
        round_hits=0,
        round_points=0,
        rounds=rounds,
        hits=hits,
        completed=completed,
        is_finished=is_finished,
    )


def finished(state: State) -> bool:
    return state.is_finished


def summary(state: State) -> dict:
    return {
        "score": state.score,
        "completed": state.completed,
        "rounds": state.rounds,
        "hits": list(state.hits),
    }
