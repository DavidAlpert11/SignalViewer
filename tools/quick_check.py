"""The quick check after a change (W11, TST-1): is it sound, and does what it touches still hold? Cross-platform; no e2e (which e2e
to run: `python tools/arch.py tests`, skill sv-checks).

    python tools/quick_check.py                    # the fast checks side by side, then the tests: core + what the change touches
    python tools/quick_check.py --all              # the whole backend (before a merge of several changes, the end of a round)
    python tools/quick_check.py --skip mypy,vitest
    python tools/quick_check.py --ref HEAD~1       # what counts as the change (default: everything since origin/main)

The fast checks: tsc, oxlint (no new warning: tools/lint_baseline.py), arch (tools/arch.py check), layers (tools/layers.py check),
types (tools/make_api_types.py --check), Vitest, mypy. All of them are told; the tests start only when they are green. Exit code 0 = all green, otherwise the first failing step's code."""
import argparse
import concurrent.futures
import os
import shutil
import subprocess
import sys
import time

import arch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACK, FRONT = os.path.join(ROOT, "backend"), os.path.join(ROOT, "frontend")
NPX = shutil.which("npx") or shutil.which("npx.cmd") or "npx"
FAST = [                                                                 # the long ones first: they hold a core while the short pass by
    ("vitest", [NPX, "vitest", "run"], FRONT),
    ("mypy", [sys.executable, "-m", "mypy", "--config-file", "../pyproject.toml", "app", "svcore", "signalviewer"], BACK),
    ("tsc", [NPX, "tsc", "-b"], FRONT),
    ("lint", [sys.executable, os.path.join(ROOT, "tools", "lint_baseline.py")], ROOT),
    ("arch", [sys.executable, os.path.join(ROOT, "tools", "arch.py"), "check"], ROOT),
    ("layers", [sys.executable, os.path.join(ROOT, "tools", "layers.py"), "check"], ROOT),
    ("types", [sys.executable, os.path.join(ROOT, "tools", "make_api_types.py"), "--check"], ROOT),
]
NAMES = [s[0] for s in FAST] + ["pytest"]


def run(step):
    name, cmd, cwd = step
    t0 = time.monotonic()
    p = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return name, p.returncode, p.stdout.decode("utf-8", "replace"), time.monotonic() - t0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--all", action="store_true", help="every backend test, not only core and what the change touches")
    ap.add_argument("--ref", default="origin/main", help="the change is everything since this")
    ap.add_argument("--skip", default="", help="comma-separated steps to skip: " + ", ".join(NAMES))
    a = ap.parse_args()
    skip = {x.strip() for x in a.skip.split(",") if x.strip()}
    if skip - set(NAMES):
        ap.error(f"no step {', '.join(sorted(skip - set(NAMES)))}; the steps: {', '.join(NAMES)}")
    t0, first = time.monotonic(), 0
    todo = [s for s in FAST if s[0] not in skip]
    print(f"-- side by side: {', '.join(s[0] for s in todo)}", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max(1, min(4, os.cpu_count() or 1))) as pool:
        for done in concurrent.futures.as_completed([pool.submit(run, s) for s in todo]):
            name, code, said, took = done.result()
            if code:
                print(said, flush=True)
            elif name in ("arch", "layers", "lint"):                     # one line each, worth reading when green too
                print("   " + said.strip().replace("\n", "\n   "), flush=True)
            print(f"-- {name}: {'ok' if code == 0 else 'FAILED (exit %d)' % code} in {took:.1f} s", flush=True)
            first = first or code
    if first or "pytest" in skip:
        print(f"-- {'not green: the tests were not started' if first else 'all green (without the tests)'}, {time.monotonic() - t0:.0f} s", flush=True)
        return first
    cmd = [sys.executable, "-m", "pytest", "-q", "-x", "-n", "auto", "--dist", "worksteal"]
    if not a.all:
        area = sorted(arch.touched(a.ref)[0])
        cmd += ["--layer", "core"] + (["--area", ",".join(area)] if area else [])
        print("-- pytest: core" + (f" + {len(area)} files that know the change: {' '.join(f[6:-3] for f in area)}" if area else "; the change touches no other test"), flush=True)
    else:
        print("-- pytest: the whole backend", flush=True)
    code = subprocess.call(cmd, cwd=BACK)
    print(f"-- pytest: {'ok' if code == 0 else 'FAILED (exit %d)' % code}\n-- {'all green' if code == 0 else 'not green'}, {time.monotonic() - t0:.0f} s", flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
