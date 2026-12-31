"""*Which input did it?* - two runs of one study gave different results: run mixtures of the two and see which input carries the gap.

The rule and its runs are svcore/which_rule.py's. Here is the study's side: plan() / run() / start() / status() / stop(); the running
is svcore/recorded.py's, the answers are kept on the study (`why_different`). said() is an answer in words, English and Hebrew."""
from __future__ import annotations

import datetime
import hashlib
import json
import math
import os
import re
import shutil
import threading
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from svcore import launcher as L
from svcore import loop, recorded, study_lock, sweeps_common
from svcore import study as studies
from svcore.launch import jobs, pace
from svcore.which_rule import ERRORS, Design, Got, Stopped, WhyError, _same, design, investigate, key
from svcore.which_words import WORDS, number, said          # noqa: F401 - (WORDS, number: read here by the report and the command)

KEY = "why_different"
KEPT = 10                      # answers kept on a study


# ------------------------------------------------------------------ the study's two runs

@dataclass
class Plan:
    table: str
    output: str
    outputs: List[str]
    a: recorded.Run
    b: recorded.Run
    names: Dict[str, Optional[int]]             # run numbers, to say them
    values: Dict[str, Optional[float]]          # the output as recorded
    design: Design
    recordings: Dict[str, Optional[str]] = field(default_factory=dict)      # each run's own recording, when it has one
    scenarios: List[Dict[str, Any]] = field(default_factory=list)          # those both combinations ran in: a choice when several
    seeds: List[str] = field(default_factory=list)                         # the seed columns, by the study's names
    made_with: str = ""                                                    # of the program, the command and the values


def _outputs(t: studies.TableSpec, td: sweeps_common.TableData) -> List[str]:
    out = [*sweeps_common.judged_columns(t, td.df), *(c for c, r in td.roles.items() if r == "output")]
    goal = t.objective.expr.strip()
    return [*([goal] if goal and goal not in td.df.columns and sweeps_common.columns_in(goal, td.df) else []),
            *(c for c in dict.fromkeys(out) if c in td.df.columns)]


def _table(s: studies.Study, table: str) -> Tuple[studies.TableSpec, sweeps_common.TableData]:
    if not s.tables:
        raise recorded.RecordError("nothing")
    t = next((x for x in s.tables if x.id == table), s.tables[0])
    try:
        return t, next(x for x in sweeps_common.load_tables(s) if x.spec.id == t.id)
    except (sweeps_common.StudyError, OSError, ValueError) as e:
        raise L.LauncherError(str(e)) from None


def _numbers(s: studies.Study, t: studies.TableSpec) -> Dict[int, str]:
    return {k: p.run_id for r in s.history for p in r.proposals if p.table == t.id and (k := studies.run_index(p)) is not None}


def _columns(output: str, df: pd.DataFrame) -> List[str]:
    """What the output is read from: the column itself, or those of the goal's expression."""
    return [output] if output in df.columns else sweeps_common.columns_in(output, df)


def _of(output: str, means: Dict[str, Any]) -> Optional[float]:
    """The output of one run from its columns (each the mean of its rows): a column, or the goal's expression of them."""
    if output in means:
        v = means[output]
    else:
        try:
            v = sweeps_common._eval(pd.DataFrame([{k: x for k, x in means.items() if x is not None}]), output, "Objective")[0]
        except (sweeps_common.StudyError, ValueError, TypeError):
            return None
    return float(v) if isinstance(v, (int, float, np.floating, np.integer)) and math.isfinite(v) else None


def _value(td: sweeps_common.TableData, run_id: str, output: str) -> Optional[float]:
    rows = td.df[td.df["run_id"].astype(str) == run_id] if "run_id" in td.df.columns else td.df.iloc[0:0]
    return _of(output, recorded._results(rows, _columns(output, td.df))) if len(rows) else None


def _choose_output(t: studies.TableSpec, outputs: Sequence[str], asked: str) -> str:
    """The one asked for (an unknown name is refused); else the table's own goal."""
    if asked:
        if asked not in outputs:
            raise WhyError("unknown_output", output=asked, list=", ".join(outputs) or "-")
        return asked
    goal = t.objective.expr.strip()
    if goal in outputs:
        return goal
    if not outputs:
        raise WhyError("no_output")
    return outputs[0]


def pair(s: studies.Study, sets: Sequence[Dict[str, Any]], output: str = "", table: str = "",
         scenario: Optional[Dict[str, Any]] = None) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Two ticked combinations as two runs: in the scenario asked for, else the one (and seed) both ran where the output
    differs the most; none in common: each its worst. Also the scenarios both ran."""
    if len(sets) != 2:
        raise WhyError("two")
    t, td = _table(s, table)
    out_col = _choose_output(t, _outputs(t, td), output)
    inputs = td.shared + td.local
    held = [*td.scenarios, *td.mc]
    n = len(td.scenarios)
    rows = []
    for given in sets:
        want = {c: v for c, v in given.items() if c in inputs}
        at = np.flatnonzero(recorded._where(td.df, want)) if "run_id" in td.df.columns else np.zeros(0, dtype=int)
        by: Dict[Tuple[Any, ...], str] = {}
        for i in at:
            by.setdefault(tuple(recorded._plain(td.df[c].iloc[i]) for c in held), str(td.df["run_id"].iloc[i]))
        if not by:
            _none(s, t, want, given, out_col)
        rows.append(by)
    a, b = rows
    offered = list(dict.fromkeys(k[:n] for k in a if any(k[:n] == x[:n] for x in b))) if n else []
    if scenario:
        a, b = ({k: v for k, v in x.items() if all(str(k[i]) == str(scenario.get(c, k[i])) for i, c in enumerate(td.scenarios))} or x for x in (a, b))
    both = [k for k in a if k in b] or [k for k in a if any(k[:n] == x[:n] for x in b)]

    def gap(x: Tuple[Any, ...], y: Tuple[Any, ...]) -> float:
        va, vb = _value(td, a[x], out_col), _value(td, b[y], out_col)
        return -1.0 if va is None or vb is None else abs(vb - va)

    pairs = [(k, k) for k in both if k in b] or [(k, x) for k in both for x in b if k[:n] == x[:n]] or [(x, y) for x in a for y in b]
    x, y = max(pairs, key=lambda p: gap(*p))
    return [{"run_id": a[x]}, {"run_id": b[y]}], [dict(zip(td.scenarios, k)) for k in offered]


def _none(s: studies.Study, t: studies.TableSpec, want: Dict[str, Any], given: Dict[str, Any], output: str) -> None:
    """A combination with no row: its run gave nothing (say which run), or it never ran."""
    own = {c: o for o, c in t.rename.items()}
    for r in s.history:
        for p in r.proposals:
            if p.table == t.id and want and all(_same(recorded._plain(p.values.get(own.get(c, c))), recorded._plain(v)) for c, v in want.items()):
                raise WhyError("no_result", run=studies.run_index(p) or p.run_id, output=output)
    raise WhyError("no_run", run=", ".join(f"{k} {v}" for k, v in given.items()))


def plan(s: studies.Study, runs: Sequence[Dict[str, Any]] = (), sets: Sequence[Dict[str, Any]] = (), output: str = "", table: str = "",
         scenario: Optional[Dict[str, Any]] = None) -> Plan:
    """The search of two runs - `runs`: {run_index} or {round, run_id} of each; or `sets`: two combinations. Nothing runs."""
    offered: List[Dict[str, Any]] = []
    if sets:
        runs, offered = pair(s, sets, output, table, scenario)
    if len(runs) != 2:
        raise WhyError("two")
    found = None
    for tb in ([x for x in s.tables if x.id == table] or s.tables):
        numbers = _numbers(s, tb)
        ids: List[Any] = [x.get("run_id") or numbers.get(int(x.get("run_index") or -1)) for x in runs]
        if all(ids):
            found = tb, numbers, [str(i) for i in ids]
            break
    if found is None:
        missing = next((x for x in runs if not x.get("run_id") and int(x.get("run_index") or -1) not in _numbers(s, s.tables[0])), runs[0])
        raise WhyError("no_run", run=missing.get("run_index") or missing.get("run_id"))
    t, numbers, ids = found
    _t, td = _table(s, t.id)
    outputs = _outputs(t, td)
    out_col = _choose_output(t, outputs, output)
    at = {v: k for k, v in numbers.items()}
    names = {"a": at.get(ids[0]), "b": at.get(ids[1])}
    values = {"a": _value(td, ids[0], out_col), "b": _value(td, ids[1], out_col)}
    for side, rid in zip("ab", ids):                     # before anything else: a run that gave nothing has no row to read
        if values[side] is None:
            raise WhyError("no_result", run=names[side] or rid, output=out_col)
    a, b = (recorded.plan(s, runs=[{"run_id": i}], table=t.id)[0] for i in ids)
    own = {c: o for o, c in t.rename.items()}
    mc = [own.get(c, c) for c in td.mc]
    pool = sorted({recorded._plain(v) for c in td.mc for v in td.df[c].dropna()}, key=str)
    labels = {own.get(c, c): c for c in [*td.shared, *td.local, *td.scenarios, *td.mc]}
    links = {own.get(c, c): str(p.extra.get("link") or "") for c, p in s.search.params.items()}
    d = design(a.sent, b.sent, [own.get(c, c) for c in [*td.shared, *td.local, *td.scenarios]], links, mc, pool, labels)
    va, vb = values["a"], values["b"]
    assert va is not None and vb is not None
    if _same(va, vb):
        raise WhyError("same_result" if d.inputs else "same_run", output=out_col)
    rec: Dict[str, Optional[str]] = {}
    for side, rid in zip("ab", ids):
        rows = td.df[td.df["run_id"].astype(str) == rid]
        rec[side] = next((f for f in recorded.per_row(s, t, rows.head(1), full=True)), None) if recorded.kept(s) else None
    return Plan(t.id, out_col, outputs, a, b, names, values, d, rec, offered, list(td.mc), _made_with(s, a.sent, b.sent, va, vb))


def _made_with(s: studies.Study, a: Dict[str, Any], b: Dict[str, Any], va: float, vb: float) -> str:
    """A mark of what an answer stands on: the program's file, the command, what the two runs were sent and gave."""
    there = _program(s)
    program = b""
    if there:
        try:
            with open(there, "rb") as f:
                program = f.read()
        except OSError:
            pass
    return hashlib.sha1(program + key({"command": s.launcher.submit, "a": a, "b": b, "va": va, "vb": vb}).encode()).hexdigest()


def _program(s: studies.Study) -> str:
    """The file the study's command starts ("": none found)."""
    there = L.program_file(s)
    if not there or not there.get("found"):
        return ""
    return there["path"] if os.path.isabs(there["path"]) else os.path.join(L.program_dir(s) or s.folder, there["path"])


_STALE: Dict[Tuple[str, str], Tuple[Tuple[Any, ...], bool]] = {}     # (study, answer) -> (the files as they were, the verdict)


def _files_mark(s: studies.Study) -> Tuple[Any, ...]:
    """The study's file, its program and its tables as the disk has them: a change of any asks again."""
    def of(path: str) -> Tuple[str, int, int]:
        try:
            st = os.stat(path)
        except OSError:
            return path, 0, 0
        return path, st.st_mtime_ns, st.st_size
    return tuple(of(f) for f in [s.path or "", _program(s), *(f for t in s.tables for f in s.table_files(t))])


def stale(s: studies.Study, x: Dict[str, Any]) -> bool:
    """Has the program, the command or a value changed since this answer was made? (The page asks every few moments, and
    the answer takes reading the tables: once for each change of the files.)"""
    had = x.get("made_with")
    if not had:
        return False
    at, mark = (s.path or "", str(x.get("id"))), _files_mark(s)
    if at in _STALE and _STALE[at][0] == mark:
        return _STALE[at][1]
    try:
        now = plan(s, runs=[(x[side].get("of") or {}) for side in "ab"], output=x.get("output", ""), table=x.get("table", ""))
        old = now.made_with != had
    except (L.LauncherError, sweeps_common.StudyError, OSError, ValueError):
        old = True
    _STALE[at] = mark, old
    return old


def shown(s: studies.Study, p: Plan) -> Dict[str, Any]:
    """The plan as the page and an agent read it: the two runs, the inputs that differ, how many runs and how long."""
    refused = None
    try:
        recorded.refuse(s, record=False)
    except L.LauncherError as e:
        refused = {"code": getattr(e, "code", ""), "args": getattr(e, "info", {}), "text": str(e)}
    n = p.design.count()
    count = n + (2 if p.design.searches and recorded.settings(s) else 0)      # (the two that prove it, again with a recording)
    try:
        time = (pace.estimate(s, count) or {}).get("left_s") if count else None
    except (OSError, ValueError):
        time = None
    words = None
    if not p.design.searches:                    # one input differs, or none: said without a run
        x = {**_head(p), "state": "only" if p.design.inputs else "alike"}
        words = {lang: said(x, lang) for lang in ("en", "he")}
    return {"said": words, "table": p.table, "output": p.output, "outputs": p.outputs, "scenarios": p.scenarios, "count": count, "more": p.design.more() if count else 0,
            "seconds": time, "refused": refused, "random": bool(p.design.seeds),
            "a": _side(p, "a"), "b": _side(p, "b"), "inputs": [i.said() for i in p.design.inputs]}


def _side(p: Plan, side: str) -> Dict[str, Any]:
    r = p.a if side == "a" else p.b
    return {"run_index": p.names[side], "of": r.of, "set": r.values, "scenario": r.scenario, "value": p.values[side], "recording": p.recordings.get(side)}


# ------------------------------------------------------------------ running

@dataclass
class Going:
    stop: threading.Event = field(default_factory=threading.Event)
    count: int = 0
    pair: Dict[str, Any] = field(default_factory=dict)      # {a, b}: the two runs asked about
    before: int = 0                              # runs of the batches that ended
    record: Optional[Dict[str, Any]] = None
    error: str = ""
    problem: Optional[Dict[str, Any]] = None     # ... with its code, for the page: {code, args, text}
    ended: bool = False
    thread: Optional[threading.Thread] = None
    begun: threading.Event = field(default_factory=threading.Event)


_GOING: Dict[str, Going] = {}
_BEGIN = threading.Lock()                       # nothing goes, and this one begins: one act


def running(s: studies.Study) -> bool:
    g = _GOING.get(recorded._key(s)) if s.path else None
    return g is not None and not g.ended


def status(s: studies.Study) -> Optional[Dict[str, Any]]:
    """The search going now, or the last one of this session: {running, count, done, record, error, problem}."""
    g = _GOING.get(recorded._key(s)) if s.path else None
    if g is None:
        return None
    now = recorded.status(s) if not g.ended else None
    done = g.before + (now["done"] + now["failed"] if now and now["running"] else 0)
    return {**g.pair, "running": not g.ended, "count": g.count, "done": min(done, g.count), "record": g.record, "error": g.error, "problem": g.problem}


def stop(s: studies.Study) -> bool:
    g = _GOING.get(recorded._key(s)) if s.path else None
    if g is None or g.ended:
        return False
    g.stop.set()
    recorded.stop(s)
    return True


def start(s: studies.Study, p: Plan) -> Dict[str, Any]:
    """run() in the background. What refuses it is said here, not in the thread."""
    g = _begin(s, p)
    g.thread = threading.Thread(target=_go, args=(s, p, g), daemon=True, name="sweep-why")
    g.thread.start()
    g.begun.wait(20)
    if g.ended and g.error and g.record is None:
        raise L.LauncherError(g.error)
    return status(s) or {}


def run(s: studies.Study, p: Plan) -> Dict[str, Any]:
    """The search, and its record as kept on the study."""
    g = _begin(s, p)
    _go(s, p, g)
    if g.record is None:
        raise L.LauncherError(g.error)
    return g.record


def _begin(s: studies.Study, p: Plan) -> Going:
    if not s.path:
        raise L.LauncherError("Save the study first: the runs need its folder.")
    recorded.refuse(s, record=False)
    g = Going(count=shown(s, p)["count"], pair={"a": _side(p, "a"), "b": _side(p, "b")})
    with _BEGIN:
        if running(s):
            raise WhyError("running")
        if recorded.running(s) or loop.busy(s) or L.running(s):
            raise recorded.RecordError("running")
        loop.refuse_other(s)
        _GOING[recorded._key(s)] = g
    return g


def _go(s: studies.Study, p: Plan, g: Going) -> None:
    try:
        with loop.runner(s):                     # from the first run to the last, also between two batches: no round begins in the middle
            g.begun.set()
            rec = _searched(s, p, g)
            if rec is not None:
                _keep(s, rec)
                g.record = rec
    except Stopped:
        g.record = {**_head(p), "state": "stopped"}
    except Exception as e:       # noqa: BLE001 - shown in the panel, not lost in a thread
        said_ = e if os.path.isfile(s.path) else WhyError("moved", path=s.path)
        g.error, g.problem = str(said_), {"code": getattr(said_, "code", ""), "args": getattr(said_, "info", {}), "text": str(said_)}
    finally:
        g.ended = True
        g.begun.set()


def _searched(s: studies.Study, p: Plan, g: Going) -> Optional[Dict[str, Any]]:
    """The search, in the computer's list of what runs while it goes."""
    per = s.launcher.extra.get("cores_per_run")
    _prune(s, _left(s), _proofs(s))
    line = jobs.Aside(s.path, L.workers(s) or 1, per if isinstance(per, int) and per > 1 else 1, s.name or os.path.basename(s.path), "why")
    made: List[str] = []                        # the folder of every run
    proofs: List[Dict[str, Any]] = []
    try:
        rec = _search(s, p, g, line, made)
        proofs = (rec or {}).get("proofs") or []
        return rec
    finally:
        line.close()
        _prune(s, [*made, *_left(s)], [*proofs, *_proofs(s)])


def _proofs(s: studies.Study) -> List[Dict[str, Any]]:
    """The runs that prove the answers kept on the study, as its file has them now."""
    try:
        return [p for x in answers(studies.load(s.path)) for p in x.get("proofs") or []]
    except (OSError, ValueError):                # (moved, or held by another program: nothing is known of them, and nothing is deleted)
        return [{"folder": os.path.join("stat", L.study_slug(s))}]


def _left(s: studies.Study) -> List[str]:
    """What a search of this study that was cut off (the app was closed, the power went) left: its folders, by the mark it takes away
    as it ends. Asked while the study is held: no other search of it is going."""
    base = os.path.join(s.folder, "stat", L.study_slug(s))
    out = []
    for name in os.listdir(base) if os.path.isdir(base) else []:
        try:
            with open(os.path.join(base, name, recorded.SEARCH), encoding="utf-8") as f:
                if json.load(f).get("study") == os.path.basename(s.path):
                    out.append(os.path.join(base, name, "run"))
        except (OSError, ValueError, AttributeError):
            pass
    return out


def _prune(s: studies.Study, made: Sequence[str], proofs: Sequence[Dict[str, Any]]) -> None:
    """Of what a search's runs wrote, the two that prove its answer stay; the rest goes."""
    keep = [os.path.abspath(recorded._full(s, x)) for p in proofs for x in [p.get("folder"), *(f["path"] for f in p.get("files") or [])] if x]

    def under(a: str, b: str) -> bool:
        return a == b or a.startswith(b + os.sep)

    def drop(path: str) -> None:
        if any(under(path, k) for k in keep):
            return
        if os.path.isdir(path) and not os.path.islink(path):
            if any(under(k, path) for k in keep):
                for name in os.listdir(path):
                    drop(os.path.join(path, name))
                return
            shutil.rmtree(path, ignore_errors=True)
        else:
            recorded._gone(path)

    for folder in {os.path.dirname(os.path.abspath(recorded._full(s, x))) for x in made}:
        if re.fullmatch(r"why_\d+", os.path.basename(folder)) and os.path.isdir(folder):      # (a search's own, never another's)
            drop(folder)


def _head(p: Plan) -> Dict[str, Any]:
    return {"id": datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f"), "when": datetime.datetime.now().isoformat(timespec="seconds"), "table": p.table,
            "output": p.output, "a": _side(p, "a"), "b": _side(p, "b"), "inputs": [i.said() for i in p.design.inputs], "random": bool(p.design.seeds),
            "seeds": p.seeds, "made_with": p.made_with}


def _search(s: studies.Study, p: Plan, g: Going, line: jobs.Aside, made: List[str]) -> Optional[Dict[str, Any]]:
    kept: Dict[str, Dict[str, Any]] = {}        # values -> what recorded.run said of it
    ended = [0, 0]                              # runs that gave a result, and that did not

    def told(x: Dict[str, Any]) -> None:
        made.append(x["folder"])
        ended[x["state"] != "done"] += 1
        line.counted(g.count, *ended)

    _t, td = _table(s, p.table)
    columns = _columns(p.output, td.df)
    names = next(t for t in s.tables if t.id == p.table).rename

    def value(v: Dict[str, Any], x: Dict[str, Any]) -> Optional[float]:
        """What a run gave: its result columns, and for a goal that reads an input, what it was sent."""
        return _of(p.output, {**{names.get(c, c): y for c, y in v.items()}, **(x.get("result") or {})}) if x.get("result") else None

    def runs_of(wanted: List[Dict[str, Any]], record: bool) -> List[Dict[str, Any]]:
        if g.stop.is_set() or loop._STOP.get(loop._key(s)):          # (asked by another program: loop.runner hears it)
            raise Stopped
        todo = [recorded.Run(p.table, v, {names.get(c, c): x for c, x in v.items()}, {}, None, {c: None for c in columns}) for v in wanted]
        g.count = max(g.count, g.before + len(todo))          # (a random program's suspects are run again on the other seeds)
        line.counted(g.count, *ended)
        out = recorded.run(s, todo, many=True, on_done=told, record=record, fresh=True, turns=line, keep=False, stop=g.stop)
        g.before += len(out)
        if g.stop.is_set() or any(x["state"] == "stopped" for x in out):
            raise Stopped
        return out

    def execute(wanted: List[Dict[str, Any]]) -> List[Got]:
        out = runs_of(wanted, False)
        for v, x in zip(wanted, out):
            kept[key(v)] = x
        return [Got(got, "" if got is not None else (x.get("reason") or {}).get("text") or f"it gave no {p.output}.")
                for v, x in zip(wanted, out) for got in [value(v, x) if x["state"] == "done" else None]]

    d = p.design
    result = investigate(d, execute, p.values["a"], p.values["b"])
    rec = {**_head(p), **result, "proofs": []}
    rec.pop("values", None)
    top = (result.get("answer") or {}).get("named") or []
    if not top:
        return rec
    x = next(i for i in d.inputs if i.id == top[0])
    proofs = [(role, d.mixtures[(x.id, side)]) for role, side in (("a_with_b", "a"), ("b_with_a", "b")) if (x.id, side) in d.mixtures]
    record = bool(recorded.settings(s))
    again: List[Dict[str, Any]] = []
    if record and proofs:                        # the two that prove it, once more with a recording: not thirty of them
        try:
            again = runs_of([v for _r, v in proofs], True)
            rec["ran"] += len(again)
        except L.LauncherError as e:
            rec["record_problem"] = str(e)
    for i, (role, v) in enumerate(proofs):
        r = again[i] if i < len(again) else kept.get(key(v))
        if r is None:
            continue
        rec["proofs"].append({"role": role, "input": x.id, "value": value(v, r), "folder": r.get("folder"),
                              "files": [f for f in r.get("files") or [] if f.get("opens")]})
    return rec


def _keep(s: studies.Study, rec: Dict[str, Any]) -> None:
    """Into the study file as it is now, the newest last; the same two runs and output asked again: the new answer only."""
    def what(x: Dict[str, Any]) -> Tuple[Any, ...]:
        return x.get("table"), x.get("output"), key((x.get("a") or {}).get("set") or {}), key((x.get("b") or {}).get("set") or {}), key((x.get("a") or {}).get("of") or {}), \
            key((x.get("b") or {}).get("of") or {})
    with study_lock.writing(s.path):
        now = studies.load(s.path)
        had = answers(now)
        now.extra[KEY] = [*(x for x in had if what(x) != what(rec)), rec][-KEPT:]
        studies.save(now)
    stay = {p.get("folder") for x in now.extra[KEY] for p in x.get("proofs") or []}
    gone = [p["folder"] for x in had for p in x.get("proofs") or [] if p.get("folder") and p["folder"] not in stay]
    _prune(s, gone, [p for x in now.extra[KEY] for p in x.get("proofs") or []])


def answers(s: studies.Study) -> List[Dict[str, Any]]:
    v = s.extra.get(KEY)
    return [x for x in v if isinstance(x, dict) and x.get("id") and x.get("a") and x.get("b")] if isinstance(v, list) else []


def looked(s: studies.Study, x: Dict[str, Any]) -> Dict[str, Any]:
    """A kept answer with its words, whether it still stands, and its recordings as the disk has them now."""
    x = {**x, "stale": stale(s, x)}
    proofs = [{**pr, "files": [{**f, **({} if os.path.isfile(recorded._full(s, f["path"])) else {"gone": True})} for f in pr.get("files") or []]}
              for pr in x.get("proofs") or []]
    return {**x, "proofs": proofs, "said": {lang: said(x, lang) for lang in ("en", "he")}}
