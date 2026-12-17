"""IV5: where did two runs part - which signals came apart first, and in what order, read from the recordings.

Two runs of one system (an input parameter changed between them), lined up in time. For every signal both have, the
difference A - B on the union of both runs' own samples (every sample counts: the largest difference between two
piecewise-linear curves is at a sample of one of them - compare.py, C1); an angle is unwrapped before it is resampled
and its difference taken the short way round. Each signal's threshold comes from its own noise and its own range:

    threshold = max(k x sqrt(noise_A^2 + noise_B^2), floor x range)

noise: each run's own (`_noise`: compare.sample_noise of its changes - steps, slopes and curves left out); range: the larger of
the two runs' ranges over the whole overlap (an angle: at most one turn). The noise part keeps a noisy recording's noise
from counting; the range part keeps a noise-free simulation's last digits (solver, rounding when written) from counting.
Both are read on the whole overlap, so a signal's threshold is the same whatever range is looked at.

A signal PARTS at the first sample from which |A - B| stays above its threshold for `persist` samples in a row (as What
changed's first change, `firstchange.first_change`). Signals that never part are *same*; constant ones, clocks and
counters are left out with the reason (`firstchange.uninformative`), a constant that differs between the runs (a
parameter written as a column) with both values.

Earlier is a candidate, not a cause: where the runs parted shows how a change spread, not what caused it.
"""
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.compare import _grid, _on, _union, _wrap, angle_period, sample_noise
from svcore.decimate import minmax_decimate
from svcore.firstchange import clusters, lag, uninformative

Series = Tuple[np.ndarray, np.ndarray]
CHAIN_MAX = 10          # the earliest ranked signals whose differences are lined up against each other (a lag each pair)
LAG_POINTS = 20000      # a difference resampled for the lag (firstchange.lag works on at most this many points)


def _f(a) -> np.ndarray:
    return np.asarray(a, dtype=np.float64)


def _r(v: float) -> Optional[float]:
    return float(f"{v:.6g}") if np.isfinite(v) else None


def _noise(y: np.ndarray) -> float:
    """A run's own noise: `compare.sample_noise` of its sample-to-sample CHANGES. sample_noise on the values reads a
    smooth signal's slope as noise (a sampled sine "has" noise of about its step x its slope); on the changes only the
    curvature is left, small at any rate a recording is made at. The second difference of white noise of std s has std
    sqrt(6) s, and sample_noise divides by sqrt(2): hence the sqrt(3)."""
    n = sample_noise(np.diff(y[np.isfinite(y)]))
    return float(n) / np.sqrt(3.0) if n else 0.0


def threshold(ya: np.ndarray, yb: np.ndarray, va: np.ndarray, vb: np.ndarray, period: Optional[float],
              k: float, floor: float) -> Tuple[float, float, float]:
    """(threshold, noise, range) of one signal: `ya` / `yb` each run's own samples in the overlap (the noise), `va` /
    `vb` both on the common grid (the range; an angle already unwrapped)."""
    noise = float(np.hypot(_noise(ya), _noise(yb)))
    spans = [float(np.ptp(v[np.isfinite(v)])) for v in (va, vb) if np.isfinite(v).any()]
    rng = max(spans) if spans else 0.0
    if period:
        rng = min(rng, period)
    thr = max(k * noise, floor * rng)
    if thr <= 0:            # neither noise nor range (a constant against a constant): any difference counts
        mag = float(np.nanmax(np.abs(np.r_[va, vb]))) if np.isfinite(np.r_[va, vb]).any() else 0.0
        thr = max(mag * 1e-9, 1e-12)
    return thr, noise, rng


def first_run(over: np.ndarray, i0: int, i1: int, persist: int) -> Optional[int]:
    """The first index in [i0, i1) where `over` holds for `persist` samples in a row (fewer when the stretch is shorter;
    a run that starts inside the stretch may end after it)."""
    if i1 <= i0:
        return None
    need = max(1, min(persist, len(over) - i0))
    seg = over[i0:min(len(over), i1 + need - 1)].astype(np.int32)
    if len(seg) < need:
        return None
    run = np.convolve(seg, np.ones(need, dtype=np.int32), "valid")
    hits = np.flatnonzero(run[:i1 - i0] >= need)
    return i0 + int(hits[0]) if len(hits) else None


def heat_row(u: np.ndarray, ratio: np.ndarray, c0: float, c1: float, cols: int) -> List[Optional[float]]:
    """|A - B| / threshold in `cols` equal columns of [c0, c1]: the LARGEST in each column, over every sample in it
    (never a stride: a one-sample spike shows); None for a column with no sample."""
    out: List[Optional[float]] = [None] * cols
    m = (u >= c0) & (u <= c1) & np.isfinite(ratio)
    if not m.any() or c1 <= c0:
        return out
    uu, rr = u[m], ratio[m]
    b = np.minimum(((uu - c0) / (c1 - c0) * cols).astype(np.int64), cols - 1)
    starts = np.flatnonzero(np.r_[True, b[1:] != b[:-1]])          # u is sorted: each column is one stretch
    peaks = np.maximum.reduceat(rr, starts)
    for j, p in zip(b[starts], peaks):
        out[int(j)] = float(f"{p:.4g}")
    return out


def spark(t: np.ndarray, y: np.ndarray, c0: float, c1: float, n: int) -> Dict[str, List[Optional[float]]]:
    """A small picture of one run's signal in [c0, c1]: min / max per bucket of its own samples (decimate.py's)."""
    i0, i1 = np.searchsorted(t, c0, "left"), np.searchsorted(t, c1, "right")
    x, v = minmax_decimate(t[i0:i1], y[i0:i1], max(4, n))
    return {"t": [float(f"{a:.9g}") for a in x], "y": [_r(float(b)) for b in v]}


def part_one(a: Series, b: Series, name: str, r0: float, r1: float, *, span0: Optional[float] = None,
             event: Optional[float] = None, k: float = 4.0, floor: float = 0.01, persist: int = 3,
             cols: Tuple[float, float, int] = (0.0, 1.0, 0), spark_n: int = 120) -> Dict:
    """One signal of both runs (A already on B's clock). [r0, r1]: the range looked at; `span0`: a span's start - a
    signal parted before it and still apart there is "already", else it is looked for from `span0` on; `event`: a
    moment (the difference there is given). `cols`: the heat map's columns (c0, c1, n); `spark_n`: the A-over-B
    picture's points. status: parted / already / same / skip / nodata."""
    ta, ya = _f(a[0]), _f(a[1])
    tb, yb = _f(b[0]), _f(b[1])
    out: Dict = {"name": name, "status": "nodata"}
    if len(ta) < 2 or len(tb) < 2:
        return out
    lo, hi = max(float(ta[0]), float(tb[0])), min(float(ta[-1]), float(tb[-1]))
    if hi <= lo:
        return out
    ka, kb = uninformative(ta, ya, lo, hi), uninformative(tb, yb, lo, hi)
    if ka == kb == "constant":
        va0, vb0 = float(ya[np.searchsorted(ta, lo)]), float(yb[np.searchsorted(tb, lo)])
        same = abs(va0 - vb0) <= 1e-9 * max(1.0, abs(va0), abs(vb0))
        return {**out, "status": "skip", "skip": "constant" if same else "constantDiffers", "a": va0, "b": vb0}
    for kind in ("counter", "heartbeat"):
        if kind in (ka, kb):
            return {**out, "status": "skip", "skip": kind}
    period = angle_period(name, [ya, yb])
    u = _union(_grid(ta, lo, hi), _grid(tb, lo, hi))
    va, vb = _on(u, ta, ya, "linear", period), _on(u, tb, yb, "linear", period)
    d = _wrap(va - vb, period) if period else va - vb
    inA, inB = (ta >= lo) & (ta <= hi), (tb >= lo) & (tb <= hi)
    thr, noise, rng = threshold(ya[inA], yb[inB], va, vb, period, k, floor)
    ratio = np.abs(d) / thr
    over = ratio > 1.0
    dts = [float(np.median(np.diff(x))) for x in (ta, tb)]
    rate = 1.0 / max(dts) if max(dts) > 0 else 0.0                 # the coarser of the two
    out.update(status="same", threshold=thr, noise=noise, range=rng, rate=rate, overlap=[lo, hi],
               **({"period": period} if period else {}))
    i_end = int(np.searchsorted(u, r1, "right"))                  # samples up to the range's end
    i_beg = int(np.searchsorted(u, r0, "left"))
    if i_end <= i_beg:
        out["status"] = "nodata"
        return out
    i = first_run(over, 0 if span0 is not None else i_beg, i_end, persist)
    if span0 is not None and i is not None and u[i] < span0:
        j0 = int(np.searchsorted(u, span0, "left"))
        if j0 < len(u) and over[j0]:
            out.update(status="already", t=float(u[i]), up=bool(d[i] > 0))
            i = None
        else:                                                     # parted and came back: looked for again in the span
            i = first_run(over, j0, i_end, persist)
    if i is not None:
        out.update(status="parted", t=float(u[i]), up=bool(d[i] > 0), stay=float(over[i:i_end].mean()))
    # the size of the difference: at the range's end, at its largest in the range, at the event
    rr = ratio[i_beg:i_end]
    fin = np.isfinite(rr)
    if fin.any():
        j = i_beg + int(np.nanargmax(np.where(fin, rr, -np.inf)))
        out["peak"] = {"t": float(u[j]), "d": _r(float(d[j])), "ratio": _r(float(ratio[j]))}
        e = i_beg + int(np.flatnonzero(fin)[-1])
        out["atEnd"] = {"t": float(u[e]), "d": _r(float(d[e])), "ratio": _r(float(ratio[e]))}
    if event is not None and lo <= event <= hi:
        dv = float(np.interp(event, u, d))
        out["atEvent"] = {"d": _r(dv), "ratio": _r(abs(dv) / thr)}
    c0, c1, n = cols
    if n > 0:
        out["heat"] = heat_row(u, ratio, c0, c1, n)
        out["sparkA"], out["sparkB"] = spark(ta, ya, c0, c1, spark_n), spark(tb, yb, c0, c1, spark_n)
    if out["status"] == "parted":            # kept for the chain (removed before the answer): the difference, resampled
        g = np.linspace(u[0], u[i_end - 1], min(LAG_POINTS, i_end))
        out["_diff"] = (g, np.interp(g, u[:i_end], np.where(np.isfinite(d[:i_end]), d[:i_end], 0.0)))
    return out


def two_humps(curve: Dict, near: float = 0.9, dip: float = 0.7) -> bool:
    """Another shift matches almost as well (`near` of the best) AND the match falls (below `dip` of the best) between
    the two: a periodic shape, the lag not one number. firstchange.lag's own `ambiguous` counts any far local peak, and
    the difference of a slow signal has a broad hump with the noise's small peaks on it - one lag all the same."""
    r = np.abs(_f(curve.get("r", [])))
    if len(r) < 3:
        return False
    k = int(np.argmax(r))
    best = float(r[k])
    for i in np.flatnonzero(r >= near * best):
        lo, hi = sorted((int(i), k))
        if hi - lo > 1 and float(r[lo:hi + 1].min()) < dip * best:
            return True
    return False


def chain(ranked: List[Dict], r1: float, min_r: float = 0.5) -> Dict:
    """Signals that part at a steady lag with a similar shape: the difference of each of the earliest CHAIN_MAX ranked
    signals against each later one (`firstchange.lag`, the lag between two signals): an edge p -> q when q's difference
    follows p's (a positive lag, a match of `min_r` or more, no other shift as good). Each signal `follows` the latest
    earlier one it has an edge from - the chain. "Follows", never "is caused by"."""
    nodes = [x for x in ranked if "_diff" in x][:CHAIN_MAX]
    edges: List[Dict] = []
    for j, p in enumerate(nodes):
        for q in nodes[j + 1:]:
            gap = q["t"] - p["t"]
            if gap <= 0:
                continue
            (tp, dp), (tq, dq) = p["_diff"], q["_diff"]
            w0 = p["t"] - max(gap, 1.0 / max(p["rate"], 1e-9) * 10)
            room = r1 - w0
            res = lag(tp, dp, tq, dq, w0, r1, max_lag=min(room / 2, max(4 * gap, room / 8)))
            lg, rr, curve = res.get("lag"), res.get("r"), res.get("curve")
            if (res.get("status") == "ok" and isinstance(lg, float) and isinstance(rr, float) and lg > 0 and abs(rr) >= min_r
                    and isinstance(curve, dict) and not two_humps(curve)):
                edges.append({"a": p["name"], "b": q["name"], "lag": lg, "r": rr})
    for q in nodes:
        into = [e for e in edges if e["b"] == q["name"]]
        if into:
            e = max(into, key=lambda e: next(x["t"] for x in nodes if x["name"] == e["a"]))
            q["follows"] = {"name": e["a"], "lag": e["lag"], "r": e["r"]}
    return {"nodes": [x["name"] for x in nodes], "edges": edges}


def divergence(pairs: Sequence[Tuple[str, Series, Series]], r0: float, r1: float, *, span0: Optional[float] = None,
               event: Optional[float] = None, k: float = 4.0, floor: float = 0.01, persist: int = 3, cols: int = 400,
               spark_n: int = 120) -> Dict:
    """Every pair (name, A on B's clock, B) looked at in [r0, r1] (`part_one`); the parted ones ranked by when they
    parted, ties within three of the coarser sample period grouped (`firstchange.clusters`), the chain. The heat map's
    columns cover [r0, r1]."""
    items = [part_one(a, b, name, r0, r1, span0=span0, event=event, k=k, floor=floor, persist=persist,
                      cols=(r0, r1, cols), spark_n=spark_n) for name, a, b in pairs]
    ranked = sorted((x for x in items if x["status"] == "parted"), key=lambda x: (x["t"], x["name"]))
    # firstchange's clusters with no share of the window: only the sample period decides a tie
    cl = clusters([{"status": "changed", "t": x["t"], "rate": x["rate"], "id": x["name"]} for x in ranked], r0, r1, r0, 0.0)
    for n, c in enumerate(cl):
        for nm in c["ids"]:
            next(x for x in ranked if x["name"] == nm)["group"] = n
    ch = chain(ranked, r1)
    for x in items:
        x.pop("_diff", None)
    return {
        "ranked": ranked,
        "already": sorted((x for x in items if x["status"] == "already"), key=lambda x: x["t"]),
        "same": [x for x in items if x["status"] == "same"],
        "skipped": [{kk: x[kk] for kk in ("name", "skip", "a", "b") if kk in x} for x in items if x["status"] == "skip"],
        "nodata": [x["name"] for x in items if x["status"] == "nodata"],
        "groups": [{"t0": c["t0"], "t1": c["t1"], "names": c["ids"]} for c in cl],
        "chain": ch,
    }
