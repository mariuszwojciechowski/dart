# Wdrożenie Dart Krasnal (wspólna VM + GitHub Actions)

Docelowo: `dart.krasnal.cc` → Caddy (HTTPS) → uvicorn na `127.0.0.1:8323`.
Deploy uruchamia się automatycznie po pushu na `main` (testy → SSH →
`deploy.sh`). VM jest **wspólna** z `fit.krasnal.cc` (port 8321), Pikimocy
(8322), `krasnal.cc` i `strava.krasnal.cc`.

## 1. Rozkład na maszynie

| Ścieżka / nazwa | Co to |
|---|---|
| użytkownik `dart` | systemowy, właściciel kodu i danych |
| `/opt/dart` | kod (klon repo) |
| `/var/lib/dart` | **dane** (od T06 baza SQLite, WAL); poza repo, `git reset --hard` ich nie rusza |
| `/etc/dart/env` | sekrety (`root:dart`, `640`) — poza repo |
| `/opt/uv-python-dart` | własny Python uv (fit ma `/opt/uv-python`) |
| `dart.service` | usługa systemd, port **8323** (tylko loopback) |
| `/etc/caddy/Caddyfile` | wspólny; dart tylko dopisuje swój blok |
| `/var/log/caddy/dart-access.log` | log dostępowy, 30 dni |
| `/etc/sudoers.d/dart-deploy` | restart i status `dart` bez hasła |

## 2. Pierwsze uruchomienie

Kroki ręczne, w tej kolejności:

1. **Zasoby VM.** Na VM: `free -m`, `df -h`, `sudo ss -ltnp`. Wolne ≥ 200 MB
   RAM, port 8323 wolny. VM jest **bez swapu** (decyzja właściciela
   2027-01-01).
2. **DNS.** Cloudflare: rekord A `dart` → IP VM, **ten sam tryb proxy co
   `fit` i `strava`**. Sprawdzenie: `dig +short dart.krasnal.cc` zwraca IP
   (przed krokiem 5 — bez DNS Caddy nie wyrobi certyfikatu).
3. **Klucz deployu i sekrety.** Na laptopie:
   ```bash
   ssh-keygen -t ed25519 -f ~/.ssh/dart-deploy -N "" -C "github-actions-dart"
   ```
   W repo `dart` → Settings → Secrets → Actions: `DEPLOY_HOST` (to samo IP co
   fit), `DEPLOY_USER` = `dart`, `DEPLOY_SSH_KEY` = cały plik
   `~/.ssh/dart-deploy`.
4. **Push na `main`** był już w T02: job `test` zielony, `deploy` czerwony —
   **oczekiwane** (VM nie ma jeszcze `/opt/dart`).
5. **Bootstrap VM.** Na VM:
   ```bash
   curl -fsSL https://raw.githubusercontent.com/mariuszwojciechowski/dart/main/deploy/setup-vm.sh | sudo DART_DOMAIN=dart.krasnal.cc bash
   ```
   Sprawdzenie: skrypt kończy się „GOTOWE", `systemctl status dart` jest aktywny.
6. **Klucz publiczny** (`cat ~/.ssh/dart-deploy.pub` na laptopie) na VM:
   ```bash
   sudo install -d -m 700 -o dart -g dart /home/dart/.ssh
   echo 'WKLEJ_TU_LINIĘ_Z_dart-deploy.pub' | sudo tee -a /home/dart/.ssh/authorized_keys >/dev/null
   sudo chown dart:dart /home/dart/.ssh/authorized_keys && sudo chmod 600 /home/dart/.ssh/authorized_keys
   ```
7. **Ponowny deploy.** GitHub → Actions → ostatni przebieg → „Re-run failed
   jobs" → `deploy` zielony.
8. **Sprawdzenie wszystkich stron** (obowiązkowe — `setup-vm.sh` dotknął
   wspólnego Caddyfile):
   ```bash
   for u in https://dart.krasnal.cc https://fit.krasnal.cc/login https://krasnal.cc https://strava.krasnal.cc; do
     printf '%s ' "$u"; curl -s -o /dev/null -w '%{http_code}\n' "$u"; done
   ```
   Każdy 2xx albo 3xx.
9. Dalej: karta T03 (karta na `krasnal.cc`).

## 3. Gdy coś się zepsuło

- Przywrócenie Caddyfile:
  `sudo cp /etc/caddy/Caddyfile.bak-dart /etc/caddy/Caddyfile && sudo systemctl reload caddy`
- Zatrzymanie darta: `sudo systemctl stop dart`
- Logi: `sudo journalctl -u dart -n 50`
- Brak pamięci (VM jest bez swapu):
  `sudo journalctl -k | grep -iE 'out of memory|killed process'` pokazuje,
  który proces zabił OOM killer; wtedy wracamy do pytania o swap.

## 4. Codzienne użycie

- Deploy = push na `main` (albo Actions → Run workflow).
- Logi: `sudo journalctl -u dart -f`; log dostępowy:
  `sudo tail -f /var/log/caddy/dart-access.log`.
- Kopia danych: `sudo tar czf ~/dart-backup.tar.gz /var/lib/dart` (cały
  katalog — baza w trybie WAL).
- Zmiana `deploy/dart.service` nie wchodzi deployem:
  `sudo cp /opt/dart/deploy/dart.service /etc/systemd/system/ && sudo systemctl daemon-reload && sudo systemctl restart dart`
- Pamięć: `free -m` (na VM są trzy aplikacje).

## 5. Logowanie Google (po T06)

- W kliencie OAuth dopisz redirect URI
  `https://dart.krasnal.cc/auth/google/callback`.
- Sekret `dart-oauth` w Secret Manager (dwie linie `DART_GOOGLE_CLIENT_ID=…`
  i `DART_GOOGLE_CLIENT_SECRET=…`) **z rolą
  `roles/secretmanager.secretAccessor` dla konta usługi VM na tym sekrecie**
  — uprawnienie jest per sekret, fit ma je tylko do swojego (w bilans-kcal:
  `deploy/terraform/main.tf`, zasoby `oauth` i `oauth_vm_accessor` — dopisz
  odpowiedniki albo `gcloud secrets add-iam-policy-binding`).
- Na VM:
  ```bash
  sudo install -o root -g root -m 0755 /opt/dart/deploy/load-oauth-secret.sh /usr/local/sbin/load-oauth-secret-dart
  sudo /usr/local/sbin/load-oauth-secret-dart
  ```
- Allowlista w metadanych `dart-allowed-emails` (domyślnie `*` z pliku env +
  limit `DART_MAX_USERS`).
- Nie wypisuj sekretów na terminal — sprawdzaj
  `sudo grep -c '^DART_GOOGLE_CLIENT_\(ID\|SECRET\)=.' /etc/dart/env` → `2`.

## 6. Zmienne, które ustawia właściciel (`/etc/dart/env`)

Zmiana: `sudo sed -i '/^NAZWA=/d' /etc/dart/env && echo 'NAZWA=wartość' | sudo tee -a /etc/dart/env >/dev/null && sudo systemctl restart dart`
— bez komentarza w tej samej linii (systemd go nie obcina). Wartości
**nigdy do repo** (repo jest publiczne).

| Zmienna | Po co | Uwagi |
|---|---|---|
| `DART_ADMIN_EMAIL` | kto widzi `/usage` | adres konta, którym właściciel **faktycznie** się loguje (np. konto Google). Domyślnie `krasnal@krasnal.cc` — jeśli to nie jest konto właściciela, ktoś mógłby założyć je hasłem i zostać adminem |
| `DART_INVITE_CODE` | rejestracja hasłem | pusty = rejestracja hasłem wyłączona (503) |
| `DART_USAGE_SALT` | pseudonimy w `/usage` | generuje `setup-vm.sh`; zmiana = nowe pseudonimy |
| `DART_AUTH`, `DART_ALLOWED_EMAILS`, `DART_MAX_USERS` | logowanie Google | sekcja 5; `/run/dart/env` (metadane VM) nadpisuje `/etc/dart/env` |
