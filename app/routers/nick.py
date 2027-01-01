"""„Wybierz nick" — pierwszy ekran po logowaniu Google.

Konto Google powstaje bez gracza (Google nie zna nicku). Dopóki go nie ma,
strona główna przekierowuje tutaj. Rejestracja hasłem tu nie trafia: wybiera
nick w formularzu rejestracji."""
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from .. import auth
from ..config import PRIVACY_VERSION
from ..db import db_session
from ..models import User
from ..services import players, usage
from .auth import NICK_ERRORS, auth_page

router = APIRouter()


@router.get("/nick", response_class=HTMLResponse)
def nick_page(request: Request, error: str | None = None,
              user: User = Depends(auth.current_user),
              db: Session = Depends(db_session)):
    if players.player_of_user(db, user.id) is not None:
        return RedirectResponse("/", status_code=303)
    return auth_page(request, "nick.html", NICK_ERRORS, error,
                     {"nick_min": players.NICK_MIN, "nick_max": players.NICK_MAX})


@router.post("/nick")
def nick_submit(nick: str = Form(...), privacy: bool = Form(False),
                user: User = Depends(auth.current_user),
                db: Session = Depends(db_session)):
    if players.player_of_user(db, user.id) is not None:
        return RedirectResponse("/", status_code=303)
    problem = players.nick_problem(nick) or (None if privacy else "privacy")
    if problem:
        return RedirectResponse(f"/nick?error={problem}", status_code=303)
    try:
        players.create_player(db, nick, user_id=user.id, created_by_user_id=user.id)
    except players.NickTaken:
        return RedirectResponse("/nick?error=nick_taken", status_code=303)
    user.privacy_version = PRIVACY_VERSION
    db.commit()
    usage.bump(db, user.id, "nick_chosen")
    return RedirectResponse("/", status_code=303)
