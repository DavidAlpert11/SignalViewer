"""The Data step's tables (owner, 2026-11-02): each table of a study apart, and merging as an
explicit step that makes a NEW table - rows added (concat) or side by side on key columns (join),
with an optional source column and duplicates removed; the merged table made again from its recipe."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore import sweep  # noqa: E402

DATA = os.path.join(os.path.dirname(__file__), "data")
EXAMPLE = os.path.join(DATA, "sweep_payload.csv")
REFINE = os.path.join(DATA, "sweep_payload_refine.csv")


def _a():
    return pd.DataFrame({"k": [1.0, 2.0, 3.0], "wind": [0, 5, 5], "err": [0.1, 0.2, 0.3]})


def _b():
    return pd.DataFrame({"k": [3.0, 4.0], "wind": [5, 5], "err": [0.3, 0.4], "gust": ["mild", "strong"]})


def test_concat_fills_missing_columns_with_nan_and_names_the_source():
    m = sweep.combine([_a(), _b()], ["a.csv", "b.csv"], "concat", source="_source")
    assert len(m) == 5 and list(m["_source"]) == ["a.csv"] * 3 + ["b.csv"] * 2
    assert m["gust"].isna().sum() == 3                       # a.csv has no gust column: empty there
    no_src = sweep.combine([_a(), _b()], ["a", "b"])
    assert "_source" not in no_src.columns                   # only when asked for
    dd = sweep.combine([_a(), _a()], ["a", "b"], dedupe=True)
    assert len(dd) == 3                                       # the same rows twice: once
    kept = sweep.combine([_a(), _a()], ["a", "b"], source="from", dedupe=True)
    assert len(kept) == 3 and set(kept["from"]) == {"a"}      # the source column alone does not make a row another one


def test_join_on_keys_side_by_side():
    left = pd.DataFrame({"k": [1, 2, 3], "roll": [0.1, 0.2, 0.3]})
    right = pd.DataFrame({"k": [2, 3, 4], "roll": [1.2, 1.3, 1.4], "energy": [20, 30, 40]})
    j = sweep.combine([left, right], ["sim.csv", "hw.csv"], "join", keys=["k"])
    assert sorted(j["k"]) == [1, 2, 3, 4]                     # an outer join: every key once
    assert {"roll [sim.csv]", "roll [hw.csv]", "energy"} <= set(j.columns)
    row = j[j["k"] == 1].iloc[0]
    assert row["roll [sim.csv]"] == pytest.approx(0.1) and np.isnan(row["energy"])
    with pytest.raises(sweep.SweepError):
        sweep.combine([left, right], ["a", "b"], "join", keys=["missing"])
    with pytest.raises(sweep.SweepError):
        sweep.combine([left], ["a"])


def test_preview_says_rows_and_columns_some_tables_lack():
    p = sweep.combine_preview([_a(), _b()], ["a", "b"], "concat", source="_source")
    assert p["rows"] == 5 and p["partial"] == ["gust"] and not p["error"]
    bad = sweep.combine_preview([_a(), _b()], ["a", "b"], "join", keys=[])
    assert bad["error"]


def test_recipe_builds_the_same_table_again():
    recipe = {"merge": {"parts": [{"path": EXAMPLE}, {"path": REFINE}], "names": ["first", "refine"], "how": "concat", "source": "_source"}}
    df = sweep.build(recipe)
    assert len(df) == len(sweep.read_table(EXAMPLE)) + len(sweep.read_table(REFINE))
    assert sweep.recipe_files(recipe) == [EXAMPLE, REFINE]


def test_routes_combine_build_values_preview_export(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    a = c.post("/api/sweep/open", json={"path": EXAMPLE}).json()
    b = c.post("/api/sweep/open", json={"path": REFINE}).json()
    assert a["recipe"] == {"path": EXAMPLE}
    body = {"ids": [a["id"], b["id"]], "names": ["sweep_payload.csv", "refine.csv"], "source": "_source"}
    pv = c.post("/api/sweep/combine", json={**body, "preview": True}).json()
    assert pv["rows"] == a["rows"] + b["rows"]
    m = c.post("/api/sweep/combine", json={**body, "name": "merged (2 tables)"}).json()
    assert m["rows"] == pv["rows"] and m["id"] not in (a["id"], b["id"]) and m["name"] == "merged (2 tables)"
    assert any(col["name"] == "_source" for col in m["columns"])
    # the parts are untouched
    assert c.post("/api/sweep/summary", json={"id": a["id"], "roles": {}}).json()["rows"] == a["rows"]
    # made again from its recipe (a saved study opened again), and read again (reload)
    again = c.post("/api/sweep/build", json={"recipe": m["recipe"], "name": "merged"}).json()
    assert again["rows"] == m["rows"]
    assert c.post("/api/sweep/reload", json={"path": m["id"]}).json()["rows"] == m["rows"]
    assert c.get(f"/api/sweep/changed?id={m['id']}").json()["changed"] is False
    # a condition's values with their runs; the run count of the kept values
    roles = {col["name"]: col["role"] for col in a["columns"]}
    hold = next(n for n, r in roles.items() if r == "hold")
    vals = c.post("/api/sweep/values", json={"id": a["id"], "column": hold}).json()
    assert sum(n for _, n in vals["values"]) == a["rows"]
    first = vals["values"][0]
    s = c.post("/api/sweep/summary", json={"id": a["id"], "roles": roles, "holdValues": {hold: [first[0]]}}).json()
    assert s["rows"] == first[1] and s["rowsAll"] == a["rows"]
    # a formula's value in the first run, or what is wrong with it
    num = next(col["name"] for col in a["columns"] if col["kind"] == "number")
    ok = c.post("/api/sweep/formula-preview", json={"id": a["id"], "expr": f"{num} * 2"}).json()
    assert ok["ok"] and ok["value"] == pytest.approx(2 * a["head"][0][[col["name"] for col in a["columns"]].index(num)])
    bad = c.post("/api/sweep/formula-preview", json={"id": a["id"], "expr": "nope + 1"}).json()
    assert not bad["ok"] and "nope" in bad["error"]
    # export: CSV, and the HTML page starting from the view on screen
    r = c.post("/api/sweep/export-table", json={"id": m["id"], "path": str(tmp_path / "m"), "format": "csv"}).json()
    assert r["path"].endswith(".csv") and len(open(r["path"]).read().splitlines()) == m["rows"] + 1
    h = c.post("/api/sweep/export-table", json={"id": a["id"], "path": str(tmp_path / "p.html"), "format": "html", "axes": [num, hold],
                                               "view": {"colorBy": num, "filters": {hold: {"kind": "values", "values": [first[0]]}}, "zoom": {"k": 2}}}).json()
    page = open(h["path"], encoding="utf-8").read()
    assert '"colorBy": "' + num in page and '"k": 2.0' in page and "zreset" in page
    assert c.post("/api/sweep/drop", json={"path": b["id"]}).json()["ok"]
    assert c.post("/api/sweep/summary", json={"id": b["id"], "roles": {}}).status_code == 404


def test_rerun_for_one_value_of_a_split_condition(tmp_path):
    """Split by: a set chosen for one value of a condition is written with the combinations that
    have that value only, beside the sets chosen for all of them."""
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    a = c.post("/api/sweep/open", json={"path": EXAMPLE}).json()
    roles = {col["name"]: col["role"] for col in a["columns"]}
    holds = [n for n, r in roles.items() if r == "hold"]
    params = [n for n, r in roles.items() if r == "param"]
    q = {"roles": roles}
    vals = c.post("/api/sweep/values", json={"id": a["id"], "column": holds[0]}).json()["values"]
    v0 = vals[0][0]
    first = {pn: a["head"][0][[col["name"] for col in a["columns"]].index(pn)] for pn in params}
    r = c.post("/api/sweep/export", json={"id": a["id"], "question": q, "sets": [0], "path": str(tmp_path / "r.csv"),
                                           "extra": [{"params": first, "holds": {holds[0]: v0}}]}).json()
    lines = open(r["path"]).read().splitlines()
    whole = c.post("/api/sweep/export", json={"id": a["id"], "question": q, "sets": [0], "path": str(tmp_path / "w.csv")}).json()["rows"]
    assert r["rows"] == whole + whole // len(vals)          # the extra: only the combinations with v0
    assert len(lines) == r["rows"] + 1


def test_a_table_that_cannot_open_says_what_to_do(tmp_path):
    dup = tmp_path / "dup.csv"
    dup.write_text("kp,kp,wind,err,err\n1,2,0,0.1,0.2\n2,3,5,0.2,0.3\n")
    df = sweep.read_table(str(dup))
    assert list(df.columns) == ["kp (column 1)", "kp (column 2)", "wind", "err (column 4)", "err (column 5)"]
    assert [c["name"] for c in sweep.describe(df)] == list(df.columns)
    head = tmp_path / "head.csv"
    head.write_text("kp,err\n")
    with pytest.raises(sweep.SweepError, match="no rows"):
        sweep.read_table(str(head))
    empty = tmp_path / "empty.csv"
    empty.write_text("")
    with pytest.raises(sweep.SweepError, match="empty"):
        sweep.read_table(str(empty))


def test_more_tables_than_memory_holds_are_all_open(tmp_path, monkeypatch):
    """A checker's 13 tables: the first one, with a decision in it, was "no longer open" - its headline showed another combination, no ✓ and no reason."""
    from fastapi import HTTPException

    from app import open_tables
    from app.routes.sweep import _get, open_table
    from app.routes.sweep_conclusion import ConclusionReq, sweep_conclusion
    from app.routes.sweep_tables import CombineReq, ReadAsReq, sweep_combine, sweep_drop, sweep_read_as
    from app.routes.sweep import OpenReq
    monkeypatch.setattr(open_tables, "_TABLES", open_tables.OrderedDict())
    monkeypatch.setattr(open_tables, "_AWAY", {})
    monkeypatch.setattr(open_tables, "MAX_TABLES", 3)
    ids = []
    for k in range(8):
        f = tmp_path / f"t{k}.csv"
        f.write_text("a,b,y\n" + "".join(f"{a},{b},{a * 2 + b * k + .5}\n" for a in (1, 2, 3) for b in (1, 2)))
        ids.append(open_table(str(f))["id"])
    sweep_read_as(ReadAsReq(id=ids[0], read={"drop": [2]}))                       # (how it is read is kept too)
    both = sweep_combine(CombineReq(ids=ids[:2], names=["t0", "t1"], source="_source"))["id"]
    for k in (4, 5, 6, 7):
        _get(ids[k])
    assert len(open_tables._TABLES) == 3 and len(open_tables._AWAY) == 6
    for k, tid in enumerate(ids):
        q = {"roles": {"a": "param", "b": "param", "y": "output"}, "goal": {"column": "y", "direction": "min"}, "conditions": [], "chosen": {"set": {"a": 3, "b": 2}, "why": f"why {k}"}}
        c = sweep_conclusion(ConclusionReq(id=tid, question=q))
        assert c["chosen"]["why"] == f"why {k}" and c["chosen"]["now"]["values"] == {"a": 3, "b": 2}, (k, c["chosen"])
        assert len(_get(tid)["df"]) == (5 if k == 0 else 6) and len(open_tables._TABLES) == 3
    assert len(_get(both)["df"]) == 11
    # a table with no file to be read again of, and one whose file is gone, stay
    from app.routes.sweep import _register
    own = _register(sweep.from_rows(["a", "y"], [[1, 2.0], [2, 3.0]]), "", "rows", 0.0)["id"]
    _get(ids[1])
    os.remove(tmp_path / "t1.csv")
    for k in (2, 3, 4, 5):
        _get(ids[k])
    assert len(_get(own)["df"]) == 2 and len(_get(ids[1])["df"]) == 6
    sweep_drop(OpenReq(path=ids[6]))
    with pytest.raises(HTTPException, match="no longer open"):
        _get(ids[6])


def _six(tmp_path, monkeypatch, most=3):
    from app import open_tables
    from app.routes.sweep import open_table
    monkeypatch.setattr(open_tables, "_TABLES", open_tables.OrderedDict())
    monkeypatch.setattr(open_tables, "_AWAY", {})
    monkeypatch.setattr(open_tables, "MAX_TABLES", most)
    ids = []
    for k in range(6):
        f = tmp_path / f"t{k}.csv"
        f.write_text("a,y\n" + "".join(f"{a},{a + k}\n" for a in (1, 2, 3)))
        ids.append(open_table(str(f))["id"])
    return open_tables, ids


def test_a_table_closed_while_it_is_read_again_stays_closed(tmp_path, monkeypatch):
    """...and another table is answered meanwhile: one reading waits for nobody else (a 500, a table kept in memory, 1.7 s waits)"""
    import threading

    from fastapi import HTTPException
    open_tables, ids = _six(tmp_path, monkeypatch)
    build, reading, go = open_tables.sweep.build, threading.Event(), threading.Event()

    def slow(recipe):
        reading.set()
        assert go.wait(20)
        return build(recipe)
    monkeypatch.setattr(open_tables.sweep, "build", slow)
    got = []

    def ask():
        try:
            got.append(open_tables._get(ids[0]))
        except HTTPException as e:
            got.append(e.status_code)
    asker = threading.Thread(target=ask)
    asker.start()
    assert reading.wait(20)
    other = []
    meanwhile = threading.Thread(target=lambda: other.append(len(open_tables._get(ids[5])["df"])))
    meanwhile.start()
    meanwhile.join(5)
    assert other == [3], "a table in memory waited for the one being read"
    closing = threading.Thread(target=open_tables._drop, args=(ids[0],))
    closing.start()
    closing.join(5)
    assert not closing.is_alive()
    go.set()
    asker.join(20)
    assert got == [404] and ids[0] not in open_tables._TABLES and ids[0] not in open_tables._AWAY


def test_two_who_ask_for_one_table_let_go_read_it_once(tmp_path, monkeypatch):
    import threading
    import time
    open_tables, ids = _six(tmp_path, monkeypatch)
    build, read = open_tables.sweep.build, []
    monkeypatch.setattr(open_tables.sweep, "build", lambda recipe: read.append(time.sleep(.2)) or build(recipe))
    got = []
    threads = [threading.Thread(target=lambda: got.append(len(open_tables._get(ids[0])["df"]))) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(20)
    assert got == [3] * 4 and len(read) == 1 and not open_tables._READING
