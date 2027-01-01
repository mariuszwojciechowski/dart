"""Testy akceptacyjne geometrii tarczy (karta T20.1)."""
import json
from pathlib import Path

import pytest

from app.games.board import field_at, field_centre

CASES = json.loads((Path(__file__).parent / "board_cases.json").read_text())


def test_cases_file_has_twenty_cases():
    assert len(CASES) == 20


@pytest.mark.parametrize("case", CASES, ids=[f"B{i}" for i in range(1, 21)])
def test_field_at_matches_shared_cases(case):
    assert field_at(case["x"], case["y"]) == (case["seg"], case["ring"])


def test_field_centre_of_rings():
    assert field_centre(20, "T") == (0, 103)
    assert field_centre(6, "D") == (166, 0)
    assert field_centre(3, "T") == (0, -103)
    assert field_centre(25, "D") == (0, 0)
    assert field_centre(25, "S") == (0, 0)
    assert field_centre(0, "MISS") is None


@pytest.mark.skip(reason="C6: czeka na odpowiedź właściciela (Q1, środek pola single)")
def test_field_centre_of_single_field():
    assert field_centre(20, "S") == (0, 57.45)


@pytest.mark.parametrize("seg", range(1, 21))
@pytest.mark.parametrize("ring", ["T", "D"])
def test_field_centre_round_trips_through_field_at(seg, ring):
    x, y = field_centre(seg, ring)
    assert field_at(x, y) == (seg, ring)
