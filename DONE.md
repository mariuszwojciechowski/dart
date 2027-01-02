# DONE — zrobione karty

## 2027-01-02 — T25 — Sprzęt: przebudowa Magazynu (19.22.0)

- Przełącznik Zestawy / Magazyn jako złączone przyciski (wybrany na kremowo, bez `danger`). Lista Magazynu: nagłówek grupy z „+” (`aria-label` „Dodaj: Beczka”…), wiersz z nazwą i szarym skrótem („23 g · 48 mm · 90% W”), bez przycisków; górny „+ nowy element” usunięty.
- Dotknięcie wiersza (tylko `can_edit`) rozwija go w miejscu, naraz jeden: formularz edycji i rząd „Zapisz”, „Dodaj taki sam”, „Wycofaj”, „Usuń” z linią „Wycofaj — już nie używasz, historia zostaje”; „Usuń” pyta `confirm`. Wycofane: tylko „Dodaj taki sam” i „Usuń”.
- `gearComponentForm`: jedna kolumna, etykiety nad polami, rodzaj poza formularzem (nagłówek „Nowa beczka”…), Marka/Model, Waga i Długość obok siebie wg rodzaju (piórko tylko waga, akcesoria żadne), atrybuty i Notatka w „Więcej” z polskimi napisami list (`GEAR_VALUE_LABEL`); edycja wysyła tylko pola widoczne w formularzu. „Wymień” w zestawie używa tego samego formularza.
- Testy: nowy `tests/test_gear_stock_ui.py` (6); zakres karty: 50 passed. Ręcznie (375 px): dodanie z „+”, edycja, „Dodaj taki sam”, wycofanie, usunięcie i anulowanie potwierdzenia, „Wymień” → „+ nowy element”. Pełnej suity nie uruchamiano.

## 2027-01-02 — T24.3 — podsumowanie meczu ze statystykami; unieważnianie w panelu admina (19.21.0)

- `match_stats.summary_stats(db, match)`: statystyki każdego gracza z samego meczu (`first9`, `checkout_pct`/`hits`/`attempts`, `checkout_visit_pct`, `bands` 60/100/140/180 — „140” to 140 + 171, `best_leg`) przez `engine.player_stats`; `GET /api/matches/{id}/summary` dodaje je jako `stats` w każdym wierszu `players`.
- Podsumowanie meczu: tabela „statystyka × gracz” (Miejsce, Legi/Sety, Śr. 3 lotek, Śr. 9 pierwszych, Doubles, Zamknięcia wizyt %, 60+…180, Najl. wizyta, Najw. checkout, Najkrótszy leg, ELO); przycisk „Unieważnij mecz” zniknął z ekranu.
- Panel admina: sekcja „Mecze” (`#adm-matches`, `admMatches`) z 20 ostatnimi zakończonymi meczami i „Unieważnij” (ten sam `confirm`); trasa `GET /api/admin/matches` (403 dla nie-admina, unieważnione i przerwane znikają), zdarzenie `admin_matches_viewed`.
- Testy: nowy `tests/test_match_summary_stats.py` (10), `test_usage` z nowym zdarzeniem; zakres karty: 113 passed. Ręcznie (375 px): tabela podsumowania i unieważnienie z panelu. Pełnej suity nie uruchamiano.

## 2027-01-02 — T24.2 — treningi z jednym celem: cztery pola i historia kropkami (19.20.0)

- `app.html`: w `target_practice`, `around_clock` i `bobs27` (stała `TR_FOUR_KEYS`) wpis to cztery duże pola 2×2 (`trRenderFourKeys`): `S/D/T{n}` i `PUDŁO`, dla Bulla `25`, `BULL`, `PUDŁO`; pole równe pierścieniowi celu ma obwódkę `next`, bez celu brak pól. Pod polami rząd `↶` + przełącznik Tarcza/Klawiatura (`#tr-under`).
- Przy niepustej kolejce pola są wyłączone do odpowiedzi serwera (wyjątek: celność ze stałym celem bez `*`); gdy kolejka stoi (`tr.stalled`), wraca dawna klawiatura. Gracz z „Wpis lotek: tarcza” ma tarczę jak dotąd.
- `#tr-last`: jedna linia bez zawijania, `overflow-x: auto`, stała wysokość, do 30 lotek, przewinięta do najnowszej; w trzech grach kropki `.tr-dot` (S zielona, D kremowa, T czerwona, pudło pusta) z `aria-label`, w pozostałych napisy jak dotąd.
- Testy: nowy `tests/test_training_four_keys_ui.py` (5); zakres karty: 41 passed. Ręcznie (375 px): S20 ×20 lotek, Bull, D losowy (cel co 3 lotki), dookoła zegara, Bob's 27, tryb offline → klawiatura → cztery pola, przełącznik na tarczę. Pełnej suity nie uruchamiano.

## 2027-01-02 — T24.1 — ekran gry bez skoków: mecz i trening (19.19.0)
- Zmiana starych testów T15.3 w `tests/test_match_setup.py` (decyzja właściciela 2027-01-02, sprzeczne z T24.1): `id="mv-back"` zdjęte z listy zakazanych w `test_match_screen_has_no_back_menu_or_left_line`; `test_board_is_first_element_with_id_in_game` sprawdza, że `#mv-game` zaczyna się od paska z `mv-back`, a zaraz po nim idzie `<div id="mv-head">` z `mv-board`. Pełny pytest wcześniej: 746 passed, 2 failed (te dwa testy).

- `app.html`: w meczu kolejność pasek `← Mecz` → tabela → wiersz informacji → przyciski → `mv-retry`/`mv-msg`/`mv-sets`/„Przerwij mecz”; w treningu `←` (`tr-back`) i `tr-retry`/`tr-msg` pod przyciskami. Wiersz informacji ma stałą wysokość (dwie linie bez zawijania), N-darter to plakietka z liczbą (`visibility`, nie znika z układu, pokazuje ostatnią znaną wartość); „Pokazuj trasę: nie” chowa tekst przez `visibility`.
- BUST, „Leg: X ✓”, „Zapisuję…” to nakładka na tabelę (`#mv-head`); klasa `in-game` na `body` chowa dolny pasek zakładek na ekranie gry; dymek po wizycie w meczu przy górnej krawędzi, w treningu dymka nie ma (`#tr-toast` usunięty).
- Przełącznik „Tarcza”/„Klawiatura” w rzędzie `mv-mods`/`tr-mods` (piąta kolumna, tylko przy `can_edit`), `PUT /api/players/{id}/prefs` z obecnymi `prefs` i zmienionym `input`.
- Testy: nowy `tests/test_game_layout_ui.py` (7), z `test_training_ui.py` zdjęte `id="tr-toast"`; zakres karty: 43 passed. Ręcznie (375 px, mecz i trening): przyciski nie przesuwają się przy 15 lotkach i BUST, 25/BULL widoczne bez przewijania, `←` wraca i mecz jest na liście trwających, przełącznik działa. Pełnej suity nie uruchamiano.

## 2027-01-02 — Poprawka: kod zaproszenia wpisany z iPhone'a (19.18.3)

- Zgłoszenie użytkowników: iPhone zamienia łącznik w kodzie na półpauzę, `secrets.compare_digest` na napisie spoza ASCII rzucał `TypeError` → błąd 500; klawiatura zmieniała też pierwszą literę na wielką → „Nieprawidłowy kod zaproszenia".
- `routers/auth.py`: `_invite_matches` porównuje oba kody po ujednoliceniu (NFKC, każda kreska U+2010–2015 i U+2212 jako „-", bez spacji, bez wielkości liter) jako bajty. Limit 10 prób na 15 minut bez zmian.
- `register.html`: pole kodu z `autocapitalize="none" autocorrect="off" spellcheck="false"`.
- Testy: nowy `tests/test_invite_code.py` (11) + `tests/test_auth.py` — 34 passed. Pełnej suity nie uruchamiano.

## 2027-01-02 — T16.2c — lotki na lega tylko przy jednym wariancie startu (19.18.2)

- `match_stats.start_scores` i pole `start_scores` w `player_report`: starty ze wszystkich meczów gracza (bez filtrów), więcej meczów pierwsze, przy remisie niższy start.
- Filtr „Wariant” zbudowany z tych startów (`501 (7)`), domyślnie 501 albo pierwszy z listy; wybór zostaje przy zmianie gracza, gdy nowy gracz ma ten start.
- Przy „każdy” zamiast liczb: „wybierz wariant” w „Lotki na lega” (gracz i zestaw), rekord „Najkrótszy leg (lotek)”, wiersz „Lotki na lega” w porównaniu zestawów i w treningu X01 solo („wszystkie razem”).
- Testy: `tests/test_stats_api.py` (4 nowe); cały plik: 16 passed. Pełnej suity nie uruchamiano (puszcza właściciel).

## 2027-01-02 — T21.2 — heatmapa nie blokuje przewijania (19.18.1)

- `app.html`: `bdHeat` owija tarczę w `div.st-heat` zamiast `div.dartboard` (ta klasa ma `touch-action: none`); reguły `.st-heat` (szerokość 100%, `max-width: 420px`, wyśrodkowana) bez `touch-action` i `user-select`. `.dartboard` i tarcza do wpisu lotek bez zmian.
- Test `test_11_heatmap_does_not_use_input_board_class` w `tests/test_board_stats_api.py` (11 passed). Zrobiona przed T16.2c na polecenie właściciela (karta wskazywała odwrotną kolejność). Pełnej suity nie uruchamiano.

## 2027-01-02 — T21 — heatmapa, skupienie grupy, porównanie zestawów (19.18.0)

- `services/board_stats_db.py`: `board_darts`, `board_report` (lotki z `x_mm`/`y_mm`, `singles` wewnętrzny < 99 mm / zewnętrzny), `compare_report` (`name`, `archived`, `t20_pct`); liczby z `board_stats`. Trasy `GET /api/stats/players/{id}/board` (filtry jak mapa pól, bez `variant`) i `.../compare?sets=A,B[,C]` (2–3 różne zestawy, inaczej 422; cudzy zestaw 404). Zdarzenia `board_stats_viewed`, `sets_compared`.
- Statystyki: sekcja „Tarcza" (`#st-board`) — tarcza z heatmapą (`rect` 10×10 mm), karty „Lotki z tarczy", „Przesunięcie grupy" (mm i kierunek słownie), „Rozrzut", „Single wewnętrzny / zewnętrzny"; przy 0 lotek podpowiedź o włączeniu tarczy. „Porównaj zestawy" (`#st-compare`): pola wyboru przy zestawach, tabela 5 wierszy z liczbą lotek przy każdej wartości. Liczniki `seq` jak w T16.2b, bez `innerHTML`.
- Odstępstwo: formularz Statystyk nie ma wyboru zestawu, więc tarcza bierze tylko okres (API przyjmuje `set_id`); porównanie bierze filtry meczowe.
- Testy: `tests/test_board_stats_api.py` (10); `test_stats_api`, `test_usage` (dopisane dwa zdarzenia), `test_home`, `test_training_ui` — 66 passed. Ręcznie (dev): heatmapa 4 komórki, przesunięcie i rozrzut, tabela porównania dla 2 zestawów, brak błędów w konsoli. Pełnej suity nie uruchamiano.

## 2027-01-02 — T20.2 — środek pola single (19.17.2)

- `board.field_centre(seg, "S")` zwraca środek wewnętrznego singla: promień `(OUTER_BULL_R + TRIPLE[0]) / 2` = 57,45 mm na osi pola; `(25, "S")` bez zmian.
- `board_stats.group` bierze lotki z celem single przez `field_centre` (bez zmian w kodzie); `field_at` i `board.js` bez zmian.
- Testy: zdjęty `skip` z C6, `S` w teście „w obie strony", nowy test w `tests/test_board_stats.py`; zakres: 93 passed.

## 2027-01-02 — T16.2b — Statystyki bez spóźnionych odpowiedzi (19.17.1)

- `app.html`: liczniki żądań `st.seq` (`stRender`, `stSetView`), `stt.seq` (`sttRender`), `fm.seq` (`fmLoad`); po każdym `await` (także w `catch`) numer różny od licznika → `return` bez zmian na ekranie. Dawne sprawdzenie gracza zastąpił licznik.
- Test: `test_stats_functions_drop_late_responses` w `tests/test_stats_api.py`; `test_stats_api`, `test_home`, `test_training_ui` — zielone. Bez zmian API, wyglądu i tekstów; pełnej suity nie uruchamiano.

## 2027-01-02 — T20 — tarcza SVG z lupą: wpis lotek dotykiem (19.17.0)

- `app.html`: `<template id="board-tpl">` (SVG `viewBox` ±195 mm) i `<script src="/static/board.js">`; `boardMount` rysuje tarczę w `#mv-dartboard` (mecz) i `#tr-dartboard` (trening). Dotyk pokazuje lupę 2,5× z nazwą pola, puszczenie zapisuje lotkę z `x_mm`/`y_mm` (zaokrąglone do 0,01, obcięte do ±225), `pointercancel` nic nie zapisuje. Trasa podświetlona na tarczy.
- API: `DartInput` (mecz i trening) przyjmuje `x_mm`, `y_mm`; zdarzenie `dart_board` przy `input_mode=board`; `PrefsBody.input` (`keys`/`board`). Profil, sekcja „Trasa": „Wpis lotek: klawiatura/tarcza". W trybie tarczy klawiatura znika, zostają PUDŁO i ↶; kolejka offline (`mg.queue`, `tr.queue`) bez zmian.
- Odstępstwa: w `test_home` lista skryptów zewnętrznych dostała `/static/board.js` (wymuszona zmiana istniejącego testu); w `test_usage` dopisane `dart_board`. Kontener tarczy nazwany `mv-dartboard`, bo `#mv-board` to już tablica wyników. Nota `/prywatnosc` bez zmian (decyzja właściciela).
- Testy: `tests/test_board_input.py` (7) + testy czytające `GET /` — 172 passed. Test JS portu tarczy zrobił T20a; `node` nie jest zainstalowany lokalnie, więc go nie uruchomiłem.
- Ręcznie (375 px): rzut w meczu i w treningu zapisuje lotkę (`input_mode=board`, x/y w bazie), lupa pokazuje pole (T20, S20, S18), pudło poza tarczą, anulowanie nic nie zapisuje. Pełnej suity nie uruchamiano.

## 2027-01-02 — T19 — statystyki treningowe i mapa pól: API i zakładka Statystyki (19.16.0)

- `routers/stats_api.py`: `GET /api/stats/players/{id}/trainings/{game}` (`{player, game, filters, variants, sessions, stats}`) i `GET /api/stats/players/{id}/field-map` (`{player, filters, known, inferred}`); trasy wołają tylko `training_stats_db`: zły filtr → 422 `bad_filter`, nieznana gra → 404 `unknown_game`, gracz usunięty/scalony → 404. Zdarzenia `stats_training_viewed`, `field_map_viewed`.
- Zakładka Statystyki, kontener `#stats-trainings`: wybór gry i wariantu (domyślnie wariant z największą liczbą sesji), liczba sesji ukończonych/przerwanych/w toku, karty liczb dla każdej z 6 gier, „Mapa pól" (cel znany z treningów; przełącznik „+ mecze (cel z trasy)" dokłada osobną sekcję „cel wnioskowany z trasy"; filtr pierścienia; sortowanie D, T, S i % malejąco). Okres i gracz z filtrów T16.2. Bez `innerHTML`.
- Odstępstwa: `field-map` odrzuca filtr `variant` (422 — karta podaje tylko `days` i `set_id`); trend „dookoła zegara" pokazuje „#numer sesji — lotki", bo silnik zwraca tylko id sesji, bez daty (trasy nie liczą, więc daty nie dorabiam); `set_id` nie ma kontrolki w UI (jest w API).
- Testy: `tests/test_training_stats_api.py` (8, dane jak w `test_training_stats_db`); zakres z `test_stats_api`, `test_home`, `test_training_ui`, `test_usage` — 63 passed; w `test_usage` dopisane dwa zdarzenia. Ręcznie (375 px): każda z 6 gier pokazuje liczby albo „—", wariant, mapa pól z przełącznikiem meczów i filtrem pierścienia (w dev DB dane tylko dla części gier). Pełnej suity nie uruchamiano.

## 2027-01-02 — T20a — tarcza — port JS, zapis x/y, prefs.input (19.15.0)

- `app/static/board.js` (`DartBoard.fieldAt`): port geometrii z `board.py`; `tests/js/x01_offline.test.mjs` sprawdza go na 20 przypadkach z `board_cases.json` (50 passed).
- `matches.add_dart` i `trainings.add_dart`: `x_mm`, `y_mm`, `input_mode` `board`; wspólna walidacja w `services/board_input.py` (oba pola, |wartość| ≤ 225, pole zgodne z `field_at`), błąd `bad_dart`; zapis w `Dart.x_mm/y_mm`.
- `DEFAULT_PREFS` ma `input` (`keys`/`board`); stare `prefs` bez `input` czytają się jako `keys`.
- Poprawione oczekiwane odpowiedzi API w `test_route_prefs.py` i `test_players_api.py` (nowy klucz `input`). Router `PrefsBody` zmieni T20.
- Testy zakresu: 11 testów karty + test JS; regresja prefs/players/treningi/mecze: 104 passed. Pełnej suity nie uruchamiano (puszcza właściciel).

## 2027-01-02 — T19a — statystyki treningowe — serwis zapytań (19.13.0)

- `app/services/training_stats_db.py`: `parse_training_filters` (`days`, `set_id` tego gracza, `variant`; `StatsFilterError`), `training_report` (warianty z etykietami po polsku, liczba sesji wg statusu, `stats` z silnika T19.1; nieznana gra → `LookupError`), `field_map_report` (lotki z celem z meczów i treningów).
- Warianty liczone bez filtra `variant`, malejąco po liczbie sesji; `variant_label` opisuje `config` każdej z 6 gier.
- Testy karty przez API treningów i meczu (5 przypadków).
- Testy zakresu: 5 testów karty; razem z T16.2a i T19.1: 30 passed. Pełnej suity nie uruchamiano (puszcza właściciel).

## 2027-01-02 — T16.2a — statystyki meczowe — serwis zapytań (19.12.0)

- `app/services/match_stats.py`: `parse_filters` (`days`, `start_score`, `out_mode`, `opponent_id`, `players`; `StatsFilterError`), `player_report` (`stats` z silnika T16.1 + `records`), `set_report` (`LookupError` dla cudzego zestawu).
- Rekordy osobiste z meczów `finished`: `best_checkout`, `best_leg`, `best_visit`, `best_avg3` jako `{value, date, match_id}`, remis → wcześniejszy mecz.
- Za zgodą właściciela dane M1 poprawione: ostatnia wizyta B w legu 3 to T20 S1 D20 (zamyka leg); `checkout_pct` A 25.0, `best_checkout` B 101, `avg3` B 61.85.
- Testy zakresu: 10 testów karty; z testami T16.1: 27 passed. Pełnej suity nie uruchamiano (puszcza właściciel).

## 2027-01-02 — T16.2 — statystyki meczowe: API i zakładka Statystyki (19.14.0)

- `routers/stats_api.py`: `GET /api/stats/players/{id}?filtry` → `{player, filters, stats, records}` i `GET /api/stats/players/{id}/sets/{set_id}` → `{player, set, filters, stats}`; trasy wołają tylko `match_stats` (T16.2a): `StatsFilterError` → 422 `bad_filter`, cudzy zestaw i gracz usunięty/scalony → 404. Zdarzenie `stats_viewed` (tylko udane `GET`).
- Zakładka Statystyki: wybór gracza (domyślnie mój), filtry (okres, wariant, wyjście, przeciwnik, liczba graczy), sekcja „Mecze" (średnia, pierwsze 9, checkout %, lotki na lega, przedziały wizyt, bilans, head-to-head, doubly, najczęstsze pola, zgodność z trasą), „Rekordy" z datą, lista zestawów (także zarchiwizowanych) z widokiem zestawu (liczby lotek, mecze mieszane), pusty `#stats-trainings` dla T19. Bez `innerHTML`.
- Testy: `tests/test_stats_api.py` (11, dane jak w `test_match_stats`); zakres z `test_home`, `test_training_ui`, `test_usage` zielony; w `test_usage` dopisane `stats_viewed`. Plik testów napisałem z tabeli karty (nie istniał w repo). Ręcznie (375 px): statystyki własne, zmiana filtrów, przeciwnik, widok zestawu, statystyki innego gracza. Pełnej suity nie uruchamiano.

## 2027-01-02 — T16b.3 — prawdziwy komunikat przy unieważnianiu meczu (19.13.2)

- `confirm(...)` przy „Unieważnij mecz": „Mecz wypadnie z ELO i rankingu. Jego lotki zostaną w statystykach jak w przerwanym meczu." (stary tekst obiecywał wyjście z statystyk, a `void_match` ustawia tylko `abandoned`). Zachowanie bez zmian.
- Test w `tests/test_elo_api.py` (nowy tekst jest, stary nie); zakres pliku zielony. Bez ręcznego sprawdzenia (sam tekst).

## 2027-01-02 — T18.1 — szybki wpis lotek w treningu: kolejka jak w meczu (19.13.1)

- `tr.queue` zamiast `tr.pending`/`tr.busy`: tap od razu dopisuje lotkę (przygaszoną, klasa `pending`) do `tr-last`, polecenia idą po kolei w tle (`trPump`, `client_seq` nadawany na czele kolejki, ten sam przy ponowieniu). Klawisze nie czekają na serwer; przy niepustej kolejce za celem „…".
- Błędy jak w `mgPump`: sieć/5xx/408/429 → pasek „Ponów", 401 → komunikat o sesji, `seq_gap`/`seq_conflict`/`closed` → odświeżenie, inny 4xx → polecenie odpada; odpowiedź innego treningu ignorowana; dosyłanie na `online` i co 10 s. „↶" zdejmuje niewysłaną lotkę z kolejki albo dokłada `undo`; koniec gry z lotkami w kolejce → „Trening zakończony — niezapisane lotki: N"; zmiana treningu przy niepustej kolejce → „Poczekaj, aż zapiszą się lotki (N)". Bez IndexedDB.
- Testy: 5 nowych w `tests/test_training_ui.py` (10 passed w pliku). Ręcznie (375 px, powolna sieć i brak sieci symulowane podmianą `fetch`): 6 szybkich tapnięć → 6 lotek od razu i zapis po kolei; brak sieci → „Ponów", po powrocie zapis bez tapnięcia; 2 lotki + „↶" → na serwerze 1 (także cofnięcie lotki będącej w locie); X01 solo 101 z lotką po końcu → podsumowanie i „… niezapisane lotki: 1". Prawdziwego Slow 3G z DevTools nie użyłem.

## 2027-01-02 — T09.6 — usunięcie konta czyści cache powłoki (19.11.1)

- `clearShellCache()` (`caches.delete("dart-shell")`, błąd ignorowany) wydzielone z obsługi „Wyloguj" i wywoływane też po udanym `POST /api/account/delete`, przed przejściem na `result.redirect` — następna osoba na telefonie bez sieci nie zobaczy powłoki z nickiem usuniętego konta. Kolejka w IndexedDB zostaje.
- Test w `tests/test_account_delete.py` (`caches.delete("dart-shell")` raz w HTML; wywołanie przed `location = result.redirect`); zakres z `test_pwa`, `test_home` — 38 passed. Bez ręcznego sprawdzenia w przeglądarce (karta go nie wymaga); pełnej suity nie uruchamiano.

## 2027-01-02 — T16b — ELO: ranking, profil z wykresem, zmiana w podsumowaniu, unieważnianie meczu (19.11.0)

- `services/elo_db.py`: `match_records` (mecze `finished`; legi i sety z wierszy `Leg`, bez odtwarzania lotek), `elo_table`, `ranking`, `player_elo`, `deltas_of_match`, `void_match`; liczby liczy wyłącznie `elo.replay` (silnik T16b.1 bez zmian). API `routers/elo_api.py`: `GET /api/elo?accounts_only=1`, `GET /api/players/{id}/elo`, `POST /api/admin/matches/{id}/void` (`finished` → `abandoned`, 409 `not_finished`, `PlayerLog` `match_voided` każdemu graczowi).
- `match_json` dokłada `players[].elo_delta` (tylko dla meczu `finished`, inaczej `null` i bez liczenia ELO). Zdarzenia `ranking_viewed`, `match_voided`.
- UI: sekcja „Ranking" nad listą graczy (pozycja, awatar, nick, ELO z „~" dla wstępnego, mecze, zmiana 30 dni, przełącznik „Tylko z kontem"), w profilu „ELO … · N meczów" i wykres SVG od 2 meczów, w podsumowaniu meczu kolumna „ELO" (+/−), admin: „Unieważnij mecz" z potwierdzeniem.
- Odstępstwa: nie-admin dostaje na trasie `void` **403** (tak wymaga test 9 z karty), podczas gdy pozostałe trasy admina (`require_admin`) dają 404 — osobna zależność tylko dla tej trasy; w `tests/test_usage.py` dopisane dwa nowe zdarzenia do oczekiwanego zbioru; w podsumowaniu komórka pokazuje „+16", a nagłówek kolumny „ELO" (zamiast „ELO +16" w każdej komórce — nie mieściło się w 375 px).
- Poprawka po fakcie (19.11.2): wykres ELO budowany był przez `innerHTML`, co łamało `test_new_js_does_not_use_innerhtml` (`test_training_ui`); teraz klon `<svg>` z `<template id="rk-chart-tpl">`, bez `innerHTML` i bez `http://`.
- Testy: `tests/test_elo_api.py` (11); zakres `test_elo_api`, `test_home`, `test_usage`, `test_matches_api`, `test_player_merge`, `test_pwa` — 105 passed; pełnej suity nie uruchamiano. Ręcznie (375 px): ranking, filtr kont, profil z wykresem po 2 meczach, ELO w podsumowaniu, unieważnienie jako admin (ranking przeliczony).

## 2027-01-02 — T07.1 — nawigacja z nagłówka: logo → Mecz, awatar → Trening (19.10.2)

- Logo w nagłówku owinięte w `<a href="#mecz" aria-label="Mecz">`, własny awatar w `<a href="#trening" aria-label="Trening">` (sam `span.avatar` bez zmian; nick i „Wyloguj" bez zmian). Tylko zmiana `location.hash`, obsługa tras robi resztę.
- Styl `header a.hdr-link`: bez podkreślenia, bez zmiany rozmiaru (obszar dotyku 36 px logo, 32 px awatar).
- Test w `tests/test_home.py` (19 passed w pliku). Ręcznie (375 px): tap w logo na ekranie Treningu → „Mecz", tap w awatar → „Trening", zakładki na dole podświetlają właściwą pozycję.
## 2027-01-02 — T09.5 — przejęcie nie kasuje danych scalonego gościa (19.10.1)

- `players.is_empty` uznaje za niepustego gracza, w którego scalono gościa (niecofnięty `PlayerMerge`); nowa `has_merged_guest`.
- `takeover` odmawia z `not_empty` i komunikatem „W to konto scalono gościa — użyj scalenia albo najpierw cofnij tamto scalenie."; cofnięte scalenie nie blokuje.
- `admin_list` pokazuje takie konto jako `"empty": false`; routery bez zmian.
- Testy w `tests/test_admin_players.py` (3 nowe); zakres z `test_player_merge.py`: 26 passed. Pełnej suity nie uruchamiano (puszcza właściciel).

## 2027-01-02 — T11.2 — ekran zestawów i magazynu w profilu gracza (19.10.0)

- Profil gracza (zakładka Gracze), pod sekcją „Trasa": „Sprzęt" z przełącznikiem **Zestawy | Magazyn**. Widzi każdy zalogowany, przyciski zmian tylko przy `player.can_edit`. Tylko `app.html`, API bez zmian.
- Zestawy: aktywne z „domyślny", „Zarchiwizowane (N)" zwinięte; rozwinięty zestaw — waga, notatka, sloty z „Wymień" (element z magazynu albo „pusty", chwila wymiany `datetime-local`, „+ nowy element"), „Historia" z `GET /api/sets/{id}`, domyślny / archiwizuj / przywróć / edycja, nowy zestaw ze slotami; błędy API (np. `last_set`, czas przed początkiem wpisu) pod zestawem.
- Magazyn: elementy wg rodzaju, „Wycofane (N)", formularz z podpowiedziami marki i modelu (`/api/components/suggest`), pola `attrs` wg stałej `GEAR_ATTRS` (kopia `sets.ATTRS`), edycja, „Dodaj taki sam" jednym tapnięciem, „Wycofaj", „Usuń".
- Testy: `tests/test_sets_ui.py` (3); zakres `test_sets_ui`, `test_home`, `test_sets_api`, `test_players_api` — 54 passed; pełnej suity nie uruchamiano. Ręcznie (375 px): 7 kroków z karty przeszło (nowa beczka, „Dodaj taki sam", wymiana piórka z historią, `last_set`, wycofany element znika z wyboru, cudzy profil bez przycisków zmian, gość z przyciskami); po zrzucie poprawiono układ (`details.player-card` jako blok).
- Uwaga: wymiana z chwilą sprzed początku bieżącego wpisu dostaje 422 z komunikatem — to zachowanie API, UI je pokazuje.

## 2027-01-02 — T09.4 — usunięcie konta, gracz zostaje gościem (19.9.0)

- `POST /api/account/delete` `{"confirm_nick"}`: wiersz `user` zanonimizowany (`deleted-{id}@invalid`, bez hasła, `google_sub`, wersji noty), gracz dostaje `user_id = NULL` i traci awatar (plik kasowany po commicie), inne przeglądarki wylogowane (`end_other_sessions`), bieżąca też (`logout_user`); log `account_delete`. Zły nick → 422 `bad_confirm`, admin → 409 `admin_account`.
- UI: na dole własnego profilu „Usuń konto" → ekran ze skutkami, pole na nick, czerwony przycisk aktywny po zgodnym nicku, „Anuluj"; po sukcesie `/login`. Admin nie ma przycisku.
- Odpowiedzi właściciela: potwierdzenie przez wpisanie nicku (jedno rozwiązanie dla kont z hasłem i Google), admin nie usuwa konta, **konta zanonimizowane nie liczą się do `DART_MAX_USERS`** — za zgodą właściciela jedna zmiana w `app/routers/oidc.py` (licznik pomija `deleted-%@invalid`), wbrew zapisowi „oidc.py bez zmian" z karty.
- Nota `/prywatnosc`: zdjęte wszystkie `(wkrótce)` i zdanie objaśniające znaczniki (0 wystąpień), opis usunięcia konta zgodny z kodem, `PRIVACY_VERSION` bez zmian. W `tests/test_privacy.py` usunięto wymaganie frazy „(wkrótce)" — sprzeczne z decyzją 5 karty.
- Zdarzenie `account_deleted` (zbiór w `test_usage`). Testy: `tests/test_account_delete.py` (10) + test limitu w `tests/test_oidc.py`; zakres 92 passed. Pełnej suity nie uruchamiano. Ręcznie (375 px): usunięcie jednorazowego konta → `/login`, gracz został gościem; nie sprawdzone: konto Google w przeglądarce.

## 2027-01-01 — T09.3 — scalanie gości i cofnięcie, rejestr kolumn gracza (19.8.0)

- Nowa tabela `player_merge` i `services/merge.py`: `PLAYER_COLUMNS` (kolumny z `player_id` przenoszone przy scaleniu), `EXCLUDED`, `merge_players`, `undo_merge`; `moved_rows` zapisuje klucze przeniesionych wierszy (w tym zestawy, którym zdjęto „domyślny").
- `POST /api/players/{id}/merge` (gość → gość: każdy zalogowany; gość → konto, które grało: tylko admin, inaczej 403), `GET /api/players/{id}/merge-preview` (liczba lotek do potwierdzenia); `POST /api/admin/merges/{id}/undo` (409 `merge_chain`, `already_undone`), `GET /api/admin/merges`.
- Nick scalonego gościa zostaje zajęty (odpowiedź właściciela). Dozwolone także przy trwającym meczu/treningu i gdy oba miejsca w meczu zajmuje ten sam gracz.
- UI: „Scal z…" w profilu gościa (gracze z kontem tylko dla admina) z potwierdzeniem i liczbą lotek; „Scalenia" z „Cofnij" w panelu admina. Nota `/prywatnosc`: zdjęty `(wkrótce)` przy „scalać i usuwać".
- Test metadanych pilnuje, żeby każda kolumna z FK do `player.id` była w rejestrze albo w `EXCLUDED`. Zdarzenia `player_merged`, `player_merge_undone`.
- Testy: `tests/test_player_merge.py` (14); zmienione: zbiór zdarzeń w `test_usage` oraz jedna asercja w `test_players_api` (stare `(wkrótce)` przy gościach — sprzeczne z decyzją 9 karty); zakres 121 passed. Pełnej suity nie uruchamiano. Ręcznie (375 px): scalenie z profilu, profil docelowego, cofnięcie w panelu admina.

## 2027-01-01 — T17.5 — poprawki po review: start aplikacji, cache powłoki (19.7.1)

- `trainings.reannotate_all`: każda sesja w `try/except`; zła sesja zostaje w logu (`Nie poprawiono lotek treningu <id>`), start aplikacji nie pada. Rollbacku nie trzeba: `reannotate_training` liczy wszystko przed zapisem wierszy.
- `sw.js`: do cache trafiają tylko `/` i `/static/*`; `/usage`, `/nick`, `/login` idą zwykłym fetch.
- Wylogowanie czyści `dart-shell` (`caches.delete`) przed wysłaniem formularza; kolejka w IndexedDB zostaje.
- Testy: `tests/test_training_darts.py` (2 nowe: pominięcie złej sesji, start aplikacji), `tests/test_pwa.py` (asercja `pathname === "/"`), `tests/test_home.py` (czyszczenie cache przy wylogowaniu); zakres 61 passed, pełnej suity nie uruchamiano.
- Ręcznie (375 px, zalogowany): `/usage` dla nie-admina → 404 i nie trafia do cache; w cache są `/`, `/static/logo.svg`, `/static/x01-offline.js`. Nie sprawdzone: tryb samolotowy i wylogowanie w przeglądarce.

## 2027-01-01 — T10 — awatar ze zdjęcia (19.7.0)

- `services/avatars.py`: zdjęcie (JPEG, HEIC…) → kadr kwadratowy ze środka, 256 px, WebP 80, bez EXIF; pliki `DATA_DIR/avatars/{id}-{wersja}.webp`, nowy plik → commit → usunięcie starego; limit `MAX_IMAGE_PIXELS = 40 000 000` (decyzja właściciela), za duży lub nie-obraz → 422 `bad_image`.
- API: `POST`/`DELETE /api/players/me/avatar`, `GET /api/players/{id}/avatar?v=` (tylko zalogowani, `immutable`), `DELETE /api/admin/players/{id}/avatar` (log `avatar_delete`); `avatar_url` w graczach i w `players` meczu; gość zawsze `null`.
- UI: jedna funkcja `avatarFill` (zdjęcie albo inicjały w kolorze z `id % 3`) na liście, w profilu, nagłówku i tablicy meczu (aktywny gracz 48 px); edycja własnego zdjęcia (canvas 512 px JPEG, podgląd, „Zapisz", „Usuń zdjęcie"), admin usuwa cudze zdjęcie. Nota `/prywatnosc`: „(opcjonalnie)" bez „wkrótce", `PRIVACY_VERSION` bez zmian.
- Nowe zależności z karty: `pillow`, `pillow-heif` (w `pyproject.toml`; zainstalowane lokalnie w `.venv`). Zdarzenia `avatar_uploaded`, `avatar_deleted`.
- **Uwaga dla właściciela: sprawdź pamięć VM (`journalctl`, `free -m`) po pierwszym wgraniu zdjęcia.**
- Testy: `tests/test_avatar.py` (12); zmienione tylko zbiór zdarzeń w `test_usage` i oczekiwany kształt gracza w `test_players_api` (`avatar_url`); zakres 144 passed. Pełnej suity nie uruchamiano. Ręcznie (375 px): wgranie zdjęcia, nagłówek, profil, tablica meczu; nie sprawdzone: prawdziwe zdjęcie z telefonu i HEIC w przeglądarce.

## 2027-01-01 — T09.2 — usuwanie gości i panel admina graczy (19.6.0)

- `DELETE /api/players/{id}`: każdy zalogowany usuwa gościa (`deleted_at`, wpis `player_log` `delete`; nick zostaje zajęty; konto → 403). Przycisk „Usuń gościa" w profilu gościa.
- Admin (`/api/admin/players`, nie-admin dostaje 404): lista wszystkich graczy (`empty` dla kont), `restore`, `takeover` (gość + puste konto; niepusty → 409 `not_empty`, złe cele → 422 `bad_takeover`), dziennik gracza (50 wpisów). Sekcja „Admin" w zakładce Gracze tylko dla admina (`is_admin` w szablonie, osobny skrypt).
- Odpowiedzi właściciela: pusty gracz konta po przejęciu usuwany na stałe (z zestawem „Domyślny", elementami i własnym logiem); nick po przejęciu zostaje nick gościa.
- Zdarzenia `guest_deleted`, `player_restored`, `guest_taken_over` (zbiór w `tests/test_usage.py` rozszerzony). Test 10 sprawdza sekcję po `id="admin-section"`, bo tekst „Admin" jest też w potwierdzeniu usunięcia.
- Testy: `tests/test_admin_players.py` (przypadki 1–11 + lista admina), zakres 74 passed; pełnej suity nie uruchamiano. Ręcznie (375 px i desktop): usunięcie gościa, panel admina (przywracanie, lista, historia); „Podepnij" sprawdzone tylko testami.

## 2027-01-01 — T15b.2 — gra bez sieci: IndexedDB, powłoka w `sw.js`, rozbieżność do `/usage` (19.5.0)

- Telefon: kolejka poleceń i ostatnia odpowiedź meczu w IndexedDB (`dart` / `matches`, klucz = id meczu); `mgOpen` pokazuje ekran z telefonu i wysyła kolejkę zwykłym `mgPump`; dosyłanie na `online` i co 10 s; `beforeunload` usunięty; lista trwających meczów ma „niewysłane lotki: N"; „Trasa wróci po połączeniu"; „Start meczu wymaga sieci".
- `sw.js`: nawigacja i `/static/*` najpierw sieć, przy błędzie kopia z cache; `/api/*` nigdy; przekierowania nie trafiają do cache.
- API: `DartInput.offline` i `local_state`; lotka `offline` bez celu; zdarzenia `dart_offline` i `offline_mismatch` (w `tests/test_usage.py` zmieniony tylko zbiór zdarzeń, w `test_pwa` asercja `caches` wg karty).
- Odpowiedzi właściciela: nota `/prywatnosc` **bez zmian** (nie dopisujemy, `PRIVACY_VERSION` bez zmian — CLAUDE.md wymaga zgodności noty z kodem, do ponownej decyzji); kolejka po wylogowaniu zostaje w telefonie; lotka rzucona przy nieznanej trasie („Trasa: …") też bez celu — idzie tą samą flagą `offline`, więc zalicza się też do `dart_offline`.
- Testy zakresu: 116 passed (matches_api, pwa, usage, match_setup, home, match_race, match_speed, route_prefs); pełnej suity nie uruchamiano. Ręcznie (375 px, symulowany brak sieci przez podmieniony `fetch` i `navigator.onLine`): kolejka po przeładowaniu dosłana, lotki offline bez celu, lista, Start offline, cache powłoki. Nie sprawdzone: prawdziwy tryb Offline w DevTools (kroki 2, 4), krok 5 (rozjechanie kolejki w IndexedDB).

## 2027-01-01 — T19.1 — statystyki treningowe i mapa pól, silnik (19.4.0)

- `app/services/training_stats.py`: `training_stats(game, sessions, darts)` dla 6 gier, `field_map` (znane i wnioskowane cele), `variant_key`.
- Wyniki gry tylko z sesji `finished`; liczby z lotek ze wszystkich sesji.
- Decyzje wykonawcy: słowniki bez danych to `{}`; `visit_bands` bez danych to same zera; `_band` z `stats.py` użyte bez zmian.
- Testy zakresu: 15 testów karty; z testami T16.1: 32 passed. Pełnej suity nie uruchamiano (puszcza właściciel).

## 2027-01-01 — T17.4 — lotki treningu X01 solo i checkout: punkty, bust, wizyta (19.3.3)

- `trainings.add_dart` dla `x01_solo` i `checkout` liczy `points`, `is_bust`, `visit_no` i `dart_no` jak mecz: bust i zamknięcie ze stanu X01 (w checkout — bieżąca próba), bust zeruje wcześniejsze lotki wizyty, bust i koniec próby kończą wizytę.
- `reannotate_training` / `reannotate_all`: naprawa lotek już zapisanych, wołana przy starcie aplikacji (`lifespan`, po `ensure_default_sets`); zmienia tylko różniące się wiersze, drugi start nic nie zmienia.
- Poza kartą: cofnięcie lotki w tych grach też liczy pola od nowa (inaczej cofnięty bust zostawiał wizytę wyzerowaną); test `test_undo_of_bust_restores_visit`.
- Testy: `tests/test_training_darts.py` (przypadki 1–7 z karty + cofnięcie bustu); zakres 51 passed. Pełnej suity nie uruchamiano.

## 2027-01-01 — T15.4 — kolejka lotek nie gubi lotek (19.3.2)

- `mgPump`: sieć, 5xx, 408 i 429 zostawiają kolejkę i pokazują „Nie zapisano: N — Ponów"; 401 też, z komunikatem „Sesja wygasła — zaloguj się w nowej karcie, lotki czekają"; `seq_gap`/`seq_conflict`/`match_closed` odświeżają stan z serwera; inny 4xx zdejmuje tylko to polecenie i kolejka idzie dalej.
- Polecenie pamięta swój mecz (`matchId`); odpowiedź starego meczu jest ignorowana, kolejka i `mg.data` nowego zostają nietknięte.
- `mgOpen` innego meczu przy niepustej kolejce albo trwającej wysyłce zostaje w bieżącym meczu z komunikatem „Poczekaj, aż zapiszą się lotki (N)"; kolejka wysyła się w tle.
- Testy: 2 nowe w `tests/test_match_setup.py`; zakres `test_match_setup`, `test_home` zielony, pełnej suity nie uruchamiano. Ręcznie (375 px, podmieniony `fetch`): 502, 401, zmiana meczu przy kolejce, „Ponów" — działa.

## 2027-01-01 — T21.1 — analiza trafień z tarczy i porównanie zestawów, silnik (19.3.0)

- `app/services/board_stats.py`: `group` (przesunięcie, rozrzut RMS, centrum), `heatmap` (siatka `cell_mm`, klucze `i,j` w polu `cells`), `compare_sets` (2–3 zestawy: `set_stats` bez zmian + `board`).
- Lotki bez współrzędnych, bez celu, z celem `ANY` albo bez znanego środka (pudło, single — T20.1 Q1) są pomijane.
- Kształt wyniku `heatmap` (`cells` zagnieżdżone) to moja interpretacja karty; do potwierdzenia w T21.
- Testy zakresu: 26 passed (razem z testami T16.1). Pełnej suity nie uruchamiano (puszcza właściciel).

## 2027-01-01 — T20.1 — geometria tarczy, silnik (19.2.0)

- `app/games/board.py`: `field_at(x, y)` (mm od środka, y w górę) i `field_centre(seg, ring)`; granice drutów wg karty.
- Wspólne przypadki B1–B20 w `tests/board_cases.json` (port JS w T20).
- Q1 (środek pola single) bez odpowiedzi: `field_centre` dla S zwraca `None`, test C6 jest pominięty (`skip`) do decyzji.
- Testy zakresu: 62 passed, 1 skipped. Pełnej suity nie uruchamiano (puszcza właściciel).

## 2027-01-01 — T16b.1 — ELO, silnik (19.1.0)

- `app/services/elo.py`: `replay(matches)` liczy ELO od nowa z meczów `finished` (K 32 do 10 meczów, potem 20; miejsca wg zwycięzcy, setów i legów; remisy).
- Mecze pomijane: niezakończone, 1 gracz, wszyscy to ten sam gracz po scaleniu.
- Q1 (ten sam gracz na dwóch miejscach w meczu 3–4 graczy) bez odpowiedzi: pominięta tylko ich wzajemna para (decyzja 6), bez testu.
- Testy zakresu: 10 passed. Pełnej suity nie uruchamiano (puszcza właściciel).

## 2027-01-01 — T13c — preferencje trasy w treningach (19.0.1)

- `services/trainings.py`: oba wywołania `next_target` dostają preferencje gracza sesji (`players.route_preferences`, ta sama funkcja co mecz), czytane przy każdym wywołaniu.
- Działa w X01 solo i checkout; pozostałe gry ignorują preferencje; `target_inferred` bez zmian.
- Testy w `tests/test_trainings_prefs.py` (4 przypadki z karty); zakres: 112 passed. Pełnej suity nie uruchamiano.

## 2027-01-01 — T13b — preferencje trasy i znaczek N-darter (19.0.0)

- `PUT /api/players/{id}/prefs` (kształt `order`/`doubles`/`show_route`, 422 `bad_prefs`, uprawnienia jak przy nicku) i pole `prefs` w `GET /api/players`; zepsuty JSON w bazie daje domyślne. Funkcje `read_prefs`/`route_preferences` w `services/players.py`.
- Mecz liczy trasę i cel wnioskowany z preferencji gracza na aktywnym miejscu; `match_json` ma `route_view` (`show`, `darter`).
- UI: sekcja „Trasa" w profilu (checkbox, ↑↓, ulubione doubly), „Pokazuj trasę: nie" chowa tylko napis trasy, znaczek „N-darter w grze". Zdarzenie `route_prefs_changed`.
- Poprawione testy zależne od kształtu odpowiedzi: `test_players_api.py` (pole `prefs`), `test_match_speed.py` (pole `route_view`), `test_usage.py` (zdarzenie).
- Testy w `tests/test_route_prefs.py`; zakres (route_prefs, players, usage, mecz, trasa, UI): zielone. Ręcznie (375 px): zapis, błąd `D25`, „D16, D20", znaczek 9→10, ukrycie trasy. Niesprawdzone: brak sekcji w cudzym koncie (tylko `can_edit`). Pełnej suity nie uruchamiano.

## 2027-01-01 — T18 — UI treningów (18.0.0)

- Zakładka Trening: formularz (gracz lub gość, zestaw, 6 gier z wariantami; X01 solo z tą samą funkcją startu `readStartScore` co mecz), lista „Trwające treningi" i ekran `#trening/<id>`: duży cel, postęp, ostatnie lotki (trafienia wyróżnione), klawiatura pól z podświetleniem celu, „↶" i toast „Cofnij", „Ponów", menu „Zakończ trening".
- Podsumowanie wg gry z „Jeszcze raz" (nowy `client_id`, config bez pól `null` — obejście tej samej niespójności `config()` silników co w T17.3) i „← Trening".
- Wspólne z meczem: `mgLabel`, `mgKeyClass`, `mgKey`, `mgToast`, wake lock. Bez klawiatury fizycznej i `mgParse` — wg decyzji T15.3 (karta T18 pkt 8 o nich mówiła wcześniej).
- Testy w `tests/test_training_ui.py`; zakres: 85 passed. Smoke ręczny w widoku 375 px: każda gra (start, 3 lotki, cofnij, „Zakończ trening", podsumowanie), „Jeszcze raz" (celność, checkout 121, zegar z limitem), błąd sieci → „Ponów" bez duplikatu, „Wróć" z listy. Niesprawdzone: trening każdej gry doprowadzony do naturalnego końca i test na prawdziwym telefonie. Pełnej suity nie uruchamiano.

## 2027-01-01 — T17.3 — treningi: API (17.0.0)

- Tabela `training_session` i `POST/GET /api/trainings` (start z `client_id`, lista trwających, sesja), lotki, `undo` i `end` z `client_seq`, `duplicate` i warunkowym UPDATE-em numeru polecenia (jak mecz, T14.3).
- Lotka zapisuje cel z `next_target` (`target_inferred` tylko w `x01_solo` i `checkout`), `remaining_before` w tych dwóch grach i `training_id`; po ostatniej lotce status `finished` i `summary`; cofnięcie w ukończonym treningu wraca do gry, `end` daje `abandoned` z `summary`.
- Sześć zdarzeń `training_*` w `usage.EVENTS` (+ `tests/test_usage.py`).
- Obejście uzgodnione z właścicielem: serwis odtwarza stan przez `game.start` i `apply`, bo `config()` w `target_practice` i `checkout` nie przyjmuje własnego wyniku (`training.replay` rzuca `ValueError`) — po poprawce silników wrócić do `replay`.
- Testy w `tests/test_trainings_api.py`; zakres: 112 passed. Pełnej suity nie uruchamiano (puszcza właściciel).

## 2027-01-01 — T15b.2a — wpis lotki bez czekania na serwer (16.4.0)

- Ekran meczu liczy lotki od razu licznikiem `X01Offline` (`/static/x01-offline.js`): tablica, wizyta, baner lega, wibracja i toast „Cofnij" z stanu lokalnego.
- Polecenia idą do serwera w tle z kolejki `mg.queue` (po jednym, `client_seq` nadawany przy wysyłce); klawisze lotek nie zależą od wysyłki. Rozjazd z serwerem (`data.darts`, `seq_gap`, `seq_conflict`, `match_closed`) → stan z serwera i komunikat.
- Trasa w wizycie przesuwana lokalnie (`Trasa: …`, gdy lotka poza trasą), „↶" usuwa niewysłaną lotkę lokalnie, zestaw i „Przerwij mecz" tylko przy pustej kolejce, błąd sieci → „Nie zapisano: N — Ponów", `beforeunload`, koniec meczu → „Zapisuję…".
- `tests/test_home.py`: dopuszczony jeden skrypt z własnej domeny (`/static/x01-offline.js`) — za zgodą właściciela.
- Ręcznie (375 px, wolna sieć, offline): 6 szybkich T20, trasa `[T20] T20` → `[T20]`, „↶" od razu, „Nie zapisano: 3 — Ponów" → serwer ma 9 lotek. Niesprawdzone: kroki 4–6 z karty; `node tests/js/x01_offline.test.mjs` (brak `node` lokalnie). Testy zakresu: 87 passed; pełnej suity nie uruchamiano.

## 2027-01-01 — T14.4 — szybszy zapis lotki (16.3.0)

- `add_dart` odtwarza mecz raz (stan przed lotką), stan po lotce to `throw_dart`; nowa lotka dostaje wizytę, punkty i bust ze stanów przed i po — bez `annotate` całego meczu.
- `match_json(db, match, state=None)` przyjmuje gotowy stan z `add_dart`, nie opisuje wierszy i czyta lotki tylko bieżącego lega.
- Nowe pole `darts` w odpowiedzi meczu: `[[seg, ring], …]` wszystkich lotek po kolei (dla licznika z T15b.2a); `add_dart` zwraca teraz też stan po lotce.
- Czas `POST` 90. lotki (lokalnie, mediana z 5 meczów): przed 45 ms, po 26 ms; `GET` meczu 23 → 19 ms.
- Testy w `tests/test_match_speed.py`; zakres meczowy: 89 passed. Pełnej suity nie uruchamiano (puszcza właściciel).

## 2027-01-01 — T16.1 — statystyki meczowe, silnik (16.2.0)

- `app/services/stats.py`: `player_stats` i `set_stats` na zwykłych rekordach (`MatchRec`, `LegRec`, `DartRec`), bez FastAPI i SQLAlchemy.
- Średnie, first9, double'e i checkout %, checkout na wizytę, legi, wizyty i przedziały, trafienia, bilans, h2h 1 na 1, mecze mieszane per zestaw.
- Za zgodą właściciela poprawiono oczekiwane wartości S2, S5 i S10: S20 przy 40 to próba na D20 (D20 1/2, checkout 25 %; B 50 %).
- Testy zakresu: 84 passed. Pełnej suity nie uruchamiano na prośbę właściciela.

## 2027-01-01 — T15.3 — wygląd ekranu meczu (16.1.3)

- Ekran meczu od góry: tablica, baner lega, wizyta i trasa, „Ponów", komunikat, szybki rząd, klawiatura, zestawy, „Przerwij mecz"; bez nagłówka „Mecz", „← Mecze" i „⋯".
- Trasa tylko do końca bieżącej wizyty (`Trasa: [T20] T20 S20`); bez „Zostaje N" i „N lotek do końca"; PUDŁO obok ↶, ostatni rząd 25 i BULL.
- Jeden zapis pól przez `mgLabel` (S20, D19, T20, 25, BULL, PUDŁO), także w toaście; napisy sekcji formularza wewnątrz pól.
- Usunięta klawiatura fizyczna (`mv-typed`, `mgParse`, `keydown`); API dalej przyjmuje `input_mode` `kbd`.
- Testy w `tests/test_match_setup.py` + sprawdzenie ręczne na 375 px; zakres: 32 passed. Pełnej suity nie uruchamiano (puszcza właściciel).

## 2027-01-01 — T14.3 — poprawki po review T11.1c–T15.2 (16.1.2)

- Start aplikacji commituje `ensure_default_sets`: gracze sprzed T11.1c dostają zestaw „Domyślny" (trwale, bez duplikatu po kolejnym starcie).
- Numer polecenia zajmuje warunkowy UPDATE (`_claim_seq`) jako pierwszy zapis lotki, cofnięcia, poprawki, zmiany zestawu i przerwania; przegrany wyścig dostaje odpowiedź jak na powtórkę.
- Testy: `tests/test_match_race.py` (5 przypadków, dwie sesje na jednej bazie) i test startu w `tests/test_sets_api.py`. Zakres karty: 66 passed; pełnej suity nie uruchamiano (puszcza właściciel).

## 2027-01-01 — T17.2c — silniki treningu: liczba w checkoucie i preferencje trasy (16.1.0)

- `checkout.summary` ma pola `current_number` i `remaining` (`match.scores[0]`).
- Każda gra z `GAMES`: `next_target(state, prefs=None)`; `x01_solo` i `checkout` używają `RoutePreferences`, pozostałe ignorują.
- `_eligible_numbers` zostaje przy domyślnych preferencjach; `apply` bez zmian.
- Testy w `tests/test_training_2.py`; zakres `test_training_1/2`: 67 passed. Pełnej suity nie uruchamiano na prośbę właściciela.

## 2027-01-01 — T17.2b — Bob's 27: runda bull tylko za bull (16.0.2)

- Runda 21: punkty tylko za trafienie w bull (S25 = +25, D25 = +50); lotki poza bullem dają 0, zero trafień = −50.
- 5 przypadków akceptacyjnych w `tests/test_training_1.py` (`test_bobs27_bull_round_scores_only_for_bull`).
- Testy zakresu: 38 passed. Pełnej suity nie uruchamiano na prośbę właściciela.

## 2027-01-01 — poprawka T14.1: powtórka lotki kończącej mecz (16.0.1)

- `add_dart` sprawdza `client_seq` przed statusem meczu: powtórka lotki, która zamknęła mecz, dostaje 200 `duplicate` zamiast 409 `match_closed`.
- Nowa lotka do zakończonego meczu nadal dostaje `match_closed`. Test: `test_retry_of_match_ending_dart_is_a_duplicate`.
- Testy zakresu: 38 passed. Pełnej suity nie uruchamiano na prośbę właściciela.

## 2027-01-01 — T15.2 — UI: ekran gry (16.0.0)

- Ekran `#mecz/<id>`: tablica, wizyta, trasa, szybki rząd, klawiatura pól w kolorach tarczy, klawiatura fizyczna, toast „Cofnij", BUST, baner końca lega, zmiana zestawu między legami.
- Polecenia po kolei z `client_seq`; błąd sieci → „Ponów" z tym samym ciałem; `leg_locked` → pytanie o odblokowanie; wibracja i Wake Lock.
- Podsumowanie meczu, przerwanie, lista „Trwające mecze" z „Wznów"; pole `quick` w odpowiedzi API (7 przypadków w `tests/test_match_quick.py`).
- Powtórka lotki kończącej mecz dostaje z API 409 `match_closed` (kolejność sprawdzeń w `add_dart`, T14.1) — UI odświeża wtedy stan; poprawka po stronie serwera to osobna decyzja.
- Pełny `pytest`: 343 passed; sprawdzenie ręczne na 375 px wykonane.

## 2027-01-01 — T14.2 — mecz API: korekty (15.0.0)

- Cofnij (z `unlock` dla zakończonego lega i meczu), poprawka lotki w bieżącym legu (`patch_conflict` przy zmianie przebiegu), zmiana zestawu między legami, przerwanie; wszystkie z `client_seq` i powtórką bez skutku.
- `GET /api/matches?status=in_progress` (lista do wznowienia) i `GET /api/matches/{id}/summary` (miejsce, legi, sety, avg3, najlepsza wizyta i checkout).
- Zdarzenia usage: `dart_undone`, `dart_corrected`, `leg_unlocked`, `match_set_changed`, `match_abandoned`.
- 19 przypadków akceptacyjnych w `tests/test_matches_api.py`. Pełny `pytest`: 336 passed.

## 2027-01-01 — T15.1 — UI: start meczu (14.0.0)

- Zakładka Mecz: wybór 2–4 graczy, gość na miejscu, kolejność (↑, ↓, ✕, losowanie) i zestaw każdego gracza z „+ nowy zestaw".
- Reguły: start, wejście, wyjście, legi, sety i koniec lega (3–4 graczy); `client_id` stały przy ponowieniu.
- Start → `#mecz/<id>` z zaślepką do T15.2; zakładka to część adresu przed „/".
- Poprawiono `tests/test_usage.py`: zbiór `usage.EVENTS` o 4 zdarzenia z T14.1. Pełny `pytest` po rebase: 318 passed.

## 2027-01-01 — T17.2 — treningi: silnik 2 (13.0.0)

- Dodano Punktowanie, Checkout z trybami losowym i 121 oraz X01 solo na wspólnych silnikach X01 i trasy.
- Losowanie checkoutów ogranicza liczby do tych, które da się zamknąć w limicie wizyt.
- `darts` w Checkout musi być liczbą całkowitą (3 albo 9), `3.0` daje `ValueError`.
- Po rebase na `main` (razem z T15b.1 i T17.1): testy treningów, X01, trasy i deployu: 127 passed; test node licznika offline zielony. Pełnej suity po rebase nie uruchamiano na prośbę właściciela (przed rebase: 288 passed).

## 2027-01-01 — T17.1 — treningi: silnik 1 (12.0.0)

- Dodano rejestr gier i wspólny, niezmienny typ celu treningowego.
- Zaimplementowano Dookoła zegara, Celność na polu z presetami i losowym double oraz Bob's 27.
- Dodano testy konfiguracji, punktowania, postępu, seedów i zakończeń sesji.
- `tests/test_training_1.py`: 33 passed. Pełnej suity nie uruchamiano na prośbę właściciela; zostanie uruchomiona ręcznie po mergu.

## 2027-01-01 — T15b.1 — licznik X01 offline w JS i test node (11.0.0)

- Dodano niezmienny licznik `app/static/x01-offline.js`, zgodny z silnikiem Python i wspólnymi przypadkami X01.
- Rozszerzono `tests/x01_cases.json` o dwa przypadki dla straight-out i master-out.
- Dodano test node oraz krok „Licznik offline (node)" w workflow CI.
- Node 26.15.1: 30 passed; ukierunkowany pytest: 29 passed. Pełnej suity nie uruchamiano na prośbę właściciela; zostanie uruchomiona ręcznie po mergu.

## 2027-01-01 — T14.1 — rdzeń API meczu X01 (10.0.0)

- Dodano start idempotentnego meczu, zapis lotek z `client_seq`, stan z replay silnika i podpowiedź trasy.
- Zapisano adnotacje lotek, historię legów, zestawy per leg i miejsca dla trybu placements.
- Testy zakresu X01 i API: 44 passed; pełnej suity nie uruchamiano na prośbę właściciela.

## 2027-01-01 — T11.1b — poprawki po review: komunikaty błędów w UI, historia slotu, `usage.bump` (9.0.2)

- `api()` w `app.html` czyta pole `message` z odpowiedzi API zamiast `detail.message` (`d4f6fc2`).
- `set_component_at` odrzuca `at` wcześniejsze niż koniec ostatniego zamkniętego wpisu w slocie (`d4f6fc2`, `1fde479`).
- `usage.bump` zapisuje licznik we własnej sesji na `db.get_bind()` bez ruszania transakcji wywołującego (`d4f6fc2`, `1fde479`).
- Dopisano 6 testów: 4 w `tests/test_sets_api.py` i 2 w `tests/test_usage.py` (w `bb58992`); pełny `pytest`: 244 passed.

## 2027-01-01 — T11.1c — domyślny zestaw dla każdego gracza (9.1.0)

- Nowe konta i goście dostają zestaw „Domyślny" z czterema elementami startowymi.
- Przy starcie aplikacji uzupełniane są istniejące aktywne profile bez zestawu; archiwizacja ostatniego zestawu jest blokowana.
- Testy zakresu: 100 passed; pełnej suity nie uruchamiano na prośbę właściciela.

## 2027-01-01 — T12b — X01: zaczynający rotuje także co set (9.0.1)

- Zmieniono wyliczanie `starter_index` w `_new_leg` na `(set_no - 1 + leg_no - 1) % state.players`.
- Dodano 3 przypadki akceptacyjne w `tests/x01_cases.json`; przed poprawką wszystkie 3 nie przeszły (23 istniejące zielone).
- `tests/test_x01_cases.py`: 26 passed.

## 2027-01-01 — T13 — podpowiadacz trasy X01 (9.0.0)

- Programowanie dynamiczne z cache'em, legalnymi trasami i trudnością pól.
- Preferencje 9-dart, big fish, Bull 50 i uporządkowanych doubli.
- Przykłady 501, 170, 141, 60, 57, liczb bez checkoutu oraz double-in.
- Pełna suita po T12: 190 passed; po integracji na aktualnym `main` zostanie uruchomiona ponownie.

## 2027-01-01 — T12 — silnik X01 (8.0.0)

- Czysty silnik X01 z double/master in/out, bustem całej wizyty i Bull 50.
- Odtwarzanie stanu lotka po lotce, rotacja startera, sety oraz miejsca dla 3–4 graczy.
- Wspólny `tests/x01_cases.json` z 23 przypadkami akceptacyjnymi.
- Pełna suita: 165 passed.

## 2027-01-01 — T11.1 — magazyn elementów i zestawy lotek (7.0.0)

- Dodano API magazynu elementów i zestawów z walidacją atrybutów zależną od rodzaju.
- Historia slotów zapisuje wymiany w czasie; dodano podgląd układu zestawu dla wskazanej chwili, podpowiedzi marki/modelu i archiwizację.
- Zaktualizowano zdarzenia użycia i notę prywatności; pełna suita: 182 passed.

## 2027-01-01 — T09.1 — gracze i goście (6.0.0)

- Zakładka Gracze ma listę, profil publiczny, dodawanie gości i zmianę nicku z kontrolą uprawnień.
- Zmiany nicku zapisują poprzedni i nowy nick w `player_log`; dodano API i zdarzenia użycia.
- Uaktualniono notę prywatności; pełna suita: 170 passed.

## 2027-01-01 — T08c — logowanie po review: bezpieczne sesje i nicki (5.2.0)

- Przywrócono testy kont T06; Google przejmujące konto z hasłem kasuje hasło i wygasza inne sesje.
- Dodano `session_version` z migracją; `/` i autoryzacja API korzystają ze wspólnego sprawdzania sesji.
- Nicki normalizują się do NFC i przyjmują tylko litery łacińskie, cyfry ASCII oraz wskazane znaki.
- Pełna suita: 159 passed; ręczne logowanie, wylogowanie i sesja po restarcie przeszły.

## 2027-01-01 — T08b — poprawki statystyk użycia (5.1.0)

- `/usage` dla administratora pokazuje aktywność w 7 i 30 dni oraz dzienne agregaty z polskimi etykietami i liczbą osób.
- Atomowe liczniki i addytywna migracja scalająca stare duplikaty; retencja 180 dni.
- Dodano testy użycia, uprawnień, agregatów i migracji.
- Pełna suita: 142 passed; ręczne sprawdzenie lokalnego `/usage` przeszło.

## 2027-01-01 — Instalacja PWA przed logowaniem (5.0.1)

- Dodano manifest, metadane aplikacji mobilnej i service worker do stron logowania.

## 2027-01-01 — T08 — statystyki użycia (5.0.0)

- Dzienne zdarzenia pseudonimizowane HMAC, retencja 180 dni.
- Panel /usage tylko dla administratora; API rejestracji zakładek.
- Lokalnych testów nie wykonano.

## 2027-01-01 — T07 — powłoka aplikacji i PWA (4.0.0)

- Główny szablon aplikacji z pięcioma zakładkami, nickiem i inicjałami.
- Manifest, service worker i ikony PWA.
- Testów lokalnych nie uruchomiono; zależności T06 nie są kompletne w venv.

## 2027-01-01 — T06b — logowanie Google i wybór nicku (3.0.0)

- Logowanie Google OIDC z allowlistą lub limitem otwartych kont.
- Konto Google bez gracza przechodzi do publicznego ekranu wyboru nicku i akceptacji noty.
- Testów lokalnie nie uruchomiono; instalacja Authlib/cryptography w venv nie powiodła się.

## 2027-01-01 — T06 — konta z hasłem i gracze (2.0.0)

- Konto User i publiczny Player z nickiem; rejestracja tworzy oba w jednej transakcji.
- Logowanie, rejestracja z kodem, sesje i wylogowanie.
- Strona główna za logowaniem; baza SQLite z ograniczonymi prawami.
- Testów nie uruchomiono na prośbę właściciela.

## 2027-01-01 — T05 — nota prywatności (1.0.0)

- Publiczna strona `/prywatnosc` z wersją noty i pełnym opisem danych, widoczności, retencji i praw.
- Link do noty w stopce strony „wkrótce".
- Pełna suita: 52 passed.

## 2027-01-01 — T04 — utwardzenie HTTP (0.2.0)

- Nagłówki bezpieczeństwa z CSP, ochrona CSRF po Origin, filtr Host.
- Limit żądań awatara 2 MB; konfiguracja akceptowanych hostów.
- Parser `DART_ALLOWED_HOSTS` odcina komentarz inline; `setup-vm.sh` zapisuje komentarz osobno.
- Testy akceptacyjne: 21 passed; pełna suita: 46 passed.

Najnowsze na górze. Wpis: data, karta i tytuł, do 5 punktów, wersja.
Szczegóły zostają w commicie.

## 2027-01-01 — T03 — karta „Dart Krasnal" na krasnal.cc (bilans-kcal 28.0.8)

- `deploy/landing/index.html` w bilans-kcal: trzecia karta z linkiem do `https://dart.krasnal.cc` (commit `8f20d65`).
- Faza 0a zamknięta: `dart.krasnal.cc` na produkcji (v0.1.2), fit, `krasnal.cc` i Pikimocy działają po `setup-vm.sh`.
- Poprawka T02 w trakcie pierwszego uruchomienia: `setup-vm.sh` uruchamia uv w katalogu aplikacji — `sudo -u` dziedziczył katalog wołającego i uv kończył się „Permission denied" (0.1.2).

## 2027-01-01 — T02 — wdrożenie na wspólną VM (0.1.1)

- `deploy/`: `dart.service`, `deploy.sh`, `setup-vm.sh`, `fetch-metadata-env.sh`, `load-oauth-secret.sh`, `README.md` (kroki właściciela).
- `caddy-add-site.sh`: dopisuje blok do wspólnego Caddyfile z walidacją i kopią `.bak-dart`, nie ruszając innych witryn.
- `setup-vm.sh` bezpieczny na wspólnej VM: własny katalog Pythona, własne pliki journald i sudoers (`visudo -cf`).
- `.github/workflows/deploy.yml`: testy → SSH → `deploy.sh`.
- 15 testów akceptacyjnych (`tests/test_deploy_files.py`).

## 2027-01-01 — T01 — szkielet i strona „wkrótce" (0.1.0)

- Aplikacja FastAPI (`app/main.py`, `config.py`, `deps.py`, router `home`), bez `/docs`.
- Strona `/` w kolorach tarczy: logo, nazwa, pasek double, stopka z wersją; bez JS i zasobów zewnętrznych.
- `VERSION`, `VERSIONING.md`, `README.md`, `.gitignore`, `.env.example`.
- 10 testów akceptacyjnych (`tests/test_soon.py`) zielonych.
