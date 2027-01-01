"""Testy akceptacyjne silnika statystyk meczowych (karta T16.1)."""

import pytest

from app.games.x01 import Dart, Rules, annotate
from app.services.stats import DartRec, LegRec, MatchRec, player_stats, set_stats

A, B = 1, 2


def D(seg, ring):
    return Dart(seg, ring)


def m1(out_mode="double", status="finished"):
    """Mecz M1 z karty: 101, double out, best of 3; A = miejsce 0, B = miejsce 1."""
    raw = [
        # leg 1 (A zaczyna)
        (A, [D(20, "S")] * 3), (B, [D(20, "T"), D(5, "S"), D(1, "S")]),
        (A, [D(1, "S"), D(20, "D")]),
        # leg 2 (B zaczyna)
        (B, [D(20, "S")] * 3), (A, [D(20, "T"), D(20, "T")]),
        (B, [D(9, "S"), D(16, "D")]),
        # leg 3 (A zaczyna)
        (A, [D(20, "T"), D(1, "S"), D(20, "S")]), (B, [D(20, "T"), D(20, "T")]),
        (A, [D(5, "D"), D(5, "S"), D(1, "S")]), (B, [D(20, "S"), D(1, "S"), D(10, "D")]),
    ]
    throws = [(p, d) for p, ds in raw for d in ds]
    rules = Rules(start_score=101, in_mode="straight", out_mode="double", legs_to_win=2)
    infos = annotate(rules, 2, [d for _, d in throws])
    set_of = {(A, 1): 11, (A, 2): 12, (A, 3): 12, (B, 1): 21, (B, 2): 21, (B, 3): 21}
    darts = [
        DartRec(leg_id=i.leg_no, player_id=p, set_id=set_of[(p, i.leg_no)],
                visit_no=i.visit_no, seg=d.seg, ring=d.ring, points=i.points,
                is_bust=i.is_bust, remaining_before=i.remaining_before,
                target_seg=None, target_ring=None)
        for (p, d), i in zip(throws, infos)
    ]
    match = MatchRec(id=1, status=status, out_mode=out_mode, winner_player_id=B,
                     player_ids=(A, B), sets_won={})
    legs = [LegRec(1, 1, A), LegRec(2, 1, B), LegRec(3, 1, B)]
    return [match], legs, darts


def stats(pid, **kw):
    matches, legs, darts = m1(**kw)
    return player_stats(pid, matches, legs, darts)


def synth(points, player=A, leg_id=1, visit_no=None, targets=None, hits=None):
    """Ręczne lotki: punkty po kolei, po 3 na wizytę."""
    remaining, result = 1001, []
    for n, pts in enumerate(points):
        seg, ring = (hits[n] if hits else (pts, "S"))
        tgt = targets[n] if targets else (None, None)
        result.append(DartRec(
            leg_id=leg_id, player_id=player, set_id=1,
            visit_no=(n // 3 + 1) if visit_no is None else visit_no,
            seg=seg, ring=ring, points=pts, is_bust=False, remaining_before=remaining,
            target_seg=tgt[0], target_ring=tgt[1]))
        remaining -= pts
    return result


def one_match(status="finished", winner=A, players=(A, B), sets_won=None, out_mode="double"):
    return MatchRec(id=1, status=status, out_mode=out_mode, winner_player_id=winner,
                    player_ids=tuple(players), sets_won=sets_won or {})


def test_s1_average_and_first9_for_a():
    s = stats(A)
    assert s["darts"] == 13
    assert s["avg3"] == 45.69 and s["first9"] == 45.69
    assert s["avg3_won"] == 60.6 and s["avg3_lost"] == 36.38


def test_s2_doubles_and_checkout_for_a():
    s = stats(A)
    assert s["doubles"] == {"D20": {"attempts": 2, "hits": 1},
                            "D10": {"attempts": 1, "hits": 0},
                            "D5": {"attempts": 1, "hits": 0}}
    assert s["checkout_pct"] == 25.0
    assert s["finishing_doubles"] == {"D20": 1}
    assert s["best_checkout"] == 41


def test_s3_legs_and_visits_for_a():
    s = stats(A)
    assert s["best_leg"] == 5
    assert s["legs_within"] == {9: 1, 12: 1, 15: 1, 18: 1}
    assert s["best_visit"] == 81 and s["busts"] == 1


def test_s4_balance_and_h2h_for_a():
    s = stats(A)
    assert (s["matches_won"], s["matches_lost"]) == (0, 1)
    assert (s["legs_won"], s["legs_lost"]) == (1, 2)
    assert (s["sets_won"], s["sets_lost"]) == (0, 0)
    assert s["h2h"] == {B: {"won": 0, "lost": 1}}


def test_s5_stats_for_b():
    s = stats(B)
    assert s["darts"] == 13 and s["avg3"] == 48.0
    assert s["avg3_won"] == 42.6 and s["avg3_lost"] == 66.0
    assert s["checkout_pct"] == 50.0
    assert s["best_leg"] == 5
    assert s["legs_within"][9] == 2
    assert s["busts"] == 1
    assert (s["matches_won"], s["matches_lost"]) == (1, 0)
    assert (s["legs_won"], s["legs_lost"]) == (2, 1)


def test_s6_set_11_for_a():
    matches, legs, darts = m1()
    s = set_stats(A, 11, matches, legs, darts)
    assert s["darts"] == 5 and s["avg3"] == 60.6
    assert (s["legs_won"], s["legs_lost"]) == (1, 0)
    assert (s["matches_won"], s["matches_lost"]) == (0, 0)
    assert s["matches_mixed"] == 1


def test_s7_set_12_for_a():
    matches, legs, darts = m1()
    s = set_stats(A, 12, matches, legs, darts)
    assert s["darts"] == 8 and s["avg3"] == 36.38
    assert (s["legs_won"], s["legs_lost"]) == (0, 2)
    assert (s["matches_won"], s["matches_lost"]) == (0, 0)
    assert s["matches_mixed"] == 1


def test_s8_set_21_for_b():
    matches, legs, darts = m1()
    s = set_stats(B, 21, matches, legs, darts)
    assert (s["matches_won"], s["matches_lost"]) == (1, 0)
    assert s["matches_mixed"] == 0


def test_s9_first9_versus_avg3_and_best_leg():
    darts = synth([20] * 9 + [1, 1, 1])
    s = player_stats(A, [one_match()], [LegRec(1, 1, A)], darts)
    assert s["first9"] == 60.0 and s["avg3"] == 45.75 and s["best_leg"] == 12


def test_s10_abandoned_match_is_outside_balance():
    s = stats(A, status="abandoned")
    assert (s["matches_won"], s["matches_lost"]) == (0, 0)
    assert (s["legs_won"], s["legs_lost"]) == (0, 0)
    assert (s["sets_won"], s["sets_lost"]) == (0, 0)
    assert s["h2h"] == {}
    assert s["avg3"] == 45.69 and s["best_leg"] == 5
    assert s["doubles"]["D20"] == {"attempts": 2, "hits": 1}


def test_s11_route_follow_and_hits():
    targets = [(20, "T"), (20, "T"), (20, "T"), (None, None)]
    hits = [(20, "T"), (20, "S"), (20, "T"), (5, "S")]
    darts = synth([60, 20, 60, 5], targets=targets, hits=hits)
    s = player_stats(A, [one_match()], [LegRec(1, 1, None)], darts)
    assert s["route_follow_pct"] == 66.67
    assert s["hits"] == {"T20": 2, "S20": 1, "S5": 1}


def test_s12_sets_balance():
    match = one_match(winner=A, sets_won={A: 2, B: 1})
    a = player_stats(A, [match], [], [])
    b = player_stats(B, [match], [], [])
    assert (a["sets_won"], a["sets_lost"]) == (2, 1)
    assert (b["sets_won"], b["sets_lost"]) == (1, 2)


def test_s13_no_darts():
    s = player_stats(A, [], [], [])
    assert s["darts"] == 0 and s["busts"] == 0
    assert s["avg3"] is None and s["first9"] is None
    assert s["checkout_pct"] is None and s["best_leg"] is None


def test_s14_visit_bands_are_disjoint():
    darts = []
    for n, total in enumerate([180, 140, 100, 99, 60, 59], start=1):
        darts.append(DartRec(leg_id=1, player_id=A, set_id=1, visit_no=n, seg=1, ring="S",
                             points=total, is_bust=False, remaining_before=1001,
                             target_seg=None, target_ring=None))
    s = player_stats(A, [one_match()], [LegRec(1, 1, None)], darts)
    assert s["visit_bands"] == {180: 1, 171: 0, 140: 1, 100: 1, 60: 2}


def test_s15_checkout_visit_pct():
    assert stats(A)["checkout_visit_pct"] == 20.0


def test_s16_three_player_match_has_no_h2h():
    match = one_match(winner=A, players=(A, B, 3))
    s = player_stats(A, [match], [], [])
    assert s["h2h"] == {} and s["matches_won"] == 1


def test_s17_straight_out_has_no_checkout_percentages():
    s = stats(A, out_mode="straight")
    assert s["checkout_pct"] is None and s["checkout_visit_pct"] is None
    assert s["best_checkout"] == 41
