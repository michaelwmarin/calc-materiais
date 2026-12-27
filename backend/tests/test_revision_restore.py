"""Restoring a revision: rooms and elements replaced in one transaction, and nothing else touched."""

from collections.abc import Callable
from copy import deepcopy
from typing import Any

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.api.routes import revisions as routes
from app.core.audit_store import audit_store
from app.models.audit_event import AuditEvent
from app.models.element import ProjectElement
from app.models.revision import ProjectRevision
from app.models.room import Room
from app.models.user import User

Call = Callable[..., Any]

DETAILS = {
    "name": "Casa", "usage_type": "REFORMA", "address": "Rua Um, 10", "technical_responsible": "Eng. Exemplo",
    "notes": "Anotação", "art_rrt_number": "ART-1", "permit_number": "ALV-1",
}
FOOTING = {
    "element_type": "CONCRETO",
    "name": "Sapatas",
    "config": {"shape": "SAPATA", "quantity": 4, "length_m": 0.8, "width_m": 0.8, "height_m": 0.5},
}
ROOF = {"element_type": "TELHADO", "name": "Cobertura", "config": {"system": "CERAMICA"}}
TABLES = ("rooms", "project_elements", "project_revisions")
PURCHASES = ("purchase_plans", "purchase_items", "purchase_entries", "projects")


def _room(name: str, **changes: Any) -> dict[str, Any]:
    return {
        "name": name, "width_m": 3.0, "length_m": 4.0, "ceiling_height_m": 2.5,
        "masonry_config": {"enabled": True},
        "extras_config": {
            "openings": [{"kind": "porta", "width_m": 0.8, "height_m": 2.1, "wall": "INFERIOR", "offset_m": 0.4}],
            "waterproofing": {"enabled": True, "reinforcement_enabled": True},
        },
        **changes,
    }


@pytest.fixture
def call(client: TestClient, admin_headers: dict[str, str], db_session: Session) -> Call:
    created = client.post("/api/projects", headers=admin_headers, json=DETAILS).json()["id"]

    def _call(method: str, path: str = "", body: Any = None, code: int = 200) -> Any:
        db_session.expire_all()  # the tests share one session; the application opens one per request
        response = client.request(method, f"/api/projects/{created}{path}", headers=admin_headers, json=body)
        assert response.status_code == code, response.text
        return None if code == 204 else response.json()

    return _call


@pytest.fixture
def ids(call: Call) -> dict[str, str]:
    """Three rooms and two elements."""
    rooms = {name: call("POST", "/rooms", _room(name), 201)["id"] for name in ("Sala", "Quarto", "Banheiro")}
    return rooms | {e["name"]: call("POST", "/elements", e, 201)["id"] for e in (FOOTING, ROOF)}


def _save(call: Call) -> dict[str, Any]:
    return call("POST", "/revisions", {}, 201)


def _restore(call: Call, revision: dict[str, Any], code: int = 200) -> dict[str, Any]:
    return call("POST", f"/revisions/{revision['id']}/restore", code=code)


def _differences(call: Call, revision: dict[str, Any]) -> list[Any]:
    result = call("GET", f"/revisions/{revision['id']}/compare?against=current")
    rows = [r for r in result["materials"]["rows"] if not r["same_product"] or r["difference"] != 0]
    return result["rooms"] + result["elements"] + rows


def _state(call: Call) -> list[Any]:
    """Everything of the rooms and elements but the dates, in the order of the screen."""
    project = call("GET")
    return [
        {key: value for key, value in part.items() if key not in ("created_at", "updated_at")}
        for part in project["rooms"] + project["elements"]
    ]


def _rows(db: Session, tables: tuple[str, ...]) -> dict[str, list[Any]]:
    return {t: [tuple(r) for r in db.execute(text(f"select * from {t} order by 1"))] for t in tables}


def _change_everything(call: Call, ids: dict[str, str]) -> None:
    """Edits, deletes and adds one of each."""
    call("PUT", f"/rooms/{ids['Sala']}", _room("Sala maior", width_m=6.0, extras_config=None))
    call("DELETE", f"/rooms/{ids['Quarto']}", code=204)
    call("POST", "/rooms", _room("Varanda"), 201)
    call("PUT", f"/elements/{ids['Sapatas']}", {"config": {**FOOTING["config"], "quantity": 9}})
    call("DELETE", f"/elements/{ids['Cobertura']}", code=204)
    call("POST", "/elements", {**ROOF, "name": "Garagem"}, 201)
    call("POST", "/elements", {**FOOTING, "name": "Blocos"}, 201)


def test_restore_there_and_back(call: Call, ids: dict[str, str], db_session: Session) -> None:
    first, original = _save(call), _state(call)
    _change_everything(call, ids)
    changed = _state(call)

    result = _restore(call, first)
    assert result["revision"] == first
    safety = result["safety_revision"]
    assert (safety["revision_number"], safety["note"]) == (2, "Antes de restaurar Rev. 1")
    assert (safety["room_count"], safety["element_count"], safety["global_loss_pct"]) == (3, 3, None)
    assert result["rooms"] == {"updated": 2, "recreated": 1, "removed": 1}
    assert result["elements"] == {"updated": 1, "recreated": 1, "removed": 2}
    assert any(text.startswith("Compras") for text in result["unchanged"])

    # The same values, the same ids, even of what had been deleted, and the same order
    assert _state(call) == original
    assert [part["id"] for part in original] == list(ids.values())
    assert _differences(call, first) == []
    assert [r["revision_number"] for r in call("GET", "/revisions")["revisions"]] == [2, 1]
    for model in (Room, ProjectElement):
        dates = db_session.scalars(select(model.created_at).order_by(model.created_at)).all()
        assert len(set(dates)) == len(dates)

    # What is added later goes last
    call("POST", "/rooms", _room("Novo"), 201)
    assert [r["name"] for r in call("GET")["rooms"]] == ["Sala", "Quarto", "Banheiro", "Novo"]

    # And the revision saved by itself brings back the state before
    again = _restore(call, safety)
    assert again["safety_revision"]["note"] == "Antes de restaurar Rev. 2"
    assert _state(call) == changed
    assert _differences(call, safety) == []


def test_restoring_the_current_state_changes_nothing(call: Call, ids: dict[str, str]) -> None:
    saved, before = _save(call), _state(call)
    result = _restore(call, saved)
    assert result["rooms"] == {"updated": 3, "recreated": 0, "removed": 0}
    assert _state(call) == before


def test_at_the_limit_nothing_changes(call: Call, ids: dict[str, str], db_session: Session) -> None:
    saved = [_save(call) for _ in range(25)]
    _change_everything(call, ids)
    before = _rows(db_session, TABLES)
    refused = _restore(call, saved[0], 409)["detail"]
    assert "25 revisões" in refused and "Exclua uma revisão antiga para restaurar" in refused
    assert _rows(db_session, TABLES) == before
    call("DELETE", f"/revisions/{saved[1]['id']}", code=204)
    assert _restore(call, saved[0])["safety_revision"]["revision_number"] == 26


def _empty(call: Call) -> None:
    project = call("GET")
    for room in project["rooms"]:
        call("DELETE", f"/rooms/{room['id']}", code=204)
    for element in project["elements"]:
        call("DELETE", f"/elements/{element['id']}", code=204)


@pytest.mark.parametrize("saved", [1, 25])
def test_an_empty_project_has_nothing_to_save_before(call: Call, ids: dict[str, str], saved: int) -> None:
    """Not even the limit matters then."""
    original = _state(call)
    first, *_ = [_save(call) for _ in range(saved)]
    _empty(call)
    result = _restore(call, first)
    assert result["safety_revision"] is None
    assert result["rooms"] == {"updated": 0, "recreated": 3, "removed": 0}
    assert _state(call) == original
    assert len(call("GET", "/revisions")["revisions"]) == saved


@pytest.mark.parametrize("failing_call", [1, 2])
@pytest.mark.parametrize(
    ("error", "code"), [(RuntimeError("falha"), None), (StaleDataError(), 409), (IntegrityError("", {}, Exception()), 409)]
)
def test_a_failure_undoes_everything(
    call: Call, ids: dict[str, str], db_session: Session, monkeypatch: pytest.MonkeyPatch,
    failing_call: int, error: Exception, code: int | None,
) -> None:
    """After the rooms, or after the elements too: everything was already sent to the database."""
    first = _save(call)
    _change_everything(call, ids)
    before = _rows(db_session, TABLES)
    replace, calls = routes.replace_parts, []

    def _failing(db: Session, *args: Any) -> Any:
        result = replace(db, *args)
        db.flush()
        calls.append(1)
        if len(calls) == failing_call:
            assert _rows(db, TABLES) != before
            raise error
        return result

    monkeypatch.setattr(routes, "replace_parts", _failing)
    if code is None:
        with pytest.raises(RuntimeError, match="falha"):
            _restore(call, first)
    else:
        assert "tente de novo" in _restore(call, first, code)["detail"]
    assert _rows(db_session, TABLES) == before
    audit_store.drain()
    assert not db_session.scalars(select(AuditEvent).where(AuditEvent.event_type == "revision_restored")).all()
    monkeypatch.undo()
    assert _restore(call, first)["safety_revision"]["revision_number"] == 2  # still usable


def test_purchases_and_project_stay_the_same(call: Call, ids: dict[str, str], db_session: Session) -> None:
    first = _save(call)
    _change_everything(call, ids)
    items = call("POST", "/purchases/start", code=201)["items"]
    call("POST", "/purchases/entries", {"item_key": items[0]["item_key"], "quantity": "1", "purchased_on": "2026-01-02"}, 201)
    before = _rows(db_session, PURCHASES)
    assert all(before.values())
    assert call("GET", "/purchases")["diverged"] is False
    _restore(call, first)
    assert _rows(db_session, PURCHASES) == before
    project = call("GET")
    assert {key: project[key] for key in DETAILS} == DETAILS
    assert call("GET", "/purchases")["diverged"] is True


def _strip(data: Any, names: set[str]) -> Any:
    if isinstance(data, dict):
        return {key: _strip(value, names) for key, value in data.items() if key not in names}
    return [_strip(value, names) for value in data] if isinstance(data, list) else data


def test_an_old_snapshot_takes_the_defaults(call: Call, ids: dict[str, str], db_session: Session) -> None:
    """Without the position of the openings (Lote 15), the mesh, the bulking the purpose (Lote 18) and the kind of door."""
    first = _save(call)
    new = {
        "wall", "offset_m", "reinforcement_enabled", "reinforcement_width_m", "reinforcement_extra_m2",
        "reinforcement_roll_m2", "reinforcement_loss_pct", "sand_bulking_pct", "purpose",
        "door_type", "door_side", "door_swing",
    }
    row = db_session.get(ProjectRevision, first["id"])
    assert row
    row.inputs_snapshot = _strip(row.inputs_snapshot, new)
    db_session.commit()
    beam = {**FOOTING["config"], "shape": "VIGA", "purpose": "VERGA", "sand_bulking_pct": 25}
    call("PUT", f"/elements/{ids['Sapatas']}", {"config": beam})
    _restore(call, first)
    project = call("GET")
    extras = project["rooms"][0]["extras_config"]
    assert (extras["openings"][0]["wall"], extras["openings"][0]["offset_m"]) == (None, None)
    assert extras["openings"][0]["width_m"] == 0.8
    assert extras["openings"][0]["door_type"] is None
    assert extras["waterproofing"]["enabled"] and not extras["waterproofing"]["reinforcement_enabled"]
    config = project["elements"][0]["config"]
    assert (config["shape"], config["purpose"], config["sand_bulking_pct"]) == ("SAPATA", None, 0)


def _newer_version(inputs: dict[str, Any]) -> None:
    inputs["version"] = 2


def _unknown_type(inputs: dict[str, Any]) -> None:
    inputs["elements"][1]["element_type"] = "PISCINA"


def _invalid_room(inputs: dict[str, Any]) -> None:
    inputs["rooms"][2]["length_m"] = 0


def _missing_part(inputs: dict[str, Any]) -> None:
    del inputs["elements"]


@pytest.mark.parametrize("damage", [_newer_version, _unknown_type, _invalid_room, _missing_part])
def test_a_snapshot_that_cannot_be_used_is_refused(
    call: Call, ids: dict[str, str], db_session: Session, damage: Callable[[dict[str, Any]], None]
) -> None:
    """Checked before the first change."""
    first = _save(call)
    row = db_session.get(ProjectRevision, first["id"])
    assert row
    inputs = deepcopy(row.inputs_snapshot)
    damage(inputs)
    row.inputs_snapshot = inputs
    db_session.commit()
    before = _rows(db_session, TABLES)
    assert "A obra não foi alterada" in _restore(call, first, 422)["detail"]
    assert _rows(db_session, TABLES) == before


def test_an_element_of_a_newer_version_is_left_alone(call: Call, ids: dict[str, str], db_session: Session) -> None:
    first = _save(call)
    project_id = call("GET")["id"]
    db_session.add(ProjectElement(id="novo", project_id=project_id, element_type="PISCINA", name="Piscina", config={}))
    db_session.commit()
    assert _restore(call, first)["elements"]["removed"] == 0
    kept = db_session.get(ProjectElement, "novo")
    assert kept and kept.element_type == "PISCINA"


def test_an_id_of_another_project_is_not_touched(
    call: Call, client: TestClient, admin_headers: dict[str, str], ids: dict[str, str], db_session: Session
) -> None:
    first = _save(call)
    other = client.post("/api/projects", headers=admin_headers, json={"name": "Outra", "usage_type": "REFORMA"}).json()
    db_session.execute(text("update rooms set project_id = :p where id = :r"), {"p": other["id"], "r": ids["Quarto"]})
    db_session.commit()
    assert _restore(call, first)["rooms"] == {"updated": 2, "recreated": 1, "removed": 0}
    rooms = call("GET")["rooms"]
    assert [r["name"] for r in rooms] == ["Sala", "Quarto", "Banheiro"] and rooms[1]["id"] != ids["Quarto"]
    theirs = db_session.get(Room, ids["Quarto"])
    assert theirs and theirs.project_id == other["id"]


def test_a_simultaneous_restore_answers_409(
    call: Call, ids: dict[str, str], db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without row locks, the unique number still refuses the second one."""
    first = _save(call)
    before = _rows(db_session, ("rooms", "project_elements"))
    calculate = routes.snapshot_materials

    def _overtaken(project: Any, loss: float | None) -> Any:
        values = {"inputs_snapshot": {}, "materials_snapshot": {}, "revision_number": 2}
        db_session.add(ProjectRevision(project_id=project.id, **values))
        db_session.flush()
        return calculate(project, loss)

    monkeypatch.setattr(routes, "snapshot_materials", _overtaken)
    assert "tente de novo" in _restore(call, first, 409)["detail"]
    monkeypatch.undo()
    assert _rows(db_session, ("rooms", "project_elements")) == before


def test_audit(call: Call, ids: dict[str, str], db_session: Session, admin_user: User) -> None:
    first = _save(call)
    _change_everything(call, ids)
    _restore(call, first)
    _empty(call)
    _restore(call, first)
    audit_store.drain()
    events = db_session.scalars(select(AuditEvent).where(AuditEvent.event_type.like("revision%"))).all()
    # The revision saved by itself is in the details, without an event of its own
    assert [e.event_type for e in events] == ["revision_created", "revision_restored", "revision_restored"]
    assert events[1].details == {"revision": 1, "safety_revision": 2, "updated": 3, "recreated": 2, "removed": 3}
    assert events[2].details == {"revision": 1, "updated": 0, "recreated": 5, "removed": 0}
    for event in events[1:]:
        assert (event.status, event.actor_user_id) == ("success", admin_user.id)
        assert (event.resource_type, event.resource_label) == ("project", "Casa")


def test_restoring_requires_the_revision_to_exist(call: Call, ids: dict[str, str]) -> None:
    first = _save(call)
    call("DELETE", f"/revisions/{first['id']}", code=204)
    _restore(call, first, 404)
