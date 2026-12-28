"""IV10: a shift in time between two runs, found by itself - one of the things that differ between them.

Two runs lined up as asked may differ only (or also) by a shift in time: B is A, a little later (a recorder started
later, a delay in the chain). Lined up as they are, every signal that moves then "parts" at its first change; the fact
is one number. This module estimates it from SEVERAL signals and says how sure it is; the caller tests whether it
explains the partings (svcore/investigate_runs.py: the parted signals judged again, lined up by it) and SAYS it -
never applies it by itself.

Each signal votes with its own best match (`compare.shift_curve`, centred: 2 (1 - the correlation) of the samples that
overlap at every shift - gain and offset differences, and what a short window moves in and out, do not pull it). A signal abstains when its match is not one clear number:

- flat: the misfit hardly changes with the shift (a signal that does not move in the overlap; a ramp's whole climb);
- periodic: another shift matches about as well with a worse one between them (a sine matches itself one period
  later) - which of them is meant cannot be told from this signal, so a periodic shape never reports a shift (nor a
  period); signals with content that does not repeat decide;
- edge: the best match is at the end of the shifts tried (`searched`: a quarter of the span, more when one run is a
  part of the other): it may lie beyond;
- not explained: moved by its best shift the misfit falls to no less than EXPLAIN of what it is as lined up (the shapes
  differ in another way than a shift).

The votes are grouped (`_groups`): within TOL x their combined uncertainty, never below one step of the grid the
curves are read on. A group whose shift is not told from 0 (within its uncertainty, or one coarse sample period where
the two runs' samples fall at different times: the two-grids rule of svcore/divergence.py absorbs that) is "not
shifted". The answer: the largest shifted group (its shift, uncertainty, the signals behind it), the other groups (the
general form of the same fact: these signals are later by X, the others are not - a sensor's latency, a delayed part of
the chain) and the clock rate: the shift read on the first, middle and last tenth of the overlap (`drift`) - when it grows evenly by the
same in every signal that can tell, beyond their uncertainty, the two clocks run at different rates.

Bounded: at most VOTERS signals, each resampled on at most POINTS points (FFT correlations: n log n)."""
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.compare import _unwrap, angle_period, refine, shift_curve
from svcore.divergence import _noise

Series = Tuple[np.ndarray, np.ndarray]
VOTERS = 24         # signals whose own best match is read (the parted first, then some that stayed the same)
POINTS = 20000      # a curve's grid (as compare.auto_shift)
EXPLAIN = 0.25      # moved by its best shift, the misfit must fall to a quarter (a real shift: to the noise, ~0)
FLAT = 0.5          # flat: more than half the shifts tried match within 5 % of the misfit's span of the best
NEAR = 0.1          # periodic: another minimum within a tenth of the curve's typical depth of the best ...
HUMP = 0.5          # ... with the misfit between them rising by half the typical depth
TOL = 3.0           # two votes agree within 3 x their combined uncertainty (3 sigma)
MIN_SUPPORT = 2     # a shift seen in one signal alone is that signal's own timing: the account says it already
DRIFT_SIGNALS = 6   # signals whose shift is read again at the start, the middle and the end (the clock rate)
WINDOWS = 10        # ... each on a tenth of the overlap (the shift grows by a tenth of its growth within one)


def _r(v: float, d: int = 6) -> float:
    return float(f"{v:.{d}g}")


SEARCH = 0.25      # the shifts tried: a quarter of the longer run's span either way - and, when one run is longer,
                   # as far as the shorter one fits inside it plus that quarter of the shorter (a crop moved to zero)


def searched(a: Series, b: Series) -> float:
    """How far a shift is looked for (s, either way): SEARCH x the span of both runs, or - one run a part of the other
    (a crop, a run stopped early) - the difference of their lengths + SEARCH x the shorter. Free: the misfit at every
    shift comes from the same FFT correlation over both runs' span (n log n), the bound only masks it; at least half
    of the shorter run must overlap at any shift tried (`shift_curve`'s min_overlap)."""
    da, db = float(a[0][-1] - a[0][0]), float(b[0][-1] - b[0][0])
    span = max(float(a[0][-1]), float(b[0][-1])) - min(float(a[0][0]), float(b[0][0]))
    return max(SEARCH * span, abs(da - db) + SEARCH * min(da, db))


def vote(name: str, a: Series, b: Series) -> Dict:
    """One signal's own best match: {later (s: B later than A as lined up), uncertainty, step (the curve's grid),
    floor (one coarse sample period when the two runs' samples fall at different times, else 0)} or {abstain: flat /
    periodic / edge / notExplained / short}. A on B's clock."""
    ta, ya = np.asarray(a[0], dtype=np.float64), np.asarray(a[1], dtype=np.float64)
    tb, yb = np.asarray(b[0], dtype=np.float64), np.asarray(b[1], dtype=np.float64)
    out: Dict = {"name": name}
    if len(ta) < 8 or len(tb) < 8:
        return {**out, "abstain": "short"}
    period = angle_period(name, [ya, yb])
    if period:
        ya, yb = _unwrap(ya, period), _unwrap(yb, period)
    fin = np.abs(np.r_[ya, yb])
    fin = fin[np.isfinite(fin)]
    big = float(fin.max()) if len(fin) else 0.0
    if big > 1e100 or 0 < big < 1e-100:             # the match is of standardised shapes: scaled to 1, its squares
        ya, yb = ya / big, yb / big                  # neither overflow nor vanish
    span = max(float(ta[-1]), float(tb[-1])) - min(float(ta[0]), float(tb[0]))
    frac = min(1.0, searched((ta, ya), (tb, yb)) / span) if span > 0 else SEARCH
    got = shift_curve((tb, yb), (ta, ya), POINTS, frac, centred=True)
    if got is None:
        return {**out, "abstain": "short"}
    lags, mse, step = got
    ok = np.isfinite(mse)
    if not ok.any():                                     # no shift at which both vary: nothing to match
        return {**out, "abstain": "flat"}
    m = mse[ok]
    lo, hi = float(m.min()), float(m.max())
    if not hi > lo or np.mean(m <= lo + 0.05 * (hi - lo)) > FLAT:
        return {**out, "abstain": "flat"}
    typical = float(np.median(m)) - lo
    zero = int(np.argmin(np.abs(lags)))
    # another local minimum about as good as the best, with a worse match between them: a periodic shape - the shift
    # is not one number (the smallest of them is no better founded than the others), the signal abstains
    k = int(np.argmin(np.where(ok, mse, np.inf)))
    w = np.where(ok, mse, np.inf)
    local = (w <= np.r_[np.inf, w[:-1]]) & (w <= np.r_[w[1:], np.inf]) & (w <= lo + NEAR * typical)
    high = w > lo + HUMP * typical                       # inf (no overlap) counts as high: a gap between two minima
    above = np.r_[0, np.cumsum(high)]                    # high samples before each index: a hump between i and k
    for i in np.flatnonzero(local):
        a0, a1 = sorted((int(i), k))
        if above[a1 + 1] - above[a0] > 0:
            return {**out, "abstain": "periodic"}
    if abs(lags[k]) >= 0.95 * float(np.max(np.abs(lags[ok]))):
        return {**out, "abstain": "edge"}                # the best may lie beyond the shifts tried
    frac, den = _bottom(mse, k)
    later = float(lags[k] + frac * step)
    best = float(mse[k])
    if abs(k - zero) > 1 and not best <= EXPLAIN * float(mse[zero]):
        return {**out, "abstain": "notExplained"}
    # the uncertainty: the shift at which the misfit doubles (the parabola through the minimum) is that of one sample;
    # the samples where the shape changes each tell it again (their misfits independent): divided by the square root
    # of their number - never below a tenth of the grid's step (how well a parabola places a minimum between samples)
    curv = den / (2 * step * step) if den > 0 else 0.0
    dy = np.abs(np.diff(yb))
    active = max(1, int(np.count_nonzero(dy > 0.01 * dy.max()))) if len(dy) and dy.max() > 0 else 1
    unc = float(np.sqrt(max(best, 0.0) / curv / active)) if curv > 0 else step
    unc = max(unc, 0.1 * step)
    same_grid = len(ta) == len(tb) and np.allclose(ta, tb, rtol=0, atol=1e-9 * max(1.0, abs(float(tb[-1]))))
    coarse = max(float(np.median(np.diff(ta))), float(np.median(np.diff(tb))))
    return {**out, "later": later, "uncertainty": unc, "step": step, "floor": 0.0 if same_grid else coarse}


def _bottom(mse: np.ndarray, k: int) -> Tuple[float, float]:
    """`compare.refine` read where the misfit has risen to twice its least, not on the minimum's two neighbours: with
    noise those three points are the noise's own - a minimum placed by them, and a curvature (so an uncertainty) of
    theirs, was off by four times what it said (CMP-1). A match without noise is read on its neighbours, as before."""
    m, n = 1, len(mse)
    while k - m - 1 >= 0 and k + m + 1 < n and min(mse[k - m], mse[k + m]) < 2 * mse[k] and np.isfinite(mse[k - m - 1]) and np.isfinite(mse[k + m + 1]):
        m += 1
    if m < 2:
        return refine(mse, k)
    x = np.arange(-m, m + 1, dtype=np.float64)
    c2, c1, _ = np.polyfit(x, mse[k - m:k + m + 1], 2)
    if not c2 > 0:
        return refine(mse, k)
    return float(np.clip(-c1 / (2 * c2), -m, m)), float(2 * c2)


def _groups(votes: Sequence[Dict]) -> List[Dict]:
    """The votes that agree, together: sorted by their shift, each joins the group before it when within TOL x the
    combined uncertainty of it and the group, never below one grid step of either (an event between two samples - a
    step - is placed to within one sample). Each group: {later (the members' median: one signal off by its sample does
    not pull it), uncertainty (the members' combined, never below their robust scatter), signals, spread [lo, hi],
    shifted (told from 0: beyond TOL x its uncertainty and the coarse-sample floor)}."""
    runs: List[List[Dict]] = []
    for v in sorted(votes, key=lambda v: v["later"]):
        if runs:
            g = _summary(runs[-1])
            if abs(v["later"] - g["later"]) <= max(TOL * float(np.hypot(v["uncertainty"], g["uncertainty"])),
                                                   v["step"], g["step"]):
                runs[-1].append(v)
                continue
        runs.append([v])
    return [_summary(r) for r in runs]


def _summary(members: List[Dict]) -> Dict:
    xs = np.array([x["later"] for x in members])
    w = np.array([1.0 / x["uncertainty"] ** 2 for x in members])
    mid = float(np.median(xs))
    unc = max(float(1 / np.sqrt(w.sum())), 1.4826 * float(np.median(np.abs(xs - mid))))
    floor = max(x["floor"] for x in members)
    return {"later": mid, "uncertainty": unc, "step": max(x["step"] for x in members), "floor": floor,
            "signals": [x["name"] for x in members], "spread": [float(xs.min()), float(xs.max())],
            "shifted": abs(mid) > max(TOL * unc, floor)}


def drift(pairs: Sequence[Tuple[str, Series, Series]], lo: float, hi: float) -> Optional[Dict]:
    """The shift on the first, the middle and the last tenth of [lo, hi], signal by signal: two clocks at different rates make
    it grow through the run, evenly. {start, end (s: B later than A), t0, t1 (the first and last tenths' middles), rate (end - start
    over t1 - t0), signals} when every signal that can tell (a clear match in each) says it grew by the same,
    beyond TOL x its uncertainty, with the middle one halfway, and at least MIN_SUPPORT do; else None."""
    part = (hi - lo) / WINDOWS                # short enough that the growing shift is about one number within each
    if not part > 0:
        return None
    diffs, starts, ends, names = [], [], [], []

    def cut(s: Series, t0: float, t1: float) -> Series:
        t = np.asarray(s[0], dtype=np.float64)
        i0, i1 = np.searchsorted(t, t0, "left"), np.searchsorted(t, t1, "right")
        return t[i0:i1], np.asarray(s[1], dtype=np.float64)[i0:i1]
    for name, a, b in pairs[:DRIFT_SIGNALS]:
        v0, vm, v1 = (vote(name, cut(a, x, x + part), cut(b, x, x + part)) for x in (lo, 0.5 * (lo + hi - part), hi - part))
        if not all("later" in v for v in (v0, vm, v1)):
            continue
        tol = max(TOL * float(np.hypot(v0["uncertainty"], v1["uncertainty"])), max(v0["floor"], v1["floor"]),
                  v0["step"], v1["step"])
        d = v1["later"] - v0["later"]
        # within one window the shift itself grows by up to `inside`: each window's answer is one value in that range
        inside = abs(d) * part / (hi - lo - part)
        # a clock's rate: the shift grows evenly - the middle window's halfway between the first and the last
        if abs(vm["later"] - 0.5 * (v0["later"] + v1["later"])) > max(tol, inside):
            return None
        diffs.append((d, max(tol, inside)))
        starts.append(v0["later"])
        ends.append(v1["later"])
        names.append(name)
    if len(diffs) < MIN_SUPPORT:
        return None
    ds = [d for d, _ in diffs]
    # every signal grew by more than it can tell, and by the same (one pair of clocks)
    if not all(abs(d) > tol for d, tol in diffs) or max(ds) - min(ds) > max(tol for _, tol in diffs):
        return None
    t0, t1 = lo + part / 2, hi - part / 2
    s, e = float(np.median(starts)), float(np.median(ends))
    return {"start": _r(s), "end": _r(e), "t0": _r(t0), "t1": _r(t1), "rate": _r((e - s) / (t1 - t0), 3), "signals": names}


def estimate(pairs: Sequence[Tuple[str, Series, Series]], lo: float, hi: float) -> Optional[Dict]:
    """The shift between two runs from these pairs (name, A on B's clock, B; the caller orders them - the parted
    first - and caps them at VOTERS): {later, uncertainty, signals (the shifted group's), groups (every group: later,
    uncertainty, signals, shifted), abstained {reason: n}, drift} - or None when no group of MIN_SUPPORT signals is
    shifted and the clocks do not drift. A group of fewer than MIN_SUPPORT that is not shifted is left out (abstained
    "alone")."""
    votes: List[Dict] = []
    abstained: Dict[str, int] = {}
    for name, a, b in pairs[:VOTERS]:
        v = vote(name, a, b)
        if "later" in v:
            votes.append(v)
        else:
            abstained[v["abstain"]] = abstained.get(v["abstain"], 0) + 1
    # a group of one signal NOT shifted is that signal's own timing, as one shifted signal is (MIN_SUPPORT both ways): a
    # common input recorded alike in both runs must not stand as "the others are not shifted" - lined up by the shift
    # it would part where it never did, and weaken a shift that explains every parting
    groups = []
    for g in _groups(votes):
        if g["shifted"] or len(g["signals"]) >= MIN_SUPPORT:
            groups.append(g)
        else:
            abstained["alone"] = abstained.get("alone", 0) + len(g["signals"])
    shifted = sorted((g for g in groups if g["shifted"] and len(g["signals"]) >= MIN_SUPPORT),
                     key=lambda g: (-len(g["signals"]), abs(g["later"])))
    # the clock rate: read on the shifted group's signals, else on every signal that voted
    first = shifted[0] if shifted else None
    by = set(first["signals"]) if first else {v["name"] for v in votes}
    dr = drift([p for p in pairs if p[0] in by], lo, hi) if by else None
    if first is None and dr is None:
        return None
    if first is None:
        assert dr is not None
        later, unc, signals = 0.5 * (dr["start"] + dr["end"]), 0.5 * abs(dr["end"] - dr["start"]), list(dr["signals"])
    else:
        later, unc, signals = first["later"], first["uncertainty"], first["signals"]
        # placed between the curve's grid points by each of its signals' own samples, the median of them
        by_name = {n: (a, b) for n, a, b in pairs}
        fine = [f for f in (_refine(*by_name[n], later, first["step"]) for n in signals if n in by_name) if f is not None]
        if fine:
            later = float(np.median(fine))
            if len(fine) >= 3:                       # their scatter says how sure (two may agree by chance)
                unc = max(min(unc, 1.4826 * float(np.median(np.abs(np.array(fine) - later)))), 1e-9 * max(1.0, abs(later)))
        else:                                        # noisy: how far its signals are from each other counts whole
            unc = max(unc, 0.5 * (first["spread"][1] - first["spread"][0]))
    return {"later": _r(later), "uncertainty": _r(unc, 3), "signals": signals,
            "groups": [{"later": _r(g["later"]), "uncertainty": _r(g["uncertainty"], 3), "signals": g["signals"],
                        "shifted": bool(g["shifted"])} for g in groups],
            "abstained": abstained, **({"drift": dr} if dr else {})}


SHARP = 0.05        # a match placed between samples: its misfit under this share of the misfit one grid step to either side
REFINE_ITER = 48    # the golden-section steps that place a shift between the grid's points (0.618^48 of the bracket)


def _refine(a: Series, b: Series, s0: float, h: float) -> Optional[float]:
    """The shift (B later than A) near `s0` at which A moved by it matches B best - read on B's own samples (A between
    its samples by straight lines; every sample of the overlap counts): the largest correlation, found by golden section
    within one step `h` of the curve's grid either way. The curve places a minimum between its grid points by a parabola
    - 17 ms off on 5 Hz data, and an exactly shifted copy lined up by it still parted; at the true shift of a copy the
    match is exact. None when it cannot be read (fewer than 8 samples overlap, no variation), and with noise: a straight
    line between two noisy samples has less noise than either, so the best match is drawn to a shift that falls between
    samples (0.5065 for a true 0.5 at 50 Hz). Only a match that is SHARP - far better than a step to either side - is
    placed by it; else the curve's own minimum stands (CMP-1)."""
    ta, ya = np.asarray(a[0], dtype=np.float64), np.asarray(a[1], dtype=np.float64)
    tb, yb = np.asarray(b[0], dtype=np.float64), np.asarray(b[1], dtype=np.float64)
    ok_a, ok_b = np.isfinite(ya), np.isfinite(yb)
    ta, ya, tb, yb = ta[ok_a], ya[ok_a], tb[ok_b], yb[ok_b]
    if len(ta) < 8 or len(tb) < 8:
        return None
    lo_, hi_ = s0 - h, s0 + h
    m = (tb - hi_ >= ta[0]) & (tb - lo_ <= ta[-1])                # B's samples A covers at every shift tried
    if m.sum() < 8:
        return None
    t, y = tb[m], yb[m] - yb[m].mean()
    sy = float(np.sqrt(np.dot(y, y)))

    def miss(s: float) -> float:
        x = np.interp(t - s, ta, ya)
        x = x - x.mean()
        sx = float(np.sqrt(np.dot(x, x)))
        return 1.0 - float(np.dot(x, y)) / (sx * sy) if sx > 0 and sy > 0 else np.inf
    g = (np.sqrt(5.0) - 1.0) / 2.0
    x1, x2 = hi_ - g * (hi_ - lo_), lo_ + g * (hi_ - lo_)
    f1, f2 = miss(x1), miss(x2)
    if not (np.isfinite(f1) and np.isfinite(f2)):
        return None
    for _ in range(REFINE_ITER):
        if f1 <= f2:
            hi_, x2, f2 = x2, x1, f1
            x1 = hi_ - g * (hi_ - lo_)
            f1 = miss(x1)
        else:
            lo_, x1, f1 = x1, x2, f2
            x2 = lo_ + g * (hi_ - lo_)
            f2 = miss(x2)
    return 0.5 * (lo_ + hi_) if min(f1, f2) <= SHARP * min(miss(s0 - h), miss(s0 + h)) else None


def place(a: Series, b: Series, later: float, step: float) -> float:
    """One signal's shift placed between the curve's grid points where its match is sharp (`_refine`), else as it is."""
    fine = _refine(a, b, later, step)
    return later if fine is None else fine


NOISE_LEFT = 1.5    # ... or down to the runs' own noise: what is left is within this many times it ...
NOISE_GAIN = 0.5    # ... and at most half of what it was


def explains(a: Series, b: Series, later: float) -> bool:
    """Whether moving A `later` s later takes their difference away: down to EXPLAIN of what it was - or down to the two
    runs' own noise, which no shift takes away (CMP-1: two noisy signals half a second apart were not said to be)."""
    taken, left = gain(a, b, later)
    ya, yb = np.asarray(a[1], dtype=np.float64), np.asarray(b[1], dtype=np.float64)
    if taken <= EXPLAIN:
        return True
    noise = float(np.hypot(_noise(ya[np.isfinite(ya)]), _noise(yb[np.isfinite(yb)])))
    return taken <= NOISE_GAIN and left <= NOISE_LEFT * noise


def gain(a: Series, b: Series, later: float) -> Tuple[float, float]:
    """How much of A - B a shift removes: (the RMS of A - B with A moved `later` s later over the RMS as it is, the RMS
    that is left) - on B's samples where both have data either way (an angle the short way round)."""
    ta, ya = np.asarray(a[0], dtype=np.float64), np.asarray(a[1], dtype=np.float64)
    tb, yb = np.asarray(b[0], dtype=np.float64), np.asarray(b[1], dtype=np.float64)
    lo, hi = max(ta[0], ta[0] + later), min(ta[-1], ta[-1] + later)
    m = (tb >= lo) & (tb <= hi)
    if m.sum() < 8:
        return 1.0, np.inf
    before = np.interp(tb[m], ta, ya) - yb[m]
    after = np.interp(tb[m] - later, ta, ya) - yb[m]
    rb, ra = float(np.sqrt(np.nanmean(before ** 2))), float(np.sqrt(np.nanmean(after ** 2)))
    return (ra / rb if rb > 0 else 1.0), ra


def between(pairs: Sequence[Tuple[str, Series, Series]]) -> Optional[Dict]:
    """IV10 for a comparison that has no judge of its own (Compare, `cli compare`, [[differences]]): `estimate`'s
    shifted group, kept only when moving A by it takes each signal's own difference away (`explains`),
    in at least MIN_SUPPORT of them (the shapes' match is not enough by itself: the values must come together). The
    same answer as `estimate` with `signals` the confirmed ones; None otherwise."""
    if not pairs:
        return None
    lo = max(max(float(a[0][0]), float(b[0][0])) for _, a, b in pairs)
    hi = min(min(float(a[0][-1]), float(b[0][-1])) for _, a, b in pairs)
    est = estimate(pairs, lo, hi) if hi > lo else None
    if est is None or not any(g["shifted"] and len(g["signals"]) >= MIN_SUPPORT for g in est["groups"]):
        return None
    by = {n: (a, b) for n, a, b in pairs}
    ok = [n for n in est["signals"] if n in by and explains(*by[n], est["later"])]
    if len(ok) < MIN_SUPPORT:
        return None
    return {**est, "signals": ok}
