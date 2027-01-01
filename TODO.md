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
| 3 | T14.3 → T15.3 → T14.4 → T15b.2a → T17.3 → T18 → **pierwszy trening na produkcji** → T13b → T13c → T15b.2 → T09.2 → T09.3 → T10 → T09.4 → T11.2 | T17.2b → T17.2c → T16.1 |
| | **czeka:** T18 i T13c ruszają, gdy T17.2c jest na `main` | |
| 4 | T16.2 → T16b → T19 → T20 → T21 | — |
| po MVP | T22 | — |

Karty toru A, które czekają na tor B: T14.1 (T12, T13), T15b.2 (T15b.1),
T16.2 i T19 (T16.1), T17.3 (T17.2), T18 i T13c (T17.2c). T09.2–T09.4, T10 i T11.2 nie blokują
drogi do meczu — można je wpleść wcześniej. Twarde zależności: PLAN.md
§14, kolumna „Zależy od".

## Karty (pozostałe karty nie są jeszcze napisane)

Gotowe (decyzje właściciela wpisane 2027-01-01): tor A —
[T14.3](tasks/T14.3.md), [T15.3](tasks/T15.3.md), [T14.4](tasks/T14.4.md),
[T15b.2a](tasks/T15b.2a.md), [T17.3](tasks/T17.3.md), [T18](tasks/T18.md),
[T13b](tasks/T13b.md), [T13c](tasks/T13c.md); tor B —
[T17.2b](tasks/T17.2b.md), [T17.2c](tasks/T17.2c.md), [T16.1](tasks/T16.1.md).

Każda karta w osobnej sesji. Po każdej — review Opusem (`/code-review`,
poziom w PLAN.md §14) i poprawki tym samym modelem. „Partia" = sesja,
w której powstaje karta (niżej).

| Karta | Zakres | Implementuje | Tor | Partia |
|---|---|---|---|---|
| T14.3 | poprawki po review: zestaw „Domyślny" przy starcie, wyścig `client_seq` | Sonnet 5.5 **high** | A | review |
| T15.3 | wygląd ekranu meczu (tablica na górze, trasa do końca wizyty, PUDŁO obok ↶, zestawy na dole) | Sonnet 5.5 medium | A | uwagi właściciela |
| T14.4 | szybszy zapis lotki: jedno przeliczenie meczu, pole `darts` | Sonnet 5.5 **high** | A | uwagi właściciela |
| T15b.2a | wpis lotki bez czekania: licznik JS na ekranie, kolejka w pamięci | Sonnet 5.5 **high** | A | uwagi właściciela |
| T17.2b | Bob's 27: runda bull tylko za bull | Haiku 5.5 medium | B | review |
| T17.2c | checkout: liczba i reszta w `summary`; `next_target(state, prefs)` | Haiku 5.5 high | B | K11 |
| T17.3 | treningi — API | Sonnet 5.5 medium | A | K11 |
| T18 | UI treningów | Sonnet 5.5 medium | A | K11b |
| T13b | preferencje trasy, znaczek „N-darter” | Sonnet 5.5 medium | A | K6 |
| T13c | preferencje trasy w treningach | Haiku 5.5 high | A | K11 |
| T15b.2 | gra bez sieci (reszta po T15b.2a: IndexedDB, `sw.js`) | Sonnet 5.5 **high** (lepiej 5.6) | A | K8 |
| T09.2 | usuwanie gości, admin graczy | Sonnet 5.5 medium | A | K9 |
| T09.3 | scalanie gości | Sonnet 5.5 **high** (lepiej 5.6) | A | K9 |
| T10 | awatar | Sonnet 5.5 medium | A | K9b |
| T09.4 | usunięcie konta → gość | Sonnet 5.5 **high** (lepiej 5.6) | A | K9 |
| T11.2 | UI zestawów i magazynu | Sonnet 5.5 medium | A | K9b |
| T16.1 | statystyki meczowe — silnik | Sonnet 5.5 medium | B | K7 |
| T16.2 | statystyki meczowe — API i UI | Sonnet 5.5 medium | A | K10b |
| T16b | ELO | Sonnet 5.5 medium | A | K10 |
| T19 | statystyki treningowe + mapa pól | Sonnet 5.5 medium | A | K11b |
| T20 | tarcza SVG z lupą | Sonnet 5.5 **high** (lepiej 5.6) | A | K12 |
| T21 | heatmapy, porównanie zestawów | Sonnet 5.5 medium | A | K12b |
| T22 | turniej (po MVP) | później | A | — |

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
| K8 | po T15b.1 i pierwszym meczu | T15b.2 | Opus high | A |
| K9 | po T15b.2 | T09.2, T09.3, T09.4 | Opus high | A |
| K9b | razem z K9 | T10, T11.2 | Sonnet 5.5 high | A |
| K10 | po T09.4 | T16b | Opus high | A |
| K10b | razem z K10 | T16.2 | Sonnet 5.5 high | A |
| K11 | wykonana 2027-01-01 | T17.3 | Opus high | A |
| K11b | wykonana 2027-01-01 (Opus high) | T18 | Sonnet 5.5 high | A |
| K11c | po T16.1 | T19 | Sonnet 5.5 high | A |
| K12 | po K11 | T20 | Opus high | A |
| K12b | razem z K12 | T21 | Sonnet 5.5 high | A |
