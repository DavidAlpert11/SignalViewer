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
    picture      the input that moves the best most, and each place's line along every input (the others as they are)
    chosen       the decision as it was made, and what beats it now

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
from svcore.sweep.conclude import Space, exact, said, show
from svcore.sweep.evaluate import Prepared, _py, answer, grid_of, prepare, same_value, source_of
from svcore.sweep.grid import Grid

PLACES, NEAREST = 3, 5
MANY = .25                                   # a table's value is of an input's list when this share of the commonest one's sets have it
SHORT = 5                                    # scenario values said one by one


class _Beside:
    """What is one step away from every set, and the areas that hold."""

    def __init__(self, g: Grid, measured: np.ndarray, holds: np.ndarray, space: Optional[Space]):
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
            v = np.unique(np.concatenate([lv.astype(float), listed]))
            if len(listed):
                main = np.isin(v, listed)
            else:
                many = np.bincount(g.idx[:, j], minlength=len(lv))
                main = many >= MANY * many.max()
            self.values.append(v); self.main.append(main)
            pos = np.searchsorted(v, lv.astype(float))[g.idx[:, j]]
            upto = np.concatenate([[0], np.cumsum(main)])                  # of the list, below each place
            order, line = lines.along(j)
            a, b = order[:-1], order[1:]
            ok = (line[1:] == line[:-1]) & (upto[pos[b]] - upto[pos[a] + 1] == 0)         # nothing of the list between them
            a, b = a[ok], b[ok]
            pairs.append(np.column_stack([a, b]))
            for side, at, to, more in ((1, a, b, upto[-1] - upto[pos + 1] > 0), (-1, b, a, upto[pos] > 0)):
                nxt = np.full(n, -1, np.int64)
                nxt[at] = to
                self.next[j, side] = nxt
                there = self.there[j, side] = (nxt >= 0) | more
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
            out.append({"input": self.g.params[j], "side": side, "set": t if t >= 0 and self.measured[t] else None,
                        "value": _py(self.g.levels[j][self.g.idx[t, j]]) if t >= 0 else _py(v[beyond[0]])})
        return out


class _Read:
    """An answer, ready to be asked about its sets."""

    def __init__(self, p: Prepared, a: Dict[str, Any], q: Dict[str, Any], space: Optional[Space]):
        d = a["data"]
        self.p, self.a, self.q, self.space = p, a, q, space
        src = source_of(p.asked[0] if p.asked else p.df)
        self.inputs = [c for c in p.params if c != src]
        self.rank, self.holds = np.asarray(d["#rank"], float), d["#holds"] == 1
        self.measured = d["#complete"] == 1
        self.limits = bool(q.get("conditions"))
        goal = q.get("goal") or {}
        self.goal, self.sign = str(goal.get("column") or ""), 1.0 if goal.get("direction", "max") == "min" else -1.0
        self.y = np.asarray(d["#goal"], float) if "#goal" in d else np.full(p.n_sets, np.nan)
        # sets of one design choice and of another are no neighbours, and an empty input has no place on a line
        self.flat = p.n_sets <= told.MOST_SETS and not q.get("options") and not p.df[p.params].iloc[p.first_row].isna().any(axis=None)
        self.by: Optional[_Beside] = _Beside(grid_of(p), self.measured, self.holds, space) if self.flat else None
        self.values = {c: d[c] for c in p.params}
        self.others = [(str(o["column"]), f"#obj{i}") for i, o in enumerate(q.get("objectives") or []) if i and f"#obj{i}" in d]

    def set(self, i: int, but: str = "") -> Dict[str, Any]:
        return {c: _py(self.values[c][i]) for c in self.inputs if c != but}

    def goals(self, i: int) -> Dict[str, Any]:
        return {self.goal: _py(self.y[i]), **{c: _py(self.a["data"][k][i]) for c, k in self.others}}

    def find(self, values: Dict[str, Any]) -> Optional[int]:
        m = np.ones(self.p.n_sets, bool)
        for c in self.inputs:
            if c not in values:
                return None
            m &= same_value(pd.Series(self.values[c]), values[c])
        i = np.flatnonzero(m)
        return int(i[0]) if len(i) else None

    def stands(self, i: int) -> Dict[str, Any]:
        """{stands, beside {how, hold, run, all, worst}, unrun, ends, text...}: what was found around set i."""
        by = self.by
        none: Dict[str, Any] = {"stands": None, "beside": {"how": "none", "hold": 0, "run": 0, "all": 0, "worst": None}, "unrun": [], "ends": []}
        if by is None:
            return {**none, "said": None}
        if not by.stepped:
            near = [k for k in _closest(by.g, i) if self.measured[k]][:NEAREST]
            if not near:
                return {**none, "said": said("alone")}
            hold = int(self.holds[near].sum())
            b = {"how": "nearest", "hold": hold, "run": len(near), "all": len(near), "worst": self._worst(near)}
            return {"stands": "nearest" if self.limits else None, "beside": b, "unrun": [], "ends": [],
                    "said": said("nearest", run=len(near), hold=hold) if self.limits else None}
        around = by.around(i)
        run = [x["set"] for x in around if x["set"] is not None]
        k = {"hold": int(by.hold[i]), "run": int(by.run[i]), "all": int(by.all[i])}
        b = {"how": "steps", **k, "worst": self._worst(run)}
        me = self.set(i)
        unrun = [{**me, x["input"]: x["value"]} for x in around if x["set"] is None]
        ends = [{"input": by.g.params[j], "side": "high" if side == 1 else "low", "value": _py(self.values[by.g.params[j]][i])}
                for (j, side), there in by.there.items() if not there[i] and len(by.values[j]) > 1]
        out = {"beside": b, "unrun": unrun, "ends": ends}
        if not k["all"]:
            return {**out, "stands": None, "said": said("alone")}
        if not self.limits:
            return {**out, "stands": None, "said": said("beside_worst", **k, worst=b["worst"]) if b["worst"] is not None else said("beside_none", all=k["all"])}
        if k["run"] == k["all"]:
            how = "solid" if k["hold"] == k["all"] else "single" if not k["hold"] else "edge"
        else:                                             # (one that was run and fails is enough to say: not solid)
            how = "edge" if 0 < k["hold"] < k["run"] else "unknown"
        if how == "solid" and b["worst"] is None:
            how = "unknown"
        code = {"edge": "edge_of_area"}.get(how, how)
        return {**out, "stands": how, "said": said("beside_none", all=k["all"]) if how == "unknown" and not k["run"] else said(code, **k, worst=b["worst"])}

    def _worst(self, sets: Sequence[int]) -> Optional[float]:
        v = self.y[list(sets)] * self.sign if len(sets) else np.zeros(0)
        v = v[np.isfinite(v)]
        return float(v.max() * self.sign) if len(v) else None

    def line(self, i: int, j: int) -> List[Dict[str, Any]]:
        """Set i with only input j moved: every value there is, those not run too (the line is broken there)."""
        by = self.by
        assert by is not None
        order, line = told.lines_in(by.g).along(j)
        at = int(np.flatnonzero(order == i)[0])
        lo, hi = int(np.searchsorted(line, line[at])), int(np.searchsorted(line, line[at], side="right"))
        there = {float(by.g.levels[j][by.g.idx[t, j]]): int(t) for t in order[lo:hi] if self.measured[t]}
        return [{"x": _py(x), "run": x in there, "goal": _finite(self.y[there[x]]) if x in there else None,
                 "holds": bool(self.holds[there[x]]) if x in there and self.limits else None}
                for x, main in zip(by.values[j].tolist(), by.main[j]) if main or x in there]


def _finite(x: Any) -> Optional[float]:
    return float(x) if np.isfinite(x) else None


def _closest(g: Grid, i: int) -> List[int]:
    """The nearest sets by the numbers, each over its own span; a choice of words the same."""
    far = np.zeros(len(g.idx))
    for j, c in enumerate(g.params):
        if g.numeric[j]:
            v = g.levels[j].astype(float)
            span = float(v[-1] - v[0])
            if span > 0:
                far += ((v[g.idx[:, j]] - v[g.idx[i, j]]) / span) ** 2
        else:
            far[g.idx[:, j] != g.idx[i, j]] = np.inf
    far[i] = np.inf
    return [int(k) for k in np.argsort(far, kind="stable")[:NEAREST * 4] if np.isfinite(far[k])]


def _set(values: Dict[str, Any]) -> str:
    return ", ".join(f"{k} = {exact(v)}" for k, v in values.items())


# ------------------------------------------------------------------ the parts

def _judged_on(r: _Read, assumes: Dict[str, Any], every: Prepared) -> Dict[str, Any]:
    goal = r.q.get("goal") or {}
    scen = []
    for c in r.p.holds:
        if c in assumes and assumes[c] is not None:
            continue
        v = pd.unique(r.p.df[c].dropna())
        scen.append({"column": c, "values": sorted((_py(x) for x in v), key=lambda x: (isinstance(x, str), x)) if len(v) <= 200 else None, "n": int(len(v))})
    return {"judge": goal.get("judge") or "worst", "scenarios": scen, "combos": int(r.p.n_combos),
            "assumed": [{"column": c, "value": _py(v), "values": _values(every, c)} for c, v in assumes.items()]}


def _values(p: Prepared, c: str) -> List[Any]:
    return sorted((_py(x) for x in pd.unique(p.df[c].dropna())), key=lambda x: (isinstance(x, str), x))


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
    out = []
    for n, (i, separate, area) in enumerate(at, 1):
        s = r.stands(i)
        out.append({"n": n, "star": n == 1, "set": int(i), "values": r.set(i), "goal": _py(r.y[i]), "goals": r.goals(i), "holds": bool(r.holds[i]) if r.limits else None,
                    "rank": int(r.rank[i]) if np.isfinite(r.rank[i]) else None, "separate": separate, "area": area, **s,
                    "unrun_runs": len(s["unrun"]) * max(1, r.p.n_combos)})
    return out


def _under(every: Prepared, q: Dict[str, Any], sets: List[Dict[str, Any]], fixed: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The question asked of these sets alone where `fixed` columns have these values: {run, goal, holds, goals} for each."""
    df = every.df
    here = np.ones(len(df), bool)
    for c, v in fixed.items():
        here &= same_value(df[c], v)
    if every.back is not None:
        here &= every.back                                # a run that gave no result says nothing here
    combos = len(np.unique(every.combo_id[here]))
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
    ask: Dict[str, Any] = {**{k: q[k] for k in ("goal", "conditions", "combine", "objectives") if q.get(k)},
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
    out = []
    for s_ in at:
        k = of.get(s_) if s_ is not None else None
        if k is None or not enough[k]:
            out.append(none)
            continue
        goals = {str((q.get("goal") or {}).get("column")): _py(d["#goal"][k])}
        goals.update({str(o["column"]): _py(d[f"#obj{n}"][k]) for n, o in enumerate(q.get("objectives") or []) if n and f"#obj{n}" in d})
        out.append({"run": True, "goal": _py(d["#goal"][k]), "holds": bool(d["#holds"][k] == 1) if q.get("conditions") else None, "goals": goals})
    return out


def _assumption(r: _Read, every: Prepared, assumes: Dict[str, Any], places: List[Dict[str, Any]], c: str, only: Optional[Any] = None,
                pic: Optional[int] = None) -> Dict[str, Any]:
    """The places where column c alone has another value, the other assumptions as they are."""
    held = {k: v for k, v in assumes.items() if k != c and v is not None}
    now = assumes.get(c)
    sets = [x["values"] for x in places]
    vals = [only] if only is not None else [v for v in _values(every, c) if now is None or not same_value(pd.Series([v]), now)[0]]
    rows = [{"value": _py(v), "places": _under(every, r.q, sets, {**held, c: v})} for v in vals]
    star = places[0]
    out: Dict[str, Any] = {"column": c, "assumed": _py(now), "values": rows, "hurts": None, "damage": [0, 0.0], "other": None, "lines": [], "other_said": None}
    ran = [x for x in rows if x["places"][0]["run"]]
    if not ran:
        return {**out, "said": said("assume_unrun", column=c)}

    def bad(x: Dict[str, Any]) -> Tuple[int, float]:
        g = x["places"][0]["goal"]
        return int(x["places"][0]["holds"] is False), (g - star["goal"]) * r.sign if g is not None and star["goal"] is not None else 0.0
    worst = max(ran, key=bad)
    fails, more = bad(worst)
    out["damage"] = [fails, more]
    if only is None and not fails and more <= 0:
        return {**out, "said": said("assume_fine", column=c)}
    then = worst["places"][0]
    code = "assume_breaks" if fails else "assume_worse" if r.limits else "assume_plain"
    out.update(hurts=worst["value"], said=said(code, column=c, value=worst["value"], goal=r.goal, then=then["goal"]))
    # another place that suffers less there - and never one steered to without how it stands (T3.6)
    better = [(x["n"], p) for x, p in zip(places[1:], worst["places"][1:]) if p["run"] and p["holds"] is not False and p["goal"] is not None
              and (fails or (p["goal"] - then["goal"]) * r.sign < 0)]
    if better:
        n, p = min(better, key=lambda x: x[1]["goal"] * r.sign)
        how = places[n - 1]["stands"]
        out["other"] = {"n": n, "goal": p["goal"], "stands": how}
        out["other_said"] = said("assume_other" + ("_" + how if how in ("solid", "single") else ""), n=n, then=p["goal"])
    if pic is not None and r.by is not None:              # the evidence: the same lines, at that value
        name = r.by.g.params[pic]
        for x in places:
            pts = r.line(x["set"], pic)
            got = _under(every, r.q, [{**x["values"], name: q["x"]} for q in pts], {**held, c: worst["value"]})
            out["lines"].append({"n": x["n"], "points": [{"x": q["x"], **{k: g[k] for k in ("run", "goal", "holds")}} for q, g in zip(pts, got)]})
    return out


def _preferred(r: _Read, best: int, c: str, v: Any, pic: Optional[int] = None) -> Dict[str, Any]:
    """The best solid set that has this value, and what it costs beside the best."""
    base: Dict[str, Any] = {"column": c, "value": _py(v), "values": None, "goal": None, "holds": None, "stands": None, "price": None, "pct": None, "line": None, "cost_said": None}
    if c not in r.inputs:
        return {**base, "said": said("prefer_not_input", column=c)}
    have = same_value(pd.Series(r.values[c]), v) & r.measured
    if not have.any():
        return {**base, "said": said("prefer_unrun", column=c, value=v)}
    fit = np.flatnonzero(have & np.isfinite(r.rank))
    if not len(fit):
        return {**base, "holds": False, "said": said("prefer_none", n=int(have.sum()), column=c, value=v)}
    fit = fit[np.argsort(r.rank[fit], kind="stable")]
    solid = fit
    if r.limits and r.by is not None and r.by.stepped:
        solid = fit[(r.by.all[fit] > 0) & (r.by.hold[fit] == r.by.all[fit])]
    judged = r.limits and r.by is not None and r.by.stepped
    if have[best]:
        i, code = best, "prefer_is"
    elif not judged:
        i, code = int(fit[0]), "prefer_best"
    else:
        i, code = (int(solid[0]), "prefer_solid") if len(solid) else (int(fit[0]), "prefer_thin")
    price = float((r.y[i] - r.y[best]) * r.sign)
    b = abs(float(r.y[best]))
    s = r.stands(i)
    return {**base, "values": r.set(i), "set": i, "goal": _py(r.y[i]), "goals": r.goals(i), "holds": bool(r.holds[i]) if r.limits else None, "stands": s["stands"],
            "beside": s["beside"], "stands_said": s["said"], "price": price, "pct": 100 * price / b if b > 1e-12 else None,
            "line": r.line(i, pic) if pic is not None else None,
            "said": said(code, column=c, value=v, set=_set(r.set(i, c)), goal=r.goal, then=_py(r.y[i])),
            "cost_said": None if i == best else said("prefer_cost", price=price, goal=r.goal) if price > 1e-12 else said("prefer_free", goal=r.goal)}


def _picture(r: _Read, places: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """T2.9, T3.3 - 4: per input, each place's line; `input`: the one that moves the best most."""
    objs = [str(o["column"]) for o in r.q.get("objectives") or []] or [r.goal]
    out: Dict[str, Any] = {"kind": "one" if len(objs) < 2 else "two" if len(objs) == 2 else "many", "goals": objs, "input": None, "lines": {}, "title": [],
                           "limits": [{"column": c["column"], "op": c["op"], "value": c["value"]} for c in r.q.get("conditions") or []
                                      if c.get("column") in objs and c.get("in") is None]}
    by = r.by
    if by is None or not by.stepped:
        return out
    most = -1.0
    for j, c in enumerate(by.g.params):
        if not by.g.numeric[j] or len(by.values[j]) < 2 or c not in r.inputs:
            continue
        lines = [{"n": x["n"], "points": r.line(x["set"], j)} for x in places]
        out["lines"][c] = lines
        y = [q["goal"] for q in lines[0]["points"] if q["goal"] is not None]
        if len(y) > 1 and max(y) - min(y) > most:
            most, out["input"] = max(y) - min(y), c
    if out["input"] and r.limits:
        for x in places:
            name, value = "*" if x["star"] else x["n"], x["values"][out["input"]]
            near = [s["set"] for s in by.around(x["set"]) if s["input"] == out["input"]]
            pts = [q for q in next(y for y in out["lines"][out["input"]] if y["n"] == x["n"])["points"] if q["x"] != value]
            if near and all(s is not None and r.holds[s] for s in near):
                out["title"].append(said("pic_stays", n=name, input=out["input"]))
            elif pts and all(q["run"] and not q["holds"] for q in pts):          # (every other value was run, and fails)
                out["title"].append(said("pic_only", n=name, input=out["input"], value=value))
            elif near and all(s is not None and not r.holds[s] for s in near):
                out["title"].append(said("pic_alone", n=name, input=out["input"], value=value))
    return out


def _chosen(r: _Read, best: Optional[int], c: Any) -> Optional[Dict[str, Any]]:
    """The decision (`{set, why, when, goal, best}`: the study's `chosen`), and what is better now than all that was known then."""
    if not isinstance(c, dict) or not isinstance(c.get("set"), dict):
        return None
    out: Dict[str, Any] = {**{k: c.get(k) for k in ("set", "why", "when", "goal", "best")}, "why": str(c.get("why") or ""), "now": None, "beaten_by": None}
    i = r.find(c["set"])
    if i is None or not r.measured[i]:
        return {**out, "said": said("chosen_gone")}
    s = r.stands(i)
    out["now"] = {"set": i, "goal": _py(r.y[i]), "holds": bool(r.holds[i]) if r.limits else None, "rank": int(r.rank[i]) if np.isfinite(r.rank[i]) else None,
                  **{k: s[k] for k in ("stands", "beside")}, "said": s["said"]}
    if best is not None and best != i:
        was = (c.get("best") or {}).get("set")
        known = [x for x in (r.y[i], (c.get("best") or {}).get("goal")) if isinstance(x, (int, float, np.floating)) and np.isfinite(x)]
        news = not isinstance(was, dict) or r.find(was) != best          # (the best of that day was passed over on purpose)
        if news and known and r.y[best] * r.sign < min(x * r.sign for x in known) - 1e-12:
            out["beaten_by"] = {"values": r.set(best), "goal": _py(r.y[best]), "set": best}
    if r.limits and not r.holds[i]:
        return {**out, "said": said("chosen_fails")}
    if out["beaten_by"]:
        return {**out, "said": said("chosen_beaten", set=_set(out["beaten_by"]["values"]), goal=r.goal, then=out["beaten_by"]["goal"], now=_py(r.y[i]))}
    return {**out, "said": said("chosen_stands")}


def _nearly(r: _Read) -> Optional[Dict[str, Any]]:
    """None holds: the set that misses its limits by the least (the worst of its misses, each over its own limit)."""
    miss = np.zeros(r.p.n_sets)
    conds = r.q.get("conditions") or []
    parts = []
    for i, c in enumerate(conds):
        m = np.asarray(r.a["data"][f"#c{i}.margin"], float)
        lim = c.get("value")
        scale = abs(float(lim)) if isinstance(lim, (int, float)) and lim else 1.0
        parts.append(m)
        miss = np.maximum(miss, np.where(np.isfinite(m), -m / scale, np.inf))
    miss[~r.measured] = np.inf
    if not len(parts) or not np.isfinite(miss).any() or (r.q.get("combine") or "and") == "or":
        return None
    i = int(np.argmin(miss))
    broken = [{"label": r.a["conditions"][k]["label"], "column": conds[k].get("column"), "value": _py(r.a["data"][f"#c{k}.worst"][i]), "by": float(-parts[k][i])}
              for k in range(len(conds)) if parts[k][i] < 0]
    if not broken:
        return None
    return {"set": i, "values": r.set(i), "breaks": broken,
            "said": said("closest", set=_set(r.set(i)), limits=", ".join(f"{b['label']} ({show(b['value'])})" for b in broken))}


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
        covered = np.asarray(d["#covered"]) > 0
        names, self.prefer, said_at, self.decision = _asked(q, study, table, p)
        self.space = told.space_of(study, pd.DataFrame({c: d[c][covered] for c in p.params})) if study is not None and p.n_sets <= told.MOST_SETS else None
        self.r = _Read(p, a, q, self.space)
        self.best = int(np.nanargmin(self.r.rank)) if np.isfinite(self.r.rank).any() else None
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
    out: Dict[str, Any] = {**told.conclude(p, a, q, x.space), "best": None, "places": [], "assumptions": [], "preferred": [], "picture": None, "closest": None,
                           "judged_on": _judged_on(r, x.at, x.every), "tried": {"n": int((np.asarray(a["data"]["#covered"]) > 0).sum()),
                                                                               "of": x.space.sets if x.space else None}}
    out["chosen"] = _chosen(r, best, x.decision)
    missing = no_star(a.get("warnings"))
    out["state"] = "missing" if missing else "by_scenario" if best is None and (p.covered < p.n_combos).any() and r.goal else \
        "no_goal" if not r.goal else "none_holds" if best is None else "luck" if any(s["code"] == "chance" for s in out["said"]) else "ok"
    if best is None or not r.goal:
        out["closest"] = _nearly(r) if out["state"] == "none_holds" else None
        return out
    places = out["places"] = _places(r, best)
    out["best"] = {"set": best, "values": r.set(best), "goal": _py(r.y[best]), "goals": r.goals(best), "judged": _judged(r, out["judged_on"], best)}
    pic = out["picture"] = _picture(r, places)
    j = r.by.g.params.index(pic["input"]) if pic and pic["input"] and r.by is not None else None
    out["assumptions"] = sorted((_assumption(r, x.every, x.at, places, c, pic=j) for c in x.at), key=lambda y: (-y["damage"][0], -y["damage"][1]))
    out["preferred"] = [_preferred(r, best, c, v, j) for c, v in x.prefer.items()]
    return out


def what_if(p: Prepared, a: Dict[str, Any], q: Dict[str, Any], column: str, value: Any, study: Any = None, table: Any = None) -> Dict[str, Any]:
    """One column at one value, asked by hand: an input -> as a preferred value; anything else the runs differ in -> the
    places there. {kind: preferred | assumption, ...}."""
    from svcore.sweep.evaluate import QuestionError
    x = _Asked(p, a, q, study, table)
    if x.best is None:
        raise QuestionError("Nothing holds yet: there is no best to ask about.")
    r = x.r
    places = _places(r, x.best)
    pic = _picture(r, places)
    j = r.by.g.params.index(pic["input"]) if pic and pic["input"] and r.by is not None else None
    if column in r.inputs:
        return {"kind": "preferred", **_preferred(r, x.best, column, value, j)}
    if column not in p.df.columns or column in p.outputs:
        raise QuestionError(f"{column} is no input of these runs.")
    if not same_value(x.every.df[column], value).any():
        raise QuestionError(f"No run has {column} = {value} (there are: {', '.join(map(show, _values(x.every, column)[:12]))}).")
    return {"kind": "assumption", **_assumption(r, x.every, x.at, places, column, only=value, pic=j)}


def decide(p: Prepared, a: Dict[str, Any], q: Dict[str, Any], values: Dict[str, Any], why: str = "", study: Any = None, table: Any = None) -> Dict[str, Any]:
    """The `chosen` block to keep for this set: with what it gave, and the best of that day. ValueError: no such set was run."""
    x = _Asked(p, a, q, study, table)
    i = x.r.find(values)
    if i is None or not x.r.measured[i]:
        raise ValueError(f"No combination {_set(values)} was run" + (" in every scenario" if i is not None else "") + f": its inputs are {', '.join(x.r.inputs)}.")
    b = x.best
    return {"set": x.r.set(i), "why": why.strip(), "when": datetime.now().astimezone().isoformat(timespec="seconds"), "goal": _py(x.r.y[i]),
            "best": None if b is None else {"set": x.r.set(b), "goal": _py(x.r.y[b])}}


def look_closer(study: Any, c: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """T3.7, *Look closer around the best (12 runs)*: how many runs the next round near the best would send now - 0: every one
    of them was run. None: a study that sends nothing, or nothing to look around."""
    from svcore import next_sets
    if not c["best"] or c["state"] in ("missing", "none_holds") or not study.launcher.submit:
        return None
    try:
        n = len(next_sets.next_runs(study, write=False).get("runs") or [])
    except (ValueError, KeyError, OSError):               # (what stands in its way is said on Run)
        return None
    return {"how": "near", "runs": n}


def lines_of(c: Dict[str, Any]) -> List[str]:
    """The conclusion as sentences, for the command line."""
    out: List[str] = []
    d = c.get("chosen")
    if d:
        out += [f"Chosen: {_set(d['set'])}" + (f" - {d['why']}" if d["why"] else " (no reason was written)"), "  " + d["said"]["text"]]
    if c["state"] == "missing":
        out.append("Runs did not come back: no final best yet." + (" The best of those that did:" if c["best"] else ""))
    for x in c["places"]:
        head = f"{'★' if x['star'] and c['state'] == 'ok' else 'o' if x['star'] else x['n']} {_set(x['values'])}: "
        text = c["best"]["judged"]["text"] if x["star"] else f"{next(iter(x['goals']))} is {show(x['goal'])}."
        out.append(head + text + (" " + x["said"]["text"] if x["said"] else "") + (" Not known whether it joins the first." if x["separate"] == "unknown" else ""))
    out += [x["said"]["text"] + (" " + x["other_said"]["text"] if x["other_said"] else "") for x in c["assumptions"]]
    out += [" ".join(s["text"] for s in (x["said"], x["cost_said"]) if s) for x in c["preferred"]]
    last = [*c["said"], c["closest"]["said"] if c["closest"] else None, *c["facts"], c["split"]]
    out += [x["text"] for x in last if x]
    return out
