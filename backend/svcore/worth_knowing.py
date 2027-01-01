"""NC-3: what a recording holds that is no fault and still the first thing a person asks about - two finders, each told from
the values alone, each measured (backend/tests/test_worth_knowing.py):

  level   a signal that stood steady at one level, moved to another within a hundredth of the recording, and stayed there
          (a pump's speed changed, a heater switched on), or was on its way for a fifth of it at most (a tank that drained). Not a wave, a walk, a drift, a train of steps, a dip that comes
          back (svcore/overview.py), nor a signal that is stepping all the time.
  units   two signals that hold the same quantity in two units (a temperature in C and one in F): their units are of one
          kind and differ, and once converted they stand and move together.
They are said apart from the findings: nothing is wrong with either."""
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np

from svcore import units

BLOCKS = 200
SIDE = 0.05                # of the recording on each side, at least
SLOW = 0.2                 # of the recording: a change that took longer is a drift
MOST_PAIRS = 3


def level_change(t: np.ndarray, y: np.ndarray) -> Optional[Dict[str, Any]]:
    """The one lasting change of level: {t, before, after, score}, with `until` where it took its time (to a fifth of the
    recording), `apart` (s: how well its beginning is known) and `about` (not to the second); None when there is none, or more than one."""
    n = len(y)
    if n < 100 or len(np.unique(y[::max(1, n // 5000)])) < 8:      # two or three values: a state, a set point, a reading so
        return None                                        # coarse that a slow drift is one step of it
    k = max(3, n // BLOCKS)
    m = n // k
    some = max(1, (1 << 20) // k)                          # blocks at a time: the middles are the same, the copy is small
    med = np.concatenate([np.median(y[a * k:min(a + some, m) * k].reshape(-1, k), axis=1) for a in range(0, m, some)])
    return _at_once(t, y, k, med) or _in_time(t, y, k, med)


def _in_time(t: np.ndarray, y: np.ndarray, k: int, med: np.ndarray) -> Optional[Dict[str, Any]]:
    """A level that went over to another gradually: steady at one, on its way for a fifth of the recording at most, steady at the other."""
    m, side = len(med), max(4, int(SIDE * len(med)))
    if m < 4 * side:
        return None
    la, lb = float(np.median(med[:side])), float(np.median(med[-side:]))
    jump = abs(lb - la)
    if not jump > 1e-6 * float(np.max(np.abs(med))):
        return None
    left, there = np.flatnonzero(np.abs(med - la) > 0.15 * jump), np.flatnonzero(np.abs(med - lb) > 0.15 * jump)
    i, j = int(left[0]), int(there[-1]) + 1                # the first block that left the one, the first that stays at the other
    if i < side or m - j < side or not 0 < j - i <= SLOW * m:
        return None
    # steady against the change, blocks and samples, and on the way it goes one way
    way = np.diff(med[i - 1:j + 1]) * np.sign(lb - la)
    foot = int(0.3 * (j - i))                              # (the first and last of the way are in neither level's own scatter)
    if max(np.ptp(med[:max(side, i - foot)]), np.ptp(med[min(m - side, j + foot):])) > 0.25 * jump or float(way[way < 0].sum()) < -0.1 * jump:
        return None
    a, b = y[:i * k], y[j * k:]
    if max(np.subtract(*np.percentile(a, [95, 5])), np.subtract(*np.percentile(b, [95, 5]))) > 0.5 * jump:
        return None
    t0, t1, apart = _left_and_came(t, y, k, i, j, float(np.sign(lb - la)))
    about = apart > 0.002 * float(t[-1] - t[0])
    if about:                                              # said no finer than it is known
        r = 10.0 ** np.floor(np.log10(apart))
        t0, t1 = float(round(t0 / r) * r), float(round(t1 / r) * r)
    return {"t": t0, "until": t1, "apart": apart, "about": about, "before": float(np.median(med[:i])), "after": float(np.median(med[j:])), "score": 5.0}


def _left_and_came(t: np.ndarray, y: np.ndarray, k: int, i: int, j: int, way: float) -> Tuple[float, float, float]:
    """(the last time it was still at its old level, the first it is at the new one, how well the first is known): each level with its
    own scatter - a temperature that swings by three degrees has not left before it is over them. The order in which two signals
    left is what a person reads there, so the blocks (`k` samples; it is on its way from `i` to `j`) are too coarse for it."""
    w = max(1, k // 10)                                      # (a two-thousandth of the recording: finer, and the noise sets when it left)
    s = np.add.reduceat(y, np.arange(0, len(y) // w * w, w))[:len(y) // w] / w
    far = max(1.0, 0.3 * (j - i))                            # (what was seen is 15 to 85 of its hundred: the rest is beside it)
    a, b = max(4, int((i - far) * k / w)), min(len(s) - 4, int((j + far) * k / w))
    old, new = s[:a], s[b:]
    la, lb = float(np.median(old)), float(np.median(new))
    half = int(np.argmax(way * (s - (la + lb) / 2) > 0))
    still = np.flatnonzero(way * (s[:half] - la) <= float(np.max(way * (old - la))))
    there = half + np.flatnonzero(way * (s[half:] - lb) >= float(np.min(way * (new - lb))))
    at = int(still[-1]) if len(still) else a
    # how long it may have been on its way under that scatter: as it went on from there, over both its sides (a swing may have
    # been at the far one)
    band, more = float(np.max(way * (old - la))), 0.25 * abs(lb - la)
    again = at + int(np.argmax(way * (s[at:] - la) >= band + more))
    hidden = max(1.0, (again - at) * 2 * band / more)
    step = float(np.median(np.diff(t[:10 * w + 1]))) * w
    return float(t[min((at + 1) * w - 1, len(t) - 1)]), float(t[int(there[0]) * w]), hidden * step


def _at_once(t: np.ndarray, y: np.ndarray, k: int, med: np.ndarray) -> Optional[Dict[str, Any]]:
    n, m = len(y), len(med)
    d = np.abs(med[2:] - med[:-2])                         # over two blocks: the change may fall inside one
    i = int(np.argmax(d))
    size = float(d[i])
    side = max(4, int(SIDE * m))
    if not size > 1e-6 * float(np.max(np.abs(y))) or i + 1 < side or m - (i + 1) <= side:
        return None
    rest = np.r_[d[:max(0, i - 2)], d[i + 3:]]
    if size < 5.0 * float(rest.max()):                     # a walk and a wave move by nearly as much elsewhere; a second step too
        return None
    a, b = med[:i], med[i + 3:]
    la, lb = float(np.median(a)), float(np.median(b))
    jump = abs(lb - la)
    # steady on each side against the change, block by block and sample by sample; and it stays: the ends hold the levels
    if jump < 0.7 * size or max(np.ptp(a), np.ptp(b)) > 0.3 * jump:
        return None
    ya, yb = y[:i * k], y[(i + 3) * k:]
    if max(np.subtract(*np.percentile(ya, [95, 5])), np.subtract(*np.percentile(yb, [95, 5]))) > 0.5 * jump:
        return None
    lo, hi = max(0, i * k - k), min(n, (i + 3) * k + k)
    past = np.abs(y[lo:hi] - la) > 0.5 * jump
    stay = np.flatnonzero(~past)
    at = lo + (int(stay[-1]) + 1 if len(stay) else 0)
    # the moment it left its first level, not the middle of the way
    off = ya - np.median(ya)
    noise = max(3 * float(np.median(np.abs(off, out=off), overwrite_input=True)) * 1.4826, 0.05 * jump)
    while at > lo and abs(y[at - 1] - la) > noise:
        at -= 1
    at = min(at, n - 1)
    return {"t": float(t[at]), "before": la, "after": lb, "score": size / max(float(rest.max()), 1e-9 * jump)}


def two_units(sigs: Sequence[Tuple[str, Optional[str], np.ndarray, np.ndarray]]) -> List[Dict[str, Any]]:
    """[(name, unit, time, values)] -> [{a, b, unitA, unitB, apart (in a's unit)}]: b is a's quantity in another unit."""
    out: List[Dict[str, Any]] = []
    have = [(n, u, t, y) for n, u, t, y in sigs if u and units.kind(u) and len(y) >= 50 and np.ptp(y) > 0]
    used: Set[str] = set()
    for i, (na, ua, ta, ya) in enumerate(have):
        for nb, ub, tb, yb in have[i + 1:]:
            c = units.conversion(ub, ua)
            if nb in used or na in used or c is None or units.same_unit(ub, ua) or abs(c[0]) < 1e-12:
                continue
            lo, hi = max(ta[0], tb[0]), min(ta[-1], tb[-1])
            if not hi > lo:
                continue
            g = np.linspace(lo, hi, 400)
            a, raw = np.interp(g, ta, ya), np.interp(g, tb, yb)
            b = raw * c[0] + c[1]
            sa, sb = (float(np.subtract(*np.percentile(v, [95, 5]))) for v in (a, b))
            apart = float(np.median(np.abs(a - b)))
            if not min(sa, sb) > 0 or max(sa, sb) > 3 * min(sa, sb) or apart > 0.2 * max(sa, sb):
                continue
            # they move together, beyond what two slow signals do by chance: the level fits too, and only when converted
            if float(np.corrcoef(a, b)[0, 1]) < 0.93 or float(np.median(np.abs(a - raw))) < 3 * apart:
                continue
            out.append({"a": na, "b": nb, "unitA": ua, "unitB": ub, "apart": apart})
            used.update((na, nb))
            if len(out) >= MOST_PAIRS:
                return out
    return out
