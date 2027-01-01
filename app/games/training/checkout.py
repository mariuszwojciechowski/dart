"""Ćwiczenie checkoutów w trybie losowym i 121."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from random import Random

from app.games.route import RoutePreferences, suggest_route
from app.games.training.base import Target, checked_config, is_int
from app.games.x01 import Dart, MatchState, Rules, initial_state, throw_dart


RANGES = {
    "2-40": (2, 40),
    "41-100": (41, 100),
    "61-121": (61, 121),
    "101-170": (101, 170),
}
PREFERENCES = RoutePreferences()


@dataclass(frozen=True)
class Attempt:
    number: int
    success: bool
    darts: int


@dataclass(frozen=True)
class State:
    seed: int
    mode: str
    candidates: tuple[int, ...]
    darts_per_attempt: int
    attempts_limit: int
    out_mode: str
    attempts: tuple[Attempt, ...]
    current_number: int
    match: MatchState
    visits_used: int = 0
    is_finished: bool = False


def config(raw: dict) -> dict:
    values = checked_config(raw, {"mode", "range", "darts", "attempts", "out_mode"})
    mode = values.get("mode", "random")
    if mode not in ("random", "121"):
        raise ValueError("invalid mode")
    if mode == "121" and "range" in values:
        raise ValueError("range is only available in random mode")
    range_name = values.get("range", "2-40") if mode == "random" else None
    if mode == "random" and (not isinstance(range_name, str) or range_name not in RANGES):
        raise ValueError("invalid range")
    darts = values.get("darts", 9 if mode == "121" else 3)
    if not is_int(darts) or darts not in (3, 9):
        raise ValueError("darts must be 3 or 9")
    if mode == "121" and darts != 9:
        raise ValueError("mode 121 requires 9 darts")
    attempts = values.get("attempts", 10)
    if not is_int(attempts) or not 1 <= attempts <= 100:
        raise ValueError("attempts must be between 1 and 100")
    out_mode = values.get("out_mode", "double")
    if out_mode not in ("straight", "double", "master"):
        raise ValueError("invalid out_mode")
    return {
        "mode": mode,
        "range": range_name,
        "darts": darts,
        "attempts": attempts,
        "out_mode": out_mode,
    }


def _rules(number: int, out_mode: str) -> Rules:
    return Rules(start_score=number, in_mode="straight", out_mode=out_mode)


@lru_cache(maxsize=32)
def _eligible_numbers(range_name: str, out_mode: str, visits: int) -> tuple[int, ...]:
    low, high = RANGES[range_name]
    result = []
    for number in range(low, high + 1):
        rules = _rules(number, out_mode)
        route = suggest_route(number, rules, True, 0, PREFERENCES)
        if route is not None and route.total_visits <= visits:
            result.append(number)
    if not result:
        raise ValueError("range has no checkout numbers for this dart budget")
    return tuple(result)


def _random_number(seed: int, attempt_no: int, candidates: tuple[int, ...]) -> int:
    return Random(f"{seed}:{attempt_no}").choice(candidates)


def _start_match(number: int, out_mode: str) -> MatchState:
    return initial_state(_rules(number, out_mode), players=1)


def start(game_config: dict, seed: int) -> State:
    visits = game_config["darts"] // 3
    candidates = (
        _eligible_numbers(game_config["range"], game_config["out_mode"], visits)
        if game_config["mode"] == "random" else ()
    )
    number = (
        _random_number(seed, 1, candidates)
        if game_config["mode"] == "random" else 121
    )
    return State(
        seed=seed,
        mode=game_config["mode"],
        candidates=candidates,
        darts_per_attempt=game_config["darts"],
        attempts_limit=game_config["attempts"],
        out_mode=game_config["out_mode"],
        attempts=(),
        current_number=number,
        match=_start_match(number, game_config["out_mode"]),
    )


def next_target(state: State, prefs: RoutePreferences | None = None) -> Target | None:
    if state.is_finished:
        return None
    route = suggest_route(
        state.match.scores[0],
        state.match.rules,
        state.match.opened[0],
        state.match.visit_darts,
        prefs or PREFERENCES,
    )
    if route is None or not route.darts:
        return None
    dart = route.darts[0]
    return Target(dart.seg, dart.ring)


def _restart(state: State, attempts: tuple[Attempt, ...], number: int) -> State:
    return State(
        seed=state.seed,
        mode=state.mode,
        candidates=state.candidates,
        darts_per_attempt=state.darts_per_attempt,
        attempts_limit=state.attempts_limit,
        out_mode=state.out_mode,
        attempts=attempts,
        current_number=number,
        match=_start_match(number, state.out_mode),
    )


def apply(state: State, dart: Dart) -> State:
    if state.is_finished:
        raise ValueError("training game is finished")
    next_match = throw_dart(state.match, dart)
    visits_used = state.visits_used + int(next_match.visit_darts == 0)
    success = next_match.finished
    failure = not success and visits_used >= state.darts_per_attempt // 3
    if not (success or failure):
        return State(
            seed=state.seed,
            mode=state.mode,
            candidates=state.candidates,
            darts_per_attempt=state.darts_per_attempt,
            attempts_limit=state.attempts_limit,
            out_mode=state.out_mode,
            attempts=state.attempts,
            current_number=state.current_number,
            match=next_match,
            visits_used=visits_used,
        )

    attempts = state.attempts + (
        Attempt(state.current_number, success, next_match.darts_thrown),
    )
    if len(attempts) >= state.attempts_limit:
        return State(
            seed=state.seed,
            mode=state.mode,
            candidates=state.candidates,
            darts_per_attempt=state.darts_per_attempt,
            attempts_limit=state.attempts_limit,
            out_mode=state.out_mode,
            attempts=attempts,
            current_number=state.current_number,
            match=next_match,
            visits_used=visits_used,
            is_finished=True,
        )

    if state.mode == "121":
        number = state.current_number + 1 if success else 121
    else:
        number = _random_number(state.seed, len(attempts) + 1, state.candidates)
    return _restart(state, attempts, number)


def finished(state: State) -> bool:
    return state.is_finished


def summary(state: State) -> dict:
    successes = sum(attempt.success for attempt in state.attempts)
    max_level = None
    if state.mode == "121":
        closed = [attempt.number for attempt in state.attempts if attempt.success]
        max_level = max(closed) if closed else None
    return {
        "attempts": [
            {"number": attempt.number, "success": attempt.success, "darts": attempt.darts}
            for attempt in state.attempts
        ],
        "successes": successes,
        "max_level": max_level,
        "current_number": state.current_number,
        "remaining": state.match.scores[0],
    }
