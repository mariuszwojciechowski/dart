"""Wspólne obiekty warstwy webowej: szablony i katalog plików statycznych.

Importuje FastAPI — serwisy (`app/services/`) i silniki gier (`app/games/`)
nie mogą z niego nic brać (jak w fit)."""
from pathlib import Path

from fastapi import Depends, HTTPException
from fastapi.templating import Jinja2Templates

from . import auth
from .config import ADMIN_EMAIL
from .models import User

STATIC_DIR = Path(__file__).parent / "static"
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


def require_admin(user: User = Depends(auth.current_user)) -> User:
    """Nie-admin dostaje 404, niezalogowany 401 jak na pozostałych trasach."""
    if user.email != ADMIN_EMAIL:
        raise HTTPException(404)
    return user
