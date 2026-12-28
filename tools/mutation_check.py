"""What do the old browser tests of an area catch that its story does not? Only then may the old ones go (ARCH-2; RUN_1_65.md, task H).

  python tools/mutation_check.py --code src/components/WhereParted.tsx src/parted.ts --new test_story_where_parted --old test_where_parted test_parted_story
      --old-ref REF    the old tests as they were at REF (they may be gone from the tree by now); the app is always today's
      -n 60 --seed 1   how many of the places the old tests reach are broken, and which
      --only 12,40     these faults alone (their numbers in the report)
      --keep DIR       the built UI, the runs' logs and the answer (report.json); a check cut off goes on there
      --jobs 3         runs side by side

How: the UI is built once with a small fault at every place of those files, all asleep (tools/mutate_ui.mjs); a run wakes one. First the tests
run with none awake: they must pass, and say which places each reaches. Then for each fault chosen: the story, and when it passes the old
tests that reach the place. A failure counts when it comes again. Three answers for a fault: the story catches it; ONLY THE OLD tests do (the
story lacks a check: exit 1); neither does - it changes nothing that is looked at, by the old tests either.

Of the screen only: what the server computes is held by backend/tests, and no test of theirs goes for a story.
This file is also the pytest plugin of those runs (-p mutation_check).
"""
import argparse
import collections
import concurrent.futures
import json
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ------------------------------------------------------------------ in the runs: a pytest plugin
LISTEN = """(() => { const seen = new Set(); let told = [];
  globalThis.__svm = (k) => { if (!seen.has(k)) { seen.add(k); told.push(k); if (told.length === 1) Promise.resolve().then(() => { globalThis.__svReached?.(told); told = []; }); } return false; }; })()"""


def pytest_configure(config):
    awake, reached = os.environ.get("SV_FAULT"), os.environ.get("SV_REACHED")
    if not (awake or reached):
        return
    from playwright.sync_api import Browser

    def note(_source, ks):
        with open(reached, "a", encoding="utf-8") as h:
            h.write(json.dumps([os.environ.get("PYTEST_CURRENT_TEST", "").rpartition(" ")[0], ks]) + "\n")

    def told(new, context_of):
        def made(self, *a, **kw):
            got = new(self, *a, **kw)
            ctx = context_of(got)
            if reached:
                ctx.expose_binding("__svReached", note)
            else:
                ctx.set_default_timeout(10000)                                 # what will not come, sooner
            ctx.add_init_script(LISTEN if reached else f"globalThis.__svm = (k) => k === {int(awake)}")
            return got
        return made
    Browser.new_context = told(Browser.new_context, lambda c: c)
    Browser.new_page = told(Browser.new_page, lambda p: p.context)


# ------------------------------------------------------------------ the check
class Check:
    def __init__(self, a):
        self.a, self.keep, self.lock = a, os.path.abspath(a.keep), threading.Lock()
        os.makedirs(self.keep, exist_ok=True)
        self.old_tree = self.tree_of(a.old_ref) if a.old_ref else ROOT
        self.count = 0

    def tree_of(self, ref):
        """today's app with the browser tests of `ref`"""
        to = os.path.join(self.keep, "old")
        shutil.rmtree(to, ignore_errors=True)
        os.makedirs(os.path.join(to, "tests"))
        for f in os.listdir(ROOT):
            if f not in ("tests", ".git"):
                os.symlink(os.path.join(ROOT, f), os.path.join(to, f))
        tar = subprocess.run(["git", "archive", ref, "tests/e2e"], cwd=ROOT, capture_output=True, check=True).stdout
        subprocess.run(["tar", "x", "-C", to], input=tar, check=True)
        return to

    def pytest(self, tree, tests, limit, **env):
        """-> (passed, seconds, what failed first, the log)"""
        with self.lock:
            self.count += 1
            name = f"{self.count:04d}"
        base, log = os.path.join(self.keep, "tmp", name), os.path.join(self.keep, "logs", f"{name}.log")
        os.makedirs(os.path.dirname(log), exist_ok=True)
        os.makedirs(os.path.dirname(base), exist_ok=True)
        cmd = [sys.executable, "-m", "pytest", "-q", "-x", "-p", "mutation_check", "-p", "no:cacheprovider", f"--basetemp={base}", *tests]
        e = {**os.environ, "SV_DIST": os.path.join(self.keep, "dist"), "PYTHONPATH": os.path.join(ROOT, "tools"), **{k: str(v) for k, v in env.items()}}
        t0 = time.time()
        with open(log, "w", encoding="utf-8") as h:
            h.write(f"{env} {' '.join(tests)}\n")
            h.flush()
            p = subprocess.Popen(cmd, cwd=tree, env=e, stdout=h, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                code = p.wait(limit)
            except subprocess.TimeoutExpired:
                code = "too long"
            try:
                os.killpg(p.pid, signal.SIGKILL)                               # the app it left behind
            except ProcessLookupError:
                pass
            p.wait()
        shutil.rmtree(base, ignore_errors=True)
        with open(log, encoding="utf-8") as h:
            said = h.read()
        if code not in (0, 1, "too long"):
            sys.exit(f"pytest could not run ({code}): {log}")
        m = re.search(r"^SUBFAILED\[(.*)\] tests/", said, re.M) or re.search(r"^(?:FAILED|ERROR) (\S+::\S+)", said, re.M)
        return code == 0, round(time.time() - t0, 1), m.group(1) if m else str(code), log

    def path(self, t):
        return t if "/" in t else f"tests/e2e/{t}.py"

    def start(self):
        """the UI with its faults, and what each old test reaches"""
        a, asked = self.a, {"code": self.a.code, "old": self.a.old, "new": self.a.new}
        f = os.path.join(self.keep, "start.json")
        if os.path.exists(f):
            with open(f, encoding="utf-8") as h:
                got = json.load(h)
            if got["asked"] == asked:
                return got
        subprocess.run(["node", os.path.join(ROOT, "tools", "mutate_ui.mjs"), self.keep, *a.code], cwd=ROOT, check=True)
        runs = {}
        with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
            for who, tree, t in [("old", self.old_tree, t) for t in a.old] + [("new", ROOT, t) for t in a.new]:
                to = os.path.join(self.keep, f"reached-{who}-{os.path.basename(t)}.jsonl")
                with open(to, "w", encoding="utf-8"):                           # empty: a test that reaches none of the files writes nothing
                    pass
                runs[pool.submit(self.pytest, tree, [self.path(t)], 1800, SV_REACHED=to)] = (who, t, to)
        got = {"asked": asked, "seconds": {"old": 0, "new": 0}, "old": {}, "new": []}
        by, story = collections.defaultdict(dict), set()                        # (dict: in the order they ran; some old tests lean on it)
        for r, (who, t, to) in runs.items():
            ok, s, what, log = r.result()
            if not ok:
                sys.exit(f"{t} fails with no fault awake: {what}\n{log}")
            got["seconds"][who] += s
            with open(to, encoding="utf-8") as h:
                for test, ks in map(json.loads, h):
                    if who == "old":
                        for k in ks:
                            by[k][test] = 1
                    else:
                        story |= set(ks)
        got["old"], got["new"] = {str(k): list(v) for k, v in sorted(by.items())}, sorted(story)
        with open(f, "w", encoding="utf-8") as h:
            json.dump(got, h)
        return got

    def again(self, tree, tests, limit, k, **env):
        return not self.pytest(tree, tests, limit, SV_FAULT=k, **env)[0]

    def judge(self, k, start):
        new, limit = [self.path(t) for t in self.a.new], 240 + 3 * start["seconds"]["new"]
        ok, s, what, log = self.pytest(ROOT, new, limit, SV_FAULT=k)
        if not ok and (self.again(ROOT, new, limit, k, SV_CHECK=what) or self.again(ROOT, new, limit, k)):
            return {"by": "story", "test": what, "s": s}
        tests, once = start["old"][str(k)], []
        while tests:
            ok, s2, what, log = self.pytest(self.old_tree, tests, 240 + 3 * start["seconds"]["old"], SV_FAULT=k)
            s += s2
            if ok:
                break
            what = what if what in tests else tests[0]
            if self.again(self.old_tree, [what], 300, k) and self.pytest(self.old_tree, [what], 300, SV_FAULT=-1)[0]:
                return {"by": "old", "test": what, "log": log, "s": s}
            once.append(what)                                                  # not this fault: the tests after it have not run yet
            tests = tests[tests.index(what) + 1:]
        return {"by": "neither", "s": s, **({"test": f"failed once: {', '.join(once)}"} if once else {})}

    def run(self):
        a, start = self.a, self.start()
        with open(os.path.join(self.keep, "faults.json"), encoding="utf-8") as h:
            faults = json.load(h)
        reached = sorted(map(int, start["old"]))
        missed = [k for k in reached if k not in set(start["new"])]
        print(f"{len(faults)} places; the old tests reach {len(reached)}, the story {len(start['new'])}, {len(missed)} only the old. Seconds with none awake: {start['seconds']}", flush=True)
        for k in missed[:40]:
            print(f"  only the old tests reach  #{k} {faults[k]['file']}:{faults[k]['line']}  {faults[k]['was'][:80]}   ({start['old'][str(k)][0]})")
        some = random.Random(a.seed).sample(reached, min(a.n, len(reached)))
        chosen = [int(k) for k in a.only.split(",")] if a.only else some
        f = os.path.join(self.keep, "report.json")
        done = {}
        if os.path.exists(f) and not a.only:
            with open(f, encoding="utf-8") as h:
                done = {int(k): v for k, v in json.load(h).items()}
        with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
            runs = {pool.submit(self.judge, k, start): k for k in chosen if k not in done}
            for r in concurrent.futures.as_completed(runs):
                k = runs[r]
                done[k] = {**r.result(), **faults[k]}
                print(f"  #{k} {done[k]['by']:7} {faults[k]['file']}:{faults[k]['line']}  {faults[k]['what']}: {faults[k]['was'][:70]}   {done[k].get('test', '')}", flush=True)
                with open(f, "w", encoding="utf-8") as h:
                    json.dump(done, h, indent=1)
        n = collections.Counter(done[k]["by"] for k in chosen)
        print(f"{len(chosen)} faults: the story catches {n['story']}, only the old tests {n['old']}, neither {n['neither']}")
        for k in chosen:
            if done[k]["by"] == "old":
                print(f"  ONLY THE OLD  #{k} {faults[k]['file']}:{faults[k]['line']}  {faults[k]['what']}: {faults[k]['was']}\n                {done[k]['test']}")
        return 1 if n["old"] else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--code", nargs="+", required=True)
    ap.add_argument("--new", nargs="+", required=True)
    ap.add_argument("--old", nargs="+", required=True)
    ap.add_argument("--old-ref")
    ap.add_argument("-n", type=int, default=60)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--only", default="")
    ap.add_argument("--keep", required=True)
    ap.add_argument("--jobs", type=int, default=3)
    sys.exit(Check(ap.parse_args()).run())
