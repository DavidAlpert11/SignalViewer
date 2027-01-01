"""Samples of a track that stand off it by themselves: a place or two in a row, far from where the ones around them go on as before. They are not
the distance between two tracks; they are said beside it, by whose they are and how far off their own track (app/run_nav.py, the map, the report).
What the rule was measured on: docs/dev/reviews/2_0/map_gap_far.md, row B."""
from typing import Any, Dict, List, Tuple

import numpy as np

from svcore.nav_judge import WINDOW
from svcore.navcheck import metres

Track = List[np.ndarray]                                 # [t, lat, lon]
FEW = 2                     # a place in so many samples only is wild, longer it is a gap - and where they are seconds apart too (nav_judge.WINDOW: a glitch)
TIMES = 5.0                 # ... this many times what its neighbours do


def step_of(y: np.ndarray, metres: float = np.radians(1.0) * 6378137.0) -> float:
    """The step a position is written with, in metres (a latitude in degrees; `metres`: of one unit of it - 1 for a height):
    nothing smaller than three of them is a gap."""
    from svcore.divergence import resolution
    y = np.asarray(y, dtype=np.float64)
    y = y[np.isfinite(y)]
    if not len(y):
        return 0.0
    _dec, steps, eps = resolution(y)
    return float(max(float(steps.max()) if len(steps) else 0.0, eps * float(np.abs(y).max())) * metres)


def wild(t: np.ndarray, *cols: np.ndarray, least: float = 0.0) -> np.ndarray:
    """By sample: 0, or how far (m) it stands off its own track, where it is a wild one. Those stand off their place alone (at most FEW in a row) while those around them go on as before: by how far each is from
    the line between its neighbours, against how far its neighbours are from theirs. `least`: nothing under it is one (m; the step the place is written with)."""
    n = len(t)
    out = np.zeros(n)
    if n < 12:
        return out
    y = np.vstack([np.asarray(c, dtype=np.float64) for c in cols])

    def off(a: np.ndarray, i: np.ndarray, b: np.ndarray) -> np.ndarray:
        """How far the sample i is from the line through a and b."""
        f = (t[i] - t[a]) / np.where(t[b] != t[a], t[b] - t[a], 1.0)
        return np.sqrt(np.sum((y[:, i] - (y[:, a] + (y[:, b] - y[:, a]) * f)) ** 2, axis=0))
    i = np.arange(n)
    one = off(np.where(i == 0, 1, np.where(i == n - 1, n - 2, i - 1)), i, np.where(i == 0, 2, np.where(i == n - 1, n - 3, i + 1)))
    usual = float(np.median(one))
    for k in map(int, np.flatnonzero(one > 20 * usual)):
        if out[k]:
            continue
        a = k - 1                                        # what stands on either side: none that is wild itself
        while a >= 0 and out[a]:
            a -= 1
        for run in range(1, FEW + 1):
            b = k + run
            ends = (a, b) if a >= 0 and b < n else (b, b + 1) if a < 0 else (a - 1, a)
            if k + run > n or ends[0] < 0 or ends[1] >= n or t[ends[1]] - t[max(0, a)] > WINDOW:
                continue
            mine = off(np.full(run, ends[0]), np.arange(k, k + run), np.full(run, ends[1]))
            # the samples around it, without it
            rest = np.r_[np.arange(max(0, k - 6), k), np.arange(b, min(n, b + 6))]
            rest = rest[out[rest] == 0]
            if len(rest) < 4:
                continue
            around = off(rest[:-2], rest[1:-1], rest[2:])
            if mine.min() > max(TIMES * float(around.max()) + 20 * usual, least, 0.05 * float(mine.max())):      # (not a good one beside it)
                out[k:k + run] = mine
                break
    return out


def without(tr: Track, off: np.ndarray) -> Track:
    return [x[off == 0] for x in tr] if off.any() else tr


def _new(tr: Track) -> np.ndarray:
    """Which samples are new places: one held until the next (a slow receiver in a fast table) is one place (reference.fixes)."""
    return np.r_[True, (np.diff(tr[1]) != 0) | (np.diff(tr[2]) != 0)]


def wild_places(tr: Track) -> np.ndarray:
    """By sample: how far a place stands off the track alone, 0 for the others."""
    new, xy = _new(tr), metres_of(tr)
    return wild(tr[0][new], *(v[new] for v in xy), least=3 * step_of(tr[1]))[np.cumsum(new) - 1]


def strays(tr: Track, off: np.ndarray) -> List[Dict[str, Any]]:
    """Its wild samples, those side by side as one: {d: how far off its own track, t, n: how many}"""
    k, new = np.flatnonzero(off), _new(tr)
    runs = np.split(k, np.flatnonzero(np.diff(k) > 1) + 1) if len(k) else []
    return [{"d": float(off[r].max()), "t": float(tr[0][r[np.argmax(off[r])]]), "n": int(new[r].sum())} for r in runs]


def metres_of(tr: Track) -> Tuple[np.ndarray, np.ndarray]:
    lat0, lon0 = float(np.median(tr[1])), float(np.median(tr[2]))
    return metres(tr[1] - lat0, tr[2] - lon0, lat0)


def cleaned(tr: Track) -> Tuple[Track, List[Dict[str, Any]]]:
    """A track without its wild samples, and those."""
    off = wild_places(tr)
    return without(tr, off), strays(tr, off)
