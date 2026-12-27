"""EV6: the next round bred by the genetic algorithm - genes are value indices on the envelope's grid, so every child
is a set of the envelope; it finds the optimum of a known function in few rounds, gives the same rounds for the same
study, never proposes a set twice and keeps to the conditions on the inputs."""
import json
import sys

import numpy as np
import pytest
from study_clock import no_waiting  # noqa: F401

from svcore import genetic, loop, run_pool, sweeps_common
from svcore import study as S

PROGRAM = r'''
import json, os, sys
p = json.load(open(sys.argv[1]))
os.makedirs(os.path.dirname(p["out"]), exist_ok=True)
y = (p["a"] - 7.25) ** 2 + (p["b"] - 2.5) ** 2
open(p["out"], "w").write("a,b,y,run_id\n%s,%s,%s,%s\n" % (p["a"], p["b"], y, p["run_id"]))
'''


def _study(tmp, constraints=(), **gen):
    (tmp / "prog.py").write_text(PROGRAM)
    d = {"version": 1, "name": "ev6", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"y": "output"},
                                                  "objective": {"expr": "y", "sense": "min"}}],
         "shared": [{"name": "a"}, {"name": "b"}],
         "search": {"params": {"a": {"text": "0:0.25:10"}, "b": {"text": "0:0.25:10"}}, "constraints": list(constraints)},
         "start": {"grid": 3, "scenarios": {"T1": {}}, "pick": {"how": "spread", "n": 10}},
         "next": {"batch": 10, "strategy": "genetic", **({"genetic": gen} if gen else {})},
         "launcher": {"submit": [sys.executable, str(tmp / "prog.py"), "{{params_file}}"], "submit_mode": "run", "local_workers": 4,
                      "params_name": "{{table}}/{{run_id}}.json",
                      "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "b": {{b}}, "out": "{{results_file}}"}',
                      "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv"}}}
    path = tmp / "ev6.svstudy.json"
    path.write_text(json.dumps(d))
    return str(path)


def _sets(rnd):
    return [(p.values["a"], p.values["b"]) for p in rnd.proposals]


def _best(path):
    rows = [r for r in sweeps_common.rank(S.load(path))["rows"] if r["feasible"]]
    return min((r["values"]["a"] - 7.25) ** 2 + (r["values"]["b"] - 2.5) ** 2 for r in rows)


def test_finds_the_optimum_in_few_rounds(tmp_path):
    path = _study(tmp_path, seed=3)
    for _ in range(8):
        loop.run_round(S.load(path))
    s = S.load(path)
    assert [r.extra.get("strategy") for r in s.history[1:]] == ["genetic"] * 7
    assert {p.reason for r in s.history[1:] for p in r.proposals} == {"genetic"}
    assert s.history[1].extra["genetic"] == {"population": 10, "mutation": 0.3, "elite": 2, "seed": 3}
    every = [x for r in s.history for x in _sets(r)]
    assert len(every) == len(set(every))                           # a set is never proposed twice
    grid = set(np.round(np.arange(41) * 0.25, 12))
    assert all(a in grid and b in grid for a, b in every)          # every child is a value of the envelope
    assert _best(path) <= 0.25 + 1e-9                              # 80 runs of 1,681: at the optimum or one step off


def test_the_same_study_gives_the_same_rounds(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    pa, pb = _study(a), _study(b)
    for _ in range(3):
        loop.run_round(S.load(pa))
        loop.run_round(S.load(pb))
    assert [_sets(r) for r in S.load(pa).history] == [_sets(r) for r in S.load(pb).history]
    pc = _study(tmp_path, seed=9)
    for _ in range(3):
        loop.run_round(S.load(pc))
    assert _sets(S.load(pc).history[-1]) != _sets(S.load(pa).history[-1])


def test_keeps_to_the_conditions_on_the_inputs(tmp_path):
    path = _study(tmp_path, ["a + b <= 8"])
    for _ in range(4):
        loop.run_round(S.load(path))
    assert all(a + b <= 8 + 1e-9 for r in S.load(path).history for a, b in _sets(r))


def test_ranks_sets_that_hold_before_those_that_fail_by_how_far():
    rows = [{"values": {"a": 1.0}, "feasible": False, "rank": None,
             "tables": [{"status": "fail", "failed": {"by": 5.0}}, {"status": "pass"}]},
            {"values": {"a": 2.0}, "feasible": True, "rank": 2, "tables": []},
            {"values": {"a": 3.0}, "feasible": False, "rank": None,
             "tables": [{"status": "fail", "failed": {"by": 0.5}}, {"status": "not_run", "failed": {"by": None}}]},
            {"values": {"a": 4.0}, "feasible": False, "rank": None, "tables": [{"status": "fail", "failed": {"by": 0.1}}]},
            {"values": {"a": 9.5}, "feasible": True, "rank": 1, "tables": []},
            {"values": {"a": 99.0}, "feasible": True, "rank": 3, "tables": []}]          # outside the envelope: left out
    pool = run_pool.Pool(["a"], [run_pool.Axis("a", np.arange(0, 10.5, 0.5))], [[0]], [21])
    par, fit = genetic.parents(pool, rows)
    assert pool.values_of(par)["a"].tolist() == [9.5, 2.0, 4.0, 1.0, 3.0]
    assert fit[:2] == [(0, 1.0), (0, 2.0)]


def test_several_systems_and_linked_values(tmp_path):
    """Genes are the shared parameters (a linked group is one gene); each child runs in every table's scenarios."""
    path = _study(tmp_path)
    d = json.load(open(path))
    d["search"]["params"] = {"a": {"text": "1:1:5", "link": "g"}, "b": {"text": "10:10:50", "link": "g"}}
    d["tables"].append({"id": "T2", "paths": ["x/*.csv"], "roles": {"y": "output"}, "objective": {"expr": "y", "sense": "min"}})
    d["start"]["scenarios"] = {"T1": {}, "T2": {"wind": [0, 5]}}
    open(path, "w").write(json.dumps(d))
    s = S.load(path)
    pool = run_pool.of_study(s)
    assert pool.radix == [5]
    rows = [{"values": {"a": 3.0, "b": 30.0}, "feasible": True, "rank": 1, "tables": []}]
    par, _ = genetic.parents(pool, rows)
    kids = genetic.breed(pool, par, 3, genetic.settings(s), np.random.default_rng(0))
    assert all(b == 10 * a for a, b in zip(kids["a"], kids["b"]))   # value k of each, always together
    out = loop.round_from_sets(s, 2, ["a", "b"], kids, "genetic", {"strategy": "genetic"})
    assert out["runs"] == out["candidates"] * 3                      # T1 once, T2 at wind 0 and 5


def test_a_continuous_range_is_refused_with_what_to_change(tmp_path):
    s = S.load(_study(tmp_path))
    s.search.params["a"].extra["text"] = "0:10"
    S.save(s)
    with pytest.raises(run_pool.PoolError, match="give it one"):
        genetic.next_sets(S.load(s.path), 2, ["a", "b"])


def test_reaches_farther_when_every_near_value_was_tried():
    pool = run_pool.Pool(["a"], [run_pool.Axis("a", np.arange(1.0, 9.0))], [[0]], [8])
    pool.taken = {(float(x),) for x in range(1, 7)}                   # 1..6 tried; 7 and 8 are 3-4 steps from the best
    rows = [{"values": {"a": float(x)}, "feasible": True, "rank": abs(x - 4) + 1, "tables": []} for x in range(1, 7)]
    par, _ = genetic.parents(pool, rows)
    kids = genetic.breed(pool, par, 2, {"population": 2, "mutation": 0.3, "elite": 2, "seed": 0}, np.random.default_rng(1))
    assert sorted(kids["a"]) == [7.0, 8.0]


def test_the_command_line_loop_follows_the_studys_choice(tmp_path):
    """`study loop` chooses each round as the study says (next.strategy: genetic here), or as --strategy says."""
    from signalviewer import study as cli
    path = _study(tmp_path)
    loop.run_round(S.load(path))
    assert cli.main(["loop", path, "--yes", "--max-rounds", "2", "--local"]) == 0
    assert [r.extra.get("strategy") for r in S.load(path).history] == ["pool", "genetic", "genetic"]
    assert cli.main(["loop", path, "--yes", "--max-rounds", "1", "--local", "--strategy", "pool"]) == 0
    assert S.load(path).history[-1].extra.get("strategy") == "pool"
