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

Poprawki po review T04–T08 (2027-01-01) — **przed T09.1**, po kolei:

| Karta | Zakres | Implementuje |
|---|---|---|
| [T08b](tasks/T08b.md) | `/usage`: admin przez `require_admin`, jeden wiersz na zdarzenie (migracja), podsumowania z liczbą osób, polskie etykiety, testy | Sonnet 5.5 medium |
| [T08c](tasks/T08c.md) | przywrócone testy kont z T06, Google kasuje cudze hasło i sesje (`session_version`), nicki tylko łacińskie | Sonnet 5.5 high |

## Kolejność kart (żadna nie jest jeszcze napisana)

Każda karta w osobnej sesji, po kolei (wszystkie zmieniają `main.py` albo
`app.html`). Po każdej — review Opusem (`/code-review`, poziom w PLAN.md
§14) i poprawki tym samym modelem. „Partia" = sesja, w której powstaje
karta (niżej).

| # | Karta | Zakres | Implementuje | Partia |
|---|---|---|---|---|
| 1 | T09.1 | gracze i goście: lista, profil, nick, dodanie gościa | Sonnet 5.5 medium | K1 |
| 2 | T11.1 | zestawy — backend | Sonnet 5.5 medium | K1 |
| 3 | T12 | silnik X01 + `x01_cases.json` | Sonnet 5.5 **high** (lepiej 5.6) | K1 |
| 4 | T13 | podpowiadacz trasy | Sonnet 5.5 **high** (lepiej 5.6) | K2 |
| 5 | T14.1 | mecz API — rdzeń | Sonnet 5.5 **high** (lepiej 5.6) | K3 |
| 6 | T14.2 | mecz API — korekty | Sonnet 5.5 **high** (lepiej 5.6) | K3 |
| 7 | T15.1 | UI: start meczu | Sonnet 5.5 medium | K4 |
| 8 | T15.2 | UI: ekran gry | Sonnet 5.5 medium | K4 |
| | | **pierwszy mecz na produkcji** — smoke z testerami | | |
| 9 | T13b | preferencje trasy | Sonnet 5.5 medium | K4 |
| 10 | T15b.1 | licznik offline + test `node` w CI | Sonnet 5.5 **high** (lepiej 5.6) | K5 |
| 11 | T15b.2 | gra bez sieci | Sonnet 5.5 **high** (lepiej 5.6) | K5 |
| 12 | T09.2 | usuwanie gości, admin graczy | Sonnet 5.5 medium | K6 |
| 13 | T09.3 | scalanie gości | Sonnet 5.5 **high** (lepiej 5.6) | K6 |
| 14 | T10 | awatar | Sonnet 5.5 medium | K6b |
| 15 | T09.4 | usunięcie konta → gość | Sonnet 5.5 **high** (lepiej 5.6) | K6 |
| 16 | T11.2 | UI zestawów i magazynu | Sonnet 5.5 medium | K6b |
| 17 | T16.1 | statystyki meczowe — silnik | Sonnet 5.5 medium | K7 |
| 18 | T16.2 | statystyki meczowe — API i UI | Sonnet 5.5 medium | K7b |
| 19 | T16b | ELO | Sonnet 5.5 medium | K7 |
| 20 | T17.1 | treningi — silnik 1 | Sonnet 5.5 medium | K8 |
| 21 | T17.2 | treningi — silnik 2 | Sonnet 5.5 medium | K8 |
| 22 | T17.3 | treningi — API | Sonnet 5.5 medium | K8 |
| 23 | T18 | UI treningów | Sonnet 5.5 medium | K8b |
| 24 | T19 | statystyki treningowe + mapa pól | Sonnet 5.5 medium | K8b |
| 25 | T20 | tarcza SVG z lupą | Sonnet 5.5 **high** (lepiej 5.6) | K9 |
| 26 | T21 | heatmapy, porównanie zestawów | Sonnet 5.5 medium | K9b |
| — | T22 | turniej (po MVP) | później | — |

T09.2–T09.4, T10 i T11.2 nie blokują drogi do meczu — można je wpleść
wcześniej. Twarde zależności: PLAN.md §14, kolumna „Zależy od".

## Partie pisania kart

Jedna sesja = jeden model i jeden wysiłek. Karty piszemy tuż przed użyciem,
po przeczytaniu kodu, na którym stoją.

| Partia | Kiedy | Karty | Model / wysiłek |
|---|---|---|---|
| K1 | teraz | T09.1, T11.1, T12 | Opus high |
| K2 | po K1 (nie zależy od kodu) | T13 | Opus **xhigh** |
| K3 | po wdrożeniu T11.1, T12, T13 | T14.1, T14.2 | Opus high |
| K4 | po T14.2 | T15.1, T15.2, T13b | Sonnet 5.5 high |
| K5 | po pierwszym meczu na produkcji | T15b.1, T15b.2 | Opus high |
| K6 | po T15b.2 | T09.2, T09.3, T09.4 | Opus high |
| K6b | razem z K6 | T10, T11.2 | Sonnet 5.5 high |
| K7 | po K6 | T16.1, T16b | Opus high |
| K7b | razem z K7 | T16.2 | Sonnet 5.5 high |
| K8 | po K7 | T17.1, T17.2, T17.3 | Opus high |
| K8b | razem z K8 | T18, T19 | Sonnet 5.5 high |
| K9 | po K8 | T20 | Opus high |
| K9b | razem z K9 | T21 | Sonnet 5.5 high |
