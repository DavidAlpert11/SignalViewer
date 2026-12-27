"""SX10: everything of the SX round also for agents - the study's commands in signalviewer-cli (and so MCP tools),
study-set / study-show, every next-round engine run headless to its stop, and sweep's new flags (derived columns,
judge-by, conditions in a share, design choices, groups, export)."""
import json
import os

import pytest
from study_clock import no_waiting  # noqa: F401

from signalviewer import mcp
from signalviewer.cli import build_parser, describe_parser, main

from test_sweep_options import two_levels


def _json(capsys, argv, rc=0):
    assert main(argv) == rc, capsys.readouterr().err
    return json.loads(capsys.readouterr().out)


def _example(tmp_path, capsys, name="one_at_a_time"):
    r = _json(capsys, ["study-example", name, "--out", str(tmp_path / "ex"), "--json"])
    return r["path"]


def test_the_study_commands_are_tools():
    names = {c["name"] for c in describe_parser(build_parser())["commands"]}
    assert {"study-example", "study-set", "study-show", "study-loop", "study-pool", "study-status", "study-rank"} <= names
    tools = {t["name"] for t in mcp.tools()}
    assert {"study_example", "study_set", "study_show", "study_loop", "study_pool"} <= tools
    assert not {"study", "study_wrap", "study_demo_sim"} & tools          # they run any script: not offered


def test_study_passthrough(capsys):
    assert main(["study", "example"]) == 0
    assert "one_at_a_time" in capsys.readouterr().out


@pytest.mark.parametrize("engine", ["pool", "near", "genetic", "external", "manual"])
def test_every_engine_runs_until_done(tmp_path, capsys, engine):
    path = _example(tmp_path, capsys)
    extra = ["--hand", "Kd=5:1:9", "--hand-pick", "spread", "--n", "4"] if engine == "manual" else []
    r = _json(capsys, ["study-set", path, "--strategy", engine, "--stop-rounds", "2", "--workers", "4", "--json", *extra])
    assert r["show"]["next"]["strategy"] == engine and r["show"]["stop"] == {"max_rounds": 2}
    assert main(["study-loop", path, "--yes", "--local", "--timeout", "120"]) == 0
    out = capsys.readouterr().out
    assert "Stopped: the rounds the study allows were run." in out
    d = _json(capsys, ["study-show", path, "--json"])
    assert [x["round"] for x in d["rounds"]] == [1, 2]
    assert d["rounds"][1]["strategy"] == engine and d["rounds"][1]["states"] == {"done": d["rounds"][1]["runs"]}
    assert d["best"]["values"] and d["best"]["score"] is not None and len(d["points"]) == 2


def test_set_the_space_round_run_and_judge(tmp_path, capsys):
    path = _example(tmp_path, capsys)
    _json(capsys, ["study-set", path, "--space", "Kd=2:2:10", "--space", "wind=0,5", "--start-pick", "first",
                   "--start-n", "3", "--run-on", "pc", "--workers", "1", "--judge", "mean", "--stop-converge", "2",
                   "--stop-target", "0.5", "--set", "next.genetic.population=12", "--json"])
    d = _json(capsys, ["study-show", path, "--json"])
    assert d["space"]["params"]["Kd"] == "2:2:10" and d["space"]["scenarios"]["T1"]["wind"] == [0, 5]
    assert d["space"]["pool"]["sets"] == 2 * 401 * 5 and d["space"]["pool"]["combos"] == 2
    assert d["round1"]["pick"] == {"how": "first", "n": 3}
    assert d["run"]["on"] == "pc" and d["run"]["workers"] == 1 and d["judge"] == {"T1": "mean"}
    assert d["stop"] == {"max_rounds": 2, "converge_rounds": 2, "target": 0.5}
    assert d["next"]["genetic"] == {"population": 12}
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    kd = raw["search"]["params"]["Kd"]                                         # as the page writes a range (study_edit.set_values)
    assert (kd["text"], kd["min"], kd["max"], kd["step"]) == ("2:2:10", 2, 10, 2) and "values" not in kd
    assert raw["launcher"]["params_template"]                                  # every other key kept
    _json(capsys, ["study-set", path, "--no-stop", "--set", "next.genetic=null", "--json"])
    d = _json(capsys, ["study-show", path, "--json"])
    assert "converged" in d["stop"] and d["next"]["genetic"] is None


def test_set_refuses_what_is_not_in_the_study(tmp_path, capsys):
    path = _example(tmp_path, capsys)
    before = open(path, encoding="utf-8").read()
    d = _json(capsys, ["study-set", path, "--space", "nothing=1,2", "--json"], rc=1)
    assert "neither a parameter nor a scenario" in d["error"]
    assert _json(capsys, ["study-set", path, "--start-pick", "spread", "--json"], rc=1)["error"]
    assert open(path, encoding="utf-8").read() == before


def test_the_design_choices_of_a_study(tmp_path, capsys):
    path = _example(tmp_path, capsys)
    tree = {"column": "controller", "values": {"PID": {"params": ["Kd"]}, "LQR": {"params": []}}}
    tf = tmp_path / "tree.json"
    tf.write_text(json.dumps(tree), encoding="utf-8")
    r = _json(capsys, ["study-set", path, "--options", str(tf), "--space", "controller=PID,LQR",
                       "--drop-branch", "controller=LQR", "--branch-rule", "20,3", "--json"])
    assert any("controller=PID; controller=LQR" in x for x in r["changed"])
    o = r["show"]["options"]
    assert o["tree"] == tree and o["rule"] == {"pct": 20.0, "rounds": 3}
    assert [(b["branch"], b["stopped"]) for b in o["branches"]] == [("controller=PID", False), ("controller=LQR", True)]
    r = _json(capsys, ["study-set", path, "--keep-branch", "controller=LQR", "--options", "none", "--json"])
    assert "options" not in r["show"]


def _table(tmp_path):
    p = tmp_path / "tree.csv"
    two_levels().to_csv(p, index=False)
    return str(p)


def test_sweep_options_tree(tmp_path, capsys):
    d = _json(capsys, ["sweep", _table(tmp_path), "--options", "auto", "--goal", "err:min", "--top", "1", "--json"])
    t = d["options"]
    assert t["option"] == "controller" and t["bestLeaf"] == "controller=PID / filter_type=A"
    pid = next(x for x in t["children"] if x["value"] == "PID")
    assert [c["value"] for c in pid["children"]] == ["A", "B"]
    assert pid["children"][0]["best"]["goal"] == pytest.approx(1.6)
    lqr = next(x for x in t["children"] if x["value"] == "LQR")
    assert lqr["best"]["goal"] == pytest.approx(2.0) and lqr["price"] == pytest.approx(0.4)


def test_sweep_judge_derive_condition_group_export(tmp_path, capsys):
    table = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "sweeps", "drone_tuning.csv")
    worst = _json(capsys, ["sweep", table, "--goal", "energy_wh", "--top", "1", "--json"])
    mean = _json(capsys, ["sweep", table, "--goal", "energy_wh", "--judge", "mean", "--top", "1", "--json"])
    assert worst["goal"]["judge"] == "worst" and mean["goal"]["judge"] == "mean"
    assert mean["best"][0]["goal"] < worst["best"][0]["goal"]
    out = tmp_path / "sets.csv"
    d = _json(capsys, ["sweep", table, "--goal", "e2:min", "--derive", "e2=energy_wh * 2", "--condition",
                       "overshoot_pct <= 15 @ 80%", "--group", "slow=filter_hz < 20", "--export", str(out), "--json"])
    assert d["derived"] == ["e2"] and d["best"][0]["goal"] == pytest.approx(2 * worst["best"][0]["goal"])
    assert d["counts"]["holding"] < d["counts"]["sets"]
    assert [g["name"] for g in d["groups"]] == ["All", "slow"]
    assert d["groups"][0]["sets"] == d["counts"]["sets"] and 0 < d["groups"][1]["sets"] < d["counts"]["sets"]
    assert set(d["groups"][0]["outputs"]["energy_wh"]) == {"min", "mean", "max"}
    head = out.read_text(encoding="utf-8-sig").splitlines()[0].split(",")
    assert {"#holds", "#goal", "#rank", "group:slow", "e2"} <= set(head)
    bad = _json(capsys, ["sweep", table, "--judge", "mean", "--json"], rc=2)
    assert "--goal" in bad["error"]


def test_over_mcp(tmp_path, capsys):
    path = _example(tmp_path, capsys)
    r = mcp.call("study_set", {"study": path, "strategy": "genetic", "stop_rounds": 1})
    assert not r["isError"], r
    r = mcp.call("study_show", {"study": path})
    assert not r["isError"] and json.loads(r["content"][0]["text"])["next"]["strategy"] == "genetic"
