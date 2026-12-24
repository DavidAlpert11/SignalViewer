"""SC (owner, 2026-12-17): how a proposed design point meets the scenarios - every scenario for each point (the default,
as every study ran before), one per point (sampled, balanced), the chosen ones, a continuous scenario's common draws -
for every way a study proposes runs; the counts said before running; a set that misses scenarios flagged and
completed by one round; old study files unchanged."""
import json
import os
import subprocess
import sys
from collections import Counter

import pandas as pd
import pytest

from svcore import loop, next_sets, run_pool, scenarios, sweeps_common
from svcore import study as S

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
WINDS = [0, 5, 10]
CASES = ["nominal", "failure"]


def _study(tmp, rows=None, start=True, **nxt):
    """One table: parameters a, b; scenarios wind x case (6 combinations); output y."""
    d = {"version": 1, "name": "sc", "tables": [{"id": "T1", "paths": ["runs.csv"],
                                                 "roles": {"wind": "scenario", "case": "scenario", "y": "output"},
                                                 "objective": {"expr": "y", "sense": "min"}}],
         "shared": [{"name": "a"}, {"name": "b"}],
         "search": {"params": {"a": {"text": "0:1:4", "min": 0, "max": 4, "step": 1}, "b": {"text": "0:1:3", "min": 0, "max": 3, "step": 1}}},
         "next": {"batch": 4, **nxt}}
    if start:
        d["start"] = {"grid": 2, "scenarios": {"T1": {"wind": WINDS, "case": CASES}}}
    if rows is not None:
        pd.DataFrame(rows).to_csv(tmp / "runs.csv", index=False)
    p = tmp / "sc.svstudy.json"
    p.write_text(json.dumps(d))
    return str(p)


def _full(sets, winds=WINDS, cases=CASES):
    return [{"a": a, "b": b, "wind": w, "case": c, "y": (a - 2) ** 2 + b + w / 10 + (c == "failure")}
            for a, b in sets for w in winds for c in cases]


def _pairs(rnd):
    return [(p.values["a"], p.values["b"], p.values.get("wind"), p.values.get("case")) for p in rnd.proposals]


# ------------------------------------------------------------------ every scenario (the default)

def test_by_default_every_proposed_point_runs_in_every_scenario(tmp_path):
    s = S.load(_study(tmp_path))
    assert scenarios.settings(s).mode == "all" and run_pool.scenario_combos(s) == 6
    r = loop.propose(s)                                      # round 1: the start grid, 2 x 2 sets
    rnd = S.load(s.path).history[-1]
    assert r == {"round": 1, "candidates": 4, "runs": 24, "exhausted": False}
    per = Counter((a, b) for a, b, _, _ in _pairs(rnd))
    assert set(per.values()) == {6} and "scenarios" not in rnd.extra      # an old study's round, as before


@pytest.mark.parametrize("how", ["pool", "genetic", "near", "sets"])
def test_every_way_of_proposing_crosses_the_scenarios(tmp_path, how):
    """The next part of the envelope, genetic, near the best and the sets sent from Suggested runs: each point x 6."""
    path = _study(tmp_path, _full([(0, 0), (2, 1), (4, 3), (1, 2)]), strategy="pool" if how == "sets" else how,
                  pick={"how": "first", "n": 3})
    s = S.load(path)
    manual = {"sets": [{"a": 3, "b": 0}, {"a": 3, "b": 1}]} if how == "sets" else None
    r = loop.propose(s, manual=manual)
    rnd = S.load(path).history[-1]
    per = Counter((a, b) for a, b, _, _ in _pairs(rnd))
    assert r["runs"] == 6 * r["candidates"] > 0 and set(per.values()) == {6}
    assert {(w, c) for _, _, w, c in _pairs(rnd)} == {(w, c) for w in WINDS for c in CASES}


# ------------------------------------------------------------------ sampled, chosen

def test_one_scenario_per_point_sampled_balanced_and_deterministic(tmp_path):
    path = _study(tmp_path, _full([(0, 0), (2, 1)]), strategy="pool", pick={"how": "first", "n": 12},
                  scenarios={"mode": "sample"})
    assert run_pool.scenario_combos(S.load(path)) == 1
    r = loop.propose(S.load(path))
    rnd = S.load(path).history[-1]
    assert r["runs"] == r["candidates"] == 12
    combos = Counter((w, c) for _, _, w, c in _pairs(rnd))
    assert len(combos) == 6 and set(combos.values()) == {2}               # 12 points over 6 scenarios: 2 each
    assert rnd.extra["scenarios"] == {"mode": "sample", "per_point": 1}
    again = scenarios.runs_of(scenarios.plan(S.load(path))["T1"], scenarios.settings(S.load(path)), 12, rnd.round)
    assert [(c[0]["wind"], c[0]["case"]) for c in again] == [(w, c) for _, _, w, c in _pairs(rnd)]


def test_the_chosen_scenarios(tmp_path):
    path = _study(tmp_path, _full([(0, 0)]), strategy="pool", pick={"how": "first", "n": 2},
                  scenarios={"mode": "chosen", "chosen": {"T1": {"wind": [0, 10]}}})
    s = S.load(path)
    assert run_pool.scenario_combos(s) == 4                                 # wind 0, 10 x both cases
    r = loop.propose(s)
    rnd = S.load(path).history[-1]
    assert r["runs"] == 8 and {(w, c) for _, _, w, c in _pairs(rnd)} == {(w, c) for w in (0, 10) for c in CASES}
    d = scenarios.describe(s)
    assert d["mode"] == "chosen" and d["per_point"] == 4 and d["cross"] == 6
    assert next(c for c in d["tables"][0]["columns"] if c["name"] == "wind")["chosen"] == [0, 10]


def test_near_the_best_follows_the_setting(tmp_path):
    """`study next` / the loop's near the best: the same rule (it used to read the table's combinations only)."""
    path = _study(tmp_path, _full([(0, 0), (2, 1), (4, 3), (1, 2)]), scenarios={"mode": "sample"})
    r = next_sets.next_runs(S.load(path))
    assert r["counts"]["runs"] == r["counts"]["candidates"] > 0
    path = _study(tmp_path, _full([(0, 0), (2, 1), (4, 3), (1, 2)]))
    r = next_sets.next_runs(S.load(path))
    assert r["counts"]["runs"] == 6 * r["counts"]["candidates"]


# ------------------------------------------------------------------ continuous: common draws

def test_a_continuous_scenario_gets_the_same_draws_for_every_point(tmp_path):
    path = _study(tmp_path, strategy="pool", pick={"how": "first", "n": 3}, scenarios={"draws": 5})
    d = json.loads(open(path).read())
    d["start"]["scenarios"]["T1"] = {"case": CASES}
    d["start"]["ranges"] = {"T1": {"gust": [0, 12]}}
    d["tables"][0]["roles"]["gust"] = "scenario"
    open(path, "w").write(json.dumps(d))
    s = S.load(path)
    assert run_pool.scenario_combos(s) == 2 * 5
    loop.propose(s)
    rnd = S.load(path).history[-1]
    by_set = {}
    for p in rnd.proposals:
        by_set.setdefault((p.values["a"], p.values["b"]), set()).add((p.values["case"], p.values["gust"]))
    draws = list(by_set.values())
    assert len(draws) == 4 and all(x == draws[0] for x in draws) and len(draws[0]) == 10   # common random numbers
    gusts = sorted({g for _, g in draws[0]})
    assert len(gusts) == 5 and 0 <= gusts[0] and gusts[-1] <= 12
    # stratified: one draw in each fifth of the range
    assert sorted(int(g // 2.4) for g in gusts) == [0, 1, 2, 3, 4]
    tp = scenarios.plan(S.load(path))["T1"]
    assert tp.continuous == {"gust": (0.0, 12.0)} and scenarios.describe(S.load(path))["continuous"]
    assert scenarios.common_draws("T1", tp.continuous, 5, 0) == tp.draws                     # every round the same


def test_a_table_column_with_many_values_is_continuous(tmp_path):
    rows = [{"a": a, "b": 0, "gust": 0.37 * k, "y": a + k} for a in (0, 1) for k in range(30)]
    path = _study(tmp_path, rows, start=False)
    d = json.loads(open(path).read())
    d["tables"][0]["roles"] = {"gust": "scenario", "y": "output"}
    open(path, "w").write(json.dumps(d))
    tp = scenarios.plan(S.load(path))["T1"]
    assert "gust" in tp.continuous and len(tp.combos) == scenarios.DEFAULT_DRAWS


# ------------------------------------------------------------------ a study made from results (no start)

def test_a_study_from_results_proposes_in_the_tables_scenarios(tmp_path):
    """The bug: a study made from a table (I have results) has no start.scenarios - the next part of the envelope,
    genetic, my optimizer and the sets sent from Suggested runs proposed runs with NO scenario value at all."""
    path = _study(tmp_path, _full([(0, 0), (2, 1)]), start=False, strategy="pool", pick={"how": "first", "n": 2})
    s = S.load(path)
    assert run_pool.scenario_combos(s) == 6
    loop.propose(s)
    rnd = S.load(path).history[-1]
    assert all(p.values.get("wind") is not None and p.values.get("case") for p in rnd.proposals)
    assert len(rnd.proposals) == 12


# ------------------------------------------------------------------ a point that misses scenarios

def test_a_set_that_misses_scenarios_is_flagged_and_cannot_hold(tmp_path):
    rows = _full([(0, 0), (2, 1)]) + _full([(4, 3)], winds=[0, 5], cases=["nominal"])
    s = S.load(_study(tmp_path, rows))
    r = sweeps_common.rank(s)
    part = next(x for x in r["rows"] if x["values"] == {"a": 4, "b": 3})
    t = part["tables"][0]
    assert part["incomplete"] and not part["feasible"] and t["covered"] == 2 and t["combos"] == 6
    assert len(t["missing"]) == 4 and {"wind": 10, "case": "nominal"} in t["missing"]
    assert t["failed"]["constraint"] == "not run"
    assert r["incomplete"] == 1 and r["scenarioMode"] == "all"
    full = next(x for x in r["rows"] if x["values"] == {"a": 2, "b": 1})
    assert full["tables"][0]["covered"] == 6 and not full["incomplete"]
    csv = sweeps_common.to_csv_rows(r)
    assert set(csv["T1:scenarios"]) == {"6 of 6", "2 of 6"}


def test_chosen_or_sampled_judges_over_what_ran_and_says_so(tmp_path):
    """With scenarios chosen or sampled, a set is judged over the scenarios it ran: never a silent number - covered
    of combos goes with it (the mean over 2 of 6 is the mean of those 2)."""
    rows = _full([(0, 0), (2, 1)]) + _full([(4, 3)], winds=[0, 5], cases=["nominal"])
    path = _study(tmp_path, rows, scenarios={"mode": "sample"})
    d = json.loads(open(path).read())
    d["tables"][0]["aggregate"] = "mean"
    open(path, "w").write(json.dumps(d))
    r = sweeps_common.rank(S.load(path))
    part = next(x for x in r["rows"] if x["values"] == {"a": 4, "b": 3})
    assert part["feasible"] and part["incomplete"] and part["tables"][0]["covered"] == 2
    assert part["tables"][0]["score"] == pytest.approx(((4 - 2) ** 2 + 3) + 0.25)


def test_run_the_missing_scenarios_in_one_round(tmp_path):
    rows = _full([(0, 0), (2, 1)]) + _full([(4, 3)], winds=[0, 5], cases=["nominal"]) + _full([(1, 1)], winds=[10])
    path = _study(tmp_path, rows)
    r = loop.propose(S.load(path), manual={"missing": True})
    rnd = S.load(path).history[-1]
    assert r == {"round": 1, "candidates": 2, "runs": 4 + 4, "exhausted": False}
    assert rnd.extra["strategy"] == "missing" and {p.reason for p in rnd.proposals} == {"missing"}
    got = {(a, b, w, c) for a, b, w, c in _pairs(rnd)}
    assert (4, 3, 10, "failure") in got and (1, 1, 0, "nominal") in got and (4, 3, 0, "nominal") not in got
    only = loop.missing_round(S.load(path), 2, only=[{"a": 1, "b": 1}])
    assert only["runs"] == 0 and only["exhausted"]                       # pending already: never twice
    path2 = _study(tmp_path, _full([(0, 0)]))
    assert loop.propose(S.load(path2), manual={"missing": True})["exhausted"]


# ------------------------------------------------------------------ old study files

def test_old_study_files_open_and_save_unchanged(tmp_path):
    for src in ("tests/fixtures/drones/fixture.svstudy.json", "examples/smart_sweep_demo/demo.svstudy.json",
                "tests/fixtures/sweeps/v1_27/fixture.svstudy.json"):
        s = S.load(os.path.join(ROOT, src))
        assert scenarios.settings(s).mode == "all"
        assert "scenarios" not in S.to_dict(s)["next"] and "ranges" not in (S.to_dict(s).get("start") or {})


def test_the_demo_round_one_is_as_before(tmp_path):
    """The smart-sweep demo (start.scenarios per drone): round 1 = the start grid x each drone's scenarios, as ever."""
    import shutil
    src = os.path.join(ROOT, "examples", "smart_sweep_demo")
    for f in os.listdir(src):
        if f.endswith(".json"):
            shutil.copy(os.path.join(src, f), tmp_path / f)
    s = S.load(str(tmp_path / "demo.svstudy.json"))
    plan = s.start_plan()
    names = loop.start_names(s)
    grid = plan.count(names[0]) ** len(names) if not plan.extra.get("pick") else None
    r = loop.propose(s)
    want = sum(len(pd.MultiIndex.from_product(list(plan.scenarios[t.id].values()))) if plan.scenarios.get(t.id) else 1
               for t in s.tables)
    assert r["runs"] == r["candidates"] * want and (grid is None or r["candidates"] <= grid)


def test_the_settings_fit_the_schema(tmp_path):
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.load(open(os.path.join(ROOT, "docs", "dev", "study.schema.json"), encoding="utf-8"))
    path = _study(tmp_path, scenarios={"mode": "chosen", "chosen": {"T1": {"wind": [0]}}, "draws": 3, "seed": 2})
    d = json.loads(open(path).read())
    d["start"]["ranges"] = {"T1": {"gust": [0, 12]}}
    jsonschema.validate(d, schema)
    d["next"]["scenarios"]["mode"] = "some"
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(d, schema)
    s = S.loads(json.dumps(d), str(tmp_path / "x.svstudy.json"))
    S.save(s)
    assert json.loads(open(s.path).read())["next"]["scenarios"]["draws"] == 3


# ------------------------------------------------------------------ the command line

def _cli(*args, cwd=None):
    env = {**os.environ, "PYTHONPATH": os.path.join(ROOT, "backend")}
    return subprocess.run([sys.executable, "-m", "signalviewer.study", *args], capture_output=True, text=True, env=env, cwd=cwd)


def test_the_cli_sets_the_scenarios_and_runs_the_missing(tmp_path):
    rows = _full([(0, 0), (2, 1)]) + _full([(4, 3)], winds=[0], cases=["nominal"])
    path = _study(tmp_path, rows)
    p = _cli("set", path, "--scenario-values", "wind=0,10", "--draws", "3")
    assert p.returncode == 0, p.stderr
    sc = json.loads(open(path).read())["next"]["scenarios"]
    assert sc == {"mode": "chosen", "chosen": {"T1": {"wind": [0, 10]}}, "draws": 3}
    p = _cli("show", path, "--json")
    assert json.loads(p.stdout)["next"]["scenarios"]["runs_per_set"] == 4
    assert _cli("set", path, "--scenarios", "sample").returncode == 0
    assert scenarios.settings(S.load(path)).mode == "sample"
    p = _cli("next", path, "--missing")
    assert p.returncode == 0, p.stderr + p.stdout
    assert "the missing scenarios of 1 combination -> 5 runs" in p.stdout
    assert _cli("set", path, "--scenario-range", "gust=0:12").returncode == 0
    assert json.loads(open(path).read())["start"]["ranges"] == {"T1": {"gust": [0.0, 12.0]}}


def test_a_planned_study_run_outside_is_strict_on_the_page_too(tmp_path):
    """The study says which scenarios its combinations run in, the runs were made outside the app (no rounds): Results and the
    command line both call the one that lacks four of six missing; the same file opened as a table alone is judged where measured."""
    from fastapi.testclient import TestClient
    from app.main import app
    path = _study(tmp_path, _full([(0, 0), (2, 1)]) + _full([(4, 3)], winds=[0, 5], cases=["nominal"]))
    web = TestClient(app)
    t = web.post("/api/sweep/open", json={"path": str(tmp_path / "runs.csv")}).json()
    q = {"roles": {"a": "param", "b": "param", "wind": "hold", "case": "hold", "y": "output"}, "goal": {"column": "y", "direction": "min"},
         "conditions": [{"column": "y", "op": "<=", "value": 100, "mode": "all"}]}
    said = lambda x: web.post("/api/sweep/evaluate", json={"id": t["id"], "question": {**q, **x}}).json()["counts"]["holding"]
    ranked = sum(x["feasible"] for x in sweeps_common.rank(S.load(path))["rows"])
    assert (said({"study": {"path": path, "table": "T1"}}), ranked, said({})) == (2, 2, 3)
