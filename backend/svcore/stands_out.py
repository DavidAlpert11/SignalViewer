"""What leaves a signal's own local movement and comes back - one finder for every length, from one sample to a fifth of the
recording. No names, no units, nothing about one recording.

The signal is predicted from both sides and what is left is judged against what is usually left of *this* signal. Which
prediction is the signal's own is read from it: the one that leaves least (white noise: long flat sides; a walk: the one
sample beside; a smooth line or a wave: a parabola). Two readings of the same kind:

  edge   a jump at one place: the sides fitted with one step between them. Two opposite jumps of a like size are an event
         of any length - it left and came back.
  box    a short stretch (up to 48 samples) against the sides around it: what one edge alone cannot see.

It is news only when it is rare, however often it came: a signal that is away a fifth of the time, at one beat, or gradually
and again is working so (a square wave, a chirp, a press). And only when it stands by itself: the overshoot of an answer to a
step, and what dies out after it, are part of that step. A level that changed and stayed is not this finder's
(svcore/worth_knowing.py). Measured: row 12 of docs/dev/ACCURACY.md."""
import math
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np

# (order of the polynomial, samples of each side)
EDGES = ((0, 1), (0, 4), (0, 16), (0, 32), (1, 2), (1, 6), (1, 16), (2, 3), (2, 8), (2, 16), (3, 4), (3, 16))
SIDES = ((1, 1), (1, 4), (1, 16), (1, 32), (3, 2), (3, 4), (3, 8), (3, 16))         # (even orders are the odd ones: the sides are alike)
BOXES = (1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48)
LONGEST = 0.2               # of the recording: more is how it was then, not an event
MANY = 16                   # the like of it more often than this: how the signal works
BRIEF = 8                   # samples: a glitch this short is news however often, up to BUSY
LEVELS = 4                  # lasting changes of level beside it
HELD = 0.02                 # of the recording: a level held this long, and gone to again for good, is one the machine works at
SURE = 1.5                  # of the bar: weaker than this, the like of it may be there and not be seen
TRIES = 8                   # of many alike, so many are asked whether they stand by themselves: one that does is enough
MOST = 400                  # events kept while they are judged
BESIDE = 0.35               # of its size: what moves this much beside it is what it is part of
BAR = 2.1                   # spreads over what noise alone reaches
BUSY = 0.01                 # of the samples: a signal that leaves its neighbours this far this often is moving, not failing
LIKE = 0.6                  # "the like of it": this much of its size
BLOCK = 1 << 17             # samples worked at once: the memory does not grow with the recording
SAMPLE = (20, 4_000)        # the stretches the choice of a prediction is made on, in a long recording
LEAST = 0.02                # of the signal's range: a smaller step is not seen on a plot


@lru_cache(maxsize=None)
def _edge(p: int, k: int) -> np.ndarray:
    """Weights over 2k samples whose sum is the step between the k on the left and the k on the right."""
    t = (np.arange(2 * k) - k + 0.5) / k
    x = np.c_[[t ** i for i in range(p + 1)] + [t > 0]].T.astype(float)
    return np.linalg.pinv(x)[-1]


@lru_cache(maxsize=None)
def _box(p: int, k: int, n: int) -> np.ndarray:
    """Weights over k + n + k samples: the mean of the middle n less what the sides say it should be."""
    t = (np.arange(2 * k + n) - (2 * k + n - 1) / 2) / (k + n / 2)
    x = np.c_[[t ** i for i in range(p + 1)]].T
    side = np.r_[np.arange(k), np.arange(k + n, 2 * k + n)]
    w = np.zeros(2 * k + n)
    w[k:k + n] = 1.0 / n
    w[side] = -x[k:k + n].mean(axis=0) @ np.linalg.pinv(x[side])
    return w


def _running(y: np.ndarray) -> np.ndarray:
    """The sum of everything before each place."""
    c = np.zeros(len(y) + 1)
    np.cumsum(y, out=c[1:])
    return c


@lru_cache(maxsize=None)
def _ahead(p: int, k: int, n: int) -> np.ndarray:
    """Weights over k samples that carry them on: the mean they say of the n that follow."""
    t = np.arange(k + n) / (k + n)
    x = np.c_[[t ** i for i in range(p + 1)]].T
    return x[k:].mean(axis=0) @ np.linalg.pinv(x[:k])


def _returns(y: np.ndarray, i: int, j: int, side: int, least: float, noise: Optional[float] = None) -> bool:
    """Is [i, j] away from each side by itself, the same way? A level that changed and stayed is away from one side only.
    `noise`: asked strictly, of what came or went gradually - the sides are the same level, or go on along one line."""
    n = j - i + 1
    k = max(8, side, n if noise is None else 2 * n)
    if noise is not None:                                    # the end of a slope that breaks off is as far from one side as it is long
        q = max(2, n // 4)
        a, b = y[max(0, i - q):i], y[j + 1:j + 1 + q]
        if not len(a) or not len(b) or abs(float(a.mean() - b.mean())) > 0.25 * least / 0.4 + 3 * noise * math.sqrt(2 / q):
            return False
    mean = float(y[i:j + 1].mean())
    ways = []
    for part in (y[max(0, i - k):i], y[j + 1:j + 1 + k][::-1]):
        if not len(part):
            return False
        ways.append([mean - float(_ahead(p, len(part), n) @ part) for p in range(2 if len(part) > 2 else 1)])
        if noise is not None and len(part) > 2:
            x = np.arange(len(part))
            off = part - np.polyval(np.polyfit(x, part, 1), x)
            if float(np.sqrt(np.mean(off ** 2))) > 2 * noise + 0.03 * abs(ways[-1][1]):
                ways[-1].pop()                               # (no line: nothing to go on along)
    # held level or going on along a line: whichever it is, it is read the same way on both sides
    # (and by not much less on one side: a glitch on top of a level that changed did not come back)
    share, slack = (0.55, 0.0) if noise is None else (0.85, 3 * noise)
    return any(a * b > 0 and min(abs(a), abs(b)) > max(least, share * max(abs(a), abs(b)) - slack) for a, b in zip(*ways))


_LEVEL: Dict[int, Tuple[np.ndarray, Optional[List[Tuple[int, int, float]]]]] = {}


def _level_parts(w: np.ndarray) -> Optional[List[Tuple[int, int, float]]]:
    """[(from, to, weight)] of weights that are level in a few stretches (flat sides, the usual choice on noise); None: they are not.
    Kept by the weights themselves, which `_edge` and `_box` make once - and with them: two requests at a time make the same weights twice, the
    second pair is let go, and other weights at its place in memory took its stretches (an error, or a wrong answer, while two screens asked)."""
    if id(w) not in _LEVEL:
        turns = np.flatnonzero(np.abs(np.diff(w)) > 1e-9 * np.abs(w).max()) + 1
        edges = np.r_[0, turns, len(w)].tolist()
        _LEVEL[id(w)] = w, [(a, b, float(w[a:b].mean())) for a, b in zip(edges[:-1], edges[1:])] if len(turns) <= 6 else None
    return _LEVEL[id(w)][1]


def _apply(y: np.ndarray, w: np.ndarray, sums: Optional[np.ndarray] = None) -> np.ndarray:
    """The weighted sum at every place the weights fit: len(y) - len(w) + 1 values. Level weights are taken from the running sum of
    `y` (`sums`, where it is there already): a long recording is mostly this."""
    level = _level_parts(w) if len(w) > 20 or len(y) > 50_000 else None
    if level is not None:
        c = _running(y) if sums is None else sums
        n = len(y) - len(w) + 1
        out = np.zeros(n)
        for a, b, v in level:
            out += (c[b:b + n] - c[a:a + n]) * v
        return out
    return np.correlate(y, w, "valid")                       # (a hundred weights at most)


def _middle(v: np.ndarray) -> float:
    """np.median of finite values, worked in place: most of this file's time is middles of ten thousand values, eighty a signal."""
    n = len(v)
    h = n // 2
    v.partition(h)
    return float(v[h]) if n % 2 else 0.5 * (float(v[:h].max()) + float(v[h]))


def _spread(v: np.ndarray) -> float:
    off = v - _middle(v.copy())
    return _middle(np.abs(off, out=off)) * 1.4826


def _quarter(u: np.ndarray) -> float:
    """np.quantile(u, 0.25)"""
    at = 0.25 * (len(u) - 1)
    k = int(at)
    u = np.partition(u, k)
    a = float(u[k])
    if at == k:
        return a
    b = float(u[k + 1:].min())
    return a + (b - a) * (at - k) if at - k < 0.5 else b - (b - a) * (1 - (at - k))


def _quarters(u: np.ndarray, k: int, step: int = 1) -> np.ndarray:
    """The lower quartile of every `k` values, of each `step`-th: as many as begin before the last half of one."""
    starts = range(0, max(1, len(u) - k // 2), k)
    whole = min(len(starts), len(u) // k)
    out = np.zeros(len(starts))
    if whole:
        rows = u[:whole * k].reshape(whole, k)[:, ::step]
        at = 0.25 * (rows.shape[1] - 1)
        j, g = int(at), at - int(at)
        rows = np.partition(rows, j, axis=1)
        a = rows[:, j]
        b = rows[:, j + 1:].min(axis=1) if g else a
        out[:whole] = a + (b - a) * g if g < 0.5 else b - (b - a) * (1 - g)
    for i, a_ in enumerate(starts[whole:]):
        out[whole + i] = _quarter(u[a_:a_ + k:step])
    return out


def _jumps(y: np.ndarray, moves: float) -> Optional[np.ndarray]:
    """How many sudden jumps there were before each place; None: there is none."""
    jump = np.abs(y[1:] - y[:-1]) > 6.0 * moves
    if not moves > 0 or not jump.any():
        return None
    c = np.zeros(len(jump) + 1, dtype=np.int32)
    np.cumsum(jump, out=c[1:])
    return c


def _untouched(c: Optional[np.ndarray], m: int) -> Optional[np.ndarray]:
    """The places whose `m` samples hold no sudden jump (`c`: _jumps): what an event leaves on its way in and out is not the noise
    around it. None: there is no such jump anywhere."""
    return None if c is None else c[m - 1:] == c[:len(c) - m + 1]


def _tails(v: np.ndarray, mid: float, spread: float) -> float:
    """How much farther than noise's this signal's own far values are (at least 1): what it takes to stand out of it."""
    if not spread > 0:
        return 1.0
    far = np.abs(v - mid)
    k = max(300, len(far) // 40)
    if len(far) >= 4 * k:                                    # a stretch that is noisier is judged by its own noise (`over`): it is no tail of the whole
        near = _quarters(far, k)
        more = near / max(float(np.median(near)), 1e-300)
        if more.max() > 1.5 and more.min() > 0:
            far = far / more[np.minimum(np.arange(len(far)) // k, len(more) - 1)]
            spread = float(np.median(far)) * 1.4826
    far = far[far < 6.0 * spread]                            # (events themselves are not its noise: what comes three times would hide itself)
    return max(1.0, float(np.quantile(far, 0.9)) / (1.645 * spread)) ** 5


class _Chosen:
    """A prediction: its weights, the middle of what they leave and its spread; its tails when they are asked for."""

    def __init__(self, w: np.ndarray, v: np.ndarray, mid: float, spread: float, left: Optional[np.ndarray]):
        self.w, self._v, self.mid, self.spread, self.left = w, v, mid, spread, left
        self._tails: Optional[float] = None

    @property
    def tails(self) -> float:
        if self._tails is None:
            self._tails = _tails(self._v, self.mid, self.spread)
        return self._tails


def _choose(parts: List[np.ndarray], sums: Sequence[Optional[np.ndarray]], jumps: List[Optional[np.ndarray]], kernels: List[np.ndarray], least: float, z_min: float, like: int = 0) -> Tuple[Optional[_Chosen], int]:
    """The weights that leave least over the sampled stretches (judged where nothing jumps, while that is a tenth of them), and which
    they are. None as well where no weights leave anything to speak of: `least`, and `z_min` of their spreads - where the
    stretches are the whole signal, which is most of an ordinary file, there is nothing to choose for. `like`: which were
    the best for the width before; asked first, the others are seldom worth a second look."""
    alone = len(parts) == 1
    rows = []
    for at, w in enumerate(kernels):
        long = [u for u in parts if len(u) >= len(w) + 16]
        if not long:
            continue
        got = [_apply(u, w, c) for u, c in zip(parts, sums) if len(u) >= len(w) + 16]
        v = got[0] if alone else np.concatenate(got)
        clean = [_untouched(c, len(w)) for u, c in zip(parts, jumps) if len(u) >= len(w) + 16]
        own = v
        if any(c is not None for c in clean):
            own = np.concatenate([g if c is None else g[c] for g, c in zip(got, clean)])
            own = own if len(own) >= max(50, 0.1 * len(v)) else v
        rows.append((at, w, v, own))
    if not rows or alone and all(_nothing(v, own, least, z_min) for _at, _w, v, own in rows):
        return None, like
    best: Optional[Tuple[float, int, np.ndarray, np.ndarray, float, np.ndarray]] = None
    for at, w, v, own in sorted(rows, key=lambda r: r[0] != like):
        if best is not None and _wider(own, best[0] / 1.4826 * (1 + 1e-12)):
            continue
        mid = _middle(own.copy())
        off = own - mid
        np.abs(off, out=off)
        # (fewer than half of them within the best's: its middle is farther)
        if best is not None and np.count_nonzero(off <= best[0] / 1.4826 * (1 + 1e-12)) < len(off) // 2:
            continue
        s = _middle(off) * 1.4826
        if best is None or s < best[0] or s == best[0] and at < best[1]:
            best = (s, at, w, own, mid, v)
    assert best is not None
    s, at, w, own, mid, v = best
    return _Chosen(w, own, mid, s, v if alone else None), at


def _nothing(v: np.ndarray, own: np.ndarray, least: float, z_min: float) -> bool:
    """Surely nothing in `v` is `least` from its middle and `z_min` of its spreads (`own`: what the spread is read from) - told by counting,
    a tenth of the time the middle and the spread themselves take."""
    top, low = float(v.max()), float(v.min())
    if top - low < least:
        return True
    e = 0.02 * (top - low) / z_min
    return _wider(own, (max(top, -low) + e) / z_min / 1.4826, e)


def _wider(v: np.ndarray, h: float, e: Optional[float] = None) -> bool:
    """Surely fewer than half of `v` are within `h` of its middle - by counting. The middle is within `e` of 0 when half are under it
    and half over -e; then those within h of the middle are within h + e of 0."""
    e, half = 0.05 * h if e is None else e, len(v) // 2
    if np.count_nonzero(np.abs(v) <= h + e) >= half:
        return False
    return bool(np.count_nonzero(v <= e) > half and np.count_nonzero(v >= -e) > half)


class _Left:
    """What one prediction leaves, over the whole signal, block by block: each value against the usual spread - the whole
    signal's, or that of the stretch around it where that is noisier."""

    def __init__(self, y: np.ndarray, holes: np.ndarray, chosen: _Chosen, least: float, moves: float, jumps: Optional[np.ndarray]):
        self.y, self.holes, self.moves, self.least, self.chosen = y, holes, moves, least, chosen
        self.w, self.mid, self.jumps = chosen.w, chosen.mid, jumps
        self.floor = max(chosen.spread, least / 50.0)

    def over(self, z_min: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """The places (of the first weight) where what is left is `least` and over `z_min` spreads: (places, left, spreads). The signal's tails are the caller's to judge by."""
        n, m = len(self.y), len(self.w)
        at, size, z = [], [], []
        for a in range(0, n - m + 1, BLOCK):
            v = (_apply(self.y[a:a + BLOCK + m - 1], self.w) if self.chosen.left is None or n - m + 1 > BLOCK else self.chosen.left) - self.mid
            if not len(v):
                break
            far = np.abs(v)
            if far.max() < max(self.least, z_min * self.floor):
                continue                                   # nothing here, whatever the noise around it is
            part = min(len(v), max(300, len(self.y) // 40))
            i = np.flatnonzero(far >= max(self.least, z_min * self.floor))
            # (what an event leaves on its way in and out is not the noise around it: where little else is left, it is)
            clean = _untouched(self.jumps if self.jumps is not None and n - m + 1 <= BLOCK else _jumps(self.y[a:a + BLOCK + m - 1], self.moves), m)
            count = len(range(0, max(1, len(v) - part // 2), part))
            at_ = np.minimum(i // part, count - 1)             # the stretch each of them is in, and whether that is noisier
            near = np.zeros(count + 2)
            for k in np.unique(np.clip(np.unique(at_)[:, None] + np.arange(-1, 2), 0, count - 1)).tolist():
                b = k * part
                u = far[b:b + part:part // 2000 + 1]
                if clean is not None:
                    own = u[clean[b:b + part:part // 2000 + 1]]
                    if len(own) >= max(20, 0.1 * len(u)):
                        u = own
                    elif np.mean(np.abs(np.diff(self.y[a + b:a + b + part + m])) > 6.0 * self.moves) < 0.05:
                        continue                           # a few jumps, and hardly a place far enough from them: nothing says it is noisier here
                near[k + 1] = _quarter(u) * 3.14
            # (the noisier of it and its neighbours: a change of phase falls between)
            r = far[i] / np.maximum(self.floor, np.maximum(near[at_], np.maximum(near[at_ + 1], near[at_ + 2])))
            on = r > z_min
            i, r = i[on], r[on]
            if len(i):
                p = i + a
                if len(self.holes):                        # across a time without samples nothing is predicted
                    q = np.searchsorted(self.holes, p, "right")
                    ok = (q >= len(self.holes)) | (self.holes[np.minimum(q, len(self.holes) - 1)] >= p + m)
                    p, i, r = p[ok], i[ok], r[ok]
                at.append(p)
                size.append(v[i])
                z.append(r)
        if not at:
            return np.zeros(0, int), np.zeros(0), np.zeros(0)
        return np.concatenate(at), np.concatenate(size), np.concatenate(z)


def _peaks(at: np.ndarray, z: np.ndarray, apart: int, most: int = 4000) -> np.ndarray:
    """Of places (in order) close together, the strongest: indices into `at`, the strongest first."""
    lo, hi = np.searchsorted(at, at - apart, "left").tolist(), np.searchsorted(at, at + apart, "right").tolist()
    gone = bytearray(len(at))
    out: List[int] = []
    for i in np.argsort(-z, kind="stable").tolist():
        if not gone[i]:
            gone[lo[i]:hi[i]] = b"\1" * (hi[i] - lo[i])
            out.append(i)
            if len(out) >= most:
                break
    return np.array(out, dtype=int)


def _both_ways(at: np.ndarray, v: np.ndarray, z: np.ndarray, half: int, most: int) -> np.ndarray:
    """The jumps up and the jumps down, each the strongest of its place, in time order: a glitch is one of each, side by side. The
    ripple a prediction leaves beside a jump, the other way and less than half of it, is none."""
    keep = np.concatenate([i[_peaks(at[i], z[i], half, most)] for i in (np.flatnonzero(v > 0), np.flatnonzero(v < 0))]).astype(int)
    keep = keep[np.argsort(at[keep], kind="stable")]
    p, u = at[keep], v[keep]
    ok = np.ones(len(keep), dtype=bool)
    for d in (1, 2):                                         # (two at most stand that near on each side)
        near = (p[d:] - p[:-d] <= half + 1) & (u[d:] * u[:-d] < 0)
        ok[d:] &= ~(near & (np.abs(u[d:]) < 0.5 * np.abs(u[:-d])))
        ok[:-d] &= ~(near & (np.abs(u[:-d]) < 0.5 * np.abs(u[d:])))
    return keep[ok]


def _corner(y: np.ndarray, i: int, j: int) -> bool:
    """Do two corners of straight lines explain the stretch around [i, j] as well as something that left and came back? A
    ramp that begins or ends is no event."""
    side = max(24, j - i + 1)
    a, b = max(0, i - side), min(len(y), j + 1 + side)
    u = y[a:b]
    n = len(u)
    if n > 600:
        return False
    x = (np.arange(n) - n / 2) / n
    base = np.c_[np.ones(n), x, x ** 2, x ** 3, (np.arange(n) >= i - a) & (np.arange(n) <= j - a)]
    box = float(np.sum((u - base @ np.linalg.lstsq(base, u, rcond=None)[0]) ** 2))
    knots = np.unique(np.linspace(2, n - 3, min(n - 4, 60)).astype(int))
    for k in (i - a, j - a + 1):                             # (the corners it could be are by its ends)
        knots = np.union1d(knots, np.clip(np.arange(k - 3, k + 4), 1, n - 2))
    best = np.inf
    two = np.c_[np.ones(n), x]
    hinge = np.maximum(0.0, x[:, None] - x[knots][None, :])
    # one corner, then the best second one beside it (a search of all pairs finds the same and takes a hundred times as long)
    for _ in range(3):
        q = np.linalg.qr(two)[0]
        r = u - q @ (q.T @ u)
        h = hinge - q @ (q.T @ hinge)
        size = np.sum(h * h, axis=0)
        gain = np.where(size > 1e-12, (h.T @ r) ** 2 / np.maximum(size, 1e-12), 0.0)
        k = int(np.argmax(gain))
        best = min(best, float(r @ r - gain[k])) if two.shape[1] == 3 else best
        two = np.c_[two[:, :2], two[:, 3:], hinge[:, k]] if two.shape[1] == 4 else np.c_[two, hinge[:, k]]
    return best <= box * (1 + 12.0 / (n - 5))              # (and by more than noise gives either)


def _beside(n: int, all_: int) -> int:
    """How many samples are beside an event of `n`: what moves there is part of the same thing."""
    return max(8, min(max(16, 4 * n), all_ // 50))


def _alone(y: np.ndarray, parts: List[np.ndarray], i: int, j: int, size: float, sharp: bool, others: List["Found"]) -> bool:
    """Is the signal at rest on both sides of [i, j], against the event itself? An overshoot, the swings that die out after a step and
    the first sample of a new level stand beside a move as large as their own: they are part of it, and no event. `others`:
    the like of it, each an event of its own (no part of what is beside it; a larger one is what this one is left of)."""
    n = j - i + 1
    r = 1 if sharp else max(1, n // 2)                       # over how many samples it came and went
    m = max(1, r // 2)                                       # (read off means of so many: the noise of a single sample is no move)
    w = _beside(n, len(y)) if sharp else max(8, 2 * n)

    def moved(u: np.ndarray) -> np.ndarray:
        c = _running(u)
        v = (c[m:] - c[:-m]) / m
        return v[r:] - v[:-r]
    usual = np.concatenate([moved(u) for u in parts if len(u) >= 2 * (r + m)] or [np.zeros(1)])
    # it moves as much in a like time all along (its own way in and out left out: at most four times its length)
    if np.count_nonzero(np.abs(usual) >= 0.5 * size) - min(1.0, sum(len(u) for u in parts) / len(y)) * 4 * n > 0.05 * len(usual):
        return False
    most = BESIDE * size + (math.sqrt(2 * math.log(w)) + 1.0) * _spread(usual)       # (what noise reaches in so many samples)
    for a, b in ((i - 1 - w - r - m, i - 1), (j + 2, j + 2 + w + r + m)):
        a, b = max(0, a), min(len(y), b)
        if b - a <= r + m:
            continue
        u = np.abs(moved(y[a:b]))
        out = np.zeros(b - a)
        for o in others:
            out[max(0, o[1] - 1 - a):max(0, o[2] + 2 - a)] = 1.0
        c = _running(out)
        u = u[(c[r + m:] - c[:-r - m])[:len(u)] == 0]
        if len(u) and float(u.max()) > most:
            return False
    return True


def _back(y: np.ndarray, parts: List[np.ndarray], i: int, j: int, size: float) -> bool:
    """Is the level after it the level before it - as near as this signal's own levels are, so far apart?"""
    n = j - i + 1
    m = max(2, min(n, 8))

    def apart(u: np.ndarray) -> np.ndarray:
        c = _running(u)
        v = (c[m:] - c[:-m]) / m
        return v[n + m:] - v[:-n - m]
    a, b = y[max(0, i - m):i], y[j + 1:j + 1 + m]
    if not len(a) or not len(b):
        return False
    usual = np.concatenate([apart(u) for u in parts if len(u) >= 2 * (n + m)] or [np.zeros(1)])
    return abs(float(b.mean() - a.mean()) - float(np.median(usual))) <= 0.15 * size + 4.5 * _spread(usual)


def _feet(y: np.ndarray, i: int, j: int, near: float) -> Tuple[int, int]:
    """[i, j] with its gradual way in and out: from where it left the level before it to where it is at the level after it - at most its
    own length away on each side, else where it was."""
    n = j - i + 1
    a, b = y[max(0, i - 3 * n):max(0, i - n // 2)], y[j + 1 + n // 2:j + 1 + 3 * n]
    if len(a):
        at = np.flatnonzero(np.abs(y[max(0, i - n):i] - np.median(a)) <= near)
        i = max(0, i - n) + int(at[-1]) + 1 if len(at) else i
    if len(b):
        at = np.flatnonzero(np.abs(y[j + 1:j + 1 + n] - np.median(b)) <= near)
        j = j + int(at[0]) if len(at) else j
    return i, j


def _away_all(y: np.ndarray, i: int, j: int, size: float, way: int) -> bool:
    """Is its middle away - not only its ends, the slopes of two others that it lies between?"""
    n = j - i + 1
    k = max(4, n // 4)
    return way * (float(np.median(y[i + n // 3:j + 1 - n // 3])) - float(np.median(np.r_[y[max(0, i - k):i], y[j + 1:j + 1 + k]]))) >= 0.5 * size


def _works_at(y: np.ndarray, q: "Found", lone_at: np.ndarray, lone: np.ndarray, noise: float) -> bool:
    """Does the signal go between the same two levels another time, and stay? Then they are two ways it works, and neither is an event."""
    near, m = max(0.03 * q[3], noise), 32                    # (the middle of 32 samples: a level near another is not the same one)
    mine = sorted((float(np.median(y[max(0, q[1] - m):q[1]])), float(np.median(y[q[1]:q[2] + 1]))))
    for at, v in zip(lone_at, lone):
        if abs(abs(v) - q[3]) <= near:
            sides = sorted((float(np.median(y[max(0, at - m):at])), float(np.median(y[at + 1:at + 1 + m])))) if 0 < at < len(y) - 1 else [np.inf, np.inf]
            if abs(sides[0] - mine[0]) <= near and abs(sides[1] - mine[1]) <= near:
                return True
    return False


def _elsewhere(y: np.ndarray, i: int, j: int, size: float, way: int) -> bool:
    """Does the signal rise so far, for about as long, at another time too? (What comes gradually is easily found once and missed
    the next time.)"""
    n = j - i + 1
    m = max(1, n // 4)
    v = np.add.reduceat(y, np.arange(0, len(y), m))[:len(y) // m] / m
    base = float(np.median(np.r_[y[max(0, i - 2 * n):i], y[j + 1:j + 1 + 2 * n]]))
    up = way * (v - base) >= LIKE * size
    up[max(0, (i - n) // m):(j + n) // m + 1] = False
    edge = np.flatnonzero(np.diff(np.r_[0, up.astype(np.int8), 0]))
    long = edge[1::2] - edge[::2]
    return bool(np.any((long >= max(1, n // m // 3)) & (long <= 3 * max(4, n // m))))


def _count(y: np.ndarray, length: int, size: float, way: int) -> int:
    """How many times it goes `size` away from both what was `length` samples before and what is as long after."""
    hits = [np.flatnonzero(way * (y[a + length:a + length + BLOCK][:max(0, len(y) - a - 2 * length)] - 0.5 * (y[a:a + BLOCK][:max(0, len(y) - a - 2 * length)] + y[a + 2 * length:a + 2 * length + BLOCK]))
                           >= LIKE * size) + a for a in range(0, len(y) - 2 * length, BLOCK)]
    at = np.concatenate(hits) if hits else np.zeros(0, int)
    return int(len(at) > 0) + int(np.count_nonzero(np.diff(at) > length))


def _even(starts: List[int]) -> bool:
    """Do they come at one beat?"""
    d = np.diff(np.sort(starts))
    return len(d) > 1 and float(np.std(d)) < 0.1 * float(np.mean(d))


Found = Tuple[float, int, int, float, int, int]             # spreads, first, last, size, how far its prediction looked, which way


def events(y: np.ndarray, holes: Optional[np.ndarray] = None) -> List[Dict[str, Any]]:
    """[{i, j (first and last sample of the event), z (in spreads of what is usually left), step (its size), way (1 up, -1 down), times (how
    many like it, itself with them), of (which of the things that came it is), sure (all of
    them were found), works (it goes between two levels it works at: no event; `times`: how often it changed)}], the strongest first. `y`: finite samples in time order; `holes`: the places a time without samples comes before."""
    y = np.asarray(y, dtype=np.float64)
    n = len(y)
    if n < 64:
        return []
    holes = np.zeros(0, int) if holes is None else np.asarray(holes, int)
    y = y - y[n // 2]
    least = LEAST * float(y.max() - y.min())
    if not least > 0:
        return []
    k, size = SAMPLE
    parts = [y] if n <= k * size else [y[a:a + size] for a in np.linspace(0, n - size, k).astype(int)]
    bar = math.sqrt(2 * math.log(n)) + BAR                    # noise alone, over every place and length, stays under it
    longest = int(LONGEST * n)
    moves = _spread(np.concatenate([np.diff(u) for u in parts]))
    noise = _spread(np.concatenate([u[1:-1] - 0.5 * (u[:-2] + u[2:]) for u in parts])) / math.sqrt(1.5)       # (of one sample; no slope is in it)
    step = min(moves, 2.2 * noise)                            # from one sample to the next, whatever slope it is on (a walk's is its own step)
    far = max(4, n // 40)                                     # a prediction from farther sees the event itself wherever it looks, in a short recording
    found: List[Found] = []
    # (a made signal has no noise: what is left of it is the sums' own rounding, and would be read as its spread)
    sums = [_running(u) if noise > 1e-9 * least else None for u in parts]
    jumped = [_jumps(u, moves) for u in parts]

    def pairs() -> Tuple[List[Found], np.ndarray, np.ndarray]:
        """Jumps, and two opposite ones of a like size as one event; also every jump by itself (where, how large)."""
        got: List[Found] = []
        chosen, _ = _choose(parts, sums, jumped, [_edge(p, s) for p, s in EDGES if 2 * s < n and s <= far], least, bar - 1.2)
        if chosen is None:
            return got, np.zeros(0, int), np.zeros(0)
        half = len(chosen.w) // 2
        at, v, z = _Left(y, holes, chosen, least, moves, jumped[0] if len(parts) == 1 else None).over(bar - 1.2)
        if not len(at):
            return got, np.zeros(0, int), np.zeros(0)
        at = at + half                                        # at[]: the first sample after the jump
        keep = _both_ways(at, v, z, half, len(at))
        jumps_at, jumps = at[keep], v[keep]                   # every jump, whatever this signal's tails
        z = z / chosen.tails
        big = z > bar - 1.2
        at, v, z = at[big], v[big], z[big]
        if not len(at):
            return got, jumps_at, jumps
        keep = _both_ways(at, v, z, half, 4000)
        at, v, z = at[keep], v[keep], z[keep]
        total = _running(v)
        like = 4.5 * max(chosen.spread, least / 50.0)             # two jumps of one event differ by their noise alone
        for i in range(len(at)):
            j = i + 1
            while j < len(at) and at[j] - at[i] <= longest:
                # back the same way: an opposite jump of a like size
                # (or back to the level it left, though the way in was not the way out: a transient on its way in)
                # (a level changed between them, and two of three jumps are alike: it did not come back)
                near = like + 0.06 * max(abs(v[i]), abs(v[j]))
                if v[j] * v[i] < 0 and (abs(v[i] + v[j]) <= near and abs(total[j + 1] - total[i]) <= 2 * near or
                                        abs(float(np.median(y[max(0, at[i] - 4):at[i]])) - float(np.median(y[at[j]:at[j] + 4]))) <= near):
                    got.append((float(z[i] + z[j]) / math.sqrt(2), int(at[i]), int(at[j]) - 1, float((abs(v[i]) + abs(v[j])) / 2), half, 1 if v[i] > 0 else -1))
                    break
                j += 1
                if j - i > 64:                                # (as many jumps between: it is how the signal works)
                    break
        return got, jumps_at, jumps

    sides = [0]                                               # (which sides were the best for the width before)

    def boxes(length: int) -> List[Found]:
        chosen, sides[0] = _choose(parts, sums, jumped, [_box(p, s, length) for p, s in SIDES if 2 * s + length < n and s <= far], least, bar, sides[0])
        if chosen is None:
            return []
        side = (len(chosen.w) - length) // 2
        at, v, z = _Left(y, holes, chosen, least, moves, jumped[0] if len(parts) == 1 else None).over(bar)
        if not len(at):
            return []
        z = z / chosen.tails
        big = z > bar
        at, v, z = at[big] + side, v[big], z[big]
        return [(float(z[i]), int(at[i]), int(at[i]) + length - 1, float(abs(v[i])), side, 1 if v[i] > 0 else -1) for i in _peaks(at, z, length, MOST)
                if _returns(y, int(at[i]), int(at[i]) + length - 1, side, 0.4 * abs(float(v[i])))]

    found, jumps_at, jumps = pairs()
    lengths = [x for x in BOXES if x <= longest]
    if n > 8 * BLOCK:                                        # a long recording: two lengths at once (numpy lets go of the lock)
        with ThreadPoolExecutor(2) as pool:
            got = list(pool.map(boxes, lengths))
    else:
        got = [boxes(x) for x in lengths]
    found += [q for some in got for q in some]

    def jump(at: int) -> float:
        """How far the sample goes from the one before it, over what the signal does there anyway."""
        u = y[max(0, at - 5):at + 5].tolist()
        d = [b - a for a, b in zip(u, u[1:])]
        if len(d) <= 2:
            return 0.0
        own = d.pop(at - 1 - max(0, at - 5))
        d.sort()
        h = len(d) // 2
        return own - (d[h] if len(d) % 2 else (d[h - 1] + d[h]) / 2)

    @lru_cache(maxsize=None)
    def sharp(q: Found) -> bool:                             # in and out from one sample to the next, by as much: no corner of a ramp
        i, j, least_ = q[1], q[2], max(0.6 * q[3], 4 * step)
        if i < 1 or j + 2 > n:
            return False
        a, b = jump(i), jump(j + 1)
        if abs(a) < least_ or abs(b) < least_ or abs(a + b) > 0.25 * q[3] + 5 * step:
            return False
        off = 0.2 * q[3] + 3.5 * noise                       # (and the sample beside it is where the signal was, not on the way)
        for at, side in ((i - 1, y[max(0, i - 6):i - 1]), (j + 2, y[j + 2:j + 7])):
            if len(side) and abs(float(y[i - 1 if at < i else j + 1] - np.median(side))) > off and abs(jump(at)) > 0.5 * off:
                return False
        return True

    @lru_cache(maxsize=None)
    def quick(q: Found) -> bool:
        """It came and went in a small part of the time it lasted, or stood at one level most of it: not a stroke, that is on its way
        up or down all along."""
        i, j, way, m = q[1], q[2], q[5], q[2] - q[1] + 1
        if m < 4:
            return False
        base = float(np.median(np.r_[y[max(0, i - 2 * m):max(0, i - m // 2)], y[j + 1 + m // 2:j + 1 + 2 * m]]))
        far = max(q[3], way * (float(np.median(y[i + m // 3:j + 1 - m // 3])) - base))       # (a prediction from the slopes beside a stroke says less)

        def by(r: int) -> float:
            """The farthest it goes in `r` samples on its way in, and on its way out: the lesser."""
            a, b = np.arange(max(0, i - r - 1), i + 1), np.arange(max(0, j - r), min(n, j + 2))
            return min(float(np.max(way * (y[np.minimum(a + r, n - 1)] - y[a]))), float(np.max(-way * (y[np.minimum(b + r, n - 1)] - y[b]))))
        if by(m // 4) >= 0.68 * far:
            return True
        k = m // 8
        return k > 0 and by(m // 3) >= 0.68 * far and min(way * (float(np.mean(y[c - k:c + k + 1])) - base) for c in (i + m // 4, j - m // 4)) >= 0.88 * far

    def ends(q: Found) -> Tuple[int, int]:
        """The samples it left at and came back after, where it did either from one sample to the next: a prediction over
        several samples places its ends only roughly."""
        i, j, way = q[1], q[2], q[5]
        k = max(3, (j - i) // 2)
        a, b = max(1, i - k), min(j, i + k) + 1
        into = way * np.diff(y[a - 1:b])
        if len(into) and into.max() >= 0.6 * q[3]:
            i = a + int(np.argmax(into))
        a, b = max(i, j - k), min(n - 2, j + k) + 1
        back = -way * np.diff(y[a:b + 1])
        if len(back) and back.max() >= 0.6 * q[3]:
            j = a + int(np.argmax(back))
        return i, j

    # a level gone to and left again and again: of two that touch and are alike, the way it left the level it began at is the event, and
    # the time between two events is none
    found = sorted((q for q in found if q[0] >= 0.7 * bar), key=lambda q: (-q[0], q[2] - q[1]))[:4 * MOST]
    if not found:
        return []
    if found[0][0] < bar:                                    # (the strongest is first: none of them can be news)
        return []
    found = [(q[0], *ends(q), *q[3:]) for q in found]
    each: List[Found] = []
    for q in found:                                          # (each once: a part of a long one is found too)
        if all(q[5] != o[5] or q[1] > o[2] or q[2] < o[1] for o in each):
            each.append(q)
    first, last = np.array([q[1] for q in each]), np.array([q[2] for q in each])
    way_, z_ = np.array([q[5] for q in each]), np.array([q[0] for q in each])

    def ghost(q: Found) -> bool:
        """What a prediction leaves inside a stronger event, or beside it, the other way: beside, it breaks off gradually."""
        more = (way_ != q[5]) & (0.9 * z_ > q[0])
        if np.any(more & (first <= q[1]) & (last >= q[2])):
            return True
        return bool(np.any(more & ((np.abs(first - q[2] - 1) <= 2) | (np.abs(last + 1 - q[1]) <= 2)))) and not (sharp(q) or quick(q))
    each = [q for q in each if not ghost(q)]
    each.sort(key=lambda q: q[1])
    size_, way_, first, last = (np.array([f(q) for q in each]) for f in (lambda q: q[3], lambda q: q[5], lambda q: q[1], lambda q: q[2]))

    def between(q: Found) -> bool:
        """Is it the time between two events? Those that touch each other, up and down by turns, are one chain: it leaves the level it
        began at and ends at it - and where it does not, what is away the shorter time is the event."""
        chain = [q]
        for right in (True, False):
            o = q
            while len(chain) < 2 * MANY:
                at = np.abs((first - o[2] - 1) if right else (last + 1 - o[1])) <= 2
                got = np.flatnonzero(at & (way_ != o[5]) & (size_ >= LIKE * o[3]) & (size_ * LIKE <= o[3]))
                if not len(got):
                    break
                o = each[int(got[0])]
                chain = [*chain, o] if right else [o, *chain]
        if len(chain) == 1:
            return False
        if chain[0][5] == chain[-1][5]:
            return bool(chain[0][5] != q[5])
        mine = sum(o[2] - o[1] + 1 for o in chain if o[5] == q[5])
        return 2 * mine > sum(o[2] - o[1] + 1 for o in chain)
    corner = lru_cache(maxsize=None)(lambda i, j: _corner(y, i, j))                  # (found at many widths, it is asked once)
    out: List[Found] = []
    for q in sorted(found, key=lambda q: (between(q), -q[0], q[2] - q[1])):
        cut = sharp(q)
        # (beside another, what is not cut out by itself may be what that one leaves of the prediction)
        if all(q[1] > o[2] + (1 if cut else max(4, o[4])) or q[2] < o[1] - (1 if cut else max(4, o[4])) for o in out) and (cut or not corner(q[1], q[2])):
            out.append(q)
        if len(out) >= MOST:
            break
    return _news(y, parts, out, sharp, quick, noise, bar, jumps_at, jumps)


def _news(y: np.ndarray, parts: List[np.ndarray], out: List[Found], sharp, quick, noise: float, bar: float, jumps_at: np.ndarray, jumps: np.ndarray) -> List[Dict[str, Any]]:
    """Of what left and came back, what is rare in this signal, and no part of a larger move beside it."""
    n = len(y)
    news: List[Tuple[Found, List[Found], int, bool]] = []
    settled: Set[Found] = set()                              # said with another, or how the signal works: not asked again
    failed: List[Found] = []
    for q in out:
        if q[0] < bar or q in settled:
            continue
        like = [o for o in out if o[3] >= LIKE * q[3] and o[0] >= 0.7 * bar]
        alike = [o for o in like if o[5] == q[5] and o[3] * LIKE <= q[3] and min(o[2] - o[1], q[2] - q[1]) + 2 >= 0.4 * max(o[2] - o[1], q[2] - q[1])]
        brief = q[2] - q[1] < BRIEF
        # (each time it came, by its jumps alone: one that is missed among the like of it would be a wrong count)
        size = np.abs(jumps) >= LIKE * q[3]
        size &= np.abs(jumps) * LIKE <= q[3]
        p, up = jumps_at[size], jumps[size] * q[5] > 0
        long = np.diff(p)[up[:-1] & ~up[1:]] if len(p) > 1 else np.zeros(0, int)
        long = long[(3 * long + 4 >= q[2] - q[1] + 1) & (long <= 3 * (q[2] - q[1] + 1) + 4)]
        alike += [o for o in out if o not in alike and o[5] == q[5] and o[0] >= 0.7 * bar and np.any(np.abs(p[:-1][up[:-1] & ~up[1:]] - o[1]) <= max(2, o[4] // 2))]      # (its own size read low)
        times = max(len(alike), len(long))
        if max(int(long.sum()), sum(o[2] - o[1] + 1 for o in like)) > LONGEST * n or max(times, len(like)) > (n * BUSY if brief else MANY) or len(alike) > MANY // 3 and _even([o[1] for o in alike]) and not brief:
            settled |= set(alike)
            continue                                         # it is how the signal works
        if sum(o in failed for o in alike) >= TRIES:
            continue
        failed.append(q)                                     # (until it is news)
        # what comes and goes gradually again and again is a stroke; and once, it is back at the level it left
        cut = sharp(q)
        i, j = (q[1], q[2]) if cut else _feet(y, q[1], q[2], 0.15 * q[3] + 3 * noise)
        if not _back(y, parts, i, j, q[3]) or not cut and (not quick(q) and (len(alike) > 1 or _elsewhere(y, i, j, q[3], q[5]))
                                                           or not _away_all(y, i, j, q[3], q[5]) or not _returns(y, i, j, 0, 0.4 * q[3], noise)):
            continue
        if not _alone(y, parts, i, j, q[3], cut, [o for o in alike if o is not q]):
            continue
        mask = np.zeros(n, dtype=bool)
        for o in like:
            mask[max(0, o[1] - 1):o[2] + 2] = True
        # jumps of its size that never came back: levels it goes between. One of them is a level like the others, unless it is brief
        lone = np.abs(jumps) >= LIKE * q[3]
        for o in like:
            lone &= (jumps_at < o[1] - o[4] - 2) | (jumps_at > o[2] + o[4] + 3)
        if int(lone.sum()) > (MANY if brief else LEVELS):
            continue
        w = _beside(q[2] - q[1] + 1, n)
        if cut and np.any(((jumps_at[lone] >= q[1] - w) & (jumps_at[lone] < q[1])) | ((jumps_at[lone] > q[2] + 1) & (jumps_at[lone] <= q[2] + 1 + w))):
            continue                                         # a level that changed for good right beside it: one thing with it
        for p in jumps_at[lone]:
            mask[max(0, p - 2):p + 2] = True
        # what each sample is off the two beside it: nothing on a smooth line or wave, everywhere on a busy signal
        count = 0
        for c in range(0, n - 2, BLOCK):
            u = y[c:c + BLOCK + 2]
            off = np.abs(u[1:-1] - 0.5 * (u[:-2] + u[2:])) >= max(0.5 * q[3], 5 * noise)
            count += int((off & ~mask[c + 1:c + 1 + len(off)]).sum())
        if count > BUSY * n:
            continue
        if len(out) >= MOST:                                 # more than are kept: counted over the whole signal
            times = max(times, _count(y, q[2] - q[1] + 1, q[3], q[5]))
        works = q[2] - q[1] + 1 >= HELD * n and _works_at(y, q, jumps_at[lone], jumps[lone], noise)
        news.append((q, alike, int(size.sum()) if works else times, works))
        settled |= set(alike)
    # one of them is news: the others are the same thing, whatever each would be by itself
    said: List[Dict[str, Any]] = []
    kept: Set[Tuple[int, int]] = set()
    for k, (q, alike, times, works) in enumerate(news):
        for o in [q, *alike]:
            if (o[1], o[2]) not in kept:
                kept.add((o[1], o[2]))
                said.append({"z": o[0], "i": o[1], "j": o[2], "step": o[3], "way": o[5], "times": times, "of": k, **({"works": True} if works else {})})
    # is that all of them? Not where one is weak, or something like them was left out for a reason of its own
    all_ = [e for e in said if "works" not in e]
    least_ = min((e["step"] for e in all_), default=0.0)
    left = any(o[0] >= 0.7 * bar and o[3] >= LIKE * least_ and (o[1], o[2]) not in kept and (sharp(o) or quick(o)) for o in out)
    sure = len(out) < MOST and not left and all(e["z"] >= SURE * bar and len(all_) >= e["times"] for e in all_)
    return sorted(({**e, "sure": sure} for e in said), key=lambda e: -e["z"])
