from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import auth
from ..db import db_session
from ..deps import require_admin, templates
from ..models import User
from ..services import usage

router = APIRouter()


class TabEvent(BaseModel):
    tab: str


@router.post("/api/usage/tab", status_code=204)
def tab_event(payload: TabEvent, user: User = Depends(auth.current_user),
              db: Session = Depends(db_session)):
    event = f"tab_{payload.tab}"
    if event not in usage.EVENTS:
        raise HTTPException(400, "Nieznana zakładka.")
    usage.bump(db, user.id, event)
    return Response(status_code=204)


@router.get("/usage", response_class=HTMLResponse)
def usage_page(request: Request, _admin: User = Depends(require_admin),
               db: Session = Depends(db_session)):
    return templates.TemplateResponse(request, "usage.html", {
        "days": usage.daily_summary(db, days=30),
        "active_7": usage.active_users(db, days=7),
        "active_30": usage.active_users(db, days=30),
    })
