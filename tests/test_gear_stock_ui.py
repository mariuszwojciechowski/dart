"""T25 — Magazyn: lista elementów i formularz (test HTML z `GET /`)."""
import re

from conftest import register


def _html(client):
    register(client)
    return client.get("/").text


def _body(html, name):
    """Ciało funkcji `name`: od jej początku do następnej funkcji albo stałej na poziomie głównym."""
    start = re.search(rf"(?:async )?function {name}\(", html).start()
    tail = html[start:]
    end = re.search(r"\n(?:async )?function |\nconst |\n// ", tail[10:])
    return tail[: end.start() + 10] if end else tail


def test_1_more_and_retire_hint(client):
    html = _html(client)
    assert "Więcej" in html
    assert "Wycofaj — już nie używasz, historia zostaje" in html


def test_2_delete_asks_for_confirmation(client):
    body = _body(_html(client), "gearStock")
    assert "Usunąć element" in body and "confirm(" in body
    assert body.index("confirm(") < body.index("/api/components/${c.id}`, {method: \"DELETE\"")


def test_3_polish_attribute_names(client):
    html = _html(client)
    for text in ("przód", "kompozyt", "bardzo krótki", "pośredni"):
        assert text in html, text


def test_4_no_top_new_element_button_in_stock(client):
    html = _html(client)
    assert "+ nowy element" not in _body(html, "gearStock")
    assert "+ nowy element" in _body(html, "gearSwapForm")


def test_5_group_header_has_add_button_label(client):
    assert 'aria-label", `Dodaj: ' in _body(_html(client), "gearStock")


def test_6_no_innerhtml(client):
    assert "innerHTML" not in _html(client)
