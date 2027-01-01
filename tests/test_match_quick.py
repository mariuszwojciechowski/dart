"""T15.2 — pole `quick` w odpowiedzi „stan": szybki rząd klawiszy gracza aktywnego.
Testy akceptacyjne z karty T15.2: nie zmieniaj ich, żeby przeszły (CLAUDE.md).
Historię budują lotki wpisane przez API (wcześniejsze mecze)."""
from test_matches_api import _dart, _start, _two_players

S20, S5, S1, T19 = (20, "S"), (5, "S"), (1, "S"), (19, "T")
MISS = (0, "MISS")


def _play(client, players, darts, rules=None):
    """Zakłada mecz i wpisuje lotki po kolei (miejsca rzucają na zmianę po 3)."""
    started, _ = _start(client, players=players, rules=rules)
    mid = started.json()["id"]
    for seq, (seg, ring) in enumerate(darts, 1):
        assert _dart(client, mid, seg, ring=ring, seq=seq).status_code == 200
    return mid


def _visits(ala, tomek):
    """Listy wizyt Ali i Tomka (po 3 lotki) ułożone na przemian."""
    out = []
    for index in range(max(len(ala), len(tomek))):
        out += ala[index] if index < len(ala) else [MISS] * 3
        out += tomek[index] if index < len(tomek) else [MISS] * 3
    return out


def _quick(client, mid):
    body = client.get(f"/api/matches/{mid}").json()
    return None if body["quick"] is None else [(row["seg"], row["ring"]) for row in body["quick"]]


def _new(client, players, rules=None):
    started, _ = _start(client, players=players, rules=rules)
    return started.json()["id"]


def test_quick_without_history_uses_defaults(client):
    players = _two_players(client)
    assert _quick(client, _new(client, players)) == [S20, S5, S1, T19]


def test_quick_orders_by_frequency_and_skips_misses(client):
    players = _two_players(client)
    _play(client, players, _visits([[(5, "S")] * 3, [S1, S1, MISS], [MISS] * 3], [[MISS] * 3] * 3))
    assert _quick(client, _new(client, players)) == [S5, S1, S20, T19]


def test_quick_tie_goes_to_higher_points(client):
    players = _two_players(client)
    _play(client, players, _visits([[(19, "S"), (19, "S"), (3, "S")], [(3, "S")] + [MISS] * 2], []))
    assert _quick(client, _new(client, players)) == [(19, "S"), (3, "S"), S20, S5]


def test_quick_skips_first_dart_of_route(client):
    players = _two_players(client)
    _play(client, players, _visits([[(20, "T")] * 3, [(20, "T")] * 2 + [MISS]], [[MISS] * 3]))
    assert _quick(client, _new(client, players)) == [S20, S5, S1, T19]


def test_quick_phase_scoring_ignores_finishing_history(client):
    players = _two_players(client)
    _play(client, players, _visits([[(16, "D")] * 3], [[MISS] * 3]), {"start_score": 101})
    assert _quick(client, _new(client, players)) == [S20, S5, S1, T19]


def test_quick_phase_finishing_uses_finishing_history(client):
    players = _two_players(client)
    _play(client, players, _visits([[(16, "D")] * 3], [[MISS] * 3]), {"start_score": 101})
    assert _quick(client, _new(client, players, {"start_score": 101})) == [
        (16, "D"), S20, S5, S1]


def test_quick_is_null_when_match_is_finished(client):
    players = _two_players(client)
    mid = _play(client, players, [(20, "T"), S1, (20, "D")], {"start_score": 101})
    body = client.get(f"/api/matches/{mid}").json()
    assert body["status"] == "finished" and body["quick"] is None
