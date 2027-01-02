"""Meczowe API X01. Wynik zawsze odtwarza silnik z listy lotek."""
from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import auth
from ..db import db_session
from ..models import Match, User
from ..services import match_stats, matches, usage

router = APIRouter(prefix="/api/matches", tags=["matches"])


class PlayerStart(BaseModel):
    model_config = ConfigDict(extra="forbid")
    player_id: int
    set_id: int


class MatchStart(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_id: str
    players: list[PlayerStart]
    rules: dict = Field(default_factory=dict)


class LocalState(BaseModel):
    """Stan licznika w telefonie po lotce (T15b.2) — tylko do porównania z serwerem."""
    model_config = ConfigDict(extra="forbid")
    scores: list[int]
    active_seat: int
    set_no: int
    leg_no: int
    finished: bool


class DartInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    seg: int
    ring: str
    client_seq: int
    input_mode: str = "keys"
    x_mm: float | None = None       # wpis z tarczy (T20): mm od środka, walidacja w serwisie
    y_mm: float | None = None
    offline: bool = False
    local_state: LocalState | None = None


def _local_differs(local: LocalState, state) -> bool:
    return (local.scores != list(state.scores) or local.active_seat != state.active_seat
            or local.set_no != state.set_no or local.leg_no != state.leg_no
            or local.finished != state.finished)


class UndoInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_seq: int
    unlock: bool = False


class DartPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    seg: int
    ring: str
    client_seq: int


class SeatSet(BaseModel):
    model_config = ConfigDict(extra="forbid")
    set_id: int
    client_seq: int


class SeqOnly(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_seq: int


class MatchAPIError(Exception):
    def __init__(self, status_code: int, code: str, message: str, expected: int | None = None):
        self.status_code, self.code, self.message, self.expected = status_code, code, message, expected


def _handle(exc: matches.MatchProblem):
    status = {"not_found": 404, "seq_gap": 409, "seq_conflict": 409,
              "match_closed": 409, "bad_players": 422, "bad_set": 422,
              "bad_rules": 422, "bad_dart": 422, "leg_locked": 409,
              "patch_conflict": 409, "leg_started": 409,
              "nothing_to_undo": 409}.get(exc.code, 422)
    raise MatchAPIError(status, exc.code, exc.message, exc.expected)


@router.post("")
def create_match(payload: MatchStart, user: User = Depends(auth.current_user),
                 db: Session = Depends(db_session)):
    try:
        UUID(payload.client_id)
        match, duplicate = matches.create_match(
            db, payload.client_id, [item.model_dump() for item in payload.players],
            payload.rules, user.id)
        db.commit()
    except ValueError:
        raise MatchAPIError(422, "bad_players", "client_id musi być prawidłowym UUID.")
    except matches.MatchProblem as exc:
        db.rollback(); _handle(exc)
    if not duplicate:
        usage.bump(db, user.id, "match_started")
    response = matches.match_json(db, match, duplicate=duplicate)
    return JSONResponse(status_code=200 if duplicate else 201, content=response)


@router.get("")
def list_matches(status: str = "in_progress", _user: User = Depends(auth.current_user),
                 db: Session = Depends(db_session)):
    if status != "in_progress":
        raise MatchAPIError(422, "bad_status", "Lista obsługuje tylko trwające mecze.")
    return matches.list_in_progress(db)


def _load(db: Session, match_id: int) -> Match:
    match = db.get(Match, match_id)
    if match is None:
        raise MatchAPIError(404, "not_found", "Nie znaleziono meczu.")
    return match


@router.get("/{match_id}")
def get_match(match_id: int, _user: User = Depends(auth.current_user),
              db: Session = Depends(db_session)):
    match = db.get(Match, match_id)
    if match is None:
        raise MatchAPIError(404, "not_found", "Nie znaleziono meczu.")
    return matches.match_json(db, match)


@router.post("/{match_id}/darts")
def enter_dart(match_id: int, payload: DartInput, user: User = Depends(auth.current_user),
               db: Session = Depends(db_session)):
    match = db.get(Match, match_id)
    if match is None:
        raise MatchAPIError(404, "not_found", "Nie znaleziono meczu.")
    try:
        changed, duplicate, state = matches.add_dart(
            db, match, seg=payload.seg, ring=payload.ring, client_seq=payload.client_seq,
            input_mode=payload.input_mode, user_id=user.id, offline=payload.offline,
            x_mm=payload.x_mm, y_mm=payload.y_mm)
        db.commit()
    except matches.MatchProblem as exc:
        db.rollback(); _handle(exc)
    if duplicate:
        usage.bump(db, user.id, "dart_retry")
    else:
        usage.bump(db, user.id, "dart_entered")
        if payload.input_mode == "board":
            usage.bump(db, user.id, "dart_board")
        if payload.offline:
            usage.bump(db, user.id, "dart_offline")
        if payload.local_state is not None and state is not None and _local_differs(payload.local_state, state):
            usage.bump(db, user.id, "offline_mismatch")
        if match.status == "finished":
            usage.bump(db, user.id, "match_finished")
    return matches.match_json(db, match, state, duplicate=duplicate)


def _run(db: Session, match: Match, user: User, action, events=None):
    """Wykonuje polecenie meczu, commituje, zlicza zdarzenia po commicie."""
    try:
        outcome = action()
        db.commit()
    except matches.MatchProblem as exc:
        db.rollback(); _handle(exc)
    duplicate, counted = outcome if isinstance(outcome, tuple) else (outcome, events or {})
    for event, times in (counted if not duplicate else {}).items():
        for _ in range(times):
            usage.bump(db, user.id, event)
    return matches.match_json(db, match, duplicate=duplicate)


@router.post("/{match_id}/undo")
def undo(match_id: int, payload: UndoInput, user: User = Depends(auth.current_user),
         db: Session = Depends(db_session)):
    match = _load(db, match_id)
    return _run(db, match, user, lambda: matches.undo_last_dart(
        db, match, client_seq=payload.client_seq, unlock=payload.unlock))


@router.patch("/{match_id}/darts/{dart_id}")
def correct_dart(match_id: int, dart_id: int, payload: DartPatch,
                 user: User = Depends(auth.current_user), db: Session = Depends(db_session)):
    match = _load(db, match_id)
    return _run(db, match, user, lambda: matches.correct_dart(
        db, match, dart_id, seg=payload.seg, ring=payload.ring, client_seq=payload.client_seq),
        {"dart_corrected": 1})


@router.put("/{match_id}/seats/{seat}/set")
def change_set(match_id: int, seat: int, payload: SeatSet,
               user: User = Depends(auth.current_user), db: Session = Depends(db_session)):
    match = _load(db, match_id)
    return _run(db, match, user, lambda: matches.change_seat_set(
        db, match, seat, payload.set_id, client_seq=payload.client_seq),
        {"match_set_changed": 1})


@router.post("/{match_id}/abandon")
def abandon(match_id: int, payload: SeqOnly, user: User = Depends(auth.current_user),
            db: Session = Depends(db_session)):
    match = _load(db, match_id)
    return _run(db, match, user, lambda: matches.abandon_match(
        db, match, client_seq=payload.client_seq), {"match_abandoned": 1})


@router.get("/{match_id}/summary")
def summary(match_id: int, _user: User = Depends(auth.current_user),
            db: Session = Depends(db_session)):
    match = _load(db, match_id)
    data = matches.summary_json(db, match)
    stats = match_stats.summary_stats(db, match)
    for row in data["players"]:
        row["stats"] = stats[row["player_id"]]
    return data
