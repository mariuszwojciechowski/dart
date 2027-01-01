"""Czyste silniki treningowe i rejestr gier."""
from __future__ import annotations

from app.games.training import around_clock, bobs27, target_practice

GAMES = {
    "around_clock": around_clock,
    "target_practice": target_practice,
    "bobs27": bobs27,
}


def replay(game_id: str, raw_config: dict, seed: int, darts: list) -> object:
    try:
        game = GAMES[game_id]
    except KeyError as exc:
        raise ValueError(f"unknown training game: {game_id}") from exc
    state = game.start(game.config(raw_config), seed)
    for dart in darts:
        state = game.apply(state, dart)
    return state
