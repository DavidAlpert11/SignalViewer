"""What came back (5): the state of every run of a round (`status`), its end (`end_round`: the merge, once), its report, waiting for it."""
from __future__ import annotations

import copy
import datetime
import glob
import json
import os
import threading
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

import pandas as pd

from svcore import night
from svcore import placeholders as ph
from svcore import study as studies
from svcore.atomic import atomic_write
from svcore.launch import outside, basics, places, processes, reading, matching, collected


def written_now(s: studies.Study) -> Optional[Dict[str, Any]]:
    """{round, runs, there}: the round `written`, and how many of its runs have their result already - his own program ran them. Only looked at."""
    r = basics.written(s)
    if r is None:
        return None
    return {"round": r.round, "runs": len(r.proposals), "there": _theirs(s, r)}


def _theirs(s: studies.Study, r: studies.Round) -> int:
    """Of a round only written: how many of its runs have their result, by the run's id or its inputs - or by the number in a file's name when
    the file has a result the study reads (a `notes_1.csv` left in the folder is nobody's result). Only looked at."""
    s = copy.deepcopy(s)
    try:
        st = status(s, r.round, collect=False, save=False)
        if st["counts"]["done"] and st["report"].get("rows_by_number"):
            t = {c for x in s.tables for c in [*(c for c, role in (x.roles or {}).items() if role == "output"), *collected._asked_names(x)]}
            own = {o for x in s.tables for o, c in x.rename.items() if c in t}
            if t and not (t | own) & set(map(str, _dir_results(s, basics.get_round(s, r.round), basics.round_dir(s, r)).rows.columns)):
                return 0
        return int(st["counts"]["done"])
    except (basics.LauncherError, OSError, ValueError):
        return 0


def ran_to_its_end(s: studies.Study, r: studies.Round) -> Set[str]:
    """The runs of a round whose program was started and ended by itself, whatever came of it - failed and wrote nothing included. Not those Stop, or the
    end of the app, cut off or never let start: those are "not run yet"."""
    done = {p.run_id for p in r.proposals if p.state not in ("pending", "submitted")}
    if len(done) == len(r.proposals) or basics.only_written(s, r):
        return done
    try:
        rdir = basics.round_dir(s, r)
    except basics.LauncherError:
        return done
    rec = basics._read_record(rdir)
    codes = {**{k: x["code"] for k, x in night.read(rdir)["runs"].items() if x.get("code") is not None}, **(rec.get("exit_codes") or {})}
    done |= {k for k, c in codes.items() if c is not None and c != basics.STOPPED}
    if (rec.get("ended") or {}).get("reason") not in (None, "stopped") and not codes:        # (a launcher of the user's own: the round ended, and that is all that is known)
        done |= {p.run_id for p in r.proposals}
    return done


ARRIVE_S = 5.0                       # after a round's last run has ended: how long a result of a run that ended well may still be on its way
LATE: Dict[str, Dict[int, float]] = {}          # study -> its rounds that ended with such runs, since when: looked at again (loop.settle)
LOOK_S = 60.0                        # for so long the page asks again by itself, and says "still looking" - nobody is told that a run did not come back


def looking(s: studies.Study) -> Dict[int, float]:
    """The rounds whose last results are still looked for: {round: seconds since it ended}."""
    now = outside.now()
    return {k: now - since for k, since in (LATE.get(os.path.abspath(s.path)) or {}).items() if now - since < LOOK_S} if s.path else {}


class Unmatched(basics.LauncherError):
    """B7: most rows of a round came back with other inputs than their runs were sent."""
    code = "unmatched"

    def __init__(self, k: int, said: Dict[str, Any]) -> None:
        e = said.get("example") or {}
        super().__init__(f"Round {k} came back, and its rows do not match the runs that were sent: {said.get('far')} of "
                         f"{said.get('rows')} rows have other inputs. For example run {e.get('run')}: {e.get('column')} was sent as "
                         f"{e.get('sent')} and came back as {e.get('back')}. None of the round is counted. Count it by the runs' "
                         "numbers, or leave it out.")
        self.info = {"round": k, **said}


def refuse_unmatched(st: Dict[str, Any]) -> None:
    if st.get("round_state") == "unmatched":
        raise Unmatched(st["round"], st["report"]["match"])


def choose_unmatched(s: studies.Study, k: int, choice: Optional[str]) -> Dict[str, Any]:
    """B7: what the user says of a round that was not matched - `by_number` (its rows are its runs', by their numbers),
    `left_out`, or None (neither) - kept on the study beside `not_counted`; its table is written again. The round's status."""
    if choice not in (None, "by_number", "left_out"):
        raise basics.LauncherError(f"'{choice}': say by_number or left_out.")
    basics.get_round(s, k)
    for key in ("by_number", "left_out"):
        on = basics.round_choice(s, key) - {k} | ({k} if key == choice else set())
        if on:
            s.extra[key] = sorted(on)
        else:
            s.extra.pop(key, None)
    st = status(s, k)                                # (saves the study)
    if s.path and os.path.isfile(s.path):
        studies.save(s)
    return st


@dataclass
class _Read:
    """What a round's results folders hold."""
    rows: pd.DataFrame                               # the rows that count, with their run in `__run`, in file order
    src: Dict[str, str]                              # run_id -> its file
    lost: Dict[str, pd.DataFrame]                    # table -> the rows of no run (kept: they are results too)
    far: pd.DataFrame                                # rows whose inputs are not their run's (Judged.far)
    dup: int                                         # rows of a second file of a run: counted, not kept
    skipped: Dict[str, Any]                          # what reading skipped (B4)
    by_number: int                                   # rows placed by the run's number in the file's name (the last rule)
    bad: Dict[str, str]                              # run_id (or the file, when it is no run's) -> why its file is no result
    said: Dict[str, Any]                             # Judged.said
    bad_src: Dict[str, str]                          # ... -> that file


def _of_sent(s: studies.Study, r: studies.Round, df: pd.DataFrame, table: str, tol: float) -> pd.Series:
    """The rows that are a sent round's: of the inputs of a run of it, in a file made since it was sent."""
    out = pd.Series(False, index=df.index)
    made = df["__file"].map({f: basics._mtime(f) for f in df["__file"].unique()})
    for x in s.history:
        started = float(basics._read_record(basics.round_dir(s, x)).get("started") or 0) if x.round != r.round else 0.0
        if started:
            out |= matching._by_inputs(df, [p for p in x.proposals if p.table == table], tol).notna() & (made >= started)
    return out


def _dir_results(s: studies.Study, r: studies.Round, rdir: str, ready: Optional[Callable[[str, Optional[str]], bool]] = None,
                 fresh: Optional[Callable[[str], bool]] = None) -> _Read:
    """EV3: every file of the round's results folders (the pattern), each row given to its run (_match) and its inputs
    checked (_judge). ready: whether a file is fully written (B1) - one that is not is left for the next look. fresh:
    whether it was written since the round was sent - an older one is not this round's."""
    from svcore.sweep.io import skipped_merge
    R = basics.results_settings(s)
    parts, nums, notes = [], [], []
    lost: Dict[str, pd.DataFrame] = {}
    how = {"by_inputs": 0, "by_number": 0}
    bad_runs: Dict[str, str] = {}
    bad_src: Dict[str, str] = {}
    for d, props in places._by_results_dir(s, r).items():
        files = _sources(s, r.round, d, list(dict.fromkeys(q.table for q in props)))
        if fresh is not None:
            files = [f for f in files if fresh(f)]
        owner = matching._name_owner(s, r, props, files)
        if ready is not None and basics.merge_settings(s)["by"] == "app":     # a merged table is whole when it is read
            files = [f for f in files if ready(f, owner.get(f))]
        df = reading._rows_of(s, rdir, files)
        for f, why in (df.attrs.get("bad") or {}).items():       # RB-1: a file that is not a result fails ITS run
            rid = owner.get(f) or matching._index_owner(props, [f], d).get(f) or f
            bad_runs[rid], bad_src[rid] = f"{os.path.basename(f)} {why}", f
        if df.empty:
            continue
        notes.append(df.attrs.get("skipped"))
        others = [] if places.per_round(s) else [p for x in s.history if x.round != r.round for p in x.proposals if p.table == props[0].table]
        if others:                                   # one folder for every round: rows of another round's inputs, and of none of this one's, are never
            theirs = matching._by_inputs(df, others, R["tol"]).notna() & matching._by_inputs(df, props, R["tol"]).isna()      # given to a run here by a number in the file's name
            if basics.only_written(s, r):                   # (nobody sent this one: a file made since another round was sent, of a run of it, is that round's)
                theirs |= _of_sent(s, r, df, props[0].table, R["tol"])
            if theirs.any():
                df = df[~theirs].reset_index(drop=True)
            if df.empty:
                continue
        df["__run"], num, n = matching._match(s, df, props, owner, d, R["tol"])
        how = {k2: how[k2] + n[k2] for k2 in how}
        hit = df["__run"].notna()
        if (~hit).any():
            left = df[~hit].drop(columns="__run")
            if others:                               # (nor are the files of another round's runs "rows of no run")
                files = list(dict.fromkeys(map(str, left["__file"])))
                left = left[~left["__file"].astype(str).isin(list({**matching._name_owner(s, r, others, files), **matching._index_owner(others, files, d)}))]
            if len(left):
                lost[props[0].table] = left
        parts.append(df[hit])
        nums.append(num[hit])
    rows = pd.concat(parts, ignore_index=True, sort=False) if parts else pd.DataFrame(columns=["__run", "__file"])
    j = matching._judge(s, r, rows, pd.concat(nums, ignore_index=True) if nums else pd.Series(dtype=bool), how)
    rows, dup = matching._newest_file(j.rows)                 # (a far file never takes the place of a good one)
    one = rows.drop_duplicates("__run", keep="last") if len(rows) else rows      # a file per run now
    src = dict(zip(one["__run"], one["__file"])) if "__file" in one.columns else {}
    return _Read(rows, {k2: str(v) for k2, v in src.items()}, lost, j.far, dup, skipped_merge(notes), how["by_number"], bad_runs, j.said, bad_src)
REPORT_JSON = "round_report.json"


def _merge_values(s: studies.Study, k: int, table: str) -> Dict[str, Any]:
    k, rdir = places._round_path(s, k)
    return {"round_dir": rdir, "round": k, "table": table, "study_dir": s.folder, "results_dir": places.read_dir(s, table, k),
            "out": os.path.join(rdir, f"merged_{table}.csv")}


def merged_file(s: studies.Study, k: int, table: str) -> str:
    """The one file the round's rows are read from when the app does not merge: the wrapper's (`merge.file`) or
    what the user's program wrote (`{{out}}`)."""
    m, v = basics.merge_settings(s), _merge_values(s, k, table)
    if m["by"] == "file":
        f = ph.render(m["file"], v, "raw", "merge.file")
        return os.path.normpath(f if os.path.isabs(f) else os.path.join(s.folder, f))
    return v["out"]


def run_merge(s: studies.Study, k: Optional[int] = None) -> List[str]:
    """Run the user's merge program for each table of the round (cwd = the round folder, no shell, output to
    submit.log); refused with what to change when it fails or writes nothing."""
    m = basics.merge_settings(s)
    if m["by"] != "command":
        return []
    if not m["command"]:
        # it runs in the round's folder: a script beside the study is named by {{study_dir}}, not by a bare name
        raise basics.LauncherError("Merge by my program: the command is empty. Give it, e.g. "
                            "[\"python\", \"{{study_dir}}/merge.py\", \"{{results_dir}}\", \"{{out}}\"] "
                            "(it runs in the round's folder: name your script by {{study_dir}}).")
    k, rdir = places._round_path(s, k)
    log = os.path.join(rdir, "submit.log")
    outs = []
    for tid in dict.fromkeys(p.table for p in basics.get_round(s, k).proposals):
        v = _merge_values(s, k, tid)
        args = ph.render_args(m["command"], v, {"study_cli": basics.study_cli()}, "merge.command")
        code = processes._run_command(args, rdir, log)
        if code != 0 or not os.path.isfile(v["out"]):
            raise basics.LauncherError(f"The merge program of round {k} " + (f"exited with {code}" if code else f"wrote no {v['out']}")
                                + f" - its output is in {log}. Fix it, then *Read the results again*.")
        outs.append(v["out"])
    return outs


def _sources(s: studies.Study, k: int, d: str, tables: Sequence[str]) -> List[str]:
    """The files a results folder's rows are read from: the folder's files (the app) or the one merged file."""
    m = basics.merge_settings(s)
    if m["by"] == "app":
        return [f for f in places._result_files(s, d) if not f.endswith(".tmp")]
    return [f for f in dict.fromkeys(merged_file(s, k, t) for t in tables) if os.path.isfile(f)]


def matched_mode(s: studies.Study) -> bool:
    """EV3 / EV4: rows read and matched to runs (a results folder, or a merge that is not the app's)."""
    return bool(basics.results_settings(s)["dir"]) or basics.merge_settings(s)["by"] != "app"


def _live(state: str, code: Optional[int], times: Optional[List[Optional[float]]], ended: Optional[int] = None) -> str:
    """A run's state as the live table says it: queued / running / done / failed / timed out / no results. ended: the code its
    program ended with, known before the round is over."""
    if state == "submitted":
        if ended and times and times[1]:
            return "timed_out" if ended == basics.TIMED_OUT else "failed"
        return "running" if times and times[0] and not times[1] else "queued" if not times else "arriving" if times[1] else "running"
    if state == "failed" and code == basics.TIMED_OUT:
        return "timed_out"
    return state


NO_RESULT_SHOWN = 200                # the runs without a result the report names (the count says how many in all)


def round_report(s: studies.Study, st: Dict[str, Any], rec: Dict[str, Any], columns: Sequence[str],
                 ended: Optional[Dict[str, Any]] = None, skipped: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """EV4: the check of a round - sent, back, missing, failed (exit code / time limit), rows of no run, duplicate rows,
    the outputs Columns expects that no row has. B1: why the round ended (`ended.reason`, one of END_REASONS; None while
    it runs). B2: `partial` - merged before the round ended (*Merge now*: a snapshot), or stopped by Stop now with runs
    that gave no result; `no_result` the runs without a result. B4: `skipped` - the empty lines / rows of empty cells the reading skipped, by file and line."""
    runs = st["runs"]
    failed = [{"run_id": x["run_id"], "code": x.get("code"), "timed_out": x.get("live") == "timed_out",
               **({"reason": x["reason"]} if x.get("reason") else {})}
              for x in runs if x["state"] == "failed"]
    expected = sorted({c for t in s.tables for c, role in (t.roles or {}).items() if role == "output"})
    none = [x["run_id"] for x in runs if x["state"] != "done"]
    return {"round": st["round"], "sent": len(runs), "back": st["counts"]["done"], "missing": st["counts"]["missing"],
            "stopped": sum(1 for x in runs if x.get("live") in ("stopped", "not_started")),       # (of the missing: Stop ended them, or never let them start)
            "running": st["counts"]["submitted"], "failed": failed, "timed_out": sum(1 for f in failed if f["timed_out"]),
            "unmatched": st.get("unmatched", 0), "duplicates": st["duplicates"],
            "outputs_missing": [c for c in expected if c not in columns] if st["counts"]["done"] else [],
            "merge": basics.merge_settings(s)["by"], "finished": st["finished"], "at": outside.now(),
            "ended": {k2: ended[k2] for k2 in ("reason", "at", "detail") if k2 in ended} if ended else None,
            # B2: partial - merged before the round ended, or the round was stopped with runs that gave no result
            "partial": bool(rec) and (not ended or (ended.get("reason") == "stopped" and bool(none))),
            "no_result": none[:NO_RESULT_SHOWN], "no_result_count": len(none),
            "skipped": skipped or {"rows": 0, "where": []},
            **({"merge_error": str(rec["merge_error"])} if rec.get("merge_error") else {})}


def merge(s: studies.Study, k: Optional[int] = None) -> Dict[str, Any]:
    """*Merge now* / *Merge again* (and `study merge`) - one command: the user's program run (by command) on the files
    there now, the round's rows read again, the round's table and report written. B2: on a round still running (or
    stopped) it is a snapshot - the report says `partial` and names the runs without a result; the round's own merge
    still runs once when it ends (end_round). Returns the report."""
    rdir = basics.round_dir(s, basics.get_round(s, k))
    # one merge of a round at a time: Merge now pressed while the round ends waits for its end's merge (or the end
    # waits for it) - the user's program never writes the round's table twice at once, and the last one written is
    # the round's final merge (after the end, Merge again IS that merge, on everything)
    with _round_lock(rdir):
        run_merge(s, k)
        with basics._RECORD_LOCK:
            rec = basics._read_record(rdir)
            if rec.get("ended") and rec.pop("merge_error", None) is not None:      # C7: merged now - the error is gone
                basics._write_record(rdir, rec)
        return status(s, k, snapshot=True)["report"]


def _round_lock(rdir: str) -> threading.RLock:
    """The round's merge lock (re-entrant: a snapshot that finds the round has ended runs its end inside it)."""
    with basics._RECORD_LOCK:
        return _END_LOCKS.setdefault(os.path.abspath(rdir), threading.RLock())
END_REASONS = ("runs_ended", "results_in", "time_limit", "queue_gone", "stopped")
_SEEN: Dict[str, Dict[str, Any]] = {}            # round folder -> its record's start, file -> [size, mtime, seen since]
_END_LOCKS: Dict[str, threading.RLock] = {}      # round folder -> held while its merge runs (its end, Merge now)


def _settled(rdir: str, started: Any, path: str, settle: float, now: float) -> bool:
    """The file's size and modification time unchanged for `settle` s - as seen by earlier looks of this round, or by
    the file's own modification time (a result written before the app looked)."""
    try:
        st = os.stat(path)
    except OSError:
        return False
    mem = _SEEN.get(rdir)
    if mem is None or mem.get("started") != started:
        mem = _SEEN[rdir] = {"started": started, "files": {}}
    sig = (st.st_size, st.st_mtime_ns)
    old = mem["files"].get(path)
    if old is None or old[0] != sig:
        mem["files"][path] = (sig, now)
        since = now
    else:
        since = old[1]
    return now - since >= settle or 0 <= now - outside.of_file(st.st_mtime) >= settle


def status(s: studies.Study, k: Optional[int] = None, collect: bool = True, save: bool = True,
           snapshot: bool = False) -> Dict[str, Any]:
    """Each run of the round: done (a result found, fully written), failed (a marker, or its command failed),
    submitted, or missing (the round timed out). The proposals in the history marked. The /api shape
    (tests/fixtures/sweeps/launcher_status.json).
    B1: when the round has ended (end_round: every run's process ended, every result in, the time limit, the queue
    check, Stop now) its merge runs once and the round's table (collected_<table>.csv, the whole table) and its report
    are written - with `collect`; a round still running is only looked at. snapshot (B2, *Merge now*): the table and
    the report written now from what is there (the report says partial until the round has ended)."""
    r = basics.get_round(s, k)
    rdir = basics.round_dir(s, r)
    key = os.path.abspath(rdir)
    rec = night.settle(s, r, rdir, basics._read_record(rdir))             # U1: its runner is gone - the round is stopped
    codes = rec.get("exit_codes") or {}
    times = {**(rec.get("times") or {}), **(night.times(rdir) if rec and not rec.get("finished") else {}), **basics._TIMES.get(key, {})}
    live_codes = {k2: x.get("code") for k2, x in night.read(rdir)["runs"].items()} if rec and not rec.get("finished") else {}
    timeout = basics.round_timeout(s)
    # past the round's time limit: what has not come back is missing (a farm's submit has returned long before - C3)
    late = bool(timeout and rec.get("started") and outside.now() - rec["started"] > timeout)
    fin = float(rec.get("finished") or 0.0)
    farm = basics.farm_settings(s)
    gone = processes._poll_gone(s, r, rdir, rec, farm) if fin else set()     # C4: before the results are read (no race)
    # C1 / C2 / C7 / Stop now: the round's command ended and nothing more will come for a run with no result
    # (a record written before C1 has no run_as: the study's own setting then)
    wrapper = rec.get("run_as") == "wrapper" if "run_as" in rec or not rec else (
        s.launcher.run_as == "wrapper" and not s.launcher.local_workers and rec.get("mode") == "round")
    queued = farm["returns"] == "queued"
    stopped = bool(rec.get("stopped_at")) or bool(basics._STOPS.get(key) and basics._STOPS[key].is_set())
    closed = bool(fin and (stopped or rec.get("merge_error")))
    ended = rec.get("ended") if isinstance(rec.get("ended"), dict) else None
    by_time: set = set()                         # the runs only the time limit ended
    tables = {t.id: t for t in s.tables}
    in_dir = matched_mode(s)
    mby = basics.merge_settings(s)["by"]
    comp = basics.complete_settings(s)
    now = outside.now()
    # every command returned and that ended its runs (or nothing of the app's runs: no record; or the round has ended):
    # what is there is whole
    # (one command per table that is not a wrapper - a launcher that hands the runs on - ends no run by its return)
    procs_ended = bool(fin) and not queued and (rec.get("mode") == "run" or wrapper)
    every_ended = procs_ended or not rec or ended is not None

    def marker(rid: str, table: str) -> bool:
        return bool(comp["done_glob"]) and bool(glob.glob(os.path.join(s.folder, ph.render(
            comp["done_glob"], {"run_id": rid, "table": table}, "raw", "status.done_glob"))))
    tab_of = {p.run_id: p.table for p in r.proposals}
    in_table = {p.run_id for p in r.proposals if p.state == "done"}         # as the study has it, before this look

    def ready(path: str, rid: Optional[str]) -> bool:
        """B1: the file is fully written - its run's process has ended, its marker is there, or it has settled."""
        if night.cut_off(rec, rid, path):
            return False
        if every_ended or (rid is not None and not queued and rid in codes) or (rid is not None and marker(rid, tab_of.get(rid, ""))):
            return True
        if comp["done_glob"] and rid is not None:
            return False                         # the study says when a result is whole: its marker
        return _settled(key, rec.get("started"), path, comp["settle"], now)
    fresh = _fresh(s, rec) if rec or not basics.only_written(s, r) else _since_written(r)
    choice = "by_number" if r.round in basics.round_choice(s, "by_number") else ""
    rows = pd.DataFrame(columns=["__run", "__file"])
    far = pd.DataFrame(columns=["__run", "__file", "__state"])
    said: Dict[str, Any] = {}
    src: Dict[str, str] = {}
    lost: Dict[str, pd.DataFrame] = {}
    dup = 0
    skipped: Dict[str, Any] = {"rows": 0, "where": []}
    by_number = 0
    bad_runs: Dict[str, str] = {}                # RB-1: run_id -> why its result file is no result (the run failed)
    if in_dir:                                   # EV3: the results folder, each row given to its run
        got = _dir_results(s, r, rdir, ready, fresh)
        rows, src, lost, far, dup, skipped, by_number, bad_runs, said = (
            got.rows, got.src, got.lost, got.far, got.dup, got.skipped, got.by_number, got.bad, got.said)
    in_rows = set(rows["__run"].unique()) if len(rows) else set()
    far_runs = dict(zip(far["__run"], far["__state"])) if len(far) else {}
    # B1: the user's merge program (or the wrapper's file) has not made the round's table yet - a run's result is seen
    # in the results folder by its name (that tells when the round has ended; its rows come from the merged table)
    raw: set = set()
    raw_how = ""                                 # how the results were seen: by their names, or by their count
    if in_dir and mby != "app" and not ended:
        for d, props in places._by_results_dir(s, r).items():
            # only this round's files: a results folder every round shares holds the earlier rounds' too
            files = [f for f in places._result_files(s, d) if not f.endswith(".tmp")
                     and (fresh(f) if "before" in rec else basics._mtime(f) >= float(rec.get("started") or 0))]
            owner = matching._name_owner(s, r, props, files)
            owner.update({f: rid for f, rid in matching._index_owner(props, files, d).items() if f not in owner})
            mine = {rid for f, rid in owner.items() if ready(f, rid)}
            if len(mine) < len(props) and sum(1 for f in files if ready(f, owner.get(f))) >= len(props):
                # the names say nothing (or not enough): as many whole result files as runs - the folder's runs are in
                mine = {p.run_id for p in props}
                raw_how = "count"
            raw |= mine
        raw_how = raw_how or "names"
    # results by table: one listing per table, not one glob per run (thousands of runs in a folder)
    hits_of: Dict[str, List[str]] = {}
    for tid in ({p.table for p in r.proposals} if not in_dir else ()):
        ids = {p.run_id for p in r.proposals if p.table == tid}
        n = len(next(iter(ids)))
        for f in glob.glob(places._result_glob(s, tid, "*")):
            if f.endswith(".tmp") or not fresh(f):
                continue
            name = os.path.relpath(f, s.folder)
            for i in range(len(name) - n + 1):
                if name[i:i + n] in ids and places._matches(s, tid, name[i:i + n], f):
                    if ready(f, name[i:i + n]):
                        hits_of.setdefault(name[i:i + n], []).append(f)
                    break
    # L1: a run whose result was read keeps it when its file has moved aside (the folder emptied before another round, a hand):
    # only sending the run again (its state is not "done" then) puts something else in its place
    kept = _read_before(s, r, rdir, {p.run_id for p in r.proposals if p.state == "done"} - in_rows - set(far_runs) - set(hits_of))
    runs = []
    run_limit = basics.run_settings(s)["timeout"]
    files_of: Dict[str, List[Tuple[studies.Proposal, str]]] = {}
    pending_by_values: List[studies.Proposal] = []
    for p in r.proposals:
        hits = hits_of.get(p.run_id, []) or ([src[p.run_id]] if p.run_id in src else [])
        marked = s.launcher.status.failed_glob and glob.glob(os.path.join(s.folder, ph.render(
            s.launcher.status.failed_glob, {"run_id": p.run_id, "table": p.table}, "raw", "status.failed_glob")))
        # a run's exit code - its own (run mode), else its table's command's (round mode: one command per table)
        code = codes.get(p.run_id, codes.get(p.table) if rec.get("mode") == "round" else None)
        if p.run_id in kept and not hits:
            state, res = "done", None
        elif p.run_id in bad_runs and p.run_id not in in_rows:
            state, res = "failed", None
        elif p.run_id in far_runs and p.run_id not in in_rows:
            state, res = "missing", None                 # it came back, with other inputs than it was sent: not its result
        elif hits or p.run_id in raw:
            if len(hits_of.get(p.run_id, [])) > 1:
                dup += len(hits_of[p.run_id]) - 1
            state, res = "done", (sorted(hits, key=basics._newest)[-1] if hits else None)
        elif marked or (code is not None and code not in (0, basics.STOPPED)):
            state, res = "failed", None
        elif code == basics.STOPPED:                        # Stop ended it, or never let it start: not a failure of the program's (its word: _say_why)
            state, res = "missing", None
        elif p.state == "pending" and not rec:
            state, res = "pending", None
        else:
            # one command per run (run mode) and that command is done, or the wrapper that ran the round has ended
            # (C1): nothing more will come for it - unless the command only queued it (C2: submit_returns "queued")
            over = bool(fin) and not queued and (
                (rec.get("mode") == "run" and p.run_id in codes and outside.now() - fin > max(2.0, ARRIVE_S + 1))
                or (rec.get("mode") == "round" and wrapper))
            over = over or closed or p.run_id in gone or ended is not None      # ended: nothing more is waited for
            if late and not over:
                by_time.add(p.run_id)
            state, res = ("missing" if late or over else "submitted"), None
            pending_by_values.append(p)
        tm = times.get(p.run_id)
        plog = basics.run_log(rdir, p.run_id)
        runs.append({"run_id": p.run_id, "run_index": studies.run_index(p), "table": p.table, "state": state, "result": res and os.path.relpath(res, s.folder).replace(os.sep, "/"),
                     "live": _live(state, code, tm, live_codes.get(p.run_id)), "code": code,
                     "seconds": round((tm[1] or outside.now()) - tm[0], 2) if tm and tm[0] else None,
                     "log": os.path.relpath(plog, s.folder).replace(os.sep, "/") if os.path.isfile(plog) else None})
        if p.run_id in far_runs and state == "missing":
            runs[-1]["live"] = far_runs[p.run_id]
        if p.run_id in bad_runs and state == "failed":
            runs[-1].update(reason=bad_runs[p.run_id], why={"code": "bad_file", "said": bad_runs[p.run_id]})
        elif state == "failed" and code == basics.TIMED_OUT and run_limit:
            runs[-1]["reason"] = (f"ran longer than {run_limit:g} s (the run's time limit) and was stopped. Raise the limit in "
                                  "Run > Advanced, or see the run's log for where it hung.")
            runs[-1]["why"] = {"code": "time_limit", "limit_s": run_limit}
        if state == "failed" or (state == "done" and (not in_dir or p.run_id in in_rows or p.run_id in kept)):
            p.state = state                      # (a result seen only by its name waits for the merged table)
        elif state == "missing" and p.run_id in far_runs:
            p.state = "submitted"                # (counted before, when the user's choice about the round was another)
        if state == "done" and not in_dir and res:
            files_of.setdefault(p.table, []).append((p, res))
    # not found by run_id: by the run's input values (a launcher that names its results its own way)
    if pending_by_values and not in_dir and s.launcher.results.format == "csv_row":
        for tid in {p.table for p in pending_by_values}:
            want = [q for q in pending_by_values if q.table == tid]
            files = [f for f in glob.glob(places._result_glob(s, tid, "*")) if not f.endswith(".tmp") and fresh(f) and ready(f, None)]
            df = reading._plain_names(s, reading.read_small_csvs(files, source=True)) if files else pd.DataFrame()
            if df.empty:
                continue
            df["__run"] = matching.match_rows(df, want, {}, 1e-9)
            df, n = matching._newest_file(df[df["__run"].notna()])
            dup += n
            for rid in set(df["__run"]):
                p = next(q for q in want if q.run_id == rid)
                p.state = "done"
                entry = next(x for x in runs if x["run_id"] == rid)
                entry["state"] = entry["live"] = "done"
            rows = pd.concat([rows, df], ignore_index=True, sort=False)
    if files_of:                                 # the glob's files of the runs done: every row of each (B3)
        for tid, items in files_of.items():
            owner = {f: p.run_id for p, f in items}
            df = reading._rows_of(s, rdir, list(owner))
            for f, why in (df.attrs.get("bad") or {}).items():       # RB-1: seen by its name, but not a result
                q = next(p for p, g in items if g == f)
                q.state = "failed"
                entry = next(x for x in runs if x["run_id"] == q.run_id)
                entry.update(state="failed", live="failed", result=None, reason=f"{os.path.basename(f)} {why}", why={"code": "bad_file", "said": f"{os.path.basename(f)} {why}"})
            if not df.empty:
                df["__run"] = df["__file"].map(owner)
                rows = pd.concat([rows, df], ignore_index=True, sort=False)
                skipped = reading._skipped_sum(skipped, df.attrs.get("skipped"))
        j = matching._judge(s, r, rows.reset_index(drop=True), pd.Series(True, index=range(len(rows))), {})      # found by the run's id
        rows, far, said = j.rows, j.far, j.said
        of = dict(zip(far["__run"], far["__state"])) if len(far) else {}
        for p, x in zip(r.proposals, runs):
            if p.run_id in of and x["state"] == "done":
                p.state = "submitted"
                x.update(state="missing", live=of[p.run_id], result=None)
    timed_out = late and (not fin or any(x["state"] == "missing" for x in runs if x["run_id"] in by_time))
    counts = {k2: sum(1 for x in runs if x["state"] == k2) for k2 in ("submitted", "done", "failed", "missing")}
    finished = counts["submitted"] == 0 and not any(x["state"] == "pending" for x in runs)
    if collect and rec and finished and not ended and (fin or late or stopped):
        # B1: the round has just ended - its merge, once (end_round is idempotent); then read again from what it made
        why = ("stopped" if stopped else "time_limit" if by_time else
               "queue_gone" if any(x["run_id"] in gone for x in runs if x["state"] == "missing") else
               "runs_ended" if procs_ended else "results_in")
        rec = end_round(s, r.round, why, raw_how if why == "results_in" and raw_how else ("rows" if why == "results_in" else ""))
        if mby != "app":                         # the user's program (or the wrapper's file) made the table: read it
            return status(s, k, collect, save, snapshot)
        ended = rec.get("ended")
    _say_why(s, runs, r.proposals, far, rdir, stopped)
    path = os.path.abspath(s.path) if s.path else ""
    if path and ended is None and r.round in LATE.get(path, {}):      # (sent again: its results are looked for anew when it ends)
        LATE[path].pop(r.round)
    if path and ended is not None:
        if any(isinstance(w := x.get("why"), dict) and w.get("code") == "no_file" for x in runs):
            LATE.setdefault(path, {}).setdefault(r.round, float(ended.get("at") or outside.now()) - (LOOK_S if ended.get("reason") == "stopped" else 0))      # (a stopped round, or one the app was closed in, says so and can go on: read when it lands, and not waited for)
        elif collect and path in LATE:               # (a look alone says nothing of what the study has)
            LATE[path].pop(r.round, None)
            if not LATE[path]:
                LATE.pop(path, None)
    write = collect and (snapshot or not rec or (ended is not None and (
        float(rec.get("collected_at") or 0) < float(ended["at"])
        # (a result that came after the round had ended: a program the app had started went on without it)
        or bool(len(rows)) and any(x["state"] == "done" and x["run_id"] not in in_table for x in runs) or (str(rec.get("choice") or "") != choice and bool(len(rows) or len(far))))))
    if write:
        if kept:
            rows = pd.concat([*([rows] if len(rows) else []), *kept.values()], ignore_index=True, sort=False)      # (an empty one would make whole numbers of 19 digits floats)
        tbl = {tid: g for tid, g in rows[rows["__run"].isin({x["run_id"] for x in runs if x["state"] == "done"})].groupby(
            rows["__run"].map(tab_of), sort=False)} if len(rows) else {}
        collected._collect(s, r, rdir, tbl, tables, lost, far, _no_result(runs, rec, far))
    if save and s.path:
        studies.save(s)
    out = {"study": s.name, "round": r.round, "counts": counts, "runs": runs, "duplicates": dup,
           "timed_out": timed_out, "finished": finished}
    if in_dir:
        out["unmatched"] = sum(len(v) for v in lost.values())
    for x in runs:                                 # the live table: a run that ended with no result
        if x["state"] == "missing" and x["live"] not in ("far", "unmatched", "stopped", "not_started"):
            x["live"] = "missing"
    cols: List[str] = []
    for tid in {p.table for p in r.proposals}:
        try:
            cols += list(pd.read_csv(os.path.join(rdir, f"collected_{tid}.csv"), nrows=0).columns)
        except (OSError, ValueError):
            pass
    report = round_report(s, out, rec, cols, ended, skipped)
    if by_number:
        report["rows_by_number"] = by_number             # rows given to their run by the run's number in the file's name
    if said:
        report["match"] = said
    if kept:
        report["kept"] = {"n": len(kept), "where": _where_kept(s, r)}
    odd = [x["run_index"] for x in runs if x.get("note")]
    if odd:                                          # kept, and said: the program ended with an error after writing
        report["exit_with_result"] = {"runs": odd[:NO_RESULT_SHOWN], "count": len(odd)}
    out["round_state"] = "unmatched" if said.get("state") == "unmatched" else "ok"
    moved = places._read_mark(places._bases(s)["results"]).get("instead_of") if s.path and rec else None
    if moved:
        report["folder"] = moved
    out["report"] = report
    if write and rec:
        atomic_write(os.path.join(rdir, REPORT_JSON), json.dumps(out["report"]))
        if ended is not None and not snapshot:
            with basics._RECORD_LOCK:
                now_rec = basics._read_record(rdir)
                now_rec["collected_at"] = outside.now()
                now_rec["choice"] = choice
                basics._write_record(rdir, now_rec)
    return out


def _read_before(s: studies.Study, r: studies.Round, rdir: str, want: Set[str]) -> Dict[str, pd.DataFrame]:
    """The rows the round's own table has of these runs' results: run_id -> its rows, as `_collect` takes them."""
    out: Dict[str, pd.DataFrame] = {}
    for tid in dict.fromkeys(p.table for p in r.proposals if p.run_id in want):
        try:
            df = pd.read_csv(os.path.join(rdir, f"collected_{tid}.csv"), dtype={"run_id": str}, low_memory=False)
        except (OSError, ValueError):
            continue
        if "run_id" not in df.columns or "state" not in df.columns:
            continue
        # (the app's word of a run without a result; a program's own `state` is any other)
        df = df[df["run_id"].isin(want) & ~df["state"].isin(["failed", "not_run", "foreign", "far", "unmatched"])]
        for rid, g in df.groupby("run_id", sort=False):
            out[str(rid)] = g.drop(columns=[c for c in ("run_id", "round", "state", "matched") if c in g.columns]).assign(__run=str(rid))
    return out


def _where_kept(s: studies.Study, r: studies.Round) -> str:
    """The `old_<date-time>` folders beside the round's results folder that hold files moved aside, from the study's folder; "": none."""
    top = {os.path.dirname(os.path.abspath(places.read_dir(s, t.id, r.round))) for t in s.tables}
    return ", ".join(basics._rel(s, d) for x in sorted(top) for d in sorted(glob.glob(os.path.join(glob.escape(x), "old_*"))) if os.path.isdir(d) and any(fs for _d, _s, fs in os.walk(d)))


# why a run has no result: every code the page has words for (frontend i18n rxWhy_*)
RUN_WHY = ("bad_file", "exit", "far", "marker", "no_file", "not_back", "not_started", "stopped", "time_limit", "unmatched")


def _say_why(s: studies.Study, runs: List[Dict[str, Any]], props: Sequence[studies.Proposal], far: pd.DataFrame, rdir: str, halted: bool = False) -> None:
    """C3: a run without a result says why, short - `why` {code, ...} for the page, `reason` in words - with the values it
    was sent; one that ended with an error and still wrote a good result carries a `note`."""
    logs = 0
    got = set(night.read(rdir)["runs"])
    began = got if got & {p.run_id for p in props} or os.path.isfile(os.path.join(rdir, night.JOURNAL)) else None      # (None: not kept - a farm, a round of before)
    first = far.drop_duplicates("__run").set_index("__run") if len(far) else far
    for p, x in zip(props, runs):
        code = x["code"]
        if x["state"] == "done":
            if code not in (None, 0):
                x["note"] = {"code": "exit_with_result", "exit": code}
            continue
        if x["state"] not in ("failed", "missing"):
            continue
        x["values"] = dict(p.values)
        if x.get("why"):
            continue
        if x["live"] in ("far", "unmatched"):
            c = first.at[p.run_id, "__col"] if p.run_id in first.index else None
            sent, back = (p.values.get(c), matching._plain(first.at[p.run_id, f"{c}_returned"])) if isinstance(c, str) else (None, None)
            x["why"] = {"code": x["live"], **({"column": c, "sent": sent, "back": back} if sent is not None else {})}
            x["reason"] = (f"it came back with {c} = {back}, and was sent {sent}." if sent is not None else
                           "most rows of the round came back with other inputs than their runs were sent.")
        elif (code == basics.STOPPED or code is None and halted) and began is not None and p.run_id not in began:
            x["why"], x["reason"], x["live"] = {"code": "not_started"}, "the round was stopped before this run started.", "not_started"
        elif code == basics.STOPPED or code is None and halted and began is not None and p.run_id in began:
            x["why"], x["reason"], x["live"] = {"code": "stopped"}, "stopped before it ended.", "stopped"
        elif code not in (None, 0):
            said = processes._last_said(basics.run_log(rdir, p.run_id)) if logs < NO_RESULT_SHOWN else ""
            logs += 1
            unread = logs > NO_RESULT_SHOWN          # (its log is not read: what it said is not known, which is not "nothing")
            x["why"] = {"code": "exit", "exit": code, "said": said}
            x["reason"] = said or f"the program ended with exit code {code}{'' if unread else ' and printed nothing'}."
        elif x["state"] == "failed":
            x["why"], x["reason"] = {"code": "marker"}, "the run's failure file is there."
        elif code == 0:
            x["why"], x["reason"] = {"code": "no_file"}, "the program ended, and no result file of this run was found."
        else:
            x["why"], x["reason"] = {"code": "not_back"}, "no result came back."


def _no_result(runs: List[Dict[str, Any]], rec: Dict[str, Any], far: pd.DataFrame) -> Dict[str, str]:
    """The sent runs with no result, for the kept table: run_id -> failed | not_run (stopped, or never started). Not a run
    still awaited, nor one whose own rows are in the table as far."""
    back = set(far["__run"]) if len(far) else set()
    halted = bool(rec.get("stopped_at"))
    out = {}
    for x in runs:
        if x["state"] in ("failed", "missing") and x["run_id"] not in back:
            never = x["code"] == basics.STOPPED or (x["code"] is None and halted)
            out[x["run_id"]] = "not_run" if never and x["live"] != "timed_out" else "failed"
    return out


def _since_written(r: studies.Round) -> Callable[[str], bool]:
    """Of a round nobody sent from here: a result is the user's own program's when it was made since the round was written - a file that was there
    before it, of the same number or the same inputs, is an earlier run's. (A clock that is behind: its runs are sent, and nothing is lost.)"""
    try:
        at = datetime.datetime.fromisoformat(r.date).timestamp()
    except (TypeError, ValueError):
        return lambda f: True

    def new(f: str) -> bool:
        try:
            return os.stat(f).st_mtime >= at - 2
        except OSError:
            return False
    return new


def _fresh(s: studies.Study, rec: Dict[str, Any]) -> Callable[[str], bool]:
    """B1: whether a result file was written since the round was sent: it was not there then, or it has changed (its size
    or time - `before` of the round's record). By what was there and not by the clock: a file system that keeps times to
    two seconds, or a server whose clock is behind, would lose good files. A round sent before this was kept: every file."""
    old = rec.get("before")
    # one folder for every round: a file written since a later round was sent is that round's - never this one's, read again (its values
    # taken for the earlier run's, its rows for "rows of no run")
    later = [] if places.per_round(s) or not rec.get("started") else [
        x["before"] for r in s.history if isinstance((x := basics._read_record(basics.round_dir(s, r))).get("before"), dict) and float(x.get("started") or 0) > float(rec["started"])]

    def new(f: str) -> bool:
        if later:
            try:
                now = basics._stat(f)
            except OSError:
                return False
            if any(list(b.get(basics._rel(s, f)) or []) != now for b in later):
                return False
        if not isinstance(old, dict) or not old:
            return True
        was = old.get(basics._rel(s, f))
        if was is None:
            return True
        try:
            return list(was) != basics._stat(f)
        except OSError:
            return False
    return new


def _there_before(s: studies.Study, r: studies.Round, rdir: str, again: Optional[set] = None) -> Dict[str, List[int]]:
    """The result files there now, as the round is sent: not its results (_fresh). again (runs sent again): the files the
    other runs' results are in stay the round's."""
    files: List[str] = []
    keep: set = set()
    if matched_mode(s):
        for d, props in places._by_results_dir(s, r).items():
            files += _sources(s, r.round, d, list(dict.fromkeys(q.table for q in props)))
            if basics.merge_settings(s)["by"] != "app":     # its table is read from the merged file, its end seen in the folder
                files += places._result_files(s, d)
        if again is not None and files:
            got = _dir_results(s, r, rdir, None, _fresh(s, basics._read_record(rdir)))
            # (one that cannot be read is its run's too: sent again without it, that run "wrote no result file")
            keep = {basics._fkey(f) for rid, f in [*got.src.items(), *got.bad_src.items()] if rid not in again}
    else:
        for tid in dict.fromkeys(p.table for p in r.proposals):
            hits = [f for f in glob.glob(places._result_glob(s, tid, "*")) if os.path.isfile(f)]
            files += hits if again is None else [f for f in hits if any(i in f for i in again)]
    out = {}
    for f in files:
        if basics._fkey(f) not in keep:
            try:
                out[basics._rel(s, f)] = basics._stat(f)
            except OSError:
                continue
    return out


def end_round(s: studies.Study, k: Optional[int], reason: str, detail: str = "") -> Dict[str, Any]:
    """B1: the round has ended (`reason`, one of END_REASONS) - the user's merge program (by command) runs now, ONCE:
    a second call, from the pool's end and from a status look at the same moment, does nothing. The record says why
    and when (`ended`); the next status with collect writes the round's table and its report. A merge that fails is
    said in the record (C7: `merge_error`) - the round has ended all the same. detail (results_in): how the results were
    seen - `rows` (matched to their runs), `names` (a run's id or number in its file's name), `count` (as many whole
    result files as runs). Returns the record."""
    r = basics.get_round(s, k)
    rdir = basics.round_dir(s, r)
    with _round_lock(rdir):
        rec = basics._read_record(rdir)
        if not rec or rec.get("ended"):
            return rec
        err = ""
        # a record from before B1 (no `ends`) had its merge run when its commands returned
        if rec.get("ends") and basics.merge_settings(s)["by"] == "command":
            try:
                run_merge(s, r.round)
            except (ValueError, OSError) as e:
                err = str(e)
                basics._note(rdir, err)
        with basics._RECORD_LOCK:
            rec = basics._read_record(rdir)
            rec["ended"] = {"reason": reason if reason in END_REASONS else "runs_ended", "at": outside.now(),
                            **({"detail": detail} if detail else {})}
            if err:
                rec["merge_error"] = err
            basics._write_record(rdir, rec)
        basics._note(rdir, f"round {r.round} ended ({rec['ended']['reason']})" + ("" if err else
                    " - merged" if basics.merge_settings(s)["by"] == "command" and rec.get("ends") else ""))
    return rec


def wait(s: studies.Study, k: Optional[int] = None, timeout: Optional[float] = None, poll: float = 0.5,
         on_poll: Optional[Callable[[Dict[str, Any]], None]] = None) -> Tuple[int, Dict[str, Any]]:
    """Until every run of the round is done or failed: 0 all done, 4 some failed, 5 timed out. The time limit is
    `timeout`, else the round's (`status.timeout_s`); a round with neither ends when its runs end, are stopped (Stop
    now), leave the farm's queue (C4) or the merge fails (C7)."""
    t0 = outside.now()
    limit = timeout if timeout is not None else s.launcher.status.timeout_s
    while True:
        st = status(s, k)
        if on_poll:
            on_poll(st)
        if st["timed_out"]:
            return 5, st
        if st["finished"] and not processes.running(s, k):
            st = status(s, k)
            return (4 if st["counts"]["failed"] or st["counts"]["missing"] else 0), st
        if limit and outside.now() - t0 > limit:
            return 5, st
        outside.sleep(poll)
