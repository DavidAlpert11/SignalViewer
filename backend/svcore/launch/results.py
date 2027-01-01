"""What came back (5): the state of every run of a round (`status`), its end (`end_round`: the merge, once), its report, waiting for it."""
from __future__ import annotations

import copy
import datetime
import glob
import json
import os
import threading
import time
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
    return {k: now - since for k, since in list((LATE.get(os.path.abspath(s.path)) or {}).items()) if now - since < LOOK_S} if s.path else {}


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


class _Look:
    """One look at a round: what its record says, what is there of its results, and from both the state of each run. The steps are in the order
    `status` takes them; each leaves what the next ones need."""

    def __init__(self, s: studies.Study, r: studies.Round) -> None:
        self.s, self.r = s, r
        self.rdir = rdir = basics.round_dir(s, r)
        self.key = key = os.path.abspath(rdir)
        self.rec = rec = night.settle(s, r, rdir, basics._read_record(rdir))             # U1: its runner is gone - the round is stopped
        self.codes: Dict[str, int] = rec.get("exit_codes") or {}
        going = bool(rec) and not rec.get("finished")
        # what this process keeps of a folder is of the runs it sent itself: a round in it sent since by another (the app's manager) is not that one
        ours = (rec.get("here") or {}).get("pid") in (None, os.getpid())
        self.times = {**(rec.get("times") or {}), **(night.times(rdir) if going else {}), **(basics._TIMES.get(key, {}) if ours else {})}
        self.live_codes = {k2: x.get("code") for k2, x in night.read(rdir)["runs"].items()} if going else {}
        timeout = basics.round_timeout(s)
        # past the round's time limit: what has not come back is missing (a farm's submit has returned long before - C3)
        self.late = bool(timeout and rec.get("started") and outside.now() - rec["started"] > timeout)
        self.fin = float(rec.get("finished") or 0.0)
        farm = basics.farm_settings(s)
        self.gone = processes._poll_gone(s, r, rdir, rec, farm) if self.fin else set()     # C4: before the results are read (no race)
        # C1 / C2 / C7 / Stop now: the round's command ended and nothing more will come for a run with no result
        # (a record written before C1 has no run_as: the study's own setting then)
        self.wrapper = rec.get("run_as") == "wrapper" if "run_as" in rec or not rec else (
            s.launcher.run_as == "wrapper" and not s.launcher.local_workers and rec.get("mode") == "round")
        self.queued = farm["returns"] == "queued"
        self.stopped = bool(rec.get("stopped_at")) or ours and bool(basics._STOPS.get(key) and basics._STOPS[key].is_set())
        self.closed = bool(self.fin and (self.stopped or rec.get("merge_error")))
        self.ended: Optional[Dict[str, Any]] = rec["ended"] if isinstance(rec.get("ended"), dict) else None
        self.by_time: Set[str] = set()                         # the runs only the time limit ended
        self.in_dir = matched_mode(s)
        self.merge_by = basics.merge_settings(s)["by"]
        self.comp = basics.complete_settings(s)
        self.now = outside.now()
        # every command returned and that ended its runs (or nothing of the app's runs: no record; or the round has ended):
        # what is there is whole
        # (one command per table that is not a wrapper - a launcher that hands the runs on - ends no run by its return)
        self.procs_ended = bool(self.fin) and not self.queued and (rec.get("mode") == "run" or self.wrapper)
        self.every_ended = self.procs_ended or not rec or self.ended is not None
        self.tab_of = {p.run_id: p.table for p in r.proposals}
        self.in_table = {p.run_id for p in r.proposals if p.state == "done"}         # as the study has it, before this look
        self.fresh = _fresh(s, rec) if rec or not basics.only_written(s, r) else _since_written(r)
        self.choice = "by_number" if r.round in basics.round_choice(s, "by_number") else ""
        # what is there of its results
        self.rows = pd.DataFrame(columns=["__run", "__file"])
        self.far = pd.DataFrame(columns=["__run", "__file", "__state"])
        self.said: Dict[str, Any] = {}
        self.src: Dict[str, str] = {}
        self.lost: Dict[str, pd.DataFrame] = {}
        self.dup = 0
        self.skipped: Dict[str, Any] = {"rows": 0, "where": []}
        self.by_number = 0
        self.bad_runs: Dict[str, str] = {}                # RB-1: run_id -> why its result file is no result (the run failed)
        self.raw: Set[str] = set()
        self.raw_how = ""                                 # how the results were seen: by their names, or by their count
        self.hits_of: Dict[str, List[str]] = {}
        self.runs: List[Dict[str, Any]] = []
        self.files_of: Dict[str, List[Tuple[studies.Proposal, str]]] = {}
        self.waits: List[studies.Proposal] = []

    # ---- a file

    def _marker(self, rid: str, table: str) -> bool:
        return bool(self.comp["done_glob"]) and bool(glob.glob(os.path.join(self.s.folder, ph.render(
            self.comp["done_glob"], {"run_id": rid, "table": table}, "raw", "status.done_glob"))))

    def ready(self, path: str, rid: Optional[str]) -> bool:
        """B1: the file is fully written - its run's process has ended, its marker is there, or it has settled."""
        if night.cut_off(self.rec, rid, path):
            return False
        if self.every_ended or (rid is not None and not self.queued and rid in self.codes) or (rid is not None and self._marker(rid, self.tab_of.get(rid, ""))):
            return True
        if self.comp["done_glob"] and rid is not None:
            return False                         # the study says when a result is whole: its marker
        return _settled(self.key, self.rec.get("started"), path, self.comp["settle"], self.now)

    # ---- what is there

    def find(self) -> None:
        if self.in_dir:                                   # EV3: the results folder, each row given to its run
            got = _dir_results(self.s, self.r, self.rdir, self.ready, self.fresh)
            self.rows, self.src, self.lost, self.far, self.dup, self.skipped, self.by_number, self.bad_runs, self.said = (
                got.rows, got.src, got.lost, got.far, got.dup, got.skipped, got.by_number, got.bad, got.said)
            if self.merge_by != "app" and not self.ended:
                self._seen_by_name()
        else:
            self._found_by_glob()
        self.in_rows = set(self.rows["__run"].unique()) if len(self.rows) else set()
        self.far_runs = dict(zip(self.far["__run"], self.far["__state"])) if len(self.far) else {}
        # L1: a run whose result was read keeps it when its file has moved aside (the folder emptied before another round, a hand):
        # only sending the run again (its state is not "done" then) puts something else in its place
        self.kept = _read_before(self.s, self.r, self.rdir, self.in_table - self.in_rows - set(self.far_runs) - set(self.hits_of))

    def _seen_by_name(self) -> None:
        """B1: the user's merge program (or the wrapper's file) has not made the round's table yet - a run's result is seen
        in the results folder by its name (that tells when the round has ended; its rows come from the merged table)."""
        for d, props in places._by_results_dir(self.s, self.r).items():
            # only this round's files: a results folder every round shares holds the earlier rounds' too
            files = [f for f in places._result_files(self.s, d) if not f.endswith(".tmp")
                     and (self.fresh(f) if "before" in self.rec else basics._mtime(f) >= float(self.rec.get("started") or 0))]
            owner = matching._name_owner(self.s, self.r, props, files)
            owner.update({f: rid for f, rid in matching._index_owner(props, files, d).items() if f not in owner})
            mine = {rid for f, rid in owner.items() if self.ready(f, rid)}
            if len(mine) < len(props) and sum(1 for f in files if self.ready(f, owner.get(f))) >= len(props):
                # the names say nothing (or not enough): as many whole result files as runs - the folder's runs are in
                mine = {p.run_id for p in props}
                self.raw_how = "count"
            self.raw |= mine
        self.raw_how = self.raw_how or "names"

    def _found_by_glob(self) -> None:
        """Results by table: one listing per table, not one glob per run (thousands of runs in a folder)."""
        for tid in {p.table for p in self.r.proposals}:
            ids = {p.run_id for p in self.r.proposals if p.table == tid}
            n = len(next(iter(ids)))
            for f in glob.glob(places._result_glob(self.s, tid, "*")):
                if f.endswith(".tmp") or not self.fresh(f):
                    continue
                name = os.path.relpath(f, self.s.folder)
                for i in range(len(name) - n + 1):
                    if name[i:i + n] in ids and places._matches(self.s, tid, name[i:i + n], f):
                        if self.ready(f, name[i:i + n]):
                            self.hits_of.setdefault(name[i:i + n], []).append(f)
                        break

    # ---- each run

    def judge(self) -> None:
        run_limit = basics.run_settings(self.s)["timeout"]
        for p in self.r.proposals:
            state, res, code = self._state(p)
            tm = self.times.get(p.run_id)
            plog = basics.run_log(self.rdir, p.run_id)
            x = {"run_id": p.run_id, "run_index": studies.run_index(p), "table": p.table, "state": state, "result": res and os.path.relpath(res, self.s.folder).replace(os.sep, "/"),
                 "live": _live(state, code, tm, self.live_codes.get(p.run_id)), "code": code,
                 "seconds": round((tm[1] or outside.now()) - tm[0], 2) if tm and tm[0] else None,
                 "log": os.path.relpath(plog, self.s.folder).replace(os.sep, "/") if os.path.isfile(plog) else None}
            self.runs.append(x)
            if p.run_id in self.far_runs and state == "missing":
                x["live"] = self.far_runs[p.run_id]
            if p.run_id in self.bad_runs and state == "failed":
                x.update(reason=self.bad_runs[p.run_id], why={"code": "bad_file", "said": self.bad_runs[p.run_id]})
            elif state == "failed" and code == basics.TIMED_OUT and run_limit:
                x["reason"] = (f"ran longer than {run_limit:g} s (the run's time limit) and was stopped. Raise the limit in "
                               "Run > Advanced, or see the run's log for where it hung.")
                x["why"] = {"code": "time_limit", "limit_s": run_limit}
            if state == "failed" or (state == "done" and (not self.in_dir or p.run_id in self.in_rows or p.run_id in self.kept)):
                p.state = state                      # (a result seen only by its name waits for the merged table)
            elif state == "missing" and p.run_id in self.far_runs:
                p.state = "submitted"                # (counted before, when the user's choice about the round was another)
            if state == "done" and not self.in_dir and res:
                self.files_of.setdefault(p.table, []).append((p, res))
        if self.waits and not self.in_dir and self.s.launcher.results.format == "csv_row":
            self._found_by_values()
        if self.files_of:
            self._read_found()

    def _state(self, p: studies.Proposal) -> Tuple[str, Optional[str], Optional[int]]:
        """(its state, its result file, its exit code)"""
        rid, rec = p.run_id, self.rec
        hits = self.hits_of.get(rid, []) or ([self.src[rid]] if rid in self.src else [])
        marker = self.s.launcher.status.failed_glob
        marked = marker and glob.glob(os.path.join(self.s.folder, ph.render(marker, {"run_id": rid, "table": p.table}, "raw", "status.failed_glob")))
        # a run's exit code - its own (run mode), else its table's command's (round mode: one command per table)
        code = self.codes.get(rid, self.codes.get(p.table) if rec.get("mode") == "round" else None)
        if rid in self.kept and not hits:
            return "done", None, code
        if rid in self.bad_runs and rid not in self.in_rows:
            return "failed", None, code
        if rid in self.far_runs and rid not in self.in_rows:
            return "missing", None, code                 # it came back, with other inputs than it was sent: not its result
        if hits or rid in self.raw:
            if len(self.hits_of.get(rid, [])) > 1:
                self.dup += len(self.hits_of[rid]) - 1
            return "done", (sorted(hits, key=basics._newest)[-1] if hits else None), code
        if marked or (code is not None and code not in (0, basics.STOPPED)):
            return "failed", None, code
        if code == basics.STOPPED:                        # Stop ended it, or never let it start: not a failure of the program's (its word: _say_why)
            return "missing", None, code
        if p.state == "pending" and not rec:
            return "pending", None, code
        # one command per run (run mode) and that command is done, or the wrapper that ran the round has ended
        # (C1): nothing more will come for it - unless the command only queued it (C2: submit_returns "queued")
        over = bool(self.fin) and not self.queued and (
            (rec.get("mode") == "run" and rid in self.codes and outside.now() - self.fin > max(2.0, ARRIVE_S + 1))
            or (rec.get("mode") == "round" and self.wrapper))
        over = over or self.closed or rid in self.gone or self.ended is not None      # ended: nothing more is waited for
        if self.late and not over:
            self.by_time.add(rid)
        self.waits.append(p)
        return ("missing" if self.late or over else "submitted"), None, code

    def _entry(self, rid: str) -> Dict[str, Any]:
        return next(x for x in self.runs if x["run_id"] == rid)

    def _found_by_values(self) -> None:
        """Not found by run_id: by the run's input values (a launcher that names its results its own way)."""
        for tid in {p.table for p in self.waits}:
            want = [q for q in self.waits if q.table == tid]
            files = [f for f in glob.glob(places._result_glob(self.s, tid, "*")) if not f.endswith(".tmp") and self.fresh(f) and self.ready(f, None)]
            df = reading._plain_names(self.s, reading.read_small_csvs(files, source=True)) if files else pd.DataFrame()
            if df.empty:
                continue
            df["__run"] = matching.match_rows(df, want, {}, 1e-9)
            df, n = matching._newest_file(df[df["__run"].notna()])
            self.dup += n
            for rid in set(df["__run"]):
                next(q for q in want if q.run_id == rid).state = "done"
                self._entry(rid).update(state="done", live="done")
            self.rows = pd.concat([self.rows, df], ignore_index=True, sort=False)

    def _read_found(self) -> None:
        """The glob's files of the runs done: every row of each (B3)."""
        for tid, items in self.files_of.items():
            owner = {f: p.run_id for p, f in items}
            df = reading._rows_of(self.s, self.rdir, list(owner))
            for f, why in (df.attrs.get("bad") or {}).items():       # RB-1: seen by its name, but not a result
                q = next(p for p, g in items if g == f)
                q.state = "failed"
                said = f"{os.path.basename(f)} {why}"
                self._entry(q.run_id).update(state="failed", live="failed", result=None, reason=said, why={"code": "bad_file", "said": said})
            if not df.empty:
                df["__run"] = df["__file"].map(owner)
                self.rows = pd.concat([self.rows, df], ignore_index=True, sort=False)
                self.skipped = reading._skipped_sum(self.skipped, df.attrs.get("skipped"))
        j = matching._judge(self.s, self.r, self.rows.reset_index(drop=True), pd.Series(True, index=range(len(self.rows))), {})      # found by the run's id
        self.rows, self.far, self.said = j.rows, j.far, j.said
        of = dict(zip(self.far["__run"], self.far["__state"])) if len(self.far) else {}
        for p, x in zip(self.r.proposals, self.runs):
            if p.run_id in of and x["state"] == "done":
                p.state = "submitted"
                x.update(state="missing", live=of[p.run_id], result=None)

    # ---- the round

    def count(self) -> None:
        self.timed_out = self.late and (not self.fin or any(x["state"] == "missing" for x in self.runs if x["run_id"] in self.by_time))
        self.counts = {k2: sum(1 for x in self.runs if x["state"] == k2) for k2 in ("submitted", "done", "failed", "missing")}
        self.finished = self.counts["submitted"] == 0 and not any(x["state"] == "pending" for x in self.runs)

    def why_ended(self) -> str:
        return ("stopped" if self.stopped else "time_limit" if self.by_time else
                "queue_gone" if any(x["run_id"] in self.gone for x in self.runs if x["state"] == "missing") else
                "runs_ended" if self.procs_ended else "results_in")

    def note_late(self, collect: bool) -> bool:
        """Whether results of this round may still land (LATE): it ended, and a run that ended well has no file."""
        path, k = os.path.abspath(self.s.path) if self.s.path else "", self.r.round
        if path and self.ended is None and k in LATE.get(path, {}):      # (sent again: its results are looked for anew when it ends)
            LATE.get(path, {}).pop(k, None)
        if not path or self.ended is None:
            return False
        n = sum(isinstance(w := x.get("why"), dict) and w.get("code") == "no_file" for x in self.runs)
        if n:
            # (a stopped round, or one the app was closed in, says so and can go on: read when it lands, and not waited for)
            LATE.setdefault(path, {}).setdefault(k, float(self.ended.get("at") or outside.now()) - (LOOK_S if self.ended.get("reason") == "stopped" or k not in LATE.get(path, {}) and self._one_file(n) else 0))
        else:
            return collect and k in LATE.get(path, {})          # (a look alone says nothing of what the study has)
        return False

    def _one_file(self, n: int) -> bool:
        """The runs wrote over each other, in one file: nothing of theirs is still on its way."""
        try:
            return places.one_file_for_all(self.s, self.r, n, float(self.rec.get("started") or outside.now())) is not None
        except OSError:
            return False

    def all_in(self) -> None:
        """Every result of the round is in the study as it is saved: it is not looked for any more. Not before: an answer made in between said neither
        the results nor that more was coming, and the page stopped asking."""
        path = os.path.abspath(self.s.path)
        LATE.get(path, {}).pop(self.r.round, None)
        if not LATE.get(path):
            LATE.pop(path, None)

    def to_write(self, snapshot: bool) -> bool:
        """The round's table is to be written: asked for, the round has ended since, a result came after its end, or the user chose otherwise."""
        if snapshot or not self.rec:
            return True
        if self.ended is None:
            return False
        return (float(self.rec.get("collected_at") or 0) < float(self.ended["at"])
                # (a result that came after the round had ended: a program the app had started went on without it)
                or bool(len(self.rows)) and any(x["state"] == "done" and x["run_id"] not in self.in_table for x in self.runs)
                or str(self.rec.get("choice") or "") != self.choice and bool(len(self.rows) or len(self.far)))

    def write(self) -> None:
        rows = self.rows
        if self.kept:
            rows = pd.concat([*([rows] if len(rows) else []), *self.kept.values()], ignore_index=True, sort=False)      # (an empty one would make whole numbers of 19 digits floats)
        done = {x["run_id"] for x in self.runs if x["state"] == "done"}
        tbl = {tid: g for tid, g in rows[rows["__run"].isin(done)].groupby(rows["__run"].map(self.tab_of), sort=False)} if len(rows) else {}
        collected._collect(self.s, self.r, self.rdir, tbl, {t.id: t for t in self.s.tables}, self.lost, self.far, _no_result(self.runs, self.rec, self.far))

    def answer(self) -> Dict[str, Any]:
        s, r = self.s, self.r
        out: Dict[str, Any] = {"study": s.name, "round": r.round, "counts": self.counts, "runs": self.runs, "duplicates": self.dup,
                               "timed_out": self.timed_out, "finished": self.finished}
        if self.in_dir:
            out["unmatched"] = sum(len(v) for v in self.lost.values())
        for x in self.runs:                                 # the live table: a run that ended with no result
            if x["state"] == "missing" and x["live"] not in ("far", "unmatched", "stopped", "not_started"):
                x["live"] = "missing"
        cols: List[str] = []
        for tid in {p.table for p in r.proposals}:
            try:
                cols += list(pd.read_csv(os.path.join(self.rdir, f"collected_{tid}.csv"), nrows=0).columns)
            except (OSError, ValueError):
                pass
        report = round_report(s, out, self.rec, cols, self.ended, self.skipped)
        if self.by_number:
            report["rows_by_number"] = self.by_number             # rows given to their run by the run's number in the file's name
        if self.said:
            report["match"] = self.said
        if self.kept:
            report["kept"] = {"n": len(self.kept), "where": _where_kept(s, r)}
        odd = [x["run_index"] for x in self.runs if x.get("note")]
        if odd:                                          # kept, and said: the program ended with an error after writing
            report["exit_with_result"] = {"runs": odd[:NO_RESULT_SHOWN], "count": len(odd)}
        out["round_state"] = "unmatched" if self.said.get("state") == "unmatched" else "ok"
        moved = places._read_mark(places._bases(s)["results"]).get("instead_of") if s.path and self.rec else None
        if moved:
            report["folder"] = moved
        out["report"] = report
        return out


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
    x = _Look(s, r)
    x.find()
    x.judge()
    x.count()
    if collect and x.rec and x.finished and not x.ended and (x.fin or x.late or x.stopped) and not processes.managed(s, x.rdir):
        # B1: the round has just ended - its merge, once (end_round is idempotent); then read again from what it made
        why = x.why_ended()
        x.rec = end_round(s, r.round, why, x.raw_how if why == "results_in" and x.raw_how else ("rows" if why == "results_in" else ""))
        if x.merge_by != "app":                         # the user's program (or the wrapper's file) made the table: read it
            return status(s, k, collect, save, snapshot)
        x.ended = x.rec.get("ended")
    _say_why(s, x.runs, r.proposals, x.far, x.rdir, x.stopped)
    came = x.note_late(collect)
    write = collect and x.to_write(snapshot)
    if write:
        x.write()
    if save and s.path:
        studies.save(s)
    out = x.answer()
    if write and x.rec:
        atomic_write(os.path.join(x.rdir, REPORT_JSON), json.dumps(out["report"]))
        if x.ended is not None and not snapshot:
            with basics._RECORD_LOCK:
                now_rec = basics._read_record(x.rdir)
                now_rec["collected_at"] = outside.now()
                now_rec["choice"] = x.choice
                basics._write_record(x.rdir, now_rec)
    if came:
        x.all_in()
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
RUN_WHY = ("bad_file", "exit", "far", "marker", "no_file", "not_back", "not_started", "start_denied", "start_interpreter", "start_missing", "start_other", "stopped", "time_limit", "unmatched")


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
            whole = processes._last_said(basics.run_log(rdir, p.run_id), short=False) if logs < NO_RESULT_SHOWN else ""
            said = whole[:200]
            logs += 1
            unread = logs > NO_RESULT_SHOWN          # (its log is not read: what it said is not known, which is not "nothing")
            x["why"] = {"code": "exit", "exit": code, "said": said}
            if (start := outside.never_started(whole)) is not None:
                x["why"], said = {**start, "exit": code}, whole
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
            return outside.of_file(os.stat(f).st_mtime) >= at - 2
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


LOOK_LONG_S, LOOK_REST, LOOK_MOST_S = 0.1, 10, 10.0          # a look longer than this is followed by a pause of so many times it, at most so long


def wait(s: studies.Study, k: Optional[int] = None, timeout: Optional[float] = None, poll: float = 0.5,
         on_poll: Optional[Callable[[Dict[str, Any]], None]] = None) -> Tuple[int, Dict[str, Any]]:
    """Until every run of the round is done or failed: 0 all done, 4 some failed, 5 timed out. The time limit is
    `timeout`, else the round's (`status.timeout_s`); a round with neither ends when its runs end, are stopped (Stop
    now), leave the farm's queue (C4) or the merge fails (C7)."""
    t0 = outside.now()
    limit = timeout if timeout is not None else s.launcher.status.timeout_s
    while True:
        looked = time.perf_counter()
        st = status(s, k)
        looked = time.perf_counter() - looked
        if on_poll:
            on_poll(st)
        if st["timed_out"]:
            return 5, st
        if st["finished"] and not processes.running(s, k):
            st = status(s, k)
            return (4 if st["counts"]["failed"] or st["counts"]["missing"] else 0), st
        if limit and outside.now() - t0 > limit:
            return 5, st
        # a look at thousands of results takes a while, and the app answers nobody meanwhile: the next one waits so much longer, but
        # not past the end of the runs
        rest = min(LOOK_MOST_S, LOOK_REST * looked) if looked > LOOK_LONG_S else poll
        outside.sleep(poll)
        rest -= poll
        while rest > 0 and processes.running(s, k):
            outside.sleep(poll)
            rest -= poll
