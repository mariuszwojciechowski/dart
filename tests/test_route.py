"""Akceptacyjne przypadki podpowiadacza trasy z PLAN.md §5."""
from time import perf_counter

import pytest

from app.games.x01 import Rules, initial_state, throw_dart
from app.games.route import RoutePreferences, suggest_route


def fields(route):
    return [[(dart.seg, dart.ring) for dart in visit.darts] for visit in route.visits]


def finish_route(route, rules):
    state = initial_state(rules, players=1)
    for dart in route.darts:
        state = throw_dart(state, dart)
        assert not state.last_bust
    return state


def test_501_double_out_has_three_visits_and_nine_darter_when_requested():
    route = suggest_route(501, Rules(out_mode="double"), preferences=RoutePreferences(order=("nine_dart",)))
    assert route.total_visits == 3
    assert route.total_darts == 9
    assert fields(route)[0] == [(20, "T"), (20, "T"), (20, "T")]
    assert finish_route(route, Rules(start_score=501, out_mode="double")).finished


def test_170_double_out_is_t20_t20_bull():
    route = suggest_route(170, Rules(out_mode="double"))
    assert route.total_visits == 1
    assert fields(route) == [[(20, "T"), (20, "T"), (25, "D")]]


def test_141_double_out_uses_t20_t19_d12():
    route = suggest_route(141, Rules(out_mode="double"))
    assert fields(route) == [[(20, "T"), (19, "T"), (12, "D")]]


def test_141_straight_out_never_suggests_a_double():
    route = suggest_route(141, Rules(out_mode="straight"))
    assert fields(route) == [[(20, "T"), (19, "T"), (8, "T")]]
    assert all(dart.ring != "D" for visit in route.visits for dart in visit.darts)


def test_60_straight_out_prefers_singles_unless_nine_dart_is_enabled():
    simple = suggest_route(60, Rules(out_mode="straight"))
    fast = suggest_route(60, Rules(out_mode="straight"), preferences=RoutePreferences(order=("nine_dart",)))
    assert fields(simple) == [[(20, "S"), (20, "S"), (20, "S")]]
    assert fields(fast) == [[(20, "T")]]


def test_57_master_out_can_close_on_t19():
    route = suggest_route(57, Rules(out_mode="master"), preferences=RoutePreferences(order=("nine_dart",)))
    assert fields(route) == [[(19, "T")]]


@pytest.mark.parametrize("score", [169, 168, 166, 165, 163, 162, 159])
def test_common_no_checkout_scores_need_two_visits(score):
    route = suggest_route(score, Rules(out_mode="double"))
    assert route.total_visits == 2
    assert finish_route(route, Rules(start_score=score, out_mode="double")).finished


def test_two_and_three_double_out():
    two = suggest_route(2, Rules(out_mode="double"))
    three = suggest_route(3, Rules(out_mode="double"))
    assert fields(two) == [[(1, "D")]]
    assert fields(three) == [[(1, "S"), (1, "D")]]


def test_big_fish_preference_leaves_170_for_t20_t20_bull():
    route = suggest_route(321, Rules(out_mode="double"), preferences=RoutePreferences(order=("big_fish",)))
    assert route.total_visits == 2
    assert route.visits[-1].score_before == 170
    assert [(dart.seg, dart.ring) for dart in route.visits[-1].darts] == [(20, "T"), (20, "T"), (25, "D")]
    assert finish_route(route, Rules(start_score=321, out_mode="double")).finished


def test_bull_finish_preference_breaks_equal_visit_tie():
    route = suggest_route(90, Rules(out_mode="double"), preferences=RoutePreferences(order=("bull_finish",)))
    assert fields(route) == [[(20, "D"), (25, "D")]]


def test_preferred_double_can_beat_a_shorter_route_within_the_same_visit():
    prefs = RoutePreferences(order=("preferred_doubles",), preferred_doubles=("D10",))
    ordinary = suggest_route(40, Rules(out_mode="double"))
    route = suggest_route(40, Rules(out_mode="double"), preferences=prefs)
    assert fields(ordinary) == [[(20, "D")]]
    assert fields(route) == [[(20, "S"), (10, "D")]]


def test_preference_order_selects_favorite_double_or_bull_finish():
    favorite_first = RoutePreferences(order=("preferred_doubles", "bull_finish"), preferred_doubles=("D15",))
    bull_first = RoutePreferences(order=("bull_finish", "preferred_doubles"), preferred_doubles=("D15",))
    assert fields(suggest_route(90, Rules(out_mode="double"), preferences=favorite_first))[-1][-1] == (15, "D")
    assert fields(suggest_route(90, Rules(out_mode="double"), preferences=bull_first)) == [[(20, "D"), (25, "D")]]


@pytest.mark.parametrize("in_mode,allowed", [("double", {"D"}), ("master", {"D", "T"})])
def test_route_from_unopened_score_starts_on_an_opening_field(in_mode, allowed):
    rules = Rules(start_score=501, in_mode=in_mode, out_mode="double")
    route = suggest_route(501, rules, opened=False, preferences=RoutePreferences(order=("nine_dart",)))
    first = route.visits[0].darts[0]
    assert first.ring in allowed or (first.seg == 25 and first.ring == "D")
    assert finish_route(route, rules).finished


def test_double_in_straight_out_uses_double_only_to_open():
    rules = Rules(start_score=501, in_mode="double", out_mode="straight")
    route = suggest_route(501, rules, opened=False, preferences=RoutePreferences(order=("nine_dart",)))
    darts = route.darts
    assert darts[0].ring == "D"
    assert all(dart.ring != "D" or dart.seg == 25 for dart in darts[1:])
    assert finish_route(route, rules).finished


@pytest.mark.parametrize("mode", ["double", "master"])
def test_score_one_has_no_legal_strict_checkout(mode):
    assert suggest_route(1, Rules(out_mode=mode)) is None


def test_partial_visit_returns_only_remaining_darts():
    route = suggest_route(60, Rules(out_mode="straight"), visit_darts=2)
    assert route.total_visits == 1
    assert route.total_darts == 1
    assert fields(route) == [[(20, "T")]]


def test_route_computation_is_bounded():
    started = perf_counter()
    route = suggest_route(
        1001,
        Rules(start_score=1001, out_mode="double"),
        preferences=RoutePreferences(order=("nine_dart", "big_fish", "bull_finish")),
    )
    assert route is not None
    assert perf_counter() - started < 2.0
