"""The audit of the engine (2026-12-28): what is concluded from right numbers - *converged*, *steady*, *no solution*, the best - is said only when it is true."""
import json

import numpy as np
import pandas as pd
import pytest

from svcore import loop, objective, reach, steady, steer, sweeps_common
from svcore import study as S
from svcore.next_sets import known_of
from svcore.sweep.derived import DerivedError, row_formula


def study(**more):
    d = {"version": 1, "name": "x", "shared": [{"name": "x"}],
         "tables": [{"id": "t", "name": "t", "path": "", "roles": {"x": "param", "cost": "output", "off": "output"}, "constraints": ["off < 5"], "objective": {"expr": "cost", "sense": "min"}}],
         "search": {"params": {"x": {"text": "0:1:10"}}}}
    d.update(more)
    return S.loads(json.dumps(d), "")


def pts(n, **more):
    return [{"round": k + 1, "runs": 10 * (k + 1), "best": 1.0, "values": {"x": 3}, "asked": "a", **more} for k in range(n)]


def test_another_range_starts_the_comparison_again():
    p = pts(4)
    assert loop.converged(p)
    p[-1]["asked"] = "b"                                                # widened, as the screen advises
    assert not loop.converged(p) and len(loop.judged_points(p)) == 1
    for q in p[:-1]:
        q.pop("asked")                                                  # points of an older version say nothing of it: as before
    assert loop.converged(p)


def test_the_search_and_convergence_leave_out_what_the_range_forbids_now(monkeypatch):
    s = study(search={"params": {"x": {"text": "0:1:5"}}})
    f = {"t": pd.DataFrame({"x": [9, 4, 2], "cost": [1.0, 2.0, 3.0], "off": [0, 0, 0]})}
    real = sweeps_common.rank
    monkeypatch.setattr(sweeps_common, "rank", lambda st, frames=None, **k: real(st, frames or f, **k))
    m = loop.measure(s)
    assert m["values"] == {"x": 9} and m["within"] == {"values": {"x": 4}, "best": 2.0}
    assert loop.converged([{**m, "round": k} for k in range(3)])
    assert loop.judged_points([m])[0]["values"] == {"x": 4}


def test_no_solution_needs_runs_and_not_only_rounds():
    p = [{"round": k + 1, "meets": 0, "away": 0.5, "asked": "a", "sets": k + 1, "free": 3} for k in range(12)]
    assert not reach.stuck(p)                                           # 12 rounds of one run in 3 parameters: hardly a look
    assert reach.stuck([{**q, "sets": 10 * q["sets"]} for q in p])
    assert reach.stuck([{k: v for k, v in q.items() if k not in ("sets", "free")} for q in p])            # an older version's points


def test_two_equal_runs_do_not_set_a_goals_scale():
    v = np.array([5.0, 5.01, 9.0, 1.0, 20.0])
    assert objective.measure(v, np.array([1, 1, 0, 0, 0], bool)) == (1.0, 20.0)
    v = np.arange(20.0)
    assert objective.measure(v, v < 10) == (0.0, 9.0)


def test_steady_only_when_all_came_back_and_with_the_goal():
    s = study()
    sets = [{"x": v} for v in (2.7, 2.8, 2.9, 3.1, 3.2, 3.3)]
    s.history = [S.Round(round=2, extra={"steady": {"values": {"x": 3}, "change": {"x": 0.3}, "sets": sets}})]
    rows = {"x": [3, 2.7, 2.8], "cost": [1.0, 240.0, 1.5], "off": [0, 0, 0]}
    a = steady.answer(s, sweeps_common.rank(s, {"t": pd.DataFrame(rows)}, detail=True))
    assert (a["of"], a["sent"], a["holds"], a["steady"]) == (2, 6, 2, False)
    assert a["goal"] == {"here": 1.0, "worst": 240.0}
    assert "4 of them have not come back" in " ".join(steady.lines(a))


def test_a_best_near_nothing_is_still_moved():
    s = study(search={"params": {"x": {"text": "-10:0.01:10"}}})
    kn = known_of(s, ["x"], {"t": pd.DataFrame({"x": [0.01, 5.0], "cost": [1, 2.0], "off": [0, 0]})})
    assert steady.change_of(s, kn.space, 0, 0.01) == pytest.approx(0.2)                # 1 % of the range, not 5 % of 0.01


@pytest.mark.parametrize("statistic", ["mean", "median", "p90", "worst"])
def test_the_search_judges_the_samples_as_the_ranking_does(statistic):
    rng = np.random.default_rng(3)
    rows = [{"x": x, "seed": k, "cost": x + rng.exponential(1 + 3 * (x % 3)), "off": 0.0} for x in range(10) for k in range(12)]
    s = study(monte_carlo={"seed": "seed", "count": 12, "statistic": statistic})
    s.tables[0].roles["seed"] = "mc_seed"
    r = sweeps_common.rank(s, {"t": pd.DataFrame(rows)}, detail=True)
    by = sorted(r["rows"], key=lambda q: q["away"]["goals"][0])
    assert [q["values"] for q in by] == [q["values"] for q in r["rows"]]


def test_one_bad_run_in_one_system_does_not_choose_the_best():
    d = {"version": 1, "name": "x", "shared": [{"name": "x"}], "combine": {"mode": "pareto"}, "search": {"params": {"x": {"text": "0:1:20"}}},
         "tables": [{"id": i, "name": i, "path": "", "roles": {"x": "param", "cost": "output"}, "objective": {"expr": "cost", "sense": "min"}} for i in "ab"]}
    s = S.loads(json.dumps(d), "")
    rng = np.random.default_rng(1)
    moved = 0
    for _ in range(40):
        a, b = rng.random(12), rng.random(12)
        def best(a, b):
            r = sweeps_common.rank(s, {"a": pd.DataFrame({"x": range(len(a)), "cost": a}), "b": pd.DataFrame({"x": range(len(b)), "cost": b})}, detail=True)
            kn = known_of(s, ["x"], ranking=r)
            assert kn.rows[steer.order_of(kn.runs)[0]]["values"] == r["rows"][0]["values"]           # the search's best is the ranking's
            return r["rows"][0]["values"]
        moved += best(a, b) != best(np.append(a, 50.0), np.append(b, b.min() * 0.99))
    assert moved <= 4                                                   # (31 of 40 by the lowest and the highest)


def test_a_big_round_is_not_one_spot():
    rng = np.random.default_rng(0)
    x = rng.random((60, 2))
    words = np.zeros(2, bool)
    far = np.hypot(x[:, 0] - 0.7, x[:, 1] - 0.3)
    runs = steer.Runs(np.round(x * 100), (far - 0.1)[:, None] / 0.3, x.sum(1), far < 0.1, np.zeros(60, bool))
    from svcore.next_sets import Space
    sp = Space(study(shared=[{"name": "x"}, {"name": "y"}], search={"params": {"x": {"text": "0:1:100"}, "y": {"text": "0:1:100"}}}), ["x", "y"], runs.x)
    got = np.array([p.x for p in steer.Steer(sp, words, runs).choose(152, set())]) / 100
    near = [(np.hypot(*(got - g).T) < 0.05).sum() - 1 for g in got]
    assert len({tuple(g) for g in got}) == 152 and np.median(near) < 12


def test_jumps_are_told_from_a_goal_that_only_bends():
    rng = np.random.default_rng(0)
    u = rng.random((60, 2))
    y = np.sin(9 * u[:, 0]) * 3 + ((u - 0.4) ** 2).sum(1) * 10
    def runs(g):
        return steer.Runs(u, np.zeros((60, 0)), g, np.ones(60, bool), np.zeros(60, bool))
    w = np.zeros(2, bool)
    assert steer.jumps(runs(y), u, w) is None
    assert steer.jumps(runs(y + rng.normal(size=60) * 0.3 * y.std()), u, w) > 0.1


def test_a_column_named_e_is_not_the_number():
    df = pd.DataFrame({"e": [1.0, 50.0]})
    with pytest.raises(DerivedError, match=r'col\("e"\)'):
        row_formula(df, "e < 5")
    assert list(row_formula(df, 'col("e") < 5')) == [1.0, 0.0]
    assert row_formula(pd.DataFrame({"a": [1.0]}), "e")[0] == pytest.approx(np.e)


def test_an_infinite_margin_meets_a_least_in_both_engines():
    from svcore import sweep
    from svcore.sweep import evaluate as ev
    df = pd.DataFrame({"x": [1, 2, 3, 4], "gm": [np.inf, 7.0, 5.0, np.nan], "cost": [1.0, 2.0, 3.0, 4.0]})
    p = sweep.prepare(df, {"roles": {"x": "param", "gm": "output", "cost": "output"}})
    assert list(ev._condition(p, {"column": "gm", "op": ">", "value": 6})["ok"]) == [True, True, False, False]
    s = study(tables=[{"id": "t", "name": "t", "path": "", "roles": {"x": "param", "gm": "output", "cost": "output"}, "constraints": ["gm > 6"],
                       "objective": {"expr": "cost", "sense": "min"}}])
    r = sweeps_common.rank(s, {"t": df})
    assert sorted(q["values"]["x"] for q in r["rows"] if q["feasible"]) == [1, 2]
