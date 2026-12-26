"""GN3 (owner, 2026-12-15): guidance per mode and its command chain - pure numbers on every sample, no app imports.

The guidance method is found from the data, never from a list of autopilot modes: per mode segment, which command
kinds are in control there (a command recorded, and its response following it - the per-mode judgement of
rp.poor_tracking), and the chain they make from the outermost (a path, a course, an altitude, a speed) through an
acceleration or a climb to the attitude, the rate and the surfaces or the throttle. Per mode change: what entered and
left the chain, each command's jump across the change, how long its loop took to settle, whether it started inside its
band, and chattering (the mode changing back and forth). The acceleration loop in every segment: the command against
the acceleration achieved - the truth's specific force on that axis, else the IMU's. Each command against its own
limit (the time it sat at its largest or smallest value). A moving target: range, closing speed, line-of-sight rate,
miss distance."""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.overview import turning

Series = Tuple[np.ndarray, np.ndarray]
# the order of a command chain, outermost first (chain_names.json kinds)
ORDER = ("path", "course", "altitude", "speed", "climb", "accel", "attitude", "rate", "throttle", "actuator", "other")


def _f(x) -> np.ndarray:
    return np.asarray(x, dtype=np.float64)


def segments(modes: Optional[Tuple[np.ndarray, Sequence[str]]], t0: float, t1: float) -> List[Dict[str, Any]]:
    """the mode stretches between t0 and t1: [{mode, t0, t1}] (one stretch "" when no mode is recorded)"""
    if modes is None or not len(modes[0]):
        return [{"mode": "", "t0": t0, "t1": t1}]
    t, lab = _f(modes[0]), list(modes[1])
    out: List[Dict[str, Any]] = []
    for i in range(len(t)):
        if out and out[-1]["mode"] == lab[i]:
            continue
        if out:
            out[-1]["t1"] = float(t[i])
        out.append({"mode": lab[i], "t0": float(t[i]), "t1": t1})
    out = [s for s in out if s["t1"] > t0 and s["t0"] < t1]
    if out:
        out[0]["t0"] = max(out[0]["t0"], t0)
    return out


def chain_text(kinds: Sequence[str]) -> List[str]:
    """the kinds in control, outermost first"""
    return sorted(dict.fromkeys(kinds), key=lambda k: ORDER.index(k) if k in ORDER else len(ORDER))


def recorded(sp: Series, t0: float, t1: float) -> bool:
    """a command recorded in [t0, t1]: at least half its samples there are numbers"""
    t, y = _f(sp[0]), _f(sp[1])
    m = (t >= t0) & (t <= t1)
    return bool(m.sum() >= 2 and np.isfinite(y[m]).mean() >= 0.5)


def at(s: Series, tq: float, side: int) -> Optional[float]:
    """the value just before (side -1) or just after (+1) tq"""
    t, y = _f(s[0]), _f(s[1])
    ok = np.isfinite(y)
    t, y = t[ok], y[ok]
    if not len(t):
        return None
    k = int(np.searchsorted(t, tq, side="left" if side < 0 else "right"))
    k = k - 1 if side < 0 else k
    return float(y[k]) if 0 <= k < len(t) else None


def settle(sp: Series, ms: Series, tq: float, band: float, t_end: float, hold: float = 1.0) -> Optional[float]:
    """after tq, the time until |response - command| stays within `band` for `hold` s (None: never in the segment)"""
    t, y = _f(ms[0]), _f(ms[1])
    m = (t >= tq) & (t <= t_end) & np.isfinite(y)
    if m.sum() < 3:
        return None
    tt = t[m]
    e = np.abs(y[m] - np.interp(tt, _f(sp[0]), _f(sp[1])))
    inside = e <= band
    for i in range(len(tt)):
        if not inside[i]:
            continue
        j = np.searchsorted(tt, tt[i] + hold)
        if j <= len(tt) and inside[i:j].all() and tt[min(j, len(tt) - 1)] - tt[i] >= min(hold, t_end - tt[i]) * 0.9:
            return float(tt[i] - tq)
    return None


def chatter(changes: Sequence[float], window: float = 5.0) -> List[Dict[str, Any]]:
    """mode changes that come back and forth: three or more within `window` s - [{t0, t1, n}]"""
    out: List[Dict[str, Any]] = []
    t = list(changes)
    i = 0
    while i < len(t):
        j = i
        while j + 1 < len(t) and t[j + 1] - t[i] <= window:
            j += 1
        if j - i + 1 >= 3:
            out.append({"t0": t[i], "t1": t[j], "n": j - i + 1})
            i = j + 1
        else:
            i += 1
    return out


def at_limit(t: np.ndarray, y: np.ndarray, min_s: float = 0.5) -> Dict[str, Any]:
    """the share of time a command sits flat at its own largest or smallest value (within 0.01 % of its span - a clip,
    not the crest of a wave), in runs of min_s or longer: {share, edge, value, t0}"""
    ok = np.isfinite(y)
    t, y = t[ok], y[ok]
    if len(t) < 5 or float(np.ptp(y)) == 0:
        return {"share": 0.0}
    span = float(t[-1] - t[0]) or 1.0
    # a command held between steps (a setpoint) sits on its largest value because that is its value: only a command
    # that moves from sample to sample away from its stops can be clipped at one
    edge_ = (np.abs(y - y.max()) <= 0.002 * float(np.ptp(y))) | (np.abs(y - y.min()) <= 0.002 * float(np.ptp(y)))
    free = np.flatnonzero(~edge_[:-1] & ~edge_[1:])
    if len(free) < 5 or float(np.mean(np.diff(y)[free] != 0)) < 0.5:
        return {"share": 0.0, "held": True}
    best: Dict[str, Any] = {"share": 0.0, "longest": 0.0}
    for edge, v in (("max", float(np.max(y))), ("min", float(np.min(y)))):
        on = np.abs(y - v) <= 1e-4 * float(np.ptp(y))
        tot, first, long = 0.0, None, 0.0
        i = 0
        while i < len(t):
            if not on[i]:
                i += 1
                continue
            j = i
            while j + 1 < len(t) and on[j + 1]:
                j += 1
            if t[j] - t[i] >= min_s and not turning(y, i, j + 1, v, 1e-4 * float(np.ptp(y))):
                tot += float(t[j] - t[i])
                long = max(long, float(t[j] - t[i]))
                first = first if first is not None else float(t[i])
            i = j + 1
        if tot / span > best["share"]:
            best = {"share": tot / span, "edge": edge, "value": v, "t0": first, "longest": long / span}
    return best


def accel_achieved(cmd: Series, achieved: Series, t0: float, t1: float) -> Optional[Dict[str, Any]]:
    """an acceleration command against the acceleration achieved in [t0, t1]: RMS error, mean, the delay that fits
    best (0 - 2 s), the largest error and when"""
    tc, yc = _f(cmd[0]), _f(cmd[1])
    m = (tc >= t0) & (tc <= t1) & np.isfinite(yc)
    if m.sum() < 5:
        return None
    tt, c = tc[m], yc[m]
    best = (math.inf, 0.0)
    for d in np.arange(0.0, 2.01, 0.05):
        a = np.interp(tt + d, _f(achieved[0]), _f(achieved[1]), left=np.nan, right=np.nan)
        ok = np.isfinite(a)
        if ok.sum() >= 5:
            r = float(np.sqrt(np.mean((a[ok] - c[ok]) ** 2)))
            if r < best[0]:
                best = (r, float(d))
    if not math.isfinite(best[0]):
        return None
    a = np.interp(tt + best[1], _f(achieved[0]), _f(achieved[1]))
    e = a - c
    k = int(np.nanargmax(np.abs(e)))
    return {"rms": best[0], "mean": float(np.nanmean(e)), "delay": best[1], "max": float(abs(e[k])), "tMax": float(tt[k]),
            "span": float(np.ptp(c))}


def target_geometry(t: np.ndarray, n: np.ndarray, e: np.ndarray, d: np.ndarray, tn: np.ndarray, te: np.ndarray,
                    td: np.ndarray) -> Dict[str, Any]:
    """a vehicle against a moving target on one clock (local metres): range, closing speed (the range's fall, m/s),
    line-of-sight rate (the bearing's turn, deg/s), the miss distance and when, and how far above the target it was then (`up`)"""
    rn, re_, rd = tn - n, te - e, td - d
    rng = np.sqrt(rn ** 2 + re_ ** 2 + rd ** 2)
    close = -np.gradient(rng, t)
    los = np.degrees(np.gradient(np.unwrap(np.arctan2(re_, rn)), t))
    k = int(np.nanargmin(rng))
    before = slice(0, max(k, 1))
    return {"miss": float(rng[k]), "t": float(t[k]), "up": float(rd[k]), "range0": float(rng[0]),
            "closing": float(np.nanmedian(close[before])), "losMax": float(np.nanmax(np.abs(los[before]))),
            "losMean": float(np.nanmean(np.abs(los[before])))}
