"""The question, answered per parameter set (see svcore/sweep/__init__.py).

A question (JSON from the page):
    roles        {column: param | hold | output | id | ignore}
    holdValues   {hold column: [values kept]}         - missing or empty: every value
    derived      [{name, kind: "row", expr, role?: "output" | "hold"} | {name, kind: "set", op, column, where}]
                 - a text result (or role "hold") is a must-hold-across column (a scenario)
    goal         {column, direction: "max" | "min", judge?} or null - ranks the sets that hold by the goal judged
                 over each set's runs: judge "worst" (default) | "mean" | "median" | "p90" (90 % of the runs at
                 least this good) | "best" (SX5)
    conditions   [{column, op: ">=" "<=" ">" "<" "==" "!=", value, mode: "all" | "atLeast" | "share" | "only",
                   k (atLeast), pct (share: at least this % of the combinations), where (only: {hold column: [values]})}]
    combine      "and" (default: every condition) | "or" (at least one of them)
    outputAgg    {output column: mean | min | max | median | p10 | p90 | std | spread}   - default mean
    objectives   [{column, direction, weight, judge?}] - two or more: the Pareto front (#pareto, its levels
                 #front, the balanced choice #knee) and a weighted score; the sets that hold are
                 ranked by the score
    rankBy       "pareto" - ranked by the Pareto level, then the (weighted) distance to the ideal
    monteCarlo   {statistic: mean | median | p90 | worst, chance?} - MC: a set's samples in one combination (the
                 rows that differ only by a column of role mc_seed) judged first - the goal by the statistic, a condition
                 by the share of samples that meet it (svcore/montecarlo.py); on with a mc_seed column (mean by default)
    robust       {param: {mode: "pct" | "abs" | "steps", value}} - optional (S06): the sets within
                 the tolerance must hold too; only sets that hold robustly are ranked
    exclude      [table row]                  - runs left out (e.g. suspicious ones)
    cells        [{row, column, value}]       - S2: a value fixed by hand (table row; the file is not changed)
    rowFilter    "formula"                    - S2: keep only the runs where it holds (a missing answer: left out)

A parameter set holds when it ran every combination of the kept must-hold-across values and every
condition is met: "all" - in every combination, "atLeast" - in at least k, "only" - in every
combination of the given values. A condition on a per-set column is one value: met or not.

A study's table (svcore/counted.py: every round, with `run_id`, `round`, `state`) is answered on the rows that count -
the ones the study's own ranking counts, so the best here is the best the next round goes by: `study` {path, table,
not_counted, left_out, gone_on_without, fill, only} says of it what the page has not saved yet. A run that failed or was
never run is a row with no result: its set does not hold. The answer then says what it was `computed_on`, with `warnings`
[{code, ...}].

Worst case: for a ">=" condition or a goal to maximize, the smallest value over the combinations;
for "<=" or a goal to minimize, the largest. Margin: how far the worst case is inside the limit.
"""
import math
from dataclasses import dataclass, field, replace
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np
import pandas as pd

from svcore import counted, how_far
from svcore.formula import row_names
from svcore.load_common import check_cancelled
from svcore.sweep.bounds import bounded, hangs, open_rows, written
from svcore.sweep.derived import DerivedError, SET_OPS, hold_mask, is_text, row_formula, set_aggregate
from svcore.sweep.numbers import in_order

_OPS = {">=": np.greater_equal, "<=": np.less_equal, ">": np.greater, "<": np.less, "==": np.equal, "!=": np.not_equal}
_LOWER_IS_WORSE = (">=", ">")


class QuestionError(ValueError):
    pass


@dataclass
class Prepared:
    df: pd.DataFrame                    # the kept rows, with the per-run new columns
    params: List[str]
    holds: List[str]
    outputs: List[str]
    set_id: np.ndarray                  # per kept row
    n_sets: int
    first_row: np.ndarray               # per set: a row of it (its parameter values)
    combo_id: np.ndarray                # per kept row
    n_combos: int
    covered: np.ndarray                 # per set: distinct combinations it ran
    row_id: np.ndarray = field(default_factory=lambda: np.zeros(0, np.int64))  # per kept row: its row in the table (to leave runs out by row)
    set_cols: Dict[str, np.ndarray] = field(default_factory=dict)   # per-set new columns
    new_holds: Dict[str, List[Any]] = field(default_factory=dict)   # a new column used as a scenario: its values (S1)
    # what does not depend on the goal or its limits, worked out once per prepared table (a new limit on a big table
    # used to aggregate every output again: owner, 2026-12-15): per (column, op) a value per set, the rows in set
    # order, the parameter grid
    aggs: Dict[Tuple[str, str], np.ndarray] = field(default_factory=dict, repr=False)
    by_set: Optional[Tuple[np.ndarray, np.ndarray]] = field(default=None, repr=False)
    grid: Any = field(default=None, repr=False)
    # SF-1, a study's table: how it counts, every row read, the rows that count; per kept row whether its run gave a
    # result; the sets with an empty input
    counting: Optional[counted.Counting] = None
    raw: Optional[pd.DataFrame] = field(default=None, repr=False)
    rows: Optional[counted.Rows] = field(default=None, repr=False)
    back: Optional[np.ndarray] = field(default=None, repr=False)
    unseen: List[Dict[str, Any]] = field(default_factory=list)      # rule V: scenario combinations asked for that no run met (counted in n_combos)
    sent: Optional[np.ndarray] = None   # per set: the combinations it was sent in, with a result or not (a study's table)
    lacking: Optional[np.ndarray] = field(default=None, repr=False)
    trail: Optional[counted.Trail] = field(default=None, repr=False)      # where each row read went (every table)
    doubles: Dict[str, Any] = field(default_factory=dict, repr=False)      # rule O: the joined tables' double rows
    cut_args: Dict[str, Dict[str, Any]] = field(default_factory=dict, repr=False)
    asked: Optional[Tuple[pd.DataFrame, Dict]] = field(default=None, repr=False)      # (the table as read, its question)
    open: Dict[str, np.ndarray] = field(default_factory=dict, repr=False)      # {column: per kept row whether it is a bound: -1 below, 1 above what stands there}
    strict: bool = False                # a study's own rows, however they are looked at: judged in every scenario
    mc: Optional["MonteCarlo"] = None   # MC: the samples' cells (a set in one combination); None: every row a run


@dataclass
class MonteCarlo:
    """MC: the rows of one set in one combination are the samples of one judged cell (svcore/montecarlo.py)."""
    cell: np.ndarray                    # per kept row: its cell
    n_cells: int
    cell_set: np.ndarray                # per cell: its set
    cell_combo: np.ndarray              # per cell: its combination
    first: np.ndarray                   # per cell: a row of it
    statistic: str = "mean"
    chance: float = 0.5
    seed: Optional[np.ndarray] = None   # per kept row: its sample's seed (the mc_seed column; else its place in the cell)
    column: Optional[str] = None        # the seed column (None: the samples numbered in order)
    # A2: the rows of a cell judged by the worst of them - no Monte Carlo: several rows of one run (silent: not said).
    # With it, runs that differ in an input removed since are cells of their own, then the worst of them (up)
    silent: bool = False
    up: Optional[np.ndarray] = None     # per cell: its set in its combination
    up_first: Optional[np.ndarray] = None   # ... per one of those: a cell of it

    def worst(self, v: np.ndarray, op: str) -> np.ndarray:
        """A value per cell -> per set and combination (min / max; nothing to do without removed inputs)."""
        if self.up is None:
            return v
        g = pd.Series(v).groupby(self.up)
        return (g.min() if op == "min" else g.max()).to_numpy()

    @property
    def sets(self) -> np.ndarray:
        return self.cell_set if self.up_first is None else self.cell_set[self.up_first]

    @property
    def combos(self) -> np.ndarray:
        return self.cell_combo if self.up_first is None else self.cell_combo[self.up_first]

    @property
    def row(self) -> np.ndarray:
        return self.first if self.up_first is None else self.first[self.up_first]


def _ids(df: pd.DataFrame, cols: List[str]) -> np.ndarray:
    if not cols:
        return np.zeros(len(df), dtype=np.int64)
    return df.groupby(cols, sort=False, dropna=False, observed=True).ngroup().to_numpy().astype(np.int64)


def _distinct_per_set(set_id: np.ndarray, combo_id: np.ndarray, n_sets: int, n_combos: int, mask=None) -> np.ndarray:
    s, c = (set_id, combo_id) if mask is None else (set_id[mask], combo_id[mask])
    if not len(s):
        return np.zeros(n_sets, dtype=np.int64)
    if n_sets * n_combos <= 50_000_000:              # a mark per (set, combination): no sort (np.unique: 0.4 s / 1M rows)
        seen = np.zeros(n_sets * n_combos, dtype=bool)
        seen[s * n_combos + c] = True
        return seen.reshape(n_sets, n_combos).sum(axis=1).astype(np.int64)
    pairs = np.unique(s * (n_combos + 1) + c)
    return np.bincount(pairs // (n_combos + 1), minlength=n_sets)


def source_of(df: pd.DataFrame) -> Optional[str]:
    """The column that says which table a row came from (several ready tables as one); None: one table."""
    from svcore.sweep.columns import SOURCE
    c = df.attrs.get("source") or SOURCE
    return c if c in df.columns else None


def prepare(table: pd.DataFrame, q: Dict) -> Prepared:
    from svcore.sweep.by_values import named_now, settled
    q = settled(table, named_now(table, q))
    roles: Dict[str, str] = q.get("roles") or {}
    params = [c for c in table.columns if roles.get(c) == "param"]
    holds = [c for c in table.columns if roles.get(c) == "hold"]
    outputs = [c for c in table.columns if roles.get(c) == "output"]
    if not params:
        raise QuestionError("Choose at least one parameter column.")
    df = with_cells(bounded(table, q), q.get("cells"))
    cnt = counted.of_question(table, q)
    strict = (cnt is not None and cnt.found) or bool(q.get("strict"))       # W10: whose rounds, not which columns
    raw = df
    double: Dict[str, Any] = {}
    if cnt is not None:                                   # a study's table: its runs, of the rounds that count
        raw = counted.as_meant_now(df, cnt)
        df = counted.of_runs(raw, cnt)
    elif q.get("sources_not_counted"):                    # L: ready tables as one - those the user took out of the calculation
        src = source_of(df)
        if src is None:
            raise QuestionError("This table is one table: there is none to leave out.")
        df = df[~df[src].astype(str).isin([str(x) for x in q["sources_not_counted"]])]
        if not len(df):
            raise QuestionError("Every table is left out: count at least one.")
    trail = counted.Trail(raw)
    trail.out("-", df)
    if cnt is not None:
        df = counted.in_every_scenario_column(df, cnt)
        trail.out("before", df)
    if cnt is not None and q.get("show") is None:
        df, double = counted.settle(df, cnt)
        trail.out("double", df)
    excluded = q.get("exclude") or []
    if excluded:                                          # runs left out by the user (suspicious ones)
        df = df[~df.index.isin(excluded)]
        trail.out("excluded", df)
    # the per-run new columns (before the kept values: a new column may be a scenario, S1); rank() and
    # pct() rank over the runs not left out
    derived = q.get("derived") or []
    new_cols: Dict[str, Any] = {}
    new_holds: List[str] = []
    for d in derived:
        if d.get("kind") == "row":
            name = (d.get("name") or "").strip()
            if not name:
                raise QuestionError("A new column needs a name.")
            v = row_formula(df.assign(**new_cols) if new_cols else df, d.get("expr") or "")
            new_cols[name] = v
            # a text column is a scenario (a text cannot be an output); a number one when asked
            if d.get("role") == "hold" or is_text(v):
                new_holds.append(name)
    if new_cols:
        df = df.assign(**new_cols)
        holds = holds + [n for n in new_holds if n not in holds]
        outputs = outputs + [n for n in new_cols if n not in outputs and n not in new_holds]
    check_cancelled()
    df = _row_filter(df, q.get("rowFilter"))
    trail.out("where", df)
    hold_values = {n: _values(df[n]) for n in new_holds}
    keep = hold_mask(df, {c: v for c, v in (q.get("holdValues") or {}).items() if c in holds and v})
    if keep is not None:
        df = df[keep]
        trail.out("values", df)
    at = assumed_in(df, holds, q, cnt)
    for c, v in at.items():                               # T3.1: judged at the value the study assumes, not over every one
        df = df[same_value(df[c], v)]
    if at:
        trail.out("values", df)
    seed_col = next((c for c, r in roles.items() if r == "mc_seed" and c in df.columns), None)
    rows = None
    if q.get("show") is not None:                         # L4: looking at what is not counted too - every row of the runs
        cnt = None
    if cnt is not None:
        rows = counted.counted_rows(df, params, [c for c in holds if c not in new_holds], seed_col, cnt)
        df = rows.df
        counted.newest(trail, df)
    row_id = df.index.to_numpy()
    df = df.reset_index(drop=True)
    check_cancelled()
    set_id = _ids(df, params)
    n_sets = int(set_id.max()) + 1 if len(set_id) else 0
    _, first_row = np.unique(set_id, return_index=True)
    combo_id = _ids(df, holds)
    n_combos = int(combo_id.max()) + 1 if len(combo_id) else 0
    covered = _distinct_per_set(set_id, combo_id, n_sets, n_combos)
    p = Prepared(df, params, holds, outputs, set_id, n_sets, first_row, combo_id, n_combos, covered, row_id=row_id,
                 new_holds=hold_values, strict=strict, open=open_rows(table.attrs, q, row_id))
    mcq = q.get("monteCarlo")
    if any(r == "mc_seed" for c, r in roles.items() if c in table.columns) or isinstance(mcq, dict):
        gone = [c for c in cnt.sent if c in df.columns and c not in params and c not in holds and c != seed_col] if cnt is not None else []
        p.mc = _mc_cells(p, mcq if isinstance(mcq, dict) else {}, seed_col, gone)
    if cnt is not None and rows is not None:
        _of_study(p, cnt, rows, q, at)
        p.raw = raw
    p.asked, p.trail, p.doubles = (table, q), trail, double
    p.cut_args = {"where": {"expr": str(q.get("rowFilter") or "")},
                  "values": {"columns": {**{c: v for c, v in (q.get("holdValues") or {}).items() if c in holds and v},
                                         **{c: [v] for c, v in at.items()}}}}
    for d in derived:
        if d.get("kind") == "set":
            name, op, col = (d.get("name") or "").strip(), d.get("op"), d.get("column")
            if not name:
                raise QuestionError("A new column needs a name.")
            if col not in df.columns:
                raise QuestionError(f"No column named {col!r}")
            if op not in SET_OPS:
                raise QuestionError(f"Unknown operation: {op}")
            p.set_cols[name] = set_aggregate(df[col], set_id, n_sets, op, hold_mask(df, d.get("where")))
    return p


def assumed_in(df: pd.DataFrame, holds: List[str], q: Dict, cnt: Optional[counted.Counting]) -> Dict[str, Any]:
    """T3.1: the working assumptions with a value everything is judged at (`assumed`: the question's, else the study's).
    One that no run has is not one of them: then every value counts, as with none said. `_every`: none (what-if)."""
    if q.get("_every"):
        return {}
    said = q.get("assumed") if isinstance(q.get("assumed"), dict) else cnt.assumed if cnt is not None else {}
    return {c: v for c, v in (said or {}).items() if c in holds and v is not None and same_value(df[c], v).any()}


def same_value(col: pd.Series, v: Any) -> np.ndarray:
    from svcore.sweeps_common import same_value as same
    return same(col, v)


def _of_study(p: Prepared, cnt: counted.Counting, rows: counted.Rows, q: Dict, at: Dict[str, Any]) -> None:
    """What a study's table adds to the prepared one: the runs with no result, the sets with an empty input, the
    combinations each set has a result in, several rows of one run judged by the worst of them."""
    p.counting, p.rows, p.back = cnt, rows, rows.none == ""
    _add_asked(p, cnt, q, at)
    if p.mc is not None and not p.mc.silent and cnt.mc_count:         # before the crashed ones go: what was asked of each set
        p.sent = _distinct_per_set(p.set_id, p.combo_id, p.n_sets, p.n_combos, (np.bincount(p.mc.cell, minlength=p.mc.n_cells) >= cnt.mc_count)[p.mc.cell])
    else:
        p.sent = p.covered
    if p.mc is None and len(p.df) and pd.Series(p.set_id * max(p.n_combos, 1) + p.combo_id).duplicated().any():
        p.mc = _mc_cells(p, {"statistic": "worst"})
        p.mc.silent = True
    ran = p.back.copy()
    if p.mc is not None and not p.mc.silent and cnt.mc_count:         # fewer samples back than asked for: not run whole
        ran &= (np.bincount(p.mc.cell, weights=p.back.astype(float), minlength=p.mc.n_cells) >= cnt.mc_count)[p.mc.cell]
    if not ran.all():
        p.covered = _distinct_per_set(p.set_id, p.combo_id, p.n_sets, p.n_combos, ran)
    from svcore.sweep.options import tree_columns
    tree = q.get("options")
    owned = set().union(*tree_columns(tree)) if isinstance(tree, dict) and tree.get("column") else set()     # empty off their branch
    empty = np.zeros(p.n_sets, bool)
    for c in p.params:
        if c not in owned:
            empty |= pd.isna(p.df[c]).to_numpy()[p.first_row]
    p.lacking = empty


def _add_asked(p: Prepared, cnt: counted.Counting, q: Dict, at: Dict[str, Any]) -> None:
    """Rule V: a scenario value the study asks for and nobody was sent yet is a combination every set misses - within what
    the question looks at (the scenario values it keeps; not with a filter over the runs, which may leave it out itself). `at`: the assumptions judged at one
    value - their other values were left out above, so none of them is missing."""
    from svcore import scenarios
    if not cnt.asked or cnt.partial_ok or q.get("rowFilter") or not set(cnt.asked[0]) <= set(p.holds):
        return
    kept = {c: {scenarios._key(v) for v in vs} for c, vs in (q.get("holdValues") or {}).items() if vs}
    kept.update({c: {scenarios._key(v)} for c, v in at.items()})
    asked = [x for x in cnt.asked if all(scenarios._key(v) in kept[c] for c, v in x.items() if c in kept)]
    p.unseen = scenarios.unseen(asked, p.df)
    p.n_combos += len(p.unseen)


def _never_sent(p: Prepared, q: Dict, by: List[Dict], g: Optional[np.ndarray], maximize: bool, score: Optional[np.ndarray], rank: np.ndarray, judge: str) -> Optional[Dict]:
    """Rule V for this answer - as sweeps_common._never_sent says it for the study's own ranking."""
    from svcore import whole
    if p.counting is None or not p.counting.found or p.counting.partial_ok or not p.holds:
        return None
    pairs = np.unique(p.set_id.astype(np.int64) * p.n_combos + p.combo_id)
    had = np.bincount(pairs // p.n_combos, minlength=p.n_sets)
    short = had < p.n_combos
    if p.back is not None:
        short &= ~counted.given_up(p.df, p.back, p.set_id, p.n_sets, p.counting)
    if not short.any():
        return None
    ok = short & _judgeable(p, q, False)
    for r in by:
        ok &= r["so_far"] if "so_far" in r else r["ok"]
    key = None
    if score is not None and len(q.get("objectives") or []) >= 2:
        sc = run_score(p, [{**o, "judge": o.get("judge") or judge} for o in q["objectives"]], q) if q.get("scoreRuns") else None
        key = -sc[0] if sc is not None else None
    elif g is not None:
        key = -g if maximize else g
    ok &= np.isfinite(key) if key is not None else True
    best = int(np.nanargmin(rank)) if np.isfinite(rank).any() else None
    top = None if key is None or best is None else float(key[best])
    ahead = int(ok.sum()) if key is None or top is None else int((ok & (key < top - 1e-12 * abs(top))).sum())
    n = len(p.unseen)
    firsts = np.unique(p.combo_id, return_index=True)[1]
    lack = np.flatnonzero(np.bincount((pairs % p.n_combos)[short[pairs // p.n_combos]], minlength=p.n_combos - n) < int(short.sum()))
    gone = [{h: _py(p.df[h].iloc[firsts[c]]) for h in p.holds} for c in lack[:5000]] + list(p.unseen)
    levels = {h: list({str(v): v for v in [*(_py(x) for x in p.df[h].drop_duplicates().tolist()), *(x[h] for x in p.unseen if h in x)]}.values()) for h in p.holds}
    simple = all((c.get("mode") or "all") in ("all", "only") for c in q.get("conditions") or [])
    proves = judge == "worst" and simple and (q.get("combine") or "and") != "or" and not (key is None and g is not None)
    return whole.never_sent(whole.lacking_values(levels, gone), int(short.sum()), int((p.covered == p.n_combos).sum()), ahead, int(ok.sum()), best is not None, proves)


def is_ready(p: Prepared) -> bool:
    """A ready table - no study of it was found (W10) -, judged where it was measured (whole.judged_on); Monte Carlo samples are
    judged by scenario, as a study's."""
    return not p.strict and (p.mc is None or p.mc.silent)


def _enough(p: Prepared, covered: np.ndarray, expected: int) -> np.ndarray:
    """The sets that may be judged: whole.judged_on."""
    from svcore import whole
    return np.asarray(whole.judged_on(covered, expected, is_ready(p), p.counting is not None and p.counting.partial_ok))


def weighed(p: Prepared) -> np.ndarray:
    """THE rule of what may be set beside what: per set the group it is weighed in - 0, all together, when they ran in every scenario (or
    are a study's, judged strictly); where some of a ready table's did, only those (the others -1: never against one that ran more);
    where none did, one group for each choice of scenarios they were measured in (C4: a calm wind is no better than a strong one)."""
    whole = p.covered >= p.n_combos
    if not is_ready(p) or p.n_combos <= 1 or whole.all():
        return np.zeros(p.n_sets, np.int64)
    if whole.any():
        return np.where(whole, 0, -1)
    pairs = pd.DataFrame({"s": p.set_id, "c": p.combo_id}).drop_duplicates().sort_values(["s", "c"])
    at = pairs.groupby("s")["c"].agg(tuple).reindex(range(p.n_sets))
    first = p.df[p.holds].iloc[np.unique(p.combo_id, return_index=True)[1]]
    order = {c: k for k, c in enumerate(sorted(range(len(first)), key=lambda k: tuple(in_order(v) for v in map(_py, first.iloc[k]))))}
    names = sorted(set(at), key=lambda x: (len(x), [order.get(c, c) for c in x]))
    number = {x: k for k, x in enumerate(names)}
    return np.array([number[x] for x in at], dtype=np.int64)       # (Series.map by tuples fails in pandas 2: its keys become a MultiIndex)


def weighed_at(p: Prepared, group: np.ndarray) -> List[Dict[str, List[Any]]]:
    """What each group of `weighed` was measured at: {scenario column: its values}; one group: [] (nothing tells them apart)."""
    if not len(group) or group.max() < 1:
        return []
    out = []
    for k in range(int(group.max()) + 1):
        rows = p.df[p.holds].iloc[np.flatnonzero(np.isin(p.set_id, np.flatnonzero(group == k)))]
        out.append({h: sorted((_py(v) for v in pd.unique(rows[h].dropna())), key=in_order) for h in p.holds if p.df[h].nunique() > 1})
    return out


def in_every(p: Prepared) -> np.ndarray:
    """The sets with a result in every scenario - or in some, where the study chose or sampled them."""
    from svcore import whole
    return np.asarray(whole.judged_on(p.covered, p.n_combos, False, p.counting is not None and p.counting.partial_ok))


def measured_at(p: Prepared, i: int) -> List[Dict[str, Any]]:
    """The scenarios set i has a result in: [{wind: 5}]."""
    if not p.holds:
        return []
    rows = np.flatnonzero((p.set_id == i) & (p.back if p.back is not None else True))
    _, first = np.unique(p.combo_id[rows], return_index=True)
    return [{h: _py(p.df[h].iloc[int(rows[r])]) for h in p.holds} for r in first]


def _mc_cells(p: Prepared, mcq: Dict, seed_col: Optional[str] = None, gone: Optional[List[str]] = None) -> MonteCarlo:
    from svcore import montecarlo
    st = montecarlo.from_block({"statistic": mcq.get("statistic"), "chance": mcq.get("chance")}) or montecarlo.Settings()
    key = whole = p.set_id * max(p.n_combos, 1) + p.combo_id
    if gone:
        g = _ids(p.df, gone)
        key = key * (int(g.max()) + 1 if len(g) else 1) + g
    _, first, cell = np.unique(key, return_index=True, return_inverse=True)
    cell = cell.astype(np.int64).ravel()
    # each row's sample: its seed, else its place in its cell (the samples of two sets pair by their order)
    seed = p.df[seed_col].to_numpy() if seed_col else pd.Series(cell).groupby(cell).cumcount().to_numpy() + 1
    out = MonteCarlo(cell, len(first), p.set_id[first], p.combo_id[first], first, st.statistic, st.chance, seed, seed_col)
    if gone:
        _, up_first, up = np.unique(whole[first], return_index=True, return_inverse=True)
        if len(up_first) < len(first):
            out.up, out.up_first = up.ravel(), up_first
    return out


def mc_answer(p: Prepared, rank: np.ndarray, goal: Optional[Dict], pareto: bool) -> Dict:
    """MC (C7): the Results screen's Monte Carlo part, as the study's ranking gives it (sweeps_common.rank, the same
    helpers of svcore/montecarlo.py): the samples per set and scenario found, the leading sets' 95 % intervals of the
    goal and the best against the runner-up, paired on the seeds both ran - in the goal's units."""
    from svcore import montecarlo
    mc = p.mc
    assert mc is not None
    n = np.bincount(mc.cell, minlength=mc.n_cells)
    out: Dict[str, Any] = {"statistic": mc.statistic, "chance": mc.chance, "column": mc.column,
                           "samples": {"min": int(n.min()) if len(n) else 0, "max": int(n.max()) if len(n) else 0},
                           "sets": [], "compare": None}
    gcol = (goal or {}).get("column")
    if pareto:
        out["note"] = "pareto"                 # several goals: no single score to compare
        return out
    if not goal or not gcol or gcol in p.set_cols or gcol not in p.df.columns or mc.seed is None:
        return out
    maximize = goal.get("direction", "max") != "min"
    agg = str(goal["judge"]) if goal.get("judge") in JUDGES else "worst"
    seed = mc.seed
    sign = -1.0 if maximize else 1.0
    raw = pd.to_numeric(p.df[gcol], errors="coerce").to_numpy(dtype=float)
    lead = [int(i) for i in np.argsort(np.where(np.isfinite(rank), rank, np.inf), kind="stable")[:montecarlo.CI_TOP]
            if np.isfinite(rank[i])]
    sets_rows = {s: np.flatnonzero(p.set_id == s) for s in lead}

    def samples(s: int) -> List[Any]:
        r = sets_rows[s]
        return [montecarlo.samples_of(p.combo_id[r], seed[r], sign * raw[r], agg)]

    def goal_units(lo: Optional[float], hi: Optional[float]) -> Tuple[Optional[float], Optional[float]]:
        if lo is None or hi is None:
            return lo, hi
        a, b = sorted((sign * lo, sign * hi))
        return a, b

    for s in lead:
        c = montecarlo.set_ci(samples(s), mc.statistic)
        lo, hi = goal_units(c["ci_low"], c["ci_high"])
        out["sets"].append({"set": s, "rank": int(rank[s]), "n": c["n"], "ci_low": lo, "ci_high": hi})
    if len(lead) >= 2:
        c = montecarlo.paired_ci(samples(lead[0]), samples(lead[1]), mc.statistic)
        lo, hi = goal_units(c["ci_low"], c["ci_high"])
        out["compare"] = {"best": lead[0], "runner_up": lead[1], "n": c["n"], "ci_low": lo, "ci_high": hi,
                          "verdict": c["verdict"]}
    return out


def judged(p: Prepared, col: str, maximize: bool, judge: Any = None) -> np.ndarray:
    """`with_bounds`, and no number where the value hangs on a bound ("<0.05"): nobody knows it."""
    v = with_bounds(p, col, maximize, judge)
    at = hanging(p, col, maximize, judge)
    return v if at is None else np.where(at, np.nan, v)


def hanging(p: Prepared, col: str, maximize: bool, judge: Any = None) -> Optional[np.ndarray]:
    """Per set: its goal is only known as below, or above, what stands there; None: of no set."""
    if col not in p.open or col in p.set_cols:
        return None
    op = judge_op(maximize, judge) if p.mc is None or p.mc.silent else "mean"
    at = hangs(pd.to_numeric(p.df[col], errors="coerce").to_numpy(dtype=float), p.open[col], p.set_id, p.n_sets, op)
    return at if at.any() else None


def only_as(p: Prepared, col: Any, v: np.ndarray, op: str) -> Dict[str, Any]:
    """{bounds: {set: "<0.05"}} for a column of the answer: where its value is no number, only as sure as a bound of the file."""
    if col not in p.open:
        return {}
    got = written(np.asarray(v, float), pd.to_numeric(p.df[col], errors="coerce").to_numpy(dtype=float), p.open[col], p.set_id, op)
    return {"bounds": got} if got else {}


def with_bounds(p: Prepared, col: str, maximize: bool, judge: Any = None) -> np.ndarray:
    """A goal's value per set: judge (SX5) across the combinations; with Monte Carlo, of each combination's
    statistic over its samples (the pessimistic side: p90 of a goal to maximise is the 10th percentile)."""
    op = judge_op(maximize, judge)
    if p.mc is None or col in p.set_cols:
        return _agg(p, col, op)
    k = (col, f"mc:{op}:{int(maximize)}")
    v = p.aggs.get(k)
    if v is None:
        v = judged_runs(p, pd.to_numeric(p.df[col], errors="coerce").to_numpy(dtype=float), maximize, judge)
        v.setflags(write=False)
        p.aggs[k] = v
    return v


def judged_runs(p: Prepared, raw: np.ndarray, maximize: bool, judge: Any = None) -> np.ndarray:
    """`judged`, of a number per run that is no column of the table."""
    op = judge_op(maximize, judge)
    if p.mc is None:
        return set_aggregate(pd.Series(raw), p.set_id, p.n_sets, op)
    from svcore import montecarlo
    sgn = -1.0 if maximize else 1.0
    red = montecarlo.reduce_groups(p.mc.cell, sgn * raw, np.ones(len(raw), bool), p.mc.statistic, p.mc.chance, p.mc.n_cells)
    return set_aggregate(pd.Series(sgn * p.mc.worst(red["value"], "max")), p.mc.sets, p.n_sets, op)


def run_score(p: Prepared, objs: List[Dict], q: Dict) -> Optional[Tuple[np.ndarray, List[List[float]]]]:
    """SM-E17: a study table's weighted score as the study's loop ranks by it (svcore/objective.py): the weighted sum in
    each run, judged over the set's runs - 1 is the best on every output. (score, each output's [lo, hi]); None when an
    objective is no column of the runs (a per-set column: the loop cannot rank by it either)."""
    from svcore import objective as goals
    if len(objs) < 2 or any(o.get("column") not in p.df.columns for o in objs):
        return None
    # a scale that is not kept: over the runs that meet the limits, each by itself - as the loop measures it (objective.filled), one star
    ok = np.ones(len(p.df), bool)
    for c in q.get("conditions") or []:
        r = _run_meets(p, c)
        ok &= _condition(p, c)["ok"][p.set_id] if r is None else r
    total = np.zeros(len(p.df))
    scales: List[List[float]] = []
    for o, w in zip(objs, goals.shares(objs)):
        v = pd.to_numeric(p.df[o["column"]], errors="coerce").to_numpy(dtype=float)
        lo, hi = goals.scale_of(o) or goals.measure(v, ok)
        scales.append([lo, hi])
        total = total + w * ((v - lo) if o.get("direction", "max") == "min" else (hi - v)) / (hi - lo)
    for o in objs:
        if (at := hanging(p, o["column"], o.get("direction", "max") != "min", o.get("judge"))) is not None:
            total = np.where(at[p.set_id], np.nan, total)
    return 1.0 - judged_runs(p, total, False, objs[0].get("judge")), scales


def question_of_study(doc: Dict) -> Dict:
    """The question of a study saved by the app (.svsweep) as the app asks it (sweeps/studyState.ts wireQuestion,
    AUTO-3): a column removed in the cleaning step is ignored, and every output shows per set as the study chose.
    Anything else (a plain question) is returned as it is."""
    if "question" not in doc:
        return dict(doc)
    q = dict(doc["question"])
    removed = set(q.get("removed") or [])
    q["roles"] = {c["name"]: ("ignore" if c["name"] in removed else c["role"]) for c in doc.get("columns", [])}
    agg = q.get("outputAgg")
    q["outputAgg"] = agg if isinstance(agg, dict) else (
        {c: agg for c in [n for n, r in q["roles"].items() if r == "output"]
         + [d.get("name") for d in q.get("derived") or [] if d.get("kind") == "row"]} if isinstance(agg, str) else {})
    return q


def with_cells(table: pd.DataFrame, cells: Optional[List[Dict]]) -> pd.DataFrame:
    """The table with the values fixed by hand (S2) - a copy; the table itself is kept as read."""
    if not cells:
        return table
    df = table.copy()
    for c in cells:
        col, row = c.get("column"), c.get("row")
        if col not in df.columns:
            raise QuestionError(f"Fixed value: no column named {col!r}")
        if row not in df.index:
            raise QuestionError(f"Fixed value: no run {row} in the table")
        v = c.get("value")
        if pd.api.types.is_numeric_dtype(df[col]) and v is not None:
            try:
                v = float(v)
            except (TypeError, ValueError):
                raise QuestionError(f"Fixed value of {col}: {v!r} is not a number") from None
        df.at[row, col] = np.nan if v is None and pd.api.types.is_numeric_dtype(df[col]) else v
    return df


def _row_filter(df: pd.DataFrame, expr: Optional[str]) -> pd.DataFrame:
    """Only the runs where the formula holds (S2: "crashed == 0"); a missing answer leaves the run out."""
    if not expr or not str(expr).strip():
        return df
    try:
        v = row_formula(df, str(expr))
    except DerivedError as e:
        raise QuestionError(f"Keep runs where: {e}") from None
    if v.dtype == object:
        raise QuestionError("Keep runs where: the formula gives text - a condition is needed (x > 3, name == \"a\")")
    return df[np.isfinite(v) & (v != 0)]


def kept_runs(table: pd.DataFrame, q: Dict) -> pd.DataFrame:
    """The runs the study keeps, with its per-run new columns: fixed values, runs left out, the new
    columns, the keep-runs condition (S2) - the table's own index kept."""
    from svcore.sweep.by_values import named_now, settled
    q = settled(table, named_now(table, q))
    df = with_cells(table, q.get("cells"))
    if q.get("exclude"):
        df = df[~df.index.isin(q["exclude"])]
    new_cols: Dict[str, Any] = {}
    for d in q.get("derived") or []:
        if d.get("kind") == "row" and (d.get("name") or "").strip():
            new_cols[d["name"].strip()] = row_formula(df.assign(**new_cols) if new_cols else df, d.get("expr") or "")
    if new_cols:
        df = df.assign(**new_cols)
    return _row_filter(df, q.get("rowFilter"))


def table_as_edited(table: pd.DataFrame, q: Dict) -> pd.DataFrame:
    """The table as the study's recipe makes it (S2c, for export): the kept runs with the new columns,
    without the removed columns; display names and units in the header."""
    df = kept_runs(table, q)
    removed = set(q.get("removed") or [])
    df = df[[c for c in df.columns if c not in removed]]
    labels, units = q.get("labels") or {}, q.get("units") or {}
    names = {c: (labels.get(c) or c) + (f" [{units[c]}]" if units.get(c) else "") for c in df.columns}
    return df.rename(columns=names).reset_index(drop=True)


def _values(s: pd.Series, limit: int = 200) -> List[Any]:
    """A scenario column's distinct values, sorted (text as text, numbers as numbers)."""
    u = pd.unique(s.dropna())
    try:
        u = sorted(u)
    except TypeError:
        u = sorted(u, key=str)
    return [_py(v) for v in u[:limit]]


JUDGES = ("worst", "mean", "median", "p90", "best")


def judge_op(maximize: bool, judge: Any = None) -> str:
    """SX5: the operation over a set's runs that judges a goal - the worst case unless the goal says otherwise.
    "p90": the value 90 % of the runs reach (bigger is better: the 10th percentile; smaller is better: the 90th)."""
    j = judge if judge in JUDGES else "worst"
    if j == "worst":
        return "min" if maximize else "max"
    if j == "best":
        return "max" if maximize else "min"
    if j == "p90":
        return "p10" if maximize else "p90"
    return str(j)


def _agg(p: Prepared, col: str, op: str) -> np.ndarray:
    """`op` of column `col` per set, kept with the prepared table (read-only: shared by every answer)."""
    if col in p.set_cols:
        return p.set_cols[col]
    v = p.aggs.get((col, op))
    if v is None:
        v = _set_values(p, col, op)
        v.setflags(write=False)
        p.aggs[(col, op)] = v
    return v


_FAST_OPS = ("mean", "min", "max", "spread", "count", "std")


def _set_values(p: Prepared, col: str, op: str) -> np.ndarray:
    """As set_aggregate, without grouping the rows again for every column: the rows in set order are found once
    (every set has a row: set ids come from the rows). Empty cells are left out, as pandas does."""
    if op not in _FAST_OPS or not p.n_sets:
        return set_aggregate(p.df[col], p.set_id, p.n_sets, op)
    v = pd.to_numeric(p.df[col], errors="coerce").to_numpy(dtype=float)
    if op in ("min", "max", "spread"):
        if p.by_set is None:
            order = np.argsort(p.set_id, kind="stable")
            p.by_set = (order, np.searchsorted(p.set_id[order], np.arange(p.n_sets)))
        order, starts = p.by_set
        vs = v[order]
        if op == "min":                                  # fmin / fmax: NaN only when every value is
            return np.fmin.reduceat(vs, starts)
        if op == "max":
            return np.fmax.reduceat(vs, starts)
        return np.fmax.reduceat(vs, starts) - np.fmin.reduceat(vs, starts)
    ok = ~np.isnan(v)
    n = np.bincount(p.set_id, weights=ok.astype(float), minlength=p.n_sets)
    if op == "count":
        return n
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = np.bincount(p.set_id, weights=np.where(ok, v, 0.0), minlength=p.n_sets) / n
        if op == "mean":
            return mean
        dev = np.where(ok, v - mean[p.set_id], 0.0)
        return np.sqrt(np.bincount(p.set_id, weights=dev * dev, minlength=p.n_sets) / n)


def grid_of(p: Prepared):
    """The parameter grid of a prepared table (svcore/sweep/grid.py), made once."""
    if p.grid is None:
        from svcore.sweep.grid import Grid
        p.grid = Grid(p)
    return p.grid


def _condition_in(p: Prepared, col: Any, values: Any) -> Dict:
    """A parameter's value is one of `values` (text compared as text, numbers as numbers): one value
    per set, met or not. worst = 1 when met, 0 when not; margin the same minus 0.5 (< 0: fails)."""
    if col not in p.params:
        raise QuestionError(f"{col}: 'one of' is for a parameter")
    if not isinstance(values, list):
        raise QuestionError(f"{col}: 'one of' needs a list of values")
    v = p.df[col].to_numpy()[p.first_row]
    want_txt = {str(x) for x in values}
    nums = []
    for x in values:
        try:
            nums.append(float(x))
        except (TypeError, ValueError):
            pass
    if pd.api.types.is_numeric_dtype(p.df[col]):
        ok = np.isin(v.astype(float), np.asarray(nums, dtype=float))
    else:
        ok = np.array([str(x) in want_txt for x in v], dtype=bool)
    w = ok.astype(float)
    return {"ok": ok, "worst": w, "margin": w - 0.5, "passed": w, "needed": np.ones(p.n_sets)}


def off_branch(p: Prepared, q: Dict, col: Any) -> np.ndarray:
    """SX3: per set - its design choice never gives this result (an output only another choice has): no run of that choice has a number of it.
    A word there ("n/a", FAIL) is a result that is missing, and so is a blank where its neighbours have numbers. A table joined to others is no
    choice of a design: what it did not measure is not known."""
    out = np.zeros(p.n_sets, bool)
    if col in p.set_cols or col not in p.df.columns or not (q.get("options") or q.get("_branch")):
        return out
    words = (p.asked[0] if p.asked else p.df).attrs.get("words") or {}
    if col in words and words[col] is None:
        return out
    asked = np.isin(p.row_id, words.get(col) or []) if len(p.row_id) == len(p.df) else np.zeros(len(p.df), bool)      # ("n/a", FAIL: it was asked for)
    has = np.bincount(p.set_id, weights=asked | np.isfinite(pd.to_numeric(p.df[col], errors="coerce").to_numpy(dtype=float)), minlength=p.n_sets) > 0
    if q.get("_branch"):                                   # (the rows of one choice)
        return out if has.any() else ~out
    from svcore.sweep.options import leaves
    from svcore.sweep.transfer import _match
    first, src = p.df.iloc[p.first_row], source_of(p.df)
    for path in leaves(q["options"]):
        own = [(c, v) for c, v in path if c != src and c in first.columns]
        if own:
            mine = np.logical_and.reduce([np.asarray(_match(first[c], v), bool) for c, v in own])
            if not has[mine].any():
                out |= mine
    return out


def _branch_scoped(p: Prepared, c: Dict, r: Dict, q: Dict) -> Dict:
    """SX3: a set outside the condition's branch (`branch`: "controller=PID / filter_type=A" or its start), or whose
    design choice never gives its column (`off_branch`), is not judged by it - it passes."""
    skip = off_branch(p, q, c.get("column"))
    want = str(c.get("branch") or "")
    if want:
        out = np.zeros(p.n_sets, bool)
        for part in want.split(" / "):
            col, _, val = part.partition("=")
            if col in p.df.columns:
                v = p.df[col].to_numpy()[p.first_row]
                txt = np.array([str(int(x)) if isinstance(x, float) and x.is_integer() else str(x) for x in v])
                out |= txt != val
        skip |= out
    if not skip.any():
        return r
    return {**r, "ok": np.asarray(r["ok"], bool) | skip}


def _condition(p: Prepared, c: Dict) -> Dict:
    col, op = c.get("column"), c.get("op")
    if c.get("in") is not None:                            # MF01: a parameter among these values (categorical)
        return _condition_in(p, col, c["in"])
    if op not in _OPS:
        raise QuestionError(f"Unknown comparison: {op}")
    try:
        limit = float(c.get("value"))  # type: ignore[arg-type]   # None -> TypeError -> the message below
    except (TypeError, ValueError):
        raise QuestionError(f"{col}: the limit must be a number") from None
    lower_worse = op in _LOWER_IS_WORSE
    if col in p.set_cols:                                  # one value per set: met or not
        v = p.set_cols[col]
        with np.errstate(invalid="ignore"):
            ok = _OPS[op](v, limit) & ~np.isnan(v)
        margin = (v - limit) if lower_worse else (limit - v) if op in ("<=", "<") else np.full(p.n_sets, np.nan)
        return {"ok": ok, "worst": v, "margin": margin, "passed": ok.astype(float), "needed": np.ones(p.n_sets),
                "reach": np.isfinite(v)}
    if col not in p.df.columns:
        raise QuestionError(f"No column named {col!r}")
    vals = pd.to_numeric(p.df[col], errors="coerce").to_numpy(dtype=float)
    mode = c.get("mode") or "all"
    scope = hold_mask(p.df, c.get("where")) if mode == "only" else None
    with np.errstate(invalid="ignore"):
        row_ok = _OPS[op](vals, limit) & ~np.isnan(vals)               # an empty output fails; an infinite one is a number (a gain margin)
    set_of, combo_of = p.set_id, p.combo_id
    ran = p.back if p.back is not None and not p.back.all() else None
    if p.mc is not None:
        # MC: a chance constraint - a combination of a set holds when at least `chance` of its samples do; its value
        # is the one that share of the samples reach (so the limit holds on it exactly then)
        from svcore import montecarlo
        mc = p.mc
        with np.errstate(invalid="ignore", divide="ignore"):
            share = np.bincount(mc.cell, weights=row_ok.astype(float), minlength=mc.n_cells) / \
                np.bincount(mc.cell, minlength=mc.n_cells)
        vals = mc.worst(montecarlo.chance_value(mc.cell, vals, mc.n_cells, mc.chance, lower_worse), "min" if lower_worse else "max")
        row_ok = mc.worst(share, "min") >= mc.chance - 1e-12
        scope = scope[mc.row] if scope is not None else None
        ran = (np.bincount(mc.cell, weights=ran.astype(float), minlength=mc.n_cells) > 0)[mc.up_first if mc.up_first is not None else slice(None)] if ran is not None else None
        set_of, combo_of = mc.sets, mc.combos
    sid, ok_rows, v = (set_of, row_ok, vals) if scope is None else (set_of[scope], row_ok[scope], vals[scope])
    passed = np.bincount(sid, weights=ok_rows.astype(float), minlength=p.n_sets)
    rows = np.bincount(sid, minlength=p.n_sets).astype(float)
    if scope is None:
        expected, covered = p.n_combos, p.covered
    else:
        cid = combo_of[scope]
        expected = int(len(np.unique(cid)))
        covered = _distinct_per_set(set_of, combo_of, p.n_sets, p.n_combos, scope if ran is None else scope & ran)
    reach: Optional[np.ndarray] = None
    so_far = np.ones(p.n_sets, bool)                 # atLeast / share: a scenario more may still make up for it
    if mode in ("atLeast", "share"):
        # SX5 "share": at least pct % of the combinations a set must run (rounded up: 90 % of 3 is 3)
        of = p.covered.astype(float) if is_ready(p) else np.full(p.n_sets, float(p.n_combos))          # (of those it was measured in)
        needed = np.ceil(float(c.get("pct") or 100) / 100.0 * of - 1e-9) if mode == "share" else np.full(p.n_sets, float(int(c.get("k") or 0)))
        ok = passed >= needed
    else:
        so_far = (passed == rows) & ((rows > 0) | (is_ready(p) and expected > 0))     # (asked only elsewhere than where it was measured: met)
        if is_ready(p):
            covered = p.covered
        ok = _enough(p, covered, expected) & so_far
        needed = np.full(p.n_sets, float(expected)) if not is_ready(p) else rows if scope is not None else p.covered.astype(float)
        # R48-A3: the sets this limit alone could let through at some value - every run there, each with a result
        finite = np.bincount(sid, weights=np.isfinite(v).astype(float), minlength=p.n_sets)
        reach = _enough(p, covered, expected) & (finite == rows) & (rows > 0)
    if scope is None and p.mc is None:                     # the worst case does not depend on the limit: kept
        worst = np.array(_agg(p, str(col), "min" if lower_worse else "max"))
    else:
        s = pd.Series(v).groupby(sid)
        worst_s = s.min() if lower_worse else s.max()
        worst = np.full(p.n_sets, np.nan)
        worst[worst_s.index.to_numpy(dtype=int)] = worst_s.to_numpy(dtype=float)
    if lower_worse:
        margin = worst - limit
    elif op in ("<=", "<"):
        margin = limit - worst
    else:
        margin = np.full(p.n_sets, np.nan)
    return {"ok": ok, "worst": worst, "margin": margin, "passed": passed, "needed": needed, "reach": reach, "so_far": so_far}


def _blockers(conds: List[Dict], results: List[Dict], qconds: List[Dict], complete: np.ndarray) -> None:
    """R48-A3 (all limits together, "and"): for each limit, on every set - how many would hold were it the only one
    dropped (`dropHolds`), and the value it would have to move to for the first of those to hold (`firstAt`; None
    when no set would, or the limit is not a plain comparison)."""
    oks = [r["ok"] for r in results]
    for i, (cd, r, qc) in enumerate(zip(conds, results, qconds)):
        others = complete.copy()
        for j, ok in enumerate(oks):
            if j != i:
                others &= ok
        cd["dropHolds"] = int(others.sum())
        cd["firstAt"] = None
        op, reach = qc.get("op"), r.get("reach")
        if reach is None or qc.get("in") is not None or op not in _OPS:
            continue
        cand = others & reach & np.isfinite(r["worst"])
        if cand.any() and op in ("<=", "<", ">=", ">"):
            w = r["worst"][cand]                  # each set's worst run: its largest under "at most", smallest under "at least"
            cd["firstAt"] = float(w.max() if op in _LOWER_IS_WORSE else w.min())


def answer(p: Prepared, q: Dict) -> Dict:
    """Per parameter set: its parameters, outputs (aggregated), new columns, each condition (worst,
    margin, passed), the goal, holds or not, its rank. Column arrays, one entry per set."""
    cols: Dict[str, np.ndarray] = {}
    meta: List[Dict] = []

    def add(name, values, group, **extra):
        cols[name] = values
        meta.append({"name": name, "group": group, **extra})

    for c in p.params:
        add(c, p.df[c].to_numpy()[p.first_row], "param")
    agg = q.get("outputAgg") or {}
    for c in p.outputs:
        op = agg.get(c, "mean")
        if op not in SET_OPS:
            op = "mean"
        add(c, _agg(p, c, op), "output", agg=op, **only_as(p, c, _agg(p, c, op), op))
        check_cancelled()                                # a newer question (a new limit) stops this one
    for name, v in p.set_cols.items():
        add(name, v, "derived")
    complete, measured = in_every(p), _enough(p, p.covered, p.n_combos)
    late = ~complete                                     # ranked after those measured in every scenario: the first is the best only among these
    # the conditions together: all of them (and) or at least one (or); none: every complete set holds
    any_of = (q.get("combine") or "and") == "or"
    met = np.zeros(p.n_sets, bool) if any_of and q.get("conditions") else np.ones(p.n_sets, bool)
    conds, results = [], []
    for i, c in enumerate(q.get("conditions") or []):
        check_cancelled()
        r = _condition(p, c)
        if q.get("options"):                             # SX3: design choices - where a condition does not apply
            r = _branch_scoped(p, c, r, q)
        results.append(r)
        met = (met | r["ok"]) if any_of else (met & r["ok"])
        label = (f"{c.get('column')} ∈ {{{', '.join(str(x) for x in c['in'])}}}" if c.get("in") is not None
                 else f"{c.get('column')} {c.get('op')} {_plain(c.get('value'))}")
        add(f"#c{i}.worst", r["worst"], "condition", condition=i, label=label, part="worst", **only_as(p, c.get("column"), r["worst"], "min" if c.get("op") in (">=", ">") else "max"))
        add(f"#c{i}.margin", r["margin"], "condition", condition=i, label=label, part="margin")
        add(f"#c{i}.passed", r["passed"], "condition", condition=i, label=label, part="passed")
        need_c = np.asarray(r["needed"], dtype=float)
        conds.append({"label": label, "column": c.get("column"), "met": int(r["ok"].sum()),
                      # MF00: "fails in k of n" - the combinations a set must pass (the most any set needs)
                      "needed": int(np.nanmax(need_c)) if need_c.size and np.isfinite(need_c).any() else 0})
    able = measured & _judgeable(p, q, any_of)
    holds = able & met
    unknown = not_known(p, q, holds.astype(bool), able)  # a run gave no result and nothing that came back breaks a limit: neither holds nor fails (U4)
    for d, r, x in zip(conds, results, q.get("conditions") or []):          # (one whose missing result alone is wanting breaks no limit: it is not known)
        # ... nor does one whose value is no number (a text in a cell, an empty one): counted by the runs that do break it
        alone = breaks_one(p, x) if not any_of and (p.mc is None or p.mc.silent) and (not able.all() or _blank(p, x)) else None
        d["broken"] = int((able & ~r["ok"] if alone is None else alone).sum())
    if conds and not any_of:
        _blockers(conds, results, q.get("conditions") or [], able)
    goal = q.get("goal") or None
    rank = np.full(p.n_sets, np.nan)
    g: Optional[np.ndarray] = None
    maximize = True
    if goal and goal.get("column"):
        gcol, maximize = goal["column"], goal.get("direction", "max") != "min"
        if gcol not in p.df.columns and gcol not in p.set_cols:
            raise QuestionError(f"No column named {gcol!r}")
        judge = goal.get("judge") if goal.get("judge") in JUDGES else "worst"
        g = judged(p, gcol, maximize, judge)
        add("#goal", g, "goal", column=gcol, direction="max" if maximize else "min", judge=judge, **only_as(p, gcol, with_bounds(p, gcol, maximize, judge), judge_op(maximize, judge)))
        idx = np.where(holds & np.isfinite(g))[0]
        order = idx[np.lexsort((-g[idx] if maximize else g[idx], late[idx]))]
        rank[order] = np.arange(1, len(order) + 1)
    elif results and len(q.get("objectives") or []) < 2:
        # RES-1: limits and no goal - among those that meet them, the farthest inside is first (how_far.inside, as the study's ranking)
        broken = -np.column_stack([np.asarray(r["margin"], float) for r in results])
        idx = np.where(holds)[0]
        deep = how_far.inside(broken, how_far.scales(broken))
        order = idx[np.lexsort((deep[idx], late[idx]))]
        rank[order] = np.arange(1, len(order) + 1)
    # what tells nothing: a column with one value over all sets; an output with the same value
    # in every combination of each set (the scenarios do not move it)
    for m in meta:
        v = cols[m["name"]]
        if m["group"] in ("param", "output", "derived") and np.issubdtype(np.asarray(v).dtype, np.number):
            f = np.asarray(v, dtype=float)
            f = f[np.isfinite(f)]
            m["constant"] = bool(len(f) == 0 or f.min() == f.max())
        elif m["group"] == "param":
            m["constant"] = len(pd.unique(pd.Series(v).dropna())) <= 1
    for m in meta:
        if m["group"] == "output" and m["name"] in p.df.columns and p.holds:
            spread = _agg(p, m["name"], "spread")
            check_cancelled()
            m["flat"] = bool(np.nanmax(np.nan_to_num(spread, nan=0.0)) == 0) if len(spread) else False
    partial = np.zeros(p.n_sets)
    for m in meta:                                   # some combinations pass, not all: scenarios disagree
        if m.get("part") == "passed":
            ps, need = cols[m["name"]], p.covered if is_ready(p) else p.n_combos
            partial = np.maximum(partial, ((ps > 0) & (ps < need)).astype(float))
    from svcore.sweep.analysis import objectives as _objectives
    from svcore.sweep.grid import robustness
    # SX5: a goal's judge (worst, mean...) is every objective's of it unless one says its own
    objs = [{**o, "judge": o.get("judge") or (goal or {}).get("judge")} for o in q.get("objectives") or []]
    group = weighed(p) if len(objs) >= 2 else None         # a front, and the balanced one on it, is of those that may be weighed together
    front, score, level, dist, knee = _objectives(p, objs, holds, group=group)
    # SM-E17: a study's table ranks as the study's loop does - one formula, so Results and the next round agree
    by_run = run_score(p, objs, q) if q.get("scoreRuns") else None
    if by_run is not None:
        score = np.where(np.isfinite(score), by_run[0], np.nan)
    if front is not None:
        add("#pareto", front, "result")
        add("#score", score, "result")
        add("#front", level, "result")
        add("#knee", knee, "result")              # the balanced choice on the front
        apart = weighed_at(p, group) if group is not None else []
        if apart and group is not None:           # none ran in every scenario: a front for each choice of scenarios, never one over them
            add("#apart", group.astype(float), "result", at=apart)
        # each further objective's worst case (the first is #goal): the axes of a Pareto plot (S19)
        for i, o in enumerate(objs[1:], 1):
            if o.get("column") in p.df.columns or o.get("column") in p.set_cols:
                mx = o.get("direction", "max") != "min"
                add(f"#obj{i}", judged(p, o["column"], mx, o.get("judge")), "goal", column=o["column"],
                    direction="max" if mx else "min", judge=o.get("judge") if o.get("judge") in JUDGES else "worst",
                    **(only_as(p, o["column"], with_bounds(p, o["column"], mx, o.get("judge")), judge_op(mx, o.get("judge"))) if o["column"] in p.open else {}))
    if score is not None and len(objs) >= 2:
        # several things to optimize: the sets that hold are ranked by the weighted score (1 = best
        # on every one), so the weights decide the order - the first alone used to rank them.
        # rankBy "pareto" (owner, 2026-11-03): the front first, then the next front..., and within a
        # front the closest to the ideal point first (no weights needed to agree on the front)
        idx = np.where(holds & np.isfinite(score))[0]
        if q.get("rankBy") == "pareto" and level is not None:
            order = idx[np.lexsort((dist[idx] if by_run is None else -score[idx], level[idx], late[idx]))]       # (a study's: its star is the loop's)
        else:
            order = idx[np.lexsort((-score[idx], late[idx]))]
        rank = np.full(p.n_sets, np.nan)
        rank[order] = np.arange(1, len(order) + 1)
    check_cancelled()
    robust = {c: t for c, t in (q.get("robust") or {}).items() if c in p.params}
    grid = grid_of(p) if robust else None
    if grid is not None:
        # robust to some parameters (S06): a set holds robustly when every set within their
        # tolerance holds too; then only those are ranked - by the goal's worst case within the
        # tolerance, or by the score when there are several objectives
        rh, rg, seen = robustness(grid, holds.astype(float), g, maximize, robust)
        add("#robustHolds", rh, "result")
        add("#robustSeen", seen, "result")
        if g is not None:
            add("#robustGoal", rg, "result", column=goal["column"] if goal else None, direction="max" if maximize else "min")
        key: Optional[np.ndarray] = None                     # bigger is better
        if score is not None and len(objs) >= 2:
            key = score
        elif g is not None:
            key = rg if maximize else -rg
        rank = np.full(p.n_sets, np.nan)
        if key is not None:
            idx = np.where((rh == 1) & np.isfinite(key))[0]
            order = idx[np.lexsort((-key[idx], late[idx]))]
            rank[order] = np.arange(1, len(order) + 1)
    if front is not None and len(objs) >= 2:
        # ★ of each front is the first of the one ranking. "Balanced, no goal favoured" is another idea only where the weights favour one:
        # with equal weights it is the same question, and two marks for it would contradict each other
        of = group if group is not None else np.zeros(p.n_sets, np.int64)
        ahead = np.zeros(p.n_sets)
        for k in np.unique(of[np.isfinite(rank)]):
            mine = np.flatnonzero((of == k) & np.isfinite(rank))
            ahead[mine[np.argmin(rank[mine])]] = 1
        add("#first", ahead, "result")
        if len({float(o.get("weight", 1) or 0) for o in objs}) == 1:
            cols["#knee"] = ahead.copy()
    add("#partial", partial, "result")
    add("#holds", holds.astype(float), "result")
    add("#complete", complete.astype(float), "result")
    add("#judged", (~unknown).astype(float), "result")            # its verdict is known: it holds, or something that came back breaks a limit
    add("#covered", p.covered.astype(float), "result")
    if unknown.any():
        add("#unknown", unknown.astype(float), "result")
    unstarted = _never_ran(p)
    if unstarted.any():
        add("#neverRan", unstarted.astype(float), "result")
    add("#rank", rank, "result")
    add("#runs", np.bincount(p.set_id, minlength=p.n_sets).astype(float), "result")
    where = is_ready(p) and bool(late.any())             # C4: some were measured in some scenarios only - in which, said beside each
    for h in p.holds if where else []:
        add(f"#at:{h}", _at(p, h), "scenario", column=h)
    first = int(np.nanargmin(rank)) if np.isfinite(rank).any() else None
    out: Dict[str, Any] = {"columns": meta, "data": cols, "conditions": conds,
           "counts": {"sets": p.n_sets, "holding": int(holds.sum()), "held": int(holds.sum()), "where": where, "complete": int(complete.sum()), "judged": int((~unknown).sum()), **({"unknown": int(unknown.sum())} if unknown.any() else {}),
                      "combos": p.n_combos, "rows": int(len(p.df)), **_not_whole(p, complete)}}
    if by_run is not None:
        out["objectiveScales"] = by_run[1]
    if p.mc is not None and not p.mc.silent:
        check_cancelled()
        out["monteCarlo"] = mc_answer(p, rank, goal, score is not None and len(objs) >= 2)
    if p.counting is not None and p.rows is not None and p.raw is not None:
        judged_cols = [str(c) for c in _judged_columns(q)]
        away, by_round = filtered_rounds(p, q)           # (*Keep runs where* round == 3: computed on round 3, not on all with two cut out)
        cnt = replace(p.counting, not_counted=p.counting.not_counted | away) if by_round and away else p.counting
        said = counted.computed_on([counted.Part(p.raw, p.rows, cnt, judged_cols, p.trail or counted.Trail(p.raw), p.doubles, p.cut_args)],
                                   _goal_said(q), [c["label"] for c in conds])
        if fixed := (p.asked[1] if p.asked else q).get("cells"):
            said["computed_on"]["fixed"] = len(fixed)
        out = {**out, **said}
        never = _never_sent(p, q, results, g, maximize, score, rank, str((goal or {}).get("judge") or "worst"))
        out["warnings"] = said["warnings"] + ([never] if never else []) + _uncounted_better(p, q, out)
    elif q.get("sources_not_counted") and p.asked is not None:
        out = {**out, **said_of_tables(p, q, [c["label"] for c in conds])}
        out["warnings"] = _uncounted_better(p, q, out)
    from svcore.whole import no_star
    # the best, not only the first of the ranking: measured in every scenario, and nothing it was compared with is missing
    out["counts"]["star"] = first if first is not None and complete[first] and not no_star(out.get("warnings")) else None
    return out


def filtered_rounds(p: Prepared, q: Dict) -> Tuple[Set[int], bool]:
    """G6: (the rounds none of whose results pass *Keep runs where*, whether that condition reads nothing but `round` - then
    ticking a round is changing it)."""
    expr = str(q.get("rowFilter") or "").strip()
    if not expr or p.trail is None:
        return set(), False
    only = set(row_names(expr)) == {"round"}
    raw = p.trail.raw
    rn = counted.round_numbers(raw)
    at = rn >= 0 if only else (rn >= 0) & (counted.states(raw) == "done")          # (a run with no result passes no limit on one)
    cut = ~raw.index.isin(_row_filter(raw, expr).index) if only else (p.trail.why == "where").to_numpy()
    return {int(k) for k in np.unique(rn[at]) if cut[at & (rn == k)].all()}, only


def _plain(v: Any) -> Any:
    """30.0 as it is typed, 30: a limit is called the same by the page, the study file and the command line."""
    return int(v) if isinstance(v, float) and v.is_integer() and abs(v) < 1e15 else v


def _at(p: Prepared, h: str) -> np.ndarray:
    """Per set: the value of scenario column h it was measured at; several: "0, 5"."""
    t = pd.DataFrame({"s": p.set_id, "v": p.df[h]}).drop_duplicates()
    n = np.bincount(t["s"], minlength=p.n_sets)
    if n.max(initial=0) <= 1:
        return t.set_index("s")["v"].reindex(range(p.n_sets)).to_numpy()
    from svcore.sweep.conclude import exact
    said = t.assign(o=pd.factorize(t["v"], sort=True)[0]).sort_values(["s", "o"])
    return said["v"].map(lambda v: exact(_py(v))).groupby(said["s"]).agg(", ".join).reindex(range(p.n_sets)).to_numpy(dtype=object)


def said_of_tables(p: Prepared, q: Dict, limits: List[str], name: str = "") -> Dict:
    """What an answer on ready tables was computed on (counted.on_tables)."""
    trail = p.trail or counted.Trail(p.df)
    said = counted.on_tables(trail, source_of(trail.raw), [str(x) for x in q.get("sources_not_counted") or []],
                             [str(c) for c in _judged_columns(q)], _goal_said(q), limits, name, p.cut_args)
    if fixed := (p.asked[1] if p.asked else q).get("cells"):
        said["computed_on"]["fixed"] = len(fixed)
    return said


def _judged_columns(q: Dict) -> List[str]:
    goal = q.get("goal") or {}
    return [c for c in dict.fromkeys([goal.get("column"), *[o.get("column") for o in q.get("objectives") or []],
                                      *[c.get("column") for c in q.get("conditions") or []]]) if c]


def _goal_said(q: Dict) -> str:
    """The goal in the words the study's ranking says it (svcore/objective.py label)."""
    objs = q.get("objectives") or []
    if len(objs) >= 2:
        return " + ".join(f"{'min' if o.get('direction') == 'min' else 'max'} {o.get('column')} x{float(o.get('weight', 1) or 0):g}" for o in objs)
    g = q.get("goal") or {}
    return f"{'min' if g.get('direction') == 'min' else 'max'} {g['column']}" if g.get("column") else ""


def _goal_blank(p: Prepared, q: Dict) -> np.ndarray:
    """Per run: a column the goal reads has no value (rule A1: an empty goal in a finished run is a result, and fails)."""
    goal = q.get("goal") or {}
    objs = q.get("objectives") or []
    out = np.zeros(len(p.df), bool)
    for c in dict.fromkeys([goal.get("column"), *[o.get("column") for o in objs]]):
        if c in p.df.columns and c not in p.set_cols:
            v = ~np.isfinite(pd.to_numeric(p.df[c], errors="coerce").to_numpy(dtype=float))
            if q.get("options") or q.get("_branch"):      # SX3: an output only other branches have is not judged
                v &= ~off_branch(p, q, c)[p.set_id]
            out |= v
    return out


def _not_whole(p: Prepared, complete: np.ndarray) -> Dict[str, int]:
    """Of the sets that are not complete: `missing` - a scenario was never sent (*Run the missing scenarios*); `failed` - all
    were, and a run gave no result (*Run them again*). A set with both is missing."""
    lack = ~complete & (p.covered < p.n_combos)
    sent = p.covered if p.sent is None else p.sent
    if p.back is not None:
        lack &= ~counted.given_up(p.df, p.back, p.set_id, p.n_sets, p.counting)
    return {"missing": int((lack & (sent < p.n_combos)).sum()), "failed": int((lack & (sent >= p.n_combos)).sum())}


def _never_ran(p: Prepared) -> np.ndarray:
    """The sets none of whose runs was started and ended by itself (the round was stopped before them): nothing went wrong with them, and they were not
    tried. One whose program failed, or ended and wrote nothing, was - in whatever round."""
    if p.rows is None or p.back is None or p.back.all():
        return np.zeros(p.n_sets, bool)
    other = np.bincount(p.set_id, weights=(np.asarray(p.rows.none).astype(str) != "not_run").astype(float), minlength=p.n_sets)
    c, raw = p.counting, p.raw
    if c is not None and c.runs is not None and raw is not None and "run_id" in raw.columns and all(x in raw.columns for x in p.params) and (other == 0).any():
        ran = {str(x.run_id) for x in c.runs if x.ran and x.round not in c.skipped}
        mine = raw.loc[raw["run_id"].astype(str).isin(ran), p.params]
        if len(mine):
            k = counted._ids(pd.concat([p.df[p.params].iloc[p.first_row], mine.drop_duplicates()], ignore_index=True), p.params)
            other = np.where(np.isin(k[:p.n_sets], k[p.n_sets:]), 1.0, other)
    return other == 0


def tried_sets(d: Dict[str, Any]) -> np.ndarray:
    """The sets of an answer's data that were run, whatever came of it: what "N combinations tried" counts."""
    n = len(np.asarray(d["#covered"]))
    return np.asarray(d["#neverRan"], float) == 0 if "#neverRan" in d else np.ones(n, bool)


def not_known(p: Prepared, q: Dict, holds: np.ndarray, complete: np.ndarray) -> np.ndarray:
    """The sets that do not hold and of which nobody can say that they fail: a run gave no result, or not the value that was
    asked for, and no value that did come breaks a limit."""
    if (q.get("combine") or "and") == "or" or (p.mc is not None and not p.mc.silent):
        return ~holds & ~complete
    broken = np.zeros(p.n_sets, bool)
    for c in q.get("conditions") or []:
        x = breaks_one(p, c)
        broken |= complete & ~holds if x is None else x      # (a limit on a share, or on what is not of one run: judged whole only)
    return ~holds & ~broken


def _blank(p: Prepared, c: Dict) -> bool:
    """Some run has no number under this limit."""
    return c.get("column") in p.df.columns and not bool(np.isfinite(pd.to_numeric(p.df[c["column"]], errors="coerce").to_numpy(dtype=float)).all())


def breaks_one(p: Prepared, c: Dict) -> Optional[np.ndarray]:
    """The sets a run of which came back and breaks this limit, whatever else is missing; None: it is no limit of one run."""
    ok = _run_meets(p, c) if (c.get("mode") or "all") in ("all", "only") else None
    if ok is None:
        return None
    v = pd.to_numeric(p.df[c["column"]], errors="coerce").to_numpy(dtype=float)
    out = np.zeros(p.n_sets, bool)
    out[p.set_id[~ok & np.isfinite(v) & (p.back if p.back is not None else np.ones(len(p.df), bool))]] = True
    return out


def lacks_at(p: Prepared, q: Dict, i: int) -> List[Dict[str, Any]]:
    """The scenarios at which set i has no result, or not the values the goal and the limits read."""
    if not p.holds:
        return []
    rows = np.flatnonzero(p.set_id == i)
    ok = (p.back[rows] if p.back is not None else np.ones(len(rows), bool)) & ~_goal_blank(p, q)[rows]
    for c in _judged_columns(q):
        if c in p.df.columns:
            ok &= np.isfinite(pd.to_numeric(p.df[c].iloc[rows], errors="coerce").to_numpy(dtype=float))
    have = set(p.combo_id[rows[ok]].tolist())
    first = np.unique(p.combo_id, return_index=True)[1]
    return [{h: _py(p.df[h].iloc[int(first[k])]) for h in p.holds} for k in range(len(first)) if k not in have] + list(p.unseen)


def blank_sets(p: Prepared, q: Dict) -> np.ndarray:
    """The sets of which nothing is known but that a run came back without a value the goal or a limit reads: no finite value
    of theirs breaks a limit. They do not hold (rule A1); that they fail is not known."""
    out, broken = np.zeros(p.n_sets, bool), np.zeros(p.n_sets, bool)
    if (q.get("combine") or "and") == "or" or (p.mc is not None and not p.mc.silent):
        return out
    back = p.back if p.back is not None else np.ones(len(p.df), bool)
    blank = _goal_blank(p, q) & back
    for c in q.get("conditions") or []:
        ok = _run_meets(p, c) if (c.get("mode") or "all") in ("all", "only") else None
        if ok is not None:
            nan = ~np.isfinite(pd.to_numeric(p.df[c["column"]], errors="coerce").to_numpy(dtype=float))
            blank |= nan & ~ok & back & ~off_branch(p, q, c["column"])[p.set_id]
            broken[p.set_id[~ok & ~nan & back]] = True
    out[p.set_id[blank]] = True
    return out & ~broken


def _judgeable(p: Prepared, q: Dict, any_of: bool) -> np.ndarray:
    """Per set: every run of it gave a result, with a value for the goal, and no input of it is empty."""
    bad = _goal_blank(p, q)
    lost = np.zeros(len(p.df), bool) if p.back is None else ~p.back
    if p.mc is not None and not p.mc.silent:
        ok = ~bad
        if p.counting is not None and not any_of:        # as the study judges a sample: it meets every limit together
            for c in q.get("conditions") or []:
                r = _run_meets(p, c)
                if r is not None and (c.get("mode") or "all") in ("all", "only"):
                    ok &= r
        share = np.bincount(p.mc.cell, weights=ok.astype(float), minlength=p.mc.n_cells) / np.bincount(p.mc.cell, minlength=p.mc.n_cells)
        bad = (share < p.mc.chance - 1e-12)[p.mc.cell]
    out = np.bincount(p.set_id, weights=(bad | lost).astype(float), minlength=p.n_sets) == 0
    return out if p.lacking is None else out & ~p.lacking


def _run_meets(p: Prepared, c: Dict) -> Optional[np.ndarray]:
    """Per run: a condition on one of its columns met (one outside an `only` scope: met); None: a per-set column's."""
    col = c.get("column")
    if c.get("in") is not None or col in p.set_cols or col not in p.df.columns or c.get("op") not in _OPS:
        return None
    v = pd.to_numeric(p.df[col], errors="coerce").to_numpy(dtype=float)
    with np.errstate(invalid="ignore"):
        ok = _OPS[c["op"]](v, float(c["value"])) & np.isfinite(v)
    scope = hold_mask(p.df, c.get("where")) if c.get("mode") == "only" else None
    return ok if scope is None else ok | ~scope


def goals_of(a: Dict, i: int) -> List[Dict[str, Any]]:
    """Several goals: each one's number of set i; one: []."""
    cols = [m for m in a["columns"] if m["name"] == "#goal" or m["name"].startswith("#obj")]
    return [{"column": m["column"], "value": _py(a["data"][m["name"]][i])} for m in cols] if len(cols) > 1 else []


def _uncounted_better(p: Prepared, q: Dict, now: Dict) -> List[Dict]:
    """A4: each round (or table) the user took out of the calculation that would bring a better best, were it counted too."""
    out: List[Dict] = []
    objs = q.get("objectives") or []
    from svcore import objective as goals
    if p.asked is None or q.get("_also") or not (q.get("goal") or {}).get("column") or q.get("robust") \
            or (len(objs) >= 2 and not (q.get("scoreRuns") and all(goals.scale_of(o) for o in objs))):
        return out
    table, was = p.asked
    up = len(objs) >= 2 or q["goal"].get("direction", "max") != "min"
    name = "#score" if len(objs) >= 2 else "#goal"

    def best(d: Dict) -> Optional[int]:
        from svcore.sweep.conclude import first_whole
        return first_whole(d)
    b0 = best(now["data"])
    v0 = float(now["data"][name][b0]) if b0 is not None else None
    cnt, on = p.counting, now["computed_on"]
    out_of: List[Tuple[Any, Dict]] = [(k, {"round": k}) for k in sorted(cnt.not_counted & set(on["not_counted"]))] if cnt is not None else []
    out_of += [(x["id"], {"table": x["id"], "name": x["name"]}) for x in on.get("tables_not_counted", []) if x["why"] == "unticked"]
    for k, what in out_of:
        q2 = {**was, **{x: y for x, y in q.items() if x not in ("counting", "study", "sources_not_counted")}, "_also": True}
        if cnt is not None:
            q2["counting"] = replace(cnt, not_counted=cnt.not_counted - {k}, tables_not_counted=cnt.tables_not_counted - {k})
        else:
            q2["sources_not_counted"] = [x for x in q["sources_not_counted"] if str(x) != k]
        p2 = prepare(table, q2)
        a2 = answer(p2, q2) if p2.n_sets else None
        d = a2["data"] if a2 else {"#rank": np.zeros(0), "#complete": np.zeros(0)}
        b = best(d)
        if a2 is None or b is None:
            continue
        v = float(d[name][b])
        if v0 is None or (v - v0 if up else v0 - v) > 1e-12 * abs(v0):
            out.append({"code": "uncounted_better", **what, "values": {c: _py(d[c][b]) for c in p2.params}, "score": v, "best": v0, **({"goals": goals_of(a2, b)} if len(objs) >= 2 else {})})
    return out


def set_rows(p: Prepared, q: Dict, set_index: int) -> Dict:
    """One parameter set: every run of it (its must-hold-across values and outputs) and, per
    condition, which runs break it - the "why does it fail"."""
    if not 0 <= set_index < p.n_sets:
        raise QuestionError("No such combination.")
    m = p.set_id == set_index
    sub = p.df[m]
    params = {c: _py(p.df[c].iloc[p.first_row[set_index]]) for c in p.params}
    keep = p.holds + p.outputs
    runs = [[_py(v) for v in row] for row in sub[keep].itertuples(index=False, name=None)]
    why = []
    for i, c in enumerate(q.get("conditions") or []):
        if c.get("in") is not None:                        # a parameter among values: this set's value
            if not _condition_in(p, c.get("column"), c["in"])["ok"][set_index]:
                why.append({"condition": i, "column": c.get("column"), "broken": 1, "of": 1, "worst": params.get(c.get("column")), "where": None})
            continue
        col, op, limit = c.get("column"), c.get("op"), float(c.get("value"))
        if col in p.set_cols:
            v = p.set_cols[col][set_index]
            if not (np.isfinite(v) and _OPS[op](v, limit)):
                why.append({"condition": i, "column": col, "broken": 1, "of": 1, "worst": _py(v), "where": None})
            continue
        scope = hold_mask(sub, c.get("where")) if (c.get("mode") == "only") else None
        s = sub if scope is None else sub[scope]
        vals = pd.to_numeric(s[col], errors="coerce").to_numpy(dtype=float)
        with np.errstate(invalid="ignore"):
            bad = ~(_OPS[op](vals, limit) & np.isfinite(vals))
        if bad.any():
            # the run to show: the worst value among the breaking runs, or a run with no result
            cand = np.where(bad & np.isfinite(vals))[0]
            if len(cand):
                j = int(cand[np.argmin(vals[cand])] if op in _LOWER_IS_WORSE else cand[np.argmax(vals[cand])])
            else:
                j = int(np.argmax(bad))
            why.append({"condition": i, "column": col, "broken": int(bad.sum()), "of": int(len(vals)),
                        "worst": _py(vals[j]), "noResult": not np.isfinite(vals[j]),
                        "where": {h: _py(s[h].iloc[j]) for h in p.holds}})
    missing = p.n_combos - int((p.covered if p.sent is None else p.sent)[set_index])
    # sent, and no run of it gave a result: failed, not missing
    gone = sorted(set(p.combo_id[m].tolist()) - set(p.combo_id[m & p.back].tolist())) if p.back is not None else []
    failed_list = [{h: _py(p.df[h].iloc[int(np.flatnonzero(p.combo_id == cid)[0])]) for h in p.holds} for cid in gone[:50]]
    # SC: which combinations it misses (the first 50; the count is whole) - the set's "run the missing scenarios"
    missing_list: List[Dict[str, Any]] = []
    if missing and p.holds:
        ran = set(p.combo_id[m].tolist())
        firsts = np.unique(p.combo_id, return_index=True)[1]
        for cid, r in enumerate(firsts):
            if cid not in ran:
                missing_list.append({h: _py(p.df[h].iloc[r]) for h in p.holds})
        missing_list = (missing_list + [dict(x) for x in p.unseen])[:50]
    rec_cols = [c for c, r in (q.get("roles") or {}).items() if r == "recording" and c in sub.columns]
    per_run = [None if (x is None or x != x) else str(x) for x in sub[rec_cols[0]].tolist()] if rec_cols else []
    recordings = [x for x in per_run if x]
    return {"params": params, "columns": keep, "holds": p.holds, "runs": runs, "why": why, "missingCombos": missing,
            "missingList": missing_list, "failedCombos": len(gone), "failedList": failed_list, "rows": [int(x) for x in p.row_id[m]], "recordings": recordings, "recordingPerRun": per_run}


def run_rows(p: Prepared, holds_per_set: np.ndarray, max_rows: int = 200_000, seed: int = 0,
             keep: Optional[np.ndarray] = None, must_sets: Optional[List[int]] = None) -> Dict:
    """Every kept run up to max_rows (0: no cap) - the row's set and whether that set holds, for drawing a
    line per run. Above the cap a sample (svcore/sweep/select.sample_rows): of the runs the brush keeps
    (`keep`, a mask over the runs) when there is one, one run of every set first so no set is missing by
    chance, with a little background; the runs of `must_sets` (the open set) always. What a brush selects
    is never read from this sample (select.py)."""
    from svcore.sweep.select import sample_rows
    n = len(p.df)
    _, first = np.unique(p.set_id, return_index=True)          # one run of each set
    must = None
    if must_sets:
        ok = np.zeros(p.n_sets + 1, dtype=bool)
        ok[[s for s in must_sets if 0 <= s < p.n_sets]] = True
        must = np.flatnonzero(ok[p.set_id])[:5000]
    idx = sample_rows(n, max_rows, keep, first, must, seed)
    return {"index": idx, "set": p.set_id[idx], "holds": holds_per_set[p.set_id[idx]], "sampled": len(idx) < n, "total": n}


def _py(v):
    if isinstance(v, (np.floating, float)):
        return None if not np.isfinite(v) else float(v)
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.bool_):
        return bool(v)
    if v is pd.NA or v is None:
        return None
    return v
