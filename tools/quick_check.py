"""The quick check after a change (W11, TST-1): is it sound, and does what it touches still hold? Cross-platform; no e2e (which e2e
to run: `python tools/arch.py tests`, skill sv-checks).

    python tools/quick_check.py --fast             # while writing: only the side that changed, about a minute of its tests
    python tools/quick_check.py                    # a finished task: the fast checks side by side, then the tests: core + what the change touches
    python tools/quick_check.py --all              # the whole backend (before a merge of several changes, the end of a round)
    python tools/quick_check.py --skip mypy,vitest
    python tools/quick_check.py --ref HEAD~1       # what counts as the change (default: everything since origin/main)

The fast checks: tsc, oxlint (no new warning: tools/lint_baseline.py), arch (tools/arch.py check), layers (tools/layers.py check),
types (tools/make_api_types.py --check), Vitest, mypy. All of them are told; the tests start only when they are green. Exit code 0 = all green, otherwise the first failing step's code.

--fast is the same kind of steps, fewer: nothing of the screen changed, no tsc, oxlint or Vitest; nothing of backend/ or tools/, no mypy, and of
pytest only the files that read a changed file of the screen;
docs only, nothing at all. tsc goes on from what it checked last, Vitest runs the files that import a changed one, and of the backend the test files
that know the change, those that name what changed first, then the shortest, about a minute of measured time (all processes together); the rest are named with the command that runs them."""
import argparse
import concurrent.futures
import os
import re
import shutil
import subprocess
import sys
import time

import arch
import layers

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
PYTEST = [sys.executable, "-m", "pytest", "-q", "-x", "-n", "auto", "--dist", "worksteal"]
SECONDS = 60                                                             # --fast: of backend test files, by their measured seconds
NEAR = 15                                                                # ... of them the closest to the change, run first and alone
UNMEASURED = 30                                                          # a file no run has timed is taken for a slow one, not a free one
BACK_SIDE = ("backend/", "tools/", "examples/", ".github/", ".claude/hooks/", "docs/dev/study.schema.json", "run.py", "pyproject.toml", "requirements")
# what every test of the screen is built with, and Vitest does not follow by itself (it does: the setup file and its imports, the vite configs)
EVERY_VITEST = re.compile(r"frontend/(package(-lock)?|tsconfig[\w.]*)\.json$")
TS_INFO = "node_modules/.tmp/fast-app.tsbuildinfo"


def run(step):
    name, cmd, cwd = step
    t0 = time.monotonic()
    p = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return name, p.returncode, p.stdout.decode("utf-8", "replace"), time.monotonic() - t0


def names(ref):
    """every file that differs from ref, the deleted ones too"""
    base = arch.sh("git", "merge-base", ref, "HEAD").strip() or ref
    out = arch.sh("git", "diff", "--name-only", "--no-renames", base) + arch.sh("git", "ls-files", "-o", "--exclude-standard")
    return sorted({f for f in out.split("\n") if f})


def screen_reads():
    """the files outside frontend/ that the screen or its tests import (the guide's pages, the report's viewer.js, shared tables)"""
    out = set()
    for f in arch.sh("git", "ls-files", "-co", "--exclude-standard", "frontend/src").split("\n"):
        if re.search(r"\.tsx?$", f) and os.path.exists(os.path.join(ROOT, f)):
            for m in re.findall(r"""["']((?:\.\./)+(?:backend|docs|examples|tests)/[^"'?]+)""", arch.read(f)):
                out.add(os.path.normpath(os.path.join(os.path.dirname(f), m)).replace(os.sep, "/"))
    return out


def sides(changed, reads):
    """(the files of the screen, those outside it that it imports, the files of the Python side, only documents?)"""
    front = [f for f in changed if f.startswith("frontend/")]
    read = [f for f in changed if f in reads]
    doc = [f for f in changed if (f.startswith("docs/") and not f.endswith(".json")) or (f.endswith(".md") and not f.startswith(("frontend/", "backend/", "tools/")))]
    back = [f for f in changed if f.startswith(BACK_SIDE) and f not in doc]
    return front, read, back, not read and len(doc) == len(changed)


def steps(changed, reads, ref):
    """the steps of --fast before pytest, for these changed files"""
    front, read, back, only_docs = sides(changed, reads)
    if only_docs:
        return []
    by_name = {s[0]: s for s in FAST}
    out = []
    if front or read:
        gone = any(f.startswith("frontend/src/") and not os.path.exists(os.path.join(ROOT, f)) for f in front)   # nothing leads to a deleted file
        every = gone or any(EVERY_VITEST.match(f) for f in front)
        out.append(("vitest", [NPX, "vitest", "run"] + ([] if every else ["--changed", ref]), FRONT))
        out.append(("tsc", [NPX, "tsc", "-p", "tsconfig.app.json", "--incremental", "--tsBuildInfoFile", TS_INFO], FRONT))
        if any(EVERY_VITEST.match(f) or re.match(r"frontend/vite(st)?\.config\.", f) for f in front):
            out.append(("tsc", [NPX, "tsc", "-p", "tsconfig.node.json"], FRONT))
    if back:
        out.append(by_name["mypy"])
    if front:
        out.append(by_name["lint"])
    out.append(by_name["arch"])
    if back or any(f.startswith("tests/") for f in changed):
        out.append(by_name["layers"])
    if back or "frontend/src/api.gen.ts" in front:
        out.append(by_name["types"])
    return out


def pick(files, changed, rows, near=None, budget=SECONDS):
    """(the test files to run, those left out, the seconds of each): the changed ones always, then, until the budget is spent, those nearest to
    the change (arch.nearness), the shortest first"""
    cost = {f: rows.get(os.path.basename(f)[:-3], {}).get("s", UNMEASURED) for f in files}
    run = sorted(f for f in files if f"backend/{f}" in changed)
    spent = sum(cost[f] for f in run)
    left = []
    for f in sorted(set(files) - set(run), key=lambda f: ((near or {}).get(f, 0), cost[f], f)):
        if spent + cost[f] <= budget:
            run.append(f)
            spent += cost[f]
        else:
            left.append(f)
    return run, left, cost


def own_copy(path):
    """a worktree's node_modules is hard-linked from another checkout: what tsc writes in place would be written in both"""
    if os.path.exists(path) and os.stat(path).st_nlink > 1:
        shutil.copyfile(path, path + ".own")
        os.replace(path + ".own", path)


def side_by_side(todo):
    """all of them are told; the first failing one's code"""
    first = 0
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
    return first


def closest(chosen, cost) -> list:
    """the first files of `chosen`, NEAR seconds of them and never none"""
    near, total = [], 0.0
    for f in chosen:
        total += cost[f]
        if near and total > NEAR:
            break
        near.append(f)
    return near


def fast(ref, skip) -> int:
    t0 = time.monotonic()
    changed = names(ref)
    reads = screen_reads()
    todo = [s for s in steps(changed, reads, ref) if s[0] not in skip]
    if not changed or sides(changed, reads)[3]:
        print(f"-- {'only documents' if changed else 'nothing'} changed since {ref}: nothing to check here. For a finished task: python tools/quick_check.py")
        return 0
    own_copy(os.path.join(FRONT, TS_INFO))
    code = side_by_side(todo) if todo else 0
    ran, left = list(dict.fromkeys(s[0] for s in todo)), []
    files = arch.touched(ref)[0] | arch.naming(changed) if not code and "pytest" not in skip else set()
    if files or (not code and "pytest" not in skip and sides(changed, reads)[2]):
        chosen, left, cost = pick(files, changed, layers.load()["backend"], arch.nearness(files, changed))
        if chosen:
            print(f"-- pytest: {len(chosen)} of {len(files)} files that know the change, about {sum(cost[f] for f in chosen):.0f} s: "
                  f"{' '.join(f[6:-3] for f in chosen)}", flush=True)
            # the closest ones by themselves: beside the others -x still waited minutes for what the workers had begun
            near = closest(chosen, cost)
            code = subprocess.call(PYTEST + near, cwd=BACK)
            if not code and len(near) < len(chosen):
                code = subprocess.call(PYTEST + chosen[len(near):], cwd=BACK)
            print(f"-- pytest: {'ok' if code == 0 else 'FAILED (exit %d)' % code}", flush=True)
            ran.append(f"pytest ({len(chosen)} files)")
        else:
            print(f"-- pytest: not started ({'the files that know the change are all too long for --fast' if left else 'no test file knows the change'})", flush=True)
        if left:
            print(f"-- left out, {sum(cost[f] for f in left):.0f} s: cd backend && python -m pytest -q -n auto --dist worksteal {' '.join(left)}", flush=True)
    if any(f.endswith("conftest.py") for f in changed):
        print("-- a conftest.py changed: every test reads it, only the whole run covers it", flush=True)
    took = f"{time.monotonic() - t0:.0f} s"
    if code:
        print(f"-- not green, {took}", flush=True)
        return code
    missed = [n for n in NAMES if n not in {r.split()[0] for r in ran}]
    print(f"-- green for what was run ({', '.join(ran) or 'nothing'}), {took}. Not run: {', '.join(missed + ['the other backend tests', 'e2e'])}. "
          "The whole check is still to run on a finished task: python tools/quick_check.py", flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    how = ap.add_mutually_exclusive_group()
    how.add_argument("--all", action="store_true", help="every backend test, not only core and what the change touches")
    how.add_argument("--fast", action="store_true", help="while writing: only the side that changed, about a minute of its tests")
    ap.add_argument("--ref", default="origin/main", help="the change is everything since this")
    ap.add_argument("--skip", default="", help="comma-separated steps to skip: " + ", ".join(NAMES))
    a = ap.parse_args()
    skip = {x.strip() for x in a.skip.split(",") if x.strip()}
    if skip - set(NAMES):
        ap.error(f"no step {', '.join(sorted(skip - set(NAMES)))}; the steps: {', '.join(NAMES)}")
    if a.fast:
        if subprocess.run(["git", "rev-parse", "-q", "--verify", f"{a.ref}^{{commit}}"], cwd=ROOT, capture_output=True).returncode:
            ap.error(f"--ref {a.ref}: git knows no such commit (git fetch origin?)")
        return fast(a.ref, skip)
    t0 = time.monotonic()
    first = side_by_side([s for s in FAST if s[0] not in skip])
    if first or "pytest" in skip:
        print(f"-- {'not green: the tests were not started' if first else 'all green (without the tests)'}, {time.monotonic() - t0:.0f} s", flush=True)
        return first
    cmd = list(PYTEST)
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
