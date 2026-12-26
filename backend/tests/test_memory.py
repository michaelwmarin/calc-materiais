"""Calculation memory with bases other than m² and sources other than rooms, for the coming modules."""

import pytest

from app.services.memory import build_item_calculation, make_parcel, make_term


@pytest.mark.parametrize(
    ("base_type", "base", "consumption", "unit", "expression"),
    [
        ("area", 12.0, 0.5, "kg", "12,00 m² × 0,5 kg/m²"),
        ("linear", 7.5, 1.1, "m", "7,50 m × 1,1 m/m"),
        ("unit", 3.0, 2.0, "un", "3 un × 2 un/un"),
        ("volume", 0.4375, 350.0, "kg", "0,4375 m³ × 350 kg/m³"),
    ],
)
def test_terms_take_any_base(base_type, base: float, consumption: float, unit: str, expression: str) -> None:
    term = make_term("Base", base, consumption, unit, base_type=base_type)
    assert (term.expression, term.base_type) == (expression, base_type)
    assert term.consumption_unit == f"{unit}/{term.base_unit}"


def test_a_demand_may_come_from_outside_the_rooms() -> None:
    terms = [make_term("Beiral", 10.0, 0.5, "kg", base_type="linear")]
    parcel = make_parcel("Telhado", terms, 10.0, 5.5, "kg")
    assert (parcel.room_id, parcel.room_name) == (None, "Telhado")
    assert parcel.formula == "10,00 m × 0,5 kg/m × 1,1 = 5,5 kg"
    item = build_item_calculation([parcel, make_parcel("Sala", terms, 0.0, 5.0, "kg", room_id="r")], "x")
    assert (item.net_quantity, item.unrounded_quantity, item.water_note) == (10.0, 10.5, None)
