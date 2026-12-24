"""SX3: design choices nested to any depth - recognised in a table, answered branch by branch."""
import numpy as np
import pandas as pd
import pytest

from svcore import sweep
from svcore.sweep.evaluate import QuestionError
from svcore.sweep.options import answer_tree, leaves, recognise, tree_columns

TREE = {"column": "controller", "values": {
    "PID": {"params": ["kp"], "options": {"column": "filter_type", "values": {
        "A": {"params": ["fa"]}, "B": {"params": ["fb"]}}}},
    "LQR": {"params": ["q"]}}}


def two_levels() -> pd.DataFrame:
    """controller: PID {kp, filter_type: A {fa}, B {fb}}, LQR {q}; scenario wind; output err (smaller is better)."""
    rows = []
    for wind in (0, 5):
        for kp in (1, 2):
            for fa in (0.1, 0.2):
                rows.append(dict(controller="PID", kp=kp, filter_type="A", fa=fa, fb=np.nan, q=np.nan, wind=wind,
                                 err=3 - kp + fa + wind * 0.1, over=kp * 2.0))
            for fb in (1, 3):
                rows.append(dict(controller="PID", kp=kp, filter_type="B", fa=np.nan, fb=fb, q=np.nan, wind=wind,
                                 err=2.5 - kp * 0.5 + fb * 0.1 + wind * 0.1, over=kp * 2.0))
        for q in (10, 20, 30):
            rows.append(dict(controller="LQR", kp=np.nan, filter_type="-", fa=np.nan, fb=np.nan, q=q, wind=wind,
                             err=q / 10.0 + wind * 0.2, over=1.0))
    return pd.DataFrame(rows)


ROLES = {"controller": "param", "kp": "param", "filter_type": "param", "fa": "param", "fb": "param", "q": "param",
         "wind": "hold", "err": "output", "over": "output"}


def test_recognise_two_levels():
    t = recognise(two_levels(), ROLES)
    assert t is not None and t["column"] == "controller"
    pid = t["values"]["PID"]
    assert pid["params"] == ["kp"]
    assert pid["options"]["column"] == "filter_type"
    assert pid["options"]["values"]["A"] == {"params": ["fa"]}
    assert pid["options"]["values"]["B"] == {"params": ["fb"]}
    assert t["values"]["LQR"] == {"params": ["q"]}
    assert len(leaves(t)) == 3


def test_recognise_nothing_in_a_plain_grid():
    df = pd.DataFrame({"a": [1, 1, 2, 2], "b": [1, 2, 1, 2], "y": [1.0, 2, 3, 4]})
    assert recognise(df, {"a": "param", "b": "param", "y": "output"}) is None


def test_answer_tree_best_per_branch():
    q = {"roles": ROLES, "goal": {"column": "err", "direction": "min"}, "conditions": []}
    r = answer_tree(two_levels(), q, TREE, top=2)
    pid, lqr = r["children"]
    assert pid["value"] == "PID" and lqr["value"] == "LQR"
    a, b = pid["children"]
    # within a branch, every scenario must hold: the goal is its worst case (wind 5)
    assert a["best"]["params"] == {"kp": 2, "fa": 0.1}
    assert a["best"]["goal"] == pytest.approx(3 - 2 + 0.1 + 0.5)
    assert b["best"]["params"] == {"kp": 2, "fb": 1}
    assert b["best"]["goal"] == pytest.approx(1.5 + 0.1 + 0.5)
    assert lqr["best"]["params"] == {"q": 10}           # kp / fa / fb not applicable: not a parameter of LQR
    assert lqr["best"]["goal"] == pytest.approx(2.0)
    assert pid["bestChild"] == "A" and pid["best"]["goal"] == pytest.approx(1.6)
    assert r["bestChild"] == "PID" and r["bestLeaf"] == "controller=PID / filter_type=A"
    assert lqr["price"] == pytest.approx(0.4) and pid["price"] == 0 and pid["isBest"]


def test_answer_tree_none_holds_gives_the_closest():
    q = {"roles": ROLES, "goal": {"column": "err", "direction": "min"},
         "conditions": [{"column": "over", "op": "<=", "value": 0.5, "mode": "all"}]}
    r = answer_tree(two_levels(), q, TREE)
    lqr = r["children"][1]
    assert lqr["best"] is None and lqr["closest"] is not None
    assert r["best"] is None
    pid = r["children"][0]
    assert pid["closest"]["branch"].startswith("controller=PID")


def test_a_choice_without_the_goal_meets_the_limits_as_the_answer_says():
    """Tables A and B, a goal only B has: Results counted those of A within the limits, and the design choices said 0."""
    d = pd.DataFrame([[t, a, w, 5 * a, a if t == "B" else np.nan] for t in "AB" for a in (1, 2, 3) for w in ((0, 5)[a % 2],)], columns=["t", "a", "wind", "over", "heat"])
    tree = {"column": "t", "values": {x: {"params": []} for x in "AB"}}
    for wind in ("hold", "ignore"):
        q = {"roles": {"t": "param", "a": "param", "wind": wind, "over": "output", "heat": "output"}, "goal": {"column": "heat", "direction": "min"},
             "conditions": [{"column": "over", "op": "<=", "value": 10}], "options": tree}
        whole = sweep.answer(sweep.prepare(d, q), q)["data"]
        want = {x: int(((whole["#holds"] == 1) & (np.asarray(whole["t"], object) == x)).sum()) for x in "AB"}
        got = {x["value"]: x for x in answer_tree(d, q)["children"]}
        assert {k: x["holding"] for k, x in got.items()} == want == {"A": 2, "B": 2} and got["A"]["best"] is None
        assert wind == "ignore" or sum(x["holding"] for x in got["A"]["each"]) == 2


def test_answer_tree_names_a_missing_column():
    q = {"roles": ROLES, "goal": {"column": "err", "direction": "min"}}
    bad = {"column": "controller", "values": {"PID": {"params": ["kd"]}, "LQR": {"params": ["q"]}}}
    with pytest.raises(QuestionError, match="kd"):
        answer_tree(two_levels(), q, bad)
    assert tree_columns(TREE) == ({"controller", "filter_type"}, {"kp", "fa", "fb", "q"})


def test_routes(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)
    p = tmp_path / "tree.csv"
    two_levels().to_csv(p, index=False)
    r = client.post("/api/sweep/open", json={"path": str(p)}).json()
    t = client.post("/api/sweep/options/recognise", json={"id": r["id"], "roles": ROLES}).json()["tree"]
    assert t["column"] == "controller" and t["values"]["PID"]["options"]["column"] == "filter_type"
    q = {"roles": ROLES, "goal": {"column": "err", "direction": "min"}, "options": t}
    a = client.post("/api/sweep/options", json={"id": r["id"], "question": q}).json()
    assert a["bestLeaf"] == "controller=PID / filter_type=A"
    bad = client.post("/api/sweep/options", json={"id": r["id"], "question": {**q, "goal": None}})
    assert bad.status_code == 400 and "goal" in bad.json()["detail"]


def test_conditions_per_branch():
    """A condition on an output only PID has is not applicable on LQR; a condition can name its branch."""
    df = two_levels()
    df["windup"] = np.where(df["controller"] == "PID", df["kp"] * 1.0, np.nan)     # PID only
    q = {"roles": {**ROLES, "windup": "output"}, "goal": {"column": "err", "direction": "min"},
         "conditions": [{"column": "windup", "op": "<=", "value": 1.5, "mode": "all"}]}
    r = answer_tree(df, q, TREE)
    pid, lqr = r["children"]
    assert lqr["best"]["params"] == {"q": 10} and lqr["notApplicable"] == ["windup"]
    assert pid["children"][0]["best"]["params"]["kp"] == 1                     # kp 2 breaks windup <= 1.5
    q2 = {**q, "conditions": [{"column": "over", "op": "<=", "value": 0.5, "mode": "all", "branch": "controller=LQR"}]}
    r2 = answer_tree(df, q2, TREE)
    assert r2["children"][0]["best"] is not None and r2["children"][1]["best"] is None   # only LQR must hold it


def test_the_whole_table_judges_a_branch_condition_only_in_its_branch():
    from svcore.sweep.evaluate import answer, prepare
    df = two_levels()
    q = {"roles": ROLES, "goal": {"column": "err", "direction": "min"}, "options": TREE,
         "conditions": [{"column": "over", "op": "<=", "value": 0.5, "mode": "all", "branch": "controller=LQR"}]}
    a = answer(prepare(df, q), q)
    d = a["data"]
    ctrl = [df["controller"].iloc[i] for i in prepare(df, q).first_row]
    assert all(h == 1 for h, c in zip(d["#holds"], ctrl) if c == "PID")       # outside the branch: not judged
    assert all(h == 0 for h, c in zip(d["#holds"], ctrl) if c == "LQR")


def _by_table() -> pd.DataFrame:
    """Two tables put together, every combination at one wind only: design_B is the best in calm air, design_A in wind."""
    rows = [("design_A.csv", 1, 0, 5.0), ("design_A.csv", 2, 0, 4.0), ("design_A.csv", 3, 5, 6.0),
            ("design_B.csv", 4, 0, 3.0), ("design_B.csv", 5, 5, 8.0), ("design_B.csv", 6, 5, 30.0)]
    return pd.DataFrame(rows, columns=["_source", "kp", "wind", "fuel"])


BY_TABLE = {"roles": {"_source": "param", "kp": "param", "wind": "hold", "fuel": "output"}, "goal": {"column": "fuel", "direction": "min"},
            "conditions": [{"column": "fuel", "op": "<=", "value": 10, "mode": "all"}],
            "options": {"column": "_source", "values": {"design_A.csv": {"params": []}, "design_B.csv": {"params": []}}}}


def test_measured_in_some_scenarios_only_no_best_over_all():
    """K3: a choice's calm wind is not set against another's strong one - the best in each wind, no price and no best over all."""
    r = answer_tree(_by_table(), BY_TABLE)
    assert r["where"] and r["best"] is None and r["bestChild"] is None and r["bestLeaf"] is None
    a, b = r["children"]
    assert all(x["price"] is None and x["pricePct"] is None and x["isBest"] is False for x in (a, b))
    assert [(e["at"]["wind"], e["goal"], e["holding"], e["sets"], bool(e["star"])) for e in a["each"]] == [(0, 4.0, 2, 2, False), (5, 6.0, 1, 1, True)]
    assert [(e["at"]["wind"], e["goal"], e["holding"], e["sets"], bool(e["star"])) for e in b["each"]] == [(0, 3.0, 1, 1, True), (5, 8.0, 1, 2, False)]


def test_measured_in_every_scenario_keeps_the_best_and_the_price():
    r = answer_tree(two_levels(), {"roles": ROLES, "options": TREE, "goal": {"column": "err", "direction": "min"}, "conditions": []})
    assert not r["where"] and r["bestLeaf"] and any(x["isBest"] for x in r["children"]) and all(not x.get("each") for x in r["children"])


def test_each_choice_in_winds_of_its_own_is_not_priced_against_the_other():
    """K3: design_A measured in calm air only and design_B in wind only: each is whole by itself, and still no best over both."""
    df = _by_table()
    df = df[(df["_source"] == "design_A.csv") == (df["wind"] == 0)]
    r = answer_tree(df, BY_TABLE)
    assert r["where"] and r["bestLeaf"] is None and [[e["at"]["wind"] for e in x["each"]] for x in r["children"]] == [[0], [5]]


def test_an_input_of_another_choice_is_not_named():
    """The headline said "filter_type None, kp None", and the picture that runs along kp was titled "by controller"."""
    import json

    from app import sweep_decision
    from app.report_words import WORDS
    from svcore.sweep import boss_page
    from svcore.sweep.conclusion import conclusion
    from svcore.sweep.transfer import transfer_spec
    d = two_levels()
    d["kp"] = d["kp"].astype(float)
    for down in ("min", "max"):
        q = {"roles": ROLES, "options": TREE, "goal": {"column": "err", "direction": down}, "conditions": []}
        p = sweep.prepare(d, q)
        a = sweep.answer(p, q)
        c = conclusion(p, a, q)
        page = boss_page.page(p, a, q, c, WORDS["en"], title="t")
        r = transfer_spec(d, q, {"whole": True})
        best = c["best"]["values"]                         # along an input the best has: its star has a place there
        first = next(x for x in p.params if pd.api.types.is_numeric_dtype(d[x]) and best[x] is not None and d[x].nunique() > 1)
        assert c["picture"]["input"] == first
        assert c["head"]["picture_title"][0]["args"]["input"] == first
        for text in (json.dumps(c["head"]), page.html(), page.markdown(), sweep_decision.part(r, "en", figures=False)):
            assert "None" not in text and " nan" not in text, text[:1500]
