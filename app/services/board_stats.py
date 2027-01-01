"""Analiza trafień z tarczy i porównanie zestawów (T21.1) — czyste funkcje."""
from __future__ import annotations

from dataclasses import dataclass
from math import floor, hypot, sqrt

from app.games.board import field_centre
from app.services.stats import set_stats


@dataclass(frozen=True)
class BoardDart:
    x_mm: float | None
    y_mm: float | None
    target_seg: int | None
    target_ring: str | None
    set_id: int | None


def _usable(darts: list[BoardDart]) -> list[tuple[BoardDart, tuple[float, float]]]:
    """Lotki ze współrzędnymi i celem, którego środek znamy."""
    result = []
    for d in darts:
        if d.x_mm is None or d.y_mm is None or d.target_seg is None or d.target_ring in (None, "ANY"):
            continue
        centre = field_centre(d.target_seg, d.target_ring)
        if centre is not None:
            result.append((d, centre))
    return result


def group(darts: list[BoardDart]) -> dict:
    used = _usable(darts)
    if not used:
        return {"darts": 0, "offset": None, "offset_mm": None, "spread_mm": None, "centre": None}
    n = len(used)
    offsets = [(d.x_mm - cx, d.y_mm - cy) for d, (cx, cy) in used]
    mx = sum(o[0] for o in offsets) / n
    my = sum(o[1] for o in offsets) / n
    spread = sqrt(sum((ox - mx) ** 2 + (oy - my) ** 2 for ox, oy in offsets) / n)
    return {
        "darts": n,
        "offset": [round(mx, 2) + 0.0, round(my, 2) + 0.0],
        "offset_mm": round(hypot(mx, my), 2),
        "spread_mm": round(spread, 2),
        "centre": [round(sum(d.x_mm for d, _ in used) / n, 2) + 0.0,
                   round(sum(d.y_mm for d, _ in used) / n, 2) + 0.0],
    }


def heatmap(darts: list[BoardDart], cell_mm: float = 10) -> dict:
    cells: dict[str, int] = {}
    total = 0
    for d in darts:
        if d.x_mm is None or d.y_mm is None:
            continue
        key = f"{floor(d.x_mm / cell_mm)},{floor(d.y_mm / cell_mm)}"
        cells[key] = cells.get(key, 0) + 1
        total += 1
    return {"cells": cells, "cell_mm": cell_mm, "darts": total}


def compare_sets(player_id: int, set_ids: list[int], matches: list, legs: list,
                 darts: list, board_darts: list[BoardDart]) -> list[dict]:
    if not 2 <= len(set_ids) <= 3:
        raise ValueError("compare 2 or 3 sets")
    return [
        {
            "set_id": set_id,
            "stats": set_stats(player_id, set_id, matches, legs, darts),
            "board": group([d for d in board_darts if d.set_id == set_id]),
        }
        for set_id in set_ids
    ]
