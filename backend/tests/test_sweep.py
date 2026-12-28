"""Sweeps area (svcore/sweep.py, app/routes/sweep.py): reading, describing and guessing roles of a
results table - parameters and scenario columns first, outputs last."""
import json
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore import next_sets, sweep  # noqa: E402
import svcore.sweep.io  # noqa: E402,F401

EXAMPLE = os.path.join(os.path.dirname(__file__), "data", "sweep_payload.csv")


def _table(n_sets_rep=1):
    rows = []
    for rep in range(n_sets_rep):
        for sc in ("a", "b", "c"):
            for p in (1.0, 2.0, 3.0):
                for k in (0.1, 0.2):
                    rows.append({"scenario": sc, "p": p, "k": k, "out": p * 10 + k + np.random.rand(), "ver": "1", "ok": int(p < 3)})
    return pd.DataFrame(rows)


def test_roles_mixed_inputs_then_outputs():
    df = _table()
    cols = {c["name"]: c for c in sweep.describe(df)}
    assert cols["scenario"]["role"] == "hold"
    assert cols["p"]["role"] == "param" and cols["k"]["role"] == "param"
    assert cols["out"]["role"] == "output"
    assert cols["ok"]["role"] == "output"           # after the first output: an output, though it has 2 values
    assert cols["ver"]["role"] == "ignore" and cols["ver"]["constant"]
    assert cols["scenario"]["scale"] == "category"


def test_example_table_guess_and_summary():
    df = sweep.read_table(EXAMPLE)
    cols = sweep.describe(df)
    roles = {c["name"]: c["role"] for c in cols}
    assert [c for c, r in roles.items() if r == "hold"] == ["scenario_terrain", "scenario_wind_mps", "scenario_mission"]
    assert [c for c, r in roles.items() if r == "param"] == ["payload_kg", "kp_roll", "cruise_mps", "controller"]
    assert roles["sim_version"] == "ignore"
    s = sweep.summary(df, roles)
    assert s["sets"] == 150 and s["combos"] == 18
    assert s["missing"] > 0 and s["complete"] + s["missing"] == 150      # the example drops a few runs
    # SF-1: a run gave no result when an output the goal or a limit reads is empty - not just any column
    assert s["failedRuns"] == int(df[s["outputs"]].isna().all(axis=1).sum())
    need = max(s["outputs"], key=lambda c: df[c].isna().sum())
    assert sweep.summary(df, roles, [need])["failedRuns"] == int(df[need].isna().sum()) > 0


def test_summary_missing_and_duplicates():
    df = _table()
    df = pd.concat([df.iloc[1:], df.iloc[[5]]])          # one run gone, one run twice
    roles = {"scenario": "hold", "p": "param", "k": "param", "out": "output", "ver": "ignore", "ok": "output"}
    s = sweep.summary(df, roles)
    assert s["sets"] == 6 and s["combos"] == 3
    assert s["missing"] == 1 and s["duplicates"] == 1


def test_big_csv_is_cached_as_parquet(tmp_path, monkeypatch):
    monkeypatch.setattr(sweep.io, "CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setattr(sweep.io, "CACHE_MIN_BYTES", 0)
    f = tmp_path / "t.csv"
    _table(5).to_csv(f, index=False)
    a = sweep.read_table(str(f))
    sweep.io.wait_cache()                                # written beside the work, after the table opened
    assert len(os.listdir(tmp_path / "cache")) == 1
    b = sweep.read_table(str(f))                         # from the copy
    assert a.shape == b.shape and list(a.columns) == list(b.columns)
    os.utime(f, (1, 1))                                  # the file changed: a new copy, not the old one
    sweep.read_table(str(f))
    sweep.io.wait_cache()
    assert len(os.listdir(tmp_path / "cache")) == 2


def test_routes_open_and_summary():
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    p = c.get("/api/sweep/example").json()["path"]
    assert p.endswith("drone_tuning.csv")
    r = c.post("/api/sweep/open", json={"path": EXAMPLE}).json()
    assert r["rows"] > 2000 and len(r["head"]) == 20 and r["summary"]["sets"] == 150
    roles = {col["name"]: col["role"] for col in r["columns"]}
    roles["controller"] = "hold"                         # the user moves a column
    s = c.post("/api/sweep/summary", json={"id": r["id"], "roles": roles}).json()
    assert s["combos"] == 36 and s["sets"] == 75
    assert c.post("/api/sweep/open", json={"path": "/no/such.csv"}).status_code == 400


# ----------------------------------------------------------------------------- the question
def _grid():
    """2 params (p: 1,2,3 ; k: 0.1,0.2) x scenario a,b,c. out = 10p - (scenario c: 5)."""
    rows = []
    for sc in ("a", "b", "c"):
        for p in (1.0, 2.0, 3.0):
            for k in (0.1, 0.2):
                rows.append({"scenario": sc, "p": p, "k": k, "out": 10 * p - (5 if sc == "c" else 0) + k, "risk": p * (2 if sc == "b" else 1)})
    return pd.DataFrame(rows)


ROLES = {"scenario": "hold", "p": "param", "k": "param", "out": "output", "risk": "output"}


def _ans(df, **q):
    q = {"roles": ROLES, **q}
    p = sweep.prepare(df, q)
    return p, sweep.answer(p, q)


def test_condition_in_every_combination_and_worst_case():
    p, a = _ans(_grid(), conditions=[{"column": "risk", "op": "<=", "value": 3}], goal={"column": "out", "direction": "max"})
    d = a["data"]
    # risk worst = 2p (scenario b): holds only for p = 1
    assert a["counts"]["holding"] == 2
    assert set(d["p"][d["#holds"] == 1]) == {1.0}
    assert np.allclose(d["#c0.worst"][d["p"] == 2.0], 4.0) and np.allclose(d["#c0.margin"][d["p"] == 2.0], -1.0)
    # goal: worst of out over scenarios = 10p - 5 + k, ranked among the holding sets only
    best = np.nanargmin(d["#rank"])
    assert d["k"][best] == 0.2 and np.isclose(d["#goal"][best], 5.2)


def test_condition_at_least_and_only_some_scenarios():
    # risk <= 2.5: p = 1 in all three, p = 2 in a and c only, p = 3 in none
    _, a = _ans(_grid(), conditions=[{"column": "risk", "op": "<=", "value": 2.5, "mode": "atLeast", "k": 2}])
    assert a["counts"]["holding"] == 4
    _, a = _ans(_grid(), conditions=[{"column": "risk", "op": "<=", "value": 2.5, "mode": "only", "where": {"scenario": ["a", "c"]}}])
    assert a["counts"]["holding"] == 4


def test_kept_values_and_new_columns():
    _, a = _ans(_grid(), holdValues={"scenario": ["a", "b"]},
                derived=[{"name": "out2", "kind": "row", "expr": "out * 2"},
                         {"name": "out_c", "kind": "set", "op": "min", "column": "out", "where": {"scenario": ["a"]}}],
                conditions=[{"column": "out_c", "op": ">=", "value": 20}])
    assert a["counts"]["combos"] == 2 and a["counts"]["rows"] == 12
    names = [m["name"] for m in a["columns"]]
    assert "out2" in names and "out_c" in names
    assert a["counts"]["holding"] == 4                      # out in a = 10p + k >= 20: p = 2, 3


def test_a_missing_run_is_judged_where_it_was_measured_and_an_empty_output_cannot_hold():
    df = _grid()
    df = df.drop(index=0)                                   # set (p=1, k=0.1) misses scenario a
    df.loc[5, "risk"] = np.nan                              # and another run gave no result
    p, a = _ans(df, conditions=[{"column": "risk", "op": "<=", "value": 100}])
    assert a["counts"]["holding"] == 5 and a["counts"]["complete"] == 5       # (C4: a ready table; a study with rounds is strict)
    # SC: the set's detail says which combinations it misses; the re-run of only what is missing writes just those
    q = {"roles": ROLES, "conditions": [{"column": "risk", "op": "<=", "value": 100}]}
    s0 = int(np.where(a["data"]["#complete"] == 0)[0][0])
    d = sweep.set_rows(p, q, s0)
    assert d["missingCombos"] == 1 and d["missingList"] == [{"scenario": "a"}]
    full = int(np.where(a["data"]["#complete"] == 1)[0][-1])
    assert sweep.set_rows(p, q, full)["missingList"] == []
    assert [r["scenario"] for r in sweep.rerun_rows(p, [s0], only_missing=True)] == ["a"]


def test_why_a_set_fails_and_rerun_list(tmp_path):
    q = {"roles": ROLES, "conditions": [{"column": "risk", "op": "<=", "value": 3}]}
    p = sweep.prepare(_grid(), q)
    a = sweep.answer(p, q)
    s3 = int(np.where(a["data"]["p"] == 3.0)[0][0])
    r = sweep.set_rows(p, q, s3)
    assert r["why"][0]["broken"] == 1 and r["why"][0]["worst"] == 6.0 and r["why"][0]["where"] == {"scenario": "b"}
    rows = sweep.rerun_rows(p, [s3])
    assert len(rows) == 3 and rows[0]["p"] == 3.0
    sweep.write_csv(str(tmp_path / "r.csv"), rows, ["p", "k", "scenario"])
    assert (tmp_path / "r.csv").read_text().splitlines()[0] == "p,k,scenario"


def test_formula_is_safe():
    df = _grid()
    from svcore.sweep.derived import row_formula
    assert np.allclose(row_formula(df, "abs(out - 20) + col('p')"), np.abs(df.out - 20) + df.p)
    for bad in ("__import__('os')", "out.__class__", "[1][0]", "scenario * 2"):
        with pytest.raises(sweep.DerivedError):
            row_formula(df, bad)


def test_route_evaluate_with_runs():
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    r = c.post("/api/sweep/open", json={"path": EXAMPLE}).json()
    roles = {col["name"]: col["role"] for col in r["columns"]}
    q = {"roles": roles, "goal": {"column": "range_m"}, "conditions": [{"column": "max_roll_deg", "op": "<=", "value": 25}]}
    e = c.post("/api/sweep/evaluate", json={"id": r["id"], "question": q, "runs": True}).json()
    assert e["counts"]["sets"] == 150 and e["counts"]["holding"] > 0
    assert e["runs"]["n"] == e["runs"]["total"] > 2000
    assert {m["name"] for m in e["sets"]} >= {"#holds", "#goal", "#rank", "payload_kg", "range_m"}
    bad = c.post("/api/sweep/evaluate", json={"id": r["id"], "question": {**q, "goal": {"column": "nope"}}})
    assert bad.status_code == 400


# ----------------------------------------------------------------------------- beyond holding
def test_recording_column_and_folder_of_files(tmp_path):
    df = pd.DataFrame({"rec": [f"/data/run_{i}.csv" for i in range(60)], "p": [1, 2, 3] * 20, "out": np.arange(60) * 1.37})
    assert {c["name"]: c["role"] for c in sweep.describe(df)}["rec"] == "recording"
    for i in range(3):
        _grid().iloc[i * 6:(i + 1) * 6].to_csv(tmp_path / f"stats_{i}.csv", index=False)
    d = sweep.read_any(str(tmp_path))
    assert len(d) == 18 and set(d["_file"]) == {"stats_0.csv", "stats_1.csv", "stats_2.csv"}


def test_recordings_found_from_the_row(tmp_path):
    """M3: no recording column - a run's file found in a folder by a name made from its row, or by its number."""
    from svcore.sweep.recordings import RecordingsError, find_recordings
    for n in ("flight_3.bin", "flight_4.bin", "run_007.csv", "notes_7.txt"):
        (tmp_path / n).write_text("x")
    rows = pd.DataFrame({"run": [3.0, 4.0, 5.0], "wind": ["a", "b", "c"]})
    per, missing = find_recordings(rows, "run", str(tmp_path), "flight_{run_id}.bin")
    assert [os.path.basename(x) if x else None for x in per] == ["flight_3.bin", "flight_4.bin", None]
    assert missing == ["flight_5.bin"]
    per, _ = find_recordings(rows, "run", str(tmp_path), "FLIGHT_{run_id}")       # no extension, any case
    assert per[0] and per[0].endswith("flight_3.bin")
    per, _ = find_recordings(pd.DataFrame({"run": [7]}), "run", str(tmp_path), "", exts=(".csv", ".bin"))
    assert per[0] and per[0].endswith("run_007.csv")                                # ends with the run's number
    with pytest.raises(RecordingsError, match="Run id"):
        find_recordings(rows, None, str(tmp_path), "f_{run_id}")
    with pytest.raises(RecordingsError, match="no column nope"):
        find_recordings(rows, "run", str(tmp_path), "f_{nope}")
    with pytest.raises(RecordingsError, match="does not exist"):
        find_recordings(rows, "run", str(tmp_path / "missing"), "")
    # the route: a set's runs get their recordings only when asked
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app, base_url="http://127.0.0.1")
    g = _grid().assign(run=range(18))
    g.to_csv(tmp_path / "table.csv", index=False)
    for i in range(18):
        (tmp_path / f"sim_{i}_{g['scenario'][i]}.csv").write_text("t,x\n0,1\n")
    r = c.post("/api/sweep/open", json={"path": str(tmp_path / "table.csv")}).json()
    q = {"roles": {**ROLES, "run": "id"}}
    d = c.post("/api/sweep/set", json={"id": r["id"], "question": q, "set": 0,
                                       "recordings": {"folder": str(tmp_path), "pattern": "sim_{run_id}_{scenario}.csv"}}).json()
    assert len(d["recordingPerRun"]) == len(d["runs"]) == 3 and all(d["recordingPerRun"]) and d["notFound"] == []
    bad = c.post("/api/sweep/set", json={"id": r["id"], "question": q, "set": 0, "recordings": {"folder": str(tmp_path), "pattern": "x_{zz}"}})
    assert bad.status_code == 400 and "zz" in bad.json()["detail"]


def test_pareto_score_and_map():
    q = {"roles": ROLES, "objectives": [{"column": "out", "direction": "max"}, {"column": "risk", "direction": "min"}]}
    p = sweep.prepare(_grid(), q)
    a = sweep.answer(p, q)
    d = a["data"]
    # out grows with p, risk grows with p: every p is a trade-off; k=0.2 beats k=0.1 on out, ties on risk
    assert set(d["k"][d["#pareto"] == 1]) == {0.2}
    assert np.nanmax(d["#score"]) <= 1 and np.nanmin(d["#score"]) >= 0
    m = sweep.pair_map(p, "p", "k", d["out"], d["#holds"])
    assert len(m["xs"]) == 3 and len(m["ys"]) == 2 and m["share"][0][0] == 1.0


def test_suggestions():
    q = {"roles": ROLES, "conditions": [{"column": "risk", "op": "<=", "value": 2.5}], "goal": {"column": "out"}}
    p = sweep.prepare(_grid(), q)
    d = sweep.answer(p, q)["data"]
    s = next_sets.suggest(p, d["#holds"], d["#goal"], True, d["#partial"], ["edge", "best", "gaps"], budget=7)
    got = s["suggestions"]
    assert 0 < len(got) <= 7
    keys = [tuple(x["params"].values()) for x in got]
    assert len(keys) == len(set(keys))                               # no repeats, nothing already run
    edge = [x for x in got if x["kind"] == "edge"]
    assert edge and all(x["params"]["p"] in (1.5, 2.5) for x in edge if x["param"] == "p")


def test_a_run_left_out():
    rows = [{"scenario": sc, "p": float(p_), "k": k, "out": 10 * p_ + k, "risk": 1.0}
            for sc in ("a", "b") for p_ in range(1, 7) for k in (1.0, 2.0, 3.0, 4.0)]
    df = pd.DataFrame(rows)
    p = sweep.prepare(df, {"roles": ROLES, "exclude": [17]})
    assert len(p.df) == len(df) - 1


def test_cli_sweep_exit_codes(tmp_path, capsys):
    from signalviewer.cli import main
    q = tmp_path / "q.json"
    q.write_text('{"conditions": [{"column": "max_roll_deg", "op": "<=", "value": 25}]}')
    assert main(["sweep", EXAMPLE, "--question", str(q)]) == 0
    assert "combinations meet the limits" in capsys.readouterr().out
    assert main(["sweep", EXAMPLE, "--question", str(q), "--min-holding", "1000"]) == 1
    assert main(["sweep", str(tmp_path / "nope.csv")]) == 2


def test_routes_reload_changed_and_templates(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    import app.routes.sweeps_templates as rs
    monkeypatch.setattr(rs, "TEMPLATES", str(tmp_path / "tpl"))
    c = TestClient(app)
    f = tmp_path / "t.csv"
    _grid().to_csv(f, index=False)
    r = c.post("/api/sweep/open", json={"path": str(f)}).json()
    assert c.get(f"/api/sweep/changed?id={r['id']}").json()["changed"] is False
    pd.concat([_grid(), _grid().assign(p=4.0)]).to_csv(f, index=False)
    os.utime(f, (os.stat(f).st_atime, os.stat(f).st_mtime + 5))
    assert c.get(f"/api/sweep/changed?id={r['id']}").json()["changed"] is True
    again = c.post("/api/sweep/reload", json={"path": r["id"]}).json()
    assert again["id"] == r["id"] and again["rows"] == 36
    assert c.get(f"/api/sweep/changed?id={r['id']}").json()["changed"] is False
    t = c.post("/api/sweep/templates/save", json={"name": "risk check", "template": {"columns": [{"name": "p", "role": "param"}]}}).json()
    assert [x["name"] for x in t["templates"]] == ["risk check"]
    assert c.post("/api/sweep/templates/delete", json={"name": "risk check"}).json()["templates"] == []


def test_merge_a_finer_second_sweep():
    a = sweep.read_table(EXAMPLE)
    b = sweep.read_table(EXAMPLE.replace("sweep_payload.csv", "sweep_payload_refine.csv"))
    roles = {c["name"]: c["role"] for c in sweep.describe(a)}
    keys = [c for c, r in roles.items() if r in ("param", "hold")]
    m, added, replaced = sweep.merge(a, b, keys, "new", "first.csv", "refine.csv")
    assert replaced > 0 and len(m) == len(a) + added
    assert set(m["_source"]) == {"first.csv", "refine.csv"}
    assert not m.duplicated(subset=keys).any()                          # each run once: the newer one
    both, _, _ = sweep.merge(a, b, keys, "both")
    assert len(both) == len(a) + len(b)
    p = sweep.prepare(m, {"roles": roles})
    assert p.n_sets > 150                                               # the finer grid added sets


def test_routes_merge_and_export_rows(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    r = c.post("/api/sweep/open", json={"path": EXAMPLE}).json()
    roles = {col["name"]: col["role"] for col in r["columns"]}
    keys = [k for k, v in roles.items() if v in ("param", "hold")]
    m = c.post("/api/sweep/merge", json={"id": r["id"], "path": EXAMPLE.replace("sweep_payload.csv", "sweep_payload_refine.csv"), "keys": keys}).json()
    assert m["replaced"] > 0 and m["rows"] > r["rows"] and len(m["sources"]) == 2
    out = tmp_path / "shown.csv"
    e = c.post("/api/sweep/export-rows", json={"id": r["id"], "question": {"roles": roles}, "sets": [0, 1], "path": str(out)}).json()
    lines = out.read_text().splitlines()
    assert e["rows"] == len(lines) - 1 > 0 and lines[0].startswith("scenario_terrain,")
    xl = tmp_path / "shown.xlsx"                       # TB5: the Export dialog's tables as Excel
    x = c.post("/api/sweep/export-rows", json={"id": r["id"], "question": {"roles": roles}, "sets": [0, 1], "path": str(xl)}).json()
    import pandas as pd
    assert x["rows"] == e["rows"] and len(pd.read_excel(xl)) == e["rows"]


@pytest.mark.parametrize("fmt", ["html", "docx", "pdf", "csv"])
def test_report_formats(tmp_path, fmt):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    r = c.post("/api/sweep/open", json={"path": EXAMPLE}).json()
    roles = {col["name"]: col["role"] for col in r["columns"]}
    q = {"roles": roles, "goal": {"column": "range_m"}, "conditions": [{"column": "max_roll_deg", "op": "<=", "value": 25}]}
    body = {"id": r["id"], "question": q, "format": fmt, "path": str(tmp_path / "rep"), "title": "Payload sweep",
            "sections": [{"title": "Question", "items": ["max_roll_deg <= 25 in every combination"]},
                         {"title": "Process", "items": ["Kept 12 sets (payload 0.5 - 1.0)"]}],
            "summary": [["Parameter sets", 150], ["Hold", 43]], "labels": {"#goal": "range_m · worst", "#best": "Best"},
            "columns": ["#rank", "payload_kg", "kp_roll", "#goal"], "axes": ["payload_kg", "kp_roll", "range_m", "#goal"],
            "shown": list(range(40)), "mapX": "payload_kg", "mapY": "kp_roll"}
    out = c.post("/api/sweep/report", json=body)
    if out.status_code == 400 and "install" in out.text.lower():
        pytest.skip("reports extra not installed")
    out = out.json()
    assert out["path"].endswith("." + fmt) and out["size"] > 500
    if fmt == "html":
        html = open(out["path"], encoding="utf-8").read()
        assert "Payload sweep" in html and "<canvas" in html and "Kept 12 sets" in html and "data:image/png" in html
    if fmt == "csv":
        lines = open(out["path"], encoding="utf-8-sig").read().splitlines()
        assert len(lines) == 151 and lines[0].startswith("payload_kg")


def test_or_variants_rows_raw_and_plot_only(tmp_path):
    q = {"roles": ROLES, "conditions": [{"column": "risk", "op": "<=", "value": 1}, {"column": "out", "op": ">=", "value": 25}]}
    p = sweep.prepare(_grid(), q)
    assert sweep.answer(p, q)["counts"]["holding"] == 0                       # no set meets both
    assert sweep.answer(p, {**q, "combine": "or"})["counts"]["holding"] == 2  # p=3 meets out in every scenario
    q2 = {**q, "conditions": [{"column": "risk", "op": "<=", "value": 2}, {"column": "out", "op": ">=", "value": 25}], "combine": "or"}
    assert sweep.answer(sweep.prepare(_grid(), q2), q2)["counts"]["holding"] == 4   # p=1 by risk, p=3 by out
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    r = c.post("/api/sweep/open", json={"path": EXAMPLE}).json()
    roles = {col["name"]: col["role"] for col in r["columns"]}
    v = c.post("/api/sweep/variants", json={"id": r["id"], "question": {"roles": roles}, "variants": [
        {"goal": {"column": "range_m"}, "conditions": [{"column": "max_roll_deg", "op": "<=", "value": 25}]},
        {"goal": {"column": "range_m"}, "conditions": [{"column": "max_roll_deg", "op": "<=", "value": 22}]}]}).json()["variants"]
    assert v[0]["holding"] > v[1]["holding"] and v[0]["best"]["value"] >= v[1]["best"]["value"]
    rows = c.get(f"/api/sweep/rows?id={r['id']}&offset=10&limit=5&sort=range_m&desc=true").json()
    assert rows["total"] == r["rows"] and len(rows["rows"]) == 5
    raw = c.post("/api/sweep/raw", json={"id": r["id"], "question": {}}).json()
    assert raw["n"] == r["rows"] and {x["name"] for x in raw["columns"]} >= {"range_m", "#row"}
    out = c.post("/api/sweep/report", json={"id": r["id"], "question": {"roles": roles}, "format": "plot", "raw": True,
                                            "path": str(tmp_path / "raw"), "axes": ["payload_kg", "range_m"]}).json()
    html = open(out["path"], encoding="utf-8").read()
    assert "<canvas" in html and 'id="tb"' in html                             # HIP-1: the lines kept, under the plot (it had no table)


def test_the_example_shows_scenarios_parameters_and_outputs():
    ex = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "sweeps", "drone_tuning.csv")
    df = sweep.read_table(ex)
    roles = {c["name"]: c["role"] for c in sweep.describe(df)}
    assert [c for c, r in roles.items() if r == "hold"] == ["scenario_wind_mps", "scenario_payload_kg", "scenario_gusts"]
    assert [c for c, r in roles.items() if r == "param"] == ["kp_roll", "ki_roll", "filter_hz"]
    assert roles["run_id"] == "id" and roles["sim_version"] == "ignore" and roles["crashed"] == "output"
    q = {"roles": roles, "goal": {"column": "energy_wh", "direction": "min"},
         "conditions": [{"column": "roll_error_deg", "op": "<=", "value": 5}, {"column": "overshoot_pct", "op": "<=", "value": 15},
                        {"column": "crashed", "op": "==", "value": 0}]}
    a = sweep.answer(sweep.prepare(df, q), q)
    assert a["counts"]["sets"] == 45 and a["counts"]["combos"] == 18 and 5 <= a["counts"]["holding"] <= 20


def test_autosave_of_the_open_studies():
    """S02: the Sweeps area keeps its open studies apart from Recordings' autosave; a damaged file
    is set aside the same way (F29), not overwritten."""
    from fastapi.testclient import TestClient
    from app.common import AUTOSAVE, SWEEP_AUTOSAVE
    from app.main import app
    c = TestClient(app)
    if os.path.exists(SWEEP_AUTOSAVE):
        os.remove(SWEEP_AUTOSAVE)
    assert c.get("/api/sweep/autosave").json() == {"state": None}
    doc = {"version": 1, "active": 0, "studies": [{"kind": "signalviewer-sweep", "version": 1, "path": "/x/runs.csv"}]}
    assert c.post("/api/sweep/autosave", json=doc).json() == {"ok": True}
    assert c.get("/api/sweep/autosave").json()["state"] == doc
    assert SWEEP_AUTOSAVE != AUTOSAVE
    with open(SWEEP_AUTOSAVE, "w") as f:
        f.write('{"studies": [')                                  # half-written
    r = c.get("/api/sweep/autosave").json()
    assert r["state"] is None and r["damaged"].endswith("sweep_autosave.damaged.json") and os.path.isfile(r["damaged"])
    os.remove(r["damaged"])


def test_export_the_sets_shown(tmp_path):
    """S04: the table of sets as shown - its rows in its order, its columns, holds as 1 / 0 - and
    the runs of those sets."""
    import csv as _csv
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    p = c.get("/api/sweep/example").json()["path"]
    o = c.post("/api/sweep/open", json={"path": p}).json()
    roles = {x["name"]: x["role"] for x in o["columns"]}
    q = {"roles": roles, "combine": "and", "holdValues": {}, "goal": {"column": "energy_wh", "direction": "min"},
         "conditions": [{"column": "roll_error_deg", "op": "<=", "value": 5, "mode": "all"}], "derived": [],
         "outputAgg": {}, "objectives": [], "exclude": []}
    a = c.post("/api/sweep/evaluate", json={"id": o["id"], "question": q, "runs": False}).json()
    assert a["counts"]["holding"] > 0
    out = tmp_path / "sets.csv"
    r = c.post("/api/sweep/export-sets", json={"id": o["id"], "question": q, "sets": [3, 0, 7],
               "columns": ["#rank", "#holds", "kp_roll", "ki_roll", "filter_hz", "#goal", "no_such"],
               "labels": {"#goal": "energy (worst)"}, "path": str(out)}).json()
    assert r["rows"] == 3
    rows = list(_csv.reader(open(out, encoding="utf-8-sig")))
    assert rows[0] == ["#rank", "#holds", "kp_roll", "ki_roll", "filter_hz", "energy (worst)"]     # unknown left out
    assert len(rows) == 4 and all(x[1] in ("0", "1") for x in rows[1:])
    bad = c.post("/api/sweep/export-sets", json={"id": o["id"], "question": q, "sets": [10 ** 6], "columns": ["#holds"], "path": str(out)})
    assert bad.status_code == 400 and "export again" in bad.json()["detail"]
    runs = tmp_path / "runs.csv"
    r = c.post("/api/sweep/export-rows", json={"id": o["id"], "question": q, "sets": [3, 0, 7], "path": str(runs)}).json()
    assert r["rows"] == 3 * a["counts"]["combos"]
    # the report's table follows the table on screen (S04): its sets, in its order
    rep = tmp_path / "answer.csv"
    c.post("/api/sweep/report", json={"id": o["id"], "question": q, "format": "csv", "path": str(rep), "rows": [7, 3]})
    body = list(_csv.reader(open(rep, encoding="utf-8-sig")))
    assert len(body) == 3
    html = tmp_path / "r.html"
    c.post("/api/sweep/report", json={"id": o["id"], "question": q, "format": "html", "path": str(html), "rows": [7, 3],
                                       "columns": ["#rank", "kp_roll"], "include": {"plot": False, "map": False}})
    assert '"rows": [7, 3]' in open(html, encoding="utf-8").read()


def test_optimize_min_max_and_weights():
    """Optimize: one goal ranks the sets that hold by its worst case over the combinations (the
    smallest when maximizing, the largest when minimizing); two or more rank them by the weighted
    score, so moving a weight changes the order."""
    rows = []
    for sc in ("a", "b"):
        for p_ in (1, 2, 3, 4):
            rows.append({"sc": sc, "p": p_, "up": p_ * 10 + (0 if sc == "a" else -3), "down": (5 - p_) * 10 + (0 if sc == "a" else 2)})
    df = pd.DataFrame(rows)
    roles = {"sc": "hold", "p": "param", "up": "output", "down": "output"}
    base = {"roles": roles, "combine": "and", "holdValues": {}, "conditions": [], "derived": [], "outputAgg": {}, "exclude": []}

    def ranked(q):
        pr = sweep.prepare(df, {**base, **q})
        d = sweep.answer(pr, {**base, **q})["data"]
        return [int(d["p"][i]) for i in np.argsort(d["#rank"])], d
    order, d = ranked({"goal": {"column": "up", "direction": "max"}, "objectives": []})
    assert order == [4, 3, 2, 1]
    assert list(d["#goal"][np.argsort(d["p"])]) == [7, 17, 27, 37]           # worst case of a maximum: the smaller
    order, d = ranked({"goal": {"column": "up", "direction": "min"}, "objectives": []})
    assert order == [1, 2, 3, 4] and list(d["#goal"][np.argsort(d["p"])]) == [10, 20, 30, 40]
    # two objectives pulling apart: the weights decide
    up = {"column": "up", "direction": "max"}
    dn = {"column": "down", "direction": "max"}
    order, d = ranked({"goal": up, "objectives": [{**up, "weight": 5}, {**dn, "weight": 1}]})
    assert order[0] == 4 and "#score" in d and "#pareto" in d
    # the second objective's worst case, for a Pareto plot (S19): the smaller "down" of the two scenarios
    assert list(d["#obj1"][np.argsort(d["p"])]) == [40, 30, 20, 10]
    order, _ = ranked({"goal": up, "objectives": [{**up, "weight": 1}, {**dn, "weight": 5}]})
    assert order[0] == 1


def test_maps_a_slice_at_the_best_and_several_in_the_report(tmp_path):
    """S05: a map over every value of the other parameters, or a slice through the best set; the best
    per cell is the smallest when minimizing (the report's map once showed the largest); every map
    on screen in the report."""
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    o = c.post("/api/sweep/open", json={"path": c.get("/api/sweep/example").json()["path"]}).json()
    roles = {x["name"]: x["role"] for x in o["columns"]}
    q = {"roles": roles, "combine": "and", "holdValues": {}, "goal": {"column": "energy_wh", "direction": "min"},
         "conditions": [{"column": "roll_error_deg", "op": "<=", "value": 5, "mode": "all"}], "derived": [],
         "outputAgg": {}, "objectives": [], "exclude": []}
    every = c.post("/api/sweep/map", json={"id": o["id"], "question": q, "x": "kp_roll", "y": "ki_roll"}).json()
    sl = c.post("/api/sweep/map", json={"id": o["id"], "question": q, "x": "kp_roll", "y": "ki_roll", "rest": "best"}).json()
    assert every["fixed"] is None and list(sl["fixed"]) == ["filter_hz"]
    assert sum(map(sum, sl["count"])) < sum(map(sum, every["count"])) and max(max(r) for r in sl["count"]) == 1
    a = c.post("/api/sweep/evaluate", json={"id": o["id"], "question": q, "runs": False}).json()
    assert a["counts"]["holding"] > 0
    best = [v for r in every["best"] for v in r if v is not None]
    worst = [v for r in sl["best"] for v in r if v is not None]
    assert min(best) <= min(worst)                                   # the best over all is at least as good
    # the cell of the best set: the slice and the full map agree there (the best of all is in it)
    assert min(best) == min(worst)
    html = tmp_path / "maps.html"
    r = c.post("/api/sweep/report", json={"id": o["id"], "question": q, "format": "html", "path": str(html),
               "labels": {"#mapTitle": "Map", "#mapAt": "at", "#effectsTitle": "Which parameter matters"},
               "include": {"plot": False, "effects": True},       # an older page still asks for it: not drawn any more
               "maps": [{"x": "kp_roll", "y": "ki_roll", "rest": "all"}, {"x": "kp_roll", "y": "filter_hz", "rest": "best"}]})
    assert r.status_code == 200
    text = open(html, encoding="utf-8").read()
    assert "Map: kp_roll × ki_roll</h2>" in text and "Map: kp_roll × filter_hz (at ki_roll = " in text
    assert "Which parameter matters" not in text


def test_robust_to_a_parameter_and_next_runs_on_chosen_parameters():
    """S06: robust to p within a tolerance - a set holds robustly when the sets within it hold too;
    only those are ranked, by the goal's worst case within the tolerance. Next runs move only the
    parameters to explore; 'robust' proposes the ends of the tolerance of the best sets."""
    rows = []
    for sc in ("a", "b"):
        for p_ in (1, 2, 3, 4, 5):
            for k in (10, 20, 30):
                out = 10 - abs(p_ - 4) * 3 + k / 10 + (0 if sc == "a" else -0.5)      # best at p = 4
                rows.append({"sc": sc, "p": p_, "k": k, "out": out})
    df = pd.DataFrame(rows)
    q = {"roles": {"sc": "hold", "p": "param", "k": "param", "out": "output"}, "combine": "and", "holdValues": {},
         "goal": {"column": "out", "direction": "max"}, "objectives": [], "derived": [], "outputAgg": {}, "exclude": [],
         "conditions": [{"column": "out", "op": ">=", "value": 5, "mode": "all"}]}
    pr = sweep.prepare(df, q)
    plain = sweep.answer(pr, q)["data"]
    best_plain = int(np.nanargmin(plain["#rank"]))
    assert (int(plain["p"][best_plain]), int(plain["k"][best_plain])) == (4, 30)
    rq = {**q, "robust": {"p": {"mode": "steps", "value": 1}}}
    d = sweep.answer(sweep.prepare(df, rq), rq)["data"]
    s = best_plain
    # p = 4 ± 1 step: p 3 and 5 at k 30 - the worst of them is the robust goal, both hold
    assert d["#robustSeen"][s] == 2 and d["#robustHolds"][s] == 1
    assert d["#robustGoal"][s] == min(plain["#goal"][i] for i in range(len(plain["p"])) if plain["k"][i] == 30 and plain["p"][i] in (3, 4, 5))
    edge = next(i for i in range(len(d["p"])) if d["p"][i] == 5 and d["k"][i] == 10)
    assert d["#robustSeen"][edge] == 1                                   # at the end of the grid: one side only
    assert np.isfinite(d["#rank"]).sum() == int((d["#robustHolds"] == 1).sum())
    # next runs: only k moves
    pr2 = sweep.prepare(df, rq)
    a = sweep.answer(pr2, rq)
    dd = a["data"]
    out = next_sets.suggest(pr2, dd["#holds"], dd["#goal"], True, dd["#partial"], ["edge", "best", "disagree", "gaps", "robust"], 50,
                        focus=["k"], rank=dd["#rank"], robust=rq["robust"])
    for sg in out["suggestions"]:
        base = sg["from"]
        assert sg["params"]["p"] == sweep.evaluate._py(dd["p"][base]) or sg["kind"] == "gaps"
    assert all(x["param"] == "k" for x in out["suggestions"] if "param" in x)
    # 'robust' asks for the ends of a tolerance in %: p = 4 ± 10% is 3.6 and 4.4, not on the grid
    rq3 = {**q, "robust": {"p": {"mode": "pct", "value": 10}}}
    pr3 = sweep.prepare(df, rq3)
    d3 = sweep.answer(pr3, rq3)["data"]
    assert d3["#robustSeen"][best_plain] == 0                           # nothing measured within 10 %
    rb = next_sets.suggest(pr3, d3["#holds"], d3["#goal"], True, d3["#partial"], ["robust"], 10, rank=d3["#rank"], robust=rq3["robust"])
    assert {round(x["params"]["p"], 6) for x in rb["suggestions"] if x["from"] == best_plain} == {3.6, 4.4}


def test_templates_export_and_import(tmp_path):
    """S07: a template to a file and back - under its name, or with (2) when the name is taken; a
    file that is not a template is refused."""
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    tpl = {"columns": [{"name": "kp", "role": "param", "scale": "linear"}], "question": {"goals": []}, "view": {}}
    names = lambda r: [x["name"] for x in r["templates"]]
    assert "share me" in names(c.post("/api/sweep/templates/save", json={"name": "share me", "template": tpl}).json())
    out = tmp_path / "share.json"
    assert c.post("/api/sweep/templates/export", json={"name": "share me", "path": str(out)}).json()["path"] == str(out)
    saved = json.loads(out.read_text())
    assert saved["kind"] == "signalviewer-sweep-template" and saved["saved"]
    r = c.post("/api/sweep/templates/import", json={"path": str(out)}).json()
    assert r["name"] == "share me (2)" and "share me (2)" in names(r)
    bad = tmp_path / "bad.json"
    bad.write_text('{"hello": 1}')
    assert c.post("/api/sweep/templates/import", json={"path": str(bad)}).status_code == 400
    for n in ("share me", "share me (2)"):
        c.post("/api/sweep/templates/delete", json={"name": n})


def test_report_provenance_and_iterations(tmp_path):
    """S08: the report says where the answer comes from (each table: size, time, SHA-256; the app's
    version) and, with two iterations or more, how the study converged."""
    import hashlib
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    ex = c.get("/api/sweep/example").json()
    o = c.post("/api/sweep/open", json={"path": ex["path"]}).json()
    roles = {x["name"]: x["role"] for x in o["columns"]}
    q = {"roles": roles, "combine": "and", "holdValues": {}, "goal": {"column": "energy_wh", "direction": "min"},
         "conditions": [], "derived": [], "outputAgg": {}, "objectives": [], "exclude": []}
    html = tmp_path / "p.html"
    r = c.post("/api/sweep/report", json={"id": o["id"], "question": q, "format": "html", "path": str(html),
               "labels": {"#provenance": "Where it comes from", "#itTitle": "Iterations"}, "include": {"plot": False, "map": False},
               "iterations": [{"label": "1", "sets": 40, "holding": 3, "best": 50.2}, {"label": "2", "sets": 45, "holding": 6, "best": 47.9}]})
    assert r.status_code == 200, r.text
    text = open(html, encoding="utf-8").read()
    sha = hashlib.sha256(open(ex["path"], "rb").read()).hexdigest()
    assert "Where it comes from" in text and sha in text and "Signal Viewer " in text
    assert "<h2>Iterations</h2>" in text


def test_report_points_and_style(tmp_path):
    """S11 / S12 / S18: the point plots on screen go into the report with their axes' titles; the
    plots' style (colour map, grid, numbers) is the page's; Which parameter matters has titles."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app import sweep_report
    c = TestClient(app)
    o = c.post("/api/sweep/open", json={"path": c.get("/api/sweep/example").json()["path"]}).json()
    roles = {x["name"]: x["role"] for x in o["columns"]}
    q = {"roles": roles, "combine": "and", "holdValues": {}, "goal": {"column": "energy_wh", "direction": "min"},
         "conditions": [{"column": "roll_error_deg", "op": "<=", "value": 5, "mode": "all"}], "derived": [], "outputAgg": {},
         "objectives": [], "exclude": []}
    html = tmp_path / "pts.html"
    r = c.post("/api/sweep/report", json={"id": o["id"], "question": q, "format": "html", "path": str(html),
               "labels": {"#pointsTitle": "Points", "#goal": "energy (worst)"}, "include": {"plot": False, "map": False},
               "scatters": [{"x": "kp_roll", "y": "#goal"}, {"x": "nope", "y": "#goal"}],
               "style": {"cmap": "plasma", "grid": True, "minor": True, "numbers": False, "size": 6}})
    assert r.status_code == 200, r.text
    text = open(html, encoding="utf-8").read()
    assert text.count("<h2>Points: ") == 1 and "Points: energy (worst) / kp_roll" in text    # an unknown column: no figure
    st = sweep_report.style_of({"style": {"cmap": "greys"}})
    assert st["cmap"] == "gray" and st["grid"] is True and st["numbers"] is True


def test_the_plot_alone_of_some_sets(tmp_path):
    """S14: the interactive plot alone of only the sets given (the table's: those that hold...)."""
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    o = c.post("/api/sweep/open", json={"path": c.get("/api/sweep/example").json()["path"]}).json()
    roles = {x["name"]: x["role"] for x in o["columns"]}
    q = {"roles": roles, "combine": "and", "holdValues": {}, "goal": None, "conditions": [], "derived": [], "outputAgg": {},
         "objectives": [], "exclude": []}
    out = tmp_path / "some.html"
    r = c.post("/api/sweep/report", json={"id": o["id"], "question": q, "format": "plot", "path": str(out),
               "axes": ["kp_roll", "ki_roll"], "only": [0, 5, 7, 10 ** 6]})
    assert r.status_code == 200, r.text
    assert '"n": 3' in open(out, encoding="utf-8").read()


def test_next_runs_numbers_add_up():
    """S16: what each kind found and took adds up to what is suggested; the budget is shared in turns
    (a small one: one each for the first kinds); fewer suggested than asked when fewer were found."""
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    o = c.post("/api/sweep/open", json={"path": c.get("/api/sweep/example").json()["path"]}).json()
    roles = {x["name"]: x["role"] for x in o["columns"]}
    q = {"roles": roles, "combine": "and", "holdValues": {}, "goal": {"column": "energy_wh", "direction": "min"},
         "conditions": [{"column": "roll_error_deg", "op": "<=", "value": 5, "mode": "all"}], "derived": [], "outputAgg": {},
         "objectives": [], "exclude": []}
    kinds = ["edge", "best", "disagree", "missing"]
    big = c.post("/api/sweep/suggest", json={"id": o["id"], "question": q, "kinds": kinds, "budget": 2000}).json()
    assert sum(big["taken"].values()) == len(big["suggestions"]) == sum(big["available"].values())  # all found, all taken
    assert big["budget"] == 2000
    small = c.post("/api/sweep/suggest", json={"id": o["id"], "question": q, "kinds": kinds, "budget": 3}).json()
    found = [k for k in kinds if big["available"][k] > 0]
    assert len(small["suggestions"]) == 3 and all(small["taken"][k] <= 1 for k in kinds)
    assert [k for k in found if small["taken"][k]] == found[:3]                  # one each, in the order asked


def test_next_runs_written_as_json_matlab_python(tmp_path):
    """S17: the run list in the format its name says - JSON, a MATLAB struct array, a Python list -
    and the sets alone, without the combinations."""
    import ast
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    o = c.post("/api/sweep/open", json={"path": c.get("/api/sweep/example").json()["path"]}).json()
    roles = {x["name"]: x["role"] for x in o["columns"]}
    q = {"roles": roles, "combine": "and", "holdValues": {}, "goal": None, "conditions": [], "derived": [], "outputAgg": {},
         "objectives": [], "exclude": []}
    sets = [{"kp_roll": 0.125, "ki_roll": 0.01, "filter_hz": 20}, {"kp_roll": 0.3, "ki_roll": 0.015, "filter_hz": 40}]
    w = lambda name, combos=True: c.post("/api/sweep/suggest/export", json={"id": o["id"], "question": q, "params": sets,
                                                                          "path": str(tmp_path / name), "combos": combos}).json()
    assert w("runs.json")["rows"] == 2 * 18
    js = json.loads((tmp_path / "runs.json").read_text())
    assert js[0]["kp_roll"] == 0.125 and "scenario_gusts" in js[0]
    assert w("sets.py", combos=False)["rows"] == 2
    tree = ast.parse((tmp_path / "sets.py").read_text())
    runs = ast.literal_eval(tree.body[0].value)
    assert runs == sets                                                  # the sets alone, plain values
    w("runs.m")
    m = (tmp_path / "runs.m").read_text()
    assert m.startswith("% 36 runs") and "'kp_roll', {0.125, 0.125," in m and "'scenario_gusts', {'" in m


def test_a_save_in_progress_is_not_listed_as_a_template(tmp_path, monkeypatch):
    """A template being saved is written to a hidden ".<name>.<pid>.tmp.json" first (svcore/atomic.py); a listing at
    that moment showed the template twice (the e2e templates test failed 2 runs in 10)."""
    from fastapi.testclient import TestClient
    from app.main import app
    import app.routes.sweeps_templates as rs
    monkeypatch.setattr(rs, "TEMPLATES", str(tmp_path / "tpl"))
    os.makedirs(tmp_path / "tpl")
    tpl = {"kind": "signalviewer-sweep-template", "name": "drone tpl", "columns": []}
    (tmp_path / "tpl" / "drone tpl.json").write_text(json.dumps(tpl))
    (tmp_path / "tpl" / ".drone tpl.123-456.tmp.json").write_text(json.dumps(tpl))
    names = [x["name"] for x in TestClient(app).get("/api/sweep/templates").json()["templates"]]
    assert names == ["drone tpl"]


def test_the_same_question_is_not_worked_out_again(monkeypatch):
    """Owner (2026-11-13): Parameter sets <-> All runs got stuck on big tables - the second ask of the same
    question reuses the answer (only the runs are added); a changed question is worked out."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.routes import sweep as route
    c = TestClient(app)
    r = c.post("/api/sweep/open", json={"path": EXAMPLE}).json()
    roles = {col["name"]: col["role"] for col in r["columns"]}
    q = {"roles": roles, "goal": {"column": "range_m"}, "conditions": [{"column": "max_roll_deg", "op": "<=", "value": 25}]}
    calls = []
    real = route.sweep.answer
    monkeypatch.setattr(route.sweep, "answer", lambda p, qq: calls.append(1) or real(p, qq))
    a = c.post("/api/sweep/evaluate", json={"id": r["id"], "question": q}).json()
    b = c.post("/api/sweep/evaluate", json={"id": r["id"], "question": q, "runs": True}).json()
    assert len(calls) == 1 and a["sets"] == b["sets"] and "runs" in b
    c.post("/api/sweep/evaluate", json={"id": r["id"], "question": {**q, "conditions": []}})
    assert len(calls) == 2


def test_the_runs_sample_keeps_every_set():
    df = pd.DataFrame({"p": np.repeat(np.arange(300), 400), "s": np.tile(np.arange(400), 300)})
    df["out"] = df.p + df.s * 0.01
    prep = sweep.prepare(df, {"roles": {"p": "param", "s": "hold", "out": "output"}})
    r = sweep.run_rows(prep, np.ones(300, bool), max_rows=1000)
    assert r["sampled"] and len(r["index"]) == 1000 and len(np.unique(r["set"])) == 300


def test_cli_sweep_asks_a_saved_study_as_the_app_does(tmp_path, capsys):
    """AUTO-3: a column removed in the cleaning step is ignored (the app's wireQuestion), not a parameter."""
    import json
    from signalviewer.cli import main
    ex = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "sweeps")
    doc = json.load(open(os.path.join(ex, "drone_tuning.svsweep"), encoding="utf-8"))

    def counts(d):
        f = tmp_path / "s.svsweep"
        f.write_text(json.dumps(d), encoding="utf-8")
        capsys.readouterr()
        main(["sweep", os.path.join(ex, "drone_tuning.csv"), "--question", str(f), "--json"])
        return json.loads(capsys.readouterr().out)["counts"]

    removed = json.loads(json.dumps(doc))
    removed["question"]["removed"] = ["filter_hz"]
    ignored = json.loads(json.dumps(doc))
    ignored["columns"] = [{**c, "role": "ignore"} if c["name"] == "filter_hz" else c for c in ignored["columns"]]
    a, b = counts(removed), counts(ignored)
    assert a == b and a["sets"] == 15 and counts(doc)["sets"] == 45


def test_a_table_opens_as_a_job_with_its_phases(tmp_path):
    """Owner, 2026-12-06 ("an 800 MB file took long - the app must not get stuck"): Sweeps opens a table as a background
    job - the same answer as the plain call, a missing file an error that says so, a cancel stops it."""
    import time
    from fastapi.testclient import TestClient
    from app.main import app
    from app.routes.sweep import open_table
    client = TestClient(app, base_url="http://127.0.0.1")

    def wait(j):
        for _ in range(400):
            j = client.get(f"/api/jobs/{j['id']}").json()
            if j["state"] != "running":
                return j
            time.sleep(0.02)
        return j

    j = wait(client.post("/api/jobs", json={"kind": "sweepOpen", "body": {"path": EXAMPLE}}).json())
    assert j["state"] == "done" and j["result"]["rows"] == len(sweep.read_table(EXAMPLE))
    assert [c["name"] for c in j["result"]["columns"]] == [c["name"] for c in client.post("/api/sweep/open", json={"path": EXAMPLE}).json()["columns"]]
    j = wait(client.post("/api/jobs", json={"kind": "sweepOpen", "body": {"path": str(tmp_path / "none.csv")}}).json())
    assert j["state"] == "error" and "not found" in j["error"]
    phases = []

    def stop(f, phase):
        phases.append(phase)
        if phase == "columns":
            raise KeyboardInterrupt                       # what a cancel raises between the phases
    with pytest.raises(KeyboardInterrupt):
        open_table(EXAMPLE, progress=stop)
    assert phases == ["read", "columns"]


def test_a_big_table_is_described_the_same_on_several_cores(monkeypatch):
    from svcore.sweep import columns as C
    df = sweep.read_table(EXAMPLE)
    one = C.describe(df)
    monkeypatch.setattr(C, "PARALLEL_CELLS", 1)
    assert C.describe(df) == one


def test_a_text_column_after_the_outputs_is_not_an_output():
    df = pd.DataFrame({"kp": [1, 1, 2, 2, 3, 3], "wind": [0, 5] * 3, "err": [3.1, 8.7, 3.4, 9.1, 2.2, 7.5],
                       "energy": [1.8, 1.2, 2.4, 1.9, 3.3, 2.7], "note": ["cold", "hot"] * 3, "passed": ["no", "yes"] * 3})
    roles = {c["name"]: c["role"] for c in sweep.describe(df)}
    assert roles["err"] == "output" and roles["energy"] == "output" and roles["note"] == "hold"
    assert roles["passed"] == "ignore"                     # (yes and no after the results: what came out, not a condition it must hold in)


def test_folder_kind_tells_runs_from_recordings(tmp_path):
    """EV0a: *I have results* > a folder - a statistics file per run, recordings, or both (asked)."""
    runs = tmp_path / "runs"
    runs.mkdir()
    for i in range(3):
        (runs / f"statistics_{i + 1}.csv").write_bytes(f"Kp,overshoot\n{i},{i * 2.5}\n".encode())
    assert sweep.folder_kind(str(runs))["kind"] == "runs"
    recs = tmp_path / "recs"
    recs.mkdir()
    for i in range(2):
        (recs / f"flight_{i}.csv").write_bytes(("t,alt\n" + "".join(f"{k * 0.1},{k}\n" for k in range(200))).encode())
    k = sweep.folder_kind(str(recs))
    assert (k["kind"], k["tables"], k["recordings"]) == ("recordings", 2, 2)
    (recs / "a.bin").write_bytes(b"\0")
    assert sweep.folder_kind(str(recs))["kind"] == "recordings"
    (runs / "flight.ulg").write_bytes(b"\0")
    assert sweep.folder_kind(str(runs))["kind"] == "ask"
    # WP-D3: whole sweep tables (many rows, a row per run, no time) are runs - not recordings to sum up
    tables = tmp_path / "tables"
    tables.mkdir()
    for i in range(2):
        (tables / f"drone_{i}.csv").write_bytes(("Kp,wind,overshoot\n" + "".join(f"{k // 6},{k % 6},{k * 0.5}\n" for k in range(120))).encode())
    (tables / "numbered.csv").write_bytes(("run_id,Kp,overshoot\n" + "".join(f"{k + 1},{k},{k * 0.5}\n" for k in range(120))).encode())
    k = sweep.folder_kind(str(tables))
    assert (k["kind"], k["tables"], k["recordings"], k["each"]) == ("runs", 3, 0, "table")
    assert [os.path.basename(f) for f in k["files"]] == ["drone_0.csv", "drone_1.csv", "numbered.csv"]
    (tables / "flight.csv").write_bytes(("Time,alt\n" + "".join(f"{k * 0.1},{k}\n" for k in range(200))).encode())
    assert sweep.folder_kind(str(tables))["kind"] == "ask"                 # a time series beside them: asked
    examples = os.path.join(os.path.dirname(__file__), "..", "..", "examples")
    for name in ("sweeps", "drones"):                                     # the shipped sweeps' folders
        assert sweep.folder_kind(os.path.join(examples, name))["kind"] == "runs", name
    assert sweep.folder_kind(os.path.join(examples, "engine_dyno"))["kind"] == "recordings"        # Time first: recordings
    empty = tmp_path / "empty"
    empty.mkdir()
    assert sweep.folder_kind(str(empty))["kind"] == "none"
    from fastapi.testclient import TestClient
    from app.main import app
    r = TestClient(app).get("/api/sweep/folder-kind", params={"path": str(tmp_path / "recs")})
    assert r.status_code == 200 and r.json()["kind"] == "recordings"
    assert TestClient(app).get("/api/sweep/folder-kind", params={"path": str(tmp_path / "nope")}).status_code == 404
    assert TestClient(app).get("/api/sweep/folder-kind", params={"path": str(runs / "statistics_1.csv")}).json()["kind"] == "file"


def test_a_folder_of_tables_is_the_tables_and_a_file_per_run_is_one(tmp_path):
    """People test 10: *Use this folder* put three designs' tables into one with no way to tell them apart."""
    def made(name, files):
        d = tmp_path / name
        d.mkdir()
        for n, text in files.items():
            (d / n).write_bytes(text.encode())
        return sweep.folder_kind(str(d))
    design = "Kp,wind,fuel\n" + "".join(f"{k},{w},{k + w}\n" for k in range(1, 9) for w in (0, 5))
    assert made("designs", {f"design_{x}.csv": design for x in "ABC"})["each"] == "table"
    assert made("runs", {f"r_{i}.csv": f"Kp,wind,fuel\n{i},0,3\n" for i in range(5)})["each"] == "run"
    winds = {f"r_{i}.csv": "Kp,payload,fuel\n" + "".join(f"{i},{p},{p * i}\n" for p in range(0, 60, 10)) for i in range(4)}
    assert made("a run per file, a row per payload", winds)["each"] == "run"           # its Kp is one value in each file
    in_order = "Kp,wind,fuel\n" + "".join(f"{k / 10},{k % 3},{k}\n" for k in range(60))
    assert made("in the order of Kp", {f"d_{x}.csv": in_order for x in "AB"})["each"] == "table"
    assert made("one", {"a.csv": design})["each"] == "run"


def test_roles_from_a_header_line_alone():
    """EV0c: *Paste a header line* - the owner's statistics file: gains, the wind, the results, the run's id."""
    from svcore.sweep.columns import guess_from_names
    names = "Kp,Ki,Kd,wind,overshoot,settling_time,motor_sat,energy,phase_margin,run_id".split(",")
    assert guess_from_names(names) == {"Kp": "param", "Ki": "param", "Kd": "param", "wind": "hold", "overshoot": "output",
                                       "settling_time": "output", "motor_sat": "output", "energy": "output",
                                       "phase_margin": "output", "run_id": "ignore"}
    assert set(guess_from_names(["a", "b"]).values()) == {"output"}      # nothing tells inputs apart: the user marks them
    from fastapi.testclient import TestClient
    from app.main import app
    r = TestClient(app).post("/api/sweeps/setup/from-header", json={"names": [" Kp", "wind", "y", "Kp", ""]}).json()
    assert r == {"roles": {"Kp": "param", "wind": "hold", "y": "output"}}
