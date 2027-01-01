"""API listy graczy, publicznych profili i edycji nicków."""
import json

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, StrictBool
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import auth
from ..config import MAX_AVATAR_BYTES
from ..db import db_session
from ..models import Player, PlayerLog, User
from ..services import avatars, merge, players, sets, usage
from .auth import NICK_ERRORS

router = APIRouter(prefix="/api/players", tags=["players"])


class NickBody(BaseModel):
    nick: str


class PrefsBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order: list[str]
    doubles: list[str]
    show_route: StrictBool
    input: str = "keys"            # T20: sposób wpisu, walidacja w validate_prefs


class MergeBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    into: int


class PlayerAPIError(Exception):
    def __init__(self, status_code: int, error: str, message: str):
        self.status_code = status_code
        self.error = error
        self.message = message


def _active_player(db: Session, player_id: int) -> Player:
    player = db.get(Player, player_id)
    if player is None or player.deleted_at is not None or player.merged_into_player_id is not None:
        raise HTTPException(404)
    return player


def _serialize(player: Player, user: User) -> dict:
    return {
        "id": player.id,
        "nick": player.nick,
        "initials": players.initials(player.nick),
        "is_guest": player.user_id is None,
        "is_me": player.user_id == user.id,
        "can_edit": players.can_edit_player(user, player),
        "prefs": players.read_prefs(player),
        "avatar_url": avatars.avatar_url(player),
    }


def _nick_error(problem: str) -> PlayerAPIError:
    status = 409 if problem == "nick_taken" else 422
    return PlayerAPIError(status, problem, NICK_ERRORS[problem])


def _validate_nick(db: Session, nick: str, player_id: int | None = None) -> str:
    problem = players.nick_problem(nick)
    if problem:
        raise _nick_error(problem)
    norm = players.nick_norm(nick)
    query = select(Player.id).where(Player.nick_norm == norm)
    if player_id is not None:
        query = query.where(Player.id != player_id)
    if db.scalar(query) is not None:
        raise _nick_error("nick_taken")
    return players.clean_nick(nick)


def _my_player(db: Session, user: User) -> Player:
    player = players.player_of_user(db, user.id)
    if player is None:
        raise HTTPException(404)
    return player


@router.post("/me/avatar")
def upload_avatar(file: UploadFile = File(...), user: User = Depends(auth.current_user),
                  db: Session = Depends(db_session)):
    player = _my_player(db, user)
    data = file.file.read(MAX_AVATAR_BYTES + 1)          # nigdy więcej niż limit + 1 bajt
    if len(data) > MAX_AVATAR_BYTES:
        raise PlayerAPIError(422, "bad_image", "Zdjęcie jest za duże (limit 2 MB).")
    try:
        avatars.set_avatar(db, player, data)
    except avatars.AvatarProblem as exc:
        raise PlayerAPIError(422, "bad_image", str(exc))
    usage.bump(db, user.id, "avatar_uploaded")
    return _serialize(player, user)


@router.delete("/me/avatar", status_code=204)
def delete_my_avatar(user: User = Depends(auth.current_user), db: Session = Depends(db_session)):
    player = _my_player(db, user)
    avatars.delete_avatar(db, player)
    usage.bump(db, user.id, "avatar_deleted")


@router.get("")
def list_players(user: User = Depends(auth.current_user), db: Session = Depends(db_session)):
    rows = db.scalars(
        select(Player).where(Player.deleted_at.is_(None),
                             Player.merged_into_player_id.is_(None))
        .order_by(Player.nick_norm, Player.id)).all()
    return [_serialize(player, user) for player in rows]


@router.get("/{player_id}/avatar")
def get_avatar(player_id: int, v: int | None = None, user: User = Depends(auth.current_user),
               db: Session = Depends(db_session)):
    player = db.get(Player, player_id)
    if (player is None or avatars.avatar_url(player) is None or v != player.avatar_version):
        raise HTTPException(404)
    path = avatars.avatar_path(player.id, player.avatar_version)
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, media_type="image/webp",
                        headers={"Cache-Control": "private, max-age=31536000, immutable"})


@router.get("/{player_id}")
def get_player(player_id: int, user: User = Depends(auth.current_user),
               db: Session = Depends(db_session)):
    return _serialize(_active_player(db, player_id), user)


@router.post("", status_code=201)
def add_guest(payload: NickBody, user: User = Depends(auth.current_user),
              db: Session = Depends(db_session)):
    nick = _validate_nick(db, payload.nick)
    guest = Player(nick=nick, nick_norm=players.nick_norm(nick), user_id=None,
                   created_by_user_id=user.id)
    db.add(guest)
    try:
        db.flush()
        sets.create_default_set(db, guest.id, user.id)
    except IntegrityError:
        db.rollback()
        raise _nick_error("nick_taken")
    db.commit()
    usage.bump(db, user.id, "guest_added")
    return _serialize(guest, user)


@router.patch("/{player_id}")
def rename_player(player_id: int, payload: NickBody,
                  user: User = Depends(auth.current_user),
                  db: Session = Depends(db_session)):
    player = _active_player(db, player_id)
    if not players.can_edit_player(user, player):
        raise HTTPException(403)
    nick = _validate_nick(db, payload.nick, player.id)
    if nick != player.nick:
        before = json.dumps({"nick": player.nick}, ensure_ascii=False)
        after = json.dumps({"nick": nick}, ensure_ascii=False)
        player.nick = nick
        player.nick_norm = players.nick_norm(nick)
        db.add(PlayerLog(player_id=player.id, action="rename", before=before,
                         after=after, by_user_id=user.id))
        db.commit()
        usage.bump(db, user.id, "nick_changed")
    return _serialize(player, user)


@router.delete("/{player_id}", status_code=204)
def delete_guest(player_id: int, user: User = Depends(auth.current_user),
                 db: Session = Depends(db_session)):
    player = _active_player(db, player_id)
    if player.user_id is not None:
        raise HTTPException(403)            # usunięcie konta to osobna funkcja (T09.4)
    players.delete_guest(db, player, user.id)
    db.commit()
    usage.bump(db, user.id, "guest_deleted")


@router.get("/{player_id}/merge-preview")
def merge_preview(player_id: int, user: User = Depends(auth.current_user),
                  db: Session = Depends(db_session)):
    player = _active_player(db, player_id)
    return {"darts": merge.darts_of(db, player.id)}


@router.post("/{player_id}/merge")
def merge_guest(player_id: int, payload: MergeBody, user: User = Depends(auth.current_user),
                db: Session = Depends(db_session)):
    source = _active_player(db, player_id)
    if source.user_id is not None:
        raise PlayerAPIError(422, "bad_merge", "Scalać można tylko gościa.")
    target = _active_player(db, payload.into)
    if target.id == source.id:
        raise PlayerAPIError(422, "bad_merge", "Nie można scalić gracza w samego siebie.")
    if target.user_id is not None and not players.is_admin(user):
        raise HTTPException(403)          # przejęcie przez konto, które grało — tylko admin
    merge.merge_players(db, source, target, user.id)
    db.commit()
    usage.bump(db, user.id, "player_merged")
    return _serialize(target, user)


@router.put("/{player_id}/prefs")
def set_prefs(player_id: int, payload: PrefsBody, user: User = Depends(auth.current_user),
              db: Session = Depends(db_session)):
    player = _active_player(db, player_id)
    if not players.can_edit_player(user, player):
        raise HTTPException(403)
    try:
        prefs = players.validate_prefs(payload.model_dump(exclude_unset=True))
    except ValueError:
        raise PlayerAPIError(422, "bad_prefs", "Nieprawidłowe preferencje trasy: "
                             "nazwy bez powtórzeń, doubly od D1 do D20.")
    player.prefs = json.dumps(prefs)
    db.commit()
    usage.bump(db, user.id, "route_prefs_changed")
    return _serialize(player, user)
