"""Drywall walls and the accessories of the ceiling, both off by default, in `rooms.extras_config`."""

import csv
import io
from typing import Any

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.room import Room
from app.schemas.calculation import DrywallWallResult, ShoppingListItem, ShoppingListResponse
from app.services import revisions as service
from app.services.aggregator import build_shopping_list
from app.services.calculator import calculate_room

PROJECT = Project(id="p", owner_id="u", name="Casa", usage_type="REFORMA")
# 27 m² on each face; the room has 20 m² of ceiling, and 48.6 m² of walls along 18 m
WALL = {"surface_type": "MURO", "width_m": 0.1, "length_m": 10.0, "ceiling_height_m": 2.7}
LIVING = {"surface_type": "AMBIENTE", "width_m": 4.0, "length_m": 5.0, "ceiling_height_m": 2.7}
KEY = "forro-drywall:"
BOARD, GUIDE, STUD = f"{KEY}drywall-board:st:120x240", f"{KEY}drywall-guide:48:3.0", f"{KEY}drywall-stud:48:3.0"
SCREW, LONG, METAL = f"{KEY}drywall-screw", f"{KEY}drywall-long-screw", f"{KEY}drywall-metal-screw"
TAPE, COMPOUND = f"{KEY}drywall-tape:50.0", f"{KEY}drywall-compound:15.0"
WOOL = f"{KEY}drywall-insulation:vidro:15.0"
JOINER, ANCHOR = f"{KEY}drywall-joiner", f"{KEY}drywall-anchor"
ACCESSORIES = ("joiners", "metal_screws", "anchors", "insulation")
ALL_ON = {f"{name}_enabled": True for name in ACCESSORIES}


def _wall(**config: Any) -> dict[str, Any]:
    return {"drywall_wall": {"enabled": True, **config}}


def _ceiling(**config: Any) -> dict[str, Any]:
    return {"drywall_ceiling": {"enabled": True, **config}}


def _list(*rooms: tuple[dict[str, Any], Any], loss: float | None = None, **modules: Any) -> ShoppingListResponse:
    stored = [
        Room(id=str(i), project_id="p", name=f"Sala {i}", openings_area_m2=0.0, **size, extras_config=extras, **modules)
        for i, (size, extras) in enumerate(rooms)
    ]
    return build_shopping_list(PROJECT, stored, loss)


def _items(*rooms: tuple[dict[str, Any], Any], loss: float | None = None) -> dict[str | None, ShoppingListItem]:
    shopping = _list(*rooms, loss=loss).items
    items = {i.item_key: i for i in shopping}
    assert len(items) == len(shopping)  # no key used twice
    return items


def _bought(*rooms: tuple[dict[str, Any], Any], loss: float | None = None) -> dict[str | None, float]:
    return {key: item.quantity for key, item in _items(*rooms, loss=loss).items()}


def _formulas(item: ShoppingListItem) -> list[str]:
    assert item.calculation
    return [parcel.formula for parcel in item.calculation.parcels]


def _result(size: dict[str, Any], openings: float = 0.0, **config: Any) -> DrywallWallResult:
    result = calculate_room(**size, openings_area_m2=openings, extras_config=_wall(**config)).drywall_wall
    assert result
    return result


# --- Off by default -----------------------------------------------------------------------


@pytest.mark.parametrize("config", [None, {}, {"enabled": False, "boards_per_face": 2, "insulation_enabled": True}])
@pytest.mark.parametrize("ceiling", [{}, _ceiling()])
def test_a_wall_that_is_off_changes_nothing(config: Any, ceiling: dict[str, Any]) -> None:
    before = _list((LIVING, ceiling), masonry_config={"enabled": True})
    assert _list((LIVING, {**ceiling, "drywall_wall": config}), masonry_config={"enabled": True}) == before


def test_a_ceiling_saved_before_the_accessories_keeps_its_figures() -> None:
    # As the room is in the database: none of the new settings is there
    before = _items((LIVING, _ceiling()))
    assert set(before) == {
        f"{KEY}drywall-board:st:120x180", f"{KEY}drywall-perimeter:tabica:3.0", f"{KEY}drywall-f530:3.0",
        f"{KEY}drywall-hanger", SCREW, TAPE, COMPOUND,
    }
    off = {f"{name}_enabled": False for name in ACCESSORIES}
    assert _items((LIVING, _ceiling(**off, joiners_un_bar=3, insulation_type="ROCHA"))) == before


# --- Walls --------------------------------------------------------------------------------


def test_a_standard_partition() -> None:
    items = _items((WALL, _wall()))
    assert {key: (item.quantity, item.unit) for key, item in items.items()} == {
        BOARD: (21, "chapas 1,20 × 2,40 m"),  # 59,4 ÷ 2,88 = 20,6
        GUIDE: (8, "barras 3,00 m"),  # 22 ÷ 3
        STUD: (18, "barras 3,00 m"),  # 53,46 ÷ 3
        SCREW: (802, "un"),
        METAL: (60, "un"),
        TAPE: (2, "rolos 50 m"),  # 89,1 m
        COMPOUND: (2, "baldes 15 kg"),  # 26,73 kg
    }
    assert {item.stage for item in items.values()} == {"FORRO_DRYWALL"}
    assert [_formulas(items[key]) for key in (BOARD, GUIDE, STUD, SCREW, METAL, TAPE)] == [
        ["27,00 m² × 2 faces × 1 chapa × 1,1 = 59,4 m²"],
        ["10,00 m × 2 guias × 1,1 = 22 m"],
        ["18 montantes × 2,70 m × 1,1 = 53,46 m"],
        ["(18 montantes × 2,70 m) × 2 faces × 7,5 un/m × 1,1 = 801,9 un"],
        ["27,00 m² × 2 un/m² × 1,1 = 59,4 un"],
        ["27,00 m² × 2 faces × 1,5 m/m² × 1,1 = 89,1 m"],
    ]
    for item in items.values():
        calculation = item.calculation
        assert calculation and "Não substitui o projeto executivo" in (calculation.estimate_note or "")
        assert calculation.parcels[0].net_quantity * 1.1 == pytest.approx(calculation.parcels[0].subtotal)


def test_the_figures_stay_close_to_the_published_tables() -> None:
    """Knauf W111, per m² with 5% of loss, for studs every 60 and 40 cm."""
    for spacing, screws in ((60, 29), (40, 39)):
        wall = _result(WALL, stud_spacing_cm=spacing, loss_pct=5)
        assert wall.screws / wall.area_m2 == pytest.approx(screws, rel=0.06)
        assert wall.compound_kg / wall.area_m2 == pytest.approx(0.9, rel=0.06)
        assert wall.tape_m / wall.area_m2 == pytest.approx(3, rel=0.06)
        assert wall.boards_m2 / wall.area_m2 == pytest.approx(2.1)


def test_studs_closer_together_change_only_studs_and_screws() -> None:
    at_60, at_40 = _bought((WALL, _wall())), _bought((WALL, _wall(stud_spacing_cm=40)))
    assert {key for key in at_60 if at_60[key] != at_40[key]} == {STUD, SCREW}
    assert (at_40[STUD], at_40[SCREW]) == (26, 1159)  # 26 montantes: 77,22 ÷ 3 = 25,74


@pytest.mark.parametrize(
    ("length", "spacing", "studs"), [(0.5, 60, 2), (1.2, 60, 3), (1.21, 60, 4), (1.2, 40, 4), (6.0, 60, 11), (6.0, 40, 16)],
)
def test_every_stretch_is_closed_by_a_stud(length: float, spacing: float, studs: int) -> None:
    assert _result({**WALL, "length_m": length}, stud_spacing_cm=spacing).studs_count == studs


def test_two_boards_on_each_face() -> None:
    items = _items((WALL, _wall(boards_per_face=2)))
    assert items[BOARD].quantity == 42  # 118,8 ÷ 2,88 = 41,25
    assert (items[SCREW].quantity, items[LONG].quantity) == (268, 802)
    assert items[LONG].material == "Parafuso GN35 (segunda chapa no perfil)"
    assert _formulas(items[SCREW]) == [
        "(18 montantes × 2,70 m) × 2 faces × 7,5 un/m ÷ 3 na primeira chapa × 1,1 = 267,3 un"
    ]
    single = _bought((WALL, _wall()))
    assert {key: items[key].quantity for key in (GUIDE, STUD, METAL, TAPE, COMPOUND)} == {
        key: single[key] for key in (GUIDE, STUD, METAL, TAPE, COMPOUND)
    }


def test_each_product_has_its_own_line() -> None:
    items = _items(
        (WALL, _wall()), (WALL, _wall(board_type="RU")), (WALL, _wall(board_type="RF", board_size="120x180")),
        (WALL, _wall(profile_mm="70", tape_type="TELADA")), (WALL, _wall(profile_mm="90", profile_bar_m=6)),
    )
    names = {key: item.material for key, item in items.items()}
    assert names[f"{KEY}drywall-board:ru:120x240"] == "Chapa de drywall RU (resistente à umidade)"
    assert names[f"{KEY}drywall-board:rf:120x180"] == "Chapa de drywall RF (resistente ao fogo)"
    assert names[f"{KEY}drywall-guide:70:3.0"] == "Guia de 70 mm para drywall"
    assert names[f"{KEY}drywall-stud:90:6.0"] == "Montante de 90 mm para drywall"
    assert names[f"{KEY}drywall-mesh-tape:50.0"] == "Fita telada para juntas de drywall"


def test_wool_only_when_it_is_on() -> None:
    assert WOOL not in _items((WALL, _wall()))
    items = _items((WALL, _wall(insulation_enabled=True)))
    assert (items[WOOL].quantity, items[WOOL].unit) == (2, "rolos 15 m²")  # 29,7 m²
    assert items[WOOL].material == "Lã de vidro para drywall"
    other = _items((WALL, _wall(insulation_enabled=True, insulation_type="ROCHA", insulation_roll_m2=9.6)))
    assert other[f"{KEY}drywall-insulation:rocha:9.6"].quantity == 4


def test_no_finishing_no_tape_or_compound() -> None:
    full, bare = _items((WALL, _wall())), _items((WALL, _wall(finishing=False)))
    assert bare == {key: item for key, item in full.items() if key not in (TAPE, COMPOUND)}


def test_openings_come_out_of_the_boards_but_not_of_the_structure() -> None:
    whole, cut = _result(WALL), _result(WALL, openings=1.68)
    assert (cut.area_m2, cut.guides_m, cut.studs_m, cut.screws) == (25.32, whole.guides_m, whole.studs_m, whole.screws)
    assert cut.boards_m2 < whole.boards_m2 and cut.tape_m < whole.tape_m


def test_the_walls_of_a_room_or_only_a_stretch_of_them() -> None:
    room = _result(LIVING)
    assert (room.length_m, room.area_m2, room.studs_count) == (18, 48.6, 2 * (8 + 10))
    stretch = _result(LIVING, source="MANUAL", manual_length_m=3, manual_height_m=2.5, manual_openings_m2=1.5)
    assert (stretch.length_m, stretch.height_m, stretch.area_m2, stretch.studs_count) == (3, 2.5, 6, 6)


@pytest.mark.parametrize("config", [{"source": "MANUAL", "manual_openings_m2": 1000}, {}])
def test_nothing_left_to_cover(config: dict[str, Any]) -> None:
    room = calculate_room(**WALL, openings_area_m2=27, extras_config=_wall(**config))
    assert room.drywall_wall is None


def test_the_global_loss_replaces_the_own_one() -> None:
    config = {"insulation_enabled": True, "boards_per_face": 2}
    assert _items((WALL, _wall(**config, loss_pct=5)), loss=20) == _items((WALL, _wall(**config, loss_pct=20)))
    ceiling = _ceiling(**ALL_ON, loss_pct=5)
    assert _items((LIVING, ceiling), loss=20) == _items((LIVING, _ceiling(**ALL_ON, loss_pct=20)))


def test_masonry_and_drywall_are_two_modules_and_neither_changes_the_other() -> None:
    brick = {"masonry_config": {"enabled": True}}
    alone, both = _list((WALL, None), **brick), _list((WALL, _wall()), **brick)
    assert [i for i in both.items if i.stage == "ALVENARIA"] == alone.items
    assert [i for i in both.items if i.stage == "FORRO_DRYWALL"] == _list((WALL, _wall())).items


# --- Ceiling ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("option", "key", "quantity", "formula"),
    [
        ("joiners", JOINER, 13, "20,00 m² × 1,7 m/m² ÷ 3,00 m por barra × 1 un × 1,1 = 12,4667 un"),
        ("metal_screws", METAL, 44, "20,00 m² × 2 un/m² × 1,1 = 44 un"),
        ("anchors", ANCHOR, 33, "20,00 m² × 1,5 tirantes/m² × 1 un × 1,1 = 33 un"),
        ("insulation", WOOL, 2, "20,00 m² × 1,1 = 22 m²"),
    ],
)
def test_each_accessory_adds_one_item(option: str, key: str, quantity: float, formula: str) -> None:
    before, after = _items((LIVING, _ceiling())), _items((LIVING, _ceiling(**{f"{option}_enabled": True})))
    added = after.pop(key)
    assert after == before
    assert added.quantity == quantity
    assert _formulas(added) == [formula]
    assert added.calculation and added.calculation.estimate_note is None


def test_ceiling_and_wall_in_the_same_room() -> None:
    """What is the same product adds up and is rounded once; the memory tells one from the other."""
    ceiling, wall = _ceiling(**ALL_ON, board_size="120x240"), _wall(insulation_enabled=True)
    both = _items((LIVING, {**ceiling, **wall}))
    apart = _items((LIVING, ceiling)), _items((LIVING, wall))
    assert set(both) == set(apart[0]) | set(apart[1])
    for key, item in both.items():
        demands = [side[key].calculation for side in apart if key in side]
        assert item.calculation and item.calculation.unrounded_quantity == pytest.approx(
            sum(c.unrounded_quantity for c in demands if c)
        )
    shared = both[SCREW].calculation
    assert shared and [p.room_name for p in shared.parcels] == ["Sala 0", "Sala 0 (parede)"]
    assert shared.estimate_note
    # Another board in the ceiling is another product
    assert len([key for key in _items((LIVING, {**_ceiling(), **wall})) if "board" in str(key)]) == 2


# --- API and outputs ----------------------------------------------------------------------


@pytest.fixture
def url(client: TestClient, admin_headers: dict[str, str]) -> str:
    created = client.post("/api/projects", headers=admin_headers, json={"name": "Casa", "usage_type": "REFORMA"})
    return f"/api/projects/{created.json()['id']}"


class Api:
    def __init__(self, client: TestClient, headers: dict[str, str], url: str) -> None:
        self.client, self.headers, self.url = client, headers, url

    def __call__(self, method: str, path: str, body: Any = None, code: int = 200) -> Any:
        resp = self.client.request(method, self.url + path, headers=self.headers, json=body)
        assert resp.status_code == code, resp.text
        return resp.json() if resp.content and "json" in resp.headers["content-type"] else resp

    def add(self, size: dict[str, Any], extras: Any, code: int = 201, **modules: Any) -> Any:
        return self("POST", "/rooms", {"name": "Divisória", **size, "extras_config": extras, **modules}, code)


@pytest.fixture
def api(client: TestClient, admin_headers: dict[str, str], url: str) -> Api:
    return Api(client, admin_headers, url)


@pytest.mark.parametrize(
    "extras",
    [
        *(_wall(**config) for config in (
            {"source": "OUTRA"}, {"manual_length_m": 0}, {"manual_length_m": 501}, {"manual_height_m": -1},
            {"manual_height_m": 31}, {"manual_openings_m2": -1}, {"board_type": "XX"}, {"board_size": "1x1"},
            {"boards_per_face": 0}, {"boards_per_face": 3}, {"boards_per_face": 1.5}, {"stud_spacing_cm": 0},
            {"stud_spacing_cm": -40}, {"stud_spacing_cm": 61}, {"profile_mm": "50"}, {"profile_bar_m": 0},
            {"loss_pct": -1}, {"loss_pct": 51}, {"screws_un_m": 0}, {"metal_screws_un_m2": -2}, {"tape_type": "X"},
            {"tape_roll_m": 0}, {"compound_pail_kg": 0}, {"insulation_type": "X"}, {"insulation_roll_m2": 0},
        )),
        *(_ceiling(**config) for config in (
            {"joiners_un_bar": 0}, {"joiners_un_bar": 11}, {"metal_screws_un_m2": 21}, {"anchors_un_hanger": 0},
            {"anchors_un_hanger": 11}, {"insulation_type": "ISOPOR"}, {"insulation_roll_m2": 101},
        )),
    ],
)
def test_api_refuses_invalid_values(api: Api, extras: dict[str, Any]) -> None:
    api.add(WALL, extras, 422)


def test_every_output(api: Api) -> None:
    api.add(WALL, _wall(insulation_enabled=True))
    api.add(LIVING, _ceiling(**ALL_ON))
    text = api("GET", "/shopping-list?stage=FORRO_DRYWALL")["whatsapp_text"]
    assert (
        "Etapa: *Forro e Drywall*\n\n"
        "- Chapa de drywall ST (standard): 11 chapas de 1,20 × 1,80 m\n"
        "- Chapa de drywall ST (standard): 21 chapas de 1,20 × 2,40 m\n"
        "- Tabica para forro de drywall: 7 barras de 3,00 m\n"
        "- Canaleta F530: 13 barras de 3,00 m\n"
        "- Guia de 48 mm para drywall: 8 barras de 3,00 m\n"
        "- Montante de 48 mm para drywall: 18 barras de 3,00 m\n"
        "- Tirante com regulador F530: 33 un\n"
        "- União F530: 13 un\n"
        "- Bucha ou pino de fixação na laje: 33 un\n"
        "- Parafuso GN25 (chapa no perfil): 1.110 un\n"
        "- Parafuso metal-metal (perfil no perfil): 104 un\n"
        "- Fita para juntas de drywall: 3 rolos de 50 m\n"
        "- Massa para juntas de drywall: 3 baldes de 15 kg\n"
        "- Lã de vidro para drywall: 4 rolos de 15 m²\n"
    ) in text
    # Every item is sold as it is counted: there is no estimate in parentheses to be told from a total
    assert "consumo:" not in text and "total:" not in text
    assert [s["stage"] for s in api("GET", "/shopping-list")["stages"]] == ["FORRO_DRYWALL"]
    for query in ("", "?stage=FORRO_DRYWALL"):
        content = api("GET", f"/export/csv{query}").content.decode("utf-8-sig")
        table = [row for row in csv.reader(io.StringIO(content), delimiter=";") if row and row[0] == "Forro e Drywall"]
        assert len(table) == 14 and {len(row) for row in table} == {6}
        assert api("GET", f"/export/pdf{query}").content.startswith(b"%PDF-")


def test_purchases_start_close_and_notice_a_change(api: Api) -> None:
    room = api.add(WALL, _wall(insulation_enabled=True, boards_per_face=2))
    summary = api("POST", "/purchases/start", code=201)
    assert [s["stage"] for s in summary["stages"]] == ["FORRO_DRYWALL"]
    for item in api("GET", "/shopping-list")["items"]:
        entry = {"item_key": item["item_key"], "quantity": str(item["quantity"])}
        summary = api("POST", "/purchases/entries", entry, 201)
    assert {(i["status"], i["excess"]) for i in summary["items"]} == {("COMPRADO", "0")}
    assert summary["diverged"] is False
    api("PUT", f"/rooms/{room['id']}", {"extras_config": _wall(stud_spacing_cm=40)})
    assert api("GET", "/purchases")["diverged"] is True


def test_compare_masonry_with_drywall_and_save_nothing(api: Api, db_session: Session) -> None:
    api.add(WALL, None)
    room = {"name": "Divisória", **WALL}
    brick, drywall = {**room, "masonry_config": {"enabled": True}}, {**room, "extras_config": _wall()}
    result = api("POST", "/compare", {"a": brick, "b": drywall})
    assert {(s["stage"], bool(s["items_a"]), bool(s["items_b"])) for s in result["stages"]} == {
        ("ALVENARIA", True, False), ("FORRO_DRYWALL", False, True),
    }
    closer = {**room, "extras_config": _wall(stud_spacing_cm=40, boards_per_face=2)}
    rows = {row["key"]: row for row in api("POST", "/compare", {"a": drywall, "b": closer})["rows"]}
    assert (rows[STUD]["difference"], rows[BOARD]["difference"]) == (8, 21)
    assert all(rows[key]["same_product"] for key in (STUD, BOARD, SCREW))
    assert rows[LONG]["a"] is None and rows[GUIDE]["difference"] == 0
    assert db_session.query(Room).one().extras_config is None


# --- Revisions ----------------------------------------------------------------------------


def test_a_revision_keeps_shows_and_restores_the_drywall(api: Api) -> None:
    saved = {**_ceiling(**ALL_ON), **_wall(insulation_enabled=True, boards_per_face=2)}
    room = api.add(LIVING, saved)
    first = api("POST", "/revisions", {}, 201)["id"]
    frozen = api("GET", f"/revisions/{first}")
    api("PUT", f"/rooms/{room['id']}", {"extras_config": {
        **_ceiling(**{**ALL_ON, "anchors_enabled": False}),
        **_wall(stud_spacing_cm=40, source="MANUAL", manual_length_m=4),
    }})
    changed = api("GET", f"/revisions/{first}/compare?against=current")["rooms"]
    assert {c["field"]: (c["a"], c["b"]) for c in changed[0]["changes"]} == {
        "Forro de drywall · Bucha ou pino na laje": ("Sim", "Não"),
        "Parede de drywall · Medida da parede": ("Paredes do cômodo", "Trecho informado"),
        "Parede de drywall · Chapas por face": ("2", "1"),
        "Parede de drywall · Espaçamento dos montantes": ("60 cm", "40 cm"),
        "Parede de drywall · Lã termoacústica": ("Sim", "Não"),
    }
    assert api("GET", f"/revisions/{first}") == frozen
    api("POST", f"/revisions/{first}/restore")
    after = api("GET", "")["rooms"][0]
    assert after["calculation"] == room["calculation"]
    same = api("GET", f"/revisions/{first}/compare?against=current")
    assert same["rooms"] == [] and {row["difference"] for row in same["materials"]["rows"]} == {0}


def _before_these_settings(inputs: dict[str, Any]) -> dict[str, Any]:
    for room in inputs["rooms"]:
        extras = room["extras_config"]
        extras.pop("drywall_wall")
        for name in list(extras["drywall_ceiling"]):
            if name.startswith(ACCESSORIES):
                del extras["drywall_ceiling"][name]
    return inputs


def test_a_revision_from_before_comes_back_with_all_of_it_off(db_session: Session, api: Api) -> None:
    room = api.add(LIVING, _ceiling())
    project = db_session.query(Project).one()
    old = _before_these_settings(service.snapshot_inputs(project))
    assert service.compare_inputs(old, service.snapshot_inputs(project)) == ([], [])

    api("PUT", f"/rooms/{room['id']}", {"extras_config": {**_ceiling(joiners_enabled=True), **_wall()}})
    db_session.expire_all()
    changes = service.compare_inputs(old, service.snapshot_inputs(project))[0][0].changes
    assert [(c.field, c.a, c.b) for c in changes] == [
        ("Forro de drywall · União F530", "Não", "Sim"), ("Parede de drywall", "Desligado", "Ligado"),
    ]
    values = service.read_inputs(old)[0][0][1]["extras_config"]
    assert values["drywall_wall"] is None
    assert not any(values["drywall_ceiling"][f"{name}_enabled"] for name in ACCESSORIES)
