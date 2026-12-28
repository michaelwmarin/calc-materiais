"""Doors and windows in the PDF report: one line per opening, the summary to quote them, and the totals."""

import base64
import re
from typing import Any
import zlib

import pytest

from app.models.project import Project
from app.models.room import Room
from app.schemas.calculation import Opening
from app.services.aggregator import build_shopping_list
from app.services.exporter import OPENINGS_NOTE, export_shopping_list_csv, export_shopping_list_pdf
from app.services.formatting import _fmt_num_pt
from app.services.openings import _direction, _position, build_openings_report

EMPTY = "Nenhuma porta ou janela cadastrada."


def door(width_m: float = 0.8, height_m: float = 2.1, **more: Any) -> dict[str, Any]:
    return {"kind": "porta", "width_m": width_m, "height_m": height_m, **more}


def window(width_m: float = 1.2, height_m: float = 1.2, **more: Any) -> dict[str, Any]:
    return {"kind": "janela", "width_m": width_m, "height_m": height_m, **more}


def room(name: str, *openings: dict[str, Any], manual: float = 0.0, **more: Any) -> Room:
    values = {"surface_type": "AMBIENTE", "width_m": 4.0, "length_m": 5.0, "ceiling_height_m": 2.8, **more}
    extras = {"openings": list(openings), "openings_source": values.pop("source", "LISTA")}
    return Room(
        id=name, project_id="p", name=name, openings_area_m2=manual, painting_config={"enabled": True},
        extras_config=extras if openings else None, **values,
    )


@pytest.fixture
def project() -> Project:
    return Project(id="p", owner_id="u", name="Casa", usage_type="RESIDENCIAL", notes="Fim")


@pytest.fixture
def rooms() -> list[Room]:
    return [
        room(
            "Sala",
            door(door_type="ABRIR", door_side="FIM", door_swing="FORA", wall="INFERIOR", offset_m=0.4),
            door(1.6, door_type="ABRIR_DUPLA", wall="SUPERIOR"),
            window(wall="DIREITA", offset_m=2.0),
        ),
        room("Corredor central"),
        room("Quarto", door(), window(quantity=2)),
        room("Suíte", door(door_type="CORRER", door_side="FIM"), door(0.73, label="Closet & <banho>")),
    ]


def _render(project: Project, rooms: list[Room]) -> tuple[list[str], str]:
    """Each cell or paragraph of the PDF as one text, and everything together."""
    pdf = export_shopping_list_pdf(project, rooms, build_shopping_list(project, rooms))
    cells = []
    for stream in re.findall(rb"stream\r?\n(.*?)endstream", pdf, re.DOTALL):
        try:
            content = zlib.decompress(base64.a85decode(stream.strip().removesuffix(b"~>")))
        except (ValueError, zlib.error):
            continue
        for block in re.findall(rb"BT(.*?)ET", content, re.DOTALL):
            # T* starts another line of the same cell
            parts = re.findall(rb"\(((?:\\.|[^\\)])*)\) Tj|(T\*)", block, re.DOTALL)
            text = b"".join(b" " if new_line else part for part, new_line in parts)
            text = re.sub(rb"\\([0-7]{3})", lambda m: bytes([int(m[1], 8)]), text)
            text = re.sub(rb"\\(.)", rb"\1", text).decode("cp1252").replace("\xa0", " ")
            if text := re.sub(r"\s+", " ", text).strip():
                cells.append(text)
    return cells, " ".join(cells)


def _section(cells: list[str], start: str, end: str) -> list[str]:
    return cells[cells.index(start) + 1 : cells.index(end)]


def _rows(cells: list[str], columns: int) -> list[list[str]]:
    return [cells[i : i + columns] for i in range(0, len(cells), columns)]


def test_pdf_lists_each_opening_and_the_total_of_the_rooms(project: Project, rooms: list[Room]) -> None:
    cells, text = _render(project, rooms)
    detail = _section(cells, "2.1 Detalhamento por cômodo", "2.2 Quadro resumo para cotação")
    total = detail.index("Total")
    assert _rows(detail[:total], 6) == [
        ["Ambiente / Superfície", "Tipo / Configuração", "Qtd.", "Dimensões (L × A)", "Área (m²)", "Posição"],
        ["Sala", "Porta de abrir, 1 folha — dobradiças: direita; abre para fora", "1", "0,80 × 2,10 m", "1,68",
         "Parede inferior, a 0,40 m do canto da esquerda"],
        ["Sala", "Porta de abrir, 2 folhas — abre para dentro", "1", "1,60 × 2,10 m", "3,36",
         "Parede superior, posição ilustrativa"],
        ["Sala", "Janela", "1", "1,20 × 1,20 m", "1,44", "Parede direita, a 2,00 m do canto de cima"],
        ["Quarto", "Porta de abrir, 1 folha — abertura não informada", "1", "0,80 × 2,10 m", "1,68", "Não definida"],
        ["Quarto", "Janela", "2", "1,20 × 1,20 m", "2,88", "Não definida"],
        ["Suíte", "Porta de correr — corre para: direita ou baixo; por dentro", "1", "0,80 × 2,10 m", "1,68",
         "Não definida"],
        ["Suíte", "Porta de abrir, 1 folha (Closet & <banho>) — abertura não informada", "1", "0,73 × 2,10 m", "1,53",
         "Não definida"],
    ]
    assert detail[total:] == ["Total", "8", "14,25"]
    column = _rows(_section(cells, "1. Cômodos e Superfícies (4)", "2. Portas e Janelas (Esquadrias)"), 4)
    areas = [float(row[3].replace(",", ".")) for row in column[1:]]
    assert areas == [6.48, 0.0, 4.56, 3.21] and _fmt_num_pt(sum(areas)) == "14,25"
    assert "■" not in text and EMPTY not in text


def test_pdf_summary_adds_up_the_equal_ones(project: Project, rooms: list[Room]) -> None:
    cells, text = _render(project, rooms)
    summary = _section(cells, "2.2 Quadro resumo para cotação", "3. Lista de Compras por Etapa")
    total = summary.index("Total")
    assert _rows(summary[:total], 4) == [
        ["Tipo / Configuração", "Dimensões (L × A)", "Qtd. total", "Área total (m²)"],
        ["Porta de abrir, 1 folha (Closet & <banho>)", "0,73 × 2,10 m", "1", "1,53"],
        # Side and direction do not split the equal ones
        ["Porta de abrir, 1 folha", "0,80 × 2,10 m", "2", "3,36"],
        ["Porta de abrir, 2 folhas", "1,60 × 2,10 m", "1", "3,36"],
        ["Porta de correr", "0,80 × 2,10 m", "1", "1,68"],
        ["Janela", "1,20 × 1,20 m", "3", "4,32"],
    ]
    assert summary[total : total + 3] == ["Total", "8", "14,25"]
    assert OPENINGS_NOTE in text


def test_type_and_position_change_only_the_detail(project: Project) -> None:
    def outside(*openings: dict[str, Any]) -> tuple[list[str], list[str]]:
        cells, _ = _render(project, [room("Sala", *openings)])
        start, end = cells.index("2.1 Detalhamento por cômodo"), cells.index("2.2 Quadro resumo para cotação")
        return [c for c in cells[:start] + cells[end:] if "Emitido em" not in c], cells[start:end]

    placed = door(door_type="ABRIR", door_side="FIM", door_swing="FORA", wall="SUPERIOR", offset_m=1.0)
    rest, detail = outside(door(), window())
    placed_rest, placed_detail = outside(placed, window(wall="DIREITA"))
    assert rest == placed_rest and detail != placed_detail


@pytest.mark.parametrize(
    ("manual", "text"),
    [(0.0, EMPTY), (3.2, f"{EMPTY} Os 3,20 m² de vãos da seção 1 foram digitados sem lista.")],
)
def test_pdf_without_openings_has_a_sentence_and_no_table(project: Project, manual: float, text: str) -> None:
    cells, _ = _render(project, [room("Corredor", manual=manual)])
    assert _section(cells, "2. Portas e Janelas (Esquadrias)", "3. Lista de Compras por Etapa") == [text]
    assert not any(c.startswith("2.") and c != "2. Portas e Janelas (Esquadrias)" for c in cells)


def test_a_typed_area_has_its_own_line(project: Project) -> None:
    report = build_openings_report([
        room("Sala", window()),
        room("Garagem", manual=2.5),
        room("Quarto", door(), manual=1.0, source="MANUAL"),
    ])
    assert [(line.room, line.kind, line.area) for line in report.lines] == [
        ("Sala", "Janela", "1,44"),
        ("Garagem", "Área digitada no cômodo, sem lista", "2,50"),
        ("Quarto", "Porta de abrir, 1 folha — abertura não informada", "1,68"),
        ("Quarto", "Ajuste para a área digitada no cômodo", "-0,68"),
    ]
    assert (report.total_area_m2, report.listed_area_m2, report.pieces) == (4.94, 3.12, 2)


@pytest.mark.parametrize(
    ("opening", "is_wall", "text"),
    [
        (door(1.43, door_type="CORRER"), False, ""),  # two leaves inside the opening: nothing to choose
        (door(door_type="CORRER", wall="ESQUERDA", door_swing="FORA"), False, "corre para: cima; por fora"),
        (door(1.43, door_swing="FORA"), False, "abre para fora"),  # wide and without a type: two leaves
        (door(door_side="FIM", wall="DIREITA"), False, "dobradiças: baixo; abre para dentro"),
        (door(door_type="ABRIR", door_side="FIM"), True, ""),
        (window(), False, ""),
    ],
)
def test_direction_as_in_the_form(opening: dict[str, Any], is_wall: bool, text: str) -> None:
    assert _direction(Opening(**opening), is_wall) == text


def test_position_on_a_wall_seen_from_the_front() -> None:
    placed = Opening(**door(wall="FRONTAL", offset_m=1.255))
    assert _position(placed).replace("\xa0", " ") == "Parede frontal, a 1,255 m do canto da esquerda"


def test_long_tables_repeat_the_titles_and_the_csv_is_the_same(project: Project) -> None:
    many = [room(f"Quarto {i}", door(0.6 + i / 100, door_type="ABRIR"), window()) for i in range(40)]
    cells, _ = _render(project, many)
    assert cells.count("Posição") > 2
    assert cells.count("Qtd. total") > 1
    plain = [room(r.name, manual=build_openings_report([r]).total_area_m2) for r in many]
    csv = export_shopping_list_csv(project, build_shopping_list(project, many)).decode("utf-8-sig")
    header = "Categoria;Material;Especificação;Quantidade;Unidade;Embalagem sugerida"
    assert header in csv.splitlines() and "Janela" not in csv
    assert csv == export_shopping_list_csv(project, build_shopping_list(project, plain)).decode("utf-8-sig")
