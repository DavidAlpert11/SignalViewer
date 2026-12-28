"""SWP-1: the panel's Next round / Run is run by a process of its own (svcore/launch/manager.py); the app only looks.
The real way - processes and the clock of the wall, as test_study_real_runs.py: these files take no study_clock."""
import json
import os
import signal

import pytest
from fastapi.testclient import TestClient
from test_night import kill, make, runner, say, started, until

from app.main import app
from svcore import launcher as L
from svcore import loop, night, study_lock
from svcore import study as S
from svcore.launch import manager

client = TestClient(app)


@pytest.fixture(autouse=True)
def nothing_left(tmp_path, monkeypatch):
    """No manager of a test outlives it."""
    monkeypatch.delenv("SV_ROUNDS_IN_PROCESS", raising=False)
    yield
    p = str(tmp_path / "night.svstudy.json")
    info = study_lock._read(study_lock.lock_file(p))
    if info and info.get("pid") not in (None, os.getpid()) and study_lock._pid_alive(info["pid"]):
        study_lock.ask_stop(p, now=True)
        until(lambda: not study_lock._pid_alive(info["pid"]) or not manager.alive(p))


def look(p):
    return client.get("/api/sweeps/loop/progress", params={"study_path": p}).json()


def press(p, action="next", **kw):
    return client.post("/api/sweeps/loop", json={"study_path": p, "action": action, **kw})


def ran(p, action="next", **kw):
    r = press(p, action, **kw)
    assert r.status_code == 200, r.text
    return r.json()


def over(p):
    return until(lambda: (lambda x: None if x["running"] else x)(look(p)), 60)


def of_manager(p):
    """The manager's process, once it has the study."""
    info = until(lambda: study_lock.manager(p))
    assert info["pid"] != os.getpid()
    return info["pid"]


def gone(pid):
    until(lambda: not study_lock._pid_alive(pid))


def run_pids(tmp_path):
    return [r["pid"] for r in night.read(str(tmp_path / "next" / "round_1"))["runs"].values() if r.get("pid")]


def test_a_round_is_run_by_a_process_of_its_own(tmp_path):
    p = make(tmp_path, workers=2, all=1.0)
    first = ran(p)
    assert first["running"] and first["runner"] is None
    pid = of_manager(p)
    pr = until(lambda: (lambda x: x if (x["now"] or {}).get("running") == 2 else None)(look(p)))
    assert pr["running"] and pr["runner"] is None and pr["round"] == 1 and pr["now"]["sent"] == 6 and pr["error"] == ""
    assert loop.busy(S.load(p)) and loop.rounds_running() and L.running(S.load(p)) and not loop._RUN.get(loop._key(S.load(p)))
    r = client.get("/api/sweeps/rounds-running").json()["rounds"]
    assert [(x["study"], x["round"], x["background"]) for x in r] == [(p, 1, True)]
    assert press(p).status_code == 409                                    # one at a time
    assert client.post("/api/sweeps/round", json={"study_path": p}).json()["kind"] == "running"
    done = over(p)
    assert done["points"][0]["runs"] == 6 and done["best"]["values"] == {"a": 6} and done["error"] == "" and not done["interrupted"]
    gone(pid)
    assert not loop.rounds_running() and not study_lock.leftovers(str(tmp_path))
    assert not [f for f in os.listdir(tmp_path) if f.endswith((".rounds", ".rounds.log"))]


def test_stop_now_and_go_on_later(tmp_path):
    p = make(tmp_path, workers=2, sleep={"3": 60, "4": 60})
    ran(p)
    pid = of_manager(p)
    until(lambda: (look(p)["now"] or {}).get("done") == 2)
    ran(p, "stop_now")                                                    # at once: heard by the manager
    pr = over(p)
    assert pr["interrupted"]["why"] == "stopped" and pr["interrupted"]["left"] == 4 and pr["error"] == ""
    gone(pid)
    for x in run_pids(tmp_path):
        gone(x)
    say(tmp_path)
    ran(p)
    assert over(p)["interrupted"] is None and {q.state for q in S.load(p).history[0].proposals} == {"done"}


def test_stop_pressed_at_once_stops_the_round_it_is_still_making(tmp_path):
    p = make(tmp_path, workers=2, all=60)
    ran(p)
    ran(p, "stop_now")
    pr = over(p)
    assert pr["error"] == "" and (pr["interrupted"] or {}).get("left") == 6


def test_stop_after_the_round(tmp_path):
    p = make(tmp_path, "1:1:12", workers=2, first=4, all=0.5)
    ran(p, "run")
    of_manager(p)
    until(lambda: (look(p)["now"] or {}).get("running"))
    ran(p, "stop")
    pr = over(p)
    assert len(pr["points"]) == 1 and pr["points"][0]["runs"] == 4 and len(S.load(p).history) == 1


def test_a_paused_round_goes_on_anyway(tmp_path):
    p = make(tmp_path, "1:1:12", workers=2, fail=[1, 2, 3, 4, 5, 6])
    ran(p)
    n = until(lambda: (look(p)["now"] or {}).get("paused") and look(p)["now"])
    assert n["paused"]["why"] == "same_failure" and "licence" in n["paused"]["said"]
    assert press(p, "go_on").status_code == 200
    over(p)
    assert sum(q.state == "done" for q in S.load(p).history[0].proposals) == 6


def test_an_error_is_said_in_its_words(tmp_path):
    p = make(tmp_path, "1:1:3", fail="all")
    ran(p)
    pr = over(p)
    assert pr["error"].startswith("No run of round 1 gave a result") and "licence" in pr["error"] and pr["state"] == "error"
    assert look(p)["error"] == pr["error"]                                # kept until the next press


def test_the_manager_is_killed(tmp_path):
    p = make(tmp_path, workers=2, sleep={"3": 60, "4": 60})
    ran(p)
    pid = of_manager(p)
    until(lambda: (look(p)["now"] or {}).get("done") == 2 and len(run_pids(tmp_path)) == 4)
    left = run_pids(tmp_path)
    os.kill(pid, signal.SIGTERM if os.name == "nt" else signal.SIGKILL)
    pr = over(p)
    assert "stopped unexpectedly" in pr["error"] and "press Run again" in pr["error"]
    assert pr["interrupted"]["back"] == 2 and pr["interrupted"]["left"] == 4
    assert not study_lock.leftovers(str(tmp_path))
    say(tmp_path)
    started(tmp_path)
    ran(p)
    assert over(p)["error"] == "" and started(tmp_path) == [3, 4, 5, 6]     # what was missing, no more
    for x in left:
        gone(x)


def test_the_app_opened_again_shows_the_rounds_and_stops_them(tmp_path):
    p = make(tmp_path, workers=2, sleep={"3": 60, "4": 60})
    app_ = runner(p, "loop.start_background(studies.load(sys.argv[1]), 'next')")      # an app that closes right away
    assert app_.wait(60) == 0, app_.stdout.read()
    pid = of_manager(p)
    pr = until(lambda: (lambda x: x if (x["now"] or {}).get("done") == 2 else None)(look(p)))
    assert pr["running"] and pr["runner"] is None and pr["error"] == ""
    assert loop.rounds_running() and [x["round"] for x in loop.running_here()] == [1]
    assert client.post("/api/window/close", json={"rounds": "stop"}).status_code == 200
    from app.routes import system
    system.WINDOW_STATE["close_ok"] = False
    pr = over(p)
    assert pr["interrupted"]["why"] == "stopped" and pr["interrupted"]["left"] == 4
    gone(pid)


def test_another_open_apps_rounds_are_another_windows(tmp_path):
    p = make(tmp_path, workers=2, sleep={"3": 60, "4": 60})
    other = runner(p, "loop.start_background(studies.load(sys.argv[1]), 'next'); import time; time.sleep(120)")
    try:
        until(lambda: (study_lock.runner(p) or {}).get("by") == "rounds")
        pr = look(p)
        assert pr["running"] and pr["runner"]["pid"] != os.getpid() and not loop.rounds_running()
        assert press(p).status_code == 409
    finally:
        kill(other)


def test_go_on_in_the_background(tmp_path):
    p = make(tmp_path, workers=2, all=1.0)
    ran(p)
    of_manager(p)
    assert client.post("/api/sweeps/rounds-release").json()["rounds"] == []
    assert not loop.rounds_running()                                      # the app closes without it
    assert look(p)["running"]                                             # ... and it goes on
    assert over(p)["points"][0]["runs"] == 6


def test_the_runs_see_the_apps_own_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", "mine")
    p = make(tmp_path, "1:1:1", workers=1)
    (tmp_path / "sim.py").write_text((tmp_path / "sim.py").read_text() + "\nprint('path=' + os.environ.get('PYTHONPATH', ''))\n")
    ran(p)
    over(p)
    log = next((tmp_path / "next" / "round_1" / "logs").glob("*.log")).read_text()
    assert "path=mine\n" in log
    assert json.load(open(tmp_path / "next" / "round_1" / "submit.json"))["here"]["pid"] != os.getpid()
