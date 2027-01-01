"""Nota prywatności — publiczna, także bez logowania (link ze strony
logowania i rejestracji)."""
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from ..config import PRIVACY_VERSION
from ..deps import templates

router = APIRouter()


@router.get("/prywatnosc", response_class=HTMLResponse)
def privacy_page(request: Request):
    return templates.TemplateResponse(
        request, "privacy.html", {"privacy_version": PRIVACY_VERSION})
