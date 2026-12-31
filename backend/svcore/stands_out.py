"""What leaves a signal's own local movement and comes back - one finder for every length, from one sample to a fifth of the
recording. No names, no units, nothing about one recording.

The signal is predicted from both sides and what is left is judged against what is usually left of *this* signal. Which
prediction is the signal's own is read from it: the one that leaves least (white noise: long flat sides; a walk: the one
sample beside; a smooth line or a wave: a parabola). Two readings of the same kind:

  edge   a jump at one place: the sides fitted with one step between them. Two opposite jumps of a like size are an event
         of any length - it left and came back.
  box    a short stretch (up to 48 samples) against the sides around it: what one edge alone cannot see.

It is news only when it is rare: a signal that does the like six times over is working so (a square wave, a chirp, a
vibration). A level that changed and stayed is not this finder's (svcore/worth_knowing.py)."""
import math
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy.signal import oaconvolve

# (order of the polynomial, samples of each side)
EDGES = ((0, 1), (0, 4), (0, 16), (0, 32), (1, 2), (1, 6), (1, 16), (2, 3), (2, 8), (2, 16), (3, 4), (3, 16))
SIDES = ((1, 1), (1, 4), (1, 16), (1, 32), (3, 2), (3, 4), (3, 8), (3, 16))         # (even orders are the odd ones: the sides are alike)
BOXES = (1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48)
LONGEST = 0.2               # of the recording: more is how it was then, not an event
MANY = 5                    # the like of it more often than this: how the signal works
BRIEF = 8                   # samples: a glitch this short is news a little more often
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


def _returns(y: np.ndarray, i: int, j: int, side: int, least: float) -> bool:
    """Is [i, j] away from each side by itself, the same way? A level that changed and stayed is away from one side only."""
    n = j - i + 1
    k = max(8, side, n)
    mean = float(y[i:j + 1].mean())
    ways = []
    for part in (y[max(0, i - k):i], y[j + 1:j + 1 + k][::-1]):
        if not len(part):
            return False
        ways.append([mean - float(_ahead(p, len(part), n) @ part) for p in range(2 if len(part) > 2 else 1)])
    # held level or going on along a line: whichever it is, it is read the same way on both sides
    # (and by not much less on one side: a glitch on top of a level that changed did not come back)
    return any(a * b > 0 and min(abs(a), abs(b)) > max(least, 0.55 * max(abs(a), abs(b))) for a, b in zip(*ways))


def _apply(y: np.ndarray, w: np.ndarray, run: Optional[np.ndarray] = None) -> np.ndarray:
    """The weighted sum at every place the weights fit: len(y) - len(w) + 1 values. Weights that are level in a few
    stretches (flat sides, the usual choice on noise) are taken from a running sum: a long recording is mostly this."""
    turns = np.flatnonzero(np.abs(np.diff(w)) > 1e-9 * np.abs(w).max()) + 1 if len(y) > 200_000 // 4 else None
    if turns is not None and len(turns) <= 6:
        c = _running(y) if run is None else run
        n, edges = len(y) - len(w) + 1, np.r_[0, turns, len(w)]
        out = np.zeros(n)
        for a, b in zip(edges[:-1], edges[1:]):
            out += (c[b:b + n] - c[a:a + n]) * w[a:b].mean()
        return out
    if len(w) <= 128 or len(y) * len(w) < 4_000_000:
        return np.correlate(y, w, "valid")
    return oaconvolve(y, w[::-1], "valid")


def _spread(v: np.ndarray) -> float:
    return float(np.median(np.abs(v - np.median(v)))) * 1.4826


def _tails(v: np.ndarray, mid: float, spread: float) -> float:
    """How much farther than noise's this signal's own far values are (at least 1): what it takes to stand out of it."""
    if not spread > 0:
        return 1.0
    return max(1.0, float(np.quantile(np.abs(v - mid), 0.9)) / (1.645 * spread)) ** 5


Chosen = Tuple[np.ndarray, float, float, float]             # weights, the middle of what they leave, its spread, its tails


def _choose(parts: List[np.ndarray], kernels: List[np.ndarray]) -> Optional[Chosen]:
    """The weights that leave least over the sampled stretches."""
    best: Optional[Chosen] = None
    for w in kernels:
        got = [_apply(s, w) for s in parts if len(s) >= len(w) + 16]
        if not got:
            continue
        v = np.concatenate(got)
        s = _spread(v)
        if best is None or s < best[2]:
            best = (w, float(np.median(v)), s, _tails(v, float(np.median(v)), s))
    return best


class _Left:
    """What one prediction leaves, over the whole signal, block by block: each value against the usual spread - the whole
    signal's, or that of the stretch around it where that is noisier."""

    def __init__(self, y: np.ndarray, holes: np.ndarray, chosen: Chosen, least: float, run: np.ndarray):
        self.y, self.holes, self.run = y, holes, run
        self.w, self.mid, self.sigma, self.tails = chosen
        self.floor = max(self.sigma, least / 50.0)

    def over(self, z_min: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """The places (of the first weight) where what is left is over `z_min` spreads: (places, left, spreads). The signal's tails are the caller's to judge by."""
        n, m = len(self.y), len(self.w)
        at, size, z = [], [], []
        for a in range(0, n - m + 1, BLOCK):
            v = _apply(self.y[a:a + BLOCK + m - 1], self.w, self.run[a:a + BLOCK + m]) - self.mid
            if not len(v):
                break
            sig = np.full(len(v), self.floor)
            part = min(len(v), max(300, len(self.y) // 40))
            near = [float(np.quantile(np.abs(v[b:b + part:part // 2000 + 1]), 0.25)) * 3.14 for b in range(0, max(1, len(v) - part // 2), part)]
            for k in range(len(near)):                     # (the noisier of it and its neighbours: a change of phase falls between)
                sig[k * part:(k + 1) * part if k + 1 < len(near) else len(v)] = max(self.floor, *near[max(0, k - 1):k + 2])
            r = np.abs(v) / sig
            i = np.flatnonzero(r > z_min)
            if len(i):
                p = i + a
                if len(self.holes):                        # across a time without samples nothing is predicted
                    q = np.searchsorted(self.holes, p, "right")
                    ok = (q >= len(self.holes)) | (self.holes[np.minimum(q, len(self.holes) - 1)] >= p + m)
                    p, i = p[ok], i[ok]
                at.append(p)
                size.append(v[i])
                z.append(r[i])
        if not at:
            return np.zeros(0, int), np.zeros(0), np.zeros(0)
        return np.concatenate(at), np.concatenate(size), np.concatenate(z)


def _peaks(at: np.ndarray, z: np.ndarray, apart: int, most: int = 4000) -> np.ndarray:
    """Of places close together, the strongest: indices into `at`, the strongest first."""
    order = np.argsort(-z, kind="stable")
    taken: Dict[int, List[int]] = {}
    out: List[int] = []
    step = max(1, apart)
    for i in order:
        p = int(at[i])
        c = p // step
        if any(abs(p - q) <= apart for d in (-1, 0, 1) for q in taken.get(c + d, ())):
            continue
        taken.setdefault(c, []).append(p)
        out.append(int(i))
        if len(out) >= most:
            break
    return np.array(out, dtype=int)


def _corner(y: np.ndarray, i: int, j: int) -> bool:
    """Do two corners of straight lines explain the stretch around [i, j] as well as something that left and came back? A
    ramp that begins or ends is no event."""
    side = max(16, j - i + 1)                              # (more reaches far past a short one at a low sample rate)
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


def events(y: np.ndarray, holes: Optional[np.ndarray] = None) -> List[Dict[str, Any]]:
    """[{i, j (first and last sample of the event), z (in spreads of what is usually left), step (its size)}], the strongest
    first. `y`: finite samples in time order; `holes`: the places a time without samples comes before."""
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
    run = _running(y)                                        # (once for the signal: every flat prediction reads it)
    found: List[Tuple[float, int, int, float, int]] = []     # (spreads, first, last, size, how far its prediction looked)
    jumps_at, jumps = np.zeros(0, int), np.zeros(0)

    chosen = _choose(parts, [_edge(p, s) for p, s in EDGES if 2 * s < n])
    if chosen is not None and chosen[2] >= 0:
        half = len(chosen[0]) // 2
        at, v, z = _Left(y, holes, chosen, least, run).over(bar - 1.2)
        big = np.abs(v) >= least
        at, v, z = at[big] + half, v[big], z[big]             # at[]: the first sample after the jump
        keep = _peaks(at, z, half, len(at))
        jumps_at, jumps = at[keep], v[keep]                   # every jump, whatever this signal's tails
        z = z / chosen[3]
        big = z > bar - 1.2
        at, v, z = at[big], v[big], z[big]
        if len(at):
            keep = _peaks(at, z, half)
            at, v, z = at[keep], v[keep], z[keep]
            order = np.argsort(at)
            at, v, z = at[order], v[order], z[order]
            like = 4.5 * max(chosen[2], least / 50.0)             # two jumps of one event differ by their noise alone
            for i in range(len(at)):
                j = i + 1
                while j < len(at) and at[j] - at[i] <= longest:
                    # back the same way: an opposite jump of a like size
                    # (or back to the level it left, though the way in was not the way out: a transient on its way in)
                    near = like + 0.06 * max(abs(v[i]), abs(v[j]))
                    if v[j] * v[i] < 0 and (abs(v[i] + v[j]) <= near or
                                            abs(float(np.median(y[max(0, at[i] - 4):at[i]])) - float(np.median(y[at[j]:at[j] + 4]))) <= near):
                        found.append((float(z[i] + z[j]) / math.sqrt(2), int(at[i]), int(at[j]) - 1, float((abs(v[i]) + abs(v[j])) / 2), half))
                    j += 1
                    if j - i > 64:                             # (as many jumps between: it is how the signal works)
                        break
    def boxes(length: int) -> List[Tuple[float, int, int, float, int]]:
        sides = [(p, s) for p, s in SIDES if 2 * s + length < n]
        chosen = _choose(parts, [_box(p, s, length) for p, s in sides])
        if chosen is None:
            return []
        side = (len(chosen[0]) - length) // 2
        at, v, z = _Left(y, holes, chosen, least, run).over(bar)
        z = z / chosen[3]
        big = (np.abs(v) >= least) & (z > bar)
        at, v, z = at[big] + side, v[big], z[big]
        return [(float(z[i]), int(at[i]), int(at[i]) + length - 1, float(abs(v[i])), side) for i in _peaks(at, z, length, 50)
                if _returns(y, int(at[i]), int(at[i]) + length - 1, side, 0.4 * abs(float(v[i])))]

    lengths = [x for x in BOXES if x <= longest]
    if n > 8 * BLOCK:                                        # a long recording: two lengths at once (numpy lets go of the lock)
        with ThreadPoolExecutor(2) as pool:
            got = list(pool.map(boxes, lengths))
    else:
        got = [boxes(x) for x in lengths]
    found += [q for some in got for q in some]

    moves = _spread(np.concatenate([np.diff(u) for u in parts]))

    def sharp(q) -> bool:                                    # in and out from one sample to the next: no corner of a ramp
        i, j, least_ = q[1], q[2], max(0.6 * q[3], 4 * moves)
        return 0 < i and j + 1 < n and abs(y[i] - y[i - 1]) >= least_ and abs(y[j + 1] - y[j]) >= least_

    def ends(q) -> Tuple[int, int]:
        """The samples it left at and came back after, where it did either from one sample to the next: a prediction over
        several samples places its ends only roughly."""
        i, j = q[1], q[2]
        k = max(3, (j - i) // 4)
        way = 1.0 if float(np.mean(y[i:j + 1])) > 0.5 * float(y[max(0, i - k)] + y[min(n - 1, j + k)]) else -1.0
        a, b = max(1, i - k), min(j, i + k) + 1
        into = way * np.diff(y[a - 1:b])
        if len(into) and into.max() >= 0.6 * q[3]:
            i = a + int(np.argmax(into))
        a, b = max(i, j - k), min(n - 2, j + k) + 1
        back = -way * np.diff(y[a:b + 1])
        if len(back) and back.max() >= 0.6 * q[3]:
            j = a + int(np.argmax(back))
        return i, j

    out: List[Tuple[float, int, int, float, int]] = []
    for q in sorted(found, key=lambda q: (-q[0], q[2] - q[1])):
        if q[0] < 0.7 * bar:
            break
        if all(q[1] > o[2] + max(4, o[4]) or q[2] < o[1] - max(4, o[4]) for o in out) and (sharp(q) or not _corner(y, *ends(q))):
            out.append(q)
        if len(out) >= 20:
            break

    def lone(q) -> int:                                      # jumps of its size that never came back: levels it goes between
        away = np.abs(jumps) >= LIKE * q[3]
        for o in out:
            if o[0] >= 0.7 * bar:
                away &= (jumps_at < o[1] - o[4] - 2) | (jumps_at > o[2] + o[4] + 3)
        return int(np.sum(away))

    # what each sample is off the two beside it: nothing on a smooth line or wave, everywhere on a busy signal
    def busy(q) -> bool:
        a, b = max(0, q[1] - q[4] - 2), q[2] + q[4] + 2
        count = 0
        for c in range(0, n - 2, BLOCK):
            u = y[c:c + BLOCK + 2]
            far = np.abs(u[1:-1] - 0.5 * (u[:-2] + u[2:])) >= 0.5 * q[3]
            far[max(0, a - c):max(0, b - c)] = False             # (the event itself)
            count += int(far.sum())
        return count > BUSY * n

    said = [(q, ends(q)) for q in out
            if q[0] >= bar and sum(o[0] >= max(LIKE * q[0], 0.7 * bar) for o in out) <= (BRIEF if q[2] - q[1] < BRIEF else MANY) and lone(q) < 2 and not busy(q)]
    return [{"z": q[0], "i": e[0], "j": e[1], "step": q[3]} for q, e in said]
