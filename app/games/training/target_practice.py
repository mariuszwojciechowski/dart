"""Celność na wybranym polu."""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.games.x01 import Dart
from app.games.route import RoutePreferences
from app.games.training.base import Target, checked_config, is_int, random_double


PRESETS = {
    "t20": ("T20", 60),
    "t19": ("T19", 60),
    "d16": ("D16", 30),
    "s20": ("S20", 99),
    "bull": ("D25", 30),
    "d_random": ("D*", 30),
}


@dataclass(frozen=True)
class State:
    seed: int
    target_seg: int | None
    target_ring: str
    random_double: bool
    change_every: int
    darts_limit: int
    darts: int = 0
    hits: int = 0
    wrong_ring: int = 0
    current_streak: int = 0
    longest_streak: int = 0


def config(raw: dict) -> dict:
    values = checked_config(raw, {"target", "darts", "change_every", "preset"})
    if "preset" in values:
        if set(values) != {"preset"}:
            raise ValueError("preset cannot be combined with target options")
        preset = values["preset"]
        if preset not in PRESETS:
            raise ValueError("invalid preset")
        target, darts = PRESETS[preset]
        return {"target": target, "darts": darts, "change_every": 3 if target == "D*" else None}

    if "target" not in values or "darts" not in values:
        raise ValueError("target and darts are required")
    target = values["target"]
    darts = values["darts"]
    if not isinstance(target, str) or not is_int(darts) or not 1 <= darts <= 999:
        raise ValueError("invalid target or darts")
    match = re.fullmatch(r"([SDT])(\d+|\*)", target)
    if match is None:
        raise ValueError("invalid target")
    ring, segment_text = match.groups()
    if segment_text == "*":
        if ring != "D":
            raise ValueError("only D* is random")
        segment = None
        random_target = True
    else:
        segment = int(segment_text)
        random_target = False
        if str(segment) != segment_text or not (1 <= segment <= 20 or (ring in ("S", "D") and segment == 25)):
            raise ValueError("invalid target")
    change_every = values.get("change_every", 3)
    if random_target:
        if not is_int(change_every) or change_every < 1:
            raise ValueError("change_every must be positive")
    elif "change_every" in values:
        raise ValueError("change_every requires D*")
    return {
        "target": target,
        "darts": darts,
        "change_every": change_every if random_target else None,
    }


def start(game_config: dict, seed: int) -> State:
    target = game_config["target"]
    if target == "D*":
        return State(
            seed=seed,
            target_seg=None,
            target_ring="D",
            random_double=True,
            change_every=game_config["change_every"],
            darts_limit=game_config["darts"],
        )
    return State(
        seed=seed,
        target_seg=int(target[1:]),
        target_ring=target[0],
        random_double=False,
        change_every=1,
        darts_limit=game_config["darts"],
    )


def next_target(state: State, prefs: RoutePreferences | None = None) -> Target | None:
    if finished(state):
        return None
    if state.random_double:
        draw_no = state.darts // state.change_every + 1
        return Target(random_double(state.seed, draw_no), "D")
    return Target(state.target_seg, state.target_ring)


def apply(state: State, dart: Dart) -> State:
    if finished(state):
        raise ValueError("training game is finished")
    if not isinstance(dart, Dart):
        raise ValueError("dart must be a Dart")
    target = next_target(state)
    hit = dart.seg == target.seg and dart.ring == target.ring
    wrong_ring = dart.seg == target.seg and dart.ring != target.ring
    streak = state.current_streak + 1 if hit else 0
    return State(
        seed=state.seed,
        target_seg=state.target_seg,
        target_ring=state.target_ring,
        random_double=state.random_double,
        change_every=state.change_every,
        darts_limit=state.darts_limit,
        darts=state.darts + 1,
        hits=state.hits + int(hit),
        wrong_ring=state.wrong_ring + int(wrong_ring),
        current_streak=streak,
        longest_streak=max(state.longest_streak, streak),
    )


def finished(state: State) -> bool:
    return state.darts >= state.darts_limit


def summary(state: State) -> dict:
    return {
        "darts": state.darts,
        "hits": state.hits,
        "wrong_ring": state.wrong_ring,
        "longest_streak": state.longest_streak,
    }
