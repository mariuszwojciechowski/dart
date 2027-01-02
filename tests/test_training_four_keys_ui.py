"""T24.2 — treningi z jednym celem: cztery duże pola i historia kropkami (test HTML z `GET /`)."""
import re

from conftest import register


def _page(client):
    register(client)
    return client.get("/").text


def _rule(html, selector):
    """Treść reguły CSS o dokładnie takim selektorze."""
    match = re.search(rf"(?m)^{re.escape(selector)}\s*\{{([^}}]*)\}}", html)
    assert match, selector
    return match.group(1)


def test_1_four_keys_only_for_three_games(client):
    html = _page(client)
    const = re.search(r"const TR_FOUR_KEYS\s*=\s*new Set\(\[([^\]]*)\]\)", html)
    assert const
    assert set(re.findall(r'"(\w+)"', const.group(1))) == {"target_practice", "around_clock", "bobs27"}
    assert "function trRenderFourKeys(" in html
    assert len(re.findall(r"trRenderFourKeys\(", html)) == 2          # definicja i jedno wywołanie
    assert "TR_FOUR_KEYS.has(t.game)" in html


def test_2_dot_classes_for_each_ring_and_miss(client):
    html = _page(client)
    for cls in ("s", "d", "t", "miss"):
        assert re.search(rf"\.tr-dot\.{cls}\s*\{{", html), cls


def test_3_history_is_one_scrollable_line(client):
    rule = _rule(_page(client), ".tr-last")
    assert "overflow-x: auto" in rule and "flex-wrap: nowrap" in rule
    assert "flex-wrap: wrap" not in rule


def test_4_dot_has_aria_label(client):
    html = _page(client)
    assert 'dot.setAttribute("aria-label"' in html


def test_5_no_innerhtml(client):
    assert "innerHTML" not in _page(client)
