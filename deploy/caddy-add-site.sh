#!/usr/bin/env bash
# Dopisuje blok witryny do WSPÓLNEGO Caddyfile (na tej VM są też krasnal.cc,
# fit.krasnal.cc i strava.krasnal.cc) — nigdy nie nadpisuje innych bloków.
#
#   caddy-add-site.sh DOMENA PORT [CADDYFILE]    (domyślnie /etc/caddy/Caddyfile)
#
# Blok już jest → nic nie robi. Inaczej: kopia + nowy blok do pliku
# tymczasowego obok, `caddy validate` na kopii, kopia zapasowa
# CADDYFILE.bak-dart i dopiero wtedy podmiana. Nieudana walidacja = plik bez
# zmian. Przeładowanie Caddy robi wywołujący (setup-vm.sh).
# SKIP_CADDY_VALIDATE=1 pomija walidację — tylko testy (brak caddy na laptopie/CI).
set -euo pipefail

DOMAIN="${1:?Użycie: caddy-add-site.sh DOMENA PORT [CADDYFILE]}"
PORT="${2:?Użycie: caddy-add-site.sh DOMENA PORT [CADDYFILE]}"
CADDYFILE="${3:-/etc/caddy/Caddyfile}"
DIR="$(dirname "$CADDYFILE")"

re_domain="$(printf '%s' "$DOMAIN" | sed 's/\./\\./g')"
if [ -f "$CADDYFILE" ] && grep -Eq "^[[:space:]]*${re_domain}[[:space:]]*\{" "$CADDYFILE"; then
  echo "   blok $DOMAIN już jest w $CADDYFILE — nic nie zmieniam"
  exit 0
fi

# Plik tymczasowy w tym samym katalogu: walidacja widzi te same ścieżki względne.
TMP="$(mktemp "$DIR/Caddyfile.dart.XXXXXX")"
trap 'rm -f "$TMP"' EXIT
if [ -f "$CADDYFILE" ]; then
  cat "$CADDYFILE" > "$TMP"
  # domknij ostatnią linię i zostaw jedną pustą przed nowym blokiem
  [ -s "$TMP" ] && [ -n "$(tail -c1 "$TMP")" ] && printf '\n' >> "$TMP"
  printf '\n' >> "$TMP"
fi
# Nagłówki jak w bloku fit; log dostępowy z IP trzymany 30 dni (720h).
cat >> "$TMP" <<CADDY
$DOMAIN {
	encode gzip
	header {
		-Server
		Strict-Transport-Security "max-age=31536000; includeSubDomains"
		X-Content-Type-Options nosniff
		Referrer-Policy strict-origin-when-cross-origin
	}
	log {
		output file /var/log/caddy/dart-access.log {
			roll_size 10mb
			roll_keep 3
			roll_keep_for 720h
		}
		format json
	}
	reverse_proxy 127.0.0.1:$PORT
}
CADDY

if [ "${SKIP_CADDY_VALIDATE:-0}" != "1" ]; then
  caddy validate --config "$TMP" --adapter caddyfile >/dev/null \
    || { echo "BŁĄD: caddy validate odrzucił konfigurację — $CADDYFILE bez zmian" >&2; exit 1; }
fi
[ -f "$CADDYFILE" ] && cp -p "$CADDYFILE" "$CADDYFILE.bak-dart"
cp "$TMP" "$CADDYFILE"    # cp na istniejący plik zachowuje jego właściciela i prawa
echo "   dopisano blok $DOMAIN → 127.0.0.1:$PORT (kopia: $CADDYFILE.bak-dart)"
