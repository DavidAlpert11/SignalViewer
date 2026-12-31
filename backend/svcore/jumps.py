"""Every jump of one signal, and how well the time of each is known (docs/dev/briefs/WHY_HERE.md).

A jump: within `widest` seconds (or a few samples) the level moves further than this signal ordinarily moves in as long. At windows of 1, 2, 4 ...
samples up to `widest`, the mean after a moment less the mean before it is held against the usual size of that very difference in the whole
recording: a wave, a drift and a walk only do what they always do; a step, a ramp, a spike of one sample stand out. The finest window that shows a
jump keeps it. All the samples are looked at; only the usual size is read from a part of them.

`fit` then says when: the best line "level, rise, level" through the samples round it, and every start of the rise that the samples do not
rule out - so a coarse sample time, noise, a slow rise and a hole in the recording each widen the band [lo, hi] by what they really hide.
Pure functions on arrays; nothing here knows a signal's name."""
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

K = 6.0                 # times the usual difference
SCALE_POINTS = 16384    # samples the usual difference is read from (blocks spread over the recording)
GRID = 36               # starts and ends of a rise that are tried at once
SURE = 11.0             # a start is ruled out when it fits worse by this (3.3 standard errors)
SPIKE = 5               # samples: up and back within so many is a spike
FEW = 8                 # samples before a jump under which what is usual is not known


@dataclass
class Jump:
    t: float                    # the first sample that has moved (a step), where the rise begins (a ramp)
    lo: float                   # it surely had not begun ...
    hi: float                   # ... and surely had
    kind: str                   # step / ramp / spike / state
    size: float
    before: float               # the level before and after (a spike: its top)
    after: float
    rise: float                 # seconds the rise took (0: within a sample)
    why: str                    # what makes the band: sample / gap / noise
    samples: int = 0            # of a spike
    i: int = 0                  # its first sample
    j: int = 0                  # the first sample after the rise


@dataclass
class Jumps:
    """The jumps of one signal in time order: `first` / `last` sample of each, a coarse time `at`, `up` its direction, `win` the window that showed it."""
    t: np.ndarray
    y: np.ndarray
    dt: float
    noise: float = 0.0                                                   # of one sample
    state: bool = False
    first: np.ndarray = field(default_factory=lambda: np.zeros(0, int))
    last: np.ndarray = field(default_factory=lambda: np.zeros(0, int))
    up: np.ndarray = field(default_factory=lambda: np.zeros(0, int))
    win: np.ndarray = field(default_factory=lambda: np.zeros(0, int))
    peak: np.ndarray = field(default_factory=lambda: np.zeros(0, int))   # the sample at which it moved the most
    up_for: np.ndarray = field(default_factory=lambda: np.zeros(0, int)) # a spike: its samples (0: it is none)
    at: np.ndarray = field(default_factory=lambda: np.zeros(0))
    rough: np.ndarray = field(default_factory=lambda: np.zeros(0))       # its size, before it is fitted
    wander: Dict[int, float] = field(default_factory=dict)               # window -> how much more it moves than white noise would
    turned: np.ndarray = field(default_factory=lambda: np.zeros(0))      # an angle: when it went through its turn
    on_change: bool = False                                              # written only when it changes
    widest: float = 1.0
    flat: bool = False                                                   # one value all along
    _fits: Dict[int, Optional[Jump]] = field(default_factory=dict)

    def __len__(self) -> int:
        return len(self.at)

    def fit(self, k: int) -> Optional[Jump]:
        """The k-th jump with its time and size; None: looked at closely it is none."""
        if k not in self._fits:
            self._fits[k] = _state(self, k) if self.state else _fit(self, k)
        return self._fits[k]


# ------------------------------------------------------------------ finding
def _parts(n: int, each: int = 512) -> List[slice]:
    """Blocks spread evenly over n samples, SCALE_POINTS in all."""
    if n <= SCALE_POINTS:
        return [slice(0, n)]
    return [slice(int(s), int(s) + each) for s in np.linspace(0, n - each, SCALE_POINTS // each).astype(int)]


def _usual(ds: List[np.ndarray]) -> float:
    """The usual size of these differences (as a standard deviation), which the rare large ones do not move."""
    v = np.abs(np.concatenate(ds))
    if not len(v):
        return 0.0
    s = float(np.median(v)) * 1.4826
    v = v[v <= 4 * s]                                                     # (a signal that is switched every second: its switching is not its noise)
    return float(np.median(v)) * 1.4826


# the differences that are looked at: of a run of samples v, the mean of the m after a moment less that of the m before it; and a sample less its two neighbours
def _by1(v: np.ndarray) -> np.ndarray:
    return v[1:] - v[:-1]


def _by2(v: np.ndarray) -> np.ndarray:
    p = v[:-1] + v[1:]
    return (p[2:] - p[:-2]) * .5


def _by4(v: np.ndarray) -> np.ndarray:
    p = v[:-1] + v[1:]
    q = p[:-2] + p[2:]
    return (q[4:] - q[:-4]) * .25


def _alone(v: np.ndarray) -> np.ndarray:
    return v[1:-1] - .5 * (v[:-2] + v[2:])


CUT = {_by1: 1, _by2: 3, _by4: 7, _alone: 2}                              # how many samples each is shorter by
CHUNK = 1 << 15                                                           # samples worked on at once: they stay in the processor's own memory


def _over(v: np.ndarray, how, limit: float) -> Tuple[np.ndarray, np.ndarray]:
    """Where a difference is over the limit, and it: every sample is looked at, a piece at a time."""
    at, d_at = [], []
    for c in range(0, max(1, len(v) - CUT[how]), CHUNK):
        d = how(v[c:c + CHUNK + CUT[how]])
        if len(d) and (d.max() > limit or d.min() < -limit):
            hit = np.flatnonzero(np.abs(d) > limit)
            at.append(hit + c)
            d_at.append(d[hit])
    return (np.concatenate(at), np.concatenate(d_at)) if at else (np.zeros(0, int), np.zeros(0))


def turn_of(y: np.ndarray, turn: Optional[float] = None, other_unit: bool = False) -> Optional[float]:
    """360 or 2 pi when these are an angle's values that pass from one end of a turn to the other: they stay inside one turn, leap by all of it, and
    were moving when they did (0, 0, 0 -> 360, 360, 360 is a command, unless its unit says angle)."""
    if other_unit or len(y) < 4:
        return None
    lo, hi = float(y.min()), float(y.max())
    for p in ((turn,) if turn else (360.0, 2 * np.pi)):
        if not .8 * p < hi - lo <= 1.02 * p or not (lo >= -.01 * p and hi <= 1.01 * p or lo >= -.51 * p and hi <= .51 * p):
            continue
        d = np.abs(np.diff(y))
        leap = np.flatnonzero(d > .8 * p)
        # (noise that happens to be as wide as a turn is no angle: it leaps all the time, and from anywhere)
        if len(leap) and float(np.median(np.concatenate([d[q] for q in _parts(len(d))]))) < .05 * p and (turn or all(np.ptp(y[max(0, i - 3):i + 1]) > 0 or np.ptp(y[i + 1:i + 5]) > 0 for i in leap[:20])):
            return float(p)
    return None


def find(t, y, state: bool = False, widest: float = 1.0, turn: Optional[float] = None, other_unit: bool = False) -> Jumps:
    t, y = np.asarray(t, dtype=np.float64), np.asarray(y)
    tiny = 3e-7 if y.dtype == np.float32 else 1e-11
    y = y.astype(np.float64, copy=False)
    if not np.isfinite(y.sum()):                                          # (one that is not makes the sum so)
        ok = np.isfinite(y)
        t, y = t[ok], y[ok]
    n = len(y)
    steps = np.concatenate([np.diff(t[s]) for s in _parts(n)]) if n > 1 else np.zeros(0)
    steps = steps[steps > 0]
    out = Jumps(t, y, float(np.median(steps)) if len(steps) else 0.0, state=state, widest=widest)
    if n < 2:
        return out
    top, low = float(y.max()), float(y.min())
    out.flat = top == low
    if out.flat:
        return out
    if state:
        at = np.flatnonzero(y[1:] != y[:-1]) + 1
        out.on_change = n >= 3 and len(at) >= .8 * (n - 1)
        out.first = out.last = out.peak = at
        out.up_for = np.zeros(len(at), int)
        out.at, out.up, out.rough = t[at], np.where(y[at] > y[at - 1], 1, -1), np.abs(y[at] - y[at - 1])
        out.win = np.ones(len(at), int)
        return out
    p = turn_of(y, turn, other_unit)
    if p:
        leaps = np.flatnonzero(np.abs(np.diff(y)) > .5 * p) + 1
        out.turned = t[leaps]
        y = out.y = np.unwrap(y, period=p)
    floor = tiny * max(abs(top), abs(low))
    _search(out, y, floor, widest)
    return out


def _search(out: Jumps, y: np.ndarray, floor: float, widest: float) -> None:
    n = len(y)
    taken = [np.zeros(0, int), np.zeros(0, int)]                          # first and last sample of what is found, with the window round it
    got: List[Tuple[np.ndarray, ...]] = []
    usual = lambda v, how, each=512: _usual([how(v[q]) for q in _parts(len(v), each)])                   # noqa: E731
    u1 = usual(y, _by1)
    out.noise = u1 / np.sqrt(2)
    least = 0.0
    if u1 <= floor:
        least = _flicker(y[1:] - y[:-1], floor)
        out.noise = least / np.sqrt(2)

    def look(v: np.ndarray, how, m: int, step: int, shift: int) -> None:
        """how(v)[i]: the difference over a window of m samples either side of the boundary before sample i * step + shift."""
        s = usual(v, how)
        if u1 > floor and s > floor:
            out.wander[m] = max(1.0, (s * s * m / 2) / (out.noise ** 2))
        hit, d = _over(v, how, K * max(s, least, floor))
        if not len(hit):
            return
        size, up = np.abs(d), np.where(d > 0, 1, -1)
        gap = max(1, (2 * m) // step)
        cut = np.flatnonzero((np.diff(hit) > gap) | (np.diff(up) != 0)) + 1
        starts, ends = np.r_[0, cut], np.r_[cut, len(hit)] - 1
        big = np.maximum.reduceat(size, starts)
        first, last = hit[starts] * step + shift, hit[ends] * step + shift
        near = np.flatnonzero(size == np.repeat(big, ends - starts + 1))
        peak = near[np.unique(np.searchsorted(starts, near, "right"), return_index=True)[1]]       # (the first of equal ones)
        a, b = first - m, last + m
        if len(taken[0]):
            k = np.searchsorted(taken[0], b, "right") - 1
            f = np.flatnonzero((k < 0) | (np.maximum.accumulate(taken[1])[np.maximum(k, 0)] < a))
        else:
            f = np.arange(len(a))
        if not len(f):
            return
        got.append((first[f], last[f], up[starts[f]], np.full(len(f), m), hit[peak[f]] * step + shift, big[f]))
        both = np.concatenate([taken[0], a[f]]), np.concatenate([taken[1], b[f]])
        order = np.argsort(both[0], kind="stable")
        taken[0], taken[1] = both[0][order], both[1][order]

    look(y, _by1, 1, 1, 1)
    if n >= 8:
        look(y, _by2, 2, 1, 2)
        _spikes(y, max(usual(y, _alone), least, floor), taken, got)
        if n >= 12:
            look(y, _by4, 4, 1, 4)
        level, step, m = y, 1, 8
        while out.dt > 0 and m * out.dt <= widest * 1.001:
            k = len(level) // 2
            if k < 32:
                break
            level = (level[0:2 * k:2] + level[1:2 * k:2]) * .5
            step *= 2
            look(level, _by4, m, step, 4 * step)
            m *= 2
    if not got:
        return
    first, last, up, win, peak, big = (np.concatenate(x) for x in zip(*got))
    order = np.argsort(peak, kind="stable")
    first, last, up, win, peak, big = (x[order] for x in (first, last, up, win, peak, big))
    # up and back at once is one thing, not two
    up_for = _back_at_once(y, peak, win, big)
    end_of = np.where(up_for > 0, 0, _back_at_once(y[::-1], n - peak, win, big))                 # (noise let only its end be seen)
    peak, up, up_for = peak - end_of, np.where(end_of > 0, -up, up), np.maximum(up_for, end_of)
    keep = np.ones(len(peak), bool)
    for q in np.flatnonzero(up_for):
        if keep[q]:
            keep[q + 1:q + 1 + int(np.searchsorted(peak[q + 1:q + 12], peak[q] + up_for[q], "right"))] = False
    # and one long rise, of which noise let two parts be seen, is one
    near = np.flatnonzero((up[1:] == up[:-1]) & (first[1:] - last[:-1] <= 2 * widest / max(out.dt, 1e-300)) & (up_for[1:] == 0) & (up_for[:-1] == 0) & keep[1:] & keep[:-1])
    for q in near[:2000]:
        if _one_rise(y, out, int(peak[q]), int(peak[q + 1]), int(max(win[q], win[q + 1])), int(peak[q - 1]) if q else 0, int(peak[q + 2]) if q + 2 < len(peak) else n):
            first[q + 1], keep[q] = first[q], False
            if big[q] > big[q + 1]:
                peak[q + 1], big[q + 1], win[q + 1] = peak[q], big[q], win[q]
    out.first, out.last, out.up, out.win, out.rough, out.peak, out.up_for = (x[keep] for x in (first, last, up, win, big, peak, up_for))
    # where the difference is largest: the step itself; a rise longer than its window begins at its first sample
    long = (out.last - out.first) > 2 * out.win
    out.at = out.t[np.where(long, out.first, out.peak)]


def _flicker(d1: np.ndarray, floor: float) -> float:
    """A signal that mostly stands still and otherwise flips by its last digit: that flip, as the usual difference; 0: it has none (each of its changes is one)."""
    at = np.flatnonzero(np.abs(d1) > floor)
    moved = np.abs(d1[at])
    if len(moved) < max(5, .02 * len(d1)):
        return 0.0
    mid = float(np.median(moved))
    if np.mean(moved <= 1.5 * mid) <= .7:
        return 0.0
    # beside a much larger move, or undone by the very next sample as often as not
    undone = np.mean((np.diff(at) == 1) & (d1[at[1:]] * d1[at[:-1]] < 0))
    return mid / 1.5 if float(moved.max()) > 4 * mid or undone > .3 else 0.0


def _spikes(y: np.ndarray, usual: float, taken: List[np.ndarray], got: List[Tuple[np.ndarray, ...]]) -> None:
    """One sample away from both beside it."""
    i, e = _over(y, _alone, K * usual)
    i = i + 1
    if not len(i):
        return
    a, b = y[i] - y[i - 1], y[i] - y[i + 1]
    ok = (np.sign(a) == np.sign(b)) & (np.minimum(np.abs(a), np.abs(b)) > .6 * np.maximum(np.abs(a), np.abs(b)))
    i, e = i[ok], e[ok]
    if len(i) and len(taken[0]):
        k = np.searchsorted(taken[0], i + 1, "right") - 1
        ok = (k < 0) | (np.maximum.accumulate(taken[1])[np.maximum(k, 0)] < i)
        i, e = i[ok], e[ok]
    if not len(i):
        return
    up = np.where(e > 0, 1, -1)
    got.append((i, i, up, np.zeros(len(i), int), i, np.abs(e)))           # (window 0: a spike of one sample)
    both = np.concatenate([taken[0], i - 1]), np.concatenate([taken[1], i + 1])
    order = np.argsort(both[0], kind="stable")
    taken[0], taken[1] = both[0][order], both[1][order]


# ------------------------------------------------------------------ the time of one
def _state(f: Jumps, k: int) -> Jump:
    i = int(f.first[k])
    t, y = f.t, f.y
    hi = float(t[i])
    lo = hi if f.on_change else float(t[i - 1])
    back = int(f.first[k + 1]) - i if k + 1 < len(f) and not f.on_change and y[f.first[k + 1]] == y[i - 1] else 0
    short = 0 < back <= SPIKE
    return Jump(hi, lo, hi, "spike" if short else "state", float(y[i] - y[i - 1]), float(y[i - 1]), float(y[i]), 0.0,
                "gap" if f.dt and hi - lo > 5 * f.dt else "sample", samples=back if short else 0, i=i, j=i + back if short else i)


def _returns(y: np.ndarray, i: int, j: int) -> Optional[Tuple[float, float]]:
    """(the level before, the top) when the samples i .. j - 1 stand away from a level that is the same before and after them"""
    a, b = y[max(0, i - 6):i], y[j:j + 6]
    if not len(a) or not len(b):
        return None
    was, top, now = float(np.median(a)), float(np.median(y[i:j])), float(np.median(b))
    return (was, top) if top != was and abs(now - was) <= .35 * abs(top - was) else None


def _one_rise(y: np.ndarray, f: Jumps, a: int, b: int, m: int, left: int, right: int) -> bool:
    """Whether what lies between two moves the same way goes on moving as fast as all round them, or stands: a landing between two steps."""
    c = (a + b) // 2
    w = _wide(y, f, c, max(m, (b - a) // 2), left, right)
    if c - w < 0 or c + w > len(y):
        return False
    speed = abs(float(y[c:c + w].mean() - y[c - w:c].mean())) / w
    half = (b - a) // 2
    if half < 2:
        return speed * (b - a) > 0 and w > 2 * m
    moved = (y[b - half:b].mean() - y[a:a + half].mean()) * (1 if y[c:c + w].mean() > y[c - w:c].mean() else -1)
    foreseen = speed * half
    return bool(w > m and (moved > .5 * foreseen or foreseen < 4 * f.noise * np.sqrt(2 / half)))


def _back_at_once(y: np.ndarray, peak: np.ndarray, win: np.ndarray, rough: np.ndarray) -> np.ndarray:
    """For how many samples each of these stood away before it was back at its level, when that is no more than SPIKE; 0: it stayed."""
    n = len(y)
    at = lambda i: y[np.clip(i, 0, n - 1)]                                 # noqa: E731
    was = np.median(at(peak[:, None] - np.arange(1, 7)), axis=1)
    high = at(peak) - was
    away = np.abs(at(peak[:, None] + np.arange(SPIKE + 1)) - was[:, None]) > .5 * np.abs(high)[:, None]
    long = np.where(away.all(1), 0, np.argmin(away, axis=1))
    now = np.median(at((peak + long)[:, None] + np.arange(6)), axis=1)
    return np.where((long > 0) & (peak + long < n) & (peak > 0) & (win <= 4) & (np.abs(now - was) <= .35 * np.abs(high)) & (np.abs(high) > .4 * rough), long, 0)


def _spike(f: Jumps, k: int) -> Optional[Jump]:
    t, i = f.t, int(f.peak[k])
    j = i + int(f.up_for[k])
    got = _returns(f.y, i, j) if j > i > 0 else None
    if got is None:
        return None
    lo, hi = float(t[i - 1]), float(t[i])
    return Jump(hi, lo, hi, "spike", got[1] - got[0], got[0], got[1], 0.0, "gap" if hi - lo > 5 * f.dt else "sample", samples=j - i, i=i, j=j)


def _grown(f: Jumps, k: int, left: int, right: int) -> int:
    return _wide(f.y, f, int(f.peak[k]), max(1, int(f.win[k])), left, right)


def _wide(y: np.ndarray, f: Jumps, c: int, m: int, left: int, right: int) -> int:
    """The window the whole rise at sample c fits in: the widest that still shows clearly more of it than one half as wide (noise lets a rise be seen at any part)."""
    if c - m < left or c + m > right:
        return m
    high = lambda w: abs(float(y[c:c + w].mean() - y[c - w:c].mean()))    # noqa: E731
    d, w, out = high(m), m, m
    while c - 2 * w >= left and c + 2 * w <= right and 2 * w * f.dt <= 2.1 * f.widest:
        e = high(2 * w)
        w *= 2
        if e > 1.12 * d + 2 * f.noise * np.sqrt(2 / w):
            out = w
        d = e
    return out


class _Lines:
    """Every line "level, rise from t1 to t2, level" through some samples, by least squares from running sums."""

    def __init__(self, t: np.ndarray, y: np.ndarray):
        self.t0 = float(t[0])
        self.t, self.mean = t - self.t0, float(y.mean())
        y = y - self.mean
        self.n, self.yy = len(t), float(y @ y)
        s = lambda v: np.concatenate([[0.0], np.cumsum(v)])                # noqa: E731
        self.T, self.TT, self.Y, self.TY = s(self.t), s(self.t * self.t), s(y), s(self.t * y)

    def errors(self, t1: np.ndarray, t2: np.ndarray):
        """(the squared error, the size, the level before) of each pair"""
        i, j = np.searchsorted(self.t, t1, "right"), np.searchsorted(self.t, t2, "left")
        j = np.maximum(i, j)
        w = np.maximum(t2 - t1, 1e-300)
        m, after = j - i, self.n - j
        sT, sTT, sY, sTY = (c[j] - c[i] for c in (self.T, self.TT, self.Y, self.TY))
        r = (sT - m * t1) / w + after
        rr = (sTT - 2 * t1 * sT + m * t1 * t1) / (w * w) + after
        ry = (sTY - t1 * sY) / w + (self.Y[-1] - self.Y[j])
        srr = rr - r * r / self.n
        with np.errstate(all="ignore"):
            size = np.where(srr > 1e-12, ry / srr, 0.0)                    # (the values have mean 0)
        return np.maximum(self.yy - size * ry, 0.0), size, self.mean - size * r / self.n


def _creeps(lines: _Lines, y: np.ndarray, lo: float, length: int, seen: float, size: float) -> float:
    """A rise that is no straight line begins softly: back from the start of the line, for as long as the signal still stands off its level."""
    i = int(np.searchsorted(lines.t, lo))
    b1 = max(1, i - length // 2)
    b0 = max(0, b1 - max(FEW, length))
    off = (y[:i] - np.median(y[b0:b1])) * np.sign(size)
    still = np.flatnonzero(off <= seen)
    return min(lo, float(lines.t[still[-1]])) if len(still) else min(lo, float(lines.t[0]))


def _fit(f: Jumps, k: int) -> Optional[Jump]:
    if f.up_for[k]:
        return _spike(f, k)
    t, y = f.t, f.y
    n = len(t)
    # between the jumps beside it: their own levels are not this one's
    left = int(f.last[k - 1]) if k and f.last[k - 1] < f.first[k] else 0
    right = int(f.first[k + 1]) if k + 1 < len(f) and f.first[k + 1] > f.last[k] else n
    m = _grown(f, k, left, right)
    g0, g1 = max(left, int(f.first[k]) - m - 1), min(right - 1, int(f.last[k]) + m)
    s0, s1 = max(left, g0 - max(6, 2 * m)), min(right, g1 + 1 + max(6, 2 * m))
    wander = min(float(m), max([v for w, v in f.wander.items() if w <= m], default=1.0))
    wander = wander if wander > 1.5 else 1.0
    best = None
    for _pass in range(5):
        if s1 - s0 < 2 or g1 <= g0:
            return None
        tt = t[s0:s1]
        lines = _Lines(tt, y[s0:s1])
        x = tt - lines.t0
        # steps: every boundary; rises: a grid of starts and ends
        js = np.arange(g0 + 1, g1 + 1) - s0
        e_step, *_ = lines.errors(x[js - 1], x[js])
        inside = x[g0 - s0:g1 + 1 - s0]
        fine = len(inside) <= GRID
        grid = inside if fine else np.linspace(inside[0], inside[-1], GRID)
        cell = 0.0 if fine else float(grid[1] - grid[0])
        p, q = np.triu_indices(len(grid), 1)
        t1, t2 = grid[p], grid[q]
        e_rise, size_of, _level = lines.errors(t1, t2)
        a, b = int(np.argmin(e_step)), int(np.argmin(e_rise))
        least = min(float(e_step[a]), float(e_rise[b]))
        left_over = least / max(1, s1 - s0 - 4)
        span = float(np.ptp(y[s0:s1]))
        own = max(f.noise ** 2, (1e-7 * span) ** 2, 1e-300)
        v = max(own, left_over)
        length = max(1, int(np.searchsorted(x, t2[b]) - np.searchsorted(x, t1[b])))
        # what the line leaves is no noise but its own course: samples beside each other say the same thing
        alike = max(1.0, length / 8) if left_over > 1.5 * own * wander else 1.0
        limit = SURE * v * max(alike, wander)
        ramp = float(e_step[a] - e_rise[b]) > 16 * v * max(1.0, wander) and length > 1
        ok_s, ok_r = e_step <= least + limit, e_rise <= least + limit
        lo = min(float(x[js[ok_s] - 1].min()) if ok_s.any() else np.inf, float(t1[ok_r].min()) - cell if ok_r.any() else np.inf)
        after = np.minimum(np.searchsorted(x, t1[ok_r], "right"), len(x) - 1)
        hi = max(float(x[js[ok_s]].max()) if ok_s.any() else -np.inf, float(x[after].max()) + cell if ok_r.any() else -np.inf)
        if alike > 1 and ok_s.any() | ok_r.any():
            lo = _creeps(lines, y[s0:s1], lo, length, 3.3 * f.noise + 1e-6 * span, float(size_of[b]))
        end = float(t2[b]) if ramp else float(x[js[a]])
        start = float(t1[b]) if ramp else float(x[js[a] - 1])
        best = (start, end, lo, hi, ramp)
        i_lo, i_hi = (int(np.searchsorted(x, v_, side)) + s0 for v_, side in ((lo, "left"), (hi, "right")))
        i_end = int(np.searchsorted(x, max(end, hi), "left")) + s0
        rise_n = max(1, i_end - i_lo)
        w = max(6, rise_n)
        new = (max(left, s0, i_lo - 1 - w), min(right, s1, i_end + 1 + w), max(g0, i_lo - 1, left), min(g1, max(i_end, i_hi) + 1, n - 1))
        if _pass == 4 or new == (s0, s1, g0, g1):
            break
        if new[1] - new[0] >= .9 * (s1 - s0) and fine:
            break
        s0, s1, g0, g1 = new
    assert best is not None
    start, end, lo, hi, ramp = best
    e, size, level = (float(v_[0]) for v_ in lines.errors(np.array([start]), np.array([end])))
    i = int(np.searchsorted(x, start, "right")) + s0 if ramp else int(np.searchsorted(x, end, "left")) + s0
    j = int(np.searchsorted(x, end, "left")) + s0
    if i <= s0 or i >= n or size == 0:
        return None
    before, after_ = y[s0:i], y[j:s1]
    # it stood still, to the last digit: the first sample that moved is known
    moved = np.flatnonzero(before != before[0])
    d = s0 + int(moved[0]) if len(moved) else i
    if d - s0 >= 3 and i - d <= max(3, j - i):
        d += int(np.argmax(y[d:d + 2] != before[0]))
        i, lo, hi = d, float(x[d - 1 - s0]), float(x[d - s0])
        start = max(min(start, hi), lo)
    spread = np.sqrt(e / max(1, s1 - s0 - 2))
    if len(after_) and spread > 0 and abs(size) < 5 * spread * np.sqrt(1 / max(1, len(before)) + 1 / len(after_)):
        return None
    if abs(size) < 1.5 * spread:
        return None
    lo, hi = lo + lines.t0, hi + lines.t0
    at = float(t[i]) if not ramp else min(max(start + lines.t0, lo), hi)
    own_step = float(t[i] - t[i - 1])
    why = "gap" if own_step > 5 * f.dt and hi - lo <= 2 * own_step else "sample" if hi - lo <= 2.5 * max(f.dt, own_step) else "noise"
    return Jump(at, lo, hi, "ramp" if ramp else "step", size, level, level + size, end + lines.t0 - at if ramp else 0.0, why, i=i, j=max(j, i))


def drift_before(f: Jumps, jump: Jump, k: int, most: float = 60.0) -> Optional[dict]:
    """A steady course that began before the jump and led up to it: {from (when it began), by (how far it went)}; None: it stood, or always moved so."""
    t, y = f.t, f.y
    left = int(f.last[k - 1]) + 1 if k > 0 else 0
    end = max(left, min(jump.i, int(np.searchsorted(t, jump.lo, "right"))))
    left = max(left, int(np.searchsorted(t, t[max(0, end - 1)] - most)))
    n = end - left
    if n < 3 * FEW:
        return None
    blocks = min(240, n // 2)
    edges = np.linspace(left, end, blocks + 1).astype(int)
    count = np.diff(edges)
    bt, by = np.add.reduceat(t[left:end], edges[:-1] - left) / count, np.add.reduceat(y[left:end], edges[:-1] - left) / count
    w = np.maximum(bt[None, :] - bt[1:-3, None], 0.0)                     # a bend at each block
    wm = w.mean(1, keepdims=True)
    sww = ((w - wm) ** 2).sum(1)
    swy = ((w - wm) * (by - by.mean())).sum(1)
    syy = float(((by - by.mean()) ** 2).sum())
    left_over = syy - swy ** 2 / sww
    b = int(np.argmin(left_over))
    slope = float(swy[b] / sww[b])
    by_ = slope * float(bt[-1] - bt[b + 1])
    spread = np.sqrt(max(0.0, float(left_over[b])) / max(1, blocks - 3))
    line = np.polyfit(bt - bt[0], by, 1)
    straight = float(((by - np.polyval(line, bt - bt[0])) ** 2).sum())
    if abs(by_) < max(6 * spread, .1 * abs(jump.size), 3 * f.noise / np.sqrt(max(1, n // blocks))) or straight < 2 * left_over[b]:
        return None
    return {"from": float(bt[b + 1]), "by": by_}
