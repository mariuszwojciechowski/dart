"""Pure X01 scoring and match state transitions."""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal

Mode = Literal["straight", "double", "master"]
LegEnd = Literal["first_checkout", "placements"]


@dataclass(frozen=True)
class Rules:
    start_score: int = 501
    in_mode: Mode = "straight"
    out_mode: Mode = "double"
    legs_to_win: int = 1
    sets_to_win: int | None = None
    leg_end: LegEnd = "first_checkout"

    def __post_init__(self) -> None:
        if not 1 <= self.start_score <= 1001:
            raise ValueError("start_score must be between 1 and 1001")
        if self.in_mode not in ("straight", "double", "master"):
            raise ValueError("invalid in_mode")
        if self.out_mode not in ("straight", "double", "master"):
            raise ValueError("invalid out_mode")
        if self.legs_to_win < 1:
            raise ValueError("legs_to_win must be positive")
        if self.sets_to_win is not None and self.sets_to_win < 1:
            raise ValueError("sets_to_win must be positive")
        if self.leg_end not in ("first_checkout", "placements"):
            raise ValueError("invalid leg_end")


@dataclass(frozen=True)
class Dart:
    seg: int
    ring: str

    def __post_init__(self) -> None:
        if self.ring == "MISS":
            if self.seg != 0:
                raise ValueError("MISS requires seg=0")
            return
        if self.ring not in ("S", "D", "T"):
            raise ValueError("ring must be S, D, T or MISS")
        if self.ring == "T" and not 1 <= self.seg <= 20:
            raise ValueError("triple must target 1..20")
        if self.ring in ("S", "D") and not (1 <= self.seg <= 20 or self.seg == 25):
            raise ValueError("single/double must target 1..20 or 25")

    @property
    def points(self) -> int:
        if self.ring == "MISS":
            return 0
        return self.seg * {"S": 1, "D": 2, "T": 3}[self.ring]

    @property
    def is_double(self) -> bool:
        return self.ring == "D"

    @property
    def opens_double(self) -> bool:
        return self.is_double

    @property
    def opens_master(self) -> bool:
        return self.ring in ("D", "T")


@dataclass(frozen=True)
class MatchState:
    rules: Rules
    players: int
    start_order: tuple[int, ...]
    starter_index: int
    scores: tuple[int, ...]
    opened: tuple[bool, ...]
    active_seat: int
    visit_darts: int
    visit_start_score: int
    visit_start_opened: bool
    leg_active: tuple[bool, ...]
    leg_places: tuple[tuple[int, int], ...]
    legs_won: tuple[int, ...]
    sets_won: tuple[int, ...]
    set_no: int = 1
    leg_no: int = 1
    finished: bool = False
    winner_seat: int | None = None
    last_bust: bool = False
    last_checkout: bool = False
    last_leg_winner: int | None = None
    last_placements: tuple[tuple[int, int], ...] = ()
    darts_thrown: int = 0

    @property
    def starter_seat(self) -> int:
        return self.start_order[self.starter_index]

    def snapshot(self) -> dict:
        """Return JSON-ready public state for API adapters and shared cases."""
        return {
            "scores": list(self.scores),
            "opened": list(self.opened),
            "active_seat": self.active_seat,
            "starter_seat": self.starter_seat,
            "visit_darts": self.visit_darts,
            "legs_won": list(self.legs_won),
            "sets_won": list(self.sets_won),
            "set_no": self.set_no,
            "leg_no": self.leg_no,
            "finished": self.finished,
            "winner_seat": self.winner_seat,
            "last_bust": self.last_bust,
            "last_checkout": self.last_checkout,
            "last_leg_winner": self.last_leg_winner,
            "last_placements": [list(place) for place in self.last_placements],
            "darts_thrown": self.darts_thrown,
        }


@dataclass(frozen=True)
class DartInfo:
    seat: int
    set_no: int
    leg_no: int
    visit_no: int
    dart_no: int
    remaining_before: int
    points: int
    is_bust: bool


def initial_state(
    rules: Rules = Rules(), players: int = 2, start_order: list[int] | tuple[int, ...] | None = None
) -> MatchState:
    if not 1 <= players <= 4:
        raise ValueError("players must be between 1 and 4")
    order = tuple(range(players)) if start_order is None else tuple(start_order)
    if len(order) != players or set(order) != set(range(players)):
        raise ValueError("start_order must contain each seat exactly once")
    opened = rules.in_mode == "straight"
    return MatchState(
        rules=rules,
        players=players,
        start_order=order,
        starter_index=0,
        scores=(rules.start_score,) * players,
        opened=(opened,) * players,
        active_seat=order[0],
        visit_darts=0,
        visit_start_score=rules.start_score,
        visit_start_opened=opened,
        leg_active=(True,) * players,
        leg_places=(),
        legs_won=(0,) * players,
        sets_won=(0,) * players,
    )


def _is_opening_dart(dart: Dart, mode: Mode) -> bool:
    if mode == "straight":
        return True
    if mode == "double":
        return dart.opens_double
    return dart.opens_master


def _is_checkout_dart(dart: Dart, mode: Mode) -> bool:
    if mode == "straight":
        return True
    if mode == "double":
        return dart.is_double
    return dart.ring in ("D", "T")


def _next_active(state: MatchState, after_seat: int) -> int:
    index = state.start_order.index(after_seat)
    for offset in range(1, state.players + 1):
        seat = state.start_order[(index + offset) % state.players]
        if state.leg_active[seat]:
            return seat
    return after_seat


def _new_leg(state: MatchState, legs_won: tuple[int, ...], sets_won: tuple[int, ...],
             set_no: int, leg_no: int, last_winner: int,
             placements: tuple[tuple[int, int], ...], finished: bool,
             winner: int | None) -> MatchState:
    if finished:
        return replace(
            state, legs_won=legs_won, sets_won=sets_won, set_no=set_no, leg_no=leg_no,
            finished=True, winner_seat=winner, last_leg_winner=last_winner,
            last_placements=placements, leg_places=placements, visit_darts=0,
        )
    starter_index = (set_no - 1 + leg_no - 1) % state.players
    starter = state.start_order[starter_index]
    opened = state.rules.in_mode == "straight"
    return replace(
        state,
        starter_index=starter_index,
        scores=(state.rules.start_score,) * state.players,
        opened=(opened,) * state.players,
        active_seat=starter,
        visit_darts=0,
        visit_start_score=state.rules.start_score,
        visit_start_opened=opened,
        leg_active=(True,) * state.players,
        leg_places=(),
        legs_won=legs_won,
        sets_won=sets_won,
        set_no=set_no,
        leg_no=leg_no,
        finished=False,
        winner_seat=None,
        last_leg_winner=last_winner,
        last_placements=placements,
    )


def _finish_leg(state: MatchState, winner: int,
                placements: tuple[tuple[int, int], ...]) -> MatchState:
    legs = list(state.legs_won)
    legs[winner] += 1
    sets = list(state.sets_won)
    set_no, leg_no = state.set_no, state.leg_no + 1
    set_won = legs[winner] >= state.rules.legs_to_win
    if set_won and state.rules.sets_to_win is not None:
        sets[winner] += 1
        legs = [0] * state.players
        match_won = sets[winner] >= state.rules.sets_to_win
        if not match_won:
            set_no += 1
            leg_no = 1
    else:
        match_won = set_won
    return _new_leg(
        state,
        tuple(legs),
        tuple(sets),
        set_no,
        leg_no,
        winner,
        placements,
        match_won,
        winner if match_won else None,
    )


def _end_visit(state: MatchState, scores: tuple[int, ...], opened: tuple[bool, ...],
               seat: int, *, bust: bool = False) -> MatchState:
    next_seat = _next_active(state, seat)
    return replace(
        state,
        scores=scores,
        opened=opened,
        active_seat=next_seat,
        visit_darts=0,
        visit_start_score=scores[next_seat],
        visit_start_opened=opened[next_seat],
        last_bust=bust,
        last_checkout=False,
    )


def throw_dart(state: MatchState, dart: Dart) -> MatchState:
    """Apply one actual dart; busts restore the visit and end the turn."""
    if state.finished:
        raise ValueError("match is finished")
    seat = state.active_seat
    start_score = state.scores[seat] if state.visit_darts == 0 else state.visit_start_score
    start_opened = state.opened[seat] if state.visit_darts == 0 else state.visit_start_opened
    is_opened = state.opened[seat]
    opens_now = not is_opened and _is_opening_dart(dart, state.rules.in_mode)
    points = dart.points if is_opened or opens_now else 0
    opened = list(state.opened)
    scores = list(state.scores)
    if opens_now:
        opened[seat] = True
    remaining = scores[seat] - points
    strict_out = state.rules.out_mode != "straight"
    checkout = remaining == 0 and _is_checkout_dart(dart, state.rules.out_mode)
    bust = (
        remaining < 0
        or (strict_out and (is_opened or opens_now) and remaining == 1)
        or (remaining == 0 and not checkout)
    )
    thrown = state.darts_thrown + 1
    used = state.visit_darts + 1

    if bust:
        scores[seat] = start_score
        opened[seat] = start_opened
        ended = _end_visit(state, tuple(scores), tuple(opened), seat, bust=True)
        return replace(ended, darts_thrown=thrown)

    scores[seat] = remaining
    if checkout:
        active = list(state.leg_active)
        places = state.leg_places
        if state.rules.leg_end == "placements":
            places += ((seat, len(places) + 1),)
            active[seat] = False
            updated = replace(
                state, scores=tuple(scores), opened=tuple(opened), leg_active=tuple(active),
                leg_places=places, last_bust=False, last_checkout=True,
                darts_thrown=thrown,
            )
            last_active = [candidate for candidate, alive in enumerate(active) if alive]
            if not last_active:
                return _finish_leg(updated, places[0][0], places)
            if len(last_active) == 1:
                places += ((last_active[0], len(places) + 1),)
                return _finish_leg(replace(updated, leg_places=places), places[0][0], places)
            next_seat = _next_active(updated, seat)
            return replace(
                updated,
                active_seat=next_seat,
                visit_darts=0,
                visit_start_score=updated.scores[next_seat],
                visit_start_opened=updated.opened[next_seat],
            )
        winner_state = replace(
            state, scores=tuple(scores), opened=tuple(opened), last_bust=False,
            last_checkout=True, darts_thrown=thrown,
        )
        return _finish_leg(winner_state, seat, ())

    updated = replace(
        state,
        scores=tuple(scores),
        opened=tuple(opened),
        visit_darts=used,
        visit_start_score=start_score,
        visit_start_opened=start_opened,
        last_bust=False,
        last_checkout=False,
        darts_thrown=thrown,
    )
    if used == 3:
        return _end_visit(updated, updated.scores, updated.opened, seat)
    return updated


def replay(rules: Rules = Rules(), players: int = 2, darts: list[Dart] | tuple[Dart, ...] = (),
           start_order: list[int] | tuple[int, ...] | None = None) -> MatchState:
    """Rebuild match state from ordered dart events."""
    state = initial_state(rules, players, start_order)
    for dart in darts:
        state = throw_dart(state, dart)
    return state


def annotate(rules: Rules, players: int, darts: list[Dart] | tuple[Dart, ...],
             start_order: list[int] | tuple[int, ...] | None = None) -> list[DartInfo]:
    """Replay darts and attach per-dart state, retroactively zeroing bust visits."""
    state = initial_state(rules, players, start_order)
    visit_counts: dict[tuple[int, int, int], int] = {}
    result: list[DartInfo] = []
    pending: list[int] = []
    for dart in darts:
        if state.finished:
            raise ValueError("match is finished")
        seat = state.active_seat
        key = (state.set_no, state.leg_no, seat)
        if state.visit_darts == 0:
            visit_counts[key] = visit_counts.get(key, 0) + 1
        opened_now = not state.opened[seat] and _is_opening_dart(dart, rules.in_mode)
        points = dart.points if state.opened[seat] or opened_now else 0
        info = DartInfo(seat=seat, set_no=state.set_no, leg_no=state.leg_no,
                        visit_no=visit_counts[key], dart_no=state.visit_darts + 1,
                        remaining_before=state.scores[seat], points=points, is_bust=False)
        result.append(info)
        pending.append(len(result) - 1)
        before_active = state.active_seat
        after = throw_dart(state, dart)
        if after.last_bust:
            for index in pending:
                result[index] = replace(result[index], points=0, is_bust=True)
            pending.clear()
        elif (after.visit_darts == 0 or after.last_checkout
              or after.active_seat != before_active or after.finished):
            pending.clear()
        state = after
    return result
