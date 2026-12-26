"""A table is read in one of the ways it can be, never in silence: what a checker's tables were read as (2026-12-25, the seventh), each fault as it was found,
and the questions - none of a table that has one reading."""
import itertools
import os

import pandas as pd
import pytest

from svcore import sweep
from svcore.sweep.conclusion import conclusion
from svcore.sweep.evaluate import answer, prepare
from svcore.sweep.noticed import layout_said, questions, read_as

BASE = [(kp, ki, w, round(20 - 3 * kp + 2.17 * ki + .31 * w + (kp * ki * 7 + w) % 5 / 9, 2), round(16.4 - 1.3 * kp + (ki * w) % 7 / 3, 2)) for kp in (1, 2, 3) for ki in (1, 2) for w in (0, 5, 10)]
NAMES = "Kp,Ki,wind,overshoot,settle"


def _text(rows, names=NAMES):
    return names + "\n" + "".join(",".join(map(str, r)) + "\n" for r in rows)


def _read(tmp_path, text, name="t.csv", **chosen):
    f = tmp_path / name
    f.write_bytes(text.encode("utf-8") if isinstance(text, str) else text)
    return sweep.read_table(str(f), use_cache=False, **chosen)


def _roles(df):
    return {c["name"]: c["role"] for c in sweep.describe(df)}


def _line(df):
    return " · ".join(x["text"] for x in read_as(df, _roles(df)))


def _best(df, goal, direction="min", *limits):
    q = {"roles": _roles(df), "goal": {"column": goal, "direction": direction}, "conditions": [{"column": c, "op": op, "value": v} for c, op, v in limits]}
    p = prepare(df, q)
    a = answer(p, q)
    return a["counts"], conclusion(p, a, q)


def _is_clean(df):
    assert len(df) == 18 and [tuple(r) for r in df.itertuples(index=False, name=None)] == [tuple(map(float, r)) for r in BASE], df
    assert _roles(df) == {"Kp": "param", "Ki": "param", "wind": "hold", "overshoot": "output", "settle": "output"}


# ------------------------------------------------------------------ what was silently wrong

PRESS = [(p, t, T, 1500 - abs(p - 80) * 9 - round(abs(t - 2.5) * 170) - (T - 20) * 4 + (p * 7 + T) % 13, .00021 + p * 1e-6) for p in (40, 60, 80, 100) for t in (1.5, 2.5, 3.5) for T in (20, 60)]


def _press():
    rows = [f"{p};{str(t).replace('.', ',')};{T};{f'{f:,}'.replace(',', '.')};{f'{x:.2E}'.replace('.', ',')}" for p, t, T, f, x in PRESS]
    return "\r\n".join(["Pressdruck;Haltezeit;Temperatur;Haltekraft;Leckrate", "bar;s;\u00b0C;N;mbar", *rows, "", "* gemessen auf Pr\u00fcfstand 3", "Freigabe: Hr. Maier; 12.03.2026"]).encode("cp1252") + b"\r\n"


def test_a_point_between_thousands_where_the_comma_is_the_decimal_mark(tmp_path):
    """978 beside 1.157: 1.357 was read as one and a third, and the weakest press was the best."""
    df = _read(tmp_path, _press())
    assert df["Haltekraft"].tolist() == [r[3] for r in PRESS] and df["Leckrate"].iloc[0] == pytest.approx(PRESS[0][4]) and len(df) == 24
    n, c = _best(df, "Haltekraft", "max", ("Haltekraft", ">=", 1100))
    want = {(p, t): min(r[3] for r in PRESS if r[:2] == (p, t)) for p, t, *_ in PRESS}
    assert n["holding"] == sum(v >= 1100 for v in want.values()) > 0 and c["best"]["goal"] == max(want.values())
    q = questions(df.attrs)
    assert len(q) == 1 and [o["read"] for o in q[0]["options"]] == [{"marks": {"Haltekraft": ","}}, {"marks": {"Haltekraft": "."}}] and q[0]["now"] == 0
    assert "Haltekraft" in q[0]["ask"]["text"] and "1157" not in q[0]["options"][1]["say"]["text"], q
    assert "decimal comma" in _line(df) and "1 question" in _line(df)
    # answered: nothing is asked any more, and the other way is really the other way
    assert not questions(_read(tmp_path, _press(), decimal=",").attrs) and not questions(_read(tmp_path, _press(), marks={"Haltekraft": ","}).attrs)
    assert _read(tmp_path, _press(), marks={"Haltekraft": "."})["Leckrate"].equals(df["Leckrate"]) and _read(tmp_path, _press(), marks={"Haltekraft": "."})["Haltekraft"].max() < 1000
    other = _read(tmp_path, _press(), decimal=".")
    assert other["Haltekraft"].max() < 1000 and not questions(other.attrs)


def test_the_signature_under_the_table_sums_nothing_up(tmp_path):
    said = [x["text"] for x in layout_said(_read(tmp_path, _press()).attrs)]
    assert not any("sum" in x for x in said) and any("Rows 28-29" in x and "lines of text" in x for x in said), said


SUM = f",,,{sum(r[3] for r in BASE):.2f},{sum(r[4] for r in BASE):.2f}\n"
MEAN = f",,,{sum(r[3] for r in BASE) / 18:.2f},{sum(r[4] for r in BASE) / 18:.2f}\n"
MEAN_ALL = f"{sum(r[0] for r in BASE) / 18:.2f},{sum(r[1] for r in BASE) / 18:.2f},{sum(r[2] for r in BASE) / 18:.2f}{MEAN[2:]}"
BLOCKS = NAMES + "\n" + "".join(f"Config {k + 1},,,,\n" + _text(BASE[k * 6:k * 6 + 6]).split("\n", 1)[1] for k in range(3))


@pytest.mark.parametrize("text, code, row", [
    (_text(BASE) + SUM, "n_sum_1", 20), (_text(BASE) + MEAN, "n_mean_1", 20), (_text(BASE) + MEAN_ALL, "n_mean_1", 20), (_text(BASE) + "\nTotal" + SUM, "n_total_1", 21),
    (NAMES + "\nLimit,,,12,18\n" + _text(BASE).split("\n", 1)[1], "n_limit_1", 2), (NAMES + "\nSpec,,,12,\nTarget,,,8,10\n" + _text(BASE).split("\n", 1)[1], "n_limit", 2),
    (BLOCKS, "n_heading", 2), (_text(BASE) + "\nchecked by: Dan,,,,\n", "n_note_1", 21), (_text(BASE) + ",,,55.5,1.25\n", "n_noinputs_1", 20)])
def test_a_row_that_is_no_run_with_or_without_a_word(tmp_path, text, code, row):
    df = _read(tmp_path, text)
    _is_clean(df)
    said = [x for x in layout_said(df.attrs) if x["code"] == code]
    assert said and said[0]["args"]["row"] == row, layout_said(df.attrs)
    if code not in ("n_heading", "n_note_1"):                   # ... unless a person says it is one (a line of words has nothing to be a run of)
        assert len(_read(tmp_path, text, keep=[row])) == 19
    assert len(_read(tmp_path, _text(BASE), drop=[3, 4])) == 16


def test_the_means_of_every_block_without_a_word(tmp_path):
    parts = [BASE[k * 6:k * 6 + 6] for k in range(3)]
    df = _read(tmp_path, NAMES + "\n" + "".join(_text(p).split("\n", 1)[1] + f",,,{sum(r[3] for r in p) / 6:.2f},\n" for p in parts))
    _is_clean(df)
    assert "rows 8, 15, 22 left out (means)" in _line(df)


def test_a_run_is_never_taken_for_a_summary(tmp_path):
    centre = [*BASE, (2, 1.5, 5, 14.9, 13.3)]                                                # the middle of a design, not the mean of its results
    assert len(_read(tmp_path, _text(centre))) == 19
    failed = [*BASE[:-1], (3, 2, 10, "", "")]
    assert len(_read(tmp_path, _text(failed))) == 18
    few = "a,b,y\n1,2,3\n2,1,4\n3,,5\n"                                                       # an input that is missing in one run
    assert len(_read(tmp_path, few)) == 3


def test_parentheses_are_a_minus_and_nothing_crashes(tmp_path):
    from openpyxl import Workbook
    from svcore.sweep.missed import missed
    from svcore.sweep.shape import at_of
    book = Workbook()
    book.active.append([*NAMES.split(","), "drift"])
    for i, r in enumerate(BASE):
        book.active.append([*r, f"({i / 10})" if i % 2 else i / 10])
    book.save(tmp_path / "p.xlsx")
    df = sweep.read_table(str(tmp_path / "p.xlsx"))
    assert df["drift"].tolist() == [-i / 10 if i % 2 else i / 10 for i in range(18)] and _roles(df)["drift"] == "output"
    assert any(x["code"] == "n_paren" for x in layout_said(df.attrs))
    # a case of numbers and words is sorted, whatever it is made of
    mixed = pd.DataFrame({"a": [1, 1, 2], "w": pd.Series([0, "gust", 0], dtype=object), "y": [1., 2, 3]})
    q = {"roles": {"a": "param", "w": "hold", "y": "output"}, "goal": {"column": "y", "direction": "min"}, "conditions": [{"column": "y", "op": "<=", "value": 2}]}
    p = prepare(mixed, q)
    assert missed(p, q, answer(p, q)["data"]["#holds"])["whole"] == 1
    assert at_of(mixed, ["w"], mixed.index.to_numpy())[0]["at"] == [0, "gust"]


def test_a_number_of_a_sheet_beside_words_with_decimal_commas_is_the_number_it_is(tmp_path):
    from openpyxl import Workbook
    book = Workbook()
    book.active.append(["a", "y"])
    for i, y in enumerate([1.771, 3.065, "-0,4597", 2.125, "-1,5"]):
        book.active.append([i, y])
    book.save(tmp_path / "m.xlsx")
    assert sweep.read_table(str(tmp_path / "m.xlsx"))["y"].tolist() == [1.771, 3.065, -.4597, 2.125, -1.5]


def test_a_unit_in_some_of_the_cells_is_read_or_said(tmp_path):
    rows = [(a, b, x) for (a, b), x in zip(itertools.product((1, 2, 3), (1, 2)), ("-999", "26 bar", "13 bar", "13 bar", "-999", "-999"))]
    df = _read(tmp_path, _text(rows, "a,b,p"))
    assert df["p"].dropna().tolist() == [26, 13, 13] and df.attrs["units"] == {"p": "bar"}
    df = _read(tmp_path, _text([(a, b, x.replace("-999", "FAIL")) for a, b, x in rows], "a,b,p"))
    assert any(x["code"] == "n_unit_cells" for x in layout_said(df.attrs)), layout_said(df.attrs)


def test_yes_and_no_after_the_results_do_not_say_which_blanks_are_meant(tmp_path):
    rows = [(a if b == 1 else "", b, round(a * 1.7 + b / 3, 2), "no" if b == 1 else "yes") for a in (1, 2, 3, 4) for b in (1, 2)]
    df = _read(tmp_path, _text(rows, "a,b,y,ok"))
    assert df["a"].tolist() == [1, 1, 2, 2, 3, 3, 4, 4] and df.attrs["layout"]["filled"]["columns"] == ["a"]
    # ... and a mean of a short block is seen though its column has a word where another result is
    df = _read(tmp_path, "run,d,b,f,g\n1,8,5,58.4,>900\n2,8,20,<0.5,10070\n,,,58.4,10070\n3,12,5,24.62,-\n4,12,20,47.68,17410\n")
    assert len(df) == 4 and df.attrs["layout"]["left"][0]["row"] == 4


def test_words_of_a_sheet_that_can_be_read_two_ways_are_asked_about(tmp_path):
    pd.DataFrame([["a", "b", "p"], *[[a, b, x] for (a, b), x in zip(itertools.product((1, 2, 3), (1, 2)), ("6,575 bar", "4,884 bar", "6,887 bar", "7,1 bar", "5,2 bar", "3,3 bar"))]]).to_excel(tmp_path / "s.xlsx", index=False, header=False)
    df = sweep.read_table(str(tmp_path / "s.xlsx"))
    assert df["p"].tolist() == [6.575, 4.884, 6.887, 7.1, 5.2, 3.3] and not questions(df.attrs)          # (7,1 says it)
    pd.DataFrame([["a", "b", "p"], *[[a, b, x] for (a, b), x in zip(itertools.product((1, 2, 3), (1, 2)), ("6,575 bar", "4,884 bar", "6,887 bar", "7,122 bar", "5,234 bar", "3,319 bar"))]]).to_excel(tmp_path / "s2.xlsx", index=False, header=False)
    assert [q["ask"]["code"] for q in questions(sweep.read_table(str(tmp_path / "s2.xlsx")).attrs)] == ["q_mark"]
    assert sweep.read_table(str(tmp_path / "s2.xlsx"), decimal=",")["p"].iloc[0] == 6.575 and sweep.read_table(str(tmp_path / "s2.xlsx"), decimal=".")["p"].iloc[0] == 6575


def test_a_run_whose_results_are_all_in_parentheses_is_no_other_table(tmp_path):
    rows = [(a, b, f"({a}.{b}2)" if (a, b) == (2, 1) else f"{a}.{b}5", f"({b}.{a}1)" if (a, b) == (2, 1) else f"{b}.{a}7") for a in (1, 2, 3) for b in (1, 2)]
    df = _read(tmp_path, "a,b,p,q\nLimit,,5,5\n" + _text(rows, "a,b,p,q").split("\n", 1)[1])
    assert len(df) == 6 and df["p"].tolist()[2] == -2.12 and "second" not in df.attrs["layout"]


def test_999_among_them_hides_no_thousands(tmp_path):
    ys = ["844", "1.443", "709", "999", "1.056", "1.458"]
    df = _read(tmp_path, _text([(a, b, y) for (a, b), y in zip(itertools.product((1, 2, 3), (1, 2)), ys)], "a,b,y"))
    assert df["y"].tolist() == [844, 1443, 709, 999, 1056, 1458] and [q["ask"]["code"] for q in questions(df.attrs)] == ["q_mark"]


def test_nothing_measured_but_once(tmp_path):
    df = _read(tmp_path, "a,b,y,z\n1,2,-999,80.55\n1,12,-999,58.2\n2,2,5.818,76.45\n2,12,-999,89.58\n")
    assert df["y"].isna().tolist() == [True, True, False, True] and [q["ask"]["code"] for q in questions(df.attrs)] == ["q_code"]


def test_a_mean_among_runs_most_of_which_failed(tmp_path):
    df = _read(tmp_path, "g,d,x,y,z\n3,5,7597,3.482,2.615\n3,12,19130,3.707,6.207\n,,13364,3.5945,4.411\n8,5,n/a,n/a,\n8,12,None,8.22,timeout\n,,,8.22,\n12,5,>900,5.318,n/a\n12,12,12920,8.071,8.73\n")
    assert len(df) == 6 and [x["row"] for x in df.attrs["layout"]["left"]] == [4, 7]


def test_two_lines_of_names_over_results_with_their_tolerance(tmp_path):
    df = _read(tmp_path, "Report 7,,,\n,,,\nSet,Set,Measured,Measured\nmaker,p,bar_in,mass\nA,3,7.179 \u00b1 0.2,6.547 bar\nA,8,8.526 \u00b1 0.2,3.117 bar\nB,3,2.238 \u00b1 0.2,4.337 bar\nB,8,5.11 \u00b1 0.2,8.943 bar\n")
    assert list(df.columns) == ["Set / maker", "Set / p", "Measured / bar_in", "Measured / mass"] and len(df) == 4 and df["Measured / mass"].iloc[0] == 6.547


def test_a_limit_of_1000_above_them_hides_no_thousands(tmp_path):
    ys = ["844", "1.443", "709", "1.056", "1.458", "1.120"]
    df = _read(tmp_path, "a,b,y\nTarget,,1000\n" + "".join(f"{a},{b},{y}\n" for (a, b), y in zip(itertools.product((1, 2, 3), (1, 2)), ys)))
    assert df["y"].tolist() == [844, 1443, 709, 1056, 1458, 1120] and [q["ask"]["code"] for q in questions(df.attrs)] == ["q_mark"]


def test_whole_number_results_that_partly_failed_are_results(tmp_path):
    p, q = ["19560", "16250", "FAIL", "17100", "<0.5", "9125"], [">900", "26800", "16550", "FAIL", "9041", "FAIL"]
    df = _read(tmp_path, "Set,Set,Measured,Measured\nmaker,load,p,q\n,kN,,\nConfig 4,,,\n" + "".join(f"{a},{b},{x},{y}\n" for (a, b), x, y in zip(itertools.product("AB", (10, 20, 30)), p, q)))
    assert _roles(df) == {"Set / maker": "param", "Set / load": "param", "Measured / p": "output", "Measured / q": "output"} and len(df) == 6


VALVE = "valve,gap,leak,cycles\n" + "".join(f"{v},{g},{x},{n}\n" for v, g, x, n in [
    ("A", 20, "1.60", 39516), ("A", 30, "<0.05", 42548), ("A", 40, "<0.05", 28883), ("B", 20, "1.48", 9983), ("B", 30, "n/a", 24855), ("B", 40, "0.20", 21800)])


def test_a_bound_that_is_sure_to_meet_the_limit_meets_it(tmp_path):
    """"<0.05" was an empty cell: the best was 21800, though 42548 meets "at most 0.3" whatever its leak is - and the page for the boss said only "no result"."""
    from app.boss_file import words
    from svcore.sweep import boss_page
    df = _read(tmp_path, VALVE)
    assert df["leak"].isna().sum() == 3 and [x[1:] for x in df.attrs["bounds"]["leak"]] == [["<", .05]] * 2

    def of(goal, *limits, way="max"):
        q = {"roles": _roles(df), "goal": {"column": goal, "direction": way}, "conditions": [{"column": c, "op": op, "value": v} for c, op, v in limits]}
        p = prepare(df, q)
        a = answer(p, q)
        return p, a, q, conclusion(p, a, q)
    p, a, q, c = of("cycles", ("leak", "<=", .3))
    assert c["best"]["goal"] == 42548 and a["counts"]["holding"] == 3 and a["counts"]["unknown"] == 1
    said = [x["text"] for x in c["noticed"]]
    assert any('"<0.05" in row 3' in x and "2 cells" in x for x in said) and any('"n/a", in row 6' in x for x in said), said
    html = boss_page.page(p, a, q, c, words("en"), "en").html()
    assert "are bounds, such as" in html and "is not a number" in html
    assert of("cycles", ("leak", ">=", .3))[1]["counts"]["holding"] == 2                       # it is sure to break this one
    _, a, _, c = of("cycles", ("leak", "<=", .01))                                          # 0.05 is over it, and less may be under: not known
    assert a["counts"]["unknown"] == 3 and c["best"] is None and not any("bounds" in x["text"] for x in c["noticed"])
    _, a, _, c = of("leak", ("leak", "<=", .3), way="min")                                  # as a goal it is no number: it meets the limit, and has no rank
    assert a["counts"]["unknown"] == 1 and a["counts"]["holding"] == 3 and c["best"]["goal"] == .2 and "2 that meet the limit" in c["head"]["notes"][0]["text"], c["head"]
    two = sweep.combine([df, df], ["a.csv", "b.csv"], source="_source")
    assert [i for i, *_ in two.attrs["bounds"]["leak"]] == [1, 2, 7, 8]


def test_yes_and_no_as_numbers_when_a_person_wants_a_limit_on_them(tmp_path):
    rows = [(a, b, a * 1.5 + b, "ja" if a > 1 else "nein") for a in (1, 2, 3) for b in (1, 2)]
    df = _read(tmp_path, _text(rows, "a,b,y,fest"))
    assert _roles(df)["fest"] == "ignore"
    df = _read(tmp_path, _text(rows, "a,b,y,fest"), cells={"fest": "yesno"})
    assert df["fest"].tolist() == [0, 0, 1, 1, 1, 1]
    q = {"roles": {"a": "param", "b": "param", "y": "output", "fest": "output"}, "goal": {"column": "y", "direction": "min"}, "conditions": [{"column": "fest", "op": ">=", "value": 1}]}
    p = prepare(df, q)
    assert conclusion(p, answer(p, q), q)["best"]["values"] == {"a": 2, "b": 1}


def test_blank_is_no_value(tmp_path):
    df = _read(tmp_path, _text([(*r, "rerun" if i == 4 else "") for i, r in enumerate(BASE)], NAMES + ",remark"))
    c = next(c for c in sweep.describe(df) if c["name"] == "remark")
    assert c["why"] == {"code": "filled", "args": {"n": 1, "of": 18}} and c["role"] == "ignore"
    same = next(c for c in sweep.describe(df.assign(remark="x")) if c["name"] == "remark")
    assert same["why"]["code"] == "constant"


def _spelled(how):
    kinds = {1: "PID", 2: "LQR", 3: "MPC"}
    return _text([(how(kinds[r[0]], i), *r[1:]) for i, r in enumerate(BASE)], "ctrl,Ki,wind,overshoot,settle")


@pytest.mark.parametrize("how", [lambda x, i: x + " " * (i % 2), lambda x, i: x.lower() if i % 3 == 1 else x, lambda x, i: x + "." * (i % 4 == 0)])
def test_one_label_in_two_spellings_is_one_combination(tmp_path, how):
    clean, df = _read(tmp_path, _spelled(lambda x, i: x)), _read(tmp_path, _spelled(how))
    assert df["ctrl"].tolist() == clean["ctrl"].tolist() and "joined" not in clean.attrs.get("layout", {})
    assert _best(df, "overshoot", "min", ("overshoot", "<=", 15))[0]["sets"] == 6
    assert any(x["code"] == "n_joined" for x in layout_said(df.attrs)) and not questions(df.attrs)
    assert df["ctrl"].nunique() < _read(tmp_path, _spelled(how), join=False)["ctrl"].nunique()


def test_two_things_that_differ_by_a_capital_are_asked_about(tmp_path):
    rows = [(m, k, w, round(k * 1.7 + w / 9 + (m == "A") * .33, 2)) for m in ("a", "A") for k in (1, 2, 3) for w in (0, 5)]
    text = _text(rows, "mix,k,wind,y")
    df = _read(tmp_path, text)
    q = questions(df.attrs)
    assert df["mix"].nunique() == 2 and [x["ask"]["code"] for x in q] == ["q_labels"]
    assert _read(tmp_path, text, join=True)["mix"].nunique() == 1 and not questions(_read(tmp_path, text, join=False).attrs)


def test_a_result_with_its_tolerance_stays_a_result(tmp_path):
    df = _read(tmp_path, _text([(*r[:3], f"{r[3]} \u00b1 0.2", r[4]) for r in BASE]))
    _is_clean(df)
    assert any(x["code"] == "n_pm" for x in layout_said(df.attrs))
    df = _read(tmp_path, _text([(*r[:3], f"{r[3]} bar", r[4]) for r in BASE]))
    _is_clean(df)
    assert df.attrs["units"] == {"overshoot": "bar"}
    _is_clean(_read(tmp_path, _text([(*r[:3], str(r[3]).replace("-", "\u2212"), r[4]) for r in BASE])))


def test_two_columns_of_one_name_and_two_lines_of_names(tmp_path):
    from svcore.sweep.evaluate import prepare as _prepare
    df = _read(tmp_path, _text(BASE, "Kp,Ki,wind,force,force"))
    assert list(df.columns)[3:] == ["force (column 4)", "force (column 5)"]
    old = {"roles": {"Kp": "param", "Ki": "param", "wind": "hold", "force": "output", "force.1": "output"}, "goal": {"column": "force.1", "direction": "min"}, "conditions": [], "derived": [{"name": "d", "role": "output", "expr": 'col("force.1") * 2'}]}      # a study kept before
    p = _prepare(df, old)
    assert answer(p, old)["counts"]["sets"] == 6 and p.outputs[:2] == ["force (column 4)", "force (column 5)"] and old["derived"][0]["expr"] == 'col("force (column 5)") * 2'
    _is_clean(_read(tmp_path, "Gains,,Env,Results,\n" + _text(BASE)))
    df = _read(tmp_path, "Gains,,Env,Force,\n" + _text(BASE, "Kp,Ki,wind,left,right"))
    assert list(df.columns) == ["Kp", "Ki", "wind", "left", "right"]
    df = _read(tmp_path, "Pressure,,Force,\n" + "in,out,in,out\n" + "".join(f"{a},{b},{a * 1.5 + b},{b * 2.5}\n" for a, b in itertools.product((1, 2, 3), (1, 2))))
    assert list(df.columns) == ["Pressure / in", "Pressure / out", "Force / in", "Force / out"] and len(df) == 6
    df = _read(tmp_path, "Speed,Load,Force,Heat\nset,set,measured,measured\n" + "".join(f"{a},{b},{a * 1.5 + b},{b * 2.5 + a}\n" for a, b in itertools.product((1, 2, 3), (1, 2))))
    assert list(df.columns) == ["Speed / set", "Load / set", "Force / measured", "Heat / measured"] and len(df) == 6
    pd.DataFrame([["a", None, "y"], *[[i, i * 2, i * 1.5] for i in range(5)]]).to_excel(tmp_path / "u.xlsx", index=False, header=False)
    assert list(sweep.read_table(str(tmp_path / "u.xlsx")).columns) == ["a", "column 2", "y"]


# ------------------------------------------------------------------ what can only be asked

def test_a_code_for_nothing_measured_is_asked(tmp_path):
    text = _text([(*r[:3], -999 if i in (4, 13) else r[3], r[4]) for i, r in enumerate(BASE)])
    df = _read(tmp_path, text)
    assert df["overshoot"].isna().sum() == 2 and [x["ask"]["code"] for x in questions(df.attrs)] == ["q_code"]
    n, c = _best(df, "overshoot")
    assert n["unknown"] == 2 and c["best"]["goal"] > 0
    real = _read(tmp_path, text, missing=[])
    assert real["overshoot"].min() == -999 and not questions(real.attrs) and not questions(_read(tmp_path, text, missing=[-999]).attrs)
    big = _read(tmp_path, text.replace("-999", "1000000"))                                     # a penalty, or nothing? kept as it is, and asked
    assert big["overshoot"].max() == 1e6 and questions(big.attrs)[0]["now"] == 1


def test_a_thousand_in_a_file_with_decimal_points(tmp_path):
    rows = [(a, b, 978 if (a, b) == (1, 1) else 1000 + a * 157 + b, a * .25 + b) for a in (1, 2, 3) for b in (1, 2, 3)]
    for sep, cell in ((";", lambda v: f"{v:,}"), (",", lambda v: f'"{v:,}"' if v > 999 else str(v)), (",", lambda v: f"{v:,}".replace(",", "."))):
        df = _read(tmp_path, f"a{sep}b{sep}force{sep}x\n" + "".join(sep.join([str(a), str(b), cell(f), str(x)]) + "\n" for a, b, f, x in rows))
        assert df["force"].tolist() == [r[2] for r in rows] and [q["ask"]["code"] for q in questions(df.attrs)] == ["q_mark"], df
    df = _read(tmp_path, "a;b;force\n" + "".join(f"{a};{b};{f + .5:,}\n" for a, b, f, _ in rows))          # 1,157.5: written, not asked
    assert df["force"].tolist() == [r[2] + .5 for r in rows] and not questions(df.attrs)


def test_a_grid_that_is_full_when_two_spellings_are_one(tmp_path):
    text = _text([(("P10" if i == 7 else "P-10") if r[0] == 1 else "P-20" if r[0] == 2 else ("P30" if i == 16 else "P-30"), *r[1:]) for i, r in enumerate(BASE)], "add,Ki,wind,overshoot,settle")
    text = text.replace("P-10,1,5", "P10,1,5")
    df = _read(tmp_path, text)
    assert [x["ask"]["code"] for x in questions(df.attrs)] == ["q_similar"]
    assert _read(tmp_path, text, join=True, similar=True)["add"].nunique() == 3 and not questions(_read(tmp_path, text, join=True, similar=False).attrs)


def test_blocks_of_the_same_combinations_under_headings(tmp_path):
    body = [_text([(*r[:4], round(r[4] + k, 2)) for r in BASE]).split("\n", 1)[1] for k in range(2)]
    text = NAMES + "\nRig A,,,,\n" + body[0] + "Rig B,,,,\n" + body[1]
    df = _read(tmp_path, text)
    assert df["Block"].tolist() == ["Rig A"] * 18 + ["Rig B"] * 18 and [x["ask"]["code"] for x in questions(df.attrs)] == ["q_blocks"]
    assert "Block" not in _read(tmp_path, text, blocks=False).columns


# ------------------------------------------------------------------ no table at all

@pytest.mark.parametrize("name, data, kind", [
    ("letter.txt", b"Dear Yael,\nPlease find attached the results.\nRegards, Dan\n", "a text"), ("page.xls", b"<html><table><tr><td>Kp</td></tr></table></html>", "a web page"),
    ("page.csv", b"<!DOCTYPE html>\n<html><body>1,2,3</body></html>", "a web page"), ("doc.csv", b"%PDF-1.4\n%\xe2\xe3\n1 0 obj\n<< /Type /Catalog >>\nendobj\n", "a PDF document"),
    ("sheet.csv", b"PK\x03\x04" + b"\x00" * 40, "an Excel or a Word file"), ("blob.csv", b"\x01\x00\x02a,b\x00\n", "a program's own file"), ("text.xlsx", b"a,b\n1,2\n", "text with an Excel name")])
def test_what_is_no_table_is_refused_in_plain_words(tmp_path, name, data, kind):
    with pytest.raises(sweep.SweepError, match="not a table") as e:
        _read(tmp_path, data, name)
    assert kind in str(e.value)


# ------------------------------------------------------------------ nothing is asked of a table that has one reading

def test_a_clean_table_is_asked_nothing_and_its_line_is_there(tmp_path):
    df = _read(tmp_path, _text(BASE))
    _is_clean(df)
    assert _line(df) == "18 runs = 6 combinations \u00d7 3 values of wind" and not questions(df.attrs) and "layout" not in df.attrs


def test_no_table_of_the_repository_is_asked_anything():
    here = os.path.join(os.path.dirname(__file__), "..", "..")
    asked, n = {}, 0
    for top in ("examples", "backend/tests"):
        for folder, _, files in os.walk(os.path.join(here, top)):
            for f in files:
                path = os.path.join(folder, f)
                if f.lower().endswith((".csv", ".tsv", ".xlsx", ".parquet")) and os.path.getsize(path) < 5 << 20:
                    try:
                        df = sweep.read_table(path, use_cache=False)
                    except Exception:                      # noqa: BLE001 - a file of another kind
                        continue
                    n += 1
                    if x := questions(df.attrs):
                        asked[path] = [q["ask"]["text"] for q in x]
    assert n > 40 and not asked, asked


def test_an_answer_does_not_depend_on_what_was_asked_before(tmp_path):
    """The table as prepared is kept while only the limits change - and a bound ("<0.05") counts by the limits: Results opened before the limit was set kept the
    best of a table without its bounds, beside a line that said they are judged."""
    import random

    from app.routes import sweep as r
    rng = random.Random(7)
    f = tmp_path / "leak.csv"
    f.write_text("gap,valve,leak,cycles\n" + "".join(f"{g},{v},{rng.choice(['<0.05', '>9', *(str(rng.randint(1, 250) / 100) for _ in range(5))])},{rng.randint(1000, 90000)}\n" for g in range(6) for v in "ABC"))
    from fastapi.testclient import TestClient

    from app.main import app
    c = TestClient(app)
    tid = c.post("/api/sweep/open", json={"path": str(f)}).json()["id"]
    roles = {"gap": "param", "valve": "param", "leak": "output", "cycles": "output"}
    asks = [{"roles": roles, "objectives": [{"column": "cycles", "direction": "max", "weight": 1}], "conditions": [] if lim is None else [{"column": "leak", "op": op, "value": lim, "mode": "all"}]}
            for op, lim in (("<=", None), ("<=", .3), ("<=", .01), (">=", 1), ("<=", 2))]
    df = r._get(tid)["df"]
    assert {s for _, s, _ in df.attrs["bounds"]["leak"]} == {"<", ">"}
    for _ in range(30):
        q = rng.choice(asks)
        got, fresh = sweep.answer(r._prepared(tid, q), q), sweep.answer(sweep.prepare(df, q), q)
        assert got["counts"] == fresh["counts"], q["conditions"]


def test_an_answer_about_one_column_changes_that_column(tmp_path):
    """1,000 is a thousand in one column and 2,909 two and more in another: the answer about the speed made 2909 of every deflection, and nothing said so."""
    rows = [(1000, 1, 4313, 2.909), (1000, 2, 4417, 1.974), (2000, 1, 4031, 2.834), (2000, 2, 4042, 2.918), (3000, 1, 4471, 2.815), (3000, 2, 4595, 1.605)]
    text = "velocity;height;load;deflection\n" + "".join(f"{v:,};{h};{f:,};{d:.3f}\n".replace(".", ",") for v, h, f, d in rows)
    df = _read(tmp_path, text.encode())
    q = questions(df.attrs)
    assert len(q) == 1 and all(c in q[0]["ask"]["text"] for c in ("velocity", "load", "deflection")), q       # (every column the answer is about is named)
    whole = _read(tmp_path, text.encode(), **q[0]["options"][0]["read"])
    assert whole["velocity"].tolist()[0] == 1000 and whole["deflection"].tolist()[0] == 2909
    # each its own
    each = questions(_read(tmp_path, text.encode(), **q[0]["options"][2]["read"]).attrs)
    assert [x["ask"]["args"]["column"] for x in each] == ["velocity", "load", "deflection"]
    read = {"marks": {}}
    for x, k in zip(each, (0, 0, 1)):
        read["marks"].update(x["options"][k]["read"]["marks"])
        now = _read(tmp_path, text.encode(), each=True, **read)
        assert all(now[c].equals(df[c]) for c in df.columns if c not in read["marks"]), read
    assert [tuple(r) for r in now.itertuples(index=False, name=None)] == rows and not questions(now.attrs)
    assert "1,000 in velocity, load is 1000" in _line(now) and "2,909 in deflection is 2.909" in _line(now), _line(now)


def test_numbers_with_a_decimal_point_are_not_the_question_about_the_comma(tmp_path):
    """1,000 is asked about; 4.313 beside it, with a point, is what it is whichever way that is answered - or is asked about itself."""
    text = "v;h;f\n" + "".join(f"{v};{h};{4.313 + .137 * h + k * .211:.3f}\n" for k, v in enumerate(("1,000", "2,000", "3,000")) for h in (1, 2))
    df = _read(tmp_path, text.encode())
    for o in questions(df.attrs)[0]["options"]:
        assert _read(tmp_path, text.encode(), **o["read"])["f"].tolist() == df["f"].tolist() and df["f"].max() < 10, o


def test_answers_are_kept_beside_one_another(tmp_path):
    from fastapi.testclient import TestClient

    from app.main import app
    c = TestClient(app)
    (tmp_path / "t.csv").write_text("v;h;f\n1,000;1;4,313\n1,000;2;4,417\n2,000;1;4,031\n2,000;2;4,042\n")
    r = c.post("/api/sweep/open", json={"path": str(tmp_path / "t.csv")}).json()
    for want, k in ((2, 2), (1, 0), (0, 1)):               # one by one; v: thousands; f: a decimal comma
        r = c.post("/api/sweep/read-as", json={"id": r["id"], "read": r["summary"]["asks"][0]["options"][k]["read"], "add": True}).json()
        assert len(r["summary"].get("asks") or []) == want
    from app.routes import sweep as routes
    assert routes._get(r["id"])["df"].iloc[0].tolist() == [1000, 1, 4.313]


def test_a_remark_beside_a_few_runs_is_no_condition(tmp_path):
    """"strong wind" beside one run and "measured twice" beside another: the column became one that the answer must hold in every value of."""
    rows = [(a, m, round(8 - a / 9 + m / 60, 3)) for a in (10, 20, 30, 40) for m in (80, 100, 120)]
    for name, said in (("remark", {2: "strong wind", 7: "measured twice"}), ("notes", {2: "strong wind", 7: "measured twice", 9: "sensor drift"}), ("\u05d4\u05e2\u05e8\u05d5\u05ea", {1: "x"}),
                       ("comments (operator)", {2: "Dana", 7: "Avi", 8: "Dana"}), ("who", {2: "Dana", 7: "Avi"})):
        df = _read(tmp_path, ("angle,mass,miss," + name + "\n" + "".join(f"{a},{m},{y},{said.get(i, '')}\n" for i, (a, m, y) in enumerate(rows))).encode())
        assert _roles(df)[name] == "ignore" and _roles(df)["miss"] == "output", (name, _roles(df))
    # words that are a condition stay one: every run has its, or most do
    for vals in (lambda i: ("calm", "gusty")[i % 2], lambda i: "" if i % 6 == 0 else ("calm", "gusty")[i % 2]):
        df = _read(tmp_path, ("angle,mass,miss,air\n" + "".join(f"{a},{m},{y},{vals(i)}\n" for i, (a, m, y) in enumerate(rows))).encode())
        assert _roles(df)["air"] == "hold"


def test_every_column_that_reads_two_ways_is_asked_about(tmp_path):
    """519 beside 1.498 in one column and 6,296 in another: only the first was asked, and the other became 6296 without a word."""
    rows = [(1, 1, "519", "6,296"), (1, 2, "1.498", "3,995"), (2, 1, "1.450", "8,762"), (2, 2, "563", "4,675"), (3, 1, "1.104", "2,149"), (3, 2, "1.798", "7,362")]
    text = ("a;b;p;leak\n" + "".join(";".join(map(str, r)) + "\n" for r in rows)).encode()
    df = _read(tmp_path, text)
    q = questions(df.attrs)
    assert [x["ask"]["args"]["columns"] for x in q] == [["p"], ["leak"]]
    assert df["p"].max() == 1798 and df["leak"].max() == 8.762 and [x["now"] for x in q] == [0, 1]      # (one reading of the file: the comma its decimal mark)
    for x in q:                                            # one answered: the other is still asked, and reads as it did
        for o in x["options"]:
            now = _read(tmp_path, text, **o["read"])
            other = "leak" if x["ask"]["args"]["columns"] == ["p"] else "p"
            assert now[other].equals(df[other]) and [y["ask"]["args"]["columns"] for y in questions(now.attrs)] == [[other]]


def test_a_bound_over_the_limit_breaks_it_and_is_shown_as_it_is_written(tmp_path):
    """">100" against "at most 100" was not known: it is more than 100. ">=100" may be 100. And with a limit of 50 the table had a plain 100."""
    text = "a,b,cost,delay\n" + "".join(f"{a},{b},{a + b / 10},{d}\n" for (a, b), d in zip([(a, b) for a in (1, 2, 3) for b in (1, 2)], ("41", ">100", "78", "22", ">=100", "43")))
    df = _read(tmp_path, text.encode())
    for lim, over, open_ in ((100, 1, 1), (99, 2, 0), (50, 3, 0), (120, 0, 2)):
        q = {"roles": _roles(df), "goal": {"column": "cost", "direction": "min"}, "conditions": [{"column": "delay", "op": "<=", "value": lim}]}
        a = answer(prepare(df, q), q)
        assert (a["conditions"][0]["broken"], a["counts"].get("unknown", 0)) == (over, open_), lim
        shown = {m["name"]: m.get("bounds") for m in a["columns"]}
        if lim == 50:
            assert shown["#c0.worst"] == {"1": ">100", "4": "\u2265100"} == shown["delay"] and not shown["cost"]
    strict = {"roles": _roles(df), "goal": {"column": "cost", "direction": "min"}, "conditions": [{"column": "delay", "op": ">=", "value": 100}]}
    assert answer(prepare(df, strict), strict)["counts"]["holding"] == 2


def test_three_digits_after_the_comma_are_asked_about_in_a_file_of_decimal_commas(tmp_path):
    """0,5 says that the comma is the decimal mark, and "1,000" rpm and "8,223" h were read as 1 and 8.223 without a word."""
    text = "speed;gap;torque;life\n" + "".join(f"{s};{g};{t};{h}\n" for s, g, t, h in (("1,000", "0,5", "36,7", "5,115"), ("1,000", "1,0", "33,4", "5,892"), ("1,500", "0,5", "41,8", "7,446"), ("1,500", "1,0", "38,5", "8,223")))
    df = _read(tmp_path, text.encode())
    q = questions(df.attrs)
    assert [x["ask"]["args"]["columns"] for x in q] == [["speed", "life"]] and q[0]["now"] == 1 and df["speed"].max() == 1.5
    now = _read(tmp_path, text.encode(), **q[0]["options"][0]["read"])
    assert now["speed"].tolist() == [1000, 1000, 1500, 1500] and now["life"].max() == 8223 and now["gap"].equals(df["gap"]) and not questions(now.attrs)
    assert not questions(_read(tmp_path, text.replace("5,892", "5,89").replace("1,500", "0,500").encode()).attrs)          # (one cell that says it: nothing to ask)


def test_a_cell_with_the_other_mark_is_no_thousand(tmp_path):
    """"<0.5" in a column answered to have decimal commas was read as "<5"."""
    text = "a;b;leak\n" + "".join(f"{a};{b};{x}\n" for (a, b), x in zip([(a, b) for a in (1, 2, 3, 4) for b in (1, 2)], ("1,357", "2,468", "<0.5", "3,125", "1,250", "2,750", "4,125", "2,875")))
    df = _read(tmp_path, text.encode(), marks={"leak": ","})
    assert df["leak"].iloc[0] == 1.357 and df.attrs["bounds"]["leak"] == [[2, "<", .5]]


def test_a_column_that_is_not_used_says_why(tmp_path):
    """"1,380.0" beside a column with decimal commas is read as words: it was "Not used", and nobody was told why. A run's name taken as an input is said too."""
    text = "id,flow,drop,power,cost\n" + "".join(f'P{i},{f},"1,{300 + 37 * i}.0","1.{90 + 3 * i:03d},5",{i % 3 + .5}\n' for i, f in enumerate((10, 10, 10, 12, 12, 12, 15, 15, 15), 1))
    said = " ".join(x["text"] for x in layout_said(_read(tmp_path, text.encode()).attrs))
    assert "drop is not used: its numbers are written with other marks than the rest of the file, such as 1,337.0" in said, said
    rows = [(f"V{i}", a, b, a + b / 7) for i, (a, b) in enumerate([(a, b) for a in (1, 2, 3) for b in (1, 2)], 1)]
    df = _read(tmp_path, ("Versuch,a,b,y\n" + "".join(",".join(map(str, r)) + "\n" for r in rows)).encode())
    for role, there in (("param", True), ("id", False)):
        q = {"roles": {**_roles(df), "Versuch": role}, "goal": {"column": "y", "direction": "min"}, "conditions": []}
        p = prepare(df, q)
        assert any("Versuch has another value in every row" in x["text"] for x in conclusion(p, answer(p, q), q)["noticed"]) == there
