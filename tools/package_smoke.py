#!/usr/bin/env python3
"""EX (1.58.1): build.yml's smoke test of a built package - the started app opens what it ships, as a user would.

1.58.0's installed app (and every PyInstaller package before it) started and answered `/api/runs` - the old smoke test -
yet opened no recording at all: two tables svcore reads (chain_names.json, chain_model_template.json) were not in the
bundle, and the welcome screen's examples failed with "No such file or directory: ...\\_internal\\svcore\\...". This test
asks the started app, through the routes the welcome screen and Help use, for:

  - every example of Help > Examples (the welcome cards are six of them): offered, its files written (/prepare), its
    recordings opened (the open job), its layout bound to them, its Sweeps table / study / folder read;
  - every guided case of *Run from the app* (Sweeps), Help > Name your signals (a recording written by code);
  - the other data the package carries: the built-in templates, a report (its assets), the LaTeX lookup; with --cli
    the command line's guide (the agents' skills) and its examples.

    python tools/package_smoke.py --start dist/SignalViewer/SignalViewer --port 8894
    python tools/package_smoke.py --start runtime/python.exe --start app/run.py --port 8894 --cli
    python tools/package_smoke.py --url http://127.0.0.1:8894           # an app already running (its own home)

With --start the app runs with a home of its own (HOME / USERPROFILE in a temporary folder: ~/.signalviewer is never
the runner's) and its working folder elsewhere - a path built from the working folder fails here. Exit 0 when
everything opened; otherwise 1, each failure on a line, and the app's log. The expected examples and cases are read
from the source (backend/app/routes/fs.py, svcore/study_cases.py): an example the package leaves out fails too.
"""
import argparse
import ast
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Sequence

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))     # the app is on this computer


class Failed(Exception):
    pass


def call(url: str, path: str, body: Any = None, method: Optional[str] = None, timeout: float = 600.0) -> Any:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url + path, data=data, method=method or ("GET" if body is None else "POST"),
                                 headers={"Content-Type": "application/json"})
    try:
        with OPENER.open(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        text = e.read().decode("utf-8", "replace")
        try:
            text = json.loads(text).get("detail", text)
        except (ValueError, AttributeError):
            pass
        raise Failed(f"{path}: HTTP {e.code}: {text}") from None


def expected() -> Dict[str, List[str]]:
    """The examples and the guided cases this version has, read from its source with the standard library only (the
    wheel's check runs this with a Python that has none of the app's packages - EX2): the ids of fs.py's EXAMPLE_SETS,
    the keys of study_cases.py's CASES."""
    def assigned(path: str, name: str) -> ast.expr:
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        for node in tree.body:
            target = node.target if isinstance(node, ast.AnnAssign) else (node.targets[0] if isinstance(node, ast.Assign) else None)
            if isinstance(target, ast.Name) and target.id == name and node.value is not None:
                return node.value
        raise Failed(f"{name} not found in {path}")
    sets = assigned(os.path.join(ROOT, "backend", "app", "routes", "fs.py"), "EXAMPLE_SETS")
    ids = [v.value for d in getattr(sets, "elts", []) if isinstance(d, ast.Dict)
           for k, v in zip(d.keys, d.values) if isinstance(k, ast.Constant) and k.value == "id" and isinstance(v, ast.Constant)]
    cases = assigned(os.path.join(ROOT, "backend", "svcore", "study_cases.py"), "CASES")
    keys = [k.value for k in getattr(cases, "keys", []) if isinstance(k, ast.Constant)]
    if not ids or not keys:
        raise Failed("could not read the examples / cases from the source")
    return {"examples": ids, "cases": keys}


def open_job(url: str, paths: Sequence[str]) -> List[Dict[str, Any]]:
    """The recordings opened as File > Open opens them (the job the page starts); their runs."""
    job = call(url, "/api/jobs", {"kind": "open", "body": {"paths": list(paths)}, "label": "package smoke"})
    deadline = time.time() + 600
    while job["state"] == "running":
        if time.time() > deadline:
            raise Failed(f"opening {', '.join(os.path.basename(p) for p in paths)} took more than 10 minutes")
        time.sleep(0.3)
        job = call(url, f"/api/jobs/{job['id']}")
    if job["state"] != "done":
        raise Failed(f"opening {', '.join(os.path.basename(p) for p in paths)}: {job.get('error')}")
    res = job["result"] or {}
    if res.get("errors"):
        raise Failed(f"opening: {res['errors']}")
    return res.get("opened") or []


def close_all(url: str) -> None:
    for r in call(url, "/api/runs"):
        call(url, f"/api/runs/{urllib.parse.quote(r['id'], safe='')}", method="DELETE")


def check_example(url: str, ex_id: str) -> None:
    ex = call(url, f"/api/examples/{ex_id}/prepare", {})
    gone = [p for p in ex["paths"] if not os.path.isfile(p)]
    if gone:
        raise Failed(f"its files are not there: {gone}")
    kind = ex.get("open") or "files"
    paths = ex["paths"]
    if kind in ("layout", "files"):
        recs = [p for p in paths if not p.endswith(".json")]
        runs = open_job(url, recs)
        if len(runs) != len(recs):
            raise Failed(f"{len(recs)} recordings, {len(runs)} opened")
        call(url, "/api/runs")                                   # what the page reads next (describes each signal)
        for tpl in (ex.get("templates") or [])[:1]:              # its layout on those recordings
            bind = call(url, "/api/templates/bind", {"template": tpl, "all": [tpl], "prefer": None})
            if not bind.get("bind"):
                raise Failed(f"its layout {tpl.get('id')} bound to none of its recordings")
        close_all(url)
    elif kind == "sweep":
        for p in paths:
            if p.endswith(".csv"):
                call(url, "/api/sweep/open", {"path": p})
            else:
                json.loads(call(url, "/api/sweep/load-text", {"path": p})["text"])
    elif kind == "study":
        json.loads(call(url, "/api/sweep/load-text", {"path": paths[-1]})["text"])
    elif kind == "summary":
        info = call(url, "/api/summary/folder?path=" + urllib.parse.quote(os.path.dirname(paths[0])))
        if not info.get("files"):
            raise Failed("its folder holds no recording")
    else:
        raise Failed(f"opens as '{kind}', which this test does not know - teach tools/package_smoke.py")


def check_all(url: str, examples: Sequence[str], cases: Sequence[str], scratch: str) -> List[str]:
    """Every check; the failures (empty: all well)."""
    bad: List[str] = []

    def step(name: str, fn) -> None:
        t0 = time.time()
        try:
            fn()
            print(f"  ok    {name} ({time.time() - t0:.1f} s)", flush=True)
        except (Failed, OSError, ValueError, KeyError, TypeError) as e:
            print(f"  FAIL  {name}: {e}", flush=True)
            bad.append(f"{name}: {e}")

    offered = [e["id"] for e in call(url, "/api/examples")]
    missing = [x for x in examples if x not in offered]
    if missing:
        bad.append(f"examples not offered (a file of theirs is not in the package): {', '.join(missing)}")
        print(f"  FAIL  not offered: {', '.join(missing)}", flush=True)
    for ex_id in [x for x in examples if x in offered]:
        step(f"example {ex_id}", lambda ex_id=ex_id: check_example(url, ex_id))

    def case(c: str) -> None:
        got = call(url, f"/api/examples/sweep-case/{c}", {})
        if not os.path.exists(got["path"]):
            raise Failed(f"{got['path']} is not there")
    for c in cases:
        step(f"Sweeps case {c}", lambda c=c: case(c))

    def naming() -> None:                                        # Help > Name your signals (svcore's model template)
        got = call(url, "/api/naming/recording", {"parts": ["states", "guidance", "objects", "truthnav"]})
        if not all(os.path.isfile(p) for p in got["paths"]):
            raise Failed(f"{got['paths']} not written")
        open_job(url, got["paths"])
        close_all(url)
    step("Help > Name your signals", naming)

    def templates() -> None:                                     # svcore/builtin_templates.json
        if not call(url, "/api/templates").get("builtin"):
            raise Failed("no built-in template")
    step("built-in templates", templates)

    def report() -> None:                                        # app/report_assets, with a recording open
        ex = call(url, "/api/examples/ardupilot/prepare", {})
        open_job(url, [p for p in ex["paths"] if not p.endswith(".json")])
        out = os.path.join(scratch, "smoke-report.html")
        call(url, "/api/report", {"path": out, "format": "html", "title": "package smoke"})
        if not os.path.isfile(out) or os.path.getsize(out) < 10_000:
            raise Failed(f"{out} not written")
        close_all(url)
    step("a report", report)
    step("LaTeX lookup", lambda: call(url, "/api/report/tex"))
    return bad


def check_cli(start: List[str], home_env: Dict[str, str], cwd: str) -> List[str]:
    """The command line of the package: the guide (the agents' skills it carries) and the examples it lists."""
    bad = []
    for args, want in ((["cli", "guide", "--json"], "topics"), (["cli", "examples", "--json"], "examples")):
        r = subprocess.run(start + args, capture_output=True, text=True, env=home_env, cwd=cwd, timeout=300)
        try:
            ok = r.returncode == 0 and bool(json.loads(r.stdout).get(want))
        except ValueError:
            ok = False
        print(f"  {'ok  ' if ok else 'FAIL'}  {' '.join(args)}", flush=True)
        if not ok:
            bad.append(f"{' '.join(args)}: exit {r.returncode}: {(r.stdout + r.stderr)[-1500:]}")
    return bad


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--start", action="append", default=[], help="the app's command (repeat: an interpreter, then run.py)")
    ap.add_argument("--port", type=int, default=8894)
    ap.add_argument("--url", help="an app already running, instead of --start")
    ap.add_argument("--cli", action="store_true", help="also the command line (`<app> cli guide`, `cli examples`)")
    a = ap.parse_args(argv)
    if not a.start and not a.url:
        ap.error("--start or --url")
    # the app runs from another working folder: a relative path given here is made absolute first
    a.start = [os.path.abspath(x) if os.path.exists(x) else x for x in a.start]
    want = expected()
    scratch = tempfile.mkdtemp(prefix="sv-package-smoke-")
    proc = None
    env = dict(os.environ, HOME=os.path.join(scratch, "home"), USERPROFILE=os.path.join(scratch, "home"), SV_NO_UPDATES="1")
    for k in ("SV_EXAMPLES", "SV_DIST", "PYTHONPATH"):        # the package finds its own
        env.pop(k, None)
    cwd = os.path.join(scratch, "elsewhere")
    os.makedirs(env["HOME"])
    os.makedirs(cwd)
    url = a.url
    bad: List[str] = []
    try:
        if not url:
            url = f"http://127.0.0.1:{a.port}"
            log = open(os.path.join(scratch, "app.log"), "w")
            proc = subprocess.Popen(a.start + ["--port", str(a.port), "--no-open"], env=env, cwd=cwd, stdout=log, stderr=subprocess.STDOUT)
            deadline = time.time() + 180
            while True:
                try:
                    call(url, "/api/runs", timeout=5)
                    break
                except (Failed, OSError):
                    if proc.poll() is not None or time.time() > deadline:
                        raise Failed("the app did not start") from None
                    time.sleep(1)
        print(f"Package smoke test at {url}: {len(want['examples'])} examples, {len(want['cases'])} Sweeps cases", flush=True)
        bad += check_all(url, want["examples"], want["cases"], scratch)
        if a.cli and a.start:
            bad += check_cli(a.start, env, cwd)
    except Failed as e:
        bad.append(str(e))
    finally:
        if proc is not None:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
            else:
                proc.send_signal(signal.SIGKILL)
            proc.wait(timeout=30)
    if bad:
        print("\nThe package does not open what it ships:\n  " + "\n  ".join(bad), flush=True)
        for p in (os.path.join(scratch, "app.log"), os.path.join(env["HOME"], ".signalviewer", "logs", "signalviewer.log")):
            if os.path.isfile(p):
                with open(p, encoding="utf-8", errors="replace") as f:
                    print(f"----- {p} (last 8000 characters)\n{f.read()[-8000:]}", flush=True)
        return 1
    shutil.rmtree(scratch, ignore_errors=True)
    print("The package opened every example, case and bundled file it ships.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
