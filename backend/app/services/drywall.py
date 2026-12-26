"""Drywall ceiling on F530 profiles: boards, structure, perimeter and joints (pure functions)."""

from app.schemas.calculation import BoardSize, DrywallCeilingResult, ExtrasConfig, RoomGeometryResult
from app.services.rounding import _ceil_clean, _exact

BOARD_AREAS_M2: dict[BoardSize, float] = {"120x180": 2.16, "120x240": 2.88}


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
    )
