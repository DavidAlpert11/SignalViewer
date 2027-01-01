"""Which backend tests run when. The layers, each inside the next:

  core      every change: the tests that add most lines per second, chosen from a measured run (tools/make_test_map.py) and kept in
            tools/test_layers.json. A test the file does not know yet is in core until the next measured run
  area      the test files that know what changed (`python tools/arch.py tests`)
  all       everything: at night and before a release
  system    not inside core by itself: the tests that start real programs (the app, a study's runs, git, TeX), the updates and the packages

  cd backend && python -m pytest --layer core -n auto        (or: all, system)
  python tools/layers.py check                                every test file belongs to a suite that runs; what is new, what is gone
  python tools/layers.py part backend 2/4                     the files of one part, the parts equal by measured time (GitHub's jobs)
  python tools/layers.py part e2e 1/8
  python tools/layers.py studies                              the files whose studies run by the tests' own clock (nightly.yml runs them with real programs)
  python tools/layers.py times e2e DIR                        the files' seconds from the junit files of a run (nightly.yml keeps them), or from its jobs' logs (*.txt)
  python tools/layers.py said e2e.xml                         a part's seconds as one line of its log
  python tools/layers.py gone [REF]                           the tests that were there at REF (default: origin/main, where the branch left it) and are not here: read each before a merge
  python tools/layers.py from-log LOG                         tools/test_layers.json and test_map.json out of the log of measure.yml's last job (or its artifact)

backend/tests/conftest.py takes its pytest hooks from here.
"""
import ast
import base64
import collections
import glob
import io
import json
import os
import re
import statistics
import subprocess
import sys
import tarfile
import xml.etree.ElementTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE = os.path.join(ROOT, "tools", "test_layers.json")
SUITES = {"backend": "backend/tests", "e2e": "tests/e2e"}
# fixed sleeps written in the browser tests (a number of milliseconds or seconds). A test waits for the end state; one that guards
# "nothing happens" says so beside it. The number only falls: lowered here with each one that goes
SLEEPS = 291
SLEEP = re.compile(r"(?:wait_for_timeout|time\.sleep)\(\s*[\d_.]+\s*\)")


def from_log(log) -> dict:
    """the two files of a measure, as the last job of measure.yml writes them in its log: {name: bytes}. Only these two, and only JSON"""
    lines = [re.sub(r"^\S+Z ", "", x).strip() for x in log.splitlines()]
    packed = base64.b64decode("".join(lines[lines.index("MEASURE-BEGIN") + 1:lines.index("MEASURE-END")]), validate=True)
    with tarfile.open(fileobj=io.BytesIO(packed)) as t:
        got = {name: t.extractfile(name).read() for name in ("test_layers.json", "test_map.json")}
    for text in got.values():
        json.loads(text)
    return got


def load():
    if not os.path.exists(FILE):
        return {"measured": {}, "backend": {}, "e2e": {}}
    with open(FILE, encoding="utf-8") as h:
        return json.load(h)


def save(got):
    """one line for each file: two branches that measured seldom meet in one"""
    def rows(x):
        return "{\n" + ",\n".join(f"{flat(k)}: {flat(v)}" for k, v in sorted(x.items())) + "\n}"
    with open(FILE, "w", encoding="utf-8", newline="\n") as h:
        h.write(f'{{"measured": {json.dumps(got["measured"])},\n"e2e": {rows(got["e2e"])},\n"backend": {rows(got["backend"])}}}\n')


def flat(x):
    return json.dumps(x, separators=(",", ":"), ensure_ascii=False)


def functions(path):
    """the test functions of a file, without importing it (a class's tests by their own names)"""
    with open(path, encoding="utf-8") as h:
        return {n.name for n in ast.walk(ast.parse(h.read())) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test")}


def short(nodeid):
    """backend/tests/test_a.py::TestX::test_b[x::y] -> test_b[x::y]"""
    head, bracket, case = nodeid.partition("[")
    return head.split("::")[-1] + bracket + case


def in_layer(row, name, layer):
    """name: a test without its file, `test_x` or `test_x[a-b]`; row: its file's entry, None for a file never measured.
    An entry's tests: {name: ""} known, only in all; "c" / "s" / "cs" in core, in system, in both; {"c": [cases], "s": [cases]} some of its cases"""
    bare, _, case = name.partition("[")
    if row is None or bare not in row["tests"]:
        return layer == "core"                                          # never silently in no layer
    says = row["tests"][bare]
    return layer[0] in says and (isinstance(says, str) or case[:-1] in says[layer[0]])


# ------------------------------------------------------------------ pytest (through backend/tests/conftest.py)
def pytest_addoption(parser):
    parser.addoption("--layer", choices=["core", "all", "system"], default="all", help="the layer to run (tools/layers.py)")
    parser.addoption("--area", default="", help="with --layer: test files that run whole beside it, with commas between (quick_check.py: what the change touched)")


def pytest_configure(config):
    config.sv_layers = load()["backend"] if config.getoption("--layer") != "all" else None
    config.sv_area = {os.path.basename(f)[:-3] for f in config.getoption("--area").split(",") if f}
    to = os.environ.get("SV_MEASURE")
    if to:
        config.pluginmanager.register(Recorder(to, hasattr(config, "workerinput")))


def pytest_ignore_collect(collection_path, config):
    """A file with nothing of the layer is not even imported: half of a quick run would be imports."""
    rows, layer = config.sv_layers, config.getoption("--layer")
    if rows is None or collection_path.stem in config.sv_area or not re.fullmatch(r"test_\w+\.py", collection_path.name):
        return None
    row = rows.get(collection_path.stem)
    if row is None or any(layer[0] in says for says in row["tests"].values()) or (layer == "core" and functions(collection_path) - set(row["tests"])):
        return None
    return True


def pytest_collection_modifyitems(config, items):
    if config.sv_layers is None:
        return
    layer, keep, out = config.getoption("--layer"), [], []
    for it in items:
        (keep if it.path.stem in config.sv_area or in_layer(config.sv_layers.get(it.path.stem), short(it.nodeid), layer) else out).append(it)
    if out:
        config.hook.pytest_deselected(items=out)
        items[:] = keep


class Recorder:
    """What make_test_map.py asks of a run: each test's seconds and the programs it started."""

    def __init__(self, folder, worker):
        self.to = os.path.join(folder, f"seen-{os.getpid()}.jsonl")
        self.worker = worker
        sys.addaudithook(self.heard)

    def write(self, row):
        with open(self.to, "a", encoding="utf-8") as h:
            h.write(json.dumps(row) + "\n")

    def heard(self, event, args):
        if event in ("subprocess.Popen", "os.fork", "os.posix_spawn"):
            what = args[1] if event == "subprocess.Popen" else event
            what = what if isinstance(what, str) else " ".join(map(str, what[:4]))
            self.write({"test": os.environ.get("PYTEST_CURRENT_TEST", "").rpartition(" ")[0], "started": what[:200]})

    def pytest_runtest_logreport(self, report):
        if not self.worker:
            self.write({"test": report.nodeid, "when": report.when, "s": round(report.duration, 3), "outcome": report.outcome})


# ------------------------------------------------------------------ the parts and the check
def suite_files(suite):
    fs = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", SUITES[suite]], cwd=ROOT, capture_output=True, text=True).stdout.split("\n")
    return sorted({f for f in fs if re.fullmatch(r"test_\w+\.py", os.path.basename(f)) and os.path.exists(os.path.join(ROOT, f))})


def parts(suite, n):
    """every file once: the longest first, each to the part that has least so far"""
    rows = load()[suite]
    known = {k: v["s"] for k, v in rows.items()}
    usual = statistics.median(known.values()) if known else 0           # nothing measured at all: by how many tests a file has
    size = {f: known.get(os.path.basename(f)[:-3], usual or len(functions(os.path.join(ROOT, f)))) for f in suite_files(suite)}
    out = [[0.0, []] for _ in range(n)]
    for f in sorted(size, key=lambda f: (-size[f], f)):
        least = min(out, key=lambda p: p[0])
        least[0] += size[f]
        least[1].append(f)
    return [sorted(p[1]) for p in out]


def times(suite, folder):
    """from the junit files of a run, or from its logs (each part says its own there: `said`)"""
    got, took = load(), collections.Counter()
    for p in glob.glob(os.path.join(folder, "**", "*.txt"), recursive=True):
        with open(p, encoding="utf-8", errors="replace") as h:
            for m in re.findall(r"files' seconds: (\{.*\})", h.read()):
                took.update(json.loads(m))
    for p in glob.glob(os.path.join(folder, "**", "*.xml"), recursive=True):
        for t in xml.etree.ElementTree.parse(p).getroot().iter("testcase"):
            took[next(x for x in t.get("classname").split(".") if x.startswith("test_"))] += float(t.get("time") or 0)
    for k, v in took.items():
        got[suite].setdefault(k, {})["s"] = round(v, 1)
    save(got)
    print(f"{suite}: {len(took)} files, {sum(took.values()) / 60:.0f} minutes")


def said(junit):
    """one line for the log of a run: each file's seconds"""
    took = collections.Counter()
    for t in xml.etree.ElementTree.parse(junit).getroot().iter("testcase"):
        took[next(x for x in t.get("classname").split(".") if x.startswith("test_"))] += float(t.get("time") or 0)
    print("files' seconds: " + json.dumps({k: round(v, 1) for k, v in took.items()}))


def _tests(ref) -> set:
    """The names of the tests at a commit (None: as the files are now)."""
    got = subprocess.run(["git", "grep", "-hoE", *([] if ref else ["--untracked"]), "def test_[A-Za-z0-9_]+", *([ref] if ref else []), "--", *SUITES.values()], cwd=ROOT, capture_output=True, text=True).stdout
    return set(got.replace("def ", "").split())


def gone(ref) -> list:
    """A new file written over an old one took seven tests with it, and the report said "new" (2027-01-01): a test that leaves is said."""
    base = subprocess.run(["git", "merge-base", ref, "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip() or ref
    return sorted(_tests(base) - _tests(None))


def sleeps():
    total = 0
    for f in glob.glob(os.path.join(ROOT, SUITES["e2e"], "*.py")):
        with open(f, encoding="utf-8") as h:
            total += len(SLEEP.findall(h.read()))
    return total


def check():
    """0 when every file with tests is one a suite runs, and the browser tests sleep no more than they did"""
    rows = load()["backend"]
    run = {f for s in SUITES for f in suite_files(s)}
    lost = []
    for f in subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "*.py"], cwd=ROOT, capture_output=True, text=True).stdout.split("\n"):
        if f and f not in run and f.startswith(tuple(SUITES.values())) and "/data/" not in f and os.path.exists(os.path.join(ROOT, f)) and functions(os.path.join(ROOT, f)):
            lost.append(f)
    have = {os.path.basename(f)[:-3]: functions(os.path.join(ROOT, f)) for f in suite_files("backend")}
    twice = len(suite_files("backend")) - len(have)
    new = {f"{k}::{t}" for k, ts in have.items() for t in ts - set(rows.get(k, {"tests": ()})["tests"])}
    gone = {f"{k}::{t}" for k, r in rows.items() for t in {t for t, says in r["tests"].items() if "c" in says} - have.get(k, set())}
    for f in lost:
        print(f"IN NO LAYER  {f}: it has tests, and pytest reads only test_*.py")
    if twice:
        print("IN NO LAYER  two backend test files have one name: the layers know a file by its name")
    unknown = sum(k not in rows for k in have)
    print(f"layers: {len(have)} files, {sum(map(len, have.values()))} tests. NEVER MEASURED: {len(new)} tests"
          + (f", {unknown} whole files among them" if unknown else "") + (" (in core until they are, however slow)" if new else "")
          + f"; {len(gone)} of core no longer there" + (" - time to measure anew (gh workflow run measure, or python tools/make_test_map.py)" if len(new) + len(gone) > 150 else ""))
    slept = sleeps()
    if slept > SLEEPS:
        print(f"MORE FIXED SLEEPS  {slept} in tests/e2e, {SLEEPS} before: wait for the end state instead (expect, wait_for_function, "
              "test_features.py frames / settled / camera_rests)")
    elif slept < SLEEPS:
        print(f"fixed sleeps in tests/e2e: {slept} - set SLEEPS in tools/layers.py to it, so that it does not grow back")
    return 1 if lost or twice or slept > SLEEPS else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["part"] and len(a) == 3 and a[1] in SUITES and re.fullmatch(r"\d+/\d+", a[2]):
        k, n = map(int, a[2].split("/"))
        if not 1 <= k <= n:
            sys.exit(f"part {a[2]}: from 1/{n} to {n}/{n}")
        print(" ".join(parts(a[1], n)[k - 1]))
    elif a[:1] == ["times"] and len(a) == 3 and a[1] in SUITES:
        times(a[1], a[2])
    elif a[:1] == ["said"] and len(a) == 2:
        said(a[1])
    elif a[:1] == ["gone"] and len(a) <= 2:
        was = gone(a[1] if len(a) == 2 else "origin/main")
        print("\n".join(f"GONE  {x}" for x in was) or "no test is gone")
    elif a[:1] == ["from-log"] and len(a) == 2:
        with open(a[1], encoding="utf-8") as h:
            for name, text in from_log(h.read()).items():
                with open(os.path.join(ROOT, "tools", name), "wb") as out:
                    out.write(text)
    elif a == ["studies"]:
        print(" ".join(f for f in suite_files("backend") if re.search(r"^from study_clock import", open(os.path.join(ROOT, f), encoding="utf-8").read(), re.M)))
    elif a == ["check"]:
        sys.exit(check())
    else:
        sys.exit(__doc__)
