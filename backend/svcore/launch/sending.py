"""Sending a round: its files written, its runs started (the pool, a wrapper, a farm's command), and its end when they have ended; the
failed ones again; one run tried."""
from __future__ import annotations

import concurrent.futures as cf
import copy
import os
import re
import shutil
import threading
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

import pandas as pd

from svcore import montecarlo, night
from svcore import placeholders as ph
from svcore import study as studies
from svcore.atomic import atomic_write
from svcore.launch import outside, basics, jobs, places, calls, processes, reading, aside, collected, results, trial


def _to_send(s: studies.Study, k: Optional[int]) -> studies.Round:
    """The round a submit is of: the one named, else the one that was only written (L1: *Run the written files* took the last round,
    which had run, and emptied its results), else the last. A round that ran whole is never sent again."""
    r = (basics.written(s) if k is None else None) or basics.get_round(s, k)
    if r.proposals and not any(p.state in ("pending", "failed", "submitted") for p in r.proposals):
        raise basics.LauncherError(f"Round {r.round} already ran: every run of it has its result, so nothing was sent and nothing was touched.")
    return r
TRY_FOLDER = trial.TRY_FOLDER
TRY_TIMEOUT_S = 120.0


def try_run(s: studies.Study, r: studies.Round, p: studies.Proposal) -> Dict[str, Any]:
    """SM-E4: one run of the study, started now as a round would start it, to see what happens: its exit code, what it
    printed, the files it wrote and the rows read from them. In a folder of its own (TRY_FOLDER, its results folder
    inside), so no round, result or history changes. `count`: it can be counted in its round (trial.keep). Waits for the run (its time limit, else 120 s)."""
    L = s.launcher
    if not s.path:
        raise basics.LauncherError("Save the study first: the run needs its folder.")
    if not basics.workers(s) and L.run_as != "wrapper":
        raise basics.LauncherError("Trying one run works when the runs go on this PC; a farm's launcher gets the whole round.")
    num = calls.by_number(s)
    if num and any(processes.running(s, x.round) for x in s.history):
        raise basics.LauncherError("A round is running, and its runs read their commands from the same file: try a run when it ends.")
    ran = calls.program_identity(s)
    before = next((x for x in reversed(s.history) if isinstance(x.extra.get("program"), dict)), None)
    changed = {"code": "program_changed", "round": None, "was_round": before.round} \
        if ran and before and before.extra["program"].get("sha256") != ran["sha256"] else None
    # a program that is not told where to write writes where it always does: what it writes there is the try's, and what was there stays (rule T)
    whole, asked, own = s, (r, p), []
    if not places.results_told(s) and basics.results_settings(s)["dir"]:
        own = [places.read_dir(s, p.table, r.round)]
    s, r, p = trial.at_try(s, r, p)
    L = s.launcher
    rdir = basics.round_dir(s, r)
    shutil.rmtree(rdir, ignore_errors=True)
    pattern = basics.results_settings(s)["pattern"]
    out_dir = places.read_dir(s, p.table, r.round)
    os.makedirs(out_dir, exist_ok=True)
    sent = {os.path.normpath(f) for pairs in calls.write_params(s, r).values() for _p, f in pairs if f}
    cmd = calls.commands_of(s, r, [p])
    if cmd["problems"]:
        raise basics.LauncherError(" ".join(cmd["problems"]))
    run = cmd["runs"][0]
    from svcore import recorded
    was_there = recorded._Earlier(whole, [recorded.Run(p.table, dict(p.values), {}, {}, {"run_id": p.run_id})], [], True, own)
    limit = basics.run_settings(s)["timeout"] or TRY_TIMEOUT_S
    nums, was = run["numbers"], None
    if num and nums:                                 # the try's entry only while it runs: a round's own file is put back
        if os.path.isfile(nums["file"]):
            with open(nums["file"], "rb") as f:
                was = f.read()
        calls.write_numbers({nums["file"]: {nums["key"]: nums["value"]}}, num["format"])
    old = {f: basics._stat(f) for f in places._result_files(s, out_dir)}      # (a file of an earlier try that could not be deleted)
    beside = trial.beside(whole, *asked)
    t0 = outside.now()
    code = processes._run_process(run["command"], run["cwd"], os.path.join(rdir, "submit.log"), os.path.abspath(rdir), "try", limit,
                        env=processes._cli_env() if processes._is_cli(run["command"]) else None, tree=True, shown=basics.run_settings(s)["shown"])
    took = outside.now() - t0
    if nums and was is not None:
        atomic_write(nums["file"], was)            # the bytes as they were (text mode doubled Windows' line ends)
    was_there.close(out_dir)
    files = [f for f in places._result_files(s, out_dir) if old.get(f) != basics._stat(f)]
    df = reading._plain_names(s, reading.read_small_csvs(files)) if files else pd.DataFrame()
    t = next(x for x in s.tables if x.id == p.table)
    outputs = [c for c, role in t.roles.items() if role == "output"]
    ours = {"submit.log", basics.ENVELOPE_JSON}
    wrote = [os.path.relpath(os.path.join(b, f), rdir).replace(os.sep, "/") for b, _d, fs in os.walk(rdir) for f in fs]
    wrote = sorted(f for f in wrote if f not in ours and not f.startswith(("logs/", "params_files_"))
                   and os.path.normpath(os.path.join(rdir, *f.split("/"))) not in sent | {os.path.normpath(a) for a in run["command"]})
    out = {"command_text": run["command_text"], "cwd": run["cwd"], "folder": rdir, "results_dir": out_dir, "pattern": pattern,
            "program": ran, "warnings": [changed] if changed else [],       # another build than the last round's
            "exit_code": code, "timed_out": code == basics.TIMED_OUT, "limit_s": limit, "seconds": round(took, 2),
            "output": "\n".join(basics._tail(basics.run_log(rdir, "try"), 40).splitlines()[1:]), "files": wrote[:20], "matched": len(files),
            "elsewhere": None if files else places.written_elsewhere(whole, t0),
            "one_name": _one_name(whole, p, files),
            "rows": len(df), "columns": [str(c) for c in df.columns],
            "sample": [[None if pd.isna(v) else str(v) for v in row] for row in df.head(3).itertuples(index=False)],
            "missing_outputs": [c for c in outputs if c not in df.columns or df[c].isna().all()] if len(df) else []}
    return {**out, "count": trial.keep(whole, *asked, out, files, (t0, t0 + took), beside, df)}


def _one_name(s: studies.Study, p: studies.Proposal, files: Sequence[str]) -> Optional[Dict[str, Any]]:
    """A tried run's file whose name says nothing of the run: the runs of a round, in one folder, would write over each other. Told before they do:
    {file, fix: places.folder_a_run}; None: its name is its own, there is one run, or no command to change."""
    if len(files) != 1 or not calls._many(s):
        return None
    name = os.path.basename(files[0])
    if re.search(r"\d", name) or p.run_id and p.run_id in name or any(isinstance(v, str) and v and v in name for v in p.values.values()):
        return None
    fix = places.folder_a_run(s)
    return {"file": name, "fix": fix} if fix else None


def submit(s: studies.Study, k: Optional[int] = None, wait: bool = False, extra: Optional[Dict[str, Any]] = None,
           dry_run: bool = False, on_done: Optional[Callable[[], None]] = None, clean: Optional[bool] = None,
           rerun: bool = False) -> Dict[str, Any]:
    """`_submit`, known as being sent until its pool is up (night.settle: a round nobody runs is ended for its runner).
    A round that was only written and that the user's own program ran (L1): its results are read first, where they are, and only the runs
    that have none are sent - whichever button sends it. `there`: how many had theirs."""
    try:
        r = _to_send(s, k)
        there = 0
        if basics.only_written(s, r) and results._theirs(s, r):
            if dry_run:                              # (looked at only: nothing is read into the study yet)
                s = copy.deepcopy(s)
                r = basics.get_round(s, r.round)
            results.status(s, r.round, collect=not dry_run, save=not dry_run)
            there = sum(p.state == "done" for p in r.proposals)
            if there == len(r.proposals):
                return {"study": s.name, "round": r.round, "mode": s.launcher.submit_mode, "command": [], "command_text": "", "cwd": "", "results_dir": "", "params_files": [], "submitted": 0,
                        "log": "", "exit_code": None, "needs_confirm": False, "warnings": [], "there": there}
        out = _submit(s, r.round, wait, extra, dry_run, on_done, clean, rerun)
        return {**out, "there": there} if there else out
    finally:
        me = threading.get_ident()
        for key in [d for d, t in list(night.SENDING.items()) if t == me]:
            night.SENDING.pop(key, None)


@dataclass
class _Sent:
    """A round being sent: its commands, and what its end needs."""
    s: studies.Study
    r: studies.Round
    rdir: str
    mode: str                                        # run: a command per run; round: one per table
    workers: Optional[int]                           # so many at once on this PC; None: not this PC's pool
    wrapper: bool                                    # one command runs the round's runs, on this PC
    on_done: Optional[Callable[[], None]]
    jobs: List[Tuple[List[str], studies.Proposal | None, str]] = field(default_factory=list)
    starts: List[str] = field(default_factory=list)                      # the folder each starts in
    said: Dict[str, str] = field(default_factory=dict)                   # run -> its whole command (round_<k>_runs.json)
    numbers: Dict[str, Dict[str, str]] = field(default_factory=dict)     # SM-E11: the JSON file -> run number -> its arguments
    record: Dict[str, Any] = field(default_factory=dict)
    before: Dict[str, Any] = field(default_factory=dict)                 # runs sent again: the round's record as it was
    tried: Dict[str, Any] = field(default_factory=dict)                  # run -> its try, counted: not started

    @property
    def key(self) -> str:
        return os.path.abspath(self.rdir)

    @property
    def log(self) -> str:
        return os.path.join(self.rdir, "submit.log")

    @property
    def again(self) -> Set[str]:
        return {(p.run_id if p else tid) for _a, p, tid in self.jobs}


def _submit(s: studies.Study, k: Optional[int], wait: bool, extra: Optional[Dict[str, Any]], dry_run: bool,
            on_done: Optional[Callable[[], None]], clean: Optional[bool], rerun: bool) -> Dict[str, Any]:
    """Write the round's parameter files and run the launcher command (or the local pool). The /api shape
    (tests/fixtures/sweeps/launcher_submit.json). dry_run: the files and the exact command, nothing run.
    clean (EV3): empty the results folder first - None: as the study says (`results.clean` always; ask and never:
    not emptied - the page asks and sends the answer). rerun (EV4): the round's failed runs sent again - the
    others' exit codes and times kept."""
    calls.refuse_one_place(s)
    if not dry_run and (gone := calls.program_file(s)) and gone["found"] is False:
        raise calls.NoProgram(gone["path"])                # before a folder is made: not a tree of another PC's folders here
    r = _to_send(s, k)
    now, moved = places.claimed(s)                          # (the round's own folder is settled: its results may still move)
    if any(m["what"] == "results" for m in moved) or now.launcher is not s.launcher:
        s.launcher = now.launcher
        moved = [m for m in moved if m["what"] == "results"]
    else:
        moved = []
    _make_folders(s, r)
    # (a round of which something came back is gone on with: what it has stays)
    rerun = rerun or any(p.state in ("done", "partly done") for p in r.proposals)
    emptied = 0
    if not dry_run and not rerun and (clean if clean is not None else basics.results_settings(s)["clean"] == "always"):
        emptied = aside.empty_results(s, r.round)
    files = calls.write_params(s, r, extra)
    nw = basics.workers(s)                                  # A4: a study run per run on this PC gets a pool by default
    x = _Sent(s, r, basics.round_dir(s, r), "run" if nw else s.launcher.submit_mode, nw, s.launcher.run_as == "wrapper" and not nw, on_done)
    _commands(x, files, extra)
    out = _answer(x, files)
    if emptied:
        out["emptied"] = emptied
    if moved:
        out["folders_moved"] = moved                 # E1: [{code: folder_taken, path, by, to}]
    if dry_run or not x.jobs:
        return out
    _write_down(x, files, out["warnings"], moved, rerun)
    if nw and not extra:
        _count_tried(x)
    if not (x.wrapper or nw):                        # the user's own launcher: its command here and now
        codes: Dict[str, int] = {}
        for a, p, tid in x.jobs:
            codes[p.run_id if p else tid] = processes._run_command(a, x.rdir, x.log)
        _finish(x, codes)
        out["exit_code"] = max(codes.values()) if codes else 0
        return out
    th = threading.Thread(target=_run_wrapper if x.wrapper else _run_pool, args=(x,), daemon=True, name=f"study-{'wrapper' if x.wrapper else 'pool'}-{r.round}")
    basics._RUNNING[x.key] = th
    th.start()
    if wait:
        th.join()
    out["exit_code"] = 0
    return out


def _count_tried(x: _Sent) -> None:
    """FIN-1 B2: the runs tried before that the user counts in this round have their results already: they are not started."""
    x.tried = trial.take(x.s, x.r, [p for _a, p, _t in x.jobs if p is not None], x.rdir)
    if x.r.extra.get("trial") and x.s.path:
        studies.save(x.s)


def _make_folders(s: studies.Study, r: studies.Round) -> None:
    os.makedirs(basics.round_dir(s, r), exist_ok=True)
    if basics.results_settings(s)["dir"]:                   # SM-E2: there before the first run - many programs do not make it
        for t in s.tables:
            d = places.read_dir(s, t.id, r.round)
            try:
                os.makedirs(d, exist_ok=True)
            except OSError as e:
                raise basics.LauncherError(f"The results folder {d} cannot be made: {e.strerror or e}. Choose another folder in "
                                    "Run > Results.") from None
    if not s.launcher.submit:
        raise basics.LauncherError("The launcher block has no submit command: set it to your launcher's command line, "
                            "e.g. [\"C:/Tools/launcher.exe\", \"--exe\", \"{{sim_exe}}\", \"--list\", \"{{params_files}}\"].")


def _commands(x: _Sent, files: Dict[str, List[Tuple[studies.Proposal, str]]], extra: Optional[Dict[str, Any]]) -> None:
    """What is started: a command per run with the folder it starts in, or one per table."""
    s, r, rdir, L = x.s, x.r, x.rdir, x.s.launcher
    num = calls.by_number(s)
    try:
        for t in s.tables:
            if t.id not in files:
                continue
            lf = os.path.join(rdir, f"params_files_{t.id}.txt")
            if x.mode == "round":
                base = {**calls._base_values(s, rdir, r.round, t.id, extra), "sim_exe": calls._sim_exe(s, t), "params_files": lf}
                x.jobs.append((ph.render_args(places.submit_args(s), base, {"study_cli": basics.study_cli()}), None, t.id))
                x.starts.append(rdir)
                continue
            for p, path in files[t.id]:
                vals, lists = calls.run_placeholders(s, r, p, rdir, extra)
                full = {**vals, "params_files": lf, "params_file": path}
                args, start = calls.run_command(s, full, lists, rdir) if x.workers else (ph.render_args(places.submit_args(s), full, lists), rdir)
                x.said[p.run_id] = basics.command_text(args)
                if num:
                    args, nfile, entry = calls.numbered(s, num, args, start, vals["run_index"], r.round)
                    x.numbers.setdefault(nfile, {})[str(vals["run_index"])] = entry
                x.jobs.append((args, p, t.id))
                x.starts.append(start)
    except ph.PlaceholderError as e:
        per_run = {c for p in r.proposals for c in p.values} | {"run_id", "run_index", "params_file", "param_pairs", "param_count"}
        mcs = montecarlo.settings(s)
        if mcs is not None and mcs.per_run:
            per_run |= {"seed", "mc_index"}          # MC per_run: a run's own sample
        used = {n for a in L.submit for n in ph.names(a)}
        hint = (" A run's own placeholders ({{column}}, {{run_id}}, {{run_index}}, {{param_pairs}}) exist only when the "
                "command is run once per run: set submit_mode to \"run\"." if x.mode == "round" and used & per_run else "")
        raise basics.LauncherError(f"{e}{hint}") from None


def _answer(x: _Sent, files: Dict[str, List[Tuple[studies.Proposal, str]]]) -> Dict[str, Any]:
    """What is said of the round before it runs, and what a dry run gives."""
    s, r, rdir = x.s, x.r, x.rdir
    shown = x.jobs[0][0] if x.jobs else []
    out = {"study": s.name, "round": r.round, "mode": x.mode, "command": shown, "command_text": basics.command_text(shown),
           "cwd": (x.starts[0] if x.starts and x.starts[0] != rdir else os.path.relpath(rdir, s.folder)).replace(os.sep, "/"),
           "results_dir": places.read_dir(s, x.jobs[0][2], r.round).replace(os.sep, "/") if x.jobs else "",
           "params_files": [os.path.relpath(pth, rdir).replace(os.sep, "/") for v in files.values() for _, pth in v if pth],
           "submitted": sum(len(v) for v in files.values()), "log": os.path.relpath(x.log, s.folder).replace(os.sep, "/"),
           "exit_code": None, "needs_confirm": False, "workers": x.workers, "workers_default": basics.default_workers(s) is not None,
           "warnings": calls.placeholder_clashes(s, [p for v in files.values() for p, _ in v])}
    if x.numbers:
        out["numbers_file"] = next(iter(x.numbers)).replace(os.sep, "/")
    return out


def _write_down(x: _Sent, files: Dict[str, List[Tuple[studies.Proposal, str]]], warnings: Sequence[str], moved: List[Dict[str, Any]], rerun: bool) -> None:
    """All that is written before the first run starts: what stood in the way kept aside, the numbers' file, the round's record, the study."""
    s, r, rdir, key = x.s, x.r, x.rdir, x.key
    mine = {p.run_id for v in files.values() for p, _ in v}
    aside._keep_old(s, r, mine, rerun)
    for w in warnings:
        basics._note(rdir, w)
    if not rerun:                                    # runs sent again: the file keeps the whole round
        calls.keep_round_file(s, r, x.said)
    num = calls.by_number(s)
    if num:
        calls.write_numbers(x.numbers, num["format"], keep=rerun)
    here = bool(x.workers) or x.wrapper
    # `ends` (B1): this round's merge runs when the round has ended (end_round) - a record without it is older
    record = x.record
    record.update({"started": outside.now(), "mode": x.mode, "commands": [j[0] for j in x.jobs], "exit_codes": {}, "finished": None, "ends": 1})
    record["columns"] = {t.id: {k2: v for k2, v in collected.table_plan(s, t).items() if k2 in ("rename", "outputs")} for t in s.tables}      # K4
    record["before"] = results._there_before(s, r, rdir, mine if rerun else None)
    places.mark_folders(s, moved)
    if x.wrapper:
        record["run_as"] = "wrapper"              # C1: the round's command ran the runs - its end is theirs
    x.before = basics._read_record(rdir) if rerun else {}
    again = x.again
    if here:                                      # U1: whose runs they are, and each one's start and end as it goes
        night.SENDING[key] = threading.get_ident()
        record["here"] = night.here()
        night.end_leftovers(rdir, again)
        night.write(rdir, sent=record["started"])
        record["exit_codes"] = {k2: c for k2, c in (x.before.get("exit_codes") or {}).items() if k2 not in again}
        record["times"] = {k2: t for k2, t in (x.before.get("times") or {}).items() if k2 not in again}
    basics._TIMES[key] = {k2: v for k2, v in (x.before.get("times") or {}).items() if k2 not in again}
    basics._STOPS[key] = threading.Event()
    if here:
        night.WATCHES[key] = night.Watch(
            key, basics._STOPS[key], {q.run_id: q.values for q in r.proposals},
            [q.values for h in s.history if h is not r for q in h.proposals if q.state == "done"])
    in_jobs = {id(j[1]) for j in x.jobs}
    for prop in r.proposals:
        if id(prop) in in_jobs or (x.mode == "round" and prop.table in files):
            prop.state = "submitted"
    basics._write_record(rdir, record)
    ran, had = calls.program_identity(s), r.extra.get("program")
    if ran is not None:                              # the runs sent again may be another build's than the ones kept
        other = rerun and isinstance(had, dict) and had.get("sha256") != ran["sha256"]
        r.extra["program"] = {**ran, **({"mixed": True} if other or rerun and isinstance(had, dict) and had.get("mixed") else {})}
    if s.path:
        studies.save(s)


def _finish(x: _Sent, codes: Dict[str, int]) -> None:
    """Every command has returned: the record says so, and the round is ended when that ended its runs."""
    s, r, record = x.s, x.r, x.record
    again = x.again
    codes = {**{k2: c for k2, c in (x.before.get("exit_codes") or {}).items() if k2 not in again}, **codes}
    record["exit_codes"] = codes
    record["timed_out"] = sorted(k2 for k2, c in codes.items() if c == basics.TIMED_OUT)
    record["stopped"] = sorted(k2 for k2, c in codes.items() if c == basics.STOPPED)
    record["times"] = dict(basics._TIMES.get(x.key, {}))        # (a copy made at once: the runs write it)
    record["finished"] = outside.now()
    watch = night.WATCHES.get(x.key)
    if watch is not None and watch.halted:
        record["halted"] = watch.halted           # the round stopped itself: a full disk
    with basics._RECORD_LOCK:
        now_rec = basics._read_record(x.rdir)
        for kept in ("stopped_at", "ended", "merge_error", "collected_at"):
            if now_rec.get(kept):          # Stop now / the round's end while it ran: kept (its record is written again)
                record[kept] = now_rec[kept]
        basics._write_record(x.rdir, record)
    if basics.farm_settings(s)["returns"] != "queued" and (x.mode == "run" or x.wrapper):
        # B1: the commands' return ended the runs - the round has ended: its merge (EV4: the user's program) runs
        # now, once; a farm that only queued them, or a launcher's one command per table that hands them on, ends
        # on its results (status)
        _arrive(s, r.round, x.rdir)
        results.end_round(s, r.round, "stopped" if record.get("stopped_at") or basics._STOPS[x.key].is_set() else "runs_ended")
    if x.on_done:
        x.on_done()


def _run_wrapper(x: _Sent) -> None:
    """A sweep wrapper on this PC runs the round's runs itself (its own workers): one command per table, in the
    background like the local pool, so the app keeps showing the results as they come. C6: always a process of
    its own (`{{study_cli}} wrap` too), registered - Stop now ends it with its runs, the round's time limit applies."""
    limit = basics.round_timeout(x.s)
    codes: Dict[str, int] = {}
    for a, _p, tid in x.jobs:
        if basics._STOPS[x.key].is_set():
            codes[tid] = basics.STOPPED
            continue
        left = None if limit is None else max(0.1, limit - (outside.now() - x.record["started"]))
        codes[tid] = processes._run_process(a, x.rdir, x.log, x.key, tid, left, env=processes._cli_env() if processes._is_cli(a) else None, tree=True, shown=basics.run_settings(x.s)["shown"])
    _finish(x, codes)


def _run_pool(x: _Sent) -> None:
    """The round's runs on this PC, so many at once."""
    cfg = basics.run_settings(x.s)
    # the study's own command line (the demo's simulator): in a process pool, as before. RB-1: not when a run has a time limit
    # (run_timeout_s) - a pool's worker cannot be ended alone, so the limit had no effect on `{{study_cli}} wrap` runs and a
    # hung run held the round for ever; those are processes of their own
    own = all(processes._is_cli(a) for a, _p, _t in x.jobs) and cfg["timeout"] is None
    todo = [(j, wd) for j, wd in zip(x.jobs, x.starts) if j[1] is None or j[1].run_id not in x.tried]
    codes = {} if not todo else _in_pool(x, todo) if own else _each_a_process(x, cfg, todo)
    _finish(x, {**{k: 0 for k in x.tried}, **codes})


_Todo = List[Tuple[Tuple[List[str], Optional[studies.Proposal], str], str]]           # a run's command, and the folder it starts in


def _in_pool(x: _Sent, todo: _Todo) -> Dict[str, int]:
    codes: Dict[str, int] = {}
    stop = basics._STOPS[x.key]
    with outside.pool(jobs.pool_size(x.workers or 1, processes=True)) as ex:
        basics._POOLS[x.key] = ex                     # Stop now ends its workers (the runs in them)

        order = jobs.Turns(x.workers or 1)

        def one(i: int, key: str, a: List[str], wd: str) -> int:
            """A run handed to the pool when the study may start one more (jobs.Turns); in the round's lines while it goes (U1) -
            with no process of its own to name: it runs in a worker of the pool."""
            with order.slot(i, stop):
                code = basics.STOPPED
                if not stop.is_set():
                    night.write(x.rdir, run=key, t0=outside.now())
                    try:
                        job = ex.submit(processes._pool_job, a, wd, x.log)
                        outside.may()                 # (asked in the slot, and again: a worker does not wait for the answer as outside.begun does,
                                                      #  so a run may go for as long as the manager's own look takes, LOST_LOOK_S)
                        code = job.result()
                    except cf.CancelledError:
                        pass
                    except Exception:                 # noqa: BLE001 - a worker that died: that run failed
                        code = basics.STOPPED if stop.is_set() else 1          # (or Stop now ended it)
                night.write(x.rdir, run=key, t1=outside.now(), code=code)
            return code
        turns = cf.ThreadPoolExecutor(max_workers=jobs.pool_size(x.workers or 1, processes=True))
        futs = {}
        for i, ((a, p, tid), wd) in enumerate(todo):
            key = p.run_id if p else tid
            futs[turns.submit(one, i, key, a, wd)] = key
        try:
            for f in cf.as_completed(futs):
                try:
                    codes[futs[f]] = f.result()
                except Exception:                     # noqa: BLE001 - it could not be started: that run failed
                    codes[futs[f]] = basics.STOPPED if stop.is_set() else 1
                    night.write(x.rdir, run=futs[f], t1=outside.now(), code=codes[futs[f]])
        finally:
            turns.shutdown()
            basics._POOLS.pop(x.key, None)
    return codes


def _each_a_process(x: _Sent, cfg: Dict[str, Any], todo: _Todo) -> Dict[str, int]:
    """EV2: an external program - a process of its own per run, from threads (Stop now, a time limit)."""
    codes: Dict[str, int] = {}
    stop = basics._STOPS[x.key]
    with cf.ThreadPoolExecutor(max_workers=jobs.pool_size(x.workers or 1)) as ex:
        order = jobs.Turns(x.workers or 1)

        def one(i: int, a: List[str], key: str, wd: str) -> int:
            watch = night.WATCHES.get(x.key)
            if watch is not None:
                watch.gate()                          # U6: the round is paused - no core is taken meanwhile
            with order.slot(i, stop):
                return processes._attempts(a, x.key, x.log, key, cfg, stop, wd)
        futs = {ex.submit(one, i, a, p.run_id if p else tid, wd): (p.run_id if p else tid) for i, ((a, p, tid), wd) in enumerate(todo)}
        for f in cf.as_completed(futs):
            try:
                codes[futs[f]] = f.result()
            except Exception as e:                    # noqa: BLE001 - logged as a failed run
                codes[futs[f]] = 1
                if night.is_full(e):                  # its log had no room: not the run's fault
                    night.WATCHES[x.key].halted = "disk_full"
                    stop.set()
                    codes[futs[f]] = basics.STOPPED
    return codes


def _arrive(s: studies.Study, k: int, rdir: str) -> None:
    """A program may be over before its result is there - a child of it writes it, a network folder shows it late. The round is not judged at the instant its
    processes exit: while a run that ended well has no result, it is waited for - not long, and not when the program writes somewhere else."""
    end = outside.now() + max(results.ARRIVE_S, basics.complete_settings(s)["settle"])
    stop = basics._STOPS.get(os.path.abspath(rdir))
    while outside.now() < end and not (stop and stop.is_set()):
        try:
            now = studies.load(s.path) if s.path else copy.deepcopy(s)
            st = results.status(now, k, collect=False, save=False)
        except (basics.LauncherError, OSError, ValueError):
            return
        codes = basics._read_record(rdir).get("exit_codes") or {}
        if not any(x["state"] == "submitted" and codes.get(x["run_id"]) == 0 for x in st["runs"]):
            return
        if not st["counts"]["done"] and outside.now() > end - results.ARRIVE_S + 1 and places.written_elsewhere(s, float(basics._read_record(rdir).get("started") or 0)):
            return
        outside.sleep(.2)


def rerun_failed(s: studies.Study, k: Optional[int] = None, wait: bool = False, only: Optional[Set[str]] = None) -> Dict[str, Any]:
    """*Re-run failed*: the round's failed runs (and those that gave no result) sent again, the rest kept. only: these of them, by their ids."""
    r = basics.get_round(s, k)
    st = results.status(s, r.round)
    never = basics.only_written(s, r)      # (it was only written: nothing of it ran, all of it is sent)
    again = {x["run_id"] for x in st["runs"] if x["state"] in ("failed", "missing", "pending") or never}
    again = again if only is None else again & only
    if not again:
        raise basics.LauncherError(f"Round {r.round} has no failed run to send again.")
    if processes.running(s, r.round):
        raise basics.LauncherError(f"Round {r.round} is still running: wait for it to end (or Stop now) first.")
    tried = r.extra.get("tried_again")
    s = studies.load(s.path) if s.path else s
    r = basics.get_round(s, r.round)
    if tried:
        r.extra["tried_again"] = tried
    from svcore import whole
    if not never:
        whole.remember(s, r, st)                     # V5: why each failed, to know the same reason again
    for p in r.proposals:
        if p.run_id in again:
            p.state = "pending"
    out = submit(s, r.round, wait=wait, rerun=True)
    return {**out, "again": len(again)}
