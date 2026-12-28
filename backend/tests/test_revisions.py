"""Revisions of a project: frozen measures and materials, compared later with another one or with the present."""

from collections.abc import Callable, Iterator
from copy import deepcopy
from dataclasses import replace
import os
from pathlib import Path
import subprocess
import sys
from typing import Any, get_args

from fastapi.testclient import TestClient
from pydantic import BaseModel
import pytest
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.routes import revisions as routes
from app.core.audit_store import audit_store
from app.core.security import hash_password
from app.models.audit_event import AuditEvent
from app.models.project import Project
from app.models.revision import ProjectRevision
from app.models.user import User
from app.schemas.calculation import Opening
from app.schemas.element import ConcreteConfig
from app.schemas.roof import RoofConfig
from app.schemas.room import WALL_LABELS, RoomConfigs
from app.services import calculator
from app.services import revisions as service
from app.services.templates import PROJECT_TEMPLATES

BACKEND = Path(__file__).resolve().parents[1]
Call = Callable[..., Any]

ROOM = {
    "name": "Quarto", "width_m": 3.0, "length_m": 4.0, "ceiling_height_m": 2.5,
    "masonry_config": {"enabled": True, "block_type": "CERAMICO_14x19x19"},
    "extras_config": {
        "openings": [{"kind": "porta", "width_m": 0.8, "height_m": 2.1, "wall": "INFERIOR", "offset_m": 0.4}]
    },
}
FOOTING = {
    "element_type": "CONCRETO",
    "name": "Sapatas",
    "config": {"shape": "SAPATA", "quantity": 4, "length_m": 0.8, "width_m": 0.8, "height_m": 0.5},
}
ROOF = {"element_type": "TELHADO", "name": "Cobertura", "config": {"system": "CERAMICA"}}


@pytest.fixture
def project(client: TestClient, admin_headers: dict[str, str]) -> dict[str, Any]:
    body = {
        "name": "Casa", "usage_type": "REFORMA", "address": "Rua Sigilosa, 10", "technical_responsible": "Eng. Reservado",
        "notes": "Anotação privada", "art_rrt_number": "ART-999",
    }
    created = client.post("/api/projects", headers=admin_headers, json=body).json()
    room = client.post(f"/api/projects/{created['id']}/rooms", headers=admin_headers, json=ROOM)
    assert room.status_code == 201
    return {"id": created["id"], "room": room.json()["id"]}


@pytest.fixture
def call(client: TestClient, admin_headers: dict[str, str], project: dict[str, Any], db_session: Session) -> Call:
    def _call(method: str, path: str = "/revisions", body: Any = None, code: int = 200) -> Any:
        db_session.expire_all()  # the tests share one session; the application opens one per request
        response = client.request(method, f"/api/projects/{project['id']}{path}", headers=admin_headers, json=body)
        assert response.status_code == code, response.text
        return None if code == 204 else response.json()

    return _call


def _save(call: Call, **body: Any) -> dict[str, Any]:
    return call("POST", body=body, code=201)


def _compare(call: Call, revision: dict[str, Any], against: str = "current") -> dict[str, Any]:
    return call("GET", f"/revisions/{revision['id']}/compare?against={against}")


def _nothing_changed(result: dict[str, Any]) -> bool:
    rows = result["materials"]["rows"]
    return (
        bool(rows)
        and result["rooms"] == result["elements"] == []
        and all(r["same_product"] and r["difference"] == 0 and r["a"] == r["b"] for r in rows)
        and all(stage["changed"] == 0 for stage in result["materials"]["stages"])
    )


# --- Save, list and delete ---


def test_save_and_list(call: Call) -> None:
    assert call("GET") == {"limit": 25, "revisions": []}
    first = _save(call)
    second = _save(call, note="  Antes da\n\tampliação \x00 ")
    assert (first["revision_number"], first["note"]) == (1, None)
    assert (second["revision_number"], second["note"]) == (2, "Antes da ampliação")
    assert (first["room_count"], first["element_count"], first["item_count"]) == (1, 0, 3)
    listed = call("GET")
    assert listed["revisions"] == [second, first]
    assert second["created_at"].endswith(("Z", "+00:00"))
    # Light: not a word of the snapshots
    assert set(first) == {
        "id", "revision_number", "note", "global_loss_pct", "created_at", "room_count", "element_count", "item_count",
    }


def test_the_list_does_not_read_the_snapshots(call: Call, db_session: Session) -> None:
    _save(call)
    db_session.expunge_all()
    call("GET")
    loaded = db_session.scalars(select(ProjectRevision)).one()
    assert {"inputs_snapshot", "materials_snapshot"} <= inspect(loaded).unloaded


@pytest.mark.parametrize("note", ["", "   ", "\n\t"])
def test_blank_note_is_no_note(call: Call, note: str) -> None:
    assert _save(call, note=note)["note"] is None


@pytest.mark.parametrize(
    "body", [{"note": "x" * 121}, {"note": 5}, {"global_loss_pct": 51}, {"global_loss_pct": -1}, {"rooms": []}]
)
def test_invalid_bodies(call: Call, body: dict[str, Any]) -> None:
    call("POST", body=body, code=422)
    assert call("GET")["revisions"] == []


def test_limit_and_numbers(call: Call) -> None:
    saved = [_save(call) for _ in range(25)]
    assert [r["revision_number"] for r in saved] == list(range(1, 26))
    refused = call("POST", body={"note": "Mais uma"}, code=409)
    assert "25 revisões" in refused["detail"] and "Exclua uma revisão antiga" in refused["detail"]
    assert len(call("GET")["revisions"]) == 25  # nothing goes away by itself
    call("DELETE", f"/revisions/{saved[0]['id']}", code=204)
    assert _save(call)["revision_number"] == 26  # the number 1 is not used again
    call("POST", body={}, code=409)


def test_simultaneous_saves_answer_409(
    call: Call, project: dict[str, Any], db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    calculate = routes.snapshot_materials

    def _overtaken(*args: Any) -> Any:
        """Another save finishes after this one has read the last number."""
        values = {"inputs_snapshot": {}, "materials_snapshot": {}, "revision_number": 1}
        db_session.add(ProjectRevision(project_id=project["id"], **values))
        db_session.flush()
        return calculate(*args)

    monkeypatch.setattr(routes, "snapshot_materials", _overtaken)
    assert "tente de novo" in call("POST", body={}, code=409)["detail"]
    monkeypatch.undo()
    assert _save(call)["revision_number"] == 1  # the session is still usable


def test_a_project_without_anything_has_nothing_to_save(call: Call, project: dict[str, Any]) -> None:
    call("DELETE", f"/rooms/{project['room']}", code=204)
    assert "Cadastre" in call("POST", body={}, code=409)["detail"]
    call("POST", "/elements", FOOTING, 201)
    assert _save(call)["element_count"] == 1


def test_detail_and_delete(call: Call) -> None:
    call("POST", "/elements", FOOTING, 201)
    saved = _save(call, note="Primeira")
    detail = call("GET", f"/revisions/{saved['id']}")
    assert detail["project_name"] == "Casa" and detail["note"] == "Primeira"
    assert [(r["name"], r["kind"], r["measures"]) for r in detail["rooms"]] == [
        ("Quarto", "Ambiente", "3,00 × 4,00 × 2,50 m")
    ]
    assert [(e["name"], e["kind"], e["measures"]) for e in detail["elements"]] == [
        ("Sapatas", "Concreto", "0,80 × 0,80 × 0,50 m × 4 un (1,28 m³)")
    ]
    listed = call("GET", "/shopping-list")["items"]
    assert [(m["item_key"], m["quantity"]) for m in detail["materials"]] == [
        (i["item_key"], i["quantity"]) for i in listed
    ]
    call("DELETE", f"/revisions/{saved['id']}", code=204)
    for method in ("GET", "DELETE"):
        call(method, f"/revisions/{saved['id']}", code=404)
    call("GET", f"/revisions/{saved['id']}/compare?against=current", code=404)


# --- Comparison ---


def test_a_revision_is_the_same_as_itself_and_as_an_untouched_project(call: Call) -> None:
    for element in (FOOTING, ROOF):
        call("POST", "/elements", element, 201)
    first = _save(call)
    same = _compare(call, first, first["id"])
    assert _nothing_changed(same) and same["a"] == same["b"] == first
    current = _compare(call, first)
    assert _nothing_changed(current)
    assert (current["b"]["id"], current["b"]["revision_number"], current["b"]["created_at"]) == (None, None, None)
    assert _nothing_changed(_compare(call, first, _save(call)["id"]))


@pytest.mark.parametrize("slug", PROJECT_TEMPLATES)
def test_every_template_is_the_same_as_itself(client: TestClient, admin_headers: dict[str, str], slug: str) -> None:
    created = client.post(f"/api/templates/{slug}/clone", headers=admin_headers, json={"name": "Modelo"})
    assert created.status_code == 201, created.text
    url = f"/api/projects/{created.json()['id']}/revisions"
    saved = client.post(url, headers=admin_headers, json={}).json()
    assert _nothing_changed(client.get(f"{url}/{saved['id']}/compare?against=current", headers=admin_headers).json())


def test_the_revision_keeps_the_old_values(call: Call, project: dict[str, Any], db_session: Session) -> None:
    first = _save(call)
    stored = select(ProjectRevision.inputs_snapshot, ProjectRevision.materials_snapshot).where(
        ProjectRevision.id == first["id"]
    )
    frozen = deepcopy(tuple(db_session.execute(stored).one()))
    changed = deepcopy(ROOM)
    changed["name"], changed["length_m"] = "Suíte", 5.0
    changed["masonry_config"]["block_type"] = "CONCRETO_14x19x39"
    changed["extras_config"]["openings"][0]["offset_m"] = 1.0
    call("PUT", f"/rooms/{project['room']}", changed)
    call("POST", "/elements", FOOTING, 201)
    second = _save(call)

    for against in ("current", second["id"]):
        result = _compare(call, first, against)
        (room,) = result["rooms"]
        assert (room["status"], room["name"], room["kind"]) == ("changed", "Suíte", "Ambiente")
        assert [(c["field"], c["a"], c["b"]) for c in room["changes"]] == [
            ("Nome", "Quarto", "Suíte"),
            ("Comprimento", "4,00 m", "5,00 m"),
            (
                "Portas e janelas",
                "Porta 0,80 × 2,10 m, parede inferior a 0,40 m",
                "Porta 0,80 × 2,10 m, parede inferior a 1,00 m",
            ),
            ("Alvenaria · Bloco", "Cerâmico 14x19x19", "Concreto 14x19x39"),
        ]
        (element,) = result["elements"]
        assert (element["status"], element["name"], element["changes"]) == ("added", "Sapatas", [])
        rows = {row["key"]: row for row in result["materials"]["rows"]}
        blocks = rows["alvenaria:blocks"]
        # 35 - 1.68 = 33.32 m² x 25, and 40 - 1.68 = 38.32 m² x 12.5, with 10% of loss
        assert (blocks["a"]["quantity"], blocks["b"]["quantity"], blocks["difference"]) == (917, 527, -390)
        assert blocks["a"]["formula"] is None and "un" in blocks["a"]["quantity_text"]
        assert rows["concreto:concrete-cement"]["a"] is None
    # The other way around: the element was not there
    assert _compare(call, second, first["id"])["elements"][0]["status"] == "removed"
    db_session.expire_all()
    assert tuple(db_session.execute(stored).one()) == frozen


def test_a_new_formula_does_not_change_an_old_revision(call: Call, monkeypatch: pytest.MonkeyPatch) -> None:
    first = _save(call)
    before = call("GET", f"/revisions/{first['id']}")
    figures = {key: replace(spec, units_per_m2=50.0) for key, spec in calculator.BLOCK_SPECS.items()}
    monkeypatch.setattr(calculator, "BLOCK_SPECS", figures)
    assert call("GET", f"/revisions/{first['id']}") == before
    blocks = _compare(call, first)["materials"]["rows"][0]
    assert blocks["a"]["quantity"] == 917 and blocks["b"]["quantity"] == 1833


def test_removed_room_and_changed_elements(call: Call, project: dict[str, Any]) -> None:
    concrete = call("POST", "/elements", FOOTING, 201)
    roof = call("POST", "/elements", ROOF, 201)
    first = _save(call)
    call("DELETE", f"/rooms/{project['room']}", code=204)
    call("PUT", f"/elements/{concrete['id']}", {"config": {**FOOTING["config"], "quantity": 6, "supply": "USINADO"}})
    call("PUT", f"/elements/{roof['id']}", {"config": {**ROOF["config"], "slope_pct": 40, "battens_enabled": True}})
    result = _compare(call, first)
    assert [(r["status"], r["name"]) for r in result["rooms"]] == [("removed", "Quarto")]
    changes = {e["name"]: {c["field"]: (c["a"], c["b"]) for c in e["changes"]} for e in result["elements"]}
    assert changes == {
        "Sapatas": {
            "Medidas": ("0,80 × 0,80 × 0,50 m × 4 un (1,28 m³)", "0,80 × 0,80 × 0,50 m × 6 un (1,92 m³)"),
            "Fornecimento": ("Virado em obra", "Usinado"),
        },
        "Cobertura": {
            "Medidas": ("10,00 × 6,00 m (80,39 m² inclinados)", "10,00 × 6,00 m (82,93 m² inclinados)"),
            "Inclinação": ("30%", "40%"),
            "Ripas": ("Não", "Sim"),
        },
    }


def test_modules_turned_on_and_off(call: Call, project: dict[str, Any]) -> None:
    first = _save(call)
    changed = deepcopy(ROOM)
    # Off on both sides: another block or another paint is not a change
    changed["painting_config"] = {"enabled": False, "coats": 5}
    changed["masonry_config"]["enabled"] = False
    changed["extras_config"]["waterproofing"] = {"enabled": True, "system": "MANTA_ASFALTICA"}
    call("PUT", f"/rooms/{project['room']}", changed)
    (room,) = _compare(call, first)["rooms"]
    assert room["changes"] == [
        {"field": "Alvenaria", "a": "Ligado", "b": "Desligado"},
        {"field": "Impermeabilização", "a": "Desligado", "b": "Ligado"},
    ]
    second = _save(call)
    changed["extras_config"]["waterproofing"] |= {"sheet": {"roll_area_m2": 15}, "polymer": {"package_kg": 5}}
    call("PUT", f"/rooms/{project['room']}", changed)
    (room,) = _compare(call, second)["rooms"]
    assert room["changes"] == [{"field": "Impermeabilização · Manta asfáltica · Rolo", "a": "10 m²", "b": "15 m²"}]


def _strip(data: Any, names: set[str]) -> Any:
    if isinstance(data, dict):
        return {key: _strip(value, names) for key, value in data.items() if key not in names}
    return [_strip(value, names) for value in data] if isinstance(data, list) else data


def test_mesh_bulking_and_purpose(call: Call, project: dict[str, Any], db_session: Session) -> None:
    beam = {**FOOTING, "config": {**FOOTING["config"], "shape": "VIGA"}}
    element = call("POST", "/elements", beam, 201)
    room = f"/rooms/{project['room']}"
    call("PUT", room, {**ROOM, "extras_config": {"waterproofing": {"enabled": True}}})
    revision = _save(call)

    # As if it had been saved by the version before these settings
    new = {
        "purpose", "sand_bulking_pct", "reinforcement_enabled", "reinforcement_width_m", "reinforcement_extra_m2",
        "reinforcement_roll_m2", "reinforcement_loss_pct",
    }
    row = db_session.get(ProjectRevision, revision["id"])
    assert row
    old = _strip(row.inputs_snapshot, new)
    assert old != row.inputs_snapshot
    row.inputs_snapshot = old
    db_session.commit()
    assert _nothing_changed(_compare(call, revision))

    call("PUT", room, {**ROOM, "extras_config": {"waterproofing": {"enabled": True, "reinforcement_enabled": True}}})
    config = {**beam["config"], "purpose": "VERGA", "sand_bulking_pct": 25}
    call("PUT", f"/elements/{element['id']}", {**beam, "config": config})
    result = _compare(call, revision)
    text = str([result["rooms"], result["elements"]])
    for expected in ("Tela de reforço", "Verga ou contraverga", "Inchamento da areia", "25%"):
        assert expected in text
    [mesh] = [r["b"] for r in result["materials"]["rows"] if r["a"] is None]
    assert mesh["material"] == "Tela de reforço (poliéster/véu)"

    # With the mesh on both sides, its settings are compared too
    revision = _save(call)
    assert _nothing_changed(_compare(call, revision))
    wider = {"enabled": True, "reinforcement_enabled": True, "reinforcement_width_m": 0.5}
    call("PUT", room, {**ROOM, "extras_config": {"waterproofing": wider}})
    [change] = _compare(call, revision)["rooms"][0]["changes"]
    assert (change["field"], change["a"], change["b"]) == (
        "Impermeabilização · Largura da faixa de tela", "0,2 m", "0,5 m"
    )


def test_a_wall(call: Call, project: dict[str, Any]) -> None:
    wall = {"name": "Muro", "surface_type": "MURO", "length_m": 20, "ceiling_height_m": 2}
    created = call("POST", "/rooms", wall, 201)
    first = _save(call)
    call("PUT", f"/rooms/{created['id']}", {**wall, "length_m": 22, "openings_area_m2": 3})
    (part,) = _compare(call, first)["rooms"]
    assert (part["kind"], part["measures"]) == ("Muro", "22,00 × 2,00 m")
    assert part["changes"] == [
        {"field": "Extensão", "a": "20,00 m", "b": "22,00 m"}, {"field": "Área de vãos", "a": "0,00 m²", "b": "3,00 m²"},
    ]


def test_the_current_state_uses_the_loss_of_the_revision(call: Call) -> None:
    with_loss = _save(call, global_loss_pct=0)
    without = _save(call)
    assert (with_loss["global_loss_pct"], without["global_loss_pct"]) == (0, None)
    current = _compare(call, with_loss)
    assert _nothing_changed(current) and current["b"]["global_loss_pct"] == 0
    between = _compare(call, with_loss, without["id"])
    assert between["rooms"] == [] and between["materials"]["rows"][0]["difference"] == 917 - 833


@pytest.mark.parametrize("query", ["", "?against=", f"?against={'x' * 37}"])
def test_against_is_required(call: Call, query: str) -> None:
    call("GET", f"/revisions/{_save(call)['id']}/compare{query}", code=422)


def _settings(schema: type[BaseModel]) -> Iterator[str]:
    for name, field in schema.model_fields.items():
        nested = [t for t in (field.annotation, *get_args(field.annotation)) if isinstance(t, type)]
        nested = [t for t in nested if issubclass(t, BaseModel)]
        yield name
        for inner in nested:
            yield from _settings(inner)


def test_every_setting_has_a_label() -> None:
    """A new setting without a label would show its internal name on the screen."""
    known = service._FIELDS.keys() | service._GROUPS.keys()
    described_apart = {
        "enabled", "extras_config", "openings", "openings_source", "shape", "area_m2", "length_m", "height_m", "volume_m3",
        *Opening.model_fields,
    }
    for schema in (RoomConfigs, ConcreteConfig, RoofConfig):
        missing = set(_settings(schema)) - known - described_apart
        assert not missing, schema.__name__


def _codes(schema: type[BaseModel]) -> Iterator[str]:
    def literals(annotation: Any) -> Iterator[Any]:
        for arg in get_args(annotation):
            yield from [arg] if isinstance(arg, str) else literals(arg)

    for name, field in schema.model_fields.items():
        if name not in ("extras_config",):
            yield from literals(field.annotation)
        for inner in (field.annotation, *get_args(field.annotation)):
            if isinstance(inner, type) and issubclass(inner, BaseModel):
                yield from _codes(inner)


def test_every_option_has_a_text() -> None:
    readable = {"ST", "RU", "RF", "LISTA", "MANUAL", *WALL_LABELS}
    for schema in (RoomConfigs, ConcreteConfig, RoofConfig):
        codes = {c for c in _codes(schema) if c.isupper() and not c.startswith("AC-")}
        assert codes <= service._VALUES.keys() | readable, schema.__name__


# --- The rest of the project ---


def test_a_copy_starts_without_revisions(client: TestClient, admin_headers: dict[str, str], call: Call) -> None:
    _save(call)
    copy = call("POST", "/duplicate", code=201)
    url = f"/api/projects/{copy['id']}/revisions"
    assert client.get(url, headers=admin_headers).json()["revisions"] == []
    assert client.post(url, headers=admin_headers, json={}).json()["revision_number"] == 1


def test_outputs_do_not_change(client: TestClient, admin_headers: dict[str, str], call: Call, project: Any) -> None:
    def outputs() -> tuple[Any, ...]:
        csv = client.get(f"/api/projects/{project['id']}/export/csv", headers=admin_headers).content.decode("utf-8-sig")
        lines = csv.splitlines()
        table = lines[next(i for i, line in enumerate(lines) if line.startswith("Categoria;")) :]
        return call("GET", ""), call("GET", "/shopping-list"), call("GET", "/purchases"), table

    before = outputs()
    _compare(call, _save(call))
    assert outputs() == before
    assert len(before[3][0].split(";")) == 6
    assert client.get(f"/api/projects/{project['id']}/export/pdf", headers=admin_headers).status_code == 200


def test_deleting_the_project_deletes_its_revisions(call: Call, db_session: Session) -> None:
    db_session.execute(text("PRAGMA foreign_keys=ON"))  # PostgreSQL always enforces them
    _save(call)
    _save(call)
    call("DELETE", "", code=204)
    assert db_session.scalar(text("select count(*) from project_revisions")) == 0


def test_without_the_migration_only_the_revisions_fail(call: Call, db_session: Session) -> None:
    db_session.execute(text("DROP TABLE project_revisions"))
    db_session.commit()
    for path in ("", "/shopping-list", "/purchases"):
        call("GET", path)
    call("POST", "/duplicate", code=201)
    with pytest.raises(Exception, match="project_revisions"):
        call("GET")
    db_session.rollback()
    call("DELETE", "", code=204)


# --- Access, privacy and audit ---


def _other_user(client: TestClient, db: Session) -> dict[str, str]:
    db.add(User(email="outra@example.com", full_name="Outra Pessoa", hashed_password=hash_password("OutraSenha123!")))
    db.commit()
    login = client.post("/api/auth/login", json={"email": "outra@example.com", "password": "OutraSenha123!"})
    client.cookies.clear()
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_access(
    client: TestClient, admin_headers: dict[str, str], call: Call, project: dict[str, Any], db_session: Session
) -> None:
    saved = _save(call)["id"]
    base = f"/api/projects/{project['id']}/revisions"
    requests = [
        ("GET", base), ("POST", base), ("GET", f"{base}/{saved}"), ("DELETE", f"{base}/{saved}"),
        ("GET", f"{base}/{saved}/compare?against=current"), ("POST", f"{base}/{saved}/restore"),
    ]
    other = _other_user(client, db_session)
    client.cookies.clear()
    for method, url in requests:
        body = {} if method == "POST" else None
        assert client.request(method, url, json=body).status_code == 401
        assert client.request(method, url, json=body, headers=other).status_code == 403
        if method != "GET":
            foreign = {**admin_headers, "Origin": "https://outro-site.example"}
            assert client.request(method, url, json=body, headers=foreign).status_code == 403

    # Through a project of their own, someone else's revision does not exist; nor does one of another project
    for headers in (other, admin_headers):
        mine = client.post("/api/projects", headers=headers, json={"name": "Outra", "usage_type": "REFORMA"}).json()["id"]
        assert client.post(f"/api/projects/{mine}/rooms", headers=headers, json=ROOM).status_code == 201
        own = client.post(f"/api/projects/{mine}/revisions", headers=headers, json={}).json()["id"]
        url = f"/api/projects/{mine}/revisions"
        for method, path in (
            ("GET", f"/{saved}"), ("DELETE", f"/{saved}"), ("GET", f"/{saved}/compare?against=current"),
            ("GET", f"/{own}/compare?against={saved}"), ("POST", f"/{saved}/restore"),
        ):
            assert client.request(method, url + path, headers=headers).status_code == 404
    assert call("GET")["revisions"][0]["id"] == saved


def test_nothing_private_in_the_snapshot(call: Call, db_session: Session, admin_user: User) -> None:
    saved = _save(call)
    row = db_session.scalars(select(ProjectRevision)).one()
    assert set(row.inputs_snapshot) == {"version", "project", "rooms", "elements"}
    assert row.inputs_snapshot["project"] == {"name": "Casa", "usage_type": "REFORMA"}
    everything = str(
        [row.inputs_snapshot, row.materials_snapshot, call("GET"), call("GET", f"/revisions/{saved['id']}")]
    ).lower()
    private = [admin_user.email, admin_user.id, admin_user.full_name, "sigilosa", "reservado", "privada", "art-999"]
    for word in (*private, "password", "senha", "hash", "token", "totp", "logo", "owner"):
        assert word.lower() not in everything, word


def test_audit(call: Call, db_session: Session, project: dict[str, Any], admin_user: User) -> None:
    saved = _save(call, note="Nota particular")
    _compare(call, saved)
    call("DELETE", f"/revisions/{saved['id']}", code=204)
    call("DELETE", f"/revisions/{saved['id']}", code=404)
    audit_store.drain()
    events = db_session.scalars(select(AuditEvent).where(AuditEvent.event_type.like("revision%"))).all()
    assert [e.event_type for e in events] == ["revision_created", "revision_deleted"]
    for event in events:
        assert (event.status, event.actor_user_id) == ("success", admin_user.id)
        assert (event.resource_type, event.resource_id, event.resource_label) == ("project", project["id"], "Casa")
        assert event.details == {"revision": 1, "rooms": 1, "elements": 0, "items": 3}


# --- Migration ---


def test_migration_up_down_and_up(tmp_path: Path) -> None:
    """In a file of its own; the same is done by hand on PostgreSQL before each release."""
    url = f"sqlite:///{tmp_path}/m.db"
    engine = create_engine(url)

    def alembic(*args: str) -> None:
        environment = {**os.environ, "DATABASE_URL": url, "PYTHONDONTWRITEBYTECODE": "1"}
        subprocess.run(
            [sys.executable, "-m", "alembic", *args], cwd=BACKEND, env=environment, check=True, capture_output=True
        )

    def tables() -> set[str]:
        return set(inspect(engine).get_table_names())

    alembic("upgrade", "0007_project_elements")
    before = tables()
    alembic("upgrade", "0008_project_revisions")
    assert tables() - before == {"project_revisions"}
    alembic("downgrade", "-1")
    assert tables() == before
    alembic("upgrade", "head")

    found = inspect(engine)
    model = ProjectRevision.__table__
    columns = {c["name"]: (str(c["type"]), c["nullable"]) for c in found.get_columns("project_revisions")}
    assert columns == {c.name: (c.type.compile(engine.dialect), c.nullable) for c in model.columns}
    (key,) = found.get_foreign_keys("project_revisions")
    assert (key["referred_table"], key["constrained_columns"]) == ("projects", ["project_id"])
    assert key["options"] == {"ondelete": "CASCADE"}
    assert [i["column_names"] for i in found.get_indexes("project_revisions")] == [["project_id"]]
    (unique,) = found.get_unique_constraints("project_revisions")
    assert unique["column_names"] == ["project_id", "revision_number"]

    with Session(engine) as db:
        db.execute(text("PRAGMA foreign_keys=ON"))
        db.add(User(id="u", email="u@example.com", full_name="U", hashed_password="x"))
        db.flush()
        db.add(Project(id="p", owner_id="u", name="Obra"))
        db.flush()
        snapshots = {"inputs_snapshot": {}, "materials_snapshot": {}}
        db.add(ProjectRevision(project_id="p", revision_number=1, **snapshots))
        db.commit()
        db.add(ProjectRevision(project_id="p", revision_number=1, **snapshots))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        db.execute(text("PRAGMA foreign_keys=ON"))
        db.execute(text("delete from projects"))
        assert db.scalar(text("select count(*) from project_revisions")) == 0


def test_the_kind_of_door_is_described_only_when_chosen(call: Call, project: dict[str, str]) -> None:
    first = _save(call)
    changed = deepcopy(ROOM)
    changed["extras_config"]["openings"][0] |= {"door_type": "CORRER", "door_side": "FIM", "door_swing": "FORA"}
    call("PUT", f"/rooms/{project['room']}", changed)
    (room,) = _compare(call, first, "current")["rooms"]
    before = "Porta 0,80 × 2,10 m, parede inferior a 0,40 m"
    assert [(c["a"], c["b"]) for c in room["changes"]] == [
        (before, f"{before}, de correr, lado direito ou de baixo, para fora")
    ]
