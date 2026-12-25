"""SC (owner, 2026-12-17): how a proposed design point meets the scenarios - ONE place for every way a study proposes
runs (round 1's grid or pick, the next part of the envelope, near the best, genetic, my optimizer, by hand, the sets
sent from Suggested runs, run the missing scenarios).

A scenario is a condition the design must stand in (wind case, payload, failure, seed): a point is judged ACROSS
them (worst case, mean, the share that passes), so by default each proposed point runs in every scenario. The study's
`next.scenarios` says otherwise (absent: every scenario, as every study before it ran):

    mode    "all"     every scenario combination for each point (the default)
            "sample"  one combination per point - balanced over the points of a round, deterministic
            "chosen"  every combination of the chosen values (`chosen`: table -> column -> values kept)
    draws   a continuous scenario (no finite list: `start.ranges` table -> column -> [lo, hi], or a table's numeric
            scenario column with more than CONTINUOUS_LEVELS values) cannot be crossed: N joint draws per point, the
            SAME draws for every point and every round (common random numbers) so points stay comparable
    seed    the draws' and the sampling's seed (default 0)

A table's scenario space: the cross of the columns `start.scenarios` lists (as always) x the combinations of the
scenario columns it does not list, as the table's runs have them (what *near the best* always used) x the draws.
Local columns (role local: chosen per table) are crossed in full whatever the mode. Nothing here reads a run's
result; `sweeps_common.answer_table` judges what ran and says which scenarios a point misses.
"""
from __future__ import annotations

import itertools
import zlib
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from svcore import montecarlo
from svcore import study as studies

MODES = ("all", "sample", "chosen")
DEFAULT_DRAWS = 4
CONTINUOUS_LEVELS = 20           # a numeric scenario column of a table with more values than this is continuous
AFFORDABLE = 64                  # runs per point over which the panel suggests chosen or sampled scenarios


@dataclass
class Settings:
    mode: str = "all"
    chosen: Dict[str, Dict[str, List[Any]]] = field(default_factory=dict)
    draws: int = DEFAULT_DRAWS
    seed: int = 0
    mc: Optional[montecarlo.Settings] = None      # MC: the study's Monte Carlo (svcore/montecarlo.py) - None: off


def settings(s: studies.Study) -> Settings:
    """`next.scenarios` read leniently: anything unreadable is the default (every scenario)."""
    raw = s.next.extra.get("scenarios")
    mc = montecarlo.settings(s)
    if not isinstance(raw, dict):
        return Settings(mc=mc)
    mode = str(raw.get("mode")) if raw.get("mode") in MODES else "all"
    got = raw.get("chosen")
    src: Dict[str, Any] = got if isinstance(got, dict) else {}
    chosen = {str(t): {str(c): list(v) for c, v in cols.items() if isinstance(v, list)}
              for t, cols in src.items() if isinstance(cols, dict)}
    try:
        draws = max(1, int(raw.get("draws") or DEFAULT_DRAWS))
    except (TypeError, ValueError):
        draws = DEFAULT_DRAWS
    try:
        seed = int(raw.get("seed") or 0)
    except (TypeError, ValueError):
        seed = 0
    return Settings(mode, chosen, draws, seed, mc)


@dataclass
class TablePlan:
    """One table's scenario space (see the module's words)."""
    table: str
    levels: Dict[str, List[Any]] = field(default_factory=dict)          # each finite scenario column's values
    continuous: Dict[str, Tuple[float, float]] = field(default_factory=dict)
    combos: List[Dict[str, Any]] = field(default_factory=list)          # every scenario combination (finite x draws)
    local: List[Dict[str, Any]] = field(default_factory=list)           # every local combination ([{}]: none)
    draws: List[Dict[str, float]] = field(default_factory=list)

    def chosen(self, st: Settings) -> List[Dict[str, Any]]:
        """The combinations a point runs under "all" / "chosen" (chosen: only the values kept, per column named)."""
        if st.mode != "chosen":
            return self.combos
        keep = st.chosen.get(self.table, {})
        out = [c for c in self.combos if all(_key(c.get(col)) in {_key(v) for v in vals}
                                               for col, vals in keep.items() if col in self.levels)]
        return out or self.combos          # nothing chosen that exists: every scenario, never none

    def per_point(self, st: Settings) -> int:
        n = 1 if st.mode == "sample" and self.combos else len(self.chosen(st)) or 1
        return n * max(1, len(self.local)) * montecarlo.factor(st.mc)


def _key(v: Any) -> Any:
    if isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool):
        return round(float(v), 9)
    return str(v)


def _py(v: Any) -> Any:
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.floating):
        return float(v)
    return v


def ranges(s: studies.Study) -> Dict[str, Dict[str, Tuple[float, float]]]:
    """`start.ranges` (table -> continuous scenario column -> [lo, hi]); unreadable entries left out."""
    raw = s.start.extra.get("ranges") if s.start is not None else None
    out: Dict[str, Dict[str, Tuple[float, float]]] = {}
    for t, cols in (raw.items() if isinstance(raw, dict) else []):
        for c, r in (cols.items() if isinstance(cols, dict) else []):
            try:
                lo, hi = float(r[0]), float(r[1])
            except (TypeError, ValueError, IndexError, KeyError):
                continue
            out.setdefault(str(t), {})[str(c)] = (min(lo, hi), max(lo, hi))
    return out


def common_draws(table: str, cont: Dict[str, Tuple[float, float]], n: int, seed: int) -> List[Dict[str, float]]:
    """n joint draws over the continuous columns - a Latin hypercube, seeded by the study's seed, the table and the
    columns only: the same values for every point and every round."""
    if not cont or n < 1:
        return []
    cols = sorted(cont)
    rng = np.random.default_rng([abs(int(seed)), zlib.crc32((table + "\0" + "\0".join(cols)).encode("utf-8"))])
    out = np.zeros((n, len(cols)))
    for j in range(len(cols)):
        u = (rng.permutation(n) + rng.random(n)) / n
        lo, hi = cont[cols[j]]
        out[:, j] = lo + (hi - lo) * u
    return [{c: float(f"{x:.6g}") for c, x in zip(cols, row)} for row in out]


def _data(s: studies.Study, frames: Optional[Dict[str, pd.DataFrame]]) -> Dict[str, Any]:
    """Each table's data as the engine reads it, when it has runs (a study with none yet: {})."""
    from svcore.sweeps_common import StudyError, load_tables
    try:
        return {td.spec.id: td for td in load_tables(s, frames)}
    except StudyError:
        return {}


def plan(s: studies.Study, frames: Optional[Dict[str, pd.DataFrame]] = None, tds: Optional[Sequence[Any]] = None) -> Dict[str, TablePlan]:
    """Every table's scenario space (start.scenarios, start.ranges, then the table's own scenario columns)."""
    st = settings(s)
    start = s.start_plan() or studies.Start()
    rng = ranges(s)
    # the tables are read only when they can add a scenario the start does not list (a big table read for nothing
    # would slow every count of the pool)
    need = any(not start.scenarios.get(t.id) or any(r in ("scenario", "local") and c not in start.scenarios.get(t.id, {})
                                                    for c, r in t.roles.items()) for t in s.tables)
    data = {td.spec.id: td for td in tds} if tds is not None else (_data(s, frames) if need else {})
    out: Dict[str, TablePlan] = {}
    for t in s.tables:
        # CO-1: a column with no values yet is not a scenario to cross - it emptied the product, and with it every
        # other scenario of the round
        named = {c: v for c, v in (start.scenarios.get(t.id, {}) or {}).items() if v}
        scen = {c: list(v) for c, v in named.items() if t.roles.get(c) != "local"}
        local = {c: list(v) for c, v in named.items() if t.roles.get(c) == "local"}
        cont = {c: r for c, r in rng.get(t.id, {}).items() if c not in named}
        unnamed: List[str] = []
        td = data.get(t.id)
        sub = None
        if td is not None:
            sub = td.df
            for col, vals in td.spec.drop.items():                      # values left out are not proposed again
                if col in sub.columns:
                    sub = sub[~sub[col].isin(vals)]
            for c in td.scenarios:
                if c in scen or c in cont:
                    continue
                v = sub[c].dropna()
                num = pd.api.types.is_numeric_dtype(v)
                if num and v.nunique() > CONTINUOUS_LEVELS:
                    cont[c] = (float(v.min()), float(v.max()))
                else:
                    unnamed.append(c)
            for c in td.local:
                if c not in local:
                    local[c] = [_py(x) for x in sub[c].dropna().drop_duplicates().tolist()]
        tp = TablePlan(t.id)
        finite = [dict(zip(scen, combo)) for combo in itertools.product(*scen.values())] if scen else [{}]
        if unnamed and sub is not None:
            seen = sub[unnamed].drop_duplicates()
            found = [{c: _py(x) for c, x in zip(unnamed, row)} for row in seen.itertuples(index=False, name=None)]
            finite = [{**a, **b} for a in finite for b in found] if found else finite
        tp.levels = {**scen, **{c: [_py(x) for x in sub[c].dropna().drop_duplicates().tolist()] for c in unnamed}} if sub is not None \
            else dict(scen)
        tp.continuous = cont
        tp.draws = common_draws(t.id, cont, st.draws, st.seed)
        tp.combos = [{**a, **d} for a in finite for d in (tp.draws or [{}])] if (scen or unnamed or cont) else []
        tp.local = [dict(zip(local, c)) for c in itertools.product(*local.values())] if local else [{}]
        out[t.id] = tp
    return out


def runs_of(tp: TablePlan, st: Settings, points: int, round_no: int) -> List[List[Dict[str, Any]]]:
    """Per point (in order): the scenario + local values of each of its runs in this table - with Monte Carlo per run,
    each of them once per seed (the same seeds for every point: svcore/montecarlo.py)."""
    return [montecarlo.expand(runs, st.mc) for runs in _runs_of(tp, st, points, round_no)]


def _runs_of(tp: TablePlan, st: Settings, points: int, round_no: int) -> List[List[Dict[str, Any]]]:
    if not tp.combos:
        return [[dict(lc) for lc in tp.local] for _ in range(points)]
    if st.mode == "sample":
        # balanced: each combination as often as the others over the round's points, in a seeded order
        rng = np.random.default_rng([abs(int(st.seed)), int(round_no), zlib.crc32(tp.table.encode("utf-8"))])
        order: List[int] = []
        while len(order) < points:
            order += rng.permutation(len(tp.combos)).tolist()
        return [[{**tp.combos[order[i]], **lc} for lc in tp.local] for i in range(points)]
    combos = tp.chosen(st)
    return [[{**c, **lc} for c in combos for lc in tp.local] for _ in range(points)]


def per_point(s: studies.Study, plans: Optional[Dict[str, TablePlan]] = None) -> int:
    """Runs one proposed point costs over every table (the pool's `combos`: runs = points x this)."""
    st = settings(s)
    plans = plans if plans is not None else plan(s)
    return sum(tp.per_point(st) for tp in plans.values()) or 1


def describe(s: studies.Study, frames: Optional[Dict[str, pd.DataFrame]] = None) -> Dict[str, Any]:
    """The panel's Scenarios control (/api/sweeps/scenarios): the setting, each table's scenario columns (finite:
    their values and the chosen ones; continuous: the range and the common draws) and what one point costs."""
    st = settings(s)
    plans = plan(s, frames)
    tables = []
    for tid, tp in plans.items():
        keep = st.chosen.get(tid, {})
        cols = [{"name": c, "values": v, "chosen": keep.get(c, v) if st.mode == "chosen" else v, "continuous": None}
                for c, v in tp.levels.items()]
        cols += [{"name": c, "values": None, "chosen": None, "continuous": list(r)} for c, r in tp.continuous.items()]
        tables.append({"table": tid, "columns": cols, "cross": len(tp.combos), "chosen": len(tp.chosen(st)) if tp.combos else 0,
                       "local": len(tp.local) if tp.local != [{}] else 0, "per_point": tp.per_point(st),
                       "draws": tp.draws})
    total = sum(tp.per_point(st) for tp in plans.values()) or 1
    cross = sum(max(1, len(tp.combos)) * max(1, len(tp.local)) for tp in plans.values()) or 1
    return {"mode": st.mode, "draws": st.draws, "seed": st.seed, "chosen": st.chosen, "tables": tables,
            "monte_carlo": montecarlo.describe(st.mc),
            "has": any(tp.combos for tp in plans.values()), "continuous": any(tp.continuous for tp in plans.values()),
            "per_point": total, "cross": cross, "affordable": cross <= AFFORDABLE}


def set_mode(s: studies.Study, mode: str, chosen: Optional[Dict[str, Dict[str, List[Any]]]] = None,
             draws: Optional[int] = None) -> None:
    """The study's `next.scenarios` (the CLI's --scenarios; the panel edits the same keys)."""
    if mode not in MODES:
        raise ValueError(f"Scenarios '{mode}'? One of: {', '.join(MODES)}.")
    raw = s.next.extra.get("scenarios")
    cur: Dict[str, Any] = raw if isinstance(raw, dict) else {}
    new = {**cur, "mode": mode}
    if chosen is not None:
        new["chosen"] = chosen
    if draws is not None:
        new["draws"] = max(1, int(draws))
    s.next.extra["scenarios"] = new


def parse_chosen(items: Sequence[str], table: str) -> Dict[str, Dict[str, List[Any]]]:
    """CLI `--scenario-values wind=0,5` (repeatable) -> {table: {wind: [0, 5]}}; numbers read as numbers."""
    out: Dict[str, List[Any]] = {}
    for it in items:
        if "=" not in it:
            raise ValueError(f"'{it}': write COLUMN=VALUES, e.g. wind=0,5")
        c, vals = it.split("=", 1)
        out[c.strip()] = [_num(v.strip()) for v in vals.split(",") if v.strip()]
    return {table: out} if out else {}


def _num(v: str) -> Any:
    try:
        return float(v) if any(ch in v for ch in ".eE") else int(v)
    except ValueError:
        return v


# ------------------------------------------------------------------ what a point misses

def declared(s: studies.Study, t: studies.TableSpec, columns: Sequence[Any]) -> List[Dict[str, Any]]:
    """Rule V: every combination of the scenario values the study asks of a set in this table now - a value added after round 1
    is one of them before any run met it. Only the columns the table has; [] when a set is not asked to run them all (chosen,
    sampled or continuous scenarios), or nothing was run."""
    plan_ = s.start_plan()
    if not s.history or plan_ is None or settings(s).mode != "all" or ranges(s).get(t.id):
        return []
    have = set(map(str, columns))
    cols = {c: [_py(v) for v in vs if _key(v) not in {_key(x) for x in t.drop.get(c, [])}]
            for c, vs in (plan_.scenarios.get(t.id) or {}).items() if vs and t.roles.get(c) != "local" and c in have}
    n = 1
    for vs in cols.values():
        n *= len(vs)
    if not cols or not n or n > MOST_DECLARED:
        return []
    return [dict(zip(cols, x)) for x in itertools.product(*cols.values())]


MOST_DECLARED = 20_000


def unseen(asked: Sequence[Dict[str, Any]], met: pd.DataFrame) -> List[Dict[str, Any]]:
    """Those of the declared combinations that no row met (`met`: the scenario columns of the rows)."""
    if not asked:
        return []
    cols = list(asked[0])
    had = {tuple(_key(v) for v in r) for r in met[cols].drop_duplicates().itertuples(index=False, name=None)}
    return [x for x in asked if tuple(_key(x[c]) for c in cols) not in had]


def missing_runs(s: studies.Study, frames: Optional[Dict[str, pd.DataFrame]] = None,
                 only: Optional[Sequence[Dict[str, Any]]] = None) -> List[Tuple[str, Dict[str, Any]]]:
    """Run the missing scenarios: per table, for each set (and local choice) it ran, the scenario combinations other
    sets ran and it did not - (table, the run's values in the table's own names). only: just these sets
    ({shared parameter: value}); None: every set that misses one."""
    from svcore import counted
    from svcore.sweeps_common import load_tables
    out: List[Tuple[str, Dict[str, Any]]] = []
    tds = load_tables(s, frames)
    mc = montecarlo.settings(s)
    seed_col = mc.column if mc is not None and mc.per_run else None      # MC: a missing seed is a missing run too
    raw = {shared: col for t in s.tables for col, shared in t.rename.items()}      # a table's own name for a parameter
    want = None if only is None else {tuple(_key(o.get(c) if o.get(c) is not None else o.get(raw.get(c, c))) for c in tds[0].shared)
                                      for o in only}
    for td in tds:
        E, S, Lc = td.scenarios, td.shared, td.local
        sub = pd.concat([td.df, td.none], ignore_index=True, sort=False) if len(td.none) else td.df     # one that crashed was sent
        if seed_col is not None and mc is not None and seed_col in sub.columns:
            # only the study's own seeds are expected of every set (an adaptive round's extra seeds are the leaders')
            E = E + [seed_col]
            seeds: List[Tuple[Any, ...]] = [(x,) for x in mc.seeds]
        else:
            seeds = [()]
        if not E:
            continue
        for col, vals in td.spec.drop.items():
            if col in sub.columns:
                sub = sub[~sub[col].isin(vals)]
        scen = [c for c in E if c != seed_col]
        combos = [tuple(r) + x for r in (sub[scen].drop_duplicates().itertuples(index=False, name=None) if scen else [()])
                  for x in seeds]
        more = unseen(td.asked, sub) if set(scen) == set(td.asked[0] if td.asked else ()) else []
        combos += [tuple(x[c] for c in scen) + y for x in more for y in seeds]
        own = {c: o for o, c in td.spec.rename.items()}
        groups = sub.groupby(S + Lc, sort=False, dropna=False)
        no = sub["__state"].isna().to_numpy() if "__state" in sub.columns else np.ones(len(sub), bool)
        off = counted.given_up(sub, no, groups.ngroup().to_numpy(), groups.ngroups, td.counting)
        for i, (key, g) in enumerate(groups):
            if off[i]:                                # it never worked, and the user went on without it
                continue
            key = key if isinstance(key, tuple) else (key,)
            if want is not None and tuple(_key(v) for v in key[:len(S)]) not in want:
                continue
            have = {tuple(_key(v) for v in r) for r in g[E].itertuples(index=False, name=None)}
            for c in combos:
                if tuple(_key(v) for v in c) in have:
                    continue
                run = {own.get(n, n): _py(v) for n, v in zip(S + Lc, key)}
                run.update({own.get(n, n): _py(v) for n, v in zip(E, c)})
                out.append((td.spec.id, run))
    return out


def failed_runs(s: studies.Study, frames: Optional[Dict[str, pd.DataFrame]] = None,
                only: Optional[Sequence[Dict[str, Any]]] = None) -> List[Tuple[str, Dict[str, Any]]]:
    """The runs that were sent and gave no result, nor did their combination in the same scenario at another time: (table,
    the run's values in the table's own names) - each once. only: just these sets."""
    from svcore.sweeps_common import load_tables
    raw = {shared: col for t in s.tables for col, shared in t.rename.items()}
    out: Dict[Any, Tuple[str, Dict[str, Any]]] = {}
    for td in load_tables(s, frames):
        want = None if only is None else {tuple(_key(o.get(c) if o.get(c) is not None else o.get(raw.get(c, c))) for c in td.shared) for o in only}
        own = {c: o for o, c in td.spec.rename.items()}
        cols = [c for c in [*td.shared, *td.local, *td.scenarios, *td.mc] if c in td.none.columns]
        for row in td.none[cols].itertuples(index=False, name=None):
            if want is None or tuple(_key(v) for v in row[:len(td.shared)]) in want:
                run = {own.get(c, c): _py(v) for c, v in zip(cols, row) if v == v and v is not None}
                out.setdefault((td.spec.id, tuple(_key(v) for v in row)), (td.spec.id, run))
    return list(out.values())
