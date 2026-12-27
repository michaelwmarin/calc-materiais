"""Waterproofing of wet areas: polymer mortar, asphalt sheet or acrylic membrane (pure functions)."""

from app.schemas.calculation import (
    CoatingConfig,
    ExtrasConfig,
    ReinforcementResult,
    RoomGeometryResult,
    WaterproofingConfig,
    WaterproofingResult,
)
from app.services.finishes import doors_to_skip
from app.services.mortar import compute_mortar_layer
from app.services.rounding import _ceil_clean, _exact

PROTECTION_NAME = "Proteção mecânica"


def _coating(config: WaterproofingConfig) -> CoatingConfig:
    return config.polymer if config.system == "ARGAMASSA_POLIMERICA" else config.acrylic


def _reinforcement(config: WaterproofingConfig, net_perimeter_m: float, loss_pct: float) -> ReinforcementResult | None:
    strip = _exact(net_perimeter_m * config.reinforcement_width_m)
    area = strip + config.reinforcement_extra_m2
    if not config.reinforcement_enabled or area <= 0:
        return None
    demand = area * (1.0 + loss_pct / 100.0)
    return ReinforcementResult(
        width_m=config.reinforcement_width_m,
        strip_area_m2=strip,
        extra_area_m2=config.reinforcement_extra_m2,
        loss_pct=round(loss_pct, 2),
        demand_m2=_exact(demand),
        roll_area_m2=config.reinforcement_roll_m2,
        rolls_count=_ceil_clean(demand / config.reinforcement_roll_m2),
    )


def calculate_waterproofing(
    geometry: RoomGeometryResult, extras: ExtrasConfig, loss_override_pct: float | None = None
) -> WaterproofingResult | None:
    """Floor, upturn on the walls and an extra area informed by hand, such as the walls of a shower.

    The global loss replaces the losses, but not the overlap of the sheets, which is part of the system.
    """
    config = extras.waterproofing
    # A linear wall has no floor to waterproof
    if config is None or not config.enabled or geometry.surface_type == "MURO":
        return None

    def loss(own: float) -> float:
        return own if loss_override_pct is None else loss_override_pct

    doors_width, doors_source = doors_to_skip(extras.openings, config.doors_width_m)
    net_perimeter = _exact(max(0.0, geometry.perimeter_m - doors_width))
    upturn_area = _exact(net_perimeter * config.upturn_height_m) if config.upturn_enabled else 0.0
    area = _exact(geometry.floor_area_m2 + upturn_area + config.extra_area_m2)
    if area <= 0:
        return None

    primer_liters = 0.0
    if config.system == "MANTA_ASFALTICA":
        sheet = config.sheet
        loss_pct, per_m2, package, unit = loss(sheet.loss_pct), 1.0 + sheet.overlap_pct / 100.0, sheet.roll_area_m2, "m²"
        if sheet.primer:
            primer_liters = area * sheet.primer_l_m2 * (1.0 + loss_pct / 100.0)
    else:
        coating = _coating(config)
        loss_pct, per_m2, package, unit = (
            loss(coating.loss_pct), coating.consumption_kg_m2, coating.package_kg, "kg"
        )
    demand = area * per_m2 * (1.0 + loss_pct / 100.0)

    protection = None
    if config.protection.enabled and geometry.floor_area_m2 > 0:
        layer = config.protection
        protection = compute_mortar_layer(
            PROTECTION_NAME, geometry.floor_area_m2, layer.thickness_mm, layer.mix, loss(layer.loss_pct)
        )
    return WaterproofingResult(
        system=config.system,
        floor_area_m2=geometry.floor_area_m2,
        perimeter_m=geometry.perimeter_m,
        doors_width_m=doors_width,
        doors_source=doors_source,
        upturn_height_m=config.upturn_height_m if config.upturn_enabled else 0.0,
        upturn_area_m2=upturn_area,
        extra_area_m2=config.extra_area_m2,
        area_m2=area,
        consumption_per_m2=per_m2,
        loss_pct=round(loss_pct, 2),
        demand=_exact(demand),
        demand_unit=unit,  # type: ignore[arg-type]
        package_size=package,
        packages_count=_ceil_clean(demand / package),
        primer_l_m2=config.sheet.primer_l_m2 if primer_liters else 0.0,
        primer_liters=_exact(primer_liters),
        protection=protection,
        reinforcement=_reinforcement(config, net_perimeter, loss(config.reinforcement_loss_pct)),
    )
