"""An error that left its place and did not come back: a height estimate that rises from 0.2 m to 10 m off its reference in twenty
seconds and stays there. No single sample of it is a jump and nothing says how much is much, but it is not how the first part
of the recording went - a fact, with no verdict.

It is read of an ERROR (a solution less its reference, a response less its command), as the middles of PARTS parts of the recording:
the first of them lie together; the last ones all lie on one side, TIMES what the first ever differed by; between them it went
over. One that wanders - every filter's error does - comes back, or its first part had wandered as far. Measured in
tests/test_drift.py and tools/recordings (variants.py, `slow_drift`)."""
from typing import Any, Dict, Optional

import numpy as np

PARTS = 40
TIMES = 4.0                 # what it stands off by, in the farthest the calm part went from its middle
CALM = 6                    # parts, at least, that it was calm for before
STAYS = 4                   # parts, at least, that it stays for


def left_and_stayed(t: np.ndarray, e: np.ndarray, least: float = 0.0) -> Optional[Dict[str, Any]]:
    """{still: it was still growing when the recording ended, t0, t1: between which it went over, before, after: its middle then and from then on (signed), times} or None. `least`: the
    smallest change worth a word."""
    ok = np.isfinite(t) & np.isfinite(e)
    t, e = np.asarray(t, dtype=np.float64)[ok], np.asarray(e, dtype=np.float64)[ok]
    if len(t) < 10 * PARTS or not t[-1] > t[0]:
        return None
    at = np.array_split(np.arange(len(t)), PARTS)
    m = np.array([np.median(e[p]) for p in at])
    after = float(np.median(m[-STAYS:]))
    start = float(np.median(m[:CALM]))
    gone = np.abs(m - start) > 0.6 * abs(after - start)
    if not gone[-1] or after == start:
        return None
    back = np.flatnonzero(~gone)
    r = int(back[-1]) + 1 if len(back) else 0                 # from here on it never came back
    near = np.flatnonzero(np.abs(m[:r] - start) <= 0.2 * abs(after - start))
    if not len(near) or PARTS - r < STAYS:
        return None
    s = int(near[-1]) + 1                                    # the calm before it: up to the last part that was near
    if s < CALM:
        return None
    before = float(np.median(m[:s]))
    wide = float(np.max(np.abs(m[:s] - before)))
    step = after - before
    if abs(step) < max(TIMES * wide, least) or np.any(np.sign(m[r:] - before) != np.sign(step)):
        return None
    # the noise of its samples, and not only of its middles: a change nobody could see in the plot is none
    scatter = 1.4826 * float(np.median(np.abs(e[: at[s - 1][-1] + 1] - before)))
    if abs(step) < 2.0 * scatter:
        return None
    k = max(1, len(at[0]) // 4)
    run = np.convolve(np.r_[np.full(k, e[0]), e, np.full(k, e[-1])], np.ones(2 * k + 1) / (2 * k + 1), "valid")
    share = (run - before) / step
    lo, hi = int(at[max(0, s - 1)][0]), int(at[min(PARTS - 1, r + 1)][-1])
    first = np.flatnonzero(share[lo:hi + 1] <= max(0.1, min(0.3, 1.5 * wide / abs(step))))
    there = np.flatnonzero(share[lo:hi + 1] >= 0.8)
    a = lo + (int(first[-1]) if len(first) else 0)
    b = lo + int(there[there > a - lo][0]) if len(there[there > a - lo]) else hi
    b = max(a, b)
    # one that grew at the same rate from the beginning never left anything; one that grows to the end did not stay
    slope = abs(float(np.polyfit(np.arange(s), m[:s], 1)[0])) if s > 2 else 0.0
    if slope * 3.0 > 0.8 * abs(step) / max(1e-9, (t[b] - t[a]) / (t[-1] - t[0]) * PARTS):
        return None
    still = (m[-1] - m[-STAYS - 1]) * np.sign(step) > 0.15 * abs(step)
    if still:
        after, b = float(m[-1]), len(t) - 1
    return {"still": bool(still), "t0": float(t[a]), "t1": float(t[b]), "before": before, "after": after, "times": abs(step) / max(wide, 0.05 * abs(step))}
