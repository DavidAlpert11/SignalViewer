"""NC-2: a sensor that froze - a signal that moved from sample to sample, as a measurement does, and from one moment holds
one exact value - or repeats one short pattern - far longer than it ever did before.

What it is not, and how that is told, with no names and no units:
  a step, a state, a held command   does not move from sample to sample to begin with
  a smooth line that arrived        a ramp or a simulated value that reached its target: no noise, it only stops moving;
                                    only a signal that goes up and down between its samples is judged
  a value come to rest, a limit     the held value is the signal's own least or most - or its movement died away before
  a coarse sensor                   repeats its last reading often: its own longest repeat before is the measure
A signal that never moved is constant, not frozen. What is not looked at: a smooth signal (no noise) that stops.

Measured (backend/tests/test_frozen.py; the numbers in docs/dev/WOW_APP.md)."""
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from svcore.holes import usual_step

LONGER = 8.0            # times the longest repeat before it (as many again for the shortest: 25 samples)
LEAST_N = 25            # samples held, at least
LEAST_S = 2.0           # seconds held, at least
LEAST_SHARE = 0.02      # of the recording, at least
BEFORE = 100            # samples that moved before it, at least
MAX_PERIOD = 40         # samples of a pattern that repeats, at most


def _longest_equal(same: np.ndarray) -> int:
    """The longest run of True."""
    if not same.any():
        return 0
    d = np.diff(np.r_[False, same, False].astype(np.int8))
    return int((np.flatnonzero(d == -1) - np.flatnonzero(d == 1)).max())


def _runs(mask: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    d = np.diff(np.r_[False, mask, False].astype(np.int8))
    return np.flatnonzero(d == 1), np.flatnonzero(d == -1)


def _rough(d: np.ndarray) -> float:
    """How often the movement turns round from one move to the next: white noise 0.67, a walk 0.5, a smooth line near 0."""
    up = d[d != 0] > 0                                     # (the signs as flags: a long recording's are not held as numbers twice)
    return float(np.mean(up[1:] != up[:-1])) if len(up) > 20 else 0.0


def _alive(d: np.ndarray, a: int) -> bool:
    """The signal moved as usual right up to sample a (d: the steps between samples; d[a-1] is the last before it)."""
    usual = float(np.median(np.abs(d[:a][d[:a] != 0]))) if (d[:a] != 0).any() else 0.0
    last = np.abs(d[max(0, a - 12):a])
    return usual > 0 and float(np.mean(last)) > 0.3 * usual


def frozen(t: np.ndarray, y: np.ndarray, hole: Optional[np.ndarray] = None) -> List[Dict[str, Any]]:
    """The stretches where the signal froze: [{a, b (times), i, j (samples), value, period (0: one value; else the samples of
    the pattern that repeats), before (the longest hold before, samples), end (it lasts to the recording's end)}].
    `t`, `y`: finite samples in time order. hole[i]: there is a gap in the recording before sample i."""
    n = len(y)
    if n < BEFORE + LEAST_N or not t[-1] > t[0]:
        return []
    step = usual_step(t)                                   # (before the steps of the values: two such arrays are not held at once)
    d = np.diff(y)
    same = d == 0
    if hole is not None:
        same = same & ~hole[1:]
    dur = float(t[-1] - t[0])
    need_s = max(LEAST_S, LEAST_SHARE * dur)
    out: List[Dict[str, Any]] = []
    st, en = _runs(same)                                   # samples st .. en hold one value
    big = np.flatnonzero((en - st + 1 >= LEAST_N) & (t[np.minimum(en, n - 1)] - t[st] >= need_s))
    lo, hi = float(y.min()), float(y.max())
    for k in big[:20]:
        a, b = int(st[k]), int(en[k])
        if a < BEFORE:
            continue
        w = d[:a]
        # (a recording may freeze twice: what an earlier freeze held is not what the signal does by itself)
        for q in out:
            w = np.r_[w[:q["i"]], w[q["j"]:]]
        if np.mean(w != 0) < 0.3 or _rough(w) < 0.3:
            continue
        before = _longest_equal(w == 0) + 1
        v = float(y[a])
        if b - a + 1 < LONGER * before or not lo < v < hi or not _alive(d, a):
            continue
        # rounding noise around zero is a computed value at rest, not a sensor
        if v != 0 and abs(v) <= 1e-9 * max(abs(lo), abs(hi)):
            continue
        out.append({"a": float(t[a]), "b": float(t[b]), "i": a, "j": b, "value": v, "period": 0, "before": before, "end": b >= n - 2})
    if out:
        return out
    p = _pattern(t, y, d, step, need_s)
    return [p] if p else []


def _pattern(t: np.ndarray, y: np.ndarray, d: np.ndarray, step: float, need_s: float) -> Optional[Dict[str, Any]]:
    """The last stretch that repeats one short pattern exactly - a buffer sent again and again - in a signal that never did."""
    n = len(y)
    if n < BEFORE + 6 * MAX_PERIOD or np.mean(d != 0) < 0.3:
        return None
    # looked for at places as far apart as the shortest stretch that would count
    long = max(4 * MAX_PERIOD, int(need_s / step) if step > 0 else 0)
    w = 3 * MAX_PERIOD
    at = np.unique(np.r_[np.arange(BEFORE, n - w, max(1, long // 3)), n - w])
    if len(at) > 600:
        at = at[np.linspace(0, len(at) - 1, 600).astype(int)]
    rows = y[at[:, None] + np.arange(w)]
    alive = np.ptp(rows, axis=1) > 0
    for p in range(2, MAX_PERIOD + 1):
        hit = np.flatnonzero(alive & (rows[:, p:] == rows[:, :-p]).all(axis=1))
        if not len(hit):
            continue
        same = y[p:] == y[:-p]
        k = int(at[hit[0]])
        miss = np.flatnonzero(~same[:k])
        i = int(miss[-1]) + 1 if len(miss) else 0
        after = np.flatnonzero(~same[k:])
        j = min(n - 1, (k + int(after[0]) if len(after) else len(same)) + p - 1)
        if i < BEFORE or t[j] - t[i] < need_s or j - i < 4 * p or _rough(d[:i]) < 0.3:
            return None                                     # it was always so (a wave that fits its samples)
        if np.mean(same[:i - p] if i > p else same[:1]) > 0.5 or _longest_equal(same[:max(1, i - p)]) * LONGER > j - i:
            return None
        return {"a": float(t[i]), "b": float(t[j]), "i": i, "j": j, "value": float(y[i]), "period": p, "before": 1, "end": j >= n - 2}
    return None
