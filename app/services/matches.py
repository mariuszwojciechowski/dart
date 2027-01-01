"""Event sourced X01 matches. Game rules stay in app.games.x01."""
import json
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.games import x01
from app.games.route import RoutePreferences, suggest_route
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


def load_state(db: Session, match: Match) -> x01.MatchState:
    players = _players(db, match.id)
    return x01.replay(rules_for(match), len(players),
                      [x01.Dart(row.seg, row.ring) for row in _dart_rows(db, match.id)])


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


def add_dart(db: Session, match: Match, *, seg: int, ring: str, client_seq: int,
             input_mode: str, user_id: int) -> tuple[bool, bool]:
    if match.status != "in_progress":
        _fail("match_closed", "Mecz jest zakończony lub przerwany.")
    if not isinstance(client_seq, int) or isinstance(client_seq, bool) or client_seq < 1:
        _fail("bad_dart", "Nieprawidłowy numer polecenia.")
    if client_seq <= match.last_client_seq:
        existing = db.scalar(select(Dart).join(Leg, Dart.leg_id == Leg.id)
                             .where(Leg.match_id == match.id, Dart.client_seq == client_seq))
        if existing and (existing.seg != seg or existing.ring != ring):
            _fail("seq_conflict", "Ten numer polecenia ma już inne pole lotki.")
        return False, True
    if client_seq > match.last_client_seq + 1:
        _fail("seq_gap", "Brakuje wcześniejszego polecenia.", match.last_client_seq + 1)
    if input_mode not in {"keys", "kbd"}:
        _fail("bad_dart", "Nieznany sposób wpisywania lotki.")
    try:
        dart = x01.Dart(seg, ring)
    except (TypeError, ValueError):
        _fail("bad_dart", "Nieprawidłowe pole lotki.")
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
                          RoutePreferences())
    if route and route.darts:
        target_seg, target_ring = route.darts[0].seg, route.darts[0].ring
        target_inferred = True
    row = Dart(leg_id=leg.id, player_id=player.player_id, seat=active_seat,
               set_id=leg_set.set_id, visit_no=1, dart_no=1, seg=dart.seg,
               ring=dart.ring, points=dart.points, target_seg=target_seg,
               target_ring=target_ring, target_inferred=target_inferred,
               is_bust=False, remaining_before=state.scores[active_seat],
               input_mode=input_mode, client_seq=client_seq, entered_by_user_id=user_id)
    db.add(row)
    match.last_client_seq = client_seq
    db.flush()
    rows = _dart_rows(db, match.id)
    _annotate_rows(db, match, rows)
    after_state = load_state(db, match)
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
    return True, False


def match_json(db: Session, match: Match, *, duplicate: bool = False) -> dict:
    match_players = _players(db, match.id)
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
    for item in match_players:
        player = db.get(Player, item.player_id)
        selection = sets_by_seat.get(item.seat)
        dart_set = db.get(DartSet, selection.set_id) if selection else None
        from .players import initials
        player_rows.append({"seat": item.seat, "player_id": item.player_id,
                            "nick": player.nick, "initials": initials(player.nick),
                            "set_id": dart_set.id if dart_set else None,
                            "set_name": dart_set.name if dart_set else None})
    rows = _dart_rows(db, match.id)
    infos = _annotate_rows(db, match, rows)
    leg_darts = [{"id": row.id, "seat": row.seat, "visit_no": row.visit_no,
                  "dart_no": row.dart_no, "seg": row.seg, "ring": row.ring,
                  "points": row.points, "is_bust": row.is_bust}
                 for row in rows if current_leg and row.leg_id == current_leg.id]
    route_json = None
    if match.status == "in_progress" and not state.finished:
        seat = state.active_seat
        route = suggest_route(state.scores[seat], rules_for(match), state.opened[seat],
                              state.visit_darts, RoutePreferences())
        if route is not None:
            route_json = {"visits": [{"darts": [{"seg": dart.seg, "ring": dart.ring}
                                                   for dart in visit.darts],
                                      "after": visit.score_after}
                                     for visit in route.visits],
                          "darts_left": route.total_darts}
    result = {"id": match.id, "client_id": match.client_id, "status": match.status,
              "rules": json.loads(match.rules), "last_client_seq": match.last_client_seq,
              "players": player_rows, "state": state.snapshot(), "leg_darts": leg_darts,
              "route": route_json}
    if duplicate:
        result["duplicate"] = True
    return result
