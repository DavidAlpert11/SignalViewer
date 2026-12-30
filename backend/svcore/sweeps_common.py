"""W14: one parameter set for many sweep tables (the owner's example: several drones that must fly with the
same gains). The study file (svcore/study.py) says what each column of each table is:

* shared (S)   - in every table after the name mapping; ONE value is chosen for all tables;
* scenario (E) - this table only; the choice must hold for every active value of it;
* local (L)    - this table only; each table picks its own best value for it;
* output (Y)   - a result of the run.

For every candidate value s of S (only values that were run - no interpolation, that is W15's job):

1. feasible in t  iff some local choice l makes EVERY active scenario run (s, l, e) exist and meet C_t
   (a missing run is a failure with the reason "not run");
2. score_t(s)     = the aggregation over scenarios (worst case, or the mean) of J_t, for the best l*_t(s);
3. feasible for all iff feasible in every table (a value absent from a table is "not run in table k");
4. ranking: one objective shared by every table -> minimise the worst table; different objectives -> the
   Pareto front over (score_1 ... score_N); weights apply to min-max normalised scores.

Vectorised: per table one group-by over (S, L) of the active rows - a pass mask, a scenario-combination id
and J - then per S the best L. The reference with plain loops lives in the tests (test_sweeps_common.py).
"""
from __future__ import annotations

import os
import difflib
import re
import time
from dataclasses import dataclass, field, replace
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from svcore import counted, how_far, ready_tables, study_files
from svcore import objective as goals
from svcore import study as studies
from svcore.sweep.columns import describe
from svcore import formula
from svcore.formula import FormulaError, margin_of, split_and, yes_or_no
from svcore.sweep.derived import DerivedError, row_formula
from svcore.sweep.io import read_any


NO_RESULTS = "No results yet: the table has no rows. Run a round, or read the results of the one that is written."


class StudyError(ValueError):
    """A study that cannot be answered as it is: the message says what to change."""


# ------------------------------------------------------------------ names: the mapping between tables

_GAIN = re.compile(r"^(?:k_?([pid])|([pid])_?gain|gain_?([pid])|([pid])_?coef)$")
_WORD = {"proportional": "p", "integral": "i", "derivative": "d"}


def normalise(name: str) -> str:
    """A column name reduced to what identifies it: lower case, no separators or units, PID gains as kp / ki / kd."""
    n = re.sub(r"\[.*?\]|\(.*?\)", "", name).strip().lower()
    for w, letter in _WORD.items():
        n = re.sub(rf"\b{w}\b", letter, n)
    n = re.sub(r"[\s\-\.]+", "_", n).strip("_")
    m = _GAIN.match(n)
    if m:
        return "k" + next(g for g in m.groups() if g)
    return n.replace("_", "")


def propose_mapping(columns: Dict[str, List[str]], threshold: float = 0.8) -> List[Dict[str, Any]]:
    """Pairs of similar names across tables -> one common name (the user confirms in the panel).

    The common name is the one most tables already use. First the same normalised name, then a similarity of
    the normalised names >= threshold. Returns [{table, column, name, score}] for every column renamed."""
    ids = list(columns)
    norm = {t: {c: normalise(c) for c in cols} for t, cols in columns.items()}
    # each normalised name -> the spellings used and in how many tables
    spell: Dict[str, Dict[str, int]] = {}
    for t in ids:
        for c, n in norm[t].items():
            spell.setdefault(n, {}).setdefault(c, 0)
            spell[n][c] += 1
    out: List[Dict[str, Any]] = []
    for t in ids:
        own = set(columns[t])
        for c in columns[t]:
            n = norm[t][c]
            cands: List[Tuple[float, str]] = []
            for n2, names in spell.items():
                score = 1.0 if n2 == n else difflib.SequenceMatcher(None, n, n2).ratio()
                if score < threshold:
                    continue
                for c2, k in names.items():
                    if c2 != c and c2 not in own:
                        cands.append((score + 0.01 * k, c2))
            if not cands:
                continue
            best_score, best = max(cands)
            # rename only towards the spelling more tables use (or the earlier table's, on a tie)
            mine = spell[n].get(c, 0)
            theirs = spell[normalise(best)].get(best, 0)
            if theirs > mine or (theirs == mine and _first_table(columns, best) < ids.index(t)):
                out.append({"table": t, "column": c, "name": best, "score": round(min(best_score, 1.0), 3)})
    return out


def _first_table(columns: Dict[str, List[str]], col: str) -> int:
    for i, cols in enumerate(columns.values()):
        if col in cols:
            return i
    return 1 << 30


# ------------------------------------------------------------------ reading the tables

@dataclass
class TableData:
    spec: studies.TableSpec
    files: List[str]
    df: pd.DataFrame                       # the files one after another, columns renamed to the common names
    roles: Dict[str, str]                  # common column name -> role (explicit, else guessed)
    shared: List[str] = field(default_factory=list)
    scenarios: List[str] = field(default_factory=list)
    local: List[str] = field(default_factory=list)
    mc: List[str] = field(default_factory=list)          # MC: the Monte Carlo seed column(s) (role mc_seed)
    mc_st: Optional[Any] = None                          # MC: how the samples are judged (montecarlo.Settings); None: off
    mc_count: Optional[int] = None                       # MC: the samples each set x scenario must have (the block's count)
    late: List[str] = field(default_factory=list)        # MS-1: inputs added after rounds were run (late_inputs)
    # SF-1 (svcore/counted.py): `df` holds the rows that count and have a result; beside it, what the study sent
    none: pd.DataFrame = field(default_factory=pd.DataFrame)     # the counted runs with no result, `__state` why
    at: Optional[np.ndarray] = None                      # each row of df in the files read one after another
    gone: List[str] = field(default_factory=list)        # inputs the runs were given and the study no longer names
    raw: pd.DataFrame = field(default_factory=pd.DataFrame)      # every row read, whatever it is
    rows: Optional[counted.Rows] = None
    counting: Optional[counted.Counting] = None          # None: a table that is not a study's rounds
    asked: List[Dict[str, Any]] = field(default_factory=list)            # rule V: the scenario combinations the study asks for now
    trail: Optional[counted.Trail] = None                # where each row of raw went
    doubles: Dict[str, Any] = field(default_factory=dict)            # rule O: the joined tables' double rows


def read_table_files(files: Sequence[str], each: Optional[Callable[[pd.DataFrame, str], pd.DataFrame]] = None) -> pd.DataFrame:
    parts = []
    for f in files:
        try:
            d = read_any(f)
            parts.append(each(d, f) if each is not None else d)
        except Exception as e:     # noqa: BLE001 - any reader error names the file
            raise StudyError(f"{f}: could not be read ({e}). Check the file, or take it out of the table's paths.") from None
    if not parts:
        return pd.DataFrame()
    return pd.concat(parts, ignore_index=True, sort=False) if len(parts) > 1 else parts[0].reset_index(drop=True)


def late_inputs(s: studies.Study, t: studies.TableSpec, names: Sequence[str]) -> List[str]:
    """MS-1: the inputs of the study that some earlier round's runs of this table were not given - added in the middle.
    Not a parameter of a design choice (SX3: off its branch it has no value by design)."""
    from svcore import branches
    from svcore.sweep.options import tree_columns
    tree = branches.tree(s)
    owned: set = set().union(*tree_columns(tree)) if tree is not None else set()
    own = {c: o for o, c in t.rename.items()}
    mine = [p for r in s.history for p in r.proposals if p.table == t.id]
    return [c for c in names if c not in owned and any(own.get(c, c) not in p.values for p in mine)]


def scenario_names(s: studies.Study, t: studies.TableSpec) -> List[str]:
    """The table's scenario columns as the study declares them, with the values to run."""
    start = s.start_plan()
    said = (start.scenarios.get(t.id) or {}) if start is not None else {}
    return [c for c, v in said.items() if v and t.roles.get(c) != "local"]


def table_fill(t: studies.TableSpec) -> Dict[str, Any]:
    """MS-1 `tables[].fill`: {column: value} - the value an input had in the runs made before it was a column (added in
    the middle of a study: "the earlier runs were made with Kf = 0")."""
    f = t.extra.get("fill")
    return {str(c): v for c, v in f.items() if v is not None and not isinstance(v, (dict, list))} if isinstance(f, dict) else {}


def table_only(t: studies.TableSpec) -> Dict[str, Any]:
    """MS-1 `tables[].only`: {column: value} - of the earlier runs, only those made with this value of an input that
    is no longer varied count (the others differ from them in nothing the study still names)."""
    f = t.extra.get("only")
    return {str(c): v for c, v in f.items() if v is not None and not isinstance(v, (dict, list))} if isinstance(f, dict) else {}


def same_value(col: pd.Series, v: Any) -> np.ndarray:
    """Rows of a column equal to a value as the study file says it (a number against numbers, else as text). Nothing (null: an input
    another design choice has) is the empty cells: a value of a combination like any other."""
    if v is None or isinstance(v, float) and v != v:
        return col.isna().to_numpy()
    if pd.api.types.is_numeric_dtype(col) and not isinstance(v, bool):
        try:
            return np.isclose(col.to_numpy(dtype=float), float(v), rtol=1e-9, atol=1e-12)
        except (TypeError, ValueError):
            return np.zeros(len(col), bool)
    codes, seen = pd.factorize(col)                    # (as everywhere: studies.same_cell - each different cell looked at once)
    want = studies.same_cell(v)
    hit = np.array([studies.same_cell(x) == want for x in seen] + [False], bool)          # (the last: an empty cell)
    return hit[codes]


def mid_study(df: pd.DataFrame, t: studies.TableSpec, s: studies.Study) -> pd.DataFrame:
    """MS-1: a table whose columns changed in the middle of a study, read as the study means it now.
    * a column under two names (renamed in the study while the files keep the program's name, and a later round
      wrote the new name too): one column, each row's value from whichever has it;
    * `only`: the earlier runs made with another value of an input no longer varied are left out;
    * `fill`: an input added later has, in the runs made before it, the value the study file says;
    * an input of the study the table has no column for, in a study with rounds: an empty column (its sets are
      judged "made before <input> existed", sweeps_common.answer_table) - not "the table has no column"."""
    if df.columns.duplicated().any():
        cols: Dict[str, pd.Series] = {}
        for i, c in enumerate(df.columns):
            v = df.iloc[:, i]
            cols[c] = cols[c].where(cols[c].notna(), v) if c in cols else v
        df = pd.DataFrame(cols)
    for c, v in table_only(t).items():
        if c in df.columns:
            df = df.loc[df[c].isna().to_numpy() | same_value(df[c], v)]
    fill = table_fill(t)
    for c, v in fill.items():
        df[c] = df[c].where(df[c].notna(), v) if c in df.columns else v
    for c in late_inputs(s, t, [*(p.name for p in s.shared), *scenario_names(s, t)]):
        if c not in df.columns:
            df[c] = np.nan
    return df


def guessed_roles(df: pd.DataFrame, seeds: bool = True) -> Dict[str, str]:
    """The Sweeps area's own guess (svcore/sweep/columns.py) in the study's words. seeds=False: as before Monte Carlo
    (a seed column is a scenario)."""
    out: Dict[str, str] = {}
    for c in describe(df, seeds):
        r = c["role"]
        out[c["name"]] = "output" if r == "output" else "mc_seed" if r == "mc_seed" else \
            ("scenario" if r in ("param", "hold") else "ignore")
    return out


def _with_round(df: pd.DataFrame, path: str) -> pd.DataFrame:
    """A round's file of before the `round` column: the round its folder says (as launcher.whole_table does)."""
    from svcore.launcher import round_of_path
    k = round_of_path(path) if "round" not in df.columns else None
    return df if k is None else df.assign(round=k)


def load_tables(s: studies.Study, frames: Optional[Dict[str, pd.DataFrame]] = None, also: Sequence[Any] = ()) -> List[TableData]:
    """Each table of the study, read (or taken from `frames`, by table id), renamed, its roles resolved, and only the
    rows that count (svcore/counted.py). also: rounds (and ready tables, by id) the user took out of the calculation, taken in all the same (is
    one of them better?)."""
    if not s.tables:
        raise StudyError("A study needs at least one table (one per system). Add a table.")
    out: List[TableData] = []
    from svcore import montecarlo
    from svcore.launcher import index_columns
    from svcore.whole import plans_runs
    mc = montecarlo.settings(s)
    numbers = set(index_columns(s)) - set(s.search.params)
    for t in s.tables:
        files = s.table_files(t) if frames is None or t.id not in frames else []
        df = frames[t.id] if frames is not None and t.id in frames else read_table_files(files, _with_round)
        if df.empty:
            gone = [x for x in study_files.missing(s) if x["table"] == t.id] if frames is None else []
            if gone:
                raise StudyError(study_files.not_found(gone))
            if s.history or s.start is not None:           # (a study that runs a program: where the file would be tells a person nothing)
                raise StudyError(NO_RESULTS)
            raise StudyError(f"Table '{t.name or t.id}' has no rows (paths: {', '.join(t.paths) or 'none'}).")
        df = mid_study(df.rename(columns=t.rename), t, s)
        if s.history:
            df = ready_tables.with_rows(s, t, df)            # L6: the user's own tables, older than round 1
        branch = getattr(s, "_branch", None)          # SX3: one branch's view of the study (svcore/branches.py)
        if branch:
            keep = np.ones(len(df), bool)
            for col, val in branch:
                if col in df.columns:
                    v = df[col]
                    txt = v.map(lambda x: str(int(x)) if isinstance(x, float) and x.is_integer() else str(x))
                    keep &= (txt == str(val)).to_numpy()
            df = df.loc[keep]
            if df.empty:
                raise StudyError(f"Table '{t.name or t.id}' has no runs of the branch "
                                 + " / ".join(f"{c}={v}" for c, v in branch) + " yet.")
        # SF-1: a study's rounds - only the rows of its runs, in the rounds that count
        cnt: Optional[counted.Counting] = None
        trail: Optional[counted.Trail] = None
        double: Dict[str, Any] = {}
        raw = df
        if s.history or counted.is_kept(df):
            cnt = counted.of_study(s, t)
            cnt.found = plans_runs(s)                  # (else its table is a ready one, whatever columns it has)
            cnt.not_counted -= set(also)
            cnt.tables_not_counted -= set(also)
            df = counted.of_runs(df, cnt)
            trail = counted.Trail(raw)
            trail.out("-", df)                               # (a round or a table not counted, a row of no run)
            df = counted.in_every_scenario_column(df, cnt)
            trail.out("before", df)
            df, double = counted.settle(df, cnt)
            trail.out("double", df)
            if df.empty:
                raise StudyError(f"Table '{t.name or t.id}' has no run to count: " + (
                    f"every round with runs is out of the calculation ({', '.join(map(str, sorted(cnt.skipped)))}) - "
                    "count one of them." if cnt.skipped else "none of its rows belongs to a run of the study."))
        # MC: a study with no Monte Carlo block and no column it calls the seed is judged as before Monte Carlo - its
        # seed column a scenario (a study saved before it keeps its ranking); the new guess is for a table opened alone
        said = {c: r for c, r in t.roles.items() if c in df.columns}
        seed = mc.column if mc is not None and mc.column in df.columns else \
            next((c for c, r in said.items() if r == "mc_seed"), None)
        roles = {**guessed_roles(df, seeds=mc is not None or seed is not None),
                 **{c: "ignore" for c in ("run_id", "round") if c in df.columns},   # the loop's own id, EV0f's round
                 **({c: "ignore" for c in _unsaid(s, df, cnt, t)} if cnt is not None else {}),
                 # what the goal and the limits read and no run was sent is a result, whatever the guess: a goal set after
                 # round 1 on a column nobody had named (`err`, guessed a scenario) left every set "not run"
                 **({c: "output" for c in judged_columns(t, df) if c not in {*cnt.sent, *said_inputs(s, t)}} if cnt is not None and cnt.sent else {}),
                 # SM-E12: the run's number the program writes back (`-per` -> a column `per`): as a scenario no set had
                 # all its runs, and *near the best* had nothing to propose
                 **{c: "ignore" for c in df.columns if str(c).strip().lower() in numbers},
                 **said}
        if seed is not None:                    # ONE seed: the study's own; another guessed one is the sample's number
            roles = {c: ("ignore" if r == "mc_seed" and c not in said else r) for c, r in roles.items()}
            roles[seed] = "mc_seed"
        out.append(TableData(t, files, df, roles, raw=raw, counting=cnt, trail=trail, doubles=double))
    shared = [p.name for p in s.shared] or (list(s.search.params) if len(out) == 1 else [])
    if not shared and len(out) == 1:       # one system (C1): what varies must be said - its scenarios are inputs too
        raise StudyError("Say which columns are the parameters (Set up - What varies): with one table every input "
                         "column could be a parameter or a scenario.")
    if not shared:                         # default: an input column in every table
        common = set.intersection(*[set(td.df.columns) for td in out])
        shared = [c for c in out[0].df.columns if c in common and all(td.roles.get(c) not in ("output", "ignore", "mc_seed") for td in out)]
    if not shared:
        raise StudyError("No shared parameter: no input column is in every table. Map the names (e.g. P_gain -> Kp) "
                         "or mark the shared columns.")
    for td in out:
        miss = [c for c in shared if c not in td.df.columns]
        if miss:
            raise StudyError(f"Table '{td.spec.name or td.spec.id}' has no column {', '.join(miss)}. Map its name "
                             f"to the shared one (its columns: {', '.join(map(str, td.df.columns[:12]))}).")
        for c in shared:
            td.roles[c] = "shared"
        td.shared = shared
        # a result that is a text in some runs (`jam` among numbers): a number, not known there - as Results judges it, and the next round goes on
        for c in td.df.columns:
            if td.roles.get(c) == "output" and not pd.api.types.is_numeric_dtype(td.df[c]):
                v = pd.to_numeric(td.df[c], errors="coerce")
                if v.notna().sum() * 2 >= td.df[c].notna().sum() > 0:
                    td.df = td.df.assign(**{c: v})
        td.late = [c for c in late_inputs(s, td.spec, [*shared, *scenario_names(s, td.spec)]) if c in td.df.columns]
        if td.counting is not None:            # a set with an empty input is no set, however it came to be empty
            td.late += [c for c in shared if c not in td.late and c not in _branch_columns(s) and td.df[c].isna().any()]
        td.scenarios = [c for c in td.df.columns if td.roles.get(c) == "scenario"]
        if td.counting is not None:
            from svcore.scenarios import declared
            td.asked = [x for x in declared(s, td.spec, td.scenarios) if len(x)]
        td.local = [c for c in td.df.columns if td.roles.get(c) == "local"]
        td.mc = [c for c in td.df.columns if td.roles.get(c) == "mc_seed" and c not in shared]
        # T3.1: a working assumption with a value it is judged at: its other values are left out of this ranking alone
        for c, v in studies.by_column(s, "assumed").items():
            if c in td.scenarios and same_value(td.df[c], v).any():
                others = pd.unique(td.df[c][~same_value(td.df[c], v)].dropna()).tolist()
                td.spec = replace(td.spec, drop={**td.spec.drop, c: list(dict.fromkeys([*td.spec.drop.get(c, []), *others]))})
                td.asked = [x for x in td.asked if c not in x or same_value(pd.Series([x[c]]), v)[0]]        # (left out here: not missing)
        # MC: the study's block, else a seed column alone (a table opened with one) is judged by the default
        td.mc_st = mc if mc is not None else (montecarlo.Settings(column=td.mc[0]) if td.mc else None)
        td.mc_count = mc.count if mc is not None else None      # a table judged alone: no count known, none missing
        _count(td)
    return out


def said_inputs(s: studies.Study, t: studies.TableSpec) -> set:
    """The table's inputs as the study names them (never the guess - a column taken out is guessed a scenario or an output)."""
    from svcore import montecarlo
    mc = montecarlo.settings(s)
    return set([p.name for p in s.shared] or s.search.params) \
        | {c for c, r in t.roles.items() if r in ("shared", "scenario", "local", "mc_seed")} \
        | set((s.start.scenarios if s.start else {}).get(t.id, {})) | set((s.demo.scenarios if s.demo else {}).get(t.id, {})) \
        | set(((s.start.extra.get("ranges") or {}) if s.start else {}).get(t.id, {})) \
        | ({mc.column} if mc is not None else set())


def _unsaid(s: studies.Study, df: pd.DataFrame, c: counted.Counting, t: studies.TableSpec) -> List[str]:
    """The columns of a study's rounds that no guess may make a scenario (rule A1, truth 8): the app's own, and - once
    runs were sent - what the program wrote by itself (`status` = ok / warn, guessed a scenario, left no set whole) and an
    input taken out since (A2: its runs are judged together by the worst). With no start declared, what was sent and
    not named came from the table the study began from: its guess stays."""
    own = counted.own_columns(list(df.columns))
    if not c.sent:
        return own
    sent = set(c.sent) & said_inputs(s, t) if s.start_plan() is not None else set(c.sent)
    known = {*sent, *t.roles, *judged_columns(t, df)}
    gone = [x for x in c.sent if x not in known]
    guess = guessed_roles(df)
    return own + [str(x) for x in df.columns if x not in known and (x in gone or guess.get(str(x)) != "output")]


def _branch_columns(s: studies.Study) -> set:
    """SX3: the parameters only some design choices have - empty off their branch by design."""
    from svcore import branches
    from svcore.sweep.options import tree_columns
    tree = branches.tree(s)
    return set().union(*tree_columns(tree)) if tree is not None else set()


def judged_columns(t: studies.TableSpec, df: pd.DataFrame) -> List[str]:
    """The columns the goal and the limits of a table read."""
    return list(dict.fromkeys(c for e in [t.objective.expr, *t.constraints] if e for c in columns_in(e, df)))


def _count(td: TableData) -> None:
    """The rows that count (svcore/counted.py): `df` those with a result, `none` the runs without one, each row's place
    in the files kept in `at`."""
    c = td.counting
    if c is not None:
        seed = td.mc[0] if td.mc else None
        sets = [*td.shared, *td.local]
        td.rows = counted.counted_rows(td.df, sets, td.scenarios, seed, c)
        if td.trail is not None:                             # in the order Results read them (evaluate.prepare): the same counts everywhere
            left = np.zeros(len(td.df), bool)
            for x, vals in td.spec.drop.items():             # (scenario values the study leaves out)
                left |= td.df[x].isin(vals).to_numpy() if x in td.df.columns else False
            td.trail.out("values", td.df.loc[~left])
            counted.newest(td.trail, td.rows.df)
        lost = td.rows.none != ""
        td.gone = [x for x in c.sent if x in td.df.columns and x not in sets and x not in td.scenarios and x not in td.mc]
        td.none = td.rows.df.loc[lost].assign(__state=td.rows.none[lost]).reset_index(drop=True)
        td.df = td.rows.df.loc[~lost]
    td.at = td.df.index.to_numpy()
    td.df = td.df.reset_index(drop=True)


# ------------------------------------------------------------------ expressions: pass masks and margins

def _parts(expr: str) -> List[str]:
    """A constraint split at its top-level `and` (each part reported on its own when it fails) - parsed and checked by
    the one whitelist (svcore/formula.py)."""
    try:
        return split_and(expr)
    except FormulaError as e:
        raise StudyError(f"Constraint '{expr}': {e}.") from None


_margin_expr = margin_of


def _eval(df: pd.DataFrame, expr: str, what: str) -> np.ndarray:
    try:
        return row_formula(df, expr)
    except DerivedError as e:
        raise StudyError(f"{what} '{expr}': {e}") from None


@dataclass
class _Checked:
    ok: np.ndarray            # the row meets every constraint
    first: np.ndarray         # index of the first broken part (-1 none)
    by: np.ndarray            # by how much that part is broken (nan unknown)
    parts: List[str]
    empty: np.ndarray         # the first broken part is broken because a value it reads is empty (MS-1)
    margins: np.ndarray       # rows x parts: by how much each is broken (+) or met (-); a part with no "how much" (or, ==): 1 / -1; nan unknown


def check(df: pd.DataFrame, constraints: Sequence[str], far: bool = False) -> _Checked:
    """far: `margins` too (what the choice of the next runs goes by)."""
    parts = [p for c in constraints for p in _parts(c)]
    n = len(df)
    ok = np.ones(n, bool)
    first = np.full(n, -1)
    by = np.full(n, np.nan)
    empty = np.zeros(n, bool)
    margins = np.full((n, len(parts)), np.nan)
    for k, p in enumerate(parts):
        v = np.asarray(_eval(df, p, "Constraint"), dtype=float)
        # MS-1: an empty value does not meet a limit (NaN != 0 is true: a run with no `noise` passed `noise < 1`) -
        # the same answer as the table's own Results (sweep/evaluate.py: "an empty output fails")
        holds = np.isfinite(v) & (v != 0)
        broken = ~holds & ok
        first[broken] = k
        empty[broken & np.isnan(v)] = True
        m = _margin_expr(p)
        if m is not None and broken.any():
            by[broken] = _eval(df.loc[broken], m, "Constraint")
        if far:
            d = formula.margins(p, lambda x: np.broadcast_to(np.asarray(_eval(df, x, "Constraint"), float), (n,)))
            d = np.where(holds, -1.0, 1.0) if d is None else d
            d = np.where(np.isnan(d), np.where(holds, -1.0, 1.0) * how_far.spread(d), d)
            tiny = 1e-9 * how_far.spread(d)                     # exactly at a limit that must be passed (`errors < 1`, 1 error): broken, by next to nothing
            margins[:, k] = np.where(np.isfinite(v), np.where(holds, np.minimum(d, 0.0), np.maximum(d, tiny)), np.nan)
        ok &= holds
    return _Checked(ok, first, by, parts, empty, margins)


NO_GOAL = -2                  # _Checked.first of a run that meets the limits and has no value for the goal
NO_INPUT = -3                 # ... of a run that has no value for an input of the study (made before it was added)
NO_RESULT = -4                # ... of a run that gave no result (failed, or never ran)


def columns_in(expr: str, df: pd.DataFrame) -> List[str]:
    """The table's columns an expression names (for a reason: "no value for noise")."""
    try:
        names = formula.row_names(expr)
    except FormulaError:
        return []
    return [c for c in dict.fromkeys(names) if c in df.columns]


def input_limits(s: studies.Study, names: Optional[Sequence[str]] = None) -> List[str]:
    """The limits that read the shared inputs alone (`azimuth >= 80`): a set that breaks one cannot hold whatever its run
    gives, so no engine sends it - with the study's own conditions on the inputs (`search.constraints`)."""
    have = set(names if names is not None else [p.name for p in s.shared] or list(s.search.params))
    out: Dict[str, None] = {}
    for t in s.tables:
        for c in t.constraints:
            for part in _parts(c):
                try:
                    used = set(formula.row_names(part))
                except FormulaError:
                    continue
                if used and used <= have:
                    out[part] = None
    return [x for x in out if x not in s.search.constraints]


def no_value(expr: str, df: pd.DataFrame, row: Any) -> str:
    """Which of an expression's columns are empty in one run (label `row`): "noise", else the expression itself."""
    lack = [c for c in columns_in(expr, df) if pd.isna(df.at[row, c])]
    return ", ".join(lack) or formula.readable(expr)


# ------------------------------------------------------------------ the answer per table

def _key(df: pd.DataFrame, cols: Sequence[str], tol: Dict[str, float]) -> pd.DataFrame:
    """The values of `cols`, snapped to their matching tolerance (exact when 0)."""
    out = pd.DataFrame(index=df.index)
    for c in cols:
        v = df[c]
        t = tol.get(c, 0.0)
        if t and pd.api.types.is_numeric_dtype(v):
            v = (v / t).round() * t
        out[c] = v
    return out


@dataclass
class TableAnswer:
    """Per value of S in this table: status, score, the best local choice, the deciding scenario, the failure."""
    by_s: Dict[tuple, Dict[str, Any]]
    limits: List[str] = field(default_factory=list)          # each limit as it is read
    scales: List[float] = field(default_factory=list)        # what "far" is counted in, per limit (svcore/how_far.py)
    flags: List[bool] = field(default_factory=list)          # it says only yes or no


def answer_table(td: TableData, tol: Dict[str, float], partial_ok: bool = False, alone: bool = True, detail: bool = False,
                 by_front: bool = False) -> TableAnswer:
    """partial_ok (SC: the study chose or sampled its scenarios - `next.scenarios`): a set that did not run every
    scenario is judged over the ones it ran (said: covered of combos, the missing listed); otherwise it cannot hold
    ("not run"), as always.
    alone: one ready table is judged where each set was measured, as Results judges it (whole.judged_on); of several systems
    each must have run a set in all its scenarios - one that did not is not run there.
    by_front: the whole front of its goals is looked for - each of them by itself as well."""
    spec = td.spec
    # the runs with no result after the others: their set does not hold
    df = pd.concat([td.df, td.none], ignore_index=True, sort=False) if len(td.none) else td.df
    # the active rows: dropped scenario values left out
    active = np.ones(len(df), bool)
    for col, vals in spec.drop.items():
        if col in df.columns:
            active &= ~df[col].isin(vals).to_numpy()
    sub = df.loc[active]
    if sub.empty:
        raise StudyError(f"Table '{spec.name or spec.id}': every scenario value is left out.")
    none = sub["__state"].notna().to_numpy() if "__state" in sub.columns else np.zeros(len(sub), bool)
    chk = check(sub, spec.constraints, detail)
    objective = goals.filled(spec.objective, sub, chk.ok, lambda d, e: _eval(d, e, "Objective"))    # SM-E17: the weights' scales
    obj = objective.expr.strip()
    several = goals.terms(objective) if by_front else []        # the front: each goal by itself too
    if not obj and not spec.constraints:
        raise StudyError(f"Table '{spec.name or spec.id}' has no goal yet. In Columns and goal, choose what to minimise or "
                         "maximise, or give a limit (at most / at least) the runs must meet.")
    sign = 1.0 if objective.sense == "min" else -1.0
    # the owner (2026-12-14): a goal of limits only ("find the sets that hold") is a goal - every set that holds
    # scores the same; the sets that fail are ordered by how many of their runs fail, as always
    j = sign * _eval(sub, obj, "Objective") if obj else np.zeros(len(sub))   # always minimised from here on
    # MS-1: a run with no value for the goal cannot be ranked - it does not hold (it was "feasible" with a score of
    # NaN, above real values), and says why
    blank = chk.ok & np.isnan(np.asarray(j, dtype=float))
    chk = _Checked(chk.ok & ~blank, np.where(blank, NO_GOAL, chk.first), chk.by, chk.parts, chk.empty | blank, chk.margins)
    S, L, E = td.shared, td.local, td.scenarios
    # MS-1: a run with no value for an input of the study (made before the input was added, no `fill` given) is not
    # a set of it: kept, never the best - "Kf = null" was shown as the best set
    early = sub[td.late].isna().any(axis=1).to_numpy() if td.late else np.zeros(len(sub), bool)
    if early.any():
        chk = _Checked(chk.ok & ~early, np.where(early, NO_INPUT, chk.first), chk.by, chk.parts, chk.empty | early, chk.margins)
    if none.any():
        chk = _Checked(chk.ok & ~none, np.where(none, NO_RESULT, chk.first), np.where(none, np.nan, chk.by), chk.parts, chk.empty & ~none,
                       np.where(none[:, None], np.nan, chk.margins))
    keys = _key(sub, S, tol)
    scen = sub[E] if E else pd.DataFrame(index=sub.index)
    # every active scenario combination of the table
    if E:
        combos = scen.drop_duplicates().reset_index(drop=True)
        cid = pd.MultiIndex.from_frame(scen).map({tuple(r): i for i, r in enumerate(combos.itertuples(index=False, name=None))}) \
            if len(E) > 1 else scen[E[0]].map({v: i for i, v in enumerate(combos[E[0]])})
        cid = np.asarray(cid, dtype=int)
    else:
        combos = pd.DataFrame(index=[0])
        cid = np.zeros(len(sub), int)
    more = []
    if td.asked and E and not partial_ok:                # rule V: a scenario value nobody was sent yet is asked of every set
        from svcore.scenarios import unseen
        more = unseen(td.asked, sub)
        combos = pd.concat([combos, pd.DataFrame(more).reindex(columns=E)], ignore_index=True) if more else combos
    n_combo = len(combos)
    frame = keys.reset_index(drop=True)
    for c in L:
        frame["__L_" + c] = sub[c].to_numpy()
    frame["__cid"] = cid
    frame["__ok"] = chk.ok
    frame["__j"] = np.where(chk.ok, j, np.nan)
    place = np.flatnonzero(active)
    frame["__row"] = np.concatenate([td.at, np.full(len(td.none), -1)])[place] if td.at is not None else place
    frame["__none"] = none
    frame["__round"] = counted.round_numbers(sub)
    frame["__first"] = chk.first
    frame["__by"] = chk.by
    frame["__empty"] = chk.empty
    frame["__label"] = sub.index.to_numpy()
    margins = {f"__m{i}": chk.margins[:, i] for i in range(len(chk.parts))}
    each = {f"__t{i}": np.where(none, np.nan, (-1.0 if x.get("direction") == "max" else 1.0) * _eval(sub, str(x.get("expr") or formula.ref(str(x["column"]))), "Objective"))
            for i, x in enumerate(several)}
    frame = pd.concat([frame, pd.DataFrame({**margins, "__goal": np.where(none, np.nan, np.asarray(j, float)), **each})], axis=1)     # (of the runs that break a limit too)
    lcols = ["__L_" + c for c in L]
    gcols = list(S) + lcols
    mc = td.mc_st
    full: Optional[pd.DataFrame] = None
    if mc is not None:
        # MC: a set's samples in one scenario judged first (svcore/montecarlo.py) - the statistic of the objective, the
        # share of samples that meet the conditions against the chance - then across the scenarios as always
        frame["__jraw"] = j
        seed = td.mc[0] if td.mc else None
        frame["__seed"] = sub[seed].to_numpy() if seed else \
            frame.groupby(gcols + ["__cid"], sort=False, dropna=False).cumcount().to_numpy() + 1   # inside: the rows' order
        from svcore import montecarlo
        frame["__gone"] = sub.groupby(td.gone, sort=False, dropna=False).ngroup().to_numpy() if td.gone else 0
        frame, full = montecarlo.frame_samples(frame, gcols + ["__gone"], "__seed", mc.statistic, mc.chance, td.counting is not None)
        every = full
        if td.gone:
            frame = _worst_of(frame, gcols + ["__cid"])
    else:
        # A2: several rows of one run, or runs that differ only in an input removed since: judged by the worst of them
        every = frame
        frame = _worst_of(frame, gcols + ["__cid"])
    every["__s"] = every.groupby(list(S), sort=False, dropna=False).ngroup()       # (both in the same order: the first rows')
    frame["__s"] = frame.groupby(list(S), sort=False, dropna=False).ngroup()
    frame["__g"] = frame.groupby(gcols, sort=False, dropna=False).ngroup()
    if full is not None:                        # MC: each sample's group, as the reduced frame numbers them
        full["__g"] = full.groupby(gcols, sort=False, dropna=False).ngroup()
    n_g = int(frame["__g"].max()) + 1
    if full is None and every is not frame:
        every["__g"] = every.groupby(gcols, sort=False, dropna=False).ngroup()
    away = _away(every, len(chk.parts), n_g, mc.chance if mc is not None else None, spec.aggregate, 0 if partial_ok else n_combo,
                 mc.statistic if mc is not None else "mean", len(several)) if detail or several else None
    g_s = frame.groupby("__g")["__s"].first().to_numpy()
    n = np.bincount(frame["__g"], minlength=n_g)                                  # scenarios run
    n_ok = np.bincount(frame["__g"], weights=frame["__ok"].astype(float), minlength=n_g)
    # MC: a scenario with fewer samples back than the study's count is not run whole - missing, as a scenario not run
    # (its statistic over the samples there is still worked out and said)
    whole = (frame["__n"].to_numpy() >= td.mc_count) if full is not None and td.mc_count else np.ones(len(frame), bool)
    whole = whole & ~frame["__none"].to_numpy(dtype=bool)
    n_full = np.bincount(frame["__g"], weights=whole.astype(float), minlength=n_g).astype(int)
    from svcore import whole as rule
    feasible = (n_ok == n) & np.asarray(rule.judged_on(n if partial_ok else n_full, n_combo, alone and mc is None, partial_ok))
    if spec.aggregate == "mean":
        score = np.bincount(frame["__g"], weights=np.nan_to_num(frame["__j"].to_numpy()), minlength=n_g) / np.maximum(n, 1)
    elif spec.aggregate in ("median", "p90", "best"):                            # SX5: as Results judges the goal
        okr = frame[frame["__ok"]]
        gj = okr.groupby("__g")["__j"]
        st = gj.median() if spec.aggregate == "median" else gj.quantile(0.9) if spec.aggregate == "p90" else gj.min()
        score = np.full(n_g, -np.inf)
        score[st.index.to_numpy(dtype=int)] = st.to_numpy(dtype=float)
    else:                                                                         # the worst case (J minimised)
        score = np.full(n_g, -np.inf)
        np.maximum.at(score, frame["__g"].to_numpy(), np.where(frame["__ok"], frame["__j"], -np.inf))
    rank_g = np.where(feasible, score, np.inf)
    # the deciding scenario per (S, L): the one with the worst J
    okf = frame[frame["__ok"]]
    worst_cid = np.full(n_g, -1)
    if len(okf):
        w = okf.sort_values("__j", ascending=False, kind="stable").drop_duplicates("__g")
        worst_cid[w["__g"].to_numpy()] = w["__cid"].to_numpy()
    # per S: the best local choice (lowest score among feasible), else the one that came closest
    n_bad = (n_combo - n_full) + (n - n_ok)
    groups = pd.DataFrame({"g": np.arange(n_g), "s": g_s, "r": rank_g, "bad": n_bad})
    best_g = groups.sort_values(["s", "r", "bad", "g"], kind="stable").drop_duplicates("s").set_index("s")["g"]
    d_all = away.total if away is not None else np.zeros(n_g)                       # a set's own choice of locals: the one nearest to the limits
    near_g = groups.assign(d=np.where(np.isnan(d_all), np.inf, d_all)).sort_values(["s", "r", "d", "bad", "g"], kind="stable").drop_duplicates("s").set_index("s")["g"]
    first_bad = frame[~frame["__ok"]].sort_values(["__g", "__cid"], kind="stable").drop_duplicates("__g").set_index("__g")
    present = np.zeros((n_g, n_combo), bool)
    present[frame["__g"].to_numpy()[whole], frame["__cid"].to_numpy()[whole]] = True
    # what was sent, with a result or not: a crash is `failed`, a scenario nobody sent is `missing`
    asked = np.zeros((int(every["__s"].max()) + 1, n_combo), int)
    np.add.at(asked, (every["__s"].to_numpy(), every["__cid"].to_numpy()), 1)
    sent = asked >= (td.mc_count if full is not None and td.mc_count else 1)
    runs_of = every[~every["__none"].to_numpy(dtype=bool)].groupby("__s")["__row"].agg(lambda x: sorted(int(v) for v in x))
    firsts = frame.drop_duplicates("__s").set_index("__s")
    gfirst = frame.drop_duplicates("__g").set_index("__g")
    if full is not None:                        # MC: each group's samples, found once (not per set)
        mc_rows = {int(k): v for k, v in full.groupby("__g", sort=False).indices.items()}
        mc_fewest = np.full(n_g, 0)
        fw = frame.groupby("__g")["__n"].min()
        mc_fewest[fw.index.to_numpy(dtype=int)] = fw.to_numpy(dtype=int)
        mc_cid, mc_seed, mc_j = full["__cid"].to_numpy(), full["__seed"].to_numpy(), full["__jraw"].to_numpy(dtype=float)
    # one that never worked, and that the user went on without, is not asked for at the other scenarios
    off = counted.given_up(every.rename(columns={"__round": "round"}), ~every["__none"].to_numpy(dtype=bool), every["__s"].to_numpy(), len(asked), td.counting)
    by_s: Dict[tuple, Dict[str, Any]] = {}
    combo_rows = [{c: _py(v) for c, v in zip(E, r)} for r in combos[E].itertuples(index=False, name=None)] if E else [None]
    for sid, bg in best_g.items():
        f0 = firsts.loc[sid]
        skey = tuple(f0[c] for c in S)
        bg = int(bg)
        runs = runs_of.loc[sid] if sid in runs_of.index else []
        cover = {"covered": int(n_full[bg]), "combos": int(n_combo),
                 "missing": [combo_rows[i] for i in np.flatnonzero(~present[bg] & ~sent[int(sid)])[:MISSING_LISTED]] if E and n_full[bg] < n_combo else [],
                 "failed_in": [combo_rows[i] for i in np.flatnonzero(~present[bg] & sent[int(sid)])[:MISSING_LISTED]] if E and n_full[bg] < n_combo else []}
        never = np.flatnonzero(asked[int(sid)] == 0) if E and not off[int(sid)] else np.zeros(0, int)
        if len(never):                          # rule V: judged so far on the scenarios it was sent in
            cover["never"] = [combo_rows[i] for i in never[:MISSING_LISTED]]
            if n[bg] and n_ok[bg] == n[bg] and np.isfinite(score[bg]):
                cover["so_far"] = float(sign * score[bg])
        if full is not None:                    # MC: the fewest samples in a scenario of it, and its samples kept
            mine = mc_rows.get(bg, np.zeros(0, np.int64))
            cover["samples"] = int(mc_fewest[bg])
            cover["_samples"] = (mc_cid[mine], mc_seed[mine], mc_j[mine])
            if not feasible[bg] and n_ok[bg] == n[bg] and np.isfinite(score[bg]):
                cover["so_far"] = float(sign * score[bg])     # every sample back holds: its goal so far, not ranked
        if feasible[bg]:
            lrow = gfirst.loc[bg] if L else None
            by_s[skey] = {"status": "pass", "score": float(sign * score[bg]),
                          "local": {c: _py(lrow["__L_" + c]) for c in L} if L and lrow is not None else None,
                          "worst": combo_rows[worst_cid[bg]] if E and agg_is_worst(spec) and worst_cid[bg] >= 0 else None,
                          "failed": None, "runs": runs, "_rank": float(score[bg]), **cover}
        else:
            if bg in first_bad.index:
                r = first_bad.loc[bg]
                k = int(r["__first"])
                failed = {"scenario": combo_rows[int(r["__cid"])], "constraint": formula.readable(chk.parts[k]) if 0 <= k < len(chk.parts) else "",
                          "by": None if not np.isfinite(r["__by"]) else round(float(r["__by"]), 6)}
                if k == NO_RESULT:                          # A1: no result in any round that counts
                    why = str(sub.at[r["__label"], "__state"])
                    failed = {**failed, "constraint": "failed" if why == "failed" else "not run", "by": None, "code": why}
                elif k == NO_INPUT:                           # MS-1: the reason in words, and what is empty for the page
                    what = ", ".join(c for c in td.late if pd.isna(sub.at[r["__label"], c]))
                    failed = {**failed, "constraint": f"made before {what} existed", "by": None, "before": what, "code": "no_input"}
                elif bool(r.get("__empty", False)):
                    what = no_value(obj if k == NO_GOAL else str(failed["constraint"]), sub, r["__label"])
                    failed = {**failed, "constraint": f"no value for {what}", "by": None, "no_value": what,
                              "goal": k == NO_GOAL, "code": "no_value"}
            else:
                miss = int(np.flatnonzero(~present[bg])[0])
                failed = {"scenario": combo_rows[miss], "constraint": "not run", "by": None, "code": "not_run"}
            by_s[skey] = {"status": "fail", "score": None, "local": None, "worst": None, "failed": failed, "runs": runs, "_rank": np.inf,
                          **cover}
        if away is None:
            continue
        ng = int(near_g.loc[sid])
        by_s[skey]["_limits"] = {"margin": away.margin[ng], "goal": float(away.goal[ng]), "goals": away.goals[ng].tolist(), "failed": bool(away.lost[ng]), "total": float(away.total[ng]),
                                 "round": int(away.round[ng]), "at": [combo_rows[c] if E and c >= 0 else None for c in away.at[ng]]}
    return TableAnswer(by_s, [formula.readable(p) for p in chk.parts], [float(x) for x in away.scale] if away is not None else [],
                       [yes_or_no(p) for p in chk.parts] if away is not None else [])


@dataclass
class _Away:
    """Per set (with its locals): each limit's margin at its worst scenario, and where that is; the goal, also of a set that breaks a limit."""
    margin: np.ndarray
    at: np.ndarray
    goal: np.ndarray
    goals: np.ndarray                   # each goal by itself, where the whole front is looked for (smaller is better); else no column
    lost: np.ndarray                    # one of its runs gave no result
    round: np.ndarray                   # the first round it was run in
    scale: np.ndarray
    total: np.ndarray                   # all the limits together; nan: not known - a run failed, or a scenario was not run


def _away(every: pd.DataFrame, parts: int, n_g: int, chance: Optional[float], aggregate: str, combos: int = 0,
          statistic: str = "mean", several: int = 0) -> _Away:
    """every: a row per run (its set `__g`, scenario `__cid`, margins `__m0`..., `__goal`). chance: Monte Carlo - the margin
    that so many of the samples keep. combos: the scenarios each must have run (0: those it ran are enough).
    statistic: how the samples' goal is judged - as the ranking does, else the search looked for another best than the one it is shown."""
    cols = [f"__m{i}" for i in range(parts)]
    g = every["__g"].to_numpy()
    aims = ["__goal", *(f"__t{i}" for i in range(several))]
    part = every[["__g", "__cid", *aims, *cols]]
    if chance is not None:
        by = part.groupby(["__g", "__cid"], sort=False)
        stat = by[aims]
        mean = stat.median() if statistic == "median" else stat.quantile(0.9) if statistic == "p90" else stat.max() if statistic == "worst" else stat.mean()
        part = (mean.join(by[cols].quantile(min(1.0, max(0.0, chance)), interpolation="higher")) if cols else mean).reset_index()
    pg, pc = part["__g"].to_numpy(), part["__cid"].to_numpy()
    margin, where = np.full((n_g, parts), np.nan), np.full((n_g, parts), -1)
    for i, c in enumerate(cols):
        v = part[c].to_numpy(dtype=float)
        order = np.lexsort((np.where(np.isnan(v), np.inf, -v), pg))          # each set's worst first
        first = order[np.concatenate([[True], np.diff(pg[order]) != 0])]
        margin[pg[first], i] = v[first]
        where[pg[first], i] = np.where(np.isnan(v[first]), -1, pc[first])
    goal = part.groupby("__g")[aims]
    got = goal.mean() if aggregate == "mean" else goal.median() if aggregate == "median" else goal.quantile(0.9) if aggregate == "p90"         else goal.min() if aggregate == "best" else goal.max()
    out = np.full((n_g, len(aims)), np.nan)
    out[got.index.to_numpy(dtype=int)] = got.to_numpy(dtype=float)
    empty = every[cols].isna().any(axis=1) if cols else pd.Series(False, index=every.index)
    lost = np.bincount(g, weights=(every["__none"].astype(bool) | empty).astype(float), minlength=n_g) > 0
    seen = every[["__g", "__cid"]].drop_duplicates().groupby("__g").size().reindex(range(n_g), fill_value=0).to_numpy()
    short = lost | (seen < combos)
    # what a scenario that gave no answer would have said: a limit broken elsewhere is broken, one met elsewhere is not known to be met
    margin[short[:, None] & (margin <= 0)] = np.nan
    out[short] = np.where(aggregate == "mean", np.nan, out[short])
    rounds = np.full(n_g, np.inf)
    np.minimum.at(rounds, g, pd.to_numeric(every["__round"], errors="coerce").fillna(0).to_numpy(dtype=float))
    rounds = np.where(np.isfinite(rounds), rounds, 0).astype(int)
    scale = how_far.scales(margin, rounds)
    return _Away(margin, where, out[:, 0], out[:, 1:], lost, rounds, scale, np.where(short, np.nan, how_far.total(how_far.far(margin, scale))))


def _worst_of(frame: pd.DataFrame, cols: List[str]) -> pd.DataFrame:
    """One row per group of `cols`: one with no result first, then one that fails, then the largest J (minimised); the
    first of equals. The groups in the order they first appear."""
    if not frame.duplicated(subset=cols).any():
        return frame.reset_index(drop=True)
    g = frame.groupby(cols, sort=False, dropna=False).ngroup().to_numpy()
    bad = np.where(frame["__none"].to_numpy(dtype=bool), 2, np.where(frame["__ok"].to_numpy(dtype=bool), 0, 1))
    j = np.nan_to_num(frame["__j"].to_numpy(dtype=float), nan=-np.inf)
    order = np.lexsort((-j, -bad, g))                 # (stable: the first of equals)
    first = order[np.concatenate([[True], np.diff(g[order]) != 0])]
    return frame.iloc[first].reset_index(drop=True)


MISSING_LISTED = 50               # the missing scenario combinations listed per set (the count is always whole)


def agg_is_worst(spec: studies.TableSpec) -> bool:
    return spec.aggregate not in ("mean", "median", "p90", "best")


def _py(v: Any) -> Any:
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return float(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    return v


# ------------------------------------------------------------------ combining the tables

def scales(s: studies.Study) -> Dict[str, studies.Objective]:
    """SM-E17: each table's weighted objective with its scales measured on the runs there are (the tables that have one
    and hold runs)."""
    out: Dict[str, studies.Objective] = {}
    for td in load_tables(s):
        if not len(td.df) or not goals.terms(td.spec.objective):
            continue
        active = np.ones(len(td.df), bool)
        for col, vals in td.spec.drop.items():
            if col in td.df.columns:
                active &= ~td.df[col].isin(vals).to_numpy()
        sub = td.df.loc[active]
        out[td.spec.id] = goals.filled(td.spec.objective, sub, check(sub, td.spec.constraints).ok, lambda d, e: _eval(d, e, "Objective"))
    return out


def _same_objective(s: studies.Study) -> bool:
    objs = {goals.same(t.objective) for t in s.tables}
    return len(objs) == 1


def combine_mode(s: studies.Study) -> str:
    if goals.front_of(s):
        return "pareto"
    if s.combine.mode in ("minworst", "pareto"):
        return s.combine.mode
    return "minworst" if _same_objective(s) else "pareto"


def pareto_mask(scores: np.ndarray) -> np.ndarray:
    """Rows of `scores` (all minimised) no other row dominates."""
    n = len(scores)
    keep = np.ones(n, bool)
    for i in range(n):
        if not keep[i]:
            continue
        dom = np.all(scores <= scores[i], axis=1) & np.any(scores < scores[i], axis=1)
        if dom.any():
            keep[i] = False
    return keep


def rank(s: studies.Study, frames: Optional[Dict[str, pd.DataFrame]] = None, asked: bool = True, detail: bool = False) -> Dict[str, Any]:
    """The ranked table (the /api/sweeps/common shape, tests/fixtures/sweeps/common.json). With a study's rounds also
    `computed_on` and `warnings` (svcore/counted.computed_on; `uncounted_better` {round, values, score, best}: a round the
    user took out would give a better set). asked False: judged by the scenarios that were run, as if no value had been added
    since (what near the best goes by while they are completed). detail: each row's `away` too (`_away_of`), and `limits`."""
    out = _rank(s, frames, asked=asked, detail=detail)
    if "warnings" in out:
        out["warnings"] += _uncounted_better(s, frames, out)
    return out


def _uncounted_better(s: studies.Study, frames: Optional[Dict[str, pd.DataFrame]], now: Dict[str, Any]) -> List[Dict[str, Any]]:
    """A4: each round out of the calculation that would bring a better best, were it counted too."""
    out: List[Dict[str, Any]] = []
    # scores that move with the runs counted (weights not measured yet, a Pareto front's) cannot be compared
    if now["mode"] != "minworst" or any(not all(goals.scale_of(x) for x in goals.terms(t.objective)) for t in s.tables):
        return out
    sign = 1.0 if s.tables[0].objective.sense == "min" else -1.0
    best = next((r for r in now["rows"] if r["feasible"]), None)
    out_of: List[Tuple[Any, Dict[str, Any]]] = [(k, {"round": k}) for k in sorted(counted.round_choice(s, "not_counted") & {r.round for r in s.history})]
    out_of += [(x["id"], {"table": x["id"], "name": x["name"]}) for x in now["computed_on"].get("tables_not_counted", []) if x["why"] == "unticked"]
    for k, what in out_of:
        try:
            top = next((r for r in _rank(s, frames, also=[k])["rows"] if r["feasible"]), None)
        except StudyError:
            continue
        if top is not None and (best is None or sign * top["score"] < sign * best["score"] - 1e-12 * abs(best["score"])):
            out.append({"code": "uncounted_better", **what, "values": top["values"], "score": top["score"],
                        "best": best["score"] if best is not None else None})
    return out


def _run_first(td: TableData) -> Dict[Tuple[Any, ...], int]:
    """Each combination's place by its first run that counts, the rounds in their order (round_10 after round_9)."""
    df = td.df
    if "round" in df.columns:
        df = df.iloc[np.argsort(pd.to_numeric(df["round"], errors="coerce").fillna(-1).to_numpy(), kind="stable")]
    seen = df[td.shared].drop_duplicates()
    return {tuple(_py(x) for x in v): i for i, v in enumerate(seen.itertuples(index=False, name=None))}


def _never_sent(s: studies.Study, tds: List[TableData], rows: List[Dict[str, Any]], mode: str) -> Optional[Dict[str, Any]]:
    """Rule V: the warning of the combinations that miss a scenario nobody sent, and on their rows `so_far` (the score on
    what they ran, where they hold so far) with its order."""
    from svcore import whole
    short = [r for r in rows if any(p.get("never") for p in r["tables"])]
    if not short:
        return None
    sense = 1.0 if tds[0].spec.objective.sense == "min" else -1.0
    proves = mode == "minworst" and all(td.spec.aggregate == "worst" for td in tds)
    held: List[Tuple[float, Dict[str, Any]]] = []
    for r in short:
        got = [float(p["so_far"] if p.get("so_far") is not None else p["score"] or 0.0) for p in r["tables"] if p.get("so_far") is not None or p["status"] == "pass"]
        if len(got) == len(r["tables"]):
            key = max(sense * x for x in got)            # (several systems: the worst of them, as they are ranked)
            r["so_far"] = float(sense * key)
            held.append((key, r))
    for i, (_k, r) in enumerate(sorted(held, key=lambda x: x[0])):
        r["so_far_rank"] = i
    best = next((r for r in rows if r["rank"] == 1), None)
    top = sense * best["score"] if best is not None and best["score"] is not None else None
    ahead = sum(1 for k, _r in held if top is None or k < top - 1e-12 * abs(top))
    levels: Dict[str, List[Any]] = {}
    for td in tds:
        for c in td.scenarios:
            seen = [_py(v) for v in td.df[c].drop_duplicates().tolist()] + [x[c] for x in td.asked if c in x]
            levels[c] = list({str(v if not isinstance(v, (int, float)) else float(v)): v for v in [*levels.get(c, []), *seen]}.values())
    never = [x for r in short for p in r["tables"] for x in p.get("never") or []]
    return whole.never_sent(whole.lacking_values(levels, never), len(short), sum(all(p["covered"] == p["combos"] for p in r["tables"]) for r in rows), ahead, len(held), best is not None, proves)


def together_scale(goals: np.ndarray) -> np.ndarray:
    """One scale per system's goal, to add them up: how much it changes among the combinations that hold (their middle, not their ends:
    one that is terrible in one system made another one the best). The search weighs them by the same (next_sets.known_of)."""
    return np.array([how_far.spread(goals[:, j]) for j in range(goals.shape[1])])


def _scored(s: studies.Study, tds: List[TableData], feas: List[Dict[str, Any]], mode: str, by_front: bool) -> Tuple[np.ndarray, np.ndarray]:
    """Each combination that holds gets its score; (which come first together, what they are ordered by)."""
    sc = np.array([[p["_rank"] for p in r["tables"]] for r in feas], dtype=float)      # minimised
    if mode == "minworst":
        key = sc.max(axis=1)
        sign = 1.0 if tds[0].spec.objective.sense == "min" else -1.0
        for r, k in zip(feas, key):
            r["score"] = float(sign * k)
        return key == key.min(), key
    if by_front:                                       # (the star: the one of the front that is the best by the weights)
        for r, k in zip(feas, sc[:, 0]):
            r["score"] = float(k)
        return pareto_mask(np.array([r["tables"][0]["_limits"]["goals"] for r in feas], float)), sc[:, 0]
    norm = (sc - sc.min(axis=0)) / together_scale(sc)
    w = np.array([float(s.combine.weights.get(td.spec.id, 1.0)) for td in tds])
    key = (norm * w).sum(axis=1) / max(w.sum(), 1e-12)
    for r, k in zip(feas, key):
        r["score"] = round(float(k), 6)
    return pareto_mask(sc), key


def _rank(s: studies.Study, frames: Optional[Dict[str, pd.DataFrame]], also: Sequence[Any] = (), asked: bool = True,
          detail: bool = False) -> Dict[str, Any]:
    t0 = time.perf_counter()
    tds = load_tables(s, frames, also)
    if not asked:
        for td in tds:
            td.asked = []
    S = tds[0].shared
    tol = {p.name: float(p.tolerance or 0) for p in s.shared}
    from svcore import scenarios
    partial_ok = scenarios.settings(s).mode != "all"
    from svcore.whole import plans_runs
    ready = len(tds) == 1 and not plans_runs(s)
    aimless = [j for j, td in enumerate(tds) if not td.spec.objective.expr.strip() and not goals.terms(td.spec.objective)]   # limits only, no goal
    by_front = goals.front_of(s)
    answers = [answer_table(td, tol, partial_ok, ready, detail or j in aimless, by_front) for j, td in enumerate(tds)]
    values = list(dict.fromkeys(k for a in answers for k in a.by_s))
    try:
        values.sort()
    except TypeError:
        pass
    mode = combine_mode(s)
    rows: List[Dict[str, Any]] = []
    for v in values:
        per: List[Dict[str, Any]] = []
        for td, a in zip(tds, answers):
            r = a.by_s.get(v)
            if r is None:
                per.append({"table": td.spec.id, "status": "not_run", "score": None, "local": None, "worst": None,
                            "failed": {"scenario": None, "constraint": "not run", "by": None}, "runs": [], "_rank": np.inf,
                            "covered": 0, "combos": 0, "missing": []})
            else:
                per.append({"table": td.spec.id, **r})
        # SC: a set that misses scenarios in a table it ran - flagged (its numbers are over what it ran)
        rows.append({"values": {c: _py(x) for c, x in zip(S, v)}, "feasible": all(p["status"] == "pass" for p in per),
                     "rank": None, "pareto": False, "score": None, "tables": per,
                     "incomplete": any(p["status"] != "not_run" and p["covered"] < p["combos"] and (p["missing"] or not p.get("failed_in")) for p in per)})
    feas = [r for r in rows if r["feasible"]]
    if feas:
        front, key = _scored(s, tds, feas, mode, by_front)
        # (a ready table: those measured in every scenario first - only among them is the first one the best, C4)
        late = [not partial_ok and ready and r["incomplete"] for r in feas]
        first = _run_first(tds[0]) if len(tds) == 1 else {}          # equals: the one that ran first, as Results has it (svcore/sweep/evaluate.py) - one star
        deep = np.full(len(feas), -np.inf)             # RES-1: no goal - the farthest inside the limits comes first
        for j in aimless:
            every = [r["tables"][j]["_limits"]["margin"] for r in rows if r["tables"][j].get("_limits")]
            if every and len(every[0]):
                scale = how_far.scales(np.array(every, float))
                deep = np.maximum(deep, how_far.inside(np.array([r["tables"][j]["_limits"]["margin"] for r in feas], float), scale))
        order = sorted(range(len(feas)), key=lambda i: (late[i], not front[i], float(key[i]), float(deep[i]), first.get(tuple(feas[i]["values"].values()), 0)))
        for k, i in enumerate(order):
            feas[i]["rank"] = k + 1
            feas[i]["pareto"] = bool(front[i]) if mode == "pareto" else bool(front[i])
    samples = [{p["table"]: p.pop("_samples", None) for p in r["tables"]} for r in rows]
    for r in rows:
        if detail:
            r["away"] = _away_of(r, answers)
        for p in r["tables"]:
            p.pop("_rank", None)
            p.pop("_limits", None)
    order = sorted(range(len(rows)), key=lambda i: (rows[i]["rank"] is None, rows[i]["rank"] or 0))
    rows = [rows[i] for i in order]
    mc_out = _monte_carlo(s, tds, rows, [samples[i] for i in order], mode) if not also else None
    mapping = [{"table": t.id, "column": c, "name": n, "score": 1.0, "confirmed": True} for t in s.tables for c, n in t.rename.items()]
    on = computed_on(tds)
    never = _never_sent(s, tds, rows, mode) if not partial_ok else None
    if never is not None and "warnings" in on:
        on["warnings"].append(never)
    return {
        "study": s.name, "mode": mode, "shared": S,
        "tables": [{"id": td.spec.id, "name": td.spec.name or td.spec.id, "files": td.files, "rows": int(len(td.df)),
                    "objective": formula.readable(td.spec.objective.expr), "sense": td.spec.objective.sense,
                    **({"goal": goals.label(td.spec.objective, by_front)} if goals.terms(td.spec.objective) else {})} for td in tds],
        "mapping": mapping,
        "rows": rows,
        "counts": {"values": len(rows), "feasible": len(feas)}, "best_results": own_results(tds, rows),
        "incomplete": sum(1 for r in rows if r["incomplete"]), "scenarioMode": scenarios.settings(s).mode,
        **({"by_inside": True} if aimless and len(aimless) == len(tds) else {}),
        "seconds": round(time.perf_counter() - t0, 4),
        **({"monteCarlo": mc_out} if mc_out is not None else {}),
        **({"limits": [{"table": td.spec.id, "limit": x, "scale": k, **({"flag": True} if y else {})}
                       for td, a in zip(tds, answers) for x, k, y in zip(a.limits, a.scales, a.flags)]} if detail else {}),
        **on,
    }


def _away_of(r: Dict[str, Any], answers: List[TableAnswer]) -> Dict[str, Any]:
    """SWP-1: how far a combination is from every limit of every table, for the choice of the next runs and for the page.
    margins: in each limit's own units (+ broken, - met, nan unknown); far: over its scale; total: all of them together (nan:
    one is not known); goals: per table - of a whole front per output -, scores: per table; smaller is better, also where a limit is broken."""
    margins: List[float] = []
    where: List[Any] = []
    goal: List[float] = []
    scores: List[float] = []
    lost = False
    totals: List[float] = []
    rounds: List[int] = []
    for a, p in zip(answers, r["tables"]):
        x = p.get("_limits")
        margins += [float(v) for v in x["margin"]] if x else [np.nan] * len(a.limits)
        where += x["at"] if x else [None] * len(a.limits)
        goal += (x["goals"] or [x["goal"]]) if x else [np.nan]
        scores.append(x["goal"] if x else np.nan)
        lost = lost or bool(x and x["failed"])
        totals.append(x["total"] if x else np.nan)
        rounds += [x["round"]] if x else []
    scale = np.array([k for a in answers for k in a.scales], float)
    f = how_far.far(np.array(margins, float)[None, :], scale)
    return {"margins": margins, "far": f[0].tolist(), "total": float(np.sqrt(np.sum(np.square(totals)))), "where": where, "goals": goal, "scores": scores, "failed": lost,
            "round": min(rounds, default=0)}


def own_results(tds: List[TableData], rows: List[Dict[str, Any]]) -> Optional[Dict[str, float]]:
    """A goal of several results with weights: what each of them is for the best combination, over its scenarios as the goal is
    judged (its worst, usually) - "miss_m 7.55, flight_s 6" says something, a score does not. None: one result, or its samples."""
    best = next((r for r in rows if r["feasible"]), None)
    if best is None:
        return None
    out: Dict[str, float] = {}
    for td, p in zip(tds, best["tables"]):
        for x in goals.terms(td.spec.objective):
            col, up = str(x["column"]), x.get("direction") == "max"
            at = [i for i in p["runs"] if i >= 0]
            if td.at is not None:                                  # their places in the files -> in the rows that count
                at = np.flatnonzero(np.isin(td.at, at)).tolist()
            if td.mc_st is not None or col not in td.df.columns or not at:
                return None
            v = pd.to_numeric(td.df.iloc[at][col], errors="coerce").dropna()
            if v.empty:
                return None
            how = td.spec.aggregate
            got = float(v.mean() if how == "mean" else v.median() if how == "median" else v.quantile(0.1 if up else 0.9) if how == "p90"
                        else v.min() if up == (how != "best") else v.max())
            out[col] = got if col not in out else (min if up else max)(out[col], got)
    return out or None


def computed_on(tds: List[TableData]) -> Dict[str, Any]:
    kept = [counted.Part(td.raw, td.rows, td.counting, judged_columns(td.spec, td.raw), td.trail, td.doubles, {"values": {"left": td.spec.drop}})
            for td in tds if td.rows is not None and td.counting is not None and td.trail is not None]
    if not kept:
        return {}
    name = [("" if len(tds) == 1 else f"{td.spec.name or td.spec.id}: ") for td in tds]
    said = [n + goals.label(td.spec.objective, len(tds) == 1 and goals.whole_front(td.spec.objective)) for n, td in zip(name, tds) if goals.label(td.spec.objective)]
    return counted.computed_on(kept, "; ".join(said), [n + formula.readable(c) for n, td in zip(name, tds) for c in td.spec.constraints])


def _monte_carlo(s: studies.Study, tds: List[TableData], rows: List[Dict[str, Any]], samples: List[Dict[str, Any]],
                 mode: str) -> Optional[Dict[str, Any]]:
    """MC: the leading sets' intervals and the best against the runner-up (svcore/montecarlo.py); None when no table
    has Monte Carlo samples."""
    from svcore import montecarlo
    st = next((td.mc_st for td in tds if td.mc_st is not None), None)
    if st is None:
        return None
    agg = {td.spec.id: td.spec.aggregate for td in tds}
    per = [{tid: [montecarlo.samples_of(x[0], x[1], x[2], agg[tid])] if x is not None else [] for tid, x in sm.items()}
           for sm in samples]
    sign = 1.0 if tds[0].spec.objective.sense == "min" else -1.0
    return montecarlo.judge_rows(rows, per, st, sign, mode)


def to_csv_rows(result: Dict[str, Any]) -> pd.DataFrame:
    """The ranked table flattened for a CSV export: one row per value of S, a group of columns per table."""
    out = []
    for r in result["rows"]:
        row: Dict[str, Any] = {"rank": r["rank"], **r["values"], "feasible": r["feasible"], "pareto": r["pareto"], "score": r["score"]}
        for p in r["tables"]:
            t = p["table"]
            row[f"{t}:status"] = p["status"]
            if p.get("combos"):
                row[f"{t}:scenarios"] = f"{p['covered']} of {p['combos']}"
            row[f"{t}:score"] = p["score"]
            for k, v in (p["local"] or {}).items():
                row[f"{t}:{k}"] = v
            row[f"{t}:worst"] = ", ".join(f"{k}={v}" for k, v in (p["worst"] or {}).items())
            f = p["failed"]
            row[f"{t}:failed"] = "" if not f else (f["constraint"] + ("" if f["by"] is None else f" by {f['by']:g}")
                                                  + ("" if not f["scenario"] else " at " + ", ".join(f"{k}={v}" for k, v in f["scenario"].items())))
        out.append(row)
    return pd.DataFrame(out)


# ------------------------------------------------------------------ C2: the tables by round, the set-up from a table

_ROUND = re.compile(r"round_(\d+)")
_ROWS: Dict[str, Tuple[int, int, int]] = {}      # path -> (mtime_ns, size, rows): each file counted once


def count_rows(path: str) -> int:
    """A file's rows, counted once per version of it (mtime and size) - polled with the loop's progress."""
    st = os.stat(path)
    hit = _ROWS.get(path)
    if hit and hit[0] == st.st_mtime_ns and hit[1] == st.st_size:
        return hit[2]
    if path.lower().endswith((".csv", ".tsv", ".txt")):
        with open(path, "rb") as f:
            lines = sum(1 for line in f if line.strip())
        n = max(0, lines - 1)
    else:
        n = int(len(read_any(path)))
    _ROWS[path] = (st.st_mtime_ns, st.st_size, n)
    return n


def tables_by_round(s: studies.Study, since: Optional[float] = None) -> Dict[str, Any]:
    """Each table's files now, grouped by the round they belong to (`round_<k>` in the path; other files are the
    table's own, round None), with their rows. A file is *new* when it changed after `since` (seconds; default:
    when the study file was last saved). Also each round of the history with its runs' states."""
    if since is None:
        try:
            since = os.path.getmtime(s.path) if s.path else None
        except OSError:
            since = None
    tables = []
    for t in s.tables:
        rounds: Dict[Optional[int], List[Dict[str, Any]]] = {}
        for f in s.table_files(t):
            m = _ROUND.search(os.path.relpath(f, s.folder).replace("\\", "/"))
            k = int(m.group(1)) if m else None
            try:
                rows, mtime = count_rows(f), os.path.getmtime(f)
            except (OSError, ValueError) as e:
                rounds.setdefault(k, []).append({"path": f, "rows": None, "mtime": None, "new": False, "error": str(e)})
                continue
            rounds.setdefault(k, []).append({"path": f, "rows": rows, "mtime": mtime,
                                             "new": bool(since is not None and mtime > since)})
        out_rounds: List[Dict[str, Any]] = [
            {"round": k, "files": fs, "rows": sum(x["rows"] or 0 for x in fs), "new": any(bool(x["new"]) for x in fs)}
                      for k, fs in sorted(rounds.items(), key=lambda kv: (kv[0] is not None, kv[0] or 0))]
        from svcore.launcher import whole_path       # EV0f: the system's one table (every round, a `round` column)
        tables.append({"id": t.id, "name": t.name or t.id, "paths": list(t.paths), "rounds": out_rounds,
                       "rows": sum(r["rows"] for r in out_rounds), "whole": whole_path(s, t.id)})
    history = []
    for r in s.history:
        states = [p.state for p in r.proposals]
        history.append({"round": r.round, "date": r.date, "folder": r.folder, "runs": len(states),
                        "done": states.count("done"), "failed": states.count("failed"),
                        "pending": states.count("pending") + states.count("submitted")})
    return {"study": s.path, "folder": s.folder, "tables": tables, "history": history}


def setup_from_table(df: pd.DataFrame, roles: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """*I have results*: the study's set-up guessed from one table - what varies (the parameters, their range and
    the values seen), the scenarios (the conditions held per run, their values) and the outputs. `roles` are the
    Sweeps area's own (param / hold / output / id / ignore / recording), as set on the open table; missing ones
    are guessed."""
    cols = {c["name"]: c for c in describe(df)}
    role = {n: (roles or {}).get(n, c["role"]) for n, c in cols.items()}
    params, scenarios, outputs, other, seeds = [], [], [], [], []
    for n, c in cols.items():
        r = role[n]
        if r == "param":
            item: Dict[str, Any] = {"name": n, "kind": c["kind"], "distinct": c["distinct"], "values": c.get("values")}
            if c["kind"] == "number":
                item.update(min=c.get("min"), max=c.get("max"), integer=bool(c.get("integer")), log=c["scale"] == "log")
            params.append(item)
        elif r == "hold":
            scenarios.append({"name": n, "kind": c["kind"], "distinct": c["distinct"], "values": c.get("values")})
        elif r == "output":
            outputs.append(n)
        elif r == "mc_seed":                    # MC: the Monte Carlo seed - its samples judged together
            seeds.append(n)
        else:
            other.append(n)
    numeric = [p for p in params if p["kind"] == "number"]
    search = {p["name"]: {"min": p["min"], "max": p["max"], "integer": p["integer"], "log": p["log"]} for p in numeric}
    study_roles = {**{p["name"]: "shared" for p in numeric}, **{x["name"]: "scenario" for x in scenarios},
                   **{n: "output" for n in outputs}, **{n: "mc_seed" for n in seeds},
                   **{n: "ignore" for n in other + [p["name"] for p in params if p["kind"] != "number"]}}
    return {"rows": int(len(df)), "params": params, "scenarios": scenarios, "outputs": outputs, "other": other, "seeds": seeds,
            "shared": [{"name": p["name"]} for p in numeric], "search": {"params": search}, "roles": study_roles}


def report_html(s: studies.Study, result: Optional[Dict[str, Any]], labels: Dict[str, str], lang: str = "en",
                top: int = 20) -> str:
    """C10: one report of a study - its set-up, each table's goal, the shared answer (the best `top` values with
    each table's verdict) and the rounds run. A self-contained page (no script, no network); `labels` are the
    page's words in the user's language, sent by the UI (a missing one falls back to its key)."""
    import html as _h

    more = {"notKnown": "לא ידוע", "notCounted": "לא נספר", "note": "הערה"} if lang == "he" else {"notKnown": "not known", "notCounted": "not counted", "note": "Note"}

    def L(k: str, **kw: Any) -> str:
        text = labels.get(k, more.get(k, k))
        for a, b in kw.items():
            text = text.replace("{" + a + "}", str(b))
        return _h.escape(text)

    def e(x: Any) -> str:
        return _h.escape("" if x is None else (f"{x:.6g}" if isinstance(x, float) else str(x)))

    out = [f'<!doctype html><html lang="{e(lang)}" dir="{"rtl" if lang == "he" else "ltr"}"><head><meta charset="utf-8">',
           f"<title>{e(s.name or L('title'))}</title><style>"
           "body{font:14px/1.45 system-ui,sans-serif;margin:24px auto;max-width:980px;padding:0 16px;color:#1d232b;background:#fff}"
           "h1{font-size:22px}h2{font-size:17px;margin-top:28px}table{border-collapse:collapse;margin:8px 0}"
           "th,td{border:1px solid #d5d9e0;padding:3px 8px;text-align:start;font-variant-numeric:tabular-nums}"
           "th{background:#f2f4f7}.pass{color:#1f7a3d}.fail{color:#b42318}.muted{color:#667085}"
           "</style></head><body>",
           f"<h1>{e(s.name) or L('title')}</h1>"]
    if str(s.extra.get("my_conclusion") or "").strip():      # K6: what the user wrote beside the one-page summary
        out.append(f"<p style='white-space:pre-line'>{e(str(s.extra['my_conclusion']).strip())}</p>")
    # the set-up: what varies, the constraints on it, the start grid
    out.append(f"<h2>{L('setup')}</h2><table><tr><th>{L('param')}</th><th>min</th><th>max</th><th>{L('step')}</th></tr>")
    names = [p.name for p in s.shared] or list(s.search.params)
    for n in names:
        sp = s.search.params.get(n)
        out.append(f"<tr><td>{e(n)}</td><td>{e(sp.min if sp else None)}</td><td>{e(sp.max if sp else None)}</td>"
                   f"<td>{e(sp.step if sp else None)}</td></tr>")
    out.append("</table>")
    if s.search.constraints:
        out.append(f"<p>{L('constraints')}: <code>{e('; '.join(map(formula.readable, s.search.constraints)))}</code></p>")
    # each table: its goal
    out.append(f"<h2>{L('tables')}</h2><table><tr><th></th><th>{L('table')}</th><th>{L('goal')}</th><th>{L('limits')}</th>"
               f"<th>{L('over')}</th></tr>")
    for t in s.tables:
        goal = goals.label(t.objective, goals.front_of(s))
        out.append(f"<tr><td>{e(t.id)}</td><td>{e(t.name or t.id)}</td><td><code>{e(goal)}</code></td>"
                   f"<td><code>{e('; '.join(map(formula.readable, t.constraints)))}</code></td><td>{e(t.aggregate)}</td></tr>")
    out.append("</table>")
    # the shared answer
    out.append(f"<h2>{L('answer')}</h2>")
    if not result or not result.get("rows"):
        out.append(f"<p class='muted'>{L('noAnswer')}</p>")
    else:
        c = result["counts"]
        out.append(f"<p>{L('holds', n=c['feasible'], of=c['values'])}</p>")
        for line in counted.said(result):              # E4: what it was computed on, and what to know of it
            out.append(f"<p class='muted'>{_h.escape(line)}</p>")
        mc = result.get("monteCarlo") or {}
        if mc.get("compare"):          # MC: the page's words (mcBetter / mcCannotTell / mcTooFew), else in English
            from svcore.montecarlo import verdict_text
            cmp = mc["compare"]
            k = {"better": "mcBetter", "cannot_tell": "mcCannotTell"}.get(cmp["verdict"], "mcTooFew")
            out.append(f"<p>{L(k, n=cmp['n'], stat=mc['statistic'], lo=e(cmp['ci_low']), hi=e(cmp['ci_high']))}</p>" if k in labels
                       else f"<p>Monte Carlo: {_h.escape(verdict_text(cmp, mc['statistic']))}</p>")
        out.append("<table><tr><th>#</th>"
                   + "".join(f"<th>{e(k)}</th>" for k in result["shared"])
                   + "".join(f"<th>{e(t['id'])}</th>" for t in result["tables"]) + "</tr>")
        for r in result["rows"][:top]:
            cells = "".join(f"<td>{e(r['values'].get(k))}</td>" for k in result["shared"])
            for p in r["tables"]:
                v = e(p["score"]) if p["status"] == "pass" else L("notRun") if p["status"] == "not_run" else L("notKnown") if (p.get("failed") or {}).get("code") == "no_value" else L("fails")
                cells += f"<td class='{e(p['status'])}'>{v}</td>"
            out.append(f"<tr><td>{e(r['rank'] or '')}</td>{cells}</tr>")
        out.append("</table>")
        if len(result["rows"]) > top:
            out.append(f"<p class='muted'>{L('more', n=len(result['rows']) - top)}</p>")
    # the rounds
    out.append(f"<h2>{L('rounds')}</h2>")
    if not s.history:
        out.append(f"<p class='muted'>{L('noRounds')}</p>")
    else:
        notes = studies.round_notes(s)
        out.append(f"<table><tr><th>{L('round')}</th><th>{L('date')}</th><th>{L('runs')}</th><th>{L('done')}</th>{'<th>' + L('note') + '</th>' if notes else ''}</tr>")
        off = studies.round_choice(s, "not_counted")
        for rd in s.history:
            done = sum(1 for p in rd.proposals if p.state == "done")
            out.append(f"<tr><td>{rd.round}{' (' + L('notCounted') + ')' if rd.round in off else ''}</td><td>{e(rd.date)}</td><td>{len(rd.proposals)}</td><td>{done}</td>"
                       f"{'<td>' + e(notes.get(rd.round, '')) + '</td>' if notes else ''}</tr>")
        out.append("</table>")
    out.append("</body></html>")
    return "\n".join(out)
