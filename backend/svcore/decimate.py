"""
Signal Viewer - Display Decimation (large-file support)
===========================================================

The browser cannot draw (or even receive) tens of millions of points per trace:
a 10M-sample signal is ~200 MB of JSON per redraw. This module reduces ONLY what
is sent to the browser. Data in memory is untouched, and cursor values,
statistics, FFT, derived signals, compare and CSV export all still use the full
resolution data.

Algorithm: min/max per bin (a.k.a. "M4-lite").
    * Every bin keeps its minimum AND maximum sample (real samples, not averages),
      in their original order, so spikes / glitches are never lost visually.
    * Viewport aware: the currently visible X range gets the full point budget,
      the parts outside it get a coarse overview (so panning never shows emptiness).
      When the user zooms in, the app re-renders with the new range, so detail
      increases until individual raw samples are drawn (lossless at deep zoom).
    * NaN gaps are preserved (a bin that is all NaN becomes a gap).
    * Memory bounded: works in blocks, never copies the full signal.

Configuration:
    SV_MAX_POINTS=<n>  points per trace sent to the browser (default 4000).
    SV_MAX_POINTS=0    disables decimation (original "lossless" behaviour).
"""

import os
from typing import Optional, Sequence, Tuple

import numpy as np

from svcore.holes import broken, holes, inside
from svcore.memcache import CACHE as MEMCACHE

MAX_POINTS_PER_TRACE = int(os.environ.get("SV_MAX_POINTS", "4000"))
_BLOCK = 1 << 22  # samples processed per block (bounded temporary memory)




def _minmax_indices(y: np.ndarray, n_out: int) -> np.ndarray:
    """Indices of the min & max sample of each bin, in ascending order."""
    n = len(y)
    if n <= n_out or n_out < 4:
        return np.arange(n)
    # ceil -> the remainder is always shorter than one bin (with floor, up to
    # n_bins-1 samples were squeezed into a single trailing bin and drawn coarse)
    b = int(np.ceil(n / max(1, n_out // 2)))   # samples per bin
    n_bins = n // b
    main = n_bins * b
    idx_parts = []
    bins_per_block = max(1, _BLOCK // b)
    for start_bin in range(0, n_bins, bins_per_block):
        stop_bin = min(n_bins, start_bin + bins_per_block)
        s0, s1 = start_bin * b, stop_bin * b
        blk = np.asarray(y[s0:s1], dtype=np.float64).reshape(stop_bin - start_bin, b)
        nan = np.isnan(blk)
        if nan.any():
            imin = np.where(nan, np.inf, blk).argmin(axis=1)
            imax = np.where(nan, -np.inf, blk).argmax(axis=1)
        else:
            imin = blk.argmin(axis=1)
            imax = blk.argmax(axis=1)
        base = s0 + np.arange(stop_bin - start_bin) * b
        lo = np.minimum(imin, imax) + base
        hi = np.maximum(imin, imax) + base
        idx_parts.append(np.column_stack([lo, hi]).ravel())
    if main < n:  # remainder -> one extra bin
        tail = np.asarray(y[main:], dtype=np.float64)
        if np.isnan(tail).all():
            t_lo = t_hi = 0
        else:
            t_lo, t_hi = int(np.nanargmin(tail)), int(np.nanargmax(tail))
        idx_parts.append(np.array(sorted({main + t_lo, main + t_hi})))
    idx = np.concatenate(idx_parts)
    # always keep the first and last sample so the trace spans the full range
    if idx[0] != 0:
        idx = np.concatenate([[0], idx])
    if idx[-1] != n - 1:
        idx = np.concatenate([idx, [n - 1]])
    # remove consecutive duplicates (min == max index)
    keep = np.ones(len(idx), dtype=bool)
    keep[1:] = idx[1:] != idx[:-1]
    return idx[keep]


# ----------------------------------------------------------------------------
# Block summaries: the index of the min and max sample of every BLOCK samples,
# computed once per array (one scan) and cached. When a display bin spans many
# blocks, its min/max come from the summaries instead of rescanning raw samples.
# The result is identical (the global min of a bin is the min of its blocks' mins).
# ----------------------------------------------------------------------------
BLOCK = 1024


def _summary(y: np.ndarray):
    # P2: in the shared memory cache, owned by y - gone when y is freed (a reloaded / closed file),
    # and an array that later gets y's address can never be handed y's summary
    key = ("summary", id(y), len(y))
    hit = MEMCACHE.get(key)
    if hit is not None:
        return hit
    nb = len(y) // BLOCK
    imin = np.empty(nb, dtype=np.int64)
    imax = np.empty(nb, dtype=np.int64)
    step = max(1, _BLOCK // BLOCK)
    for b0 in range(0, nb, step):
        b1 = min(nb, b0 + step)
        blk = np.asarray(y[b0 * BLOCK:b1 * BLOCK], dtype=np.float64).reshape(b1 - b0, BLOCK)
        nan = np.isnan(blk)
        base = np.arange(b0, b1) * BLOCK
        if nan.any():
            imin[b0:b1] = np.where(nan, np.inf, blk).argmin(axis=1) + base
            imax[b0:b1] = np.where(nan, -np.inf, blk).argmax(axis=1) + base
        else:
            imin[b0:b1] = blk.argmin(axis=1) + base
            imax[b0:b1] = blk.argmax(axis=1) + base
    vmin = np.asarray(y[imin], dtype=np.float64)
    vmax = np.asarray(y[imax], dtype=np.float64)
    out = (imin, imax, np.where(np.isnan(vmin), np.inf, vmin), np.where(np.isnan(vmax), -np.inf, vmax))
    return MEMCACHE.put(key, out, "summary", owners=(y,))


def _minmax_range(y: np.ndarray, s0: int, s1: int, n_out: int) -> np.ndarray:
    """Indices (into y) of min/max per bin for y[s0:s1]; uses block summaries for wide bins."""
    s0, s1 = max(0, int(s0)), min(len(y), int(s1))
    n = s1 - s0
    if n <= n_out or n_out < 4:
        return np.arange(s0, s1)
    nb_out = max(1, n_out // 2)                   # display bins (a min and a max each)
    # PERF-2: the summaries serve any bin of at least one block (they were used only from two blocks a bin,
    # so a signal under ~3-6 M samples was scanned whole on every full view)
    if n / nb_out < BLOCK or len(y) < 16 * BLOCK:
        return _minmax_indices(y[s0:s1], n_out) + s0
    imin, imax, vmin, vmax = _summary(y)
    b0 = -(-s0 // BLOCK)                      # first whole block
    b1 = s1 // BLOCK                          # end of whole blocks
    nbk = b1 - b0
    parts = []
    if b0 * BLOCK > s0:                       # partial head
        parts.append(_minmax_indices(y[s0:b0 * BLOCK], 4) + s0)
    if nbk > 0:
        # the whole blocks in nb_out bins of one or more blocks each (as even as whole blocks allow); a bin's
        # min / max is its blocks' min / max - the same sample a scan finds (the first one on a tie)
        ng = min(nb_out, nbk)
        edges = (np.arange(ng + 1) * nbk) // ng
        lens = np.diff(edges)
        grp = np.repeat(np.arange(ng), lens)
        def first_of(v: np.ndarray, best: np.ndarray) -> np.ndarray:
            pos = np.flatnonzero(v == best[grp])
            g = grp[pos]
            return pos[np.r_[True, g[1:] != g[:-1]]] + b0
        seg_min, seg_max = vmin[b0:b1], vmax[b0:b1]
        a_min = first_of(seg_min, np.minimum.reduceat(seg_min, edges[:-1]))
        a_max = first_of(seg_max, np.maximum.reduceat(seg_max, edges[:-1]))
        lo, hi = imin[a_min], imax[a_max]
        parts.append(np.column_stack([np.minimum(lo, hi), np.maximum(lo, hi)]).ravel())
    if b1 * BLOCK < s1:                       # partial tail
        parts.append(_minmax_indices(y[b1 * BLOCK:s1], 4) + b1 * BLOCK)
    idx = np.concatenate(parts) if parts else np.arange(s0, s1)
    keep = np.ones(len(idx), dtype=bool)
    keep[1:] = idx[1:] != idx[:-1]
    return idx[keep]


def minmax_decimate(x: np.ndarray, y: np.ndarray, n_out: int) -> Tuple[np.ndarray, np.ndarray]:
    n = len(x)
    if n <= n_out:
        return np.asarray(x), np.asarray(y)
    idx = _minmax_indices(y, n_out)
    return np.asarray(x[idx]), np.asarray(y[idx])


def _dec_range(x, y, s0, s1, n_out):
    idx = _minmax_range(y, s0, s1, n_out)
    return np.asarray(x[idx]), np.asarray(y[idx])


def view_shifted(
    x: np.ndarray,
    y: np.ndarray,
    offset: float,
    xrange: Optional[Sequence[float]] = None,
    n_out: Optional[int] = None,
    held: bool = False,
) -> Tuple[np.ndarray, np.ndarray, bool]:
    """decimate_for_view of (x + offset, y) without making x + offset (P1): the window is shifted by
    -offset and only the display points get +offset - a run's time offset costs nothing per request."""
    rng = None
    if xrange is not None and len(xrange) == 2 and xrange[0] is not None and xrange[1] is not None:
        rng = [xrange[0] - offset, xrange[1] - offset]
    xd, yd, dec = decimate_for_view(x, y, rng, n_out, held)
    if offset:
        xd = np.asarray(xd, dtype=np.float64) + offset          # (xd may be a view of x: a new array)
    return xd, yd, dec


def decimate_for_view(
    x: np.ndarray,
    y: np.ndarray,
    xrange: Optional[Sequence[float]] = None,
    n_out: Optional[int] = None,
    held: bool = False,
) -> Tuple[np.ndarray, np.ndarray, bool]:
    """
    Reduce a (sorted-x) trace for display.

    Args:
        x: monotonic non-decreasing x (time) values
        y: values
        xrange: currently visible [x0, x1] (None = full range)
        n_out: point budget for the visible range
        held: a state / text value, in force until the next one - its long steps are no holes

    Returns:
        (x_display, y_display, was_decimated)

    By design the result is NOT clipped to xrange: the visible window gets the full budget,
    and the data on each side is kept at a coarse resolution (plus one point beyond each edge),
    so the line reaches the plot edges and panning shows context at once. A window entirely
    outside the data therefore still returns the (coarse) trace - the plot clips it.

    Where the signal was not measured (svcore/holes.py) a NaN stands between its two samples: no line is drawn across.
    """
    xd, yd, dec = _for_view(x, y, xrange, n_out)
    return (xd, yd, dec) if held else (*broken(xd, yd, x, y), dec)


def _for_view(x: np.ndarray, y: np.ndarray, xrange: Optional[Sequence[float]], n_out: Optional[int]) -> Tuple[np.ndarray, np.ndarray, bool]:
    n_out = MAX_POINTS_PER_TRACE if n_out is None else n_out
    n = len(x)
    if n_out <= 0 or n <= n_out:
        return np.asarray(x), np.asarray(y), False

    if xrange is None or len(xrange) != 2 or xrange[0] is None or xrange[1] is None:
        xd, yd = _dec_range(x, y, 0, n, n_out)
        return xd, yd, True

    x0, x1 = sorted((float(xrange[0]), float(xrange[1])))
    i0 = max(0, int(np.searchsorted(x, x0, side="left")) - 1)
    i1 = min(n, int(np.searchsorted(x, x1, side="right")) + 1)
    if i1 - i0 <= 0:
        xd, yd = _dec_range(x, y, 0, n, n_out)
        return xd, yd, True

    side_budget = max(64, n_out // 8)
    parts_x, parts_y = [], []
    if i0 > 0:
        lx, ly = _dec_range(x, y, 0, i0, side_budget)
        parts_x.append(lx); parts_y.append(ly)
    mx, my = _dec_range(x, y, i0, i1, n_out)
    parts_x.append(mx); parts_y.append(my)
    if i1 < n:
        rx, ry = _dec_range(x, y, i1, n, side_budget)
        parts_x.append(rx); parts_y.append(ry)
    return np.concatenate(parts_x), np.concatenate(parts_y), True


def hold_at(time: np.ndarray, data: np.ndarray, target: float, look_back: int = 200_000) -> Optional[float]:
    """The value IN FORCE at target: the last real (non-NaN) sample at or before it, not an
    interpolation. For states / text values / modes (between STABILIZE=0 and ACRO=1 there is no 0.2)."""
    n = len(time)
    if n == 0 or target is None:
        return None
    try:
        i = int(np.searchsorted(time, float(target), side="right")) - 1
        if i < 0:
            return None
        lo = max(0, i - look_back)
        seg = np.asarray(data[lo:i + 1], dtype=np.float64)
        ok = np.flatnonzero(np.isfinite(seg))
        return float(seg[ok[-1]]) if len(ok) else None
    except (TypeError, ValueError, IndexError):     # a target or values that are not numbers
        return None


def interp_at(time: np.ndarray, data: np.ndarray, target: float, turn: Optional[float] = None) -> Optional[float]:
    """
    O(log n) linear interpolation at a single point, without copying the arrays
    (np.interp converts the whole array to float64 first - expensive for big/float32/mmap data).
    turn: a full turn of an angle that wraps in this signal (Store.turn_of) - from 179 to -179 it goes the short way, as
    the angle did, and as the hover reads it (chartUtil.ts valueAt).
    """
    n = len(time)
    if n == 0 or target is None:
        return None
    try:
        target = float(target)
        if target <= time[0]:
            return float(data[0])
        if target >= time[n - 1]:
            return float(data[n - 1])
        if inside(holes(time, data), target):                 # nothing was measured there: no value to read
            return None
        i = int(np.searchsorted(time, target, side="right"))
        t0, t1 = float(time[i - 1]), float(time[i])
        v0, v1 = float(data[i - 1]), float(data[i])
        if t1 == t0:
            return v1
        if target == t0:                                # on a sample: its own value, whatever comes after it
            return v0
        if turn and abs(v1 - v0) > turn / 2:
            low = -turn / 2 if min(v0, v1) < 0 else 0.0            # written -180..180, or 0..360
            v = v0 + (v1 - v0 + (turn if v1 < v0 else -turn)) * (target - t0) / (t1 - t0)
            return (v - low) % turn + low
        return v0 + (v1 - v0) * (target - t0) / (t1 - t0)
    except (TypeError, ValueError, IndexError):     # a target or values that are not numbers
        return None


def path_thin(cols: Sequence[np.ndarray], n_out: int) -> np.ndarray:
    """Which samples of a path (X-Y, a 3D track, a map track, a trace over time) to draw so that no
    excursion is lost (owner, 2026-11-17: "a skip can hide the problem"): the samples are cut into
    chunks, and of each chunk the first, the last and the samples of the smallest and the largest value
    of every column are kept - in time order, so the path still goes through every extreme. About
    n_out samples in all; every sample when there are fewer. Returns sorted indices."""
    n = len(cols[0]) if cols else 0
    per = 2 + 2 * len(cols)                       # samples kept from one chunk at most
    if n_out <= 0 or n <= n_out or n <= per:
        return np.arange(n)
    k = max(2, int(np.ceil(n * per / n_out)))    # chunk length
    m = n // k
    starts = np.arange(m) * k
    keep = [starts, starts + k - 1]
    for c in cols:
        a = np.asarray(c, dtype=np.float64)[: m * k].reshape(m, k)
        bad = ~np.isfinite(a)
        keep.append(starts + np.where(bad, np.inf, a).argmin(axis=1))
        keep.append(starts + np.where(bad, -np.inf, a).argmax(axis=1))
        if bad.any():                              # an empty row of the chunk: where the path stops, it stops thinned too
            keep.append((starts + bad.argmax(axis=1))[bad.any(axis=1)])
    if m * k < n:                                  # the rest, shorter than a chunk: its ends and extremes too
        s0 = m * k
        keep.append(np.array([s0, n - 1]))
        for c in cols:
            a = np.asarray(c, dtype=np.float64)[s0:]
            if np.isfinite(a).any():
                keep.append(np.array([s0 + int(np.nanargmin(a)), s0 + int(np.nanargmax(a))]))
    return np.unique(np.concatenate(keep))
