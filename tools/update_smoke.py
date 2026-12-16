#!/usr/bin/env python3
"""UP5 / UP6: build.yml's real-update test. The built app (version A) finds a newer package in a local folder, fetches
it and applies it through the app's own routes (docs/dev/contracts_up_mr.md §1); the updater replaces the app and starts
it again, and the restarted app must answer in the new version.

    python tools/update_smoke.py --start dist/A/SignalViewer/SignalViewer --kind linux-x64-portable \
        --folder build/upd --from 1.57.0 --to 1.57.1

Its own home (HOME / USERPROFILE) in a temporary folder: ~/.signalviewer is never the runner's. Standard library only.
Exit 0 when the update went through; otherwise 1, with the update's logs printed.
"""
import argparse
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from typing import Any, Optional

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))     # the app is on this computer


def call(url: str, path: str, body: Optional[dict] = None, timeout: float = 30.0) -> Any:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url + path, data=data, method="GET" if body is None else "POST",
                                 headers={"Content-Type": "application/json"})
    with OPENER.open(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def wait_until(what, seconds: float, step: float = 1.0):
    deadline = time.time() + seconds
    while True:
        try:
            got = what()
            if got:
                return got
        except (OSError, ValueError, KeyError):
            pass
        if time.time() > deadline:
            return None
        time.sleep(step)


def kill(pid: int, tree: bool = False) -> None:
    """tree: with its child processes (Windows) - never for version A, whose child is the updater."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F"] + (["/T"] if tree else []) + ["/PID", str(pid)], capture_output=True)
        else:
            os.kill(pid, signal.SIGKILL)
    except OSError:
        pass


def show_logs(home: str) -> None:
    for rel in (("updates", "last-update.json"), ("logs", "update.log"), ("logs", "update-setup.log"),
                ("logs", "signalviewer.log"), ("signalviewer.log",)):
        p = os.path.join(home, ".signalviewer", *rel)
        if os.path.isfile(p):
            with open(p, encoding="utf-8", errors="replace") as f:
                text = f.read()
            print(f"----- {p} (last 6000 characters)\n{text[-6000:]}", flush=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--start", required=True, action="append",
                    help="the command that starts version A, one --start per word (no --port)")
    ap.add_argument("--kind", required=True, help="the install kind the app must find itself to be")
    ap.add_argument("--folder", required=True, help="the local updates folder holding the newer package")
    ap.add_argument("--from", dest="from_version", required=True)
    ap.add_argument("--to", dest="to_version", required=True)
    ap.add_argument("--port", type=int, default=8897)
    ap.add_argument("--wait", type=float, default=300.0, help="seconds the update may take (the installer is slow)")
    a = ap.parse_args(argv)

    home = tempfile.mkdtemp(prefix="sv-update-home-")
    for d in (("AppData", "Roaming"), ("AppData", "Local")):     # Windows: a profile has them (WebView2, Tectonic)
        os.makedirs(os.path.join(home, *d), exist_ok=True)
    env = dict(os.environ, HOME=home, USERPROFILE=home, SV_UPDATES_DIR=os.path.abspath(a.folder),
               SV_UPDATES_SETTLE="1", SV_OFFLINE="1")
    for k in ("SV_NO_UPDATES", "SV_UPDATES_KIND", "SV_UPDATES_NO_APPLY", "SV_LOG_DIR"):
        env.pop(k, None)
    app_folder = os.path.join(home, ".signalviewer")
    push_file = os.path.join(app_folder, "push.json")
    url = f"http://127.0.0.1:{a.port}"
    cmd = a.start + ["--port", str(a.port), "--no-open"]
    print("starting version A:", " ".join(cmd), flush=True)
    proc = subprocess.Popen(cmd, env=env)
    new_pid = None
    try:
        st = wait_until(lambda: call(url, "/api/updates/state"), 120)
        if not st:
            print("version A did not answer /api/updates/state", flush=True)
            return 1
        print("state:", json.dumps({k: st.get(k) for k in ("kind", "version", "settings", "suggestedFolder")}), flush=True)
        assert st["version"] == a.from_version, f"version A reports {st['version']}, expected {a.from_version}"
        assert st["kind"] == a.kind, f"the app sees itself as {st['kind']}, expected {a.kind}"
        call(url, "/api/updates/settings", {"mode": "folder", "folder": os.path.abspath(a.folder), "asked": True})
        chk = call(url, "/api/updates/check", {"manual": True})
        print("check:", json.dumps(chk), flush=True)
        offer = chk.get("offer") or {}
        assert offer.get("version") == a.to_version and offer.get("source") == "folder", "no offer of the new version"
        job = call(url, "/api/updates/fetch", {"version": a.to_version})
        done = wait_until(lambda: (lambda j: j if j["state"] != "running" else None)(call(url, f"/api/jobs/{job['id']}")),
                          180, 0.5)
        print("fetch:", json.dumps(done), flush=True)
        assert done and done["state"] == "done", "the fetch did not finish"
        applied = call(url, "/api/updates/apply", {"version": a.to_version})
        print("apply:", json.dumps(applied), flush=True)
        assert applied.get("ok") and not applied.get("dryRun"), "apply did not start the update"
        # --no-open has no window to close: the app may stay; the updater waits for it - end it as a user would
        try:
            proc.wait(20)
        except subprocess.TimeoutExpired:
            print("version A is still running - ending it", flush=True)
            kill(proc.pid)
            proc.wait(30)
        try:
            os.remove(push_file)            # A's, left by a killed process: the restarted app writes its own
        except OSError:
            pass
        result_file = os.path.join(app_folder, "updates", "last-update.json")
        res = wait_until(lambda: json.load(open(result_file, encoding="utf-8")), a.wait)
        print("result:", json.dumps(res), flush=True)
        assert res and res["ok"] is True, "the update failed"

        def answers_new():
            nonlocal new_pid
            info = json.load(open(push_file, encoding="utf-8"))
            new_pid = int(info["pid"])
            s = call(str(info["url"]), "/api/updates/state", timeout=5)
            return s if s["version"] == a.to_version else None
        st2 = wait_until(answers_new, 180)
        assert st2, f"the restarted app did not answer in version {a.to_version}"
        print(f"The app updated itself {a.from_version} -> {a.to_version} ({a.kind}) and answers in the new version.",
              flush=True)
        return 0
    except Exception as e:      # an assertion, or a route that answered an error (its detail says why)
        detail = e.read().decode("utf-8", "replace") if isinstance(e, urllib.error.HTTPError) else ""
        print(f"UPDATE TEST FAILED: {e.__class__.__name__}: {e} {detail}", flush=True)
        show_logs(home)
        return 1
    finally:
        if proc.poll() is None:
            kill(proc.pid)
        if new_pid:
            kill(new_pid, tree=True)


if __name__ == "__main__":
    sys.exit(main())
