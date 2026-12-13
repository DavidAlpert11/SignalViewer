"""SX5: how a set is judged - the goal over each set's runs by the worst case (default, as before), the mean, the
median, the run 90 % reach, or the best case; a condition met in at least N % of the combinations; the loop's own
ranking (the study's `aggregate`) the same."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore import sweep  # noqa: E402
from svcore.sweep.evaluate import judge_op  # noqa: E402

ROLES = {"wind": "hold", "k": "param", "energy": "output"}


def _table() -> pd.DataFrame:
    """Set A is steady (5 in every wind); set B is better in most winds but bad in one: worst picks A, mean picks B."""
    rows = []
    for k, vals in (("A", [5, 5, 5, 5]), ("B", [1, 1, 1, 9]), ("C", [6, 6, 6, 6])):
        for w, e in zip((0, 5, 10, 15), vals):
            rows.append({"k": k, "wind": w, "energy": float(e)})
    return pd.DataFrame(rows)


def _best(q):
    a = sweep.answer(sweep.prepare(_table(), q), q)
    rank, ks = a["data"]["#rank"], a["data"]["k"]
    return ks[int(np.nanargmin(rank))], a


@pytest.mark.parametrize("judge,best,value", [(None, "A", 5.0), ("worst", "A", 5.0), ("mean", "B", 3.0),
                                              ("median", "B", 1.0), ("best", "B", 1.0)])
def test_the_same_table_ranked_by_each_judge(judge, best, value):
    q = {"roles": ROLES, "goal": {"column": "energy", "direction": "min", **({"judge": judge} if judge else {})}}
    k, a = _best(q)
    assert k == best
    i = list(a["data"]["k"]).index(best)
    assert a["data"]["#goal"][i] == pytest.approx(value)
    meta = next(m for m in a["columns"] if m["name"] == "#goal")
    assert meta["judge"] == (judge or "worst")


def test_p90_is_the_value_90_percent_of_the_runs_reach():
    assert judge_op(False, "p90") == "p90" and judge_op(True, "p90") == "p10"
    assert judge_op(True, None) == "min" and judge_op(False, "best") == "min" and judge_op(True, "nonsense") == "min"


def test_maximize_mean_and_a_robust_question_keep_working():
    t = _table().assign(energy=lambda d: -d["energy"])
    q = {"roles": ROLES, "goal": {"column": "energy", "direction": "max", "judge": "mean"}}
    assert sweep.answer(sweep.prepare(t, q), q)["data"]["k"][0] in ("A", "B", "C")
    k, _ = _best({"roles": ROLES, "goal": {"column": "energy", "direction": "min", "judge": "mean"}})
    assert k == "B"


def test_a_condition_met_in_at_least_a_share_of_the_combinations():
    base = {"roles": ROLES, "goal": {"column": "energy", "direction": "min"}}
    every = {**base, "conditions": [{"column": "energy", "op": "<=", "value": 5, "mode": "all"}]}
    share = {**base, "conditions": [{"column": "energy", "op": "<=", "value": 5, "mode": "share", "pct": 75}]}
    a = sweep.answer(sweep.prepare(_table(), every), every)
    assert [k for k, h in zip(a["data"]["k"], a["data"]["#holds"]) if h] == ["A"]
    a = sweep.answer(sweep.prepare(_table(), share), share)
    assert sorted(k for k, h in zip(a["data"]["k"], a["data"]["#holds"]) if h) == ["A", "B"]   # B: 3 of 4 = 75 %
    assert a["data"]["#c0.passed"][1] == 3
    more = {**base, "conditions": [{**share["conditions"][0], "pct": 80}]}
    a = sweep.answer(sweep.prepare(_table(), more), more)
    assert [k for k, h in zip(a["data"]["k"], a["data"]["#holds"]) if h] == ["A"]          # 80 % of 4 -> 4


def test_the_pareto_objectives_follow_the_goals_judge():
    t = _table().assign(time=lambda d: 10 - d["energy"])
    roles = {**ROLES, "time": "output"}
    q = {"roles": roles, "goal": {"column": "energy", "direction": "min", "judge": "mean"},
         "objectives": [{"column": "energy", "direction": "min", "weight": 1}, {"column": "time", "direction": "min", "weight": 0}]}
    a = sweep.answer(sweep.prepare(t, q), q)
    assert a["data"]["k"][int(np.nanargmin(a["data"]["#rank"]))] == "B"
