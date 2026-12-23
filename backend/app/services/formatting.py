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


def _sao_paulo_tz() -> tzinfo:
    try:
        return ZoneInfo("America/Sao_Paulo")
    except ZoneInfoNotFoundError:  # tzdata missing in the container
        return timezone(timedelta(hours=-3))


def _fmt_datetime_brt(moment: datetime) -> str:
    """Format an aware datetime in Sao Paulo time (dd/mm/aaaa HH:MM BRT)."""
    return moment.astimezone(_sao_paulo_tz()).strftime("%d/%m/%Y %H:%M BRT")
