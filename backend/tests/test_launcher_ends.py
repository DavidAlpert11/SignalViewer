"""C1-C7: a round always ends (svcore/launcher.py, svcore/loop.py) - a wrapper's runs with no result once the wrapper
has ended (C1), a farm whose submit only queues the runs (C2: submit_returns "queued"), a failure marker in round
mode, the queue check (C4: poll), Stop now with the farm's cancel command and a wrapper's process (C5, C6), a merge
program that fails (C7: merge_error). Every test is bounded: wait() gets a time limit, nothing hangs."""
import json
import os
import sys

import pytest
from study_clock import no_waiting, real, time  # noqa: F401

from svcore import launcher as L
from svcore import loop
from svcore import study as S
from whole_line import ADD

# a sweep wrapper: every parameters file of the list - a = 3 writes nothing (a failed run); exits with EXIT
WRAPPER = r'''
import json, os, subprocess, sys, time
lst, code = sys.argv[1], int(sys.argv[2])
sleep = float(sys.argv[3]) if len(sys.argv) > 3 else 0
if sleep:                                       # a run of its own that outlives a plain terminate of the wrapper
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    open(os.path.join(os.path.dirname(lst), "child.pid"), "w").write(str(child.pid))
    time.sleep(sleep)
for f in open(lst).read().split():
    p = json.load(open(f))
    if p["a"] == 3:
        continue
    os.makedirs(os.path.dirname(p["out"]), exist_ok=True)
    open(p["out"], "w").write("a,y,run_id\n%s,%s,%s\n" % (p["a"], p["a"] * 2, p["run_id"]))
sys.exit(code)
'''

# a farm's submit: queues the run (a process of its own that writes the result after DELAY s) and returns at once;
# a = 3 never writes (lost on the farm), a = 4 writes a failure marker when MARK is set
SUBMIT = r'''
import json, os, subprocess, sys
files, delay, mark = sys.argv[1], float(sys.argv[2]), sys.argv[3] == "1"
paths = open(files).read().split() if files.endswith(".txt") else [files]
for f in paths:
    p = json.load(open(f))
    if p["a"] == 3:
        continue
    if p["a"] == 4 and mark:
        os.makedirs(os.path.dirname(p["out"]), exist_ok=True)
        open(p["out"][:-4] + ".failed", "w").close()
        continue
    job = ("import os, sys, time; time.sleep(%r); os.makedirs(os.path.dirname(sys.argv[1]), exist_ok=True); "
           "open(sys.argv[1], 'w').write('a,y,run_id\\n%s,%s,%s\\n')" % (delay, p["a"], p["a"] * 2, p["run_id"]))
    subprocess.Popen([sys.executable, "-c", job, p["out"]], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
'''

PRINT_FILE = "import sys; print(open(sys.argv[1]).read() if len(sys.argv) > 1 else '')"
APPEND = ADD + "import sys; add(sys.argv[1], ' '.join(sys.argv[2:]) + '\\n')"


def _study(tmp, launcher, values="1, 2, 3, 4", start=True):
    (tmp / "wrap.py").write_text(WRAPPER)
    (tmp / "submit.py").write_text(SUBMIT)
    d = {"version": 1, "name": "ends", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"y": "output"},
                                                   "objective": {"expr": "y", "sense": "min"}}],
         "shared": [{"name": "a"}], "search": {"params": {"a": {"text": values}}},
         "start": {"grid": 4, "scenarios": {"T1": {}}, "pick": {"how": "all"}},
         "launcher": {"params_name": "{{table}}/{{run_id}}.json",
                      "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "out": "{{results_file}}"}',
                      "results": {"glob": "results/{{table}}/{{run_id}}.csv"}, **launcher}}
    path = tmp / "ends.svstudy.json"
    path.write_text(json.dumps(d))
    if start:
        loop.start_round(S.load(str(path)))
    return S.load(str(path))


def _wrapper(tmp, code=0, sleep=0.0, start=True, **more):
    return _study(tmp, start=start, launcher={"submit": [sys.executable, str(tmp / "wrap.py"), "{{params_files}}", str(code)] + ([str(sleep)] if sleep else []),
                        "submit_mode": "round", "run_as": "wrapper", **more})


def _farm(tmp, mode="run", delay=0.0, mark=False, **more):
    arg = "{{params_file}}" if mode == "run" else "{{params_files}}"
    return _study(tmp, {"submit": [sys.executable, str(tmp / "submit.py"), arg, str(delay), "1" if mark else "0"],
                        "submit_mode": mode, **more})


def _wait(s, limit=20):
    t0 = time.time()
    code, st = L.wait(S.load(s.path), timeout=limit, poll=0.1)
    assert time.time() - t0 < limit, "the round did not end by itself"
    return code, st


@pytest.mark.parametrize("exit_code,state", [(1, "failed"), (0, "missing")])
def test_a_wrapper_with_a_failing_run_ends_the_round(tmp_path, exit_code, state):
    """C1: once the wrapper has ended, a run with no result is failed (its exit code != 0) or missing - never waiting."""
    s = _wrapper(tmp_path, code=exit_code)
    L.submit(s, wait=True)
    code, st = _wait(s)
    assert code == 4 and st["finished"] and st["counts"]["done"] == 3 and st["counts"][state] == 1
    lost = next(x for x in st["runs"] if x["state"] != "done")
    assert lost["code"] == exit_code and lost["live"] == state
    rep = json.load(open(os.path.join(L.round_dir(s, s.history[-1]), "round_report.json")))
    assert rep["sent"] == 4 and rep["back"] == 3 and (rep["missing"] if state == "missing" else len(rep["failed"])) == 1


def test_a_farm_that_only_queues_the_runs_is_waited_for(tmp_path):
    """C2: submit returns at once - by default the old rule (2 s later a run with no result is missing); with
    submit_returns "queued" the round waits for the results (and for the round's time limit)."""
    s = _farm(tmp_path, delay=2.6)
    L.submit(s, wait=True)
    code, st = _wait(s)
    assert st["counts"]["missing"] >= 3                              # the old rule, kept for a study that does not say
    q = tmp_path / "q"
    q.mkdir()
    s = _farm(q, delay=2.6, submit_returns="queued", status={"timeout_s": 5})
    L.submit(s, wait=True)
    code, st = _wait(s)
    assert st["counts"]["done"] == 3 and st["counts"]["missing"] == 1 and st["timed_out"] and code == 5   # a = 3: lost


def test_round_mode_ends_on_results_and_failure_markers(tmp_path):
    s = _farm(tmp_path, mode="round", mark=True, status={"failed_glob": "results/{{table}}/{{run_id}}.failed", "timeout_s": 6})
    L.submit(s, wait=True)
    st = L.status(S.load(s.path))
    assert st["counts"]["failed"] == 1 and not st["finished"]          # a = 3 is still out there
    code, st = _wait(s)
    assert code == 5 and st["counts"]["done"] == 2 and st["counts"]["failed"] == 1 and st["counts"]["missing"] == 1


def test_a_round_mode_submit_that_failed_fails_its_runs(tmp_path):
    s = _study(tmp_path, {"submit": [sys.executable, "-c", "import sys; sys.exit(3)"], "submit_mode": "round"})
    L.submit(s, wait=True)
    code, st = _wait(s, 5)
    assert code == 4 and st["counts"]["failed"] == 4 and all(x["code"] == 3 for x in st["runs"])


@real
def test_the_queue_check_turns_a_run_gone_from_the_queue_into_missing(tmp_path):
    """C4: a run whose job is still in the queue waits; once it has left with no result, it is missing."""
    queue = tmp_path / "queue.txt"
    s = _farm(tmp_path, mode="round", submit_returns="queued", status={"settle_s": 0.2},     # B1: whole after 0.2 s
              poll={"command": [sys.executable, "-c", PRINT_FILE, str(queue)], "every_s": 1})
    lost = next(p.run_id for p in s.history[-1].proposals if p.values["a"] == 3)
    queue.write_text(f"JOBID NAME\n1 {lost}\n")
    L.submit(s, wait=True)
    time.sleep(0.5)                                                     # the results of a = 1, 2, 4 are written
    st = L.status(S.load(s.path))
    assert st["counts"]["done"] == 3 and st["counts"]["submitted"] == 1 and not st["finished"]
    time.sleep(2.5)
    st = L.status(S.load(s.path))
    assert st["counts"]["submitted"] == 1                               # still in the queue: waited for
    queue.write_text("JOBID NAME\n")
    code, st = _wait(s, 10)
    assert code == 4 and st["counts"]["missing"] == 1 and next(x for x in st["runs"] if x["run_id"] == lost)["state"] == "missing"


def test_a_failed_queue_check_changes_nothing(tmp_path):
    s = _farm(tmp_path, mode="round", submit_returns="queued", poll={"command": [sys.executable, "-c", "import sys; sys.exit(1)"], "every_s": 1})
    L.submit(s, wait=True)
    time.sleep(2.5)
    st = L.status(S.load(s.path))
    st = L.status(S.load(s.path))
    assert st["counts"]["submitted"] >= 1 and not st["finished"]
    assert "queue check: exit 1" in open(os.path.join(L.round_dir(s, s.history[-1]), "submit.log")).read()


def test_stop_now_on_a_farm_cancels_and_ends_the_round(tmp_path):
    """C5: Stop now runs the cancel command (per run when it names {{run_id}}) and the runs still waiting are missing."""
    said = tmp_path / "cancelled.txt"
    s = _farm(tmp_path, mode="round", submit_returns="queued", status={"settle_s": 0.2},
              cancel=[sys.executable, "-c", APPEND, str(said), "scancel", "--name", "{{run_id}}"])
    L.submit(s, wait=True)
    until = time.time() + 30
    while L.status(S.load(s.path))["counts"]["done"] < 3 and time.time() < until:      # the three that come back are marked done (half a second was not always enough)
        time.sleep(0.1)
    out = L.stop_now(S.load(s.path))
    assert out["cancelled"] == 1                                       # only a = 3 still waits
    lost = next(p.run_id for p in s.history[-1].proposals if p.values["a"] == 3)
    assert said.read_text().split() == ["scancel", "--name", lost]
    code, st = _wait(s, 5)
    assert code == 4 and st["finished"] and st["counts"]["missing"] == 1 and st["counts"]["done"] == 3


@real
def test_stop_now_ends_a_wrapper_and_the_runs_it_started(tmp_path):
    """C6: the wrapper is a registered process - Stop now ends it and its own runs; the round ends at once."""
    s = _wrapper(tmp_path, sleep=30, cancel=[sys.executable, "-c", APPEND, str(tmp_path / "cancelled.txt"), "{{table}}"])
    L.submit(s)
    rdir = L.round_dir(s, s.history[-1])
    pid_file = os.path.join(rdir, "child.pid")
    t0 = time.time()
    while not os.path.exists(pid_file) and time.time() - t0 < 15:
        time.sleep(0.1)
    assert os.path.exists(pid_file)
    time.sleep(0.2)
    out = L.stop_now(S.load(s.path))
    assert out["stopped"] == 1 and out["cancelled"] == 1               # one command: once per table
    code, st = _wait(s, 10)
    assert st["finished"] and st["counts"]["missing"] == 4 and st["counts"]["failed"] == 0 and not L.running(S.load(s.path))      # (stopped: no failure of theirs)
    assert all(x["code"] == L.STOPPED for x in st["runs"])
    if os.name != "nt":
        child = int(open(pid_file).read())
        t0 = time.time()
        while time.time() - t0 < 5:
            try:
                os.kill(child, 0)
            except OSError:
                break
            try:                                                        # reaped by init, or a zombie of ours
                if open(f"/proc/{child}/stat").read().split()[2] == "Z":
                    break
            except OSError:
                break
            time.sleep(0.1)
        else:
            pytest.fail("the wrapper's own run outlived Stop now")


@real
def test_study_cli_wrap_is_a_process_with_the_round_time_limit(tmp_path):
    """C6: `{{study_cli}} wrap` runs as a process of its own (not inside the app): the round's time limit ends it."""
    (tmp_path / "slow.py").write_text("import time\n\ndef main(argv=None):\n    time.sleep(60)\n    return 0\n")
    s = _study(tmp_path, {"submit": ["{{study_cli}}", "wrap", "{{study_dir}}/slow.py", "--list", "{{params_files}}"],
                          "submit_mode": "round", "run_as": "wrapper", "status": {"timeout_s": 2}})
    t0 = time.time()
    L.submit(s, wait=True)
    assert time.time() - t0 < 15
    code, st = _wait(s, 5)
    assert code in (4, 5) and st["finished"] and all(x["code"] == L.TIMED_OUT for x in st["runs"])


def test_a_failed_merge_program_ends_the_round_and_says_why(tmp_path):
    """C7: the merge program failed - merge_error in round_report.json, the round ends, the loop stops with it."""
    (tmp_path / "bad_merge.py").write_text("import sys\nprint('cannot read the results')\nsys.exit(2)\n")
    s = _wrapper(tmp_path, start=False, merge={"by": "command", "command": [sys.executable, str(tmp_path / "bad_merge.py"), "{{out}}"]})
    with pytest.raises(L.LauncherError, match="merge program of round 1 exited with 2"):
        loop.run_round(S.load(s.path))
    s = S.load(s.path)
    rdir = L.round_dir(s, s.history[-1])
    rep = json.load(open(os.path.join(rdir, "round_report.json")))
    assert "exited with 2" in rep["merge_error"] and rep["finished"]
    st = L.status(S.load(s.path))
    assert st["finished"] and st["report"]["merge_error"] == rep["merge_error"]
    (tmp_path / "bad_merge.py").write_text(
        "import sys\nopen(sys.argv[1], 'w').write('a,y,run_id\\n1,2,x\\n')\n")
    rep = L.merge(S.load(s.path))                                       # fixed: Merge again clears it
    assert "merge_error" not in rep


def test_the_settings_and_their_defaults(tmp_path):
    s = _wrapper(tmp_path)
    f = L.farm_settings(s)
    assert f == {"returns": "done", "poll": [], "poll_match": "{{run_id}}", "poll_every": L.POLL_EVERY_S, "cancel": []}
    assert L.round_timeout(s) is None
    s.launcher.extra.update(submit_returns="queued", poll="squeue -h -o %j", cancel=["scancel", "--name", "{{run_id}}"])
    s.launcher.status.timeout_s = 3600
    f = L.farm_settings(s)
    assert f["returns"] == "queued" and f["poll"] == ["squeue", "-h", "-o", "%j"] and f["cancel"][0] == "scancel"
    assert L.round_timeout(s) == 3600
    S.save(s)
    back = json.load(open(s.path))["launcher"]
    assert back["submit_returns"] == "queued" and back["poll"] == "squeue -h -o %j"     # kept as written
