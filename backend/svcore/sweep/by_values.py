"""What a person picked is a combination, or a run, by its VALUES - never its place in a table: a round that came back, a row added in Excel, and the
third one is another. Here the places of a request are found again by the values that came with them.

* `placed`: the combinations of an export (ticked, shown), each with its inputs' values;
* `settled`: a study's own edits of single runs - a value fixed by hand (`cells`), a run left out (`exclude`) - each with the run it was made on
  (`run`, `excludeRuns`; taken when it was made, or when a study of before is opened: `old`). A run that moved is found, one that is not in the table
  any more is not guessed: its edit is not used, and it is said (noticed.py)."""
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

RUN_COLUMNS = 60                               # of a run, kept with its edit: enough to know it again


def _same(col: pd.Series, v: Any) -> np.ndarray:
    """As sweeps_common.same_value - and a number of the page, which has 32 bits of it."""
    from svcore.sweeps_common import same_value
    if pd.api.types.is_numeric_dtype(col) and isinstance(v, (int, float)) and not isinstance(v, bool) and v == v:
        return np.isclose(col.to_numpy(dtype=float), float(v), rtol=1e-6, atol=1e-12)
    return same_value(col, v)


def placed(p: Any, sets: Sequence[int], values: Optional[Mapping[str, Sequence[Any]]]) -> List[int]:
    """The combinations asked for as they are numbered now. values: each input's, one per set (none: an older page - the numbers as they are)."""
    from svcore.sweep.evaluate import QuestionError
    from svcore.sweep.naming import called
    if not values or not sets:
        return list(sets)
    cols = [c for c in p.params if c in values]
    now = {c: p.df[c].iloc[p.first_row].reset_index(drop=True) for c in cols}
    out, lost = [], []
    at = np.asarray(sets, dtype=np.int64)
    inside = (at >= 0) & (at < p.n_sets)
    ok = inside.copy()
    for c in cols:                                       # nearly always they are where they were: looked at all together
        here = now[c].iloc[np.where(inside, at, 0)].reset_index(drop=True)
        want = pd.Series(list(values[c]))
        if pd.api.types.is_numeric_dtype(here):
            w = pd.to_numeric(want, errors="coerce").to_numpy(dtype=float)
            h = here.to_numpy(dtype=float)
            ok &= np.isclose(h, w, rtol=1e-6, atol=1e-12) | (np.isnan(h) & np.isnan(w))
        else:
            ok &= (here.astype(object).where(here.notna(), None).astype(str) == want.astype(object).where(want.notna(), None).astype(str)).to_numpy()
    for k, i in enumerate(at):
        if ok[k]:
            out.append(int(i))
            continue
        one = {c: values[c][k] for c in cols}
        m = np.ones(p.n_sets, bool)
        for c in cols:
            m &= _same(now[c], one[c])
        found = np.flatnonzero(m)
        if len(found):
            out.append(int(found[0]))
        else:
            lost.append(called(one))
    if lost:
        raise QuestionError(f"{len(lost)} of the {len(sets)} combinations are not in the table any more: {'; '.join(lost[:3])}{' …' if len(lost) > 3 else ''}. "
                            "Nothing was written. Look at the table as it is now, and export again.")
    return out


def runs_at(df: pd.DataFrame, rows: Sequence[int]) -> Dict[str, Dict[str, Any]]:
    """{row: its values} for the rows that are there: what an edit of a run is kept with."""
    from svcore.sweep.evaluate import _py
    cols = list(df.columns)[:RUN_COLUMNS]
    return {str(r): {str(c): _py(df.at[r, c]) for c in cols} for r in dict.fromkeys(rows) if r in df.index}


def _found(df: pd.DataFrame, roles: Mapping[str, str], row: Any, run: Mapping[str, Any], but: Sequence[str]) -> Optional[Any]:
    """The run these values are of: where it was, else the one row that has them all, else the one with its inputs, scenarios and ids."""
    whole = [c for c in run if c in df.columns and c not in but]
    named = [c for c in whole if roles.get(c) in ("param", "hold", "id", "mc_seed")]
    for cols in (whole, named):
        if not cols:
            continue
        m = np.ones(len(df), bool)
        for c in cols:
            m &= _same(df[c], run[c])
        at = df.index[m]
        if row in at:
            return row
        if len(at) == 1:
            return at[0]
    return None


def named_now(table: pd.DataFrame, q: Dict[str, Any]) -> Dict[str, Any]:
    """A question kept when the second column of one name was called "force.1": by the name it has now ("force (column 7)"); in place:
    the answer, the conclusion and the report read the same question."""
    from svcore.formula import rename_names
    to = {a: b for a, b in (table.attrs.get("was") or {}).items() if a in (q.get("roles") or {}) and a not in table.columns}

    def now(x: Any) -> Any:
        if isinstance(x, dict):
            return {to.get(k, k): rename_names(v, to) if k in ("expr", "rowFilter") and isinstance(v, str) else now(v) for k, v in x.items()}
        return [now(v) for v in x] if isinstance(x, list) else to.get(x, x) if isinstance(x, str) else x
    if to:
        q.update(now(q))
    return q


def settled(table: pd.DataFrame, q: Dict[str, Any]) -> Dict[str, Any]:
    """The question with its edits of single runs at the rows they are in now; `by_row`: what could not be found, and what was only ever known by its row."""
    cells, out_ = q.get("cells") or [], q.get("exclude") or []
    if "by_row" in q or not cells and not out_:
        return q
    roles, kept, lost = q.get("roles") or {}, [], []
    fixed = [str(c.get("column")) for c in cells]
    runs = q.get("excludeRuns") or {}
    at: Dict[int, Any] = {}
    for c in cells:
        row, run = c.get("row"), c.get("run")
        now = (row if row in table.index else None) if not run else _found(table, roles, row, run, [str(c.get("column"))])
        if now is None:
            lost.append({"kind": "fixed", "row": row, "column": c.get("column"), "run": run})
        else:
            kept.append({**c, "row": now})
    left = []
    for row in out_:
        run = runs.get(str(row))
        now = (row if row in table.index else None) if not run else _found(table, roles, row, run, fixed)
        if now is None:
            lost.append({"kind": "out", "row": row, "run": run})
        else:
            left.append(now)
            at[now] = row
    old = [{"kind": "fixed", "row": c["row"]} for c in kept if c.get("old") or not c.get("run")] \
        + [{"kind": "out", "row": r} for r in left if q.get("excludeOld") or str(at[r]) not in runs]
    return {**q, "cells": kept, "exclude": left, "by_row": {"lost": lost, "old": old}}


def said_of(table: pd.DataFrame, q: Dict[str, Any]) -> List[Tuple[str, Dict[str, Any]]]:
    """[(code, args)] of what `settled` could not do for the study (noticed.py says them)."""
    from svcore.sweep.naming import called
    x, roles, out = q.get("by_row") or {}, q.get("roles") or {}, []

    def run(v: Optional[Mapping[str, Any]], row: Any) -> str:
        own = {c: y for c, y in (v or {}).items() if roles.get(c) in ("param", "hold")}
        return called(own) if own else f"#{row}"
    for kind in ("fixed", "out"):
        gone = [y for y in x.get("lost") or [] if y["kind"] == kind]
        if gone:
            out.append((f"n_{kind}_lost", {"k": len(gone), "set": run(gone[0]["run"], gone[0]["row"])}))
        old = [y for y in x.get("old") or [] if y["kind"] == kind]
        if old:
            v = {c: table.at[old[0]["row"], c] for c in table.columns if roles.get(c) in ("param", "hold")}
            out.append((f"n_{kind}_old", {"k": len(old), "set": run(v, old[0]["row"])}))
    return out
