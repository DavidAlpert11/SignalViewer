"""*Which input did it* (svcore/which_input.py, which_rule.py; ACCURACY row 13): the rule on programs with a known answer - many trials with
a plain function in place of the process - and a few searches with real processes, through the recorded runs."""
import json
import os
import random
import subprocess
import sys
import threading
import time

import pytest
from fastapi.testclient import TestClient

from svcore import loop, recorded
from svcore import study as S
from svcore import which_input as W
from svcore import which_rule as R
from signalviewer.cli import main

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
K = 14
NAMES = [f"p{i}" for i in range(K)]


def _pair(**b):
    a = {n: 0 for n in NAMES}
    return a, {**a, **{n: 1 for n in NAMES}, **b}


def _search(f, a, b, sigma=0.0, seeds=(), trial=0, **kw):
    """One search: f(values) plus noise that the same values give again (a program with a seed)."""
    d = W.design(a, b, seeds=seeds, pool=(1, 2, 3, 4), **kw)

    def value(v):
        return f(v) + (random.Random(f"{trial}{W.key(v)}").gauss(0, sigma) if sigma else 0.0)
    return d, W.investigate(d, lambda vs: [W.Got(value(v)) for v in vs], value(a), value(b))


def _said(d, r):
    return W.said({"output": "y", "inputs": [i.said() for i in d.inputs], "a": {"value": 0.0}, "b": {"value": 1.0}, **r}, "en")


ONE = lambda v: 10.0 * v["p5"]                                               # noqa: E731
TOGETHER = lambda v: 10.0 * v["p3"] * v["p9"]                                # noqa: E731
ADD = lambda v: 7.0 * v["p1"] + 3.0 * v["p2"]                                # noqa: E731


def test_one_culprit_of_14_takes_30_runs():
    d, r = _search(ONE, *_pair())
    assert d.count() == 2 * K + 2 == 30 and r["ran"] == 30 + 2 and d.more() == 2 * K          # (the named one, once more)
    assert r["answer"]["verdict"] == "one" and r["answer"]["named"] == ["p5"] and r["answer"]["unexplained"] == pytest.approx(0)
    assert _said(d, r)["head"] == "p5 did it: 100% of the difference"


def test_two_that_matter_only_together_and_two_that_add():
    d, r = _search(TOGETHER, *_pair())
    a = r["answer"]
    assert a["verdict"] == "together" and sorted(a["named"]) == ["p3", "p9"]
    assert [s["share"] for s in a["shares"][:2]] == pytest.approx([.5, .5]) and [s["from_a"] for s in a["shares"][:2]] == [0, 0]
    assert _said(d, r)["head"] == "p3 and p9 matter, but only together"
    d, r = _search(ADD, *_pair())
    assert r["answer"]["verdict"] == "several" and [s["share"] for s in r["answer"]["shares"][:2]] == pytest.approx([.7, .3])
    assert "p1: 70% · p2: 30%" in _said(d, r)["lines"]


@pytest.mark.parametrize("f,culprits", [(ONE, {"p5"}), (TOGETHER, {"p3", "p9"}), (ADD, {"p1", "p2"})], ids=["one", "together", "adding"])
def test_noise_of_5_percent_on_3_seeds(f, culprits):
    """right 95 %, else cannot tell; a wrong name at most 1 %."""
    a, b = _pair()
    gap = f(b) - f(a)
    right = wrong = silent = part = 0
    trials = 1000
    for t in range(trials):
        _d, r = _search(f, {**a, "seed": 1}, {**b, "seed": 1}, sigma=.05 * gap, seeds=("seed",), trial=t)
        if r["state"] == "cannot_tell":
            silent += 1
            continue
        named = set(r["answer"]["named"])
        right += named == culprits
        wrong += bool(named - culprits)
        part += bool(named) and named < culprits and f is ADD                      # (the 0.3 of the two can be under the floor)
    assert wrong <= .01 * (trials - silent), (right, wrong, silent)                # of the answers given
    assert right + silent + part >= .95 * trials, (right, wrong, silent, part)


def _asked(f, names="xz"):
    d, r = _search(f, {n: 0 for n in names}, {n: 1 for n in names})
    return d, r, _said(d, r)


def test_one_input_did_it_only_when_both_ends_say_so():
    """x only with z, though z alone works the other way: not "x did it"."""
    table = {(0, 0): 0, (1, 0): 0, (0, 1): -1, (1, 1): 1}
    d, r, w = _asked(lambda v: float(table[v["x"], v["z"]]))
    assert r["answer"]["verdict"] == "together" and set(r["answer"]["named"]) == {"x", "z"}
    assert w["head"] == "x matters, but only together with others" and "z: also by itself, -100% when only it changes in A" in w["lines"]
    assert "x: 0% when only it changes in A, 200% when only it is put back in B" in w["lines"]
    assert {s["text"] for s in w["shares"]} >= {"0% / 200%"}
    # one side only, beside inputs that do nothing
    _d, r, w = _asked(lambda v: float(v["x"] and (v["y"] or v["z"])), "xyzw")
    assert w["head"] == "x matters, but only together with others" and r["answer"]["named"] == ["x"]


def test_either_one_is_enough():
    _d, r, w = _asked(lambda v: float(v["x"] or v["z"]))
    assert r["answer"]["verdict"] == "either" and w["head"] == "x or z: either one is enough"
    assert W.said({"inputs": [i.said() for i in _d.inputs], **r}, "he")["head"].endswith(": כל אחד מהם מספיק")
    _d, r, w = _asked(lambda v: min(1.0, .9 * v["x"] + .9 * v["z"]))
    assert r["answer"]["verdict"] == "either"


def test_two_of_three_and_parity_act_together_never_a_bare_zero():
    _d, r, w = _asked(lambda v: float(v["x"] + v["y"] + v["z"] >= 2), "xyz")
    assert r["answer"]["verdict"] == "together" and w["head"] == "x, y and z matter, but only together"
    assert [s["text"] for s in w["shares"]] == ["only together"] * 3 and not any("Not explained" in x for x in w["lines"])
    _d, r, w = _asked(lambda v: float((v["x"] + v["y"] + v["z"]) % 2), "xyz")
    assert r["answer"]["verdict"] == "together"                     # each "did" 100 %: three times the difference
    # of many that did nothing alone, no three are picked
    _d, r, w = _asked(lambda v: float(v["x"] + v["y"] + v["z"] >= 2), "xyzuvw")
    assert w["head"] == "No single input explains the difference" and "No input alone made or undid it: it takes several at once." in w["lines"]


def test_inputs_that_nearly_cancel():
    a, b = {"kt": 0, "kp": 0}, {"kt": 1, "kp": 1}
    d, r = _search(lambda v: 200.0 * v["kt"] - 199 * v["kp"], a, b)
    w = _said(d, r)
    assert r["answer"]["verdict"] == "cancel"
    assert w["head"] == "kt (+200) and kp (-199) nearly cancel; the difference is what is left"
    assert [s["percent"] for s in w["shares"]] == [20000, -19900] and not any("add up" in x for x in w["lines"])
    d, r = _search(lambda v: 13.0 * v["kt"] - 3 * v["kp"], a, b)          # the other way is small: no cancelling
    assert r["answer"]["verdict"] == "one" and "kp works the other way: -30%" in _said(d, r)["lines"]


def test_values_that_differ_are_different_and_printed_apart():
    d = W.design({"C": 1e-12, "R": 1.0}, {"C": 1.5e-12, "R": 2.0})
    assert [i.id for i in d.inputs] == ["C", "R"]
    assert [i.id for i in W.design({"z": .3, "q": 0}, {"z": .1 + .2, "q": 0}).inputs] == []          # the same number
    d, r = _search(lambda v: 6378137.0 + 3 * v["x"], {"x": 0, "y": 0}, {"x": 1, "y": 1})
    w = W.said({"output": "y", "inputs": [i.said() for i in d.inputs], "a": {"value": 6378137.0}, "b": {"value": 6378140.0}, **r}, "en")
    assert w["facts"][0] == "y: 6378137 in A, 6378140 in B"
    assert r["answer"]["named"] == ["x"] and "The same values gave the same result: no scatter between seeds was looked for." in w["facts"]


def test_a_large_base_that_does_not_repeat_is_not_judged():
    """The tolerance is of the difference and the last digits, not a millionth of the value."""
    a, b = {"x": 0, "y": 0}, {"x": 1, "y": 1}
    d = W.design(a, b)
    base = 6378137.0
    r = W.investigate(d, lambda vs: [W.Got(base + 3 * v["x"] + .5) for v in vs], base, base + 3)
    assert r["state"] == "changed" and r["tolerance"] == pytest.approx(.03)
    r = W.investigate(d, lambda vs: [W.Got(base + 3 * v["x"] + .001) for v in vs], base, base + 3)
    assert r["state"] == "done" and not r["exact"] and not any("same result" in x for x in _said(d, r)["facts"])


def _noisy(sigma, trials, k=14, outliers=False, f=ONE):
    names = [f"p{i}" for i in range(k)]
    a, b = {**{n: 0 for n in names}, "seed": 1}, {**{n: 1 for n in names}, "seed": 1}
    answered = wrong = 0
    for t in range(trials):
        def value(v):
            rng = random.Random(f"{t}{W.key(v)}")
            noise = rng.gauss(0, 1) * (10 if outliers and rng.random() < .05 else 1)
            return f(v) + sigma * noise
        d = W.design(a, b, seeds=("seed",), pool=(1, 2, 3, 4))
        r = W.investigate(d, lambda vs: [W.Got(value(v)) for v in vs], value(a), value(b))
        if r["state"] == "done":
            answered += 1
            wrong += bool(set(r["answer"]["named"]) - {"p5", "p3", "p9"})
    return answered, wrong


@pytest.mark.parametrize("sigma,outliers,k", [(.05, False, 14), (.1, False, 24), (.15, False, 14), (.05, True, 14), (.1, True, 14)])
def test_a_wrong_name_in_one_answer_of_a_hundred_at_most(sigma, outliers, k):
    answered, wrong = _noisy(sigma, 500, k, outliers)
    assert wrong <= .01 * answered, (answered, wrong)
    if sigma == .05 and not outliers:
        assert answered >= 350, answered


def test_a_run_far_off_is_looked_at_again_and_not_believed():
    a, b = {"x": 0, "y": 0, "seed": 1}, {"x": 1, "y": 1, "seed": 1}
    d = W.design(a, b, seeds=("seed",), pool=(1, 2, 3, 4))
    spike = W.key(d.mixtures[("y", "a")])                        # one run of y's, far off at A's seed only
    r = W.investigate(d, lambda vs: [W.Got(10.0 * v["x"] + (8 if W.key(v) == spike else 0)) for v in vs], 0.0, 10.0)
    assert r["answer"]["named"] == ["x"] and r["answer"]["verdict"] == "one" and r["ran"] > 6 + 2 + 2 * 2      # (three seeds were not enough)
    r = W.investigate(d, lambda vs: [W.Got(10.0 * v["x"] + (8 if v["y"] != v["x"] and v["seed"] % 2 else 0)) for v in vs], 0.0, 10.0)
    assert r["state"] == "cannot_tell" and r["answer"] is None and _said(d, r)["head"].startswith("Cannot tell")
    assert [x for x in _said(d, r)["lines"] if x.startswith("On 11 seeds an effect is still known only to ±")]
    assert r["ran"] <= d.count() + d.more()
    r = W.investigate(d, lambda vs: [W.Got(10.0 * v["x"]) for v in vs], 0.0, 10.0)
    assert r["answer"]["named"] == ["x"] and r["ran"] == 5 * 4                      # x alone, on 5 seeds with A and B (of two, the other's mixtures are x's)
    assert {s["label"]: s["text"] for s in _said(d, r)["shares"]} == {"x": "100%", "y": "within the scatter"}


def test_a_gap_inside_the_scatter_gets_no_name():
    a, b = {"x": 0, "y": 0, "seed": 1}, {"x": 1, "y": 1, "seed": 1}
    d, r = _search(lambda v: float(v["x"]), a, b, sigma=.5, seeds=("seed",), trial=4)
    assert r["state"] == "cannot_tell" and r["answer"] is None and r["ran"] == 6          # A and B on 3 seeds, no mixture
    assert _said(d, r)["head"].startswith("Cannot tell")


def test_seeds_that_differ_are_one_more_input_called_chance():
    def f(v):
        return 10.0 * v["x"] + {1: 0.0, 2: 0.5, 3: 0.3, 4: 0.1}.get(v["seed"], 0.2)
    d, r = _search(f, {"x": 0, "y": 0, "seed": 1}, {"x": 1, "y": 5, "seed": 2}, seeds=("seed",))
    assert [i.label for i in d.inputs] == ["x", "y", "chance"]
    assert all(v["seed"] == 1 for (i, _side), v in d.mixtures.items() if i != "chance")           # A's seed is held
    shares = {s["input"]: s["share"] for s in r["answer"]["shares"]}
    assert shares == pytest.approx({"x": 1, "chance": 0.05, "y": 0}) and r["answer"]["named"] == ["x"]
    assert not any("different seeds" in x for x in _said(d, r)["lines"])
    # this pair's seeds moved it much: said, and still not a name beside x
    d, r = _search(lambda v: 10.0 * v["x"] + 3 * (v["seed"] == 2), {"x": 0, "y": 0, "seed": 1}, {"x": 1, "y": 5, "seed": 2}, seeds=("seed",))
    assert r["answer"]["named"] == ["x"] and _said(d, r)["head"].startswith("x did it")
    assert any(x.startswith("The two runs also had different seeds: in this pair that moved y by 3") for x in _said(d, r)["lines"])
    # only the seed differs: no search, it is chance
    d, r = _search(f, {"x": 0, "seed": 1}, {"x": 0, "seed": 2}, seeds=("seed",))
    assert r["state"] == "only" and r["ran"] == 0 and _said(d, r)["head"] == "Only the random seed differs: it is chance"


def test_one_input_differs_no_search_and_linked_ones_move_as_one():
    d, r = _search(ONE, {"p5": 0, "p1": 3}, {"p5": 1, "p1": 3})
    assert r["state"] == "only" and r["ran"] == d.count() == 2                    # A and B again: it is checked
    assert _said(d, r)["head"] == "Only p5 differs: 0 in A, 1 in B" and "Checked by running: A and B gave again what was recorded." in _said(d, r)["lines"]
    r = W.investigate(d, lambda vs: [W.Got(ONE(v) + 100) for v in vs], 0.0, 10.0)
    assert r["state"] == "changed"
    unrun = W.said({"inputs": [i.said() for i in d.inputs], "a": {}, "b": {}, "state": "only"}, "he")
    assert "לא נבדק בהרצה." in unrun["lines"]
    d, r = _search(TOGETHER, *_pair(), links={"p3": "g", "p9": "g"})
    assert len(d.inputs) == K - 1 and r["answer"]["named"] == ["p3+p9"] and r["answer"]["verdict"] == "one"
    with pytest.raises(W.WhyError) as e:
        W.design({f"q{i}": 0 for i in range(25)}, {f"q{i}": 1 for i in range(25)})
    assert e.value.code == "too_many"


def test_a_mixture_that_fails_costs_one_side_and_both_say_not_tried():
    a, b = _pair()
    d = W.design(a, b)

    def run(lost):
        keys = {W.key(d.mixtures[x]) for x in lost}
        return W.investigate(d, lambda vs: [W.Got(None, "no") if W.key(v) in keys else W.Got(ONE(v)) for v in vs], ONE(a), ONE(b))
    r = run([("p5", "a")])
    s = r["answer"]["shares"][0]
    assert r["answer"]["named"] == ["p5"] and s["from_a"] is None and s["share"] == 1
    assert any("from one side" in x for x in _said(d, r)["lines"])
    r = run([("p5", "a"), ("p5", "b")])
    assert r["answer"]["verdict"] == "none" and r["answer"]["shares"][-1] == {"input": "p5", "share": None, "from_a": None, "from_b": None}
    assert any(x.startswith("Not tried: p5") for x in _said(d, r)["lines"])


def test_what_does_not_come_back_as_recorded_stops_the_search():
    a, b = _pair()
    d = W.design(a, b)
    r = W.investigate(d, lambda vs: [W.Got(ONE(v) + 3) for v in vs], ONE(a), ONE(b))
    assert r["state"] == "changed" and r["ran"] == 2 and (r["run"], r["was"], r["now"]) == ("a", 0, 3)
    assert "something outside the inputs changed" in _said(d, r)["head"]
    r = W.investigate(d, lambda vs: [W.Got(None, "it crashed") for _v in vs], ONE(a), ONE(b))
    assert r["state"] == "failed" and r["why"] == "it crashed"


def test_b_must_come_back_too_and_two_that_come_back_equal_say_so():
    a, b = _pair()
    d = W.design(a, b)
    r = W.investigate(d, lambda vs: [W.Got(ONE(v) + (3 if W.key(v) == W.key(b) else 0)) for v in vs], ONE(a), ONE(b))
    assert (r["state"], r["run"], r["was"], r["now"]) == ("changed", "b", 10, 13)
    d = W.design({"x": 0, "y": 0, "seed": 1}, {"x": 1, "y": 1, "seed": 1}, seeds=("seed",), pool=(1, 2, 3))

    def value(v):                                       # a wide scatter between seeds; at their own seed both give 0.5
        return 0.5 if v["seed"] == 1 else (v["seed"] - 2.5) * 4
    r = W.investigate(d, lambda vs: [W.Got(value(v)) for v in vs], 0.0, 1.0)
    assert r["state"] == "same"                         # (within three scatters of what was recorded: not "changed")
    assert _said(d, r)["head"] == "Run again, A and B gave the same y"


def test_the_gate_and_the_floor_grow_with_the_scatter():
    a, b = {"x": 0, "y": 0, "seed": 1}, {"x": 1, "y": 1, "seed": 1}
    d = W.design(a, b, seeds=("seed",), pool=(1, 2, 3))

    def search(spread):                                 # sigma = spread exactly, the gap 1; the same seed moves every run alike
        return W.investigate(d, lambda vs: [W.Got(v["x"] + spread * (v["seed"] - 2)) for v in vs], -spread, 1 - spread)
    assert search(.3)["state"] == "done" and search(.35)["state"] == "cannot_tell"          # STANDS scatters
    assert "under 3×" in _said(d, search(.35))["lines"][0]
    effects = {"x": (.7, .7), "y": (.3, .3)}
    assert R.answer(["x", "y"], 1, effects)["named"] == ["x", "y"]
    assert R.answer(["x", "y"], 1, effects, .22)["named"] == ["x", "y"]
    assert R.answer(["x", "y"], 1, effects, .4)["named"] == ["x"]
    r = R.answer(["x", "y"], 1, {"x": (.7, .7), "y": (0, 0)}, .22, noise=.05 * 3 ** .5)
    w = W.said({"output": "y", "inputs": [{"id": "x", "label": "x"}, {"id": "y", "label": "y"}], "a": {}, "b": {}, "state": "done", "answer": r, "gap": 1})
    assert "Not explained: 30% - within the scatter between seeds (about ±9%), so not a finding" not in w["lines"]       # over twice it
    assert "Not explained by one input alone: 30%" in w["lines"]
    r = R.answer(["x", "y"], 1, {"x": (.7, .7), "y": (0, 0)}, .4, noise=.1 * 3 ** .5)
    w = W.said({"output": "y", "inputs": [{"id": "x", "label": "x"}, {"id": "y", "label": "y"}], "a": {}, "b": {}, "state": "done",
                "answer": {**r, "floor": .25}, "gap": 1})
    assert "Not explained: 30% - within the scatter between seeds (about ±35%), so not a finding" in w["lines"]


# ------------------------------------------------------------------ real processes

PROGRAM = r'''
import csv, json, os, random, sys, time
here = os.path.dirname(os.path.abspath(__file__))
how = json.load(open(os.path.join(here, "how.json")))
a = sys.argv[1:]
out, per, pairs = a[0], a[1], {a[i]: float(a[i + 1]) for i in range(2, len(a), 2)}
time.sleep(how.get("sleep", 0))
kt, kp, m = pairs["kt"], pairs["kp"], pairs["mass"]
if [kt, kp, m] in how.get("fails", []): sys.exit("diverged")
miss = 10 * kt + 0.001 * kp + m + how.get("plus", 0)
if "seed" in pairs: miss += random.Random("%g %g %g %g" % (kt, kp, m, pairs["seed"])).gauss(0, how.get("noise", 0))
if how.get("cache"):                     # a program that keeps what it gave by its run number, and gives it again
    kept = os.path.join(here, "cache_%s.json" % per)
    if os.path.exists(kept): miss = json.load(open(kept))
    else: json.dump(miss, open(kept, "w"))
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, "result_%s.csv" % per), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["kt", "kp", "mass", "miss"] + (["seed"] if "seed" in pairs else []))
    w.writerow([kt, kp, m, miss] + ([pairs["seed"]] if "seed" in pairs else []))
'''


def _study(tmp, inputs=("kt", "kp", "mass"), rows=((1, 5, 2), (3, 6, 2.5)), **how):
    (tmp / "program.py").write_text(PROGRAM)
    (tmp / "how.json").write_text(json.dumps(how))
    st = {"version": 1, "name": "motor", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"miss": "output"},
                                                    "objective": {"expr": "miss", "sense": "min"}}],
          "shared": [{"name": n} for n in inputs], "search": {"params": {n: {"text": "1:1:9"} for n in inputs}},
          "launcher": {"submit": [sys.executable, "program.py", "{{results_dir}}", "{{run_index}}", "{{param_pairs}}"], "submit_mode": "run",
                       "local_workers": 4, "workdir": {"folder": "{{study_dir}}"},
                       "results": {"dir": "{{study_dir}}/stat/{{study}}/round_{{round}}", "pattern": "*.csv", "clean": "ask"}}}
    p = tmp / "motor.svstudy.json"
    p.write_text(json.dumps(st))
    loop.run_round(S.load(str(p)), manual={"sets": [dict(zip(inputs, r)) for r in rows]})
    return str(p)


def test_processes_name_the_input_and_the_study_keeps_it(tmp_path):
    path = _study(tmp_path)
    s = S.load(path)
    before = json.loads((tmp_path / "motor.svstudy.json").read_text())
    p = W.plan(s, [{"run_index": 1}, {"run_index": 2}])
    got = W.shown(s, p)
    assert got["count"] == 8 and got["output"] == "miss" and [i["label"] for i in got["inputs"]] == ["kt", "kp", "mass"]
    r = W.run(s, p)
    assert r["state"] == "done" and r["ran"] == 10 and r["answer"]["named"] == ["kt"]
    assert r["answer"]["shares"][0]["share"] == pytest.approx(20 / 20.501)
    assert [x["role"] for x in r["proofs"]] == ["a_with_b", "b_with_a"]
    assert r["proofs"][0]["value"] == pytest.approx(10 * 3 + .005 + 2)
    after = json.loads((tmp_path / "motor.svstudy.json").read_text())
    assert after[W.KEY][0]["answer"]["named"] == ["kt"] and not after.get("recordings")            # not listed as recordings
    assert after["history"] == before["history"]                                                  # and never a round
    again = W.run(S.load(path), W.plan(S.load(path), [{"run_index": 1}, {"run_index": 2}]))
    assert len(W.answers(S.load(path))) == 1 and W.answers(S.load(path))[0]["id"] == again["id"]
    assert W.looked(S.load(path), again)["said"]["he"]["head"].endswith("מההבדל")


def test_a_program_that_keeps_by_its_run_number_gets_new_numbers_every_time(tmp_path):
    """Numbers above the rounds', the recordings' and the earlier searches', going on over the batches."""
    path = _study(tmp_path, cache=True)
    r = W.run(S.load(path), W.plan(S.load(path), [{"run_index": 1}, {"run_index": 2}]))
    assert r["state"] == "done" and r["answer"]["named"] == ["kt"]
    assert S.load(path).extra[recorded.USED] == 2 + 10
    r = W.run(S.load(path), W.plan(S.load(path), [{"run_index": 1}, {"run_index": 2}]))
    assert r["answer"]["named"] == ["kt"] and S.load(path).extra[recorded.USED] == 2 + 20
    ran = sorted(int(f.stem.split("_")[1]) for f in tmp_path.glob("cache_*.json"))
    assert ran == list(range(1, 23))                                   # no number twice


def test_processes_a_mixture_fails_and_the_program_changed(tmp_path):
    path = _study(tmp_path, fails=[[3, 5, 2]])                                                    # A with kt from B
    s = S.load(path)
    r = W.run(s, W.plan(s, sets=[{"kt": 1, "kp": 5, "mass": 2}, {"kt": 3, "kp": 6, "mass": 2.5}]))
    assert r["answer"]["named"] == ["kt"] and r["failed"] == [{"input": "kt", "side": "a", "why": "diverged"}]
    assert [x["role"] for x in r["proofs"]] == ["a_with_b", "b_with_a"] and r["proofs"][0]["value"] is None
    (tmp_path / "how.json").write_text(json.dumps({"plus": 4}))
    r = W.run(S.load(path), W.plan(S.load(path), [{"run_index": 1}, {"run_index": 2}]))
    assert r["state"] == "changed" and r["ran"] == 2


def test_processes_stop(tmp_path):
    path = _study(tmp_path)
    (tmp_path / "how.json").write_text(json.dumps({"sleep": 30}))
    s = S.load(path)
    W.start(s, W.plan(s, [{"run_index": 1}, {"run_index": 2}]))
    end = time.time() + 30
    while not recorded.running(s) and time.time() < end:
        time.sleep(.1)
    with pytest.raises(W.WhyError):
        W.start(s, W.plan(s, [{"run_index": 1}, {"run_index": 2}]))
    assert W.stop(s)
    while W.status(s)["running"] and time.time() < end:
        time.sleep(.1)
    assert W.status(s)["record"]["state"] == "stopped" and not W.answers(S.load(path))


ASK = [{"run_index": 1}, {"run_index": 2}]


def _until_it_ends(s, seconds=60):
    end = time.time() + seconds
    while W.status(s)["running"] and time.time() < end:
        time.sleep(.02)
    return W.status(s)


def test_two_starts_at_one_moment_are_one_search(tmp_path, monkeypatch):
    """The second comes in the middle of the first's looking round: it waits, and is refused."""
    path = _study(tmp_path)
    s, second, real, seen = S.load(path), [], loop.refuse_other, []

    def press():
        try:
            second.append(W.start(s, W.plan(s, ASK)))
        except W.WhyError as e:
            second.append(e.code)

    def looking(x):
        if not seen:
            seen.append(threading.Thread(target=press))
            seen[0].start()
            seen[0].join(1.0)
        return real(x)
    monkeypatch.setattr(loop, "refuse_other", looking)
    W.start(s, W.plan(s, ASK))
    seen[0].join(30)
    assert second == ["running"]
    assert W.stop(s) and _until_it_ends(s)["record"]["state"] == "stopped"


def test_a_stop_before_the_runs_are_ready_is_heard(tmp_path, monkeypatch):
    path = _study(tmp_path)
    s, real = S.load(path), recorded._next_number
    monkeypatch.setattr(recorded, "_next_number", lambda *a: [W.stop(s), real(*a)][1])          # (after the search looked, before the batch is a job)
    W.start(s, W.plan(s, ASK))
    assert _until_it_ends(s)["record"]["state"] == "stopped"
    assert not list(tmp_path.glob("stat/motor/why_*"))
    assert not [r for r in recorded._JOBS[recorded._key(s)].runs if r["state"] == "done"]


@pytest.mark.parametrize("how", ["round", "recording", "study-stop"])
def test_between_two_batches_the_study_is_held_and_a_stop_is_heard(tmp_path, monkeypatch, how):
    path = _study(tmp_path)
    s, real, said = S.load(path), recorded.run, []

    def then(*a, **kw):
        out = real(*a, **kw)
        if not said:                                        # the first batch ended, the second has not begun
            assert not recorded.running(s)
            try:
                if how == "round":
                    loop.run_round(S.load(path), manual={"sets": [{"kt": 7, "kp": 1, "mass": 2}]})
                elif how == "recording":
                    recorded._job(S.load(path), [recorded.Run("T1", {"kt": 1, "kp": 5, "mass": 2}, {}, {}, None, {})], False)
                else:
                    loop._STOP[loop._key(s)] = True         # (what loop.runner does when another program asks)
                said.append("done")
            except recorded.RecordError as e:
                said.append(e.code)
        return out
    monkeypatch.setattr(recorded, "run", then)
    if how == "recording":                                  # (what a recording needs is not what is asked here)
        monkeypatch.setattr(recorded, "refuse", lambda s, record=True: {"name": "", "file": "", "words": [], "pattern": ""})
    try:
        W.start(s, W.plan(s, ASK))
        now = _until_it_ends(s)
    finally:
        loop._STOP.pop(loop._key(s), None)
    assert said == ["done" if how == "study-stop" else "recording"]
    assert now["record"]["state"] == ("stopped" if how == "study-stop" else "done") and len(S.load(path).history) == 1


def test_another_program_is_kept_out_for_the_whole_search_and_its_stop_is_heard(tmp_path, monkeypatch):
    """The lock stays while no batch runs: another process sees who holds the study, and what it asks is done."""
    from svcore import study_lock
    path = _study(tmp_path)
    s, real, seen = S.load(path), recorded.run, []

    def then(*a, **kw):
        out = real(*a, **kw)
        if not seen:
            seen.append(study_lock.held(path) and study_lock.entered(path))
            seen.append(subprocess.run([sys.executable, "-c", "import sys; from svcore import study_lock as K; print(bool(K.ask_stop(sys.argv[1], now=True)))", path],
                                       capture_output=True, text=True, cwd=ROOT).stdout.strip())
            end = time.time() + 20
            while not loop._STOP.get(loop._key(s)) and time.time() < end:
                time.sleep(.05)
        return out
    monkeypatch.setattr(recorded, "run", then)
    W.start(s, W.plan(s, ASK))
    assert _until_it_ends(s)["record"]["state"] == "stopped" and seen == [True, "True"]
    assert not study_lock.held(path)


def test_a_paused_search_waits_and_hears_stop(tmp_path, monkeypatch):
    from svcore.launch import jobs
    monkeypatch.setattr(jobs, "folder", lambda: str(tmp_path / "running"))
    path = _study(tmp_path)
    s, real = S.load(path), recorded.run
    job = jobs.id_of(path) + jobs.BESIDE

    def paused(*a, **kw):
        jobs.change(job, {"paused": True})                  # (before the first run takes its turn)
        return real(*a, **kw)
    monkeypatch.setattr(recorded, "run", paused)
    W.start(s, W.plan(s, ASK))
    end = time.time() + 20
    while not recorded.running(s) and time.time() < end:
        time.sleep(.02)
    time.sleep(1.2)
    assert W.status(s)["running"] and W.status(s)["done"] == 0 and jobs.view()["running"][0]["state"] == "paused"
    assert W.stop(s) and _until_it_ends(s)["record"]["state"] == "stopped"


CUT = """
import os, sys
from svcore import recorded, study as S, which_input as W
from svcore.launch import jobs
jobs.folder = lambda: sys.argv[2]
real = recorded.run
recorded.run = lambda *a, **kw: [real(*a, **kw), os._exit(9)]
s = S.load(sys.argv[1])
W.run(s, W.plan(s, [{"run_index": 1}, {"run_index": 2}]))
"""


def test_a_search_that_was_cut_off_is_not_the_studys_end_and_leaves_nothing(tmp_path, monkeypatch):
    """Killed after its first batch: the user's command for a study's end does not run, its line goes, and the next search takes away
    what it left - never another study's of the same folder."""
    from svcore.launch import jobs, told
    path = _study(tmp_path)
    monkeypatch.setattr(jobs, "folder", lambda: str(tmp_path / "running"))
    assert subprocess.run([sys.executable, "-c", CUT, path, jobs.folder()], cwd=ROOT).returncode == 9
    line = jobs._file(jobs.id_of(path) + jobs.BESIDE)
    assert os.path.isfile(line) and (tmp_path / "stat/motor/why_1").is_dir()
    ran = []
    monkeypatch.setattr(told, "_say", ran.append)
    monkeypatch.setattr(jobs, "settings", lambda: {"cores": 4, "set": True, "tell": True, "command": "mail me"})
    monkeypatch.setattr(jobs, "UNSEEN_S", -1)
    was = json.loads(open(line).read())
    for left in (was, {**was, "ended_at": 1.0, "how": "died", "told": False}):                  # as it was cut off; as the version before wrote it
        with open(line, "w") as f:
            json.dump(left, f)
        got = jobs.view()
        assert not got["running"] and not got["ended"] and not ran and not os.path.exists(line)
    jobs.write({**was, "id": jobs.id_of(path)})                                                 # (a study's own rounds that died: told)
    assert jobs.view()["ended"] and len(ran) == 1
    jobs.remove(jobs.id_of(path))
    other = tmp_path / "stat" / "motor" / "why_7"
    (other / "run_1").mkdir(parents=True)
    (other / recorded.SEARCH).write_text(json.dumps({"study": "another.svstudy.json"}))
    r = W.run(S.load(path), W.plan(S.load(path), ASK))
    assert r["answer"]["named"] == ["kt"] and not (tmp_path / "stat/motor/why_1").exists() and (other / "run_1").is_dir()
    assert not [x for x in tmp_path.glob("stat/motor/why_*/" + recorded.SEARCH) if x.parent != other] and len([x for x in _folders(tmp_path) if "why_7" not in x]) == 2


def test_a_study_moved_during_the_search_says_so(tmp_path, monkeypatch):
    from app.main import app
    (tmp_path / "here").mkdir()
    path = _study(tmp_path / "here")
    s, real = S.load(path), recorded.run

    def then(*a, **kw):
        out = real(*a, **kw)
        if (tmp_path / "here").exists():
            (tmp_path / "here").rename(tmp_path / "there")
        return out
    monkeypatch.setattr(recorded, "run", then)
    W.start(s, W.plan(s, ASK))
    now = _until_it_ends(s)
    assert now["error"].startswith("The study's folder was moved, renamed or deleted while the search ran") and now["problem"]["code"] == "moved"
    with TestClient(app, base_url="http://127.0.0.1") as c:                 # (the page still asks by the old path)
        got = c.post("/api/sweeps/why/status", json={"study_path": path}).json()
    assert got["now"]["problem"]["args"] == {"path": path} and got["answers"] == []
    monkeypatch.setattr(recorded, "run", real)
    new = str(tmp_path / "there" / "motor.svstudy.json")
    W.run(S.load(new), W.plan(S.load(new), ASK))                            # what the first one left there goes
    assert len([x for x in (tmp_path / "there/stat/motor").glob("why_*/run_*")]) == 2


def test_the_command_line_and_the_page(tmp_path, capsys):
    path = _study(tmp_path)
    assert main(["study-why", path, "--runs", "1,2", "--plan", "--json"]) == 0
    got = json.loads(capsys.readouterr().out)["plan"]
    assert got["count"] == 8 and not got["refused"]
    assert main(["study-why", path, "--runs", "1,9", "--plan"]) == 1 and "no run 9" in capsys.readouterr().err
    assert main(["study-why", path, "--runs", "1,2", "--yes"]) == 0
    out = capsys.readouterr().out
    assert "kt did it: 98% of the difference" in out and "A with only kt changed" in out and "10 runs" in out
    assert main(["study-why", path, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["answers"][0]["answer"]["named"] == ["kt"]

    from app.main import app
    with TestClient(app, base_url="http://127.0.0.1") as c:
        sets = [{"kt": 1, "kp": 5, "mass": 2}, {"kt": 3, "kp": 6, "mass": 2.5}]
        got = c.post("/api/sweeps/why/plan", json={"study_path": path, "sets": sets}).json()
        assert got["count"] == 8 and got["outputs"] == ["miss"]
        same = c.post("/api/sweeps/why/plan", json={"study_path": path, "sets": [sets[0], sets[0]]}).json()
        assert same["error"]["code"] == "same_run"
        assert c.post("/api/sweeps/why/start", json={"study_path": path, "sets": sets}).status_code == 200
        end = time.time() + 60
        while (now := c.post("/api/sweeps/why/status", json={"study_path": path}).json())["now"]["running"] and time.time() < end:
            time.sleep(.2)
        assert now["now"]["done"] == now["now"]["count"] == 10
        assert now["answers"][0]["said"]["he"]["head"] == "\u2068kt\u2069 גרם לזה: 98% מההבדל"


def test_the_answer_goes_into_the_report(tmp_path):
    from test_report_sweep_part import _expand, _table_payload
    path = _study(tmp_path)
    W.run(S.load(path), W.plan(S.load(path), [{"run_index": 1}, {"run_index": 2}]))
    out, _ = _expand({"study": {"study_path": path, "labels": {}}})
    assert "Why are they different?" in out and "kt did it: 98% of the difference" in out
    he, _ = _expand({"study": {"study_path": path, "labels": {}}}, lang="he")
    assert "למה הן שונות?" in he and "גרם לזה" in he
    table, _ = _expand({"table": {**_table_payload(), "why": W.answers(S.load(path))}})       # a table's part takes what the page sends
    assert "kt did it" in table


def _study_of(tmp, body, rows, roles=None, goal="miss", sc=None):
    """A study whose program is `res = {...}` of its values `v`."""
    (tmp / "program.py").write_text('''
import csv, os, sys
a = sys.argv[1:]; out, per = a[0], a[1]
v = {a[i]: float(a[i + 1]) for i in range(2, len(a), 2)}
%s
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, "result_%%s.csv" %% per), "w", newline="") as f:
    w = csv.writer(f); w.writerow([*v, *res]); w.writerow([*v.values(), *res.values()])
''' % body)
    inputs = list(rows[0])
    st = {"version": 1, "name": "m", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": roles or {"miss": "output"},
                                                 "objective": {"expr": goal, "sense": "min"}}],
          "shared": [{"name": n} for n in inputs], "search": {"params": {n: {"text": "1:1:9"} for n in inputs}},
          "launcher": {"submit": [sys.executable, "program.py", "{{results_dir}}", "{{run_index}}", "{{param_pairs}}"], "submit_mode": "run",
                       "local_workers": 2, "workdir": {"folder": "{{study_dir}}"},
                       "results": {"dir": "{{study_dir}}/stat/{{study}}/round_{{round}}", "pattern": "*.csv", "clean": "ask"}}}
    if sc:
        st["start"] = {"grid": 2, "scenarios": {"T1": sc}, "pick": {"how": "all"}}
    p = tmp / "m.svstudy.json"
    p.write_text(json.dumps(st))
    loop.run_round(S.load(str(p)), manual={"sets": rows})
    return str(p)


TWO = [{"kt": 1, "kp": 5}, {"kt": 3, "kp": 6}]


def test_the_goal_is_its_expression_an_unknown_output_is_refused_and_an_empty_one_names_its_run(tmp_path):
    path = _study_of(tmp_path, 'res = {"miss": v["kt"], "fuel": v["kp"] * 10}', TWO, {"miss": "output", "fuel": "output"}, "miss * 2 + fuel * 3")
    s = S.load(path)
    p = W.plan(s, [{"run_index": 1}, {"run_index": 2}])
    assert p.output == "miss * 2 + fuel * 3" and p.values == {"a": 152, "b": 186} and p.outputs[0] == p.output and "fuel" in p.outputs
    r = W.run(s, p)
    assert r["answer"]["named"] == ["kp", "kt"] and r["answer"]["shares"][0]["share"] == pytest.approx(30 / 34)
    with pytest.raises(W.WhyError) as e:
        W.plan(S.load(path), [{"run_index": 1}, {"run_index": 2}], output="nosuch")
    assert e.value.code == "unknown_output" and "fuel" in str(e.value)


def test_a_run_without_a_value_is_named_before_anything_runs(tmp_path):
    path = _study_of(tmp_path, 'res = {"miss": v["kt"] if v["kt"] < 2 else float("nan")}', TWO)
    for ask in ({"runs": [{"run_index": 1}, {"run_index": 2}]}, {"sets": TWO}):
        with pytest.raises(W.WhyError) as e:
            W.plan(S.load(path), **ask)
        assert e.value.code == "no_result" and str(e.value).startswith("Run 2 has no miss")


def test_the_answer_says_whose_it_is_the_scenario_is_chosen_and_an_old_one_says_so(tmp_path):
    rows = [{"kt": 1, "kp": 5}, {"kt": 3, "kp": 6}]
    path = _study_of(tmp_path, 'res = {"miss": 10 + v["kt"] * (v["wind"] < 10) + (v["kp"] * 8 if v["wind"] == 10 else 0)}', rows,
                     {"miss": "output", "wind": "scenario"}, sc={"wind": [0, 10]})
    s = S.load(path)
    p = W.plan(s, sets=rows)
    got = W.shown(s, p)
    assert got["scenarios"] == [{"wind": 0}, {"wind": 10}] and got["a"]["scenario"] == {"wind": 10}          # where they differ most
    calm = W.plan(s, sets=rows, scenario={"wind": 0})
    assert calm.a.scenario == {"wind": 0} and calm.values == {"a": 11, "b": 13}
    r = W.run(s, calm)
    w = W.looked(S.load(path), r)["said"]
    assert w["en"]["whose"].startswith(f"A = run {calm.names['a']}, B = run {calm.names['b']} · miss · scenario wind 0 · 20")
    assert w["en"]["stale"] == "" and w["he"]["whose"].startswith("A = ריצה")
    f = tmp_path / "program.py"
    f.write_text(f.read_text().replace('10 + v["kt"]', '11 + v["kt"]'))
    old = W.looked(S.load(path), W.answers(S.load(path))[0])
    assert old["said"]["en"]["stale"].startswith("The program") and old["said"]["he"]["stale"]


def test_the_answer_is_older_than_a_changed_command_too(tmp_path):
    path = _study_of(tmp_path, 'res = {"miss": 10 * v["kt"] + v["kp"]}', TWO)
    r = W.run(S.load(path), W.plan(S.load(path), [{"run_index": 1}, {"run_index": 2}]))
    assert not W.stale(S.load(path), r)
    d = json.loads((tmp_path / "m.svstudy.json").read_text())
    d["launcher"]["submit"].insert(1, "-B")
    (tmp_path / "m.svstudy.json").write_text(json.dumps(d))
    assert W.stale(S.load(path), r)


def test_the_runs_take_their_turn_in_the_computers_shares(tmp_path, monkeypatch):
    """Two searches on a computer set to one core: one run at a time between them, each search a line in the running list."""
    from svcore.launch import jobs
    monkeypatch.setattr(jobs, "folder", lambda: str(tmp_path / "running"))
    monkeypatch.setattr(jobs, "settings", lambda: {"cores": 1, "set": True, "tell": False, "command": ""})
    seen = []
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
    paths = [_study(tmp_path / name, sleep=.3) for name in ("a", "b")]
    studies_ = [S.load(p) for p in paths]
    for s in studies_:
        W.start(s, W.plan(s, [{"run_index": 1}, {"run_index": 2}]))
    top = 0
    while any(W.status(s)["running"] for s in studies_):
        lines = jobs.view()["running"]
        top = max(top, sum(e.get("taken") or 0 for e in lines))
        seen += [e["action"] for e in lines]
        time.sleep(.05)
    assert top == 1 and seen.count("why") > 2
    assert not jobs.view()["running"] and not jobs.view()["ended"]
    assert [W.status(s)["record"]["state"] for s in studies_] == ["done", "done"]


def _folders(tmp_path):
    return sorted(str(f.relative_to(tmp_path / "stat" / "motor")) for f in (tmp_path / "stat" / "motor").glob("why_*/run_*") if f.is_dir())


def test_processes_of_a_random_program_with_other_seeds_in_a_and_b(tmp_path):
    path = _study_of(tmp_path, """import random
res = {"miss": 10 * v["kt"] + random.Random(repr(sorted(v.items()))).gauss(0, 1 if v["kt"] == 1 else 3)}""",
                     [{"kt": 1, "kp": 5, "seed": 1}, {"kt": 3, "kp": 6, "seed": 2}], {"miss": "output", "seed": "mc_seed"})
    d = json.loads((tmp_path / "m.svstudy.json").read_text())
    d["shared"] = [x for x in d["shared"] if x["name"] != "seed"]
    (tmp_path / "m.svstudy.json").write_text(json.dumps(d))
    s = S.load(path)
    p = W.plan(s, ASK)
    got = W.shown(s, p)
    assert [i["id"] for i in got["inputs"]] == ["kt", "kp", "chance"] and (got["count"], got["more"]) == (10, 62)
    r = W.run(s, p)
    assert r["answer"]["named"] == ["kt"] and 10 < r["ran"] <= 72
    he = W.looked(S.load(path), r)["said"]["he"]
    assert {"\u2068kp\u2069": "בתוך הפיזור"}.items() <= {x["label"]: x["text"] for x in he["shares"]}.items()


def test_only_the_two_proofs_stay_and_the_study_keeps_the_last_answers(tmp_path, monkeypatch):
    path = _study(tmp_path, rows=((1, 5, 2), (3, 6, 2.5), (1, 7, 2)))
    ask = lambda a, b: W.run(S.load(path), W.plan(S.load(path), [{"run_index": a}, {"run_index": b}]))
    r = ask(1, 2)
    assert len(_folders(tmp_path)) == 2 and all((tmp_path / x["folder"]).is_dir() for x in r["proofs"])
    old = [x["folder"] for x in r["proofs"]]
    r = ask(1, 2)                                            # asked again: the old proofs go with the old answer
    assert len(_folders(tmp_path)) == 2 and not any((tmp_path / x).exists() for x in old)
    monkeypatch.setattr(W, "KEPT", 1)
    ask(3, 2)
    assert len(W.answers(S.load(path))) == 1 and len(_folders(tmp_path)) == 2
    assert not (tmp_path / r["proofs"][0]["folder"]).exists()


def test_a_stopped_search_leaves_nothing(tmp_path):
    path = _study(tmp_path, sleep=.4)
    s = S.load(path)
    W.start(s, W.plan(s, [{"run_index": 1}, {"run_index": 2}]))
    time.sleep(.6)
    W.stop(s)
    while W.status(s)["running"]:
        time.sleep(.05)
    assert W.status(s)["record"]["state"] == "stopped" and not _folders(tmp_path)


def test_the_two_proofs_are_recorded_when_the_study_says_how(tmp_path):
    path = _study(tmp_path)
    d = json.loads((tmp_path / "motor.svstudy.json").read_text())
    d["launcher"]["record"] = {"name": "record", "value": 1}
    (tmp_path / "motor.svstudy.json").write_text(json.dumps(d))
    f = tmp_path / "program.py"
    f.write_text(f.read_text() + """
if pairs.get("record"):
    with open(os.path.join(out, "flight_%s.csv" % per), "w") as g: g.write("t,x\\n0,1\\n")
""")
    s = S.load(path)
    assert W.shown(s, W.plan(s, [{"run_index": 1}, {"run_index": 2}]))["count"] == 10
    r = W.run(s, W.plan(s, [{"run_index": 1}, {"run_index": 2}]))
    assert r["ran"] == 12 and all(p["files"] and (tmp_path / p["files"][0]["path"]).is_file() for p in r["proofs"])
    assert not S.load(path).extra.get("recordings") and len(_folders(tmp_path)) == 2


def test_the_next_round_is_numbered_above_the_searchs_runs(tmp_path):
    """B1: a program that keeps by its run number gave the next round the search's results."""
    path = _study(tmp_path, cache=True)
    W.run(S.load(path), W.plan(S.load(path), [{"run_index": 1}, {"run_index": 2}]))
    loop.run_round(S.load(path), manual={"sets": [{"kt": 7, "kp": 1, "mass": 2}, {"kt": 8, "kp": 1, "mass": 2}]})
    got = S.load(path).history[-1].proposals
    assert [S.run_index(p) for p in got] == [13, 14]
    said = [json.loads((tmp_path / f"cache_{S.run_index(p)}.json").read_text()) for p in got]
    assert said == [pytest.approx(72.001), pytest.approx(82.001)]
    s = S.load(path)
    s.extra["recordings"] = [{"id": "1/30", "run": 30}]
    s.history[-1].proposals[0].extra.pop("run_index")
    S.assign_run_indices(s)
    assert S.run_index(s.history[-1].proposals[0]) == 31


def _seeded(sigma, trial, lost=(), noise=lambda v: 1.0):
    """One search of a random program over 14 inputs, a gap of 1; lost: the (side, seed) checks that give nothing."""
    a, b = ({**x, "seed": 1} for x in _pair())
    d = W.design(a, b, seeds=("seed",), pool=(1, 2, 3))
    gone = {W.key(v) for side, k, v in d.checks if (side, k) in lost}

    def got(v):
        return W.Got(None, "x") if W.key(v) in gone else W.Got(v["p5"] + sigma * noise(v) * random.Random(f"{trial}{W.key(v)}").gauss(0, 1))
    return d, W.investigate(d, lambda vs: [got(v) for v in vs], got(a).value, got(b).value)


def _names(sigma, trials, **how):
    """(answers that name an input, those that name one that did nothing)"""
    named = [set(r["answer"]["named"]) for _d, r in (_seeded(sigma, t, **how) for t in range(trials)) if r["state"] == "done"]
    return sum(bool(n) for n in named), sum(bool(n - {"p5"}) for n in named)


@pytest.mark.parametrize("sigma", [.1, .15])
def test_a_seed_that_fails_on_each_side_is_replaced_and_the_wrong_names_stay_rare(sigma):
    answered, wrong = _names(sigma, 300, lost=(("a", 2), ("b", 1)))
    assert answered >= 270 and wrong <= .01 * answered


def test_under_three_seeds_that_gave_both_sides_nothing_is_said():
    d, r = _seeded(.1, 0, lost=(("a", 1), ("a", 2)))
    assert r["state"] == "done"                                                   # (more seeds were run instead)
    a, b = ({**x, "seed": 1} for x in _pair())
    r = W.investigate(W.design(a, b, seeds=("seed",), pool=(1, 2, 3)),
                      lambda vs: [W.Got(v["p5"] * 1.0) if v["seed"] == 1 else W.Got(None, "x") for v in vs], 0.0, 1.0)
    assert r["state"] == "cannot_tell" and r["few"]
    assert _said(d, r)["lines"] == ["Fewer than 3 seeds gave a result for both A and B."]


def test_a_program_that_does_not_repeat_itself_gets_no_name():
    """B3: a mixture that was off once would give its input the name."""
    a, b = _pair()
    d = W.design(a, b)
    off = W.key(d.mixtures[("p7", "a")])
    seen = []

    def value(v):
        seen.append(W.key(v))
        return 10.0 * v["p5"] + (10.0 if W.key(v) == off and seen.count(off) == 1 else 0.0)
    r = W.investigate(d, lambda vs: [W.Got(value(v)) for v in vs], 0.0, 10.0)
    assert r["state"] == "no_repeat" and r["answer"] is None
    assert _said(d, r)["head"] == "The program does not repeat itself"
    wrong = answered = 0
    for t in range(600):                                                          # 1 run in 50 off by the gap
        dice = random.Random(t)
        r = W.investigate(d, lambda vs: [W.Got(10.0 * v["p5"] + (10.0 * dice.choice((-1, 1)) if dice.random() < .02 else 0.0)) for v in vs], 0.0, 10.0)
        if r["state"] == "done" and r["answer"]["named"]:
            answered += 1
            wrong += bool(set(r["answer"]["named"]) - {"p5"})
    assert answered > 100 and wrong <= .01 * answered


def test_many_inputs_are_judged_by_the_scatter_of_all_mixtures_on_fresh_seeds():
    """At 10 % noise."""
    answered, wrong = _names(.1, 300)
    assert answered >= 270 and wrong <= .01 * answered
    d, r = _seeded(.1, 0)
    assert d.many and d.count() < r["ran"] <= d.count() + d.more()


@pytest.mark.parametrize("sigma,noise", [(.05, lambda v: 1 + 3 * v["p7"]), (.3, lambda v: float(v["p7"] != v["p5"]))], ids=["larger", "only there"])
def test_a_scatter_that_depends_on_an_input_names_no_other(sigma, noise):
    answered, wrong = _names(sigma, 500, noise=noise)
    assert answered >= 100 and wrong <= .01 * answered


def test_what_may_come_on_top_is_said_before_and_an_old_verdict_is_worked_out_once(tmp_path, monkeypatch, capsys):
    path = _study(tmp_path)
    s = S.load(path)
    assert W.shown(s, W.plan(s, [{"run_index": 1}, {"run_index": 2}]))["more"] == 6
    with monkeypatch.context() as m:                       # how long is said too, from how long the runs took: a busy computer's
        m.setattr(W.pace, "estimate", lambda *a: {"left_s": 7})          # runs are not the same from one time to the next
        assert main(["study-why", path, "--runs", "1,2", "--plan"]) == 0
    assert "8 runs, about 7 s, and up to about 6 more to check the answer" in capsys.readouterr().out
    W.run(s, W.plan(s, [{"run_index": 1}, {"run_index": 2}]))
    s = S.load(path)
    asked, real = [], W.plan
    monkeypatch.setattr(W, "plan", lambda *x, **kw: asked.append(1) or real(*x, **kw))
    W._STALE.clear()
    first = [W.looked(s, x) for x in W.answers(s) * 3]
    assert len(asked) == 1 and not any(x["stale"] for x in first)
    assert "files the program reads are not checked" in first[0]["said"]["en"]["whose"]
    assert "קבצים שהתוכנה קוראת לא נבדקו" in first[0]["said"]["he"]["whose"]
    with open(tmp_path / "program.py", "a") as f:
        f.write("\n# changed\n")
    assert W.looked(S.load(path), W.answers(s)[0])["stale"] and len(asked) == 2


def _uneven(k, trials, at_a, at_b, by="p1", skewed=False, seed_b=1, two=False):
    """[(verdict, names)] of searches of k inputs where p1 did it all (two: p0 and p1, only together), the scatter at_a without `by`'s B
    value and at_b with it."""
    names = [f"p{i}" for i in range(k)]
    a, b = {**{n: 0 for n in names}, "seed": 1}, {**{n: 1 for n in names}, "seed": seed_b}
    out = []
    for t in range(trials):
        def value(v):
            rng = random.Random(f"{t}{W.key(v)}")
            noise = (rng.lognormvariate(0, 1) - 1.6487) / 2.1612 if skewed else rng.gauss(0, 1)
            return float(v["p1"] * (v["p0"] if two else 1)) + (at_b if v[by] else at_a) * noise
        d = W.design(a, b, seeds=("seed",), pool=(1, 2, 3, 4))
        r = W.investigate(d, lambda vs: [W.Got(value(v)) for v in vs], value(a), value(b))
        assert r["ran"] <= d.count() + d.more()
        if r["state"] == "done":
            out.append((r["answer"]["verdict"], set(r["answer"]["named"])))
    return out


@pytest.mark.parametrize("k", [2, 4, 5])
def test_few_inputs_and_an_uneven_scatter_name_no_innocent(k):
    """2 % at one end and 20 % at the other: 3 seeds alone named an innocent in 3-5 % of the answers (ACCURACY row 13 has the rates)."""
    got = _uneven(k, 400, .02, .2)
    assert len(got) >= 300 and sum(x != ("one", {"p1"}) and x != ("part", {"p1"}) for x in got) <= 2


@pytest.mark.parametrize("k", [2, 9])
def test_the_seeds_of_a_and_b_differ_and_chance_gets_no_name(k):
    """Judged on one pair, with a skewed scatter: named in 3 % of the answers. From many inputs on it is as when the seeds are the same."""
    got = _uneven(k, 300, .1, .1, skewed=True, seed_b=2)
    assert len(got) >= 270 and all(names == {"p1"} for _v, names in got)


def test_the_one_that_did_it_is_never_said_not_to_be_there():
    """At 20 % scatter the floor was above what one input that did it all may measure: "No single input explains the difference"."""
    got = _uneven(9, 200, .2, .2)
    assert len(got) >= 40 and all(v in ("one", "part") for v, _names in got)


def test_several_at_once_is_said_only_beyond_the_scatter():
    x = {"output": "y", "inputs": [{"id": i, "label": i} for i in "xyzu"], "a": {}, "b": {}, "state": "done", "gap": 1, "random": True}
    r = R.answer([*"xyzu"], 1, {"x": (.1, .1), "y": (0, 0), "z": (0, 0), "u": (0, 0)}, .22, judged=[], noise=.3)
    assert r["verdict"] == "none" and not any("several at once" in t for t in W.said({**x, "answer": r})["lines"])
    assert any("several at once" in t for t in W.said({**x, "answer": {**r, "unexplained_noise": .1}})["lines"])
    # three that add up to the whole, each under what counts: not "only together"
    assert R.answer(["x", "y", "z"], 1, {n: (1 / 3, 1 / 3) for n in "xyz"}, .4)["verdict"] == "none"


def test_an_input_whose_runs_fail_on_most_seeds_gets_no_name():
    a, b = {"x": 0, "y": 0, "seed": 1}, {"x": 1, "y": 1, "seed": 1}
    d = W.design(a, b, seeds=("seed",), pool=(1, 2, 3, 4))
    r = W.investigate(d, lambda vs: [W.Got(None, "x") if v["x"] != v["y"] and v["seed"] > 1 else W.Got(1.0 * v["x"]) for v in vs], 0.0, 1.0)
    assert r["state"] == "cannot_tell" and _said(d, r)["lines"] == ["The runs that check an input gave a result on fewer than 3 seeds."]


def test_an_answer_of_an_older_version_still_reads_and_hebrew_joins_its_words():
    """As 1.65.1's branch and 08eefd548 kept them: chance named, a run far off, no `gate`."""
    inputs = [{"id": "p1", "label": "p1"}, {"id": "chance", "label": "chance", "chance": True}, {"id": "m", "label": "מסה"}]
    x = {"output": "y", "inputs": inputs, "a": {"value": 0.0}, "b": {"value": 1.0}, "random": True, "gap": 1.0, "sigma": .2}
    share = {"share": .5, "from_a": .1, "from_b": .9}
    old = {**x, "state": "done", "answer": {"verdict": "together", "named": ["p1", "chance"], "sides": [], "unexplained": 0.0, "floor": .22, "unexplained_noise": .1,
                                           "shares": [{"input": i, **share} for i in ("p1", "chance")]}}
    assert W.said(old)["head"] == "p1 and chance matter, but only together"
    assert W.said(old, "he")["head"] == "\u2068p1\u2069 ומקריות משפיעים, אבל רק יחד"
    old["answer"]["named"] = ["p1", "m"]
    assert W.said(old, "he")["head"] == "\u2068p1\u2069 ו\u2068מסה\u2069 משפיעים, אבל רק יחד"
    old["answer"]["named"] = ["m", "p1"]
    assert W.said(old, "he")["head"] == "\u2068מסה\u2069 ו-\u2068p1\u2069 משפיעים, אבל רק יחד"
    assert W.said({**x, "state": "cannot_tell", "wild": .3})["lines"] == ["Single runs land too far off from seed to seed to name an input."]
    assert "under 9.5×" in W.said({**x, "state": "cannot_tell"})["lines"][0]


def _shared(shares, k, trials, noise, start=0):
    """[(the answer, its lines)] of searches of k inputs, the first of which made these parts of the difference, each run off by noise(rng)."""
    names = [f"p{i}" for i in range(k)]
    a, b = {**{n: 0 for n in names}, "seed": 1}, {**{n: 1 for n in names}, "seed": 1}
    out = []
    for t in range(start, start + trials):
        def value(v):
            return sum(part * v[n] for n, part in zip(names, shares)) + noise(random.Random(f"{t}{W.key(v)}"))
        d = W.design(a, b, seeds=("seed",), pool=(1, 2, 3, 4))
        r = W.investigate(d, lambda vs: [W.Got(value(v)) for v in vs], value(a), value(b))
        assert r["ran"] <= d.count() + d.more()
        if r["state"] == "done":
            out.append((r["answer"], _said(d, r)["lines"]))
    return out


def test_what_ran_once_and_could_undo_the_sentence_is_looked_at_again():
    """55/25/20 of 6 inputs at 15 %: "No single input explains the difference" was said in 12 % of the answers."""
    got = _shared((.55, .25, .2), 6, 300, lambda r: r.gauss(0, .15))
    assert len(got) >= 80 and sum(x["verdict"] == "none" for x, _l in got) <= 1
    # by order, not by luck: p1's two first runs hide it, and p0's 40 % would have been "the largest part"
    names = [f"p{i}" for i in range(6)]
    a, b = {**{n: 0 for n in names}, "seed": 1}, {**{n: 1 for n in names}, "seed": 1}
    d = W.design(a, b, seeds=("seed",), pool=(1, 2, 3, 4))
    hide = {W.key(d.mixtures[("p1", "a")]): -.4, W.key(d.mixtures[("p1", "b")]): .4}

    def value(v):
        return .4 * v["p0"] + .6 * v["p1"] + hide.get(W.key(v), 0) + random.Random(W.key(v)).gauss(0, .13)
    r = W.investigate(d, lambda vs: [W.Got(value(v)) for v in vs], value(a), value(b))
    assert r["state"] == "done" and set(r["answer"]["named"]) == {"p0", "p1"}


def test_could_undo_names_who_is_not_known_well_enough():
    def of(verdict, named, **shares):
        return R._could_undo({"verdict": verdict, "named": named, "shares": [{"input": k, "share": abs(v), **({"loose": True} if v < 0 else {})} for k, v in shares.items()]}, .3, .1)
    assert of("none", [], x=.45, y=-.25, z=-.1) == (["y"], ["x"])                 # (.5 is half: both could have made it)
    assert of("part", ["x"], x=.45, y=-.1, z=.3) == ([], [])
    assert of("part", ["x"], x=.35, y=-.1, z=.3) == (["y"], ["z"])
    assert of("several", ["x", "y"], x=.6, y=.25, z=-.05, u=.1) == (["z"], [])


def test_a_scatter_that_jumps_is_not_believed_after_few_seeds():
    """3 runs in 10 higher by 50-60 %: after 3 seeds of 2 inputs, 5 % and more of the answers named the one that did nothing."""
    got = _shared((1.0,), 2, 900, lambda r: (.6 if r.random() < .3 else 0) + r.gauss(0, .005))
    assert 20 <= len(got) and sum(x["named"] != ["p0"] for x, _l in got) <= 1
    # what is answered at an early look is known well
    a, b = {"x": 0, "y": 0, "seed": 1}, {"x": 1, "y": 1, "seed": 1}
    d = W.design(a, b, seeds=("seed",), pool=(1, 2, 3, 4))
    for sigma, most in ((.02, 5), (.05, 8), (.15, 11)):
        r = W.investigate(d, lambda vs: [W.Got(v["x"] + random.Random(W.key(v)).gauss(0, sigma)) for v in vs], None, None)
        assert r["seeds_run"] <= most and r["answer"]["known"] <= dict(zip(R.LOOKS, R.KNOWN))[r["seeds_run"]]


def test_a_small_effect_is_not_named_at_an_early_look():
    """Few answers are given early at a wide scatter, and those are the lucky ones: 2 of 115 of them named one that did nothing."""
    a, b = {"x": 0, "y": 0, "z": 0, "seed": 1}, {"x": 1, "y": 1, "z": 1, "seed": 1}
    d = W.design(a, b, seeds=("seed",), pool=(1, 2, 3, 4))

    def look(small):
        r = W.investigate(d, lambda vs: [W.Got((1 - small) * v["x"] + small * v["y"] + random.Random(W.key(v)).gauss(0, .01)) for v in vs], None, None)
        return r["seeds_run"], r["answer"]["named"]
    assert look(.2) == (11, ["x", "y"]) and look(.35) == (5, ["x", "y"]) and look(.05) == (5, ["x"])


def test_not_explained_is_a_fact_only_beyond_the_scatter():
    """It was said ("Not explained by one input alone: 9%") in a quarter to a half of the answers in which one input did it all."""
    got = _shared((1.0,), 6, 150, lambda r: r.gauss(0, .08))
    assert len(got) >= 100 and sum(any(t.startswith("Not explained by one") for t in lines) for _x, lines in got) <= 2
    got = _shared((.7,), 2, 20, lambda r: r.gauss(0, .01))                       # (nothing else: 100 % of what there is)
    assert not any("Not explained" in t for _x, lines in got for t in lines)
    x = {"output": "y", "inputs": [{"id": "x", "label": "x"}, {"id": "y", "label": "y"}], "a": {}, "b": {}, "state": "done", "gap": 1, "random": True}
    r = R.answer(["x", "y"], 1, {"x": (.7, .7), "y": (0, 0)}, .22, noise=.05)
    assert "Not explained by one input alone: 30%" in W.said({**x, "answer": r})["lines"]


def test_one_that_works_the_other_way_is_said_with_how_well_it_is_known():
    """140/-40: "p0 did it: 133 % of the difference" and nothing more, in one answer of ten."""
    got = _shared((1.4, -.4), 3, 80, lambda r: r.gauss(0, .15))
    assert len(got) >= 70 and sum(any(t.startswith("p1 ") and "the other way: -" in t and "known" in t and "±" in t for t in lines) for _x, lines in got) >= 76
    got = _shared((1.4, -.4), 9, 120, lambda r: r.gauss(0, .15))                  # of many, one that ran once: how much could be hidden there
    assert len(got) >= 50 and all(any(t.startswith("p1 ") for t in lines) or any("either way, could be hidden" in t for t in lines) for _x, lines in got)
    x = {"output": "y", "inputs": [{"id": "x", "label": "x"}, {"id": "y", "label": "y"}], "a": {}, "b": {}, "state": "done", "gap": 1, "random": True}
    r = {**R.answer(["x", "y"], 1, {"x": (1.3, 1.3), "y": (-.3, -.3)}, .35), "known": .35}
    assert "y seems to work the other way: -30%, but it is known only to ±35%" in W.said({**x, "answer": r})["lines"]
    assert any(t.startswith("נראה ש-\u2068y\u2069 פועל בכיוון ההפוך") for t in W.said({**x, "answer": r}, "he")["lines"])
    one = {**R.answer(["x", "y"], 1, {"x": (1, 1), "y": (.1, .1)}, .3, judged=["x"]), "known": .3, "hidden": .4}
    assert "Within the scatter: y, which was run once. An effect of up to about 40% of the difference, either way, could be hidden in it." in W.said({**x, "answer": one})["lines"]


def _plain(f, k, lost=()):
    """A program with no seed: f, some of its mixtures giving nothing. (its result, its words)"""
    n = [f"p{i}" for i in range(k)]
    a, b = dict.fromkeys(n, 0), dict.fromkeys(n, 1)
    d = W.design(a, b)
    keys = [W.key(d.mixtures[x]) for x in lost]
    r = W.investigate(d, lambda vs: [W.Got(None, "diverged") if W.key(v) in keys else W.Got(1.0 * f(v)) for v in vs], 1.0 * f(a), 1.0 * f(b))
    return r, _said(d, r)


def test_only_together_is_said_of_those_that_made_nothing_by_themselves():
    r, w = _plain(lambda v: 7 * v["p0"] * v["p1"] + 3 * v["p2"], 3)
    assert w["head"] in ("p0 and p1 matter, but only together", "p1 and p0 matter, but only together") and "p2: 30% by itself" in w["lines"]
    assert r["answer"]["verdict"] == "together" and set(r["answer"]["named"]) == {"p0", "p1", "p2"}
    _r, w = _plain(lambda v: 2 * v["p0"] + 2 * v["p1"] + 4 * v["p0"] * v["p1"] + 2 * v["p2"], 3)
    assert w["head"] == "p0 and p1 matter, together and also each by itself" and "p2: 20% by itself" in w["lines"]
    _r, w = _plain(lambda v: 2 * v["p0"] + 8 * v["p0"] * v["p1"], 4)                       # one of the two also by itself
    assert w["head"] == "p1 matters, but only together with others" and "p0: also by itself, 20% when only it changes in A" in w["lines"]
    _r, w = _plain(lambda v: max(v["p0"], v["p1"] * v["p2"]), 4)
    assert w["head"] == "p0 is enough by itself. Others make the difference without it too: which ones is not known"
    _r, w = _plain(lambda v: 9 * v["p0"] + 9 * v["p1"] - 8 * v["p2"], 3)                  # they add up to it: nothing is together
    assert w["head"] == "p0 and p1 did it" and "p2 works the other way: -80%" in w["lines"]
    # beside a scatter: "only" when it is known that they made nothing alone, and "by itself" when it is known to add
    for noise, words in ((.01, "matter, but only together"), (.12, "matter together")):
        names = ["p0", "p1", "p2"]
        a, b = {**dict.fromkeys(names, 0), "seed": 1}, {**dict.fromkeys(names, 1), "seed": 1}
        d = W.design(a, b, seeds=("seed",), pool=(1, 2, 3))
        r = W.investigate(d, lambda vs: [W.Got(.7 * v["p0"] * v["p1"] + .3 * v["p2"] + random.Random(W.key(v)).gauss(0, noise)) for v in vs], None, None)
        assert _said(d, r)["head"].endswith(words) and "p2" not in _said(d, r)["head"]


def test_an_input_that_could_not_be_tried_stops_a_sentence_it_could_make_false():
    r, w = _plain(lambda v: v["p1"], 4, [("p1", "a"), ("p1", "b")])
    assert r["state"] == "cannot_tell" and r["untried"] == ["p1"] and not r["answer"]["named"]
    assert w["head"] == "Cannot tell: p1 could not be tried" and not any("several at once" in t for t in w["lines"]) and "2 mixtures gave no result" in w["lines"]
    r, w = _plain(lambda v: .6 * v["p0"] + .4 * v["p1"], 4, [("p0", "a"), ("p0", "b")])
    assert w["head"] == "Cannot tell: p0 could not be tried" and "What is known: p1: 40%" in w["lines"]
    # the smaller one untried: the sentence stands
    r, w = _plain(lambda v: .6 * v["p0"] + .4 * v["p1"], 4, [("p1", "a"), ("p1", "b")])
    assert r["state"] == "done" and w["head"] == "p0 did it: 60% of the difference" and "Not explained by what could be tried: 40%" in w["lines"]
    r, w = _plain(lambda v: 1.4 * v["p0"] - .4 * v["p1"], 4, [("p1", "a"), ("p1", "b")])
    assert "p1 was not tried - both its mixtures gave no result - and may work the other way, by about 40%" in w["lines"]
    # one side of each of two that are each enough: from the side that is left neither did anything
    r, w = _plain(lambda v: max(v["p0"], v["p1"]), 3, [("p0", "a"), ("p1", "a")])
    assert w["head"] == "Cannot tell: p0 and p1 could be tried from one side only"
    _r, w = _plain(lambda v: v["p0"], 3, [("p2", "a")])
    assert w["head"] == "p0 did it: 100% of the difference" and "1 mixture gave no result" in w["lines"]


def test_a_random_program_tries_it_on_the_other_seeds_first():
    a, b = {**dict.fromkeys(NAMES[:4], 0), "seed": 1}, {**dict.fromkeys(NAMES[:4], 1), "seed": 1}
    d = W.design(a, b, seeds=("seed",), pool=(1, 2, 3))

    def search(lost):
        return W.investigate(d, lambda vs: [W.Got(None, "x") if lost(v) and v["p1"] != v["p0"] == v["p2"] == v["p3"] else W.Got(v["p1"] + random.Random(W.key(v)).gauss(0, .02)) for v in vs], None, None)
    r = search(lambda v: v["seed"] == 1)
    assert r["answer"]["named"] == ["p1"]
    r = search(lambda v: True)
    assert r["state"] == "cannot_tell" and r["untried"] == ["p1"] and r["ran"] <= d.count() + d.more()
    # two seeds of five that fail are not the end of it
    r = search(lambda v: v["seed"] in (1, 2, 3))
    assert r["answer"]["named"] == ["p1"] and r["seeds_run"] == 8


def test_how_much_is_hidden_is_said_only_of_what_was_tried_from_both_sides():
    x = {"output": "y", "inputs": [{"id": i, "label": i} for i in "xyz"], "a": {}, "b": {}, "state": "done", "gap": 1, "random": True}
    r = {**R.answer([*"xyz"], 1, {"x": (1, 1), "y": (0, 0), "z": (0, None)}, .2, judged=["x"]), "known": .2, "hidden": .36}
    w = W.said({**x, "answer": r})
    assert any(t.startswith("Within the scatter: y, which was run once.") for t in w["lines"])
    assert {s["label"]: s["text"] for s in w["shares"]} == {"x": "100%", "y": "within the scatter", "z": "one side only"}


def test_small_leftovers_are_no_finding_and_cannot_tell_says_what_to_do():
    x = {"output": "y", "inputs": [{"id": "x", "label": "x"}], "a": {}, "b": {}, "state": "done", "gap": 1, "random": True}
    r = {**R.answer(["x"], 1, {"x": (.94, .94)}, .15, noise=.001), "known": .1}
    assert not any("Not explained" in t for t in W.said({**x, "answer": r})["lines"])          # (rounded results: the scatter looks smaller than it is)
    lines = W.said({**x, "state": "cannot_tell", "answer": None, "off": .53, "seeds_run": 11, "sigma": .3})["lines"]
    assert lines == ["On 11 seeds an effect is still known only to ±53% of the difference: too little to name an input.", "Ask about two runs that differ more."]


def test_who_needs_another_is_not_left_without_looking_for_it():
    """p0 only with p1, whose first runs hid it: "within the scatter ... up to about 30% could be hidden", though it made all of it with p0."""
    names = [f"p{i}" for i in range(6)]
    a, b = {**dict.fromkeys(names, 0), "seed": 1}, {**dict.fromkeys(names, 1), "seed": 1}
    d = W.design(a, b, seeds=("seed",), pool=(1, 2, 3))
    hide = W.key(d.mixtures[("p1", "b")])
    r = W.investigate(d, lambda vs: [W.Got(v["p0"] * v["p1"] + .9 * (W.key(v) == hide) + random.Random(W.key(v)).gauss(0, .03)) for v in vs], None, None)
    assert set(r["answer"]["named"]) == {"p0", "p1"} and r["ran"] <= d.count() + d.more()


def test_two_ends_far_apart_that_may_be_one_are_not_said_to_be_one_part():
    def of(a, b, verdict="part"):
        return R._torn({"verdict": verdict, "named": ["x"], "shares": [{"input": "x", "share": (a + b) / 2, "from_a": a, "from_b": b}]}, .38)
    assert of(.65, .2) and not of(.45, .3) and not of(1.0, .55, "one") and not of(.65, .2, "several")


def _tool():
    sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "tools"))
    import accuracy
    return accuracy


@pytest.mark.parametrize("k,least", [(2, 10), (3, 700)])
def test_every_way_of_being_half_tried_gives_a_sentence_true_of_every_program_it_fits(k, least):
    """Each input tried from both sides, from A's, from B's or not at all, in every shape and whoever plays which part, with no scatter: the
    words of both languages never fail, and no sentence is false of a program that would have given the same runs (ACCURACY row 13)."""
    seen, answered, bad = _tool().worlds(k)
    assert not bad, bad[:3]
    assert seen >= 30 and answered >= least                                      # (and not by always saying "cannot tell")


def test_what_was_tried_from_one_side_is_not_named_beside_another_such():
    r, w = _plain(lambda v: 7 * v["p0"] * v["p1"] + 3 * v["p2"], 3, [("p0", "a"), ("p1", "b")])
    assert r["state"] == "cannot_tell" and w["head"] == "Cannot tell: p0 and p1 could be tried from one side only" and "What is known: p0: 70% when only it is put back in B · p2: 30%" in w["lines"]
    _r, w = _plain(lambda v: v["p0"] * v["p1"], 2, [("p0", "a"), ("p1", "b")])
    assert w["head"] == "Cannot tell: p0 and p1 could be tried from one side only"
    r, w = _plain(lambda v: max(v["p0"], v["p1"]), 3, [("p0", "a"), ("p1", "a"), ("p2", "a"), ("p2", "b")])
    assert w["head"].startswith("Cannot tell: ") and "p0" in w["head"]
    _r, w = _plain(lambda v: v["p0"], 3, [("p1", "a")])                             # one alone, that did nothing: the sentence stands
    assert w["head"] == "p0 did it: 100% of the difference"


def test_enough_is_nearly_all_of_the_difference_by_itself():
    r, w = _plain(lambda v: 6 * v["p0"] + 6 * v["p1"] - 4 * v["p0"] * v["p1"] + 2 * v["p2"], 3)
    assert r["answer"]["verdict"] == "together" and w["head"] == "p0 and p1 matter, together and also each by itself"
    assert "p0: 60% when only it changes in A, 20% when only it is put back in B" in w["lines"] and "p2: 20% by itself" in w["lines"]
    assert _plain(lambda v: .75 * v["p0"] + .75 * v["p1"] - .5 * v["p0"] * v["p1"], 2)[1]["head"] == "p0 and p1 matter, together and also each by itself"
    assert _plain(lambda v: max(v["p0"], v["p1"]), 3)[1]["head"] == "p0 or p1: either one is enough"
    # beside a scatter it has to be known
    ends = {"x": (.95, .05), "y": (.95, .05)}
    assert R.answer(["x", "y"], 1, ends, .15, off=.1)["verdict"] == "either" and R.answer(["x", "y"], 1, ends, .3, off=.3)["verdict"] == "together"


def test_each_reason_of_cannot_tell_has_its_own_head():
    x = {"output": "y", "inputs": [], "a": {}, "b": {}, "state": "cannot_tell", "answer": None, "sigma": .1, "gap": 1}
    few, lost, crowd, small = ({**x, "few": True}, {**x, "lost": True}, {**x, "crowd": 7}, {**x, "gate": 3})
    assert [W.said(y)["head"] for y in (few, lost, crowd, small)] == [
        "Cannot tell: too few of the runs gave a result", "Cannot tell: too few of the runs gave a result", "Cannot tell: too many inputs stand out from the scatter",
        "Cannot tell: the difference is too small beside the scatter between seeds"]
    assert [W.said(y, "he")["head"] for y in (few, lost, crowd)] == ["אי אפשר לדעת: מעט מדי ריצות נתנו תוצאה"] * 2 + ["אי אפשר לדעת: יותר מדי קלטים בולטים מעל הפיזור"]


def test_one_part_is_not_said_of_two_ends_that_may_be_apart():
    """p0 is enough by itself; at 20 % scatter its ends came out 0.89 and 0.17, and "The largest part is p0: 53%" was said."""
    names = ["p0", "p1", "p2"]
    a, b = {**dict.fromkeys(names, 0), "seed": 1}, {**dict.fromkeys(names, 1), "seed": 1}
    d = W.design(a, b, seeds=("seed",), pool=(1, 2, 3, 4))
    r = W.investigate(d, lambda vs: [W.Got(float(max(v["p0"], v["p1"] * v["p2"])) + random.Random(hash((568, *v.values()))).gauss(0, .2)) for v in vs], None, None)
    assert r["state"] == "cannot_tell" and r["answer"] is None


def test_partly_known_is_said_as_such():
    """Several matter, and how much they depend on each other is not known: no "did it", and a third that was not named is not denied."""
    x = {"output": "y", "inputs": [{"id": i, "label": i} for i in "xy"], "a": {}, "b": {}, "state": "done", "gap": 1, "random": True}
    r = R.answer(["x", "y"], 1, {"x": (.45, .55), "y": (.45, .55)}, .3, off=.3)
    assert r["verdict"] == "several" and R._partly(r, .3) and not R._partly(r, .1) and not R._partly({**r, "verdict": "one"}, .3)
    r = {**r, "known": .3, "partly": True}
    assert W.said({**x, "answer": r})["head"] == "x and y matter. How much they depend on each other is not known"
    three = {**x, "inputs": [{"id": i, "label": i} for i in "xyz"], "answer": r}
    assert W.said(three)["head"] == "x and y matter. How much they depend on each other, and whether others matter too, is not known"
    assert W.said(three, "he")["head"].endswith(" משפיעים. לא ידוע כמה הם תלויים זה בזה, וגם לא אם אחרים משפיעים")
    names = ["p0", "p1", "p2"]                                                    # and a search says it
    a, b = {**dict.fromkeys(names, 0), "seed": 1}, {**dict.fromkeys(names, 1), "seed": 1}
    d = W.design(a, b, seeds=("seed",), pool=(1, 2, 3))
    r = W.investigate(d, lambda vs: [W.Got(.6 * v["p0"] + .4 * v["p1"] + random.Random(hash((4, *v.values()))).gauss(0, .19)) for v in vs], None, None)
    assert r["answer"]["partly"] and _said(d, r)["head"].startswith(("p0 and p1 matter. How much", "p1 and p0 matter. How much"))


def test_the_ends_agree_when_only_the_sign_of_nothing_differs():
    """-0.01 from one end and 0.25 from the other, at a scatter where that is nothing: it was "together with others"."""
    r = R.answer(["x", "y"], 1, {"x": (.78, 1.0), "y": (-.01, .25)}, .23, off=.23)
    assert r["verdict"] == "one" and r["named"] == ["x"]
    assert R.answer(["x", "y"], 1, {"x": (.9, .9), "y": (-.15, .15)}, .1)["sides"] == ["y"]


def test_half_or_more_from_both_ends_is_named_whatever_the_others_did():
    r, w = _plain(lambda v: .6 * v["p0"] + .4 * v["p1"], 3, [("p1", "a"), ("p1", "b"), ("p2", "a")])
    assert r["state"] == "done" and w["head"] in ("p0 did it: 60% of the difference", "p0 made 60% of the difference, but p1 could not be tried, and p2 from one side only")
    r, w = _plain(lambda v: .5 * v["p0"] + .5 * v["p1"], 3, [("p1", "a")])
    assert r["state"] == "done" and r["answer"]["named"][0] == "p0"
    r, w = _plain(lambda v: .5 * v["p0"] + .5 * v["p1"], 3, [("p1", "a"), ("p1", "b")])
    assert r["answer"]["named"] == ["p0"] and w["head"] == "p0 made 50% of the difference, but p1 could not be tried"
    assert "Not tried: p1 - both its mixtures gave no result" in w["lines"]


def test_the_words_that_are_shown_are_what_is_judged():
    """The walk (above) reads the sentences: numbers of the wrong end, doubled, a name dropped, one side told as both - each is seen."""
    A = _tool()

    def read(f, k, lost=(), change=lambda t: t, he=lambda t: t):
        n = [f"p{i}" for i in range(k)]
        a, b = dict.fromkeys(n, 0), dict.fromkeys(n, 1)
        d = W.design(a, b)
        keys = [W.key(d.mixtures[x]) for x in lost]
        r = W.investigate(d, lambda vs: [W.Got(None, "x") if W.key(v) in keys else W.Got(1.0 * f(v)) for v in vs], 0.0, 1.0)
        x = {"output": "y", "inputs": [i.said() for i in d.inputs], "a": {}, "b": {}, **r}
        true = {i: (f({**a, i: 1}), 1 - f({**b, i: 0})) for i in n}
        seen = {i: tuple(None if (i, side) in lost else v for side, v in zip("ab", true[i])) for i in n}
        en, heb = W.said(x), W.said(x, "he")
        return A.misread({**en, "head": change(en["head"]), "lines": [change(t) for t in en["lines"]]}, {**heb, "head": he(heb["head"]), "lines": [he(t) for t in heb["lines"]]}, true, seen)
    j7 = lambda v: .7 * v["p0"] * v["p1"] + .3 * v["p2"]                         # noqa: E731
    both = [("p0", "a"), ("p1", "b")]
    assert read(j7, 3) == read(j7, 3, both) == ""
    assert "not true" in read(j7, 3, change=lambda t: t.replace("0% when only it changes in A, 70%", "70% when only it changes in A, 0%"))
    assert "not true" in read(j7, 3, change=lambda t: t.replace("p2: 30%", "p2: 60%"))
    assert "not true" in read(j7, 3, both, change=lambda t: t.replace("p0: 70% when only it is put back in B", "p0: 70%"))
    assert "not known what it says" in read(j7, 3, change=lambda t: t.replace("matter", "count"))
    three = lambda v: .55 * v["p0"] + .25 * v["p1"] + .2 * v["p2"]                # noqa: E731
    drop = lambda t: t.replace("p0, p1 and p2 did it", "p0 and p1 did it").replace(" · p2: 20%", "")          # noqa: E731
    assert read(three, 3) == "" and read(three, 3, change=drop) == "says nothing of p2"
    assert "Hebrew" in read(three, 3, he=lambda t: t.replace("20", "25"))


def test_hebrew_says_which_run_gave_a_result():
    _r, w = _plain(lambda v: v["p0"], 3, [("p1", "a")])
    assert "p1: one of its two mixtures gave no result, so it is judged from one side" in w["lines"]
    assert W.WORDS["he"]["one_side"].startswith("רק אחת משתי ההרצות של {x} נתנה תוצאה")
    assert W.WORDS["he"]["either_one"] == "{x} מספיק לבדו. ההבדל נוצר גם בלעדיו, ולא ידוע ממי"


def test_an_answer_with_nothing_named_is_read_by_the_page_the_command_and_the_report(tmp_path, capsys):
    """Either of two is enough, one of them lost a side and the third both: kept on the study, and then every reader of it failed."""
    from app.main import app
    from test_report_sweep_part import _expand
    path = _study_of(tmp_path, """res = {"miss": 10.0 * max(v["kt"] == 3, v["kp"] == 6)}
if [v["kt"], v["kp"], v["m"]] in ([1, 5, 9], [3, 6, 2], [1, 6, 9]): sys.exit("diverged")""", [{"kt": 1, "kp": 5, "m": 2}, {"kt": 3, "kp": 6, "m": 9}])
    r = W.run(S.load(path), W.plan(S.load(path), ASK))
    assert r["state"] == "cannot_tell" and r["untried"]
    with TestClient(app, base_url="http://127.0.0.1") as c:
        got = c.post("/api/sweeps/why/status", json={"study_path": path})
        assert got.status_code == 200 and got.json()["answers"][0]["said"]["he"]["head"].startswith("אי אפשר לדעת: ")
    assert main(["study-why", path]) == 0 and "Cannot tell: " in capsys.readouterr().out
    assert "Cannot tell: " in _expand({"study": {"study_path": path, "labels": {}}})[0]
