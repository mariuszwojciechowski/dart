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


# Nagłówek Host, jaki akceptujemy (TrustedHostMiddleware) — lista po przecinku.
# Nieustawione = "*" (dev i testy). Produkcja: /etc/dart/env.
# Wszystko od „#" odcinamy: systemd nie usuwa komentarza z końca linii pliku env,
# a setup-vm.sh do 0.1.x pisał `…,127.0.0.1   # localhost: health check`.
ALLOWED_HOSTS = [
    h.strip() for h in os.getenv("DART_ALLOWED_HOSTS", "*").split("#", 1)[0].split(",")
    if h.strip()
] or ["*"]
# Limit wysyłanego awatara (karta T10) — middleware odrzuca po Content-Length.
MAX_AVATAR_BYTES = 2 * 1024 * 1024


# Wersja noty /prywatnosc = data wdrożenia jej treści (RRRR-MM-DD). Zmieniaj
# tylko przy istotnej zmianie: nowe dane, nowy odbiorca, nowy cel. Zdjęcie
# znacznika „(wkrótce)" z funkcji, która właśnie weszła, nie zmienia wersji.
PRIVACY_VERSION = os.getenv("DART_PRIVACY_VERSION", "2027-01-01")

# ── Konta (T06) ──────────────────────────────────────────────────────────────
DB_PATH = DATA_DIR / "dart.db"

# Sesja logowania (podpisane ciasteczko). W produkcji MUSI być własny
# DART_SECRET_KEY — start aplikacji odmawia pracy z domyślnym (main.py).
DEV_SECRET_KEY = "dev-insecure-secret-change-me"
SECRET_KEY = os.getenv("DART_SECRET_KEY") or DEV_SECRET_KEY
# Ciasteczko sesji: 14 dni, potem ponowne logowanie.
SESSION_MAX_AGE_S = 14 * 24 * 3600
# Wspólny kod zaproszenia do rejestracji hasłem. Pusty = rejestracja hasłem wyłączona.
INVITE_CODE = os.getenv("DART_INVITE_CODE", "").strip()
# Publiczny adres aplikacji (bez końcowego „/") — adres zwrotny logowania Google.
PUBLIC_URL = (os.getenv("DART_PUBLIC_URL") or "https://dart.krasnal.cc").rstrip("/")

# Logowanie: password (e-mail + hasło) | oidc (tylko Google) | both.
# Allowlista e-maili Google (małe litery, po przecinku); * = otwarta rejestracja.
AUTH_MODE = os.getenv("DART_AUTH", "password").strip().lower() or "password"
GOOGLE_CLIENT_ID = os.getenv("DART_GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.getenv("DART_GOOGLE_CLIENT_SECRET")
ALLOWED_EMAILS = frozenset(e.strip().lower() for e in os.getenv("DART_ALLOWED_EMAILS", "").split(",") if e.strip())
ALLOW_ANY_EMAIL = "*" in ALLOWED_EMAILS
MAX_USERS = int(os.getenv("DART_MAX_USERS") or "20")

# ── Statystyki użycia (T08) ──────────────────────────────────────────────────
# Sól pseudonimów /usage (HMAC numeru konta). Generuje ją setup-vm.sh; zmiana
# = nowe pseudonimy (stare liczniki przestają się łączyć z nowymi).
USAGE_SALT = os.getenv("DART_USAGE_SALT", "")
# Admin (/usage) = konto z tym e-mailem. Na produkcji: adres, którym właściciel
# faktycznie się loguje (deploy/README.md).
ADMIN_EMAIL = (os.getenv("DART_ADMIN_EMAIL") or "krasnal@krasnal.cc").strip().lower()


def ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":
        DATA_DIR.chmod(0o700)
