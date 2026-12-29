"""What a study run by each engine in each way of running leaves behind, written down before the study engine was cut in parts
(ARCH-2): the study file, the folders' tree, every command and exit code, each table, the report, what the round's log says.
test_studies_same.py holds the code to it. Times, process numbers and this computer's folders are taken out; the rest is as it is.

    cd backend && python tests/study_recorder.py tests/data/studies_1_64.json.gz [case ...]     # only to ADD a case"""
import csv
import gzip
import io
import json
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
ENGINES = ("pool", "near", "genetic", "external", "manual")
MODES = ("one_at_a_time", "parallel", "wrapper", "envelope_json")
# what differs between two runs of the same thing: the clock, the process, the computer
TIMES = {"started", "finished", "at", "t0", "t1", "pid", "born", "host", "seconds", "since", "mtime", "collected_at", "stopped_at", "date", "times", "here",
         "took_s", "ends_at", "elapsed_s"}
PROGRAM = '''import json, os, sys
p = json.load(open(sys.argv[1])); a = p["a"]; out = p["out"]
again = os.path.join(p["study_dir"], "tried_%g" % a)
print("a =", a)
if a == 5 and not os.path.exists(again):
    open(again, "w").close(); sys.exit("a = 5 fails the first time")
if a == 4 and p.get("lost"):
    sys.exit(0)
os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
y = (a - 3) ** 2 + 0.25
if out.endswith(".json"):
    open(out, "w").write(json.dumps({"answer": {"y": y}, "run": p["run_id"]}))
elif p.get("series"):
    open(out, "w").write("t,x\\n" + "".join("%d,%g\\n" % (t, t * y) for t in range(5)))
else:
    open(out, "w").write("a,y,run_id\\n%s,%s,%s\\n" % (a, y, p["run_id"]))
'''
WORDS = '''import json, os, sys
a = sys.argv[1:]
if a[0] == "-sweep":
    with open("permutations/permutations.json") as f:
        a = dict(json.load(f))[a[1]].split()
out, n = a[0].strip("'\\""), int(a[1]); d = {a[2 + 2 * i]: a[3 + 2 * i] for i in range(n)}
os.makedirs(out, exist_ok=True)
x = float(d["a"])
with open(os.path.join(out, "A%s%s.csv" % (d["a"], "_s" + a[-1] if len(a) > 2 + 2 * n else "")), "w") as f:
    f.write("a,y\\n%s,%s\\n" % (d["a"], (x - 3) ** 2))
'''
SAMPLES = '''import json, os, random, sys
out, seed, count, a = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4])
os.makedirs(os.path.dirname(out), exist_ok=True)
with open(out, "w") as f:
    f.write("a,sample,y\\n")
    for k in range(count):
        f.write("%g,%d,%.9g\\n" % (a, k, (a - 3) ** 2 + random.Random(seed + k).random()))
'''
LIST = '''import runpy, sys, os
for f in open(sys.argv[1]).read().splitlines():
    sys.argv = ["one.py", f]
    try:
        runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "one.py"), run_name="__main__")
    except SystemExit:
        pass
'''
MERGE = '''import glob, os, sys
rows = [x for f in sorted(glob.glob(os.path.join(sys.argv[1], "*.csv"))) for x in open(f).read().splitlines()[1:]]
open(sys.argv[2], "w").write("a,y,run_id\\n" + "".join(sorted(r + "\\n" for r in rows)))
print(len(rows), "rows")
'''
PARAMS = '{"run_id": "{{run_id}}", "a": {{a}}, "study_dir": "{{study_dir}}", "out": "{{results_file}}"%s}'
PER_RUN = {"submit_mode": "run", "local_workers": 1, "submit": [sys.executable, "{{study_dir}}/one.py", "{{params_file}}"], "params_name": "{{table}}/{{run_id}}.json",
           "params_template": PARAMS % "", "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv"}}
BY_WORDS = {"submit_mode": "run", "local_workers": 1, "submit": [sys.executable, "words.py", "{{results_dir}}", "{{param_count}}", "{{param_pairs}}"],
            "workdir": {"folder": "{{study_dir}}"}, "results": {"dir": "{{study_dir}}/results", "pattern": "A*.csv"}}
# a round that always waits for its whole time limit. With real programs (SV_REAL_RUNS) a busy computer needs more than a second to start one: more there,
# and written down as the 1 it was in 1.64
LIMIT_S = 15 if os.environ.get("SV_REAL_RUNS") else 1
# way of running -> (the launcher block, the study's other keys, what is done after round 1)
WAYS = {
    "a run's own command": (PER_RUN, {}, ("round", "rerun")),
    "the values on the command line, files named by them": (BY_WORDS, {}, ("round",)),
    "by its number": ({**BY_WORDS, "by_number": {"flag": "-sweep"}}, {}, ("round",)),
    "by its number, rows": ({**BY_WORDS, "by_number": {"format": "rows"}}, {}, ()),
    "a work folder each, tried again": ({**PER_RUN, "workdir": {"per_run": True}, "on_fail": {"retries": 1}}, {}, ()),
    "the first failure stops the round": ({**PER_RUN, "on_fail": {"then": "stop"}}, {}, ("round",)),
    "results by a glob": ({**PER_RUN, "results": {"glob": "results/{{table}}/{{run_id}}.csv"}}, {}, ("round",)),
    "results in JSON": ({**PER_RUN, "results": {"glob": "results/{{run_id}}.json", "format": "json", "json_keys": {"y": "answer.y"}}}, {}, ()),
    "results of a time series": ({**PER_RUN, "params_template": PARAMS % ', "series": 1', "results": {"glob": "results/{{run_id}}.csv", "format": "csv_series", "reduce": {"y": "last(x)"}}}, {}, ()),
    "a run that writes nothing": ({**PER_RUN, "params_template": PARAMS % ', "lost": 1'}, {}, ("round", "rerun")),
    "a wrapper": ({**PER_RUN, "submit_mode": "round", "local_workers": None, "run_as": "wrapper", "submit": [sys.executable, "{{study_dir}}/list.py", "{{params_files}}"]}, {}, ("round",)),
    "a launcher that gets the round": ({**PER_RUN, "submit_mode": "round", "local_workers": None, "submit": [sys.executable, "{{study_dir}}/list.py", "{{params_files}}"], "status": {"timeout_s": LIMIT_S, "settle_s": 0}}, {}, ()),
    "a farm's command per run": ({**PER_RUN, "local_workers": None, "poll": {"command": [sys.executable, "-c", "print('nothing waits')"], "every_s": 1}, "submit_returns": "queued", "status": {"settle_s": 0}}, {}, ()),
    "his own merge program": ({**PER_RUN, "merge": {"by": "command", "command": [sys.executable, "{{study_dir}}/merge.py", "{{results_dir}}", "{{out}}"]}}, {}, ("round",)),
    "samples, a run each": ({**PER_RUN, "submit": [sys.executable, "{{study_dir}}/samples.py", "{{results_file}}", "{{seed}}", "1", "{{a}}"], "params_template": None}, {"monte_carlo": {"count": 3}}, ("round",)),
    "samples inside a run": ({**PER_RUN, "submit": [sys.executable, "{{study_dir}}/samples.py", "{{results_file}}", "{{seed}}", "{{mc_count}}", "{{a}}"], "params_template": None}, {"monte_carlo": {"count": 3, "mode": "inside"}}, ()),
    "only written, then sent": (PER_RUN, {}, ("write", "send")),
}


def study(folder, launcher, more):
    for name, text in (("one.py", PROGRAM), ("words.py", WORDS), ("samples.py", SAMPLES), ("list.py", LIST), ("merge.py", MERGE)):
        with open(os.path.join(folder, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    d = {"version": 1, "name": "recorded", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"y": "output"}, "objective": {"expr": "y", "sense": "min"}}],
         "shared": [{"name": "a"}], "search": {"params": {"a": {"text": "1:1:9"}}}, "start": {"grid": 5, "scenarios": {"T1": {}}, "pick": {"how": "first", "n": 5}},
         "next": {"strategy": "pool", "pick": {"how": "first", "n": 3}}, "launcher": {k: v for k, v in launcher.items() if v is not None}, **more}
    path = os.path.join(folder, "recorded.svstudy.json")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f)
    return path


class Plain:
    """An answer without what differs between two runs of the same."""

    def __init__(self, folder):
        roots = {os.path.realpath(folder), folder}
        self.words = [(x, "<study>") for x in sorted(roots, key=len, reverse=True)] + [(sys.executable, "<python>"), (BACKEND, "<backend>")]
        self.words += [(a.replace("\\", "/"), b) for a, b in self.words] + [(a.replace("\\", "\\\\"), b) for a, b in self.words]

    def text(self, x):
        for a, b in self.words:
            x = x.replace(a, b)
        x = re.sub(r"old_\d{4}-\d\d-\d\d_\d{6}(_\d+)?", "old_<when>", x)
        x = re.sub(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d)?", "<when>", x)
        return x.replace("\\", "/").replace("\r\n", "\n")

    def __call__(self, v, key=""):
        if key in TIMES:
            return bool(v) or isinstance(v, (int, float)) and not isinstance(v, bool)          # (that it was said; not how much)
        if key == "timeout_s" and v == LIMIT_S:
            return 1
        if isinstance(v, dict):
            return {self.text(str(k)): self(x, k) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [self(x) for x in v]
        if isinstance(v, str):
            return self.text(v)
        if isinstance(v, int) and v > 10 ** 15:      # (a file's time, in the list of what the table was made of)
            return True
        return float(f"{v:.9g}") if isinstance(v, float) and v == v and abs(v) != float("inf") else repr(v) if isinstance(v, float) else v

    def table(self, text):
        rows = []
        for row in csv.reader(io.StringIO(text)):
            cells = []
            for c in row:
                try:
                    cells.append(f"{float(c):.9g}" if "." in c else c)
                except ValueError:
                    cells.append(self.text(c))
            rows.append(",".join(cells))
        return rows


def parts(v):
    """What the whole table was made of, without the files' sizes and times: a whole number is `0` or `0.0` in it by what was read before."""
    return {**v, "files": [x[0] for x in v["files"]], "table": True}


def left(path):
    """Everything the study's rounds left: {tree, study, rounds' files}."""
    from svcore import launcher as L
    from svcore import loop
    from svcore import study as S
    folder = os.path.dirname(path)
    plain = Plain(folder)
    out = {"tree": [], "files": {}}
    for d, dirs, fs in os.walk(folder):
        dirs[:] = sorted(x for x in dirs if x != "__pycache__")
        for f in sorted(fs):
            full = os.path.join(d, f)
            name = plain.text(os.path.relpath(full, folder))
            out["tree"].append(name)
            if not name.startswith("next/") and f != os.path.basename(path):
                continue
            if f in ("runs.jsonl", "submit.log") or "/logs/" in name or name.count("/") > 3 or f.endswith(("_runs.json", ".meta.json")):
                continue
            with open(full, encoding="utf-8", errors="replace") as h:
                text = h.read()
            if f.endswith(".json"):
                try:
                    v = plain(json.loads(text))
                    out["files"][name] = parts(v) if f.endswith(".parts.json") else v
                except ValueError:
                    out["files"][name] = plain.text(text)
            elif f.endswith(".csv"):
                out["files"][name] = plain.table(text)
    s = S.load(path)
    for r in s.history:
        rdir = L.round_dir(s, r)
        log = os.path.join(rdir, "submit.log")
        if os.path.isfile(log):                      # (runs side by side: their lines come in any order)
            with open(log, encoding="utf-8", errors="replace") as h:
                out["files"][f"round {r.round}: its log"] = sorted(x for x in plain.text(h.read()).splitlines() if x)
        st = L.status(S.load(path), r.round, collect=False, save=False)
        out["files"][f"round {r.round}: its state"] = plain({k: st[k] for k in ("counts", "finished", "duplicates", "runs", "report")})
    # (said since 1.65, SWP-1: how many combinations meet every limit, how far the nearest is - test_steer.py)
    out["files"]["points"] = plain([{k: v for k, v in p.items() if k not in ("meets", "away", "asked", "sets", "free", "spread", "within", "jumps")} for p in loop.points(s)])
    out["tree"].sort()
    return out


def any_order(got):
    """Runs side by side: which was first in a table, or took which number for its file, is chance."""
    def of(v):
        return {re.sub(r"statistics_\d+", "statistics_<n>", k): of(x) for k, x in v.items()} if isinstance(v, dict) else [of(x) for x in v] if isinstance(v, list) else \
            re.sub(r"statistics_\d+", "statistics_<n>", v) if isinstance(v, str) else v
    files = {}
    for k, v in got["files"].items():
        name = re.sub(r"statistics_\d+", "statistics_<n>", k)
        v = v[:1] + sorted(v[1:]) if k.endswith(".csv") else v
        files[name] = v if name == k else sorted([*files.get(name, []), *v])
    return {"tree": sorted(of(got["tree"])), "files": of(files)}


def run_case(name, folder):
    from signalviewer.study import main as cli
    from svcore import launcher as L
    from svcore import loop, study_cases
    from svcore import study as S
    engine, _, mode = name.partition(" x ")
    if mode in MODES:                                # (test_study_cases.py asks more of these)
        path = study_cases.make(mode, os.path.join(BACKEND, "..", "examples", "run_envelope"), os.path.join(folder, "c"))["path"]
        s = S.load(path)
        s.next.extra["strategy"] = engine
        if engine == "manual":
            s.next.extra["manual"] = {"envelope": {"Kp": "2", "Kd": "12:1:15"}, "pick": {"how": "spread", "n": 6}}
        S.save(s)
        keep, sys.stdout = sys.stdout, io.StringIO()
        try:
            code = cli(["loop", path, "--yes", "--local", "--max-rounds", "2"])
            said = sys.stdout.getvalue()
        finally:
            sys.stdout = keep
        got = left(path)
        if mode != "one_at_a_time":
            got = any_order(got)
        return {"exit": code, "said": [re.sub(r"\d+(\.\d+)? (s|min)\b", "<time>", x) for x in Plain(os.path.dirname(path)).text(said).splitlines()
                                      if not re.search(r"meets? every limit|^The nearest \(|^What keeps it out", x)], **got}
    launcher, more, then = WAYS[name]
    path, said = study(folder, launcher, more), []

    def did(what, f):
        try:
            out = f()
            said.append([what, Plain(folder)({k: v for k, v in out.items() if k in ("round", "runs", "code", "again", "submitted", "there", "command_text", "warnings")}) if isinstance(out, dict) else None])
        except (L.LauncherError, ValueError) as e:
            said.append([what, Plain(folder).text(f"{type(e).__name__}: {e}")])
    if then[:1] != ("write",):
        did("run", lambda: loop.run_round(S.load(path)))
    for what in then:
        did(what, {"round": lambda: loop.run_round(S.load(path)), "rerun": lambda: L.rerun_failed(S.load(path), 1, wait=True), "write": lambda: loop.write_next(S.load(path)),
                   "send": lambda: L.submit(S.load(path), wait=True)}[what])
    s = S.load(path)
    preview = L.commands_of(s, s.history[-1], s.history[-1].proposals[:2])
    return {"did": said, "preview": Plain(folder)({k: preview[k] for k in ("runs", "problems", "unsent", "program", "warnings")}), **left(path)}


CASES = [f"{e} x {m}" for m in MODES for e in ENGINES] + list(WAYS)


def differ(was, now, at=()):
    """What is not the same: [(where, was, now)]. Another system's last digit is no difference."""
    if isinstance(was, dict) and isinstance(now, dict):
        return [(at, "gone" if k in was else "new", k) for k in was.keys() ^ now.keys()] + [d for k in was.keys() & now.keys() for d in differ(was[k], now[k], (*at, k))]
    if at and str(at[-1]).endswith("its log") and was != now and sorted(map(str, was)) == sorted(map(str, now)):       # (of runs side by side, another writes first)
        return []
    if isinstance(was, list) and isinstance(now, list) and len(was) == len(now):
        return [d for i, (a, b) in enumerate(zip(was, now)) for d in differ(a, b, (*at, i))]
    if at[-2:] == ("failed_before", "command"):                 # (the sum of a command that has this machine's Python in it)
        return [] if re.fullmatch(r"[0-9a-f]+", str(was)) and re.fullmatch(r"[0-9a-f]+", str(now)) else [(at, was, now)]
    if os.name == "nt" and "before" in at and at[-1] == 0:          # (a result's size: its program ends a line with \\r\\n here)
        return [] if type(was) is type(now) else [(at, was, now)]
    x, y = (re.split(r"([-+]?\d+\.\d+(?:e[-+]?\d+)?)", str(t)) for t in (was, now))
    same = type(was) is type(now) and len(x) == len(y) and all(p == q or i % 2 and abs(float(p) - float(q)) <= 1e-6 * abs(float(p)) + 1e-9 for i, (p, q) in enumerate(zip(x, y)))
    return [] if same else [(at, was, now)]


def record(name):
    d = tempfile.mkdtemp(prefix="sv-studies-")
    try:
        return run_case(name, os.path.realpath(d))
    finally:
        shutil.rmtree(d, ignore_errors=True)               # (Windows may hold a file of it a moment longer: no fault of the study's)


def read(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


if __name__ == "__main__":
    sys.path[:0] = [BACKEND, HERE]
    os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp()
    to = sys.argv[1]
    have = read(to) if os.path.exists(to) else {}
    for c in sys.argv[2:] or CASES:
        have[c] = record(c)
        print(c, len(json.dumps(have[c])), flush=True)
    with gzip.GzipFile(to, "wb", mtime=0) as z:
        z.write(json.dumps(have, separators=(",", ":"), ensure_ascii=False).encode())
