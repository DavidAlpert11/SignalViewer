"""The largest gap between a solution's track and what it is compared with, as the map says it from its first look (MAP M4).

The number is `reference.compare`'s, as the line over the map and the report have it: nothing is worked out again here. What is added are facts
about that number, so that it is not read as more than it is: samples off their place by themselves (said beside the lasting gap, never in it), a
shift of the clock that would take it away, how much of the time the two share, and the height where it is the larger gap.
Never a verdict: how much is much depends on the flight. The rule and what it was measured on: docs/dev/reviews/2_0/map_gap_far.md."""
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import reference as rf
from svcore.holes import holes, inside, longest_step
from svcore.wild import cleaned, metres_of, wild

Track = List[np.ndarray]                                 # [t, lat, lon]
Heights = Tuple[np.ndarray, np.ndarray]                  # (t, m)
STILL = 3.0                 # a height that stands all along: this many times its scatter
LEFT = 1 / 3                # a shift in time is worth saying when it leaves no more of the gap than this
SHIFTS = 30.0               # s either way
SHARED = 0.9                # under it, how much of the time the two share is said


def _shift(a: Track, tr: Track, lag: float) -> Optional[Dict[str, float]]:
    """The shift of the solution's clock that takes the gap to LEFT of itself or less: {s: how late it is (below 0: early), left: the largest gap then}.
    None: there is none, or a place that is off by the same all along would do as well - on a straight way nobody can tell the two."""
    span = min(SHIFTS, 0.25 * float(min(a[0][-1] - a[0][0], tr[0][-1] - tr[0][0])))
    some = [x[:: max(1, len(tr[0]) // 800)] for x in tr]             # (looked for on these; what is said of it is read on all)
    n, e = metres_of([np.r_[x, y] for x, y in zip(a, some)])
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


def _shared(a: Track, tr: Track) -> Tuple[float, bool]:
    """How much of the solution's time (its own holes are no time of it) its distance can be read at, and whether what is missing is for the reference's
    samples being too far apart - not for its being away."""
    t = tr[0]
    if len(t) < 2:
        return 1.0, False
    step = np.diff(t)
    step = np.where(step <= longest_step(t), step, 0.0)
    all_ = float(step.sum())
    share = lambda on: float(step[on[:-1] & on[1:]].sum() / all_) if all_ > 0 else 1.0                    # noqa: E731
    read = share(np.isin(t, rf.apart(a, tr)[0]))
    return read, share((t >= a[0][0]) & (t <= a[0][-1]) & ~inside(holes(a[0]), t)) > read + 0.1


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


def gaps(ref: Dict[str, Any], navs: Sequence[Tuple[Dict, Track]], heights: Optional[Dict[str, Heights]] = None, rows: Optional[List[Dict[str, Any]]] = None,
         found: Optional[Dict[str, Any]] = None, own: Optional[float] = None) -> List[Dict[str, Any]]:
    """`ref`: reference.choose's; `heights`: by name, only of those above one known zero (the reference's with them). `rows`: reference.compare's of these solutions, where
    the recording was asked already, and the `found` it left; `own`: a person's own limit, where it is asked here. Of each solution, the farthest first:
    {name, d, t, lag, scatter, far: [{of: whose, d: off its own track, t, n: samples} - wild ones that are not in the gap], often: whose of them come again and again (they lead), then: reference.compare's, go: the moment of what is named first, shift, shared (None: nearly all), sparse (for the reference's samples being far apart), upright (the heights were compared too), height (None: not the larger one, or not known)}"""
    a = ref["track"]
    if a is None:
        return []
    found = {} if found is None else found
    rows = rows if rows is not None else rf.compare(ref, navs, own=own, found=found)["nav"]
    for o, tr in [(ref["obj"], a), *navs]:
        found.setdefault(o["name"], None)
        found[o["name"]] = found[o["name"]] or cleaned(tr)
    clean = found[ref["obj"]["name"]][0]
    out = []
    for n in rows:
        mine, lag = found[n["name"]][0], float(n.get("lag") or 0.0)
        h, seen = None, False
        names = (ref["obj"]["name"], n["name"])
        if heights and all(x in heights for x in names):
            h = _height(heights[names[0]], heights[names[1]], rf.apart(clean, mine, lag)[0], lag, ref["kind"] != "truth")
            seen = h is not None
            h = h if h and abs(h["max"]) > n["max"] else None
        part, sparse = _shared(clean, mine)
        out.append({"name": n["name"], "d": n["max"], "t": n["t"], "lag": lag, "scatter": n.get("scatter"), "far": n["far"], "often": n["often"], "then": n["then"],
                    "go": next(f["t"] for f in n["far"] if f["of"] == n["often"]) if n["often"] else h["t"] if h and h["all"] is None else n["t"],
                    "shift": _shift(clean, mine, lag), "shared": part if part < SHARED else None, "sparse": sparse and part < SHARED, "upright": seen, "height": h})
    return sorted(out, key=leads)


def leads(q: Dict[str, Any]) -> float:
    """For a sort: the largest first, by the number that is said first."""
    return -max([q["d"], *(f["d"] for f in q["far"] if f["of"] == q["often"])])
