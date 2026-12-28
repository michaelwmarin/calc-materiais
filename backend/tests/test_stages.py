"""Shopping list by construction stage: filter, PDF sections, CSV, WhatsApp text, and audit details."""

import base64
import csv
import io
import re
from typing import Any, get_args
import zlib

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import Session

from app.core.audit_store import audit_store
from app.models.audit_event import AuditEvent
from app.models.element import ProjectElement
from app.models.project import Project
from app.models.room import Room
from app.schemas.calculation import ConstructionStage, ShoppingListResponse
from app.services import aggregator
from app.services.aggregator import build_shopping_list
from app.services.exporter import export_shopping_list_csv, export_shopping_list_pdf
from app.services.stages import STAGE_LABELS, STAGES
from app.services.units import unit_text

CSV_HEADER = ["Categoria", "Material", "Especificação", "Quantidade", "Unidade", "Embalagem sugerida"]
ROOM_ORDER = [
    "ALVENARIA", "REVESTIMENTO_BASE", "IMPERMEABILIZACAO", "PISOS_AZULEJOS", "FORRO_DRYWALL", "RODAPES_SOLEIRAS",
    "PINTURA",
]
ORDER = ["CONCRETO", "ALVENARIA", "TELHADO", *ROOM_ORDER[1:]]
WALL = {
    "name": "Muro", "surface_type": "MURO", "width_m": 0.14, "length_m": 25.0, "ceiling_height_m": 1.0,
    "openings_area_m2": 0.0,
    "masonry_config": {"enabled": True, "loss_pct": 0.0},
    "plaster_config": {"enabled": True, "loss_pct": 0.0, "chapisco": {"enabled": False}},
}
BATHROOM = {
    "name": "Banheiro", "surface_type": "AMBIENTE", "width_m": 2.0, "length_m": 2.5, "ceiling_height_m": 2.7,
    "openings_area_m2": 1.5,
    "tiling_config": {"enabled": True, "wall_enabled": True},
    "painting_config": {"enabled": True},
    "extras_config": {
        "finishes": {"enabled": True}, "waterproofing": {"enabled": True}, "drywall_ceiling": {"enabled": True},
    },
}


@pytest.fixture
def project() -> Project:
    return Project(id="p", owner_id="u", name="Casa", usage_type="REFORMA", notes="Entregar pela manhã")


@pytest.fixture
def rooms() -> list[Room]:
    # The room with the last stages comes first: the order of the list must not follow the rooms
    return [Room(id=str(i), project_id="p", **data) for i, data in enumerate((BATHROOM, WALL))]


def _pdf_lines(pdf: bytes) -> list[str]:
    """Text of each line drawn by ReportLab, in page order (fonts use WinAnsi)."""
    lines: list[str] = []
    for stream in re.findall(rb"stream\r?\n(.*?)endstream", pdf, re.DOTALL):
        try:
            content = zlib.decompress(base64.a85decode(stream.strip().removesuffix(b"~>")))
        except (ValueError, zlib.error):
            continue
        for block in re.findall(rb"BT(.*?)ET", content, re.DOTALL):
            text = b"".join(re.findall(rb"\(((?:\\.|[^\\)])*)\) Tj", block, re.DOTALL))
            text = re.sub(rb"\\([0-7]{3})", lambda m: bytes([int(m[1], 8)]), text)
            lines.append(re.sub(rb"\\(.)", rb"\1", text).decode("cp1252"))
    return lines


def _csv_rows(content: bytes) -> list[list[str]]:
    return list(csv.reader(io.StringIO(content.decode("utf-8-sig")), delimiter=";"))


def _csv_table(content: bytes) -> list[list[str]]:
    """Material rows, between the column titles and the blank line before the notice."""
    rows = _csv_rows(content)
    start = rows.index(CSV_HEADER) + 1
    return rows[start : rows.index([], start)]


def test_without_a_filter_every_stage_comes_in_construction_order(project: Project, rooms: list[Room]) -> None:
    shopping = build_shopping_list(project, rooms)
    assert shopping.stage is None
    assert [s.stage for s in shopping.stages] == ROOM_ORDER
    assert sum(s.item_count for s in shopping.stages) == len(shopping.items)
    stages = [i.stage for i in shopping.items]
    assert stages == sorted(stages, key=lambda s: ORDER.index(s or ""))
    # Only the stages the project has
    assert [s.stage for s in build_shopping_list(project, rooms[:1]).stages] == ROOM_ORDER[2:]
    assert build_shopping_list(project, []).stages == []


@pytest.mark.parametrize("stage", ROOM_ORDER)
def test_filter_keeps_the_same_items_and_quantities(project: Project, rooms: list[Room], stage: Any) -> None:
    full = build_shopping_list(project, rooms, 12.0)
    only = build_shopping_list(project, rooms, 12.0, stage)
    assert only.stage == stage
    assert only.items == [i for i in full.items if i.stage == stage] != []
    assert [g.category for g in only.categories] == [STAGE_LABELS[stage]]
    # The screen filters by itself: what it uses must match the filtered list
    assert only.stages == full.stages
    summary = next(s for s in full.stages if s.stage == stage)
    assert (summary.item_count, summary.whatsapp_text) == (len(only.items), only.whatsapp_text)


def test_whatsapp_text_of_one_stage(project: Project, rooms: list[Room]) -> None:
    full = build_shopping_list(project, rooms)
    assert full.cement_note is not None and full.cement_note in (full.whatsapp_text or "")
    assert "Etapa:" not in (full.whatsapp_text or "")

    masonry = build_shopping_list(project, rooms, stage="ALVENARIA")
    assert masonry.whatsapp_text == (
        "*Lista de materiais*\n"
        "Obra: *Casa*\n"
        "Etapa: *Alvenaria*\n"
        "\n"
        "- Bloco cerâmico 9x19x19 cm: 625 un\n"
        "- Cimento Portland (assentamento): 2 sacos de 50 kg\n"
        "- Areia média lavada (assentamento): 0,35 m³\n"
        "\n"
        "Quantidades já com a margem de perda."
    )
    assert masonry.cement_note is None
    # Nothing to copy from a stage the project does not have
    assert build_shopping_list(project, rooms[:1], stage="ALVENARIA").whatsapp_text is None


def test_cement_hint_only_where_the_other_stage_has_cement(project: Project, rooms: list[Room]) -> None:
    hints = {s.stage: s.cement_hint for s in build_shopping_list(project, rooms).stages}
    assert hints["ALVENARIA"] == (
        "Esta etapa não inclui o cimento de Revestimento de Base (3 sacos de 50 kg)."
        " Em “Todas” está o total para comprar de uma só vez."
    )
    assert "Alvenaria (2 sacos de 50 kg)" in (hints["REVESTIMENTO_BASE"] or "")
    assert hints["PISOS_AZULEJOS"] is None and hints["PINTURA"] is None

    rooms[1].plaster_config = None
    assert [s.cement_hint for s in build_shopping_list(project, rooms).stages] == [None] * 6


def test_pdf_has_one_section_per_stage(project: Project, rooms: list[Room]) -> None:
    shopping = build_shopping_list(project, rooms)
    lines = _pdf_lines(export_shopping_list_pdf(project, rooms, shopping))
    titles = [line for line in lines if re.match(r"\d\.", line)]
    assert titles == [
        "1. Cômodos e Superfícies (2)",
        "2. Portas e Janelas (Esquadrias)",  # since Lote 25: the list of materials went from 2 to 3
        "3. Lista de Compras por Etapa",
        "3.1 Alvenaria",
        "3.2 Revestimento de Base",
        "3.3 Impermeabilização",
        "3.4 Pisos e Azulejos",
        "3.5 Forro e Drywall",
        "3.6 Rodapés, Soleiras e Peitoris",
        "3.7 Pintura",
        "4. Observações da Obra",
    ]
    assert "Categoria" not in lines
    assert lines.count("Material") == 7  # each stage has its own table header
    at = lines.index
    assert at("3.1 Alvenaria") < at("Bloco cerâmico 9x19x19 cm") < at("3.2 Revestimento de Base")
    assert at("3.4 Pisos e Azulejos") < at("Argamassa colante AC-II") < at("3.5 Forro e Drywall")
    text = " ".join(lines)
    assert "Cimento da obra inteira" in text and "AVISO NORMATIVO" in text and "Somente a etapa" not in text


def test_the_elements_have_their_own_tables(project: Project, rooms: list[Room]) -> None:
    project.elements.append(ProjectElement(
        id="e", element_type="CONCRETO", name="Sapatas", config={"quantity": 4, "height_m": 0.5},
    ))
    project.elements.append(ProjectElement(
        id="r", element_type="TELHADO", name="Telhado da casa", config={"system": "FIBROCIMENTO"},
    ))
    shopping = build_shopping_list(project, rooms)
    assert [s.stage for s in shopping.stages] == ORDER
    lines = _pdf_lines(export_shopping_list_pdf(project, rooms, shopping))
    titles = [line for line in lines if re.match(r"\d\.", line)]
    assert titles[:8] == [
        "1. Cômodos e Superfícies (2)",
        "1.1 Elementos de concreto, fora dos cômodos (1)",
        "1.2 Telhados, fora dos cômodos (1)",
        "2. Portas e Janelas (Esquadrias)",
        "3. Lista de Compras por Etapa",
        "3.1 Concreto e Estrutura",
        "3.2 Alvenaria",
        "3.3 Telhado e Cobertura",
    ]
    text = " ".join(lines)
    assert "0,80 × 0,80 × 0,50 m × 4 un" in text and "1,28" in text
    assert text.count("Não substitui o projeto estrutural") == 1
    assert "10,00 × 6,00 m" in text and "77,55" in text and text.count("Não inclui tesouras") == 1


def test_pdf_of_one_stage_names_the_filter(project: Project, rooms: list[Room]) -> None:
    shopping = build_shopping_list(project, rooms, stage="REVESTIMENTO_BASE")
    lines = _pdf_lines(export_shopping_list_pdf(project, rooms, shopping))
    assert any("Somente a etapa Revestimento de Base" in line for line in lines)
    assert lines[lines.index("Etapa:") + 1] == "Revestimento de Base"
    assert [line for line in lines if line.startswith("3.")] == [
        "3. Lista de Compras por Etapa",
        "3.1 Revestimento de Base",
    ]
    text = " ".join(lines)
    assert "Bloco" not in text and "Rejunte" not in text and "Cimento da obra inteira" not in text
    assert "AVISO NORMATIVO" in text

    empty = build_shopping_list(project, rooms[:1], stage="ALVENARIA")
    lines = _pdf_lines(export_shopping_list_pdf(project, rooms[:1], empty))
    assert "Nenhum material da etapa Alvenaria nesta obra." in lines


def test_long_stage_tables_split_across_pages(project: Project) -> None:
    # 60 box sizes: the tiles do not fit in one page and the column titles repeat
    many = [
        Room(id=str(i), project_id="p", **{
            **BATHROOM, "name": f"Banheiro {i}", "tiling_config": {"enabled": True, "box_area_m2": 1 + i / 100},
        })
        for i in range(60)
    ]
    lines = _pdf_lines(export_shopping_list_pdf(project, [], build_shopping_list(project, many)))
    assert lines.count("Material") > 2
    assert sum(line.startswith("Revestimento de piso") for line in lines) == 60


def test_csv_keeps_the_six_columns_with_and_without_a_filter(project: Project, rooms: list[Room]) -> None:
    def table(shopping: ShoppingListResponse) -> list[list[str]]:
        rows = _csv_table(export_shopping_list_csv(project, shopping))
        assert all(len(row) == 6 for row in rows)
        return rows

    full = table(build_shopping_list(project, rooms))
    assert list(dict.fromkeys(row[0] for row in full)) == [STAGE_LABELS[s] for s in ROOM_ORDER]
    joined = [row for stage in STAGE_LABELS for row in table(build_shopping_list(project, rooms, stage=stage))]
    assert joined == full
    # Only the column titles when the project has nothing in the stage
    assert table(build_shopping_list(project, rooms[:1], stage="ALVENARIA")) == []
    assert ["Etapa", "Pintura"] in _csv_rows(
        export_shopping_list_csv(project, build_shopping_list(project, rooms, stage="PINTURA"))
    )
    assert not any(row[:1] == ["Etapa"] for row in _csv_rows(
        export_shopping_list_csv(project, build_shopping_list(project, rooms))
    ))


@pytest.fixture
def saved(client: TestClient, admin_headers: dict[str, str]) -> str:
    body = {"name": "Casa", "usage_type": "REFORMA"}
    url = f"/api/projects/{client.post('/api/projects', headers=admin_headers, json=body).json()['id']}"
    for room in (BATHROOM, WALL):
        assert client.post(f"{url}/rooms", headers=admin_headers, json=room).status_code == 201
    return url


def test_api_filters_by_stage(client: TestClient, admin_headers: dict[str, str], saved: str) -> None:
    def get(path: str):
        resp = client.get(f"{saved}{path}", headers=admin_headers)
        assert resp.status_code == 200, resp.text
        return resp

    everything = get("/shopping-list").json()
    assert everything["stage"] is None and [s["stage"] for s in everything["stages"]] == ROOM_ORDER
    assert {i["stage"] for i in get("/shopping-list?stage=PINTURA").json()["items"]} == {"PINTURA"}

    assert {row[0] for row in _csv_table(get("/export/csv").content)} == {STAGE_LABELS[s] for s in ROOM_ORDER}
    filtered = get("/export/csv?stage=PISOS_AZULEJOS&loss_override_pct=20")
    assert {row[0] for row in _csv_table(filtered.content)} == {"Pisos e Azulejos"}
    assert 'filename="calcmateriais-casa-pisos-e-azulejos.csv"' in filtered.headers["content-disposition"].lower()
    assert "3.1 Alvenaria" in _pdf_lines(get("/export/pdf").content)
    sections = [t for t in _pdf_lines(get("/export/pdf?stage=PINTURA").content) if t.startswith("3.")]
    assert sections == ["3. Lista de Compras por Etapa", "3.1 Pintura"]


@pytest.mark.parametrize("stage", ["COBERTURA", "alvenaria", "", "PINTURA' OR 1=1"])
def test_api_refuses_an_unknown_stage(
    client: TestClient, admin_headers: dict[str, str], saved: str, stage: str
) -> None:
    for path in ("/shopping-list", "/export/csv", "/export/pdf"):
        resp = client.get(f"{saved}{path}", headers=admin_headers, params={"stage": stage})
        assert resp.status_code == 422


def test_exports_record_the_stage(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], saved: str
) -> None:
    for query in ("?stage=ALVENARIA", "", "?stage=INVALIDA"):
        for kind in ("csv", "pdf"):
            client.get(f"{saved}/export/{kind}{query}", headers=admin_headers)
    audit_store.drain()
    events = db_session.query(AuditEvent).filter(AuditEvent.event_type.like("export%")).order_by(AuditEvent.id)
    assert [(e.event_type, e.details or {}) for e in events] == [
        ("export_csv", {"stage": "ALVENARIA"}),
        ("export_pdf", {"stage": "ALVENARIA"}),
        ("export_csv", {}),
        ("export_pdf", {}),
    ]


def test_registry_is_the_only_list_of_stages() -> None:
    assert [stage.code for stage in STAGES] == list(get_args(ConstructionStage)) == ORDER
    assert list(STAGE_LABELS.values()) == [
        "Concreto e Estrutura", "Alvenaria", "Telhado e Cobertura", "Revestimento de Base", "Impermeabilização",
        "Pisos e Azulejos", "Forro e Drywall", "Rodapés, Soleiras e Peitoris", "Pintura",
    ]


def test_a_new_stage_stays_hidden_without_materials(
    monkeypatch: pytest.MonkeyPatch, project: Project, rooms: list[Room]
) -> None:
    before = build_shopping_list(project, rooms)
    labels = list(STAGE_LABELS.items())
    labels.insert(2, ("COBERTURA", "Cobertura"))  # type: ignore[arg-type]
    monkeypatch.setattr(aggregator, "STAGE_LABELS", dict(labels))
    assert build_shopping_list(project, rooms) == before


@pytest.mark.parametrize(
    ("unit", "one", "many"),
    [
        ("sacos 50 kg", "saco de 50 kg", "sacos de 50 kg"),
        ("sacos 20 kg", "saco de 20 kg", "sacos de 20 kg"),
        ("barricas 25 kg", "barrica de 25 kg", "barricas de 25 kg"),
        ("caixas", "caixa", "caixas"),
        ("barras 3 m", "barra de 3 m", "barras de 3 m"),
        ("barra", "barra", "barras"),
        ("chapas 1,20 × 1,80 m", "chapa de 1,20 × 1,80 m", "chapas de 1,20 × 1,80 m"),
        ("un", "un", "un"),
        ("telhas", "telha", "telhas"),
        ("peças", "peça", "peças"),
        ("parafusos", "parafuso", "parafusos"),
        ("rolos 10 m", "rolo de 10 m", "rolos de 10 m"),
        ("balde 18 kg", "balde de 18 kg", "baldes de 18 kg"),
        ("caixas 18 kg", "caixa de 18 kg", "caixas de 18 kg"),
        ("latas 18 L", "lata de 18 L", "latas de 18 L"),
        ("galão 3,6 L", "galão de 3,6 L", "galões de 3,6 L"),
        ("m³", "m³", "m³"),
        ("kg", "kg", "kg"),
    ],
)
def test_units_in_the_singular_and_in_the_plural(unit: str, one: str, many: str) -> None:
    assert (unit_text(unit, 1), unit_text(unit, 2), unit_text(unit, 0.5)) == (one, many, many)
