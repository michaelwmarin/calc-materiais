"""Openings of a room and what follows them: baseboards, thresholds and window sills (pure functions)."""

from app.schemas.calculation import (
    BaseboardConfig,
    BaseboardResult,
    DoorsSource,
    ExtrasConfig,
    FinishesResult,
    FinishPiece,
    Opening,
    PiecesResult,
    RoomGeometryResult,
    SillConfig,
    ThresholdConfig,
)
from app.services.formatting import _fmt_measure_pt
from app.services.rounding import _ceil_clean, _exact

_KIND_LABELS = {"porta": "Porta", "janela": "Janela"}


def openings_list_area(openings: list[Opening]) -> float:
    return round(sum(o.width_m * o.height_m * o.quantity for o in openings), 4)


def effective_openings_area(manual_area_m2: float, extras: ExtrasConfig | None) -> float:
    """The area to subtract from the walls: the list or the manual figure, never both."""
    if extras and extras.openings and extras.openings_source == "LISTA":
        return openings_list_area(extras.openings)
    return manual_area_m2


def doors_to_skip(openings: list[Opening], manual_width_m: float) -> tuple[float, DoorsSource]:
    """Width taken from the perimeter: the listed doors or, without any, the figure informed by hand."""
    if doors := [o for o in openings if o.kind == "porta"]:
        return _exact(sum(d.width_m * d.quantity for d in doors)), "LISTA"
    return (_exact(manual_width_m), "MANUAL") if manual_width_m > 0 else (0.0, "NENHUM")


def _describe(opening: Opening) -> str:
    width = f"{_fmt_measure_pt(opening.width_m)} m"
    return f"{opening.label} ({width})" if opening.label else f"{_KIND_LABELS[opening.kind]} de {width}"


def _pieces(openings: list[Opening], side_m: float = 0.0) -> list[FinishPiece]:
    return [
        FinishPiece(
            label=_describe(o), opening_m=o.width_m, length_m=round(o.width_m + 2 * side_m, 4), quantity=o.quantity
        )
        for o in openings
    ]


def _calculate_baseboard(
    geometry: RoomGeometryResult, config: BaseboardConfig, openings: list[Opening], override: float | None
) -> BaseboardResult:
    doors_width, source = doors_to_skip(openings, config.doors_width_m)
    loss_pct = config.loss_pct if override is None else override
    net = _exact(max(0.0, geometry.perimeter_m - doors_width))
    length = _exact(net * (1.0 + loss_pct / 100.0))
    return BaseboardResult(
        unit=config.unit,
        height_cm=config.height_cm,
        bar_length_m=config.bar_length_m,
        loss_pct=round(loss_pct, 2),
        perimeter_m=geometry.perimeter_m,
        doors_width_m=doors_width,
        doors_source=source,
        net_length_m=net,
        length_m=length,
        bars_count=_ceil_clean(length / config.bar_length_m) if config.unit == "BARRA" else None,
    )


def _calculate_pieces(
    config: ThresholdConfig | SillConfig, pieces: list[FinishPiece], override: float | None
) -> PiecesResult | None:
    """The global loss replaces the one of the meters only: a whole piece does not become two because of it."""
    if not pieces:
        return None
    loss_pct = config.loss_pct if override is None or config.unit == "UN" else override
    factor = 1.0 + loss_pct / 100.0
    return PiecesResult(
        unit=config.unit,
        depth_cm=config.depth_cm,
        loss_pct=round(loss_pct, 2),
        side_m=config.side_m if isinstance(config, SillConfig) else 0.0,
        pieces=pieces,
        quantity=sum(p.quantity for p in pieces),
        length_m=_exact(sum(p.quantity * p.length_m for p in pieces) * factor),
    )


def calculate_finishes(
    geometry: RoomGeometryResult, extras: ExtrasConfig, loss_override_pct: float | None = None
) -> FinishesResult | None:
    config = extras.finishes
    if not config.enabled:
        return None
    doors = [o for o in extras.openings if o.kind == "porta"]
    windows = [o for o in extras.openings if o.kind == "janela"]
    result = FinishesResult()
    # A linear wall has no floor to edge
    if config.baseboard.enabled and geometry.surface_type != "MURO":
        result.baseboard = _calculate_baseboard(geometry, config.baseboard, extras.openings, loss_override_pct)
    if config.threshold.enabled:
        pieces = _pieces(doors)
        if not doors and config.threshold.quantity:
            width = config.threshold.width_m
            label = f"Soleira de {_fmt_measure_pt(width)} m"
            pieces = [
                FinishPiece(label=label, opening_m=width, length_m=width, quantity=config.threshold.quantity)
            ]
        result.threshold = _calculate_pieces(config.threshold, pieces, loss_override_pct)
    if config.sill.enabled:
        result.sill = _calculate_pieces(config.sill, _pieces(windows, config.sill.side_m), loss_override_pct)
    return result if result != FinishesResult() else None
