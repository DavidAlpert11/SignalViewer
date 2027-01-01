"""Does a track go under the ground that is known there, by more than that ground and the track's own height can be wrong by?

The ground is known at the points of a grid and between them it bends unseen: as much as it bends from one point to the next is what it may be
off by. The longer the way, the more such places it passes and the further off one of them is by chance. So nothing here is a number of metres
made for a recording: a depth is counted in what is not known there, and it has to last for a spacing of the grid (one hollow between two of its
points is not a track that does not fit). How often it is said falsely and how often found, and how the three numbers below were set:
docs/dev/reviews/2_0/map_under_ground.md. Known answers: tests/test_under.py."""
import math
from typing import Dict, Optional, Tuple

import numpy as np

HEIGHT = 10.0                         # m: a track's own height, 1 in 20 further off (a receiver without corrections)
PARTS = 4                             # the way is looked at by quarters of a spacing
LONGEST = 20                          # and a stand by twentieths of the recording
SPANS = (1, 2, 3, 5)                  # spacings it lasts for: the longer, the less deep it has to be
LESS = 0.15
ONE_PLACE, MANY = 1.3, 1.8            # so many times what is not known, where the way passes one place and where it passes many


def pieces(t: np.ndarray, way: np.ndarray, step: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Where each piece of the way begins (and the end), and how many quarters of a spacing it is from the start: a piece is a quarter of the
    ground's spacing there, and where it stands a twentieth of the time. So neither a thousand samples of one stand nor eight of a whole drive count for more."""
    part = np.r_[0.0, np.cumsum(np.diff(way) / (step[1:] / PARTS))]
    time = (t - t[0]) / max(float(t[-1] - t[0]), 1e-9) * LONGEST
    key = np.floor(part) * (LONGEST + 1) + np.minimum(np.floor(time), LONGEST - 1)
    first = np.r_[0, np.flatnonzero(np.diff(key)) + 1, len(key)]
    return first, part[first[:-1]]


def _lasting(z: np.ndarray, at: np.ndarray, span: int) -> Tuple[np.ndarray, np.ndarray]:
    """For each piece with so much way after it: the middle value from there on (three pieces at least), and up to which piece."""
    n = len(z)
    end = np.maximum(np.searchsorted(at, at + PARTS * span - 1e-9), np.arange(n) + 3)
    end = end[end <= n] if (end <= n).any() else np.array([n])        # (a whole way shorter than that: all of it)
    out, size = np.empty(len(end)), end - np.arange(len(end))
    for k in np.unique(size):
        i = np.flatnonzero(size == k)
        out[i] = np.median(np.lib.stride_tricks.sliding_window_view(z, int(k))[i], axis=1)
    return out, end


def least(places: float) -> float:
    """How many times what is not known it has to be: among many places the worst is further off by chance, by their logarithm."""
    return min(MANY, max(ONE_PLACE, 0.55 + 0.33 * math.log(max(1.0, places))))


def under(t: np.ndarray, way: np.ndarray, over: np.ndarray, step: np.ndarray, doubt_at) -> Optional[Dict]:
    """`way` (m along the ground), `over` (m over the ground that is known; negative: under it), `step` (m: how far apart the ground's heights are
    there), `doubt_at` (rows -> what is not known there, m: of the ground and of the track's height together). Every row has all of them.
    {"under" (by row: in a stretch that does not fit), "i" (the deepest row), "doubt" (m, there), "share" (of the time)}; None: nothing to say."""
    t, way, over, step = (np.asarray(v, dtype=np.float64) for v in (t, way, over, step))
    if len(t) < 3 or not (over < 0).any():
        return None
    first, at = pieces(t, way, step)
    a, b = first[:-1], first[1:]
    doubt = np.asarray(doubt_at((a + b - 1) // 2), dtype=np.float64)
    low = np.array([np.median(over[i:j]) for i, j in zip(a, b)])
    need, deep = least(float(at[-1]) / PARTS), np.zeros(len(a), dtype=bool)
    for span in SPANS:
        m, end = _lasting(-low / doubt, at, span)
        for i in np.flatnonzero(m > need * span ** -LESS):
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
    inside = np.arange(a[worst], b[worst])
    i = int(inside[np.argmin(np.abs(over[inside] - low[worst]))])              # (the middle of its piece: not one wild sample)
    long = np.diff(t)                                                      # (of the time: where a receiver stands its noise makes a way of its own)
    share = float((long * (rows[1:] & rows[:-1])).sum() / max(long.sum(), 1e-9))
    return {"under": rows, "i": i, "doubt": float(doubt[worst]), "share": share}
