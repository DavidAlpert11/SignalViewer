"""UP1 / UP2: the app finds a newer version of itself and updates (docs/dev/contracts_up_mr.md §1).

Two sources: a folder (a lab's network share holding the release's own files, copied as they are - the version is
read from the file's name) and, only when the user chose it and the network is allowed, the release's `latest.json`
online. Nothing is copied, downloaded or run without the user's *Update now*: check() only looks, fetch() copies the
file to ~/.signalviewer/updates/<version>/ and checks it, apply() starts the helper (app/update_helper.py, W2's) and
closes the app. The folder is only read, never written.

UP2b (owner, 2026-12-16: "the scan must be rare and never slow the app"): no request touches the folder or the network
except a manual check. Every folder access runs in one daemon thread at a time with a hard time limit (a dead SMB share
blocks listdir / stat for 30 s and more, which a socket timeout does not cover). The automatic check runs in the
background at most once a day (once a week after 3 failures in a row) and its result is kept in ui_settings.json, so the
next start shows the same offer without scanning.
"""
import configparser
import hashlib
import json
import logging
import os
import re
import shutil
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, List, Optional, Tuple

from app import prefs
from app.tiles import network_allowed, offline_forced
from app.version import __version__
from svcore import update_key

log = logging.getLogger("signalviewer").getChild(__name__)

LATEST_URL = "https://github.com/DavidAlpert11/SignalViewer/releases/latest/download/latest.json"
TIMEOUT = 3.0                       # seconds, each source
MODES = ("folder", "folder+online", "off")
KINDS = ("windows-x64-installer", "windows-x64-portable", "linux-x64-portable", "macos-arm64-portable",
         "windows-x64-onefile", "pip", "source", "unknown")
PORTABLE = ("windows-x64-portable", "linux-x64-portable", "macos-arm64-portable")
UPDATING = PORTABLE + ("windows-x64-installer",)        # the kinds the app replaces itself
# UPl: a copy the app cannot replace itself (one exe, a build it does not recognise) still checks: Update now fetches
# the release's file and says where it is and what to do with it (as pip shows its command)
MANUAL = ("windows-x64-onefile", "unknown")
KEEP_DAYS = 7                       # a fetched package nobody installed (a failed update's) is removed after this
# the release's file names, as build.yml writes them (case-insensitive)
_V = r"(\d+\.\d+\.\d+)"
NAMES: Dict[str, "re.Pattern[str]"] = {
    "windows-x64-installer": re.compile(r"^SignalViewer-Setup-%s\.exe$" % _V, re.I),
    # the app extracts the package itself (fetch), so the .7z works too; the .zip is preferred when both are there
    "windows-x64-portable": re.compile(r"^SignalViewer-%s-Windows-x64-portable\.(?:zip|7z)$" % _V, re.I),
    "linux-x64-portable": re.compile(r"^SignalViewer-%s-Linux-x64-portable\.7z$" % _V, re.I),
    "macos-arm64-portable": re.compile(r"^SignalViewer-%s-macOS-arm64-portable\.7z$" % _V, re.I),
}
# online: only GitHub and its download redirect (plain http to 127.0.0.1 only through SV_UPDATES_URL, for tests)
TRUSTED_HOSTS = ("github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")

QUIT = threading.Event()            # browser / --no-open: run.py's loop stops the server when this is set (apply)
EVERY = 24 * 3600.0                 # seconds between automatic checks
EVERY_AFTER_FAILS = 7 * 24 * 3600.0     # ... after FAILS_LONG folder failures in a row
FAILS_LONG = 3
# incomplete: a newer file that is still being copied - or one that never opens as a whole package (damaged): said in
# Settings so a broken copy is not silently ignored for ever
PROBLEMS = ("missing", "unreachable", "empty", "unusable", "mismatch", "unsigned", "badsig", "incomplete")
PENDING = {"folder": "pending", "online": "pending"}
_STARTED = time.monotonic()         # the first automatic check waits SV_UPDATES_DELAY seconds after this

_lock = threading.Lock()
_kind: Optional[str] = None
_last: Optional[Dict[str, Any]] = None          # the last check's offer, with what fetch needs (path / url, sha256)
_fetched: Dict[str, str] = {}                   # version -> the checked file in ~/.signalviewer/updates/<version>/
_extracted: Dict[str, str] = {}                 # version -> the package extracted beside the app (<app_dir>.new)
_extracting = False                             # a fetch extracts right now (cleanup_new leaves <app_dir>.new alone)
_cleanup_started = False
_why: Optional[Dict[str, str]] = None           # the last scan's reasons ("cached" for an offer read from ui_settings)
_restored = False                               # the saved offer was read (once per process)
_auto_ran = False                               # an automatic scan started in this process
_bg: Optional[threading.Thread] = None          # the background automatic check
_suggested: Optional[str] = None                # suggested_folder(), found in the background
_suggested_known = False
_suggest_started = False
_flock = threading.Lock()                       # only around starting the folder thread, never while it works
_fdone: Optional[threading.Event] = None        # set when the folder thread (at most one alive) has finished
_needs_admin: Optional[bool] = None             # the app's folder is not writable (worked out in the background)
_gen = 0                                        # counts changes of mode / folder: a scan for an older one is dropped


class UpdatesError(Exception):
    """A request the updates cannot do now (the routes answer 409 with this text)."""


# ------------------------------------------------------------------ versions and names

def version_tuple(v: str) -> Optional[Tuple[int, ...]]:
    """'1.10.0' -> (1, 10, 0); anything that is not X.Y.Z -> None (never compared as text)."""
    m = re.fullmatch(r"\s*v?(\d+)\.(\d+)\.(\d+)\s*", str(v or ""))
    return tuple(int(x) for x in m.groups()) if m else None


def newer(a: str, b: str) -> bool:
    ta, tb = version_tuple(a), version_tuple(b)
    return ta is not None and tb is not None and ta > tb


def manual_keys(kind: str) -> List[str]:
    """The release packages a MANUAL kind is offered, the preferred first: on Windows the Setup (installed, it then
    updates itself), else the portable package of this system."""
    plat = "win32" if kind == "windows-x64-onefile" else sys.platform
    if plat == "win32":
        return ["windows-x64-installer", "windows-x64-portable"]
    if plat.startswith("linux"):
        return ["linux-x64-portable"]
    if plat == "darwin":
        return ["macos-arm64-portable"]
    return []


def _patterns(kind: str) -> List["re.Pattern[str]"]:
    if kind == "pip":
        return list(NAMES.values())
    if kind in MANUAL:
        return [NAMES[k] for k in manual_keys(kind)]
    return [NAMES[kind]] if kind in NAMES else []


def version_of(kind: str, name: str) -> Optional[str]:
    """The version in a release file's name when the name is one this install can use (pip: any of them)."""
    for p in _patterns(kind):
        m = p.match(os.path.basename(name))
        if m:
            return m.group(1)
    return None


def _rank(name: str) -> int:
    """Of two files of one version: the Setup, then the .zip (Windows opens it without 7-Zip), then the .7z."""
    low = name.lower()
    return 3 if low.endswith(".exe") else 2 if low.endswith(".zip") else 1


# ------------------------------------------------------------------ the install

def _run_dir() -> str:
    return prefs._RUN_DIR


def install_kind() -> str:
    """Decided once per process (SV_UPDATES_KIND pretends, for tests)."""
    global _kind
    env = os.environ.get("SV_UPDATES_KIND", "").strip()
    if env in KINDS:
        return env
    if _kind is None:
        _kind = _detect_kind()
        log.info("install kind: %s", _kind)
    return _kind


def _one_file() -> bool:
    """A PyInstaller one-file exe (build.bat onefile) unpacks itself to a temporary folder; a folder build has its
    files (_internal) inside its own folder."""
    meipass = getattr(sys, "_MEIPASS", None)
    if not isinstance(meipass, str) or not meipass:
        return False
    here = os.path.normcase(os.path.abspath(os.path.dirname(sys.executable)))
    return not os.path.normcase(os.path.abspath(meipass)).startswith(here)


def _detect_kind() -> str:
    if getattr(sys, "frozen", False):
        here = os.path.dirname(sys.executable)
        if sys.platform == "win32":
            if os.path.isfile(os.path.join(here, "unins000.exe")):
                return "windows-x64-installer"
            # build.bat onefile: one exe, nothing to swap; build.bat portable: a PyInstaller folder like the Linux /
            # macOS packages - it updates from the Windows portable package (its own runtime, started the same way)
            return "windows-x64-onefile" if _one_file() else "windows-x64-portable"
        if sys.platform.startswith("linux"):
            return "linux-x64-portable"
        if sys.platform == "darwin":
            return "macos-arm64-portable"
        return "unknown"
    rd = _run_dir()
    if os.path.isfile(os.path.join(os.path.dirname(rd), "runtime", "python.exe")):
        return "windows-x64-portable"       # the Windows portable package (its app folder renamed too)
    if not os.path.isfile(os.path.join(rd, "run.py")):
        return "pip"
    if os.path.isdir(os.path.join(os.path.dirname(rd), "runtime")) or os.path.isdir(os.path.join(rd, "runtime")):
        return "unknown"            # a run.py with a runtime that is not the Windows package's
    return "source"


def app_dir(kind: Optional[str] = None) -> str:
    kind = kind or install_kind()
    if kind == "windows-x64-portable" and not getattr(sys, "frozen", False):
        return os.path.dirname(_run_dir())
    return os.path.dirname(sys.executable)


def updates_dir() -> str:
    return os.path.join(prefs.APP_DIR, "updates")


def message_path() -> str:
    return os.path.join(updates_dir(), "last-update.json")


def no_updates_reason() -> str:
    if os.environ.get("SV_NO_UPDATES", "").strip().lower() in ("1", "true", "yes", "on"):
        return "env"
    return "source" if install_kind() == "source" else ""     # the spec: a source checkout is updated with git


def pip_command() -> str:
    from svcore.extras import _lite
    return "pip install -U %s" % ("signalviewer-lite" if _lite() else "signalviewer")


# ------------------------------------------------------------------ settings

def _settle() -> float:
    try:
        return max(0.0, float(os.environ.get("SV_UPDATES_SETTLE", "2")))
    except ValueError:
        return 2.0


def _delay() -> float:
    try:
        return max(0.0, float(os.environ.get("SV_UPDATES_DELAY", "5")))
    except ValueError:
        return 5.0


def _bounded(fn: Callable[[], Any], limit: float) -> Tuple[bool, Any]:
    """Run folder work in the folder thread and wait at most `limit` seconds: (True, result) or (False, None) when the
    folder did not answer in time. One folder thread at a time: a previous one that is still hanging after `limit`
    means the folder is unreachable, and no new thread is started. The abandoned thread holds no lock."""
    global _fdone
    t_end = time.monotonic() + limit
    box: Dict[str, Any] = {}
    done = threading.Event()

    def run() -> None:
        try:
            box["r"] = fn()
        except Exception as e:          # never expected (the folder functions catch OSError): log it, say "unreachable"
            log.warning("updates folder work failed", exc_info=True)
            box["e"] = e
        finally:
            done.set()
    while True:
        with _flock:
            prev = _fdone
            if prev is None or prev.is_set():
                _fdone = done
                threading.Thread(target=run, daemon=True, name="updates-folder").start()
                break
        if not prev.wait(max(0.0, t_end - time.monotonic())):
            log.info("the updates folder is still busy from an earlier look: taken as unreachable")
            return False, None
    if not done.wait(limit) or "e" in box:
        return False, None
    return True, box.get("r")


def _holds_package(folder: str, kind: str) -> bool:
    try:
        return any(version_of(kind, f) for f in os.listdir(folder))
    except OSError:
        return False


def install_source() -> Optional[str]:
    """The folder Setup ran from ({app}\\install.ini, [Install] Source=, written by the installer)."""
    ini = os.path.join(app_dir(), "install.ini")
    if not os.path.isfile(ini):
        return None
    cp = configparser.ConfigParser()
    try:
        cp.read(ini, encoding="utf-8")
        src = cp.get("Install", "Source", fallback="").strip()
    except (configparser.Error, OSError, UnicodeDecodeError):
        log.warning("install.ini could not be read", exc_info=True)
        return None
    return src or None


def _env_folder() -> Optional[str]:
    env = os.environ.get("SV_UPDATES_DIR", "").strip()
    return os.path.abspath(os.path.expanduser(env)) if env else None


def suggested_folder() -> Optional[str]:
    """Looks at folders (install.ini's Source may be a share): only from the folder thread (_refresh_suggested)."""
    kind = install_kind()
    src = install_source()
    if src and os.path.isdir(src) and _holds_package(src, kind):
        return src
    env = _env_folder()
    if env:
        return env
    lab = prefs.lab_dir()
    if lab and os.path.isdir(os.path.join(lab, "updates")):
        return os.path.join(lab, "updates")
    return None


def _refresh_suggested() -> None:
    """suggested_folder() in the folder thread, bounded; a folder that does not answer leaves the env's suggestion."""
    global _suggested, _suggested_known
    ok, r = _bounded(suggested_folder, TIMEOUT)
    with _lock:
        _suggested = r if ok else _env_folder()
        _suggested_known = True


def _kick_suggested() -> None:
    global _suggest_started
    with _lock:
        if _suggested_known or _suggest_started:
            return
        _suggest_started = True
    threading.Thread(target=_refresh_suggested, daemon=True, name="updates-suggest").start()


def suggested_now() -> Optional[str]:
    """The suggested folder as far as it is known now - never looks at a folder (SV_UPDATES_DIR until it is known)."""
    with _lock:
        if _suggested_known:
            return _suggested
    return _env_folder()


def settings() -> Dict[str, Any]:
    ui = prefs.ui_settings()
    mode = ui.get("updatesMode")
    folder = ui.get("updatesFolder")
    return {"mode": mode if mode in MODES else "folder",
            "folder": folder if isinstance(folder, str) else (suggested_now() or "")}


def save_settings(mode: Optional[str] = None, folder: Optional[str] = None, asked: Optional[bool] = None) -> None:
    if mode is not None and mode not in MODES:
        raise ValueError("Unknown updates mode %r: use one of %s." % (mode, ", ".join(MODES)))
    ch: Dict[str, Any] = {}
    if mode is not None:
        ch["updatesMode"] = mode
    if folder is not None:
        ch["updatesFolder"] = folder.strip()
    if asked is not None:
        ch["updatesAsked"] = bool(asked)
    ui = prefs.ui_settings()
    if (mode is not None and mode != ui.get("updatesMode")) or \
            (folder is not None and folder.strip() != ui.get("updatesFolder")):
        _reset_checks(ch)
    if ch:
        prefs.update_ui_settings(ch)


def _reset_checks(ch: Dict[str, Any]) -> None:
    """Another folder or mode: the back-off and the kept result are forgotten, and a check is due now."""
    global _last, _why, _auto_ran, _restored, _gen
    ch.update(updatesLastCheck=None, updatesLastOffer=None, updatesFolderFails=None, updatesFolderProblem=None,
              updatesLastFor=None)
    with _lock:
        _last, _why, _auto_ran, _restored = None, None, False, True
        _gen += 1


def skip(version: str) -> None:
    if version_tuple(version) is None:
        raise ValueError("Not a version: %r." % version)
    prefs.update_ui_settings({"updatesSkip": version})
    with _lock:
        if _last and _last["version"] == version:
            _last["skipped"] = True


def _skipped() -> Optional[str]:
    v = prefs.ui_settings().get("updatesSkip")
    return v if isinstance(v, str) and v else None


# ------------------------------------------------------------------ the message the helper leaves

def read_message() -> Optional[Dict[str, Any]]:
    try:
        with open(message_path(), encoding="utf-8") as f:
            m = json.load(f)
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        log.warning("the last update's message could not be read", exc_info=True)
        return None
    if not isinstance(m, dict):
        return None
    try:
        # UPl (additive): `pending` - the folder was in use, the update waits for the next start; `path` - the file to
        # run by hand (the installer's Setup after a declined administrator's approval)
        return {"ok": bool(m.get("ok")), "version": str(m.get("version") or ""), "from": str(m.get("from") or ""),
                "kind": m.get("kind") if m.get("kind") in KINDS else "unknown", "message": str(m.get("message") or ""),
                "log": str(m["log"]) if m.get("log") else None, "at": float(m.get("at") or 0),
                "pending": bool(m.get("pending")), "path": str(m["path"]) if m.get("path") else None}
    except (TypeError, ValueError):
        return None


def _message_for_page() -> Optional[Dict[str, Any]]:
    """The message, with `canRetry`: a failed update whose package is still kept (Try again in the notice)."""
    m = read_message()
    if m is not None:
        m["canRetry"] = (not m["ok"] and not m["pending"] and install_kind() in UPDATING and newer(m["version"], __version__)
                         and kept_package(m["version"]) is not None)
    return m


def dismiss_message() -> None:
    """The message was read. A failed update's package goes with it (kept only for one Try again, UPl item 6) -
    not a pending update's (Settings ▸ Updates has its own Cancel), nor a Setup the message says to run by hand."""
    m = read_message()
    # not when the message names a file to run by hand (a declined approval): it is kept until the 7-day cleanup
    if m and not m["ok"] and not m["pending"] and not m["path"] and version_tuple(m["version"]):
        p = update_helper_pending()
        if not (p and p["version"] == m["version"]):
            _remove_version(m["version"])
    try:
        os.remove(message_path())
    except FileNotFoundError:
        pass


def _remove_version(version: str) -> None:
    """~/.signalviewer/updates/<version>/ (nothing else), in a thread: a package is large."""
    if version_tuple(version) is None or version != version.strip():
        return
    with _lock:
        _fetched.pop(version, None)
    d = os.path.join(updates_dir(), version)
    if os.path.isdir(d) and not os.path.islink(d):
        threading.Thread(target=shutil.rmtree, args=(d, True), daemon=True, name="updates-remove").start()


def kept_package(version: str, kind: Optional[str] = None) -> Optional[str]:
    """The fetched package of `version` for this kind in ~/.signalviewer/updates/<version>/ (a local folder), or None."""
    kind = kind or install_kind()
    d = os.path.join(updates_dir(), version)
    try:
        names = sorted(os.listdir(d), key=_rank, reverse=True)
    except OSError:
        return None
    for n in names:
        if version_of(kind, n) == version and os.path.isfile(os.path.join(d, n)):
            return os.path.join(d, n)
    return None


def reveal_target(path: str) -> str:
    """The folder to open for a path the updates name (a fetched package, the update's log): only inside
    ~/.signalviewer/updates/ or the logs folder (never a share - the notice names local copies only); UpdatesError
    otherwise. Only local stats."""
    logs = os.environ.get("SV_LOG_DIR") or os.path.join(prefs.APP_DIR, "logs")
    real = os.path.realpath(os.path.abspath(path or ""))
    roots = [os.path.realpath(updates_dir()), os.path.realpath(logs)]
    if not path or not any(real == r or real.startswith(r + os.sep) for r in roots):
        raise UpdatesError("Only the folders of the update's own files can be opened from here.")
    folder = real if os.path.isdir(real) else os.path.dirname(real)
    if not os.path.isdir(folder):
        raise UpdatesError("%s is not there any more: check for updates again." % folder)
    return folder


# ------------------------------------------------------------------ a pending update (UPl item 2)

def update_helper_pending() -> Optional[Dict[str, Any]]:
    import app.update_helper as update_helper
    return update_helper.read_pending(updates_dir())


def pending_state() -> Optional[Dict[str, Any]]:
    """The update that waits for its folder to be free (Settings ▸ Updates shows it with Cancel / Try again)."""
    import app.update_helper as update_helper
    p = update_helper_pending()
    if not p or p["kind"] != install_kind() or not newer(p["version"], __version__):
        return None
    return {"version": p["version"], "tries": p["tries"], "maxTries": update_helper.MAX_TRIES,
            "waiting": p["tries"] < update_helper.MAX_TRIES, "error": str(p.get("error") or ""), "at": _num(p.get("at"))}


def cancel_pending() -> None:
    """Settings ▸ Updates ▸ Cancel: the waiting update is dropped with its files (package, extracted folder)."""
    import app.update_helper as update_helper
    p = update_helper_pending()
    update_helper.clear_pending(updates_dir())
    if not p:
        return
    _remove_version(p["version"])
    new = app_dir().rstrip("\\/") + ".new"
    ex = p.get("extracted")
    if isinstance(ex, str) and _same_path(ex, new) and os.path.isdir(new) and not _pretended():
        threading.Thread(target=shutil.rmtree, args=(new, True), daemon=True, name="updates-remove").start()


def apply_pending_at_start() -> bool:
    """run.py, at the start, before the app serves anything: a pending update (the folder was in use when it was tried)
    is tried again - the helper is started and this process ends at once (True). Never twice in one start (the helper
    starts the old version with TRIED_ENV after a failed try), never after MAX_TRIES tries, never while this user's
    app already runs (its folder would be in use again)."""
    import app.update_helper as update_helper
    tried = os.environ.pop(update_helper.TRIED_ENV, None)
    if tried or no_updates_reason() or _pretended():       # a pretended kind (tests) has no real folder to swap
        return False
    p = update_helper_pending()
    if not p:
        return False
    kind = install_kind()
    d = app_dir(kind)
    if kind not in PORTABLE or p["kind"] != kind or not _same_path(p["appDir"], d) or not newer(p["version"], __version__):
        log.info("the pending update %s is not for this copy any more: dropped", p.get("version"))
        update_helper.clear_pending(updates_dir())
        return False
    if p["tries"] >= update_helper.MAX_TRIES:
        return False
    ex_v, pkg_v = p.get("extracted"), p.get("package")
    # SEC: only what the app itself prepared - the package kept in ~/.signalviewer/updates/<version>/ and the folder it
    # extracted beside the app; a pending.json naming any other file or folder is not run
    kept = kept_package(p["version"], kind)
    ex = ex_v if isinstance(ex_v, str) and _same_path(ex_v, d.rstrip("\\/") + ".new") and os.path.isdir(ex_v) else None
    pkg = pkg_v if isinstance(pkg_v, str) and kept and _same_path(pkg_v, kept) else ""
    if not ex and not os.path.isfile(pkg):
        update_helper.clear_pending(updates_dir())
        return False
    if signed_mode():                   # SEC2: only a kept package that still matches its signed latest.json
        e = kept_signed(p["version"], pkg) if pkg else None
        if e is None or _sha256_file(pkg) != e["sha256"]:
            log.warning("the pending update %s has no valid release signature record: dropped", p["version"])
            update_helper.clear_pending(updates_dir())
            return False
    if _app_running():
        log.info("the pending update waits: Signal Viewer already runs for this user")
        return False
    try:
        update_helper.launch(kind, pkg or ex or "", d, os.getpid(), restart_cmd(kind, d), p["version"], __version__,
                             extracted=ex)
    except update_helper.UpdateError as e:
        log.warning("the pending update could not start: %s", e)
        return False
    log.info("installing the pending update %s (try %d)", p["version"], p["tries"] + 1)
    return True


def recover_at_start(may_exit: bool = True) -> bool:
    """SEC2, run.py at the start before anything is served: an update interrupted mid-swap (the computer switched
    off, the helper killed) is settled now - a portable copy in this process (its folder is there, or the app would
    not run: only the folders beside it move); the installer's update.ps1 -Phase recover (it may put the previous
    version's copy back over this folder, so this process ends first: True). The message says what happened."""
    import app.update_helper as update_helper
    j = update_helper.read_journal(updates_dir())
    if not j or update_helper.journal_alive(j):
        return False
    if j["kind"] in update_helper.PORTABLE_KINDS:
        try:
            m = update_helper.recover(updates_dir())
            if m:
                log.info("an interrupted update was settled: %s", m["message"])
        except Exception:               # never in the way of the start: the next start tries again
            log.warning("the interrupted update could not be settled", exc_info=True)
        return False
    script = j.get("script")
    helper = os.path.realpath(_helper_dir())
    if j["kind"] != "windows-x64-installer" or not may_exit or not isinstance(script, str) or not os.path.isfile(script) \
            or os.path.dirname(os.path.realpath(script)) != helper:
        return False
    try:
        update_helper._start_detached([update_helper._powershell(), "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                                       "Bypass", "-WindowStyle", "Hidden", "-File", script, "-Phase", "recover"], helper)
    except OSError:
        log.warning("the interrupted update's recovery could not start", exc_info=True)
        return False
    log.info("an interrupted update is settled by %s; this start ends", script)
    return True


# ------------------------------------------------------------------ a start while an update is being installed (U3)

OPENS_NAME = "open-after-update.json"     # files a start during an update was given: the next start opens them
OPENS_AGE = 3600.0                         # ... unless they are older than this (an update takes minutes)


def update_in_progress() -> bool:
    """run.py, first thing at a start: an update is being installed right now (a live journal: its helper or update.ps1
    still works on it) and this start is not the updater's own (STARTED_ENV, or the updater is its parent) - this
    start must not run from the folder being replaced. The variable is taken away here: nothing this app starts inherits it."""
    import app.update_helper as update_helper
    if os.environ.pop(update_helper.STARTED_ENV, None):
        return False
    try:
        j = update_helper.read_journal(updates_dir())
        if not j or not update_helper.journal_alive(j):
            return False
        # the updater's own start, also from an updater of an older version (no STARTED_ENV): it is its parent
        return os.getppid() != int(j.get("pid") or 0)
    except Exception:                   # never in the way of a start
        log.warning("could not tell whether an update is being installed", exc_info=True)
        return False


def busy_note(with_files: bool = False) -> str:
    import app.update_helper as update_helper
    words = update_helper.TEXT[update_helper.ui_lang()]
    return words["busy"] + (" " + words["busyFiles"] if with_files else "")


def tell_updating(paths: List[str]) -> str:
    """U3: the start that came during an update keeps its files for the next start (the one the updater makes) and
    says so outside the page (this process ends at once). Returns the words said."""
    import app.update_helper as update_helper
    if paths:
        queue_opens(paths)
    text = busy_note(bool(paths))
    update_helper.show_note(text, update_helper.ui_lang())
    return text


def _opens_path() -> str:
    return os.path.join(updates_dir(), OPENS_NAME)


def queue_opens(paths: List[str]) -> None:
    """Files to open at the next start (added to those already waiting)."""
    have = [p for p in _read_opens() if p not in paths]
    try:
        os.makedirs(updates_dir(), exist_ok=True)
        tmp = "%s.%d.tmp" % (_opens_path(), os.getpid())
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"paths": have + list(paths), "at": time.time()}, f)
        os.replace(tmp, _opens_path())
    except OSError:
        log.warning("the files to open after the update could not be kept", exc_info=True)


def _read_opens() -> List[str]:
    try:
        with open(_opens_path(), encoding="utf-8") as f:
            o = json.load(f)
        if time.time() - float(o.get("at") or 0) > OPENS_AGE:
            return []
        return [p for p in o.get("paths") or [] if isinstance(p, str) and p]
    except (OSError, ValueError, TypeError, AttributeError):
        return []


def take_opens() -> List[str]:
    """run.py, at a start that goes on: the files a start during the update was given (then forgotten)."""
    if not os.path.exists(_opens_path()):
        return []
    paths = _read_opens()
    try:
        os.remove(_opens_path())
    except OSError:
        pass
    return paths


def _app_running() -> bool:
    """This user's app runs already (push.json names a live process)."""
    import app.update_helper as update_helper
    from app import push
    try:
        with open(push.PUSH_FILE, encoding="utf-8") as f:
            pid = int(json.load(f).get("pid") or 0)
    except (OSError, ValueError, TypeError, AttributeError):
        return False
    return pid != os.getpid() and update_helper._pid_alive(pid)


# ------------------------------------------------------------------ Try again (a failed or a pending update)

def prepare_retry(version: str) -> Dict[str, Any]:
    """The kept package of a failed (or pending) update becomes the offer again: the page then runs Update now with it
    (fetch finds the file complete and uses it, apply starts the helper). The message and the pending record go - this
    try replaces them."""
    global _last
    import app.update_helper as update_helper
    _refuse_when_off()
    kind = install_kind()
    # SEC: never an older (or the same) version's kept file - Try again is not a way to go back
    path = kept_package(version, kind) if kind in UPDATING and version_tuple(version) and newer(version, __version__) \
        else None
    if not path:
        raise UpdatesError("The file of version %s is no longer kept on this computer: check for updates again." % version)
    o = {"version": version, "source": "folder", "file": os.path.basename(path), "size": os.path.getsize(path),
         "required": False, "notes": None, "path": path, "pipCommand": None, "skipped": False}
    if signed_mode():                   # SEC2: the kept file is checked against the signed latest.json kept with it
        e = kept_signed(version, path)
        if e is None or e["size"] != o["size"]:
            raise UpdatesError("The kept file of version %s has no valid release signature record: check for updates "
                               "again." % version)
        o.update(sha256=e["sha256"], signed=True, manifest=e["manifest"], sig=e["sig"])
    with _lock:
        _last = o
    update_helper.clear_pending(updates_dir())
    try:
        os.remove(message_path())
    except OSError:
        pass
    return _public(o) or {}


def cleanup_old() -> None:
    """After a good update: the helper (portable kinds) or update.ps1 (the installer's backup) left the previous
    version as <app_dir>.old - removed now that this one runs."""
    import app.update_helper as update_helper
    # U1: never while a journal is there - an update that still runs (another try, the installer's Setup) or one an
    # interruption left needs its copy; its own end removes it, or the next start after it
    if update_helper.read_journal(updates_dir()):
        return
    m = read_message()
    if not m or not m["ok"] or m["version"] != __version__:
        return
    old = app_dir().rstrip("\\/") + ".old"
    if os.path.isdir(old):
        log.info("removing the previous version %s", old)
        shutil.rmtree(old, ignore_errors=True)


def cleanup_new() -> None:
    """A package the app extracted beside its folder (<app_dir>.new) for an update that did not run (Cancel at the
    unsaved-work question, the app closed) - not one a pending update waits with."""
    if _pretended():
        return
    import app.update_helper as update_helper
    if update_helper.read_journal(updates_dir()):       # SEC2: an interrupted swap may still need it
        return
    new = app_dir().rstrip("\\/") + ".new"
    p = update_helper_pending()
    if p and _same_path(p.get("extracted") or "", new):
        return
    gone = []
    with _lock:                         # a fetch that starts extracting now waits for the renames (quick), not the removal
        if _extracted or _extracting:
            return
        for d in (new + ".part", new):
            if os.path.isdir(d):
                tmp = "%s.del-%d" % (d, os.getpid())
                try:
                    os.rename(d, tmp)
                    gone.append(tmp)
                except OSError:
                    log.info("the unused extracted update %s could not be moved away", d, exc_info=True)
    for d in gone:
        log.info("removing the unused extracted update %s", d)
        shutil.rmtree(d, ignore_errors=True)


def _same_path(a: str, b: str) -> bool:
    return bool(a) and os.path.normcase(os.path.abspath(a)).rstrip("\\/") == os.path.normcase(os.path.abspath(b)).rstrip("\\/")


PART_AGE = 24 * 3600.0              # a .part older than this was left by a copy that never finished
HELPER_AGE = 3600.0                 # no helper runs this long: its copies are left over even without a message
HELPER_WAIT = 20.0                  # the helper writes its message ~8 s (PROBE) after it started this process


def _helper_dir() -> str:
    return os.path.join(updates_dir(), "helper")


def helper_finishing() -> bool:
    """An update's helper started this version moments ago and has not written its message yet (it does ~8 s later):
    the page reads the state again shortly to say *updated to …* at this start. Only local stats."""
    try:
        return not os.path.exists(message_path()) and time.time() - os.path.getmtime(_helper_dir()) < HELPER_WAIT * 3
    except OSError:
        return False


def _wait_for_message() -> None:
    """The helper starts this version first and writes last-update.json a few seconds later: while its fresh copies
    are there without a message, wait for it (so .old and the helper go at this start, not the next)."""
    h = _helper_dir()
    t_end = time.monotonic() + HELPER_WAIT
    while time.monotonic() < t_end:
        try:
            if os.path.exists(message_path()) or time.time() - os.path.getmtime(h) > HELPER_AGE:
                return
        except OSError:                 # no helper folder: no update just ran
            return
        time.sleep(0.5)


def cleanup_downloads(now: Optional[float] = None) -> None:
    """Only inside ~/.signalviewer/updates/: the fetched packages of versions not newer than this one, a newer version's
    package after KEEP_DAYS (unless an update waits with it: pending.json, or fetched in this process), `.part` files
    older than a day, and the helper's copies once the helper is done (its message is there, or the copies are old).
    last-update.json stays until it is dismissed."""
    root = os.path.realpath(updates_dir())
    now = time.time() if now is None else now
    try:
        names = os.listdir(root)
    except OSError:
        return

    def remove(p: str) -> None:
        log.info("removing the old update files %s", p)
        if os.path.isdir(p):
            shutil.rmtree(p, ignore_errors=True)
        else:
            try:
                os.remove(p)
            except OSError:
                pass
    pend = update_helper_pending()
    import app.update_helper as update_helper
    swapping = update_helper.read_journal(root) is not None      # SEC2: its scripts and copies settle it
    for n in names:
        p = os.path.join(root, n)
        if os.path.islink(p) or os.path.dirname(os.path.realpath(p)) != root:
            continue                    # never anything outside the updates folder
        try:
            if n == "helper" and os.path.isdir(p):
                if not swapping and (os.path.exists(message_path()) or now - os.path.getmtime(p) > HELPER_AGE):
                    remove(p)
                continue
            if not os.path.isdir(p) or version_tuple(n) is None or n != n.strip():
                continue
            with _lock:
                waiting = n in _fetched
            if not waiting and not newer(n, __version__):
                remove(p)
                continue
            if not waiting and not (pend and pend["version"] == n) and \
                    now - max([os.path.getmtime(p)] + [os.path.getmtime(os.path.join(p, f)) for f in os.listdir(p)]) \
                    > KEEP_DAYS * 24 * 3600:
                remove(p)               # fetched, never installed (a failed update nobody tried again): a week is enough
                continue
            for f in os.listdir(p):     # a newer version's folder: only its abandoned partial copies
                fp = os.path.join(p, f)
                if f.endswith(".part") and os.path.isfile(fp) and not os.path.islink(fp) \
                        and now - os.path.getmtime(fp) > PART_AGE:
                    remove(fp)
        except OSError:
            log.info("old update files in %s could not be checked", p, exc_info=True)


def _after_start() -> None:
    """The background work of the first state call: wait for a just-finished update's message, remove the previous
    version's folder and the old downloads."""
    try:
        _work_out_admin()
        _wait_for_message()
        if install_kind() in UPDATING:
            cleanup_old()
        if install_kind() in PORTABLE:
            cleanup_new()
        cleanup_downloads()
    except Exception:                   # housekeeping: never in the way of the app
        log.warning("the updates cleanup failed", exc_info=True)


def _start_cleanup() -> None:
    global _cleanup_started
    with _lock:
        if _cleanup_started:
            return
        _cleanup_started = True
    threading.Thread(target=_after_start, daemon=True, name="updates-cleanup").start()


# ------------------------------------------------------------------ state

def _allowed(o: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """SEC: an online offer only while looking online is chosen and the network is allowed - one kept from before
    *Never use the network* / SV_OFFLINE (or a change of the choice) is neither shown nor downloaded."""
    if o and o.get("source") == "online" and o.get("file") and \
            (settings()["mode"] != "folder+online" or not network_allowed()):
        return None
    return o


def _public(o: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not o:
        return None
    keys = ("version", "source", "file", "size", "required", "notes", "pipCommand", "skipped")
    out = {k: o.get(k) for k in keys}
    out["signed"] = bool(o.get("signed"))       # SEC2: its latest.json carried a valid release signature
    admin = bool(_needs_admin) and not o.get("pipCommand")      # one read of a global (callers may hold _lock)
    # UPp: an install this user cannot update (for all users, in Program Files) says so at the offer, with the file
    # to run by hand: the folder's copy, or the release page online
    out["needsAdmin"] = admin
    out["adminPath"] = (o.get("path") or o.get("notes") or None) if admin else None
    return out


def state() -> Dict[str, Any]:
    """Only kept values: never lists or stats the updates folder (the suggested folder is found in the background)."""
    _start_cleanup()
    _kick_suggested()
    ui = prefs.ui_settings()
    reason = no_updates_reason()
    online = network_allowed()
    st = settings()
    if not reason and st["mode"] != "off":
        _restore()
    with _lock:
        kept = _last
    offer = _public(_allowed(kept)) if not reason and st["mode"] != "off" else None
    last = ui.get("updatesLastCheck")
    problem = ui.get("updatesFolderProblem")
    return {"kind": install_kind(), "version": __version__, "settings": st,
            "asked": ui.get("updatesAsked") is True, "suggestedFolder": suggested_now(),
            "onlineAllowed": online,
            "onlineReason": "offlineForced" if offline_forced() else ("" if online else "offlineOnly"),
            "noUpdates": bool(reason), "noUpdatesReason": reason, "offer": offer, "skipped": _skipped(),
            "message": _message_for_page(), "updating": helper_finishing(), "pending": pending_state(),
            "lastCheck": _num(last), "failures": _fails(), "failuresWeekly": FAILS_LONG,
            "nextCheck": next_check() if not reason and st["mode"] != "off" else None, "signature": "required" if signed_mode() else "none",
            "folderProblem": problem if problem in PROBLEMS and _kept_is_current() else None}


def _num(v: Any) -> Optional[float]:
    """A number from ui_settings.json (hand-edited: anything else is None)."""
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


# ------------------------------------------------------------------ the kept result (ui_settings.json)

def _restore() -> None:
    """Once per process: the offer the last scan found, read back from ui_settings (no scan). Not when it is not newer
    than this version, was skipped, or was found for another kind of install."""
    global _restored, _last, _why
    with _lock:
        if _restored:
            return
        _restored = True
        if _last is not None:
            return
    # SEC: only the user's own file (the app wrote it) - never a lab's settings.json, which gives defaults for choices
    o = prefs._read(prefs.UI_SETTINGS, {}).get("updatesLastOffer")
    if not isinstance(o, dict) or o.get("kind") != install_kind() or o.get("source") not in ("folder", "online"):
        return
    if not _kept_is_current():
        return
    v = o.get("version")
    if not isinstance(v, str) or not newer(v, __version__) or v == _skipped() or not isinstance(o.get("file"), str):
        return
    need = ("path",) if o["source"] == "folder" else ("url", "sha256") if o["file"] else ()
    if not all(isinstance(o.get(k), str) and o.get(k) for k in need):
        return
    if o["source"] == "folder" and not _kept_path_ok(o["path"], v):
        log.warning("the kept offer names a file outside the updates folder or of another version: dropped")
        return
    if o["source"] == "online" and o["file"] and (not _url_allowed(o["url"]) or version_of(install_kind(), o["file"]) != v):
        return
    if signed_mode() and not _signed_ok(o):
        return
    o = dict(o)
    o.pop("kind", None)
    o["skipped"] = False
    with _lock:
        if _last is None:
            _last, _why = o, {"folder": "cached", "online": "cached"}


def _signed_ok(o: Dict[str, Any]) -> bool:
    """SEC2: an offer's own signed latest.json lists exactly its file, size and sha256 (pip: its version)."""
    e = signed_entry(o.get("manifest"), o.get("sig"), install_kind(), str(o.get("file") or ""))
    if e is None or e["version"] != o.get("version"):
        return False
    return install_kind() == "pip" or (e["sha256"] == o.get("sha256") and e["size"] == o.get("size"))


def _save_signed(version: str, o: Dict[str, Any]) -> None:
    """The signed latest.json beside the fetched package: Try again and a pending update check the kept file
    against it later (in another process)."""
    if not o.get("signed"):
        return
    d = os.path.join(updates_dir(), version)
    for name, text in (("latest.json", o["manifest"]), (update_key.SIG_NAME, o["sig"] + "\n")):
        with open(os.path.join(d, name), "w", encoding="utf-8", newline="") as f:
            f.write(text)


def kept_signed(version: str, path: str) -> Optional[Dict[str, Any]]:
    """The signed entry of a kept package (its saved latest.json + .sig), or None."""
    d = os.path.join(updates_dir(), version)
    try:
        with open(os.path.join(d, "latest.json"), encoding="utf-8", newline="") as f:
            manifest = f.read()
        with open(os.path.join(d, update_key.SIG_NAME), encoding="utf-8") as f:
            sig_text = f.read().strip()
    except OSError:
        return None
    e = signed_entry(manifest, sig_text, install_kind(), os.path.basename(path))
    if e is None or e["version"] != version:
        return None
    return dict(e, manifest=manifest, sig=sig_text)


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(CHUNK), b""):
            h.update(b)
    return h.hexdigest()


def _kept_path_ok(path: str, version: str) -> bool:
    """A kept folder offer: a release file of that version directly in the folder chosen now (no stat: the folder
    may be a share that does not answer)."""
    folder = settings()["folder"]
    return bool(folder) and _same_path(os.path.dirname(path), folder) and version_of(install_kind(), path) == version


def _checked_for() -> str:
    """What the kept result was found for: the mode and the folder (a lab's settings.json can change them without
    POST /settings - a moved share must not inherit the old one's offer or back-off)."""
    st = settings()
    return "%s|%s" % (st["mode"], st["folder"])


def _kept_is_current() -> bool:
    v = prefs.ui_settings().get("updatesLastFor")
    return not isinstance(v, str) or v == _checked_for()        # absent (older files): taken as current


def _fails() -> int:
    """The folder's failed checks in a row (missing / unreachable) for the current choice."""
    return int(_num(prefs.ui_settings().get("updatesFolderFails")) or 0) if _kept_is_current() else 0


def next_check() -> Optional[float]:
    """When the next automatic check is due (a day after the last, a week after FAILS_LONG failures in a row);
    None before the first check (it runs at the next start)."""
    last = _num(prefs.ui_settings().get("updatesLastCheck"))
    if last is None or not _kept_is_current():
        return None
    return last + (EVERY_AFTER_FAILS if _fails() >= FAILS_LONG else EVERY)


def _auto_due(now: Optional[float] = None) -> bool:
    ui = prefs.ui_settings()
    last = _num(ui.get("updatesLastCheck"))
    if last is None or not _kept_is_current():
        return True
    fails = _num(ui.get("updatesFolderFails")) or 0
    now = time.time() if now is None else now
    if last > now + 60:                 # a clock put back: check rather than wait for weeks
        return True
    return now - last >= (EVERY_AFTER_FAILS if fails >= FAILS_LONG else EVERY)


def _problem(why: str) -> Optional[str]:
    if why == "folder not found":
        return "missing"
    if why.startswith("folder unreadable") or why == "folder unreachable":
        return "unreachable"
    if why == "no package of this kind":
        return "empty"
    if why.startswith(UNUSABLE):
        return "unusable"
    if why.startswith(MISMATCH):
        return "mismatch"
    if why.startswith(UNSIGNED):
        return "unsigned"
    if why.startswith(BADSIG):
        return "badsig"
    if why == "no complete newer file":
        return "incomplete"
    return None


def _keep(best: Optional[Dict[str, Any]], why: Dict[str, str], kind: str, st: Dict[str, Any]) -> None:
    """The scan's time and result, and the folder's failures in a row (missing / unreachable; a success resets)."""
    problem = _problem(why["folder"])
    ui = prefs.ui_settings()
    same = ui.get("updatesLastFor") in (None, "%s|%s" % (st["mode"], st["folder"]))
    fails = int(_num(ui.get("updatesFolderFails")) or 0) if same else 0
    fails = fails + 1 if problem in ("missing", "unreachable") else 0
    kept = None
    if best is not None:
        kept = {k: v for k, v in best.items() if k != "skipped"}
        kept["kind"] = kind
    try:
        prefs.update_ui_settings({"updatesLastCheck": time.time(), "updatesLastOffer": kept,
                                  "updatesFolderFails": fails or None, "updatesFolderProblem": problem,
                                  "updatesLastFor": "%s|%s" % (st["mode"], st["folder"])})
    except (OSError, ValueError):
        log.warning("the updates check's result could not be saved", exc_info=True)


# ------------------------------------------------------------------ is a file complete?

UNUSABLE = "newer file cannot be read"     # why.folder's start: a complete package packed in a way py7zr cannot unpack
MISMATCH = "newer file does not match latest.json"    # SEC: why.folder's start: a file that is not the release's
UNSIGNED = "no signed latest.json for the newer file"   # SEC2: signed mode - latest.json + .sig of that release missing
BADSIG = "latest.json signature is not valid"           # SEC2: signed mode - not signed by a key this copy carries


def signed_mode() -> bool:
    """SEC2: this copy carries a release public key - it installs only releases whose latest.json is signed."""
    return bool(update_key.public_keys())


def signed_entry(manifest: Any, sig: Any, kind: str, file: str) -> Optional[Dict[str, Any]]:
    """{version, sha256, size} of `file` when `manifest` (latest.json's exact text) carries a valid signature `sig` by
    one of this copy's keys and lists that file for this kind of install (pip: only the version); else None."""
    if not isinstance(manifest, str) or not isinstance(sig, str) or not update_key.verify(manifest.encode("utf-8"), sig):
        return None
    try:
        data = json.loads(manifest)
        v = data.get("version")
        if not isinstance(v, str) or version_tuple(v) is None:
            return None
        if kind == "pip":
            return {"version": v.strip().lstrip("v"), "sha256": None, "size": None}
        for p in (data.get("packages") or {}).values():
            if isinstance(p, dict) and isinstance(p.get("file"), str) and p["file"].lower() == file.lower() \
                    and version_of(kind, p["file"]) == v.strip().lstrip("v") and isinstance(p.get("sha256"), str) \
                    and isinstance(p.get("size"), int):
                return {"version": v.strip().lstrip("v"), "sha256": p["sha256"].lower(), "size": p["size"]}
    except (ValueError, AttributeError):
        return None
    return None


class Unusable(Exception):
    """A complete archive this app cannot unpack (a .7z made with 7-Zip's BCJ2 / ARM64 filter): waiting does not help."""


def _7z_methods_ok(a: Any) -> None:
    """Every folder (solid block) of an open py7zr archive has a decoder py7zr supports - read from the header only:
    getnames() alone passes a .7z whose executables were packed with BCJ2 (BF: 1.57's packages), which then fails at
    extraction, after the copy. Builds each block's decompressor (no data is read); raises Unusable."""
    from py7zr.exceptions import UnsupportedCompressionMethodError
    streams = getattr(getattr(a, "header", None), "main_streams", None)
    folders = streams.unpackinfo.folders if streams is not None else []
    for f in folders:
        if not hasattr(f, "get_decompressor"):   # another py7zr layout: listing it is the check, as before
            return
        try:
            f.get_decompressor(0, reset=True)
        except UnsupportedCompressionMethodError as e:
            why = str(e.args[-1] if e.args else e).split(". ")[0]      # "BCJ2 filter is not supported by py7zr"
            raise Unusable("packed with a method this app cannot unpack (%s)" % why) from None
        finally:
            f.decompressor = None       # built only to be checked: extraction makes its own


def archive_problem(path: str, name: Optional[str] = None) -> Optional[str]:
    """None when the package is complete and usable; else why not. A .zip / .7z lists its contents (a .7z also has
    only methods this app can unpack: Unusable); an .exe starts as one (Inno Setup checks itself when it runs). `name`:
    the file's real name when `path` is a temporary one (the kind goes by the extension)."""
    low = (name or path).lower()
    try:
        if low.endswith(".zip"):
            with zipfile.ZipFile(path) as z:
                return None if z.namelist() else "empty archive"
        if low.endswith(".7z"):
            try:
                import py7zr
            except ImportError:
                log.warning("py7zr is not installed: %s cannot be checked", path)
                return "py7zr is not installed"
            with py7zr.SevenZipFile(path, "r") as a:
                if not a.getnames():
                    return "empty archive"
                _7z_methods_ok(a)
                return None
        if low.endswith(".exe"):
            with open(path, "rb") as f:
                return None if f.read(2) == b"MZ" else "not a program"
    except Unusable:
        raise
    except Exception as e:              # a damaged or half-copied archive: not offered (yet)
        log.info("%s does not open as a complete package", path, exc_info=True)
        return "does not open (%s)" % type(e).__name__
    return "not a package"


def archive_ok(path: str, name: Optional[str] = None) -> bool:
    """archive_problem() found nothing; an unusable archive is logged with its reason and is not ok."""
    try:
        return archive_problem(path, name) is None
    except Unusable as e:
        log.warning("%s is not offered: %s", name or path, e)
        return False


def folder_sums(folder: str, names: List[str]) -> Dict[str, Tuple[str, int]]:
    """SEC: the release's own latest.json copied into the folder beside its files (optional): file name (lower case)
    -> (sha256, size) of every package it lists. A folder copy that it names must match it (size here, sha256 at
    fetch). Missing, unreadable or broken: {} (the folder is then trusted as it is - said in Settings and the docs)."""
    n = next((x for x in names if x.lower() == "latest.json"), None)
    if n is None:
        return {}
    try:
        with open(os.path.join(folder, n), "rb") as f:
            data = json.loads(f.read(256 * 1024).decode("utf-8"))
        pkgs = data.get("packages") if isinstance(data, dict) else None
        out: Dict[str, Tuple[str, int]] = {}
        for p in (pkgs.values() if isinstance(pkgs, dict) else []):
            if not isinstance(p, dict):
                continue
            f_, sha, size = p.get("file"), p.get("sha256"), p.get("size")
            if isinstance(f_, str) and isinstance(sha, str) and re.fullmatch(r"[0-9a-fA-F]{64}", sha) \
                    and isinstance(size, int) and not isinstance(size, bool):
                out[f_.lower()] = (sha.lower(), size)
        return out
    except (OSError, ValueError, AttributeError):
        log.warning("updates folder: %s could not be read - the files are not checked against it", n, exc_info=True)
        return {}


def _folder_signed(folder: str, names: List[str]) -> Tuple[Optional[str], Optional[str]]:
    """latest.json's exact text and latest.json.sig in the folder (either may be None)."""
    def read(want: str, limit: int) -> Optional[str]:
        n = next((x for x in names if x.lower() == want), None)
        if n is None:
            return None
        try:
            with open(os.path.join(folder, n), "rb") as f:
                return f.read(limit).decode("utf-8")
        except (OSError, UnicodeDecodeError):
            return None
    return read("latest.json", 256 * 1024), read(update_key.SIG_NAME, 4096)


def _folder_text(folder: str, names: List[str]) -> Optional[str]:
    return _folder_signed(folder, names)[0]


def _manifest_required(manifest: Optional[str], version: str) -> bool:
    """latest.json (its text) is of `version` and says `"required": true`."""
    try:
        d = json.loads(manifest or "")
    except ValueError:
        return False
    return isinstance(d, dict) and str(d.get("version") or "").strip().lstrip("v") == version and d.get("required") is True


def scan_folder(folder: str, kind: str, above: str = __version__,
                settle: Optional[float] = None) -> Tuple[Optional[Dict[str, Any]], str]:
    """The highest complete package newer than `above` in the folder: (offer, why)."""
    if not folder:
        return None, "no folder set"
    if not os.path.isdir(folder):
        return None, "folder not found"
    try:
        names = os.listdir(folder)
    except OSError as e:
        return None, "folder unreadable: %s" % e
    if not any(version_of(kind, n) for n in names):
        return None, "no package of this kind"
    found = []
    for n in names:
        v = version_of(kind, n)
        p = os.path.join(folder, n)
        if v and newer(v, above) and os.path.isfile(p):
            found.append((version_tuple(v), _rank(n), v, p))
    if not found:
        return None, "no newer file"
    found.sort(reverse=True)

    def sig(p: str):
        try:
            st = os.stat(p)
            return st.st_size, st.st_mtime
        except OSError:
            return None
    before = {p: sig(p) for _t, _r, _v, p in found}
    wait = _settle() if settle is None else settle
    if wait > 0:
        time.sleep(wait)                # a file still being copied grows meanwhile: not offered yet
    unusable = None
    signed = signed_mode()
    sums = folder_sums(folder, names) if kind != "pip" and not signed else {}
    mismatch = None
    if signed:                          # SEC2: only what the signed latest.json beside the files lists
        manifest, sig_text = _folder_signed(folder, names)
        if manifest is None or sig_text is None:
            return None, "%s (latest.json and %s are not both in the folder)" % (UNSIGNED, update_key.SIG_NAME)
        if not update_key.verify(manifest.encode("utf-8"), sig_text):
            log.warning("updates folder: %s does not carry a valid signature - nothing is offered from it", folder)
            return None, BADSIG
        try:
            mv = json.loads(manifest).get("version")
        except (ValueError, AttributeError):
            mv = None
        if not any(v == str(mv).strip().lstrip("v") for _t, _r, v, _p in found):
            return None, "%s (the folder's latest.json is version %s)" % (UNSIGNED, mv)
    for _t, _r, v, p in found:
        s = sig(p)
        if s is None or s != before[p]:
            continue
        ent = None
        if signed:
            ent = signed_entry(manifest, sig_text, kind, os.path.basename(p))
            if ent is None or ent["version"] != v or (ent["size"] is not None and ent["size"] != s[0]):
                log.warning("updates folder: %s is not offered: not the file the signed latest.json lists", p)
                mismatch = mismatch or "%s: %s" % (MISMATCH, os.path.basename(p))
                continue
        want = (ent["sha256"], ent["size"]) if ent is not None and ent["sha256"] else sums.get(os.path.basename(p).lower())
        if want is not None and want[1] != s[0]:      # SEC: not the file the release's latest.json describes
            log.warning("updates folder: %s is not offered: %d bytes, latest.json says %d", p, s[0], want[1])
            mismatch = mismatch or "%s: %s" % (MISMATCH, os.path.basename(p))
            continue
        if kind != "pip":
            try:
                if archive_problem(p) is not None:
                    continue
            except Unusable as e:       # complete but unreadable: said (log, Settings), never offered; an older one may be
                log.warning("updates folder: %s is not offered: %s", p, e)
                unusable = unusable or "%s: %s: %s" % (UNUSABLE, os.path.basename(p), e)
                continue
        # FINB: a required version from the folder too - only from a latest.json this copy trusts for this very file
        # (signed, or - no key built in - one that lists the file with its size; its sha256 is checked at fetch)
        req = want is not None and _manifest_required(manifest if signed else _folder_text(folder, names), v)
        o = {"version": v, "source": "folder", "file": os.path.basename(p), "size": s[0], "required": req,
             "notes": None, "path": p}
        if want is not None:
            o["sha256"] = want[0]       # fetch checks the copy against it
        if signed:
            o.update(signed=True, manifest=manifest, sig=(sig_text or "").strip())
        return o, "ok"
    return None, unusable or mismatch or "no complete newer file"


# ------------------------------------------------------------------ online

LOOPBACK = ("127.0.0.1", "localhost", "::1")


def latest_url() -> Tuple[str, bool]:
    """(the latest.json URL, whether it is the test override). SEC: the override is https, or plain http to this
    computer only (the tests' stand-in) - a stray SV_UPDATES_URL never makes the app download a program over plain
    http from another machine; anything else is ignored and GitHub is used."""
    env = os.environ.get("SV_UPDATES_URL", "").strip()
    if env:
        u = urllib.parse.urlparse(env)
        if u.scheme == "https" or (u.scheme == "http" and (u.hostname or "").lower() in LOOPBACK):
            return env, True
        log.warning("SV_UPDATES_URL is ignored: only https, or http to 127.0.0.1, is allowed (%s)", env[:200])
    return LATEST_URL, False


def _url_allowed(url: str) -> bool:
    u = urllib.parse.urlparse(url)
    base, test = latest_url()
    if test:
        b = urllib.parse.urlparse(base)
        if u.scheme == b.scheme and u.netloc == b.netloc:
            return True
    host = (u.hostname or "").lower()
    return u.scheme == "https" and host in TRUSTED_HOSTS


class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _url_allowed(newurl):
            raise urllib.error.URLError("redirect to an untrusted address: %s" % newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(url: str, timeout: float):
    if not _url_allowed(url):
        raise urllib.error.URLError("not an allowed address: %s" % url)
    opener = urllib.request.build_opener(_Redirects)
    req = urllib.request.Request(url, headers={"User-Agent": "SignalViewer/%s" % __version__})
    return opener.open(req, timeout=timeout)


def parse_latest(data: Any, kind: str, url: str) -> Dict[str, Any]:
    """latest.json -> an offer (with url / sha256); ValueError says which field is missing or broken."""
    if not isinstance(data, dict):
        raise ValueError("latest.json: not an object")
    v = data.get("version")
    if not isinstance(v, str) or version_tuple(v) is None:
        raise ValueError("latest.json: missing version")
    required = data.get("required", False)
    if not isinstance(required, bool):
        raise ValueError("latest.json: broken required")
    notes = data.get("notes")
    notes = notes if isinstance(notes, str) and notes.startswith("https://") else None
    offer: Dict[str, Any] = {"version": v.strip().lstrip("v"), "source": "online", "file": "", "size": None,
                             "required": required, "notes": notes}
    if kind == "pip":
        return offer                    # only the version: the notice shows the pip command
    pkgs = data.get("packages")
    if not isinstance(pkgs, dict):
        raise ValueError("latest.json: missing packages")
    keys = manual_keys(kind) if kind in MANUAL else [kind]
    p = next((pkgs[k] for k in keys if isinstance(pkgs.get(k), dict)), None)
    if not isinstance(p, dict):
        raise ValueError("latest.json: no package for %s" % kind)
    f, sha, size = p.get("file"), p.get("sha256"), p.get("size")
    if not isinstance(f, str) or not f or "/" in f or "\\" in f or f.startswith("."):
        raise ValueError("latest.json: missing file")
    if version_of(kind, f) is None:
        raise ValueError("latest.json: file name %s is not a %s package" % (f, kind))
    if version_of(kind, f) != offer["version"]:          # SEC: an older file offered under a newer number
        raise ValueError("latest.json: file %s is not version %s" % (f, offer["version"]))
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", sha):
        raise ValueError("latest.json: missing sha256")
    if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
        raise ValueError("latest.json: missing size")
    offer.update(file=f, size=size, sha256=sha.lower(), url=urllib.parse.urljoin(url, urllib.parse.quote(f)))
    return offer


def check_online(kind: str, above: str = __version__) -> Tuple[Optional[Dict[str, Any]], str]:
    url, _test = latest_url()
    sig_text = None
    try:
        with _open(url, TIMEOUT) as r:
            raw = r.read(256 * 1024)
        data = json.loads(raw.decode("utf-8"))
        if signed_mode():               # SEC2: latest.json.sig beside it, by a key this copy carries
            try:
                with _open(urllib.parse.urljoin(url, update_key.SIG_NAME), TIMEOUT) as r:
                    sig_text = r.read(4096).decode("ascii", "replace").strip()
            except (OSError, ValueError) as e:
                return None, "latest.json: no signature (%s)" % (str(e) or e.__class__.__name__)[:150]
            if not update_key.verify(raw, sig_text):
                return None, "latest.json: " + BADSIG
    except (OSError, ValueError) as e:
        if "timed out" in str(e).lower():
            return None, "timeout"
        return None, "latest.json: %s" % (e.__class__.__name__ if not str(e) else str(e))[:200]
    try:
        offer = parse_latest(data, kind, url)
    except ValueError as e:
        return None, str(e)
    if sig_text is not None:
        offer.update(signed=True, manifest=raw.decode("utf-8"), sig=sig_text)
    if not newer(offer["version"], above):
        return None, "no newer version"
    return offer, "ok"


# ------------------------------------------------------------------ the check

def _gate() -> Optional[Dict[str, Any]]:
    reason = no_updates_reason()
    if reason:
        return {"offer": None, "why": {"folder": "no updates (%s)" % reason, "online": "no updates (%s)" % reason}}
    if settings()["mode"] == "off":
        return {"offer": None, "why": {"folder": "off", "online": "off"}}
    return None


def check(manual: bool = False) -> Dict[str, Any]:
    """manual (Check now): scans now and waits (bounded by the timeouts); a skipped version is offered too.
    Automatic: answers at once - the kept result, or `why: "pending"` while a background scan runs. That scan starts
    only when one is due (_auto_due: once a day, once a week after 3 folder failures in a row) and at most once per
    process; the page reads its result from a later check or from state's offer."""
    global _auto_ran, _bg
    g = _gate()
    if g:
        return g
    if manual:
        return _scan(True)
    _restore()
    due = _auto_due()
    with _lock:
        running = _bg is not None and _bg.is_alive()
        start = not running and not _auto_ran and due
        if start:
            _auto_ran = True
            _bg = threading.Thread(target=_auto_scan, daemon=True, name="updates-check-auto")
            _bg.start()
        if running or start:
            return {"offer": None, "why": dict(PENDING)}
        offer = _last if _last and not _last.get("skipped") else None
        why = dict(_why) if _why else {"folder": "not due", "online": "not due"}
    return {"offer": _public(_allowed(offer)), "why": why}


def _auto_scan() -> None:
    wait = _STARTED + _delay() - time.monotonic()
    if wait > 0:
        time.sleep(wait)                # the start itself has no extra disk or network work
    _work_out_admin()
    if _gate() is None:
        _scan(False)


def _scan(manual: bool) -> Dict[str, Any]:
    """Both sources in parallel (online: its socket timeout; the folder: the folder thread's limit); the higher
    version wins."""
    global _last, _why
    kind = install_kind()
    if not _suggested_known:
        _refresh_suggested()
    with _lock:
        gen = _gen
    st = settings()
    why = {"folder": "", "online": ""}
    want_online = st["mode"] == "folder+online"
    if want_online and not network_allowed():
        why["online"] = "offline"
        want_online = False
    elif not want_online:
        why["online"] = "not chosen"
    settle = _settle()
    pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="updates-online")
    try:
        t0 = time.monotonic()
        fo = pool.submit(check_online, kind, __version__) if want_online else None
        offers: List[Dict[str, Any]] = []
        o: Optional[Dict[str, Any]]
        if st["folder"]:
            folder, version = st["folder"], __version__
            ok, r = _bounded(lambda: scan_folder(folder, kind, version, settle), TIMEOUT + settle)
            o, why["folder"] = r if ok else (None, "folder unreachable")
            if o:
                offers.append(o)
        else:
            why["folder"] = "no folder set"
        if fo is not None:
            try:
                o, why["online"] = fo.result(timeout=max(0.1, t0 + TIMEOUT + 0.5 - time.monotonic()))
            except Exception as e:     # a hung connection: this source says nothing
                o, why["online"] = None, "timeout" if e.__class__.__name__ == "TimeoutError" else str(e)[:200]
            if o:
                offers.append(o)
    finally:
        pool.shutdown(wait=False)
    log.info("updates check (%s): folder %s; online %s", "manual" if manual else "automatic", why["folder"],
             why["online"])
    offers, dropped = _cross_check(offers)
    if dropped:
        why["folder"] = "%s: %s (GitHub's)" % (MISMATCH, dropped)
    best = None
    for o in offers:
        if best is None or newer(o["version"], best["version"]):
            best = o
    if best is not None:
        best["pipCommand"] = pip_command() if kind == "pip" else None
        best["skipped"] = best["version"] == _skipped()
    now_st = settings()                 # (takes _lock itself)
    with _lock:
        # the folder or the mode changed while this scan ran: its result is the old folder's - not kept, not counted
        stale = gen != _gen or now_st != st
        if not stale:
            _last, _why = best, dict(why)
            _keep(best, why, kind, st)
    if stale:
        log.info("updates check: the folder or the mode changed meanwhile - this result is dropped")
        return {"offer": None, "why": {"folder": "settings changed", "online": "settings changed"}}
    if best is None or (best["skipped"] and not manual):
        return {"offer": None, "why": why}
    return {"offer": _public(best), "why": why}


def _cross_check(offers: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """SEC: the folder's file and the online release of the same version and name: the folder's copy must be the
    release's (its size now, its sha256 at fetch). A different file in the folder is not offered - the release's own
    is, online."""
    on = next((o for o in offers if o["source"] == "online" and o.get("sha256")), None)
    if on is None:
        return offers, None
    out, dropped = [], None
    for o in offers:
        if o["source"] == "folder" and o["version"] == on["version"] and o["file"].lower() == on["file"].lower():
            if o["size"] != on["size"] or o.get("sha256", on["sha256"]) != on["sha256"]:
                log.warning("updates folder: %s is not the release's file (size or sha256 differ from GitHub's "
                            "latest.json): offered online instead", o.get("path"))
                dropped = o["file"]
                continue
            o = dict(o, sha256=on["sha256"])
        out.append(o)
    return out, dropped


# ------------------------------------------------------------------ fetch

CHUNK = 1 << 20


def _copy(src: Callable[[int], bytes], dest: str, total: Optional[int], report: Callable[[float, str], None],
          phase: str, span: float = 0.95) -> Tuple[int, str]:
    """Stream into `dest`; (bytes, sha256). report() raises when the user cancels. SEC: never more than `total` bytes
    (a server or a file that keeps sending would fill the disk): one byte more is an error."""
    h = hashlib.sha256()
    n = 0
    with open(dest, "wb") as out:
        while True:
            report(span * n / total if total else 0.0, phase)
            b = src(CHUNK if not total else max(1, min(CHUNK, total + 1 - n)))
            if not b:
                break
            if total and n + len(b) > total:
                raise UpdatesError("The file is larger than the %d bytes it was offered with: it was not kept. Check "
                                   "for updates again." % total)
            out.write(b)
            h.update(b)
            n += len(b)
    return n, h.hexdigest()


def fetchable(version: str) -> Dict[str, Any]:
    """The last check's offer when `version` is it and this install can fetch it; UpdatesError otherwise."""
    _refuse_when_off()
    with _lock:
        o = dict(_last) if _last else None
    if not o or o["version"] != version or not newer(version, __version__):
        raise UpdatesError("Version %s is not the one the last check offered: check for updates again." % version)
    if _allowed(o) is None:
        raise UpdatesError("Version %s was found online, and the network is not used now (Settings ▸ Network, or "
                           "Settings ▸ Updates): check for updates again." % version)
    if signed_mode() and install_kind() != "pip" and not _signed_ok(o):
        raise UpdatesError("Version %s does not carry a valid release signature, and this copy installs only signed "
                           "releases: check for updates again." % version)
    kind = install_kind()
    if kind == "pip" or not o.get("file"):
        raise UpdatesError("This install is updated with pip: run `%s`." % pip_command())
    return o


def _refuse_when_off() -> None:
    """SEC: SV_NO_UPDATES (an administrator installs new versions) or a source checkout: nothing is fetched, retried or
    run. (*Do not check* only stops looking: Try again of an update the user already chose still works.)"""
    reason = no_updates_reason()
    if reason:
        raise UpdatesError("Updates are turned off for this copy of Signal Viewer (%s)." %
                           ("SV_NO_UPDATES" if reason == "env" else "a source folder: update it with git"))


def _pretended() -> bool:
    """SV_UPDATES_KIND (tests): the app folder is not a real install's, so its rights say nothing."""
    return bool(os.environ.get("SV_UPDATES_KIND", "").strip())


def needs_admin_now() -> bool:
    """Can this install NOT write where its update goes? The installer kind: its folder or the folder beside it (the
    backup) - Windows then asks for an administrator's approval at Update now; a portable copy: the folder that holds
    it - Update now then fetches the file and says where it is. Writes probe files: only from a background thread
    (the first state's cleanup, the automatic check), never on a request. SV_UPDATES_NEEDS_ADMIN=1 pretends it."""
    kind = install_kind()
    if kind not in UPDATING:
        return False
    if os.environ.get("SV_UPDATES_NEEDS_ADMIN", "").strip() == "1":
        return True
    if _pretended():
        return False
    import app.update_helper as update_helper
    d = app_dir(kind)
    if kind == "windows-x64-installer":
        return os.path.isdir(d) and update_helper.needs_elevation(d)
    parent = os.path.dirname(d.rstrip("\\/"))
    return os.path.isdir(parent) and not update_helper.writable(parent)


def _work_out_admin() -> None:
    global _needs_admin
    if _needs_admin is not None:
        return
    try:
        v = needs_admin_now()
    except Exception:                   # unknown: apply works it out again
        log.warning("whether the app's folder is writable could not be found", exc_info=True)
        v = False
    with _lock:
        _needs_admin = v
    if v:
        log.info("the app's folder is not writable for this user: %s", "Windows asks for an administrator's approval "
                 "at Update now" if install_kind() == "windows-x64-installer" else "Update now fetches the file to install by hand")


def _manual(kind: str) -> bool:
    """Update now fetches the file and says what to do with it: a kind the app cannot replace, or a portable copy in a
    folder this user cannot write to."""
    if kind in MANUAL:
        return True
    if kind not in PORTABLE:
        return False
    v = _needs_admin
    return needs_admin_now() if v is None else v


def _extract_to(kind: str) -> Optional[str]:
    """Where fetch extracts a portable package (<app_dir>.new, beside the app: the helper only renames it), or None
    (not a portable kind, a pretended one, or a folder this user cannot write to). Tests replace this."""
    if kind not in PORTABLE or _pretended() or _manual(kind):
        return None
    return app_dir(kind).rstrip("\\/") + ".new"


def _complete_copy(o: Dict[str, Any], dest: str, report: Callable[[float, str], None]) -> bool:
    """Is the file fetched before (Update now, then Cancel at the unsaved-work prompt; or the app closed) still the
    offered one? Its size (a folder's file: also the file's size there now) and, online, its sha256; and it opens."""
    try:
        size = os.path.getsize(dest)
        if size != o["size"] or (o["source"] == "folder" and size != os.path.getsize(o["path"])):
            return False
    except (OSError, TypeError):
        return False
    report(0.97, "check")
    if o.get("sha256"):                 # online, or a folder file with the release's checksum
        h = hashlib.sha256()
        with open(dest, "rb") as f:
            for b in iter(lambda: f.read(CHUNK), b""):
                h.update(b)
        if h.hexdigest() != o.get("sha256"):
            return False
    return archive_ok(dest)


def fetch(version: str, report: Callable[[float, str], None]) -> Dict[str, Any]:
    """Copy (folder) or download (online) the offered file to ~/.signalviewer/updates/<version>/ and check it; a
    portable package is then extracted beside the app (phase "extract"), so the helper only swaps folders - it cannot
    read a .7z without loading from the app's folder. Any failure (or Stop) deletes what was written."""
    o = fetchable(version)
    kind = install_kind()
    target = _extract_to(kind)
    span = 0.45 if target else 0.95
    folder = os.path.join(updates_dir(), version)
    os.makedirs(folder, exist_ok=True)
    dest = os.path.join(folder, o["file"])
    part = dest + ".part"
    if _complete_copy(o, dest, report):
        log.info("update %s: the copy fetched before is complete, used again (%s)", version, dest)
        with _lock:
            _fetched[version] = dest
        _save_signed(version, o)
        _extract_fetched(version, dest, target, span, report)
        return {"version": version, "path": dest, "size": os.path.getsize(dest)}
    ok = False
    try:
        if o["source"] == "folder":
            try:
                total = os.path.getsize(o["path"])
                f = open(o["path"], "rb")
            except OSError as e:        # the share is offline, or the file was removed since the check
                raise UpdatesError("%s could not be read in the updates folder (%s): check that the folder is "
                                   "reachable and still holds the file, then try again."
                                   % (o["path"], e.strerror or e)) from None
            with f:
                n, sha = _copy(f.read, part, total, report, "copy", span)
            if n != total or n != o["size"]:
                raise UpdatesError("The copy of %s is incomplete (%d of %d bytes): the file in the folder changed "
                                   "while it was copied. Try again in a minute." % (o["file"], n, o["size"]))
            if o.get("sha256") and sha != o["sha256"]:
                raise UpdatesError("%s in the updates folder does not match the release's checksum (sha256): it is "
                                   "not the published file, so it was not kept and nothing was run. Ask whoever looks "
                                   "after the folder to copy the file again from the release page." % o["file"])
        else:
            with _open(o["url"], 30.0) as r:
                n, sha = _copy(r.read, part, o["size"], report, "download", span)
            if n != o["size"]:
                raise UpdatesError("The download of %s is incomplete (%d of %d bytes). Check the network and try "
                                   "again." % (o["file"], n, o["size"]))
            if sha != o["sha256"]:
                raise UpdatesError("The download of %s does not match its checksum (sha256): it was not kept. Try "
                                   "again; if it keeps failing, take the file from the release page." % o["file"])
        report(span + 0.02, "check")
        try:
            bad = archive_problem(part, o["file"])
        except Unusable as e:
            raise UpdatesError("%s is %s: this version cannot install it. Install that version by hand from its "
                               "release page." % (o["file"], e)) from None
        if bad is not None:
            raise UpdatesError("%s does not open as a complete package: it was not kept. Take a fresh copy of the "
                               "file and try again." % o["file"])
        os.replace(part, dest)
        ok = True
    finally:
        if not ok:
            for p in (part, dest):
                try:
                    os.remove(p)
                except OSError:
                    pass
    with _lock:
        _fetched[version] = dest
    _save_signed(version, o)
    _extract_fetched(version, dest, target, span, report)
    return {"version": version, "path": dest, "size": os.path.getsize(dest)}


def _extract_fetched(version: str, package: str, target: Optional[str], span: float,
                     report: Callable[[float, str], None]) -> None:
    """The checked package into `target` (<app_dir>.new) with its progress; one already extracted for this version in
    this process is used again. A package that does not extract is deleted (it is damaged)."""
    global _extracting
    if not target:
        return
    with _lock:
        done = _extracted.get(version)
        if done and done == target and os.path.isdir(target):
            return
        _extracted.pop(version, None)
        _extracting = True
    import app.update_helper as update_helper
    base = span + 0.05
    try:
        report(base, "extract")
        update_helper.extract(package, target, lambda f: report(base + (0.99 - base) * f, "extract"))
    except update_helper.PackageError as e:
        with _lock:
            _fetched.pop(version, None)
        try:
            os.remove(package)
        except OSError:
            pass
        raise UpdatesError("%s could not be extracted (%s): it was not kept. Take a fresh copy of the file and try "
                           "again." % (os.path.basename(package), e)) from None
    except OSError as e:
        raise UpdatesError("The new version could not be extracted beside the app (%s): check the free disk space "
                           "and try again." % (e.strerror or e)) from None
    finally:
        with _lock:
            _extracting = False
    with _lock:
        _extracted[version] = target
    log.info("update %s extracted to %s", version, target)


# ------------------------------------------------------------------ apply

def restart_cmd(kind: str, d: str) -> List[str]:
    if kind == "windows-x64-portable":
        base = [os.path.join(d, "runtime", "pythonw.exe"), os.path.join(d, "app", "run.py")]
    elif kind == "windows-x64-installer":
        base = [os.path.join(d, "SignalViewer.exe")]
    else:
        base = [os.path.join(d, "SignalViewer")]
    return base + option_flags(sys.argv[1:])


def option_flags(argv: List[str]) -> List[str]:
    """The option flags this process was started with (--port takes a value), never the file paths."""
    out: List[str] = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("-"):
            out.append(a)
            if a == "--port" and i + 1 < len(argv):
                out.append(argv[i + 1])
                i += 1
        i += 1
    return out


def apply(version: str) -> Dict[str, Any]:
    _refuse_when_off()
    kind = install_kind()
    if kind == "pip":
        raise UpdatesError("This install is updated with pip: run `%s`, then start Signal Viewer again." % pip_command())
    if kind not in UPDATING + MANUAL:
        raise UpdatesError("This copy of Signal Viewer (%s) is not updated by the app." % kind)
    with _lock:
        path = _fetched.get(version)
        extracted = _extracted.get(version)
    if not path or not os.path.isfile(path):
        raise UpdatesError("Version %s is not ready: choose Update now again to copy it first." % version)
    if _manual(kind):
        # UPl: nothing to replace here - the fetched file is a real local file the notice names (Copy, Open folder)
        log.info("update %s fetched for a manual install (%s): %s", version, kind, path)
        return {"ok": True, "closing": "none", "dryRun": False, "manual": {"path": path, "folder": os.path.dirname(path)}}
    if os.environ.get("SV_UPDATES_NO_APPLY", "").strip() == "1":
        return {"ok": True, "closing": "none", "dryRun": True}
    import app.update_helper as update_helper       # W2's; imported here so the app starts without it
    d = app_dir(kind)
    try:
        update_helper.launch(kind, path, d, os.getpid(), restart_cmd(kind, d), version, __version__,
                             extracted=extracted if extracted and os.path.isdir(extracted) else None)
    except update_helper.UpdateError as e:
        raise UpdatesError(str(e)) from None
    from app.routes import system
    closing = "window" if system.CLOSE_WINDOW else "server"

    def close():
        time.sleep(0.5)                 # the answer reaches the page first
        if closing == "window":
            system.WINDOW_STATE["close_ok"] = True
            for f in list(system.CLOSE_WINDOW):
                threading.Thread(target=f, daemon=True).start()
        else:
            QUIT.set()
    threading.Thread(target=close, daemon=True, name="updates-close").start()
    log.info("update to %s started (%s, %s); closing the %s", version, kind, path, closing)
    return {"ok": True, "closing": closing, "dryRun": False}
