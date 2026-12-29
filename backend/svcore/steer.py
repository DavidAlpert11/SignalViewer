"""Where to run next, by the limits and the goal together (SWP-1, the owner 2026-12-28: "choose parameters through the
constraints - the most important, else it has no chance to converge").

From every run so far one smooth estimate per limit and one of the goal: what each would be at a combination nobody ran, and how
unsure that is (a Gaussian process, numpy only; its length per parameter says which parameters move which limit). Then:

* nothing meets the limits yet: the combinations most likely to meet ALL of them, and those expected to break them least,
  all together (svcore/how_far.py). The goal does not count, only between equals;
* some do: the most expected gain of the goal times the chance that every limit holds - this goes along the edge, where the best
  often is;
* always some runs far from everything tried, so that one good area does not hide a better one;
* several goals that are not one score (svcore/front.py): each run aims at another balance between them, so that the front is
  found along its whole length;
* where runs fail (no result), new ones become less likely - by where they failed, never as "far from the limit".

The runs of a round are chosen one after the other: each one makes its surroundings known, the next goes elsewhere. The same runs
give the same answer. Nothing untried left: an empty answer, and only then."""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np

from svcore import front, how_far
from svcore.how_far import spread

FIT_MAX = 240                   # runs an estimate's lengths are learned from
MODEL_MAX = 480                 # ... and it is made of (the nearest to the goal, and a spread of the others)
STEPS = 100                     # so many choices one after the other; a bigger round takes several each time
CANDIDATES = 3000
ENDS = 4                        # of several goals: one run in so many looks where the front ends, for one goal after the other
KEEP_APART = 0.06               # the runs of a big round are so far from each other at least (a part of the space's diagonal)
PLACE = 0.12                    # so near the best (a part of the space's diagonal) is the same place
SEARCHES = 10                   # x 100,000 places looked at for the last combinations of a bigger one
ENUMERATE = 200_000             # a space of at most so many combinations is looked through to its end


@dataclass
class Runs:
    """What was run. x: a row per combination, in the space's own numbers (a word: its place in the list)."""
    x: np.ndarray
    margins: np.ndarray                 # per limit, over its scale; positive: broken; NaN unknown
    goal: np.ndarray                    # smaller is better, also of those that break a limit; NaN unknown
    holds: np.ndarray
    failed: np.ndarray                  # gave no result, in one scenario at least
    goals: Optional[np.ndarray] = None  # the whole front is looked for: its goals, a column each, smaller is better; `goal` is then their weighted sum


@dataclass
class Pick:
    x: Tuple[float, ...]
    kind: str                           # limits (towards them) / best (a better goal inside) / explore
    base: int                           # the run it is compared with: the best, or the closest; -1 none
    margins: List[float] = field(default_factory=list)      # expected, over the scales; nan: every run says the same of that limit
    goal: Optional[float] = None
    chance: float = 0.0                 # that every limit holds there


# ------------------------------------------------------------------ one estimate

def bend(v: np.ndarray) -> np.ndarray:
    """Large values pressed together, 0 stays 0 and the order stays: one run gone wild does not flatten the rest."""
    return np.sign(v) * np.log1p(np.abs(v))


def unbend(v: np.ndarray) -> np.ndarray:
    return np.sign(v) * np.expm1(np.minimum(np.abs(v), 50.0))


class Estimate:
    """A Gaussian process with a length per parameter (Matern 5/2 and a linear trend), its lengths by the likelihood."""

    def __init__(self, u: np.ndarray, words: np.ndarray, y: np.ndarray, learn: int = FIT_MAX):
        self.words = words
        self.mean, self.sd = float(np.mean(y)), float(np.std(y)) or 1.0
        z = (y - self.mean) / self.sd
        d = u.shape[1]
        self.p0 = np.concatenate([np.full(d, math.log(0.5 * math.sqrt(d))), [0.0, math.log(1e-3)]])   # lengths, size, noise
        fit = np.linspace(0, len(u) - 1, min(len(u), learn)).astype(int)
        self.p = self._learn(u[fit], z[fit])
        self.u = u
        K = self._k(u, u, self.p) + (math.exp(self.p[-1]) + 1e-8) * np.eye(len(u))
        self.L = _chol(K)
        self.a = np.linalg.solve(self.L.T, np.linalg.solve(self.L, z))

    def _d2(self, a: np.ndarray, b: np.ndarray, k: int) -> np.ndarray:
        diff = a[:, None, k] - b[None, :, k]
        return (diff != 0).astype(float) * 0.5 if self.words[k] else diff ** 2

    def _k(self, a: np.ndarray, b: np.ndarray, p: np.ndarray) -> np.ndarray:
        ln = np.exp(-2 * p[:-2])
        num = ~self.words
        aw, bw = a[:, num] * np.sqrt(ln[num]), b[:, num] * np.sqrt(ln[num])
        r2 = np.maximum((aw ** 2).sum(1)[:, None] + (bw ** 2).sum(1)[None, :] - 2 * aw @ bw.T, 0.0)
        for k in np.flatnonzero(self.words):
            r2 = r2 + ln[k] * self._d2(a, b, int(k))
        r = np.sqrt(5 * r2)
        return math.exp(p[-2]) * (1 + r + r * r / 3) * np.exp(-r) + _trend(a, b, num)

    def _learn(self, u: np.ndarray, z: np.ndarray) -> np.ndarray:
        """The most likely lengths, size and noise: steps by the sign of the slope (Rprop), from a middling start."""
        n, d = u.shape
        D = [self._d2(u, u, k) for k in range(d)]
        lin, eye = _trend(u, u, ~self.words), np.eye(n)
        centre, width = self.p0, np.concatenate([np.full(d, 1.2), [1.5, 2.5]])
        lo = np.concatenate([np.full(d, math.log(0.03)), [math.log(0.02), math.log(1e-6)]])
        hi = np.concatenate([np.full(d, math.log(30.0)), [math.log(50.0), math.log(0.5)]])

        def slope(p: np.ndarray) -> Tuple[float, np.ndarray]:
            ln = np.exp(-2 * p[:d])
            r2 = np.zeros((n, n))
            for k in range(d):
                r2 += ln[k] * D[k]
            r = np.sqrt(5 * r2)
            e = np.exp(-r) * math.exp(p[d])
            Kf = (1 + r + r * r / 3) * e
            L = _chol(Kf + lin + (math.exp(p[-1]) + 1e-8) * eye)
            inv = np.linalg.solve(L.T, np.linalg.solve(L, eye))
            a = inv @ z
            W = np.outer(a, a) - inv                      # the likelihood's slope by the matrix, x 2
            g = np.zeros(d + 2)
            G = W * (5 / 3) * (1 + r) * e                 # dK / d(log length k) = 5/3 (1 + r) e^-r x (the k part of r2)
            for k in range(d):
                g[k] = 0.5 * float((G * D[k]).sum()) * ln[k]
            g[d] = 0.5 * float((W * Kf).sum())
            g[d + 1] = 0.5 * float(np.trace(W)) * math.exp(p[-1])
            f = -0.5 * float(z @ a) - float(np.log(np.diag(L)).sum()) - 0.5 * float((((p - centre) / width) ** 2).sum())
            return f, g - (p - centre) / width ** 2
        p, step, was = centre.copy(), np.full(d + 2, 0.4), np.zeros(d + 2)
        best, top = p.copy(), -math.inf
        for _ in range(30):
            f, g = slope(p)
            if f > top + 1e-9:
                best, top = p.copy(), f
            same = np.sign(g) * np.sign(was)
            step = np.clip(np.where(same > 0, step * 1.3, np.where(same < 0, step * 0.45, step)), 1e-3, 1.0)
            if step.max() < 0.01:
                break
            was = np.where(same < 0, 0.0, g)
            p = np.clip(p + np.sign(was) * step, lo, hi)
        return best

    def foretells(self) -> Optional[float]:
        """How much of the difference between the runs the estimate foretells of one it has not seen (each left out in turn,
        worked out at once from the whole): 1 all of it, 0 no better than their middle; None: too few."""
        if len(self.u) < 8:
            return None
        inv = np.linalg.solve(self.L.T, np.linalg.solve(self.L, np.eye(len(self.u))))
        miss = self.a / np.maximum(np.diag(inv), 1e-12)                  # (in the units of z: its own spread is 1)
        return float(max(0.0, 1.0 - np.mean(miss ** 2)))

    def at(self, c: np.ndarray) -> "Expected":
        return Expected(self, c)

    def value(self, c: np.ndarray) -> np.ndarray:
        return self.mean + self.sd * (self._k(c, self.u, self.p) @ self.a)


class Expected:
    """An estimate at a list of candidates; `known(i)`: as if candidate i had been run and gave what was expected."""

    def __init__(self, e: Estimate, c: np.ndarray):
        self.e, self.c = e, c
        K = e._k(c, e.u, e.p)
        self.mean = e.mean + e.sd * (K @ e.a)
        self.V = np.linalg.solve(e.L, K.T)
        prior = math.exp(e.p[-2]) + _trend_diag(c, ~e.words)
        self.noise = math.exp(e.p[-1]) + 1e-8
        self.var = np.maximum(prior - (self.V ** 2).sum(0), 1e-12)
        self.more: List[np.ndarray] = []

    @property
    def sd(self) -> np.ndarray:
        return self.e.sd * np.sqrt(self.var)

    def known(self, i: int) -> None:
        cov = self.e._k(self.c, self.c[i:i + 1], self.e.p)[:, 0] - self.V.T @ self.V[:, i]
        for m in self.more:
            cov = cov - m * m[i]
        m = cov / math.sqrt(self.var[i] + self.noise)
        self.more.append(m)
        self.var = np.maximum(self.var - m * m, 1e-12)


def _trend(a: np.ndarray, b: np.ndarray, num: np.ndarray) -> np.ndarray:
    return 1.0 * ((a[:, num] - 0.5) @ (b[:, num] - 0.5).T) + 0.5


def _trend_diag(a: np.ndarray, num: np.ndarray) -> np.ndarray:
    return ((a[:, num] - 0.5) ** 2).sum(1) + 0.5


def _chol(K: np.ndarray) -> np.ndarray:
    more = 0.0
    for _ in range(8):
        try:
            return np.linalg.cholesky(K + more * np.eye(len(K)))
        except np.linalg.LinAlgError:
            more = max(1e-8, more * 10)
    return np.linalg.cholesky(K + np.eye(len(K)))


_A = (0.254829592, -0.284496736, 1.421413741, -1.453152027, 1.061405429)


def log_chance(t: np.ndarray) -> np.ndarray:
    """log of the normal distribution function, right far to the left too."""
    t = np.asarray(t, float)
    x = np.abs(t) / math.sqrt(2)
    k = 1 / (1 + 0.3275911 * x)
    tail = 0.5 * np.exp(-x * x) * (k * (_A[0] + k * (_A[1] + k * (_A[2] + k * (_A[3] + k * _A[4])))))
    with np.errstate(divide="ignore", invalid="ignore"):
        near = np.log(np.where(t >= 0, 1 - tail, np.maximum(tail, 1e-300)))
        b = np.minimum(t, -5.0)
        deep = -0.5 * b * b - np.log(-b) - 0.5 * math.log(2 * math.pi) + np.log1p(-1 / (b * b))
    return np.where(t < -5, deep, near)


def log_gain(best: float, mean: np.ndarray, sd: np.ndarray) -> np.ndarray:
    """log of the expected improvement under `best`."""
    t = (best - mean) / sd
    pdf = np.exp(-0.5 * np.minimum(t * t, 1400)) / math.sqrt(2 * math.pi)
    with np.errstate(divide="ignore", invalid="ignore"):
        h = np.where(t > -5, np.log(np.maximum(pdf + t * np.exp(log_chance(t)), 1e-300)),
                     -0.5 * t * t - 0.5 * math.log(2 * math.pi) - 2 * np.log(np.maximum(-t, 1.0)))
    return h + np.log(sd)


_PART = (np.arange(16) + 0.5) / 16              # an improvement's sizes, most of them small: gain x _PART ** 3
_LOG_STEP = np.log(3 * _PART ** 2 / 16)


class Aims:
    """Several goals, each with an estimate of its own. A run aims at one balance between them (front.weights): it is to lower the
    goal that is farthest from the best there may be, each distance times its weight - so also the parts of a front that no sum of
    the goals leads to are reached."""

    def __init__(self, engine: "Steer", goals: np.ndarray, seed: int):
        self.seed = seed
        g, self.on = front.scaled(goals, engine.runs.holds)
        self.at = g + front.BEYOND                            # 0: a little better than the best found
        first = [*np.flatnonzero(self.on).tolist(), *(i for i in engine.order if not self.on[i])]
        self.goals = []
        for j in range(g.shape[1]):
            idx = _for_model(engine.runs, first, np.isfinite(g[:, j]), engine.rng)
            self.goals.append(Estimate(engine.u[idx], engine.words, bend(self.at[idx, j])))

    @staticmethod
    def of(engine: "Steer", seed: int) -> Optional["Aims"]:
        """None: one goal, or no combination that meets the limits yet - then the limits lead."""
        g = engine.runs.goals
        if g is None or not engine.any:
            return None
        g = g[:, [j for j in range(g.shape[1]) if np.isfinite(g[:, j]).sum() >= 2 and np.ptp(g[np.isfinite(g[:, j]), j]) > 0]]
        return Aims(engine, g, seed) if g.shape[1] >= 2 and (engine.runs.holds & np.isfinite(g).all(axis=1)).any() else None

    def weights(self, k: int, want: int) -> np.ndarray:
        return front.weights(self.seed * want + k, len(self.goals))

    def best(self, want: int, many: int = 8) -> List[int]:
        """The runs along the front that this round's balances are nearest to."""
        at = np.flatnonzero(self.on)
        return list(dict.fromkeys(int(at[np.argmin((self.at[at] * self.weights(k, want)).max(axis=1))]) for k in range(many)))

    def looks(self, x: np.ndarray, u: np.ndarray, ok: np.ndarray, want: int, many: int = 6) -> List[int]:
        """The candidates that promise most, some for each of the round's balances."""
        now = Aimed(self, u)
        return list(dict.fromkeys(int(i) for k in range(many) for i in np.argsort(-(ok + now.gain(self.weights(k, want))), kind="stable")[:3]))


class Aimed:
    """The goals' estimates at a list of candidates; `known(i)`: candidate i as if it had been run."""

    def __init__(self, a: Aims, u: np.ndarray):
        self.goals = [e.at(u) for e in a.goals]
        self.have = a.at[a.on]

    def gain(self, w: np.ndarray) -> np.ndarray:
        """log of how much better than the best so far a run is expected to be, by these weights."""
        best = float((self.have * w).max(axis=1).min())
        out = np.tile((_LOG_STEP + math.log(best))[:, None], (1, len(self.goals[0].mean)))
        for e, wj in zip(self.goals, w):                       # better by t: every goal under (best - t) / its weight
            to = bend(best * (1 - _PART ** 3) / wj)
            out += log_chance((to[:, None] - e.mean) / e.sd)
        top = out.max(axis=0)
        return top + np.log(np.exp(out - top).sum(axis=0))

    def end(self, j: int) -> np.ndarray:
        """log of how much further a run is expected to take one goal by itself: where the front ends."""
        e = self.goals[j]
        return log_gain(float(bend(self.have[:, j].min())), e.mean, e.sd)

    def expected(self, w: np.ndarray) -> np.ndarray:
        return np.max([wj * unbend(e.mean) for e, wj in zip(self.goals, w)], axis=0)

    def known(self, i: int) -> None:
        self.have = np.vstack([self.have, [max(0.01, float(unbend(e.mean[i:i + 1])[0])) for e in self.goals]])
        for e in self.goals:
            e.known(i)


# ------------------------------------------------------------------ the candidates

class Candidates:
    """Combinations of the space that were neither run nor sent."""

    def __init__(self, space: Any, words: np.ndarray, taken: Set[Tuple[float, ...]], rng: np.random.Generator):
        self.space, self.words, self.rng = space, words, rng
        self.taken = set(taken)
        self.d = len(space.params)
        self.lo = np.array([p["lo"] for p in space.params])
        self.hi = np.array([p["hi"] for p in space.params])

    def value(self, u: np.ndarray) -> np.ndarray:
        """0..1 -> the parameters' values (in log on a log axis), each on an allowed one."""
        out = np.empty_like(u)
        for k, p in enumerate(self.space.params):
            v = np.clip(u[:, k], 0, 1)
            if p["values"] is not None and self.words[k]:
                out[:, k] = p["values"][np.minimum((v * len(p["values"])).astype(int), len(p["values"]) - 1)]
            elif p["log"]:
                out[:, k] = p["lo"] * (p["hi"] / p["lo"]) ** v
            else:
                out[:, k] = p["lo"] + v * (p["hi"] - p["lo"])
        return out

    def fresh(self, x: np.ndarray, have: Set[Tuple[float, ...]]) -> np.ndarray:
        """Snapped, allowed, new - each once; `have` grows."""
        if not len(x):
            return np.zeros((0, self.d))
        x = self.space.snap(x)
        for g in self.space.links:                          # value k of each, together
            first = self.space.params[g[0]]["values"]
            if first is not None:
                at = np.abs(x[:, [g[0]]] - first).argmin(axis=1)
                for k in g[1:]:
                    v = self.space.params[k]["values"]
                    if v is not None:
                        x[:, k] = v[np.minimum(at, len(v) - 1)]
        x = np.unique(x, axis=0)
        x = x[self.space.allowed(x)]
        out = []
        for r in x:
            t = tuple(float(v) for v in r)
            if t not in have and t not in self.taken:
                have.add(t)
                out.append(r)
        return np.array(out).reshape(-1, self.d)

    def anywhere(self, n: int) -> np.ndarray:
        return self.value(self.rng.random((n, self.d)))

    def around(self, centres: np.ndarray, n: int, wide: Sequence[float]) -> np.ndarray:
        """Each centre with some of its parameters moved: a few or all, by little and by much."""
        if not len(centres) or n <= 0:
            return np.zeros((0, self.d))
        c = centres[self.rng.integers(len(centres), size=n)]
        u = self.space.norm(c)
        move = self.rng.random((n, self.d)) < self.rng.choice([min(1.0, 1.5 / self.d), 0.5, 1.0], size=n)[:, None]
        lone = ~move.any(axis=1)
        move[np.flatnonzero(lone), self.rng.integers(self.d, size=int(lone.sum()))] = True
        by = self.rng.normal(size=(n, self.d)) * self.rng.choice(np.asarray(wide), size=n)[:, None]
        alike = self.rng.random(n) < 0.1                    # some with one step for all of them: along a condition like `a == b`
        by[alike] = by[alike, :1]
        out = self.value(np.clip(np.where(move, u + by, u), 0, 1))
        for k in np.flatnonzero(self.words):                # a word changes to another word, now and then
            v = self.space.params[k]["values"]
            other = self.rng.random(n) < 0.25
            out[:, k] = np.where(other, v[self.rng.integers(len(v), size=n)], c[:, k])
        return out

    def beside(self, centres: np.ndarray) -> np.ndarray:
        """One step to each side of each centre, on each parameter; every other word; half way between two centres."""
        out = []
        for c in centres:
            for k, p in enumerate(self.space.params):
                if self.words[k]:
                    to = list(p["values"])
                elif p["values"] is not None:
                    i = int(np.abs(p["values"] - c[k]).argmin())
                    to = [p["values"][j] for j in (i - 1, i + 1) if 0 <= j < len(p["values"])]
                elif p["log"]:
                    r = 1 + p["step"] / p["lo"]
                    to = [c[k] / r, c[k] * r, c[k] / r ** 4, c[k] * r ** 4]
                else:
                    h = max(self.space.min_step(k), 1e-4 * (p["hi"] - p["lo"]))
                    to = [c[k] - h, c[k] + h, c[k] - 4 * h, c[k] + 4 * h]
                for v in to:
                    q = c.copy()
                    q[k] = v
                    out.append(q)
        for a, b in itertools.combinations(centres, 2):
            if (a[self.words] == b[self.words]).all():
                out.append((a + b) / 2)
        return np.array(out).reshape(-1, self.d)

    def size(self) -> float:
        """How many combinations there are (without the conditions)."""
        n = 1.0
        linked = {k for g in self.space.links for k in g[1:]}
        for k, p in enumerate(self.space.params):
            if k in linked:
                continue
            n *= len(self._axis(p)) if p["values"] is not None or p["step"] > 0 and (p["hi"] - p["lo"]) / p["step"] < 1e7 else math.inf
        return n

    @staticmethod
    def _axis(p: Dict[str, Any]) -> np.ndarray:
        """Every value of a parameter that has a step."""
        if p["values"] is not None:
            return np.asarray(p["values"], float)
        if p["log"]:
            r = 1 + p["step"] / p["lo"]
            return p["lo"] * r ** np.arange(int(math.log(p["hi"] / p["lo"]) / math.log(r) + 1e-9) + 1)
        return p["lo"] + p["step"] * np.arange(int((p["hi"] - p["lo"]) / p["step"] + 1e-9) + 1)

    def all(self, have: Set[Tuple[float, ...]]) -> np.ndarray:
        """Every one left in a space small enough to look through."""
        linked = {k: g[0] for g in self.space.links for k in g[1:]}
        axes = [self._axis(p) for p in self.space.params]
        free = [k for k in range(self.d) if k not in linked]
        g = np.stack([m.ravel() for m in np.meshgrid(*[axes[k] for k in free], indexing="ij")], axis=1)
        x = np.empty((len(g), self.d))
        x[:, free] = g
        for k, first in linked.items():
            x[:, k] = axes[k][np.minimum(np.abs(x[:, [first]] - axes[first]).argmin(axis=1), len(axes[k]) - 1)]
        return self.fresh(x, have)


# ------------------------------------------------------------------ the choice

def units(space: Any, words: np.ndarray, x: np.ndarray) -> np.ndarray:
    u = np.asarray(space.norm(x), float)
    u[:, words] = x[:, words]                                # a word is another or the same, never nearer
    return u


def _apart(a: np.ndarray, b: np.ndarray, words: np.ndarray) -> np.ndarray:
    """The distance of each of a from each of b (another word: 1)."""
    x, y = a[:, ~words], b[:, ~words]
    d2 = np.maximum((x ** 2).sum(1)[:, None] + (y ** 2).sum(1)[None, :] - 2 * x @ y.T, 0.0)
    for k in np.flatnonzero(words):
        d2 = d2 + (a[:, None, k] != b[None, :, k])
    return np.sqrt(d2)


def _for_model(runs: Runs, order: Sequence[int], known: np.ndarray, rng: np.random.Generator, most: int = MODEL_MAX) -> np.ndarray:
    """The runs an estimate is made of: all, or the best half and a spread of the others."""
    idx = np.flatnonzero(known)
    if len(idx) <= most:
        return idx
    first = [i for i in order if known[i]][:most // 2]
    rest = np.setdiff1d(idx, first)
    return np.sort(np.concatenate([np.array(first, int), rng.choice(rest, most - len(first), replace=False)]))


def closeness(runs: Runs) -> np.ndarray:
    """How far each run is from all the limits together (NaN unknown)."""
    return how_far.total(np.where(np.isnan(runs.margins), np.nan, np.maximum(0.0, runs.margins)))


def order_of(runs: Runs) -> List[int]:
    """Those that hold by the goal, then the others by how far they are, those that are not known last."""
    near = closeness(runs)
    g = np.where(np.isfinite(runs.goal), runs.goal, np.inf)
    key = np.where(np.isnan(near), np.inf, near)
    return [int(i) for i in np.lexsort((g, np.where(runs.holds, 0.0, key), np.where(runs.holds, 0, np.where(np.isfinite(key), 1, 2))))]


JUMPS = 0.1                      # beside each other the results differ by so much of how they differ over the space: not the parameters


def jumps(runs: Runs, u: np.ndarray, words: Sequence[bool]) -> Optional[float]:
    """By how much the goal jumps between combinations beside each other, as a part of how much it changes over the space: a program that
    gives another result for the same inputs - the best of many is then its luckiest run. None: it does not, or too few runs to say.
    Measured on smooth, wavy, stepped and kinked goals of 2 and 4 parameters: at most 0.06 without noise from 40 runs on, 0.11 and more with a fifth."""
    ok = np.flatnonzero(np.isfinite(runs.goal))
    if len(ok) < max(40, 10 * u.shape[1]) or np.ptp(runs.goal[ok]) <= 0:
        return None
    ok = ok[np.linspace(0, len(ok) - 1, min(len(ok), 300)).astype(int)]
    v = float(np.exp(Estimate(u[ok], np.asarray(words, bool), runs.goal[ok]).p[-1] / 2))
    return v if v >= JUMPS else None


class Steer:
    """The estimates of one study at one moment, and what they choose."""

    def __init__(self, space: Any, words: Sequence[bool], runs: Runs, seed: int = 0):
        self.space, self.words, self.runs = space, np.asarray(words, bool), runs
        self.rng = np.random.default_rng([20261228, seed, len(runs.x)])
        self.order = order_of(runs)
        self.any = bool(runs.holds.any())
        u = units(space, self.words, runs.x)
        self.u = u
        self.limits: List[Optional[Estimate]] = []           # None: every run says the same of it
        for k in range(runs.margins.shape[1]):
            at = _for_model(runs, self.order, np.isfinite(runs.margins[:, k]), self.rng)
            v = bend(runs.margins[at, k]) if len(at) else np.zeros(0)
            self.limits.append(Estimate(u[at], self.words, v) if len(at) >= 2 and np.ptp(v) > 0 else None)
        f = runs.failed.astype(float)
        at = _for_model(runs, self.order, np.ones(len(f), bool), self.rng) if f.any() and not f.all() else np.zeros(0, int)
        self.fails = Estimate(u[at], self.words, 2 * f[at] - 1) if len(at) and np.ptp(f[at]) > 0 else None        # -1 a result, 1 none
        self.goal: Optional[Estimate] = None
        self.goal_at, self.goal_by = 0.0, 1.0
        at = _for_model(runs, self.order, np.isfinite(runs.goal), self.rng)
        if len(at) >= 2 and np.ptp(runs.goal[at]) > 0:
            # its middle is the best so far: the values near it stay as they are, the far ones are pressed together
            self.goal_at = float(runs.goal[self.order[0]]) if self.any and np.isfinite(runs.goal[self.order[0]]) else float(np.median(runs.goal[at]))
            self.goal_by = spread(runs.goal[at])
            self.goal = Estimate(u[at], self.words, bend((runs.goal[at] - self.goal_at) / self.goal_by))
        self.aims = Aims.of(self, seed)

    # ---------------------------------------------- what is expected
    def _gives(self, u: np.ndarray) -> np.ndarray:
        """log of the chance that a run gives a result: an estimate of its own, over the runs that did and those that did not."""
        if self.fails is None:
            return np.zeros(len(u))
        e = self.fails.at(u)
        return np.maximum(log_chance(-e.mean / np.sqrt(e.sd ** 2 + 0.2)), -14.0)

    def _known(self) -> List[Estimate]:
        return [e for e in self.limits if e is not None]

    def expect(self, x: np.ndarray) -> Tuple[np.ndarray, List[Expected], Optional[Expected]]:
        u = units(self.space, self.words, x)
        return u, [e.at(u) for e in self._known()], self.goal.at(u) if self.goal is not None else None

    def chance(self, x: np.ndarray) -> np.ndarray:
        """log of the chance that every limit holds, and a result comes, at each of x."""
        u, lim, _ = self.expect(x)
        return self._chance(lim, len(x)) + self._gives(u)

    def promise(self) -> float:
        """The most that one more run is expected to better the goal, times the chance that every limit holds there - as a part of how
        much the goal changes over the space."""
        if self.goal is None and self.aims is None or not self.any:
            return 0.0
        cand = Candidates(self.space, self.words, {tuple(float(v) for v in r) for r in self.space.snap(self.runs.x)}, self.rng)
        have: Set[Tuple[float, ...]] = set()
        top = self.runs.x[self._top(1)]
        x = cand.fresh(np.vstack([cand.beside(top), cand.around(top, 1500, (0.3, 0.1, 0.03, 0.01)), cand.anywhere(1500)]), have)
        if self.aims is not None and len(x):                  # (of several goals: for the balance that has most to gain)
            u, lim, _ = self.expect(x)
            ok, now = self._chance(lim, len(x)) + self._gives(u), Aimed(self.aims, u)
            return max(float(np.exp((ok + now.gain(front.weights(k, len(now.goals)))).max())) for k in range(8))
        return float(np.exp(self._score(x).max())) if len(x) else 0.0

    def _top(self, want: int) -> List[int]:
        """The runs to look around: the best ones; of several goals, some along the whole front."""
        return self.order[:5] if self.aims is None else list(dict.fromkeys([self.order[0], *self.aims.best(want)]))

    def _looks_best(self, x: np.ndarray, want: int) -> List[int]:
        if self.aims is None:
            return [int(i) for i in np.argsort(-self._score(x), kind="stable")[:12]]
        u, lim, _ = self.expect(x)
        return self.aims.looks(x, u, self._chance(lim, len(x)) + self._gives(u), want)

    def choose(self, want: int, taken: Set[Tuple[float, ...]], only: Optional[np.ndarray] = None, explore: float = 0.15,
               strangers: int = 0, elsewhere: bool = False) -> List[Pick]:
        """`want` new combinations. only: choose among these (the genetic algorithm's children) and so many `strangers` from
        anywhere; fewer than asked among them: the rest from the whole space. elsewhere (SWP-2, the round before
        *converged*): half of them go on as always, a quarter where nobody tried, a quarter in the other good places, each once."""
        want = int(want)
        cand = Candidates(self.space, self.words, taken | {tuple(float(v) for v in r) for r in self.space.snap(self.runs.x)}, self.rng)
        have: Set[Tuple[float, ...]] = set()
        if only is not None:
            x = cand.fresh(np.vstack([only, cand.anywhere(strangers)]), have)
        else:
            many = max(CANDIDATES, 2 * want)
            top = self.runs.x[self._top(want)]
            if cand.size() <= many:
                x = cand.all(have)
            else:
                parts = [cand.beside(top), cand.around(top, many // 2, (0.3, 0.1, 0.03, 0.01)), cand.anywhere(many // 2)]
                x = cand.fresh(np.vstack(parts), have)
                for wide in ((0.1, 0.03), (0.03, 0.008)):                 # again around what looks best
                    if len(x):
                        more = cand.around(x[self._looks_best(x, want)], many // 5, wide)
                        x = np.vstack([x, cand.fresh(more, have)])
        got = self._pick(x, want, explore, elsewhere) if len(x) else []
        if len(got) < want:                 # the last ones of a small or narrow space
            have |= {p.x for p in got}
            if cand.size() <= ENUMERATE:
                left = cand.all(have)
            else:                                            # narrow conditions in a wide space (`a == b`): a long look for the few that they leave
                near = self.runs.x[self.order[:50]]
                found = [cand.fresh(np.vstack([cand.beside(near), cand.around(near, 50_000, (0.3, 0.1, 0.01, 0.001))]), have)]
                for _ in range(SEARCHES):
                    found.append(cand.fresh(cand.anywhere(100_000), have))
                    if sum(map(len, found)) >= 4 * (want - len(got)):
                        break
                left = np.vstack(found)
            if len(left):
                got += self._pick(left, want - len(got), explore)
        return got

    def _score(self, x: np.ndarray) -> np.ndarray:
        u, lim, goal = self.expect(x)
        ok = self._chance(lim, len(x)) + self._gives(u)
        if not self.any:
            return ok - self._broken(lim, len(x))
        return ok + (log_gain(0.0, goal.mean, goal.sd) if goal is not None else 0.0)

    @staticmethod
    def _chance(lim: Sequence[Expected], n: int) -> np.ndarray:
        out = np.zeros(n)
        for e in lim:
            out = out + log_chance(-e.mean / e.sd)
        return out

    @staticmethod
    def _broken(lim: Sequence[Expected], n: int) -> np.ndarray:
        out = np.zeros(n)
        for e in lim:
            out = out + np.maximum(0.0, unbend(e.mean)) ** 2
        return np.sqrt(out)

    def _pick(self, x: np.ndarray, want: int, explore: float, elsewhere: bool = False) -> List[Pick]:
        u, lim, goal = self.expect(x)
        gives = self._gives(u)
        num, wd = ~self.words, self.words
        lone = np.full(len(x), np.inf)                        # how far each candidate is from the nearest run (or pick)
        for a in range(0, len(self.u), 500):
            lone = np.minimum(lone, _apart(u, self.u[a:a + 500], wd).min(axis=1))
        # a place by the wall of the space is no farther from the runs than one in the middle: only its inner side is unknown
        wall = 2 * np.minimum(u[:, num], 1 - u[:, num]).min(axis=1) + 0.02 if num.any() else np.full(len(x), np.inf)
        # a limit that every run broke alike (yes / no, a result at its cap) tells no way: look elsewhere until one differs
        blind = sum(1 for k, e in enumerate(self.limits) if e is None and not self.any and np.nan_to_num(self.runs.margins[:, k], nan=1.0).min() > 0)
        if blind:
            explore = max(explore, 1.0 if not lim else 0.5)
        free, taken_now = np.ones(len(x), bool), np.zeros(len(x), bool)
        # a big round is chosen before any of it is known: its runs keep apart, or most of them lie in the one spot that looked best
        keep, to_picks = KEEP_APART * math.sqrt(u.shape[1]) * min(1.0, want / STEPS), np.full(len(x), np.inf)
        base = self.order[0] if self.order else -1
        place = PLACE * math.sqrt(u.shape[1])
        other = _apart(u, self.u[base:base + 1], wd)[:, 0] > place if elsewhere and base >= 0 else None      # not the best's own place
        out: List[Pick] = []
        each = max(1, math.ceil(want / STEPS))
        turn = 0
        broken = self._broken(lim, len(x))
        aimed, aim = None if self.aims is None else Aimed(self.aims, u), 0
        while len(out) < want and free.any():
            t = (turn + 0.5) * explore
            role = "explore" if math.floor(t + explore / 2) > math.floor(t - explore / 2) else "aim"
            if other is not None:
                role = ("aim", "explore", "aim", "place")[turn % 4]
            ok = self._chance(lim, len(x)) + gives
            if role == "explore":
                s = np.log(np.maximum(np.minimum(lone, wall), 1e-12)) + gives + (0.05 * np.maximum(ok, -20) if lim else 0.0)
                kind = "explore"
            elif not self.any:
                # in turns: the most likely to meet all, and the least broken as expected
                s = ok if turn % 2 == 0 or not lim else -np.log(broken + 1e-6) + 0.2 * np.maximum(ok, -20) + gives + np.minimum(0.0, np.log(lone / 0.01 + 1e-9))
                kind = "limits"
            else:
                if self.aims is not None and aimed is not None:          # several goals: another balance between them each time
                    n, w = self.aims.seed * want + aim, self.aims.weights(aim, want)
                    aim += 1
                    s = (ok + aimed.end(n // ENDS % len(aimed.goals)) if n % ENDS == 0 else ok + aimed.gain(w) if aim % 3 else
                         -np.log(np.maximum(aimed.expected(w), 1e-9)) + np.minimum(0.0, ok + 0.7) * 3 + np.minimum(0.0, np.log(lone / 0.003 + 1e-9)))
                elif goal is None:                            # limits only: well inside, and apart from each other
                    s = ok + 0.3 * np.log(np.maximum(lone, 1e-9))
                elif turn % 3 == 2:                           # the best as expected, where the limits most likely hold
                    s = -goal.mean + np.minimum(0.0, ok + 0.7) * 3 + np.minimum(0.0, np.log(lone / 0.003 + 1e-9))
                else:
                    s = ok + log_gain(0.0, goal.mean, goal.sd)
                kind = "best"
            s = np.where(free & other if other is not None and role == "place" and (free & other).any() else free, s, -np.inf)
            if not np.isfinite(s).any():
                break
            at = [int(np.argmax(s))] if each == 1 else self._apart_few(s, u, min(each, want - len(out)))
            for i in at:
                taken_now[i] = True
                said = iter(lim)
                here = [float(unbend(next(said).mean[i:i + 1])[0]) if e is not None else math.nan for e in self.limits]
                out.append(Pick(tuple(float(v) for v in x[i]), kind, base, here,
                                None if goal is None else float(self.goal_at + self.goal_by * unbend(goal.mean[i:i + 1])[0]), float(np.exp(min(0.0, ok[i])))))
            i = at[0]
            for e in [*lim, *([goal] if goal is not None else [])]:
                e.known(i)
            if aimed is not None:
                aimed.known(i)
            r = _apart(u, u[at], wd)
            to_picks = np.minimum(to_picks, r.min(axis=1))
            free = ~taken_now & ((to_picks > keep) | (turn % 3 == 1))        # one in three as close as it likes: how the best is finished
            while not free.any() and not taken_now.all():        # no room left so far apart: nearer
                keep = keep / 2 if keep > 1e-4 else -1.0
                free = ~taken_now & (to_picks > keep)
            if other is not None and role == "place":         # one look at a place, then the next place
                other &= r.min(axis=1) > place / 2
            lone = np.minimum(lone, r.min(axis=1))
            if self.fails is not None:                        # if this one fails, so do those beside it: not all of the round there
                gives = gives + np.log(1 - (1 - math.exp(gives[i])) * np.exp(-0.5 * (r[:, 0] / (0.06 * math.sqrt(u.shape[1]))) ** 2) + 1e-9)
            turn += 1
        return out

    def _apart_few(self, s: np.ndarray, u: np.ndarray, n: int) -> List[int]:
        """A big round takes several at once: the best ones that do not lie on each other, then the best of the others."""
        top = [int(i) for i in np.argsort(-s, kind="stable")[:4 * n] if np.isfinite(s[i])]
        near = _apart(u[top], u[top], self.words) < 0.03 * math.sqrt(u.shape[1])
        got: List[int] = []
        for j in range(len(top)):
            if len(got) < n and not near[j, got].any():
                got.append(j)
        got += [j for j in range(len(top)) if j not in got][:n - len(got)]
        return [top[j] for j in got]

    # ---------------------------------------------- what moves what
    def moves(self) -> List[Optional[List[float]]]:
        """Per limit: each parameter's part (of 1) in how it changes, over the space; None: not known yet."""
        n, d = 64, len(self.words)
        rng = np.random.default_rng(1)
        c = Candidates(self.space, self.words, set(), rng)
        at = c.value(rng.random((n, d)))
        out: List[Optional[List[float]]] = []
        for e in self.limits:
            if e is None:
                out.append(None)
                continue
            by = []
            for k in range(d):
                a, b = at.copy(), at.copy()
                swap = c.value(rng.random((n, d)))
                b[:, k] = swap[:, k]
                by.append(float(np.mean((e.value(units(self.space, self.words, a)) - e.value(units(self.space, self.words, b))) ** 2)))
            s = sum(by)
            out.append([x / s for x in by] if s > 0 else None)
        return out
