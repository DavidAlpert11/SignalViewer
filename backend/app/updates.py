"""UP1 / UP2: the app finds a newer version of itself and updates (docs/dev/contracts_up_mr.md §1).

Two sources: a folder (a lab's network share holding the release's own files, copied as they are - the version is
read from the file's name) and, only when the user chose it and the network is allowed, the release's `latest.json`
online. Nothing is copied, downloaded or run without the user's *Update now*: check() only looks, fetch() copies the
file to ~/.signalviewer/updates/<version>/ and checks it, apply() starts the helper (app/update_helper.py, W2's) and
closes the app. The folder is only read, never written.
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

log = logging.getLogger("signalviewer").getChild(__name__)

LATEST_URL = "https://github.com/DavidAlpert11/SignalViewer/releases/latest/download/latest.json"
TIMEOUT = 3.0                       # seconds, each source
MODES = ("folder", "folder+online", "off")
KINDS = ("windows-x64-installer", "windows-x64-portable", "linux-x64-portable", "macos-arm64-portable",
         "pip", "source", "unknown")
# the release's file names, as build.yml writes them (case-insensitive)
_V = r"(\d+\.\d+\.\d+)"
NAMES: Dict[str, "re.Pattern[str]"] = {
    "windows-x64-installer": re.compile(r"^SignalViewer-Setup-%s\.exe$" % _V, re.I),
    "windows-x64-portable": re.compile(r"^SignalViewer-%s-Windows-x64-portable\.zip$" % _V, re.I),
    "linux-x64-portable": re.compile(r"^SignalViewer-%s-Linux-x64-portable\.7z$" % _V, re.I),
    "macos-arm64-portable": re.compile(r"^SignalViewer-%s-macOS-arm64-portable\.7z$" % _V, re.I),
}
# online: only GitHub and its download redirect (plain http to 127.0.0.1 only through SV_UPDATES_URL, for tests)
TRUSTED_HOSTS = ("github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")

QUIT = threading.Event()            # browser mode: run.py's loop stops the server when this is set (apply)

_lock = threading.Lock()
_kind: Optional[str] = None
_last: Optional[Dict[str, Any]] = None          # the last check's offer, with what fetch needs (path / url, sha256)
_fetched: Dict[str, str] = {}                   # version -> the checked file in ~/.signalviewer/updates/<version>/
_cleanup_started = False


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


def version_of(kind: str, name: str) -> Optional[str]:
    """The version in a release file's name when the name is one this install can use (pip: any of them)."""
    pats = list(NAMES.values()) if kind == "pip" else [NAMES[kind]] if kind in NAMES else []
    for p in pats:
        m = p.match(os.path.basename(name))
        if m:
            return m.group(1)
    return None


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


def _detect_kind() -> str:
    if getattr(sys, "frozen", False):
        here = os.path.dirname(sys.executable)
        if sys.platform == "win32":
            return "windows-x64-installer" if os.path.isfile(os.path.join(here, "unins000.exe")) else "unknown"
        if sys.platform.startswith("linux"):
            return "linux-x64-portable"
        if sys.platform == "darwin":
            return "macos-arm64-portable"
        return "unknown"
    rd = _run_dir()
    if os.path.basename(rd).lower() == "app" and os.path.isfile(os.path.join(os.path.dirname(rd), "runtime", "python.exe")):
        return "windows-x64-portable"
    if not os.path.isfile(os.path.join(rd, "run.py")):
        return "pip"
    if os.path.isdir(os.path.join(os.path.dirname(rd), "runtime")) or os.path.isdir(os.path.join(rd, "runtime")):
        return "unknown"            # a run.py with a runtime that is not the Windows package's
    return "source"


def app_dir(kind: Optional[str] = None) -> str:
    kind = kind or install_kind()
    if kind == "windows-x64-portable":
        return os.path.dirname(_run_dir())
    return os.path.dirname(sys.executable)


def updates_dir() -> str:
    return os.path.join(prefs.APP_DIR, "updates")


def message_path() -> str:
    return os.path.join(updates_dir(), "last-update.json")


def no_updates_reason() -> str:
    if os.environ.get("SV_NO_UPDATES", "").strip().lower() in ("1", "true", "yes", "on"):
        return "env"
    kind = install_kind()
    return kind if kind in ("source", "unknown") else ""


def pip_command() -> str:
    from svcore.extras import _lite
    return "pip install -U %s" % ("signalviewer-lite" if _lite() else "signalviewer")


# ------------------------------------------------------------------ settings

def _settle() -> float:
    try:
        return max(0.0, float(os.environ.get("SV_UPDATES_SETTLE", "2")))
    except ValueError:
        return 2.0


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


def suggested_folder() -> Optional[str]:
    kind = install_kind()
    src = install_source()
    if src and os.path.isdir(src) and _holds_package(src, kind):
        return src
    env = os.environ.get("SV_UPDATES_DIR", "").strip()
    if env:
        return os.path.abspath(os.path.expanduser(env))
    lab = prefs.lab_dir()
    if lab and os.path.isdir(os.path.join(lab, "updates")):
        return os.path.join(lab, "updates")
    return None


def settings() -> Dict[str, Any]:
    ui = prefs.ui_settings()
    mode = ui.get("updatesMode")
    folder = ui.get("updatesFolder")
    return {"mode": mode if mode in MODES else "folder",
            "folder": folder if isinstance(folder, str) else (suggested_folder() or "")}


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
    if ch:
        prefs.update_ui_settings(ch)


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
        return {"ok": bool(m.get("ok")), "version": str(m.get("version") or ""), "from": str(m.get("from") or ""),
                "kind": m.get("kind") if m.get("kind") in KINDS else "unknown", "message": str(m.get("message") or ""),
                "log": str(m["log"]) if m.get("log") else None, "at": float(m.get("at") or 0)}
    except (TypeError, ValueError):
        return None


def dismiss_message() -> None:
    try:
        os.remove(message_path())
    except FileNotFoundError:
        pass


def cleanup_old() -> None:
    """After a good update: the helper left the previous version as <app_dir>.old - removed now that this one runs."""
    m = read_message()
    if not m or not m["ok"] or m["version"] != __version__:
        return
    old = app_dir().rstrip("\\/") + ".old"
    if os.path.isdir(old):
        log.info("removing the previous version %s", old)
        shutil.rmtree(old, ignore_errors=True)


def _start_cleanup() -> None:
    global _cleanup_started
    with _lock:
        if _cleanup_started:
            return
        _cleanup_started = True
    if install_kind() in ("windows-x64-portable", "linux-x64-portable", "macos-arm64-portable"):
        threading.Thread(target=cleanup_old, daemon=True, name="updates-cleanup").start()


# ------------------------------------------------------------------ state

def _public(o: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not o:
        return None
    keys = ("version", "source", "file", "size", "required", "notes", "pipCommand", "skipped")
    return {k: o.get(k) for k in keys}


def state() -> Dict[str, Any]:
    _start_cleanup()
    ui = prefs.ui_settings()
    reason = no_updates_reason()
    online = network_allowed()
    with _lock:
        offer = _public(_last)
    return {"kind": install_kind(), "version": __version__, "settings": settings(),
            "asked": ui.get("updatesAsked") is True, "suggestedFolder": suggested_folder(),
            "onlineAllowed": online,
            "onlineReason": "offlineForced" if offline_forced() else ("" if online else "offlineOnly"),
            "noUpdates": bool(reason), "noUpdatesReason": reason, "offer": offer, "skipped": _skipped(),
            "message": read_message()}


# ------------------------------------------------------------------ is a file complete?

def archive_ok(path: str, name: Optional[str] = None) -> bool:
    """A .zip / .7z lists its contents; an .exe starts as one (Inno Setup checks itself when it runs). `name`: the
    file's real name when `path` is a temporary one (the kind goes by the extension)."""
    low = (name or path).lower()
    try:
        if low.endswith(".zip"):
            with zipfile.ZipFile(path) as z:
                return bool(z.namelist())
        if low.endswith(".7z"):
            try:
                import py7zr
            except ImportError:
                log.warning("py7zr is not installed: %s cannot be checked", path)
                return False
            with py7zr.SevenZipFile(path, "r") as a:
                return bool(a.getnames())
        if low.endswith(".exe"):
            with open(path, "rb") as f:
                return f.read(2) == b"MZ"
    except Exception:                   # a damaged or half-copied archive: not offered (yet)
        log.info("%s does not open as a complete package", path, exc_info=True)
        return False
    return False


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
    found = []
    for n in names:
        v = version_of(kind, n)
        p = os.path.join(folder, n)
        if v and newer(v, above) and os.path.isfile(p):
            found.append((version_tuple(v), v, p))
    if not found:
        return None, "no newer file"
    found.sort(reverse=True)

    def sig(p: str):
        try:
            st = os.stat(p)
            return st.st_size, st.st_mtime
        except OSError:
            return None
    before = {p: sig(p) for _t, _v, p in found}
    wait = _settle() if settle is None else settle
    if wait > 0:
        time.sleep(wait)                # a file still being copied grows meanwhile: not offered yet
    for _t, v, p in found:
        s = sig(p)
        if s is None or s != before[p]:
            continue
        if kind != "pip" and not archive_ok(p):
            continue
        return {"version": v, "source": "folder", "file": os.path.basename(p), "size": s[0], "required": False,
                "notes": None, "path": p}, "ok"
    return None, "no complete newer file"


# ------------------------------------------------------------------ online

def latest_url() -> Tuple[str, bool]:
    """(the latest.json URL, whether it is the test override)."""
    env = os.environ.get("SV_UPDATES_URL", "").strip()
    return (env, True) if env else (LATEST_URL, False)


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
    p = pkgs.get(kind)
    if not isinstance(p, dict):
        raise ValueError("latest.json: no package for %s" % kind)
    f, sha, size = p.get("file"), p.get("sha256"), p.get("size")
    if not isinstance(f, str) or not f or "/" in f or "\\" in f or f.startswith("."):
        raise ValueError("latest.json: missing file")
    if version_of(kind, f) is None:
        raise ValueError("latest.json: file name %s is not a %s package" % (f, kind))
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", sha):
        raise ValueError("latest.json: missing sha256")
    if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
        raise ValueError("latest.json: missing size")
    offer.update(file=f, size=size, sha256=sha.lower(), url=urllib.parse.urljoin(url, urllib.parse.quote(f)))
    return offer


def check_online(kind: str, above: str = __version__) -> Tuple[Optional[Dict[str, Any]], str]:
    url, _test = latest_url()
    try:
        with _open(url, TIMEOUT) as r:
            raw = r.read(256 * 1024)
        data = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError) as e:
        if "timed out" in str(e).lower():
            return None, "timeout"
        return None, "latest.json: %s" % (e.__class__.__name__ if not str(e) else str(e))[:200]
    try:
        offer = parse_latest(data, kind, url)
    except ValueError as e:
        return None, str(e)
    if not newer(offer["version"], above):
        return None, "no newer version"
    return offer, "ok"


# ------------------------------------------------------------------ the check

def check(manual: bool = False) -> Dict[str, Any]:
    """Both sources in parallel (each its timeout); the higher version wins. A skipped version is offered only when
    the user asked (manual)."""
    global _last
    kind = install_kind()
    why = {"folder": "", "online": ""}
    reason = no_updates_reason()
    if reason:
        why = {"folder": "no updates (%s)" % reason, "online": "no updates (%s)" % reason}
        return {"offer": None, "why": why}
    st = settings()
    if st["mode"] == "off":
        return {"offer": None, "why": {"folder": "off", "online": "off"}}
    want_online = st["mode"] == "folder+online"
    if want_online and not network_allowed():
        why["online"] = "offline"
        want_online = False
    elif not want_online:
        why["online"] = "not chosen"
    settle = _settle()
    pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="updates-check")
    try:
        ff = pool.submit(scan_folder, st["folder"], kind, __version__, settle)
        fo = pool.submit(check_online, kind) if want_online else None
        offers: List[Dict[str, Any]] = []
        deadline = time.monotonic() + TIMEOUT + settle
        for name, fut, extra in (("folder", ff, 0.0), ("online", fo, 0.5)):
            if fut is None:
                continue
            try:
                o, w = fut.result(timeout=max(0.1, deadline - time.monotonic() + extra))
            except Exception as e:     # a folder on a dead share, a hung connection: this source says nothing
                o, w = None, "timeout" if e.__class__.__name__ == "TimeoutError" else str(e)[:200]
            why[name] = w
            if o:
                offers.append(o)
    finally:
        pool.shutdown(wait=False)
    log.info("updates check: folder %s; online %s", why["folder"], why["online"])
    best = None
    for o in offers:
        if best is None or newer(o["version"], best["version"]):
            best = o
    if best is not None:
        best["pipCommand"] = pip_command() if kind == "pip" else None
        best["skipped"] = best["version"] == _skipped()
    with _lock:
        _last = best
    if best is None or (best["skipped"] and not manual):
        return {"offer": None, "why": why}
    return {"offer": _public(best), "why": why}


# ------------------------------------------------------------------ fetch

CHUNK = 1 << 20


def _copy(src: Callable[[int], bytes], dest: str, total: Optional[int], report: Callable[[float, str], None],
          phase: str) -> Tuple[int, str]:
    """Stream into `dest`; (bytes, sha256). report() raises when the user cancels."""
    h = hashlib.sha256()
    n = 0
    with open(dest, "wb") as out:
        while True:
            report(0.95 * n / total if total else 0.0, phase)
            b = src(CHUNK)
            if not b:
                break
            out.write(b)
            h.update(b)
            n += len(b)
    return n, h.hexdigest()


def fetchable(version: str) -> Dict[str, Any]:
    """The last check's offer when `version` is it and this install can fetch it; UpdatesError otherwise."""
    with _lock:
        o = dict(_last) if _last else None
    if not o or o["version"] != version:
        raise UpdatesError("Version %s is not the one the last check offered: check for updates again." % version)
    if install_kind() == "pip" or not o.get("file"):
        raise UpdatesError("This install is updated with pip: run `%s`." % pip_command())
    return o


def fetch(version: str, report: Callable[[float, str], None]) -> Dict[str, Any]:
    """Copy (folder) or download (online) the offered file to ~/.signalviewer/updates/<version>/ and check it.
    Any failure (or Stop) deletes what was written."""
    o = fetchable(version)
    folder = os.path.join(updates_dir(), version)
    os.makedirs(folder, exist_ok=True)
    dest = os.path.join(folder, o["file"])
    part = dest + ".part"
    ok = False
    try:
        if o["source"] == "folder":
            total = os.path.getsize(o["path"])
            with open(o["path"], "rb") as f:
                n, _sha = _copy(f.read, part, total, report, "copy")
            if n != total or n != o["size"]:
                raise UpdatesError("The copy of %s is incomplete (%d of %d bytes): the file in the folder changed "
                                   "while it was copied. Try again in a minute." % (o["file"], n, o["size"]))
        else:
            with _open(o["url"], 30.0) as r:
                n, sha = _copy(r.read, part, o["size"], report, "download")
            if n != o["size"]:
                raise UpdatesError("The download of %s is incomplete (%d of %d bytes). Check the network and try "
                                   "again." % (o["file"], n, o["size"]))
            if sha != o["sha256"]:
                raise UpdatesError("The download of %s does not match its checksum (sha256): it was not kept. Try "
                                   "again; if it keeps failing, take the file from the release page." % o["file"])
        report(0.97, "check")
        if not archive_ok(part, o["file"]):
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
    return {"version": version, "path": dest, "size": os.path.getsize(dest)}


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
    kind = install_kind()
    if kind == "pip":
        raise UpdatesError("This install is updated with pip: run `%s`, then start Signal Viewer again." % pip_command())
    if kind not in NAMES:
        raise UpdatesError("This copy of Signal Viewer (%s) is not updated by the app." % kind)
    with _lock:
        path = _fetched.get(version)
    if not path or not os.path.isfile(path):
        raise UpdatesError("Version %s is not ready: choose Update now again to copy it first." % version)
    if os.environ.get("SV_UPDATES_NO_APPLY", "").strip() == "1":
        return {"ok": True, "closing": "none", "dryRun": True}
    import app.update_helper as update_helper       # W2's; imported here so the app starts without it
    d = app_dir(kind)
    try:
        update_helper.launch(kind, path, d, os.getpid(), restart_cmd(kind, d), version, __version__)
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
