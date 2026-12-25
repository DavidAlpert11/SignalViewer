"""The faults the sixth checker found on tables of their own (2026-12-25), each as it was found; the walk over tables made at random is test_dirty_tables.py."""
import pandas as pd
import pytest

from svcore import sweep
from svcore.sweep.conclusion import conclusion
from svcore.sweep.evaluate import answer, prepare

NA = "maker,gain,leak,power\nA,1,2,10\nA,2,n/a,30\nA,3,9,40\nB,1,2,11\nB,2,3,21\nB,3,9,41\n"
TREE = {"column": "maker", "values": {"A": {"params": []}, "B": {"params": []}}}


def _asked(df, q):
    p = prepare(df, q)
    a = answer(p, q)
    return p, a, conclusion(p, a, q)


@pytest.mark.parametrize("source", [False, True])
def test_a_result_that_is_no_number_is_not_known_when_a_column_is_a_design_choice(tmp_path, source):
    """The star stood on the row whose leak is "n/a": as an option the limit was "not applicable" to it."""
    from svcore.sweep.options import answer_tree
    f = tmp_path / "t.csv"
    f.write_text(NA)
    df = sweep.read_table(str(f)).rename(columns={"maker": "_source"} if source else {})
    col = "_source" if source else "maker"
    q = {"roles": {col: "param", "gain": "param", "leak": "output", "power": "output"}, "goal": {"column": "power", "direction": "max"},
         "conditions": [{"column": "leak", "op": "<=", "value": 5}], "options": {**TREE, "column": col}}
    p, a, c = _asked(df, q)
    assert c["best"]["goal"] == 21 and a["counts"]["holding"] == 3 and a["counts"]["unknown"] == 1
    t = answer_tree(df, q, q["options"])
    assert [(x["holding"], x["open"], x["best"]["goal"]) for x in t["children"]] == [(1, 1, 10), (2, 0, 21)]
    assert t["best"]["goal"] == 21


def test_a_result_only_one_choice_has_is_still_not_asked_of_the_other():
    df = pd.DataFrame([["PID", 1, 5., None], ["PID", 2, 6., None], ["LQR", 1, 7., 2.], ["LQR", 2, 8., 9.], ["LQR", 3, 9., None]], columns=["kind", "a", "y", "gap"])
    q = {"roles": {"kind": "param", "a": "param", "y": "output", "gap": "output"}, "goal": {"column": "y", "direction": "max"}, "conditions": [{"column": "gap", "op": "<=", "value": 5}],
         "options": {"column": "kind", "values": {"PID": {"params": []}, "LQR": {"params": []}}}}
    _, a, _ = _asked(df, q)
    assert a["data"]["#holds"].tolist() == [1, 1, 1, 0, 0] and a["counts"]["unknown"] == 1
    # ... and a table is no choice of a design: one that never measured what is limited is not known, not fine
    q = {**q, "options": {**q["options"], "column": "_source"}, "roles": {**{k: v for k, v in q["roles"].items() if k != "kind"}, "_source": "param"}}
    from svcore.sweep.options import answer_tree
    d2 = df.rename(columns={"kind": "_source"})
    _, a, _ = _asked(d2, q)
    assert a["data"]["#holds"].tolist() == [0, 0, 1, 0, 0] and a["counts"]["unknown"] == 3
    assert [(x["holding"], x["open"]) for x in answer_tree(d2, q, q["options"])["children"]] == [(0, 2), (1, 1)]
