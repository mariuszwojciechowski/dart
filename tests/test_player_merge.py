"""T09.3 — scalanie gości, cofnięcie i rejestr kolumn gracza.
Testy akceptacyjne z karty T09.3: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
import json
from uuid import uuid4

import pytest
from sqlalchemy import Column, ForeignKey, Integer, Table, select

from app.db import Base
from app.models import (Component, Dart, DartSet, Leg, LegPlayerSet, Match, MatchPlayer, Player,
                        PlayerLog, PlayerMerge, TrainingSession, UsageDaily)
from app.services import merge
from conftest import register

ADMIN = "admin@example.com"


@pytest.fixture(autouse=True)
def _admin(monkeypatch):
    monkeypatch.setattr("app.deps.ADMIN_EMAIL", ADMIN)
    monkeypatch.setattr("app.services.players.ADMIN_EMAIL", ADMIN)


def _ids(client):
    return {p["nick"]: p["id"] for p in client.get("/api/players").json()}


def _set_of(client, pid):
    return client.get(f"/api/players/{pid}/sets").json()[0]["id"]


def _match(client, first, second, rules=None):
    body = {"client_id": str(uuid4()), "rules": rules or {"start_score": 101, "legs_best_of": 3},
            "players": [{"player_id": pid, "set_id": _set_of(client, pid)} for pid in (first, second)]}
    r = client.post("/api/matches", json=body)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _throw(client, mid, darts, first_seq=1):
    for offset, (seg, ring) in enumerate(darts):
        r = client.post(f"/api/matches/{mid}/darts",
                        json={"seg": seg, "ring": ring, "client_seq": first_seq + offset})
        assert r.status_code == 200, r.text


CHECKOUT = [(20, "T"), (1, "S"), (20, "D")]
MISS3 = [(0, "MISS")] * 3


def _world(client):
    """Ala (konto), goście Tomek i Tomasz. Tomasz: mecz z Alą wygrany 2:0 (seat 0),
    trening X01 solo; zestaw „Domyślny" z elementami."""
    register(client)
    for nick in ("Tomek", "Tomasz"):
        client.post("/api/players", json={"nick": nick})
    ids = _ids(client)
    mid = _match(client, ids["Tomasz"], ids["Ala"])
    _throw(client, mid, CHECKOUT + MISS3 + CHECKOUT)          # leg 1 Tomasz, leg 2 (Ala pudłuje) Tomasz
    r = client.post("/api/trainings", json={
        "client_id": str(uuid4()), "player_id": ids["Tomasz"], "set_id": _set_of(client, ids["Tomasz"]),
        "game": "x01_solo", "config": {"start_score": 101}})
    assert r.status_code == 201, r.text
    return ids, mid, r.json()["id"]


def _as_admin(client):
    client.post("/logout")
    register(client, email=ADMIN, nick="Szef")


def _merge(client, source, target):
    return client.post(f"/api/players/{source}/merge", json={"into": target})


def _count(client, event):
    db = client.session_factory()
    try:
        return db.scalar(select(UsageDaily.count).where(UsageDaily.event == event)) or 0
    finally:
        db.close()


def _owner_counts(client, pid):
    db = client.session_factory()
    try:
        return {"dart": db.query(Dart).filter(Dart.player_id == pid).count(),
                "match_player": db.query(MatchPlayer).filter(MatchPlayer.player_id == pid).count(),
                "leg_player_set": db.query(LegPlayerSet).filter(LegPlayerSet.player_id == pid).count(),
                "training": db.query(TrainingSession).filter(TrainingSession.player_id == pid).count(),
                "sets": db.query(DartSet).filter(DartSet.player_id == pid).count(),
                "components": db.query(Component).filter(Component.player_id == pid).count()}
    finally:
        db.close()


def test_1_every_player_column_is_registered():
    assert merge.unregistered_columns() == []


def test_2_unregistered_table_is_reported():
    table = Table("x", Base.metadata, Column("id", Integer, primary_key=True),
                  Column("player_id", ForeignKey("player.id")))
    try:
        assert "x.player_id" in merge.unregistered_columns()
    finally:
        Base.metadata.remove(table)
    assert merge.unregistered_columns() == []


def test_3_4_5_merge_moves_everything(client):
    ids, _mid, _tid = _world(client)
    before = _owner_counts(client, ids["Tomasz"])
    assert before["dart"] == 6 and before["match_player"] == 1 and before["training"] == 1
    tomek_before = _owner_counts(client, ids["Tomek"])
    r = _merge(client, ids["Tomasz"], ids["Tomek"])
    assert r.status_code == 200, r.text
    assert _owner_counts(client, ids["Tomasz"]) == {key: 0 for key in before}
    after = _owner_counts(client, ids["Tomek"])
    assert {key: after[key] - tomek_before[key] for key in before} == before
    assert "Tomasz" not in _ids(client)
    db = client.session_factory()
    assert db.get(Player, ids["Tomasz"]).merged_into_player_id == ids["Tomek"]
    sets = list(db.scalars(select(DartSet).where(DartSet.player_id == ids["Tomek"])))
    assert sum(s.is_default for s in sets) == 1                       # test 4: domyślny tylko jeden
    assert db.scalar(select(PlayerLog).where(PlayerLog.player_id == ids["Tomasz"],
                                             PlayerLog.action == "merge")) is not None
    assert all(leg.winner_player_id == ids["Tomek"] for leg in db.scalars(select(Leg)))   # test 5
    assert db.scalar(select(Match.winner_player_id)) == ids["Tomek"]
    db.close()
    assert _count(client, "player_merged") == 1


def test_6_both_players_of_a_match_merged_into_one(client):
    register(client)
    for nick in ("Tomek", "Tomasz"):
        client.post("/api/players", json={"nick": nick})
    ids = _ids(client)
    mid = _match(client, ids["Tomek"], ids["Tomasz"])
    assert _merge(client, ids["Tomasz"], ids["Tomek"]).status_code == 200
    db = client.session_factory()
    rows = list(db.scalars(select(MatchPlayer).where(MatchPlayer.match_id == mid).order_by(MatchPlayer.seat)))
    db.close()
    assert [row.player_id for row in rows] == [ids["Tomek"], ids["Tomek"]]
    assert client.get(f"/api/matches/{mid}").status_code == 200


def test_7_invalid_merges(client):
    ids, _mid, _tid = _world(client)
    assert _merge(client, ids["Tomasz"], ids["Tomasz"]).status_code == 422
    client.delete(f"/api/players/{ids['Tomek']}")
    assert _merge(client, ids["Tomasz"], ids["Tomek"]).status_code == 404
    assert _merge(client, ids["Ala"], ids["Tomasz"]).status_code == 422


def test_8_non_admin_cannot_merge_into_account(client):
    ids, _mid, _tid = _world(client)
    before = _owner_counts(client, ids["Tomasz"])
    assert _merge(client, ids["Tomasz"], ids["Ala"]).status_code == 403
    assert _owner_counts(client, ids["Tomasz"]) == before


def test_9_admin_merges_guest_into_account_that_played(client):
    ids, _mid, _tid = _world(client)
    _as_admin(client)
    assert _merge(client, ids["Tomasz"], ids["Ala"]).status_code == 200


def _merge_id(client):
    db = client.session_factory()
    try:
        return db.scalar(select(PlayerMerge.id).order_by(PlayerMerge.id.desc()))
    finally:
        db.close()


def test_10_undo_restores_everything(client):
    ids, _mid, _tid = _world(client)
    before = _owner_counts(client, ids["Tomasz"])
    assert _merge(client, ids["Tomasz"], ids["Tomek"]).status_code == 200
    mid_merge = _merge_id(client)
    assert client.post(f"/api/admin/merges/{mid_merge}/undo").status_code == 404     # nie-admin
    _as_admin(client)
    r = client.post(f"/api/admin/merges/{mid_merge}/undo")
    assert r.status_code == 200, r.text
    assert _owner_counts(client, ids["Tomasz"]) == before
    assert "Tomasz" in _ids(client)
    db = client.session_factory()
    assert db.get(PlayerMerge, mid_merge).undone_at is not None
    assert db.scalar(select(PlayerLog).where(PlayerLog.player_id == ids["Tomasz"],
                                             PlayerLog.action == "unmerge")) is not None
    default = db.scalar(select(DartSet).where(DartSet.player_id == ids["Tomasz"],
                                              DartSet.is_default.is_(True)))
    assert default is not None
    db.close()
    assert _count(client, "player_merge_undone") == 1


def test_11_undo_skips_rows_that_no_longer_exist(client):
    ids, mid, _tid = _world(client)
    assert _merge(client, ids["Tomasz"], ids["Tomek"]).status_code == 200
    undo = client.post(f"/api/matches/{mid}/undo", json={"client_seq": 10, "unlock": True})
    assert undo.status_code == 200, undo.text
    _as_admin(client)
    r = client.post(f"/api/admin/merges/{_merge_id(client)}/undo")
    assert r.status_code == 200, r.text
    assert _owner_counts(client, ids["Tomasz"])["dart"] == 5


def test_12_chain_blocks_undo(client):
    register(client)
    for nick in ("A1", "B1", "C1"):
        client.post("/api/players", json={"nick": nick})
    ids = _ids(client)
    assert _merge(client, ids["A1"], ids["B1"]).status_code == 200
    first = _merge_id(client)
    assert _merge(client, ids["B1"], ids["C1"]).status_code == 200
    _as_admin(client)
    r = client.post(f"/api/admin/merges/{first}/undo")
    assert r.status_code == 409 and r.json()["error"] == "merge_chain"


def test_13_undo_twice_and_by_non_admin(client):
    ids, _mid, _tid = _world(client)
    _merge(client, ids["Tomasz"], ids["Tomek"])
    record = _merge_id(client)
    assert client.post(f"/api/admin/merges/{record}/undo").status_code == 404      # nie-admin
    _as_admin(client)
    assert client.post(f"/api/admin/merges/{record}/undo").status_code == 200
    again = client.post(f"/api/admin/merges/{record}/undo")
    assert again.status_code == 409 and again.json()["error"] == "already_undone"


def test_list_of_merges(client):
    ids, _mid, _tid = _world(client)
    _merge(client, ids["Tomasz"], ids["Tomek"])
    _as_admin(client)
    rows = client.get("/api/admin/merges").json()
    assert rows[0]["from"]["nick"] == "Tomasz" and rows[0]["into"]["nick"] == "Tomek"
    assert rows[0]["moved"] > 0 and rows[0]["undone_at"] is None


def test_merge_preview_counts_darts(client):
    ids, _mid, _tid = _world(client)
    assert client.get(f"/api/players/{ids['Tomasz']}/merge-preview").json() == {"darts": 6}


def test_15_privacy_note_has_no_soon_for_merging(client):
    t = client.get("/prywatnosc").text
    assert "scalać i usuwać <span" not in t and "scalać i usuwać;" in t
