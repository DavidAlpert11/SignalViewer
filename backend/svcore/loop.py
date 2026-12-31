"""The optimisation loop: Signal Viewer as the manager of the runs (owner, 2026-11-13).

    propose the next runs (W15)  ->  hand them to the program / launcher (W17)  ->  wait for the results to
    appear in their folder  ->  read them (collected per round)  ->  rank (W14)  ->  propose again ...

until nothing is left to propose, the best has not changed for two rounds (converged), or a round limit. The
same loop for every study that has a `launcher` block: the smart-sweep demo (its simulator on local workers),
your own program on this PC (`local_workers`), or your farm's launcher (the loop then waits for the farm's
results in the folder - Signal Viewer is still the one that decides what runs next).

Each finished round adds a point to `loop_progress.json` next to the study (runs done, the best found): the
panel draws the convergence from it, and a loop can be stopped and started again later from where it was.

One program runs a study at a time (E2, svcore/study_lock.py): the app and the command line refuse each other (`Busy`).
The app's Next round / Run runs the loop in a process of its own (`manage`, svcore/launch/manager.py): the app only looks.
"""
from __future__ import annotations

import copy
import json
import os
import re
import threading
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
from typing import Any, Callable, Dict, Iterator, List, Optional, Sequence, Set, Tuple

import numpy as np
import pandas as pd

from svcore import launcher as L
from svcore.atomic import atomic_write, read_text
from svcore.launch import begin as begins, jobs, manager, outside, pace, remote, told
from svcore import objective as goals
from svcore import study as studies
from svcore import around, branches, estimates, front, how_far, next_sets, night, ran_before, reach, round_edit, steady, steer, study_lock, sweeps_common, typed_left, typed_values, whole

PROGRESS = "loop_progress.json"
_LOCK = threading.Lock()
_RUN: Dict[str, threading.Thread] = {}
_STOP: Dict[str, bool] = {}
_STOP_NEXT: Set[str] = set()              # Stop now pressed while the round was still being written: ended as soon as it is sent
_HEARS: Dict[str, threading.RLock] = {}   # type: ignore[valid-type]   # per study: what a manager left is taken once
_MANAGING: Dict[str, Dict[str, Any]] = {}  # in the manager process: study -> what it tells the app (manager.tell)
_ENTRY: Dict[str, Dict[str, Any]] = {}     # ... -> its line in the list of what runs (jobs.py)
_ALONE: Set[str] = set()                   # ... its paused round was stopped: nobody was there
_WAITS: Dict[str, Tuple[Any, float]] = {}  # ... its paused round: (the pause, when somebody was last there), awake time when both were so
_BEGINS: Dict[str, Optional[str]] = {}      # ... it waits to begin (begin.py): None, or what was asked of it - "go_on" (now), or a stop
_SAID: Dict[str, Any] = {}                 # ... the pause that was told
_LIST_LOCK = threading.RLock()             # ... the line is written by two threads
ENTRY_EVERY_S = 2.0
MAX_ROUNDS_UNSAID = 30                     # one press never goes on for ever: a study that sets no number of rounds, runs or hours
Measure = Callable[[studies.Study], Dict[str, Any]]


def _key(s: studies.Study) -> str:
    """The study itself, not its folder: two studies side by side each say only their own rounds (A5)."""
    return os.path.abspath(s.path or s.folder)


def _waiting_said(path: str) -> Optional[str]:
    """The study does not run yet, it waits to begin: that, until when and what can be done, instead of *it is running*."""
    e = (jobs.read(jobs.id_of(path)) if path else None) or {}
    return begins.words(e["begin"], e["id"]) if e.get("begin") and not e.get("ended_at") and jobs.alive(e) else None


def _running_already(s: studies.Study) -> L.LauncherError:
    return L.LauncherError(_waiting_said(s.path) or "A round is already running.")


class Busy(L.LauncherError):
    """Another program runs this study. `code` / `info`: for the page and an agent (who, which round, since when)."""
    code = study_lock.CODE

    def __init__(self, e: study_lock.StudyBusy, path: str = ""):
        super().__init__(_waiting_said(path) or study_lock.busy_text({**e.info, "from_here": remote.from_here(e.info)}))
        self.info = e.info


@contextmanager
def runner(s: studies.Study) -> Iterator[None]:
    """This program runs the study (E2); refused while another one does. While it does, a stop asked by another
    program (study_lock.ask_stop) is heard as this one's own Stop / Stop now."""
    first = bool(s.path) and not study_lock.entered(s.path)
    try:
        lock = study_lock.running(s.path)
        lock.__enter__()
    except study_lock.StudyBusy as e:
        if study_lock.who() == "app" and study_lock.manager(s.path):      # the app's own rounds: not "another program"
            raise _running_already(s) from None
        raise Busy(e, s.path) from None
    ended = threading.Event()
    if first:
        _STOP.pop(_key(s), None)
        threading.Thread(target=_hear_stop, args=(s, ended), daemon=True, name="sweep-stop").start()
    try:
        yield
    finally:
        ended.set()
        lock.__exit__(None, None, None)


STOP_POLL_S = 0.5


SNAPSHOT_S = 15.0                           # U5: at most so often is the best so far worked out while a round runs
SLEPT: Dict[str, Dict[str, float]] = {}     # study -> the last time the PC slept while it ran {from, to}


def _hear_stop(s: studies.Study, ended: threading.Event) -> None:
    """Beside the runs, until they end: the PC kept awake while some run (U3), the best so far worked out now and then (U5),
    and what another program asks."""
    from svcore.awake import Awake, slept
    asked_now: set = set()
    awake, looked, shot, back, listed = Awake(), outside.now(), outside.tick(), -1, 0.0
    try:
        while not outside.wait(ended, STOP_POLL_S):
            t = outside.now()
            if slept(looked, t):
                with _LIST_LOCK:
                    # (a sleep while it waited to begin took nothing from it - also one noticed only after it began)
                    ours = _key(s) not in _BEGINS and looked >= float((_ENTRY.get(_key(s)) or {}).get("began") or 0)
                if ours:
                    SLEPT[_key(s)] = {"from": looked, "to": t}
                    _WAITS.pop(_key(s), None)              # (a clock that goes on in sleep: the hour is counted from the wake)
                    if _key(s) in _MANAGING:
                        _MANAGING[_key(s)]["slept"] = SLEPT[_key(s)]
                        manager.tell(_key(s), _MANAGING[_key(s)])
            looked = t
            rdir = next((d for d, th in list(L._RUNNING.items()) if th.is_alive() and d.startswith(os.path.abspath(s.folder) + os.sep)), None)
            watch = night.WATCHES.get(rdir) if rdir else None
            held = _ENTRY.get(_key(s)) or {}                   # (paused by the user, nothing going: the computer may sleep)
            if rdir and not (watch is not None and watch.paused is not None and not L._PROCS.get(rdir)) and not (held.get("held") and not held.get("running")):
                awake.hold()
            else:
                awake.let_go()
            if rdir and outside.tick() - shot > SNAPSHOT_S:
                t0 = outside.tick()
                back = _snapshot(s, back)
                shot = outside.tick() + 20 * (outside.tick() - t0)        # a big round: seldom enough not to be in the way
            _hear_asked(s, asked_now)
            if _key(s) in _ENTRY and outside.tick() - listed > ENTRY_EVERY_S:
                listed = outside.tick()
                _list(_key(s), rdir)
    finally:
        awake.let_go()


def _list(key: str, rdir: Optional[str]) -> None:
    """The manager's line in the list: the round's counts from its journal (cheap), and - D - a round that paused after its
    first failures is ended when nobody has been there to answer for an hour. Not once the line says how it ended."""
    with _LIST_LOCK:
        if not _ENTRY[key].get("ended_at"):
            _listed(key, rdir)


def _list_ended(key: str, **how: Any) -> None:
    """The line's last word."""
    with _LIST_LOCK:
        if _DIR.get(key):                              # what came back since the last look
            _list(key, _DIR[key])
        _list(key, None)
        _ENTRY[key].update(how, told=False)            # (until told.over has told it: jobs.entries sees to it if this process is gone before)
        jobs.write(_ENTRY[key])


def _as_study_says(key: str) -> None:
    """Runs at once and cores per run typed in Run's settings while it runs: taken here, from the next run that starts."""
    e = _ENTRY[key]
    try:
        stamp = os.stat(key).st_mtime_ns
        if stamp == _READ.get(key):
            return
        lau = studies.load(key).launcher
    except (OSError, ValueError):
        return
    _READ[key] = stamp
    per = lau.extra.get("cores_per_run")
    e.update(at_once=int(lau.local_workers) if lau.local_workers else None, cores_per_run=per if isinstance(per, int) and not isinstance(per, bool) and per > 1 else 1)
    jobs.study_says(e["id"], e["at_once"], e["cores_per_run"])


_DIR: Dict[str, str] = {}                 # in the manager: the folder of the round its line counts
_READ: Dict[str, int] = {}                # ... and its study file as it was read last


def _listed(key: str, rdir: Optional[str]) -> None:
    e = _ENTRY[key]
    _as_study_says(key)
    e["held"] = bool((jobs.read(e["id"]) or {}).get("paused"))
    e["stopping"] = bool(_STOP.get(key) or key in _STOP_NEXT)
    if rdir:
        _DIR[key] = rdir
        j, rec = night.read(rdir), L._read_record(rdir)
        codes = {k: r["code"] for k, r in j["runs"].items() if r.get("code") is not None}
        sent = len(rec.get("commands") or [])
        done = sum(c == 0 for c in codes.values())
        took = [r["t1"] - r["t0"] for r in j["runs"].values() if r.get("t0") and r.get("t1") and r.get("code") == 0]
        going = sum(1 for r in j["runs"].values() if r.get("t0") and not r.get("t1"))
        left = max(0, sent - len(codes))
        e.update(sent=sent, done=done, failed=len(codes) - done, left=left, running=going, stuck=j["paused"],
                 ends_at=outside.now() + left * sum(took) / len(took) / max(1, going) if took and left else None)
        k = re.search(r"(\d+)$", rdir)
        e["round"] = int(k[1]) if k else e.get("round")
    else:
        e.update(left=0, running=0, stuck=None)
    jobs.write(e)
    paused, alone = e.get("stuck"), float(os.environ.get("SV_PAUSE_ALONE_S") or 3600)
    if not paused:
        _WAITS.pop(key, None)
        return
    since = (paused.get("at"), jobs.somebody_at())
    if _SAID.get(key) != paused.get("at"):
        _SAID[key] = paused.get("at")
        told.paused(e)
    if _WAITS.get(key, (None, 0.0))[0] != since:           # counted in time the computer was awake, from the last of the two
        _WAITS[key] = (since, outside.tick())
    if key not in _ALONE and outside.tick() - _WAITS[key][1] > alone:
        _ALONE.add(key)
        _STOP[key] = True
        try:
            L.stop_now(studies.load(key))
        except (OSError, ValueError, L.LauncherError):
            pass


def _snapshot(s: studies.Study, back: int) -> int:
    """U5: the round's table as far as it came, when more came back since (`back`) - so Results answer on it, said as such. Not
    with the user's own merge program: it runs once, at the round's end."""
    try:
        st = studies.load(s.path)
        if L.merge_settings(st)["by"] != "app" or not st.history:
            return back
        rdir = L.round_dir(st, st.history[-1])
        with L._round_lock(rdir):
            if L._read_record(rdir).get("ended"):
                return back
            n = L.status(st, collect=False, save=False)["counts"]["done"]
            if n and n != back:
                L.status(st, save=False, snapshot=True)
        return n
    except (OSError, ValueError, L.LauncherError):
        return back


def _going_round(s: studies.Study) -> Optional[int]:
    """The round Stop now is for: the one whose runs go here, else the last one that was sent and has not ended - a farm's
    has no runs of ours, and is waited for all the same (its `cancel` command is run)."""
    r = L.running_round(s)
    if r is not None:
        return r.round
    if not s.history:
        return None
    rec = L._read_record(L.round_dir(s, s.history[-1]))
    return s.history[-1].round if rec.get("started") and not rec.get("ended") else None


def _hear_asked(s: studies.Study, asked_now: set) -> None:
    how = study_lock.stop_asked(s.path)
    with _LIST_LOCK:
        if how is not None and _key(s) in _BEGINS:             # nothing runs yet: it begins now, or never
            _BEGINS[_key(s)] = how
            study_lock.answered(s.path)
            return
    if how == "go_on":
        study_lock.answered(s.path)
        try:
            go_on_anyway(studies.load(s.path))           # (as it is now: the round was made after the runner took the study)
        except (OSError, ValueError):
            pass
    elif how is not None:
        _STOP[_key(s)] = True
        if how == "now":
            try:
                st = studies.load(s.path)
                k = _going_round(st)
                if k is None:
                    if _key(s) in _MANAGING:                  # a round that is still being made: ended as soon as it is sent
                        _STOP_NEXT.add(_key(s))
                elif k not in asked_now:
                    asked_now.add(k)
                    L.stop_now(st, k)
            except (OSError, ValueError, L.LauncherError):
                pass


def go_on_anyway(s: studies.Study) -> bool:
    """U6: a round that paused after its first failures goes on, and does not pause for them again; one that waits to begin begins
    now. False: none was paused."""
    if s.path and waits(s) and study_lock.ask_stop(s.path, go_on=True) is not None:
        return True
    rdir = os.path.abspath(L.round_dir(s, s.history[-1])) if s.history else ""
    if s.path and study_lock.manager(s.path) and not night.read(rdir)["paused"]:     # the app's own: it is known here
        return False
    other = study_lock.ask_stop(s.path, go_on=True) if s.path else None
    if other is not None:
        return True
    watch = night.WATCHES.get(rdir)
    if watch is None or watch.paused is None:
        return False
    watch.go_on()
    return True


# ------------------------------------------------------------------ U1: a round whose runner is gone

_LOOKED: Dict[str, float] = {}
_CUT: Dict[str, float] = {}                 # studies whose round the app left in the middle: looked at again, a few seconds apart
LOOK_AGAIN_S = 3.0
LATE_FOR_S = 900.0                          # how long a round that ended is looked at again for results that come late


def _late(path: str) -> List[int]:
    return [k for k, since in (L.LATE.get(path) or {}).items() if outside.now() - since < LATE_FOR_S]


_READING: Dict[str, Dict[int, float]] = {}      # study -> the round whose late results are being read now, since when: in the study, and its point not yet


def _landed(s: studies.Study, k: int) -> bool:
    """More of a round's results are there than the study has."""
    r = next((x for x in s.history if x.round == k), None)
    return r is not None and L.status(copy.deepcopy(s), k, collect=False, save=False)["counts"]["done"] > sum(p.state == "done" for p in r.proposals)


def _no_end(s: studies.Study, r: studies.Round, rec: Dict[str, Any]) -> bool:
    """Every program of the round has ended, and the app was gone in the seconds it waits for what they wrote: nobody ended the round.
    (Only one of this PC's pool or a wrapper: a farm's is not ours to end.)"""
    return bool(rec.get("finished")) and not rec.get("ended") and any(p.state == "submitted" for p in r.proposals) and bool(L.workers(s) or rec.get("run_as") == "wrapper")


def _came_since(path: str) -> bool:
    """A round the app was closed in: a run it had started may go on without it, and its result be there only now. Only looked at."""
    if outside.now() - _CUT.get(path, 0.0) < LOOK_AGAIN_S:
        return False
    try:
        s = studies.load(path)
        saved = sum(q.state == "done" for q in s.history[-1].proposals) if s.history else 0
        rec = L._read_record(L.round_dir(s, s.history[-1])) if s.history else {}
        if s.history and _no_end(s, s.history[-1], rec):
            _CUT[path] = outside.now()
            return True
        if any(_landed(s, k) for k in _late(path)):               # it ended, and a run that ended well had no result yet
            _CUT[path] = outside.now()
            return True
        if _late(path):
            _CUT[path] = outside.now()
            if (rec.get("interrupted") or {}).get("why") != "closed":
                return False
        if (rec.get("interrupted") or {}).get("why") != "closed":
            _CUT.pop(path, None)
            return False
        _CUT[path] = outside.now()
        now = interrupted(s)                                      # (looks at the files too: `back` is as they are)
        if now is None:                                           # every run of it came
            _CUT.pop(path, None)
        return now is None and saved < len(s.history[-1].proposals) or now is not None and now["back"] > saved
    except (OSError, ValueError, L.LauncherError):
        return False


def settle(path: str) -> None:
    """The study is opened, or asked about: a round that nobody runs any more is ended for the program that ran it - its
    results read, its table written, its point added - and is then a stopped round, which goes on. Looked at once per
    study, and again when a runner died since (its lock is there still)."""
    path = os.path.abspath(path)
    lock = study_lock.lock_file(path)
    if study_lock.held(path) or study_lock.runner(path) is not None or remote.starting(path) is not None or (
            path in _LOOKED and not os.path.exists(lock) and not ((path in _CUT or path in L.LATE) and _came_since(path))):
        return
    try:
        s = studies.load(path)
        _LOOKED[path] = outside.now()
        if s.demo is not None or not s.history or busy(s):
            return
        with study_lock.running(path):                           # nobody starts it meanwhile; a dead lock is taken over, and released
            for k in _late(path):
                if _landed(s, k):
                    _READING[path] = {k: 0.0}
                    try:
                        read_round(s, k)
                    finally:
                        _READING.pop(path, None)
                    s = studies.load(path)
            s = _settle_rounds(s)
        # (by what the study has: a result that lands between that look and this one is one to come back for too)
        last = s.history[-1]
        rec = L._read_record(L.round_dir(s, last))
        if (rec.get("interrupted") or {}).get("why") == "closed" and any(q.state != "done" for q in last.proposals) or _no_end(s, last, rec):
            _CUT[path] = outside.now()
    except (OSError, ValueError, study_lock.StudyBusy, L.LauncherError, sweeps_common.StudyError):
        return


def read_round(s: studies.Study, k: int) -> Dict[str, Any]:
    """A round's results read again (*Read the results again*, or by itself when they came late): its table, its point - so its best is said beside the others' -
    and what was said of a round that gave nothing is no longer said. The round's report."""
    rep = L.merge(s, k)
    s = studies.load(s.path) if s.path else s
    r = L.get_round(s, k)
    if any(p.state == "done" for p in r.proposals):
        at = replace(s, history=[x for x in s.history if x.round <= k])
        try:
            append_point(s, measure(at))
        except (sweeps_common.StudyError, ValueError):       # no goal yet, or a table that cannot be ranked: the round is read all the same
            pass
        if r is s.history[-1]:
            ERRORS.pop(_key(s), None)
    return rep


def last_said(s: studies.Study) -> Optional[Dict[str, Any]]:
    """The last round that was sent, as it is now: {round, sent, back, stopped} - what every notice of a round's end is made of."""
    r = next((x for x in reversed(s.history) if not L.only_written(s, x)), None)
    if r is None:
        return None
    states = [p.state for p in r.proposals]
    return {"round": r.round, "sent": len(states), "back": states.count("done"), "stopped": bool(L._read_record(L.round_dir(s, r)).get("stopped_at"))}


def _error_now(s: studies.Study) -> str:
    """How the last start ended, while it is still so: "No run of round 1 gave a result" is not said once some of it came back (sent again, read later)."""
    text = ERRORS.get(_key(s), "")
    m = _NONE_BACK.match(text)
    if m and any(r.round == int(m[1]) and any(p.state == "done" for p in r.proposals) for r in s.history):
        ERRORS.pop(_key(s), None)
        return ""
    return text


def _looking(s: studies.Study, late: Dict[int, float]) -> Optional[Dict[str, Any]]:
    """The last round, while results of it may still land: {round, sent, back, seconds}. Until then nothing is said to have given no result."""
    last = last_said(s)
    at = late.get(last["round"]) if last else None
    return {"round": last["round"], "sent": last["sent"], "back": last["back"], "seconds": int(at)} if last and at is not None else None


def _settle_rounds(s: studies.Study) -> studies.Study:
    """Each round with no end written that has no runner: ended (launcher.status does it), and the last one's point."""
    for r in list(s.history):
        rdir = L.round_dir(s, r)
        rec = L._read_record(rdir)
        # (ended, and the app was gone before its results were in the table: they are read now)
        unread = bool(rec.get("ended")) and float(rec.get("collected_at") or 0) < float(rec["ended"].get("at") or 0) and any(p.state == "submitted" for p in r.proposals)
        unread = unread or _no_end(s, r, rec)
        if not rec or rec.get("ended") and not rec.get("interrupted") and not unread or not night._gone(s, rdir, rec) and not rec.get("interrupted") and not unread:
            continue
        L.status(s, r.round)
        s = studies.load(s.path)
        if any(q.state == "done" for q in s.history[-1].proposals) and all(p["round"] != s.history[-1].round for p in points(s)):
            append_point(s, measure(s))
    return s


def interrupted(s: studies.Study) -> Optional[Dict[str, Any]]:
    """The last round, when it was stopped with runs that never ran: {round, sent, back, failed, left, why, at}. why: closed (the
    program that ran it is gone) | not_started (`said`: why it could not be) | disk_full | stopped (Stop now). None: nothing to go on with."""
    left = _left_of_stopped(s)
    if not left:
        return None
    r = s.history[-1]
    rec = L._read_record(L.round_dir(s, r))
    states = [q.state for q in r.proposals]
    failed_to = None if rec else r.extra.get("not_started")
    return {**({"said": str(failed_to)} if failed_to else {}), "round": r.round, "sent": len(states), "back": states.count("done"), "failed": sum(q.state == "failed" and q.run_id not in left for q in r.proposals),
            "left": len(left), "why": (rec.get("interrupted") or {}).get("why") or rec.get("halted") or ("stopped" if rec else "not_started" if failed_to else "closed"),
            "at": (rec.get("interrupted") or {}).get("at") or rec.get("stopped_at")}


def running_here() -> List[Dict[str, Any]]:
    """U2: the rounds this app runs now, for the question before it closes: {study, name, round, sent, done, left, ends_at,
    background: they can go on without the app, begin: it only waits to begin - for what}."""
    out = []
    apart = manager.listed()
    here = [p for p, th in list(_RUN.items()) if th.is_alive() or any(t.is_alive() and d.startswith(os.path.dirname(p) + os.sep) for d, t in list(L._RUNNING.items()))]
    for path in dict.fromkeys([*here, *apart]):
        try:
            s = studies.load(path)
            n = pace.now_of(s)
        except (OSError, ValueError, L.LauncherError):
            n, s = None, studies.Study()
        out.append({"study": path, "name": s.name or os.path.basename(path).replace(studies.STUDY_SUFFIX, ""), "round": n["round"] if n else 0,
                    "sent": n["sent"] if n else 0, "done": n["done"] if n else 0, "left": n["running"] + n["waiting"] if n else 0,
                    "ends_at": ((n or {}).get("estimate") or {}).get("ends_at"), "background": path in apart, "begin": _waiting(path) if path in apart else None,
                    "limit": (jobs.read(jobs.id_of(path)) or {}).get("limit") if path in apart else None})
    return out


def _waiting(path: str) -> Optional[Dict[str, Any]]:
    """In the app: what its manager of this study waits for before it begins; None: it has begun."""
    e = jobs.read(jobs.id_of(path)) or {}
    return e.get("begin") if not e.get("ended_at") else None


def rounds_running(waiting: bool = False) -> bool:
    """Rounds run here. One that only waits to begin does so without the app and holds nothing up; waiting: it counts too."""
    return any(th.is_alive() for th in [*_RUN.values(), *L._RUNNING.values()]) or any(waiting or not _waiting(p) for p in manager.listed())


def stop_all(wait_s: float = 30.0, waiting: bool = True) -> None:
    """U2 *Stop, go on later*: every round here ended now, and its end written - the next press runs what is missing. waiting: those
    that wait to begin are taken back too (an update replaces the program they would run); False: they go on waiting."""
    for path in manager.listed():
        if waiting or not _waiting(path):
            study_lock.ask_stop(path, now=True)
    for path, th in list(_RUN.items()):
        if th.is_alive():
            _STOP[path] = True
            try:
                L.stop_now(studies.load(path))
            except (OSError, ValueError, L.LauncherError):
                continue
    end = outside.now() + wait_s
    while rounds_running(waiting) and outside.now() < end:
        outside.sleep(0.1)


def let_go() -> None:
    """U2 *Go on in the background*: the app closes, the rounds of its manager processes go on."""
    manager.let_go()


def stop_elsewhere(s: studies.Study, now: bool = False) -> Optional[Dict[str, Any]]:
    """Stop the loop of another program (the command line's from another, or the app's): who was asked, or None."""
    return study_lock.ask_stop(s.path, now) or remote.stop_starting(s.path, now) if s.path else None


def refuse_other(s: studies.Study) -> None:
    """Refused while another program runs the study (an act that takes no lock of its own)."""
    other = study_lock.runner(s.path) if s.path else None
    if other:
        raise Busy(study_lock.StudyBusy(other), s.path)


class Refused(L.LauncherError):
    """What the manager could not start, in the words and the code it said."""

    def __init__(self, text: str, code: Optional[str]):
        super().__init__(text)
        self.code = code


def _apart(s: studies.Study, measure_fn: Optional[Measure] = None) -> bool:
    """A process of its own runs it: not a test's study on its own clock (SV_ROUNDS_IN_PROCESS), a measure only this process
    has, or a recording of this process's."""
    return (bool(s.path) and not os.environ.get("SV_ROUNDS_IN_PROCESS")
            and (measure_fn is None or getattr(measure_fn, "__module__", "") == "svcore.demo") and not _recording(s))


def _apart_or_refused(s: studies.Study, measure_fn: Optional[Measure] = None) -> bool:
    """`_apart`; a study that is to run on another computer never runs here instead."""
    apart = _apart(s, measure_fn)
    if remote.chosen(s) and not apart:
        raise remote.NotStarted("not_apart", name=remote.chosen(s))
    return apart


def _claim_there(s: studies.Study) -> Optional[Dict[str, Any]]:
    """The study is about to be started on the computer it says; None: it runs here."""
    try:
        return remote.claim(s.path, remote.chosen(s)) if remote.chosen(s) else None
    except study_lock.StudyBusy as e:
        raise Busy(e) from None


def _start_there(s: studies.Study, ask: Dict[str, Any], run: Dict[str, Any], then: Optional[Callable[[], Any]] = None) -> Any:
    """Started by SSH, which takes seconds or, when nobody answers, more than a minute: no lock of this process is held meanwhile. then: what
    is still read of it before anybody else may."""
    path = os.path.abspath(s.path)
    try:
        remote.start(path, ask, run["computer"], run)
        return then() if then else None
    except study_lock.StudyBusy as e:
        raise Busy(e) from None
    except OSError as e:
        raise L.LauncherError(f"The rounds could not be started: {e.strerror or e}. Nothing was run.") from None
    finally:
        remote.arrived(path, run["token"])


def take_back(path: str) -> None:
    """The study another computer had is this one's to run again (remote.take_back): its round is a stopped one."""
    path = os.path.abspath(path)
    with _hear(path):
        remote.take_back(path)
        ERRORS.pop(path, None)
        _LOOKED.pop(path, None)
        settle(path)


def _wait_free(s: studies.Study) -> None:
    """The study is this process's to hand to a manager: a look that holds it for a moment (settle) is waited for; a round
    this process itself runs is not."""
    end = outside.tick() + 10
    while study_lock.held(s.path) and _key(s) not in _SENDING and outside.tick() < end:
        outside.sleep(0.05)
    if study_lock.held(s.path):
        raise L.LauncherError("A round is already running.")


def _hear(path: str) -> Any:
    return _HEARS.setdefault(os.path.abspath(path), threading.RLock())


def _start_manager(s: studies.Study, ask: Dict[str, Any]) -> bool:
    """False: a folder no lock can be made in - this process runs it."""
    try:
        with _hear(s.path):                # (nobody takes what is being written for what an old manager left)
            started = manager.start(s.path, ask)
            if started:
                remote.forget(s.path)      # (what ran on another computer before is not this one's line any more)
            return started
    except study_lock.StudyBusy as e:
        raise Busy(e, s.path) from None
    except OSError as e:
        raise L.LauncherError(f"The rounds could not be started: {e.strerror or e}. Nothing was run.") from None


def send(s: studies.Study, start: Callable[[], Dict[str, Any]], ask: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """A round handed over outside the loop (Send, Re-run failed): the study is this program's until the round's runs
    here have ended. ask: the same as words, for the app - a manager process does it then, and `start`'s answer (or its
    refusal) is this call's."""
    if ask is not None and _apart_or_refused(s):
        with _LOCK:
            if busy(s):
                raise _running_already(s)
            _wait_free(s)
            path = os.path.abspath(s.path)
            there = _claim_there(s)
            if there is None:
                _hear(path).acquire()                 # (nobody takes what the manager says before this call has its answer; the other studies' pages go on)
                try:
                    apart = _start_manager(s, ask)
                except BaseException:
                    _hear(path).release()
                    raise
        if there is not None:
            return _start_there(s, ask, there, lambda: _answered(path, 40))      # (a network folder may show neither for a moment)
        try:
            if apart:
                return _answered(path)
        finally:
            _hear(path).release()
    lock = runner(s)
    lock.__enter__()
    k: Optional[int] = None
    try:
        out = start()
        k = out.get("round") if isinstance(out, dict) else None
    except BaseException:
        lock.__exit__(None, None, None)
        raise

    def end() -> None:
        try:
            _followed(s, k)
        finally:
            _SENDING.discard(_key(s))
            lock.__exit__(None, None, None)
    _SENDING.add(_key(s))
    if L.running(s, k):
        threading.Thread(target=end, daemon=True, name="sweep-runner").start()
    else:
        end()
    return out


def _answered(path: str, looks: int = 0) -> Dict[str, Any]:
    """What a manager answers to `send`; one that is gone without an answer is looked for `looks` times more."""
    unseen = 0
    while True:
        going = manager.alive(path) or study_lock.runner(path) is not None          # (asked first: one that ends between the two is read again)
        said = manager.read_state(path) or {}
        if isinstance(said.get("answer"), dict):
            return said["answer"]
        if "refused" in said:
            raise Refused(study_lock.plain(said["refused"], 4000, True), study_lock.plain(said.get("code"), 60) or None)
        unseen = 0 if going else unseen + 1
        if unseen > looks:
            raise L.LauncherError(ENDED_UNSAID)
        outside.sleep(0.05)


def _followed(s: studies.Study, k: Optional[int]) -> None:
    """The runs handed over, waited for, and their round read with its point."""
    while L.running(s, k):
        outside.sleep(0.2)
    _point_of_sent(s, k)


def _job_send(s: studies.Study, ask: Dict[str, Any], said: Dict[str, Any]) -> None:
    """In the manager: what `send` was asked, its answer told to the app at once, then the runs followed to their end."""
    key = _key(s)
    try:
        st = studies.load(s.path)
        if ask["send"] == "submit":
            out = L.submit(st, ask.get("round"), wait=False, clean=ask.get("clean"))
        else:
            out = L.rerun_failed(st, ask.get("round"), only=set(ask["only"]) if ask.get("only") else None)
    except (L.LauncherError, OSError, ValueError) as e:
        said.update(refused=str(e), code=getattr(e, "code", None))
        return
    said["answer"] = out
    manager.tell(key, said)
    if out.get("round") and key in _ENTRY:
        _ENTRY[key]["round"] = out["round"]
        _list(key, os.path.abspath(L.round_dir(st, L.get_round(studies.load(s.path), out["round"]))))
    _followed(st, out.get("round"))


_SENDING: Set[str] = set()                  # studies whose round was handed over and is not read to its end yet (progress says running)


def _point_of_sent(s: studies.Study, sent: Optional[int] = None) -> None:
    """A round handed over by hand has ended here: read as the loop reads its own, with its point - the best after it and the goal
    it was judged by. Nothing of it back, or it cannot be ranked: no point, as in the loop."""
    try:
        now = studies.load(s.path)
        if not now.history:
            return
        last = now.history[-1].round
        k = last if sent is None else sent
        L.status(now, k)
        now = studies.load(s.path)
        if k != last:                                # an earlier round, written then and run now: its own point, and the last one's again
            _point_between(now, k)
            k = last
        had = next((p for p in points(now) if p["round"] == k), None)
        if any(q.state == "done" for q in now.history[-1].proposals) and (had is None or goal_same(_goal_at(had), goal_of(now), now)):
            append_point(now, measure(now))
    except (OSError, ValueError, L.LauncherError, sweeps_common.StudyError):
        return


def _point_between(s: studies.Study, k: int) -> None:
    """The point of a round run after later ones: the best of the rounds up to it."""
    r = next((x for x in s.history if x.round == k), None)
    if r is None or not any(q.state == "done" for q in r.proposals):
        return
    append_point(s, {**measure(replace(s, history=[x for x in s.history if x.round <= k], extra={
        **s.extra, "not_counted": sorted(studies.round_choice(s, "not_counted") | {x.round for x in s.history if x.round > k})})), "round": k})


def busy(s: studies.Study) -> bool:
    th = _RUN.get(_key(s))
    return bool(th and th.is_alive()) or bool(s.path) and (remote.starting(s.path) is not None or _hear_manager(os.path.abspath(s.path)))


ENDED_UNSAID = ("The rounds stopped unexpectedly: the program that manages them ended (it was closed by the system, or the "
                "computer ran out of memory). What came back is kept - press Run again: only the runs that are missing are run.")


def _hear_manager(path: str) -> bool:
    """Whether the app's manager runs the study; when it is over, what it left is taken: its error, a sleep, results it
    still awaited - and one that ended without a word is said, and its round ended."""
    if manager.alive(path):
        return True
    if study_lock.who() != "app":                # a command that only looks leaves it for the app to say
        return False
    with _hear(path):
        st = manager.ended(path)
        if st is None:
            return False
        if st.get("error"):
            ERRORS[path] = st["error"]
        if st.get("slept"):
            SLEPT[path] = st["slept"]
        if st.get("late"):
            L.LATE[path] = {int(k): v for k, v in st["late"].items()}
        if not st.get("ended"):
            _unsaid(path, st)
            study_lock.clear_dead(path)
            _LOOKED.pop(path, None)
            settle(path)
    return False


NOT_BEGUN = ("The rounds did not begin: the study was waiting, and its folder was moved, or the computer or the program that waited was "
             "stopped. Nothing ran - press Run again.")


def _unsaid(path: str, st: Dict[str, Any]) -> None:
    """A manager that is over and whose state does not say how: on a full disk its last word could not be written beside the
    study - the list's line may have it; else the disk, else: it ended without a word."""
    if st.get("begin"):
        ERRORS[path] = NOT_BEGUN
        return
    e = jobs.read(jobs.id_of(path)) or {}
    if e.get("ended_at") and e.get("how") != "died" and st.get("pid") in (None, e.get("pid")) and float(e.get("began") or 0) >= float(st.get("at") or 0) - 1:
        if e.get("error"):
            ERRORS[path] = e["error"]
    elif night._free(os.path.dirname(path)) < night.NO_ROOM:
        ERRORS[path] = night.disk_full(os.path.dirname(path))
    else:
        log = st.get("log") or ""
        ERRORS[path] = ENDED_UNSAID + (f" Its output ends with:\n{log}" if "Traceback" in log else "")


# ------------------------------------------------------------------ one round

def start_names(s: studies.Study) -> List[str]:
    """The parameters a study varies: its shared ones, else (one system, nothing shared yet) its search space's."""
    return [p.name for p in s.shared] or list(s.search.params)


def start_round(s: studies.Study, save: bool = True, cap: Optional[int] = None) -> Dict[str, Any]:
    """Round 1 of a study whose tables are still empty: a coarse grid (start.grid values per parameter) x each
    table's scenarios and local values as the study declares them (start.scenarios; older studies: demo.*)."""
    if not s.tables:
        raise L.LauncherError("The study has no table yet: add a system (a table) for the runs to belong to.")
    names, grid, extra = start_sets(s)
    return round_from_sets(s, 1, names, grid, "start", extra, save=save, cap=cap)


def _numbers_to_run(s: studies.Study, names: Sequence[str]) -> None:
    """A parameter with no values was sent as 0 without a word. Words alone are its values (SWP-1); numbers and words mixed
    (`20, 40x`) are a mistake."""
    from svcore import run_pool
    for n in names:
        p = s.search.params.get(n)
        if p is None:
            continue
        try:
            a = run_pool.axis_of(n, p)
        except run_pool.PoolError as e:
            raise L.LauncherError(str(e)) from None
        if a.values is not None and a.values.dtype == object and run_pool.mistyped(a.values.tolist()):
            raise L.LauncherError(f"{n} has values that are not numbers beside numbers ({', '.join(map(str, a.values[:4]))}): correct them in Columns "
                                  "and goal, or use words alone.")


def start_sets(s: studies.Study) -> Any:
    """Round 1's sets: (names, sets, the record's extra) - the start grid, or its pick of the envelope (EV1)."""
    plan = s.start_plan() or studies.Start()
    names = start_names(s)
    if not names:
        raise L.LauncherError("The study varies no parameter yet: add one (with its values) in Columns and goal.")
    pick = plan.extra.get("pick") if isinstance(plan.extra.get("pick"), dict) else None
    if pick:                                        # EV1: part of the envelope (first / spread / where / all)
        from svcore import run_pool
        try:
            took = run_pool.of_study(s).pick(pick.get("how", "first"), pick.get("n"), pick.get("where", ""))
        except run_pool.PoolError as e:
            raise L.LauncherError(str(e)) from None
        grid = took["sets"][names].to_numpy()
    else:
        _numbers_to_run(s, names)
        space = next_sets.Space(s, names, np.zeros((0, len(names))))
        grid = space.grid([len(space.params[j]["words"]) if words else plan.count(n) for j, (n, words) in enumerate(zip(names, space.words))])     # (every word)
        grid = grid[space.allowed(grid)]
        if any(space.words):
            grid = space.frame(grid).to_numpy(dtype=object)
    if not len(grid):
        raise L.LauncherError("The envelope gives no set to run: every set was run already, or the conditions on the "
                              "inputs (or the 'where') leave none - widen the envelope or change the condition.")
    return names, grid, ({"strategy": "pool", "pick": dict(pick)} if pick else {})


def round_from_sets(s: studies.Study, k: int, names: List[str], sets: Any, reason: str, extra: Dict[str, Any],
                    st: Any = None, seeds_of: Optional[List[List[int]]] = None, save: bool = True, cap: Optional[int] = None) -> Dict[str, Any]:
    """A round of the given sets of the parameters: each set in each table, in the table's scenarios as the study's
    `next.scenarios` says (svcore/scenarios.py - every scenario unless chosen or sampled; with Monte Carlo per run,
    each once per seed), written into the study's history (the record says how the round was chosen and how the
    scenarios were met). st: the scenario settings to use, else the study's; seeds_of: each set's own Monte Carlo
    seeds (an adaptive round: what each leader lacks). save False: in `s` only (a preview's copy).
    cap: only the first so many runs are made (a preview of a huge round; `runs` is still how many there are)."""
    from svcore import montecarlo
    from svcore import scenarios
    rows = [list(x) for x in (sets.to_numpy() if hasattr(sets, "to_numpy") else sets)]
    if seeds_of is None:                                    # a set asked for twice is one (add_round holds for every way)
        rows = list({studies.same_run(studies.Proposal(values=dict(zip(names, x)))): x for x in reversed(rows)}.values())[::-1]
    if (most := _MOST.get()) is not None:                   # SWP-5: the last round of "so many runs in all" is smaller
        rows, seeds_of = rows[:most], seeds_of[:most] if seeds_of is not None else None
    st = st if st is not None else scenarios.settings(s)
    seed_col = st.mc.column if st.mc is not None else None        # a seed stays a whole number
    plans = scenarios.plan(s)
    groups: List[Any] = [(list(range(len(rows))), st)]
    if seeds_of is not None and st.mc is not None:          # the sets with the same seeds expanded together
        by: Dict[tuple, List[int]] = {}
        for i, sd in enumerate(seeds_of):
            by.setdefault(tuple(sd), []).append(i)
        groups = [(idx, replace(st, mc=montecarlo.with_seeds(st.mc, list(sd)))) for sd, idx in by.items()]
    runs: List[studies.Proposal] = []
    total = 0
    for t in s.tables:
        own = {c: o for o, c in t.rename.items()}
        per: List[Any] = [[{}] for _ in rows]
        if t.id in plans:
            for idx, stg in groups:
                for i, combos in zip(idx, scenarios.runs_of(plans[t.id], stg, len(idx), k)):
                    per[i] = combos
        total += sum(map(len, per))
        for g, combos in zip(rows, per):
            if cap is not None and len(runs) >= cap:
                break
            for c in combos:
                vals = {own.get(n, n): (float(v) if isinstance(v, (int, float, np.number)) else v) for n, v in zip(names, g)}
                vals.update({own.get(kk, kk): (float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and kk != seed_col
                                               else v) for kk, v in c.items()})
                vals = studies.no_nan(vals)
                runs.append(studies.Proposal(run_id=next_sets.run_id(s.name, k, t.id, vals), table=t.id, values=vals,
                                             reason=reason, state="pending"))
    extra = dict(extra)
    if st.mode != "all" or any(p.continuous for p in plans.values()):
        extra["scenarios"] = {"mode": st.mode, "per_point": scenarios.per_point(s, plans)}
    if st.mc is not None:
        extra.setdefault("monte_carlo", {"mode": st.mc.mode, "seeds": len(st.mc.seeds)})
    total -= studies.add_round(s, studies.Round(round=k, date=outside.date(),
                                                folder=s.next.folder.replace("{{round}}", str(k)), proposals=runs, extra=extra))
    if save:
        studies.save(s)
    return {"round": k, "candidates": len(rows), "runs": total, "exhausted": False}


_MOST: ContextVar[Optional[int]] = ContextVar("most_combinations", default=None)


@contextmanager
def at_most(n: Optional[int]) -> Iterator[None]:
    """What is proposed inside takes at most n combinations (None: as the study says)."""
    token = _MOST.set(n)
    try:
        yield
    finally:
        _MOST.reset(token)


def round_plan(s: studies.Study, rounds: Optional[int] = None, runs: Optional[int] = None) -> Optional[Tuple[str, int]]:
    """SWP-5: ("rounds", N) exactly N rounds, ("runs", N) N runs in all - asked for, else the study's `next.run` with its
    `next.rounds` / `next.runs`. None: one round, or until it converges."""
    if rounds:
        return "rounds", rounds
    if runs:
        return "runs", runs
    kind = s.next.extra.get("run")
    n = s.next.extra.get(kind) if kind in ("rounds", "runs") else None
    return (str(kind), n) if isinstance(n, int) and n > 0 else None


def combos_left(s: studies.Study, plan: Optional[Tuple[str, int]], start: int) -> Optional[int]:
    """Under "N runs in all": how many whole combinations the next round may still take (the runs of the rounds after
    `start` are counted). None: no such number."""
    if not plan or plan[0] != "runs":
        return None
    from svcore import run_pool
    try:
        per = max(1, run_pool.of_study(s).combos)
    except run_pool.PoolError:
        per = 1
    return max(0, plan[1] - sum(len(r.proposals) for r in s.history if r.round > start)) // per


PREVIEW_RUNS = 3
PREVIEW_SETS = 2000                         # a bigger round 1: only its first set is expanded for the preview


# ------------------------------------------------------------------ RN-2: the round about to be sent, before it is

@dataclass
class Upcoming:
    """The round the next press sends, with nothing written. kind: new (proposed now), again (the last one: nothing of
    it came back), resend (what Stop now left of the last one), exhausted (nothing left to propose)."""
    study: studies.Study                    # a copy, the round its last one
    round: int
    kind: str
    runs: List[studies.Proposal]
    total: int                              # the round's runs; `runs` holds the first BUILD_CAP of them
    sets: int
    proposal: str                           # the fingerprint: what the table showed is what is sent

    @property
    def extra(self) -> Dict[str, Any]:
        return self.study.history[-1].extra if self.kind != "exhausted" else {}


_PROPOSED: Dict[str, Any] = {}              # the last proposals by what they were made of: a page of the table asks again
_PROPOSED_LOCK = threading.Lock()


def _made_of(c: studies.Study, **more: Any) -> str:
    """What a ranking or a proposal is made of: the study as it is and its tables' files as they are."""
    d = studies.to_dict(c)
    d.pop("workspace", None)
    d.pop("launcher", None)
    d.get("next", {}).pop(round_edit.KEY, None)
    files = [(f, os.path.getmtime(f), os.path.getsize(f)) for t in c.tables for f in c.table_files(t)]
    return round_edit.key_of({"study": d, "folder": c.folder, "files": files, **more})


_RANKED: Dict[str, Dict[str, Any]] = {}     # the last rankings the progress was read from (read only)


def _ranking(s: studies.Study) -> Dict[str, Any]:
    """The ranking for the progress. The page asks every second while a round runs, and what it is made of changes when results
    are read, not before: worked out again only then."""
    try:
        key = _made_of(s, launcher=studies.to_dict(s).get("launcher"))
    except OSError:                                                  # (a table is being written now)
        return sweeps_common.rank(s, detail=True)
    with _PROPOSED_LOCK:
        had = _RANKED.get(key)
    if had is None:
        had = sweeps_common.rank(s, detail=True)
        with _PROPOSED_LOCK:
            while len(_RANKED) >= 2:
                _RANKED.pop(next(iter(_RANKED)))
            _RANKED[key] = had
    return had


def _proposed(c: studies.Study, strategy: Optional[str]) -> Dict[str, Any]:
    """`propose` on a copy, its answer kept for the same study and the same tables."""
    if strategy == "external":                                       # (its own answer is kept beside the round)
        return propose(c, save=False, cap=round_edit.BUILD_CAP)
    key = _made_of(c, own=os.path.exists(os.path.join(c.folder, "my_optimizer.py")))
    with _PROPOSED_LOCK:
        had = _PROPOSED.get(key)
    if had is None:
        before = len(c.history)
        p = propose(c, save=False, cap=round_edit.BUILD_CAP)
        had = (p, c.history[before] if len(c.history) > before else None)
        with _PROPOSED_LOCK:
            while len(_PROPOSED) >= 4:
                _PROPOSED.pop(next(iter(_PROPOSED)))
            _PROPOSED[key] = had
    elif had[1] is not None:
        c.history.append(had[1])
    return had[0]


def upcoming(s: studies.Study, ask: bool = False) -> Upcoming:
    """The round run_round would send now. ask: my optimizer is run for it (and its answer kept); without it a round that
    is the optimizer's and was not asked yet raises NotAsked."""
    left = _left_of_stopped(s)
    last = s.history[-1] if s.history else None
    if last is not None and not outdated(s) and (left or nothing_back(s)):          # (as _run_round decides: "4 runs" was said, and 8 of the values typed since were sent)
        c = replace(s, history=list(s.history))
        studies.assign_run_indices(c)
        runs = [q for q in last.proposals if not left or q.run_id in left]
        names = start_names(c)                  # a combination is the chosen values: its scenarios are not others of it
        own = {t.id: {o: n for o, n in t.rename.items()} for t in c.tables}
        n = len({tuple(studies.same_cell({own.get(q.table, {}).get(x, x): v for x, v in q.values.items()}.get(y)) for y in names) for q in runs})
        return Upcoming(c, last.round, "resend" if left else "again", runs, len(runs), n, round_edit.fingerprint(last.round, runs, len(runs)))
    c = replace(_scaled(s), history=list(s.history[:-1] if outdated(s) else s.history))
    k = max((r.round for r in c.history), default=0) + 1
    token = _ASK.set("ask" if ask else "kept")
    try:
        p = _proposed(c, None if not c.history and _tables_empty(c) or _typed(c) is not None else next_settings(c)["strategy"])
    finally:
        _ASK.reset(token)
    if p["exhausted"] or not c.history or c.history[-1].round != k:
        return Upcoming(c, k, "exhausted", [], 0, 0, "")
    runs = c.history[-1].proposals
    return Upcoming(c, k, "new", runs, p["runs"], p["candidates"], round_edit.fingerprint(k, runs, p["runs"]))


def _scaled(s: studies.Study) -> studies.Study:
    """The study with its weighted outputs' scales measured, as keep_scales writes them when a round starts."""
    if all(all(goals.scale_of(x) for x in goals.terms(t.objective)) for t in s.tables):
        return s
    try:
        found = sweeps_common.scales(s)
    except sweeps_common.StudyError:
        return s
    return replace(s, tables=[replace(t, objective=found[t.id]) if t.id in found else t for t in s.tables])


def edited(s: studies.Study, up: Upcoming) -> Optional[List[round_edit.Row]]:
    """The round's runs with the user's changes (those that came back in a round not counted are off until ticked, K7); None: no
    changes, or they were made on another proposal."""
    if up.kind not in ("new", "again") or up.total > round_edit.EDIT_CAP:
        return None
    fits = round_edit.fits(s, up.round, up.proposal)
    if not fits and not any(ran_before.held(p) for p in up.runs):
        return None
    return round_edit.rows(up.study, up.runs, round_edit.block(s) if fits else None)


def round_table(s: studies.Study, view: str = "next", offset: int = 0, limit: int = 100, only: str = "", ask: bool = False,
                runs: Optional[Sequence[int]] = None) -> Dict[str, Any]:
    """RN-2, the table of Next runs: a page of the round about to be sent (view next: its runs with the user's changes,
    what is wrong with them) or of the last one sent (view sent: each run's state, as launcher.status reads it, and
    the round's report). Nothing is written (ask: my optimizer is run, in the round's folder). only: failed; runs: only these, by their numbers (sent)."""
    offset, limit = max(0, offset), max(1, min(500, limit))
    if view == "sent":
        return _sent_table(s, offset, limit, only, runs)
    out: Dict[str, Any] = {"view": "next", "kind": "none", "round": (s.history[-1].round if s.history else 0) + 1, "total": 0, "shown": 0, "offset": 0,
                           "rows": [], "columns": [], "tables": [], "error": "", "proposal": "", "editable": False, "stale": 0, "problems": [],
                           "last": 0, "problem_count": 0, "counts": {"runs": 0, "sets": 0, "changed": 0, "added": 0, "off": 0}, "cap": round_edit.EDIT_CAP,
                           "typed": None, "new_values": {}, "set_runs": [], "complete": None, "start": not s.history or _all_left_out(s), "way": "", "around": None, "left": None, "held": None, "unsent": None, "tried": L.waiting(s)}
    if busy(s) or L.running(s):
        return {**out, "kind": "running", "round": (L.running_round(s) or s.history[-1]).round if s.history else 1}
    b = round_edit.block(s)
    try:
        up = upcoming(s, ask)
    except NotAsked:
        return {**out, "kind": "ask"}
    except (L.LauncherError, sweeps_common.StudyError, ValueError) as e:
        off = L.round_choice(s, "left_out") | studies.round_choice(s, "not_counted")
        return {**out, "error": str(e), **({"code": "none_counted"} if s.history and all(r.round in off for r in s.history) else {})}
    rs = edited(s, up)
    stale = _changes_of(b) if b and not round_edit.fits(s, up.round, up.proposal) else 0
    if up.kind == "exhausted":
        return {**out, "kind": "exhausted", "round": up.round, "stale": stale, "complete": whole.offered(s), "around": around.look(s) if s.history and around.asked(s) else None,
                "left": typed_left.left(s) if s.history else None, "way": next_settings(s)["strategy"], "unsent": _unsent(s), "short": whole.short_said(s), "rest": _rest(s)}
    rs = rs if rs is not None else round_edit.rows(up.study, up.runs, None)
    n = round_edit.counts(rs)
    apart = _held(up, rs)
    # (the combinations of the runs that will be sent: 7 ticked of 8 are 7)
    names, whole_ = start_names(up.study), len(rs) >= up.total
    sets_on = len({tuple(studies.same_cell(r.values.get(c)) for c in names) for r in rs if not r.off}) if whole_ else up.sets - (apart["sets"] if apart else 0)
    bad = [r for r in rs if r.problem]
    tables = sorted({r.table for r in rs})
    return {**out, "kind": up.kind, "round": up.round, "proposal": up.proposal, "stale": stale, "offset": offset, "total": up.total + len(rs) - len(up.runs),
            "shown": len(rs), "last": max((r.n for r in rs if not r.added), default=0), "rows": _with_new(s, up, rs[offset:offset + limit]), "columns": round_edit.columns(up.study, up.runs),
            "tables": tables if len(tables) > 1 else [], "editable": up.kind != "resend" and up.total <= round_edit.EDIT_CAP,
            "problems": [{"n": r.n, "at": i, **(r.problem or {})} for i, r in enumerate(rs) if r.problem][:5], "problem_count": len(bad),
            "counts": {"runs": up.total + n["added"] - n["off"] - (apart["runs"] if apart else 0), "sets": sets_on, **n}, "held": apart, **_said_of(s, up),
            "estimate": pace.estimate(s, up.total + n["added"] - n["off"] - (apart["runs"] if apart else 0)),         # U4: before the press
            "set_runs": _set_runs(up, rs, {id(r) for r in rs[offset:offset + limit]}),
            "complete": whole.offered(s, up) if up.kind == "new" else None,          # V3
            "around": around.look(s) if up.kind == "new" and s.history and around.asked(s) else up.extra.get("around"),          # W4: around which
            "left": typed_left.left(s) if up.kind == "new" and s.history else None,          # T3: beside the way it is in the list
            "way": "start" if out["start"] else str(up.extra.get("strategy") or "near")}


def _unsent(s: studies.Study) -> Optional[Dict[str, int]]:
    """The last round when only its files were written: "every combination was run" is not so."""
    from svcore import counted
    r = s.history[-1] if counted.written(s) else None
    return None if r is None else {"round": r.round, "runs": len(r.proposals)}


def _rest(s: studies.Study) -> Optional[Dict[str, Any]]:
    """The way chosen has nothing new - and of the values typed some never ran: {n: how many (as Columns counts them), how: "typed" - the next of the values
    typed are they; "missing" - they were sent and cut off, rounds}. None: every one ran."""
    from svcore import run_pool
    try:
        pool = run_pool.summary(s)
    except (run_pool.PoolError, ValueError):
        return None
    n = pool.get("not_run_runs")
    if not n:
        return None
    if next_settings(s)["strategy"] != "pool" and pool.get("remaining_runs"):
        return {"n": n, "how": "typed"}
    rounds = [r.round for r in s.history if r.round not in studies.round_choice(s, "left_out") | studies.round_choice(s, "not_counted")]
    try:
        lost = whole.lost_runs(s, rounds)
    except (sweeps_common.StudyError, ValueError):
        lost = []
    return {"n": n, "how": "missing", "rounds": rounds, "runs": len(lost)} if lost else {"n": n, "how": None}


def _held(up: Upcoming, rs: List[round_edit.Row]) -> Optional[Dict[str, Any]]:
    """K7: the round's runs that came back in a round not counted and are not ticked: {runs, sets, rounds}. sets: combinations of
    which nothing is sent."""
    gone = {r.n for r in rs if r.off and r.ran is not None}
    if not gone:
        return None
    names = start_names(up.study)
    of: Dict[Any, List[bool]] = {}
    for r in rs:
        if not r.added:
            of.setdefault(tuple(studies.same_cell({**r.values, **r.was}.get(n)) for n in names), []).append(r.n in gone)
    return {"runs": len(gone), "sets": sum(1 for x in of.values() if all(x)), "rounds": sorted({int(r.ran) for r in rs if r.n in gone and r.ran is not None})}


def _all_left_out(s: studies.Study) -> bool:
    """B7: every round was left out: the next one is the start again."""
    out = L.round_choice(s, "left_out")
    return bool(s.history) and all(r.round in out for r in s.history)


def _said_of(s: studies.Study, up: Upcoming) -> Dict[str, Any]:
    """D1 / D2, for the round's bar: whether it is *the values I typed* and what was changed, the values no round ran."""
    c = typed_values.offered(s if up.kind == "new" else replace(s, history=s.history[:-1])) if up.kind != "resend" else []
    return {"typed": {"on": up.extra.get("strategy") == "typed", "changed": [x.as_json() for x in c]} if c else None,
            "new_values": typed_values.new_values(up.study, up.runs, start_names(s)) if up.kind == "new" else {}}


def _with_new(s: studies.Study, up: Upcoming, page: List[round_edit.Row]) -> List[Dict[str, Any]]:
    """The page's rows, each with why it was chosen and what is new in it (`fresh`, from the second round on)."""
    got = _with_why(s, up.study.history[-1], round_edit.as_json(page))
    # (a round that was only written did not run: its values are not among those that did)
    before = [replace(r, proposals=ran) for r in up.study.history[:-1] if r.round not in L.round_choice(s, "left_out") and (ran := [q for q in r.proposals if q.state != "pending"])]
    if not before or up.kind != "new":
        return got
    return [{**d, "fresh": f} for d, f in zip(got, typed_values.what_is_new(s, before, [r.values for r in page], start_names(s)))]


def _with_why(s: studies.Study, r: studies.Round, rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """SWP-1: each row with why its combination was chosen (`why`, kept on the round's record - `next_sets._said`), for the
    Why cell. A run added by hand, or with a value changed, is not the combination that was chosen."""
    kept = r.extra.get("why")
    if not kept:
        return rows
    names = start_names(s)
    key = lambda v: tuple(studies.same_cell(v.get(n)) for n in names)          # noqa: E731
    by = {key(w["values"]): {k: v for k, v in w.items() if k != "values"} for w in kept}
    return [d if d.get("added") or (got := by.get(key(d["values"]))) is None else {**d, "why": got} for d in rows]


def _set_runs(up: Upcoming, rs: List[round_edit.Row], page: set) -> List[List[int]]:
    """D3: the runs of each set that has a row on the page - its scenarios (tables, seeds) go together. By the values
    proposed, so a run changed by hand stays with its set; a run added by hand is alone."""
    names = start_names(up.study)
    by: Dict[Any, List[int]] = {}
    shown: Dict[Any, None] = {}
    for r in rs:
        v = {**r.values, **r.was}
        key = ("added", r.n) if r.added else tuple(studies.same_cell(v.get(n)) for n in names)
        by.setdefault(key, []).append(r.n)
        if id(r) in page:
            shown[key] = None
    return [by[key] for key in shown]


def _changes_of(b: Dict[str, Any]) -> int:
    return len(b.get("set") or {}) + len(b.get("off") or []) + len(b.get("add") or [])


def _sent_table(s: studies.Study, offset: int, limit: int, only: str, runs: Optional[Sequence[int]] = None) -> Dict[str, Any]:
    going = busy(s) or L.running(s)                    # first: a round that ends while this is worked out is asked about once more, not left as it was a moment before
    r = L.running_round(s) or s.history[-1]            # (an earlier round's runs sent again: they are what runs)
    st = L.status(s, r.round, collect=False, save=False)
    c = replace(s, history=list(s.history))
    studies.assign_run_indices(c)
    rs = round_edit.rows(c, r.proposals, None)
    pairs = [(x, y) for x, y in zip(rs, st["runs"]) if (only != "failed" or y["state"] in ("failed", "missing")) and (runs is None or x.n in runs)]
    tables = sorted({x.table for x in rs})
    look = r.round in L.looking(s)                   # (its files may still land: awaited, and not offered again)
    return {"view": "sent", "kind": "sent", "round": r.round, "total": len(pairs), "shown": len(pairs), "offset": offset, "all": len(rs),
            "columns": round_edit.columns(c, r.proposals), "tables": tables if len(tables) > 1 else [],
            "rows": _with_why(c, r, [{**d, "run": y} for d, (_, y) in zip(round_edit.as_json([x for x, _ in pairs[offset:offset + limit]]), pairs[offset:offset + limit])]),
            "live": going or (not st["finished"] and any(q["state"] == "submitted" for q in st["runs"])) or look,
            "status": {k: v for k, v in st.items() if k != "runs"},
            "written": L.only_written(s, r), "again": 0 if look else sum(1 for y in st["runs"] if y["state"] in ("failed", "missing")), "edited": r.extra.get("edited")}


def round_file(s: studies.Study, text: Optional[str] = None) -> Any:
    """The round about to be sent as a CSV (text None), or a CSV read as the user's changes to it."""
    try:
        up = upcoming(s)
    except NotAsked:
        raise L.LauncherError("Ask your optimizer for the round first: its runs are not known yet.") from None
    if up.kind not in ("new", "again"):
        raise L.LauncherError("There is no new round to list: " + ("the envelope is used up." if up.kind == "exhausted" else
                              "the round that was stopped goes on first, as it was."))
    if text is not None:
        if up.total > round_edit.EDIT_CAP:
            raise L.LauncherError(f"The round has {up.total} runs; at most {round_edit.EDIT_CAP} can be changed by hand. Take fewer first.")
        return round_edit.import_csv(up.study, up.round, up.proposal, up.runs, text)
    if up.total > len(up.runs):                      # a huge round: all of it, for the file
        c = replace(up.study, history=up.study.history[:-1])
        propose(c, save=False)
        up = replace(up, study=c, runs=c.history[-1].proposals)
    rs = edited(s, up) or round_edit.rows(up.study, up.runs, None)
    return round_edit.export_csv(rs, [c["name"] for c in round_edit.columns(up.study, up.runs)], len(s.tables) > 1, _commands(up, rs))


def _commands(up: Upcoming, rs: List[round_edit.Row]) -> Dict[int, str]:
    """H5: the whole command of each run of the table, by the run's number ({}: there is none to show yet)."""
    s = L.claimed(up.study)[0]
    if not s.launcher.submit or len(rs) > round_edit.BUILD_CAP or any(r.problem for r in rs):
        return {}
    try:
        got = L.commands_of(s, s.history[-1], round_edit.proposals(s, up.round, rs))
    except (L.LauncherError, ValueError, OSError):
        return {}
    return {int(r["run_index"]): r["command_text"] for r in got["runs"]} if got["per_run"] else {}


def _as_shown(up: Upcoming, shown: Optional[str], what: str) -> None:
    """What the table showed is what is sent: another proposal now (the study changed meanwhile, here or by another
    program) is said, not sent."""
    if shown and up.proposal and shown != up.proposal:
        raise L.LauncherError(f"Round {up.round} was not {what}: its runs are not the ones the table showed (the study or its "
                              "results changed since). Look at the table again, then run it.")


def write_next(s: studies.Study, shown: Optional[str] = None) -> Dict[str, Any]:
    with runner(s):                              # a round is written into the study: one program at a time (E2)
        return _write_next(s, shown)


class NotReady(L.LauncherError):
    """The study still has an error of study_advice.check. `code`, `info` {checks}: for the page and an agent."""
    code = "not_ready"

    def __init__(self, checks: List[Dict[str, Any]]) -> None:
        super().__init__("The round was not sent. " + " ".join(x["text"] for x in checks))
        self.info = {"checks": checks}


def _recording(s: studies.Study) -> Optional[Exception]:
    """A recording of the study's runs, or a search over them (also between two of its batches), goes on in this process: the refusal
    of a round."""
    from svcore import recorded, which_input
    return recorded.RecordError("recording") if recorded.running(s) or which_input.running(s) else None


def before_round(s: studies.Study, sets_given: bool = False, runs: bool = True) -> studies.Study:
    """The one gate of every round, the page's and study-loop's: refused while the study has an error, and only then its
    folders are taken and marked (D4 / E1: each run its own place, the study its own folders)."""
    if (refused := _recording(s)) is not None:
        raise refused
    L.refuse_one_place(s)
    refuse_errors(s, sets_given, runs)
    return L.ready_to_send(s)


def refuse_errors(s: studies.Study, sets_given: bool = False, runs: bool = True) -> None:
    """What Columns and Run say as an error stops the round here too, whoever asked for it. sets_given: the sets come with
    the question - the columns' own values are not what runs. runs: the app starts the program (else its command is not
    looked at: only the files are written, or a test measures)."""
    from svcore import study_advice
    if s.demo is not None or not s.tables:
        return
    d = studies.to_dict(replace(s, history=[replace(r, proposals=r.proposals[:1]) for r in s.history[-1:]]))
    bad = [x for x in study_advice.check(d, s.path) if x["level"] == "error"
           and (runs or x["where"].get("field") not in ("command", "program_folder"))
           and not (sets_given and x["code"] in ("no_values", "which_step", "links", "values"))]
    if bad:
        raise NotReady(bad)


def _write_next(s: studies.Study, shown: Optional[str]) -> Dict[str, Any]:
    """*Only write the files* (W15): the round the table shows, written into the study's history and one file per table
    into the round's folder, for a launcher of the user's own - nothing runs. The /api/sweeps/next-runs shape."""
    s = before_round(s, runs=False)
    up = upcoming(s)
    _as_shown(up, shown, "written")
    one = bool(s.history) and around.asked(s) is not None          # W4: around one combination - nothing left there is said, not another round
    if up.kind in ("again", "resend"):               # it is there already: its files are the ones to run
        if branches.tree(s) is not None or any(isinstance(v, str) for p in s.history[-1].proposals for v in p.values.values()):
            raise L.LauncherError(f"Round {up.round} is not done: its runs that gave no result are next, and its files are in {s.history[-1].folder}. Nothing new was written.")
        return next_sets.next_runs(s, write=True)
    if up.kind != "new":
        return {"study": s.name, "round": up.round, "written": False, "folder": "", "files": [], "candidates": [], "runs": [],
                "counts": {"candidates": 0, "runs": 0, **dict.fromkeys(COUNTED, 0)}, "pending": 0, "exhausted": True, "around": around.look(s)}
    rs = edited(s, up)
    apart = _held(up, rs) if rs is not None else None
    if rs is not None and apart and all(x.off for x in rs):          # K7: only what a round not counted ran already
        return {"study": s.name, "round": up.round, "written": False, "folder": "", "files": [], "candidates": [], "runs": [],
                "counts": {"candidates": 0, "runs": 0, **dict.fromkeys(COUNTED, 0)}, "pending": 0, "exhausted": True, "held": apart}
    if rs is None and up.runs and not one and not studies.round_choice(s, "not_counted") and next_settings(s)["strategy"] == "near" and not up.extra.get("branches") and not up.extra.get("completed") and up.runs[0].reason in COUNTED:
        return next_sets.next_runs(s, write=True)    # its own notes on each set
    if rs is None:
        p = propose(s)
    else:
        round_edit.refuse(rs)
        if outdated(s):
            s = forget_last(s)
        p = _add_round(s, up.round, rs, {**up.extra, "edited": round_edit.counts(rs)})
    s = studies.load(s.path)
    s.next.extra.pop(round_edit.KEY, None)
    s.next.extra.pop(typed_values.DECLINED, None)
    around.done(s)
    typed_left.done(s)
    typed_values.keep(s)
    studies.save(s)
    r = s.history[-1]
    runs: List[Dict[str, Any]] = [{"run_id": q.run_id, "table": q.table, "round": r.round, "reason": q.reason, "values": q.values} for q in r.proposals]
    files = next_sets.write_tables(s, r.round, r.folder, runs)
    names = start_names(s)
    maps: Dict[Any, Dict[str, str]] = {t.id: t.rename for t in s.tables}
    seen: Dict[tuple, Dict[str, Any]] = {}
    for x in runs:
        v = {maps[x["table"]].get(o, o): y for o, y in dict(x["values"]).items()}
        v = {n: v.get(n) for n in names}
        seen.setdefault(tuple(map(str, v.values())), {"values": v, "reason": x["reason"], "note": ""})
    return {"study": s.name, "round": r.round, "written": True, "folder": r.folder, "files": files, "candidates": list(seen.values()), "runs": runs,
            "counts": {"candidates": len(seen), "runs": p["runs"], **{w: sum(1 for c in seen.values() if c["reason"] == w) for w in COUNTED}},
            "pending": 0, "exhausted": False, **({"held": apart} if apart else {}), **({"around": up.extra["around"]} if "around" in up.extra else {})}


def _add_round(s: studies.Study, k: int, rs: List[round_edit.Row], extra: Dict[str, Any]) -> Dict[str, Any]:
    """A round of exactly these runs, written into the study's history (each with the number it was shown with)."""
    round_edit.refuse(rs)
    runs = round_edit.proposals(s, k, rs)
    twice = studies.add_round(s, studies.Round(round=k, date=outside.date(),
                                               folder=s.next.folder.replace("{{round}}", str(k)), proposals=runs, extra=extra))
    studies.save(s)
    names = start_names(s)
    return {"round": k, "candidates": len({tuple(studies.same_cell(r.values.get(n)) for n in names) for r in rs if not r.off}), "runs": len(runs) - twice,
            "exhausted": False}


def _template_runs(s: studies.Study) -> List[studies.Proposal]:
    """Runs that show which inputs a run of this study has: the last round's, else round 1's as it would be."""
    c = replace(s, history=list(s.history))
    studies.assign_run_indices(c)
    k = max((r.round for r in s.history), default=0) + 1
    try:
        names, sets, _ = start_sets(replace(c, history=[]))
        round_from_sets(c, k, names, sets[:1], "start", {}, save=False)
        return c.history[-1].proposals
    except L.LauncherError:
        if not c.history:
            raise
        top = max(studies.outside_number(c), *(studies.run_index(p) or 0 for r in c.history for p in r.proposals))
        return [replace(p, extra={"run_index": top + 1 + i}) for i, p in enumerate(c.history[-1].proposals)]


def command_preview(s: studies.Study, k: Optional[int] = None, view: Optional[str] = None, n: Optional[int] = None) -> Dict[str, Any]:
    """SM-E3: the whole command of a few real runs, with nothing written, saved or started (launcher.commands_of), and
    the folders of round k (launcher.folders_of; default: the last round, or round 1). view (RN-2): one run of the
    table - of the round about to be sent (`next`) or of the last one sent (`sent`), by its number (default: the
    first)."""
    if not s.launcher.submit:                        # SM-E19: no command yet - the folders are known all the same
        return {"round": k or 1, "per_run": True, "runs": [], "problems": [], "unsent": [], "sources": [], "warnings": [],
                "folders": L.folders_of(s, k)}
    folders = L.folders_of(s, k)
    s = L.claimed(s)[0]                              # E1: the command as the round would be sent
    s, r, runs = _one_run(s, view, n) if view else _some_runs(s)
    return {**L.commands_of(s, r, runs), "folders": folders}


def try_run(s: studies.Study, run_id: str = "", view: Optional[str] = None, n: Optional[int] = None) -> Dict[str, Any]:
    """SM-E4: one of the preview's runs started now, apart from every round (launcher.try_run)."""
    s, r, runs = _try_of(s, view, n) if view else _some_runs(s)
    out = L.try_run(s, r, next((p for p in runs if p.run_id == run_id), runs[0]))
    if out["exit_code"] == 0:
        pace.keep_tried(s, out["seconds"])
    return {**out, "outputs_found": _offered(s, out)}


def _offered(s: studies.Study, tried: Dict[str, Any]) -> List[str]:
    """D6: the columns a test run wrote that the study does not have yet - its outputs, to be taken: numbers, and no
    input, run number or id among them."""
    known = {c.lower() for t in s.tables for c in [*t.roles, *t.rename]} | {n.lower() for n in start_names(s)} | set(L.index_columns(s)) \
        | {c.lower() for t in s.tables for c in [*((s.start.scenarios if s.start else {}).get(t.id) or {}),
                                                 *(((s.start.extra.get("ranges") or {}) if s.start else {}).get(t.id) or {})]} \
        | {"run_id", "run_index", "round", "table", "matched", "state"}

    def number(v: Any) -> bool:
        try:
            float(v)
        except (TypeError, ValueError):
            return False
        return True
    return [c for i, c in enumerate(tried["columns"]) if c.lower() not in known and not c.lower().endswith("_returned")
            and any(number(r[i]) for r in tried["sample"])]


def round_results(s: studies.Study) -> List[str]:
    """J4: the results the rounds brought that the study does not have as columns yet (as a test run's `outputs_found`), of its
    first table - so a goal can name what came back."""
    if not s.path or not s.history or not s.tables:
        return []
    try:
        df = L.read_small_csvs([f for f in [L.whole_table(s, s.tables[0].id)] if f])
    except (OSError, ValueError, L.LauncherError):
        return []
    rows = df.dropna(how="all").tail(200)
    return _offered(s, {"columns": [str(c) for c in df.columns], "sample": [[None if pd.isna(v) else v for v in x] for x in rows.itertuples(index=False)]})


def with_results(d: Dict[str, Any], path: str, edits: Sequence[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Column edits (study_edit.apply) with what they need first: a goal, a limit or a condition on a result that is not a
    column yet, but came back with the rounds, makes it one. (The edits, the columns that are made.)"""
    from svcore import study_edit as se
    have = {c["name"] for c in se.columns(d)} | {str(e.get("to") or e.get("name")) for e in edits if e.get("do") in ("add", "rename")}
    named: List[str] = []
    for e in edits:
        terms = e.get("terms")
        try:
            named += [str(e.get("name"))] if e.get("do") == "limits" else [str(x.get("column")) for x in terms] if e.get("do") == "goal" and isinstance(terms, list) \
                else se.names_in(str(terms.get("expr") or "0")) if e.get("do") == "goal" and isinstance(terms, dict) \
                else [n for line in e.get("lines") or [] for n in se.names_in(str(line))] if e.get("do") == "conditions" and e.get("on") != "inputs" else []
        except (se.EditError, AttributeError):
            continue                                 # said by the edit itself
    want = [n for n in dict.fromkeys(named) if n not in have]
    if not want or not d.get("history"):
        return list(edits), []
    try:
        found = round_results(studies.loads(json.dumps(d), path))
    except ValueError:
        return list(edits), []
    made = [n for n in want if n in found]
    return [*({"do": "add", "name": n, "role": "output"} for n in made), *edits], made


class NothingLeft(L.LauncherError):
    """Every combination typed was proposed already."""


def _try_of(s: studies.Study, view: str, n: Optional[int]) -> Any:
    """The run to try. Asked for one of the next round when there is none to make (J17: no goal yet to choose it by; every
    value ran): one that was sent already is run again - it shows what the program writes as well."""
    try:
        return _one_run(s, view, n)
    except (sweeps_common.StudyError, NothingLeft):
        if view != "next" or not s.history or (n is not None and all(studies.run_index(p) != n for p in s.history[-1].proposals)):
            raise
        return _one_run(s, "sent", n)


def try_command(s: studies.Study, n: Optional[int] = None) -> Dict[str, Any]:
    """The command `try_run` would run, nothing started: {command_text, cwd}."""
    s, r, runs = _try_of(L.claimed(s)[0], "next", n)
    return (L.commands_of(s, r, runs)["runs"] or [{}])[0]


def _one_run(s: studies.Study, view: str, n: Optional[int]) -> Any:
    """The study's copy, the round and one run of it, as the table shows it (with the user's changes)."""
    if view == "sent":
        c = replace(s, history=list(s.history))
        studies.assign_run_indices(c)
        r = L.get_round(c)
        runs = r.proposals
    else:
        try:
            up = upcoming(s)
        except NotAsked:
            raise L.LauncherError("Ask your optimizer for the round first: its runs are not known yet.") from None
        c, runs = up.study, up.runs
        rs = edited(s, up)
        if rs:
            row = next((x for x in rs if x.n == n), next((x for x in rs if not x.off), rs[0]))
            if row.problem and row.problem["code"] != "same":
                raise L.LauncherError(round_edit.said(row))
            runs, n = round_edit.proposals(c, up.round, rs, everyone=True), row.n
        if not runs:
            raise NothingLeft("There is nothing left to run: every set of the envelope was proposed already.")
        r = c.history[-1]
    if not runs:
        raise L.LauncherError("The round has no run.")
    return replace(c, history=list(c.history)), r, [replace(next((p for p in runs if studies.run_index(p) == n), runs[0]))]


def _some_runs(s: studies.Study) -> Any:
    """A copy of the study, and a few real runs in it: the last round's (its first, second and last), or round 1's as it
    would be sent."""
    import copy
    s = copy.deepcopy(s)
    if not busy(s) and outdated(s):                  # the round is made again from the study of now (run_round)
        s.history.pop()
    if not s.history or not s.history[-1].proposals:
        names, grid, extra = start_sets(s)
        rows = grid if len(grid) <= PREVIEW_SETS else grid[:1]      # whole: each run's number is the one it will be sent with
        round_from_sets(s, 1, names, rows, "start", extra, save=False)
    r = s.history[-1]
    ps = r.proposals
    if not ps:                                       # nothing to show or try: say why (an empty list crashed the preview)
        raise L.LauncherError("There is no run to show yet: " + (
            "the study has no table - add one (its outputs) in Columns and goal." if not s.tables else
            "the scenarios chosen leave none - tick at least one value of each scenario in Columns and goal."))
    pick = ps if len(ps) <= PREVIEW_RUNS else [ps[0], ps[1], ps[-1]]
    return s, r, pick


def run_again(s: studies.Study, rounds: Sequence[int], table: Optional[str] = None) -> Dict[str, Any]:
    """*Run the N that are missing*: the runs of these rounds that have no result (whole.lost_runs), each once, in the background - of one round
    in that round, of several as a round of their own. {again: how many}."""
    todo = whole.lost_runs(s, rounds, table)
    if not todo:
        raise L.LauncherError("Every run of these rounds has its result: there is nothing to send again.")
    r = next((x for x in s.history if x.round == rounds[0]), None)
    if len(rounds) == 1 and r is not None:
        want = {studies.same_run(studies.Proposal(table=t, values=v)) for t, v in todo}
        ids = {p.run_id for p in r.proposals if studies.same_run(p) in want}
        return {**send(s, lambda: L.rerun_failed(s, r.round, only=ids), {"send": "rerun", "round": r.round, "only": sorted(ids)}), "again": len(ids)}
    start_background(s, "next", None, manual={"failed": {"rounds": list(rounds), **({"table": table} if table else {})}})
    return {"round": None, "again": len(todo)}


def missing_round(s: studies.Study, k: int, only: Optional[List[Dict[str, Any]]] = None, again: bool = False, rounds: Optional[Sequence[int]] = None, table: Optional[str] = None) -> Dict[str, Any]:
    """SC: run the missing scenarios - every set that ran some scenarios and not others gets the rest (only: just these
    sets), one round, reason "missing". again: *Run them again* - the runs that were sent and gave no result instead (a
    crash is not a scenario nobody asked for); rounds: of these rounds alone, each combination once."""
    from svcore import scenarios
    try:
        if again and rounds:
            f = whole.failures(s, round_=rounds[0]) if len(rounds) == 1 else None
            spent = {json.dumps(x, sort_keys=True, default=str) for x in ((f or {}).get("twice") or {}).get("combinations") or []}
            todo = [(t, v) for t, v in whole.lost_runs(s, rounds, table)
                    if json.dumps(whole._common(s, studies.Proposal(table=t, values=v)), sort_keys=True, default=str) not in spent]
        else:
            todo = scenarios.failed_runs(s, only=only) if again else scenarios.missing_runs(s, only=only)
    except sweeps_common.StudyError as e:
        raise L.LauncherError(str(e)) from None
    def same(tid: str, vals: Dict[str, Any]) -> Any:
        return tid, studies.same_values(vals)
    # a run already waiting is not asked for twice - in a round that is written, or runs (one that was stopped keeps "pending" on what never ran)
    # - unless these rounds' lost runs were asked for by their number: a round that is only written sends nothing by itself, and the button counted them
    waits = [r for r in s.history if L.only_written(s, r) and not (again and rounds) or L.running(s, r.round)]
    pend = {same(p.table, p.values) for r in waits for p in r.proposals if p.state in ("pending", "submitted")}
    runs = []
    for tid, vals in todo:
        if same(tid, vals) not in pend:
            runs.append(studies.Proposal(run_id=next_sets.run_id(s.name, k, tid, vals), table=tid, values=vals,
                                         reason="missing", state="pending"))
    if not runs:
        return {"round": k, "candidates": 0, "runs": 0, "exhausted": True}
    if again:
        for r in s.history:
            if any(p.state in ("failed", "submitted") for p in r.proposals):
                try:
                    whole.remember(s, r, L.status(s, r.round, collect=False, save=False), runs)
                except (L.LauncherError, OSError, ValueError):
                    continue
    raw = {shared: col for t in s.tables for col, shared in t.rename.items()}
    sets = {tuple(studies.same_cell(p.values.get(raw.get(n, n))) for n in start_names(s)) for p in runs}
    twice = studies.add_round(s, studies.Round(round=k, date=outside.date(),
                                               folder=s.next.folder.replace("{{round}}", str(k)), proposals=runs,
                                               extra={"strategy": "again" if again else "missing", "runs": len(runs)}))
    studies.save(s)
    return {"round": k, "candidates": len(sets), "runs": len(runs) - twice, "exhausted": False}


def _set_key(s: studies.Study, vals: Dict[str, Any]) -> tuple:
    """A run's set (the shared parameters, by their common names) as a key - numbers compared as numbers."""
    raw = {shared: col for t in s.tables for col, shared in t.rename.items()}
    out = []
    for n in start_names(s):
        v = vals.get(n) if vals.get(n) is not None else vals.get(raw.get(n, n))
        out.append(studies.same_cell(v))
    return tuple(out)


def seeds_asked(s: studies.Study) -> Dict[tuple, set]:
    """MC: per set, the seeds asked of it in any round so far (whatever came of them)."""
    from svcore import montecarlo
    mc = montecarlo.settings(s)
    out: Dict[tuple, set] = {}
    if mc is None:
        return out
    for r in s.history:
        for p in r.proposals:
            v = p.values.get(mc.column)
            if v is not None:
                out.setdefault(_set_key(s, p.values), set()).add(int(round(float(v))))
    return out


def leaders(s: studies.Study, top: int) -> List[Dict[str, Any]]:
    """The best `top` sets that hold, as ranked now."""
    try:
        rows = sweeps_common.rank(s)["rows"]
    except sweeps_common.StudyError:
        return []
    return [r["values"] for r in rows if r["feasible"]][:top]


def more_samples_round(s: studies.Study, k: int, sets: Optional[List[Dict[str, Any]]] = None,
                       seeds: Optional[List[int]] = None) -> Dict[str, Any]:
    """MC (C5): more samples for the leading sets only (the given sets, else the adaptive block's `top`); one round,
    reason "samples". First each leader gets the seeds the other leaders ran and it did not (a set that became a
    leader late), then the next seeds (after every seed the study used) - the same for each, so the seeds they share
    keep growing (common random numbers). At most `up_to` samples per set (adaptive), `step` new seeds a round
    (default count). seeds: exactly these (each set the ones it lacks)."""
    from svcore import montecarlo, scenarios
    mc = montecarlo.settings(s)
    if mc is None:
        raise L.LauncherError("More samples need Monte Carlo: give the study its Monte Carlo block (the seeds, how many "
                              "per set) first.")
    if not mc.per_run:
        raise L.LauncherError("More samples run more seeds of a set - only with Monte Carlo per run. With the samples "
                              "drawn inside the program (mode inside), raise the count and run the sets again.")
    ad = mc.adaptive
    names = start_names(s)
    if sets is None:
        sets = leaders(s, ad.top if ad else montecarlo.Adaptive().top)
    if not sets:
        return {"round": k, "candidates": 0, "runs": 0, "exhausted": True}
    _, rows, _ = _given_sets(s, names, sets)
    asked = seeds_asked(s)
    own = [asked.get(_set_key(s, dict(zip(names, r))), set()) for r in rows]
    cap = ad.up_to if ad is not None else 1 << 30
    keep = [i for i in range(len(rows)) if len(own[i]) < cap]         # a set with up_to samples already gets no more
    rows, own = [rows[i] for i in keep], [own[i] for i in keep]
    if seeds is not None:
        new = [int(x) for x in seeds]
        union: set = set()
    else:
        union = set().union(*own) if own else set()
        used = max([max(mc.seeds)] + [max(x) for x in asked.values() if x])
        n = min(ad.step if ad else mc.count, cap - len(union))
        new = list(range(used + 1, used + 1 + max(0, n)))
    take = [(sorted(union - o) + [x for x in new if x not in o])[:max(0, cap - len(o))] for o in own]
    rows, take = [r for r, x in zip(rows, take) if x], [x for x in take if x]
    if not rows:
        return {"round": k, "candidates": 0, "runs": 0, "exhausted": True}
    st = scenarios.settings(s)
    return round_from_sets(s, k, names, rows, "samples",
                           {"strategy": "samples", "seeds": new, "filled": sum(len(set(x) - set(new)) for x in take),
                            "sets": len(rows)}, st=st, seeds_of=take)


def wants_samples(s: studies.Study, rk: Optional[Dict[str, Any]] = None) -> bool:
    """MC adaptive: the best and the runner-up are not told apart yet and the leaders can still get more samples."""
    from svcore import montecarlo
    mc = montecarlo.settings(s)
    if mc is None or mc.adaptive is None or not mc.per_run:
        return False
    if rk is None:
        try:
            rk = sweeps_common.rank(s)
        except sweeps_common.StudyError:
            return False
    cmp = (rk.get("monteCarlo") or {}).get("compare")
    if not cmp or cmp.get("verdict") == "better":
        return False
    asked = seeds_asked(s)
    tops = [r["values"] for r in rk["rows"] if r["feasible"]][:mc.adaptive.top]
    return any(len(asked.get(_set_key(s, v), set())) < mc.adaptive.up_to for v in tops)


def _tables_empty(s: studies.Study) -> bool:
    if not s.history and s.path:
        s = L.claimed(s)[0]                 # E1: what is there may be another study's rounds - this one starts beside them
    return all(not s.table_files(t) for t in s.tables)


STRATEGIES = ("pool", "left", "near", "genetic", "external", "manual")


def next_settings(s: studies.Study) -> Dict[str, Any]:
    """EV5 (`next.strategy`, `next.pick`, `next.external`, `next.stop`): how the next round is chosen and when the loop
    stops. A study without them: near the best (W15's kinds), today's stop rule."""
    ex = s.next.extra
    st = ex.get("strategy")
    pick = ex.get("pick") if isinstance(ex.get("pick"), dict) else None
    ext = ex.get("external") if isinstance(ex.get("external"), dict) else {}
    stop = ex.get("stop") if isinstance(ex.get("stop"), dict) else None
    manual = ex.get("manual") if isinstance(ex.get("manual"), dict) else {}      # SX2: the hand envelope kept in Next runs
    return {"strategy": st if st in STRATEGIES else "near", "pick": pick, "external": ext, "stop": stop, "manual": manual}


def propose(s: studies.Study, strategy: Optional[str] = None, manual: Optional[Dict[str, Any]] = None, save: bool = True,
            cap: Optional[int] = None) -> Dict[str, Any]:
    """`_propose`, and K7: a run that came back in a round not counted is not sent again in silence - what is written is without
    them (`held` {runs, sets, rounds}; nothing else: exhausted), unless `ran_before.again`. In a preview they are marked, for
    the table to show. Runs or combinations given by hand (manual) are sent as given."""
    p = _propose(s, strategy, manual, save, cap)
    if p["exhausted"] or (manual and not {around.KEY, "complete", "elsewhere"} & manual.keys()) or not studies.round_choice(s, "not_counted"):
        return p
    now = studies.load(s.path) if save and s.path else s
    r = now.history[-1]
    ran_before.mark(replace(now, history=now.history[:-1]), r.proposals)
    if not save:
        return p
    gone = ran_before.take_out(r)
    if gone:
        names, own = start_names(now), {t.id: {c: o for o, c in t.rename.items()} for t in now.tables}
        every = {tuple(studies.same_cell(q.values.get(own.get(q.table, {}).get(n, n))) for n in names) for q in r.proposals}
        apart = ran_before.said(gone, names, own)
        if not r.proposals:
            now.history.pop()
        elif p.get("files"):
            next_sets.write_tables(now, r.round, r.folder, [{"run_id": q.run_id, "table": q.table, "reason": q.reason, "values": q.values} for q in r.proposals])
        p = {**p, "held": apart, "candidates": len(every), "runs": len(r.proposals), "exhausted": not r.proposals}
    studies.save(now)
    s.history, s.base = now.history, now.base
    return p


def _propose(s: studies.Study, strategy: Optional[str] = None, manual: Optional[Dict[str, Any]] = None, save: bool = True,
             cap: Optional[int] = None) -> Dict[str, Any]:
    """The next round (`_chosen_round`) and - rule V - the runs that complete combinations a scenario value added since was
    never sent for, unless the user unticked them (`next.complete`). manual {complete: true}: those alone (*Complete 3 more*)."""
    alone = bool(manual and manual.get("complete"))
    more = whole.completing(s) if alone or (not manual and s.history and whole.is_on(s)) else []
    sets = len({_set_key(s, v) for _t, v in more})
    k = max((r.round for r in s.history), default=0) + 1
    p = {"round": k, "candidates": 0, "runs": 0, "exhausted": True} if alone else _chosen_round(s, strategy, manual, save, cap)
    if not more:
        return p
    if save and s.path and not p["exhausted"]:
        now = studies.load(s.path)                   # (near the best writes the file itself)
        s.history, s.base = now.history, now.base
    runs = [studies.Proposal(run_id=next_sets.run_id(s.name, k, tid, v), table=tid, values=v, reason="missing", state="pending") for tid, v in more]
    if p["exhausted"]:
        twice = studies.add_round(s, studies.Round(round=k, date=outside.date(),
                                                   folder=s.next.folder.replace("{{round}}", str(k)), proposals=runs, extra={"strategy": "complete"}))
    else:
        s.history[-1].proposals += runs
        twice = studies.once(s.history[-1])
        studies.assign_run_indices(s)
    r = s.history[-1]
    r.extra["completed"] = len(runs) - twice
    if save:
        studies.save(s)
        if p.get("files"):
            next_sets.write_tables(s, k, r.folder, [{"run_id": q.run_id, "table": q.table, "reason": q.reason, "values": q.values} for q in r.proposals])
    return {**p, "candidates": p["candidates"] + sets, "runs": p["runs"] + len(runs) - twice, "exhausted": False}


def _chosen_round(s: studies.Study, strategy: Optional[str] = None, manual: Optional[Dict[str, Any]] = None, save: bool = True,
                  cap: Optional[int] = None) -> Dict[str, Any]:
    """The next round: the start (round 1: the start grid or its pick), else as the study says it is chosen (EV5) -
    the next part of the envelope (pool), near the best (the next-sets engine), genetic (EV6), my optimizer (external), a new
    envelope by hand (manual: {envelope: {param: text}, pick}, exactly the given sets: {sets: [{param: value}]}, or
    exactly the given runs: {runs: [{table, values}]} - scenarios and seeds included).
    strategy / manual: this round only. save False (RN-2): the round is only in `s` - nothing is written (`upcoming`)."""
    if manual and isinstance(manual.get("runs"), list):
        k = max((r.round for r in s.history), default=0) + 1
        return _add_round(s, k, round_edit.exact_rows(s, manual["runs"], _template_runs(s)), {"strategy": "manual", "given": len(manual["runs"])})
    if not s.history and _tables_empty(s) and not manual:
        if s.start_plan() is None:
            raise L.LauncherError("The tables have no runs yet: give the study a start (Set up - the start grid and the "
                                  "scenarios; in the file: start.grid and start.scenarios) or a first table of runs to begin from.")
        if branches.tree(s) is not None:          # SX3: round 1 of each branch, as one round
            return _propose_branches(s, "pool", None, 1, save, cap)
        return start_round(s, save, cap)
    if manual and manual.get("missing"):           # SC: run the missing scenarios (every set, or the ones given)
        k = max((r.round for r in s.history), default=0) + 1
        only = manual.get("missing") if isinstance(manual.get("missing"), list) else None
        return missing_round(s, k, only)
    if manual and manual.get("failed"):            # ... or those that failed, again
        k = max((r.round for r in s.history), default=0) + 1
        of = manual["failed"]
        return missing_round(s, k, of if isinstance(of, list) else None, again=True, rounds=of.get("rounds") if isinstance(of, dict) else None, table=of.get("table") if isinstance(of, dict) else None)
    if manual and manual.get("samples"):           # MC: more samples for the leaders (or the sets given)
        k = max((r.round for r in s.history), default=0) + 1
        given = manual.get("samples") if isinstance(manual.get("samples"), list) else None
        seeds = manual.get("seeds") if isinstance(manual.get("seeds"), list) else None
        return more_samples_round(s, k, given, seeds)
    if s.history and not manual and _all_left_out(s) and s.start_plan() is not None and branches.tree(s) is None:
        names, grid, extra = start_sets(s)           # B7: every round was left out - nothing to go on from: the start again
        return round_from_sets(s, max(r.round for r in s.history) + 1, names, grid, "start", extra, save=save, cap=cap)
    if manual and isinstance(manual.get(around.KEY), dict) or not manual and not strategy and s.history and around.asked(s):
        return _around_round(s, (manual or {}).get(around.KEY) or around.block(s), save, cap)        # W4: around one combination, and nothing else
    if not manual and not strategy and next_settings(s)["strategy"] != "left" and (typed := _typed(s)) is not None:      # D1: what was typed since the last round wins
        k = max((r.round for r in s.history), default=0) + 1
        return round_from_sets(s, k, start_names(s), typed, "pool", {"strategy": "typed"}, save=save, cap=cap)
    if manual and steady.KEY in manual:              # SWP-2: is it steady? - around one combination, and nothing else
        return _steady_round(s, manual[steady.KEY], save, cap)
    if manual and manual.get("elsewhere"):           # SWP-2: is another place better?
        if branches.tree(s) is not None:
            raise L.LauncherError("Checking elsewhere does not go with design choices yet: each branch is searched by itself.")
        return _near_round(s, max((r.round for r in s.history), default=0) + 1, save, elsewhere=True)
    how = "manual" if manual else (strategy or next_settings(s)["strategy"])
    if how == "manual" and not manual:
        # SX2: the envelope edited in Next runs (next.manual); a parameter it does not name runs as in the space
        kept = next_settings(s)["manual"]
        env = {n: str(t) for n, t in (kept.get("envelope") or {}).items() if str(t).strip()} if isinstance(kept.get("envelope"), dict) else {}
        manual = {"envelope": env, "pick": kept.get("pick") if isinstance(kept.get("pick"), dict) else {"how": "all"}}
    if how not in STRATEGIES:
        raise L.LauncherError(f"Choose the next round by '{how}'? One of: {', '.join(STRATEGIES)}.")
    k = max((r.round for r in s.history), default=0) + 1
    if branches.tree(s) is not None:
        return _propose_branches(s, how, manual, k, save, cap)
    if how == "near":
        return _near_round(s, k, save)
    names, sets, extra = _engine(s, how, manual, k)
    if not len(sets):
        return {"round": k, "candidates": 0, "runs": 0, "exhausted": True}
    return round_from_sets(s, k, names, sets, REASONS[how], extra, save=save, cap=cap)


def _near_round(s: studies.Study, k: int, save: bool, elsewhere: bool = False) -> Dict[str, Any]:
    """The next-sets engine's round (near the best; elsewhere: the one that checks the other places, `check` in its record)."""
    r = next_sets.next_runs(s, write=save, held=not elsewhere, elsewhere=elsewhere)
    extra = {"strategy": "near", **({"check": True} if elsewhere else {"around": r["around"]}), **_whys(r)}
    if not save and r["runs"]:
        studies.add_round(s, studies.Round(round=k, folder=r["folder"], extra=extra, proposals=[studies.Proposal(
            run_id=x["run_id"], table=x["table"], values=x["values"], reason=x["reason"], state="pending") for x in r["runs"]]))
    if r["written"]:
        s2 = studies.load(s.path)
        s2.history[-1].extra.update(extra)
        studies.save(s2)
    return {"round": r["round"], "candidates": r["counts"]["candidates"], "runs": r["counts"]["runs"], "exhausted": r["exhausted"], "files": r["files"]}


def _steady_round(s: studies.Study, of: Any, save: bool, cap: Optional[int]) -> Dict[str, Any]:
    """SWP-2: the round of svcore/steady.py around the best (or a combination given)."""
    k, names = max((r.round for r in s.history), default=0) + 1, start_names(s)
    if branches.tree(s) is not None:
        raise L.LauncherError("This check does not go with design choices yet.")
    try:
        got = steady.look(s, next_sets.known_of(s, names), of if isinstance(of, dict) else None)
    except sweeps_common.StudyError:
        got = {"error": "no_best"}
    if got["error"]:
        raise L.LauncherError("No combination meets every limit yet: there is nothing to check." if got["error"] == "no_best" else
                              "No parameter can move a little: each is a word, or a list of the values it can be. Give one a tolerance.")
    if not got["sets"]:                              # all of them ran in earlier rounds: the answer is there
        s.history[-1].extra[steady.KEY] = steady.record(got, names)
        if save:
            studies.save(s)
        return {"round": k, "candidates": 0, "runs": 0, "exhausted": True}
    return round_from_sets(s, k, names, [[x[n] for n in names] for x in got["sets"]], steady.KEY,
                           {"strategy": steady.KEY, steady.KEY: steady.record(got, names)}, save=save, cap=cap)


MORE_ROUNDS = 5                  # so many rounds more at most before *converged*
EXPECTED = 0.002                 # a better goal is expected still: by so much of what the goal changes over the space


def check_due(s: studies.Study, pts: Sequence[Dict[str, Any]]) -> bool:
    """SWP-2: the best stayed for two rounds - is one more round worth it before *converged* is said? Yes while the estimates expect a
    better goal somewhere, MORE_ROUNDS times at most; those rounds look elsewhere too. Measured (tools/steer_bench.py, five hard cases): the best missed in 16
    of 60 without it, 5 with it; a case that is easy stays as short. Not where the app does not choose the runs, where the user said
    himself what is little (`converge_pct`), or does not want it (`next.stop.check: false`)."""
    rules = next_settings(s)["stop"] or {}
    if rules.get("check") is False or rules.get("converge_pct") or next_settings(s)["strategy"] not in ("near", "genetic") or branches.tree(s) is not None:
        return False
    pts = judged_points(list(pts), s)
    same = 0
    along = pts[-1].get("front") if pts else None
    for p in reversed(pts):
        if p["round"] <= along["grew"] if along else p.get("values") != pts[-1].get("values"):
            break
        same += bool(p.get("check"))
    if same >= MORE_ROUNDS:
        return False
    try:
        kn = next_sets.known_of(s, start_names(s))
    except sweeps_common.StudyError:
        return False
    g = kn.runs.goal[np.isfinite(kn.runs.goal)]
    if len(g) > 1 and s.tables and s.tables[0].objective.expr and np.ptp(g) == 0:
        return True                                       # the goal the same in every run: nothing was learnt of it yet, not "the best"
    return steer.Steer(kn.space, kn.space.words, kn.runs).promise() >= (front.GROWS if kn.runs.goals is not None else EXPECTED)      # (between two of a front there is always a little to gain)


def checked(s: studies.Study, pts: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The rounds that looked elsewhere since the best was found, none of them better: {rounds, sets, runs}; None: there was none."""
    if not pts or pts[-1].get("values") is None:
        return None
    along = pts[-1].get("front")
    since = next((i + 1 for i in range(len(pts) - 1, -1, -1) if (pts[i]["round"] < along["grew"] if along else pts[i].get("values") != pts[-1]["values"])), 0)
    ks = {p["round"] for p in pts[since + 1:] if p.get("check")}
    mine = [r for r in s.history if r.round in ks]
    names = start_names(s)
    return {"rounds": sorted(ks), "sets": sum(len({tuple(studies.same_cell(p.values.get(n)) for n in names) for p in r.proposals}) for r in mine),
            "runs": sum(len(r.proposals) for r in mine)} if mine else None


WHY_KEPT = 200                  # a round's combinations whose reason is kept in the study file (the first ones)


def _whys(r: Dict[str, Any]) -> Dict[str, Any]:
    """Why each combination of the round was chosen, beside its values - for the table of the runs."""
    got = [{"values": c["values"], **c["why"]} for c in (r.get("candidates") or [])[:WHY_KEPT] if c.get("why")]
    return {"why": got} if got else {}


def _around_round(s: studies.Study, b: Dict[str, Any], save: bool, cap: Optional[int]) -> Dict[str, Any]:
    """W4, *Look closer*: the round of svcore/around.py - nothing left there: exhausted, never a round around something else."""
    k = max((r.round for r in s.history), default=0) + 1
    got = around.look(s, b.get("of"), b.get("not"))
    if got["error"]:
        return {"round": k, "candidates": 0, "runs": 0, "exhausted": True, "around": got}
    names = start_names(s)
    r = round_from_sets(s, k, names, around.sets_of(got, names), REASONS["near"], {"strategy": "near", "around": {w: got[w] for w in ("mode", "values", "best")}},
                        save=save, cap=cap)
    return {**r, "around": got}


def _typed(s: studies.Study) -> Any:
    """The sets of *the values I typed* (svcore/typed_values.py), or None: the round is chosen as always."""
    from svcore import run_pool
    try:
        return typed_values.sets(s, start_names(s))
    except run_pool.PoolError:
        return None


COUNTED = ("limits", "refine", "boundary", "explore", "gap")          # near the best says how many of each
REASONS = {"pool": "pool", "left": "pool", "manual": "manual", "external": "external", "genetic": "genetic", "near": "refine"}


def _engine(s: studies.Study, how: str, manual: Optional[Dict[str, Any]], k: int) -> Any:
    """The sets one engine proposes for the study (or one branch's view of it): (names, sets, the record's extra)."""
    from svcore import run_pool
    names = start_names(s)
    try:
        if how == "near":
            r = next_sets.next_runs(s, write=False, round_no=k, held=True)
            seen, rows = set(), []
            for one in r.get("candidates") or []:             # (by the study's names: a run says a renamed input by the program's - and it was sent without it)
                row = [one["values"].get(n) for n in names]
                key = tuple(studies.same_cell(x) for x in row)
                if key not in seen:
                    seen.add(key)
                    rows.append(row)
            return names, rows, {"strategy": "near", **_whys(r)}
        if how == "external":
            sets, extra = external_sets(s, k, names)
        elif how == "left":                              # T3: every typed combination not sent yet
            sets, extra = typed_left.sets(s, names)
        elif how == "genetic":
            from svcore import genetic
            sets, extra = genetic.next_sets(s, k, names)
        elif how == "manual" and manual is not None and isinstance(manual.get("sets"), list):
            return _given_sets(s, names, manual["sets"])
        else:
            texts = (manual or {}).get("envelope") if how == "manual" else None
            pool = run_pool.of_study(s, texts=texts if isinstance(texts, dict) else None)
            pick = (manual or {}).get("pick") if how == "manual" else next_settings(s)["pick"]
            if not isinstance(pick, dict) or not pick.get("how"):
                pick = {"how": "spread" if pool.continuous else "first", "n": max(1, int(s.next.batch))}
            sets = pool.pick(pick["how"], pick.get("n"), pick.get("where", ""))["sets"][names]
            extra = {"strategy": how, "pick": dict(pick)}
            if how == "manual":
                extra["envelope"] = {n: str(t) for n, t in (texts or {}).items()}
    except run_pool.PoolError as e:
        raise L.LauncherError(str(e)) from None
    return names, sets, extra


def _given_sets(s: studies.Study, names: List[str], given: List[Any]) -> Any:
    """The owner (2026-12-14: "how do I run THIS suggestion, not the algorithm"): the next round is exactly these sets
    ({parameter: value} each - Next runs' suggestions, or sets picked by hand), each in every scenario as always."""
    rows, seen = [], set()
    raw = {shared: col for t in s.tables for col, shared in t.rename.items()}     # a table's own name for a parameter
    for i, g in enumerate(given):
        if not isinstance(g, dict):
            raise L.LauncherError(f"Set {i + 1} of the round is not a list of parameter values: {g!r}.")
        g = {n: g.get(n) if g.get(n) is not None else g.get(raw.get(n, n)) for n in names}
        miss = [n for n in names if g.get(n) is None]
        if miss:
            raise L.LauncherError(f"Set {i + 1} of the round gives no value for {', '.join(miss)} - every set needs one "
                                  f"for each parameter the study varies ({', '.join(names)}).")
        row = [g[n] for n in names]
        key = tuple(studies.same_cell(x) for x in row)
        if key not in seen:                          # the same set twice runs once
            seen.add(key)
            rows.append(row)
    if not rows:
        raise L.LauncherError("No set was given for the round: choose the sets to run first.")
    return names, rows, {"strategy": "manual", "sets": len(rows)}


def _propose_branches(s: studies.Study, how: str, manual: Optional[Dict[str, Any]], k: int, save: bool = True,
                      cap: Optional[int] = None) -> Dict[str, Any]:
    """SX3: every live branch proposes by the same engine on its own view (svcore/branches.py); the round is the union.
    A branch with no runs yet starts as a new study does (the start grid / its pick)."""
    from svcore.sweep.options import path_label
    paths = branches.live(s)
    if not paths:
        raise L.LauncherError("Every branch of the design choices is stopped: start one again in Run > Advanced (Branches of the design choices).")
    per, counts, notes = [], {}, {}
    given = manual["sets"] if how == "manual" and manual and isinstance(manual.get("sets"), list) else None
    if given is not None:                            # exactly these, each to its own choice - also one that was stopped: a person asked for it
        paths = [p for p in branches.all_branches(s) if any(branches.matches(branches.named(s, g), p) for g in given)]
        lost = [g for g in given if not any(branches.matches(branches.named(s, g), p) for p in paths)]
        if lost:
            cols = ", ".join(sorted(branches.tree_columns(branches.tree(s))[0]))
            raise L.LauncherError(f"{len(lost)} of the {len(given)} combinations given do not say which design choice they are of ({cols}), so nothing was sent. "
                                  f"The first: {', '.join(f'{c} {v}' for c, v in lost[0].items() if v is not None) or 'an empty one'}.")
    for path in paths:
        b = branches.view(s, path)
        lab = path_label(path)
        try:
            if given is not None:
                names, sets, _ = _given_sets(b, start_names(b), [g for g in given if branches.matches(branches.named(s, g), path)])
            elif not any(r.proposals for r in b.history) and _branch_empty(b):
                names, sets, _ = start_sets(b)
            else:
                m = manual
                if how == "manual" and manual and isinstance(manual.get("envelope"), dict):
                    keep = branches.keeps(s, path)
                    m = {**manual, "envelope": {n: t for n, t in manual["envelope"].items() if keep(n)}}
                names, sets, _ = _engine(b, how, m, k)
        except (L.LauncherError, sweeps_common.StudyError) as e:
            if given is not None:                    # all of what was ticked, or nothing
                raise
            notes[lab] = str(e)
            continue
        rows = [list(x) for x in (sets.to_numpy() if hasattr(sets, "to_numpy") else sets)]
        counts[lab] = len(rows)
        if rows:
            per.append((path, names, rows))
    if not per:
        if notes and len(notes) == len(paths):
            raise L.LauncherError("No branch could propose a round: " + "; ".join(f"{k_}: {v}" for k_, v in notes.items()))
        return {"round": k, "candidates": 0, "runs": 0, "exhausted": True}
    names, rows = branches.union(per, start_names(s))
    extra: Dict[str, Any] = {"strategy": how, "branches": counts}
    if notes:
        extra["branch_notes"] = notes
    return round_from_sets(s, k, names, rows, REASONS.get(how, how), extra, save=save, cap=cap)


def _branch_empty(b: studies.Study) -> bool:
    """No row of the branch in any table yet."""
    try:
        sweeps_common.load_tables(b)
    except sweeps_common.StudyError:
        return True
    return False


def _state(s: studies.Study, k: int, names: List[str], want: int) -> Dict[str, Any]:
    """What an outside optimizer is told (ask / tell): the envelope, every run so far (inputs, holds, score, each
    table's state), the conditions, the goal, how many sets are wanted and what was tried."""
    from svcore import run_pool
    pool = run_pool.of_study(s)
    try:
        ranked = sweeps_common.rank(s, detail=True)
    except sweeps_common.StudyError:
        ranked = {"rows": [], "limits": []}
    rows = ranked["rows"]

    def number(x: Any) -> Optional[float]:
        return float(x) if x is not None and np.isfinite(x) else None
    sign = [1.0 if t.objective.sense == "min" else -1.0 for t in s.tables]
    return {
        # SWP-1: every limit with its scale (one unit of `far`), and per run how far it is from each - `by` in the limit's
        # own units (+ broken, - met), `far` over the scale, in its worst scenario; `distance`: all together (0: holds).
        # null: not known (the run failed, or gave no such result) - not far
        "limits": ranked["limits"],
        "study": s.name, "round": k, "want": want, "names": names,
        "envelope": {n: (s.search.params[n].extra.get("text") if n in s.search.params else "") or "" for n in names},
        "params": [{"name": a.name, **({"values": [x if isinstance(x, str) else float(x) for x in a.values]} if a.values is not None
                                       else {"min": a.lo, "max": a.hi, "log": a.log})} for a in pool.axes],
        "conditions": list(pool.constraints),
        "goal": [{"table": t.id, "objective": {"expr": t.objective.expr, "sense": t.objective.sense}, "constraints": list(t.constraints)}
                 for t in s.tables],
        "runs": [{"values": r["values"], "holds": bool(r["feasible"]), "score": r["score"],
                  "tables": {x["table"]: x["status"] for x in r.get("tables", [])}, "failed": r["away"]["failed"],
                  "distance": number(r["away"]["total"]),
                  "limits": [{"by": number(b), "far": number(f), **({"in": w} if w else {})}
                             for b, f, w in zip(r["away"]["margins"], r["away"]["far"], r["away"]["where"])],
                  "goals": [number(g * k_) for g, k_ in zip(r["away"]["scores"], sign)]} for r in rows],
        "tried": [list(x) for x in sorted(pool.taken, key=str)],
    }


def snap(pool: Any, df: Any) -> Any:
    """Each value to the envelope: a list's nearest value, a continuous range's clip."""
    import pandas as pd
    out = df.copy()
    for a in pool.axes:
        col = pd.to_numeric(out[a.name], errors="coerce") if a.values is None or a.values.dtype != object else out[a.name]
        if a.values is None:
            out[a.name] = np.clip(col.astype(float), a.lo, a.hi)
        elif a.values.dtype != object:
            v = np.asarray(a.values, float)
            x = col.astype(float).to_numpy()
            out[a.name] = v[np.abs(v[None, :] - x[:, None]).argmin(axis=1)]
    return out


class NotAsked(Exception):
    """RN-2: the next round is my optimizer's, and looking at it does not run a program - it is asked by a press."""


# how an outside optimizer is asked: "run" (a round is sent: its kept answer, else run it), "kept" (a look: only the kept
# answer), "ask" (*Ask my optimizer*: run it and keep the answer - what is shown is what is sent)
_ASK: ContextVar[str] = ContextVar("ask_optimizer", default="run")


def external_sets(s: studies.Study, k: int, names: List[str]) -> Any:
    """My optimizer (EV5, ask / tell): the app writes {{state}} (JSON) and runs the command (no shell, in the round's
    folder); it writes {{out}} - CSV, or JSON (a list of sets or {"sets": [...]}); the sets are snapped to the
    envelope (unless `snap: false`), the ones tried already and those the conditions refuse are dropped."""
    import pandas as pd
    from svcore import placeholders as ph
    from svcore import run_pool
    ex = next_settings(s)["external"]
    cmd = ex.get("command")
    cmd = [str(a) for a in cmd] if isinstance(cmd, list) else L.ph_split(cmd) if isinstance(cmd, str) else []
    # SX8: no command yet - the example optimizer, run by the app itself (also for the app's old default, which ran a
    # `python` the machine may not have, in the round's folder where no my_optimizer.py is)
    if not cmd or cmd == ["python", "my_optimizer.py", "{{state}}", "{{out}}"]:
        from svcore.study_cases import default_optimizer
        cmd = default_optimizer(s.folder)
    want = max(1, int(s.next.batch))
    rdir = os.path.join(s.folder, s.next.folder.replace("{{round}}", str(k)))
    tag = getattr(s, "_branch_tag", "")              # SX3: each branch its own files
    tag = f"_{tag}" if tag else ""
    state, out = os.path.join(rdir, f"optimizer_state{tag}.json"), os.path.join(rdir, f"optimizer_out{tag}.csv")
    told = json.dumps(_state(s, k, names, want), indent=1, default=str)
    kept, key = os.path.join(rdir, f"optimizer_proposal{tag}.json"), round_edit.key_of({"state": told, "command": cmd, "snap": ex.get("snap", True)})
    record = {"strategy": "external", "asked": want, "snap": ex.get("snap", True) is not False}
    if _ASK.get() != "ask":
        try:
            had = json.loads(read_text(kept))
        except (OSError, ValueError):
            had = {}
        if had.get("key") == key:                    # asked already for this very state: that answer
            return pd.DataFrame(had["sets"], columns=names), record
        if _ASK.get() == "kept":
            raise NotAsked()
    os.makedirs(rdir, exist_ok=True)
    atomic_write(state, told)
    if os.path.exists(out):
        os.remove(out)
    args = ph.render_args(cmd, {"state": state, "out": out, "round_dir": rdir, "study_dir": s.folder, "round": k, "n": want},
                          {"study_cli": L.study_cli()}, "next.external.command")
    log = os.path.join(rdir, f"optimizer{tag}.log")
    code = L._run_command(args, rdir, log)
    if code != 0 or not os.path.isfile(out):
        raise L.LauncherError(f"Your optimizer " + (f"exited with {code}" if code else f"wrote no {out}")
                              + f" - its output is in {log}:\n{L._tail(log)}")
    try:
        with open(out, encoding="utf-8-sig") as f:
            text = f.read()
        if text.lstrip().startswith(("[", "{")):
            d = json.loads(text)
            df = pd.DataFrame(d["sets"] if isinstance(d, dict) else d)
        else:
            import io
            df = pd.read_csv(io.StringIO(text))
    except (ValueError, KeyError) as e:
        raise L.LauncherError(f"Your optimizer's {out} could not be read ({e}): write a CSV with a column per parameter "
                              f"({', '.join(names)}), or JSON - a list of sets.") from None
    lack = [n for n in names if n not in df.columns]
    if lack:
        raise L.LauncherError(f"Your optimizer's sets have no {', '.join(lack)}: a column (or key) per parameter, "
                              f"{', '.join(names)}.")
    pool = run_pool.of_study(s)
    df = df[names]
    if ex.get("snap", True) is not False:
        df = snap(pool, df)
    df = df.drop_duplicates()
    df = df[pool.holds(df) & pool._fresh(df)].reset_index(drop=True)
    if _ASK.get() == "ask":
        atomic_write(kept, json.dumps({"key": key, "sets": [[round_edit.plain(v) for v in x] for x in df.itertuples(index=False)]}))
    return df, record


GOAL_MORE = " ## "            # after it: how the sets are judged (MS-1); a goal recorded before has none


def goal_of(s: studies.Study) -> str:
    """The goal a round was judged by, as one string (each table's objective and limits): a best found under another
    goal is not compared with it (the owner, 2026-12-14: the goal changed between rounds). MS-1: after GOAL_MORE, how a
    set is judged - over its scenarios (aggregate), the scenario values left out, a weighted goal's outputs and shares,
    Monte Carlo's statistic and chance, how the tables combine. Compare two with `goal_same`, never with ==."""
    base = "; ".join(f"{t.id}: {t.objective.sense} {t.objective.expr.replace(' ', '')} | {', '.join(c.replace(' ', '') for c in t.constraints)}"
                     for t in s.tables)
    more = []
    for t in s.tables:
        drop = {str(c): sorted(map(str, v)) for c, v in sorted(t.drop.items(), key=lambda x: str(x[0])) if v}
        ts = goals.terms(t.objective)
        more.append(f"{t.id}: over={t.aggregate or 'worst'}"
                    + (f" without={json.dumps(drop, sort_keys=True)}" if drop else "")
                    + (f" weights={json.dumps([list(x) for x in goals.same(t.objective)])}" if ts else ""))
    from svcore import montecarlo
    mc = montecarlo.settings(s)
    if mc is not None:
        more.append(f"mc={mc.statistic}@{mc.chance:g}")
    if goals.front_of(s):
        more.append("combine=front")
    if len(s.tables) > 1:
        w = {k: v for k, v in sorted(s.combine.weights.items()) if v != 1}
        more.append(f"combine={sweeps_common.combine_mode(s)}" + (f" {json.dumps(w)}" if w else ""))
    return base + GOAL_MORE + "; ".join(more)


def _own_names(goal: str, s: Optional[studies.Study]) -> str:
    """A goal string with each renamed column under the table's own name (`rename`: own -> the study's name): a column
    renamed in the middle of a study (energy -> E, MS-1) is the same goal."""
    if s is None:
        return goal
    import re

    from svcore.formula import ref
    for t in s.tables:
        for own, name in t.rename.items():
            if name and name != own:
                # (the names as an expression has them, and the goal string without its spaces)
                a, b = (ref(x).replace(" ", "") for x in (name, own))
                goal = goal.replace(a, b) if a != name else re.sub(rf"(?<![\w.]){re.escape(a)}(?![\w.])", lambda _m, o=b: o, goal)   # type: ignore[misc]
    return goal


def _goal_at(p: Dict[str, Any]) -> Optional[str]:
    """A round's goal as it is compared: by the files' own names - a column renamed since, and the rename undone, is the same goal."""
    return p.get("goal_own") or p.get("goal")


def _by_shares(base: str, more: str) -> str:
    """The first part of a goal, a weighted table's expression left out: it is made of the results' shares (in the second part) and their scales, and is written
    a little differently by whoever made it last."""
    for tid in re.findall(r"(?:^|; )([^:;]+): over=[^;]*? weights=", more):
        base = re.sub(rf"(?:(?<=; )|^){re.escape(tid)}: \w+ [^|]*\|", f"{tid}: |", base)
    return base


def goal_same(a: Optional[str], b: Optional[str], s: Optional[studies.Study] = None) -> bool:
    """Two recorded goals are one goal. A point written before goals were kept has none: the same. One written before
    MS-1 says only the objective and the limits (no GOAL_MORE part): compared by those - it is not "another goal"
    because the string grew."""
    if a is None or b is None or a == b:
        return True
    a, b = _own_names(a, s), _own_names(b, s)
    (a0, am, a1), (b0, bm, b1) = a.partition(GOAL_MORE), b.partition(GOAL_MORE)
    return (a0 == b0 or bool(am and bm) and _by_shares(a0, a1) == _by_shares(b0, b1)) and (not am or not bm or a1 == b1)


def goal_words(goal: Optional[str], s: Optional[studies.Study] = None) -> str:
    """A recorded goal for a reader: the objective and the limits (`min energy | overshoot<4`), the table's id only
    when the study has several."""
    import re
    base = re.sub(r'\bcol\("((?:[^"\\]|\\.)*)"\)', r"\1", (goal or "").partition(GOAL_MORE)[0])       # (a name as a person reads it)
    if s is not None and len(s.tables) == 1 and base.startswith(f"{s.tables[0].id}: "):
        base = base[len(s.tables[0].id) + 2:]
    return base.strip().rstrip("|").strip()


def goal_parts(goal: Optional[str], table: str) -> Optional[Dict[str, Any]]:
    """A recorded goal of one table, for the page's words: {sense, expr, limits, over (how a set is judged; None: not recorded)}."""
    base, _, more = (goal or "").partition(GOAL_MORE)
    mine = next((x.partition(": ")[2] for x in base.split("; ") if x.startswith(f"{table}: ")), None)
    if mine is None:
        return None
    aim, _, limits = mine.partition("|")
    sense, _, expr = aim.strip().partition(" ")
    over = next((x.partition(": over=")[2].split(" ")[0] for x in more.split("; ") if x.startswith(f"{table}: over=")), None)
    return {"sense": sense, "expr": expr.strip(), "limits": [x.strip() for x in limits.split(", ") if x.strip()], "over": over}


def no_goal(goal: Optional[str]) -> bool:
    """A recorded goal of a study that aimed at nothing yet: no output, no limit (J20: the first goal is set, not changed)."""
    if goal is None:
        return False
    import re
    base = goal.partition(GOAL_MORE)[0]
    return all(re.fullmatch(r"\s*(?:[^:|]*:)?\s*(?:min|max)\s*\|?\s*", x) for x in base.split(";"))


def goal_since(s: studies.Study, pts: Sequence[Dict[str, Any]]) -> Tuple[Optional[int], Optional[str]]:
    """(the round after which the goal of now came, the goal before it in words); (None, None): the goal is the one it always
    was, or the first there is."""
    now = goal_of(s)
    same = [goal_same(_goal_at(p), now, s) for p in pts]
    first = next((i for i in range(len(pts)) if all(same[i:])), len(pts))
    if not first or no_goal(pts[first - 1].get("goal")):
        return None, None
    return pts[first - 1]["round"], goal_words(pts[first - 1].get("goal"), s)


def keep_target(s: studies.Study) -> studies.Study:
    """MS-1: the stop rule *The goal reaches* belongs to the goal it was typed for: `next.stop.target_goal`, written
    once - at the first round after the number was typed (the page drops it when the number changes). A number typed
    for `min energy` must not stop a loop that now maximises phase_margin."""
    rules = next_settings(s)["stop"]
    if not s.path or rules is None or not _is_number(rules.get("target")) or rules.get("target_goal"):
        return s
    s = studies.load(s.path)
    s.next.extra["stop"] = {**s.next.extra["stop"], "target_goal": goal_of(s)}
    studies.save(s)
    return s


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def target_of(s: studies.Study) -> Tuple[Optional[float], Optional[str]]:
    """(the target that applies to the goal of now, the goal an ignored target was typed for - in words)."""
    rules = next_settings(s)["stop"] or {}
    tgt = rules.get("target")
    if not isinstance(tgt, (int, float)) or isinstance(tgt, bool):
        return None, None
    was = rules.get("target_goal")
    if isinstance(was, str) and was and not no_goal(was) and not goal_same(was, goal_of(s), s):
        return None, goal_words(was, s)
    return float(tgt), None


def _seen_by_search(s: studies.Study, rk: Dict[str, Any]) -> Optional[next_sets.Known]:
    """The ranking's rows that lie in the ranges and conditions typed now; None: the app does not search this study (a design's branches,
    no ranges)."""
    if branches.tree(s) is not None or not s.search.params:
        return None
    try:
        return next_sets.known_of(s, start_names(s), ranking=rk)
    except (sweeps_common.StudyError, ValueError, KeyError):
        return None


def measure(s: studies.Study) -> Dict[str, Any]:
    """After a round: runs done so far and the best value found (no reference: the loop's own view)."""
    done = sum(1 for r in s.history for p in r.proposals if p.state == "done")
    try:
        rk = sweeps_common.rank(s, detail=True)
    except sweeps_common.StudyError:
        rk = {"rows": []}
    best = within = next((x for x in rk["rows"] if x["feasible"]), None)
    kn = _seen_by_search(s, rk) if best is not None else None
    if kn is not None:                               # one run before a range or a condition was changed is a fact, not what the search is after now
        within = next((x for x in kn.rows if x["feasible"]), None)
    out = {"round": s.history[-1].round if s.history else 0, "runs": done,
           "best": None if best is None else float(best["score"]), "values": None if best is None else best["values"],
           "gap_pct": None, "at": outside.now(), "goal": goal_of(s), "goal_own": _own_names(goal_of(s), s), **reach.point(rk, s)}
    if kn is not None and np.isfinite(kn.runs.goal).any():
        out["spread"] = float(how_far.spread(kn.runs.goal))
        if rk.get("monteCarlo") is None and (by := steer.jumps(kn.runs, steer.units(kn.space, np.asarray(kn.space.words, bool), kn.runs.x), kn.space.words)) is not None:
            out["jumps"] = round(by, 3)                 # (said with *converged*: the best may be a lucky run)
    if kn is not None and (along := kn.front()) is not None:
        out["front"] = along                         # several goals: converged is a front that does not grow (still)
    if within is not best:                           # the best lies outside the ranges typed now: the best of those inside, by which the search goes on
        out["within"] = None if within is None else {"values": within["values"], "best": None if within["score"] is None else float(within["score"])}
    if s.history and s.history[-1].extra.get("check"):
        out["check"] = True
    if s.history and s.history[-1].extra.get("strategy") == steady.KEY:
        out["steady"] = True                         # (a round beside the search: convergence skips it)
        a = steady.answer(s, rk)
        if a is not None and not a["steady"]:
            out["instead"] = steady.instead(s, next_sets.known_of(s, start_names(s)))
    if rk.get("monteCarlo") is not None:
        # MC: a round of more samples only is not a round the best "stayed" (convergence skips it); while the leaders
        # can still be told apart by more samples the loop has not converged
        if s.history and s.history[-1].extra.get("strategy") == "samples":
            out["samples"] = True
        out["mc_open"] = wants_samples(s, rk)
        cmp = rk["monteCarlo"].get("compare")
        out["mc_verdict"] = cmp.get("verdict") if cmp else None
    if branches.tree(s) is not None:                 # SX3: each branch's best (the rule that stops a branch reads it)
        from svcore.sweep.options import path_label
        per: Dict[str, Any] = {}
        for path in branches.all_branches(s):
            try:
                rows = sweeps_common.rank(branches.view(s, path))["rows"]
            except sweeps_common.StudyError:
                rows = []
            b = next((x for x in rows if x["feasible"]), None)
            per[path_label(path)] = None if b is None or b["score"] is None else float(b["score"])
        out["branches"] = per
    return out


def run_round(s: studies.Study, on_poll=None, measure_fn: Optional[Measure] = None, clean: Optional[bool] = None,
              strategy: Optional[str] = None, manual: Optional[Dict[str, Any]] = None, shown: Optional[str] = None) -> Dict[str, Any]:
    with runner(s), to_send():
        return _run_round(s, on_poll, measure_fn, clean, strategy, manual, shown)


@contextmanager
def to_send() -> Iterator[None]:
    """What is proposed inside is run at once."""
    token = studies.TO_SEND.set(True)
    try:
        yield
    finally:
        studies.TO_SEND.reset(token)


def _run_round(s: studies.Study, on_poll: Any, measure_fn: Optional[Measure], clean: Optional[bool],
               strategy: Optional[str], manual: Optional[Dict[str, Any]], shown: Optional[str]) -> Dict[str, Any]:
    """Propose, hand the runs over (the launcher block: a local pool or your launcher), wait for their results
    in the folder, collect them; record the progress point. clean: empty the results folder first (EV3; None: as the
    study says). RN-2: the user's changes to this round's runs (`next.edited_runs`) are sent as they are and then
    dropped; shown: the proposal the page showed - another one now is not sent in its place."""
    s = _settle_rounds(s) if s.path and s.history else s           # U1: a round left by a program that is gone, first
    s = before_round(s, sets_given=bool(manual and manual.get("sets")), runs=measure_fn is None)
    s = keep_target(keep_scales(s))                # an output weighted since the last round; the target's goal
    if s.path and _ran_outside(s):                   # its results are read, and the next round goes on from them: never run again over them
        L.status(s, s.history[-1].round)
        s = studies.load(s.path)
        if all(p["round"] != s.history[-1].round for p in points(s)):
            append_point(s, (measure_fn or measure)(s))
    s, by_hand = (s, None) if manual or strategy else _edited_round(s, shown)
    if by_hand is not None:
        return _send(s, by_hand, on_poll, measure_fn, clean)
    anew = not manual and outdated(s)              # (a new round then, as `upcoming` shows it: never the round before it again, which brought nothing back either)
    if anew:
        s = forget_last(s)                         # its number again, its runs made of the columns of now
    resend = resend_stopped(s) if not anew and (not manual or manual.get("adaptive")) else None
    again = nothing_back(s) and not manual and not anew and resend is None
    if resend is not None:
        p = resend
    elif again:
        # a round that brought nothing back (every run failed - the program fixed since) is sent again, not followed
        # by a new round chosen from nothing (the student's review: a failed round 1 was a dead end)
        last = s.history[-1]
        for q in last.proposals:
            q.state = "pending"
        studies.forget_choices(s, last.round, said=False)     # sent anew: what was chosen about it was about the old results (its note and stars: about its runs)
        studies.save(s)
        p = {"round": last.round, "candidates": len({tuple(sorted(q.values.items(), key=str)) for q in last.proposals}),
             "runs": len(last.proposals), "exhausted": False, "again": True}
    elif manual and manual.get("adaptive"):
        p = propose_next(s, strategy)
    else:
        p = propose(s, strategy, manual)
    return _send(s, p, on_poll, measure_fn, clean, rerun=resend is not None and resend["again"])     # a resend keeps the round's results (never emptied)


def _edited_round(s: studies.Study, shown: Optional[str]) -> Tuple[studies.Study, Optional[Dict[str, Any]]]:
    """RN-2: the round as the user changed it, written into the study; None when nothing was changed (the round is then
    proposed as always). A round that failed whole and was changed takes the failed one's place."""
    if not shown and round_edit.block(s) is None:
        return s, None
    try:
        up = upcoming(s)
    except NotAsked:
        return s, None
    _as_shown(up, shown, "started")
    rs = edited(s, up)
    if rs is None:
        return s, None
    round_edit.refuse(rs)
    n = round_edit.counts(rs)
    extra = {**up.extra, **({"edited": n} if any(n.values()) else {})}
    if up.kind == "again" or outdated(s):
        s = forget_last(s)
    return s, _add_round(s, up.round, rs, extra)


def try_once_more(s: studies.Study, st: Dict[str, Any], timeout: Optional[float], on_poll: Any = None) -> Optional[Tuple[int, Dict[str, Any]]]:
    """V6: in a loop nobody watches the failed runs are sent once more when the round has ended, never twice - a licence that
    was taken, a disk that was busy. (code, status) after it; None: there was nothing to try."""
    if not whole.once_more(s, st):
        return None
    studies.save(s)
    L.rerun_failed(s, s.history[-1].round)
    return pace.wait(studies.load(s.path), timeout=timeout, poll=0.2, on_poll=on_poll)


_UNWATCHED: ContextVar[bool] = ContextVar("unwatched", default=False)       # Run until a stop condition


def _send(s: studies.Study, p: Dict[str, Any], on_poll: Any, measure_fn: Optional[Measure], clean: Optional[bool],
          rerun: bool = False) -> Dict[str, Any]:
    """The round just written into the study: started, waited for, read, its progress point added."""
    if p["exhausted"]:
        return {**p, "code": 3}
    unwatched = _UNWATCHED.get()
    s = studies.load(s.path)
    study_lock.say_round(s.path, s.history[-1].round)
    if _key(s) in _ENTRY:
        _ENTRY[_key(s)]["round"] = s.history[-1].round
    mine = s.next.extra.pop(round_edit.KEY, None) is not None    # the changes were this round's only
    mine |= s.next.extra.pop(typed_values.DECLINED, None) is not None
    mine |= isinstance(s.next.extra.get(whole.KEY), dict) and s.next.extra.pop(whole.KEY) is not None
    mine |= around.done(s)
    mine |= typed_left.done(s)
    if typed_values.keep(s) or mine:
        studies.save(s)
    _start(s, clean, rerun)
    if _key(s) in _ENTRY:                          # at once: the other studies count its runs
        _list(_key(s), os.path.abspath(L.round_dir(s, s.history[-1])))
    if _key(s) in _STOP_NEXT:
        _STOP_NEXT.discard(_key(s))
        L.stop_now(s)
    # C3: the round's own time limit (status.timeout_s; Run settings warns when a wrapper or a farm has none) - without
    # one the round still ends: its wrapper ends (C1), the farm's queue check (C4), Stop now, a failed merge (C7)
    code, st = pace.wait(s, timeout=L.round_timeout(s), poll=0.2, on_poll=on_poll)
    s = studies.load(s.path)
    if unwatched and not _STOP.get(_key(s)) and (more := try_once_more(s, st, L.round_timeout(s), on_poll)) is not None:
        code, st = more
        s = studies.load(s.path)
    said = (st.get("report") or {}).get("merge_error")
    if said and not _STOP.get(_key(s)):
        # C7: the merge program failed - every later round would too; the loop stops and says why
        raise L.LauncherError(f"Round {st['round']}: {said}")
    L.refuse_unmatched(st)                         # B7: it came back, and not one row could be trusted to its run
    if (L._read_record(L.round_dir(s, s.history[-1])).get("halted")) == "disk_full":
        if st["counts"]["done"]:
            append_point(s, (measure_fn or measure)(s))
        raise L.LauncherError(night.disk_full(s.folder))
    if not st["counts"]["done"] and not _STOP.get(_key(s)):        # stopped by hand: no error, the round says it
        rdir = L.round_dir(s, s.history[-1])
        rep = st.get("report") or {}
        # EV4: the round's report, and the end of the first run's own log (else the round's submit.log)
        logs = [os.path.join(s.folder, x["log"]) for x in st["runs"] if x.get("log")]
        log = logs[0] if logs else os.path.join(rdir, "submit.log")
        tail = L._tail(log)
        said = (f"sent {rep.get('sent', 0)}, failed {len(rep.get('failed', []))}, missing {rep.get('missing', 0)}"
                + (f", rows of no run {rep['unmatched']}" if rep.get("unmatched") else ""))
        raise L.LauncherError(f"No run of round {st['round']} gave a result in the results folder ({reads(s)}) - {said}. "
                              f"The output ({log}) ends with:\n{tail or '(nothing)'}")
    s = keep_scales(s)
    point = (measure_fn or measure)(s)
    append_point(s, point)
    return {**p, "code": code, "status": st, "point": point}


def _start(s: studies.Study, clean: Optional[bool], rerun: bool) -> None:
    """The round handed over. One that could not be started (a folder that is gone, a value that cannot be written) keeps the reason:
    nobody closed the app on it (B4)."""
    last = s.history[-1]
    last.extra.pop("not_started", None)
    try:
        L.submit(s, last.round, clean=clean, rerun=rerun)
    except (L.LauncherError, OSError, ValueError) as e:
        if not L._read_record(L.round_dir(s, last)):
            now = studies.load(s.path)
            now.history[-1].extra["not_started"] = str(e)
            studies.save(now)
        raise


def keep_scales(s: studies.Study) -> studies.Study:
    """SM-E17: the weighted outputs' scales measured on the runs there are, once, and kept in the study file - the score
    of a set must not move from round to round. The study as it was when there is nothing to measure."""
    if not s.path or all(all(goals.scale_of(x) for x in goals.terms(t.objective)) for t in s.tables):
        return s
    try:
        found = sweeps_common.scales(s)
    except sweeps_common.StudyError:
        return s
    s = studies.load(s.path)
    for t in s.tables:
        if t.id in found:
            t.objective = found[t.id]
    studies.save(s)
    return s


def samples_due(s: studies.Study, pts: Optional[List[Dict[str, Any]]] = None) -> bool:
    """MC adaptive: the next round gives the leaders more samples - as the last round's point says when it is that
    round's point, else judged now (a round run without its point: stopped, then merged by hand)."""
    pts = counted_points(s) if pts is None else pts
    last = s.history[-1].round if s.history else 0
    if pts and pts[-1].get("round") == last:
        return bool(pts[-1].get("mc_open"))
    return wants_samples(s)


def propose_next(s: studies.Study, strategy: Optional[str] = None) -> Dict[str, Any]:
    """The loop's next round: more samples for the leaders while they are not told apart (MC adaptive), else - and when
    no set can get more (each has `up_to`) - the round the study's strategy chooses. Never a silent end because the
    samples are used up."""
    if samples_due(s):
        p = propose(s, None, {"samples": True})
        if not p["exhausted"] and p["runs"]:
            return p
        s = studies.load(s.path) if s.path else s
    return propose(s, strategy)


def resend_stopped(s: studies.Study) -> Optional[Dict[str, Any]]:
    """B2: the last round ended by Stop now with runs that did not run to their end (stopped, or no result): continuing
    sends those runs again in the same round (its other results kept - as *Re-run failed*), not a new round over them.
    None when there is nothing to send again. The proposal's shape (`again`)."""
    left = _left_of_stopped(s)
    if not left:
        return None
    s2 = studies.load(s.path)
    for q in s2.history[-1].proposals:
        if q.run_id in left:
            q.state = "pending"
    studies.save(s2)
    last = s.history[-1]
    return {"round": last.round, "candidates": len({tuple(sorted(q.values.items(), key=str)) for q in last.proposals
                                                    if q.run_id in left}),
            "runs": len(left), "exhausted": False, "resent": sorted(left),
            "again": bool(L._read_record(L.round_dir(s, last)))}         # False: none of it ever ran - sent as a new round is


def busy_elsewhere(s: studies.Study) -> bool:
    """Another program runs the study: its round may have no record yet."""
    return bool(s.path) and study_lock.runner(s.path) is not None


def _left_of_stopped(s: studies.Study) -> Optional[set]:
    """The runs Stop now left without a result in the last round (their ids)."""
    if not s.history or not s.path:
        return None
    last = s.history[-1]
    try:
        rdir = L.round_dir(s, last)
        if L.running(s, last.round):
            return None
        rec = L._read_record(rdir)
        if not rec and last.extra.get("sent") and not busy_elsewhere(s) and all(q.state in ("pending", "submitted") for q in last.proposals):
            return {q.run_id for q in last.proposals} or None        # cut off before its first run started
        ended = (rec.get("ended") or {}).get("reason")
        if ended != "stopped":
            return None
        st = L.status(s, last.round, collect=False, save=False)
    except L.LauncherError:
        return None
    left = {x["run_id"] for x in st["runs"] if x["state"] == "missing"}
    return left or None


def clean_preview(s: studies.Study) -> Dict[str, Any]:
    """What emptying before the round the loop sends next would delete (launcher.clean_preview) - of the round it really
    sends: the last one again when nothing of it came back; nothing when a stopped round goes on (its results stay)."""
    if s.history and not nothing_back(s):
        try:
            if (L._read_record(L.round_dir(s, s.history[-1])).get("ended") or {}).get("reason") == "stopped":
                st = L.status(s, s.history[-1].round, collect=False, save=False)
                if any(x["state"] == "missing" for x in st["runs"]):
                    return {"round": s.history[-1].round, "clean": L.results_settings(s)["clean"],
                            "pattern": L.results_settings(s)["pattern"], "dirs": [], "files": 0}
        except L.LauncherError:
            pass
    k = 1 if not s.history else s.history[-1].round + (0 if nothing_back(s) else 1)
    return L.clean_preview(s, k)


def choose_unmatched(s: studies.Study, k: int, choice: Optional[str]) -> Dict[str, Any]:
    """B7: *Count by number* / *Leave out* (launcher.choose_unmatched). Counted, the round gets the progress point it could
    not have when it came back - the best is said again; and the error it ended with is answered. The round's status."""
    st = L.choose_unmatched(s, k, choice)
    ERRORS.pop(_key(s), None)
    s = studies.load(s.path)
    if choice == "by_number" and k == s.history[-1].round and all(p["round"] != k for p in points(s)):
        append_point(s, measure(s))
    return st


def nothing_back(s: studies.Study) -> bool:
    """The last round was sent and no run of it gave a result (its runs failed, or never came back) - or all there is was only written."""
    if not s.history or not s.history[-1].proposals:
        return False
    if s.history[-1].round in L.round_choice(s, "left_out"):
        return False                                 # B7: the user left it out - the next round is a new one
    states = {q.state for q in s.history[-1].proposals}
    if states == {"pending"} and all(L.only_written(s, r) for r in s.history):
        return not _ran_outside(s)                   # nothing ran yet, and a round is written: it is the one to run, there is no best to go near
    return "done" not in states and bool(states & {"failed", "submitted", "missing"})


def _ran_outside(s: studies.Study) -> bool:
    """The last round was only written here, and its results are there: a program of the user's own started its runs. Only looked at."""
    if not s.history or not L.only_written(s, s.history[-1]):
        return False
    return bool((L.written_now(s) or {}).get("there"))


def outdated(s: studies.Study) -> bool:
    """The last round gave no result, and the study's inputs are not the ones its runs were made of (the owner,
    2026-12-23: a failed round 1, then other columns - pressing Run sent the old columns again). Such a round is made
    again from the study of now; so is one whose parameters have other values typed now than when it was sent (D1: a
    changed value always reaches the next run). A round of before (nothing kept of what was typed): the names only."""
    if not nothing_back(s) or L.running(s):          # (not `busy`: the loop's own thread asks before it sends)
        return False
    from svcore import montecarlo
    mc = montecarlo.settings(s)
    names = set(start_names(s))
    if not names:
        return False
    for t in s.tables:
        had = {t.rename.get(c, c) for p in s.history[-1].proposals if p.table == t.id for c in p.values}
        if not had:
            continue
        scen = {c for c, r in t.roles.items() if r in ("scenario", "local")} | set((s.start.scenarios if s.start else {}).get(t.id, {}))
        known = names | scen | ({mc.column} if mc is not None else set())
        if names - had or had - known:
            return True
    return typed_values.KEY in s.history[-1].extra and s.history[-1].extra.get("strategy") != "manual" and bool(typed_values.changed(s))


def _move_all(pairs: Sequence[Tuple[str, str]], what: str) -> None:
    """Folders and files moved aside, all or none (a file open in Excel holds its folder on Windows)."""
    done: List[Tuple[str, str]] = []
    for src, to in pairs:
        try:
            os.makedirs(os.path.dirname(to), exist_ok=True)
            if os.path.lexists(to):
                raise FileExistsError(17, "something of that name is kept there already")
            os.replace(src, to)
            done.append((src, to))
        except OSError as e:
            for a, b in reversed(done):
                os.replace(b, a)
            raise L.LauncherError(f"{what} could not move {src} ({e.strerror or e}): close the program that has a file of it "
                                  "open, then try again. Nothing was changed.") from None


def forget_last(s: studies.Study) -> studies.Study:
    """The last round taken out of the study, its folders moved aside (old_<date-time>, as Start over): nothing came
    back from it, and its number is used again."""
    last = s.history[-1]
    rdir = L.round_dir(s, last)
    name = L.old_name()
    pairs = L.set_aside(s, [last.round], name)
    if os.path.isdir(rdir):
        pairs = pairs + [(rdir, os.path.join(os.path.dirname(rdir), name, os.path.basename(rdir)))]
    _move_all(pairs, f"Making round {last.round} again")
    s.history.pop()
    studies.forget_choices(s, last.round)
    studies.save(s)
    return s


def reads(s: studies.Study) -> str:
    """Where the results are read from, as the study says it: EV3's folder and pattern, else the results glob."""
    R = L.results_settings(s)
    return f"{R['dir'].rstrip('/')}/{R['pattern']}" if R["dir"] else s.launcher.results.glob


# ------------------------------------------------------------------ the progress file

def progress_path(s: studies.Study) -> str:
    """`loop_progress.json` beside the study - unless it is another study's of the same folder (A5: a new study showed
    the rounds of the one before): then a file of its own, `loop_progress_<study>.json`."""
    first = os.path.join(s.folder, PROGRESS)
    if not s.path:
        return first
    stem = os.path.basename(s.path)
    stem = stem[:-len(studies.STUDY_SUFFIX)] if stem.endswith(studies.STUDY_SUFFIX) else stem
    own = os.path.join(s.folder, f"loop_progress_{stem}.json")
    if os.path.isfile(own):
        return own
    pts = _read_points(first)
    said = {p.get("study") for p in pts} - {None}
    if said:
        me = os.path.basename(s.path)
        # written by a study whose file is gone: this one renamed
        return first if me in said or not any(os.path.isfile(os.path.join(s.folder, str(x))) for x in said) else own
    # a file of before studies were named in it: the study knows its own by its rounds
    return first if not pts or {p.get("round") for p in pts} <= {r.round for r in s.history} else own


def progress_follows(s: studies.Study, was: str) -> None:
    """A study kept under another name (launcher.folders_follow) takes its points along: a file of its own name, and none of
    them left under the name the new study has."""
    names = [os.path.basename(p)[:-len(studies.STUDY_SUFFIX)] for p in (was, s.path)]
    own, first = (os.path.join(s.folder, f"loop_progress_{names[0]}.json"), os.path.join(s.folder, PROGRESS))
    at = own if os.path.isfile(own) else first
    pts = _read_points(at)
    mine = [p for p in pts if p.get("study") in (None, os.path.basename(was))]
    if not mine:
        return
    atomic_write(os.path.join(s.folder, f"loop_progress_{names[1]}.json"), json.dumps([{**p, "study": os.path.basename(s.path)} for p in mine], indent=1))
    rest = [p for p in pts if p not in mine]
    if rest:
        atomic_write(at, json.dumps(rest, indent=1))
    else:
        os.unlink(at)


def _read_points(path: str) -> List[Dict[str, Any]]:
    try:
        d = json.loads(read_text(path))
    except (OSError, ValueError):
        return []
    return [p for p in d if isinstance(p, dict)] if isinstance(d, list) else []


def points(s: studies.Study) -> List[Dict[str, Any]]:
    """The points as each round wrote them (append_point, mark). What is shown or decided by: counted_points."""
    return _read_points(progress_path(s))


_COUNTED: Dict[str, Tuple[Any, Dict[int, Tuple[Optional[float], Optional[Dict[str, Any]]]]]] = {}


def counted_points(s: studies.Study) -> List[Dict[str, Any]]:
    """A3: the points with the best after each round as the one ranking has it now - a round the user took out since
    (`not_counted`, `left_out`) gives no best, neither in its own point (`counted` false) nor in the later ones. A point
    of another goal stays as it was judged."""
    pts = points(s)
    out_ = studies.round_choice(s, "not_counted") | studies.round_choice(s, "left_out")
    skip = out_ & {p.get("round") for p in pts}
    if not skip:
        return pts
    now = goal_of(s)
    key = (sorted(out_), now, [_stamp(f) for t in s.tables for f in s.table_files(t)], studies.stamp(s.path) if s.path else len(pts))
    held = _COUNTED.get(_key(s))
    best = held[1] if held is not None and held[0] == key else {}
    _COUNTED[_key(s)] = (key, best)
    rounds = [r.round for r in s.history]
    res = []
    for p in pts:
        k = p["round"]
        if k >= min(skip) and goal_same(_goal_at(p), now, s):
            if k not in best:
                then = replace(s, extra={**s.extra, "not_counted": sorted(out_ | {x for x in rounds if x > k})})
                try:
                    top = next((x for x in sweeps_common._rank(then, None)["rows"] if x["feasible"]), None)
                except (sweeps_common.StudyError, OSError, ValueError):
                    top = None
                best[k] = (None, None) if top is None else (None if top["score"] is None else float(top["score"]), top["values"])
            p = {**p, "best": best[k][0], "values": best[k][1]}
        res.append({**p, "counted": False} if k in skip else p)
    return res


def _stamp(f: str) -> Any:
    try:
        st = os.stat(f)
        return [f, st.st_mtime_ns, st.st_size]
    except OSError:
        return [f]


def append_point(s: studies.Study, point: Dict[str, Any]) -> None:
    pts = [p for p in points(s) if p["round"] != point["round"]] + [{**point, **({"study": os.path.basename(s.path)} if s.path else {})}]
    pts.sort(key=lambda p: p["round"])
    atomic_write(progress_path(s), json.dumps(pts))      # whole: the page reads it while the loop writes


def mark(s: studies.Study, **flags: Any) -> None:
    pts = points(s)
    if pts:
        pts[-1].update(flags)
        atomic_write(progress_path(s), json.dumps(pts))


def same_goal(pts: List[Dict[str, Any]], s: Optional[studies.Study] = None) -> List[Dict[str, Any]]:
    """The last points judged by the last point's goal: a change of the goal starts the comparison again (points written
    before goals were kept have none - they count as the same goal; `goal_same`). s: the study, for a column renamed
    since."""
    if not pts:
        return pts
    g = _goal_at(pts[-1])
    i = len(pts)
    while i > 0 and goal_same(_goal_at(pts[i - 1]), g, s):
        i -= 1
    return pts[i:]


def judged_points(pts: List[Dict[str, Any]], s: Optional[studies.Study] = None) -> List[Dict[str, Any]]:
    """The points convergence reads: the last goal's (same_goal), without the rounds not counted (K8) and MC's of more samples only - and none
    while the leaders are still being told apart by more samples (mc_open)."""
    if pts and pts[-1].get("mc_open"):
        return []
    pts = same_goal(pts, s)
    # other limits, ranges or conditions than the last point's: what stayed the best among those says nothing of these
    now = pts[-1].get("asked") if pts else None
    since = max((i + 1 for i, p in enumerate(pts) if now and p.get("asked") and p["asked"] != now), default=0)
    # (where the best lies outside what is typed now, the search goes on from the best inside)
    pts = [{**p, **(p["within"] or {"values": None, "best": None})} if "within" in p else p for p in pts]
    return [p for p in pts[since:] if not p.get("samples") and not p.get("steady") and p.get("counted") is not False]


def converged(pts: List[Dict[str, Any]], s: Optional[studies.Study] = None) -> bool:
    """The best unchanged for two rounds after it was found (the proposer's own rule: no reference)."""
    pts = judged_points(pts, s)
    if len(pts) < 3:
        return False
    return pts[-3].get("values") is not None and still(pts, 2, s)


def still(pts: Sequence[Dict[str, Any]], n: int, s: Optional[studies.Study] = None) -> bool:
    """The last n rounds brought nothing better: the best is the same - of several goals that are not one score, their front did not grow
    (svcore/front.py; the one of it that has the star may well change)."""
    along = pts[-1].get("front")
    if along:
        return all(p["round"] > along["grew"] for p in pts[-n:])
    first, *more = (named_values(p.get("values"), s) for p in pts[-1 - n:])
    return all(x == first for x in more)


def named_values(values: Optional[Dict[str, Any]], s: Optional[studies.Study]) -> Optional[Dict[str, Any]]:
    """A point's best set under the study's names of now: a column renamed since (the table's `rename`, MS-1) is the
    same parameter - else the best "changed" at the rename."""
    if values is None or s is None:
        return values
    names = {own: name for t in s.tables for own, name in t.rename.items()}
    return {names.get(k, k): v for k, v in values.items()}


STOP_STATES = ("converged", "no_solution", "target", "max_rounds", "max_runs", "exhausted", "time", "stopped")


def stop_reason(s: studies.Study, pts: List[Dict[str, Any]], rounds: int, t0: float,
                plan: Optional[Tuple[str, int]] = None) -> Optional[str]:
    """EV5 `next.stop` - the first that holds: max_rounds (rounds this run of the loop), max_runs (runs done in all),
    converge_rounds / converge_pct (the best better by less than pct % over that many rounds; 0 %: unchanged),
    target (the goal's value reached with every condition held), hours. No `next.stop`: today's rule (the best
    unchanged for two rounds). With no end of the user's (rounds, runs, hours): no combination meets the limits and the
    nearest comes no nearer (`reach.stuck`) - no solution found, never "converged"."""
    rules = next_settings(s)["stop"]
    plan = plan or round_plan(s)
    if plan:                                  # SWP-5: a number of rounds or runs was said - a target and hours stop sooner
        rules = {k: v for k, v in (rules or {}).items() if k in ("target", "target_goal", "hours")}
        if plan[0] == "rounds" and rounds >= plan[1]:
            return "max_rounds"
    elif not any((rules or {}).get(x) for x in ("max_rounds", "max_runs", "hours")) and reach.stuck(judged_points(pts, s)):
        return "no_solution"
    if rules is None:
        return "converged" if converged(pts, s) else None
    num = lambda k: float(rules[k]) if isinstance(rules.get(k), (int, float)) and not isinstance(rules.get(k), bool) and rules[k] > 0 else None   # noqa: E731
    last = pts[-1] if pts else None
    mr, mx, hrs = num("max_rounds"), num("max_runs"), num("hours")
    if mr and rounds >= mr:
        return "max_rounds"
    if mx and last and last["runs"] >= mx:
        return "max_runs"
    tgt = target_of(s)[0]              # MS-1: None when it was typed for another goal (the page says so)
    if tgt is not None and last and last["best"] is not None and goal_same(_goal_at(last), goal_of(s), s):
        sense = s.tables[0].objective.sense if s.tables else "min"
        if (last["best"] <= tgt) if sense != "max" else (last["best"] >= tgt):
            return "target"
    n = int(num("converge_rounds") or 0)
    pts = judged_points(pts, s)
    if n and len(pts) > n:
        a, b = pts[-1 - n]["best"], pts[-1]["best"]
        pct = num("converge_pct") or 0.0
        if a is not None and b is not None:
            # (of how much the goal changes between the runs: a share of its value says nothing near 0, or at 101,325 Pa)
            gain = abs(b - a) / max(float(pts[-1].get("spread") or abs(a)), 1e-300) * 100.0
            if (gain <= pct) if pct and not pts[-1].get("front") else still(pts, n, s):
                return "converged"
    if hrs and outside.now() - t0 >= hrs * 3600:
        return "time"
    return None


def round_limit(s: studies.Study, max_rounds: Optional[int] = None) -> int:
    """The most rounds one press (or one `study loop`) makes: asked for, the study's own `next.stop.max_rounds` (or the demo's),
    and - when the study sets no number of rounds, runs or hours - MAX_ROUNDS_UNSAID."""
    rules = next_settings(s)["stop"] or {}
    said = {k for k in ("max_rounds", "max_runs", "hours") if isinstance(rules.get(k), (int, float)) and rules[k] > 0}
    if max_rounds:
        return max_rounds
    if plan := round_plan(s):
        return plan[1] if plan[0] == "rounds" else 100_000            # ("runs in all" ends by its runs)
    if "max_rounds" in said:
        return int(rules["max_rounds"])
    if said:
        return 1000
    return s.demo.max_rounds if s.demo and not rules else MAX_ROUNDS_UNSAID


def run_until(s: studies.Study, max_rounds: Optional[int] = None, on_round=None, measure_fn: Optional[Measure] = None,
              clean: Optional[bool] = None, strategy: Optional[str] = None) -> int:
    with runner(s):
        return _run_until(s, max_rounds, on_round, measure_fn, clean, strategy)


def _run_until(s: studies.Study, max_rounds: Optional[int], on_round: Any, measure_fn: Optional[Measure],
               clean: Optional[bool], strategy: Optional[str]) -> int:
    """Rounds until a stop condition (EV5's `next.stop`, else converged = the best unchanged for two rounds), nothing
    left to propose (3), stopped by hand or the round limit (0); runs that failed (4) or a round that timed out (5) are
    said, and the loop goes on. The last progress point says which condition stopped it (`stop`)."""
    rules = next_settings(s)["stop"]
    plan = round_plan(s)
    limit = round_limit(s, max_rounds)
    code = 0
    _STOP[_key(s)] = False
    start = s.history[-1].round if s.history else 0
    t0 = outside.now()
    # SM-E16: the question (`clean: ask`) is asked for the first round only. A later one finds files from before: with a
    # folder per round it stops and says so; one folder for every round keeps the answer (emptied before each round, as
    # `study loop --clean` does: its earlier rounds are collected already, and left there they came back as the next
    # round's rows - SM-E19)
    asked = L.results_settings(s)["dir"] and L.results_settings(s)["clean"] == "ask"
    elsewhere = False                                # the next round is the one before *converged* (check_due)
    while (s.history[-1].round if s.history else 0) - start < limit and not _STOP.get(_key(s)):
        if s.path and study_lock.stop_asked(s.path) in ("after", "now"):      # asked between two looks of `_hear_stop`
            _STOP[_key(s)] = True
            break
        pts = counted_points(s)
        # MC adaptive: while the leaders are not told apart, the next round gives them more samples
        # (RN-2: the first round of the press is the one the user changed by hand, when there is one)
        by_hand = (s.history[-1].round if s.history else 0) == start and round_edit.block(s) is not None
        manual = {"samples": True, "adaptive": True} if not by_hand and samples_due(s, pts) else {"elsewhere": True} if elsewhere else None
        if asked and (s.history[-1].round if s.history else 0) > start:
            if L.per_round(s) and clean is None and (pv := clean_preview(s))["files"]:
                raise L.LauncherError(f"Round {pv['round']} was not started: its results folder "
                                      f"{next(d['path'] for d in pv['dirs'] if d['files'])} holds {pv['files']} files from "
                                      f"before. Press Run round {pv['round']} to say whether to empty it, or empty it always "
                                      "(The results > Empty before a round).")
        most = combos_left(s, plan, start)
        if most == 0:                                # not one more whole combination fits in the runs that were said
            mark(s, stop="max_runs")
            return code
        token = _UNWATCHED.set(True)
        try:
            with at_most(most):
                out = run_round(s, measure_fn=measure_fn, clean=clean, strategy=strategy, manual=manual)
        finally:
            _UNWATCHED.reset(token)
        s = studies.load(s.path)
        if on_round:
            on_round(out)
        if out["code"] == 3 and elsewhere:           # nowhere else is left: the best stands
            mark(s, stop="converged")
            return 0
        if out["code"] == 3:
            mark(s, exhausted=True, stop="exhausted")
            return 3
        code = out["code"] if out["code"] in (4, 5) else code
        branches.apply_rule(s, counted_points(s), s.tables[0].objective.sense if s.tables else "min")     # SX3: drop a branch
        s = studies.load(s.path)
        why = stop_reason(s, counted_points(s), (s.history[-1].round if s.history else 0) - start, t0)
        elsewhere = why == "converged" and s.history[-1].round - start < limit and check_due(s, counted_points(s))
        if why and not elsewhere:
            if rules is not None or why == "no_solution" or plan:
                mark(s, stop=why)
            return 0
    capped = limit == MAX_ROUNDS_UNSAID and not max_rounds and (s.history[-1].round if s.history else 0) - start >= limit
    if (rules is not None or capped or plan) and points(s):
        mark(s, stop="stopped" if _STOP.get(_key(s)) else "max_rounds")
    return code


def waits(s: studies.Study) -> Optional[Dict[str, Any]]:
    """What a study that waits to begin waits for ({at} | {after, name}); None: it does not."""
    return (jobs.read(jobs.id_of(s.path)) or {}).get("begin") if study_lock.manager(s.path) else None


def start_background(s: studies.Study, action: str, max_rounds: Optional[int] = None, measure_fn: Optional[Measure] = None,
                     clean: Optional[bool] = None, strategy: Optional[str] = None, manual: Optional[Dict[str, Any]] = None,
                     shown: Optional[str] = None, begin: Optional[Dict[str, Any]] = None) -> None:
    """The panel's Next round / Run until converged, in a process of its own (`manage`); the panel polls progress(). begin: later (begin.py).
    In a thread of this process: a test's study on its own clock (SV_ROUNDS_IN_PROCESS), or a measure only this process has."""
    measure = "demo" if getattr(measure_fn, "__module__", "") == "svcore.demo" else None
    ask: Dict[str, Any] = {"action": action, "max_rounds": max_rounds, "clean": clean, "strategy": strategy, "manual": manual, "shown": shown}
    with _LOCK:
        if busy(s):
            raise _running_already(s)
        if not s.launcher.submit:
            raise L.LauncherError("The study has no launcher command yet: say how one run (or one round) is started "
                                  "- your program, or your launcher - in the panel's Runs section.")
        apart = _apart_or_refused(s, measure_fn)           # (a recording is this process's: the thread says it)
        if begin is not None:
            if remote.chosen(s):
                raise remote.NotStarted("no_later", name=remote.chosen(s))
            if not apart:
                raise L.LauncherError("Only a study that is saved in a file, and whose runs are programs, can begin later: run it now.")
            try:
                ask["begin"] = begins.asked(s.path, begin)
            except ValueError as e:
                raise L.LauncherError(str(e)) from None
            ask["shown"] = None                            # (by then the table shows something else: the round is chosen as it begins)
        ERRORS.pop(_key(s), None)
        _STOP_NEXT.discard(_key(s))
        there: Optional[Dict[str, Any]] = None
        if apart:
            _wait_free(s)                                  # (not while a round handed over by Send runs here)
            there = _claim_there(s)
            if there is None and _start_manager(s, {**ask, "measure": measure}):
                return
            if begin is not None:
                raise L.LauncherError("Nothing can be written in the study's folder, so it cannot wait there: save the study in another folder.")
        if there is None:
            _in_a_thread(s, ask, measure_fn)
            return
    _start_there(s, {**ask, "measure": measure}, there)


def _in_a_thread(s: studies.Study, ask: Dict[str, Any], measure_fn: Optional[Measure]) -> None:
    lock = runner(s)
    lock.__enter__()                             # here, not in the thread: the refusal is this call's answer

    def job() -> None:
        try:
            _job(s, measure_fn=measure_fn, **ask)
        finally:
            lock.__exit__(None, None, None)

    th = threading.Thread(target=job, daemon=True, name="sweep-loop")
    _RUN[_key(s)] = th
    th.start()


def _job(s: studies.Study, action: str, max_rounds: Optional[int], measure_fn: Optional[Measure], clean: Optional[bool],
         strategy: Optional[str], manual: Optional[Dict[str, Any]], shown: Optional[str]) -> None:
    st = s
    try:
        st = studies.load(s.path)
        if action == "next":
            _STOP[_key(st)] = False
            out = run_round(st, measure_fn=measure_fn, clean=clean, strategy=strategy, manual=manual, shown=shown)
            if out.get("code") == 3:
                mark(studies.load(s.path), exhausted=True)
        else:
            run_until(st, max_rounds, measure_fn=measure_fn, clean=clean, strategy=strategy)
    except Exception as e:      # noqa: BLE001 - shown in the panel, not lost in a thread
        ERRORS[_key(st)] = night.disk_said(e, st.folder)


def manage(path: str, token: str, measures: Dict[str, Measure], far: bool = False) -> int:
    """The manager process (`study _manage STUDY`): what the app asked, run as its own thread would have. measures: those
    the app may ask for by name (the demo's). far: the app is on another computer (remote.py) - the lock is taken here, not handed over."""
    manager.as_the_app()
    key = os.path.abspath(path)
    asked = manager.read_state(key) or {}
    ask = dict(asked.get("ask") or {})
    if not ask or asked.get("token") != token:          # (another one was started since: the study is that one's)
        return 2
    try:
        if far:
            if not remote.take(key, token):
                return remote.NO_LOCK
            if (manager.read_state(key) or {}).get("token") != token:      # (given up there while the lock was waited for: he was told it did not start)
                study_lock.release(study_lock.lock_file(key))
                return 2
        else:
            study_lock.take_over(key, token)
    except study_lock.StudyBusy:
        return 2
    said = _MANAGING[key] = {"token": token, "at": asked.get("at"), "pid": os.getpid(), "ended": False, **({"far": asked.get("far")} if far else {})}
    manager.tell(key, said)
    listed = _ENTRY[key] = manager.entry(key, who="app", action=ask.get("action") or ask.get("send"), **(remote.beside(key, token) if far else {}))
    if far:
        remote.live_on(key, token, listed)
    jobs.ME = listed["id"]
    measure_fn = measures.get(ask.pop("measure", None) or "")
    _RUN[key] = threading.current_thread()
    try:
        s = studies.load(key)
    except (OSError, ValueError) as e:
        return _unread(key, said, e)
    begin = ask.pop("begin", None)
    if begin:
        listed.update(name=s.name or os.path.basename(key).replace(studies.STUDY_SUFFIX, ""), begin=begin, left=0, demo=s.demo is not None)
        said["begin"] = True                           # (killed now, or moved: what it left says that nothing ran)
        manager.tell(key, said)                        # before the list shows it waiting: who sees that may end it at once
        jobs.write(listed)
        _BEGINS[key] = None
        with runner(s):                                # (it is the study's runner while it waits: a stop is heard, and nobody else runs it)
            came = _wait_to_begin(key, begin)
            if came == "gone":
                return _never_began(key)
            said.pop("begin")
            if study_lock.lost(key) is None:
                manager.tell(key, {**said, "ended": came == "back"})
            if came == "back":                         # taken back: nothing ran
                with _LIST_LOCK:
                    listed["ended_at"] = outside.now()
                    jobs.remove(listed["id"])
                return 0
            if (moved := _moved_meanwhile(key)) is not None:
                return _unread(key, said, moved)
            return _run_asked(key, ask, said, measure_fn)
    return _run_asked(key, ask, said, measure_fn)


def _moved_meanwhile(key: str) -> Optional[Exception]:
    """A study that waited on this computer, and says another one by now: neither starts it behind the user's back."""
    try:
        name = remote.chosen(studies.load(key))
        return remote.NotStarted("moved", name=name) if name else None
    except remote.NotStarted as e:
        return e
    except (OSError, ValueError):                      # (it cannot be read: said where it is)
        return None


def _unread(key: str, said: Dict[str, Any], e: Exception) -> int:
    """The study cannot be read: nothing was run."""
    with study_lock.running(key):
        manager.tell(key, {**said, "ended": True, "error": str(e)})
    _list_ended(key, ended_at=outside.now(), how="error", error=str(e), unseen=jobs.unseen())
    told.over(_ENTRY[key], None, None)
    return 1


def _never_began(key: str) -> int:
    """The study was moved or deleted while it waited: said, in the list and by the system, and nothing is written where it was."""
    e = _ENTRY[key]
    with _LIST_LOCK:
        e.update(ended_at=outside.now(), how="not_begun", gone=True, unseen=jobs.unseen(), told=False)
        if (jobs.read(e["id"]) or {}).get("pid") == e["pid"]:                     # (another study may have been started at its old place)
            jobs.write(e)
    told.over(e, None, None)
    return 1


def _wait_to_begin(key: str, begin: Dict[str, Any]) -> str:
    """Waits. "go": it is time (or *Start now*); "back": taken back, by its lock or by the list; "gone": the study is not there any more -
    its lock is somebody else's, or away for longer than a drive that comes back as the computer wakes."""
    came, away, job = None, None, _ENTRY[key]["id"]
    while True:
        begins_now = came is not None or _BEGINS[key] is not None or jobs.begin_said(job) is not None
        if not begins_now or away is not None:
            outside.sleep(begins.LOOK_S)
        lost = study_lock.lost(key)
        away = None if lost is None else outside.tick() if away is None else away
        given_up = lost == "other" or away is not None and outside.tick() - away > begins.GONE_S
        if not begins_now and not given_up:
            came = begins.come(begin) if lost is None else None
            continue
        with _LIST_LOCK:
            # (asked a last time: a *Cancel* of this moment is a cancel, not a round that is stopped)
            if _BEGINS[key] not in (None, "go_on") or jobs.begin_said(job) == "never" or study_lock.stop_asked(key) in ("after", "now"):
                _BEGINS.pop(key)
                return "back"
            lost = study_lock.lost(key)
            if lost is not None and given_up:
                _BEGINS.pop(key)
                return "gone"
            if lost is None and begins_now:
                _BEGINS.pop(key)
                e = _ENTRY[key]
                e.update(began=outside.now(), begin=None, **({"after": {"name": begin["name"], "how": came.get("how")}} if came and begin.get("after") else {}))
                jobs.write(e)
                return "go"
        # (its drive went away as its time came, or came back as it was given up: it waits on)


def _run_asked(key: str, ask: Dict[str, Any], said: Dict[str, Any], measure_fn: Optional[Measure]) -> int:
    """In the manager: the rounds, to their end, and how they ended said."""
    listed = _ENTRY[key]
    try:
        s = studies.load(key)
    except (OSError, ValueError) as e:                 # (deleted or renamed while it waited)
        return _unread(key, said, e)
    sending = "send" in ask
    typed, per = s.launcher.local_workers, s.launcher.extra.get("cores_per_run")
    listed.update(name=s.name or os.path.basename(key).replace(studies.STUDY_SUFFIX, ""), at_once=int(typed) if typed else None,
                  cores_per_run=per if isinstance(per, int) and not isinstance(per, bool) and per > 1 else 1,
                  limit=None if sending or ask.get("action") == "next" else _limit_said(s, ask.get("max_rounds")), left=L.workers(s) or 0,
                  here=L.workers(s) is not None, workers=L.workers(s), demo=s.demo is not None,
                  first_round=(s.history[-1].round if s.history else 0) + 1, had=sum(p.state == "done" for p in s.history[-1].proposals) if s.history else 0)
    jobs.write(listed)
    with runner(s):
        if sending:
            _job_send(s, ask, said)
        else:
            _job(s, measure_fn=measure_fn, **ask)
        how = "paused_alone" if key in _ALONE else None
        if how:
            ERRORS[key] = PAUSED_ALONE
        # said before the lock is let go: who finds no runner finds the last word
        manager.tell(key, {**said, "ended": True, "error": ERRORS.get(key), "slept": SLEPT.get(key), "late": L.LATE.get(key)})
        now = points(studies.load(key))
        if "refused" in said:                          # nothing was started: it is not something that ran
            with _LIST_LOCK:
                listed["ended_at"] = outside.now()
                jobs.remove(listed["id"])
            return 0
        by_user = bool(_STOP.get(key)) and not how
        _list_ended(key, ended_at=outside.now(), error=ERRORS.get(key), unseen=jobs.unseen(),
                    how=how or ("error" if ERRORS.get(key) else "stopped" if _STOP.get(key) else "sent" if sending and _still_out(key) else (now[-1].get("stop") if now else None) or "done"))
    _over(listed, by_user=by_user)
    return 0


def _over(e: Dict[str, Any], by_user: bool = False) -> None:
    """The study's rounds ended, as its line says: told, with the best they left."""
    s: Optional[studies.Study] = None
    last: Optional[Dict[str, Any]] = None
    try:
        s = studies.load(e["study"])
        last = next((dict(p, values=named_values(p.get("values"), s)) for p in points(s)[-1:]), None)
    except (OSError, ValueError):
        pass
    told.over(e, s, last, by_user)


jobs.FOUND_DEAD = _over


PAUSED_ALONE = ("The round paused after its first runs failed alike, nobody answered for an hour, and it was stopped. What came "
                "back is kept: mend the program, then press Run again.")


def _still_out(key: str) -> bool:
    """The last round was handed to somebody else's queue (a farm) and is not back."""
    s = studies.load(key)
    rec = L._read_record(L.round_dir(s, s.history[-1])) if s.history else {}
    return bool(rec.get("started") and not rec.get("ended"))


def _limit_said(s: studies.Study, max_rounds: Optional[int]) -> Dict[str, Any]:
    """When *until it converges* ends at the latest: {rounds} (and the study's {runs} / {hours})."""
    rules = next_settings(s)["stop"] or {}
    n, plan = round_limit(s, max_rounds), round_plan(s)
    said = {w: rules[k] for k, w in (("max_runs", "runs"), ("hours", "hours")) if rules.get(k) and not (plan and w == "runs")}
    most = {} if plan and plan[0] == "rounds" else {"most": True}       # (FIN-1 A2: not so many rounds, at most so many)
    return {**({"rounds": n, **most} if n < 1000 else {}), **({"runs": plan[1]} if plan and plan[0] == "runs" else {}), **said}


ERRORS: Dict[str, str] = {}
_NONE_BACK = re.compile(r"No run of round (\d+) gave a result")


def stop(s: studies.Study, now: bool = False) -> None:
    """Stop after the round that is running (its runs finish; nothing new is sent); now: its runs are ended too."""
    if stop_elsewhere(s, now) is None:               # another program's loop hears it through its lock
        _STOP[_key(s)] = True
        if not now:
            return
        k = _going_round(s)
        if k is None and busy(s):
            _STOP_NEXT.add(_key(s))
        else:
            L.stop_now(s, k)


def reset(s: studies.Study, path: Optional[str] = None) -> None:
    """Forget the loop's progress file (the rounds and their results stay where they are) and its last error. path:
    which file that is, found before the rounds it is known by were forgotten."""
    refuse_other(s)
    ERRORS.pop(_key(s), None)
    try:
        os.remove(path or progress_path(s))
    except OSError:
        pass


def start_over(s: studies.Study) -> Dict[str, Any]:
    """Round 1 again (the owner, 2026-12-14: "to run anew I had to delete the whole folder"): the rounds sent are
    forgotten (the study's history and the progress file), and their folders, with the whole tables made from them, are
    moved aside into `<rounds' folder>/old_<date-time>/` - kept, never deleted, and no longer read (the study reads
    `round_*`). SM-E16: a results folder of the round's own elsewhere (`stat/round_1`) is moved too, beside itself
    (`stat/old_<date-time>/round_1`). The study's settings (envelope, goal, how to run) stay as they are."""
    if busy(s) or L.running(s):
        raise L.LauncherError("A round is running: stop it (Stop now) and wait for it to end, then start over.")
    refuse_other(s)
    base = os.path.normpath(os.path.join(s.folder, os.path.dirname(s.next.folder.replace("\\", "/")) or "."))
    dirs = {L.round_dir(s, r) for r in s.history}
    pattern = os.path.basename(s.next.folder.replace("\\", "/")).replace("{{round}}", "*")
    if os.path.isdir(base) and "*" in pattern:                   # rounds on disk the history no longer names
        import fnmatch
        dirs |= {os.path.join(base, d) for d in os.listdir(base) if fnmatch.fnmatch(d, pattern) and os.path.isdir(os.path.join(base, d))}
    whole = [L.whole_path(s, t.id) for t in s.tables]
    moving = sorted(d for d in dirs if os.path.isdir(d)) + [f for f in whole if os.path.isfile(f)]
    name = L.old_name()
    old = os.path.join(base, name) if moving else ""
    apart = L.set_aside(s, [r.round for r in s.history], name) + L.shared_results(s, name)            # (the results where they are not in the rounds' own folders)
    pairs = apart + [(src, os.path.join(old, os.path.basename(src))) for src in moving]
    _move_all(pairs, "Start over")                   # a file open in Excel: all of it back, nothing forgotten
    progress = progress_path(s)
    s.history.clear()
    studies.forget_choices(s)
    s.next.extra.pop(round_edit.KEY, None)
    studies.save(s)
    reset(s, progress)
    _STOP.pop(_key(s), None)
    # where each thing went: the result files are where a person looks for them, not where the rounds are (L3)
    tops = {os.path.join(to[:to.rindex(os.sep + name + os.sep)], name) for _f, to in apart if os.sep + name + os.sep in to} - {old}
    files = sum(len(L._pattern_files(d, os.path.join("**", L.results_settings(s)["pattern"]))) for d in tops)
    return {"moved_to": old, "moved": len(pairs), "results": sorted(tops), "files": files}


# ------------------------------------------------------------------ what the panel shows

def so_far(s: studies.Study, now: Dict[str, Any], ranked: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """U5: the best while the round runs: {round, back, sent, best, held, of, at} - no star: some of it is still to come. None:
    nothing of this round is in the ranking yet."""
    on = ranked.get("computed_on") or {}
    if now["round"] not in (on.get("rounds") or []) or "counts" not in ranked:          # (no goal yet: nothing is ranked)
        return None
    top = next((x for x in ranked.get("rows") or [] if x["feasible"]), None)
    try:
        at = os.path.getmtime(os.path.join(L.round_dir(s, L.get_round(s, now["round"])), f"collected_{s.tables[0].id}.csv"))
    except OSError:
        return None
    return {"round": now["round"], "back": now["done"], "sent": now["sent"], "best": top and {"values": top["values"], "score": top["score"], "results": ranked.get("best_results")},
            "held": ranked["counts"]["feasible"], "of": ranked["counts"]["values"], "at": at}


def _now_or_none(s: studies.Study) -> Optional[Dict[str, Any]]:
    try:
        return pace.now_of(s)
    except (OSError, ValueError, KeyError, L.LauncherError):
        return None


def _other(s: studies.Study) -> Optional[Dict[str, Any]]:
    """E2: the command line (or another window) runs the study - never the app's own manager."""
    if not s.path or study_lock.manager(s.path):
        return None
    return study_lock.runner(s.path)


def live_counts(s: studies.Study, now: Optional[Dict[str, Any]] = None) -> Dict[str, int]:
    states = [p.state for r in s.history for p in r.proposals]
    other = _other(s)
    running_now = busy(s) or L.running(s) or other is not None
    live = {"done": states.count("done"), "running": states.count("submitted") + states.count("pending") if running_now else 0,       # (a stopped round's: they never ran)
            "failed": states.count("failed"), "waiting": 0}
    if now is not None:                              # U4: waiting is not running
        last = [p.state for r in s.history if r.round == now["round"] for p in r.proposals]
        return {"done": live["done"] - last.count("done") + now["done"], "running": now["running"], "waiting": now["waiting"],
                "failed": live["failed"] - last.count("failed") + now["failed"]}
    if running_now and s.history:
        try:
            st = L.status(s, collect=False, save=False)
            live = {"done": live["done"] - sum(1 for p in s.history[-1].proposals if p.state == "done") + st["counts"]["done"],
                    "running": st["counts"]["submitted"], "failed": live["failed"] + st["counts"]["failed"], "waiting": 0}
        except L.LauncherError:
            pass
    return live


def tried(s: studies.Study, ranked: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Every value of the shared parameters proposed so far, with its round and whether it holds everywhere. ranked: given
    the ranking it was read from."""
    feas: Dict[tuple, bool] = {}
    try:
        rk = _ranking(s)
        if ranked is not None:
            ranked.update(rk)
        for row in rk["rows"]:
            feas[tuple(sorted(row["values"].items()))] = row["feasible"]
    except sweeps_common.StudyError:
        if ranked is not None:                       # no goal yet: nothing to rank, and runs that did not come back all the same
            try:
                ranked.update(sweeps_common.computed_on(sweeps_common.load_tables(s)))
            except (sweeps_common.StudyError, OSError, ValueError):
                pass
    names = [p.name for p in s.shared]
    out, seen = [], set()
    for r in s.history:
        for p in r.proposals:
            t = next((x for x in s.tables if x.id == p.table), None)
            own = {c: o for o, c in (t.rename.items() if t else [])}
            fill = sweeps_common.table_fill(t) if t else {}          # MS-1: an input added since - its value then
            v = {n: p.values.get(own.get(n, n), fill.get(n)) for n in names}
            key = tuple(sorted(v.items()))
            if key in seen:
                continue
            seen.add(key)
            out.append({"values": v, "round": r.round, "feasible": bool(feas.get(key, False)), "state": p.state})
    return out


CHANGE_VALUES = 20                 # the values of a removed input listed (for the choice of the one to keep)


def changes(s: studies.Study) -> Dict[str, Any]:
    """MS-1: what changed in the columns since the earlier rounds, for Next runs to say (and to ask the one thing
    each needs) - never a silent mix:
    * added:   an input the study varies, or a scenario, that earlier rounds' runs were not given - {column, rounds, fill}: `fill`
               (tables[].fill) is the value those runs had; without it their sets are kept out of the best;
    * removed: an input earlier rounds varied that the study no longer names as one - {column, rounds, values, only}:
               runs that differ only in it now count as one set; `only` (tables[].only) keeps the runs of one value;
    * empty:   an output the goal or a limit reads that some rounds have no value for - {column, rounds, runs};
    * unsent:  inputs the command does not carry (launcher.unsent_inputs)."""
    out: Dict[str, Any] = {"added": [], "removed": [], "empty": [], "unsent": []}
    if not s.history or not any(q.state == "done" for r in s.history for q in r.proposals):
        if s.history:                                # no run gave a result: there is no earlier run to ask about
            try:
                out["unsent"] = L.unsent_inputs(s)
            except L.LauncherError:
                pass
        return out
    try:
        out["unsent"] = L.unsent_inputs(s)
    except L.LauncherError:
        pass
    try:
        tds = {td.spec.id: td for td in sweeps_common.load_tables(s)}
    except (sweeps_common.StudyError, OSError, ValueError):
        tds = {}
    names = start_names(s)
    numbers = set(L.index_columns(s))
    for t in s.tables:
        own = {c: o for o, c in t.rename.items()}
        common = dict(t.rename)
        fill, only = sweeps_common.table_fill(t), sweeps_common.table_only(t)
        mine = [(r.round, p) for r in s.history for p in r.proposals if p.table == t.id]
        inputs = list(dict.fromkeys([*names, *sweeps_common.scenario_names(s, t)]))
        late = set(sweeps_common.late_inputs(s, t, inputs))
        for n in inputs:
            lack = sorted({k for k, p in mine if own.get(n, n) not in p.values}) if n in late else []
            if lack and not any(x["column"] == n for x in out["added"]):
                out["added"].append({"column": n, "rounds": lack, "fill": fill.get(n)})
        td = tds.get(t.id)
        if td is None:
            continue
        seen: Dict[str, Dict[Any, None]] = {}
        where: Dict[str, set] = {}
        for k, p in mine:
            for c, v in p.values.items():
                c = common.get(c, c)
                seen.setdefault(c, {})[v] = None
                where.setdefault(c, set()).add(k)
        said = set(names) | sweeps_common.said_inputs(s, t)
        for c, vals in seen.items():
            if c in said or c.lower() in numbers or len(vals) < 2:
                continue
            if not any(x["column"] == c for x in out["removed"]):
                out["removed"].append({"column": c, "rounds": sorted(where[c]), "values": list(vals)[:CHANGE_VALUES],
                                       "only": only.get(c)})
        if "round" in td.df.columns:
            exprs = [t.objective.expr, *t.constraints]
            for c in dict.fromkeys(c for e in exprs if e for c in sweeps_common.columns_in(e, td.df)):
                if td.roles.get(c) in ("shared", "scenario", "local"):
                    continue
                blank = td.df[c].isna()
                if not blank.any():
                    continue
                per = blank.groupby(td.df["round"]).all()
                rounds = sorted(int(k) for k, v in per.items() if v and pd.notna(k))
                out["empty"].append({"column": c, "rounds": rounds, "runs": int(blank.sum())})
    return out


TABLE_TEXTS = {
    "table_added": "The table gets a column {column}; {rounds} have {value}.",
    "table_added_empty": "The table gets a column {column}; {rounds} have it empty until you say what it was.",
    "table_removed": "The column {column} stays in the table with what {rounds} ran; from round {next} it has what the program reports.",
    "table_renamed": "The column {was} is called {column} in the table, in every round.",
    "table_output": "The table gets a result {column}; in {rounds} it is there if the files have it.",
}


def table_changes(s: studies.Study) -> List[Dict[str, Any]]:
    """K4: what the columns changed since the last round do to the final table, before the next one is sent:
    [{code, args, text}] (TABLE_TEXTS); `rounds` in the arguments is the list of their numbers. [] - nothing changes."""
    out: List[Dict[str, Any]] = []
    if not s.history or not any(p.state == "done" for r in s.history for p in r.proposals):
        return out
    last = s.history[-1]
    every = [r.round for r in s.history]

    def say(code: str, **args: Any) -> None:
        if not any(x["code"] == code and x["args"].get("column") == args.get("column") for x in out):
            shown = {**args, "rounds": _rounds_said(args.get("rounds") or [])}
            out.append({"code": code, "args": args, "text": TABLE_TEXTS[code].format(**shown)})
    record = L._read_record(L.round_dir(s, last)).get("columns") or {}
    for t in s.tables:
        plan = L.table_plan(s, t)
        own = {c: o for o, c in t.rename.items()}
        had = {c for p in last.proposals if p.table == t.id for c in p.values}
        if not had:
            continue
        given = {r.round: [p.values for p in r.proposals if p.table == t.id] for r in s.history}
        ever = {c for vs in given.values() for v in vs for c in v}
        for c in plan["inputs"]:
            o = own.get(c, c)
            if o not in had and (o in ever or c in plan["new"]):
                lack = [k for k, vs in given.items() if any(o not in v for v in vs)]
                v = plan["fill"].get(c)
                say("table_added_empty" if v is None else "table_added", column=c, rounds=lack, **({} if v is None else {"value": v}))
        for o in sorted(had):
            c = t.rename.get(o, o)
            if c not in plan["inputs"]:
                say("table_removed", column=c, rounds=[k for k, vs in given.items() if any(o in v for v in vs)], next=last.round + 1)
        was = record.get(t.id)                       # (a round of before this was kept: its names are not known)
        if was:
            for o in dict.fromkeys([*was["rename"], *t.rename]):
                a, b = was["rename"].get(o, o), t.rename.get(o, o)
                if a != b:
                    say("table_renamed", was=a, column=b)
            told = {own_ for c in was["outputs"] for own_ in [next((o for o, x in was["rename"].items() if x == c), c)]}
            for c in plan["outputs"]:
                if own.get(c, c) not in told:
                    say("table_output", column=c, rounds=every)
    return out


def _rounds_said(ks: Sequence[int]) -> str:
    """`round 1`, `rounds 1-3`, `rounds 1, 3-4`."""
    parts: List[List[int]] = []
    for k in sorted(ks):
        if parts and k == parts[-1][-1] + 1:
            parts[-1].append(k)
        else:
            parts.append([k])
    return ("round " if len(ks) == 1 else "rounds ") + ", ".join(str(p[0]) if len(p) == 1 else f"{p[0]}-{p[-1]}" for p in parts)


def _failed_round(s: studies.Study) -> Optional[Dict[str, Any]]:
    try:
        return whole.failures(s)
    except Exception:   # noqa: BLE001 - as _changes_or_none
        return None


def _table_changes_or_none(s: studies.Study) -> List[Dict[str, Any]]:
    try:
        return table_changes(s)
    except Exception:   # noqa: BLE001 - as _changes_or_none
        return []


def _changes_or_none(s: studies.Study) -> Optional[Dict[str, Any]]:
    try:
        return changes(s)
    except Exception:   # noqa: BLE001 - a note beside the round's button: never the reason the progress is not shown
        return None


def _offer(s: studies.Study, ranked: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """SWP-2: what can be checked of the best before it is chosen: {steady: runs of that round (0: its answer is there), change, still,
    elsewhere: runs of the round in other places}. None: there is no best, or the study's runs are not chosen this way."""
    if not s.history or branches.tree(s) is not None or not s.launcher.submit or not any(r["feasible"] for r in ranked.get("rows") or []) or not ranked.get("limits"):
        return None
    try:
        names = start_names(s)
        got = steady.look(s, next_sets.known_of(s, names, ranking=ranked))
    except (sweeps_common.StudyError, ValueError):
        return None
    per = got["per"]
    return {"steady": len(got["sets"]) * per, "change": got["change"], "still": got["still"], "why_not": got["error"], "elsewhere": max(1, int(s.next.batch)) * per}


def _steady_said(s: studies.Study, ranked: Dict[str, Any], pts: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    a = steady.answer(s, ranked)
    if a is None:
        return None
    return {**a, "instead": next((p.get("instead") for p in reversed(pts) if p.get("round") == a["round"]), None)}


def late_of(path: str) -> Dict[int, float]:
    """The rounds whose results are still looked for - asked BEFORE the study is read, for `progress`: what stops being looked for is in the
    study by then (another request may read the last results while this answer is made). A round being read is one of them until its point is
    there: a page told "all of it is back, no more to come" beside no round asks no further, and its Results never opened."""
    path = os.path.abspath(path)
    _hear_manager(path)
    return {**_READING.get(path, {}), **L.looking(studies.Study(path=path))}


def progress(s: studies.Study, late: Optional[Dict[int, float]] = None, saved: bool = False) -> Dict[str, Any]:
    """The /api/sweeps/loop/progress shape: the rounds so far, the runs now, the best, every value tried. saved: `s` is its file as it was read
    a moment ago - read again when nothing runs any more: the round may have ended in between, and the page asks no further."""
    mine = busy(s)                       # first: what a manager that is over left is taken before the answer is made
    if saved and not mine:
        s = studies.load(s.path)
    pts = counted_points(s)
    last = pts[-1] if pts else None
    other = _other(s)
    running_now = mine or L.running(s) or _key(s) in _SENDING or other is not None
    # MS-1: the goal of now against the goal each round was judged by. Changed since the last round: that round's best
    # is another goal's number - not "the best", not "the answer"; the next round judges by the new one
    now = goal_of(s)
    round_now = _now_or_none(s) if running_now else None
    # pressed, and the round is still being made: what is there is the one before it, which has ended (its point is there)
    # (or runs of an earlier round are about to be sent again: the last one is not what runs)
    starting = running_now and not L.running(s) and (_key(s) in _SENDING or busy(s) and bool(s.history) and (
        L.only_written(s, s.history[-1]) or any(p.get("round") == s.history[-1].round for p in points(s))))
    there = remote.starting(s.path) if s.path and running_now else None       # by SSH: seconds, and more when nobody answers
    starting = starting or there is not None
    if starting:
        round_now = None
    ranked: Dict[str, Any] = {}
    current = [goal_same(_goal_at(p), now, s) for p in pts]
    unaimed = bool(pts) and not current[-1] and no_goal(pts[-1].get("goal"))       # the last round had no goal: the first one is set now
    changed = bool(pts) and not current[-1] and not unaimed
    since, goal_was = goal_since(s, pts)                                         # the goal changed after this round
    said = last.get("stop") if last and last.get("stop") in STOP_STATES else None     # EV5: which condition stopped it
    if changed and said in ("converged", "target"):
        said = None
    done = converged(pts, s) and not changed
    late = {**(late or {}), **L.looking(s)}
    look = None if running_now else _looking(s, late)
    reason = ("running" if running_now else said if said else "exhausted" if last and last.get("exhausted")
              else "converged" if done else "error" if _error_now(s) and not look else "stopped" if pts else "")
    target_was = target_of(s)[1]
    # the columns varied changed since the last round's best was found: that set is not a set of the study now
    best = None if not last or last["values"] is None or changed else named_values(last["values"], s)
    if best is not None and set(best) != set(start_names(s)):
        best = None
    tried_ = tried(s, ranked)
    # one star: the ranking's own, as Results has it (a round taken out, a table joined since the last round)
    top = next((x for x in ranked.get("rows") or [] if x["feasible"]), None)
    score = last["best"] if last else None
    if unaimed and top is not None:                  # the rounds there are, ranked by the first goal
        best, score = top["values"], top["score"]
    if best is not None and "rows" in ranked:
        best, score = (top["values"], top["score"]) if top is not None else (None, None)
    begin = waits(s) if running_now and s.path else None
    return {"study": s.name, "begin": begin, "round": round_now["round"] if round_now else s.history[-1].round if s.history else 0, "running": running_now, "runner": other, "starting": starting or begin is not None, "starting_on": there,
            "converged": (reason == "converged" or (said is None and done)) and not changed,
            "exhausted": bool(last and last.get("exhausted")), "state": reason,
            "last": last_said(s), "error": "" if look else _error_now(s), "arriving": bool(late), "looking": look,      # the page looks again by itself, and says so
            "written": None if running_now else L.written_now(s),       # a round nobody sent, and how many of its results are there all the same
            "again": nothing_back(s),            # the next press sends the last round again (none of it came back)
            "outdated": not running_now and outdated(s),             # ... made anew: its columns are not the study's any more
            "runs": live_counts(s, round_now),
            "now": round_now, "so_far": so_far(s, round_now, ranked) if round_now else None,         # U4, U5: the round that runs
            "interrupted": None if running_now else interrupted(s),                                   # U1: what to go on with
            "estimate": None if running_now else pace.estimate(s, 0), "slept": SLEPT.get(_key(s)) or (manager.read_state(s.path) or {}).get("slept") if s.path else None,    # what one run takes, by the last round or the test run
            "points": [{"round": p["round"], "runs": p["runs"], "best": p["best"], "gap_pct": p.get("gap_pct"), "goal": p.get("goal"),
                        # MS-1: judged by the goal of now; the first round of another goal than the round before
                        "current": current[i], "new_goal": i > 0 and not no_goal(pts[i - 1].get("goal")) and not goal_same(_goal_at(pts[i - 1]), _goal_at(p), s),
                        **({k: p[k] for k in ("samples", "mc_open", "mc_verdict", "counted", "check", "steady", "within", "jumps", "front") if k in p})} for i, p in enumerate(pts)],   # MC: said per round
            # (SX3: the best has no value of another branch's parameters)
            "best": None if best is None or last is None else {"values": {k: v for k, v in best.items() if v is not None}, "score": score,
                                                                "results": ranked.get("best_results") if top is not None else None},
            "goal_changed": changed, "goal_since": since,
            "goal_was": goal_was,
            # the stop rule's target typed for another goal: not applied until it is typed again (or taken over)
            "target_ignored": None if target_was is None else {"target": (next_settings(s)["stop"] or {}).get("target"), "goal": target_was},
            # (not while a round runs: the page shows it between rounds, and the poll stays light)
            "changes": None if running_now else _changes_or_none(s),
            "table_changes": [] if running_now else _table_changes_or_none(s),
            "failed_round": None if running_now or look else _failed_round(s),        # V2, V5: the last round's failed runs, for its one line
            "estimates": None if running_now else estimates.about(s, start_names(s), ranked),        # RES-1 C: what moves what, how well it is foretold
            "reach": reach.of(ranked), "checked": checked(s, pts), "steady": _steady_said(s, ranked, pts), "offer": None if running_now else _offer(s, ranked), "tried": tried_, "warnings": ranked.get("warnings", []), "computed_on": ranked.get("computed_on"),     # C1: what the best was computed on
            "axes": [p.name for p in s.shared], "strategy": next_settings(s)["strategy"],
            "launcher": {"command": list(s.launcher.submit), "mode": "run" if s.launcher.local_workers else s.launcher.submit_mode,
                         "local_workers": s.launcher.local_workers, "run_as": s.launcher.run_as or None, "results": reads(s),
                         # A4: the pool size used when the study sets none (None: no default applies) - Run settings shows it
                         "default_workers": L.default_workers(s)}}
