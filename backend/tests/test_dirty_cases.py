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


def test_a_choice_whose_every_result_is_a_word_is_not_known_and_one_whose_every_result_is_blank_is_not_asked(tmp_path):
    from svcore.sweep.options import answer_tree
    for cell, holding, open_ in (("FAIL", 0, 2), ("", 2, 0)):
        f = tmp_path / f"t{open_}.csv"
        f.write_text("kind,a,leak,power\n" + "".join(f"A,{i},{i},{i * 10}\n" for i in range(1, 7)) + "".join(f"B,{i},{cell},{i * 100}\n" for i in (1, 2)))
        df = sweep.read_table(str(f))
        q = {"roles": {"kind": "param", "a": "param", "leak": "output", "power": "output"}, "goal": {"column": "power", "direction": "max"},
             "conditions": [{"column": "leak", "op": "<=", "value": 5}], "options": {"column": "kind", "values": {"A": {"params": []}, "B": {"params": []}}}}
        _, a, _ = _asked(df, q)
        assert (a["data"]["#holds"][6:].sum(), a["counts"].get("unknown", 0)) == (holding, open_)
        assert [(x["holding"], x["open"]) for x in answer_tree(df, q, q["options"])["children"]] == [(5, 0), (holding, open_)]
        # ... the same of two such tables together
        two = sweep.combine([df, df.assign(a=df["a"] + 10)], ["one.csv", "two.csv"], source="_source")
        _, a, _ = _asked(two, {**q, "roles": {**q["roles"], "_source": "ignore"}})
        assert a["counts"].get("unknown", 0) == 2 * open_


def _opened(tmp_path, text, name="t.csv", **q):
    from app.routes.sweep import _get, open_table
    f = tmp_path / name
    f.write_bytes(text.encode("utf-8"))
    r = open_table(str(f))
    return r, {"roles": {**{c["name"]: c["role"] for c in r["columns"]}, **q.pop("roles", {})}, **q}, _get(r["id"])["df"]


def _texts(c):
    out = []
    def walk(x):
        if isinstance(x, dict):
            out.extend([x["text"]] if isinstance(x.get("text"), str) else [])
            for y in x.values():
                walk(y)
        elif isinstance(x, list):
            for y in x:
                walk(y)
    walk(c)
    return out


def test_a_mean_at_the_bottom_is_no_run_and_a_blank_case_breaks_nothing(tmp_path):
    from app.routes.sweep_boss import BossReq, sweep_boss
    text = "speed,force,temp,stress\n10,1,20,5.1\n10,2,20,6.2\n20,1,20,7.3\n20,2,20,8.1\n10,1,60,5.6\n10,2,60,6.9\n20,1,60,7.9\n20,2,60,8.8\n"
    r, q, df = _opened(tmp_path, text + "Mean,,,7.0\n", goal={"column": "stress", "direction": "min"}, roles={"temp": "hold"})
    assert r["rows"] == 8 and pd.api.types.is_numeric_dtype(df["speed"])
    _, _, c = _asked(df, q)
    assert c["best"]["goal"] == 5.6 and [x["text"] for x in c["noticed"]] == ['Row 10 of the file, "Mean", sums up the others and is not a run']
    assert "stress" in sweep_boss(BossReq(id=r["id"], question=q))["html"]
    # a case that really is blank in a row: another case, and no crash
    r, q, df = _opened(tmp_path, text + "30,1,,7.0\n", name="blank.csv", goal={"column": "stress", "direction": "min"}, roles={"temp": "hold"})
    assert len(df) == 9 and _asked(df, q)[2]["state"] and sweep_boss(BossReq(id=r["id"], question=q))["html"]


PUMP = "speed,gap,temp,bar,npsh\n1,1,20,1.5,1.2\n2,1,20,3.321,2.509\n3,1,20,5.1,3.4\n1,1,60,1.5,1.9\n2,1,60,3.321,3.373\n3,1,60,5.1,4.4\n1,2,20,1.4,1.3\n2,2,20,3.1,2.6\n3,2,20,5.0,3.5\n1,2,60,1.4,2\n2,2,60,3.1,3.4\n3,2,60,5.0,4.5\n"


def test_what_is_broken_when_an_assumption_turns_out_otherwise_is_named_with_its_own_limit(tmp_path):
    from app.report_words import WORDS
    from app.routes.sweeps_report import AcrossReq, sweep_across
    from app.sweep_transfer import markdown
    from svcore.sweep.boss_page import Words
    from app.boss_file import words
    r, q, df = _opened(tmp_path, PUMP, roles={"speed": "param", "gap": "param", "temp": "hold", "bar": "output", "npsh": "output"}, goal={"column": "bar", "direction": "max"},
                       conditions=[{"column": "bar", "op": ">=", "value": 2}, {"column": "npsh", "op": "<=", "value": 3}], assumed={"temp": 20}, assume=["temp"])
    _, _, c = _asked(df, q)
    assert c["best"]["goal"] == 3.321
    broken = [x for x in _texts(c) if "60" in x and ("breaks" in x or "over" in x or "outside" in x)]
    assert broken and all("npsh 3.373 (at most 3)" in x or "npsh 3.4 (at most 3)" in x for x in broken), broken
    assert "npsh 3.373 (at most 3) if temp is 60" in c["head"]["text"]
    he = Words(words("he"), "he").said(c["assumptions"][0]["said"])
    assert "npsh" in he and "3.373" in he and "לכל היותר" in he and not any("להה" in x for x in WORDS["he"].values())
    # Decide: "every case" only where every one can be solved
    from svcore.sweep.transfer import transfer_spec
    text = markdown(transfer_spec(df, q, {"columns": ["temp"]}), "en", figures=False)
    assert "in every solvable case" in text and "in every case" not in text and "some lack results" not in text
    assert "every solvable case" in sweep_across(AcrossReq(id=r["id"], question=q, across={"column": "temp"}, format="page"))["html"]


def test_which_of_the_repeats_counts_is_said_wherever_its_number_is(tmp_path):
    from app.boss_file import words
    from svcore.sweep import boss_page
    rows = [(a, h, k, round(a * 2 - h / 40 + k * .3, 2)) for a in (1, 2, 3) for h in (30, 85) for k in (1, 2, 3)]
    r, q, df = _opened(tmp_path, "gain,humidity,repeat,force\n" + "".join(f"{a},{h},{k},{y}\n" for a, h, k, y in rows), goal={"column": "force", "direction": "max"}, roles={"humidity": "hold"})
    assert q["roles"]["repeat"] == "id"
    p, a, c = _asked(df, q)
    assert c["best"]["goal"] == min(y for x, *_, y in rows if x == 3) and c["judged_on"]["repeats"]["n"] == 3
    page = boss_page.page(p, a, q, c, words("en"), "en").html()
    assert "Each was run 3 times there: the worst of them counts" in page
    from test_report_sweep_part import _expand
    out = _expand({"table": {"id": r["id"], "question": q, "title": "t", "sections": [], "summary": [], "ready": True, "labels": {}, "columns": ["#rank", "gain", "#goal"], "axes": ["gain"], "decision": {},
                             "include": {"plot": False, "map": False, "points": False, "contour": False, "table": True, "provenance": False}}}, ["top 4"])[0]
    assert "the worst of them counts" in out
    q["goal"]["judge"] = "mean"
    assert _asked(df, q)[2]["judged_on"]["repeats"]["said"]["text"] == "Each was run 3 times there, and is judged on average."


def _read(tmp_path, text, name="r.csv", **kw):
    f = tmp_path / name
    f.write_bytes(text.encode("utf-8") if isinstance(text, str) else text)
    return sweep.read_table(str(f), **kw)


def test_a_missing_result_or_another_choices_input_is_never_filled_from_above(tmp_path):
    lines = [f"{a},{b},{a * 2 + b if b == 1 else ''},{a + b / 7:.3f}" for a in range(6) for b in (1, 2, 3)]
    for name in ("miss distance", "peak force", "overshoot"):                                 # a result measured once in three
        assert "filled" not in _read(tmp_path, f"a,b,{name},y\n" + "\n".join(lines) + "\n").attrs.get("layout", {}), name
    few = _read(tmp_path, "maker,fill,mass,y\nA,12,4.2,1.5\nA,20,-,2.5\nB,12,-,3.5\nB,20,6.5,4.5\n")          # a dash is a result that is missing
    assert few["mass"].isna().tolist() == [False, True, True, False] and "layout" not in few.attrs
    times = _read(tmp_path, "a,b,cure time,y\n" + "\n".join(lines) + "\n")                       # chosen, or a result? asked, and filled when told to
    assert times.attrs["layout"]["blanks"] == {"columns": ["cure time"], "cells": 12} and times.attrs["layout"]["asks"][0]["options"] == [{"fill": True}, {"fill": False}] and times["cure time"].isna().sum() == 12
    assert _read(tmp_path, "a,b,cure time,y\n" + "\n".join(lines) + "\n", fill=True)["cure time"].notna().all()
    crashed = "a,b,x,y\n" + "".join(f"{a},{b},{5 if b == 1 else ''},{a + .25 if b == 1 else ''}\n" for a in range(6) for b in (1, 2, 3))
    assert "layout" not in _read(tmp_path, crashed).attrs                                    # nothing stands in the blank rows: they crashed
    choice = "kind,kp,q,y\n" + "".join(f"{k},{a if k == 'PID' else ''},{a if k == 'LQR' else ''},{a * 1.37 + (k == 'LQR'):.2f}\n" for a in range(6) for k in ("PID", "LQR"))
    assert "layout" not in _read(tmp_path, choice).attrs


@pytest.mark.parametrize("sep", [",", ";", "\t"])
def test_a_title_the_units_and_the_total_are_no_runs_and_a_person_may_choose_the_names_row(tmp_path, sep):
    body = "\n".join(sep.join(x) for x in [["Sample", "Primer", "Cure temp", "Peel"], ["No.", "", "\u00b0C", "N/mm"], *([str(i), "P-1" if i % 2 else "P-2", str(80 + i), f"{i * 1.5}"] for i in range(1, 9)), ["Total / mean", "", "", "6.75"]])
    for title in ("Test report 2281\n\n", f"Report{sep}2281\nBy{sep}someone\n", ""):
        df = _read(tmp_path, title + body + "\n")
        at = title.count("\n") + 1
        assert list(df.columns) == ["Sample", "Primer", "Cure temp", "Peel"] and len(df) == 8 and df["Sample"].tolist() == list(range(1, 9)), title
        laid = df.attrs["layout"]
        assert laid.get("header", {}).get("row") == (at if title else None) and laid["units"]["row"] == at + 1 and [(x["kind"], x["row"]) for x in laid["left"]] == [("total", at + 10)]
        assert df.attrs["units"] == {"Sample": "No.", "Cure temp": "\u00b0C", "Peel": "N/mm"}
        assert {c["name"]: c.get("unit") for c in sweep.describe(df)} == {"Sample": None, "Primer": None, "Cure temp": "\u00b0C", "Peel": "N/mm"}
        by_hand = _read(tmp_path, title + body + "\n", header=at + 1)                         # (a wrong choice is the person's to make, and to undo)
        assert by_hand.attrs["layout"]["header"] == {"row": at + 1, "chosen": True} and len(by_hand) == 8
    with pytest.raises(sweep.SweepError, match="past the end"):
        _read(tmp_path, body, header=99)


def test_an_excel_sheet_and_a_hebrew_windows_file_the_same(tmp_path):
    rows = [["Report 7", None, None], [None, None, None], ["Plate", "Load", "Stress"], ["mm", "kN", "MPa"], *([d, k, d * 1.7 + k] for d in (4, 6) for k in (10, 20, 30)), ["Average", None, 25.0]]
    pd.DataFrame(rows).to_excel(tmp_path / "t.xlsx", index=False, header=False)
    df = sweep.read_table(str(tmp_path / "t.xlsx"))
    assert list(df.columns) == ["Plate", "Load", "Stress"] and len(df) == 6 and pd.api.types.is_numeric_dtype(df["Plate"])
    assert (df.attrs["layout"]["header"]["row"], df.attrs["layout"]["units"]["row"], df.attrs["layout"]["left"][0]["row"]) == (3, 4, 11)
    text = "\u05dc\u05d7\u05e5,\u05d6\u05dc\u05d9\u05d2\u05d4\n" + "".join(f"{i},{i * 1.5}\n" for i in range(1, 6)) + "\u05de\u05de\u05d5\u05e6\u05e2,4.5\n"
    for enc in ("cp1255", "utf-16"):
        df = _read(tmp_path, text.replace(",", "\t" if enc == "utf-16" else ",").encode(enc), name=f"{enc}.txt")
        assert list(df.columns) == ["\u05dc\u05d7\u05e5", "\u05d6\u05dc\u05d9\u05d2\u05d4"] and len(df) == 5, (enc, df)


def test_percent_signs_are_a_unit_and_words_that_are_no_values_are_told(tmp_path):
    df = _read(tmp_path, "a,eff,mix,y\n" + "".join(f"{i},{50 + i / 7:.1f}%,{'5%' if i % 2 else '0.05'},{v}\n" for i, v in enumerate(["None", 1.5, 2.5, 3.5, "n/a", 4.5, 5.5, 6.5, 7.5, 8.5], 1)))
    assert df["eff"].iloc[0] == 50.1 and df.attrs["units"] == {"eff": "%"}
    assert not pd.api.types.is_numeric_dtype(df["mix"])                                      # 5% beside 0.05: nobody can tell, nothing is guessed
    assert df.attrs["not_numbers"] == [{"column": "y", "n": 2, "first": "None", "row": 2}]
    # "None" is a word of its own among words: no additive
    df = _read(tmp_path, "add,y\n" + "".join(f"{a},{i + .5}\n" for i, a in enumerate(["None", "VC", "FEC"] * 3)))
    assert df["add"].tolist()[:3] == ["None", "VC", "FEC"] and "not_numbers" not in df.attrs


def test_what_was_noticed_is_kept_with_the_copy_of_a_big_table(tmp_path, monkeypatch):
    from svcore.sweep import io
    monkeypatch.setattr(io, "CACHE_MIN_BYTES", 10)
    monkeypatch.setattr(io, "CACHE_DIR", str(tmp_path / "cache"))
    text = "a,y\n" + "".join(f"{i},{i * 1.5}\n" for i in range(12)) + "12,FAIL\nMean,9\n"
    first = _read(tmp_path, text)
    io.wait_cache()
    again = _read(tmp_path, text)
    assert first.attrs["not_numbers"][0]["row"] == 14 and again.attrs == first.attrs and again.equals(first)


def test_two_files_in_one_a_second_table_below_and_a_second_sheet(tmp_path):
    one = "gain,load,force\n" + "".join(f"{i},{k},{i * 2 + k / 7:.2f}\n" for i in (1, 2, 3) for k in (10, 20))
    df = _read(tmp_path, one + one)                                                          # cat a.csv b.csv
    assert len(df) == 12 and df["force"].notna().all() and df.attrs["layout"] == {"names_again": {"n": 1, "row": 8}} and df.attrs["twice"]["row"] == 9
    df = _read(tmp_path, one + "\nRig,Operator,Room\n1,7,12\n2,8,13\n")
    assert len(df) == 6 and df.attrs["layout"]["second"] == {"row": 9} and pd.api.types.is_numeric_dtype(df["gain"])
    # a run whose every result is a word is a run
    df = _read(tmp_path, "gain,load,force,heat\n" + "".join(f"{i},{k},{'FAIL' if (i, k) == (2, 10) else i * 2.5},{'n/a' if (i, k) == (2, 10) else k * 1.5}\n" for i in (1, 2, 3) for k in (10, 20)))
    assert len(df) == 6 and "layout" not in df.attrs and len(df.attrs["not_numbers"]) == 2
    with pd.ExcelWriter(tmp_path / "b.xlsx") as x:
        pd.DataFrame({"a": [1, 2, 3], "y": [1.5, 2.5, 3.5]}).to_excel(x, sheet_name="runs", index=False)
        pd.DataFrame({"b": [1]}).to_excel(x, sheet_name="notes", index=False)
    assert sweep.read_table(str(tmp_path / "b.xlsx")).attrs["layout"] == {"sheets": {"n": 2, "name": "runs", "names": ["runs", "notes"]}}
    other = sweep.read_table(str(tmp_path / "b.xlsx"), sheet="notes")
    assert list(other.columns) == ["b"] and other.attrs["layout"]["sheets"]["name"] == "notes"
    with pytest.raises(sweep.SweepError, match="no sheet called"):
        sweep.read_table(str(tmp_path / "b.xlsx"), sheet="Fan")


def test_a_file_with_no_names_loses_no_run_and_every_refusal_says_what_to_do(tmp_path):
    rows = "".join(f"{i},{k},{i * 1.5 + k}\n" for i in (1, 2, 3) for k in (10, 20))
    df = _read(tmp_path, rows)
    assert len(df) == 6 and list(df.columns) == ["column 1", "column 2", "column 3"] and df.attrs["layout"] == {"nameless": True}
    df = _read(tmp_path, rows.replace(",", ";").replace(".", ","), name="semi.csv")
    assert len(df) == 6 and list(df.columns)[0] == "column 1", df
    df = _read(tmp_path, "name,2019,2020\na,1.5,2.5\nb,3.5,4.5\n")                              # numbers as names beside a word: names
    assert list(df.columns) == ["name", "2019", "2020"] and "layout" not in df.attrs
    for text, says in (("", "Put the column names on the first line"), ("a,b\n", "Add one row per run"), ("a,b\n1,2\n1,2,3,4\n", "line 3 has 4 values for 2 column names")):
        with pytest.raises(sweep.SweepError, match=says):
            _read(tmp_path, text)


def test_a_percent_of_excel_is_the_number_under_it_and_that_is_said(tmp_path):
    from openpyxl import Workbook
    from svcore.sweep.noticed import layout_said
    book = Workbook()
    book.active.append(["a", "eff"])
    for i in range(1, 5):
        book.active.append([i, .5 + i / 100])
        book.active.cell(i + 1, 2).number_format = "0.0%"
    book.save(tmp_path / "p.xlsx")
    df = sweep.read_table(str(tmp_path / "p.xlsx"))
    assert df["eff"].tolist() == [.51, .52, .53, .54] and [x["text"] for x in layout_said(df.attrs)] == ["eff is shown in percent in Excel: 51% there is the number 0.51 here"]


def test_a_hebrew_word_only_at_the_bottom_of_a_windows_file(tmp_path):
    text = "a,b,y\n" + "".join(f"{i},{i % 3},{i * 1.5}\n" for i in range(1, 12)) + 'סה"כ,,99\n'
    df = _read(tmp_path, text.encode("cp1255"))
    assert len(df) == 11 and df.attrs["layout"]["left"][0]["first"] == 'סה"כ'
    df = _read(tmp_path, ("a,b,T (\u00b0C),y\n" + "".join(f"{i},{i % 3},20,{i * 1.5}\n" for i in range(1, 12)) + "\u05de\u05de\u05d5\u05e6\u05e2,,,9\n").encode("cp1255"), name="deg.csv")
    assert len(df) == 11 and list(df.columns)[2] == "T (\u00b0C)" and df.attrs["layout"]["left"][0]["first"] == "\u05de\u05de\u05d5\u05e6\u05e2"
    # a word of any language where the others have a number, with blanks where they have none
    df = _read(tmp_path, "a,b,T,y\n" + "".join(f"{i},{i % 3},20,{i * 1.5}\n" for i in range(1, 12)) + "\u00d8 \u00fcber alle,,,9\n", name="de.csv")
    assert len(df) == 11 and df.attrs["layout"]["left"][0]["row"] == 13
    df = _read(tmp_path, "a,b,T,y\n" + "".join(f"{i},{i % 3},20,{i * 1.5}\n" for i in range(1, 12)) + "12b,1,20,\n", name="run.csv")       # a run by another name, its result missing
    assert len(df) == 12 and "layout" not in df.attrs


def test_a_unit_in_every_cell_is_said_and_a_name_with_a_number_is_not_one(tmp_path):
    df = _read(tmp_path, "d,kind,y\n" + "".join(f"{i} mm,{i}A3,{i * 1.5}\n" for i in range(1, 6)))
    assert df["d"].tolist() == [1, 2, 3, 4, 5] and df.attrs["units"] == {"d": "mm"} and df.attrs["layout"]["undressed"][0]["cell"] == "1 mm" and df["kind"].tolist()[0] == "1A3"
    df = _read(tmp_path, "d,kind,y\n" + "".join(f"{i % 2 + 1} mm,A,{i * 1.5}\n" for i in range(1, 9)), name="labels.csv")        # an input's few values stay the labels they are
    assert df.attrs["layout"] == {"words": [{"column": "d", "cell": "2 mm"}]}
    df = _read(tmp_path, "a,y,mix\n1,FAIL,VC\n2,timeout,None\n3,n/a,FEC\n4,FAIL,VC\n", name="none.csv")
    assert df.attrs["layout"] == {"words": [{"column": "y", "n": 0, "of": 4}]}
    df = _read(tmp_path, "a,y,alloy\n1,16260,304\n2,20660,316\n3,25180,17-4PH\n4,grip slipped,304\n", name="few.csv")
    assert df.attrs["layout"] == {"words": [{"column": "y", "n": 3, "of": 4}]}
