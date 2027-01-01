from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from ..config import APP_VERSION
from ..deps import templates

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
def home(request: Request):
    # Do T06 strona jest publiczna; T06 dopina logowanie (bez sesji → 303 na /login).
    return templates.TemplateResponse(request, "soon.html", {"app_version": APP_VERSION})
