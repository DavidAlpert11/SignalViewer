"""Which backend test files run which function: tools/test_map.json, read by `python tools/arch.py tests`.

  python tools/make_test_map.py [-n 4]      the whole backend suite once, recorded (needs: pip install pytest-cov); at the end of a round

A function called while a module loads is known by every test: only what a test itself called is written.
"""
import ast
import collections
import json
import os
import sqlite3
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACK = os.path.join(ROOT, "backend")
MOST = 12                                                                # more test files than this: the ones that run fewest other functions


def main():
    n = sys.argv[sys.argv.index("-n") + 1] if "-n" in sys.argv else "4"
    data = os.path.join(tempfile.mkdtemp(prefix="sv-map-"), "cov")
    env = {**os.environ, "COVERAGE_FILE": data, "COVERAGE_CORE": "ctrace"}
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-n", n, "--dist", "loadfile", "--cov=app", "--cov=svcore", "--cov=signalviewer",
                    "--cov-context=test", "--cov-report=", "-p", "no:cacheprovider"], cwd=BACK, env=env, check=False)
    db = sqlite3.connect(data)
    ctx = {i: c.split("::")[0].split("/")[-1] for i, c in db.execute("select id, context from context") if "::" in c}
    ran = collections.defaultdict(lambda: collections.defaultdict(set))  # file -> line -> test files
    for path, c, bits in db.execute("select f.path, l.context_id, l.numbits from line_bits l join file f on f.id = l.file_id"):
        if c in ctx:
            to = ran[os.path.relpath(path, BACK).replace(os.sep, "/")]
            for i, b in enumerate(bits):
                for k in range(8):
                    if b >> k & 1:
                        to[i * 8 + k].add(ctx[c])
    out, wide = {}, collections.Counter()
    for f, lines in ran.items():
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
    with open(os.path.join(ROOT, "tools", "test_map.json"), "w", encoding="utf-8", newline="\n") as h:
        names = sorted({t for v in done.values() for ts in v.values() for t in ts})
        no = {t: i for i, t in enumerate(names)}
        rows = [f"{json.dumps(f)}: {json.dumps({k: [no[t] for t in ts] for k, ts in v.items()}, separators=(',', ':'))}" for f, v in done.items()]
        h.write('{"tests": ' + json.dumps(names, separators=(",", ":")) + ',\n"files": {\n' + ",\n".join(rows) + "\n}}\n")
    print(f"{len(done)} files, {sum(len(v) for v in done.values())} functions known")


if __name__ == "__main__":
    main()
