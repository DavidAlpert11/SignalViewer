"""A table as a person keeps it in Excel: thousands separators, a date, a row number with one row there twice, loads and temperatures each
combination was tested at, a word in a column of numbers (a checker's own two tables, 2026-12-25)."""
import io
import itertools
import os

import pandas as pd
import pytest

from svcore import sweep
from svcore.number_text import numbers_of


@pytest.mark.parametrize("cells, want", [
    (["71,959", "940", "1,234,567", "1,234.5"], [71959, 940, 1234567, 1234.5]),
    (["6,40", "12,78", "5,461"], [6.4, 12.78, 5.461]),
    (["1 234", "56\u00a0789", "12"], [1234, 56789, 12]),
    (["1.234.567", "71.959,5"], [1234567, 71959.5]),
    (["1'234", "2'345.5"], [1234, 2345.5]),
    (["\u221212,5", "3,5"], [-12.5, 3.5]),
    (["71,959", "ERR", "72,000"], [71959, None, 72000]),
    (["X12", "Z40"], [None, None]), (["1,2,3", "4,5,6"], [None, None]), (["10:20", "1/2"], [None, None])])
def test_a_number_as_excel_writes_it(cells, want):
    got = numbers_of(pd.Series(cells, dtype=object)).tolist()
    assert [None if x != x else x for x in got] == want


def _bracket(tmp_path, sep=",", comma=False, extra=""):
    rows, i = [], 0
    for t, n, a, load, temp in itertools.product((4, 6, 8), (6, 8, 10), ("X12", "Z40"), (10, 20, 30), (-20, 60)):
        i += 1
        if i == 50:
            continue
        cycles, bend, mass = 9000 + 977 * i + 13 * i * i, 3 + i * .37, 5.5 + t + n / 10
        f = (lambda v: f"{v:.2f}".replace(".", ",")) if comma else (lambda v: f"{v:.2f}")
        rows.append([f"{i % 28 + 1:02d}/{9 + i % 3:02d}/2026", t, n, a, load, temp, f(bend), f'"{cycles:,}"' if not comma else cycles, f(mass)])
    text = "\n".join([sep.join(["Test Date", "Plate Thickness [mm]", "Bolt Count", "Adhesive", "Load [kN]", "Temperature [°C]", "Deflection [mm]", "Cycles to Failure", "Mass [kg]"]),
                      *(sep.join(map(str, r)) for r in rows)]) + "\n" + extra
    p = tmp_path / f"bracket{comma}.csv"
    p.write_bytes(text.encode("utf-8"))
    return str(p)


@pytest.mark.parametrize("sep, comma", [(",", False), (";", True)])
def test_loads_and_temperatures_a_date_and_thousands(tmp_path, sep, comma):
    df = sweep.read_table(_bracket(tmp_path, sep, comma))
    assert pd.api.types.is_numeric_dtype(df["Cycles to Failure"]) and df["Cycles to Failure"].iloc[0] == 9990
    role = {c["name"]: (c["role"], c["why"]["code"]) for c in sweep.describe(df)}
    assert role["Test Date"] == ("ignore", "date")
    assert [role[c][0] for c in ("Plate Thickness [mm]", "Bolt Count", "Adhesive")] == ["param"] * 3
    assert role["Load [kN]"] == ("hold", "tested") and role["Temperature [°C]"] == ("hold", "tested")
    assert [role[c][0] for c in ("Deflection [mm]", "Cycles to Failure", "Mass [kg]")] == ["output"] * 3


VALVE = "#,Seat [mm],Rate [N/mm],Flow [l/min],Response [ms]\n" + "".join(
    f"{i},{d},{k},{20 + 9 * d + i / 10:.1f},{'fault' if i == 11 else round(34 - k / 2 + i / 7, 2)}\n" + (f"{i},{d},{k},{20 + 9 * d + i / 10:.1f},{round(34 - k / 2 + i / 7, 2)}\n" if i == 7 else "")
    for i, (d, k) in enumerate(itertools.product((2, 2.5, 3, 3.5, 4), (12, 16, 20, 24)), 1))


@pytest.mark.parametrize("kind", ["csv", "csv with an empty line", "xlsx"])
def test_a_row_that_is_there_twice_and_a_word_are_said_by_the_rows_of_the_file(tmp_path, kind):
    if kind == "xlsx":
        p = tmp_path / "valve.xlsx"
        pd.read_csv(io.StringIO(VALVE)).to_excel(p, index=False)
    else:
        p, lines = tmp_path / "valve.csv", VALVE.splitlines(keepends=True)
        p.write_bytes("".join([*lines[:4], *(["\n"] if "empty" in kind else []), *lines[4:]]).encode())
    more = "empty" in kind
    df = sweep.read_table(str(p))
    role = {c["name"]: c["role"] for c in sweep.describe(df)}
    assert role["#"] == "id" and role["Seat [mm]"] == role["Rate [N/mm]"] == "param" and role["Response [ms]"] == "output"
    # row 1 is the header, as Excel counts: run 7 is row 8 and again row 9, run 11 is row 13
    assert df.attrs["not_numbers"] == [{"column": "Response [ms]", "n": 1, "first": "fault", "row": 13 + more}]
    assert df.attrs["twice"] == {"n": 1, "row": 9 + more, "of": 8 + more}
    both = sweep.combine([df, df], ["A.csv", "B.csv"], source="_source")
    assert [x["table"] for x in both.attrs["not_numbers"]] == [x["table"] for x in both.attrs["twice_in"]] == ["A.csv", "B.csv"]


ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "examples")


def test_no_table_of_the_examples_is_read_otherwise_than_before():
    """The new rules against every table there is: no input became a condition, no text a date."""
    import glob
    seen = 0
    for f in sorted(glob.glob(os.path.join(ROOT, "**", "*.csv"), recursive=True)):
        if os.path.getsize(f) > 3 << 20:
            continue
        try:
            df = sweep.read_table(f)
            cols = sweep.describe(df)
        except (sweep.SweepError, UnicodeError):
            continue
        seen += 1
        odd = [(c["name"], c["why"]["code"]) for c in cols if c["why"]["code"] in ("tested", "date")]
        assert not odd, (f, odd)
        assert not df.attrs.get("layout") and not any(c.get("unit") for c in cols), (f, df.attrs)          # no title, units, total or blank read "as above" where there is none
    assert seen > 20


def _opened(path, roles=(), **q):
    from app.routes.sweep import _get, open_table
    r = open_table(str(path))
    return r["id"], {"roles": {**{c["name"]: c["role"] for c in r["columns"]}, **dict(roles)}, **q}, _get(r["id"])["df"]


def test_what_was_noticed_is_said_on_results_and_in_the_report_and_a_value_keeps_its_whole_part(tmp_path):
    from app.boss_file import words
    from app.report_words import WORDS
    from svcore.sweep.boss_page import Words
    from svcore.sweep.conclusion import conclusion
    from svcore.sweep.evaluate import answer, prepare
    from test_report_sweep_part import _expand
    p = tmp_path / "valve.csv"
    p.write_bytes(VALVE.encode())
    tid, q, df = _opened(p, goal={"column": "Response [ms]", "direction": "min"}, conditions=[{"column": "Flow [l/min]", "op": ">=", "value": 30}])
    x = prepare(df, q)
    c = conclusion(x, answer(x, q), q)
    said = ['A cell of Response [ms] is not a number: "fault", in row 13 of the file. It is read as empty', "Row 9 of the file is the same as row 8"]
    assert [n["text"] for n in c["noticed"]] == said
    for lang in ("en", "he"):
        out = _expand({"table": {"id": tid, "question": q, "title": "t", "sections": [], "summary": [], "ready": True, "labels": {}, "columns": ["#rank", "#goal"], "axes": ["Seat [mm]"], "decision": {}, "across": {},
                                 "include": {"plot": False, "map": False, "points": False, "contour": False, "table": True, "provenance": False}}}, ["top 4"], lang)[0]
        assert WORDS[lang]["cc_n_twice_1"].format(row=9, of=8) in out and "fault" in out
    p = tmp_path / "b.csv"
    path = _bracket(tmp_path)
    tid, q, df = _opened(path, goal={"column": "Mass [kg]", "direction": "min"}, conditions=[{"column": "Cycles to Failure", "op": ">=", "value": 25000}])
    x = prepare(df, q)
    c = conclusion(x, answer(x, q), q)
    t, texts = Words(words("en"), "en"), [y for line in c["head"]["lines"] for y in line["parts"]]
    near = next(y for y in texts if y["code"] == "h_lim_least")
    assert f"{near['args']['then']:.0f}" in near["text"] and f"{near['args']['then']:.0f}" in t.said(near) and "e+" not in near["text"]


def test_a_part_of_the_report_is_of_the_study_as_it_is_now():
    from app.reportparts_sweep import _has_across
    req = {"question": {"roles": {"a": "param", "wind": "hold", "y": "output"}}, "across": {"column": "wind"}}
    assert _has_across(req)
    req["question"]["roles"]["wind"] = "ignore"
    assert not _has_across(req)
    assert not _has_across({"question": {"roles": {"wind": "hold"}, "removed": ["wind"]}, "across": {"column": "wind"}})


def test_no_table_of_the_page_for_the_boss_runs_off_the_paper():
    from svcore.sweep.boss_page import CSS, Small
    wide = Small("Each table at each wind", "wind", [(str(w), "") for w in range(9)], [(n, [(f"{n}{w}", "", None) for w in range(9)]) for n in "AB"])
    assert [h for h, _ in wide.head] == ["A", "B"] and len(wide.rows) == 9 and wide.rows[8] == ("8", [("A8", "", None), ("B8", "", None)])
    assert "nowrap" not in CSS.replace("bdi.n{white-space:nowrap}", "")                 # (a number is short; a name may be long)


@pytest.mark.parametrize("v, want", [(28583.0, "28583"), (1234567.0, "1234567"), (12345.6, "12346"), (999.96, "1000"), (8.6049, "8.605"), (0.0123456, "0.01235"), (-3580.4, "-3580"), (2.5e10, "2.50e+10")])
def test_a_value_is_written_with_its_whole_part(v, want):
    from svcore.sweep.numbers import number
    assert number(v) == want


def test_a_combination_is_called_with_its_table():
    from svcore.sweep.naming import called
    assert called({"Kp": 2.61, "Ki": .32, "q": None}, "design_A.csv") == called({"Kp": 2.61, "_source": "design_A.csv", "Ki": .32}) == "Kp 2.61, Ki 0.32 (design_A)"
