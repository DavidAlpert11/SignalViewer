"""FIN-1 C5, B5, B3, B6: what the search's estimates (svcore/steer.py) know of a study's runs, in numbers for Results. Worked out here once; the page
only words it.

* matters   which parameter moves the goal ("#goal"; of several goals weighed into one: "#score"; of a whole front: each goal by itself),
            and each limit: every parameter's part, the largest first
* alike     with noise in the results: the combinations whose goal cannot be told from the best one's, by the estimate's own error
* costs     what a limit costs: loosened by one round step, what the goal is expected to become, and a few combinations that would check it
* together  two parameters of which one matters only with the other, or that change each other's effect a lot

Nothing of it changes the study or the search. An estimate that does not foretell the runs left out of it says nothing, and why is said."""
from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import branches, montecarlo, next_sets, steer
from svcore import objective as objectives
from svcore import study as studies

FEWEST = 8                    # fewer combinations with a result: nothing is said
SAYS = 0.5                    # an estimate that foretells less of a run it has not seen says nothing of what moves what
GOOD = 0.8                    # ... and for a number that is expected, or for two parameters together, so much is needed
Z = 1.645                     # one in twenty: farther than so many errors above the best is told from it
ALIKE_MOST = 200              # combinations named at most (all of them are counted)
TOGETHER = 0.15               # the part of the goal's change that two parameters make only together, from which it is said
ALONE = 0.3                   # ... and one whose own part is less than this of all it does matters *only* with the other
CHECKS = 6                    # combinations that check a loosened limit
GAIN = 0.02                   # a gain under this part of how much the goal changes is none
POINTS = 128
MOST = 300                    # ... and it is made of (the nearest to the goal, and a spread of the others)
LEARN = 100                   # combinations an estimate's lengths are learned from - asked once for an answer, in a fraction of a second


def about(s: studies.Study, ranked: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """{matters: [{of, goal?, table?, by: [{name, part}], why}], alike, costs, together}; None: the app does not search this study, or has no goal and no limit."""
    if branches.tree(s) is not None or not s.search.params:
        return None
    names = [p.name for p in s.shared]
    try:
        kn = next_sets.known_of(s, names, ranking=ranked)
        terms = objectives.terms(s.tables[0].objective)
        return Knows(kn, names, mc=montecarlo.settings(s) is not None, score=bool(terms), front=[str(t["column"]) for t in terms] if objectives.front_of(s) else []).said()
    except (ValueError, KeyError, ArithmeticError):
        return None


class Knows:
    def __init__(self, kn: next_sets.Known, names: List[str], mc: bool = False, score: bool = False, front: Sequence[str] = ()):
        """score: the goal is several outputs weighed into one number. front: the goals of a whole front, by name."""
        self.kn, self.names, self.mc, self.front = kn, names, mc, list(front)
        self.weighed = score
        self.of = "#score" if score or kn.ranking["mode"] == "pareto" else "#goal"
        self.enough = len(kn.rows) >= FEWEST
        self.one = kn.ranking["mode"] != "pareto" and len(kn.ranking["tables"]) == 1       # one goal of one table: a number a person knows
        self.goal: Optional[steer.Estimate] = None              # of the goal as it is (the search's own presses the far values together)
        self.goal_at = np.zeros(0, int)
        if not self.enough:
            return
        runs, self.words = kn.runs, np.asarray(kn.space.words, bool)
        self.order, self.any = steer.order_of(runs), bool(runs.holds.any())
        self.u = steer.units(kn.space, self.words, runs.x)
        self.limits = [self._estimate(steer.bend(m))[1] for m in runs.margins.T]                # as the search has them; None: every run says the same
        self.goal_at, self.goal = self._estimate(runs.goal)
        self.goal_share = self.goal.foretells() if self.goal is not None else None
        self.cand = steer.Candidates(kn.space, self.words, set(), np.random.default_rng(1))

    def _estimate(self, y: np.ndarray) -> Tuple[np.ndarray, Optional[steer.Estimate]]:
        at = steer._for_model(self.kn.runs, self.order, np.isfinite(y), np.random.default_rng(3), most=MOST)
        return at, steer.Estimate(self.u[at], self.words, y[at], learn=LEARN) if len(at) >= FEWEST and np.ptp(y[at]) > 0 else None

    def said(self) -> Optional[Dict[str, Any]]:
        limits = self.kn.limits
        has_goal = not self.kn.ranking.get("by_inside")
        if not limits and not has_goal:
            return None
        if not self.enough:
            of = self._goals() * has_goal + [self._limit(k) for k in range(len(limits))]
            return {"matters": [{**x, "by": [], "why": "few"} for x in of], "alike": None, "costs": None, "together": None}
        at = self._places()
        matters: List[Dict[str, Any]] = []
        if has_goal:
            own = [self._estimate(y)[1] for y in self.kn.runs.goals.T] if self.front and self.kn.runs.goals is not None else [self.goal]
            matters = [{**x, **self._parts(e, e.foretells() if e is not None else None, at)} for x, e in zip(self._goals(), own)]
        for k, e in enumerate(self.limits):
            matters.append({**self._limit(k), **self._parts(e, e.foretells() if e is not None else None, at)})
        alike = self._alike() if has_goal and self.one and not self.mc else None
        costs = self._costs() if has_goal and self.one and not self.mc else None
        return {"matters": matters, "alike": alike, "costs": costs, "together": self._together(at) if has_goal and not self.front else None}

    def _goals(self) -> List[Dict[str, Any]]:
        return [{"of": c, "goal": True} for c in self.front] or [{"of": self.of}]

    def _shown(self, v: float) -> float:
        """The goal as Results shows it: a score is 1 where every output is at its best (evaluate.run_score)."""
        return 1.0 - v if self.weighed else v if self.kn.ranking["tables"][0]["sense"] == "min" else -v

    def _limit(self, k: int) -> Dict[str, Any]:
        x = self.kn.limits[k]
        return {"of": x["limit"], **({"table": x["table"]} if len(self.kn.ranking["tables"]) > 1 else {})}

    # ---------------------------------------------- which parameter matters
    def _places(self) -> Tuple[np.ndarray, List[np.ndarray]]:
        """Combinations all over the space, and the same with each parameter taken from another one."""
        rng = np.random.default_rng(1)
        a, b = (self.cand.value(rng.random((POINTS, len(self.names)))) for _ in range(2))
        out = []
        for k in range(len(self.names)):
            c = a.copy()
            c[:, k] = b[:, k]
            out.append(c)
        return a, out

    def _value(self, e: steer.Estimate, x: np.ndarray) -> np.ndarray:
        return e.value(steer.units(self.kn.space, self.words, x))

    def _parts(self, e: Optional[steer.Estimate], share: Optional[float], at: Tuple[np.ndarray, List[np.ndarray]]) -> Dict[str, Any]:
        """Each parameter's part of 1 (Steer.moves' measure: how much changes when it alone is another), the largest first."""
        few = len(self.kn.rows) < max(2 * FEWEST, 5 * len(self.names))             # (of nothing but noise one in eight foretells SAYS by chance then)
        if e is None or share is None or share < (GOOD if few else SAYS):
            return {"by": [], "why": "few" if few else "same" if e is None else "weak"}
        here = self._value(e, at[0])
        by = np.array([float(np.mean((self._value(e, x) - here) ** 2)) for x in at[1]])
        if not by.sum() > 0:
            return {"by": [], "why": "weak"}
        by = by / by.sum()
        return {"by": [{"name": self.names[k], "part": round(float(by[k]), 3)} for k in np.argsort(-by, kind="stable")], "why": None}

    # ---------------------------------------------- two parameters together
    def pairs(self, at: Tuple[np.ndarray, List[np.ndarray]]) -> Tuple[np.ndarray, np.ndarray]:
        """(each parameter's whole part, the part two make only together), of how much the goal changes over the space."""
        assert self.goal is not None
        d = len(self.names)
        here, one = self._value(self.goal, at[0]), [self._value(self.goal, x) for x in at[1]]
        var = float(np.var(np.concatenate([here, *one]))) or 1.0
        both = np.zeros((d, d))
        for i in range(d):
            for j in range(i + 1, d):
                x = at[1][i].copy()
                x[:, j] = at[1][j][:, j]
                both[i, j] = both[j, i] = float(np.mean((here - one[i] - one[j] + self._value(self.goal, x)) ** 2)) / 4 / var
        return np.array([float(np.mean((v - here) ** 2)) / 2 / var for v in one]), both

    def _together(self, at: Tuple[np.ndarray, List[np.ndarray]]) -> Optional[Dict[str, Any]]:
        """{a, b, part, only}: only - a does nearly nothing by itself; else each changes what the other does."""
        if self.goal is None or self.goal_share is None or self.goal_share < GOOD or len(self.names) < 2 or len(self.goal_at) < 5 * len(self.names):
            return None
        whole, both = self.pairs(at)
        i, j = np.unravel_index(int(np.argmax(both)), both.shape)
        part = float(both[i, j])
        if part < TOGETHER:
            return None
        alone = [max(0.0, 1 - float(both[k].sum()) / max(whole[k], 1e-12)) for k in (i, j)]       # of all it does, what it does by itself
        a, b = (i, j) if alone[0] <= alone[1] else (j, i)
        return {"a": self.names[a], "b": self.names[b], "part": round(part, 3), "only": bool(min(alone) < ALONE)}

    # ---------------------------------------------- how sure the best is
    def _alike(self) -> Optional[Dict[str, Any]]:
        """The combinations that meet the limits whose goal, by the estimate, is not farther from the best one's than its own error: with noise in
        the results the best of many is partly its luck, and one of these may be the better one. None: no best, the results do not
        jump between combinations beside each other (then each number is what it is), or the estimate is too weak to say."""
        runs, e = self.kn.runs, self.goal
        if e is None or not self.any or self.goal_share is None or self.goal_share < SAYS:
            return None
        best = self.order[0]
        if len(self.goal_at) < max(40, 10 * len(self.names)) or math.exp(e.p[-1] / 2) < steer.JUMPS or not np.isfinite(runs.goal[best]):
            return None
        at = np.flatnonzero(runs.holds & np.isfinite(runs.goal))
        x = e.at(self.u[np.append(at, best)])
        cov = e._k(x.c, x.c[-1:], e.p)[:, 0] - x.V.T @ x.V[:, -1]
        sd = e.sd * np.sqrt(np.maximum(x.var + x.var[-1] - 2 * cov, 0.0))
        by = (x.mean - x.mean[-1])[:-1]
        near = [int(i) for i in np.argsort(by, kind="stable") if at[i] != best and by[i] <= Z * sd[i]]
        error = e.sd * math.sqrt(math.exp(e.p[-1]))
        return {"values": self.kn.rows[best]["values"], "goal": self._shown(float(runs.goal[best])), "error": float(f"{error:.3g}"), "of": int(len(at)), "count": len(near),
                "others": [{"values": self.kn.rows[at[i]]["values"], "goal": self._shown(float(runs.goal[at[i]]))} for i in near[:ALIKE_MOST]]}

    # ---------------------------------------------- what a limit costs
    def _costs(self) -> Optional[Dict[str, Any]]:
        """The limit that holds the best back most: {of, column, from, to, now, then, sets, measured}. None: none does, or the estimates are not good enough."""
        runs, kn = self.kn.runs, self.kn
        if self.goal is None or (self.goal_share or 0.0) < GOOD or not self.any or not kn.limits:
            return None
        best = self.order[0]
        now, least = float(runs.goal[best]), GAIN * float(np.ptp(np.quantile(self.kn.runs.goal[self.goal_at], [0.1, 0.9])))
        steps = [loosened(x["limit"], x["scale"]) if not x.get("flag") else None for x in kn.limits]
        good = [e is not None and (e.foretells() or 0.0) >= GOOD for e in self.limits]
        if not np.isfinite(now) or not any(g and x for g, x in zip(good, steps)):
            return None
        cand = steer.Candidates(kn.space, self.words, {tuple(float(v) for v in r) for r in kn.space.snap(runs.x)}, np.random.default_rng(5))
        have: set = set()
        top = runs.x[self.order[:5]]
        x = cand.fresh(np.vstack([cand.beside(top), cand.around(top, 1000, (0.3, 0.1, 0.03)), cand.anywhere(500)]), have)
        if not len(x):
            return None
        out: Optional[Dict[str, Any]] = None
        goal, broken = self._expected(x, now)
        for k, step in enumerate(steps):
            if step is None or not good[k]:
                continue
            by = step["by"] / kn.limits[k]["scale"]
            for _ in range(2):                              # once more around what looks best with this limit loosened
                ok = self._within(broken, k, by)
                if not ok.any():
                    break
                more = cand.fresh(cand.around(x[np.flatnonzero(ok)[np.argsort(goal[ok], kind="stable")[:5]]], 250, (0.05, 0.015)), have)
                if len(more):
                    g, b = self._expected(more, now)
                    x, goal, broken = np.vstack([x, more]), np.append(goal, g), np.vstack([broken, b])
            ok, inside = self._within(broken, k, by), self._within(broken, k, 0.0)
            if not ok.any():
                continue
            then = float(goal[ok].min())
            still = min(now, float(goal[inside].min())) if inside.any() else now             # what is expected without loosening anything
            if now - still > 0.34 * (now - then):               # the search itself still has more to give than the limit takes
                continue
            ran = self._ran(k, by)
            seen = float(runs.goal[ran].min()) if len(ran) else math.inf
            measured = seen <= now - 0.8 * (now - then)
            gain = now - (seen if measured else then)
            if gain < least or out is not None and gain <= out["gain"]:
                continue
            pick = self._few(x, goal, np.flatnonzero(ok))
            out = {**self._limit(k), **{w: step[w] for w in ("column", "from", "to")}, "now": self._shown(now), "then": self._shown(seen if measured else then), "gain": gain,
                   "measured": measured, "sets": [] if measured else [{c: kn.space.value(j, float(v)) for j, (c, v) in enumerate(zip(self.names, x[i]))} for i in pick]}
        return out

    def _few(self, x: np.ndarray, goal: np.ndarray, at: np.ndarray) -> List[int]:
        """The best of them as expected, not lying on each other."""
        top = at[np.argsort(goal[at], kind="stable")[:20 * CHECKS]]
        u = steer.units(self.kn.space, self.words, x[top])
        near = steer._apart(u, u, self.words) < 0.03 * math.sqrt(u.shape[1])
        got: List[int] = []
        for j in range(len(top)):
            if len(got) < CHECKS and not near[j, got].any():
                got.append(j)
        got += [j for j in range(len(top)) if j not in got][:CHECKS - len(got)]
        return [int(top[j]) for j in got]

    def _expected(self, x: np.ndarray, now: float) -> Tuple[np.ndarray, np.ndarray]:
        """(the goal, how far each limit is broken on its scale) at each combination. A limit counts with its error where the goal would be
        better than now: a combination that may well break it is no promise. One that nothing is known of: as in the runs."""
        assert self.goal is not None
        u = steer.units(self.kn.space, self.words, x)
        goal = self.goal.value(u)
        better = goal < now
        broken = np.zeros((len(x), len(self.limits)))
        for k, e in enumerate(self.limits):
            if e is None:
                broken[:, k] = np.nan_to_num(self.kn.runs.margins[:, k], nan=1.0).max()
                continue
            v = e.value(u)
            if better.any():
                v[better] += e.at(u[better]).sd
            broken[:, k] = steer.unbend(v)
        return goal, broken

    @staticmethod
    def _within(broken: np.ndarray, k: int, by: float) -> np.ndarray:
        most = np.zeros(broken.shape[1])
        most[k] = by
        return (broken <= most).all(axis=1)

    def _ran(self, k: int, by: float) -> np.ndarray:
        """The combinations already run that would meet the limits with this one loosened."""
        return np.flatnonzero(self._within(np.nan_to_num(self.kn.runs.margins, nan=np.inf), k, by) & np.isfinite(self.kn.runs.goal))


_LIMIT = re.compile(r"^\s*(\{[^}]+\}|[^\s<>=!]+)\s*(<=|>=|<|>)\s*([+-]?[\d.]+(?:[eE][+-]?\d+)?)\s*$")


def loosened(limit: str, scale: float) -> Optional[Dict[str, Any]]:
    """`temp < 150` one round step looser: {column, from, to, by}. The step: 1, 2 or 5 of a decimal place, about a tenth of the limit, and not
    more than a quarter of how much the column changes from run to run. None: not a column against a number."""
    m = _LIMIT.match(limit)
    if m is None:
        return None
    was = float(m.group(3))
    want = min(0.1 * abs(was), 0.25 * scale) if was else 0.1 * scale
    if not want > 0 or not math.isfinite(want):
        return None
    ten = 10.0 ** math.floor(math.log10(want) + 1e-9)
    step = next(k * ten for k in (5, 2, 1) if k * ten <= want * (1 + 1e-9))
    up = m.group(2).startswith("<")
    to = (math.floor(was / step + 1e-6) + 1) * step if up else (math.ceil(was / step - 1e-6) - 1) * step          # onto a round number, a step away at most
    if abs(to - was) < 0.5 * step:
        to += step if up else -step
    to = float(f"{to:.10g}")
    return {"column": m.group(1).strip("{}"), "from": was, "to": to, "by": abs(to - was)}
