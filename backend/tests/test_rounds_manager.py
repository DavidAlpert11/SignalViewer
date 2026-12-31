"""SWP-1: the panel's Next round / Run is run by a process of its own (svcore/launch/manager.py); the app only looks.
The real way - processes and the clock of the wall, as test_study_real_runs.py: these files take no study_clock."""
import json
import os
import signal
import subprocess
import sys
import threading
import time

import pytest
from fastapi.testclient import TestClient
from test_night import BACKEND, kill, make, runner, say, started, until

from app.main import app
from app.routes import system
from signalviewer import study as cli
from svcore import launcher as L
from svcore import loop, night, study_lock
from svcore import study as S
from svcore.launch import jobs, manager

client = TestClient(app)


@pytest.fixture(autouse=True)
def nothing_left(tmp_path, monkeypatch):
    """No manager of a test outlives it, and each test has a list of what runs of its own."""
    monkeypatch.delenv("SV_ROUNDS_IN_PROCESS", raising=False)
    home = str(tmp_path / "home")
    monkeypatch.setenv("HOME", home)                       # (the managers' too)
    monkeypatch.setenv("USERPROFILE", home)
    yield
    for p in [str(x) for x in tmp_path.rglob("*.svstudy.json")]:
        info = study_lock._read(study_lock.lock_file(p))
        if info and info.get("pid") not in (None, os.getpid()) and study_lock._pid_alive(info["pid"]):
            study_lock.ask_stop(p, now=True)
            until(lambda: not study_lock._pid_alive(info["pid"]) or not manager.alive(p))


def listed():
    return client.get("/api/sweeps/running").json()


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


def computer_cores(n):
    """The computer's cores for runs, as a person sets them in the Runs window."""
    r = client.post("/api/sweeps/running/cores", json={"cores": n})
    assert r.status_code == 200 and r.json()["computer"]["cores"] == n, r.text


def of_manager(p):
    """The manager's process, once it has the study."""
    info = until(lambda: study_lock.manager(p))
    assert info["pid"] != os.getpid()
    return info["pid"]


def set_name(p, name):
    s = S.load(p)
    s.name = name
    S.save(s)
    return p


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


def test_the_list_says_what_runs_and_how_it_ended(tmp_path):
    p = make(tmp_path, workers=2, sleep={"3": 60, "4": 60})
    ran(p)
    e = until(lambda: next((x for x in listed()["running"] if x.get("done") == 2 and x.get("running") == 2), None))
    assert (e["study"], e["name"], e["round"], e["sent"], e["left"], e["who"], e["priority"], e["cores_per_run"], e["paused"]) == (p, "night", 1, 6, 4, "app", "normal", 1, False)
    assert e["limit"] is None and e["at_once"] == 2
    ran(p, "stop_now")
    over(p)
    got = until(lambda: listed()["ended"])
    assert [(x["id"], x["how"], x["running"]) for x in got] == [(e["id"], "stopped", 0)] and not listed()["running"]
    left = client.post("/api/sweeps/running/seen", json={"ids": [e["id"]]}).json()
    assert left["running"] == [] == left["ended"]


def test_two_studies_each_with_its_own_manager(tmp_path):
    a, b = [(tmp_path / n) for n in ("a", "b")]
    a.mkdir()
    b.mkdir()
    pa, pb = make(a, workers=2, sleep={"3": 60, "4": 60}), make(b, workers=2, sleep={"5": 60, "6": 60})
    computer_cores(4)                                                     # both at once, on any computer
    ran(pa)
    ran(pb)
    both = until(lambda: (lambda x: x if len(x) == 2 and all(e.get("done") for e in x) else None)(listed()["running"]))
    assert {e["study"] for e in both} == {pa, pb} and len({e["pid"] for e in both}) == 2
    assert {x["study"] for x in client.get("/api/sweeps/rounds-running").json()["rounds"]} == {pa, pb}
    ran(pa, "stop_now")
    over(pa)
    assert look(pb)["running"] and [e["study"] for e in listed()["running"]] == [pb]
    # "the app gone and back": a new process reads the list and finds the one that runs, and the other's end
    new = runner(pa, "from svcore.launch import jobs; import json; print(json.dumps([[e['study'], e.get('how')] for e in jobs.entries()]))")
    assert new.wait(60) == 0
    assert sorted(json.loads(new.stdout.read().splitlines()[-1])) == sorted([[pa, "stopped"], [pb, None]])
    os.kill(next(e["pid"] for e in listed()["running"]), signal.SIGTERM if os.name == "nt" else signal.SIGKILL)
    over(pb)
    assert sorted((x["study"], x["how"]) for x in listed()["ended"]) == sorted([(pa, "stopped"), (pb, "died")])
    assert "stopped unexpectedly" in look(pb)["error"] and look(pa)["error"] == ""


def test_on_two_cores_a_second_study_waits_and_starts_when_the_first_ends(tmp_path):
    a, b = [(tmp_path / n) for n in ("a", "b")]
    a.mkdir()
    b.mkdir()
    pa, pb = make(a, workers=2, all=60), make(b, workers=2)
    computer_cores(2)

    def line(p):
        return next((e for e in listed()["running"] if e["study"] == p), {})
    ran(pa)
    until(lambda: line(pa).get("running") == 2 and len(run_pids(a)) == 2)    # it has both cores
    ran(pb)
    waits = until(lambda: (lambda e: e if e.get("state") == "waiting" and e.get("sent") == 6 and e.get("may") is not None else None)(line(pb)))   # its round is written
    assert (waits["may"], waits["running"], waits["at_once"], waits["left"], waits["shared"]) == (0, 0, 2, 6, True)
    assert started(b) == [] and listed()["used"] == 2
    say(a)                                                                # the runs of the first still to start are quick
    for pid in run_pids(a):
        os.kill(pid, signal.SIGTERM)                                      # ... and the two that sleep are over now
    over(pa)
    assert over(pb)["points"][0]["runs"] == 6 and started(b) == [1, 2, 3, 4, 5, 6]


def test_until_it_converges_never_goes_on_for_ever(tmp_path):
    p = make(tmp_path, "1:1:200", workers=2, first=2)
    s = S.load(p)
    assert loop.round_limit(s) == loop.MAX_ROUNDS_UNSAID == 30 and loop.round_limit(s, 3) == 3
    s.next.extra["stop"] = {"max_rounds": 45}
    assert loop.round_limit(s) == 45
    s.next.extra["stop"] = {"hours": 2}
    assert loop.round_limit(s) == 1000


def test_the_ceiling_ends_the_run_and_says_why(tmp_path, monkeypatch):
    monkeypatch.setattr(loop, "MAX_ROUNDS_UNSAID", 2)
    monkeypatch.setenv("SV_ROUNDS_IN_PROCESS", "1")                        # (the number is changed here)
    p = make(tmp_path, "1:1:40", workers=2, first=2)
    ran(p, "run")
    pr = over(p)
    assert [x["round"] for x in pr["points"]] == [1, 2] and pr["state"] == "max_rounds"


def test_the_command_lines_loop_has_the_same_ceiling(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(loop, "MAX_ROUNDS_UNSAID", 2)
    p = make(tmp_path, "1:1:40", workers=2, first=2)
    assert cli.main(["loop", p, "--yes"]) == 0
    assert "the rounds the study allows were run" in capsys.readouterr().out
    assert len(S.load(p).history) == 2 and loop.points(S.load(p))[-1]["stop"] == "max_rounds"


def test_a_paused_round_that_nobody_answers_is_stopped(tmp_path, monkeypatch):
    monkeypatch.setenv("SV_PAUSE_ALONE_S", "3")
    p = make(tmp_path, "1:1:12", workers=2, fail="all")
    ran(p)
    pr = over(p)
    assert pr["error"] == loop.PAUSED_ALONE and pr["interrupted"]["left"] >= 6
    assert [(x["how"], x["error"]) for x in listed()["ended"]] == [("paused_alone", loop.PAUSED_ALONE)]


def test_two_studies_share_the_cores(tmp_path):
    a, b = [(tmp_path / n) for n in ("a", "b")]
    a.mkdir()
    b.mkdir()
    os.makedirs(jobs.folder())
    with open(jobs.settings_file(), "w") as f:
        json.dump({"cores": 2}, f)
    pa, pb = make(a, "1:1:40", workers=4, sleep={}, all=0.6), make(b, "1:1:40", workers=4, all=0.6)
    for p in (pa, pb):
        d = json.load(open(p))
        d["next"]["pick"]["n"] = d["start"]["pick"]["n"] = 40
        d["start"]["pick"]["how"] = "first"
        json.dump(d, open(p, "w"))
    ran(pa)
    until(lambda: (look(pa)["now"] or {}).get("running") == 2)             # alone: what the computer has, not its 4
    ran(pb)
    until(lambda: (look(pb)["now"] or {}).get("running") == 1 and (look(pa)["now"] or {}).get("running") == 1)
    ran(pa, "stop_now")
    over(pa)
    until(lambda: (look(pb)["now"] or {}).get("running") == 2)             # the other takes its part
    ran(pb, "stop_now")
    over(pb)


def test_send_and_rerun_failed_are_a_managers_too(tmp_path):
    """The user cannot know why one kind of press dies with the window: *Send*, the written round and *Re-run failed* go the same way."""
    p = make(tmp_path, "1:1:4", workers=2, fail=[3])
    loop.write_next(S.load(p))
    r = client.post("/api/sweeps/launcher/submit", json={"study_path": p, "confirmed": True})
    assert r.status_code == 200, r.text
    assert (r.json()["round"], r.json()["submitted"], r.json()["needs_confirm"]) == (1, 4, False)       # the manager's answer is the call's
    assert json.load(open(tmp_path / "next" / "round_1" / "submit.json"))["here"]["pid"] != os.getpid()
    over(p)
    assert [q.state for q in S.load(p).history[0].proposals].count("done") == 3
    say(tmp_path, sleep={"3": 60})
    r = client.post("/api/sweeps/launcher/rerun-failed", json={"study_path": p})
    assert r.status_code == 200 and r.json()["again"] == 1, r.text
    pid = of_manager(p)
    pr = look(p)
    assert pr["running"] and pr["runner"] is None
    ran(p, "stop_now")
    over(p)
    gone(pid)
    say(tmp_path)
    assert client.post("/api/sweeps/launcher/rerun-failed", json={"study_path": p}).status_code == 200
    over(p)
    assert {q.state for q in S.load(p).history[0].proposals} == {"done"} and look(p)["points"][0]["runs"] == 4
    nothing = client.post("/api/sweeps/launcher/rerun-failed", json={"study_path": p})                  # refused: said by the call
    assert nothing.status_code == 409 and "no failed run" in nothing.json()["detail"]
    assert listed()["running"] == [] and not study_lock.leftovers(str(tmp_path))


def journal(tmp_path, k=1):
    """[(started, ended)] of the runs, from the round's own lines."""
    return sorted((r["t0"], r.get("t1")) for r in night.read(str(tmp_path / "next" / f"round_{k}"))["runs"].values() if r.get("t0"))


def test_the_number_at_once_a_pause_and_go_on_are_taken_while_it_runs(tmp_path):
    p = make(tmp_path, "1:1:40", workers=1, first=40, all=0.5)
    ran(p)
    e = until(lambda: next((x for x in listed()["running"] if x.get("running") == 1), None))
    assert (e["state"], e["may"], e["shared"], e["here"]) == ("running", 1, False, True)

    def set_(**what):
        r = client.post("/api/sweeps/running/set", json={"id": e["id"], "what": what})
        assert r.status_code == 200, r.text
        return r.json()["running"][0]
    set_(at_once=3)
    assert S.load(p).launcher.local_workers == 3                            # one value: the study's too
    until(lambda: (look(p)["now"] or {}).get("running") == 3)
    assert set_(paused=True)["state"] == "paused"
    until(lambda: (look(p)["now"] or {}).get("running") == 0)                # what ran has ended, nothing new starts
    n = len(journal(tmp_path))
    time.sleep(2)
    assert len(journal(tmp_path)) == n and look(p)["running"]
    set_(paused=False, at_once=2, cores_per_run=2, priority="first")
    s = S.load(p)
    assert (s.launcher.local_workers, s.launcher.extra["cores_per_run"]) == (2, 2)
    until(lambda: len(journal(tmp_path)) > n)
    assert client.post("/api/sweeps/running/set", json={"id": "nothing", "what": {"paused": True}}).status_code == 404
    assert client.post("/api/sweeps/running/set", json={"id": e["id"], "what": {"at_once": 0}}).status_code == 409
    assert client.post("/api/sweeps/running/cores", json={"cores": 5}).json()["computer"]["cores"] == 5
    ran(p, "stop_now")
    over(p)
    starts = [a for a, _ in journal(tmp_path)]
    assert max(sum(1 for a, b in journal(tmp_path) if a <= t < (b or 1e18)) for t in starts) == 3


def line_of(job, **more):
    """A line of the list, of a study that runs (this process stands for its manager)."""
    jobs.write({"id": job, "study": job, "pid": os.getpid(), "host": study_lock.host(), "began": ord(job), "left": 1000, "here": True,
                "priority": "normal", "workers": 1, "at_once": None, "running": 0, "most": jobs.AT_ONCE_MOST, **more})


def seen_of(job):
    e = next(x for x in jobs.view()["running"] if x["id"] == job)
    return e["may"], e["capped"]


@pytest.fixture
def as_manager(monkeypatch):
    """This process as the manager of study `a`, whose limit on open files is no bar."""
    monkeypatch.setattr(jobs, "ME", "a")
    monkeypatch.setattr(jobs, "_MOST", None)
    monkeypatch.setattr(jobs, "_files_allow", lambda: jobs.AT_ONCE_MOST)


def test_what_is_said_of_the_number_at_once_is_what_the_rounds_pool_can_run(tmp_path, monkeypatch, as_manager):
    most = jobs.AT_ONCE_MOST
    room = jobs.pool_size(1)
    assert room == most                                                    # for a number set later, whatever the cores

    def entry(at_once):
        line_of("a", at_once=at_once)
        return (jobs.may_run("a", 1), *seen_of("a"))
    assert entry(40) == (40, 40, None)
    assert entry(most + 100) == (most, most, "most")
    room = jobs.pool_size(most + 100)
    assert room == most                                                    # ... also for a round started with more
    monkeypatch.setattr(jobs, "_files_allow", lambda: 10)
    room = jobs.pool_size(1)
    assert room == 10 and entry(40) == (10, 10, "most")
    monkeypatch.setattr(jobs, "_files_allow", lambda: most)
    monkeypatch.setattr(jobs.sys, "platform", "win32")
    threads, workers = jobs.pool_size(1), jobs.pool_size(1, processes=True)
    assert (threads, workers) == (most, 61)
    assert entry(100) == (61, 61, "most")                                  # Windows waits for no more processes than that


def test_a_line_that_does_not_say_what_it_can_run_is_not_guessed_at(tmp_path):
    jobs.write({"id": "a", "study": "a", "pid": os.getpid(), "host": study_lock.host(), "began": 1, "left": 1000, "here": True,
                "priority": "normal", "workers": 1, "at_once": 40, "running": 2})          # as 1.65.1's manager writes it
    assert seen_of("a") == (None, None)


def test_the_reason_said_is_the_true_one(tmp_path):
    line_of("a", at_once=5, workers=5)
    line_of("b", here=False, workers=None, left=30)                        # a farm, a wrapper: no core of this computer's runs
    jobs.set_computer(2)
    assert jobs.may_run("a", 5) == 2 and seen_of("a") == (2, "cores")
    jobs.set_computer(8)
    assert jobs.may_run("a", 5) == 5 and seen_of("a") == (5, None)         # beside another, and nothing holds it
    line_of("b", at_once=8, workers=8)
    assert seen_of("a") == (4, "shared") and seen_of("b") == (4, "shared")
    line_of("b", at_once=1)
    assert seen_of("b") == (1, None)                                       # it has its number: nothing to say
    jobs.set_computer(1)
    line_of("a", at_once=5, running=1)
    line_of("b", at_once=2, workers=2)
    assert seen_of("b") == (0, "shared")                                   # none at all has its words too
    line_of("a", paused=True)
    jobs.set_computer(4)
    line_of("b", at_once=8, workers=8, cores_per_run=3)
    assert seen_of("b") == (1, "cores") and seen_of("a")[1] is None


@pytest.mark.skipif(os.name == "nt", reason="Windows has no such limit")
@pytest.mark.parametrize("soft, hard, allows", [(256, None, 256), (128, 200, 45)])
def test_the_limit_on_open_files_is_raised_and_counted(soft, hard, allows):
    code = ("import resource, sys\nfrom svcore.launch import jobs\nsoft, hard = int(sys.argv[1]), int(sys.argv[2])\n"
            "resource.setrlimit(resource.RLIMIT_NOFILE, (soft, hard if hard else resource.getrlimit(resource.RLIMIT_NOFILE)[1]))\n"
            "print(jobs._files_allow())")
    r = subprocess.run([sys.executable, "-c", code, str(soft), str(hard or 0)], cwd=BACKEND, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and int(r.stdout) == allows, r.stderr + r.stdout


def test_a_round_runs_more_at_once_than_the_computer_has_processors(tmp_path):
    n = (os.cpu_count() or 1) + 3
    p = make(tmp_path, f"1:1:{n + 2}", workers=1, first=n + 2, all=60)
    ran(p)
    e = until(lambda: next((x for x in listed()["running"] if x.get("running") == 1), None))
    assert client.post("/api/sweeps/running/set", json={"id": e["id"], "what": {"at_once": n}}).status_code == 200
    until(lambda: len(run_pids(tmp_path)) == n)                          # counted: so many programs
    assert all(study_lock._pid_alive(pid) for pid in run_pids(tmp_path))
    e = until(lambda: next((x for x in listed()["running"] if x.get("running") == n), None))
    assert (e["may"], e["capped"]) == (n, None)
    ran(p, "stop_now")
    over(p)


def cli_study(tmp, **cfg):
    """A study whose runs are the app's own command line (`{{study_cli}} wrap`): they go in a pool of processes."""
    tmp.mkdir(exist_ok=True)
    p = make(tmp, "1:1:6", workers=2, **cfg)
    (tmp / "run.py").write_text("import os, runpy, sys\ndef main(argv):\n    sys.argv = ['sim.py', argv[0]]\n"
                                "    runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sim.py'), run_name='__main__')\n")
    d = json.load(open(p))
    d["launcher"]["submit"] = ["{{study_cli}}", "wrap", "{{study_dir}}/run.py", "{{params_file}}"]
    json.dump(d, open(p, "w"))
    return p


def test_the_apps_own_commands_are_counted_while_they_run_and_go_on_after_a_crash(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    pa = cli_study(a, all=60)
    b.mkdir()
    pb = make(b, workers=2)
    computer_cores(2)
    ran(pa)

    def line(p):
        return next((e for e in listed()["running"] if e["study"] == p), {})
    until(lambda: line(pa).get("running") == 2 and listed()["used"] == 2)
    ran(pb)
    until(lambda: line(pb).get("sent") == 6 and line(pb).get("state") == "waiting")
    time.sleep(1.5)                                                       # (longer than the list is kept between two looks)
    assert started(b) == []                                               # nothing on top of the other's runs
    ran(pb, "stop_now")
    over(pb)
    started(a)
    os.kill(of_manager(pa), signal.SIGTERM if os.name == "nt" else signal.SIGKILL)
    pr = over(pa)
    assert "stopped unexpectedly" in pr["error"] and pr["interrupted"]["left"] == 6
    say(a)
    ran(pa)                                                               # its lines name no process: what has no result is run again
    assert over(pa)["error"] == "" and {q.state for q in S.load(pa).history[0].proposals} == {"done"}


def test_two_studies_pressed_at_one_moment_stay_within_the_cores(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    pa, pb = make(a, "1:1:12", workers=8, all=60), make(b, "1:1:12", workers=8, all=60)
    computer_cores(4)
    ran(pa)
    ran(pb)
    until(lambda: len(listed()["running"]) == 2 and all(e.get("sent") == 12 for e in listed()["running"]))
    time.sleep(3)
    assert len(run_pids(a)) + len(run_pids(b)) == 4 and listed()["used"] == 4
    for p in (pa, pb):
        ran(p, "stop_now")
        over(p)


def test_a_run_is_counted_for_the_others_before_it_starts(tmp_path, monkeypatch, as_manager):
    monkeypatch.setattr(jobs, "_GOING", 0)
    monkeypatch.setattr(jobs, "_LAST", [0.0, 0])
    jobs.set_computer(4)
    line_of("a", at_once=4, workers=4)
    line_of("b", at_once=4, workers=4)
    other = jobs._taken("b")
    with open(other, "w") as f:
        json.dump({"taken": 4}, f)                                        # b is about to start four: nothing of them is in its line yet
    turns, got, stop = jobs.Turns(4), [], threading.Event()

    def one():
        with turns.slot(0, stop):
            got.append(jobs.read("a").get("taken"))                       # said before the run starts
    th = threading.Thread(target=one, daemon=True)
    th.start()
    th.join(1.5)
    assert th.is_alive() and got == []
    os.unlink(other)
    th.join(10)
    assert got == [1] and jobs.read("a")["taken"] == 0


def test_a_wrappers_study_takes_no_share_of_the_cores(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    pa, pb = make(a), make(b, workers=2, all=60)
    d = json.load(open(pa))
    d["launcher"].update(run_as="wrapper", local_workers=None, submit=[sys.executable, "-c", "import time; time.sleep(60)"])
    json.dump(d, open(pa, "w"))
    computer_cores(2)
    ran(pa)
    until(lambda: any(e["study"] == pa and e.get("sent") for e in listed()["running"]))
    ran(pb)
    until(lambda: len(run_pids(b)) == 2)                                  # both cores are b's
    e = {x["study"]: x for x in listed()["running"]}
    assert (e[pa]["here"], e[pa]["may"], e[pa]["capped"]) == (False, None, None) and e[pb]["capped"] is None
    for p in (pb, pa):
        ran(p, "stop_now")
        over(p)


def test_what_ends_with_no_page_open_is_marked_to_be_told(tmp_path):
    jobs._SEEN.clear()                                           # (what an earlier test wrote in its own home)
    p = make(tmp_path, "1:1:3")
    loop.start_background(S.load(p), "next")                     # nobody asks: no page
    until(lambda: not loop.busy(S.load(p)))
    assert jobs.entries()[0]["unseen"] is True
    client.get("/api/sweeps/running")                            # a page is there
    ran(p)
    over(p)
    assert jobs.entries()[0]["unseen"] is False


def test_a_line_opened_says_what_runs_and_what_failed(tmp_path):
    p = make(tmp_path, workers=2, fail=[1], sleep={"3": 60, "4": 60})
    ran(p)
    e = until(lambda: next((x for x in listed()["running"] if x.get("done") == 1 and x.get("running") == 2), None))
    assert (e["first_round"], e["failed"]) == (1, 1)
    got = client.get("/api/sweeps/running/detail", params={"id": e["id"]}).json()
    assert got["round"] == 1 and sorted(x["values"]["a"] for x in got["going"]) == [3, 4] and all(x["log"] and x["seconds"] >= 0 for x in got["going"])
    assert [(x["values"]["a"], "licence" in x["reason"]) for x in got["failed"]] == [(1, True)]
    assert client.get("/api/sweeps/running/detail", params={"id": "nothing"}).status_code == 404
    ran(p, "stop_now")
    over(p)


def test_the_end_of_the_manager_before_is_not_the_next_ones(tmp_path, monkeypatch):
    """Run pressed as soon as a round has ended, the process that managed it still closing: its end let go of the lock that was on its way to
    the next manager, which then ended without a word - "the rounds stopped unexpectedly", and nothing ran (GitHub, one press in a hundred)."""
    import subprocess
    p = make(tmp_path, "1:1:9", first=3)
    ran(p)
    over(p)
    before = subprocess.Popen(["true"] if os.name != "nt" else ["cmd", "/c", "exit"])
    before.wait()
    real = subprocess.Popen

    def slow(args, *a, **kw):
        if "_manage" in args:                                      # the lock is taken, the next one is about to be started
            manager._MINE[os.path.abspath(p)] = before, "the token of the one before"
            assert manager.alive(p) is False                       # (the page asks)
            manager._watch(os.path.abspath(p), before, "the token of the one before")
        return real(args, *a, **kw)
    with monkeypatch.context() as m:
        m.setattr(manager.subprocess, "Popen", slow)
        ran(p)
    x = over(p)
    assert not x["error"] and len(x["points"]) == 2, x
