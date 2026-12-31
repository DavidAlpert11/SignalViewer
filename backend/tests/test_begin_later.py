"""FIN-1 C2: a study that begins at a time, or when another one ends (svcore/launch/begin.py) - by real managers."""
import json
import os
import shutil
import subprocess
import sys
import threading
import time

import pytest
from test_night import make, until
from test_rounds_manager import client, gone, listed, look, nothing_left, of_manager, over, press, ran, set_name  # noqa: F401 (the fixture: no manager outlives a test)

from svcore import loop, study_lock
from svcore import study as S
from svcore.launch import basics, begin, jobs, outside, told


def two(tmp_path, **kw):
    """aim runs; drag is quick."""
    for d in "ab":
        (tmp_path / d).mkdir()
    return set_name(make(tmp_path / "a", workers=1, **kw), "aim"), set_name(make(tmp_path / "b", "1:1:3"), "drag")


def line(p):
    return next((e for e in [*listed()["running"], *listed()["ended"]] if e["study"] == os.path.abspath(p)), None)


def waiting(p):
    return until(lambda: (lambda e: e if e and e.get("state") == "begins" else None)(line(p)))


def test_it_waits_for_its_time_holds_no_core_and_begins(tmp_path):
    p = set_name(make(tmp_path, "1:1:3"), "aim")
    at = time.time() + 6
    ran(p, "run", begin={"at": at}, max_rounds=1)
    e = waiting(p)
    assert e["begin"]["at"] == pytest.approx(at) and not e.get("running") and not e["left"] and jobs.view()["used"] == 0
    pr = look(p)
    assert pr["running"] and pr["starting"] and pr["begin"]["at"] == pytest.approx(at) and pr["now"] is None and press(p).status_code == 409
    assert not S.load(p).history and study_lock.manager(p)              # the study is held: nobody else runs it
    assert jobs._shares(jobs._live() + [{"id": "x", "left": 9, "began": 1}]).get("x") == jobs.settings()["cores"]       # all the cores are the other's
    done = over(p)
    assert done["points"][0]["runs"] == 3 and done["begin"] is None
    x, = until(told.history)
    assert x["began"] >= at - 0.01 and x["runs"] == 3                    # (the wait is not a part of how long it took)


def test_it_begins_when_the_other_study_ends_and_says_how_that_ended(tmp_path):
    aim, drag = two(tmp_path, all=60)
    ran(aim)
    of_manager(aim)
    until(lambda: (line(aim) or {}).get("running"))
    ran(drag, begin={"after": line(aim)["id"], "at": None})
    e = waiting(drag)
    assert (e["begin"]["name"], e["shared"], line(aim)["shared"]) == ("aim", False, False)
    time.sleep(1.5)
    assert not S.load(drag).history
    ran(aim, "stop_now")
    over(aim)
    assert over(drag)["points"][0]["runs"] == 3
    assert line(drag)["after"] == {"name": "aim", "how": "stopped"} and line(drag)["how"] == "done"


def test_one_that_was_dismissed_has_ended_too(tmp_path):
    aim, drag = two(tmp_path, all=60)
    ran(aim)
    pid = of_manager(aim)
    ran(drag, begin={"after": until(lambda: line(aim))["id"]})
    waiting(drag)
    study_lock.ask_stop(aim, now=True)
    gone(pid)
    client.post("/api/sweeps/running/seen", json={"ids": [jobs.id_of(aim)]})
    assert over(drag)["points"][0]["runs"] == 3 and line(drag)["after"]["how"] == "stopped"


def test_start_now_and_cancel(tmp_path, capsys):
    aim, drag = two(tmp_path)
    for p in (aim, drag):
        ran(p, begin={"at": time.time() + 3600})
        waiting(p)
    from signalviewer import study as cli
    assert cli.main(["running"]) == 0 and "waits until" in capsys.readouterr().out
    pid = of_manager(drag)
    ran(drag, "stop")                                                    # taken back at once: nothing ran, nothing is kept or told
    gone(pid)
    assert line(drag) is None and over(drag)["error"] == "" and not S.load(drag).history and told.history() == []
    assert not study_lock.leftovers(str(tmp_path / "b"))
    ran(aim, "go_on")                                                    # *Start now*
    assert over(aim)["points"][0]["runs"] == 6
    ran(drag, begin={"at": time.time() + 3600})
    waiting(drag)
    assert cli.main(["running", "drag", "--go-on"]) == 0
    assert over(drag)["points"][0]["runs"] == 3


def test_what_is_refused_in_words(tmp_path, monkeypatch):
    p = make(tmp_path)

    def said(b):
        r = press(p, begin=b)
        assert r.status_code == 409 and not listed()["running"]
        return json.dumps(r.json()["detail"])
    assert "has passed" in said({"at": time.time() - 5})
    assert "does not run any more" in said({"after": "nothing"})
    assert "a year ahead" in said({"at": 1e18})
    assert "one of the two" in said({}) and "not a time" in said({"at": "20:00"})
    # a waits for b, b for c: c may not wait for a
    me = {"pid": os.getpid(), "host": study_lock.host(), "began": 1}
    c = str(tmp_path / "c")
    jobs.write({**me, "id": "a", "study": "a", "begin": {"after": "b"}})
    jobs.write({**me, "id": "b", "study": "b", "begin": {"after": jobs.id_of(c)}})
    with pytest.raises(ValueError, match="wait for each other"):
        begin.asked(c, {"after": "a"})
    assert begin.asked(str(tmp_path / "d"), {"after": "a"})["after"] == "a"


def test_a_computer_that_slept_through_the_time_begins_as_it_wakes(monkeypatch):
    b = {"at": 1000.0, "asked": 0.0}
    monkeypatch.setattr(outside, "now", lambda: 999.0)
    assert begin.come(b) is None
    monkeypatch.setattr(outside, "now", lambda: 50000.0)
    assert begin.come(b) == {}


def test_the_same_study_started_again_is_not_the_one_waited_for(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    e = {"id": "a", "study": "a", "pid": os.getpid(), "host": study_lock.host(), "began": 1}
    jobs.write(e)
    b = begin.asked("x", {"after": "a"})
    assert begin.come(b) is None
    told.keep({**e, "ended_at": time.time() + 1, "how": "converged"})
    assert begin.come({**b, "pid": -1}) == {"how": "converged"}


def test_the_study_was_deleted_while_it_waited(tmp_path):
    p = make(tmp_path, "1:1:3")
    ran(p, begin={"at": time.time() + 3})
    pid = of_manager(p)
    waiting(p)
    os.rename(p, p + ".gone")
    gone(pid)
    assert line(p)["how"] == "error" and line(p)["error"]
    assert loop.manager.alive(p) is False


# ------------------------------------------------------------------ the review of 2026-12-29

def moved(tmp_path, **kw):
    """A study that waits, and whose folder is moved: (its old place, its new one, its manager)."""
    d = tmp_path / "d"
    d.mkdir()
    p = make(d, "1:1:3")
    ran(p, begin={"at": time.time() + 3600})
    waiting(p)
    pid = of_manager(p)
    shutil.move(str(d), str(tmp_path / "moved"))
    return p, str(tmp_path / "moved" / "night.svstudy.json"), pid


@pytest.mark.skipif(os.name != "nt", reason="only Windows holds a folder that a process writes in")
def test_windows_does_not_let_the_folder_of_one_that_waits_be_moved(tmp_path):
    """Nothing is lost by it: the study is where it was, waits, and is taken back as any other."""
    d = tmp_path / "d"
    d.mkdir()
    p = make(d, "1:1:3")
    ran(p, begin={"at": time.time() + 3600})
    waiting(p)
    with pytest.raises(PermissionError):
        os.rename(d, tmp_path / "moved")
    assert press(p, "stop_now").status_code == 200
    over(p)
    assert line(p) is None


@pytest.mark.skipif(os.name == "nt", reason="Windows does not let it be moved: the test above")
@pytest.mark.parametrize("by", ["page", "list", "cli"])
def test_one_whose_folder_was_moved_can_be_taken_back(tmp_path, by):
    p, q, pid = moved(tmp_path)
    if by == "page":
        assert press(p, "stop_now").status_code == 200
    elif by == "list":
        assert client.post("/api/sweeps/running/set", json={"id": jobs.id_of(p), "what": {"begin": "never"}}).status_code == 200
    else:
        from signalviewer import study as cli
        assert cli.main(["running", jobs.id_of(p), "--stop-now"]) == 0
    gone(pid)
    assert line(p) is None and not os.path.exists(os.path.dirname(p)) and told.history() == []       # (nor is the folder made again)
    assert "Nothing ran" in look(q)["error"] and press(q).status_code == 200                          # at its new place: said, and free
    assert over(q)["points"][0]["runs"] == 3


def test_start_now_from_the_list(tmp_path):
    p = make(tmp_path, "1:1:3")
    ran(p, begin={"at": time.time() + 3600})
    waiting(p)
    r = client.post("/api/sweeps/running/set", json={"id": jobs.id_of(p), "what": {"begin": "soon"}})
    assert r.status_code == 409
    jobs.change(jobs.id_of(p), {"begin": "now"})
    assert over(p)["points"][0]["runs"] == 3


def _wait_here(tmp_path, monkeypatch, begin_, until_=lambda key: None):
    """`_wait_to_begin` in this process: its answer. until_: called at each look."""
    p = make(tmp_path, "1:1:3")
    key = os.path.abspath(p)
    monkeypatch.setattr(loop, "_MANAGING", {key: {}})
    monkeypatch.setattr(loop, "_ENTRY", {key: loop.manager.entry(key, begin=begin_)})
    monkeypatch.setattr(loop, "_BEGINS", {key: None})
    monkeypatch.setattr(loop, "_hear_stop", lambda s, ended: None)
    monkeypatch.setattr(begin, "LOOK_S", 0.02)
    real = begin.come
    monkeypatch.setattr(begin, "come", lambda b: (until_(key), real(b))[1])
    with loop.runner(S.load(p)):
        return key, loop._wait_to_begin(key, begin_)


def test_a_wait_ends_when_its_lock_is_gone_or_another_ones(tmp_path, monkeypatch):
    monkeypatch.setattr(begin, "GONE_S", 0.2)
    far = {"at": time.time() + 3600}
    lock = study_lock.lock_file
    (tmp_path / "a").mkdir()
    key, how = _wait_here(tmp_path / "a", monkeypatch, far, lambda key: os.path.exists(lock(key)) and os.unlink(lock(key)))
    assert how == "gone"
    (tmp_path / "b").mkdir()
    key, how = _wait_here(tmp_path / "b", monkeypatch, far, lambda key: open(lock(key), "w").write('{"token": "x", "pid": 1}'))
    assert how == "gone"
    said = []
    monkeypatch.setattr(told, "_say", said.append)
    loop._never_began(key)
    assert (line(key)["how"], line(key)["gone"], said[0]["how"]) == ("not_begun", True, "not_begun")
    assert "was moved" in told.words(said[0], "en")[0]


def _away(monkeypatch, looks):
    """The study's lock cannot be read at its next `looks` looks, and then it can: a drive that comes back. {left}: how many are still to come."""
    left, lost = {"left": looks}, study_lock.lost

    def look(path):
        if left["left"] > 0:
            left["left"] -= 1
            return "gone"
        return lost(path)
    monkeypatch.setattr(study_lock, "lost", look)
    return left


def test_a_drive_that_is_away_for_a_moment_does_not_end_the_wait(tmp_path, monkeypatch):
    left = _away(monkeypatch, 25)
    assert _wait_here(tmp_path, monkeypatch, {"at": time.time() - 1})[1] == "go" and not left["left"]


@pytest.mark.parametrize("said", ["its time", "start now"])
def test_a_drive_that_goes_away_as_the_wait_ends_is_waited_for(tmp_path, monkeypatch, said):
    """Its time came, or *Start now* was pressed, and the drive was away at the last look: "gone" ended a night's study before it began."""
    def ends(key):
        _away(monkeypatch, 25)
        if said == "start now":
            loop._BEGINS[key] = "go_on"
    at = time.time() + (3600 if said == "start now" else -1)
    assert _wait_here(tmp_path, monkeypatch, {"at": at}, ends)[1] == "go"


@pytest.mark.parametrize("instead", ["folder", "empty"])
def test_a_lock_that_cannot_be_read_is_away_and_not_ours(tmp_path, monkeypatch, instead):
    """A network drive that is away answers with an error of its own (EIO, ESTALE), not "no such file": that read as "ours", and the study began with
    nothing there to read."""
    looks, lost = [], study_lock.lost

    def ends(key):
        file = study_lock.lock_file(key)
        os.rename(file, file + ".aside")
        os.mkdir(file) if instead == "folder" else open(file, "w").close()

        def look(path):
            looks.append(lost(path))
            if len(looks) == 25:
                os.rmdir(file) if instead == "folder" else os.unlink(file)
                os.rename(file + ".aside", file)
            return looks[-1]
        monkeypatch.setattr(study_lock, "lost", look)
    assert _wait_here(tmp_path, monkeypatch, {"at": time.time() - 1}, ends)[1] == "go" and looks[:25] == ["gone"] * 25


def test_a_drive_away_for_long_as_the_wait_ends_is_gone(tmp_path, monkeypatch):
    monkeypatch.setattr(begin, "GONE_S", 0.2)
    assert _wait_here(tmp_path, monkeypatch, {"at": time.time() - 1}, lambda key: _away(monkeypatch, 10 ** 6))[1] == "gone"


def test_a_cancel_is_heard_while_the_drive_is_away_as_the_wait_ends(tmp_path, monkeypatch):
    def ends(key):
        _away(monkeypatch, 10 ** 6)
        threading.Timer(0.1, lambda: loop._BEGINS.update({key: "now"})).start()
    assert _wait_here(tmp_path, monkeypatch, {"at": time.time() - 1}, ends)[1] == "back"


def test_a_drive_back_at_the_last_look_does_not_begin_the_study_before_its_time(tmp_path, monkeypatch):
    """Away for so long that it is given up, and there again at the last look: it waits on."""
    looks, lost = [], study_lock.lost
    monkeypatch.setattr(begin, "GONE_S", -1)                              # (given up at the first look that does not find it)
    monkeypatch.setattr(study_lock, "lost", lambda path: looks.append(1) or ("gone" if len(looks) == 1 else lost(path)))
    came = []
    monkeypatch.setattr(begin, "come", lambda b: came.append(1) or ({} if len(came) > 3 else None))
    assert _wait_here(tmp_path, monkeypatch, {"at": time.time() + 3600})[1] == "go" and len(came) == 4


def test_a_cancel_at_the_last_moment_is_a_cancel(tmp_path, monkeypatch):
    def cancel(key):
        study_lock.atomic_write(study_lock._stop_file(key), json.dumps({"token": study_lock._HELD[study_lock.lock_file(key)], "now": True}))
    assert _wait_here(tmp_path, monkeypatch, {"at": time.time() - 1}, cancel)[1] == "back"      # its time has come, and the stop was not heard yet


def test_a_sleep_of_before_it_began_is_not_said_of_its_rounds(tmp_path, monkeypatch):
    p = make(tmp_path, "1:1:3")
    key, s = os.path.abspath(p), S.load(p)

    def slept_while(began=None, waits=False):
        """The clock jumps from 100 to 9000 between two looks."""
        looks, t = iter([False, True]), iter([100.0, 9000.0])
        with monkeypatch.context() as m:
            m.setattr(outside, "wait", lambda ended, sec: next(looks))
            m.setattr(outside, "now", lambda: next(t))
            m.setattr(loop, "_ENTRY", {} if began is None else {key: {"id": "x", "began": began, "ended_at": 1}})
            m.setattr(loop, "_BEGINS", {key: None} if waits else {})
            m.setattr(loop, "_hear_asked", lambda *a: None)
            loop.SLEPT.pop(key, None)
            loop._hear_stop(s, threading.Event())
        return loop.SLEPT.pop(key, None)
    assert slept_while(began=9000.0) is None and slept_while(began=50.0, waits=True) is None
    assert slept_while(began=50.0) == slept_while() == {"from": 100.0, "to": 9000.0}


def test_one_that_was_killed_while_it_waited_did_not_begin(tmp_path, monkeypatch):
    said = []
    monkeypatch.setattr(told, "_say", said.append)
    p = make(tmp_path, "1:1:3")
    ran(p, begin={"at": time.time() + 3600})
    waiting(p)
    pid = of_manager(p)
    os.kill(pid, 9)
    gone(pid)
    e = until(lambda: (lambda x: x if x["ended_at"] else None)({"ended_at": None, **(line(p) or {})}))
    assert (e["how"], said[0]["how"], told.history()[0]["how"]) == ("not_begun", "not_begun", "not_begun")
    assert "did not begin" in told.words(said[0], "en")[0] and "Nothing ran" in look(p)["error"]


_HELD_WHEN_LISTED = """import os, sys, time
from signalviewer import study
from svcore.launch import jobs
real = jobs.write
def write(e):
    real(e)
    end = time.monotonic() + 60
    while e.get("begin") and not os.path.exists({go!r}) and time.monotonic() < end:
        time.sleep(0.02)
jobs.write = write
sys.exit(study.main(sys.argv[1:]))
"""


@pytest.mark.parametrize("then", ["killed", pytest.param("moved", marks=pytest.mark.skipif(os.name == "nt", reason="Windows does not let it be moved"))])
def test_what_it_leaves_says_that_it_waits_before_the_list_shows_it_waiting(tmp_path, monkeypatch, then):
    """Who sees it waiting may end it that moment: the manager is held right after its line says so."""
    script, go, d = tmp_path / "held.py", str(tmp_path / "go"), tmp_path / "d"
    script.write_text(_HELD_WHEN_LISTED.format(go=go), encoding="utf-8")
    d.mkdir()
    p = make(d, "1:1:3")
    monkeypatch.setattr(basics, "study_cli", lambda: [sys.executable, str(script)])
    monkeypatch.setattr(told, "_say", lambda said: None)
    ran(p, begin={"at": time.time() + 3600})
    waiting(p)
    pid = of_manager(p)
    if then == "killed":
        os.kill(pid, 9)
        gone(pid)
        assert line(p)["how"] == "not_begun"                             # (the list found it first: the study says the same)
    else:
        shutil.move(str(d), str(tmp_path / "moved"))
        assert client.post("/api/sweeps/running/set", json={"id": jobs.id_of(p), "what": {"begin": "never"}}).status_code == 200
        p = str(tmp_path / "moved" / "night.svstudy.json")
        open(go, "w").close()
    gone(pid)
    assert "Nothing ran" in look(p)["error"]


def test_closing_the_app_leaves_one_that_waits_alone(tmp_path):
    from app.routes import system
    aim, drag = two(tmp_path, all=60)
    ran(drag, begin={"at": time.time() + 3600})
    waiting(drag)
    of_manager(drag)
    r, = client.get("/api/sweeps/rounds-running").json()["rounds"]
    assert r["begin"]["at"] and r["background"] and not system.rounds_running()          # no question, and an idle server may end
    ran(aim)
    of_manager(aim)
    until(lambda: (line(aim) or {}).get("running"))
    assert system.rounds_running()
    client.post("/api/sweeps/rounds-stop?waiting=false")
    assert not system.rounds_running() and line(drag)["state"] == "begins"
    client.post("/api/sweeps/rounds-stop")                                               # an update: it cannot wait on
    assert line(drag) is None and not loop.rounds_running(waiting=True)


def test_pressed_again_while_it_waits_says_that_it_waits(tmp_path):
    p = make(tmp_path, "1:1:3")
    ran(p, begin={"at": time.time() + 3600})
    waiting(p)
    of_manager(p)
    assert "waits already until" in press(p).text and "running" not in press(p).json()["detail"].replace("study-running", "")
    backend = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    r = subprocess.run([sys.executable, "-m", "signalviewer.study", "loop", p, "--yes"], capture_output=True, text=True, cwd=backend)      # (another program)
    assert r.returncode and "waits already until" in r.stdout + r.stderr


def test_how_the_other_one_ended_is_waited_for_while_it_is_written(tmp_path, monkeypatch):
    e = {"id": "a", "study": "a", "pid": os.getpid(), "host": study_lock.host(), "began": 1}
    jobs.write(e)
    b = begin.asked("x", {"after": "a"})
    jobs.write({**e, "pid": 999999998, "began": 2})                                      # started again, before its history line is there
    monkeypatch.setattr(jobs, "alive", lambda x: x.get("pid") == os.getpid() and x.get("id") is None)
    assert begin.come(b) is None
    told.keep({**e, "pid": 999999998, "began": 3, "ended_at": time.time() + 2, "how": "error"})
    told.keep({**e, "ended_at": time.time() + 1, "how": "converged"})
    monkeypatch.setattr(jobs, "alive", lambda x: False)
    assert begin.come(b) == {"how": "converged"}
