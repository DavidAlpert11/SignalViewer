"""SWP-1: the faults a fresh review found in the rounds' manager, each as it was met (numbered as the review's)."""
import json
import os
import signal
import sys
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_night import make, until
from test_rounds_manager import gone, listed, look, nothing_left, of_manager, over, ran  # noqa: F401 (the fixture: no manager outlives a test)

from app.main import app
from svcore import launcher as L
from svcore import loop, night, study_lock
from svcore import study as S
from svcore.launch import jobs, manager, outside

client = TestClient(app)


def _farm(tmp_path, **launcher):
    """A farm: the command only queues the runs, and they are never run here."""
    p = make(tmp_path, "1:1:3")
    d = json.load(open(p))
    d["launcher"].update({"submit": [sys.executable, "-c", "print('queued')"], "local_workers": None, "submit_returns": "queued",
                          "cancel": [sys.executable, "-c", "open(r'%s', 'w').write('x')" % (tmp_path / "cancelled")], **launcher})
    json.dump(d, open(p, "w"))
    return p


@pytest.mark.parametrize("in_process", [False, True])
def test_1_stop_now_ends_a_farms_round_and_runs_its_cancel(tmp_path, monkeypatch, in_process):
    if in_process:
        monkeypatch.setenv("SV_ROUNDS_IN_PROCESS", "1")
    p = _farm(tmp_path)
    ran(p, "run")
    until(lambda: (look(p)["now"] or {}).get("sent") == 3)
    time.sleep(1.5)
    ran(p, "stop_now")
    over(p)
    assert (tmp_path / "cancelled").exists() and look(p)["interrupted"]["left"] == 3


def _left(tmp_path, entry=None):
    """A manager that is over and could not say how beside the study; `entry`: what its line in the list has."""
    p = make(tmp_path)
    manager.tell(p, {"token": "t", "at": 100.0, "pid": 7, "ended": False})
    if entry:
        jobs.write({"id": jobs.id_of(p), "study": p, "pid": 7, "host": study_lock.host(), "began": 101.0, **entry})
    loop.ERRORS.pop(p, None)
    assert not loop.busy(S.load(p))
    return loop.ERRORS.get(p, "")


def test_2_a_full_disk_is_said_from_the_lists_line(tmp_path):
    assert _left(tmp_path, {"ended_at": 102.0, "how": "error", "error": "The disk is full (there): make room."}) == "The disk is full (there): make room."


def test_2_a_full_disk_is_said_when_nothing_could_be_written(tmp_path, monkeypatch):
    monkeypatch.setattr(night, "_free", lambda folder: 0)
    assert "disk is full" in _left(tmp_path)


def test_2_else_it_ended_without_a_word(tmp_path):
    assert "stopped unexpectedly" in _left(tmp_path, {"ended_at": 102.0, "how": "died"})


def test_3_the_merge_program_runs_once_on_a_farms_round(tmp_path):
    p = make(tmp_path, "1:1:3")
    seen = tmp_path / "merges"
    (tmp_path / "m.py").write_text("import sys, time\nopen(r'%s', 'a').write('start\\n')\ntime.sleep(3)\nopen(sys.argv[1], 'w').write('a,y,run_id\\n1,5,r\\n')\n" % seen)
    d = json.load(open(p))
    d["launcher"].update(local_workers=None, submit_mode="run", submit_returns="queued",
                         merge={"by": "command", "command": [sys.executable, "{{study_dir}}/m.py", "{{round_dir}}/collected_T1.csv"]})
    json.dump(d, open(p, "w"))
    ran(p)
    t0 = time.time()
    while time.time() - t0 < 40:                                     # the page, asking as it does
        r = client.get("/api/sweeps/launcher/status", params={"study_path": p})
        if r.status_code == 200 and r.json()["finished"] and not look(p)["running"]:
            break
        time.sleep(.05)
    assert seen.read_text().split() == ["start"]


def _children(pid):
    """(Linux) the processes this one started."""
    out = []
    for d in Path("/proc").iterdir():
        try:
            if d.name.isdigit() and int((d / "stat").read_text().rpartition(")")[2].split()[1]) == pid:
                out.append(int(d.name))
        except (OSError, IndexError, ValueError):
            pass
    return out


def _running(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[0] != "Z"
    except OSError:
        return False


@pytest.mark.skipif(not os.path.isdir("/proc/self"), reason="the processes are looked up in /proc")
def test_4_the_pools_workers_end_with_a_killed_manager(tmp_path):
    p = make(tmp_path, "1:1:6", workers=2, all=60)
    d = json.load(open(p))
    d["launcher"]["submit"] = ["{{study_cli}}", "wrap", "{{study_dir}}/sim.py", "{{params_file}}"]
    json.dump(d, open(p, "w"))
    ran(p)
    pid = of_manager(p)
    until(lambda: (tmp_path / "started.txt").exists() and len((tmp_path / "started.txt").read_text().split()) >= 2)
    workers = _children(pid)
    assert len(workers) >= 2
    os.kill(pid, signal.SIGKILL)
    until(lambda: not any(_running(x) for x in workers), 15)       # ... and no run of it goes on beside the next press's
    over(p)


def test_5_a_pool_on_windows_is_never_larger_than_it_can_be(monkeypatch):
    asked = []
    monkeypatch.setattr(outside.cf, "ProcessPoolExecutor", lambda **k: asked.append(k["max_workers"]))
    monkeypatch.setattr(sys, "platform", "linux")
    outside.Outside().pool(128)
    monkeypatch.setattr(sys, "platform", "win32")
    outside.Outside().pool(128)
    assert asked == [128, 61]


def test_6_a_process_number_of_before_a_restart_is_nobody(tmp_path):
    p = make(tmp_path)
    other = os.getppid()                                             # alive now, and not the one that wrote these
    # (Windows names no start of the computer: there a process's own start time tells it from the one that had its number)
    born = "another time" if os.name == "nt" else None
    with open(study_lock.lock_file(p), "w") as f:
        json.dump({"by": "rounds", "pid": other, "host": study_lock.host(), "born": born, "boot": "another start", "token": "t",
                   "app": {"pid": 999999, "born": None}}, f)
    assert not manager.alive(p) and study_lock.runner(p) is None
    jobs.write({"id": "old", "study": p, "pid": other, "born": born, "boot": "another start", "host": study_lock.host(), "began": 1, "left": 40})
    assert [(e["id"], e["how"]) for e in jobs.entries()] == [("old", "died")]
    with study_lock.running(p):
        pass


def test_6_on_macos_a_process_says_when_it_began(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(os, "name", "posix")
    monkeypatch.setattr(study_lock, "_say", lambda args: "Mon Dec 28 10:00:00 2026" if args[:3] == ["ps", "-o", "lstart="] else None)
    monkeypatch.setattr(study_lock, "_BORN", {})
    assert study_lock._born(4321) == "Mon Dec 28 10:00:00 2026"


def test_7_and_8_the_hour_of_a_paused_round_is_awake_time_since_somebody_was_there(tmp_path, monkeypatch):
    p = make(tmp_path)
    rdir = tmp_path / "next" / "round_1"
    rdir.mkdir(parents=True)
    night.write(str(rdir), sent=1.0)
    night.write(str(rdir), paused={"why": "same_failure", "at": time.time() - 36000, "runs": 5, "said": "x", "exit": 3})     # (the computer slept on it)
    stopped, clock = [], [1000.0]
    monkeypatch.setattr(loop.L, "stop_now", lambda s, k=None: stopped.append(1))
    monkeypatch.setattr(outside, "tick", lambda: clock[0])
    monkeypatch.setitem(loop._ENTRY, p, {"id": "job", "study": p})
    monkeypatch.setattr(loop, "_WAITS", {})
    monkeypatch.setattr(loop, "_ALONE", set())
    loop._list(p, str(rdir))
    clock[0] += 3000
    loop._list(p, str(rdir))
    assert not stopped                                               # awake for less than the hour, whatever the clock on the wall says
    jobs.seen(active=True)
    os.utime(os.path.join(jobs.folder(), "somebody"), (time.time() + 5,) * 2)
    clock[0] += 1000
    loop._list(p, str(rdir))
    assert not stopped                                               # somebody was there: the hour begins again
    clock[0] += 3601
    loop._list(p, str(rdir))
    assert stopped


def test_8_only_a_key_or_a_pointer_counts_as_somebody(tmp_path, monkeypatch):
    os.makedirs(jobs.folder(), exist_ok=True)
    monkeypatch.setattr(jobs, "_SEEN", {})
    assert client.post("/api/ping", json={"active": False}).status_code == 200
    assert not jobs.unseen() and jobs.somebody_at() == 0             # a page is open; nobody is at it
    client.get("/api/sweeps/running")
    assert jobs.somebody_at() == 0
    client.post("/api/ping", json={"active": True})
    assert jobs.somebody_at() > 0


def test_9_a_manager_started_for_an_older_press_takes_nothing(tmp_path):
    p = make(tmp_path)
    file = study_lock.acquire(p)
    token = study_lock._HELD.pop(file)                               # as the app that was closed right after it
    manager.tell(p, {"token": token, "ask": {"action": "next"}, "ended": False})
    before = study_lock._read(file)
    assert loop.manage(p, "an older token", {}) == 2 and study_lock._read(file) == before and not os.path.exists(tmp_path / "next")
    study_lock.take_over(p, token)
    with pytest.raises(study_lock.StudyBusy):                        # one manager has it: no second
        study_lock.take_over(p, token)
    study_lock.release(file)


def test_10_a_round_that_ended_well_is_not_written_over(tmp_path, monkeypatch):
    os.makedirs(jobs.folder(), exist_ok=True)
    e = {"id": "job", "study": "s", "pid": os.getpid(), "host": study_lock.host(), "began": 1}
    monkeypatch.setitem(loop._ENTRY, "k", e)
    write = jobs.write

    def slow(x):
        if threading.current_thread().name == "sweep-stop":
            time.sleep(.3)
        write(x)
    monkeypatch.setattr(jobs, "write", slow)
    other = threading.Thread(target=loop._list, args=("k", None), name="sweep-stop")
    other.start()
    time.sleep(.05)
    loop._list_ended("k", ended_at=time.time(), how="converged")
    other.join()
    assert jobs.read("job")["how"] == "converged" and [x.get("how") for x in jobs.entries()] == ["converged"]


def test_11_a_press_is_not_lost_to_a_look_that_comes_between(tmp_path, monkeypatch):
    p = make(tmp_path)
    manager.tell(p, {"token": "old", "ended": True})
    read = manager.read_state

    def and_meanwhile_one_is_started(path):
        got = read(path)
        study_lock.acquire(p)
        manager.tell(p, {"token": "new", "ask": {"action": "next"}, "ended": False})
        return got
    monkeypatch.setattr(manager, "read_state", and_meanwhile_one_is_started)
    assert manager.ended(p) is None and read(p)["token"] == "new"     # the new one's: left where it is
    study_lock.release(study_lock.lock_file(p))


def test_11_nothing_takes_the_state_while_a_manager_is_started(tmp_path, monkeypatch):
    free = []

    def start(path, ask):
        t = threading.Thread(target=lambda: free.append(loop._HEAR.acquire(blocking=False)))
        t.start()
        t.join()
        return True
    monkeypatch.setattr(manager, "start", start)
    assert loop._start_manager(S.load(make(tmp_path)), {}) and free == [False]
