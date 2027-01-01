"""API treningów (T17.3). Wynik gry zawsze odtwarza silnik z listy lotek."""
from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from .. import auth
from ..db import db_session
from ..models import TrainingSession, User
from ..services import trainings, usage

router = APIRouter(prefix="/api/trainings", tags=["trainings"])


class TrainingStart(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_id: str
    player_id: int
    set_id: int
    game: str
    config: dict = Field(default_factory=dict)


class DartInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    seg: int
    ring: str
    client_seq: int
    input_mode: str = "keys"
    x_mm: float | None = None       # wpis z tarczy (T20): mm od środka, walidacja w serwisie
    y_mm: float | None = None


class SeqOnly(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_seq: int


class TrainingAPIError(Exception):
    def __init__(self, status_code: int, code: str, message: str, expected: int | None = None):
        self.status_code, self.code, self.message, self.expected = status_code, code, message, expected


def _handle(exc: trainings.TrainingProblem):
    status = {"not_found": 404, "seq_gap": 409, "seq_conflict": 409, "closed": 409,
              "nothing_to_undo": 409}.get(exc.code, 422)
    raise TrainingAPIError(status, exc.code, exc.message, exc.expected)


def _load(db: Session, training_id: int) -> TrainingSession:
    session = db.get(TrainingSession, training_id)
    if session is None:
        raise TrainingAPIError(404, "not_found", "Nie znaleziono treningu.")
    return session


@router.post("")
def start(payload: TrainingStart, user: User = Depends(auth.current_user),
          db: Session = Depends(db_session)):
    try:
        UUID(payload.client_id)
        session, duplicate = trainings.create_training(
            db, payload.client_id, payload.player_id, payload.set_id, payload.game,
            payload.config, user.id)
        db.commit()
    except ValueError:
        raise TrainingAPIError(422, "bad_config", "client_id musi być prawidłowym UUID.")
    except trainings.TrainingProblem as exc:
        db.rollback(); _handle(exc)
    if not duplicate:
        usage.bump(db, user.id, "training_started")
    return JSONResponse(status_code=200 if duplicate else 201,
                        content=trainings.session_json(db, session, duplicate=duplicate))


@router.get("")
def list_trainings(status: str = "in_progress", _user: User = Depends(auth.current_user),
                   db: Session = Depends(db_session)):
    if status != "in_progress":
        raise TrainingAPIError(422, "bad_status", "Lista obsługuje tylko trwające treningi.")
    return trainings.list_in_progress(db)


@router.get("/{training_id}")
def get_training(training_id: int, _user: User = Depends(auth.current_user),
                 db: Session = Depends(db_session)):
    return trainings.session_json(db, _load(db, training_id))


def _run(db: Session, session: TrainingSession, user: User, action):
    """Wykonuje polecenie, commituje, zlicza zdarzenia po commicie (powtórka: tylko retry)."""
    try:
        duplicate, events = action()
        db.commit()
    except trainings.TrainingProblem as exc:
        db.rollback(); _handle(exc)
    for event, times in events.items():
        for _ in range(times):
            usage.bump(db, user.id, event)
    return trainings.session_json(db, session, duplicate=duplicate)


@router.post("/{training_id}/darts")
def enter_dart(training_id: int, payload: DartInput, user: User = Depends(auth.current_user),
               db: Session = Depends(db_session)):
    session = _load(db, training_id)
    result = _run(db, session, user, lambda: trainings.add_dart(
        db, session, seg=payload.seg, ring=payload.ring, client_seq=payload.client_seq,
        input_mode=payload.input_mode, user_id=user.id, x_mm=payload.x_mm, y_mm=payload.y_mm))
    if payload.input_mode == "board" and not result.get("duplicate"):
        usage.bump(db, user.id, "dart_board")
    return result


@router.post("/{training_id}/undo")
def undo(training_id: int, payload: SeqOnly, user: User = Depends(auth.current_user),
         db: Session = Depends(db_session)):
    session = _load(db, training_id)
    return _run(db, session, user, lambda: trainings.undo_last_dart(
        db, session, client_seq=payload.client_seq))


@router.post("/{training_id}/end")
def end(training_id: int, payload: SeqOnly, user: User = Depends(auth.current_user),
        db: Session = Depends(db_session)):
    session = _load(db, training_id)
    return _run(db, session, user, lambda: trainings.end_training(
        db, session, client_seq=payload.client_seq))
