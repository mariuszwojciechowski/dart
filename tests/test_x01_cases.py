"""Wspólne przykłady silnika X01; format czyta też późniejszy licznik JS."""
import json
from pathlib import Path

import pytest

from app.games.x01 import Dart, Rules, initial_state, replay


CASES = json.loads((Path(__file__).parent / "x01_cases.json").read_text())


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["name"])
def test_x01_acceptance_case(case):
    state = replay(
        Rules(**case.get("rules", {})),
        players=case.get("players", 2),
        darts=[Dart(**dart) for dart in case["darts"]],
        start_order=case.get("start_order"),
    )
    snapshot = state.snapshot()
    assert {key: snapshot[key] for key in case["expected"]} == case["expected"]


def test_replay_can_rebuild_state_before_last_dart():
    case = next(case for case in CASES if case["name"] == "cofniecie-to-replay-krotszej-listy")
    full = replay(Rules(**case["rules"]), case["players"], [Dart(**dart) for dart in case["darts"]])
    undone = replay(Rules(**case["rules"]), case["players"], [Dart(**dart) for dart in case["darts"][:-1]])
    assert full.snapshot()["scores"] == [321]
    assert undone.snapshot()["scores"] == [381]
    assert undone.snapshot()["darts_thrown"] == 2


def test_start_order_is_validated():
    with pytest.raises(ValueError, match="start_order"):
        initial_state(Rules(), players=3, start_order=[0, 0, 2])
