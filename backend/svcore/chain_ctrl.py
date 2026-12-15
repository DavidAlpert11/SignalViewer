"""GN4 (owner, 2026-12-15): control per mode - pure numbers on every sample, no app imports.

The control modes are found from the data: per mode segment, which control loops are in control (GN3's segment ×
loop table) and what they drive - an attitude loop through a rate loop to the surfaces, a rate loop alone, the
throttle held by an altitude or a speed loop (both: an energy controller), or nothing in control while the surfaces
move (direct). A controller's own terms when the recording has them (a PID's P, I, D and feed-forward): each one's
share of the output, the integrator winding up (large, and pinned at a stop while the output sits at its own),
and reset at a mode change. The coupling of two channels that should be independent - the throttle against the pitch."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

Series = Tuple[np.ndarray, np.ndarray]


def _f(x) -> np.ndarray:
    return np.asarray(x, dtype=np.float64)


def control_mode(kinds: Sequence[str], actuators_moving: bool) -> str:
    """a segment's control mode from the kinds in control (outer guidance kinds included): attitude, rate, throttle by
    altitude / speed / both (energy), direct (nothing in control, the surfaces moving), none"""
    k = set(kinds)
    parts = []
    if "attitude" in k:
        parts.append("attitude → rate → actuators" if "rate" in k else "attitude → actuators")
    elif "rate" in k:
        parts.append("rate → actuators")
    if "throttle" in k or (("altitude" in k or "climb" in k) and "speed" in k):
        holds = ("energy" if (("altitude" in k or "climb" in k) and "speed" in k) else
                 "altitude" if ("altitude" in k or "climb" in k) else "speed" if "speed" in k else "")
        parts.append(f"{holds} → throttle" if holds else "throttle")
    if not parts:
        return "direct" if actuators_moving else "none"
    return " + ".join(parts)


def pid_terms(t: np.ndarray, terms: Dict[str, np.ndarray], min_s: float = 1.0) -> Dict[str, Any]:
    """a controller's terms on one clock: each one's share of the output (median |term| / median |sum|), the sum's
    time at a stop, and the integrator winding up - stretches of `min_s` s or longer where the I term carries 80 % of
    the output or more while the output sits at its own stop (it keeps the output there after the error is gone)"""
    keys = [k for k in ("p", "i", "d", "ff") if k in terms]
    if not keys:
        return {}
    tot = np.sum([np.nan_to_num(terms[k]) for k in keys], axis=0)
    big = float(np.nanmedian(np.abs(tot))) or 1e-12
    share = {k: float(np.nanmedian(np.abs(terms[k]))) / big for k in keys}
    out: Dict[str, Any] = {"share": share, "windup": [], "atStop": 0.0}
    span = float(t[-1] - t[0]) if len(t) > 1 else 0.0
    if span <= 0 or float(np.ptp(tot)) == 0:
        return out
    hi, lo = float(np.nanmax(tot)), float(np.nanmin(tot))
    at_stop = (np.abs(tot - hi) <= 1e-3 * float(np.ptp(tot))) | (np.abs(tot - lo) <= 1e-3 * float(np.ptp(tot)))
    out["atStop"] = float(np.mean(at_stop))
    if "i" in terms:
        bad = at_stop & (np.abs(np.nan_to_num(terms["i"])) >= 0.8 * np.abs(tot)) & (np.abs(tot) > 0)
        i = 0
        while i < len(t):
            if not bad[i]:
                i += 1
                continue
            j = i
            while j + 1 < len(t) and bad[j + 1]:
                j += 1
            if t[j] - t[i] >= min_s:
                out["windup"].append({"t0": float(t[i]), "t1": float(t[j])})
            i = j + 1
    return out


def integrator_resets(t: np.ndarray, i_term: np.ndarray, changes: Sequence[float], window: float = 0.5) -> List[Dict[str, Any]]:
    """at each mode change: the integrator just before and just after; a reset when it was carrying something (over 5 %
    of its largest) and falls to a tenth of that within `window` s"""
    out: List[Dict[str, Any]] = []
    ok = np.isfinite(i_term)
    t, y = t[ok], i_term[ok]
    if not len(t):
        return out
    top = float(np.max(np.abs(y))) or 1.0
    for tq in changes:
        b = np.flatnonzero(t < tq)
        a = np.flatnonzero((t >= tq) & (t <= tq + window))
        if not len(b) or not len(a):
            continue
        before = float(y[b[-1]])
        after = float(y[a[np.argmin(np.abs(y[a]))]])
        out.append({"t": float(tq), "before": before, "after": after,
                    "reset": abs(before) > 0.05 * top and abs(after) <= 0.1 * abs(before)})
    return out


def coupling(a: Series, b: Series, dt: float = 0.1) -> Optional[Dict[str, float]]:
    """how two channels move together: the correlation of their changes on a common clock (-1 … 1) and the lag that
    makes it largest (0 - 2 s)"""
    t0 = max(float(_f(a[0])[0]), float(_f(b[0])[0]))
    t1 = min(float(_f(a[0])[-1]), float(_f(b[0])[-1]))
    if t1 - t0 < 10 * dt:
        return None
    t = np.arange(t0, t1, dt)
    x = np.diff(np.interp(t, _f(a[0]), _f(a[1])))
    y = np.diff(np.interp(t, _f(b[0]), _f(b[1])))
    if np.std(x) == 0 or np.std(y) == 0:
        return None
    best = (0.0, 0.0)
    for k in range(0, int(2.0 / dt) + 1):
        xx, yy = (x[: len(x) - k], y[k:]) if k else (x, y)
        if len(xx) < 10 or np.std(xx) == 0 or np.std(yy) == 0:
            continue
        r = float(np.corrcoef(xx, yy)[0, 1])
        if abs(r) > abs(best[0]):
            best = (r, k * dt)
    return {"r": best[0], "lag": best[1]}
