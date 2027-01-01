"""Ranking ELO liczony od nowa z historii meczów (T16b.1) — czysta funkcja."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

START = 1500
K_PROVISIONAL = 32
K = 20
PROVISIONAL_MATCHES = 10


@dataclass(frozen=True)
class MatchRec:
    id: int
    status: str
    finished_at: datetime
    winner_player_id: int | None
    players: tuple  # krotki (player_id, sets_won, legs_won)


@dataclass
class PlayerElo:
    rating: float = float(START)
    matches: int = 0
    history: list = field(default_factory=list)

    @property
    def provisional(self) -> bool:
        return self.matches < PROVISIONAL_MATCHES


def _expected(ra: float, rb: float) -> float:
    return 1 / (1 + 10 ** ((rb - ra) / 400))


def replay(matches: list[MatchRec]) -> dict:
    result: dict = {}
    valid = [m for m in matches if m.status == "finished" and len(m.players) >= 2
             and len({p[0] for p in m.players}) >= 2]
    valid.sort(key=lambda m: (m.finished_at, m.id))
    for match in valid:
        n = len(match.players)
        keys = [(pid == match.winner_player_id, sets, legs) for pid, sets, legs in match.players]
        ratings = {p[0]: result[p[0]].rating if p[0] in result else float(START)
                   for p in match.players}
        played = {p[0]: result[p[0]].matches if p[0] in result else 0 for p in match.players}
        deltas: dict = {}
        for i, (pid, _, _) in enumerate(match.players):
            total = 0.0
            for j, (other, _, _) in enumerate(match.players):
                if i == j or other == pid:
                    continue
                score = 1.0 if keys[i] > keys[j] else (0.5 if keys[i] == keys[j] else 0.0)
                total += score - _expected(ratings[pid], ratings[other])
            k = K_PROVISIONAL if played[pid] < PROVISIONAL_MATCHES else K
            deltas[pid] = deltas.get(pid, 0.0) + k / (n - 1) * total
        for pid, delta in deltas.items():
            entry = result.setdefault(pid, PlayerElo())
            entry.rating += delta
            entry.matches += 1
            entry.history.append((match.id, delta))
    return result
