"""E2: one runner per study, across programs - and one writer of its file at a time.

The app and the command line can both have a study open. Two loops on one study send the same round into the same
folders and lose each other's rounds, so whoever runs holds `.<study file>.running` beside it: a small JSON of who
(program, process, computer), since when and which round. The second is refused with those words. A lock whose process
is gone (killed, crashed, a restart) is taken over by the next runner; one of another computer cannot be looked up
from here, so its refusal names the file to delete.

`writing(path)` is the short one: a save reads the file as it is now, merges and writes - nobody writes in between.
Plain files made with O_EXCL: works on Windows and on network drives, no dependency.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

from svcore.atomic import atomic_write, read_text
from svcore.launch import outside

CODE = "study_busy"                       # the refusal's code (the page says it in the user's language)
WRITE_WAIT_S = 5.0
WRITE_STALE_S = 15.0                      # a save takes milliseconds: a write lock this old was left behind
_HELD: Dict[str, str] = {}                # lock file -> token, held by this process
_IN: Dict[str, int] = {}                  # lock file -> how many blocks of this process are inside `running`
_TAKE = threading.Lock()                  # one thread at a time takes or lets go
_MAKE = threading.RLock()              # a lock file and what this process remembers of it (_HELD) change together
_HANDING: set = set()                     # lock files this process took for a manager it starts, until the manager has them
MANAGER = "rounds"                        # `by` of the app's manager process (svcore/launch/manager.py)
_GUARD = threading.Lock()
MAKING = threading.Lock()     # held while a `.saving` is made: a process that ends itself takes it, and none is made behind its back (remote._lost)
STILL_MINE: Dict[str, Callable[[], None]] = {}       # study path -> asked before each save: a manager another computer asked for (remote.live_on)
_WRITE: Dict[str, Any] = {}               # study path -> this process's own lock (threads)
_DEPTH = threading.local()


class StudyBusy(RuntimeError):
    """Another program runs this study; `info` as the lock file says it."""
    code = CODE

    def __init__(self, info: Dict[str, Any]):
        super().__init__(busy_text(info))
        self.info = info


def plain(v: Any, most: int = 300, lines: bool = False) -> str:
    """Text another program or computer wrote, as it may be shown: one line (or lines) of letters, nothing that moves a terminal or
    turns the writing's direction, and not without end."""
    text = v[:4 * most] if isinstance(v, str) else "" if v is None or isinstance(v, (dict, list)) else str(v)[:4 * most]
    text = re.sub(r"\x1b(\][^\x07\x1b]*(\x07|\x1b\\)?|\[[0-?]*[ -/]*[@-~])", " ", text)
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]" if lines else r"[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]+", "" if lines else " ", text)
    return text.strip()[:most]


def busy_text(info: Dict[str, Any]) -> str:
    """from_here: its rounds were started on another computer from here (launch/remote.py), so they can be taken back."""
    who = "the command line" if info.get("by") == "cli" else "Signal Viewer (in the background)" if info.get("by") == MANAGER else "another Signal Viewer window"
    far = info.get("host") not in (None, host())
    what = f"round {plain(info['round'], 20)} of this study" if info.get("round") else "this study"
    text = (f"Not started: {who} is running {what} (process {plain(info.get('pid'), 20)} on {plain(info.get('host'), 80)}, since "
            f"{plain(info.get('since'), 40).replace('T', ' ')}). Wait for it to end, or stop it there.")
    return text + ((" If that computer is off: Take it back, in the Runs window (or study-computers take-back)." if info.get("from_here")
                    else f" If that computer no longer runs it, delete {info.get('file')}.") if far else "")


def host() -> str:
    """This computer's name. SV_HOST: another one (two programs of one computer that stand for two; two computers of one name)."""
    return os.environ.get("SV_HOST") or socket.gethostname()


def who() -> str:
    return "app" if "app.main" in sys.modules else "cli"


def lock_file(study_path: str) -> str:
    d, name = os.path.split(os.path.abspath(study_path))
    return os.path.join(d, f".{name}.running")


def _pid_alive(pid: int) -> bool:
    if os.name == "nt":
        import ctypes
        k32 = ctypes.windll.kernel32                       # type: ignore[attr-defined]
        h = k32.OpenProcess(0x00100000, False, pid)        # SYNCHRONIZE
        if not h:
            return k32.GetLastError() == 5                 # access denied: another user's process, running
        try:
            return k32.WaitForSingleObject(h, 0) == 0x102   # WAIT_TIMEOUT: still running
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True
    return True


_BOOT: List[Optional[str]] = []
_BORN: Dict[int, Tuple[float, Optional[str]]] = {}      # macOS: a process asked about a moment ago (asking starts `ps`)


def _say(args: List[str]) -> Optional[str]:
    try:
        out = subprocess.run(args, capture_output=True, text=True, timeout=10, env={**os.environ, "LC_ALL": "C"}, **outside.quiet())
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.strip() or None


def boot() -> Optional[str]:
    """This start of the computer, as the system names it: what was written before it is of a process that is gone, whoever
    has its number now. None: the system does not say (Windows: a process's start time there names it for ever)."""
    if not _BOOT:
        got = None
        if sys.platform == "darwin":                      # (kern.boottime moves when the clock is set)
            got = _say(["sysctl", "-n", "kern.bootsessionuuid"])
        elif sys.platform.startswith("linux"):
            try:
                got = read_text("/proc/sys/kernel/random/boot_id").strip() or None
            except OSError:
                pass
        _BOOT.append(got)
    return _BOOT[0]


def other_boot(said: Any) -> bool:
    """`said` (a lock's, a list entry's `boot`) is of an earlier start of the computer."""
    return bool(said and boot() and said != boot())


def _booted() -> Optional[float]:
    """When the computer started, by its clock - Windows, which does not name a start (`boot`). None: elsewhere."""
    if os.name != "nt":
        return None
    import ctypes
    ticks = ctypes.windll.kernel32.GetTickCount64          # type: ignore[attr-defined]
    ticks.restype = ctypes.c_ulonglong
    return time.time() - ticks() / 1000.0


def _before_boot(info: Dict[str, Any]) -> bool:
    """The lock was written before the computer last started (a minute of the clock being set is allowed for)."""
    booted, at = _booted(), info.get("at")
    return bool(booted and isinstance(at, (int, float)) and at < booted - 60)


def _born(pid: int) -> Optional[str]:
    """When the process started, as the system says it: a process number is given again after a restart. None: not
    known here (then the number alone decides)."""
    try:
        if os.name == "nt":
            import ctypes
            k32 = ctypes.windll.kernel32                   # type: ignore[attr-defined]
            h = k32.OpenProcess(0x1000, False, pid)        # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return None
            try:
                t = [ctypes.c_ulonglong() for _ in range(4)]
                return str(t[0].value) if k32.GetProcessTimes(h, *[ctypes.byref(x) for x in t]) else None
            finally:
                k32.CloseHandle(h)
        if sys.platform == "darwin":
            had = _BORN.get(pid)
            if had is None or time.monotonic() - had[0] > 2.0:
                had = _BORN[pid] = (time.monotonic(), _say(["ps", "-o", "lstart=", "-p", str(pid)]))
            return had[1]
        with open(f"/proc/{pid}/stat", encoding="utf-8", errors="replace") as f:
            return f.read().rpartition(")")[2].split()[19]
    except (OSError, IndexError, ValueError):
        return None


def _read(file: str) -> Optional[Dict[str, Any]]:
    try:
        d = json.loads(read_text(file))
        return d if isinstance(d, dict) else {}
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        return {}                                            # being written this moment, or cut off


def _age(file: str) -> float:
    """How long ago a file was written, by the folder's own clock - a file made in it now says what that is: a folder on a network, or
    the computer that wrote, may be minutes off this one's. 0: it cannot be told."""
    probe = f"{file}.now-{os.getpid()}-{threading.get_ident()}"
    try:
        with open(probe, "w", encoding="ascii") as f:
            f.write("x")
        return os.path.getmtime(probe) - os.path.getmtime(file)
    except OSError:
        return 0.0
    finally:
        try:
            os.unlink(probe)
        except OSError:
            pass


def _dead(file: str, info: Dict[str, Any]) -> bool:
    if not info.get("pid"):                                  # no owner written: the writer died in between
        return _age(file) > WRITE_STALE_S
    if info.get("host") != host():
        return False
    if other_boot(info.get("boot")):
        return True
    pid = int(info["pid"])
    if pid == os.getpid():
        with _MAKE:                                          # (made by another thread this moment, and not remembered yet: it was taken for a dead one's)
            return _HELD.get(file) != info.get("token")
    if not _pid_alive(pid):
        return True
    born = _born(pid)
    if born:
        return bool(info.get("born") and born != info["born"])
    # the number is a process's that may not be read (after a restart: a service's), where the writer's was: dead only if
    # the lock is older than this start too - another user's live runner may not be read either, and stays
    return bool(info.get("born") and _before_boot(info))


def _remove_dead(file: str, info: Dict[str, Any]) -> None:
    """The lock of a runner that is gone, taken away - and only it: two programs may find it at once, and the second
    must not take the first one's new lock."""
    aside = f"{file}.{os.getpid()}-{threading.get_ident()}"
    try:
        os.rename(file, aside)
    except OSError:
        return
    if (_read(aside) or {}).get("token") != info.get("token") and not os.path.exists(file):
        try:
            os.rename(aside, file)
            return
        except OSError:
            pass
    try:
        os.unlink(aside)
    except OSError:
        pass


def _create(file: str, info: Dict[str, Any]) -> bool:
    try:
        fd = os.open(file, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(json.dumps(info))
    return True


def runner(study_path: str) -> Optional[Dict[str, Any]]:
    """Who runs this study in ANOTHER process now (a dead one's lock is not a runner); None: nobody."""
    file = lock_file(study_path)
    info = _read(file)
    if info is None or not info.get("pid") or file in _HELD or _dead(file, info):
        return None
    return {k: info.get(k) for k in ("by", "pid", "host", "since", "round")} | {"file": file}


def held(study_path: str) -> bool:
    return lock_file(study_path) in _HELD


def lost(study_path: str) -> Optional[str]:
    """In the program that holds the study, whether it still does: "gone" - no lock to be read there (the folder was moved or deleted, or
    its drive is away for a moment: a network drive says that with errors of its own, not only "no such file"), "other" - somebody
    else's; None: it is ours."""
    file = lock_file(study_path)
    token = (_read(file) or {}).get("token")
    return "gone" if not token else "other" if token != _HELD.get(file) else None


def entered(study_path: str) -> bool:
    """A block of this process is inside `running` for the study."""
    return lock_file(study_path) in _IN


# ------------------------------------------------------------------ the app's manager process: the lock passes to it

def take_over(study_path: str, token: str) -> None:
    """In the manager: the lock the app took for it is its own now (the same token, so a stop already asked is heard).
    Raises StudyBusy when the lock is not that one any more, or a manager has it already."""
    file = lock_file(study_path)
    info = _read(file) or {}
    if info.get("token") != token or info.get("by") == MANAGER:
        raise StudyBusy({**info, "file": file})
    atomic_write(file, json.dumps({**info, "by": MANAGER, "pid": os.getpid(), "born": _born(os.getpid()),
                                   "app": {"pid": info.get("pid"), "born": info.get("born")}}))
    _HELD[file] = token


def handed(study_path: str, gone: bool, token: str) -> bool:
    """In the app: the manager has the lock (forgotten here) - or it ended before it took it (`gone`: let go). True: nothing
    more to hand over. token: the one that manager was started with - the one before it may end after the next was started, and
    its end is not the next one's (it let go of the lock that was on its way: the next found none and ended without a word)."""
    file = lock_file(study_path)
    with _TAKE:
        if file not in _HANDING or _HELD.get(file) != token:
            return True
        info = _read(file) or {}
        if info.get("token") == _HELD.get(file) and info.get("pid") == os.getpid():
            if not gone:
                return False
            release(file)
        _HELD.pop(file, None)
        _HANDING.discard(file)
    return True


def manager(study_path: str) -> Optional[Dict[str, Any]]:
    """A manager process of this app's rounds runs the study now - started by this app, or by one that has closed (another
    open app's is `runner`'s "another window"). None: there is none."""
    file = lock_file(study_path)
    info = _read(file)
    if not info or info.get("by") != MANAGER or not info.get("pid") or info.get("pid") == os.getpid() or _dead(file, info):
        return None
    app = info.get("app") or {}
    if app.get("pid") != os.getpid():
        if info.get("host") != host() or (app.get("pid") and _pid_alive(int(app["pid"])) and _born(int(app["pid"])) == app.get("born")):
            return None
    return info


def clear_dead(study_path: str) -> None:
    """A lock whose process is gone, taken away."""
    file = lock_file(study_path)
    info = _read(file)
    if info and info.get("pid") and file not in _HELD and _dead(file, info):
        _remove_dead(file, info)


def acquire(study_path: str, round_: Optional[int] = None, token: Optional[str] = None, by: Optional[str] = None, hand: bool = False) -> str:
    """Take the study for running; raises StudyBusy when another program has it. Returns what `release` takes. token, by: of a
    manager another computer asked for (launch/remote.py), which is known there by them. hand: it is for a manager about to be
    started (`handed`)."""
    file = lock_file(study_path)
    token = token or f"{os.getpid()}-{time.time_ns()}"
    info = {"by": by or who(), "pid": os.getpid(), "host": host(), "born": _born(os.getpid()), "boot": boot(), "at": time.time(), "token": token,
            "since": datetime.datetime.now().isoformat(timespec="seconds"), "round": round_}
    for _ in range(100):
        try:
            with _MAKE:
                if _create(file, info):
                    _HELD[file] = token
                    if hand:
                        _HANDING.add(file)
                    return file
        except PermissionError:                              # Windows: the file is being deleted this moment
            time.sleep(0.05)
            continue
        except OSError:
            return ""                                        # a folder no file can be made in: nothing to guard
        old = _read(file)
        if old is None:
            continue
        if _dead(file, old):
            _remove_dead(file, old)
            continue
        if not old.get("pid"):
            time.sleep(0.05)
            continue
        raise StudyBusy({**old, "file": file})
    if os.path.exists(file):
        raise StudyBusy({**(_read(file) or {}), "file": file})
    return ""                                                # a folder that cannot be written: the save itself says so


def release(file: str) -> None:
    with _MAKE:                                              # (what is unlinked is the file that was read, not one another thread made since)
        _release(file)


def _release(file: str) -> None:
    token = _HELD.pop(file, None)
    stop = file[: -len(".running")] + ".stop"
    if (_read(stop) or {}).get("token") in (None, token):    # asked of this run: it has ended (another's is that one's: remote.py)
        try:
            os.unlink(stop)
        except OSError:
            pass
    if token and (_read(file) or {}).get("token") == token:
        for _ in range(5):
            try:
                os.unlink(file)
                return
            except FileNotFoundError:
                return
            except OSError:
                time.sleep(0.05)


@contextmanager
def running(study_path: str, round_: Optional[int] = None) -> Iterator[None]:
    """Hold the study while running it. A block of this process that holds it already (this thread's or another's: a round and
    a recording asked at one moment) shares it; the last one out lets go. A lock on its way to a manager is nobody's to share: a look
    at the study (loop.settle) that did let go of it as it left, and the manager, finding none, ended without a word."""
    if not study_path:
        yield
        return
    file = lock_file(study_path)
    with _TAKE:
        if file in _HANDING:
            raise StudyBusy({**(_read(file) or {}), "file": file})
        mine = file in _HELD or bool(acquire(study_path, round_))
        if mine:
            _IN[file] = _IN.get(file, 0) + 1
    try:
        yield
    finally:
        with _TAKE:
            if mine:
                _IN[file] -= 1
                if not _IN[file]:
                    del _IN[file]
                    release(file)


def say_round(study_path: str, k: int) -> None:
    """The round being run, for the words of a refusal."""
    file = lock_file(study_path)
    token = _HELD.get(file)
    info = _read(file) if token else None
    if info and info.get("token") == token and info.get("round") != k:
        try:
            atomic_write(file, json.dumps({**info, "round": k}))
        except OSError:
            pass


def _stop_file(study_path: str) -> str:
    d, name = os.path.split(os.path.abspath(study_path))
    return os.path.join(d, f".{name}.stop")


def ask_stop(study_path: str, now: bool = False, go_on: bool = False) -> Optional[Dict[str, Any]]:
    """Ask the program that runs this study to stop - after the round, or `now` - or to go on with a round that paused; it looks for the request itself
    (loop.runner). Who was asked; None: no other program runs it. The request names the run it is for, so one that came
    too late never stops the next."""
    info = runner(study_path)
    if info is None and lock_file(study_path) in _HANDING:        # the app's own manager, just being started
        info = _read(lock_file(study_path))
    if info is None:
        return None
    token = (_read(lock_file(study_path)) or {}).get("token")
    atomic_write(_stop_file(study_path), json.dumps({"token": token, "now": now, **({"go_on": True} if go_on else {})}))
    return info


def stop_asked(study_path: str) -> Optional[str]:
    """In the program that runs the study: was it asked to stop? "after" (this round) | "now" | "go_on" | None."""
    d = _read(_stop_file(study_path))
    if not d or d.get("token") != _HELD.get(lock_file(study_path)):
        return None
    return "go_on" if d.get("go_on") else "now" if d.get("now") else "after"


def answered(study_path: str) -> None:
    """The request was heard and done (go on): the next one is a new one."""
    try:
        os.unlink(_stop_file(study_path))
    except OSError:
        pass


def _let_go(file: str) -> None:
    """Our mark taken away. Windows does not delete a file somebody has open - and who waits for it reads it again and again: tried until it is gone,
    or the next one waited its whole time for nobody and then wrote with no lock at all (lines of *What ran* were lost so)."""
    for _ in range(100):
        try:
            os.unlink(file)
            return
        except FileNotFoundError:
            return
        except OSError:
            time.sleep(0.01)


@contextmanager
def writing(study_path: str) -> Iterator[None]:
    """Read, merge and write the study file with no other writer in between (threads and programs). Waits a few
    seconds at most: a lock left by a crash never blocks a save."""
    path = os.path.realpath(study_path)
    depth: Dict[str, int] = _DEPTH.__dict__.setdefault("d", {})
    if depth.get(path):
        yield
        return
    with _GUARD:
        mine = _WRITE.setdefault(path, threading.Lock())
    d, name = os.path.split(path)
    file = os.path.join(d, f".{name}.saving")
    with mine:
        made, looked = False, 0
        mark = {"pid": os.getpid(), "host": host(), "token": str(time.time_ns())}
        far: List[Any] = [None, True]                        # another computer's lock: its token, and it was the same one all along
        end = time.time() + WRITE_WAIT_S
        while time.time() < end:
            try:
                with MAKING:
                    made = _create(file, mark)
            except PermissionError:
                if not os.path.exists(file) and not os.access(d, os.W_OK):
                    break
            except OSError:
                break                                        # no such folder / read-only: the save says it
            if made:
                break
            info = _read(file)
            if info and info.get("host") not in (None, host()):       # (its clock, and the folder's, are not this one's: only waited for)
                far = [info.get("token"), far[1] and far[0] in (None, info.get("token"))]
                time.sleep(0.01)
                continue
            if info is not None and (info.get("pid") != os.getpid() and _dead(file, info) or looked == 0 and _age(file) > WRITE_STALE_S):
                _remove_dead(file, info)
            else:
                looked = (looked + 1) % 50                   # (a file's age is not asked at every look)
                time.sleep(0.01)
        if not made and far[0] and far[1]:                   # held by one save for the whole wait: that computer is gone
            left = _read(file)
            if left and left.get("token") == far[0]:
                _remove_dead(file, left)
                try:
                    with MAKING:
                        made = _create(file, mark)
                except OSError:
                    pass
        depth[path] = 1
        try:
            if path in STILL_MINE:
                STILL_MINE[path]()
            yield
        finally:
            depth.pop(path, None)
            if made:
                _let_go(file)


def leftovers(folder: str) -> List[str]:
    """The lock files in a folder (for tests and for a copy of a study)."""
    return sorted(f for f in os.listdir(folder) if f.startswith(".") and f.endswith((".running", ".saving", ".stop")))
