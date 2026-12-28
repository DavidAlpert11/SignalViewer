"""Shared by the API routes: data paths, response helpers, opening a file with remembered settings."""

import asyncio
import base64
import json
import logging
import os
import re
import threading
import weakref
from contextvars import ContextVar
from typing import Any, Callable, Dict, List, NoReturn, Optional, TypeVar

import numpy as np
from fastapi import HTTPException

from app import prefs
from svcore.atomic import atomic_open, atomic_path, atomic_write  # noqa: F401  (O3: every save goes through these)
from app.filecheck import SUPPORTED_EXTS
from app.store import LoadedRun, LoadError, _stat, store
from svcore.bin_loader import bin_signal_names
from svcore.load_common import LoadCancelled, set_asker_gone

# a field of an answer that is left out when there is nothing to say (`Field(ABSENT)`, with response_model_exclude_unset): never sent as null
ABSENT: Any = None


def _log_signal_names(path: str):
    # the same file already open and unchanged: its names, without reading the log again
    full = os.path.abspath(path)
    for lr in list(store.runs.values()):
        if os.path.normcase(os.path.abspath(lr.run.file_path)) == os.path.normcase(full) and lr.stat == _stat(full):
            return list(lr.run.signals)
    if path.lower().endswith(".bin"):
        return bin_signal_names(path)
    from svcore.tlog_loader import load_tlog
    from svcore.ulog_loader import load_ulog
    run, _ = (load_tlog if path.lower().endswith(".tlog") else load_ulog)(path, os.path.basename(path))
    return list(run.signals) if run else []


log = logging.getLogger("signalviewer").getChild(__name__)


APP_DIR = prefs.APP_DIR

UPLOAD_DIR = os.path.join(APP_DIR, "uploads")

AUTOSAVE = os.path.join(APP_DIR, "autosave.json")
SWEEP_AUTOSAVE = os.path.join(APP_DIR, "sweep_autosave.json")     # the Sweeps area's open studies


def read_autosave(path: str) -> dict:
    """{"state": the saved JSON or None}; a file that cannot be read is set aside, not overwritten by
    the next autosave (F29), and named in "damaged"."""
    if not os.path.isfile(path):
        return {"state": None}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return {"state": json.load(f)}
    except (OSError, ValueError):       # unreadable or half-written: start clean, but say so in the log
        kept = path.replace(".json", ".damaged.json")
        try:
            os.replace(path, kept)
        except OSError:
            kept = path
        log.warning("autosave %s could not be read; starting without it (kept as %s)", path, kept, exc_info=True)
        return {"state": None, "damaged": kept}


def write_autosave(path: str, state) -> dict:
    with atomic_open(path) as f:          # O3 (each process its own temporary file, as before)
        json.dump(state, f)
    return {"ok": True}

# The open dialog lists what the loader opens: one list (filecheck's), so a new format is not left out of the dialog.
SUPPORTED = SUPPORTED_EXTS


def supported_now() -> tuple:
    """The built-in types + the extensions of the user's own readers (T60, read when asked)."""
    from app import userreaders
    return SUPPORTED + tuple(e for e in userreaders.extensions() if e not in SUPPORTED)



def b64(a: np.ndarray, dtype) -> str:
    return base64.b64encode(np.ascontiguousarray(a, dtype=dtype).tobytes()).decode("ascii")



def y_reference(y: np.ndarray) -> float:
    """P3: the values are sent as float32 RELATIVE to this float64 reference (the middle of their
    range): float32 alone rounds 1.7e9 (a Unix time, a counter) to steps of 128 and an RTK track by up
    to 0.2 m - relative to the middle only the signal's own variation is rounded, ~1e-7 of it."""
    f = y[np.isfinite(y)]
    if not len(f):
        return 0.0
    mid = 0.5 * (float(f.min()) + float(f.max()))
    return mid if np.isfinite(mid) else 0.0



def fail(status: int, message: str) -> NoReturn:
    raise HTTPException(status_code=status, detail=message)


_TMP_NAME = re.compile(r"^\.(.+)\.\d+-\d+\.tmp(\.[^.]*)?$")      # svcore/atomic.py's temporary name of a target


def write_error_text(exc: OSError) -> Optional[str]:
    """RB-1: a failed save in an engineer's words - which file, why, what to do - instead of "Unexpected error:
    [Errno 28] ... '/x/.out.7340-1401.tmp.csv' ... report it". The file named is the one asked for (the hidden
    temporary file the writing goes through is an implementation detail). None: not an error of writing somewhere
    (the general handler answers)."""
    import errno
    no = exc.errno
    path = str(exc.filename or "")
    d, name = os.path.split(path)
    m = _TMP_NAME.match(name)
    if m:
        name = m.group(1) + (m.group(2) or "")
        path = os.path.join(d, name)
    where = path or "the file"
    folder = d or "the folder"
    if no in (errno.EACCES, errno.EPERM, errno.EROFS):
        return (f"Could not write {where}: the folder {folder} cannot be written to (no permission, or it is read-only). "
                "Choose another folder.")
    if no in (errno.ENOSPC, getattr(errno, "EDQUOT", -1)):
        return f"Could not write {where}: the disk is full - nothing was changed. Free space, or choose another folder."
    # Windows has no ENAMETOOLONG for this: a name over the limit comes back as "invalid argument" or "not found"
    # (winerror 206 / 123 / 3) - told apart by the name's own length
    long_win = os.name == "nt" and len(name) > 255 and (getattr(exc, "winerror", None) in (206, 123, 3) or no in (errno.EINVAL, errno.ENOENT))
    if no == errno.ENAMETOOLONG or long_win:
        return (f"Could not write {name[:60]}{'...' if len(name) > 60 else ''}: the file name is too long for this disk "
                f"({len(name)} characters; the limit is usually 255). Use a shorter name.")
    return None


SESSION_VERSION = 3              # the newest session file this app writes and knows
TEMPLATE_VERSION = 2


def read_json_file(path: str, what: str) -> Any:
    """RB-1: a JSON file of the app's (a session, a template) read, or a ValueError in the user's words - "The file
    <name> is not a valid <what>: <where>" - instead of the parser's ("Unterminated string starting at: line 1 column
    4149 (char 4148)")."""
    name = os.path.basename(path)
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        raise ValueError(f"The file {name} is not a valid {what}: it is cut off or damaged at line {e.lineno}, column {e.colno} "
                         f"({e.msg}). Use an earlier copy of it.") from None
    except UnicodeDecodeError:
        raise ValueError(f"The file {name} is not a valid {what}: it is not text (JSON). Choose the file Signal Viewer saved.") from None


def newer_than(doc: Any, reads: int) -> Optional[Dict[str, int]]:
    """RB-1: {version, reads} when a file says it was made by a newer version than this app knows (the page says so
    once: what this version does not know is left out); None otherwise."""
    v = doc.get("version") if isinstance(doc, dict) else None
    return {"version": v, "reads": reads} if isinstance(v, int) and not isinstance(v, bool) and v > reads else None


def reveal_folder(folder: str) -> None:
    """Open a folder in the system's file manager (Explorer, Finder, the desktop's own); 400 when it cannot."""
    import subprocess
    import sys
    try:
        if sys.platform.startswith("win"):
            os.startfile(folder)                     # type: ignore[attr-defined]
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", folder],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        fail(400, f"Could not open the folder: {e}")



def open_paths(paths: list, settings: Optional[dict], report=None, cancelled=None) -> tuple:
    """P4: several files read at once (app/openmany.py: within the memory budget); (opened, errors) in
    the order asked, the files listed in that order. report(frac, phase): the overall progress;
    cancelled(): stop starting files. A cancellation raised inside a file is raised again here."""
    from app.openmany import Progress, open_many
    from svcore.csv_loader import set_progress_context
    prog = Progress(len(paths), report or (lambda f, p="": None))

    def one(p: str, i: int):
        set_progress_context(prog.file(i), cancelled)      # per thread: each file its share of the bar
        try:
            return open_with_prefs(p, settings)
        finally:
            prog.file(i)(1.0, "read")
            set_progress_context(None, None)
    with store.batch(paths):
        results = open_many(list(paths), one, cancelled or (lambda: False))
    opened: List[LoadedRun] = []
    errors: list = []
    for p, lr, err in results:
        if err is not None and err.__class__.__name__ in ("JobCancelled", "LoadCancelled"):
            raise err
        if err is None and lr is None:             # never started: cancelled meanwhile
            continue
        if isinstance(err, LoadError):
            errors.append(_load_error(p, err))
        elif isinstance(err, Exception):
            errors.append(unexpected_load_error(p, err))
        elif err is not None:                      # KeyboardInterrupt / SystemExit: not a file's fault
            raise err
        elif isinstance(lr, LoadedRun):
            opened.append(lr)
    store.order_as([lr.id for lr in opened])
    return [store.describe(lr) for lr in opened], errors     # described in order: tags A, B, C... follow it


def open_with_prefs(path: str, settings: Optional[dict]):
    """
    Explicit settings win (and are remembered for the folder). Otherwise auto-detection
    comes FIRST; the folder's remembered settings are used when the file has the very columns
    of the one they were chosen for (a time column picked among two holds for the next recording
    too), or when auto-detection does not recognise the file (it fails, or finds no time column
    by name). Applying them blindly would silently misread other files that live in the same folder.
    """
    lr: Optional[LoadedRun]
    if settings is not None:
        lr = store.open_file(path, settings)
        prefs.remember_import(path, settings, text="timeByName" in lr.load_report)     # (only the text reader says it)
    else:
        remembered = prefs.import_for(path)
        if remembered and prefs.import_same(path):
            try:
                lr = store.open_file(path, remembered)
                lr.load_report["rememberedSettings"] = True
                prefs.add_recent(path, "file")
                return lr
            except LoadError:                     # no longer fits this file: read by itself, below
                pass
        auto, auto_err = None, None
        try:
            auto = store.open_file(path, None)
        except LoadError as e:
            auto_err = e
        lr = auto
        # the LoadedRun's report (every format); only the CSV loader puts one on the Run itself - a
        # .bin / .tlog / .mat in a folder with remembered settings failed here after opening
        if remembered and (auto is None or not auto.load_report.get("timeByName", True)):
            try:
                alt = store.open_file(path, remembered)
                if auto is None or alt.load_report.get("timeByName"):
                    if auto is not None:
                        store.remove(auto.id)
                    lr = alt
                    lr.load_report["rememberedSettings"] = True
                else:
                    store.remove(alt.id)
            except LoadError:
                pass
        if lr is None:
            raise auto_err or LoadError("Could not read this file.")
    prefs.add_recent(path, "file")
    return lr



def unexpected_load_error(path: str, e: Exception) -> dict:
    """O2: a loader failed in a way it does not report itself (a bug, or damage nobody foresaw): say what
    happened and what to do, in the user's language (code "unexpected"); the traceback goes to the log."""
    logging.getLogger("signalviewer.files").warning("opening %s failed", path, exc_info=True)
    detail = f"{e.__class__.__name__}: {e}"[:200]
    return {"path": path, "code": "unexpected", "params": {"detail": detail},
            "message": f"The reader stopped on something it did not expect ({detail}) - the file may be damaged. "
                       "Try another copy of it; Help > Copy error details has what happened, for a report."}


def _load_error(path: str, e: Exception) -> dict:
    out: dict = {"path": path, "message": str(e)}
    if getattr(e, "code", None):
        out["code"] = getattr(e, "code", None)
        out["params"] = getattr(e, "params", {}) or {}
    return out


# Heavy computations - an FFT, statistics, a spectrogram, a new signal - at most this many at once (owner,
# 2026-11-18). Each takes a few hundred MB on a long signal: 48 FFTs at once on a 10 M-sample table took the
# server past 9 GB until the system killed it. The others wait their turn without holding a thread, so drawing
# and the cursor stay quick meanwhile. SV_HEAVY_JOBS overrides the number.
HEAVY_JOBS = int(os.environ.get("SV_HEAVY_JOBS") or 0) or min(4, max(2, (os.cpu_count() or 2) // 2))
_HEAVY: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, Dict[str, asyncio.Semaphore]]" = weakref.WeakKeyDictionary()
# RG11 (owner, 2026-12-16: "the reports must not slow the app"): a report (its preview, the library's scan) works in a
# lane of its own - one at a time - so it never holds a slot a plot's FFT, statistics or histogram waits for
LANES = {"plots": HEAVY_JOBS, "report": 1}
ABANDON_POLL = 0.25     # s: how often a running abandon=True job looks whether its asker is still there
_T = TypeVar("_T")


# 1.40: the request being answered (its ASGI scope and receive, set by app.main's middleware) - a heavy job whose
# asker has gone (the page replaced it with a newer one: api.ts latest) is not started at all
CURRENT_HTTP: "ContextVar[Optional[tuple]]" = ContextVar("CURRENT_HTTP", default=None)


async def asker_gone() -> bool:
    cur = CURRENT_HTTP.get()
    if not cur:
        return False
    from starlette.requests import Request
    try:
        return await Request(cur[0], cur[1]).is_disconnected()
    except Exception:                                  # no way to tell: do the work
        return False


async def heavy(fn: Callable[..., _T], *args: Any, lane: str = "plots", abandon: bool = False) -> _T:
    """Run `fn(*args)` in a worker thread, at most so many of them at once in its lane (LANES; one semaphore per event
    loop: the tests run several). A job whose asker left while it waited for its turn is dropped, so given-up requests
    never pile up in front of the ones the screen waits on (1.40). abandon (IV perf): one whose asker leaves while it
    runs stops at its next check_cancelled (svcore/load_common.py) - a long analysis the screen asked again (a newer
    setting) does not keep a core busy for an answer nobody reads."""
    loop = asyncio.get_running_loop()
    sems = _HEAVY.get(loop)
    if sems is None:
        sems = _HEAVY[loop] = {}
    sem = sems.get(lane)
    if sem is None:
        sem = sems[lane] = asyncio.Semaphore(LANES.get(lane, 1) if lane != "plots" else HEAVY_JOBS)
    async with sem:
        if await asker_gone():
            raise HTTPException(status_code=499, detail="Given up: a newer request replaced it.")
        if not abandon:
            return await asyncio.to_thread(fn, *args)
        gone = threading.Event()

        def run() -> _T:
            set_asker_gone(gone.is_set)
            try:
                return fn(*args)
            finally:
                set_asker_gone(None)
        job = asyncio.ensure_future(asyncio.to_thread(run))
        while not job.done():
            await asyncio.wait({job}, timeout=ABANDON_POLL)
            if not job.done() and not gone.is_set() and await asker_gone():
                gone.set()
        try:
            return job.result()
        except LoadCancelled:
            raise HTTPException(status_code=499, detail="Given up: a newer request replaced it.") from None
