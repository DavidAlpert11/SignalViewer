"""N7 (owner, 2026-12-08: "can the app check that the navigation is fine - the IMU against the velocity and the position"):
three consistency checks of one navigation solution against itself and its IMU, each a residual over time that should
stay near zero, with the stretches where it does not:

    posvel   the position's own rate of change (north / east / down from lat / lon / alt) - the velocity (m/s)
    velimu   the velocity's rate of change - the accelerometers turned to north / east / down by the attitude, plus
             gravity (m/s²): what the IMU felt against what the solution did
    gyroatt  the body rates the attitude's changes imply - the gyros (deg/s)

Each is worked on one even time grid (the first source's median step), both sides smoothed over `smooth_s` (1 s: a
derivative of logged values is noisy; a real inconsistency lasts longer). The accelerometers in g and the gyros in
deg/s are taken as they say (the caller passes the units); angles in degrees or radians. Pure numpy."""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

R_EARTH = 6378137.0


def metres(dlat, dlon, lat0: float):
    """(north, east) in metres of a difference in latitude / longitude (degrees) near `lat0`, by the Earth's own radii there
    (svcore/site._radii) - one conversion for every distance the app says: on a sphere one error was 25.9 m and 25.8."""
    from svcore.site import _radii
    ns, ew = _radii(float(lat0))
    return np.radians(dlat) * ns, np.radians(dlon) * ew * np.cos(np.radians(lat0))
G = 9.80665
Series = Tuple[np.ndarray, np.ndarray]
CHECKS = ("posvel", "velimu", "gyroatt")
# what the Settings show for a stretch's limit: m/s, m/s², deg/s. Left as they are, no number decides: the limit is the
# check's own usual level in this recording (`own_limit`); another number is a person's own limit
THRESHOLDS = {"posvel": 2.0, "velimu": 2.0, "gyroatt": 5.0}
# a jump of the velocity is a short spike of its rate (the smoothing's width): the IMU check counts shorter stretches
MIN_S = {"posvel": 1.0, "velimu": 0.5, "gyroatt": 1.0}


class NavCheckError(ValueError):
    pass


def _f(x) -> np.ndarray:
    return np.asarray(x, dtype=np.float64)


def _grid(signals: Sequence[Series]) -> np.ndarray:
    t0 = max(float(_f(t)[0]) for t, _ in signals)
    t1 = min(float(_f(t)[-1]) for t, _ in signals)
    if t1 <= t0:
        raise NavCheckError("The signals of this check do not overlap in time.")
    t = _f(signals[0][0])
    dt = float(np.median(np.diff(t))) if len(t) > 1 else 0.1
    dt = max(dt, (t1 - t0) / 2_000_000)                 # never more than 2 M points
    return np.arange(t0, t1 + dt / 2, dt)


def _on(g: np.ndarray, s: Series) -> np.ndarray:
    t, y = _f(s[0]), _f(s[1])
    ok = np.isfinite(y)
    return np.interp(g, t[ok], y[ok]) if ok.sum() >= 2 else np.full(len(g), np.nan)


def _smooth(y: np.ndarray, n: int) -> np.ndarray:
    if n <= 1:
        return y
    k = np.ones(n) / n
    return np.convolve(np.nan_to_num(y), k, mode="same")


def _deriv(g: np.ndarray, y: np.ndarray) -> np.ndarray:
    return np.gradient(y, g)


def _size(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    return np.sqrt(a ** 2 + b ** 2 + c ** 2)


def _timing(g: np.ndarray, side: Sequence[np.ndarray]) -> np.ndarray:
    """What one step of the grid moves a side by: two logged signals are not lined up closer than that, so a difference
    of twice it (one step for each of the two) is their timing, not a disagreement."""
    return 2.0 * float(g[1] - g[0]) * _size(*(np.gradient(x, g) for x in side)) if len(g) > 2 else np.zeros(len(g))


def _rot(roll: np.ndarray, pitch: np.ndarray, yaw: np.ndarray):
    """the body-to-NED rotation (aerospace z-y-x), as nine arrays"""
    cr, sr, cp, sp, cy, sy = np.cos(roll), np.sin(roll), np.cos(pitch), np.sin(pitch), np.cos(yaw), np.sin(yaw)
    return ((cp * cy, sr * sp * cy - cr * sy, cr * sp * cy + sr * sy),
            (cp * sy, sr * sp * sy + cr * cy, cr * sp * sy - sr * cy),
            (-sp, sr * cp, cr * cp))


def _quat_euler(w, x, y, z):
    roll = np.arctan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))
    pitch = np.arcsin(np.clip(2 * (w * y - z * x), -1, 1))
    yaw = np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
    return roll, pitch, yaw


def _angles(g: np.ndarray, att: Sequence[Series], kind: str, unit: str):
    if kind == "quat":
        return _quat_euler(*(_on(g, s) for s in att))
    r, p, y = (np.unwrap(_on(g, s) if unit == "rad" else np.radians(_on(g, s))) for s in att)
    return r, p, y


def residual(check: str, signals: Sequence[Series], params: Optional[Dict] = None) -> Tuple[np.ndarray, Dict[str, np.ndarray]]:
    """The grid and the residual's parts of one check ("n", "e", "d", "h" horizontal, "v", "mag"; gyroatt: "p", "q", "r",
    "mag"), "size": how large what is compared is, "timing": what a step of the grid moves it by. signals in order: posvel - lat, lon, alt, vn, ve, vd; velimu - vn, ve, vd, the attitude (roll, pitch, yaw or
    qw, qx, qy, qz), ax, ay, az; gyroatt - the attitude, gx, gy, gz. params: att "euler" / "quat", angleUnit "deg" /
    "rad", accUnit "mps2" / "g", gyroUnit "rad" / "deg", smooth_s (1)."""
    p = params or {}
    if check not in CHECKS:
        raise NavCheckError(f"Unknown navigation check {check!r}: use posvel, velimu or gyroatt.")
    att_n = 4 if p.get("att") == "quat" else 3
    need = {"posvel": 6, "velimu": 3 + att_n + 3, "gyroatt": att_n + 3}[check]
    if len(signals) != need:
        raise NavCheckError(f"The {check} check needs {need} signals, got {len(signals)}.")
    g = _grid(signals)
    dt = float(g[1] - g[0]) if len(g) > 1 else 0.1
    n = max(1, int(round(float(p.get("smooth_s", 1.0)) / dt)))
    sm = lambda y: _smooth(y, n)                               # noqa: E731
    if check == "posvel":
        lat, lon, alt, vn, ve, vd = (_on(g, s) for s in signals)
        lat0 = float(np.nanmedian(lat))
        north = np.radians(lat - lat0) * R_EARTH          # (a check of a track against itself: svcore/chain._sphere says why)
        east = np.radians(lon - float(np.nanmedian(lon))) * R_EARTH * np.cos(np.radians(lat0))
        parts = {"n": sm(_deriv(g, north)) - sm(vn), "e": sm(_deriv(g, east)) - sm(ve), "d": sm(_deriv(g, -alt)) - sm(vd)}
        parts["h"] = np.hypot(parts["n"], parts["e"])
        parts["v"] = np.abs(parts["d"])
        parts["mag"] = np.sqrt(parts["n"] ** 2 + parts["e"] ** 2 + parts["d"] ** 2)
        parts["size"] = np.fmax(_size(sm(vn), sm(ve), sm(vd)), _size(sm(_deriv(g, north)), sm(_deriv(g, east)), sm(_deriv(g, alt))))
        parts["timing"] = _timing(g, [sm(v) for v in (vn, ve, vd)])
        return g, parts
    att = signals[3:3 + att_n] if check == "velimu" else signals[:att_n]
    roll, pitch, yaw = _angles(g, att, p.get("att", "euler"), p.get("angleUnit", "deg"))
    if check == "velimu":
        vn, ve, vd = (_on(g, s) for s in signals[:3])
        f = [_on(g, s) * (G if p.get("accUnit") == "g" else 1.0) for s in signals[3 + att_n:]]
        R = _rot(roll, pitch, yaw)
        a_imu = [R[i][0] * f[0] + R[i][1] * f[1] + R[i][2] * f[2] for i in range(3)]
        a_imu[2] = a_imu[2] + G                                   # NED: gravity pulls down (+d)
        parts = {k: sm(_deriv(g, v)) - sm(a) for k, v, a in zip(("n", "e", "d"), (vn, ve, vd), a_imu)}
        parts["h"] = np.hypot(parts["n"], parts["e"])
        parts["v"] = np.abs(parts["d"])
        parts["mag"] = np.sqrt(parts["n"] ** 2 + parts["e"] ** 2 + parts["d"] ** 2)
        parts["size"] = np.maximum(_size(*(sm(_deriv(g, v)) for v in (vn, ve, vd))), G)      # gravity is always felt
        parts["timing"] = _timing(g, [sm(a) for a in a_imu])
        return g, parts
    gx, gy, gz = (_on(g, s) * (np.pi / 180 if p.get("gyroUnit") == "deg" else 1.0) for s in signals[att_n:])
    dr, dp, dy = (sm(_deriv(g, a)) for a in (roll, pitch, yaw))
    pb = dr - dy * np.sin(pitch)
    qb = dp * np.cos(roll) + dy * np.cos(pitch) * np.sin(roll)
    rb = -dp * np.sin(roll) + dy * np.cos(pitch) * np.cos(roll)
    parts = {k: np.degrees(b - sm(w)) for k, b, w in zip(("p", "q", "r"), (pb, qb, rb), (gx, gy, gz))}
    parts["mag"] = np.sqrt(parts["p"] ** 2 + parts["q"] ** 2 + parts["r"] ** 2)
    parts["size"] = np.degrees(np.fmax(_size(pb, qb, rb), _size(*(sm(w) for w in (gx, gy, gz)))))
    parts["timing"] = np.degrees(_timing(g, [sm(w) for w in (gx, gy, gz)]))
    return g, parts


def stretches(t: np.ndarray, y: np.ndarray, thr: float, min_s: float = 1.0, gap_s: float = 0.5) -> List[Dict]:
    """Where |y| stays over thr for min_s or more (gaps under gap_s joined): t0, t1, the peak and its time."""
    bad = np.isfinite(y) & (np.abs(y) > thr)
    d = np.diff(np.r_[False, bad, False].astype(np.int8))
    runs = list(zip(np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist()))
    joined: List[List[int]] = []
    for a, b in runs:
        if joined and t[a] - t[joined[-1][1] - 1] <= gap_s:
            joined[-1][1] = b
        else:
            joined.append([a, b])
    out = []
    for a, b in joined:
        if t[b - 1] - t[a] < min_s:
            continue
        seg = np.abs(y[a:b])
        i = int(np.nanargmax(seg))
        out.append({"t0": float(t[a]), "t1": float(t[b - 1]), "peak": float(seg[i]), "tPeak": float(t[a + i])})
    return out


STEADY = 0.75


def own_limit(m: np.ndarray, size: np.ndarray, floor: float) -> float:
    """What counts as a disagreement in THIS recording: beyond the residual's own usual level - its middle and seven times
    its usual spread, as every gap of a recording is found (svcore/gaps.episodes) - and never under `floor`, the check's
    noise at rest. Two sides that never agree (an axis swapped, a wrong unit) have a usual level that is itself the
    disagreement: when the residual's middle is nearly as large as what is compared (`size`, the larger of the two sides: STEADY of its 95th percentile -
    two independent noises come to 0.55 of it), half of that middle is the limit instead."""
    ok = m[np.isfinite(m)]
    if not len(ok):
        return floor
    mid = float(np.median(ok))
    spread = 1.4826 * float(np.median(np.abs(ok - mid)))
    s = size[np.isfinite(size)]
    if len(s) and mid > STEADY * float(np.percentile(s, 95)):
        return max(floor, 0.5 * mid)
    return max(mid + 7.0 * spread, floor)


def check(check_id: str, signals: Sequence[Series], params: Optional[Dict] = None, thr: Optional[float] = None,
          min_s: Optional[float] = None) -> Dict:
    """One check's summary: rms / p95 / max of the residual's magnitude, its threshold and the stretches over it."""
    g, parts = residual(check_id, signals, params)
    m = parts["mag"]
    ok = m[np.isfinite(m)]
    if len(g) > 2:                                           # at its two ends the smoothing has half its samples: nothing is judged there
        edge = float((params or {}).get("smooth_s", 1.0)) / 2
        m = np.where((g < g[0] + edge) | (g > g[-1] - edge), np.nan, m)
    own = thr is None or float(thr) == THRESHOLDS[check_id]
    judged = np.maximum(m - parts["timing"], 0.0) if own else m
    th = own_limit(m, parts["size"], 1e-6) if own else float(thr)               # type: ignore[arg-type]
    spans = stretches(g, judged, th, MIN_S[check_id] if min_s is None else min_s)
    size = parts["size"][np.isfinite(parts["size"])]
    return {"check": check_id, "unit": {"posvel": "m/s", "velimu": "m/s²", "gyroatt": "deg/s"}[check_id], "threshold": th, "own": not own,
            "rms": float(np.sqrt(np.mean(ok ** 2))) if len(ok) else None, "p95": float(np.percentile(ok, 95)) if len(ok) else None,
            "max": float(ok.max()) if len(ok) else None, "spans": spans,
            # as large as half of what is compared: the two contradict each other, not only differ more than usual
            "contradicts": bool(spans and len(size) and max(q["peak"] for q in spans) > 0.5 * float(np.percentile(size, 95)))}
