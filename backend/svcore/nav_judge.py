"""Is a navigation solution's error more than the recording itself allows for? One rule for the chain, the line over the map
and the report (owner's decisions of 2026-12-25, G):

  doubt    the median of the error over a sliding WINDOW seconds, its delay taken out, is over TIMES x the median error of
           the vehicle's own GNSS against the same reference, read while that GNSS had a fix;
           or over SIGMAS x the uncertainty the filter itself logged - also while the GNSS was lost;
           or it did not come back after the fix did.
  fact     what it did while the GNSS was lost: how long, and how far the error grew. Drifting then is what every filter does.
  number   with neither a GNSS nor a logged uncertainty nothing says how much is much: the size, and no verdict.

Why the median and why TIMES: a healthy receiver's horizontal error is about Rayleigh - over 1.5 x its median a fifth of the
time. The measured false alarms and the smallest error found are in tests/test_nav_judge.py. A person's own limit beats all
of it and is applied by the callers. Pure numbers, no words."""
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

WINDOW = 5.0                # s, the sliding median: a glitch of a fix or two is no doubt
TIMES = 3.0                 # x the median error of the vehicle's GNSS
SIGMAS = 3.0                # x the filter's own logged uncertainty
LOST = 2.0                  # s without a fix that are worth saying
JOIN = 3.0                  # s: two losses closer than this are one (a receiver on the edge flickers)
RETURN = 10.0               # s a filter has to come back once the fix has, or as long as the loss was when that is longer

Span = Tuple[float, float]


def sliding(t: np.ndarray, d: np.ndarray, window: float = WINDOW) -> np.ndarray:
    """The median of `d` over `window` seconds centred on each sample (shorter at the two ends: half of it at least)."""
    import pandas as pd
    if len(d) < 3:
        return np.asarray(d, dtype=np.float64)
    step = float(np.median(np.diff(t)))
    n = max(1, int(round(window / step))) if step > 0 else 1
    if n < 3:
        return np.asarray(d, dtype=np.float64)
    return pd.Series(d).rolling(n + 1 - n % 2, center=True, min_periods=n // 2 + 1).median().to_numpy()


def joined(spans: Sequence[Span], gap: float = JOIN, least: float = LOST) -> List[Span]:
    out: List[List[float]] = []
    for a, b in sorted(spans):
        if out and a - out[-1][1] <= gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out if b - a >= least]


def _within(t: np.ndarray, spans: Sequence[Span]) -> np.ndarray:
    k = np.zeros(len(t), dtype=bool)
    for a, b in spans:
        k |= (t >= a) & (t <= b)
    return k


def _over(t: np.ndarray, d: np.ndarray, bad: np.ndarray) -> List[Dict[str, float]]:
    edge = np.flatnonzero(np.diff(np.r_[0, bad.astype(np.int8), 0]))
    out = []
    for a, b in zip(edge[::2], edge[1::2]):
        k = a + int(np.nanargmax(d[a:b]))
        out.append({"t0": float(t[a]), "t1": float(t[b - 1]), "peak": float(d[k]), "tPeak": float(t[k])})
    return out


def judge(t: np.ndarray, d: np.ndarray, base: Optional[float] = None, lost: Sequence[Span] = (), sigma: Optional[np.ndarray] = None,
          step: float = 0.0) -> Dict[str, Any]:
    """`d`: the error against the reference at `t` (its size). `base`: the median error of the vehicle's GNSS with a fix, None:
    no receiver to compare with. `lost`: when it had none. `sigma`: the solution's own uncertainty at `t` (NaN: none then).
    `step`: what the position is written to - nothing under three of them is an error.

    {verdict: "doubt" | "ok" | None (nothing to judge by), by: "gnss" | "sigma" | None (a caller may add "own" and "others"), spans, max, tMax, maxIn (the largest inside the spans), limit, k (how many
    times the yardstick at its worst), lost: [{t0, t1, dur, from, grew, back: True | False | None (not known: the recording ended first, or it was out already)}]}"""
    ok = np.isfinite(t) & np.isfinite(d)
    t, d = t[ok], np.abs(d[ok])
    if sigma is not None:
        sigma = np.asarray(sigma, dtype=np.float64)[ok]
        if not (np.isfinite(sigma) & (sigma > 0)).any():
            sigma = None
    out: Dict[str, Any] = {"verdict": None, "by": None, "spans": [], "limit": None, "k": None, "lost": [], "max": None, "tMax": None, "maxIn": None}
    if len(t) < 20:
        return out
    i = int(np.argmax(d))
    out.update(max=float(d[i]), tMax=float(t[i]))
    m = sliding(t, d)
    lost = [(max(a, float(t[0])), min(b, float(t[-1]))) for a, b in lost if b > t[0] and a < t[-1]]
    limit = max(TIMES * base, 3.0 * step) if base is not None else None
    allowed = np.full(len(t), np.inf)
    if limit is not None:
        allowed[:] = limit
        for a, b in lost:                                # the loss, and the time a filter needs to come back after it
            allowed[(t >= a) & (t <= b + max(RETURN, b - a))] = np.inf
    over = m > allowed
    spans = _over(t, m, over)
    if limit is not None and spans:
        w = max(spans, key=lambda s: s["peak"])
        out.update(by="gnss", k=w["peak"] / (base or limit))
    if sigma is not None:
        s3 = np.where(np.isfinite(sigma) & (sigma > 0), np.maximum(SIGMAS * sigma, 3.0 * step), np.inf)
        more = _over(t, m, m > s3)
        if more:
            r = np.where(m > s3, m / np.where(sigma > 0, sigma, np.inf), 0.0)
            if not spans:
                out.update(by="sigma", k=float(np.nanmax(r)))
            over = over | (m > s3)
            spans = _over(t, m, over)
    out["limit"] = limit
    out["spans"] = spans
    out["maxIn"] = float(max(d[_within(t, [(s["t0"], s["t1"])])].max() for s in spans)) if spans else None
    for a, b in lost:
        k = _within(t, [(a, b + 1.0)])
        if not k.any():
            continue
        after = (t > b + max(RETURN, b - a))
        i0 = max(0, int(np.searchsorted(t, a)) - 1)
        start, before = m[i0], bool(over[i0])             # already out when the fix went: that is no failure to come back
        grew = float(d[k].max())
        nxt = [x for x, _y in lost if x > b]
        until = min(nxt) if nxt else np.inf               # another loss before the time was up: nothing can be said of the return
        seen = after & (t < until)
        lim = limit if limit is not None else None
        back: Optional[bool] = None
        if seen.any() and not before and (lim is not None or sigma is not None):
            j = int(np.flatnonzero(seen)[0])
            back = not bool(over[j])
        out["lost"].append({"t0": a, "t1": b, "dur": b - a, "from": float(start), "grew": grew, "back": back})
    if limit is not None or sigma is not None:
        out["verdict"] = "doubt" if spans else "ok"
    return out


def steady(t: np.ndarray, e: np.ndarray) -> Optional[float]:
    """A signed error that stands on one side of the reference nearly all the time, beyond seven times its own scatter: its
    size. A note, never a doubt by itself (a lever arm, a compass turned in its bracket)."""
    e = e[np.isfinite(e) & np.isfinite(t)]
    if len(e) < 20:
        return None
    mid = float(np.median(e))
    scatter = 1.4826 * float(np.median(np.abs(e - mid)))
    return abs(mid) if mid and abs(mid) > 7.0 * scatter and float(np.mean(np.sign(e) == np.sign(mid))) > 0.99 else None


def unlike(size: Sequence[float], doubt: Sequence[Optional[bool]]) -> List[bool]:
    """Which of several runs of one mission to open: not all that are in doubt when most are (that is what they share, said
    once), but the ones unlike the others - in doubt while most are not, or farther out than the others' own spread
    (svcore/apart.outliers, on the far side)."""
    from svcore.apart import outliers
    n = len(size)
    known = [q for q in doubt if q is not None]
    shared = len(known) > 0 and 2 * sum(map(bool, known)) > n
    far = [i for i in outliers(list(size)) if size[i] > float(np.median(size))]
    return [(bool(doubt[i]) and not shared) or i in far for i in range(n)]
