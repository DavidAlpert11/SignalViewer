"""Rules T - T3: the whole conclusion (svcore/sweep/conclusion.py). Every claim is held against the table itself, counted
here the slow and plain way: with runs that were not made, a study's list wider than what was run, inputs without steps,
scenarios missing, an assumption at its value, a preferred value, a decision."""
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
            true = {"solid": whole and hold == len(run), "single": whole and not hold, "edge": 0 < hold < len(run), "unknown": not whole}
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
    assert c["best"]["judged"]["text"] == "miss is 11.5 at worst over wind = 0, 5, with payload = 100."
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
    assert lines_of(c)[0].startswith("★ azimuth = 60, distance = 1750, gain = 1.4: miss is 11.5")
    # no assumed value: it must hold in all three, as any scenario - and the best is another
    p, a, q = ask(df, LIMIT, assume=["payload"])
    c = conclusion(p, a, q)
    assert c["places"][0]["values"]["azimuth"] == 120 and "payload = 80, 100, 120" in c["best"]["judged"]["text"]
    # nothing was declared: nothing is told of it; asked by hand it is
    p, a, q = ask(df[df.payload == 100], LIMIT)
    c = conclusion(p, a, q)
    assert c["assumptions"] == [] and c["preferred"] == [] and "payload = 100" in c["best"]["judged"]["text"]
    assert what_if(p, a, q, "wind", 0)["values"][0]["places"][0]["goal"] == 8 and what_if(p, a, q, "gain", .6)["kind"] == "preferred"
    with pytest.raises(sweep.QuestionError, match="No run has"):
        what_if(p, a, q, "wind", 7)


def test_what_is_not_known_is_not_said():
    df = mission()
    # inputs without steps: the closest are told, never "solid", and no other place
    r = np.random.default_rng(1)
    s = pd.DataFrame({"x": r.random(80), "y": r.random(80)}).assign(miss=lambda d: d.x + d.y, ok=1)
    c = conclusion(*ask(s))
    assert [x["stands"] for x in c["places"]] == ["nearest"] and c["places"][0]["said"]["text"] == "The 5 nearest: 5 hold." and c["picture"]["input"] is None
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
    c = conclusion(*ask(df[~((df.payload != 100) & (df.azimuth == 60))], LIMIT, **KNOWN))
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
    assert c["said"]["code"] == "chosen_gone" and c["now"] is None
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
    assert c["chosen"]["set"]["gain"] == 1 and c["tried"] == {"n": 168, "of": 168} and c["assumptions"][0]["hurts"] == 120
    web = TestClient(app)
    t = web.post("/api/sweep/open", json={"path": str(kept)}).json()
    q = {"roles": {**{c: "param" for c in inputs}, "wind": "hold", "payload": "hold", "miss": "output", "run_id": "id", "round": "id", "state": "ignore"},
         "goal": {"column": "miss", "direction": "min"}, "conditions": [{"column": "miss", "op": "<=", "value": 30}], "study": {"path": str(path), "table": "T1"}}
    page = web.post("/api/sweep/conclusion", json={"id": t["id"], "question": q}).json()
    assert page.pop("next") is None and page == c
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
