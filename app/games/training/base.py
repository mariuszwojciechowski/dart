"""Wspólne typy i walidacja silników treningowych."""
from __future__ import annotations

from dataclasses import dataclass
from random import Random
from typing import Literal


TargetRing = Literal["S", "D", "T", "ANY"]


@dataclass(frozen=True)
class Target:
    seg: int
    ring: TargetRing

    def __post_init__(self) -> None:
        if self.ring not in ("S", "D", "T", "ANY"):
            raise ValueError("ring must be S, D, T or ANY")
        if not isinstance(self.seg, int) or isinstance(self.seg, bool):
            raise ValueError("target segment must be an integer")
        if self.ring == "T":
            valid = 1 <= self.seg <= 20
        else:
            valid = 1 <= self.seg <= 20 or self.seg == 25
        if not valid:
            raise ValueError("target segment must be 1..20 or 25")


@dataclass(frozen=True)
class TargetAttempt:
    seg: int
    darts: int
    hit: bool


def checked_config(raw: dict, allowed: set[str]) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("config must be a dict")
    if set(raw) - allowed:
        raise ValueError("unknown config key")
    return dict(raw)


def is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def random_double(seed: int, draw_no: int) -> int:
    return Random(f"{seed}:{draw_no}").randint(1, 20)
