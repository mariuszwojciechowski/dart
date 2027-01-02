# TODO — karty zadań

Kolejność i zakres: [PLAN.md](PLAN.md) §14 („Karty zadań"). Karta z plikiem
w `tasks/` jest gotowa do realizacji; pozostałe pisze mocniejszy model przed
startem fazy. **Zanim zaczniesz: sprawdź model z pierwszej linii karty**
([CLAUDE.md](CLAUDE.md)).

Fazy 0a i 0b (T01–T08 z T06b) zakończone 2027-01-01 — [DONE.md](DONE.md).

## Krok 0 — przed T09.1

Lokalne testy działają (właściciel, 2027-01-01): na Macu z Intelem bcrypt
tylko z gotowej paczki — `.venv/bin/pip install --only-binary bcrypt -e . pytest httpx`,
potem `.venv/bin/python -m pytest -q`. Bez zielonego wyniku nie wolno pushować.

Poprawki po review T04–T08 zakończone; szczegóły T08c są w [DONE.md](DONE.md).

## Dwa tory (decyzja G8)

- **Tor A — `main`**: karty, które zmieniają aplikację (`main.py`,
  `app.html`, `models.py`, `db.py`, `usage.EVENTS`). Po kolei.
- **Tor B — gałąź `engines`** w worktree `/Users/admin/git/dart-engines`:
  czyste silniki i licznik JS. Po kolei, ale równolegle z torem A. Zasady
  (własne `.venv`, rebase, `VERSION`, push na `main`) — CLAUDE.md, „Tor
  silników".

Karty piszemy na `main`; tor B bierze je przez `git rebase origin/main`.

### Tor B — przygotowanie (raz)

Zrobione 2027-01-01 — worktree `/Users/admin/git/dart-engines` na gałęzi
`engines` istnieje. Na start karty tylko `git fetch && git rebase origin/main`
(CLAUDE.md). Od zera, gdyby worktree zniknął:

```bash
git -C /Users/admin/git/dart worktree add /Users/admin/git/dart-engines -b engines origin/main
cd /Users/admin/git/dart-engines
python3.12 -m venv .venv
.venv/bin/pip install --only-binary bcrypt -e . pytest httpx
.venv/bin/python -m pytest -q
```

### Etapy

| Etap | Tor A — `main` | Tor B — `engines` |
|---|---|---|
| 1 | T09.1 ✓ → T11.1 ✓ → T11.1b ✓ → T12b ✓ → T11.1c ✓ | T12 ✓ → T13 ✓ |
| | T14.1 może ruszać (T11.1b i T11.1c są na `main`) | |
| 2 | T14.1 ✓ → T14.2 ✓ → T15.1 ✓ → T15.2 ✓ → **pierwszy mecz na produkcji** — smoke z testerami | T15b.1 ✓ → T17.1 ✓ → T17.2 ✓ |
| | T14.3 (poprawki po review) — przed T17.3 | T17.2b (Bob's 27) — przed T16.1 |
| 3 | T14.3 ✓ → T15.3 ✓ → T14.4 ✓ → T15b.2a ✓ → T17.3 ✓ → T18 ✓ → T13b ✓ → T13c ✓ | T17.2b ✓ → T17.2c ✓ → T16.1 ✓ |
| | **T15.4** → **T17.4** (poprawki po review) → T15b.2 → T09.2 → T10 → T09.3 ✓ → T09.4 ✓ → T07.1 ✓ → T11.2 ✓ | T16b.1 ✓ → T20.1 ✓ → T19.1 ✓ → T21.1 ✓ → T09.5 ✓ |
| 4 | T16b ✓ → T09.6 ✓ → T18.1 ✓ → T16b.3 ✓ → T16.2 ✓ → T19 ✓ → T20 ✓ → T16.2b ✓ → T21 ✓ → T16.2c ✓ → T21.2 ✓ | T16.2a ✓ → T19a ✓ → T20a ✓ → T20.2 ✓ |
| 4b (uwagi z pierwszych gier) | **T24.1 → T24.2 → T24.3 → T25** | — |
| 5 (po MVP) | T22.1 (po T22a) → T22.2 → T23 (po T23a) | T22a → T23a |

Zależności między torami: T16.2 rusza, gdy T16.2a jest na `main`; T19 —
gdy T19a i T16.2; T20 — gdy T20a i T18.1; T21 — gdy T20 i T21.1.
Tor A po T18.1 czeka na T16.2a, jeśli tor B jeszcze jej nie wypchnął.
Etap 4b idzie na torze A przed etapem 5 (uwagi właściciela 2027-01-02: psują zwykłą grę); tor B robi w tym czasie T22a i T23a.
Etap 5: T22.1 rusza, gdy T22a jest na `main` i T25 jest zrobiona; T23 — gdy T23a i T22.2.

**Blokady** (karty nienapisane albo wstrzymane): brak.

## Karty

Gotowe w `tasks/` (2027-01-02): tor A — T24.1, T24.2, T24.3, T25, T22.1, T22.2, T23; tor B — T22a, T23a.
MVP zamknięte 2027-01-02: pełny pytest 716 passed.

Każda karta w osobnej sesji. Po każdej partii — review Opusem
(`/code-review`) i karty poprawek.

| Karta | Zakres | Implementuje | Tor |
|---|---|---|---|
| T24.1 | ekran gry bez skoków: układ, N-darter, ukryty pasek, ←, dymki, przełącznik tarczy | Sonnet 5.5 medium | A |
| T24.2 | treningi z jednym celem: cztery pola, historia kropkami (po T24.1) | Sonnet 5.5 medium | A |
| T24.3 | podsumowanie meczu ze statystykami; unieważnianie w panelu admina | Sonnet 5.5 high | A |
| T25 | Sprzęt: przebudowa Magazynu | Sonnet 5.5 high | A |
| T22a | drabinka turnieju — silnik | Sonnet 5.5 medium | B |
| T23a | wykresy w czasie — serwis | Sonnet 5.5 medium | B |
| T22.1 | turniej — model, serwis, API (po T22a) | Sonnet 5.5 high | A |
| T22.2 | turniej — zakładka i drabinka | Sonnet 5.5 medium | A |
| T23 | wykresy w czasie — API i UI (po T23a) | Sonnet 5.5 medium | A |

Odpowiedniki GPT-6 dla kolumny „Implementuje" — CLAUDE.md, skala modeli.

## Partie pisania kart

Jedna sesja = jeden model i jeden wysiłek. Karty piszemy tuż przed użyciem,
po przeczytaniu kodu, na którym stoją.

| Partia | Kiedy | Karty | Model / wysiłek | Tor |
|---|---|---|---|---|
| K1 | wykonana | T12 | Opus high | B |
| K2 | wykonana | T13 | Opus **xhigh** | B |
| K3 | zakończona 2027-01-01 | T09.1, T11.1 | Opus high | A |
| K4 | wykonana 2027-01-01 | T15b.1, T17.1, T17.2 | Opus high | B |
| K5 | wykonana 2027-01-01 | T14.1, T14.2 | Opus high | A |
| K6 | wykonana 2027-01-01 (Opus high) | T15.1, T15.2, T13b | Sonnet 5.5 high | A |
| K7 | wykonana 2027-01-01 | T16.1 | Opus high | B |
| K8 | wykonana 2027-01-01 | T15b.2 | Opus high | A |
| K9 | wykonana 2027-01-01 | T09.2, T09.3, T09.4 | Opus high | A |
| K9b | wykonana 2027-01-01 (Opus high) | T10, T11.2 | Sonnet 5.5 high | A |
| K10 | T16b.1 wykonana 2027-01-01; T16b po T09.3 | T16b.1, T16b | Opus high | A |
| K10b | wykonana 2027-01-01 (Opus high) | T16.2 | Sonnet 5.5 high | A |
| K11 | wykonana 2027-01-01 | T17.3 | Opus high | A |
| K11b | wykonana 2027-01-01 (Opus high) | T18 | Sonnet 5.5 high | A |
| K11c | wykonana 2027-01-01 (Opus high) | T19.1, T19 | Sonnet 5.5 high | A |
| K12 | T20, T20.1 wykonane 2027-01-01 | T20.1, T20 | Opus high | A |
| K12b | T21.1 wykonana 2027-01-01; T21 po T20 | T21.1, T21 | Sonnet 5.5 high | A |
| K13 | wykonana 2027-01-01 (po review T14.3–T13c) | T15.4, T17.4 | Opus high | A |
| K14 | wykonana 2027-01-01 (po review T15.4–T15b.2) | T17.5 | Opus high | A |
| K15 | wykonana 2027-01-02 (po review T09.2–T09.3) | T09.5, T16b | Opus high | A |
| K16 | wykonana 2027-01-02 (podział T16.2, T19, T20) | T16.2a, T19a, T20a, T18.1 | Opus high | B |
| K17 | wykonana 2027-01-02 (po review T09.4–T07.1) | T09.6 | Opus high | A |
| K18 | wykonana 2027-01-02 (po review T16b) | T16b.3 | Opus high | A |
| K19 | wykonana 2027-01-02 (po review T16.2a–T20a) | T16.2b | Opus high | A |
| K20 | wykonana 2027-01-02 (decyzja T20.1 Q1) | T20.2 | Opus high | B |
| K21 | wykonana 2027-01-02 (po review T19–T20, bez poprawek) | T21 | Opus high | A |
| K22 | wykonana 2027-01-02 (decyzja: lotki na lega per wariant) | T16.2c | Opus high | A |
| K23 | wykonana 2027-01-02 (po review T21) | T21.2 | Opus high | A |
| K24 | wykonana 2027-01-02 (etap 5, decyzje właściciela: turniej, wykresy) | T22a, T22.1, T22.2, T23a, T23 | Opus high | A, B |
