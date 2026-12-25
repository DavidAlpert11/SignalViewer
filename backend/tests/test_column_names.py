"""A person's own table has any names: a space, a unit in brackets, a dot, a `#`, parentheses, Hebrew, a word of the formulas. A limit, a goal,
*What if*, *Decide* and the report read the column by its name - it was "cannot be read" (HTTP 500), or with a `#` another question in silence."""
import json

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from test_counted import study
from test_report_sweep_part import _expand

from app.main import app
from svcore import formula, study_edit
from svcore import study as S
from svcore.sweep.conclusion import conclusion, what_if
from svcore.sweep.evaluate import answer, prepare
from svcore.sweep.from_study import question_of_table
from svcore.sweep.transfer import transfer_spec
from svcore.sweeps_common import rank

web = TestClient(app, base_url="http://127.0.0.1:8000")
NAMES = ["miss distance", "miss [m]", "miss.x", "miss #2", "miss (worst)", "סטייה מרבית", "סטייה", 'מח"ש', "it's", "a-b", "2nd miss", "class", "e", "a__b", "50%", "a and b", "x<y", "back\\slash", "v/v0"]


@pytest.mark.parametrize("name", NAMES)
def test_a_name_goes_into_an_expression_and_comes_back(name):
    e = formula.ref(name)
    df = pd.DataFrame({name: [1.0, 5.0, np.nan], "k": [2.0, 2.0, 2.0]})
    from svcore.sweep.derived import row_formula
    assert row_formula(df, f"{e} * k")[:2].tolist() == [2.0, 10.0] and formula.row_names(f"{e} * k") == [name, "k"] or set(formula.row_names(f"{e} * k")) == {name, "k"}
    assert formula.column_of(e) == name and formula.limit_of(f"{e} <= 3") == (name, "<=", 3) and formula.limit_of(f"3 >= {e}") == (name, "<=", 3)
    for part in formula.split_and(f"{e} <= 3 and k > 1")[:1]:
        assert formula.limit_of(part) == (name, "<=", 3) and formula.readable(part) == f"{name} <= 3"
    assert formula.rename_names(f"miss <= 3 and k > miss_2 and col(\"miss\") > 1", {"miss": name}) == f"{e} <= 3 and k > miss_2 and {e} > 1"
    assert formula.rename_names(f"{e} <= 3", {name: "miss"}) == "miss <= 3"


def test_a_limit_as_a_person_writes_it_and_as_an_older_file_has_it():
    for text, name in (("miss distance < 5", "miss distance"), ("miss [m] <= 5", "miss [m]"), ("miss #2 <= 5", "miss #2"), ("סטייה מרבית >= 5", "סטייה מרבית")):
        assert formula.limit_of(text)[0] == name and formula.row_names(text) == [name], text
    for bad in ("a b", "a + < 5", "miss #2", "a b < c", "(a < 5"):
        with pytest.raises(formula.FormulaError):
            formula.parse_rows(bad)


@pytest.mark.parametrize("name", NAMES)
def test_a_study_whose_result_and_input_have_such_names(tmp_path, name):
    from svcore import launcher
    rows = [(1, a, w, 20 + abs(a - 40) / 2 + w, "done") for a in (0, 20, 40, 60, 80) for w in (0, 5)]
    s = study(tmp_path, rows)
    d = json.loads((tmp_path / "t.svstudy.json").read_text())
    if "'" in name or '"' in name:                       # (no name the app gives; in a table's own header it is read, below)
        with pytest.raises(study_edit.EditError):
            study_edit.rename_column(d, "miss", name)
        return
    d = study_edit.rename_column(d, "miss", name)
    inp = f"in {name}"
    d = study_edit.rename_column(d, "az", inp)
    assert [formula.limit_of(c) for c in d["tables"][0]["constraints"]] == [(name, "<", 40)]
    (tmp_path / "t.svstudy.json").write_text(json.dumps(d))
    s = S.load(s.path)
    r = rank(s)
    assert r["rows"][0]["values"] == {inp: 40} and r["counts"]["feasible"] == 3, r["counts"]              # 20 + 5, 30 + 5 at 20 and 60; 40 + 5 is past it
    table, q = question_of_table(s)
    assert q["conditions"] == [{"column": name, "op": "<", "value": 40}] and q["goal"]["column"] == name and not q["derived"]
    p = prepare(table, q)
    a = answer(p, q)
    c = conclusion(p, a, q, s, s.tables[0])
    assert c["best"]["goal"] == 25 and name in c["head"]["text"]
    assert what_if(p, a, q, inp, 20, s, s.tables[0])["goal"] == 35
    assert [o["best"] for o in transfer_spec(table.assign(k=1), {**q, "roles": {**q["roles"], "k": "param"}}, {"columns": [inp]})["options"]] == [None, 35, 25, 35, None]
    t = web.post("/api/sweep/open", json={"path": launcher.whole_path(s, "T1")}).json()["id"]
    for u in ("/api/sweeps/pool", "/api/sweeps/common"):
        assert web.post(u, json={"study_path": s.path}).status_code == 200, u
    out = _expand({"study": {"study_path": s.path, "labels": {}}}, [])[0]
    assert "col(" not in out and f"{name} < 40" in out, out
    assert t
    # an input's own condition, and a limit set again
    d = study_edit.set_limits(d, name, at_most=30)
    assert formula.limit_of(d["tables"][0]["constraints"][-1]) == (name, "<=", 30)


@pytest.mark.parametrize("name", NAMES)
def test_a_ready_table_with_such_a_header(tmp_path, name):
    import csv
    f = tmp_path / "t.csv"
    with open(f, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["gain " + name, name])
        w.writerows([[g, 10 + abs(g - 3)] for g in range(1, 7)])
    r = web.post("/api/sweep/open", json={"path": str(f)}).json()
    inp = "gain " + name
    assert [c["name"] for c in r["columns"]] == [inp, name]
    q = {"roles": {inp: "param", name: "output"}, "goal": {"column": name, "direction": "min"}, "conditions": [{"column": name, "op": "<=", "value": 11}]}
    ask = lambda u, **b: web.post(u, json={"id": r["id"], "question": q, **b})                             # noqa: E731
    c = ask("/api/sweep/conclusion").json()
    assert c["best"]["values"] == {inp: 3} and c["best"]["goal"] == 10
    assert ask("/api/sweep/what-if", column=inp, value=4).json()["goal"] == 11
    assert ask("/api/sweep/boss").status_code == 200
    out = _expand({"table": {"id": r["id"], "question": q, "title": "t", "sections": [], "summary": [], "ready": True, "labels": {}, "columns": ["#rank", inp, "#goal"], "axes": [inp], "decision": {},
                             "across": {"columns": [inp]}, "include": {"plot": False, "map": False, "points": False, "contour": False, "table": True, "provenance": False}}}, ["top 4"])[0]
    assert name in out
