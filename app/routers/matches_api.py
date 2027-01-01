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
from ..services import matches, usage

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


class DartInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    seg: int
    ring: str
    client_seq: int
    input_mode: str = "keys"


class MatchAPIError(Exception):
    def __init__(self, status_code: int, code: str, message: str, expected: int | None = None):
        self.status_code, self.code, self.message, self.expected = status_code, code, message, expected


def _handle(exc: matches.MatchProblem):
    status = {"not_found": 404, "seq_gap": 409, "seq_conflict": 409,
              "match_closed": 409, "bad_players": 422, "bad_set": 422,
              "bad_rules": 422, "bad_dart": 422}.get(exc.code, 422)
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
        changed, duplicate = matches.add_dart(
            db, match, seg=payload.seg, ring=payload.ring, client_seq=payload.client_seq,
            input_mode=payload.input_mode, user_id=user.id)
        db.commit()
    except matches.MatchProblem as exc:
        db.rollback(); _handle(exc)
    if duplicate:
        usage.bump(db, user.id, "dart_retry")
    else:
        usage.bump(db, user.id, "dart_entered")
        if match.status == "finished":
            usage.bump(db, user.id, "match_finished")
    return matches.match_json(db, match, duplicate=duplicate)
