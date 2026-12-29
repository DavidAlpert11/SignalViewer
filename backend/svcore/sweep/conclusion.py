"""SF-8, rules T - T3 (docs/dev/RUN_SWEEPS_FLOW.md): a sweep's whole conclusion, in the order one concludes - the page's
own function, the same for the command line and an agent.

    state        ok | luck (may be chance: a grey star) | none_holds | missing (runs did not come back: no star) |
                 by_scenario (no set ran in every scenario: missed.py's table instead) | no_goal
    judged_on    what a value was judged on (T3.1): the scenarios, how, and each working assumption's value (`assumed`)
    best         the best set: its values and goal, `judged` the sentence
    places       the best and up to two others in separate areas - no path of single steps that hold joins them (T2.2);
                 `separate` is "unknown" while a combination between them may not have been run. Each with what was found
                 one step away (`beside`) and how it `stands`: solid (all of it was run and holds) | edge (some does not) |
                 single (all of it was run, none holds) | unknown (not all was run; `unrun`: what would tell) |
                 nearest (inputs with no steps: the closest ones, never "solid") | null (no limit: nothing to hold)
    assumptions  each working assumption alone turning out otherwise: every place at each of its values, the one that hurts
                 the best most first
    preferred    a value wanted for other reasons (`prefer`): the best solid set that has it, and its price
    picture      the input along which the best is narrowest, and each place's line along every input (the others as they are)
    chosen       the decision as it was made, what beats it now, and all that a place is told by - of the chosen one itself:
                 `now` (`is`: the place it is, null: none of them), `assumptions`, `changes` (what would change the decision)
    table        who (chosen, best, second) x the values of the assumption that hurts most
    by_table     ready tables: each one x each scenario - measured, holding, the best

A step: the next value of an input's list with every other input the same. The list is the study's; a table alone: the
values that many sets have (those that a round near the best added between them are steps too where they were run).
Nothing is asked that was not declared: no assumption, no preferred value -> empty lists. `what_if` answers one column."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from svcore.whole import no_star
from svcore.sweep import conclude as told
from svcore.sweep.nearest import nearest, shortfall
from svcore.sweep.conclude import Space, exact, known, said, show, sure
from svcore.sweep.evaluate import Prepared, _py, answer, blank_sets, filtered_rounds, grid_of, hanging, is_ready, measured_at, prepare, with_bounds, same_value, source_of, tried_sets
from svcore.sweep.bounds import shown as bound_text
from svcore.sweep.grid import Grid
from svcore.sweep.numbers import in_order

PLACES, NEAREST = 3, 5
FRONT_PLACES = 12                     # of a whole front: so many are numbered, in the list and on the picture
NEAR = .05                                    # of a limit: what is left is little
COLUMNS = 12                                 # scenarios side by side in the small table
ALIKE = .9                                   # tables with nearly as many combinations are alike
MANY = .25                                   # a table's value is of an input's list when this share of the commonest one's sets have it
SHORT = 5                                    # scenario values said one by one


class _Beside:
    """What is one step away from every set, and the areas that hold."""

    def __init__(self, g: Grid, measured: np.ndarray, holds: np.ndarray, space: Optional[Space], blank: Optional[np.ndarray] = None):
        self.blank = blank if blank is not None else np.zeros(len(g.idx), bool)          # came back without a value: not known, and not "not run"
        measured = measured & ~self.blank
        self.g, self.measured, self.holds = g, measured, holds & measured
        n = len(g.idx)
        self.all, self.run, self.hold = (np.zeros(n, np.int64) for _ in range(3))
        self.values: List[np.ndarray] = []                # per input: its values, those of the study's list and of the table
        self.main: List[np.ndarray] = []                  # ... which are of the list
        self.next: Dict[Tuple[int, int], np.ndarray] = {}  # (input, side) -> the set one step that way (-1: none in the table)
        self.there: Dict[Tuple[int, int], np.ndarray] = {}  # ... whether there is such a step at all
        lines = told.lines_in(g)
        self.steps = np.zeros((0, 2), np.int64)
        pairs = [self.steps]
        for j, c in enumerate(g.params):
            lv = g.levels[j]
            if not g.numeric[j] or not lines.fits:
                self.values.append(np.zeros(0)); self.main.append(np.zeros(0, bool))
                continue
            listed = np.unique(np.asarray((space.values.get(c) if space else None) or [], float))
            here = ~np.isnan(lv.astype(float))[g.idx[:, j]]                # an input another design choice has: no place on its line
            v = np.unique(np.concatenate([lv.astype(float)[~np.isnan(lv.astype(float))], listed]))
            if len(listed):
                main = np.isin(v, listed)
            else:
                many = np.bincount(g.idx[:, j], minlength=len(lv))[: len(v)]          # (nothing, when there is any, is the last level)
                main = many >= MANY * many.max()
            self.values.append(v); self.main.append(main)
            pos = np.minimum(np.searchsorted(v, lv.astype(float)), max(len(v) - 1, 0))[g.idx[:, j]]
            upto = np.concatenate([[0], np.cumsum(main)])                  # of the list, below each place
            order, line = lines.along(j)
            a, b = order[:-1], order[1:]
            ok = (line[1:] == line[:-1]) & here[a] & here[b] & (upto[pos[b]] - upto[pos[a] + 1] == 0)         # nothing of the list between them
            a, b = a[ok], b[ok]
            pairs.append(np.column_stack([a, b]))
            for side, at, to, more in ((1, a, b, upto[-1] - upto[pos + 1] > 0), (-1, b, a, upto[pos] > 0)):
                nxt = np.full(n, -1, np.int64)
                nxt[at] = to
                self.next[j, side] = nxt
                there = self.there[j, side] = ((nxt >= 0) | more) & here
                got = (nxt >= 0) & measured[nxt]
                self.all += there
                self.run += got
                self.hold += got & self.holds[nxt]
        self.steps = np.concatenate(pairs)
        # inputs drawn from a range have no steps: only the closest can be told
        self.stepped = bool(len(self.steps)) or bool(space and space.values)

    def areas(self) -> Tuple[np.ndarray, np.ndarray]:
        """(per set its area, -1 when it does not hold; per area whether everything around it was run)"""
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        n = len(self.g.idx)
        e = self.steps[self.holds[self.steps].all(axis=1)]
        k, lab = connected_components(coo_matrix((np.ones(len(e), bool), (e[:, 0], e[:, 1])), shape=(n, n)), directed=False)
        lab = np.where(self.holds, lab, -1)
        closed = np.ones(k, bool)
        closed[lab[self.holds & (self.run < self.all)]] = False
        return lab, closed

    def around(self, i: int) -> List[Dict[str, Any]]:
        """Each step from set i: {input, side, value, set (None: not run)}."""
        out = []
        for (j, side), nxt in self.next.items():
            if not self.there[j, side][i]:
                continue
            t = int(nxt[i])
            v = self.values[j]
            at = int(np.searchsorted(v, float(self.g.levels[j][self.g.idx[i, j]])))
            beyond = [k for k in (range(at + 1, len(v)) if side == 1 else range(at - 1, -1, -1)) if self.main[j][k]]
            out.append({"input": self.g.params[j], "side": side, "set": t if t >= 0 and self.measured[t] else None, "lacks": t >= 0 and not self.measured[t], "blank": t >= 0 and bool(self.blank[t]),
                        "value": _py(self.g.levels[j][self.g.idx[t, j]]) if t >= 0 else _py(v[beyond[0]])})
        return out


def find_set(p: Prepared, a: Dict[str, Any], values: Dict[str, Any]) -> Optional[int]:
    """The set with these values of every input; of several tables: the one its table's name says, else the first of the ranking."""
    src = source_of(p.asked[0] if p.asked else p.df)
    m = np.ones(p.n_sets, bool)
    for c in p.params:
        if c in values:
            m &= same_value(pd.Series(a["data"][c]), values[c])
        elif c != src:
            return None
    i = np.flatnonzero(m)
    return int(i[np.argmin(np.nan_to_num(a["data"]["#rank"][i], nan=np.inf))]) if len(i) else None


class _Read:
    """An answer, ready to be asked about its sets."""

    def __init__(self, p: Prepared, a: Dict[str, Any], q: Dict[str, Any], space: Optional[Space]):
        d = a["data"]
        self.p, self.a, self.q, self.space = p, a, q, space
        src = source_of(p.asked[0] if p.asked else p.df)
        self.inputs, self.source = [c for c in p.params if c != src], src
        self.rank, self.holds = np.asarray(d["#rank"], float), d["#holds"] == 1
        self.measured = d["#complete"] == 1                # in every scenario: only such sets are compared with one another
        self.judged = self.measured                        # ... and somewhere (C4): it can be opened, chosen, taken elsewhere
        self.limits = bool(q.get("conditions"))
        goal = q.get("goal") or {}
        self.goal, self.sign = str(goal.get("column") or ""), 1.0 if goal.get("direction", "max") == "min" else -1.0
        self.y = np.asarray(d["#goal"], float) if "#goal" in d else np.full(p.n_sets, np.nan)
        if a["counts"].get("where"):
            self.judged = self.judged | (d["#judged"] == 1) | np.isfinite(self.y)
        # sets of one design choice and of another are no neighbours, and an empty input has no place on a line
        self.flat = p.n_sets <= told.MOST_SETS and not q.get("options") and not p.df[p.params].iloc[p.first_row].isna().any(axis=None)
        self.by: Optional[_Beside] = _Beside(grid_of(p), self.measured, self.holds, space, blank_sets(p, q)) if self.flat else None
        # ... but what is one step away inside its own choice is known: the choice itself the same, the inputs it has moved one at a time
        self.near = self.by if self.flat or not q.get("options") or p.n_sets > told.MOST_SETS else _Beside(grid_of(p), self.measured, self.holds, space, blank_sets(p, q))
        self.values = {c: d[c] for c in p.params}
        self.known = only_known(p, q)                       # {set: "< 0.05"}: what its goal is known to be, where that is no number
        self.others = [(str(o["column"]), f"#obj{i}") for i, o in enumerate(q.get("objectives") or []) if i and f"#obj{i}" in d]

    def set(self, i: int, but: str = "") -> Dict[str, Any]:
        return {c: _py(self.values[c][i]) for c in self.inputs if c != but}

    def table(self, i: int) -> Optional[str]:
        return str(self.values[self.source][i]) if self.source in self.values else None

    def named(self, i: int, text: str) -> str:
        """A combination said in a sentence, of several tables with the one it is from: "Kp 2, Ki 0.06 (design_A)"."""
        from svcore.sweep.naming import stem
        of = f" ({stem(str(self.table(i)))})" if self.source in self.values else ""
        return text if text.endswith(of) else text + of

    def goals(self, i: int) -> Dict[str, Any]:
        return {self.goal: _py(self.y[i]), **{c: _py(self.a["data"][k][i]) for c, k in self.others}}

    def find(self, values: Dict[str, Any]) -> Optional[int]:
        return find_set(self.p, self.a, values)

    def stands(self, i: int) -> Dict[str, Any]:
        """`_stands` - and of one that breaks a limit itself (a choice may) only that, and how many beside it meet it: nothing about it is solid, sensitive or good."""
        x = self._stands(i)
        if not self.limits or self.holds[i] or not self.a["data"]["#judged"][i] == 1:
            return x
        b = x["beside"]
        return {**x, "stands": "fails", "said": sure(b["hold"], b["run"], b["all"], b.get("blank", 0), fails=True) if b["run"] else said("fails_alone")}

    def _stands(self, i: int) -> Dict[str, Any]:
        """{stands, beside {how, hold, run, all, worst}, unrun, ends, text...}: what was found around set i."""
        by = self.near
        none: Dict[str, Any] = {"stands": None, "beside": {"how": "none", "hold": 0, "run": 0, "all": 0, "worst": None}, "unrun": [], "ends": []}
        if by is None or not self.measured[i]:            # (what is beside it was measured at another wind, or it was: no comparison)
            return {**none, "said": None}
        if not by.stepped:
            near = [k for k in _closest(by.g, i) if self.measured[k]][:NEAREST]
            if not near:
                return {**none, "said": said("alone")}
            hold = int(self.holds[near].sum())
            b = {"how": "nearest", "hold": hold, "run": len(near), "all": len(near), "worst": self._worst(near)}
            if not self.limits:                               # (nothing to meet: how much worse it gets beside it)
                return {"stands": None, "beside": b, "unrun": [], "ends": [], "said": said("nearest_worst", run=len(near), worst=b["worst"]) if len(near) > 1 and b["worst"] is not None else None}
            return {"stands": "nearest", "beside": b, "unrun": [], "ends": [],
                    "said": said("nearest", run=len(near), hold=hold) if len(near) > 1 else said("nearest_yes" if hold else "nearest_no")}
        around = by.around(i)
        run = [x["set"] for x in around if x["set"] is not None]
        k = {"hold": int(by.hold[i]), "run": int(by.run[i]), "all": int(by.all[i])}
        b = {"how": "steps", **k, "worst": self._worst(run)}
        me = self.set(i)
        unrun = [{**me, x["input"]: x["value"]} for x in around if x["set"] is None and not x["blank"]]
        blank = sum(x["lacks"] for x in around)              # they were run, and a result is missing (a crash, an empty value): not "not run"
        if blank:
            b["blank"] = blank
        ends = [{"input": by.g.params[j], "side": "high" if side == 1 else "low", "value": _py(self.values[by.g.params[j]][i])}
                for (j, side), there in by.there.items() if not there[i] and len(by.values[j]) > 1 and known(_py(self.values[by.g.params[j]][i]))]
        out = {"beside": b, "unrun": unrun, "ends": ends}
        if not k["all"]:
            return {**out, "stands": None, "said": said("alone")}
        only = [j for j in run if self.known.get(j, {}).get("column") == self.goal]
        if not self.limits and only:                      # (they were run, and are no number: never "not run")
            return {**out, "stands": None, "said": said("beside_open", k=len(only), run=k["run"], all=k["all"], then=self.known[only[0]]["text"])}
        if not self.limits:
            return {**out, "stands": None, "said": sure(0, k["run"], k["all"], blank, b["worst"], limits=False)}
        if k["run"] == k["all"]:
            how = "solid" if k["hold"] == k["all"] else "single" if not k["hold"] else "edge"
        else:                                             # (one that was run and fails is enough to say: not solid)
            how = "edge" if k["hold"] < k["run"] else "unknown"
        if how == "solid" and b["worst"] is None and not any(j in self.known for j in run):
            how = "unknown"                               # (they meet the limits; how good the worst of them is nothing says)
        return {**out, "stands": how, "said": sure(k["hold"], k["run"], k["all"], blank, b["worst"] if how == "solid" else None)}

    def _worst(self, sets: Sequence[int]) -> Optional[float]:
        v = self.y[list(sets)] * self.sign if len(sets) else np.zeros(0)
        v = v[np.isfinite(v)]
        for j in sets:                                    # (of 5.1 and "<1" the largest is 5.1; of 5.1 and ">9" nobody knows)
            if (b := self.known.get(int(j))) and b["column"] == self.goal and not (len(v) and b["below"] == (self.sign > 0) and b["x"] * self.sign <= v.max()):
                return None
        return float(v.max() * self.sign) if len(v) else None

    def rivals(self, i: int) -> Tuple[List[int], List[int]]:
        """(the combinations known only by a bound that are surely better than set i, those that may be): "<1" beside a 2 that is the smallest."""
        sure: List[int] = []
        maybe: List[int] = []
        if len(self.q.get("objectives") or []) < 2 and np.isfinite(self.y[i]):
            for j, b in self.known.items():
                if j == i or not self.measured[j] or self.limits and not self.holds[j]:
                    continue
                if b["below"] == (self.sign > 0):          # (its bound is the worst it may be)
                    (sure if b["x"] * self.sign < self.y[i] * self.sign else maybe).append(j)
                elif b["x"] * self.sign < self.y[i] * self.sign:          # (... the best it may be)
                    maybe.append(j)
        return sure, maybe

    def rival(self, i: int, n: str) -> Optional[Dict[str, Any]]:
        """That, in words: n - what set i is called in them ("*", "chosen")."""
        sure, maybe = self.rivals(i)
        of = sure or maybe
        return said("rival_sure" if sure else "rival_maybe", k=len(of), then=self.known[of[0]]["text"], n=n) if of else None

    def line(self, i: int, j: int) -> List[Dict[str, Any]]:
        """Set i with only input j moved: every value there is, those not run too (the line is broken there)."""
        by = self.by
        assert by is not None
        order, line = told.lines_in(by.g).along(j)
        at = int(np.flatnonzero(order == i)[0])
        lo, hi = int(np.searchsorted(line, line[at])), int(np.searchsorted(line, line[at], side="right"))
        there = {float(by.g.levels[j][by.g.idx[t, j]]): int(t) for t in order[lo:hi] if self.measured[t]}
        return [{"x": _py(x), "run": x in there, "goal": _finite(self.y[there[x]]) if x in there else None,           # (holds: None - no limit, or a result is missing and nobody knows)
                 "holds": bool(self.holds[there[x]]) if x in there and self.limits and not by.blank[there[x]] else None}
                for x, main in zip(by.values[j].tolist(), by.main[j]) if main or x in there]


def only_known(p: Prepared, q: Dict[str, Any]) -> Dict[int, Dict[str, Any]]:
    """{set: {column, below, x, text}} of the combinations one of whose goals is no number, only below (or above) one: they have no rank."""
    out: Dict[int, Dict[str, Any]] = {}
    goal = q.get("goal") or {}
    for o in [goal, *(q.get("objectives") or [])[1:]]:
        col, up, judge = o.get("column"), o.get("direction", "max") != "min", o.get("judge") or goal.get("judge")
        at = hanging(p, col, up, judge) if col else None
        if at is None:
            continue
        v, sign = with_bounds(p, str(col), up, judge), p.open[str(col)]
        for i in np.flatnonzero(at).tolist():
            own = sign[p.set_id == i]
            if i not in out and np.isfinite(v[i]):
                out[i] = {"column": str(col), "below": bool((own <= 0).all()), "x": float(v[i]), "text": bound_text(max(own.tolist(), key=abs), float(v[i]))}
    return out


def _finite(x: Any) -> Optional[float]:
    return float(x) if np.isfinite(x) else None


def _closest(g: Grid, i: int) -> List[int]:
    """The nearest sets by the numbers, each over its own span; a choice of words the same."""
    far = np.zeros(len(g.idx))
    for j, c in enumerate(g.params):
        if g.numeric[j]:
            v = g.levels[j].astype(float)
            full = v[~np.isnan(v)]
            span = float(full[-1] - full[0]) if len(full) else 0.0
            step = v[g.idx[:, j]] - v[g.idx[i, j]]
            if span > 0:
                far += np.where(g.idx[:, j] == g.idx[i, j], 0.0, np.where(np.isnan(step), np.inf, step / span)) ** 2      # (nothing beside nothing is the same place)
        else:
            far[g.idx[:, j] != g.idx[i, j]] = np.inf
    far[i] = np.inf
    return [int(k) for k in np.argsort(far, kind="stable")[:NEAREST * 4] if np.isfinite(far[k])]


def _set(values: Dict[str, Any]) -> str:
    return ", ".join(f"{k} = {exact(v)}" for k, v in values.items() if known(v))


# ------------------------------------------------------------------ the parts

def _judged_on(r: _Read, assumes: Dict[str, Any], every: Prepared) -> Dict[str, Any]:
    goal = r.q.get("goal") or {}
    scen = []
    for c in r.p.holds:
        if c in assumes and assumes[c] is not None:
            continue
        v = pd.unique(r.p.df[c].dropna())
        scen.append({"column": c, "values": sorted((_py(x) for x in v), key=in_order) if len(v) <= 200 else None, "n": int(len(v))})
    return {"judge": goal.get("judge") or "worst", "scenarios": scen, "combos": int(r.p.n_combos), "repeats": _repeats(r, str(goal.get("judge") or "worst")),
            "assumed": [{"column": c, "value": _py(v), "values": _values(every, c)} for c, v in assumes.items()]}


def _repeats(r: _Read, judge: str) -> Optional[Dict[str, Any]]:
    """Several runs of one combination in the same scenario (repeats, or runs that differ only by a column that is not used): how many, and which of
    them counts - {n, said}. None: one each, or the samples of a Monte Carlo, which are told as such."""
    p = r.p
    if not len(p.df) or p.mc is not None and not p.mc.silent:
        return None
    n = np.unique(p.set_id * max(p.n_combos, 1) + p.combo_id, return_counts=True)[1]
    k = int(n.max())
    if k < 2:
        return None
    each = int(n.min()) == k
    return {"n": k, "each": each, "said": said(("repeats" if each else "repeats_upto") if judge == "worst" else "repeats_by" if each else "repeats_by_upto", k=k, **({} if judge == "worst" else {"judge": judge}))}


def _values(p: Prepared, c: str) -> List[Any]:
    return sorted((_py(x) for x in pd.unique(p.df[c].dropna())), key=in_order)


def _judged(r: _Read, on: Dict[str, Any], i: int) -> Dict[str, Any]:
    over = [f"{s['column']} = {', '.join(map(exact, s['values']))}" if s["values"] and s["n"] <= SHORT else f"{s['column']} ({s['n']})"
            for s in on["scenarios"] if s["n"] > 1]
    # with one value a scenario is no "worst of": it is what the best was measured at
    with_ = [f"{s['column']} {exact(s['values'][0])}" for s in on["scenarios"] if s["n"] == 1 and s["values"]] \
        + [f"{x['column']} {exact(x['value'])}" for x in on["assumed"] if x["value"] is not None]
    a: Dict[str, Any] = {"goal": r.goal, "then": _py(r.y[i])}
    if over:
        a["judge"] = on["judge"]
        k = int(r.a["data"]["#covered"][i])
        if k < on["combos"]:
            return said("judged_some", **a, k=k, n=on["combos"])
        one = [s for s in on["scenarios"] if s["n"] > 1]
        if on["judge"] == "worst" and len(one) == 1 and one[0]["values"] and one[0]["n"] <= SHORT:      # said as one says it: the worst wind of 0 and 5
            del a["judge"]
            a.update(col=one[0]["column"], among=one[0]["values"], **({"assumed": ", ".join(with_)} if with_ else {}))
            return said("judged_worst" + ("_with" if with_ else ""), **a)
        a["over"] = " × ".join(over)
    if with_:
        a["assumed"] = ", ".join(with_)
    return said("judged" + ("_over" if over else "") + ("_with" if with_ else ""), **a)


def _places(r: _Read, best: int) -> List[Dict[str, Any]]:
    d = r.a["data"]
    if r.q.get("rankBy") == "pareto" and "#pareto" in d and "#apart" not in d and np.asarray(d["#pareto"])[best] == 1:
        # the whole front is what was asked for: its combinations are the places, not the best of each area
        front = np.flatnonzero((np.asarray(d["#pareto"]) == 1) & np.isfinite(r.rank))
        order = [best, *(int(i) for i in front[np.argsort(r.rank[front], kind="stable")] if i != best)]
        return [{**_place(r, i, n), "separate": None, "area": None} for n, i in enumerate(order[:FRONT_PLACES], 1)]
    at: List[Tuple[int, Optional[str], Optional[int]]] = [(best, None, None)]
    if r.by is not None and r.by.stepped and r.limits and r.holds[best]:
        lab, closed = r.by.areas()
        size = np.bincount(lab[lab >= 0], minlength=len(closed))
        at = [(best, None, int(size[lab[best]]))]
        ranked = np.flatnonzero(np.isfinite(r.rank) & (lab >= 0) & (lab != lab[best]))
        ranked = ranked[np.argsort(r.rank[ranked], kind="stable")]
        _, first = np.unique(lab[ranked], return_index=True)
        for i in ranked[np.sort(first)][:PLACES - 1]:
            at.append((int(i), "yes" if closed[lab[best]] or closed[lab[i]] else "unknown", int(size[lab[i]])))
    return [{**_place(r, i, n), "separate": separate, "area": area} for n, (i, separate, area) in enumerate(at, 1)]


def _measured(r: _Read, i: int) -> Dict[str, Any]:
    at = measured_at(r.p, i)
    whole = bool(r.measured[i])
    return {"all": whole, "k": len(at), "n": int(r.p.n_combos), "at": at if not whole else [],
            "said": None if whole or not at else said("measured_only", at="; ".join(_set(x) for x in at[:SHORT]) + (" …" if len(at) > SHORT else ""))}


def _limits(r: Any, i: int) -> List[Dict[str, Any]]:
    """(r: what has the answer `a` of a question `q`.) Each limit with the set's own value and what is left to it; `near`: at most 5 % of the limit is left."""
    out = []
    bounds = {m["condition"]: m.get("bounds") or {} for m in r.a["columns"] if m.get("part") == "worst"}
    for k, c in enumerate(r.q.get("conditions") or []):
        v, m, lim = r.a["data"][f"#c{k}.worst"][i], r.a["data"][f"#c{k}.margin"][i], c.get("value")
        if c.get("in") is not None or not np.isfinite(v) or not np.isfinite(m) or not isinstance(lim, (int, float)):
            continue
        least, left = c.get("op") in (">=", ">"), float(m)
        near = 0 <= left <= NEAR * abs(float(lim))
        code = ("limit_broken" + ("_least" if least else "")) if left < 0 else f"limit_{'near' if near else 'at'}_{'least' if least else 'most'}"
        out.append({"label": r.a["conditions"][k]["label"], "column": c.get("column"), "op": c.get("op"), "limit": lim, "value": _py(v), **({"shown": only} if (only := bounds[k].get(str(i))) else {}), "left": left,
                    "pct": 100.0 * left / abs(float(lim)) if lim else None, "near": near, "said": said(code, column=c.get("column"), then=only or _py(v), limit=lim, left=abs(left))})
    return out


def _place(r: _Read, i: int, n: int) -> Dict[str, Any]:
    s = r.stands(i)
    return {"n": n, "star": n == 1, "set": int(i), "values": r.set(i), "goal": _py(r.y[i]), "goals": r.goals(i), "holds": bool(r.holds[i]) if r.limits else None,
            "rank": int(r.rank[i]) if np.isfinite(r.rank[i]) else None, "table": r.table(i), "measured": _measured(r, i), "limits": _limits(r, i), "assume": [], **s, "unrun_runs": len(s["unrun"]) * max(1, r.p.n_combos)}


def _under(every: Prepared, q: Dict[str, Any], sets: List[Dict[str, Any]], fixed: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The question asked of these sets alone where `fixed` columns have these values: {run, goal, holds, goals} for each."""
    df = every.df
    here = np.ones(len(df), bool)
    for c, v in fixed.items():
        here &= same_value(df[c], v)
    if every.back is not None:
        here &= every.back                                # a run that gave no result says nothing here
    # what it must have a result in: every scenario of the study beside the fixed ones - also one where every run crashed
    others = [h for h in every.holds if h not in fixed]
    combos = len(np.unique(every.combo_id[here])) if is_ready(every) else max(1, len(df[others].drop_duplicates())) if others else 1
    first = df.iloc[every.first_row]
    own = [c for c in every.params if all(c in s for s in sets)]
    want = np.zeros(every.n_sets, bool)
    at: List[Optional[int]] = []
    for s in sets:
        m = np.ones(every.n_sets, bool)
        for c in own:
            m &= same_value(first[c], s[c])
        i = np.flatnonzero(m)
        want[i] = True
        at.append(int(i[0]) if len(i) else None)
    rows = np.flatnonzero(here & want[every.set_id])
    none: Dict[str, Any] = {"run": False, "goal": None, "holds": None, "goals": {}}
    if not len(rows):
        return [none for _ in sets]
    seed = every.mc.column if every.mc is not None and not every.mc.silent else None
    ask: Dict[str, Any] = {**{k: q[k] for k in ("goal", "conditions", "combine", "objectives", "options") if q.get(k)},
                           "roles": {**{c: "param" for c in every.params}, **{c: "hold" for c in every.holds}, **{c: "output" for c in every.outputs},
                                     **({seed: "mc_seed"} if seed else {})},
                           "derived": [d for d in q.get("derived") or [] if d.get("kind") == "set"], "_also": True}
    if every.mc is not None:
        ask["monteCarlo"] = {"statistic": every.mc.statistic, "chance": every.mc.chance}
    sub = df.iloc[rows].reset_index(drop=True)
    p = prepare(sub, ask)
    a = answer(p, ask)
    d = a["data"]
    of = {int(every.set_id[rows[r]]): k for k, r in enumerate(p.first_row)}
    enough = p.covered >= combos if not (every.counting is not None and every.counting.partial_ok) else p.covered > 0
    blank = blank_sets(p, ask)
    out = []
    over = [(c, d[f"#c{n}.worst"], d[f"#c{n}.margin"], label) for n, (c, label) in enumerate(zip(ask.get("conditions") or [], (x["label"] for x in a["conditions"])))]
    for s_ in at:
        k = of.get(s_) if s_ is not None else None
        if k is None or not enough[k] or blank[k]:       # (no result, or one without the value: neither holds nor breaks)
            out.append(none)
            continue
        goals = {str((q.get("goal") or {}).get("column")): _py(d["#goal"][k])}
        goals.update({str(o["column"]): _py(d[f"#obj{n}"][k]) for n, o in enumerate(q.get("objectives") or []) if n and f"#obj{n}" in d})
        out.append({"run": True, "goal": _py(d["#goal"][k]), "holds": bool(d["#holds"][k] == 1) if q.get("conditions") else None, "goals": goals})
        if out[-1]["holds"] is False:
            broken = [{"column": c.get("column"), "op": c.get("op"), "limit": c.get("value"), "value": _py(w[k])} for c, w, m, _ in over if m[k] < 0]
            out[-1]["broken"] = broken or [{"label": x[3]} for x in over if x[0].get("mode") in ("atLeast", "share")]
            out[-1]["by"] = (out_of(str((q.get("goal") or {}).get("column")), len(q.get("objectives") or []) > 1, out[-1]["broken"]) or {}).get("items")
    return out


def out_of(goal: str, several: bool, broken: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """What to say of the limits that are broken where it is not the goal's own "at most": {items: each result, its value and its limit, once -
    the worst there}. None: the goal's number, "over the limit", says it all."""
    worst: Dict[Any, Dict[str, Any]] = {}
    for x in broken:
        k = (x.get("column"), x.get("op"), x.get("limit"), x.get("label"))
        if k not in worst or "value" in x and (x["value"] - worst[k]["value"]) * (-1 if str(x["op"]).startswith(">") else 1) > 0:
            worst[k] = x
    if not worst or not several and all(c == goal and str(op).startswith("<") for c, op, *_ in worst):
        return None
    return {"items": [said("out_other", label=x["label"]) if "label" in x else said("out_least" if str(x["op"]).startswith(">") else "out_most", column=x["column"], then=x["value"], limit=x["limit"])
                      for x in worst.values()]}


def _name(x: Dict[str, Any]) -> Any:
    """How a sentence names a shown combination: the star, its number, or the mark of the chosen one."""
    return "*" if x["star"] else x["n"]


def _assumption(r: _Read, every: Prepared, assumes: Dict[str, Any], shown: List[Dict[str, Any]], c: str, only: Optional[Any] = None,
                pic: Optional[int] = None) -> Dict[str, Any]:
    """What is shown (the places, then the chosen one when it is none of them) where column c alone has another value, the
    other assumptions as they are. `hurts`: the value that breaks most of them, else that worsens one the most; the sentence
    is about the chosen one when it breaks, else the star, else the one it hurts most."""
    held = {k: v for k, v in assumes.items() if k != c and v is not None}
    now = assumes.get(c)
    sets = [x["values"] for x in shown]
    vals = [only] if only is not None else [v for v in _values(every, c) if now is None or not same_value(pd.Series([v]), now)[0]]
    at = [(_py(v), _under(every, r.q, sets, {**held, c: v})) for v in vals]
    mine = next((k for k, x in enumerate(shown) if x.get("chosen")), None)        # the chosen one, a place or not
    rows = [{"value": v, "places": [g for x, g in zip(shown, got) if x["n"] != "chosen"], "chosen": got[mine] if mine is not None else None} for v, got in at]
    out: Dict[str, Any] = {"column": c, "assumed": _py(now), "values": rows, "hurts": None, "damage": [0, 0.0], "other": None, "lines": [], "chosen_line": None,
                           "other_said": None, "each": []}
    if not any(g["run"] for _, got in at for g in got):
        return {**out, "said": said("assume_unrun", column=c)}

    def bad(k: int, g: Dict[str, Any]) -> Tuple[int, float]:
        return int(g["holds"] is False), (g["goal"] - shown[k]["goal"]) * r.sign if g["goal"] is not None and shown[k]["goal"] is not None else 0.0

    def hurt(got: List[Dict[str, Any]]) -> Tuple[int, float]:
        b = [bad(k, g) for k, g in enumerate(got) if g["run"]]
        return sum(x[0] for x in b), max((x[1] for x in b), default=-np.inf)
    value, got = max(at, key=lambda x: hurt(x[1]))
    fails, more = hurt(got)
    out["damage"] = [fails, more]
    if only is None and not fails and more <= 0:
        return {**out, "said": said("assume_fine", column=c)}
    ran = [k for k, g in enumerate(got) if g["run"]]
    k = max(ran, key=lambda k: (bad(k, got[k])[0], bool(fails) and (2 if k == mine else shown[k]["star"]), bad(k, got[k])[1]))

    def one(k: int) -> Dict[str, Any]:
        g = got[k]
        if not g["run"]:
            return said("assume_unrun_at", column=c, value=value, n=_name(shown[k]))
        return _at_value(r, "assume_breaks" if g["holds"] is False else "assume_worse" if r.limits else "assume_plain", g, column=c, value=value, n=_name(shown[k]))
    out.update(hurts=value, said=one(k), each=[one(n) for n in range(len(shown))])
    then = got[k]
    # another one that suffers less there - and never one steered to without how it stands (T3.6)
    better = [n for n in ran if n != k and got[n]["holds"] is not False and got[n]["goal"] is not None and (then["holds"] is False or (got[n]["goal"] - then["goal"]) * r.sign < 0)]
    if better:
        n = min(better, key=lambda n: got[n]["goal"] * r.sign)
        how = shown[n]["stands"]
        out["other"] = {"n": shown[n]["n"], "goal": got[n]["goal"], "stands": how}
        out["other_said"] = said("assume_other" + ("_" + how if how in ("solid", "single") else ""), n=_name(shown[n]), then=_nums(got[n]["goals"]) if r.others else got[n]["goal"])
    if pic is not None and r.by is not None:              # the evidence: the same lines, at that value
        name = r.by.g.params[pic]
        for n, x in enumerate(shown):
            pts = r.line(x["set"], pic)
            there = _under(every, r.q, [{**x["values"], name: q["x"]} for q in pts], {**held, c: value})
            line = [{"x": q["x"], **{k: g[k] for k in ("run", "goal", "holds")}} for q, g in zip(pts, there)]
            if x["n"] != "chosen":
                out["lines"].append({"n": x["n"], "points": line})
            if n == mine:
                out["chosen_line"] = line
    return out


def _at_of(left: List[Dict[str, Any]]) -> str:
    return "; ".join(f"{x['column']} {', '.join(exact(v) for v in x['at'])}" for x in left if x["at"])


def _nums(goals: Dict[str, Any]) -> str:
    """Several goals: "energy 1.64, settling_time 0.314" - what one of them alone costs is not what it costs."""
    from svcore.sweep.boss_page import number
    return ", ".join(f"{c} {number(v)}" for c, v in goals.items() if v is not None)


def _at_value(r: _Read, code: str, g: Dict[str, Any], **args: Any) -> Dict[str, Any]:
    """What one gives at another value of a column: its goal - of several goals each one's number; where a limit is broken, by what."""
    if code == "assume_breaks" and g.get("by"):
        told_ = {x["args"].get("column") for x in g["by"]}
        rest = [said("h_val", goal=c, then=v) for c, v in g["goals"].items() if v is not None and c not in told_] if r.others else []
        return said("assume_breaks_by", goal=r.goal, then=g["goal"], items=[*g["by"], *rest], **args)
    return said(code + "_many", now=_nums(g["goals"]), **args) if r.others else said(code, goal=r.goal, then=g["goal"], **args)


def _preferred(r: _Read, best: int, c: str, v: Any, pic: Optional[int] = None) -> Dict[str, Any]:
    """The best solid set that has this value, and what it costs beside the best."""
    base: Dict[str, Any] = {"column": c, "value": _py(v), "values": None, "goal": None, "holds": None, "stands": None, "price": None, "pct": None, "line": None, "cost_said": None, "place": None, "apart": None}
    if c not in r.inputs and c != r.source:               # (of several tables: the best of one of them)
        return {**base, "said": said("prefer_not_input", column=c)}
    from svcore.sweep.naming import stem
    from svcore.sweep.shape import left_at, unused_in
    name, v_ = ("table", stem(v)) if c == r.source else (c, v)
    have = same_value(pd.Series(r.values[c]), v) & r.measured
    at_v = same_value(pd.Series(r.values[c]), v)
    if at_v.any() and not (at_v & (r.a["data"]["#judged"] == 1)).any() and r.limits:
        return {**base, "said": said("prefer_no_result", column=name, value=v_)}
    if not have.any():
        return {**base, "said": said("prefer_unrun", column=name, value=v_)}
    fit = np.flatnonzero(have & np.isfinite(r.rank))
    if not len(fit):
        # (which of them were run, and fail - never "nothing meets the limits then" of values nobody tried)
        n, k = int((at_v & (r.a["data"]["#judged"] == 1)).sum()), int((at_v & (r.a["data"]["#judged"] != 1)).sum())
        return {**base, "holds": False, "said": said("prefer_none_open" if k else "prefer_none", n=n, column=name, value=v_, **({"k": k} if k else {}))}
    fit = fit[np.argsort(r.rank[fit], kind="stable")]
    solid = fit
    if r.limits and r.by is not None and r.by.stepped:
        solid = fit[(r.by.all[fit] > 0) & (r.by.hold[fit] == r.by.all[fit])]
    judged = r.limits and r.by is not None and r.by.stepped
    # the best of a table, or of a design choice, is the one *Design choices* and the report name: the first of its ranking, solid or not
    judged = judged and c != r.source and c != (r.q.get("options") or {}).get("column")
    if have[best]:
        i, code = best, "prefer_is"
    elif not judged:
        i, code = int(fit[0]), "prefer_best"
    else:
        i, code = (int(solid[0]), "prefer_solid") if len(solid) else (int(fit[0]), "prefer_thin")
    price = float((r.y[i] - r.y[best]) * r.sign)
    b = abs(float(r.y[best]))
    s = r.stands(i)
    # what is not taken into account may be what differs: its price is then no price
    here, there = (left_at(r.p, unused_in(r.p), k) for k in (i, best))
    apart = None if [x["at"] for x in here] == [x["at"] for x in there] else {"at": _at_of(here), "best": _at_of(there)}
    return {**base, "values": r.set(i), "set": i, "apart": apart, "place": _place(r, i, 0), "goal": _py(r.y[i]), "goals": r.goals(i), "holds": bool(r.holds[i]) if r.limits else None, "stands": s["stands"],
            "beside": s["beside"], "stands_said": s["said"], "price": None if apart or r.others else price, "pct": 100 * price / b if b > 1e-12 and not apart and not r.others else None,
            "line": r.line(i, pic) if pic is not None else None,
            "said": said(code, column=name, value=v_, set=_set(r.set(i, c)) if c == r.source else r.named(i, _set(r.set(i, c))), goal=r.goal, then=_py(r.y[i])),
            "cost_said": None if i == best else said("prefer_apart", at=apart["at"], was=apart["best"]) if apart else said("prefer_goals", now=_nums(r.goals(i)), was=_nums(r.goals(best))) if r.others else said("prefer_cost", price=price, goal=r.goal) if price > 1e-12 else said("prefer_free", goal=r.goal)}


def _narrow(r: _Read, i: int, j: int) -> Tuple[float, float]:
    """How narrow set i stands along input j, by the worse of the steps beside it that were run: how much of its room to the
    nearest limit that one step takes (1 and more: it breaks it), then how much worse the goal is. The largest is the input
    to look at. The room, not how many steps still hold: a step from 13 to 29 under a limit of 30 is narrower than two of 4."""
    room, worse = 0.0, 0.0
    by = r.by
    assert by is not None
    for x in by.around(i):
        t = x["set"]
        if x["input"] != by.g.params[j] or t is None:
            continue
        d = float((r.y[t] - r.y[i]) * r.sign)
        worse = max(worse, d if np.isfinite(d) else 0.0)
        if r.limits and not r.holds[t]:
            room = max(room, 1.0)
        for k in range(len(r.q.get("conditions") or [])):
            m = r.a["data"][f"#c{k}.margin"]
            if np.isfinite(m[i]) and np.isfinite(m[t]) and m[t] < m[i] and m[i] >= 0:
                room = max(room, float((m[i] - m[t]) / m[i]) if m[i] > 0 else np.inf)
    return room, worse


def _picture(r: _Read, shown: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """T2.9, T3.3 - 4, W: per input, each place's line; `input`: the one along which the best is narrowest (the chosen one:
    `chosen_input`), so that "solid" is never read off the input where it is wide. `chosen`: the chosen one's own lines."""
    objs = [str(o["column"]) for o in r.q.get("objectives") or []] or [r.goal]
    out: Dict[str, Any] = {"kind": "one" if len(objs) < 2 else "two" if len(objs) == 2 else "many", "goals": objs, "input": None, "lines": {}, "title": [],
                           "chosen": None, "chosen_input": None, "chosen_title": None, "inputs": {},
                           "limits": [{"column": c["column"], "op": c["op"], "value": c["value"]} for c in r.q.get("conditions") or []
                                      if c.get("column") in objs and c.get("in") is None]}
    by = r.by
    if by is None or not by.stepped:
        # no steps to go along (or design choices): the first input whose numbers the one it is about has - of another choice it has none
        for x in shown:
            c = next((c for c in r.inputs if isinstance(_py(r.values[c][x["set"]]), (int, float)) and known(_py(r.values[c][x["set"]])) and pd.Series(r.values[c]).nunique() > 1), None)
            if x["star"]:
                out["input"] = c
            if x.get("chosen"):
                out["chosen_input"] = c
        return out
    js = [j for j, c in enumerate(by.g.params) if by.g.numeric[j] and len(by.values[j]) > 1 and c in r.inputs]
    if not js:
        return out
    for x in shown:
        lines = {by.g.params[j]: r.line(x["set"], j) for j in js}
        if x["n"] != "chosen":
            for c, pts in lines.items():
                out["lines"].setdefault(c, []).append({"n": x["n"], "points": pts})
        some = [j for j in js if sum(q["run"] for q in lines[by.g.params[j]]) > 1]
        first = by.g.params[max(some, key=lambda j: _narrow(r, x["set"], j))] if some else None
        if x["star"]:
            out["input"] = first
        if x.get("chosen"):
            out["chosen"], out["chosen_input"] = lines, first
    for j in js:                                          # O1: an input's title, axis and marks are one object - never put together from two
        c = by.g.params[j]
        out["inputs"][c] = {"title": [t for t in (_titled(r, x, c) for x in shown) if t] if r.limits else [],
                            "lines": [{"n": _name(x), "star": x["star"], "chosen": bool(x.get("chosen")), "x": x["values"][c], "goal": x["goal"], "points": r.line(x["set"], j)} for x in shown]}
    if out["input"] and r.limits:
        for x in shown:
            t = _titled(r, x, out["input"])
            if t and x["n"] != "chosen":
                out["title"].append(t)
            if x.get("chosen"):
                out["chosen_title"] = t
    return out


def _titled(r: _Read, x: Dict[str, Any], c: str) -> Optional[Dict[str, Any]]:
    by = r.by
    assert by is not None
    if x["holds"] is False:                               # (a choice that breaks the limit is good nowhere)
        return None
    value = x["values"][c]
    near = [s["set"] for s in by.around(x["set"]) if s["input"] == c]
    pts = [q for q in r.line(x["set"], by.g.params.index(c)) if q["x"] != value]
    if near and all(s is not None and r.holds[s] for s in near):
        return said("pic_stays", n=_name(x), input=c)
    if pts and all(q["run"] and q["holds"] is False for q in pts):            # (every other value was run, and fails)
        return said("pic_only", n=_name(x), input=c, value=value)
    if near and all(s is not None and not r.holds[s] for s in near):
        return said("pic_alone", n=_name(x), input=c, value=value)
    return None


def _away(r: _Read, c: Dict[str, Any], i: Optional[int] = None) -> Tuple[str, Dict[str, Any], Dict[str, Any]]:
    """Where a combination is that is not among those counted now: (state, what is out, the sentence).
        round_off {rounds} | table_off {tables}: a tick brings it back; left_out: *Keep runs where*, left out by hand; no_result;
        inputs {columns}: chosen before these inputs were there; not_in_table: its rows are gone; not_run"""
    from svcore import counted
    p, values = r.p, c["set"]
    if i is not None:                                     # it is counted, and lacks results
        k = int(r.a["data"]["#covered"][i])
        return "no_result", {}, said("gone_part", k=k, of=int(p.n_combos)) if k else said("gone_result")
    trail = p.trail
    assert trail is not None
    raw = trail.raw
    have = [x for x in r.inputs if x in raw.columns and x in values]
    m = np.ones(len(raw), bool) if have else np.zeros(len(raw), bool)
    for x in have:
        m &= same_value(raw[x], values[x])
    if r.source and c.get("table"):
        m &= (raw[r.source].astype(str) == str(c["table"])).to_numpy()
    if not m.any():
        return ("not_in_table", {}, said("gone_table_any")) if c.get("goal") is not None else ("not_run", {}, said("gone_never"))
    new = [x for x in r.inputs if x not in values]
    if new:
        return "inputs", {"columns": new}, said("gone_inputs", columns=new)
    why, rounds = trail.why.to_numpy()[m].astype(str), counted.round_numbers(raw)[m]
    cnt = p.counting
    if cnt is not None:
        off = set(cnt.skipped) | (filtered_rounds(p, r.q)[0] if filtered_rounds(p, r.q)[1] else set())
        out = sorted({int(k) for k in rounds if k in off})
        if out:
            return "round_off", {"rounds": out}, said("gone_round" if len(out) == 1 else "gone_rounds", among=out)
    src = source_of(raw)
    if (why == "-").any() and src is not None:
        ids = list(dict.fromkeys(raw[src][m & (trail.why == "-").to_numpy()].dropna().astype(str)))
        names = {x.id: x.name for x in cnt.ready} if cnt is not None else {}
        if ids:
            return "table_off", {"tables": ids}, said("gone_table", list=", ".join(names.get(x, x) for x in ids))
    return "left_out", {}, said("gone_left")


def _chosen(r: _Read, best: Optional[int], c: Any, places: List[Dict[str, Any]], on: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """(the decision (`{set, why, when, goal, best}`: the study's `chosen`), what is better now than all that was known then;
    the chosen one as a place is told - marked in `places` when it is one of them)."""
    if not isinstance(c, dict) or not isinstance(c.get("set"), dict):
        return None, None
    out: Dict[str, Any] = {**{k: c.get(k) for k in ("set", "why", "when", "goal", "best", "table")}, "why": str(c.get("why") or ""), "now": None, "beaten_by": None, "state": "counted", "out": None,
                           "assumptions": [], "changes": {"state": None, "said": []}, "why_not": None}
    i = r.find({**c["set"], **({r.source: c["table"]} if r.source and c.get("table") else {})})
    if i is None or not r.judged[i]:
        state, args, text = _away(r, c, i)
        return {**out, "state": state, "out": args, "said": text}, None
    x = next((x for x in places if x["set"] == i), None)
    if x is None:
        x = {**_place(r, i, 0), "n": "chosen", "star": False, "separate": None, "area": None}
    x["chosen"] = True
    out["now"] = {**{k: v for k, v in x.items() if k not in ("n", "star", "chosen")}, "is": x["n"] if x["n"] != "chosen" else None, "judged": _judged(r, on, i)}
    if best is not None and best != i:
        was = (c.get("best") or {}).get("set")
        known = [v for v in (r.y[i], (c.get("best") or {}).get("goal")) if isinstance(v, (int, float, np.floating)) and np.isfinite(v)]
        news = not isinstance(was, dict) or r.find(was) != best          # (the best of that day was passed over on purpose)
        if news and known and r.y[best] * r.sign < min(v * r.sign for v in known) - 1e-12:
            out["beaten_by"] = {"values": r.set(best), "goal": _py(r.y[best]), "set": best}
    if r.limits and not r.holds[i]:
        return {**out, "said": said("chosen_fails")}, x
    if out["beaten_by"] and best is not None:
        return {**out, "said": said("chosen_beaten", set=r.named(int(best), _set(out["beaten_by"]["values"])), goal=r.goal, then=out["beaten_by"]["goal"], now=_py(r.y[i]))}, x
    if rival := r.rival(i, "chosen"):
        return {**out, "said": rival}, x
    return {**out, "said": said("chosen_stands")}, x


def _changes(r: _Read, x: Dict[str, Any], assumptions: List[Dict[str, Any]]) -> Dict[str, Any]:
    """W2, what would change the decision, by the chosen one's own runs: {state: breaks | unknown | none | fails | null (no
    limit), said}. `none` - nothing that was tried - only when every other value of each assumption and every step beside it
    was run, and holds."""
    if not r.limits:
        return {"state": None, "said": []}
    if not x["holds"]:
        return {"state": "fails", "said": [said("chosen_fails")]}
    breaks, open_ = [], []
    for a in assumptions:
        for v in a["values"]:
            g = v["chosen"]
            if g["run"] and g["holds"] is False:
                breaks.append(_at_value(r, "assume_breaks", g, column=a["column"], value=v["value"], n="chosen"))
        lost = [f"{a['column']} = {exact(v['value'])}" for v in a["values"] if not v["chosen"]["run"]]
        if lost:
            open_.append(said("change_unrun_at", at=", ".join(lost)))
    b = x["beside"]
    if b["how"] == "steps" and b["all"] and r.near is not None:
        bad = [f"{s['input']} = {exact(s['value'])}" for s in r.near.around(x["set"]) if s["set"] is not None and not r.holds[s["set"]]]
        if bad:
            breaks.append(said("change_beside", items=[said("at_or" if k else "at_one", at=x) for k, x in enumerate(bad)]))
        away = b.get("blank", 0)
        if away:
            open_.append(said("change_blank_beside", k=away, all=b["all"]))
        if b["run"] + away < b["all"]:
            open_.append(said("change_unrun_beside" if b["all"] > 1 else "change_unrun_only", n=b["all"] - b["run"] - away, all=b["all"]))
    else:
        open_.append(said("change_no_steps"))
    if breaks or open_:
        return {"state": "breaks" if breaks else "unknown", "said": [*breaks, *open_]}
    cols = [a["column"] for a in assumptions if a["values"]]
    code = "change_none_beside" if not cols else "change_none" if len(cols) == 1 else "change_none_many"
    return {"state": "none", "said": [said(code, all=b["all"], **({"columns": cols} if cols else {}))]}


def _own(r: _Read, a: Dict[str, Any], x: Dict[str, Any], cells: List[Tuple[Any, Dict[str, Any]]]) -> Dict[str, Any]:
    """T1: a combination's own sentence about an assumption, from its own row: where it breaks, or that it holds at all that was
    run and what it gives there at worst."""
    ran = [(v, g) for v, g in cells if g["run"]]
    at = {"column": a["column"], "n": _name(x) if x["n"] else "it", "goal": r.goal}
    if not ran:
        return said("own_unrun", column=a["column"], n=at["n"])
    bad = [(v, g) for v, g in ran if g["holds"] is False]
    of = bad or ran
    y = [g["goal"] for _, g in of if g["goal"] is not None]
    if bad and (by := out_of(r.goal, bool(r.others), [b for _, g in bad for b in g.get("broken") or []])):
        return said("own_breaks_by", **at, among=[v for v, _ in bad], then=max(y, key=lambda v: v * r.sign) if y else None, **by)
    return said("own_breaks" if bad else "own_holds" if r.limits else "own_gives", **at, among=[v for v, _ in of], then=max(y, key=lambda v: v * r.sign) if y else None)


def _lead(r: _Read, places: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """O9: the best is not solid and a solid one exists: both, with their numbers and what the solid one costs. It becomes a
    place when it is none (`separate`: "no" - of an area told already)."""
    by, star = r.by, places[0]
    if len(r.q.get("objectives") or []) >= 2 or r.q.get("robust"):         # (the first of such a ranking is not "the lowest")
        return None
    if by is None or not by.stepped or not r.limits or star["stands"] not in ("edge", "single", "unknown"):
        return None
    fit = np.flatnonzero(np.isfinite(r.rank) & r.measured & (by.all > 0) & (by.hold == by.all))
    if not len(fit):
        return None
    i = int(fit[np.argmin(r.rank[fit])])
    x = next((x for x in places if x["set"] == i), None)
    if x is None:
        lab, closed = by.areas()
        mine = [lab[y["set"]] for y in places]
        x = {**_place(r, i, len(places) + 1), "separate": "no" if lab[i] in mine else "yes" if closed[lab[i]] else "unknown", "area": int((lab == lab[i]).sum())}
        places.append(x)
    cost = float((r.y[i] - r.y[star["set"]]) * r.sign)
    b = abs(float(r.y[star["set"]]))
    code = "lead_free" if cost <= 1e-12 else "lead_min" if r.sign > 0 else "lead_max"
    return {"best": star, "solid": x, "cost": cost, "pct": 100 * cost / b if b > 1e-12 else None,
            "said": said(code, goal=r.goal, then=star["goal"], how=star["stands"], set=r.named(star["set"], _set(star["values"])), then2=x["goal"], set2=r.named(x["set"], _set(x["values"])), cost=cost)}


def _why_not(r: _Read, star: Dict[str, Any], mine: Dict[str, Any], prefer: Dict[str, Any], assumptions: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """T8: what the numbers say against the best where the chosen one does better: how it stands, a preferred value it does not
    have, an assumption it breaks at. None: nothing - then nothing is said for the user."""
    why = []
    if r.by is not None and mine["stands"] == "solid" and star["stands"] in ("edge", "single"):
        bad = list(dict.fromkeys(s["input"] for s in r.by.around(star["set"]) if s["set"] is not None and not r.holds[s["set"]]))
        why.append(said("why_single") if star["stands"] == "single" else said("why_edge", among=bad))
    for c, v in prefer.items():
        if c in r.inputs and same_value(pd.Series([mine["values"][c]]), v)[0] and not same_value(pd.Series([star["values"][c]]), v)[0]:
            why.append(said("why_prefer", column=c, value=star["values"][c], want=v))
    for a in assumptions:
        bad = [v for v in a["values"] if v["places"][0]["run"] and v["places"][0]["holds"] is False and v["chosen"] and v["chosen"]["holds"]]
        if bad:
            by = out_of(r.goal, bool(r.others), [b for v in bad for b in v["places"][0].get("broken") or []])
            why.append(said("why_breaks_by" if by else "why_breaks", column=a["column"], among=[v["value"] for v in bad], **(by or {})))
    if not why:
        return None
    return {"set": star["values"], "goal": star["goal"], "reasons": why, "said": said("why_not", n="*", set=r.named(star["set"], ", ".join(f"{k} {exact(v)}" for k, v in star["values"].items() if known(v))), goal=r.goal, then=star["goal"], reasons=why)}


def _table(r: _Read, shown: List[Dict[str, Any]], a: Dict[str, Any]) -> Dict[str, Any]:
    """Finding 11: who (the chosen one, the best, the second) x the assumption's values, the assumed one among them."""
    at = [(v["value"], v) for v in a["values"]] + ([(a["assumed"], None)] if a["assumed"] is not None else [])
    at.sort(key=lambda v: in_order(v[0]))
    rows = []
    for k, x in sorted(enumerate(shown), key=lambda y: not y[1].get("chosen")):
        cells = [{"run": True, "goal": x["goal"], "holds": x["holds"], "goals": x["goals"]} if v is None else v["chosen"] if x.get("chosen") else v["places"][k] for _, v in at]
        rows.append({"who": "chosen" if x.get("chosen") else "best" if x["star"] else {2: "second", 3: "third"}.get(x["n"], "solid"), "n": x["n"], "star": x["star"],
                     "values": x["values"], "table": x.get("table"), "cells": cells})
    return {"kind": "assumption", "column": a["column"], "assumed": a["assumed"], "values": [v for v, _ in at], "goal": r.goal, "rows": rows}


def _by_table(r: _Read) -> Optional[Dict[str, Any]]:
    """Ready tables: each one x each scenario - how many were measured there, how many of them hold, the best that does. One
    table: only when no one set ran in every scenario (then this is the answer). None: a study's rounds, one scenario, too many."""
    from svcore.sweep.missed import first_in, rows_ok, together
    p = r.p
    src = source_of(p.asked[0] if p.asked else p.df)
    if not is_ready(p) or not p.holds or not 1 < p.n_combos <= COLUMNS or (src is None and bool((p.covered == p.n_combos).all())):
        return None
    ok = rows_ok(p, r.q) if r.limits else None
    if r.limits and ok is None:                           # (so many of the scenarios: a set's verdict is its own in each)
        ok = r.holds[p.set_id]
    df = p.df
    y = pd.to_numeric(df[r.goal], errors="coerce").to_numpy(float) * r.sign if r.goal in df.columns else np.full(len(df), np.nan)
    first = pd.Series(np.arange(len(df))).groupby(p.combo_id).first()
    order = sorted(first.index, key=lambda k: tuple(in_order(v) for v in (_py(df[h].iloc[int(first[k])]) for h in p.holds)))
    names = df[src].astype(str).to_numpy() if src else np.full(len(df), "")
    tog = together(p, r.q)
    key = np.where((True if ok is None else ok) & np.isfinite(y), y, np.inf)

    def cell(rows: np.ndarray, name: str) -> Dict[str, Any]:
        good = pd.Series(np.ones(len(rows), bool) if ok is None else ok[rows]).groupby(p.set_id[rows]).all()
        n, hold = int(len(good)), int(good.sum())
        best = first_in(p, key, y * r.sign, rows, tog, [(src, name)] if src else [])
        return {"n": n, "holding": None if ok is None else hold, "pct": None if ok is None or not n else 100.0 * hold / n,
                "best": best and {"set": best["set"], "values": r.set(best["set"]), "goal": best["goal"], **({"goals": best["goals"]} if tog else {})}}
    rows = []
    for name in dict.fromkeys(names):
        mine = names == name
        here = np.unique(p.set_id[mine])
        n, hold = len(here), int(r.holds[here].sum()) if r.limits else None        # (the answer's own count)
        rows.append({"table": str(name) if src else None, "n": n, "holding": hold, "pct": None if hold is None else 100.0 * hold / n,
                     "cells": [cell(np.flatnonzero(mine & (p.combo_id == k)), str(name) if src else "") for k in order]})
    for k, c in enumerate(order):                         # ★: the best of that scenario, of whichever table - the one the side card names
        top = first_in(p, key, y * r.sign, np.flatnonzero(p.combo_id == c), tog)
        for x in rows:
            cells: Any = x["cells"]
            cells[k]["star"] = top is not None and cells[k]["best"] is not None and cells[k]["best"]["set"] == top["set"]
    return {"kind": "tables", "columns": list(p.holds), "values": [{h: _py(df[h].iloc[int(first[k])]) for h in p.holds} for k in order], "goal": r.goal or None, "rows": rows}


def _unequal(r: _Read) -> Optional[Dict[str, Any]]:
    """Finding 12: tables that were not given the same number of combinations - is the comparison fair?"""
    src = source_of(r.p.asked[0] if r.p.asked else r.p.df)
    if src is None or not is_ready(r.p):
        return None
    n = pd.Series(r.p.df[src].iloc[r.p.first_row].astype(str)).value_counts(sort=False).to_dict()
    if len(n) < 2 or min(n.values()) >= ALIKE * max(n.values()):
        return None
    counts = [{"table": str(k), "n": int(v)} for k, v in n.items()]
    few = min(n, key=lambda k: n[k])
    rest = {v for k, v in n.items() if k != few}
    if len(rest) == 1 and len(n) > 2:
        return said("unequal", table=str(few), k=int(n[few]), others=int(rest.pop()), counts=counts)
    return said("unequal_list", list=", ".join(f"{x['table']} {x['n']}" for x in counts), counts=counts)


CLOSEST = 10                                              # the list beside the picture shows the first of them


def _nearly(r: _Read) -> Optional[Dict[str, Any]]:
    """None holds: the set that misses its limits by the least, and `order` - the first of all, from it on (svcore/sweep/nearest.py)."""
    conds = r.q.get("conditions") or []
    if not conds or (r.q.get("combine") or "and") == "or":
        return None
    parts = [np.asarray(r.a["data"][f"#c{i}.margin"], float) for i in range(len(conds))]
    order = nearest(shortfall(r.p, r.q, parts, r.a["data"]["#complete"] == 1, r.a["data"]["#judged"] == 1), r.a["data"].get("#goal"), r.sign < 0)
    if not order:
        return None
    i = order[0]
    broken = [{"label": r.a["conditions"][k]["label"], "column": conds[k].get("column"), "k": k, "value": _py(r.a["data"][f"#c{k}.worst"][i]), "by": float(-parts[k][i])}
              for k in range(len(conds)) if parts[k][i] < 0]
    if not broken:
        return None
    drawn = [b for b in broken if conds[b["k"]].get("in") is None and conds[b["k"]].get("op") in ("<", "<=", ">", ">=")]
    return {"set": i, "values": r.set(i), "breaks": broken, "order": order[:CLOSEST], "draw": max(drawn, key=lambda b: b["by"])["k"] if drawn else None,       # the limit the picture is of
            "said": said("closest", set=r.named(i, _set(r.set(i))), limits=", ".join(f"{b['label']} ({show(b['value'], told.enough([b['value'], conds[b['k']].get('value')]))})" for b in broken))}


# ------------------------------------------------------------------ the whole

def _asked(q: Dict[str, Any], study: Any, table: Any, p: Prepared) -> Tuple[List[str], Dict[str, Any], Dict[str, Any], Any]:
    """(the working assumptions, the values preferred, the assumed values, the decision): the question's, else the study's."""
    from svcore import study as studies
    c = p.counting
    back = {n: o for o, n in (c.twins if c is not None else {}).items()}

    def own(d: Dict[str, Any]) -> Dict[str, Any]:         # a column by the name this table has it
        return {(k if k in p.df.columns else back.get(k, k)): v for k, v in d.items()}
    listed = q.get("assume") if isinstance(q.get("assume"), list) else table.extra.get("assume") if table is not None else None
    assume: List[Any] = listed if isinstance(listed, list) else []
    ask = {k: own(q[k]) if isinstance(q.get(k), dict) else own(studies.by_column(study, k)) if study is not None else {} for k in ("prefer", "assumed")}
    chosen = q["chosen"] if "chosen" in q else study.extra.get("chosen") if study is not None else None
    if isinstance(chosen, dict) and isinstance(chosen.get("set"), dict):
        chosen = {**chosen, "set": own(chosen["set"])}
    names = [x for x in own(dict.fromkeys([str(x) for x in assume] + list(ask["assumed"]))) if x in p.holds]
    return list(dict.fromkeys(names)), ask["prefer"], ask["assumed"], chosen


class _Asked:
    """All that the whole conclusion and one *what if* share."""

    def __init__(self, p: Prepared, a: Dict[str, Any], q: Dict[str, Any], study: Any, table: Any):
        d = a["data"]
        covered = tried_sets(d)
        names, self.prefer, said_at, self.decision = _asked(q, study, table, p)
        self.space = told.space_of(study, pd.DataFrame({c: d[c][covered] for c in p.params})) if study is not None and p.n_sets <= told.MOST_SETS else None
        self.r = _Read(p, a, q, self.space)
        self.best = told.first_whole(d)
        self.at: Dict[str, Any] = {c: said_at.get(c) if said_at.get(c) is not None and len(pd.unique(p.df[c].dropna())) == 1 and same_value(p.df[c], said_at[c]).all()
                                   else None for c in names}
        self._every: Optional[Prepared] = None

    @property
    def every(self) -> Prepared:
        """The rows at every value of the assumptions, not only the assumed one."""
        if self._every is None:
            p = self.r.p
            self._every = prepare(p.asked[0], {**p.asked[1], "_every": True}) if p.asked is not None and any(v is not None for v in self.at.values()) else p
        return self._every


def conclusion(p: Prepared, a: Dict[str, Any], q: Dict[str, Any], study: Any = None, table: Any = None) -> Dict[str, Any]:
    """The whole of it for an answer (svcore/sweep/evaluate.py). study, table: whose rounds these are (its values to run,
    its assumptions, preferred values and decision, where the question says none)."""
    x = _Asked(p, a, q, study, table)
    r, best = x.r, x.best
    n = int(tried_sets(a["data"]).sum())
    sp = x.space if x.space is not None and x.space.sets and x.space.inside else None
    out: Dict[str, Any] = {**told.conclude(p, a, q, x.space), "best": None, "places": [], "assumptions": [], "preferred": [], "picture": None, "closest": None, "head": None, "beside_column": None,
                           "judged_on": _judged_on(r, x.at, x.every), "table": None, "tables": [], "by_table": _by_table(r), "lead": None,
                           "other_tables": [],                 # (the route fills it: strip.same_place)
                           # of the values typed; `more`: those tried beside them, told apart
                           "tried": {"n": sp.inside if sp else n, "of": sp.sets if sp else None, "more": max(0, n - sp.inside) if sp else 0}}
    # what the headline counts goes with it: a line or a button beside it asked at another moment said other numbers (6 of 14 beside 9 of 14)
    miss = next((w for w in a.get("warnings") or [] if w["code"] == "runs_missing"), None)
    out["counted"] = {**{k: (a.get("computed_on") or {}).get(k) for k in ("sent", "back", "have", "table")}, "missing": miss} if "computed_on" in a else None
    fair = _unequal(r)
    out["tried"]["said"] = next((x for x in out["facts"] if x["code"].startswith(("tried", "combinations"))), said("tried", n=out["tried"]["n"], of=out["tried"]["of"]) if out["tried"]["of"] else None)       # (J26: both counts, named)
    out["facts"] = [*out["facts"], *([fair] if fair else [])]
    out["state"] = "missing" if no_star(a.get("warnings")) else "no_goal" if not r.goal else \
        "unranked" if best is None and any(r.holds[i] and r.measured[i] for i in r.known) else \
        "by_scenario" if best is None and (p.covered < p.n_combos).any() and (r.holds.any() or not r.limits) else "none_holds" if best is None else "luck" if any(s["code"] == "chance" for s in out["said"]) else "ok"
    places = out["places"] = _places(r, best) if best is not None and r.goal else []
    out["chosen"], mine = _chosen(r, best, x.decision, places, out["judged_on"])
    out["lead"] = _lead(r, places) if places else None
    places.sort(key=lambda y: (not y["star"], y["rank"] or 0))          # (the solid one, told last, has its place in the ranking)
    for k, y in enumerate(places, 1):
        y["n"] = k
    if mine is not None and mine["n"] == "chosen" and any(y["set"] == mine["set"] for y in places):     # (the solid one, just told)
        out["chosen"], mine = _chosen(r, best, x.decision, places, out["judged_on"])
    shown = [*places, *([mine] if mine is not None and mine["n"] == "chosen" else [])]
    if places:
        out["best"] = {"set": best, "values": r.set(places[0]["set"]), "goal": places[0]["goal"], "goals": places[0]["goals"], "table": r.table(places[0]["set"]), "judged": _judged(r, out["judged_on"], places[0]["set"])}
        out["picture"] = _picture(r, shown)
    elif out["state"] == "none_holds":
        out["closest"] = _nearly(r)
    out["only_known"] = [{"set": i, "holds": bool(r.holds[i]) if r.limits else None, "values": r.set(i), "table": r.table(i), **x} for i, x in r.known.items()][:told.MOST_SETS]
    out["beside_column"] = _beside_column(r)
    pic = (out["picture"] or {}).get("input")
    j = r.by.g.params.index(pic) if pic and r.by is not None and r.by.stepped else None
    if shown and r.goal:
        out["assumptions"] = sorted((_assumption(r, x.every, x.at, shown, c, pic=j) for c in x.at), key=lambda y: (-y["damage"][0], -y["damage"][1]))
        out["tables"] = [_table(r, shown, y) for y in out["assumptions"]]
        out["table"] = out["tables"][0] if out["tables"] else None
        for y in out["assumptions"]:
            for k, z in enumerate(shown):
                z["assume"].append(_own(r, y, z, [(v["value"], v["chosen"] if z["n"] == "chosen" else v["places"][k]) for v in y["values"]]))
    if mine is not None and out["chosen"] is not None:
        out["chosen"]["assumptions"] = [{"column": y["column"], "assumed": y["assumed"], "values": [{"value": v["value"], **v["chosen"]} for v in y["values"]]} for y in out["assumptions"]]
        out["chosen"]["changes"] = _changes(r, mine, out["assumptions"])
        out["chosen"]["now"]["assume"] = mine["assume"]
        if places and not mine["star"]:
            out["chosen"]["why_not"] = _why_not(r, places[0], mine, x.prefer, out["assumptions"])
    if best is not None and places:
        out["preferred"] = [_preferred(r, best, c, v, j) for c, v in x.prefer.items()]
        for y in out["preferred"]:
            if y["place"]:
                y["place"]["assume"] = [z["said"] for z in _rows_of(x, y["place"])]
    told.with_limits(out, len(q.get("conditions") or []))
    ours = [(best, "*") if best is not None else None, (mine["set"], "chosen") if mine is not None else None]
    out["rivals"] = {x: said_ for x in ours if x and (said_ := r.rival(*x))}
    from svcore.sweep.headline import head_of, partly
    from svcore.sweep.shape import left_of
    from svcore.sweep.noticed import noticed, read_as
    out["partly"], out["noticed"] = partly(p, a), noticed(p, q)
    if p.counting is None:                                # (of a file somebody made: what the app ran itself was never read as anything)
        out["readAs"] = read_as(p.asked[0] if p.asked else p.df, q.get("roles") or {})
    own = (out["chosen"] or {}).get("now")                # what is not used, and where the one this is about was measured: the chosen one, unless it is the best
    apart = own["set"] if own and own["is"] != 1 else None
    out["left"] = {"items": left_of(p, a["data"], apart), "chosen": apart is not None}
    out["head"] = head_of(p, a, q, out, study, table)     # (last: it is read from all the rest)
    del out["rivals"]                                     # (told there)
    if r.source:                                          # which table each combination its lines name is of: every printer says it (the title's is title_set)
        for x in out["head"]["lines"]:
            x["parts"] = [said(y["code"], **{**y["args"], "set": r.named(x["set"], y["args"]["set"])}) if x["set"] is not None and "set" in y["args"] and y["code"] != "h_same" else y for y in x["parts"]]
    return out


def _beside_column(r: _Read) -> Optional[Dict[str, Any]]:
    """T3.2, G11: each combination's neighbours, by the one count the places are told by; None: no steps, or no limit to meet."""
    by = r.by
    return {"hold": by.hold.tolist(), "run": by.run.tolist(), "all": by.all.tolist()} if by is not None and by.stepped and r.limits else None


def neighbours(p: Prepared, a: Dict[str, Any], q: Dict[str, Any], study: Any = None, table: Any = None) -> Optional[Dict[str, Any]]:
    """The same for a file of the ranking."""
    return _beside_column(_Asked(p, a, q, study, table).r)


def _rows_of(x: "_Asked", place: Dict[str, Any]) -> List[Dict[str, Any]]:
    """T7: a combination's row for each assumption's values, as the small table has it, and its own sentence."""
    out = []
    for c, now in x.at.items():
        held = {k: v for k, v in x.at.items() if k != c and v is not None}
        vals = _values(x.every, c)
        cells = [_under(x.every, x.r.q, [place["values"]], {**held, c: v})[0] for v in vals]
        others = [(v, g) for v, g in zip(vals, cells) if now is None or not same_value(pd.Series([v]), now)[0]]
        out.append({"column": c, "assumed": _py(now), "values": vals, "cells": cells, "said": _own(x.r, {"column": c}, place, others)})
    return out


def around_set(p: Prepared, a: Dict[str, Any], q: Dict[str, Any], i: int, study: Any = None, table: Any = None) -> Dict[str, Any]:
    """How set i stands, as a place is told: {stands, beside, unrun, stands_said, measured, limits, assumptions} - the one count
    of what is beside it, its row for the assumptions."""
    key = (study, repr([q.get(k) for k in ("assume", "assumed", "prefer")]))
    kept = a.get("_asked")
    if kept is None or kept[0][0] is not study or kept[0][1] != key[1]:
        kept = a["_asked"] = (key, _Asked(p, a, q, study, table))
    x = kept[1]
    s = _place(x.r, i, 0)
    return told.with_limits({**{k: s[k] for k in ("stands", "beside", "unrun", "measured", "limits")}, "stands_said": s["said"], "assumptions": _rows_of(x, s)},
                            len(q.get("conditions") or []))


def what_if(p: Prepared, a: Dict[str, Any], q: Dict[str, Any], column: str, value: Any, study: Any = None, table: Any = None) -> Dict[str, Any]:
    """One column at one value, asked by hand: an input -> as a preferred value; anything else the runs differ in -> the
    places there. {kind: preferred | assumption, ...}."""
    from svcore.sweep.evaluate import QuestionError
    x = _Asked(p, a, q, study, table)
    if x.best is None:
        raise QuestionError("Nothing meets the limits yet: there is no best to ask about.")
    r = x.r
    places = _places(r, x.best)
    _, mine = _chosen(r, x.best, x.decision, places, _judged_on(r, x.at, x.every))
    shown = [*places, *([mine] if mine is not None and mine["n"] == "chosen" else [])]
    pic = _picture(r, shown)
    j = r.by.g.params.index(pic["input"]) if pic and pic["input"] and r.by is not None and r.by.stepped else None
    n = len(q.get("conditions") or [])
    if column in r.inputs or column == r.source:
        return told.with_limits({"kind": "preferred", **_preferred(r, x.best, column, value, j)}, n)
    if column not in p.df.columns or column in p.outputs:
        raise QuestionError(f"{column} is no input of these runs.")
    if not same_value(x.every.df[column], value).any():
        raise QuestionError(f"No run has {column} = {value} (there are: {', '.join(map(show, _values(x.every, column)[:12]))}).")
    return told.with_limits({"kind": "assumption", **_assumption(r, x.every, x.at, shown, column, only=value, pic=j)}, n)


def decide(p: Prepared, a: Dict[str, Any], q: Dict[str, Any], values: Dict[str, Any], why: str = "", study: Any = None, table: Any = None) -> Dict[str, Any]:
    """The `chosen` block to keep for this set: with what it gave, and the best of that day. ValueError: no such set was run."""
    x = _Asked(p, a, q, study, table)
    i = x.r.find(values)
    if i is None or not x.r.judged[i]:
        state, _, text = _away(x.r, {"set": values}, i)
        if state in ("round_off", "table_off", "left_out", "no_result"):
            raise ValueError(f"{_set(values)}: {text['text']}" + (" Tick it to choose this one." if state in ("round_off", "table_off") else ""))
        raise ValueError(f"No combination {_set(values)} was run" + (" in every scenario it should have" if i is not None else f": its inputs are {', '.join(x.r.inputs)}") + ".")
    at = _measured(x.r, i)
    b = x.best
    return {"set": x.r.set(i), "why": why.strip(), "when": datetime.now().astimezone().isoformat(timespec="seconds"), "goal": _py(x.r.y[i]),
            **({"table": x.r.table(i)} if x.r.source else {}),            # (the same values may be in two tables)
            **({"measured_at": at["at"]} if not at["all"] else {}), "best": None if b is None else {"set": x.r.set(b), "goal": _py(x.r.y[b])}}


def look_closer(study: Any, c: Dict[str, Any], names: Optional[Dict[str, str]] = None) -> None:
    """T3.7, T2, W4: how to go on, put into the conclusion. `next`: a list, the first offer first ([]: a study that sends nothing,
    runs that did not come back) -
        {how: left, sets, runs, seconds, all, rest, error}  the typed combinations no round was sent for, while there are
                                                             any (svcore/typed_left.py): the best may be among them; second
                                                             once the last round looked closer
        {how: around, sets, runs, seconds, error}            *Look closer around the best*; error: why nothing would be sent
    `chosen.next`: around the chosen one, when it is another than the best; else null. names: this table's columns -> the study's."""
    from svcore import around, sweeps_common, typed_left
    d = c["chosen"]
    c["next"] = []
    if d:
        d["next"] = None
    if c["state"] == "missing" or not study.launcher.submit:
        return
    try:
        now = typed_left.left(study)
        if now and now["sets"]:
            c["next"].append({"how": "left", **now, "error": None})
        if c["state"] == "none_holds" or not c["best"]:
            _left_first(c)
            return
        ranked = sweeps_common.rank(study, asked=False)

        def runs(of: Any) -> Dict[str, Any]:
            got = around.look(study, of, ranked=ranked)
            return {"how": "around", "sets": got["sets"], "runs": got["runs"], "seconds": typed_left._seconds(study, got["runs"]) if got["runs"] else None,
                    "error": (got["error"] or {}).get("code")}
        near = runs("best")
        c["next"].insert(0 if typed_left.closer_last(study) and not near["error"] else len(c["next"]), near)
        _left_first(c)
        if d and d["now"] and d["now"]["is"] != 1:
            d["next"] = runs({(names or {}).get(k, k): v for k, v in d["now"]["values"].items()})
    except (ValueError, KeyError, OSError):               # (what stands in its way is said on Run)
        return


def _left_first(c: Dict[str, Any]) -> None:
    """Typed combinations nobody ran come before anything is chosen: the best may be among them."""
    if c["next"] and c["next"][0]["how"] == "left" and c["head"]["main"] in ("choose", "between", "again"):
        c["head"]["main"] = "left"


def lines_of(c: Dict[str, Any]) -> List[str]:
    """The conclusion as sentences, for the command line."""
    out: List[str] = []
    d, h = c.get("chosen"), c.get("head")
    if h:                                                 # W9: as every screen opens
        out += [{"star": "★ ", "none": "○ ", "luck": "☆ ", "chosen": "✓ "}.get(h["mark"], "") + h["title"]["text"]]
        for x in h["lines"]:
            m = {"star": "★ ", "none": "○ ", "chosen": "✓ "}.get(x["mark"], f"{x['mark']} " if isinstance(x["mark"], int) else "")
            out += ["  " + ("" if m and x["text"].startswith(m) else m) + x["text"]]        # (the mark once)
        out += ["  ! " + x["text"] for x in h["notes"]]
    if d:
        out += [f"Chosen: {_set(d['set'])}" + (f" - {d['why']}" if d["why"] else " (no reason was written)"), "  " + d["said"]["text"]]
        if d["now"]:
            if d["now"]["measured"]["said"]:
                out.append("  " + d["now"]["measured"]["said"]["text"])
            out.append("  " + d["now"]["judged"]["text"] + (" " + d["now"]["said"]["text"] if d["now"]["said"] else ""))
        out += ["  " + x["text"] for x in d["changes"]["said"] if x["code"] != d["said"]["code"]]
        out += ["  " + x["said"]["text"] for x in (d["now"] or {}).get("limits") or [] if x["near"]]
        out += ["  " + d["why_not"]["said"]["text"]] if d["why_not"] else []
    for x in c["places"]:
        head = f"{'★' if x['star'] and c['state'] == 'ok' else 'o' if x['star'] else x['n']} {_set(x['values'])}: "
        text = " ".join([c["best"]["judged"]["text"], *([c["judged_on"]["repeats"]["said"]["text"]] if c["judged_on"]["repeats"] else [])]) if x["star"] else f"{next(iter(x['goals']))} is {show(x['goal'])}."
        out.append(head + text + (" " + x["said"]["text"] if x["said"] else "") + (" Not known whether it joins the first." if x["separate"] == "unknown" else ""))
        out += ["  " + y["text"] for y in x["assume"]]    # (each one's own: never a sentence of one under another, T1)
    out += [" ".join(s["text"] for s in (x["said"], x["cost_said"]) if s) for x in c["preferred"]]
    last = [*c["said"], c["closest"]["said"] if c["closest"] else None, *c["facts"], c["split"]]
    out += [x["text"] for x in last if x]
    return out
