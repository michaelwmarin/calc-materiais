"""Isolated construction material calculation engine (pure functions, zero DB coupling).

Covers the construction stages based on standard Brazilian TCPO/SINAPI consumption references:
1. Alvenaria (masonry blocks & laying mortar)
2. Revestimento de base (chapisco, reboco/emboço, contrapiso)
3. Pisos e Azulejos (tiles, boxes, AC-I/AC-II/AC-III adhesive, grout)
4. Pintura (sealer, putty, paint broken into 18 L cans and 3.6 L gallons)

Openings, baseboards, thresholds and window sills are in `finishes.py`.
"""

from dataclasses import dataclass
from typing import Any

from app.schemas.calculation import (
    BlockType,
    ExtrasConfig,
    MasonryConfig,
    MasonryResult,
    MortarMix,
    PaintingConfig,
    PaintingResult,
    PlasterConfig,
    PlasterLayerConfig,
    PlasterLayerResult,
    PlasterResult,
    RoomCalculationSummary,
    RoomGeometryResult,
    ScreedConfig,
    SurfaceType,
    TilingConfig,
    TilingResult,
)
from app.services.finishes import calculate_finishes, effective_openings_area
from app.services.formatting import _fmt_int_pt
from app.services.rounding import _ceil_clean, _exact

CEMENT_BAG_KG = 50.0
LIME_BAG_KG = 20.0
ADHESIVE_BAG_KG = 20.0
PUTTY_PAIL_KG = 25.0
PAINT_CAN_LITERS = 18.0
PAINT_GALLON_LITERS = 3.6
SCREED_NAME = "Contrapiso"
SCREED_WATER_L_PER_KG = 0.5  # usual water per kg of binder (cement + lime), an estimate for the site
GROUT_LARGE_KG = 5  # grout is sold in 5 kg and 1 kg packs
GALLONS_PER_CAN_SWAP = 4  # from 4 gallons on, one 18 L can is bought instead


@dataclass(frozen=True)
class BlockSpec:
    label: str
    units_per_m2: float
    mortar_m3_per_m2: float


@dataclass(frozen=True)
class MortarMixSpec:
    cement_kg_per_m3: float
    sand_m3_per_m3: float
    lime_kg_per_m3: float = 0.0


BLOCK_SPECS: dict[BlockType, BlockSpec] = {
    "CERAMICO_9x19x19": BlockSpec(
        label="Bloco cerâmico 9x19x19 cm",
        units_per_m2=25.0,
        mortar_m3_per_m2=0.012,
    ),
    "CERAMICO_14x19x19": BlockSpec(
        label="Bloco cerâmico 14x19x19 cm",
        units_per_m2=25.0,
        mortar_m3_per_m2=0.016,
    ),
    "CONCRETO_14x19x39": BlockSpec(
        label="Bloco de concreto 14x19x39 cm",
        units_per_m2=12.5,
        mortar_m3_per_m2=0.014,
    ),
    "TIJOLO_MACICO": BlockSpec(
        label="Tijolo maciço 5x10x20 cm",
        units_per_m2=75.0,
        mortar_m3_per_m2=0.022,
    ),
}

MORTAR_MIX_SPECS: dict[MortarMix, MortarMixSpec] = {
    "1:3": MortarMixSpec(cement_kg_per_m3=420.0, sand_m3_per_m3=1.05, lime_kg_per_m3=0.0),
    "1:4": MortarMixSpec(cement_kg_per_m3=340.0, sand_m3_per_m3=1.10, lime_kg_per_m3=0.0),
    "1:6": MortarMixSpec(cement_kg_per_m3=240.0, sand_m3_per_m3=1.15, lime_kg_per_m3=0.0),
    "1:2:8": MortarMixSpec(cement_kg_per_m3=170.0, sand_m3_per_m3=1.10, lime_kg_per_m3=170.0),
    "1:1:6": MortarMixSpec(cement_kg_per_m3=220.0, sand_m3_per_m3=1.08, lime_kg_per_m3=110.0),
}


def split_paint_containers(liters: float) -> tuple[int, int]:
    """Break a liquid volume into 18 L cans and 3.6 L gallons (4+ gallons become one can)."""
    if liters <= 0:
        return (0, 0)
    clean_liters = round(liters, 9)
    cans = int(clean_liters // PAINT_CAN_LITERS)
    remainder = round(clean_liters - (cans * PAINT_CAN_LITERS), 9)
    if remainder <= 1e-6:
        return (cans, 0)
    gallons = _ceil_clean(remainder / PAINT_GALLON_LITERS)
    if gallons >= GALLONS_PER_CAN_SWAP:
        cans += 1
        gallons = 0
    return (cans, gallons)


def paint_containers_volume(cans_18l: int, gallons_3_6l: int) -> float:
    """Liters in the closed containers, e.g. 7.2 for two gallons."""
    return round(cans_18l * PAINT_CAN_LITERS + gallons_3_6l * PAINT_GALLON_LITERS, 1)


def format_paint_containers(cans_18l: int, gallons_3_6l: int) -> str:
    """Describe paint packaging in PT-BR, omitting zeroed terms (empty string if both are zero)."""
    parts: list[str] = []
    if cans_18l > 0:
        parts.append(f"{_fmt_int_pt(cans_18l)} {'lata' if cans_18l == 1 else 'latas'} de 18 L")
    if gallons_3_6l > 0:
        parts.append(
            f"{_fmt_int_pt(gallons_3_6l)} {'galão' if gallons_3_6l == 1 else 'galões'} de 3,6 L"
        )
    return " + ".join(parts)


def format_grout_packs(kilos: int) -> str:
    """Split whole kilos into 5 kg and 1 kg packs, e.g. `2 sacos de 5 kg + 2 de 1 kg`."""
    large, small = divmod(kilos, GROUT_LARGE_KG)
    packs = [(large, GROUT_LARGE_KG), (small, 1)]
    parts = [(count, size) for count, size in packs if count > 0]
    return " + ".join(
        f"{_fmt_int_pt(count)}{'' if i else ' saco' if count == 1 else ' sacos'} de {size} kg"
        for i, (count, size) in enumerate(parts)
    )


def calculate_room_geometry(
    width_m: float,
    length_m: float,
    ceiling_height_m: float,
    openings_area_m2: float = 0.0,
    surface_type: SurfaceType = "AMBIENTE",
) -> RoomGeometryResult:
    """Compute wall, floor, and ceiling areas for a room or linear wall/fence."""
    w = max(0.0, float(width_m))
    l = max(0.0, float(length_m))
    h = max(0.0, float(ceiling_height_m))
    openings = max(0.0, float(openings_area_m2))

    if surface_type == "MURO":
        perimeter = l
        gross_wall = l * h
        floor_area = 0.0
        ceiling_area = 0.0
    else:
        perimeter = 2.0 * (w + l)
        gross_wall = perimeter * h
        floor_area = w * l
        ceiling_area = w * l

    net_wall = max(0.0, gross_wall - openings)
    return RoomGeometryResult(
        surface_type=surface_type,
        perimeter_m=round(perimeter, 2),
        openings_area_m2=openings,
        gross_wall_area_m2=round(gross_wall, 2),
        net_wall_area_m2=round(net_wall, 2),
        floor_area_m2=round(floor_area, 2),
        ceiling_area_m2=round(ceiling_area, 2),
    )


def calculate_masonry(
    geometry: RoomGeometryResult,
    config: MasonryConfig,
    loss_override_pct: float | None = None,
) -> MasonryResult:
    """Module A: Ceramic/concrete blocks or solid bricks + laying mortar."""
    spec = BLOCK_SPECS[config.block_type]
    mix = MORTAR_MIX_SPECS[config.mortar_mix]
    loss_pct = config.loss_pct if loss_override_pct is None else loss_override_pct
    loss_factor = 1.0 + (loss_pct / 100.0)

    area = geometry.net_wall_area_m2
    blocks = area * spec.units_per_m2 * loss_factor
    mortar_volume = area * spec.mortar_m3_per_m2 * loss_factor
    cement_kg = mortar_volume * mix.cement_kg_per_m3
    sand_m3 = mortar_volume * mix.sand_m3_per_m3
    lime_kg = mortar_volume * mix.lime_kg_per_m3

    return MasonryResult(
        block_type=config.block_type,
        block_label=spec.label,
        mortar_mix=config.mortar_mix,
        loss_pct=round(loss_pct, 2),
        net_wall_area_m2=round(area, 2),
        blocks_count=_ceil_clean(blocks),
        blocks_exact=_exact(blocks),
        mortar_volume_m3=_exact(mortar_volume),
        cement_kg=_exact(cement_kg),
        cement_bags_50kg=_ceil_clean(cement_kg / CEMENT_BAG_KG),
        sand_m3=_exact(sand_m3),
        lime_kg=_exact(lime_kg),
        lime_bags_20kg=_ceil_clean(lime_kg / LIME_BAG_KG),
    )


def _compute_plaster_layer(
    name: str,
    area_m2: float,
    layer: PlasterLayerConfig,
    loss_pct: float,
) -> PlasterLayerResult:
    mix = MORTAR_MIX_SPECS[layer.mix]
    volume_m3 = area_m2 * (layer.thickness_mm / 1000.0) * (1.0 + loss_pct / 100.0)
    return PlasterLayerResult(
        name=name,
        area_m2=round(area_m2, 2),
        thickness_mm=layer.thickness_mm,
        loss_pct=round(loss_pct, 2),
        mix=layer.mix,
        volume_m3=_exact(volume_m3),
        cement_kg=_exact(volume_m3 * mix.cement_kg_per_m3),
        sand_m3=_exact(volume_m3 * mix.sand_m3_per_m3),
        lime_kg=_exact(volume_m3 * mix.lime_kg_per_m3),
    )


def _compute_screed(floor_area_m2: float, config: ScreedConfig, loss_pct: float) -> PlasterLayerResult:
    """Contrapiso: a mortar layer thickened by the leveling, plus the water to mix it."""
    total = config.model_copy(update={"thickness_mm": config.thickness_mm + config.leveling_mm})
    layer = _compute_plaster_layer(SCREED_NAME, floor_area_m2, total, loss_pct)
    layer.leveling_mm = config.leveling_mm
    layer.water_liters = _exact((layer.cement_kg + layer.lime_kg) * SCREED_WATER_L_PER_KG)
    return layer


def calculate_plaster(
    geometry: RoomGeometryResult,
    config: PlasterConfig,
    loss_override_pct: float | None = None,
) -> PlasterResult:
    """Module B: Chapisco, reboco/emboço, and contrapiso mortar quantities."""
    loss_pct = config.loss_pct if loss_override_pct is None else loss_override_pct
    layers: list[PlasterLayerResult] = []

    if config.chapisco.enabled and geometry.net_wall_area_m2 > 0:
        wall_area = geometry.net_wall_area_m2 * config.chapisco.faces
        layers.append(_compute_plaster_layer("Chapisco", wall_area, config.chapisco, loss_pct))

    if config.reboco.enabled and geometry.net_wall_area_m2 > 0:
        wall_area = geometry.net_wall_area_m2 * config.reboco.faces
        layers.append(_compute_plaster_layer("Reboco/Emboço", wall_area, config.reboco, loss_pct))

    if config.contrapiso.enabled and geometry.floor_area_m2 > 0:
        own_loss = config.contrapiso.loss_pct if loss_override_pct is None else None
        screed_loss = loss_pct if own_loss is None else own_loss
        layers.append(_compute_screed(geometry.floor_area_m2, config.contrapiso, screed_loss))

    total_volume = sum(layer.volume_m3 for layer in layers)
    total_cement = sum(layer.cement_kg for layer in layers)
    total_sand = sum(layer.sand_m3 for layer in layers)
    total_lime = sum(layer.lime_kg for layer in layers)

    return PlasterResult(
        loss_pct=round(loss_pct, 2),
        layers=layers,
        total_volume_m3=_exact(total_volume),
        cement_kg=_exact(total_cement),
        cement_bags_50kg=_ceil_clean(total_cement / CEMENT_BAG_KG),
        sand_m3=_exact(total_sand),
        lime_kg=_exact(total_lime),
        lime_bags_20kg=_ceil_clean(total_lime / LIME_BAG_KG),
    )


def calculate_tiling(
    geometry: RoomGeometryResult,
    ceiling_height_m: float,
    openings_area_m2: float,
    config: TilingConfig,
    loss_override_pct: float | None = None,
) -> TilingResult:
    """Module C: Flooring and wall tiles with laying pattern waste, boxes, adhesive, and grout."""
    default_loss = 15.0 if config.laying_pattern == "DIAGONAL" else 10.0
    base_loss = config.loss_pct if config.loss_pct is not None else default_loss
    loss_pct = base_loss if loss_override_pct is None else loss_override_pct
    loss_factor = 1.0 + (loss_pct / 100.0)

    floor_area = geometry.floor_area_m2 if config.floor_enabled else 0.0
    wall_area = 0.0
    if config.wall_enabled and geometry.net_wall_area_m2 > 0:
        if (
            config.wall_tile_height_m is not None
            and ceiling_height_m > 0
            and config.wall_tile_height_m < ceiling_height_m
        ):
            ratio = config.wall_tile_height_m / ceiling_height_m
            gross_partial = geometry.perimeter_m * config.wall_tile_height_m
            wall_area = max(0.0, gross_partial - (openings_area_m2 * ratio))
        else:
            wall_area = geometry.net_wall_area_m2

    net_area = floor_area + wall_area
    area_with_loss = net_area * loss_factor
    # Floor and wall tiles are different products, each in its own boxes
    wall_box_area = config.wall_box_area_m2 or config.box_area_m2
    floor_boxes = _ceil_clean(floor_area * loss_factor / config.box_area_m2)
    wall_boxes = _ceil_clean(wall_area * loss_factor / wall_box_area)

    adhesive_kg = area_with_loss * config.adhesive_consumption_kg_m2
    adhesive_bags = _ceil_clean(adhesive_kg / ADHESIVE_BAG_KG)
    grout_kg = area_with_loss * config.grout_consumption_kg_m2

    return TilingResult(
        laying_pattern=config.laying_pattern,
        loss_pct=round(loss_pct, 2),
        floor_area_m2=round(floor_area, 2),
        wall_area_m2=_exact(wall_area),
        net_area_m2=_exact(net_area),
        area_with_loss_m2=_exact(area_with_loss),
        floor_area_with_loss_m2=_exact(floor_area * loss_factor),
        wall_area_with_loss_m2=_exact(wall_area * loss_factor),
        box_area_m2=config.box_area_m2,
        wall_box_area_m2=wall_box_area,
        boxes_count=floor_boxes + wall_boxes,
        floor_boxes_count=floor_boxes,
        wall_boxes_count=wall_boxes,
        floor_reserve_boxes=config.floor_reserve_boxes if floor_boxes else 0,
        wall_reserve_boxes=config.wall_reserve_boxes if wall_boxes else 0,
        adhesive_type=config.adhesive_type,
        adhesive_kg=_exact(adhesive_kg),
        adhesive_bags_20kg=adhesive_bags,
        grout_kg=_exact(grout_kg),
    )


def calculate_painting(
    geometry: RoomGeometryResult,
    config: PaintingConfig,
    loss_override_pct: float | None = None,
) -> PaintingResult:
    """Module D: Painting (walls + ceiling), sealer, putty, and 18 L / 3.6 L paint breakdown."""
    loss_pct = config.loss_pct if loss_override_pct is None else loss_override_pct
    loss_factor = 1.0 + (loss_pct / 100.0)

    wall_area = geometry.net_wall_area_m2 * config.wall_faces if config.include_walls else 0.0
    ceiling_area = geometry.ceiling_area_m2 if config.include_ceiling else 0.0
    paintable_area = wall_area + ceiling_area

    sealer_liters = (
        (paintable_area / config.sealer_yield_m2_per_l) * loss_factor
        if config.include_sealer and paintable_area > 0
        else 0.0
    )
    sealer_cans, sealer_gallons = split_paint_containers(sealer_liters)

    putty_kg = (
        paintable_area * config.putty_consumption_kg_m2 * loss_factor
        if config.putty_type != "NENHUMA" and paintable_area > 0
        else 0.0
    )
    putty_pails = _ceil_clean(putty_kg / PUTTY_PAIL_KG)

    paint_liters = (
        ((paintable_area * config.coats) / config.paint_yield_m2_per_l) * loss_factor
        if paintable_area > 0
        else 0.0
    )
    paint_cans, paint_gallons = split_paint_containers(paint_liters)

    return PaintingResult(
        loss_pct=round(loss_pct, 2),
        paintable_area_m2=round(paintable_area, 2),
        coats=config.coats,
        sealer_liters=_exact(sealer_liters),
        sealer_cans_18l=sealer_cans,
        sealer_gallons_3_6l=sealer_gallons,
        putty_type=config.putty_type,
        putty_kg=_exact(putty_kg),
        putty_pails_25kg=putty_pails,
        paint_liters=_exact(paint_liters),
        paint_cans_18l=paint_cans,
        paint_gallons_3_6l=paint_gallons,
        paint_packaging=format_paint_containers(paint_cans, paint_gallons),
    )


def calculate_room(
    width_m: float,
    length_m: float,
    ceiling_height_m: float,
    openings_area_m2: float = 0.0,
    surface_type: SurfaceType = "AMBIENTE",
    masonry_config: dict[str, Any] | MasonryConfig | None = None,
    plaster_config: dict[str, Any] | PlasterConfig | None = None,
    tiling_config: dict[str, Any] | TilingConfig | None = None,
    painting_config: dict[str, Any] | PaintingConfig | None = None,
    extras_config: dict[str, Any] | ExtrasConfig | None = None,
    loss_override_pct: float | None = None,
) -> RoomCalculationSummary:
    """Compute full calculation summary across all enabled modules for one room/surface."""
    extras = None if extras_config is None else ExtrasConfig.model_validate(extras_config)
    openings_area_m2 = effective_openings_area(openings_area_m2, extras)
    geometry = calculate_room_geometry(
        width_m=width_m,
        length_m=length_m,
        ceiling_height_m=ceiling_height_m,
        openings_area_m2=openings_area_m2,
        surface_type=surface_type,
    )

    masonry_res: MasonryResult | None = None
    if masonry_config is not None:
        m_cfg = (
            masonry_config
            if isinstance(masonry_config, MasonryConfig)
            else MasonryConfig.model_validate(masonry_config)
        )
        if m_cfg.enabled:
            masonry_res = calculate_masonry(geometry, m_cfg, loss_override_pct)

    plaster_res: PlasterResult | None = None
    if plaster_config is not None:
        p_cfg = (
            plaster_config
            if isinstance(plaster_config, PlasterConfig)
            else PlasterConfig.model_validate(plaster_config)
        )
        if p_cfg.enabled:
            plaster_res = calculate_plaster(geometry, p_cfg, loss_override_pct)

    tiling_res: TilingResult | None = None
    if tiling_config is not None:
        t_cfg = (
            tiling_config
            if isinstance(tiling_config, TilingConfig)
            else TilingConfig.model_validate(tiling_config)
        )
        if t_cfg.enabled:
            tiling_res = calculate_tiling(
                geometry, ceiling_height_m, openings_area_m2, t_cfg, loss_override_pct
            )

    painting_res: PaintingResult | None = None
    if painting_config is not None:
        pt_cfg = (
            painting_config
            if isinstance(painting_config, PaintingConfig)
            else PaintingConfig.model_validate(painting_config)
        )
        if pt_cfg.enabled:
            painting_res = calculate_painting(geometry, pt_cfg, loss_override_pct)

    return RoomCalculationSummary(
        geometry=geometry,
        masonry=masonry_res,
        plaster=plaster_res,
        tiling=tiling_res,
        painting=painting_res,
        finishes=calculate_finishes(geometry, extras, loss_override_pct) if extras else None,
    )
