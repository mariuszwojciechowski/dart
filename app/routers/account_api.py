"""Usunięcie własnego konta (T09.4)."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from .. import auth
from ..db import db_session
from ..models import User
from ..services import account, avatars, players, usage
from .players_api import PlayerAPIError

router = APIRouter(prefix="/api/account", tags=["account"])


class DeleteBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm_nick: str


@router.post("/delete")
def delete_account(payload: DeleteBody, request: Request, user: User = Depends(auth.current_user),
                   db: Session = Depends(db_session)):
    player = players.player_of_user(db, user.id)
    if player is None:
        raise HTTPException(404)
    try:
        old_avatar = account.delete_account(db, user, player, payload.confirm_nick)
    except players.PlayerProblem as exc:
        db.rollback()
        raise PlayerAPIError(409 if exc.code == "admin_account" else 422, exc.code, exc.message)
    auth.end_other_sessions(user)
    db.commit()
    avatars.remove_file(player.id, old_avatar)        # plik po commicie
    usage.bump(db, user.id, "account_deleted")
    auth.logout_user(request)
    return {"redirect": "/login"}
