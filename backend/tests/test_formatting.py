"""Unit tests for locale-independent PT-BR formatting helpers."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfoNotFoundError

import pytest

from app.services import formatting
from app.services.formatting import _fmt_datetime_brt, _fmt_int_pt, _fmt_num_pt, _fmt_qty_pt


@pytest.mark.parametrize(
    ("value", "expected"),
    [(0, "0"), (999, "999"), (1302, "1.302"), (8654.0, "8.654"), (1234567, "1.234.567")],
)
def test_fmt_int_pt(value: float, expected: str) -> None:
    assert _fmt_int_pt(value) == expected


@pytest.mark.parametrize(
    ("value", "decimals", "expected"),
    [
        (5833.4, 2, "5.833,40"),
        (5833.4, 1, "5.833,4"),
        (237.66, 2, "237,66"),
        (4.0, 2, "4,00"),
        (0.0, 2, "0,00"),
        (1234567.891, 2, "1.234.567,89"),
    ],
)
def test_fmt_num_pt(value: float, decimals: int, expected: str) -> None:
    assert _fmt_num_pt(value, decimals) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [(0.0, "0"), (100.0, "100"), (1302.0, "1.302"), (5.73, "5,73"), (60.1, "60,1"), (1250.5, "1.250,5")],
)
def test_fmt_qty_pt(value: float, expected: str) -> None:
    assert _fmt_qty_pt(value) == expected


def test_fmt_datetime_brt_converts_from_utc() -> None:
    assert _fmt_datetime_brt(datetime(2026, 1, 1, 2, 30, tzinfo=timezone.utc)) == "31/12/2025 23:30 BRT"


def test_fmt_datetime_brt_falls_back_without_tzdata(monkeypatch: pytest.MonkeyPatch) -> None:
    def _missing(_key: str) -> None:
        raise ZoneInfoNotFoundError("no tzdata")

    monkeypatch.setattr(formatting, "ZoneInfo", _missing)
    assert _fmt_datetime_brt(datetime(2026, 1, 1, 2, 30, tzinfo=timezone.utc)) == "31/12/2025 23:30 BRT"
