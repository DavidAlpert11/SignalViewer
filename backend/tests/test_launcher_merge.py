"""EV4: the merge, then a check of the round (svcore/launcher.py) - the app merges every file of the results folder,
or the wrapper's one file, or the user's merge program ({{results_dir}} {{out}} {{round_dir}}, no shell); the result
is always round_<k>/collected_<table>.csv with `round`. round_report.json: sent, back, missing, failed (exit code /
time limit), rows of no run, duplicates, outputs expected but missing. Each run: its state for the live table, its
time, its own log. Re-run failed; Merge again; `study merge`."""
import json
import os
import sys

import pandas as pd
import pytest
from study_clock import no_waiting  # noqa: F401

from svcore import launcher as L
from svcore import loop
from svcore import study as S

# a run: writes statistics_<n>.csv with its own number, or fails for a = 3, or sleeps past its time limit for a = 4
PROGRAM = r'''
import json, os, sys, time
p = json.load(open(sys.argv[1]))
print("run", p["run_id"], "a =", p["a"])
if p["a"] == 3 and not os.path.exists(os.path.join(p["study_dir"], "fixed")):
    print("cannot open the licence file")
    sys.exit(2)
if p["a"] == 4 and p.get("slow"):
    time.sleep(30)
d = p["out_dir"]
os.makedirs(d, exist_ok=True)
open(os.path.join(d, "statistics_%d.csv" % int(p["a"])), "w").write("a,y,run_id\n%s,%s,%d\n" % (p["a"], p["a"] * 2, int(p["a"])))
'''

MERGE = r'''
import glob, os, sys
src, out = sys.argv[1], sys.argv[2]
rows = []
for f in sorted(glob.glob(os.path.join(src, "*.csv"))):
    rows += open(f).read().splitlines()[1:]
open(out, "w").write("a,y,run_id\n" + "\n".join(rows) + "\n")
'''


def _study(tmp, slow=False, **launcher_extra):
    (tmp / "prog.py").write_text(PROGRAM)
    (tmp / "merge.py").write_text(MERGE)
    d = {"version": 1, "name": "ev4", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"],
                                                  "roles": {"y": "output", "energy": "output"}, "objective": {"expr": "y", "sense": "min"}}],
         "shared": [{"name": "a"}], "search": {"params": {"a": {"text": "1, 2, 3, 4"}}},
         "start": {"grid": 4, "scenarios": {"T1": {}}, "pick": {"how": "all"}},
         "launcher": {"submit": [sys.executable, str(tmp / "prog.py"), "{{params_file}}"], "submit_mode": "run", "local_workers": 2,
                      "params_name": "{{table}}/{{run_id}}.json",
                      "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "study_dir": "{{study_dir}}", "out_dir": "{{results_dir}}", '
                                         '"slow": %s}' % ("true" if slow else "false"),
                      "results": {"dir": "{{round_dir}}/results", "pattern": "statistics_*.csv"}, **launcher_extra}}
    path = tmp / "ev4.svstudy.json"
    path.write_text(json.dumps(d))
    s = S.load(str(path))
    loop.start_round(s)
    return S.load(str(path))


def _rdir(s):
    return L.round_dir(s, s.history[-1])


def test_the_app_merges_and_the_report_says_what_came_back(tmp_path):
    s = _study(tmp_path, status={"run_timeout_s": 2}, slow=True)
    L.submit(s, wait=True)
    st = L.status(S.load(s.path))
    live = {x["run_id"]: x for x in st["runs"]}
    by_a = {p.values["a"]: live[p.run_id] for p in S.load(s.path).history[-1].proposals}
    assert by_a[1.0]["live"] == "done" and by_a[3.0]["live"] == "failed" and by_a[3.0]["code"] == 2
    assert by_a[4.0]["live"] == "timed_out" and by_a[4.0]["seconds"] >= 1.5
    assert "licence file" in open(os.path.join(s.folder, by_a[3.0]["log"])).read()           # its own log
    rep = json.load(open(os.path.join(_rdir(s), "round_report.json")))
    assert (rep["sent"], rep["back"], len(rep["failed"]), rep["timed_out"]) == (4, 2, 2, 1)
    assert rep["outputs_missing"] == ["energy"] and rep["merge"] == "app"
    assert "licence file" in open(os.path.join(_rdir(s), "submit.log")).read()               # the end of its log, too
    df = pd.read_csv(os.path.join(_rdir(s), "collected_T1.csv"))
    assert list(df["a"]) == [1, 2, 3, 4] and list(df["state"]) == ["done", "done", "failed", "failed"] and set(df["round"]) == {1}


def test_re_run_failed_keeps_the_rest(tmp_path):
    s = _study(tmp_path)
    L.submit(s, wait=True)
    assert L.status(S.load(s.path))["report"]["back"] == 3
    (tmp_path / "fixed").write_text("")                                  # the user fixed what made a = 3 fail
    out = L.rerun_failed(S.load(s.path), wait=True)
    assert out["again"] == 1 and out["submitted"] == 1
    st = L.status(S.load(s.path))
    assert st["report"]["back"] == 4 and not st["report"]["failed"]
    assert len(json.load(open(os.path.join(_rdir(s), "submit.json")))["exit_codes"]) == 4    # the others' codes kept
    with pytest.raises(L.LauncherError, match="no failed run"):
        L.rerun_failed(S.load(s.path))


def test_the_wrappers_file(tmp_path):
    """merge by file: one table a wrapper wrote - its rows matched by the inputs (its run_ids are its own)."""
    s = _study(tmp_path, merge={"by": "file", "file": "{{round_dir}}/sweep.csv"}, submit_mode="round", local_workers=None)
    s.launcher.submit = [sys.executable, "-c", "pass"]
    S.save(s)
    os.makedirs(_rdir(s), exist_ok=True)
    with open(os.path.join(_rdir(s), "sweep.csv"), "w") as f:
        f.write("a,y,run_id\n1,2,1\n2,4,2\n4,8,4\n7,14,7\n")
    st = L.status(S.load(s.path))
    assert st["counts"]["done"] == 3 and st["unmatched"] == 1
    assert st["report"]["merge"] == "file"


def test_my_merge_program_and_merge_again(tmp_path):
    s = _study(tmp_path, merge={"by": "command", "command": [sys.executable, str(tmp_path / "merge.py"), "{{results_dir}}", "{{out}}"]})
    L.submit(s, wait=True)
    assert os.path.isfile(os.path.join(_rdir(s), "merged_T1.csv"))          # run once the runs ended
    assert L.status(S.load(s.path))["report"]["back"] == 3
    # a result fixed by hand, then Merge again
    with open(os.path.join(_rdir(s), "results", "statistics_3.csv"), "w") as f:
        f.write("a,y,run_id\n3,6,3\n")
    rep = L.merge(S.load(s.path))
    assert rep["back"] == 4 and rep["merge"] == "command"
    df = pd.read_csv(os.path.join(_rdir(s), "collected_T1.csv"))
    assert sorted(df["a"]) == [1, 2, 3, 4] and "round" in df.columns
    s2 = S.load(s.path)
    s2.launcher.extra["merge"]["command"] = [sys.executable, "-c", "import sys; sys.exit(3)"]
    S.save(s2)
    with pytest.raises(L.LauncherError, match="exited with 3"):
        L.merge(S.load(s.path))


def test_study_merge_on_the_command_line(tmp_path, capsys):
    from signalviewer import study as cli
    s = _study(tmp_path)
    L.submit(s, wait=True)
    code = cli.main(["merge", s.path, "--json"])
    rep = json.loads(capsys.readouterr().out)
    assert code != 0 and rep["back"] == 3 and len(rep["failed"]) == 1
