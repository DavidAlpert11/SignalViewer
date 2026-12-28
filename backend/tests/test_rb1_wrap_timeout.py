"""RB-1: launcher.status.run_timeout_s ends a hung `{{study_cli}} wrap script.py` run too (the shipped examples' way to
run a Python script). The study's own command line ran in a process pool whose workers cannot be ended alone: the
limit had no effect and a hung run held the round for ever."""
import json

from svcore import launcher as L
from svcore import loop
from svcore import study as S
from study_clock import no_waiting, real, time  # noqa: F401

# a = 2 hangs; the others write their row
RUN = r'''
import json, os, sys, time
p = json.load(open(sys.argv[1]))
if p["a"] == 2:
    time.sleep(120)
os.makedirs(os.path.dirname(p["out"]), exist_ok=True)
open(p["out"], "w").write("a,y,run_id\n%s,%s,%s\n" % (p["a"], p["a"] * 2, p["run_id"]))
'''


@real
def test_a_hung_wrap_run_is_ended_at_its_limit_and_said(tmp_path):
    (tmp_path / "run.py").write_text(RUN)
    d = {"version": 1, "name": "hang", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"y": "output"},
                                                   "objective": {"expr": "y", "sense": "min"}}],
         "shared": [{"name": "a"}], "search": {"params": {"a": {"text": "1, 2, 3"}}},
         "start": {"grid": 3, "scenarios": {"T1": {}}, "pick": {"how": "all"}},
         "launcher": {"params_name": "{{table}}/{{run_id}}.json",
                      "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "out": "{{results_file}}"}',
                      "submit": ["{{study_cli}}", "wrap", str(tmp_path / "run.py"), "{{params_file}}"], "submit_mode": "run",
                      "local_workers": 3, "status": {"run_timeout_s": 3},
                      "results": {"glob": "results/{{table}}/{{run_id}}.csv"}}}
    path = tmp_path / "hang.svstudy.json"
    path.write_text(json.dumps(d))
    loop.start_round(S.load(str(path)))
    s = S.load(str(path))
    t0 = time.time()
    L.submit(s, wait=True)
    assert time.time() - t0 < 40, "the hung run was not ended at its limit"
    st = L.status(S.load(str(path)))
    by_a = {p.values["a"]: p.run_id for p in S.load(str(path)).history[-1].proposals}
    runs = {x["run_id"]: x for x in st["runs"]}
    assert [runs[by_a[a]]["state"] for a in (1, 2, 3)] == ["done", "failed", "done"]
    assert runs[by_a[2]]["live"] == "timed_out" and "ran longer than 3 s" in runs[by_a[2]]["reason"]
    log = (tmp_path / "next" / "round_1" / "submit.log").read_text()
    assert f"run {by_a[2]}: ran longer than 3 s" in log
