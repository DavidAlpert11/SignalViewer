"""
Signal Viewer - launcher.

Starts the local API server on 127.0.0.1 (free port) and opens the UI:
  * in a native desktop window if pywebview is installed (recommended),
  * otherwise in the default browser.

    python run.py            # desktop window / browser
    python run.py --browser  # force the browser
    python run.py --port 8765 --no-open
    python run.py flight.bin run_012.csv        (opens them - in the running app, if there is one)
    python run.py --no-build # never build the UI (see ensure_ui)
    python run.py --build    # build the UI now, even when it looks up to date

From the source folder the UI is always the CURRENT code: frontend/dist is not in git (FR10, owner
2026-11-16 - the release job builds it for the packages), so a fresh clone builds it on the first run, and
whenever frontend/ changed since it was built (a pull, a patch, an edit) run.py builds it again once
(Node.js / npm needed). The packaged app (.exe / portable / pip) carries its built UI and is not affected.
"""
import argparse
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from typing import List, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
if getattr(sys, "frozen", False):
    # running from the PyInstaller executable: bundled files live in sys._MEIPASS
    BUNDLE = getattr(sys, "_MEIPASS", HERE)
    os.environ.setdefault("SV_DIST", os.path.join(BUNDLE, "frontend", "dist"))
    os.environ.setdefault("SV_EXAMPLES", os.path.join(BUNDLE, "examples"))
else:
    sys.path.insert(0, os.path.join(HERE, "backend"))


FRONT = os.path.join(HERE, "frontend")
DIST = os.path.join(FRONT, "dist")
STAMP = ".sv-source-hash"                       # in DIST: the sources run.py built it from
UI_SOURCES = ("src", "public", "index.html", "package.json", "package-lock.json", "vite.config.ts",
              "tsconfig.json", "tsconfig.app.json", "tsconfig.node.json",
              # UG: the docs pages the UI bundles to show offline (GuideDialog.tsx, GUIDE_PAGES) - a changed page rebuilds
              "../docs/GUIDE.md", "../docs/GUIDE.he.md", "../docs/updates.md", "../docs/updates.he.md",
              "../docs/naming.md", "../docs/naming.he.md")


def ui_source_hash(front: str = "") -> str:
    """Fingerprint of everything the UI build is made from (paths and contents)."""
    front = front or FRONT
    h = hashlib.sha256()
    for item in UI_SOURCES:
        top = os.path.join(front, item)
        files = [top] if os.path.isfile(top) else sorted(
            os.path.join(d, f) for d, _, fs in os.walk(top) for f in fs) if os.path.isdir(top) else []
        for f in sorted(files):
            h.update(os.path.relpath(f, front).replace(os.sep, "/").encode())
            with open(f, "rb") as fh:
                h.update(hashlib.sha256(fh.read()).digest())
    return h.hexdigest()


def _newest_source_mtime(front: str) -> float:
    newest = 0.0
    for item in UI_SOURCES:
        top = os.path.join(front, item)
        files = [top] if os.path.isfile(top) else [os.path.join(d, f) for d, _, fs in os.walk(top) for f in fs] if os.path.isdir(top) else []
        for f in files:
            newest = max(newest, os.path.getmtime(f))
    return newest


def ui_is_current(src_hash: str) -> bool:
    """Was frontend/dist built from the sources as they are now? Its stamp says so (run.py built it), or - a build
    by hand (`npm run build`, no stamp) - it is newer than every source. frontend/dist is not in git, so no
    checkout or pull rewrites it with a fresh time: its time is the build's."""
    try:
        with open(os.path.join(DIST, STAMP), encoding="utf-8") as f:
            return json.load(f).get("source") == src_hash
    except (OSError, ValueError):
        index = os.path.join(DIST, "index.html")
        return os.path.isfile(index) and os.path.getmtime(index) > _newest_source_mtime(FRONT)


def _build_ui(src_hash: str) -> bool:
    npm = shutil.which("npm")
    built = os.path.isfile(os.path.join(DIST, "index.html"))
    if not npm:
        print(("The UI code changed but Node.js (npm) is not installed, so it cannot be built here:\n"
               "  showing the UI from the last build. Install Node.js (nodejs.org) and run again.") if built else
              ("The UI is not built yet (frontend/dist), and Node.js (npm) is not installed to build it.\n"
               "  Install Node.js LTS (nodejs.org) and run again - or use the installer, the portable package or\n"
               "  `pip install signalviewer`, which carry a built UI."), flush=True)
        return False
    print("The UI code changed - building it once (about half a minute)..." if built else
          "Building the UI once (about half a minute; the next starts are immediate)...", flush=True)
    try:
        lock, mods = os.path.join(FRONT, "package-lock.json"), os.path.join(FRONT, "node_modules", ".package-lock.json")
        if not os.path.isfile(mods) or (os.path.isfile(lock) and os.path.getmtime(lock) > os.path.getmtime(mods)):
            subprocess.run([npm, "ci", "--no-audit", "--no-fund"], cwd=FRONT, check=True)
        subprocess.run([npm, "run", "build"], cwd=FRONT, check=True)
    except (OSError, subprocess.SubprocessError) as e:
        print(f"Building the UI failed ({e})" + ("; showing the UI from the last build." if built else
              ". Run `cd frontend && npm ci && npm run build` to see why."), flush=True)
        return False
    with open(os.path.join(DIST, STAMP), "w", encoding="utf-8") as f:
        json.dump({"source": src_hash, "built": time.strftime("%Y-%m-%d %H:%M:%S")}, f)
    print("UI built.", flush=True)
    return True


def ensure_ui(force: bool = False, skip: bool = False) -> None:
    """Make frontend/dist a UI built from the current sources - see the module doc."""
    if getattr(sys, "frozen", False) or os.environ.get("SV_DIST") or not os.path.isdir(os.path.join(FRONT, "src")):
        return                                  # packaged app, an explicit choice, or no sources here
    src_hash = ui_source_hash()
    if not force and ui_is_current(src_hash):
        return
    if skip or os.environ.get("SV_NO_BUILD"):
        if not os.path.isfile(os.path.join(DIST, "index.html")):
            print("The UI is not built (frontend/dist): run without --no-build, or `cd frontend && npm ci && npm run build`.", flush=True)
        return
    _build_ui(src_hash)


class PortBusy(RuntimeError):
    """C8 (student review): --port names a port another program (often a Signal Viewer already running) holds."""


def port_busy_message(port: int) -> str:
    return (f"port {port} is in use (another Signal Viewer?) - open http://127.0.0.1:{port} in the browser, "
            f"or start with another --port (or without --port: a free one is chosen)")


def take_port(port: int) -> socket.socket:
    """The port the server will answer on (0: a free one), held from here on: looked at first and taken when the server was up, another program could come
    between (its own outgoing connection is enough), and the app stopped while starting. It listens at once: who asks early waits."""
    # TCP by name: asyncio turns Nagle's wait off only for such a socket (bare, its protocol reads 0), and with it every short answer came 40 ms late
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP)
    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)          # ... and by itself: what it accepts takes it over (on Windows and macOS the first was not enough)
    # (a port only in TIME_WAIT is free to a server; on Windows that option would let two share one)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE if sys.platform == "win32" else socket.SO_REUSEADDR, 1)
    try:
        s.bind(("127.0.0.1", port))
        s.listen(2048)
    except OSError:
        s.close()
        raise PortBusy(port_busy_message(port)) from None
    return s


def _log_to_file_when_windowless():
    """pythonw / a windowed .exe have no console: sys.stdout is None and libraries that log
    would fail. Send the output to a log file instead (also handy for troubleshooting)."""
    if sys.stdout is None or sys.stderr is None:
        folder = os.path.join(os.path.expanduser("~"), ".signalviewer")
        os.makedirs(folder, exist_ok=True)
        f = open(os.path.join(folder, "signalviewer.log"), "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or f
        sys.stderr = sys.stderr or f


def _ask_before_close(window, app_system):
    """W10: closing the window with unsaved work asks the page first (Save / Don't save / Cancel); the page
    then closes the window through /api/window/close. Nothing unsaved (the page keeps WINDOW_STATE current):
    the window closes at once. NEEDS A MANUAL CHECK on each GUI backend (not run in the tests)."""
    def on_closing():
        st = app_system.WINDOW_STATE
        if st["close_ok"] or not (st["dirty"] or app_system.rounds_running()):
            return True
        # not from inside the closing event (a JS call there can block the GUI thread): a moment later
        threading.Thread(target=lambda: window.evaluate_js("window.__svCloseRequest && window.__svCloseRequest()"),
                         daemon=True).start()
        return False

    def close():
        app_system.WINDOW_STATE["close_ok"] = True
        window.destroy()

    try:
        window.events.closing += on_closing
        app_system.CLOSE_WINDOW.append(close)
    except AttributeError:          # an old pywebview without events: the window closes as before
        pass


def _attach_console():
    """The Portable is a windowed exe (no console): `SignalViewer.exe study ...` writes to the console it was
    started from (cmd / PowerShell), or, started without one, to the log file like the app."""
    if sys.platform == "win32" and getattr(sys, "frozen", False):
        try:
            import ctypes
            if ctypes.windll.kernel32.AttachConsole(-1):          # ATTACH_PARENT_PROCESS
                sys.stdout = open("CONOUT$", "w", encoding="utf-8", buffering=1)
                sys.stderr = open("CONOUT$", "w", encoding="utf-8", buffering=1)
                sys.stdin = open("CONIN$", "r", encoding="utf-8")
        except (OSError, AttributeError):
            pass
    _log_to_file_when_windowless()


def main():
    # W17 / W18: `SignalViewer.exe study ...` runs the study command line headless (the Portable has no
    # Python of its own to run `python -m signalviewer.study` with)
    import multiprocessing
    multiprocessing.freeze_support()        # the study's local pool (W17) starts workers from this same exe
    if len(sys.argv) > 1 and sys.argv[1] == "study":
        _attach_console()
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend"))
        from signalviewer.study import main as study_main
        sys.exit(study_main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] == "cli":      # AG3: `SignalViewer.exe cli info run.csv` - the command line
        _attach_console()
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend"))
        from signalviewer.cli import main as cli_main
        sys.exit(cli_main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] == "update-helper":   # UP5: the Linux / macOS package updates itself
        _log_to_file_when_windowless()
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend"))
        from app import update_helper
        sys.exit(update_helper.main(sys.argv[2:]))
    _log_to_file_when_windowless()
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--no-open", action="store_true")
    ap.add_argument("--build", action="store_true", help="build the UI now (from the source folder)")
    ap.add_argument("--no-build", action="store_true", help="never build the UI; use the last build")
    ap.add_argument("--new-window", action="store_true",
                    help="open the files in a new app even when one is running")
    ap.add_argument("--safe-graphics", action="store_true",
                    help="draw without the graphics card (a blank or black window on some computers, virtual machines, remote desktop)")
    ap.add_argument("paths", nargs="*", help="files (or a .svsession) to open - in the running app, if there is one")
    args = ap.parse_args()
    # UPl: an update that found the folder in use (another user ran it) waits in ~/.signalviewer/updates/pending.json -
    # tried again now, before anything is served: the helper starts and this process ends at once (it would hold
    # the folder). Never with files to open (they would be lost), never twice in one start.
    from app import updates as app_updates
    # U3: an update is being installed right now (its helper or update.ps1 works on the app's folder, and this is not
    # the updater's own start): nothing may run from that folder - say so, keep the files for the start the updater
    # makes at its end, and end here
    if app_updates.update_in_progress():
        try:
            print(app_updates.tell_updating([os.path.abspath(p) for p in args.paths]), flush=True)
        except Exception:
            print("An update of Signal Viewer is being installed; it opens by itself when it is done.", flush=True)
        return
    # SEC2: an update interrupted mid-swap (the computer switched off) is finished or put back first
    if app_updates.recover_at_start(may_exit=not args.paths):
        print("Settling an update that was interrupted; Signal Viewer starts again by itself.", flush=True)
        return
    if not args.paths:
        if app_updates.apply_pending_at_start():
            print("Installing the update that was waiting; Signal Viewer starts again by itself.", flush=True)
            return
    # T54: files from outside (Open with, a double-click) go to the app that is already running
    paths = [os.path.abspath(p) for p in args.paths]
    paths += [p for p in app_updates.take_opens() if p not in paths]     # U3: given to a start during the update
    leading = False
    if paths and not args.new_window:
        from app import instance
        if instance.hand_over(paths) or instance.wait_or_lead(paths):
            print("Opened in the Signal Viewer that is already running.", flush=True)
            return
        leading = True
    ensure_ui(force=args.build, skip=args.no_build)

    if args.no_open:
        try:
            _server, th, _url = _serve(args, paths, leading)
        except PortBusy as e:
            print(f"Signal Viewer did not start: {e}", file=sys.stderr, flush=True)
            sys.exit(2)
        from app import updates as app_updates
        while th.is_alive():
            th.join(1.0)
            if app_updates.QUIT.is_set() and not _server.should_exit:     # UP2b: an update closes the app here too
                print("Closing for the update.", flush=True)
                _server.should_exit = True
        return
    import logging
    wlog = logging.getLogger("signalviewer").getChild("window")
    safe = args.safe_graphics or bool(os.environ.get("SV_SAFE_GRAPHICS"))
    if safe:
        _safe_graphics_env()
        print("Safe graphics: drawing without the graphics card.", flush=True)
    why_not = "" if args.browser else window_unavailable_reason()
    served: dict = {}
    if not args.browser and not why_not:
        try:
            import webview  # pywebview
            # 1.40 (owner, 2026-11-29: "a splash screen while the app starts"): the window opens at once with the
            # splash; the server starts behind it (its imports take seconds on a cold start) and the window then
            # loads the app - which shows the same splash until its first frame (frontend/index.html)
            # UR4: in the user's language and theme (the page's own splash takes over with the same look)
            from app import splash
            lang, theme = splash.look()
            # text_select (owner, 2026-12-08: "copy any text the app shows"): pywebview turns selection off by default -
            # values, names, findings, messages and the report are then selected and copied as in a browser
            from app.version import __version__
            # UPp (owner: "the version clearly visible in the app"): also in the window's title
            window = webview.create_window(f"Signal Viewer {__version__}", html=splash.page(lang, theme), width=1440, height=900,
                                           min_size=(1024, 640), background_color=splash.BACKGROUND[theme or "dark"],
                                           text_select=True)
            # Windows (pywebview 6, WinForms) needs a real .ico; GTK / Qt take a png
            assets = os.path.join(getattr(sys, "_MEIPASS", HERE), "assets")
            icon = os.path.join(assets, "icon.ico") if sys.platform == "win32" else os.path.join(assets, "png", "icon-256.png")
            kw = {"private_mode": False}
            if sys.platform == "win32":
                kw["gui"] = "edgechromium"     # never fall back silently to the old IE engine
            boot = _window_boot(args, paths, leading, served, wlog)
            try:
                use_icon = os.path.isfile(icon) and not os.environ.get("SV_NO_ICON")
                webview.start(boot, window, icon=icon if use_icon else None, **kw)
            except TypeError:   # older pywebview without the icon argument
                webview.start(boot, window, **kw)
            if "server" in served:
                _finish_rounds()
                served["server"].should_exit = True
            return
        except Exception as e:   # no usable native window: use the browser instead
            why_not = f"{e.__class__.__name__}: {e}"
            wlog.warning("the app window could not start; opening the browser", exc_info=True)
    if "server" in served:
        server, th, url = served["server"], served["th"], served["url"]
    else:
        try:
            server, th, url = _serve(args, paths, leading)
        except PortBusy as e:
            print(f"Signal Viewer did not start: {e}", file=sys.stderr, flush=True)
            sys.exit(2)
    from app.routes import system as app_system
    opened = False
    if why_not:
        # the launcher has no console (pythonw): say it in the log AND in the page, else the app
        # just "opens in the browser" with no way to know why
        wlog.warning("native window not available: %s", why_not)
        # the best other engine on this computer: Edge / Chrome as a window of its own (no tabs,
        # no address bar), else Firefox; none new enough -> say so in a message box (no console)
        browsers = find_browsers()
        pick = choose_fallback(browsers)
        if pick:
            kind, exe, version = pick
            try:
                open_in(kind, exe, url, safe)
                opened = True
                app_system.WINDOW_NOTE["mode"] = "app-window" if kind in CHROMIUM_KINDS else "browser"
                why_not = f"{why_not} - opened in {kind} {version} instead"
            except OSError as e:
                wlog.warning("could not start %s: %s", exe, e)
        elif sys.platform == "win32":
            message_box(no_engine_message(why_not, browsers))
        print(f"Native window not available ({why_not}).", flush=True)
        app_system.WINDOW_NOTE["browserReason"] = why_not
    if not opened:
        app_system.WINDOW_NOTE["mode"] = "browser"
    # Browser mode: the page pings the server; when no tab has been open for a while the
    # server exits, so no invisible process is left behind (the .exe has no console).
    from app import main as app_main
    from app import updates as app_updates
    app_main.WATCHDOG["enabled"] = True
    if not opened:
        webbrowser.open(url)
    started = time.time()
    try:
        while th.is_alive():
            th.join(1.0)
            never_opened = app_main.WATCHDOG["last"] is None and time.time() - started > 120 and not app_system.rounds_running()
            if (app_main.idle_too_long() or never_opened) and not server.should_exit:
                print("No open browser tab - stopping.", flush=True)
                server.should_exit = True
            if app_updates.QUIT.is_set() and not server.should_exit:     # UP2: an update closes the app
                print("Closing for the update.", flush=True)
                server.should_exit = True
    except KeyboardInterrupt:
        server.should_exit = True


def _finish_rounds():
    """U2 *Keep running*: the window is closed, and what runs goes on here to its proper end - then the process ends. Not found
    meanwhile as the running app: files opened from outside start a new one."""
    from app import push
    from app.routes import system as app_system
    if app_system.rounds_running():
        push.remove_push_file()
        print("The window is closed; a round of runs goes on, and Signal Viewer ends with it.", flush=True)
    while app_system.rounds_running():
        time.sleep(1.0)


def _serve(args, paths, leading):
    """The server: started, announced (push.json), the files from outside queued. Returns (server, thread, url)."""
    import uvicorn
    from app.main import app
    # 1.40: the Python-heavy analyses (messages, a channel's anomalies) in worker processes - never in the way of
    # the requests the screen waits on (svcore/offload.py)
    import atexit
    from app.common import HEAVY_JOBS
    from svcore import offload
    offload.enable(HEAVY_JOBS)
    atexit.register(offload.shutdown)

    held = take_port(args.port or 0)
    port = held.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    th = threading.Thread(target=server.run, kwargs={"sockets": [held]}, daemon=True)
    th.start()
    while not server.started:
        if not th.is_alive():
            raise RuntimeError(f"the app's server stopped while starting (port {port})")
        time.sleep(0.05)
    print(f"Signal Viewer running at {url}", flush=True)
    if os.environ.get("SV_RENDER_JOB"):     # AG10: a private server (signalviewer-cli render) - not found by others
        return server, th, url
    from app import storage                 # old dropped-file copies, the CSV cache within its limits
    threading.Thread(target=storage.startup_cleanup, daemon=True, name="cleanup").start()
    # T39: where the Python client (signalviewer_push.show) finds this app, with a fresh token
    from app import push
    try:
        push.write_push_file(url)
        atexit.register(push.remove_push_file)
    except OSError as e:
        print(f"Sending data from Python is off: {e}", flush=True)
    if paths:
        push.add_open_event(paths)          # the page opens them once it has restored the last work
    if leading:
        from app import instance
        instance.release_lock()             # other starts now find this app through push.json
    return server, th, url


def _window_boot(args, paths, leading, served: dict, wlog):
    """1.40: what the window does once it shows its splash - start the server, wire the window to it, load the app.
    A server that cannot start is said in the window (not a splash that never ends)."""
    def boot(window):
        try:
            server, th, url = _serve(args, paths, leading)
        except Exception as e:
            wlog.error("the server did not start", exc_info=True)
            from app import splash
            window.load_html(splash.failed(f"{e.__class__.__name__}: {e}"))
            return
        served.update(server=server, th=th, url=url)
        from app import push
        from app.routes import system as app_system
        push.ON_OPEN.append(lambda: _to_front(window))
        _ask_before_close(window, app_system)
        app_system.WINDOW_NOTE["mode"] = "window"

        def loaded():                         # the app's page (not the splash): real paths for dropped files
            try:
                cur = window.get_current_url() or ""
            except Exception:
                cur = ""
            if cur.startswith(url):
                _bind_drop(window)
        try:
            window.events.loaded += loaded
        except Exception:                     # an older pywebview: bind once, a moment after the load
            threading.Timer(3.0, lambda: _bind_drop(window)).start()
        _go_to(window, url)
    return boot


def _go_to(window, url):
    """UR3: the app replaces the splash in the window's history (as MATLAB's opening, shown once): with load_url the
    splash was a page of its own, and Back (Alt+Left, a mouse's back button) went back to it."""
    import json
    try:
        window.evaluate_js(f"location.replace({json.dumps(url)})")
    except Exception:                         # a window that cannot run a script yet: load it the plain way
        window.load_url(url)


def _to_front(window):
    """T54: files handed over from outside - show the window (it may be minimised or behind)."""
    for name in ("restore", "show"):
        f = getattr(window, name, None)
        if f:
            f()
    try:                                  # Windows only lets a window come forward briefly on top
        window.on_top = True
        window.on_top = False
    except Exception:
        pass


def _bind_drop(window):
    """Files dropped on the desktop window: pywebview knows their REAL paths (a browser only
    gives contents). Open them from the original file, so refresh and live mode follow edits.
    If anything here is unavailable, the page falls back to uploading a copy (marked "copy")."""
    try:
        import json
        from webview.dom import DOMEventHandler

        def on_drop(e):
            try:
                files = (e or {}).get("dataTransfer", {}).get("files", []) or []
                paths = [f.get("pywebviewFullPath") for f in files if isinstance(f, dict) and f.get("pywebviewFullPath")]
                if paths:
                    window.evaluate_js("window.__svOpenDroppedPaths && window.__svOpenDroppedPaths(%s)" % json.dumps(paths))
            except Exception as err:
                print(f"Drop with paths failed ({err}); the page uploads a copy instead.", flush=True)

        window.dom.document.events.drop += DOMEventHandler(on_drop, False, False)
    except Exception as err:
        print(f"Real paths for dropped files not available ({err}).", flush=True)


def _unblock_windows_dlls() -> None:
    """Files extracted from a downloaded zip / 7z carry Windows' "came from the internet" mark
    (the Zone.Identifier stream), and .NET refuses to load such DLLs - pywebview's window (pythonnet,
    the WebView2 loader) then fails and the app opened in the browser every time. Removing the mark
    from the app's own DLLs is what "Properties > Unblock" does, for these files only."""
    if sys.platform != "win32":
        return
    roots = set()
    for name in ("webview", "pythonnet", "clr_loader"):
        try:
            import importlib.util
            spec = importlib.util.find_spec(name)
        except Exception:
            spec = None
        for loc in (spec.submodule_search_locations or []) if spec else []:
            roots.add(loc)
    for root in roots:
        for folder, _dirs, files in os.walk(root):
            for f in files:
                if f.lower().endswith((".dll", ".exe", ".pyd")):
                    try:
                        os.remove(os.path.join(folder, f) + ":Zone.Identifier")
                    except OSError:
                        pass                    # no mark (the usual case), or not NTFS


# The oldest engines the UI is built for (frontend/vite.config.ts `build.target` - keep the two
# in step). Offline computers often keep an old WebView2 / Edge for years; code built for a newer
# engine does not even start there, and the window stays blank.
MIN_CHROMIUM = 87
MIN_FIREFOX = 78
CHROMIUM_KINDS = ("Edge", "Chrome")


def _major(version: str) -> int:
    try:
        return int(str(version).split(".")[0])
    except (ValueError, IndexError):
        return 0


def _version_folders(app_dir: str) -> List[str]:
    """Edge, Chrome and WebView2 keep each installed version in a folder named by it."""
    try:
        return [d for d in os.listdir(app_dir) if d[:1].isdigit() and d.count(".") == 3]
    except OSError:
        return []


def _newest(versions) -> str:
    vs = [v for v in versions if v and v != "0.0.0.0"]
    return max(vs, key=lambda v: tuple(int(p) if p.isdigit() else 0 for p in v.split("."))) if vs else ""


def webview2_version() -> str:
    """The newest Edge WebView2 runtime on this computer ("" = none): the registry keys its
    installer writes, or its folders (Windows 11 ships it with the system, and some installs - per
    user, by policy - leave no key we know)."""
    found = []
    try:
        import winreg
        guid = r"{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"     # Microsoft Edge WebView2 Runtime
        key = lambda *parts: "\\".join(parts + ("Microsoft", "EdgeUpdate", "Clients", guid))
        for root, sub in ((winreg.HKEY_LOCAL_MACHINE, key("SOFTWARE", "WOW6432Node")),
                          (winreg.HKEY_LOCAL_MACHINE, key("SOFTWARE")),
                          (winreg.HKEY_CURRENT_USER, key("Software"))):
            try:
                with winreg.OpenKey(root, sub) as k:
                    found.append(str(winreg.QueryValueEx(k, "pv")[0]))
            except OSError:
                continue
    except Exception:
        pass
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if not base:
            continue
        app = os.path.join(base, "Microsoft", "EdgeWebView", "Application")
        found += [d for d in _version_folders(app) if os.path.isfile(os.path.join(app, d, "msedgewebview2.exe"))]
    return _newest(found)


def find_browsers() -> List[Tuple[str, str, str]]:
    """(kind, executable, version) of the browsers installed on this computer (Windows; other
    systems use the default browser)."""
    if sys.platform != "win32":
        return []
    out: List[Tuple[str, str, str]] = []
    bases = [b for b in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"),
                         os.environ.get("LOCALAPPDATA")) if b]
    for kind, parts, exe_name in (("Edge", ("Microsoft", "Edge", "Application"), "msedge.exe"),
                                  ("Chrome", ("Google", "Chrome", "Application"), "chrome.exe")):
        for base in bases:
            app = os.path.join(base, *parts)
            exe = os.path.join(app, exe_name)
            if os.path.isfile(exe):
                out.append((kind, exe, _newest(_version_folders(app))))
                break
    for base in bases:
        exe = os.path.join(base, "Mozilla Firefox", "firefox.exe")
        if os.path.isfile(exe):
            version = ""
            try:
                with open(os.path.join(base, "Mozilla Firefox", "application.ini"), encoding="utf-8", errors="replace") as f:
                    for line in f:
                        if line.startswith("Version="):
                            version = line.split("=", 1)[1].strip()
                            break
            except OSError:
                pass
            out.append(("Firefox", exe, version))
            break
    return out


def choose_fallback(browsers: List[Tuple[str, str, str]]) -> Optional[Tuple[str, str, str]]:
    """The engine to open the app in when its own window cannot start: Edge, then Chrome (they
    open it as a window of its own), then Firefox - the first one new enough for the UI."""
    order = {"Edge": 0, "Chrome": 1, "Firefox": 2}
    for kind, exe, version in sorted(browsers, key=lambda b: order.get(b[0], 9)):
        need = MIN_FIREFOX if kind == "Firefox" else MIN_CHROMIUM
        if _major(version) >= need:
            return kind, exe, version
    return None


def open_in(kind: str, exe: str, url: str, safe: bool = False) -> None:
    """Edge / Chrome: the app as a window of its own (--app: no tabs, no address bar), with a
    profile of its own so the user's browser profile is never touched. Firefox: a new window."""
    if kind in CHROMIUM_KINDS:
        profile = os.path.join(os.path.expanduser("~"), ".signalviewer", "browser-profile")
        os.makedirs(profile, exist_ok=True)
        cmd = [exe, f"--app={url}", f"--user-data-dir={profile}", "--no-first-run",
               "--no-default-browser-check", "--window-size=1440,900"]
        if safe:
            cmd += SAFE_GRAPHICS_ARGS
    else:
        cmd = [exe, "-new-window", url]
    subprocess.Popen(cmd, close_fds=True)


def no_engine_message(why_not: str, browsers: List[Tuple[str, str, str]]) -> str:
    found = ", ".join(f"{k} {v or '?'}" for k, _e, v in browsers) or "none"
    return ("Signal Viewer cannot open its own window: " + why_not + ".\n\n"
            f"Browsers found on this computer: {found}.\n"
            f"The app needs Microsoft Edge WebView2 / Edge / Chrome {MIN_CHROMIUM} or newer, or Firefox {MIN_FIREFOX} or newer.\n\n"
            "What to do: install the current Microsoft Edge WebView2 Runtime (the \"Evergreen Standalone "
            "Installer\" - on a computer without internet, ask IT to bring it). The app will now try the "
            "default browser; if the page stays blank, that browser is too old as well.\n\n"
            "Log: %USERPROFILE%\\.signalviewer\\logs\\signalviewer.log")


def message_box(text: str) -> None:
    """A Windows message box (the launcher has no console), shown without holding the start."""
    def show():
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, text, "Signal Viewer", 0x30 | 0x40000)   # warning, on top
        except Exception:
            pass
    threading.Thread(target=show, daemon=True, name="message").start()


# No graphics card: Chromium 139+ no longer draws WebGL in software by itself, so the 3D view would
# go to its simplified fallback; the software renderer is allowed back. "Unsafe" is about web pages
# from the internet - this window shows only the app's own page from 127.0.0.1.
SAFE_GRAPHICS_ARGS = ["--disable-gpu", "--enable-unsafe-swiftshader"]


def _safe_graphics_env() -> None:
    """Draw without the graphics card: WebView2 (Windows) and WebKitGTK (Linux) read these."""
    extra = os.environ.get("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "")
    for a in SAFE_GRAPHICS_ARGS:
        if a not in extra.split():
            extra = (extra + " " + a).strip()
    os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = extra
    os.environ.setdefault("WEBKIT_DISABLE_COMPOSITING_MODE", "1")


def window_unavailable_reason() -> str:
    """Why the app cannot open its own window ("" = it can): pywebview missing or not loading, or
    (Windows) no WebView2 runtime."""
    _unblock_windows_dlls()
    try:
        import webview  # noqa: F401
    except Exception as e:                      # ImportError, or pythonnet failing to load .NET
        return f"pywebview could not be loaded ({e.__class__.__name__}: {e})"
    if sys.platform == "win32":
        version = webview2_version()
        if not version:
            return "the Microsoft Edge WebView2 runtime was not found"
        if _major(version) < MIN_CHROMIUM:
            return f"the Microsoft Edge WebView2 runtime is too old ({version}; the app needs {MIN_CHROMIUM} or newer)"
    return ""


if __name__ == "__main__":
    # T31: the Python-operations worker is a separate process; in the packaged app it starts
    # this executable again, which must then run the worker and not a second app
    import multiprocessing
    multiprocessing.freeze_support()
    main()
