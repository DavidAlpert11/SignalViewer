"""The largest gap between a solution's track and what it is compared with, as the map says it from its first look (MAP M4).

The number is `reference.compare`'s, as the line over the map and the report have it: nothing is worked out again here. What is added are facts
about that number, so that it is not read as more than it is: samples off their place by themselves (said beside the lasting gap, never in it), a
shift of the clock that would take it away, how much of the time the two share, and the height where it is the larger gap.
Never a verdict: how much is much depends on the flight. The rule and what it was measured on: docs/dev/reviews/2_0/map_gap_far.md."""
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import reference as rf
from svcore.holes import longest_step
from svcore.nav_judge import WINDOW

Track = List[np.ndarray]                                 # [t, lat, lon]
Heights = Tuple[np.ndarray, np.ndarray]                  # (t, m)
FEW = 2                     # a place in so many samples only is wild, longer it is a gap - and where they are seconds apart too (nav_judge.WINDOW: a glitch)
TIMES = 5.0                 # ... this many times what its neighbours do
STILL = 3.0                 # a height that stands all along: this many times its scatter
LEFT = 1 / 3                # a shift in time is worth saying when it leaves no more of the gap than this
SHIFTS = 30.0               # s either way
SHARED = 0.9                # under it, how much of the time the two share is said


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


def _without(tr: Track, off: np.ndarray) -> Track:
    return [x[off == 0] for x in tr] if off.any() else tr


def _new(tr: Track) -> np.ndarray:
    """Which samples are new places: one held until the next (a slow receiver in a fast table) is one place (reference.fixes)."""
    return np.r_[True, (np.diff(tr[1]) != 0) | (np.diff(tr[2]) != 0)]


def _wild(tr: Track) -> np.ndarray:
    new, xy = _new(tr), _metres(tr)
    return wild(tr[0][new], *(v[new] for v in xy), least=3 * rf.step_of(tr[1]))[np.cumsum(new) - 1]


def _stray(tr: Track, off: np.ndarray) -> List[Dict[str, Any]]:
    """Its wild samples, those side by side as one: {d: how far off its own track, t, n: how many}"""
    k, new = np.flatnonzero(off), _new(tr)
    runs = np.split(k, np.flatnonzero(np.diff(k) > 1) + 1) if len(k) else []
    return [{"d": float(off[r].max()), "t": float(tr[0][r[np.argmax(off[r])]]), "n": int(new[r].sum())} for r in runs]


def _metres(tr: Track) -> Tuple[np.ndarray, np.ndarray]:
    from svcore.chain import _local
    return _local(float(np.median(tr[1])), float(np.median(tr[2])), tr[1], tr[2])


def _shift(a: Track, tr: Track, lag: float) -> Optional[Dict[str, float]]:
    """The shift of the solution's clock that takes the gap to LEFT of itself or less: {s: how late it is (below 0: early), left: the largest gap then}.
    None: there is none, or a place that is off by the same all along would do as well - on a straight way nobody can tell the two."""
    span = min(SHIFTS, 0.25 * float(min(a[0][-1] - a[0][0], tr[0][-1] - tr[0][0])))
    some = [x[:: max(1, len(tr[0]) // 800)] for x in tr]             # (looked for on these; what is said of it is read on all)
    n, e = _metres([np.r_[x, y] for x, y in zip(a, some)])
    k = len(a[0])

    def most(s: float) -> float:
        at = some[0] - s
        in_ = (at >= a[0][0]) & (at <= a[0][-1])
        d = np.hypot(n[k:] - np.interp(at, a[0], n[:k]), e[k:] - np.interp(at, a[0], e[:k]))[in_]
        return float(np.percentile(d, 95)) if len(d) >= max(10, 0.5 * len(at)) else np.inf
    grid = np.arange(-span, span + 1e-9, 0.25)
    m = np.array([most(s) for s in grid])
    if not np.isfinite(m).any():
        return None
    good = np.flatnonzero(m <= 1.2 * float(m.min()) + 0.5)          # (round and round: a lap later does as well - the nearest)
    near = good[int(np.argmin(np.abs(grid[good])))]
    while 0 < near < len(m) - 1 and min(m[near - 1], m[near + 1]) < m[near]:
        near += 1 if m[near + 1] < m[near - 1] else -1
    s, h = float(grid[near]), 0.25
    while h > 0.01:                                      # (the curve is a V there)
        h /= 2
        s = min((s - h, s, s + h), key=most)
    if abs(s - lag) < 0.1:
        return None
    t, dn, de = rf.offsets(a, tr, s)
    t0, n0, e0 = rf.offsets(a, tr)
    both = np.isin(t0, t)                                # (a shift leaves some of the track without a partner: what went with it is not explained by it)
    if not both.any() or np.hypot(n0, e0).max() > 2 * np.hypot(n0[both], e0[both]).max():
        return None
    left, size = float(np.hypot(dn, de).max()), float(np.hypot(n0[both], e0[both]).max())
    fixed = float(np.hypot(n0 - np.median(n0), e0 - np.median(e0)).max())
    return {"s": s, "left": left} if left <= LEFT * size and fixed > max(1.5 * left, LEFT * size) else None


def _shared(a: Track, tr: Track) -> float:
    """How much of the solution's time (its own holes are no time of it) the two have a place in."""
    t = tr[0]
    if len(t) < 2:
        return 1.0
    step = np.diff(t)
    step = np.where(step <= longest_step(t), step, 0.0)
    both = np.isin(t, rf.apart(a, tr)[0])
    all_ = float(step.sum())
    return float(step[both[:-1] & both[1:]].sum() / all_) if all_ > 0 else 1.0


def _height(a: Heights, b: Heights, both: np.ndarray, lag: float, receiver: bool = False) -> Optional[Dict[str, Any]]:
    """The solution's height from the reference's at the times `both` have a place: {max, t, all: what it is all along, or None}.
    `receiver`: the reference is one - as with its place, read at its own samples, one of them alone is its noise, and a height within what is usual between
    the two is no gap (reference.compare's rule): None."""
    (ta, ha), (tb, hb) = ([np.asarray(v, dtype=np.float64) for v in q] for q in (a, b))
    oka, okb = np.isfinite(ta) & np.isfinite(ha), np.isfinite(tb) & np.isfinite(hb) & np.isin(tb, both)
    if oka.sum() < 20 or okb.sum() < 20:
        return None
    (ta, ha), (tb, hb) = (ta[oka], ha[oka]), (tb[okb], hb[okb])
    wa, wb = (wild(t, h, least=3 * rf.step_of(h, 1.0)) > 0 for t, h in ((ta, ha), (tb, hb)))
    if receiver:
        own = np.r_[True, np.diff(ha) != 0]
        t, h = ta[own & ~wa], ha[own & ~wa]
        k = (t >= tb[0]) & (t <= tb[-1])
        t, d = t[k], np.interp(t[k], tb[~wb], hb[~wb]) - h[k]
        if len(d) < 20:
            return None
        d = np.median(np.lib.stride_tricks.sliding_window_view(np.r_[d[0], d, d[-1]], 3), axis=1)
        mid = float(np.median(d))
        if np.abs(d).max() <= rf.STANDS * rf._quiet(t, np.abs(d)) and np.abs(d - mid).max() * STILL > abs(mid):
            return None
    else:
        t, d = tb[~wb], hb[~wb] - np.interp(tb[~wb] - lag, ta[~wa], ha[~wa])
    i, mid = int(np.argmax(np.abs(d))), float(np.median(d))
    still = float(np.percentile(np.abs(d - mid), 95)) * STILL <= abs(mid) and abs(d[i]) <= 1.5 * abs(mid)
    return {"max": float(d[i]), "t": float(t[i]), "all": mid if still else None}


def gaps(ref: Dict[str, Any], navs: Sequence[Tuple[Dict, Track]], heights: Optional[Dict[str, Heights]] = None) -> List[Dict[str, Any]]:
    """`ref`: reference.choose's; `heights`: by name, only of those above one known zero (the reference's with them). Of each solution, the farthest first:
    {name, d, t, lag, scatter, far: [{of: whose, d: off its own track, t, n: samples} - wild ones farther out than the gap], shift, shared (None: nearly all), upright (the heights were compared too), height (None: not the larger one, or not known)}"""
    a = ref["track"]
    if a is None:
        return []
    off = _wild(a)
    clean = _without(a, off)
    solved = {o["name"]: (tr, _wild(tr)) for o, tr in navs}
    got = rf.compare({**ref, "track": clean}, [(o, _without(*solved[o["name"]])) for o, _tr in navs])
    out = []
    for n in got["nav"]:
        tr, gone = solved[n["name"]]
        mine, lag = _without(tr, gone), float(n.get("lag") or 0.0)
        far = [{"of": who, **q} for who, q in [*((n["name"], q) for q in _stray(tr, gone)), *((ref["obj"]["name"], q) for q in _stray(a, off))] if q["d"] > n["max"]]
        h, seen = None, False
        names = (ref["obj"]["name"], n["name"])
        if heights and all(x in heights for x in names):
            h = _height(heights[names[0]], heights[names[1]], rf.apart(clean, mine, lag)[0], lag, ref["kind"] != "truth")
            seen = h is not None
            h = h if h and abs(h["max"]) > n["max"] else None
        part = _shared(clean, mine)
        out.append({"name": n["name"], "d": n["max"], "t": n["t"], "lag": lag, "scatter": n.get("scatter"), "far": sorted(far, key=lambda q: -q["d"]),
                    "shift": _shift(clean, mine, lag), "shared": part if part < SHARED else None, "upright": seen, "height": h})
    return sorted(out, key=lambda q: -q["d"])
