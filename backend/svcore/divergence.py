"""IV5: where did two runs part - which signals came apart first, and in what order, read from the recordings.

Two runs of one system (an input parameter changed between them), lined up in time. For every signal both have, the
difference A - B on the union of both runs' own samples (every sample counts: the largest difference between two
piecewise-linear curves is at a sample of one of them - compare.py, C1); an angle is unwrapped before it is resampled
and its difference taken the short way round. Each signal's threshold comes from its own noise and from the resolution
its values are written with - never from a share of its range by itself: the owner's main case is a deterministic
simulation, where any difference beyond the written digits is real (a 1 % floor hid a 0.3 % parameter change, and set
a signal's parting time by its range rather than by when it parted). At each sample:

    threshold = max(k x sqrt(noise_A^2 + noise_B^2), 2 x resolution at that size, floor x range)

noise: each run's own (`_noise`, from its higher differences: a smooth noise-free signal reads ~0); resolution: the step
the values are written / stored with at that magnitude (`resolution`: decimal digits of a CSV - fixed decimals or
significant digits -, float32 / float64 precision, none for a signal of a few levels); floor: the user's own "ignore differences smaller than this share of the range" (0 by default: a
solver's numeric chatter); range: the larger of the two runs' ranges over the whole overlap (an angle: at most one
turn). All read on the whole overlap, so a signal's threshold is the same whatever range is looked at. Each signal says
which part set it (`thresholdFrom`).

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
from svcore.firstchange import lag, uninformative

Series = Tuple[np.ndarray, np.ndarray]
CHAIN_MAX = 10          # the earliest ranked signals whose differences are lined up against each other (a lag each pair)
LAG_POINTS = 20000      # a difference resampled for the lag (firstchange.lag works on at most this many points)


def _f(a) -> np.ndarray:
    return np.asarray(a, dtype=np.float64)


def _r(v: float) -> Optional[float]:
    return float(f"{v:.6g}") if np.isfinite(v) else None


def _noise(y: np.ndarray) -> float:
    """A run's own noise, from its k-th differences (k = 2 .. 6): `compare.sample_noise` of the (k-1)-th difference,
    scaled to the noise of one sample (the k-th difference of white noise of std s has std sqrt(C(2k, k)) s; sample_noise
    divides by sqrt(2)), the SMALLEST of them. White noise reads the same at every k; a smooth signal's curve shrinks with
    each difference (by its step x its frequency), so a noise-free simulation reads ~0, not its own curvature
    (sample_noise on the values reads a sampled sine's slope as noise)."""
    x = y[np.isfinite(y)]
    best = np.inf
    for c in (6.0, 20.0, 70.0, 252.0, 924.0):
        x = np.diff(x)
        n = sample_noise(x)
        best = min(best, float(n) * np.sqrt(2.0 / c) if n else 0.0)
    return float(best) if np.isfinite(best) else 0.0


DISCRETE_LEVELS = 32    # at most this many distinct values: levels, not a rounded continuous value
RES_SAMPLES = 20000     # values read for the resolution: a property of how the numbers are written, not a statistic


def _decimal_steps(v: np.ndarray, eps: float) -> np.ndarray:
    """Each value's last decimal digit: the coarsest power of ten (1e6 .. 1e-15) that makes it a whole number to within
    its own float precision; its float precision (eps x |v|) when there is none (binary data, computed in memory)."""
    step = np.abs(v) * eps
    todo = v != 0
    for d in range(-6, 16):                                    # coarsest first
        if not todo.any():
            break
        sc = 10.0 ** d
        w = v[todo] * sc
        whole = np.abs(w - np.rint(w)) <= 4 * eps * np.abs(w)
        idx = np.flatnonzero(todo)[whole]
        step[idx] = np.maximum(10.0 ** -d, step[idx])
        todo[idx] = False
    return step


Resolution = Tuple[np.ndarray, np.ndarray, float]


def resolution(y: np.ndarray) -> Resolution:
    """How finely the values are written or stored - two runs that agree differ by up to this from rounding alone.
    (decades, steps, eps): in each decade of magnitude (10^decade <= |v| < 10^(decade+1)) the median last-digit step of
    the values there (`_decimal_steps`; the median, so a value that happens to end in zeros does not count; a decade
    with fewer than 20 values is left out unless all are), never finer in a larger decade. So a CSV with fixed decimals
    has one step at every magnitude, one with significant digits a finer step for its smaller values, an integer signal
    a step of 1. eps: the float's own precision (float32 told apart by its values), the floor at any magnitude. A signal
    of a few levels (`DISCRETE_LEVELS`: a step, a state, a command) has no step: its values are exact and a difference
    of one level is real (a state of another value). Read on at most RES_SAMPLES values spread evenly over the run (a
    property of how the numbers are written, not a statistic): cheap on any length."""
    none = np.zeros(0, dtype=np.int64), np.zeros(0)
    f = y[np.isfinite(y)]
    if not len(f):
        return none[0], none[1], float(np.finfo(np.float64).eps)
    v = f[np.linspace(0, len(f) - 1, min(len(f), RES_SAMPLES)).astype(np.int64)].astype(np.float64)
    single = y.dtype == np.float32 or bool(np.array_equal(v.astype(np.float32).astype(np.float64), v))
    eps = float(np.finfo(np.float32 if single else np.float64).eps)
    v = v[v != 0]
    if not len(v) or len(np.unique(v)) <= DISCRETE_LEVELS:
        return none[0], none[1], eps
    st = _decimal_steps(v, eps)
    e = np.floor(np.log10(np.abs(v))).astype(np.int64)
    dec, inv, cnt = np.unique(e, return_inverse=True, return_counts=True)
    steps = np.array([float(np.median(st[inv == j])) for j in range(len(dec))])
    keep = cnt >= 20 if (cnt >= 20).any() else np.ones(len(dec), dtype=bool)
    return dec[keep], np.maximum.accumulate(steps[keep]), eps


def _res_at(r: Resolution, m: np.ndarray) -> np.ndarray:
    """The rounding step at magnitudes `m`: its decade's (below the smallest decade seen: the smallest's - coarser, the
    safe side; above the largest: the largest's), never below the float's precision."""
    dec, steps, eps = r
    if not len(dec):
        return eps * m
    with np.errstate(divide="ignore"):
        e = np.floor(np.log10(np.where(m > 0, m, np.nan)))
    j = np.clip(np.searchsorted(dec, np.where(np.isfinite(e), e, dec[0]), "right") - 1, 0, len(dec) - 1)
    return np.maximum(steps[j], eps * m)


RATIO_CAP = 1e9         # |A - B| / threshold is given up to this (a noise-free pair: the threshold is tiny)
HEAT_LO, HEAT_HI = 0.1, 1000.0   # the heat map's log scale: background below a tenth of the threshold, full at 1000 x
RESOLUTION_SAFETY = 2.0     # the difference of two rounded values is at most one step; twice it, for the interpolation


def threshold(ya: np.ndarray, yb: np.ndarray, va: np.ndarray, vb: np.ndarray, period: Optional[float],
              k: float, floor: float) -> Tuple[np.ndarray, float, float, float, str]:
    """One signal's threshold at each grid sample, from: `ya` / `yb` each run's own samples in the overlap (the noise,
    the resolution), `va` / `vb` both on the common grid (the range and the magnitude; an angle unwrapped).
    (threshold per sample, the largest of it, noise, range, what set the largest): "noise" (k x the noise of A - B),
    "resolution" (2 x the step the values are written with at that magnitude: a noise-free simulation - any difference
    beyond it is real) or "sensitivity" (the user's own `floor` x the range: smaller differences ignored; 0 by default).
    The resolution follows the magnitude (a CSV with significant digits writes small values finer), so it is per sample."""
    noise = float(np.hypot(_noise(ya), _noise(yb)))
    spans = [float(np.ptp(v[np.isfinite(v)])) for v in (va, vb) if np.isfinite(v).any()]
    rng = max(spans) if spans else 0.0
    if period:
        rng = min(rng, period)
    m = np.fmax(np.abs(va), np.abs(vb))
    if period:
        m = np.fmin(m, period)                                 # unwrapped: written within one turn
    m = np.where(np.isfinite(m), m, 0.0)
    res = RESOLUTION_SAFETY * np.maximum(_res_at(resolution(ya), m), _res_at(resolution(yb), m))
    parts = {"noise": k * noise, "resolution": float(res.max()) if len(res) else 0.0, "sensitivity": floor * rng}
    by = max(parts, key=lambda p: parts[p])
    thr = np.maximum(res, max(parts["noise"], parts["sensitivity"]))
    thr = np.where(thr > 0, thr, 1e-300)                       # exact zeros in both: any difference counts
    return thr, float(thr.max()), noise, rng, by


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
             event: Optional[float] = None, k: float = 4.0, floor: float = 0.0, persist: int = 3,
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
    thr_u, thr, noise, rng, by = threshold(ya[inA], yb[inB], va, vb, period, k, floor)
    ratio = np.minimum(np.abs(d) / thr_u, RATIO_CAP)     # noise-free runs: huge ratios; capped, still finite
    over = ratio > 1.0
    dts = [float(np.median(np.diff(x))) for x in (ta, tb)]
    rate = 1.0 / max(dts) if max(dts) > 0 else 0.0                 # the coarser of the two
    out.update(status="same", threshold=thr, thresholdFrom=by, noise=noise, range=rng, rate=rate, overlap=[lo, hi],
               **({"period": period} if period else {}))
    i_end = int(np.searchsorted(u, r1, "right"))                  # samples up to the range's end
    i_beg = int(np.searchsorted(u, r0, "left"))
    if i_end <= i_beg:
        out["status"] = "nodata"
        return out
    i = first_run(over, 0 if span0 is not None else i_beg, i_end, persist)
    if span0 is not None and i is not None and u[i] < span0:
        j0 = int(np.searchsorted(u, span0, "left"))
        # still apart at the span's start unless back under the threshold for the `persist` samples up to it (a
        # difference crossing zero right at the start, or a noisy sample there, is not "came back")
        if over[max(0, j0 - persist + 1):j0 + 1].any():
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
        out["atEvent"] = {"d": _r(dv), "ratio": _r(min(abs(dv) / float(np.interp(event, u, thr_u)), RATIO_CAP))}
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


def ties(ranked: List[Dict]) -> List[Dict]:
    """The ranked signals in groups of ties: one parted within half the coarser sample period of the group's first (of
    the two signals') - they fall on the same sample of the coarser one, so their order cannot be told. Never chained
    on: a noise-free cascade parts one sample after another, and that order is the answer (firstchange.clusters' 3 x
    the period, chained from one member to the next, made such a cascade one group). Sets each one's `group`."""
    out: List[Dict] = []
    first: Optional[Dict] = None
    for x in ranked:
        if first is not None:
            per = max(1.0 / (first.get("rate") or 1e9), 1.0 / (x.get("rate") or 1e9))
            if x["t"] - first["t"] <= 0.5 * per:
                out[-1]["names"].append(x["name"])
                out[-1]["t1"] = x["t"]
                x["group"] = len(out) - 1
                continue
        first = x
        out.append({"t0": x["t"], "t1": x["t"], "names": [x["name"]]})
        x["group"] = len(out) - 1
    return out


def divergence(pairs: Sequence[Tuple[str, Series, Series]], r0: float, r1: float, *, span0: Optional[float] = None,
               event: Optional[float] = None, k: float = 4.0, floor: float = 0.0, persist: int = 3, cols: int = 400,
               spark_n: int = 120) -> Dict:
    """Every pair (name, A on B's clock, B) looked at in [r0, r1] (`part_one`); the parted ones ranked by when they
    parted, ties grouped (`ties`), the chain. The heat map's
    columns cover [r0, r1]."""
    items = [part_one(a, b, name, r0, r1, span0=span0, event=event, k=k, floor=floor, persist=persist,
                      cols=(r0, r1, cols), spark_n=spark_n) for name, a, b in pairs]
    ranked = sorted((x for x in items if x["status"] == "parted"), key=lambda x: (x["t"], x["name"]))
    groups = ties(ranked)
    ch = chain(ranked, r1)
    for x in items:
        x.pop("_diff", None)
    return {
        "ranked": ranked,
        "already": sorted((x for x in items if x["status"] == "already"), key=lambda x: x["t"]),
        "same": [x for x in items if x["status"] == "same"],
        "skipped": [{kk: x[kk] for kk in ("name", "skip", "a", "b") if kk in x} for x in items if x["status"] == "skip"],
        "nodata": [x["name"] for x in items if x["status"] == "nodata"],
        "groups": groups,
        "heatScale": {"log": True, "lo": HEAT_LO, "hi": HEAT_HI, "cap": RATIO_CAP},
        "chain": ch,
    }
