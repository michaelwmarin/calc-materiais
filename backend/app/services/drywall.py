"""Drywall: ceiling on F530 profiles, and partitions on guides and studs (pure functions)."""

from app.schemas.calculation import (
    BoardSize,
    DrywallCeilingResult,
    DrywallWallResult,
    ExtrasConfig,
    RoomGeometryResult,
)
from app.services.rounding import _ceil_clean, _exact

BOARD_AREAS_M2: dict[BoardSize, float] = {"120x180": 2.16, "120x240": 2.88}
WALL_FACES = 2
WALL_GUIDES = 2  # floor and ceiling
INNER_BOARD_SCREWS = 1 / 3  # with two boards on a face, the first one only waits for the second


def calculate_drywall_ceiling(
    geometry: RoomGeometryResult, extras: ExtrasConfig, loss_override_pct: float | None = None
) -> DrywallCeilingResult | None:
    """The whole ceiling and perimeter: doors and windows do not reach them. One loss for every material."""
    config = extras.drywall_ceiling
    area = geometry.ceiling_area_m2
    # A linear wall has no ceiling
    if config is None or not config.enabled or area <= 0:
        return None
    loss_pct = config.loss_pct if loss_override_pct is None else loss_override_pct
    factor = 1.0 + loss_pct / 100.0

    boards = area * factor
    perimeter = geometry.perimeter_m * factor
    f530 = area * config.f530_m_m2 * factor
    hangers = area * config.hangers_un_m2 * factor
    screws = area * config.screws_un_m2 * factor
    return DrywallCeilingResult(
        board_type=config.board_type,
        board_size=config.board_size,
        perimeter_profile=config.perimeter_profile,
        ceiling_area_m2=area,
        perimeter_m=geometry.perimeter_m,
        loss_pct=round(loss_pct, 2),
        boards_m2=_exact(boards),
        boards_count=_ceil_clean(boards / BOARD_AREAS_M2[config.board_size]),
        perimeter_length_m=_exact(perimeter),
        perimeter_bar_m=config.perimeter_bar_m,
        perimeter_bars_count=_ceil_clean(perimeter / config.perimeter_bar_m),
        f530_m=_exact(f530),
        f530_bar_m=config.f530_bar_m,
        f530_bars_count=_ceil_clean(f530 / config.f530_bar_m),
        hangers=_exact(hangers),
        hangers_count=_ceil_clean(hangers),
        screws=_exact(screws),
        screws_count=_ceil_clean(screws),
        tape_m=_exact(area * config.tape_m_m2 * factor) if config.finishing else 0.0,
        compound_kg=_exact(area * config.compound_kg_m2 * factor) if config.finishing else 0.0,
        joiners=_exact(f530 / config.f530_bar_m * config.joiners_un_bar) if config.joiners_enabled else 0.0,
        metal_screws=_exact(area * config.metal_screws_un_m2 * factor) if config.metal_screws_enabled else 0.0,
        anchors=_exact(hangers * config.anchors_un_hanger) if config.anchors_enabled else 0.0,
        insulation_m2=_exact(area * factor) if config.insulation_enabled else 0.0,
    )


def _count_studs(sides: list[float], spacing_m: float) -> int:
    """On each side, one stud every `spacing_m` and one more to close it."""
    return sum(_ceil_clean(side / spacing_m) + 1 for side in sides if side > 0)


def calculate_drywall_wall(
    geometry: RoomGeometryResult,
    sides: list[float],
    height_m: float,
    extras: ExtrasConfig,
    loss_override_pct: float | None = None,
) -> DrywallWallResult | None:
    """Openings are taken from the boards, joints and insulation; the structure around them needs reinforcement."""
    config = extras.drywall_wall
    if config is None or not config.enabled:
        return None
    if config.source == "MANUAL":
        sides, height_m = [config.manual_length_m], config.manual_height_m
        length = config.manual_length_m
        area = max(0.0, length * height_m - config.manual_openings_m2)
    else:
        length, area = geometry.perimeter_m, geometry.net_wall_area_m2
    if area <= 0:
        return None
    loss_pct = config.loss_pct if loss_override_pct is None else loss_override_pct
    factor = 1.0 + loss_pct / 100.0

    boards = area * WALL_FACES * config.boards_per_face * factor
    guides = length * WALL_GUIDES * factor
    studs_count = _count_studs(sides, config.stud_spacing_cm / 100.0)
    studs = studs_count * height_m * factor
    outer_screws = studs * WALL_FACES * config.screws_un_m
    is_double = config.boards_per_face == 2
    joints = area * WALL_FACES * factor if config.finishing else 0.0
    return DrywallWallResult(
        source=config.source,
        board_type=config.board_type,
        board_size=config.board_size,
        boards_per_face=config.boards_per_face,
        stud_spacing_cm=config.stud_spacing_cm,
        profile_mm=config.profile_mm,
        profile_bar_m=config.profile_bar_m,
        length_m=length,
        height_m=height_m,
        area_m2=_exact(area),
        loss_pct=round(loss_pct, 2),
        boards_m2=_exact(boards),
        boards_count=_ceil_clean(boards / BOARD_AREAS_M2[config.board_size]),
        guides_m=_exact(guides),
        guides_bars_count=_ceil_clean(guides / config.profile_bar_m),
        studs_count=studs_count,
        studs_m=_exact(studs),
        studs_bars_count=_ceil_clean(studs / config.profile_bar_m),
        screws=_exact(outer_screws * INNER_BOARD_SCREWS if is_double else outer_screws),
        long_screws=_exact(outer_screws) if is_double else 0.0,
        metal_screws=_exact(area * config.metal_screws_un_m2 * factor),
        tape_m=_exact(joints * config.tape_m_m2),
        compound_kg=_exact(joints * config.compound_kg_m2),
        insulation_m2=_exact(area * factor) if config.insulation_enabled else 0.0,
    )
