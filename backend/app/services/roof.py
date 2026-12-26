"""Roof covering, battens, rafters, purlins, gutters and flashings (pure functions).

Only quantities: trusses, supports, deflection and wind belong to the structural design.
"""

from dataclasses import dataclass
from typing import Literal

from app.schemas.calculation import CalculationTerm
from app.schemas.roof import RoofConfig, RoofMaterialOut, RoofResult
from app.services.formatting import _fmt_measure_pt, _fmt_qty_pt, _fmt_trimmed_pt
from app.services.memory import make_term
from app.services.rounding import _ceil_2dp, _ceil_clean, _exact
from app.services.units import unit_text

ROOF_NOTE = (
    "Telhado: estimativa de materiais, com consumos que variam por fabricante. Não inclui tesouras, apoios,"
    " pilares, vigas nem cálculo de flecha e vento, e não substitui o projeto estrutural ou de carpintaria."
)
SYSTEM_LABELS = {
    "CERAMICA": "Telha cerâmica", "FIBROCIMENTO": "Fibrocimento ondulada", "METALICA": "Telha metálica",
}
METAL_LABELS = {"SIMPLES": "Telha metálica", "TERMOACUSTICA": "Telha metálica termoacústica"}

RoofKey = tuple[str | float, ...]
# How a need is written in the memory, and its exact figure before the loss: the term rounds the consumption
Need = tuple[CalculationTerm, float]


@dataclass(frozen=True)
class RoofDemand:
    """One material of one roof: `key` identifies the product, whatever roof it is for."""

    key: RoofKey
    term: CalculationTerm
    loss_pct: float
    demand: float  # with loss
    unit: str


@dataclass(frozen=True)
class RoofProduct:
    """How a material is bought: one by one, in bars of `size` or by the measure."""

    kind: Literal["UNIT", "BAR", "MEASURE"]
    material: str
    specification: str
    unit: str
    size: float = 1.0


def roof_products(keys: list[RoofKey]) -> list[tuple[RoofKey, RoofProduct]]:
    """The products of a project, from the covering to the flashings."""
    order = list(_MATERIALS)
    return [(k, roof_product(k)) for k in sorted(keys, key=lambda k: (order.index(str(k[0])), k[1:]))]


# In the order of the list. The codes are part of the `item_key`: changing them orphans the purchases
_MATERIALS = {
    "roof_ceramic": "Telha cerâmica",
    "roof_sheet": "Telha de fibrocimento ondulada",
    "roof_metal": "Telha metálica",
    "roof_ceramic_ridge": "Cumeeira cerâmica",
    "roof_sheet_ridge": "Cumeeira de fibrocimento",
    "roof_metal_ridge": "Cumeeira metálica",
    "roof_sheet_fixer": "Parafuso para telha de fibrocimento",
    "roof_metal_fixer": "Parafuso para telha metálica",
    "roof_batten": "Ripa para telhado",
    "roof_rafter": "Caibro para telhado",
    "roof_purlin": "Terça para telhado",
    "roof_gutter": "Calha",
    "roof_flashing": "Rufo",
}


def is_roof_key(key: object) -> bool:
    return isinstance(key, tuple) and key[0] in _MATERIALS


def roof_product(key: RoofKey) -> RoofProduct:
    code, *variant = key
    material = _MATERIALS[str(code)]
    if code == "roof_sheet":
        size = " × ".join(_fmt_measure_pt(float(side)) for side in variant)
        return RoofProduct("UNIT", material, "Chapas inteiras, já com a sobreposição e a perda", f"chapas {size} m")
    if code == "roof_metal":
        material = METAL_LABELS[str(variant[0])]
        if variant[1] == "M2":
            return RoofProduct("MEASURE", material, "Área inclinada, já com a perda", "m²")
        width = _fmt_measure_pt(float(variant[2]))
        return RoofProduct("MEASURE", material, f"Comprimento de telha com largura útil de {width} m, já com a perda", "m")
    if code == "roof_ceramic":
        return RoofProduct("UNIT", material, "Unidades, já com a perda", "telhas")
    if code in ("roof_ceramic_ridge", "roof_sheet_ridge"):
        return RoofProduct("UNIT", material, "Peças, já com a perda", "peças")
    if code in ("roof_sheet_fixer", "roof_metal_fixer"):
        return RoofProduct("UNIT", material, "Com vedação, já com a perda", "parafusos")
    if variant[0] == "METRO":
        return RoofProduct("MEASURE", material, "Comprimento total, já com a perda", "m")
    bar = float(variant[-1])
    return RoofProduct("BAR", material, "", f"barras {_fmt_measure_pt(bar)} m", bar)


def describe_roof(config: RoofConfig) -> str:
    """The geometry in a few words, for the report."""
    if config.base == "AREA":
        return "Área inclinada informada"
    sides = f"{_fmt_measure_pt(config.length_m)} × {_fmt_measure_pt(config.width_m)} m"
    waters = "1 água" if config.waters == 1 else f"{config.waters} águas"
    return f"{sides} • beiral {_fmt_measure_pt(config.eave_m)} m • {waters} • {_fmt_trimmed_pt(config.slope_pct, 2)}%"


def _area_text(config: RoofConfig) -> str:
    """The sloped area and where it comes from."""
    text = f"{_fmt_trimmed_pt(config.sloped_area_m2, 4)} m² inclinados"
    if config.base == "AREA":
        return text
    sides = [_fmt_measure_pt(side) for side in (config.length_m, config.width_m)]
    if config.eave_m:
        sides = [f"({side} + 2 × {_fmt_measure_pt(config.eave_m)} de beiral)" for side in sides]
    length, width = config.sides_with_eaves_m
    return (
        f"{text} ({' × '.join(sides)} = {_fmt_trimmed_pt(length * width, 4)} m² de projeção"
        f" × fator {_fmt_trimmed_pt(config.slope_factor, 4)})"
    )


def roof_demands(config: RoofConfig, loss_override_pct: float | None = None) -> list[RoofDemand]:
    """What a roof takes of each material. The global loss replaces the three of the element."""

    def loss_of(own: float | None) -> float:
        if loss_override_pct is not None:
            return loss_override_pct
        return config.loss_pct if own is None else own

    demands: list[RoofDemand] = []
    area = _exact(config.sloped_area_m2)

    def add(key: RoofKey, need: Need, unit: str, loss_pct: float) -> None:
        term, net = need
        demand = _exact(net * (1.0 + loss_pct / 100.0))
        if demand > 0:
            demands.append(RoofDemand(key, term, loss_pct, demand, unit))

    def over_area(per_m2: float, unit: str, detail: str | None = None, *, full: bool = False) -> Need:
        """Only the covering tells the whole geometry; the others repeat the resulting area."""
        text = _area_text(config) if full else f"{_fmt_trimmed_pt(area, 4)} m² inclinados"
        if detail:
            detail = f"{_fmt_trimmed_pt(per_m2, 4)} {unit}/m² ({detail})"
        return make_term("Telhado", area, per_m2, unit, detail, base_text=text), area * per_m2

    loss = loss_of(None)
    useful_width, useful_length = config.useful_sheet_m
    if config.system == "CERAMICA":
        add(("roof_ceramic",), over_area(config.tiles_un_m2, "un", full=True), "un", loss)
    elif config.system == "FIBROCIMENTO":
        useful = f"área útil de {_fmt_measure_pt(useful_width)} × {_fmt_measure_pt(useful_length)} m"
        sheets_m2 = 1.0 / (useful_width * useful_length)
        sheet = over_area(sheets_m2, "un", useful, full=True)
        add(("roof_sheet", config.sheet_width_m, config.sheet_length_m), sheet, "un", loss)
        if config.fixers_enabled:
            fixers = f"{_fmt_trimmed_pt(config.fixers_un_sheet, 4)} por chapa"
            add(("roof_sheet_fixer",), over_area(sheets_m2 * config.fixers_un_sheet, "un", fixers), "un", loss)
    else:
        if config.metal_sale == "M2":
            need = over_area(1.0, "m²", "", full=True)
            add(("roof_metal", config.metal_model, "M2"), need, "m²", loss)
        else:
            width = config.metal_width_m
            need = over_area(1.0 / width, "m", f"largura útil de {_fmt_measure_pt(width)} m", full=True)
            add(("roof_metal", config.metal_model, "METRO", width), need, "m", loss)
        if config.fixers_enabled:
            add(("roof_metal_fixer",), over_area(config.fixers_un_m2, "un"), "un", loss)

    if config.ridge_enabled:
        length = _ridge_length(config)
        text = f"{_fmt_measure_pt(round(length, 4))} m"
        if config.ridge_length_m is None:
            text += " de cumeeira" if config.waters == 2 else " de cumeeira e espigões"

        def over_ridge(per_m: float, unit: str, detail: str | None = None) -> Need:
            return make_term("Cumeeira", length, per_m, unit, detail, "linear", text), length * per_m

        if config.system == "CERAMICA":
            add(("roof_ceramic_ridge",), over_ridge(config.ridge_un_m, "un"), "un", loss)
        elif config.system == "FIBROCIMENTO":
            piece = config.ridge_piece_m
            detail = f"{_fmt_trimmed_pt(1.0 / piece, 4)} un/m (peça útil de {_fmt_measure_pt(piece)} m)"
            add(("roof_sheet_ridge",), over_ridge(1.0 / piece, "un", detail), "un", loss)
        else:
            key = _sold_by(("roof_metal_ridge",), config.ridge_sale, config.ridge_bar_m)
            add(key, over_ridge(1.0, "m", ""), "m", loss)

    wood_loss = loss_of(config.wood_loss_pct)
    for enabled, code, name, spacing, bar in (
        (config.battens_enabled, "roof_batten", "galga", config.batten_spacing_m, config.batten_bar_m),
        (config.rafters_enabled, "roof_rafter", "espaçamento", config.rafter_spacing_m, config.rafter_bar_m),
        (config.purlins_enabled, "roof_purlin", "espaçamento", config.purlin_spacing_m, config.purlin_bar_m),
    ):
        if enabled:
            need = over_area(1.0 / spacing, "m", f"{name} de {_fmt_measure_pt(spacing)} m")
            add((code, bar), need, "m", wood_loss)

    for enabled, code, length in (
        (config.gutter_enabled, "roof_gutter", config.gutter_length_m),
        (config.flashing_enabled, "roof_flashing", config.flashing_length_m),
    ):
        if enabled:
            term = make_term("Comprimento", length, 1.0, "m", "", "linear")
            add(_sold_by((code,), config.trim_sale, config.trim_bar_m), (term, length), "m", loss_of(config.trim_loss_pct))
    return demands


def _sold_by(key: RoofKey, sale: str, bar_m: float) -> RoofKey:
    return (*key, sale, bar_m) if sale == "BARRA" else (*key, sale)


def _ridge_length(config: RoofConfig) -> float:
    return _exact(config.suggested_ridge_m if config.ridge_length_m is None else config.ridge_length_m)


def _quantity_text(demand: RoofDemand, product: RoofProduct) -> str:
    quantity = (
        _ceil_2dp(demand.demand) if product.kind == "MEASURE" else float(_ceil_clean(demand.demand / product.size))
    )
    return f"{_fmt_qty_pt(quantity)} {unit_text(product.unit, quantity)}"


def calculate_roof(config: RoofConfig, loss_override_pct: float | None = None) -> RoofResult:
    length, width = config.sides_with_eaves_m
    projected = config.base == "PROJECAO"
    by_key = {demand.key: demand for demand in roof_demands(config, loss_override_pct)}
    return RoofResult(
        projected_area_m2=length * width if projected else None,
        slope_factor=config.slope_factor if projected else None,
        sloped_area_m2=config.sloped_area_m2,
        ridge_length_m=_ridge_length(config) if config.ridge_enabled else 0.0,
        materials=[
            RoofMaterialOut(
                material=product.material,
                text=_quantity_text(by_key[key], product),
                loss_pct=round(by_key[key].loss_pct, 2),
            )
            for key, product in roof_products(list(by_key))
        ],
    )
