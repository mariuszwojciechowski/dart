"""ELO z bazy (T16b): zapytania o mecze i wynik silnika `elo.replay`. Reguł tu nie ma."""
import json
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Leg, Match, MatchPlayer, Player, PlayerLog, utcnow
from . import avatars, elo
from .players import initials


def match_records(db: Session) -> list[elo.MatchRec]:
    """Mecze `finished` jako `MatchRec`: (player_id, sets_won, legs_won) po miejscach.
    Bez odtwarzania lotek — wystarczą wiersze meczów i legów."""
    matches = [m for m in db.scalars(select(Match).where(Match.status == "finished"))
               if m.finished_at is not None]
    if not matches:
        return []
    ids = {m.id for m in matches}
    seats: dict[int, list[int]] = {}
    for row in db.scalars(select(MatchPlayer).order_by(MatchPlayer.match_id, MatchPlayer.seat)):
        if row.match_id in ids:
            seats.setdefault(row.match_id, []).append(row.player_id)
    legs: dict[int, list[Leg]] = {}
    for leg in db.scalars(select(Leg).order_by(Leg.match_id, Leg.set_no, Leg.leg_no)):
        if leg.match_id in ids:
            legs.setdefault(leg.match_id, []).append(leg)
    records = []
    for match in matches:
        match_legs = legs.get(match.id, [])
        legs_won: dict[int, int] = {}
        last_in_set: dict[int, Leg] = {}       # set_no -> leg o najwyższym leg_no
        for leg in match_legs:
            if leg.winner_player_id is not None:
                legs_won[leg.winner_player_id] = legs_won.get(leg.winner_player_id, 0) + 1
            last_in_set[leg.set_no] = leg
        sets_won: dict[int, int] = {}
        if (json.loads(match.rules).get("sets_to_win") or 0) > 1:
            for leg in last_in_set.values():
                if leg.winner_player_id is not None:
                    sets_won[leg.winner_player_id] = sets_won.get(leg.winner_player_id, 0) + 1
        players = tuple((pid, sets_won.get(pid, 0), legs_won.get(pid, 0))
                        for pid in seats.get(match.id, []))
        records.append(elo.MatchRec(match.id, match.status, match.finished_at,
                                    match.winner_player_id, players))
    return records


def elo_table(db: Session) -> dict[int, elo.PlayerElo]:
    return elo.replay(match_records(db))


def ranking(db: Session, accounts_only: bool = False) -> list[dict]:
    """Aktywni gracze z co najmniej jednym meczem, malejąco po ELO."""
    records = {r.id: r for r in match_records(db)}
    cutoff = utcnow() - timedelta(days=30)
    rows = []
    for pid, entry in elo.replay(list(records.values())).items():
        player = db.get(Player, pid)
        if (player is None or player.deleted_at is not None
                or player.merged_into_player_id is not None
                or (accounts_only and player.user_id is None)):
            continue
        change = sum(delta for match_id, delta in entry.history
                     if records[match_id].finished_at >= cutoff)
        rows.append({"player_id": pid, "nick": player.nick, "initials": initials(player.nick),
                     "avatar_url": avatars.avatar_url(player), "rating": round(entry.rating),
                     "provisional": entry.provisional, "matches": entry.matches,
                     "change_30d": round(change), "_exact": entry.rating})
    rows.sort(key=lambda r: (-r["_exact"], r["nick"]))
    for row in rows:
        del row["_exact"]
    return rows


def player_elo(db: Session, player_id: int) -> dict:
    records = {r.id: r for r in match_records(db)}
    entry = elo.replay(list(records.values())).get(player_id)
    if entry is None:
        return {"rating": float(elo.START), "provisional": True, "matches": 0, "history": []}
    history, rating = [], float(elo.START)
    for match_id, delta in entry.history:
        rating += delta
        history.append({"match_id": match_id, "finished_at": records[match_id].finished_at.isoformat(),
                        "delta": delta, "rating_after": rating})
    return {"rating": entry.rating, "provisional": entry.provisional,
            "matches": entry.matches, "history": history}


def deltas_of_match(db: Session, match_id: int) -> dict[int, int]:
    """player_id -> zmiana ELO (całości) z tego meczu; pusto, gdy mecz się nie liczy."""
    return {pid: round(delta) for pid, entry in elo_table(db).items()
            for mid, delta in entry.history if mid == match_id}


def void_match(db: Session, match: Match, admin_id: int) -> None:
    """Admin: mecz `finished` → `abandoned`, wpis w dzienniku każdego gracza meczu."""
    match.status = "abandoned"
    for row in db.scalars(select(MatchPlayer).where(MatchPlayer.match_id == match.id)):
        db.add(PlayerLog(player_id=row.player_id, action="match_voided", by_user_id=admin_id,
                         before=json.dumps({"match_id": match.id, "status": "finished"}),
                         after=json.dumps({"status": "abandoned"})))
