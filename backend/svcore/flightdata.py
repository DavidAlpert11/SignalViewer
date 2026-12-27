"""FD-1 (owner, 2026-12-26: "Tacview has only the position and the angles, and shows the angle of attack, Mach..."): what a track and its
attitude say of the flight. QUANTITIES is the one list: the server works out what is in it, the map's box shows what is in it.

What it is NOT: a measurement. The velocity is of the track, over the ground; with no wind given, the angle of attack, the sideslip, Mach
and the airspeed are as in still air. Two derivatives of a position are mostly noise when it is a receiver's: the noise is measured from the
track itself, the window grows (1, 2, 4 s) until the answer stands over it - and where it does not, there is no number.
"""
import re
from typing import Any, Dict, List, NamedTuple, Optional, Tuple

import numpy as np

G0 = 9.80665
WINDOWS = (1.0, 2.0, 4.0)                        # s
MOST_ACC, MOST_ANGLE = 0.5, 1.0                  # the noise allowed in an answer: m/s2, degrees (one standard deviation)
SLOW = 3.0                                       # m/s: under it a direction of flight means nothing


class Quantity(NamedTuple):
    key: str
    unit: str
    group: str                                   # "path" | "air" | "load": how the box sorts them
    needs: Tuple[str, ...]                       # "alt", "attitude", "wing" (an aircraft that flies by its wing or body)
    names: Tuple[str, ...] = ()                  # as recordings call it: a recorded one is shown instead


QUANTITIES: Tuple[Quantity, ...] = (
    Quantity("fpa", "deg", "path", ("alt",), ("gamma", "fpa", "flightpathangle", "pathangle")),
    Quantity("turn", "deg/s", "path", ()),
    Quantity("radius", "m", "path", ()),
    Quantity("alpha", "deg", "air", ("alt", "attitude", "wing"), ("alpha", "aoa", "alfa", "angleofattack")),
    Quantity("beta", "deg", "air", ("alt", "attitude", "wing"), ("beta", "aos", "ssa", "sideslip", "sideslipangle", "angleofsideslip")),
    Quantity("mach", "", "air", ("alt", "wing"), ("mach", "machno", "machnumber", "ma")),
    Quantity("qbar", "Pa", "air", ("alt", "wing"), ("qbar", "dynamicpressure", "dynpress")),
    Quantity("nz", "g", "load", ("alt",), ("nz", "loadfactor", "gload")),
    Quantity("energy", "m", "load", ("alt",)),
)
WINGED = ("aircraft", "uav", "missile")


def atmosphere(h: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """the standard atmosphere (ISA, to 32 km): the speed of sound (m/s) and the density (kg/m3)"""
    h = np.clip(np.asarray(h, dtype=np.float64), -1000.0, 32000.0)
    T1, p1 = 216.65, 22632.06
    T = np.where(h <= 11000, 288.15 - 0.0065 * h, np.where(h <= 20000, T1, T1 + 0.001 * (h - 20000)))
    p = np.where(h <= 11000, 101325.0 * (np.maximum(288.15 - 0.0065 * h, 1.0) / 288.15) ** 5.255877,
                 np.where(h <= 20000, p1 * np.exp(-G0 * (h - 11000) / (287.053 * T1)),
                          5474.889 * (np.maximum(T, T1) / T1) ** (-G0 / (287.053 * 0.001))))
    return np.sqrt(1.4 * 287.053 * T), p / (287.053 * T)


def _weights(n: int, dt: float) -> np.ndarray:
    """least-squares parabola over n even samples: rows give the value, the first and the second derivative at the middle"""
    x = (np.arange(n) - n // 2) * dt
    c = np.linalg.pinv(np.c_[np.ones(n), x, x * x])
    c[2] *= 2.0
    return c


def motion(t: np.ndarray, p: np.ndarray, window: float) -> Tuple[np.ndarray, np.ndarray, float, float]:
    """velocity and acceleration of positions p [n, 3] at even times, over `window` seconds, and one standard deviation of the noise in
    each (from how far the positions lie from their own parabola)"""
    dt = float(t[1] - t[0])
    n = max(5, int(round(window / dt)) // 2 * 2 + 1)
    if n >= len(t):
        nan = np.full(p.shape, np.nan)
        return nan, nan, np.inf, np.inf
    w = _weights(n, dt)
    out = [np.stack([np.convolve(p[:, k], row[::-1], mode="same") for k in range(3)], axis=1) for row in w]
    edge = n // 2
    for a in out:
        a[:edge] = a[-edge:] = np.nan
    rest = (p - out[0])[edge:-edge]
    good = np.isfinite(rest).all(axis=1)
    if not good.any():
        return out[1], out[2], np.inf, np.inf
    # (the median: a manoeuvre is not noise)
    s = 1.4826 * float(np.median(np.abs(rest[good] - np.median(rest[good], axis=0)))) * np.sqrt(n / max(1, n - 3))
    return out[1], out[2], s * float(np.linalg.norm(w[1])), s * float(np.linalg.norm(w[2]))


def to_body(v: np.ndarray, roll: np.ndarray, pitch: np.ndarray, yaw: np.ndarray) -> np.ndarray:
    """vectors in north-east-down to the body's axes (forward, right, down); angles in radians"""
    cr, sr, cp, sp, cy, sy = np.cos(roll), np.sin(roll), np.cos(pitch), np.sin(pitch), np.cos(yaw), np.sin(yaw)
    n, e, d = v.T
    return np.stack([cp * cy * n + cp * sy * e - sp * d,
                     (sr * sp * cy - cr * sy) * n + (sr * sp * sy + cr * cy) * e + sr * cp * d,
                     (cr * sp * cy + sr * sy) * n + (cr * sp * sy - sr * cy) * e + cr * cp * d], axis=1)


def work_out(t: np.ndarray, lat: np.ndarray, lon: np.ndarray, alt: Optional[np.ndarray] = None,
             attitude: Optional[Tuple[np.ndarray, np.ndarray, np.ndarray]] = None, kind: str = "aircraft",
             wind: Tuple[float, float] = (0.0, 0.0)) -> Dict[str, Any]:
    """{"values": {key: array at t}, "why": {key: why there is none}, "window": s}. attitude: roll, pitch, yaw in radians; wind: where the air
    goes, north and east, m/s"""
    why: Dict[str, str] = {}
    have = {"alt": alt is not None, "attitude": attitude is not None, "wing": kind in WINGED}
    want = []
    for q in QUANTITIES:
        lack = next((x for x in q.needs if not have[x]), None)
        if lack:
            why[q.key] = lack
        else:
            want.append(q.key)
    none: Dict[str, Any] = {"values": {}, "why": {**why, **{k: "short" for k in want}}, "window": None}
    ok = np.isfinite(t) & np.isfinite(lat) & np.isfinite(lon) & (np.isfinite(alt) if alt is not None else True)
    ok[ok] = np.diff(t[ok], prepend=-np.inf) > 0
    if ok.sum() < 7:
        return none
    tk = t[ok]
    # a position held between fixes is one fix, not many at rest
    moved = np.r_[True, (np.diff(lat[ok]) != 0) | (np.diff(lon[ok]) != 0) | (np.diff(alt[ok]) != 0 if alt is not None else False)]
    if moved.sum() < 7:
        return none
    fix = tk[moved]
    dt = float(np.median(np.diff(fix)))
    if (fix[-1] - fix[0]) / dt > 2e6:
        return none
    g = np.arange(fix[0], fix[-1] + dt / 2, dt)
    R, la0 = 6371008.8, float(np.median(lat[ok]))
    h = np.interp(g, fix, alt[ok][moved]) if alt is not None else np.zeros(len(g))
    p = np.stack([np.radians(np.interp(g, fix, lat[ok][moved]) - la0) * R, np.radians(np.interp(g, fix, lon[ok][moved]) - float(np.median(lon[ok]))) * R * np.cos(np.radians(la0)), -h], axis=1)
    far = np.interp(g, 0.5 * (fix[1:] + fix[:-1]), np.diff(fix)) > 3 * dt               # between fixes far apart nothing is known
    p[far] = np.nan
    att = np.stack([np.interp(g, tk[np.isfinite(a[ok])], np.unwrap(a[ok][np.isfinite(a[ok])])) for a in attitude], axis=1) \
        if attitude is not None and all(np.isfinite(a[ok]).sum() > 1 for a in attitude) else None
    if att is None and attitude is not None:
        why.update({q.key: "attitude" for q in QUANTITIES if "attitude" in q.needs})
    out: Dict[str, np.ndarray] = {}
    window = None

    def solve(v: np.ndarray, a: np.ndarray, sv: float, sa: float) -> Dict[str, np.ndarray]:
        gs = np.hypot(v[:, 0], v[:, 1])
        air = v - np.array([wind[0], wind[1], 0.0])
        V = np.linalg.norm(air, axis=1)
        got: Dict[str, np.ndarray] = {}
        with np.errstate(invalid="ignore", divide="ignore"):
            slow, slow3 = gs < SLOW, V < SLOW
            steady = np.degrees(sv / np.maximum(V, 1e-9)) <= MOST_ANGLE
            if sa <= MOST_ACC:
                rate = np.degrees((v[:, 0] * a[:, 1] - v[:, 1] * a[:, 0]) / gs ** 2)
                got["turn"] = np.where(slow, np.nan, rate)
                got["radius"] = np.where(slow | (np.abs(rate) < 0.3), np.nan, gs / np.abs(np.radians(rate)))
            if alt is not None:
                got["fpa"] = np.where(slow3 | ~steady, np.nan, np.degrees(np.arctan2(-v[:, 2], gs)))
                got["energy"] = np.interp(g, fix, alt[ok][moved]) + np.sum(v ** 2, axis=1) / (2 * G0)
                sound, rho = atmosphere(h)
                got["mach"], got["qbar"] = V / sound, 0.5 * rho * V ** 2
                if sa <= MOST_ACC:
                    f = a - np.array([0.0, 0.0, G0])                                     # what an accelerometer would feel
                    if att is not None:
                        got["nz"] = -to_body(f, *att.T)[:, 2] / G0
                    else:                                                                # across the way it flies: the lift, near enough
                        along = np.sum(f * v, axis=1) / np.maximum(np.sum(v ** 2, axis=1), 1e-9)
                        got["nz"] = np.where(slow3, np.nan, np.linalg.norm(f - along[:, None] * v, axis=1) / G0)
                if att is not None:
                    b = to_body(air, *att.T)
                    got["alpha"] = np.where(slow3 | ~steady, np.nan, np.degrees(np.arctan2(b[:, 2], b[:, 0])))
                    got["beta"] = np.where(slow3 | ~steady, np.nan, np.degrees(np.arcsin(np.clip(b[:, 1] / V, -1, 1))))
        return got
    for win in WINDOWS:                                                  # each quantity from the shortest window that is over the noise
        v, a, sv, sa = motion(g, p, win)
        for k, y in solve(v, a, sv, sa).items():
            if k in want and k not in why and k not in out and np.isfinite(y).any():
                out[k] = y
                window = win
        if all(k in out or k in why for k in want):
            break
    for k in want:
        if k not in out:
            why.setdefault(k, "noise" if len(g) * dt > WINDOWS[0] else "short")

    def back(y: np.ndarray) -> np.ndarray:
        i = np.clip(np.round((t - g[0]) / dt), 0, len(g) - 1)
        i = np.where(np.isfinite(i), i, 0).astype(int)
        return np.where((t >= g[0]) & (t <= g[-1]), y[i], np.nan)
    return {"values": {k: back(y) for k, y in out.items()}, "why": why, "window": window}


class FlightDataError(Exception):
    pass


WHY = {"alt": "it needs an altitude", "attitude": "it needs roll, pitch and yaw", "wing": "a vehicle of this kind does not fly by a wing",
       "noise": "the track is too noisy for it", "short": "the track is too short"}


def one(signals: List[Tuple[np.ndarray, np.ndarray]], params: Dict[str, Any]) -> Tuple[np.ndarray, np.ndarray]:
    """the derived signal: params.out of QUANTITIES from latitude, longitude, altitude and maybe roll, pitch, yaw (params.rad: they are in
    radians; params.kind: the vehicle; params.wind: where the air goes, north and east), at the latitude's samples"""
    out = str(params.get("out", "alpha"))
    if out not in {q.key for q in QUANTITIES}:
        raise FlightDataError("Choose what to make: " + ", ".join(q.key for q in QUANTITIES) + ".")
    if len(signals) not in (3, 6):
        raise FlightDataError("The flight's numbers take latitude, longitude, altitude (and roll, pitch, yaw).")
    t = np.asarray(signals[0][0], dtype=np.float64)

    def on(s: Tuple[np.ndarray, np.ndarray]) -> np.ndarray:
        ts, y = (np.asarray(x, dtype=np.float64) for x in s)
        ok = np.isfinite(ts) & np.isfinite(y)
        return np.interp(t, ts[ok], y[ok], left=np.nan, right=np.nan) if ok.sum() > 1 else np.full(len(t), np.nan)
    lat, lon, alt = np.asarray(signals[0][1], dtype=np.float64), on(signals[1]), on(signals[2])
    if np.isfinite(lat).any() and float(np.nanmax(np.abs(lat))) > 90:
        lat, lon = lat / 1e7, lon / 1e7
    att = None
    if len(signals) == 6:
        to = 1.0 if params.get("rad") else np.pi / 180.0
        att = tuple(on((s[0], np.unwrap(np.asarray(s[1], dtype=np.float64) * to))) for s in signals[3:])
    w = params.get("wind") or (0.0, 0.0)
    r = work_out(t, lat, lon, alt, att, str(params.get("kind") or "aircraft"), (float(w[0]), float(w[1])))      # type: ignore[arg-type]
    if out not in r["values"]:
        raise FlightDataError(f"This cannot be worked out here: {WHY.get(r['why'].get(out, ''), 'nothing to work it out from')}.")
    return t, r["values"][out]


# how many of the unit a value is shown in (Quantity.unit) one of the written unit is
UNITS: Dict[str, Dict[str, float]] = {
    "deg": {"deg": 1.0, "degs": 1.0, "degree": 1.0, "degrees": 1.0, "°": 1.0, "rad": 180 / np.pi, "rads": 180 / np.pi, "radian": 180 / np.pi, "radians": 180 / np.pi,
            "mrad": 0.18 / np.pi, "cdeg": 0.01},
    "g": {"g": 1.0, "gs": 1.0, "m/s2": 1 / G0, "m/s²": 1 / G0, "m/s^2": 1 / G0, "mps2": 1 / G0, "m/s/s": 1 / G0},
    "Pa": {"pa": 1.0, "hpa": 100.0, "mbar": 100.0, "kpa": 1000.0, "psf": 47.880259, "psi": 6894.7573},
}


def name_and_unit(leaf: str) -> Tuple[str, str]:
    """a signal's own name without its case, its separators and its unit, and the unit written with it: "ALPHA_deg", "Angle of Attack [rad]"
    -> ("alpha", "deg"), ("angleofattack", "rad"). A unit is a word of its own: the "rad" of "radar" is none"""
    m = re.fullmatch(r"(.*?)\s*[\[(]([^\])]*)[\])]\s*", leaf)
    name, unit = (m[1], m[2].strip().lower()) if m else (leaf, "")
    words = [w for w in re.split(r"[^0-9A-Za-z°]+", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)) if w]
    if not unit and len(words) > 1 and any(words[-1].lower() in u for u in UNITS.values()) and words[-1].lower() not in ("g",):
        unit = words.pop().lower()
    return "".join(words).lower(), unit


def recorded(names: List[str], beside: str) -> Dict[str, str]:
    """the recording's own signals of these quantities: {key: signal name}. Beside the object's position first (`6dof.lat` -> `6dof.alpha`);
    else the only one there is in the recording, where no other object has it beside a position of its own (ArduPilot's `AOA.AOA`)"""
    def split(n: str) -> Tuple[str, str]:
        bare = n.split(" [")[0]
        k = bare.rfind(".") + 1
        return n[:k], n[k:]
    head = split(beside)[0]
    placed = {split(n)[0] for n in names if name_and_unit(split(n)[1])[0] in ("lat", "latitude")} - {head}
    by: Dict[str, List[str]] = {}
    for n in names:
        by.setdefault(name_and_unit(split(n)[1])[0], []).append(n)
    out: Dict[str, str] = {}
    for q in QUANTITIES:
        found = [n for w in q.names for n in by.get(w, ())]
        near = [n for n in found if split(n)[0] == head]
        free = [n for n in found if split(n)[0] not in placed]
        if near or (len(found) == 1 and free):
            out[q.key] = (near or free)[0]
    return out


def in_unit(q: Quantity, name: str, y: np.ndarray, worked: Optional[np.ndarray], attitude_rad: Optional[bool] = None) -> Tuple[np.ndarray, str]:
    """a recorded signal in the unit it is shown in, and how the unit was known: "written"; "compared" with what the track gives;
    "size" (a value only one of them reaches); "guess" - the screen says so"""
    unit = name_and_unit(name[name.split(" [")[0].rfind(".") + 1:])[1]
    known = UNITS.get(q.unit)
    if known is None or unit in known:
        return y * (known or {}).get(unit, 1.0), "written"
    other = {"deg": 180 / np.pi, "g": 1 / G0}.get(q.unit)
    if other is None:
        return y, "guess"
    if worked is not None:
        ok = np.isfinite(y) & np.isfinite(worked)
        if ok.sum() >= 20:
            a, b = (float(np.median(np.abs(v[ok] - worked[ok]))) for v in (y, y * other))
            if max(a, b) > (1.0 if q.unit == "deg" else 0.3) and min(a, b) < 0.4 * max(a, b):
                return (y if a < b else y * other), "compared"
    top = float(np.nanmax(np.abs(y))) if np.isfinite(y).any() else 0.0
    if q.unit == "deg":
        if top > 3.3:
            return y, "size"
        return (y * other if attitude_rad else y), "guess"
    mid = float(np.nanmedian(np.abs(y))) if np.isfinite(y).any() else 0.0
    return (y * other, "size") if 7.0 < mid < 13.0 else (y, "guess")
