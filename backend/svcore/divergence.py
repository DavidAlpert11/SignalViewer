"""IV5: where did two runs part - which signals came apart first, and in what order, read from the recordings.

Two runs of one system (an input parameter changed between them), lined up in time. For every signal both have, the
difference A - B on the union of both runs' own samples (every sample counts: the largest difference between two
piecewise-linear curves is at a sample of one of them - compare.py, C1); an angle is unwrapped before it is resampled
and its difference taken the short way round. Each signal's threshold comes from its own noise and from the resolution
its values are written with - never from a share of its range by itself: the owner's main case is a deterministic
simulation, where any difference beyond the written digits is real (a 1 % floor hid a 0.3 % parameter change, and set
a signal's parting time by its range rather than by when it parted). At each sample:

    threshold = max(k x sqrt(noise_A^2 + noise_B^2), 1.5 x resolution at that size, floor x range)

noise: that of A - B itself (`d_noise`: its higher differences, `_noise` - a smooth noise-free difference reads ~0; noise
the two runs share cancels there and is none; independent, it reads sqrt(noise_A^2 + noise_B^2) all the same, each
run's own, so one rule covers both); resolution: the step
the values are written / stored with at that magnitude (`resolution`: decimal digits of a CSV - fixed decimals or
significant digits -, float32 / float64 precision, none for a signal of a few levels); floor: the user's own "ignore differences smaller than this share of the range" (0 by default: a
solver's numeric chatter); range: the larger of the two runs' ranges over the whole overlap (an angle: at most one
turn). All read on the whole overlap, so a signal's threshold is the same whatever range is looked at. Each signal says
which part set it (`thresholdFrom`).

Two regimes, chosen per signal from the data (`threshold`): noise-free (a simulation: both runs' noise at the level of
their rounding; or A - B's own noise at the level of the two runs' rounding - two runs that carry the same noise) -
|A - B| is compared sample by sample, partings are exact; measured (anything else) - the noise is
read from A - B itself about its running median (so low-passed sensor noise and an ADC's steps count as noise, which
each run's own white noise misses), the running median of A - B (its level) is compared with the threshold - and its
means over longer stretches with their own standard errors, read at their own time scale (`mean_scales`: a lasting
change far below the noise of one sample) -, and a
short raw excursion above SPIKE x it parts too (the spike rule: no event is smoothed away), and so does a scatter of
A - B clearly above its usual in one run - a vibration the running median follows and smooths away (`spread`); the
time then carries an uncertainty (`tUncertainty`).

A signal PARTS at the first sample from which its difference (noise-free: |A - B|; measured: the level, the raw
difference for a spike, the scatter for a spread) stays above its threshold for `persist` samples in a row (as What changed's first change,
`firstchange.first_change`). Signals that never part are *same*; constant ones, clocks and
counters are left out with the reason (`firstchange.uninformative`), a constant that differs between the runs (a
parameter written as a column) with both values.

Earlier is a candidate, not a cause: where the runs parted shows how a change spread, not what caused it.
"""
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.compare import _grid, _on, _union, _unwrap, _wrap, angle_period
from svcore.decimate import minmax_decimate
from svcore.holes import holes
from svcore.firstchange import lag, time_itself, uninformative

Series = Tuple[np.ndarray, np.ndarray]
CHAIN_MAX = 10          # the earliest ranked signals whose differences are lined up against each other (a lag each pair)
LAG_POINTS = 20000      # a difference resampled for the lag (firstchange.lag works on at most this many points)


def _f(a) -> np.ndarray:
    return np.asarray(a, dtype=np.float64)


def _samples(s: Series) -> Tuple[np.ndarray, np.ndarray]:
    """A run's samples of a signal: its numbers, one per moment (the last of several at one time). A NaN is no sample (a table with sparse columns - bytes sent and bytes
    received on one time column - writes NaN in every row the other column fills): a long stretch without a number is
    a hole like any other (`gaps`), a NaN between two numbers is not a stretch of no data."""
    t, y = _f(s[0]), _f(s[1])
    ok = np.isfinite(y)
    if not ok.all():
        t, y = t[ok], y[ok]
    if len(t) > 1:
        same = t[1:] == t[:-1]
        if same.any():            # several samples at one moment (a log's start messages, a duplicated row): the run
            keep = np.r_[~same, True]   # holds the last of them from there - one sample a moment, as every rule reads it
            t, y = t[keep], y[keep]
    return t, y


def _r(v: float) -> Optional[float]:
    return float(f"{v:.6g}") if np.isfinite(v) else None


MEDIAN_SCREEN = 4096    # from this many values a median is found by a strided screen, then a partition of the few left


def _median(x: np.ndarray):
    """`np.median(x)` of a 1-D array, the SAME number (IV perf): the middle order statistics are bracketed by two values
    of a sorted strided sample of x, every value is counted against the bracket, and only the values inside it (a few
    %) are partitioned - numpy's partition of all of them took about 1 ms per 100 000 values, most of `prepare`. When the
    bracket misses the middle (a strided sample of an odd shape) or the values are not all comparable (NaN): np.median."""
    n = len(x)
    if n < MEDIAN_SCREEN:
        return np.median(x)
    k1, k2 = (n - 1) // 2, n // 2
    s = np.sort(x[::max(16, n // 4096)])                     # about 4096 values: a short sort, a narrow bracket
    m = len(s)
    c = 2.0 * np.sqrt(m)                                      # 4 standard errors of a sample quantile's rank
    lo, hi = s[max(0, int(k1 / (n - 1) * (m - 1) - c))], s[min(m - 1, int(k2 / (n - 1) * (m - 1) + c) + 1)]
    below = int(np.count_nonzero(x < lo))
    inside = (x >= lo) & (x <= hi)
    n_in = int(np.count_nonzero(inside))
    if not (below <= k1 and below + n_in > k2 and below + n_in + int(np.count_nonzero(x > hi)) == n):
        return np.median(x)
    band = np.partition(x[inside], [k1 - below, k2 - below])
    # np.median's own last step: the mean of the middle one or two
    return np.mean(band[[k1 - below, k2 - below]] if k2 > k1 else band[k1 - below:k1 - below + 1])


def _rows_median(a: np.ndarray) -> np.ndarray:
    """`np.median(a, axis=1)` of a 2-D array, the SAME numbers (IV perf): each row sorted (numpy's sort of short rows is
    3 - 12 times faster than its partition, which np.median uses), the mean of its middle one or two as np.median takes
    it; a row holding a NaN is NaN, as there."""
    w = a.shape[1]
    s = np.sort(a, axis=1)
    mid = np.mean(s[:, (w - 1) // 2:w // 2 + 1], axis=1)
    nan = np.isnan(s[:, -1])
    return np.where(nan, np.nan, mid) if nan.any() else mid


NOISE_SAMPLES, NOISE_CHUNKS = 1 << 18, 8   # the white noise is read on 8 stretches of 32768 samples spread over the run


def _stretches(x: np.ndarray) -> List[np.ndarray]:
    """At most NOISE_SAMPLES samples in NOISE_CHUNKS consecutive stretches spread evenly over `x` (a long run: its
    beginning, middle and end all count; differences need neighbours, so never a stride)."""
    if len(x) <= NOISE_SAMPLES:
        return [x]
    size = NOISE_SAMPLES // NOISE_CHUNKS
    starts = np.linspace(0, len(x) - size, NOISE_CHUNKS).astype(np.int64)
    return [x[s0:s0 + size] for s0 in starts]


FLAT_RUN = 8            # a run of at least this many equal values is a value the signal RESTS on (a saturation, a
                        # limit, a held code): it tells nothing of the noise and must not vote for "no noise"


def _live(x: np.ndarray) -> List[np.ndarray]:
    """The pieces of `x` between the values it rests on (runs of FLAT_RUN or more equal values left out). A signal
    flat at a limit for 90 % of a run and alive for 10 % is read on its 10 %."""
    if len(x) < FLAT_RUN:
        return [x]
    new = np.r_[True, x[1:] != x[:-1]]
    rid = np.cumsum(new) - 1
    flat = np.bincount(rid)[rid] >= FLAT_RUN
    if not flat.any():
        return [x]
    idx = np.flatnonzero(~flat)
    if not len(idx):
        return []
    cut = np.flatnonzero(np.diff(idx) > 1) + 1
    return [x[g] for g in np.split(idx, cut) if len(g) >= FLAT_RUN]


def _noise(y: np.ndarray) -> float:
    """A run's own white noise, from its k-th differences (k = 2 .. 6): the robust scale of each (1.4826 x its median
    absolute deviation), scaled to the noise of one sample (the k-th difference of white noise of std s has std sqrt(C(2k, k)) s;
    sample_noise divides by sqrt(2)), the SMALLEST of them. White noise reads the same at every k; a smooth signal's
    curve shrinks with each difference (by its step x its frequency), so a noise-free simulation reads ~0, not its own
    curvature. Read on `_stretches` of the run (cheap on millions of samples), on their `_live` pieces only."""
    pieces = [q for p in _stretches(y) for q in _live(p[np.isfinite(p)])]
    # the pieces end to end, each difference taken once on all of them (IV perf: a recording resting on its limits
    # has thousands of pieces); a difference that reaches across two pieces is left out
    x = np.concatenate(pieces) if pieces else np.zeros(0)
    pid = np.repeat(np.arange(len(pieces)), [len(q) for q in pieces]) if len(pieces) > 1 else None
    cur = np.diff(x)
    best = np.inf
    for j, c in enumerate((6.0, 20.0, 70.0, 252.0, 924.0)):
        # sample_noise takes one more difference: of each stretch alone, then all of them together - and that is the
        # next order's
        cur = np.diff(cur)
        dd = cur if pid is None else cur[pid[:len(cur)] == pid[j + 2:]]
        n = 1.4826 * float(_median(np.abs(dd - _median(dd)))) / np.sqrt(2.0) if len(dd) >= 8 else 0.0
        best = min(best, n * np.sqrt(2.0 / c))
    return float(best) if np.isfinite(best) else 0.0


DISCRETE_LEVELS = 32    # at most this many distinct values: levels, not a rounded continuous value
RES_SAMPLES = 20000     # values read for the resolution: a property of how the numbers are written, not a statistic


POW10_OFFSET = 400
_POW10 = 10.0 ** np.arange(-POW10_OFFSET, 309, dtype=np.float64)     # 10^k by a look-up (a power per value is slow)


def _decimal_steps(v: np.ndarray, eps: float) -> np.ndarray:
    """Each value's last decimal digit: the coarsest power of ten (1e6 at most, at most the value's own leading digit,
    down to the float's precision of it) that makes it a whole number to within its own float precision; its float
    precision (eps x |v|) when there is none (binary data, computed in memory). Read RELATIVE to each value's size, so
    a value written with N significant digits has its step at any size - 1e-17 written with 10 digits steps by 1e-26
    (a fixed range of powers, 1e6 .. 1e-15, read every value under 1e-6 at the float's precision: a decay to 0 in a
    CSV parted from the same decay in full)."""
    step = np.abs(v) * eps
    todo = v != 0
    finest = 16 * eps * np.abs(v)                              # a digit below this is the float's noise, not a digit
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        top = np.minimum(6.0, np.floor(np.log10(np.abs(np.where(todo, v, 1.0)))))
    idx = np.flatnonzero(todo)                                 # the values still without their digit
    vv, tt, ff = v[idx], top[idx].astype(np.int64) + POW10_OFFSET, finest[idx]
    for j in range(23):                                        # coarsest first: 6 .. top - 22 below the leading digit
        if not len(idx):
            break
        unit = _POW10[tt - j]
        live = unit >= ff                                      # below its float's precision: no digit there, ever
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):    # 1e300: never a whole number - right
            w = vv / unit
            whole = (np.abs(w - np.rint(w)) <= 4 * eps * np.abs(w)) & live
        step[idx[whole]] = np.maximum(unit[whole], step[idx[whole]])
        keep = live & ~whole
        idx, vv, tt, ff = idx[keep], vv[keep], tt[keep], ff[keep]
    return step


Resolution = Tuple[np.ndarray, np.ndarray, float]


RES_DISTINCT = 20       # a decade tells its step from at least this many distinct values; fewer: it inherits one


def resolution(y: np.ndarray) -> Resolution:
    """How finely the values are written or stored - two runs that agree differ by up to this from rounding alone.
    (decades, steps, eps): the step in each decade of magnitude (10^decade <= |v| < 10^(decade+1)), never finer in a
    larger decade; eps: the float's own precision (float32 told apart by its values), the floor at any magnitude.
    Read on the DISTINCT values: a value a signal rests on (a saturation at 100.000, a limit, a setpoint of 10.0000)
    is one value however long it holds, and a round value carries no information about the step (its trailing zeros
    were written too): it must not vote for a coarse one. In each decade with at least RES_DISTINCT distinct values,
    the step is the 25th percentile of their last-digit steps (`_decimal_steps`): the finest step a good share of them
    needs (a value ending in a zero by chance, one in ten, does not count; an integer signal's step stays 1). A decade
    with fewer inherits from the nearest one with enough, by the format the informative decades show: fixed decimals
    (the same step at every size) or significant digits (x 10 per decade) - with one informative decade, significant
    digits upward (the coarser: rounding alone never parts) and its own step downward (the same). A signal of a few
    levels (`DISCRETE_LEVELS`: a step, a state, a command) has no step: its values are exact and a difference of one
    level is real. Read on at most RES_SAMPLES values spread evenly over the run (a property of how the numbers are
    written, not a statistic): cheap on any length."""
    none = np.zeros(0, dtype=np.int64), np.zeros(0)
    f = y[np.isfinite(y)]
    if not len(f):
        return none[0], none[1], float(np.finfo(np.float64).eps)
    v = f[np.linspace(0, len(f) - 1, min(len(f), RES_SAMPLES)).astype(np.int64)].astype(np.float64)
    v = np.unique(v[v != 0])
    # stored as float32 (and read as float64): every value float32-exact, within float32's range (1e300 is no float32)
    # - evidence from more than a few levels, or from a level that is no short decimal (0.74 kept as float32 reads
    # 0.7400000095...: a float32 of a decimal; 1e6 and 1000001 are float32-exact by chance and short)
    big = float(np.finfo(np.float32).max)
    exact32 = len(v) > 0 and float(np.abs(v).max()) <= big and bool(np.array_equal(v.astype(np.float32).astype(np.float64), v))
    single = y.dtype == np.float32 or (exact32 and (len(v) > DISCRETE_LEVELS
                                                    or any(float("%.9g" % x) != x for x in v[:DISCRETE_LEVELS])))
    eps = float(np.finfo(np.float32 if single else np.float64).eps)
    if len(v) <= DISCRETE_LEVELS:
        return none[0], none[1], eps
    st = _decimal_steps(v, eps)
    e = np.floor(np.log10(np.abs(v))).astype(np.int64)
    dec, inv, cnt = np.unique(e, return_inverse=True, return_counts=True)
    info = cnt >= RES_DISTINCT
    if not info.any():
        info = cnt == cnt.max()
    steps = np.array([float(np.percentile(st[inv == j], 25)) for j in range(len(dec))])
    di, si = dec[info], steps[info]
    sig = len(di) < 2 or float(np.polyfit(di.astype(float), np.log10(si), 1)[0]) > 0.5
    for j in np.flatnonzero(~info):
        below = np.flatnonzero(di < dec[j])
        if len(below):                                         # from the nearest decade below, as the format implies
            k = below[-1]
            steps[j] = si[k] * (10.0 ** (dec[j] - di[k]) if sig else 1.0)
        else:                                                  # below every informative decade: the smallest's step
            steps[j] = si[0]
    return dec, np.maximum.accumulate(steps), eps


def _decade(m: np.ndarray) -> np.ndarray:
    """The decade of each magnitude (floor of log10; NaN for 0) - read once for both runs' `_res_at`."""
    with np.errstate(divide="ignore"):
        return np.floor(np.log10(np.where(m > 0, m, np.nan)))


def _res_at(r: Resolution, m: np.ndarray, e: Optional[np.ndarray] = None) -> np.ndarray:
    """The rounding step at magnitudes `m` (`e`: their `_decade`, when known): its decade's (below the smallest decade
    seen: the smallest's - coarser, the safe side; above the largest: the largest's), never below the float's precision."""
    dec, steps, eps = r
    if not len(dec):
        return eps * m
    if e is None:
        e = _decade(m)
    # steps[searchsorted(dec, e, "right") - 1], clipped, for whole decades (a decade with no step of its own takes the
    # one below): a table over dec's span - a few passes, not a search per sample. NaN (no size) takes dec[0]'s.
    span = int(dec[-1] - dec[0])
    table = steps[np.searchsorted(dec, dec[0] + np.arange(span + 1), "right") - 1]
    k = np.fmin(np.fmax(e - dec[0], 0.0), float(span)).astype(np.int64)
    return np.maximum(table[k], eps * m)


RATIO_CAP = 1e9         # |A - B| / threshold is given up to this (a noise-free pair: the threshold is tiny)
HEAT_LO, HEAT_HI = 0.1, 1000.0   # the heat map's log scale: background below a tenth of the threshold, full at 1000 x
RESOLUTION_SAFETY = 1.5     # rounding alone makes two values differ by at most one step (linear interpolation
                            # between samples too: a mix of errors of half a step); two steps written is a real difference


NOISE_FREE_RES = 0.35  # white noise up to this x the rounding step at a typical size is rounding (a uniform error: 0.29)
NOISE_FREE_EPS = 8.0   # ... or up to this many float eps x the signal's scale: arithmetic, not noise
NOISE_FREE_REL = 1e-9  # ... or up to this share of its scale: what is left of a smooth curve in its 6th difference
                       # sampled 300 times a period or more (a sensor's noise is 1e-7 of its range at the very best)
NOISE_FREE_REVERSALS = 0.2   # ... and its changes turn back at most this often (`reversals`)
REVERSAL_CHANGES = 20        # ... read only on a signal with more changes than this (a command of three steps: no)
SPIKE = 2.0            # measured: a raw |A - B| above SPIKE x the threshold for `persist` samples parts too (short events)
LEVEL_WINDOWS = 200    # measured: the running median's window - at most 1/200 of the overlap, unless the noise is slower
CORR_TIMES = 10        # ... and at least this many of the difference's noise correlation times
QUIET_QUANTILE = 5     # measured: the noise is also read on the quietest twentieth of the windows (`measured_noise`)
NOISE_QUANTILE = 20    # measured: the noise is the 20th percentile of the windows' robust scales (a parted stretch does
                       # not inflate it)


def _corr_time(e: np.ndarray) -> int:
    """The noise's correlation time in samples: the first lag where its autocorrelation falls below 1/2 (white: 1),
    the autocovariances of `_stretches` of it added up (a lag needs neighbours, not a stride; a stretch where the
    difference is flat adds nothing, so a mostly-flat run is read on where it lives)."""
    parts = [p[np.isfinite(p)] for p in _stretches(e)]
    parts = [p - p.mean() for p in parts if len(p) >= 16]
    if not parts:
        return 1
    size = min(len(p) for p in parts) // 2
    ac = np.zeros(size)
    for p in parts:
        f = np.fft.rfft(p, 2 * len(p))
        ac += np.fft.irfft(f * np.conj(f))[:size]
    if ac[0] <= 0:
        return 1
    below = np.flatnonzero(ac / ac[0] < 0.5)
    return int(below[0]) if len(below) else size


def _quiet_tau(x: np.ndarray, sc: np.ndarray, w: int, tau: int) -> int:
    """The noise's correlation time read on the quiet windows (scatter at most twice their 5th percentile) when they
    are not all of them: a difference that lasts - an oscillation in one run - is no noise, and its period read as the
    noise's correlation time made every window's chance look large (the limits it sets grew with it). Never above
    the time read on the whole."""
    pos = sc[np.isfinite(sc) & (sc > 0)]
    if len(pos) < 2:
        return tau
    quiet = np.flatnonzero(sc <= 2.0 * float(np.percentile(pos, QUIET_QUANTILE)))
    if len(quiet) >= len(sc) or len(quiet) < 2:
        return tau
    return min(tau, _corr_time(np.concatenate([x[j * w:(j + 1) * w] for j in quiet])))


def _filled(d: np.ndarray) -> np.ndarray:
    """`d` with its gaps (no data in one run) filled from its neighbours - so the medians below are whole-array ones."""
    ok = np.isfinite(d)
    if ok.all() or not ok.any():
        return d
    i = np.arange(len(d))
    return np.interp(i, i[ok], d[ok])


Blocks = Tuple[np.ndarray, int]


def level_blocks(d: np.ndarray, w: int) -> Blocks:
    """`running_median` before it is interpolated back to every sample: (the median of five blocks around each block,
    the block's size) - a few hundred numbers that give the level at any sample (`level_at`; IV perf: what a pair keeps)."""
    x = _filled(d)
    n = len(x)
    bsz = max(1, w // 5)
    nb = -(-n // bsz)
    pad = np.r_[x, np.full(nb * bsz - n, x[-1])]
    bm = _rows_median(pad.reshape(nb, bsz))
    if nb >= 5:
        ext = np.r_[np.full(2, bm[0]), bm, np.full(2, bm[-1])]
        bm = _rows_median(np.lib.stride_tricks.sliding_window_view(ext, 5))
    return bm, bsz


def level_at(b: Blocks, i: np.ndarray) -> np.ndarray:
    """The running median at the samples `i` (indices) from its `level_blocks`."""
    bm, bsz = b
    return np.interp(i, (np.arange(len(bm)) + 0.5) * bsz - 0.5, bm)


def running_median(d: np.ndarray, w: int) -> np.ndarray:
    """The difference's level: a running median over about `w` samples, by blocks (cheap on millions of samples): the
    median of each block of w // 5, then the median of five blocks around each, interpolated back to every sample. A
    median keeps a step's edge where it is (within a block) and ignores spikes (those are the spike rule's)."""
    return level_at(level_blocks(d, w), np.arange(len(d)))


def _scale(blk: np.ndarray, rms: bool) -> np.ndarray:
    """Each row's scatter about its median: 1.4826 x its median absolute deviation, or (`rms`) its RMS about it."""
    dev = np.abs(blk - _rows_median(blk)[:, None])
    return np.sqrt(np.mean(dev * dev, axis=1)) if rms else 1.4826 * _rows_median(dev)


def _few_values(d: np.ndarray) -> bool:
    """A - B takes at most DISCRETE_LEVELS values (read on RES_SAMPLES spread over it): a difference of quantised runs."""
    f = d[np.isfinite(d)]
    if not len(f):
        return False
    v = f[np.linspace(0, len(f) - 1, min(len(f), RES_SAMPLES)).astype(np.int64)]
    return len(np.unique(v)) <= DISCRETE_LEVELS


def window_scatters(x: np.ndarray, w: int, rms: bool = False) -> np.ndarray:
    """The robust scale (1.4826 x the median absolute deviation) of x in each whole window of `w` samples - read once,
    for the usual noise (`measured_noise`) and the local one (`local_noise`). `rms`: A - B of a few values (two
    coarsely quantised sensors: it is 0 or one step, now and then two) - a MAD jumps between 0 (the window left out)
    and one step x 1.48 (a noise 2 - 4 x too large: a 3-step offset was 'the same'); its RMS about the median is the
    scatter it has. A stretch apart is still kept out by the NOISE_QUANTILE of the windows."""
    blk = x[:len(x) // w * w].reshape(-1, w)
    return _scale(blk, rms)


def measured_noise(x: np.ndarray, sc: np.ndarray, w: int, r: float = 0.0,
                   moving: Optional[np.ndarray] = None) -> float:
    """The noise of A - B itself (so noise correlated in time counts - a sensor's low-passed noise, an ADC's steps):
    the robust scale (1.4826 x the median absolute deviation) of d about its level (`x`: d less its level) in each
    window of `w` samples (`sc`: `window_scatters`), the
    NOISE_QUANTILE-th percentile of them - of the windows where it is not 0 (where both runs rest on one value - d
    constant, or an ADC's code flickering now and then - half a window or more of d is one value and its MAD is 0: it
    tells nothing of the noise, and a mostly-flat signal is read on where it lives). And read where the runs are
    together even when that is a small part of the run (an oscillation from 5 s of 60 is no noise of 90 % of the
    windows): the 5th percentile counts too, each quantile brought to the windows' typical scatter by its own bias (a
    window's scale has a relative standard error `r`: the q-th percentile lies z_q r below the middle), the lower of the
    two read at the NOISE_QUANTILE again - one value when the noise is the same throughout."""
    if len(x) < w or w < 2:
        x = x[np.isfinite(x)]
        return float(1.4826 * _median(np.abs(x - _median(x)))) if len(x) else 0.0
    # (a window with no data in one run: NaN, left out too). `moving`: the windows where A moves - there a scatter of
    # exactly 0 is a reading too: the runs carried the very same values while they moved (no noise of A - B)
    sc = sc[(sc > 0) | ((sc == 0) & moving[:len(sc)])] if moving is not None else sc[sc > 0]
    if not len(sc):
        return 0.0
    return _quiet(sc, r)


def _quiet(sc: np.ndarray, r: float) -> float:
    """The usual of windows' scatters (`measured_noise`): their NOISE_QUANTILE-th percentile, or the QUIET_QUANTILE-th
    brought to it by its bias (z_q r) when that is lower."""
    q20, q5 = (float(v) for v in np.percentile(sc, [NOISE_QUANTILE, QUIET_QUANTILE]))
    return min(q20, q5 * (1.0 - 0.84 * r) / (1.0 - 1.645 * r)) if r > 0 else q20


LOCAL_WINDOWS = 5      # measured: the local noise is the median of this many neighbouring windows' scatters


def local_noise(x: np.ndarray, sc: np.ndarray, w: int, usual: float, rms: bool = False,
                cap: Optional[np.ndarray] = None) -> np.ndarray:
    """The noise of A - B in each window of `w` samples (a measured pair; the last window takes the rest - sample i is
    in window min(i // w, windows - 1), `_per_sample`): the robust scatter (1.4826 x MAD) of d about its level (`x`: d less its level;
    `sc`: its whole windows' `window_scatters`) in each window, the median of LOCAL_WINDOWS neighbouring windows, never
    below the usual (global) noise. Noise that follows the signal - multiplicative noise, a sensor noisier in one phase in both runs, a
    nonlinear function of a noisy value (a quaternion's component: its noise grows with the angle) - is judged where
    it is, not by its calmest stretch. About its level, so a step does not inflate it; a MAD and a median of windows,
    so a short spike, or one window's event, does not hide behind it. A scatter that rises in ONE run (a vibration)
    raises it too: that is the spread rule's to find."""
    nb = max(1, len(x) // w)
    m = (nb - 1) * w                                           # equal windows; the last one takes the rest
    last = x[m:][np.isfinite(x[m:])]
    sc = np.r_[sc[:nb - 1], _scale(last[None, :], rms)[0] if len(last) else np.nan]
    sc = np.where(np.isfinite(sc), sc, usual)                  # a window with no data in one run: the usual noise
    if nb >= LOCAL_WINDOWS:
        h = LOCAL_WINDOWS // 2
        ext = np.r_[np.full(h, sc[0]), sc, np.full(h, sc[-1])]
        sc = _rows_median(np.lib.stride_tricks.sliding_window_view(ext, LOCAL_WINDOWS))
    if len(sc) >= 3:
        # the larger of a window's and its two neighbours': where the noise stops (a motor switched off in both runs)
        # the window it stops in reads the quiet side's - its median of windows is mostly quiet - while its first
        # samples are still noisy, and the level and the raw samples there parted (T3-W3)
        sc = np.fmax(sc, np.fmax(np.r_[sc[0], sc[:-1]], np.r_[sc[1:], sc[-1]]))
    if cap is not None:                                        # never beyond what BOTH runs' own scatter explains there
        sc = np.minimum(sc, cap[:len(sc)] if len(cap) >= len(sc) else np.r_[cap, np.full(len(sc) - len(cap), cap[-1])])
    return np.maximum(sc, usual)


def both_grow(ra_: np.ndarray, rb_: np.ndarray, w: int, usual: float, r: float) -> np.ndarray:
    """How far the local noise of A - B may rise above its usual, per window of `w`: as far as BOTH runs' own scatter
    (each about its own running median) rose above its own usual there - noise that grows with the signal, or in a
    noisier phase, grows in both. A scatter that rises in ONE run only (an oscillation, a vibration, one sensor
    noisier) is a difference between them, never noise of the pair: it is left above the threshold for the rules to
    see (a B that rings at 50 x the noise from 5 s was 'the same' - the local noise was the ringing itself). With the
    local noise's own chance (3 standard errors of a median of LOCAL_WINDOWS windows: 1.25 r / sqrt 5) and the typical
    window above the quiet one."""
    gs = []
    for x in (ra_, rb_):                                       # each run less its own running median (`_own_rest`)
        s = np.sqrt(_window_ms(x, w))                          # its RMS per window (as the spread rule reads it)
        pos = s[s > 0]
        low = _quiet(pos, r) if len(pos) else 0.0               # read as the pair's usual is
        gs.append(s / low if low > 0 else np.full(len(s), np.inf))
    g = np.fmin(gs[0], gs[1])
    if len(g) >= LOCAL_WINDOWS:
        h = LOCAL_WINDOWS // 2
        g = _rows_median(np.lib.stride_tricks.sliding_window_view(np.r_[np.full(h, g[0]), g, np.full(h, g[-1])], LOCAL_WINDOWS))
    return usual * np.maximum(g, 1.0) * (1.0 + 3.0 * 1.25 * r / np.sqrt(LOCAL_WINDOWS)) / (1.0 - 0.84 * r)


def _per_sample(v: np.ndarray, n: int, w: int) -> np.ndarray:
    """Values per window of `w` samples given to each of the `n` samples (the last window takes the rest)."""
    nb = max(1, n // w)
    counts = np.full(nb, w)
    counts[-1] = n - (nb - 1) * w
    return np.repeat(v, counts)


def reversals(y: np.ndarray, tiny: float = 0.0) -> float:
    """The share of a signal's changes that turn back (up then down, or down then up), counting only samples where it
    changes by more than `tiny`. A simulation, written to any number of digits, turns back only at its own peaks and troughs (a few per
    period, however finely sampled); noise - even below an ADC's step, which shows as chatter between two codes - turns
    back about every other change. Read on `_stretches` (changes only: a stretch it rests in adds nothing). `tiny`: for
    a difference of two written runs, what their rounding alone moves it by (a run's own values change only when they
    do)."""
    sg = np.concatenate([np.sign(dy[np.abs(dy) > tiny]) for p in _stretches(y[np.isfinite(y)]) for dy in [np.diff(p)]])
    return float(np.mean(sg[1:] != sg[:-1])) if len(sg) > REVERSAL_CHANGES else 0.0   # a few steps: nothing to tell


SPREAD_REF = 10       # spread: the scatter is read about the running median over this many level windows
SPREAD_Z = 5.0        # ... a window's scatter above the usual one by this many of its own standard errors
SPREAD_BLOCKS = 3     # ... in this many windows in a row
SPREAD_PERIODIC = 0.6  # ... and at least this share of its extra variance left about a reference a third as long


def _low(x: np.ndarray, q: float = 5.0) -> float:
    """The q-th percentile of the windows' scatters where there is any: windows where a signal rests on one value
    (scatter exactly 0) would make "usual" 0 and every live window look unusual."""
    x = x[x > 0]
    return float(np.percentile(x, q)) if len(x) else 0.0


def _window_ms(x: np.ndarray, w: int) -> np.ndarray:
    """The mean square of x in each whole window of `w` samples."""
    nb = len(x) // w
    return np.mean((x[:nb * w] ** 2).reshape(nb, w), axis=1)


def _window_mean(v: np.ndarray, k: int) -> np.ndarray:
    """The mean of k neighbouring values about each (fewer at the ends; NaN left out)."""
    if len(v) < 2 or k < 2:
        return v
    ok = np.isfinite(v)
    c = np.r_[0.0, np.cumsum(np.where(ok, v, 0.0))]
    m = np.r_[0, np.cumsum(ok)]
    i = np.arange(len(v))
    lo, hi = np.maximum(i - k // 2, 0), np.minimum(i + k // 2 + 1, len(v))
    with np.errstate(invalid="ignore", divide="ignore"):
        return (c[hi] - c[lo]) / (m[hi] - m[lo])


def _own_rest(v: np.ndarray, w: int) -> np.ndarray:
    """A run on the pair's grid less its own running median over `w`: its own fast scatter (read once a pair, for
    `both_grow` and `spread`)."""
    return _filled(v) - running_median(v, w)


def _calm_ratio(ha: np.ndarray, hb: np.ndarray, s2: np.ndarray, r: float) -> float:
    """A's own fast scatter over B's in the calm windows (the quietest twentieth by d's scatter, as `measured_noise`:
    an oscillation in one run for most of the run leaves those) - what B's is scaled by before the runs' are compared
    (`spread`); 1 unless beyond chance (3 standard errors of the pooled ratio: a window's variance has a relative
    standard error of 2 r). T3-W6: a run resampled by straight lines onto other times (or filtered) scatters less
    about its level all the time - the line averages neighbouring samples - a property of how it was made, not one run
    gaining beyond the other; read as that, every phase where the noise grew in both parted (a file against its own
    export at another rate). One run that starts shaking more still gains beyond the calm ratio."""
    ok = np.isfinite(s2) & (ha > 0) & (hb > 0)
    if ok.sum() < 3:
        return 1.0
    calm = ok & (s2 <= np.percentile(s2[ok], QUIET_QUANTILE))
    q = float(np.sum(ha[calm]) / np.sum(hb[calm]))
    return q if abs(np.log(q)) > 3.0 * 2.0 * r * np.sqrt(2.0 / calm.sum()) else 1.0


def spread(d: np.ndarray, ra_: np.ndarray, rb_: np.ndarray, w: int, tau: int, level: np.ndarray) -> Optional[Dict]:
    """The spread rule (a measured pair): A - B scatters more than usual - a vibration or a limit cycle in one run, which
    the level (a running median) smooths away when it is faster than its window or under k x the noise.
    In windows of `w` samples, the RMS of d about its running median over SPREAD_REF windows (an RMS, not a MAD: an
    ADC's d takes a few values and its MAD jumps between them). The usual scatter: the 5th percentile of the windows'
    (a long parted stretch, even most of the run, does not raise it) corrected for that quantile's bias; a window's RMS
    has a relative standard error r = 1 / sqrt(2 N), N = w / (1 + 1.44 tau) independent samples (tau: the noise's
    half-correlation lag). What noise growing alike explains is taken off first: d's scatter is split into its fast
    band (about its level) and all of it, whose usual ratio R (the noise's own spectrum) holds when noise grows - in a
    phase or with the signal (multiplicative noise, a quaternion's component); the fast band is explained but for what
    one run gained beyond the other in its own fast scatter, beyond chance (3 standard errors of the difference of two
    windows' variances): a noisier phase in both runs is no parting; one run alone noisier, a vibration in one run
    (fast: one run's scatter; slow: the whole band beyond R x the fast), stays. A
    window fires when what is left is above usual x (1 + SPREAD_Z r) - SPREAD_Z standard errors - and the extra
    scatter is a vibration, not a wander: at least SPREAD_PERIODIC of its extra variance remains about a reference a
    third as long (a random walk keeps about a third; a vibration faster than that, all). The pair parts at
    SPREAD_BLOCKS firing windows in a row.
    Per window of `w` samples (`_per_sample`; IV perf: what a pair keeps - `expand` gives them to every sample): {term:
    what is left / its limit (under 1 outside a run of firing windows) - the heat; over: inside such a run of windows;
    limit; ref: the long reference's `level_blocks` (d about it refines the time)}. `level`: running_median(d, w)."""
    n = len(d)
    big = int(min(SPREAD_REF * w, max(9, n // 4)))
    nb = n // w
    if nb < 2 * SPREAD_BLOCKS or big <= w:
        return None
    fd = _filled(d)
    ref = level_blocks(d, big)
    rd = fd - level_at(ref, np.arange(n))
    m = nb * w

    void = ~np.isfinite(d[:m]).reshape(nb, w).all(axis=1)    # a window with no data in a run (a gap): no scatter

    def per_window(x: np.ndarray) -> np.ndarray:
        s = np.mean((x[:m] ** 2).reshape(nb, w), axis=1)
        return np.where(void, np.nan, s) if void.any() else s
    s2 = per_window(rd)
    # Both bands of d's scatter: the fast one (about its own level, w) and all of it (about the long reference). Noise
    # that grows - in a phase, or with the signal (multiplicative, a function of a noisy value) - grows in both bands
    # alike, by the noise's own ratio R of all to fast; a vibration slower than w raises only the whole. And in the
    # fast band, each run's own scatter (about its own level; the signal's shape is smooth there) says whether both
    # gained alike (a noisier phase, the same noise growing with the same signal) or one run alone (a vibration, one
    # sensor noisier): what both gain alike is explained, at the ratio R.
    hd = per_window(fd - level)                                # level: running_median(d, w)
    ha = per_window(ra_)
    hb = per_window(rb_)
    r = min(1.0 / np.sqrt(2.0 * w / (1.0 + 1.44 * tau)), 0.3)
    usual = _low(np.sqrt(s2)) / (1.0 - 1.645 * r)
    if usual <= 0:
        return None
    hb = hb * _calm_ratio(ha, hb, s2, r)
    # what ONE run gained beyond the other in its fast scatter, when that is beyond chance (a window's variance has a
    # relative standard error of 2 r; the difference of two: 2 r x their root sum of squares; more than 3 of those): a
    # vibration in one run, one sensor noisier. Noise growing alike (a phase, or with the signal) leaves none.
    # And the same over LOCAL_WINDOWS neighbouring windows, with their smaller chance: one window of a few dozen
    # samples cannot tell a run 10 x noisier from chance - its variance's standard error is a quarter of itself - so a
    # sensor that turned noisier in one run was 'explained' (T3-W2)
    gap = np.abs(ha - hb)
    one = np.where(gap > 3.0 * 2.0 * r * np.hypot(ha, hb), gap, 0.0)
    ha5, hb5 = _window_mean(ha, LOCAL_WINDOWS), _window_mean(hb, LOCAL_WINDOWS)
    gap5 = np.abs(ha5 - hb5)
    one = np.fmax(one, np.where(gap5 > 3.0 * 2.0 * r / np.sqrt(LOCAL_WINDOWS) * np.hypot(ha5, hb5), gap5, 0.0))
    # (gap is in d's own units already: what both runs carry alike - the signal's shape about a running median, a noise
    # growing in both - cancels in it; scaling it by the calm windows' ratio of d's to the runs' scatter shrank a
    # vibration in one run by up to half whenever the shape dominated the runs' own scatter)
    ok = hd > 0
    ratio = float(np.percentile(s2[ok] / hd[ok], 5)) if ok.any() else 1.0     # the calm windows' (as `usual`)
    explained = ratio * np.maximum(hd - one, 0.0)
    # the limit where the window is: above the scatter noise growing alike explains there (never below the usual), by
    # SPREAD_Z of a window's standard errors - the noisier, the larger its chance swings
    lim = np.maximum(usual, np.sqrt(np.maximum(explained, 0.0))) * (1.0 + SPREAD_Z * r)
    sc = np.sqrt(s2)
    # a vibration's scatter is the same about a reference a third as long; a drift's (a wander, no period) shrinks
    # with it (about a third of its variance): only the former is spread
    s2_short = per_window(fd - running_median(d, max(w, big // 3)))
    q_short = _low(s2_short)
    periodic = (s2_short - q_short) >= SPREAD_PERIODIC * (s2 - usual * usual)
    fire = (sc > lim) & periodic
    run = np.convolve(fire.astype(np.int32), np.ones(SPREAD_BLOCKS, dtype=np.int32), "valid") >= SPREAD_BLOCKS
    keep = np.zeros(nb, dtype=bool)
    for j in np.flatnonzero(run):
        keep[j:j + SPREAD_BLOCKS] = True
    # past 1 only inside a run of firing windows: a lone window (a spike's, which the spike rule judges) stays under
    term = np.where(keep, sc / lim, np.minimum(sc / lim, 0.99))
    return {"term": term, "over": keep, "limit": lim, "ref": ref}


def threshold(ya: np.ndarray, yb: np.ndarray, va: np.ndarray, vb: np.ndarray, d: np.ndarray, period: Optional[float],
              k: float, floor: float) -> Dict:
    """One signal's threshold, from `ya` / `yb` (each run's own samples in the overlap), `va` / `vb` (both on the common
    grid; an angle unwrapped) and `d` (A - B there). Two regimes, chosen from the data:
    noiseFree - both runs' white noise (`_noise`) is at the level of their rounding (NOISE_FREE_RES x the step at their
                median size, or the larger of NOISE_FREE_EPS float eps and NOISE_FREE_REL of their scale) and their changes seldom turn back
                (`reversals`: an ADC's noise below its step reads 0 by the differences, not by this): a simulation. Any difference beyond the written
                digits is real: threshold = max(k x white noise, 1.5 x the resolution at each sample's size), compared
                sample by sample. Or, by the same test on A - B itself (`d_noise`, its rounding the two runs' combined,
                its reversals beyond what that rounding moves it by): two noisy runs whose noise is shared - A - B is
                clean and is judged as exactly as it allows.
    measured  - otherwise. The noise is read from d itself (`measured_noise` about its running median, the window from
                the overlap and the noise's correlation time), never below d's white noise (`d_noise`) - the usual noise; at each
                sample the LOCAL noise (`local_noise`, never below the usual). The running median of d (`level`) is
                compared with threshold = max(k x the local noise, 1.5 x the resolution), and a raw excursion with
                SPIKE x it.
    In both, the user's `floor` x the range (0 by default) is a floor. {thr (per sample), regime, noise, range,
    by (what set the largest: noise / resolution / sensitivity), level and window (measured)}."""
    return threshold_at(expand(threshold_base(ya, yb, va, vb, d, period), va, vb, period), k, floor)


def threshold_base(ya: np.ndarray, yb: np.ndarray, va: np.ndarray, vb: np.ndarray, d: np.ndarray,
                   period: Optional[float], coarse: Optional[Callable[[], Optional[Tuple[np.ndarray, float, float]]]] = None,
                   timed: Optional[Callable[[], np.ndarray]] = None, u: Optional[np.ndarray] = None) -> Dict:
    """`threshold` without the user's k and floor (IV perf: the costly part, the same whatever the sensitivity - kept
    for a question asked again), in a COMPACT form: nothing per sample, so every pair of a large question stays in the
    memory cache (`expand` makes the per-sample form from it and the pair's own grid values). {range, regime, noise,
    res (each run's `resolution`; B's None when it is A's), and for a measured pair window, level (its `level_blocks`),
    local and spread (per window)}. A run whose samples are those of the other (a bystander of a simulation pair) is
    read once. On two grids (each read only when needed): `coarse()`, A - B at the samples of the run with fewer
    (`at_coarse`); `timed()`, A - B beyond what the grids' timing allows (`timed_difference`) - the level a measured pair's level
    rule compares."""
    twin = len(ya) == len(yb) and np.array_equal(ya, yb)
    na = _noise(ya)
    nb = na if twin else _noise(yb)
    white = float(np.hypot(na, nb))
    spans = [float(np.ptp(v[np.isfinite(v)])) for v in (va, vb) if np.isfinite(v).any()]
    rng = max(spans) if spans else 0.0
    if period:
        rng = min(rng, period)
    resa = resolution(ya)
    resb = resa if twin else resolution(yb)

    def clean(y: np.ndarray, n: float, r: Resolution) -> bool:
        f = np.abs(y[np.isfinite(y)])
        typ = float(_median(f)) if len(f) else 0.0
        scale = max(rng, typ)
        return (n <= max(NOISE_FREE_RES * float(_res_at(r, np.array([typ]))[0]), max(NOISE_FREE_REL, NOISE_FREE_EPS * r[2]) * scale)
                and reversals(y) <= NOISE_FREE_REVERSALS)
    out: Dict = {"range": rng, "res": (resa, None if twin else resb)}
    if clean(ya, na, resa) and (twin or clean(yb, nb, resb)):
        # both runs noise-free: no noise to share; A - B carries their rounding alone, which `res` covers
        out.update(regime="noiseFree", noise=white)
        return out
    # The noise that counts is that of A - B itself (`d_noise`): the runs' white noise reaches it only as far as it is
    # their own (independent: all of it, sqrt(nA^2 + nB^2); shared - a seeded noise model, one recorded input, one
    # recording processed twice: none of it, A - B is clean).
    wd, e = (0.0, d) if twin else d_noise(ya, yb, va, vb, d, na, nb)
    m = _magnitude(va, vb, period)
    f = m[m > 0]
    typ = float(_median(f)) if len(f) else 0.0
    ra, rb = (float(_res_at(r, np.array([typ]))[0]) for r in (resa, resb))

    def clean_d(w_: float, e_: np.ndarray, ga: float = 1.0, gb: float = 1.0) -> bool:
        return (w_ <= max(NOISE_FREE_RES * float(np.hypot(ga * ra, gb * rb)), max(NOISE_FREE_REL, NOISE_FREE_EPS * max(resa[2], resb[2])) * max(rng, typ))
                and reversals(e_, ga * ra + gb * rb) <= NOISE_FREE_REVERSALS)
    # On two grids, A - B is also read where the run with fewer samples has them (`coarse`; the other, finely
    # sampled, interpolated closely there): a noise-free signal recorded at 25 and at 5 Hz is noise-free there, though
    # the slow run alone - a curve its few samples cannot follow - reads as noisy by its differences
    # A - B as a run of its own: noise-free when its noise is its two runs' rounding (each run's, combined) and it seldom
    # turns back beyond what that rounding moves it by - compared sample by sample, as a simulation pair
    if twin or clean_d(wd, e):
        out.update(regime="noiseFree", noise=wd)
    elif (dc := coarse() if coarse is not None else None) is not None and clean_d(_noise(dc[0]), *dc):
        out.update(regime="noiseFree", noise=_noise(dc[0]))
    elif (nil := agree(va, vb, d, max(0.5 * max(ra, rb), NOISE_FREE_EPS * max(resa[2], resb[2]) * typ))) is not None:
        # the runs carried the very same values for a good share of the time while they moved: A - B has no noise of
        # its own (a byte stream, an id, a copied channel - values that jump by their whole range at every sample, so
        # that their differences read as a noise as large as the signal), and where it differs it differs
        out.update(regime="noiseFree", noise=nil, copy=True)
    else:
        n = len(d)
        w0 = int(min(max(9, n // LEVEL_WINDOWS), max(9, n // 4)))
        w, tau, e, limit, unsure = _noise_window(np.arange(n, dtype=np.float64) if u is None else u, e, va, vb, w0, max(9, n // 4))
        lb = level_blocks(d, w)
        level = level_at(lb, np.arange(n))
        # the noise is read on d less a gain on shared noise; where a run has no data, none is read (NaN)
        x = e - (level if e is d else running_median(e, w))
        few = _few_values(d)
        sc = window_scatters(x, w, few)
        nw = len(sc)
        moving = np.ptp(va[:nw * w].reshape(nw, w), axis=1) > 0 if nw else np.zeros(0, dtype=bool)
        tau = _quiet_tau(x, sc, w, tau)
        r = min(1.0 / np.sqrt(2.0 * w / (1.0 + 1.44 * tau)), 0.3)   # a window scale's relative standard error
        usual = max(measured_noise(x, sc, w, r, moving), _quiet_white(e, w, wd))
        if limit is not None:
            usual = min(usual, max(limit, float(np.hypot(ra, rb))))
        # the level rule, on two rates, reads A - B where the slow run has samples (one rule for every rule on two
        # grids: a curve a slow run's samples cannot follow leaves its interpolation in d, a slow wave the median keeps)
        if unsure:
            out["wanders"] = True
        if _related(va, vb) < UNRELATED:
            out["unrelated"] = True
        src = d if timed is None else timed()
        ra_, rb_ = _own_rest(va, w), _own_rest(vb, w)
        out.update(regime="measured", noise=usual, level=lb if timed is None else level_blocks(src, w), window=w,
                   local=local_noise(x, sc, w, usual, few, both_grow(ra_, rb_, w, usual, r)), means=mean_scales(src, w, usual),
                   spread=spread(d, ra_, rb_, w, tau, level))
    return out


NOISE_CLIP = 4.0        # the noise's correlation time is read on A - B clipped at this many of its robust scatter
QUIET_LOUD = 3.0        # ... on its quiet windows when the loudest scatters more than this many times them
COURSE_PARTS = 8
ROOM = 4                # the correlation time is read about a running median over this many of the window it is asked for
ONE_ALONE = 0.6         # the runs' own variances apart by over this share of A - B's: one run alone wanders (equal noises: 0;
                        # one run's noise twice the other's: 0.6) - a difference, not the pair's noise


def _noise_window(u: np.ndarray, e: np.ndarray, va: np.ndarray, vb: np.ndarray, w0: int,
                  most: int) -> Tuple[int, int, np.ndarray, Optional[float], bool]:
    """How the noise of A - B (`e`) is to be read: (the window it and the level are read over, from w0 up to `most`; its
    correlation time in samples; the series it is read on; a limit on it; whether it could not be told).

    The correlation time read about a running median of a short window is never much above it - the median follows
    whatever is slower - so noise low-passed in a sensor read as nearly white, its window came out too short and its
    noise 2 to 5 times too small (46 of 60 generated pairs with nothing different parted). It is read about a median
    over ROOM times the window, and again over twice the window, until that is long enough.

    Only what both runs do is their noise. What follows their common course is a gain (`_less_course`: taken out), what
    moving one run in time takes away is a delay (`_a_delay`), and what one run does alone is its own: two noises of
    about one size leave the runs' own variances alike, one run that swings puts them apart by all of A - B's. ONE_ALONE
    of it, beyond the chance the common course makes: no longer window, and the noise is at most what the quieter run
    has (the limit). When that chance is itself as large as A - B, whose wander it is cannot be told: "the same" then
    says no more than "not told apart" (the last answer)."""
    tau = _corr_time(e - running_median(e, w0))
    w = int(min(max(w0, CORR_TIMES * tau), most))
    x, unsure, asked = e, False, False
    while True:
        big = min(ROOM * w, most)
        r = x - running_median(x, big)
        fin = r[np.isfinite(r)]
        lim = NOISE_CLIP * 1.4826 * float(_median(np.abs(fin))) if len(fin) else 0.0
        if lim > 0:                                             # an edge or a short event is no wander of the noise
            r = np.clip(r, -lim, lim)
        t = _corr_time(r)
        sc = window_scatters(r, big)
        if len(sc) and float(np.nanmax(sc)) > QUIET_LOUD * _low(sc):      # a wander that begins somewhere
            t = _quiet_tau(r, sc, big, t)
        tau = max(tau, t)
        if t < 2:
            break
        ra_, rb_ = _own_rest(va, big), _own_rest(vb, big)
        vr, v1, v2 = (float(np.var(y[np.isfinite(y)])) for y in (r, ra_, rb_))
        # what a common course puts between the two variances by chance: 2 x its covariance with either's wander
        chance = 2.0 * np.sqrt(max(v1, v2) * vr * (1.0 + 1.44 * _corr_time(ra_)) / len(r))
        if abs(v1 - v2) > ONE_ALONE * vr + 5.0 * chance:
            return w, tau, x, float(np.sqrt(2.0 * min(v1, v2))), unsure
        if CORR_TIMES * t <= w or w >= most:
            break
        if not asked:                                           # it seems to wander: is it a delay, or a gain
            asked = True
            if _a_delay(u, e, va, vb):
                break
            x = _less_course(e, va, vb, w)
            if x is not e:
                continue
        unsure = unsure or abs(v1 - v2) + 3.0 * chance > vr      # one run alone would put them 1 x apart
        w = int(min(CORR_TIMES * t, 2 * w, most))
    return w, tau, x, None, unsure


def _a_delay(u: np.ndarray, e: np.ndarray, va: np.ndarray, vb: np.ndarray) -> bool:
    """Whether one run moved in time by some shift takes away most (3/4) of the variance of A - B: a delay between the runs.
    Two noises that only wander alike never come that close at any shift."""
    from svcore.compare import auto_shift
    ok = np.isfinite(va) & np.isfinite(vb)
    if ok.sum() < 32:
        return False
    t, a, b = u[ok], va[ok], vb[ok]
    s = auto_shift((t, a), (t, b))
    if s == 0.0:
        return False
    d = np.interp(t, t + s, b, left=np.nan, right=np.nan) - a
    return float(np.nanvar(d)) <= 0.25 * float(np.nanvar(e))


def _less_course(e: np.ndarray, va: np.ndarray, vb: np.ndarray, w: int) -> np.ndarray:
    """`e` (A - B) less what follows the runs' common course m = (A + B) / 2 and its slope, when that explains most (3/4)
    of it: a gain between the runs is a share of m, a small delay a share of its slope - differences, however smooth.
    Two independent noises of one size leave A - B unrelated to m (the covariance of nA - nB with nA + nB is nil), so
    `e` itself comes back. Fitted in up to COURSE_PARTS stretches (a gain that changed on the way), each long enough
    (16 windows) that a chance likeness explains little."""
    m = running_median(0.5 * (va + vb), w)
    slope = np.gradient(m) if len(m) > 1 else np.zeros(len(m))
    out = np.array(e, dtype=np.float64)
    for part in np.array_split(np.arange(len(e)), int(min(max(len(e) // (16 * w), 1), COURSE_PARTS))):
        ok = np.isfinite(e[part]) & np.isfinite(m[part])
        if ok.sum() < 16:
            continue
        cols = [np.ones(len(part))]
        for c in (m[part] - np.mean(m[part][ok]), slope[part]):
            size = float(np.std(c[ok]))
            if size > 0:
                cols.append(c / size)
        x = np.stack(cols, axis=1)
        out[part] = e[part] - x @ np.linalg.lstsq(x[ok], e[part][ok], rcond=None)[0]
    ok = np.isfinite(e) & np.isfinite(out)
    return out if float(np.var(out[ok])) <= 0.25 * float(np.var(e[ok])) else e


def _quiet_white(e: np.ndarray, w: int, wd: float) -> float:
    """d's white noise as a floor of the usual noise - read where it is usual: `wd` (read on the whole run) is a
    median over every sample, and a run noisier for half its length (one sensor failing) raised it, and with it every
    threshold, to twice the noise of the calm half (T3-W2). The second differences' robust scale in windows of `w`,
    their lower quarter brought to the typical window by its bias (a window's MAD of w second differences - neighbours
    correlated - has a relative standard error of about 1.35 / sqrt w; measured on white noise, w 30 .. 1000), never
    above `wd`."""
    if len(e) < 3 * w or wd <= 0:
        return wd
    sc = window_scatters(np.diff(e, 2) / np.sqrt(6.0), w)
    sc = sc[np.isfinite(sc) & (sc > 0)]
    return min(wd, float(np.percentile(sc, 25)) / max(0.5, 1.0 - 0.674 * 1.35 / np.sqrt(w))) if len(sc) else wd


AGREE_SHARE = NOISE_QUANTILE / 100.0   # the share of the moving samples that must show A - B nil while the runs move


def agree(va: np.ndarray, vb: np.ndarray, d: np.ndarray, tol: float) -> Optional[float]:
    """Whether the two runs carried the SAME values (|A - B| within `tol`: under half a written step, or arithmetic -
    NOISE_FREE_EPS float eps at their typical size) in runs of at
    least FLAT_RUN samples in a row in which they moved (A took two values or more), for at least AGREE_SHARE of the
    samples where A moves. The measured regime reads A - B as a common signal + noise, its noise where it lives -
    where the runs differ; a stretch where both move and A - B is nil is a reading of that noise too: none. It counts
    in the same share the measured noise is read at (NOISE_QUANTILE: the noise is what a fifth of the windows show at
    most), so two runs equal a fifth of the time - a byte stream whose frames keep their headers, a copied channel -
    are noise-free and part where they differ. Independent noise never keeps two runs equal for FLAT_RUN moving
    samples (two ADCs' codes flicker apart within a few); runs resting on one value (both at a limit) do not move.
    The noise of A - B where they agree - half the largest |A - B| there (0 for copies, a few ulps for one model
    computed twice: the default k = 4 then counts a difference from twice the largest seen while they agreed) - or
    None."""
    n = len(d)
    if n < FLAT_RUN:
        return None
    with np.errstate(invalid="ignore"):
        eq = np.abs(d) <= tol
    moves = np.r_[False, va[1:] != va[:-1]]
    if not eq.any() or not moves.any():
        return None
    rid = np.cumsum(np.r_[True, eq[1:] != eq[:-1]]) - 1            # runs of equal / unequal samples
    size = np.bincount(rid)
    turns = np.bincount(rid, weights=moves.astype(np.float64))
    good = eq & (size[rid] >= FLAT_RUN) & (turns[rid] >= 1)
    if int(np.count_nonzero(good & moves)) < AGREE_SHARE * int(np.count_nonzero(moves & np.isfinite(d))):
        return None
    return 0.5 * float(np.max(np.abs(d[good])))


UNRELATED = 0.1        # A and B correlated below this (under 1 % of their variance in common): no common signal


def _related(va: np.ndarray, vb: np.ndarray) -> float:
    """The correlation of the two runs on the pair's grid. The measured regime reads A - B as a common signal + noise;
    two runs that share NO variation (random bytes of two sessions, two noise floors, ids) make A - B as large as the
    signals themselves - its "noise" is everything, the threshold may exceed the whole range, and "the same" would
    only say their levels and spreads agree. Such a pair is said to be unrelated (`unrelated` on the item)."""
    ok = np.isfinite(va) & np.isfinite(vb)
    if not ok.any() or np.ptp(va[ok]) == 0 or np.ptp(vb[ok]) == 0:       # against a constant: a level and a scatter
        return 1.0
    a, b = va[ok] - va[ok].mean(), vb[ok] - vb[ok].mean()
    den = float(np.sqrt(np.dot(a, a) * np.dot(b, b)))
    return float(np.dot(a, b)) / den if den > 0 else 1.0


MEAN_BLOCKS = 16        # the mean rule: a scale is read only with at least this many of its windows in the overlap
MEAN_SCALES = 4         # ... scales w, 4 w, 16 w, ... (the level's window times powers of MEAN_SCALES)
WHITE_MEANS = 2.0       # ... a scale's means average down as independent samples when their scatter x sqrt(L) is within
                        # this of the noise of one (white: about 1; 1/f noise: 10 and more)


def mean_scales(src: np.ndarray, w: int, usual: float) -> List[Tuple[int, float, float]]:
    """The mean rule's scales (a measured pair): [(L samples, rho, rho of the means about their middle - `wander`)]. A lasting difference of level far below the noise
    is a difference once enough samples say so - a mean of L samples has a standard error far below the noise of one.
    How far below is read from the data at that very scale, never assumed (coloured noise wanders: its means scatter
    nearly as much as its samples): the scatter of the means of consecutive windows of L samples, from their
    differences (1.4826 x the MAD / sqrt 2: a level change is one difference among many, it does not raise it), over
    the usual noise - never below 1 / sqrt(L) (independent samples average no better) - and raised by 3 of its own
    standard errors. L = w x MEAN_SCALES^s while
    the overlap holds MEAN_BLOCKS windows of L."""
    out: List[Tuple[int, float, float]] = []
    n = len(src)
    L = max(2, w)
    while usual > 0 and n // L >= MEAN_BLOCKS:
        nb = n // L
        bm = np.mean(src[:nb * L].reshape(nb, L), axis=1)
        dm = np.diff(bm)
        dm = dm[np.isfinite(dm)]
        sl = 1.4826 * float(_median(np.abs(dm - _median(dm)))) / np.sqrt(2.0) if len(dm) >= MEAN_BLOCKS // 2 else np.inf
        rho = max(sl / usual, 1.0 / np.sqrt(L))
        white = sl / usual * np.sqrt(L) <= WHITE_MEANS             # the means average down as independent samples
        # rho is itself read from len(dm) differences: a MAD's relative standard error is about 1.1 / sqrt(m) - it is
        # taken at 3 of those above what was read (a scale read on few windows is trusted less)
        rho = rho * (1.0 + 3.3 / np.sqrt(len(dm))) if np.isfinite(rho) else rho
        if np.isfinite(rho) and rho < 1.0:                     # a scale that averages the noise down at all
            # T3-W1: how far the means wander about their own middle at this scale - the differences of neighbours miss
            # what wanders more slowly (1/f noise: its means sit off for long stretches); a mean off from the first
            # sample, with no moment of change to place, is judged against this (a bias the means all share leaves
            # them as close about their middle as their differences say)
            # - unless the noise averages down as independent samples do at this scale (`white`): then nothing
            # wanders more slowly than the differences see, and what the means do about their middle is the difference
            # itself (an offset that decays through the run, run_012 vs run_013 EngineTemp)
            fm = bm[np.isfinite(bm)]
            sw = 1.4826 * float(_median(np.abs(fm - _median(fm)))) / usual if len(fm) and not white else 0.0
            out.append((L, float(rho), float(max(rho, sw * (1.0 + 3.3 / np.sqrt(max(len(fm), 1)))))))
        L *= MEAN_SCALES
    return out


def change_point(x: np.ndarray, j: int, L: int, lo: int, noise: float) -> Tuple[int, float, float]:
    """Where the level of x changed, near where a mean of L samples first passed its limit (`j`, its window centred
    there: the change lies within L of it): the split of [lo, j + L) that best divides it into two levels (the
    largest |mean after - mean before| x sqrt(n_before n_after / n): the change point's maximum likelihood for one step
    in white noise). (the sample, its uncertainty in samples - the splits about as likely, at least 1 - , the step's
    sign)."""
    hi = min(len(x), j + L)
    seg = x[lo:hi]
    seg = np.where(np.isfinite(seg), seg, np.nan)
    ok = np.isfinite(seg)
    if ok.sum() < 4:
        return j, 0.5 * L, 1.0
    f = np.where(ok, seg, 0.0)
    c = np.cumsum(f)
    k = np.cumsum(ok)
    n, tot = int(k[-1]), float(c[-1])
    nl = k[:-1].astype(np.float64)
    nr = n - nl
    with np.errstate(invalid="ignore", divide="ignore"):
        step = (tot - c[:-1]) / nr - c[:-1] / nl
        score = np.abs(step) * np.sqrt(nl * nr / n)
    score = np.where((nl > 0) & (nr > 0), score, -np.inf)
    b = int(np.argmax(score))
    size = abs(float(step[b])) if np.isfinite(step[b]) else 0.0
    if not size > 0:
        return lo + b + 1, 0.5 * L, 1.0
    # the splits as likely as the best within a drop of the log-likelihood (score^2 / 2 noise^2) of 4 - about two
    # standard errors either way: a sharp step a sample or two, a ramp or a slow answer its whole climb
    near = np.flatnonzero(score * score >= score[b] * score[b] - 8.0 * noise * noise)
    unc = max(1.0, float(max(b - near[0], near[-1] - b))) if len(near) else 0.5 * L
    return lo + b + 1, unc, float(np.sign(step[b]))


def _runs_at_least(x: np.ndarray, n: int) -> np.ndarray:
    """x where it holds for at least n samples in a row (the whole run kept)."""
    if not x.any():
        return x
    rid = np.cumsum(np.r_[True, x[1:] != x[:-1]]) - 1
    return x & (np.bincount(rid)[rid] >= n)


def running_mean(c: np.ndarray, k: Optional[np.ndarray], L: int) -> Tuple[np.ndarray, np.ndarray]:
    """The mean over L samples centred on each sample (fewer at the ends; NaN left out) from the prefix sums of the
    values (`c`, NaN as 0) and of the numbers (`k`; None when every value is a number), and how many it averaged."""
    n = len(c) - 1
    h1, h2 = L // 2, (L - 1) // 2 + 1
    if k is None and n >= L:                       # every value a number: the inside by two slices, the ends apart
        m = np.empty(n)
        cnt = np.full(n, L, dtype=np.int64)
        m[h1:n - h2 + 1] = (c[L:] - c[:n - L + 1]) / L
        ends = np.r_[np.arange(h1), np.arange(n - h2 + 1, n)]
        lo, hi = np.maximum(ends - h1, 0), np.minimum(ends + h2, n)
        cnt[ends] = hi - lo
        m[ends] = (c[hi] - c[lo]) / cnt[ends]
        return m, cnt
    i = np.arange(n)
    lo, hi = np.maximum(i - h1, 0), np.minimum(i + h2, n)
    cnt = (hi - lo) if k is None else (k[hi] - k[lo])
    with np.errstate(invalid="ignore", divide="ignore"):
        return (c[hi] - c[lo]) / cnt, cnt


def _magnitude(va: np.ndarray, vb: np.ndarray, period: Optional[float]) -> np.ndarray:
    """The size of the two runs' values at each sample - the larger (an angle: within one turn; 0 where neither has one)."""
    m = np.fmax(np.abs(va), np.abs(vb))
    if period:
        m = np.fmin(m, period)                                 # unwrapped: written within one turn
    return np.where(np.isfinite(m), m, 0.0)


def expand(base: Dict, va: np.ndarray, vb: np.ndarray, period: Optional[float]) -> Dict:
    """A `threshold_base` given to every sample of the pair's grid (`va` / `vb`: both runs on it): res (1.5 x the
    resolution at each sample's size), and for a measured pair level, local and spread's term / over / limit."""
    out = dict(base)
    m = _magnitude(va, vb, period)
    resa, resb = base["res"]
    e = _decade(m)
    res_a = _res_at(resa, m, e)
    out["res"] = RESOLUTION_SAFETY * (res_a if resb is None else np.maximum(res_a, _res_at(resb, m, e)))
    if base["regime"] == "measured":
        n = len(va)
        w = base["window"]
        out.update(level=level_at(base["level"], np.arange(n)), local=_per_sample(base["local"], n, w))
        sp = base["spread"]
        if sp is not None:
            out["spread"] = {**sp, **{key: _per_sample(sp[key], n, w) for key in ("term", "over", "limit")}}
    return out


def d_noise(ya: np.ndarray, yb: np.ndarray, va: np.ndarray, vb: np.ndarray, d: np.ndarray, na: float,
            nb: float) -> Tuple[float, np.ndarray]:
    """The noise of A - B, read from A - B itself - not from each run's own noise, which gives sqrt(nA^2 + nB^2) only
    when the two runs' noises are independent. (its white noise, the series its noise is read on.)
    Independent: d's own white noise (`_noise` of d) reads that same value (the k-th differences of two independent
    noises add their variances), so nothing is lost and nothing changes. Shared (a simulation with a seeded noise model
    and one parameter changed, a model driven by one recorded noisy input, one recording processed twice): what cancels
    in d is no noise of d. And what is left of a shared variation in d - B carrying A's noise x 1.01 - is a difference in
    how the runs answer it, not noise: when one run's fast variation is the other's times a gain, beyond what any
    independent noise of the two could give (`_gain_on_shared`), it is taken out first, and the noise is read on the rest.
    On two grids (d on the union of both runs' samples) each run is a straight line between its own samples wherever the
    other has one: d's differences no longer read noise, and a noise two grids carry cannot cancel in d anyway - there
    the runs' own sqrt(nA^2 + nB^2), as before."""
    if not len(ya) == len(yb) == len(d):                       # the union of two grids is longer than each
        return float(np.hypot(na, nb)), d
    nd = _noise(d)
    gain = _gain_on_shared(va, vb, d, na, nb, nd)
    if gain is not None:
        rest = d - gain[0] * gain[1]
        nr = _noise(rest)
        if nr <= 0.5 * nd:                                      # the gain explains most (3/4) of d's fast variance
            return nr, rest
    return nd, d


def _gain_on_shared(va: np.ndarray, vb: np.ndarray, d: np.ndarray, na: float, nb: float,
                    nd: float) -> Optional[Tuple[float, np.ndarray]]:
    """A gain on a variation both runs carry: (lam, v) with d - lam x v the rest, or None. The runs' fast variations
    (what `_noise` reads) as a = c + eA, b = g c + eB - a shared part c, a gain g, independent noises: their variances
    and covariance fix every g in [C / Va, Vb / C]; the one that leaves the MOST independent noise is taken (g = 1
    when it can: then d's whole fast variation is noise - the cautious reading). Only when B's variation holds A's times
    more than A itself (C > Va), or A's holds B's (C > Vb), can no independent noise explain it: then A's is wholly
    shared (d = (1 - g) A - eB: lam = 1 - g on A) or B's (d = eA + (1 / g - 1) B). The correlation of the two runs' fast
    variations is read robustly (the scales of their standardised sum and difference: a model's smooth signal against a
    measurement's noise reads ~0, whatever their sizes); a cheap test first - d's noise variance below |Va - Vb| (where
    C > min(Va, Vb) puts it) by more than half the runs' (the estimates' chance is a few %) - so independent noise costs
    nothing more. lam is fitted on the first differences (exact where the gain is exact)."""
    va2, vb2, vd2 = na * na, nb * nb, nd * nd
    if na <= 0 or nb <= 0 or vd2 >= abs(va2 - vb2) + 0.5 * (va2 + vb2):
        return None
    su, sv = _noise(va / na + vb / nb), _noise(va / na - vb / nb)
    if su * su + sv * sv <= 0:
        return None
    rho = (su * su - sv * sv) / (su * su + sv * sv)
    if rho * nb > na:                                          # C > Va: A's variation shared, B's = g x it (g > 1)
        v = va
    elif rho * na > nb:                                        # C > Vb: B's shared, A's = it / g
        v = vb
    else:
        return None
    ok = np.isfinite(d) & np.isfinite(v)
    dd, dv_ = np.diff(d[ok]), np.diff(v[ok])
    den = float(np.dot(dv_, dv_))
    return (float(np.dot(dd, dv_)) / den, v) if den > 0 else None


def threshold_at(base: Dict, k: float, floor: float) -> Dict:
    """`threshold` from its `threshold_base` and the user's k and floor."""
    out = {key: v for key, v in base.items() if key != "res"}
    res, rng = base["res"], base["range"]
    noise_u = k * out["local"] if "local" in out else np.full(len(res), k * out["noise"])
    parts = {"noise": float(noise_u.max()) if len(noise_u) else 0.0, "resolution": float(res.max()) if len(res) else 0.0,
             "sensitivity": floor * rng}
    out["by"] = max(parts, key=lambda p: parts[p])
    thr = np.maximum(np.maximum(res, noise_u), parts["sensitivity"])
    out["thr"] = np.where(thr > 0, thr, 1e-300)                # exact zeros in both: any difference counts
    out["digits"] = np.where(res > 0, res / RESOLUTION_SAFETY, 1e-300)
    return out


def first_run(over: np.ndarray, i0: int, i1: int, persist: int) -> Optional[int]:
    """The first index in [i0, i1) where `over` holds for `persist` samples in a row (fewer when the stretch is shorter;
    a run that starts inside the stretch may end after it)."""
    if i1 <= i0:
        return None
    need = max(1, min(persist, len(over) - i0))
    seg = over[i0:min(len(over), i1 + need - 1)]
    if len(seg) < need:
        return None
    if need > 8:
        run = np.convolve(seg.astype(np.int32), np.ones(need, dtype=np.int32), "valid") >= need
    else:    # `need` in a row, each one (IV perf: a few boolean passes; a convolution of a million took 4 ms)
        run = seg[:len(seg) - need + 1].astype(bool)
        for j in range(1, need):
            run &= seg[j:len(seg) - need + 1 + j]
    hits = np.flatnonzero(run[:i1 - i0])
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


def _spread_start(sp: Optional[Dict], over: np.ndarray, d: np.ndarray, i0: int, i1: int, w: int) -> Optional[int]:
    """Where the spread rule parts from i0 on: its first firing window (in a run of SPREAD_BLOCKS), refined to the first
    sample from a window before it where the RMS of d about its long reference (`spread`'s ref) over w // 5 samples
    (its start) is above the limit."""
    if sp is None:
        return None
    j = first_run(over, i0, i1, 1)
    if j is None:
        return None
    ws = max(5, w // 5)
    lo = max(i0, j - w)
    hi = min(len(d), j + w)
    seg = (_filled(d)[lo:hi] - level_at(sp["ref"], np.arange(lo, hi))) ** 2
    c = np.r_[0.0, np.cumsum(seg)]
    short = np.sqrt((c[ws:] - c[:-ws]) / ws)                       # the RMS over [i, i + ws)
    up = np.flatnonzero(short > sp["limit"][lo:lo + len(short)])
    return int(lo + up[0]) if len(up) and lo + up[0] < j + w else j


def _uncertainty(u: np.ndarray, i: int, rule: str, th: Dict, thr: np.ndarray, half_window: float) -> float:
    """How sure the parting time is, in seconds. Noise-free, or a spike (raw samples): 0. The spread rule: one window.
    The level of a measured pair:
    half the running median's window, plus how slowly the level rose to the threshold - the time since it was last
    within a tenth of it (a step: about the window; a slow ramp or a drift: the whole climb, maybe from the start)."""
    if th["regime"] != "measured" or rule == "spike":
        return 0.0
    if rule == "spread":
        return float(2 * half_window)
    low = np.flatnonzero(np.abs(th["level"][:i + 1]) <= 0.1 * thr[:i + 1])
    since = float(u[i] - u[low[-1]]) if len(low) else float(u[i] - u[0])
    return float(half_window + since)


def by_text(ya: np.ndarray, la: Dict, yb: np.ndarray, lb: Dict) -> Tuple[np.ndarray, np.ndarray, Dict[int, str]]:
    """A state signal of two files compared by its TEXTS: the same text is the same value whatever code each file
    gives it (0 = OK in one, 0 = DEGRADED in the other; texts in another order). B keeps its codes; A's codes are
    turned into B's code of the same text, a text B has not into a new code after B's. A code with no text is its own
    text ("#code") in both, so plain numbers still compare as numbers. (A, B, the codes' texts now - one map for both.)"""
    def text(code: float, lab: Dict) -> str:
        c = int(code)
        return str(lab.get(c, lab.get(str(c), f"#{c}")))
    out: Dict[int, str] = {}
    code_of: Dict[str, int] = {}
    vb = np.unique(yb[np.isfinite(yb)])
    for c in vb:
        tx = text(c, lb)
        code_of.setdefault(tx, int(c))
        out[int(c)] = tx
    nxt = int(max([*out, -1])) + 1
    a2 = np.array(ya, dtype=np.float64, copy=True)
    for c in np.unique(ya[np.isfinite(ya)]):
        tx = text(c, la)
        if tx not in code_of:
            while nxt in out:
                nxt += 1
            code_of[tx], out[nxt] = nxt, tx
        a2[ya == c] = code_of[tx]
    return a2, np.asarray(yb, dtype=np.float64), out


def constants(ta: np.ndarray, ya: np.ndarray, tb: np.ndarray, yb: np.ndarray, lo: float) -> Tuple[float, float]:
    """The values two constant signals hold (at the start of their overlap) - what `constantDiffers` compares."""
    return float(ya[np.searchsorted(ta, lo)]), float(yb[np.searchsorted(tb, lo)])


def difference(ta: np.ndarray, ya: np.ndarray, tb: np.ndarray, yb: np.ndarray, lo: float, hi: float,
               name: str) -> Tuple[Optional[float], np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """A - B on the union of both runs' samples in [lo, hi] (A on B's clock; an angle the short way round):
    (its period or None, the grid, A and B on it, A - B) - every sample of both counts."""
    period = angle_period(name, [ya, yb])
    u = _union(_grid(ta, lo, hi), _grid(tb, lo, hi))
    va, vb = _on(u, ta, ya, "linear", period), _on(u, tb, yb, "linear", period)
    return period, u, va, vb, (_wrap(va - vb, period) if period else va - vb)


def _bend(t: np.ndarray, y: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """A run's curvature at each sample (divided second differences: per unit of time squared) and whether its curve is
    smooth there (its slope changes by under SMOOTH of its size); the ends take their neighbour's. At least 3 samples."""
    dt = np.diff(t)
    sl = np.diff(y) / dt
    c = np.diff(sl) / (0.5 * (dt[1:] + dt[:-1]))
    typ = float(_median(np.abs(sl))) if len(sl) else 0.0      # (at a peak the slope is ~0 there: its usual size counts)
    smooth = np.abs(np.diff(sl)) <= SMOOTH * (np.abs(sl[1:]) + np.abs(sl[:-1]) + 2.0 * typ)
    return np.r_[c[:1], c, c[-1:]], np.r_[smooth[:1], smooth, smooth[-1:]]


def _pads(t: np.ndarray, y: np.ndarray) -> np.ndarray:
    """How far a run's curve may leave the straight line between its samples j - 1 and j (at index j; 0 at 0): read
    once a run, for every grid time between those two samples (`_between`)."""
    # how far the curve may leave the straight line between two samples, from its second differences there (dd0, dd1,
    # at the two samples). Bent the same way at both: a corner anywhere between them (slopes s1 -> s2 at a moment that
    # splits the step h into p and h - p) leaves the line by dd0 dd1 / (dd0 + dd1) <= min(dd0, dd1) - and a smooth bend
    # (dd constant) by dd / 8: the smaller of the two bounds both (a commanded profile's corner between a slow run's
    # samples, its peak beyond both). Bent opposite ways (a step - between its samples already anything from one to
    # the other - or an inflection): a quarter of the smaller, as before. The second differences are read per unit of
    # time (divided differences) and scaled to the interval the line spans - on an even grid the same numbers; between
    # two bursts of samples 1 ms apart the line spans 91 ms, and the bend read from 1 ms neighbours did not cover it
    # - only where the curve is smooth at both samples (its slope changes there by a small part of itself: a
    # rough run - noise, bytes - says nothing of a long interval's bend; its plain second differences stand)
    if len(y) <= 2:
        return np.zeros(len(y))
    dd = np.diff(y, 2)
    curv, ok = _bend(t, y)
    bend = np.r_[dd[:1], dd, dd[-1:]]
    b0, b1 = bend[:-1], bend[1:]                                 # the interval j - 1 .. j, at j
    span = np.diff(t)
    scaled = ok[:-1] & ok[1:]
    small = np.where(scaled, np.fmin(np.abs(curv[:-1]), np.abs(curv[1:])) * span * span, np.fmin(np.abs(b0), np.abs(b1)))
    return np.r_[0.0, np.where(b0 * b1 > 0, small, 0.25 * small)]


def _between(u: np.ndarray, t: np.ndarray, y: np.ndarray, pads: Optional[np.ndarray] = None) -> Tuple[np.ndarray, np.ndarray]:
    """What one run's own samples say about its value at the grid times `u`: its value where `u` is one of its samples;
    between two of them, anything from the lower to the higher (a change can happen anywhere between two samples - a
    step a recording took at its next sample), widened by how far its curve bends there (`_pads`, read once a run).
    (low, high) at each u; linear in cost."""
    j = np.clip(np.searchsorted(t, u, "left"), 0, len(t) - 1)
    own = t[j] == u
    prev = y[np.maximum(j - 1, 0)]
    pad = (_pads(t, y) if pads is None else pads)[j]
    lo = np.where(own, y[j], np.fmin(prev, y[j]) - pad)
    hi = np.where(own, y[j], np.fmax(prev, y[j]) + pad)
    return lo, hi


SMOOTH = 0.1           # a curve is smooth at a sample when its slope changes there by under this share of its size
COARSE_RATIO = 2.0     # one run's step this many times the other's: the slow one is known only at its own samples
def gaps(t: np.ndarray) -> np.ndarray:
    """Where a run has no samples for much longer than it usually goes without one: (k, 2) [from, to] - its two samples
    around each hole. Inside a hole the run says nothing: a straight line across 5 s of a 100 Hz signal is no data. The one
    rule of every picture (svcore/holes.py)."""
    return holes(t)


def _cubic(t: np.ndarray, y: np.ndarray, x: np.ndarray) -> Tuple[np.ndarray, float]:
    """y at the times x by the cubic through its four nearest samples (Lagrange; any spacing): a smooth curve's error
    falls as the step^4 - closely enough that a noise-free signal reads noise-free against another run's samples. (The
    values, the RMS gain of the weights on the samples' own rounding: sqrt(mean sum w^2) - irregular spacing raises it.)"""
    j = np.clip(np.searchsorted(t, x, "right") - 2, 0, max(0, len(t) - 4))
    nodes = [t[np.minimum(j + q, len(t) - 1)] for q in range(4)]
    out, w2 = np.zeros(len(x)), np.zeros(len(x))
    for q in range(4):
        w = np.ones(len(x))
        for r in range(4):
            if r != q:
                with np.errstate(divide="ignore", invalid="ignore"):
                    w *= (x - nodes[r]) / (nodes[q] - nodes[r])
        out += w * y[np.minimum(j + q, len(t) - 1)]
        w2 += w * w
    return out, float(np.sqrt(np.mean(w2))) if len(x) else 1.0


def _close(t: np.ndarray, y: np.ndarray, x: np.ndarray,
           bend: Optional[Tuple[np.ndarray, np.ndarray]] = None) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """What a run's samples say about its value at times `x` where its curve is smooth at the four samples around each
    (`_bend`): between its straight line and its cubic there (`_cubic`; a linear resampling of it writes the one, the
    curve itself is the other), widened by the bend a piecewise-quadratic curve with one corner can hide between two
    samples - an eighth of its largest curvature, and half of how far the four curvatures differ (a corner's). Smooth,
    that is far closer than the line widened by its bend (`_pads`, which allows any corner). `bend`: `_bend(t, y)`, read
    once a run. (low, high, smooth)."""
    n = len(t)
    if n < 4:
        return np.full(len(x), np.nan), np.full(len(x), np.nan), np.zeros(len(x), dtype=bool)
    curv, ok = _bend(t, y) if bend is None else bend
    j = np.clip(np.searchsorted(t, x, "right"), 1, n - 1)         # the samples j - 1 .. j around x
    near = [np.clip(j + q, 0, n - 1) for q in (-2, -1, 0, 1)]
    smooth = np.logical_and.reduce([ok[i] for i in near])
    cs = np.array([curv[i] for i in near])
    h = t[j] - t[j - 1]
    pad = (np.max(np.abs(cs), axis=0) / 8.0 + 0.5 * np.ptp(cs, axis=0)) * h * h
    line = y[j - 1] + (y[j] - y[j - 1]) * ((x - t[j - 1]) / h)
    cub, _ = _cubic(t, y, x)
    return np.fmin(line, cub) - pad, np.fmax(line, cub) + pad, smooth


LAG_FIT = 9            # two grids: the slow run's samples one timing shift is fitted over (`_lag_fit`)


def _lag_fit(t: np.ndarray, y: np.ndarray, x: np.ndarray, v: np.ndarray, h: float, use: np.ndarray) -> np.ndarray:
    """The shift dx (|dx| <= h) at each of the slow run's times `x` that best lines its values `v` up with the fast run
    (t, y) over the LAG_FIT samples around it that it may `use` (the fast run smooth there: a corner or a step says
    nothing of a shift): least squares of v_k - y(x_k + dx) (Gauss-Newton on the fast run's slope, three steps - a
    shift of a curve is not linear in it)."""
    n = len(x)
    if n == 0 or len(t) < 4:
        return np.zeros(n)
    ker = np.ones(min(LAG_FIT, n))
    dx = np.zeros(n)
    for _ in range(3):
        xs = x + dx
        f, _ = _cubic(t, y, xs)
        j = np.clip(np.searchsorted(t, xs, "right"), 1, len(t) - 1)
        p = (y[j] - y[j - 1]) / (t[j] - t[j - 1])
        r = v - f
        ok = use & np.isfinite(r) & np.isfinite(p)
        p, r = np.where(ok, p, 0.0), np.where(ok, r, 0.0)
        # each window's own shift, from its samples' residuals at their own shifts (linearised about them)
        num = np.convolve(p * r + p * p * dx, ker, "same")
        den = np.convolve(p * p, ker, "same")
        with np.errstate(divide="ignore", invalid="ignore"):
            dx = np.clip(np.where(den > 0, num / den, 0.0), -h, h)
    return dx


def at_coarse(ta: np.ndarray, ya: np.ndarray, tb: np.ndarray, yb: np.ndarray, period: Optional[float],
              holes: np.ndarray) -> Optional[Tuple[np.ndarray, float, float]]:
    """A - B at the samples of the run with fewer of them (B on a tie), the other by `_cubic` there (an angle unwrapped;
    not in a hole of either run, nor beyond the other's ends): what the noise-free test reads on two grids, with how
    much of A's and of B's rounding it carries (1 for the run read at its own samples, `_cubic`'s gain for the other).
    None when either has fewer than 4 samples."""
    if len(ta) < 4 or len(tb) < 4:
        return None
    if period:
        ya, yb = _unwrap(ya, period), _unwrap(yb, period)
    (tf, yf), (tc, yc), sign = ((ta, ya), (tb, yb), 1.0) if len(tb) <= len(ta) else ((tb, yb), (ta, ya), -1.0)
    m = (tc >= tf[0]) & (tc <= tf[-1])
    for a0, a1 in holes:
        m &= ~((tc > a0) & (tc < a1))
    yi, g = _cubic(tf, yf, tc[m])
    dc = sign * (yi - yc[m])
    return (_wrap(dc, period) if period else dc), (g if sign > 0 else 1.0), (1.0 if sign > 0 else g)


def _no_data(u: np.ndarray, d: np.ndarray, holes: np.ndarray) -> np.ndarray:
    """`d` with NaN at the grid times strictly inside a hole of either run (`gaps`) - as a stretch of NaN in the data,
    no data for any rule, the noise or the heat map."""
    if not len(holes):
        return d
    out = np.array(d, dtype=np.float64, copy=True)
    for a0, a1 in holes:
        out[np.searchsorted(u, a0, "right"):np.searchsorted(u, a1, "left")] = np.nan
    return out


def _slow(ta: np.ndarray, tb: np.ndarray) -> Optional[Tuple[str, float]]:
    """Which run is sampled COARSE_RATIO x more slowly than the other ("A" / "B"), with the fast one's step; None."""
    sa, sb = (float(_median(np.diff(t))) if len(t) > 1 else 0.0 for t in (ta, tb))
    if sb >= COARSE_RATIO * sa > 0:
        return "B", sa
    if sa >= COARSE_RATIO * sb > 0:
        return "A", sb
    return None


def _own(u: np.ndarray, ts: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Where the samples of a run fall in the grid `u` (the union of both runs' samples, so each is in it once):
    (indices in u, indices in ts), sorted - the run's few samples looked up in the grid, not the grid in them (IV perf)."""
    k = np.searchsorted(u, ts, "left")
    i = np.flatnonzero(k < len(u))
    i = i[u[k[i]] == ts[i]]
    return k[i], i


def timed_difference(u: np.ndarray, ta: np.ndarray, ya: np.ndarray, tb: np.ndarray, yb: np.ndarray, va: np.ndarray,
                     vb: np.ndarray, d: np.ndarray, period: Optional[float]) -> np.ndarray:
    """A - B beyond the timing resolution of the two recordings: the gap between what each run's samples allow at each
    grid time (`_between`; 0 where they overlap). On one common grid it is A - B itself; on two grids, a fast change -
    a step of a command, a state, a switch - that falls between samples of one run while the other has already taken
    it is no difference (the same idea as "one written step is rounding", in time). A real later step, a different
    height, a spike of several samples: still apart at the samples of both."""
    if len(ta) == len(tb) and np.array_equal(ta, tb):
        return d
    ya2 = _unwrap(np.asarray(ya, dtype=np.float64), period) if period else np.asarray(ya, dtype=np.float64)
    yb2 = _unwrap(np.asarray(yb, dtype=np.float64), period) if period else np.asarray(yb, dtype=np.float64)
    shift = (va - vb) - d                                      # an angle: the turns d was wrapped by
    slow = _slow(ta, tb)
    own, js = _own(u, tb if slow and slow[0] == "B" else ta) if slow else (np.zeros(0, dtype=np.int64), None)
    if not len(own):
        alo, ahi = _between(u, ta, ya2)
        blo, bhi = _between(u, tb, yb2)
        blo, bhi = blo + shift, bhi + shift
        gap = np.where(alo > bhi, alo - bhi, np.where(ahi < blo, ahi - blo, 0.0))
        return np.where(np.isfinite(d), gap, np.nan)
    assert slow is not None and js is not None
    # One run sampled COARSE_RATIO x more slowly than the other: between two of its samples the faster run shows what
    # the slow one cannot (a peak, a corner, a saw-tooth of a 25 Hz command recorded at 5 Hz) - the slow run's line
    # between its samples, even widened by its bend, is no bound there. The difference is read at the slow run's own
    # samples, against what the fast run allows within one of ITS steps of them (two recorders' moments are not lined
    # up closer than the faster one's step - as a start: no shift below one sample can be told), and between two of
    # them it is what both say (the smaller, when they agree in sign, else none). A real difference still shows at the
    # slow run's samples, to within one of its steps.
    (ys, sgn), (tf, yf, hf) = ((yb2, -1.0), (ta, ya2, slow[1])) if slow[0] == "B" else ((ya2, 1.0), (tb, yb2, slow[1]))
    x = u[own]
    pf = _pads(tf, yf)
    lo_hi = [_between(x + dx, tf, yf, pf) for dx in (-hf, 0.0, hf)]
    flo, fhi = np.fmin.reduce([q[0] for q in lo_hi]), np.fmax.reduce([q[1] for q in lo_hi])
    # T3-W5: where the fast run is smooth around the sample it is known there far more closely (`_close`) than its
    # line widened by its bend over three of its steps - which swallowed a lasting offset of 1e-4 on a curve of 1. The
    # timing allowance then is ONE shift for the neighbourhood (`_lag_fit`, within one fast step), not any shift at
    # each sample: a clock offset moves every sample alike, an offset in value cannot be one shift where the slope
    # turns
    v = ys[js] + (0.0 if sgn > 0 else shift[own])           # the slow run's own value (B carries the turns)
    vf = v - (shift[own] if sgn > 0 else 0.0)                 # ... in the fast run's turns
    bf = _bend(tf, yf) if len(tf) >= 4 else None
    smooth = _close(tf, yf, x, bf)[2]
    dx = _lag_fit(tf, yf, x, vf, hf, smooth)

    def apart(lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
        return np.where(vf > hi, vf - hi, np.where(vf < lo, vf - lo, 0.0))
    g = apart(flo, fhi)
    if smooth.any():
        # the shift of any window that holds the sample lines it up (the one centred on it, the ones it ends): a change
        # at 30 s is not smeared back over the half window before it
        idx = np.arange(len(x))
        best = None
        for o in (0, -(LAG_FIT // 2), LAG_FIT // 2):
            clo, chi, sm = _close(tf, yf, x + dx[np.clip(idx + o, 0, len(x) - 1)], bf)
            gc = np.where(sm, apart(clo, chi), np.inf)
            best = gc if best is None else np.where(np.abs(gc) < np.abs(best), gc, best)
        assert best is not None
        g = np.where(smooth & np.isfinite(best), best, g)
    # A - B: the slow run's value against the fast run's range (sgn: which of them is A)
    g = g * sgn
    g = np.where(np.isfinite(d[own]), g, np.nan)
    mark = np.zeros(len(u), dtype=np.int64)
    mark[own] = 1
    k0 = np.maximum(np.cumsum(mark) - 1, 0)                     # the slow run's samples at or around each grid time
    k1 = np.minimum(k0 + 1 - mark, len(own) - 1)
    g0, g1 = g[k0], g[k1]
    return np.where(g0 * g1 > 0, np.sign(g0) * np.fmin(np.abs(g0), np.abs(g1)), np.where(np.isnan(g0 * g1), np.nan, 0.0))


def part_one(a: Series, b: Series, name: str, r0: float, r1: float, *, span0: Optional[float] = None,
             event: Optional[float] = None, k: float = 4.0, floor: float = 0.0, persist: int = 3,
             cols: Tuple[float, float, int] = (0.0, 1.0, 0), spark_n: int = 120) -> Dict:
    """One signal of both runs (A already on B's clock). [r0, r1]: the range looked at; `span0`: a span's start - a
    signal parted before it and still apart there is "already", else it is looked for from `span0` on; `event`: a
    moment (the difference there is given). `cols`: the heat map's columns (c0, c1, n); `spark_n`: the A-over-B
    picture's points. status: parted / already / same / skip / nodata."""
    return judge(prepare(a, b, name), a, b, name, r0, r1, span0=span0, event=event, k=k, floor=floor, persist=persist,
                 cols=cols, spark_n=spark_n)


SCALE_LIMIT = 2.0 ** 300   # values beyond this (or under its inverse) are scaled by a power of two before their squares


def _scale_of(ya: np.ndarray, yb: np.ndarray) -> float:
    """A power of two that brings the runs' largest magnitude near 1 when it is beyond SCALE_LIMIT either way; else 1."""
    m = max([float(np.max(np.abs(y))) for y in (ya, yb) if len(y)] or [0.0])
    if m == 0 or 1.0 / SCALE_LIMIT < m < SCALE_LIMIT:
        return 1.0
    return float(2.0 ** -np.round(np.log2(m)))


def prepare(a: Series, b: Series, name: str) -> Dict:
    """IV perf: what `part_one` reads from the pair whatever is asked of it (the range, k, the floor, persist, the
    heat map's columns): the threshold's costly part - kept by the caller for a question asked again (a resize, the
    sensitivity, the range), COMPACT: nothing per sample (300 pairs of a million samples in a few MB; `judge` lines the
    pair up again - a few interpolations - rather than keep 8 bytes a sample of each array). {"done": the item itself}
    for a pair with nothing to compare (no data, a constant, a counter); else {lo, hi, period, base (`threshold_base`),
    rate, step (the grid's), twin (both runs' samples the same)}; `kinds`: what `uninformative` says of each run (not
    for no data); and "_lined" (the lined-up pair, for the judge that follows at once - never kept)."""
    ta, ya = _samples(a)
    tb, yb = _samples(b)
    out: Dict = {"name": name, "status": "nodata"}
    if len(ta) < 2 or len(tb) < 2:
        return {"done": out}
    lo, hi = max(float(ta[0]), float(tb[0])), min(float(ta[-1]), float(tb[-1]))
    if hi <= lo:
        return {"done": out}
    # a bystander of a simulation pair: the same samples in both runs - each run's own properties read once
    twin = len(ta) == len(tb) and np.array_equal(ta, tb) and np.array_equal(ya, yb)
    ka = uninformative(ta, ya, lo, hi)
    kb = ka if twin else uninformative(tb, yb, lo, hi)
    if ka == kb == "constant":
        va0, vb0 = constants(ta, ya, tb, yb, lo)
        same = abs(va0 - vb0) <= 1e-9 * max(1.0, abs(va0), abs(vb0))
        return {"done": {**out, "status": "skip", "skip": "constant" if same else "constantDiffers", "a": va0, "b": vb0},
                "kinds": (ka, kb)}
    # T3-W4: between two runs every signal both have is compared - a heartbeat that stops, a relay at another period,
    # a repeating command with other levels, a counter of events are differences; only a clock or a count of samples
    # in both runs (time itself, which the lining up accounts for) is left out
    if ka == kb == "counter" and time_itself(ta, ya, lo, hi) and time_itself(tb, yb, lo, hi):
        return {"done": {**out, "status": "skip", "skip": "counter"}, "kinds": (ka, kb)}
    sc = _scale_of(ya, yb)
    if sc != 1.0:                    # values of 1e300 (or 1e-300): worked on scaled by a power of two - exact - so no
        ya, yb = ya * sc, yb * sc    # square overflows; every number said is given back in the runs' own units
    period, u, va, vb, d = difference(ta, ya, tb, yb, lo, hi, name)
    holes = {run: h[(h[:, 1] > lo) & (h[:, 0] < hi)] for run, h in (("A", gaps(ta)), ("B", gaps(tb)))}
    hole = np.r_[holes["A"], holes["B"]]
    d = _no_data(u, d, hole)
    inA, inB = (ta >= lo) & (ta <= hi), (tb >= lo) & (tb <= hi)
    two = not (len(ta) == len(tb) and np.array_equal(ta, tb))
    dt_ = timed_difference(u, ta, ya, tb, yb, va, vb, d, period) if two else d
    base = threshold_base(ya[inA], yb[inB], va, vb, d, period,
                          (lambda: at_coarse(ta[inA], ya[inA], tb[inB], yb[inB], period, hole)) if two else None,
                          (lambda: dt_) if two else None, u)
    dts = [float(_median(np.diff(x))) for x in (ta, tb)]
    rate = 1.0 / max(dts) if max(dts) > 0 else 0.0                 # the coarser of the two
    step = float(_median(np.diff(u))) if len(u) > 1 else 0.0
    return {"lo": lo, "hi": hi, "period": period, "base": base, "rate": rate, "step": step, "twin": twin, "kinds": (ka, kb),
            **({"scale": sc} if sc != 1.0 else {}),
            "holes": hole, **({"gaps": [{"run": run, "t0": float(a0), "t1": float(a1)} for run, h in holes.items()
                                        for a0, a1 in h]} if len(hole) else {}),
            "_lined": (period, u, va, vb, d, dt_)}


def _spread_beyond(sp: Dict, dt_: np.ndarray, res: np.ndarray) -> Dict:
    """The spread rule's per-sample result less every run of firing windows where A - B beyond the grids' timing
    (`dt_`) is nil - within the written rounding (`res`) at every sample of it: a scatter there is what two grids make
    of one signal (a file against its own resampling: T3-W6), and a parting with no difference beyond its threshold is
    never one (the invariant of 6ec9f9c)."""
    over = sp["over"]
    edge = np.diff(np.r_[0, over.astype(np.int8), 0])
    drop = np.zeros(len(over), dtype=bool)
    for s0, s1 in zip(np.flatnonzero(edge == 1), np.flatnonzero(edge == -1)):
        if not (np.abs(dt_[s0:s1]) > res[s0:s1]).any():          # (NaN, no data: no difference either)
            drop[s0:s1] = True
    if not drop.any():
        return sp
    return {**sp, "over": over & ~drop, "term": np.where(drop, np.minimum(sp["term"], 0.99), sp["term"])}


def _ratio(p: Dict, ta: np.ndarray, ya: np.ndarray, tb: np.ndarray, yb: np.ndarray, name: str, k: float,
           floor: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray, Dict, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """A prepared pair (not done) judged with k and floor: u, d, the timed difference, the threshold (`threshold_at`),
    the ratio (|A - B| / threshold: 1 where a rule fires) and where each rule fires (level, spike, spread). The pair is
    lined up again here (`difference`: the same numbers `prepare` read) unless `prepare` has just done it."""
    if "_lined" in p:
        period, u, va, vb, d, dt_ = p["_lined"]
    else:
        period, u, va, vb, d = difference(ta, ya, tb, yb, p["lo"], p["hi"], name)
        d = _no_data(u, d, p["holes"])
        # every rule reads only what the timing of the two grids does not explain (the level: from `prepare`); the
        # noise and the scatter read A - B itself
        dt_ = timed_difference(u, ta, ya, tb, yb, va, vb, d, period)
    per = expand(p["base"], va, vb, period)
    th = threshold_at(per, k, floor)
    thr_u = th["thr"]
    with np.errstate(all="ignore"):
        sp = th.get("spread")
        if sp is not None and sp["over"].any():
            sp = th["spread"] = _spread_beyond(sp, dt_, per["res"])
        over_spread = sp["over"] if sp else np.zeros(len(d), dtype=bool)
        if th["regime"] == "measured":
            # 1 = a rule fires: the level at the threshold, a raw excursion at SPIKE x it, the scatter at its limit
            ratio = np.fmax(np.abs(th["level"]) / thr_u, np.abs(dt_) / (SPIKE * thr_u))
            if sp:
                ratio = np.fmax(ratio, sp["term"])
            over_level = np.abs(th["level"]) > thr_u
            over_spike = np.abs(dt_) > SPIKE * thr_u
            # the mean rule: at each scale L, the mean of A - B over L samples against z x its own standard error
            # there (the local noise x the scale's rho, more where the mean has fewer samples at the ends); z: k,
            # raised for the many windows looked at (the largest of N independent normal means stays below
            # sqrt(2 ln N) + 1 but for about one in a thousand - k = 4 at N up to 30; 4.7 at 1000)
            if th.get("means"):
                src = dt_                                  # on two grids, what their timing does not explain
                ok = np.isfinite(src)
                full = bool(ok.all())
                c = np.r_[0.0, np.cumsum(src if full else np.where(ok, src, 0.0))]   # once, for every scale
                kk = None if full else np.r_[0, np.cumsum(ok)]
                means = []
                for L, rho, *wand in th["means"]:
                    m, cnt = running_mean(c, kk, L)
                    z = k * max(1.0, (np.sqrt(2.0 * np.log(max(len(d) / L, 1.0))) + 1.0) / 4.0)
                    lim = (z * rho) * th["local"]
                    short = cnt < L                                # the ends (and around no data): fewer samples
                    if short.any():
                        lim = np.where(short, lim * np.sqrt(L / np.maximum(cnt, 1)), lim)
                    if floor > 0:
                        lim = np.maximum(lim, floor * th["range"])
                    r_m = np.abs(m) / np.maximum(lim, 1e-300)
                    # a LASTING change: the mean above its limit for two of its windows in a row (a short event - a
                    # spike of a few samples - lifts every mean that holds it, for one window: the spike rule's); past 1
                    # in the heat only there
                    hold = _runs_at_least(r_m > 1.0, 2 * L)
                    ratio = np.fmax(ratio, np.where(hold, r_m, np.fmin(r_m, 0.99)) if hold.any() else np.fmin(r_m, 0.99))
                    means.append({"L": L, "rho": rho, "m": m, "ratio": r_m, "src": src, "hold": hold,
                                  "wander": wand[0] if wand else rho, "lim": lim})
                th["meanCurves"] = means
        else:
            ratio = np.abs(dt_) / thr_u
            over_level = ratio > 1.0
            over_spike = np.zeros(len(d), dtype=bool)
    ratio = np.minimum(ratio, RATIO_CAP)                          # noise-free runs: huge ratios; capped, still finite
    void = ~np.isfinite(d)
    if void.any():                    # no data in a run (NaN, a gap): no rule fires there - the level is filled across
        ratio = np.where(void, np.nan, ratio)
        over_level, over_spike, over_spread = over_level & ~void, over_spike & ~void, over_spread & ~void
    for mc in th.get("meanCurves", []):
        mc["over"] = mc["hold"] & ~void
    return u, d, dt_, th, ratio, over_level, over_spike, over_spread


def heat_again(p: Dict, a: Series, b: Series, name: str, k: float, floor: float,
               cols: Tuple[float, float, int]) -> List[Optional[float]]:
    """IV perf: a prepared pair's heat-map row alone (`judge`'s, for another number of columns - a resize)."""
    (ta, ya), (tb, yb) = _samples(a), _samples(b)
    sc = p.get("scale", 1.0)
    u, _, _, _, ratio, _, _, _ = _ratio(p, ta, ya * sc, tb, yb * sc, name, k, floor)
    return heat_row(u, ratio, *cols)


def _times(th: Dict, dt_: np.ndarray, i0: int, i1: int, spike: np.ndarray, spread_: np.ndarray) -> Tuple[Optional[float], str]:
    """How large the difference found is, in the noise it was found against: (how many times it, "noise"). By the rule
    that found it: the level where it is largest, a raw excursion, the scatter in a vibration, or the mean of many
    samples (that one may be under 1: a lasting offset smaller than the noise of one sample). A noise-free pair has no
    noise to count in: times the smallest step its values are written with, "digits"."""
    seg = slice(i0, i1)
    with np.errstate(all="ignore"):
        if th["regime"] != "measured":
            r = np.abs(dt_[seg]) / th["digits"][seg]
            r = r[np.isfinite(r)]
            most = float(r.max()) if len(r) else np.inf
            return (_r(most) if most < 1e6 else None), "digits"      # a signal of a few levels has no last digit to count in
        n = np.maximum(th["local"][seg], 1e-300)
        got = []
        lv = np.abs(th["level"][seg]) / n
        if (np.abs(th["level"][seg]) > th["thr"][seg]).any():
            got.append(lv)
        if spike[seg].any() and not got:                 # (a single sample also holds its own noise: the level is the size)
            got.append(np.where(spike[seg], np.abs(dt_[seg]) / n, 0.0))
        if spread_[seg].any():
            d2 = dt_[seg][spread_[seg]] ** 2
            got.append(np.array([np.sqrt(np.nanmean(d2)) / float(np.median(n[spread_[seg]]))]))
        for mc in th.get("meanCurves", []):
            if mc["over"][seg].any() and not got:
                got.append(np.where(mc["over"][seg], np.abs(mc["m"][seg]) / n, 0.0))
        best = [float(np.nanmax(x)) for x in got if len(x) and np.isfinite(x).any()]
    # (beside arithmetic's own dust there is no noise to count in: "1e15 times its noise" of a pair with none - WCH-1)
    return (_r(max(best)), "noise") if best and max(best) < 1e6 else (None, "digits" if best else "noise")


def only_noise(s: Series, lo: float, hi: float) -> bool:
    """Whether a run is nothing but noise about one level in [lo, hi]: its beginning and its end are two samples of the
    same thing, neither leaving the other by more than their noise. Two such runs share no course and need none; two
    that move, each its own way, cannot be judged."""
    t, y = _samples(s)
    k = (t >= lo) & (t <= hi)
    t, y = t[k], y[k]
    m = int(0.62 * len(y))                                     # (not a half: a wave of whole periods would be its own copy)
    if m < 8:
        return False
    a, b = (t[:m], y[:m]), (t[:m], y[-m:])
    p = prepare(a, b, "")
    p.get("base", {}).pop("unrelated", None)                   # that they share no course is what a noise is
    return judge(p, a, b, "", -np.inf, np.inf, spark_n=0)["status"] == "same"


LEAST = 40              # samples in common under which a pair's noise is not known: too few to tell noise from none


def judge(p: Dict, a: Series, b: Series, name: str, r0: float, r1: float, *, span0: Optional[float] = None,
          event: Optional[float] = None, k: float = 4.0, floor: float = 0.0, persist: int = 3,
          cols: Tuple[float, float, int] = (0.0, 1.0, 0), spark_n: int = 120) -> Dict:
    """`part_one` from what `prepare` read of the pair (not changed: it may be kept for the next question)."""
    if "done" in p:
        return dict(p["done"])
    ta, ya = _samples(a)
    tb, yb = _samples(b)
    out: Dict = {"name": name, "status": "nodata"}
    lo, hi, period, rate = p["lo"], p["hi"], p["period"], p["rate"]
    sc = p.get("scale", 1.0)
    u, d, dt_, th, ratio, over_level, over_spike, over_spread = _ratio(p, ta, ya * sc, tb, yb * sc, name, k, floor)
    thr_u, sp = th["thr"], th.get("spread")
    over = over_level | over_spike | over_spread
    for mc in th.get("meanCurves", []):
        over = over | mc["over"]
    half_window = 0.5 * th.get("window", 0) * p["step"]
    out.update(status="same", threshold=float(thr_u.max()), thresholdFrom=th["by"], regime=th["regime"],
               noise=th["noise"], range=th["range"], rate=rate, overlap=[lo, hi], **({"period": period} if period else {}),
               **({"gaps": p["gaps"]} if "gaps" in p else {}))
    n_common = min(int(np.count_nonzero((x >= lo) & (x <= hi))) for x in (ta, tb))
    if n_common < LEAST:
        out["few"] = n_common                 # "parted" and "the same" are both a guess here: said so, never ranked first
    i_end = int(np.searchsorted(u, r1, "right"))                  # samples up to the range's end
    i_beg = int(np.searchsorted(u, r0, "left"))
    if i_end <= i_beg:
        out["status"] = "nodata"
        return out

    def first(i0: int) -> Tuple[Optional[int], str, float]:
        """The first parting from i0 on: (sample, the rule that found it first, its uncertainty). The rules that part
        within the spread's reference window of each other describe one parting: its uncertainty covers them all (two
        drifting sensors: the scatter may rise by chance before the level climbs - the time is then no more certain
        than the climb)."""
        hits = [(i, rule, _uncertainty(u, i, rule, th, thr_u, half_window))
                for i, rule in ((first_run(over_level, i0, i_end, persist), "level"),
                                (first_run(over_spike, i0, i_end, persist), "spike"),
                                (_spread_start(sp, over_spread, d, i0, i_end, th.get("window", 0)), "spread"))
                if i is not None]
        lv = hits[0] if hits and hits[0][1] == "level" else None
        for mc in th.get("meanCurves", []):       # the mean rule is the level's, read over more samples
            j = first_run(mc["over"], i0, i_end, persist)
            if j is None:
                continue
            # ... and for a CHANGE of level - a step the mean passes within about its own window. A slow climb (a
            # ramp, a drift, a runaway growing for seconds) has no moment a mean could place: the level's, with the
            # climb as its uncertainty
            low = np.flatnonzero(mc["ratio"][i0:j + 1] <= 0.1)
            # - and a change FROM somewhere: the mean was within a tenth of its limit before it. A mean off from the
            # first sample has no moment of change: it is "apart from the start" only when it is beyond what the
            # means wander about their own middle at this scale (`wander`: 1/f noise sits off for long stretches,
            # beyond what the differences of neighbouring means say - a false parting at 0.8 s of 600; a calibration
            # bias - the commonest difference of two sensors - shifts every mean alike, T3-W1)
            if not len(low):
                if not (np.abs(mc["m"][j]) > mc["lim"][j] * mc["wander"] / mc["rho"]):
                    continue
                hits.append((i0, "level", float(u[min(j + mc["L"], len(u) - 1)] - u[i0])))
                level_sign[i0] = float(np.sign(mc["m"][j]))
                from_start.add(i0)
                if lv is not None:
                    hits.remove(lv)
                lv = hits[-1]
                continue
            if float(u[j] - u[i0 + low[-1]]) > 2 * mc["L"] * p["step"]:
                continue
            # the change point's likelihood reads samples as independent: correlated noise (rho^2 L > 1 - a coloured
            # noise's means scatter more than independent samples' would) widens it by that factor
            c, unc_m, sgn = change_point(mc["src"], j, mc["L"], max(i0, j - mc["L"]),
                                         th["local"][j] * np.sqrt(max(1.0, mc["rho"] ** 2 * mc["L"])))
            # it is for what the level cannot see in time, or places it more closely: when the level's own answer
            # already holds this moment (within its uncertainty), the narrower of the two stands
            if lv is not None and abs(float(u[c]) - float(u[lv[0]])) <= lv[2]:
                if unc_m * p["step"] >= lv[2]:
                    continue
                hits.remove(lv)
            hits.append((c, "level", unc_m * p["step"]))
            lv = hits[-1]
            level_sign[c] = sgn
        if not hits:
            return None, "level", 0.0
        spans = sorted((float(u[i]) - un, float(u[i]) + un, i, rule) for i, rule, un in hits)
        i, rule, _ = min(hits)
        t0 = float(u[i])
        lo_t, hi_t = spans[0][0], spans[0][1]
        near = SPREAD_REF * 2 * half_window                      # the spread's reference window, in seconds
        for a0, a1, _, _ in spans[1:]:
            if a0 <= hi_t + near:                                # within one reference window: one parting
                hi_t = max(hi_t, a1)
        return i, rule, float(max(t0 - lo_t, hi_t - t0)) if th["regime"] == "measured" else 0.0
    level_sign: Dict[int, float] = {}
    from_start: set = set()                                         # partings a mean found off from the first sample
    i, rule, unc = first(0 if span0 is not None else i_beg)
    if span0 is not None and i is not None and u[i] < span0:
        j0 = int(np.searchsorted(u, span0, "left"))
        # still apart at the span's start unless back under the threshold for the `persist` samples up to it (a
        # difference crossing zero right at the start, or a noisy sample there, is not "came back")
        if over[max(0, j0 - persist + 1):j0 + 1].any():
            out.update(status="already", t=float(u[i]), up=bool((dt_[i] or d[i]) > 0), by=rule, tUncertainty=unc,
                       thresholdAt=float(thr_u[i]))
            i = None
        else:                                                     # parted and came back: looked for again in the span
            i, rule, unc = first(j0)
    if i is not None:
        sign = (level_sign.get(i, th["level"][i]) if rule == "level" and th["regime"] == "measured"
                else (dt_[i] or d[i]))
        out.update(status="parted", t=float(u[i]), up=bool(sign > 0), stay=float(over[i:i_end].mean()), by=rule,
                   thresholdAt=float(thr_u[i]),
                   tUncertainty=unc)
        if i in from_start:                   # T3-W1: apart from the first sample (a bias) - no moment of change to tell
            out["fromStart"] = True
    if out["status"] in ("parted", "already") and th.get("copy"):
        # judged as copies (`agree`): the runs carried the very same samples while they moved, and stop here - said as
        # that (a log duplicated, then two recordings), not as a change of level
        out["copy"] = True
    if out["status"] == "same" and th.get("wanders"):
        out["wanders"] = True                 # a slow noise of both runs or a slow difference: not told apart
    if out["status"] == "same" and th.get("unrelated"):
        # what "the same" can mean here: their level and spread (a parting needs no such word) - which is all there is to
        # compare when each run is nothing but noise about one level
        out["onlyNoise" if only_noise(a, lo, hi) and only_noise(b, lo, hi) else "unrelated"] = True
    # what `persist` passed over: differences beyond the threshold for fewer samples in a row (a parting needs `persist`
    # - a decision; a single-sample glitch is not one) - in the range, before the parting if there is one, so the
    # account can say "differs for single samples at ..."
    stop = i_end if out["status"] != "parted" else int(np.searchsorted(u, out["t"], "left"))
    seg = (over_level | over_spike)[i_beg:stop]
    if seg.any():
        edge = np.diff(np.r_[0, seg.astype(np.int8), 0])
        st_, en_ = np.flatnonzero(edge == 1), np.flatnonzero(edge == -1)
        brief_ = (en_ - st_) < persist
        if out["status"] == "parted":         # (the sample or two that the parting itself is known to: its beginning, not a glitch before it)
            brief_ &= u[i_beg + np.minimum(en_, len(seg)) - 1] < out["t"] - float(out.get("tUncertainty") or 0.0) * (1 + 1e-9)
        if brief_.any():
            out["short"] = {"count": int(brief_.sum()), "t": float(u[i_beg + st_[brief_][0]]),
                            "samples": int((en_ - st_)[brief_].max())}
            if out.get("copy") and out["short"]["t"] < out.get("t", np.inf):
                # copies "until t" they were not: they differed before it, for single samples (T3-M1) - a plain parting
                del out["copy"]
    # the size of the difference: at the range's end, at its largest in the range, at the event
    rr = ratio[i_beg:i_end]
    fin = np.isfinite(rr)
    if fin.any():
        # the largest difference, as its name says: the largest |A - B| in the range beyond what the two grids' timing
        # allows (on one grid A - B itself) - not the difference where the ratio is largest (it read "largest A - B
        # 1.4e-05" for a difference of 1.0, and 0 for partings found by the level), with its ratio and threshold there
        dd_ = np.abs(dt_[i_beg:i_end])
        j = i_beg + int(np.nanargmax(np.where(np.isfinite(dd_) & fin, dd_, -np.inf)))
        out["peak"] = {"t": float(u[j]), "d": _r(float(dt_[j])), "ratio": _r(float(ratio[j])), "threshold": _r(float(thr_u[j]))}
        e = i_beg + int(np.flatnonzero(fin)[-1])
        out["atEnd"] = {"t": float(u[e]), "d": _r(float(d[e])), "ratio": _r(float(ratio[e])), "threshold": _r(float(thr_u[e]))}
    if over[i_beg:i_end].any():
        out["times"], out["timesOf"] = _times(th, dt_, i_beg, i_end, over_spike, over_spread)
    if event is not None and lo <= event <= hi:
        dv = float(np.interp(event, u, d))
        out["atEvent"] = {"d": _r(dv), "ratio": _r(float(np.interp(event, u, ratio)))}
    c0, c1, n = cols
    if n > 0:
        out["heat"] = heat_row(u, ratio, c0, c1, n)
        out["sparkA"] = spark(ta, ya, c0, c1, spark_n)
        out["sparkB"] = {kk: list(v) for kk, v in out["sparkA"].items()} if p["twin"] else spark(tb, yb, c0, c1, spark_n)
    if sc != 1.0:                            # in the runs' own units again (see `prepare`)
        for key in ("threshold", "noise", "range", "thresholdAt"):
            if key in out:
                out[key] = out[key] / sc
        for key in ("peak", "atEnd", "atEvent"):
            for f in ("d", "threshold"):
                if key in out and out[key].get(f) is not None:
                    out[key][f] = _r(out[key][f] / sc)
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


FLAT_WIDTH = 0.5        # the match within 95 % of its best over more than this share of the shifts tried: no one lag


def lag_supported(curve: Dict, lg: float, max_lag: float) -> bool:
    """Whether a lag found between two differences is one number: not flat (a ramp against a ramp - an integrator's
    output, a drift - matches about as well at every shift: the share of shifts within 95 % of the best is above
    FLAT_WIDTH) and not at the edge of the shifts tried (the best may lie beyond them)."""
    r = np.abs(_f(curve.get("r", [])))
    if not len(r) or r.max() <= 0:
        return False
    return bool(np.mean(r >= 0.95 * r.max()) <= FLAT_WIDTH and abs(lg) < 0.95 * max_lag)


def chain(ranked: List[Dict], r1: float, min_r: float = 0.5) -> Dict:
    """Signals whose differences have a similar shape, in the order they parted: the difference of each of the earliest
    CHAIN_MAX ranked signals against each later one (`firstchange.lag`, the lag between two signals). An edge p -> q
    when the shapes match (`min_r` or more, no second shift as good - `two_humps`) and q's follows p's: with its lag
    when the lag is one number (`lag_supported`) and positive; with lag None - the ORDER only, from the parting times -
    when the match is flat or at the edge (a ramp on a ramp: any shift fits, so no lag is shown rather than a wrong one).
    A clear negative lag (q's shape leads p's though it parted later): no edge. Each signal `follows` the latest earlier
    one it has an edge from - the chain. "Follows", never "is caused by"; the order of parting is the main result."""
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
            max_lag = min(room / 2, max(4 * gap, room / 8))
            res = lag(tp, dp, tq, dq, w0, r1, max_lag=max_lag)
            lg, rr, curve = res.get("lag"), res.get("r"), res.get("curve")
            if not (res.get("status") == "ok" and isinstance(lg, float) and isinstance(rr, float) and abs(rr) >= min_r
                    and isinstance(curve, dict) and not two_humps(curve)):
                continue
            one = lag_supported(curve, lg, max_lag)
            if one and lg <= 0:
                continue
            edges.append({"a": p["name"], "b": q["name"], "lag": lg if one else None, "r": rr})
    for q in nodes:
        into = [e for e in edges if e["b"] == q["name"]]
        if into:
            e = max(into, key=lambda e: next(x["t"] for x in nodes if x["name"] == e["a"]))
            q["follows"] = {"name": e["a"], "lag": e["lag"], "r": e["r"]}
    return {"nodes": [x["name"] for x in nodes], "edges": edges}


VAGUE = 3.0             # known to a window this many times as wide as two others it overlaps: it does not tie THEM together


def _wide(x: Dict) -> float:
    """How closely a parting is known: its window (t +- its uncertainty), never closer than its own sample period."""
    return max(2.0 * float(x.get("tUncertainty") or 0.0), 1.0 / (x.get("rate") or 1e9))


def surely_after(p: Dict, q: Dict) -> bool:
    """q parted after p: their windows (t +- `tUncertainty`) do not overlap, and they are not within half the coarser sample
    period of the two - on the same sample of the coarser one."""
    per = max(1.0 / (p.get("rate") or 1e9), 1.0 / (q.get("rate") or 1e9))
    return q["t"] - p["t"] > max(0.5 * per, float(p.get("tUncertainty") or 0.0) + float(q.get("tUncertainty") or 0.0))


def ties(ranked: List[Dict]) -> List[Dict]:
    """The ranked signals in groups of ties, their order told pair by pair (WCH-1): one joins the group before it when it is
    surely after none of that group (`surely_after`). A signal known only to a wide window (`vague`: VAGUE x as wide as two
    others that ARE in order, both inside its window) is a group of its own, last, and no reason to call the others a tie:
    one 1 Hz signal known to 12 .. 28 s made 19.99 .. 20.01 and 20.05 .. 21.23 "their order cannot be told". Never chained
    on: a noise-free cascade parts one sample after another, and that order is the answer. Sets each one's `group` (and
    `vague`)."""
    vague = []
    for x in ranked:
        x.pop("vague", None)
        near = [y for y in ranked if y is not x and VAGUE * _wide(y) <= _wide(x) and not surely_after(x, y) and not surely_after(y, x)]
        near.sort(key=lambda y: float(y["t"]))
        if any(surely_after(p, near[-1]) for p in near[:-1]):
            vague.append(x)
    out: List[Dict] = []
    members: List[List[Dict]] = []
    for x in ranked:
        if any(x is v for v in vague):
            continue
        if members and not any(surely_after(p, x) for p in members[-1]):
            members[-1].append(x)
            out[-1]["names"].append(x["name"])
            out[-1]["t1"] = x["t"]
        else:
            members.append([x])
            out.append({"t0": x["t"], "t1": x["t"], "names": [x["name"]]})
        x["group"] = len(out) - 1
    for x in vague:
        x["vague"] = True
        x["group"] = len(out)
        out.append({"t0": x["t"], "t1": x["t"], "names": [x["name"]], "vague": True})
    return out


def divergence(pairs: Sequence[Tuple[str, Series, Series]], r0: float, r1: float, *, span0: Optional[float] = None,
               event: Optional[float] = None, k: float = 4.0, floor: float = 0.0, persist: int = 3, cols: int = 400,
               spark_n: int = 120, prepared: Callable[[str, Series, Series], Dict] = lambda n, a, b: prepare(a, b, n)) -> Dict:
    """Every pair (name, A on B's clock, B) looked at in [r0, r1] (`part_one`); the parted ones ranked by when they
    parted, ties grouped (`ties`), the chain. The heat map's
    columns cover [r0, r1]. `prepared(name, a, b)`: `prepare`'s answer for the pair (IV perf: the caller may keep it
    for the next question)."""
    items = [judge(prepared(name, a, b), a, b, name, r0, r1, span0=span0, event=event, k=k, floor=floor,
                   persist=persist, cols=(r0, r1, cols), spark_n=spark_n) for name, a, b in pairs]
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
