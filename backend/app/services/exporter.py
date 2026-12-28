"""CSV and ReportLab PDF exporters for CalcMateriais shopping lists."""

import csv
from datetime import UTC, datetime
import io
import logging
from xml.sax.saxutils import escape as xml_escape

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import CondPageBreak, Flowable, Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models.branding import UserBranding
from app.models.project import Project
from app.models.room import Room
from app.schemas.calculation import ShoppingListResponse
from app.schemas.element import ConcreteConfig
from app.schemas.roof import RoofConfig
from app.services.concrete import STRUCTURAL_NOTE, calculate_concrete, describe_measures, element_title
from app.services.elements import known_elements
from app.services.formatting import _fmt_datetime_brt, _fmt_num_pt, _fmt_qty_pt, _fmt_trimmed_pt
from app.services.openings import build_openings_report
from app.services.roof import METAL_LABELS, ROOF_NOTE, SYSTEM_LABELS, describe_roof
from app.services.rooms import room_openings_area
from app.services.stages import STAGE_LABELS

logger = logging.getLogger("calcmateriais.exporter")

NORMATIVE_FOOTER_TEXT = (
    "AVISO NORMATIVO: Os quantitativos apresentados são estimativas de planejamento sujeitas às "
    "especificações técnicas dos fabricantes, condições reais de execução em obra e às normas "
    "técnicas vigentes — em especial ABNT NBR 15575 (Edificações habitacionais — Desempenho) e "
    "ABNT NBR 16280 (Reforma em edificações — Sistema de gestão de reformas)."
)

OPENINGS_NOTE = (
    "Vãos conforme o cadastro da obra. O tipo e o sentido de abertura são orientativos: confira as medidas e as "
    "especificações finais na obra antes de comprar ou mandar fabricar."
)

USAGE_LABELS = {
    "RESIDENCIAL": "Residencial",
    "COMERCIAL": "Comercial",
    "REFORMA": "Reforma",
}


def _csv_text(value: str) -> str:
    """Keep user text from being run as a formula by Excel, LibreOffice or Google Sheets."""
    return f"'{value}" if value.lstrip()[:1] in ("=", "+", "-", "@") or value[:1] in ("\t", "\r") else value


def export_shopping_list_csv(project: Project, shopping_list: ShoppingListResponse) -> bytes:
    """Export consolidated shopping list as UTF-8 BOM CSV with semicolon separator."""
    output = io.StringIO()
    writer = csv.writer(output, delimiter=";")

    writer.writerow(["CalcMateriais — Lista de Compras (Suíte CalcObra)"])
    writer.writerow(["Obra", _csv_text(project.name)])
    writer.writerow(["Tipo / Uso", USAGE_LABELS.get(project.usage_type, project.usage_type)])
    if project.technical_responsible:
        writer.writerow(["Responsável Técnico", _csv_text(project.technical_responsible)])
    if project.art_rrt_number:
        writer.writerow(["ART / RRT", _csv_text(project.art_rrt_number)])
    if project.permit_number:
        writer.writerow(["Alvará", _csv_text(project.permit_number)])
    if project.address:
        writer.writerow(["Endereço / Município", _csv_text(project.address)])
    if shopping_list.loss_override_pct is not None:
        writer.writerow(["Perda global aplicada (%)", f"{_fmt_num_pt(shopping_list.loss_override_pct, 1)}%"])
    if shopping_list.stage:
        writer.writerow(["Etapa", STAGE_LABELS[shopping_list.stage]])
    writer.writerow([])

    writer.writerow(["Categoria", "Material", "Especificação", "Quantidade", "Unidade", "Embalagem sugerida"])
    for item in shopping_list.items:
        # Plain decimal comma, no thousands separator: Excel PT-BR must import it as a number
        qty_str = f"{item.quantity:.2f}".rstrip("0").rstrip(".").replace(".", ",")
        writer.writerow([
            item.category,
            item.material,
            item.specification,
            qty_str,
            item.unit,
            item.packaging_note or "",
        ])

    writer.writerow([])
    for note in (shopping_list.structural_note, shopping_list.roof_note):
        if note:
            writer.writerow([note])
    writer.writerow([NORMATIVE_FOOTER_TEXT])
    return output.getvalue().encode("utf-8-sig")


def _draw_footer(canvas, doc) -> None:
    canvas.saveState()
    page_w, _ = A4
    canvas.setStrokeColor(colors.HexColor("#CBD5E1"))
    canvas.setLineWidth(0.6)
    canvas.line(18 * mm, 24 * mm, page_w - 18 * mm, 24 * mm)

    style = ParagraphStyle(
        "NormativeFooter",
        fontName="Helvetica",
        fontSize=7.2,
        leading=9.2,
        textColor=colors.HexColor("#475569"),
    )
    para = Paragraph(NORMATIVE_FOOTER_TEXT, style)
    _, h = para.wrap(page_w - 36 * mm, 20 * mm)
    para.drawOn(canvas, 18 * mm, 22 * mm - h)

    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#64748B"))
    canvas.drawRightString(page_w - 18 * mm, 8 * mm, f"CalcMateriais (CalcObra) • Página {doc.page}")
    canvas.restoreState()


def _logo_flowable(branding: UserBranding) -> Image:
    """Logo within 50 x 20 mm, keeping its proportions and never above its natural size."""
    data = branding.logo_bytes or b""
    # ReportLab embeds JPEG data without decoding it: this is what detects a damaged image
    with PILImage.open(io.BytesIO(data), formats=["PNG", "JPEG"]) as image:
        image.load()
        width, height = image.size
    scale = min(50 * mm / width, 20 * mm / height, 1.0)
    return Image(io.BytesIO(data), width=width * scale, height=height * scale, hAlign="LEFT")


def _branding_header(branding: UserBranding, with_logo: bool) -> list[Flowable]:
    """Logo on the left, office name and contact beside it. Empty when nothing was configured."""
    logo = _logo_flowable(branding) if with_logo else None
    name_style = ParagraphStyle(
        "BrandName", fontName="Helvetica-Bold", fontSize=12, leading=14.5, textColor=colors.HexColor("#0F172A")
    )
    contact_style = ParagraphStyle(
        "BrandContact", fontName="Helvetica", fontSize=8.5, leading=11.5, textColor=colors.HexColor("#475569")
    )
    texts = []
    if branding.company_name:
        texts.append(Paragraph(xml_escape(branding.company_name), name_style))
    contact = [branding.registration, branding.phone, branding.email, branding.website]
    if any(contact):
        texts.append(Paragraph(" • ".join(xml_escape(value) for value in contact if value), contact_style))
    if logo and texts:
        row, widths = [logo, texts], [logo.drawWidth + 5 * mm, 174 * mm - logo.drawWidth - 5 * mm]
    elif logo or texts:
        row, widths = [logo or texts], [174 * mm]
    else:
        return []
    header = Table([row], colWidths=widths)
    header.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LINEBELOW", (0, 0), (-1, -1), 0.75, colors.HexColor("#CBD5E1")),
        ])
    )
    return [header, Spacer(1, 8)]


def export_shopping_list_pdf(
    project: Project,
    rooms: list[Room],
    shopping_list: ShoppingListResponse,
    branding: UserBranding | None = None,
) -> bytes:
    """Technical A4 report, with the owner's brand on top when there is one.

    A logo that cannot be drawn is left out: it never prevents the download.
    """
    if branding and branding.logo_bytes:
        try:
            return _render_pdf(project, rooms, shopping_list, _branding_header(branding, with_logo=True))
        except Exception as exc:  # noqa: BLE001 - a logo never prevents the download
            logger.warning("Logo ignorada no PDF (%s): project=%s", type(exc).__name__, project.id)
    header = _branding_header(branding, with_logo=False) if branding else []
    return _render_pdf(project, rooms, shopping_list, header)


def _render_pdf(
    project: Project,
    rooms: list[Room],
    shopping_list: ShoppingListResponse,
    header: list[Flowable],
) -> bytes:
    """Render a technical A4 PDF report with technical header, room summary, doors and windows, one table per stage, and ABNT footer."""
    stage_label = STAGE_LABELS[shopping_list.stage] if shopping_list.stage else None
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=30 * mm,
        title=f"CalcMateriais - {project.name}" + (f" - {stage_label}" if stage_label else ""),
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=16,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=2,
    )
    subtitle_style = ParagraphStyle(
        "DocSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    section_style = ParagraphStyle(
        "SectionTitle",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        textColor=colors.HexColor("#C2410C"),
        spaceBefore=10,
        spaceAfter=6,
    )
    stage_style = ParagraphStyle(
        "StageTitle",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=9.5,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=8,
        spaceAfter=4,
    )
    cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#0F172A"),
    )
    header_cell_style = ParagraphStyle(
        "TableHeaderCell",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11,
        textColor=colors.white,
    )

    story: list[Flowable] = [*header]
    now_str = _fmt_datetime_brt(datetime.now(UTC))
    story.append(Paragraph("CalcMateriais — Relatório de Quantitativo e Lista de Compras", title_style))
    story.append(
        Paragraph(
            "Módulo da suíte CalcObra • "
            + (f"Somente a etapa {stage_label} • " if stage_label else "")
            + f"Emitido em {now_str}",
            subtitle_style,
        )
    )

    # Technical Header Box
    tech_rows = [
        [Paragraph("<b>Obra:</b>", cell_style), Paragraph(xml_escape(project.name), cell_style)],
        [
            Paragraph("<b>Tipo / Uso:</b>", cell_style),
            Paragraph(xml_escape(USAGE_LABELS.get(project.usage_type, project.usage_type)), cell_style),
        ],
    ]
    if project.technical_responsible:
        tech_rows.append([
            Paragraph("<b>Responsável Técnico:</b>", cell_style),
            Paragraph(xml_escape(project.technical_responsible), cell_style),
        ])
    if project.art_rrt_number:
        tech_rows.append([
            Paragraph("<b>ART / RRT:</b>", cell_style),
            Paragraph(xml_escape(project.art_rrt_number), cell_style),
        ])
    if project.permit_number:
        tech_rows.append([
            Paragraph("<b>Alvará:</b>", cell_style),
            Paragraph(xml_escape(project.permit_number), cell_style),
        ])
    if project.address:
        tech_rows.append([
            Paragraph("<b>Endereço / Município:</b>", cell_style),
            Paragraph(xml_escape(project.address), cell_style),
        ])
    if shopping_list.loss_override_pct is not None:
        tech_rows.append([
            Paragraph("<b>Perda global aplicada:</b>", cell_style),
            Paragraph(f"{_fmt_num_pt(shopping_list.loss_override_pct, 1)}%", cell_style),
        ])

    if stage_label:
        tech_rows.append([Paragraph("<b>Etapa:</b>", cell_style), Paragraph(stage_label, cell_style)])

    tech_table = Table(tech_rows, colWidths=[45 * mm, 129 * mm])
    tech_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
            ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#CBD5E1")),
            ("INNERGRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#E2E8F0")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    story.append(tech_table)

    # Rooms Summary
    story.append(Paragraph(f"1. Cômodos e Superfícies ({len(rooms)})", section_style))
    room_rows = [
        [
            Paragraph("Ambiente / Superfície", header_cell_style),
            Paragraph("Tipo", header_cell_style),
            Paragraph("Dimensões (m)", header_cell_style),
            Paragraph("Vãos (m²)", header_cell_style),
        ]
    ]
    for r in rooms:
        dims = (
            f"Comp. {_fmt_num_pt(r.length_m, 2)} × Alt. {_fmt_num_pt(r.ceiling_height_m, 2)}"
            if r.surface_type == "MURO"
            else f"{_fmt_num_pt(r.width_m, 2)} × {_fmt_num_pt(r.length_m, 2)} × PD {_fmt_num_pt(r.ceiling_height_m, 2)}"
        )
        room_rows.append([
            Paragraph(xml_escape(r.name), cell_style),
            Paragraph("Muro / Parede" if r.surface_type == "MURO" else "Ambiente", cell_style),
            Paragraph(dims, cell_style),
            Paragraph(_fmt_num_pt(room_openings_area(r), 2), cell_style),
        ])
    room_table = Table(room_rows, colWidths=[64 * mm, 32 * mm, 54 * mm, 24 * mm], repeatRows=1)
    summary_table_style = TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ])
    room_table.setStyle(summary_table_style)
    story.append(room_table)

    def add_elements(title: str, headers: list[str], rows: list[list[str]], note: str) -> None:
        """One table for each type of element that the project has, with its warning."""
        story.append(CondPageBreak(35 * mm))
        story.append(Paragraph(f"{title}, fora dos cômodos ({len(rows)})", stage_style))
        cells = [[Paragraph(text, header_cell_style) for text in headers]]
        cells += [[Paragraph(xml_escape(text), cell_style) for text in row] for row in rows]
        table = Table(cells, colWidths=[64 * mm, 32 * mm, 54 * mm, 24 * mm], repeatRows=1)
        table.setStyle(summary_table_style)
        story.extend([table, Spacer(1, 4), Paragraph(f"<b>{xml_escape(note)}</b>", cell_style)])

    concrete_rows, roof_rows = [], []
    for element in known_elements(project):
        if element.element_type == "TELHADO":
            roof = RoofConfig.model_validate(element.config)
            system = METAL_LABELS[roof.metal_model] if roof.system == "METALICA" else SYSTEM_LABELS[roof.system]
            roof_rows.append([element.name, system, describe_roof(roof), _fmt_num_pt(roof.sloped_area_m2, 2)])
            continue
        concrete = ConcreteConfig.model_validate(element.config)
        concrete_rows.append([
            element_title(element.name, concrete),
            "Usinado" if concrete.supply == "USINADO" else "Virado em obra",
            describe_measures(concrete) or "Volume informado",
            _fmt_trimmed_pt(calculate_concrete(concrete).volume_m3, 4),
        ])
    if concrete_rows:
        headers = ["Elemento", "Fornecimento", "Medidas", "Volume (m³)"]
        add_elements("1.1 Elementos de concreto", headers, concrete_rows, STRUCTURAL_NOTE)
    if roof_rows:
        headers = ["Telhado", "Sistema", "Projeção e inclinação", "Área incl. (m²)"]
        add_elements(f"1.{2 if concrete_rows else 1} Telhados", headers, roof_rows, ROOF_NOTE)

    # Doors and windows: where each one is, then the equal ones together to ask for prices
    openings = build_openings_report(rooms)

    def add_openings(title: str, headers: list[str], rows: list[list[str]], total: list[str], widths: list[int]) -> None:
        story.append(CondPageBreak(35 * mm))
        story.append(Paragraph(title, stage_style))
        cells = [[Paragraph(text, header_cell_style) for text in headers]]
        cells += [[Paragraph(xml_escape(text), cell_style) for text in row] for row in rows]
        cells.append([Paragraph(f"<b>{text}</b>", cell_style) for text in total])
        table = Table(cells, colWidths=[width * mm for width in widths], repeatRows=1)
        table.setStyle(summary_table_style)
        # The total never goes alone to the next page
        table.setStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#E2E8F0")),
            ("NOSPLIT", (0, -2), (-1, -1)),
        ])
        story.append(table)

    story.append(CondPageBreak(45 * mm))
    story.append(Paragraph("2. Portas e Janelas (Esquadrias)", section_style))
    if not openings.summary:
        text = "Nenhuma porta ou janela cadastrada."
        if openings.total_area_m2:
            text += f" Os {_fmt_num_pt(openings.total_area_m2, 2)} m² de vãos da seção 1 foram digitados sem lista."
        story.append(Paragraph(text, cell_style))
    else:
        add_openings(
            "2.1 Detalhamento por cômodo",
            ["Ambiente / Superfície", "Tipo / Configuração", "Qtd.", "Dimensões (L\xa0×\xa0A)", "Área (m²)", "Posição"],
            [[line.room, line.kind, line.quantity, line.size, line.area, line.position] for line in openings.lines],
            ["Total", "", str(openings.pieces), "", _fmt_num_pt(openings.total_area_m2, 2), ""],
            [28, 58, 11, 25, 15, 37],
        )
        add_openings(
            "2.2 Quadro resumo para cotação",
            ["Tipo / Configuração", "Dimensões (L × A)", "Qtd. total", "Área total (m²)"],
            [[line.kind, line.size, str(line.quantity), _fmt_num_pt(line.area_m2, 2)] for line in openings.summary],
            ["Total", "", str(openings.pieces), _fmt_num_pt(openings.listed_area_m2, 2)],
            [78, 40, 26, 30],
        )
        story.extend([Spacer(1, 4), Paragraph(OPENINGS_NOTE, cell_style)])

    # Shopping list: one titled table per stage, in construction order
    story.append(CondPageBreak(50 * mm))
    story.append(Paragraph("3. Lista de Compras por Etapa", section_style))
    if not shopping_list.items:
        empty = (
            f"Nenhum material da etapa {stage_label} nesta obra."
            if stage_label
            else "Nenhum módulo de cálculo habilitado nesta obra."
        )
        story.append(Paragraph(empty, cell_style))
    for number, group in enumerate(shopping_list.categories, start=1):
        # Never leaves a stage title alone at the bottom of a page
        story.append(CondPageBreak(35 * mm))
        story.append(Paragraph(f"3.{number} {xml_escape(group.category)}", stage_style))
        item_rows = [
            [
                Paragraph("Material", header_cell_style),
                Paragraph("Especificação / Embalagem", header_cell_style),
                Paragraph("Qtd.", header_cell_style),
                Paragraph("Unid.", header_cell_style),
            ]
        ]
        for item in group.items:
            # Kept together: the line would break between "c/" and "perda"
            spec_text = xml_escape(item.specification).replace(" m² c/ perda", "\xa0m²\xa0c/\xa0perda")
            if item.packaging_note:
                spec_text = f"{spec_text} — <b>{xml_escape(item.packaging_note)}</b>"
            item_rows.append([
                Paragraph(f"<b>{xml_escape(item.material)}</b>", cell_style),
                Paragraph(spec_text, cell_style),
                Paragraph(_fmt_qty_pt(item.quantity), cell_style),
                Paragraph(xml_escape(item.unit), cell_style),
            ])
        item_table = Table(
            item_rows,
            colWidths=[58 * mm, 76 * mm, 17 * mm, 23 * mm],
            repeatRows=1,
        )
        item_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#C2410C")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FFF7ED")]),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ])
        )
        story.append(item_table)
    if shopping_list.cement_note:
        story.append(Spacer(1, 6))
        story.append(Paragraph(xml_escape(shopping_list.cement_note), cell_style))

    story.append(Spacer(1, 8))
    if project.notes:
        story.append(Paragraph("4. Observações da Obra", section_style))
        story.append(Paragraph(xml_escape(project.notes).replace("\n", "<br/>"), cell_style))

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return buf.getvalue()
