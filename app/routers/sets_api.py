"""API magazynu elementów i zestawów lotek."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import auth
from ..db import db_session
from ..models import Component, DartSet, Player, SetSlot, User, utcnow
from ..services import players, sets, usage

router = APIRouter(prefix="/api", tags=["sets"])


class ComponentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str
    brand: str | None = None
    model: str | None = None
    weight_g: float | None = None
    length_mm: float | None = None
    attrs: dict = Field(default_factory=dict)
    notes: str | None = None


class ComponentPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    brand: str | None = None
    model: str | None = None
    weight_g: float | None = None
    length_mm: float | None = None
    attrs: dict | None = None
    notes: str | None = None


class SetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    weight_g: float | None = None
    notes: str | None = None
    is_default: bool = False
    slots: dict[str, int] = Field(default_factory=dict)


class SetPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = None
    weight_g: float | None = None
    notes: str | None = None
    is_default: bool | None = None
    archived: bool | None = None


class SlotChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    component_id: int | None
    at: str | None = None


class SetsAPIError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        self.status_code, self.code, self.message = status_code, code, message


ERROR_MESSAGES = {
    "bad_attrs": "Atrybuty nie pasują do rodzaju elementu.",
    "bad_field": "Nieprawidłowa wartość pola.",
    "bad_kind": "Nieznany rodzaj elementu.",
    "bad_slot": "Nieznany slot zestawu.",
    "bad_time": "Nieprawidłowy czas wymiany.",
    "component_in_use": "Element był używany w zestawie; można go tylko wycofać.",
    "last_set": "Gracz musi mieć co najmniej jeden zestaw.",
    "component_retired": "Wycofanego elementu nie można dodać do zestawu.",
    "wrong_player": "Element należy do innego gracza.",
    "wrong_kind": "Rodzaj elementu nie pasuje do slotu.",
    "not_found": "Nie znaleziono elementu lub zestawu.",
}


def _problem(exc: sets.SetProblem):
    status = 404 if exc.code == "not_found" else 422
    if exc.code == "component_in_use":
        status = 409
    raise SetsAPIError(status, exc.code, exc.message or ERROR_MESSAGES.get(exc.code, "Nieprawidłowe dane."))


def _active_player(db: Session, player_id: int) -> Player:
    player = db.get(Player, player_id)
    if player is None or player.deleted_at is not None or player.merged_into_player_id is not None:
        raise SetsAPIError(404, "not_found", "Nie znaleziono gracza.")
    return player


def _editable(user: User, player: Player):
    if not players.can_edit_player(user, player):
        raise SetsAPIError(403, "forbidden", "Nie masz uprawnień do zmiany tych danych.")


def _active_set(db: Session, set_id: int) -> tuple[DartSet, Player]:
    dart_set = db.get(DartSet, set_id)
    if dart_set is None:
        raise SetsAPIError(404, "not_found", "Nie znaleziono zestawu.")
    return dart_set, _active_player(db, dart_set.player_id)


def _component(db: Session, component_id: int) -> Component:
    try:
        return sets.get_component(db, component_id)
    except sets.SetProblem as exc:
        _handle_problem(exc)


def _handle_problem(exc: sets.SetProblem):
    _problem(exc)


@router.get("/components/suggest")
def suggest_components(field: str, q: str = "", brand: str | None = None,
                       _user: User = Depends(auth.current_user),
                       db: Session = Depends(db_session)):
    if field not in {"brand", "model"}:
        raise SetsAPIError(422, "bad_field", "Pole musi mieć wartość brand albo model.")
    column = Component.brand if field == "brand" else Component.model
    values = db.scalars(select(column).where(column.is_not(None))).all()
    prefix = q.casefold()
    brand_key = brand.casefold() if brand else None
    if field == "model" and brand_key:
        brands = db.scalars(select(Component.brand).where(Component.brand.is_not(None))).all()
        allowed = {value.casefold() for value in brands}
        if brand_key not in allowed:
            return []
        rows = db.execute(select(Component.model, Component.brand).where(
            Component.model.is_not(None))).all()
        values = [model for model, item_brand in rows
                  if item_brand and item_brand.casefold() == brand_key]
    unique = {value.strip().casefold(): value.strip() for value in values
              if value and value.strip().casefold().startswith(prefix)}
    return sorted(unique.values(), key=str.casefold)[:10]


@router.get("/players/{player_id}/components")
def list_components(player_id: int, kind: str | None = None, retired: int = 0,
                    _user: User = Depends(auth.current_user), db: Session = Depends(db_session)):
    try:
        _active_player(db, player_id)
        if kind is not None and kind not in sets.KINDS:
            raise sets.SetProblem("bad_kind", "Nieznany rodzaj elementu.")
        query = select(Component).where(Component.player_id == player_id)
        if kind:
            query = query.where(Component.kind == kind)
        if retired != 1:
            query = query.where(Component.retired_at.is_(None))
        return [sets.component_json(row) for row in db.scalars(query.order_by(Component.id))]
    except sets.SetProblem as exc:
        _handle_problem(exc)


@router.post("/players/{player_id}/components", status_code=201)
def create_component(player_id: int, payload: ComponentCreate,
                     user: User = Depends(auth.current_user), db: Session = Depends(db_session)):
    player = _active_player(db, player_id)
    _editable(user, player)
    data = payload.model_dump(exclude={"kind"})
    try:
        component = sets.create_component(db, player.id, user.id, payload.kind, data)
        db.commit()
    except sets.SetProblem as exc:
        db.rollback(); _handle_problem(exc)
    usage.bump(db, user.id, "component_created")
    return sets.component_json(component)


@router.patch("/components/{component_id}")
def patch_component(component_id: int, payload: ComponentPatch,
                    user: User = Depends(auth.current_user), db: Session = Depends(db_session)):
    component = _component(db, component_id)
    player = _active_player(db, component.player_id)
    _editable(user, player)
    try:
        sets.update_component(component, payload.model_dump(exclude_unset=True))
        db.commit()
    except sets.SetProblem as exc:
        db.rollback(); _handle_problem(exc)
    return sets.component_json(component)


@router.post("/components/{component_id}/retire")
def retire_component(component_id: int, user: User = Depends(auth.current_user),
                     db: Session = Depends(db_session)):
    component = _component(db, component_id)
    player = _active_player(db, component.player_id)
    _editable(user, player)
    if component.retired_at is None:
        component.retired_at = utcnow()
        db.commit()
    return sets.component_json(component)


@router.delete("/components/{component_id}", status_code=204)
def delete_component(component_id: int, user: User = Depends(auth.current_user),
                     db: Session = Depends(db_session)):
    component = _component(db, component_id)
    player = _active_player(db, component.player_id)
    _editable(user, player)
    if db.scalar(select(SetSlot.id).where(SetSlot.component_id == component.id)) is not None:
        raise SetsAPIError(409, "component_in_use", ERROR_MESSAGES["component_in_use"])
    db.delete(component); db.commit()


@router.get("/players/{player_id}/sets")
def list_sets(player_id: int, archived: int = 0, _user: User = Depends(auth.current_user),
              db: Session = Depends(db_session)):
    player = _active_player(db, player_id)
    query = select(DartSet).where(DartSet.player_id == player.id)
    if archived != 1:
        query = query.where(DartSet.archived_at.is_(None))
    return [sets.set_json(db, row) for row in db.scalars(query.order_by(DartSet.id))]


@router.post("/players/{player_id}/sets", status_code=201)
def create_set(player_id: int, payload: SetCreate, user: User = Depends(auth.current_user),
               db: Session = Depends(db_session)):
    player = _active_player(db, player_id)
    _editable(user, player)
    try:
        name = sets.validate_set_name(payload.name)
        if payload.weight_g is not None and (isinstance(payload.weight_g, bool)
                or not 0 <= payload.weight_g <= 100):
            raise sets.SetProblem("bad_field", "Waga zestawu musi mieścić się od 0 do 100 g.")
        for slot in payload.slots:
            if slot not in sets.SLOTS:
                raise sets.SetProblem("bad_slot", "Nieznany slot zestawu.")
        has_default = db.scalar(select(DartSet.id).where(
            DartSet.player_id == player.id, DartSet.is_default.is_(True),
            DartSet.archived_at.is_(None))) is not None
        make_default = payload.is_default or not has_default
        if make_default:
            db.query(DartSet).filter(DartSet.player_id == player.id).update({"is_default": False})
        dart_set = DartSet(player_id=player.id, name=name, weight_g=payload.weight_g,
                           notes=payload.notes, is_default=make_default,
                           created_by_user_id=user.id)
        db.add(dart_set); db.flush()
        changed = 0
        for slot, component_id in payload.slots.items():
            changed += sets.set_component_at(db, dart_set, slot, component_id, user.id) is True
        db.commit()
    except sets.SetProblem as exc:
        db.rollback(); _handle_problem(exc)
    usage.bump(db, user.id, "set_created")
    for _ in range(changed):
        usage.bump(db, user.id, "slot_changed")
    return sets.set_json(db, dart_set)


@router.get("/sets/{set_id}")
def get_set(set_id: int, _user: User = Depends(auth.current_user), db: Session = Depends(db_session)):
    dart_set, _player = _active_set(db, set_id)
    result = sets.set_json(db, dart_set)
    result["history"] = sets.history_json(db, dart_set)
    return result


@router.patch("/sets/{set_id}")
def patch_set(set_id: int, payload: SetPatch, user: User = Depends(auth.current_user),
              db: Session = Depends(db_session)):
    dart_set, player = _active_set(db, set_id)
    _editable(user, player)
    changes = payload.model_dump(exclude_unset=True)
    try:
        if "name" in changes:
            dart_set.name = sets.validate_set_name(changes["name"])
        if "weight_g" in changes:
            weight = changes["weight_g"]
            if weight is not None and (isinstance(weight, bool) or not 0 <= weight <= 100):
                raise sets.SetProblem("bad_field", "Waga zestawu musi mieścić się od 0 do 100 g.")
            dart_set.weight_g = weight
        if "notes" in changes:
            dart_set.notes = sets._text(changes["notes"], "notes", 500)
        if changes.get("archived") is True:
            if dart_set.archived_at is None:
                other_active = db.scalar(select(DartSet.id).where(
                    DartSet.player_id == player.id, DartSet.id != dart_set.id,
                    DartSet.archived_at.is_(None)))
                if other_active is None:
                    raise sets.SetProblem("last_set", ERROR_MESSAGES["last_set"])
            dart_set.archived_at = dart_set.archived_at or utcnow()
            dart_set.is_default = False
        elif changes.get("archived") is False:
            dart_set.archived_at = None
        if changes.get("is_default") is not None:
            if changes["is_default"] and dart_set.archived_at is not None:
                raise sets.SetProblem("bad_field", "Zarchiwizowany zestaw nie może być domyślny.")
            if changes["is_default"]:
                db.query(DartSet).filter(DartSet.player_id == player.id).update({"is_default": False})
            dart_set.is_default = changes["is_default"]
        db.commit()
    except sets.SetProblem as exc:
        db.rollback(); _handle_problem(exc)
    return sets.set_json(db, dart_set)


@router.post("/sets/{set_id}/slots/{slot}")
def change_slot(set_id: int, slot: str, payload: SlotChange,
                user: User = Depends(auth.current_user), db: Session = Depends(db_session)):
    dart_set, player = _active_set(db, set_id)
    _editable(user, player)
    try:
        changed = sets.set_component_at(db, dart_set, slot, payload.component_id,
                                        user.id, payload.at)
        db.commit()
    except sets.SetProblem as exc:
        db.rollback(); _handle_problem(exc)
    if changed:
        usage.bump(db, user.id, "slot_changed")
    return sets.set_json(db, dart_set)
