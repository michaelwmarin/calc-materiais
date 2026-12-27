"""Snapshots of a project, and what changed between two of them.

A snapshot is never calculated again: it keeps the measures already described and the materials already
rounded, so that a new formula or a new field does not change, or fail to read, an old revision.
"""

from datetime import UTC, datetime, timedelta
from typing import Any
import uuid

from pydantic import TypeAdapter
from sqlalchemy.orm import Session

from app.models.element import ProjectElement
from app.models.project import Project
from app.models.room import Room
from app.schemas.comparison import MaterialList
from app.schemas.element import ElementCreate
from app.schemas.revision import FieldChange, PartChange, RestoredParts, SnapshotPart
from app.schemas.roof import RoofConfig
from app.schemas.room import WALL_LABELS, RoomConfigs, RoomCreate
from app.services.aggregator import build_shopping_list
from app.services.comparison import material_list
from app.services.concrete import describe_measures
from app.services.elements import known_elements, validate_config
from app.services.formatting import _fmt_measure_pt, _fmt_num_pt, _fmt_trimmed_pt
from app.services.rooms import ROOM_CONFIG_FIELDS, ROOM_FIELDS, room_from_payload, room_openings_area

SNAPSHOT_VERSION = 1
# The id and the column values of each room or element of a snapshot
SavedParts = list[tuple[str, dict[str, Any]]]
_ELEMENT = TypeAdapter(ElementCreate)

# Settings that open into others. A missing or disabled one shows up as "Desligado", alone
_GROUPS = {
    "masonry_config": "Alvenaria",
    "plaster_config": "Revestimento de base",
    "chapisco": "Chapisco",
    "reboco": "Reboco",
    "contrapiso": "Contrapiso",
    "tiling_config": "Pisos e azulejos",
    "painting_config": "Pintura",
    "finishes": "Rodapés, soleiras e peitoris",
    "baseboard": "Rodapé",
    "threshold": "Soleira",
    "sill": "Peitoril",
    "waterproofing": "Impermeabilização",
    "polymer": "Argamassa polimérica",
    "sheet": "Manta asfáltica",
    "acrylic": "Membrana acrílica",
    "protection": "Proteção mecânica",
    "drywall_ceiling": "Forro de drywall",
    "drywall_wall": "Parede de drywall",
}
# Label and unit of each setting. test_revisions.py checks that none of the schemas is missing
_FIELDS = {
    "anchors_enabled": ("Bucha ou pino na laje", ""),
    "anchors_un_hanger": ("Buchas ou pinos por tirante", ""),
    "boards_per_face": ("Chapas por face", ""),
    "insulation_enabled": ("Lã termoacústica", ""),
    "insulation_roll_m2": ("Rolo de lã", "m²"),
    "insulation_type": ("Tipo de lã", ""),
    "joiners_enabled": ("União F530", ""),
    "joiners_un_bar": ("Uniões por barra", ""),
    "manual_height_m": ("Altura informada", "m"),
    "manual_length_m": ("Extensão informada", "m"),
    "manual_openings_m2": ("Vãos informados", "m²"),
    "metal_screws_enabled": ("Parafuso metal-metal", ""),
    "metal_screws_un_m2": ("Parafusos metal-metal por m²", ""),
    "profile_bar_m": ("Barra de guias e montantes", "m"),
    "profile_mm": ("Perfil", ""),
    "screws_un_m": ("Parafusos por metro de montante", ""),
    "source": ("Medida da parede", ""),
    "stud_spacing_cm": ("Espaçamento dos montantes", "cm"),
    "tape_type": ("Fita", ""),
    "adhesive_consumption_kg_m2": ("Consumo de argamassa colante", "kg/m²"),
    "adhesive_type": ("Argamassa colante", ""),
    "base": ("Base da área", ""),
    "bar_length_m": ("Barra", "m"),
    "batten_bar_m": ("Barra da ripa", "m"),
    "batten_spacing_m": ("Espaçamento das ripas", "m"),
    "battens_enabled": ("Ripas", ""),
    "block_type": ("Bloco", ""),
    "board_size": ("Tamanho da chapa", ""),
    "board_type": ("Chapa", ""),
    "box_area_m2": ("Caixa do piso", "m²"),
    "cement_kg_m3": ("Cimento", "kg/m³"),
    "coats": ("Demãos", ""),
    "compound_kg_m2": ("Consumo de massa para juntas", "kg/m²"),
    "compound_pail_kg": ("Balde de massa para juntas", "kg"),
    "consumption_kg_m2": ("Consumo", "kg/m²"),
    "depth_cm": ("Largura da peça", "cm"),
    "doors_width_m": ("Largura das portas", "m"),
    "eave_m": ("Beiral", "m"),
    "end_overlap_m": ("Sobreposição longitudinal", "m"),
    "extra_area_m2": ("Área extra", "m²"),
    "f530_bar_m": ("Barra da canaleta F530", "m"),
    "f530_m_m2": ("Consumo de canaleta F530", "m/m²"),
    "faces": ("Faces", ""),
    "finishing": ("Fita e massa para juntas", ""),
    "fixers_enabled": ("Parafusos", ""),
    "fixers_un_m2": ("Parafusos por m²", ""),
    "fixers_un_sheet": ("Parafusos por telha", ""),
    "flashing_enabled": ("Rufos", ""),
    "flashing_length_m": ("Comprimento dos rufos", "m"),
    "floor_enabled": ("Piso", ""),
    "floor_reserve_boxes": ("Caixas de reserva do piso", ""),
    "gravel_m3_m3": ("Brita", "m³/m³"),
    "grout_consumption_kg_m2": ("Consumo de rejunte", "kg/m²"),
    "gutter_enabled": ("Calhas", ""),
    "gutter_length_m": ("Comprimento das calhas", "m"),
    "hangers_un_m2": ("Tirantes por m²", ""),
    "height_cm": ("Altura", "cm"),
    "include_ceiling": ("Pintar o teto", ""),
    "include_sealer": ("Selador", ""),
    "include_walls": ("Pintar as paredes", ""),
    "laying_pattern": ("Paginação", ""),
    "leveling_mm": ("Regularização", "mm"),
    "loss_pct": ("Perda", "%"),
    "metal_model": ("Telha metálica", ""),
    "metal_sale": ("Venda da telha", ""),
    "metal_width_m": ("Largura útil da telha", "m"),
    "mix": ("Traço", ""),
    "mortar_mix": ("Traço", ""),
    "overlap_pct": ("Sobreposição", "%"),
    "package_kg": ("Embalagem", "kg"),
    "paint_yield_m2_per_l": ("Rendimento da tinta", "m²/L"),
    "perimeter_bar_m": ("Barra do perímetro", "m"),
    "perimeter_profile": ("Perfil do perímetro", ""),
    "primer": ("Primer", ""),
    "primer_l_m2": ("Consumo de primer", "L/m²"),
    "purpose": ("Identificação da peça", ""),
    "purlin_bar_m": ("Barra da terça", "m"),
    "purlin_spacing_m": ("Espaçamento das terças", "m"),
    "purlins_enabled": ("Terças", ""),
    "putty_consumption_kg_m2": ("Consumo de massa", "kg/m²"),
    "putty_type": ("Massa", ""),
    "quantity": ("Quantidade", ""),
    "rafter_bar_m": ("Barra do caibro", "m"),
    "rafter_spacing_m": ("Espaçamento dos caibros", "m"),
    "rafters_enabled": ("Caibros", ""),
    "reinforcement_enabled": ("Tela de reforço", ""),
    "reinforcement_extra_m2": ("Tela em ralos e cantos", "m²"),
    "reinforcement_loss_pct": ("Perda da tela", "%"),
    "reinforcement_roll_m2": ("Rolo da tela", "m²"),
    "reinforcement_width_m": ("Largura da faixa de tela", "m"),
    "ridge_bar_m": ("Barra da cumeeira", "m"),
    "ridge_enabled": ("Cumeeira", ""),
    "ridge_length_m": ("Comprimento da cumeeira", "m"),
    "ridge_piece_m": ("Peça da cumeeira", "m"),
    "ridge_sale": ("Venda da cumeeira", ""),
    "ridge_un_m": ("Peças de cumeeira por metro", ""),
    "roll_area_m2": ("Rolo", "m²"),
    "sand_bulking_pct": ("Inchamento da areia", "%"),
    "sand_m3_m3": ("Areia", "m³/m³"),
    "screws_un_m2": ("Parafusos por m²", ""),
    "sealer_yield_m2_per_l": ("Rendimento do selador", "m²/L"),
    "sheet_length_m": ("Comprimento da telha", "m"),
    "sheet_width_m": ("Largura da telha", "m"),
    "side_m": ("Sobra lateral", "m"),
    "side_overlap_m": ("Sobreposição lateral", "m"),
    "slope_pct": ("Inclinação", "%"),
    "supply": ("Fornecimento", ""),
    "system": ("Sistema", ""),
    "tape_m_m2": ("Consumo de fita", "m/m²"),
    "tape_roll_m": ("Rolo de fita", "m"),
    "thickness_mm": ("Espessura", "mm"),
    "tiles_un_m2": ("Telhas por m²", ""),
    "trim_bar_m": ("Barra de calhas e rufos", "m"),
    "trim_loss_pct": ("Perda de calhas e rufos", "%"),
    "trim_sale": ("Venda de calhas e rufos", ""),
    "unit": ("Compra por", ""),
    "upturn_enabled": ("Subida nas paredes", ""),
    "upturn_height_m": ("Altura da subida", "m"),
    "wall_box_area_m2": ("Caixa da parede", "m²"),
    "wall_enabled": ("Parede", ""),
    "wall_faces": ("Faces pintadas", ""),
    "wall_reserve_boxes": ("Caixas de reserva da parede", ""),
    "wall_tile_height_m": ("Altura do azulejo", "m"),
    "waters": ("Águas", ""),
    "width_m": ("Largura", "m"),
    "wood_loss_pct": ("Perda do madeiramento", "%"),
}
_VALUES = {
    "48": "48 mm",
    "70": "70 mm",
    "90": "90 mm",
    "120x180": "1,20 × 1,80 m",
    "120x240": "1,20 × 2,40 m",
    "ABRIR": "de abrir",
    "ABRIR_DUPLA": "de abrir com 2 folhas",
    "AREA": "Área inclinada",
    "ARGAMASSA_POLIMERICA": "Argamassa polimérica",
    "BARRA": "Barra",
    "CALCADA": "Calçada ou piso externo",
    "CANTONEIRA": "Cantoneira",
    "CERAMICA": "Cerâmica",
    "CERAMICO_14x19x19": "Cerâmico 14x19x19",
    "CERAMICO_9x19x19": "Cerâmico 9x19x19",
    "CONCRETO_14x19x39": "Concreto 14x19x39",
    "CORRER": "de correr",
    "CUSTOM": "Consumos próprios",
    "DENTRO": "para dentro",
    "DIAGONAL": "Diagonal",
    "FIBROCIMENTO": "Fibrocimento",
    "FIM": "lado direito ou de baixo",
    "FORA": "para fora",
    "INICIO": "lado esquerdo ou de cima",
    "LAJE": "Laje",
    "M2": "m²",
    "MANTA_ASFALTICA": "Manta asfáltica",
    "MASSA_ACRILICA": "Massa acrílica",
    "MASSA_CORRIDA": "Massa corrida",
    "MEMBRANA_ACRILICA": "Membrana acrílica",
    "METALICA": "Metálica",
    "METRO": "Metro",
    "NENHUMA": "Nenhuma",
    "MANUAL": "Trecho informado",
    "OBRA": "Virado em obra",
    "PAPEL": "Papel",
    "PET": "Lã de PET",
    "PILAR": "Pilar",
    "PROJECAO": "Projeção",
    "RETO": "Reta",
    "ROCHA": "Lã de rocha",
    "SAPATA": "Sapata, bloco ou base",
    "SIMPLES": "Simples",
    "SUPERFICIE": "Paredes do cômodo",
    "TABICA": "Tabica",
    "TELADA": "Telada",
    "TERMOACUSTICA": "Termoacústica",
    "TIJOLO_MACICO": "Tijolo maciço",
    "UN": "Unidade",
    "USINADO": "Usinado",
    "VIDRO": "Lã de vidro",
    "VERGA": "Verga ou contraverga",
    "VIGA": "Viga ou baldrame",
    "VOLUME": "Volume direto",
}
_ROOM_KINDS = {"AMBIENTE": "Ambiente", "MURO": "Muro"}
_ELEMENT_KINDS = {"CONCRETO": "Concreto", "TELHADO": "Telhado"}
_WATERPROOFING_SETTINGS = {
    "ARGAMASSA_POLIMERICA": "polymer", "MANTA_ASFALTICA": "sheet", "MEMBRANA_ACRILICA": "acrylic",
}
# What each covering uses, by the start of the name of the setting
_ROOF_SYSTEM_PREFIXES = {
    "CERAMICA": ("tiles_", "ridge_un"),
    "FIBROCIMENTO": ("sheet_", "side_", "end_", "ridge_piece", "fixers_un_sheet"),
    "METALICA": ("metal_", "ridge_sale", "ridge_bar", "fixers_un_m2"),
}
_ROOF_OPTIONS = {
    "ridge_enabled": "ridge_", "fixers_enabled": "fixers_", "battens_enabled": "batten_",
    "rafters_enabled": "rafter_", "purlins_enabled": "purlin_", "gutter_enabled": "gutter_",
    "flashing_enabled": "flashing_",
}


# --- Snapshots ---


def snapshot_inputs(project: Project) -> dict[str, Any]:
    """Rooms and elements as they are now. Nothing about the owner, the address or the technical data."""
    return {
        "version": SNAPSHOT_VERSION,
        "project": {"name": project.name, "usage_type": project.usage_type},
        "rooms": [_snapshot_room(room) for room in project.rooms],
        "elements": [_snapshot_element(element) for element in known_elements(project)],
    }


def snapshot_materials(project: Project, loss_override_pct: float | None) -> MaterialList:
    return material_list(build_shopping_list(project, project.rooms, loss_override_pct), with_memory=False)


def dump_materials(materials: MaterialList) -> dict[str, Any]:
    return {"version": SNAPSHOT_VERSION, **materials.model_dump(exclude_none=True)}


def _snapshot_room(room: Room) -> dict[str, Any]:
    configs = RoomConfigs.model_validate({field: getattr(room, field) or None for field in ROOM_CONFIG_FIELDS})
    sides = (room.length_m, room.ceiling_height_m)
    if room.surface_type != "MURO":
        sides = (room.width_m, *sides)
    return {
        "id": room.id,
        **{field: getattr(room, field) for field in ROOM_FIELDS},
        # Every setting filled in, including those that the room was saved without
        **configs.model_dump(),
        "measures": f"{' × '.join(map(_fmt_measure_pt, sides))} m",
        "openings_total_m2": room_openings_area(room),
    }


def _snapshot_element(element: ProjectElement) -> dict[str, Any]:
    config = validate_config(element.element_type, element.config)
    if isinstance(config, RoofConfig):
        size, total = "", f"{_fmt_num_pt(config.sloped_area_m2)} m² inclinados"
        if config.base == "PROJECAO":
            size = f"{_fmt_measure_pt(config.length_m)} × {_fmt_measure_pt(config.width_m)} m"
    else:
        size = describe_measures(config) or ""
        total = f"{_fmt_trimmed_pt(config.quantity * config.unit_volume_m3, 4)} m³"
    return {
        "id": element.id,
        "element_type": element.element_type,
        "name": element.name,
        "config": config.model_dump(),
        "measures": f"{size} ({total})" if size else total,
    }


# --- Restoring ---


def read_inputs(inputs: dict[str, Any]) -> tuple[SavedParts, SavedParts]:
    """Rooms and elements ready to be written, checked as if they had just been filled in.

    What did not exist when the revision was saved takes its default. Raises ValueError or KeyError when
    something cannot be used, such as a type of element of a newer version.
    """
    if inputs["version"] != SNAPSHOT_VERSION:
        raise ValueError("Snapshot de outra versão.")
    rooms = [
        (room["id"], room_from_payload(RoomCreate.model_validate({f: room[f] for f in ROOM_FIELDS if f in room})))
        for room in inputs["rooms"]
    ]
    elements = [(e["id"], _ELEMENT.validate_python(e).model_dump()) for e in inputs["elements"]]
    return rooms, elements


def replace_parts(
    db: Session,
    model: type[Room] | type[ProjectElement],
    project_id: str,
    current: list[Room] | list[ProjectElement],
    wanted: SavedParts,
) -> RestoredParts:
    """Leave the project with `wanted` alone, in this order. Nothing is committed here.

    A deleted room or element comes back with its own id, a random UUID, so that it is still the same one in
    the comparison with any revision.
    """
    existing = {part.id: part for part in current}
    ids = {part_id for part_id, _ in wanted}
    removed = [part for part in current if part.id not in ids]
    for part in removed:
        db.delete(part)
    # The lists follow created_at, which a snapshot does not keep. All in the past: what is added later goes last
    start = datetime.now(UTC) - timedelta(milliseconds=len(wanted))
    recreated = 0
    for position, (part_id, values) in enumerate(wanted):
        part = existing.get(part_id)
        if part is None:
            recreated += 1
            # Not expected, but an id taken by another project must not be touched
            part = model(id=str(uuid.uuid4()) if db.get(model, part_id) else part_id, project_id=project_id)
            db.add(part)
        for field, value in values.items():
            setattr(part, field, value)
        part.created_at = start + timedelta(milliseconds=position)
    return RestoredParts(updated=len(wanted) - recreated, recreated=recreated, removed=len(removed))


# --- What changed ---


def snapshot_parts(inputs: dict[str, Any]) -> tuple[list[SnapshotPart], list[SnapshotPart]]:
    rooms, elements = ([SnapshotPart(**_identity(part)) for part in inputs[group]] for group in ("rooms", "elements"))
    return rooms, elements


def compare_inputs(a: dict[str, Any], b: dict[str, Any]) -> tuple[list[PartChange], list[PartChange]]:
    """The rooms and the elements that are not the same on both sides."""
    return (
        _compare_parts(a["rooms"], b["rooms"], _room_fields),
        _compare_parts(a["elements"], b["elements"], _element_fields),
    )


def _identity(part: dict[str, Any]) -> dict[str, str]:
    code = part.get("surface_type") or part["element_type"]
    kind = {**_ROOM_KINDS, **_ELEMENT_KINDS}.get(code, code)
    return {"id": part["id"], "name": part["name"], "kind": kind, "measures": part["measures"]}


def _compare_parts(a: list[dict[str, Any]], b: list[dict[str, Any]], fields_of: Any) -> list[PartChange]:
    before, now = {part["id"]: part for part in a}, {part["id"]: part for part in b}
    result = []
    for part in b:
        if part["id"] not in before:
            result.append(PartChange(**_identity(part), status="added"))
            continue
        old, new = fields_of(before[part["id"]]), fields_of(part)
        # On one side only: a setting of something that is off on the other, or that did not exist back then
        changes = [
            FieldChange(field=field, a=old[field], b=text)
            for field, text in new.items()
            if field in old and old[field] != text
        ]
        if changes:
            result.append(PartChange(**_identity(part), status="changed", changes=changes))
    removed = [PartChange(**_identity(part), status="removed") for part in a if part["id"] not in now]
    return result + removed


def _room_fields(room: dict[str, Any]) -> dict[str, str]:
    is_wall = room["surface_type"] == "MURO"
    fields = {"Nome": room["name"], "Tipo": _ROOM_KINDS.get(room["surface_type"], room["surface_type"])}
    if not is_wall:
        fields["Largura"] = _measure(room["width_m"])
    fields["Extensão" if is_wall else "Comprimento"] = _measure(room["length_m"])
    fields["Altura" if is_wall else "Pé-direito"] = _measure(room["ceiling_height_m"])
    fields["Área de vãos"] = f"{_fmt_num_pt(room['openings_total_m2'])} m²"
    extras = room.get("extras_config") or {}
    fields["Portas e janelas"] = "; ".join(map(_describe_opening, extras.get("openings", []))) or "Sem lista"
    for key in ("masonry_config", "plaster_config", "tiling_config", "painting_config"):
        _add_group(fields, _GROUPS[key], room.get(key))
    for key in ("finishes", "waterproofing", "drywall_ceiling", "drywall_wall"):
        config = extras.get(key)
        if key == "waterproofing" and config:
            chosen = _WATERPROOFING_SETTINGS.get(config["system"])
            unused = {name for name in _WATERPROOFING_SETTINGS.values() if name != chosen}
            config = _in_use({name: value for name, value in config.items() if name not in unused}, ("reinforcement",))
        elif key == "drywall_ceiling" and config:
            config = _in_use(config, ("joiners", "metal_screws", "anchors", "insulation"))
        elif key == "drywall_wall" and config:
            config = _in_use(config, ("insulation",))
            if config["source"] != "MANUAL":
                config = {name: value for name, value in config.items() if not name.startswith("manual_")}
        _add_group(fields, _GROUPS[key], config)
    return fields


def _in_use(config: dict[str, Any], options: tuple[str, ...]) -> dict[str, Any]:
    """Without the settings of the options that are off. A revision saved before an option had it off."""
    config = {**{f"{option}_enabled": False for option in options}, **config}
    off = tuple(f"{option}_" for option in options if not config[f"{option}_enabled"])
    return {name: value for name, value in config.items() if name.endswith("_enabled") or not name.startswith(off)}


def _element_fields(element: dict[str, Any]) -> dict[str, str]:
    config = element["config"]
    fields = {"Nome": element["name"]}
    if element["element_type"] == "TELHADO":
        fields["Medidas"] = element["measures"]
        used = _roof_settings(config)
    else:
        # A revision saved before these settings had the base mix and no purpose
        config = {"purpose": None, "sand_bulking_pct": 0.0, **config}
        fields["Tipo"] = _text(config["shape"], "")
        fields["Identificação da peça"] = _text(config["purpose"] or "Nenhuma", "")
        fields["Medidas"] = element["measures"]
        used = ["supply", "loss_pct"]
        if config["supply"] == "OBRA":
            used += ["mix", "sand_bulking_pct"]
            if config["mix"] == "CUSTOM":
                used += ["cement_kg_m3", "sand_m3_m3", "gravel_m3_m3"]
    _add_group(fields, "", {key: config[key] for key in used if key in config})
    return fields


def _roof_settings(config: dict[str, Any]) -> list[str]:
    """The settings that count in this roof; the others are just kept, with whatever they had."""
    skipped = ["length_m", "width_m", "area_m2"]  # already in the measures
    if config["base"] == "AREA":
        skipped += ["eave_m", "waters", "slope_pct"]
    for system, prefixes in _ROOF_SYSTEM_PREFIXES.items():
        if system != config["system"]:
            skipped += prefixes
    for option, prefix in _ROOF_OPTIONS.items():
        if not config.get(option):
            skipped.append(prefix)
    return [key for key in config if key in _ROOF_OPTIONS or not key.startswith(tuple(skipped))]


def _add_group(fields: dict[str, str], prefix: str, config: dict[str, Any] | None) -> None:
    if config is None or "enabled" in config:
        enabled = bool(config and config["enabled"])
        fields[prefix] = "Ligado" if enabled else "Desligado"
        if not enabled:
            return
    start = f"{prefix} · " if prefix else ""
    for key, value in (config or {}).items():
        if key in _GROUPS:
            _add_group(fields, start + _GROUPS[key], value)
        elif key != "enabled":
            label, unit = _FIELDS.get(key, (key, ""))
            fields[start + label] = _text(value, unit)


def _text(value: Any, unit: str) -> str:
    if value is None:
        return "Padrão"
    if isinstance(value, bool):
        return "Sim" if value else "Não"
    if isinstance(value, str):
        return _VALUES.get(value, value)
    return f"{_fmt_trimmed_pt(value, 4)}{'' if unit in ('', '%') else ' '}{unit}"


def _measure(value: float) -> str:
    return f"{_fmt_measure_pt(value)} m"


def _describe_opening(opening: dict[str, Any]) -> str:
    text = f"{opening['kind'].capitalize()} {_fmt_measure_pt(opening['width_m'])} × {_measure(opening['height_m'])}"
    if opening["quantity"] > 1:
        text = f"{opening['quantity']} × {text}"
    if opening["label"]:
        text += f" ({opening['label']})"
    if opening["wall"]:
        text += f", parede {WALL_LABELS.get(opening['wall'], opening['wall'])}"
        if opening["offset_m"] is not None:
            text += f" a {_measure(opening['offset_m'])}"
    for field in ("door_type", "door_side", "door_swing"):
        if value := opening.get(field):  # missing in the older revisions
            text += f", {_VALUES.get(value, value)}"
    return text
