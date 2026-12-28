"""One state for a run and one round that runs, from one function, on every screen (a second signer, 2026-12-25): a stopped run was "failed (143)" on Run,
"Failed 14" in Rounds so far and "did not come back" in Results; round 1's runs sent again showed "Round 3 is running, 2 of 2 done"."""
import threading

import pytest
from study_clock import no_waiting, time  # noqa: F401
from fastapi.testclient import TestClient
from test_results_kept import PROGRAM, _quiet, _study

from app.main import app
from svcore import launcher as L
from svcore import loop, run_pool, sweeps_common
from svcore import study as S

web = TestClient(app)
SLOW = PROGRAM.replace("time.sleep(.05)", 'time.sleep(4 if os.path.exists(os.path.join(p["study_dir"], "slow")) else .02)')


def _made(tmp):
    path = _study(tmp, "{{round_dir}}/results", "never")
    (tmp / "program.py").write_text(SLOW)
    return path


def _progress(path):
    return web.get("/api/sweeps/loop/progress", params={"study_path": path}).json()


def _until(what, sec=20):
    end = time.time() + sec
    while time.time() < end:
        got = what()
        if got:
            return got
        time.sleep(.05)
    raise AssertionError("it never came")


def test_the_round_whose_runs_are_sent_again_is_the_one_that_runs(tmp_path):
    path = _made(tmp_path)
    for _ in range(3):
        loop.run_round(S.load(path))                                          # 1, 2, 3 | 4 (fails), 5, 6 | 7, 8 (fails), 9
    s = S.load(path)
    assert [sum(p.state == "failed" for p in r.proposals) for r in s.history] == [0, 1, 1]
    (tmp_path / "mended").write_text("")
    (tmp_path / "slow").write_text("")
    loop.send(S.load(path), lambda: L.rerun_failed(S.load(path), 2))
    p = _until(lambda: (x := _progress(path))["running"] and x["now"] and x)
    assert (p["round"], p["now"]["round"], p["now"]["done"], p["now"]["sent"]) == (2, 2, 2, 3), p["now"]
    t = loop.round_table(S.load(path), view="sent")
    assert t["round"] == 2 and t["live"] and t["total"] == 3
    with pytest.raises(L.LauncherError):                                      # and nothing is moved from under it
        loop.start_over(S.load(path))
    _quiet(path)
    assert not _progress(path)["running"] and _progress(path)["round"] == 3
    assert all(q.state == "done" for q in S.load(path).history[1].proposals)


def test_a_stopped_run_is_no_failure_anywhere(tmp_path):
    path = _made(tmp_path)
    loop.run_round(S.load(path))
    (tmp_path / "slow").write_text("")
    th = threading.Thread(target=lambda: loop.run_round(S.load(path)))
    th.start()
    _until(lambda: L.running(S.load(path), 2) and any(x["live"] == "running" for x in L.status(S.load(path), 2, collect=False, save=False)["runs"]))
    loop.stop(S.load(path), now=True)
    th.join(30)
    _quiet(path)
    s = S.load(path)
    st = L.status(s, 2)
    assert sorted(x["live"] for x in st["runs"]) == ["not_started", "stopped", "stopped"] and {x["why"]["code"] for x in st["runs"]} == {"stopped", "not_started"}
    assert (st["counts"]["failed"], st["counts"]["missing"]) == (0, 3) and st["report"]["failed"] == [] and st["report"]["missing"] == 3
    on = sweeps_common.rank(S.load(path))["computed_on"]
    two = next(x for x in on["per_round"] if x["round"] == 2)
    assert (two["failed"], two["not_run"], two["back"]) == (0, 3, 0) and on["failed"] == 0
    p = _progress(path)
    assert p["runs"]["failed"] == 0 and p["runs"]["running"] == 0 and p["interrupted"]["left"] == 3 and p["interrupted"]["failed"] == 0 and not p["failed_round"]
    pool = run_pool.summary(S.load(path), 0, None)
    assert pool["runs"] - pool["not_run_runs"] == 3, pool                      # Columns: what came back, not what was sent
    loop.run_round(S.load(path))                                               # *Go on with the missing* sends them, and only them
    s = S.load(path)
    assert len(s.history) == 2 and sum(q.state == "done" for q in s.history[1].proposals) == 2 and sum(q.state == "failed" for q in s.history[1].proposals) == 1


@pytest.mark.parametrize("seed", range(12))
def test_equals_have_one_order_on_every_screen(tmp_path, seed):
    """15: a tied best - Run starred Ki 1.436, Results Ki 1.44; the report's two tables ordered the same tie differently."""
    import random

    from test_counted import study

    from svcore.sweep.evaluate import answer, prepare
    from svcore.sweep.from_study import question_of_table
    g = random.Random(seed)
    az = g.sample(range(0, 200, 20), 8)
    s = study(tmp_path, [(k, az[(k * 3 + j) % 8], w, float(g.randint(1, 3)), "done") for k in range(1, 13) for j in range(2) for w in (0, 5)])
    table, q = question_of_table(s)
    d = answer(prepare(table, q), q)["data"]
    results = [int(a) for r, a in sorted(zip(d["#rank"], d["az"])) if r == r]
    assert [x["values"]["az"] for x in sweeps_common.rank(s)["rows"] if x["rank"]] == results
