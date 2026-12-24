"""C4: a ready table where a set of parameters did not run in every scenario (each Kp + Ki measured at one wind). "Holds in
every scenario" has no answer there - 0 of 720 is not a finding - so the answer is what was measured: how many sets meet
every limit in the scenarios they ran, and the best of each scenario. Never "worst case", never one best over all."""
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from svcore.sweep.derived import hold_mask
from svcore.sweep.evaluate import _OPS, Prepared, QuestionError, _condition_in, _goal_blank, answer, is_ready, prepare

MOST = 50                                    # scenarios listed (the count is whole)


def _py(v: Any) -> Any:
    v = v.item() if hasattr(v, "item") else v
    return None if isinstance(v, float) and v != v else v


def rows_ok(p: Prepared, q: Dict) -> Optional[np.ndarray]:
    """Per run: it meets the limits (all of them, or one: the question's `combine`) and has a value for the goal - what the
    answer's `#holds` says of a set, told scenario by scenario. None for a question that cannot be asked of one run (so many
    of the scenarios; a limit on something that is neither a column of the runs nor of the sets)."""
    conds = q.get("conditions") or []
    any_of = (q.get("combine") or "and") == "or" and bool(conds)
    ok = np.zeros(len(p.df), bool) if any_of else np.ones(len(p.df), bool)
    for c in conds:
        col, op = c.get("column"), c.get("op")
        if (c.get("mode") or "all") in ("atLeast", "share"):
            return None
        if c.get("in") is not None:
            good = np.asarray(_condition_in(p, col, c["in"])["ok"], bool)[p.set_id]
        else:
            if op not in _OPS or not isinstance(c.get("value"), (int, float)):
                return None
            if col in p.set_cols:
                v = np.asarray(p.set_cols[col], float)[p.set_id]
            elif col in p.df.columns:
                v = pd.to_numeric(p.df[col], errors="coerce").to_numpy(dtype=float)
            else:
                return None
            with np.errstate(invalid="ignore"):
                good = _OPS[op](v, float(c["value"])) & np.isfinite(v)
        if c.get("mode") == "only":          # asked only of some scenarios: a run elsewhere is not judged by it
            scope = hold_mask(p.df, c.get("where"))
            if scope is not None:
                good = good | ~np.asarray(scope, bool)
        ok = ok | good if any_of else ok & good
    return ok & ~_goal_blank(p, q)


def several_goals(q: Dict) -> bool:
    return len(q.get("objectives") or []) >= 2


def best_alone(p: Prepared, q: Dict, at: Optional[Dict[str, Any]] = None, source: str = "", table: str = "") -> Optional[Dict[str, Any]]:
    """Several goals: the best of one scenario (`at`), or of one table, is the best the page shows when it is asked of that part
    alone - the same answer, the same score (each goal between its best and its worst THERE), never the first goal's best.
    {params, goal, goals: [{column, value}], at, set (its number in p)}; None: nothing holds there."""
    df, was = p.asked if p.asked is not None else (p.df, {})
    if table:
        df = df[df[source].astype(str) == table]
    ask = {**was, **{k: v for k, v in q.items() if k not in ("counting", "study", "sources_not_counted")}, "_also": True}
    ask["holdValues"] = {**(ask.get("holdValues") or {}), **{h: [v] for h, v in (at or {}).items() if v is not None}}
    try:
        p2 = prepare(df, ask)
        d = answer(p2, ask)["data"]
    except QuestionError:
        return None
    if not np.isfinite(d["#rank"]).any():
        return None
    i = int(np.nanargmin(d["#rank"]))
    params = {c: _py(p2.df[c].iloc[p2.first_row[i]]) for c in p2.params}
    same = np.ones(p.n_sets, bool)
    for c in p.params:
        same &= (p.df[c].iloc[p.first_row] == params.get(c)).to_numpy()
    if not same.any():
        return None
    goals = [{"column": o["column"], "value": _py(np.asarray(d["#goal" if k == 0 else f"#obj{k}"], float)[i])}
             for k, o in enumerate(ask["objectives"]) if k == 0 or f"#obj{k}" in d]
    rows = p2.df[p2.set_id == i]
    return {"params": params, "goal": goals[0]["value"], "goals": goals, "set": int(np.flatnonzero(same)[0]),
            "at": {h: _py(rows[h].iloc[0]) for h in p2.holds}}


class Together:
    """Several goals, several choices side by side (Decide by a parameter, the design choices): every choice's sets on ONE scale - the
    ranking of the whole answer, or of one scenario's (as `best_alone`). Each choice scored by itself, two scores cannot be compared,
    and the first goal alone is not what the headline ranks by."""

    def __init__(self, table: pd.DataFrame, q: Dict) -> None:
        self.table, self.q, self.kept = table, {**{k: v for k, v in q.items() if k not in ("counting", "study", "sources_not_counted")}, "_also": True}, {}  # type: ignore[var-annotated]

    def ranked(self, picks: Sequence[Tuple[str, Any]], at: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """The sets of one choice (`picks`: its columns' values), best first: {params, goal, score}."""
        key = repr(at)
        if key not in self.kept:
            ask = {**self.q, "holdValues": {**(self.q.get("holdValues") or {}), **{h: [v] for h, v in (at or {}).items() if v is not None}}}
            try:
                p = prepare(self.table, ask)
                self.kept[key] = (p, answer(p, ask)["data"], p.df.iloc[p.first_row])
            except QuestionError:
                self.kept[key] = None
        if self.kept[key] is None:
            return []
        p, d, first = self.kept[key]
        mine = np.isfinite(d["#rank"])
        for c, v in picks:
            mine &= same_value(first[c], v)
        rows = sorted(np.flatnonzero(mine), key=lambda i: d["#rank"][i])
        return [{"params": {c: _py(first[c].iloc[i]) for c in p.params}, "goal": _py(d["#goal"][i]), "goals": [{"column": o["column"], "value": _py(np.asarray(d["#goal" if k == 0 else f"#obj{k}"], float)[i])}
                 for k, o in enumerate(self.q["objectives"]) if k == 0 or f"#obj{k}" in d], "score": -float(d["#rank"][i])} for i in rows]


def same_value(s: pd.Series, v: Any) -> np.ndarray:
    if pd.api.types.is_numeric_dtype(s):
        try:
            return s.to_numpy(dtype=float) == float(v)
        except (TypeError, ValueError):
            return np.zeros(len(s), bool)
    return (s.astype(str) == str(v)).to_numpy()


def missed(p: Prepared, q: Dict, holds: np.ndarray, source: str = "", always: bool = False) -> Optional[Dict[str, Any]]:
    """None when every set ran in every scenario (then the ordinary answer is the answer). Else {sets, missed, whole,
    holding, holds, each: [{at, runs, sets, holding, best}], goal, by_table?}. holds: the answer's `#holds` - how many hold is
    never counted a second way here. `source`: the column that says which table a run came from. `always`: also where every
    set ran in every scenario (a part of a table, to be set beside another part)."""
    if not p.holds or not p.n_sets or not always and bool((p.covered == p.n_combos).all()) or "mc_seed" in (q.get("roles") or {}).values():
        return None
    if not is_ready(p):                      # a study's own table is judged strictly (A1)
        return None
    set_ok = np.asarray(holds, bool)
    ok = rows_ok(p, q)
    if ok is None:
        ok = set_ok[p.set_id]
    n_miss = int((p.covered < p.n_combos).sum())
    goal = q.get("goal") or {}
    col = goal.get("column")
    y = pd.to_numeric(p.df[col], errors="coerce").to_numpy(dtype=float) if col in p.df.columns else None
    key = None if y is None else np.where(ok & np.isfinite(y), y if goal.get("direction") != "max" else -y, np.inf)
    # one run stands for its set only where the set has one run in the scenario; several: the worse one, as everywhere
    each: List[Dict[str, Any]] = []
    order = pd.DataFrame({"k": p.combo_id, "s": p.set_id})
    groups = list(order.groupby("k", sort=False).indices.items())
    if all(p.df[h].notna().all() for h in p.holds):          # in the order of their values
        groups.sort(key=lambda g: tuple(v if isinstance(v, (int, float)) else str(v) for v in (_py(p.df[h].iloc[int(g[1][0])]) for h in p.holds)))
    for _k, idx in groups[:MOST]:
        idx = np.asarray(idx)
        sets, inv = np.unique(p.set_id[idx], return_inverse=True)
        good = np.ones(len(sets), bool)
        np.logical_and.at(good, inv, ok[idx])
        row: Dict[str, Any] = {"at": {h: _py(p.df[h].iloc[int(idx[0])]) for h in p.holds}, "runs": int(len(idx)),
                               "sets": int(len(sets)), "holding": int(good.sum()), "best": None}
        if key is not None and several_goals(q):
            row["best"] = best_alone(p, q, row["at"])
        elif key is not None and y is not None:
            worst = np.full(len(sets), -np.inf)
            np.maximum.at(worst, inv, key[idx])
            if np.isfinite(worst).any():
                j = int(np.argmin(worst))
                r = int(idx[np.flatnonzero((inv == j) & (key[idx] == worst[j]))[0]])
                row["best"] = {"params": {c: _py(p.df[c].iloc[r]) for c in p.params}, "goal": _py(y[r]), "set": int(sets[j])}
        each.append(row)
    out: Dict[str, Any] = {"sets": int(p.n_sets), "missed": n_miss, "whole": int(p.n_sets) - n_miss, "holding": int(set_ok.sum()),
                           "holds": list(p.holds), "params": [c for c in p.params if c != source], "scenarios": int(p.n_combos),
                           "goal": col if y is not None else None, "each": each}
    if source and source in p.params:
        of = p.df[source].astype(str).to_numpy()[p.first_row]
        run_of = of[p.set_id]
        out["by_table"] = []
        for n in dict.fromkeys(of):
            t: Dict[str, Any] = {"table": n, "sets": int((of == n).sum()), "holding": int(set_ok[of == n].sum()), "best": None}
            if key is not None and several_goals(q):
                own = best_alone(p, q, source=source, table=n)
                t["best"] = own and {**own, "params": {c: v for c, v in own["params"].items() if c != source}}
            elif key is not None and y is not None:          # the table's best run, and where it was measured
                k = np.where((run_of == n) & set_ok[p.set_id], key, np.inf)
                r = int(np.argmin(k))
                if np.isfinite(k[r]):
                    t["best"] = {"params": {c: _py(p.df[c].iloc[r]) for c in p.params if c != source}, "goal": _py(y[r]),
                                 "at": {h: _py(p.df[h].iloc[r]) for h in p.holds}}
            out["by_table"].append(t)
    return out

