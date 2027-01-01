"""Wspólne obiekty warstwy webowej: szablony i katalog plików statycznych.

Importuje FastAPI — serwisy (`app/services/`) i silniki gier (`app/games/`)
nie mogą z niego nic brać (jak w fit)."""
from pathlib import Path

from fastapi.templating import Jinja2Templates

STATIC_DIR = Path(__file__).parent / "static"
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
