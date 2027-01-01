"""Deterministic X01 route suggestions using a cached dynamic program."""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

from app.games.x01 import Dart, Rules

_PREFERENCE_NAMES = {"nine_dart", "big_fish", "bull_finish", "preferred_doubles"}
_TARGETS = tuple(
    [Dart(seg, "T") for seg in range(20, 0, -1)]
    + [Dart(seg, "D") for seg in range(20, 0, -1)]
    + [Dart(seg, "S") for seg in range(20, 0, -1)]
    + [Dart(25, "D"), Dart(25, "S")]
)
_TARGET_ORDER = {dart: index for index, dart in enumerate(_TARGETS)}
_TARGET_DIFFICULTY = {
    dart: round(1_000_000_000 * math.log(
        3800 / (130 if dart.seg == 25 and dart.ring == "D" else
                670 if dart.seg == 25 else
                {"S": 3800, "D": 420, "T": 260}[dart.ring])
    ))
    for dart in _TARGETS
}
_BIG_FISH = (Dart(20, "T"), Dart(20, "T"), Dart(25, "D"))


@dataclass(frozen=True)
class RoutePreferences:
    order: tuple[str, ...] = ()
    preferred_doubles: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        order = tuple(self.order)
        doubles = tuple(self.preferred_doubles)
        if len(set(order)) != len(order) or any(name not in _PREFERENCE_NAMES for name in order):
            raise ValueError("order must contain unique route preference names")
        if len(set(doubles)) != len(doubles) or any(
            not (name.startswith("D") and name[1:].isdigit() and 1 <= int(name[1:]) <= 20)
            for name in doubles
        ):
            raise ValueError("preferred_doubles must be unique D1..D20 targets")
        object.__setattr__(self, "order", order)
        object.__setattr__(self, "preferred_doubles", doubles)


@dataclass(frozen=True)
class RouteVisit:
    score_before: int
    darts: tuple[Dart, ...]
    score_after: int


@dataclass(frozen=True)
class Route:
    visits: tuple[RouteVisit, ...]

    @property
    def total_visits(self) -> int:
        return len(self.visits)

    @property
    def total_darts(self) -> int:
        return sum(len(visit.darts) for visit in self.visits)

    @property
    def darts(self) -> tuple[Dart, ...]:
        return tuple(dart for visit in self.visits for dart in visit.darts)


@dataclass(frozen=True)
class _Plan:
    visits: tuple[RouteVisit, ...]
    difficulty: int
    visit_count: int
    dart_count: int
    final_dart: Dart
    big_fish: bool
    final_repeat_count: int
    stable_key: tuple[int, ...]


def _opens(dart: Dart, mode: str) -> bool:
    if mode == "straight":
        return True
    if mode == "double":
        return dart.ring == "D"
    return dart.ring in ("D", "T")


def _closes(dart: Dart, mode: str) -> bool:
    if mode == "straight":
        return True
    if mode == "double":
        return dart.ring == "D"
    return dart.ring in ("D", "T")


def _plan_key(visit_count: int, dart_count: int, final_dart: Dart, big_fish: bool,
              difficulty: int, final_repeat_count: int,
              preferences: RoutePreferences) -> tuple:
    key: list[object] = [visit_count]
    if "nine_dart" in preferences.order:
        key.append(dart_count)
    for name in preferences.order:
        if name == "big_fish":
            key.append(0 if big_fish else 1)
        elif name == "bull_finish":
            # Among bull finishes, choose the shorter sequence before board difficulty.
            key.append((0, dart_count) if final_dart == Dart(25, "D") else (1, 0))
        elif name == "preferred_doubles" and preferences.preferred_doubles:
            notation = f"D{final_dart.seg}" if final_dart.ring == "D" and final_dart.seg != 25 else None
            try:
                key.append(preferences.preferred_doubles.index(notation))
            except ValueError:
                key.append(len(preferences.preferred_doubles))
    key.extend((difficulty, dart_count, final_repeat_count))
    return tuple(key)


class _Solver:
    def __init__(self, in_mode: str, out_mode: str, preferences: RoutePreferences):
        self.in_mode = in_mode
        self.out_mode = out_mode
        self.preferences = preferences
        self.table: dict[tuple[int, bool, int], _Plan | None] = {}
        self.highest = 0

    def _fill_score(self, score: int) -> None:
        for opened in (False, True):
            for used in range(3):
                selected: tuple[Dart, bool, int, _Plan | None] | None = None
                best_key: tuple | None = None
                best_stable: tuple[int, ...] | None = None
                for dart in _TARGETS:
                    if not opened and not _opens(dart, self.in_mode):
                        continue
                    if opened and self.out_mode == "straight" and dart.ring == "D" and dart.seg != 25:
                        continue
                    new_opened = opened or _opens(dart, self.in_mode)
                    remaining = score - (dart.points if new_opened else 0)
                    checkout = remaining == 0 and _closes(dart, self.out_mode)
                    if (remaining < 0 or
                            (self.out_mode != "straight" and new_opened and remaining == 1) or
                            (remaining == 0 and not checkout)):
                        continue
                    if checkout:
                        suffix = None
                        visit_count, dart_count = 1, 1
                        final_dart, big_fish = dart, False
                        difficulty, repeat_count = _TARGET_DIFFICULTY[dart], 0
                    else:
                        next_used = 0 if used == 2 else used + 1
                        suffix = self.table[(remaining, new_opened, next_used)]
                        if suffix is None:
                            continue
                        visit_count = suffix.visit_count + (1 if used == 2 else 0)
                        dart_count = suffix.dart_count + 1
                        final_dart = suffix.final_dart
                        big_fish = suffix.big_fish or (
                            used == 2
                            and suffix.visit_count == 1
                            and suffix.visits[0].score_before == 170
                            and suffix.visits[0].darts == _BIG_FISH
                        )
                        difficulty = _TARGET_DIFFICULTY[dart] + suffix.difficulty
                        if used < 2 and suffix.visit_count == 1:
                            final_darts = (dart,) + suffix.visits[0].darts
                            repeat_count = len(final_darts) - len(set(final_darts))
                        else:
                            repeat_count = suffix.final_repeat_count
                    candidate_key = _plan_key(
                        visit_count, dart_count, final_dart, big_fish,
                        difficulty, repeat_count, self.preferences,
                    )
                    candidate_suffix = suffix
                    if best_key is None or candidate_key < best_key:
                        selected = (dart, checkout, remaining, candidate_suffix)
                        best_key, best_stable = candidate_key, None
                    elif candidate_key == best_key:
                        candidate_stable = (_TARGET_ORDER[dart],) + (
                            candidate_suffix.stable_key if candidate_suffix is not None else ()
                        )
                        if best_stable is None:
                            best_dart, _, _, best_suffix = selected
                            best_stable = (_TARGET_ORDER[best_dart],) + (
                                best_suffix.stable_key if best_suffix is not None else ()
                            )
                        if candidate_stable < best_stable:
                            selected, best_stable = (dart, checkout, remaining, candidate_suffix), candidate_stable
                if selected is None:
                    plan = None
                else:
                    dart, checkout, remaining, suffix = selected
                    if checkout:
                        visits = (RouteVisit(score, (dart,), 0),)
                        visit_count, dart_count = 1, 1
                        final_dart, big_fish = dart, False
                        difficulty, repeat_count = _TARGET_DIFFICULTY[dart], 0
                    else:
                        if used < 2:
                            first = suffix.visits[0]
                            visits = (RouteVisit(score, (dart,) + first.darts, first.score_after),) + suffix.visits[1:]
                            visit_count = suffix.visit_count
                            big_fish = suffix.big_fish
                            if suffix.visit_count == 1:
                                final_darts = (dart,) + first.darts
                                repeat_count = len(final_darts) - len(set(final_darts))
                            else:
                                repeat_count = suffix.final_repeat_count
                        else:
                            visits = (RouteVisit(score, (dart,), remaining),) + suffix.visits
                            visit_count = suffix.visit_count + 1
                            big_fish = suffix.big_fish or (
                                suffix.visit_count == 1
                                and suffix.visits[0].score_before == 170
                                and suffix.visits[0].darts == _BIG_FISH
                            )
                            repeat_count = suffix.final_repeat_count
                        dart_count = suffix.dart_count + 1
                        final_dart = suffix.final_dart
                        difficulty = _TARGET_DIFFICULTY[dart] + suffix.difficulty
                    stable_key = (_TARGET_ORDER[dart],) + (suffix.stable_key if suffix is not None else ())
                    plan = _Plan(
                        visits, difficulty, visit_count, dart_count, final_dart,
                        big_fish, repeat_count, stable_key,
                    )
                self.table[(score, opened, used)] = plan

    def ensure(self, score: int) -> None:
        for value in range(self.highest + 1, score + 1):
            self._fill_score(value)
        self.highest = max(self.highest, score)

    def one_visit(self, score: int, opened: bool, used: int) -> _Plan | None:
        """Exhaust the at-most-three-dart finish for exact local tie breaks."""
        best: _Plan | None = None
        best_key: tuple | None = None
        best_stable: tuple[int, ...] | None = None

        def walk(remaining: int, is_opened: bool, darts: tuple[Dart, ...], difficulty: int) -> None:
            nonlocal best, best_key, best_stable
            if used + len(darts) >= 3:
                return
            for dart in _TARGETS:
                if not is_opened and not _opens(dart, self.in_mode):
                    continue
                if is_opened and self.out_mode == "straight" and dart.ring == "D" and dart.seg != 25:
                    continue
                new_opened = is_opened or _opens(dart, self.in_mode)
                left = remaining - (dart.points if new_opened else 0)
                checkout = left == 0 and _closes(dart, self.out_mode)
                if (left < 0 or
                        (self.out_mode != "straight" and new_opened and left == 1) or
                        (left == 0 and not checkout)):
                    continue
                sequence = darts + (dart,)
                if checkout:
                    repeat_count = len(sequence) - len(set(sequence))
                    plan = _Plan(
                        (RouteVisit(score, sequence, 0),),
                        difficulty + _TARGET_DIFFICULTY[dart],
                        1,
                        len(sequence),
                        dart,
                        False,
                        repeat_count,
                        tuple(_TARGET_ORDER[target] for target in sequence),
                    )
                    key = _plan_key(
                        1, len(sequence), dart, False, plan.difficulty,
                        repeat_count, self.preferences,
                    )
                    if best_key is None or key < best_key or (key == best_key and plan.stable_key < best_stable):
                        best, best_key, best_stable = plan, key, plan.stable_key
                elif used + len(sequence) < 3:
                    walk(left, new_opened, sequence, difficulty + _TARGET_DIFFICULTY[dart])

        walk(score, opened, (), 0)
        return best


@lru_cache(maxsize=32)
def _solver(in_mode: str, out_mode: str, preferences: RoutePreferences) -> _Solver:
    return _Solver(in_mode, out_mode, preferences)


def suggest_route(
    score: int,
    rules: Rules = Rules(),
    opened: bool | None = None,
    visit_darts: int = 0,
    preferences: RoutePreferences | None = None,
) -> Route | None:
    """Return the best legal route from the current score, or ``None``."""
    if not isinstance(score, int) or not 1 <= score <= 1001:
        raise ValueError("score must be between 1 and 1001")
    if visit_darts not in (0, 1, 2):
        raise ValueError("visit_darts must be 0, 1 or 2")
    if opened is None:
        opened = rules.in_mode == "straight"
    if rules.in_mode == "straight" and not opened:
        raise ValueError("straight-in state is always open")
    preferences = preferences or RoutePreferences()
    solver = _solver(rules.in_mode, rules.out_mode, preferences)
    solver.ensure(score)
    plan = solver.table[(score, bool(opened), visit_darts)]
    if plan is not None and plan.visit_count == 1:
        plan = solver.one_visit(score, bool(opened), visit_darts)
    return Route(plan.visits) if plan is not None else None
