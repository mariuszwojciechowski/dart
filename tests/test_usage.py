"""T08 + T08b — statystyki użycia. Testy akceptacyjne: nie zmieniaj ich,
żeby przeszły (CLAUDE.md)."""
import re
from datetime import date, timedelta

from sqlalchemy import create_engine, select, text

from app.db import _migrate
from app.models import Player, UsageDaily
from app.services import usage
from conftest import login, register


def _events(client):
    db = client.session_factory()
    try:
        return {(r.event, r.count) for r in db.scalars(select(UsageDaily))}
    finally:
        db.close()


def test_events_are_exactly_darts():
    assert set(usage.EVENTS) == {
        "login", "login_google", "register", "nick_chosen", "app_open",
        "tab_mecz", "tab_trening", "tab_statystyki", "tab_gracze", "tab_turniej",
        "guest_added", "nick_changed", "component_created", "set_created", "slot_changed",
        "match_started", "dart_entered", "dart_retry", "match_finished",
        "dart_undone", "dart_corrected", "leg_unlocked", "match_set_changed", "match_abandoned",
        "training_started", "training_finished", "training_abandoned", "training_dart",
        "training_dart_retry", "training_dart_undone", "route_prefs_changed",
        "dart_offline", "offline_mismatch",
        "guest_deleted", "player_restored", "guest_taken_over",
        "avatar_uploaded", "avatar_deleted", "player_merged", "player_merge_undone",
        "account_deleted", "ranking_viewed", "match_voided", "stats_viewed",
        "stats_training_viewed", "field_map_viewed", "dart_board",
        "board_stats_viewed", "sets_compared", "admin_matches_viewed"}
    assert all(label and label[0].isupper() for label in usage.EVENTS.values())


def test_register_login_and_app_open_are_counted(client, monkeypatch):
    monkeypatch.setattr(usage, "USAGE_SALT", "test-salt")
    register(client)
    client.post("/logout")
    login(client)
    client.get("/")
    assert {("register", 1), ("login", 1), ("app_open", 1)} <= _events(client)


def test_tab_endpoint(client, monkeypatch):
    monkeypatch.setattr(usage, "USAGE_SALT", "test-salt")
    assert client.post("/api/usage/tab", json={"tab": "trening"}).status_code == 401
    register(client)
    assert client.post("/api/usage/tab", json={"tab": "trening"}).status_code == 204
    assert client.post("/api/usage/tab", json={"tab": "kasyno"}).status_code == 400
    assert client.post("/api/usage/tab", json={"tab": ""}).status_code == 400
    assert ("tab_trening", 1) in _events(client)


def test_usage_rows_hold_no_email_and_no_user_id(client, monkeypatch):
    monkeypatch.setattr(usage, "USAGE_SALT", "test-salt")
    register(client)
    cols = set(UsageDaily.__table__.c.keys())
    assert "user_id" not in cols and "email" not in cols


def test_usage_page_is_admin_only(client, monkeypatch):
    monkeypatch.setattr("app.deps.ADMIN_EMAIL", "admin@example.com")
    assert client.get("/usage").status_code == 401
    r = client.get("/usage", headers={"accept": "text/html"})
    assert r.status_code == 303 and r.headers["location"] == "/login"
    register(client)
    assert client.get("/usage").status_code == 404
    client.post("/logout")
    register(client, email="admin@example.com", nick="Admin")
    assert client.get("/usage").status_code == 200


def test_privacy_note_no_longer_marks_usage_stats_as_soon(client):
    t = client.get("/prywatnosc").text
    dane = t.split('id="dane"', 1)[1].split('id="widocznosc"', 1)[0]
    stats = dane.split("Statystyki użycia", 1)[1].split("</li>", 1)[0]
    assert "wkrótce" not in stats


def test_user_ref_is_a_stable_salted_pseudonym(monkeypatch):
    monkeypatch.setattr(usage, "USAGE_SALT", "test-salt")
    ref = usage.user_ref(7)
    assert ref == usage.user_ref(7) and ref != usage.user_ref(8)
    assert re.fullmatch(r"[0-9a-f]{12}", ref)
    monkeypatch.setattr(usage, "USAGE_SALT", "inna-sol")
    assert usage.user_ref(7) != ref


def test_same_event_same_day_is_one_row(client, monkeypatch):
    monkeypatch.setattr(usage, "USAGE_SALT", "test-salt")
    db = client.session_factory()
    try:
        for user_id in (1, 1, 2):
            usage.bump(db, user_id, "app_open")
        rows = list(db.scalars(select(UsageDaily)))
    finally:
        db.close()
    assert sorted(r.count for r in rows) == [1, 2]


def test_bump_never_raises(client, monkeypatch):
    monkeypatch.setattr(usage, "USAGE_SALT", "")
    monkeypatch.setattr(usage, "DEBUG", False)
    db = client.session_factory()
    try:
        usage.bump(db, 1, "app_open")
        usage.bump(db, 1, "nie_ma_takiego")
        assert list(db.scalars(select(UsageDaily))) == []
    finally:
        db.close()


def test_daily_summary_counts_people_and_totals(client, monkeypatch):
    monkeypatch.setattr(usage, "USAGE_SALT", "test-salt")
    db = client.session_factory()
    try:
        for user_id in (1, 1, 2):
            usage.bump(db, user_id, "app_open")
        usage.bump(db, 2, "tab_trening")
        days = usage.daily_summary(db)
        assert usage.active_users(db, days=7) == 2
    finally:
        db.close()
    assert len(days) == 1
    assert days[0]["date"] == date.today() and days[0]["active"] == 2
    events = {e["event"]: (e["label"], e["total"], e["people"]) for e in days[0]["events"]}
    assert events == {"app_open": ("Otwarcie aplikacji", 3, 2),
                      "tab_trening": ("Zakładka Trening", 1, 1)}
    assert [e["event"] for e in days[0]["events"]] == ["app_open", "tab_trening"]


def test_usage_page_shows_labels_and_people(client, monkeypatch):
    monkeypatch.setattr(usage, "USAGE_SALT", "test-salt")
    monkeypatch.setattr("app.deps.ADMIN_EMAIL", "admin@example.com")
    register(client)
    client.get("/")
    client.post("/logout")
    register(client, email="admin@example.com", nick="Admin")
    client.get("/")
    t = client.get("/usage").text
    assert "Otwarcie aplikacji" in t and "Rejestracja hasłem" in t
    assert "aktywnych: 2" in t
    assert "app_open" not in t


def test_purge_old_drops_rows_older_than_180_days(client):
    today = date.today()
    db = client.session_factory()
    try:
        db.add_all([
            UsageDaily(user_ref="a", date=today - timedelta(days=181), event="app_open", count=1),
            UsageDaily(user_ref="a", date=today - timedelta(days=10), event="app_open", count=1)])
        db.commit()
        assert usage.purge_old(db) == 1
        assert [r.date for r in db.scalars(select(UsageDaily))] == [today - timedelta(days=10)]
    finally:
        db.close()


def test_migration_merges_duplicates_and_adds_unique_index(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'stara.db'}")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE usage_daily (id INTEGER PRIMARY KEY, "
                          "user_ref VARCHAR, date DATE, event VARCHAR, count INTEGER)"))
        conn.execute(text("INSERT INTO usage_daily (user_ref, date, event, count) VALUES "
                          "('a', '2027-01-01', 'app_open', 2), "
                          "('a', '2027-01-01', 'app_open', 3), "
                          "('b', '2027-01-01', 'app_open', 1)"))
    _migrate(engine)
    _migrate(engine)
    with engine.connect() as conn:
        rows = sorted(conn.execute(text("SELECT user_ref, count FROM usage_daily")).all())
        indexes = [row[1] for row in conn.execute(text("PRAGMA index_list(usage_daily)"))]
    assert rows == [("a", 5), ("b", 1)]
    assert "uq_usage_daily_ref_date_event" in indexes


def test_bump_commits_independently_of_caller_rollback(client, monkeypatch):
    monkeypatch.setattr(usage, "USAGE_SALT", "test-salt")
    db = client.session_factory()
    try:
        guest = Player(nick="Gość", nick_norm="gosc", user_id=None)
        db.add(guest)
        usage.bump(db, 1, "login")
        db.rollback()
        assert db.scalar(select(Player).where(Player.nick_norm == "gosc")) is None
        rows = list(db.scalars(select(UsageDaily)))
        assert [(r.event, r.count) for r in rows] == [("login", 1)]
    finally:
        db.close()


def test_bump_error_does_not_rollback_caller_session(client, monkeypatch):
    monkeypatch.setattr(usage, "USAGE_SALT", "test-salt")

    def _boom(_user_id):
        raise RuntimeError("boom")

    monkeypatch.setattr(usage, "user_ref", _boom)
    db = client.session_factory()
    try:
        guest = Player(nick="Gość", nick_norm="gosc", user_id=None)
        db.add(guest)
        usage.bump(db, 1, "login")
        assert guest in db.new
        db.commit()
        assert db.scalar(select(Player).where(Player.nick_norm == "gosc")) is not None
        assert list(db.scalars(select(UsageDaily))) == []
    finally:
        db.close()
