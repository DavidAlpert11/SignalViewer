"""The manager of a study's rounds as a process of its own (SWP-1, the owner: the app only looks). What loads a computer while
rounds go - choosing, matching thousands of result files, merging, ranking - is not done by a thread of the app's server but by
`study _manage STUDY`, started here, below normal priority, which takes the study's lock over and runs the same loop
(svcore/loop.py `manage`). The app knows it by the lock file, and hears what it could not read elsewhere from
`.<study file>.rounds`: what to do (before), and how it ended (after: the error, a sleep, results still awaited)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from svcore import study_lock
from svcore.atomic import atomic_write, read_text
from svcore.launch import basics, jobs, outside, processes

PYTHONPATH_WAS = "SV_MANAGER_PYTHONPATH"       # the app's own, put back in the manager: the runs' environment is as before
_MINE: Dict[str, Tuple[subprocess.Popen, str]] = {}        # study path -> the manager this app started, and its lock's token
_FOUND: Set[str] = set()                       # studies whose manager was seen running (of this app, or of one that closed)
_LEFT: Set[str] = set()                        # ... that the user let go on in the background: the app closes without them


def state_file(path: str, kind: str = "rounds") -> str:
    d, name = os.path.split(os.path.abspath(path))
    return os.path.join(d, f".{name}.{kind}")


def read_state(path: str) -> Optional[Dict[str, Any]]:
    try:
        d = json.loads(read_text(state_file(path)))
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def tell(path: str, state: Dict[str, Any]) -> None:
    try:
        atomic_write(state_file(path), json.dumps(state, default=str))
    except OSError:
        pass


def way_in() -> Tuple[Dict[str, str], Optional[str]]:
    """(environment, folder) for a process of this program's own command line; it takes them back itself (`as_the_app`)."""
    env = processes._cli_env()
    if getattr(sys, "frozen", False):
        return env, None
    env[PYTHONPATH_WAS] = os.environ.get("PYTHONPATH", "")
    return env, env["PYTHONPATH"].split(os.pathsep)[0]          # (`-m` looks in the folder it starts in first)


def as_the_app() -> None:
    """In such a process: what it starts sees the app's environment, not this process's way in."""
    was = os.environ.pop(PYTHONPATH_WAS, None)
    if was is not None:
        os.environ.pop("PYTHONPATH", None)
        if was:
            os.environ["PYTHONPATH"] = was


def of_its_own() -> Dict[str, Any]:
    """How a process is started that goes on when the app ends: no window, nothing to read, below normal priority."""
    own: Dict[str, Any] = {**outside.quiet(), "stdin": subprocess.DEVNULL}
    if sys.platform == "win32":
        own["creationflags"] = own.get("creationflags", 0) | subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NEW_PROCESS_GROUP     # type: ignore[attr-defined]
    else:
        own["start_new_session"] = True
    return own


def _acquire(path: str) -> str:
    """The study's lock. This app's own look at the study (loop.settle) may have it for a moment: waited for, it is no round that runs."""
    end = time.monotonic() + 10
    while True:
        try:
            return study_lock.acquire(path, hand=True)
        except study_lock.StudyBusy as e:
            if e.info.get("pid") != os.getpid() or e.info.get("host") != study_lock.host() or time.monotonic() > end:
                raise
            time.sleep(0.05)


def start(path: str, ask: Dict[str, Any]) -> bool:
    """Take the study's lock and start its manager, which takes the lock over. Raises study_lock.StudyBusy (another program
    has the study) and OSError (it could not be started). False: a folder no lock can be made in - nothing was started."""
    path = os.path.abspath(path)
    file = _acquire(path)
    if not file:
        return False
    token = study_lock._HELD[file]
    try:
        atomic_write(state_file(path), json.dumps({"token": token, "at": time.time(), "ask": ask, "ended": False}))
        env, cwd = way_in()
        with open(state_file(path, "rounds.log"), "wb") as log:
            proc = subprocess.Popen([*basics.study_cli(), "_manage", path, token], cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT, **of_its_own())
    except OSError:
        study_lock.handed(path, True, token)
        _remove(path)
        raise
    outside.behind(proc.pid)
    _MINE[path] = proc, token
    _FOUND.add(path)
    _LEFT.discard(path)
    threading.Thread(target=_watch, args=(path, proc, token), daemon=True, name="sweep-manager").start()
    return True


def _watch(path: str, proc: subprocess.Popen, token: str) -> None:
    while proc.poll() is None:
        if study_lock.handed(path, False, token):
            proc.wait()                                  # (reaped: a zombie would pass for a runner)
            break
        time.sleep(0.05)
    study_lock.handed(path, True, token)


def entry(path: str, **more: Any) -> Dict[str, Any]:
    """The manager's own line in the list of what runs (jobs.py), written as it starts."""
    path = os.path.abspath(path)
    e = {"id": jobs.id_of(path), "study": path, "pid": os.getpid(), "born": study_lock._born(os.getpid()), "boot": study_lock.boot(), "host": study_lock.host(),
         "began": time.time(), "at_once": None, "cores_per_run": 1, "priority": "normal", "paused": False, **more}
    jobs.forget_asked(e["id"])
    jobs.write(e)
    return e


def alive(path: str) -> bool:
    """The app's manager of this study runs now."""
    path = os.path.abspath(path)
    mine = _MINE.get(path)
    if mine is not None:
        if mine[0].poll() is None:
            return True
        study_lock.handed(path, True, mine[1])
        if _MINE.get(path) is mine:
            _MINE.pop(path, None)                      # (two that look: the other took it)
    if study_lock.manager(path) is None:
        return False
    _FOUND.add(path)
    return True


def listed() -> List[str]:
    """The studies whose manager runs now and that the app's closing is still asked about."""
    return [p for p in list(_FOUND) if p not in _LEFT and alive(p)]


def let_go() -> None:
    """*Go on in the background*: the app closes without them."""
    _LEFT.update(listed())


MAY_TAKE: Optional[Callable[[str, Dict[str, Any]], bool]] = None      # of rounds on another computer: is what they left this app's to take? (remote.py)


def ended(path: str) -> Optional[Dict[str, Any]]:
    """What a manager that is over left to be said, once: {ended: False} - it ended without saying how (killed, no memory),
    with the end of its output as `log`. None: nothing is left, or somebody runs the study."""
    if study_lock.held(path) or study_lock.runner(path) is not None:
        return None
    st = read_state(path)
    if st is None:
        return None
    if st.get("far"):
        if MAY_TAKE is None or not MAY_TAKE(path, st):
            return None
        st = _as_said(st)
    if not st.get("ended"):
        st["log"] = basics._tail(state_file(path, "rounds.log"))
    if study_lock.held(path) or study_lock.runner(path) is not None:      # one was started while it was read: this is its, not an old one's
        return None
    if (read_state(path) or {}).get("token") != st.get("token"):       # (... on another computer: it has no lock yet)
        return None
    _remove(path)
    return st


def _as_said(st: Dict[str, Any]) -> Dict[str, Any]:
    """What another computer wrote of its rounds' end: only what is known, as it may be shown."""
    def number(v: Any) -> bool:
        return isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e15
    slept, late = st.get("slept"), st.get("late")
    return {"token": st.get("token"), "at": st["at"] if number(st.get("at")) else 1e15, "ended": bool(st.get("ended")), "far": True, "error": study_lock.plain(st.get("error"), 8000, True) or None,
            "slept": slept if isinstance(slept, dict) and number(slept.get("from")) and number(slept.get("to")) else None,
            "late": {k: v for k, v in late.items() if k.isdigit() and number(v)} if isinstance(late, dict) else None}


def _remove(path: str) -> None:
    for kind in ("rounds", "rounds.log"):
        try:
            os.unlink(state_file(path, kind))
        except OSError:
            pass
