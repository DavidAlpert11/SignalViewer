"""Every jump of one signal, and how well the time of each is known (docs/dev/briefs/WHY_HERE.md).

A jump: within `widest` seconds (or a few samples) the level moves further than this signal ordinarily moves in as long. At windows of 1, 2, 4 ...
samples up to `widest`, the mean after a moment less the mean before it is held against the usual size of that very difference in the whole
recording: a wave, a drift and a walk only do what they always do; a step, a ramp, a spike of one sample stand out. The finest window that shows a
jump keeps it. All the samples are looked at; only the usual size is read from a part of them.

`fit` then says when: the best line "level, rise, level" through the samples round it, and every start of the rise that the samples do not
rule out - so a coarse sample time, noise, a slow rise and a hole in the recording each widen the band [lo, hi] by what they really hide. A signal
that stood exactly still began in the sample that first moved (`_still`); a rise that is no line is asked of its first part alone (`_begins`).
Pure functions on arrays; nothing here knows a signal's name."""
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

K = 6.0                 # times the usual difference
SCALE_POINTS = 8192     # samples the usual difference is read from (blocks spread over the recording)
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
    fitted: bool = False        # it did not stand exactly still before: a little of it may have come within the sample before `lo`, unseen in the noise
    slow: bool = False          # it goes on and on, and within the seconds looked at it hardly leaves its noise: a climb that began, no jump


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

    @property
    def step(self) -> float:
        """Its sample time; 0: it is written only when it changes, so the time between two of its entries says nothing of how well one is known."""
        return 0.0 if self.on_change else self.dt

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
    # two or three whole numbers: an event log of a short recording, too short to be known as a state by its levels
    state = out.state = bool(state or n < 4 and np.all(np.mod(y, 1) == 0))
    at = np.flatnonzero(y[1:] != y[:-1]) + 1 if state else np.zeros(0, int)
    if len(at) >= 8 and np.mean((np.diff(at) == 1) & (y[at[1:]] == y[at[:-1]-1])) > .15:
        state = out.state = False                                         # whole numbers with a noise: what is undone at the next sample is no state
    if state:
        out.on_change = len(at) >= .8 * (n - 1)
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
    if not least and (u1 <= floor or _stands(y)):
        least = _while_moving(y, floor)
    out.noise = max(out.noise, least / np.sqrt(2))

    def look(v: np.ndarray, how, m: int, step: int, shift: int) -> None:
        """how(v)[i]: the difference over a window of m samples either side of the boundary before sample i * step + shift."""
        s = usual(v, how)
        if u1 > floor and s > floor:
            out.wander[m] = max(1.0, (s * s * m / 2) / (out.noise ** 2))
        hit, d = _over(v, how, K * max(s, least / np.sqrt(m), floor))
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
            free = (k < 0) | (np.maximum.accumulate(taken[1])[np.maximum(k, 0)] < a)
            # a long climb of which a finer window saw one end is that climb: the piece is part of it
            for q in np.flatnonzero(~free & (last - first > 8 * m))[:200]:
                inside = [(i, np.flatnonzero((g[0] <= b[q]) & (g[1] >= a[q]))) for i, g in enumerate(got)]
                speed = float(np.median(size[starts[q]:ends[q] + 1])) / m         # (and not a jump the climb ends in)
                if all((got[i][5][x] <= 2 * speed * np.maximum(got[i][3][x], 1) + 8 * out.noise * np.sqrt(2 / np.maximum(got[i][3][x], 1))).all() for i, x in inside) and all((got[i][2][x] == up[starts[q]]).all() and (got[i][1][x] - got[i][0][x] + 2 * got[i][3][x] < (last[q] - first[q]) / 3).all() for i, x in inside):
                    free[q] = True
                    for i, x in inside:
                        got[i] = tuple(np.delete(v, x) for v in got[i])
            f = np.flatnonzero(free)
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
    turn = np.concatenate([[0], np.flatnonzero(up[1:] != up[:-1]) + 1, [len(up)]])
    for q in near[:2000]:
        h = int(np.searchsorted(turn, q, "right"))                        # its neighbours the other way bound the climb; those the same way may be parts of it
        if _one_rise(y, out, int(peak[q]), int(peak[q + 1]), int(max(win[q], win[q + 1])), int(peak[turn[h - 1] - 1]) if turn[h - 1] else 0, int(peak[turn[h]]) if turn[h] < len(up) else n, ((big[q], win[q]), (big[q + 1], win[q + 1]))):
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


def _stands(y: np.ndarray) -> bool:
    """Exactly still for a good part of the time (read from blocks of it)."""
    same = [float(np.mean(y[q][1:] == y[q][:-1])) for q in _parts(len(y))]
    return float(np.mean(np.array(same) > .9)) > .02 if len(same) > 1 else same[0] > .05


def _while_moving(y: np.ndarray, floor: float) -> float:
    """A signal that stands exactly still most of the time and has a noise of its own when it runs (a pump's speed): that noise; 0: it moves smoothly, or seldom."""
    d = np.abs(y[1:] - y[:-1]) > floor
    on = np.flatnonzero(d[1:] & d[:-1]) + 1
    if len(on) < max(50, .02 * len(y)) or len(on) < .5 * np.count_nonzero(d):
        return 0.0
    e = np.abs(y[on] - .5 * (y[on - 1] + y[on + 1]))
    if digit_of(y[on[:200]]) > .3 * float(np.median(e)):
        return 0.0                                                        # (its last digit turning is no noise of its own)
    return float(np.median(e)) * 1.4826 / np.sqrt(.75)                    # (as the difference of two samples)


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


def _one_rise(y: np.ndarray, f: Jumps, a: int, b: int, m: int, left: int, right: int, parts) -> bool:
    """Whether what lies between two moves the same way goes on moving as fast as all round them, or stands: a landing between two steps."""
    c = (a + b) // 2
    w = _wide(y, f, c, max(m, (b - a) // 2), left, right)
    if c - w < 0 or c + w > len(y):
        return False
    speed = abs(float(y[c:c + w].mean() - y[c - w:c].mean())) / w
    digit = digit_of(y[a:b + 1])
    if any(high > 2 * speed * n + 8 * f.noise * np.sqrt(2 / max(1, n)) + 2.5 * digit for high, n in parts):
        return False                                                      # a step of its own, not the same climb
    half = (b - a) // 2
    if half < 2:
        return speed * (b - a) > 0 and w > 2 * m
    moved = (y[b - half:b].mean() - y[a:a + half].mean()) * (1 if y[c:c + w].mean() > y[c - w:c].mean() else -1)
    foreseen = speed * half
    return bool(w > m and (moved > .5 * foreseen or foreseen < max(4 * f.noise * np.sqrt(2 / half), 2 * digit)))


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
    # a signal that shakes more just here, or whose noise has such leaps of its own, did not leap
    a, b = max(0, i - 100), min(len(t), j + 100)
    near, high = np.abs(np.concatenate([np.diff(f.y[a:i]), np.diff(f.y[j:b])])), abs(got[1] - got[0])
    others = np.sort(f.rough[(f.up_for > 0) & (f.up_for <= 2)])
    usual = K * 1.4826 * float(np.median(near)) if len(near) >= 30 else 0.0
    # (one that stands three times clear of even that, and of its noise and its last digit, is no throw of a noise, however many there are: what is kicked at each command leaps at each)
    clear = high > 3 * max(usual, K * 1.4826 * max(f.noise, digit_of(f.y[a:b])))
    if high < usual / np.sqrt(j - i) or j - i <= 2 and len(others) > 5 and f.rough[k] < 1.5 * others[-4] and not (clear and len(near) >= 30) or _shakes(f, i, j, high):
        return None
    # (the sample it stands the highest at need not be its first: it may have been on its way)
    first = i
    while first > 1 and i - first < SPIKE and (f.y[first - 1] - got[0]) * (got[1] - got[0]) > max(.1 * high, NEED * f.noise) * high:
        first -= 1
    lo, hi, i = float(t[first - 1]), float(t[first]), first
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


STILL = 8                # samples of one value in a row: it stood still, and when it first moved is known to the sample
# how a rise may begin: at once, as a line, softly, or fast and then slower (a lag of its time, a third of it)
_soft = lambda u: u * u * (3 - 2 * u)                                      # noqa: E731
SHAPES = (lambda x, _s: (x > 0).astype(float), lambda x, _s: x, lambda x, _s: x * x, lambda x, _s: x ** 3, lambda x, s: 1 - np.exp(-x / s), lambda x, s: 1 - np.exp(-3 * x / s),
          *((lambda x, s, c=c: _soft(np.minimum(c * x / s, 1))) for c in (.3, .45, .7, 1, 1.6)))
COURSE = 12.0           # times the noise a steadier course must leave before another is believed
NEAR_BASE = 24          # samples before it that say what it did by itself
SURE_BEGIN = 16.0       # a beginning is ruled out when it fits worse by this
KEPT = 1.5              # bands so many times the narrowest have a say
PAIRS = ((1, 2), (2, 3))
SOFTEST = .33           # of the line through a rise: by so much a beginning as soft as a cube lies before it
LOUDER = 2.5            # times its usual noise: it shakes
SHAKEN = 24             # samples that show it
NEED = 4.5              # standard errors off its level: by now it surely has begun


def digit_of(y: np.ndarray) -> float:
    """The last digit these values are written to (1, 0.1, 0.01 ...); 0: they have no such step."""
    top = float(np.max(np.abs(y))) if len(y) else 0.0
    for q in (1.0, .1, .01, .001, 1e-4, 1e-5, 1e-6, 1e-7, 1e-8):
        if q < 1e-9 * top:
            break
        z = y / q
        if np.max(np.abs(z - np.round(z))) < 1e-4 + 1e-12 * top / q:
            return q
    return 0.0


PARTS = (.5, .25, .2, .125, .0625)


def least_step(y: np.ndarray) -> float:
    """The least step these values are written in: their last digit, or a half, a quarter ... of one, as a sensor's scale is often made; 0: none."""
    q = digit_of(y)
    for part in (p * d for d in (1.0, .1, .01) for p in PARTS) if 0 < q < .5 else ():
        if part > 1.01 * q and np.max(np.abs(y / part - np.round(y / part))) < 1e-4:
            return float(part)
    return q


def _rough(y: np.ndarray, else_: float = 0.0) -> float:
    """The noise of each of these samples beside its neighbours: a course, however fast, is none."""
    return float(np.median(np.abs(np.diff(y, 2)))) * 1.4826 / np.sqrt(6) if len(y) > FEW else else_


def _shakes(f: Jumps, i: int, j: int, high: float) -> bool:
    """A move that is lost in what goes on just beside it: a burst, in which the noise itself is many times what it is elsewhere. Which of its samples passed a line first says nothing.
    (But a level that stays moved is no shaking: `_stays`.)"""
    r = max(_rough(f.y[max(0, i - 24):i]), _rough(f.y[j:j + 24]))
    return r > LOUDER * f.noise and abs(high) < K * r


def _stays(f: Jumps, i: int, j: int, size: float) -> bool:
    """Whether the level stays moved: the mean of the samples after it is off that of those before by far more than their noise makes of a mean. No shaking does that."""
    y = f.y
    for m in (12, 24, 48):
        a, b = y[max(0, i - m):i], y[j:j + m]
        if min(len(a), len(b)) < m:
            break
        r, d = max(_rough(a), _rough(b)), float(b.mean() - a.mean()) * np.sign(size)
        if d > max(5 * r * np.sqrt(2 / m), .5 * abs(size)):
            return True
    return False


def burst(f: Jumps, a: float, b: float) -> Optional[dict]:
    """The stretch in which it shakes more than elsewhere, when [a, b] is in one: {from, to, times (how many times its usual noise, at the most)}; None: it does not."""
    near = 3 * f.widest + 200 * f.dt
    while True:
        i0, i1 = (int(np.searchsorted(f.t, x)) for x in (a - near, b + near))
        y = f.y[i0:i1]
        if f.state or not f.noise or len(y) < 2 * SHAKEN:
            return None
        d = np.diff(y)
        bend = np.lib.stride_tricks.sliding_window_view(np.abs(np.diff(d)), SHAKEN)[::SHAKEN // 4]
        loud = np.median(bend, axis=1) * 1.4826 / np.sqrt(6) / f.noise         # (the noise of SHAKEN samples beside their neighbours, every few samples)
        on = loud > LOUDER
        at = np.arange(len(on)) * (SHAKEN // 4) + SHAKEN // 2 + 1
        inside = np.flatnonzero(on & (f.t[i0 + at] >= a - SHAKEN // 2 * f.dt) & (f.t[i0 + at] <= b + SHAKEN // 2 * f.dt))
        if not len(inside):
            return None
        quiet = np.flatnonzero(~on)
        k, e = np.searchsorted(quiet, inside[0]), np.searchsorted(quiet, inside[-1])
        first, last = int(quiet[k - 1]) + 1 if k else 0, int(quiet[e]) - 1 if e < len(quiet) else len(on) - 1
        if (first or not i0) and (last < len(on) - 1 or i1 == len(f.t)):
            break
        near *= 4                                                          # (it goes on beyond what was looked at)
    i, j = int(at[first]), int(at[last])
    d = d[max(0, i - 1):j + 1]
    # (a course that bends moves from sample to sample too, but always on: what shakes turns back at most of them)
    if np.mean(d[1:] * d[:-1] < 0) < .5:
        return None
    return {"from": float(f.t[i0 + i]), "to": float(f.t[i0 + j]), "times": float(loud[first:last + 1].max())}


def _still(t: np.ndarray, y: np.ndarray, a: int, b: int, size: float, noise: float) -> Optional[Tuple[int, float, float]]:
    """(the first sample that moved, seconds before it that a last digit may hide, seconds after it by which it surely had: one digit may turn by itself) of a signal that stood exactly still before its rise, looked for in the samples a .. b."""
    v = y[a:b + 1]
    moved = np.flatnonzero(np.abs(v[1:] - v[:-1]) > 1e-7 * abs(size)) + 1    # (the dust of a computation, 1e-16, is no movement)
    if not len(moved):
        return None
    run = np.diff(np.concatenate([[0], moved]))
    ok = np.flatnonzero(run >= STILL)
    if not len(ok):
        return None
    d = int(moved[ok[-1]]) + a                                            # the last time it stood: from here on it never did again
    was = float(y[d - 1])
    q = digit_of(y[max(0, d - STILL):min(len(y), b + 2)])
    if q and noise > .2 * q:
        return None                                                       # a noise rounded away for a while: its last digit turns by itself
    if q and abs(y[d] - was) < 1.5 * q and abs(size) > 3 * q:
        # the first digit to turn: it may have been on its way as long before as it takes to the next one. And a climb of digits, each held for long, began at the first
        for k in range(len(ok) - 2, -1, -1):
            e = int(moved[ok[k]]) + a
            if (y[e] - y[e - 1]) * size <= 0 or abs(y[e] - y[e - 1]) >= 1.5 * q or abs(y[e] - y[d - 1]) > .5 * q:
                break
            d, was = e, float(y[e - 1])
        far = np.flatnonzero(np.abs(y[d:b + 2] - was) > 1.5 * q)
        hidden = float(t[min(len(t) - 1, d + int(far[0]))] - t[d]) if len(far) else float(t[min(len(t) - 1, b)] - t[d])
        # and a beginning that is soft stays under the first digit for longer than that: one by the fourth power for 1 / (10 ** .25 - 1) of what it then takes to ten of them
        ten = np.flatnonzero(np.abs(y[d:b + 2] - was) > 9.5 * q)
        before = 1.3 * float(t[min(len(t) - 1, d + int(ten[0]))] - t[d]) if len(ten) and abs(size) > 30 * q else 0.0
        return d, max(hidden, before), hidden if not len(far) or far[0] > 1 or abs(y[min(len(y) - 1, d + 1)] - was) > 20 * q else 0.0
    return d, 0.0, 0.0


def _course(x: np.ndarray, y: np.ndarray, s2: float) -> int:
    """What these samples do by themselves: 0 they stand, 1 a steady course, 2 - 3 one that bends (a signal still settling, a slow wave): the least that explains them."""
    left = []
    for q in range(4):
        if len(x) < 2 * (q + 2):
            break
        c = np.polynomial.polynomial.polyfit(x, y, q)
        left.append(float(np.sum((y - np.polynomial.polynomial.polyval(x, c)) ** 2)))
    out = 0
    for q in range(1, len(left)):
        if left[out] - left[q] > COURSE * (q - out) * max(s2, left[q] / max(1, len(x) - q - 1)):
            out = q
    return out


def _before(tt: np.ndarray, z: np.ndarray, nb: int, sd: float, fine: float, wander: float, strict: bool) -> Tuple[int, int, int, int]:
    """Of the nb samples before a rise: (the last of those its own course is read from, for how many samples back it is that course, its order, by which sample it has surely been left).
    fine: its own noise; sd: no less than what is too little of the move to be its beginning.
    strict: its course is only as long as it holds to its own noise."""
    # its own course, from the samples just before (not the very last, where it may be on its way already): as many as one course explains
    unit = max(float(tt[-1] - tt[0]), 1e-300)
    early = nb - min(nb // 3, max(NEAR_BASE // 2, (len(z) - nb) // 2))
    n = min(early, 4 * NEAR_BASE)
    hold = .1 * sd + fine if strict else sd
    while True:
        b = early - n
        xb = (tt[b:early] - tt[early - 1]) / unit
        q = _course(xb, z[b:early], fine * fine)                         # (however little it drifts beside the move: many samples of it are no noise)
        V = np.vander(xb, q + 1, increasing=True)
        G = np.linalg.pinv(V.T @ V)
        c = G @ (V.T @ z[b:early])
        left = float(np.mean((z[b:early] - V @ c) ** 2)) * n / max(1, n - q - 1)
        if n <= FEW or left <= hold * hold * (1 + 3 * np.sqrt(2 / n)):
            break
        n = max(FEW, n * 2 // 3)
    own = n + nb - early if q else len(z)                          # so many samples back it is that course
    # by when it has surely begun: the mean of its last m samples is off that course, by more than is known of it, and stays so
    xs = (tt - tt[early - 1]) / unit
    V = np.vander(xs, q + 1, increasing=True)
    off = z - V @ c
    unsure = np.einsum("ij,jk,ik->i", V, G, V)
    s_ = np.concatenate([[0.0], np.cumsum(off)])
    by, m = len(z) - 1, 1
    while m <= max(1, len(z) // 2):
        mean = (s_[m:] - s_[:-m]) / m
        low = np.flatnonzero(mean <= NEED * sd * np.sqrt(wander * (1 / m + unsure[m - 1:])))
        by = min(by, int(low[-1]) + m if len(low) else m - 1)              # the sample after the last time it was not
        m *= 2
    return early, own, q, by


def _tried(x: np.ndarray, span: float, Q: np.ndarray, v0: np.ndarray) -> np.ndarray:
    """The squared error of each shape from each start (x: the time since that start, a row each), its own course (Q) taken out."""
    total = float(v0 @ v0)
    err = np.empty((len(SHAPES) + len(PAIRS), len(x)))
    for h, (one, two) in enumerate(PAIRS):                            # a beginning that bends as it goes: two powers at once, the first of them its way
        g1, g2 = (x / span) ** one, (x / span) ** two
        g1, g2 = g1 - (g1 @ Q) @ Q.T, g2 - (g2 @ Q) @ Q.T
        s11, s12, s22, r1, r2 = (g1 * g1).sum(1), (g1 * g2).sum(1), (g2 * g2).sum(1), g1 @ v0, g2 @ v0
        det = s11 * s22 - s12 * s12
        with np.errstate(all="ignore"):
            c1, c2 = (s22 * r1 - s12 * r2) / det, (s11 * r2 - s12 * r1) / det
            err[len(SHAPES) + h] = np.where((det > 1e-9 * s11 * s22) & (c1 > 0), total - c1 * r1 - c2 * r2, np.inf)
    for h, shape in enumerate(SHAPES):
        w = shape(x, span)
        wm = w - (w @ Q) @ Q.T
        ww, wv = (wm * wm).sum(1), wm @ v0
        with np.errstate(all="ignore"):
            err[h] = np.where((ww > 1e-9 * (w * w).sum(1)) & (wv > 0), total - wv * wv / ww, np.inf)
    return err


def _begins_by(strict: bool, t: np.ndarray, y: np.ndarray, a: int, i0: int, i1: int, end: int, size: float, noise: float, wander: float) -> Optional[Tuple[float, float, float]]:
    """When a slow rise began, from the samples near its beginning alone: (the likeliest, surely not before, surely by then). Before it a level, a steady course or one that
    bends, whichever its samples show (`_course`); after it a step, a line or a bend (a start that is soft at first): every moment that one of the shapes fits about as well
    stays in the band. What follows is taken in only as far as one of them still fits. a: the first sample of its own; i0 .. i1: where the line through all of it says; end: where the rise does."""
    base = y[a:i0]
    if len(base) < FEW:
        return None
    sd = float(np.median(np.abs(np.diff(base)))) * 1.4826 / np.sqrt(2) if len(base) > 2 * FEW else noise
    digit = digit_of(y[a:end + 1])
    fine = max(.7 * noise, digit * .3, 1e-7 * abs(size)) if sd < .002 * abs(size) else sd
    sd = max(sd, .7 * noise, digit * .3, .002 * abs(size))                # (a thousandth of it is not its beginning)
    if digit > .3 * sd:                                                   # (whole numbers: half of their steps are 0, and the middle one of them is a whole number too)
        sd = max(sd, float(np.std(base)))
        fine = max(fine, digit * .3)
    tt = t[a:end + 1]
    z = (y[a:end + 1] - float(np.median(base))) * (1.0 if size > 0 else -1.0)
    unit = max(float(tt[-1] - tt[0]), 1e-300)
    early, own, q, by = _before(tt, z, len(base), sd, fine, wander, strict)
    bands: List[Tuple[float, float, float]] = []
    for q in range(q, 4):                                                 # (a course that its own first part did not show)
        n0, after = max(1, min(by, len(z) - 1)), 2
        while True:
            e, b = min(len(z), n0 + after), max(0, n0 - max(min(max(3 * after, NEAR_BASE), own), n0 - early + FEW))
            u, v, k = tt[b:e], z[b:e], 1
            if len(v) > 240:                                                  # as means of k samples each: where it began is then known to k of them
                k = len(v) // 120
                r = len(v) // k * k
                u, v = u[-r:].reshape(-1, k).mean(1), v[-r:].reshape(-1, k).mean(1)
            s2 = sd * sd / k * (wander if k > 1 else 1.0)
            tau = u[:-1] if len(u) < 90 else np.linspace(u[0], u[-2], 90)
            cell = float(tau[1] - tau[0]) if len(u) >= 90 else 0.0
            x = np.maximum(u[None, :] - tau[:, None], 0.0)
            span = max(float(u[-1] - tt[max(0, n0 - 1)]), float(u[1] - u[0]))
            Q = np.linalg.qr(np.vander((u - u[0]) / max(float(u[-1] - u[0]), 1e-300), q + 1, increasing=True))[0]
            v0 = v - Q @ (Q.T @ v)
            err = _tried(x, span, Q, v0)
            least, free = float(err.min()), max(1, len(v) - 3 - q)
            if not np.isfinite(least) or least > s2 * (free + 2 * np.sqrt(2 * free) + 3):
                if bands or e == len(z):
                    break
            elif float(v0 @ v0) <= least + SURE_BEGIN * max(s2, least / free) * wander:
                if e == len(z):                                           # (as well with no beginning at all: nothing of it is to be seen yet)
                    break
            else:
                each = err.min(0)
                which = np.flatnonzero(each <= least + SURE_BEGIN * max(s2, least / free) * wander)
                last = float(tau[which[-1]]) + cell
                hi = float(tt[min(len(tt) - 1, int(np.searchsorted(tt, last, "right")) + (k - 1))])
                if not q:                                                 # (by then it surely had: and not after that, whatever a line says)
                    hi = min(hi, float(tt[by]))
                lo = min(float(tau[which[0]]) - cell - (k - 1) * float(tt[1] - tt[0]), float(tt[max(0, int(np.searchsorted(tt, hi)) - 1)]))
                if which[0] == 0 and b == 0:
                    lo = float(tt[0])
                best = float(tau[int(np.argmin(each))])
                bands.append((min(max(best, lo), hi), lo, hi))
                if e == len(z):
                    break
            after = max(after + 1, after * 3 // 2)
        if bands:
            break
    if not bands:
        return None
    # the more samples, the narrower - and the more a wrong shape can lead astray: all that are about as narrow have a say
    wide = [h - lo for _b, lo, h in bands]
    best_ = int(np.argmin(wide))
    kept = [x for x, w in zip(bands, wide) if w <= KEPT * wide[best_]]
    return bands[best_][0], min(x[1] for x in kept), max(x[2] for x in kept)


def _kink(y: np.ndarray, a: int, b: int, size: float, noise: float) -> Optional[int]:
    """The first sample of a move that sets off at once, out of a course that was slow beside it: a signal that still settles, or creeps, and then is moved. None: it has no such."""
    d = np.diff(y[a:b + 1]) * (1.0 if size > 0 else -1.0)
    if len(d) < 6:
        return None
    top = float(d.max())
    if 50 * noise > top:
        return None                                                       # (a soft start of a few samples looks the same in a noise)
    for q in np.flatnonzero(d > .3 * top):
        before = np.abs(d[max(0, q - 5):q])
        if len(before) >= 4 and before.max() <= min(.1 * top + 3 * noise, d[q] / 3):
            return a + int(q) + 1
        return None
    return None


def _begins(t: np.ndarray, *about) -> Optional[Tuple[float, float, float]]:
    """The same with its own course read over as long as it about holds, and only as long as it holds to its noise: how far back a course is believed is a choice, and where the
    two do not agree neither rules the other's moments out."""
    got = [x for x in (_begins_by(strict, t, *about) for strict in (True, False)) if x]
    return (got[0][0], min(x[1] for x in got), max(x[2] for x in got)) if got else None


FORMS = (lambda u: u, lambda u: u * u, lambda u: u ** 3, _soft)              # a whole rise, from 0 to 1: a line, two that begin softly, one that also ends so
SHOWN = (None, (5.0, 5), (7.0, 7), (5 / 9, 5), None, (5 / 81, 5))      # a power p of the time adds up to r by the (2p + 1) r, to the 1 / (2p + 1): of each form (factor, root)
SURE_FORM = 11.0        # a start is ruled out when its form fits worse by this; in a noise over HIDES by the next, for there its soft foot is not asked for
SURE_LOUD = 8.0
LIKE = .07              # of a rise: so much its form may be off by, and in seconds no more than a quarter of the shortest time looked back
LIKE_MOST = .25
HIDES = .035            # noise over this share of the rise hides its soft foot: that much of it is not asked for


def _forms(t: np.ndarray, y: np.ndarray, start: float, end: float, size: float, own: float, wander: float) -> Optional[Tuple[float, float, float]]:
    """When a rise began, asked of the whole of it: every start, with every end, of each of these forms that the samples do not rule out. (the likeliest, surely not
    before, surely by then); None: none of them is what it did, to its noise."""
    n, k = len(t), max(1, len(t) // 120)
    x, v = t, y
    if k > 1:                                                             # as means of k samples each
        r = n // k * k
        x, v = t[n - r:].reshape(-1, k).mean(1), y[n - r:].reshape(-1, k).mean(1)
    step, line = float(np.median(np.diff(x))), end - start
    s2 = own / k * (wander if k > 1 else 1.0)
    a = np.linspace(max(float(x[0]), start - 1.3 * line - step), min(float(x[-2]), start + .7 * line + step), 48)
    b = np.linspace(max(float(x[1]), start + .2 * line), min(float(x[-1]), end + .9 * line + 2 * step), 32)
    A, B = (z.ravel() for z in np.meshgrid(a, b, indexing="ij"))
    ok = B - A > .25 * step
    A, B = A[ok], B[ok]
    u = np.clip((x[None, :] - A[:, None]) / (B - A)[:, None], 0, 1)
    v0 = v - v.mean()
    total = float(v0 @ v0)
    err = np.empty((len(FORMS) + 2, len(A)))
    on = np.maximum(x[None, :] - A[:, None], 0) / (B - A)[:, None]
    for h in range(len(FORMS) + 2):
        w = FORMS[h](u) if h < len(FORMS) else 1 - np.exp(-3 * on) if h == len(FORMS) else 1 - np.exp(-3 * on) * (np.cos(3 * on) + np.sin(3 * on))
        ww, wv = (w * w).sum(1) - w.sum(1) ** 2 / len(x), w @ v0
        with np.errstate(all="ignore"):
            err[h] = np.where(ww > 1e-9, total - wv * wv / ww, np.inf)
    least, free = float(err.min()), max(1, len(x) - 5)
    if not np.isfinite(least) or least > s2 * (free + 3 * np.sqrt(2 * free) + 3):
        return None
    each, unit = err.min(0), max(s2, least / free) * wander
    loud = own > (HIDES * size) ** 2
    ok = err <= least + (SURE_LOUD if loud else SURE_FORM) * unit
    # of a soft start in a noise that large only what stands out of it is asked for: from where all its samples so far begin to say as much as one noise does
    hid = .35 * max(0.0, own / max(size * size, 1e-300) - HIDES ** 2)
    shown = [0.0 if c is None else np.minimum((c[0] * hid * (float(np.median(np.diff(t))) / (B - A))) ** (1 / c[1]), .6) for c in SHOWN]
    may = np.concatenate([(A + (B - A) * shown[h])[ok[h]] for h in range(len(SHOWN))])
    cell = float(a[1] - a[0]) / 2
    lo, hi = float(may.min()) - cell, float(may.max()) + cell
    hi = float(t[min(n - 1, int(np.searchsorted(t, hi, "right")) + k - 1)])
    best = float(A[int(np.argmin(each))])
    return min(max(best, lo), hi), lo, hi


def _widened(f: Jumps, lo: float, hi: float, line: float, size: float, asked: bool) -> Tuple[float, float]:
    """The band of a rise's beginning, by what its samples themselves forbid: it cannot have begun by a sample that is still what those before it were; and a soft
    beginning is not seen sooner than it takes to rise by two noises."""
    t, y, n, few = f.t, f.y, len(f.t), STILL // 2
    h = int(np.searchsorted(t, hi))
    while few <= h < n - 1 and np.ptp(y[h - few:h + 1]) == 0:
        h += 1
    soft = min(2 * f.noise / abs(size), .1) * line if size and not asked else 0.0
    return lo - (soft if soft > .5 * f.dt else 0.0), max(hi, float(t[min(h, n - 1)]))


BETTER = 2.0            # a growth must fit better by so many of its noises than every rise with a beginning: in a few samples the two are told apart by the dice
UNSEEN = .0002          # of a growth: under this share of it nobody can say that it had not begun
FOURTH = 1 / (4 ** .25 - 1)     # a start by the fourth power was so many times as long ago at one unit as it then takes to four of them


def _crept(t: np.ndarray, y: np.ndarray, a: int, i: int, size: float, noise: float) -> Optional[float]:
    """A rise whose samples before sample i were on their way to it already, faster and faster: it has no moment at which it began, and could have begun as far back as
    it goes unseen - that moment. None: before it they stood, or held a steady course, or settled."""
    v = y[a:max(a, i + 1)] * (1.0 if size > 0 else -1.0)
    if len(v) < 4:
        return None
    unit = max(noise, .3 * digit_of(y[a:i + 1]), 1e-7 * abs(size))
    m = 1
    while len(v) >= 4 * m:
        # the means of m samples each, the last one at i
        k = len(v) // m
        s = v[len(v) - k * m:].reshape(k, m).mean(1)
        g, hair = np.diff(s), 4 * unit * np.sqrt(2 / m)
        if len(g) >= 2 and g[-2] > hair and g[-1] - g[-2] > max(hair * np.sqrt(3), .15 * g[-2]):
            still = np.flatnonzero(g <= .625 * hair)
            first = int(still[-1]) + 1 if len(still) else 0                # the last of these means that was not on its way
            if k - 1 - first >= 3:
                up, u = s[first:] - s[first], hair
                t_ = t[a + len(v) - k * m:i + 1].reshape(k, m).mean(1)[first:]
                one, four = (int(np.argmax(up > x * u)) for x in (1, 4))
                back = FOURTH * float(t_[four] - t_[one]) if up[-1] > 4 * u else 0.0
                return float(min(t_[0], t_[one] - back))
        m *= 2
    return None


def _turned(t: np.ndarray, y: np.ndarray, left: int, i: int, size: float, noise: float) -> Optional[float]:
    """A rise that follows upon a fall, with no stand between them: it began where the fall ended, as early as the noise lets that be. None: it fell not, or stood in between."""
    v = y[left:max(left, i + 1)] * (1.0 if size > 0 else -1.0)
    m = 3 if noise > 1e-7 * abs(size) else 1
    if len(v) < m + 2:
        return None
    s = np.convolve(v, np.ones(m) / m, "valid")
    e, hair = int(np.argmin(s)), 3 * noise / np.sqrt(m)
    falls = np.flatnonzero(s[:e] > s[e] + max(hair, 1e-7 * abs(size)))
    if not len(falls) or s[:e].max() - s[e] < 2 * hair or i - left - int(falls[-1]) > FEW + m:
        return None
    return float(t[left + int(falls[-1]) + 1])


def _grew(t: np.ndarray, y: np.ndarray, start: float, end: float, size: float, own: float, well: bool = False) -> Optional[float]:
    """The same asked of the rise itself, where noise hides what came before it: a growth (a logistic, whose beginning is an exponential) tells it better than any rise that
    has a beginning. The moment at which `UNSEEN` of it was behind. well: and it is a growth, to its noise."""
    n = int(np.searchsorted(t, start + .75 * (end - start), "right"))
    x, v = t[:n], y[:n] * (1.0 if size > 0 else -1.0)
    k = max(1, n // 120)
    if k > 1:
        r = n // k * k
        x, v = x[n - r:].reshape(-1, k).mean(1), v[n - r:].reshape(-1, k).mean(1)
    if len(x) < 8:
        return None
    line, v0 = max(end - start, float(x[1] - x[0])), v - v.mean()
    total = float(v0 @ v0)

    def best(w: np.ndarray) -> Tuple[float, int, np.ndarray]:
        ww, wv = (w * w).sum(1) - w.sum(1) ** 2 / len(x), w @ v0
        with np.errstate(all="ignore"):
            high = np.where((ww > 1e-12) & (wv > 0), wv / ww, 0.0)
        err = total - high * wv
        q = int(np.argmin(err))
        return float(err[q]), q, high
    a = np.linspace(start - 1.3 * line, start + .6 * line, 60)
    on = np.maximum(x[None, :] - a[:, None], 0) / line
    starts = min(best(on ** p)[0] for p in (1, 2, 3))
    A, R = (z.ravel() for z in np.meshgrid(a, line * np.linspace(.6, 3, 16), indexing="ij"))
    starts = min(starts, best(_soft(np.clip((x[None, :] - A[:, None]) / R[:, None], 0, 1)))[0])
    C, tau = (z.ravel() for z in np.meshgrid(np.linspace(start + .2 * line, end + line, 24), line * np.geomspace(.06, .8, 24), indexing="ij"))
    w = 1 / (1 + np.exp(np.clip(-(x[None, :] - C[:, None]) / tau[:, None], -500, 500)))
    grown, q, high = best(w)
    free = max(1, len(x) - 4)
    if starts - grown < BETTER * own / k or well and grown > own / k * (free + 3 * np.sqrt(2 * free) + 3):
        return None
    return float(C[q] - tau[q] * np.log(max(1.5, high[q] / (UNSEEN * abs(size)))))


@dataclass
class _Rise:
    """What is known of a rise before its beginning is asked for: its samples lie between `left` and `right`; x: the times of the window looked at, from sample s0 and from t0 on."""
    k: int
    left: int
    right: int
    before_it: int                       # its own course may be read from here on
    far: int
    s0: int
    t0: float
    x: np.ndarray
    j: int
    line: float                          # how long the line through it takes, and where that ends
    end: float
    size: float
    own: float                           # the variance of one sample
    wander: float
    rough: float                         # the noise of each sample beside its neighbours


def _asked(f: Jumps, r: _Rise, start: float, lo: float, hi: float, i: int):
    """(was it found, was it on its way before, when it began, surely not before, surely by then, its first sample): asked of the whole rise, else of its first samples."""
    t, y, n = f.t, f.y, len(f.t)
    left, right, before_it, far, s0, t0, x, j, line, end, size, own, wander, rough = r.left, r.right, r.before_it, r.far, r.s0, r.t0, r.x, r.j, r.line, r.end, r.size, r.own, r.wander, r.rough
    # of the whole rise, if it is one of the forms - with what came after it, or if that is no level, without -, else of its first samples
    own_, a_ = None, max(left, min(int(np.searchsorted(t, start - 2 * line + t0)), i - 8))
    stood = y[max(left, min(a_, i - NEAR_BASE)):max(left, int(np.searchsorted(t, start - .3 * line + t0)))]
    moving = _course(np.linspace(-1, 0, len(stood)), stood, own * wander) > 0
    for more in () if moving else (1.0, .3):
        b_ = min(right, max(int(np.searchsorted(t, end + more * line + t0)), j + round(8 * more)))
        own_ = own_ or _forms(t[a_:b_], y[a_:b_], start + t0, end + t0, size, own, wander)
    formed = own_ is not None
    # (what it did is like one of these forms, and no more: in a small noise that is what the band misses by)
    like = min(LIKE * line, LIKE_MOST) if formed and .001 * abs(size) < rough and own < (HIDES * size) ** 2 else 0.0
    own_ = own_ or _begins(t, y, max(before_it, i - far), max(left + 1, int(np.searchsorted(t, lo + t0))), i, min(j, n - 1), size, f.noise, wander)
    if not own_ and f.noise:
        # none of them could say: all there is is the line through it, and a soft beginning lies before where that begins by up to a third of it
        lo -= SOFTEST * line
    if own_:
        start, lo, hi = (v_ - t0 for v_ in own_)
        lo, hi = lo - like, hi + like
        # (told to the nearest sample; and one that is a hair before a sample is that sample)
        hi = max(hi - like, float(x[max(0, int(np.searchsorted(x, hi + .4 * f.dt, "right")) - 1)]))
        k_ = min(len(x) - 1, int(np.searchsorted(x, lo)))
        lo = float(x[k_]) if 0 < x[k_] - lo < .1 * f.dt else lo
        if not formed and .001 * abs(size) < rough:
            lo -= 2 * f.dt                                            # (its first samples are as good as hidden in any noise)
            if moving:
                # it was on its way before: that it left that course is sure only when a tenth of what it was to move is behind it
                q_ = int(np.searchsorted(x, lo, "right")) + s0
                far_ = np.flatnonzero(np.abs(y[q_:j + 1] - y[max(0, q_ - 1)]) > .1 * abs(size))
                hi = max(hi, float(t[q_ + int(far_[0])]) - t0) if len(far_) else hi
        start = min(float(x[min(len(x) - 1, int(np.searchsorted(x, start + .01 * f.dt, "right")))]), hi)        # (the first sample that has moved, as a step's)
        i = max(1, int(np.searchsorted(t, start + t0, "right")))
    return own_ is not None, moving, start, lo, hi, i


def _stood(t: np.ndarray, y: np.ndarray, near: int, early: float) -> float:
    """No growth goes on where a signal stands exactly still, whatever is fitted to it: the end of the last long stand before sample `near`, and what its last digit may hide of a soft
    beginning (as in `_still`); `early` when it has no such stand."""
    a = int(np.searchsorted(t, early))
    turns = np.flatnonzero(np.diff(y[a:near + 1])) + a + 1
    runs = np.diff(np.concatenate([[a], turns]))
    long = np.flatnonzero(runs >= 3 * STILL)
    if not len(long):
        return early
    e = int(turns[long[-1]])
    q = digit_of(y[max(0, e - STILL):min(len(y), near + STILL)])
    ten = np.flatnonzero(np.abs(y[e:] - y[e - 1]) > 9.5 * q)
    return float(t[e - 1]) - (1.3 * float(t[e + int(ten[0])] - t[e]) if len(ten) else 0.0)


def _unseen(f: Jumps, r: _Rise, i: int, start: float, lo: float, level: float) -> float:
    """What has no clear start could have begun as far back as it goes unseen: the earliest it may have been, `lo` if nothing says so."""
    t, y, j, end, k = f.t, f.y, r.j, r.end + r.t0, r.k
    near, a = int(np.searchsorted(t, lo, "right")) - 1, max(r.before_it, i - r.far)
    b = max(a, i - 4 * (j - i))
    fell = int(f.peak[k - 1]) if k and r.left and f.up[k - 1] != f.up[k] and not f.up_for[k - 1] else r.left
    got = [_crept(t, y, a, near, r.size, f.noise), _grew(t[b:r.right], y[b:r.right], start, end, r.size, r.own), _turned(t, y, fell, near, r.size, f.noise)]
    # (noise may have let it be seen in pieces: then all of them together are asked too)
    q = k
    while q and k - q < 6 and f.up[q - 1] == f.up[k] and not f.up_for[q - 1] and f.first[q] - f.last[q - 1] <= 4 * max(f.win[q], f.win[q - 1]):
        q -= 1
    if q < k:
        c = max(0, int(f.first[q] - f.win[q]))
        b = max(int(f.last[q - 1]) if q else 0, c - 4 * (j - c))
        got.append(_grew(t[b:r.right], y[b:r.right], float(t[c]), end, level + r.size - float(y[c]), r.own, True))
    early = min([lo, *(x for x in got if x is not None)])
    return min(lo, max(float(t[0]) - f.dt, early, _stood(t, y, near, early) if early < lo else early))


def _seen(f: Jumps, r: _Rise, asked: bool, moving: bool, level: float, start: float, lo: float, hi: float, i: int) -> Tuple[float, float, float, int]:
    """(when it began, surely not before, surely by then, its first sample) held against the samples themselves."""
    t, y, n = f.t, f.y, len(f.t)
    left, right, before_it, far, s0, t0, x, j, line, end, size, own, wander, rough = r.left, r.right, r.before_it, r.far, r.s0, r.t0, r.x, r.j, r.line, r.end, r.size, r.own, r.wander, r.rough
    lo, hi = (v_ - t0 for v_ in _widened(f, lo + t0, hi + t0, line, size, asked))
    if asked and not moving and .001 * abs(size) < rough and own < (HIDES * size) ** 2:
        # whatever a form says: by a sample that stands where those before it stood it has not surely begun, and by one far off them it surely has
        q_ = int(np.searchsorted(x, lo, "right"))
        at_ = x[q_:j + 2 - s0]
        off = (y[s0 + q_:s0 + q_ + len(at_)] - level) * np.sign(size)
        sure = np.flatnonzero(off > 8 * f.noise)
        if len(sure) and at_[sure[0]] < hi:
            hi = float(at_[sure[0]])
        while (h := int(np.searchsorted(at_, hi - .01 * f.dt))) < len(at_) - 1 and off[h] < 1.5 * f.noise:
            hi = float(at_[h + 1])
        # (and the likeliest is a sample that has left: of two as likely, not the one that still stands)
        moved = np.flatnonzero((off >= 1.5 * f.noise) & (at_ >= start - .01 * f.dt))
        start = min(hi, float(at_[moved[0]])) if len(moved) else start
    d = _kink(y, max(before_it, min(i, int(f.first[r.k])) - 8), min(j, n - 1), size, rough)
    if d and not lo - 1e-9 <= float(t[d]) - t0 <= hi + 1e-9:
        i, start = d, float(t[d]) - t0
        lo, hi = float(t[d - 1]) - t0, start
    elif not d:
        lo = min(lo, _unseen(f, r, i, start + t0, lo + t0, level) - t0)
    # with hardly anything of the recording before it, its level is not known, and so not when it left it either
    if left == 0 and int(np.searchsorted(t, lo + t0)) < max(FEW, (j - i) // 2):
        lo = min(lo, float(t[0]) - t0)
        lo -= f.dt if lo + t0 >= t[0] else 0.0
    return start, lo, hi, i


def _is_none(f: Jumps, i: int, j: int, size: float) -> bool:
    """Its last digit turned, or it is lost in what goes on beside it: no jump."""
    levels = np.unique(f.y[max(0, i - 2000):j + 2000])
    digit = least_step(levels) if 3 < len(levels) < 400 else digit_of(f.y[max(0, i - 50):j + 50])
    return bool(digit and abs(size) < 1.5 * digit and len(levels) > 3 or f.noise and _shakes(f, i, max(j, i), size) and not _stays(f, i, max(j, i), size))


def _fit(f: Jumps, k: int) -> Optional[Jump]:
    if f.up_for[k]:
        return _spike(f, k)
    t, y = f.t, f.y
    n = len(t)
    # between the jumps beside it: their own levels are not this one's
    left = int(f.last[k - 1]) if k and f.last[k - 1] < f.first[k] else 0
    if k and f.up_for[k - 1]:
        left = max(left, min(int(f.peak[k - 1] + f.up_for[k - 1]), int(f.first[k]) - 1))           # (what follows a leap is not the leap's own way back: that is told with it)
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
        e_rise, *_ = lines.errors(t1, t2)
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
        end = float(t2[b]) if ramp else float(x[js[a]])
        start = float(t1[b]) if ramp else float(x[js[a] - 1])
        best = (start, end, lo, hi, ramp)
        i_lo, i_hi = int(np.searchsorted(x, lo, "left")) + s0, int(np.searchsorted(x, hi, "right")) + s0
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
    far = max(50, 3 * m, 2 * (j - i))
    line, moving, own_ = end - start, False, None
    # (what it was still doing after the jump before is its own course too: a smooth one is seen moving up to this very jump)
    before_it = min(left, int(f.peak[k - 1]) + 1) if left and not f.up_for[k - 1] else left
    rough = _rough(y[max(before_it, i - far):i], f.noise)
    r = _Rise(k, left, right, before_it, far, s0, lines.t0, x, j, line, end, size, own, wander, rough)
    was = _still(t, y, max(left, s0 - far), max(i, min(j, n - 1)), size, f.noise)
    if was:
        i, hidden, later = was
        start = float(t[i]) - lines.t0
        lo, hi = float(t[i - 1]) - hidden - lines.t0, start + later
        before = y[max(left, i - STILL):i]
        level, size = float(y[i - 1]), level + size - float(y[i - 1])
    elif ramp and j - i >= 2 and not (left and i - left < FEW and f.up[k - 1] == f.up[k]):     # (the later part of one long climb has no beginning of its own to ask for)
        own_, moving, start, lo, hi, i = _asked(f, r, start, lo, hi, i)
    if ramp and not was:
        start, lo, hi, i = _seen(f, r, bool(own_), moving, level, start, lo, hi, i)
    spread = np.sqrt(e / max(1, s1 - s0 - 2))
    if len(after_) and spread > 0 and abs(size) < 5 * spread * np.sqrt(1 / max(1, len(before)) + 1 / len(after_)):
        return None
    if abs(size) < 1.5 * spread or _is_none(f, i, j, size):
        return None
    lo, hi = lo + lines.t0, hi + lines.t0
    at = min(max(float(t[i]), lo), hi) if not ramp else hi if hi - lo <= 1.5 * f.dt else min(max(start + lines.t0, lo), hi)
    own_step = float(t[i] - t[i - 1])
    why = "gap" if own_step > 5 * f.dt and hi - lo <= 2 * own_step else "sample" if hi - lo <= 2.5 * max(f.dt, own_step) else "noise"
    rise = end + lines.t0 - at if ramp else 0.0
    climb = float(np.polyfit(t[i:j + 1] - t[i], y[i:j + 1], 1)[0]) if ramp and line > 1.5 * f.widest and j - i > 2 else 0.0
    return Jump(at, lo, hi, "ramp" if ramp else "step", size, level, level + size, rise, why, i=i, j=max(j, i), fitted=not was,
                slow=bool(ramp and not was and line > 1.5 * f.widest and abs(climb) * f.widest < 4 * f.noise))


def drift_before(f: Jumps, jump: Jump, k: int, most: float = 60.0) -> Optional[dict]:
    """A steady course that began before the jump and led up to it: {from (when it began), by (how far it went)}; None: it stood, or always moved so."""
    t, y = f.t, f.y
    was = f.fit(k - 1) if k > 0 else None
    if was and was.kind == "ramp" and was.i < jump.i and was.j + max(3, .75 * (was.j - was.i)) >= jump.i and abs(jump.before - was.before) > .1 * abs(jump.size):
        return {"from": float(was.t), "by": float(jump.before - was.before)}              # the climb was seen by itself, and the jump ends it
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
