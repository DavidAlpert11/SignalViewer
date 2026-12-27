"""The optimisation loop with your own program (owner, 2026-11-13): a copy of the demo whose launcher runs a
plain script of the user's - it reads one parameters file and writes one CSV row into a results folder - and
Signal Viewer manages the rounds: propose, run, wait for the results in the folder, read, rank, propose again."""
import json
import os
import sys
import textwrap

import pytest
from study_clock import no_waiting, time  # noqa: F401
from fastapi.testclient import TestClient

from app.main import app
from svcore import demo, loop
from svcore import study as S

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DEMO = os.path.join(ROOT, "examples", "smart_sweep_demo", "demo.svstudy.json")

MY_PROGRAM = textwrap.dedent('''
    # a user's own program: one run = one parameters file in, one CSV row out (where the study says)
    import csv, json, os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from sim import model                                   # stands for "your simulation"
    p = json.load(open(sys.argv[1], encoding="utf-8"))
    out = model(p["table"], p["Kp"], p["Ki"], p["Kd"], p.get("wind", 0), p.get("mass"), p.get("filter_hz"))
    row = {k: v for k, v in p.items() if k not in ("out", "sim", "sleep_ms", "noise", "seed", "table", "round", "run_id")}
    row.update(out); row["run_id"] = p["run_id"]
    os.makedirs(os.path.dirname(p["out"]), exist_ok=True)
    with open(p["out"], "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(row)); w.writeheader(); w.writerow(row)
''')


def _my_study(tmp_path):
    path = demo.copy_to(DEMO, str(tmp_path / "mine"))
    (tmp_path / "mine" / "my_program.py").write_text(MY_PROGRAM)
    d = json.load(open(path, encoding="utf-8"))
    d["launcher"]["submit"] = [sys.executable, "{{study_dir}}/my_program.py", "{{params_file}}"]   # the user's program, per run
    d["launcher"]["local_workers"] = 2
    d["demo"]["start_grid"] = 2
    d["next"]["batch"] = 4
    json.dump(d, open(path, "w", encoding="utf-8"), indent=1)
    return path


def test_copy_needs_an_empty_folder(tmp_path):
    (tmp_path / "x").mkdir()
    (tmp_path / "x" / "a.txt").write_text("1")
    with pytest.raises(Exception, match="not empty"):
        demo.copy_to(DEMO, str(tmp_path / "x"))


def test_the_loop_runs_your_own_program_until_it_stops(tmp_path):
    path = _my_study(tmp_path)
    code = loop.run_until(S.load(path), max_rounds=3)
    s = S.load(path)
    pts = loop.points(s)
    assert code in (0, 3) and [p["round"] for p in pts] == [1, 2, 3][:len(pts)] and len(pts) >= 2
    assert pts[-1]["best"] is not None and pts[-1]["runs"] > pts[0]["runs"]
    assert all(p.state == "done" for r in s.history for p in r.proposals)            # every result found in the folder
    assert os.path.isdir(tmp_path / "mine" / "results" / "A")                         # where the program wrote them
    prog = loop.progress(s)
    assert prog["state"] in ("stopped", "converged", "exhausted") and prog["best"] is not None
    assert prog["launcher"]["command"][1].endswith("my_program.py")


def test_a_program_that_writes_nothing_stops_the_loop_with_its_output(tmp_path):
    path = _my_study(tmp_path)
    (tmp_path / "mine" / "my_program.py").write_text("print('cannot find the licence server')\n")
    with pytest.raises(Exception) as e:
        loop.run_until(S.load(path), max_rounds=2)
    assert "No run of round 1 gave a result" in str(e.value) and "licence server" in str(e.value)


def test_the_loop_from_the_routes_in_the_background(tmp_path):
    path = _my_study(tmp_path)
    c = TestClient(app, base_url="http://127.0.0.1")
    r = c.post("/api/sweeps/loop", json={"study_path": path, "action": "next"})
    assert r.status_code == 200, r.text
    t0 = time.time()
    while True:
        p = c.get("/api/sweeps/loop/progress", params={"study_path": path}).json()
        if not p["running"] and len(p["points"]) == 1:
            break
        assert time.time() - t0 < 120
        time.sleep(0.3)
    assert p["round"] == 1 and p["runs"]["done"] == 8 * 12 and not p["error"]
    assert c.post("/api/sweeps/loop", json={"study_path": path, "action": "reset"}).json()["points"] == []


def test_a_study_without_a_command_says_what_to_do(tmp_path):
    path = _my_study(tmp_path)
    d = json.load(open(path, encoding="utf-8"))
    d["launcher"]["submit"] = []
    json.dump(d, open(path, "w", encoding="utf-8"))
    c = TestClient(app, base_url="http://127.0.0.1")
    r = c.post("/api/sweeps/loop", json={"study_path": path, "action": "run"})
    assert r.status_code == 409 and "launcher command" in r.json()["detail"]


def test_a_change_of_goal_starts_the_comparison_again():
    """The owner (2026-12-14): the goal changed between rounds - the rounds before the change do not count towards
    'converged' (their best measured something else); points written before goals were kept count as the same goal."""
    from svcore import loop
    v = {"Kp": 1}
    old = [{"round": k, "runs": 10 * k, "best": 1.0, "values": v, "goal": "T1: min energy | "} for k in (1, 2, 3)]
    assert loop.converged(old)
    new = old + [{"round": 4, "runs": 40, "best": 0.2, "values": v, "goal": "T1: min settling_time | "}]
    assert not loop.converged(new) and loop.same_goal(new) == new[3:]
    legacy = [{k: x for k, x in p.items() if k != "goal"} for p in old]
    assert loop.converged(legacy) and loop.same_goal(legacy) == legacy


def test_start_over_runs_round_1_again_and_keeps_the_old_rounds_aside(tmp_path):
    """The owner (2026-12-14: "to run anew I had to delete the whole folder"): Start over forgets the rounds and moves
    their folders (and the whole table made of them) into next/old_<date>/ - then round 1 is round 1 again."""
    from svcore import study_cases
    src = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "run_envelope")
    path = study_cases.make("one_at_a_time", src, str(tmp_path / "case"))["path"]
    loop.run_round(S.load(path))
    s = S.load(path)
    from svcore import launcher as L
    L.whole_table(s, s.tables[0].id)
    nxt = tmp_path / "case" / "next"
    assert (nxt / "round_1").is_dir() and (nxt / f"collected_{s.tables[0].id}.csv").is_file() and loop.points(s)
    c = TestClient(app, base_url="http://127.0.0.1")
    r = c.post("/api/sweeps/loop", json={"study_path": path, "action": "start_over"})
    assert r.status_code == 200, r.text
    old = r.json()["started_over"]["moved_to"]
    assert os.path.basename(old).startswith("old_") and os.path.isdir(os.path.join(old, "round_1"))
    assert os.path.isfile(os.path.join(old, f"collected_{s.tables[0].id}.csv"))
    s = S.load(path)
    assert s.history == [] and loop.points(s) == [] and not (nxt / "round_1").exists()
    out = loop.run_round(s)                                    # round 1 again, in a fresh round_1
    assert out["round"] == 1 and (nxt / "round_1" / "round_report.json").is_file()


def test_the_next_round_can_be_exactly_the_sets_given(tmp_path):
    """The owner (2026-12-14): a suggestion run as it is - the next round is the sets given (each in every scenario),
    not what the study's strategy would choose; a set without a value for a parameter says which."""
    from svcore import study_cases
    src = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "run_envelope")
    path = study_cases.make("one_at_a_time", src, str(tmp_path / "case"))["path"]
    loop.run_round(S.load(path))
    sets = [{"Kp": 2, "Ki": 3.19, "Kd": 8}, {"Kp": 1, "Ki": 1.5, "Kd": 18}, {"Kp": 2, "Ki": 3.19, "Kd": 8}]
    p = loop.propose(S.load(path), manual={"sets": sets})
    s = S.load(path)
    r = s.history[-1]
    assert p["round"] == 2 and p["candidates"] == 2 and r.extra["strategy"] == "manual" and r.extra["sets"] == 2
    winds = {q.values["wind"] for q in r.proposals}
    assert len(r.proposals) == 2 * len(winds) and len(winds) > 1
    assert {(q.values["Kp"], q.values["Ki"], q.values["Kd"]) for q in r.proposals} == {(2, 3.19, 8), (1, 1.5, 18)}
    with pytest.raises(Exception, match="no value for Kd"):
        loop.propose(S.load(path), manual={"sets": [{"Kp": 2, "Ki": 3}]})


def test_the_start_grid_and_near_the_best_stay_inside_an_envelope_typed_as_text():
    """The owner's example (2026-12-14): the envelope typed in Columns (Kp "1, 2", Ki "1:0.01:5", Kd "1:1:15, 18") -
    the start grid went over 0..1 (it read only min / max / values); now it takes the typed values."""
    import numpy as np
    from svcore import next_sets
    s = S.load(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "run_envelope", "pid.svstudy.json"))
    s.start_plan().extra.pop("pick", None)
    names, grid, _ = loop.start_sets(s)
    assert names == ["Kp", "Ki", "Kd"] and len(grid)
    assert set(np.unique(grid[:, 0])) <= {1.0, 2.0}
    assert grid[:, 1].min() >= 1 and grid[:, 1].max() <= 5 and set(np.unique(grid[:, 2])) <= {*map(float, range(1, 16)), 18.0}
    sp = next_sets.Space(s, names, np.zeros((0, 3)))
    assert sp.snap(np.array([[1.4, 0.2, 17.0]])).tolist() == [[1.0, 1.0, 18.0]]


def test_suggested_runs_on_a_study_table_stay_inside_its_envelope(tmp_path):
    """SR9 (the owner, 2026-12-15): a study's table of sets spread over the envelope (no two on one line) - Suggested
    runs found nothing at the edge or near the best, and the gaps they found were off the envelope (Kp 1.53 where only
    1 and 2 are allowed). With the study beside it, every kind finds sets and each is on the allowed values."""
    from svcore import study_cases
    from svcore import launcher as L
    src = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "run_envelope")
    path = study_cases.make("one_at_a_time", src, str(tmp_path / "case"))["path"]
    d = json.load(open(path, encoding="utf-8"))
    d["start"]["pick"] = {"how": "spread", "n": 20}
    S.save(S.loads(json.dumps(d), path), path)
    loop.run_round(S.load(path))
    s = S.load(path)
    whole = L.whole_table(s, s.tables[0].id)
    c = TestClient(app, base_url="http://127.0.0.1")
    tid = c.post("/api/sweep/open", json={"path": whole}).json()["id"]
    roles = {"Kp": "param", "Ki": "param", "Kd": "param", "wind": "hold", "round": "ignore", "run_id": "ignore",
             **{k: "output" for k, v in s.tables[0].roles.items() if v == "output"}}
    q = {"roles": roles, "combine": "and", "holdValues": {}, "goal": {"column": "energy", "direction": "min"},
         "conditions": [{"column": "overshoot", "op": "<", "value": 5}], "derived": [], "outputAgg": {},
         "objectives": [], "exclude": []}
    ask = {"id": tid, "question": q, "kinds": ["edge", "best", "gaps"], "budget": 30}
    alone = c.post("/api/sweep/suggest", json=ask).json()
    assert alone["available"]["edge"] == 0 and alone["available"]["best"] == 0         # the table alone: no lines
    r = c.post("/api/sweep/suggest", json={**ask, "study_path": path})
    assert r.status_code == 200, r.text
    got = r.json()
    assert all(got["available"][k] > 0 for k in ("edge", "best", "gaps")), got["available"]
    for x in got["suggestions"]:
        ps = x["params"]
        assert ps["Kp"] in (1.0, 2.0) and 1 <= ps["Ki"] <= 5 and ps["Kd"] in [*range(1, 16), 18], ps
        assert abs(ps["Ki"] * 100 - round(ps["Ki"] * 100)) < 1e-6, ps
