"""T17.4 — lotki treningu X01 solo i checkout: punkty, bust, wizyta.
Testy akceptacyjne z karty T17.4: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
from sqlalchemy import select

from app.models import Dart
from test_trainings_api import _db_darts, _dart, _new, _undo


def _play(client, tid, darts):
    for seq, (seg, ring) in enumerate(darts, start=1):
        assert _dart(client, tid, seg, ring, seq).status_code == 200


def _rows(client, tid):
    return [(d.points, d.is_bust, d.visit_no, d.dart_no) for d in _db_darts(client, tid)]


X01_101 = {"start_score": 101, "in_mode": "straight", "out_mode": "double"}
CASE1 = [(20, "T"), (20, "T"), (20, "S")]
EXPECTED1 = [(0, True, 1, 1), (0, True, 1, 2), (20, False, 2, 1)]


def test_1_bust_ends_visit_and_zeroes_earlier_darts(client):
    tid = _new(client, "x01_solo", X01_101)["id"]
    _play(client, tid, CASE1)
    assert _rows(client, tid) == EXPECTED1


def test_2_checkout_dart_counts_remaining(client):
    tid = _new(client, "x01_solo", X01_101)["id"]
    _play(client, tid, [(20, "T"), (1, "S"), (20, "D")])
    assert _rows(client, tid) == [(60, False, 1, 1), (1, False, 1, 2), (40, False, 1, 3)]


def test_3_four_darts_two_visits(client):
    tid = _new(client, "x01_solo", X01_101)["id"]
    _play(client, tid, [(20, "S")] * 4)
    assert _rows(client, tid) == [(20, False, 1, 1), (20, False, 1, 2), (20, False, 1, 3),
                                  (20, False, 2, 1)]


def test_4_checkout_new_attempt_starts_new_visit(client):
    tid = _new(client, "checkout", {"mode": "121", "darts": 9})["id"]
    _play(client, tid, [(20, "T"), (11, "S"), (25, "D"), (20, "S")])
    assert _rows(client, tid) == [(60, False, 1, 1), (11, False, 1, 2), (50, False, 1, 3),
                                  (20, False, 2, 1)]


def test_5_checkout_bust_ends_visit(client):
    tid = _new(client, "checkout", {"mode": "121", "darts": 9})["id"]
    _play(client, tid, [(20, "T"), (20, "T"), (20, "T"), (1, "S")])
    assert _rows(client, tid) == [(0, True, 1, 1), (0, True, 1, 2), (60, False, 2, 1),
                                  (1, False, 2, 2)]


def test_6_other_games_keep_three_darts_per_visit(client):
    tid = _new(client, "around_clock")["id"]
    _play(client, tid, [(1, "S"), (2, "S"), (3, "S"), (4, "S")])
    darts = _db_darts(client, tid)
    assert [d.visit_no for d in darts] == [1, 1, 1, 2]
    assert [d.dart_no for d in darts] == [1, 2, 3, 1]


def test_7_app_start_repairs_old_darts_once(client, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app

    tid = _new(client, "x01_solo", X01_101)["id"]
    _play(client, tid, CASE1)
    db = client.session_factory()           # pola jak przed poprawką: punkty pola, bez bustu
    for number, row in enumerate(db.scalars(select(Dart).where(Dart.training_id == tid).order_by(Dart.id))):
        row.points, row.is_bust = row.seg * {"S": 1, "D": 2, "T": 3}[row.ring], False
        row.visit_no, row.dart_no = number // 3 + 1, number % 3 + 1
    db.commit()
    db.close()
    assert _rows(client, tid) == [(60, False, 1, 1), (60, False, 1, 2), (20, False, 1, 3)]
    monkeypatch.setattr("app.main.get_session", client.session_factory)
    for _start_no in range(2):              # drugi start niczego nie zmienia
        with TestClient(app):
            pass
        assert _rows(client, tid) == EXPECTED1


def test_undo_of_bust_restores_visit(client):
    """Cofnięcie lotki, która zrobiła bust, przywraca punkty wcześniejszych lotek wizyty."""
    tid = _new(client, "x01_solo", X01_101)["id"]
    _play(client, tid, [(20, "T"), (20, "T")])
    assert _undo(client, tid, 3).status_code == 200
    assert _rows(client, tid) == [(60, False, 1, 1)]
