"""GN6: units, frames, wrapping and time bases across the chain - pure functions on two signals that carry the same
quantity at two stages (a loop's command and its measured value; the truth's, a sensor's, the navigation's, a loop's
roll...). What one writes the other should read: the same unit (not 57.3, 100, 3.6... times it), the same sense (not
up against down - NED against ENU), the same origin (height above home against above sea level), the same wrapping
(±180 against 0-360), the same clock (seconds against milliseconds), and how far behind the later stage is."""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

# (factor b / a, what it means) - checked within 4 % (3.28 and 3.6 stay apart)
FACTORS: Tuple[Tuple[float, str], ...] = (
    (180 / math.pi, "rad → deg"), (math.pi / 180, "deg → rad"), (100.0, "× 100 (a fraction → %, m → cm)"),
    (0.01, "÷ 100 (% → a fraction, cm → m)"), (3.6, "m/s → km/h"), (1 / 3.6, "km/h → m/s"), (3.28084, "m → ft"),
    (0.3048, "ft → m"), (1.943844, "m/s → kn"), (0.514444, "kn → m/s"), (9.80665, "g → m/s²"), (1 / 9.80665, "m/s² → g"),
    (1000.0, "× 1000 (km → m, s → ms)"), (0.001, "÷ 1000 (m → km, ms → s)"))


def factor_of(k: Optional[float], tol: float = 0.04) -> Optional[Tuple[float, str]]:
    """a fitted scale that is a unit's factor (its sign apart): (factor, words)"""
    if k is None or not math.isfinite(k) or k == 0:
        return None
    for f, w in FACTORS:
        if abs(abs(k) / f - 1) < tol:
            return f, w
    return None


def wrap_range(y: np.ndarray) -> Optional[str]:
    """how an angle is written: "0-360", "±180", "0-2π", "±π" - None when it never comes near either end"""
    y = y[np.isfinite(y)]
    if len(y) < 3:
        return None
    lo, hi = float(np.min(y)), float(np.max(y))
    deg = max(abs(lo), abs(hi)) > 6.4
    if deg:
        return "0-360" if lo >= -1 and hi > 185 else "±180" if lo < -5 else None
    return "0-2π" if lo >= -0.02 and hi > 3.25 else "±π" if lo < -0.09 else None


def _unwrap(y: np.ndarray) -> np.ndarray:
    deg = float(np.nanmax(np.abs(y))) > 6.4 if np.isfinite(y).any() else True
    return np.unwrap(y, period=360.0 if deg else 2 * math.pi)


def _lag(t: np.ndarray, a: np.ndarray, b: np.ndarray, most: float) -> float:
    """how far b is behind a (s): the cross-correlation of their changes on a uniform grid, within ±most"""
    if len(t) < 20:
        return 0.0
    dt = float(np.median(np.diff(t)))
    if dt <= 0:
        return 0.0
    g = np.arange(t[0], t[-1], dt)
    da, db = np.diff(np.interp(g, t, a)), np.diff(np.interp(g, t, b))
    if np.std(da) == 0 or np.std(db) == 0:
        return 0.0
    n = min(int(most / dt), len(da) // 3)
    best, at = -2.0, 0
    for k in range(-n, n + 1):
        x, y = (da[: len(da) - k], db[k:]) if k >= 0 else (da[-k:], db[: len(db) + k])
        if len(x) < 10 or np.std(x) == 0 or np.std(y) == 0:
            continue
        c = abs(float(np.corrcoef(x, y)[0, 1]))      # a reversed sense is still the same timing
        if c > best:
            best, at = c, k
    return at * dt


def compare(ta: np.ndarray, a: np.ndarray, tb: np.ndarray, b: np.ndarray, wraps: bool = False, height: bool = False,
            offset_lim: float = 10.0, most_lag: float = 2.0) -> Dict[str, Any]:
    """two signals of one quantity: {timeBase, wrap, factor, sign, offset, lag, scale, bias, r2} - each finding None when
    it is not there. The fit b = k·a + c runs after the wrapping is undone and the delay taken out; it judges only when
    it explains the pair (R² ≥ 0.9) and a moves."""
    ta, a, tb, b = (np.asarray(x, float) for x in (ta, a, tb, b))
    out: Dict[str, Any] = {"timeBase": None, "wrap": None, "factor": None, "sign": False, "offset": None, "lag": 0.0,
                           "scale": None, "bias": None, "r2": None}
    sa, sb = (float(x[-1] - x[0]) if len(x) > 1 else 0.0 for x in (ta, tb))
    if sa > 0 and sb > 0:
        f = factor_of(sb / sa, 0.1)
        if f and f[0] in (1000.0, 0.001):                # one clock in seconds, the other in milliseconds
            out["timeBase"] = sb / sa
            return out
    lo, hi = max(ta[0], tb[0]), min(ta[-1], tb[-1])
    k = (ta >= lo) & (ta <= hi) & np.isfinite(a)
    if hi <= lo or k.sum() < 20:
        return out
    t = ta[k]
    x = a[k]
    okb = np.isfinite(b)
    y = np.interp(t, tb[okb], b[okb])
    if wraps:
        ra, rb = wrap_range(x), wrap_range(y)
        if ra and rb and {ra, rb} in ({"0-360", "±180"}, {"0-2π", "±π"}):
            out["wrap"] = (ra, rb)
        x, y = _unwrap(x), _unwrap(y)
    lag = _lag(t, x, y, most_lag)
    out["lag"] = lag
    if lag:
        y = np.interp(t + lag, t, y)                     # b moved back by its delay
    if np.std(x) < 1e-9:
        return out
    X = np.column_stack([x, np.ones(len(x))])
    (kk, c), *_ = np.linalg.lstsq(X, y, rcond=None)
    ss = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - float(np.sum((y - X @ np.array([kk, c])) ** 2)) / ss if ss > 0 else 0.0
    out.update(scale=float(kk), bias=float(c), r2=r2)
    if r2 < 0.9:
        return out
    if wraps and abs(kk - 1) < 0.1:                      # an angle a whole turn apart is the same angle
        c = float((c + 180) % 360 - 180) if abs(c) > 6.4 else float((c + math.pi) % (2 * math.pi) - math.pi)
        out["bias"] = c
    fa = factor_of(kk)
    if fa:
        out["factor"] = fa
        out["sign"] = kk < 0
    elif abs(kk + 1) < 0.1:
        out["sign"] = True
    elif height and abs(kk - 1) < 0.1 and abs(c) > offset_lim:
        out["offset"] = float(c)
    return out


def swapped(an: np.ndarray, ae: np.ndarray, bn: np.ndarray, be: np.ndarray) -> bool:
    """north and east exchanged between two frames (ENU against NED written as n, e): each of b's matches a's other axis
    clearly better than its own (sampled alike)"""
    def r(p, q):
        ok = np.isfinite(p) & np.isfinite(q)
        if ok.sum() < 20 or np.std(p[ok]) == 0 or np.std(q[ok]) == 0:
            return 0.0
        return abs(float(np.corrcoef(p[ok], q[ok])[0, 1]))
    own, cross = r(an, bn) + r(ae, be), r(an, be) + r(ae, bn)
    return cross > 1.6 and cross > own + 0.5


def findings(c: Dict[str, Any], lag_lim: float) -> List[Tuple[str, Dict[str, Any]]]:
    """the comparison as (code, values) findings, in the order an engineer fixes them"""
    out: List[Tuple[str, Dict[str, Any]]] = []
    if c.get("timeBase"):
        out.append(("timeBase", {"r": c["timeBase"]}))
        return out
    if c.get("wrap"):
        out.append(("wrapMix", {"ra": c["wrap"][0], "rb": c["wrap"][1]}))
    if c.get("factor"):
        out.append(("unitPair", {"f": c["factor"][0], "w": c["factor"][1], "k": c["scale"]}))
    if c.get("sign"):
        out.append(("frameSign", {"k": c["scale"]}))
    if c.get("offset") is not None:
        out.append(("heightRef", {"v": c["offset"]}))
    if c.get("lag") and abs(c["lag"]) > lag_lim:
        out.append(("stageLag", {"v": c["lag"]}))
    return out
