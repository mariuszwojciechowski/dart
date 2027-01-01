"""Usunięcie własnego konta (T09.4): konto znika, gracz zostaje gościem."""
from sqlalchemy.orm import Session

from ..models import Player, User
from . import avatars
from .players import PlayerProblem, _log, clean_nick, is_admin


def delete_account(db: Session, user: User, player: Player, confirm_nick: str) -> int | None:
    """Anonimizuje `user` i zwalnia gracza (`user_id = NULL`). Commit robi wywołujący,
    po nim plik awatara kasuje `avatars.remove_file` (zwracana stara wersja awatara).
    Unieważnienie innych sesji: `auth.end_other_sessions` woła router."""
    if is_admin(user):
        raise PlayerProblem("admin_account", "Konta administratora nie usuwa się z aplikacji.")
    if clean_nick(confirm_nick or "") != player.nick:
        raise PlayerProblem("bad_confirm", "Wpisany nick nie zgadza się z Twoim nickiem.")
    old_avatar = player.avatar_version
    _log(db, player.id, "account_delete", {"user_id": user.id}, None, user.id)
    user.email = f"deleted-{user.id}@invalid"
    user.password_hash = None
    user.google_sub = None
    user.privacy_version = None
    player.user_id = None
    player.avatar_version = None
    db.flush()
    return old_avatar
