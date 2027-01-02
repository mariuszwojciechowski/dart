"""T15.1 — zakładka Mecz: formularz startu meczu i widok meczu.
Testy akceptacyjne z karty T15.1: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
import re

from conftest import register


def test_home_has_match_setup_and_match_view(client):
    register(client)
    r = client.get("/")
    assert r.status_code == 200
    assert 'id="match-setup"' in r.text
    assert 'id="match-view"' in r.text


# --- T15.3: wygląd ekranu meczu (testy z karty, nie zmieniaj) ---------------

def _home(client):
    register(client)
    return client.get("/").text


def test_match_screen_has_no_back_menu_or_left_line(client):
    html = _home(client)
    for forbidden in ('id="mv-menu-btn"', 'id="mv-left"'):
        assert forbidden not in html


def test_match_screen_order_keys_sets_abandon(client):
    html = _home(client)
    assert html.index('id="mv-keys"') < html.index('id="mv-sets"') < html.index('id="mv-abandon"')


def test_board_is_first_element_with_id_in_game(client):
    html = _home(client)
    # T24.1 (decyzja właściciela 2027-01-02): pasek z `← Mecz`, zaraz po nim `#mv-head` z tabelą wyników
    game = html.split('id="mv-game"', 1)[1]
    assert re.match(r'\s*>\s*<div class="mv-bar"><button[^>]*id="mv-back"[^>]*>[^<]*</button></div>\s*'
                    r'<div id="mv-head">\s*<div id="mv-board"', game)


def test_match_screen_has_no_old_texts(client):
    html = _home(client)
    for text in ("lotek do końca", "Zostaje ", "BULL 50"):
        assert text not in html


def test_match_screen_has_no_physical_keyboard(client):
    html = _home(client)
    for text in ("mv-typed", "mgParse", "Klawiatura:"):
        assert text not in html


# --- T15b.2a: wpis lotki bez czekania na serwer (testy z karty, nie zmieniaj) ---

def test_offline_counter_is_loaded_before_main_script(client):
    html = _home(client)
    tag = '<script src="/static/x01-offline.js"></script>'
    assert tag in html
    assert html.index(tag) < html.index("<script>")


def test_dart_keys_do_not_depend_on_busy(client):
    html = _home(client)
    keys = html.split("function mgRenderKeys", 1)[1].split("async function mgRenderSummary", 1)[0]
    assert "mg.busy" not in keys


# --- T15.4: kolejka lotek nie gubi lotek (testy z karty, nie zmieniaj) ---

def _pump(client):
    html = _home(client)
    return html.split("async function mgPump", 1)[1].split("byId(\"mv-retry-btn\")", 1)[0]


def test_pump_keeps_queue_on_server_errors_and_401(client):
    body = _pump(client)
    assert "status >= 500" in body and "401" in body
    assert body.index("status >= 500") < body.index("mgRefresh")
    assert body.index("401") < body.index("mgRefresh")


def test_pump_ignores_response_of_other_match(client):
    body = _pump(client)
    assert "cmd.matchId" in body and "mg.id" in body
