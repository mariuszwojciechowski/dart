import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .config import (ALLOWED_HOSTS, DEBUG, DEV_SECRET_KEY, MAX_AVATAR_BYTES, SECRET_KEY,
                     USAGE_SALT,
                     SESSION_MAX_AGE_S, ensure_dirs)
from .db import get_session, init_db
from .deps import STATIC_DIR
from .middleware import BodyLimitMiddleware, SameOriginMiddleware, SecurityHeadersMiddleware
from .routers import auth as auth_router
from .routers import home, nick, oidc, players_api, privacy, pwa, usage as usage_router
from .routers import account_api, admin_players_api, elo_api, matches_api, sets_api, stats_api, trainings_api
from .services import sets, trainings
from .services.usage import purge_old


def install_hardening(app: FastAPI, *, debug: bool, allowed_hosts: list[str],
                      avatar_limit: int = MAX_AVATAR_BYTES) -> None:
    """Middleware utwardzające (app/middleware.py). Osobna funkcja, żeby testy
    mogły zbudować małą aplikację z tą samą konfiguracją. `add_middleware`
    owija od zewnątrz: ostatni dodany działa pierwszy."""
    app.add_middleware(BodyLimitMiddleware, limit=avatar_limit,
                       paths=("/api/players/me/avatar",))
    app.add_middleware(SameOriginMiddleware)
    app.add_middleware(SecurityHeadersMiddleware, hsts=not debug)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)


def check_secrets(*, debug: bool, secret_key: str) -> None:
    """Lepiej, żeby proces nie wstał, niż żeby na produkcji podpisywał sesję
    domyślnym sekretem z publicznego repo."""
    if not debug and secret_key == DEV_SECRET_KEY:
        raise RuntimeError("Produkcja wymaga DART_SECRET_KEY (nie domyślnego) "
                           "w /etc/dart/env.")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    check_secrets(debug=DEBUG, secret_key=SECRET_KEY)
    ensure_dirs()
    init_db()
    if not DEBUG and not USAGE_SALT:
        logging.getLogger(__name__).warning("DART_USAGE_SALT nie jest ustawiony")
    db = get_session()
    try:
        purge_old(db)
        sets.ensure_default_sets(db)
        db.commit()
        trainings.reannotate_all(db)          # T17.4: popraw lotki X01 zapisane przed poprawką
        db.commit()
    finally:
        db.close()
    yield


# Bez /docs, /redoc i /openapi.json: dokumentacja API nie jest publiczna.
app = FastAPI(title="Dart Krasnal", docs_url=None, redoc_url=None, openapi_url=None,
              lifespan=lifespan)
# Sesja PRZED utwardzeniem: middleware dodany później działa wcześniej, więc
# filtr Host i CSRF odrzucają żądanie, zanim w ogóle dotknie ciasteczka.
app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    https_only=not DEBUG,   # lokalny dev po http potrzebuje https_only=False
    same_site="lax",
    max_age=SESSION_MAX_AGE_S,
)
install_hardening(app, debug=DEBUG, allowed_hosts=ALLOWED_HOSTS)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.include_router(home.router)
app.include_router(privacy.router)
app.include_router(auth_router.router)
app.include_router(oidc.router)
app.include_router(nick.router)
app.include_router(pwa.router)
app.include_router(players_api.router)
app.include_router(admin_players_api.router)
app.include_router(account_api.router)
app.include_router(admin_players_api.merges_router)
app.include_router(sets_api.router)
app.include_router(matches_api.router)
app.include_router(elo_api.router)
app.include_router(stats_api.router)
app.include_router(trainings_api.router)
app.include_router(usage_router.router)


@app.exception_handler(players_api.PlayerAPIError)
async def _player_api_error(_request: Request, exc: players_api.PlayerAPIError):
    return JSONResponse(status_code=exc.status_code,
                        content={"error": exc.error, "message": exc.message})


@app.exception_handler(sets_api.SetsAPIError)
async def _sets_api_error(_request: Request, exc: sets_api.SetsAPIError):
    return JSONResponse(status_code=exc.status_code,
                        content={"error": exc.code, "message": exc.message})


@app.exception_handler(trainings_api.TrainingAPIError)
async def _trainings_api_error(_request: Request, exc: trainings_api.TrainingAPIError):
    content = {"error": exc.code, "message": exc.message}
    if exc.expected is not None:
        content["expected"] = exc.expected
    return JSONResponse(status_code=exc.status_code, content=content)


@app.exception_handler(matches_api.MatchAPIError)
async def _matches_api_error(_request: Request, exc: matches_api.MatchAPIError):
    content = {"error": exc.code, "message": exc.message}
    if exc.expected is not None:
        content["expected"] = exc.expected
    return JSONResponse(status_code=exc.status_code, content=content)


# 401 z current_user na stronie HTML → redirect na /login (przeglądarka).
# Pierwszy użytkownik wybiera nick na /nick; od T07 kolejne strony i /api/*.
# Endpointy JSON /api/* zostają przy 401 (fetch w aplikacji sam to obsłuży).
@app.exception_handler(HTTPException)
async def _redirect_html_on_401(request: Request, exc: HTTPException):
    from fastapi.exception_handlers import http_exception_handler
    if exc.status_code == 401 and "text/html" in request.headers.get("accept", ""):
        return RedirectResponse("/login", status_code=303)
    return await http_exception_handler(request, exc)
