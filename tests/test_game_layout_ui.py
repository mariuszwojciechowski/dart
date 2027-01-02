"""T24.1 — ekran gry bez skoków: układ meczu i treningu (test HTML z `GET /`)."""
import re

from conftest import register


def _page(client):
    register(client)
    return client.get("/").text


def _section(html, start, end):
    return html.split(start, 1)[1].split(end, 1)[0]


def _match_game(html):
    return _section(html, 'id="mv-game"', 'id="mv-summary"')


def _training_game(html):
    return _section(html, 'id="tr-game-view"', 'id="tr-summary"')


def _in_order(block, ids):
    positions = [block.index(f'id="{i}"') for i in ids]
    assert positions == sorted(positions), ids


def test_1_match_game_order(client):
    _in_order(_match_game(_page(client)),
              ["mv-back", "mv-board", "mv-route", "mv-quick", "mv-keys", "mv-retry", "mv-abandon"])


def test_2_darter_badge_is_span_next_to_route(client):
    block = _match_game(_page(client))
    assert re.search(r'<span id="mv-darter"', block)
    between = block[block.index('id="mv-route"'):block.index('id="mv-darter"')]
    assert "<div" not in between and "</div>" not in between      # ten sam element nadrzędny


def test_3_banner_overlays_scoreboard_inside_head(client):
    html = _page(client)
    block = _match_game(html)
    head = _section(block, 'id="mv-head"', 'id="mv-route"')
    assert 'id="mv-board"' in head and 'id="mv-banner"' in head
    assert head.index('id="mv-board"') < head.index('id="mv-banner"')
    assert re.search(r"#mv-head\s*\{[^}]*position:\s*relative", html)
    assert re.search(r"\.mv-banner\s*\{[^}]*position:\s*absolute", html)


def test_4_training_game_order(client):
    _in_order(_training_game(_page(client)), ["tr-back", "tr-target", "tr-mods", "tr-keys", "tr-retry"])


def test_5_bottom_tabs_hidden_in_game(client):
    html = _page(client)
    assert re.search(r"body\.in-game\s+nav\.tabs\s*\{[^}]*display:\s*none", html)
    assert "classList.toggle(\"in-game\"" in html


def test_6_no_training_toast(client):
    html = _page(client)
    assert 'id="tr-toast"' not in html and '"tr-toast"' not in html


def test_7_input_switch_labels_and_no_innerhtml(client):
    html = _page(client)
    assert '"Tarcza"' in html and '"Klawiatura"' in html
    assert "innerHTML" not in html
