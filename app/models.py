"""Model danych. Kluczowa decyzja (PLAN §3): `User` ≠ `Player`.

`User` to konto (prywatne: e-mail, hasło). `Player` to gracz widoczny dla
wszystkich (nick). Wszystkie dane gry wskazują `player_id`, nigdy `user_id`.
Gość = `Player` bez `User` (`user_id` NULL)."""
from datetime import UTC, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def utcnow() -> datetime:
    """Czas UTC bez strefy (SQLite nie trzyma stref) — zamiast przestarzałego
    `datetime.utcnow()`."""
    return datetime.now(UTC).replace(tzinfo=None)


class User(Base):
    __tablename__ = "user"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String, unique=True)
    # None = konto założone przez Google — nigdy nie loguje się hasłem.
    password_hash: Mapped[str | None] = mapped_column(String)
    # Identyfikator konta Google (claim `sub`) — stały, w przeciwieństwie do e-maila.
    google_sub: Mapped[str | None] = mapped_column(String, unique=True)
    # Wersja noty /prywatnosc zaakceptowana przy rejestracji albo wyborze nicku.
    privacy_version: Mapped[str | None] = mapped_column(String)
    # Zmiana wersji wygasza podpisane ciasteczka z poprzednich sesji.
    session_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Player(Base):
    __tablename__ = "player"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nick: Mapped[str] = mapped_column(String)
    # Nick do porównań: małe litery, bez polskich znaków i podwójnych spacji
    # („Łukasz" i „lukasz" to ten sam nick) — services/players.nick_norm.
    nick_norm: Mapped[str] = mapped_column(String, unique=True, index=True)
    # NULL = gość (bez konta, nie może się zalogować).
    user_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"), unique=True)
    created_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))
    # Kolumny na przyszłe karty — są od początku, żeby nie migrować:
    avatar_version: Mapped[int | None] = mapped_column(Integer)                   # T10
    prefs: Mapped[str | None] = mapped_column(Text)                               # T13, JSON
    merged_into_player_id: Mapped[int | None] = mapped_column(ForeignKey("player.id"))  # T09
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)                 # T09


class PlayerLog(Base):
    __tablename__ = "player_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("player.id"), index=True)
    action: Mapped[str] = mapped_column(String)
    before: Mapped[str | None] = mapped_column("before", Text)
    after: Mapped[str | None] = mapped_column("after", Text)
    by_user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PlayerMerge(Base):
    """Scalenie gościa w innego gracza (T09.3); `moved_rows` pozwala je cofnąć."""

    __tablename__ = "player_merge"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    from_player_id: Mapped[int] = mapped_column(ForeignKey("player.id"), index=True)
    into_player_id: Mapped[int] = mapped_column(ForeignKey("player.id"), index=True)
    moved_rows: Mapped[str] = mapped_column(Text)       # JSON {"tabela.kolumna": [klucz, …]}
    by_user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    undone_at: Mapped[datetime | None] = mapped_column(DateTime)


class Component(Base):
    __tablename__ = "component"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("player.id"), index=True)
    kind: Mapped[str] = mapped_column(String, index=True)
    brand: Mapped[str | None] = mapped_column(String)
    model: Mapped[str | None] = mapped_column(String)
    weight_g: Mapped[float | None] = mapped_column(Float)
    length_mm: Mapped[float | None] = mapped_column(Float)
    attrs: Mapped[str] = mapped_column(Text, default="{}")
    notes: Mapped[str | None] = mapped_column(Text)
    retired_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class DartSet(Base):
    __tablename__ = "dart_set"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("player.id"), index=True)
    name: Mapped[str] = mapped_column(String)
    weight_g: Mapped[float | None] = mapped_column(Float)
    notes: Mapped[str | None] = mapped_column(Text)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class SetSlot(Base):
    __tablename__ = "set_slot"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    set_id: Mapped[int] = mapped_column(ForeignKey("dart_set.id"), index=True)
    slot: Mapped[str] = mapped_column(String)
    component_id: Mapped[int] = mapped_column(ForeignKey("component.id"), index=True)
    from_at: Mapped[datetime] = mapped_column(DateTime)
    to_at: Mapped[datetime | None] = mapped_column(DateTime)
    by_user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))


class Match(Base):
    __tablename__ = "match"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[str] = mapped_column(String, unique=True)
    rules: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String, index=True, default="in_progress")
    winner_player_id: Mapped[int | None] = mapped_column(ForeignKey("player.id"))
    tournament_id: Mapped[int | None] = mapped_column(Integer)
    last_client_seq: Mapped[int] = mapped_column(Integer, default=0)
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)


class MatchPlayer(Base):
    __tablename__ = "match_player"

    match_id: Mapped[int] = mapped_column(ForeignKey("match.id"), primary_key=True)
    seat: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("player.id"), index=True)


class Leg(Base):
    __tablename__ = "leg"
    __table_args__ = (Index("ix_leg_match_set_leg", "match_id", "set_no", "leg_no"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("match.id"), index=True)
    set_no: Mapped[int] = mapped_column(Integer, default=1)
    leg_no: Mapped[int] = mapped_column(Integer, default=1)
    starter_player_id: Mapped[int] = mapped_column(ForeignKey("player.id"))
    winner_player_id: Mapped[int | None] = mapped_column(ForeignKey("player.id"))
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)


class LegPlayerSet(Base):
    __tablename__ = "leg_player_set"

    leg_id: Mapped[int] = mapped_column(ForeignKey("leg.id"), primary_key=True)
    seat: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("player.id"))
    set_id: Mapped[int] = mapped_column(ForeignKey("dart_set.id"))


class LegPlace(Base):
    __tablename__ = "leg_place"

    leg_id: Mapped[int] = mapped_column(ForeignKey("leg.id"), primary_key=True)
    seat: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("player.id"))
    place: Mapped[int] = mapped_column(Integer)


class Dart(Base):
    __tablename__ = "dart"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    leg_id: Mapped[int | None] = mapped_column(ForeignKey("leg.id"), index=True)
    training_id: Mapped[int | None] = mapped_column(Integer, index=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("player.id"), index=True)
    seat: Mapped[int | None] = mapped_column(Integer)
    set_id: Mapped[int | None] = mapped_column(ForeignKey("dart_set.id"))
    visit_no: Mapped[int] = mapped_column(Integer)
    dart_no: Mapped[int] = mapped_column(Integer)
    seg: Mapped[int] = mapped_column(Integer)
    ring: Mapped[str] = mapped_column(String)
    points: Mapped[int] = mapped_column(Integer)
    x_mm: Mapped[float | None] = mapped_column(Float)
    y_mm: Mapped[float | None] = mapped_column(Float)
    target_seg: Mapped[int | None] = mapped_column(Integer)
    target_ring: Mapped[str | None] = mapped_column(String)
    target_inferred: Mapped[bool] = mapped_column(Boolean, default=False)
    is_bust: Mapped[bool] = mapped_column(Boolean, default=False)
    remaining_before: Mapped[int | None] = mapped_column(Integer)
    input_mode: Mapped[str] = mapped_column(String, default="keys")
    client_seq: Mapped[int] = mapped_column(Integer)
    entered_by_user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class TrainingSession(Base):
    """Trening jednego gracza jednym zestawem (T17.3). Lotki w `dart.training_id`;
    stan gry zawsze odtwarza silnik `app.games.training.replay` z `seed`."""

    __tablename__ = "training_session"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[str] = mapped_column(String, unique=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("player.id"), index=True)
    set_id: Mapped[int] = mapped_column(ForeignKey("dart_set.id"))
    game: Mapped[str] = mapped_column(String)
    config: Mapped[str] = mapped_column(Text)                  # JSON po game.config()
    seed: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String, index=True, default="in_progress")
    summary: Mapped[str | None] = mapped_column(Text)          # JSON, NULL do końca
    last_client_seq: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    entered_by_user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))


class UsageDaily(Base):
    """Licznik dzienny: jeden wiersz = (pseudonim, dzień, zdarzenie, licznik).
    Świadomie bez FK do `user` (jak w fit): statystyki przeżywają usunięcie
    konta jako czysty agregat i nie blokują kasacji wiersza `user`."""

    __tablename__ = "usage_daily"
    __table_args__ = (Index("uq_usage_daily_ref_date_event",
                            "user_ref", "date", "event", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_ref: Mapped[str] = mapped_column(String, index=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    event: Mapped[str] = mapped_column(String, index=True)
    count: Mapped[int] = mapped_column(Integer, default=1)
