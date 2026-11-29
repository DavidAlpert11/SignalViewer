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


def _mark_worker() -> None:
    global _in_worker
    _in_worker = True


def _get() -> cf.ProcessPoolExecutor:
    global _pool
    with _lock:
        if _pool is None:
            _pool = cf.ProcessPoolExecutor(max_workers=_workers, mp_context=mp.get_context("spawn"), initializer=_mark_worker)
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
