# TODO — karty zadań

Kolejność i zakres: [PLAN.md](PLAN.md) §14 („Karty zadań"). Karta z plikiem
w `tasks/` jest gotowa do realizacji; pozostałe pisze mocniejszy model przed
startem fazy. **Zanim zaczniesz: sprawdź model z pierwszej linii karty**
([CLAUDE.md](CLAUDE.md)).

Kroki ręczne właściciela (DNS, klucze, sekrety GitHub, `setup-vm.sh`) są
w PLAN.md §1, tabela „Kolejność startu" — karty T02 i T03 je przypominają.

## Faza 0a — infrastruktura i strona „wkrótce"

| Karta | Zakres | Zależy od | Model |
|---|---|---|---|
| [T01](tasks/T01.md) | szkielet FastAPI + strona „Dart Krasnal — wkrótce" | — | Sonnet 5.5 medium |
| [T02](tasks/T02.md) | pliki wdrożenia (systemd, Caddy, CI, `setup-vm.sh` na wspólną VM) | T01 | Sonnet 5.5 high |
| [T03](tasks/T03.md) | karta „Dart Krasnal" na `krasnal.cc` (w repo bilans-kcal) | T02 na produkcji | Haiku 5.5 medium |

## Dalej (karty jeszcze nie napisane)

T04 utwardzenie · T05 `/prywatnosc` · T06 konta · T07 powłoka UI + PWA ·
T08 `/usage` · T09 gracze i goście · T10 awatar · T11 magazyn i zestawy ·
T12 silnik X01 · T13 trasa · T14 API meczu · T15 UI meczu · T15b offline ·
T16 statystyki meczowe · T16b ELO · T17–T19 treningi · T20 tarcza ·
T21 heatmapy · T22 turniej (po MVP).
