# TODO — karty zadań

Kolejność i zakres: [PLAN.md](PLAN.md) §14 („Karty zadań"). Karta z plikiem
w `tasks/` jest gotowa do realizacji; pozostałe pisze mocniejszy model przed
startem fazy. **Zanim zaczniesz: sprawdź model z pierwszej linii karty**
([CLAUDE.md](CLAUDE.md)).

Kroki ręczne właściciela (DNS, klucze, sekrety GitHub, `setup-vm.sh`) są
w PLAN.md §1, tabela „Kolejność startu" — karty T02 i T03 je przypominają.

Faza 0a (T01–T03) zakończona 2027-01-01 — [DONE.md](DONE.md).

## Faza 0b — konta i powłoka (karty gotowe, po kolei)

| Karta | Zakres | Model (rekomendacja) |
|---|---|---|
| [T04](tasks/T04.md) | utwardzenie: `middleware.py`, filtr Host, CSRF | Sonnet 5.5 high |
| [T05](tasks/T05.md) | nota `/prywatnosc` — **właściciel czyta tekst przed pushem** | Haiku 5.5 medium |
| [T06](tasks/T06.md) | konta z hasłem, `User` + `Player` z nickiem, `/` za logowaniem | Sonnet 5.5 high |
| [T06b](tasks/T06b.md) | logowanie Google i ekran „Wybierz nick" | Sonnet 5.5 high |
| [T07](tasks/T07.md) | powłoka `app.html` (5 zakładek) + PWA i ikony | Haiku 5.5 medium |
| [T08](tasks/T08.md) | `/usage` (statystyki użycia, admin) | Sonnet 5.5 medium |

Każda karta w osobnej sesji, po kolei (każda zmienia `main.py`). Testy
T06–T08 nie były uruchamiane przez autora karty. Po każdej karcie — code
review mocniejszym modelem.

## Dalej (karty jeszcze nie napisane)

T09 gracze i goście · T10 awatar · T11 magazyn i zestawy ·
T12 silnik X01 · T13 trasa · T14 API meczu · T15 UI meczu · T15b offline ·
T16 statystyki meczowe · T16b ELO · T17–T19 treningi · T20 tarcza ·
T21 heatmapy · T22 turniej (po MVP).
