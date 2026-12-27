"""Openings list, baseboards, thresholds and window sills, all kept in `rooms.extras_config`."""

import csv
import io
from typing import Any

from fastapi.testclient import TestClient
import pytest

from app.models.project import Project
from app.models.room import Room
from app.schemas.calculation import MAX_OPENINGS, ShoppingListItem
from app.services.aggregator import build_shopping_list
from app.services.calculator import calculate_room

PROJECT = Project(id="p", owner_id="u", name="Casa", usage_type="REFORMA")
# Perimeter 14 m, 37,80 m² of walls
SIZE = {"width_m": 3.0, "length_m": 4.0, "ceiling_height_m": 2.7}
DOOR = {"kind": "porta", "width_m": 0.8, "height_m": 2.1, "quantity": 2}
WINDOW = {"kind": "janela", "width_m": 1.2, "height_m": 1.0}
MODULES = {
    "masonry_config": {"enabled": True},
    "plaster_config": {"enabled": True, "contrapiso": {"enabled": True}},
    "tiling_config": {"enabled": True, "wall_enabled": True, "wall_tile_height_m": 1.5},
    "painting_config": {"enabled": True},
}
BAR = "rodapes-soleiras:baseboard:barra:7.0:2.4"


def _extras(*openings: dict[str, Any], source: str = "LISTA", **finishes: Any) -> dict[str, Any]:
    """`finishes` holds only what is on: baseboard, threshold and sill start off here."""
    groups = {name: {"enabled": name in finishes, **finishes.get(name, {})} for name in ("baseboard", "threshold", "sill")}
    return {
        "openings": list(openings), "openings_source": source,
        "finishes": {"enabled": bool(finishes), **groups},
    }


def _items(*extras: Any, loss: float | None = None) -> dict[str | None, ShoppingListItem]:
    rooms = [
        Room(id=str(i), project_id="p", name=f"Sala {i}", surface_type="AMBIENTE", openings_area_m2=3.2, **SIZE, extras_config=e)
        for i, e in enumerate(extras)
    ]
    return {item.item_key: item for item in build_shopping_list(PROJECT, rooms, loss).items}


# --- Openings -----------------------------------------------------------------------------


@pytest.mark.parametrize("extras", [None, {}, {"openings": []}, {"openings": [], "openings_source": "MANUAL"}])
def test_without_a_list_nothing_changes(extras: dict[str, Any] | None) -> None:
    before = calculate_room(**SIZE, openings_area_m2=3.2, **MODULES)
    assert calculate_room(**SIZE, openings_area_m2=3.2, **MODULES, extras_config=extras) == before
    assert before.geometry.openings_area_m2 == 3.2 and before.finishes is None


def test_the_list_replaces_the_manual_area_in_every_module() -> None:
    """2 × 0,80 × 2,10 + 1,20 × 1,00 = 4,56 m², and not 3,2 + 4,56."""
    listed = calculate_room(**SIZE, openings_area_m2=3.2, **MODULES, extras_config=_extras(DOOR, WINDOW))
    assert listed.geometry.openings_area_m2 == 4.56
    assert listed.geometry.net_wall_area_m2 == 33.24
    assert listed == calculate_room(**SIZE, openings_area_m2=4.56, **MODULES)


def test_the_list_may_leave_the_manual_area_in_use() -> None:
    extras = _extras(DOOR, source="MANUAL", baseboard={})
    room = calculate_room(**SIZE, openings_area_m2=3.2, extras_config=extras)
    assert room.geometry.openings_area_m2 == 3.2
    assert room.finishes and room.finishes.baseboard
    assert room.finishes.baseboard.net_length_m == 12.4  # the doors still count for the baseboard


# --- Baseboard ----------------------------------------------------------------------------


def test_bars_with_listed_doors_show_the_whole_sum() -> None:
    item = _items(_extras(DOOR, WINDOW, baseboard={}))[BAR]
    assert (item.material, item.quantity, item.unit) == ("Rodapé de 7 cm de altura", 6.0, "barras 2,40 m")
    assert item.specification == "Barra de 2,40 m (comprimento estimado: 13,64 m)"
    assert item.stage == "RODAPES_SOLEIRAS" and item.calculation
    parcel = item.calculation.parcels[0]
    assert parcel.formula == "(14,00 m − 1,60 m de portas) × 1,1 = 13,64 m"
    assert (parcel.terms[0].base_type, parcel.terms[0].base_quantity, parcel.unit) == ("linear", 12.4, "m")
    assert item.calculation.rounding == (
        "13,64 m ÷ 2,4 m = 5,6833 → 6 barras, arredondado para cima no total da obra"
    )


@pytest.mark.parametrize(
    ("config", "bars"),
    [
        ({"loss_pct": 0, "bar_length_m": 2.0}, 7),  # 14 ÷ 2, exact
        ({"loss_pct": 0, "bar_length_m": 2.4}, 6),  # 5,83
        ({"loss_pct": 10, "bar_length_m": 2.2}, 7),  # 15,4 ÷ 2,2: float noise does not add a bar
        ({"loss_pct": 10.5, "bar_length_m": 2.2}, 8),
        ({"loss_pct": 10, "bar_length_m": 2.4, "doors_width_m": 1.6}, 6),
        ({"loss_pct": 0, "bar_length_m": 2.4, "doors_width_m": 2.0}, 5),
    ],
)
def test_bars_round_up(config: dict[str, Any], bars: int) -> None:
    [item] = _items(_extras(baseboard=config)).values()
    assert item.quantity == bars


def test_manual_doors_are_ignored_when_the_list_has_doors() -> None:
    def baseboard(*openings: dict[str, Any], doors: float) -> Any:
        extras = _extras(*openings, baseboard={"doors_width_m": doors})
        finishes = calculate_room(**SIZE, extras_config=extras).finishes
        return finishes and finishes.baseboard

    listed, manual, none = baseboard(DOOR, doors=5), baseboard(WINDOW, doors=0.9), baseboard(doors=0)
    assert [(b.doors_source, b.doors_width_m, b.net_length_m) for b in (listed, manual, none)] == [
        ("LISTA", 1.6, 12.4), ("MANUAL", 0.9, 13.1), ("NENHUM", 0.0, 14.0),
    ]


def test_bars_round_once_for_the_whole_project() -> None:
    extras = _extras(baseboard={"loss_pct": 0, "bar_length_m": 4})
    [item] = _items(extras, extras).values()
    assert item.quantity == 7  # 28 ÷ 4; room by room, 3,5 bars would become 4 + 4
    assert item.calculation and [p.subtotal for p in item.calculation.parcels] == [14.0, 14.0]


def test_a_different_height_length_or_unit_is_another_product() -> None:
    items = _items(
        _extras(baseboard={}), _extras(baseboard={"bar_length_m": 3}), _extras(baseboard={"height_cm": 10}),
        _extras(baseboard={"unit": "METRO"}),
    )
    assert set(items) == {
        BAR, "rodapes-soleiras:baseboard:barra:7.0:3.0", "rodapes-soleiras:baseboard:barra:10.0:2.4",
        "rodapes-soleiras:baseboard:metro:7.0",
    }
    meters = items["rodapes-soleiras:baseboard:metro:7.0"]
    assert (meters.quantity, meters.unit) == (15.4, "m")


def test_a_wall_has_no_baseboard_and_doors_wider_than_the_room_leave_none() -> None:
    wall = calculate_room(0.14, 10.0, 2.0, surface_type="MURO", extras_config=_extras(baseboard={}))
    assert wall.finishes is None
    assert _items(_extras(baseboard={"doors_width_m": 50})) == {}


# --- Thresholds and sills -----------------------------------------------------------------


def test_thresholds_follow_the_doors() -> None:
    wide = {"kind": "porta", "width_m": 0.9, "height_m": 2.1, "label": "Entrada"}
    items = _items(_extras(DOOR, wide, WINDOW, threshold={}))
    assert [(i.material, i.quantity, i.unit) for i in items.values()] == [
        ("Soleira de 0,80 m × 15 cm", 2.0, "un"), ("Soleira de 0,90 m × 15 cm", 1.0, "un"),
    ]
    by_label = items["rodapes-soleiras:threshold:un:15.0:0.9"].calculation
    assert by_label and by_label.parcels[0].terms[0].label == "Entrada (0,90 m)"
    assert by_label.parcels[0].formula == "1 un × 1 = 1 un"

    [meters] = _items(_extras(DOOR, wide, threshold={"unit": "METRO", "loss_pct": 10})).values()
    assert (meters.material, meters.quantity, meters.unit) == ("Soleira de 15 cm de largura", 2.75, "m")
    assert meters.calculation and meters.calculation.parcels[0].formula == (
        "(Porta de 0,80 m: 2 un × 0,80 m + Entrada (0,90 m): 1 un × 0,90 m) × 1,1 = 2,75 m"
    )


def test_manual_thresholds_only_without_listed_doors() -> None:
    manual = {"quantity": 3, "width_m": 0.7}
    assert [i.quantity for i in _items(_extras(WINDOW, threshold=manual)).values()] == [3.0]
    assert list(_items(_extras(DOOR, threshold=manual))) == ["rodapes-soleiras:threshold:un:15.0:0.8"]
    assert _items(_extras(threshold={})) == {}


@pytest.mark.parametrize(("side", "length", "text"), [(0.05, "1.3", "1,30"), (0, "1.2", "1,20")])
def test_sills_follow_the_windows_with_and_without_sides(side: float, length: str, text: str) -> None:
    [(key, item)] = _items(_extras(DOOR, {**WINDOW, "quantity": 2}, sill={"side_m": side})).items()
    assert key == f"rodapes-soleiras:sill:un:15.0:{length}"
    assert (item.material, item.quantity, item.unit) == (f"Peitoril de {text} m × 15 cm", 2.0, "un")


def test_sills_by_the_meter_show_the_sides() -> None:
    [item] = _items(_extras(WINDOW, sill={"unit": "METRO"})).values()
    assert item.quantity == 1.3
    assert item.calculation and item.calculation.parcels[0].formula == "1 un × (1,20 + 2 × 0,05) m × 1 = 1,3 m"
    assert _items(_extras(DOOR, sill={})) == {}


def test_the_global_loss_replaces_theirs() -> None:
    extras = _extras(DOOR, baseboard={}, threshold={})
    items = _items(extras, loss=0)
    assert items[BAR].calculation and items[BAR].calculation.unrounded_quantity == 12.4
    changed = _items(extras, loss=10)[BAR].calculation
    assert changed and changed.unrounded_quantity == 13.64  # the bars take the global loss


@pytest.mark.parametrize("quantity", [1, 10])
@pytest.mark.parametrize(("opening", "piece"), [(DOOR, "threshold"), (WINDOW, "sill")])
def test_the_global_loss_leaves_the_pieces_alone(opening: dict[str, Any], piece: str, quantity: int) -> None:
    extras = _extras({**opening, "quantity": quantity}, **{piece: {}})
    [item] = _items(extras, loss=10).values()
    assert (item.quantity, item.unit) == (quantity, "un")
    assert item.calculation and item.calculation.parcels[0].loss_pct == 0

    # Their own loss is still there, and what is bought by the meter takes the global one
    own = _extras({**opening, "quantity": 10}, **{piece: {"loss_pct": 10}})
    assert [i.quantity for i in _items(own, loss=30).values()] == [11]
    meters = _extras({**opening, "quantity": quantity}, **{piece: {"unit": "METRO"}})
    [without], [with_loss] = (list(_items(meters, loss=loss).values()) for loss in (0, 10))
    assert without.calculation and with_loss.calculation
    assert with_loss.calculation.unrounded_quantity == pytest.approx(without.calculation.unrounded_quantity * 1.1)


# --- API, exports and purchases -----------------------------------------------------------


@pytest.fixture
def url(client: TestClient, admin_headers: dict[str, str]) -> str:
    created = client.post("/api/projects", headers=admin_headers, json={"name": "Casa", "usage_type": "REFORMA"})
    return f"/api/projects/{created.json()['id']}"


def _add(client: TestClient, headers: dict[str, str], url: str, extras: Any, code: int = 201) -> Any:
    body = {"name": "Sala", **SIZE, "openings_area_m2": 3.2, "extras_config": extras}
    resp = client.post(f"{url}/rooms", headers=headers, json=body)
    assert resp.status_code == code, resp.text
    return resp.json()


@pytest.mark.parametrize(
    "extras",
    [
        _extras({**DOOR, "width_m": 0}), _extras({**DOOR, "width_m": -1}), _extras({**DOOR, "width_m": 20.1}),
        _extras({**DOOR, "height_m": 0}), _extras({**DOOR, "height_m": 10.1}),
        _extras({**DOOR, "quantity": 0}), _extras({**DOOR, "quantity": 1.5}), _extras({**DOOR, "quantity": 51}),
        _extras({**DOOR, "kind": "portão"}), _extras({**DOOR, "label": "x" * 61}),
        _extras(*[DOOR] * (MAX_OPENINGS + 1)), _extras(source="OUTRA"),
        _extras(baseboard={"bar_length_m": 0}), _extras(baseboard={"bar_length_m": 12.1}),
        _extras(baseboard={"loss_pct": 51}), _extras(baseboard={"doors_width_m": -1}),
        _extras(baseboard={"unit": "PECA"}), _extras(threshold={"quantity": -1}), _extras(sill={"side_m": 0.6}),
    ],
)
def test_api_refuses_invalid_values(
    client: TestClient, admin_headers: dict[str, str], url: str, extras: dict[str, Any]
) -> None:
    _add(client, admin_headers, url, extras, 422)


def test_the_manual_area_survives_the_list(client: TestClient, admin_headers: dict[str, str], url: str) -> None:
    room = _add(client, admin_headers, url, _extras(*[DOOR] * MAX_OPENINGS))
    room_url = f"{url}/rooms/{room['id']}"
    assert room["openings_area_m2"] == 3.2 and room["calculation"]["geometry"]["openings_area_m2"] == 100.8
    # An older screen does not send the field, and must not erase it
    kept = client.put(room_url, headers=admin_headers, json={"name": "Copa"}).json()
    assert len(kept["extras_config"]["openings"]) == MAX_OPENINGS
    cleared = client.put(room_url, headers=admin_headers, json={"extras_config": None}).json()
    assert cleared["extras_config"] is None
    assert cleared["calculation"]["geometry"]["openings_area_m2"] == 3.2


def test_every_output_and_the_purchases(client: TestClient, admin_headers: dict[str, str], url: str) -> None:
    def get(path: str) -> Any:
        resp = client.get(url + path, headers=admin_headers)
        assert resp.status_code == 200
        return resp

    extras = _extras(DOOR, WINDOW, baseboard={}, threshold={}, sill={})
    room = _add(client, admin_headers, url, extras)
    shopping = get("/shopping-list").json()
    assert [s["stage"] for s in shopping["stages"]] == ["RODAPES_SOLEIRAS"]
    text = get("/shopping-list?stage=RODAPES_SOLEIRAS").json()["whatsapp_text"]
    assert "Etapa: *Rodapés, Soleiras e Peitoris*" in text
    assert "- Rodapé de 7 cm de altura: 6 barras de 2,40 m\n" in text
    assert "- Soleira de 0,80 m × 15 cm: 2 un\n- Peitoril de 1,30 m × 15 cm: 1 un\n" in text

    rows = list(csv.reader(io.StringIO(get("/export/csv").content.decode("utf-8-sig")), delimiter=";"))
    table = [row for row in rows if row and row[0] == "Rodapés, Soleiras e Peitoris"]
    assert len(table) == 3 and {len(row) for row in table} == {6}
    assert table[0][3:5] == ["6", "barras 2,40 m"]
    assert get("/export/pdf?stage=RODAPES_SOLEIRAS").content.startswith(b"%PDF-")

    client.post(f"{url}/purchases/start", headers=admin_headers)
    body = {"item_key": BAR, "quantity": "4"}
    summary = client.post(f"{url}/purchases/entries", headers=admin_headers, json=body).json()
    bars = next(i for i in summary["items"] if i["item_key"] == BAR)
    assert (bars["budgeted"], bars["remaining"], bars["status"]) == ("6", "2", "PARCIAL")

    copy = client.post(f"{url}/duplicate", headers=admin_headers).json()
    assert copy["rooms"][0]["extras_config"] == room["extras_config"]
    bought = client.get(f"/api/projects/{copy['id']}/purchases", headers=admin_headers).json()
    assert bought["started_at"] is None and bought["items"] == []


def test_a_single_bar_is_written_in_the_singular() -> None:
    room = Room(
        id="r", project_id="p", name="Nicho", surface_type="AMBIENTE", width_m=0.5, length_m=0.5,
        ceiling_height_m=2.0, openings_area_m2=0.0, extras_config=_extras(baseboard={}),
    )
    text = build_shopping_list(PROJECT, [room]).whatsapp_text
    assert text and "- Rodapé de 7 cm de altura: 1 barra de 2,40 m\n" in text
