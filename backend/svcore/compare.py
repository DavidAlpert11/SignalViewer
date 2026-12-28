"""
Run comparison (phase 4).

The same signal from several runs is compared to a baseline: a chosen run, or the mean of all runs.

C1 - judged at full resolution, in both directions. Each run is a piecewise-linear curve between its
own samples, so the largest difference between two runs is at a sample of one of them: `pass`,
`withinPct` and `maxAbsDiff` are computed on the union of the run's and the baseline's samples
inside the overlap (the run's samples against the baseline interpolated there, and the baseline's
samples against the run). The descriptive numbers (RMS, mean, std, correlation, the profile) use
the baseline's own samples, all of them. Only the drawn difference trace is decimated. Before C1
everything ran on the baseline's samples strided down to `max_points` (200k in the CLI, 20k-50k in
the UI list), so a short excursion - or one between two samples of a slow golden run - passed.

CMP-1 - what a tolerance says (svcore/tolerances.py `judge` gives the three answers):
  - where a run has no data (svcore/holes.py) nothing is compared: a straight line across a hole is no sample. How much of
    the time that is comes with the row (`missingPct`), and such a row never passes by itself;
  - no tolerance is narrower than what two samples of the same thing differ by (`floor`, from svcore/against_noise.py);
  - `tol_range`: a percent of how much the BASELINE moves in the stretch around each moment (a tenth of the comparison) -
    never of the run judged, whose large error would widen its own band; where it is still, the floor;
  - an all-zero baseline has no range: the difference is given, no percent (it depended on the unit).
"""

import re
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import holes as holes_
from svcore.analysis import align_to

# F16: headings / yaw wrap at 0/360 - 359 deg vs 1 deg is 2 deg apart, not 358. An angle is a signal whose
# unit is an angle (not a rate: "deg/s" is not) and that is named like a direction, or whose values
# really sweep most of a turn. Roll / pitch in a small range are angles too, but never 180 apart.
_ANGLE_UNITS = {"deg": 360.0, "degree": 360.0, "degrees": 360.0, "°": 360.0, "rad": 2 * np.pi, "radian": 2 * np.pi, "radians": 2 * np.pi}
_ANGLE_WORDS = ("yaw", "heading", "hdg", "course", "cog", "bearing", "azimuth", "azi", "psi", "track", "wind_dir", "winddir", "direction")


def angle_period(name: str, values: List[np.ndarray]) -> Optional[float]:
    """360 (or 2 pi) when the signal `name` ("ATT.Yaw [deg]") is an angle that wraps, else None."""
    unit = name[name.rfind("[") + 1:name.rfind("]")].strip().lower() if name.rstrip().endswith("]") and "[" in name else ""
    period = _ANGLE_UNITS.get(unit)
    if period is None:
        return None
    low = name.lower()
    if any(w in low for w in _ANGLE_WORDS):
        return period
    spans = [float(np.nanmax(v) - np.nanmin(v)) for v in values if len(v) and np.isfinite(v).any()]
    return period if spans and max(spans) >= 0.75 * period else None


_NO_UNIT_WORDS = ("yaw", "heading", "hdg", "course", "bearing", "azimuth", "psi")
_NO_UNIT_HINT = re.compile(r"(?:^|[^a-z])(deg|rad)(?:[^a-z/]|$)")


def loop_angle_period(name: str, values: List[np.ndarray]) -> Optional[float]:
    """`angle_period` for a commanded / measured pair, where a name often has no unit in brackets ("yaw", "hdg_deg"):
    the unit is then read from the values - named like a direction (or carrying deg / rad) AND all of them inside one
    turn (0..360 or ±180; 0..2 pi or ±pi) AND sweeping most of it. One rule for the automatic check and the report's
    pairs (they used to disagree: the check wrapped a bare `yaw`, the report said an error of 358). A comparison of
    two files keeps `angle_period`: there nothing is assumed without a unit."""
    period = angle_period(name, values)
    if period is not None or (name.rstrip().endswith("]") and "[" in name):
        return period
    low = name.lower()
    hint = _NO_UNIT_HINT.search(low)
    if not hint and not any(w in low for w in _NO_UNIT_WORDS):
        return None
    fin = [v[np.isfinite(v)] for v in values]
    fin = [v for v in fin if len(v)]
    if not fin:
        return None
    lo, hi = min(float(v.min()) for v in fin), max(float(v.max()) for v in fin)
    sweep = max(float(v.max() - v.min()) for v in fin)
    for unit, p in (("deg", 360.0), ("rad", 2 * np.pi)):
        if hint and hint.group(1) != unit:
            continue
        if sweep > 0.83 * p and (0 <= lo and hi <= p * 1.002 or -p / 2 * 1.002 <= lo and hi <= p / 2 * 1.002):
            return p
    return None


def _wrap(d: np.ndarray, period: float) -> np.ndarray:
    return (d + period / 2) % period - period / 2


def _unwrap(y: np.ndarray, period: float) -> np.ndarray:
    y = np.asarray(y, dtype=np.float64)
    out = y.copy()
    ok = np.isfinite(y)
    if ok.any():
        out[ok] = np.unwrap(y[ok], period=period)
    return out




def _grid(base_t: np.ndarray, lo: float, hi: float) -> np.ndarray:
    """The baseline's own samples inside [lo, hi] - all of them (C1: no stride)."""
    i0, i1 = np.searchsorted(base_t, lo, "left"), np.searchsorted(base_t, hi, "right")
    return np.asarray(base_t[i0:i1], dtype=np.float64)


def _union(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """The sorted union of two sample-time vectors (both already inside the overlap)."""
    if len(a) == len(b) and np.array_equal(a, b):
        return a
    return np.union1d(a, b)


STRETCH = 0.1           # `tol_range`: the baseline's range is read over this share of the comparison, around each moment
BRIEF = 3               # fewer samples in a row than this is a spike (as svcore/divergence.py `persist`)
CHANCE_X = 2.0          # ... and within this many times the noise's floor a sample or two is the noise's own chance (its SPIKE)

Floor = Tuple[np.ndarray, np.ndarray, np.ndarray]                     # times, the digits' floor, the noise's floor


def _width(v: np.ndarray, tol_abs: Optional[float], tol_pct: Optional[float], range_: Optional[np.ndarray]) -> np.ndarray:
    """The allowed difference at a baseline value: the larger of abs, pct x |value| (SDI) and the share of its range."""
    w = np.zeros(len(v))
    if tol_abs is not None:
        w = np.maximum(w, abs(tol_abs))
    if tol_pct is not None:
        w = np.maximum(w, np.abs(v) * abs(tol_pct) / 100.0)
    if range_ is not None:
        w = np.fmax(w, range_)
    return w


def range_around(t: np.ndarray, v: np.ndarray, period: Optional[float] = None) -> np.ndarray:
    """How much `v` moves (its highest less its lowest) in the stretch around each of its samples: STRETCH of the whole."""
    from scipy.ndimage import maximum_filter1d, minimum_filter1d
    if period:
        v = _unwrap(v, period)
    ok = np.isfinite(v)
    if not ok.any() or len(t) < 2:
        return np.zeros(len(v))
    step = float(np.median(np.diff(t)))
    k = max(1, int(round(0.5 * STRETCH * float(t[-1] - t[0]) / step))) if step > 0 else 1
    k = min(k, len(v))
    r = maximum_filter1d(np.where(ok, v, -np.inf), 2 * k + 1, mode="nearest") - minimum_filter1d(np.where(ok, v, np.inf), 2 * k + 1, mode="nearest")
    r = np.where(np.isfinite(r), r, 0.0)
    return np.minimum(r, period) if period else r


def _envelope(t: np.ndarray, v: np.ndarray, tol_k: int, u: np.ndarray, at_u: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """The baseline's lowest / highest within +-tol_k of ITS OWN samples (the SDI rule), at the times `u`."""
    from scipy.ndimage import maximum_filter1d, minimum_filter1d
    lo = minimum_filter1d(np.where(np.isfinite(v), v, np.inf), 2 * tol_k + 1, mode="nearest")
    hi = maximum_filter1d(np.where(np.isfinite(v), v, -np.inf), 2 * tol_k + 1, mode="nearest")
    fin = np.isfinite(lo) & np.isfinite(hi)
    if not fin.any():
        return at_u, at_u
    return np.fmin(np.interp(u, t[fin], lo[fin]), at_u), np.fmax(np.interp(u, t[fin], hi[fin]), at_u)


def _runs_of(mask: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """The runs of True: their first samples and the ones after their last."""
    edge = np.diff(np.r_[0, mask.astype(np.int8), 0])
    return np.flatnonzero(edge == 1), np.flatnonzero(edge == -1)


def _may_be_late(u: np.ndarray, base_u: np.ndarray, other_u: np.ndarray, first: float, last: float, tol_time: float, k: int,
                 base: np.ndarray, base_k: int, width: np.ndarray) -> np.ndarray:
    """The samples within `tol_time` of the baseline's ends that a late (or early) run explains, though the baseline has nothing there to be late against: no
    further from it than it ever moves in so much time, and what the baseline has there is found in the run within `tol_time` too. An
    error at an end is neither, and is judged as anywhere."""
    from scipy.ndimage import maximum_filter1d, minimum_filter1d
    near = (u < first + tol_time) | (u > last - tol_time)
    v = base[np.isfinite(base)]
    if not near.any() or len(v) < 2:
        return near
    w = min(base_k + 1, len(v))
    moves = float(np.max(maximum_filter1d(v, w, mode="nearest") - minimum_filter1d(v, w, mode="nearest")))
    far = np.abs(other_u - base_u) > moves + width
    fin = np.isfinite(other_u)
    lo = minimum_filter1d(np.where(fin, other_u, np.inf), 2 * k + 1, mode="nearest") - width
    hi = maximum_filter1d(np.where(fin, other_u, -np.inf), 2 * k + 1, mode="nearest") + width
    return near & ~far & (base_u >= lo) & (base_u <= hi)


def _judge(u: np.ndarray, base_u: np.ndarray, other_u: np.ndarray, band: Optional[Tuple[np.ndarray, np.ndarray]],
           period: Optional[float], noise: Optional[np.ndarray] = None, edge: Optional[np.ndarray] = None) -> Tuple[Dict, np.ndarray]:
    """maxAbsDiff (and withinPct / pass with a band) over every judging time where both have data, and which samples are
    outside. `noise`: the noise's floor where it IS the band (0 elsewhere) - of very many samples of the same noise a few lie
    beyond 4 x it: one or two in a row, under CHANCE_X of it, are that. `edge`: the samples at the ends that a run a little late
    explains (`_may_be_late`): outside there is not counted."""
    ok = np.isfinite(base_u) & np.isfinite(other_u)
    if not ok.any():
        return {}, np.zeros(len(u), dtype=bool)
    d = np.where(ok, _wrap(other_u - base_u, period) if period else other_u - base_u, np.nan)
    k = int(np.nanargmax(np.abs(d)))
    res: Dict = {"maxAbsDiff": float(np.abs(d[k])), "maxAt": float(u[k]), "judgedSamples": int(ok.sum())}
    if band is None:
        return res, np.zeros(len(u), dtype=bool)
    bad = ok & ~((d >= band[0]) & (d <= band[1]))
    if edge is not None:
        ok = ok & ~(bad & edge)
        bad &= ~edge
    st, en = _runs_of(bad)
    if noise is not None and len(st):
        for i0, i1 in zip(st[en - st < BRIEF], en[en - st < BRIEF]):
            if (np.abs(d[i0:i1]) <= CHANCE_X * noise[i0:i1]).all():
                bad[i0:i1] = False
        st, en = _runs_of(bad)
    n = int(ok.sum())
    res["withinPct"] = 100.0 - 100.0 * int(bad.sum()) / n if n else 100.0
    res["pass"] = not bad.any()
    if len(st) and (en - st < BRIEF).all():                      # nothing but spikes: said as that
        res["brief"] = {"count": len(st), "t": float(u[st[0]]), "samples": int((en - st).max())}
    return res, bad


def metrics(base: np.ndarray, other: np.ndarray, tol_abs: Optional[float], tol_pct: Optional[float],
            period: Optional[float] = None, tol_k: int = 0) -> Dict:
    """tol_k: the time tolerance in grid samples - the baseline's band at a sample is its lowest and
    highest value within +-tol_k samples (as the Simulink Data Inspector's time tolerance), then
    widened by abs / pct: a run a little early or late passes."""
    ok = np.isfinite(base) & np.isfinite(other)
    if ok.sum() < 2:
        return {"valid": False}
    lo_b = hi_b = None
    if tol_k > 0 and not period:
        from scipy.ndimage import maximum_filter1d, minimum_filter1d
        filled = np.where(np.isfinite(base), base, np.nan)
        lo_b = minimum_filter1d(np.where(np.isfinite(filled), filled, np.inf), 2 * tol_k + 1, mode="nearest")[ok]
        hi_b = maximum_filter1d(np.where(np.isfinite(filled), filled, -np.inf), 2 * tol_k + 1, mode="nearest")[ok]
    b, o = base[ok], other[ok]
    d = _wrap(o - b, period) if period else o - b
    if period:                  # the shapes without the 0/360 jumps, for the range and the correlation
        b, o = _unwrap(b, period), _unwrap(o, period)
    # error is relative to the baseline's range (an angle: at most one turn); a constant baseline uses its magnitude
    # - and one that is all zeros has neither: no percent (CMP-1: of 1.0 it depended on the unit)
    span = float(np.ptp(b)) or float(np.max(np.abs(b)))
    if period:
        span = min(span, period)
    rms = float(np.sqrt(np.mean(d * d)))
    pct = rms / span * 100.0 if span > 0 else 0.0 if rms == 0 else None
    res = {
        "valid": True,
        "samples": int(ok.sum()),
        "rmsDiff": rms,
        "maxAbsDiff": float(np.max(np.abs(d))),
        "meanDiff": float(np.mean(d)),
        "stdDiff": float(np.std(d)),
        "rmsPct": pct,
        "matchPct": None if pct is None else max(0.0, 100.0 - pct),
        "correlation": float(np.corrcoef(b, o)[0, 1]) if np.std(b) > 0 and np.std(o) > 0 else (1.0 if np.allclose(b, o) else 0.0),
    }
    if lo_b is not None and hi_b is not None:
        def widen(v: np.ndarray) -> np.ndarray:
            w = np.zeros(len(v))
            if tol_abs is not None:
                w = np.maximum(w, abs(tol_abs))
            if tol_pct is not None:
                w = np.maximum(w, np.abs(v) * abs(tol_pct) / 100.0)
            return w
        inside = (o >= lo_b - widen(lo_b)) & (o <= hi_b + widen(hi_b))
        res["withinPct"] = float(inside.mean() * 100.0)
        res["pass"] = bool(inside.all())
    elif tol_abs is not None or tol_pct is not None:
        # the band is the LARGER of the two (as the Simulink Data Inspector: max(abs, rel x |baseline|)).
        # It was the smaller: with a percentage the band closed to 0 wherever the golden value crossed 0,
        # so a roll angle with --tol-pct failed at every zero crossing, and adding pct to abs tightened it.
        lim = np.zeros(len(b))
        if tol_abs is not None:
            lim = np.maximum(lim, abs(tol_abs))
        if tol_pct is not None:
            lim = np.maximum(lim, np.abs(b) * abs(tol_pct) / 100.0)
        inside = np.abs(d) <= lim
        res["withinPct"] = float(inside.mean() * 100.0)
        res["pass"] = bool(inside.all())
    return res


PROFILE_BINS = 32


def difference_trace(grid: np.ndarray, base: np.ndarray, other: np.ndarray,
                     band: Optional[Tuple[np.ndarray, np.ndarray]], period: Optional[float], points: int,
                     bad: Optional[np.ndarray] = None, only: Optional[Sequence[float]] = None) -> Dict:
    """U5 (SDI-style difference view): run - baseline over time with the tolerance band (`band`: the
    allowed difference low / high at each `grid` time) and the stretches outside
    it (`bad`: the samples `_judge` counted). `only`: [t0, t1] - the curve of these times alone (a zoomed plot). C1: `grid` is the full judging grid; the stretches outside are found on all of it and only the
    curve is reduced to about `points` buckets (each keeps its lowest and highest difference, so a
    spike stays)."""
    ok = np.isfinite(base) & np.isfinite(other)
    d = np.where(ok, _wrap(other - base, period) if period else other - base, np.nan)
    out: List[List[float]] = []
    if band is not None:
        bad = ok & ((d < band[0]) | (d > band[1])) if bad is None else bad
        edges = np.flatnonzero(np.diff(np.concatenate([[0], bad.astype(np.int8), [0]])))
        # stretches a hair apart (noise around the band's edge) are one: the gap must be at least
        # 0.2 % of the comparison to count - else a noisy signal listed hundreds of slivers
        gap = 0.002 * float(grid[-1] - grid[0]) if len(grid) > 1 else 0.0
        for a, b in zip(edges[::2], edges[1::2]):
            t_a, t_b = float(grid[a]), float(grid[min(b, len(grid)) - 1])
            if out and t_a - out[-1][1] <= gap:
                out[-1][1] = t_b
            else:
                out.append([t_a, t_b])
    first, n = 0, len(grid)
    if only is not None:                                             # (a sample more either side: the line reaches the edges)
        first, n = max(0, int(np.searchsorted(grid, only[0])) - 1), min(n, int(np.searchsorted(grid, only[1], "right")) + 1)
    k = max(1, int(np.ceil(max(n - first, 0) / max(points, 1))))
    t_out: List[float] = []
    d_out: List[Optional[float]] = []
    lo_out: List[Optional[float]] = []
    hi_out: List[Optional[float]] = []
    r = lambda v: float(f"{v:.6g}") if np.isfinite(v) else None   # noqa: E731
    for i in range(first, n, k):
        sl = slice(i, min(n, i + k))
        seg = d[sl]
        fin = np.isfinite(seg)
        lo_b = float(np.nanmin(band[0][sl])) if band is not None and np.isfinite(band[0][sl]).any() else np.nan
        hi_b = float(np.nanmax(band[1][sl])) if band is not None and np.isfinite(band[1][sl]).any() else np.nan
        if not fin.any():
            t_out.append(float(grid[i])); d_out.append(None); lo_out.append(r(lo_b)); hi_out.append(r(hi_b))
            continue
        j_lo, j_hi = int(np.nanargmin(np.where(fin, seg, np.inf))), int(np.nanargmax(np.where(fin, seg, -np.inf)))
        for j in sorted({j_lo, j_hi}):
            t_out.append(float(grid[i + j])); d_out.append(r(float(seg[j]))); lo_out.append(r(lo_b)); hi_out.append(r(hi_b))
    return {"t": t_out, "d": d_out, **({"lo": lo_out, "hi": hi_out} if band is not None else {}), "out": out[:2000]}


def diff_profile(base: np.ndarray, other: np.ndarray, bins: int = PROFILE_BINS, period: Optional[float] = None) -> List[Optional[float]]:
    """RMS of (other - base) in `bins` equal time slices, as % of the baseline's range
    (None for a slice with no valid sample: drawn as a gap)."""
    d = _wrap(other - base, period) if period else other - base
    ok = np.isfinite(d)
    if period:
        base = _unwrap(base, period)
    span = float(np.nanmax(base) - np.nanmin(base)) if np.isfinite(base).any() else 0.0
    if period:
        span = min(span, period)
    span = span or float(np.nanmax(np.abs(base))) if np.isfinite(base).any() else 1.0
    span = span or 1.0
    out = []
    for part, okp in zip(np.array_split(d, bins), np.array_split(ok, bins)):
        out.append(round(float(np.sqrt(np.mean(part[okp] ** 2)) / span * 100.0), 3) if okp.any() else None)
    return out


def _on(u: np.ndarray, t: np.ndarray, y: np.ndarray, alignment: str, period: Optional[float]) -> np.ndarray:
    # an angle is unwrapped before resampling (else a 359 -> 1 step interpolates through 180)
    return align_to(u, t, _unwrap(y, period) if period else y, alignment)


def _mean_on(u: np.ndarray, series: List[Tuple[str, np.ndarray, np.ndarray]], alignment: str,
             period: Optional[float]) -> np.ndarray:
    """The mean of all runs at the times `u`, one run at a time (memory: a few vectors of len(u))."""
    acc = np.zeros(len(u))
    acc2 = np.zeros(len(u)) if period else None
    cnt = np.zeros(len(u))
    for _, t, y in series:
        v = _on(u, t, y, alignment, period)
        fin = np.isfinite(v)
        if period:
            a = v * (2 * np.pi / period)
            acc[fin] += np.sin(a[fin])
            assert acc2 is not None
            acc2[fin] += np.cos(a[fin])
        else:
            acc[fin] += v[fin]
        cnt += fin
    with np.errstate(invalid="ignore", divide="ignore"):
        if period:
            assert acc2 is not None
            out = np.arctan2(acc / cnt, acc2 / cnt) * (period / (2 * np.pi))
        else:
            out = acc / cnt
    out[cnt == 0] = np.nan
    return out


def _absent(files: Optional[Tuple[float, float]], signals: Sequence[Tuple[np.ndarray, np.ndarray]]) -> List[np.ndarray]:
    """Where a signal has not begun yet, or stopped already, inside the time both files cover: by its own rate, as a hole."""
    out = []
    for t, y in signals:
        x = np.asarray(t, dtype=np.float64)[np.isfinite(np.asarray(y, dtype=np.float64))]
        if files is None or len(x) < holes_.LEAST:
            continue
        step = holes_.longest_step(x)
        out += [np.array([[a, b]]) for a, b in ((files[0], float(x[0])), (float(x[-1]), files[1])) if b - a > step]
    return out


def compare(series: List[Tuple[str, np.ndarray, np.ndarray]], baseline: str, alignment: str = "linear",
            tol_abs: Optional[float] = None, tol_pct: Optional[float] = None, max_points: int = 200_000,
            tol_time: Optional[float] = None, trace: int = 0, tol_range: Optional[float] = None,
            floor: Optional[Callable[[Tuple[np.ndarray, np.ndarray], Tuple[np.ndarray, np.ndarray]], Optional[Floor]]] = None,
            files: Optional[Tuple[float, float]] = None, trace_of: Optional[Sequence[float]] = None) -> Dict:
    """series: [(signal id, time, data)]; baseline: a signal id from series, or "mean". trace > 0: each
    row also has its difference over time with the tolerance band (U5, `difference_trace`; `trace_of`: of [t0, t1] alone).
    `floor` (baseline, run): the least difference that means anything (`against_noise.floor`), under every tolerance.
    `files`: the time both files cover - a signal that begins late or stops early in one of them is missing there.

    max_points: kept for callers; since C1 nothing that is judged or reported is reduced (the CLI and
    the UI give the same numbers whatever they pass) - only the drawn trace is, to about `trace`."""
    del max_points
    if len(series) < 2:
        raise ValueError("Choose at least two runs to compare.")
    lo = max(float(t[0]) for _, t, _ in series)
    hi = min(float(t[-1]) for _, t, _ in series)
    if hi <= lo:
        raise ValueError("The runs do not overlap in time. Try aligning them in time first.")
    ref = next((s for s in series if s[0] == baseline), series[0])
    grid = _grid(ref[1], lo, hi)
    sid0 = series[0][0]
    period = angle_period(sid0[sid0.find("/") + 1:], [np.asarray(y, dtype=np.float64) for _, _, y in series])

    def base_at(u: np.ndarray) -> np.ndarray:
        return _mean_on(u, series, alignment, period) if baseline == "mean" else _on(u, ref[1], ref[2], alignment, period)
    base = base_at(grid)
    own_holes = {sid: holes_.holes(t, y) for sid, t, y in series}
    base_holes = own_holes[ref[0]] if baseline != "mean" else np.zeros((0, 2))
    base = np.where(holes_.inside(base_holes, grid), np.nan, base)
    limited = tol_abs is not None or tol_pct is not None or tol_range is not None or bool(tol_time and tol_time > 0 and not period)
    tol_k, wide, wide_v = 0, grid, base
    if tol_time and tol_time > 0 and len(grid) > 1 and not period:         # (angles have no time tolerance)
        step = float(np.median(np.diff(grid)))
        tol_k = int(np.ceil(tol_time / step)) if step > 0 else 0
        if baseline != "mean":                         # the baseline just outside the overlap counts too, where it has any
            wide = _grid(ref[1], lo - tol_time, hi + tol_time)
            wide_v = np.where(holes_.inside(base_holes, wide), np.nan, base_at(wide))
    around = range_around(grid, base, period) * abs(tol_range) / 100.0 if tol_range is not None else None
    rows = []
    for sid, t, y in series:
        if baseline != "mean" and sid == ref[0]:
            continue
        mine = own_holes[sid]
        other = np.where(holes_.inside(mine, grid), np.nan, _on(grid, t, y, alignment, period))
        # descriptive numbers on the baseline's own samples (all of them); the band only via _judge
        m = metrics(base, other, None, None, period)
        if m.get("valid"):
            t64 = np.asarray(t, dtype=np.float64)
            own = t64[np.searchsorted(t64, lo, "left"):np.searchsorted(t64, hi, "right")]
            u = _union(grid, own)
            base_u = base if u is grid else np.where(holes_.inside(base_holes, u), np.nan, base_at(u))
            other_u = other if u is grid else np.where(holes_.inside(mine, u), np.nan, _on(u, t, y, alignment, period))
            band = noise = edge = None
            if limited:
                got = floor((ref[1], ref[2]) if baseline != "mean" else (grid, base), (t, y)) if floor is not None else None
                digits_u = np.interp(u, got[0], got[1]) if got is not None else np.zeros(len(u))
                noise_u = np.interp(u, got[0], got[2]) if got is not None else np.zeros(len(u))
                least = np.maximum(digits_u, noise_u)
                range_u = None if around is None else np.interp(u, grid, around)
                lo_u, hi_u = _envelope(wide, wide_v, tol_k, u, base_u) if tol_k else (base_u, base_u)
                w_lo, w_hi = (_width(v, tol_abs, tol_pct, range_u) for v in (lo_u, hi_u))
                band = (lo_u - np.maximum(w_lo, least) - base_u, hi_u + np.maximum(w_hi, least) - base_u)
                under = noise_u > np.fmin(w_lo, w_hi)
                noise = np.where(under & (noise_u >= digits_u), noise_u, 0.0)
                if tol_k and tol_time:
                    b64 = np.asarray(ref[1] if baseline != "mean" else grid, dtype=np.float64)
                    edge = _may_be_late(u, base_u, other_u, b64[0], b64[-1], tol_time, max(1, int(np.ceil(tol_k * len(u) / max(1, len(grid))))),
                                        wide_v, tol_k, np.maximum(np.maximum(w_lo, w_hi), least))
                if under.mean() > 0.5 and not tol_k:            # asked for less than two samples of the same thing differ by
                    m["belowNoise"] = float(np.median(noise_u[under]))
            j, bad = _judge(u, base_u, other_u, band, period, noise, edge)
            m.update(j)
            lost = holes_.share_of([base_holes, mine, *_absent(files, [ref[1:], (t, y)] if baseline != "mean" else [(t, y)])], *(files or (lo, hi)))
            if lost is not None:
                m["missingPct"], m["missing"] = lost
            m["profile"] = diff_profile(base, other, period=period)
            if trace > 0:
                m["trace"] = difference_trace(u, base_u, other_u, band, period, trace, bad if band is not None else None, trace_of)
        rows.append({"id": sid, **m})
    return {"overlap": [lo, hi], "gridPoints": int(len(grid)), "baseline": baseline if baseline == "mean" else ref[0], "rows": rows,
            **({"angle": period} if period else {})}


def shift_curve(base: Tuple[np.ndarray, np.ndarray], other: Tuple[np.ndarray, np.ndarray], max_points: int = 20000,
                max_shift_frac: float = 0.25, min_overlap: float = 0.5,
                centred: bool = False) -> Optional[Tuple[np.ndarray, np.ndarray, float]]:
    """The mean squared difference of the two shapes (each standardized) for every shift ADDED to `other`, on a grid of
    at most `max_points`: (shifts in seconds, the misfit at each - inf where the overlap is too short, the grid step).
    None when no shift can be tried. `auto_shift` takes its minimum; svcore/time_shift.py reads the whole curve (how
    clear the minimum is, a second one as good - a periodic shape). `centred`: each shift's misfit with the samples
    that overlap at it standardized by themselves - 2 (1 - their correlation) (a wandering signal on a short window:
    the two windows' own means and spreads differ by what the shift moves in and out, which pulls the minimum towards
    0)."""
    (tb, yb), (to, yo) = base, other
    lo = min(float(tb[0]), float(to[0]))
    hi = max(float(tb[-1]), float(to[-1]))
    dt_b = (float(tb[-1]) - float(tb[0])) / max(1, len(tb) - 1)
    dt_o = (float(to[-1]) - float(to[0])) / max(1, len(to) - 1)
    dt = max(min(dt_b, dt_o), (hi - lo) / max_points)
    if not dt > 0:
        return None
    grid = np.arange(lo, hi, dt)
    a = np.interp(grid, tb, np.asarray(yb, dtype=np.float64), left=np.nan, right=np.nan)
    b = np.interp(grid, to, np.asarray(yo, dtype=np.float64), left=np.nan, right=np.nan)
    # Standardize: the shift must depend on the shape, not on gain or offset differences
    # between runs (a run with 10% lower gain otherwise pulls the minimum off).
    for arr in (a, b):
        m, sd = np.nanmean(arr), np.nanstd(arr)
        arr -= m
        if sd > 0:
            arr /= sd
    wa, wb = np.isfinite(a).astype(float), np.isfinite(b).astype(float)
    a0, b0 = np.where(wa > 0, a, 0.0), np.where(wb > 0, b, 0.0)
    n = len(grid)
    # each series' transform once (the correlations below share them: 6 or 8 transforms, not 12 or 16)
    size = 1 << int(np.ceil(np.log2(2 * n)))            # a power of two: a length like 40002 = 2 x 3 x 59 x 113 is slow
    f = {k: np.fft.rfft(x, size) for k, x in (("wa", wa), ("wb", wb), ("a", a0), ("b", b0), ("aa", a0 * a0), ("bb", b0 * b0))}

    def xc(x: str, y: str) -> np.ndarray:
        """c[k] = sum_i x[i+k] * y[i] for lags k = -(n-1) .. (n-1)."""
        c = np.fft.irfft(f[x] * np.conj(f[y]), size)
        return np.concatenate([c[-(n - 1):], c[:n]])
    count = xc("wa", "wb")                         # overlapping samples per lag
    s_aa = xc("aa", "wb")
    s_bb = xc("wa", "bb")
    cross = xc("a", "b")
    lags = np.arange(-(n - 1), n)
    ok = (np.abs(lags) <= int(n * max_shift_frac)) & (count >= min_overlap * min(wa.sum(), wb.sum()))
    if not ok.any():
        return None
    mse = np.full(len(lags), np.inf)
    mse[ok] = (s_aa[ok] + s_bb[ok] - 2 * cross[ok]) / count[ok]
    if centred:
        c = count[ok]
        s_a, s_b = xc("a", "wb")[ok] / c, xc("wa", "b")[ok] / c
        va, vb = s_aa[ok] / c - s_a ** 2, s_bb[ok] / c - s_b ** 2
        with np.errstate(all="ignore"):
            r = (cross[ok] / c - s_a * s_b) / np.sqrt(va * vb)
        mse[ok] = np.where(np.isfinite(r), 2 * (1 - r), np.inf)
    return lags * dt, mse, dt


def refine(mse: np.ndarray, k: int) -> Tuple[float, float]:
    """A minimum of a misfit curve between its samples: (the fraction of a step to add to `k`, the parabola's second
    difference - 0 when it cannot be fitted)."""
    if 0 < k < len(mse) - 1 and np.isfinite(mse[k - 1]) and np.isfinite(mse[k + 1]):
        den = float(mse[k - 1] - 2 * mse[k] + mse[k + 1])
        if den > 0:
            return float(0.5 * (mse[k - 1] - mse[k + 1]) / den), den
    return 0.0, 0.0


def auto_shift(base: Tuple[np.ndarray, np.ndarray], other: Tuple[np.ndarray, np.ndarray], max_points: int = 20000,
               max_shift_frac: float = 0.25, min_overlap: float = 0.5) -> float:
    """
    Time shift to ADD to `other` so it best lines up with `base`.

    Minimizes the mean squared difference over the overlap for every candidate lag
    (computed for all lags at once with FFT correlations: `shift_curve`). Unlike plain cross-correlation
    this is not biased toward zero lag by DC offsets or slow trends, and it is robust to noise.
    """
    got = shift_curve(base, other, max_points, max_shift_frac, min_overlap)
    if got is None:
        return 0.0
    lags, mse, dt = got
    k = int(np.argmin(mse))
    frac, _ = refine(mse, k)                       # sub-sample refinement (parabola through the minimum)
    return float(lags[k] + frac * dt)
