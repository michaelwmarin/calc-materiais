"""Everything that goes through the elements outside the rooms: listing, copy, calculation and memory."""

from copy import deepcopy
from typing import Any, get_args

from app.models.element import ProjectElement
from app.models.project import Project
from app.schemas.element import (
    ConcreteConfig,
    ConcreteElementOut,
    ElementOut,
    ElementType,
    RoofElementOut,
)
from app.schemas.roof import RoofConfig
from app.services.concrete import (
    CONCRETE_WATER_L_PER_KG,
    calculate_concrete,
    describe_measures,
    element_title,
    mix_spec,
)
from app.services.formatting import _fmt_trimmed_pt
from app.services.memory import ParcelsByMaterial, make_parcel, make_term
from app.services.roof import calculate_roof, roof_demands

_COPIED_FIELDS = ("element_type", "name", "config")


def known_elements(project: Project) -> list[ProjectElement]:
    """Leaves out the types saved by a newer version, so that going back to this one keeps the project open."""
    return [e for e in project.elements if e.element_type in get_args(ElementType)]


def copy_element_values(element: ProjectElement) -> dict[str, Any]:
    return {field: deepcopy(getattr(element, field)) for field in _COPIED_FIELDS}


def validate_config(element_type: str, config: dict[str, Any]) -> ConcreteConfig | RoofConfig:
    schema = RoofConfig if element_type == "TELHADO" else ConcreteConfig
    return schema.model_validate(config)


def serialize_element(element: ProjectElement) -> ElementOut:
    config = validate_config(element.element_type, element.config)
    common: dict[str, Any] = {
        "id": element.id,
        "project_id": element.project_id,
        "name": element.name,
        "created_at": element.created_at,
        "updated_at": element.updated_at,
    }
    if isinstance(config, RoofConfig):
        return RoofElementOut(
            **common, element_type="TELHADO", config=config, calculation=calculate_roof(config)
        )
    return ConcreteElementOut(
        **common, element_type="CONCRETO", config=config, calculation=calculate_concrete(config)
    )


def add_element_parcels(
    parcels: ParcelsByMaterial, element: ProjectElement, loss_override_pct: float | None = None
) -> None:
    """Append what one element demands of each material; its name takes the place of the room."""
    config = validate_config(element.element_type, element.config)
    if isinstance(config, RoofConfig):
        for demand in roof_demands(config, loss_override_pct):
            parcels[demand.key].append(
                make_parcel(element.name, [demand.term], demand.loss_pct, demand.demand, demand.unit)
            )
        return
    _add_concrete(parcels, element, config, loss_override_pct)


def _add_concrete(
    parcels: ParcelsByMaterial, element: ProjectElement, config: ConcreteConfig, loss_override_pct: float | None
) -> None:
    result = calculate_concrete(config, loss_override_pct)
    source = element_title(element.name, config)
    volume = f"{_fmt_trimmed_pt(result.volume_m3, 4)} m³"
    if measures := describe_measures(config):
        volume += f" ({measures})"

    def add(key: str, per_m3: float, subtotal: float, unit: str, detail: str | None = None) -> None:
        if subtotal > 0:
            term = make_term("Concreto", result.volume_m3, per_m3, unit, detail, "volume", volume)
            parcels[key].append(make_parcel(source, [term], result.loss_pct, subtotal, unit))

    if config.supply == "USINADO":
        add("ready_mix", 1.0, result.volume_with_loss_m3, "m³", "")
        return
    spec = mix_spec(config)
    add("concrete_cement", spec.cement_kg, result.cement_kg, "kg")
    bulking, detail = 1.0 + config.sand_bulking_pct / 100.0, None
    if config.sand_bulking_pct:
        detail = f"{_fmt_trimmed_pt(spec.sand_m3, 4)} m³/m³ × {_fmt_trimmed_pt(bulking, 4)} de inchamento"
    add("concrete_sand", spec.sand_m3 * bulking, result.sand_m3, "m³", detail)
    if result.sand_m3 > 0:
        parcels["concrete_sand"][-1].sand_bulking_pct = config.sand_bulking_pct
    add("concrete_gravel", spec.gravel_m3, result.gravel_m3, "m³")
    if result.cement_kg > 0:
        parcels["concrete_cement"][-1].water_liters = result.cement_kg * CONCRETE_WATER_L_PER_KG
