"""Statystyki meczowe gracza i zestawu (T16.2) — tylko trasy, liczy serwis `match_stats`."""
from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from .. import auth
from ..db import db_session
from ..models import DartSet, Player, User
from ..services import board_stats_db, match_stats, training_stats_db, usage

router = APIRouter(prefix="/api/stats", tags=["stats"])


def _active_player(db: Session, player_id: int) -> Player:
    player = db.get(Player, player_id)
    if player is None or player.deleted_at is not None or player.merged_into_player_id is not None:
        raise HTTPException(404)
    return player


def _bad_filter(exc: match_stats.StatsFilterError) -> JSONResponse:
    return JSONResponse({"error": exc.code, "message": exc.message}, status_code=422)


@router.get("/players/{player_id}")
def player_stats(player_id: int, request: Request, user: User = Depends(auth.current_user),
                 db: Session = Depends(db_session)):
    player = _active_player(db, player_id)
    try:
        filters = match_stats.parse_filters(dict(request.query_params))
    except match_stats.StatsFilterError as exc:
        return _bad_filter(exc)
    report = match_stats.player_report(db, player.id, filters)
    usage.bump(db, user.id, "stats_viewed")
    return {"player": {"id": player.id, "nick": player.nick}, "filters": asdict(filters), **report}


@router.get("/players/{player_id}/sets/{set_id}")
def set_stats(player_id: int, set_id: int, request: Request, user: User = Depends(auth.current_user),
              db: Session = Depends(db_session)):
    player = _active_player(db, player_id)
    try:
        filters = match_stats.parse_filters(dict(request.query_params))
    except match_stats.StatsFilterError as exc:
        return _bad_filter(exc)
    try:
        stats = match_stats.set_report(db, player.id, set_id, filters)
    except LookupError:
        raise HTTPException(404)
    dart_set = db.get(DartSet, set_id)
    usage.bump(db, user.id, "stats_viewed")
    return {"player": {"id": player.id, "nick": player.nick},
            "set": {"id": dart_set.id, "name": dart_set.name, "archived": dart_set.archived_at is not None},
            "filters": asdict(filters), "stats": stats}


def _training_filters(db: Session, player_id: int, request: Request, *, allow_variant: bool = True):
    raw = dict(request.query_params)
    if not allow_variant and "variant" in raw:
        raise match_stats.StatsFilterError()
    return training_stats_db.parse_training_filters(db, player_id, raw)


@router.get("/players/{player_id}/trainings/{game}")
def training_stats(player_id: int, game: str, request: Request, user: User = Depends(auth.current_user),
                   db: Session = Depends(db_session)):
    player = _active_player(db, player_id)
    try:
        filters = _training_filters(db, player.id, request)
        report = training_stats_db.training_report(db, player.id, game, filters)
    except match_stats.StatsFilterError as exc:
        return _bad_filter(exc)
    except LookupError:
        return JSONResponse({"error": "unknown_game", "message": "Nieznana gra treningowa."}, status_code=404)
    usage.bump(db, user.id, "stats_training_viewed")
    return {"player": {"id": player.id, "nick": player.nick}, "game": game,
            "filters": asdict(filters), **report}


@router.get("/players/{player_id}/field-map")
def field_map(player_id: int, request: Request, user: User = Depends(auth.current_user),
              db: Session = Depends(db_session)):
    player = _active_player(db, player_id)
    try:
        filters = _training_filters(db, player.id, request, allow_variant=False)
    except match_stats.StatsFilterError as exc:
        return _bad_filter(exc)
    report = training_stats_db.field_map_report(db, player.id, filters)
    usage.bump(db, user.id, "field_map_viewed")
    return {"player": {"id": player.id, "nick": player.nick}, "filters": asdict(filters), **report}


@router.get("/players/{player_id}/board")
def board(player_id: int, request: Request, user: User = Depends(auth.current_user),
          db: Session = Depends(db_session)):
    player = _active_player(db, player_id)
    try:
        filters = _training_filters(db, player.id, request, allow_variant=False)
    except match_stats.StatsFilterError as exc:
        return _bad_filter(exc)
    report = board_stats_db.board_report(db, player.id, filters)
    usage.bump(db, user.id, "board_stats_viewed")
    return {"player": {"id": player.id, "nick": player.nick}, "filters": asdict(filters), **report}


@router.get("/players/{player_id}/compare")
def compare(player_id: int, request: Request, user: User = Depends(auth.current_user),
            db: Session = Depends(db_session)):
    player = _active_player(db, player_id)
    raw = dict(request.query_params)
    sets_raw = raw.pop("sets", "")
    try:
        filters = match_stats.parse_filters(raw)
        try:
            set_ids = [int(x) for x in sets_raw.split(",")]
        except ValueError:
            raise match_stats.StatsFilterError() from None
        if not 2 <= len(set_ids) <= 3 or len(set(set_ids)) != len(set_ids):
            raise match_stats.StatsFilterError()
    except match_stats.StatsFilterError as exc:
        return _bad_filter(exc)
    try:
        sets = board_stats_db.compare_report(db, player.id, set_ids, filters)
    except LookupError:
        raise HTTPException(404)
    usage.bump(db, user.id, "sets_compared")
    return {"player": {"id": player.id, "nick": player.nick}, "filters": asdict(filters), "sets": sets}
