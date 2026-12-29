"""How far each combination is from each limit (SWP-1): the one place that says "far".

A limit's margin is signed: positive - by how much it is broken, negative - by how much it is met. A combination's margin is
its worst over the scenarios (with Monte Carlo: over the samples the asked chance allows). To put limits of different units
side by side each is divided by its own spread, over the first runs that came back - those are spread over the space, and a
scale that does not move lets one round be compared with the next. All of them together is the length of the vector of the
broken ones (the root of the sum of squares): it falls when any limit gets nearer, and prefers two half broken to one met
and one far out. A run with no result has no margin: unknown (NaN), never "far"."""
from __future__ import annotations

from typing import Optional

import numpy as np

ENOUGH = 8                   # so many combinations with a result give a limit its scale


def spread(v: np.ndarray) -> float:
    """A limit's scale: how much it changes from run to run (the median distance from the median; outliers do not move it)."""
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    if not len(v):
        return 1.0
    for s in (1.4826 * float(np.median(np.abs(v - np.median(v)))), float(np.std(v)), float(np.max(np.abs(v)))):
        if np.isfinite(s) and s > 1e-12 * max(1.0, float(np.max(np.abs(v)))):
            return s
    return 1.0


def scales(margins: np.ndarray, rounds: Optional[np.ndarray] = None) -> np.ndarray:
    """One scale per limit (column) from the first rounds that hold ENOUGH known values of it, else from all there are."""
    out = np.ones(margins.shape[1])
    for k in range(margins.shape[1]):
        v = margins[:, k]
        ok = np.isfinite(v)
        if rounds is not None and ok.any():
            r = np.asarray(rounds)
            for last in np.unique(r[ok]):
                part = ok & (r <= last)
                if part.sum() >= ENOUGH:
                    ok = part
                    break
        out[k] = spread(v[ok])
    return out


def far(margins: np.ndarray, scale: np.ndarray) -> np.ndarray:
    """Each limit's distance on its own scale (0: met; NaN: unknown)."""
    return np.where(np.isnan(margins), np.nan, np.maximum(0.0, margins) / scale)


def inside(margins: np.ndarray, scale: np.ndarray) -> np.ndarray:
    """RES-1: how near each combination is to its nearest limit, on the limits' scales (margins signed: + broken); smaller is
    farther inside. With no goal the best of those that meet them is the one farthest inside - both engines go by this."""
    d = margins / scale
    d = np.where(np.isfinite(d), d, -np.inf)                          # (a limit nothing says of it is not the nearest)
    return d.max(axis=1) if d.shape[1] else np.zeros(len(d))


def total(d: np.ndarray) -> np.ndarray:
    """All limits together, per combination; NaN when one of them is unknown."""
    return np.sqrt((d ** 2).sum(axis=1)) if d.shape[1] else np.zeros(len(d))
