"""Basic concrete, mixed on site or ready-mixed, without steel (pure functions)."""

from dataclasses import dataclass

from app.schemas.element import ConcreteConfig, ConcreteMix, ConcretePurpose, ConcreteResult
from app.services.formatting import _fmt_int_pt, _fmt_measure_pt, _fmt_trimmed_pt
from app.services.rounding import _ceil_clean, _exact

CEMENT_BAG_KG = 50.0
CONCRETE_WATER_L_PER_KG = 0.6  # usual water per kg of cement, an estimate for the site
READY_MIX_STEP_M3 = 0.5  # ready-mixed concrete is ordered in steps of half a cubic meter

STRUCTURAL_NOTE = (
    "Concreto: estimativa somente do concreto, sem aço nem armadura. Não substitui o projeto estrutural."
)


PURPOSE_LABELS: dict[ConcretePurpose, str] = {
    "VERGA": "Verga ou contraverga", "CALCADA": "Calçada ou piso externo",
}


@dataclass(frozen=True)
class ConcreteMixSpec:
    """Materials per m³ of concrete."""

    cement_kg: float
    sand_m3: float
    gravel_m3: float


# Approximate figures for mixes by volume (cement : sand : gravel); they vary with moisture and materials
CONCRETE_MIX_SPECS: dict[ConcreteMix, ConcreteMixSpec] = {
    "1:2:3": ConcreteMixSpec(350.0, 0.49, 0.74),
    "1:2,5:3,5": ConcreteMixSpec(295.0, 0.52, 0.73),
    "1:3:4": ConcreteMixSpec(255.0, 0.54, 0.72),
}


def mix_spec(config: ConcreteConfig) -> ConcreteMixSpec:
    return CONCRETE_MIX_SPECS.get(config.mix) or ConcreteMixSpec(
        config.cement_kg_m3, config.sand_m3_m3, config.gravel_m3_m3
    )


def element_title(name: str, config: ConcreteConfig) -> str:
    """The name of the element, followed by what the piece is for, when informed."""
    return f"{name} ({PURPOSE_LABELS[config.purpose]})" if config.purpose else name


def ready_mix_order(volume_m3: float) -> float:
    return _ceil_clean(volume_m3 / READY_MIX_STEP_M3) * READY_MIX_STEP_M3


def calculate_concrete(config: ConcreteConfig, loss_override_pct: float | None = None) -> ConcreteResult:
    loss_pct = config.loss_pct if loss_override_pct is None else loss_override_pct
    volume = _exact(config.unit_volume_m3 * config.quantity)
    with_loss = volume * (1.0 + loss_pct / 100.0)
    result = ConcreteResult(
        volume_m3=volume, loss_pct=round(loss_pct, 2), volume_with_loss_m3=_exact(with_loss)
    )
    if config.supply == "OBRA":
        spec = mix_spec(config)
        result.cement_kg = _exact(with_loss * spec.cement_kg)
        result.cement_bags_50kg = _ceil_clean(result.cement_kg / CEMENT_BAG_KG)
        result.sand_m3 = _exact(with_loss * spec.sand_m3 * (1.0 + config.sand_bulking_pct / 100.0))
        result.gravel_m3 = _exact(with_loss * spec.gravel_m3)
        result.water_liters = _exact(result.cement_kg * CONCRETE_WATER_L_PER_KG)
    return result


def describe_measures(config: ConcreteConfig) -> str | None:
    """The product behind the volume, e.g. `0,80 × 0,80 × 0,50 m × 4 un`; None for a volume informed directly."""
    length, width, height = (_fmt_measure_pt(v) for v in (config.length_m, config.width_m, config.height_m))
    if config.shape == "VOLUME":
        text = "" if config.quantity == 1 else f"{_fmt_measure_pt(config.volume_m3)} m³"
    elif config.shape == "LAJE":
        base = f"{length} × {width} m" if config.area_m2 is None else f"{_fmt_measure_pt(config.area_m2)} m²"
        text = f"{base} × {_fmt_trimmed_pt(config.thickness_mm, 2)} mm"
    elif config.shape == "VIGA":
        text = f"{width} × {height} × {length} m"
    else:
        text = f"{length} × {width} × {height} m"
    if config.quantity > 1:
        text += f" × {_fmt_int_pt(config.quantity)} un"
    return text or None
