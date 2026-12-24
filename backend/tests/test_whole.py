"""Rule V: a round that is not whole - a scenario value nobody was sent is said, completed the best first and no star stands on
less than was asked; failed runs are told by their reason, offered, and in a loop nobody watches tried once more."""
import itertools
import json

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from signalviewer.cli import main
from svcore import counted, loop, scenarios, whole
from svcore import launcher as L
from svcore import study as S
from svcore import study_edit
from svcore import sweeps_common as C
from svcore.sweep import evaluate as E
from test_counted import ROLES, study
from test_once_a_run import _windy
from test_returned_rows import _again, _how


def _d(s):
    return json.load(open(s.path))


def _edit(s, f):
    d = _d(s)
    f(d)
    json.dump(d, open(s.path, "w"))
    return S.load(s.path)


def _winds(s, *v):
    return _edit(s, lambda d: d["start"]["scenarios"]["T1"].update(wind=list(v)))


def _said(s, limits=(("miss", "<", 40),), judge="worst"):
    """The same warning and best from the study's ranking and from Results."""
    r = C.rank(s)
    a = [w for w in r["warnings"] if w["code"] == "never_sent"]
    path = str(s.folder) + "/next/collected_T1.csv"
    df = pd.read_csv(path)
    q = {"roles": {k: v for k, v in ROLES.items()}, "goal": {"column": "miss", "direction": "min", "judge": judge},
         "conditions": [{"column": c, "op": o, "value": v, "mode": "all"} for c, o, v in limits], "counting": counted.of_table(path)}
    p = E.prepare(df, q)
    x = E.answer(p, q)
    b = [w for w in x["warnings"] if w["code"] == "never_sent"]
    assert a == b
    best = next((y["values"] for y in r["rows"] if y["feasible"]), None)
    ok = x["data"]["#rank"] == 1
    assert (None if not ok.any() else float(x["data"]["az"][ok][0])) == (best and best["az"])
    assert whole.no_star(r["warnings"]) == whole.no_star(x["warnings"])
    return (a[0] if a else None), best


ROWS = [(1, 40, 0, 15.0, "done"), (1, 40, 5, 20.0, "done"), (1, 60, 0, 2.0, "done"), (1, 60, 5, 9.0, "done"), (1, 80, 0, 5.0, "done"), (1, 80, 5, 12.0, "done"),
        (1, 100, 0, 50.0, "done"), (1, 100, 5, 60.0, "done")]


# ------------------------------------------------------------------ V4

def test_a_scenario_value_added_and_never_sent(tmp_path):
    s = study(tmp_path, ROWS)
    assert _said(s)[0] is None
    w, best = _said(_winds(s, 0, 5, 10))
    assert best is None and w == {"code": "never_sent", "values": {"wind": [10]}, "combinations": 4, "completed": 0, "of": 4, "ahead": 3, "next": 3, "proves": True, "star": False}
    assert "No combination was run at wind 10 yet" in " ".join(counted.said(C.rank(_again(s))))
    # another value of the plan than was run is not asked for: chosen scenarios
    assert _said(_edit(s, lambda d: d["next"].update(scenarios={"mode": "chosen", "chosen": {"T1": {"wind": [0]}}})))[0] is None


def test_an_assumptions_other_values_are_not_missing(tmp_path):
    """T3.1 with V4: judged with wind 5; wind 0 was run and left out of the ranking - nothing was "never sent"."""
    s = _edit(study(tmp_path, ROWS), lambda d: (d["tables"][0].update(assume=["wind"]), d.update(assumed={"wind": 5})))
    w, best = _said(s)
    assert w is None and best == {"az": 60}
    w, _best = _said(_winds(s, 0, 5, 10))
    assert w is None                                     # nor is another value of it asked before the best is one


@pytest.mark.parametrize("miss, ahead, star", [(10.0, 0, True), (11.9, 0, True), (13.0, 1, False)])
def test_a_star_only_when_none_that_is_short_is_better(tmp_path, miss, ahead, star):
    s = _winds(study(tmp_path, [*ROWS, (2, 60, 10, miss, "done")]), 0, 5, 10)
    w, best = _said(s)
    assert best == {"az": 60} and (w["completed"], w["of"], w["ahead"], w["star"]) == (1, 4, ahead, star) and w["values"] == {"wind": [10]}
    assert whole.no_star(C.rank(s)["warnings"]) is not star
    assert whole.todo(s) == ([] if star else [{"az": 80}])


def test_by_the_mean_nothing_is_proved(tmp_path):
    s = _winds(study(tmp_path, [*ROWS, (2, 60, 10, 1.0, "done")]), 0, 5, 10)
    s = _edit(s, lambda d: d["tables"][0].update(aggregate="mean"))
    w, _best = _said(s, judge="mean")
    assert not w["proves"] and not w["star"] and w["ahead"] == 2 and "1 of 4 combinations" in whole.said(w)


# ------------------------------------------------------------------ V3

def _wind10(tmp_path, **how):
    s = _windy(tmp_path, **how)
    loop.run_round(s)
    return _winds(_again(s), 0, 5, 10)


def test_the_next_round_completes_the_best_first(tmp_path):
    s = _wind10(tmp_path)
    t = loop.round_table(s, "next")
    c = t["complete"]
    assert {k: c[k] for k in ("kind", "n", "runs", "ticked", "round", "values", "left")} == \
        {"kind": "never_sent", "n": 3, "runs": 3, "ticked": True, "round": 1, "values": {"wind": [10]}, "left": 0}
    assert len(c["numbers"]) == 3 and set(c["numbers"]) <= {r["n"] for r in t["rows"]} and t["counts"]["runs"] == t["total"]
    done = [r["values"]["azimuth"] for r in t["rows"] if r["n"] in c["numbers"]]
    assert done == [60, 40, 90]                                    # in the order of the results so far
    # unticked: the round without them, for this round only
    off = _edit(s, lambda d: d["next"].update(complete={"round": 1, "on": False}))
    u = loop.round_table(off, "next")
    assert u["complete"]["ticked"] is False and u["complete"]["runs"] == 3 and u["total"] == t["total"] - 3
    s = _edit(s, lambda d: d["next"].pop("complete", None))
    out = loop.run_round(s)
    ps = _again(s).history[-1].proposals
    assert out["status"]["counts"]["done"] == len(ps) == t["total"] and len({S.same_run(p) for p in ps}) == len(ps)
    assert not [w for w in C.rank(_again(s))["warnings"] if w["code"] == "never_sent"]
    assert loop.round_table(_again(s), "next")["complete"] is None


def test_ten_at_a_time_and_only_those_that_can_be_the_best(tmp_path, capsys):
    rows = [(1, az, w, float(az + w), "done") for az in range(1, 26) for w in (0, 5)]
    s = _winds(study(tmp_path, rows, text="1:1:25", limits=("miss < 100",)), 0, 5, 10)
    assert [x["az"] for x in whole.todo(s)] == list(range(1, 11))
    assert main(["study-next", s.path, "--complete", "--json"]) == 0
    m = json.loads(capsys.readouterr().out)
    r = _again(s).history[-1]
    assert m["runs"] == 10 == len(r.proposals) and r.extra["strategy"] == "complete" and {p.values["wind"] for p in r.proposals} == {10}


# ------------------------------------------------------------------ V2, V5, V6

def test_all_runs_at_one_value_failed(tmp_path):
    s = _windy(tmp_path, fails=[90.0])
    loop.run_round(s)
    f = loop.progress(_again(s))["failed_round"]
    assert (f["round"], f["n"], f["sent"], f["offer"]) == (1, 2, 6, 2) and f["reason"] == "azimuth out of range" and not f["outside"]
    assert (f["at"]["column"], f["at"]["value"], f["at"]["n"]) == ("azimuth", 90, 2)
    d = study_edit.apply(_d(s), f["at"]["fix"]["edits"])
    assert d["search"]["params"]["azimuth"]["text"] == "40, 60" and f["at"]["fix"]["gone_on_without"] == 1


def test_failed_runs_sent_again_and_back_are_missed_no_more(tmp_path):
    """*Run the 2 again* is a round of its own: once they came back nothing is missing, and the best may have its star."""
    s = _windy(tmp_path, fails=[90.0])
    loop.run_round(s)
    assert whole.no_star(loop.progress(_again(s))["warnings"])
    _how(tmp_path)
    loop.run_round(_again(s), manual={"failed": True})
    p = loop.progress(_again(s))
    assert len(_d(s)["history"]) == 2 and not [w for w in p["warnings"] if w["code"] == "runs_missing"] and not whole.no_star(p["warnings"])


def test_a_range_without_its_end():
    s = S.Study(name="x", tables=[S.TableSpec(id="T1")], shared=[S.SharedParam(name="a")])
    for text, v, want in (("150:10:180", 180, "150:10:170"), ("150:10:180", 150, "160:10:180"), ("0:1:3", 1, "0, 2, 3"), ("0:3", 1, None), ("5", 5, None)):
        s.search.params = {"a": S.SearchParam(extra={"text": text})}
        assert whole.without(s, "a", v) == want


def test_a_failure_everywhere_is_not_put_on_a_value(tmp_path):
    s = _windy(tmp_path, fails=[40.0, 60.0, 90.0])
    with pytest.raises(L.LauncherError):
        loop.run_round(s)
    f = whole.failures(_again(s))
    assert f["at_values"] is None and f["again"] is None and not f["outside"]          # (the program says it: azimuth out of range)


def test_nobody_is_sent_outside_for_what_is_in_the_runs(tmp_path):
    """72 of 72 failed in a round at azimuth 160 alone: compared with the rounds before it, and with the program's own words."""
    s = _windy(tmp_path, fails=[40.0, 60.0, 90.0])

    def runs(**v):
        return [S.Proposal(table=s.tables[0].id, values={"distance": 1800, **{k: x for k, x in zip(v, y)}}) for y in itertools.product(*v.values())]
    lost, before = runs(azimuth=[160], wind=[0, 5]), runs(azimuth=[60, 90], wind=[0, 5])
    r = S.Round(round=2)
    assert whole._at_one_value(s, r, lost, before, "exit 3")["value"] == 160 and whole._their_own(s, lost, [], "exit 3")
    new = [S.Proposal(table=p.table, values={**p.values, "distance": 900}) for p in lost]          # two new values at once
    assert whole._at_one_value(s, r, new, before, "exit 3") is None and whole._at_values(s, new, before, "exit 3") is None and whole._their_own(s, new, before, "exit 3")
    assert whole._at_one_value(s, r, new, before, "Azimuth out of range")["column"] == "azimuth"
    assert not whole._their_own(s, runs(azimuth=[60, 90], wind=[0, 5]), before, "no licence")


def test_failed_twice_alike_is_not_offered_until_the_command_changes(tmp_path):
    s = _windy(tmp_path, fails=[40.0, 90.0])
    loop.run_round(s)
    f = whole.failures(_again(s))
    # every run at 40 and at 90 failed, none at 60: the values explain it, and it is said before they are offered again
    assert f["at"] is None and not f["outside"] and f["twice"] is None and f["at_values"] == {"column": "azimuth", "values": [40, 90], "n": 4}
    assert "fail again the same way" in f["again"]["text"] and "every run at azimuth 40 and 90 failed" in whole.failed_said(f)[1]
    L.rerun_failed(_again(s))
    L.wait(_again(s), timeout=30, poll=0.1)
    f = whole.failures(_again(s))
    assert f["twice"]["n"] == 4 and f["offer"] == 0 and f["twice"]["reason"] == "azimuth out of range" and {x["azimuth"] for x in f["twice"]["combinations"]} == {40, 90}
    s = _edit(_again(s), lambda d: d["launcher"]["submit"].extend(["-extra", "now"]))
    assert whole.failures(s)["offer"] == 4 and whole.failures(s)["twice"] is None
    # sent again as a round of its own: known there too
    s = _edit(s, lambda d: d["launcher"].update(submit=d["launcher"]["submit"][:-2]))
    with pytest.raises(L.LauncherError):
        loop.run_round(s, manual={"failed": True})
    assert whole.failures(_again(s))["twice"]["n"] == 4


ONCE = '''
mark = os.path.join(os.path.dirname(os.path.abspath(__file__)), "taken_%s_%s" % (az, pairs.get("wind")))
if not os.path.exists(mark):
    open(mark, "w").close(); sys.exit("no licence")
'''


@pytest.mark.parametrize("how", ["page", "cli"])
def test_a_loop_nobody_watches_tries_once_more(tmp_path, how):
    s = _windy(tmp_path)
    text = (tmp_path / "program.py").read_text()
    (tmp_path / "program.py").write_text(text.replace('if az in how.get("silent"', ONCE + 'if az in how.get("silent"'))
    if how == "page":
        loop.run_until(s, max_rounds=1)
    else:
        assert main(["study-loop", s.path, "--yes", "--max-rounds", "2"]) in (0, 3)
    r = _again(s).history[0]
    assert r.extra["tried_again"] is True and {p.state for p in r.proposals} == {"done"}


def test_never_twice_nor_beside_the_studys_own_retries(tmp_path):
    s = _windy(tmp_path, fails=[90.0])
    loop.run_until(s, max_rounds=1)
    r = _again(s).history[0]
    started = {p.values["azimuth"]: open(L.run_log(L.round_dir(s, r), p.run_id)).read().count("$ ") for p in r.proposals}
    assert started == {40: 1, 60: 1, 90: 2}
    (tmp_path / "b").mkdir()
    s2 = _windy(tmp_path / "b", fails=[90.0])
    s2.launcher.extra["on_fail"] = {"retries": 1}
    S.save(s2)
    loop.run_until(_again(s2), max_rounds=1)
    assert "tried_again" not in _again(s2).history[0].extra
    # a round the user watches is not tried again by itself
    (tmp_path / "c").mkdir()
    s3 = _windy(tmp_path / "c", fails=[90.0])
    loop.run_round(s3)
    assert "tried_again" not in _again(s3).history[0].extra


def test_the_route(tmp_path):
    from app.main import app
    s = _wind10(tmp_path)
    r = TestClient(app).post("/api/sweeps/round", json={"study_path": s.path, "view": "next"}).json()
    assert r["complete"]["n"] == 3 and scenarios.missing_runs(s)
    _how(tmp_path)
