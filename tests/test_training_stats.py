"""Testy akceptacyjne statystyk treningowych i mapy pól (karta T19.1)."""
from datetime import datetime

import pytest

from app.services.training_stats import (
    SessionRec, TDartRec, field_map, training_stats, variant_key,
)


def at(minute):
    return datetime(2027, 1, 1, 9, minute)


def S(sid, game, status="finished", summary=None, config=None, minute=0):
    return SessionRec(id=sid, game=game, config=config or {}, status=status,
                      summary=summary, finished_at=at(minute))


def T(sid, seg, ring, tseg=None, tring=None, points=0, visit=1, before=0, bust=False,
      inferred=False):
    return TDartRec(session_id=sid, seg=seg, ring=ring, points=points, is_bust=bust,
                    visit_no=visit, remaining_before=before, target_seg=tseg,
                    target_ring=tring, target_inferred=inferred)


def clock(sid, pairs):
    """pairs: (cel, seg, ring) — cel to pole, które podpowiada gra."""
    return [T(sid, seg, ring, tseg=target, tring="ANY") for target, seg, ring in pairs]


def test_around_clock_results_and_weakest():
    a1 = [(n, n, "S") for n in range(1, 21) if n != 3]
    a1 += [(3, 19, "S"), (3, 17, "S"), (3, 3, "S")]
    a1 += [(25, 20, "S"), (25, 25, "S")]
    a2 = [(n, n, "S") for n in range(1, 21)] + [(25, 25, "S")]
    a3 = [(1, 0, "MISS"), (1, 0, "MISS"), (1, 1, "S"), (2, 2, "S")]
    sessions = [S("A1", "around_clock", summary={"darts": 24}, minute=1),
                S("A2", "around_clock", summary={"darts": 21}, minute=2),
                S("A3", "around_clock", status="abandoned")]
    darts = clock("A1", a1) + clock("A2", a2) + clock("A3", a3)
    r = training_stats("around_clock", sessions, darts)
    assert (r["best_darts"], r["avg_darts"]) == (21, 22.5)
    assert r["trend"] == [["A1", 24], ["A2", 21]]
    assert (r["hit_pct"][1], r["hit_pct"][2], r["hit_pct"][3], r["hit_pct"][25]) == (
        60.0, 100.0, 50.0, 66.67)
    assert r["weakest"] == [3, 1, 25]


def test_target_practice_accuracy():
    throws = [(20, "T"), (20, "S"), (1, "T"), (5, "T"), (20, "T"), (20, "T")]
    darts = [T("T1", s, r, tseg=20, tring="T") for s, r in throws]
    r = training_stats("target_practice", [S("T1", "target_practice", status="abandoned")], darts)
    assert r["hit_pct"] == 50.0 and r["wrong_ring_pct"] == 16.67
    assert r["right_pct"] == 16.67 and r["left_pct"] == 16.67
    assert r["longest_streak"] == 2


def bobs_sessions():
    return [S("B1", "bobs27", summary={"score": -3, "completed": False, "rounds": 5}),
            S("B2", "bobs27", summary={"score": -11, "completed": False, "rounds": 6}),
            S("B3", "bobs27", status="abandoned")]


def bobs_darts():
    miss = lambda sid, rnd: T(sid, 0, "MISS", tseg=rnd, tring="D")
    darts = [miss("B1", rnd) for rnd in range(1, 6) for _ in range(3)]
    darts += [T("B2", 1, "D", tseg=1, tring="D"), miss("B2", 1), miss("B2", 1)]
    darts += [miss("B2", rnd) for rnd in range(2, 7) for _ in range(3)]
    darts += [T("B3", 1, "D", tseg=1, tring="D"), T("B3", 1, "D", tseg=1, tring="D"),
              miss("B3", 1)]
    return darts


def test_bobs27_results_and_doubles():
    r = training_stats("bobs27", bobs_sessions(), bobs_darts())
    assert (r["best_score"], r["avg_score"], r["completed_pct"]) == (-3, -7.0, 0.0)
    assert r["dropouts"] == {5: 1, 6: 1} and r["dropout_round"] == 5
    assert r["double_pct"]["D1"] == 33.33 and r["double_pct"]["D2"] == 0.0


def scoring_darts():
    s1 = [T("S1", 20, "T", 20, "ANY", points=60, visit=1) for _ in range(3)]
    s1 += [T("S1", 20, "S", 20, "ANY", points=20, visit=2),
           T("S1", 1, "S", 20, "ANY", points=1, visit=2),
           T("S1", 5, "S", 20, "ANY", points=5, visit=2)]
    s2 = [T("S2", 20, "T", 20, "ANY", points=60, visit=1),
          T("S2", 20, "S", 20, "ANY", points=20, visit=1),
          T("S2", 20, "S", 20, "ANY", points=20, visit=1)]
    return s1, s2


def test_scoring_single_session():
    s1, _ = scoring_darts()
    r = training_stats("scoring", [S("S1", "scoring", summary={})], s1)
    assert r["avg3"] == 103.0 and r["target_treble_pct"] == 50.0
    assert r["visit_bands"] == {180: 1, 171: 0, 140: 0, 100: 0, 60: 0}
    assert r["worst_visit"] == 26 and r["visit_spread"] == 77.0


def test_scoring_with_abandoned_session():
    s1, s2 = scoring_darts()
    sessions = [S("S1", "scoring", summary={}), S("S2", "scoring", status="abandoned")]
    r = training_stats("scoring", sessions, s1 + s2)
    assert r["avg3"] == 102.0 and r["target_treble_pct"] == 44.44
    assert r["visit_bands"] == {180: 1, 171: 0, 140: 0, 100: 1, 60: 0}
    assert r["visit_spread"] == 62.89


def checkout_data():
    att = lambda *rows: {"attempts": [{"number": n, "success": ok, "darts": d}
                                      for n, ok, d in rows]}
    sessions = [
        S("C1", "checkout", config={"mode": "random", "range": "2-40"},
          summary={**att((40, True, 1), (32, False, 3)), "max_level": None}),
        S("C2", "checkout", config={"mode": "121"},
          summary={**att((121, True, 6), (122, False, 9)), "max_level": 121}),
        S("C3", "checkout", status="abandoned", config={"mode": "random", "range": "2-40"}),
    ]
    darts = [T("C1", 20, "D", 20, "D"), T("C1", 16, "S", 16, "D"),
             T("C2", 4, "D", 8, "D"), T("C3", 20, "T", 20, "T")]
    return sessions, darts


def test_checkout_results_and_doubles():
    sessions, darts = checkout_data()
    r = training_stats("checkout", sessions, darts)
    assert r["success_pct"] == {"2-40": 50.0, "121": 50.0}
    assert r["darts_per_success"] == 3.5 and r["max_level"] == 121
    assert r["double_pct"] == 33.33


def test_x01_solo_results():
    cfg = {"start_score": 101, "out_mode": "double"}
    sessions = [S("X1", "x01_solo", config=cfg, summary={"darts": 3, "finished": True}),
                S("X2", "x01_solo", config=cfg, summary={"darts": 5, "finished": True}),
                S("X3", "x01_solo", status="abandoned", config=cfg)]
    d = lambda sid, seg, ring, pts, before, visit: T(sid, seg, ring, points=pts,
                                                     before=before, visit=visit)
    darts = [d("X1", 20, "T", 60, 101, 1), d("X1", 1, "S", 1, 41, 1), d("X1", 20, "D", 40, 40, 1),
             d("X2", 20, "S", 20, 101, 1), d("X2", 20, "S", 20, 81, 1), d("X2", 20, "S", 20, 61, 1),
             d("X2", 1, "S", 1, 41, 2), d("X2", 20, "D", 40, 40, 2),
             d("X3", 20, "T", 60, 101, 1), d("X3", 1, "S", 1, 41, 1), d("X3", 20, "S", 20, 40, 1)]
    r = training_stats("x01_solo", sessions, darts)
    assert (r["best_leg"], r["avg_leg_darts"], r["avg3"], r["checkout_pct"]) == (
        3, 4.0, 77.18, 66.67)


def test_field_map_known_and_inferred():
    darts = [T("s", 20, "T", 20, "T"), T("s", 20, "S", 20, "T"),
             T("s", 16, "D", 16, "D"), T("s", 8, "D", 16, "D"), T("s", 16, "S", 16, "D"),
             T("s", 20, "T", 20, "T", inferred=True), T("s", 5, "S", 5, "ANY")]
    r = field_map(darts)
    assert r["known"] == {"T20": {"attempts": 2, "hits": 1, "pct": 50.0},
                          "D16": {"attempts": 3, "hits": 1, "pct": 33.33}}
    assert r["inferred"] == {"T20": {"attempts": 1, "hits": 1, "pct": 100.0}}


@pytest.mark.parametrize("game", ["around_clock", "target_practice", "bobs27", "scoring",
                                  "checkout", "x01_solo"])
def test_every_game_without_data(game):
    r = training_stats(game, [], [])
    for value in r.values():
        if isinstance(value, dict) and value:
            assert set(value.values()) == {0}  # liczniki przedziałów wizyt
        else:
            assert value in (0, None, [], {})


def test_variant_key_is_sorted_json():
    assert variant_key("checkout", {"b": 1, "a": 2}) == '{"a": 2, "b": 1}'
