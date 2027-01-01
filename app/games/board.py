"""Geometria tarczy: punkt (mm od środka) ↔ pole lotki (T20.1).

Układ: x w prawo, y w górę, pole 20 na górze, numeracja zgodnie z ruchem wskazówek.
"""
from __future__ import annotations

from math import atan2, cos, degrees, hypot, radians, sin

ORDER = (20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5)
BULL_R = 6.35
OUTER_BULL_R = 15.9
TRIPLE = (99.0, 107.0)
DOUBLE = (162.0, 170.0)
TRIPLE_CENTRE = 103.0
DOUBLE_CENTRE = 166.0


def field_at(x_mm: float, y_mm: float) -> tuple[int, str]:
    r = hypot(x_mm, y_mm)
    if r <= BULL_R:
        return (25, "D")
    if r <= OUTER_BULL_R:
        return (25, "S")
    if r > DOUBLE[1]:
        return (0, "MISS")
    angle = degrees(atan2(x_mm, y_mm)) % 360  # 0° = góra, zgodnie z ruchem wskazówek
    seg = ORDER[int((angle + 9) // 18) % 20]
    if TRIPLE[0] <= r <= TRIPLE[1]:
        return (seg, "T")
    if DOUBLE[0] <= r <= DOUBLE[1]:
        return (seg, "D")
    return (seg, "S")


def field_centre(seg: int, ring: str) -> tuple[float, float] | None:
    if ring == "MISS":
        return None
    if seg == 25:
        return (0.0, 0.0) if ring in ("S", "D") else None
    if ring not in ("T", "D") or seg not in ORDER:
        return None  # środek pola single — czeka na decyzję właściciela (Q1)
    r = TRIPLE_CENTRE if ring == "T" else DOUBLE_CENTRE
    angle = radians(ORDER.index(seg) * 18)
    return (round(r * sin(angle), 3) + 0.0, round(r * cos(angle), 3) + 0.0)
