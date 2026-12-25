"""A result that lands after the program has exited (a child of it writes it): read by itself, and no screen says of the round what is no longer so (a fourth
signer, 2026-12-25: "back 14" beside "no result file for any of 14"; 10 on one screen and 8 on another until *Read the results again*)."""
import json
import time

import pytest
from fastapi.testclient import TestClient
from test_buttons_send import _quiet, _study

from app.main import app
from svcore import launcher as L
from svcore import loop, sweeps_common, whole
from svcore import study as S

web = TestClient(app)


def _late(tmp, seconds, **k):
    """The study of test_buttons_send whose program ends at once, its result written by a child `seconds` later."""
    path = _study(tmp, "1, 2, 3", **k)
    p = tmp / "p.py"
    (tmp / "real.py").write_text(p.read_text())
    p.write_text("import subprocess, sys\nsubprocess.Popen([sys.executable, '-c', 'import time, runpy, sys; time.sleep(%s); sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name=\"__main__\")', 'real.py', *sys.argv[1:]],"
                 " stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, start_new_session=True)\n" % seconds)
    return path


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


def test_a_result_a_moment_late_is_waited_for(tmp_path):
    path = _late(tmp_path, 1.5)
    r = loop.run_round(S.load(path))
    assert r["status"]["counts"]["done"] == 6 and _said(path) == (6, 6, 6, 0, "")


def test_a_result_later_than_that_is_read_by_itself(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "ARRIVE_S", .5)
    monkeypatch.setattr(loop, "LOOK_AGAIN_S", .2)
    path = _late(tmp_path, 3)
    web.post("/api/sweeps/loop", json={"study_path": path, "action": "next"})
    _quiet(path)
    p = web.get("/api/sweeps/loop/progress", params={"study_path": path}).json()
    # nothing yet, and it looks again: said so, and nothing of "gave no result" anywhere
    assert p["arriving"] and p["error"] == "" and p["state"] != "error" and p["failed_round"] is None and p["looking"]["back"] == 0 and p["looking"]["sent"] == 6
    monkeypatch.setattr(L, "LOOK_S", .1)                                             # (looked for long enough: now it is said)
    p = web.get("/api/sweeps/loop/progress", params={"study_path": path}).json()
    assert p["looking"] is None and not p["arriving"] and "No run of round 1 gave a result" in p["error"] and p["failed_round"]["n"] == 6
    monkeypatch.setattr(L, "LOOK_S", 60)
    end = time.time() + 15
    while time.time() < end and _said(path)[0] < 6:
        time.sleep(.3)
    time.sleep(.3)
    assert _said(path) == (6, 6, 6, 0, ""), _said(path)
    p = web.get("/api/sweeps/loop/progress", params={"study_path": path}).json()
    assert not p["arriving"] and [x["round"] for x in p["points"]] == [1] and p["best"]


def test_a_program_that_writes_nothing_is_not_waited_for_long(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "ARRIVE_S", 1)
    path = _study(tmp_path, "1, 2")
    (tmp_path / "p.py").write_text("print('done')\n")
    t0 = time.time()
    with pytest.raises(L.LauncherError):
        loop.run_round(S.load(path))
    assert time.time() - t0 < 8 and whole.failures(S.load(path))["n"] == 4


def test_a_round_read_late_has_its_best(tmp_path, monkeypatch):
    """"best –" in *Rounds so far*, for a round whose results were read later."""
    monkeypatch.setattr(L, "ARRIVE_S", .1)
    path = _late(tmp_path, 2)
    with pytest.raises(L.LauncherError):
        loop.run_round(S.load(path))
    time.sleep(3)
    web.post("/api/sweeps/launcher/merge", json={"study_path": path, "round": 1})
    assert json.loads(open(loop.progress_path(S.load(path))).read())[0]["best"] is not None


def test_while_some_are_looked_for_no_screen_says_they_did_not_come_back(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "ARRIVE_S", .1)
    path = _study(tmp_path, "1, 2, 3")
    p = tmp_path / "p.py"
    p.write_text(p.read_text().replace('if feed >= 5', 'if feed == 3: sys.exit(0)\nif feed >= 5'))                # (feed 3: a good end, and no file)
    loop.run_round(S.load(path))
    now = web.get("/api/sweeps/loop/progress", params={"study_path": path}).json()
    codes = {w["code"] for w in sweeps_common.computed_on(sweeps_common.load_tables(S.load(path)))["warnings"]}
    assert (now["looking"]["back"], now["looking"]["sent"]) == (4, 6) and "so_far" in codes and "runs_missing" not in codes
    sent = web.post("/api/sweeps/round", json={"study_path": path, "view": "sent", "round": 1}).json()
    assert sent["live"] and sent["again"] == 0
    monkeypatch.setattr(L, "LOOK_S", .1)
    codes = {w["code"] for w in sweeps_common.computed_on(sweeps_common.load_tables(S.load(path)))["warnings"]}
    assert "runs_missing" in codes and "so_far" not in codes
