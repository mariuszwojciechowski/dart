"""Ranking ELO, ELO gracza i unieważnienie meczu przez admina (T16b)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import auth, deps
from ..db import db_session
from ..models import Match, Player, User
from ..services import elo_db, usage
from .matches_api import MatchAPIError

router = APIRouter(prefix="/api", tags=["elo"])


def _admin_or_403(user: User = Depends(auth.current_user)) -> User:
    """Karta T16b: nie-admin dostaje 403 (inne trasy admina, przez `require_admin`, dają 404)."""
    if user.email != deps.ADMIN_EMAIL:
        raise HTTPException(403)
    return user


@router.get("/elo")
def ranking(accounts_only: int = 0, user: User = Depends(auth.current_user),
            db: Session = Depends(db_session)):
    rows = elo_db.ranking(db, accounts_only=bool(accounts_only))
    usage.bump(db, user.id, "ranking_viewed")
    return rows


@router.get("/players/{player_id}/elo")
def player_elo(player_id: int, _user: User = Depends(auth.current_user),
               db: Session = Depends(db_session)):
    player = db.get(Player, player_id)
    if player is None or player.deleted_at is not None or player.merged_into_player_id is not None:
        raise HTTPException(404)
    return elo_db.player_elo(db, player_id)


@router.post("/admin/matches/{match_id}/void")
def void_match(match_id: int, admin: User = Depends(_admin_or_403),
               db: Session = Depends(db_session)):
    match = db.get(Match, match_id)
    if match is None:
        raise HTTPException(404)
    if match.status != "finished":
        raise MatchAPIError(409, "not_finished", "Unieważnić można tylko zakończony mecz.")
    elo_db.void_match(db, match, admin.id)
    db.commit()
    usage.bump(db, admin.id, "match_voided")
    return {"id": match.id, "status": match.status}
