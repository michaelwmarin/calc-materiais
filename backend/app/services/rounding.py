"""Rounding shared by the calculation modules: up for whatever is bought, and free of float noise."""

import math


def _ceil_clean(value: float) -> int:
    """Round up while avoiding IEEE-754 noise (e.g. 825.0000000000001 -> 825)."""
    if value <= 0:
        return 0
    return math.ceil(round(value, 9))


def _ceil_2dp(value: float) -> float:
    """Round up to two decimals, for materials sold in bulk (0.6831 -> 0.69)."""
    return _ceil_clean(value * 100) / 100


def _exact(value: float) -> float:
    """Drop only the floating-point noise: rounding for real is left to the project total."""
    return round(value, 6)
