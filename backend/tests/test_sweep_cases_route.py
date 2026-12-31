"""SX8: the guided examples of *Run from the app*, the way the page runs them: the route that writes the case, the study opened,
*Send round 1*, its results read and ranked, then *Run until* - to the study's own stop and a set that holds. The rounds are the
real ones: a manager process of their own and the runs as programs. (The browser keeps the four cases whose screen differs:
tests/e2e/test_sweep_cases.py.)"""
import base64
import os
import re
import time

import numpy as np
import pandas as pd
import pytest
from test_rounds_manager import client, look, nothing_left, ran  # noqa: F401  (nothing_left: no manager outlives a test)

from svcore import loop, study_cases
from svcore import study as S

# envelope_json: the round as one file; own_format: a program with its own command line; by_number: `program -sweep 7`
CASES = ["wrapper", "envelope_json", "own_format", "by_number", "merge_program", "next_pool", "next_near", "next_genetic",
         "next_optimizer", "next_manual"]
IN_THE_BROWSER = ["one_at_a_time", "parallel", "clean_ask", "failing", "bin_xml", "options"]


def test_every_study_case_is_run_here_or_in_the_browser():
    assert sorted(CASES + IN_THE_BROWSER) == sorted(c for c in study_cases.names() if study_cases.CASES[c].get("kind", "study") == "study")


def asked(url, **kw):
    r = client.post(url, json=kw)
    assert r.status_code == 200, f"{url}: {r.text}"
    return r.json()


def pressed_to_the_end(p, action, secs=180):
    """the press, and the progress the page polls until nothing runs any more"""
    ran(p, action)
    assert not loop._RUN.get(loop._key(S.load(p))), "the rounds run in this process, not in a manager of their own"
    end = time.time() + secs
    while (now := look(p))["running"]:
        assert time.time() < end, f"still running after {secs} s: {now}"
        time.sleep(.2)
    assert now["error"] == "" and not now["interrupted"], now
    return now


def table_of_the_results(p):
    """what *Open Results* reads: the study's rounds, and their one table ranked"""
    t = client.get("/api/sweeps/study/tables", params={"study_path": p}).json()["tables"][0]
    made = asked("/api/sweeps/whole-table", study_path=p, table=t["id"])["path"]
    return t, asked("/api/sweep/open", path=made), made


def by_hand(study, csv):
    """the sets that hold, worked out from the results file itself: each value's worst over the scenarios inside every limit"""
    table, names = study["tables"][0], [x["name"] for x in study["shared"]]
    sets = pd.read_csv(csv).groupby(names)
    holds = pd.Series(True, index=sets.size().index)
    for x in table.get("constraints") or []:
        column, op, value = re.fullmatch(r"(\w+) (<=|<|>) ([\d.]+)", x).groups()
        worst = sets[column].min() if op == ">" else sets[column].max()
        holds &= {"<=": worst <= float(value), "<": worst < float(value), ">": worst > float(value)}[op]
    goal = table["objective"]["expr"]
    return holds, sets[goal].max()[holds] if goal in table["roles"] else None


def ranked(study, got):
    """the table ranked as Results ranks it (the study's roles, limits and goal): the counts, and every column per set"""
    table = study["tables"][0]
    roles = {x["name"]: "param" for x in study["shared"]}
    roles.update({c: {"output": "output", "scenario": "hold"}.get(role, "ignore") for c, role in table["roles"].items()})
    roles = {c["name"]: roles.get(c["name"], "ignore") for c in got["columns"]}
    limits = [re.fullmatch(r"(\w+) (<=|>=|<|>) ([\d.]+)", x).groups() for x in table.get("constraints") or []]
    goal = table["objective"]["expr"]
    a = asked("/api/sweep/evaluate", id=got["id"], question={
        "roles": roles, "holdValues": {}, "combine": "and", "goal": {"column": goal, "direction": "min"} if goal in roles else None,
        "conditions": [{"column": c, "op": op, "value": float(v), "mode": "all"} for c, op, v in limits]})
    sets = {c["name"]: np.frombuffer(base64.b64decode(c["data"]), np.float32) if c["type"] == "num" else None for c in a["sets"]}
    return a["counts"], sets


@pytest.mark.parametrize("case", CASES)
def test_a_case_runs_to_its_end_with_its_defaults(case, tmp_path, monkeypatch):
    from app.routes import fs
    monkeypatch.setattr(fs.prefs, "APP_DIR", str(tmp_path / "home" / ".signalviewer"))
    made = asked(f"/api/examples/sweep-case/{case}")
    p = made["path"]
    assert made["case"] == case and made["kind"] == "study" and "kept" not in made
    assert os.path.join(".signalviewer", "examples_work", "cases", case) in p
    with open(made["program"], encoding="utf-8") as f:
        assert f.read() == made["source"]                             # the program itself, to read
    opened = asked("/api/sweeps/study/open", study_path=p)
    assert opened["study"]["launcher"]["submit"][0] == "{{study_cli}}" and not opened["missing"] and not opened["typos"]
    assert not look(p)["points"]                                      # fresh: at round 1

    one = pressed_to_the_end(p, "next")                               # Send round 1
    assert [x["round"] for x in one["points"]] == [1] and one["runs"]["failed"] == 0 and one["runs"]["done"] == one["points"][0]["runs"] > 0
    t, got, _ = table_of_the_results(p)                               # Open Results
    assert [r["round"] for r in t["rounds"]] == [1] and got["rows"] == one["points"][0]["runs"]
    names = {c["name"] for c in got["columns"]}
    roles = opened["study"]["tables"][0]["roles"]
    assert {c for c, role in roles.items() if role == "output"} <= names and set(x["name"] for x in opened["study"]["shared"]) <= names

    end = pressed_to_the_end(p, "run")                                # Run until the study's stop
    pts = end["points"]
    assert end["state"] in ("max_rounds", "converged", "target") and [x["round"] for x in pts] == list(range(1, len(pts) + 1)) and len(pts) >= 2
    assert end["runs"]["failed"] == 0 and end["runs"]["done"] == pts[-1]["runs"] > pts[0]["runs"]    # (a point counts the rounds up to it)
    assert end["best"] is not None, end                                # a set that holds was found
    if case == "next_genetic":
        assert end["state"] in ("target", "max_rounds")
    t, got, csv = table_of_the_results(p)
    assert [r["round"] for r in t["rounds"]] == [x["round"] for x in pts] and got["rows"] == end["runs"]["done"]
    holds, goal = by_hand(opened["study"], csv)
    counts, sets = ranked(opened["study"], got)
    assert (counts["rows"], counts["sets"], counts["holding"]) == (end["runs"]["done"], len(holds), int(holds.sum())) and holds.any()
    mine = np.logical_and.reduce([np.isclose(sets[name], value) for name, value in end["best"]["values"].items()])
    assert mine.sum() == 1 and sets["#holds"][mine][0] == 1, end["best"]      # the loop's best set holds in Results too
    if goal is not None:                                                     # and no set that holds does better
        assert goal[tuple(end["best"]["values"][x["name"]] for x in opened["study"]["shared"])] == pytest.approx(goal.min())
        assert mine[counts["star"]] and sets["#goal"][mine][0] == pytest.approx(goal.min()), (counts, end["best"])   # starred, with that value
