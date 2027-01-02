"""Samples of a track that stand off it by themselves: a place or two in a row, far from where the ones around them go on as before. They are not
the distance between two tracks; they are said beside it, by whose they are and how far off their own track (app/run_nav.py, the map, the report).
What the rule was measured on: docs/dev/reviews/2_0/map_gap_far.md, row B."""
import math
from typing import Any, Callable, Dict, List, Sequence, Tuple, Union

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


BLOCK = 1 << 16              # samples worked on together: in the processor's own memory, and nothing of a million of them is copied


def _off(t: np.ndarray, cols: Sequence[np.ndarray], a: np.ndarray, i: np.ndarray, b: np.ndarray) -> np.ndarray:
    """How far each sample i is from the line through its a and b."""
    f = (t[i] - t[a]) / np.where(t[b] != t[a], t[b] - t[a], 1.0)
    return np.sqrt(sum((y[i] - (y[a] + (y[b] - y[a]) * f)) ** 2 for y in cols))


def _from_neighbours(t: np.ndarray, cols: Sequence[np.ndarray]) -> np.ndarray:
    """How far each sample is from the line between the one before it and the one after it; 0 at the two ends."""
    out = np.zeros(len(t))
    for s in range(1, len(t) - 1, BLOCK):
        e = min(s + BLOCK, len(t) - 1)
        i = np.s_[s:e]
        out[i] = _off(t, cols, np.s_[s - 1:e - 1], i, np.s_[s + 1:e + 1])                                # type: ignore[arg-type]
    return out


def _judges(t: np.ndarray) -> int:
    """Over how many samples of it the judgement takes its median (svcore/nav_judge.py sliding)."""
    step = float(np.median(np.diff(t)))
    n = int(round(WINDOW / step)) if step > 0 else 1
    return n + 1 - n % 2 if n >= 3 else 1


def _quiet_beside(one: np.ndarray, run: int, times: float, least: float) -> np.ndarray:
    """Where `run` samples may be wild ones: one of them is off its neighbours by `least` and by `times` what those two and three away on either side are.
    No more than a sieve for a track of a million samples - in the turn of a simulation every sample is off its neighbours as much as they are of theirs."""
    top = one if run == 1 else np.r_[np.maximum(one[:-1], one[1:]), 0.0]
    may, cut = top > least, top / times
    for k in (2, 3):
        may[k:] &= cut[k:] > one[:-k]
    for k in (run + 1, run + 2):
        may[:-k] &= cut[:-k] > one[k:]
    return np.flatnonzero(may)


def wild(t: np.ndarray, *cols: np.ndarray, least: Union[float, Callable[[], float]] = 0.0) -> np.ndarray:
    """By sample: 0, or how far (m) it stands off its own track, where it is a wild one. Those stand off their place alone (at most FEW in a row, and fewer than the judge's median can see)
    while those around them go on as before: by how far each is from the line between its neighbours, against how far its neighbours are from theirs. None at the first or the last sample:
    nothing shows that the track came back. `least`: nothing under it is one (m; the step the place is written with)."""
    n = len(t)
    out = np.zeros(n)
    if n < 12:
        return out
    y = [np.asarray(c, dtype=np.float64) for c in cols]
    one = _from_neighbours(t, y)
    usual = float(np.median(one[1:-1]))
    for run in range(1, FEW + 1):
        k = _quiet_beside(one, run, TIMES if run == 1 else 2.0, 20 * usual / run)
        k = k[(k >= 1) & (k + run < n)]
        k = k[t[np.minimum(k + run, n - 1)] - t[k - 1] <= WINDOW]
        if not len(k):
            continue
        if 2 * run >= _judges(t):
            break
        a, b = k - 1, k + run
        mine = np.vstack([_off(t, y, a, k + j, b) for j in range(run)])
        # the samples around them, without them: six on either side, as many as there are
        around, seen = np.zeros(len(k)), np.zeros(len(k), dtype=np.int64)
        for d in range(1, 5):
            for i, there in ((a - d, a - d >= 1), (b + d, b + d <= n - 2)):
                np.maximum(around, np.where(there, one[np.clip(i, 0, n - 1)], 0.0), out=around)
                seen += there
        for p, q, r, there in ((a - 1, a, b, a >= 1), (a, b, b + 1, b + 1 < n)):
            np.maximum(around, np.where(there, _off(t, y, np.maximum(p, 0), q, np.minimum(r, n - 1)), 0.0), out=around)
            seen += there
        size = mine.min(axis=0)
        ok = (seen >= 2) & (size > TIMES * around + 20 * usual) & (size > 0.05 * mine.max(axis=0))           # (not a good one beside it)
        if ok.any():
            ok &= size > (least() if callable(least) else least)
        for j in range(run):
            at = k[ok] + j
            out[at] = np.where(out[at] == 0, mine[j][ok], out[at])
    return out


def without(tr: Track, off: np.ndarray) -> Track:
    return [x[off == 0] for x in tr] if off.any() else tr


def _new(tr: Track) -> np.ndarray:
    """Which samples are new places: one held until the next (a slow receiver in a fast table) is one place (reference.fixes)."""
    return np.r_[True, (np.diff(tr[1]) != 0) | (np.diff(tr[2]) != 0)]


def wild_places(tr: Track) -> np.ndarray:
    """By sample: how far a place stands off the track alone, 0 for the others."""
    new, xy = _new(tr), metres_of(tr)
    least = lambda: 3 * step_of(tr[1])                                                                   # noqa: E731
    return wild(tr[0], *xy, least=least) if new.all() else wild(tr[0][new], *(v[new] for v in xy), least=least)[np.cumsum(new) - 1]


def strays(tr: Track, off: np.ndarray) -> List[Dict[str, Any]]:
    """Its wild samples, those side by side as one: {d: how far off its own track, t, n: how many, span: from the sample before them to the one after}"""
    k = np.flatnonzero(off)
    if not len(k):
        return []
    new, t, last = _new(tr), tr[0], len(off) - 1
    return [{"d": float(off[r].max()), "t": float(t[r[np.argmax(off[r])]]), "n": int(new[r].sum()), "span": (float(t[max(0, r[0] - 1)]), float(t[min(last, r[-1] + 1)]))}
            for r in np.split(k, np.flatnonzero(np.diff(k) > 1) + 1)]


EVERY = 600.0               # s: chance leaves one lone sample in so long ...
RARE = 0.01                 # ... and where so many or more would come by chance in fewer of such recordings than this, they are no chance
MANY = 3                    # (and no fewer than these repeat)


def repeats(n: int, long: float) -> bool:
    """Do `n` lone samples in `long` seconds say that something does it again and again? More of them than chance gives (Poisson). The choice of EVERY and
    what it was measured at: docs/dev/reviews/2_0/map_gap_far.md, J1 and J2."""
    lam = max(long, 0.0) / EVERY
    if n < MANY or n <= lam:
        return False
    below = sum(math.exp(k * math.log(lam) - lam - math.lgamma(k + 1)) for k in range(n)) if lam > 0 else 1.0
    return 1.0 - below < RARE


def metres_of(tr: Track) -> Tuple[np.ndarray, np.ndarray]:
    lat0, lon0 = (float(np.median(v[::max(1, len(v) // 1000)])) for v in tr[1:])      # (the middle of them: what they are measured from)
    return metres(tr[1] - lat0, tr[2] - lon0, lat0)


def cleaned(tr: Track) -> Tuple[Track, List[Dict[str, Any]]]:
    """A track without its wild samples, and those (the same track where it has none)."""
    off = wild_places(tr)
    return without(tr, off), strays(tr, off)
