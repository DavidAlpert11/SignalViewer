"""W4: *Look closer around ★* is around ★ - and says so when it cannot be (people test, round 2, row 2)."""
import json
import os

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from signalviewer import study as cli
from svcore import around, loop, next_sets
from svcore import study as S
from test_counted import study

client = TestClient(app)
STAR = {"az": 120.0, "dist": 1250.0, "gain": 1.8}


@pytest.fixture()
def wing(tmp_path):
    """★ 120/1250/1.8, every typed value beside it run; 160 failed (as the people test's study)."""
    typed = {"az": [60, 80, 120, 160], "dist": [1250, 1500, 1750], "gain": [1, 1.4, 1.8]}
    sets = [(a, 1250, 1.8) for a in typed["az"]] + [(120, d, 1.8) for d in (1500, 1750)] + [(120, 1250, g) for g in (1, 1.4)] + [(60, 1750, 1.4), (60, 1750, 1)]
    rows = [(1, a, 0, None if a == 160 else abs(a - 125) / 5 + (d - 1250) / 100 + (1.8 - g) * 10, "failed" if a == 160 else "done") for a, d, g in sets]
    s = study(tmp_path, rows, winds=False, limits=("miss < 30",), columns={"dist": [x[1] for x in sets], "gain": [x[2] for x in sets]})
    d = json.load(open(s.path))
    d["shared"] = [{"name": n} for n in typed]
    d["search"]["params"] = {n: {"text": ", ".join(map(str, v))} for n, v in typed.items()}
    for p, x in zip(d["history"][0]["proposals"], sets):
        p["values"] = dict(zip(typed, x))
    d["next"].update(strategy="near", batch=6)
    json.dump(d, open(s.path, "w"))
    return S.load(s.path)


def test_every_run_is_around_the_best(wing):
    wing.next.extra["around"] = {"of": "best"}
    up = loop.upcoming(wing)
    got = [{k: v for k, v in p.values.items()} for p in up.runs]
    assert got and all(sum(v[k] != STAR[k] for k in STAR) == 1 for v in got)               # ★ with one input moved
    assert {k: sorted(v[k] for v in got if v[k] != STAR[k]) for k in STAR} == {"az": [100], "dist": [1125, 1375], "gain": [1.6, 2.0]}
    look = around.look(wing)
    assert look["best"] and look["values"] == STAR and (look["sets"], look["runs"]) == (5, 5) == (up.sets, up.total)
    az, dist, gain = look["inputs"]
    assert az["failed"] == [160] and az["values"] == [100]                                  # not toward the one that failed
    assert dist["beyond"] == [1125] and gain["new"] == [1.6, 2.0] and not gain["typed"]
    t = loop.round_table(wing)
    assert t["around"] == look and t["counts"]["runs"] == 5


def test_an_unticked_input_is_remembered_and_the_rest_is_one_rounds(wing):
    wing.next.extra["around"] = {"of": "best", "not": ["gain"]}
    r = loop.write_next(wing)
    assert r["counts"]["runs"] == 3 and all(x["values"]["gain"] == 1.8 for x in r["runs"]) and r["around"]["best"]
    s = S.load(wing.path)
    assert s.next.extra["around"] == {"not": ["gain"]} and around.asked(s) is None
    assert s.history[-1].extra["around"] == {"mode": "one", "values": STAR, "best": True}


def test_a_given_combination_and_a_wrong_one(wing):
    r = client.post("/api/sweeps/around", json={"study_path": wing.path, "of": {"az": 60, "dist": 1750, "gain": 1.4}}).json()
    assert r["values"] == {"az": 60, "dist": 1750, "gain": 1.4} and not r["best"] and r["sets"] and not r["error"]
    r = client.post("/api/sweeps/around", json={"study_path": wing.path, "of": {"az": 60}}).json()
    assert r["error"]["code"] == "bad_set" and r["runs"] == 0


def test_nothing_left_is_said_and_nothing_else_is_sent(wing):
    wing.next.extra["around"] = {"of": "best", "not": ["az", "dist", "gain"]}
    t = loop.round_table(wing)
    assert t["kind"] == "exhausted" and t["around"]["error"]["code"] == "all_unticked"
    r = loop.write_next(wing)
    assert r["exhausted"] and not r["written"] and len(S.load(wing.path).history) == 1


def test_near_the_best_says_around_which(wing):
    r = next_sets.next_runs(wing)
    assert r["around"]["mode"] == "several" and r["around"]["of"]
    if r["runs"]:
        assert loop.round_table(wing)["around"] == r["around"]


@pytest.mark.parametrize("a,b,whole,want", [(80, 120, True, 100), (1250, 1500, True, 1375), (1.4, 1.8, False, 1.6), (20, 47, True, 35),
                                            (3, 4, True, None), (1, 2, False, 1.5), (0.1, 0.1333333, False, 0.115)])
def test_half_way_as_a_person_writes_it(a, b, whole, want):
    assert around.between(a, b, whole) == want


def test_a_typed_value_not_run_comes_first(wing):
    wing.search.params["az"].extra["text"] = "60, 80, 90, 120, 160"
    x = around.look(wing)["inputs"][0]
    assert x["values"] == [90] and x["typed"] and x["new"] == []


def test_the_command(wing, capsys):
    assert cli.main(["next", wing.path, "--around", "best", "--not", "gain", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "Around the best: az 120" in out and "3 runs" in out and "gain: 1.6, 2 (not among" in out and "unticked" in out
    assert len(S.load(wing.path).history) == 1
    assert cli.main(["next", wing.path, "--around", "best", "--not", "gain", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["runs"] == 3
    s = S.load(wing.path)
    assert len(s.history) == 2 and s.next.extra["around"] == {"not": ["gain"]}


def test_near_the_best_goes_on_around_a_value_agreed_to(wing):
    """Round 1 typed lists, round 2 around ★ at azimuth 100 (not typed), and that is the best now: round 3, near the best, goes
    around it - as what the round's own record says was agreed to, the text typed unchanged."""
    path = os.path.join(wing.folder, "next", "collected_T1.csv")
    df = pd.read_csv(path)
    df.loc[len(df)] = {"miss": 0.1, "az": 100, "dist": 1250, "gain": 1.8, "run_id": "x", "round": 2, "state": "done"}
    df.to_csv(path, index=False)
    wing.history.append(S.Round(round=2, folder="next/round_2", proposals=[S.Proposal(run_id="x", table="T1", values={**STAR, "az": 100.0}, state="done")]))
    at = lambda: [x["values"]["az"] for x in next_sets.next_runs(wing)["around"]["of"]]          # noqa: E731
    assert 100 not in at()                                                                      # (a value nobody agreed to: D1)
    wing.history[1].extra["around"] = {"mode": "one", "values": STAR, "best": True}
    r = next_sets.next_runs(wing)
    assert r["around"]["of"][0]["values"]["az"] == 100
    assert any(x["values"]["az"] == 100 for x in r["runs"])
    assert wing.search.params["az"].extra["text"] == "60, 80, 120, 160" and 100 not in loop.start_sets(wing)[1][:, 0]


def test_a_value_agreed_to_past_a_typed_range(tmp_path):
    s = study(tmp_path, [(1, 60, 0, 9.0, "done"), (1, 80, 0, 12.0, "done"), (1, 120, 0, 20.0, "done"), (2, 45, 0, 1.0, "done")], text="60:20:160", winds=False)
    s.history[1].extra["around"] = {"mode": "one", "values": {"az": 60}, "best": True}
    r = next_sets.next_runs(s)
    assert r["around"]["of"][0]["values"]["az"] == 45 and all(60 <= x["values"]["az"] <= 160 for x in r["runs"])     # the range is no wider


def test_the_other_inputs_move_around_the_agreed_value(wing):
    d = json.load(open(wing.path))
    d["search"]["params"]["dist"] = {"text": "1250:50:1750"}
    json.dump(d, open(wing.path, "w"))
    s = S.load(wing.path)
    s.history.append(S.Round(round=2, extra={"around": {"mode": "one"}}, proposals=[S.Proposal(run_id="x", table="T1", values={**STAR, "az": 100}, state="done")]))
    space = next_sets.Space(s, list(STAR), np.array([[100, 1250, 1.8]]), refine=True)
    assert space.inside(np.array([[100, 1250, 1.8], [90, 1250, 1.8]])).tolist() == [True, False]
    assert space.snap(np.array([[100, 1303, 1.8]]))[0][0] == 100


def test_a_typed_list_starts_unticked_and_the_user_wins(wing):
    """T5: 1, 1.4, 1.8 is what gain can be; 60:20:160 is only how finely azimuth was looked at."""
    ticks = lambda: {x["column"]: x["on"] for x in around.look(wing)["inputs"]}          # noqa: E731
    assert ticks() == {"az": True, "dist": True, "gain": True}                          # nothing but lists: all of them
    wing.search.params["az"].extra["text"] = "60:20:160"
    assert ticks() == {"az": True, "dist": False, "gain": False}
    got = around.look(wing)
    assert got["sets"] == len(got["inputs"][0]["values"]) and got["inputs"][2]["values"]             # said, and not sent
    for said in ([], ["az"]):
        around.keep(wing, said)
        S.save(wing)
        wing = S.load(wing.path)
        assert ticks() == {n: n not in said for n in ("az", "dist", "gain")}
        wing.next.extra["around"]["of"] = "best"
        assert around.done(wing) and wing.next.extra["around"] == {"not": said}
