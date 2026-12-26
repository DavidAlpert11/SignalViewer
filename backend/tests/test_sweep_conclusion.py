"""Rules T - T3: the whole conclusion (svcore/sweep/conclusion.py). Every claim is held against the table itself, counted
here the slow and plain way: with runs that were not made, a study's list wider than what was run, inputs without steps,
scenarios missing, an assumption at its value, a preferred value, a decision."""
import re
import itertools
import json
import os

import numpy as np
import pandas as pd
import pytest

from svcore import study as studies
from svcore import sweep
from svcore.sweep.conclude import Space
from svcore.sweep.conclusion import _Read, _places, conclusion, decide, lines_of, what_if


def ask(df, conditions=(("ok", ">=", 1),), **more):
    roles = {c: "output" if c in ("miss", "ok") else "hold" if c in ("wind", "payload") else "param" for c in df.columns}
    q = {"roles": roles, "goal": {"column": "miss", "direction": "min"}, "conditions": [dict(zip(("column", "op", "value"), c)) for c in conditions], **more}
    p = sweep.prepare(df, q)
    return p, sweep.answer(p, q), q


def _path_if_all_the_rest_held(axes, table, a, b):
    """Could single steps join a and b, if every combination that was not run held?"""
    seen, todo = {a}, [a]
    while todo:
        x = todo.pop()
        if x == b:
            return True
        for j, axis in enumerate(axes):
            for k in (axis.index(x[j]) - 1, axis.index(x[j]) + 1):
                y = (*x[:j], axis[k], *x[j + 1:]) if 0 <= k < len(axis) else None
                if y is not None and y not in seen and table.get(y, (0, True))[1]:
                    seen.add(y)
                    todo.append(y)
    return False


@pytest.mark.parametrize("missing", [0.0, 0.15, 0.4])
def test_each_place_is_what_it_is_said_to_be(missing):
    stands, apart = set(), set()
    for seed in range(40):
        r = np.random.default_rng(seed)
        axes = [[float(x) for x in range(n)] for n in ((7, 6) if seed % 2 else (5, 4, 4))]
        cells = [c for c in itertools.product(*axes) if r.random() >= missing]
        near = np.array([min(sum(abs(a - b) for a, b in zip(c, m)) for m in ((1, 1, 1), (len(axes[0]) - 2, len(axes[1]) - 1, 3))) for c in cells])
        ok = (near + r.normal(0, .8, len(cells))) < 1.6
        if not ok.any():
            continue
        df = pd.DataFrame(cells, columns=list("abc")[:len(axes)]).assign(miss=near + r.random(len(cells)), ok=ok.astype(int))
        p, a, q = ask(df)
        got = _Read(p, a, q, Space(None, 0, dict(zip("abc", axes))))
        table = {c: (m, bool(o)) for c, m, o in zip(cells, df.miss, ok)}
        places = _places(got, int(np.nanargmin(got.rank)))
        best = min((m, c) for c, (m, o) in table.items() if o)
        assert tuple(places[0]["values"].values()) == best[1]
        for x in places:
            me = tuple(x["values"].values())
            around = [(*me[:j], axis[k], *me[j + 1:]) for j, axis in enumerate(axes) for k in (axis.index(me[j]) - 1, axis.index(me[j]) + 1) if 0 <= k < len(axis)]
            run = [table[c] for c in around if c in table]
            hold = sum(o for _, o in run)
            assert x["beside"] == {"how": "steps", "hold": hold, "run": len(run), "all": len(around), "worst": pytest.approx(max(m for m, _ in run)) if run else None}
            assert sorted(tuple(u.values()) for u in x["unrun"]) == sorted(c for c in around if c not in table)
            whole = len(run) == len(around)
            true = {"solid": whole and hold == len(run), "single": whole and not hold, "edge": 0 < hold < len(run) or not whole and hold < len(run), "unknown": not whole and hold == len(run)}          # (one that fails is enough, whatever the rest are)
            assert true[x["stands"]], (seed, x)
            stands.add(x["stands"])
        for x in places[1:]:
            if x["separate"] == "yes":
                for y in places[:1]:
                    assert not _path_if_all_the_rest_held(axes, table, tuple(y["values"].values()), tuple(x["values"].values())), (seed, x)
            apart.add(x["separate"])
    assert stands >= ({"solid", "edge"} if not missing else {"unknown", "edge"}) and ("unknown" in apart if missing else apart == {"yes"})


def mission():
    """One place that is solid and breaks when payload is 120; one on a single value that does not."""
    rows = []
    for az, di, ga, wind, load in itertools.product(range(20, 141, 20), range(1000, 2251, 250), (.6, 1, 1.4, 1.8), (0, 5), (80, 100, 120)):
        m = 8 + abs(az - 60) * .35 + abs(di - 1750) * .02 + abs(ga - 1.4) * 12 + wind * .7 + max(0, load - 100) * 1.1
        if (az, di, ga) == (120, 1250, 1.8):
            m = 9 + wind * .6 + abs(load - 100) * .1
        rows.append(dict(azimuth=az, distance=di, gain=ga, wind=wind, payload=load, miss=round(m, 3)))
    return pd.DataFrame(rows)


LIMIT = (("miss", "<=", 30),)
KNOWN = {"assume": ["payload"], "assumed": {"payload": 100}, "prefer": {"gain": 1}}


def test_the_way_he_concludes():
    df = mission()
    p, a, q = ask(df, LIMIT, **KNOWN)
    c = conclusion(p, a, q)
    assert c["state"] == "ok" and [x["stands"] for x in c["places"]] == ["solid", "single"] and c["places"][1]["separate"] == "yes"
    assert c["best"]["judged"]["text"] == "miss is 11.5 at the worst wind of 0 and 5, with payload 100."
    h = c["assumptions"][0]
    assert (h["hurts"], h["said"]["code"], h["other"]) == (120, "assume_breaks", {"n": 2, "goal": 14, "stands": "single"}) and h["other_said"]["code"] == "assume_other_single"
    at = df[df.payload == 120].groupby(["azimuth", "distance", "gain"]).miss.max()
    for x in h["lines"]:
        k = c["places"][x["n"] - 1]["values"]
        assert all(q_["goal"] == at[q_["x"], k["distance"], k["gain"]] for q_ in x["points"])
    # the preferred value: the best solid one that has it, and its price
    v = c["preferred"][0]
    assert v["values"] == {"azimuth": 60, "distance": 1750, "gain": 1} and v["price"] == pytest.approx(4.8) and v["said"]["code"] == "prefer_solid"
    assert c["picture"]["input"] == "azimuth" and [x["code"] for x in c["picture"]["title"]] == ["pic_stays", "pic_alone"]      # (azimuth 60 holds there too)
    assert lines_of(c)[0] == "★ azimuth 60, distance 1750, gain 1.4" and any(x.startswith("★ azimuth = 60, distance = 1750, gain = 1.4: miss is 11.5") for x in lines_of(c))
    # no assumed value: it must hold in all three, as any scenario - and the best is another
    p, a, q = ask(df, LIMIT, assume=["payload"])
    c = conclusion(p, a, q)
    assert c["places"][0]["values"]["azimuth"] == 120 and "payload = 80, 100, 120" in c["best"]["judged"]["text"]
    # nothing was declared: nothing is told of it; asked by hand it is
    p, a, q = ask(df[df.payload == 100], LIMIT)
    c = conclusion(p, a, q)
    assert c["assumptions"] == [] and c["preferred"] == [] and "payload 100" in c["best"]["judged"]["text"]
    assert what_if(p, a, q, "wind", 0)["values"][0]["places"][0]["goal"] == 8 and what_if(p, a, q, "gain", .6)["kind"] == "preferred"
    with pytest.raises(sweep.QuestionError, match="No run has"):
        what_if(p, a, q, "wind", 7)


def test_what_is_not_known_is_not_said():
    df = mission()
    # inputs without steps: the closest are told, never "solid", and no other place
    r = np.random.default_rng(1)
    s = pd.DataFrame({"x": r.random(80), "y": r.random(80)}).assign(miss=lambda d: d.x + d.y, ok=1)
    c = conclusion(*ask(s))
    assert [x["stands"] for x in c["places"]] == ["nearest"] and c["places"][0]["said"]["text"] == "The 5 nearest: 5 meet the limit." and c["picture"]["input"] == "x" and not c["picture"]["inputs"]
    # ... and with no limit nothing meets one: "no limit is set", and beside it "The 5 nearest: 5 meet the limits"
    p, a, q = ask(s, ())
    c = conclusion(p, a, q)
    assert c["places"][0]["said"]["code"] == "nearest_worst" and c["places"][0]["stands"] is None and "no limit is set" in c["head"]["text"] and "meet" not in c["head"]["text"]
    # no limit: nothing holds or fails
    c = conclusion(*ask(df, (), **KNOWN))
    assert len(c["places"]) == 1 and c["places"][0]["stands"] is None and c["places"][0]["said"]["code"] == "beside_worst" and c["assumptions"][0]["said"]["code"] == "assume_plain"
    # each combination measured in one wind only: no best over them
    c = conclusion(*ask(df[(df.wind == 0) == (df.azimuth <= 80)], LIMIT, **KNOWN))
    assert c["state"] == "by_scenario" and c["best"] is None and c["places"] == []
    # one neighbour was run in one wind of two: it is not one that was run
    p, a, q = ask(df[~((df.azimuth == 40) & (df.distance == 1750) & (df.gain == 1.4) & (df.wind == 5))], LIMIT, **KNOWN)
    x = conclusion(p, a, q)["places"][0]
    assert x["stands"] == "unknown" and x["unrun"] == [{"azimuth": 40, "distance": 1750, "gain": 1.4}] and x["unrun_runs"] == 2
    # the best was never run at the other payload
    c = conclusion(*ask(df[~((df.payload != 100) & df.azimuth.isin((60, 120)))], LIMIT, **KNOWN))
    assert c["assumptions"][0]["said"]["code"] == "assume_unrun" and c["assumptions"][0]["hurts"] is None
    # none holds: the closest, and by which limit
    c = conclusion(*ask(df, (("miss", "<=", 11),), **KNOWN))
    assert c["state"] == "none_holds" and c["closest"]["breaks"][0]["value"] == 11.5 and "miss <= 11 (11.5)" in c["closest"]["said"]["text"]
    # a preferred value none has, one that no combination with it holds
    c = conclusion(*ask(df, (("miss", "<=", 15),), assume=["payload"], assumed={"payload": 100}, prefer={"gain": .6, "distance": 1800}))
    assert [x["said"]["code"] for x in c["preferred"]] == ["prefer_none", "prefer_unrun"]


def test_rounds_near_the_best_add_steps_and_do_not_cut_the_old_ones():
    d = pd.DataFrame(list(itertools.product(range(0, 101, 20), range(0, 101, 20))) + [(50, 40), (60, 50), (60, 30)], columns=["x", "y"]).astype(float)
    d["miss"] = ((d.x - 60) ** 2 + (d.y - 40) ** 2) / 100
    c = conclusion(*ask(d, (("miss", "<=", 9),)))
    # one step from (60, 40): the new values where they were run, the old one where nothing was added between
    assert len(c["places"]) == 1 and c["places"][0]["beside"] == {"how": "steps", "hold": 4, "run": 4, "all": 4, "worst": 4}
    assert c["places"][0]["area"] == 12


def test_the_decision_is_kept_and_what_beats_it_is_said():
    df = mission()
    p, a, q = ask(df, LIMIT, **KNOWN)
    d = decide(p, a, q, {"azimuth": 60, "distance": 1750, "gain": 1}, "lighter on the motors")
    assert d["goal"] == 16.3 and d["best"]["goal"] == 11.5 and d["why"] == "lighter on the motors"
    c = conclusion(p, a, {**q, "chosen": d})["chosen"]
    assert c["beaten_by"] is None and c["said"]["code"] == "chosen_stands"        # the star was passed over on purpose
    more = pd.concat([df, df[(df.azimuth == 60) & (df.distance == 1750)].assign(gain=1.2, miss=lambda x: x.miss * 0 + 9)], ignore_index=True)
    c = conclusion(*(lambda x: (x[0], x[1], {**x[2], "chosen": d}))(ask(more, LIMIT, **KNOWN)))["chosen"]
    assert c["beaten_by"]["values"]["gain"] == 1.2 and c["said"]["code"] == "chosen_beaten"
    c = conclusion(*(lambda x: (x[0], x[1], {**x[2], "chosen": d}))(ask(df, (("miss", "<=", 12),), **KNOWN)))["chosen"]
    assert c["said"]["code"] == "chosen_fails"
    c = conclusion(*(lambda x: (x[0], x[1], {**x[2], "chosen": d}))(ask(df[df.gain != 1], LIMIT, **KNOWN)))["chosen"]
    assert c["said"]["code"] == "gone_table_any" and c["now"] is None
    with pytest.raises(ValueError, match="No combination"):
        decide(p, a, q, {"azimuth": 61, "distance": 1750, "gain": 1})


def test_a_study_one_star_everywhere_and_study_choose(tmp_path, capsys):
    from fastapi.testclient import TestClient
    from app.main import app
    from signalviewer.cli import main
    from svcore.sweeps_common import rank
    df = mission()
    runs = [f"r{i}" for i in range(len(df))]
    (tmp_path / "next").mkdir()
    kept = tmp_path / "next" / "collected_T1.csv"
    df.assign(run_id=runs, round=1, state="done").to_csv(kept, index=False)
    inputs = ["azimuth", "distance", "gain"]
    doc = {"version": 1, "name": "s", "shared": [{"name": c} for c in inputs],
           "tables": [{"id": "T1", "paths": ["next/collected_T1.csv"], "roles": {**{c: "shared" for c in inputs}, "wind": "scenario", "payload": "scenario", "miss": "output"},
                       "objective": {"expr": "miss", "sense": "min"}, "constraints": ["miss <= 30"], "assume": ["payload"]}],
           "search": {"params": {c: {"values": sorted(map(float, df[c].unique()))} for c in inputs}}, "assumed": {"payload": 100}, "prefer": {"gain": 1},
           "history": [{"round": 1, "proposals": [{"table": "T1", "run_id": i, "state": "done", "values": r} for i, r in zip(runs, df.drop(columns="miss").to_dict("records"))]}]}
    path = tmp_path / "s.svstudy.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    top = rank(studies.load(str(path)))["rows"][0]                                 # the loop's star is judged at payload 100 too
    assert top["values"] == {"azimuth": 60, "distance": 1750, "gain": 1.4} and top["score"] == 11.5

    def cli(*args):
        code = main([*args, "--json"])
        return code, json.loads(capsys.readouterr().out)
    code, r = cli("study-choose", str(path), "azimuth=60,distance=1750,gain=1", "--why", "lighter")
    assert code == 0 and r["chosen"]["why"] == "lighter" and r["chosen"]["now"]["stands"] == "solid"
    assert main(["study-choose", str(path), "gain=1"]) == 1 and "No combination" in capsys.readouterr().err
    c = cli("study-show", str(path))[1]["conclusion"]
    assert c == cli("study-rank", str(path))[1]["conclusion"] == cli("sweep", str(kept), "--goal", "miss:min", "--condition", "miss <= 30")[1]["conclusion"]
    assert c["chosen"]["set"]["gain"] == 1 and {"n": 168, "of": 168, "more": 0}.items() <= c["tried"].items() and c["assumptions"][0]["hurts"] == 120
    web = TestClient(app)
    t = web.post("/api/sweep/open", json={"path": str(kept)}).json()
    q = {"roles": {**{c: "param" for c in inputs}, "wind": "hold", "payload": "hold", "miss": "output", "run_id": "id", "round": "id", "state": "ignore"},
         "goal": {"column": "miss", "direction": "min"}, "conditions": [{"column": "miss", "op": "<=", "value": 30}], "study": {"path": str(path), "table": "T1"}}
    page = web.post("/api/sweep/conclusion", json={"id": t["id"], "question": q}).json()
    assert page.pop("next") == [] and page["chosen"].pop("next") is None and page == c
    w = web.post("/api/sweep/what-if", json={"id": t["id"], "question": q, "column": "payload", "value": 80}).json()
    assert w["kind"] == "assumption" and w["values"][0]["places"][0]["goal"] == 11.5
    b = web.post("/api/sweep/choose", json={"id": t["id"], "question": q, "set": c["best"]["values"]}).json()
    assert b["goal"] == 11.5 and b["why"] == ""
    assert main(["study-choose", str(path), "none"]) == 0 and "chosen" not in json.loads(path.read_text(encoding="utf-8"))


def test_a_goal_of_two_and_a_formula_are_the_studys_own(tmp_path):
    from svcore.sweep.from_study import conclusion_of_study
    from svcore.sweeps_common import rank
    df = mission().assign(time_s=lambda d: d.distance / 90 + d.gain)
    df[df.payload == 100].drop(columns="payload").to_csv(tmp_path / "t.csv", index=False)
    inputs = ["azimuth", "distance", "gain"]
    from svcore.objective import expression
    terms = [{"column": "miss", "direction": "min", "weight": 2, "lo": 8, "hi": 60}, {"column": "time_s", "direction": "min", "weight": 1, "lo": 10, "hi": 27}]
    for n, (goal, limits) in enumerate((({"expr": expression(terms), "sense": "min", "terms": terms, "made": expression(terms)}, ["miss <= 30"]),
                                        ({"expr": "miss + 2 * time_s", "sense": "min"}, ["miss + time_s <= 45", "25 >= time_s"]))):
        doc = {"version": 1, "name": "s", "shared": [{"name": c} for c in inputs],
               "tables": [{"id": "T1", "paths": ["t.csv"], "roles": {**{c: "shared" for c in inputs}, "wind": "scenario", "miss": "output", "time_s": "output"},
                           "objective": goal, "constraints": limits}]}
        path = tmp_path / f"s{n}.svstudy.json"
        path.write_text(json.dumps(doc), encoding="utf-8")
        s = studies.load(str(path))
        top = rank(s)["rows"][0]
        c = conclusion_of_study(s)
        assert c["best"]["values"] == top["values"] and c["state"] == "ok"
    assert os.path.exists(tmp_path / "t.csv")


# ------------------------------------------------------------------ people test, round 2 (rule W; their program: docs/dev/reviews/sf/people_test/round2)

def program(extra=()):
    """What Tal ran: every typed value, and the steps beside the best that rounds near it added."""
    typed = list(itertools.product(range(20, 141, 20), range(1000, 2251, 250), (1., 1.4, 1.8)))
    rows = []
    for (az, di, ga), wind, load in itertools.product([*typed, *extra], (0, 5), (80, 100, 120)):
        wide = 8 + abs(az - 65) * .28 + abs(di - 1800) / 70 + 9 * abs(ga - 1.4) + (1.15 * (load - 100) if load > 100 else 0)
        lone = 9 + 1.6 * abs(az - 120) + abs(di - 1250) / 12 + 45 * abs(ga - 1.8) + .1 * abs(load - 100)
        rows.append(dict(azimuth=az, distance=di, gain=ga, wind=wind, payload=load, miss=round(min(wide, lone) + .8 * wind, 3)))
    return pd.DataFrame(rows)


BESIDE = [(110, 1250, 1.8), (130, 1250, 1.8), (120, 1125, 1.8), (120, 1375, 1.8), (120, 1250, 1.6)]
MINE = {"set": {"azimuth": 60, "distance": 1750, "gain": 1}, "why": "gain 1", "when": "", "goal": 17.714, "best": {"set": {"azimuth": 120, "distance": 1250, "gain": 1.8}, "goal": 13}}


def test_the_facts_of_a_decision_are_the_chosen_ones():
    c = conclusion(*ask(program(BESIDE), LIMIT, assume=["payload"], assumed={"payload": 100}, chosen=MINE))
    x = c["chosen"]
    assert c["places"][0]["goal"] == 13 and x["now"]["is"] is None                          # the star is the best, never the chosen
    assert x["now"]["goal"] == 17.714 and x["now"]["judged"]["text"].startswith("miss is 17.71 at the worst wind") and x["now"]["stands"] == "solid"
    assert [(v["value"], v["holds"]) for v in x["assumptions"][0]["values"]] == [(80, True), (120, False)]
    assert x["changes"]["state"] == "breaks" and x["changes"]["said"][0]["text"] == "If payload is 120, ✓ breaks the limit: miss is 40.71."
    # the value on the card is the one that breaks a shown place (80 was harmless), and each is told by its own number
    a = c["assumptions"][0]
    assert a["hurts"] == 120 and a["said"]["args"]["n"] == "chosen" and {s["args"]["n"]: s["code"] for s in a["each"]} == {"*": "assume_worse", 2: "assume_breaks", "chosen": "assume_breaks"}
    at = next(v for v in a["values"] if v["value"] == 120)
    assert at["chosen"]["goal"] == 40.714 and not at["chosen"]["holds"] and [p["holds"] for p in at["places"]] == [True, False]
    # its own line and point in the picture
    j = c["picture"]["input"]
    own = c["picture"]["chosen"][j]
    assert next(p for p in own if p["x"] == MINE["set"][j])["goal"] == 17.714 and next(p for p in a["chosen_line"] if p["x"] == MINE["set"][j])["goal"] == 40.714
    # one small table: who x payload
    t = c["table"]
    assert (t["kind"], t["column"], t["assumed"], t["values"]) == ("assumption", "payload", 100, [80, 100, 120])
    assert [(r_["who"], [y["goal"] for y in r_["cells"]], [y["holds"] for y in r_["cells"]]) for r_ in t["rows"]] == [
        ("chosen", [17.714, 17.714, 40.714], [True, True, False]), ("best", [15, 13, 15], [True] * 3), ("second", [14.114, 14.114, 37.114], [True, True, False])]
    # the report opens with the chosen one's own facts too
    from types import SimpleNamespace
    from app.reportparts_sweep_lead import lead
    text = []
    lead(SimpleNamespace(lang="en", say=text.append), c)
    text = "\n".join(text)
    assert "miss is 17.71 at the worst wind" in text and "If payload is 120, the chosen one breaks the limit: miss is 40.71." in text and "13" not in text.replace("The best one is lower: 13, at azimuth 120, distance 1250, gain 1.8.", "")      # (G4: told as the best's, once)
    # the same one chosen as is the star: it is told once
    c = conclusion(*ask(program(BESIDE), LIMIT, assume=["payload"], assumed={"payload": 100}, chosen={"set": MINE["best"]["set"]}))
    assert c["chosen"]["now"]["is"] == 1 and [r_["who"] for r_ in c["table"]["rows"]] == ["chosen", "second"]


def test_nothing_changes_it_is_said_only_when_all_was_tried():
    q = {"assume": ["payload"], "assumed": {"payload": 100}}

    def of(df, **more):
        return conclusion(*ask(df, (("miss", "<=", 60),), **{**q, "chosen": MINE, **more}))["chosen"]["changes"]
    whole = program()
    got = of(whole)
    assert got["state"] == "none" and got["said"][0]["text"] == "Nothing that was tried changes the decision: it meets the limit at every other payload, and so do all 5 one step away."
    here = (whole.azimuth == 60) & (whole.distance == 1750) & (whole.gain == 1)
    got = of(whole[~(here & (whole.payload == 80))])
    assert got["state"] == "unknown" and [s["code"] for s in got["said"]] == ["change_unrun_at"]
    got = of(whole[~((whole.azimuth == 40) & (whole.distance == 1750) & (whole.gain == 1))])
    assert got["state"] == "unknown" and [s["code"] for s in got["said"]] == ["change_unrun_beside_1"]
    # a neighbour that was run and fails: said by its value
    got = conclusion(*ask(whole, (("miss", "<=", 22),), **q, chosen=MINE))["chosen"]["changes"]
    assert got["state"] == "breaks" and got["said"][-1]["code"] == "change_beside" and [x["text"] for x in got["said"][-1]["args"]["items"]] == ["azimuth = 40"]
    # no limit, or no step and no assumption: nothing is known to say
    assert conclusion(*ask(whole, (), **q, chosen=MINE))["chosen"]["changes"]["state"] is None
    r = np.random.default_rng(1)
    s = pd.DataFrame({"x": r.random(40), "y": r.random(40)}).assign(miss=lambda d: d.x + d.y)
    one = {"x": s.x[0], "y": s.y[0]}
    assert conclusion(*ask(s, (("miss", "<=", 9),), chosen={"set": one}))["chosen"]["changes"]["state"] == "unknown"


def test_the_picture_opens_where_the_best_is_narrowest():
    # azimuth 110 and 130 hold, 100 and 140 do not; both next gains hold easily
    d = pd.DataFrame(list(itertools.product((100, 110, 120, 130, 140), (1.2, 1.4, 1.6, 1.8, 2.0))), columns=["azimuth", "gain"])
    d["miss"] = 10 + (d.azimuth - 120).abs() * .9 + (d.gain - 1.6).abs() * 20
    c = conclusion(*ask(d, (("miss", "<=", 19.5),)))
    assert c["best"]["values"] == {"azimuth": 120, "gain": 1.6} and c["picture"]["input"] == "azimuth"
    # Omer's: along azimuth the next step still holds and takes nearly all the room (29 of 30), along gain a little of it
    beside = [(az, 1250, 1.8) for az in (100, 110, 130)] + [(120, 1250, g) for g in (1.7, 1.9)] + [(120, di, 1.8) for di in (1200, 1300)]
    c = conclusion(*ask(program(beside)[lambda x: ~((x.azimuth == 100) & (x.distance == 1250))], LIMIT, assumed={"payload": 100}, assume=["payload"]))
    assert c["best"]["values"]["azimuth"] == 120 and c["picture"]["input"] == "azimuth"
    # both break at the next step: the steeper; nothing fails: the steepest
    d["miss"] = 10 + (d.azimuth - 120).abs() * .9 + (d.gain - 1.6).abs() * 60
    assert conclusion(*ask(d, (("miss", "<=", 15),)))["picture"]["input"] == "gain"
    # not run is not narrow: the next azimuths were never tried
    e = d[~d.azimuth.isin((110, 130)) & ~((d.azimuth != 120) & (d.gain != 1.6))].assign(miss=lambda x: 10 + (x.gain - 1.6).abs() * 20 + (x.azimuth - 120).abs() / 10)
    p, a, q = ask(e, (("miss", "<=", 15),))
    got = _Read(p, a, q, Space(None, 0, {"azimuth": [100., 110, 120, 130, 140], "gain": [1.2, 1.4, 1.6, 1.8, 2.0]}))
    from svcore.sweep.conclusion import _picture
    assert _picture(got, _places(got, int(np.nanargmin(got.rank))))["input"] == "gain"


def test_tried_is_never_more_than_there_are():
    c = conclusion(*ask(program(BESIDE), LIMIT))
    assert {"n": 131, "of": None, "more": 0}.items() <= c["tried"].items()
    p, a, q = ask(program(BESIDE), LIMIT)
    s = studies.loads(json.dumps({"version": 1, "tables": [{"id": "T"}], "search": {"params": {"azimuth": {"text": "20:20:140"}, "distance": {"text": "1000:250:2250"}, "gain": {"text": "1, 1.4, 1.8"}}}}))
    assert {"n": 126, "of": 126, "more": 5}.items() <= conclusion(p, a, q, s)["tried"].items()


def designs():
    """Rina's: each combination measured at one wind; design_C was sent 40 of them, the others 100."""
    r = np.random.default_rng(3)
    out = []
    for name, n, bias in (("design_A", 100, 0), ("design_B", 100, 2), ("design_C", 40, 6)):
        out.append(pd.DataFrame({"Kp": np.arange(n) / 10 + bias / 100, "Ki": r.random(n).round(3), "wind": np.arange(n) % 2 * 5, "miss": (10 + bias + 4 * r.normal(size=n)).round(3), "_source": name}))
    return pd.concat(out, ignore_index=True)


def test_ready_tables_measured_at_one_wind_each():
    df = designs()
    q = {"roles": {"Kp": "param", "Ki": "param", "_source": "param", "wind": "hold", "miss": "output"}, "goal": {"column": "miss", "direction": "min"},
         "conditions": [{"column": "miss", "op": "<=", "value": 12}]}
    p = sweep.prepare(df, q)
    a = sweep.answer(p, q)
    ok = df.miss <= 12
    # holds = where it was measured: the count under the limit, on top and per set are one number
    assert a["conditions"][0]["met"] == a["counts"]["held"] == int(ok.sum()) == int((a["data"]["#holds"] == 1).sum()) == a["counts"]["holding"]
    c = conclusion(p, a, q)
    t = c["by_table"]
    assert t["columns"] == ["wind"] and t["values"] == [{"wind": 0}, {"wind": 5}] and [x["table"] for x in t["rows"]] == ["design_A", "design_B", "design_C"]
    for x in t["rows"]:
        mine = df[df._source == x["table"]]
        assert (x["n"], x["holding"]) == (len(mine), int((mine.miss <= 12).sum()))
        for cell, w in zip(x["cells"], (0, 5)):
            at = mine[mine.wind == w]
            assert (cell["n"], cell["holding"], cell["best"]["goal"]) == (len(at), int((at.miss <= 12).sum()), at[at.miss <= 12].miss.min())
            assert cell["pct"] == pytest.approx(100 * (at.miss <= 12).mean()) and cell["best"]["values"]["Kp"] == at.loc[at.miss.idxmin()].Kp
    assert next(x for x in c["facts"] if x["code"] == "unequal")["text"] == "design_C has 40 combinations, the others 100."
    # every set in every wind: the same count as ever, and no fact where the tables are alike
    both = pd.concat([df[df._source != "design_C"].assign(wind=w) for w in (0, 5)], ignore_index=True)
    p = sweep.prepare(both, q)
    a = sweep.answer(p, q)
    assert a["conditions"][0]["met"] == a["counts"]["holding"] == a["counts"]["held"] and not [x for x in conclusion(p, a, q)["facts"] if x["code"] == "unequal"]
    assert conclusion(*ask(program(), LIMIT))["by_table"] is None


def test_one_count_of_neighbours(tmp_path):
    """The open combination says what the place says; the ranking's own two counts are gone."""
    from fastapi.testclient import TestClient
    from app.main import app
    df = program()[lambda d: d.payload == 100].drop(columns="payload")
    df.to_csv(tmp_path / "t.csv", index=False)
    web = TestClient(app)
    t = web.post("/api/sweep/open", json={"path": str(tmp_path / "t.csv")}).json()
    q = {"roles": {**{c: "param" for c in ("azimuth", "distance", "gain")}, "wind": "hold", "miss": "output"}, "goal": {"column": "miss", "direction": "min"},
         "conditions": [{"column": "miss", "op": "<=", "value": 30}]}
    c = web.post("/api/sweep/conclusion", json={"id": t["id"], "question": q}).json()
    for x in c["places"]:
        d = web.post("/api/sweep/set", json={"id": t["id"], "question": q, "set": x["set"]}).json()
        assert (d["stands"], d["beside"], d["stands_said"]) == (x["stands"], x["beside"], x["said"])
    names = [s["name"] for s in web.post("/api/sweep/evaluate", json={"id": t["id"], "question": q}).json()["sets"]]
    assert "#neighbours" not in names and "#tolerance" not in names


def test_look_closer_is_around_the_best_and_around_the_chosen(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    from svcore import around
    df = program()
    runs = [f"r{i}" for i in range(len(df))]
    (tmp_path / "next").mkdir()
    kept = tmp_path / "next" / "collected_T1.csv"
    df.assign(run_id=runs, round=1, state="done").to_csv(kept, index=False)
    inputs = ["azimuth", "distance", "gain"]
    doc = {"version": 1, "name": "s", "shared": [{"name": c} for c in inputs], "launcher": {"submit": ["Program", "{{azimuth}}"]},
           "tables": [{"id": "T1", "paths": ["next/collected_T1.csv"], "roles": {**{c: "shared" for c in inputs}, "wind": "scenario", "payload": "scenario", "miss": "output"},
                       "objective": {"expr": "miss", "sense": "min"}, "constraints": ["miss <= 30"], "assume": ["payload"]}],
           "search": {"params": {"azimuth": {"text": "20:20:140"}, "distance": {"text": "1000:250:2250"}, "gain": {"text": "1, 1.4, 1.8"}}}, "assumed": {"payload": 100}, "chosen": MINE,
           "history": [{"round": 1, "proposals": [{"table": "T1", "run_id": i, "state": "done", "values": r} for i, r in zip(runs, df.drop(columns="miss").to_dict("records"))]}]}
    path = tmp_path / "s.svstudy.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    web = TestClient(app)
    t = web.post("/api/sweep/open", json={"path": str(kept)}).json()
    q = {"roles": {**{c: "param" for c in inputs}, "wind": "hold", "payload": "hold", "miss": "output", "run_id": "id", "round": "id", "state": "ignore"},
         "goal": {"column": "miss", "direction": "min"}, "conditions": [{"column": "miss", "op": "<=", "value": 30}], "study": {"path": str(path), "table": "T1"}}
    c = web.post("/api/sweep/conclusion", json={"id": t["id"], "question": q}).json()
    s = studies.load(str(path))
    near = [x for x in c["next"] if x["how"] == "around"]
    assert [(x["runs"], x["error"]) for x in near] == [(around.look(s, "best")["runs"], None)] and near[0]["runs"] > 0
    assert (c["chosen"]["next"]["runs"], c["chosen"]["next"]["error"]) == (around.look(s, MINE["set"])["runs"], None) and c["chosen"]["now"]["goal"] == 17.714
    s.next.extra["around"] = {"not": inputs}
    studies.save(s)
    c = web.post("/api/sweep/conclusion", json={"id": t["id"], "question": q}).json()
    assert [(x["how"], x["runs"], x["error"]) for x in c["next"]] == [("around", 0, "all_unticked")]


# ------------------------------------------------------------------ people test, round 3

def test_a_sentence_that_names_a_combination_agrees_with_its_own_row():
    """T1: under the star stood "over the limit if payload is 120" - it was the second place's. Every sentence, everywhere."""
    codes = set()
    for seed in range(25):
        r = np.random.default_rng(seed)
        df = program() if seed == 0 else program().assign(miss=lambda d: d.miss + r.normal(0, 3, len(d)) + (d.payload == 80) * r.random() * 12)
        pick = df.sample(1, random_state=seed).iloc[0]
        c = conclusion(*ask(df, (("miss", "<=", 30),), assume=["payload"], assumed={"payload": 100}, prefer={"gain": 1},
                            chosen=MINE if seed == 0 else {"set": {k: pick[k] for k in ("azimuth", "distance", "gain")}}))
        rows = {x["n"]: dict(zip(c["table"]["values"], x["cells"])) for x in c["table"]["rows"]}
        name = {"*": 1, **{n: n for n in rows}}
        if c["chosen"]["now"]["is"]:
            name["chosen"] = c["chosen"]["now"]["is"]
        shown = [*c["places"], c["chosen"]["now"]]
        every = [*(s for x in shown for s in x["assume"]), *c["assumptions"][0]["each"], c["assumptions"][0]["said"], *c["chosen"]["changes"]["said"]]
        assert [len(x["assume"]) for x in shown] == [1] * len(shown)
        for s in every:
            a, code = s["args"], s["code"]
            if "n" not in a or code.startswith("change"):
                continue
            row = rows[name[a["n"]]]
            got = [row[v] for v in a.get("among") or [a["value"]]]
            codes.add(code)
            if "breaks" in code:
                assert got and all(g["holds"] is False for g in got), (seed, s)
            if code in ("own_holds", "assume_worse"):
                assert all(g["holds"] for g in got), (seed, s)
            if code == "own_holds":
                assert a["among"] == [80, 120]
            assert a["then"] == max(g["goal"] for g in got), (seed, s)
    assert codes >= {"own_holds", "own_breaks", "assume_breaks", "assume_worse"}
    c = conclusion(*ask(program(), LIMIT, assume=["payload"], assumed={"payload": 100}))
    assert c["places"][0]["assume"][0]["text"] == "With payload 80 and 120 ★ meets the limit too: miss is 15 at worst."


def test_the_title_the_axis_and_the_marks_are_one_object():
    c = conclusion(*ask(program(BESIDE), LIMIT, assume=["payload"], assumed={"payload": 100}, chosen=MINE))
    for name, x in c["picture"]["inputs"].items():
        assert [y["n"] for y in x["lines"]] == ["*", 2, "chosen"]
        for y in x["lines"]:
            assert next(p for p in y["points"] if p["x"] == y["x"])["goal"] == y["goal"]
        for t in x["title"]:
            assert t["args"]["input"] == name and t["args"].get("value") in (None, next(y["x"] for y in x["lines"] if y["n"] == t["args"]["n"]))


def test_the_lowest_and_the_solid_are_told_together():
    c = conclusion(*ask(program(BESIDE[2:4]), LIMIT, assume=["payload"], assumed={"payload": 100}))
    x = c["lead"]
    assert x["best"]["star"] and x["solid"]["stands"] == "solid" and x["cost"] == pytest.approx(1.114)
    assert x["said"]["text"] == "Lowest miss: 13, sensitive, at azimuth = 120, distance = 1250, gain = 1.8. Solid: 14.11, at azimuth = 60, distance = 1750, gain = 1.4: 1.114 more."
    assert c["places"][x["solid"]["n"] - 1]["values"] == x["solid"]["values"]
    # the solid one is beside the star's own area, not a place by itself: it is added, and said to be of the same area
    d = pd.DataFrame(list(itertools.product(range(9), range(5))), columns=["x", "y"]).assign(miss=lambda q: 10 + q.x + abs(q.y - 2))
    c = conclusion(*ask(d.assign(ok=(~((d.x == 0) & (d.y == 1))).astype(int))))
    assert c["places"][0]["stands"] == "edge" and c["lead"]["solid"]["n"] == 2 and c["places"][1]["separate"] == "no" and c["places"][1]["stands"] == "solid"
    assert conclusion(*ask(mission(), LIMIT, **KNOWN))["lead"] is None


def test_why_not_the_star_only_by_what_the_numbers_show():
    more = {"assume": ["payload"], "assumed": {"payload": 100}}
    w = conclusion(*ask(program(BESIDE[2:4]), LIMIT, **more, prefer={"gain": 1}, chosen=MINE))["chosen"]["why_not"]
    assert [x["code"] for x in w["reasons"]] == ["why_edge", "why_prefer"]
    assert w["said"]["text"] == "Why not ★ (azimuth 120, distance 1250, gain 1.8; miss 13): one step in azimuth and gain breaks the limit; it needs gain 1.8, not 1."
    # it stands as well and nothing is preferred: no reason is made up
    c = conclusion(*ask(mission(), LIMIT, **more, chosen={"set": {"azimuth": 60, "distance": 1750, "gain": 1}}))
    assert c["chosen"]["why_not"] is None


def test_every_limit_with_what_is_left():
    df = program()[lambda d: d.payload == 100].assign(overshoot=lambda d: 11.9 - (d.azimuth - 60).abs() / 100, margin=5.0)
    c = conclusion(*ask(df.drop(columns="payload"), (("miss", "<=", 30), ("overshoot", "<=", 12), ("margin", ">=", 2)), roles={**{k: "param" for k in ("azimuth", "distance", "gain")}, "wind": "hold",
                        "miss": "output", "overshoot": "output", "margin": "output"}, chosen={"set": {"azimuth": 60, "distance": 1750, "gain": 1}}))
    x = c["chosen"]["now"]["limits"]
    assert [(y["column"], y["value"], y["near"]) for y in x] == [("miss", 17.714, False), ("overshoot", 11.9, True), ("margin", 5, False)]
    assert x[1]["said"]["text"] == "overshoot is 11.9 of at most 12: only 0.1 left." and x[2]["said"]["text"] == "margin is 5, at least 2."


def test_the_open_combination_has_its_own_row():
    from svcore.sweep.conclusion import around_set
    p, a, q = ask(program(), LIMIT, assume=["payload"], assumed={"payload": 100})
    d = a["data"]
    i = next(i for i in range(p.n_sets) if (d["azimuth"][i], d["distance"][i], d["gain"][i]) == (60, 1750, 1))
    x = around_set(p, a, q, i)["assumptions"][0]
    assert x["values"] == [80, 100, 120] and [y["goal"] for y in x["cells"]] == [17.714, 17.714, 40.714] and x["said"]["text"] == "It breaks the limit if payload is 120: miss is 40.71."


def test_one_limit_is_the_limit_and_several_the_limits():
    def texts(limits):
        out = []

        def walk(x):
            if isinstance(x, dict):
                out.extend([x["text"]] if isinstance(x.get("text"), str) else [])
                x = list(x.values())
            for y in x if isinstance(x, list) else []:
                walk(y)
        walk(conclusion(*ask(program(BESIDE), limits, assume=["payload"], assumed={"payload": 100}, chosen=MINE)))
        return " ".join(out)
    one, two = texts(LIMIT), texts((*LIMIT, ("miss", ">=", -100)))
    assert "the limit" in one and "the limits" not in one and "the limits" in two
    assert not re.search(r"\bholds?\b", one + two)
