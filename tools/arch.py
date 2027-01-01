"""The shape of the code, measured - and what a change touches. No dependency, seconds to run.

  python tools/arch.py check            nothing got worse than tools/arch_baseline.json (quick_check runs it); --update locks a gain in
  python tools/arch.py cuts [ts|py]     the imports to cut that take most files out of the largest circle
  python tools/arch.py where WORD       where a name is defined, who uses it, which tests know it - instead of many greps
  python tools/arch.py tests [REF]      the test files that touch what changed since REF (default: origin/main), with the commands to run them

A circle = files that need each other at load: none of them can be read, tested or changed alone. `import type`, TYPE_CHECKING and
imports inside functions do not count in it (an import hidden in a function is counted apart: it is how a circle is worked around).
"""
import ast
import collections
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, "tools", "arch_baseline.json")
TESTMAP = os.path.join(ROOT, "tools", "test_map.json")                  # made by tools/make_test_map.py
MOST = 12                                                                # as make_test_map.py: at most so many test files a function
LONG = 100                                                              # lines of a Python function
DOORS = {"backend/svcore/rounds/": "backend/svcore/loop.py", "backend/svcore/launch/": "backend/svcore/launcher.py"}            # parts of a file that the tests know by the name of its door (loop.X)
TS_IMPORT = re.compile(r'''^\s*(import|export)\s+(type\s+)?([^;"']*?\bfrom\s+)?["'](\.[^"']+)["']''', re.M)
TS_LAZY = re.compile(r'''import\(\s*["'](\.[^"']+)["']\s*\)''')


def sh(*a):
    return subprocess.run(a, cwd=ROOT, capture_output=True, text=True).stdout


def read(f):
    with open(os.path.join(ROOT, f), encoding="utf-8") as h:
        return h.read()


def files():
    fs = [f for f in sh("git", "ls-files", "-co", "--exclude-standard", "backend", "frontend/src").split("\n") if f and os.path.exists(os.path.join(ROOT, f))]
    return ([f for f in fs if f.endswith(".py") and "/tests/" not in f], [f for f in fs if re.search(r"\.tsx?$", f) and ".test." not in f])


def py_graph(py):
    mods = {re.sub(r"\.__init__$", "", f[8:-3].replace("/", ".")): f for f in py}
    now, late, hidden, long = collections.defaultdict(set), collections.defaultdict(set), 0, []
    for f in py:
        me = f[8:-3].replace("/", ".")
        pkg = me[:-9] if me.endswith(".__init__") else me.rsplit(".", 1)[0]

        def visit(node, inside, typing):
            nonlocal hidden
            for n in ast.iter_child_nodes(node):
                fn = inside or isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and (n.end_lineno or 0) - n.lineno > LONG:
                    long.append((n.end_lineno - n.lineno, f"{f}:{n.name}"))
                names = []
                if isinstance(n, ast.Import):
                    names = [a.name for a in n.names]
                elif isinstance(n, ast.ImportFrom):
                    b = n.module or ""
                    if n.level:
                        q = pkg.split(".")
                        b = ".".join(q[:len(q) - n.level + 1] + ([b] if b else []))
                    subs = [f"{b}.{a.name}" for a in n.names]
                    names = [s if s in mods else b for s in subs]           # `from app import store` needs store, not only app
                hit = {mods[m] for m in names if m in mods} - {f}
                if hit:
                    (late if fn or typing else now)[f] |= hit
                    hidden += fn
                visit(n, fn, typing or (isinstance(n, ast.If) and "TYPE_CHECKING" in ast.dump(n.test)))
        visit(ast.parse(read(f)), False, False)
    return now, late, hidden, sorted(long, reverse=True)


def ts_graph(ts):
    have, now, late = set(ts), collections.defaultdict(set), collections.defaultdict(set)

    def at(f, m):
        b = os.path.normpath(os.path.join(os.path.dirname(f), m)).replace(os.sep, "/")
        return next((b + e for e in ("", ".ts", ".tsx", "/index.ts") if b + e in have), None)
    for f in ts:
        s = read(f)
        for m in TS_IMPORT.finditer(s):
            only_types = m[2] or re.fullmatch(r"\s*\{(\s*type\s+[\w$]+(\s+as\s+\w+)?\s*,?)+\s*\}\s*from\s+", m[3] or "")
            t = at(f, m[4])
            if t and t != f:
                (late if only_types else now)[f].add(t)
        for m in TS_LAZY.finditer(s):
            t = at(f, m[1])
            if t:
                late[f].add(t)
    return now, late


def circles(G):
    """the strongly connected parts of more than one file, the largest first (Tarjan, no recursion)"""
    idx, low, on, st, out = {}, {}, set(), [], []
    for root in list(G):
        if root in idx:
            continue
        work = [(root, iter(sorted(G.get(root, ()))))]
        idx[root] = low[root] = len(idx); st.append(root); on.add(root)
        while work:
            v, it = work[-1]
            for w in it:
                if w not in idx:
                    idx[w] = low[w] = len(idx); st.append(w); on.add(w)
                    work.append((w, iter(sorted(G.get(w, ())))))
                    break
                if w in on:
                    low[v] = min(low[v], idx[w])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[v])
                if low[v] == idx[v]:
                    c = []
                    while True:
                        w = st.pop(); on.discard(w); c.append(w)
                        if w == v:
                            break
                    if len(c) > 1:
                        out.append(sorted(c))
    return sorted(out, key=len, reverse=True)


def measure():
    py, ts = files()
    pnow, _, hidden, long = py_graph(py)
    tnow, _ = ts_graph(ts)
    size = {f: read(f).count("\n") for f in py + ts}
    pc, tc = circles(pnow), circles(tnow)
    return {"files in circles, backend": sum(map(len, pc)), "files in circles, frontend": sum(map(len, tc)),
            "imports hidden in functions, backend": hidden, "functions over 100 lines, backend": len(long),
            "files over 1000 lines": sum(n > 1000 for n in size.values()),
            "svcore needs app": sum(any(w.startswith("backend/app/") for w in pnow[f]) for f in py if f.startswith("backend/svcore/"))}


GROW = 50           # lines a file over 1,000 may gain before it is said: loop.py went from 2,840 to 3,752 in five days, and only the number of such files was counted


def grown(old, now) -> dict:
    """{file: (lines when it was locked, lines now)} of the files over 1,000 lines that grew by more than GROW since"""
    return {f: (old[f], n) for f, n in now.items() if f in old and n > old[f] + GROW}


def check(update):
    now = measure()
    large = {f: n for f, n in ((f, read(f).count("\n")) for side in files() for f in side) if n > 1000 and "/tests/" not in f}
    old = json.load(open(BASE, encoding="utf-8")) if os.path.exists(BASE) else {}
    worse = {k: (old[k], v) for k, v in now.items() if k in old and v > old[k]}
    long = grown(old.get("large", {}), large)
    if update or not old:
        with open(BASE, "w", encoding="utf-8", newline="\n") as h:
            json.dump({**now, "large": large}, h, indent=1)
            h.write("\n")
        print("locked:", now)
        return 0
    for k, (a, b) in worse.items():
        print(f"WORSE  {k}: {a} -> {b}")
    for f, (a, b) in long.items():
        print(f"WORSE  {f}: {a} -> {b} lines. Put the new part in a file of its own beside it (as svcore/launch/ is behind launcher.py); --update only with the reason in the commit")
    if worse:
        print("  Put what both files need in a third one, or give the function what it needs as an argument (docs/dev/ARCHITECTURE.md).\n"
              "  `python tools/arch.py cuts` says which import closes a circle.")
    if worse or long:
        return 1
    gain = {k: f"{old[k]} -> {v}" for k, v in now.items() if v < old.get(k, v)}
    print("arch: no worse" + (f"; better: {gain} (--update locks it in)" if gain else ""))
    return 0


def cuts(which):
    py, ts = files()
    G = py_graph(py)[0] if which == "py" else ts_graph(ts)[0]
    G = {k: set(v) for k, v in G.items()}
    for _ in range(14):
        cs = circles(G)
        if not cs:
            break
        big = set(cs[0])
        best = None
        # a cut is one file letting go of another; try the edges into the files most needed, and out of them
        for a in big:
            for b in sorted(G[a] & big):
                G[a].discard(b)
                left = sum(map(len, circles({k: G.get(k, set()) & big for k in big})))
                G[a].add(b)
                if best is None or left < best[0]:
                    best = (left, a, b)
        left, a, b = best
        G[a].discard(b)
        print(f"{len(big):4d} -> {left:4d}   {a}  lets go of  {b}", flush=True)


def where(word):
    pat = re.compile(rf"\b{re.escape(word)}\b")
    fs = [f for f in sh("git", "ls-files", "backend", "frontend/src", "tests", "tools", "docs").split("\n") if re.search(r"\.(py|tsx?|html|css|md)$", f) and "docs/dev/" not in f]
    made = re.compile(rf"(def|class|function|const|let|type|interface|enum)\s+{re.escape(word)}\b|^{re.escape(word)}\s*[:=]", re.M)
    rows = collections.defaultdict(list)
    for f in fs:
        s = read(f)
        n = len(pat.findall(s))
        if not n:
            continue
        kind = "tests" if "/tests/" in f or f.startswith("tests/") or ".test." in f else "docs" if f.endswith(".md") else "words" if "/i18n/" in f else "made" if made.search(s) else "used"
        at = [s[:m.start()].count("\n") + 1 for m in (made if kind == "made" else pat).finditer(s)][:3]
        rows[kind].append(f"{f}:{','.join(map(str, at))} ({n})")
    for k in ("made", "used", "tests", "words", "docs"):
        if rows[k]:
            print(f"{k}:\n  " + "\n  ".join(rows[k][:25]) + (f"\n  and {len(rows[k]) - 25} more" if len(rows[k]) > 25 else ""))


def changed(ref):
    """{file: the numbers of its lines that changed} - against the merge base, with what is not committed"""
    base = sh("git", "merge-base", ref, "HEAD").strip() or ref
    out, f = {}, None
    for line in sh("git", "diff", "-U0", base).split("\n"):
        if line.startswith("+++ "):
            f = line[6:] if line.startswith("+++ b/") else None
            if f:
                out[f] = set()
        elif line.startswith("@@") and f:
            m = re.search(r"\+(\d+)(?:,(\d+))?", line)
            out[f] |= set(range(int(m[1]), int(m[1]) + max(1, int(m[2] or 1))))
    for f in sh("git", "ls-files", "-o", "--exclude-standard").split("\n"):
        if f:
            out[f] = set(range(1, 10 ** 5))
    return out


def stem_of(f):
    return os.path.basename(os.path.dirname(f)) if f.endswith("__init__.py") else os.path.splitext(os.path.basename(f))[0]


def door_of(f):
    return next((door for parts, door in DOORS.items() if f.startswith(parts)), None)


def test_files():
    return [t for t in sh("git", "ls-files", "-co", "--exclude-standard", "backend/tests").split("\n")
            if re.search(r"/test_\w+\.py$", t) and os.path.exists(os.path.join(ROOT, t))]


def named_after(t, stem):
    return f"_{stem}_" in f"_{os.path.basename(t)[5:-3]}_"


def nearness(tests, changed):
    """{test file: how close it is to the changed files} - 0: named after one of them or imports it, 1: says its name, 2: only passes through it"""
    stems = {re.escape(stem_of(f)): stem_of(f) for f in [*changed, *filter(None, map(door_of, changed))] if f.startswith(("backend/", "tools/")) and not f.startswith("backend/tests/test_")}
    screen = [re.escape(os.path.basename(f)) for f in changed if f.startswith("frontend/src/")]
    out = dict.fromkeys(tests, 2)
    for t in tests:
        s = read(f"backend/{t}")
        if any(re.search(rf"\b{name}\b", s) for name in screen):          # it reads that very file
            out[t] = 0
        for pat, stem in stems.items():
            if named_after(t, stem) or re.search(rf"^\s*(?:from\s+[\w.]*\b{pat}\b|(?:from\s+[\w.]+\s+)?import\b.*\b{pat}\b)", s, re.M):
                out[t] = 0
            elif out[t] and re.search(rf"\b{pat}\b", s):
                out[t] = 1
    return out


def outside_functions(source, lines):
    """did a line of code change that is in no function: a table, a constant, a class body, a decorator"""
    inside = set()
    for n in ast.walk(ast.parse(source)):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            inside |= set(range(n.lineno, (n.end_lineno or n.lineno) + 1))
    rows = source.split("\n")
    return any(i <= len(rows) and rows[i - 1].strip() and not rows[i - 1].lstrip().startswith("#") for i in lines - inside)


def outside_names(source, lines):
    """the names that a change outside every function gives a value to (a constant, a table, an import) - None when a changed line is anything
    else there (a class's body, a decorator, a call that runs as the file loads): nothing narrower than the file's name is then safe"""
    tree = ast.parse(source)
    rows, left, names = source.split("\n"), set(), set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            lines = lines - set(range(n.lineno, (n.end_lineno or n.lineno) + 1))
    left = {i for i in lines if i <= len(rows) and rows[i - 1].strip() and not rows[i - 1].lstrip().startswith("#")}
    for n in tree.body:
        span = set(range(n.lineno, (n.end_lineno or n.lineno) + 1))
        if not span & left:
            continue
        gives = given(n)
        if gives is None and isinstance(n, (ast.Import, ast.ImportFrom)) and not any(a.name == "*" for a in n.names):
            gives = {(a.asname or a.name).split(".")[0] for a in n.names}
        if gives is None:
            return None
        names |= gives
        left -= span
    return None if left else names


def given(n):
    """the names a plain assignment gives a value to; None for any other statement"""
    targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, ast.AnnAssign) else []
    return {t.id for t in targets} if targets and all(isinstance(t, ast.Name) for t in targets) else None


def modules():
    """{file: (its source, its tree)} of the backend's own Python, without the tests"""
    out = {}
    for f in sh("git", "ls-files", "-co", "--exclude-standard", "backend").split("\n"):
        if f.endswith(".py") and "/tests/" not in f and os.path.exists(os.path.join(ROOT, f)):
            source = read(f)
            out[f] = (source, ast.parse(source))
    return out


def readers(f, names, tm):
    """The tests of the functions that READ one of these names of the file f: its own, those of every file that imports the name (under any name)
    or says <module>.<name>, and on through the constants made of it; and the tests that say the name. None when that cannot be followed: it is read
    by something that runs as a file loads, by a function no measured run knows, by nothing at all, through a string or `import *`."""
    mods, out, said, read_by_any, cut = modules(), set(), set(), False, set()
    todo, done = [(f, x) for x in names], set()
    while todo:
        home, name = todo.pop()
        if (home, name) in done:
            continue
        done.add((home, name))
        said.add(name)
        stems = {stem_of(x) for x in (home, door_of(home)) if x}                 # launcher.X is the X of a part of it
        for g, (source, tree) in mods.items():
            if g != home and not any(x in source for x in stems):
                continue
            local, aliases = {name} if g == home else set(), set()                # what g calls the name, and the module
            typing = {m for n in tree.body if isinstance(n, ast.If) and "TYPE_CHECKING" in ast.dump(n.test) for x in n.body for m in ast.walk(x)}
            for n in ast.walk(tree):
                if n in typing:                                                      # (what mypy alone reads runs nowhere)
                    continue
                if isinstance(n, ast.ImportFrom):
                    if (n.module or "").split(".")[-1] in stems:
                        if any(a.name == "*" for a in n.names):
                            return None
                        local |= {a.asname or a.name for a in n.names if a.name == name}
                    aliases |= {a.asname or a.name for a in n.names if a.name in stems}
                elif isinstance(n, ast.Import):
                    aliases |= {a.asname or a.name.split(".")[-1] for a in n.names if a.name.split(".")[-1] in stems}
            if any(isinstance(n, ast.Constant) and n.value == name for n in ast.walk(tree)) and (g == home or aliases):
                return None                                                          # getattr(module, "NAME"), globals()["NAME"]

            def reads(node):
                return any((isinstance(m, ast.Name) and isinstance(m.ctx, ast.Load) and m.id in local)
                           or (isinstance(m, ast.Attribute) and m.attr == name and ast.unparse(m.value).split(".")[-1] in aliases) for m in ast.walk(node))
            if not local and not aliases:
                continue
            for n in ast.walk(tree):
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and reads(n):
                    known = tm["files"].get(g[8:], {}).get(n.name)
                    if not known:
                        return None
                    out |= set(known)
                    read_by_any = True
                    if len(known) >= MOST:                                           # the map kept the closest only: others run it too
                        cut.add(stem_of(door_of(g) or g))                            # (no test says a part's name: they say loop.X)
            loading = list(tree.body)                                                # what runs as the file loads: the module's and the classes' own lines
            while loading:
                n = loading.pop()
                if isinstance(n, ast.ClassDef):
                    if any(reads(x) for x in [*n.bases, *n.decorator_list]):
                        return None
                    loading += [x for x in n.body if not isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef))]
                elif not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Import, ast.ImportFrom)) and reads(n):
                    gives = given(n) if n in tree.body else None
                    if gives is None:
                        return None
                    todo += [(g, x) for x in gives]
                    read_by_any = True
            if g != home:
                todo += [(g, x) for x in local]                                      # (g hands it on under its own name)
    if not read_by_any:
        return None
    def saying(words, named):
        word = re.compile("|".join(rf"\b{re.escape(x)}\b" for x in words) or "$^")
        return {t[8:] for t in test_files() if word.search(read(t)) or any(named_after(t, x) for x in named)}
    # for a list that was cut, the tests that say the reader's module - of those the file's own name would have brought, never more
    return {f"tests/{tm['tests'][t]}" for t in out} | saying(said, {stem_of(x) for x in (f, door_of(f)) if x}) | (saying(cut, cut) & by_name(f) if cut else set())


def by_name(f):
    """The tests that know a backend file by its name: those named after it or that say its name, and those that know the files that import it.
    For a file the map does not know (made after the last measured run), and for a change outside every function that `readers` cannot follow."""
    stem = stem_of(f)
    word = re.compile(rf"\b{re.escape(stem)}\b")
    out = {t[8:] for t in test_files() if named_after(t, stem) or word.search(read(t))}
    tm = json.load(open(TESTMAP, encoding="utf-8")) if os.path.exists(TESTMAP) else {"tests": [], "files": {}}
    near = {g for g in sh("git", "ls-files", "-co", "--exclude-standard", "backend").split("\n") if g.endswith(".py") and "/tests/" not in g and g != f
            and os.path.exists(os.path.join(ROOT, g)) and re.search(rf"^\s*(from|import)\b.*\b{re.escape(stem)}\b", read(g), re.M)}
    return out | (by_name(door_of(f)) if door_of(f) else set()) | {f"tests/{tm['tests'][t]}" for g in near for t in tm["files"].get(g[8:], {}).get("*", ())}


def naming(changed):
    """The backend test files that name a changed file the map does not follow: a tool, a test's helper, a data file, a file of the screen they read."""
    words = []
    for f in changed:
        stem, ext = os.path.splitext(os.path.basename(f))
        if ext == ".py" and (f.startswith(("tools/", ".claude/hooks/")) or (f.startswith("backend/tests/") and not stem.startswith("test_") and stem != "conftest")):
            words.append(rf"^\s*(?:from|import)\b.*\b{re.escape(stem)}\b|\b{re.escape(stem)}\.py\b")
        elif ext not in (".py", ".md") and f.startswith(("backend/", "tools/", "examples/", "docs/dev/study", "frontend/src/")) and ".test." not in f:
            words.append(rf"\b{re.escape(stem + ext)}\b")
    if not words:
        return set()
    pat = re.compile("|".join(words), re.M)
    return {t[8:] for t in test_files() if pat.search(read(t))}


def touched(ref):
    """(the backend test files that know what changed since ref, the changed files of the screen, the e2e files with how closely each knows it)"""
    ch = changed(ref)
    tm = json.load(open(TESTMAP, encoding="utf-8")) if os.path.exists(TESTMAP) else {"tests": [], "files": {}}
    back, e2e = set(), collections.Counter()
    for f, lines in ch.items():
        if re.match(r"backend/tests/test_\w+\.py$", f):
            back.add(f[8:])
        if re.match(r"tests/e2e/test_\w+\.py$", f):
            e2e[f] += 100
        if f.endswith(".py") and f.startswith("backend/") and "/tests/" not in f and os.path.exists(os.path.join(ROOT, f)):
            known = tm["files"].get(f[8:])
            if known is None:
                back |= by_name(f)
                continue
            source, hit = read(f), set()
            if outside_functions(source, lines):
                names = outside_names(source, lines)
                narrow = readers(f, names, tm) if names is not None else None
                wide = by_name(f)
                back |= wide if narrow is None or len(narrow) > len(wide) else narrow
            for n in ast.walk(ast.parse(source)):
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and lines & set(range(n.lineno, (n.end_lineno or n.lineno) + 1)):
                    hit |= set(known.get(n.name, ()))
            back |= {f"tests/{tm['tests'][t]}" for t in (hit or known.get("*", ()))}
    # the screen: an e2e file knows a changed part by its classes, its labels' keys or its test ids
    words = collections.Counter()
    for f, lines in ch.items():
        if re.search(r"\.tsx?$", f) and ".test." not in f and os.path.exists(os.path.join(ROOT, f)):
            for i, row in enumerate(read(f).split("\n"), 1):
                if i in lines:
                    for m in re.finditer(r'className="([^"{]+)"|data-testid="([^"]+)"', row):
                        words.update(w for w in (m[1] or m[2]).split() if "-" in w and len(w) > 5)
    e2efiles = [f for f in sh("git", "ls-files", "tests/e2e").split("\n") if re.search(r"/test_\w+\.py$", f)]
    for f in e2efiles:
        s = read(f)
        for w in words:
            if re.search(rf"(?<![\w-]){re.escape(w)}(?![\w-])", s):
                e2e[f] += 1
    return {f for f in back if os.path.exists(os.path.join(ROOT, "backend", f))}, [f for f in ch if re.search(r"^frontend/src/.*\.tsx?$", f)], e2e


def tests(ref):
    back, tsx, e2e = touched(ref)
    if back:
        print(f"cd backend && python -m pytest -q -n auto --dist worksteal {' '.join(sorted(back))}")
    if tsx:
        print(f"cd frontend && npx vitest related --run {' '.join(f[9:] for f in tsx)}")
    if e2e:
        print("e2e, the closest first: " + " ".join(f[10:-3] for f, _ in e2e.most_common(20)))
    if not (back or tsx or e2e):
        print("nothing that a test knows has changed")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    arg = next((a for a in sys.argv[2:] if not a.startswith("-")), None)
    if cmd == "check":
        sys.exit(check("--update" in sys.argv))
    {"cuts": lambda: cuts(arg or "ts"), "where": lambda: where(arg or ""), "tests": lambda: tests(arg or "origin/main")}.get(cmd, lambda: print(__doc__))()
