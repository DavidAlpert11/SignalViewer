"""OR-N6: units the app understands. A unit named in brackets at the end of a signal's name ("Speed [km/h]") - or given
in the names file's "units" - is used, not only shown: two signals compared (a command and its response, the same
signal in two files, a signal and its limits) are brought to one unit when both name one of the same kind, and the
reader is told when only one does.

Only units this table knows are converted; an unknown or a mismatched kind is never guessed at."""
import re
from typing import Dict, Optional, Tuple

import numpy as np

_BRACKET = re.compile(r"\[([^\]]*)\]\s*$")

# unit -> (kind, scale to the kind's base unit, offset): base = value * scale + offset
_TABLE: Dict[str, Tuple[str, float, float]] = {}


def _add(kind: str, scale: float, *names: str, offset: float = 0.0) -> None:
    for n in names:
        _TABLE[n] = (kind, scale, offset)


_add("length", 1.0, "m", "meter", "meters", "metre", "metres")
_add("length", 1e3, "km")
_add("length", 1e-2, "cm")
_add("length", 1e-3, "mm")
_add("length", 0.3048, "ft", "feet")
_add("length", 0.0254, "in", "inch")
_add("length", 1852.0, "nmi", "NM")
_add("length", 1609.344, "mi", "mile")
_add("speed", 1.0, "m/s", "mps", "m s-1")
_add("speed", 1 / 3.6, "km/h", "kph", "kmh", "km/hr")
_add("speed", 0.44704, "mph")
_add("speed", 1852.0 / 3600.0, "kt", "kts", "kn", "knot", "knots")
_add("speed", 0.3048, "ft/s", "fps")
_add("speed", 0.3048 / 60.0, "ft/min", "fpm")
_add("angle", 1.0, "rad", "radian", "radians")
_add("angle", np.pi / 180.0, "deg", "degree", "degrees", "°")
_add("angle", 1e-3, "mrad")
_add("rate", 1.0, "rad/s")
_add("rate", np.pi / 180.0, "deg/s", "dps", "°/s")
_add("rate", 2 * np.pi / 60.0, "rpm")
_add("accel", 1.0, "m/s^2", "m/s2", "m/s²", "mps2")
_add("accel", 0.3048, "ft/s^2", "ft/s2")
_add("pressure", 1.0, "Pa")
_add("pressure", 1e2, "hPa", "mbar", "mb")
_add("pressure", 1e3, "kPa")
_add("pressure", 1e5, "bar")
_add("pressure", 6894.757293168, "psi")
_add("pressure", 101325.0, "atm")
_add("temperature", 1.0, "K")
_add("temperature", 1.0, "C", "°C", "degC", "deg C", "celsius", offset=273.15)
_add("temperature", 5.0 / 9.0, "F", "°F", "degF", "deg F", "fahrenheit", offset=273.15 - 32.0 * 5.0 / 9.0)
_add("mass", 1.0, "kg")
_add("mass", 1e-3, "gram", "grams")
_add("mass", 0.45359237, "lb", "lbs")
_add("force", 1.0, "N")
_add("force", 1e3, "kN")
_add("force", 4.4482216152605, "lbf")
_add("time", 1.0, "s", "sec")
_add("time", 1e-3, "ms")
_add("time", 1e-6, "us", "µs")
_add("time", 60.0, "min")
_add("time", 3600.0, "h", "hr")
_add("voltage", 1.0, "V")
_add("voltage", 1e-3, "mV")
_add("current", 1.0, "A")
_add("current", 1e-3, "mA")
_add("power", 1.0, "W")
_add("power", 1e3, "kW")
_add("frequency", 1.0, "Hz")
_add("frequency", 1e3, "kHz")

_LOWER = {k.lower(): k for k in _TABLE}
# case matters where two units differ only by it (mA / ma is fine, but Pa / pa and m / M are kept as written)
_LOWER.pop("mb", None)


def unit_of(name: str, units: Optional[Dict[str, str]] = None) -> Optional[str]:
    """the unit a signal names: the names file's (by the name as in the file) first, else the one in brackets"""
    if units and name in units and units[name]:
        return str(units[name]).strip()
    m = _BRACKET.search(name)
    u = m.group(1).strip() if m else ""
    return u or None


def _known(u: Optional[str]) -> Optional[Tuple[str, float, float]]:
    if not u:
        return None
    u = u.strip()
    if u in _TABLE:
        return _TABLE[u]
    k = _LOWER.get(u.lower())
    return _TABLE[k] if k else None


def kind(u: Optional[str]) -> Optional[str]:
    k = _known(u)
    return k[0] if k else None


def conversion(src: Optional[str], dst: Optional[str]) -> Optional[Tuple[float, float]]:
    """(scale, offset) with dst = src * scale + offset; None when either is unknown or they measure different things.
    (1, 0) for two names of one unit."""
    a, b = _known(src), _known(dst)
    if not a or not b or a[0] != b[0]:
        return None
    scale = a[1] / b[1]
    offset = (a[2] - b[2]) / b[1]
    return float(scale), float(offset)


def convert(y: np.ndarray, src: Optional[str], dst: Optional[str]) -> np.ndarray:
    c = conversion(src, dst)
    if not c or (abs(c[0] - 1.0) < 1e-12 and c[1] == 0.0):
        return y
    return np.asarray(y, dtype=np.float64) * c[0] + c[1]


def same_unit(src: Optional[str], dst: Optional[str]) -> bool:
    c = conversion(src, dst)
    return bool(c and abs(c[0] - 1.0) < 1e-12 and c[1] == 0.0) or (bool(src) and src == dst)


def match(a_name: str, b_name: str, units: Optional[Dict[str, str]] = None) -> Dict[str, Optional[str]]:
    """How b is brought to a's unit: {"a": unit, "b": unit, "how": "same" | "converted" | "one" | "different" | None}.
    "one": only one of them names a unit (compared as they are; the reader is told). "different": both name one,
    of kinds this table cannot bring together (compared as they are; the reader is told)."""
    ua, ub = unit_of(a_name, units), unit_of(b_name, units)
    if not ua and not ub:
        how: Optional[str] = None
    elif not ua or not ub:
        how = "one"
    elif same_unit(ub, ua):
        how = "same"
    elif conversion(ub, ua):
        how = "converted"
    else:
        how = "different"
    return {"a": ua, "b": ub, "how": how}
