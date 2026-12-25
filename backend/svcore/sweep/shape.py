"""The shape of a study for a set of roles: sets, combinations, what is missing."""
import weakref
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from svcore.sweep.numbers import in_order


def summary(df: pd.DataFrame, roles: Dict[str, str], need: Optional[Sequence[str]] = None) -> Dict:
    """The table's counts, with what it was taken for in one line (`readAs`) and what the file leaves open (`asks`): svcore/sweep/noticed.py."""
    from svcore.sweep.noticed import questions, read_as
    out = _counts(df, roles, need)
    asks = questions(df.attrs, roles)
    return {**out, "readAs": read_as(df, roles, out), **({"asks": asks} if asks else {})}


def _counts(df: pd.DataFrame, roles: Dict[str, str], need: Optional[Sequence[str]] = None) -> Dict:
    """How many parameter sets, how many combinations of the hold-across columns, which sets miss a combination, and
    how many runs gave no result. SF-1: a run has no result when an output the goal or a limit reads (`need`) is empty;
    with none asked for yet, when every output is. A column that only one of the merged tables has is not a failure of
    the others' runs: it is said as such (`onlyIn`)."""
    params = [c for c in df.columns if roles.get(c) == "param"]
    holds = [c for c in df.columns if roles.get(c) == "hold"]
    outs = [c for c in df.columns if roles.get(c) == "output"]
    out: Dict = {"rows": int(len(df)), "params": params, "holds": holds, "outputs": outs}
    only = only_in(df, roles)
    if only:
        out["onlyIn"] = only
    # group numbers, not joined strings: a million rows in well under a second
    def ids(cols):
        return df.groupby(cols, sort=False, dropna=False, observed=True).ngroup().to_numpy()
    combo_id = ids(holds) if holds else None
    # the combinations counted from their group numbers (as drop_duplicates would, a second pass saved)
    n_combos = (int(combo_id.max()) + 1 if len(combo_id) else 0) if combo_id is not None else 1
    out["combos"] = n_combos
    if not params:
        out.update(sets=0, complete=0, missing=0, duplicates=0, failedRuns=0)
        return out
    set_id = ids(params)
    n_sets = int(set_id.max()) + 1 if len(set_id) else 0
    counts = np.bincount(set_id, minlength=n_sets)
    if combo_id is not None:
        key = set_id.astype(np.int64) * n_combos + combo_id
        if n_sets * n_combos <= 50_000_000:          # a mark per (set, combination): no sort (np.unique took 0.6 s / 1M rows)
            seen = np.zeros(n_sets * n_combos, dtype=bool)
            seen[key] = True
            distinct = seen.reshape(n_sets, n_combos).sum(axis=1)
        else:
            distinct = np.bincount(np.unique(key) // n_combos, minlength=n_sets)
        complete = int((distinct == n_combos).sum())
        duplicates = int((counts > distinct).sum())
    else:
        complete, duplicates = n_sets, int((counts > 1).sum())
    seeds = [c for c in df.columns if roles.get(c) == "mc_seed"]
    if seeds:       # MC: a set's samples differ by their seed - only the same seed twice is a run done twice
        dup = df.duplicated(subset=params + holds + seeds).to_numpy()
        duplicates = int(len(np.unique(set_id[dup])))
    asked = [c for c in dict.fromkeys(need or []) if c in df.columns and roles.get(c) == "output"]
    failed = int(df[asked].isna().any(axis=1).sum()) if asked else int(df[outs].isna().all(axis=1).sum()) if outs else 0
    out.update(sets=n_sets, complete=complete, missing=n_sets - complete, duplicates=duplicates, failedRuns=failed)
    return out


def only_in(df: pd.DataFrame, roles: Dict[str, str], source: str = "") -> List[Dict]:
    """The columns that not every merged table has: [{column, tables: [those that have it]}] - none without a column
    that says which table each row came from."""
    from svcore.sweep.columns import SOURCE
    src = source or df.attrs.get("source") or SOURCE
    if src not in df.columns:
        return []
    of = df[src].astype(str)
    names = list(of.unique())
    if not 2 <= len(names) <= 50:
        return []
    out = []
    for c in df.columns:
        if c == src or not df[c].isna().any() or roles.get(c) in ("ignore", "id", "recording"):
            continue
        has = set(of[df[c].notna()].unique())
        if has and len(has) < len(names):
            out.append({"column": str(c), "tables": [n for n in names if n in has]})
    return out


_GUESSED: "OrderedDict[int, Tuple[Any, Dict[str, str]]]" = OrderedDict()


def guess_of(table: pd.DataFrame) -> Dict[str, str]:
    """What each column looks like by itself ({name: role}), whatever the question says; the last tables' are kept (weakly)."""
    from svcore.sweep.columns import describe
    kept = _GUESSED.get(id(table))
    if kept is None or kept[0]() is not table:
        kept = _GUESSED[id(table)] = (weakref.ref(table), {c["name"]: c["role"] for c in describe(table)})
        while len(_GUESSED) > 4:
            _GUESSED.popitem(last=False)
    return kept[1]


def unused(df: pd.DataFrame, roles: Dict[str, str], guess: Dict[str, str], counting: Any) -> List[str]:
    """The inputs a question leaves out though they vary (wind set to *not used*)."""
    from svcore.counted import own_columns
    app = {*own_columns(list(df.columns)), "table", "_source", "_file", df.attrs.get("source")}          # the app's own columns are nobody's inputs (`state`, with a failed run)
    names = [c for c in df.columns if roles.get(c) == "ignore" and guess.get(c) in ("param", "hold") and c not in app]
    sent = getattr(counting, "sent", None)
    if names and sent and "round" in df.columns:          # ... nor what the study's program wrote of itself (`per`, a run's number): no run was given it
        outside = ~(pd.to_numeric(df["round"], errors="coerce") > 0)
        names = [c for c in names if c in sent or bool(df.loc[outside, c].notna().any())]
    return names


def unused_of(table: pd.DataFrame, q: Dict, counting: Any = None) -> List[str]:
    """... of a question."""
    roles = q.get("roles") or {}
    return unused(table, roles, guess_of(table), counting or q.get("counting")) if "ignore" in roles.values() else []


def unused_in(p) -> List[str]:
    """... of a prepared question."""
    return [] if p.asked is None else unused_of(p.asked[0], p.asked[1], p.counting)


def at_of(df: pd.DataFrame, names: Sequence[str], rows: np.ndarray) -> List[Dict]:
    """[{column, values, at}]: what each of these columns was in these rows (by their labels)."""
    out = []
    for c in names:
        at = [v.item() if hasattr(v, "item") else v for v in pd.unique(df[c].loc[rows].dropna())]
        out.append({"column": str(c), "values": int(df[c].nunique()), "at": sorted(at, key=in_order)[:6]})
    return out


def left_at(p, names: Sequence[str], i: int) -> List[Dict]:
    """Where set i of a prepared question was measured, by the columns it leaves out."""
    return at_of(p.trail.raw if p.trail is not None else p.df, names, p.row_id[p.set_id == i]) if names else []


def left_out(df: pd.DataFrame, roles: Dict[str, str], guess: Dict[str, str], p, data: Dict,
             of: Optional[int] = None) -> List[Dict]:
    """C4: the inputs the question leaves out though they vary: [{column, values, at}] - `at` is
    what each was in the best set's runs (of: in that set's), so an answer never reads as if it held whatever that column does. `p`, `data`:
    the prepared question and its answer (svcore/sweep/evaluate.py)."""
    names = unused(df, roles, guess, getattr(p, "counting", None))
    if not names:
        return []
    rank = np.asarray(data.get("#rank", []), dtype=float)
    rows = np.asarray([], int)
    if of is not None or np.isfinite(rank).any():
        i = int(np.nanargmin(rank)) if of is None else of
        if of is None and np.asarray(data.get("#complete", np.ones(len(rank))))[i] != 1:        # (measured in some scenarios only: no best over all)
            i = -1
        rows = np.asarray(p.row_id)[np.asarray(p.set_id) == i]
    return at_of(df, names, rows)


def left_of(p, data: Dict, of: Optional[int] = None) -> List[Dict]:
    """left_out of a prepared question and its answer: the one every screen, the page for the boss, the decision page and the reports ask."""
    if p.asked is None or "ignore" not in (p.asked[1].get("roles") or {}).values():
        return []
    table, q = p.asked
    return left_out(p.trail.raw if p.trail is not None else table, q["roles"], guess_of(table), p, data, of)


def head(df: pd.DataFrame, n: int = 20) -> List[List]:
    """The first rows, JSON-safe (NaN as None)."""
    h = df.head(n).astype(object).where(pd.notna(df.head(n)), None)
    return [[v.item() if hasattr(v, "item") else v for v in row] for row in h.itertuples(index=False, name=None)]
