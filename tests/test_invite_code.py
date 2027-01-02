"""Kod zaproszenia wpisany z telefonu (zgłoszenie 2027-01-02: iPhone wstawia
półpauzę zamiast łącznika → błąd 500; klawiatura zmienia pierwszą literę na wielką).
Kod w testach: `INVITE` = "test-invite-code" (conftest)."""
import pytest

from conftest import register


@pytest.mark.parametrize("code", [
    "test-invite-code",
    "  test-invite-code ",
    "Test-invite-code",           # wielka pierwsza litera z klawiatury
    "TEST-INVITE-CODE",
    "test\u2013invite\u2013code",  # półpauza (iPhone)
    "test\u2014invite\u2014code",  # pauza
    "test- invite-code",
])
def test_code_typed_on_phone_is_accepted(client, code):
    response = register(client, invite=code)
    assert response.status_code == 303 and response.headers["location"] == "/"


@pytest.mark.parametrize("code", ["testinvitecode", "test-invite-codę", "zły–kod"])
def test_wrong_code_is_rejected_without_server_error(client, code):
    response = register(client, invite=code)
    assert response.status_code == 303
    assert response.headers["location"] == "/register?error=invite"


def test_invite_field_has_no_autocapitalize_or_autocorrect(client):
    html = client.get("/register").text
    field = html.split('id="invite_code"', 1)[1].split(">", 1)[0]
    for attr in ('autocapitalize="none"', 'autocorrect="off"', 'spellcheck="false"'):
        assert attr in field
