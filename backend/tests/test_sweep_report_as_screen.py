"""The report goes to other people: it says what the screen says (the fourth checker, 2026-12-25). Class A: every combination it names with the table it is
from, no "within the limits" where there is none, a list that is cut says so. Class B: a list ranked by several goals shows each goal's number. Class C: a
person's own table - a column that numbers the rows, results that are missing, a text among numbers - is counted and said the same everywhere."""
import random
import re

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import boss_file, sweep_report
from app.main import app
from app.routes.sweep import _register
from svcore.sweep import boss_page, summary
from svcore.sweep.columns import describe
from svcore.sweep.conclude import said
from svcore.sweep.conclusion import conclusion, what_if
from svcore.sweep.evaluate import answer, prepare
from test_report_sweep_part import _expand

web = TestClient(app)
BARE = lambda s: re.sub("[\u2066-\u2069]", "", s)                      # noqa: E731
NAMES = ("design_A.csv", "design_B.csv", "design_C.csv")


def table(g, sparse=0.0):
    """Three suppliers' tables as one: each combination in one or several winds, results missing in a share of the rows."""
    df = pd.DataFrame([[f, a, b, w, 5 + g.randint(0, 9999) / 700, g.randint(1, 20), g.randint(1, 9999) / 700]
                       for f in NAMES for a in range(5) for b in range(4) for w in g.sample((0, 5, 10), g.randint(1, 2))],
                      columns=["_source", "a", "b", "wind", "miss", "over", "time"])
    for c in ("miss", "over", "time"):
        df.loc[[g.random() < sparse for _ in range(len(df))], c] = np.nan
    df.attrs["source"] = "_source"
    return df


def question(role="hold", limit=14, goals=1, optimize=("miss", "time")):
    obj = [{"column": c, "direction": "min", "weight": 1} for c in optimize][:goals]
    return {"roles": {"_source": "param", "a": "param", "b": "param", "wind": role, "miss": "output", "over": "output", "time": "output"}, "goal": obj[0],
            "objectives": obj if goals > 1 else [], "conditions": [] if limit is None else [{"column": "over", "op": "<=", "value": limit}]}


def report(df, q, args=("top 5",), lang="en", **more):
    include = {"plot": False, "map": False, "points": False, "contour": False, "table": True, "provenance": False}
    t = {"id": _register(df, "", "t", 0)["id"], "question": q, "title": "t", "sections": [], "summary": [], "ready": True, "labels": {}, "columns": ["#rank", "a", "b", "#goal", "#holds"],
         "axes": ["a"], "include": include, **more}
    return BARE(_expand({"table": t}, list(args), lang)[0])


STATES = [(r, lim, n) for r in ("hold", "ignore") for lim in (None, 14, 3) for n in (1, 2)]


@pytest.mark.parametrize("role,limit,goals", STATES)
def test_the_report_names_the_table_of_each_combination(role, limit, goals):
    """F1: "we choose Kp 2, Ki 0.06" of three suppliers' tables: whose? The page for the boss said (design_A)."""
    g = random.Random(f"{role}{limit}{goals}")
    for lang in ("en", "he"):
        df = table(g)
        q = question(role, limit, goals)
        p = prepare(df, q)
        a = answer(p, q)
        c = conclusion(p, a, q)
        r = df.iloc[g.randrange(len(df))]
        chosen = {"chosen": {"set": {"_source": r["_source"], "a": int(r.a), "b": int(r.b)}, "why": "calm"}}
        for decision in ({}, chosen):
            text = report(df, q, lang=lang, decision=decision)
            page = BARE(boss_page.page(p, a, q, c, boss_file.words(lang), lang).html())
            head = text.split("\n|")[0]
            for m in re.finditer(r"a (\d), b (\d)(.{0,14})", head):
                assert re.match(r" \(design_[ABC]\)", m[3]), (m[0], head)
            if decision:
                assert f"a {int(r.a)}, b {int(r.b)} ({r['_source'][:-4]})" in head, head
            elif c["head"]["mark"] == "star":
                t = f"({c['best']['table'][:-4]})"
                assert t in head and t in page, head


def test_a_limit_is_spoken_of_only_where_there_is_one():
    """F2: the scatter's legend read "within the limits" on a study with none; a combination that is not known is not one that fails (F8)."""
    g = random.Random(3)
    for limit, sparse, want in ((None, 0, None), (14, 0, ["the others", "holds"]), (14, .3, ["the others", "not known", "holds"])):
        df = table(g, sparse)
        q = question("ignore", limit)
        a = answer(prepare(df, q), q)
        fig = sweep_report.fig_scatter(a, "a", "#goal", {}, sweep_report.style_of({}))
        legend = fig.axes[0].get_legend()
        assert ([x.get_text() for x in legend.get_texts()] if legend else None) == want
        assert not re.search(r"meets? (the|every) limit|within the limit", report(df, q)) if limit is None else True


@pytest.mark.parametrize("n", range(6))
def test_a_list_that_is_cut_says_of_how_many(n):
    """F5: a Pareto front for each wind: 8 rows of 16, and nothing said there were more."""
    g = random.Random(n)
    df = pd.DataFrame([[a, w, 1 + a + g.random() * .1, 90 / (1 + a) + g.random() * .1] for a in range(30 if n % 2 else 12) for w in ((0, 5) if n < 3 else (a % 2 * 5,))], columns=["a", "wind", "miss", "time"])
    q = {"roles": {"a": "param", "wind": "hold", "miss": "output", "time": "output"}, "goal": {"column": "miss", "direction": "min"}, "conditions": [],
         "objectives": [{"column": c, "direction": "min", "weight": 1} for c in ("miss", "time")]}
    d = answer(prepare(df, q), q)["data"]
    front = int((d["#pareto"] == 1).sum())
    text = report(df, q, columns=["#rank", "a", "#goal"])
    part = text.split("The Pareto front")[1]
    part = part.split("\n#")[0]
    rows = [x for x in part.splitlines() if x.startswith("|")][2:]
    told = [tuple(map(int, m)) for m in re.findall(r"[Tt]he first (\d+) of (\d+)", part)]
    assert len(rows) == front and not told or sum(x for x, _ in told) == len(rows) and sum(of for _, of in told) == front, (len(rows), front, told)


@pytest.mark.parametrize("role", ["hold", "ignore"])
def test_a_list_by_several_goals_shows_each_ones_number(role):
    """F3, F4: "the 5 best" ranked 6.59 above 5.09 with nothing beside it; *What if* gave one number, unnamed."""
    from svcore.sweep.boss_picture import number
    for n in range(6):
        df = table(random.Random(n))
        q = question(role, 14, 2)
        p = prepare(df, q)
        a = answer(p, q)
        c, d = conclusion(p, a, q), a["data"]
        text = report(df, q, ("top 4",))
        lists = [x for x in re.split(r"\n(?=#)", text) if "miss" in x and "|" in x]
        assert lists and all("time" in x for x in lists), text
        for place in c["places"]:
            assert set(place["goals"]) == {"miss", "time"}
        if c["best"] is None:
            continue
        for value in (0, 4):
            w = what_if(p, a, q, "a", value)
            if w["goal"] is not None:
                assert w["goals"] == pytest.approx({"miss": float(d["#goal"][w["set"]]), "time": float(d["#obj1"][w["set"]])})
        if role == "ignore":
            for x in (e for v in (0, 5, 10) for e in what_if(p, a, q, "wind", v)["each"] if "now" in e["args"] or "then" in e["args"]):
                assert re.search(r"miss [\d.]+, time [\d.]+", x["text"]), x["text"]
        assert number(float(d["#obj1"][c["best"]["set"]])) in text


@pytest.mark.parametrize("name", ["run #", "#", "Run No.", "test id", "case_index", "RunID", "מס' ריצה", "מספר ריצה", "Trial-Nr", "no", "Sample"])
def test_a_column_that_numbers_the_rows_is_no_input(name):
    """F7: `run #` 1 - 30 was read as an input to choose, and "every combination was measured at one load only"."""
    more = {"kp": [1., 2, 3] * 4, "wind": [0] * 6 + [5] * 6, "miss": [3 + .1 * i ** 1.3 for i in range(12)]}
    roles = lambda v: {c["name"]: c["role"] for c in describe(pd.DataFrame({name: v, **more}))}                              # noqa: E731
    assert roles(range(1, 13))[name] == "id" and roles(range(12))[name] == "id"
    assert roles([1, 2, 3, 4] * 3)[name] != "id" or re.search(r"run|id|index|#", name, re.I)                                 # (a case of four values is one)


@pytest.mark.parametrize("name", ["blades", "gain", "stage", "n", "runtime", "Kp gain", "mass no fuel"])
def test_an_input_that_counts_is_still_an_input(name):
    more = {"wind": [0] * 6 + [5] * 6, "miss": [3 + .1 * i ** 1.3 for i in range(12)]}
    assert {c["name"]: c["role"] for c in describe(pd.DataFrame({name: range(1, 13), **more}))}[name] == "param"


@pytest.mark.parametrize("goals", [1, 2])
def test_a_missing_result_is_not_known_everywhere(goals):
    """F8: ✗ in *All 15* and in the report, "unknown" in *Why*; 6 of 14 in Decide and 6 of 15 in Results."""
    from svcore.sweep.transfer import transfer_spec
    from app import sweep_decision
    seen = 0
    for n in range(8):
        df = table(random.Random(n), .12)
        q = question("ignore", 14, goals)
        p = prepare(df, q)
        a = answer(p, q)
        d, k = a["data"], a["counts"]
        # by hand: a row with a result over 14 breaks the limit; else one with a missing result is not known
        by = pd.Series(p.set_id).groupby(p.set_id)
        reads = ["miss", "over"] + (["time"] if goals > 1 else [])
        broken = by.apply(lambda s: bool((p.df["over"].to_numpy()[s.index] > 14).any())).to_numpy()
        gap = by.apply(lambda s: bool(p.df[reads].isna().to_numpy()[s.index].any())).to_numpy()
        open_ = gap & ~broken
        unknown = d["#unknown"] == 1 if "#unknown" in d else np.zeros(p.n_sets, bool)
        assert (unknown == open_).all() and ((d["#judged"] == 1) == ~open_).all() and k.get("unknown", 0) == open_.sum()
        seen += int(open_.sum())
        text = report(df, q, ("top 500",))
        if k["holding"] and k.get("unknown"):
            assert f"{k['holding']} of {k['sets']} combinations" in text and re.search(rf"\b{k['unknown']} (are|is) not known", text), text
        cells = sweep_report.table(a, ["#rank", "#holds"], {}, 500, list(range(p.n_sets)))[1]
        assert [r[-1] for r in cells] == ["–" if o else "✓" if h == 1 else "✗" for o, h in zip(open_, d["#holds"])]
        spec = transfer_spec(df, q, {"whole": True})
        assert spec["verdict"]["unknown"] == k.get("unknown", 0)
        said_ = sweep_decision.part(spec, figures=False)
        assert "*all*" not in said_ and "_source" not in said_, said_
    assert seen > 10


def test_one_count_of_rows_with_no_result():
    """F9: "2 runs failed" on Columns, "4 of 30 rows have no result" on Results: nothing failed, and it is one number."""
    for n in range(6):
        df = table(random.Random(n), .1)
        for q in (question("hold", 14, 1), question("ignore", None, 1), question("ignore", 14, 2)):
            need = [c["column"] for c in q["conditions"]] + [q["goal"]["column"]] + [o["column"] for o in q["objectives"]]
            on = conclusion_on(df, q)
            assert summary(df, q["roles"], need)["failedRuns"] == on["no_result"] == int(df[need].isna().any(axis=1).sum())


def conclusion_on(df, q):
    from svcore.sweep.evaluate import said_of_tables
    p = prepare(df, q)
    return said_of_tables(p, q, [])["computed_on"]


def test_a_text_among_numbers_is_told_for_as_long_as_the_column_is_used(tmp_path):
    """F9: "one cell is not a number" was a message that passes; the summary has it now, of one table and of several put together."""
    f = [tmp_path / n for n in ("a.csv", "b.csv")]
    for x in f:
        x.write_bytes(("kp,miss\n" + "\n".join(f"{i},{'not measured' if i == 3 and x is f[1] else i * 1.5}" for i in range(12)) + "\n").encode())
    one, two = (web.post("/api/sweep/open", json={"path": str(x)}).json() for x in f)
    ask = lambda i, role="output": web.post("/api/sweep/summary", json={"id": i, "roles": {"kp": "param", "miss": role}, "need": ["miss"]}).json()       # noqa: E731
    assert "notNumbers" not in ask(one["id"])
    assert ask(two["id"])["notNumbers"] == [{"column": "miss", "n": 1, "first": "not measured", "row": 5}]
    assert "notNumbers" not in ask(two["id"], "ignore") and ask(two["id"])["failedRuns"] == 1
    both = web.post("/api/sweep/combine", json={"ids": [one["id"], two["id"]], "names": ["a.csv", "b.csv"], "how": "concat", "source": "_source"}).json()
    assert ask(both["id"])["notNumbers"][0]["table"] == "b.csv", both


def test_a_count_is_whole():
    """`12832` runs read as "12830": four digits are for a measured value."""
    w = boss_page.Words(boss_file.words("en"), "en")
    text = BARE(w.said(said("h_no_result", k=12832, of=14001)))
    assert "12,832" in text and "14,001" in text, text


def test_what_if_says_how_many_were_run_there():
    """"Nothing meets the limits then" of a value at which one combination was tried, and it alone does not."""
    rows = [(1, 1, 9.0), (1, 2, 8.0), (2, 1, 30.0), (3, 1, 31.0), (3, 2, None), (4, 1, None)]
    df = pd.DataFrame([{"kd": a, "kp": b, "miss": v, "over": v} for a, b, v in rows])
    q = {"roles": {"kd": "param", "kp": "param", "miss": "output", "over": "output"}, "goal": {"column": "miss", "direction": "min"}, "conditions": [{"column": "over", "op": "<=", "value": 14}]}
    p = prepare(df, q)
    a = answer(p, q)
    text = {v: BARE(what_if(p, a, q, "kd", v)["said"]["text"]) for v in (2, 3, 4)}
    assert text[2].startswith("The only combination that was run with kd = 2 does not meet"), text
    assert "The only combination that came back with kd = 3" in text[3] and "1 more gave no result" in text[3], text
    assert "gave no result" in text[4] and "meet" not in text[4], text


def test_the_demo_says_against_what_it_measures():
    """The best shown is 1.2992 and the optimum 1.238, 4.9 % away; "6.02 %" is of the same values without the runs' noise: said."""
    from svcore import demo
    text = demo.sentence({"points": [{"runs": 768, "gap_pct": 6.02}], "tolerance_pct": .5, "optimum": {"score": 1.238}, "full_grid": {"values": 9261, "runs": 111132}, "saving": 144.7})
    assert "6.02 %" in text and "without the runs' noise (1.313 against 1.238)" in text, text


def test_tables_with_other_inputs_name_no_empty_input_and_no_column_of_the_apps(tmp_path):
    """"kp None, q 50" and "_source t09_pid.csv": a PID's table and an LQR's put together - in the report's parts, its words, the page and every sentence."""
    from svcore import sweep
    g = random.Random(9)
    (tmp_path / "pid.csv").write_text("kp,ki,wind,miss\n" + "".join(f"{a},{b},{w},{9 + g.random() * 9:.2f}\n" for a in (1, 2, 3) for b in (.1, .2) for w in (0, 8)))
    (tmp_path / "lqr.csv").write_text("q,r,wind,miss\n" + "".join(f"{a},{b},{w},{9 + g.random() * 9:.2f}\n" for a in (10, 50, 100) for b in (1, 5) for w in (0, 8)))
    df = sweep.combine([sweep.read_table(str(tmp_path / f)) for f in ("pid.csv", "lqr.csv")], ["pid.csv", "lqr.csv"], source="_source")
    roles = {"kp": "param", "ki": "param", "q": "param", "r": "param", "_source": "param", "wind": "hold", "miss": "output"}
    tree = {"column": "_source", "values": {"pid.csv": {"params": ["kp", "ki"]}, "lqr.csv": {"params": ["q", "r"]}}}
    for limit in (30, 15, 1):
        for more in ({}, {"options": tree}, {"options": {"column": "_source", "values": {"pid.csv": {"params": []}, "lqr.csv": {"params": []}}}}):
            for chosen in ({}, {"chosen": {"set": {"q": 50, "r": 1, "kp": None, "ki": None, "_source": "lqr.csv"}, "why": "coded"}}):
                q = {"roles": roles, "goal": {"column": "miss", "direction": "min"}, "conditions": [{"column": "miss", "op": "<=", "value": limit, "mode": "all"}], **more}
                p = prepare(df, {**q, **chosen})
                c = conclusion(p, answer(p, {**q, **chosen}), {**q, **chosen})
                texts = [str(c["head"]), boss_page.page(p, answer(p, q), q, c, boss_file.words("en"), "en").html()]
                texts += [report(df, q, args, lang, decision=chosen, columns=["#rank", "kp", "ki", "q", "r", "#goal", "#holds"], axes=["kp"]) for args in (("top 5",), ()) for lang in ("en", "he")]
                for x in texts[1:]:
                    bad = re.search(r".{40}(\bNone\b(?! gets)|\bnan\b|_source).{20}", x, re.S)
                    assert not bad, (limit, bool(more), bool(chosen), bad[0])
