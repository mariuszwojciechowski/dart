from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .deps import STATIC_DIR
from .routers import home

# Bez /docs, /redoc i /openapi.json: dokumentacja API nie jest publiczna.
app = FastAPI(title="Dart Krasnal", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.include_router(home.router)
