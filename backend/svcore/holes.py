"""Where a signal was not measured - the one rule every picture and every readout asks (owner's invariant about pictures,
its other side: nothing is drawn that was not measured).

A hole is a step far longer than the signal's own: a receiver that lost its fix for 30 s, a link that dropped. Its own steps
decide - a slow signal has no holes for being slow, and one logged when it changes has long steps often: those are its
usual; neither has one sent in bursts, or only when it changes. In a picture a hole is a NaN between its two samples (as the reading of a table with a slower signal's empty cells
already writes it, time_pairs), so every drawing breaks there; a readout inside it has no value."""
from typing import List, Optional, Sequence, Tuple

import numpy as np

from svcore.memcache import CACHE as MEMCACHE

LEAST = 20             # fewer samples have no rate to be measured against
STEPS = 8.0            # longer than so many of its usual (median) steps ...
TAIL = 3.0             # ... and than so many times its 95th percentile step
STEADY = 4.0           # a signal keeps a rate when that step is under so many usual ones: one written as things happen has none
SAID = 3.0             # with an empty sample inside (the file itself says nothing was there): so many usual steps
AGAIN, IDLE = 12, 0.25 # more pauses than this, over this share of the time: it is sent in bursts (bytes of a line, packets)
_SCREEN = 1 << 20      # above it the usual step is read from evenly spread steps (every step is still compared with it)


def _limit(d: np.ndarray) -> float:
    """The longest step that is still no hole, from the steps between the samples; endless for a signal that keeps no rate."""
    some = d if len(d) <= _SCREEN else d[np.linspace(0, len(d) - 1, _SCREEN // 4).astype(np.int64)]
    usual, tail = float(np.median(some)), float(np.percentile(some, 95))
    return max(STEPS * usual, TAIL * tail) if 0 < usual and tail <= STEADY * usual else np.inf


def usual_step(t: np.ndarray) -> float:
    """The median step between the samples. Every signal of a file has the same times and several questions ask it: worked
    once, and without a second copy of the steps."""
    of = _samples(np.asarray(t))
    hit = MEMCACHE.get(("step", *of[0]))
    if hit is None:
        hit = MEMCACHE.put(("step", *of[0]), np.array([np.median(np.diff(t), overwrite_input=True)]), "holes", owners=(of[1],))
    return float(hit[0])


def longest_step(t: np.ndarray) -> float:
    """The longest step between the samples `t` that is still no hole; endless for a signal that keeps no rate."""
    d = np.diff(np.asarray(t, dtype=np.float64))
    d = d[np.isfinite(d)]
    return _limit(d) if len(d) else np.inf


def beside(dt: np.ndarray) -> np.ndarray:
    """The usual one of the three steps before each step and the three after it: where a recording goes on slower, its steps are long and no holes."""
    near = np.lib.stride_tricks.sliding_window_view(np.pad(dt, 3, constant_values=np.nan), 7)[:, [0, 1, 2, 4, 5, 6]]
    return np.nanmedian(near, axis=1) if len(dt) > 1 else dt


def _on_change(y: np.ndarray, i: np.ndarray) -> np.ndarray:
    """Which of the pauses after the samples `i` are of a signal sent only when it changes (a CAN signal with a deadband): it never
    repeats a value, moves by its own small step at least, and goes on after the pause by a usual step - the value held meanwhile."""
    dy = np.abs(np.diff(y))
    if not float(dy.min()) >= 0.3 * float(np.median(dy)) or not float(dy.min()) > 0:
        return np.zeros(len(i), dtype=bool)
    return dy[i] <= 1.5 * float(np.percentile(dy, 95))


def _find(t: np.ndarray, y: Optional[np.ndarray], said: bool = True) -> np.ndarray:
    none = np.zeros((0, 2))
    x = np.asarray(t, dtype=np.float64)
    ok = np.isfinite(x)
    if y is not None and y.dtype.kind == "f":
        ok &= ~np.isnan(y)
    at = None if bool(ok.all()) else np.flatnonzero(ok)
    if at is not None:
        x = x[at]
    if len(x) < LEAST:
        return none
    d = np.diff(x)
    out = d > _limit(d)
    if at is not None and said:                          # the file wrote an empty sample there
        empty = np.diff(at) > 1
        if empty.any() and empty.mean() < 0.05:          # (a slower signal's empty cells, all the time: its rate)
            out |= empty & (d > max(SAID * float(np.median(d)), 0.0))
    i = np.flatnonzero(out)
    if not len(i):
        return none
    if len(i) > AGAIN and float(d[i].sum()) > IDLE * float(x[-1] - x[0]):
        return none
    if y is not None and y.dtype.kind in "fiu":
        with np.errstate(invalid="ignore", over="ignore"):
            i = i[~_on_change(np.asarray(y if at is None else y[at], dtype=np.float64), i)]
    return np.c_[x[i], x[i + 1]]


def _samples(a: np.ndarray) -> Tuple[tuple, np.ndarray]:
    """(which samples these are, the array that holds them). Not id(a): a memory-mapped column comes as a new view object
    every time it is asked for. The answer lives as long as the holder - a file closed or read again drops it."""
    root = a
    while isinstance(root.base, np.ndarray):
        root = root.base
    return (a.__array_interface__["data"][0], a.strides, a.dtype.str, len(a)), root


def holes(t: np.ndarray, y: Optional[np.ndarray] = None) -> np.ndarray:
    """(k, 2): from the last sample there was to the next one, for each hole. Kept while the arrays live."""
    t = np.asarray(t)
    if len(t) < LEAST:
        return np.zeros((0, 2))
    y = None if y is None else np.asarray(y)
    of = [_samples(a) for a in (t, y) if a is not None]
    key = ("holes", *(k for k, _ in of))
    hit = MEMCACHE.get(key)
    if hit is None:
        hit = MEMCACHE.put(key, _find(t, y), "holes", owners=tuple(root for _, root in of))
    return hit


def inside(hs: np.ndarray, x) -> np.ndarray:
    """Which of the times fall strictly inside a hole (its two samples do not)."""
    x = np.asarray(x, dtype=np.float64)
    if not len(hs):
        return np.zeros(x.shape, dtype=bool)
    i = np.searchsorted(hs[:, 0], x, side="left") - 1    # the last hole that begins before it
    return (i >= 0) & (x < hs[np.clip(i, 0, None), 1])


def broken(xd: np.ndarray, yd: np.ndarray, t: np.ndarray, y: np.ndarray, hs: Optional[np.ndarray] = None) -> Tuple[np.ndarray, np.ndarray]:
    """Points to draw (xd, yd) of the signal (t, y), broken at its holes: both edge samples kept, a NaN between them."""
    hs = holes(t, y) if hs is None else hs
    if not len(hs) or not len(xd):
        return xd, yd
    a = np.searchsorted(t, hs[:, 0], side="right") - 1
    b = np.searchsorted(t, hs[:, 1], side="left")
    edge = np.unique(np.r_[a, b])
    have = np.searchsorted(xd, t[edge], side="left")
    edge = edge[(have >= len(xd)) | (np.asarray(xd)[np.minimum(have, len(xd) - 1)] != t[edge])]
    x = np.r_[np.asarray(xd, dtype=np.float64), np.asarray(t[edge], dtype=np.float64), hs.mean(axis=1)]
    v = np.r_[np.asarray(yd, dtype=np.float64), np.asarray(y[edge], dtype=np.float64), np.full(len(hs), np.nan)]
    order = np.argsort(x, kind="stable")
    return x[order], v[order]


def rows_marked(t: np.ndarray, cols: Sequence[np.ndarray], hs: np.ndarray) -> Tuple[np.ndarray, Tuple[np.ndarray, ...], np.ndarray]:
    """A track's rows with an empty one inside each hole: (t, the columns, which rows are the empty ones)."""
    if not len(hs):
        return t, tuple(cols), np.zeros(len(t), dtype=bool)
    at = np.searchsorted(t, hs[:, 1], side="left")
    return (np.insert(t, at, hs.mean(axis=1)), tuple(np.insert(np.asarray(c, dtype=np.float64), at, np.nan) for c in cols),
            np.insert(np.zeros(len(t), dtype=bool), at, True))


def silent(t: np.ndarray, y: np.ndarray, t0: float, t1: float) -> Tuple[Tuple[float, float], ...]:
    """The stretches a signal has no samples in, against its own rate - one rule for every kind of file: the empty cells of a
    slower signal in a shared table are not samples, as they are not there in a log of messages. From the last sample there
    was to the next one - those of `holes` long enough to say."""
    ok = np.isfinite(y) & np.isfinite(t)
    if np.count_nonzero(ok) < 20 or len(t) < 20:
        return ()
    if ok.all() and not len(holes(t)):                   # the times alone say it, and every signal of a file has the same
        return ()
    hs = _find(t, np.asarray(y, dtype=np.float64), said=False)
    hs = hs[hs[:, 1] - hs[:, 0] > max(0.002 * (t1 - t0), 0.5)]
    if not len(hs) or len(hs) > 12 or float((hs[:, 1] - hs[:, 0]).sum()) > 0.5 * (t1 - t0):
        return ()
    if ok.all() and len(np.unique(y)) < 3:               # a state is written when it changes
        return ()
    return tuple((round(float(a), 3), round(float(b), 3)) for a, b in hs)


def share_of(hs: Sequence[np.ndarray], lo: float, hi: float) -> Optional[Tuple[float, List[List[float]]]]:
    """Of the time [lo, hi], how much (%) falls in any of these holes, and where - None when none does."""
    at = np.concatenate([np.asarray(h, dtype=np.float64).reshape(-1, 2) for h in hs]) if len(hs) else np.zeros((0, 2))
    at = np.clip(at, lo, hi)
    out: List[List[float]] = []
    for a, b in sorted((float(a), float(b)) for a, b in at if b > a):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return (100.0 * sum(b - a for a, b in out) / (hi - lo), out) if out and hi > lo else None
