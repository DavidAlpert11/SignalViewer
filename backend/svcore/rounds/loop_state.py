"""What every part knows of the rounds that run: whose they are, the stop that was asked, and the line they have in the list of what runs.

The state is here only. The other parts reach it as ``loop_state._STOP``, never by a copied name: what is put there reaches them all."""
from __future__ import annotations

import os
import re
import threading
from contextlib import contextmanager
from typing import Any, Callable, Dict, Iterator, Optional, Set, Tuple

from svcore import launcher as L
from svcore.launch import begin as begins, jobs, manager, outside, remote, told
from svcore import study as studies
from svcore import night, study_lock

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


def waits(s: studies.Study) -> Optional[Dict[str, Any]]:
    """What a study that waits to begin waits for ({at} | {after, name}); None: it does not."""
    return (jobs.read(jobs.id_of(s.path)) or {}).get("begin") if study_lock.manager(s.path) else None
