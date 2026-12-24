"""SF-1 D: ready tables - one guess of the columns' roles with its reasons, tables put together, what an answer may say when
the sets did not run in every scenario, and an automatic report that never says "all is well" when it judged nothing."""
import json
import os

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from signalviewer import cli
from svcore import sweep
from svcore.sweep.missed import missed


def design(seed: int, n: int = 300, extra: str = "") -> pd.DataFrame:
    """Sampled gains, each run at one wind only - like the tables engineers send."""
    r = np.random.default_rng(seed)
    kp, ki = r.uniform(0.5, 5, n).round(2), r.uniform(0.01, 2, n).round(2)
    wind = r.choice([0, 5, 10], n)
    df = pd.DataFrame({"Kp": kp, "Ki": ki, "wind": wind,
                       "overshoot": (3 * (kp - 2.5) ** 2 + 4 * ki + 0.3 * wind + r.uniform(0, 1, n)).round(3),
                       "settle_time": (8 / kp + ki + r.uniform(0, .3, n)).round(3),
                       "fuel": (2 * kp + 0.2 * wind + ki + r.uniform(0, .2, n)).round(3)})
    if extra:
        df[extra] = r.uniform(20, 30, n).round(2)
    return df.drop_duplicates(["Kp", "Ki"], ignore_index=True)      # a run is a set


@pytest.fixture()
def tables(tmp_path):
    out = []
    for k, name in enumerate("ABC"):
        f = tmp_path / f"design_{name}.csv"
        design(k, extra="temperature" if name == "B" else "").to_csv(f, index=False)
        out.append(str(f))
    return out


def roles(df):
    return {c["name"]: c["role"] for c in sweep.describe(df)}


LIMITS = ["--condition", "overshoot<=10", "--condition", "settle_time<=4", "--goal", "fuel"]


def by_hand(df):
    return int(((df.overshoot <= 10) & (df.settle_time <= 4)).sum())


def run(capsys, *args):
    code = cli.main(["sweep", *args])
    return code, capsys.readouterr()


def test_sampled_gains_are_parameters_and_every_column_has_its_reason():
    cols = {c["name"]: c for c in sweep.describe(design(0))}
    assert {n: c["role"] for n, c in cols.items()} == {
        "Kp": "param", "Ki": "param", "wind": "hold", "overshoot": "output", "settle_time": "output", "fuel": "output"}
    assert all(c["why"]["code"] and isinstance(c["why"]["args"], dict) for c in cols.values())


def test_a_kept_tables_results_are_never_parameters():
    """The exe's collected table: miss, time and energy were guessed as parameters when their few values repeated."""
    rows = [(d, a, w) for d in (1500, 2000) for a in (20, 40, 60, 80) for w in (0, 5)]
    df = pd.DataFrame(rows, columns=["distance", "azimuth", "wind"])
    df["miss"] = [round(abs(a - 57) / 3 + w, 1) for d, a, w in rows]
    df["time"] = [30 if d == 1500 else 40 for d, a, w in rows]
    df["energy"] = [100 + a for d, a, w in rows]
    df["per"] = range(1, len(df) + 1)
    df["run_id"] = [f"r{i:03d}" for i in range(len(df))]
    df["round"] = 1
    df["state"] = "done"
    got = roles(df)
    assert [got[c] for c in ("distance", "azimuth", "wind")] == ["param", "param", "hold"]
    assert [got[c] for c in ("miss", "time", "energy")] == ["output"] * 3
    assert "param" not in (got["per"], got["run_id"], got["round"], got["state"])


def test_the_column_a_merge_adds_is_compared_whatever_its_name():
    parts = [design(k) for k in range(3)]
    df = sweep.combine(parts, ["A", "B", "C"], source="version")
    c = next(x for x in sweep.describe(df) if x["name"] == "version")
    assert (c["role"], c["why"]["code"]) == ("param", "source")


def test_several_tables_are_compared_and_nothing_is_called_a_failure(tables, capsys):
    want = [by_hand(pd.read_csv(f)) for f in tables]
    code, out = run(capsys, *tables, *LIMITS, "--json")
    r = json.loads(out.out)
    m = r["not_every_scenario"]
    assert m["holding"] == sum(want) > 0 and code == 0                  # it said "0 of 900 hold"
    assert [t["holding"] for t in m["by_table"]] == want
    whole = pd.concat([pd.read_csv(f) for f in tables])
    good = whole[(whole.overshoot <= 10) & (whole.settle_time <= 4)]
    assert {x["at"]["wind"]: x["best"]["goal"] for x in m["each"]} == good.groupby("wind").fuel.min().to_dict()
    code, out = run(capsys, *tables, *LIMITS)
    assert "were not measured at every wind" in out.out and "in all" not in out.out and "worst" not in out.out


def test_without_the_scenario_no_word_of_scenarios_and_where_the_best_was(tables, capsys):
    code, out = run(capsys, *tables, *LIMITS, "--role", "wind=ignore")
    whole = pd.concat([pd.read_csv(f) for f in tables])
    good = whole[(whole.overshoot <= 10) & (whole.settle_time <= 4)]
    at = good.sort_values("fuel").wind.iloc[0]
    assert f"wind was not taken into account; the best was measured at wind {at}" in out.out
    assert "in every scenario" not in out.out and "in all" not in out.out and "worst" not in out.out
    code, out = run(capsys, *tables, *LIMITS, "--role", "wind=ignore", "--json")
    r = json.loads(out.out)
    assert [t["holding"] for t in r["by_table"]] == [by_hand(pd.read_csv(f)) for f in tables]


def test_an_unknown_role_or_column_is_an_error(tables, capsys):
    code, out = run(capsys, tables[0], "--role", "wnd=hold")
    assert code == 2 and "no column 'wnd'" in out.err and "wind" in out.err
    code, out = run(capsys, tables[0], "--role", "wind=scenaro")
    assert code == 2 and "no role 'scenaro'" in out.err


def test_a_run_with_no_result_is_one_whose_asked_output_is_empty(tables):
    df = sweep.combine([pd.read_csv(f) for f in tables], ["A", "B", "C"], source="_source")
    df.loc[3, "fuel"] = np.nan
    ro = roles(df)
    assert sweep.summary(df, ro)["failedRuns"] == 0                      # B's temperature is not a failure of A and C
    assert sweep.summary(df, ro, ["fuel", "overshoot"])["failedRuns"] == 1
    assert {x["column"]: x["tables"] for x in sweep.summary(df, ro)["onlyIn"]}["temperature"] == ["B"]


def test_every_set_in_every_scenario_is_the_ordinary_answer():
    df = pd.DataFrame([(a, w, a + w) for a in (1, 2, 3) for w in (0, 5)], columns=["gain", "wind", "miss"])
    q = {"roles": {"gain": "param", "wind": "hold", "miss": "output"}, "goal": {"column": "miss", "direction": "min"}, "conditions": []}
    p = sweep.prepare(df, q)
    assert missed(p, q, sweep.answer(p, q)["data"]["#holds"] == 1) is None


def _report(tmp_path, table, lang="en"):
    out = tmp_path / f"r_{lang}.html"
    assert cli.main(["report", "--auto", "--sweep", table, "--out", str(out), "--lang", lang]) == 0
    return out.read_text(encoding="utf-8")


def test_the_automatic_report_says_what_it_could_not_judge(tmp_path, capsys):
    df = design(0).rename(columns={"Kp": "q1", "Ki": "q2", "wind": "q3", "overshoot": "q4", "settle_time": "q5", "fuel": "q6"})[["q4", "q5", "q6"]]
    f = tmp_path / "plain.csv"
    df.to_csv(f, index=False)
    html = _report(tmp_path, str(f))
    assert "no column was recognised as a parameter" in html and "--role COLUMN=param" in html
    assert "nothing out of the ordinary" not in html and "Nothing stands out" not in html
    assert "אף עמודה לא זוהתה כפרמטר" in _report(tmp_path, str(f), "he")


def test_the_automatic_report_does_not_name_one_best_over_scenarios_no_set_ran(tables, tmp_path):
    html = _report(tmp_path, tables[0])
    assert "ran at every value of wind" in html and "worst case" not in html


def test_a_kept_table_takes_its_roles_from_the_study(tmp_path, capsys):
    os.makedirs(tmp_path / "next")
    df = pd.DataFrame([(a, w, a * 0.1 + w) for a in (20, 40, 60) for w in (0, 5)], columns=["load", "alpha", "result"])
    df.to_csv(tmp_path / "next" / "collected_T1.csv", index=False)
    (tmp_path / "s.svstudy.json").write_text(json.dumps({"version": 1, "name": "s", "shared": [{"name": "load"}],
        "search": {"params": {"load": {"min": 20, "max": 60}}},
        "tables": [{"id": "T1", "name": "T1", "paths": ["next/collected_T1.csv"], "roles": {"alpha": "scenario", "result": "output"}}]}))
    code, out = run(capsys, str(tmp_path / "next" / "collected_T1.csv"), "--goal", "result", "--json")
    r = json.loads(out.out)
    assert r["roles"] == {"load": "param", "alpha": "hold", "result": "output"} and r["roles_from"].endswith("s.svstudy.json")


def test_the_report_part_speaks_of_scenarios_only_where_there_are(tables, tmp_path):
    from app.main import app
    from app.routes.sweep import coverage
    c = TestClient(app)
    ids = [c.post("/api/sweep/open", json={"path": f}).json()["id"] for f in tables]
    r = c.post("/api/sweep/combine", json={"ids": ids, "how": "concat", "names": ["A", "B", "C"], "source": "_source", "name": "m"}).json()
    ro = {x["name"]: x["role"] for x in r["columns"]}
    q = {"roles": ro, "goal": {"column": "fuel", "direction": "min"},
         "conditions": [{"column": "overshoot", "op": "<=", "value": 10, "mode": "all"}, {"column": "settle_time", "op": "<=", "value": 4, "mode": "all"}]}
    a = c.post("/api/sweep/evaluate", json={"id": r["id"], "question": q}).json()
    assert a["missed"]["whole"] == 0 and a["missed"]["holding"] == sum(by_hand(pd.read_csv(f)) for f in tables)
    q["roles"] = {**ro, "wind": "ignore"}
    a = c.post("/api/sweep/evaluate", json={"id": r["id"], "question": q}).json()
    assert "missed" not in a and [x["column"] for x in a["leftOut"]] == ["wind"] and len(a["leftOut"][0]["at"]) == 1
    assert coverage(r["id"], q)["leftOut"] == a["leftOut"]


def test_with_two_goals_the_best_of_a_scenario_is_the_one_shown_when_it_is_asked_alone(tables):
    """A checker, 2026-12-24: the side card's star at wind 5 was the best of fuel alone (5.89), pressing 5 gave 8.05: one best, one function."""
    df = sweep.combine([pd.read_csv(f) for f in tables], ["A", "B", "C"], source="_source")
    objs = [{"column": "fuel", "direction": "min", "weight": 1}, {"column": "settle_time", "direction": "min", "weight": 1}]
    q = {"roles": roles(df), "goal": objs[0], "objectives": objs, "conditions": [{"column": "overshoot", "op": "<=", "value": 10}]}
    p = sweep.prepare(df, q)
    m = missed(p, q, sweep.answer(p, q)["data"]["#holds"] == 1, "_source")

    def alone(table, hold):
        q2 = {**q, "holdValues": hold}
        p2 = sweep.prepare(table, q2)
        d = sweep.answer(p2, q2)["data"]
        i = int(np.nanargmin(d["#rank"]))
        return float(d["#goal"][i]), float(d["#obj1"][i])
    assert len(m["each"]) == 3 and len(m["by_table"]) == 3
    for x in m["each"]:
        assert tuple(g["value"] for g in x["best"]["goals"]) == alone(df, {"wind": [x["at"]["wind"]]}), x
        assert {c: p.df[c].iloc[p.first_row[x["best"]["set"]]] for c in p.params} == x["best"]["params"]
    from svcore.sweep.conclusion import conclusion
    c = conclusion(p, sweep.answer(p, q), q)
    for r in c["by_table"]["rows"]:
        for at, cell in zip(c["by_table"]["values"], r["cells"]):
            # tables beside each other: each one's first in that wind's ranking of them all - the star's own number is in its table's cell
            q2 = {**q, "holdValues": {"wind": [at["wind"]]}}
            p2 = sweep.prepare(df, q2)
            d = sweep.answer(p2, q2)["data"]
            rank = np.where(np.asarray(d["_source"]).astype(str) == r["table"], d["#rank"], np.nan)
            assert cell["best"]["goal"] == float(d["#goal"][int(np.nanargmin(rank))])
            mine = next(e["best"] for t in m["by_table"] if t["table"] == r["table"] for e in t["each"] if e["at"] == at)          # (*Details* and the report's table)
            assert mine["set"] == cell["best"]["set"] and mine["goals"] == cell["best"]["goals"]


def test_goals_compared_names_no_one_best_where_there_is_none(tables):
    from app.main import app
    web = TestClient(app)
    t = web.post("/api/sweep/open", json={"path": tables[0]}).json()
    df = pd.read_csv(tables[0])
    q = {"roles": roles(df), "goal": {"column": "fuel", "direction": "min"}, "conditions": []}
    v = web.post("/api/sweep/variants", json={"id": t["id"], "question": q, "variants": [{"goal": q["goal"], "conditions": []}]}).json()["variants"][0]
    assert v["best"] is None and {x["at"]["wind"]: x["best"]["goal"] for x in v["each"]} == df.groupby("wind").fuel.min().to_dict()
