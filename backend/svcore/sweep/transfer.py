"""Across a column's values (TR1, owner 2026-12-03): the parameter set chosen for one value of a column, run on its
other values.

The question is the study's (parameters, scenarios, conditions, goal). One column - usually a scenario column, a
parameter that is fixed by the mission and not chosen, or any input - is studied value by value: for each value
the question is answered on the runs with that value only (as *Split by* does), and the best set of an ANCHOR value
is then looked up in every other value's answer:

* does it still hold there, and which condition limits it (the smallest margin, scaled by the limit so that
  conditions in different units compare - the most violated one when it fails);
* its goal there, and how far that is from the best set of that value (the loss / regret, never negative when
  it holds: the value's own best is the best that holds there);
* its rank there;
* its runs there one by one (TR2: each scenario's goal and condition values - the spread behind the worst case).

Every value can be an anchor; the "*" anchor is the robust choice - among the sets that ran in every value and hold
in every one, the best worst case of the goal (max-min / min-max). `top` > 1 follows the best k sets of each anchor
instead of only the first (a flat optimum: near-equal sets may behave very differently elsewhere).

The numbers are those of the one answer (svcore/sweep/evaluate.py): nothing here judges a set differently.

TR9 (owner, 2026-12-06): **working assumptions** - several columns at once (the study's `assume`: what a set is chosen
for, that may turn out otherwise). A value is then a combination of their values ("1.2 / 5 / 20"): the set chosen for
one combination is run at every other one, as above. Which combinations: every one the table has (`pairing` "all"),
or the i-th value of each column together ("index" - columns that move together), less those left out (`drop`).
`sensitivity`: for each chosen set, each assumption alone wrong - the cells that differ from its combination in that
column only - what it costs (fails, the worst loss): which wrong assumption matters.

`order` (owner, 2026-12-06: "order the assumptions from the likely to the less likely"): each assumption's values from
the most likely to the least; the values (combinations) are then studied, drawn and listed in that order - the most
likely combination first (the sum of its values' places, then the first assumption's place...).

TR21 (owner, 2026-12-07: "a parameter we hesitate to choose - the set of the other parameters that is best for one
option and for another; like a working assumption, but without 'what if we are wrong'"): a **parameter** studied value
by value is a choice, not an assumption - `kind` "options". Each value (an option) gets its `top` best sets of the
OTHER parameters (its own answer, as always), their goal, the limiting condition and its margin, and the price of the
option against the best one (`options`); `differs` names the other parameters whose best value changes with the
option. Nothing is "chosen for one value and run at the others" (`chosen` is empty) and there is no robust choice:
the option is picked, not guessed.
"""
import json
import math
import weakref
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from svcore.sweep.evaluate import QuestionError, _condition, _enough, _py, answer, is_ready, lacks_at, not_known, prepare, weighed
from svcore.sweep.missed import Together, same_value, several_goals
from svcore.sweep.numbers import in_order

SEP = " / "             # TR9: a combination's label - its columns' values in order
MAX_COMBOS = 64          # TR9: the combinations studied (each a value: every pair of them is a cell)
MAX_COLUMNS = 6
ROBUST = "*"            # the anchor "every value": the best worst case of the sets that hold in all of them
MAX_OUTPUTS = 40        # the outputs carried run by run (a colour for the parallel plot): enough for a wide table
MAX_NAMED = 2000        # a set's runs at a value named one by one (the hover); past it the numbers only
MAX_EVERY = 6000        # every set's runs carried for the report's own parallel plot (TR6) up to this many runs


def column_values(table: pd.DataFrame, column: str, q: Dict) -> List[Any]:
    """The values studied: those kept for the column in the question (holdValues), else all of them, sorted."""
    kept = (q.get("holdValues") or {}).get(column) or []
    if kept:
        return [_py(v) for v in kept]
    u = pd.unique(table[column].dropna())
    try:
        u = sorted(u)
    except TypeError:
        u = sorted(u, key=str)
    return [_py(v) for v in u]


_match = same_value


def _key(values: Sequence[Any]) -> Tuple[str, ...]:
    out = []
    for v in values:
        v = _py(v)
        if isinstance(v, float):
            out.append("nan" if v != v else repr(float(v)))
        elif isinstance(v, (int, np.integer)) and not isinstance(v, bool):
            out.append(repr(float(v)))                     # 2 and 2.0 are the same set in two tables
        else:
            out.append(str(v))
    return tuple(out)


def _f(x: Any) -> Optional[float]:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _cols(column: Any) -> List[str]:
    return [column] if isinstance(column, str) else list(column)


def _question_for(q: Dict, column: Any) -> Dict:
    """The question for the runs of one value: the column(s) no longer a parameter or a scenario (one value now)."""
    cols = _cols(column)
    qv = {**q, "roles": {**(q.get("roles") or {}), **{c: "ignore" for c in cols}}}
    hv = dict(q.get("holdValues") or {})
    for c in cols:
        hv.pop(c, None)
    qv["holdValues"] = hv
    qv.pop("split", None)
    qv.pop("assume", None)
    qv["conditions"] = [c for c in q.get("conditions") or [] if c.get("column") not in cols]
    return qv


def combinations(table: pd.DataFrame, columns: Sequence[str], q: Dict, pairing: str = "all",
                 drop: Optional[Sequence[Sequence[Any]]] = None) -> List[Tuple[Any, ...]]:
    """TR9: the combinations of the assumption columns' values studied - those the table has (each column's kept values
    only), in the order of the columns' sorted values; "index": the i-th value of every column together (the columns
    must have as many values); `drop`: combinations left out by the user."""
    per = [column_values(table, c, q) for c in columns]
    if pairing == "index":
        n = {len(v) for v in per}
        if len(n) != 1:
            raise QuestionError("Paired by index needs as many values in every assumption: "
                                + ", ".join(f"{c} has {len(v)}" for c, v in zip(columns, per)))
        want = list(zip(*per))
    else:
        want = None
    have = table[list(columns)].dropna().drop_duplicates()
    seen = {_key(list(r)) for r in have.itertuples(index=False, name=None)}
    import itertools
    out = [tuple(c) for c in (want if want is not None else itertools.product(*per)) if _key(list(c)) in seen]
    gone = {_key(list(d)) for d in drop or []}
    return [c for c in out if _key(list(c)) not in gone]


def likely_order(vals: Sequence[Any], combos: Optional[Sequence[Sequence[Any]]], cols: Sequence[str],
                 order: Optional[Dict[str, Sequence[Any]]]) -> List[int]:
    """The values' positions, the most likely first: each column's value by its place in `order[column]` (a value not
    listed after the listed ones, as it was); a combination by the sum of its places, then place by place. Stable."""
    if not order:
        return list(range(len(vals)))
    places = []
    for c in cols:
        o = [_key([x]) for x in (order.get(c) or [])]
        places.append({k: i for i, k in enumerate(o)})
    rows = combos if combos is not None else [[v] for v in vals]

    def rank(n: int) -> Tuple:
        p = [pl.get(_key([x]), len(pl)) for pl, x in zip(places, rows[n])]
        return (sum(p), *p)
    return sorted(range(len(vals)), key=rank)


def _range(V: "_Value") -> Optional[List[float]]:
    if V.goal is None:
        return None
    g = np.asarray(V.goal, float)[np.asarray(V.holds, bool)]
    g = g[np.isfinite(g)]
    return [float(g.min()), float(g.max())] if len(g) else None


def label(combo: Sequence[Any]) -> str:
    return SEP.join(_fmt_v(v) for v in combo)


def _fmt_v(v: Any) -> str:
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


class _Value:
    """One value's answer, ready to be looked up by a set's parameters."""

    def __init__(self, table: pd.DataFrame, q: Dict, column: Any, value: Any, combo: Optional[Sequence[Any]] = None):
        self.value = value
        self.combo = list(combo) if combo is not None else [value]
        cols = _cols(column)
        m = np.ones(len(table), bool)
        for c, v in zip(cols, self.combo):
            m &= _match(table[c], v)
        rows = table[m]
        if not len(rows):
            raise QuestionError(f"{' / '.join(cols)} = {value}: no runs with this value")
        qv = _question_for(q, column)
        if qv.get("cells"):                                  # values fixed by hand in runs of other values
            qv["cells"] = [c for c in qv["cells"] if c.get("row") in rows.index]
        self.p = prepare(rows, qv)
        self.a = answer(self.p, qv)
        d = self.a["data"]
        self.params = self.p.params
        self.keys = [_key([d[c][i] for c in self.params]) for i in range(self.p.n_sets)]
        self.at = {k: i for i, k in enumerate(self.keys)}
        self.conds = [_condition(self.p, c) for c in qv.get("conditions") or []]
        self.limits = [_f(c.get("value")) for c in qv.get("conditions") or []]
        self.goal = d.get("#goal")
        self.rank = d["#rank"]
        # a ready table is judged where it was measured - but beside combinations measured in every scenario of this value, one that lacks some
        # is not known here: it was "the best at 60 degrees" of a load it never ran at
        apart = weighed(self.p) < 0
        self.holds = (d["#holds"] == 1) & ~apart
        self.complete = _enough(self.p, self.p.covered, self.p.n_combos) & ~apart          # may be judged (a ready table: where it was measured)
        self.open = not_known(self.p, qv, self.holds, self.complete)               # (not judged, and not failing either)
        self.asked = qv
        ranked = [i for i in np.argsort(self.rank, kind="stable") if np.isfinite(self.rank[i]) and not apart[i]]
        self.ranked = [int(i) for i in ranked]
        self.picks = list(zip(cols, self.combo))
        self.score: Dict[int, float] = {}                      # several goals: its sets on the scale of all the choices (rank_together)
        self.best = self.ranked[0] if self.ranked else None
        self.goal_col = (qv.get("goal") or {}).get("column")
        self.cond_cols = [c.get("column") for c in qv.get("conditions") or []]
        order = np.argsort(self.p.set_id, kind="stable")       # the runs of each set, in table order
        bounds = np.searchsorted(self.p.set_id[order], np.arange(self.p.n_sets + 1))
        self._rows = [order[bounds[i]:bounds[i + 1]] for i in range(self.p.n_sets)]
        self._cache: Dict[Any, Any] = {}

    def goals(self, i: int) -> List[Dict[str, Any]]:
        """Several goals: each one's number of set i; one: []."""
        objs = self.asked.get("objectives") or []
        d = self.a["data"]
        return [{"column": str(o.get("column")), "value": _f(d[k][i])} for n, o in enumerate(objs) if (k := "#goal" if n == 0 else f"#obj{n}") in d] if len(objs) > 1 else []

    def rank_together(self, tog: Any) -> None:
        """Several goals: its sets in the order of the ranking of all the choices together (missed.Together)."""
        for x in tog.ranked(self.picks):
            i = self.at.get(_key([x["params"].get(c) for c in self.params]))
            if i is not None and np.isfinite(self.rank[i]):
                self.score[i] = x["score"]
        self.ranked.sort(key=lambda i: -self.score.get(i, -np.inf))
        self.best = self.ranked[0] if self.ranked else None

    def _num(self, col: Any) -> np.ndarray:
        """A column of the value's runs as numbers, read once (a big table: millions of runs - never cell by cell)."""
        c = self._cache.get(("n", col))
        if c is None:
            c = self._cache[("n", col)] = pd.to_numeric(self.p.df[col], errors="coerce").to_numpy(dtype=float)
        return c

    def _raw(self, col: Any, rows: np.ndarray) -> List[Any]:
        """A scenario column's values in these runs, as Python values (NaN / NA -> None)."""
        vals = self.p.df[col].iloc[rows].tolist()
        return [None if v is None or v is pd.NA or (isinstance(v, float) and not math.isfinite(v)) else v for v in vals]

    def _per_run(self, col: Any, i: int, rows: np.ndarray) -> List[Optional[float]]:
        if col in self.p.set_cols:                           # one value per set: the same in each of its runs
            return [_f(self.p.set_cols[col][i])] * len(rows)
        if col not in self.p.df.columns:
            return [None] * len(rows)
        v = self._num(col)[rows]
        out = v.tolist()
        if not np.isfinite(v).all():
            out = [x if math.isfinite(x) else None for x in out]
        return out

    def runs(self, i: int) -> Dict[str, Any]:
        """TR2: the set's runs at this value one by one (one per scenario): the goal column and each condition's column
        as they came out - the spread a worst case hides. Whole columns, sliced (owner, 2026-12-06: an 800 MB table's
        Across took minutes - this read every run's cells one by one)."""
        rows = self._rows[i]
        values: Dict[str, List[Any]] = {}
        for h in self.p.holds:                               # TR3: the scenarios and the outputs, for the parallel plot
            values[h] = self._raw(h, rows)
        # each run's scenario named (a hover's words): up to MAX_NAMED runs - past it the numbers still carry every run
        sc = ([", ".join(f"{h} = {values[h][k]}" for h in self.p.holds) for k in range(len(rows))]
              if len(rows) <= MAX_NAMED else [""] * len(rows))
        for c in self.p.outputs[:MAX_OUTPUTS]:
            values[c] = self._per_run(c, i, rows)
        return {"scenario": sc,
                "goal": self._per_run(self.goal_col, i, rows) if self.goal_col else [],
                "conditions": [self._per_run(c, i, rows) for c in self.cond_cols],
                "values": values}


class TooMany(QuestionError):
    """A column of more values than can be studied one by one: said in the reader's language by who shows it (`code`, `args_`)."""

    def __init__(self, column: str, n: int, limit: int, multi: bool = False) -> None:
        self.code, self.args_ = "too_many", {"c": column, "n": n, "max": limit}
        super().__init__(f"{column} has {n} {'combinations' if multi else 'values'} - at most {limit}: keep fewer values in the Columns step (the column's Values)"
                         + (", pair them by index or leave combinations out (Across)" if multi else ""))


def transfer(table: pd.DataFrame, q: Dict, column: Any, values: Optional[Sequence[Any]] = None,
             anchors: Optional[Sequence[Any]] = None, top: int = 1, robust: bool = True,
             pairing: str = "all", drop: Optional[Sequence[Sequence[Any]]] = None,
             progress: Optional[Any] = None, order: Optional[Dict[str, Sequence[Any]]] = None,
             whole: bool = False) -> Dict:
    """The study of `column` value by value (module docstring); TR9: `column` a list = working assumptions, each value a
    combination (`pairing`, `drop`). `anchors`: the values a set is chosen for (default: every value), `ROBUST` among
    them for the robust choice (added by itself when `robust`). `progress(done, total)` is told after each value (a
    job's progress and its cancel: it may raise). R48-B1 (`whole`, no column): the study as asked - one case, every
    run - so the Decide tab opens on the study's own answer (the best set, its margins, the runners-up)."""
    roles = q.get("roles") or {}
    cols = [c for c in dict.fromkeys(_cols(column)) if c]
    if whole and not cols:
        return _whole(table, q, progress)
    if not cols:
        raise QuestionError("Choose a column (or mark working assumptions in the Columns step)")
    if len(cols) > MAX_COLUMNS:
        raise QuestionError(f"{len(cols)} working assumptions - at most {MAX_COLUMNS} at once: mark fewer columns as a "
                            "Working assumption in the Columns step")
    for c in cols:
        if c not in table.columns:
            raise QuestionError(f"No column named {c!r}")
        if roles.get(c) == "output":
            raise QuestionError(f"{c} is an output - choose a parameter or a scenario column to study value by value")
    from svcore.sweep.shape import unused_of
    multi = len(cols) > 1
    name = SEP.join(cols) if multi else cols[0]
    goal = q.get("goal") or {}
    if not goal.get("column"):
        raise QuestionError("Choose what to optimize (the goal) first - a set is chosen for a value by its goal")
    maximize = goal.get("direction", "max") != "min"
    if multi:
        combos = combinations(table, cols, q, pairing, drop)
        vals: List[Any] = [label(c) for c in combos]
    else:
        combos = None
        vals = list(values) if values else column_values(table, cols[0], q)
        if drop:
            gone = {_key([d[0] if isinstance(d, (list, tuple)) else d]) for d in drop}
            vals = [v for v in vals if _key([v]) not in gone]
    if order:                                            # the most likely first (module docstring)
        at = likely_order(vals, combos, cols, order)
        vals = [vals[n] for n in at]
        combos = [combos[n] for n in at] if combos is not None else None
    if len(vals) < 2:
        raise QuestionError(f"{name} has {len(vals)} value(s) - at least two are needed to compare")
    limit = MAX_COMBOS if multi else 50
    if len(vals) > limit:
        raise TooMany(name, len(vals), limit, multi)
    column = cols if multi else cols[0]
    options = not multi and roles.get(cols[0]) == "param"     # TR21: a choice, not an assumption (module docstring)
    if options:
        robust, anchors = False, []
    per = []
    for n, v in enumerate(vals):
        per.append(_Value(table, q, column, v, combos[n] if combos else None))
        if progress:
            progress(n + 1, len(vals))
    tog = Together(table, q) if options and several_goals(q) else None
    for V in per if tog else []:
        V.rank_together(tog)
    params = per[0].params
    labels = [c.get("label") or f"{c.get('column')} {c.get('op')} {c.get('value')}" for c in per[0].a["conditions"]]
    columns = [c.get("column") for c in _question_for(q, column).get("conditions") or []]
    ops = [None if c.get("in") is not None else c.get("op") for c in _question_for(q, column).get("conditions") or []]
    top = max(1, min(int(top or 1), 20))

    def sign(x: float) -> float:
        return x if maximize else -x

    def at_value(k: Tuple[str, ...], V: _Value) -> Dict[str, Any]:
        i = V.at.get(k)
        if i is None:
            return {"value": V.value, "ran": False}
        conds = []
        for c, lim in zip(V.conds, V.limits):
            m = _f(c["margin"][i])
            scale = abs(lim) if lim not in (None, 0.0) else 1.0
            conds.append({"ok": bool(c["ok"][i]), "worst": _f(c["worst"][i]), "margin": m,
                          "norm": None if m is None else m / scale})
        binding = None
        with_m = [(c["norm"], j) for j, c in enumerate(conds) if c["norm"] is not None]
        if with_m:
            binding = min(with_m)[1]
        g = _f(V.goal[i]) if V.goal is not None else None
        best = _f(V.goal[V.best]) if V.goal is not None and V.best is not None else None
        loss = None if g is None or best is None else sign(best) - sign(g)
        return {"value": V.value, "ran": True, "holds": bool(V.holds[i]), "complete": bool(V.complete[i]),
                "goal": g, **({"goals": gs} if (gs := V.goals(i)) else {}), "best": best, "loss": loss,
                "lossPct": None if loss is None or not best else 100.0 * loss / abs(best),
                "rank": int(V.rank[i]) if np.isfinite(V.rank[i]) else None, "of": len(V.ranked),
                "conditions": conds, "binding": binding, "runs": V.runs(i)}

    def told(k: Tuple[str, ...], V: _Value) -> Dict[str, Any]:
        """A chosen set at a value: where a run of it gave no result it neither holds nor fails - `lacks` says where, and it is
        drawn as a value it was not run at."""
        i = V.at.get(k)
        if i is None or not V.open[i]:
            return at_value(k, V)
        at = lacks_at(V.p, V.asked, i)
        one = V.p.holds[0] if len(V.p.holds) == 1 else ""       # wind 0, 5; several scenario columns: each combination of them
        where = f"{one} " + ", ".join(_fmt_v(x[one]) for x in at[:3]) if one and at else "; ".join(", ".join(f"{h} {_fmt_v(v)}" for h, v in x.items()) for x in at[:3])
        return {"value": V.value, "ran": False, "lacks": where + (" …" if len(at) > 3 else "")}

    def sensitivity(anchor: Any, cells: List[Dict[str, Any]]) -> Optional[List[Dict[str, Any]]]:
        """TR9: each assumption alone wrong - the cells whose combination differs from the anchor's in that column only."""
        if not multi or anchor == ROBUST:
            return None
        A = next((x for x in per if _key([x.value]) == _key([anchor])), None)
        if A is None:
            return None
        out = []
        for j, c in enumerate(cols):
            near = [cell for W, cell in zip(per, cells)
                    if W is not A and all((_key([W.combo[m]]) == _key([A.combo[m]])) == (m != j) for m in range(len(cols)))]
            ran = [x for x in near if x.get("ran")]
            losses = [x["loss"] for x in ran if x["holds"] and x.get("loss") is not None]     # a failed cell's loss means nothing
            pcts = [x["lossPct"] for x in ran if x["holds"] and x.get("lossPct") is not None]
            out.append({"column": c, "cells": len(near), "ran": len(ran), "fails": sum(1 for x in ran if not x["holds"]),
                        "worstLoss": max(losses) if losses else None, "worstLossPct": max(pcts) if pcts else None})
        return out

    def entry(anchor: Any, k: Tuple[str, ...], place: int, V: _Value, i: int) -> Dict[str, Any]:
        d = V.a["data"]
        cells = [told(k, W) for W in per]
        ok = [c for c in cells if c.get("ran")]
        gs = [c["goal"] for c in ok if c.get("goal") is not None]
        return {"anchor": anchor, "place": place, "sensitivity": sensitivity(anchor, cells),
                "params": {c: _py(d[c][i]) for c in params},
                "at": cells,
                "holdsIn": sum(1 for c in ok if c["holds"]), "ranIn": len(ok),
                "worstGoal": (min(gs) if maximize else max(gs)) if gs else None,
                "maxLoss": max((c["loss"] for c in ok if c["holds"] and c.get("loss") is not None), default=None)}

    want = [] if options else list(anchors) if anchors else list(vals)
    if robust and ROBUST not in want:
        want.append(ROBUST)
    chosen: List[Dict[str, Any]] = []
    for an in want:
        if an == ROBUST:
            for place, (k, R, i) in enumerate(_robust(per, maximize)[:top], 1):
                chosen.append(entry(ROBUST, k, place, R, i))
            continue
        A = next((x for x in per if _key([x.value]) == _key([an])), None)
        if A is None:
            raise QuestionError(f"{column} = {an}: not one of the values studied")
        for place, i in enumerate(A.ranked[:top], 1):
            chosen.append(entry(A.value, A.keys[i], place, A, i))
    opts = _options(per, top, maximize, at_value, [c for c in unused_of(table, q) if c not in cols], tog) if options else None
    every = [sum(k in V.at and not V.open[V.at[k]] for V in per) == len(per) for k in {k for V in per for k in V.keys}]
    return {
        "kind": "options" if options else "assume", **({"options": opts["options"], "differs": opts["differs"],
                                                        "bestOption": opts["best"], "apart": opts["apart"], "unused": opts["unused"]} if opts else {}),
        # how many sets were run (with a result) at every value, and of how many: "none fits them all" is known of those only
        "everywhere": int(sum(every)), "sets": len(every),
        # inside one value the sets were measured in different scenarios: its best is not the best over them
        "inside": not options and any(int(weighed(V.p).max(initial=0)) > 0 for V in per),
        "column": name, "values": vals, "params": params, "scenarios": list(per[0].p.holds),
        # TR9: the working assumptions and each value's combination (one column: [column], each value alone)
        "columns": cols, "combos": [[_py(x) for x in V.combo] for V in per], "pairing": pairing if multi else "all",
        "order": {c: [_py(x) for x in v] for c, v in (order or {}).items() if c in cols} or None,
        "outputs": list(per[0].p.outputs[:MAX_OUTPUTS]), "goals": [str(o.get("column")) for o in q.get("objectives") or []],
        "goal": {"column": goal["column"], "direction": "max" if maximize else "min"},
        "conditions": [{"label": lab, "column": col, "op": op, "limit": lim}
                       for lab, col, op, lim in zip(labels, columns, ops, per[0].limits)],
        "perValue": [{"value": V.value, "sets": int(V.p.n_sets), "holding": int(V.holds.sum()), "open": int(V.open.sum()),
                      "bestRuns": None if V.best is None else V.runs(V.best),
                      "best": None if V.best is None or V.goal is None else _f(V.goal[V.best]), "goals": [] if V.best is None else V.goals(V.best),
                      # TR10: what the goal gets there over every set that holds (the band of the goal's chart)
                      "goalRange": _range(V),
                      "bestParams": None if V.best is None else {c: _py(V.a["data"][c][V.best]) for c in params},
                      "runs": int(len(V.p.df))} for V in per],
        "chosen": chosen,
        "top": top,
        "every": None if options else _every(per, name, params, cols if multi else []),
        **({} if options else {"grid": _grid(per, q, column, params, maximize)}),
    }


WHOLE = "*all*"          # R48-B1: the one case of the study as asked (no column studied value by value)


def _whole(table: pd.DataFrame, q: Dict, progress: Optional[Any] = None) -> Dict:
    """R48-B1: the study as asked as one case (every run): the decision grid of its sets, as transfer() shapes it."""
    goal = q.get("goal") or {}
    if not goal.get("column"):
        raise QuestionError("Choose what to optimize (the goal) first - a set is chosen for a value by its goal")
    maximize = goal.get("direction", "max") != "min"
    V = _Value(table, q, [], WHOLE, [])
    if progress:
        progress(1, 1)
    asked = _question_for(q, []).get("conditions") or []
    return {
        # C4: judged where each set was measured - the page says so, never "in every scenario"
        "where": is_ready(V.p) and bool((V.p.covered < V.p.n_combos).any()),
        "kind": "whole", "column": "", "columns": [], "values": [WHOLE], "combos": [[]], "pairing": "all", "order": None,
        "params": V.params, "scenarios": list(V.p.holds), "outputs": list(V.p.outputs[:MAX_OUTPUTS]),
        "goal": {"column": goal["column"], "direction": "max" if maximize else "min"},
        "conditions": [{"label": a.get("label") or f"{c.get('column')} {c.get('op')} {c.get('value')}", "column": col,
                        "op": None if c.get("in") is not None else c.get("op"), "limit": lim}
                       for a, c, col, lim in zip(V.a["conditions"], asked, V.cond_cols, V.limits)],
        "perValue": [{"value": WHOLE, "sets": int(V.p.n_sets), "holding": int(V.holds.sum()), "bestRuns": None,
                      "best": None if V.best is None or V.goal is None else _f(V.goal[V.best]), "goalRange": _range(V),
                      "bestParams": None if V.best is None else {c: _py(V.a["data"][c][V.best]) for c in V.params},
                      "runs": int(len(V.p.df))}],
        "chosen": [], "top": 1, "every": None,
        "grid": _grid([V], q, [], V.params, maximize),
        "leftAt": _left_each(V),
    }


def _left_each(V: "_Value") -> Optional[Dict[str, Any]]:
    """What each set of the grid was measured at, by the columns not used: {columns, of: [a text for each column] per set}; None: nothing
    varies there, or every set was measured at the same - then it tells none of them apart."""
    from svcore.sweep.shape import unused_in
    names = unused_in(V.p)
    raw = V.p.trail.raw if V.p.trail is not None else V.p.df
    of = [[""] * len(names) for _ in range(V.p.n_sets)]
    for j, c in enumerate(names):
        d = pd.DataFrame({"s": V.p.set_id, "v": raw[c].loc[V.p.row_id].to_numpy()}).dropna().drop_duplicates()
        for i, g in d.groupby("s")["v"]:
            v = sorted(g.tolist(), key=in_order)
            of[int(i)][j] = ", ".join(_fmt_v(x) for x in v[:3]) + (" …" if len(v) > 3 else "")
    return {"columns": names, "of": of} if len({tuple(x) for x in of}) > 1 else None


def closest_index(V: "_Value") -> Optional[int]:
    """The set that misses its limits by the least (each margin scaled by its limit, the worst of them the highest) -
    shown when no set holds (TR21's options, SX3's branches). None: no condition, or no margin known."""
    if not V.conds:
        return None
    worst = np.full(V.p.n_sets, np.inf)
    for c, lim in zip(V.conds, V.limits):
        scale = abs(lim) if lim not in (None, 0.0) else 1.0
        m = np.asarray(c["margin"], float) / scale
        worst = np.minimum(worst, np.where(np.isfinite(m), m, -np.inf))
    if not np.isfinite(worst).any():
        return None
    return int(np.argmax(np.where(np.isfinite(worst), worst, -np.inf)))


def _options(per: List["_Value"], top: int, maximize: bool, at_value: Any, unused: Sequence[str] = (), tog: Any = None) -> Dict[str, Any]:
    """TR21: each option's best sets of the other parameters (at its own value: its conditions, the limiting one, its
    goal), the best option, each one's price against it, and the other parameters that change with the option."""
    from svcore.sweep.options import elsewhere, set_beside
    from svcore.sweep.shape import left_at
    sign = (lambda x: x) if maximize else (lambda x: -x)
    bests = [(n, _f(V.goal[V.best])) for n, V in enumerate(per) if V.best is not None and V.goal is not None]
    bests = [(n, g) for n, g in bests if g is not None]
    best_n, best_g = max(bests, key=lambda x: per[x[0]].score.get(per[x[0]].best or 0, -np.inf) if tog else sign(x[1])) if bests else (None, None)
    out = []
    for n, V in enumerate(per):
        sets = []
        for place, i in enumerate(V.ranked[:top], 1):
            a = at_value(V.keys[i], V)
            a.pop("runs", None)
            sets.append({"place": place, "left": left_at(V.p, unused, i), "params": {c: _py(V.a["data"][c][i]) for c in V.params}, **a})
        for s in sets:                                   # each set's price against the best option's best
            pr = None if s.get("goal") is None or best_g is None else sign(best_g) - sign(s["goal"])
            s["price"], s["pricePct"] = pr, None if pr is None or not best_g else 100.0 * pr / abs(best_g)
        g = sets[0]["goal"] if sets else None
        price = None if g is None or best_g is None else sign(best_g) - sign(g)
        closest = None
        ci = closest_index(V) if not sets else None
        if ci is not None:                               # none holds: the set that misses its limits by the least
            closest = {"params": {c: _py(V.a["data"][c][ci]) for c in V.params}, **at_value(V.keys[ci], V)}
            closest.pop("runs", None)
        out.append({"value": V.value, "sets": int(V.p.n_sets), "holding": int(V.holds.sum()), "open": int(V.open.sum()), "best": g, "closest": closest,
                    "price": price, "pricePct": None if price is None or not best_g else 100.0 * price / abs(best_g),
                    "top": sets, "bestRuns": None if V.best is None else V.runs(V.best)})
    first = next((o["top"][0] for n, o in enumerate(out) if n == best_n and o["top"]), None)
    for o in out:                                        # (measured at another value of what is not taken into account; several goals: one of them is no price)
        o["elsewhere"] = bool(o["top"]) and elsewhere(o["top"][0], first)
        for s in o["top"]:
            if s is not first and (tog or elsewhere(s, first)):
                s["price"] = s["pricePct"] = None
        if o["top"] and o["top"][0] is not first and (tog or o["elsewhere"]):
            o["price"] = o["pricePct"] = None
    each = set_beside(per, sign, tog)
    if each is not None:                                 # no best over them, no price, nothing that "changes with the choice"
        for o, x in zip(out, each):
            o.update(each=x, price=None, pricePct=None)
            for s in o["top"]:
                s["price"] = s["pricePct"] = None
        return {"options": out, "differs": [], "best": None, "apart": True, "unused": list(unused)}
    params = per[0].params
    firsts = [o["top"][0]["params"] for o in out if o["top"]]
    differs = [p for p in params if len({_key([f.get(p)]) for f in firsts}) > 1]
    return {"options": out, "differs": differs, "best": None if best_n is None else per[best_n].value, "apart": False, "unused": list(unused)}


PAGE_RUNS = 2000        # a cell's runs sent to the page one by one up to this; past it, by height step (for_page)
PAGE_LEVELS = 400


def _levels(vals: List[Optional[float]]) -> Tuple[List[float], List[int]]:
    """A cell's runs of one column as the page draws them: each occupied height step (of PAGE_LEVELS between the least
    and the most, those two exact) and how many runs are in it - every run counted, none drawn twice."""
    a = np.asarray([np.nan if v is None else v for v in vals], float)
    a = a[np.isfinite(a)]
    if not len(a):
        return [], []
    lo, hi = float(a.min()), float(a.max())
    if hi <= lo:
        return [lo], [int(len(a))]
    k = np.round((a - lo) / (hi - lo) * (PAGE_LEVELS - 1)).astype(int)
    u, n = np.unique(k, return_counts=True)
    ys = lo + u * (hi - lo) / (PAGE_LEVELS - 1)
    ys[0], ys[-1] = lo, hi
    return ys.tolist(), n.astype(int).tolist()


def for_page(r: Dict, cap: int = PAGE_RUNS) -> Dict:
    """The answer as the app's tab gets it (owner, 2026-12-06: an 800 MB table froze the page): a cell with more runs
    than `cap` comes as height steps with their counts (`runs.w`, `runs.n`) instead of every run one by one - the
    violins still count every run; the run-by-run lines (the parallel plot) are the report's. The answer itself is not
    changed (it is shared, transfer_spec)."""
    def cell(a: Dict) -> Dict:
        ru = a.get("runs")
        if not ru or len(ru.get("goal") or []) <= cap and all(len(c) <= cap for c in ru.get("conditions") or []):
            return a
        g, gw = _levels(ru.get("goal") or [])
        cs = [_levels(c) for c in ru.get("conditions") or []]
        n = max(len(ru.get("goal") or []), *(len(c) for c in ru.get("conditions") or [[]]))
        return {**a, "runs": {"scenario": [], "goal": g, "conditions": [c[0] for c in cs], "values": {},
                              "w": {"goal": gw, "conditions": [c[1] for c in cs]}, "n": n}}
    chosen = [{**c, "at": [cell(a) for a in c["at"]]} for c in r["chosen"]]
    per = [{**pv, "bestRuns": None} for pv in r["perValue"]]
    out = {**r, "chosen": chosen, "perValue": per, "every": None}
    if r.get("options") is not None:                     # TR21: each option's best set - its goal, run by run or by steps
        def best_runs(ru: Optional[Dict]) -> Optional[Dict]:
            g = (ru or {}).get("goal") or []
            if len(g) <= cap:
                return {"goal": g} if ru else None
            ys, w = _levels(g)
            return {"goal": ys, "w": w, "n": len(g)}
        out["options"] = [{**o, "bestRuns": best_runs(o.get("bestRuns"))} for o in r["options"]]
    out.pop("leftAt", None)
    out.pop("grid", None)                                # TR14: the decision page's, never the tab's
    return out


def spec_columns(q: Dict, spec: Dict) -> List[str]:
    """TR9: what a study's *Across* studies - the spec's columns, else the question's working assumptions (`assume`,
    the Columns step), else the one column of a study saved before them."""
    cols = [c for c in (spec.get("columns") or []) if c]
    if not cols:
        cols = [c for c in (q.get("assume") or []) if c]
    if not cols and spec.get("column"):
        cols = [str(spec["column"])]
    return cols


# the last answers, by table and question (owner, 2026-12-06: an 800 MB table - the tab, *Put in the report* and each
# of the report's [[sweep across KEY]] parts asked the same question again, minutes each): the table held weakly, so a
# closed table's memory goes with it
_MEMO: "OrderedDict[str, Tuple[Any, Dict]]" = OrderedDict()
MEMO_SIZE = 4
_ASKS = ("columns", "column", "anchors", "top", "robust", "pairing", "drop", "order", "whole")      # what the answer depends on


def transfer_spec(table: pd.DataFrame, q: Dict, spec: Dict, progress: Optional[Any] = None) -> Dict:
    """`transfer` as a study's settings ask it (the app's tab, the report's parts, the command line, the job) - the same
    question on the same table answered once (the answer is shared: read it, never change it)."""
    try:
        key = json.dumps([id(table), table.shape, q, {k: spec.get(k) for k in _ASKS}], sort_keys=True, default=str)
    except (TypeError, ValueError):
        key = ""
    hit = _MEMO.get(key) if key else None
    if hit is not None and hit[0]() is table:
        _MEMO.move_to_end(key)
        if progress:
            progress(1, 1)
        return hit[1]
    from svcore.sweep.by_values import settled
    r = _transfer_spec(table, settled(table, q), spec, progress)          # (settled on the whole table: each value's answer sees its own rows only)
    if key:
        _MEMO[key] = (weakref.ref(table), r)
        while len(_MEMO) > MEMO_SIZE:
            _MEMO.popitem(last=False)
    return r


def _transfer_spec(table: pd.DataFrame, q: Dict, spec: Dict, progress: Optional[Any] = None) -> Dict:
    cols = spec_columns(q, spec)
    # what the study assumes is the case it plans for: it comes first, whatever the order of the others
    cnt = q.get("counting")
    own = q.get("assumed")
    assumed: Dict[str, Any] = own if isinstance(own, dict) else getattr(cnt, "assumed", None) or {}
    order = {**(spec.get("order") or {})}
    for c in cols:
        if assumed.get(c) is not None:
            order[c] = [assumed[c], *(x for x in order.get(c) or [] if _key([x]) != _key([assumed[c]]))]
    r = transfer(table, q, cols if len(cols) > 1 else (cols[0] if cols else ""), anchors=spec.get("anchors") or None,
                    top=int(spec.get("top") or 1), robust=spec.get("robust", True) is not False,
                    pairing=str(spec.get("pairing") or "all"), drop=spec.get("drop") or None, progress=progress,
                    order=order or None, whole=bool(spec.get("whole")))
    r = {**r, "verdict": _verdict(table, q)}
    mine = q.get("chosen")
    if not isinstance(mine, dict) or not isinstance(mine.get("set"), dict):
        return r
    src = (r["verdict"] or {}).get("source")                # (of several tables: the one it was chosen from, never the same values in another)
    return {**r, "decided": {**({src: mine["table"]} if src and mine.get("table") else {}), **mine["set"]}}


def _verdict(table: pd.DataFrame, q: Dict) -> Optional[Dict[str, Any]]:
    """What the study concludes, for the decision pages to print (W9: they decide nothing of their own): the head, the best by its
    values while it is final, how many can be judged, which column says the table; measured in some scenarios only: the best in each."""
    from svcore.sweep.conclusion import conclusion
    from svcore.sweep.evaluate import source_of
    from svcore.sweep.headline import NOT_FINAL
    from svcore.sweep.missed import missed
    try:
        p = prepare(table, {k: v for k, v in q.items() if k not in ("assume", "prefer", "chosen")})
        a = answer(p, p.asked[1] if p.asked else q)
        c = conclusion(p, a, q)
    except (QuestionError, KeyError, ValueError):              # (the page has its numbers all the same)
        return None
    head, best = c.get("head"), c.get("best")
    if not head:
        return None
    final = head["state"] not in (*NOT_FINAL, "by_scenario")
    src = source_of(p.df) or source_of(table) or ""
    each = missed(p, q, a["data"]["#holds"] == 1, src) if head["state"] == "by_scenario" else None
    def whole(i: int) -> Dict[str, Any]:                      # (with the table it is from: two may have the same values)
        return {x: _py(a["data"][x][i]) for x in p.params}
    return {"head": head, "final": final, "star": whole(best["set"]) if head["state"] in ("ok", "luck") and best else None,
            # the numbers of Results' list: its places where a limit tells how each stands, else (None) the ranking's own
            "places": [{"n": x["n"], "values": whole(x["set"])} for x in c["places"] if not x["star"]] if head["state"] == "ok" and any(x["stands"] for x in c["places"]) else None, "unknown": int(a["counts"].get("unknown", 0)), "source": src,
            "each": (each or {}).get("each"), "left": c["left"]}


def _every(per: List[_Value], column: str, params: List[str], assume: Sequence[str] = ()) -> Optional[Dict[str, Any]]:
    """TR6 (owner, 2026-12-04: "the filter is to show robustness against the parameter set"): every set's runs at every
    value - its parameters, the value, the scenarios, the outputs, its rank and whether it holds there - for the
    report's own parallel plot (filter a scenario or a limit, see which parameters are left). None past MAX_EVERY."""
    total = sum(len(V.p.df) for V in per)
    if total > MAX_EVERY:
        return None
    cols = [*params, *per[0].p.holds, *per[0].p.outputs[:MAX_OUTPUTS]]
    runs: List[Dict[str, Any]] = []
    for V in per:
        df = V.p.df
        sid = V.p.set_id
        data = {c: df[c].tolist() for c in cols if c in df.columns}
        for k in range(len(df)):
            i = int(sid[k])
            row = {c: _py(v[k]) for c, v in data.items()}
            for c in V.p.outputs[:MAX_OUTPUTS]:
                if c in V.p.set_cols:
                    row[c] = _f(V.p.set_cols[c][i])
                elif isinstance(row.get(c), float) and row[c] != row[c]:
                    row[c] = None
            row[column] = V.value
            for c, v in zip(assume, V.combo):                  # TR9: each assumption's own value too
                row[c] = _py(v)
            row["#rank"] = int(V.rank[i]) if np.isfinite(V.rank[i]) else None
            row["#holds"] = bool(V.holds[i])
            runs.append(row)
    return {"columns": cols, "runs": runs}


# TR14 (owner, 2026-12-07): the decision page's numbers - one cell per parameter set and case, made from the answers
# above (one vectorised pass per case and column), so the page can answer a what-if (a limit moved, a condition off, a
# case or a parameter value left out) exactly without the server and without sending every run
GRID_STATS = ("lo", "hi", "mean", "p90hi", "p90lo", "nan")
GRID_RUNS = 100_000      # every run carried one by one (the violins' dots, a scenario value left out) up to this
GRID_CELLS = 250_000     # set x case cells past which the page would be too heavy: refused with a clear message
EDITABLE_OPS = ("<=", "<", ">=", ">")


def _jv(x: Any) -> Any:
    v = _py(x)
    return None if isinstance(v, float) and not math.isfinite(v) else v


def _stats(x: np.ndarray, sid: np.ndarray, n: int) -> Dict[str, List[Any]]:
    """Per set: the least, the largest, the mean, both P90s (nearest rank over the finite values: k = ceil(0.9 m) - 1;
    `p90hi` = s[k] for a column where high is bad, `p90lo` = s[m-1-k] where low is bad) and the non-finite count - the
    finite values only, as evaluate.py's worst case (an empty output fails its condition: that is `nan`)."""
    fin = np.isfinite(x)
    order = np.lexsort((np.where(fin, x, np.inf), sid))          # by set, then by value, the empty ones last
    xs, ss = x[order], sid[order]
    start = np.searchsorted(ss, np.arange(n))
    m = np.bincount(sid[fin], minlength=n)
    total = np.bincount(sid, minlength=n)
    has = m > 0
    k = np.maximum(np.ceil(0.9 * m).astype(np.int64) - 1, 0)
    pick = lambda off: np.where(has, xs[np.minimum(start + off, len(xs) - 1)] if len(xs) else np.nan, np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = np.bincount(sid[fin], weights=x[fin], minlength=n) / m
    out = {"lo": pick(np.zeros(n, np.int64)), "hi": pick(np.maximum(m - 1, 0)), "mean": np.where(has, mean, np.nan),
           "p90hi": pick(k), "p90lo": pick(np.maximum(m - 1 - k, 0))}
    res: Dict[str, List[Any]] = {a: [_f(v) for v in b.tolist()] for a, b in out.items()}
    res["nan"] = (total - m).astype(int).tolist()
    return res


def _grid(per: List[_Value], q: Dict, column: Any, params: List[str], maximize: bool) -> Dict[str, Any]:
    """The set x case grid (see GRID_*): `sets` the union of every case's sets (first seen first), per case each of its
    sets' place in it (`set`; its own order is the tie-break of the answer's stable ranking), whether it ran every
    scenario, each carried column's numbers (`_stats`) and each fixed condition's verdict (the backend's own: a
    condition the page cannot edit). Carried: the goal and the editable conditions' columns, and every other output
    when the runs are carried one by one (`runs`: each run's set, scenario and values - up to GRID_RUNS)."""
    V0 = per[0]
    total = sum(len(V.p.df) for V in per)
    carry_runs = total <= GRID_RUNS
    cmeta = []
    asked = _question_for(q, column).get("conditions") or []           # the conditions each case's answer has
    for c, col, lim in zip(asked, V0.cond_cols, V0.limits):
        editable = (c.get("in") is None and c.get("op") in EDITABLE_OPS and (c.get("mode") or "all") == "all"
                    and col not in V0.p.set_cols and col in V0.p.df.columns and lim is not None)
        cmeta.append({"column": col, "op": None if c.get("in") is not None else c.get("op"), "limit": lim,
                      "mode": c.get("mode") or "all", "editable": bool(editable)})
    wanted = list(dict.fromkeys([V0.goal_col, *[c["column"] for c in cmeta if c["editable"]],
                               *(V0.p.outputs if carry_runs else [])]))
    cols: List[str] = [c for c in wanted if c and (c in V0.p.df.columns or c in V0.p.set_cols)]
    union: Dict[Tuple[str, ...], int] = {}
    sets: List[List[Any]] = []
    cases = []
    cells = 0
    for V in per:
        idx = []
        for i, k in enumerate(V.keys):
            if k not in union:
                union[k] = len(sets)
                sets.append([_jv(V.a["data"][c][i]) for c in params])
            idx.append(union[k])
        cells += len(idx)
        n = V.p.n_sets
        stats: Dict[str, Any] = {}
        for c in cols:
            if c in V.p.set_cols:
                v = np.asarray(V.p.set_cols[c], float)
                cnt = np.bincount(V.p.set_id, minlength=n)
                fv = [_f(x) for x in v.tolist()]
                stats[c] = {**{a: fv for a in GRID_STATS if a != "nan"},
                            "nan": [0 if f is not None else int(m) for f, m in zip(fv, cnt.tolist())]}
            else:
                stats[c] = _stats(V._num(c), V.p.set_id, n)
        case: Dict[str, Any] = {
            "value": V.value, "combo": [_jv(x) for x in V.combo], "scenarios": int(V.p.n_combos),
            "set": idx, "complete": [int(x) for x in (V.complete & ~V.open).tolist()],
            "stats": stats,
            "fixed": [[int(x) for x in np.asarray(V.conds[j]["ok"], bool).tolist()]
                      for j, m in enumerate(cmeta) if not m["editable"]]}
        if carry_runs:
            if V.p.holds:                                    # each run's scenario: an index into its distinct values
                hd = V.p.df[V.p.holds]
                codes = hd.groupby(V.p.holds, sort=False, dropna=False).ngroup().to_numpy()
                first = np.unique(codes, return_index=True)[1]
                names = [[_jv(x) for x in hd.iloc[int(r_)].tolist()] for r_ in first]
            else:
                codes, names = np.zeros(len(V.p.df), np.int64), [[]]
            case["runs"] = {"set": [idx[i] for i in V.p.set_id.tolist()], "scen": codes.astype(int).tolist(),
                            "scenarios": names,
                            "values": {c: [_f(x) for x in (np.asarray(V.p.set_cols[c], float)[V.p.set_id] if c in V.p.set_cols
                                                          else V._num(c)).tolist()] for c in cols}}
        cases.append(case)
    unsupported = []
    if (q.get("combine") or "and") == "or" and len(cmeta) > 1:
        unsupported.append("combine")
    if len(q.get("objectives") or []) >= 2 or q.get("rankBy") == "pareto":
        unsupported.append("objectives")
    if any(c in V0.p.params for c in (q.get("robust") or {})):
        unsupported.append("robust")
    return {"params": params, "sets": sets, "columns": cols, "conditions": cmeta, "cases": cases,
            "goal": {"column": V0.goal_col, "direction": "max" if maximize else "min",
                     "judge": (q.get("goal") or {}).get("judge") or "worst"},
            "ready": is_ready(V0.p), "scenarioColumns": list(V0.p.holds), "outputs": list(V0.p.outputs), "runs": total,
            "carriesRuns": carry_runs, "cells": cells, "unsupported": unsupported}


def _robust(per: List[_Value], maximize: bool) -> List[Tuple[Tuple[str, ...], _Value, int]]:
    """The sets that ran in every value and hold in every one, best worst-case goal first."""
    first = per[0]
    out = []
    for i, k in enumerate(first.keys):
        gs = []
        for V in per:
            j = V.at.get(k)
            if j is None or not V.holds[j] or V.goal is None or not np.isfinite(V.goal[j]):
                break
            gs.append(float(V.goal[j]))
        else:
            out.append(((min(gs) if maximize else max(gs)), k, i))
    out.sort(key=lambda x: -x[0] if maximize else x[0])
    return [(k, first, i) for _, k, i in out]
