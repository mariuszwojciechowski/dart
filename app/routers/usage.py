from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import auth
from ..config import ADMIN_EMAIL
from ..db import db_session
from ..deps import templates
from ..models import UsageDaily, User
from ..services import usage

router = APIRouter()


class TabEvent(BaseModel):
    tab: str


@router.post("/api/usage/tab", status_code=204)
def tab_event(payload: TabEvent, user: User = Depends(auth.current_user), db: Session = Depends(db_session)):
    event = f"tab_{payload.tab}"
    if event not in usage.EVENTS or not payload.tab:
        raise HTTPException(400, "Nieznana zakładka.")
    usage.bump(db, user.id, event)
    return Response(status_code=204)


@router.get("/usage", response_class=HTMLResponse)
def usage_page(request: Request, user: User = Depends(auth.current_user), db: Session = Depends(db_session)):
    if user.email != ADMIN_EMAIL:
        raise HTTPException(404)
    rows = db.scalars(select(UsageDaily).order_by(UsageDaily.date.desc(), UsageDaily.event)).all()
    return templates.TemplateResponse(request, "usage.html", {"rows": rows})
