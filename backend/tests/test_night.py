"""Rule U (docs/dev/RUN_SWEEPS_FLOW.md, docs/dev/reviews/sf/night.md): a night's campaign that is interrupted goes on -
the runner killed in round 1 and 2, after its last run, a full disk; the times, the best so far, the pause, the logs."""
import errno
import json
import os
import signal
import subprocess
import sys
import threading

import pandas as pd
import pytest
from study_clock import no_waiting, real, time  # noqa: F401
from fastapi.testclient import TestClient

from app.main import app
from svcore import atomic
from svcore import launcher as L
from svcore import loop, night
from svcore import study as S
from svcore import study_lock
from whole_line import ADD

client = TestClient(app)
BACKEND = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
# one run: `a` seconds are read from a file, so a test says how long each takes; every start is written down
SIM = ADD + r'''
import json, os, sys, time
p = json.load(open(sys.argv[1]))
here = os.path.dirname(os.path.abspath(__file__))
add(os.path.join(here, "started.txt"), "%g\n" % p["a"])
cfg = json.load(open(os.path.join(here, "cfg.json")))
time.sleep(cfg.get("sleep", {}).get("%g" % p["a"], cfg.get("all", 0)))
end = time.time() + 60                                        # held: it ends only when the test lets it go
while p["a"] in cfg.get("hold", []) and not os.path.exists(os.path.join(here, "go_%g" % p["a"])) and time.time() < end:
    time.sleep(.05)
if cfg.get("fail") == "all" or p["a"] in cfg.get("fail", []):
    print("licence %d denied" % os.getpid()); sys.exit(3)
if cfg.get("talk"):
    sys.stdout.write("first line\n" + "x" * 99 + "\n"); sys.stdout.write(("y" * 99 + "\n") * cfg["talk"]); print("last line")
os.makedirs(os.path.dirname(p["out"]), exist_ok=True)
open(p["out"], "w").write("a,y,run_id\n%s,%s,%s\n" % (p["a"], abs(p["a"] - 6), p["run_id"]))
'''


def make(tmp, values="1:1:6", workers=2, first=None, **cfg):
    (tmp / "sim.py").write_text(SIM)
    say(tmp, **cfg)
    d = {"version": 1, "name": "night", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"y": "output"},
                                                    "objective": {"expr": "y", "sense": "min"}}],
         "shared": [{"name": "a"}], "search": {"params": {"a": {"text": values}}},
         "start": {"pick": {"how": "first", "n": first} if first else {"how": "all"}},
         "next": {"strategy": "pool", "pick": {"how": "first", "n": first or 6}},
         "launcher": {"submit": [sys.executable, "{{study_dir}}/sim.py", "{{params_file}}"], "local_workers": workers,
                      "params_name": "{{table}}/{{run_id}}.json", "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "out": "{{results_file}}"}',
                      "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv"}}}
    p = str(tmp / "night.svstudy.json")
    json.dump(d, open(p, "w"))
    return p


def say(tmp, **cfg):
    (tmp / "cfg.json").write_text(json.dumps(cfg))


def started(tmp):
    f = tmp / "started.txt"
    got = [float(x) for x in f.read_text().split()] if f.exists() else []
    f.write_text("")
    return sorted(got)


def runner(p, code="loop.run_round(studies.load(sys.argv[1]))"):
    return subprocess.Popen([sys.executable, "-c", f"import sys\nfrom svcore import launcher, loop\nfrom svcore import study as studies\n{code}", p],
                            cwd=BACKEND, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)


def power_cut(group):
    """Everything of it at one moment: stopped first, or a run dies a moment before its manager, which still writes down that it failed (macOS)."""
    os.killpg(group, signal.SIGSTOP)
    time.sleep(0.1)
    os.killpg(group, signal.SIGKILL)


def until(f, s=40):
    end = time.time() + s
    while time.time() < end:
        got = f()
        if got:
            return got
        time.sleep(0.05)
    raise AssertionError("never happened")


def kill(proc):
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, timeout=20)
    else:
        power_cut(proc.pid)                                   # the runs go with it
    proc.wait(20)


posix = pytest.mark.skipif(os.name == "nt", reason="kill -9 of a process group")


@real
@posix
@pytest.mark.parametrize("k", [1, 2])
def test_killed_in_a_round_goes_on_with_exactly_the_missing(tmp_path, k):
    p = make(tmp_path, "1:1:12", first=6, all=0.1)
    if k == 2:
        loop.run_round(S.load(p))
    lo = 6 * (k - 1)
    say(tmp_path, sleep={f"{lo + i:g}": 60 for i in (3, 4, 5, 6)})
    started(tmp_path)
    proc = runner(p)
    results = tmp_path / "next" / f"round_{k}" / "results"
    until(lambda: results.is_dir() and len(list(results.glob("*.csv"))) == 2 and len((tmp_path / "started.txt").read_text().split()) == 4)
    kill(proc)
    started(tmp_path)

    st = client.post("/api/sweeps/study/open", json={"study_path": p}).json()["study"]           # the moment it is opened
    assert sum(r["state"] == "done" for r in st["history"][-1]["proposals"]) == 2
    pr = client.get("/api/sweeps/loop/progress", params={"study_path": p}).json()
    assert not pr["running"] and pr["interrupted"]["round"] == k and pr["interrupted"]["why"] == "closed"
    assert (pr["interrupted"]["sent"], pr["interrupted"]["back"], pr["interrupted"]["left"]) == (6, 2, 4)
    rk = client.post("/api/sweeps/common", json={"study_path": p}).json()
    assert [w["code"] for w in rk["warnings"]] == ["runs_missing"] and rk["computed_on"]["not_run"] == 4    # no star over them

    say(tmp_path, all=0)
    out = loop.run_round(S.load(p))
    assert out["round"] == k and started(tmp_path) == [lo + 3, lo + 4, lo + 5, lo + 6]                      # those, and only those
    s = S.load(p)
    assert len(s.history) == k and {q.state for q in s.history[-1].proposals} == {"done"}
    rk = client.post("/api/sweeps/common", json={"study_path": p}).json()
    assert rk["warnings"] == [] and next(r for r in rk["rows"] if r["feasible"])["values"] == {"a": 6}


@real
@posix
def test_died_after_the_last_run_and_before_the_rounds_end(tmp_path):
    p = make(tmp_path)
    proc = runner(p, "launcher.end_round = launcher._write_record = (lambda f: lambda r, *a: f(r, *a) if not (isinstance(a[0], dict) and a[0].get('finished')) "
                     "else __import__('os')._exit(9))(launcher._write_record)\nloop.run_round(studies.load(sys.argv[1]))")
    proc.wait(60)
    started(tmp_path)
    assert len(list((tmp_path / "next" / "round_1" / "results").glob("*.csv"))) == 6
    pr = client.get("/api/sweeps/loop/progress", params={"study_path": p}).json()
    assert not pr["running"] and pr["interrupted"] is None and pr["points"][0]["runs"] == 6 and pr["best"]["values"] == {"a": 6}
    rec = json.load(open(tmp_path / "next" / "round_1" / "submit.json"))
    assert rec["ended"]["reason"] == "runs_ended"


@real
@posix
def test_a_file_cut_by_the_power_is_no_result(tmp_path):
    p = make(tmp_path, sleep={"3": 60, "4": 60})
    proc = runner(p)
    results = tmp_path / "next" / "round_1" / "results"
    until(lambda: results.is_dir() and len(list(results.glob("*.csv"))) == 2 and len((tmp_path / "started.txt").read_text().split()) == 4)
    kill(proc)
    q = next(q for q in S.load(p).history[0].proposals if q.values["a"] == 3)
    (results / f"{q.run_id}.csv").write_text(f"a,y,run_id\n3,3")                                   # half a line of it was on the disk
    st = L.status(S.load(p))
    assert st["counts"]["done"] == 2 and st["counts"]["missing"] == 4


def _disk(monkeypatch):
    """A disk that fills up when told: every file the app writes whole fails as the system says it."""
    real, full = atomic.atomic_write, {"on": False}

    def write(path, *a, **kw):
        if full["on"]:
            raise OSError(errno.ENOSPC, "No space left on device", path)
        return real(path, *a, **kw)
    parts = [m for k, m in sys.modules.items() if k.startswith("svcore.launch.") and hasattr(m, "atomic_write")]
    assert len(parts) >= 5                                      # (each has the name for itself)
    for m in (*parts, S, loop):
        monkeypatch.setattr(m, "atomic_write", write)
    return full


def _goes_on(tmp_path, p, ran):
    """Space was made: the page is told what is missing, and the next press runs that - every run once in all."""
    pr = client.get("/api/sweeps/loop/progress", params={"study_path": p}).json()
    assert not pr["running"] and (pr["interrupted"] or {"left": 0})["left"] == 6 - len(ran), pr["interrupted"]
    started(tmp_path)
    say(tmp_path)
    loop.run_round(S.load(p))
    s = S.load(p)
    assert all(q.state == "done" for q in s.history[0].proposals) and len(s.history) == 1
    if len(ran) < 6:
        assert started(tmp_path) == [a for a in (1, 2, 3, 4, 5, 6) if a not in ran]


def test_the_disk_is_full_in_the_middle(tmp_path, monkeypatch):
    full = _disk(monkeypatch)
    p = make(tmp_path, workers=1, sleep={"3": 60})
    loop.start_background(S.load(p), "next")
    until(lambda: (tmp_path / "started.txt").exists() and len((tmp_path / "started.txt").read_text().split()) == 3)
    full["on"] = True                                           # the third run is going
    until(lambda: not loop.busy(S.load(p)))
    said = loop.ERRORS[loop._key(S.load(p))]
    assert "disk" in said.lower() and "Errno" not in said
    assert not loop.rounds_running()                            # no pool goes on behind a loop that has stopped
    full["on"] = False
    _goes_on(tmp_path, p, [1, 2])


@pytest.mark.parametrize("at", [1, 4, 6])
def test_the_disk_is_full_while_runs_end_one_after_the_other(tmp_path, monkeypatch, at):
    """No time to notice it: runs of no length end while it is full, the last one too. What came back counts, no more, no less."""
    full = _disk(monkeypatch)
    p = make(tmp_path, workers=2)
    loop.start_background(S.load(p), "next")
    results = tmp_path / "next" / "round_1" / "results"
    until(lambda: results.is_dir() and len(list(results.glob("*.csv"))) >= at)
    full["on"] = True
    until(lambda: not loop.busy(S.load(p)))
    until(lambda: not loop.rounds_running())
    full["on"] = False
    _goes_on(tmp_path, p, [float(f.read_text().splitlines()[1].split(",")[0]) for f in results.glob("*.csv")])


def test_the_disk_is_full_just_as_a_round_is_sent(tmp_path, monkeypatch):
    """The round is in the study, and not one run of it was started: it was passed over for a round 2 in silence."""
    p = make(tmp_path, "1:1:12", first=6)
    real = L.write_params

    def no_room(*a, **kw):
        raise OSError(errno.ENOSPC, "No space left on device", p)
    monkeypatch.setattr(L, "write_params", no_room)
    loop.start_background(S.load(p), "next")
    until(lambda: not loop.busy(S.load(p)))
    monkeypatch.setattr(L, "write_params", real)
    assert len(S.load(p).history) == 1
    _goes_on(tmp_path, p, [])


def test_the_estimate_and_what_runs_and_waits(tmp_path):
    # the states between - 2 done, then 4 - are held by the runs: they lasted 1.5 s, and a slow look (kept four times what it took,
    # pace.now_of) passed them by
    p = make(tmp_path, workers=2, all=1.5, hold=[3, 4, 5, 6])
    let_go = lambda *a: [(tmp_path / f"go_{x}").write_text("") for x in a]
    assert client.get("/api/sweeps/loop/progress", params={"study_path": p}).json()["estimate"] is None        # no basis: nothing said
    assert client.post("/api/sweeps/launcher/try", json={"study_path": p}).json()["exit_code"] == 0
    t = client.post("/api/sweeps/round", json={"study_path": p}).json()["estimate"]
    assert t["basis"] == "test_run" and t["at_once"] == 2 and 2.5 < t["left_s"] <= 6 and t["ends_at"] > time.time()
    loop.start_background(S.load(p), "next")

    def look():
        return client.get("/api/sweeps/loop/progress", params={"study_path": p}).json()
    n = until(lambda: (lambda x: x if x["now"] and x["now"]["done"] == 2 and x["now"]["running"] == 2 else None)(look()))["now"]
    assert (n["sent"], n["known"], n["paused"], n["slow"]) == (6, True, None, [])
    assert n["waiting"] <= 2                                                        # (a run that ended and is not read yet does not wait)
    let_go(3, 4)
    n = until(lambda: (lambda x: x if x["now"] and x["now"]["done"] >= 4 else None)(look()))
    assert n["now"]["estimate"]["basis"] == "this_round" and 0 <= n["now"]["estimate"]["left_s"] <= 3
    assert n["runs"]["running"] + n["runs"]["waiting"] <= 6 - n["now"]["done"]      # (one that ended and is not read yet is neither)
    let_go(5, 6)
    until(lambda: not loop.busy(S.load(p)))
    assert look()["estimate"]["basis"] == "rounds" and look()["now"] is None


def test_the_best_so_far(tmp_path, monkeypatch):
    monkeypatch.setattr(loop, "SNAPSHOT_S", 0.2)
    p = make(tmp_path, workers=2, sleep={"5": 6, "6": 6})
    loop.start_background(S.load(p), "next")
    pr = until(lambda: (lambda x: x if (x.get("so_far") or {}).get("back") == 4 and x["so_far"]["best"]["values"] == {"a": 4} else None)(
        client.get("/api/sweeps/loop/progress", params={"study_path": p}).json()))
    assert pr["running"] and (pr["so_far"]["back"], pr["so_far"]["sent"]) == (4, 6) and pr["computed_on"]["waiting"] == 2
    assert "so_far" in [w["code"] for w in pr["warnings"]]                         # so no page puts a green star on it
    until(lambda: not loop.busy(S.load(p)))
    rk = client.post("/api/sweeps/common", json={"study_path": p}).json()
    assert rk["warnings"] == [] and next(r for r in rk["rows"] if r["feasible"])["values"] == {"a": 6}
    assert json.load(open(tmp_path / "next" / "round_1" / "submit.json"))["ended"]["reason"] == "runs_ended"


@pytest.mark.parametrize("answer", ["go_on", "stop_now"])
def test_five_failures_alike_pause_the_round(tmp_path, answer):
    p = make(tmp_path, "1:1:12", workers=2, fail="all")

    def look():
        return client.get("/api/sweeps/loop/progress", params={"study_path": p}).json()
    loop.start_background(S.load(p), "next")
    n = until(lambda: (look()["now"] or {}).get("paused") and look()["now"])
    time.sleep(1)
    assert n["paused"]["why"] == "same_failure" and "licence" in n["paused"]["said"] and look()["now"]["paused"]
    assert n["failed"] >= 5 and n["failed"] + n["running"] + n["waiting"] <= 12 and n["waiting"] <= 7      # what failed does not wait
    assert len((tmp_path / "started.txt").read_text().split()) <= 6                # the two running then, no more
    rows = client.post("/api/sweeps/round", json={"study_path": p, "view": "sent"}).json()["rows"]
    assert [x["run"]["live"] for x in rows].count("failed") >= 5 and "missing" not in {x["run"]["live"] for x in rows}      # known before the round ends
    say(tmp_path)
    r = client.post("/api/sweeps/loop", json={"study_path": p, "action": answer})
    assert r.status_code == 200, r.text
    until(lambda: not loop.busy(S.load(p)))
    done = [q.state for q in S.load(p).history[0].proposals]
    assert done.count("done") == (12 - len([x for x in done if x == "failed"]) if answer == "go_on" else 0)
    if answer == "stop_now":
        assert look()["interrupted"]["left"] >= 6                                    # those that never ran, not the ones that failed


def test_a_good_run_first_and_failures_do_not_pause(tmp_path):
    p = make(tmp_path, "1:1:12", workers=1, fail=[2, 3, 4, 5, 6, 7, 8])
    loop.run_round(S.load(p))
    assert sum(q.state == "done" for q in S.load(p).history[0].proposals) == 5


def test_a_slow_run_is_marked_not_ended(tmp_path):
    p = make(tmp_path, "1:1:7", workers=1, all=0.1, sleep={"7": 5})
    loop.start_background(S.load(p), "next")
    n = until(lambda: (client.get("/api/sweeps/loop/progress", params={"study_path": p}).json()["now"] or {}).get("slow"))
    assert n[0]["run_index"] == 7 and n[0]["seconds"] >= 5 * n[0]["median_s"] - 0.11      # (both are rounded: 0.6 s was asked at the very moment of 5 x 0.12)
    until(lambda: not loop.busy(S.load(p)))
    assert S.load(p).history[0].proposals[-1].state == "done"


def test_a_log_keeps_its_first_and_last_part(tmp_path):
    p = make(tmp_path, "1:1:1", workers=1, talk=60000)
    loop.run_round(S.load(p))
    f = next((tmp_path / "next" / "round_1" / "logs").glob("*.log"))
    text = f.read_text()
    assert f.stat().st_size < 2_100_000 and "first line" in text and text.rstrip().endswith("last line") and "bytes left out" in text


def test_the_program_awake_and_the_browser_mode(tmp_path, monkeypatch):
    from app.routes import system
    from svcore import awake
    held = []
    monkeypatch.setattr(awake.Awake, "hold", lambda self: held.append("on") if not held or held[-1] == "off" else None)
    monkeypatch.setattr(awake.Awake, "let_go", lambda self: held.append("off") if held and held[-1] == "on" else None)
    monkeypatch.setattr(system, "WATCHDOG", {"enabled": True, "last": time.time() - 9999, "bye": None})
    p = make(tmp_path, workers=6, all=2.5)
    loop.start_background(S.load(p), "next")
    until(lambda: held == ["on"])
    assert not system.idle_too_long()                                               # a tab closed, a round running: it goes on
    r = client.get("/api/sweeps/rounds-running").json()["rounds"]
    assert r[0]["round"] == 1 and 1 <= r[0]["left"] <= 6 and r[0]["study"] == p      # (a slow machine asks late: some have ended)
    until(lambda: not loop.busy(S.load(p)))
    until(lambda: held == ["on", "off"])
    system.WATCHDOG["last"] = time.time() - 9999                                    # (the asks of this test were a page's)
    assert system.idle_too_long()                                                   # its end written: now the process ends
    system.WATCHDOG.update(last=time.time() - 400, looked=time.time() - 330)        # the PC slept, tab open
    assert not system.idle_too_long() and not system.idle_too_long()
    assert awake.slept(0, 100) and not awake.slept(0, 1)


def test_stop_and_go_on_later_writes_the_rounds_end(tmp_path):
    p = make(tmp_path, workers=2, sleep={"3": 60, "4": 60})
    loop.start_background(S.load(p), "next")
    until(lambda: (client.get("/api/sweeps/loop/progress", params={"study_path": p}).json()["now"] or {}).get("done") == 2)
    t = time.time()
    assert client.post("/api/window/close", json={"rounds": "stop"}).status_code == 200 and time.time() - t < 20
    pr = client.get("/api/sweeps/loop/progress", params={"study_path": p}).json()
    assert not pr["running"] and pr["interrupted"]["why"] == "stopped" and pr["interrupted"]["left"] == 4
    from app.routes import system
    system.WINDOW_STATE["close_ok"] = False


def test_study_show_says_that_a_round_was_cut_off(tmp_path, monkeypatch):
    """An agent asks `study-show` first: "1 round(s) done" over a round that was cut off sent it on to conclude."""
    from signalviewer import study_agents
    from svcore import loop
    asked = []
    monkeypatch.setattr(loop, "settle", lambda path: asked.append(path))
    monkeypatch.setattr(loop, "interrupted", lambda s: {"round": 1, "sent": 12, "back": 8, "failed": 0, "left": 4, "why": "closed", "at": 1.0})
    path = tmp_path / "a.svstudy.json"
    path.write_text(json.dumps({"version": 1, "name": "a", "tables": [{"id": "T1", "paths": []}], "shared": [{"name": "az"}],
                                "search": {"params": {"az": {"text": "1, 2"}}}}), encoding="utf-8")
    assert study_agents.show(str(path))["interrupted"]["left"] == 4 and asked == [str(path)]


def test_one_value_that_never_worked_does_not_stop_the_night(tmp_path):
    """The case *A run that fails*: round 1 worked; round 2 began with five runs of one value that fails - the other runs
    of the round were kept waiting for an answer."""
    p = make(tmp_path, "1:1:2", workers=1)
    d = json.load(open(p))
    d["shared"].append({"name": "b"})
    d["search"]["params"]["b"] = {"text": "0"}
    d["launcher"]["params_template"] = d["launcher"]["params_template"].replace('"a": {{a}}', '"a": {{a}}, "b": {{b}}')
    json.dump(d, open(p, "w"))
    loop.run_round(S.load(p))
    say(tmp_path, fail=[7])
    sets = [{"a": 7, "b": k} for k in range(1, 8)] + [{"a": 8, "b": k} for k in range(1, 4)]
    loop.start_background(S.load(p), "next", manual={"sets": sets})
    until(lambda: not loop.busy(S.load(p)))
    states = [q.state for q in S.load(p).history[1].proposals]
    assert states == ["failed"] * 7 + ["done"] * 3


def test_failures_at_several_values_pause_a_study_that_had_worked(tmp_path):
    """The licence lost at 02:00: other rounds worked, now everything fails."""
    w = night.Watch(str(tmp_path), threading.Event(), {str(i): {"a": i, "b": 5} for i in range(9)}, [{"a": 1, "b": 5}])
    for i in range(5):
        assert w.paused is None and w.ended(str(i), 3, "licence denied") == 3
    assert w.paused


def test_a_run_written_whole_in_one_line_has_its_end(tmp_path):
    """A tried run that is counted (launch/trial.take): 0.35 s, and the table said 63.6 s and counting - its end was dropped."""
    night.write(str(tmp_path), sent=100.0)
    night.write(str(tmp_path), run="a", t0=40.0, t1=40.35, code=0)
    night.write(str(tmp_path), run="b", t0=101.0, pid=1)
    assert night.times(str(tmp_path)) == {"a": [40.0, 40.35], "b": [101.0, None]} and night.read(str(tmp_path))["runs"]["a"]["code"] == 0
