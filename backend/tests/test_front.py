"""FIN-1 B4, several goals that are not one score: the runs spread along the front, on problems whose front is known (front_cases.py;
the whole table with more seeds: `python tests/front_cases.py 8`), and what is said of it - ranking, convergence, the goal's edit."""
import json

import numpy as np
import pandas as pd
import pytest

import front_cases as F
from signalviewer import cli
from svcore import front, loop, next_sets, objective, steer, study_edit
from svcore import study as S
from svcore.sweep.evaluate import answer, prepare
from svcore.sweep.from_study import question_of_table
from svcore.sweeps_common import combine_mode, computed_on, load_tables, rank, report_html

ALL = {c.name: c for c in F.cases()}
# the part of the known front's volume by the end (of one seed; 8 seeds reached 98, 96, 97, 96 % - and 82, 55, 90, 66 % by the weights)
LEAST = {"two aims, 4 params": 0.95, "hollow, 3 params": 0.9, "along a limit, 2 params": 0.93, "in pieces, 4 params": 0.75}


@pytest.mark.parametrize("name", LEAST)
def test_the_runs_spread_along_the_front(name):
    c = ALL[name]
    got, by_weights = F.play(c, "front", 1).share, F.play(c, "weights", 1).share
    assert got[-1] >= LEAST[name] and got[-1] > by_weights[-1], (got, by_weights)


def test_the_same_runs_give_the_same_answer_and_one_goal_is_untouched():
    c = ALL["along a limit, 2 params"]
    p = F.play(c, "front", 2, rounds=1)
    ask = lambda s: [x["values"] for x in next_sets.next_runs(s, p.frames, round_no=3)["candidates"]]      # noqa: E731
    assert ask(p.study) == ask(p.study)
    plain = F.study_of(c, whole=False)
    kn = next_sets.known_of(plain, list(c.params), p.frames)
    assert kn.runs.goals is None and kn.front() is None and steer.Steer(kn.space, kn.space.words, kn.runs).aims is None


def test_the_ranking_has_the_front_first_and_its_star_by_the_weights():
    c = ALL["along a limit, 2 params"]
    p = F.play(c, "chance", 3, rounds=2)
    r = rank(p.study, p.frames)
    good = [x for x in p.rows if F.meets(c, x)]
    on = {(x["a"], x["b"]) for x in good if not any(y["f1"] <= x["f1"] and y["f2"] <= x["f2"] and (y["f1"], y["f2"]) != (x["f1"], x["f2"]) for y in good)}
    rows = [x for x in r["rows"] if x["feasible"]]
    assert r["mode"] == "pareto" and {(x["values"]["a"], x["values"]["b"]) for x in rows if x["pareto"]} == on
    assert [x["pareto"] for x in rows] == [True] * len(on) + [False] * (len(rows) - len(on))
    assert rows[0]["score"] == min(x["score"] for x in rows if x["pareto"])
    plain = rank(F.study_of(c, whole=False), p.frames)
    assert plain["mode"] == "minworst" and [x["score"] for x in plain["rows"] if x["feasible"]] == sorted(x["score"] for x in rows)


def test_a_goal_to_enlarge_and_each_scenario_s_worst_are_judged_goal_by_goal():
    terms = [{"column": "cost", "direction": "min", "weight": 1}, {"column": "far", "direction": "max", "weight": 1}]
    made = objective.expression(terms)
    s = S.from_dict(S.Study, {"version": 1, "name": "x", "shared": [{"name": "a"}], "tables": [{"id": "T1", "paths": ["r/*.csv"], "roles": {"cost": "output", "far": "output", "w": "scenario"},
                              "objective": {"expr": made, "sense": "min", "terms": terms, "made": made, "front": True}}]})
    rows = [(1, 0, 1, 5), (1, 1, 4, 9), (2, 0, 3, 7), (2, 1, 3, 6), (3, 0, 9, 9), (3, 1, 1, 4)]        # worst: (4, 5) (3, 6) (9, 4)
    r = rank(s, {"T1": pd.DataFrame(rows, columns=["a", "w", "cost", "far"])}, detail=True)
    assert {x["values"]["a"]: x["away"]["goals"] for x in r["rows"]} == {1: [4, -5], 2: [3, -6], 3: [9, -4]}
    assert [x["values"]["a"] for x in r["rows"] if x["pareto"]] == [2]


def test_the_volume_and_the_weights():
    p = np.array([[0.0, 0.5], [0.5, 0.0], [0.5, 0.5], [2.0, -1.0]])
    assert front.volume(p, np.ones(2)) == pytest.approx(0.75)
    assert front.volume(np.zeros((1, 3)), np.ones(3)) == pytest.approx(1.0)
    half = front.volume(np.array([[0, 0, 0.5], [0.5, 0, 0]], float), np.ones(3))
    assert half == pytest.approx(0.75, abs=0.02)
    for m in (2, 3, 4):
        w = np.array([front.weights(k, m) for k in range(200)])
        assert np.allclose(w.sum(axis=1), 1) and w.min() > 0 and np.allclose(w.mean(axis=0), 1 / m, atol=0.03)


def test_three_goals_and_a_word():
    c = F.Case("three", {"a": "0:0.05:1", "b": "0:0.05:1", "kind": "x, y"}, lambda r: {}, lambda: [])
    terms = [{"column": f, "direction": "min", "weight": 1} for f in ("f1", "f2", "f3")]
    d = S.to_dict(F.study_of(c))
    made = objective.expression(terms)
    d["tables"][0].update(roles=dict.fromkeys(["f1", "f2", "f3"], "output"), objective={"expr": made, "sense": "min", "terms": terms, "made": made, "front": True})
    rng = np.random.default_rng(1)
    rows = [{"a": round(float(a), 2), "b": round(float(b), 2), "kind": k, "f1": a, "f2": b, "f3": (1 - a) ** 2 + (1 - b) ** 2 + (k == "y"), "round": 1}
            for a, b, k in zip(rng.integers(0, 21, 20) / 20, rng.integers(0, 21, 20) / 20, ["x", "y"] * 10)]
    got = next_sets.next_runs(S.from_dict(S.Study, d), {"T1": pd.DataFrame(rows)}, round_no=2)["candidates"]
    assert len(got) == c.batch and sum(x["values"]["kind"] == "x" for x in got) > c.batch / 2


def test_converged_is_a_front_that_stopped_growing():
    at = lambda k, grew, a: {"round": k, "values": {"a": a}, "best": a, "front": {"n": 3, "grew": grew, "by": 0.002}}      # noqa: E731
    pts = [at(1, 1, 0), at(2, 2, 1), at(3, 2, 1), at(4, 4, 1)]
    assert not loop.converged(pts)                               # the star stayed, the front grew
    assert loop.converged([*pts, at(5, 4, 2), at(6, 4, 3)])      # the star moved along it, the front did not grow
    same = [{"round": k, "values": {"a": 1}, "best": 1.0} for k in (1, 2, 3)]
    assert loop.converged(same) and not loop.converged([{**same[0], "values": {"a": 2}}, *same[1:]])


def test_the_front_s_growth_by_round():
    g = np.array([[0, 1], [1, 0], [0.4, 0.4], [0.9, 0.9], [0.399, 0.4]], float)
    assert front.growth(g, np.ones(5, bool), np.array([1, 1, 2, 3, 4])) == {"n": 3, "grew": 2, "by": pytest.approx(0.001, abs=0.002)}
    assert front.growth(g, np.zeros(5, bool), np.arange(5)) is None
    ready = np.array([[0, 1], [1, 0], [0.5, 0.5], [0.9, 0.9], [0.95, 0.9]], float)              # a ready table's runs are of round 0
    assert front.growth(ready, np.ones(5, bool), np.array([0, 0, 0, 1, 2])) == {"n": 3, "grew": 0, "by": 0.0}


def _systems(mode=None, whole=True):
    """Two tables with the same two goals; the second one's f1 is the other way round."""
    c = ALL["two aims, 4 params"]
    p = F.play(c, "chance", 1, rounds=1)
    d = S.to_dict(F.study_of(c, whole=whole))
    d["tables"].append({**d["tables"][0], "id": "T2", "paths": ["q/*.csv"]})
    if mode:
        d["combine"] = {"mode": mode}
    f = p.frames["T1"]
    return S.from_dict(S.Study, d), {"T1": f, "T2": f.assign(f1=1 - f["f1"])}


def test_several_systems_are_searched_by_their_weighted_sum_whatever_their_front():
    s, frames = _systems("pareto", whole=False)
    names = [x.name for x in s.shared]
    kn = next_sets.known_of(s, names, frames)
    assert kn.ranking["mode"] == "pareto" and kn.runs.goals is None and kn.front() is None
    assert steer.Steer(kn.space, kn.space.words, kn.runs).aims is None


def test_with_several_tables_no_front_is_looked_for_offered_or_said(tmp_path, capsys):
    s, frames = _systems()
    plain, _ = _systems(whole=False)
    assert objective.whole_front(s.tables[0].objective) and not objective.front_of(s) and combine_mode(s) == combine_mode(plain) == "minworst"
    a, b = rank(s, frames), rank(plain, frames)
    assert [x["values"] for x in a["rows"]] == [x["values"] for x in b["rows"]] and "front" not in json.dumps([a["tables"], computed_on(load_tables(s, frames))])
    assert "the front of" not in report_html(s, None, {})
    asked = [x["values"] for x in next_sets.next_runs(s, frames, round_no=3)["candidates"]]
    assert asked == [x["values"] for x in next_sets.next_runs(plain, frames, round_no=3)["candidates"]]
    for k, t in enumerate(s.tables):
        (tmp_path / "rq"[k]).mkdir()
        frames[t.id].drop(columns=["run_id"]).to_csv(tmp_path / "rq"[k] / "all.csv", index=False)
    s.path = str(tmp_path / "x.svstudy.json")
    S.save(s)
    assert "rankBy" not in question_of_table(s)[1]
    with pytest.raises(study_edit.EditError, match="one table"):
        study_edit.apply(S.to_dict(plain), [{"do": "goal", "front": True}])
    assert cli.main(["study-set", s.path, "--best", "front"]) != 0 and "one table" in "".join(capsys.readouterr())


def test_results_and_the_loop_have_one_star_while_the_scales_are_not_kept(tmp_path):
    """A combination one run of which meets the limits counts in a scale by that run, in both."""
    rows = [(1, 0, 0, 1, 0), (1, 1, 0, 1, 0), (2, 0, 4, 0, 0), (2, 1, 4, 0, 0), (3, 0, 40, 9, 0), (3, 1, 1, 1, 9)]
    df = pd.DataFrame(rows, columns=["a", "w", "f1", "f2", "g"])
    terms = [{"column": "f1", "direction": "min", "weight": 1}, {"column": "f2", "direction": "min", "weight": 2}]
    made = objective.expression(terms)
    (tmp_path / "r").mkdir()
    df.to_csv(tmp_path / "r" / "a.csv", index=False)
    s = S.from_dict(S.Study, {"version": 1, "name": "x", "shared": [{"name": "a"}], "tables": [{"id": "T1", "paths": ["r/*.csv"], "constraints": ["g <= 5"],
                              "roles": {"f1": "output", "f2": "output", "g": "output", "w": "scenario"}, "objective": {"expr": made, "sense": "min", "terms": terms, "made": made}}]})
    s.path = str(tmp_path / "x.svstudy.json")
    S.save(s)
    top = rank(s)["rows"][0]
    table, q = question_of_table(s)
    d = answer(prepare(table, q), q)["data"]
    at = int(np.nanargmin(np.array(d["#rank"], float)))
    assert d["a"][at] == top["values"]["a"] and d["#score"][at] == pytest.approx(1 - top["score"], abs=1e-6)


def test_the_goal_s_edit_and_its_words():
    d = S.to_dict(F.study_of(ALL["two aims, 4 params"], whole=False))
    o = lambda x: S.from_dict(S.Objective, x["tables"][0]["objective"])      # noqa: E731
    on = study_edit.apply(d, [{"do": "goal", "front": True}])
    assert objective.whole_front(o(on)) and objective.label(o(on), True) == "the front of min f1, min f2" and not objective.whole_front(o(d))
    kept = study_edit.apply(on, [{"do": "goal", "terms": [{"column": "f1", "direction": "min", "weight": 3}, {"column": "f2", "direction": "min"}]}])
    assert objective.whole_front(o(kept))
    assert "front" not in study_edit.apply(on, [{"do": "goal", "front": False}])["tables"][0]["objective"]
    one = study_edit.apply(on, [{"do": "goal", "terms": [{"column": "f1", "direction": "min"}]}])
    assert o(one).expr == "f1" and not objective.whole_front(o(one))
    with pytest.raises(study_edit.EditError):
        study_edit.apply(one, [{"do": "goal", "front": True}])
    assert not loop.goal_same(loop.goal_of(S.from_dict(S.Study, d)), loop.goal_of(S.from_dict(S.Study, on)))


def test_a_round_s_point_says_the_front_and_the_check_before_converged_goes_by_it(tmp_path):
    c = ALL["along a limit, 2 params"]
    p = F.play(c, "front", 0, rounds=2)
    (tmp_path / "r").mkdir()
    p.frames["T1"].drop(columns=["run_id"]).to_csv(tmp_path / "r" / "all.csv", index=False)
    p.study.path = str(tmp_path / "x.svstudy.json")
    S.save(p.study)
    s = S.load(p.study.path)
    at = loop.measure(s)
    assert at["front"] == {"n": at["front"]["n"], "grew": 3, "by": 0.0} and at["front"]["n"] > 3 and at["best"] is not None
    assert loop.check_due(s, [{**at, "round": k} for k in (3, 4, 5)])                 # so early much is to be gained
    looked = [{**at, "round": k, "check": True, "values": {"a": k}} for k in range(4, 4 + loop.MORE_ROUNDS)]
    assert not loop.check_due(s, [at, *looked])                                       # ... but not for ever, wherever the star went
