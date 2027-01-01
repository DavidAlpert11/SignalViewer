"""Running it: a run as a process (its log, its time limit, tried again), Stop now, the farm's queue check and its cancel
command. What a run is for is not known here."""
from __future__ import annotations

import datetime
import os
import shutil
import signal
import subprocess
import sys
import threading
from typing import Any, Dict, List, Optional, Sequence, Tuple

from svcore import night, study_lock
from svcore import placeholders as ph
from svcore import study as studies
from svcore.launch import outside, basics, calls


_LOG_LOCK = threading.Lock()
GONE_GRACE_S = 2.0                   # a result written just before its job left the queue may still be on its way


def _run_command(args: Sequence[str], cwd: str, log: str) -> int:
    """One command, no shell, output appended to the log. The study command line itself runs in this
    process when it is the program asked for (a pool worker already has it loaded)."""
    cli = basics.study_cli()
    with open(log, "a", encoding="utf-8") as lf:
        lf.write(f"$ {basics.command_text(args)}\n")
        lf.flush()
        if list(args[:len(cli)]) == cli:
            from contextlib import redirect_stderr, redirect_stdout
            from signalviewer.study import main as study_main
            old = os.getcwd()
            try:
                os.chdir(cwd)
                with redirect_stdout(lf), redirect_stderr(lf):
                    try:
                        return int(study_main(list(args[len(cli):])) or 0)
                    except SystemExit as e:
                        return int(e.code or 0) if isinstance(e.code, int) else 1
                    except Exception as e:   # noqa: BLE001 - a run that crashes is a failed run, logged
                        lf.write(f"failed: {e}\n")
                        return 1
            finally:
                os.chdir(old)
        try:
            return outside.run(args, cwd, lf).returncode
        except OSError as e:
            lf.write(outside.no_start(args, cwd, None, e) + "\n")
            return 127


def _pool_job(args: List[str], cwd: str, log: str) -> int:
    return _run_command(args, cwd, log)


def _is_cli(args: Sequence[str]) -> bool:
    cli = basics.study_cli()
    return list(args[:len(cli)]) == cli


_TREES: set = set()          # C6: processes started with their own children (a wrapper's runs): ended with them


def _end(proc: subprocess.Popen) -> None:
    """Terminate, then kill what does not end within 3 s; a wrapper with the runs it started (C6: a wrapper's own
    workers would otherwise go on after Stop now)."""
    if proc.pid in _TREES and proc.poll() is None:
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, timeout=10, shell=False, **outside.quiet())
            else:
                os.killpg(proc.pid, signal.SIGTERM)    # its own session (start_new_session): the wrapper and its runs
        except (OSError, subprocess.TimeoutExpired):
            pass
    try:
        proc.terminate()
        proc.wait(timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        try:
            proc.kill()
        except OSError:
            pass


def _cli_env() -> Dict[str, str]:
    """C6: the environment of `{{study_cli}}` run as a process of its own - from the sources, the backend folder on the
    path (`python -m signalviewer.study` runs in the round's folder); the Portable is an exe of its own."""
    env = dict(os.environ)
    if not getattr(sys, "frozen", False):
        import signalviewer
        root = os.path.dirname(os.path.dirname(os.path.abspath(signalviewer.__file__)))
        env["PYTHONPATH"] = os.pathsep.join(x for x in (root, env.get("PYTHONPATH", "")) if x)
    return env


def _note(log: str, text: str) -> None:
    """Something said in the round's log. One at a time: on Windows two runs that add to a file at one moment write over each other, and a line was lost."""
    with _LOG_LOCK, open(log, "a", encoding="utf-8") as lf:
        lf.write(text)


def _run_process(args: Sequence[str], cwd: str, log: str, rdir: str, key: str, timeout: Optional[float],
                 env: Optional[Dict[str, str]] = None, tree: bool = False, shown: bool = False) -> int:
    """An external command as a process of its own (no shell), registered so that Stop now can end it; stopped after
    `timeout` seconds (TIMED_OUT). Its output goes to its own log (EV4: `logs/<run>.log`, shown per run); submit.log
    says how it ended, with the end of its log when it failed. tree (C6, a wrapper): the processes it starts end with it."""
    stop = basics._STOPS.get(rdir)
    plog = basics.run_log(os.path.dirname(log), key)
    os.makedirs(os.path.dirname(plog), exist_ok=True)
    kept = rdir in night.WATCHES                     # a round's run: its start and end in the round's lines (U1)
    with open(plog, "a", encoding="utf-8") as pf:
        if stop is not None and stop.is_set():
            _note(log, f"run {key}: not started (stopped)\n")
            return basics.STOPPED
        _note(log, f"$ {basics.command_text(args)}\n")
        pf.write(f"$ {basics.command_text(args)}\n")
        pf.flush()
        times = basics._TIMES.setdefault(rdir, {})
        times[key] = [outside.now(), None]
        try:
            proc = outside.start(args, cwd, env, tree, shown)
        except OSError as e:
            if kept:
                night.write(rdir, run=key, t0=times[key][0])
                night.write(rdir, run=key, t1=outside.now(), code=127)
            said = outside.no_start(args, cwd, env, e)
            _note(log, said + "\n")
            pf.write(said + "\n")
            times[key][1] = outside.now()
            return 127
        basics._PROCS.setdefault(rdir, {})[key] = proc
        if tree:
            _TREES.add(proc.pid)
        if stop is not None and stop.is_set():       # (pressed as it was being started: whoever pressed did not find it in the list)
            _end(proc)
        if kept:
            night.write(rdir, run=key, t0=times[key][0], pid=proc.pid, born=study_lock._born(proc.pid))
        out = open(plog, "r+b")
        out.seek(0, os.SEEK_END)
        pumped = night.pump(proc.stdout, out)        # U7: the log's first and last part
        code: Optional[int] = None
        try:
            code = proc.wait(timeout=timeout)
            code = basics.STOPPED if code != 0 and stop is not None and stop.is_set() else code
            return code
        except subprocess.TimeoutExpired:
            _end(proc)
            pumped.join(2)
            pf.seek(0, os.SEEK_END)
            _note(log, f"run {key}: ran longer than {timeout:g} s (its time limit) - stopped, counted as failed\n")
            pf.write(f"ran longer than {timeout:g} s (the run's time limit) - stopped\n")
            code = basics.TIMED_OUT
            return code
        finally:
            times[key][1] = outside.now()
            pumped.join(2)                           # (a process it left behind may hold its output open: not waited for)
            if not pumped.is_alive():
                out.close()
            if code in (126, 127) and (asks := outside.asks_for(args, cwd, env)):       # (#!/usr/bin/env python9: `env` started, and that was all)
                pf.write(outside.no_interpreter(args, asks) + "\n")
                pf.flush()
            if kept and code is not None:
                night.write(rdir, run=key, t1=times[key][1], code=code)
            basics._PROCS.get(rdir, {}).pop(key, None)
            _TREES.discard(proc.pid)
            if stop is not None and stop.is_set() and proc.returncode not in (0, None):
                _note(log, f"run {key}: stopped (Stop now)\n")
            elif code not in (0, None, basics.TIMED_OUT, basics.STOPPED):
                pf.flush()
                _note(log, f"run {key}: exit {code}; its log ({os.path.relpath(plog, os.path.dirname(log))}) ends with:\n"
                           f"{basics._tail(plog)}\n")


def _attempts(args: Sequence[str], rdir: str, log: str, key: str, cfg: Dict[str, Any], stop: threading.Event, start: str) -> int:
    """One run, retried `retries` times when it fails; started in `start` (the round's folder, or the program's own), or
    in its own work folder when asked (deleted after unless kept)."""
    cwd = os.path.join(rdir, "work", key) if cfg["per_run"] else start
    code = 0
    watch = night.WATCHES.get(rdir)
    if watch is not None:
        watch.gate()                                 # U6: the round is paused
    for attempt in range(cfg["retries"] + 1):
        if stop.is_set():
            return basics.STOPPED
        if cfg["per_run"]:
            os.makedirs(cwd, exist_ok=True)
        # RB-1: the study's own command line (`{{study_cli}} wrap script.py`) as a process of its own when a run has a
        # time limit - with the script's own children, so the limit ends all of it
        cli = _is_cli(args)
        code = _run_process(args, cwd, log, rdir, key, cfg["timeout"], env=_cli_env() if cli else None, tree=cli, shown=cfg["shown"])
        if code == 0 or stop.is_set():
            break
        if attempt < cfg["retries"]:
            _note(log, f"run {key}: failed (exit {code}) - trying again ({attempt + 1} of {cfg['retries']})\n")
    if cfg["per_run"] and not cfg["keep"]:
        shutil.rmtree(cwd, ignore_errors=True)
    if watch is not None:
        code = watch.ended(key, code, _last_said(basics.run_log(rdir, key)) if code not in (0, basics.STOPPED) else "")
    if code not in (0, basics.STOPPED) and cfg["then"] == "stop" and not stop.is_set():
        stop.set()
        _note(log, f"run {key} failed: the round stops here (If a run fails: stop the round) - what has not started is not run\n")
    return code


def stop_now(s: studies.Study, k: Optional[int] = None) -> Dict[str, Any]:
    """EV2: end the round now - its running processes terminated (a wrapper with its runs, C6), the runs not started
    never start (the study's command line run in a process pool: its workers ended with their runs, the runs not
    started cancelled). C5: the study's `cancel` command takes the runs still waiting off the farm. The round's record says it
    was stopped: what has not come back is then missing, and the round ends (a farm's runs too)."""
    try:
        r = basics.get_round(s, k)
        rdir = os.path.abspath(basics.round_dir(s, r))
    except basics.LauncherError:
        return {"stopped": 0, "cancelled": 0}
    basics._STOPS.setdefault(rdir, threading.Event()).set()
    procs = list(basics._PROCS.get(rdir, {}).values())
    for proc in procs:
        _end(proc)
    stopped = len(procs) + _end_pool(rdir)
    cancelled = _cancel(s, r, rdir)
    with basics._RECORD_LOCK:                          # not over the record a pool's end is writing now
        rec = basics._read_record(rdir)
        if rec:
            rec["stopped_at"] = outside.now()
            basics._write_record(rdir, rec)
    return {"stopped": stopped, "cancelled": cancelled}


def _end_pool(rdir: str) -> int:
    """Stop now on the study's own command line run in a process pool (`{{study_cli}} wrap ...` per run): its worker
    processes are terminated (killed when one does not end within 3 s) - the runs in them end, and the pool, broken,
    starts no other (each counted as stopped). Its futures are left to the pool: a future cancelled behind its back
    is never reported done. Returns how many workers were ended."""
    ex = basics._POOLS.get(rdir)
    if ex is None:
        return 0
    workers = [w for w in list((getattr(ex, "_processes", None) or {}).values()) if w.is_alive()]
    for w in workers:
        w.terminate()
    for w in workers:
        w.join(3)
        if w.is_alive():
            w.kill()
    return len(workers)


def _cancel(s: studies.Study, r: studies.Round, rdir: str) -> int:
    """C5: the `cancel` command (no shell, in the round's folder, output to submit.log) for the runs still waiting - one
    command per run when it names {{run_id}}, else once per table (the same command line is run once). Returns how many
    commands were run."""
    cmd = basics.farm_settings(s)["cancel"]
    if not cmd or not basics._read_record(rdir):
        return 0
    waiting = [p for p in r.proposals if p.state == "submitted"]
    seen: List[Tuple[str, ...]] = []
    for p in waiting:
        vals, lists = calls.run_placeholders(s, r, p, rdir)
        try:
            args = tuple(ph.render_args(cmd, vals, lists, "launcher.cancel"))
        except ValueError as e:
            basics._note(rdir, f"Stop now: the cancel command was not run - {e}")
            return len(seen)
        if args not in seen:
            seen.append(args)
    for args in seen:
        _run_quick(list(args), rdir, "cancel")
    return len(seen)


def _run_quick(args: List[str], rdir: str, what: str, timeout: float = 60.0) -> Optional[subprocess.CompletedProcess]:
    """C4 / C5: a short command of the study's (the queue check, cancel) - no shell, in the round's folder, ended after
    `timeout` s; its output kept (returned); submit.log says how it ended when it failed (cancel: always)."""
    try:
        cp = outside.run(args, rdir, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        basics._note(rdir, f"$ {' '.join(args)}\nthe {what} command could not run: {e}")
        return None
    if cp.returncode != 0 or what == "cancel":
        basics._note(rdir, f"$ {' '.join(args)}\n{(cp.stdout + cp.stderr).strip()[-2000:]}\n{what}: exit {cp.returncode}")
    return cp


def running(s: studies.Study, k: Optional[int] = None) -> bool:
    """Whether runs of round k run now, here or in the app's manager process; None: of any round (an earlier one's failed runs
    sent again too)."""
    if k is None:
        return running_round(s) is not None
    try:
        rdir = basics.round_dir(s, basics.get_round(s, k))
    except basics.LauncherError:
        return False
    th = basics._RUNNING.get(os.path.abspath(rdir))
    return bool(th and th.is_alive()) or managed(s, rdir)


def managed(s: studies.Study, rdir: str, info: Optional[Dict[str, Any]] = None) -> bool:
    """The round's runs are the app's manager's (another process): it has the study, sent the round and has not ended it."""
    info = info or (study_lock.manager(s.path) if s.path else None)
    if info is None:
        return False
    rec = basics._read_record(rdir)
    if not rec.get("started") or rec.get("ended"):
        return False
    here = rec.get("here")
    if here:
        return here.get("pid") == info["pid"]
    # a farm's round has no `here`: it is the manager's when it was sent since the manager took the study
    try:
        since = datetime.datetime.fromisoformat(info["since"]).timestamp()
    except (KeyError, TypeError, ValueError):
        return True
    return float(rec["started"]) >= since - 1


def running_round(s: studies.Study) -> Optional[studies.Round]:
    """The round whose runs run now; None: none does, or it cannot be told from here."""
    info = study_lock.manager(s.path) if s.path else None

    def runs(r: studies.Round) -> bool:
        rdir = basics.round_dir(s, r)
        th = basics._RUNNING.get(os.path.abspath(rdir))
        return bool(th and th.is_alive()) or (info is not None and managed(s, rdir, info))
    return next((r for r in reversed(s.history) if runs(r)), None)


_POLLS: Dict[str, Dict[str, Any]] = {}          # round folder -> the queue check: last asked, runs gone since when


def _poll_gone(s: studies.Study, r: studies.Round, rdir: str, rec: Dict[str, Any], farm: Dict[str, Any]) -> set:
    """C4: the runs that have left the farm's queue - the `poll` command (no shell, in the round's folder, at most every
    `every_s` seconds) prints the jobs still there; a run waiting whose `match` text (default its run_id) is not in that
    output has left. Counted once it has been gone GONE_GRACE_S (its result may still be on its way); a check that
    fails (exit code, could not run) changes nothing."""
    if not farm["poll"]:
        return set()
    key = os.path.abspath(rdir)
    mem = _POLLS.get(key)
    if mem is None or mem.get("started") != rec.get("started"):
        mem = _POLLS[key] = {"started": rec.get("started"), "at": 0.0, "gone": {}}
    now = outside.now()
    if now - mem["at"] >= farm["poll_every"]:
        mem["at"] = now
        try:
            args = ph.render_args(farm["poll"], {"round_dir": rdir, "study_dir": s.folder, "round": r.round},
                                  {"study_cli": basics.study_cli()}, "launcher.poll")
        except ValueError as e:
            basics._note(rdir, f"The queue check was not run - {e}")
            args = []
        cp = _run_quick(args, rdir, "queue check") if args else None
        if cp is not None and cp.returncode == 0:
            out = cp.stdout or ""
            for p in r.proposals:
                if p.state != "submitted":
                    continue
                try:
                    m = ph.render(farm["poll_match"], ph.run_values({**p.values, "round_dir": rdir, "study_dir": s.folder},
                                                                    p.run_id, p.table, r.round), "raw", "launcher.poll.match")
                except ValueError:
                    m = p.run_id
                if m and m in out:
                    mem["gone"].pop(p.run_id, None)
                else:
                    mem["gone"].setdefault(p.run_id, now)
    return {rid for rid, t in list(mem["gone"].items()) if now - t >= GONE_GRACE_S}     # (a copy: another look writes it)


def _last_said(path: str, short: bool = True) -> str:
    """The last line a run printed (its log's end), short."""
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 4096))
            lines = [x.strip() for x in f.read().decode("utf-8", errors="replace").splitlines()]
    except OSError:
        return ""
    said = [x for x in lines if x and not x.startswith("$ ")]
    return said[-1][:200 if short else None] if said else ""
