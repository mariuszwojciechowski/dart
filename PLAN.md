# dart.krasnal.cc — plan

> Plan z 2027-01-01 (sesja w repo bilans-kcal). Pytania czekające na decyzję
> właściciela: [TODECIDE.md](TODECIDE.md) — **zadaj je, nie odpowiadaj za
> właściciela**; po odpowiedzi przenieś decyzję tutaj i usuń pytanie.
>
> **Implementujesz zadanie?** Najpierw §14: każde zadanie ma rekomendowany
> model i wysiłek. Jeśli rekomendacja jest wyższa niż model albo wysiłek,
> na którym pracujesz — **zatrzymaj się i zapytaj właściciela, czy zmienić**,
> zanim napiszesz kod.

## 0. Skąd co bierzemy

| Źródło | Co kopiujemy | Czego nie |
|---|---|---|
| **bilans-kcal** | stos (Python 3.13, FastAPI, SQLite, Jinja2, jeden plik SPA-lite na `/api/*`), `auth.py` (bcrypt, `AttemptThrottle`, sesja w podpisanym ciasteczku), `routers/auth.py` (login/rejestracja z kodem), opcjonalnie `routers/oidc.py` (Google), `middleware.py` (CSP, CSRF po origin, filtr Host, limit body), `db.py:_migrate()` (migracje addytywne), `services/usage.py` + `/usage`, **PWA** (`routers/pwa.py`, `manifest.webmanifest`, `sw.js`, ikony), **całe wdrożenie** (sekcja 1), konwencje dokumentów (CLAUDE.md, TODO/DONE/TODECIDE, VERSION + VERSIONING.md) | wszystko o kcal, LLM, Garmin/Strava, zgody RODO na LLM, szyfrowanie sekretów (nie ma sekretów użytkownika — chyba że dojdzie integracja), kolejka posiłków i jej timer systemd |
| **Pikimocy** (`strava-power-dashboard`) | **model komponentów z historią od–do** (łańcuch, opony) → wymiana piórek/shaftów w zestawie; przykład, że druga aplikacja na tej VM to osobne repo, użytkownik, port i blok Caddy | Flask, brak logowania, dane i sekrety w katalogu repo, CI bez testów (sam import) |

Decyzja architektoniczna: **osobne repo `dart`, osobny proces, osobna baza**.
Kod kont jest kopią, nie wspólną biblioteką — świadomy dług (poprawkę
bezpieczeństwa w auth trzeba przenieść ręcznie do obu repo), w zamian
regresja w darcie nie dotyka testerów fit.

## 1. Infrastruktura i szkielet (Faza 0)

### Kolejność startu — najpierw infrastruktura i strona (wymóg właściciela)

Zanim powstanie jakakolwiek funkcja gry, `dart.krasnal.cc` ma działać
produkcyjnie: DNS, VM, Caddy z HTTPS, usługa systemd, deploy z CI i strona
„Dart Krasnal — wkrótce", a na `krasnal.cc` karta z linkiem. Każda
następna zmiana idzie już tą samą drogą co w fit (push → testy → deploy).

Na start wystarczy minimalna aplikacja (karta T01): FastAPI z jedną stroną
`/` w kolorach tarczy, bez kont i bez bazy. Strona jest publiczna do czasu
wejścia kont (T06); potem `/` bez logowania przekierowuje na `/login`.

Kroki w kolejności (**W** = właściciel ręcznie, **M** = model w repo):

| # | Kto | Krok | Sprawdzenie |
|---|---|---|---|
| 1 | W | SSH na VM: `free -m`, `df -h`, `sudo ss -ltnp` (zajęte porty) | wolne ≥ 200 MB RAM, port 8323 wolny. **Zrobione 2027-01-01:** dostępne 240 MB, bez swapu — **decyzja właściciela: bez swapu**; dysk 18 GB wolne z 30 GB; 8321 = uvicorn fit, 8322 = gunicorn Pikimocy, **8323 wolny** |
| 2 | W | Cloudflare: rekord A `dart` → IP VM, **ten sam tryb proxy co `fit` i `strava`** | `dig +short dart.krasnal.cc` zwraca IP VM. **Zrobione 2027-01-01:** 34.56.100.135, jak `fit` i `strava` (wszystkie bez proxy Cloudflare) |
| 3 | M | T01 (szkielet + strona „wkrótce") i T02 (pliki wdrożenia) — commity w repo `dart` | `pytest` zielony lokalnie |
| 4 | W | para kluczy `~/.ssh/dart-deploy`; w repo `dart` sekrety `DEPLOY_HOST` (IP VM), `DEPLOY_USER=dart`, `DEPLOY_SSH_KEY` | sekrety widoczne w Settings → Secrets |
| 5 | W | push na `main` | job `test` zielony; job `deploy` **czerwony — oczekiwane**, VM jeszcze nie ma `/opt/dart` |
| 6 | W | na VM: `curl -fsSL https://raw.githubusercontent.com/mariuszwojciechowski/dart/main/deploy/setup-vm.sh \| sudo DART_DOMAIN=dart.krasnal.cc bash` (repo publiczne — klon po https bez logowania, jak fit) | skrypt kończy się „GOTOWE"; `systemctl status dart` aktywny; `curl -fsS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8323/` → 200 (nie `curl -I`: FastAPI odpowiada 405 na HEAD) |
| 7 | W | klucz publiczny `dart-deploy.pub` → `/home/dart/.ssh/authorized_keys` | — |
| 8 | W | GitHub Actions → „Re-run jobs" | job `deploy` zielony |
| 9 | W | `https://dart.krasnal.cc` w przeglądarce; **fit, `krasnal.cc` i `strava.krasnal.cc` dalej działają** | kłódka HTTPS, strona „wkrótce"; trzy stare adresy odpowiadają |
| 10 | M | T03: karta „Dart Krasnal" na `krasnal.cc` (`deploy/landing/index.html` w **repo bilans-kcal**) | po pushu bilans-kcal karta widoczna, link działa |

Krok 9 jest obowiązkowy: `setup-vm.sh` dotyka wspólnego Caddyfile i journald,
więc po nim sprawdzamy wszystkie serwisy na tej VM, nie tylko nowy.

### Wdrożenie — identycznie jak bilans-kcal (decyzja właściciela 2027-01-01)

Te same pliki i ten sam przepływ, tylko z innymi nazwami:

| | bilans-kcal | dart |
|---|---|---|
| repo | `mariuszwojciechowski/bilans-kcal` | `mariuszwojciechowski/dart` |
| domena | `fit.krasnal.cc` | `dart.krasnal.cc` |
| użytkownik systemowy | `fitkrasnal` | `dart` |
| kod (klon repo) | `/opt/fit-krasnal` | `/opt/dart` |
| dane (SQLite, WAL) | `/var/lib/fit-krasnal` | `/var/lib/dart` |
| sekrety (`root:<user>`, 640) | `/etc/fit-krasnal/env` | `/etc/dart/env` |
| usługa | `fit-krasnal.service` | `dart.service` |
| port (tylko loopback) | 8321 | **8323** (8322 = Pikimocy) |
| prefiks env | `FIT_KRASNAL_*` | `DART_*` |

- `.github/workflows/deploy.yml`: job `test` (Python 3.13, `pip install -e .
  pytest httpx`, **pełny pytest**) → job `deploy` (`needs: test`, SSH przez
  `appleboy/ssh-action`, `bash /opt/dart/deploy/deploy.sh`), `concurrency`
  bez przerywania. **Czerwony pytest = brak deploya.** Sekrety
  `DEPLOY_HOST` (to samo IP), `DEPLOY_USER=dart`, `DEPLOY_SSH_KEY` (nowa
  para kluczy, tylko do tego repo).
- `deploy/deploy.sh`: `git fetch` + `git reset --hard origin/main` → `pip
  install -e .` → `sudo systemctl restart dart` → health check
  `http://127.0.0.1:8323/` przez 20 s. Jedyna świadoma różnica względem fit
  (tam `/login`): `/` odpowiada od pierwszego dnia, a po wejściu kont daje
  303 na `/login`, które `curl -f` też uznaje za sukces.
- `deploy/dart.service`: `EnvironmentFile=/etc/dart/env`, uvicorn
  `--host 127.0.0.1 --port 8323 --timeout-graceful-shutdown 10`,
  `TimeoutStopSec=20`, utwardzenie jak w fit (`ProtectSystem=strict`,
  `ProtectHome`, `ReadWritePaths=/var/lib/dart`, `NoNewPrivileges`…).
  Jeden worker (throttle logowania w pamięci procesu — jak w fit).
- Start aplikacji odmawia pracy na produkcji bez własnego `DART_SECRET_KEY`;
  migracje addytywne przy starcie (`init_db → _migrate`).
- `deploy/setup-vm.sh` — kopia z fit, **z trzema zmianami, bo VM jest
  wspólna** (skopiowany jeden a jeden zepsułby działające serwisy):
  1. **Nie nadpisuje `/etc/caddy/Caddyfile`** (wersja z fit pisze go od zera
     → zniknęłyby `krasnal.cc`, `fit.krasnal.cc`, `strava.krasnal.cc`).
     Dopisuje blok `dart.krasnal.cc`, jeśli go nie ma, potem `caddy validate`
     i `reload`.
  2. **Własny katalog Pythona uv** (`/opt/uv-python-dart`) — wersja z fit
     robi `chown -R` na `/opt/uv-python`, odebrałaby go użytkownikowi
     `fitkrasnal`.
  3. Bez `ENC_KEY`, LLM, Vertex, `GARMINTOKENS`, kolejki; journald: osobny
     plik `/etc/systemd/journald.conf.d/dart.conf` (ta sama retencja 30 dni).
- Logowanie Google jest (decyzja §3), więc kopiujemy też
  `load-oauth-secret.sh` (Secret Manager → `/etc/dart/env`) i
  `fetch-metadata-env.sh` — z własnymi kluczami metadanych
  (`dart-allowed-emails`), nie tymi z fit. W kliencie OAuth dopisujemy
  redirect URI `https://dart.krasnal.cc/auth/google/callback`. Env:
  `DART_AUTH=both`, `DART_ALLOWED_EMAILS=*`, `DART_MAX_USERS` (limit kont).
- Infrastruktura GCP (VM, firewall, IP) zostaje w `deploy/terraform/`
  bilans-kcal — dart nie ma własnego Terraform dla tej samej maszyny.
- **Bez swapu** (decyzja właściciela 2027-01-01, przy 240 MB dostępnych
  przed dartem). Ryzyko przyjęte: szczyt pamięci (`pip install` przy
  deployu, nocne aktualizacje) może uruchomić OOM killera, który zabije
  któryś proces — także fit albo Pikimocy. Objaw i diagnoza:
  `sudo journalctl -k | grep -iE 'out of memory|killed process'`; gdy się
  zdarzy — wracamy do pytania o swap.
- **Najpierw `free -m` na VM** (krok 1): 1 GB RAM dzielą już uvicorn fit,
  gunicorn Pikimocy (pandas + numpy) i Caddy. Trzeci proces to ~80–120 MB.
- DNS (krok 2) **przed** `setup-vm.sh` — bez rekordu Caddy nie wyrobi
  certyfikatu, a nieudany reload wstrzymuje zmiany w całym pliku.
- `setup-vm.sh` przyjmuje `DART_DOMAIN` (odpowiednik `FIT_DOMAIN`).
- Caddy: blok jak `fit.krasnal.cc` + log dostępowy z retencją 30 dni.
- Backup: `sudo tar czf ~/dart-backup.tar.gz /var/lib/dart` (cały katalog —
  baza w trybie WAL).
- Karta na landingu `krasnal.cc` (`deploy/landing/index.html` — żyje w repo
  bilans-kcal, zmiana wchodzi deployem fit; tam obowiązują zasady
  bilans-kcal, w tym podbicie `VERSION`).
- Ciasteczko sesji bez atrybutu `Domain` → nie koliduje z `fit.krasnal.cc`.
- Smoke po T01–T03: strona „wkrótce" pod HTTPS, karta na `krasnal.cc`.
  Smoke po kontach (T06) i PWA (T07): rejestracja → logowanie → pusta
  strona główna, instalacja na telefonie.

### Szkielet repo

`app/` (jak fit: `main.py`, `config.py`, `db.py`, `models.py`, `auth.py`,
`deps.py`, `middleware.py`, `routers/`, `services/`, `games/` — silniki gier
wolne od FastAPI, `templates/`, `static/`), `tests/` (`conftest.py` z
`DART_DEBUG=1`), `deploy/`, `pyproject.toml`, `VERSION`, `VERSIONING.md`,
`CLAUDE.md`, `ARCHITEKTURA.md`, `TODO.md`, `DONE.md`, `TODECIDE.md`.

## 2. Uruchamianie jak aplikacja (PWA) i wygląd — wymogi właściciela

Tak samo jak fit: skrót na ekranie telefonu, start bez paska przeglądarki.

- `manifest.webmanifest`: `name` „Dart Krasnal", `short_name` „Dart",
  `start_url` `/`, `display: standalone`, `orientation: portrait-primary`,
  `theme_color` i `background_color` `#141414` (czarny z palety niżej),
  ikony 180/192/512 (512 `maskable`) w kolorach tarczy, `lang: pl-PL`.
- `<link rel="manifest">`, `<link rel="apple-touch-icon">`, rejestracja
  `sw.js` w głównym szablonie; `routers/pwa.py` serwuje oba pliki bez auth.
- `sw.js` na start (T07) jak w fit (przepuszcza GET, nie dotyka POST). Od
  T15b (gra offline, §5) SW trzyma w cache powłokę aplikacji — ekran meczu,
  CSS, `x01-offline.js`, ikony — żeby przeładowana strona otworzyła się bez
  sieci; dane meczu i kolejka lotek żyją w IndexedDB, nie w cache SW.
- **Wake Lock** (`navigator.wakeLock.request("screen")`) na czas meczu
  i treningu — telefon leżący przy tarczy nie może gasnąć co 30 s.
- Instrukcja dla testerów: Android → Chrome „Zainstaluj aplikację", iOS →
  Safari „Udostępnij → Do ekranu początkowego".
- Powłoka Capacitor (jak `android-app/` w fit) — dopiero gdy PWA nie wystarczy.

### Kolorystyka — jak tarcza

Cztery kolory tarczy: czarny, kremowy, czerwony, zielony. Motyw **ciemny**
(czarne tło jak segmenty tarczy, kremowy tekst) — w pubie i przy lampie nad
tarczą nie razi. Wszystko w zmiennych CSS w jednym miejscu.

| Rola | Kolor | Użycie | Kontrast (WCAG, min. 4,5) |
|---|---|---|---|
| `--black` | `#141414` | tło aplikacji | — |
| `--black-2` | `#262322` | karty, klawisze „czarnych" pól | krem na nim 12,4 |
| `--cream` | `#F1E4C3` | tekst, klawisze „kremowych" pól | na czarnym 14,6 |
| `--red` | `#B3202A` | **wypełnienie**: aktywny gracz, główny przycisk, bust | krem na nim 5,3 |
| `--green` | `#17703C` | **wypełnienie**: checkout, wygrany leg, sukces w treningu | krem na nim 4,9 |
| `--red-text` | `#E5484D` | czerwony **tekst** na czarnym tle | 4,7 |
| `--green-text` | `#4CB276` | zielony **tekst** na czarnym tle | 7,0 |

- Czerwień i zieleń prosto z tarczy są za ciemne na tekst na czarnym (3,1
  i 3,5) — dlatego osobne, jaśniejsze odcienie tekstowe.
- Czerwony i zielony nigdy nie niosą znaczenia same: ok. 8 % mężczyzn ich
  nie rozróżnia. Zawsze obok jest napis albo znak („BUST", „D", „T", ✓).
- Klawiatura (§6) w kolorach prawdziwej tarczy: pole ma kolor swojego
  segmentu (czarne: 20, 18, 13, 10, 2, 3, 7, 8, 14, 12; kremowe: 1, 4, 6,
  15, 17, 19, 16, 11, 9, 5). Po włączeniu DOUBLE/TRIPLE klawisze przybierają
  kolor pierścienia — czerwony na czarnych polach, zielony na kremowych;
  25 zielone, 50 czerwone. Gracz uczy się układu tarczy przy okazji.
- Domyślny awatar (§3) i tło ikony PWA z tych samych kolorów.
- Tryb jasny (kremowe tło) — nie w MVP.

### Nazwa i logo

**Nazwa: „Dart Krasnal"** (decyzja właściciela 2027-01-01); pod ikoną na
telefonie `short_name` „Dart".

**Logo — zaakceptowane (v3, 2027-01-01)**: `design/logo-propozycja.svg`,
podgląd w 512, 96 i 48 px: `design/logo-propozycja-podglad.png`, generator:
`design/make_logo.py` (czysty Python, bez zależności, pisze SVG).

- Układ jak w logo Fit Krasnala: okrągła odznaka z grubym czarnym konturem,
  postać wychodzi poza ramę (tam koła roweru, tu lotka).
- Zamiast wieńca z liści dębu — **pierścień tarczy**: pola double na
  przemian czerwone i zielone, pod nimi czarne i kremowe pola singla
  (20 na górze, czarne z czerwonym doublem — jak na prawdziwej tarczy);
  środek kremowy z delikatnymi liniami segmentów.
- **Krasnal en face, patrzy w oglądającego** — wygląd wprost z ikonki
  krasnala w fit (`app/static/krasnal-24.png` w bilans-kcal), na życzenie
  właściciela: **wysoka, szpiczasta czapka** opadająca czubkiem w prawo,
  z pomponem i jasnym otokiem (**zielona**, jak pola double), krzaczaste brwi
  w „V" i surowe spojrzenie, duży nos, podkręcone wąsy, długa falista broda
  zakończona szpicem; szpiczaste uszy, **czarna koszulka** (jak czarne pola
  tarczy). Kolory czapki i koszulki — decyzja właściciela 2027-01-01.
  Czubek czapki zachodzi na pierścień — jak koła roweru w logo fit.
- **Duża lotka na pierwszym planie**, po przekątnej przed brodą: czerwone
  piórko, czarny shaft, srebrna beczka z radełkiem, stalowy grot w górę
  w prawo, błysk przy grocie. Kremowa obwódka odcina ją od tła, piórko
  wychodzi poza odznakę — przy 48 px lotka dalej jest czytelna.
- Szkic jest płaski (wektor); logo fit ma cieniowanie jak ilustracja. Jeśli
  ma wyglądać tak samo „malowanie" — szkic i logo fit jako wzór stylu do
  generatora obrazów, wynik obrysować w SVG.
- Z jednego SVG powstają (T07, skrypt ikon): `apple-touch-icon` 180,
  `icon-192`, `icon-512`, **wersja `maskable`** (odznaka zmniejszona do ~78 %
  na czarnym tle — Android przycina ikonę do koła/zaokrąglonego kwadratu,
  bezpieczna strefa to 80 % średnicy), `favicon-32`, wersja jednobarwna
  (jak `logo-bw.png` w fit).

## 3. Konta, gracze, goście

Decyzje właściciela (2027-01-01):

- **Konta osobne od fit** — kopia kodu kont, osobna baza; konto fit nie
  loguje do darta.
- **Rejestracja na dwa sposoby** (`DART_AUTH=both`): Google z otwartą
  rejestracją do limitu kont (jak fit dziś: `*` + `DART_MAX_USERS`) oraz
  e-mail + hasło z kodem zaproszenia (`DART_INVITE_CODE`). Google omija brak
  resetu hasła mailem.
- **Bez logowania nie widać nic** — poza stronami logowania, rejestracji
  i `/prywatnosc`.
- **Nick unikalny i zmienialny** (szczegóły niżej).
- **Goście globalni** — każdy zalogowany widzi każdego gościa i może go
  wybrać do meczu; jeden „Tomek", jedne statystyki.
- **Przejęcie gościa przez admina** — gość z nowym kontem pisze do admina,
  admin w swoim widoku podpina gracza-gościa do konta.
- **Gości edytuje, usuwa i scala każdy zalogowany** (pełne zaufanie
  w gronie) — dlatego każda taka zmiana jest odwracalna i zapisana (niżej).
- **Mecz wpisany przez kogokolwiek liczy się od razu**, bez potwierdzenia
  i bez „to nie mój mecz"; spory rozstrzyga admin, a `entered_by_user_id`
  mówi, kto wpisał.
- **Usunięcie konta zamienia gracza w gościa** — szczegóły w §12.

Kluczowa decyzja modelu: **`User` ≠ `Player`**. Wszystkie dane gry
(lotki, mecze, treningi, zestawy) wskazują `player_id`, nigdy `user_id`.

- `User` — jak w fit: e-mail, hash hasła, opcjonalnie `google_sub`. Prywatne.
- `Player` — nick (widoczny dla wszystkich), `user_id` (NULL = gość),
  `created_by_user_id`, `created_at`, `deleted_at`.
- Rejestracja hasłem zakłada od razu `Player` z wybranym nickiem (pole
  w formularzu). Pierwsze logowanie Google kończy się ekranem „Wybierz nick"
  — bez nicku nie da się wejść dalej.
- Gość = `Player` bez `User`. Może grać, mieć zestawy, zbierać statystyki.
  Zalogować się nie może.
- **Przejęcie gościa** (admin): gość zakłada konto (dostaje nowego,
  pustego `Player`), admin w widoku admina wybiera gościa i konto →
  gość dostaje `user_id`, a pusty `Player` nowego konta jest usuwany.
  Historia przechodzi bez kopiowania, bo wszystko wisi na `player_id`.
  Nowe konto, które zdążyło już zagrać, → scalenie jak niżej.
- **Edycja gości przez każdego — z siatką bezpieczeństwa:**
  - zmiana nicku i usunięcie zapisują się w `player_log` (kto, kiedy, co
    było przedtem); usunięcie gościa to `deleted_at` — znika z list, admin
    przywraca jednym kliknięciem;
  - scalenie duplikatów („Tomek" + „Tomasz" → „Tomek"): lotki, miejsca
    w meczach, treningi i zestawy przechodzą na gracza docelowego; scalany
    dostaje `merged_into_player_id`, a `player_merge` trzyma listę
    przeniesionych wierszy → admin może scalenie cofnąć;
  - **rejestr kolumn wskazujących gracza** (T09.3): scalenie przenosi
    wiersze według rejestru, a test czyta metadane SQLAlchemy i sprawdza,
    że każda kolumna `player_id` / `*_player_id` jest w rejestrze albo
    jawnie wyłączona (`player_log`, `player_merge`,
    `player.merged_into_player_id`). Karta, która doda tabelę z graczem
    i nie dopisze jej do rejestru, ma czerwone CI — tabele z T11–T17
    powstają po T09.3;
  - **scalenie dwóch graczy z tego samego meczu jest dozwolone** (decyzja
    B8, 2027-01-01) — ELO pomija wtedy parę „sam ze sobą" (§8), a tabele
    meczu są kluczowane po `seat`, nie po `player_id` (§10);
  - graczy z kontem to nie dotyczy: ich nick i profil zmienia tylko
    właściciel (albo admin).
- Nick: unikalny bez względu na wielkość liter i polskie znaki
  (`nick_norm`), 2–20 znaków. Goście w tej samej przestrzeni nazw, w UI
  z dopiskiem „gość". Zmiana nicku dozwolona: historia wisi na `player_id`,
  więc stare mecze pokazują aktualny nick; stary nick się zwalnia.
- Widoczność: każdy zalogowany widzi listę graczy, ich zestawy, statystyki
  i historię meczów. Nigdy: e-mail, hasło.
- Każdy wpis gry ma `entered_by_user_id` — kto wpisał (audyt przy sporach).

### Awatar ze zdjęcia (wymóg właściciela)

Każdy gracz z kontem może w swoim panelu wgrać zdjęcie. Awatar widać na
liście graczy, na tablicy wyników meczu (duży przy aktywnym graczu), w
profilu i w statystykach head-to-head.

- **Bez zdjęcia**: inicjały nicka w kole w kolorach tarczy (kolor stały dla
  gracza, z jego `id`) — nic nie trzeba wgrywać, lista od razu wygląda dobrze.
- **Wybór**: `<input type="file" accept="image/*">` — telefon sam proponuje
  aparat albo galerię (bez `capture`, żeby nie wymuszać aparatu).
- **W przeglądarce** (wzór: `downscale` z `mobile.html` fit): kadr
  kwadratowy ze środka z podglądem, zmniejszenie do 512 px, JPEG 0,82 przez
  canvas. Plik ~50 kB zamiast kilku MB z aparatu.
- **Na serwerze** (wzór: `downscale_photo` w `meal_queue.py` fit, Pillow +
  `pillow-heif` dla zdjęć z iPhone'a): otwarcie i weryfikacja, że to obraz,
  `exif_transpose`, kadr kwadratowy, 256 px, zapis od nowa jako WebP.
  Ponowny zapis **usuwa EXIF, w tym GPS** — zdjęcie z telefonu potrafi
  zdradzić, gdzie gracz mieszka. Klientowi nie ufamy: robimy to zawsze.
  Limit `Image.MAX_IMAGE_PIXELS` przeciw „bombom" dekompresyjnym.
- **Limit rozmiaru**: `BodyLimitMiddleware` (kopia z fit) dla
  `POST /api/players/me/avatar` — 2 MB po `Content-Length`; endpoint czyta
  najwyżej limit+1 bajtów. Ścieżka bez `id`, bo middleware porównuje ścieżkę
  dokładnie, a gracz i tak zmienia tylko swój awatar.
- **Przechowywanie**: `/var/lib/dart/avatars/<player_id>-<wersja>.webp`,
  w bazie `player.avatar_version` (NULL = brak zdjęcia). Nowe zdjęcie =
  nowa wersja i usunięcie starego pliku. Backup obejmuje cały `/var/lib/dart`.
- **Serwowanie**: `GET /api/players/{id}/avatar?v=<wersja>` tylko dla
  zalogowanych (dane są jawne w gronie, nie w internecie), nagłówek
  `Cache-Control: private, max-age=31536000, immutable` — wersja w adresie
  sama unieważnia cache. Nie przez `/static` (tam brak logowania).
- **Usuwanie**: przycisk „Usuń zdjęcie" (kasuje plik); admin może usunąć
  każdy awatar (zdjęcie obraźliwe); usunięcie konta kasuje plik.
- CSP z fit już pozwala na `img-src 'self' data: blob:` (`blob:` potrzebny
  do podglądu przed wysłaniem).
- **Gość nie ma awatara ze zdjęcia** (decyzja G1): zdjęcie osoby bez konta
  wgrywałby ktoś inny, a ona sama nie mogłaby go usunąć. Goście mają
  inicjały; po przejęciu gościa przez konto gracz wgrywa zdjęcie sam.
  Upload dla gracza bez `user_id` → 403.

## 4. Zestawy lotek

Decyzje właściciela (2027-01-01):

- **Magazyn elementów.** Gracz ma listę swoich elementów (beczki, shafty,
  piórka, groty, akcesoria). Zestaw nie trzyma elementów, tylko **wskazuje**
  elementy z magazynu — ta sama beczka może być w kilku zestawach (np.
  z krótkim i ze średnim shaftem).
- **Historia w slotach.** Zestaw ma sloty (beczka, shaft, piórko, grot,
  akcesoria); każdy slot pamięta, który element był w nim **od–do**
  (data i godzina — wymiana w środku wieczoru też się liczy). Wzór:
  komponenty roweru w Pikimocy. Wymiana piórek = zamknięcie wpisu i nowy
  wpis z innym elementem z magazynu; zestaw zostaje ten sam.
- **Kto edytuje.** Magazyn i zestawy gracza z kontem — tylko on (i admin).
  Magazyn i zestawy gościa — każdy zalogowany (gość sam nie może). **Wybór**
  zestawu dla gracza przy starcie meczu — każdy, bo wpisuje jedna osoba.

Element magazynu = **komplet** (3 beczki, 3 piórka…), bo lotki rzuca się
trójką. Zużyty element dostaje `retired_at`: znika z wyboru, historia
zostaje. Elementu użytego w historii nie da się skasować — tylko wycofać.

Statystyki (liczone po czasie lotki `dart.created_at` względem historii
slotów):

- **per zestaw** — wszystkie lotki z `set_id`;
- **per układ** — okno czasowe, w którym sloty miały te same elementy
  (np. „ten zestaw z piórkami slim vs standard");
- **per element** — wszystkie lotki rzucone z danym elementem, w dowolnym
  zestawie (np. „ta beczka 23 g, niezależnie od shaftów").

Pola elementów (wspólne: marka, model, waga g, długość mm, notatka; reszta
w JSON `attrs`, walidowana schematem per rodzaj w kodzie):

| Element | Pola specyficzne |
|---|---|
| Beczka | średnica maks. mm, % wolframu (80/85/90/95/97), grip (ringi, rekin, radełko, micro, gładka…), kształt (prosta, torpeda, bomba, łezka…), rozkład wagi (przód/środek/tył), gwint (2BA), powłoka |
| Shaft | materiał (nylon, aluminium, kompozyt, karbon, tytan), długość nominalna (extra short / short / intermediate / medium / long) lub mm, obrotowy tak/nie, system (standard, L-style, Fit Flight, Condor — zintegrowany z piórkiem) |
| Piórko | kształt (standard, slim, kite, pear, No.2, No.6…), grubość µm (75/100/150/180), materiał, system (jak shaft), wzór/kolor |
| Grot | (tylko steel) długość mm (26/32/41…), powierzchnia (gładki, ryflowany, micro-grip, powłoka), ruchomy tak/nie |
| Akcesoria | protektor piórek, o-ringi, pierścienie gwintu — marka, model, ilość |

Zestaw: nazwa, waga całkowita (liczona z elementów albo
wpisana ręcznie — wpisana wygrywa, bo waga z wagi kuchennej jest dokładniejsza
niż suma z opakowań), notatka, domyślny tak/nie, zarchiwizowany.

Podpowiedzi: pola marka/model z autouzupełnieniem z magazynów wszystkich
graczy (dane są jawne) — bez zewnętrznego katalogu. „Dodaj taki sam" przy
elemencie = nowy komplet tych samych piórek jednym tapnięciem.

UI w panelu gracza: zakładki **Zestawy** i **Magazyn**. Przy tworzeniu
zestawu każdy slot: „wybierz z magazynu" albo „+ nowy element" na miejscu,
bez wychodzenia z ekranu. Przy slocie przycisk „Wymień" (element z magazynu
+ chwila wymiany, domyślnie teraz) i historia slotu.

### Zestaw w grze (decyzje właściciela 2027-01-01)

- **Każdy gracz ma zestaw „Domyślny"** (domyślny barrel, shaft, flight,
  point) od utworzenia — decyzja właściciela 2027-01-01, karta T11.1c.
- **Zestaw jest obowiązkowy** przy meczu i treningu — bez niego gra nie
  wystartuje. Podpowiada się domyślny zestaw gracza.
- Żeby obowiązek nie blokował gry z gościem albo na pożyczonych lotkach:
  na ekranie startu „+ nowy zestaw" na miejscu — wystarczy nazwa (np.
  „Barowe"), sloty można uzupełnić później.
- **Zmiana zestawu w meczu — tylko między legami.** Każda lotka zapisuje
  `set_id`, więc statystyki liczone z lotek (średnia, checkout %, % T20,
  mapa pól) same dzielą się między zestawy. Statystyki lega (lotki na lega,
  wygrany leg) idą do zestawu, którym grany był ten leg — dlatego zmiana
  w środku lega jest zablokowana. Wynik meczu (wygrana/przegrana) liczy się
  do zestawu tylko, gdy cały mecz był grany jednym; inaczej trafia do
  statystyk zestawów jako „mecz mieszany", pokazany osobno.
- Trening: jeden zestaw na sesję; zmiana = nowa sesja.
- **Bez zdjęć zestawów i elementów w MVP** (C5). Później — tym samym
  mechanizmem co awatar (§3).
- **Tylko steel** (C6): brak reguł soft tip, brak „fat bull", grot bez typu.

## 5. Mecz X01

### Reguły (konfiguracja meczu, JSON `rules`)

Decyzje właściciela (2027-01-01): **1–4 graczy, bez drużyn; bez handicapu.**

- Start: 301 / 501 / 701 albo własny (101–1001); ten sam dla wszystkich.
- Wejście: straight in / double in / master in (double lub triple).
  Lotki przed otwarciem liczą 0, bez busta.
- Wyjście: straight out / double out / master out. Bull 50 liczy się jako
  double. Bust: wynik < 0; przy double/master out także 1 i 0 nie na
  właściwym polu. Bust = wizyta na 0, reszta lotek wizyty przepada.
- Bull: 25 i 50 (tylko steel — decyzja C6).
- Format (decyzja właściciela 2027-01-01): legi w formule **best of N**
  (N nieparzyste 1–11), opcjonalnie sety w formule **first to S**
  (S 1–9; w każdym secie legi best of N). Szczegóły — karta T14.1.
- Kolejność: ustalona przy starcie (ręcznie / losowo / bull-up wpisany
  ręcznie); zaczynający rotuje co leg, w setach także co set.
- 2–4 graczy indywidualnie (tablica wyników mieści się na telefonie).
  **Jeden gracz = nie mecz, tylko trening „X01 solo"** (§7) — liczy się do
  statystyk treningowych (decyzja D4).
- **Tylko X01** (decyzja D6): bez Cricketa i innych gier meczowych, bez
  rejestru gier meczowych — silnik meczu to wprost `games/x01.py`.
- Koniec lega przy 3–4 graczach — **do wyboru przy meczu** (`rules.leg_end`):
  `first_checkout` (domyślnie, standard turniejowy — pierwszy checkout
  kończy leg) albo `placements` (po pierwszym checkoucie reszta gra dalej
  o 2. i 3. miejsce, leg kończy się, gdy zostanie jeden). Leg wygrywa
  zawsze pierwszy checkout; miejsca zapisują się do statystyk.

### Silnik

- Czysty Python, bez FastAPI (`app/games/x01.py`), wzorem `services/`
  w fit. **Serwer jest źródłem prawdy** — wynik i statystyki liczy zawsze
  on; wyjątkiem jest tylko licznik offline niżej.

### Gra bez sieci (decyzja właściciela E3)

Mecz **da się grać bez zasięgu**: wynik widać i liczy się dalej, lotki
czekają w kolejce i same dosyłają się na serwer po powrocie sieci.

- **Licznik offline w telefonie** (`static/x01-offline.js`, bez bibliotek):
  tylko matematyka — odejmowanie punktów, bust wg trybu wejścia/wyjścia,
  zamknięcie lega i seta, rotacja zaczynającego, tryb `placements`.
  **Bez podpowiadacza trasy** (zostaje na serwerze) — offline w miejscu
  trasy napis „trasa wróci po połączeniu". Lotki rzucone offline nie mają
  celu wnioskowanego z trasy (`target_*` puste) — celność w meczu (§8) je
  pomija, reszta statystyk liczy je normalnie.
- **Kolejka**: każda lotka dostaje w telefonie `client_seq` i trafia do
  IndexedDB, potem na serwer w kolejności; powtórka po zerwaniu nie dubluje
  lotki. Identyfikatory meczu i lotek generuje telefon (UUID), więc nic nie
  zależy od odpowiedzi serwera w trakcie gry.
- **Po powrocie sieci** serwer przelicza mecz swoim silnikiem z pełnej
  listy lotek. Wynik powinien być identyczny; gdyby nie był — wygrywa serwer,
  telefon pokazuje poprawiony stan z krótką informacją, a rozbieżność trafia
  do `/usage` jako błąd do naprawy.
- **Dwa silniki, jedne przypadki**: świadome odejście od zasady fit „logika
  tylko na serwerze" — ograniczone do samego liczenia X01. Zgodność pilnuje
  wspólny plik `tests/x01_cases.json` (lotki → oczekiwany stan): pytest
  sprawdza na nim silnik Python, a `node tests/js/x01_offline.test.mjs` —
  licznik JS. Plik powstaje już w **T12** jako testy akceptacyjne silnika
  (loader w pytest); T15b.1 tylko dopina test `node`. Krok `node` dochodzi do joba `test` w workflow (Node jest na
  runnerze GitHuba) — rozjazd silników = czerwone CI = brak deploya.
- Zakres MVP: **mecz rozpoczęty online gra się do końca offline** (także
  kolejne legi i sety). Start nowego meczu bez sieci — później (gracze
  i zestawy z ostatniej synchronizacji; UUID już to umożliwiają).
- Treningi offline — nie w MVP (kolejka łata tylko chwilowe zaniki).
- Event sourcing: stan lega = funkcja listy lotek. Cofnięcie = usunięcie
  ostatniej lotki; poprawka dowolnej lotki w bieżącym legu = przeliczenie.
  Po zakończeniu lega — zablokowany (odblokowanie jawną akcją).
- Mecz zapisywany co lotkę → wznowienie na innym urządzeniu, przerwany mecz
  ma status `abandoned`. **Przerwany mecz (decyzja D5): lotki liczą się do
  statystyk (średnie, checkout %, mapa pól), zakończone legi — jak zwykle;
  wynik meczu nie liczy się do wygranych i przegranych.**

### Podpowiadacz trasy — od pierwszej wizyty (wymóg właściciela)

Aplikacja **od pierwszej lotki lega** pokazuje najkorzystniejszą sekwencję
do zagrania aż do zera — nie tylko tabelkę checkoutów przy ≤170. Po każdej
lotce trasa liczy się od nowa z tego, co naprawdę trafiło.

```
JAN 501   Trasa: [T20] T20 T20 → 321 · T20 T20 T20 → 141 · T20 T19 D12
          9 lotek do końca · 9-darter w grze
```

**Reguły wyjścia wyznaczają, co wolno podpowiedzieć:**

| Tryb wyjścia | Czym kończy trasa | Czego trasa nigdy nie podpowiada |
|---|---|---|
| **single (straight) out** | dowolne pole, które daje dokładnie 0: single, triple, 25, Bull 50 | **pierścienia double — ani na finisz, ani po drodze**; np. 141 = T20 T19 T8 zamiast T20 T19 D12 |
| **double out** | double albo Bull 50 | zostawienia 1 albo 0 nie na doublu (bust) |
| **master out** | double, triple albo Bull 50 (np. 57 = T19) | zostawienia 1 (bust) |
| double in / master in | przed otwarciem: double (master: także triple) na otwarcie, domyślnie ulubiony albo D20 | pól, które nie otwierają |

**Preferencje gracza** (panel gracza, `player.prefs`, gracz ustala ich
kolejność):

- **9-dart** — trasa z najmniejszą liczbą lotek; znaczek „9-darter w grze",
  dopóki jest matematycznie możliwy (potem „12-darter w grze" itd.).
  Bez tej preferencji trasa woli łatwiejsze pola przy tej samej liczbie
  wizyt, np. w single out 60 = S20 S20 S20 zamiast T20.
- **Big fish** — trasa celuje w zostawienie 170 na koniec wizyty i zamknięcie
  T20 T20 Bull; np. 501 = 180 · 151 (T20 T17 D20) · 170 zamiast 180 · 180 ·
  141 — też 9 lotek.
- **Finisz na bullu** — przy równej liczbie wizyt wybiera trasę kończącą na
  Bull 50; np. 90 = D20 Bull zamiast T20 D15 (w single out: S20 S20 Bull).
- **Ulubione doubly** — uporządkowana lista (np. D16, D20, D8); tylko przy
  double/master out.
- Przełączniki: pokazuj trasę tak/nie, cała trasa czy tylko bieżąca wizyta.

**Algorytm** (`app/games/route.py`, czysty Python, testowany osobno):

- Programowanie dynamiczne po stanach (zostaje, lotki w wizycie, otwarty
  tak/nie) × 62 pola (S1–S20, D1–D20, T1–T20, 25, 50), z odrzuceniem pól
  zakazanych przez tryb wyjścia i ruchów kończących się bustem. Liczone na
  żądanie z pamięcią podręczną per (reguły, preferencje) — setki tysięcy
  prostych kroków, milisekundy.
- Porządek kryteriów (leksykograficznie):
  1. **liczba wizyt do końca** — preferencja nigdy nie kosztuje wizyty;
  2. liczba lotek — tylko przy preferencji 9-dart;
  3. preferencje gracza w jego kolejności (big fish, bull, ulubione doubly);
  4. trudność trasy: suma `ln(pole singla / pole celu)` z wymiarów tarczy
     (single ≈ 3800 mm², 25 ≈ 670, double ≈ 420, triple ≈ 260, Bull ≈ 130);
  5. liczba lotek; na koniec stały porządek (T20 przed T19…), żeby ta sama
     sytuacja dawała zawsze tę samą podpowiedź.
- **Później**: trasa „pod ciebie" — zamiast trudności z geometrii tarczy
  prawdopodobieństwa z własnych statystyk gracza (jego % T20, % D16, gdzie
  pudłuje) → trasa o największej szansie zamknięcia w tej wizycie.

**Powiązania:** następne pole trasy podświetla się na klawiaturze i jest
pierwszym klawiszem szybkiego rzędu (§6) — trafienie zgodnie z planem = 1
tapnięcie. Podpowiedziane pole zapisuje się przy lotce jako cel wnioskowany
(`target_inferred = true`) → celność w meczu (§8) liczy się względem trasy,
nie zgadywanego T20. **Cel w meczu jest tylko wnioskowany, nigdy wpisywany
ręcznie** (decyzja E5 — wpisywanie celu podwoiłoby liczbę tapnięć). Trening „Checkout" (§7) pokazuje tę samą trasę.

**Testy tabelaryczne:** 501 DO → T20×3; 170 DO → T20 T20 Bull; 141 DO → T20
T19 D12, a w SO → bez żadnego D; 60 SO → S20 S20 S20, z 9-dart → T20; 57 MO
→ T19 (9-dart); 169/168/166/165/163/162/159 DO → trasa na 2 wizyty; 2 DO →
D1; 3 DO → S1 D1; big fish z 321 → 151 · 170; bull z 90 → D20 Bull; double
in przed otwarciem → tylko doubly; trasa nigdy nie zostawia 1 w DO/MO.

### API (szkic)

`POST /api/matches` (gracze, zestawy, reguły) · `GET /api/matches/{id}`
(stan + podpowiedź) · `POST /api/matches/{id}/darts` `{seg, ring, x?, y?,
client_seq}` · `POST /api/matches/{id}/undo` · `PATCH
/api/matches/{id}/darts/{n}` · `POST /api/matches/{id}/abandon`.
`client_seq` = idempotencja: powtórzony POST po zerwanym Wi-Fi nie dopisze
lotki drugi raz.

## 6. Wprowadzanie wyniku — po jednej lotce

### Tryb domyślny: klawiatura pól (telefon pionowo, kciuk)

```
┌──────────────────────────────────────┐
│  JAN 321 ▸   OLA 280    TOMEK 401     │  ← aktywny podświetlony
│  Wizyta: T20 · 5 · _        = 65      │
│  Zostaje 256 · trasa: [T20] T20 …     │
├──────────────────────────────────────┤
│ [T20] [20] [5] [1] [T19]   ← szybki   │  ← 5 najczęstszych trafień gracza
├──────────────────────────────────────┤
│  [ DOUBLE ]   [ TRIPLE ]   [ ↶ ]      │  ← modyfikator jednorazowy
│   1    2    3    4    5               │
│   6    7    8    9   10               │
│  11   12   13   14   15               │
│  16   17   18   19   20               │
│  [ 25 ]   [ BULL 50 ]   [ PUDŁO ]     │
└──────────────────────────────────────┘
```

- Single = 1 tapnięcie; double/triple = modyfikator + liczba (2 tapnięcia),
  modyfikator gaśnie po lotce.
- Klawisze w kolorach segmentów prawdziwej tarczy, a po włączeniu
  DOUBLE/TRIPLE — w kolorach pierścieni (§2, „Kolorystyka").
- **Szybki rząd**: pierwszy klawisz = następne pole z trasy (§5), dalej
  4 najczęstsze trafienia tego gracza w tej fazie (w punktowaniu zwykle
  20/5/1/T19) → większość lotek w 1 tapnięciu. Następne pole trasy jest też
  podświetlone na klawiaturze.
- Po 3. lotce albo buście: automatyczne przejście do następnego gracza
  z 2-sekundowym oknem „Cofnij" (toast).
- Wpisujemy **co trafiło**, nie co było celem — nawet przy pudle wpisujemy
  pole sąsiednie (5 zamiast 20), bo z tego liczą się statystyki rozrzutu.
- Wibracja (`navigator.vibrate`) na potwierdzenie i mocniejsza na bust.
- Desktop/tablet: klawiatura fizyczna `t20⏎`, `d16⏎`, `25`, `50`, `0`.

### Tryb opcjonalny: tarcza (Faza 6)

SVG tarczy, tapnięcie → segment z współrzędnych biegunowych. Na telefonie
pierścień triple ma ~8 px, więc **lupa**: przytrzymanie pokazuje
powiększenie nad palcem, zapis po puszczeniu. Zapisuje dodatkowo `x, y` (mm od
środka) → heatmapa, skupienie i przesunięcie grupy, porównanie zestawów.
Przełącznik w ustawieniach gracza; oba tryby dają ten sam rekord lotki.

### Nie teraz

Głos („triple dwadzieścia", Web Speech API, słabe PL), kamera
(automatyczne liczenie wymaga sprzętu), wpisywanie sumy wizyty (wykluczone
przez wymóg „po jednej lotce").

### Jedno urządzenie na mecz (decyzja E2)

Wpisuje jeden telefon. Podgląd meczu na innych telefonach (tylko do
odczytu, odświeżanie co 2 s, później SSE) — po MVP.

Klawiatura pól na start, tarcza z lupą w F6 (decyzja E1).

## 7. Trening

Silnik treningów: rejestr gier (`app/games/training/`), każda gra =
schemat konfiguracji + `next_target(state)` + `apply(dart)` + `finished` +
`summary`. Każda lotka treningu ma **znany cel** (`target_seg`,
`target_ring`) — to daje prawdziwą celność, której mecz nie daje.

**Trening jest jednoosobowy** (decyzja G4): sesja = jeden gracz i jeden
zestaw. Kilku graczy ćwiczy po kolei, każdy w swojej sesji. Treningi
wieloosobowe — po MVP.

### MVP (6 gier)

| Gra | Zasady | Warianty |
|---|---|---|
| **Dookoła zegara** (Around the Clock / „dookoła świata") | kolejno 1→20 (+ Bull), przejście po trafieniu | dowolne pole / tylko single / tylko double / tylko triple; „skoki" (D = +2, T = +3); limit lotek na cel |
| **Celność na wybranym polu** (uogólnia „w single / w double / w potrójne") | N lotek w wybrane pole + pierścień | presety: T20 ×60, T19 ×60, D16 ×30, D-losowy co 3 lotki, Bull ×30, S20 ×99 |
| **Bob's 27** (doubly) | start 27 pkt, po 3 lotki w D1…D20 i Bull; trafienie +2×n za każde, brak trafień −2×n; koniec przy ≤0 | — |
| **Punktowanie** (scoring) | N wizyt w 20 (albo 19), wynik = suma | 10 / 33 wizyty (99 lotek) |
| **Checkout** | losowa liczba do zamknięcia, 3 albo 9 lotek | zakres 2–40 / 41–100 / 61–121 / 101–170; tryb **121**: sukces → +1, porażka → powrót do 121 |
| **X01 solo** | 501 (lub inny) w pojedynkę, ten sam silnik co mecz | reguły in/out jak w meczu |

### Później

Shanghai (S-D-T w jednej wizycie), Halve-It (wieloosobowa), JDC Challenge
(standardowy test z punktacją — dobry do śledzenia postępu), Catch 40,
Count-Up, Cricket practice, Killer; treningi wieloosobowe z kolejką rzutów
(np. Bob's 27 w trójkę na jednym telefonie).

## 8. Statystyki

Filtry wspólne: okres, zestaw (i konfiguracja zestawu), wariant gry,
przeciwnik, liczba graczy. Rekordy osobiste z datą. Wykresy w czasie.

Każda lotka w jednej tabeli (mecz i trening) → wspólna **mapa pól**:
procent trafień w każde pole, zbierany ze wszystkich gier, w których cel był
znany (np. „twoje doubly": D16 41 %, D8 33 %, D20 28 %).

### Meczowe

Definicje standardowe, jak w PDC i popularnych aplikacjach (decyzja F1):

- **Średnia 3-lotkowa** (punkty / lotki × 3; bust = 0 pkt przy rzuconych
  lotkach), **średnia pierwszych 9**, średnia w legach wygranych
  i przegranych.
- **Checkout %** = zamknięcia / lotki rzucone, gdy zostawał finisz jedną
  lotką (≤40 parzyste lub 50 przy double out) — dokładne, bo mamy każdą lotkę.
  Obok: checkout na wizytę.
- Najwyższy checkout, ulubione doubly kończące, skuteczność per double.
- Lotki na lega: najlepszy leg, średnia w wygranych, liczba legów ≤9/12/15/18.
- 180, 171+, 140+, 100+, 60+ (na mecz i na leg), najwyższa wizyta, busty.
- Bilans: mecze, legi, sety; head-to-head z każdym graczem. Mecze przerwane
  (`abandoned`) — poza bilansem, ich lotki i zakończone legi w statystykach.
- Rozkład trafień (T20 / S20 / S1 / S5…) — celność w meczu jest
  **wnioskowana**: cel = pole, które podpowiadała trasa w chwili rzutu (§5),
  i tak opisana w UI. Osobno: jak często gracz trafia zgodnie z trasą.

### Ranking ELO (decyzja F2: w MVP)

- **Kto:** każdy gracz, **goście też** — ich mecze i tak się liczą.
  Ranking ma filtr „tylko z kontem". Gracze scaleni i usunięci
  (`merged_into_player_id`, `deleted_at`) nie mają własnej pozycji.
- **Które mecze:** `finished` X01 z co najmniej 2 graczami. Przerwane
  (`abandoned`) i trening „X01 solo" — nie. Wszystkie warianty (301/501/701/
  własny, dowolne in/out, sety) liczą się do **jednego** ELO (ustawienie
  planu — osobne ELO per wariant tylko na życzenie właściciela). Mecz
  mieszany zestawami liczy się normalnie: ELO jest gracza, nie zestawu.
- **Wynik meczu → miejsca:** wygrane sety malejąco, potem wygrane legi;
  równe = remis. Zwycięzca meczu jest zawsze pierwszy.
- **3–4 graczy — parami wg miejsc** (decyzja właściciela): mecz na n graczy
  = n·(n−1)/2 pojedynków; wyżej w tabeli = wygrana (1), równo = remis (0,5).
  Zmiana gracza = suma po rywalach `K/(n−1) · (S − E)`, więc mecz na 4 nie
  waży 3× więcej niż mecz 1 na 1.
- **Wzór (ustawienia planu):** start 1500, `E = 1 / (1 + 10^((Rb − Ra)/400))`,
  `K = 32` przez pierwsze 10 meczów gracza (ELO „wstępne", w rankingu
  z tyldą „~1540"), potem `K = 20`. Stałe w jednym miejscu
  (`services/elo.py`), z testami.
- **Liczone od nowa z historii, bez kolumny w bazie**: czysta funkcja
  `elo.replay(mecze)` po zakończonych meczach w kolejności `finished_at`,
  `id`. Dzięki temu nic nie trzeba poprawiać po: cofnięciu lotki, meczu
  zsynchronizowanym później z trybu offline (wpada na swoje miejsce
  w historii), scaleniu gości (mecze liczą się graczowi docelowemu; para,
  w której po scaleniu obaj to ten sam gracz, jest pomijana), przejęciu
  gościa, usunięciu konta (gracz zostaje gościem z ELO). Setki czy tysiące
  meczów to milisekundy; cache w pamięci dopiero, gdy zabraknie.
- **UI:** zakładka Gracze → ranking (ELO, mecze, zmiana z 30 dni); profil →
  ELO i wykres w czasie; podsumowanie meczu → zmiana ELO każdego gracza
  („+12"). Później: szansa wygranej wg ELO na ekranie ustawień meczu.
- **Nadużycia:** mecz liczy się od razu i może go wpisać każdy (B5), więc
  zmyślony mecz zmieni ranking. Na pilot to akceptowalne: admin może zmienić
  status meczu na `abandoned` (z wpisem w logu), ELO przelicza się samo.

### Per gra treningowa

| Gra | Statystyki |
|---|---|
| Dookoła zegara | lotki do ukończenia (najlepsza, średnia, trend), % trafień per liczba, najsłabsze liczby, osobno per wariant |
| Celność na polu | % trafień w cel, % „dobra liczba, zły pierścień", % pudeł w lewo/prawo (sąsiedzi na tarczy), najdłuższa seria, z tarczą: przesunięcie środka grupy i rozrzut w mm |
| Bob's 27 | wynik końcowy (najlepszy, średni), % ukończonych gier, gdzie najczęściej odpada, % trafień per double |
| Punktowanie | średnia 3-lotkowa, % T20, 60+/100+/140+/180, najsłabsza wizyta, rozrzut wizyt (odchylenie) |
| Checkout | % sukcesu per zakres, lotki na zamknięcie, najwyższy poziom w 121, % trafień doubli |
| X01 solo | lotki na lega, średnia, checkout % |

### Per zestaw

Porównanie obok siebie (2–3 zestawy, układy albo elementy — §4): średnia,
% T20, % doubli, lotki na lega; z tarczą — skupienie grupy. Porównanie
uczciwe tylko na podobnej liczbie lotek — UI pokazuje liczbę lotek przy
każdej wartości.

Liczone na żywo z tabeli lotek (gracz rzucający dużo: ~1000 lotek dziennie
≈ 365 tys. wierszy rocznie — SQLite da radę); cache dopiero gdy zabraknie.

## 9. Turniej — zaślepka

Na teraz: zakładka „Turniej — wkrótce". W modelu zostawiamy `match.
tournament_id` (NULL). Kierunek potwierdzony przez właściciela (G5):
drabinka **single elimination**, mecze tylko 2-osobowe, format per runda
(np. first to 3, finał first to 5), wolne losy przy liczbie graczy ≠ 2ⁿ,
rozstawienie wg ELO albo losowanie. Mecze turniejowe liczą się do ELO jak
zwykłe. Karty F7 powstają po MVP.

## 10. Model danych (szkic)

```
user(id, email, password_hash, google_sub, created_at)
player(id, nick, nick_norm UNIQUE, user_id UNIQUE NULL, created_by_user_id,
       avatar_version NULL,
       prefs JSON,              -- trasa: 9-dart, big fish, bull, doubly…
       merged_into_player_id NULL, created_at, deleted_at NULL)
player_log(id, player_id, action[rename|delete|restore|merge|claim],
           before JSON, after JSON, by_user_id, at)
player_merge(id, from_player_id, into_player_id, moved_rows JSON,
             by_user_id, at, undone_at NULL)
component(id, player_id, kind[barrel|shaft|flight|point|accessory],  -- magazyn
          brand, model, weight_g, length_mm, attrs JSON, notes,
          retired_at NULL, created_by_user_id, created_at)
dart_set(id, player_id, name, weight_g NULL, notes, is_default,
         archived_at NULL, created_by_user_id)
set_slot(id, set_id, slot[barrel|shaft|flight|point|accessory],
         component_id, from_at, to_at NULL, by_user_id)   -- historia slotu
match(id, rules JSON, status[in_progress|finished|abandoned],   -- tylko X01
      winner_player_id, tournament_id NULL, created_by_user_id,
      started_at, finished_at)
match_player(match_id, seat, player_id)     -- PK (match_id, seat); bez UNIQUE
                                            -- (match_id, player_id) — scalenie, B8
leg_place(leg_id, seat, player_id, place)   -- tylko przy rules.leg_end = placements
leg(id, match_id, set_no, leg_no, starter_player_id, winner_player_id,
    started_at, finished_at)
leg_player_set(leg_id, seat, player_id, set_id)  -- zestaw gracza w tym legu (obowiązkowy)
training_session(id, player_id, set_id, game_type, config JSON, status,
                 summary JSON, started_at, finished_at, entered_by_user_id)
dart(id, leg_id NULL, training_id NULL, player_id, set_id NULL,
     visit_no, dart_no, seg[0-20,25], ring[S|D|T|MISS], points,
     x_mm NULL, y_mm NULL, target_seg NULL, target_ring NULL,
     target_inferred BOOL, is_bust, remaining_before NULL,
     input_mode[keys|board|kbd], client_seq, entered_by_user_id, created_at)
usage_daily(…)   -- kopia z fit
```

ELO nie ma tabeli ani kolumny — liczy się z historii meczów (§8).

## 11. Krok „Statystyki" (`/usage`, admin)

Adopcja: konta, goście, przejęcia gości, scalenia i przywrócenia gości, zestawy, mecze/dzień (liczba
graczy, wariant), treningi per gra, PWA (wejścia w trybie `standalone` vs
przeglądarka), gracze z awatarem ze zdjęcia, wejścia w ranking ELO. Funkcjonowanie: nieudane
zmniejszenie zdjęcia w przeglądarce i odrzucone wysyłki awatara (jak
`photo_resize_fail` w fit), **odsetek cofnięć na 100 lotek** (miara
pomyłek przy wpisywaniu — porównanie klawiatury i tarczy), średni czas
wpisania lotki, przerwane mecze, błędy zapisu lotki (kolejka / powtórki
`client_seq`).

## 12. Prywatność (`/prywatnosc` od pierwszego dnia)

- Jawne dla wszystkich zalogowanych: nick, awatar, zestawy, statystyki,
  ELO i miejsce w rankingu, historia meczów i treningów. Niejawne: e-mail,
  hasło.
- Awatar: zdjęcie (często twarz) widoczne dla wszystkich zalogowanych;
  metadane EXIF (w tym lokalizacja) usuwane przy zapisie; trzymamy do
  usunięcia przez gracza albo do usunięcia konta; admin może usunąć.
- Goście: nick wpisany przez osobę trzecią = dane osobowe tej osoby.
  Zbieramy **tylko nick** (bez zdjęcia — decyzja G1), usuwamy na prośbę
  (mail do admina).
- Usunięcie konta (decyzja B6): kasujemy e-mail, hasło, `google_sub`
  i awatar; gracz **zostaje jako gość** z nickiem, historią, zestawami
  i magazynem — można dalej z nim grać, statystyki przeciwników się nie
  zmieniają, a jako gościa może go edytować każdy zalogowany. Ekran
  potwierdzenia usunięcia mówi to wprost. Zatarcie nicku (np. „Usunięty
  gracz #n") — na prośbę, mailem do admina (prawo do usunięcia danych).
- Logowanie przez Google: Google dostaje informację o logowaniu do darta,
  my dostajemy od Google tylko e-mail i identyfikator konta (`sub`) — ten sam
  zapis co w nocie fit.
- Poza Google brak odbiorców zewnętrznych (brak LLM, brak integracji) →
  brak zgód poza akceptacją noty.

### Znaczniki „(wkrótce)" w nocie — kto je zdejmuje

Karta, która uruchamia funkcję, zdejmuje jej znacznik w tym samym commicie
(CLAUDE.md). Przeniesienie albo zdjęcie znacznika to nie nowe dane, odbiorca
ani cel — bez nowej `PRIVACY_VERSION`.

| Znacznik | Karta |
|---|---|
| „Nick zmienisz sam w profilu (wkrótce)" | T09.1 |
| „Goście (wkrótce)" w nagłówku | T09.1 — znacznik przechodzi na zdanie o scalaniu i usuwaniu gości (decyzja B7, 2027-01-01) |
| „(wkrótce)" przy scalaniu i usuwaniu gości | T09.3 |
| „Dane gry (wkrótce)" | T11.1 — pierwsze dane gry: zestawy i elementy |
| „Awatar ze zdjęcia (wkrótce, opcjonalnie)" | T10 — zostaje „opcjonalnie" |
| „Przycisk usunięcia konta (wkrótce)" | T09.4 |
| zdanie objaśniające znaczniki (początek noty) | ostatnia z kart powyżej |

T20 (współrzędne x/y lotki) — rekomendacja planu: nowa treść noty i nowa
`PRIVACY_VERSION`; autor karty T20 pyta właściciela.

## 13. Fazy (złożoność w skali z TODO.md fit: 1 = chwila, 10 = tygodnie)

| Faza | Zakres | Złożoność |
|---|---|---|
| F0a | **najpierw**: DNS, VM, Caddy, systemd, CI/deploy, strona „wkrótce" w kolorach tarczy, karta na `krasnal.cc` (T01–T03) | 3 |
| F0b | utwardzenie, nota `/prywatnosc`, konta, powłoka UI + PWA, `/usage` (T04–T08) | 4 |
| F1 | gracze: nick, goście, lista graczy, profil publiczny, awatar ze zdjęcia | 4 |
| F2 | zestawy: sloty, historia elementów, autouzupełnianie | 4 |
| F3 | mecz X01: silnik + testy, klawiatura, zapis per lotka, cofnij, wznowienie, podsumowanie | 7 |
| F4 | statystyki meczowe + per zestaw, ranking ELO | 6 |
| F5 | 6 treningów + statystyki per gra + mapa pól | 6 |
| F6 | tarcza SVG z lupą, heatmapy, porównanie zestawów | 5 |
| F7 | turniej: drabinka | 6 |
| później | Cricket, podgląd na żywo (SSE), trasa „pod ciebie", Capacitor, treningi wieloosobowe, język angielski | — |

Testy silnika tabelaryczne, przed UI: 9-darter, bust na 1 i na 0 nie na
doublu, double in / master in / master out, 170 i liczby bez zamknięcia,
cofnięcie z przeliczeniem, rotacja zaczynającego w legach i setach, 3–4
graczy w obu trybach końca lega (`first_checkout`, `placements`).

## 14. Implementacja tańszym modelem

Kod będzie pisał tańszy model. Plan jest pisany tak, żeby ten model
**niczego nie musiał decydować** — decyzje zapadają w TODECIDE, zanim
zadanie trafi do implementacji.

### Który model i na jakim wysiłku

| Model | Wysiłek | Do czego |
|---|---|---|
| **Sonnet 5.5** | **medium** | większość zadań: API, modele danych, zestawy, gracze, awatar, statystyki, treningi, UI |
| **Sonnet 5.5** | **high** | tam, gdzie błąd kosztuje najwięcej: **silnik X01**, **podpowiadacz trasy**, zapis meczu (idempotencja, cofanie), gra offline, scalanie gości i usuwanie konta, tarcza, **kopia logowania i utwardzenia**, **wdrożenie** (wspólna VM) |
| **Haiku 5.5** | medium | rzeczy mechaniczne: szablony HTML, CSS z paletą, teksty, dokumenty (DONE, README), ikony ze skryptu. Od T09 żadna karta nie jest czysto mechaniczna (każda ma API albo logikę w JS) — Haiku tylko do porządków i środowiska |
| Gemini | — | nie porównywałem na tym zadaniu — bez rekomendacji wersji; `GEMINI.md` i tak dostanie te same zasady |

Minimum w kartach to Sonnet 5.5. Od 2027-01-01 dostępny jest też
**Sonnet 5.6** — w skali wyżej, więc wykonuje każdą kartę Sonnet 5.5 bez
pytania. Zalecany dla kart z implementacją **high** (T12, T13, T14.x,
T15b.x, T09.3, T09.4, T20); przy „medium" Sonnet 5.5 wystarczy.

Przegląd mocniejszym modelem (Opus, `/code-review`) po **każdej** karcie
(decyzja właściciela 2027-01-01), na poziomie z kolumny „Review" tabeli
niżej: **high** tam, gdzie błąd jest cichy (silniki, statystyki, ELO, zapis
meczu, scalanie, usuwanie, upload), **medium** przy UI i CRUD. Poprawki po
review robi ten sam model i wysiłek co implementacja. Jeśli przy karcie
z implementacją high testy akceptacyjne nie zielenieją po dwóch podejściach
— stop i zgłoszenie; właściciel decyduje, czy przejść na mocniejszy model.
Wpis w DONE.md podaje wynik pełnego pytest („N passed") — bez niego karta
nie jest zrobiona.

### Zasady dla implementującego (są już w `CLAUDE.md` repo — napisane przed T01, bo implementujący czyta je przed pierwszą kartą)

- **Sprawdzenie modelu przed startem (wymóg właściciela).** Pierwsza linia
  każdej karty to rekomendacja `Model: <model> <wysiłek>`. Zanim
  implementujący napisze choć linię kodu, porównuje ją ze sobą:
  - skala modeli: Haiku 5.5 < Sonnet 5.5 < Sonnet 5.6 < Opus; skala wysiłku:
    low < medium < high < xhigh < max;
  - **karta rekomenduje mocniejszy model albo wyższy wysiłek niż ten, który
    pracuje → stop i pytanie do właściciela**: „Karta Txx rekomenduje
    <model, wysiłek>, pracuję jako <model, wysiłek>. Zmieniasz model czy mam
    kontynuować?" — i czeka na odpowiedź;
  - model nie zna swojego wysiłku albo nie ma go w skali (np. Gemini) →
    traktuje to jak rozbieżność i pyta;
  - ten sam albo mocniejszy niż w karcie → pracuje bez pytania;
  - zgoda właściciela dotyczy tej jednej karty, nie następnych.
- `GEMINI.md` to dowiązanie do `CLAUDE.md` — jedne zasady dla każdego modelu.
- **Jedno zadanie = jedna karta `tasks/Txx.md`.** Implementujący czyta
  `CLAUDE.md`, swoją kartę i pliki w niej wskazane — **nie cały PLAN.md**.
- Karta zawiera wszystko: cel, pliki do skopiowania z bilans-kcal (ścieżki
  i co w nich zmienić), pliki do utworzenia, **gotowe testy akceptacyjne**,
  listę „nie ruszaj", definicję „zrobione", model i wysiłek.
- **Testy przed kodem** w silnikach (X01, trasa, treningi, statystyki): karta
  przynosi gotowy plik testów (przykłady liczone ręcznie), implementujący
  pisze kod do zielonego. **Nie zmienia testów akceptacyjnych, żeby
  przeszły** — jeśli test wygląda na błędny, zatrzymuje się i pyta.
- Coś nie wynika z karty → **stop i pytanie**, nie zgadywanie. Decyzji nie
  ma w karcie → to brak w karcie, nie wolna ręka.
- Nie ruszaj (każde zadanie): `middleware.py`, `auth.py` i `deploy/` po ich
  zadaniach (T02 — wdrożenie, T04 — utwardzenie, T06 — konta); migracje tylko addytywne; **żadnych nowych
  zależności, frameworków JS ani bundlerów** (jeden szablon SPA-lite jak
  `mobile.html` w fit); **reguły gry tylko w Pythonie** — jedyny wyjątek to
  licznik offline X01 (`static/x01-offline.js`, §5), który musi przechodzić
  te same przypadki z `tests/x01_cases.json` co silnik Python.
- Konwencje: polecenie „zrób Txx" = zgoda na kod z karty (poza kartą —
  pytanie), **praca na `main` bez gałęzi, commit po każdej istotnej zmianie
  i push bez pytania, gdy pełny pytest jest zielony lokalnie** (decyzja
  właściciela 2027-01-01; suita darta jest mała, a push od T02 = deploy),
  `VERSION` w górę przy każdej zmianie kodu, zrobione zadanie → wpis
  w DONE.md. **Wyjątek — tor silników** (decyzja G8, 2027-01-01): T12,
  T13, T15b.1, T17.1, T17.2 i T16.1 idą na gałęzi `engines` w osobnym
  worktree, równolegle z resztą, i trafiają na `main` fast-forwardem po
  rebase; zasady w CLAUDE.md, etapy w TODO.md.
- **Odpowiedniki OpenAI** (decyzja właściciela 2027-01-01): Sonnet 5.5
  medium = GPT-6 wysoki, Sonnet 5.5 high = GPT-6 bardzo wysoki, Haiku 5.5
  medium/high = GPT-6 średni, Haiku 5.5 low = GPT-6 lekki — tabela
  w CLAUDE.md.
- **Tylko język polski** (decyzja G3): teksty wprost w szablonach, jak
  w fit — bez słownika tłumaczeń (i18n). Nazwy w kodzie po angielsku.
- Zadanie ma być małe: do ~400 linii zmian. Większe dzielimy na karty.

### Karty zadań

Karty powstają przed startem fazy (pisze je mocniejszy model, po
rozstrzygnięciu pytań z TODECIDE, od których zależą); gotowe leżą w
`tasks/`, indeks w `TODO.md`. **Zrobione: T01–T08 z T06b** (2027-01-01,
fazy 0a i 0b — `dart.krasnal.cc` na produkcji z kontami, powłoką i
`/usage`, wersja 5.0.0).

**Karty od T09 — podział i kolejność** (decyzje G6 i G7, 2027-01-01):
T09, T11, T14, T15, T15b, T16 i T17 w pierwotnym zakresie przekraczały
~400 linii, więc są podzielone (numer z kropką = część dawnej karty);
dochodzą nowe karty **T13b** (preferencje trasy — nikt nie robił panelu
`player.prefs`) i **T17.3** (API treningów — T17 to silnik, T18 to UI).
Wiersze od T09.1 idą **w kolejności realizacji**: najpierw najkrótsza droga
do pierwszego meczu na produkcji, zaraz po nim trening (T17.3, T18 —
decyzja właściciela 2027-01-01), potem reszta. Twarde są tylko zależności
z kolumny „Zależy od". Czyste silniki (T12, T13, T15b.1, T17.1, T17.2,
T16.1) idą osobnym torem na gałęzi `engines`, równolegle z resztą (G8) —
etapy obu torów w TODO.md. Stare odwołania „T09" i „T15b" w komentarzach kodu
oznaczają odpowiednią część (np. `deleted_at` → T09.2, scalenie → T09.3,
usunięcie konta → T09.4, cache w `sw.js` → T15b.2).

| Karta | Zakres | Zależy od | Implementuje (model / wysiłek) | Pisze kartę | Review (Opus) |
|---|---|---|---|---|---|
| T01 | szkielet + strona „Dart Krasnal — wkrótce" na `/` w kolorach tarczy: `pyproject.toml`, `config.py` (`DART_*`), `main.py`, `conftest.py` + test strony, `VERSION` 0.1.0, `VERSIONING.md`, `.gitignore`, `.env.example`, `README.md`; bez kont i bez bazy (`CLAUDE.md` + `GEMINI.md` już są) | G2 ✓ (nazwa), logo §2 | Sonnet 5.5 medium | Opus 5.5 ✓ | — |
| T02 | wdrożenie: `deploy/*`, workflow, `setup-vm.sh` z trzema zmianami (§1), dopisywanie bloku Caddy przez testowany `caddy-add-site.sh`, health check na `/`, kroki ręczne właściciela w `deploy/README.md` | T01 | Sonnet 5.5 **high** | Opus 5.5 ✓ | — |
| T03 | karta „Dart Krasnal" na `krasnal.cc` — **w repo bilans-kcal** (`deploy/landing/index.html`, zasady i `VERSION` bilans-kcal) | G2 ✓, logo §2, T02 na produkcji | Haiku 5.5 medium | Opus 5.5 ✓ | — |
| T04 | utwardzenie: `middleware.py`, `install_hardening`, testy z fit | T01 | Sonnet 5.5 **high** | Opus 5.5 ✓ | — |
| T05 | `/prywatnosc` z §12 — **tekst czyta właściciel przed wdrożeniem**; musi być na produkcji przed kontami | B6 ✓, G1 ✓ | Haiku 5.5 medium | Opus 5.5 ✓ | — |
| T06 | konta z hasłem: `db.py` z `_migrate`, modele `User` + `Player`, `auth.py`, `routers/auth.py` (rejestracja z nickiem), start odmawia bez `DART_SECRET_KEY`; `/` od teraz za logowaniem | A ✓, B1 ✓, T04, T05 | Sonnet 5.5 **high** | Opus 5.5 ✓ | — |
| T06b | logowanie Google (`routers/oidc.py`) i ekran „Wybierz nick" dla kont Google bez gracza (wydzielone z T06 — rozmiar karty) | T06 | Sonnet 5.5 **high** | Opus 5.5 ✓ | — |
| T07 | powłoka UI: szablon z zakładkami (Mecz, Trening, Statystyki, Gracze, Turniej — zaślepka), paleta CSS, PWA (manifest, `sw.js`, `routers/pwa.py`), skrypt ikon | logo §2, T06b | Haiku 5.5 medium | Opus 5.5 ✓ | — |
| T08 | `/usage` (kopia z fit, zdarzenia darta) | T07 | Sonnet 5.5 medium | Opus 5.5 ✓ | — |
| T09.1 | gracze i goście: zakładka Gracze — lista (gość z dopiskiem), profil publiczny, zmiana własnego nicku, dodanie gościa, zmiana nicku gościa z `player_log` | B ✓ | Sonnet 5.5 medium | Opus 5.5 high | medium |
| T11.1 | zestawy — backend: `component`, `dart_set`, `set_slot` z historią od–do, schemat `attrs` per rodzaj, uprawnienia (swoje — właściciel, gościa — każdy), zestaw z samą nazwą, autouzupełnianie marka/model, funkcja „układ zestawu w chwili t" | C ✓, T09.1 | Sonnet 5.5 medium | Opus 5.5 high | medium |
| T12 | **silnik X01** (`games/x01.py`); testy akceptacyjne jako `tests/x01_cases.json` + loader w pytest | D ✓ | Sonnet 5.5 **high** | Opus 5.5 high | high |
| T13 | **podpowiadacz trasy** (`games/route.py`) + testy z §5, test czasu liczenia | D ✓, E ✓, T12 | Sonnet 5.5 **high** | Opus 5.5 **xhigh** | high |
| T14.1 | mecz API — rdzeń: tabele meczu (klucze po `seat`, B8), `POST /api/matches`, `GET` (stan + trasa), `POST …/darts` z `client_seq`, stan = funkcja listy lotek | T11.1, T12, T13 | Sonnet 5.5 **high** | Opus 5.5 high | high |
| T14.2 | mecz API — korekty: cofnij, poprawka lotki w bieżącym legu, blokada zakończonego lega i odblokowanie, zmiana zestawu między legami, `abandon`, wznowienie na innym urządzeniu | T14.1 | Sonnet 5.5 **high** | Opus 5.5 high | high |
| T15.1 | UI: start meczu — gracze (+ gość na miejscu), zestawy (+ nowy zestaw samą nazwą), reguły, kolejność / losowanie | T14.1 | Sonnet 5.5 medium | Sonnet 5.5 high | medium |
| T15.2 | UI: ekran gry — klawiatura w kolorach tarczy, tablica, trasa, szybki rząd, toast „Cofnij", wibracja, Wake Lock, klawiatura fizyczna, podsumowanie meczu | T14.2, T15.1 | Sonnet 5.5 medium | Sonnet 5.5 high | medium |
| T17.3 | treningi — API: `training_session`, lotki z celem, `client_seq`, cofnij, koniec, `summary`; tabele treningu do rejestru scalania dopisze T09.3 (idzie później) | T17.2, T14.2 (wzór) | Sonnet 5.5 medium | Opus 5.5 high | high |
| T18 | UI treningów | T17.3 | Sonnet 5.5 medium | Sonnet 5.5 high | medium |
| | **kamień milowy: pierwszy mecz na produkcji** — smoke z testerami | | | | |
| T13b | preferencje trasy: API `player.prefs` + panel w profilu (kolejność preferencji, ulubione doubly, przełączniki trasy) | T09.1, T13 | Sonnet 5.5 medium | Sonnet 5.5 high | low |
| T15b.1 | licznik offline: `static/x01-offline.js`, `node tests/js/x01_offline.test.mjs` na `x01_cases.json`, krok `node` w jobie `test` workflow (**karta wprost pozwala zmienić workflow**) | T12 | Sonnet 5.5 **high** | Opus 5.5 high | high |
| T15b.2 | gra bez sieci (wpis bez czekania — wydzielony do T15b.2a, 2027-01-01): kolejka w IndexedDB, cache powłoki w `sw.js`, dosyłanie, przeliczenie na serwerze, rozbieżność do `/usage` | T14.2, T15.2, T15b.1 | Sonnet 5.5 **high** | Opus 5.5 high | high |
| T09.2 | usuwanie gości i admin graczy: usunięcie gościa (`deleted_at` + log); widok admina — przywracanie, przejęcie gościa przez puste konto, podgląd `player_log` | T09.1 | Sonnet 5.5 medium | Opus 5.5 high | high |
| T09.3 | scalanie gości i cofnięcie (`player_merge.moved_rows`), rejestr kolumn gracza (także tabele treningu z T17.3) + test metadanych (§3), przejęcie gościa przez konto, które już grało | T09.2, T14.2 | Sonnet 5.5 **high** | Opus 5.5 high | high |
| T10 | awatar: upload, Pillow + pillow-heif (**karta dopisuje te zależności**; po pierwszym deployu właściciel sprawdza OOM na VM bez swapu), limit, WebP 256 px bez EXIF, serwowanie z wersją, inicjały; gość → 403 | G1 ✓, T09.1 | Sonnet 5.5 medium | Sonnet 5.5 high | high |
| T09.4 | usunięcie konta → gość: przycisk z potwierdzeniem; kasuje e-mail, hasło, `google_sub`, awatar i sesję (karta mówi, czego w `auth.py` wolno użyć) | B6 ✓, T09.1, T10 | Sonnet 5.5 **high** | Opus 5.5 high | high |
| T11.2 | UI zestawów i magazynu: zakładki Zestawy i Magazyn, „Wymień", historia slotu, „Dodaj taki sam" | T11.1 | Sonnet 5.5 medium | Sonnet 5.5 high | medium |
| T16.1 | statystyki meczowe — silnik `services/stats.py` (testy na ręcznie policzonych legach): średnie, first 9, checkout %, lotki na lega, 180/171+/…, busty, bilans, h2h, per zestaw / układ / element, mecz mieszany | F ✓, T14.2, T11.1 | Sonnet 5.5 medium | Opus 5.5 high | high |
| T16.2 | statystyki meczowe — API i UI: zakładka Statystyki, filtry, rekordy osobiste | T16.1 | Sonnet 5.5 medium | Sonnet 5.5 high | medium |
| T16b | **ELO**: `services/elo.py` (`replay`, testy: 1500 vs 1500 → ±16, remis, 3–4 graczy parami, kolejność po `finished_at`, późna synchronizacja offline, scalenie gości, `abandoned` i solo pominięte), ranking z filtrem, ELO i wykres w profilu, zmiana w podsumowaniu meczu, admin: mecz → `abandoned`; na granicy 400 linii — autor karty może ją podzielić | F2 ✓, T14.2, T09.3 | Sonnet 5.5 medium | Opus 5.5 high | high |
| T17.1 | treningi — silnik 1 (jednoosobowe, G4 ✓): rejestr gier + Dookoła zegara, Celność na polu, Bob's 27 | G4 ✓ | Sonnet 5.5 medium | Opus 5.5 high | medium |
| T17.2 | treningi — silnik 2: Punktowanie, Checkout (z trybem 121), X01 solo na `x01.py` | T12, T17.1 | Sonnet 5.5 medium | Opus 5.5 high | medium |
| T19 | statystyki treningowe + mapa pól | F ✓, T17.3, T16.1 | Sonnet 5.5 medium | Sonnet 5.5 high | medium |
| T20 | tarcza SVG z lupą, zapis x/y; nota — §12 | E1 ✓, T15.2 | Sonnet 5.5 **high** | Opus 5.5 high | medium |
| T21 | heatmapy, porównanie zestawów | T20, T16.1 | Sonnet 5.5 medium | Sonnet 5.5 high | medium |
| T22 | turniej: drabinka | G5 ✓, T16b | później | Opus 5.5 high | — |


**Kto pisze kartę** (decyzja 2027-01-01): karta niesie testy akceptacyjne,
na których opiera się tańszy model, więc jej autor jest mocniejszy niż
implementujący. Opus tam, gdzie błąd w teście kosztuje najwięcej (silniki,
bezpieczeństwo, dane), Sonnet 5.5 high przy UI i prostych agregatach.
Przy T01–T05 autor sprawdzał testy na prototypie. **Od T06 bez
prototypu** (decyzja właściciela 2027-01-01): drogi model pisze tylko
kartę (opis, fragmenty, testy), tańszy ją wykonuje i sam uruchamia testy —
test, który wygląda na błędny, zgłasza właścicielowi, zamiast go zmieniać.
**Drogi model wraca na code review** gotowej zmiany po każdej karcie.
Model w pierwszej linii karty to rekomendacja i punkt odniesienia —
właściciel decyduje, kto kartę wykonuje.

### Wzór karty `tasks/Txx.md`

```
Model: <Sonnet 5.5 high | …>   ← najpierw porównaj ze sobą; wyższa → stop i pytanie
# Txx — <tytuł>
Zależy od: <Txx, decyzje>
## Cel (2–3 zdania)
## Kopiuj z bilans-kcal
- <ścieżka> → <ścieżka w dart>: <co zmienić: prefiks env, nazwy, co usunąć>
## Utwórz
- <ścieżka>: <co ma zawierać>
## Testy akceptacyjne (gotowe — nie zmieniaj)
- tests/test_xx.py: <przypadki wejście → wynik>
## Nie ruszaj
- <pliki i zachowania>
## Zrobione, gdy
- pytest tests/test_xx.py zielony · VERSION podniesiony · wpis w DONE.md ·
  commit (bez pusha)
```

