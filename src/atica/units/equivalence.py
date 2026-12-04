"""One-line "what does this unit equal" descriptions.

Every number comes from the unit registry, so there is no second conversion table: this module only
chooses *which* units to compare with.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Mapping, Optional

from .definitions import Unit
from .registry import UnitRegistry

#: built-in unit -> the neighbouring units worth showing next to it
_PARTNERS = {
    "mm": ("um",), "cm": ("mm",), "m": ("cm",), "km": ("m",), "um": ("mm",),
    "in": ("mm",), "ft": ("in", "m"), "yd": ("ft", "m"), "mi": ("ft", "km"),
    "mg": ("g",), "g": ("mg",), "kg": ("g",), "t": ("kg",), "lb": ("oz", "g"), "oz": ("g",),
    "mm2": ("cm2",), "cm2": ("mm2",), "m2": ("cm2",), "km2": ("m2",), "ha": ("m2",),
    "in2": ("cm2",), "ft2": ("in2", "m2"), "acre": ("ft2", "m2"),
    "mL": ("L",), "L": ("mL",), "m3": ("L",), "gal": ("qt", "L"), "qt": ("pt", "L"),
    "pt": ("fl_oz", "mL"), "fl_oz": ("mL",),
    "ms": ("s",), "s": ("ms",), "min": ("s",), "h": ("min",), "d": ("h",), "wk": ("d",),
    "piece": ("pair", "dozen"), "pair": ("piece",), "dozen": ("piece",), "gross": ("piece", "dozen"),
    "Pa": ("kPa",), "kPa": ("Pa",), "MPa": ("kPa", "bar"), "bar": ("kPa",), "psi": ("kPa",), "atm": ("kPa",),
    "N": ("kgf",), "kN": ("N",), "lbf": ("N",), "kgf": ("N",),
    "m/s": ("km/h",), "km/h": ("m/s",), "mph": ("km/h",), "ft/s": ("m/s",),
    "W": ("kW",), "kW": ("W",), "MW": ("kW",), "hp": ("W",),
    "J": ("kJ",), "kJ": ("J",), "MJ": ("kJ",), "kWh": ("MJ",), "cal": ("J",), "kcal": ("kJ",),
    "Hz": ("rpm",), "kHz": ("Hz",), "MHz": ("kHz",), "rpm": ("Hz",),
    "Nm": ("lbf-ft",), "lbf-ft": ("Nm",),
    "V": ("mV",), "mV": ("V",), "kV": ("V",), "A": ("mA",), "mA": ("A",), "kA": ("A",),
    "ohm": ("kohm",), "kohm": ("ohm",), "Mohm": ("kohm",),
}  # fmt: skip

_DEGREES = {"C": "°C", "F": "°F", "R": "°R", "K": "K"}


def _terminates(value: Fraction) -> bool:
    d = value.denominator
    for prime in (2, 5):
        while d % prime == 0:
            d //= prime
    return d == 1


def _exact(value: Fraction) -> Optional[str]:
    """The value as a short exact decimal, or ``None`` when it has no short one."""
    scaled = abs(value) * 10**12
    if scaled.denominator != 1:
        return None
    whole, rest = divmod(scaled.numerator, 10**12)
    text = ("%s.%012d" % (format(whole, ","), rest)).rstrip("0").rstrip(".")
    too_long = len(format(whole, "d")) > 13  # 1e300 written out would not fit under a selector
    if too_long or len(text.replace(",", "").replace(".", "").strip("0")) > 11:
        return None
    return "-" + text if value < 0 else text


def _equals(left: str, value: Fraction, right: str) -> str:
    exact = _exact(value)
    if exact is not None:
        return "1 %s = %s %s" % (left, exact, right)
    return "1 %s ≈ %s %s" % (left, format(float(value), ",.6g"), right)


def _scale(unit: Unit, other: Unit) -> str:
    """``other = unit x m + b`` written as a formula (temperature scales, which have offsets)."""
    m = unit.factor / other.factor
    b = unit.offset * m - other.offset
    source, target = _DEGREES[unit.symbol], _DEGREES[other.symbol]
    ratio = str(_exact(m)) if _terminates(m) else "%d/%d" % (m.numerator, m.denominator)
    factor = "" if m == 1 else " × " + ratio
    if b == 0:
        return "%s = %s%s" % (target, source, factor)
    if _terminates(b):
        return "%s = %s%s %s %s" % (target, source, factor, "+" if b > 0 else "−", _exact(abs(b)))
    shift = b / m  # for example °C = (°F − 32) × 5/9
    return "%s = (%s %s %s)%s" % (target, source, "+" if shift > 0 else "−", _exact(abs(shift)), factor)


def describe(registry: UnitRegistry, symbol: str, notation: Optional[Mapping[str, str]] = None) -> str:
    """Implementation of :func:`atica.units.describe_unit`."""
    unit = registry.get(symbol)
    names = notation or {}

    def shown(name: str) -> str:
        return names.get(name, name)

    if unit.custom:
        assert unit.definition is not None
        reference, ratio = unit.definition
        if reference == unit.symbol:
            return "Custom unit: no standard equivalent."
        return "Custom unit: " + _equals(shown(unit.symbol), ratio, shown(reference))
    if unit.category == "temperature":
        others = [o for o in ("K", "C", "F") if o != unit.symbol][:2]
        formulas = "; ".join(_scale(unit, registry.get(o)) for o in others)
        return formulas + (" (offset scales, not simple ratios)" if unit.is_offset else "")
    parts = []
    for partner in _PARTNERS.get(unit.symbol, ()):
        ratio = registry.factor(unit.symbol, partner)
        if unit.category == "count" and ratio < 1 and (1 / ratio).denominator == 1:
            parts.append(_equals(shown(partner), 1 / ratio, shown(unit.symbol)))
        else:
            parts.append(_equals(shown(unit.symbol), ratio, shown(partner)))
    return " · ".join(parts)
