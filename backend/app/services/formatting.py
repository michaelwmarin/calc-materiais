"""Pure-Python PT-BR number and date formatting (no dependency on OS locales)."""

from datetime import datetime, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

_SWAP_SEPARATORS = str.maketrans(",.", ".,")


def _fmt_int_pt(n: float) -> str:
    """Format an integer with PT-BR thousands separator (8654 -> 8.654)."""
    return f"{round(n):,}".translate(_SWAP_SEPARATORS)


def _fmt_num_pt(val: float, decimals: int = 2) -> str:
    """Format a number with PT-BR separators (5833.4 -> 5.833,40)."""
    return f"{val:,.{decimals}f}".translate(_SWAP_SEPARATORS)


def _fmt_qty_pt(val: float) -> str:
    """Format a quantity: integers without decimals, others with up to 2 (60.1 -> 60,1)."""
    text = _fmt_num_pt(val, 2)
    return text.rstrip("0").rstrip(",")


def _fmt_trimmed_pt(val: float, max_decimals: int) -> str:
    """Format with up to `max_decimals`, without trailing zeros (894.025, 4 -> 894,025)."""
    text = _fmt_num_pt(val, max_decimals)
    return text.rstrip("0").rstrip(",") if "," in text else text


def _fmt_measure_pt(val: float) -> str:
    """Format a measure: two decimals, or up to four when it really has them (0.8 -> 0,80; 0.825 -> 0,825)."""
    return _fmt_num_pt(val, 2) if abs(val - round(val, 2)) < 1e-6 else _fmt_trimmed_pt(val, 4)


def _sao_paulo_tz() -> tzinfo:
    try:
        return ZoneInfo("America/Sao_Paulo")
    except ZoneInfoNotFoundError:  # tzdata missing in the container
        return timezone(timedelta(hours=-3))


def _fmt_datetime_brt(moment: datetime) -> str:
    """Format an aware datetime in Sao Paulo time (dd/mm/aaaa HH:MM BRT)."""
    return moment.astimezone(_sao_paulo_tz()).strftime("%d/%m/%Y %H:%M BRT")
