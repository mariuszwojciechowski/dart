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
| | **T15.4** → **T17.4** (poprawki po review) → T15b.2 → T09.2 → T10 → T09.3 → T09.4 → T11.2 | T16b.1 → T20.1 → T19.1 → T21.1 |
| 4 | T16.2 → T19 → T20 → T16b → T21 | — |
| po MVP | T22 | — |

Zależności między torami: T19.1 rusza, gdy T17.4 jest na `main`; T19 —
gdy T19.1 i T16.2; T20 — gdy T20.1; T16b — gdy T16b.1 i T09.3; T21 —
gdy T20 i T21.1. T11.2 nie blokuje niczego; T10 blokuje tylko T09.4.

**Blokady** (karty nienapisane albo wstrzymane):
- T16b i T21 nie są napisane — piszemy je po T09.3 (T16b) i T20 (T21),
  bo stoją na ich kodzie.
- T20 nie rusza bez odpowiedzi na pytanie 1 (test portu JS w CI).
- Karty z sekcją „Pytania do właściciela przed startem" czekają na
  odpowiedzi: T15b.2, T09.2, T09.3, T10, T09.4, T20. T16b.1, T20.1 i T16.2
  ruszają bez odpowiedzi (karta mówi, co wtedy).

## Karty

Gotowe w `tasks/` (2027-01-01): tor A — T15.4, T17.4, T15b.2, T09.2, T10,
T09.3, T09.4, T11.2, T16.2, T19, T20; tor B — T16b.1, T20.1, T19.1, T21.1.

Każda karta w osobnej sesji. Po każdej partii — review Opusem
(`/code-review`) i karty poprawek.

| Karta | Zakres | Implementuje | Tor |
|---|---|---|---|
| T15.4 | kolejka lotek: błędy sieci, 401, zmiana meczu | Sonnet 5.5 **high** | A |
| T17.4 | pola lotek treningu X01 solo i checkout + naprawa | Sonnet 5.5 medium | A |
| T15b.2 | gra bez sieci (IndexedDB, `sw.js`) | Sonnet 5.5 **high** (lepiej 5.6) | A |
| T09.2 | usuwanie gości, admin graczy | Sonnet 5.5 medium | A |
| T10 | awatar | Sonnet 5.5 medium | A |
| T09.3 | scalanie gości | Sonnet 5.5 **high** | A |
| T09.4 | usunięcie konta → gość | Sonnet 5.5 **high** | A |
| T11.2 | UI zestawów i magazynu | Sonnet 5.5 medium | A |
| T16.2 | statystyki meczowe — API i UI | Sonnet 5.5 medium | A |
| T19 | statystyki treningowe + mapa pól — API i UI | Sonnet 5.5 medium | A |
| T20 | tarcza SVG z lupą | Sonnet 5.5 **high** (lepiej 5.6) | A |
| T16b.1 | silnik ELO | Sonnet 5.5 medium | B |
| T20.1 | geometria tarczy (`board.py`) | Haiku 5.5 high | B |
| T19.1 | silnik statystyk treningów | Sonnet 5.5 medium | B |
| T21.1 | silnik skupienia, heatmapy, porównania | Sonnet 5.5 medium | B |
| T16b | ELO — API, ranking, wykres | nienapisana | A |
| T21 | heatmapy, porównanie zestawów — UI | nienapisana | A |
| T22 | turniej (po MVP) | później | A |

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
