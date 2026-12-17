#!/usr/bin/env python3
"""UP5 / UP6: build.yml's real-update test. The built app (version A) finds a newer package in a local folder, fetches
it and applies it through the app's own routes (docs/dev/contracts_up_mr.md §1); the updater replaces the app and starts
it again, and the restarted app must answer in the new version.

    python tools/update_smoke.py --start dist/A/SignalViewer/SignalViewer --kind linux-x64-portable \
        --folder build/upd --from 1.57.0 --to 1.57.1

Its own home (HOME / USERPROFILE) in a temporary folder: ~/.signalviewer is never the runner's. Standard library only.
Exit 0 when the update went through; otherwise 1, with the update's logs printed.

UPl: the restarted app must keep running and answering (not only start), and with --app-dir the installed folder is
checked after the swap: --expect-tree (the package's own folder: every file, executable bit and symlink as built),
--no-quarantine (macOS: no com.apple.quarantine attribute anywhere - Gatekeeper would stop the new version),
--expect-gone (e.g. the installer's backup <app>.old, removed once the new version started well) and --expect-log
(a line the update's log must hold), --expect-signed (SEC2: version A carries a release key and offers the release
only because its latest.json is signed). --env K=V passes a variable to version A (SV_UPDATES_NEEDS_ADMIN=1: the
installer runs the Setup through Windows' approval, -Verb RunAs - silent on a hosted runner, whose user is an
administrator without the prompt).
"""
import argparse
import json
import os
import signal
import stat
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


def compare_tree(src: str, dst: str) -> list:
    """What in `dst` differs from the package folder `src`: a missing file, another size, a lost executable bit, a
    symlink that became a file or points elsewhere (only what `src` holds is checked; the app may add files)."""
    bad = []
    for root, dirs, files in os.walk(src):
        rel_root = os.path.relpath(root, src)
        for name in dirs + files:
            rel = os.path.normpath(os.path.join(rel_root, name))
            a, b = os.path.join(src, rel), os.path.join(dst, rel)
            if os.path.islink(a):
                if not os.path.islink(b):
                    bad.append(f"{rel}: not a symlink any more")
                elif os.readlink(a) != os.readlink(b):
                    bad.append(f"{rel}: the link points to {os.readlink(b)}, not {os.readlink(a)}")
            elif os.path.isdir(a):
                if not os.path.isdir(b) or os.path.islink(b):
                    bad.append(f"{rel}: not a folder")
            elif not os.path.isfile(b) or os.path.islink(b):
                bad.append(f"{rel}: missing")
            else:
                sa, sb = os.stat(a), os.stat(b)
                if sa.st_size != sb.st_size:
                    bad.append(f"{rel}: {sb.st_size} bytes, not {sa.st_size}")
                if os.name != "nt" and (sa.st_mode & 0o111) and not (sb.st_mode & 0o111):
                    bad.append(f"{rel}: lost its executable bit ({stat.filemode(sb.st_mode)})")
        dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(root, d))]
    return bad


def quarantined(folder: str) -> list:
    """macOS: the files under `folder` with the com.apple.quarantine attribute (xattr -r lists them)."""
    out = subprocess.run(["xattr", "-r", "-l", folder], capture_output=True, text=True).stdout
    return sorted({line.split(":", 1)[0] for line in out.splitlines() if "com.apple.quarantine" in line})


def check_installed(a) -> list:
    bad = []
    if a.expect_tree:
        bad += [f"after the update {p}" for p in compare_tree(a.expect_tree, a.app_dir)]
    if a.no_quarantine:
        bad += [f"quarantined (Gatekeeper would stop it): {p}" for p in quarantined(a.app_dir)]
    for p in a.expect_gone:
        if wait_until(lambda: not os.path.exists(p), 60) is None:
            bad.append(f"still there: {p}")
    return bad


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
    ap.add_argument("--app-dir", help="the app's folder (for the checks below)")
    ap.add_argument("--expect-tree", help="the new package's own folder: the installed one must match it")
    ap.add_argument("--no-quarantine", action="store_true", help="macOS: no com.apple.quarantine under --app-dir")
    ap.add_argument("--expect-gone", action="append", default=[], help="a path that must be gone after the update")
    ap.add_argument("--expect-log", action="append", default=[], help="a text the update's log must hold")
    ap.add_argument("--env", action="append", default=[], help="K=V for version A's environment")
    ap.add_argument("--expect-signed", action="store_true",
                    help="SEC2: version A carries a release key and the offer is a signed release")
    a = ap.parse_args(argv)
    if (a.expect_tree or a.no_quarantine) and not a.app_dir:
        ap.error("--expect-tree / --no-quarantine need --app-dir")

    home = tempfile.mkdtemp(prefix="sv-update-home-")
    for d in (("AppData", "Roaming"), ("AppData", "Local")):     # Windows: a profile has them (WebView2, Tectonic)
        os.makedirs(os.path.join(home, *d), exist_ok=True)
    env = dict(os.environ, HOME=home, USERPROFILE=home, SV_UPDATES_DIR=os.path.abspath(a.folder),
               SV_UPDATES_SETTLE="1", SV_OFFLINE="1")
    for k in ("SV_NO_UPDATES", "SV_UPDATES_KIND", "SV_UPDATES_NO_APPLY", "SV_LOG_DIR"):
        env.pop(k, None)
    for kv in a.env:
        k, _, v = kv.partition("=")
        env[k] = v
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
        if a.expect_signed:
            assert st.get("signature") == "required", "version A does not carry the release key (signature: %s)" % st.get("signature")
            assert offer.get("signed") is True, "the offer is not a signed release"
            print("signed: version A requires a signature, and the folder's latest.json carries a valid one", flush=True)
        job = call(url, "/api/updates/fetch", {"version": a.to_version})
        # the copy and, for a portable package, its extraction (tens of thousands of files; Windows scans each one)
        done = wait_until(lambda: (lambda j: j if j["state"] != "running" else None)(call(url, f"/api/jobs/{job['id']}")),
                          max(a.wait, 600.0), 0.5)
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
        # it runs - not only started: still answering a while later, and not version A's process
        time.sleep(5)
        info = json.load(open(push_file, encoding="utf-8"))
        assert int(info["pid"]) != proc.pid, "the answer came from version A's process"
        assert call(str(info["url"]), "/api/updates/state", timeout=5)["version"] == a.to_version, "the new version stopped"
        call(str(info["url"]), "/api/runs", timeout=10)
        log_text = ""
        lp = os.path.join(app_folder, "logs", "update.log")
        if os.path.isfile(lp):
            log_text = open(lp, encoding="utf-8", errors="replace").read()
        missing = [t for t in a.expect_log if t not in log_text]
        assert not missing, f"the update's log does not say {missing}"
        bad = check_installed(a)
        assert not bad, "the installed folder is not the package as built:\n  " + "\n  ".join(bad[:30])
        print(f"The app updated itself {a.from_version} -> {a.to_version} ({a.kind}), answers in the new version and "
              f"keeps running" + (" - the installed folder matches the package" if a.expect_tree else "") +
              (", no quarantine attribute" if a.no_quarantine else "") + ".", flush=True)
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
