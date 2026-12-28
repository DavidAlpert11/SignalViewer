"""B1 - B4 (svcore/launcher.py, svcore/sweep/io.py): a round's merge runs ONCE, when the round has ended - every run's
process ended, every result in (fully written: settled, or its done marker), the time limit, the queue check, Stop now
- and the report says why (`ended.reason`); *Merge now* on a round still running or stopped (a snapshot: `partial`,
the runs without a result listed); the collection keeps every row of a run (a Monte Carlo run writes a row per
sample), matched by name / run_id / inputs without a step per row, and the whole table grows by the new round only;
results files with empty lines, empty cells, rows of empty cells or a header only are read (what was skipped said)."""
import json
import os
import sys

import pandas as pd
import pytest
from study_clock import no_waiting, real, time  # noqa: F401
from fastapi.testclient import TestClient

from svcore import launcher as L
from svcore import study as S
from svcore.sweep import io as sio

# a farm's submit: queues each run (a process of its own writes its result after DELAY s, ROWS rows) and returns at
# once; a = LOST (default 3) never comes back
SUBMIT = r'''
import json, os, subprocess, sys
f, delay, rows, lost = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4])
p = json.load(open(f))
if p["a"] != lost:
    body = "".join("%s,%s,%d,%s\n" % (p["a"], p["a"] * 2 + k, k, p["run_id"]) for k in range(rows))
    job = ("import os, sys, time; time.sleep(%r); os.makedirs(os.path.dirname(sys.argv[1]), exist_ok=True); "
           "open(sys.argv[1], 'w').write('a,y,sample,run_id\\n' + %r)" % (delay, body))
    subprocess.Popen([sys.executable, "-c", job, p["out"]], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
'''

# the user's merge program: every result file into {{out}}; each run of it counted in merges.txt
MERGE = r'''
import glob, os, sys
src, out, count = sys.argv[1], sys.argv[2], sys.argv[3]
open(count, "a").write("merged\n")
rows = []
for f in sorted(glob.glob(os.path.join(src, "*.csv"))):
    rows += [x for x in open(f).read().splitlines()[1:] if x.strip()]
open(out, "w").write("a,y,sample,run_id\n" + "".join(r + "\n" for r in rows))
'''

# one run on this PC: a = 1, 2 write at once, the others sleep (stopped halfway)
LOCAL = r'''
import json, os, sys, time
p = json.load(open(sys.argv[1]))
if p["a"] > 2:
    time.sleep(30)
os.makedirs(os.path.dirname(p["out"]), exist_ok=True)
open(p["out"], "w").write("a,y,run_id\n%s,%s,%s\n" % (p["a"], p["a"] * 2, p["run_id"]))
'''


def _study(tmp, launcher, values="1, 2, 3, 4", history=None):
    (tmp / "submit.py").write_text(SUBMIT)
    (tmp / "merge.py").write_text(MERGE)
    (tmp / "local.py").write_text(LOCAL)
    d = {"version": 1, "name": "ends", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"y": "output"},
                                                   "objective": {"expr": "y", "sense": "min"}}],
         "shared": [{"name": "a"}], "search": {"params": {"a": {"text": values}}},
         "start": {"grid": 4, "scenarios": {"T1": {}}, "pick": {"how": "all"}},
         "launcher": {"params_name": "{{table}}/{{run_id}}.json",
                      "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "out": "{{results_file}}"}',
                      "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv"}, **launcher}}
    if history is not None:
        d["history"] = history
    path = tmp / "ends.svstudy.json"
    path.write_text(json.dumps(d))
    if history is None:
        from svcore import loop
        loop.start_round(S.load(str(path)))
    return S.load(str(path))


def _farm(tmp, delay=1.2, rows=1, merge=True, lost=3, history=None, **more):
    m = {"merge": {"by": "command", "command": [sys.executable, str(tmp / "merge.py"), "{{results_dir}}", "{{out}}",
                                                 str(tmp / "merges.txt")]}} if merge else {}
    return _study(tmp, {"submit": [sys.executable, str(tmp / "submit.py"), "{{params_file}}", str(delay), str(rows), str(lost)],
                        "submit_mode": "run", "submit_returns": "queued", **m, **more}, history=history)


def _rdir(s):
    return L.round_dir(s, s.history[-1])


def _merges(tmp):
    p = tmp / "merges.txt"
    return len(p.read_text().splitlines()) if p.exists() else 0


def _record(s):
    return json.load(open(os.path.join(_rdir(s), L.SUBMIT_JSON)))


# ------------------------------------------------------------------ B1: the merge once, when the round has ended

def test_a_queued_farm_is_merged_once_after_its_results_came_back(tmp_path):
    """The submit returns at once; the results come 1.2 s later. The merge program must not run when the submit
    returns (no result yet) but once, when every result is in (a = 3 never comes: the time limit ends the round)."""
    s = _farm(tmp_path, delay=1.2, status={"timeout_s": 4, "settle_s": 0.2})
    L.submit(s, wait=True)
    assert _merges(tmp_path) == 0                                        # not when the submit command returned
    st = L.status(S.load(s.path))
    assert st["counts"]["submitted"] == 4 and not st["finished"] and _merges(tmp_path) == 0
    code, st = L.wait(S.load(s.path), timeout=15, poll=0.1)
    assert st["finished"] and st["counts"]["done"] == 3 and st["counts"]["missing"] == 1
    assert _merges(tmp_path) == 1
    rep = st["report"]
    assert rep["ended"]["reason"] == "time_limit" and not rep["partial"] and rep["no_result_count"] == 1
    df = pd.read_csv(os.path.join(_rdir(s), "collected_T1.csv"))
    assert sorted(df["a"][df["state"] == "done"]) == [1, 2, 4]
    for _ in range(3):                                                    # idempotent: looked at again, not merged again
        L.status(S.load(s.path))
    assert _merges(tmp_path) == 1
    assert L.end_round(S.load(s.path), None, "results_in")["ended"]["reason"] == "time_limit"
    assert json.load(open(os.path.join(_rdir(s), "round_report.json")))["ended"]["reason"] == "time_limit"


def test_every_result_in_ends_the_round(tmp_path):
    s = _farm(tmp_path, delay=0.3, lost=-1, status={"settle_s": 0.2})
    L.submit(s, wait=True)
    code, st = L.wait(S.load(s.path), timeout=15, poll=0.1)
    assert code == 0 and st["report"]["ended"]["reason"] == "results_in" and _merges(tmp_path) == 1
    assert "ended (results_in)" in open(os.path.join(_rdir(s), "submit.log")).read()


def test_a_local_round_is_merged_once_when_its_runs_end(tmp_path):
    s = _study(tmp_path, {"submit": [sys.executable, str(tmp_path / "local.py"), "{{params_file}}"], "local_workers": 2,
                          "merge": {"by": "command", "command": [sys.executable, str(tmp_path / "merge.py"), "{{results_dir}}",
                                                                 "{{out}}", str(tmp_path / "merges.txt")]}}, values="1, 2")
    L.submit(s, wait=True)
    assert _merges(tmp_path) == 1 and _record(s)["ended"]["reason"] == "runs_ended"
    st = L.status(S.load(s.path))
    assert st["counts"]["done"] == 2 and _merges(tmp_path) == 1


def test_a_result_still_being_written_waits(tmp_path):
    """Fully written: the run's process ended, else the file's size unchanged for settle_s, or its done marker."""
    s = _farm(tmp_path, delay=60, merge=False, history=_history(1), status={"settle_s": 0.6})
    L.submit(s, wait=True)
    p = s.history[-1].proposals[0]
    out = L.results_file(s, "T1", p.run_id, 1)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as f:
        f.write("a,y,sample,run_id\n1,2,0,")
    assert L.status(S.load(s.path))["counts"]["done"] == 0                # just written: not yet whole
    time.sleep(0.8)
    assert L.status(S.load(s.path))["counts"]["done"] == 1                # unchanged for 0.6 s: whole
    # with a done marker the marker decides (no settle time)
    q = tmp_path / "q"
    q.mkdir()
    s = _farm(q, delay=60, merge=False, history=_history(1), status={"done_glob": "next/round_1/results/{{run_id}}.done"})
    L.submit(s, wait=True)
    p = s.history[-1].proposals[0]
    out = L.results_file(s, "T1", p.run_id, 1)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as f:
        f.write("a,y,sample,run_id\n1,2,0,%s\n" % p.run_id)
    os.utime(out, (time.time() - 100, time.time() - 100))
    assert L.status(S.load(s.path))["counts"]["done"] == 0                # old, but no marker yet
    open(out[:-4] + ".done", "w").close()
    st = L.status(S.load(s.path))
    assert st["counts"]["done"] == 1 and st["finished"] and st["report"]["ended"]["reason"] == "results_in"


# ------------------------------------------------------------------ B2: Merge now

def test_merge_now_on_a_queued_round_then_its_final_merge(tmp_path, capsys):
    s = _farm(tmp_path, delay=0.2, status={"settle_s": 0.1})
    L.submit(s, wait=True)
    time.sleep(0.8)
    rep = L.merge(S.load(s.path))                                         # a = 3 still out there: a snapshot
    assert rep["partial"] and rep["ended"] is None and rep["back"] == 3
    assert rep["no_result"] == [p.run_id for p in s.history[-1].proposals if p.values["a"] == 3]
    assert len(pd.read_csv(os.path.join(_rdir(s), "collected_T1.csv"))) == 3 and _merges(tmp_path) == 1
    assert "ended" not in _record(s)                                      # the round goes on
    from signalviewer import study as cli                                 # `study merge`: the same, on the command line
    cli.main(["merge", s.path])
    said = capsys.readouterr().out
    assert "Partial:" in said and "Runs without a result (1)" in said and _merges(tmp_path) == 2
    L.stop_now(S.load(s.path))                                            # then stopped: the round's own merge, once
    st = L.status(S.load(s.path))
    assert st["finished"] and st["report"]["ended"]["reason"] == "stopped" and st["report"]["partial"]   # a = 3: none
    assert _merges(tmp_path) == 3
    L.status(S.load(s.path))
    assert _merges(tmp_path) == 3


@real
def test_a_round_stopped_halfway_then_merged(tmp_path):
    """A local round stopped while two of its four runs still run: Merge now gives the two that came back and lists
    the other two."""
    s = _study(tmp_path, {"submit": [sys.executable, str(tmp_path / "local.py"), "{{params_file}}"], "local_workers": 4})
    L.submit(s)
    t0 = time.time()
    while L.status(S.load(s.path), collect=False)["counts"]["done"] < 2 and time.time() - t0 < 20:
        time.sleep(0.1)
    rep = L.merge(S.load(s.path))
    assert rep["partial"] and rep["back"] == 2 and rep["no_result_count"] == 2
    L.stop_now(S.load(s.path))
    t0 = time.time()
    while L.running(S.load(s.path)) and time.time() - t0 < 20:
        time.sleep(0.1)
    rep = L.merge(S.load(s.path))
    late = sorted(p.run_id for p in s.history[-1].proposals if p.values["a"] > 2)
    assert rep["ended"]["reason"] == "stopped" and rep["partial"] and sorted(rep["no_result"]) == late
    assert rep["back"] == 2 and rep["missing"] + len(rep["failed"]) == 2
    df = pd.read_csv(os.path.join(_rdir(s), "collected_T1.csv"))
    assert sorted(df["a"][df["state"] == "done"]) == [1, 2] and set(df["state"][df["a"] > 2]) == {"not_run"}


# ------------------------------------------------------------------ B3: every row of a run, matched without a row step

def _history(n, state="submitted"):
    return [{"round": 1, "proposals": [{"run_id": f"r{i:03d}", "table": "T1", "values": {"a": i}, "state": state}
                                       for i in range(1, n + 1)]}]


def _write(s, name, text):
    d = os.path.join(_rdir(s), "results")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, name), "wb") as f:
        f.write(text.encode())


@pytest.mark.parametrize("how", ["name", "run_id", "values"])
def test_several_rows_per_run_are_kept(tmp_path, how):
    """A Monte Carlo run writes a row per sample: every row is kept, in the file's order, whatever matched it."""
    s = _study(tmp_path, {"submit": [sys.executable, "-c", "pass"]}, history=_history(3))
    for i in (3, 1, 2):
        rid = f"r{i:03d}"
        name = f"{rid}.csv" if how == "name" else f"statistics_{i}.csv"
        cols = "a,y,sample" + (",run_id" if how != "values" else "")
        rows = "".join(f"{i},{i * 10 + k},{k}" + (f",{rid if how == 'run_id' else k}" if how != "values" else "") + "\n"
                       for k in range(3))
        _write(s, name, cols + "\n" + rows)
    st = L.status(s)
    assert st["counts"]["done"] == 3 and st["duplicates"] == 0 and st["unmatched"] == 0
    df = pd.read_csv(os.path.join(_rdir(s), "collected_T1.csv"))
    assert list(df["run_id"]) == ["r001"] * 3 + ["r002"] * 3 + ["r003"] * 3          # the round's order
    assert list(df["sample"]) == [0, 1, 2] * 3 and list(df["y"]) == [10, 11, 12, 20, 21, 22, 30, 31, 32]
    assert "seed" not in df.columns                                        # no monte_carlo block: nothing added


def test_one_row_per_run_is_as_before_and_a_second_file_is_a_duplicate(tmp_path):
    s = _study(tmp_path, {"submit": [sys.executable, "-c", "pass"]}, history=_history(2))
    _write(s, "r001.csv", "a,y,run_id\n1,10,r001\n")
    _write(s, "r002.csv", "a,y,run_id\n2,99,r002\n")
    old = os.path.join(_rdir(s), "results", "r002.csv")
    os.utime(old, (1e9, 1e9))
    _write(s, "again_r002.csv", "a,y,run_id\n2,20,r002\n")                    # the run written twice: the newer wins
    st = L.status(s)
    assert st["duplicates"] == 1
    df = pd.read_csv(os.path.join(_rdir(s), "collected_T1.csv"))
    assert list(df.columns) == ["y", "a", "run_id", "round", "state"] and list(df["y"]) == [10, 20]


def test_the_whole_table_grows_by_the_new_round_only(tmp_path, monkeypatch):
    s = _study(tmp_path, {"submit": [sys.executable, "-c", "pass"]}, history=_history(1))
    for k in (1, 2, 10):
        d = tmp_path / "next" / f"round_{k}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "collected_T1.csv").write_bytes(f"a,y,run_id\n{k},{k * 2},r{k}\n".encode())
    out = L.whole_table(s, "T1")
    assert list(pd.read_csv(out)["round"]) == [1, 2, 10]                     # round 10 after round 2
    read = []
    real = sio.read_any
    monkeypatch.setattr(sio, "read_any", lambda f: read.append(os.path.basename(os.path.dirname(f))) or real(f))
    d = tmp_path / "next" / "round_11"
    d.mkdir()
    (d / "collected_T1.csv").write_bytes(b"a,y,run_id\n11,22,r11\n")
    assert L.whole_table(s, "T1") == out and read == ["round_11"]            # only the new round read
    assert list(pd.read_csv(out)["round"]) == [1, 2, 10, 11]
    read.clear()
    assert L.whole_table(s, "T1") == out and read == []                      # nothing new: nothing read
    (tmp_path / "next" / "round_2" / "collected_T1.csv").write_bytes(b"a,y,run_id\n2,5,r2\n")
    L.whole_table(s, "T1")
    assert sorted(read) == ["round_1", "round_10", "round_11", "round_2"]    # a file it held changed: made again
    assert list(pd.read_csv(out)["y"]) == [2, 5, 20, 22]


# ------------------------------------------------------------------ B4: tolerant reading

MESSY = "a,y,run_id\n\n{a},{y},{rid}\n   \n{a},,{rid}\n,,\n"


def test_messy_results_files_are_collected_and_said(tmp_path):
    s = _study(tmp_path, {"submit": [sys.executable, "-c", "pass"]}, history=_history(3))
    _write(s, "r001.csv", MESSY.format(a=1, y=10, rid="r001"))
    _write(s, "r002.csv", "a,y,run_id\n")                                     # a header only: no rows - no result
    _write(s, "r003.csv", "a,y,run_id\r\n3,30,r003\r\n\r\n")
    st = L.status(s)
    assert st["counts"]["done"] == 2 and [x["state"] for x in st["runs"]] == ["done", "submitted", "done"]
    df = pd.read_csv(os.path.join(_rdir(s), "collected_T1.csv"))
    assert list(df["run_id"]) == ["r001", "r001", "r003"] and df["y"].isna().sum() == 1
    sk = st["report"]["skipped"]
    assert sk["rows"] == 3 and len(sk["where"]) == 1
    assert sk["where"][0]["file"].endswith("r001.csv") and sk["where"][0]["lines"] == [2, 4, 6]


def test_read_small_csvs_each_case():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        files = []
        for name, text in [("blank.csv", "a,b\n1,2\n\n3,4\n"), ("cells.csv", "a,b\n1,\n,2\n"), ("allempty.csv", "a,b\n,\n5,6\n"),
                           ("header.csv", "a,b\n"), ("spaces.csv", "a,b\n 7 , \n")]:
            files.append(os.path.join(d, name))
            with open(files[-1], "wb") as f:
                f.write(text.encode())
        df = L.read_small_csvs(files, source=True)
        assert len(df) == 6
        assert df["a"].isna().sum() == 1 and df["b"].isna().sum() == 2 and df["a"].dtype.kind == "f"
        assert [os.path.basename(f) for f in df["__file"]] == ["blank.csv"] * 2 + ["cells.csv"] * 2 + ["allempty.csv", "spaces.csv"]
        assert df.attrs["skipped"]["rows"] == 2
        assert {os.path.basename(w["file"]): w["lines"] for w in df.attrs["skipped"]["where"]} == {"blank.csv": [3], "allempty.csv": [2]}


def test_opening_messy_tables_in_sweeps(tmp_path):
    from app.main import app
    client = TestClient(app, base_url="http://127.0.0.1")
    f = tmp_path / "messy.csv"
    f.write_bytes(b"Kp,overshoot\n1,0.5\n   \n2,\n,\n\n3,0.7\n")             # a line of spaces: pyarrow refused it
    r = client.post("/api/sweep/open", json={"path": str(f)})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["rows"] == 3 and j["skipped"] == {"rows": 3, "where": [{"file": "messy.csv", "lines": [3, 5, 6]}]}
    clean = tmp_path / "clean.csv"
    clean.write_bytes(b"Kp,overshoot\n1,0.5\n2,0.6\n")
    assert "skipped" not in client.post("/api/sweep/open", json={"path": str(clean)}).json()
    folder = tmp_path / "runs"
    folder.mkdir()
    (folder / "statistics_1.csv").write_bytes(b"Kp,overshoot\n1,0.5\n")
    (folder / "statistics_2.csv").write_bytes(b"Kp,overshoot\n")              # a header only: no rows, not an error
    (folder / "statistics_3.csv").write_bytes(b"Kp,overshoot\n3, \n")
    j = client.post("/api/sweep/open", json={"path": str(folder)}).json()
    assert j["rows"] == 2 and "skipped" not in j
    only = tmp_path / "header.csv"
    only.write_bytes(b"Kp,overshoot\n")
    r = client.post("/api/sweep/open", json={"path": str(only)})
    assert r.status_code == 400 and "header line but no rows" in r.json()["detail"]


# ------------------------------------------------------------------ the round's results seen by a run's number, or by their count

# a farm's submit (merge by command): the program names its file by its own number - statistics_<per>.csv, the run's
# {{run_index}} (`-per`); or, with "anon", by a counter of its own that says nothing about the run
SUBMIT_PER = r'''
import json, os, subprocess, sys, glob
f, delay, how = sys.argv[1], float(sys.argv[2]), sys.argv[3]
p = json.load(open(f))
d = os.path.dirname(p["out"])
os.makedirs(d, exist_ok=True)
name = "statistics_%d.csv" % p["per"] if how == "per" else "out_%s.csv" % p["run_id"][::-1]
job = ("import sys, time; time.sleep(%r); open(sys.argv[1], 'w').write('a,y,run_id\\n%s,%s,%s\\n')"
       % (delay, p["a"], p["a"] * 2, p["run_id"]))
subprocess.Popen([sys.executable, "-c", job, os.path.join(d, name)], start_new_session=True,
                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
'''


def _per_farm(tmp, how, values="1, 2, 3, 4", **more):
    (tmp / "submit_per.py").write_text(SUBMIT_PER)
    return _study(tmp, {"submit": [sys.executable, str(tmp / "submit_per.py"), "{{params_file}}", "0.3", how],
                        "submit_mode": "run", "submit_returns": "queued",
                        "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "per": {{run_index}}, "out": "{{results_file}}"}',
                        "merge": {"by": "command", "command": [sys.executable, str(tmp / "merge.py"), "{{results_dir}}",
                                                               "{{out}}", str(tmp / "merges.txt")]},
                        "status": {"settle_s": 0.2, "timeout_s": 20}, **more}, values=values)


@pytest.mark.parametrize("how,detail", [("per", "names"), ("anon", "count")])
def test_a_queued_farm_merged_by_command_ends_on_its_own_file_names(tmp_path, how, detail):
    """statistics_<run_index>.csv: the run's number in the name tells its result is in; names that say nothing: as
    many whole files as runs. Either way the round ends on its results (not on its time limit) and is merged once."""
    s = _per_farm(tmp_path, how)
    L.submit(s, wait=True)
    assert _merges(tmp_path) == 0
    code, st = L.wait(S.load(s.path), timeout=15, poll=0.1)
    assert code == 0 and st["counts"]["done"] == 4 and not st["timed_out"]
    assert st["report"]["ended"] == {**st["report"]["ended"], "reason": "results_in", "detail": detail}
    assert _merges(tmp_path) == 1


def test_a_run_number_is_a_whole_number_in_the_name(tmp_path):
    props = [S.Proposal(run_id=f"x{i}", table="T1", values={"a": i}, extra={"run_index": i}) for i in (1, 7, 10, 21)]
    d = str(tmp_path)
    files = [os.path.join(d, n) for n in ("statistics_1.csv", "statistics_17.csv", "statistics_007.csv", "s_10.csv",
                                          "seed_21_per_1.csv", "statistics_210.csv")]
    assert L._index_owner(props, files, d) == {files[0]: "x1", files[2]: "x7", files[3]: "x10"}


# ------------------------------------------------------------------ WP-C: inside - a run's rows are its samples

def test_inside_samples_are_numbered_and_judged(tmp_path):
    for with_seed in (True, False):
        tmp = tmp_path / ("seed" if with_seed else "none")
        tmp.mkdir()
        s = _study(tmp, {"submit": [sys.executable, "-c", "pass"]}, history=_history(2))
        s.extra["monte_carlo"] = {"count": 5, "mode": "inside"}
        S.save(s)
        s = S.load(s.path)
        for i in (1, 2):
            seeds = [11, 12, 13, 14, 15]
            _write(s, f"r{i:03d}.csv", ("a,y" + (",seed" if with_seed else "") + ",run_id\n") + "".join(
                f"{i},{i + k * 0.1}" + (f",{seeds[k]}" if with_seed else "") + f",r{i:03d}\n" for k in range(5)))
        L.status(s)
        df = pd.read_csv(os.path.join(_rdir(s), "collected_T1.csv"))
        assert list(df["seed"]) == (seeds if with_seed else [1, 2, 3, 4, 5]) * 2
        from svcore import sweeps_common
        rk = sweeps_common.rank(S.load(s.path))
        assert rk["rows"][0]["values"] == {"a": 1} and rk["rows"][0]["tables"][0]["samples"] == 5


# ------------------------------------------------------------------ the final review: one merge at a time; this round's files;
# the run's number as the last owner; an old round folder

SLOW_MERGE = r'''
import glob, os, sys, time
src, out, log = sys.argv[1], sys.argv[2], sys.argv[3]
open(log, "a").write("start\n")
time.sleep(1.0)
rows = []
for f in sorted(glob.glob(os.path.join(src, "*.csv"))):
    rows += [x for x in open(f).read().splitlines()[1:] if x.strip()]
open(out, "w").write("a,y,sample,run_id\n" + "".join(r + "\n" for r in rows))
open(log, "a").write("end\n")
'''


def test_merge_now_while_the_round_ends_never_runs_two_merges_at_once(tmp_path):
    (tmp_path / "slow_merge.py").write_text(SLOW_MERGE)
    s = _farm(tmp_path, delay=0.1, lost=-1, status={"settle_s": 0.1},
              merge={"by": "command", "command": [sys.executable, str(tmp_path / "slow_merge.py"), "{{results_dir}}", "{{out}}",
                                                   str(tmp_path / "merges.txt")]})
    s.launcher.extra["merge"] = {"by": "command", "command": [sys.executable, str(tmp_path / "slow_merge.py"), "{{results_dir}}",
                                                              "{{out}}", str(tmp_path / "merges.txt")]}
    S.save(s)
    L.submit(S.load(s.path), wait=True)
    res = os.path.join(_rdir(s), "results")
    t0 = time.time()
    while (not os.path.isdir(res) or len(os.listdir(res)) < 4) and time.time() - t0 < 20:
        time.sleep(0.05)
    time.sleep(0.4)                                                       # every result in and settled, nobody looked
    import threading
    errors: list = []

    def guarded(fn):
        try:
            fn()
        except Exception as e:                                            # noqa: BLE001 - said by the assert below
            errors.append(repr(e))
    a = threading.Thread(target=guarded, args=(lambda: L.merge(S.load(s.path)),))      # Merge now ...
    b = threading.Thread(target=guarded, args=(lambda: L.status(S.load(s.path)),))     # ... while a look ends the round
    a.start()
    time.sleep(0.2)
    b.start()
    a.join(30)
    b.join(30)
    assert not errors
    t0 = time.time()
    while len(lines := (tmp_path / "merges.txt").read_text().split()) % 2 and time.time() - t0 < 20:       # (one more look may merge once more: to its end)
        time.sleep(0.1)
    assert lines == ["start", "end"] * (len(lines) // 2) and len(lines) >= 2     # one after the other, never two at once
    st = L.status(S.load(s.path))
    assert st["report"]["ended"]["reason"] == "results_in" and not st["report"]["partial"]
    assert len(pd.read_csv(os.path.join(_rdir(s), "collected_T1.csv"))) == 4


def test_a_results_folder_shared_by_every_round_counts_only_this_rounds_files(tmp_path):
    shared = tmp_path / "statistics"
    shared.mkdir()
    for i in range(4):                                                    # an earlier round's files, long written
        f = shared / f"out_old{i}.csv"
        f.write_text("a,y,run_id\n9,9,x\n")
        os.utime(f, (time.time() - 3600, time.time() - 3600))
    s = _per_farm(tmp_path, "anon", results={"dir": "{{study_dir}}/statistics", "pattern": "*.csv", "clean": "never"})
    s.launcher.submit[3] = "60"                                           # this round's results: not for a minute
    S.save(s)
    L.submit(S.load(s.path), wait=True)
    time.sleep(0.4)
    st = L.status(S.load(s.path))
    assert st["counts"]["submitted"] == 4 and not st["finished"] and _merges(tmp_path) == 0


def _numbered(tmp, files, n=3):
    hist = [{"round": 1, "proposals": [{"run_id": f"r{i:03d}", "table": "T1", "values": {"a": i}, "state": "submitted",
                                        "run_index": 40 + i} for i in range(1, n + 1)]}]
    s = _study(tmp, {"submit": [sys.executable, "-c", "pass"]}, history=hist)
    for name, text in files.items():
        _write(s, name, text)
    return s


def test_the_runs_number_in_the_file_name_places_rows_nothing_else_placed(tmp_path):
    """The owner's program names its file by -per {{run_index}} and writes its outputs only: the file's number places
    its rows (said in the report); rows that carry the inputs are placed by them first."""
    s = _numbered(tmp_path, {"statistics_41.csv": "y,sample\n1.5,0\n1.6,1\n", "statistics_42.csv": "y\n2.5\n",
                             "statistics_43.csv": "a,y\n1,9.5\n"})                 # 43's file holds a = 1's row
    old = os.path.join(_rdir(s), "results", "statistics_43.csv")
    os.utime(old, (time.time() - 60, time.time() - 60))                # older: r001's newest file is 41's
    st = L.status(s)
    assert st["report"]["rows_by_number"] == 3 and st["counts"]["done"] == 2
    df = pd.read_csv(os.path.join(_rdir(s), "collected_T1.csv"))
    assert list(df["run_id"]) == ["r001", "r001", "r002"] and sorted(df[df["run_id"] == "r001"]["y"]) == [1.5, 1.6]
    assert st["duplicates"] == 1                                         # the inputs said r001: a second file of it


def test_an_old_round_folder_is_not_merged_again_and_keeps_its_rows(tmp_path):
    """A round from before B1 (its submit.json has no `ends`), merged by its program then: looking at it does not
    run the program again, and its rows stay."""
    hist = [{"round": 1, "proposals": [{"run_id": f"r{i:03d}", "table": "T1", "values": {"a": i}, "state": "done"}
                                       for i in (1, 2)]}]
    s = _study(tmp_path, {"submit": [sys.executable, "-c", "pass"],
                          "merge": {"by": "command", "command": [sys.executable, str(tmp_path / "merge.py"), "{{results_dir}}",
                                                                 "{{out}}", str(tmp_path / "merges.txt")]}}, history=hist)
    rdir = _rdir(s)
    os.makedirs(os.path.join(rdir, "results"))
    t0 = time.time() - 600
    with open(os.path.join(rdir, L.SUBMIT_JSON), "w") as f:
        json.dump({"started": t0, "mode": "run", "commands": [], "exit_codes": {"r001": 0, "r002": 0}, "finished": t0 + 5}, f)
    with open(os.path.join(rdir, "merged_T1.csv"), "w") as f:
        f.write("a,y,sample,run_id\n1,2,0,r001\n1,3,1,r001\n2,4,0,r002\n")
    with open(os.path.join(rdir, "collected_T1.csv"), "w") as f:
        f.write("y,sample,a,run_id,round\n2,0,1,r001,1\n3,1,1,r001,1\n4,0,2,r002,1\n")
    for _ in range(2):
        st = L.status(S.load(s.path))
    assert _merges(tmp_path) == 0 and st["counts"]["done"] == 2 and st["finished"]
    df = pd.read_csv(os.path.join(rdir, "collected_T1.csv"))
    assert len(df) == 3 and sorted(df["y"]) == [2, 3, 4]
    assert len(pd.read_csv(L.whole_table(S.load(s.path), "T1"))) == 3
