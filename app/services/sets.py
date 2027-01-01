"""Walidacja i historia magazynu elementów oraz zestawów lotek."""
import json
import logging
import math
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Component, DartSet, SetSlot, utcnow

SLOTS = ("barrel", "shaft", "flight", "point", "accessory")
KINDS = frozenset(SLOTS)
logger = logging.getLogger(__name__)
ATTRS = {
    "barrel": {"max_diameter_mm": "number", "tungsten_pct": (80, 85, 90, 95, 97),
               "grip": "text", "shape": "text", "thread": "text", "coating": "text",
               "weight_balance": ("front", "center", "rear")},
    "shaft": {"material": ("nylon", "aluminium", "composite", "carbon", "titanium"),
              "length_class": ("extra_short", "short", "intermediate", "medium", "long"),
              "spinning": "bool", "system": "text"},
    "flight": {"shape": "text", "material": "text", "system": "text", "pattern": "text",
               "thickness_um": (75, 100, 150, 180)},
    "point": {"surface": "text", "movable": "bool"},
    "accessory": {"quantity": "positive_int"},
}


class SetProblem(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message


def _bad(code: str, message: str):
    raise SetProblem(code, message)


def normalize_at(value: datetime | str | None = None) -> datetime:
    if value is None:
        return utcnow()
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            _bad("bad_time", "Podaj prawidłowy czas ISO 8601.")
    if value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)


def _number(value, *, maximum: float | None = None) -> bool:
    return (not isinstance(value, bool) and isinstance(value, (int, float))
            and (isinstance(value, int) or math.isfinite(value)) and value >= 0
            and (maximum is None or value <= maximum))


def validate_attrs(kind: str, attrs: dict | None) -> dict:
    if kind not in KINDS:
        _bad("bad_kind", "Nieznany rodzaj elementu.")
    if attrs is None:
        return {}
    if not isinstance(attrs, dict):
        _bad("bad_attrs", "Atrybuty muszą być obiektem.")
    schema = ATTRS[kind]
    for key, value in attrs.items():
        rule = schema.get(key)
        valid = False
        if rule == "text":
            valid = isinstance(value, str) and 1 <= len(value.strip()) <= 60
        elif rule == "bool":
            valid = isinstance(value, bool)
        elif rule == "number":
            valid = _number(value)
        elif rule == "positive_int":
            valid = isinstance(value, int) and not isinstance(value, bool) and value >= 1
        elif isinstance(rule, tuple):
            valid = value in rule and not isinstance(value, bool)
        if not valid:
            _bad("bad_attrs", "Atrybuty nie pasują do rodzaju elementu.")
    return attrs


def _text(value, label: str, maximum: int, *, required: bool = False):
    if value is None:
        if required:
            _bad("bad_field", f"Pole „{label}” jest wymagane.")
        return None
    if not isinstance(value, str):
        _bad("bad_field", f"Pole „{label}” musi być tekstem.")
    result = value.strip()
    if (required and not 1 <= len(result) <= maximum) or len(result) > maximum:
        _bad("bad_field", f"Pole „{label}” może mieć od 1 do {maximum} znaków.")
    return result or None


def validate_component(kind: str, data: dict, *, partial: bool = False) -> dict:
    if not partial and kind not in KINDS:
        _bad("bad_kind", "Nieznany rodzaj elementu.")
    allowed = {"brand", "model", "weight_g", "length_mm", "attrs", "notes"}
    if not set(data) <= allowed:
        _bad("bad_field", "Nieznane pole elementu.")
    result = dict(data)
    for name in ("brand", "model"):
        if name in result:
            result[name] = _text(result[name], name, 60)
    if "notes" in result:
        result["notes"] = _text(result["notes"], "notes", 500)
    for name, maximum in (("weight_g", 100), ("length_mm", 300)):
        if name in result and result[name] is not None and not _number(result[name], maximum=maximum):
            _bad("bad_field", f"Pole „{name}” musi być liczbą od 0 do {maximum}.")
    if "attrs" in result:
        result["attrs"] = validate_attrs(kind, result["attrs"])
    elif not partial:
        result["attrs"] = {}
    return result


def validate_set_name(value) -> str:
    return _text(value, "name", 40, required=True)


def _component_dict(component: Component) -> dict:
    return {"id": component.id, "player_id": component.player_id, "kind": component.kind,
            "brand": component.brand, "model": component.model, "weight_g": component.weight_g,
            "length_mm": component.length_mm, "attrs": json.loads(component.attrs or "{}"),
            "notes": component.notes, "retired": component.retired_at is not None}


def get_component(db: Session, component_id: int) -> Component:
    component = db.get(Component, component_id)
    if component is None:
        _bad("not_found", "Nie znaleziono elementu.")
    return component


def component_json(component: Component) -> dict:
    return _component_dict(component)


def create_component(db: Session, player_id: int, user_id: int, kind: str, data: dict) -> Component:
    values = validate_component(kind, data)
    component = Component(player_id=player_id, created_by_user_id=user_id, kind=kind,
                          attrs=json.dumps(values.pop("attrs"), ensure_ascii=False), **values)
    db.add(component)
    db.flush()
    return component


def create_default_set(db: Session, player_id: int, by_user_id: int) -> DartSet:
    """Utwórz pusty zestaw domyślny z czterema elementami startowymi."""
    created_at = utcnow()
    dart_set = DartSet(player_id=player_id, name="Domyślny", is_default=True,
                       created_by_user_id=by_user_id, created_at=created_at)
    db.add(dart_set)
    db.flush()
    for slot in ("barrel", "shaft", "flight", "point"):
        component = Component(player_id=player_id, kind=slot, model="Domyślny",
                              attrs="{}", created_by_user_id=by_user_id,
                              created_at=created_at)
        db.add(component)
        db.flush()
        db.add(SetSlot(set_id=dart_set.id, slot=slot, component_id=component.id,
                       from_at=created_at, by_user_id=by_user_id))
    db.flush()
    return dart_set


def ensure_default_sets(db: Session) -> None:
    """Uzupełnij aktywnych graczy bez żadnego zestawu; bezpieczne przy restarcie."""
    from ..models import Player

    candidates = db.scalars(select(Player).where(
        Player.deleted_at.is_(None), Player.merged_into_player_id.is_(None))).all()
    for player in candidates:
        has_any = db.scalar(select(DartSet.id).where(DartSet.player_id == player.id)) is not None
        if has_any:
            continue
        by_user_id = player.user_id or player.created_by_user_id
        if by_user_id is None:
            logger.warning("Gracz %s nie ma konta tworzącego; nie utworzono zestawu domyślnego", player.id)
            continue
        create_default_set(db, player.id, by_user_id)
    db.flush()


def update_component(component: Component, data: dict) -> Component:
    values = validate_component(component.kind, data, partial=True)
    if "attrs" in values:
        values["attrs"] = json.dumps(values["attrs"], ensure_ascii=False)
    for name, value in values.items():
        setattr(component, name, value)
    return component


def set_component_at(db: Session, dart_set: DartSet, slot: str, component_id: int | None,
                     user_id: int, at: datetime | str | None = None) -> bool:
    if slot not in SLOTS:
        _bad("bad_slot", "Nieznany slot zestawu.")
    when = normalize_at(at)
    if when > utcnow():
        _bad("bad_time", "Czas wymiany nie może być w przyszłości.")
    current = db.scalar(select(SetSlot).where(SetSlot.set_id == dart_set.id,
                                               SetSlot.slot == slot,
                                               SetSlot.to_at.is_(None)))
    if current and current.component_id == component_id:
        return False
    if current and when < current.from_at:
        _bad("bad_time", "Czas wymiany jest wcześniejszy niż początek bieżącego wpisu.")
    if not current:
        latest_end = db.scalar(select(func.max(SetSlot.to_at)).where(
            SetSlot.set_id == dart_set.id, SetSlot.slot == slot,
            SetSlot.to_at.is_not(None)))
        if latest_end is not None and when < latest_end:
            _bad("bad_time", "Czas wymiany jest wcześniejszy niż koniec poprzedniego wpisu.")
    component = None
    if component_id is not None:
        component = get_component(db, component_id)
        if component.player_id != dart_set.player_id:
            _bad("wrong_player", "Element należy do innego gracza.")
        if component.kind != slot:
            _bad("wrong_kind", "Rodzaj elementu nie pasuje do slotu.")
        if component.retired_at is not None:
            _bad("component_retired", "Wycofanego elementu nie można dodać do zestawu.")
    if current:
        current.to_at = when
    if component is not None:
        db.add(SetSlot(set_id=dart_set.id, slot=slot, component_id=component.id,
                       from_at=when, by_user_id=user_id))
    db.flush()
    return True


def _active_components(db: Session, dart_set: DartSet, at: datetime | None = None) -> dict[str, Component | None]:
    when = at or utcnow()
    rows = db.execute(select(SetSlot, Component).join(Component, Component.id == SetSlot.component_id)
                      .where(SetSlot.set_id == dart_set.id, SetSlot.from_at <= when,
                             (SetSlot.to_at.is_(None) | (SetSlot.to_at > when))))
    result = {slot: None for slot in SLOTS}
    for row, component in rows:
        result[row.slot] = component
    return result


def set_json(db: Session, dart_set: DartSet) -> dict:
    slots = _active_components(db, dart_set)
    if dart_set.weight_g is not None:
        weight, source = dart_set.weight_g, "manual"
    else:
        weights = [component.weight_g for component in slots.values()
                   if component is not None and component.weight_g is not None]
        weight, source = (sum(weights), "sum") if weights else (None, None)
    return {"id": dart_set.id, "player_id": dart_set.player_id, "name": dart_set.name,
            "notes": dart_set.notes, "is_default": dart_set.is_default,
            "archived": dart_set.archived_at is not None, "weight_g": weight,
            "weight_source": source,
            "slots": {slot: (_component_dict(component) if component else None)
                      for slot, component in slots.items()}}


def layout_at(db: Session, set_id: int, at: datetime | str) -> dict:
    dart_set = db.get(DartSet, set_id)
    if dart_set is None:
        _bad("not_found", "Nie znaleziono zestawu.")
    when = normalize_at(at)
    return {slot: (_component_dict(component) if component else None)
            for slot, component in _active_components(db, dart_set, when).items()}


def history_json(db: Session, dart_set: DartSet) -> dict:
    history = {slot: [] for slot in SLOTS}
    rows = db.execute(select(SetSlot, Component).join(Component, Component.id == SetSlot.component_id)
                      .where(SetSlot.set_id == dart_set.id)
                      .order_by(SetSlot.from_at, SetSlot.id))
    for row, component in rows:
        history[row.slot].append({"component": _component_dict(component),
                                  "from_at": row.from_at.isoformat(),
                                  "to_at": row.to_at.isoformat() if row.to_at else None})
    return history
