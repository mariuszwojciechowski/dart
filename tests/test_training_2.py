"""Testy akceptacyjne silników treningowych z karty T17.2."""

import pytest

from app.games.route import RoutePreferences, suggest_route
from app.games.training import GAMES, replay
from app.games.x01 import Dart, Rules


def dart(seg, ring):
    return Dart(seg, ring)


def misses(count):
    return [dart(0, "MISS") for _ in range(count)]


def target_pair(game_id, state):
    target = GAMES[game_id].next_target(state)
    return None if target is None else (target.seg, target.ring)


def test_registry_has_all_six_training_games():
    assert set(GAMES) == {
        "around_clock", "target_practice", "bobs27", "scoring", "checkout", "x01_solo",
    }


def test_scoring_sums_all_darts_and_visits():
    throws = [
        dart(20, "T"), dart(20, "T"), dart(20, "T"),
        dart(20, "S"), dart(5, "S"), dart(1, "S"),
    ]
    state = replay("scoring", {"visits": 2}, 1, throws)
    summary = GAMES["scoring"].summary(state)
    assert GAMES["scoring"].finished(state)
    assert summary == {"total": 206, "darts": 6, "avg3": 103.0, "visit_scores": [180, 26]}


def test_scoring_defaults_to_twenty_for_ten_visits():
    state = replay("scoring", {}, 1, [])
    assert target_pair("scoring", state) == (20, "T")
    state = replay("scoring", {}, 1, misses(30))
    assert GAMES["scoring"].finished(state)


def test_scoring_validates_target_and_visit_count():
    state = replay("scoring", {"target_seg": 19}, 1, [dart(19, "S")])
    assert target_pair("scoring", state) == (19, "T")
    assert GAMES["scoring"].summary(state)["total"] == 19
    for raw_config in ({"visits": 0}, {"visits": 100}, {"target_seg": 25}):
        with pytest.raises(ValueError):
            GAMES["scoring"].config(raw_config)


def test_checkout_121_succeeds_and_advances_level():
    throws = [dart(20, "T"), dart(11, "S"), dart(25, "D")]
    state = replay("checkout", {"mode": "121", "attempts": 2}, 1, throws)
    summary = GAMES["checkout"].summary(state)
    assert summary["attempts"][0] == {"number": 121, "success": True, "darts": 3}
    assert not GAMES["checkout"].finished(state)
    assert summary["successes"] == 1
    assert summary["max_level"] == 121
    assert target_pair("checkout", state) == (
        suggest_route(122, Rules(), True, 0, RoutePreferences()).darts[0].seg,
        suggest_route(122, Rules(), True, 0, RoutePreferences()).darts[0].ring,
    )


def test_checkout_121_failed_attempt_returns_to_121():
    throws = [dart(20, "T"), dart(11, "S"), dart(25, "D"), *misses(9)]
    state = replay("checkout", {"mode": "121", "attempts": 2}, 1, throws)
    summary = GAMES["checkout"].summary(state)
    assert GAMES["checkout"].finished(state)
    assert summary["attempts"][1] == {"number": 122, "success": False, "darts": 9}
    assert summary["successes"] == 1
    assert summary["max_level"] == 121


def test_checkout_bust_ends_visit_and_forfeits_remaining_dart():
    throws = [dart(20, "T"), dart(20, "T"), *misses(6)]
    state = replay("checkout", {"mode": "121", "attempts": 1}, 1, throws)
    summary = GAMES["checkout"].summary(state)
    assert GAMES["checkout"].finished(state)
    assert summary["attempts"] == [{"number": 121, "success": False, "darts": 8}]


def test_checkout_random_numbers_are_legal_and_reproducible():
    raw_config = {"range": "101-170", "attempts": 50}
    first = replay("checkout", raw_config, 3, misses(150))
    second = replay("checkout", raw_config, 3, misses(150))
    attempts = GAMES["checkout"].summary(first)["attempts"]
    assert GAMES["checkout"].finished(first)
    assert attempts == GAMES["checkout"].summary(second)["attempts"]
    forbidden = {159, 162, 163, 165, 166, 168, 169}
    assert all(101 <= item["number"] <= 170 for item in attempts)
    assert not any(item["number"] in forbidden for item in attempts)


def test_checkout_uses_route_for_first_target_with_nine_darts():
    raw_config = {"range": "2-40", "darts": 9, "attempts": 1}
    state = replay("checkout", raw_config, 1, [])
    completed = replay("checkout", raw_config, 1, misses(9))
    number = GAMES["checkout"].summary(completed)["attempts"][0]["number"]
    route = suggest_route(
        number, Rules(), True, 0, RoutePreferences(),
    )
    assert 2 <= number <= 40
    assert target_pair("checkout", state) == (route.darts[0].seg, route.darts[0].ring)


@pytest.mark.parametrize(
    "raw_config",
    [
        {"range": "1-10"},
        {"darts": 6},
        {"attempts": 0},
        {"mode": "121", "range": "2-40"},
        {"mode": "121", "darts": 3},
    ],
)
def test_checkout_rejects_invalid_config(raw_config):
    with pytest.raises(ValueError):
        GAMES["checkout"].config(raw_config)


def test_checkout_default_session_has_ten_failed_attempts():
    state = replay("checkout", {}, 3, misses(30))
    summary = GAMES["checkout"].summary(state)
    assert GAMES["checkout"].finished(state)
    assert len(summary["attempts"]) == 10
    assert summary["successes"] == 0


def test_x01_solo_finishes_nine_darter_and_calculates_average():
    throws = [
        *[dart(20, "T") for _ in range(6)],
        dart(20, "T"), dart(19, "T"), dart(12, "D"),
    ]
    state = replay("x01_solo", {}, 1, throws)
    summary = GAMES["x01_solo"].summary(state)
    assert GAMES["x01_solo"].finished(state)
    assert summary == {"darts": 9, "points": 501, "avg3": 167.0, "finished": True}


def test_x01_solo_bust_restores_score_and_target():
    throws = [dart(20, "T"), dart(20, "T")]
    state = replay("x01_solo", {"start_score": 101}, 1, throws)
    summary = GAMES["x01_solo"].summary(state)
    route = suggest_route(101, Rules(start_score=101), True, 0, RoutePreferences())
    assert not GAMES["x01_solo"].finished(state)
    assert summary["darts"] == 2
    assert summary["points"] == 0
    assert target_pair("x01_solo", state) == (route.darts[0].seg, route.darts[0].ring)


def test_x01_solo_double_in_target_is_a_double():
    state = replay("x01_solo", {"in_mode": "double"}, 1, [dart(20, "S")])
    assert GAMES["x01_solo"].summary(state)["points"] == 0
    assert target_pair("x01_solo", state)[1] == "D"


def test_x01_solo_rejects_invalid_config():
    for raw_config in (
        {"start_score": 50},
        {"in_mode": "x"},
        {"legs_to_win": 1},
    ):
        with pytest.raises(ValueError):
            GAMES["x01_solo"].config(raw_config)


def test_checkout_summary_has_current_number_and_remaining():
    cfg = {"mode": "121"}
    state = replay("checkout", cfg, 1, [])
    summary = GAMES["checkout"].summary(state)
    assert (summary["current_number"], summary["remaining"]) == (121, 121)
    state = replay("checkout", cfg, 1, [dart(20, "T"), dart(1, "S")])
    summary = GAMES["checkout"].summary(state)
    assert (summary["current_number"], summary["remaining"]) == (121, 60)


def test_checkout_summary_after_closed_attempt_shows_next_number():
    state = replay("checkout", {"mode": "121"}, 1,
                   [dart(20, "T"), dart(11, "S"), dart(25, "D")])
    summary = GAMES["checkout"].summary(state)
    assert (summary["current_number"], summary["remaining"]) == (122, 122)


def test_x01_solo_next_target_uses_route_preferences():
    state = replay("x01_solo", {"start_score": 101, "out_mode": "straight"}, 1,
                   [dart(1, "S"), dart(20, "S"), dart(20, "S")])
    nine = RoutePreferences(order=("nine_dart",))
    assert target_pair("x01_solo", state) == (20, "S")
    target = GAMES["x01_solo"].next_target(state, nine)
    assert (target.seg, target.ring) == (20, "T")


def test_checkout_next_target_uses_route_preferences():
    state = replay("checkout", {"mode": "121"}, 1,
                   [dart(1, "S"), dart(20, "S"), dart(20, "S")])
    nine = RoutePreferences(order=("nine_dart",))
    assert target_pair("checkout", state) == (20, "S")
    target = GAMES["checkout"].next_target(state, nine)
    assert (target.seg, target.ring) == (20, "D")


@pytest.mark.parametrize("game_id", sorted(GAMES))
def test_next_target_none_prefs_equals_default(game_id):
    game = GAMES[game_id]
    raw = {"preset": "t19"} if game_id == "target_practice" else {}
    state = game.start(game.config(raw), 1)
    assert game.next_target(state, None) == game.next_target(state)
