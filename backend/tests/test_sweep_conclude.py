"""SF-8: what a table says in a few sentences (svcore/sweep/conclude.py) - right on tables of known truth, silent on noise
(the false-claim check, a small part of docs/dev/reviews/sf/expert/check.py), on what counts only, the same on the page,
the command line and a study's ranking."""
import importlib.util
import json
import os
import re
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from svcore import study as studies
from svcore import sweep
from svcore.sweep import auto, conclude, conclusion
from svcore.sweep.grid import Grid

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location("expert_check", os.path.join(ROOT, "docs", "dev", "reviews", "sf", "expert", "check.py"))
assert spec is not None and spec.loader is not None
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


def codes(d, g, holds=None):
    return [x["code"] for x in conclude.read(d, g, np.ones(len(d), bool) if holds is None else holds, "miss")]


def ask(df, params, conditions=(), direction="min", **more):
    q = {"roles": {**{c: "param" for c in params}, **{c: "output" for c in df.columns if c not in params}},
         "goal": {"column": "miss", "direction": direction}, "conditions": list(conditions), **more}
    p = sweep.prepare(df, q)
    a = sweep.answer(p, q)
    return p, a, q


def test_each_known_table_says_its_truth():
    assert codes(*check.clear()) == []
    assert codes(*check.edge()) == ["edge_high"] and codes(*check.together()) == ["together"]
    assert codes(*check.idle()) == ["idle"] and codes(*check.few()) == ["few"]
    d, g = check.idle()
    x = conclude.read(d, g, np.ones(len(d), bool), "miss")[0]
    assert x["args"]["input"] == "mass" and x["args"]["most"] == pytest.approx(.0015)
    assert x["text"] == "mass hardly changes miss (at most 0.0015) between 100 and 400: keep one value and save runs."
    d, g = check.edge()
    assert codes(d.assign(delay=d["delay"].map(lambda v: "abcdefg"[int(v) - 1])), g)[0] == "edge_high"          # words beside numbers
    # every one of a few choices tried is all there is: not "too few"
    assert codes(pd.DataFrame({"mode": ["a", "b", "c"]}), np.array([3., 1., 2.])) == []


@pytest.mark.parametrize("name,make", check.NOISE)
def test_noise_is_never_read_as_a_finding(name, make):
    said = [codes(*make(s)) for s in range(40)]
    assert {c for x in said for c in x} <= {"chance"}
    if name not in ("one input, 20", "sampled 60x3"):         # (too few steps to say it)
        assert sum(x == ["chance"] for x in said) >= 28


def test_what_is_said_of_smooth_functions_is_nearly_always_true():
    got = [x for limit in (0, .3) for noise in (0, .2) for k, sizes in ((2, (5, 10)), (3, (4, 6))) for s in range(25)
           for x in check.judged(s, k, sizes, .6, noise, limit)]
    assert len(got) > 80 and sum(not ok for _, ok in got) <= .06 * len(got)
    assert not [c for c, _ in got if c in ("chance", "few")]


def test_a_cut_only_where_it_separates():
    d, g = check.clear()
    x = conclude.split(Grid(None, d), (d["gain"] <= 60).to_numpy())
    assert (x["code"], x["args"]) == ("split_low", {"input": "gain", "value": 60, "yes": 42, "of": 42, "yes2": 0, "of2": 21})
    x = conclude.split(Grid(None, d), (d["delay"] >= 3).to_numpy() & (np.arange(len(d)) != 4))
    assert x["code"] == "split_high" and x["args"]["value"] == 3 and (x["args"]["yes"], x["args"]["of"]) == (44, 45)
    # a middle range does separate, but by no one cut: nothing is said, "no single input" would be untrue
    assert conclude.split(Grid(None, d), d["gain"].between(30, 60).to_numpy()) is None
    assert conclude.split(Grid(None, d), (np.arange(len(d)) < 5)) is None                    # few that hold
    assert {(check.splits(s, share, lv) or {"code": ""})["code"] for s in range(40) for share in (.15, .5) for lv in ((9, 7), None)} == {"no_split"}


def test_an_answer_with_its_limits_and_what_was_missed():
    d, g = check.clear()
    df = d.assign(miss=g, temp=40 + d["gain"] / 20)
    lim = {"column": "temp", "op": "<="}
    p, a, q = ask(df, ["gain", "delay"], [{**lim, "value": 80}])
    c = conclusion.conclusion(p, a, q)
    assert [x["code"] for x in c["facts"]] == ["combinations", "all_hold"] and c["places"][0]["beside"]["run"] == 4
    assert c["split"] is None and np.isnan(a["data"]["#tolerance"]).all() and np.isnan(a["data"]["#neighbours"]).all()
    p, a, q = ask(df, ["gain", "delay"], [{**lim, "value": 43}])
    assert conclusion.conclusion(p, a, q)["split"]["args"]["value"] == 60 and np.isfinite(a["data"]["#tolerance"]).any()
    p, a, q = ask(df, ["gain", "delay"], [{**lim, "value": 1}])
    assert conclusion.conclusion(p, a, q)["silent"] == "none_hold"
    p, a, q = ask(df, ["gain", "delay"])                      # no limit: the corner looked the safest
    assert np.isnan(a["data"]["#tolerance"]).all()
    # a set that missed a scenario: nothing is said
    d, g = check.edge()
    two = pd.concat([d.assign(miss=g, wind=w) for w in (0, 5)], ignore_index=True)
    ask2 = {"roles": {"gain": "param", "delay": "param", "wind": "hold", "miss": "output"}, "goal": {"column": "miss", "direction": "min"}}
    for t, want in ((two, ("", ["edge_high"])), (two.iloc[:-1], ("scenarios_missing", []))):
        p = sweep.prepare(t, ask2)
        c = conclusion.conclusion(p, sweep.answer(p, ask2), ask2)
        assert (c["silent"], [x["code"] for x in c["said"]]) == want


def _study(tmp_path, d, g, states=None):
    table = d.assign(miss=g, run_id=[f"r1_{i}" for i in range(len(d))], round=1, state=states or "done")
    (tmp_path / "next").mkdir()
    kept = tmp_path / "next" / "collected_T1.csv"
    table.to_csv(kept, index=False)
    doc = {"name": "s", "shared": [{"name": c} for c in d.columns],
           "tables": [{"id": "T1", "paths": ["next/collected_T1.csv"], "roles": {**{c: "shared" for c in d.columns}, "miss": "output"},
                       "objective": {"expr": "miss", "sense": "min"}}],
           "search": {"params": {c: {"values": sorted({*map(float, d[c]), 100.0})} for c in d.columns}},
           "history": [{"round": 1, "proposals": [{"table": "T1", "run_id": f"r1_{i}", "values": {k: float(v) for k, v in r.items()},
                                                   "state": (states[i] if states else "done")} for i, r in enumerate(d.to_dict("records"))]}]}
    path = tmp_path / "s.svstudy.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return str(path), str(kept)


def test_a_study_says_the_same_on_the_page_the_command_line_and_its_ranking(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    from svcore.sweep.from_study import conclusion_of_study
    path, kept = _study(tmp_path, *check.edge())
    r = conclusion_of_study(studies.load(path))
    assert [x["code"] for x in r["said"]] == ["edge_high"]
    assert r["facts"][0] == {"code": "tried", "args": {"n": 63, "of": 80}, "text": "63 of 80 possible combinations were tried."}
    b = r["places"][0]
    assert (b["beside"]["run"], b["beside"]["all"], b["unrun"]) == (3, 4, [{"gain": 100, "delay": 4}])      # gain 100 is to be run, and was not
    c = TestClient(app)
    t = c.post("/api/sweep/open", json={"path": kept}).json()
    q = {"roles": {"gain": "param", "delay": "param", "miss": "output", "run_id": "id", "round": "id", "state": "ignore"},
         "goal": {"column": "miss", "direction": "min"}, "study": {"path": path, "table": "T1"}}
    page = c.post("/api/sweep/conclusion", json={"id": t["id"], "question": q}).json()
    assert page.pop("next") is None                           # (this study sends nothing)
    assert page == json.loads(json.dumps(r))
    out = subprocess.run([sys.executable, "-m", "signalviewer.cli", "sweep", kept, "--goal", "miss:min", "--json"],
                         cwd=os.path.join(ROOT, "backend"), capture_output=True, text=True, encoding="utf-8")
    assert json.loads(out.stdout)["conclusion"] == page
    from signalviewer.study_agents import show
    assert show(path)["conclusion"] == r


def test_runs_that_did_not_come_back_silence_it(tmp_path):
    from svcore.sweep.from_study import conclusion_of_study
    d, g = check.edge()
    g = np.where(np.arange(len(g)) == 5, np.nan, g)
    r = conclusion_of_study(studies.load(_study(tmp_path, d, g, ["failed" if i == 5 else "done" for i in range(len(d))])[0]))
    assert r["state"] == "missing" and r["silent"] == "runs_missing" and r["said"] == [] and r["split"] is None and r["facts"][0]["args"]["n"] == 62


def test_the_automatic_report_says_no_more_than_that():
    import tempfile
    from app.reportparts import expand_all
    from app.store import Store
    roles = {"x0": "param", "x1": "param", "miss": "output"}
    for s in range(30):
        d, g = check.pure_noise((9, 7), s)
        a = auto.analyse(d.assign(miss=g), roles)
        assert {x["code"] for x in a["said"]} <= {"chance"} and not [x for x in a["next"] if x["kind"] == "edge"]
    d, g = check.edge()
    assert [x["code"] for x in auto.analyse(d.assign(miss=g), {"gain": "param", "delay": "param", "miss": "output"})["said"]] == ["edge_high"]
    with tempfile.TemporaryDirectory() as folder:
        f = os.path.join(folder, "t.csv")
        for lang, make, want in (("en", check.edge, "- miss is still improving at gain = 90, the highest tried."),
                                 ("he", lambda: check.pure_noise((9, 7), 3), "לא רואים השפעה ברורה של אף קלט על miss")):
            d, g = make()
            d.assign(miss=g).to_csv(f, index=False)
            md = expand_all(Store(), "# R\n\n⟦0⟧", [{"kind": "part", "part": "sweep", "arg": "auto", "opts": [], "sweep": {"file": f}}], lang)[0]
            assert want in md and "act together" not in md


def test_a_full_grids_column_is_an_input_whatever_its_name():
    d, g = check.clear()
    roles = {c["name"]: c["role"] for c in sweep.describe(d.assign(miss=g))}
    assert roles == {"gain": "param", "delay": "param", "miss": "output"}
    # a result by the same name follows the inputs: it was not run with each of them
    df = d.rename(columns={"delay": "kd"}).assign(delay=lambda x: np.round(x["gain"] / 20), miss=g)
    assert {c["name"]: c["role"] for c in sweep.describe(df)}["delay"] == "output"


def test_every_sentence_has_the_pages_words():
    def words(*at):
        text = open(os.path.join(ROOT, "frontend", "src", "i18n", *at), encoding="utf-8").read()
        return {m[0]: json.loads(m[1]) for m in re.findall(r'cc_(\w+): ("(?:[^"\\]|\\.)*")', text)}
    he = words("he", "sweepsConclude.ts")
    assert words("sweepsConclude.ts") == conclude.TEXTS and set(he) == set(conclude.TEXTS)
    for k, v in conclude.TEXTS.items():
        assert set(re.findall(r"{(\w+)}", he[k])) == set(re.findall(r"{(\w+)}", v)), k
