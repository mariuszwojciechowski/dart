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
    assert empty.json()["is_default"] is True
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

