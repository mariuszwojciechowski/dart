"""Testy akceptacyjne serwisu statystyk meczowych (karta T16.2a).

Mecz M1 z T16.1, wpisany przez API lotka po lotce. Za zgodą właściciela ostatnia
wizyta B w legu 3 to T20 S1 D20 (zamyka leg; oryginalna S20 S1 D10 zostawiała 60),
więc `best_checkout` B to 101, a `checkout_pct` A 25.0 (S20 przy 40 = próba na D20)."""
from uuid import uuid4

import pytest

from app.models import DartSet, Match
from app.services.match_stats import (
    Filters, StatsFilterError, parse_filters, player_report, set_report,
)
from conftest import register

D = lambda seg, ring: (seg, ring)  # noqa: E731

M1 = [
    (0, [D(20, "S")] * 3), (1, [D(20, "T"), D(5, "S"), D(1, "S")]), (0, [D(1, "S"), D(20, "D")]),
    (1, [D(20, "S")] * 3), (0, [D(20, "T"), D(20, "T")]), (1, [D(9, "S"), D(16, "D")]),
    (0, [D(20, "T"), D(1, "S"), D(20, "S")]), (1, [D(20, "T"), D(20, "T")]),
    (0, [D(5, "D"), D(5, "S"), D(1, "S")]), (1, [D(20, "T"), D(1, "S"), D(20, "D")]),
]


class World:
    def __init__(self, client):
        self.client = client
        register(client)
        ids = {p["nick"]: p["id"] for p in client.get("/api/players").json()}
        self.a = ids["Ala"]
        self.b = client.post("/api/players", json={"nick": "Bartek"}).json()["id"]
        self.set_a1 = self._set(self.a)
        r = client.post(f"/api/players/{self.a}/sets", json={"name": "Drugi"})
        assert r.status_code == 201, r.text
        self.set_a2 = r.json()["id"]
        self.set_b = self._set(self.b)

    def _set(self, pid):
        return self.client.get(f"/api/players/{pid}/sets").json()[0]["id"]

    def match(self, script, finish=True):
        c = self.client
        body = {"client_id": str(uuid4()), "rules": {"start_score": 101, "legs_best_of": 3},
                "players": [{"player_id": self.a, "set_id": self.set_a1},
                            {"player_id": self.b, "set_id": self.set_b}]}
        r = c.post("/api/matches", json=body)
        assert r.status_code == 201, r.text
        mid, seq, leg = r.json()["id"], 0, 1
        for n, (seat, darts) in enumerate(script):
            for seg, ring in darts:
                seq += 1
                r = c.post(f"/api/matches/{mid}/darts", json={"seg": seg, "ring": ring, "client_seq": seq})
                assert r.status_code == 200, r.text
            if n == 2:                      # po legu 1 A zmienia zestaw na drugi
                seq += 1
                r = c.put(f"/api/matches/{mid}/seats/0/set",
                          json={"set_id": self.set_a2, "client_seq": seq})
                assert r.status_code == 200, r.text
        return mid, seq

    def abandoned_match(self):
        mid, seq = self.match([], finish=False)
        c = self.client
        for n in range(3):
            r = c.post(f"/api/matches/{mid}/darts", json={"seg": 20, "ring": "S", "client_seq": n + 1})
            assert r.status_code == 200, r.text
        r = c.post(f"/api/matches/{mid}/abandon", json={"client_seq": 4})
        assert r.status_code == 200, r.text
        return mid


@pytest.fixture
def world(client):
    w = World(client)
    w.mid, _ = w.match(M1)
    return w


def db_of(world):
    return world.client.session_factory()


def test_1_report_for_a(world):
    db = db_of(world)
    s = player_report(db, world.a, Filters())["stats"]
    assert s["darts"] == 13 and s["avg3"] == 45.69 and s["first9"] == 45.69
    assert s["checkout_pct"] == 25.0 and s["best_leg"] == 5 and s["busts"] == 1
    assert s["avg3_won"] == 60.6 and s["avg3_lost"] == 36.38
    assert (s["matches_won"], s["matches_lost"]) == (0, 1)
    assert (s["legs_won"], s["legs_lost"]) == (1, 2)
    assert s["h2h"] == {world.b: {"won": 0, "lost": 1}}


def test_2_report_for_b_with_records(world):
    db = db_of(world)
    report = player_report(db, world.b, Filters())
    assert report["stats"]["matches_won"] == 1 and report["stats"]["darts"] == 13
    rec = report["records"]["best_checkout"]
    assert rec["value"] == 101 and rec["match_id"] == world.mid
    assert rec["date"] == db.get(Match, world.mid).finished_at.isoformat()
    assert report["records"]["best_leg"]["value"] == 5
    assert report["records"]["best_visit"]["value"] == 101
    assert report["records"]["best_avg3"]["value"] == 61.85


def test_3_time_and_start_score_filters(world):
    db = db_of(world)
    assert player_report(db, world.a, parse_filters({"days": "7"}))["stats"]["darts"] == 13
    s = player_report(db, world.a, parse_filters({"start_score": "301"}))["stats"]
    assert s["darts"] == 0 and s["avg3"] is None


def test_4_opponent_and_players_filters(world):
    db = db_of(world)
    assert player_report(db, world.a, parse_filters({"opponent_id": str(world.b)}))["stats"]["darts"] == 13
    empty = player_report(db, world.a, parse_filters({"players": "3"}))
    assert empty["stats"]["darts"] == 0 and empty["records"]["best_leg"] is None


@pytest.mark.parametrize("raw", [{"days": "5"}, {"out_mode": "x"}, {"foo": "1"}])
def test_5_bad_filters(raw):
    with pytest.raises(StatsFilterError) as exc:
        parse_filters(raw)
    assert exc.value.code == "bad_filter"


def test_6_abandoned_match_adds_darts_but_not_balance(world):
    world.abandoned_match()
    s = player_report(db_of(world), world.a, Filters())["stats"]
    assert s["darts"] == 16
    assert (s["matches_won"], s["matches_lost"]) == (0, 1)
    assert (s["legs_won"], s["legs_lost"]) == (1, 2)


def test_7_set_report_for_first_set(world):
    s = set_report(db_of(world), world.a, world.set_a1, Filters())
    assert s["darts"] == 5 and s["avg3"] == 60.6 and s["matches_mixed"] == 1
    assert (s["legs_won"], s["legs_lost"]) == (1, 0)


def test_8_set_of_another_player(world):
    with pytest.raises(LookupError):
        set_report(db_of(world), world.a, world.set_b, Filters())
