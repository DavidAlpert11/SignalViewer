"""What every part of a round's running needs: the round and its folder, its record (`submit.json`), what the study's launcher
block says, and what this program runs now. Nothing here starts a program or reads a result."""
from __future__ import annotations

import concurrent.futures as cf
import json
import os
import re
import subprocess
import sys
import threading
import shlex
from typing import Any, Dict, List, Optional, Sequence, Tuple

from svcore import placeholders as ph
from svcore import study as studies
from svcore.atomic import atomic_write
from svcore.launch import outside


SUBMIT_JSON = "submit.json"
ENVELOPE_JSON = "envelope.json"
ROUND_COPY = re.compile(r"round_\d+_runs\.json")         # SM-E7: the round's record beside its results (keep_round_file)
TIMED_OUT, STOPPED = 124, 143        # a run's exit code when its time limit or Stop now ended it


class LauncherError(ValueError):
    """The launcher block cannot be used as it is: the message says what to change."""


def study_cli() -> List[str]:
    """How this program's own study command line is started (a frozen Portable has no python of its own)."""
    if getattr(sys, "frozen", False):
        return [sys.executable, "study"]
    return [sys.executable, "-m", "signalviewer.study"]


def get_round(s: studies.Study, k: Optional[int] = None) -> studies.Round:
    if not s.history:
        raise LauncherError("The study has no round yet: run round 1 first (Run, or `signalviewer-study run`).")
    if k is None:
        return s.history[-1]
    for r in s.history:
        if r.round == k:
            return r
    raise LauncherError(f"The study has no round {k} (rounds: {', '.join(str(r.round) for r in s.history)}).")


def written(s: studies.Study) -> Optional[studies.Round]:
    """The last round that was written (*Only write the files*) and never sent - the one *Run the written files* runs; None: there is none."""
    return next((r for r in reversed(s.history) if only_written(s, r)), None)


def was_sent(s: studies.Study, r: studies.Round) -> bool:
    """The app sent this round: its record is there."""
    try:
        return bool(_read_record(round_dir(s, r)).get("started"))
    except LauncherError:
        return False


def only_written(s: studies.Study, r: studies.Round) -> bool:
    return bool(r.proposals) and all(p.state == "pending" for p in r.proposals) and not r.extra.get("sent") and not _read_record(round_dir(s, r))


def round_dir(s: studies.Study, r: studies.Round) -> str:
    # normpath: `next.folder` is written with "/" - one spelling per folder on Windows too (paths are compared)
    return os.path.normpath(os.path.join(s.folder, r.folder or s.next.folder.replace("{{round}}", str(r.round))))


def cores_default() -> int:
    """A4: how many runs this PC runs at once when the study does not say: every core but one (for the app), at least 1."""
    return max(1, (os.cpu_count() or 2) - 1)


FARM_KEYS = ("submit_returns", "poll", "cancel")     # a study that names one runs on a farm, not on this PC


def default_workers(s: studies.Study) -> Optional[int]:
    """A4: the pool size a study gets when it runs per run on this PC (`submit_mode: "run"`, not a wrapper, no farm
    keys) and sets no `local_workers` - so a round never goes one run at a time by accident; None otherwise (it set
    its own, or the runs are not started here one per run). Shown in Next runs (loop.progress `launcher`)."""
    L = s.launcher
    if L.local_workers or L.submit_mode != "run" or L.run_as == "wrapper" or any(L.extra.get(k) for k in FARM_KEYS):
        return None
    return cores_default()


def workers(s: studies.Study) -> Optional[int]:
    """How many runs the local pool runs at once: `local_workers`, else the A4 default; None: no pool."""
    return max(1, int(s.launcher.local_workers)) if s.launcher.local_workers else default_workers(s)


def command_text(args: Sequence[str]) -> str:
    """A command line as text to read (the preview, the logs): quoted as this OS's shell would need it, so an argument
    with spaces or quotes reads as one argument. Only shown - commands always run as an argument list."""
    return subprocess.list2cmdline(list(args)) if os.name == "nt" else shlex.join(list(args))


CLEAN = ("ask", "always", "never")


def results_settings(s: studies.Study) -> Dict[str, Any]:
    """EV3: where the runs write - a folder (`results.dir`, placeholders {{round_dir}} {{round}} {{table}}
    {{study_dir}} {{program_dir}}) and a pattern (`results.pattern`, default `*.csv`); whether it is emptied before a round
    (`results.clean`: ask / always / never - a study without it: never); how close a row's inputs must be to a run's
    to be its result (`results.match_tol`, relative, default 1e-6). No `dir`: the results glob, as before."""
    ex = s.launcher.results.extra
    d, tol = ex.get("dir"), ex.get("match_tol")
    return {"dir": d.strip() if isinstance(d, str) else "", "pattern": str(ex.get("pattern") or "*.csv").strip() or "*.csv",
            "clean": ex.get("clean") if ex.get("clean") in CLEAN else "never",
            "tol": float(tol) if isinstance(tol, (int, float)) and not isinstance(tol, bool) and tol >= 0 else 1e-6}


def run_settings(s: studies.Study) -> Dict[str, Any]:
    """EV2's options (kept as the study file's own keys; a study without them runs as before)."""
    st, ex = s.launcher.status.extra, s.launcher.extra
    of: Dict[str, Any] = ex["on_fail"] if isinstance(ex.get("on_fail"), dict) else {}
    wd: Dict[str, Any] = ex["workdir"] if isinstance(ex.get("workdir"), dict) else {}
    t = st.get("run_timeout_s")
    return {"timeout": float(t) if isinstance(t, (int, float)) and t > 0 else None,
            "retries": max(0, int(of.get("retries") or 0)), "then": "stop" if of.get("then") == "stop" else "continue",
            "per_run": bool(wd.get("per_run")), "keep": wd.get("keep", True) is not False,
            "in_program": bool(wd.get("in_program")) and not wd.get("per_run"),
            "folder": wd["folder"].strip() if isinstance(wd.get("folder"), str) and not wd.get("per_run") else "",
            "relative": s.launcher.results.extra.get("relative") is True, "shown": ex.get("windows") == "shown"}


def program_dir(s: studies.Study) -> str:
    """The program folder as a full path (`workdir.folder`, relative: to the study); "" when none is given."""
    f = run_settings(s)["folder"]
    return os.path.normpath(os.path.join(s.folder, ph.render(f, {"study_dir": s.folder}, "raw", "workdir.folder"))) if f else ""


POLL_EVERY_S = 30.0                  # the queue check's default interval: a scheduler is not asked every 0.2 s
POLL_MIN_S = 1.0


def _command(v: Any) -> List[str]:
    return [str(a) for a in v] if isinstance(v, list) else ph_split(v) if isinstance(v, str) and v.strip() else []


def farm_settings(s: studies.Study) -> Dict[str, Any]:
    """C2 / C4 / C5 (kept as the study file's own keys; a study without them runs as before): what the submit command's
    return means (`submit_returns`: done / queued), the queue check (`poll`: a command, or {command, match, every_s})
    and the command Stop now runs (`cancel`)."""
    ex = s.launcher.extra
    poll = ex.get("poll")
    pd_: Dict[str, Any] = poll if isinstance(poll, dict) else {"command": poll}
    every = pd_.get("every_s")
    match = pd_.get("match")
    return {"returns": "queued" if ex.get("submit_returns") == "queued" else "done",
            "poll": _command(pd_.get("command")),
            "poll_match": match.strip() if isinstance(match, str) and match.strip() else "{{run_id}}",
            "poll_every": max(POLL_MIN_S, float(every)) if isinstance(every, (int, float)) and not isinstance(every, bool) else POLL_EVERY_S,
            "cancel": _command(ex.get("cancel"))}


def round_timeout(s: studies.Study) -> Optional[float]:
    """The round's time limit (`status.timeout_s`), None when there is none."""
    t = s.launcher.status.timeout_s
    return float(t) if isinstance(t, (int, float)) and not isinstance(t, bool) and t > 0 else None


_RUNNING: Dict[str, threading.Thread] = {}       # round folder -> its local pool, while it runs
_PROCS: Dict[str, Dict[str, subprocess.Popen]] = {}   # round folder -> run -> its process (EV2: Stop now ends them)
_STOPS: Dict[str, threading.Event] = {}          # round folder -> set by Stop now: nothing more starts
_TIMES: Dict[str, Dict[str, List[Optional[float]]]] = {}   # round folder -> run -> [started, ended] (EV4: the live table)
_RECORD_LOCK = threading.Lock()                  # submit.json read and written again (a round's end, Stop now)
_POOLS: Dict[str, cf.Executor] = {}   # round folder -> the process pool of the study's own command line


def run_log(rdir: str, key: str) -> str:
    """EV4: a run's own log (its program's output), beside the round's submit.log."""
    return os.path.join(rdir, "logs", f"{key}.log")


def _tail(path: str, n: int = 6) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-n:]).rstrip()
    except OSError:
        return ""


def _note(rdir: str, text: str) -> None:
    with open(os.path.join(rdir, "submit.log"), "a", encoding="utf-8") as lf:
        lf.write(text.rstrip() + "\n")


def _write_record(rdir: str, rec: Dict[str, Any]) -> None:
    atomic_write(os.path.join(rdir, SUBMIT_JSON), json.dumps(rec))


def _read_record(rdir: str) -> Dict[str, Any]:
    try:
        with open(os.path.join(rdir, SUBMIT_JSON), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _inside(path: str, folder: str) -> bool:
    """path is folder or under it (both made absolute and real: a link does not escape)."""
    a, b = os.path.normcase(os.path.realpath(path)), os.path.normcase(os.path.realpath(folder))
    try:
        return os.path.commonpath([a, b]) == b
    except ValueError:                  # another drive
        return False


def _fkey(f: str) -> str:
    return os.path.normcase(os.path.abspath(f))


def round_choice(s: studies.Study, key: str) -> set:
    """The rounds the user chose something for (`by_number`, `left_out`: kept on the study, svcore/study.py)."""
    f = getattr(studies, "round_choice", None)
    if f is not None:
        return set(f(s, key))
    v = s.extra.get(key)
    return {int(k) for k in v if isinstance(k, (int, float)) and not isinstance(k, bool)} if isinstance(v, list) else set()


MERGES = ("app", "file", "command")


def merge_settings(s: studies.Study) -> Dict[str, Any]:
    """EV4 (`launcher.merge`): who makes the round's table - the app (every file of the results folder), the
    wrapper's file (`file`: one path) or the user's program (`command`: an argument list, no shell, with
    {{results_dir}} {{out}} {{round_dir}}; its {{out}} is the table). Absent: the app."""
    m = s.launcher.extra.get("merge")
    m = m if isinstance(m, dict) else {}
    by = m.get("by") if m.get("by") in MERGES else "app"
    cmd = m.get("command")
    return {"by": by, "file": str(m.get("file") or "").strip(),
            "command": [str(a) for a in cmd] if isinstance(cmd, list) else ph_split(cmd) if isinstance(cmd, str) else []}


def ph_split(text: str) -> List[str]:
    try:
        return shlex.split(text, posix=os.name != "nt")
    except ValueError:
        return text.split()


SETTLE_S = 1.0                       # B1: a result file whose size has not changed this long is fully written


def complete_settings(s: studies.Study) -> Dict[str, Any]:
    """B1: when a run's result file counts as fully written - its run's process has ended, else its size unchanged for
    `status.settle_s` seconds (default 1), or - when the study gives `status.done_glob` - the run's marker file
    exists (written by the run after its result: then no settle time)."""
    ex = s.launcher.status.extra
    st = ex.get("settle_s")
    done = ex.get("done_glob")
    return {"settle": float(st) if isinstance(st, (int, float)) and not isinstance(st, bool) and st >= 0 else SETTLE_S,
            "done_glob": done.strip() if isinstance(done, str) and done.strip() else ""}


def _rel(s: studies.Study, f: str) -> str:
    """A file's place as the study's records keep it: from the study's folder (they move together)."""
    try:
        return os.path.relpath(f, s.folder).replace(os.sep, "/")
    except ValueError:                               # another drive
        return os.path.abspath(f)


def _mtime(f: str) -> float:
    """When a file was written, by the clock the records are kept by (0: it is gone)."""
    try:
        return outside.of_file(os.path.getmtime(f))
    except OSError:
        return 0.0


def _newest(f: str) -> Tuple[float, str]:
    try:
        return os.path.getmtime(f), f
    except OSError:
        return 0.0, f


def _stat(f: str) -> List[int]:
    st = os.stat(f)
    return [int(st.st_size), int(st.st_mtime_ns)]
