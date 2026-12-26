"""Where a signal was not measured - the one rule every picture and every readout asks (owner's invariant about pictures,
its other side: nothing is drawn that was not measured).

A hole is a step far longer than the signal's own: a receiver that lost its fix for 30 s, a link that dropped. Its own steps
decide - a slow signal has no holes for being slow, and one logged when it changes has long steps often: those are its
usual. In a picture a hole is a NaN between its two samples (as the reading of a table with a slower signal's empty cells
already writes it, time_pairs), so every drawing breaks there; a readout inside it has no value."""
from typing import Optional, Sequence, Tuple

import numpy as np

from svcore.memcache import CACHE as MEMCACHE

LEAST = 20             # fewer samples have no rate to be measured against
STEPS = 8.0            # longer than so many of its usual (median) steps ...
TAIL = 3.0             # ... and than so many times its 95th percentile step
SAID = 3.0             # with an empty sample inside (the file itself says nothing was there): so many usual steps
_SCREEN = 1 << 20      # above it the usual step is read from evenly spread steps (every step is still compared with it)


def limit(d: np.ndarray) -> float:
    """The longest step that is still no hole, from the steps between the samples."""
    some = d if len(d) <= _SCREEN else d[np.linspace(0, len(d) - 1, _SCREEN // 4).astype(np.int64)]
    return max(STEPS * float(np.median(some)), TAIL * float(np.percentile(some, 95)))


def _find(t: np.ndarray, y: Optional[np.ndarray]) -> np.ndarray:
    x = np.asarray(t, dtype=np.float64)
    ok = np.isfinite(x)
    if y is not None:
        ok &= ~np.isnan(np.asarray(y, dtype=np.float64))
    whole = bool(ok.all())
    at = None if whole else np.flatnonzero(ok)
    if at is not None:
        x = x[at]
    if len(x) < LEAST:
        return np.zeros((0, 2))
    d = np.diff(x)
    if not float(d.max()) > 0:
        return np.zeros((0, 2))
    out = d > limit(d)
    if at is not None:                                   # the file wrote an empty sample there
        said = np.diff(at) > 1
        if said.any() and said.mean() < 0.05:            # (a slower signal's empty cells, all the time: its rate)
            out |= said & (d > SAID * float(np.median(d)))
    i = np.flatnonzero(out)
    return np.c_[x[i], x[i + 1]]


def holes(t: np.ndarray, y: Optional[np.ndarray] = None) -> np.ndarray:
    """(k, 2): from the last sample there was to the next one, for each hole. Kept while the arrays live."""
    t = np.asarray(t)
    if len(t) < LEAST:
        return np.zeros((0, 2))
    y = None if y is None else np.asarray(y)
    key = ("holes", id(t), len(t), None if y is None else id(y))
    hit = MEMCACHE.get(key)
    if hit is None:
        hit = MEMCACHE.put(key, _find(t, y), "holes", owners=(t,) if y is None else (t, y))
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
    hs = holes(t) if hs is None else hs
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
    x = t[ok]
    if len(x) < 20 or len(t) < 20:
        return ()
    d = np.diff(x)
    hole = np.flatnonzero(d > max(limit(d), 0.002 * (t1 - t0), 0.5))
    if not len(hole) or len(hole) > 12 or float(d[hole].sum()) > 0.5 * (t1 - t0):
        return ()
    if ok.all() and len(np.unique(y)) < 3:               # a state is written when it changes
        return ()
    return tuple((round(float(x[i]), 3), round(float(x[i + 1]), 3)) for i in hole)
