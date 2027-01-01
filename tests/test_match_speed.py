"""T14.4 — jedno odtworzenie meczu na polecenie, opis tylko nowej lotki, pole `darts`.
Testy akceptacyjne z karty T14.4: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
import pytest
from sqlalchemy import select

from app.games import x01
from app.models import Dart, Leg, Match
from app.services import matches
from test_matches_api import _dart, _start, _two_players

FIELDS = ("seat", "visit_no", "dart_no", "remaining_before", "points", "is_bust")


def _counter(monkeypatch):
    calls = {"n": 0}
    original = x01.throw_dart

    def counted(state, dart):
        calls["n"] += 1
        return original(state, dart)

    monkeypatch.setattr(x01, "throw_dart", counted)
    return calls


def _match_with_darts(client, count, rules=None):
    players = _two_players(client)
    match_id = _start(client, players=players, rules=rules)[0].json()["id"]
    for seq in range(1, count + 1):
        assert _dart(client, match_id, 1, "S", seq=seq).status_code == 200
    return match_id


def test_post_replays_the_match_once(client, monkeypatch):
    match_id = _match_with_darts(client, 60)
    calls = _counter(monkeypatch)
    assert _dart(client, match_id, 1, "S", seq=61).status_code == 200
    assert calls["n"] <= 64


def test_get_replays_the_match_once(client, monkeypatch):
    match_id = _match_with_darts(client, 60)
    calls = _counter(monkeypatch)
    assert client.get(f"/api/matches/{match_id}").status_code == 200
    assert calls["n"] <= 62


def _rows(client, match_id):
    db = client.session_factory()
    try:
        rows = list(db.scalars(select(Dart).join(Leg, Dart.leg_id == Leg.id)
                               .where(Leg.match_id == match_id).order_by(Dart.id)))
        rules = matches.rules_for(db.get(Match, match_id))
        return [(row.seg, row.ring) for row in rows], [tuple(getattr(r, f) for f in FIELDS) for r in rows], rules
    finally:
        db.close()


LEG_SEQUENCE = [                      # 101, double out, best of 3: bust, zamknięcie lega, bust na 1
    (20, "T"), (20, "T"),             # P0: 41, potem bust
    (20, "S"), (20, "S"), (20, "S"),  # P1: 41
    (20, "T"), (1, "S"), (20, "D"),   # P0: zamyka leg 1
    (20, "T"), (20, "S"), (20, "S"),  # P1 (zaczyna leg 2): zostaje 1 = bust całej wizyty
    (0, "MISS"), (0, "MISS"), (0, "MISS"),
    (1, "S"), (5, "S"),
]
DOUBLE_IN_SEQUENCE = [
    (20, "S"), (10, "D"), (1, "S"),     # P0: S20 przed otwarciem = 0 pkt, D10 otwiera, zostaje 80
    (20, "T"), (20, "T"), (0, "MISS"),  # P1: dwa razy T20 przed otwarciem = 0 pkt
    (20, "T"), (20, "T"),               # P0: zostaje 20, potem bust
    (20, "D"), (5, "S"), (3, "S"),      # P1: D20 otwiera, potem 5 i 3
    (1, "S"), (1, "S"), (1, "S"),
]


@pytest.mark.parametrize("rules,sequence", [
    ({"start_score": 101, "out_mode": "double", "legs_best_of": 3}, LEG_SEQUENCE),
    ({"start_score": 101, "in_mode": "double", "out_mode": "double"}, DOUBLE_IN_SEQUENCE),
])
def test_stored_annotation_equals_full_annotate(client, rules, sequence):
    players = _two_players(client)
    match_id = _start(client, players=players, rules=rules)[0].json()["id"]
    for seq, (seg, ring) in enumerate(sequence, 1):
        assert _dart(client, match_id, seg, ring, seq=seq).status_code == 200
        darts, stored, engine_rules = _rows(client, match_id)
        expected = x01.annotate(engine_rules, 2, [x01.Dart(*item) for item in darts])
        assert stored == [tuple(getattr(info, f) for f in FIELDS) for info in expected], seq


def test_darts_field_lists_every_dart_of_the_match_in_order(client):
    match_id = _match_with_darts(client, 0)
    throws = [(20, "T"), (0, "MISS"), (25, "D"), (5, "S")]
    for seq, (seg, ring) in enumerate(throws, 1):
        posted = _dart(client, match_id, seg, ring, seq=seq).json()
        assert posted["darts"] == [list(item) for item in throws[:seq]]
    assert client.get(f"/api/matches/{match_id}").json()["darts"] == [list(item) for item in throws]
    undo = client.post(f"/api/matches/{match_id}/undo", json={"client_seq": 5, "unlock": False})
    assert undo.json()["darts"] == [list(item) for item in throws[:-1]]
    assert client.get(f"/api/matches/{match_id}").json()["darts"] == [list(item) for item in throws[:-1]]


def test_post_and_get_return_the_same_fields_plus_darts(client):
    match_id = _match_with_darts(client, 0)
    posted = _dart(client, match_id, 20, "T", seq=1).json()
    fetched = client.get(f"/api/matches/{match_id}").json()
    assert set(posted) == {"id", "client_id", "status", "rules", "last_client_seq", "players",
                           "state", "leg_darts", "route", "route_view", "quick", "darts"}
    assert posted == fetched
    assert posted["leg_darts"] == [{"id": posted["leg_darts"][0]["id"], "seat": 0, "visit_no": 1,
                                    "dart_no": 1, "seg": 20, "ring": "T", "points": 60,
                                    "is_bust": False}]
    assert posted["state"]["scores"] == [441, 501] and posted["last_client_seq"] == 1
