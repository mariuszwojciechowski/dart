"""T13b — preferencje trasy gracza (`player.prefs`) i ich użycie w meczu.
Testy akceptacyjne z karty T13b: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
from datetime import datetime

import pytest
from sqlalchemy import select

from app.models import Dart, Player, UsageDaily
from app.services import players
from conftest import login, register
from test_matches_api import _dart, _start

DEFAULT = {"order": [], "doubles": [], "show_route": True}
READ_DEFAULT = {**DEFAULT, "input": "keys"}      # odpowiedź API (T20a: klucz `input`)
ALA = "ala@example.com"
BARTEK = "bartek@example.com"
ADMIN = "admin@example.com"


@pytest.fixture
def world(client, monkeypatch):
    """Ala i Bartek z kontami, Gość dodany przez Bartka, admin z kontem. Zalogowany: Bartek."""
    monkeypatch.setattr(players, "ADMIN_EMAIL", ADMIN)
    register(client, email=ALA, nick="Ala")
    client.post("/logout")
    register(client, email=ADMIN, nick="Admin")
    client.post("/logout")
    register(client, email=BARTEK, nick="Bartek")
    guest = client.post("/api/players", json={"nick": "Gość"}).json()
    rows = {row["nick"]: row for row in client.get("/api/players").json()}
    return {"ala": rows["Ala"]["id"], "bartek": rows["Bartek"]["id"], "guest": guest["id"],
            "rows": rows}


def _as(client, email):
    client.post("/logout")
    assert login(client, email).status_code == 303


def _prefs(client, player_id, **values):
    body = {**DEFAULT, **values}
    return client.put(f"/api/players/{player_id}/prefs", json=body)


def _usage(client):
    db = client.session_factory()
    try:
        return {row.event: row.count for row in db.scalars(select(UsageDaily))}
    finally:
        db.close()


def _pair(client, world, rules):
    rows = [world["rows"]["Ala"], world["rows"]["Bartek"]]
    response, _ = _start(client, players=rows, rules=rules)
    assert response.status_code == 201
    return response.json()["id"]


def _route_first(body):
    first = body["route"]["visits"][0]["darts"][0]
    return first["seg"], first["ring"]


# --- API ------------------------------------------------------------------------

def test_default_prefs_without_saved_data(client, world):
    assert client.get(f"/api/players/{world['ala']}").json()["prefs"] == READ_DEFAULT
    assert all(row["prefs"] == READ_DEFAULT for row in client.get("/api/players").json())


def test_owner_saves_and_reads_prefs(client, world):
    _as(client, ALA)
    saved = {"order": ["bull_finish", "preferred_doubles"], "doubles": ["D16", "D8"], "show_route": True}
    response = client.put(f"/api/players/{world['ala']}/prefs", json=saved)
    assert response.status_code == 200 and response.json()["prefs"] == {**saved, "input": "keys"}
    assert client.get(f"/api/players/{world['ala']}").json()["prefs"] == {**saved, "input": "keys"}


def test_guest_and_admin_can_edit_but_other_account_cannot(client, world):
    assert _prefs(client, world["guest"]).status_code == 200            # Bartek: prefs Gościa
    denied = _prefs(client, world["ala"], order=["big_fish"])
    assert denied.status_code == 403
    assert client.get(f"/api/players/{world['ala']}").json()["prefs"] == READ_DEFAULT
    _as(client, ADMIN)
    assert _prefs(client, world["ala"], order=["big_fish"]).status_code == 200


@pytest.mark.parametrize("values", [
    {"order": ["x"]}, {"order": ["big_fish", "big_fish"]},
    {"doubles": ["D21"]}, {"doubles": ["T20"]}, {"doubles": ["D5", "D5"]}])
def test_bad_order_or_doubles_are_rejected(client, world, values):
    response = _prefs(client, world["bartek"], **values)
    assert response.status_code == 422 and response.json()["error"] == "bad_prefs"


def test_bad_flag_or_extra_key_is_rejected(client, world):
    assert _prefs(client, world["bartek"], show_route="tak").status_code == 422
    assert _prefs(client, world["bartek"], route_scope="all").status_code == 422


def test_deleted_player_is_404(client, world):
    db = client.session_factory()
    db.get(Player, world["guest"]).deleted_at = datetime(2027, 1, 1)
    db.commit(); db.close()
    assert _prefs(client, world["guest"]).status_code == 404


def test_broken_prefs_in_database_give_defaults_not_500(client, world):
    db = client.session_factory()
    db.get(Player, world["bartek"]).prefs = "{zepsuty"
    db.commit(); db.close()
    assert client.get(f"/api/players/{world['bartek']}").json()["prefs"] == READ_DEFAULT
    match_id = _pair(client, world, {"start_score": 101})
    assert client.get(f"/api/matches/{match_id}").status_code == 200


def test_usage_counts_only_successful_saves(client, world):
    assert _prefs(client, world["bartek"], order=["big_fish"]).status_code == 200
    assert _usage(client)["route_prefs_changed"] == 1
    assert _prefs(client, world["bartek"], order=["x"]).status_code == 422
    assert _prefs(client, world["ala"]).status_code == 403
    assert _usage(client)["route_prefs_changed"] == 1


# --- mecz -----------------------------------------------------------------------

RULES_101 = {"start_score": 101, "out_mode": "double"}


def test_route_and_inferred_target_use_active_players_prefs(client, world):
    _as(client, ALA)
    assert _prefs(client, world["ala"], order=["bull_finish"]).status_code == 200
    match_id = _pair(client, world, RULES_101)
    body = _dart(client, match_id, 11, "S", seq=1).json()
    assert body["state"]["scores"][0] == 90
    assert _route_first(body) == (20, "D")
    _dart(client, match_id, 20, "D", seq=2)
    db = client.session_factory()
    row = db.scalars(select(Dart).where(Dart.client_seq == 2)).one()
    assert (row.target_seg, row.target_ring, row.target_inferred) == (20, "D", True)
    db.close()


def test_other_player_without_prefs_keeps_default_route_and_updates_apply_at_once(client, world):
    _as(client, ALA)
    _prefs(client, world["ala"], order=["bull_finish"])
    match_id = _pair(client, world, RULES_101)
    for seq, (seg, ring) in enumerate([(11, "S"), (0, "MISS"), (0, "MISS")], 1):
        _dart(client, match_id, seg, ring, seq=seq)
    body = _dart(client, match_id, 11, "S", seq=4).json()          # Bartek
    assert body["state"]["active_seat"] == 1 and _route_first(body) == (20, "T")
    _as(client, BARTEK)
    _prefs(client, world["bartek"], order=["bull_finish"])
    assert _route_first(client.get(f"/api/matches/{match_id}").json()) == (20, "D")


def test_route_view_show_flag(client, world):
    _as(client, ALA)
    _prefs(client, world["ala"], show_route=False)
    match_id = _pair(client, world, {"start_score": 101})
    assert client.get(f"/api/matches/{match_id}").json()["route_view"]["show"] is False


def test_nine_darter_badge(client, world):
    _as(client, ALA)
    _prefs(client, world["ala"], order=["nine_dart"])
    match_id = _pair(client, world, {"start_score": 501})
    assert client.get(f"/api/matches/{match_id}").json()["route_view"]["darter"] == 9
    for seq in (1, 2, 3):
        body = _dart(client, match_id, 20, "T", seq=seq).json()
    assert body["route_view"]["darter"] is None                      # Bartek, bez preferencji
    for seq in (4, 5, 6):
        body = _dart(client, match_id, 1, "S", seq=seq).json()
    assert body["state"]["active_seat"] == 0 and body["route_view"]["darter"] == 9


def test_nine_darter_counts_thrown_darts_of_the_leg(client, world):
    _as(client, ALA)
    _prefs(client, world["ala"], order=["nine_dart"])
    match_id = _pair(client, world, {"start_score": 501})
    body = _dart(client, match_id, 20, "S", seq=1).json()
    assert body["route_view"]["darter"] == 10
