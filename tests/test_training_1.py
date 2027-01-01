"""Testy akceptacyjne silników treningowych z karty T17.1."""
from dataclasses import FrozenInstanceError

import pytest

from app.games.x01 import Dart
from app.games.training import GAMES, replay


def dart(seg, ring):
    return Dart(seg, ring)


def misses(count):
    return [dart(0, "MISS") for _ in range(count)]


def target_pair(game_id, state):
    target = GAMES[game_id].next_target(state)
    return None if target is None else (target.seg, target.ring)


def targets_for(game_id, raw_config, seed, darts):
    game = GAMES[game_id]
    state = game.start(game.config(raw_config), seed)
    targets = []
    for thrown in darts:
        target = game.next_target(state)
        targets.append(None if target is None else (target.seg, target.ring))
        state = game.apply(state, thrown)
    return targets


def test_registry_and_unknown_game():
    assert {"around_clock", "target_practice", "bobs27"} <= GAMES.keys()
    with pytest.raises(ValueError):
        replay("golf", {}, 1, [])


def test_target_is_immutable_and_apply_does_not_change_old_state():
    state = replay("around_clock", {}, 1, [])
    target = GAMES["around_clock"].next_target(state)
    before = GAMES["around_clock"].summary(state)
    with pytest.raises(FrozenInstanceError):
        target.seg = 9
    updated = GAMES["around_clock"].apply(state, dart(1, "S"))
    assert GAMES["around_clock"].summary(state) == before
    assert GAMES["around_clock"].summary(updated) != before


def test_random_targets_are_reproducible_from_seed_and_darts():
    throws = misses(12)
    first = targets_for("target_practice", {"target": "D*", "darts": 12}, 5, throws)
    second = targets_for("target_practice", {"target": "D*", "darts": 12}, 5, throws)
    assert first == second


def test_around_clock_any_counts_each_hit_and_skips_bull_when_disabled():
    state = replay(
        "around_clock", {"with_bull": False}, 1,
        [dart(1, "S"), dart(2, "S"), dart(0, "MISS"), dart(3, "T"), dart(4, "D")],
    )
    assert target_pair("around_clock", state) == (5, "ANY")
    assert GAMES["around_clock"].summary(state)["darts"] == 5
    assert GAMES["around_clock"].summary(state)["hits"] == 4


def test_around_clock_jumps_use_ring_value():
    state = replay(
        "around_clock", {"jumps": True}, 1,
        [dart(1, "D"), dart(3, "T"), dart(6, "S")],
    )
    assert target_pair("around_clock", state) == (7, "ANY")


def test_around_clock_double_counts_only_double():
    state = replay("around_clock", {"mode": "double"}, 1, [dart(1, "S"), dart(1, "D")])
    summary = GAMES["around_clock"].summary(state)
    assert target_pair("around_clock", state) == (2, "D")
    assert summary["targets"][0] == {"seg": 1, "darts": 2, "hit": True}


def test_around_clock_single_counts_only_single():
    state = replay("around_clock", {"mode": "single"}, 1, [dart(1, "T"), dart(1, "S")])
    assert target_pair("around_clock", state) == (2, "S")


def test_around_clock_finishes_after_bull_by_default():
    state = replay("around_clock", {}, 1, [dart(seg, "S") for seg in range(1, 21)])
    assert target_pair("around_clock", state) == (25, "ANY")
    state = GAMES["around_clock"].apply(state, dart(25, "S"))
    assert GAMES["around_clock"].finished(state)
    assert GAMES["around_clock"].summary(state)["darts"] == 21


def test_around_clock_finishes_without_bull_when_disabled():
    state = replay(
        "around_clock", {"with_bull": False}, 1,
        [dart(seg, "S") for seg in range(1, 21)],
    )
    assert GAMES["around_clock"].finished(state)
    assert GAMES["around_clock"].summary(state)["darts"] == 20
    assert GAMES["around_clock"].summary(state)["hits"] == 20


def test_around_clock_jump_from_twenty_goes_to_bull():
    throws = [dart(seg, "T") for seg in (1, 4, 7, 10, 13, 16, 19)]
    state = replay("around_clock", {"jumps": True}, 1, throws)
    assert target_pair("around_clock", state) == (25, "ANY")
    state = GAMES["around_clock"].apply(state, dart(25, "D"))
    assert GAMES["around_clock"].finished(state)
    assert GAMES["around_clock"].summary(state)["darts"] == 8


def test_around_clock_target_limit_moves_on_after_misses():
    state = replay("around_clock", {"darts_per_target": 3}, 1, misses(3))
    summary = GAMES["around_clock"].summary(state)
    assert target_pair("around_clock", state) == (2, "ANY")
    assert summary["targets"][0] == {"seg": 1, "darts": 3, "hit": False}


def test_around_clock_double_mode_includes_bull():
    throws = [dart(seg, "D") for seg in range(1, 21)]
    state = replay("around_clock", {"mode": "double"}, 1, throws)
    assert target_pair("around_clock", state) == (25, "ANY")
    state = GAMES["around_clock"].apply(state, dart(25, "S"))
    assert GAMES["around_clock"].finished(state)
    assert GAMES["around_clock"].summary(state)["hits"] == 21


@pytest.mark.parametrize(
    "raw_config",
    [
        {"mode": "quad"},
        {"mode": "double", "jumps": True},
        {"darts_per_target": 0},
    ],
)
def test_around_clock_rejects_invalid_config(raw_config):
    with pytest.raises(ValueError):
        GAMES["around_clock"].config(raw_config)


def test_target_practice_counts_hits_wrong_ring_and_streak():
    state = replay(
        "target_practice", {"target": "T20", "darts": 5}, 1,
        [dart(20, "T"), dart(20, "S"), dart(20, "T"), dart(20, "T"), dart(0, "MISS")],
    )
    summary = GAMES["target_practice"].summary(state)
    assert GAMES["target_practice"].finished(state)
    assert summary["hits"] == 3
    assert summary["wrong_ring"] == 1
    assert summary["longest_streak"] == 2


def test_target_practice_stays_active_until_dart_limit():
    state = replay("target_practice", {"target": "T20", "darts": 3}, 1,
                   [dart(20, "T"), dart(0, "MISS")])
    assert not GAMES["target_practice"].finished(state)
    assert target_pair("target_practice", state) == (20, "T")


def test_target_practice_preset_t19_uses_sixty_darts():
    state = replay("target_practice", {"preset": "t19"}, 1, [])
    assert target_pair("target_practice", state) == (19, "T")
    state = replay("target_practice", {"preset": "t19"}, 1, misses(60))
    assert GAMES["target_practice"].finished(state)


def test_target_practice_random_double_changes_every_three_darts():
    throws = misses(12)
    targets = targets_for("target_practice", {"target": "D*", "darts": 12}, 5, throws)
    groups = [targets[index:index + 3] for index in range(0, 12, 3)]
    assert all(len(set(group)) == 1 for group in groups)
    assert all(group[0][1] == "D" and 1 <= group[0][0] <= 20 for group in groups)


def test_target_practice_bull_preset_distinguishes_single_and_double():
    state = replay("target_practice", {"preset": "bull"}, 1,
                   [dart(25, "S"), dart(25, "D")])
    summary = GAMES["target_practice"].summary(state)
    assert target_pair("target_practice", state) == (25, "D")
    assert summary["hits"] == 1
    assert summary["wrong_ring"] == 1
    assert not GAMES["target_practice"].finished(state)


def test_target_practice_random_double_preset_changes_every_three_darts():
    state = replay("target_practice", {"preset": "d_random"}, 5, misses(30))
    assert GAMES["target_practice"].finished(state)
    targets = targets_for("target_practice", {"preset": "d_random"}, 5, misses(30))
    groups = [targets[index:index + 3] for index in range(0, 30, 3)]
    assert all(len(set(group)) == 1 for group in groups)
    assert all(groups[index][0] != groups[index + 1][0] for index in range(9))


@pytest.mark.parametrize(
    "raw_config",
    [
        {"target": "T25", "darts": 3},
        {"target": "X5", "darts": 3},
        {"target": "T20", "darts": 0},
        {"target": "T20", "darts": 3, "change_every": 3},
    ],
)
def test_target_practice_rejects_invalid_config(raw_config):
    with pytest.raises(ValueError):
        GAMES["target_practice"].config(raw_config)


def test_bobs27_first_round_and_target():
    state = replay("bobs27", {}, 1, [dart(1, "D")] * 3)
    assert GAMES["bobs27"].summary(state)["score"] == 33
    assert target_pair("bobs27", state) == (2, "D")


def test_bobs27_only_matching_double_scores():
    state = replay("bobs27", {}, 1, [dart(1, "D"), dart(0, "MISS"), dart(1, "S")])
    assert GAMES["bobs27"].summary(state)["score"] == 29
    state = replay("bobs27", {}, 1, [dart(2, "D"), dart(0, "MISS"), dart(0, "MISS")])
    assert GAMES["bobs27"].summary(state)["score"] == 25


def test_bobs27_ends_when_score_falls_to_zero_or_below():
    state = replay("bobs27", {}, 1, misses(15))
    summary = GAMES["bobs27"].summary(state)
    assert GAMES["bobs27"].finished(state)
    assert summary["score"] == -3
    assert summary["rounds"] == 5
    assert summary["completed"] is False


def test_bobs27_counts_completed_rounds_after_first_hit():
    throws = [dart(1, "D"), dart(0, "MISS"), dart(0, "MISS"), *misses(15)]
    state = replay("bobs27", {}, 1, throws)
    summary = GAMES["bobs27"].summary(state)
    assert GAMES["bobs27"].finished(state)
    assert summary["score"] == -11
    assert summary["rounds"] == 6


def test_bobs27_completes_after_all_doubles_and_bull():
    throws = [dart(seg, "D") for seg in range(1, 21) for _ in range(3)]
    state = replay("bobs27", {}, 1, [*throws, *[dart(25, "D") for _ in range(3)]])
    summary = GAMES["bobs27"].summary(state)
    assert GAMES["bobs27"].finished(state)
    assert summary["score"] == 1437
    assert summary["rounds"] == 21
    assert summary["completed"] is True


def test_bobs27_bull_singles_and_doubles_each_score():
    throws = [dart(seg, "D") for seg in range(1, 21) for _ in range(3)]
    state = replay("bobs27", {}, 1,
                   [*throws, dart(25, "S"), dart(25, "S"), dart(25, "D")])
    summary = GAMES["bobs27"].summary(state)
    assert GAMES["bobs27"].finished(state)
    assert summary["score"] == 1387
    assert summary["completed"] is True


def test_bobs27_bull_round_with_no_hits_loses_fifty_points():
    throws = [dart(seg, "D") for seg in range(1, 21) for _ in range(3)]
    state = replay("bobs27", {}, 1, [*throws, *misses(3)])
    summary = GAMES["bobs27"].summary(state)
    assert GAMES["bobs27"].finished(state)
    assert summary["score"] == 1237
    assert summary["completed"] is True


def test_bobs27_rejects_nonempty_config_and_apply_after_finish():
    with pytest.raises(ValueError):
        GAMES["bobs27"].config({"start": 50})
    throws = [dart(seg, "D") for seg in range(1, 21) for _ in range(3)]
    state = replay("bobs27", {}, 1, [*throws, *[dart(25, "D") for _ in range(3)]])
    with pytest.raises(ValueError):
        GAMES["bobs27"].apply(state, dart(25, "D"))


@pytest.mark.parametrize("bull_throws, delta", [
    ([(25, "S"), (20, "S"), (1, "D")], 25),
    ([(25, "D"), (5, "D"), (25, "S")], 75),
    ([(20, "S"), (20, "D"), (20, "T")], -50),
    ([(25, "D"), (25, "D"), (25, "D")], 150),
    ([(0, "MISS"), (0, "MISS"), (25, "S")], 25),
])
def test_bobs27_bull_round_scores_only_for_bull(bull_throws, delta):
    prefix = [dart(seg, "D") for seg in range(1, 21) for _ in range(3)]
    before = GAMES["bobs27"].summary(replay("bobs27", {}, 1, prefix))["score"]
    state = replay("bobs27", {}, 1, [*prefix, *[dart(s, r) for s, r in bull_throws]])
    assert GAMES["bobs27"].finished(state)
    assert GAMES["bobs27"].summary(state)["score"] == before + delta
