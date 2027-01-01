#!/usr/bin/env bash
# Ikony PWA z app/static/logo.svg — headless Chrome (macOS), bez zależności Pythona.
#   bash design/make-icons.sh            (z katalogu repo)
# Wynik: app/static/icons/*.png. Uruchamiasz ręcznie po zmianie logo; PNG idą do repo.
set -euo pipefail
CHROME="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
REPO="$(cd "$(dirname "$0")/.." && pwd)"
LOGO="$REPO/app/static/logo.svg"
OUT="$REPO/app/static/icons"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$OUT"

# render ROZMIAR TŁO SKALA_PROCENT PLIK — logo wyśrodkowane, SKALA% boku
render() {
  local size=$1 bg=$2 pct=$3 out=$4
  cat > "$TMP/page.html" <<HTML
<!doctype html><html><head><style>
html,body{margin:0;background:transparent;overflow:hidden}
body>div{position:relative;width:${size}px;height:${size}px;background:${bg}}
img{position:absolute;left:50%;top:50%;width:${pct}%;height:${pct}%;transform:translate(-50%,-50%)}
</style></head><body><div><img src="file://$LOGO"></div></body></html>
HTML
  "$CHROME" --headless=new --disable-gpu --hide-scrollbars \
    --default-background-color=00000000 --window-size="$size,$size" \
    --screenshot="$OUT/$out" "file://$TMP/page.html" >/dev/null 2>&1
  echo "  $out"
}

render 32  transparent 100 favicon-32.png
render 180 '#141414'   92  apple-touch-icon.png   # iOS: bez przezroczystości
render 192 transparent 100 icon-192.png
render 512 transparent 100 icon-512.png
render 512 '#141414'   78  icon-maskable-512.png  # Android przycina do koła: logo w strefie bezpiecznej
