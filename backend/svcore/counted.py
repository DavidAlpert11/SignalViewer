"""Which rows of a study's table count - the ONE answer (SF-1, "The agreed rules" A1, A2, A4 in
docs/dev/RUN_SWEEPS_FLOW.md) for the loop, Next runs, the study's report and the CLI (svcore/sweeps_common.py) and for
the Results screen (svcore/sweep/evaluate.py).

A study's table holds every round, one row per result row and one per sent run with no result, with the columns
`run_id`, `round` and `state` (done | failed | not_run | unmatched | far | foreign). A file of before has no `state`:
a row is done, and one with `matched` = 0 belongs to no run.

* A row of no run (foreign, far, unmatched) never counts, nor a row of a round the user took out (`not_counted`,
  `left_out`: kept on the study).
* The same set - every value that was SENT is equal, an input removed since included - in the same scenario with the
  same seed counts once: its newest round with a RESULT. A crash or a missing file never replaces a result; with no
  result in any counted round, the newest attempt stays as a row without a result, and the set does not hold.
* What is left of one set, scenario and seed (several rows of one run; runs that differ only in an input removed since)
  is judged together by the worst of them - done by the two rankings, not here.

A table that is not a study's (no `run_id` with a `round`) is left as it is.
"""
from __future__ import annotations

import glob
import os
from dataclasses import dataclass, field, replace
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

import numpy as np
import pandas as pd

from svcore import ready_tables
from svcore import study as studies

NO_RESULT = ("failed", "not_run")                      # a sent run with no result: its set does not hold
NO_RUN = ("unmatched", "far", "foreign")               # never counted
STATES = ("done", *NO_RESULT, *NO_RUN)
KEPT = ("run_id", "round", "state", "matched", "program_run_id", "program_state", "run_index", "program_run_index")      # the kept table's own columns: never a role
OLDEST = -1                                             # the "round" of a row of no round (the table a study began from)
SHOWN = 5
MANY = 6                                                # M1: more rounds than this: a line, not chips


def is_kept(df: pd.DataFrame) -> bool:
    """The columns the app keeps a study's runs with. A user's own `round` column alone says nothing."""
    return "run_id" in df.columns and "round" in df.columns


def has_rounds(df: pd.DataFrame, roles: Dict[str, str]) -> bool:
    """A table alone whose `round` is whole numbers, several rows each, and nothing the question asks about: its rounds can be
    ticked. What a round is there is the user's - three repeats, maybe - so none of them replaces another."""
    if "round" not in df.columns or roles.get("round") in ("param", "hold", "output", "option", "mc_seed"):
        return False
    v = pd.to_numeric(df["round"], errors="coerce").to_numpy(dtype=float)
    return bool(len(v)) and bool(np.isfinite(v).all()) and bool((v >= 0).all() and (v == np.floor(v)).all()) and len(np.unique(v)) < len(v)


def _run_ids(raw: pd.DataFrame, c: "Counting") -> Optional[pd.Series]:
    """Each row's run; a table alone that does not name them: a row is a run."""
    if "run_id" in raw.columns:
        return raw["run_id"]
    return pd.Series(raw.index.astype(str), index=raw.index) if c.runs is None else None


def own_columns(columns: Sequence[Any]) -> List[str]:
    """The columns of a kept table that are the app's own, `<name>_returned` included: ignored in every ranking."""
    have = set(map(str, columns))
    return [str(c) for c in columns if str(c) in KEPT or (str(c).endswith("_returned") and str(c)[:-len("_returned")] in have)]


def round_numbers(df: pd.DataFrame) -> np.ndarray:
    """Each row's round as a number (10 is after 9, whatever the column's type); a row of no round: OLDEST."""
    if "round" not in df.columns:
        return np.full(len(df), OLDEST, dtype=np.int64)
    v = pd.to_numeric(df["round"], errors="coerce")
    return v.where(np.isfinite(v.astype(float)), OLDEST).astype(np.int64).to_numpy()


def states(df: pd.DataFrame) -> np.ndarray:
    """Each row's state; done where the file does not say (a file of before: foreign where `matched` is 0)."""
    out = np.full(len(df), "done", dtype=object)
    if "matched" in df.columns:
        out[(pd.to_numeric(df["matched"], errors="coerce") == 0).to_numpy()] = "foreign"
    if "state" in df.columns:
        s = df["state"].astype(object)
        said = s.isin(STATES).to_numpy()                # a program's own column of this name says nothing
        out[said] = s.to_numpy(dtype=object)[said]
    return out


# ------------------------------------------------------------------ what the study says

def round_choice(s: studies.Study, key: str) -> Set[int]:
    """The rounds of a study-level choice (`not_counted`, `left_out`, `gone_on_without`)."""
    f = getattr(studies, "round_choice", None)
    return set(f(s, key)) if f is not None else as_rounds(s.extra.get(key))


def as_rounds(v: Any) -> Set[int]:
    out = set()
    for x in v if isinstance(v, (list, tuple, set)) else []:
        try:
            out.add(int(x))
        except (TypeError, ValueError):
            continue
    return out


@dataclass
class Run:
    round: int
    run_id: str
    state: str                                          # done | failed | not_run | waiting
    key: Any = None                                     # which run it is, in whatever round: one combination in one scenario (and seed)
    sent: bool = True                                   # False: of a round nobody sent, and nothing of it came
    ran: bool = True                                    # its program was started and ended by itself
    table: str = ""


@dataclass
class Counting:
    """What a ranking has to know of the study beside the table itself (no study: the kept columns alone)."""
    sent: List[str] = field(default_factory=list)       # the columns every run was given (the table's names)
    per_run: Optional[bool] = None                      # Monte Carlo: a run is one seed (None: not known)
    not_counted: Set[int] = field(default_factory=set)
    left_out: Set[int] = field(default_factory=set)
    gone_on_without: Set[int] = field(default_factory=set)
    written: Set[int] = field(default_factory=set)      # its files are there and nobody started it from here (study-next): nothing runs
    runs: Optional[List[Run]] = None                    # the history's runs of this table (None: no study)
    fill: Dict[str, Any] = field(default_factory=dict)  # an input added since: its value in the runs before it
    only: Dict[str, Any] = field(default_factory=dict)  # an input removed since: the runs of this value alone
    twins: Dict[str, str] = field(default_factory=dict)  # one column under two names (renamed in the middle)
    partial_ok: bool = False                            # the scenarios are chosen or sampled: what ran is judged
    mc_count: Optional[int] = None                      # the samples a set must have in a scenario
    assumed: Dict[str, Any] = field(default_factory=dict)              # T3: a working assumption -> the value everything is judged at
    ready: List[ready_tables.Ready] = field(default_factory=list)     # L6: the user's own tables added to the study
    tables_not_counted: Set[str] = field(default_factory=set)         # ... the unticked ones, by id
    keys: List[str] = field(default_factory=list)       # ... what a combination is, in the study's names (rule O)
    doubles: Dict[str, Any] = field(default_factory=dict)             # ... and what to do with one that is in two of them
    programs: Dict[int, Dict[str, Any]] = field(default_factory=dict)      # which program each round ran (launcher.program_identity)
    asked: List[Dict[str, Any]] = field(default_factory=list)              # rule V: the scenario combinations asked of every set now
    found: bool = False                                 # W10: read from a study's own file; else the table's columns are all there is
    newest: bool = True                                 # a set run again counts by its newest round (a table alone with no run_id: every row does)
    name: str = ""                                      # the table's, when the study has several: its counts are of it alone
    version: str = ""                                   # what this was read from (an answer's key)

    @property
    def skipped(self) -> Set[int]:
        return self.not_counted | self.left_out

    def __str__(self) -> str:                           # how a question that carries it is told from another
        return f"{self.version}|{self.found}|{self.newest}|{sorted(self.not_counted)}|{sorted(self.left_out)}|{sorted(self.gone_on_without)}|{sorted(self.written)}|{self.fill}|{self.only}|{self.assumed}" \
               f"|{sorted(self.tables_not_counted)}|{[(r.id, r.entry, r.rows, r.missing, r.changed) for r in self.ready]}|{self.doubles}"


def of_study(s: studies.Study, t: studies.TableSpec, own_names: bool = False) -> Counting:
    """own_names: the columns as the table's file names them (Results), else the study's common names."""
    from svcore import launcher, montecarlo, scenarios
    from svcore.sweeps_common import table_fill, table_only
    back = {c: o for o, c in t.rename.items()}

    def name(c: str) -> str:
        return back.get(c, c) if own_names else t.rename.get(c, c)
    sent: Dict[str, None] = {}
    runs: List[Run] = []
    last, only = max((r.round for r in s.history), default=0), written(s)
    fill = table_fill(t)
    look = launcher.looking(s)                          # (ended, and its results may still land: those runs are waited for)
    for r in s.history:
        over = (r.round < last or _ended(s, r)) and r.round not in only and r.round not in look
        ran = launcher.ran_to_its_end(s, r)
        own_way = not r.extra.get("sent") and not launcher.was_sent(s, r)          # (a written round some runs of which the user ran himself)
        for p in r.proposals:
            if p.table != t.id:
                continue
            for c in p.values:
                sent[name(c)] = None
            of = p if all(c in p.values for c in fill) else studies.Proposal(run_id=p.run_id, table=p.table, values={**fill, **p.values})
            st = p.state if p.state in ("done", "failed") else "done" if p.state == "partly done" else "not_run" if over else "waiting"
            runs.append(Run(r.round, p.run_id, st, studies.same_run(of), not (p.state == "pending" and own_way), p.run_id in ran, t.id))
    mc = montecarlo.settings(s)
    start = s.start_plan()
    declared = [c for v in (start.scenarios if start else {}).values() for c in v]
    return Counting(
        found=True, name=str(t.name or t.id) if len(s.tables) > 1 else "", sent=list(sent), per_run=mc.per_run if mc is not None else None, not_counted=round_choice(s, "not_counted"),
        left_out=round_choice(s, "left_out"), gone_on_without=round_choice(s, "gone_on_without"), written=only,
        runs=runs if s.history else None, fill={name(c): v for c, v in table_fill(t).items()},
        only={name(c): v for c, v in table_only(t).items()}, twins=dict(t.rename) if own_names else {},
        assumed={name(c): v for c, v in studies.by_column(s, "assumed").items()},
        **_ready(s, t), tables_not_counted=ready_tables.off(s),
        programs={r.round: r.extra["program"] for r in s.history if isinstance(r.extra.get("program"), dict) and r.extra["program"].get("sha256")},
        asked=[{name(c): v for c, v in x.items()} for x in scenarios.declared(s, t, declared)],
        partial_ok=scenarios.settings(s).mode != "all", mc_count=mc.count if mc is not None else None)


def _ready(s: studies.Study, t: studies.TableSpec) -> Dict[str, Any]:
    from svcore import table_match
    ready = ready_tables.of_table(s, t)
    b = s.extra.get(table_match.DOUBLES)
    return {"ready": ready, "keys": [c for c, n in table_match._needs(s, t).items() if n["kind"] != "output"],
            "doubles": dict(b) if isinstance(b, dict) else {}} if ready else {}


def written(s: studies.Study) -> Set[int]:
    """The rounds of which only the files were written (`study-next`): nobody sent them from here and nothing of them came -
    whatever ran after them (B6). One that was sent and cut before its first run (`sent`) is not one."""
    return {r.round for r in s.history if r.proposals and all(p.state not in ("done", "partly done", "failed") for p in r.proposals)
            and not r.extra.get("sent") and not _started(s, r)}


def _started(s: studies.Study, r: studies.Round) -> bool:
    """Its command was run from here (or the round is of before that was kept): its record says so."""
    from svcore import launcher
    try:
        return bool(launcher._read_record(launcher.round_dir(s, r)))
    except (OSError, ValueError):
        return False


def _ended(s: studies.Study, r: studies.Round) -> bool:
    """The round has ended: a run of it with no result will not bring one."""
    from svcore import launcher
    try:
        return bool(launcher._read_record(launcher.round_dir(s, r)).get("ended"))
    except (OSError, ValueError):
        return False


_STUDIES: Dict[str, Tuple[Tuple[int, int], studies.Study]] = {}


def _study(path: str) -> Tuple[Tuple[int, int], studies.Study]:
    """A study file, read once per version of it (an answer asks at every change of a limit)."""
    st = os.stat(path)
    stamp = (st.st_mtime_ns, st.st_size)
    hit = _STUDIES.get(path)
    if hit is None or hit[0] != stamp:
        if len(_STUDIES) > 16:
            _STUDIES.clear()
        hit = _STUDIES[path] = (stamp, studies.load(path))
    return hit


def study_path_of(table: str) -> Optional[Tuple[str, str]]:
    """(the study file, its table's id) a kept table belongs to: the study beside its `next` folder whose whole table it
    is; of several there, the one that sent these runs."""
    from svcore import launcher
    table = os.path.abspath(table)
    folder = os.path.dirname(table)
    found: List[Tuple[str, str]] = []
    for d in dict.fromkeys((os.path.dirname(folder), folder)):
        for f in sorted(glob.glob(os.path.join(glob.escape(d), "*" + studies.STUDY_SUFFIX))):
            try:
                s = _study(f)[1]
            except Exception:       # noqa: BLE001 - another file there that does not open is not this table's
                continue
            found += [(f, t.id) for t in s.tables if s.history and launcher.whole_path(s, t.id) == table]
    if len(found) < 2:
        return found[0] if found else None
    try:
        ids = set(pd.read_csv(table, usecols=["run_id"], dtype=str)["run_id"].dropna())
    except (OSError, ValueError):
        return found[0]
    return max(found, key=lambda x: sum(p.run_id in ids for r in _study(x[0])[1].history for p in r.proposals if p.table == x[1]))


def study_and_table(path: str, study: Any = None) -> Optional[Tuple[studies.Study, studies.TableSpec]]:
    """The study (as its file is) and the table of it that a table opened on the Results screen is; None: no study's."""
    from svcore import launcher
    said: Dict[str, Any] = study if isinstance(study, dict) else {}
    spath, tid = str(said.get("path") or ""), str(said.get("table") or "")
    if not spath and path:
        spath, tid = study_path_of(path) or ("", "")
    if not spath:
        return None
    try:
        s = _study(os.path.abspath(os.path.expanduser(spath)))[1]
        here = os.path.abspath(path or "")
        t = next((x for x in s.tables if (x.id == tid if tid else here == launcher.whole_path(s, x.id)
                                          or here in {os.path.abspath(f) for f in s.table_files(x)})), None)
    except Exception:           # noqa: BLE001 - a study that no longer opens: the table's own columns say what they can
        return None
    return (s, t) if t is not None else None


def of_table(path: str, study: Any = None) -> Optional[Counting]:
    """The counting of a table opened on the Results screen: its study's, None when it belongs to none. `study`: the
    question's own block {path, table, not_counted, left_out, gone_on_without, fill, only} - what the page holds and has
    not saved yet wins over the file (fill / only by the study's column names)."""
    from svcore import launcher
    from svcore.whole import plans_runs
    said: Dict[str, Any] = study if isinstance(study, dict) else {}
    c: Optional[Counting] = None
    spath, tid = str(said.get("path") or ""), str(said.get("table") or "")
    if not spath and path:
        hit = study_path_of(path)
        spath, tid = hit if hit else ("", "")
    if spath:
        spath = os.path.abspath(os.path.expanduser(spath))
        try:
            stamp, s = _study(spath)
            here = os.path.abspath(path or "")
            t = next((x for x in s.tables if (x.id == tid if tid else here == launcher.whole_path(s, x.id)
                                              or here in {os.path.abspath(f) for f in s.table_files(x)})), None)
            if t is not None and s.history:
                c = of_study(s, t, own_names=True)
                c.version = f"{spath}|{t.id}|{stamp}|{_ended(s, s.history[-1])}"
            elif t is not None and plans_runs(s):        # its runs are made outside the app: one that lacks a scenario is missing
                c = Counting(found=True, version=f"{spath}|{t.id}|{stamp}")
        except Exception:           # noqa: BLE001 - a study that no longer opens: the table's own columns say what they can
            c = None
    if not said:
        return c
    if c is not None and isinstance(said.get("rename"), dict):    # a rename not saved yet: the table has the names of now
        c = replace(c, twins={str(a): str(b) for a, b in said["rename"].items()})
    return with_choices(c if c is not None else Counting(), said)


def as_named(c: Counting, columns: Sequence[Any]) -> Counting:
    """The counting by the names this table has: the final table names a renamed column as the study does (rule K), a
    round's own file - and a final table of before - as the program does."""
    have = set(map(str, columns))
    to = {own: common for own, common in c.twins.items() if common in have and own not in have}
    if not to:
        return c
    return replace(c, sent=[to.get(x, x) for x in c.sent], asked=[{to.get(a, a): v for a, v in x.items()} for x in c.asked], assumed={to.get(x, x): v for x, v in c.assumed.items()}, fill={to.get(x, x): v for x, v in c.fill.items()},
                   only={to.get(x, x): v for x, v in c.only.items()}, twins={o: n for o, n in c.twins.items() if o not in to})


def with_choices(c: Counting, said: Dict[str, Any]) -> Counting:
    back = {common: own for own, common in c.twins.items()}
    new: Dict[str, Any] = {k: as_rounds(said[k]) for k in ("not_counted", "left_out", "gone_on_without") if k in said}
    if isinstance(said.get("assumed"), dict):
        new["assumed"] = {back.get(str(a), str(a)): v for a, v in said["assumed"].items() if v is not None}
    if "tables_not_counted" in said:
        new["tables_not_counted"] = ready_tables.off(said)
    for k in ("fill", "only"):
        if isinstance(said.get(k), dict):
            new[k] = {back.get(str(a), str(a)): v for a, v in said[k].items() if v is not None}
    return replace(c, **new)


# ------------------------------------------------------------------ the rows

def of_question(table: pd.DataFrame, q: Dict[str, Any]) -> Optional[Counting]:
    """How a question's table counts: as the route found it (`counting`, of_table), else by its kept columns alone with
    what the question says of its rounds (`study`) - its rounds can be ticked, and it is judged as a ready table (W10); None:
    a plain table, left as it is."""
    c = q.get("counting")
    if isinstance(c, Counting) and c.found:
        return as_named(c, table.columns)
    kept = is_kept(table)
    if not kept and not has_rounds(table, q.get("roles") or {}):
        return None
    said = q.get("study")
    c = c if isinstance(c, Counting) else with_choices(Counting(), said if isinstance(said, dict) else {})
    return as_named(replace(c, newest=kept), table.columns)


def as_meant_now(df: pd.DataFrame, c: Counting) -> pd.DataFrame:
    """A table of the Results screen read as the study means it now (sweeps_common.mid_study does it for the loop): a
    column under two names is one, `fill` and `only`. The rows keep their index."""
    from svcore.sweeps_common import same_value
    new: Dict[str, pd.Series] = {}
    for a, b in c.twins.items():
        if a != b and a in df.columns and b in df.columns:
            new[a], new[b] = df[a].where(df[a].notna(), df[b]), df[b].where(df[b].notna(), df[a])
    for col, v in c.fill.items():
        if col in df.columns:
            x = new.get(col, df[col])
            new[col] = x.where(x.notna(), v)
    if new:
        df = df.assign(**new)
    for col, v in c.only.items():
        if col in df.columns:
            df = df.loc[df[col].isna().to_numpy() | same_value(df[col], v)]
    return df


def of_runs(df: pd.DataFrame, c: Counting) -> pd.DataFrame:
    """The rows that belong to a run of a counted round, with a result or without (the index kept)."""
    keep = ~np.isin(states(df).astype(str), NO_RUN)
    if c.skipped:
        keep &= ~np.isin(round_numbers(df), sorted(c.skipped))
    if c.runs is not None and ready_tables.SOURCE in df.columns:          # L6: a ready table unticked, unmatched, or taken away since
        on = [r.id for r in c.ready if r.joins and r.id not in c.tables_not_counted]
        src = df[ready_tables.SOURCE]
        keep &= (src.isna() | src.astype(str).isin(["", *on])).to_numpy() | (round_numbers(df) >= 0)
    return df if keep.all() else df.loc[keep]


def in_every_scenario_column(df: pd.DataFrame, c: Counting) -> pd.DataFrame:
    """MS-2 (owner, 2026-12-30): a scenario column added after some rounds. Their runs have no value for it (none was said, `fill`):
    once runs that have one are back, a combination is judged by those alone. Counted together, "gust = nothing" was a scenario of
    its own: asked of every combination, sent to the program as an empty value, and no combination of an earlier round could ever
    be whole. Till the first of them is back the rows stay, each "made before gust existed"."""
    cols = [x for x in (c.asked[0] if c.asked else {}) if x in df.columns]
    if not cols or c.runs is None:
        return df
    empty = df[cols].isna().any(axis=1).to_numpy() & (round_numbers(df) >= 0)
    return df.loc[~empty] if empty.any() and not empty.all() else df


def settle(df: pd.DataFrame, c: Counting) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Rule O, among the joined tables that count: a combination two of them have, once when the results are the same, else as
    the study says (sweep/doubles.py - what table_match.joined does, on the rows of the ticked ones). (the rows, the facts)"""
    from svcore.sweep.doubles import BOTH, resolve
    if not c.ready or ready_tables.SOURCE not in df.columns:
        return df, {}
    ours = (round_numbers(df) < 0) & df[ready_tables.SOURCE].notna().to_numpy()
    if not ours.any():
        return df, {}
    mine = df.loc[ours]
    keep = c.doubles.get("keep")
    left, facts = resolve(mine, ready_tables.SOURCE, c.keys, keep if isinstance(keep, list) and keep else BOTH, bool(c.doubles.get("equal_once")))
    return (df if left is mine else pd.concat([left, df.loc[~ours]]).sort_index(kind="stable")), facts


class Trail:
    """L3: where each row that was read went, so that the parts of the sentence add up: "" - in the calculation; else what
    took it out, in the order the rows are read."""

    def __init__(self, raw: pd.DataFrame) -> None:
        self.raw = raw
        self.why = pd.Series("", index=raw.index, dtype=object)

    def out(self, code: str, now: pd.DataFrame) -> None:
        self.why[(self.why == "") & ~self.why.index.isin(now.index)] = code


def newest(trail: Trail, kept: pd.DataFrame) -> None:
    """What counted_rows left out: a joined table's row the rounds ran too, a run made again since."""
    older = pd.Series(round_numbers(trail.raw) < 0, index=trail.raw.index)
    gone = (trail.why == "") & ~trail.why.index.isin(kept.index)
    trail.why[gone & older] = "older"
    trail.why[gone & ~older] = "again"


@dataclass
class Part:
    """One table as a ranking read it: every row read, the rows that count, the counting, the columns the goal and the
    limits read, where the others went, the joined tables' double rows, what more to say of a cut ({code: args})."""
    raw: pd.DataFrame
    rows: Rows
    counting: Counting
    judged: Sequence[str]
    trail: Trail
    doubles: Dict[str, Any] = field(default_factory=dict)
    args: Dict[str, Dict[str, Any]] = field(default_factory=dict)


@dataclass
class Rows:
    df: pd.DataFrame                                    # the rows that count (the index kept)
    none: np.ndarray                                    # per row of it: "" - a result; else failed | not_run
    again: List[Dict[str, Any]] = field(default_factory=list)        # attempts with no result an earlier result stands for
    lost: Dict[int, Set[int]] = field(default_factory=dict)          # {round: its runs with no result, nor had in another round} - each combination by its number here
    superseded: Optional[Tuple[Any, ...]] = field(default=None, repr=False)
    keys: Dict[Tuple[int, str], int] = field(default_factory=dict, repr=False)      # a table with no study: which run each round's run id is

    def repeated(self, judged: Sequence[str]) -> Tuple[int, List[Dict[str, Any]]]:
        """The sets run again with a different result in a column of `judged` (what the goal and the limits read): how
        many, and the first of them {values, rounds}."""
        return (0, []) if self.superseded is None else _differently(self.superseded, judged)


def counted_rows(df: pd.DataFrame, sets: Sequence[str], scenarios: Sequence[str], seed: Optional[str], c: Counting) -> Rows:
    """The rows that count, of rows already read as the study means them (as_meant_now / mid_study) and of its runs
    (of_runs). sets / scenarios: the columns that name a set and what it must hold across."""
    st = states(df)
    none = np.where(np.isin(st.astype(str), NO_RESULT), st, "")
    if not len(df) or not c.newest:
        return Rows(df, none)
    rounds = round_numbers(df)
    cols = [x for x in dict.fromkeys([*c.sent, *sets, *scenarios]) if x in df.columns and x != seed]
    if seed and seed in df.columns and (c.per_run if c.per_run is not None else _seed_per_run(df)):
        cols.append(seed)                              # samples drawn inside one run go together with the run
    if (rounds < 0).any() and (rounds >= 0).any():
        # older than round 1: a round's result of the same set wins, also where the table cannot say an input the rounds
        # were given and the study no longer names
        k = _ids(df, [x for x in dict.fromkeys([*sets, *scenarios]) if x in df.columns])
        ran = np.zeros(int(k.max()) + 1, bool)
        ran[k[(rounds >= 0) & (none == "")]] = True
        old_ = (rounds < 0) & ran[k] & ~df[[x for x in c.sent if x in df.columns and x not in sets and x not in scenarios]].notna().any(axis=1).to_numpy()
        if old_.any():
            df, none, rounds = df.loc[~old_], none[~old_], rounds[~old_]
    key = _ids(df, cols)
    n = int(key.max()) + 1
    res = none == ""
    newest = np.full(n, OLDEST - 1, dtype=np.int64)
    np.maximum.at(newest, key[res], rounds[res])
    tried = np.full(n, OLDEST - 1, dtype=np.int64)
    np.maximum.at(tried, key[~res], rounds[~res])
    has = newest >= OLDEST
    keep = np.where(has[key], res & (rounds == newest[key]), rounds == tried[key])
    out = Rows(df if keep.all() else df.loc[keep], none[keep])
    names = [x for x in sets if x in df.columns]
    if c.runs is None and (ids := _run_ids(df, c)) is not None:
        out.keys = {(int(r), str(i)): int(k_) for r, i, k_ in pd.DataFrame({"r": rounds, "i": ids.astype(str).to_numpy(), "k": key}).drop_duplicates().itertuples(index=False, name=None)}
    for r, k_ in zip(rounds[~res & ~has[key]], key[~res & ~has[key]]):
        out.lost.setdefault(int(r), set()).add(int(k_))
    over = has & (tried > newest)
    if over.any():
        at = np.flatnonzero(over[key] & ~res & (rounds == tried[key]))
        _, first = np.unique(key[at], return_index=True)
        by: Dict[Tuple[int, int, str], List[int]] = {}
        for i in at[np.sort(first)]:
            by.setdefault((int(rounds[i]), int(newest[key[i]]), str(none[i])), []).append(int(i))
        out.again = [{"round": r, "used": u if u >= 0 else None, "state": s, "runs": len(ii), "values": _values(df, ii[0], names)}
                     for (r, u, s), ii in sorted(by.items())]
    old = res & has[key] & (rounds < newest[key])
    if old.any():
        out.superseded = (df, key, rounds, newest, res, old, names)
    return out


def given_up(df: pd.DataFrame, back: np.ndarray, set_id: np.ndarray, n: int, c: Optional[Counting]) -> np.ndarray:
    """Per combination: none of its runs gave a result and the user went on without all of them - its other scenarios are not asked for (*Leave feed 5
    out*, and the missing scenarios of feed 5 were sent)."""
    if c is None or not c.gone_on_without or not len(df):
        return np.zeros(n, bool)
    open_ = back | ~np.isin(round_numbers(df), list(c.gone_on_without))
    return np.bincount(set_id, weights=open_.astype(float), minlength=n) == 0


def _differently(superseded: Tuple[Any, ...], judged: Sequence[str]) -> Tuple[int, List[Dict[str, Any]]]:
    df, key, rounds, newest, res, old, names = superseded
    cols = [x for x in dict.fromkeys(judged) if x in df.columns and pd.api.types.is_numeric_dtype(df[x])]
    if not cols:
        return 0, []
    again = np.zeros(len(newest), bool)
    again[key[old]] = True
    at = np.flatnonzero(res & again[key])
    v = df[cols].iloc[at].astype(float).groupby([key[at], rounds[at]]).mean()          # a run of several rows: their mean
    k, r = v.index.get_level_values(0).to_numpy(), v.index.get_level_values(1).to_numpy()
    now = v[r == newest[k]].droplevel(1)
    a, b = v.to_numpy(), now.loc[k].to_numpy()
    differs = ~np.isclose(a, b, rtol=1e-9, atol=1e-12, equal_nan=True).all(axis=1)
    hit = np.zeros(len(newest), bool)
    hit[k[differs]] = True
    rows = np.flatnonzero(hit[key] & res)
    if not len(rows):
        return 0, []
    sid = _ids(df.iloc[rows], names)
    n = int(sid.max()) + 1
    return n, [{"values": _values(df, int(rows[sid == s][0]), names), "rounds": sorted({int(x) for x in rounds[rows[sid == s]] if x >= 0})}
               for s in range(min(n, SHOWN))]


def _seed_per_run(df: pd.DataFrame) -> bool:
    """A table alone: a run of several rows drew its samples inside."""
    if "run_id" not in df.columns:
        return True
    rid = df["run_id"].dropna()
    return not bool((rid.astype(str) != "").any() and pd.DataFrame({"i": rid, "r": round_numbers(df.loc[rid.index])}).duplicated().any())


def _ids(df: pd.DataFrame, cols: Sequence[str]) -> np.ndarray:
    if not cols:
        return np.zeros(len(df), dtype=np.int64)
    k = pd.DataFrame({i: (df[c].astype(float).round(12) if pd.api.types.is_numeric_dtype(df[c]) else df[c]).to_numpy()
                      for i, c in enumerate(cols)})
    return k.groupby(list(k.columns), sort=False, dropna=False, observed=True).ngroup().to_numpy().astype(np.int64)


def _values(df: pd.DataFrame, i: int, names: Sequence[str]) -> Dict[str, Any]:
    out = {}
    for c in names:
        v = df[c].iloc[i]
        v = v.item() if hasattr(v, "item") else v
        out[c] = None if v is None or v != v else v
    return out


# ------------------------------------------------------------------ what an answer is computed on (E4)

def run_states(raw: pd.DataFrame, c: Counting) -> List[Tuple[Run, str]]:
    """Each run sent, with what became of it: back | failed | not_run | unmatched | waiting - the study's own runs, read against the table (a run whose rows
    are far or unmatched is not back); with no study, the table's rows by their run."""
    st, rn = states(raw), round_numbers(raw)
    seen: Dict[Tuple[int, str], str] = {}
    ids = _run_ids(raw, c)
    if ids is not None:
        rid = ids.astype(object).where(ids.notna(), "").astype(str).to_numpy()
        order = {"done": 0, "failed": 1, "not_run": 2}
        for s, r, i in pd.DataFrame({"s": st, "r": rn, "i": rid}).drop_duplicates().itertuples(index=False, name=None):
            if not i or r < 0:
                continue
            have = seen.get((r, i))
            if have is None or order.get(s, 3) < order.get(have, 3):
                seen[(r, i)] = s
    out = []
    for x in c.runs if c.runs is not None else [Run(r, i, "") for (r, i) in seen]:
        s = seen.get((x.round, x.run_id), x.state)
        if s in ("failed", "not_run") and x.state == "waiting":
            s = "waiting"
        out.append((x, {"done": "back", "failed": "failed", "waiting": "waiting"}.get(s, "unmatched" if s in NO_RUN else "not_run")))
    return out


def run_counts(raw: pd.DataFrame, c: Counting) -> Dict[int, Dict[str, int]]:
    """Per round: the runs sent, back, failed, not run and still waited for (`written`: only written, a round nobody sent) - of that round alone. Over the
    rounds a run sent again is one run: last_states."""
    out: Dict[int, Dict[str, int]] = {}
    for x, word in run_states(raw, c):
        n = out.setdefault(x.round, {"sent": 0, "back": 0, "failed": 0, "not_run": 0, "waiting": 0, "unmatched": 0})
        n["sent"] += 1
        n[word] += 1
    for k in c.written:                                  # nothing of it came: its files wait for somebody to send them
        if k in out and out[k]["waiting"] == out[k]["sent"]:
            out[k].update(waiting=0, written=out[k]["sent"])
    return out


def last_states(raw: pd.DataFrame, c: Counting, rows: Rows, among: Iterable[int]) -> Dict[Any, Tuple[str, Run]]:
    """{run: (what became of it, the send that says so)} over these rounds. THE meaning of "N of M runs": a run is one combination in one scenario (and
    seed); sent again it is the same run - it came back when any of its sends did, else it is as its newest send left it."""
    of = set(among)
    out: Dict[Any, Tuple[str, Run]] = {}
    for x, word in run_states(raw, c):
        if x.round not in of or not x.sent:
            continue
        key = x.key if x.key is not None else rows.keys.get((x.round, x.run_id), (x.round, x.run_id))
        had = out.get(key)
        if had is None or (word == "back", x.round) >= (had[0] == "back", had[1].round):
            out[key] = (word, x)
    return out


def rounds_counted(per: Dict[int, Dict[str, int]], c: Counting) -> Dict[int, Dict[str, int]]:
    """The rounds the counts are over: sent, and not taken out."""
    return {k: n for k, n in sorted(per.items()) if k not in c.skipped and not n.get("written")}


def missing(raw: pd.DataFrame, c: Counting, rows: Rows, every: bool = False) -> List[Tuple[str, Run]]:
    """The runs of one table that did not come back - each by its newest send, with what became of it: what "N of M runs did not come back" counts, *Why?*
    lists and *Run the N that are missing* sends. Not of a round gone on without, nor of one that matched nothing (said by itself) - every: of those too."""
    on = rounds_counted(run_counts(raw, c), c)
    apart = set() if every else {k for k, n in on.items() if n["unmatched"] and not n["back"]} | c.gone_on_without
    return [(w, x) for w, x in last_states(raw, c, rows, on).values() if w in ("failed", "not_run", "unmatched") and x.round not in apart]


CUTS = ("older", "double", "again", "excluded", "where", "values", "before", "only", "other")


def _cuts(parts: Sequence[Part], back: int) -> Tuple[int, List[Dict[str, Any]]]:
    """(the runs in the calculation, what took the others out [{code, n, ...}]) - of the runs that came back in the counted
    rounds and the rows of the tables counted beside them, each a run: back + those rows = the runs + the cuts (but `again`: the same run).
        older     a joined table's row the rounds ran too: the round's result counts
        double    in two joined tables: counted once, or as the study says
        again     run again in a later round: the newest result counts
        excluded  left out by hand, one by one
        where     *Keep runs where* {expr}
        values    scenario values left out {columns: {name: values kept}} (a study's own: {left: {name: values left out}})
        before    made before a scenario column of now existed, and its value then was not said
        only      made with another value of an input no longer varied {columns}
        other     read back but not in the table"""
    inside = rows = 0
    n: Dict[str, int] = {}
    args: Dict[str, Dict[str, Any]] = {}
    for p in parts:
        raw, c = p.raw, p.counting
        done, rn = states(raw) == "done", round_numbers(raw)
        why = p.trail.why.to_numpy()
        table = done & (rn < 0) & np.isin(why, ["", *CUTS])
        for w, k in zip(*np.unique(why[table].astype(str), return_counts=True)):
            rows += int(k)
            if w:
                n[w] = n.get(w, 0) + int(k)
            else:
                inside += int(k)
        ours = done & (rn >= 0) & ~np.isin(rn, sorted(c.skipped))
        ids = _run_ids(raw, c)
        if ids is not None:
            d = pd.DataFrame({"r": rn[ours], "i": ids.astype(str).to_numpy()[ours], "w": why[ours].astype(str)})
            if c.runs is not None:
                d = d.merge(pd.DataFrame({"r": [x.round for x in c.runs], "i": [str(x.run_id) for x in c.runs]}).drop_duplicates(), on=["r", "i"])
            # a run is in while a row of it is; run again it is the same run: its older result is no other run left out
            d["k"] = d["w"].map({"": -1, **{x: j for j, x in enumerate(CUTS)}, "again": len(CUTS)}).fillna(len(CUTS) - 1)
            older = int((d.groupby(["r", "i"])["k"].min() == len(CUTS)).sum())
            if older:                                    # (said, and no part of the sum: the run is there, by its newest result)
                n["again"] = n.get("again", 0) + older
            key = {(x.round, str(x.run_id)): x.key for x in c.runs or [] if x.key is not None} or p.rows.keys
            d["of"] = [key.get((int(r), i), (int(r), i)) for r, i in zip(d["r"], d["i"])]
            for k, m in pd.Series(pd.factorize(d["of"])[0], index=d.index).pipe(lambda g: d["k"].groupby(g).min()).value_counts().items():
                if k < 0:
                    inside += int(m)
                elif k < len(CUTS):
                    n[CUTS[int(k)]] = n.get(CUTS[int(k)], 0) + int(m)
        args = {**args, **p.args}
    rest = back + rows - inside - sum(k for c, k in n.items() if c != "again")
    if rest > 0:
        n["only" if any(p.counting.only for p in parts) else "other"] = rest
        args["only"] = {"columns": {k: v for p in parts for k, v in p.counting.only.items()}}
    return inside, [{"code": k, "n": n[k], **args.get(k, {})} for k in CUTS if n.get(k)]


def computed_on(tables: Sequence[Part], goal: str, limits: Sequence[str]) -> Dict[str, Any]:
    """E4: what a ranking was computed on - the same block in every answer (page, CLI, MCP) - and its warnings
    [{code, ...args}]. tables: the study's, as read. Two sums hold: sent = back + failed + not_run + unmatched + waiting, over the
    counted rounds that were sent (`written`: {rounds, runs} of those that were not); and back + the rows of the counted `tables` = runs (in the calculation) + the n of each of `cut` but `again` (_cuts). A run is one
    combination in one scenario: sent again it is the same run (last_states); `per_round` alone counts sends.
        runs_missing       {rounds, sent, back, failed, not_run, of}: (of: every run sent, one count for every screen) runs of counted rounds that gave no result (nor did
                           their set in the same scenario before or since), not gone on without - no star
        round_not_matched  {round, sent}: a counted round none of whose runs could be matched - no star
        failed_again       {round, used, state, runs, values}: no result this time; the result of round `used` counts
    (`uncounted_better` is added by the rankings: they have to rank again for it.)"""
    c0 = tables[0].counting if tables else Counting()
    per: Dict[int, Dict[str, int]] = {}
    differently = 0
    examples: List[Dict[str, Any]] = []
    again: List[Dict[str, Any]] = []
    lost_of: Dict[int, Set[Tuple[int, int]]] = {}
    for i, part in enumerate(tables):
        raw, rows, c, judged = part.raw, part.rows, part.counting, part.judged
        for k, n in run_counts(raw, c).items():
            p = per.setdefault(k, dict.fromkeys(n, 0))
            for a, b in n.items():
                p[a] = p.get(a, 0) + b
        n_diff, first = rows.repeated(judged)
        differently += n_diff
        examples += first
        again += rows.again
        for k, which in rows.lost.items():
            lost_of.setdefault(k, set()).update((i, x) for x in which)
    skip = c0.skipped
    on = rounds_counted(per, c0)
    only = {k: n["written"] for k, n in sorted(per.items()) if k not in skip and n.get("written")}
    # every count over the rounds is of runs, a run sent again being one (last_states)
    last = [x for i, part in enumerate(tables) for x in last_states(part.raw, part.counting, part.rows, on).values()]

    def total(*what: str) -> int:
        return sum(1 for w, _ in last if w in what)
    runs, cut = _cuts(tables, total("back"))
    out: Dict[str, Any] = {
        "rounds": list(on), "cut": cut, "runs": runs, "sent": len(last), "back": total("back"), "have": total("back"), "failed": total("failed"),
        "not_run": total("not_run"), "unmatched": total("unmatched"), "waiting": total("waiting"),
        "not_counted": sorted(k for k in per if k in skip),
        "per_round": [{"round": k, **n, "counted": k not in skip} for k, n in sorted(per.items())],
        **({"written": {"rounds": list(only), "runs": sum(only.values())}} if only else {}),
        **_ready_said(tables), "repeated_differently": differently,
        "repeated": examples[:SHOWN],
        "goal": goal, "limits": list(limits), **({"table": c0.name} if len(tables) == 1 and c0.name else {})}
    warn: List[Dict[str, Any]] = [{"code": r.changed["code"], "table": r.id, "name": r.name, "path": r.path, "text": r.changed["text"]}
                                  for part in tables for r in part.counting.ready if r.changed]
    lost = [k for k, n in on.items() if n["unmatched"] and not n["back"]]
    warn += [{"code": "round_not_matched", "round": k, "sent": on[k]["sent"]} for k in lost if k not in c0.gone_on_without]
    # did not come back, and nobody went on without it
    short = [(w, x.round) for w, x in last if w in ("failed", "not_run", "unmatched") and x.round not in lost and x.round not in c0.gone_on_without]
    if short:
        of = sorted({k for _, k in short})
        warn.append({"code": "runs_missing", "rounds": of, "of": out["sent"], "sent": out["sent"], "back": out["sent"] - len(short),
                     "failed": sum(1 for w, _ in short if w == "failed"), "not_run": sum(1 for w, _ in short if w != "failed"),
                     # as many runs as *Run the N that are missing* sends (whole.lost_runs): each combination once, whatever rounds it failed in
                     "again": len(set().union(*(lost_of.get(k, set()) for k in of)))})
    if out["waiting"] and out["back"]:              # U5: a round runs - the best is so far, and has no star
        warn.append({"code": "so_far", "back": out["back"], "sent": out["sent"], "waiting": out["waiting"]})
    warn += [{"code": "failed_again", **x} for x in again]
    warn += program_changed(c0, list(on))
    return {"computed_on": out, "warnings": warn}


def program_changed(c: Counting, on: Sequence[int]) -> List[Dict[str, Any]]:
    """One answer over two programs: the counted rounds that ran another file than the last of them did -
        program_changed    {round, was_round, rounds, fix}: from `round` on it is the program of now, `was_round` the last
                           before it; `fix` {code: not_count, args: {rounds}}: take the earlier program's out. A round some of
                           whose runs were sent again with another build is both (round = was_round, no fix)
    A file copied or touched is the same (by its bytes); a round of before this was kept says nothing."""
    ran = [k for k in sorted(on) if k in c.programs]
    if not ran:
        return []
    last = c.programs[ran[-1]]["sha256"]
    other = [k for k in ran if c.programs[k]["sha256"] != last]
    if other:
        now = next(k for k in ran if k > other[-1])
        return [{"code": "program_changed", "round": now, "was_round": other[-1], "rounds": other, "fix": {"code": "not_count", "args": {"rounds": other}}}]
    mixed = [k for k in ran if c.programs[k].get("mixed")]
    return [{"code": "program_changed", "round": mixed[-1], "was_round": mixed[-1], "rounds": mixed}] if mixed else []


def _ready_said(tables: Sequence[Part]) -> Dict[str, Any]:
    """The tables beside the rounds: those counted, those not and why (unticked, or what Ready.why says; not_read: the final
    table was made before it was added - open it again), those only compared, and the double rows among the counted."""
    on: List[Dict[str, Any]] = []
    off: List[Dict[str, Any]] = []
    beside: List[Dict[str, Any]] = []
    double: Dict[str, Any] = {}
    for p in tables:
        there = p.raw[ready_tables.SOURCE].dropna().astype(str).value_counts().to_dict() if ready_tables.SOURCE in p.raw.columns else {}
        for r in p.counting.ready:
            x: Dict[str, Any] = {"id": r.id, "name": r.name, "rows": int(there.get(r.id, r.rows))}
            why = r.why or ("unticked" if r.id in p.counting.tables_not_counted else "" if r.id in there else "not_read")
            if why == "compare":
                beside.append(x)
            elif why:
                off.append({**x, "why": why, **({"missing": r.missing} if why == "match_columns" else {})})
            else:
                on.append(x)
        if p.doubles.get("said"):
            double = {k: p.doubles[k] for k in ("both", "same", "other", "repeats", "keep", "choices", "said")}
    return {**({"tables": on, "tables_not_counted": off} if on or off else {}), **({"tables_compared": beside} if beside else {}),
            **({"doubles": double} if double else {})}


def on_tables(trail: Trail, source: Optional[str], left: Sequence[str], judged: Sequence[str], goal: str, limits: Sequence[str],
              name: str = "", args: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
    """The same block for ready tables alone (one, or several as one by their `source` column): rows read, never "came
    back"; `no_result`: rows with no value for what the goal and the limits read. rows (of the counted tables) = runs (in the
    calculation) + the n of each `cut`. left: the tables not counted."""
    df = trail.raw
    of = df[source].astype(object).where(df[source].notna(), "").astype(str) if source else pd.Series(name, index=df.index)
    have = [c for c in judged if c in df.columns]
    empty = df[have].isna().any(axis=1) if have else pd.Series(False, index=df.index)
    g = pd.DataFrame({"t": of, "e": empty}).groupby("t", sort=False)["e"].agg(["size", "sum"])
    each = [{"id": str(t), "name": str(t), "rows": int(n), "no_result": int(e)} for t, n, e in g.itertuples()]
    on, off = [x for x in each if x["id"] not in left], [{**x, "why": "unticked"} for x in each if x["id"] in left]
    n = trail.why[~of.isin([str(x) for x in left])].value_counts().to_dict()
    return {"computed_on": {"rounds": [], "not_counted": [], "tables": on, "tables_not_counted": off, "rows": sum(x["rows"] for x in on),
                            "runs": int(n.get("", 0)), "cut": [{"code": k, "n": int(n[k]), **(args or {}).get(k, {})} for k in CUTS if n.get(k)],
                            "no_result": sum(x["no_result"] for x in on), "goal": goal, "limits": list(limits)}, "warnings": []}


_CUT_WORDS = {"older": "{n} rows of the tables were run in the rounds too: the rounds' results count",
              "double": "{n} are in two tables: counted once or as chosen", "again": "{n} were run again: the newest result counts",
              "excluded": "{n} left out by hand", "where": "{n} by *Keep runs where* {expr}", "values": "{n} by values left out of {names}",
              "before": "{n} made before a scenario was added",
              "only": "{n} made with other values of {names}", "other": "{n} not in the table"}


def _cut_said(on: Dict[str, Any]) -> str:
    out = [_CUT_WORDS[x["code"]].format(n=x["n"], expr=x.get("expr", ""), names=", ".join(x.get("columns") or x.get("left") or {})) for x in on.get("cut") or []]
    fixed = f" {on['fixed']} values were typed over by hand." if on.get("fixed") else ""
    return (f" In the calculation: {on['runs']}; " + "; ".join(out) + "." if out else "") + fixed


def said(answer: Dict[str, Any]) -> List[str]:
    """`computed_on` and its warnings in English words, a line each (the study's own report, the command line); the page
    says them in its language from the codes."""
    from svcore import rounds_reader
    on = answer.get("computed_on")
    if not on:
        return []

    def rounds(v: Sequence[int]) -> str:
        return f"round{'s' if len(v) != 1 else ''} {rounds_reader.said(v)}"

    def at(v: Dict[str, Any]) -> str:
        return ", ".join(f"{k} {x:g}" if isinstance(x, float) else f"{k} {x}" for k, x in v.items())
    names = [x["name"] for x in on.get("tables") or []]
    words = {"match_columns": ": match its columns", "file_changed": ": its file changed", "file_gone": ": its file is gone",
             "file": ": its file could not be read", "not_read": ": open the study again"}
    away = [x["name"] + words.get(x["why"], "") for x in on.get("tables_not_counted") or []]
    if not on["rounds"] and "sent" not in on:
        return [f"Computed on {', '.join(names)}: {on['rows']} rows read, {on['no_result']} without a result." + _cut_said(on)
                + (f" Not counted: {', '.join(away)}." if away else "")] + _said_warnings(answer, at, rounds)
    lost = [f"{on[k]} {w}" for k, w in (("failed", "failed"), ("not_run", "never ran"), ("unmatched", "could not be matched"),
                                        ("waiting", "still running")) if on.get(k)]
    more = ([rounds(on["not_counted"])] if on.get("not_counted") else []) + away
    n, of = len(on["rounds"]), len(on["rounds"]) + len(on["not_counted"])
    which = f"{n} of {of} rounds ({rounds_reader.said(on['rounds'])})" if of > MANY and n else rounds(on["rounds"])         # M7
    out = [f"{on['table'] + ': c' if on.get('table') else 'C'}omputed on {' and '.join([which] * bool(on['rounds']) + names)}: {on['back']} of {on['sent']} runs came back"
           + (f" ({', '.join(lost)})" if lost else "") + "."
           + (f" Round {rounds_reader.said(on['written']['rounds'])} is written, not sent (runs: {on['written']['runs']})." if on.get("written") else "")
           + (f" Not counted: {', '.join(more)}." if more else "")
           + _cut_said(on) + "".join(f" {x['text']}" for x in (on.get("doubles") or {}).get("said") or [])
           + (f" Only compared: {', '.join(x['name'] for x in on['tables_compared'])}." if on.get("tables_compared") else "")
           + (f" {on['repeated_differently']} sets were run again with a different result: the newest counts." if on.get("repeated_differently") else "")]
    return out + _said_warnings(answer, at, rounds)


def _said_warnings(answer: Dict[str, Any], at: Any, rounds: Any) -> List[str]:
    out = []
    for w in answer.get("warnings") or []:
        c = w["code"]
        if c in ("file_changed", "file_gone", "file"):
            out.append(w["text"] + " It is not counted.")
        elif c == "runs_missing":
            out.append(f"{w['sent'] - w['back']} of the {w['sent']} runs of {rounds(w['rounds'])} did not come back: the best is not final.")
        elif c == "so_far":
            out.append(f"So far: {w['back']} of {w['sent']} runs came back, {w['waiting']} are still to come.")
        elif c == "round_not_matched":
            out.append(f"None of the {w['sent']} runs of round {w['round']} could be matched to its results.")
        elif c == "failed_again":
            out.append(f"{at(w['values'])}: {'failed' if w['state'] == 'failed' else 'did not run'} in round {w['round']}"
                       + (f"; round {w['used']}'s result is used." if w.get("used") else "; the earlier result is used."))
        elif c == "never_sent":
            from svcore import whole
            out.append(whole.said(w))
        elif c == "program_changed":
            out.append(f"The program changed between round {w['was_round']} and round {w['round']}: the results of {rounds(w['rounds'])} are another program's."
                       if w["round"] != w["was_round"] else f"The program changed inside round {w['round']}: some of its runs were sent again with another one.")
        elif c == "uncounted_better":
            out.append(f"{'Round ' + str(w['round']) if 'round' in w else w['name']}, which is not counted, has a better set: {at(w['values'])}.")
    return out
