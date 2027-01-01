"""What else was not as usual in the seconds something stood out: a motor's current at 13 A while its shaft did not move, a winding 17 degrees
warmer after it. Found in the same recording alone: the stretch against every other stretch of it as long. A signal is named only where, in those seconds, it stood at a
level - or changed by an amount - TIMES farther from its usual than in any other stretch: a turn, a climb, a step the recording has more than once is none. It
is a fact of time, never a cause. Measured: tests/test_alongside.py (random stretches of healthy recordings name nothing in 97 of 100 or more)."""
from typing import Any, Dict, Optional

import numpy as np

TIMES = 3.0                 # of the farthest any other stretch went
OTHERS = 10                 # stretches to know a usual by, at least
FEW = 8                     # samples in a stretch
PARTS = 8


def _turns(y: np.ndarray) -> bool:
    """An angle that passes north: 359 and 1 are 2 apart."""
    if len(y) < 2:
        return False
    span = float(np.ptp(y))
    return any(p * 0.9 < span <= p * 1.01 and bool(np.any(np.abs(np.diff(y)) > 0.8 * p)) for p in (360.0, 2 * np.pi))


def beside(t: np.ndarray, y: np.ndarray, a: float, b: float) -> Optional[Dict[str, Any]]:
    """{how: "stood" | "changed", v: the level it stood at or the change, usual: its usual level, times} of one signal in [a, b]; None: as usual, or
    there is no telling (too short a recording beside the stretch, too few samples)."""
    ok = np.isfinite(t) & np.isfinite(y)
    t, y = np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64)
    if not ok.all():                                     # (a long recording is not held twice)
        t, y = t[ok], y[ok]
    long = b - a
    if not long > 0 or len(t) < FEW * OTHERS or len(np.unique(y[:: max(1, len(y) // 4000)])) < 5 or _turns(y):       # a state, a flag, a count
        return None
    # read as the means of an eighth of the stretch, on a grid that begins with it: every other stretch of the recording is looked at, in one pass
    cell = long / PARTS
    lo, hi = int(np.floor((t[0] - a) / cell)) + 1, int(np.floor((t[-1] - a) / cell))
    edges = np.searchsorted(t, a + cell * np.arange(lo, hi + 1))
    n = np.diff(edges)
    at = -lo                                             # the stretch's own first cell
    if at < 0 or at + PARTS > len(n) or n[at:at + PARTS].sum() < FEW or len(n) < PARTS * OTHERS:
        return None
    low, high = np.percentile(y, [1, 99])                # (before the running sum: its copy is not held beside it)
    wide = float(high - low)
    sums = np.zeros(len(y) + 1)
    np.cumsum(y, out=sums[1:])
    with np.errstate(invalid="ignore", divide="ignore"):
        m = np.where(n > 0, (sums[edges[1:]] - sums[edges[:-1]]) / n, np.nan)
    w = np.lib.stride_tricks.sliding_window_view(m, PARTS)
    whole = np.isfinite(w).all(axis=1)
    if not whole[at]:
        return None
    level, change = np.median(w, axis=1), w[:, -1] - w[:, 0]
    k = np.arange(len(w))
    rest = whole & (np.abs(k - at) >= PARTS + PARTS // 2)                       # none that has a part of it, or its edge
    if rest.sum() < PARTS * OTHERS:
        return None
    out: Optional[Dict[str, Any]] = None
    for how, v, q in (("stood", float(level[at]), level[rest]), ("changed", float(change[at]), change[rest])):
        mid = float(np.median(q))
        far = max(float(np.max(np.abs(q - mid))), 0.02 * wide, 1e-12)
        times = abs(v - mid) / far
        if times >= TIMES and (out is None or times > out["times"]):
            out = {"how": how, "v": v, "usual": mid, "times": times}
    return out
