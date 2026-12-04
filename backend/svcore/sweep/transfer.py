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
"""
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from svcore.sweep.evaluate import QuestionError, _condition, _py, answer, prepare

ROBUST = "*"            # the anchor "every value": the best worst case of the sets that hold in all of them
MAX_OUTPUTS = 40        # the outputs carried run by run (a colour for the parallel plot): enough for a wide table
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


def _match(s: pd.Series, v: Any) -> np.ndarray:
    if pd.api.types.is_numeric_dtype(s):
        try:
            return (s.to_numpy(dtype=float) == float(v))
        except (TypeError, ValueError):
            return np.zeros(len(s), bool)
    return (s.astype(str) == str(v)).to_numpy()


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


def _question_for(q: Dict, column: str) -> Dict:
    """The question for the runs of one value: the column no longer a parameter or a scenario (one value now)."""
    qv = {**q, "roles": {**(q.get("roles") or {}), column: "ignore"}}
    hv = dict(q.get("holdValues") or {})
    hv.pop(column, None)
    qv["holdValues"] = hv
    qv.pop("split", None)
    qv["conditions"] = [c for c in q.get("conditions") or [] if c.get("column") != column]
    return qv


class _Value:
    """One value's answer, ready to be looked up by a set's parameters."""

    def __init__(self, table: pd.DataFrame, q: Dict, column: str, value: Any):
        self.value = value
        rows = table[_match(table[column], value)]
        if not len(rows):
            raise QuestionError(f"{column} = {value}: no runs with this value")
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
        self.holds = d["#holds"] == 1
        self.complete = d["#complete"] == 1
        ranked = [i for i in np.argsort(self.rank, kind="stable") if np.isfinite(self.rank[i])]
        self.ranked = [int(i) for i in ranked]
        self.best = self.ranked[0] if self.ranked else None
        self.goal_col = (qv.get("goal") or {}).get("column")
        self.cond_cols = [c.get("column") for c in qv.get("conditions") or []]
        order = np.argsort(self.p.set_id, kind="stable")       # the runs of each set, in table order
        bounds = np.searchsorted(self.p.set_id[order], np.arange(self.p.n_sets + 1))
        self._rows = [order[bounds[i]:bounds[i + 1]] for i in range(self.p.n_sets)]

    def _per_run(self, col: Any, i: int, rows: np.ndarray) -> List[Optional[float]]:
        if col in self.p.set_cols:                           # one value per set: the same in each of its runs
            return [_f(self.p.set_cols[col][i])] * len(rows)
        if col not in self.p.df.columns:
            return [None] * len(rows)
        v = pd.to_numeric(self.p.df[col].iloc[rows], errors="coerce").to_numpy(dtype=float)
        return [_f(x) for x in v]

    def runs(self, i: int) -> Dict[str, Any]:
        """TR2: the set's runs at this value one by one (one per scenario): the goal column and each condition's column
        as they came out - the spread a worst case hides."""
        rows = self._rows[i]
        sc = []
        for r in rows:
            sc.append(", ".join(f"{h} = {_py(self.p.df[h].iloc[r])}" for h in self.p.holds))
        values: Dict[str, List[Any]] = {}
        for h in self.p.holds:                               # TR3: the scenarios and the outputs, for the parallel plot
            values[h] = [_py(self.p.df[h].iloc[r]) for r in rows]
        for c in self.p.outputs[:MAX_OUTPUTS]:
            values[c] = self._per_run(c, i, rows)
        return {"scenario": sc,
                "goal": self._per_run(self.goal_col, i, rows) if self.goal_col else [],
                "conditions": [self._per_run(c, i, rows) for c in self.cond_cols],
                "values": values}


def transfer(table: pd.DataFrame, q: Dict, column: str, values: Optional[Sequence[Any]] = None,
             anchors: Optional[Sequence[Any]] = None, top: int = 1, robust: bool = True) -> Dict:
    """The study of `column` value by value (module docstring). `anchors`: the values a set is chosen for (default:
    every value), `ROBUST` among them for the robust choice (added by itself when `robust`)."""
    roles = q.get("roles") or {}
    if column not in table.columns:
        raise QuestionError(f"No column named {column!r}")
    if roles.get(column) == "output":
        raise QuestionError(f"{column} is an output - choose a parameter or a scenario column to study value by value")
    goal = q.get("goal") or {}
    if not goal.get("column"):
        raise QuestionError("Choose what to optimize (the goal) first - a set is chosen for a value by its goal")
    maximize = goal.get("direction", "max") != "min"
    vals = list(values) if values else column_values(table, column, q)
    if len(vals) < 2:
        raise QuestionError(f"{column} has {len(vals)} value(s) - at least two are needed to compare")
    if len(vals) > 50:
        raise QuestionError(f"{column} has {len(vals)} values - choose at most 50 (Keep only these values)")
    per = [_Value(table, q, column, v) for v in vals]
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
                "goal": g, "best": best, "loss": loss,
                "lossPct": None if loss is None or not best else 100.0 * loss / abs(best),
                "rank": int(V.rank[i]) if np.isfinite(V.rank[i]) else None, "of": len(V.ranked),
                "conditions": conds, "binding": binding, "runs": V.runs(i)}

    def entry(anchor: Any, k: Tuple[str, ...], place: int, V: _Value, i: int) -> Dict[str, Any]:
        d = V.a["data"]
        cells = [at_value(k, W) for W in per]
        ok = [c for c in cells if c.get("ran")]
        gs = [c["goal"] for c in ok if c.get("goal") is not None]
        return {"anchor": anchor, "place": place,
                "params": {c: _py(d[c][i]) for c in params},
                "at": cells,
                "holdsIn": sum(1 for c in ok if c["holds"]), "ranIn": len(ok),
                "worstGoal": (min(gs) if maximize else max(gs)) if gs else None,
                "maxLoss": max((c["loss"] for c in ok if c["holds"] and c.get("loss") is not None), default=None)}

    want = list(anchors) if anchors else list(vals)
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
    return {
        "column": column, "values": vals, "params": params, "scenarios": list(per[0].p.holds),
        "outputs": list(per[0].p.outputs[:MAX_OUTPUTS]),
        "goal": {"column": goal["column"], "direction": "max" if maximize else "min"},
        "conditions": [{"label": lab, "column": col, "op": op, "limit": lim}
                       for lab, col, op, lim in zip(labels, columns, ops, per[0].limits)],
        "perValue": [{"value": V.value, "sets": int(V.p.n_sets), "holding": int(V.holds.sum()),
                      "bestRuns": None if V.best is None else V.runs(V.best),
                      "best": None if V.best is None or V.goal is None else _f(V.goal[V.best]),
                      "bestParams": None if V.best is None else {c: _py(V.a["data"][c][V.best]) for c in params},
                      "runs": int(len(V.p.df))} for V in per],
        "chosen": chosen,
        "top": top,
        "every": _every(per, column, params),
    }


def _every(per: List[_Value], column: str, params: List[str]) -> Optional[Dict[str, Any]]:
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
            row["#rank"] = int(V.rank[i]) if np.isfinite(V.rank[i]) else None
            row["#holds"] = bool(V.holds[i])
            runs.append(row)
    return {"columns": cols, "runs": runs}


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
