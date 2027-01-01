"""T21 — trasy `board` i `compare` w statystykach i elementy UI. Liczby liczy `board_stats` (T21.1);
tu: zapytania, filtry, uprawnienia, zdarzenia i HTML. Lotki tarczą wpisane przez API (jak test_board_input)."""
from uuid import uuid4

from sqlalchemy import select

from app.games.board import field_centre
from app.models import Player, UsageDaily, utcnow
from conftest import register


def _setup(client):
    register(client)
    ala = client.get("/api/players").json()[0]["id"]
    bob = client.post("/api/players", json={"nick": "Bartek"}).json()["id"]
    return ala, bob


def _sets(client, pid):
    return client.get(f"/api/players/{pid}/sets").json()


def _match(client, ala, bob, set_a=None):
    body = {"client_id": str(uuid4()), "rules": {"start_score": 501},
            "players": [{"player_id": ala, "set_id": set_a or _sets(client, ala)[0]["id"]},
                        {"player_id": bob, "set_id": _sets(client, bob)[0]["id"]}]}
    r = client.post("/api/matches", json=body)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _training(client, ala, target="T20"):
    body = {"client_id": str(uuid4()), "player_id": ala, "set_id": _sets(client, ala)[0]["id"],
            "game": "target_practice", "config": {"target": target, "darts": 3}}
    r = client.post("/api/trainings", json=body)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _dart(client, kind, oid, seg, ring, x, y, seq):
    body = {"seg": seg, "ring": ring, "client_seq": seq}
    if x is not None:
        body.update(input_mode="board", x_mm=x, y_mm=y)
    r = client.post(f"/api/{kind}/{oid}/darts", json=body)
    assert r.status_code == 200, r.text


def _count(client, event):
    db = client.session_factory()
    try:
        return db.scalar(select(UsageDaily.count).where(UsageDaily.event == event)) or 0
    finally:
        db.close()


def test_1_board_counts_match_and_training_board_darts(client):
    ala, bob = _setup(client)
    mid = _match(client, ala, bob)
    for i in (1, 2, 3):
        _dart(client, "matches", mid, 20, "T", 0, 103, i)
    tid = _training(client, ala)
    _dart(client, "trainings", tid, 20, "T", 0, 103, 1)
    _dart(client, "trainings", tid, 20, "T", None, None, 2)        # klawiatura
    body = client.get(f"/api/stats/players/{ala}/board").json()
    assert body["darts"] == 4 and body["heatmap"]["darts"] == 4
    assert body["player"] == {"id": ala, "nick": "Ala"}


def test_2_singles_inner_and_outer(client):
    ala, bob = _setup(client)
    mid = _match(client, ala, bob)
    _dart(client, "matches", mid, 20, "S", 0, 50, 1)
    _dart(client, "matches", mid, 20, "S", 0, 130, 2)
    assert client.get(f"/api/stats/players/{ala}/board").json()["singles"] == {"inner": 1, "outer": 1}


def test_3_group_offset_zero_for_field_centre(client):
    ala, _ = _setup(client)
    x, y = field_centre(20, "T")
    _dart(client, "trainings", _training(client, ala), 20, "T", x, y, 1)
    group = client.get(f"/api/stats/players/{ala}/board").json()["group"]
    assert group["darts"] == 1 and group["offset"] == [0.0, 0.0]


def test_4_bad_board_filters_are_422(client):
    ala, bob = _setup(client)
    foreign = _sets(client, bob)[0]["id"]
    for query in (f"set_id={foreign}", "variant=x"):
        r = client.get(f"/api/stats/players/{ala}/board?{query}")
        assert r.status_code == 422 and r.json()["error"] == "bad_filter"


def test_5_compare_needs_two_or_three_sets(client):
    ala, _ = _setup(client)
    a = _sets(client, ala)[0]["id"]
    b = client.post(f"/api/players/{ala}/sets", json={"name": "B"}).json()["id"]
    c = client.post(f"/api/players/{ala}/sets", json={"name": "C"}).json()["id"]
    d = client.post(f"/api/players/{ala}/sets", json={"name": "D"}).json()["id"]
    for sets in (f"{a}", f"{a},{b},{c},{d}", f"{a},{a}"):
        r = client.get(f"/api/stats/players/{ala}/compare?sets={sets}")
        assert r.status_code == 422 and r.json()["error"] == "bad_filter", sets


def test_6_compare_foreign_set_is_404(client):
    ala, bob = _setup(client)
    a = _sets(client, ala)[0]["id"]
    x = _sets(client, bob)[0]["id"]
    assert client.get(f"/api/stats/players/{ala}/compare?sets={a},{x}").status_code == 404


def test_7_compare_order_and_empty_set(client):
    ala, bob = _setup(client)
    a = _sets(client, ala)[0]["id"]
    b = client.post(f"/api/players/{ala}/sets", json={"name": "Drugi"}).json()["id"]
    mid = _match(client, ala, bob, set_a=a)
    _dart(client, "matches", mid, 20, "T", 0, 103, 1)
    r = client.get(f"/api/stats/players/{ala}/compare?sets={b},{a}")
    assert r.status_code == 200, r.text
    rows = r.json()["sets"]
    assert [x["set_id"] for x in rows] == [b, a]
    assert rows[0]["stats"]["darts"] == 0 and rows[0]["t20_pct"] is None and rows[0]["name"] == "Drugi"
    assert rows[1]["stats"]["darts"] == 1 and rows[1]["t20_pct"] == 100.0 and rows[1]["archived"] is False


def test_8_merged_player_is_404(client):
    ala, bob = _setup(client)
    a = _sets(client, ala)[0]["id"]
    db = client.session_factory()
    db.get(Player, bob).merged_into_player_id = ala
    db.commit(); db.close()
    assert client.get(f"/api/stats/players/{bob}/board").status_code == 404
    assert client.get(f"/api/stats/players/{bob}/compare?sets={a},{a + 1}").status_code == 404


def test_9_usage_events(client):
    ala, _ = _setup(client)
    a = _sets(client, ala)[0]["id"]
    b = client.post(f"/api/players/{ala}/sets", json={"name": "B"}).json()["id"]
    client.get(f"/api/stats/players/{ala}/board")
    client.get(f"/api/stats/players/{ala}/compare?sets={a},{b}")
    client.get(f"/api/stats/players/{ala}/board?days=5")           # błąd filtra nie liczy się
    assert _count(client, "board_stats_viewed") == 1 and _count(client, "sets_compared") == 1


def test_10_html_has_board_and_compare_sections(client):
    register(client)
    html = client.get("/").text
    assert 'id="st-board"' in html and 'id="st-compare"' in html


def test_11_heatmap_does_not_use_input_board_class():
    """T21.2 — heatmapa ma własną klasę `st-heat`, bez `touch-action` (przewijanie palcem)."""
    import re
    html = open("app/templates/app.html", encoding="utf-8").read()
    start = html.index("function bdHeat(")
    body = html[start:html.index("\nfunction ", start + 1)]
    assert "st-heat" in body and "dartboard" not in body
    rules = re.findall(r"\.st-heat[^{]*\{([^}]*)\}", html)
    assert rules and all("touch-action" not in rule for rule in rules)
