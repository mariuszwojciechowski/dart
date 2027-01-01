#!/usr/bin/env bash
# Bootstrap darta na WSPÓLNEJ VM (Debian 12/13), obok fit, landingu krasnal.cc
# i Pikimocy. Idempotentny — można uruchamiać wielokrotnie. Uruchom na VM
# jako użytkownik z sudo:
#   curl -fsSL https://raw.githubusercontent.com/mariuszwojciechowski/dart/main/deploy/setup-vm.sh \
#     | sudo DART_DOMAIN=dart.krasnal.cc bash
# albo po sklonowaniu repo: sudo DART_DOMAIN=dart.krasnal.cc bash deploy/setup-vm.sh
#
# Niczego, co należy do sąsiadów, nie nadpisuje: Caddyfile tylko dopisuje
# (przez caddy-add-site.sh), Python uv ma własny katalog, journald i sudoers
# to osobne pliki dart.
#
# Parametry (zmienne środowiskowe):
#   DART_DOMAIN       (wymagane) publiczna nazwa hosta; Caddy wystawi na nią
#                     HTTPS (Let's Encrypt) i przekaże ruch do uvicorna.
#   DART_REPO_URL     repo do sklonowania; przy istniejącym checkoucie pusta
#                     wartość zostawia dotychczasowy origin.
#   DART_BRANCH       gałąź (domyślnie main).
#   DART_PYTHON       wersja Pythona dla venv (domyślnie 3.13; pyproject
#                     wymaga >=3.12, Debian 12 ma 3.11 → instalowana przez uv).
set -euo pipefail

DART_DOMAIN="${DART_DOMAIN:?Ustaw DART_DOMAIN=<publiczna nazwa hosta>}"
REPO_URL="${DART_REPO_URL:-}"   # pusty = istniejący origin, a przy świeżym klonie upstream
BRANCH="${DART_BRANCH:-main}"
PY_VERSION="${DART_PYTHON:-3.13}"
APP_DIR="/opt/dart"
DATA_DIR="/var/lib/dart"
ENV_FILE="/etc/dart/env"
APP_USER="dart"
APP_PORT=8323
# Pythony zarządzane przez uv leżą POZA /home (usługa ma ProtectHome=true).
# Własny katalog: /opt/uv-python należy do użytkownika innej aplikacji.
UV_PY_DIR="/opt/uv-python-dart"

need_sudo() { [ "$(id -u)" -eq 0 ] || exec sudo -E bash "$0" "$@"; }
need_sudo "$@"

export DEBIAN_FRONTEND=noninteractive

echo "== pakiety systemowe =="
apt-get update -qq
apt-get install -y -qq git curl ca-certificates build-essential \
  python3 python3-venv python3-dev unattended-upgrades caddy

echo "== automatyczne aktualizacje bezpieczeństwa =="
# Plik jest wspólny dla całej maszyny — piszemy go tylko, gdy go nie ma.
if [ ! -f /etc/apt/apt.conf.d/20auto-upgrades ]; then
  cat > /etc/apt/apt.conf.d/20auto-upgrades <<'CONF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
APT::Periodic::AutocleanInterval "7";
CONF
fi
systemctl enable --now unattended-upgrades >/dev/null 2>&1 || true

echo "== użytkownik $APP_USER =="
id -u "$APP_USER" >/dev/null 2>&1 || useradd --system --create-home --shell /bin/bash "$APP_USER"

echo "== katalogi =="
mkdir -p "$DATA_DIR" "$(dirname "$ENV_FILE")" "$UV_PY_DIR"
# chown tylko na własnych katalogach darta.
chown -R "$APP_USER:$APP_USER" "$DATA_DIR" "$UV_PY_DIR"
chmod 750 "$DATA_DIR"

echo "== kod (${REPO_URL:-istniejący origin}, $BRANCH) =="
if [ -d "$APP_DIR/.git" ]; then
  if [ -n "$REPO_URL" ]; then
    sudo -u "$APP_USER" git -C "$APP_DIR" remote set-url origin "$REPO_URL"
  fi
  REPO_URL="$(sudo -u "$APP_USER" git -C "$APP_DIR" remote get-url origin)"
  sudo -u "$APP_USER" git -C "$APP_DIR" fetch --quiet origin "$BRANCH"
  sudo -u "$APP_USER" git -C "$APP_DIR" checkout --quiet "$BRANCH"
  sudo -u "$APP_USER" git -C "$APP_DIR" pull --ff-only --quiet origin "$BRANCH"
else
  REPO_URL="${REPO_URL:-https://github.com/mariuszwojciechowski/dart.git}"
  git clone --quiet --branch "$BRANCH" "$REPO_URL" "$APP_DIR"
  chown -R "$APP_USER:$APP_USER" "$APP_DIR"
fi

echo "== Python $PY_VERSION (uv) + venv + zależności =="
# pyproject wymaga Pythona >= 3.12; systemowy może być starszy. uv pobiera
# wersję zarządzaną do $UV_PY_DIR i buduje z niej venv (--seed dodaje pip,
# którego używa deploy.sh). Venv wskazujący gdzie indziej jest przebudowywany.
sudo -u "$APP_USER" UV_PYTHON_INSTALL_DIR="$UV_PY_DIR" bash -c '
  set -e
  # Zaczynamy w katalogu aplikacji: sudo -u dziedziczy katalog bieżący wołającego
  # (np. jego $HOME), do którego dart nie ma wstępu — uv kończył wtedy błędem
  # "Permission denied" przy szukaniu uv.toml.
  cd "'"$APP_DIR"'"
  export PATH="$HOME/.local/bin:$PATH"
  command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh -s -- -q
  uv python install "'"$PY_VERSION"'" -q
  case "$(readlink -f .venv/bin/python 2>/dev/null || true)" in
    "'"$UV_PY_DIR"'"/*) .venv/bin/python -c "import sys; assert sys.version_info >= (3,12)" ;;
    *) rm -rf .venv; uv venv --seed --python "'"$PY_VERSION"'" .venv -q ;;
  esac
  .venv/bin/pip install -q --upgrade pip
  .venv/bin/pip install -q -e .
'

echo "== plik z sekretami =="
# Aplikacja czyta te zmienne od T06 (poza DART_DATA).
if [ ! -f "$ENV_FILE" ]; then
  SECRET="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
  USAGE_SALT="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
  cat > "$ENV_FILE" <<ENV
# Sekrety Dart Krasnal — poza repo. Po zmianie: systemctl restart dart
# Aplikacja czyta je od T06 (poza DART_DATA).
DART_SECRET_KEY=$SECRET
# Sól HMAC do pseudonimizacji statystyk użycia (/usage). STAŁA — zmiana zrywa
# ciągłość statystyk.
DART_USAGE_SALT=$USAGE_SALT
# Kod zaproszenia do rejestracji hasłem. Pusty = rejestracja hasłem wyłączona.
DART_INVITE_CODE=
DART_DATA=$DATA_DIR

# Publiczny adres i dozwolone hosty (Caddy terminuje TLS).
DART_PUBLIC_URL=https://$DART_DOMAIN
# localhost i 127.0.0.1: health check deploy.sh. Komentarze tylko w osobnych
# liniach — systemd nie usuwa komentarza z końca linii, trafiłby do wartości.
DART_ALLOWED_HOSTS=$DART_DOMAIN,localhost,127.0.0.1

# Logowanie: password | oidc | both. Dla Google uzupełnij CLIENT_ID/SECRET
# (redirect URI https://$DART_DOMAIN/auth/google/callback).
DART_AUTH=both
DART_ALLOWED_EMAILS=*
DART_MAX_USERS=20
DART_GOOGLE_CLIENT_ID=
DART_GOOGLE_CLIENT_SECRET=
ENV
  echo "   utworzono $ENV_FILE (wygenerowano SECRET_KEY i USAGE_SALT)"
else
  echo "   $ENV_FILE już istnieje — nie nadpisuję; dopisuję tylko brakujące klucze"
  for key in DART_USAGE_SALT DART_PUBLIC_URL DART_ALLOWED_HOSTS DART_AUTH \
             DART_ALLOWED_EMAILS DART_MAX_USERS \
             DART_GOOGLE_CLIENT_ID DART_GOOGLE_CLIENT_SECRET; do
    case $key in
      DART_AUTH) def=both ;;
      DART_ALLOWED_EMAILS) def='*' ;;
      DART_MAX_USERS) def=20 ;;
      *) def= ;;
    esac
    grep -q "^$key=" "$ENV_FILE" || { echo "$key=$def" >> "$ENV_FILE"; echo "   dopisano $key=$def — uzupełnij, jeśli trzeba"; }
  done
fi
chown root:"$APP_USER" "$ENV_FILE"
chmod 640 "$ENV_FILE"

echo "== Caddy: HTTPS dla $DART_DOMAIN → 127.0.0.1:$APP_PORT =="
# Caddyfile jest WSPÓLNY (krasnal.cc, fit, strava) — tylko dopisujemy blok
# przez helper, nigdy nie przekierowujemy zapisu do tego pliku.
[ -d /var/log/caddy ] || install -d -o caddy -g caddy /var/log/caddy
# Plik logu tworzymy jako caddy: utworzony wcześniej przez roota (przy
# walidacji) zablokowałby Caddy.
[ -e /var/log/caddy/dart-access.log ] || install -o caddy -g caddy -m 640 /dev/null /var/log/caddy/dart-access.log
bash "$APP_DIR/deploy/caddy-add-site.sh" "$DART_DOMAIN" "$APP_PORT"
systemctl enable --now caddy >/dev/null
systemctl reload caddy

echo "== retencja logów journald (30 dni, RODO) =="
if [ ! -f /etc/systemd/journald.conf.d/dart.conf ]; then
  mkdir -p /etc/systemd/journald.conf.d
  cat > /etc/systemd/journald.conf.d/dart.conf <<CONF
[Journal]
MaxRetentionSec=30day
CONF
  systemctl restart systemd-journald
fi

echo "== usługa systemd =="
cp "$APP_DIR/deploy/dart.service" /etc/systemd/system/dart.service
systemctl daemon-reload
systemctl enable dart >/dev/null
systemctl restart dart

echo "== pozwolenie na restart usługi z CI (bez pełnego sudo) =="
# Zły plik w /etc/sudoers.d psuje sudo na całej VM — najpierw walidacja.
SUDOERS_TMP="$(mktemp)"
trap 'rm -f "$SUDOERS_TMP"' EXIT
cat > "$SUDOERS_TMP" <<CONF
$APP_USER ALL=(root) NOPASSWD: /bin/systemctl restart dart, /bin/systemctl status dart
CONF
visudo -cf "$SUDOERS_TMP" >/dev/null
install -m 440 "$SUDOERS_TMP" /etc/sudoers.d/dart-deploy

echo "== health check =="
ok=0
for i in $(seq 1 20); do
  if curl -fsS -o /dev/null "http://127.0.0.1:$APP_PORT/"; then ok=1; break; fi
  sleep 1
done
if [ "$ok" = 1 ]; then echo "   OK — aplikacja odpowiada na porcie $APP_PORT"
else echo "   UWAGA: brak odpowiedzi w 20 s — sudo journalctl -u dart -n 50" >&2; fi

echo
echo "GOTOWE. Pozostało ręcznie:"
echo "  1. Klucz publiczny deployu do /home/$APP_USER/.ssh/authorized_keys (deploy/README.md)"
echo "  2. Sprawdź, że fit, krasnal.cc i Pikimocy dalej działają"
echo "  3. Po T06: logowanie Google albo kod zaproszenia (DART_INVITE_CODE) w $ENV_FILE"
echo
systemctl --no-pager status dart | head -5
