"""FIN-1 B1: two or three studies side by side (svcore/study_compare.py) - what differs, the best of each, which is better and
when that cannot be said. The numbers are the ranking's own."""
import json
import os

import pytest
from fastapi.testclient import TestClient

from app.main import app
from signalviewer.cli import main
from signalviewer import study_compare_text
from svcore import objective as goals
from svcore import study as studies
from svcore import study_compare, study_lock, sweeps_common

client = TestClient(app)
ROWS = [(p, g, w) for p in (10, 20, 30, 40) for g in (1, 2) for w in (0, 5)]


def make(folder, name, cost=lambda p, g, w: (p - 25) ** 2 / 100 + g + w / 10, temp=lambda p, g, w: 100 + p + w, limits=("temp <= 135",), goal="cost", sense="min", params=None, names=None, rows=ROWS, **more):
    """A study with one round that ran: power x gear at two winds. `names`: its own names of the file's columns."""
    at = folder / name
    (at / "next" / "round_1").mkdir(parents=True)
    own = names or {}
    head = ["power", "gear", "wind", "cost", "temp", "run_id", "round", "state"]
    lines, runs = [",".join(head)], []
    for i, (p, g, w) in enumerate(rows, 1):
        lines.append(f"{p},{g},{w},{cost(p, g, w)},{temp(p, g, w)},r{i},1,done")
        runs.append({"run_id": f"r{i}", "run_index": i, "table": "T1", "state": "done", "values": {own.get("power", "power"): p, "gear": g, "wind": w}})
    (at / "next" / "round_1" / "collected_T1.csv").write_text("\n".join(lines) + "\n")
    power = own.get("power", "power")
    d = {"version": 1, "name": name, "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "constraints": list(limits), "objective": {"expr": goal, "sense": sense},
                                                 "roles": {"wind": "scenario", own.get("cost", "cost"): "output", own.get("temp", "temp"): "output"}, **({"rename": own} if own else {})}],
         "shared": [{"name": power}, {"name": "gear"}], "search": {"params": params or {power: {"text": "10:10:40"}, "gear": {"text": "1, 2"}}},
         "start": {"scenarios": {"T1": {"wind": [0, 5]}}}, "launcher": {"submit": ["sim.exe", "-o", "{{results_dir}}", "-v", "1"]}, "next": {"batch": 8},
         "history": [{"round": 1, "folder": "next/round_1", "proposals": runs}], **more}
    p = at / f"{name}.svstudy.json"
    p.write_text(json.dumps(d))
    return str(p)


def both(*paths):
    before = [open(p).read() if os.path.isfile(p) else None for p in paths]
    out = study_compare.compare([{"path": p} for p in paths])
    json.dumps(out, allow_nan=False)
    assert [open(p).read() if os.path.isfile(p) else None for p in paths] == before              # only read
    return out


def row(d, key, name=""):
    return next(r for r in d["differs"] if (r["key"], r["name"]) == (key, name))


def text(d, key, name=""):
    return [c and c["text"] for c in row(d, key, name)["cells"]]


def test_the_same_question_says_which_is_better_and_the_numbers_are_the_rankings(tmp_path):
    a = make(tmp_path, "a")
    b = make(tmp_path, "b", cost=lambda p, g, w: (p - 25) ** 2 / 100 + g + w / 10 - 0.5, launcher={"submit": ["sim.exe", "-o", "{{results_dir}}", "-v", "2"]})
    d = both(a, b)
    assert [r["key"] for r in d["differs"]] == ["program"]
    assert [c["marks"] for c in row(d, "program")["cells"]] == [[4], [4]]                       # the one word that is another
    assert d["same"] == ["params", "scenarios", "limits", "goal", "chosen_by", "rounds"]
    v = d["verdict"]
    assert v["why"] == {} and v["better"] == 1 and v["by"] == pytest.approx(0.5) and d["by_first"] is None
    for p, x in zip((a, b), d["studies"]):
        r = sweeps_common.rank(studies.load(p))
        top = r["rows"][0]
        assert x["best"]["values"] == top["values"] and x["best"]["goal"] == pytest.approx(top["score"])
        assert (x["tried"], x["meet"], x["runs"], x["rounds"]) == (r["counts"]["values"], r["counts"]["feasible"], 16, 1)
    one = d["studies"][0]["best"]
    assert one["values"] == {"power": 20, "gear": 1} and one["results"]["temp"] == {"lo": 120, "hi": 125} and one["runs"] == 2
    assert one["limits"] == [{"limit": "temp <= 135", "column": "temp", "met": True, "by": pytest.approx(10), "value": pytest.approx(125), "at": {"wind": 5}}]


def test_differing_limits_are_not_compared_and_both_are_judged_by_the_firsts(tmp_path):
    cost = lambda p, g, w: 50 - p + g                                                           # noqa: E731 - the more power the cheaper
    a, b = make(tmp_path, "a", cost=cost), make(tmp_path, "b", cost=cost, limits=("temp <= 160",))
    d = both(a, b)
    assert text(d, "at_most", "temp") == ["<= 135", "<= 160"] and "limits" not in d["same"]
    (why,) = d["verdict"]["why"]["1"]
    assert d["verdict"]["better"] is None and d["verdict"]["compared"] == [0]
    assert why == {"code": "limits", "limits": [{"name": "temp", "side": "at_most", "first": "<= 135", "this": "<= 160", "in_first": True, "in_this": True}]}
    assert d["studies"][1]["best"]["values"]["power"] == 40
    x = d["by_first"]["sides"][1]
    assert x["meets"] is False and x["limits"][0]["by"] == pytest.approx(10) and x["best"]["values"]["power"] == 30
    assert d["by_first"]["compared"] == [0, 1] and d["by_first"]["equal"]                          # by the same limits they are the same
    # a limit the other has no column for: said, not guessed
    c = make(tmp_path, "c", limits=("cost <= 90",))
    path = os.path.join(os.path.dirname(c), "next", "round_1", "collected_T1.csv")
    with open(path) as f:
        rows = f.read().replace("temp", "heat")
    with open(path, "w") as f:
        f.write(rows)
    assert both(a, c)["by_first"]["sides"][1] == {"missing": ["temp"]}


def test_differing_parameters_and_ranges(tmp_path):
    a = make(tmp_path, "a")
    b = make(tmp_path, "b", params={"power": {"text": "10:10:80"}, "gear": {"text": "1:1:2"}})
    d = both(a, b)
    assert text(d, "param", "power") == ["10:10:40", "10:10:80"]
    assert not any(r["name"] == "gear" for r in d["differs"])                                  # `1, 2` and `1:1:2` are the same values
    assert d["verdict"]["better"] is None and d["verdict"]["equal"]
    assert list(d["picture"]["params"]) == ["power", "gear"] and [len(x) for x in d["picture"]["params"]["power"]] == [8, 8]
    c = make(tmp_path, "c", params={"power": {"text": "10:10:40"}, "delay": {"text": "0.1"}}, shared=[{"name": "power"}, {"name": "delay"}])
    d = both(a, c)
    assert text(d, "param", "delay") == [None, "0.1"] and "params" not in d["same"] and list(d["picture"]["params"]) == ["power"]


def test_no_best_in_one(tmp_path):
    a, b = make(tmp_path, "a"), make(tmp_path, "b", temp=lambda p, g, w: 200 + p)
    d = both(a, b)
    assert d["verdict"]["better"] == 0 and d["verdict"]["by"] is None and d["studies"][1]["meet"] == 0
    near = d["studies"][1]["best"]
    assert near["meets"] is False and near["values"]["power"] == 10 and near["limits"][0]["met"] is False and near["limits"][0]["by"] == pytest.approx(75)
    assert [p[2] for p in d["picture"]["params"]["power"][1]] == [False] * 8                      # those that break a limit are drawn too


def test_an_unreadable_one_a_missing_one_and_one_with_no_results(tmp_path):
    a, b = make(tmp_path, "a"), make(tmp_path, "b")
    bad, gone = tmp_path / "bad.svstudy.json", str(tmp_path / "gone.svstudy.json")
    bad.write_text('{"version": 1, "tables": [')
    d = both(str(bad), a, b)
    assert "bad.svstudy.json" in d["studies"][0]["error"] and d["verdict"]["first"] == 1 and d["verdict"]["equal"]
    assert d["differs"] == [] and len(d["picture"]["params"]["power"]) == 3
    c = both(a, gone, make(tmp_path, "c", limits=("temp <= 1000",)))
    assert gone in c["studies"][1]["error"] and row(c, "at_most", "temp")["cells"][1] is None and len(row(c, "at_most", "temp")["cells"]) == 3
    os.remove(os.path.join(os.path.dirname(b), "next", "round_1", "collected_T1.csv"))
    n = both(a, b)["studies"][1]
    assert n["error"] == "" and n["why"] and n["best"] is None


def test_renamed_columns_are_one_column(tmp_path):
    a = make(tmp_path, "a")
    b = make(tmp_path, "b", names={"power": "P", "temp": "heat"}, limits=("heat <= 135",))
    for x, y in ((a, b), (b, a)):
        d = both(x, y)
        assert d["differs"] == [] and d["verdict"]["equal"] and len(d["picture"]["params"]) == 2
    assert both(a, b)["studies"][1]["renamed"] == [{"was": "P", "name": "power"}, {"was": "heat", "name": "temp"}]
    assert both(b, a)["studies"][1]["best"]["values"] == {"P": 20, "gear": 1}


def test_max_goals_and_goals_that_differ(tmp_path):
    a = make(tmp_path, "a", sense="max")
    b = make(tmp_path, "b", sense="max", cost=lambda p, g, w: p + g)
    d = both(a, b)
    assert d["studies"][1]["best"]["goal"] == pytest.approx(32) and d["verdict"]["better"] == 1 and d["verdict"]["by"] > 0
    pts = d["picture"]["params"]["power"][1]
    assert max(p[1] for p in pts) == pytest.approx(42)                                          # the goal as it is, also above the limit
    m = both(a, make(tmp_path, "c"))
    assert [w["code"] for w in m["verdict"]["why"]["1"]] == ["direction"] and m["verdict"]["better"] is None and m["picture"]["why"] == "goal"
    g = both(a, make(tmp_path, "g", goal="temp", sense="max"))
    assert [w["code"] for w in g["verdict"]["why"]["1"]] == ["goal"]


def _weighed(keep=None, whole=False, w=1):
    """Two results to make smaller; keep: the scale of each, as the study has it."""
    terms = [{"column": c, "direction": "min", "weight": w if c == "cost" else 1, **({"lo": keep[0], "hi": keep[1]} if keep else {})} for c in ("cost", "temp")]
    made = goals.expression(terms)
    return {"expr": made, "sense": "min", "terms": terms, "made": made, **({"front": True} if whole else {})}


def _two(folder, a, b, **more):
    out = []
    for name, o, k in (("a", a, 1), ("b", b, 100)):              # (b's results are a hundred times worse)
        p = make(folder, name, cost=lambda p, g, w: k * (p + g), temp=lambda p, g, w: k * (200 - p - w), limits=(), **more)
        d = json.loads(open(p).read())
        d["tables"][0]["objective"] = o
        open(p, "w").write(json.dumps(d))
        out.append(p)
    return out


def test_scores_are_held_against_each_other_only_on_one_kept_scale(tmp_path):
    d = both(*_two(tmp_path / "1", _weighed(), _weighed()))                      # none kept: each is measured on its own runs
    assert d["verdict"]["why"] == {"1": [{"code": "scaled"}]} and d["verdict"]["better"] is None and d["picture"]["why"] == "scaled"
    d = both(*_two(tmp_path / "2", _weighed((0, 1000)), _weighed((0, 999))))
    assert d["verdict"]["why"] == {"1": [{"code": "scaled"}]} and d["picture"]["why"] == "scaled"
    d = both(*_two(tmp_path / "3", _weighed((0, 1000)), _weighed((0, 1000))))
    assert d["verdict"]["why"] == {} and d["verdict"]["better"] == 0 and d["picture"]["why"] == ""
    # by the first one's limits: no more than by its own
    p, q = _two(tmp_path / "4", _weighed(), _weighed())
    e = json.loads(open(p).read())
    e["tables"][0]["constraints"] = ["temp <= 1000"]
    open(p, "w").write(json.dumps(e))
    d = both(p, q)
    assert {x["code"] for x in d["verdict"]["why"]["1"]} == {"scaled", "limits"} and d["by_first"]["better"] is None and d["by_first"]["compared"] == [0]


def test_a_whole_front_against_one_best_says_so_and_its_numbers_are_the_score(tmp_path):
    keep = (0, 1000)
    d = both(*_two(tmp_path / "1", _weighed(keep, whole=True), _weighed(keep)))
    assert d["verdict"]["why"] == {"1": [{"code": "front"}]} and d["verdict"]["better"] is None
    assert "one looks for the whole front, the other for one best" in "\n".join(study_compare_text.lines(d))
    assert text(d, "goal") == ["the front of min cost, min temp", "min cost x1 + min temp x1"]
    # none meets the limit: the closest one's number is the score, as by the weights
    pair = [make(tmp_path / "2", name, limits=("temp <= -5",)) for name in ("a", "b")]
    for f, whole in zip(pair, (True, False)):
        e = json.loads(open(f).read())
        e["tables"][0]["objective"] = _weighed(keep, whole=whole)
        open(f, "w").write(json.dumps(e))
    d = both(*pair)
    a, b = (x["best"] for x in d["studies"])
    assert not a["meets"] and a["goal"] == b["goal"] and 0 < a["goal"] < 1 and a["goal_name"] == "min cost x1 + min temp x1"
    mine, its = d["picture"]["params"]["power"]
    assert mine == its


def test_other_scenarios_are_not_held_against_each_other(tmp_path):
    d = both(make(tmp_path, "a"), make(tmp_path, "b", rows=[(p, g, w + 5) for p, g, w in ROWS], start={"scenarios": {"T1": {"wind": [5, 10]}}}))
    assert d["verdict"]["why"]["1"] == [{"code": "scenarios", "name": "wind", "first": "0, 5", "this": "5, 10"}] and d["verdict"]["better"] is None


def test_the_open_study_as_it_is_and_one_that_runs(tmp_path, monkeypatch):
    a, b = make(tmp_path, "a"), make(tmp_path, "b")
    mine = json.loads(open(a).read())
    r = client.post("/api/sweeps/study/compare", json={"studies": [{"path": a, "study": mine}, {"path": b}]}).json()
    assert not r["studies"][0]["dirty"] and r["verdict"]["equal"]
    mine["tables"][0]["constraints"] = ["temp <= 115"]
    monkeypatch.setattr(study_lock, "runner", lambda p: {"pid": 1} if p == b else None)
    r = client.post("/api/sweeps/study/compare", json={"studies": [{"path": a, "study": mine}, {"path": b}]}).json()
    assert [x["dirty"] for x in r["studies"]] == [True, False] and [x["running"] for x in r["studies"]] == [False, True]
    assert r["studies"][0]["best"]["values"]["power"] == 10 and "115" not in open(a).read()
    assert client.post("/api/sweeps/study/compare", json={"studies": [{"path": a}]}).status_code == 400


def test_many_combinations_the_spike_is_in_the_picture(tmp_path):
    n = 9000
    rows = [(i / 10, 1, 0) for i in range(n)]
    a = make(tmp_path, "a", rows=rows, cost=lambda p, g, w: 999 if p == 432.1 else p % 7, limits=("temp <= 1e9",), start={"scenarios": {"T1": {"wind": [0]}}})
    b = make(tmp_path, "b")
    pts = both(a, b)["picture"]["params"]["power"][0]
    assert len(pts) < n and [432.1, 999.0, True] in pts


def test_study_compare_on_the_command_line(tmp_path, capsys):
    a, b = make(tmp_path, "a"), make(tmp_path, "b", limits=("temp <= 160",), cost=lambda p, g, w: 50 - p + g)
    assert main(["study-compare", a, b, "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["verdict"]["why"]["1"][0]["code"] == "limits" and "params" not in d["picture"]
    assert main(["study-compare", a, b]) == 0
    said = capsys.readouterr().out
    assert "the limits differ: A (a) has temp <= 135, B (b) has temp <= 160" in said and "Nothing differs in: the program" in said and "breaks temp <= 135" in said
    assert main(["study-compare", a, str(tmp_path / "gone.svstudy.json")]) == 1
    assert "gone.svstudy.json" in capsys.readouterr().out
