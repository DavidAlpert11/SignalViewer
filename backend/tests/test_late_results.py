"""A result that lands after the program has exited (a child of it writes it): read by itself, and no screen says of the round what is no longer so (a fourth
signer, 2026-12-25: "back 14" beside "no result file for any of 14"; 10 on one screen and 8 on another until *Read the results again*)."""
import json
import os
import subprocess
import sys
import threading

import pytest
from study_clock import no_waiting, real, time  # noqa: F401
from fastapi.testclient import TestClient
from test_buttons_send import _quiet, _study

from app.main import app
from svcore import launcher as L
from svcore import loop, sweeps_common, whole
from svcore import study as S

web = TestClient(app)


NEVER, ALWAYS = 0, 1e9               # how long is waited, or looked: the test says when, no clock does


def _late(tmp, **k):
    """The study of test_buttons_send whose program ends at once; its results are written by a child of it when the test says so (_land) - no sleep races the app."""
    path = _study(tmp, "1, 2, 3", **k)
    p = tmp / "p.py"
    (tmp / "real.py").write_text(p.read_text())
    (tmp / "child.py").write_text("import os, runpy, sys, time\nend = time.time() + 600\nwhile not os.path.exists('land') and time.time() < end:\n    time.sleep(.02)\n"
                                  "sys.argv = sys.argv[1:]\nrunpy.run_path(sys.argv[0], run_name='__main__')\n")
    p.write_text("import subprocess, sys\nsubprocess.Popen([sys.executable, 'child.py', 'real.py', *sys.argv[1:]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,"
                 " stdin=subprocess.DEVNULL, start_new_session=True)\n")
    return path


def _until(what, seconds=240):
    """Waits for the end state itself; the seconds are only a way out of a hang."""
    end = time.time() + seconds
    while not what():
        assert time.time() < end, "it never came"
        time.sleep(.05)


def _land(tmp, n=6):
    """The late results are written now, all of them."""
    (tmp / "land").write_text("")
    _until(lambda: len(list(tmp.glob("next/round_1/results/*.csv"))) == n)
    time.sleep(.1)                                                                  # (the last one is closed)


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    monkeypatch.setattr(L, "ARRIVE_S", NEVER)
    monkeypatch.setattr(L, "LOOK_S", ALWAYS)
    monkeypatch.setattr(loop, "LOOK_AGAIN_S", 0)


def _said(path):
    """What each screen's answer says of the round: (the round's list, Results, the progress, the notice of the failed)."""
    p = web.get("/api/sweeps/loop/progress", params={"study_path": path}).json()
    s = S.load(path)
    st = web.get("/api/sweeps/launcher/status", params={"study_path": path, "round": s.history[-1].round, "collect": False}).json()
    try:
        on = sweeps_common.computed_on(sweeps_common.load_tables(s))["computed_on"]["back"]
    except sweeps_common.StudyError:
        on = 0
    f = p.get("failed_round")
    return st["counts"]["done"], on, sum(x.state == "done" for r in s.history for x in r.proposals), f["n"] if f else 0, p["error"]


def test_a_result_a_moment_late_is_waited_for(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "ARRIVE_S", ALWAYS)
    path, there = _late(tmp_path), []

    def land():
        _until(lambda: len(L._read_record(str(tmp_path / "next" / "round_1")).get("exit_codes") or {}) == 6)       # every program has exited
        there.extend(tmp_path.glob("next/round_1/results/*.csv"))
        (tmp_path / "land").write_text("")
    t = threading.Thread(target=land)
    t.start()
    r = loop.run_round(S.load(path))
    t.join()
    assert not there and r["status"]["counts"]["done"] == 6 and _said(path) == (6, 6, 6, 0, "")


def test_a_result_later_than_that_is_read_by_itself(tmp_path, monkeypatch):
    path = _late(tmp_path)
    web.post("/api/sweeps/loop", json={"study_path": path, "action": "next"})
    _quiet(path)
    p = web.get("/api/sweeps/loop/progress", params={"study_path": path}).json()
    # nothing yet, and it looks again: said so, and nothing of "gave no result" anywhere
    assert p["arriving"] and p["error"] == "" and p["state"] != "error" and p["failed_round"] is None and p["looking"]["back"] == 0 and p["looking"]["sent"] == 6
    monkeypatch.setattr(L, "LOOK_S", NEVER)                                             # (looked for long enough: now it is said)
    p = web.get("/api/sweeps/loop/progress", params={"study_path": path}).json()
    assert p["looking"] is None and not p["arriving"] and "No run of round 1 gave a result" in p["error"] and p["failed_round"]["n"] == 6
    monkeypatch.setattr(L, "LOOK_S", ALWAYS)
    _land(tmp_path)
    assert _said(path) == (6, 6, 6, 0, ""), _said(path)
    p = web.get("/api/sweeps/loop/progress", params={"study_path": path}).json()
    assert not p["arriving"] and [x["round"] for x in p["points"]] == [1] and p["best"]


def test_a_program_that_writes_nothing_is_not_waited_for_long(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "ARRIVE_S", .5)
    path = _study(tmp_path, "1, 2")
    (tmp_path / "p.py").write_text("print('done')\n")
    with pytest.raises(L.LauncherError):
        loop.run_round(S.load(path))
    assert whole.failures(S.load(path))["n"] == 4


def test_a_round_read_late_has_its_best(tmp_path):
    """"best –" in *Rounds so far*, for a round whose results were read later."""
    path = _late(tmp_path)
    with pytest.raises(L.LauncherError):
        loop.run_round(S.load(path))
    _land(tmp_path)
    web.post("/api/sweeps/launcher/merge", json={"study_path": path, "round": 1})
    assert json.loads(open(loop.progress_path(S.load(path))).read())[0]["best"] is not None


def test_while_some_are_looked_for_no_screen_says_they_did_not_come_back(tmp_path, monkeypatch):
    path = _study(tmp_path, "1, 2, 3")
    p = tmp_path / "p.py"
    p.write_text(p.read_text().replace('if feed >= 5', 'if feed == 3: sys.exit(0)\nif feed >= 5'))                # (feed 3: a good end, and no file)
    loop.run_round(S.load(path))
    now = web.get("/api/sweeps/loop/progress", params={"study_path": path}).json()
    codes = {w["code"] for w in sweeps_common.computed_on(sweeps_common.load_tables(S.load(path)))["warnings"]}
    assert (now["looking"]["back"], now["looking"]["sent"]) == (4, 6) and "so_far" in codes and "runs_missing" not in codes
    sent = web.post("/api/sweeps/round", json={"study_path": path, "view": "sent", "round": 1}).json()
    assert sent["live"] and sent["again"] == 0
    monkeypatch.setattr(L, "LOOK_S", NEVER)
    codes = {w["code"] for w in sweeps_common.computed_on(sweeps_common.load_tables(S.load(path)))["warnings"]}
    assert "runs_missing" in codes and "so_far" not in codes


@real
def test_the_app_closed_while_it_waited_for_the_last_results(tmp_path):
    """Every program had ended, and the app was closed (or crashed) in the seconds it waits for what they wrote: the round had no end, nobody
    ended it afterwards, and its results stood on the disk and in no table (the random walk, 1.63: 3 of 26 under load)."""
    path = _late(tmp_path)
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p = subprocess.Popen([sys.executable, "-c", f"import sys; sys.path.insert(0, {here!r}); from svcore import launcher as L, loop, study as S; L.ARRIVE_S = 1e9; loop.run_round(S.load({path!r}))"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _until(lambda: L._read_record(str(tmp_path / "next" / "round_1")).get("finished") or p.poll() is not None)
    assert p.poll() is None
    p.kill()
    p.wait()
    assert not L._read_record(str(tmp_path / "next" / "round_1")).get("ended")
    web.get("/api/sweeps/loop/progress", params={"study_path": path})                  # opened again: nothing is there yet
    _land(tmp_path)
    assert _said(path) == (6, 6, 6, 0, ""), _said(path)


def test_a_page_that_asks_while_the_results_are_being_read_goes_on_asking(tmp_path, monkeypatch):
    """The round was no longer "still looked at" before the study had what landed: an answer made in that moment said neither the results nor that
    more was coming, and the page stopped asking - six results on the disk and none on the screen."""
    path = _late(tmp_path)

    def asked():
        return web.get("/api/sweeps/loop/progress", params={"study_path": path}).json()
    with pytest.raises(L.LauncherError):                           # nothing is there yet
        loop.run_round(S.load(path))
    assert asked()["arriving"]
    _land(tmp_path)
    save, meanwhile = S.save, []

    def slow(*a, **k):
        if not meanwhile:                                       # the page's other request, made while the study is being written
            meanwhile.append(None)
            t = threading.Thread(target=lambda: meanwhile.append(asked()))
            t.start()
            t.join(60)
        return save(*a, **k)
    monkeypatch.setattr(S, "save", slow)
    asked()
    said = meanwhile[-1]
    assert said["arriving"] or said["last"]["back"] == 6, (said["arriving"], said["last"])


def test_a_page_that_asks_before_the_rounds_point_is_there_goes_on_asking(tmp_path, monkeypatch):
    """The study had what landed, and the round's point (its best) was still being made: an answer made in that moment said that all was back, no round and
    no more to come. The page asked no more, and Results never opened (seen on GitHub, 2026-12-31)."""
    path = _late(tmp_path)

    def asked():
        return web.get("/api/sweeps/loop/progress", params={"study_path": path}).json()
    with pytest.raises(L.LauncherError):                           # nothing is there yet
        loop.run_round(S.load(path))
    _land(tmp_path)
    add, meanwhile = loop.append_point, []

    def slow(*a, **k):
        t = threading.Thread(target=lambda: meanwhile.append(asked()))
        t.start()
        t.join(60)
        return add(*a, **k)
    monkeypatch.setattr(loop, "append_point", slow)
    asked()
    after = asked()
    assert not after["arriving"] and [x["round"] for x in after["points"]] == [1] and after["last"]["back"] == 6
    now = meanwhile[0]
    assert now["points"] or now["arriving"], {k: now[k] for k in ("points", "arriving", "last", "looking")}
