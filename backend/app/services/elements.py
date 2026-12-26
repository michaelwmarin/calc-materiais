"""Everything that goes through the elements outside the rooms: listing, copy, calculation and memory."""

from copy import deepcopy
from typing import Any, get_args

from app.models.element import ProjectElement
from app.models.project import Project
from app.schemas.element import ConcreteConfig, ElementOut, ElementType
from app.services.concrete import CONCRETE_WATER_L_PER_KG, calculate_concrete, describe_measures, mix_spec
from app.services.formatting import _fmt_trimmed_pt
from app.services.memory import ParcelsByMaterial, make_parcel, make_term

_COPIED_FIELDS = ("element_type", "name", "config")


def known_elements(project: Project) -> list[ProjectElement]:
    """Leaves out the types saved by a newer version, so that going back to this one keeps the project open."""
    return [e for e in project.elements if e.element_type in get_args(ElementType)]


def copy_element_values(element: ProjectElement) -> dict[str, Any]:
    return {field: deepcopy(getattr(element, field)) for field in _COPIED_FIELDS}


def serialize_element(element: ProjectElement) -> ElementOut:
    config = ConcreteConfig.model_validate(element.config)
    return ElementOut(
        id=element.id,
        project_id=element.project_id,
        element_type=element.element_type,  # type: ignore[arg-type]
        name=element.name,
        config=config,
        calculation=calculate_concrete(config),
        created_at=element.created_at,
        updated_at=element.updated_at,
    )


def add_element_parcels(
    parcels: ParcelsByMaterial, element: ProjectElement, loss_override_pct: float | None = None
) -> None:
    """Append what one element demands of each material; its name takes the place of the room."""
    config = ConcreteConfig.model_validate(element.config)
    result = calculate_concrete(config, loss_override_pct)
    volume = f"{_fmt_trimmed_pt(result.volume_m3, 4)} m³"
    if measures := describe_measures(config):
        volume += f" ({measures})"

    def add(key: str, per_m3: float, subtotal: float, unit: str, detail: str | None = None) -> None:
        if subtotal > 0:
            term = make_term("Concreto", result.volume_m3, per_m3, unit, detail, "volume", volume)
            parcels[key].append(make_parcel(element.name, [term], result.loss_pct, subtotal, unit))

    if config.supply == "USINADO":
        add("ready_mix", 1.0, result.volume_with_loss_m3, "m³", "")
        return
    spec = mix_spec(config)
    add("concrete_cement", spec.cement_kg, result.cement_kg, "kg")
    add("concrete_sand", spec.sand_m3, result.sand_m3, "m³")
    add("concrete_gravel", spec.gravel_m3, result.gravel_m3, "m³")
    if result.cement_kg > 0:
        parcels["concrete_cement"][-1].water_liters = result.cement_kg * CONCRETE_WATER_L_PER_KG
