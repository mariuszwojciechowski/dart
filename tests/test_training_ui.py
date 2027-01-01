"""T18 — zakładka Trening: formularz, ekran i podsumowanie (test HTML z `GET /`).
Testy akceptacyjne z karty T18: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
import re

from conftest import register

GAMES = ("around_clock", "target_practice", "bobs27", "scoring", "checkout", "x01_solo")
PRESETS = ("t20", "t19", "d16", "s20", "bull", "d_random")


def _page(client):
    register(client)
    return client.get("/").text


def _tab(html):
    return html.split('id="tab-trening"', 1)[1].split('id="tab-statystyki"', 1)[0]


def test_training_tab_is_no_longer_a_placeholder(client):
    tab = _tab(_page(client))
    assert "wkrótce" not in tab
    assert 'id="tr-setup"' in tab and 'id="tr-game"' in tab


def test_form_has_six_games_and_six_presets(client):
    tab = _tab(_page(client))
    for game in GAMES:
        assert f'<option value="{game}">' in tab
    for preset in PRESETS:
        assert f'name="tp_preset" value="{preset}"' in tab


def test_game_screen_has_target_progress_keys_undo_toast_retry_and_menu(client):
    tab = _tab(_page(client))
    for element in ('id="tr-target"', 'id="tr-progress"', 'id="tr-keys"', 'id="tr-mods"',
                    'id="tr-toast"', 'id="tr-retry"', 'id="tr-menu"'):
        assert element in tab
    assert "Zakończ trening" in tab


def test_summary_has_again_and_back_buttons(client):
    html = _page(client)
    assert 'textContent: "Jeszcze raz"' in html
    assert 'textContent: "← Trening"' in html


def test_new_js_does_not_use_innerhtml(client):
    html = _page(client)
    assert "innerHTML" not in html
    assert len(re.findall(r"\binnerHTML\b", html)) == 0
