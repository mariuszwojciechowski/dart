"""Walidacja lotki wpisanej z tarczy (T20a): współrzędne muszą zgadzać się z polem lotki."""
from __future__ import annotations

from app.games.board import field_at

INPUT_MODES = {"keys", "kbd", "board"}
MAX_MM = 225


def check_dart_input(input_mode: str, seg: int, ring: str,
                     x_mm: float | None, y_mm: float | None) -> str | None:
    """Komunikat błędu albo None, gdy sposób wpisu i współrzędne są poprawne."""
    if input_mode not in INPUT_MODES:
        return "Nieznany sposób wpisywania lotki."
    if input_mode != "board":
        return "Współrzędne tylko przy wpisie z tarczy." if (x_mm is not None or y_mm is not None) else None
    if x_mm is None or y_mm is None:
        return "Wpis z tarczy wymaga współrzędnych x i y."
    for value in (x_mm, y_mm):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or abs(value) > MAX_MM:
            return "Współrzędne poza tarczą."
    if field_at(x_mm, y_mm) != (seg, ring):
        return "Współrzędne nie zgadzają się z polem lotki."
    return None
