from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from .. import auth
from .. import deps
from ..config import APP_VERSION
from ..db import db_session
from ..deps import templates
from ..services import players, usage

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(db_session)):
    # Sesję sprawdzamy tu, a nie przez Depends(auth.current_user): handler 401
    # przekierowuje tylko przeglądarki (Accept: text/html), a health check
    # deploy.sh (`curl -f` bez Accept) potrzebuje 303, nie 401.
    user = auth.user_from_session(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    player = players.player_of_user(db, user.id)
    if player is None:                  # konto Google bez nicku
        return RedirectResponse("/nick", status_code=303)
    usage.bump(db, user.id, "app_open")
    return templates.TemplateResponse(
        request, "app.html", {"app_version": APP_VERSION, "nick": player.nick,
                                 "is_admin": user.email == deps.ADMIN_EMAIL,
                                 "initials": players.initials(player.nick)})
