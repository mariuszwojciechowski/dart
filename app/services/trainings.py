"""Treningi zapisywane lotka po lotce (T17.3). Stan gry zawsze odtwarza silnik
`app.games.training`; serwis pilnuje tylko zapisu, numeracji poleceń i zamknięcia."""
import json
import logging
import secrets

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.games import training, x01
from . import board_input, players as players_service
from ..models import Dart, DartSet, Player, TrainingSession, utcnow

logger = logging.getLogger(__name__)
INFERRED_GAMES = {"x01_solo", "checkout"}       # cel to podpowiedź trasy (decyzja P1)
DARTS_SHOWN = 30


class TrainingProblem(Exception):
    def __init__(self, code: str, message: str, expected: int | None = None):
        self.code, self.message, self.expected = code, message, expected


def _fail(code: str, message: str, expected: int | None = None):
    raise TrainingProblem(code, message, expected)


def _rows(db: Session, training_id: int) -> list[Dart]:
    return list(db.scalars(select(Dart).where(Dart.training_id == training_id).order_by(Dart.id)))


def _state(session: TrainingSession, rows: list[Dart]):
    # To samo co `training.replay`, ale bez ponownego `config()`: zapisany config jest już
    # znormalizowany, a `config()` target_practice i checkout nie przyjmuje własnego wyniku.
    # Po poprawce silników wrócić do `training.replay` (obejście uzgodnione z właścicielem).
    engine = training.GAMES[session.game]
    state = engine.start(json.loads(session.config), session.seed)
    for row in rows:
        state = engine.apply(state, x01.Dart(row.seg, row.ring))
    return state


def _prefs(db: Session, session: TrainingSession):
    """Preferencje trasy gracza sesji (T13c), czytane przy każdym wywołaniu."""
    return players_service.route_preferences(db.get(Player, session.player_id))


def _remaining(game: str, state) -> int | None:
    """Wynik przed lotką — tylko w grach liczących w dół."""
    if game == "x01_solo":
        return state.scores[0]
    if game == "checkout":
        return training.GAMES[game].summary(state)["remaining"]
    return None


def _inner(game: str, state):
    """Stan X01 w grze liczącej w dół: cały stan (x01_solo) albo bieżąca próba (checkout)."""
    return state.match if game == "checkout" else state


def _describe(game: str, state, dart: x01.Dart) -> tuple[int, bool, int]:
    """(punkty, bust, lotki wizyty przed rzutem) lotki w X01 solo i checkout — jak w meczu (T14.4).
    Bust i zamknięcie bierzemy ze stanu X01 po rzucie; przy końcu próby checkout stan `after`
    silnika to już nowa próba, więc liczymy `throw_dart` na bieżącej próbie."""
    before = _inner(game, state)
    after = x01.throw_dart(before, dart)
    remaining = before.scores[0]
    if after.last_bust:
        points = 0
    elif after.last_checkout:
        points = remaining
    else:
        points = remaining - after.scores[0]
    return points, after.last_bust, before.visit_darts


def reannotate_training(db: Session, session: TrainingSession) -> int:
    """Liczy od nowa punkty, bust, wizytę i numer lotki w sesji X01 solo / checkout (T17.4).
    Zmienia tylko wiersze z innymi wartościami; zwraca liczbę zmienionych."""
    if session.game not in INFERRED_GAMES:
        return 0
    rows = _rows(db, session.id)
    engine = training.GAMES[session.game]
    state = engine.start(json.loads(session.config), session.seed)
    wanted: list[list] = []                          # [points, is_bust, visit_no, dart_no]
    visit_no = 0
    for row in rows:
        points, bust, visit_darts = _describe(session.game, state, x01.Dart(row.seg, row.ring))
        if visit_darts == 0:
            visit_no += 1
        wanted.append([points, bust, visit_no, visit_darts + 1])
        if bust:
            for earlier in reversed(wanted[:-1]):
                if earlier[2] != visit_no:
                    break
                earlier[0], earlier[1] = 0, True
        state = engine.apply(state, x01.Dart(row.seg, row.ring))
    changed = 0
    for row, (points, bust, visit, dart_no) in zip(rows, wanted):
        if (row.points, row.is_bust, row.visit_no, row.dart_no) != (points, bust, visit, dart_no):
            row.points, row.is_bust, row.visit_no, row.dart_no = points, bust, visit, dart_no
            changed += 1
    return changed


def reannotate_all(db: Session) -> int:
    """Start aplikacji: naprawa lotek już zapisanych (T17.4); drugi start niczego nie zmienia."""
    total = 0
    sessions = db.scalars(select(TrainingSession).where(TrainingSession.game.in_(INFERRED_GAMES))).all()
    for session in sessions:
        try:                       # zła sesja nie może zatrzymać startu aplikacji (T17.5)
            total += reannotate_training(db, session)
        except Exception as exc:   # noqa: BLE001 — bez rollbacku: zmiany dopiero po policzeniu całości
            logger.warning("Nie poprawiono lotek treningu %s: %s", session.id, exc)
    return total


def create_training(db: Session, client_id: str, player_id: int, set_id: int, game: str,
                    config: dict | None, user_id: int) -> tuple[TrainingSession, bool]:
    existing = db.scalar(select(TrainingSession).where(TrainingSession.client_id == client_id))
    if existing is not None:
        return existing, True
    player = db.get(Player, player_id) if isinstance(player_id, int) and not isinstance(player_id, bool) else None
    if player is None or player.deleted_at is not None or player.merged_into_player_id is not None:
        _fail("bad_players", "Wybrany gracz nie jest dostępny.")
    dart_set = db.get(DartSet, set_id) if isinstance(set_id, int) and not isinstance(set_id, bool) else None
    if dart_set is None or dart_set.player_id != player.id or dart_set.archived_at is not None:
        _fail("bad_set", "Wybierz aktywny zestaw tego gracza.")
    engine = training.GAMES.get(game)
    if engine is None:
        _fail("bad_config", "Nieznana gra treningowa.")
    try:
        stored = engine.config(config if config is not None else {})
    except (ValueError, TypeError):
        _fail("bad_config", "Nieprawidłowe ustawienia treningu.")
    session = TrainingSession(client_id=client_id, player_id=player.id, set_id=dart_set.id,
                              game=game, config=json.dumps(stored), seed=secrets.randbelow(2**31),
                              status="in_progress", last_client_seq=0, started_at=utcnow(),
                              entered_by_user_id=user_id)
    db.add(session)
    try:
        db.flush()
    except IntegrityError:               # wyścig na UNIQUE(client_id) — ta sama sesja, nie 500
        db.rollback()
        existing = db.scalar(select(TrainingSession).where(TrainingSession.client_id == client_id))
        if existing is None:
            raise
        return existing, True
    return session, False


def _claim_seq(db: Session, session: TrainingSession, client_seq: int) -> bool:
    """Zajmuje numer polecenia warunkowym UPDATE-em (jak w meczu, T14.3); pierwszy zapis."""
    result = db.execute(update(TrainingSession).where(
        TrainingSession.id == session.id, TrainingSession.last_client_seq == client_seq - 1)
        .values(last_client_seq=client_seq))
    if result.rowcount == 0:
        db.refresh(session)
        return False
    return True


def _valid_seq(client_seq) -> None:
    if not isinstance(client_seq, int) or isinstance(client_seq, bool) or client_seq < 1:
        _fail("bad_dart", "Nieprawidłowy numer polecenia.")


def _dart_retry(db: Session, session: TrainingSession, client_seq: int, seg: int, ring: str):
    existing = db.scalar(select(Dart).where(Dart.training_id == session.id,
                                            Dart.client_seq == client_seq))
    if existing and (existing.seg != seg or existing.ring != ring):
        _fail("seq_conflict", "Ten numer polecenia ma już inne pole lotki.")
    return True, {"training_dart_retry": 1}


def _command_retry():
    return True, {"training_dart_retry": 1}


def add_dart(db: Session, session: TrainingSession, *, seg: int, ring: str, client_seq: int,
             input_mode: str, user_id: int, x_mm: float | None = None,
             y_mm: float | None = None) -> tuple[bool, dict]:
    """Zapisuje lotkę. Zwraca (powtórka, zdarzenia do zliczenia po commicie)."""
    _valid_seq(client_seq)
    if client_seq <= session.last_client_seq:                # powtórka przed statusem
        return _dart_retry(db, session, client_seq, seg, ring)
    if session.status != "in_progress":
        _fail("closed", "Trening jest zakończony lub przerwany.")
    if client_seq > session.last_client_seq + 1:
        _fail("seq_gap", "Brakuje wcześniejszego polecenia.", session.last_client_seq + 1)
    try:
        dart = x01.Dart(seg, ring)
    except (TypeError, ValueError):
        _fail("bad_dart", "Nieprawidłowe pole lotki.")
    problem = board_input.check_dart_input(input_mode, seg, ring, x_mm, y_mm)
    if problem:
        _fail("bad_dart", problem)
    rows = _rows(db, session.id)
    state = _state(session, rows)
    engine = training.GAMES[session.game]
    target = engine.next_target(state, _prefs(db, session))
    remaining = _remaining(session.game, state)
    if not _claim_seq(db, session, client_seq):
        return _dart_retry(db, session, client_seq, seg, ring)
    if session.game in INFERRED_GAMES:              # bust i koniec próby kończą wizytę wcześniej
        points, bust, visit_darts = _describe(session.game, state, dart)
        visit_no = (rows[-1].visit_no if rows else 0) + (0 if visit_darts else 1)
        dart_no = visit_darts + 1
        if bust:                                    # bust zeruje wcześniejsze lotki tej wizyty
            for earlier in reversed(rows):
                if earlier.visit_no != visit_no:
                    break
                earlier.points, earlier.is_bust = 0, True
    else:
        number = len(rows)
        points, bust, visit_no, dart_no = dart.points, False, number // 3 + 1, number % 3 + 1
    db.add(Dart(training_id=session.id, player_id=session.player_id, seat=None,
                set_id=session.set_id, visit_no=visit_no, dart_no=dart_no,
                seg=dart.seg, ring=dart.ring, points=points, x_mm=x_mm, y_mm=y_mm,
                target_seg=target.seg if target else None,
                target_ring=target.ring if target else None,
                target_inferred=target is not None and session.game in INFERRED_GAMES,
                is_bust=bust, remaining_before=remaining, input_mode=input_mode,
                client_seq=client_seq, entered_by_user_id=user_id))
    events = {"training_dart": 1}
    after = engine.apply(state, dart)
    if engine.finished(after):
        session.status = "finished"
        session.summary = json.dumps(engine.summary(after))
        session.finished_at = utcnow()
        events["training_finished"] = 1
    db.flush()
    return False, events


def undo_last_dart(db: Session, session: TrainingSession, *, client_seq: int) -> tuple[bool, dict]:
    _valid_seq(client_seq)
    if client_seq <= session.last_client_seq:
        return _command_retry()
    if session.status == "abandoned":
        _fail("closed", "Trening jest przerwany.")
    if client_seq > session.last_client_seq + 1:
        _fail("seq_gap", "Brakuje wcześniejszego polecenia.", session.last_client_seq + 1)
    rows = _rows(db, session.id)
    if not rows:
        _fail("nothing_to_undo", "Nie ma lotki do cofnięcia.")
    if not _claim_seq(db, session, client_seq):
        return _command_retry()
    db.delete(rows[-1])
    db.flush()
    reannotate_training(db, session)                # cofnięty bust nie może zostawić wyzerowanej wizyty
    if session.status == "finished":                 # decyzja P2: wraca do gry
        session.status = "in_progress"
        session.summary = None
        session.finished_at = None
    db.flush()
    return False, {"training_dart_undone": 1}


def end_training(db: Session, session: TrainingSession, *, client_seq: int) -> tuple[bool, dict]:
    _valid_seq(client_seq)
    if client_seq <= session.last_client_seq:
        return _command_retry()
    if session.status != "in_progress":
        _fail("closed", "Trening jest zakończony lub przerwany.")
    if client_seq > session.last_client_seq + 1:
        _fail("seq_gap", "Brakuje wcześniejszego polecenia.", session.last_client_seq + 1)
    state = _state(session, _rows(db, session.id))
    if not _claim_seq(db, session, client_seq):
        return _command_retry()
    session.status = "abandoned"
    session.summary = json.dumps(training.GAMES[session.game].summary(state))   # decyzja P3
    session.finished_at = utcnow()
    db.flush()
    return False, {"training_abandoned": 1}


def session_json(db: Session, session: TrainingSession, *, duplicate: bool = False) -> dict:
    rows = _rows(db, session.id)
    state = _state(session, rows)
    engine = training.GAMES[session.game]
    target = engine.next_target(state, _prefs(db, session)) if session.status == "in_progress" else None
    player = db.get(Player, session.player_id)
    dart_set = db.get(DartSet, session.set_id)
    result = {
        "id": session.id, "client_id": session.client_id, "game": session.game,
        "config": json.loads(session.config), "status": session.status,
        "last_client_seq": session.last_client_seq,
        "player": {"id": player.id, "nick": player.nick},
        "set": {"id": dart_set.id, "name": dart_set.name},
        "target": {"seg": target.seg, "ring": target.ring} if target else None,
        "progress": engine.summary(state),
        "darts": [{"id": row.id, "seg": row.seg, "ring": row.ring, "target_seg": row.target_seg,
                   "target_ring": row.target_ring} for row in rows[-DARTS_SHOWN:]],
        "summary": json.loads(session.summary) if session.summary else None,
    }
    if duplicate:
        result["duplicate"] = True
    return result


def list_in_progress(db: Session, limit: int = 20) -> list[dict]:
    sessions = db.scalars(select(TrainingSession).where(TrainingSession.status == "in_progress")
                          .order_by(TrainingSession.started_at.desc(), TrainingSession.id.desc())
                          .limit(limit)).all()
    result = []
    for session in sessions:
        player = db.get(Player, session.player_id)
        count = db.scalar(select(func.count(Dart.id)).where(Dart.training_id == session.id))
        result.append({"id": session.id, "game": session.game,
                       "player": {"id": player.id, "nick": player.nick}, "darts": count,
                       "started_at": session.started_at.isoformat()})
    return result
