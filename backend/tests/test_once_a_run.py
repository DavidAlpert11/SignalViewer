"""One combination, scenario and seed is once in a round, whatever proposed it; a crashed run is not a missing scenario; a
chip's best is one that counts; how a round was chosen is said as it was."""
import copy
import json
from collections import Counter

import pandas as pd
import pytest
from study_clock import no_waiting  # noqa: F401

from svcore import launcher as L
from svcore import loop, next_sets
from svcore import study as S
from svcore import sweeps_common as C
from svcore.sweep import evaluate as E
from svcore.sweep import strip as strips
from svcore import counted, scenarios, table_match
from test_returned_rows import _again, _how, _study
from test_sweep_strip import Q, made


def _twice(s):
    return {k: n for r in s.history for k, n in Counter((r.round, p.table, json.dumps(p.values, sort_keys=True)) for p in r.proposals).items() if n > 1}


def _d(s):
    return json.load(open(s.path))


# ------------------------------------------------------------------ 1

def _ranged(tmp_path):
    """The guides' study: rounds of 20:10:..., then the values typed anew as 150:10:180 (nothing of it was run)."""
    s = _study(tmp_path, az="40, 60")
    loop.run_round(s)
    d = _d(s)
    d["search"]["params"] = {"azimuth": {"text": "150:10:180", "min": 150, "max": 180, "step": 10}, "distance": {"values": [1500, 2000], "text": "1500, 2000"}}
    d["next"] = {"batch": 20, "folder": "next/round_{{round}}"}
    json.dump(d, open(s.path, "w"))
    return S.load(s.path)


def test_a_grid_of_more_points_than_values_is_the_values(tmp_path):
    s = _ranged(tmp_path)
    p = s.search.params["azimuth"]                   # typed one by one: near the best does not go between them (D2)
    p.extra["text"], p.values = "150, 160, 170, 180", [150, 160, 170, 180]
    p.min = p.max = p.step = None
    S.save(s)
    r = next_sets.next_runs(s)
    sets = [tuple(c["values"].values()) for c in r["candidates"]]
    assert len(sets) == len(set(sets)) == 8 and r["counts"]["runs"] == len(r["runs"]) == len({x["run_id"] for x in r["runs"]}) == 8
    p = loop.propose(s, "near")
    assert p["runs"] == 8 and not _twice(_again(s))


@pytest.mark.parametrize("manual", [{"sets": [{"azimuth": 50, "distance": 1800}, {"azimuth": 50.0, "distance": "1800"}, {"azimuth": 55, "distance": 1800}]},
                                    {"envelope": {"azimuth": "50, 50, 55", "distance": "1800"}, "pick": {"how": "all"}}])
def test_no_path_sends_one_twice(tmp_path, manual):
    s = _study(tmp_path)
    loop.run_round(s)
    p = loop.propose(_again(s), manual=manual)
    assert p["runs"] == 2 and not _twice(_again(s)) and len(_again(s).history[-1].proposals) == 2


def test_the_one_gate_of_every_round():
    s = S.Study(name="x", tables=[S.TableSpec(id="T1"), S.TableSpec(id="T2")])
    ps = [S.Proposal(run_id=str(i), table=t, values=v) for i, (t, v) in enumerate(
        [("T1", {"a": 1.0, "seed": 1}), ("T1", {"seed": 1, "a": 1}), ("T1", {"a": 1.0, "seed": 2}), ("T2", {"a": 1.0, "seed": 1})])]
    assert S.add_round(s, S.Round(round=1, proposals=ps)) == 1
    assert [p.run_id for p in s.history[0].proposals] == ["0", "2", "3"] and [S.run_index(p) for p in s.history[0].proposals] == [1, 2, 3]


def test_a_study_that_has_it_already_counts_it_once(tmp_path):
    s = _study(tmp_path, how={"fails": [90.0]})
    loop.run_round(s)
    d = _d(s)
    ps = d["history"][0]["proposals"]
    ps += [{**copy.deepcopy(p), "run_index": 5 + i} for i, p in enumerate(ps[:2])]
    json.dump(d, open(s.path, "w"))
    s = _again(s)
    assert len(s.history[0].proposals) == 4
    on = C.rank(s)["computed_on"]
    assert (on["sent"], on["back"], on["failed"]) == (4, 3, 1) and loop.progress(s)["runs"]["done"] == 3
    assert not any(c.get("code") == "not_in_table" for c in on["cut"])


# ------------------------------------------------------------------ 2

def _windy(tmp_path, **how):
    s = _study(tmp_path, az="40, 60, 90", how=how)
    text = (tmp_path / "program.py").read_text()
    (tmp_path / "program.py").write_text(text.replace('"miss": abs(az - 60)', '"wind": pairs["wind"], "miss": abs(az - 60) + pairs["wind"]'))
    d = _d(s)
    d["tables"][0]["roles"] = {"miss": "output", "wind": "scenario"}
    d["start"]["scenarios"] = {"T1": {"wind": [0, 5]}}
    json.dump(d, open(s.path, "w"))
    return S.load(s.path)


def _answer(s):
    path = L.whole_table(_again(s), "T1")
    df = pd.read_csv(path)
    q = {"roles": {"azimuth": "param", "distance": "param", "wind": "hold", "miss": "output"}, "goal": {"column": "miss", "direction": "min"},
         "conditions": [], "counting": counted.of_table(path)}
    p = E.prepare(df, q)
    return p, E.answer(p, q), q


def test_a_crashed_run_is_not_a_missing_scenario(tmp_path):
    s = _windy(tmp_path, fails=[90.0])
    loop.run_round(s)
    p, a, q = _answer(s)
    assert a["counts"]["complete"] == 2 and a["counts"]["missing"] == 0 and a["counts"]["failed"] == 1
    i = int(next(k for k in range(3) if p.df["azimuth"].iloc[p.first_row[k]] == 90))
    d = E.set_rows(p, q, i)
    assert d["missingCombos"] == 0 and d["missingList"] == [] and d["failedCombos"] == 2 and d["failedList"] == [{"wind": 0}, {"wind": 5}]
    assert not any(r["incomplete"] for r in C.rank(_again(s))["rows"])
    assert scenarios.missing_runs(_again(s)) == []           # *Run the missing scenarios* does not send them
    _how(tmp_path)
    out = loop.run_round(_again(s), manual={"failed": True})  # *Run them again* does, and only them
    assert out["status"]["counts"]["done"] == 2 and _again(s).history[-1].extra["strategy"] == "again"
    assert _answer(s)[1]["counts"]["failed"] == 0 and loop.propose(_again(s), manual={"failed": True})["exhausted"]


def test_a_scenario_never_sent_is_missing(tmp_path):
    s = _windy(tmp_path)
    loop.run_round(s)
    loop.run_round(_again(s), manual={"runs": [{"table": "T1", "values": {"azimuth": 50, "distance": 1800, "wind": 0}}]})
    _p, a, _q = _answer(s)
    assert a["counts"]["missing"] == 1 and a["counts"]["failed"] == 0
    assert [v["wind"] for _t, v in scenarios.missing_runs(_again(s))] == [5]


# ------------------------------------------------------------------ 3

def test_a_joined_tables_best_is_one_that_counts(tmp_path):
    s = made(tmp_path)                                       # round 2 gave 9 at azimuth 80
    pd.DataFrame({"az": [80, 70], "miss": [1.0, 12.0]}).to_csv(tmp_path / "old.csv", index=False)
    d, _said = table_match.apply(_d(s), s.path, "old.csv", {"unit": {"miss": "same"}}, "join")
    json.dump(d, open(s.path, "w"))
    path = L.whole_table(S.load(s.path), "T1")
    df = pd.read_csv(path)
    q = {**Q, "roles": {k: v for k, v in Q["roles"].items() if k in df.columns}, "counting": counted.of_table(path)}
    p = E.prepare(df, q)
    a = E.answer(p, q)
    st = strips.strip(df, p, a, q, strips._each(df, q, p.counting))
    chip = next(c for c in st["chips"] if c.get("table") == "old")
    assert chip["best"]["goal"] == 12 and chip["best"]["values"]["az"] == 70
    assert chip["own_best"]["goal"] == 1 and {k: chip["why_not"][k] for k in ("code", "args")} == {"code": "run_again", "args": {"round": 2, "goal": 9.0, "own": 1.0}}
    assert chip["why_not"]["said"]["text"] == "Its 1 at az 80 was run again in round 2, and that result, 9, counts."
    first = next(c for c in st["chips"] if c.get("round") == 1)
    assert first["best"]["goal"] == 15 and first["own_best"]["goal"] == 2 and first["why_not"]["args"]["round"] == 2      # a round too (A3)
    assert "own_best" not in next(c for c in st["chips"] if c.get("round") == 2)


# ------------------------------------------------------------------ 4

@pytest.mark.parametrize("pick, how", [({"how": "all"}, "start_all"), ({"how": "first", "n": 2}, "start_first"), ({"how": "spread", "n": 2}, "start_spread"), (None, "start")])
def test_how_round_1_was_chosen(tmp_path, pick, how):
    s = _study(tmp_path)
    if pick:
        s.start.extra["pick"] = pick
    else:
        s.start.extra.pop("pick")
    S.save(s)
    loop.propose(_again(s))
    assert strips.rounds_said(_again(s), "T1", [])[1]["how"] == how
    loop.propose(_again(s), manual={"sets": [{"azimuth": 44, "distance": 1800}]})
    assert strips.rounds_said(_again(s), "T1", [])[2]["how"] == "sets"
