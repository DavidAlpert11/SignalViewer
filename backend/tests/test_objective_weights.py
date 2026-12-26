"""SM-E17 (owner, 2026-12-22: "the goal, weights included ... in the end the proposal of the next run is based on it"):
two outputs with weights are one number per run - for the ranking, the next round and Results alike."""
import numpy as np
import pandas as pd
import pytest

from svcore import loop, objective, sweep, sweeps_common
from svcore import study as S
from test_launcher_by_number import _case

COLS = ("miss_m", "flight_s")


def _weights(s, wm, wf, **scale):
    ts = [{"column": "miss_m", "direction": "min", "weight": wm, **scale}, {"column": "flight_s", "direction": "max", "weight": wf, **scale}]
    e = objective.expression(ts)
    s.tables[0].objective = S.Objective(expr=e, sense="min", extra={"terms": ts, "made": e})
    s.tables[0].constraints = []
    s.launcher.results.extra["clean"] = "always"
    S.save(s)
    return S.load(s.path)


@pytest.fixture
def s(tmp_path):
    return _case(tmp_path, "bin_xml")


def test_the_weights_choose_the_best_and_the_next_round(s):
    s = _weights(s, 1, 0)
    loop.run_round(s)
    s = S.load(s.path)
    kept = objective.terms(s.tables[0].objective)
    assert len(kept) == 2 and all(objective.scale_of(t) for t in kept)            # measured after round 1, and kept
    best = {}
    for w in ((1, 0), (0, 1)):
        s2 = _weights(s, *w)
        best[w] = sweeps_common.rank(s2)["rows"][0]
    df = sweeps_common.load_tables(s)[0].df
    worst = df.groupby(sweeps_common.load_tables(s)[0].shared)
    assert best[1, 0]["values"] == dict(zip(best[1, 0]["values"], np.atleast_1d(worst["miss_m"].max().idxmin())))
    assert best[0, 1]["values"] == dict(zip(best[0, 1]["values"], np.atleast_1d(worst["flight_s"].min().idxmax())))
    assert best[1, 0]["values"] != best[0, 1]["values"]
    from svcore import next_sets
    sets = {w: [c["values"] for c in next_sets.next_runs(_weights(s, *w))["candidates"]] for w in ((1, 0), (0, 1))}
    assert sets[1, 0] != sets[0, 1]


def test_the_scale_stays_so_the_score_does_not_move(s):
    loop.run_round(_weights(s, 2, 1))
    a = S.load(s.path)
    was = objective.terms(a.tables[0].objective)
    loop.run_round(a)
    b = S.load(s.path)
    assert objective.terms(b.tables[0].objective) == was
    pts = loop.points(b)
    assert len(pts) == 2 and pts[0]["goal"] == pts[1]["goal"] and len(loop.same_goal(pts)) == 2


def test_results_rank_as_the_loop_does(s):
    loop.run_round(_weights(s, 1, 2))
    s = S.load(s.path)
    td = sweeps_common.load_tables(s)[0]
    ts = objective.terms(s.tables[0].objective)
    roles = {c: {"shared": "param", "scenario": "hold", "output": "output"}.get(r, "ignore") for c, r in td.roles.items()}
    q = {"roles": roles, "goal": {"column": "miss_m", "direction": "min"}, "objectives": ts, "conditions": []}
    p = sweep.prepare(td.df, q)
    a = sweep.answer(p, {**q, "scoreRuns": True})
    rows = {tuple(r["values"][c] for c in p.params): r for r in sweeps_common.rank(s)["rows"]}
    for i, r in enumerate(p.first_row):
        key = tuple(p.df[c].iloc[r] for c in p.params)
        assert 1 - a["data"]["#score"][i] == pytest.approx(rows[key]["score"], abs=1e-5)
    assert a["objectiveScales"] == [[t["lo"], t["hi"]] for t in ts]
    assert "objectiveScales" not in sweep.answer(p, q)                            # a table alone: scored as before


def test_an_expression_written_by_hand_is_the_goal():
    ts = [{"column": "a", "direction": "min", "weight": 3}, {"column": "b", "direction": "max", "weight": 1}]
    e = objective.expression(ts)
    assert e == "0.75 * (a) + -0.25 * (b)"
    o = S.Objective(expr=e, sense="min", extra={"terms": ts, "made": e})
    assert objective.label(o) == "min a x3 + max b x1"
    df = pd.DataFrame({"a": [0.0, 10, 1000], "b": [1.0, 3, 2]})
    f = objective.filled(o, df, np.array([True, True, False]), lambda d, x: d.eval(x).to_numpy())
    assert objective.terms(f)[0]["hi"] == 10                                      # a run that fails the limits stretches nothing
    assert f.expr == "0.75 * ((a) - 0.0) / 10.0 + 0.25 * (3.0 - (b)) / 2.0"
    o.expr = "a"
    assert objective.terms(o) == [] and objective.label(o) == "min a"


def test_a_study_with_one_objective_is_written_as_before(s):
    before = open(s.path, encoding="utf-8").read()
    assert loop.keep_scales(s) is s and open(s.path, encoding="utf-8").read() == before


def test_the_report_of_one_table_says_the_score_its_weights_and_how_it_ran(s):
    """SM-E18: a reader who was not in the room - the answer first, the weights with their scales, the space as typed
    with its scenario, the command, what the others fail on."""
    from test_report_sweep_part import _expand
    s = _weights(s, 3, 1)
    s.tables[0].constraints = ["miss_m <= 9"]
    S.save(s)
    loop.run_round(S.load(s.path))
    out, _ = _expand({"study": {"study_path": s.path, "labels": {}}})
    assert out.index("### The answer") < out.index("### setup")
    assert " combinations meet every limit." in out and "The best so far: azimuth " in out
    assert "| # | azimuth | distance | score (1 = best) |" in out
    assert "the score, by weight (each output from its best to its worst value): ↓ miss_m 75 % (" in out and "↑ flight_s 25 % (" in out
    assert "| azimuth | param | 0:10:180 |" in out and "| wind | scenario | 0, 5 |" in out
    assert "Each run: `" in out and "-o <the round's results folder> -per <the run's number> -perdata <the number of inputs> <each input and its value>`" in out and "{{" not in out
    assert "fail a limit, most often: `miss_m <= 9`" in out
