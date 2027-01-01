"""T11.1 — API magazynu elementów i zestawów."""
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.models import Component, DartSet, Player, SetSlot, UsageDaily
from app.services import sets
from conftest import login, register


def _player_id(client):
    return next(row["id"] for row in client.get("/api/players").json() if row["is_me"])


def _component(client, player_id, kind="flight", **values):
    return client.post(f"/api/players/{player_id}/components",
                       json={"kind": kind, **values})


def _set(client, player_id, name="Barowe", **values):
    return client.post(f"/api/players/{player_id}/sets",
                       json={"name": name, **values})


def test_sets_api_requires_login(client):
    assert client.get("/api/players/1/sets").status_code == 401


def test_component_attrs_are_validated_and_returned(client):
    register(client)
    pid = _player_id(client)
    good = _component(client, pid, "barrel", brand="Target", model="Power 9Five",
                      weight_g=23, attrs={"tungsten_pct": 95, "grip": "ringi"})
    assert good.status_code == 201
    assert good.json()["attrs"] == {"tungsten_pct": 95, "grip": "ringi"}
    for attrs in ({"tungsten_pct": 93}, {"color": "red"}):
        response = _component(client, pid, "barrel", attrs=attrs)
        assert response.status_code == 422 and response.json()["error"] == "bad_attrs"
    shaft = _component(client, pid, "shaft", attrs={"material": "carbon", "spinning": True}, weight_g=2)
    assert shaft.status_code == 201


def test_component_write_permissions_include_guest_and_admin(client, monkeypatch):
    from app.services import players
    monkeypatch.setattr(players, "ADMIN_EMAIL", "admin@example.com")
    register(client)
    ala = _player_id(client)
    guest = client.post("/api/players", json={"nick": "Gość"}).json()
    client.post("/logout")
    register(client, email="ola@example.com", nick="Ola")
    ola = _player_id(client)
    assert _component(client, ala, "barrel").status_code == 403
    assert _component(client, guest["id"], "barrel").status_code == 201
    client.post("/logout")
    register(client, email="admin@example.com", nick="Admin")
    assert _component(client, ala, "barrel").status_code == 201
    assert ola != ala


def test_empty_set_and_default_switch_and_weight_sources(client):
    register(client)
    pid = _player_id(client)
    empty = _set(client, pid)
    assert empty.status_code == 201
    assert empty.json()["is_default"] is False
    assert empty.json()["weight_g"] is None and empty.json()["weight_source"] is None
    assert set(empty.json()["slots"].values()) == {None}
    barrel = _component(client, pid, "barrel", weight_g=23).json()
    shaft = _component(client, pid, "shaft", weight_g=2).json()
    main = _set(client, pid, "Główne", is_default=True,
                slots={"barrel": barrel["id"], "shaft": shaft["id"]})
    assert main.status_code == 201 and main.json()["weight_g"] == 25
    assert main.json()["weight_source"] == "sum" and main.json()["is_default"] is True
    sets_list = client.get(f"/api/players/{pid}/sets").json()
    assert not next(item for item in sets_list if item["name"] == "Barowe")["is_default"]
    patched = client.patch(f"/api/sets/{main.json()['id']}", json={"weight_g": 24.5})
    assert patched.json()["weight_g"] == 24.5 and patched.json()["weight_source"] == "manual"


def test_slot_rejects_wrong_kind_and_wrong_player(client):
    register(client)
    pid = _player_id(client)
    dart_set = _set(client, pid).json()
    shaft = _component(client, pid, "shaft").json()
    response = client.post(f"/api/sets/{dart_set['id']}/slots/barrel",
                           json={"component_id": shaft["id"]})
    assert response.status_code == 422 and response.json()["error"] == "wrong_kind"
    client.post("/logout")
    register(client, email="ola@example.com", nick="Ola")
    other = _component(client, _player_id(client), "barrel").json()
    client.post("/logout")
    login(client)
    response = client.post(f"/api/sets/{dart_set['id']}/slots/barrel",
                           json={"component_id": other["id"]})
    assert response.status_code == 422 and response.json()["error"] == "wrong_player"


def test_slot_history_layout_and_bad_time(client):
    register(client)
    pid = _player_id(client)
    dart_set = _set(client, pid, "Główne").json()
    f1 = _component(client, pid, "flight", brand="Target", model="F1").json()
    f2 = _component(client, pid, "flight", brand="Target", model="F2").json()
    t1 = datetime.now(UTC) - timedelta(hours=2)
    t2 = datetime.now(UTC) - timedelta(hours=1)
    at = lambda value: value.isoformat()
    assert client.post(f"/api/sets/{dart_set['id']}/slots/flight",
                       json={"component_id": f1["id"], "at": at(t1)}).status_code == 200
    assert client.post(f"/api/sets/{dart_set['id']}/slots/flight",
                       json={"component_id": f2["id"], "at": at(t2)}).status_code == 200
    history = client.get(f"/api/sets/{dart_set['id']}").json()["history"]["flight"]
    assert [(row["component"]["id"], row["to_at"] is None) for row in history] == [
        (f1["id"], False), (f2["id"], True)]
    db = client.session_factory()
    before_first = sets.layout_at(db, dart_set["id"], t1 - timedelta(minutes=1))
    between = sets.layout_at(db, dart_set["id"], t1 + timedelta(minutes=30))
    now = sets.layout_at(db, dart_set["id"], datetime.now(UTC))
    db.close()
    assert before_first["flight"] is None
    assert between["flight"]["id"] == f1["id"] and now["flight"]["id"] == f2["id"]
    bad = client.post(f"/api/sets/{dart_set['id']}/slots/flight",
                      json={"component_id": f1["id"], "at": at(t1)})
    assert bad.status_code == 422 and bad.json()["error"] == "bad_time"


def test_retired_component_is_hidden_and_cannot_reenter_set(client):
    register(client)
    pid = _player_id(client)
    dart_set = _set(client, pid).json()
    f1 = _component(client, pid, "flight", model="F1").json()
    f2 = _component(client, pid, "flight", model="F2").json()
    client.post(f"/api/sets/{dart_set['id']}/slots/flight", json={"component_id": f1["id"]})
    client.post(f"/api/sets/{dart_set['id']}/slots/flight", json={"component_id": f2["id"]})
    assert client.delete(f"/api/components/{f1['id']}").status_code == 409
    assert client.post(f"/api/components/{f1['id']}/retire").status_code == 200
    response = client.post(f"/api/sets/{dart_set['id']}/slots/flight",
                           json={"component_id": f1["id"]})
    assert response.status_code == 422 and response.json()["error"] == "component_retired"
    assert f1["id"] not in [row["id"] for row in client.get(
        f"/api/players/{pid}/components").json()]
    assert f1["id"] in [row["id"] for row in client.get(
        f"/api/players/{pid}/components?retired=1").json()]


def test_unused_component_can_be_deleted(client):
    register(client)
    pid = _player_id(client)
    component = _component(client, pid, "point").json()
    assert client.delete(f"/api/components/{component['id']}").status_code == 204


def test_null_slot_closes_current_history(client):
    register(client)
    pid = _player_id(client)
    dart_set = _set(client, pid).json()
    flight = _component(client, pid, "flight").json()
    client.post(f"/api/sets/{dart_set['id']}/slots/flight", json={"component_id": flight["id"]})
    response = client.post(f"/api/sets/{dart_set['id']}/slots/flight", json={"component_id": None})
    assert response.status_code == 200 and response.json()["slots"]["flight"] is None
    db = client.session_factory()
    assert db.scalar(select(SetSlot).where(SetSlot.component_id == flight["id"])).to_at is not None
    db.close()


def test_archived_set_is_not_in_default_list_and_not_default(client):
    register(client)
    pid = _player_id(client)
    dart_set = _set(client, pid).json()
    response = client.patch(f"/api/sets/{dart_set['id']}", json={"archived": True})
    assert response.json()["archived"] and not response.json()["is_default"]
    assert all(row["id"] != dart_set["id"] for row in client.get(f"/api/players/{pid}/sets").json())
    assert any(row["id"] == dart_set["id"] for row in client.get(
        f"/api/players/{pid}/sets?archived=1").json())


def test_brand_suggestions_are_global_sorted_prefixes(client):
    register(client)
    ala = _player_id(client)
    _component(client, ala, "barrel", brand="Target")
    client.post("/logout")
    register(client, email="guest-owner@example.com", nick="Ola")
    pid = _player_id(client)
    _component(client, pid, "barrel", brand="Tarantula")
    result = client.get("/api/components/suggest", params={"field": "brand", "q": "tar"})
    assert result.json() == ["Tarantula", "Target"]


def test_usage_events_and_privacy_note(client):
    register(client)
    pid = _player_id(client)
    barrel = _component(client, pid, "barrel", weight_g=23).json()
    dart_set = _set(client, pid, slots={"barrel": barrel["id"]}).json()
    flight = _component(client, pid, "flight").json()
    client.post(f"/api/sets/{dart_set['id']}/slots/flight", json={"component_id": flight["id"]})
    db = client.session_factory()
    events = {row.event for row in db.scalars(select(UsageDaily))}
    db.close()
    assert {"component_created", "set_created", "slot_changed"} <= events
    privacy = client.get("/prywatnosc").text
    data = privacy.split("Dane gry", 1)[1].split("</li>", 1)[0]
    assert "wkrótce" not in data


def _assert_default_set(client, player_id):
    set_rows = client.get(f"/api/players/{player_id}/sets").json()
    assert len(set_rows) == 1
    default = set_rows[0]
    assert default["name"] == "Domyślny" and default["is_default"] is True
    assert default["slots"]["accessory"] is None
    for slot in ("barrel", "shaft", "flight", "point"):
        assert default["slots"][slot]["model"] == "Domyślny"
    components = client.get(f"/api/players/{player_id}/components").json()
    assert {row["kind"] for row in components} == {"barrel", "shaft", "flight", "point"}
    assert len(components) == 4


def test_new_account_gets_default_set_and_four_default_components(client):
    register(client)
    _assert_default_set(client, _player_id(client))


def test_new_guest_gets_default_set(client):
    register(client)
    guest = client.post("/api/players", json={"nick": "Tomek"}).json()
    _assert_default_set(client, guest["id"])


def test_only_active_set_cannot_be_archived(client):
    register(client)
    pid = _player_id(client)
    default = client.get(f"/api/players/{pid}/sets").json()[0]
    response = client.patch(f"/api/sets/{default['id']}", json={"archived": True})
    assert response.status_code == 422 and response.json()["error"] == "last_set"
    still_active = client.get(f"/api/players/{pid}/sets").json()
    assert still_active[0]["id"] == default["id"] and still_active[0]["is_default"]


def test_default_can_be_archived_when_another_active_set_exists(client):
    register(client)
    pid = _player_id(client)
    default = client.get(f"/api/players/{pid}/sets").json()[0]
    other = _set(client, pid, "Barowe")
    assert other.status_code == 201
    response = client.patch(f"/api/sets/{default['id']}", json={"archived": True})
    assert response.status_code == 200 and response.json()["archived"]


def test_ensure_default_sets_is_idempotent_and_skips_archived_or_deleted(client):
    register(client)
    db = client.session_factory()
    active = Player(nick="Bez", nick_norm="bez", user_id=None, created_by_user_id=1)
    archived = Player(nick="Stary", nick_norm="stary", user_id=None, created_by_user_id=1)
    deleted = Player(nick="Skasowany", nick_norm="skasowany", user_id=None, created_by_user_id=1,
                     deleted_at=datetime(2027, 1, 1))
    db.add_all([active, archived, deleted]); db.flush()
    archived_set = DartSet(player_id=archived.id, name="Historia", is_default=False,
                           archived_at=datetime(2027, 1, 1), created_by_user_id=1)
    db.add(archived_set); db.commit()
    active_id, archived_id, deleted_id = active.id, archived.id, deleted.id
    sets.ensure_default_sets(db)
    sets.ensure_default_sets(db)
    assert len(list(db.scalars(select(DartSet).where(DartSet.player_id == active_id)))) == 1
    assert len(list(db.scalars(select(DartSet).where(DartSet.player_id == archived_id)))) == 1
    assert not list(db.scalars(select(DartSet).where(DartSet.player_id == deleted_id)))
    db.close()


def _prepare_closed_flight_slot(client, pid, now):
    dart_set = _set(client, pid, "Historia").json()
    first = _component(client, pid, "flight", model="A").json()
    second = _component(client, pid, "flight", model="B").json()
    t_start = now - timedelta(hours=3)
    t_end = now - timedelta(hours=1)
    assert client.post(f"/api/sets/{dart_set['id']}/slots/flight",
                       json={"component_id": first["id"], "at": t_start.isoformat()}).status_code == 200
    assert client.post(f"/api/sets/{dart_set['id']}/slots/flight",
                       json={"component_id": None, "at": t_end.isoformat()}).status_code == 200
    return dart_set, first, second, t_end


def test_closed_slot_rejects_overlap_before_previous_end(client):
    register(client)
    pid = _player_id(client)
    now = datetime.now(UTC)
    dart_set, first, second, t_end = _prepare_closed_flight_slot(client, pid, now)
    response = client.post(f"/api/sets/{dart_set['id']}/slots/flight",
                           json={"component_id": second["id"],
                                 "at": (now - timedelta(hours=2)).isoformat()})
    assert response.status_code == 422 and response.json()["error"] == "bad_time"
    history = client.get(f"/api/sets/{dart_set['id']}").json()["history"]["flight"]
    assert [(row["component"]["id"], row["to_at"]) for row in history] == [
        (first["id"], sets.normalize_at(t_end).isoformat())]


def test_closed_slot_allows_exact_boundary_end_time(client):
    register(client)
    pid = _player_id(client)
    now = datetime.now(UTC)
    dart_set, first, second, t_end = _prepare_closed_flight_slot(client, pid, now)
    response = client.post(f"/api/sets/{dart_set['id']}/slots/flight",
                           json={"component_id": second["id"], "at": t_end.isoformat()})
    assert response.status_code == 200
    db = client.session_factory()
    try:
        before = sets.layout_at(db, dart_set["id"], t_end - timedelta(minutes=1))
        boundary = sets.layout_at(db, dart_set["id"], t_end)
    finally:
        db.close()
    assert before["flight"]["id"] == first["id"]
    assert boundary["flight"]["id"] == second["id"]


def test_closed_slot_allows_later_time_with_gap(client):
    register(client)
    pid = _player_id(client)
    now = datetime.now(UTC)
    dart_set, _first, second, _t_end = _prepare_closed_flight_slot(client, pid, now)
    response = client.post(f"/api/sets/{dart_set['id']}/slots/flight",
                           json={"component_id": second["id"],
                                 "at": (now - timedelta(minutes=30)).isoformat()})
    assert response.status_code == 200
    db = client.session_factory()
    try:
        gap = sets.layout_at(db, dart_set["id"], now - timedelta(minutes=45))
    finally:
        db.close()
    assert gap["flight"] is None


def test_empty_slot_history_allows_past_time(client):
    register(client)
    pid = _player_id(client)
    now = datetime.now(UTC)
    dart_set = _set(client, pid, "Pusty").json()
    second = _component(client, pid, "flight", model="B").json()
    response = client.post(f"/api/sets/{dart_set['id']}/slots/flight",
                           json={"component_id": second["id"],
                                 "at": (now - timedelta(hours=5)).isoformat()})
    assert response.status_code == 200



def test_app_start_commits_default_set_for_old_player(client, monkeypatch):
    """T14.3: gracz sprzed T11.1c dostaje zestaw „Domyślny" trwale, także po drugim starcie."""
    from fastapi.testclient import TestClient

    from app.main import app

    register(client)
    db = client.session_factory()
    old = Player(nick="Stary", nick_norm="stary", user_id=None, created_by_user_id=1)
    db.add(old); db.commit()
    old_id = old.id
    db.close()
    monkeypatch.setattr("app.main.get_session", client.session_factory)
    for _start in range(2):
        with TestClient(app):
            pass
        fresh = client.session_factory()
        rows = list(fresh.scalars(select(DartSet).where(DartSet.player_id == old_id)))
        assert len(rows) == 1 and rows[0].name == "Domyślny" and rows[0].archived_at is None
        slots = list(fresh.scalars(select(SetSlot).where(SetSlot.set_id == rows[0].id)))
        assert len(slots) == 4
        fresh.close()
