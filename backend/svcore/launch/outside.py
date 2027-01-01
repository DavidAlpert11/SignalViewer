"""What the study engine takes from outside: the time, and programs run. One object, the real one unless another is put in its
place (`use`) - so a study can be run with a clock that does not wait and programs that are not processes (tests/study_clock.py).
The engine asks `outside.now()`, `outside.start(...)`, never `time` or `subprocess` itself.

    now, tick     the time of day (kept in the records; `date`: in words); a clock for how long
    sleep, wait   some seconds; an event, for so many seconds at most
    of_file       a file's time as this clock says it: what is compared with `now`
    start         a program as a process of its own, its output to be read (run in `processes._run_process`)
    run           a program to its end: its code (output to an open file), or its code and what it said
    pool          runs of the study's own command line, so many at once, in processes of this program
"""
from __future__ import annotations

import concurrent.futures as cf
import datetime
import errno
import multiprocessing
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import weakref
from contextlib import contextmanager
from typing import Any, Callable, Dict, Iterator, List, Mapping, Optional, Sequence


def behind(pid: int = 0) -> None:
    """The runs give way to the app and to whatever else is open: they take every free moment of the processor, not the ones the
    screen needs (SWP-1, the owner: nothing could be reached while a round ran). pid 0: this process. On Windows a run is
    started that way (`start`); a pool's worker says it of itself."""
    try:
        if os.name != "nt":
            os.setpriority(os.PRIO_PROCESS, pid, 10)
        elif not pid:
            import ctypes
            k = ctypes.windll.kernel32                      # type: ignore[attr-defined]
            k.SetPriorityClass(k.GetCurrentProcess(), 0x00004000)
    except (OSError, AttributeError):                        # (it ended already, or is not ours: it runs as it is)
        pass


WINDOWS_WORKERS = 61                    # Windows waits for no more processes than this at once: a pool of more raises


def _worker() -> None:
    """A pool's worker: below normal, and gone when the program that made the pool is - killed, it would leave its workers
    running their runs, and the next press would start the same runs again."""
    behind()
    parent = multiprocessing.parent_process()
    if parent is not None:
        threading.Thread(target=_end_with, args=(parent,), daemon=True).start()


def _end_with(parent: Any) -> None:
    parent.join()
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(os.getpid())], capture_output=True, timeout=20, **quiet())     # itself and its run
    elif os.getpgrp() == parent.pid:
        os.killpg(0, signal.SIGKILL)                    # the manager led a group of its own: its workers and what they started
    os._exit(1)


def quiet(shown: bool = False) -> Dict[str, Any]:
    """How a program is started so that nothing jumps up on the screen (the owner, 2026-12-28: a window a run opened and closed
    all the time). Windows gives a console program started by an app with no console a window of its own: here it has a
    console without one, and a program with windows is asked to start hidden. Its input is empty, so a `pause` at its end
    goes on instead of waiting for a key nobody can press. shown: as it was, with its windows. Elsewhere: nothing jumps up."""
    if shown:
        return {}
    how: Dict[str, Any] = {"stdin": subprocess.DEVNULL}
    if os.name == "nt":
        si = subprocess.STARTUPINFO()                       # type: ignore[attr-defined]
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW       # type: ignore[attr-defined]
        si.wShowWindow = subprocess.SW_HIDE                 # type: ignore[attr-defined]
        how.update(startupinfo=si, creationflags=subprocess.CREATE_NO_WINDOW)      # type: ignore[attr-defined]
    return how


class Outside:
    """This computer."""

    def now(self) -> float:
        return time.time()

    def tick(self) -> float:
        return time.monotonic()

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)

    def wait(self, event: threading.Event, seconds: float) -> bool:
        return event.wait(seconds)

    def of_file(self, mtime: float) -> float:
        return mtime

    def start(self, args: Sequence[str], cwd: str, env: Optional[Dict[str, str]] = None, tree: bool = False, shown: bool = False) -> subprocess.Popen:
        # tree: its own session (start_new_session) - the wrapper and its runs are ended together
        how = quiet(shown)
        flags = how.pop("creationflags", subprocess.CREATE_NEW_CONSOLE if shown and os.name == "nt" else 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)    # type: ignore[attr-defined]
        proc = begun(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, shell=False, env=env,
                     start_new_session=tree and os.name != "nt", creationflags=flags, **how)
        behind(proc.pid)
        return proc

    def run(self, args: Sequence[str], cwd: str, out: Any = None, timeout: Optional[float] = None) -> subprocess.CompletedProcess:
        """As subprocess.run, with what has just started asked about (`begun`)."""
        how: Dict[str, Any] = {"stdout": out, "stderr": subprocess.STDOUT} if out is not None else {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, "text": True}
        with begun(args, cwd=cwd, shell=False, **how, **quiet()) as proc:
            try:
                said, bad = proc.communicate(timeout=timeout)
            except BaseException:                           # (its time is over, or this program ends)
                proc.kill()
                raise
        return subprocess.CompletedProcess(list(args), proc.returncode, said, bad)

    def pool(self, workers: int) -> cf.Executor:
        if sys.platform == "win32":
            workers = min(workers, WINDOWS_WORKERS)
        return cf.ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context("spawn"), initializer=_worker)       # the same on every OS; safe from a server thread


_IT = Outside()
BEFORE: List[Callable[[], None]] = []       # asked before anything is started, and as it starts: a manager another computer asked for still has the study (remote.live_on)
STARTING = threading.Lock()                 # held while a process is made; a manager that lost its study takes it for good
STARTED: "weakref.WeakSet[subprocess.Popen]" = weakref.WeakSet()     # what such a manager started, to be ended with it


def may() -> None:
    for ask in BEFORE:
        ask()


def _interpreter(file: str, env: Mapping[str, str]) -> str:
    """What a script's first line asks for and is not there; "": nothing is missing, or it is no script."""
    try:
        with open(file, "rb") as f:
            line = f.readline(300)
    except OSError:
        return ""
    asks = os.fsdecode(line[2:]).split() if line.startswith(b"#!") else []
    if asks and not os.path.exists(asks[0]):
        return asks[0]
    if len(asks) == 2 and os.path.basename(asks[0]) == "env" and shutil.which(asks[1], path=env.get("PATH", os.defpath)) is None:
        return asks[1]
    return ""


def _found(program: str, cwd: str, env: Mapping[str, str]) -> Optional[str]:
    """The file a program's name is, as the system looks for it in that folder."""
    if os.sep in program:
        return os.path.join(cwd, program) if os.path.exists(os.path.join(cwd, program)) else None
    path = os.pathsep.join(os.path.join(cwd, d or ".") for d in env.get("PATH", os.defpath).split(os.pathsep))
    return shutil.which(program, path=path) or shutil.which(program, mode=os.F_OK, path=path)


def _cannot(program: str, cwd: str, env: Mapping[str, str]) -> Optional[OSError]:
    """What Popen would raise for it (not Windows)."""
    file = _found(program, cwd, env)
    if file is None or os.path.isfile(file) and os.access(file, os.X_OK) and _interpreter(file, env).startswith("/"):
        return FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), program)
    return None if os.path.isfile(file) and os.access(file, os.X_OK) else PermissionError(errno.EACCES, os.strerror(errno.EACCES), program)


NO_START = {"missing": "there is no such program", "denied": "it may not be run (no permission)", "interpreter": "its first line asks for {name}, which is not there", "other": "{name}"}
_CHECK = ". Check that it is there and may be run."


def asks_for(args: Sequence[str], cwd: str, env: Optional[Mapping[str, str]]) -> str:
    """The interpreter a script asks for that is not there; "": none."""
    file = _found(args[0], cwd, env or os.environ) if os.name != "nt" else None
    return _interpreter(file, env or os.environ) if file else ""


def no_start(args: Sequence[str], cwd: str, env: Optional[Mapping[str, str]], e: OSError) -> str:
    """The one line that says a program never started, and why; read back by `never_started`."""
    how, name = "missing" if isinstance(e, FileNotFoundError) else "denied" if isinstance(e, PermissionError) else "other", e.strerror or str(e)
    if how == "missing" and (asks := asks_for(args, cwd, env)):
        how, name = "interpreter", asks
    return f"could not start: {args[0]}: {NO_START[how].format(name=name)}{_CHECK}"


def no_interpreter(args: Sequence[str], name: str) -> str:
    return f"could not start: {args[0]}: {NO_START['interpreter'].format(name=name)}{_CHECK}"


def never_started(said: str) -> Optional[Dict[str, Any]]:
    """`no_start`'s line as {code, program, name, said}; None: another line."""
    if not said.startswith("could not start: ") or not said.endswith(_CHECK):
        return None
    for how, words in NO_START.items():
        m = re.fullmatch(r"could not start: (?P<program>.*): " + re.escape(words).replace(r"\{name\}", "(?P<name>.*)") + re.escape(_CHECK), said, re.S)
        if m:
            return {"code": f"start_{how}", "program": m["program"], "name": m.groupdict().get("name") or "", "said": said[:-len(_CHECK)]}
    return None


def begun(args: Sequence[str], **how: Any) -> subprocess.Popen:
    """A process, started only if it still may be. The computer may fall asleep between the question and the start, and the study be taken back
    meanwhile: so it is made, asked again, and only then becomes the program: until then it is a shell that waits for a line from here. With no
    line - the answer was no, the question failed, this program was killed - it ends, and nothing of the program has run. A program that cannot be
    started raises OSError, as Popen does. Windows has no such shell: there the program runs for the milliseconds of the question, and is ended."""
    if not BEFORE:
        return subprocess.Popen(list(args), **how)
    may()
    waits = os.name != "nt"
    if waits:
        if (cannot := _cannot(args[0], how.get("cwd") or ".", how.get("env") or os.environ)) is not None:
            raise cannot
        # what a shell takes away is put back: names that are none of its own (a cluster's `module`: BASH_FUNC_module%%), its own two, and on macOS
        # DYLD_... (a name with = in it would be taken for one more of them: such a program goes without)
        lost = [f"{k}={v}" for k, v in (how.get("env") or os.environ).items() if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k) or k in ("IFS", "OPTIND") or k.startswith("DYLD_")]
        args = ["/bin/sh", "-c", 'read -r x && exec "$@" </dev/null', "sh", *(["/usr/bin/env", *lost] if lost and "=" not in args[0] else []), *args]
        how["stdin"] = subprocess.PIPE
    with STARTING:
        proc = subprocess.Popen(list(args), **how)
        STARTED.add(proc)
    try:
        may()                                               # (lost: this program ends here, and what it started with it)
        if waits and proc.stdin is not None:
            line, proc.stdin = proc.stdin, None
            with line:
                line.write("\n" if how.get("text") else b"\n")
    except BaseException:
        proc.kill()
        raise
    return proc


@contextmanager
def use(other: Outside) -> Iterator[Outside]:
    """Another clock and other programs, for as long as the block lasts."""
    global _IT
    was, _IT = _IT, other
    try:
        yield other
    finally:
        _IT = was


def now() -> float:
    return _IT.now()


def date() -> str:
    """The time of day as the study's rounds have it."""
    return datetime.datetime.fromtimestamp(now()).isoformat(timespec="seconds")


def tick() -> float:
    return _IT.tick()


def sleep(seconds: float) -> None:
    _IT.sleep(seconds)


def wait(event: threading.Event, seconds: float) -> bool:
    return _IT.wait(event, seconds)


def of_file(mtime: float) -> float:
    return _IT.of_file(mtime)


def start(args: Sequence[str], cwd: str, env: Optional[Dict[str, str]] = None, tree: bool = False, shown: bool = False) -> subprocess.Popen:
    return _IT.start(args, cwd, env, tree, shown)


def run(args: Sequence[str], cwd: str, out: Any = None, timeout: Optional[float] = None) -> subprocess.CompletedProcess:
    return _IT.run(args, cwd, out, timeout)


def pool(workers: int) -> cf.Executor:
    return _IT.pool(workers)
