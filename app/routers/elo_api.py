"""Ranking ELO, ELO gracza i unieważnienie meczu przez admina (T16b)."""
import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import auth, deps
from ..db import db_session
from ..models import Match, MatchPlayer, Player, User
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


@router.get("/admin/matches")
def admin_matches(admin: User = Depends(_admin_or_403), db: Session = Depends(db_session)):
    """20 ostatnich zakończonych meczów do unieważniania w panelu admina (T24.3)."""
    rows = db.scalars(select(Match).where(Match.status == "finished")
                      .order_by(Match.finished_at.desc(), Match.id.desc()).limit(20)).all()
    out = []
    for match in rows:
        seated = db.scalars(select(MatchPlayer).where(MatchPlayer.match_id == match.id)
                            .order_by(MatchPlayer.seat)).all()
        nicks = {item.player_id: db.get(Player, item.player_id).nick for item in seated}
        out.append({"id": match.id,
                    "finished_at": match.finished_at.isoformat() if match.finished_at else None,
                    "start_score": json.loads(match.rules)["start_score"],
                    "players": [nicks[item.player_id] for item in seated],
                    "winner_nick": nicks.get(match.winner_player_id)})
    usage.bump(db, admin.id, "admin_matches_viewed")
    return out
