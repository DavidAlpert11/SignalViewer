"""T13: limits (pass / fail). A signal passes when every sample of the checked window is within
[lo, hi] (either may be None = no limit). The values checked are the ones on the plot
(scale and offset applied) - what the engineer set the limit against. A missing value (NaN) is not
checked; +inf is above any hi and -inf below any lo."""
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

MAX_SPANS = 500


def _judged(t: np.ndarray, y: np.ndarray, t0: Optional[float], t1: Optional[float]) -> Tuple[np.ndarray, np.ndarray]:
    """The samples a limit is judged on: those of the window, without the missing ones."""
    t = np.asarray(t, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    if t0 is not None and t1 is not None:
        i0, i1 = np.searchsorted(t, min(t0, t1), "left"), np.searchsorted(t, max(t0, t1), "right")
        t, y = t[i0:i1], y[i0:i1]
    ok = ~np.isnan(y)                                 # AUTO-2: an infinite value (an overflow) is outside, not skipped
    t, y = t[ok], y[ok]
    return t, y


def passed_sides(t: np.ndarray, y: np.ndarray, lo: Optional[float], hi: Optional[float], t0: Optional[float] = None,
                 t1: Optional[float] = None) -> Dict[str, Dict[str, Any]]:
    """Each limit that was passed, by itself: {"hi": ..., "lo": ...} (_side) - `check_limits` counts the two together."""
    t, y = _judged(t, y, t0, t1)
    off = {"hi": None if hi is None else np.maximum(y - hi, 0), "lo": None if lo is None else np.maximum(lo - y, 0)}
    return {side: _side(t, y, o) for side, o in off.items() if o is not None and o.any()}


def _side(t: np.ndarray, y: np.ndarray, off: np.ndarray) -> Dict[str, Any]:
    """One limit by itself, for its picture and words (app/on_the_line.py): the farthest sample (None: an infinite one), how far beyond, the
    stretch it is in and all of them - from the sample inside before to the one after - how many, the seconds outside, the first and the last."""
    d = np.diff((off > 0).astype(np.int8), prepend=0, append=0)
    starts, ends = np.flatnonzero(d == 1), np.flatnonzero(d == -1)          # (an end: the first sample inside again)
    n, k = len(t) - 1, int(np.argmax(off))
    r = int(np.searchsorted(starts, k, "right")) - 1

    def around(a: int, b: int) -> List[float]:
        return [float(t[max(0, a - 1)]), float(t[min(n, b)])]
    return {"peak": [float(t[k]), float(y[k])] if np.isfinite(y[k]) else None, "by": float(off[k]), "stretch": around(starts[r], ends[r]), "outer": around(starts[0], ends[-1]),
            "times": len(starts), "out": float(np.sum(t[np.minimum(ends, n)] - t[starts])), "first": float(t[starts[0]]), "last": float(t[min(n, ends[-1])])}


def check_limits(t: np.ndarray, y: np.ndarray, lo: Optional[float], hi: Optional[float],
                 t0: Optional[float] = None, t1: Optional[float] = None) -> Dict:
    t, y = _judged(t, y, t0, t1)
    res: Dict[str, Any] = {"lo": lo, "hi": hi, "samples": int(len(y)), "pass": True, "violations": 0,
           "timeOutside": 0.0, "first": None, "worst": None, "worstT": None, "spans": []}
    if not len(y) or (lo is None and hi is None):
        return res
    over = np.zeros(len(y)) if hi is None else np.maximum(y - hi, 0)
    under = np.zeros(len(y)) if lo is None else np.maximum(lo - y, 0)
    excess = np.where(over > 0, over, -under)          # + above hi, - below lo, 0 inside
    bad = excess != 0
    if not bad.any():
        # TM4 (spec ★ A3): a pass says how close it came - the sample nearest a limit, and the margin left
        room = np.minimum(np.inf if hi is None else hi - y, np.inf if lo is None else y - lo)
        k = int(np.argmin(room))
        if np.isfinite(room[k]):
            res.update(closest=float(y[k]), closestT=float(t[k]), margin=float(room[k]),
                       near="hi" if hi is not None and (lo is None or hi - y[k] <= y[k] - lo) else "lo")
        return res
    # stretches of consecutive outside samples; a stretch lasts until the next sample inside
    d = np.diff(bad.astype(np.int8))
    starts: List[int] = (np.flatnonzero(d == 1) + 1).tolist()
    ends: List[int] = (np.flatnonzero(d == -1) + 1).tolist()
    if bad[0]:
        starts.insert(0, 0)
    if bad[-1]:
        ends.append(len(y))
    spans: List[List[float]] = []
    outside = 0.0
    for a, b in zip(starts, ends):
        ta = float(t[a])
        tb = float(t[b]) if b < len(t) else float(t[-1])
        outside += tb - ta
        if len(spans) < MAX_SPANS:
            spans.append([ta, tb])
    k = int(np.argmax(np.abs(excess)))
    res.update({"pass": False, "violations": len(starts), "timeOutside": outside, "first": float(t[starts[0]]),
                "last": float(t[ends[-1]]) if ends[-1] < len(t) else float(t[-1]),
                "worst": float(excess[k]), "worstT": float(t[k]), "spans": spans})
    return res
