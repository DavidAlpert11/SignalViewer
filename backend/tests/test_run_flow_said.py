"""What the Run screen, Data and Results say of a round that was stopped, only written or is about to start (a signer's list, 2026-12-25)."""
import json
import os
import threading

import numpy as np

from svcore import launcher as L
from svcore import loop
from svcore import study as S
from svcore.sweep.evaluate import answer, prepare
from test_written_round import _study
from study_clock import no_waiting, time  # noqa: F401

Q = {"roles": {"a": "param", "y": "output"}, "goal": {"column": "y", "direction": "min"}, "conditions": []}


def _stopped_at_once(tmp_path):
    path = _study(tmp_path)
    (tmp_path / "p.py").write_text("import time\ntime.sleep(3)\n" + (tmp_path / "p.py").read_text())
    s = S.load(path)
    s.start.extra["pick"] = {"how": "first", "n": 8}
    S.save(s)
    th = threading.Thread(target=lambda: loop.run_round(S.load(path)))
    th.start()
    end = time.time() + 30
    while time.time() < end and not L.running(S.load(path)):
        time.sleep(.02)
    time.sleep(.6)
    loop.stop(S.load(path), now=True)
    th.join(60)
    return path


def test_a_run_that_never_started_is_not_one_that_was_stopped(tmp_path):
    path = _stopped_at_once(tmp_path)
    st = L.status(S.load(path), 1)
    why = [x["why"]["code"] for x in st["runs"]]
    assert set(why) == {"stopped", "not_started"} and why.count("stopped") <= 2 and why.count("not_started") >= 6, why


def test_runs_that_never_started_did_not_fail(tmp_path):
    """Run said "24 of 45 failed: the round was stopped before this run started", Results quoted it as the program's own words."""
    from svcore import whole
    from svcore.sweep.from_study import conclusion_of_study
    path = _stopped_at_once(tmp_path)
    assert whole.failures(S.load(path)) is None
    # (said as what became of them, with how many - never quoted as words of the program)
    why = [p for x in conclusion_of_study(S.load(path))["head"]["lines"] for p in x["parts"] if p["code"] == "h_why"]
    assert why and {x["code"].removesuffix("_1") for x in why[0]["args"]["items"]} <= {"r_not_started", "r_stopped"} and '"' not in why[0]["text"]


def test_a_combination_that_never_ran_is_no_error(tmp_path):
    path = _stopped_at_once(tmp_path)
    s = S.load(path)
    L.status(s, 1)
    s = S.load(path)
    import pandas as pd
    whole = L.whole_table(s, s.tables[0].id)
    whole = whole["path"] if isinstance(whole, dict) else whole
    p = prepare(pd.read_csv(whole), {**Q, "strict": True})
    d = answer(p, Q)["data"]
    assert d["#neverRan"].sum() == p.n_sets and not np.isfinite(d["#rank"]).any()


def test_between_the_press_and_the_round_nothing_is_said_of_the_round_before(tmp_path, monkeypatch):
    """9: *Run* pressed showed "Round 3 is running, 12 of 12" until the new round was written."""
    path = _study(tmp_path)
    loop.run_round(S.load(path))
    assert not loop.progress(S.load(path)).get("starting")
    monkeypatch.setattr(loop, "busy", lambda s: True)
    p = loop.progress(S.load(path))
    assert p["running"] and p["starting"] and p["now"] is None


def test_a_study_written_before_names_were_quoted_opens(tmp_path):
    """B5: "miss [m]" as the whole goal, and in a limit, in a file of before."""
    d = json.loads(open(_study(tmp_path), encoding="utf-8").read())
    d["tables"][0].update(roles={"miss [m]": "output"}, objective={"expr": "miss [m]", "sense": "min"}, constraints=["miss [m] < 5", "y > 2"])
    s = S.loads(json.dumps(d))
    assert s.tables[0].objective.expr == 'col("miss [m]")'
    assert s.tables[0].constraints[1] == "y > 2"
    assert loop.goal_words(loop.goal_of(s), s).startswith("min miss[m] |")


def test_the_card_of_the_best_run_names_the_round_of_the_very_combination_it_names(tmp_path):
    """11: three gave the same; the card named one of them (round 1's) and took the round of another (3)."""
    from fastapi.testclient import TestClient

    from app.main import app
    path = _study(tmp_path)
    s = S.load(path)
    s.start.extra["pick"] = {"how": "first", "n": 8}
    S.save(s)
    (tmp_path / "p.py").write_text((tmp_path / "p.py").read_text().replace("p['a'] * 2", "1 if p['a'] > 3 else 9"))
    loop.run_round(S.load(path))
    r = TestClient(app, base_url="http://127.0.0.1:8000").post("/api/sweeps/study/head", json={"study_path": path}).json()
    said = r["head"]["title"]["args"]["set"]
    assert said == "a %g" % r["best"]["a"], r
