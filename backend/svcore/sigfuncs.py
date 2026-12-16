"""
ANC C2 (owner, 2026-12-16): the signal functions a formula offers beyond the basic maths - windows in SECONDS,
states with hysteresis, rate limits, crossings, envelopes, trends. Pure numpy (scipy only for the Hilbert envelope).

Shared rules, as the existing smooth_s() / lowpass(): a window is centred on each sample and counted in seconds of the
signal's own time (the same at any sample rate); it never reaches across a gap in the data (a step over 10x the usual
one splits the record); a missing (NaN) sample is left out of its neighbours' windows and stays missing itself.
"""
from typing import Iterator, Tuple

import numpy as np


def _f(x, t: np.ndarray) -> np.ndarray:
    return np.array(np.broadcast_to(np.asarray(x, dtype=np.float64), t.shape), dtype=np.float64)


def stretches(t: np.ndarray) -> Iterator[Tuple[int, int]]:
    """(start, end) index pairs of the record's stretches - split where a step is over 10x the usual (median) one,
    as svcore/analysis.time_moving_average."""
    n = len(t)
    if n == 0:
        return
    d = np.diff(t)
    pos = d[d > 0]
    step = float(np.median(pos)) if len(pos) else 0.0
    cuts = np.flatnonzero(d > 10 * step) + 1 if step > 0 else np.array([], dtype=int)
    yield from zip(np.r_[0, cuts].tolist(), np.r_[cuts, n].tolist())


def _bounds(ts: np.ndarray, half: float) -> Tuple[np.ndarray, np.ndarray]:
    """Each sample's window [lo, hi) of indices within +-half seconds (samples exactly at the edge count)."""
    d = np.diff(ts)
    pos = d[d > 0]
    eps = 1e-6 * (float(np.median(pos)) if len(pos) else 0.0)
    return np.searchsorted(ts, ts - half - eps, "left"), np.searchsorted(ts, ts + half + eps, "right")


def _check_window(name: str, seconds) -> float:
    s = float(np.asarray(seconds, dtype=np.float64).ravel()[0]) if np.size(seconds) else 0.0
    if not np.isfinite(s) or s <= 0:
        raise ValueError(f"{name}(): the window must be above 0 s.")
    return s


def moving(t: np.ndarray, x, seconds, how: str) -> np.ndarray:
    """movmin / movmax / movstd over a centred window of `seconds`. min / max: an exact range query per sample (a
    doubling table built level by level, so memory stays O(n)); std: the population standard deviation (ddof 0) of
    the window's valid samples, from running sums about the stretch's mean (no precision lost on big values)."""
    win = _check_window(f"mov{how}", seconds)
    t = np.asarray(t, dtype=np.float64)
    y = _f(x, t)
    out = np.full(len(y), np.nan)
    for a, b in stretches(t):
        ts, ys = t[a:b], y[a:b]
        ok = np.isfinite(ys)
        if not ok.any():
            continue
        lo, hi = _bounds(ts, win / 2)
        if how == "std":
            base = float(np.mean(ys[ok]))
            v = np.where(ok, ys - base, 0.0)
            s1, s2, cn = (np.r_[0.0, np.cumsum(v)], np.r_[0.0, np.cumsum(v * v)], np.r_[0, np.cumsum(ok)])
            cnt = cn[hi] - cn[lo]
            with np.errstate(invalid="ignore", divide="ignore"):
                m = (s1[hi] - s1[lo]) / cnt
                var = np.maximum((s2[hi] - s2[lo]) / cnt - m * m, 0.0)
            out[a:b] = np.where(ok & (cnt > 0), np.sqrt(var), np.nan)
            continue
        fill = np.inf if how == "min" else -np.inf
        pick = np.fmin if how == "min" else np.fmax
        cur = np.where(ok, ys, fill)
        length = hi - lo                                     # >= 1: a sample is in its own window
        level = np.floor(np.log2(length)).astype(int)
        res = np.empty(len(ys))
        k = 0
        while True:
            sel = level == k
            if sel.any():
                w = 1 << k
                res[sel] = pick(cur[lo[sel]], cur[hi[sel] - w])
            if not (level > k).any():
                break
            w = 1 << k
            cur = pick(cur[:-w], cur[w:])                   # cur[j] = the extreme of [j, j + 2^(k+1))
            k += 1
        out[a:b] = np.where(ok & np.isfinite(res), res, np.nan)
    return out


def zero_crossings(t: np.ndarray, x, seconds) -> np.ndarray:
    """Zero crossings per second in a centred window of `seconds`: a crossing is a change of sign between two valid
    samples (a sample at exactly 0 carries the sign before it), counted at the sample where the new sign starts, and
    divided by the window's time inside the stretch (shorter at the record's ends)."""
    win = _check_window("zcr", seconds)
    t = np.asarray(t, dtype=np.float64)
    y = _f(x, t)
    out = np.full(len(y), np.nan)
    for a, b in stretches(t):
        ts, ys = t[a:b], y[a:b]
        idx = np.flatnonzero(np.isfinite(ys) & (ys != 0))
        hits = np.zeros(len(ys))
        if len(idx) > 1:
            s = np.sign(ys[idx])
            hits[idx[np.flatnonzero(s[1:] != s[:-1]) + 1]] = 1.0
        lo, hi = _bounds(ts, win / 2)
        cs = np.r_[0.0, np.cumsum(hits)]
        dur = np.minimum(ts + win / 2, ts[-1]) - np.maximum(ts - win / 2, ts[0])
        with np.errstate(invalid="ignore", divide="ignore"):
            r = (cs[hi] - cs[lo]) / dur
        out[a:b] = np.where(np.isfinite(ys) & (dur > 0), r, np.nan)
    return out


def hysteresis(x, lo, hi) -> np.ndarray:
    """A 0 / 1 state with hysteresis: 1 from where x rises above `hi`, 0 again from where it falls below `lo`; it
    starts at 0 (unless x starts above hi). Missing where x is missing (the state is kept across it)."""
    y = np.asarray(x, dtype=np.float64)
    lo_a = np.broadcast_to(np.asarray(lo, dtype=np.float64), y.shape)
    hi_a = np.broadcast_to(np.asarray(hi, dtype=np.float64), y.shape)
    if np.any(lo_a > hi_a):
        raise ValueError("hyst(): the low threshold must not be above the high one.")
    ev = np.where(y > hi_a, 1.0, np.where(y < lo_a, 0.0, np.nan))
    have = np.isfinite(ev)
    last = np.maximum.accumulate(np.where(have, np.arange(len(ev)), -1)) if len(ev) else np.array([], dtype=int)
    state = np.where(last >= 0, ev[np.maximum(last, 0)], 0.0)
    return np.where(np.isfinite(y), state, np.nan)


def rate_limit(t: np.ndarray, x, rate) -> np.ndarray:
    """x followed at no more than `rate` units per second (a slew-rate limiter), from its first valid sample. A missing
    sample stays missing; the output carries on from its last value."""
    r = float(np.asarray(rate, dtype=np.float64).ravel()[0]) if np.size(rate) else 0.0
    if not np.isfinite(r) or r <= 0:
        raise ValueError("ratelimit(): the rate must be above 0 (units per second).")
    t = np.asarray(t, dtype=np.float64)
    y = _f(x, t)
    out = np.full(len(y), np.nan)
    tl, yl = t.tolist(), y.tolist()
    prev = None
    tp = 0.0
    for i, v in enumerate(yl):
        if v != v:                                            # NaN
            continue
        if prev is None:
            prev = v
        else:
            lim = r * max(tl[i] - tp, 0.0)
            prev = prev + min(max(v - prev, -lim), lim)
        tp = tl[i]
        out[i] = prev
    return out


def dead_band(x, w) -> np.ndarray:
    """0 inside +-w, and x moved towards 0 by w outside it (continuous at the edges: deadband(5, 2) = 3)."""
    y = np.asarray(x, dtype=np.float64)
    wa = np.asarray(w, dtype=np.float64)
    if np.any(wa < 0):
        raise ValueError("deadband(): the half-width must not be negative.")
    return np.where(np.abs(y) <= wa, 0.0, y - np.sign(y) * wa)


def shift(t: np.ndarray, x, seconds) -> np.ndarray:
    """x moved LATER by `seconds` (a negative value: earlier): shift(x, 0.2) at time t is x at t - 0.2 s, read between
    its samples; missing where that time is outside the record."""
    s = float(np.asarray(seconds, dtype=np.float64).ravel()[0]) if np.size(seconds) else 0.0
    t = np.asarray(t, dtype=np.float64)
    y = _f(x, t)
    if len(t) < 2:
        return y
    return np.interp(t - s, t, y, left=np.nan, right=np.nan)


def unwrap(x, period=360.0) -> np.ndarray:
    """An angle made continuous: the jumps of more than half a period (359 -> 1) removed. Period 360 (degrees) by
    default, 2*pi for radians; missing samples are skipped over."""
    p = float(np.asarray(period, dtype=np.float64).ravel()[0]) if np.size(period) else 0.0
    if not np.isfinite(p) or p <= 0:
        raise ValueError("unwrap(): the period must be above 0 (360 for degrees, 2*pi for radians).")
    y = np.array(np.asarray(x, dtype=np.float64), dtype=np.float64, ndmin=1)
    ok = np.isfinite(y)
    if ok.sum() > 1:
        y[ok] = np.unwrap(y[ok], period=p)
    return y


def demean(x) -> np.ndarray:
    y = np.asarray(x, dtype=np.float64)
    ok = np.isfinite(y)
    return y - float(np.mean(y[ok])) if ok.any() else y.copy()


def detrend(t: np.ndarray, x) -> np.ndarray:
    """x minus its straight-line fit against time (least squares on the valid samples)."""
    t = np.asarray(t, dtype=np.float64)
    y = _f(x, t)
    ok = np.isfinite(y) & np.isfinite(t)
    if ok.sum() < 2:
        return y - (float(np.mean(y[ok])) if ok.any() else 0.0)
    tc = t - float(np.mean(t[ok]))
    slope, icpt = np.polyfit(tc[ok], y[ok], 1)
    return y - (slope * tc + icpt)


def envelope(t: np.ndarray, x) -> np.ndarray:
    """The magnitude of the analytic signal (Hilbert transform): the envelope of an oscillation around 0 (demean(x)
    first if it is not). Missing samples are bridged for the transform and missing again in the result."""
    from scipy.signal import hilbert
    t = np.asarray(t, dtype=np.float64)
    y = _f(x, t)
    ok = np.isfinite(y)
    if ok.sum() < 2:
        return np.full(len(y), np.nan)
    filled = np.interp(t, t[ok], y[ok]) if not ok.all() else y
    return np.where(ok, np.abs(hilbert(filled)), np.nan)
