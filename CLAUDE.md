# Dart Krasnal — kontekst dla sesji

`GEMINI.md` to dowiązanie do tego pliku: jedne zasady dla każdego modelu.

Aplikacja do darta pod **https://dart.krasnal.cc**: mecze X01 (1–4 graczy,
liczone lotka po lotce, z podpowiedzią trasy), treningi, statystyki per
gracz i per zestaw lotek, ranking ELO. Krewna Fit Krasnala (repo
`bilans-kcal`): ten sam stos i to samo wdrożenie, ale osobne repo, proces,
baza i konta. Kontakt i konto admina: **krasnal@krasnal.cc**.

## Zanim napiszesz linię kodu — sprawdź model (wymóg właściciela)

Pierwsza linia każdej karty `tasks/Txx.md` to `Model: <model> <wysiłek>`.
Porównaj ją ze sobą:

- skala modeli: Haiku 5.5 < Sonnet 5.5 < Sonnet 5.6 < Opus;
  skala wysiłku: low < medium < high < xhigh < max;
- **karta rekomenduje mocniejszy model albo wyższy wysiłek niż twój → stop**
  i pytanie do właściciela: „Karta Txx rekomenduje <model, wysiłek>, pracuję
  jako <model, wysiłek>. Zmieniasz model czy mam kontynuować?" — i czekaj
  na odpowiedź;
- **odpowiedniki OpenAI** (decyzja właściciela 2027-01-01) — sesja na GPT-6
  porównuje kartę ze sobą według tej tabeli; skala poziomów GPT-6: lekki <
  średni < wysoki < bardzo wysoki:

  | Karta mówi | Odpowiednik GPT-6 |
  |---|---|
  | Haiku 5.5 low | GPT-6 lekki |
  | Haiku 5.5 medium albo high | GPT-6 średni |
  | Sonnet 5.5 medium | GPT-6 wysoki |
  | Sonnet 5.5 high | GPT-6 bardzo wysoki |

  Pracujesz na odpowiedniku z tabeli albo wyższym poziomie → pracuj bez
  pytania. Karta rekomenduje coś, czego w tabeli nie ma (Sonnet 5.6, Opus,
  inny wysiłek) → stop i pytanie jak niżej;
- nie znasz swojego wysiłku albo twojego modelu nie ma w skali ani
  w tabeli odpowiedników (np. Gemini) → to też rozbieżność: zapytaj;
- ten sam albo mocniejszy niż w karcie → pracuj bez pytania;
- zgoda właściciela dotyczy tej jednej karty, nie następnych.

## Mapa dokumentów — co czytać, czego nie

| Plik | Kiedy |
|---|---|
| ten plik | zawsze |
| [TODO.md](TODO.md) | indeks kart: która następna, od czego zależy |
| `tasks/Txx.md` | **twoja karta — to jest całe zadanie** |
| [PLAN.md](PLAN.md) | tylko sekcje, które wskazuje karta — **nie czytaj całego** (~900 linii) |
| [TODECIDE.md](TODECIDE.md) | pytania do właściciela — zadaj je, nie odpowiadaj za niego |
| [DONE.md](DONE.md) | co już zrobione |
| `VERSIONING.md` | jak podnieść `VERSION` (powstaje w T01) |
| `design/` | logo (źródło SVG i generator) — nie ruszaj |

## Zasady pracy

- W terminalu lokalnym użyj `python3`; polecenie `python` nie jest dostępne.
- **Jedno zadanie = jedna karta.** Polecenie właściciela „zrób Txx" to zgoda
  na to, co w karcie. Wszystko poza kartą — najpierw pytanie.
- **Coś nie wynika z karty → stop i pytanie**, nie zgadywanie. Brak decyzji
  w karcie to brak w karcie, nie wolna ręka.
- **Testy akceptacyjne z karty są gotowe — nie zmieniaj ich, żeby
  przeszły.** Test wygląda na błędny → stop i pytanie. W silnikach (X01,
  trasa, treningi, statystyki, ELO) testy najpierw, kod do zielonego.
- **Praca na `main`, bez gałęzi** (decyzja właściciela 2027-01-01) —
  z jednym wyjątkiem: tor silników niżej. Commit po każdej istotnej
  zmianie. **Push na `main` bez pytania**, ale dopiero gdy **pełny `pytest`
  jest zielony lokalnie**. Przed pushem `git pull --rebase` — tor silników
  też pushuje na `main`. Od T02 push = wdrożenie na produkcję (CI: testy →
  deploy; czerwony pytest w CI blokuje deploy). Nie ma stagingu.
- **Tor silników — gałąź `engines`** (decyzja właściciela G8,
  2027-01-01). Karty z torem B w [TODO.md](TODO.md) (T12, T13, T15b.1,
  T17.1, T17.2, T16.1) robi się na gałęzi `engines` w osobnym worktree
  `/Users/admin/git/dart-engines`, równolegle z kartami na `main`:
  - karta toru B zmienia tylko swoje pliki (`app/games/`, `app/services/`,
    `static/x01-offline.js`, `static/board.js` — T20a, `tests/`, workflow
    tylko w T15b.1) — **nigdy**
    `main.py`, `app.html`, `models.py`, `db.py` ani `usage.EVENTS`. Karta
    tego wymaga → stop i pytanie;
  - worktree ma **własne `.venv`** (instalacja jak w TODO.md, krok 0).
    `.venv` z `/Users/admin/git/dart` wskazuje pakiet `app` w głównym
    katalogu, więc testy sprawdzałyby kod z `main`, nie z gałęzi;
  - na start karty `git fetch && git rebase origin/main`; push gałęzi nie
    uruchamia CI, więc pełny `pytest` tylko lokalnie w worktree;
  - zrobiona karta idzie na `main` tak: `git fetch && git rebase
    origin/main` → `VERSION` policzony od nowa względem `main` (oba tory go
    podbijają) → w DONE.md oba wpisy, nowszy na górze → pełny `pytest`
    zielony → `git push origin engines:main` (tylko fast-forward; odrzucony
    → rebase i od nowa). To push na `main`, czyli deploy — te same warunki
    co wyżej;
  - na gałęzi `engines` pracuje jedna sesja naraz.
- **Każda zmiana w kodzie podnosi `VERSION`** wg `VERSIONING.md` — część
  „zrobione", nie osobny krok.
- Zrobiona karta: usuń jej wiersz z [TODO.md](TODO.md) i plik
  `tasks/Txx.md`, dopisz wpis **na początek** [DONE.md](DONE.md): data,
  tytuł, do 5 punktów, wersja.
- **Nie dodawaj zależności** poza wymienionymi w karcie. Żadnych
  frameworków JS ani bundlerów: jeden szablon SPA-lite jak `mobile.html`
  w fit, czysty JS.
- **Reguły gry tylko w Pythonie** (`app/games/`, bez importów FastAPI).
  Wyjątki: licznik offline X01 `static/x01-offline.js` (karta T15b.1),
  sprawdzany tymi samymi przypadkami `tests/x01_cases.json` co Python,
  i geometria tarczy `static/board.js` (T20a, decyzja właściciela
  2027-01-02), sprawdzana `tests/board_cases.json` jak `board.py`.
- **Nie ruszaj po ich kartach:** `deploy/` i workflow CI (po T02),
  `app/middleware.py` (po T04), `app/auth.py` i logowanie (po T06 i T08c).
  Migracje bazy tylko addytywne (`db.py:_migrate()`, jak w fit).
- **Tylko język polski** w interfejsie, teksty wprost w szablonach, bez
  i18n. Nazwy w kodzie po angielsku, komentarze po polsku (jak w fit).
- Zadanie do ~400 linii zmian. Większe → pytanie o podział karty.

## Rzeczy nieoczywiste

- **VM jest wspólna** z `fit.krasnal.cc`, `krasnal.cc` i
  `strava.krasnal.cc` (e2-micro, 1 GB RAM). Niczego z nich nie nadpisuj:
  Caddyfile tylko dopisujemy, katalog Pythona uv jest osobny
  (`/opt/uv-python-dart`). Port darta: **8323** (8321 fit, 8322 Pikimocy).
- Prefiks zmiennych środowiskowych: `DART_*`. Lokalnie: `.env` (w
  `.gitignore`), na VM `/etc/dart/env`.
- Jeden worker uvicorn — throttle logowania będzie w pamięci procesu.
- Kod kont to **kopia** z bilans-kcal, nie wspólna biblioteka. Karta mówi,
  który plik i co w nim zmienić.
- `tests/conftest.py` ustawia `DART_DEBUG=1` (bez tego `TestClient` po
  HTTP gubi ciasteczka `Secure` — od T06).
- FastAPI nie odpowiada na `HEAD` na trasach `GET` (405). Sprawdzaj
  adresy przez `curl -fsS -o /dev/null -w '%{http_code}\n'`, nie `curl -I`.

**Nota `/prywatnosc` musi być zgodna z kodem.** Karta, która uruchamia funkcję oznaczoną w nocie `(wkrótce)`, zdejmuje znacznik w tym samym commicie. Nowe dane, nowy odbiorca albo nowy cel = zmiana treści + nowa `PRIVACY_VERSION` (data).

Auth per request: route z danymi wymaga `auth.current_user`; wyjątek `/` sprawdza sesję sam dla health checku `deploy.sh`. Sesja to `user_id` + `sv`; `auth.user_from_session` jest jedynym miejscem, które ją czyta; `auth.end_other_sessions` wylogowuje wszystkie inne przeglądarki (użyć przy zmianie hasła, usunięciu konta — T09.4). Dane gry wskazują `player_id`, nigdy `user_id`.

Cała aplikacja to app/templates/app.html — nowe funkcje lądują w zakładkach i działają przez /api/*. Strony server-rendered są tylko dla logowania, /nick, /prywatnosc i /usage.

Krok „Statystyki" w każdej karcie: nowe zdarzenia do usage.EVENTS i usage.bump tam, gdzie funkcja działa.

## Stan bieżący

Fazy 0a i 0b zakończone (2027-01-01, 5.2.0): `dart.krasnal.cc` na produkcji z deployem z CI jak w fit, utwardzeniem (T04), notą `/prywatnosc` (T05), kontami z hasłem i Google (T06, T06b), powłoką aplikacji z PWA (T07), `/usage` (T08) i poprawkami kont po review (T08c). Karty od T09 są podzielone (T09.1–T09.4, T11.1… — PLAN.md §14, decyzje G6 i G7); kolejność i partie pisania kart w [TODO.md](TODO.md). Prace idą dwoma torami (G8): A na `main` — T09.1, potem T11.1; B na gałęzi `engines` — T12, T13. Pierwsze do napisania są karty T12 (partia K1) i T13 (K2); tory, etapy i partie w [TODO.md](TODO.md).
