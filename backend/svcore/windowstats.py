"""
F2 - statistics of the visible window: min, mean, max (and the samples counted) of each signal over the
time range on screen, fast enough to follow every pan and zoom (shown in the legend on demand).

A signal is summarised once in blocks (min / max / sum / finite count per BLOCK samples, cached with
the arrays); a window then costs its whole blocks plus at most two partial blocks read directly - so a
20-million-sample signal answers in well under a millisecond after the first time, and exactly (the same
numbers as numpy on the window's samples, NaN skipped).

R48-I1: the mean is a TIME mean, the one answer of the app: on uneven sampling (bursts, gaps, on-change
logging) each sample counts for the time it stands for, weighed on the whole signal (ops.time_weights,
NaN samples' time to their neighbours) and then summed over the window - exactly
ops.compute_signal_stats(t, y, mask=<the window>)["mean"], the Inspector's and the Runs matrix's mean. Evenly
sampled signals (time_weights None) keep the plain mean of the samples. The weighted sums are kept per block
too, so a pan or zoom still costs its whole blocks plus two partial blocks.
"""

from typing import Any, Dict, Optional, Tuple

import numpy as np

from svcore.memcache import CACHE as MEMCACHE
from svcore.ops import time_weights

BLOCK = 4096


def _blocks(y: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Per block of BLOCK samples: (min, max, sum, finite count); an all-NaN block has min +inf / max -inf."""
    n = len(y)
    k = n // BLOCK
    a = np.asarray(y[: k * BLOCK], dtype=np.float64).reshape(k, BLOCK)
    f = np.isfinite(a)
    lo = np.where(f, a, np.inf).min(axis=1)
    hi = np.where(f, a, -np.inf).max(axis=1)
    s = np.where(f, a, 0.0).sum(axis=1)
    c = f.sum(axis=1).astype(np.int64)
    return lo, hi, s, c


def _summary(t: np.ndarray, y: np.ndarray):
    key = ("winblocks", id(t), id(y), len(y))
    return MEMCACHE.get_or_compute(key, "stats", lambda: _blocks(y), owners=(t, y))


def _weighted(t: np.ndarray, y: np.ndarray) -> Tuple[Optional[np.ndarray], np.ndarray, np.ndarray]:
    """(w, sum of w*y per block, sum of w per block) with w the time each sample stands for, as
    compute_signal_stats weighs the whole signal (0 for NaN samples); w None when the sampling is even."""
    def make():
        a = np.asarray(y, dtype=np.float64)
        f = np.isfinite(a)
        wf, _ = time_weights(np.asarray(t, dtype=np.float64)[f])
        if wf is None:
            return None, np.empty(0), np.empty(0)
        w = np.zeros(len(a))
        w[f] = wf
        k = len(a) // BLOCK
        wy = (w[: k * BLOCK] * np.where(f, a, 0.0)[: k * BLOCK]).reshape(k, BLOCK).sum(axis=1)
        return w, wy, w[: k * BLOCK].reshape(k, BLOCK).sum(axis=1)
    return MEMCACHE.get_or_compute(("winweights", id(t), id(y), len(y)), "stats", make, owners=(t, y))


def _wsum(y: np.ndarray, w: np.ndarray, i0: int, i1: int) -> Tuple[float, float]:
    a = np.asarray(y[i0:i1], dtype=np.float64)
    ww = w[i0:i1]
    return float(np.dot(ww, np.where(np.isfinite(a), a, 0.0))), float(ww.sum())


def _direct(seg: np.ndarray) -> Tuple[float, float, float, int]:
    seg = np.asarray(seg, dtype=np.float64)
    f = seg[np.isfinite(seg)]
    if not len(f):
        return np.inf, -np.inf, 0.0, 0
    return float(f.min()), float(f.max()), float(f.sum()), int(len(f))


def window_stats(t: np.ndarray, y: np.ndarray, t0: Optional[float], t1: Optional[float]) -> Dict[str, Any]:
    """{n, min, max, mean, t0, t1} of the samples with t0 <= t <= t1 (sorted t); {} when none is finite."""
    n = len(y)
    i0 = 0 if t0 is None else int(np.searchsorted(t, t0, side="left"))
    i1 = n if t1 is None else int(np.searchsorted(t, t1, side="right"))
    if i1 <= i0:
        return {}
    b0, b1 = -(-i0 // BLOCK), i1 // BLOCK          # whole blocks inside [i0, i1)
    if b1 - b0 < 2:                               # a small window: read it
        lo, hi, s, c = _direct(y[i0:i1])
    else:
        blo, bhi, bs, bc = _summary(t, y)
        parts = [_direct(y[i0:b0 * BLOCK]), _direct(y[b1 * BLOCK:i1]),
                 (float(blo[b0:b1].min()), float(bhi[b0:b1].max()), float(bs[b0:b1].sum()), int(bc[b0:b1].sum()))]
        lo = min(p[0] for p in parts)
        hi = max(p[1] for p in parts)
        s = sum(p[2] for p in parts)
        c = sum(p[3] for p in parts)
    if c == 0:
        return {}
    mean = float(s / c)
    w, bwy, bw = _weighted(t, y)
    if w is not None:
        if b1 - b0 < 2:
            wy, sw = _wsum(y, w, i0, i1)
        else:
            p0, p1 = _wsum(y, w, i0, b0 * BLOCK), _wsum(y, w, b1 * BLOCK, i1)
            wy = p0[0] + p1[0] + float(bwy[b0:b1].sum())
            sw = p0[1] + p1[1] + float(bw[b0:b1].sum())
        if sw > 0:                                # repeated stamps only: no time to weigh by - the plain mean
            mean = wy / sw
    return {"n": int(c), "min": float(lo), "max": float(hi), "mean": mean,
            "t0": float(t[i0]), "t1": float(t[i1 - 1])}


# ----------------------------------------------------------------------------- D14: *at a glance* numbers
GLANCE_STATS = ("min", "max", "mean", "first", "final", "range")


def glance_value(t: np.ndarray, y: np.ndarray, stat: str) -> Optional[Dict[str, Any]]:
    """One number of a whole run for the *run at a glance* strip: {value, t} (t: where it is reached, for
    min / max / first / final; None for mean / range). NaN samples are skipped; None when no sample is
    finite. `mean` is the time mean of the whole run - the Runs matrix's (summary.take), weighted by time on uneven
sampling, as the window statistics."""
    if stat not in GLANCE_STATS:
        raise ValueError(f"Unknown statistic {stat!r} - use one of {', '.join(GLANCE_STATS)}.")
    if stat in ("first", "final"):
        f = np.flatnonzero(np.isfinite(np.asarray(y, dtype=np.float64)))
        if not len(f):
            return None
        i = int(f[0] if stat == "first" else f[-1])
        return {"value": float(y[i]), "t": float(t[i])}
    if stat == "mean":
        from svcore.summary import take
        m = take(t, y, "mean")
        return None if m is None else {"value": m, "t": None}
    s = window_stats(t, y, None, None)
    if not s:
        return None
    if stat == "range":
        return {"value": s["max"] - s["min"], "t": None}
    a = np.asarray(y, dtype=np.float64)
    a = np.where(np.isfinite(a), a, np.nan)            # AUTO-6: as the value (finite samples) - not an inf's time
    i = int(np.nanargmax(a) if stat == "max" else np.nanargmin(a))
    return {"value": s[stat], "t": float(t[i])}
