"""Dookoła zegara."""
from __future__ import annotations

from dataclasses import dataclass

from app.games.x01 import Dart
from app.games.route import RoutePreferences
from app.games.training.base import Target, TargetAttempt, checked_config, is_int


@dataclass(frozen=True)
class State:
    seed: int
    mode: str
    jumps: bool
    with_bull: bool
    darts_per_target: int | None
    target_seg: int
    target_darts: int
    darts: int
    hits: int
    targets: tuple[TargetAttempt, ...]
    is_finished: bool = False


def config(raw: dict) -> dict:
    values = checked_config(raw, {"mode", "jumps", "with_bull", "darts_per_target"})
    mode = values.get("mode", "any")
    jumps = values.get("jumps", False)
    with_bull = values.get("with_bull", True)
    limit = values.get("darts_per_target")
    if mode not in ("any", "single", "double", "triple"):
        raise ValueError("invalid mode")
    if not isinstance(jumps, bool) or not isinstance(with_bull, bool):
        raise ValueError("jumps and with_bull must be bools")
    if jumps and mode != "any":
        raise ValueError("jumps require mode any")
    if limit is not None and (not is_int(limit) or limit < 1):
        raise ValueError("darts_per_target must be positive or null")
    return {
        "mode": mode,
        "jumps": jumps,
        "with_bull": with_bull,
        "darts_per_target": limit,
    }


def start(game_config: dict, seed: int) -> State:
    return State(
        seed=seed,
        mode=game_config["mode"],
        jumps=game_config["jumps"],
        with_bull=game_config["with_bull"],
        darts_per_target=game_config["darts_per_target"],
        target_seg=1,
        target_darts=0,
        darts=0,
        hits=0,
        targets=(),
    )


def next_target(state: State, prefs: RoutePreferences | None = None) -> Target | None:
    if state.is_finished:
        return None
    if state.target_seg == 25:
        return Target(25, "ANY") if state.with_bull else None
    ring = {"any": "ANY", "single": "S", "double": "D", "triple": "T"}[state.mode]
    return Target(state.target_seg, ring)


def apply(state: State, dart: Dart) -> State:
    if state.is_finished:
        raise ValueError("training game is finished")
    if not isinstance(dart, Dart):
        raise ValueError("dart must be a Dart")
    target = next_target(state)
    if target is None:
        return State(**{**state.__dict__, "is_finished": True})

    hit = dart.seg == target.seg and (target.ring == "ANY" or dart.ring == target.ring)
    target_darts = state.target_darts + 1
    if state.target_darts:
        attempts = state.targets[:-1] + (
            TargetAttempt(target.seg, target_darts, hit or state.targets[-1].hit),
        )
    else:
        attempts = state.targets + (TargetAttempt(target.seg, target_darts, hit),)

    target_done = hit or (
        state.darts_per_target is not None and target_darts >= state.darts_per_target
    )
    target_seg = state.target_seg
    is_finished = False
    hits = state.hits + int(hit)
    if target_done:
        if state.target_seg == 25:
            is_finished = True
        else:
            step = 1
            if hit and state.jumps:
                step = {"S": 1, "D": 2, "T": 3}[dart.ring]
            target_seg += step
            if target_seg > 20:
                if state.with_bull:
                    target_seg = 25
                else:
                    is_finished = True
        target_darts = 0

    return State(
        seed=state.seed,
        mode=state.mode,
        jumps=state.jumps,
        with_bull=state.with_bull,
        darts_per_target=state.darts_per_target,
        target_seg=target_seg,
        target_darts=target_darts,
        darts=state.darts + 1,
        hits=hits,
        targets=attempts,
        is_finished=is_finished,
    )


def finished(state: State) -> bool:
    return state.is_finished


def summary(state: State) -> dict:
    return {
        "darts": state.darts,
        "hits": state.hits,
        "targets": [
            {"seg": target.seg, "darts": target.darts, "hit": target.hit}
            for target in state.targets
        ],
    }
