from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .config import ALLOWED_HOSTS, DEBUG, MAX_AVATAR_BYTES
from .deps import STATIC_DIR
from .middleware import BodyLimitMiddleware, SameOriginMiddleware, SecurityHeadersMiddleware
from .routers import home, privacy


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


# Bez /docs, /redoc i /openapi.json: dokumentacja API nie jest publiczna.
app = FastAPI(title="Dart Krasnal", docs_url=None, redoc_url=None, openapi_url=None)
install_hardening(app, debug=DEBUG, allowed_hosts=ALLOWED_HOSTS)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.include_router(home.router)
app.include_router(privacy.router)
