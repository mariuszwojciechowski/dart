import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Wersja aplikacji (X.Y.Z) — jedyne źródło prawdy: plik VERSION w korzeniu
# repo. Zasady podbijania: VERSIONING.md.
APP_VERSION = (BASE_DIR / "VERSION").read_text().strip()


def _load_dotenv() -> None:
    """Wczytuje BASE_DIR/.env do środowiska (bez nadpisywania istniejących zmiennych).
    Plik .env jest w .gitignore — to lokalne miejsce na sekrety (klucze API)."""
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv()

# Dane runtime (od T06: baza SQLite) — katalog w .gitignore; na VM /var/lib/dart.
DATA_DIR = Path(os.getenv("DART_DATA", BASE_DIR / "data"))
# Tryb dev (localhost po http): od T04 bez HSTS, od T06 ciasteczko bez HTTPS.
# W produkcji wyłączony.
DEBUG = os.getenv("DART_DEBUG", "").lower() in ("1", "true", "yes")
