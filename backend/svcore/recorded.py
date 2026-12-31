"""Rule T1 (docs/dev/RUN_SWEEPS_FLOW.md): a chosen few combinations run again with a recording along the simulation - never a
round: not in the history, the final table, the count of runs, nor the rounds' run numbers.

    launcher.record   {name: "record", value: 1, file: "../model/config.xml"}   sent among the pairs ({{param_count}} counts it)
                      or {words: ["-record"]}                                   added to the command
                      + {folder, pattern}: where the recording is written, as in the command (`../logs`, `flight_{{run_index}}.bin`;
                        a relative folder is counted from where the program starts). Missing: the run's own folder
    recordings[]      what was recorded, kept on the study: {id, run, folder, table, values, scenario, of: {round, run_id}, state,
                      reason, result, before, same_as_before, files: [{path, size, kind, opens}], when}

plan() says which runs a choice is; run() runs them (each in `stat/<study>/recorded_<n>/run_<k>`), start() in the background;
status() / stop(); choose_file() makes the pattern from a file the user showed; per_row() is each run's recording for a table."""
from __future__ import annotations

import concurrent.futures as cf
import copy
import datetime
import json
import math
import os
import re
import shutil
import threading
import time
from contextlib import nullcontext
from dataclasses import dataclass, field, replace
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
import pandas as pd

from svcore import command_reader
from svcore import launcher as L
from svcore import placeholders as ph
from svcore import study as studies
from svcore import study_lock, sweeps_common
from svcore.atomic import atomic_write
from svcore.launch import jobs, outside

KEY = "recordings"
MANY = 20                        # more than this is asked: never a whole round by mistake
FILES = 50                       # files kept of one run
SEARCH = ".search.json"          # in the folder of a search's runs while it is not cleared: {study}
USED = "numbers_used"            # the highest run number given to a run that is no round's and is not kept as a recording
SAME = 1e-6                      # a result is the same within this (of the value)
Scenarios = Union[str, Sequence[Dict[str, Any]]]

TEXTS = {
    "no_record": "Say first what makes the program record: a value it reads (record = 1 in ../model/config.xml) or words of its command (-record).",
    "not_here": "Runs with a recording go on this PC; this study's runs are sent by a launcher or a wrapper.",
    "not_sent": "The command does not send names and values ({{{{param_pairs}}}}), so {name} would not reach the program: give the words that make it record instead.",
    "is_input": "{name} is a column of the study already: what makes the program record is not one.",
    "nothing": "No combination was chosen.",
    "no_columns": "The combination {values} says no value for {columns}.",
    "many": "{count} runs with a recording: that is a lot of large files. Say it is meant.",
    "running": "The study's runs are going: record when they end.",
    "recording": "Runs of a chosen few (with a recording, or *Why are they different?*) are going: wait for them, or stop them.",
    "no_recording": "The study has no recording '{id}'.",
    "no_file": "There is no file {path}.",
    "none_written": "The program wrote no recording here ({folder}).",
}


class RecordError(L.LauncherError):
    """What cannot be recorded, or not yet. `code`, `info`: for the page and an agent."""

    def __init__(self, code: str, **args: Any) -> None:
        super().__init__(TEXTS[code].format(**args))
        self.code, self.info = code, args


# ------------------------------------------------------------------ what makes the program record

def _number(text: str) -> Any:
    try:
        return _plain(float(text)) if math.isfinite(float(text)) else text
    except ValueError:
        return text


def settings(s: studies.Study) -> Optional[Dict[str, Any]]:
    """`launcher.record` read safely; None: not said yet."""
    r = s.launcher.extra.get("record")
    if not isinstance(r, dict):
        return None
    name, words = str(r.get("name") or "").strip(), r.get("words")
    words = [str(w) for w in words] if isinstance(words, list) else L.ph_split(words) if isinstance(words, str) else []
    if not name and not words:
        return None
    file, value = str(r.get("file") or "").strip(), r.get("value", 1)
    one = command_reader.one_value(name) if name and not file else None
    if one:                                          # V2: `../model/config.xml:record 1` written as the name
        name, file = one["name"], one["file"]
        value = value if one["value"] is None else _number(one["value"])
    return {"name": name, "value": value, "file": file, "words": [] if name else words,
            "folder": str(r.get("folder") or "").strip(), "pattern": str(r.get("pattern") or "").strip()}


NOT_RECORDING = {"name": "", "value": 1, "file": "", "words": [], "folder": "", "pattern": ""}


def refuse(s: studies.Study, record: bool = True) -> Dict[str, Any]:
    """record=False: the runs are made again for their results only (svcore/which_input.py) - nothing has to say how the
    program records; where they can run is the same."""
    r = settings(s) if record else dict(NOT_RECORDING)
    if r is None:
        raise RecordError("no_record")
    if not L.workers(s) or s.launcher.run_as == "wrapper":
        raise RecordError("not_here")
    if r["name"]:
        if "param_pairs" not in {n for a in s.launcher.submit or [] for n in ph.names(a)}:
            raise RecordError("not_sent", name=r["name"])
        own = {c for t in s.tables for c in (*t.rename, *t.rename.values())}
        if r["name"] in own | {p.name for p in s.shared} | set(s.search.params) | {c for t in s.tables for c in sweeps_common.said_inputs(s, t)}:
            raise RecordError("is_input", name=r["name"])
    L.refuse_one_place(s)
    p = L.program_file(s)
    if p and p["found"] is False:
        raise L.NoProgram(p["path"])
    return r


# ------------------------------------------------------------------ which runs

@dataclass
class Run:
    """One combination in one scenario: what is sent, and the counted run it is compared with."""
    table: str
    sent: Dict[str, Any]                             # by the program's own names
    values: Dict[str, Any]                           # the inputs, by the study's names
    scenario: Dict[str, Any]
    of: Optional[Dict[str, Any]] = None              # {round, run_id}
    before: Dict[str, Any] = field(default_factory=dict)

    def said(self) -> Dict[str, Any]:
        return {"table": self.table, "values": self.values, "scenario": self.scenario, "of": self.of, "before": self.before}


def _plain(v: Any) -> Any:
    v = v.item() if hasattr(v, "item") else v
    if isinstance(v, float):
        return None if not math.isfinite(v) else int(v) if v.is_integer() and abs(v) < 1e15 else v
    return v


def _where(df: pd.DataFrame, want: Dict[str, Any]) -> np.ndarray:
    keep = np.ones(len(df), dtype=bool)
    for c, v in want.items():
        keep &= sweeps_common.same_value(df[c], v) if c in df.columns else False
    return keep


def _badness(td: sweeps_common.TableData) -> np.ndarray:
    """Per row, larger is worse: the goal, else how far it is from the limits."""
    spec, df = td.spec, td.df
    try:
        if spec.objective.expr.strip():
            v = np.asarray(sweeps_common._eval(df, spec.objective.expr, "Objective"), dtype=float)
            return np.where(np.isfinite(v), v if spec.objective.sense != "max" else -v, np.inf)
        if spec.constraints:
            c = sweeps_common.check(df, spec.constraints)
            return np.where(c.ok, 0.0, 1.0 + np.nan_to_num(np.abs(c.by), nan=0.0))
    except sweeps_common.StudyError:
        pass
    return np.zeros(len(df))


def plan(s: studies.Study, sets: Sequence[Dict[str, Any]] = (), scenarios: Scenarios = "worst", runs: Sequence[Dict[str, Any]] = (),
         table: str = "") -> List[Run]:
    """The runs of a choice. sets: combinations by their inputs; scenarios: `worst` (the one each is judged by), `all`, or the
    ones named; runs: counted runs by {round, run_id} (or {run_index}) as they were. A combination that was never run has
    no worst: every scenario of the study. Twice the same: once."""
    if not s.tables:
        raise RecordError("nothing")
    t = next((x for x in s.tables if x.id == table), s.tables[0])
    try:
        td: Optional[sweeps_common.TableData] = next(x for x in sweeps_common.load_tables(s) if x.spec.id == t.id)
    except (sweeps_common.StudyError, OSError, ValueError):
        td = None
    sent = {(r.round, p.run_id): p for r in s.history for p in r.proposals if p.table == t.id}
    own = {c: o for o, c in t.rename.items()}
    inputs = td.shared + td.local if td else [p.name for p in s.shared] or list(s.search.params)
    held = td.scenarios if td else []
    judged = sweeps_common.judged_columns(t, td.df) if td else []
    fill = sweeps_common.table_fill(t)
    out: List[Run] = []

    def of_row(i: int) -> Run:
        assert td is not None
        row = td.df.iloc[i]
        k, rid = _plain(row.get("round")), str(row.get("run_id") or "")
        p = sent.get((k, rid))
        cols = [*inputs, *held, *td.mc]
        vals = {own.get(c, c): _plain(row[c]) for c in cols if c in td.df.columns and _plain(row[c]) is not None}
        if p is not None:                            # as it was sent; an input added since: its value then
            vals = {**{own.get(c, c): v for c, v in fill.items()}, **vals, **p.values}
        rows = td.df.loc[(td.df["run_id"].astype(str) == rid) & (td.df["round"] == row["round"])] if p is not None else td.df.iloc[[i]]
        return Run(t.id, vals, {c: _plain(row[c]) for c in inputs}, {c: _plain(row[c]) for c in [*held, *td.mc] if c in td.df.columns},
                   {"round": k, "run_id": rid} if p is not None else None, _results(rows, judged))
    for x in runs:
        rid = x.get("run_id") or next((p.run_id for p in sent.values() if studies.run_index(p) == x.get("run_index")), None)
        hit: Any = np.flatnonzero((td.df["run_id"].astype(str) == str(rid)).to_numpy()) if td is not None and rid and "run_id" in td.df.columns else []
        if not len(hit):
            raise RecordError("no_recording", id=str(x.get("run_id") or x.get("run_index")))
        out.append(of_row(int(hit[0])))
    assumed = {c: v for c, v in studies.by_column(s, "assumed").items() if c in held}
    worse = _badness(td) if td is not None and len(sets) else np.zeros(0)
    for given in sets:
        want = {c: v for c, v in given.items() if c in inputs}
        lack = [c for c in inputs if c not in want]
        if lack:
            raise RecordError("no_columns", values=", ".join(f"{k} {v}" for k, v in given.items()) or "-", columns=", ".join(lack))
        at = np.flatnonzero(_where(td.df, want)) if td is not None else np.zeros(0, dtype=int)
        if td is not None and assumed and scenarios in ("worst", "all"):      # judged with the assumption as it is (T3.1): so recorded
            now = at[_where(td.df.iloc[at], assumed)]
            at = now if len(now) else at
        named = None if isinstance(scenarios, str) else [dict(x) for x in scenarios]
        if named is None and len(at):
            by: Dict[Tuple[Any, ...], int] = {}
            assert td is not None
            for i in at[np.argsort(-worse[at], kind="stable")]:          # the worst first
                by.setdefault(tuple(_plain(td.df[c].iloc[i]) for c in held), int(i))
            picked = list(by.values())
            out += [of_row(i) for i in (picked[:1] if scenarios == "worst" else sorted(picked))]
            continue
        for sc in named if named is not None else _scenarios(s, t, td, held):
            here = at[_where(td.df.iloc[at], sc)] if td is not None and len(at) else []
            if len(here):
                out.append(of_row(int(here[np.argmax(worse[here])])))
            else:
                out.append(Run(t.id, {own.get(c, c): v for c, v in {**want, **sc}.items()}, want, sc))
    seen: Dict[str, Run] = {}
    for r in out:
        seen.setdefault(json.dumps(r.sent, sort_keys=True, default=str), r)
    return list(seen.values())


def _scenarios(s: studies.Study, t: studies.TableSpec, td: Optional[sweeps_common.TableData], held: Sequence[str]) -> List[Dict[str, Any]]:
    """Every scenario of the study: those its runs met, else those it declares."""
    if td is not None and held:
        return [{c: _plain(v) for c, v in x.items()} for x in td.df[list(held)].drop_duplicates().to_dict("records")]
    import itertools
    start = s.start_plan()
    decl = (start.scenarios if start else {}).get(t.id) or {}
    cols = [c for c, v in decl.items() if v]
    return [dict(zip(cols, x)) for x in itertools.product(*(decl[c] for c in cols))]


def _results(df: pd.DataFrame, judged: Sequence[str]) -> Dict[str, Any]:
    out = {}
    for c in judged:
        if c in df.columns:
            v = pd.to_numeric(df[c], errors="coerce").mean()             # (a run of several rows: its samples together)
            out[c] = None if v != v else float(v)
    return out


# ------------------------------------------------------------------ running them

@dataclass
class Job:
    study: str
    folder: str                                      # recorded_<n>, a full path
    runs: List[Dict[str, Any]]
    stop: threading.Event
    thread: Optional[threading.Thread] = None
    error: str = ""
    ended: bool = False
    turns: Optional[jobs.Aside] = None               # a slot of the computer for each run
    keep: bool = True                                # False: not listed among the study's recordings
    record: bool = True                              # False: for their results only, and not kept as recordings
    begun: threading.Event = field(default_factory=threading.Event)
    search: bool = False                             # of a search (svcore/which_input.py): its folder says so until the search clears it


_JOBS: Dict[str, Job] = {}


def _key(s: studies.Study) -> str:
    return os.path.normcase(os.path.abspath(s.path))


def running(s: studies.Study) -> bool:
    j = _JOBS.get(_key(s)) if s.path else None
    return j is not None and not j.ended


def status(s: studies.Study) -> Optional[Dict[str, Any]]:
    """The runs going now, or the last ones of this session: {running, folder, count, done, failed, waiting, runs, error}."""
    j = _JOBS.get(_key(s)) if s.path else None
    if j is None:
        return None
    n = {k: sum(r["state"] == k for r in j.runs) for k in ("done", "failed", "running", "waiting", "stopped")}
    return {"running": not j.ended, "record": j.record, "folder": L._rel(s, j.folder), "count": len(j.runs), **{k: v for k, v in n.items() if k != "running"},
            "going": n["running"], "runs": [dict(r) for r in j.runs], "error": j.error}


def stop(s: studies.Study) -> bool:
    j = _JOBS.get(_key(s)) if s.path else None
    if j is None or j.ended:
        return False
    j.stop.set()

    def end() -> None:                               # again until all have ended: one may just have been starting
        while not j.ended:
            for proc in list(L._PROCS.get(j.folder, {}).values()):
                L._end(proc)
            time.sleep(0.2)
    threading.Thread(target=end, daemon=True, name="sweep-record-end").start()
    return True


def kept(s: studies.Study) -> List[Dict[str, Any]]:
    v = s.extra.get(KEY)
    return [x for x in v if isinstance(x, dict) and x.get("id")] if isinstance(v, list) else []


def look(s: studies.Study) -> List[Dict[str, Any]]:
    """The recordings kept on the study, as the disk has them now: a file that is gone says so (`gone`)."""
    out = []
    for x in kept(s):
        files = [{**f, **({} if os.path.isfile(_full(s, f["path"])) else {"gone": True})} for f in x.get("files") or []]
        out.append({**x, "files": files})
    return out


def _full(s: studies.Study, path: str) -> str:
    return os.path.normpath(path if os.path.isabs(path) else os.path.join(s.folder, path))


def start(s: studies.Study, runs: List[Run], many: bool = False) -> Dict[str, Any]:
    """run() in the background; returns the status. What refuses it is said here, not in the thread."""
    job = _job(s, runs, many)
    job.thread = threading.Thread(target=_go, args=(s, runs, job), daemon=True, name="sweep-record")
    job.thread.start()
    job.begun.wait(20)                               # it holds the study, or was refused: a round asked right after hears of it
    if job.ended and job.error and all(r["state"] == "waiting" for r in job.runs):
        raise L.LauncherError(job.error)
    return status(s) or {}


def run(s: studies.Study, runs: List[Run], many: bool = False, on_done: Optional[Callable[[Dict[str, Any]], None]] = None,
        record: bool = True, fresh: bool = False, turns: Optional[jobs.Aside] = None, keep: bool = True, stop: Optional[threading.Event] = None) -> List[Dict[str, Any]]:
    """The runs, one after another or as many at once as the study runs here; returns what was kept of each.
    record=False: they need not record, and nothing is kept on the study - what each gave is returned, in the order asked;
    keep=False: nothing is kept either, whether they record or not.
    fresh=True: numbers no run of the study has had - a program may keep what it gave by {{run_index}}.
    stop: the caller's own, heard also when it was set before the runs were ready."""
    job = _job(s, runs, many, record, fresh, stop)
    job.turns, job.keep = turns, keep and record
    got: List[Dict[str, Any]] = []

    def done(x: Dict[str, Any]) -> None:
        got.append(x)
        if on_done is not None:
            on_done(x)
    _go(s, runs, job, done)
    if job.error:
        raise L.LauncherError(job.error)
    if not job.keep:
        return sorted(got, key=lambda x: int(x["run"]))
    ids = {r["id"] for r in job.runs}
    return [x for x in look(studies.load(s.path)) if x["id"] in ids]


def _job(s: studies.Study, runs: List[Run], many: bool, record: bool = True, fresh: bool = False, stop: Optional[threading.Event] = None) -> Job:
    from svcore import loop, which_input
    if not s.path:
        raise L.LauncherError("Save the study first: the runs need its folder.")
    refuse(s, record)
    if not runs:
        raise RecordError("nothing")
    if len(runs) > MANY and not many:
        raise RecordError("many", count=len(runs))
    if running(s) or not fresh and which_input.running(s):          # (a search, between two of its batches)
        raise RecordError("recording")
    if loop.busy(s) or L.running(s):
        raise RecordError("running")
    loop.refuse_other(s)
    base = os.path.join(s.folder, "stat", L.study_slug(s))
    named = "why" if fresh else "recorded"           # (a search's folders are its own: it deletes them)
    n = 1 + max([int(m[1]) for x in (os.listdir(base) if os.path.isdir(base) else []) if (m := re.fullmatch(named + r"_(\d+)", x))]
                + [int(m[1]) for x in ([] if fresh else kept(s)) if (m := re.match(r"(\d+)/", str(x["id"])))], default=0)
    folder = os.path.abspath(os.path.join(base, f"{named}_{n}"))
    k = _next_number(s, len(runs), fresh)
    job = Job(s.path, folder, [{"id": f"{n}/{k + i}", "run": k + i, "state": "waiting", **r.said()} for i, r in enumerate(runs)], stop or threading.Event(),
              record=record, search=fresh)
    _JOBS[_key(s)] = job
    return job


def _next_number(s: studies.Study, count: int, fresh: bool) -> int:
    """Their own numbers, on over the presses: a program that writes `flight_<number>` in one folder never writes over an
    earlier recording. fresh: above the rounds' too, and said on the study, so the next ones go on from there."""
    with study_lock.writing(s.path):
        now = studies.load(s.path)
        had = [int(x.get("run") or 0) for x in kept(now)] + [int(now.extra.get(USED) or 0)]
        if fresh:
            had += [studies.run_index(p) or 0 for r in now.history for p in r.proposals]
        k = 1 + max(had, default=0)
        if fresh:
            now.extra[USED] = k + count - 1
            studies.save(now)
    return k


def _go(s: studies.Study, runs: List[Run], job: Job, on_done: Optional[Callable[[Dict[str, Any]], None]] = None) -> None:
    from svcore import loop
    try:
        with loop.runner(s):
            job.begun.set()
            ended = threading.Event()

            def hear() -> None:                      # a stop asked by another program (study-stop), or by the loop's own button
                while not ended.wait(0.5):
                    if loop._STOP.get(loop._key(s)):
                        stop(s)
                        return
            threading.Thread(target=hear, daemon=True, name="sweep-record-stop").start()
            try:
                _all(s, runs, job, on_done)
            finally:
                ended.set()
    except Exception as e:       # noqa: BLE001 - shown in the panel, not lost in a thread
        job.error = str(e)
    finally:
        L._STOPS.pop(job.folder, None)
        job.ended = True
        job.begun.set()


def _copy(s: studies.Study, how: Dict[str, Any], r: Run, k: int, folder: str) -> Tuple[studies.Study, studies.Round, studies.Proposal]:
    """The study as it sends this one run: a round of it alone, in its own folder - nothing of the study's own changes."""
    p = studies.Proposal(run_id=f"rec{k}", table=r.table, values=dict(r.sent), reason="manual", state="pending", extra={"run_index": k})
    at = L._rel(s, folder)
    rnd = studies.Round(round=1, date="", folder=at, proposals=[p], extra={})
    lch = s.launcher
    more = {"_recording": [(how["file"] + ":" if how["file"] else "") + how["name"], how["value"]]} if how["name"] else {}
    # how many pairs follow, typed as a number (`glider.py 4 {{param_pairs}}`): one more follows now
    submit, pairs = list(lch.submit or []), len(L.param_pairs(s, p)) // 2
    for i, w in enumerate(submit[1:], 1):
        if more and "param_pairs" in ph.names(w) and submit[i - 1].strip() == str(pairs):
            submit[i - 1] = "{{param_count}}"
    res = replace(lch.results, extra={**lch.results.extra, "dir": at, "pattern": L.results_settings(s)["pattern"], "clean": "never"})
    c = replace(s, history=[rnd], launcher=replace(lch, submit=[*submit, *how["words"]], results=res, extra={**copy.deepcopy(lch.extra), **more}))
    return c, rnd, p


KEEP_ALL = 200_000_000                    # bytes of the study's result files copied aside whole; more: those a run sent again may write over


class _Earlier:
    """The study's own result files while runs are sent again: a program that names its files by itself (by its inputs, or in one folder of its own) writes
    over the earlier run's. They are copied aside first (`old_<date-time>/`, there also if the power goes); what a run wrote in their folder goes to its own
    folder, and the earlier file back in its place - the study's result is still the run of the round (L2)."""

    def __init__(self, s: studies.Study, runs: Sequence[Run], numbers: Sequence[int], alone: bool, dirs: Optional[Sequence[str]] = None) -> None:
        self.s, self.lock, self.alone = s, threading.Lock(), alone
        self.dirs = list(dirs) if dirs is not None else sorted({L.read_dir(s, t.id, r.round) for r in s.history for t in s.tables}) if L.results_settings(s)["dir"] else []
        files = [(d, f) for d in self.dirs if os.path.isdir(d) for f in L._result_files(s, d)]
        self.was = {f: L._stat(f) for _d, f in files}
        if sum(x[0] for x in self.was.values()) > KEEP_ALL:
            ran = {(x.of or {}).get("run_id") for x in runs}             # (a try: `of` says the run it tries)
            mine = {os.path.abspath(_full(s, y["result"])) for r in s.history for y in L.status(s, r.round, collect=False, save=False)["runs"] if y["result"] and y["run_id"] in ran}
            told = [re.compile(rf"(?<!\d)0*{k}(?!\d)") for k in numbers]
            files = [(d, f) for d, f in files if os.path.abspath(f) in mine or any(p.search(os.path.basename(f)) for p in told)]
        pairs = [p for d in self.dirs for p in L._aside([f for x, f in files if x == d], d)]
        L._move_aside(pairs, copy=True)
        self.copy = dict(pairs)

    def take(self, at: str, r: Optional[Run] = None, but: Sequence[str] = ()) -> List[str]:
        """What was written in the results' folders since, moved to `at` - of run r only: not a file whose own inputs are another's."""
        out = []
        with self.lock:
            for d in self.dirs:
                for f in L._result_files(self.s, d) if os.path.isdir(d) else []:
                    if f in but or L._inside(at, d) or self.was.get(f) == L._stat(f) or r is not None and not self._of(f, r):
                        continue
                    to = os.path.join(at, os.path.basename(f))
                    if f in self.was and f not in self.copy or os.path.exists(to):
                        continue
                    os.makedirs(at, exist_ok=True)
                    shutil.move(f, to)
                    if f in self.copy:
                        shutil.copy2(self.copy[f], f)
                        self.was[f] = L._stat(f)
                    out.append(to)
        return out

    def landed(self, at: str, r: Run) -> bool:
        return any(self.was.get(f) != L._stat(f) and self._of(f, r) for d in self.dirs if os.path.isdir(d) and not L._inside(at, d) for f in L._result_files(self.s, d))

    def _of(self, f: str, r: Run) -> bool:
        try:
            df = L.read_small_csvs([f]) if f.lower().endswith((".csv", ".txt", ".tsv")) else pd.DataFrame()
        except (OSError, ValueError):
            return False
        said = [c for c in r.sent if c in df.columns]
        if df.empty or not said:                     # (another run may be writing it now, or it says no input: whose it is is known only when one ran)
            return self.alone and not df.empty
        return all(bool(sweeps_common.same_value(df[c], r.sent[c]).all()) for c in said)

    def close(self, folder: str) -> None:
        self.take(folder)
        if all(os.path.isfile(f) and L._stat(f)[0] == L._stat(to)[0] for f, to in self.copy.items()):       # every one is back: the copies have done their part
            for to in self.copy.values():
                _gone(to)
            for top in sorted({os.path.dirname(to) for to in self.copy.values()}, key=len, reverse=True):
                while os.path.basename(top) and "old_" in top:
                    try:
                        os.rmdir(top)
                    except OSError:
                        break
                    top = os.path.dirname(top)


def _all(s: studies.Study, runs: List[Run], job: Job, on_done: Optional[Callable[[Dict[str, Any]], None]]) -> None:
    how = refuse(s, job.record)
    folder = job.folder
    os.makedirs(folder)
    if job.search:
        atomic_write(os.path.join(folder, SEARCH), json.dumps({"study": os.path.basename(s.path)}))
    L._STOPS[folder] = job.stop
    cfg = {**L.run_settings(s), "then": "continue", "keep": True}
    num = L.by_number(s)
    todo, numbers = [], {}                           # type: List[Any], Dict[str, Dict[str, str]]
    for r, x in zip(runs, job.runs):
        k = x["run"]
        at = os.path.join(folder, f"run_{k}")
        c, rnd, p = _copy(s, how, r, k, at)
        os.makedirs(L.read_dir(c, r.table, 1), exist_ok=True)
        L.write_params(c, rnd)
        cmd = L.commands_of(c, rnd, [p])
        if cmd["problems"]:
            raise L.LauncherError(" ".join(cmd["problems"]))
        one = cmd["runs"][0]
        if one["numbers"]:
            numbers.setdefault(one["numbers"]["file"], {})[one["numbers"]["key"]] = one["numbers"]["value"]
        todo.append((r, x, c, at, one))
    was = {f: _bytes(f) for f in numbers}
    if num and numbers:
        L.write_numbers(numbers, num["format"], keep=True)
    # one name for every run's recording, in one folder: one at a time, each taken into its run's folder before the next
    shared = bool(how["pattern"]) and not _varies(how)
    earlier = _Earlier(s, runs, [x["run"] for x in job.runs], shared or len(runs) == 1 or (L.workers(s) or 1) == 1)
    try:
        with cf.ThreadPoolExecutor(max_workers=1 if shared else L.workers(s) or 1) as ex:
            futs = [ex.submit(_one, s, how, shared, cfg, job, earlier, *x) for x in todo]
            for f in cf.as_completed(futs):
                got = f.result()
                if job.keep:
                    _keep(s, got)
                if on_done is not None:
                    on_done(got)
    finally:
        earlier.close(folder)
        for name, old in was.items():                # a round's own file is put back
            if old is None:
                _gone(name)
            else:
                atomic_write(name, old)


def _bytes(f: str) -> Optional[bytes]:
    try:
        with open(f, "rb") as fh:
            return fh.read()
    except OSError:
        return None


def _gone(f: str) -> None:
    try:
        os.remove(f)
    except OSError:
        pass


def _varies(how: Dict[str, Any]) -> bool:
    return bool({"run_index", "run_id", "results_dir", "results_file", "params_file"} & set(ph.names(how["folder"] + " " + how["pattern"]))
                or set(ph.names(how["pattern"] + how["folder"])) - {"study_dir", "program_dir", "round", "table", "study"})


def _one(s: studies.Study, how: Dict[str, Any], shared: bool, cfg: Dict[str, Any], job: Job, earlier: _Earlier, r: Run, x: Dict[str, Any], c: studies.Study, at: str,
         one: Dict[str, Any]) -> Dict[str, Any]:
    k, key = x["run"], f"run_{x['run']}"
    home = [at] + ([os.path.join(job.folder, "work", key)] if cfg["per_run"] else [])
    place = _place(s, how, r, k, at, one["cwd"])
    before = {f: L._stat(f) for d in home for f in _under(d)}
    old = {f: L._stat(f) for f in _named(place, k)} if place else {}
    with job.turns.slot(job.stop) if job.turns else nullcontext():
        x.update(state="running", started=time.time())
        code = L._attempts(one["command"], job.folder, os.path.join(at, "submit.log"), key, cfg, job.stop, one["cwd"])
    # its result may land after it has exited (a child of it writes it): waited for as a round's is - what comes later than that would be taken for the round's
    end = time.time() + L.ARRIVE_S
    while code == 0 and time.time() < end and not job.stop.is_set() and not (
            earlier.landed(at, r) or any(before.get(f) != L._stat(f) for d in home for f in _under(d))):
        time.sleep(.2)
    wrote = [f for d in home for f in _under(d) if before.get(f) != L._stat(f)]
    found: List[str] = []
    if place:
        found = [f for f in _named(place, k) if old.get(f) != L._stat(f)]
        if shared:
            found = [shutil.move(f, os.path.join(at, os.path.basename(f))) for f in found]
    wrote += earlier.take(at, r, found)
    result_file, now = _result(c, r, wrote)
    if not place:
        found = [f for f in wrote if f != result_file]
    out: Dict[str, Any] = {"id": x["id"], "run": k, "folder": L._rel(s, at), **r.said(), "result": now,
                           "same_as_before": _same(r.before, now), "files": _files(s, found), "when": datetime.datetime.now().isoformat(timespec="seconds"),
                           "exit": code, "state": "done", "reason": None}
    if code == L.STOPPED:
        out.update(state="stopped", reason={"code": "stopped", "text": "stopped before it ended."})
    elif code == L.TIMED_OUT:
        out.update(state="failed", reason={"code": "time_limit", "limit_s": cfg["timeout"], "text": f"longer than its time limit ({cfg['timeout']:g} s)."})
    elif code != 0 and not (now and out["files"]):
        whole = L._last_said(L.run_log(at, key), short=False)
        said = whole[:200]
        out.update(state="failed", reason={"code": "exit", "exit": code, "said": said, "text": said or f"the program ended with exit code {code}.",
                                             **({**start, "text": whole} if (start := outside.never_started(whole)) else {})})
    elif not out["files"]:                           # it ran; where it writes is not known yet: *Choose the file*
        where = os.path.dirname(place[0]) if place else at
        out["reason"] = {"code": "none_written", "folder": L._rel(s, where), "text": TEXTS["none_written"].format(folder=L._rel(s, where))}
    x.update({a: out[a] for a in ("state", "reason", "result", "same_as_before", "files")}, seconds=round(time.time() - x["started"], 1))
    return out


def _under(d: str) -> List[str]:
    out = [os.path.join(b, f) for b, dirs, fs in os.walk(d) for f in fs
           if os.path.relpath(b, d).split(os.sep)[0] != "logs" and f not in ("submit.log", L.MARK)]
    return sorted(out)


def _place(s: studies.Study, how: Dict[str, Any], r: Run, k: int, at: str, cwd: str) -> Optional[Tuple[str, str]]:
    """(folder, name pattern as find_recordings reads it) of one run's recording; None: its own folder, whatever the name."""
    if not how["pattern"]:
        return None
    vals = {"study_dir": s.folder, "program_dir": L.program_dir(s), "study": L.study_slug(s), "results_dir": at, "round_dir": at, "round": 1,
            "table": r.table, "run_index": k, "run_id": f"rec{k}", **r.sent}
    vals = {a: v for a, v in vals.items() if v is not None}
    folder = ph.render(how["folder"], vals, "raw", "record.folder") if how["folder"] else at
    name = ph.render(how["pattern"], {**vals, "run_index": "{run_index}"}, "raw", "record.pattern").replace("\\", "/")
    head, _, name = name.rpartition("/")
    folder = os.path.join(folder, head.replace("{run_index}", str(k))) if head else folder
    folder = folder.replace("\\", os.sep) if os.sep == "/" else folder
    return os.path.normpath(folder if os.path.isabs(folder) else os.path.join(cwd, folder)), name


def _named(place: Tuple[str, str], k: int) -> List[str]:
    """The mechanism that finds a set's recordings (sweep/recordings.py), asked for this one run."""
    from svcore.sweep.recordings import RecordingsError, find_recordings
    try:
        got, _wanted = find_recordings(pd.DataFrame({"run_index": [k]}), "run_index", place[0], place[1])
    except RecordingsError:                          # the folder is made by the run
        return []
    return [f for f in got if f]


def _result(c: studies.Study, r: Run, wrote: List[str]) -> Tuple[Optional[str], Dict[str, Any]]:
    """The run's result file and what it says of the judged columns - told from a recording of the same ending by its
    columns, and by being the shorter one."""
    t = next(x for x in c.tables if x.id == r.table)
    d = L.read_dir(c, r.table, 1)
    names = {f for f in L._result_files(c, d)}
    outs = {x for x, role in t.roles.items() if role == "output"} | set(r.before)
    best: Optional[Tuple[int, int, str, pd.DataFrame]] = None
    for f in wrote:
        if f not in names:
            continue
        try:
            df = L._plain_names(c, L.read_small_csvs([f])) if f.lower().endswith((".csv", ".txt", ".tsv")) else None
        except (OSError, ValueError):
            continue
        if df is None or df.empty:
            continue
        df = df.rename(columns=t.rename)
        have = len(outs & set(map(str, df.columns)))
        if have and (best is None or (-have, len(df)) < best[:2]):
            best = (-have, len(df), f, df)
    if best is None:
        return None, {}
    judged = list(r.before) or sweeps_common.judged_columns(t, best[3])
    return best[2], _results(best[3], judged)


def _same(before: Dict[str, Any], now: Dict[str, Any]) -> Optional[bool]:
    both = [(before[c], now[c]) for c in before if before[c] is not None and now.get(c) is not None]
    return all(abs(a - b) <= SAME * max(abs(a), abs(b), 1e-12) for a, b in both) if both else None


def _files(s: studies.Study, found: Sequence[str]) -> List[Dict[str, Any]]:
    """The kinds the app opens first, the largest first."""
    from svcore.summary import DATA_EXTS
    out = []
    for f in found:
        ext = os.path.splitext(f)[1].lower()
        out.append({"path": L._rel(s, f), "size": os.path.getsize(f), "kind": ext.lstrip("."), "opens": ext in DATA_EXTS})
    return sorted(out, key=lambda x: (not x["opens"], -int(str(x["size"]))))[:FILES]


def _keep(s: studies.Study, got: Dict[str, Any]) -> None:
    """Written into the study file as it is now - the page's edits meanwhile stay (E2)."""
    with study_lock.writing(s.path):
        now = studies.load(s.path)
        now.extra[KEY] = sorted([x for x in kept(now) if x["id"] != got["id"]] + [got], key=lambda x: int(x.get("run") or 0))
        studies.save(now)


# ------------------------------------------------------------------ a file shown by hand

def choose_file(study: Dict[str, Any], path: str, id: str, file: str) -> Dict[str, Any]:
    """*Choose the file*: this file is the recording of that run - and where the others' are, by the same pattern (the run's
    number in its name). {study, record: {folder, pattern}, found: the ids that have a file now, one_name: the name says no
    number - every run writes over it, so from now on they run one at a time}. Nothing is written."""
    s = studies.loads(json.dumps(study), os.path.abspath(path) if path else "")
    x = next((r for r in kept(s) if r["id"] == id), None)
    if x is None:
        raise RecordError("no_recording", id=id)
    full = _full(s, file)
    if not os.path.isfile(full):
        raise RecordError("no_file", path=file)
    k, at = int(x["run"]), _full(s, x["folder"])
    whole = re.compile(rf"(?<!\d)0*{k}(?!\d)")
    name = os.path.basename(full)
    pattern = whole.sub("{{run_index}}", name, count=1) if not re.search(rf"(?<!\d)0+{k}(?!\d)", name) else whole.sub("*{{run_index}}", name, count=1)
    if L._inside(full, at):
        folder, pattern = "", os.path.relpath(os.path.join(os.path.dirname(full), pattern), at).replace(os.sep, "/")
    else:
        start_ = L.program_dir(s) or at
        try:
            folder = os.path.relpath(os.path.dirname(full), start_).replace(os.sep, "/")
        except ValueError:                           # another drive
            folder = os.path.dirname(full)
        if folder.count("../") > 3:
            folder = os.path.dirname(full).replace(os.sep, "/")
    d = copy.deepcopy(study)
    rec = {**((d.get("launcher") or {}).get("record") or {}), "folder": folder, "pattern": pattern}
    d.setdefault("launcher", {})["record"] = rec
    how = {"folder": folder, "pattern": pattern}
    found = []
    for r in d.get(KEY) or []:
        if not isinstance(r, dict) or not r.get("id"):
            continue
        if r["id"] == id:
            r["files"] = _files(s, [full]) + [f for f in r.get("files") or [] if _full(s, f["path"]) != full]
        elif not r.get("files") and _varies(how):
            home = _full(s, r["folder"])
            place = _place(s, how, Run(r.get("table") or "", {}, {}, {}), int(r["run"]), home, L.program_dir(s) or home)
            r["files"] = _files(s, _named(place, int(r["run"]))) if place else []
        if r.get("files"):
            found.append(r["id"])
            if (r.get("reason") or {}).get("code") == "none_written":
                r["reason"] = None
    return {"study": d, "record": {"folder": folder, "pattern": pattern}, "found": found, "one_name": not _varies(how)}


# ------------------------------------------------------------------ beside a table's rows

def per_row(s: studies.Study, t: studies.TableSpec, df: pd.DataFrame, full: bool = False) -> List[Optional[str]]:
    """Each row's recording (the newest that is there), by the counted run it repeats, else by the values it was run with;
    relative to the study, full: as a full path."""
    by_run: Dict[Tuple[Any, str], str] = {}
    by_values: List[Tuple[Dict[str, Any], str]] = []
    for x in look(s):
        f = next((f["path"] for f in x["files"] if f.get("opens") and not f.get("gone")), None) or next((f["path"] for f in x["files"] if not f.get("gone")), None)
        if x.get("table") not in (None, "", t.id) or f is None:
            continue
        f = _full(s, f) if full else f
        of = x.get("of") or {}
        if of.get("run_id"):
            by_run[(of.get("round"), str(of["run_id"]))] = f
        else:
            by_values.append(({**x.get("values", {}), **x.get("scenario", {})}, f))
    out: List[Optional[str]] = [None] * len(df)
    if by_run and "run_id" in df.columns:
        rounds = pd.to_numeric(df["round"], errors="coerce").tolist() if "round" in df.columns else [None] * len(df)
        out = [by_run.get((int(k), str(i)) if k == k and k is not None else (None, "")) for k, i in zip(rounds, df["run_id"])]
    own = {c: o for o, c in t.rename.items()}
    for vals, f in by_values:
        want = {c if c in df.columns else own.get(c, c): v for c, v in vals.items()}
        for i in np.flatnonzero(_where(df, want)):
            out[int(i)] = out[int(i)] or f
    return out


def add_column(s: studies.Study, t: studies.TableSpec, df: pd.DataFrame) -> pd.DataFrame:
    """An exported table with a `recording` column - only when a row of it has one."""
    if not kept(s):
        return df
    got = per_row(s, t, df)
    return df.assign(recording=got) if any(got) else df
