"""T05 — nota /prywatnosc. Testy akceptacyjne z karty T05: nie zmieniaj ich,
żeby przeszły (CLAUDE.md). Treść noty jest zobowiązaniem wobec graczy —
testy pilnują, żeby nie zgubić żadnego z jej filarów."""
import re

from fastapi.testclient import TestClient

from app.config import PRIVACY_VERSION
from app.main import app

client = TestClient(app, follow_redirects=False)


def _page() -> str:
    r = client.get("/prywatnosc")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    return r.text


def test_privacy_version_is_a_date():
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", PRIVACY_VERSION)


def test_privacy_page_is_public_and_versioned():
    t = _page()
    assert "<title>Dart Krasnal — prywatność</title>" in t
    assert f"Wersja noty: {PRIVACY_VERSION}" in t
    assert 'lang="pl"' in t


def test_privacy_page_has_all_sections():
    t = _page()
    for anchor in ("dane", "widocznosc", "goscie", "gdzie", "retencja", "prawa", "kontakt"):
        assert f'id="{anchor}"' in t, anchor
        assert f'href="#{anchor}"' in t, anchor


def test_privacy_page_states_the_commitments():
    t = _page()
    for phrase in (
        "krasnal@krasnal.cc",
        "bcrypt",                     # hasło tylko jako skrót
        "Google",                     # logowanie i serwer
        "EXIF",                       # awatar bez metadanych i GPS
        "pseudonim",                  # statystyki użycia
        "30 dni",                     # logi serwera
        "180 dni",                    # statystyki użycia
        "zostają jako gość",          # usunięcie konta (decyzja B6)
        "Urzędu Ochrony Danych Osobowych",
        "(wkrótce)",                  # funkcje, których jeszcze nie ma
    ):
        assert phrase in t, phrase


def test_privacy_page_has_no_scripts_and_uses_palette():
    t = _page()
    assert "<script" not in t.lower()
    assert "#141414" in t and "#F1E4C3" in t


def test_privacy_is_linked_from_login_page():
    assert 'href="/prywatnosc"' in client.get("/login").text
