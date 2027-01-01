"""Event sourced X01 matches. Game rules stay in app.games.x01."""
import json
from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.games import x01
from app.games.route import RoutePreferences, suggest_route
from . import board_input, elo_db, players as players_service
from ..models import (Dart, DartSet, Leg, LegPlace, LegPlayerSet, Match,
                      MatchPlayer, Player, SetSlot, utcnow)


class MatchProblem(Exception):
    def __init__(self, code: str, message: str, expected: int | None = None):
        self.code, self.message, self.expected = code, message, expected


def _fail(code: str, message: str, expected: int | None = None):
    raise MatchProblem(code, message, expected)


def _rules(data: dict | None, players: int) -> tuple[dict, x01.Rules]:
    if data is None:
        data = {}
    allowed = {"start_score", "in_mode", "out_mode", "legs_best_of", "sets_to_win", "leg_end"}
    if not isinstance(data, dict) or set(data) - allowed:
        _fail("bad_rules", "Nieprawidłowe reguły meczu.")
    rules = {"start_score": data.get("start_score", 501),
             "in_mode": data.get("in_mode", "straight"),
             "out_mode": data.get("out_mode", "double"),
             "legs_best_of": data.get("legs_best_of", 1),
             "sets_to_win": data.get("sets_to_win"),
             "leg_end": data.get("leg_end", "first_checkout")}
    if not all(isinstance(rules[key], str) for key in ("in_mode", "out_mode", "leg_end")):
        _fail("bad_rules", "Nieprawidłowe reguły meczu.")
    if (isinstance(rules["start_score"], bool) or not isinstance(rules["start_score"], int)
            or not 101 <= rules["start_score"] <= 1001
            or rules["in_mode"] not in {"straight", "double", "master"}
            or rules["out_mode"] not in {"straight", "double", "master"}
            or isinstance(rules["legs_best_of"], bool)
            or not isinstance(rules["legs_best_of"], int)
            or not 1 <= rules["legs_best_of"] <= 11 or rules["legs_best_of"] % 2 == 0
            or rules["leg_end"] not in {"first_checkout", "placements"}
            or (rules["sets_to_win"] is not None and
                (isinstance(rules["sets_to_win"], bool) or not isinstance(rules["sets_to_win"], int)
                 or not 1 <= rules["sets_to_win"] <= 9))
            or (rules["leg_end"] == "placements" and players < 3)):
        _fail("bad_rules", "Nieprawidłowe reguły meczu.")
    engine_rules = x01.Rules(
        start_score=rules["start_score"], in_mode=rules["in_mode"], out_mode=rules["out_mode"],
        legs_to_win=(rules["legs_best_of"] + 1) // 2,
        sets_to_win=rules["sets_to_win"], leg_end=rules["leg_end"])
    return rules, engine_rules


def rules_for(match: Match) -> x01.Rules:
    data = json.loads(match.rules)
    return x01.Rules(start_score=data["start_score"], in_mode=data["in_mode"],
                     out_mode=data["out_mode"], legs_to_win=(data["legs_best_of"] + 1) // 2,
                     sets_to_win=data["sets_to_win"], leg_end=data["leg_end"])


def _players(db: Session, match_id: int) -> list[MatchPlayer]:
    return list(db.scalars(select(MatchPlayer).where(MatchPlayer.match_id == match_id)
                           .order_by(MatchPlayer.seat)))


def _legs(db: Session, match_id: int) -> list[Leg]:
    return list(db.scalars(select(Leg).where(Leg.match_id == match_id)
                           .order_by(Leg.set_no, Leg.leg_no, Leg.id)))


def _dart_rows(db: Session, match_id: int) -> list[Dart]:
    return list(db.scalars(select(Dart).join(Leg, Dart.leg_id == Leg.id)
                           .where(Leg.match_id == match_id).order_by(Dart.id)))


def _dart_fields(db: Session, match_id: int) -> list[tuple[int, str]]:
    """Pola wszystkich lotek meczu po kolei — bez ładowania całych wierszy."""
    return [(seg, ring) for seg, ring in db.execute(
        select(Dart.seg, Dart.ring).join(Leg, Dart.leg_id == Leg.id)
        .where(Leg.match_id == match_id).order_by(Dart.id))]


def load_state(db: Session, match: Match) -> x01.MatchState:
    players = _players(db, match.id)
    return x01.replay(rules_for(match), len(players),
                      [x01.Dart(seg, ring) for seg, ring in _dart_fields(db, match.id)])


def create_match(db: Session, client_id: str, players: list[dict], rules_data: dict | None,
                 user_id: int) -> tuple[Match, bool]:
    existing = db.scalar(select(Match).where(Match.client_id == client_id))
    if existing is not None:
        return existing, True
    if not isinstance(players, list) or not 2 <= len(players) <= 4:
        _fail("bad_players", "Mecz to 2–4 graczy. Grę w pojedynkę znajdziesz w Treningu (X01 solo).")
    player_ids = [item.get("player_id") for item in players]
    if (len(set(player_ids)) != len(player_ids)
            or any(not isinstance(value, int) or isinstance(value, bool) for value in player_ids)):
        _fail("bad_players", "Wybierz 2–4 różnych aktywnych graczy.")
    selected_players: list[Player] = []
    selected_sets: list[DartSet] = []
    for item in players:
        player = db.get(Player, item["player_id"])
        if player is None or player.deleted_at is not None or player.merged_into_player_id is not None:
            _fail("bad_players", "Wybrany gracz nie jest dostępny.")
        set_id = item.get("set_id")
        dart_set = db.get(DartSet, set_id) if isinstance(set_id, int) else None
        if (dart_set is None or dart_set.player_id != player.id or dart_set.archived_at is not None):
            _fail("bad_set", "Każdy gracz musi mieć własny, aktywny zestaw.")
        selected_players.append(player)
        selected_sets.append(dart_set)
    stored_rules, engine_rules = _rules(rules_data, len(players))
    now = utcnow()
    match = Match(client_id=client_id, rules=json.dumps(stored_rules), status="in_progress",
                  created_by_user_id=user_id, last_client_seq=0, started_at=now)
    db.add(match); db.flush()
    for seat, (player, dart_set) in enumerate(zip(selected_players, selected_sets)):
        db.add(MatchPlayer(match_id=match.id, seat=seat, player_id=player.id))
    first_leg = Leg(match_id=match.id, set_no=1, leg_no=1,
                    starter_player_id=selected_players[0].id, started_at=now)
    db.add(first_leg); db.flush()
    for seat, (player, dart_set) in enumerate(zip(selected_players, selected_sets)):
        db.add(LegPlayerSet(leg_id=first_leg.id, seat=seat,
                            player_id=player.id, set_id=dart_set.id))
    db.flush()
    return match, False


def _annotate_rows(db: Session, match: Match, rows: list[Dart]) -> list[x01.DartInfo]:
    infos = x01.annotate(rules_for(match), len(_players(db, match.id)),
                         [x01.Dart(row.seg, row.ring) for row in rows])
    for row, info in zip(rows, infos):
        row.seat = info.seat
        row.visit_no = info.visit_no
        row.dart_no = info.dart_no
        row.remaining_before = info.remaining_before
        row.points = info.points
        row.is_bust = info.is_bust
    return infos


def _make_next_leg(db: Session, match: Match, previous: Leg, state: x01.MatchState,
                   match_players: list[MatchPlayer]) -> Leg:
    starter_player_id = match_players[state.starter_seat].player_id
    leg = Leg(match_id=match.id, set_no=state.set_no, leg_no=state.leg_no,
              starter_player_id=starter_player_id)
    db.add(leg); db.flush()
    previous_sets = db.scalars(select(LegPlayerSet).where(LegPlayerSet.leg_id == previous.id)
                               .order_by(LegPlayerSet.seat)).all()
    for row in previous_sets:
        db.add(LegPlayerSet(leg_id=leg.id, seat=row.seat,
                            player_id=row.player_id, set_id=row.set_id))
    return leg


def _claim_seq(db: Session, match: Match, client_seq: int) -> bool:
    """Zajmuje numer polecenia warunkowym UPDATE-em (T14.3); wołać jako pierwszy zapis.

    False = ktoś inny zajął ten numer w międzyczasie: mecz odświeżony z bazy,
    polecenie ma dostać odpowiedź jak na powtórkę i niczego nie zapisywać."""
    result = db.execute(update(Match).where(
        Match.id == match.id, Match.last_client_seq == client_seq - 1)
        .values(last_client_seq=client_seq))
    if result.rowcount == 0:
        db.refresh(match)
        return False
    return True


def _dart_retry(db: Session, match: Match, client_seq: int, seg: int,
                ring: str) -> tuple[bool, bool, None]:
    """Powtórka lotki: ten sam numer z innym polem to konflikt, inaczej duplikat."""
    existing = db.scalar(select(Dart).join(Leg, Dart.leg_id == Leg.id)
                         .where(Leg.match_id == match.id, Dart.client_seq == client_seq))
    if existing and (existing.seg != seg or existing.ring != ring):
        _fail("seq_conflict", "Ten numer polecenia ma już inne pole lotki.")
    return False, True, None


def add_dart(db: Session, match: Match, *, seg: int, ring: str, client_seq: int,
             input_mode: str, user_id: int, offline: bool = False,
             x_mm: float | None = None, y_mm: float | None = None) -> tuple[bool, bool, x01.MatchState | None]:
    """Zapisuje lotkę. Zwraca (zmieniono, powtórka, stan po lotce); stan None przy powtórce.

    Mecz jest odtwarzany raz (stan przed lotką); stan po lotce to `throw_dart`, a opis
    nowej lotki (wizyta, punkty, bust) pochodzi ze stanów przed i po (T14.4)."""
    if not isinstance(client_seq, int) or isinstance(client_seq, bool) or client_seq < 1:
        _fail("bad_dart", "Nieprawidłowy numer polecenia.")
    # Powtórka przed sprawdzeniem statusu: lotka kończąca mecz, której odpowiedź
    # zgubiła sieć, ma dostać „duplicate", a nie „match_closed".
    if client_seq <= match.last_client_seq:
        return _dart_retry(db, match, client_seq, seg, ring)
    if match.status != "in_progress":
        _fail("match_closed", "Mecz jest zakończony lub przerwany.")
    if client_seq > match.last_client_seq + 1:
        _fail("seq_gap", "Brakuje wcześniejszego polecenia.", match.last_client_seq + 1)
    try:
        dart = x01.Dart(seg, ring)
    except (TypeError, ValueError):
        _fail("bad_dart", "Nieprawidłowe pole lotki.")
    problem = board_input.check_dart_input(input_mode, seg, ring, x_mm, y_mm)
    if problem:
        _fail("bad_dart", problem)
    state = load_state(db, match)
    match_players = _players(db, match.id)
    active_seat = state.active_seat
    player = match_players[active_seat]
    leg = next(row for row in _legs(db, match.id)
               if row.set_no == state.set_no and row.leg_no == state.leg_no)
    leg_set = db.get(LegPlayerSet, (leg.id, active_seat))
    target_seg = target_ring = None
    target_inferred = False
    route = suggest_route(state.scores[active_seat], rules_for(match),
                          state.opened[active_seat], state.visit_darts,
                          players_service.route_preferences(db.get(Player, player.player_id)))
    if route and route.darts and not offline:      # lotka bez podpowiedzi trasy: bez celu (T15b.2)
        target_seg, target_ring = route.darts[0].seg, route.darts[0].ring
        target_inferred = True
    if not _claim_seq(db, match, client_seq):
        return _dart_retry(db, match, client_seq, seg, ring)
    after_state = x01.throw_dart(state, dart)
    remaining = state.scores[active_seat]
    if after_state.last_bust:
        points = 0
    elif after_state.last_checkout:
        points = remaining              # po zamknięciu lega wyniki są już zresetowane
    else:
        points = remaining - after_state.scores[active_seat]
    last_visit = db.scalar(select(Dart.visit_no).where(
        Dart.leg_id == leg.id, Dart.seat == active_seat).order_by(Dart.id.desc()).limit(1))
    visit_no = (last_visit or 0) + (0 if state.visit_darts else 1)
    if after_state.last_bust:           # bust zeruje wcześniejsze lotki tej samej wizyty
        for earlier in db.scalars(select(Dart).where(
                Dart.leg_id == leg.id, Dart.seat == active_seat, Dart.visit_no == visit_no)):
            earlier.points, earlier.is_bust = 0, True
    row = Dart(leg_id=leg.id, player_id=player.player_id, seat=active_seat,
               set_id=leg_set.set_id, visit_no=visit_no, dart_no=state.visit_darts + 1,
               seg=dart.seg, ring=dart.ring, points=points, x_mm=x_mm, y_mm=y_mm,
               target_seg=target_seg, target_ring=target_ring, target_inferred=target_inferred,
               is_bust=after_state.last_bust, remaining_before=remaining,
               input_mode=input_mode, client_seq=client_seq, entered_by_user_id=user_id)
    db.add(row)
    db.flush()
    transition = ((after_state.set_no, after_state.leg_no) != (state.set_no, state.leg_no)
                  or after_state.finished)
    if transition:
        leg.winner_player_id = match_players[after_state.last_leg_winner].player_id
        leg.finished_at = utcnow()
        if rules_for(match).leg_end == "placements":
            for seat, place in after_state.last_placements:
                db.add(LegPlace(leg_id=leg.id, seat=seat,
                                player_id=match_players[seat].player_id, place=place))
        if after_state.finished:
            match.status = "finished"
            match.winner_player_id = match_players[after_state.winner_seat].player_id
            match.finished_at = utcnow()
        else:
            _make_next_leg(db, match, leg, after_state, match_players)
    db.flush()
    return True, False, after_state


QUICK_FILL = ((20, "S"), (5, "S"), (1, "S"), (19, "T"))


def quick_keys(db: Session, player_id: int, score: int,
               route_first: tuple[int, str] | None) -> list[dict]:
    """Szybki rząd: 4 najczęstsze pola gracza w tej samej fazie (punktowanie > 170,
    kończenie ≤ 170) z ostatnich 500 lotek meczowych; braki z domyślnych."""
    phase = Dart.remaining_before > 170 if score > 170 else Dart.remaining_before <= 170
    history = db.execute(select(Dart.seg, Dart.ring).where(
        Dart.player_id == player_id, Dart.leg_id.is_not(None), phase)
        .order_by(Dart.id.desc()).limit(500)).all()
    counts: dict[tuple[int, str], int] = {}
    for seg, ring in history:
        if ring != "MISS" and (seg, ring) != route_first:
            counts[(seg, ring)] = counts.get((seg, ring), 0) + 1
    ranked = sorted(counts, key=lambda key: (-counts[key], -x01.Dart(*key).points, key))
    picked = ranked[:4]
    for key in QUICK_FILL:
        if len(picked) < 4 and key not in picked and key != route_first:
            picked.append(key)
    return [{"seg": seg, "ring": ring} for seg, ring in picked]


def match_json(db: Session, match: Match, state: x01.MatchState | None = None, *,
               duplicate: bool = False) -> dict:
    """Odpowiedź API meczu. `state` z `add_dart` oszczędza drugie odtworzenie meczu;
    wiersze lotek są już opisane przy zapisie, więc tu ich nie opisujemy."""
    match_players = _players(db, match.id)
    if state is None:
        state = load_state(db, match)
    legs = _legs(db, match.id)
    current_leg = next((row for row in legs if row.set_no == state.set_no and row.leg_no == state.leg_no), None)
    if current_leg is None and legs:
        current_leg = legs[-1]
    sets_by_seat: dict[int, LegPlayerSet] = {}
    if current_leg:
        sets_by_seat = {row.seat: row for row in db.scalars(
            select(LegPlayerSet).where(LegPlayerSet.leg_id == current_leg.id))}
    player_rows = []
    elo_deltas = elo_db.deltas_of_match(db, match.id) if match.status == "finished" else {}
    for item in match_players:
        player = db.get(Player, item.player_id)
        selection = sets_by_seat.get(item.seat)
        dart_set = db.get(DartSet, selection.set_id) if selection else None
        from .avatars import avatar_url
        from .players import initials
        player_rows.append({"seat": item.seat, "player_id": item.player_id,
                            "nick": player.nick, "initials": initials(player.nick),
                            "avatar_url": avatar_url(player),
                            "elo_delta": elo_deltas.get(item.player_id),
                            "set_id": dart_set.id if dart_set else None,
                            "set_name": dart_set.name if dart_set else None})
    leg_rows = (db.scalars(select(Dart).where(Dart.leg_id == current_leg.id).order_by(Dart.id)).all()
                if current_leg else [])
    leg_darts = [{"id": row.id, "seat": row.seat, "visit_no": row.visit_no,
                  "dart_no": row.dart_no, "seg": row.seg, "ring": row.ring,
                  "points": row.points, "is_bust": row.is_bust} for row in leg_rows]
    route_json = None
    route_view = None
    quick = None
    if match.status == "in_progress" and not state.finished:
        seat = state.active_seat
        active_player = db.get(Player, match_players[seat].player_id)
        prefs = players_service.read_prefs(active_player)
        route = suggest_route(state.scores[seat], rules_for(match), state.opened[seat],
                              state.visit_darts, players_service.route_preferences(active_player))
        route_view = {"show": prefs["show_route"], "darter": None}
        if "nine_dart" in prefs["order"] and current_leg is not None:
            fastest = suggest_route(state.scores[seat], rules_for(match), state.opened[seat],
                                    state.visit_darts, RoutePreferences(order=("nine_dart",)))
            if fastest is not None:
                thrown = db.scalar(select(func.count(Dart.id)).where(
                    Dart.leg_id == current_leg.id, Dart.seat == seat))
                route_view["darter"] = thrown + fastest.total_darts
        if route is not None:
            route_json = {"visits": [{"darts": [{"seg": dart.seg, "ring": dart.ring}
                                                   for dart in visit.darts],
                                      "after": visit.score_after}
                                     for visit in route.visits],
                          "darts_left": route.total_darts}
        first = route.darts[0] if route and route.darts else None
        quick = quick_keys(db, match_players[seat].player_id, state.scores[seat],
                           (first.seg, first.ring) if first else None)
    result = {"id": match.id, "client_id": match.client_id, "status": match.status,
              "rules": json.loads(match.rules), "last_client_seq": match.last_client_seq,
              "players": player_rows, "state": state.snapshot(), "leg_darts": leg_darts,
              "route": route_json, "route_view": route_view, "quick": quick,
              "darts": [[seg, ring] for seg, ring in _dart_fields(db, match.id)]}
    if duplicate:
        result["duplicate"] = True
    return result


# --- T14.2: korekty meczu ---------------------------------------------------

def _check_command(match: Match, client_seq: int) -> bool:
    """Wspólna reguła `client_seq` dla poleceń. True = powtórka (nic nie robić)."""
    if not isinstance(client_seq, int) or isinstance(client_seq, bool) or client_seq < 1:
        _fail("bad_dart", "Nieprawidłowy numer polecenia.")
    if client_seq <= match.last_client_seq:
        return True
    if client_seq > match.last_client_seq + 1:
        _fail("seq_gap", "Brakuje wcześniejszego polecenia.", match.last_client_seq + 1)
    return False


def _current_leg(db: Session, match: Match, state: x01.MatchState) -> Leg:
    legs = _legs(db, match.id)
    return next((row for row in legs if row.set_no == state.set_no and row.leg_no == state.leg_no),
                legs[-1])


def undo_last_dart(db: Session, match: Match, *, client_seq: int,
                   unlock: bool) -> tuple[bool, dict]:
    """Cofa ostatnią lotkę. Zwraca (duplikat, zdarzenia do zliczenia)."""
    if _check_command(match, client_seq):
        return True, {}
    if match.status == "abandoned":
        _fail("match_closed", "Mecz jest przerwany.")
    rows = _dart_rows(db, match.id)
    if not rows:
        _fail("nothing_to_undo", "Nie ma lotki do cofnięcia.")
    last = rows[-1]
    leg = db.get(Leg, last.leg_id)
    unlocked = False
    if leg.finished_at is not None and not unlock:
        _fail("leg_locked", "Leg jest zakończony. Odblokuj go, żeby cofnąć lotkę.")
    if not _claim_seq(db, match, client_seq):
        return True, {}
    if leg.finished_at is not None:
        unlocked = True
        for later in _legs(db, match.id):
            if (later.set_no, later.leg_no, later.id) > (leg.set_no, leg.leg_no, leg.id):
                for selection in db.scalars(select(LegPlayerSet).where(LegPlayerSet.leg_id == later.id)):
                    db.delete(selection)
                db.delete(later)
        for place in db.scalars(select(LegPlace).where(LegPlace.leg_id == leg.id)):
            db.delete(place)
        leg.winner_player_id = None
        leg.finished_at = None
        if match.status == "finished":
            match.status = "in_progress"
            match.winner_player_id = None
            match.finished_at = None
    db.delete(last)
    db.flush()
    _annotate_rows(db, match, _dart_rows(db, match.id))
    db.flush()
    return False, {"dart_undone": 1, "leg_unlocked": int(unlocked)}


def correct_dart(db: Session, match: Match, dart_id: int, *, seg: int, ring: str,
                 client_seq: int) -> bool:
    """Poprawka pola lotki w bieżącym legu. True = powtórka."""
    row = db.scalar(select(Dart).join(Leg, Dart.leg_id == Leg.id)
                    .where(Leg.match_id == match.id, Dart.id == dart_id))
    if row is None:
        _fail("not_found", "Nie znaleziono lotki.")
    if _check_command(match, client_seq):
        return True
    if match.status != "in_progress":
        _fail("match_closed", "Mecz jest zakończony lub przerwany.")
    try:
        new = x01.Dart(seg, ring)
    except (TypeError, ValueError):
        _fail("bad_dart", "Nieprawidłowe pole lotki.")
    if db.get(Leg, row.leg_id).finished_at is not None:
        _fail("leg_locked", "Lotka jest z zakończonego lega.")
    rows = _dart_rows(db, match.id)
    players = len(_players(db, match.id))
    rules = rules_for(match)
    before = x01.annotate(rules, players, [x01.Dart(item.seg, item.ring) for item in rows])
    patched = [new if item.id == dart_id else x01.Dart(item.seg, item.ring) for item in rows]
    conflict = ("Ta poprawka zmienia przebieg lega. Cofnij do tej lotki i wpisz od nowa.")
    try:
        after = x01.annotate(rules, players, patched)
        state_before = x01.replay(rules, players, [x01.Dart(item.seg, item.ring) for item in rows])
        state_after = x01.replay(rules, players, patched)
    except ValueError:
        _fail("patch_conflict", conflict)
    same_flow = all((a.seat, a.set_no, a.leg_no) == (b.seat, b.set_no, b.leg_no)
                    for a, b in zip(before, after))
    if (not same_flow or state_after.finished
            or (state_after.set_no, state_after.leg_no) != (state_before.set_no, state_before.leg_no)):
        _fail("patch_conflict", conflict)
    if not _claim_seq(db, match, client_seq):
        return True
    row.seg, row.ring = new.seg, new.ring
    db.flush()
    _annotate_rows(db, match, rows)
    db.flush()
    return False


def change_seat_set(db: Session, match: Match, seat: int, set_id: int, *,
                    client_seq: int) -> bool:
    """Zmiana zestawu gracza między legami. True = powtórka."""
    seat_row = db.get(MatchPlayer, (match.id, seat)) if isinstance(seat, int) else None
    if seat_row is None:
        _fail("not_found", "Nie ma takiego miejsca w meczu.")
    if _check_command(match, client_seq):
        return True
    if match.status != "in_progress":
        _fail("match_closed", "Mecz jest zakończony lub przerwany.")
    leg = _current_leg(db, match, load_state(db, match))
    if db.scalar(select(Dart.id).where(Dart.leg_id == leg.id)) is not None:
        _fail("leg_started", "Zestaw można zmienić tylko przed pierwszą lotką lega.")
    dart_set = db.get(DartSet, set_id) if isinstance(set_id, int) and not isinstance(set_id, bool) else None
    if dart_set is None or dart_set.player_id != seat_row.player_id or dart_set.archived_at is not None:
        _fail("bad_set", "Wybierz aktywny zestaw tego gracza.")
    if not _claim_seq(db, match, client_seq):
        return True
    selection = db.get(LegPlayerSet, (leg.id, seat))
    selection.set_id = dart_set.id
    db.flush()
    return False


def abandon_match(db: Session, match: Match, *, client_seq: int) -> bool:
    """Przerwanie meczu. True = powtórka."""
    if _check_command(match, client_seq):
        return True
    if match.status != "in_progress":
        _fail("match_closed", "Mecz jest zakończony lub przerwany.")
    if not _claim_seq(db, match, client_seq):
        return True
    match.status = "abandoned"
    match.finished_at = utcnow()
    db.flush()
    return False


def list_in_progress(db: Session, limit: int = 20) -> list[dict]:
    rows = db.scalars(select(Match).where(Match.status == "in_progress")
                      .order_by(Match.started_at.desc(), Match.id.desc()).limit(limit)).all()
    result = []
    for match in rows:
        snapshot = load_state(db, match).snapshot()
        result.append({
            "id": match.id, "started_at": match.started_at.isoformat(),
            "players": [{"seat": item.seat, "nick": db.get(Player, item.player_id).nick}
                        for item in _players(db, match.id)],
            "scores": snapshot["scores"], "legs_won": snapshot["legs_won"],
            "sets_won": snapshot["sets_won"]})
    return result


def summary_json(db: Session, match: Match) -> dict:
    """Agregat z kolumn lotek; reguły gry tylko z silnika (wygrane legi i sety)."""
    match_players = _players(db, match.id)
    snapshot = load_state(db, match).snapshot()
    winner_seat = next((item.seat for item in match_players
                        if item.player_id == match.winner_player_id), None)
    visits: dict[tuple[int, int, int], list[Dart]] = {}
    for row in _dart_rows(db, match.id):
        visits.setdefault((row.leg_id, row.seat, row.visit_no), []).append(row)
    stats = {item.seat: {"darts": 0, "points": 0, "best_visit": None, "best_checkout": None}
             for item in match_players}
    for (_leg_id, seat, _visit_no), darts in visits.items():
        item = stats[seat]
        item["darts"] += len(darts)
        item["points"] += sum(row.points for row in darts)
        if darts[0].is_bust:
            continue
        total = sum(row.points for row in darts)
        if item["best_visit"] is None or total > item["best_visit"]:
            item["best_visit"] = total
        if total == darts[0].remaining_before and (
                item["best_checkout"] is None or total > item["best_checkout"]):
            item["best_checkout"] = total
    keys = {seat: (seat == winner_seat, snapshot["sets_won"][seat], snapshot["legs_won"][seat])
            for seat in stats}
    players = []
    for item in match_players:
        item_stats = stats[item.seat]
        darts = item_stats["darts"]
        players.append({
            "seat": item.seat, "player_id": item.player_id,
            "nick": db.get(Player, item.player_id).nick,
            "place": 1 + sum(1 for other in keys.values() if other > keys[item.seat]),
            "legs_won": snapshot["legs_won"][item.seat], "sets_won": snapshot["sets_won"][item.seat],
            "darts": darts, "avg3": round(item_stats["points"] / darts * 3, 2) if darts else 0.0,
            "best_visit": item_stats["best_visit"], "best_checkout": item_stats["best_checkout"]})
    players.sort(key=lambda row: (row["place"], row["seat"]))
    return {"status": match.status, "winner_player_id": match.winner_player_id, "players": players}
