"""T14.3 — wyścig tego samego `client_seq`: dwie sesje, ta sama baza.
Testy akceptacyjne z karty T14.3: nie zmieniaj ich, żeby przeszły (CLAUDE.md)."""
import pytest
from sqlalchemy import select

from app.models import Dart, Leg, Match
from app.services import matches
from test_matches_api import _dart, _start, _two_players


def _racing_match(client):
    """Mecz z last_client_seq = 6 i dwie świeże sesje, które już go załadowały."""
    players = _two_players(client)
    match_id = _start(client, players=players)[0].json()["id"]
    for seq in range(1, 7):
        assert _dart(client, match_id, 1, "S", seq=seq).status_code == 200
    sessions = [client.session_factory(), client.session_factory()]
    loaded = [db.get(Match, match_id) for db in sessions]
    assert all(row.last_client_seq == 6 for row in loaded)
    return match_id, sessions, loaded


def _darts(db, match_id):
    return list(db.scalars(select(Dart).join(Leg, Dart.leg_id == Leg.id)
                           .where(Leg.match_id == match_id).order_by(Dart.id)))


def _add(db, match, seg, ring):
    changed, duplicate, _state = matches.add_dart(db, match, seg=seg, ring=ring, client_seq=7,
                                                  input_mode="keys", user_id=1)
    return changed, duplicate


def test_same_dart_twice_is_one_dart_and_a_duplicate(client):
    match_id, (a, b), (ma, mb) = _racing_match(client)
    assert _add(a, ma, 20, "S") == (True, False); a.commit()
    assert _add(b, mb, 20, "S") == (False, True); b.commit()
    check = client.session_factory()
    assert [row.client_seq for row in _darts(check, match_id)].count(7) == 1
    assert check.get(Match, match_id).last_client_seq == 7


def test_same_seq_with_another_field_is_a_conflict(client):
    match_id, (a, b), (ma, mb) = _racing_match(client)
    _add(a, ma, 20, "S"); a.commit()
    with pytest.raises(matches.MatchProblem) as problem:
        _add(b, mb, 20, "T")
    assert problem.value.code == "seq_conflict"
    b.rollback()
    sevens = [row for row in _darts(client.session_factory(), match_id) if row.client_seq == 7]
    assert [(row.seg, row.ring) for row in sevens] == [(20, "S")]


def test_undo_twice_removes_exactly_one_dart(client):
    match_id, (a, b), (ma, mb) = _racing_match(client)
    assert matches.undo_last_dart(a, ma, client_seq=7, unlock=False)[0] is False; a.commit()
    assert matches.undo_last_dart(b, mb, client_seq=7, unlock=False)[0] is True; b.commit()
    assert len(_darts(client.session_factory(), match_id)) == 5


def test_dart_after_racing_undo_is_never_a_new_dart(client):
    match_id, (a, b), (ma, mb) = _racing_match(client)
    matches.undo_last_dart(a, ma, client_seq=7, unlock=False); a.commit()
    try:
        assert _add(b, mb, 20, "S") == (False, True)
    except matches.MatchProblem as problem:
        assert problem.code == "seq_conflict"
    b.rollback()
    assert len(_darts(client.session_factory(), match_id)) == 5


def test_abandon_twice_is_a_duplicate(client):
    match_id, (a, b), (ma, mb) = _racing_match(client)
    assert matches.abandon_match(a, ma, client_seq=7) is False; a.commit()
    assert matches.abandon_match(b, mb, client_seq=7) is True; b.commit()
    assert client.session_factory().get(Match, match_id).status == "abandoned"
