"""MS-1 (owner, 2026-12-22: "what happens if in the middle of the rounds one changes the optimization or the constraints -
can the next round go on? What if columns are changed or added? A table with a few empty columns?"): the goal, the
columns and the table's shape changing between rounds - never a silently wrong number."""
import json
import os
import sys

import numpy as np
import pandas as pd
import pytest
from study_clock import no_waiting  # noqa: F401

from svcore import launcher as L
from svcore import loop
from svcore import run_pool
from svcore import study as S
from svcore import sweeps_common as SC
from svcore.sweep import io as sio

# a stand-in program: takes any inputs, writes the outputs `_outs` names (one CSV row)
PROGRAM = r'''
import json, os, sys
p = json.load(open(sys.argv[1]))
g = lambda k, d=0.0: float(p.get(k, d))
kp, ki, kd, kf = g("Kp", 1), g("Ki", 1), g("Kd", 5), g("Kf", 0)
outs = {"energy": (kp - 1.5) ** 2 + (ki - 2) ** 2 + 0.01 * (kd - 8) ** 2 + (kf - 1) ** 2,
        "overshoot": abs(kp * ki - 3), "phase_margin": 90 - 3 * kp * ki + kd, "noise": 0.1 * kd + kf}
row = {k: round(outs[k], 6) for k in p["_outs"].split(",") if k}
row["run_id"] = p["run_id"]
os.makedirs(os.path.dirname(p["out"]), exist_ok=True)
open(p["out"], "w").write(",".join(row) + "\n" + ",".join(str(v) for v in row.values()) + "\n")
'''


def template(names, outs="energy,overshoot,phase_margin"):
    return ('{"run_id": "{{run_id}}", ' + ", ".join(f'"{n}": {{{{{n}}}}}' for n in names)
            + f', "_outs": "{outs}", "out": "{{{{results_file}}}}"}}')


def make(tmp, **nxt):
    (tmp / "prog.py").write_text(PROGRAM)
    d = {"version": 1, "name": "mid",
         "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"],
                     "roles": {"energy": "output", "overshoot": "output", "phase_margin": "output"},
                     "constraints": ["overshoot < 4"], "objective": {"expr": "energy", "sense": "min"}}],
         "shared": [{"name": "Kp"}, {"name": "Ki"}, {"name": "Kd"}],
         "search": {"params": {"Kp": {"text": "1, 2, 3"}, "Ki": {"text": "1, 2, 3"}, "Kd": {"text": "4, 8"}}},
         "start": {"grid": 3, "scenarios": {"T1": {}}, "pick": {"how": "spread", "n": 6}},
         "next": {"batch": 6, "strategy": "pool", "pick": {"how": "spread", "n": 4}, "stop": {"max_rounds": 20}, **nxt},
         "launcher": {"submit": [sys.executable, str(tmp / "prog.py"), "{{params_file}}"], "submit_mode": "run", "local_workers": 2,
                      "params_name": "{{table}}/{{run_id}}.json", "params_template": template(["Kp", "Ki", "Kd"]),
                      "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv"}}}
    path = tmp / "mid.svstudy.json"
    path.write_text(json.dumps(d))
    return str(path)


def edit(path, f):
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)
    f(d)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(d, fh)


def rounds(path, n=1, **kw):
    for _ in range(n):
        loop.run_round(S.load(path), **kw)
    return S.load(path)


def rank_frame(df, constraints=(), objective=("y", "min"), shared=("a",), roles=None, **spec):
    """A one-table study ranked on a frame (no files)."""
    t = S.TableSpec(id="T1", constraints=list(constraints), objective=S.Objective(expr=objective[0], sense=objective[1]),
                    roles=roles or {c: "output" for c in df.columns if c not in shared}, **spec)
    s = S.Study(name="f", tables=[t], shared=[S.SharedParam(name=n) for n in shared])
    return SC.rank(s, {"T1": df})


# ---------------------------------------------------------------- A1: an empty value never holds, never ranks

def test_an_empty_value_does_not_meet_a_limit():
    df = pd.DataFrame({"a": [1, 2, 3], "y": [3.0, 2.0, 1.0], "noise": [0.5, np.nan, 2.0]})
    rk = rank_frame(df, ["noise < 1"])
    by = {r["values"]["a"]: r for r in rk["rows"]}
    assert by[1]["feasible"] and not by[2]["feasible"] and not by[3]["feasible"]
    f = by[2]["tables"][0]["failed"]
    assert f["constraint"] == "no value for noise" and f["no_value"] == "noise" and f["by"] is None and not f["goal"]
    assert by[3]["tables"][0]["failed"]["constraint"] == "noise < 1"         # a real failure keeps its own reason
    # the table's own Results says the same: an empty output fails the limit
    from svcore.sweep import evaluate
    q = {"roles": {"a": "param", "y": "output", "noise": "output"}, "goal": {"column": "y", "direction": "min"},
         "conditions": [{"column": "noise", "op": "<", "value": 1}]}
    assert evaluate.answer(evaluate.prepare(df, q), q)["counts"]["holding"] == rk["counts"]["feasible"] == 1


def test_a_set_with_no_goal_value_is_not_the_best():
    df = pd.DataFrame({"a": [1, 2, 3], "y": [np.nan, 0.8, np.nan], "z": [1.0, 1.0, 1.0]})
    rk = rank_frame(df, ["z < 5"])
    assert [r["values"]["a"] for r in rk["rows"] if r["feasible"]] == [2] and rk["rows"][0]["score"] == pytest.approx(0.8)
    f = next(r for r in rk["rows"] if r["values"]["a"] == 1)["tables"][0]["failed"]
    assert f["constraint"] == "no value for y" and f["goal"] is True
    # every set empty: no best at all (it was NaN - and NaN went into loop_progress.json)
    none = rank_frame(pd.DataFrame({"a": [1, 2], "y": [np.nan, np.nan], "z": [1.0, 1.0]}), ["z < 5"])
    assert none["counts"]["feasible"] == 0 and all(r["score"] is None for r in none["rows"])


def test_an_output_that_stops_being_written_fails_its_limit(tmp_path):
    path = make(tmp_path)
    rounds(path, 2)
    held = SC.rank(S.load(path))["counts"]["feasible"]
    edit(path, lambda d: d["launcher"].__setitem__("params_template", template(["Kp", "Ki", "Kd"], "energy,phase_margin")))
    s = rounds(path, 1)
    rk = SC.rank(s)
    new = {tuple(p.values.values()) for p in s.history[-1].proposals}
    for r in rk["rows"]:
        if tuple(r["values"].values()) in new:
            assert not r["feasible"] and r["tables"][0]["failed"]["no_value"] == "overshoot"
    assert rk["counts"]["feasible"] == held
    # item 11: Next runs names the rounds that have no value for it
    assert loop.changes(s)["empty"] == [{"column": "overshoot", "rounds": [3], "runs": len(new)}]


# ---------------------------------------------------------------- A2: rows that end with a comma

def test_rows_that_end_with_a_comma_keep_their_columns(tmp_path):
    f = tmp_path / "t.csv"
    f.write_bytes(b"Kp,Ki,y\n1,2,3,\n4,5,6,\n")
    df = sio.read_table(str(f))
    assert list(df.columns) == ["Kp", "Ki", "y"] and df["Kp"].tolist() == [1, 4] and df["y"].tolist() == [3, 6]
    f.write_bytes(b"Kp;Ki;y\n1,5;2;3;\n4,5;5;6;\n")                 # a decimal comma: the other reader
    df = sio.read_table(str(f))
    assert df["Kp"].tolist() == pytest.approx([1.5, 4.5]) and df["y"].tolist() == [3, 6]


@pytest.mark.parametrize("body", [b"Kp,Ki,y\n1,2,3,7\n4,5,6,\n", b"Kp,Ki,y\n1,2,3\n4,5,6,8\n"])
def test_values_past_the_last_name_are_refused(tmp_path, body):
    f = tmp_path / "t.csv"
    f.write_bytes(body)
    with pytest.raises(sio.SweepError, match=r"line \d has 4 values for 3 column names"):
        sio.read_table(str(f))


def test_a_runs_result_file_that_ends_rows_with_a_comma(tmp_path):
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    a.write_bytes(b"Kp,Ki,y\n4,5,6,\n")
    b.write_bytes(b"Kp,Ki,y\n1,2,3,\n")
    df = L.read_small_csvs([str(a), str(b)], source=True)
    assert df["Kp"].tolist() == [4, 1] and df["y"].tolist() == [6, 3]
    a.write_bytes(b"Kp,Ki,y\n4,5,6,1\n")
    with pytest.raises(L.LauncherError, match=r"a\.csv: line 2 has 4 values for 3 column names"):
        L.read_small_csvs([str(a), str(b)])


# ---------------------------------------------------------------- A3: the CLI's loop keeps the weights' scales

def test_study_loop_keeps_the_scales(tmp_path):
    from signalviewer import study as cli
    path = make(tmp_path)
    terms = [{"column": "energy", "direction": "min", "weight": 1}, {"column": "phase_margin", "direction": "max", "weight": 1}]
    from svcore import objective as goals
    e = goals.expression(terms)
    edit(path, lambda d: d["tables"][0].__setitem__("objective", {"expr": e, "sense": "min", "terms": terms, "made": e}))
    assert cli.main(["loop", path, "--yes", "--max-rounds", "2"]) in (0, 4)
    s = S.load(path)
    kept = goals.terms(s.tables[0].objective)
    assert all(goals.scale_of(t) for t in kept)                     # measured once, kept in the file - as the app
    pts = loop.points(s)
    assert len(pts) == 2 and loop.goal_same(pts[0]["goal"], pts[1]["goal"])
    first = [goals.scale_of(t) for t in kept]
    cli.main(["loop", path, "--yes", "--max-rounds", "1"])
    assert [goals.scale_of(t) for t in goals.terms(S.load(path).tables[0].objective)] == first


# ---------------------------------------------------------------- B: the goal changes between rounds

def test_how_a_set_is_judged_is_part_of_the_goal(tmp_path):
    s = S.load(make(tmp_path))
    g = loop.goal_of(s)
    for change in (lambda t: setattr(t, "aggregate", "mean"), lambda t: t.drop.update({"wind": [5]}),
                   lambda t: t.constraints.append("energy < 9"), lambda t: setattr(t.objective, "sense", "max")):
        s2 = S.load(s.path)
        change(s2.tables[0])
        assert not loop.goal_same(g, loop.goal_of(s2), s2)
    s2 = S.load(s.path)
    s2.extra["monte_carlo"] = {"count": 5, "statistic": "p90"}
    s3 = S.load(s.path)
    s3.extra["monte_carlo"] = {"count": 5, "statistic": "mean"}
    assert not loop.goal_same(loop.goal_of(s2), loop.goal_of(s3))
    # the weights of a weighted goal, whatever its scales
    from svcore import objective as goals

    def weighted(w):
        x = S.load(s.path)
        terms = [{"column": "energy", "direction": "min", "weight": w}, {"column": "overshoot", "direction": "min", "weight": 1}]
        e = goals.expression(terms)
        x.tables[0].objective = S.Objective(expr=e, sense="min", extra={"terms": terms, "made": e})
        return loop.goal_of(x)
    assert not loop.goal_same(weighted(1), weighted(3)) and loop.goal_same(weighted(2), weighted(2))


def test_a_goal_recorded_before_is_not_another_goal(tmp_path):
    """Points written before MS-1 say only the objective and the limits: the longer string of now is the same goal."""
    s = S.load(make(tmp_path))
    old = "T1: min energy | overshoot<4"                             # as goal_of wrote it before
    assert loop.goal_of(s).startswith(old + loop.GOAL_MORE)
    assert loop.goal_same(old, loop.goal_of(s), s) and loop.goal_same(None, loop.goal_of(s), s)
    assert not loop.goal_same("T1: max phase_margin | overshoot<4", loop.goal_of(s), s)
    s.tables[0].aggregate = "mean"                                   # nothing to tell an old point's judge by: the same
    assert loop.goal_same(old, loop.goal_of(s), s)
    pts = [{"round": k, "runs": 6 * k, "best": 1.0, "values": {"Kp": 1}, "goal": g}
           for k, g in ((1, old), (2, old), (3, loop.goal_of(s)))]
    assert loop.same_goal(pts, s) == pts and loop.converged(pts, s)


def test_the_goal_changed_since_the_last_round(tmp_path):
    path = make(tmp_path)
    s = rounds(path, 2)
    p = loop.progress(s)
    assert p["goal_changed"] is False and p["goal_since"] is None and p["best"]["score"] == pytest.approx(loop.points(s)[-1]["best"])
    assert [x["current"] for x in p["points"]] == [True, True]
    edit(path, lambda d: d["tables"][0].__setitem__("objective", {"expr": "phase_margin", "sense": "max"}))
    s = S.load(path)
    p = loop.progress(s)
    # the last round's best is the old goal's number: not "the best", not "the answer"
    assert p["goal_changed"] is True and p["best"] is None and p["converged"] is False
    assert p["goal_since"] == 2 and p["goal_was"] == "min energy | overshoot<4"
    assert [x["current"] for x in p["points"]] == [False, False]
    s = rounds(path, 1)                                              # the next round goes on, judged by the new goal
    p = loop.progress(s)
    assert p["goal_changed"] is False and p["goal_since"] == 2 and p["best"]["score"] > 50
    assert [(x["current"], x["new_goal"]) for x in p["points"]] == [(False, False), (False, False), (True, True)]
    assert len(loop.same_goal(loop.points(s), s)) == 1


def test_a_converged_loop_is_not_the_answer_after_the_goal_changed(tmp_path):
    path = make(tmp_path)
    s = rounds(path, 1)
    pt = loop.points(s)[0]
    for k in (2, 3):
        loop.append_point(s, {**pt, "round": k})
    assert loop.progress(s)["converged"] is True
    edit(path, lambda d: d["tables"][0].__setitem__("aggregate", "mean"))
    p = loop.progress(S.load(path))
    assert p["converged"] is False and p["goal_changed"] is True and p["state"] == "stopped"


def test_the_target_belongs_to_its_goal(tmp_path):
    path = make(tmp_path, stop={"target": 1.3})
    s = rounds(path, 1)
    stop = s.next.extra["stop"]
    assert loop.goal_same(stop["target_goal"], loop.goal_of(s), s)   # written at the first round after it was typed
    pts = loop.points(s)
    assert pts[-1]["best"] <= 1.3 and loop.stop_reason(s, pts, 1, 0) == "target"
    edit(path, lambda d: d["tables"][0].__setitem__("objective", {"expr": "phase_margin", "sense": "max"}))
    s = rounds(path, 1)
    pts = loop.points(s)
    assert pts[-1]["best"] >= 1.3                                    # 84 >= 1.3 stopped the loop "at the target"
    assert loop.stop_reason(s, pts, 1, 0) is None
    assert loop.progress(s)["target_ignored"] == {"target": 1.3, "goal": "min energy | overshoot<4"}
    # typed again (the page drops target_goal): it is the new goal's
    edit(path, lambda d: d["next"].__setitem__("stop", {"target": 80}))
    s = rounds(path, 1)
    assert loop.progress(s)["target_ignored"] is None and loop.stop_reason(s, loop.points(s), 1, 0) == "target"


def test_a_study_without_target_goal_keeps_its_target(tmp_path):
    """An older study file: the target applies to the goal of now (and is tied to it at the next round)."""
    path = make(tmp_path, stop={"target": 1.3})
    s = S.load(path)
    assert loop.target_of(s) == (1.3, None)


# ---------------------------------------------------------------- C: the columns change between rounds

def rename(d, table=None, **names):
    """As the page's renameColumn does it in a study with rounds: the study's names change, the table's `rename`
    says which column of the files each one is."""
    for old, new in names.items():
        for sh in d["shared"]:
            if sh["name"] == old:
                sh["name"] = new
        sp = d["search"]["params"]
        d["search"]["params"] = {(new if k == old else k): v for k, v in sp.items()}
        t = d["tables"][0]
        t["roles"] = {(new if k == old else k): v for k, v in t["roles"].items()}
        t["constraints"] = [c.replace(old, new) for c in t["constraints"]]
        t["objective"]["expr"] = t["objective"]["expr"].replace(old, new)
        t.setdefault("rename", {})[old] = new


def test_a_renamed_input_keeps_its_rounds(tmp_path):
    path = make(tmp_path)
    s = rounds(path, 2)
    before, left = SC.rank(s), run_pool.summary(s)["remaining"]
    edit(path, lambda d: rename(d, Kp="P"))
    s = S.load(path)
    after = SC.rank(s)
    assert after["counts"] == before["counts"] and after["rows"][0]["score"] == pytest.approx(before["rows"][0]["score"])
    assert all(r["values"]["P"] is not None and "Kp" not in r["values"] for r in after["rows"])       # no "P = null" set
    assert run_pool.summary(s)["remaining"] == left                  # nothing counted as "not run" again
    p = loop.progress(s)
    assert p["goal_changed"] is False and set(p["best"]["values"]) == {"P", "Ki", "Kd"}
    s = rounds(path, 1)                                              # the program still gets Kp ({{Kp}} in its file)
    assert set(s.history[-1].proposals[0].values) == {"Kp", "Ki", "Kd"}
    rk = SC.rank(s)
    assert rk["counts"]["values"] == before["counts"]["values"] + len({tuple(p.values.values()) for p in s.history[-1].proposals})
    assert all(r["feasible"] or r["tables"][0]["failed"]["constraint"] != "not run" for r in rk["rows"])
    assert loop.changes(s) == {"added": [], "removed": [], "empty": [], "unsent": []}


def test_a_renamed_output_is_the_same_goal(tmp_path):
    path = make(tmp_path)
    s = rounds(path, 2)
    best = SC.rank(s)["rows"][0]
    edit(path, lambda d: rename(d, energy="E"))
    s = S.load(path)
    assert s.tables[0].objective.expr == "E" and SC.rank(s)["rows"][0]["score"] == pytest.approx(best["score"])
    assert loop.progress(s)["goal_changed"] is False                 # min E is min energy
    s = rounds(path, 1)
    # the program still writes `energy`: kept in the round's table (it was dropped as an input's echo), read as E
    r3 = pd.read_csv(os.path.join(L.round_dir(s, s.history[-1]), "collected_T1.csv"))
    assert "energy" in r3.columns and r3["energy"].notna().all()
    rk = SC.rank(s)
    assert all(r["feasible"] or "no_value" not in r["tables"][0]["failed"] for r in rk["rows"])
    pts = loop.points(s)
    assert len(loop.same_goal(pts, s)) == 3 and pts[-1]["best"] is not None


def test_both_names_of_a_column_are_one_column():
    df = pd.DataFrame({"a": [1, 2, 3], "energy": [3.0, 2.0, np.nan], "E": [np.nan, np.nan, 1.0]})
    rk = rank_frame(df, objective=("E", "min"), roles={"E": "output"}, rename={"energy": "E"})
    assert [r["values"]["a"] for r in rk["rows"]] == [3, 2, 1] and rk["counts"]["feasible"] == 3


def add_kf(d, sent=True):
    d["shared"].append({"name": "Kf"})
    d["search"]["params"]["Kf"] = {"text": "0, 1, 2"}
    if sent:
        d["launcher"]["params_template"] = template(["Kp", "Ki", "Kd", "Kf"])


def test_an_input_added_in_the_middle(tmp_path):
    path = make(tmp_path)
    s = rounds(path, 2)
    n = SC.rank(s)["counts"]["values"]
    edit(path, lambda d: add_kf(d, sent=False))
    s = S.load(path)
    rk = SC.rank(s)                                                  # it was: "Table has no column Kf. Map its name..."
    assert rk["counts"] == {"values": n, "feasible": 0}
    f = rk["rows"][0]["tables"][0]["failed"]
    assert f["constraint"] == "made before Kf existed" and f["before"] == "Kf"
    ch = loop.changes(s)
    assert ch["added"] == [{"column": "Kf", "rounds": [1, 2], "fill": None}]
    assert ch["unsent"] == ["Kf"]                                    # the command does not carry it: said on Next runs
    assert loop.progress(s)["best"] is None                          # round 2's best is not a set of the study now
    edit(path, lambda d: d["launcher"].__setitem__("params_template", template(["Kp", "Ki", "Kd", "Kf"])))
    s = rounds(path, 1)
    assert loop.changes(s)["unsent"] == []
    rk = SC.rank(s)
    # the earlier sets are kept, never the best: no "Kf = null" best set
    assert all(isinstance(r["values"]["Kf"], float) and not np.isnan(r["values"]["Kf"]) for r in rk["rows"] if r["feasible"])
    assert rk["counts"]["values"] == n + 4 and rk["counts"]["feasible"] <= 4
    # "Earlier runs were made with Kf = 0": they are sets of the study again, and count as run
    edit(path, lambda d: d["tables"][0].__setitem__("fill", {"Kf": 0}))
    s = S.load(path)
    rk = SC.rank(s)
    assert all(r["feasible"] or "before" not in r["tables"][0]["failed"] for r in rk["rows"])
    assert rk["counts"]["feasible"] > 4
    pool = run_pool.summary(s)
    assert pool["sets"] == 54 and pool["remaining"] == 54 - rk["counts"]["values"]
    assert loop.changes(s)["added"] == [{"column": "Kf", "rounds": [1, 2], "fill": 0}]


def with_scenarios(path, fill=None, **values):
    """The study's scenario columns of now, sent to the program; fill: the value the earlier runs had."""
    def f(d):
        d["start"]["scenarios"]["T1"] = values
        d["tables"][0]["roles"].update({c: "scenario" for c in values})
        d["launcher"]["params_template"] = template(["Kp", "Ki", "Kd", *values])
        if fill is not None:
            d["tables"][0]["fill"] = fill
    edit(path, f)


def to_the_end(path):
    """Rounds until nothing is left, and the last study."""
    for _ in range(20):
        n = len(S.load(path).history)
        s = rounds(path, 1)
        if len(s.history) == n:
            return s
    raise AssertionError("never ended")


def asked_of(s, k):
    return {tuple(p.values.get(c) for c in ("wind", "Kf")) for r in s.history if r.round >= k for p in r.proposals}


@pytest.mark.parametrize("before, now, fill", [
    ({"wind": [0, 5]}, {"wind": [0, 5, 10]}, None),                         # a value more
    ({"wind": [0, 5]}, {"wind": [0, 5], "Kf": [0, 3]}, None),               # a scenario more, its value then not said
    ({"wind": [0, 5]}, {"wind": [0, 5], "Kf": [0, 3]}, {"Kf": 0}),          # ... and said
    ({}, {"wind": [0, 5]}, None)])                                          # the first scenario of the study
@pytest.mark.parametrize("ended", [False, True])
def test_scenarios_added_after_rounds(tmp_path, before, now, fill, ended):
    """MS-2 (the owner, 2026-12-30: "I start rounds with a few scenarios, stop, or a stop condition came, and add another
    scenario or values to one - will it work?"). The second one sent "Kf = nothing" to the program, the best was never whole,
    and once every combination had run nothing could go on."""
    path = make(tmp_path)
    with_scenarios(path, **before)
    s = to_the_end(path) if ended else rounds(path, 2)
    n = len(s.history)
    assert loop.progress(s)["best"] is not None
    with_scenarios(path, fill=fill, **now)
    s = S.load(path)
    new = [c for c in now if c not in before]
    assert [x["column"] for x in loop.changes(s)["added"]] == new            # said, and its value then asked for
    s = rounds(path, 1)
    assert len(s.history) == n + 1
    rk = SC.rank(s)
    combos = int(np.prod([len(v) for v in now.values()]))
    assert rk["counts"]["feasible"] > 0 and loop.progress(s)["best"] is not None
    assert all(r["tables"][0]["covered"] == combos for r in rk["rows"] if r["feasible"])
    s = to_the_end(path)
    given = {tuple(v if c in now else None for c, v in zip(("wind", "Kf"), x)) for x in asked_of(s, n + 1)}
    assert all((x[0] is None) == ("wind" not in now) and (x[1] is None) == ("Kf" not in now) for x in given)      # never an empty value
    assert SC.rank(s)["counts"]["feasible"] > 4
    if new and fill is None:
        assert run_pool.summary(s)["remaining"] == 0 and SC.rank(s)["counts"]["values"] == 18


def test_an_input_removed_in_the_middle(tmp_path):
    path = make(tmp_path)
    s = rounds(path, 2)

    def drop(d):
        d["shared"] = [x for x in d["shared"] if x["name"] != "Kd"]
        del d["search"]["params"]["Kd"]
    edit(path, drop)
    s = S.load(path)
    ch = loop.changes(s)["removed"]                                  # said: never folded silently
    assert len(ch) == 1 and ch[0]["column"] == "Kd" and sorted(ch[0]["values"]) == [4.0, 8.0] and ch[0]["only"] is None
    assert ch[0]["rounds"] == [1, 2]
    # the choice: of the earlier runs, only those made with Kd = 8
    edit(path, lambda d: d["tables"][0].__setitem__("only", {"Kd": 8}))
    s = S.load(path)
    whole = SC.read_table_files(s.table_files(s.tables[0]))
    eight = whole[whole["Kd"] == 8]
    rk = SC.rank(s)
    assert rk["counts"]["values"] == len(eight[["Kp", "Ki"]].drop_duplicates())
    assert sorted(i for r in rk["rows"] for i in r["tables"][0]["runs"]) == list(eight.index)      # the rows of the files, as /api/sweeps/common/runs reads them
    assert run_pool.summary(s)["remaining"] == 9 - rk["counts"]["values"]
    s = rounds(path, 1)                                              # the command still names {{Kd}}: it gets 8
    params = [json.load(open(os.path.join(L.round_dir(s, s.history[-1]), "T1", p.run_id + ".json"))) for p in s.history[-1].proposals]
    assert params and all(p["Kd"] == 8 for p in params)
    assert SC.rank(s)["counts"]["values"] == rk["counts"]["values"] + len(params)


def test_not_run_yet_counts_only_the_envelope(tmp_path):
    path = make(tmp_path)
    s = rounds(path, 2)
    edit(path, lambda d: d["search"]["params"].__setitem__("Ki", {"text": "2, 3"}))      # narrowed: Ki = 1 is outside now
    s = S.load(path)
    inside = {(p.values["Kp"], p.values["Ki"], p.values["Kd"]) for r in s.history for p in r.proposals if p.values["Ki"] != 1}
    pool = run_pool.summary(s)
    assert pool["sets"] == 12 and pool["taken"] == 10 and pool["remaining"] == 12 - len(inside)
    assert pool["remaining"] == run_pool.summary(s, pick={"how": "all"})["pick"]["sets"]


# ---------------------------------------------------------------- D: empty columns and rows of a loaded table

def _three_ways(tmp_path):
    """The same table as CSV, Excel and Parquet: a named empty column, a column with no header, a row of nothing."""
    f = tmp_path / "t.csv"
    f.write_bytes(b"Kp,y,notes,\n1,3,,a\n,,,\n2,5,,\n")
    df = pd.DataFrame({"Kp": [1, None, 2], "y": [3, None, 5], "notes": [None] * 3, "": ["a", None, None]})
    x = tmp_path / "t.xlsx"
    df.to_excel(x, index=False, header=["Kp", "y", "notes", None])
    p = tmp_path / "t.parquet"
    df.to_parquet(p)
    return [str(f), str(x), str(p)]


def test_nameless_columns_and_empty_rows_read_the_same_in_every_format(tmp_path):
    pytest.importorskip("openpyxl")
    for path in _three_ways(tmp_path):
        df = sio.read_table(path)
        assert list(df.columns) == ["Kp", "y", "notes", "column 4"], path              # CSV said "", Excel "Unnamed: 3"
        assert df["Kp"].tolist() == [1, 2] and df["y"].tolist() == [3, 5], path        # the row of nothing skipped
        assert df.attrs["skipped"]["rows"] == 1, path                                  # ... and said
        assert df["notes"].isna().all() and df["column 4"].tolist()[0] == "a", path


def test_an_empty_column_is_described_as_empty(tmp_path):
    from svcore import sweep
    df = sio.read_table(_three_ways(tmp_path)[0])
    cols = {c["name"]: c for c in sweep.describe(df)}
    assert cols["notes"]["distinct"] == 0 and cols["notes"]["missing"] == 2 and cols["notes"]["role"] == "ignore"
    assert cols["Kp"]["role"] != "ignore"


def test_a_real_name_is_never_renamed():
    df = pd.DataFrame({"a": [1], "Unnamed: 7": [2], "column 2": [3], "": [4]})
    out = sio.unique_names(sio.name_columns(df))
    assert list(out.columns) == ["a", "Unnamed: 7", "column 2", "column 4"]           # only the header that was empty


# ---------------------------------------------------------------- the command line (a user's agent reads study-show)

def test_study_show_says_what_changed_in_the_middle(tmp_path):
    from signalviewer import study_agents
    path = make(tmp_path, stop={"target": 1.3})
    rounds(path, 2)
    assert "mid_study" not in study_agents.show(path)

    def change(d):
        d["tables"][0]["objective"] = {"expr": "phase_margin", "sense": "max"}
        add_kf(d, sent=False)
    edit(path, change)
    mid = study_agents.show(path)["mid_study"]
    assert mid["goal_changed_after_round"] == 2 and mid["goal_was"] == "min energy | overshoot<4"
    assert "min energy" in mid["target_ignored"] and mid["unsent"] == ["Kf"]
    assert mid["added"] == [{"column": "Kf", "rounds": [1, 2], "fill": None}]


def test_the_progress_of_an_unsaved_study(tmp_path):
    """The page asks for the progress of the study as it is in the panel (POST /api/sweeps/loop/progress): a change is
    said before the study is saved."""
    from app.routes import sweeps_farm
    from app.routes.sweeps_common import StudyReq
    path = make(tmp_path)
    rounds(path, 2)
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    d["tables"][0]["aggregate"] = "mean"
    p = sweeps_farm.loop_progress_now(StudyReq(study_path=path, study=d))
    assert p["goal_changed"] is True and p["goal_since"] == 2 and p["best"] is None
    assert sweeps_farm.loop_progress(path)["goal_changed"] is False          # the saved file: unchanged
