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
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np
import pandas as pd

from svcore import study as studies

NO_RESULT = ("failed", "not_run")                      # a sent run with no result: its set does not hold
NO_RUN = ("unmatched", "far", "foreign")               # never counted
STATES = ("done", *NO_RESULT, *NO_RUN)
KEPT = ("run_id", "round", "state", "matched", "program_run_id")      # the kept table's own columns: never a role
OLDEST = -1                                             # the "round" of a row of no round (the table a study began from)
SHOWN = 5


def is_kept(df: pd.DataFrame) -> bool:
    """The columns the app keeps a study's runs with. A user's own `round` column alone says nothing."""
    return "run_id" in df.columns and "round" in df.columns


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


@dataclass
class Counting:
    """What a ranking has to know of the study beside the table itself (no study: the kept columns alone)."""
    sent: List[str] = field(default_factory=list)       # the columns every run was given (the table's names)
    per_run: Optional[bool] = None                      # Monte Carlo: a run is one seed (None: not known)
    not_counted: Set[int] = field(default_factory=set)
    left_out: Set[int] = field(default_factory=set)
    gone_on_without: Set[int] = field(default_factory=set)
    runs: Optional[List[Run]] = None                    # the history's runs of this table (None: no study)
    fill: Dict[str, Any] = field(default_factory=dict)  # an input added since: its value in the runs before it
    only: Dict[str, Any] = field(default_factory=dict)  # an input removed since: the runs of this value alone
    twins: Dict[str, str] = field(default_factory=dict)  # one column under two names (renamed in the middle)
    partial_ok: bool = False                            # the scenarios are chosen or sampled: what ran is judged
    mc_count: Optional[int] = None                      # the samples a set must have in a scenario
    version: str = ""                                   # what this was read from (an answer's key)

    @property
    def skipped(self) -> Set[int]:
        return self.not_counted | self.left_out

    def __str__(self) -> str:                           # how a question that carries it is told from another
        return f"{self.version}|{sorted(self.not_counted)}|{sorted(self.left_out)}|{sorted(self.gone_on_without)}|{self.fill}|{self.only}"


def of_study(s: studies.Study, t: studies.TableSpec, own_names: bool = False) -> Counting:
    """own_names: the columns as the table's file names them (Results), else the study's common names."""
    from svcore import montecarlo, scenarios
    from svcore.sweeps_common import table_fill, table_only
    back = {c: o for o, c in t.rename.items()}

    def name(c: str) -> str:
        return back.get(c, c) if own_names else t.rename.get(c, c)
    sent: Dict[str, None] = {}
    runs: List[Run] = []
    last = max((r.round for r in s.history), default=0)
    for r in s.history:
        over = r.round < last or _ended(s, r)
        for p in r.proposals:
            if p.table != t.id:
                continue
            for c in p.values:
                sent[name(c)] = None
            st = p.state if p.state in ("done", "failed") else "done" if p.state == "partly done" else "not_run" if over else "waiting"
            runs.append(Run(r.round, p.run_id, st))
    mc = montecarlo.settings(s)
    return Counting(
        sent=list(sent), per_run=mc.per_run if mc is not None else None, not_counted=round_choice(s, "not_counted"),
        left_out=round_choice(s, "left_out"), gone_on_without=round_choice(s, "gone_on_without"),
        runs=runs if s.history else None, fill={name(c): v for c, v in table_fill(t).items()},
        only={name(c): v for c, v in table_only(t).items()}, twins=dict(t.rename) if own_names else {},
        partial_ok=scenarios.settings(s).mode != "all", mc_count=mc.count if mc is not None else None)


def _ended(s: studies.Study, r: studies.Round) -> bool:
    """The round has ended: a run of it with no result will not bring one."""
    from svcore import launcher
    try:
        return bool(launcher._read_record(launcher.round_dir(s, r)).get("ended"))
    except (OSError, ValueError):
        return False


_FOUND: Dict[Tuple[str, str], Tuple[Any, Optional[Counting]]] = {}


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
                s = studies.load(f)
            except Exception:       # noqa: BLE001 - another file there that does not open is not this table's
                continue
            found += [(f, t.id) for t in s.tables if s.history and launcher.whole_path(s, t.id) == table]
    if len(found) < 2:
        return found[0] if found else None
    try:
        ids = set(pd.read_csv(table, usecols=["run_id"], dtype=str)["run_id"].dropna())
    except (OSError, ValueError):
        return found[0]
    return max(found, key=lambda x: sum(p.run_id in ids for r in studies.load(x[0]).history for p in r.proposals if p.table == x[1]))


def of_table(path: str, study: Any = None) -> Optional[Counting]:
    """The counting of a table opened on the Results screen: its study's, None when it belongs to none. `study`: the
    question's own block {path, table, not_counted, left_out, gone_on_without, fill, only} - what the page holds and has
    not saved yet wins over the file (fill / only by the study's column names)."""
    from svcore import launcher
    said: Dict[str, Any] = study if isinstance(study, dict) else {}
    c: Optional[Counting] = None
    spath, tid = str(said.get("path") or ""), str(said.get("table") or "")
    if not spath and path:
        hit = study_path_of(path)
        spath, tid = hit if hit else ("", "")
    if spath:
        spath = os.path.abspath(os.path.expanduser(spath))
        try:
            st = os.stat(spath)
            s = None
            key = (spath, tid or os.path.abspath(path or ""))
            stamp = (st.st_mtime_ns, st.st_size, _records(spath))
            hit2 = _FOUND.get(key)
            if hit2 is not None and hit2[0] == stamp:
                c = hit2[1]
            else:
                s = studies.load(spath)
                t = next((x for x in s.tables if x.id == tid), None) if tid else next(
                    (x for x in s.tables if os.path.abspath(path) == launcher.whole_path(s, x.id)
                     or os.path.abspath(path) in {os.path.abspath(f) for f in s.table_files(x)}), None)
                c = of_study(s, t, own_names=True) if t is not None and s.history else None
                if c is not None:
                    c.version = f"{spath}|{stamp}"
                if len(_FOUND) > 32:
                    _FOUND.clear()
                _FOUND[key] = (stamp, c)
        except Exception:           # noqa: BLE001 - a study that no longer opens: the table's own columns say what they can
            c = None
    if not said:
        return c
    return with_choices(c if c is not None else Counting(), said)


def _records(spath: str) -> Tuple[int, int]:
    """Whether a round has ended is in its record, not in the study file: a new record is a new answer."""
    n, newest = 0, 0
    for f in glob.glob(os.path.join(glob.escape(os.path.dirname(spath)), "next", "*", "launcher.json")):
        try:
            n, newest = n + 1, max(newest, os.stat(f).st_mtime_ns)
        except OSError:
            continue
    return n, newest


def with_choices(c: Counting, said: Dict[str, Any]) -> Counting:
    from dataclasses import replace
    back = {common: own for own, common in c.twins.items()}
    new: Dict[str, Any] = {k: as_rounds(said[k]) for k in ("not_counted", "left_out", "gone_on_without") if k in said}
    for k in ("fill", "only"):
        if isinstance(said.get(k), dict):
            new[k] = {back.get(str(a), str(a)): v for a, v in said[k].items() if v is not None}
    return replace(c, **new)


# ------------------------------------------------------------------ the rows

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
    return df if keep.all() else df.loc[keep]


@dataclass
class Rows:
    df: pd.DataFrame                                    # the rows that count (the index kept)
    none: np.ndarray                                    # per row of it: "" - a result; else failed | not_run
    repeated: List[Dict[str, Any]] = field(default_factory=list)     # sets run again with a different result
    again: List[Dict[str, Any]] = field(default_factory=list)        # attempts with no result an earlier result stands for


def counted_rows(df: pd.DataFrame, sets: Sequence[str], scenarios: Sequence[str], seed: Optional[str], c: Counting,
                 judged: Sequence[str] = ()) -> Rows:
    """The rows that count, of rows already read as the study means them (as_meant_now / mid_study) and of its runs
    (of_runs). sets / scenarios: the columns that name a set and what it must hold across; judged: the columns the goal
    and the limits read (what makes a repeat *different*)."""
    st = states(df)
    none = np.where(np.isin(st.astype(str), NO_RESULT), st, "")
    if not len(df):
        return Rows(df, none)
    rounds = round_numbers(df)
    cols = [x for x in dict.fromkeys([*c.sent, *sets, *scenarios]) if x in df.columns and x != seed]
    if seed and seed in df.columns and (c.per_run if c.per_run is not None else _seed_per_run(df)):
        cols.append(seed)                              # samples drawn inside one run go together with the run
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
        out.repeated = _differently(df, key, rounds, newest, res, old, [x for x in dict.fromkeys(judged) if x in df.columns], names)
    return out


def _differently(df: pd.DataFrame, key: np.ndarray, rounds: np.ndarray, newest: np.ndarray, res: np.ndarray, old: np.ndarray,
                 judged: List[str], names: List[str]) -> List[Dict[str, Any]]:
    cols = [x for x in judged if pd.api.types.is_numeric_dtype(df[x])]
    if not cols:
        return []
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
        return []
    sid = _ids(df.iloc[rows], names)
    out = []
    for s in range(int(sid.max()) + 1):
        mine = rows[sid == s] if s < SHOWN else rows[:0]
        out.append({"values": _values(df, int(mine[0]), names), "rounds": sorted({int(x) for x in rounds[mine] if x >= 0})}
                   if len(mine) else {})
    return out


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

def run_counts(raw: pd.DataFrame, c: Counting) -> Dict[int, Dict[str, int]]:
    """Per round: the runs sent, back, failed, not run and still waited for - the study's own runs, read against the
    table (a run whose rows are far or unmatched is not back); with no study, the table's rows by their run."""
    st, rn = states(raw), round_numbers(raw)
    seen: Dict[Tuple[int, str], str] = {}
    if "run_id" in raw.columns:
        rid = raw["run_id"].astype(object).where(raw["run_id"].notna(), "").astype(str).to_numpy()
        order = {"done": 0, "failed": 1, "not_run": 2}
        for s, r, i in pd.DataFrame({"s": st, "r": rn, "i": rid}).drop_duplicates().itertuples(index=False, name=None):
            if not i or r < 0:
                continue
            have = seen.get((r, i))
            if have is None or order.get(s, 3) < order.get(have, 3):
                seen[(r, i)] = s
    runs = c.runs if c.runs is not None else [Run(r, i, "") for (r, i) in seen]
    out: Dict[int, Dict[str, int]] = {}
    for x in runs:
        n = out.setdefault(x.round, {"sent": 0, "back": 0, "failed": 0, "not_run": 0, "waiting": 0, "unmatched": 0})
        n["sent"] += 1
        s = seen.get((x.round, x.run_id), x.state)
        if s in ("failed", "not_run") and x.state == "waiting":
            s = "waiting"
        n[{"done": "back", "failed": "failed", "waiting": "waiting"}.get(s, "unmatched" if s in NO_RUN else "not_run")] += 1
    return out


def computed_on(tables: Sequence[Tuple[pd.DataFrame, Rows, Counting]], goal: str, limits: Sequence[str]) -> Dict[str, Any]:
    """E4: what a ranking was computed on - the same block in every answer (page, CLI, MCP) - and its warnings
    [{code, ...args}]:
        runs_missing       {rounds, sent, back, failed, not_run}: runs of counted rounds that gave no result, not gone on
                           without - no star
        round_not_matched  {round, sent}: a counted round none of whose runs could be matched - no star
        failed_again       {round, used, state, runs, values}: no result this time; the result of round `used` counts
    (`uncounted_better` is added by the rankings: they have to rank again for it.)"""
    c0 = tables[0][2] if tables else Counting()
    per: Dict[int, Dict[str, int]] = {}
    runs = differently = 0
    again: List[Dict[str, Any]] = []
    for raw, rows, c in tables:
        for k, n in run_counts(raw, c).items():
            p = per.setdefault(k, dict.fromkeys(n, 0))
            for a, b in n.items():
                p[a] += b
        done = rows.df.loc[rows.none == ""]
        runs += int(done[["round", "run_id"]].drop_duplicates().shape[0]) if is_kept(done) and done["run_id"].notna().all() else len(done)
        differently += len(rows.repeated)
        again += rows.again
    skip = c0.skipped
    on = {k: n for k, n in sorted(per.items()) if k not in skip}

    def total(what: str, among: Optional[Dict[int, Dict[str, int]]] = None) -> int:
        return sum(n[what] for n in (on if among is None else among).values())
    out: Dict[str, Any] = {
        "rounds": list(on), "runs": runs, "sent": total("sent"), "back": total("back"), "failed": total("failed"),
        "not_run": total("not_run") + total("unmatched"), "waiting": total("waiting"),
        "not_counted": sorted(k for k in per if k in skip), "repeated_differently": differently,
        "goal": goal, "limits": list(limits)}
    warn: List[Dict[str, Any]] = []
    open_ = {k: n for k, n in on.items() if k not in c0.gone_on_without}
    lost = [k for k, n in open_.items() if n["unmatched"] and not n["back"]]
    warn += [{"code": "round_not_matched", "round": k, "sent": open_[k]["sent"]} for k in lost]
    short = {k: n for k, n in open_.items() if k not in lost and n["failed"] + n["not_run"] + n["unmatched"]}
    if short:
        warn.append({"code": "runs_missing", "rounds": list(short), "sent": total("sent", short), "back": total("back", short),
                     "failed": total("failed", short), "not_run": total("not_run", short) + total("unmatched", short)})
    warn += [{"code": "failed_again", **x} for x in again]
    return {"computed_on": out, "warnings": warn}
