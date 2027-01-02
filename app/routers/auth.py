"""Logowanie, rejestracja i wylogowanie (wzór: bilans-kcal `routers/auth.py`,
bez resetu hasła i zgody LLM).

Rejestracja hasłem tworzy naraz konto (`User`) i gracza (`Player`) z nickiem —
w jednej transakcji: nie ma konta bez gracza, jeśli nick jest zajęty."""
import re
import secrets
import unicodedata

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import auth
from ..config import AUTH_MODE, INVITE_CODE, PRIVACY_VERSION
from ..db import db_session
from ..deps import templates
from ..models import User
from ..services import players, usage

router = APIRouter()

# Kreski, które telefony wstawiają zamiast łącznika (iPhone: półpauza, pauza).
_DASHES = re.compile("[\u2010-\u2015\u2212]")


def _invite_key(value: str) -> bytes:
    """Kod zaproszenia do porównania: NFKC, każda kreska jako „-", bez spacji,
    bez wielkości liter; bajty, bo compare_digest nie przyjmuje napisów spoza ASCII."""
    value = _DASHES.sub("-", unicodedata.normalize("NFKC", value))
    return "".join(value.split()).casefold().encode()


def _invite_matches(given: str) -> bool:
    return secrets.compare_digest(_invite_key(given), _invite_key(INVITE_CODE))


NICK_ERRORS = {
    "nick_length": f"Nick musi mieć od {players.NICK_MIN} do {players.NICK_MAX} znaków.",
    "nick_chars": ("Nick może zawierać litery alfabetu łacińskiego (także polskie), "
                   "cyfry, spację, kropkę, myślnik i podkreślnik."),
    "nick_taken": "Ten nick jest już zajęty — wybierz inny.",
    "privacy": "Zaakceptuj informację o prywatności, żeby założyć konto.",
}
LOGIN_ERRORS = {
    "bad": "Nieprawidłowy e-mail lub hasło.",
    "locked": (f"Za dużo nieudanych prób. Odczekaj "
               f"{auth.LOCKOUT_S // 60} minut i spróbuj ponownie."),
    "google": "Logowanie przez Google nie powiodło się. Spróbuj ponownie.",
}
REGISTER_ERRORS = {
    "invite": "Nieprawidłowy kod zaproszenia.",
    "mismatch": "Hasła nie są identyczne.",
    "short": f"Hasło musi mieć co najmniej {auth.MIN_PASSWORD_LEN} znaków.",
    "long": "Hasło jest za długie (maks. 72 bajty).",
    "taken": "Konto z tym adresem już istnieje.",
    "locked": (f"Za dużo nieprawidłowych kodów zaproszenia. Odczekaj "
               f"{auth.INVITE_LOCKOUT_S // 60} minut i spróbuj ponownie."),
    **NICK_ERRORS,
}


def auth_page(request: Request, template: str, errors: dict, error: str | None,
              extra: dict | None = None, status_code: int = 200) -> HTMLResponse:
    return templates.TemplateResponse(
        request, template,
        {"error": errors.get(error) if error else None, "auth_mode": AUTH_MODE,
         **(extra or {})},
        status_code=status_code,
    )


def _password_routes_enabled() -> None:
    """W trybie `oidc` hasła nie ma: formularze POST /login i /register → 404,
    jakby ich nie było (nie 403 — nie ma po co ogłaszać, że istnieją)."""
    if AUTH_MODE == "oidc":
        raise HTTPException(404)


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, error: str | None = None):
    return auth_page(request, "login.html", LOGIN_ERRORS, error)


@router.post("/login")
def login_submit(request: Request, email: str = Form(...), password: str = Form(...),
                 db: Session = Depends(db_session)):
    _password_routes_enabled()
    email = email.strip().lower()
    if auth.is_locked_out(email):
        return RedirectResponse("/login?error=locked", status_code=303)
    user = db.scalar(select(User).where(User.email == email))
    # Konto bez hasła (założone przez Google) nigdy nie wchodzi hasłem.
    if (user is None or user.password_hash is None
            or not auth.verify_password(password, user.password_hash)):
        auth.note_failed_login(email)
        return RedirectResponse("/login?error=bad", status_code=303)
    auth.reset_failed_login(email)
    usage.bump(db, user.id, "login")
    auth.login_user(request, user)
    return RedirectResponse("/", status_code=303)


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request, error: str | None = None):
    _password_routes_enabled()
    if not INVITE_CODE:
        raise HTTPException(503, "Rejestracja jest wyłączona.")
    return auth_page(request, "register.html", REGISTER_ERRORS, error,
                     {"nick_min": players.NICK_MIN, "nick_max": players.NICK_MAX})


@router.post("/register")
def register_submit(request: Request, email: str = Form(...), nick: str = Form(...),
                    password: str = Form(...), password2: str = Form(...),
                    invite_code: str = Form(...), privacy: bool = Form(False),
                    db: Session = Depends(db_session)):
    _password_routes_enabled()
    if not INVITE_CODE:
        raise HTTPException(503, "Rejestracja jest wyłączona.")
    ip = auth.client_ip(request)
    if auth.invite_is_locked(ip):
        return RedirectResponse("/register?error=locked", status_code=303)
    if not _invite_matches(invite_code):
        auth.note_failed_invite(ip)
        return RedirectResponse("/register?error=invite", status_code=303)
    auth.reset_failed_invite(ip)
    problem = (auth.password_problem(password, password2)
               or players.nick_problem(nick)
               or (None if privacy else "privacy"))
    if problem:
        return RedirectResponse(f"/register?error={problem}", status_code=303)
    email = email.strip().lower()
    if db.scalar(select(User).where(User.email == email)) is not None:
        return RedirectResponse("/register?error=taken", status_code=303)
    user = User(email=email, password_hash=auth.hash_password(password),
                privacy_version=PRIVACY_VERSION)
    db.add(user)
    db.flush()                                   # user.id dla gracza
    try:
        players.create_player(db, nick, user_id=user.id, created_by_user_id=user.id)
    except players.NickTaken:
        db.rollback()                            # bez gracza nie ma też konta
        return RedirectResponse("/register?error=nick_taken", status_code=303)
    db.commit()
    usage.bump(db, user.id, "register")
    auth.login_user(request, user)
    return RedirectResponse("/", status_code=303)


@router.post("/logout")
def logout_submit(request: Request):
    auth.logout_user(request)
    return RedirectResponse("/login", status_code=303)
