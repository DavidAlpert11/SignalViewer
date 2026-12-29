"""FIN-1 C2: a study that begins at a time, or when another one ends (svcore/launch/begin.py) - by real managers."""
import json
import os
import time

import pytest
from test_night import make, until
from test_rounds_manager import client, gone, listed, look, nothing_left, of_manager, over, press, ran, set_name  # noqa: F401 (the fixture: no manager outlives a test)

from svcore import loop, study_lock
from svcore import study as S
from svcore.launch import begin, jobs, outside, told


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
