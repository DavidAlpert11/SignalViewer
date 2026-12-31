"""One recorded run of the whole backend, and what it says: which tests know which function, and which tests are the core.

  python tools/make_test_map.py [-n 4] [--keep DIR]     at the end of a round (needs pytest-cov, in requirements-dev.txt; about twice a plain run)
  python tools/make_test_map.py --from DIR              only the two files again, from a run kept in DIR
  ... --times all.xml                                   the seconds from a plain run (pytest --junitxml=all.xml, alone on the machine), not from the
                                                        recorded one: coverage slows some tests twice and others not at all

  tools/test_map.json      file -> function -> the test files that run it      read by `python tools/arch.py tests`
  tools/test_layers.json   each test's layer, each file's seconds              read by tools/layers.py (pytest --layer, the parts on GitHub)

Core is chosen by measure: again and again the test that adds most lines not run yet for a second of its time, until SHARE of the run's
own time is spent (a slow machine then chooses as many tests as a fast one) or 99 % of the lines are run (and what ALWAYS names). A function called while a module loads is known by every test: only what a test itself called is counted.
"""
import argparse
import ast
import collections
import glob
import heapq
import json
import os
import re
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import xml.etree.ElementTree

import layers

ROOT = layers.ROOT
BACK = os.path.join(ROOT, "backend")
MOST = 12                                                                # more test files than this: the ones that run fewest other functions
SHARE = .07                                                              # of the measured run's time, for the tests chosen by measure (about a minute on 4 cores)
PHASES = ("setup", "call", "teardown")
START = .03                                                              # what a test costs beside its own time (pytest, the report)
# in core whatever they add, beside SHARE: every way of choosing the next round with every way of running it, each pair once
# ... and what must never break, a few seconds each: nothing is sent when offline, no other page calls the app, old sessions open, a save that fails loses
# nothing, no point is left out of a picture, every operation answers as it did - and the rules of the screen's own files, which no changed line of Python leads to
ALWAYS = ("backend/tests/test_study_cases.py::test_every_engine_with_every_run_mode[", *(f"backend/tests/test_{f}" for f in (
    "offline_switch.py::", "local_only.py::", "needle.py::", "compat_157.py::", "session_beside.py::", "operations_sessions.py::", "operations_same.py::",
    "state_hold.py::test_old_session", "atomic_write.py::test_session_save", "updates.py::test_online_gated", "confluence.py::test_sv_offline", "elevation_sources.py::",
    "design_tokens.py::", "hebrew_glossary.py::")))
SYSTEM = re.compile(r"/test_(updates?|package|release)_\w*\.py::")        # beside every test that started a program


def record(to, n):
    """the suite in parts, each kept when it is done: a run cut off goes on from there"""
    for k, fs in enumerate(layers.parts("backend", 6), 1):
        if os.path.exists(os.path.join(to, f"done-{k}")):
            continue
        env = {**os.environ, "COVERAGE_FILE": os.path.join(to, f"cov-{k}"), "COVERAGE_CORE": "ctrace", "SV_MEASURE": to}
        subprocess.run([sys.executable, "-m", "pytest", "-q", "-n", n, "--dist", "loadfile", "--cov=app", "--cov=svcore", "--cov=signalviewer",
                        "--cov-context=test", "--cov-report=", "-p", "no:cacheprovider", *(os.path.relpath(os.path.join(ROOT, f), BACK) for f in fs)],
                       cwd=BACK, env=env, check=False)
        open(os.path.join(to, f"done-{k}"), "w").close()


def lines_run(folder):
    """{(file, line): the contexts that ran it}; a context: 'test id|setup', '|run' or '|teardown'"""
    ran = collections.defaultdict(set)
    for data in sorted(glob.glob(os.path.join(folder, "cov-*"))):
        db = sqlite3.connect(data)
        ctx = {i: c for i, c in db.execute("select id, context from context") if "::" in c}
        for path, c, bits in db.execute("select f.path, l.context_id, l.numbits from line_bits l join file f on f.id = l.file_id"):
            if c in ctx:
                f = path.replace("\\", "/").rpartition("/backend/")[2]
                for i, b in enumerate(bits):
                    for k in range(8):
                        if b >> k & 1:
                            ran[(f, i * 8 + k)].add(ctx[c])
        db.close()
    return ran


def heard(folder):
    """({test: {setup, call, teardown: s}}, the tests that started a program) - each test's setup is its own but the first of a file, which
    opened what the whole file shares"""
    took, started = collections.defaultdict(dict), set()
    for p in glob.glob(os.path.join(folder, "seen-*.jsonl")):
        with open(p, encoding="utf-8") as h:
            for row in map(json.loads, h):
                if "when" in row:
                    took[row["test"]][row["when"]] = row["s"]
                    if row["outcome"] == "skipped":
                        took[row["test"]]["skipped"] = 1
                elif row["test"]:
                    started.add(row["test"])
    return took, started


def plain_times(took, junit):
    """the seconds of a plain run, each test's divided as the recorded run divided them"""
    for t in xml.etree.ElementTree.parse(junit).getroot().iter("testcase"):
        test = t.get("classname").replace(".", "/") + ".py::" + t.get("name")
        if test not in took:                                             # a test of a class: backend.tests.test_x.TestY
            path, _, cls = t.get("classname").rpartition(".")
            test = path.replace(".", "/") + f".py::{cls}::" + t.get("name")
        if test in took:
            was = sum(took[test].get(w, 0) for w in PHASES)
            for w in PHASES:
                took[test][w] = float(t.get("time")) * (took[test].get(w, 0) / was if was else w == "call")


def file_of(test):
    return test.split("::")[0].split("/")[-1][:-3]


def choose(ran, took):
    """the core: (tests, their seconds, the lines they run, the lines all run)"""
    does = collections.defaultdict(set)                                  # a context -> the numbers of its lines
    for no, ctxs in enumerate(ran.values()):
        for c in ctxs:
            does[c].add(no)
    big = collections.defaultdict(list)                                  # what a file opens and shares is paid by its first test: whoever else is chosen pays it
    for t, s in took.items():
        if s.get("setup", 0) > .3:
            big[file_of(t)].append(s["setup"])
    cost = {t: sum(s.get(w, 0) for w in PHASES) + START for t, s in took.items() if "skipped" not in s}
    own = {t: does[f"{t}|setup"] | does[f"{t}|run"] | does[f"{t}|teardown"] for t in cost}
    have, core, spent, opened = set(), [], 0.0, set()

    def worth(t):
        f, s = file_of(t), cost[t]
        if f in big and f not in opened and took[t].get("setup", 0) <= .3:
            s += statistics.median(big[f])
        return len(own[t] - have) / s, s

    def take(t, s):
        nonlocal spent
        have.update(own[t])
        opened.add(file_of(t))
        core.append(t)
        spent += s
    for t in sorted(cost):
        if t.startswith(ALWAYS):
            take(t, worth(t)[1])
    most = spent + SHARE * sum(cost.values())
    heap = [(-worth(t)[0], t) for t in cost if not t.startswith(ALWAYS)]
    heapq.heapify(heap)
    while heap and spent < most and len(have) < .99 * len(ran):
        _, t = heapq.heappop(heap)
        w, s = worth(t)
        if not w:
            continue
        if heap and w < -heap[0][0]:                                     # what it adds shrank since it was weighed: back in its place
            heapq.heappush(heap, (-w, t))
        elif spent + s <= most:
            take(t, s)
    return core, spent, len(have), len(ran)


def make_layers(ran, took, started):
    core, spent, have, every = choose(ran, took)
    core = set(core)
    system = started | {t for t in took if SYSTEM.search(t)}
    rows = {}
    for t in took:
        rows.setdefault(file_of(t), {}).setdefault(layers.short(t).partition("[")[0], []).append(t)
    out = {}
    for f, tests in rows.items():
        said = {}
        for name, ts in sorted(tests.items()):
            some = {k: [t.partition("[")[2][:-1] for t in ts if t in of] for k, of in (("c", core), ("s", system)) if any(t in of for t in ts)}
            said[name] = "".join(some) if all(len(v) == len(ts) for v in some.values()) else some
        seconds = sum(took[t].get(w, 0) for ts in tests.values() for t in ts for w in PHASES)
        out[f] = {"s": round(seconds, 1), "tests": said}
    says = {"tests": len(took), "core": len(core), "core seconds": round(spent), "lines the core runs, of what all run": round(have / max(every, 1), 3)}
    layers.save({**layers.load(), "measured": says, "backend": out})
    print(says)


def make_map(ran):
    by = collections.defaultdict(lambda: collections.defaultdict(set))   # file -> line -> test files
    for (f, ln), ctxs in ran.items():
        by[f][ln] = {file_of(c) + ".py" for c in ctxs}
    out, wide = {}, collections.Counter()
    for f, lines in by.items():
        if not os.path.exists(os.path.join(BACK, f)):
            continue
        with open(os.path.join(BACK, f), encoding="utf-8") as h:
            tree = ast.parse(h.read())
        fns = collections.defaultdict(set)
        for d in ast.walk(tree):
            if isinstance(d, (ast.FunctionDef, ast.AsyncFunctionDef)) and d.body:
                for ln in range(d.body[0].lineno, (d.end_lineno or d.lineno) + 1):
                    fns[d.name] |= lines.get(ln, set())
        out[f] = {k: v for k, v in fns.items() if v}
        for v in fns.values():
            wide.update(v)
    done = {}
    for f, fns in sorted(out.items()):
        every = set().union(*fns.values()) if fns else set()
        done[f] = {k: sorted(v, key=lambda t: (wide[t], t))[:MOST] for k, v in sorted({**fns, "*": every}.items())}      # (the closest first)
    names = sorted({t for v in done.values() for ts in v.values() for t in ts})
    no = {t: i for i, t in enumerate(names)}
    with open(os.path.join(ROOT, "tools", "test_map.json"), "w", encoding="utf-8", newline="\n") as h:
        rows = [f"{json.dumps(f)}: {layers.flat({k: [no[t] for t in ts] for k, ts in v.items()})}" for f, v in done.items()]
        h.write('{"tests": ' + layers.flat(names) + ',\n"files": {\n' + ",\n".join(rows) + "\n}}\n")
    print(f"{len(done)} files, {sum(len(v) for v in done.values())} functions known")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-n", default="4", help="processes")
    ap.add_argument("--keep", help="the folder the run is kept in (and goes on from)")
    ap.add_argument("--from", dest="made", help="no run: a folder kept before")
    ap.add_argument("--times", help="the junit file of a plain run: its seconds count")
    a = ap.parse_args()
    folder = os.path.abspath(a.made or a.keep or tempfile.mkdtemp(prefix="sv-map-"))
    os.makedirs(folder, exist_ok=True)
    if not a.made:
        record(folder, a.n)
    ran = lines_run(folder)
    if not ran:
        sys.exit(f"{folder}: no coverage in it - is pytest-cov installed (pip install -r requirements-dev.txt)?")
    took, started = heard(folder)
    if a.times:
        plain_times(took, a.times)
    make_layers(ran, took, started)
    make_map(ran)


if __name__ == "__main__":
    main()
