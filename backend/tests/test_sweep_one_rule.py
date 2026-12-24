"""People test, round 3 (C4): "holds" is decided in ONE place (svcore/whole.judged_on, through svcore/sweep/evaluate.answer and
svcore/sweeps_common.rank). Every way out of the server is walked, on the three tables Rina had - each combination measured at
one wind - and on a study with rounds where runs are missing: there a combination that lacks a scenario is missing, not holding."""
import csv
import json
import os

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from svcore import sweep

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "rina")
web = TestClient(app)
NAMES = ["design_A.csv", "design_B.csv", "design_C.csv"]
LIMIT = [{"column": "overshoot", "op": "<=", "value": 12, "mode": "all"}]


def post(url, **body):
    r = web.post(f"/api/{url}", json=body)
    assert r.status_code == 200, (url, r.text)
    return r.json()


def values(col):
    import base64
    return np.frombuffer(base64.b64decode(col["data"]), dtype=np.float32)


@pytest.fixture(scope="module")
def rina():
    ids = [post("sweep/open", path=os.path.join(HERE, n))["id"] for n in NAMES]
    t = post("sweep/combine", ids=ids, names=NAMES, how="concat", source="_source")
    q = {"roles": {"Kp": "param", "Ki": "param", "wind": "hold", "overshoot": "output", "settle_time": "output", "fuel": "output", "temperature": "output", "_source": "param"},
         "goal": {"column": "fuel", "direction": "min"}, "conditions": LIMIT}
    df = pd.concat([pd.read_csv(os.path.join(HERE, n)).assign(_source=n) for n in NAMES], ignore_index=True)
    return t["id"], q, df


def test_every_place_says_the_same_of_rinas_tables(rina, tmp_path, capsys):
    from signalviewer.cli import main
    tid, q, df = rina
    ok = df.overshoot <= 12
    per = {n: int((ok & (df._source == n)).sum()) for n in NAMES}
    N = int(ok.sum())
    assert (N, *per.values()) == (228, 112, 63, 53)
    said = {}
    # the answer, its columns, the runs drawn
    a = post("sweep/evaluate", id=tid, question=q, runs=True)
    cols = {c["name"]: c for c in a["sets"]}
    said["evaluate"], said["the limit's count"] = a["counts"]["holding"], a["conditions"][0]["met"]
    said["holds column"], said["rank column"] = int((values(cols["#holds"]) == 1).sum()), int(np.isfinite(values(cols["#rank"])).sum())
    said["runs drawn"] = int((values(next(c for c in a["runs"]["columns"] if c["name"] == "#holds")) == 1).sum())
    said["missed"], said["missed, by scenario"] = a["missed"]["holding"], sum(x["holding"] for x in a["missed"]["each"])
    assert {x["table"]: x["holding"] for x in a["missed"]["by_table"]} == per
    assert a["counts"]["star"] is None and a["counts"]["where"] and set(values(cols["#at:wind"])) == {0, 5, 10} and values(cols["#runs"]).sum() == 720
    # the conclusion, the strip
    c = post("sweep/conclusion", id=tid, question=q)
    assert c["state"] == "by_scenario" and c["best"] is None
    said["conclusion"] = sum(x["holding"] for x in c["by_table"]["rows"])
    said["conclusion, cells"] = sum(y["holding"] for x in c["by_table"]["rows"] for y in x["cells"])
    s = post("sweep/strip", id=tid, question=q)
    assert {x["table"]: x["holding"] for x in s["chips"]} == per and not any(x["star"] for x in s["chips"])
    # what is taken elsewhere: every one of them is a run that holds, with its wind
    b = post("sweep/best", id=tid, question=q, which="holding")
    said["best: all that hold"] = b["sets"]
    top = post("sweep/best", id=tid, question=q, which="top", n=10)
    head = [x["name"] for x in top["columns"]]
    want = df[ok].sort_values("fuel", kind="stable").head(10)
    assert "wind" in head and [r[head.index("fuel")] for r in top["rows"]] == want.fuel.tolist() and [r[head.index("wind")] for r in top["rows"]] == want.wind.tolist()
    each = post("sweep/best", id=tid, question=q, which="top", n=10, each=True)["rows"]
    assert pd.Series([r[head.index("wind")] for r in each]).value_counts().to_dict() == {0: 10, 5: 10, 10: 10}
    out = tmp_path / "best10.xlsx"
    assert post("sweep/best/export", id=tid, question=q, which="holding", path=str(out))["path"] == str(out)
    book = pd.read_excel(out)
    one = post("sweep/best", id=tid, question=q, set=dict(zip(head, top["rows"][4])))
    assert one["rows"] == [top["rows"][4]]
    said["best, the file"] = int((book.overshoot <= 12).sum())
    assert len(book) == N and book.wind.notna().all()
    rank = values(cols["#rank"])
    ticked = [int(i) for i in np.argsort(np.where(np.isfinite(rank), rank, np.inf), kind="stable")]
    for f in ("sets.csv", "sets.xlsx"):
        post("sweep/export-sets", id=tid, question=q, sets=ticked, columns=["#rank", "#holds", "Kp", "Ki", "#goal"], path=str(tmp_path / f))
        got = pd.read_csv(tmp_path / f) if f.endswith("csv") else pd.read_excel(tmp_path / f)
        said[f"ticked, {f}"] = int((got["#holds"] == 1).sum())
        assert got["#rank"].notna().sum() == N and got["wind"].notna().all() and got["#goal"].head(10).tolist() == want.fuel.tolist()
    # every one that holds can be chosen, by the wind it was measured at; one opened says the same
    for i in ticked[:3] + ticked[N:N + 2]:
        d = post("sweep/set", id=tid, question=q, set=i)
        assert (not d["why"]) == bool(values(cols["#holds"])[i]) and d["measured"]["at"] == [{"wind": values(cols["#at:wind"])[i]}]
        block = post("sweep/choose", id=tid, question=q, set=d["params"], why="")
        now = post("sweep/conclusion", id=tid, question={**q, "chosen": block})["chosen"]["now"]
        assert now["holds"] == bool(values(cols["#holds"])[i]) and block["measured_at"] == now["measured"]["at"] and now["measured"]["said"]["text"].startswith("Measured at wind = ")
        assert now["limits"][0]["value"] == pytest.approx(d["runs"][0][d["columns"].index("overshoot")])
    # goals side by side, decide in full
    said["goals compared"] = post("sweep/variants", id=tid, question=q, variants=[{"goal": q["goal"], "conditions": LIMIT}])["variants"][0]["holding"]
    w = post("sweep/across", id=tid, question=q, across={"whole": True})
    said["decide in full"] = w["perValue"][0]["holding"]
    page = post("sweep/across", id=tid, question=q, across={"whole": True}, format="page")["html"]
    assert "every limit in every scenario" not in page and "where it was measured" in page
    # the report's part
    from app.reportparts import expand_all
    from app.store import Store
    md = expand_all(Store(), "⟦0⟧", [{"kind": "part", "part": "sweep", "arg": "", "opts": [], "runs": [], "sweep": {"table": {"id": tid, "question": q, "title": "t", "sections": [], "summary": [], "labels": {},
                                     "columns": ["#rank", "Kp", "#goal", "#holds"], "axes": ["Kp", "fuel"]}}}], "en")[0]
    assert "228 of 720 combinations meet the limit where they were measured" in md
    # the command line, as three tables and as a study made of them
    assert main(["sweep", *[os.path.join(HERE, n) for n in NAMES], "--goal", "fuel:min", "--condition", "overshoot <= 12", "--role", "wind=hold", "--export", str(tmp_path / "cli.csv"), "--json"]) == 0
    r = json.loads(capsys.readouterr().out)
    said["cli sweep"], said["cli sweep, conclusion"] = r["counts"]["holding"], sum(x["holding"] for x in r["conclusion"]["by_table"]["rows"])
    said["cli sweep, the file"] = int((pd.read_csv(tmp_path / "cli.csv")["#holds"] == 1).sum())
    assert [x["holding"] for x in r["by_table"]] == list(per.values()) and [x["goal"] for x in r["best"]] == want.fuel.head(len(r["best"])).tolist()
    df.to_csv(tmp_path / "all.csv", index=False)
    doc = {"version": 1, "name": "s", "shared": [{"name": x} for x in ("Kp", "Ki", "_source")],
           "tables": [{"id": "T", "paths": ["all.csv"], "roles": {"Kp": "shared", "Ki": "shared", "_source": "shared", "wind": "scenario", "overshoot": "output", "settle_time": "output", "fuel": "output", "temperature": "output"},
                       "objective": {"expr": "fuel", "sense": "min"}, "constraints": ["overshoot <= 12"]}]}
    (tmp_path / "s.svstudy.json").write_text(json.dumps(doc), encoding="utf-8")
    assert main(["study-rank", str(tmp_path / "s.svstudy.json"), "--csv", str(tmp_path / "rank.csv"), "--json"]) == 0
    r = json.loads(capsys.readouterr().out)
    said["study-rank"], said["study-rank, conclusion"] = r["counts"]["feasible"], sum(x["holding"] for x in r["conclusion"]["by_table"]["rows"])
    said["study-rank, the file"] = int(pd.read_csv(tmp_path / "rank.csv")["feasible"].sum())
    assert r["rows"][0]["score"] == want.fuel.iloc[0]
    from svcore.sweep import groups
    g = {k: v for k, v in groups.auto_masks({n: values(c) for n, c in cols.items() if n.startswith("#") and "at" not in n}, 720).items()}
    said["group: holds"] = int(g["holds"].sum())
    assert not g["error"].any() and g["fails"].sum() == 720 - N
    assert set(said.values()) == {N}, said


def test_a_study_that_misses_runs_stays_strict_everywhere(tmp_path, capsys):
    """Twelve combinations x wind 0, 5; two of them have no result at wind 5: they are missing - no place may say they hold."""
    from signalviewer.cli import main
    rows = [dict(x=x, y=y, wind=w, miss=x + y + w / 10) for x in range(4) for y in range(3) for w in (0, 5)]
    df = pd.DataFrame(rows)
    lost = ((df.x == 0) & (df.y == 0) | (df.x == 1) & (df.y == 1)) & (df.wind == 5)
    df["state"], df["round"], df["run_id"] = np.where(lost, "failed", "done"), 1, [f"r{i}" for i in range(len(df))]
    df.loc[lost, "miss"] = np.nan
    (tmp_path / "next").mkdir()
    kept = tmp_path / "next" / "collected_T1.csv"
    df.to_csv(kept, index=False)
    doc = {"version": 1, "name": "s", "shared": [{"name": "x"}, {"name": "y"}],
           "tables": [{"id": "T1", "paths": ["next/collected_T1.csv"], "roles": {"x": "shared", "y": "shared", "wind": "scenario", "miss": "output"},
                       "objective": {"expr": "miss", "sense": "min"}, "constraints": ["miss <= 3.6"]}], "gone_on_without": [1],
           "history": [{"round": 1, "proposals": [{"table": "T1", "run_id": r.run_id, "state": r.state, "values": {"x": r.x, "y": r.y, "wind": r.wind}} for r in df.itertuples()]}]}
    path = tmp_path / "s.svstudy.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    worst = df.groupby(["x", "y"]).miss.agg(lambda v: v.max() if v.notna().all() else np.nan)
    N, best = int((worst <= 3.6).sum()), worst.idxmin()
    tid = post("sweep/open", path=str(kept))["id"]
    q = {"roles": {"x": "param", "y": "param", "wind": "hold", "miss": "output", "state": "ignore", "round": "id", "run_id": "id"}, "goal": {"column": "miss", "direction": "min"},
         "conditions": [{"column": "miss", "op": "<=", "value": 3.6, "mode": "all"}], "study": {"path": str(path), "table": "T1"}}
    a = post("sweep/evaluate", id=tid, question=q)
    cols = {c["name"]: c for c in a["sets"]}
    said = {"evaluate": a["counts"]["holding"], "met": a["conditions"][0]["met"], "ranked": int(np.isfinite(values(cols["#rank"])).sum())}
    assert not a["counts"]["where"] and "#at:wind" not in cols and "missed" not in a and a["counts"]["missing"] + a["counts"]["failed"] == 2
    c = post("sweep/conclusion", id=tid, question=q)
    assert c["by_table"] is None and tuple(c["best"]["values"].values()) == best and a["counts"]["star"] == c["best"]["set"]
    said["best: all that hold"] = post("sweep/best", id=tid, question=q, which="holding")["sets"]
    said["chip"] = post("sweep/strip", id=tid, question=q)["one"]["holding"]
    post("sweep/export-sets", id=tid, question=q, sets=list(range(12)), columns=["#holds", "x", "y"], path=str(tmp_path / "x.csv"))
    with open(tmp_path / "x.csv", encoding="utf-8-sig") as f:
        said["ticked, the file"] = sum(int(r["#holds"]) for r in csv.DictReader(f))
    said["decide in full"] = post("sweep/across", id=tid, question=q, across={"whole": True})["perValue"][0]["holding"]
    said["goals compared"] = post("sweep/variants", id=tid, question=q, variants=[{"goal": q["goal"], "conditions": q["conditions"]}])["variants"][0]["holding"]
    r = web.post("/api/sweep/choose", json={"id": tid, "question": q, "set": {"x": 0, "y": 0}})
    assert r.status_code == 400 and "It has a result in 1 of 2 scenarios" in r.text
    main(["study-rank", str(path), "--json"])
    said["study-rank"] = json.loads(capsys.readouterr().out)["counts"]["feasible"]
    main(["sweep", str(kept), "--goal", "miss:min", "--condition", "miss <= 3.6", "--json"])
    said["cli sweep"] = json.loads(capsys.readouterr().out)["counts"]["holding"]
    assert set(said.values()) == {N}, said


def test_a_few_that_missed_a_scenario_do_not_take_the_star():
    """A ready table, 2 of 12 measured at one wind only: they hold where they were measured, and are ranked after the others -
    the star is the best of those measured in every wind."""
    df = pd.DataFrame([dict(x=x, y=y, wind=w, miss=x + y + w / 10) for x in range(4) for y in range(3) for w in (0, 5) if not (x == 0 and y < 2 and w == 5)])
    q = {"roles": {"x": "param", "y": "param", "wind": "hold", "miss": "output"}, "goal": {"column": "miss", "direction": "min"}, "conditions": [{"column": "miss", "op": "<=", "value": 9}]}
    p = sweep.prepare(df, q)
    a = sweep.answer(p, q)
    d = a["data"]
    assert a["counts"]["holding"] == 12 and d["#rank"].max() == 12
    first = int(np.nanargmin(d["#rank"]))
    assert (d["x"][first], d["y"][first]) == (1, 0) and a["counts"]["star"] == first and set(d["#rank"][(d["x"] == 0) & (d["y"] < 2)]) == {11, 12}
    assert d["#at:wind"][(d["x"] == 0) & (d["y"] == 0)][0] == "0" and d["#at:wind"][first] == "0, 5"


def test_the_same_values_in_two_tables_are_told_apart_when_chosen(rina):
    tid, q, df = rina
    two = df.groupby(["Kp", "Ki"])._source.nunique()
    kp, ki = two[two > 1].index[0]
    for name in df[(df.Kp == kp) & (df.Ki == ki)]._source:
        want = df[(df.Kp == kp) & (df.Ki == ki) & (df._source == name)].iloc[0]
        block = post("sweep/choose", id=tid, question=q, set={"Kp": kp, "Ki": ki, "_source": name}, why="")
        assert block["table"] == name and "_source" not in block["set"] and block["measured_at"] == [{"wind": want.wind}]
        now = post("sweep/conclusion", id=tid, question={**q, "chosen": block})["chosen"]["now"]
        assert now["table"] == name and now["goal"] == want.fuel
