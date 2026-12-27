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
_add("rate", 2 * np.pi / 60.0, "rpm", "rev/min", "r/min", "RPM")
_add("rate", 2 * np.pi, "rev/s", "rps")
_add("accel", 1.0, "m/s^2", "m/s2", "m/s²", "mps2")
_add("accel", 0.3048, "ft/s^2", "ft/s2", "ft/s²")
_add("pressure", 1.0, "Pa")
_add("pressure", 1e2, "hPa", "mbar", "mb")
_add("pressure", 1e3, "kPa")
_add("pressure", 1e5, "bar")
_add("pressure", 1e6, "MPa")
_add("pressure", 6894.757293168, "psi", "psia", "lbf/in²", "lbf/in^2")
_add("pressure", 3386.389, "inHg")
_add("pressure", 133.322387415, "mmHg")
_add("pressure", 101325.0, "atm")
_add("temperature", 1.0, "K")
_add("temperature", 1.0, "C", "°C", "degC", "deg C", "celsius", offset=273.15)
_add("temperature", 5.0 / 9.0, "F", "°F", "degF", "deg F", "fahrenheit", offset=273.15 - 32.0 * 5.0 / 9.0)
_add("mass", 1.0, "kg")
_add("mass", 1e-3, "gram", "grams")
_add("mass", 0.45359237, "lb", "lbs")
# NC2-E: what a rig measures - flows, torque, power, energy
_add("massflow", 1.0, "kg/s")
_add("massflow", 1 / 60.0, "kg/min")
_add("massflow", 1 / 3600.0, "kg/h", "kg/hr")
_add("massflow", 1e-3, "g/s")
_add("massflow", 1e-3 / 60.0, "g/min")
_add("massflow", 1e-3 / 3600.0, "g/h", "g/hr")
_add("massflow", 1e3 / 3600.0, "t/h")
_add("massflow", 0.45359237, "lb/s")
_add("massflow", 0.45359237 / 60.0, "lb/min")
_add("massflow", 0.45359237 / 3600.0, "lb/h", "lb/hr", "lbs/h", "lbs/hr", "pph")
_add("volume", 1.0, "m³", "m^3", "m3")
_add("volume", 1e-3, "L", "l", "liter", "litre")
_add("volume", 1e-6, "mL", "ml")
_add("volume", 0.003785411784, "gal")
_add("volumeflow", 1.0, "m³/s", "m^3/s", "m3/s")
_add("volumeflow", 1 / 3600.0, "m³/h", "m^3/h", "m3/h")
_add("volumeflow", 1e-3, "L/s", "l/s")
_add("volumeflow", 1e-3 / 60.0, "L/min", "l/min", "lpm")
_add("volumeflow", 1e-3 / 3600.0, "L/h", "l/h", "lph")
_add("volumeflow", 1e-6 / 60.0, "mL/min", "ml/min")
_add("volumeflow", 0.003785411784 / 60.0, "gal/min", "gpm")
_add("volumeflow", 0.028316846592 / 60.0, "ft³/min", "ft^3/min", "ft3/min", "cfm")
_add("torque", 1.0, "N·m", "Nm", "N*m", "N m", "N.m", "N-m")
_add("torque", 1e3, "kN·m", "kNm")
_add("torque", 1.3558179483314, "lbf·ft", "lbf-ft", "lb-ft", "ft-lb", "ft·lbf", "ft-lbf", "lbft")
_add("torque", 0.1129848290276, "lbf·in", "lbf-in", "lb-in", "in-lb")
_add("energy", 1.0, "J")
_add("energy", 1e3, "kJ")
_add("energy", 1e6, "MJ")
_add("energy", 3600.0, "Wh")
_add("energy", 3.6e6, "kWh")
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
_add("power", 1e6, "MW")
_add("power", 1e-3, "mW")
_add("power", 745.69987158227, "hp")
_add("power", 735.49875, "PS")
_add("frequency", 1.0, "Hz")
_add("frequency", 1e3, "kHz")

_LOWER: Dict[str, str] = {}
for _k in _TABLE:
    _LOWER.setdefault(_k.lower(), _k)                     # (the first keeps it: "nm" is NM as before, "Nm" is torque only as written)
# case matters where two units differ only by it (mA / ma is fine, but Pa / pa and m / M are kept as written)
for _k in ("mb", "mw", "mj", "mpa"):
    _LOWER.pop(_k, None)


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


def angle_unit(u: Optional[str]) -> Optional[str]:
    """ "deg" / "rad" for an angle written in one of them (however it is spelled), "deg/s" / "rad/s" for a rate; else None"""
    k = _known(u)
    return next((n for n in ("deg", "rad", "deg/s", "rad/s") if k and k == _TABLE[n]), None)


def turn(u: Optional[str]) -> Optional[float]:
    """A full turn in an angle's unit: 360 (deg), 2 pi (rad); None for anything that is no angle"""
    return {"deg": 360.0, "rad": 2 * float(np.pi)}.get(angle_unit(u) or "")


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


# RL-H (student review): a unit written as the name's ending ("pitch_deg", "alt_m", "speed_kmh"). Only endings that
# say one unit and nothing else: no single letters but "m" ("pos_n" is north, "x_v" a velocity), no "ms" (milliseconds
# or m/s?), no "s" (a plural).
_SUFFIX_UNITS = {
    "deg": "deg", "degs": "deg", "rad": "rad", "mrad": "mrad", "cdeg": "cdeg",
    "dps": "deg/s", "degps": "deg/s", "deg_s": "deg/s", "rads": "rad/s", "radps": "rad/s", "rad_s": "rad/s", "rpm": "rpm",
    "m": "m", "mm": "mm", "cm": "cm", "km": "km", "ft": "ft",
    "mps": "m/s", "m_s": "m/s", "kmh": "km/h", "kph": "km/h", "kts": "kt", "knots": "kt", "mph": "mph", "fps": "ft/s",
    "mps2": "m/s^2", "m_s2": "m/s^2",
    "sec": "s", "msec": "ms", "usec": "us",
    "hz": "Hz", "khz": "kHz", "pa": "Pa", "hpa": "hPa", "kpa": "kPa", "mpa": "MPa", "mbar": "mbar", "bar": "bar", "psi": "psi",
    "degc": "°C", "degf": "°F", "kelvin": "K",
    "volt": "V", "volts": "V", "mv": "mV", "ma": "mA", "kw": "kW", "kg": "kg", "lbf": "lbf",
    "lpm": "L/min", "lph": "L/h", "cfm": "ft³/min", "pph": "lb/h", "kgh": "kg/h", "kgph": "kg/h",
    "pct": "%", "percent": "%",
}
# an ending that says a unit only as written, or only beside the quantity's name ("exhaust_temp_F", "Accel_g")
_AS_WRITTEN = {"Nm": "N·m", "kNm": "kN·m", "MW": "MW"}
_BESIDE = {"F": (("temp",), "°F"), "C": (("temp",), "°C"), "K": (("temp",), "K"), "g": (("accel", "acc"), "g")}


def _ending(name: str) -> Tuple[Optional[str], int]:
    """(the unit a name's ending says, how many of its "_" parts say it)"""
    if "[" in name or name.rstrip().endswith(")"):
        return None, 0
    parts = name.strip().split("_")
    if len(parts) < 2 or not parts[0]:
        return None, 0
    raw, last = parts[-1], parts[-1].lower()
    if len(parts) >= 4 and parts[-2].lower() == "per" and parts[0]:                 # "fuel_flow_lb_per_h"
        u = f"{parts[-3]}/{raw}"
        return (u, 3) if _known(u) else (None, 0)
    if last in ("s", "s2") and len(parts) >= 3 and parts[-3]:
        return _SUFFIX_UNITS.get(f"{parts[-2].lower()}_{last}"), 2
    if raw in _AS_WRITTEN:
        return _AS_WRITTEN[raw], 1
    if raw in _BESIDE:
        words, u = _BESIDE[raw]
        return (u, 1) if any(p.lower().endswith(words) or p.lower().startswith(words) for p in parts[:-1]) else (None, 0)
    return _SUFFIX_UNITS.get(last), 1


def suffix_unit(name: str) -> Optional[str]:
    """The unit a name's ending says ("pitch_deg" -> "deg", "rate_deg_s" -> "deg/s", "flow_lb_per_h" -> "lb/h"); None for
    a name with a [unit] / (unit) after it, or no such ending"""
    return _ending(name)[0]


def suffix_stem(name: str) -> Optional[str]:
    """The name without the ending that says its unit ("fuel_flow_lb_per_h" -> "fuel_flow"), None without one"""
    u, n = _ending(name)
    return "_".join(name.strip().split("_")[:-n]) if u else None


def per_second(u: str) -> str:
    return f"{u}²" if u.endswith("/s") else f"{u}/s" if "/" not in u else f"({u})/s"


def times_second(u: str) -> str:
    return u[:-2] if u.endswith("/s") and len(u) > 2 else f"{u}·s"


def rate_time(u: Optional[str]) -> Optional[str]:
    """ "h" for lb/h, "min" for L/min: the time a rate counts in, when it is not the second"""
    m = re.match(r"^[^/]+/(h|hr|min)$", (u or "").strip())
    return m and {"hr": "h"}.get(m.group(1), m.group(1)) or None
