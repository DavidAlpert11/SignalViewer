"""EV2: how a run is started (svcore/launcher.py) - one at a time or in parallel, a time limit per run, retries and
then go on or stop the round, a work folder per run, Stop now, the placeholders {{results_file}} {{results_dir}}
{{envelope}}, the round's envelope.json and the sweep wrapper's --envelope."""
import json
import os
import sys
import threading

import pytest
from study_clock import no_waiting, real, time  # noqa: F401

from svcore import launcher as L
from svcore import loop
from svcore import study as S

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
WRAPPER = os.path.join(ROOT, "examples", "smart_sweep_demo", "sweep_wrapper.py")

# the "program": reads one JSON, may sleep / fail / write beside itself, writes its row to "out"
PROGRAM = r'''
import json, os, sys, time
p = json.load(open(sys.argv[1]))
if p["a"] == 3 and p.get("sleep"):
    time.sleep(30)
flaky = os.path.join(p["study_dir"], "flaky_" + p["run_id"])
if p["a"] == 2 and p.get("fail_times", 0):
    n = int(open(flaky).read()) if os.path.exists(flaky) else 0
    open(flaky, "w").write(str(n + 1))
    if n < p["fail_times"]:
        sys.exit(2)
open("beside.txt", "w").write("written in the run's folder")
os.makedirs(os.path.dirname(p["out"]), exist_ok=True)
open(p["out"], "w").write("a,y,run_id\n%s,%s,%s\n" % (p["a"], p["a"] * 2, p["run_id"]))
'''


def _study(tmp, values="1, 2, 3, 4", workers=2, sleep=False, fail_times=0, **launcher_extra):
    (tmp / "prog.py").write_text(PROGRAM)
    d = {"version": 1, "name": "ev2", "tables": [{"id": "T1", "paths": ["next/collected_T1.csv"], "roles": {"y": "output"},
                                                  "objective": {"expr": "y", "sense": "min"}}],
         "shared": [{"name": "a"}], "search": {"params": {"a": {"text": values}}},
         "start": {"grid": 4, "scenarios": {"T1": {}}, "pick": {"how": "all"}},
         "launcher": {"submit": [sys.executable, str(tmp / "prog.py"), "{{params_file}}"], "submit_mode": "run",
                      "local_workers": workers, "params_name": "{{table}}/{{run_id}}.json",
                      "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "study_dir": "{{study_dir}}", "out": "{{results_file}}", '
                                         '"out_dir": "{{results_dir}}", "envelope": "{{envelope}}", "sleep": %s, "fail_times": %d}'
                                         % ("true" if sleep else "false", fail_times),
                      "results": {"glob": "results/{{table}}/{{run_id}}*"}, **launcher_extra}}
    path = tmp / "ev2.svstudy.json"
    path.write_text(json.dumps(d))
    s = S.load(str(path))
    loop.start_round(s)
    return S.load(str(path))


def _states(s):
    return {p.values["a"]: p.state for p in S.load(s.path).history[-1].proposals}


def test_results_file_dir_and_the_envelope_json(tmp_path):
    s = _study(tmp_path, values="1:1:3", workers=1)
    L.submit(s, wait=True)
    st = L.status(S.load(s.path))
    assert st["counts"]["done"] == 3
    rdir = L.round_dir(s, s.history[-1])
    env = json.load(open(os.path.join(rdir, "envelope.json")))
    assert env["study"] == "ev2" and env["round"] == 1 and env["table"] == "T1" and env["envelope"] == {"a": "1:1:3"}
    assert env["pick"] == {"how": "all"} and env["results_dir"] == os.path.join(str(tmp_path), "results", "T1")
    assert [r["a"] for r in env["runs"]] == [1.0, 2.0, 3.0]
    r0 = env["runs"][0]
    assert os.path.isfile(r0["params_file"]) and r0["results_file"] == os.path.join(str(tmp_path), "results", "T1", r0["run_id"] + ".csv")
    one = json.load(open(r0["params_file"]))
    assert one["out"] == r0["results_file"] and one["out_dir"] == env["results_dir"] and one["envelope"].endswith("envelope.json")
    assert os.path.isfile(r0["results_file"])


@real
def test_a_time_limit_per_run_stops_it_and_says_so(tmp_path):
    s = _study(tmp_path, sleep=True, status={"run_timeout_s": 1.5})
    t0 = time.time()
    L.submit(s, wait=True)
    assert time.time() - t0 < 15                                       # not the 30 s the run would sleep
    st = L.status(S.load(s.path))
    assert _states(s) == {1.0: "done", 2.0: "done", 3.0: "failed", 4.0: "done"}
    rec = json.load(open(os.path.join(L.round_dir(s, s.history[-1]), "submit.json")))
    assert len(rec["timed_out"]) == 1 and st["counts"]["failed"] == 1
    log = open(os.path.join(L.round_dir(s, s.history[-1]), "submit.log")).read()
    assert "ran longer than 1.5 s (its time limit)" in log


def test_retries_then_go_on_or_stop_the_round(tmp_path):
    s = _study(tmp_path, workers=1, fail_times=2, on_fail={"retries": 2, "then": "continue"})
    L.submit(s, wait=True)
    L.status(S.load(s.path))
    assert set(_states(s).values()) == {"done"}                        # failed twice, the third try held
    log = open(os.path.join(L.round_dir(s, s.history[-1]), "submit.log")).read()
    assert log.count("trying again") == 2
    # one retry is not enough, and a failure stops the round: what was not started is not run
    t2 = tmp_path / "b"
    t2.mkdir()
    s2 = _study(t2, workers=1, fail_times=5, on_fail={"retries": 1, "then": "stop"})
    L.submit(s2, wait=True)
    st = L.status(S.load(s2.path))
    assert [x["live"] for x in st["runs"]] == ["done", "failed", "not_started", "not_started"] and st["counts"]["failed"] == 1
    rec = json.load(open(os.path.join(L.round_dir(s2, s2.history[-1]), "submit.json")))
    assert len(rec["stopped"]) == 2


def test_a_work_folder_per_run_kept_or_deleted(tmp_path):
    s = _study(tmp_path, values="1, 2", workdir={"per_run": True, "keep": True})
    L.submit(s, wait=True)
    rdir = L.round_dir(s, s.history[-1])
    for p in s.history[-1].proposals:
        assert open(os.path.join(rdir, "work", p.run_id, "beside.txt")).read() == "written in the run's folder"
    assert not os.path.exists(os.path.join(rdir, "beside.txt"))
    t2 = tmp_path / "b"
    t2.mkdir()
    s2 = _study(t2, values="1, 2", workdir={"per_run": True, "keep": False})
    L.submit(s2, wait=True)
    assert not os.path.exists(os.path.join(L.round_dir(s2, s2.history[-1]), "work", s2.history[-1].proposals[0].run_id))
    assert L.status(S.load(s2.path))["counts"]["done"] == 2


def test_stop_now_ends_the_running_and_starts_nothing_more(tmp_path):
    s = _study(tmp_path, values="3, 3.0000001, 4, 5, 6", workers=1, sleep=True)   # a == 3 sleeps 30 s
    th = threading.Thread(target=lambda: L.submit(s, wait=True))
    t0 = time.time()
    th.start()
    rdir = os.path.abspath(L.round_dir(s, s.history[-1]))
    while not L._PROCS.get(rdir) and time.time() - t0 < 10:
        time.sleep(0.05)
    assert L.stop_now(S.load(s.path))["stopped"] == 1
    th.join(15)
    assert not th.is_alive() and time.time() - t0 < 15
    st = L.status(S.load(s.path))
    assert [x["live"] for x in st["runs"]] == ["stopped"] + ["not_started"] * 4 and st["counts"]["done"] == st["counts"]["failed"] == 0
    rec = json.load(open(os.path.join(rdir, "submit.json")))
    assert len(rec["stopped"]) == 5                                   # the one ended, the four never started


def test_the_wrapper_runs_an_envelope_json(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)                     # its program writes beside.txt where it runs: not into backend/
    import importlib.util
    spec = importlib.util.spec_from_file_location("sweep_wrapper", WRAPPER)
    w = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(w)
    (tmp_path / "sim.py").write_text(PROGRAM)
    files = []
    for i, a in enumerate((1, 2)):
        f = tmp_path / f"p{i}.json"
        f.write_text(json.dumps({"run_id": f"r{i}", "a": a, "study_dir": str(tmp_path), "out": str(tmp_path / "res" / f"r{i}.csv")}))
        files.append(str(f))
    env = {"study": "x", "round": 1, "table": "T1", "results_dir": str(tmp_path / "res"), "envelope": {"a": "1:1:2", "b": "5, 6"},
           "scenarios": {"T1": {"wind": [0, 5]}}, "links": {}, "runs": [{"run_id": f"r{i}", "params_file": f} for i, f in enumerate(files)]}
    (tmp_path / "envelope.json").write_text(json.dumps(env))
    sim = f'"{sys.executable}" "{tmp_path / "sim.py"}" {{params}}'
    assert w.main(["--envelope", str(tmp_path / "envelope.json"), "--sim", sim, "--out", str(tmp_path / "all.csv")]) == 0
    assert sorted(r["run_id"] for r in w.read_table(str(tmp_path / "all.csv"))) == ["r0", "r1"]
    rows = w.expand_envelope(env)
    assert len(rows) == 2 * 2 * 2 and rows[0] == {"a": 1, "b": 5, "wind": 0}
    env["links"] = {"a": "g", "b": "g"}
    assert [(r["a"], r["b"]) for r in w.expand_envelope(env)][::2] == [(1, 5), (2, 6)]
    with pytest.raises(SystemExit):
        w.main(["--spec", "x.txt", "--expand"])


def test_the_loop_route_stop_now(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    s = _study(tmp_path)
    r = TestClient(app).post("/api/sweeps/loop", json={"study_path": s.path, "action": "stop_now"})
    assert r.status_code == 200
    bad = TestClient(app).post("/api/sweeps/loop", json={"study_path": s.path, "action": "halt"})
    assert bad.status_code == 400 and "stop_now" in bad.json()["detail"]


def test_what_is_put_at_the_door_is_put_in_its_part_and_taken_back():
    """`launcher.X = y` reaches the part that has X; undone either way - set back (pytest up to 9.1) or deleted (9.2, which left the suite red after its first test)."""
    from svcore import launcher
    from svcore.launch import results
    was = results.LOOK_S
    launcher.LOOK_S = 1
    launcher.LOOK_S = 2
    assert results.LOOK_S == launcher.LOOK_S == 2
    del launcher.LOOK_S
    assert results.LOOK_S == 1
    del launcher.LOOK_S
    assert results.LOOK_S == was
    launcher.LOOK_S = 3
    launcher.LOOK_S = was
    assert results.LOOK_S == was
