"""Mortar mixes and layers, shared by the modules that use cement."""

from dataclasses import dataclass

from app.schemas.calculation import MortarMix, PlasterLayerResult
from app.services.rounding import _exact


@dataclass(frozen=True)
class MortarMixSpec:
    cement_kg_per_m3: float
    sand_m3_per_m3: float
    lime_kg_per_m3: float = 0.0


MORTAR_MIX_SPECS: dict[MortarMix, MortarMixSpec] = {
    "1:3": MortarMixSpec(cement_kg_per_m3=420.0, sand_m3_per_m3=1.05, lime_kg_per_m3=0.0),
    "1:4": MortarMixSpec(cement_kg_per_m3=340.0, sand_m3_per_m3=1.10, lime_kg_per_m3=0.0),
    "1:6": MortarMixSpec(cement_kg_per_m3=240.0, sand_m3_per_m3=1.15, lime_kg_per_m3=0.0),
    "1:2:8": MortarMixSpec(cement_kg_per_m3=170.0, sand_m3_per_m3=1.10, lime_kg_per_m3=170.0),
    "1:1:6": MortarMixSpec(cement_kg_per_m3=220.0, sand_m3_per_m3=1.08, lime_kg_per_m3=110.0),
}


def compute_mortar_layer(
    name: str, area_m2: float, thickness_mm: float, mix_name: MortarMix, loss_pct: float
) -> PlasterLayerResult:
    mix = MORTAR_MIX_SPECS[mix_name]
    volume_m3 = area_m2 * (thickness_mm / 1000.0) * (1.0 + loss_pct / 100.0)
    return PlasterLayerResult(
        name=name,
        area_m2=round(area_m2, 2),
        thickness_mm=thickness_mm,
        loss_pct=round(loss_pct, 2),
        mix=mix_name,
        volume_m3=_exact(volume_m3),
        cement_kg=_exact(volume_m3 * mix.cement_kg_per_m3),
        sand_m3=_exact(volume_m3 * mix.sand_m3_per_m3),
        lime_kg=_exact(volume_m3 * mix.lime_kg_per_m3),
    )
