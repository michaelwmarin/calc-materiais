"""Drywall ceiling, kept in `rooms.extras_config`: boards, bars, joints, outputs and purchases."""

import csv
import io
from typing import Any

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.purchase import PurchaseItem
from app.models.room import Room
from app.schemas.calculation import ShoppingListItem, ShoppingListResponse
from app.services.aggregator import build_shopping_list
from app.services.calculator import calculate_room
from app.services.rooms import room_from_template
from app.services.templates import PROJECT_TEMPLATES

PROJECT = Project(id="p", owner_id="u", name="Casa", usage_type="REFORMA")
# Living room: ceiling 20 m², perimeter 18 m. Bathroom: 6 m² and 10 m
LIVING = {"width_m": 4.0, "length_m": 5.0, "ceiling_height_m": 2.7}
BATH = {"width_m": 2.0, "length_m": 3.0, "ceiling_height_m": 2.7}
MODULES = {
    "masonry_config": {"enabled": True},
    "plaster_config": {"enabled": True, "contrapiso": {"enabled": True}},
    "tiling_config": {"enabled": True, "wall_enabled": True},
    "painting_config": {"enabled": True},
}
RU = {"board_type": "RU", "board_size": "120x240", "perimeter_profile": "CANTONEIRA"}
KEY = "forro-drywall:"
ST_BOARD, RU_BOARD = f"{KEY}drywall-board:st:120x180", f"{KEY}drywall-board:ru:120x240"
TABICA, CORNER = f"{KEY}drywall-perimeter:tabica:3.0", f"{KEY}drywall-perimeter:cantoneira:3.0"
F530, HANGER, SCREW = f"{KEY}drywall-f530:3.0", f"{KEY}drywall-hanger", f"{KEY}drywall-screw"
TAPE, COMPOUND = f"{KEY}drywall-tape:50.0", f"{KEY}drywall-compound:15.0"
# One board, one bar of each profile, one roll and one pail
SINGLE = {"loss_pct": 0, "perimeter_bar_m": 6, "f530_m_m2": 1}
SINGLE_SIZE = {"width_m": 1.2, "length_m": 1.8, "ceiling_height_m": 2.7}


def _extras(**config: Any) -> dict[str, Any]:
    return {"drywall_ceiling": {"enabled": True, **config}}


def _list(*rooms: tuple[dict[str, float], Any], loss: float | None = None, **modules: Any) -> ShoppingListResponse:
    stored = [
        Room(
            id=str(i), project_id="p", name=f"Sala {i}", surface_type="AMBIENTE", openings_area_m2=0.0,
            **size, extras_config=extras, **modules,
        )
        for i, (size, extras) in enumerate(rooms)
    ]
    return build_shopping_list(PROJECT, stored, loss)


def _items(*rooms: tuple[dict[str, float], Any], loss: float | None = None) -> dict[str | None, ShoppingListItem]:
    return {i.item_key: i for i in _list(*rooms, loss=loss).items}


def _bought(items: dict[str | None, ShoppingListItem]) -> dict[str | None, tuple[float, str]]:
    return {key: (item.quantity, item.unit) for key, item in items.items()}


def _formulas(item: ShoppingListItem) -> list[str]:
    assert item.calculation
    return [parcel.formula for parcel in item.calculation.parcels]


# --- Off by default -----------------------------------------------------------------------


@pytest.mark.parametrize("config", [None, {}, {"enabled": False, "board_type": "RF"}])
def test_absent_or_off_changes_nothing_and_shows_no_stage(config: Any) -> None:
    before, after = _list((LIVING, None), **MODULES), _list((LIVING, {"drywall_ceiling": config}), **MODULES)
    assert after == before
    assert "FORRO_DRYWALL" not in [s.stage for s in after.stages]
    assert "drywall" not in str(after).lower()


def test_the_template_rooms_keep_their_figures() -> None:
    for template in PROJECT_TEMPLATES.values():
        def shopping(extras: Any, rooms: list[dict[str, Any]] = template["rooms"]) -> ShoppingListResponse:
            return build_shopping_list(PROJECT, [
                Room(id=str(i), project_id="p", **{**room_from_template(r), "extras_config": extras})
                for i, r in enumerate(rooms)
            ])

        assert shopping(None) == shopping({"drywall_ceiling": None})
        assert "FORRO_DRYWALL" not in [s.stage for s in shopping(None).stages]


def test_the_other_modules_keep_their_figures() -> None:
    before, after = _list((LIVING, None), **MODULES), _list((LIVING, _extras()), **MODULES)
    assert [i for i in after.items if i.stage != "FORRO_DRYWALL"] == before.items
    assert after.cement_note == before.cement_note


@pytest.mark.parametrize(("width", "surface"), [(0.14, "MURO"), (0.0, "AMBIENTE")])
def test_without_a_ceiling_there_is_nothing_to_calculate(width: float, surface: Any) -> None:
    room = calculate_room(width, 10.0, 2.0, surface_type=surface, extras_config=_extras())
    assert room.drywall_ceiling is None


# --- Quantities ---------------------------------------------------------------------------


def test_standard_boards_with_tabica() -> None:
    items = _items((LIVING, _extras()))
    assert _bought(items) == {
        ST_BOARD: (11, "chapas 1,20 × 1,80 m"),  # 22 ÷ 2,16 = 10,19
        TABICA: (7, "barras 3,00 m"),  # 19,8 ÷ 3
        F530: (13, "barras 3,00 m"),  # 37,4 ÷ 3
        HANGER: (33, "un"),
        SCREW: (308, "un"),
        TAPE: (1, "rolos 50 m"),
        COMPOUND: (1, "baldes 15 kg"),  # 9,9 kg
    }
    board = items[ST_BOARD]
    assert (board.material, board.specification) == (
        "Chapa de drywall ST (standard)", "Chapa de 1,20 × 1,80 m (área estimada: 22,0 m²)",
    )
    assert _formulas(board) == ["20,00 m² × 1,1 = 22 m²"]
    assert board.calculation and board.calculation.rounding == (
        "22 m² ÷ 2,16 m² = 10,1852 → 11 chapas, arredondado para cima no total da obra"
    )
    assert _formulas(items[TABICA]) == ["18,00 m × 1,1 = 19,8 m"]
    assert _formulas(items[F530]) == ["20,00 m² × 1,7 m/m² × 1,1 = 37,4 m"]
    assert _formulas(items[SCREW]) == ["20,00 m² × 14 un/m² × 1,1 = 308 un"]


def test_the_project_adds_up_what_is_the_same_and_splits_what_is_not() -> None:
    items = _items((LIVING, _extras()), (BATH, _extras(**RU)))
    assert _bought(items) == {
        RU_BOARD: (3, "chapas 1,20 × 2,40 m"),  # 6,6 ÷ 2,88
        ST_BOARD: (11, "chapas 1,20 × 1,80 m"),
        CORNER: (4, "barras 3,00 m"),  # 11 ÷ 3
        TABICA: (7, "barras 3,00 m"),
        F530: (17, "barras 3,00 m"),  # (37,4 + 11,22) ÷ 3 = 16,21
        HANGER: (43, "un"),  # 33 + 9,9
        SCREW: (401, "un"),  # 308 + 92,4
        TAPE: (1, "rolos 50 m"),
        COMPOUND: (1, "baldes 15 kg"),
    }
    assert items[RU_BOARD].material == "Chapa de drywall RU (resistente à umidade)"
    assert items[CORNER].material == "Cantoneira para forro de drywall"
    assert len(_formulas(items[F530])) == 2


def test_packages_round_once_for_the_whole_project() -> None:
    # 6 m² are 2,78 boards: 5 rooms take 13,89 together; room by room, they would take 3 each
    items = _items(*[(BATH, _extras(loss_pct=0))] * 5)
    assert items[ST_BOARD].quantity == 14
    items = _items(*[(BATH, _extras(loss_pct=0, compound_pail_kg=5.4))] * 4)
    assert items[f"{KEY}drywall-compound:5.4"].quantity == 2  # 10,8 kg, exactly two pails


def test_no_float_noise_in_exact_boards() -> None:
    result = calculate_room(**SINGLE_SIZE, extras_config=_extras(**SINGLE)).drywall_ceiling
    assert result and (result.boards_count, result.perimeter_bars_count, result.f530_bars_count) == (1, 1, 1)


def test_finishing_off_removes_only_tape_and_compound() -> None:
    full, bare = _items((LIVING, _extras())), _items((LIVING, _extras(finishing=False)))
    assert bare == {key: item for key, item in full.items() if key not in (TAPE, COMPOUND)}


def test_editable_figures_change_the_demand_and_the_packages() -> None:
    items = _items((LIVING, _extras(
        loss_pct=5, f530_m_m2=2, f530_bar_m=6, perimeter_bar_m=2.5, hangers_un_m2=2, screws_un_m2=20,
        tape_m_m2=2, tape_roll_m=150, compound_kg_m2=0.5, compound_pail_kg=5,
    )))
    assert {key: item.quantity for key, item in items.items()} == {
        ST_BOARD: 10,  # 21 ÷ 2,16
        f"{KEY}drywall-perimeter:tabica:2.5": 8,  # 18,9 ÷ 2,5
        f"{KEY}drywall-f530:6.0": 7,  # 42 ÷ 6
        HANGER: 42, SCREW: 420,
        f"{KEY}drywall-tape:150.0": 1,
        f"{KEY}drywall-compound:5.0": 3,  # 10,5 ÷ 5
    }


def test_the_global_loss_replaces_the_own_one() -> None:
    assert _items((LIVING, _extras(loss_pct=5)), loss=20) == _items((LIVING, _extras(loss_pct=20)))
    assert _formulas(_items((LIVING, _extras()), loss=0)[ST_BOARD]) == ["20,00 m² × 1 = 20 m²"]


def test_keys_ignore_consumption_and_loss_but_not_the_product() -> None:
    same = _items((LIVING, _extras()), (BATH, _extras(
        loss_pct=0, f530_m_m2=3, hangers_un_m2=3, screws_un_m2=30, tape_m_m2=3, compound_kg_m2=1,
    )))
    assert set(same) == {ST_BOARD, TABICA, F530, HANGER, SCREW, TAPE, COMPOUND}
    other = _items((LIVING, _extras()), (BATH, _extras(board_type="RF")), (BATH, _extras(board_size="120x240")))
    assert {key for key in other if "board" in str(key)} == {
        ST_BOARD, f"{KEY}drywall-board:rf:120x180", f"{KEY}drywall-board:st:120x240",
    }


# --- API, outputs and purchases -----------------------------------------------------------


@pytest.fixture
def url(client: TestClient, admin_headers: dict[str, str]) -> str:
    created = client.post("/api/projects", headers=admin_headers, json={"name": "Casa", "usage_type": "REFORMA"})
    return f"/api/projects/{created.json()['id']}"


def _add(
    client: TestClient, headers: dict[str, str], url: str, extras: Any, size: Any = None, code: int = 201
) -> Any:
    body = {"name": "Sala", **(size or LIVING), "extras_config": extras}
    resp = client.post(f"{url}/rooms", headers=headers, json=body)
    assert resp.status_code == code, resp.text
    return resp.json()


@pytest.mark.parametrize(
    "config",
    [
        {"board_type": "XX"}, {"board_size": "100x100"}, {"perimeter_profile": "OUTRO"}, {"loss_pct": -1},
        {"loss_pct": 51}, {"perimeter_bar_m": 0}, {"perimeter_bar_m": 13}, {"f530_m_m2": 0}, {"f530_m_m2": 21},
        {"f530_bar_m": -3}, {"hangers_un_m2": 0}, {"hangers_un_m2": 21}, {"screws_un_m2": 0}, {"screws_un_m2": 101},
        {"tape_m_m2": 0}, {"tape_roll_m": 0}, {"tape_roll_m": 501}, {"compound_kg_m2": 0}, {"compound_kg_m2": 6},
        {"compound_pail_kg": 0}, {"compound_pail_kg": 51},
    ],
)
def test_api_refuses_invalid_values(
    client: TestClient, admin_headers: dict[str, str], url: str, config: dict[str, Any]
) -> None:
    _add(client, admin_headers, url, _extras(**config), code=422)


def test_every_output(client: TestClient, admin_headers: dict[str, str], url: str) -> None:
    def get(path: str) -> Any:
        resp = client.get(url + path, headers=admin_headers)
        assert resp.status_code == 200
        return resp

    _add(client, admin_headers, url, _extras())
    _add(client, admin_headers, url, _extras(**RU), BATH)
    text = get("/shopping-list?stage=FORRO_DRYWALL").json()["whatsapp_text"]
    assert (
        "Etapa: *Forro e Drywall*\n\n"
        "- Chapa de drywall RU (resistente à umidade): 3 chapas de 1,20 × 2,40 m\n"
        "- Chapa de drywall ST (standard): 11 chapas de 1,20 × 1,80 m\n"
        "- Cantoneira para forro de drywall: 4 barras de 3,00 m\n"
        "- Tabica para forro de drywall: 7 barras de 3,00 m\n"
        "- Canaleta F530: 17 barras de 3,00 m\n"
        "- Tirante com regulador F530: 43 un\n"
        "- Parafuso GN25 (chapa no perfil): 401 un\n"
        "- Fita para juntas de drywall: 1 rolo de 50 m\n"
        "- Massa para juntas de drywall: 1 balde de 15 kg\n"
    ) in text
    for query in ("", "?stage=FORRO_DRYWALL"):
        rows = list(csv.reader(io.StringIO(get(f"/export/csv{query}").content.decode("utf-8-sig")), delimiter=";"))
        table = [row for row in rows if row and row[0] == "Forro e Drywall"]
        assert len(table) == 9 and {len(row) for row in table} == {6}
        assert get(f"/export/pdf{query}").content.startswith(b"%PDF-")


def test_whatsapp_singular_and_plural() -> None:
    one = _list((SINGLE_SIZE, _extras(**SINGLE))).whatsapp_text or ""
    for text in ("1 chapa de 1,20", "1 barra de 6,00 m", "1 barra de 3,00 m", "1 rolo de 50 m", "1 balde de 15 kg"):
        assert f": {text}" in one
    many = _list((LIVING, _extras(tape_roll_m=10, compound_pail_kg=5))).whatsapp_text or ""
    for text in ("11 chapas de 1,20", "7 barras de 3,00 m", "4 rolos de 10 m", "2 baldes de 5 kg"):
        assert f": {text}" in many


@pytest.mark.parametrize("config", [{}, RU, {**RU, "finishing": False}, {"loss_pct": 7.5, "compound_pail_kg": 3.6}])
def test_buying_what_is_suggested_closes_every_item(
    client: TestClient, admin_headers: dict[str, str], url: str, config: dict[str, Any]
) -> None:
    room = _add(client, admin_headers, url, _extras(**config))
    shopping = client.get(f"{url}/shopping-list", headers=admin_headers).json()
    client.post(f"{url}/purchases/start", headers=admin_headers)
    for item in shopping["items"]:
        body = {"item_key": item["item_key"], "quantity": str(item["quantity"])}
        resp = client.post(f"{url}/purchases/entries", headers=admin_headers, json=body)
        assert resp.status_code == 201
    summary = resp.json()
    assert {i["status"] for i in summary["items"]} == {"COMPRADO"}
    assert {i["excess"] for i in summary["items"]} == {"0"}
    assert summary["diverged"] is False and [s["stage"] for s in summary["stages"]] == ["FORRO_DRYWALL"]

    # The copy takes the settings and leaves the purchases
    copy = client.post(f"{url}/duplicate", headers=admin_headers).json()
    assert copy["rooms"][0]["extras_config"] == room["extras_config"]
    bought = client.get(f"/api/projects/{copy['id']}/purchases", headers=admin_headers).json()
    assert bought["started_at"] is None and bought["items"] == []

    # With the module off, what was bought stays in its stage, out of the budget
    client.put(f"{url}/rooms/{room['id']}", headers=admin_headers, json={"extras_config": None})
    after = client.post(f"{url}/purchases/refresh", headers=admin_headers).json()
    assert {(i["stage"], i["in_budget"], i["status"]) for i in after["items"]} == {
        ("FORRO_DRYWALL", False, "EXCESSO")
    }


def test_a_stage_the_version_does_not_know_breaks_only_the_purchases(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], url: str
) -> None:
    """What an older version meets after a rollback: the README tells how to avoid it."""
    _add(client, admin_headers, url, _extras())
    client.post(f"{url}/purchases/start", headers=admin_headers)
    db_session.query(PurchaseItem).update({"stage": "ETAPA_FUTURA"})
    db_session.commit()
    with pytest.raises(ValidationError):
        client.get(f"{url}/purchases", headers=admin_headers)
    for path in ("", "/shopping-list", "/export/pdf", "/export/csv"):
        assert client.get(url + path, headers=admin_headers).status_code == 200
