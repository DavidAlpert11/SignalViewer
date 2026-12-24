"""W4: *Look closer around ★* is around ★ - and says so when it cannot be (people test, round 2, row 2)."""
import json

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
