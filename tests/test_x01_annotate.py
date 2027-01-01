"""Kolumny anotacji lotek meczu — przypadki z karty T14.1."""
import pytest

from app.games.x01 import Dart, Rules, annotate


def d(notation):
    if notation == "M":
        return Dart(0, "MISS")
    return Dart(int(notation[1:]), notation[0])


def row(info):
    return (info.seat, info.set_no, info.leg_no, info.visit_no, info.dart_no,
            info.remaining_before, info.points, info.is_bust)


@pytest.mark.parametrize("rules,throws,expected", [
    (Rules(), ["T20", "T20", "T20", "S20"], [
        (0, 1, 1, 1, 1, 501, 60, False),
        (0, 1, 1, 1, 2, 441, 60, False),
        (0, 1, 1, 1, 3, 381, 60, False),
        (1, 1, 1, 1, 1, 501, 20, False),
    ]),
    (Rules(start_score=101), ["T20", "T20", "S20"], [
        (0, 1, 1, 1, 1, 101, 0, True),
        (0, 1, 1, 1, 2, 41, 0, True),
        (1, 1, 1, 1, 1, 101, 20, False),
    ]),
    (Rules(in_mode="double"), ["S20", "D10", "S1"], [
        (0, 1, 1, 1, 1, 501, 0, False),
        (0, 1, 1, 1, 2, 501, 20, False),
        (0, 1, 1, 1, 3, 481, 1, False),
    ]),
    (Rules(start_score=2, legs_to_win=2), ["D1", "S1"], [
        (0, 1, 1, 1, 1, 2, 2, False),
        (1, 1, 2, 1, 1, 2, 0, True),
    ]),
    (Rules(), ["S1"] * 7, [
        (0, 1, 1, 1, 1, 501, 1, False),
        (0, 1, 1, 1, 2, 500, 1, False),
        (0, 1, 1, 1, 3, 499, 1, False),
        (1, 1, 1, 1, 1, 501, 1, False),
        (1, 1, 1, 1, 2, 500, 1, False),
        (1, 1, 1, 1, 3, 499, 1, False),
        (0, 1, 1, 2, 1, 498, 1, False),
    ]),
    (Rules(start_score=2, legs_to_win=2, sets_to_win=2),
     ["D1", "M", "M", "M", "D1"], [
        (0, 1, 1, 1, 1, 2, 2, False),
        (1, 1, 2, 1, 1, 2, 0, False),
        (1, 1, 2, 1, 2, 2, 0, False),
        (1, 1, 2, 1, 3, 2, 0, False),
        (0, 1, 2, 1, 1, 2, 2, False),
    ]),
])
def test_annotate_cases(rules, throws, expected):
    assert [row(info) for info in annotate(rules, 2, [d(item) for item in throws])] == expected
