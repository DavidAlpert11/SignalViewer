"""Does a track go under the ground that is known there, by more than that ground and the track's own height can be wrong by?

The ground is known at the points of a grid and between them it bends unseen: as much as it bends from one point to the next is what it may be
off by. The longer the way, the more such places it passes and the further off one of them is by chance. So nothing here is a number of metres
made for a recording: a depth is counted in what is not known there, and it has to be so over half a spacing of the grid (one hollow between two of its
points is not a track that does not fit). How often it is said falsely and how often found, and how the numbers below were set:
docs/dev/reviews/2_0/map_under_ground.md. Known answers: tests/test_under.py."""
import math
from typing import Dict, Optional, Tuple

import numpy as np

from svcore.holes import STEPS, longest_step

HEIGHT = 10.0                         # m: a track's own height, 1 in 20 further off (a receiver without corrections)
PARTS = 4                             # the way is looked at by quarters of a spacing
LONGEST = 20                          # and a stand by twentieths of the recording
ONE_PLACE, MANY = 1.4, 1.8            # so many times what is not known, where the way passes one place and where it passes many


def pieces(t: np.ndarray, way: np.ndarray, step: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Where each piece of the way begins (and the end), and how many quarters of a spacing it is from the start: a piece is a quarter of the
    ground's spacing there, and where it stands a twentieth of the time. So neither a thousand samples of one stand nor eight of a whole drive count for more."""
    part = np.r_[0.0, np.cumsum(np.diff(way) / (step[1:] / PARTS))]
    time = (t - t[0]) / max(float(t[-1] - t[0]), 1e-9) * LONGEST
    key = np.floor(part) * (LONGEST + 1) + np.minimum(np.floor(time), LONGEST - 1)
    first = np.r_[0, np.flatnonzero(np.diff(key)) + 1, len(key)]
    return first, part[first[:-1]]


def _lasting(z: np.ndarray, at: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """For each piece: the middle value from there on for a spacing (near the end of the way what is left of it; three pieces at least), and up to which piece."""
    n = len(z)
    end = np.maximum(np.searchsorted(at, at + PARTS - 1e-9), np.arange(n) + 3)
    end = end[end <= n] if (end <= n).any() else np.array([n])        # (a whole way shorter than that: all of it)
    out, size = np.empty(len(end)), end - np.arange(len(end))
    for k in np.unique(size):
        i = np.flatnonzero(size == k)
        out[i] = np.median(np.lib.stride_tricks.sliding_window_view(z, int(k))[i], axis=1)
    return out, end


def least(places: float) -> float:
    """How many times what is not known it has to be: among many places the worst is further off by chance, by their logarithm."""
    return min(MANY, max(ONE_PLACE, 0.95 + 0.2 * math.log(max(1.0, places))))


def under(t: np.ndarray, way: np.ndarray, over: np.ndarray, step: np.ndarray, doubt_at) -> Optional[Dict]:
    """`way` (m along the ground), `over` (m over the ground that is known; negative: under it), `step` (m: how far apart the ground's heights are
    there), `doubt_at` (rows -> what is not known there, m: of the ground and of the track's height together). Every row has all of them.
    {"under" (by row: in a stretch that does not fit), "i" (the deepest row), "doubt" (m, there)}; None: nothing to say."""
    t, way, over, step = (np.asarray(v, dtype=np.float64) for v in (t, way, over, step))
    if len(t) < 3 or not (over < 0).any():
        return None
    first, at = pieces(t, way, step)
    a, b = first[:-1], first[1:]
    doubt = np.asarray(doubt_at((a + b - 1) // 2), dtype=np.float64)
    low = np.array([np.median(over[i:j]) for i, j in zip(a, b)])
    need, deep = least(float(at[-1]) / PARTS), np.zeros(len(a), dtype=bool)
    m, end = _lasting(-low / doubt, at)
    for i in np.flatnonzero(m > need):
        deep[i:end[i]] = True
    if not deep.any():
        return None
    # the whole stretch round it that is under the ground belongs to it
    below = low < 0
    edge = np.flatnonzero(np.diff(np.r_[False, below, False]))
    sure = np.zeros(len(a), dtype=bool)
    for i, j in zip(edge[::2], edge[1::2]):
        sure[i:j] = deep[i:j].any()
    rows = np.repeat(sure, b - a) & (over < 0)
    worst = int(np.argmin(np.where(sure, low, np.inf)))
    inside = np.arange(int(a[worst]), int(b[worst]))
    deepest = int(inside[np.argmin(np.abs(over[inside] - low[worst]))])              # (the middle of its piece: not one wild sample)
    return {"under": rows, "i": deepest, "doubt": float(doubt[worst])}


def going_on(t: np.ndarray) -> np.ndarray:
    """The time as it goes on (s from the first row): a step back takes none, and where it never goes on each row is as long as any other."""
    step = np.maximum(np.diff(np.asarray(t, dtype=np.float64), prepend=t[0]), 0.0)
    return np.cumsum(step) if step.any() else np.arange(len(step), dtype=np.float64)


def _beside(dt: np.ndarray) -> np.ndarray:
    """The usual one of the three steps before each step and the three after it: where a recording goes on slower, its steps are long and no holes."""
    near = np.lib.stride_tricks.sliding_window_view(np.pad(dt, 3, constant_values=np.nan), 7)[:, [0, 1, 2, 4, 5, 6]]
    return np.nanmedian(near, axis=1) if len(dt) > 1 else dt


def share(t: np.ndarray, rows: np.ndarray, there: np.ndarray) -> float:
    """How much of the track's time it is under the ground: `rows` of all its rows, `there`: where it has a place. Of the whole track, also of what nothing
    is known of (no height, the sea): what is said of it stays true. A hole in the recording is no track, neither under nor over; the time, not the
    way: where a receiver stands its noise makes a way of its own."""
    ok = np.isfinite(t) & there
    long = np.zeros(len(t))
    long[ok] = going_on(np.asarray(t, dtype=np.float64)[ok])
    dt = np.diff(long)                                                       # (from each row to the next of the recording itself)
    on = ok[1:] & ok[:-1] & ((dt <= longest_step(long[ok])) | (dt <= STEPS * _beside(dt)))
    whole = float(dt[on].sum())
    return float(dt[on & rows[1:] & rows[:-1]].sum()) / whole if whole > 0 else 0.0
