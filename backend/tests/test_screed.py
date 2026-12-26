"""Contrapiso: legacy settings, leveling, own loss, and its share and water in the calculation memory."""

from typing import Any

from fastapi.testclient import TestClient
import pytest

from app.models.project import Project
from app.models.room import Room
from app.schemas.calculation import ShoppingListItem, ShoppingListResponse
from app.services.aggregator import build_shopping_list
from app.services.exporter import export_shopping_list_csv, export_shopping_list_pdf

# As saved before the contrapiso had its own fields
LEGACY = {
    "enabled": True,
    "chapisco": {"enabled": True, "thickness_mm": 5.0, "mix": "1:3", "faces": 1},
    "reboco": {"enabled": True, "thickness_mm": 20.0, "mix": "1:6", "faces": 1},
    "contrapiso": {"enabled": True, "thickness_mm": 40.0, "mix": "1:4", "faces": 1},
    "loss_pct": 10.0,
}
ROOM = {
    "name": "Sala", "surface_type": "AMBIENTE", "width_m": 3.0, "length_m": 4.0, "ceiling_height_m": 2.7,
    "openings_area_m2": 3.2,
}
CEMENT = "revestimento-base:plaster-cement"
SAND = "revestimento-base:plaster-sand"
PROJECT = Project(id="p", owner_id="u", name="Casa", usage_type="REFORMA")


def _plaster(**screed: Any) -> dict[str, Any]:
    return {**LEGACY, "contrapiso": {**LEGACY["contrapiso"], **screed}}


def _list(*configs: dict[str, Any], loss: float | None = None) -> ShoppingListResponse:
    rooms = [Room(id=str(i), project_id="p", **ROOM, plaster_config=c) for i, c in enumerate(configs)]
    return build_shopping_list(PROJECT, rooms, loss)


def _items(shopping: ShoppingListResponse) -> dict[str | None, ShoppingListItem]:
    return {item.item_key: item for item in shopping.items}


def test_legacy_settings_keep_the_exact_figures() -> None:
    """Quantities and formulas recorded from the version that had no contrapiso fields."""
    items = _items(_list(LEGACY))
    assert list(items) == [CEMENT, SAND]
    cement, sand = items[CEMENT], items[SAND]
    assert (cement.quantity, cement.unit, cement.specification) == (
        9.0, "sacos 50 kg", "Saco 50 kg (consumo estimado: 442,1 kg)",
    )
    assert (sand.quantity, sand.unit) == (1.66, "m³")
    assert cement.calculation and sand.calculation
    assert cement.calculation.unrounded_quantity == 442.134
    assert sand.calculation.unrounded_quantity == 1.655995
    assert cement.calculation.parcels[0].formula == (
        "(Chapisco: 34,60 m² × 5 mm × 420 kg/m³ + Reboco/Emboço: 34,60 m² × 20 mm × 240 kg/m³"
        " + Contrapiso: 12,00 m² × 40 mm × 340 kg/m³) × 1,1 = 442,134 kg"
    )


def test_defaults_of_the_new_fields_change_nothing() -> None:
    assert _list(_plaster(leveling_mm=0, loss_pct=None)) == _list(LEGACY)


def test_memory_shows_the_contrapiso_apart_from_the_walls() -> None:
    cement = _items(_list(LEGACY))[CEMENT].calculation
    assert cement
    walls, screed = cement.parcels[0].parts
    assert (walls.label, walls.subtotal) == ("Chapisco e Reboco/Emboço", pytest.approx(262.614))
    assert screed.model_dump() == {
        "label": "Contrapiso", "loss_pct": 10.0, "subtotal": 179.52,
        "formula": "12,00 m² × 40 mm × 340 kg/m³ × 1,1 = 179,52 kg",
    }
    assert walls.subtotal + screed.subtotal == pytest.approx(cement.parcels[0].subtotal)


def test_leveling_and_own_loss_change_the_totals() -> None:
    items = _items(_list(_plaster(leveling_mm=15, loss_pct=20)))
    cement, sand = items[CEMENT], items[SAND]
    assert (cement.quantity, sand.quantity) == (11.0, 1.95)  # 531,894 kg and 1,946395 m³
    assert cement.calculation and sand.calculation
    parcel = cement.calculation.parcels[0]
    assert parcel.subtotal == pytest.approx(262.614 + 12 * 0.055 * 340 * 1.2)
    assert [(part.loss_pct, part.formula) for part in parcel.parts] == [
        (10.0, "(Chapisco: 34,60 m² × 5 mm × 420 kg/m³ + Reboco/Emboço: 34,60 m² × 20 mm × 240 kg/m³) × 1,1 = 262,614 kg"),
        (20.0, "12,00 m² × (40 + 15) mm × 340 kg/m³ × 1,2 = 269,28 kg"),
    ]
    # Each demand with its own loss: a single factor would not add up
    assert parcel.formula.endswith("× 1,1 + 12,00 m² × (40 + 15) mm × 340 kg/m³ × 1,2 = 531,894 kg")


def test_contrapiso_alone_uses_its_own_loss() -> None:
    config = {**_plaster(loss_pct=0), "chapisco": {"enabled": False}, "reboco": {"enabled": False}}
    cement = _items(_list(config))[CEMENT].calculation
    assert cement
    parcel = cement.parcels[0]
    assert (parcel.loss_pct, parcel.subtotal, parcel.parts) == (0.0, 163.2, [])
    assert parcel.water_liters == pytest.approx(81.6)


def test_the_global_loss_also_replaces_the_own_loss() -> None:
    assert _items(_list(_plaster(loss_pct=30), loss=5))[CEMENT] == _items(_list(LEGACY, loss=5))[CEMENT]


def test_water_is_only_in_the_memory() -> None:
    shopping = _list(LEGACY, LEGACY)
    items = _items(shopping)
    assert list(items) == [CEMENT, SAND]
    cement, sand = items[CEMENT].calculation, items[SAND].calculation
    assert cement and sand
    assert [p.water_liters for p in cement.parcels] == [pytest.approx(89.76)] * 2
    assert cement.water_note == (
        "Água estimada do contrapiso: 179,5 L na obra (0,5 L por kg de cimento e cal, já com a perda)."
        " Só para referência: não entra na lista de compras."
    )
    assert sand.water_note is None
    csv_text = export_shopping_list_csv(PROJECT, shopping).decode("utf-8-sig")
    assert "gua estimada" not in csv_text and "gua estimada" not in str(shopping.whatsapp_text)
    header = "Categoria;Material;Especificação;Quantidade;Unidade;Embalagem sugerida"
    rows = csv_text.splitlines()
    first = rows.index(header) + 1
    assert [row.count(";") for row in rows[first : first + 2]] == [5, 5]


def test_water_counts_the_lime_and_needs_a_contrapiso() -> None:
    lime = _items(_list(_plaster(mix="1:2:8")))[CEMENT].calculation
    walls = _items(_list(_plaster(enabled=False)))[CEMENT].calculation
    assert lime and walls
    assert lime.parcels[0].water_liters == pytest.approx(12 * 0.04 * (170 + 170) * 1.1 * 0.5)
    assert (walls.parcels[0].water_liters, walls.parcels[0].parts, walls.water_note) == (0, [], None)


def test_pdf_still_renders_with_the_new_fields() -> None:
    config = _plaster(leveling_mm=15, loss_pct=20)
    room = Room(id="r", project_id="p", **ROOM, plaster_config=config)
    assert export_shopping_list_pdf(PROJECT, [room], build_shopping_list(PROJECT, [room])).startswith(b"%PDF-")


@pytest.mark.parametrize(
    "screed", [{"leveling_mm": -1}, {"leveling_mm": 100.5}, {"loss_pct": -0.1}, {"loss_pct": 50.5}, {"loss_pct": "x"}]
)
def test_api_refuses_values_out_of_range(
    client: TestClient, admin_headers: dict[str, str], screed: dict[str, Any]
) -> None:
    project = client.post("/api/projects", headers=admin_headers, json={"name": "Casa", "usage_type": "REFORMA"})
    url = f"/api/projects/{project.json()['id']}/rooms"
    body = {**ROOM, "plaster_config": _plaster(**screed)}
    assert client.post(url, headers=admin_headers, json=body).status_code == 422
