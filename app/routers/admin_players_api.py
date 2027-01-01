"""Panel admina: przywracanie gości, przejęcie gościa przez puste konto, dziennik gracza (T09.2)."""
import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from ..db import db_session
from ..deps import require_admin
from ..models import Player, PlayerLog, User
from ..services import avatars, players, usage
from .players_api import PlayerAPIError, _serialize

router = APIRouter(prefix="/api/admin/players", tags=["admin"])


class TakeoverBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    player_id: int


def _player_or_404(db: Session, player_id: int) -> Player:
    player = db.get(Player, player_id)
    if player is None:
        raise HTTPException(404)
    return player


def _problem(exc: players.PlayerProblem) -> PlayerAPIError:
    return PlayerAPIError(409 if exc.code in {"not_deleted", "not_empty"} else 422,
                          exc.code, exc.message)


@router.get("")
def list_all(admin: User = Depends(require_admin), db: Session = Depends(db_session)):
    return players.admin_list(db)


@router.post("/{player_id}/restore")
def restore(player_id: int, admin: User = Depends(require_admin),
            db: Session = Depends(db_session)):
    player = _player_or_404(db, player_id)
    try:
        players.restore_player(db, player, admin.id)
    except players.PlayerProblem as exc:
        raise _problem(exc)
    db.commit()
    usage.bump(db, admin.id, "player_restored")
    return _serialize(player, admin)


@router.post("/{guest_id}/takeover")
def takeover(guest_id: int, payload: TakeoverBody, admin: User = Depends(require_admin),
             db: Session = Depends(db_session)):
    guest = _player_or_404(db, guest_id)
    account_player = db.get(Player, payload.player_id)
    if account_player is None:
        raise PlayerAPIError(422, "bad_takeover", "Nie ma takiego gracza konta.")
    try:
        players.takeover(db, guest, account_player, admin.id)
        db.commit()
    except players.PlayerProblem as exc:
        db.rollback()
        raise _problem(exc)
    usage.bump(db, admin.id, "guest_taken_over")
    return _serialize(guest, admin)


@router.get("/{player_id}/log")
def log(player_id: int, admin: User = Depends(require_admin), db: Session = Depends(db_session)):
    _player_or_404(db, player_id)
    return players.log_entries(db, player_id)


@router.delete("/{player_id}/avatar", status_code=204)
def delete_avatar(player_id: int, admin: User = Depends(require_admin),
                  db: Session = Depends(db_session)):
    player = _player_or_404(db, player_id)
    if player.avatar_version is None:
        raise HTTPException(404)
    version = player.avatar_version
    avatars.delete_avatar(db, player)
    db.add(PlayerLog(player_id=player.id, action="avatar_delete", by_user_id=admin.id,
                     before=json.dumps({"avatar_version": version}), after=None))
    db.commit()
    usage.bump(db, admin.id, "avatar_deleted")
