"""1.40 (owner, 2026-11-29: "background computations must never slow the app itself - they run apart"): the
Python-heavy analyses (a byte stream's messages, a channel's anomalies, decoding by a structure) run in worker
processes. Their Python loops hold Python's lock (the GIL) for seconds; in the server's own process that made
the requests of a zoom, a cursor or the report wait behind them (measured: a data request 7 ms idle, 105 ms p95
with six analyses running). In a worker process they share nothing with the server but their arguments and answer.

    @offloaded
    def decode_core(t, b, params): ...       # called as usual; runs in a worker once enable() was called

Without enable() (the tests, `python -m svcore...`) a call runs in place, as before. A worker that dies is replaced
and the call is made in place once, so an analysis never fails because of the pool.
"""
import concurrent.futures as cf
import functools
import importlib
import logging
import multiprocessing as mp
import os
import threading
from typing import Any, Callable, Optional, TypeVar

log = logging.getLogger("signalviewer").getChild(__name__)
F = TypeVar("F", bound=Callable[..., Any])

_lock = threading.Lock()
_pool: Optional[cf.ProcessPoolExecutor] = None
_workers = 0
_in_worker = False


def enable(workers: int) -> None:
    """Analyses run in up to `workers` processes from now on (started on first use; SV_INPROC=1 keeps them in place)."""
    global _workers
    if os.environ.get("SV_INPROC") == "1":
        return
    _workers = max(1, int(workers))


def enabled() -> bool:
    return _workers > 0 and not _in_worker


def _alive(pid: int) -> bool:
    """Is the process `pid` still running? (Windows: its handle not yet signalled; else: signal 0.)"""
    if os.name == "nt":
        import ctypes
        k32 = ctypes.windll.kernel32                           # type: ignore[attr-defined]
        h = k32.OpenProcess(0x00100000, False, pid)            # SYNCHRONIZE
        if not h:
            return False
        try:
            return k32.WaitForSingleObject(h, 0) == 0x102       # WAIT_TIMEOUT: still running
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return os.getppid() == pid                                 # reparented: the server is gone


def _watch_parent(pid: int) -> None:
    """A worker never outlives the app: when the server's process is gone (killed, crashed - no atexit ran), it ends
    itself within a second (1.40: the e2e runs left a worker behind every server they stopped)."""
    import time
    while True:
        time.sleep(1.0)
        if not _alive(pid):
            os._exit(0)


def _mark_worker(parent: int) -> None:
    global _in_worker
    _in_worker = True
    threading.Thread(target=_watch_parent, args=(parent,), daemon=True, name="parent-watch").start()


def _get() -> cf.ProcessPoolExecutor:
    global _pool
    with _lock:
        if _pool is None:
            _pool = cf.ProcessPoolExecutor(max_workers=_workers, mp_context=mp.get_context("spawn"), initializer=_mark_worker,
                                           initargs=(os.getpid(),))
        return _pool


def _reset() -> None:
    global _pool
    with _lock:
        p, _pool = _pool, None
    if p is not None:
        p.shutdown(wait=False, cancel_futures=True)


def shutdown() -> None:
    _reset()


def _call(name: str, args: tuple, kwargs: dict) -> Any:
    mod, qual = name.split(":")
    fn = getattr(importlib.import_module(mod), qual)
    return getattr(fn, "__wrapped__", fn)(*args, **kwargs)


def offloaded(fn: F) -> F:
    """Run `fn` in a worker process (when enabled). Its arguments and answer must be picklable (arrays, dicts)."""
    name = f"{fn.__module__}:{fn.__qualname__}"

    @functools.wraps(fn)
    def run(*args: Any, **kwargs: Any) -> Any:
        if not enabled():
            return fn(*args, **kwargs)
        try:
            return _get().submit(_call, name, args, kwargs).result()
        except cf.process.BrokenProcessPool:
            log.warning("an analysis worker stopped; %s runs in the server this once", name)
            _reset()
            return fn(*args, **kwargs)
    return run  # type: ignore[return-value]
