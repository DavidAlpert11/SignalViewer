"""Browser-mode watchdog: stop the server when no tab has been open for a while."""

import threading
import os
import time

from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from svcore.launch import jobs

router = APIRouter()




# =============================================================================
# BROWSER-MODE WATCHDOG: stop the server when no tab is open (no orphan process)
# =============================================================================

# "last": the last sign of an open tab - its ping or ANY other request of the page. A tab in the
# background gets its timers slowed to about once a minute (Chrome / Edge), so a 30 s limit on pings
# alone stopped the server under a page that was only in the background - often in the middle of
# a long load ("Failed to fetch", then nothing works until a restart). Now:
#   * the page says when it closes ("bye", sent as the tab goes away): stop soon after that;
#   * otherwise the limit is IDLE_LIMIT, far beyond any throttled ping;
#   * never while a background job (opening / refreshing a file, a report) is still running.
WATCHDOG: Dict[str, Any] = {"enabled": False, "last": None, "bye": None}
IDLE_LIMIT = 300.0          # s without any request from a tab that did not say goodbye
BYE_LIMIT = 75.0            # s after "bye": a reload pings at once; another tab in the background within a minute

# T-window: why the app opened in the browser instead of its own window (run.py fills it; the
# page shows it once, so the reason is not hidden in a console that pythonw does not have)
WINDOW_NOTE = {"browserReason": "", "mode": ""}   # mode: window / app-window / browser (Help > About)



# RB-1: this server's start, told to the page with every ping. A page that stays open while the server is started
# again holds files the new server does not: its plots were blank for good - now it offers to read them again
SERVER_START = f"{os.getpid()}-{time.time_ns()}"


class Ping(BaseModel):
    active: bool = False             # a key or a pointer in this page in the last hour
    visible: bool = True             # it is in sight: not minimised, not a tab behind another


@router.post("/api/ping")
def ping(req: Optional[Ping] = None):
    jobs.seen(bool(req and req.active), req is None or req.visible)      # SWP-1: a manager of rounds asks whether somebody is there (a paused round)
    WATCHDOG["last"] = time.time()
    WATCHDOG["bye"] = None
    return {"ok": True, "start": SERVER_START}       # RB-1: a page that outlived a restart sees another id



# W10: the app window asks before closing with unsaved work. The page tells the window whether there is any
# (so a close needs no round trip while nothing is unsaved); run.py registers how to close the window.
WINDOW_STATE: Dict[str, bool] = {"dirty": False, "close_ok": False}
CLOSE_WINDOW: List[Callable[[], None]] = []


class DirtyReq(BaseModel):
    dirty: bool


@router.post("/api/window/dirty")
def window_dirty(req: DirtyReq):
    WINDOW_STATE["dirty"] = bool(req.dirty)
    return {"ok": True}


def rounds_running() -> bool:
    """U2: a round of runs runs in this process (asked without loading the study code when no round was ever started). One that only
    waits to begin is no reason to stay, nor to ask: it does without the app."""
    import sys
    loop = sys.modules.get("svcore.loop")
    return bool(loop is not None and loop.rounds_running())


class CloseReq(BaseModel):
    rounds: str = ""                    # U2, while a round runs: "keep" (it goes on without the window) | "stop" (go on later)


@router.post("/api/window/close")
def window_close(req: Optional[CloseReq] = None):
    """The user chose Save (done) or Don't save: close the app's window, asking nothing more. With a round running: what
    becomes of it - `stop` ends its runs and writes its end first."""
    if req is not None and req.rounds == "stop" and rounds_running():
        from svcore import loop
        loop.stop_all(waiting=False)
    WINDOW_STATE["close_ok"] = True
    for f in CLOSE_WINDOW:
        threading.Thread(target=f, daemon=True).start()
    return {"ok": True, "window": bool(CLOSE_WINDOW)}


@router.post("/api/bye")
def bye():
    WATCHDOG["bye"] = time.time()
    return {"ok": True}



def seen_page() -> None:
    """Any request of the page: a tab is open (called by the app's middleware)."""
    if WATCHDOG["enabled"]:
        WATCHDOG["last"] = time.time()



@router.get("/api/window_note")
def window_note():
    return dict(WINDOW_NOTE)



ASLEEP = 30.0                   # asked every second: this long since the last time - the computer slept, tabs and all


def idle_too_long(seconds: float = IDLE_LIMIT) -> bool:
    last = WATCHDOG["last"]
    now, looked = time.time(), WATCHDOG.get("looked")
    WATCHDOG["looked"] = now
    if not WATCHDOG["enabled"] or last is None:
        return False
    if looked is not None and now - looked > ASLEEP:
        WATCHDOG["last"] = last = now       # U3: nobody could ping meanwhile - a new one is waited for
        return False
    if rounds_running():                    # U2: a round goes on without a tab, and ends properly first
        return False
    from app.jobs import jobs                       # (local: jobs imports the loaders)
    if any(j.state == "running" for j in list(jobs.jobs.values())):
        return False
    quiet = time.time() - last
    bye_at = WATCHDOG["bye"]
    if bye_at is not None and bye_at >= last - 1.0:
        return quiet > BYE_LIMIT
    return quiet > max(seconds, IDLE_LIMIT)


# =============================================================================
# ERROR DETAILS (T38): the UI's own errors into the log; the text for "Copy error details"
# =============================================================================

class ClientError(BaseModel):
    message: str
    stack: str = ""
    where: str = ""


@router.post("/api/client-error")
def client_error(req: ClientError):
    from app import crashlog
    return {"logged": crashlog.ui_error(req.message, req.stack, req.where)}


@router.get("/api/diagnostics")
def diagnostics(ui: Optional[str] = None):
    from app import crashlog
    return crashlog.diagnostics(ui)


# T66: Help > Report a problem. The address is fixed here (the page cannot send one), and it is the
# backend that opens it: in the desktop window (pywebview) a link from the page would open inside
# the app or not at all; webbrowser opens the user's own browser in both modes.
ISSUE_URL = "https://github.com/DavidAlpert11/SignalViewer/issues/new?template=bug_report.yml"


@router.post("/api/report-problem")
def report_problem():
    import webbrowser
    try:
        opened = bool(webbrowser.open(ISSUE_URL, new=2))
    except Exception:                 # no browser registered (a bare server): the UI shows the address
        opened = False
    return {"url": ISSUE_URL, "opened": opened}


# REV (owner, 2026-12-11): no update check - the app stays offline and asks nothing of the internet; Help has a link to
# the Releases page, opened in the user's own browser only when asked
RELEASES_URL = "https://github.com/DavidAlpert11/SignalViewer/releases"


@router.post("/api/open-releases")
def open_releases():
    import webbrowser
    try:
        opened = bool(webbrowser.open(RELEASES_URL, new=2))
    except Exception:
        opened = False
    return {"url": RELEASES_URL, "opened": opened}


# =============================================================================
# UI SETTINGS (T18, F30): kept in ~/.signalviewer/ui_settings.json, not in the browser
# =============================================================================

@router.get("/api/settings")
def get_settings():
    from app import prefs
    from app.tiles import offline_forced
    # O1: SV_OFFLINE=1 turns "Never use the network" on whatever the settings say - the UI shows it locked
    return {"settings": prefs.ui_settings(), "offlineForced": offline_forced()}


class SettingsChange(BaseModel):
    changes: dict


@router.put("/api/settings")
def put_settings(req: SettingsChange):
    from app import prefs
    from app.common import fail
    try:
        # SEC: the updates' keys (the folder, the kept offer with the file it names) are written only through
        # /api/updates/* - never as a plain setting
        changes = {k: v for k, v in req.changes.items() if not str(k).startswith("updates")}
        out = prefs.update_ui_settings(changes)
        if "offlineOnly" in req.changes:            # O1: tiles.py reads it at once, not a second later
            from app import tiles
            tiles._policy_cache.clear()
        return {"settings": out}
    except ValueError as e:
        fail(400, str(e))



# =============================================================================
# STORAGE: the CSV cache, copies of dropped files, map tiles - sizes and clearing (Settings)
# =============================================================================

class ClearRequest(BaseModel):
    what: list = []                 # "cache", "uploads", "tiles", "memory" (P2)



@router.get("/api/storage")
def storage_info():
    from app import storage
    return storage.info()



@router.post("/api/storage/clear")
def storage_clear(req: ClearRequest):
    from app import storage
    what = [w for w in req.what if w in ("cache", "uploads", "tiles", "memory")]
    return {"result": storage.clear(what), **storage.info()}
