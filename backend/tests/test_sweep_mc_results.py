"""MC (C7): the Results screen's Monte Carlo part (/api/sweep/evaluate `monteCarlo`) - the samples found per set and
scenario, the leading sets' 95 % intervals and the best against the runner-up, paired on the seeds - the same numbers as
the study's ranking (sweeps_common.rank) gives for the same table."""
import json

import numpy as np
import pandas as pd
import pytest

from svcore import study as S
from svcore import sweeps_common
from svcore.sweep import evaluate

WINDS = [0, 5]
SEEDS = list(range(1, 13))


def _table(gap: float) -> pd.DataFrame:
    """2 parameters (a 1..3, b 1..2), a scenario wind, 12 seeds per set: y = base + noise(seed); the best set (a=1, b=1)
    is lower than the runner-up (a=2, b=1) by `gap` (0: the same draws - cannot tell)."""
    rows = []
    for a in (1, 2, 3):
        for b in (1, 2):
            base = 1.0 + (a - 1) * gap + (b - 1) * 3.0 + (a == 3) * 5.0
            for w in WINDS:
                for s in SEEDS:
                    noise = float(np.random.default_rng(s * 7 + w).normal()) * 0.3
                    rows.append({"a": a, "b": b, "wind": w, "seed": s, "y": base + noise + 0.1 * w})
    return pd.DataFrame(rows)


def _q(stat="mean"):
    return {"roles": {"a": "param", "b": "param", "wind": "hold", "seed": "mc_seed", "y": "output"},
            "goal": {"column": "y", "direction": "min"}, "monteCarlo": {"statistic": stat}}


def _mc(df, q):
    p = evaluate.prepare(df, q)
    return p, evaluate.answer(p, q)


def test_a_clear_gap_is_better_and_no_gap_cannot_tell():
    _, a = _mc(_table(1.0), _q())
    mc = a["monteCarlo"]
    assert mc["samples"] == {"min": 12, "max": 12} and mc["column"] == "seed" and mc["statistic"] == "mean"
    assert mc["compare"]["verdict"] == "better" and mc["compare"]["n"] == 12
    assert mc["compare"]["ci_high"] < 0                  # a goal to minimise: the best is lower
    top = mc["sets"][0]
    assert top["rank"] == 1 and top["n"] == 12 and top["ci_low"] < top["ci_high"]
    assert a["data"]["a"][top["set"]] == 1 and a["data"]["b"][top["set"]] == 1
    # the interval is about the set's goal: its value lies inside
    assert top["ci_low"] <= a["data"]["#goal"][top["set"]] <= top["ci_high"]
    _, b = _mc(_table(0.0), _q())
    assert b["monteCarlo"]["compare"]["verdict"] == "cannot_tell"


def test_too_few_samples_and_no_goal():
    df = _table(1.0)
    _, a = _mc(df[df["seed"] <= 5], _q())
    assert a["monteCarlo"]["compare"]["verdict"] == "too_few" and a["monteCarlo"]["samples"]["max"] == 5
    q = _q()
    q["goal"] = None
    _, b = _mc(df, q)
    assert b["monteCarlo"]["compare"] is None and b["monteCarlo"]["sets"] == []
    plain = {**_q(), "roles": {**_q()["roles"], "seed": "hold"}}
    del plain["monteCarlo"]
    _, c = _mc(df, plain)
    assert "monteCarlo" not in c                         # no seed column, no block: no Monte Carlo part


def test_results_agree_with_the_study_ranking(tmp_path):
    df = _table(1.0)
    df.to_csv(tmp_path / "runs.csv", index=False)
    d = {"version": 1, "name": "mc", "shared": [{"name": "a"}, {"name": "b"}],
         "tables": [{"id": "T1", "paths": ["runs.csv"], "roles": {"wind": "scenario", "y": "output"},
                     "objective": {"expr": "y", "sense": "min"}, "aggregate": "worst"}],
         "monte_carlo": {"count": 12, "statistic": "p90"}}
    (tmp_path / "mc.svstudy.json").write_text(json.dumps(d))
    r = sweeps_common.rank(S.load(str(tmp_path / "mc.svstudy.json")))
    _, a = _mc(df, _q("p90"))
    mc = a["monteCarlo"]
    assert mc["compare"]["verdict"] == r["monteCarlo"]["compare"]["verdict"]
    assert mc["compare"]["ci_low"] == pytest.approx(r["monteCarlo"]["compare"]["ci_low"])
    assert mc["compare"]["ci_high"] == pytest.approx(r["monteCarlo"]["compare"]["ci_high"])
    lead = r["rows"][0]
    assert mc["sets"][0]["ci_low"] == pytest.approx(lead["mc"]["ci_low"])
    assert mc["sets"][0]["ci_high"] == pytest.approx(lead["mc"]["ci_high"])


def test_maximise_reports_in_the_goal_units():
    df = _table(1.0)
    df["y"] = -df["y"]
    q = _q()
    q["goal"] = {"column": "y", "direction": "max"}
    _, a = _mc(df, q)
    mc = a["monteCarlo"]
    assert mc["compare"]["verdict"] == "better" and mc["compare"]["ci_low"] > 0      # the best is higher
    s = mc["sets"][0]
    assert s["ci_low"] <= a["data"]["#goal"][s["set"]] <= s["ci_high"]


def test_samples_are_not_counted_as_runs_done_twice():
    from svcore.sweep import shape
    df = _table(1.0)
    roles = _q()["roles"]
    assert shape.summary(df, roles)["duplicates"] == 0
    assert shape.summary(df, {**roles, "seed": "ignore"})["duplicates"] == 6          # without the role: every set
    twice = pd.concat([df, df.iloc[:1]], ignore_index=True)
    assert shape.summary(twice, roles)["duplicates"] == 1
