"""Testy akceptacyjne silnika ELO (karta T16b.1)."""
from datetime import datetime

import pytest

from app.services.elo import MatchRec, replay

T0 = datetime(2027, 1, 1, 9, 0)


def ap(value):
    return pytest.approx(value, abs=0.01)


def rec(mid, players, winner=None, status="finished", at=T0):
    """players: lista (id, legi); zwycięzca domyślnie pierwszy."""
    tup = tuple((pid, 0, legs) for pid, legs in players)
    return MatchRec(id=mid, status=status, finished_at=at,
                    winner_player_id=players[0][0] if winner is None else winner,
                    players=tup)


def duel(mid, a="A", b="B", at=T0):
    return rec(mid, [(a, 1), (b, 0)], at=at)


def test_e1_two_new_players():
    result = replay([duel(1)])
    assert result["A"].rating == ap(1516) and result["B"].rating == ap(1484)
    assert result["A"].history == [(1, ap(16))]


def test_e2_three_players_with_distinct_places():
    r = replay([rec(1, [("A", 2), ("B", 1), ("C", 0)])])
    assert (r["A"].rating - 1500, r["B"].rating - 1500, r["C"].rating - 1500) == (
        ap(16), ap(0), ap(-16))


def test_e3_tie_for_second_place():
    r = replay([rec(1, [("A", 2), ("B", 0), ("C", 0)])])
    assert (r["A"].rating - 1500, r["B"].rating - 1500, r["C"].rating - 1500) == (
        ap(16), ap(-8), ap(-8))


def test_e4_four_players():
    r = replay([rec(1, [("A", 3), ("B", 2), ("C", 1), ("D", 0)])])
    deltas = [r[p].rating - 1500 for p in "ABCD"]
    assert deltas == [ap(16), ap(5.33), ap(-5.33), ap(-16)]


def test_e5_provisional_period_ends_after_ten_matches():
    matches = [duel(i, at=datetime(2027, 1, 1, 9, i)) for i in range(1, 12)]
    assert replay(matches[:1])["A"].rating == ap(1516)
    nine = replay(matches[:9])
    assert nine["A"].rating == ap(1602.98) and nine["A"].provisional is True
    ten = replay(matches[:10])
    assert ten["A"].rating == ap(1610.47) and ten["B"].rating == ap(1389.53)
    assert ten["A"].provisional is False
    eleven = replay(matches)
    assert eleven["A"].history[-1][1] == ap(4.38)
    assert eleven["A"].rating == ap(1614.85) and eleven["B"].rating == ap(1385.15)


def test_e6_order_by_finished_at_not_by_list():
    m1 = duel(2, "A", "B", at=datetime(2027, 1, 1, 9, 0))
    m2 = duel(1, "B", "C", at=datetime(2027, 1, 1, 10, 0))
    r = replay([m2, m1])
    assert (r["A"].rating, r["B"].rating, r["C"].rating) == (ap(1516), ap(1500.74), ap(1483.26))


def test_e7_same_finished_at_ordered_by_id():
    later = duel(5, "A", "B")
    earlier = duel(4, "B", "C")
    r = replay([later, earlier])
    assert [mid for mid, _ in r["B"].history] == [4, 5]


def test_e8_unfinished_or_single_player_matches_are_skipped():
    skipped = [rec(1, [("A", 1), ("B", 0)], status="abandoned"),
               rec(2, [("A", 1), ("B", 0)], status="in_progress"),
               rec(3, [("A", 1)])]
    assert replay(skipped) == {}


def test_e9_match_of_merged_same_player_is_skipped():
    assert replay([rec(1, [("A", 1), ("A", 0)])]) == {}


def test_e10_no_matches():
    assert replay([]) == {}
