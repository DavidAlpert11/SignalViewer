"""FIN-1 C5, B5, B3, B6: what Results says the estimates know, on functions whose answer is known. The numbers are measured, not tuned to: a promise that
breaks here is a fault of svcore/what_matters.py."""
import dataclasses
import json
import time

import numpy as np
import pandas as pd
import pytest

from steer_cases import Case, by_near, known_best, play, study_of
from svcore import next_sets, objective, steer
from svcore import study as studies
from svcore import what_matters as W


def _known(x, goal, margins=None, sense="min"):
    n, d = x.shape
    names = [f"p{i}" for i in range(d)]
    s = studies.from_dict(studies.Study, {"version": 1, "name": "x", "shared": [{"name": k} for k in names], "tables": [{"id": "T1", "paths": [], "roles": {}}],
                                          "search": {"params": {k: {"text": "0:0.01:1"} for k in names}}})
    m = np.zeros((n, 0)) if margins is None else margins
    runs = steer.Runs(x, m, goal, (m <= 0).all(axis=1), np.zeros(n, bool))
    rows = [{"values": {k: float(v) for k, v in zip(names, r)}} for r in x]
    limits = [{"table": "T1", "limit": f"m{k} <= 1", "scale": 1.0} for k in range(m.shape[1])]
    return W.Knows(next_sets.Known(next_sets.Space(s, names, np.zeros((0, d))), rows, runs, limits, {"mode": "minworst", "tables": [{"id": "T1", "sense": sense}]}), names)


def _draw(seed, n, d):
    rng = np.random.default_rng([seed, n, d])
    return np.round(rng.random((n, d)), 2), rng


# ------------------------------------------------------------------ C5

def test_the_parameter_that_moves_the_goal_most_comes_first_and_a_word_is_a_parameter():
    x, _ = _draw(1, 60, 4)
    k = _known(x, 5 * x[:, 2] + 2 * x[:, 0], (x[:, 1] - 0.5)[:, None])
    goal, limit = k.said()["matters"]
    assert goal["of"] == "#goal" and [b["name"] for b in goal["by"][:2]] == ["p2", "p0"]
    assert goal["by"][0]["part"] == pytest.approx(25 / 29, abs=0.06) and sum(b["part"] for b in goal["by"]) == pytest.approx(1, abs=0.01)
    assert limit["of"] == "m0 <= 1" and limit["by"][0]["name"] == "p1" and limit["by"][0]["part"] > 0.95
    c = Case("w", {"mode": "a, b, c", "x": "0:0.05:1"}, lambda r: {"cost": {"a": 0, "b": 5, "c": 1}[r["mode"]] + r["x"], "load": r["x"]}, ["load <= 0.8"], [1.0], None, first=24)
    s, frames = _after(c, 2)
    out = W.about(s, next_sets.rank(s, frames, asked=False, detail=True))
    assert out["matters"][0]["by"][0]["name"] == "mode" and out["matters"][1]["by"][0]["name"] == "x"


def _weighed(whole, tables=1, n=60):
    """g = x exactly, t = 10 - x + y: of g only x moves, of their sum with equal weights only y does."""
    rng = np.random.default_rng(4)
    df = pd.DataFrame({"x": np.round(rng.random(n) * 10, 1), "y": np.round(rng.random(n) * 10, 1)}).drop_duplicates()
    df["g"], df["t"], df["load"] = df.x, 10 - df.x + df.y, df.x + df.y
    terms = [{"column": c, "direction": "min", "weight": 1, "lo": 0, "hi": 20} for c in ("g", "t")]
    made = objective.expression(terms)
    t = {"id": "T1", "paths": [], "roles": dict.fromkeys(("g", "t", "load"), "output"), "constraints": ["load <= 12"],
         "objective": {"expr": made, "sense": "min", "terms": terms, "made": made, **({"front": True} if whole else {})}}
    s = studies.from_dict(studies.Study, {"version": 1, "name": "x", "shared": [{"name": "x"}, {"name": "y"}], "tables": [{**t, "id": f"T{k + 1}"} for k in range(tables)],
                                          "search": {"params": {k: {"text": "0:0.1:10"} for k in "xy"}}, "launcher": {"submit": ["x"], "submit_mode": "run"}})
    return s, next_sets.rank(s, {x.id: df for x in s.tables}, asked=False, detail=True)


def test_several_results_are_the_score_by_name_and_a_front_is_said_goal_by_goal():
    s, ranked = _weighed(False)
    out = W.about(s, ranked)
    assert [m["of"] for m in out["matters"]] == ["#score", "load <= 12"] and out["matters"][0]["by"][0]["name"] == "y" and out["matters"][0]["by"][0]["part"] > 0.95
    s, ranked = _weighed(True)
    out = W.about(s, ranked)
    assert [(m["of"], m.get("goal")) for m in out["matters"]] == [("g", True), ("t", True), ("load <= 12", None)]
    g, t, _ = out["matters"]
    assert g["by"][0]["name"] == "x" and g["by"][0]["part"] > 0.98 and {b["name"] for b in t["by"] if b["part"] > 0.3} == {"x", "y"}
    assert out["alike"] is out["costs"] is out["together"] is None
    s, ranked = _weighed(True, tables=2)                         # with several tables no front is looked for
    assert W.about(s, ranked)["matters"][0]["of"] == "#score"
    assert [m["of"] for m in W.about(*_weighed(True, n=5))["matters"]] == ["g", "t", "load <= 12"]


def test_a_score_is_the_number_results_shows():
    x, rng = _draw(4, 80, 2)
    k = _known(x, x.sum(axis=1) + 0.2 * rng.normal(size=80))
    was = k.said()["alike"]
    k.weighed = True
    now = k.said()["alike"]
    assert now["goal"] == pytest.approx(1 - was["goal"]) and now["count"] == was["count"] > 0
    assert [o["goal"] for o in now["others"]] == pytest.approx([1 - o["goal"] for o in was["others"]])


def test_it_says_why_it_says_nothing():
    few = _known(*_two(6)).said()
    assert [m["why"] for m in few["matters"]] == ["few"] and few["alike"] is None and few["costs"] is None
    x, rng = _draw(2, 80, 3)
    assert _known(x, rng.normal(size=80)).said()["matters"][0] == {"of": "#goal", "by": [], "why": "weak"}
    assert _known(x, x[:, 0], np.full((80, 1), -1.0)).said()["matters"][1]["why"] == "same"           # every run says the same of that limit


def test_nothing_but_noise_moves_nothing():
    said = 0
    for seed in range(40):
        for n, d in ((8, 4), (12, 6), (40, 4)):
            x, rng = _draw(seed, n, d)
            k = _known(x, rng.normal(size=n))
            said += bool(k._parts(k.goal, k.goal_share, k._places())["by"])
    assert said <= 0.05 * 120, said


def _two(n):
    x, _ = _draw(3, n, 2)
    return x, x[:, 0]


def _after(c, rounds, seed=0):
    """The study and its table after so many rounds."""
    kept = {}

    def choose(s, frames, k, rng):
        kept["f"] = frames
        return by_near(s, frames, k, rng) if k <= rounds else []
    play(c, choose, seed, rounds=rounds + 1)
    s = study_of(c)
    return s, kept["f"]


# ------------------------------------------------------------------ B5

@pytest.mark.parametrize("f", [lambda x: ((x - 0.6) ** 2).sum(axis=1), lambda x: 3 * (x[:, 0] - x[:, 1]) ** 2 + x[:, 0]])
@pytest.mark.parametrize("noise", [0.2, 0.4])
def test_the_truly_best_one_is_among_those_named(f, noise):
    hit = said = 0
    for seed in range(20):
        x, rng = _draw(seed, 60, 2)
        x = np.unique(x, axis=0)
        true = f(x)
        r = _known(x, true + noise * np.std(true) * rng.normal(size=len(x)))._alike()
        if r is None:
            continue
        said += 1
        b = x[np.argmin(true)]
        hit += any(o["values"]["p0"] == b[0] and o["values"]["p1"] == b[1] for o in [r, *r["others"]])
        assert r["count"] == len(r["others"]) < len(x) and r["error"] == pytest.approx(noise * np.std(true), rel=0.6)
    assert said >= 17 and hit >= 0.9 * said, (said, hit)


def test_without_noise_every_number_is_what_it_is():
    for seed in range(8):
        x, _ = _draw(seed, 80, 3)
        for y in (((x - 0.4) ** 2).sum(axis=1), np.sin(6 * x[:, 0]) + x[:, 1] * x[:, 2], np.abs(x[:, 0] - 0.5) + x[:, 1]):
            assert _known(x, y)._alike() is None


def test_with_monte_carlo_its_own_verdict_is_the_only_one():
    x, rng = _draw(4, 80, 2)
    k = _known(x, x.sum(axis=1) + 0.2 * rng.normal(size=80))
    assert k.said()["alike"] is not None
    k.mc = True
    assert k.said()["alike"] is None and k.said()["costs"] is None


# ------------------------------------------------------------------ B6

ADDITIVE = [lambda x: 2 * x[:, 0] + x[:, 1] - x[:, 2], lambda x: np.sin(5 * x[:, 0]) + x[:, 1] ** 3 + np.cos(4 * x[:, 2]),
            lambda x: np.abs(x[:, 0] - 0.5) * 3 + np.maximum(0, x[:, 1] - 0.6) * 4 + x[:, 2], lambda x: (x[:, 0] > 0.5) * 1.0 + x[:, 1]]


@pytest.mark.parametrize("n", [40, 100])
def test_parameters_that_only_add_up_are_never_said_to_work_together(n):
    for f in ADDITIVE:
        for seed in range(6):
            x, rng = _draw(seed, n, 3 + 3 * (seed % 2))
            y = f(x)
            k = _known(x, y + 0.1 * (seed % 3 > 0) * np.std(y) * rng.normal(size=n))
            assert k._together(k._places()) is None


def test_two_that_matter_together_are_said_and_the_answer_is_plain_json():
    for seed in range(6):
        x, _ = _draw(seed, 60, 4)
        k = _known(x, 3 * (x[:, 0] - 0.5) * x[:, 1] + 0.5 * x[:, 1])
        r = json.loads(json.dumps(k.said()))["together"]
        assert (r["a"], r["b"], r["only"]) == ("p1", "p0", True) and 0.15 < r["part"] < 0.35


# ------------------------------------------------------------------ B3

def _load():
    return Case("load", {"x": "0:0.1:10", "y": "0:0.1:10"}, lambda r: {"cost": (r["x"] - 9) ** 2 + (r["y"] - 8) ** 2, "load": r["x"] + 1.5 * r["y"]}, ["load <= 12"], [5.0], None, span=100)


def _hot():
    def run(r):
        p, c, g = r["power"], r["cool"], r["gear"]
        return {"cost": 10 - 2.2 * p + 0.8 * c + 0.3 * (g - 3) ** 2, "temp": 60 + 38 * p - 9 * c + 2 * (g - 2) ** 2, "mass": 3 * p + 2 * c + g}
    return Case("hot", {"power": "0:0.05:4", "cool": "0:0.05:4", "gear": "1:0.25:6"}, run, ["temp <= 150", "mass <= 17"], [40.0, 5.0], None, span=10)


@pytest.mark.parametrize("case, of, to", [(_load, "load <= 12", 13.0), (_hot, "temp <= 150", 160.0)])
def test_what_a_loosened_limit_is_expected_to_give_is_what_it_gives(case, of, to):
    c = case()
    s, frames = _after(c, 4)
    r = W.about(s, next_sets.rank(s, frames, asked=False, detail=True))["costs"]
    looser = dataclasses.replace(c, limits=[f"{of.split()[0]} <= {to}" if x == of else x for x in c.limits])
    true = r["now"] - known_best(looser)
    assert (r["of"], r["to"], r["measured"]) == (of, to, False) and 0.85 * true <= r["now"] - r["then"] <= 1.05 * true
    # the runs that check it: new ones, and they do meet the loosened limit
    ran = {tuple(v) for v in frames["T1"][list(c.params)].itertuples(index=False, name=None)}
    assert len(r["sets"]) == W.CHECKS and not {tuple(v.values()) for v in r["sets"]} & ran
    got = [c.run(v) for v in r["sets"]]
    assert all(g[of.split()[0]] <= to for g in got) and min(g["cost"] for g in got) == pytest.approx(r["then"], rel=0.02)


def test_a_limit_that_holds_nothing_back_costs_nothing():
    c = _load()
    c.limits = ["load <= 24"]                              # the best of all, (9, 8), is well inside
    s, frames = _after(c, 4)
    assert W.about(s, next_sets.rank(s, frames, asked=False, detail=True))["costs"] is None


def test_the_step_is_a_round_number():
    assert W.loosened("temp <= 150", 100.0) == {"column": "temp", "from": 150.0, "to": 160.0, "by": 10.0}
    assert W.loosened("temp <= 150", 20.0)["to"] == 155.0 and W.loosened("{my col} > 0.37", 1.0)["to"] == pytest.approx(0.36)
    assert W.loosened("x < 0", 7.0)["to"] == 0.5 and W.loosened("a < b", 1.0) is None and W.loosened("x == 1", 1.0) is None


def test_it_is_cheap():
    x, rng = _draw(5, 500, 8)
    m = np.stack([x[:, 0] * 3 - 1.5 + x[:, 1], x[:, 2] - 0.8, x[:, 4] - 0.9], axis=1)
    t = time.process_time()
    _known(x, (x ** 2).sum(axis=1), m).said()
    assert time.process_time() - t < 6            # (measured alone, one thread: 0.4 s; a loaded machine and many threads count much more)
