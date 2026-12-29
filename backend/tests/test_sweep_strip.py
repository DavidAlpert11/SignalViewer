"""Rules L and H6 (docs/dev/RUN_SWEEPS_FLOW.md): one strip says and decides what is computed - rounds and ready tables -, the
plot may look at what is not counted, and the best goes elsewhere with the command that runs it."""
import base64
import json
import os
import sys

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from test_counted import ROLES, study

from app.main import app
from svcore import launcher, ready_tables
from svcore import study as S
from svcore import sweeps_common as SC

client = TestClient(app)
ROWS = [(1, 40, 0, 15.0, "done"), (1, 60, 0, 2.0, "done"), (1, 100, 0, None, "failed"),
        (2, 60, 0, 22.0, "done"), (2, 80, 0, 9.0, "done")]
Q = {"roles": {k: v for k, v in ROLES.items() if k != "wind"}, "goal": {"column": "miss", "direction": "min"},
     "conditions": [{"column": "miss", "op": "<", "value": 40, "mode": "all"}]}


def made(tmp, rows=ROWS, **top):
    """The study with a file per round, as the loop writes them, and its final table made of them."""
    s = study(tmp, rows, winds=False, **top)
    df = pd.read_csv(tmp / "next" / "collected_T1.csv")
    for k, g in df.groupby("round"):
        g.to_csv(tmp / "next" / f"round_{k}" / "collected_T1.csv", index=False)
    os.remove(tmp / "next" / "collected_T1.csv")
    with open(s.path) as f:
        d = json.load(f)
    d["tables"][0]["paths"] = ["next/round_*/collected_T1.csv"]
    with open(s.path, "w") as f:
        json.dump(d, f)
    return S.load(s.path)


def post(url, code=200, **body):
    r = client.post(url, json=body)
    assert r.status_code == code, r.text
    return r.json()


def opened(path):
    return post("/api/sweep/open", path=str(path))["id"]


def table_of(s):
    return opened(launcher.whole_table(s, "T1"))


def adds_up(on):
    assert on["back"] + sum(t["rows"] for t in on.get("tables", [])) == on["runs"] + sum(c["n"] for c in on["cut"] if c["code"] != "again")
    assert on["sent"] == on["back"] + on["failed"] + on["not_run"] + on["unmatched"] + on["waiting"]
    for r in on["per_round"]:
        assert r["sent"] == sum(r[k] for k in ("back", "failed", "not_run", "unmatched", "waiting"))
    assert on["sent"] <= sum(r["sent"] for r in on["per_round"] if r["counted"])          # (a run sent again is one)


def test_a_chip_per_round_and_a_sentence_that_adds_up(tmp_path):
    s = made(tmp_path)
    tid = table_of(s)
    r = post("/api/sweep/strip", id=tid, question=Q)
    one, two = r["chips"]
    assert (one["round"], one["runs"], one["failed"], one["best"]["goal"], one["star"]) == (1, 3, 1, 15.0, False)
    assert one["own_best"]["goal"] == 2 and one["why_not"]["args"]["round"] == 2          # a chip's best is one that counts
    assert (two["round"], two["runs"], two["best"]["values"]["az"], two["star"]) == (2, 2, 80, True)      # 60 ran again: 22 counts
    assert r["all_counted"] and two["how"] == "" and one["how"] == "start"
    adds_up(r["computed_on"])
    # round 2 unticked: the numbers follow - round 1's 2.0 counts again; round 1's crash stays its own
    q = {**Q, "study": {"path": s.path, "table": "T1", "not_counted": [2]}}
    b = post("/api/sweep/strip", id=tid, question=q)
    assert [c["star"] for c in b["chips"]] == [True, False] and [c["best"]["goal"] for c in b["chips"]] == [2, 9]
    assert not b["all_counted"] and (b["computed_on"]["sent"], b["computed_on"]["back"], b["computed_on"]["failed"]) == (3, 2, 1)
    adds_up(b["computed_on"])
    assert "Not counted: round 2." in b["said"][0]


def test_an_unmatched_round_is_its_own_number(tmp_path):
    s = made(tmp_path, [*ROWS, (3, 20, 0, 1.0, "unmatched")])
    on = post("/api/sweep/strip", id=table_of(s), question=Q)["computed_on"]
    adds_up(on)
    assert on["unmatched"] == 1 and on["not_run"] == 0 and on == SC.rank(s)["computed_on"]


def test_only_this_all_and_the_last_one():
    d = {"history": [{"round": k} for k in (1, 2, 3)], "left_out": [3], "ready_tables": [{"id": "A", "path": "a.csv"}], "tables_not_counted": ["gone"]}
    assert post("/api/sweeps/study/count", study=d, do="only", round=2) == {"not_counted": [1], "tables_not_counted": ["A"]}
    assert post("/api/sweeps/study/count", study={**d, "not_counted": [1, 2]}, do="all") == {"not_counted": [], "tables_not_counted": []}
    assert post("/api/sweeps/study/count", study=d, do="off", table="A") == {"not_counted": [], "tables_not_counted": ["A"]}
    last = {**d, "not_counted": [1], "tables_not_counted": ["A"]}
    assert "stays counted" in post("/api/sweeps/study/count", 400, study=last, do="off", round=2)["detail"]
    assert "no round 3" in post("/api/sweeps/study/count", 400, study=d, do="on", round=3)["detail"]


def ready(tmp, cols, **more):
    pd.DataFrame(cols).to_csv(tmp / "mine.csv", index=False)
    return {"ready_tables": [{"id": "mine", "path": "mine.csv", **more}]}


def test_a_ready_table_counts_once_it_matches_and_is_older_than_round_1(tmp_path):
    cols = {"angle": [60, 20, 40], "Miss": [0.5, 3.0, 99.0], "mood": [1, 2, 3]}
    s = made(tmp_path, **ready(tmp_path, cols))
    r = post("/api/sweep/strip", id=table_of(s), question=Q)
    c = next(x for x in r["chips"] if x.get("table") == "mine")
    assert not c["counted"] and not c["can_count"] and c["why"] == "match_columns" and c["missing"] == ["az"]
    assert SC.rank(s)["rows"][0]["values"]["az"] == 80
    # matched (`Miss` by itself, `angle` by the user): 20 is the best; 60's own 0.5 gives way to round 2's 22
    s = made(tmp_path, **ready(tmp_path, cols, rename={"angle": "az"}))
    tid = table_of(s)
    rk = SC.rank(s)
    r = post("/api/sweep/strip", id=tid, question=Q)
    assert (rk["rows"][0]["values"]["az"], rk["rows"][0]["score"]) == (20, 3.0)
    assert next(x for x in rk["rows"] if x["values"]["az"] == 60)["score"] == 22.0
    assert r["computed_on"] == rk["computed_on"] and [x["id"] for x in r["computed_on"]["tables"]] == ["mine"]
    c = next(x for x in r["chips"] if x.get("table") == "mine")
    assert c["star"] and c["counted"] and c["only"] == ["mood"] and c["runs"] == 3
    adds_up(r["computed_on"])
    assert {x["code"]: x["n"] for x in r["computed_on"]["cut"]} == {"older": 2, "again": 1}          # 60 and 40 ran in the rounds too
    whole = pd.read_csv(launcher.whole_path(s, "T1"))
    assert "mood" not in whole.columns and whole["_source"].tolist()[:3] == ["mine"] * 3 and whole["round"].isna().sum() == 3
    # unticked, on the study by its id: said, with the better set it holds
    s = made(tmp_path, **ready(tmp_path, cols, rename={"angle": "az"}), tables_not_counted=["mine", "no such"])
    rk = SC.rank(s)
    r = post("/api/sweep/strip", id=table_of(s), question=Q)
    assert rk["rows"][0]["values"]["az"] == 80 and r["warnings"] == rk["warnings"]
    w = next(x for x in r["warnings"] if x["code"] == "uncounted_better")
    assert (w["table"], w["values"]["az"], w["score"]) == ("mine", 20, 3.0)
    S.forget_choices(s)
    assert "tables_not_counted" not in s.extra and "ready_tables" in s.extra


def test_a_joined_table_says_how_many_of_its_rows_are_new(tmp_path):
    """People test 19: "its best" of a table the rounds ran most of went up when they were joined; it is the best of its new rows."""
    s = made(tmp_path, **ready(tmp_path, {"az": [40, 60, 70, 90], "miss": [9.0, 1.0, 5.0, 7.0]}))
    r = post("/api/sweep/strip", id=table_of(s), question=Q)
    c = next(c for c in r["chips"] if c.get("table"))
    assert c["counted"] and c["runs"] == 4 and c["new"] == 2, c


def test_every_cut_is_in_the_sentence(tmp_path):
    """L3: *Keep runs where*, runs left out by hand and values typed over cut the calculation too - and it still adds up."""
    s = made(tmp_path, [*ROWS, (2, 90, 0, 30.0, "done")])
    tid = table_of(s)
    az = pd.read_csv(launcher.whole_path(s, "T1"))["az"]
    q = {**Q, "rowFilter": "az < 85", "exclude": [int(az[az == 40].index[0])], "cells": [{"row": int(az[az == 80].index[0]), "column": "miss", "value": 8}]}
    r = post("/api/sweep/strip", id=tid, question=q)
    on = r["computed_on"]
    adds_up(on)
    assert [(x["code"], x["n"]) for x in on["cut"]] == [("again", 1), ("excluded", 1), ("where", 1)] and on["cut"][2]["expr"] == "az < 85"
    assert on["fixed"] == 1 and on["runs"] == 2 and "In the calculation: 2" in r["said"][0]
    df = pd.DataFrame({"az": [1, 1, 2, 2], "wind": [0, 5, 0, 5], "miss": [1.0, 3.0, 2.0, 9.0]})
    df.to_csv(tmp_path / "t.csv", index=False)
    on = post("/api/sweep/strip", id=opened(tmp_path / "t.csv"), question={**Q, "roles": ROLES, "holdValues": {"wind": [0]}})["computed_on"]
    assert on["rows"] == 4 == on["runs"] + sum(x["n"] for x in on["cut"]) and on["cut"] == [{"code": "values", "n": 2, "columns": {"wind": [0]}}]


def test_a_table_to_compare_is_never_counted(tmp_path):
    more = ready(tmp_path, {"az": [20, 40], "miss": [0.5, 3.0]})
    more["ready_tables"][0]["as"] = "compare"
    s = made(tmp_path, **more)
    r = post("/api/sweep/strip", id=table_of(s), question=Q)
    rk = SC.rank(s)
    assert rk["rows"][0]["values"]["az"] == 80 and r["computed_on"] == rk["computed_on"] and r["all_counted"]
    assert r["computed_on"]["tables_compared"] == [{"id": "mine", "name": "mine", "rows": 2}] and "tables" not in r["computed_on"]
    c = next(x for x in r["chips"] if x.get("table") == "mine")
    assert not c["counted"] and not c["can_count"] and not c["star"] and c["best"]["goal"] == 0.5 and c["beside"]["best"]["goal"] == 9.0
    assert "_source" not in pd.read_csv(launcher.whole_path(s, "T1")).columns
    with open(s.path) as f:
        assert "no table" in post("/api/sweeps/study/count", 400, study=json.load(f), do="only", table="mine")["detail"]


def test_double_rows_are_settled_among_the_ticked_tables(tmp_path):
    pd.DataFrame({"az": [20, 30], "miss": [3.0, 5.0]}).to_csv(tmp_path / "a.csv", index=False)
    pd.DataFrame({"az": [20, 30], "miss": [3.0, 1.0]}).to_csv(tmp_path / "b.csv", index=False)
    two = {"ready_tables": [{"id": x, "path": f"{x}.csv"} for x in "ab"]}

    def ask(**more):
        s = made(tmp_path, **two, **more)
        r = post("/api/sweep/strip", id=table_of(s), question=Q)
        rk = SC.rank(s)
        assert r["computed_on"] == rk["computed_on"]
        adds_up(r["computed_on"])
        return rk["rows"][0], r["computed_on"]
    best, on = ask()                                             # 30: both kept, judged by the worst
    assert (best["values"]["az"], on["doubles"]["same"], on["doubles"]["other"]) == (20, 1, 1)
    assert {"code": "double", "n": 1} in on["cut"]
    best, on = ask(table_doubles={"keep": ["b", "a"]})
    assert (best["values"]["az"], best["score"]) == (30, 1.0)
    best, on = ask(table_doubles={"keep": ["b", "a"]}, tables_not_counted=["b"])       # what they shared stays a's
    assert (best["values"]["az"], best["score"]) == (20, 3.0) and "doubles" not in on


def test_a_file_that_changed_is_left_out_and_said(tmp_path):
    more = ready(tmp_path, {"az": [20], "miss": [0.5]})
    more["ready_tables"][0]["file"] = {"size": 1, "mtime": 1.0, "sha1": "0"}
    s = made(tmp_path, **more)
    r = post("/api/sweep/strip", id=table_of(s), question=Q)
    assert SC.rank(s)["rows"][0]["values"]["az"] == 80 and r["computed_on"]["tables_not_counted"][0]["why"] == "file_changed"
    w = r["warnings"][0]
    assert (w["code"], w["table"]) == ("file_changed", "mine") and "changed since" in " ".join(r["said"])


def test_ready_tables_as_one_and_one_left_out(tmp_path):
    df = pd.DataFrame({"_source": ["A", "A", "B", "B"], "az": [1, 2, 3, 4], "miss": [5.0, 6.0, 1.0, np.nan], "extra": [np.nan, np.nan, 1, 2]})
    df.to_csv(tmp_path / "m.csv", index=False)
    tid = opened(tmp_path / "m.csv")
    r = post("/api/sweep/strip", id=tid, question=Q)
    a, b = r["chips"]
    assert (a["table"], a["runs"], a["holding"], b["star"], b["no_result"], b["only"]) == ("A", 2, 2, True, 1, ["extra"])
    assert r["said"][0] == "Computed on A, B: 4 rows read, 1 without a result."
    q = {**Q, "sources_not_counted": ["B"]}
    r = post("/api/sweep/strip", id=tid, question=q)
    assert [c["counted"] for c in r["chips"]] == [True, False] and r["chips"][0]["star"] and r["computed_on"]["rows"] == 2
    e = post("/api/sweep/evaluate", id=tid, question=q)
    assert e["computed_on"] == r["computed_on"] and e["warnings"][0]["table"] == "B" and e["counts"]["sets"] == 2
    assert "count at least one" in post("/api/sweep/strip", 400, id=tid, question={**Q, "sources_not_counted": ["A", "B"]})["detail"]


def values(col):
    return np.frombuffer(base64.b64decode(col["data"]), dtype=np.float32).tolist()


def test_looking_at_what_is_not_counted_changes_no_number(tmp_path):
    s = made(tmp_path)
    tid = table_of(s)
    q = {**Q, "study": {"path": s.path, "table": "T1", "not_counted": [1]}}
    r = post("/api/sweep/shown", id=tid, question=q, runs=True)
    assert (r["rows"], r["counted"], r["runs"]["n"]) == (5, 2, 5)
    r = post("/api/sweep/shown", id=tid, question=q, runs=True, show={"round": 1})
    assert (r["rows"], r["counted"]) == (3, 0)
    assert {"#set", "#row", "#holds", "#counted"} <= {c["name"] for c in r["runs"]["columns"]}
    assert "no run to show" in post("/api/sweep/shown", 400, id=tid, question=q, show={"round": 7})["detail"]


def test_the_picture_of_what_counts_has_the_rows_of_the_answer(tmp_path):
    """Yael: only design_C counted (120 rows), and the picture drew 720 points, the others' good ones grey."""
    df = pd.DataFrame([[f"{t}.csv", 1 + i / 10, (0, 5)[i % 2], 5.0 + i] for t in "ABC" for i in range(6)], columns=["_source", "az", "wind", "miss"])
    df.to_csv(tmp_path / "m.csv", index=False)
    tid = opened(tmp_path / "m.csv")
    q = {**Q, "roles": {**Q["roles"], "_source": "param", "wind": "hold"}, "sources_not_counted": ["A.csv", "B.csv"], "exclude": [17]}
    e = post("/api/sweep/evaluate", id=tid, question=q)
    r = post("/api/sweep/shown", id=tid, question=q, runs=True, show="counted")
    assert r["rows"] == r["counted"] == r["runs"]["n"] == e["counts"]["rows"] == 5
    assert min(values(next(c for c in r["runs"]["columns"] if c["name"] == "#set"))) == 0
    assert post("/api/sweep/shown", id=tid, question=q, runs=True)["rows"] == 17


def test_no_point_is_left_out_of_what_is_shown(tmp_path):
    """The needle: one extreme run of an uncounted round is drawn although only 50 lines may be."""
    n = 3000
    rows = [(1 + (i % 2), i, 0, 5000.0 if i == 1 else 10.0 + (i % 7), "done") for i in range(n)]
    s = made(tmp_path, rows)
    r = post("/api/sweep/shown", id=table_of(s), question={**Q, "study": {"path": s.path, "table": "T1", "not_counted": [2]}}, runs=True,
             cap=50, axes=[{"column": "az"}, {"column": "miss"}])
    assert r["rows"] == n and "density" in r["runs"]
    assert 5000.0 in values(next(c for c in r["runs"]["columns"] if c["name"] == "miss"))


def test_a_joined_table_keeps_its_reservations(tmp_path):
    """Round 4: the value assumed for it and how far its shared runs differ were known only while it was being added."""
    s = made(tmp_path, **ready(tmp_path, {"miss": [16.0]}, values={"az": 40}))
    for lim in (40, 10):                                  # (no limit changes it)
        r = post("/api/sweep/strip", id=table_of(s), question={**Q, "conditions": [{"column": "miss", "op": "<", "value": lim, "mode": "all"}]})
        c = next(c for c in r["chips"] if c.get("table"))
        assert [x["text"] for x in c["reservations"]] == ["az = 40 is assumed there.", "miss differs by up to 6.2 % in 1 of 1 shared runs."]


@pytest.mark.parametrize("as_", ["join", "compare"])
def test_the_best_of_another_table_is_a_place_already_shown(tmp_path, as_):
    def ask(cols, **more):
        r = ready(tmp_path, cols, **more)
        r["ready_tables"][0]["as"] = as_
        s = made(tmp_path, **r)
        c = post("/api/sweep/conclusion", id=table_of(s), question=Q)
        return c["other_tables"][0], c["places"]
    x, places = ask({"az": [80, 40], "miss": [8.5, 16.0]})
    assert places[0]["values"] == {"az": 80} and x["best"]["goal"] == 8.5 and x["same_as"] == "*"
    assert x["said"]["text"] == "The best of mine is the same combination as ○."      # (a run did not come back: no star yet)
    x, _ = ask({"az": [40, 100], "miss": [16.0, 39.0]})
    assert x["best"]["values"] == {"az": 40} and x["same_as"] is None and x["said"] is None


def test_the_best_ten_say_when_they_are_of_one_scenario(tmp_path):
    df = pd.DataFrame({"az": range(1, 9), "wind": [0] * 4 + [5] * 4, "miss": [1.0, 2, 3, 4, 11, 12, 13, 14], "_source": ["A"] * 4 + ["B"] * 4})
    df.to_csv(tmp_path / "t.csv", index=False)
    tid = opened(tmp_path / "t.csv")
    q = {**Q, "roles": {**ROLES, "_source": "param"}}
    r = post("/api/sweep/best", id=tid, question=q, which="top", n=4)
    assert r["one_scenario"] == {"wind": 0} and r["one_said"]["text"] == "All 4 were measured at wind = 0 only."
    assert post("/api/sweep/best", id=tid, question=q, which="top", n=5)["one_said"] is None
    # the file: a table's name under a word a reader knows, and no line of About with nothing to say
    out = post("/api/sweep/best/export", id=tid, question=q, which="top", n=4, path=str(tmp_path / "best.xlsx"))
    got = pd.read_excel(out["path"], sheet_name=None)
    assert "table" in got["Best"].columns and "_source" not in got["Best"].columns and set(got["Best"]["table"]) == {"A"}
    about = got["About"]
    assert "Study" not in set(about["What"]) and not about["Value"].isin(["-", ""]).any() and about["Value"].notna().all()
    assert r["one_said"]["text"] in set(about["Value"])
    post("/api/sweep/export-sets", id=tid, question=q, sets=[0, 1], columns=["_source", "az", "miss"], path=str(tmp_path / "sets.csv"))
    assert list(pd.read_csv(tmp_path / "sets.csv").columns) == ["wind", "table", "az", "miss"]


def test_the_file_says_which_number_each_result_is(tmp_path):
    """A limit's column was the worst wind's and the one beside it the average, under two bare names."""
    pd.DataFrame({"az": [1, 1, 2, 2], "wind": [0, 5, 0, 5], "miss": [1.0, 3.0, 2.0, 9.0], "temp": [50.0, 70, 60, 80], "time": [60.1, 60.2, 1, 2]}).to_csv(tmp_path / "t.csv", index=False)
    tid = opened(tmp_path / "t.csv")
    q = {"roles": {"az": "param", "wind": "hold", "miss": "output", "temp": "output", "time": "output"}, "goal": {"column": "miss", "direction": "min", "judge": "worst"},
         "conditions": [{"column": "temp", "op": "<=", "value": 100, "mode": "all"}]}
    out = post("/api/sweep/best/export", id=tid, question=q, which="top", n=2, path=str(tmp_path / "b.csv"))
    df = pd.read_csv(out["path"])
    assert list(df.columns) == ["rank", "az", "miss (at worst)", "temp (at worst)", "time (average)", "scenarios"]
    assert df.iloc[0, 1:5].tolist() == [1, 3, 70, 60.15]
    # a row per run is what each run gave: nothing to say
    out = post("/api/sweep/best/export", id=tid, question=q, which="best", per_run=True, path=str(tmp_path / "r.csv"))
    assert {"miss", "temp", "time"} <= set(pd.read_csv(out["path"]).columns)


def test_the_best_goes_out_with_its_command(tmp_path):
    prog = tmp_path / "prog.py"
    prog.write_text("")
    s = made(tmp_path, launcher={"submit": [sys.executable, str(prog), "-az", "{{az}}", "-o", "{{results_dir}}"], "submit_mode": "run", "local_workers": 1})
    tid = table_of(s)
    r = post("/api/sweep/best", id=tid, question=Q)
    assert [c["name"] for c in r["columns"]] == ["rank", "az", "miss", "rounds", "scenarios", "command"]
    v = r["rows"][0]
    assert v[:5] == [1, 80, 9.0, "2", "1 of 1"] and "-az 80" in v[5] and r["commands"] == "written"
    out = post("/api/sweep/best/export", id=tid, question=Q, which="top", n=2, path=str(tmp_path / "best.csv"))
    df = pd.read_csv(out["path"])
    assert df["az"].tolist() == [80, 40] and df["command"].str.contains("-az").all()
    out = post("/api/sweep/best/export", id=tid, question=Q, which="holding", path=str(tmp_path / "best.xlsx"))
    assert out["rows"] == 3 and pd.read_excel(out["path"])["rank"].tolist() == [1, 2, 3]
    none = {**Q, "conditions": [{"column": "miss", "op": "<", "value": 0, "mode": "all"}]}
    assert "No combination meets the limits" in post("/api/sweep/best", 400, id=tid, question=none)["detail"]


def test_a_row_per_run_of_the_best(tmp_path):
    df = pd.DataFrame({"az": [1, 1, 2, 2], "wind": [0, 5, 0, 5], "miss": [1.0, 3.0, 2.0, 9.0]})
    df.to_csv(tmp_path / "t.csv", index=False)
    tid = opened(tmp_path / "t.csv")
    q = {**Q, "roles": ROLES}
    one = post("/api/sweep/best", id=tid, question=q)
    assert one["rows"] == [[1, 1, 3.0, "2 of 2"]] and one["commands"] == "none"
    # the file of a ready table says what it was computed on, as the strip does (it said "-")
    assert dict(one["about"])["Computed on"] == "Computed on t.csv: 4 rows read, 0 without a result."
    two = post("/api/sweep/best", id=tid, question=q, per_run=True)
    assert [c["name"] for c in two["columns"]] == ["rank", "az", "wind", "miss"] and two["rows"] == [[1, 1, 0, 1.0], [1, 1, 5, 3.0]]


def test_half_written_choices_are_read_safely():
    assert ready_tables.off({"tables_not_counted": ["a", 3, None, ""]}) == {"a"} and ready_tables.off({"tables_not_counted": "a"}) == set()


def test_the_table_under_the_plot_has_the_rows_looked_at(tmp_path):
    """L4: the plot shows round 1, which is not counted - so does the table of the same lines, through its filters too."""
    s = made(tmp_path)
    tid = table_of(s)
    q = {**Q, "study": {"path": s.path, "table": "T1", "not_counted": [1]}}
    assert post("/api/sweep/rows", id=tid, question=q)["total"] == 2
    r = post("/api/sweep/rows", id=tid, question=q, show={"round": 1})
    assert r["total"] == post("/api/sweep/shown", id=tid, question=q, show={"round": 1})["rows"]
    assert {x[r["columns"].index("round")] for x in r["rows"]} == {1}
    r = post("/api/sweep/rows", id=tid, question=q, show={"round": 1}, select={"filters": {"az": {"kind": "ranges", "ranges": [[50, 70]]}}})
    assert [x[r["columns"].index("az")] for x in r["rows"]] == [60]


@pytest.mark.parametrize("expr,on,can", [("round == 2", [2], True), ("round in (1, 2)", [1, 2], True), ("round == 2 and az > 10", [2], False), ("az < 85", [1, 2], True)])
def test_the_ticks_show_what_the_filter_leaves(tmp_path, expr, on, can):
    """G6: `round == 3` typed as *Keep runs where*, and rounds 1, 2, 3 all stayed ticked though only 3 was computed."""
    r = post("/api/sweep/strip", id=table_of(made(tmp_path)), question={**Q, "rowFilter": expr})
    assert [c["round"] for c in r["chips"] if c["counted"]] == on
    assert r["round_filter"] is (can and expr.startswith("round"))
    assert all(c["can_count"] is can and c["why"] == "where" for c in r["chips"] if not c["counted"])
    assert r["all_counted"] is (len(on) == 2 or not can)


def test_a_table_alone_with_rounds_is_ticked_by_the_question(tmp_path):
    """G7: its rounds are taken out by the question itself; how they were chosen is not in the file, and is not said."""
    df = pd.DataFrame({"round": [1, 1, 2, 2], "run_id": ["a", "b", "c", "d"], "az": [40, 60, 70, 80], "miss": [15.0, 2.0, 7.0, 9.0]})
    df.to_csv(tmp_path / "collected_with_rounds.csv", index=False)
    tid = opened(tmp_path / "collected_with_rounds.csv")
    r = post("/api/sweep/strip", id=tid, question=Q)
    assert [(c["round"], c["counted"], c["can_count"], "how" in c) for c in r["chips"]] == [(1, True, True, False), (2, True, True, False)]
    r = post("/api/sweep/strip", id=tid, question={**Q, "study": {"not_counted": [1]}})
    assert [c["counted"] for c in r["chips"]] == [False, True] and r["chips"][1]["star"] and r["chips"][1]["best"]["goal"] == 7


@pytest.mark.parametrize("az,ran", [([40, 60], True), ([40, 95], False)])
def test_a_joined_table_with_no_new_row_says_whether_the_rounds_ran_them_all(tmp_path, az, ran):
    s = made(tmp_path, **ready(tmp_path, {"az": az, "miss": [9.0, 1.0]}))
    c = next(c for c in post("/api/sweep/strip", id=table_of(s), question={**Q, "rowFilter": "az < 90"})["chips"] if c.get("table"))
    assert c["new"] == 0 and c["all_ran"] is ran, c


# ------------------------------------------------------------------ a table that is only compared: random pairs, recomputed here from the files' rows

def _worst_by(rows, keys, winds, limits):
    """{combination: its worst miss} of those run whole at these winds and within every limit there is a column for - a script of its own."""
    by = {}
    for r in rows:
        by.setdefault(tuple(r[k] for k in keys), []).append(r)
    out = {}
    for k, rs in by.items():
        rs = [r for r in rs if winds is None or r["wind"] in winds]
        if not rs or winds is not None and {r["wind"] for r in rs} != set(winds) or any(r["miss"] is None for r in rs):
            continue
        if all(not (c in r and r[c] is not None and r[c] > top) for r in rs for c, top in limits.items()):
            out[k] = max(r["miss"] for r in rs)
    return out


@pytest.mark.parametrize("seed", range(24))
def test_every_best_of_a_comparison_is_the_best_of_its_own_rows(tmp_path, seed):
    """A checker's study: an older table with a Kd and no mode, *Only compare* - "its best 0.3, the study's 1.35": its file had 0.1, the study's chip 0.95. Each was
    the worst over the input the other did not have."""
    import itertools
    import random
    g = random.Random(seed)
    winds, mode, kd = seed % 3 == 0, g.random() < .7, g.random() < .7
    ws = [0, 5] if winds else [0]
    ours = [{"az": a, "mode": m, "wind": w, "miss": None if g.random() < .08 else round(g.uniform(1, 30), 2)}
            for a, m, w in itertools.product((20, 40, 60), ("soft", "hard") if mode else ("soft",), ws)]
    has = g.choice([[0, 5], [0], [0, 9]]) if winds else [0]
    its = [{"az": a, "Kd": k, "wind": w, "miss": None if g.random() < .08 else round(g.uniform(1, 30), 2)} for a, k, w in itertools.product((20, 40, 80), (.1, .2, .4) if kd else (.1,), has)]
    top = g.choice([100, 24])
    rows = [(1, r["az"], r["wind"], r["miss"], "done" if r["miss"] is not None else "failed") for r in ours]
    more = ready(tmp_path, {"az": [r["az"] for r in its], **({"Kd": [r["Kd"] for r in its]} if kd else {}), **({"wind": [r["wind"] for r in its]} if winds else {}), "miss": [r["miss"] for r in its]})
    more["ready_tables"][0]["as"] = "compare"
    s = study(tmp_path, rows, winds=winds, limits=(f"miss <= {top}",), columns={"mode": [r["mode"] for r in ours]} if mode else None, **more,
              **({"shared": [{"name": "az"}, {"name": "mode"}]} if mode else {}))
    roles = {**{k: v for k, v in ROLES.items() if winds or k != "wind"}, **({"mode": "param"} if mode else {})}
    q = {"roles": roles, "goal": {"column": "miss", "direction": "min"}, "conditions": [{"column": "miss", "op": "<=", "value": top, "mode": "all"}]}
    r = post("/api/sweep/strip", id=opened(os.path.join(s.folder, "next", "collected_T1.csv")), question=q)
    c = next(x for x in r["chips"] if x.get("table") == "mine")
    both = [w for w in ws if w in has]

    def least(rows_, keys, at):
        got = _worst_by(rows_, keys, at if winds else None, {"miss": top})
        return min(got.values()) if got else None
    mine, theirs = ["az", *(["Kd"] if kd else [])], ["az", *(["mode"] if mode else [])]
    goal = lambda x: None if x is None else x["goal"]              # noqa: E731
    assert goal(c["best"]) == least(its, mine, both), (seed, c["best"])
    assert goal(c["beside"]["best"]) == least(ours, theirs, both), (seed, c["beside"])
    for x in c["beside"].get("each") or []:
        w = [x["at"]["wind"]]
        assert goal(x["best"]) == least(its, mine, w) and goal(x["study"]) == least(ours, theirs, w), (seed, x)
    if c["best"] and kd:
        assert "Kd" in c["best"]["values"]
    # ... and the round's own chip, where both ran the same scenarios
    if set(ws) == set(has):
        assert goal(r["chips"][-1]["best"]) == goal(c["beside"]["best"]), r["chips"][-1]
