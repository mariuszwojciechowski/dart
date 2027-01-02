# Do decyzji właściciela

Pytania, na które **nie wolno odpowiedzieć za właściciela** — blokują plan
([PLAN.md](PLAN.md)) i karty zadań (PLAN.md §14). Sesja, która to czyta:
**zadaj te pytania właścicielowi** (z rekomendacją), decyzję wpisz do
PLAN.md, a pytanie usuń stąd. Identyfikatory (C4, E3…) są stałe — PLAN.md
się do nich odwołuje, więc po usunięciu pytania nie przenumerowuj reszty.

Rekomendacja w nawiasie. Kolejność w grupie = jak bardzo odpowiedź zmienia
model danych; grupa mówi, przed którą fazą planu trzeba ją mieć.

Już rozstrzygnięte (2027-01-01): repo `mariuszwojciechowski/dart` (publiczne);
**start od infrastruktury i strony „wkrótce"** (§1); wdrożenie identyczne
jak bilans-kcal, na tej samej VM (§1); PWA i kolorystyka tarczy (§2);
konta osobne od fit, rejestracja Google + hasło z kodem, nic bez logowania,
nick unikalny i zmienialny, goście globalni, przejęcie gościa przez admina,
goście edytowani przez każdego (z logiem i cofaniem), cudze mecze liczą się
od razu, usunięcie konta zamienia gracza w gościa, awatar ze zdjęcia dla
graczy z kontem (§3, §12); magazyn elementów, zestawy z historią slotów,
zestawy edytuje właściciel, a gości — każdy, zestaw obowiązkowy w grze i zmieniany tylko między legami, bez zdjęć zestawów, tylko steel (§4); nazwa „Dart Krasnal" (§2); mecz: 1–4 graczy bez drużyn, start 301/501/701/własny, straight/double/master in, sety, bez handicapu, koniec lega przy 3+ graczach do wyboru, mecz solo = trening, przerwany mecz: lotki tak/wynik nie, tylko X01, gra offline z licznikiem w telefonie i kolejką, jeden telefon na mecz, klawiatura na start (§5, §6); logo v3 zaakceptowane (§2); podpowiadacz trasy od
pierwszej wizyty (§5); implementacja tańszym modelem — Sonnet 5.5 /
Haiku 5.5 (§14); cel lotki w meczu wnioskowany z trasy (§5); standardowe
definicje statystyk (§8); **ranking ELO w MVP** — wszyscy gracze z gośćmi,
mecze 3–4-osobowe parami wg miejsc (§8); goście bez awatara ze zdjęcia
(§3); tylko język polski (§14); treningi jednoosobowe (§7); turniej —
single elimination po MVP (§9); **podział kart od T09** — T09 na 4 części,
T11, T14, T15, T15b i T16 na 2, T17 na 3, nowe karty T13b i T17.3 (G6,
§14); **kolejność** — najpierw droga do pierwszego meczu na produkcji (G7,
§14); nota: znacznik „(wkrótce)" z nagłówka „Goście" przechodzi w T09.1 na
zdanie o scalaniu i usuwaniu gości, bez nowej `PRIVACY_VERSION` (B7, §12);
scalenie dwóch graczy z tego samego meczu dozwolone, tabele meczu kluczowane
po `seat` (B8, §3, §10); **tor silników** — T12, T13, T15b.1, T17.1,
T17.2 i T16.1 na gałęzi `engines` w osobnym worktree, równolegle z `main`
(G8, CLAUDE.md, TODO.md); **odpowiedniki OpenAI** w skali modeli — Sonnet
5.5 medium/high = GPT-6 wysoki/bardzo wysoki, Haiku 5.5 medium/high = GPT-6
średni, Haiku 5.5 low = GPT-6 lekki (CLAUDE.md); legi best of N (1–11,
nieparzyste), sety first to N (1–9), każdy gracz z zestawem „Domyślny",
poprawka lotki zmieniająca przebieg lega → 409, reguły treningów A1–D2
(PLAN §4, §5; karty T11.1c, T14.1, T14.2, T17.1, T17.2); ten sam gracz na dwóch miejscach meczu (po scaleniu) — ELO liczy
każde miejsce osobno wobec rywali, parę z samym sobą pomija (2027-01-02, T16b.1 Q1); celem pola single jest środek wewnętrznego singla,
57,45 mm od środka tarczy (2027-01-02, T20.1 Q1, karta T20.2); turniej: tworzy każdy zalogowany,
prowadzi twórca i admin, rozstawienie wg ELO albo losowo do wyboru, jeden
format rund i osobny finał, walkower od prowadzącego (T22a, T22.1, T22.2);
wykresy w czasie: średnia 3 lotek, checkout %, lotki na lega (przy jednym
wariancie), wynik treningu, krok tydzień/miesiąc wg okresu (T23a, T23)
(2027-01-02).

---

**Brak otwartych pytań.** Nowe pytanie dopisz z kolejnym wolnym
identyfikatorem w swojej grupie (np. G6), z rekomendacją w nawiasie.
