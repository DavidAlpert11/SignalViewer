"""[[runs]], [[runs why]], [[runs OP SIGNAL rule]], [[sweep why COLUMN]] and [[health]] through the report's
expansion (app/reportparts.py expand_all): what they write, their highlights for [[summary]], what they refuse."""
import numpy as np
import pandas as pd
import pytest

from app.reportparts import expand_all
from app.reportparts_base import Part
from app.reportparts_health import sentence
from app.store import Store


@pytest.fixture()
def bench(tmp_path):
    """Six runs: bench_2 and bench_5 have a low supply and a high temperature; the name carries the gain."""
    st, rids = Store(), []
    t = np.arange(0, 20, 0.02)
    rng = np.random.default_rng(5)
    for k in range(6):
        low = k in (1, 4)
        df = pd.DataFrame({"time": t, "Supply [V]": (22.0 if low else 28.0) + 0.1 * k + rng.normal(0, 0.02, len(t)),
                           "Temp [C]": 40 + (30 if low else 6) * (1 - np.exp(-t / 6)) + rng.normal(0, 0.05, len(t)),
                           "Flow": 5 + 0.3 * np.sin(t + k) + rng.normal(0, 0.02, len(t))})
        p = tmp_path / ("b%d_kp_%d.csv" % (k + 1, 3 if low else 1))
        df.to_csv(p, index=False)
        rids.append(st.open_file(str(p)).id)
    return st, rids


def _part(st, rids, part, arg="", opts=(), lang="en", **more):
    items = [{"kind": "part", "part": part, "arg": arg, "opts": list(opts), "runs": rids, **more}, {"kind": "part", "part": "summary", "opts": [], "runs": rids}]
    text, _extra = expand_all(st, "⟦0⟧\n\nSUMMARY\n\n⟦1⟧", items, lang)
    body, summary = text.split("SUMMARY")
    return body, summary, items


def test_runs_side_by_side_the_signals_that_differ_most_and_a_plot_of_each(bench):
    st, rids = bench
    body, _s, items = _part(st, rids, "runs")
    assert "6 runs, 3 numeric signals" in body
    head = [ln for ln in body.split("\n") if ln.startswith("| Run")][0]
    assert "Temp [C] · mean" in head and "Supply [V] · mean" in head and "Recording length" in head
    assert sum(1 for it in items if it.get("kind") == "plots") >= 2
    assert "[[runs max" in body                                     # how to ask why


def test_runs_why_finds_the_result_and_what_sets_the_runs_apart(bench):
    st, rids = bench
    body, summary, items = _part(st, rids, "runs", "why", ["pattern b{n}_kp_{kp}"])
    assert "splits the runs most clearly" in body and "2 of the 6 runs" in body
    assert "b2_kp_3.csv, b5_kp_3.csv" in body
    rows = [ln for ln in body.split("\n") if "all above" in ln or "all below" in ln or "other values" in ln]
    assert rows and any("kp (file name)" in r for r in rows)        # the name's parameter is one of the numbers
    assert any(("Supply [V]" in r) or ("Temp [C]" in r) for r in rows)
    assert "by luck" in body                                        # the odds of a chance separation are said
    assert "is different in 2 of 6 runs" in summary
    plots = [it for it in items if it.get("kind") == "plots"]
    assert plots and len(plots[0]["plots"][0]["signals"]) == 6      # every run's line, two colours
    assert len({s["color"] for s in plots[0]["plots"][0]["signals"]}) == 2


def test_runs_with_a_result_and_a_rule(bench):
    st, rids = bench
    body, summary, _ = _part(st, rids, "runs", "max Temp > 60")
    assert "where max Temp [C] > 60" in body and "● different" in body
    assert "Supply [V]" in body and "all below" in body
    assert "Temp [C] ·" not in body.split("How")[1].split("by luck")[0]   # the result's own signal explains nothing
    assert "only they have Supply [V]" in summary
    none, _s, _ = _part(st, rids, "runs", "max Temp > 500")
    assert "names all or none" in none
    he, _s, _ = _part(st, rids, "runs", "max Temp > 60", lang="he")
    assert "כולן מתחת" in he and "במקרה" in he


def test_a_result_that_changes_smoothly_says_what_it_follows(tmp_path):
    st, rids = Store(), []
    t = np.arange(0, 10, 0.05)
    for k in range(7):
        p = tmp_path / ("s%d.csv" % k)
        pd.DataFrame({"time": t, "Load": 10.0 + 2 * k + 0 * t, "Err": 0.5 * k + 0.2 + 0.01 * np.sin(t), "Other": np.sin(t * (1 + (k * 7) % 5))}).to_csv(p, index=False)
        rids.append(st.open_file(str(p)).id)
    body, summary, _ = _part(st, rids, "runs", "mean Err")
    assert "no clear group" in body and "Rank correlation" in body and "| Load · " in body
    assert "goes with Load" in summary


def test_runs_refuses_what_it_cannot_read_and_needs_enough_runs(bench):
    st, rids = bench
    for arg, word in (("biggest Temp", "The result is one of"), ("max Nothing", "Nothing"), ("> 3", "[[runs max Speed]]")):
        _b, _s, items = _part(st, rids, "runs", arg)
        assert items[0]["kind"] == "error" and word in items[0]["error"], arg
    one, _s, _ = _part(st, rids[:1], "runs")
    assert "open two recordings or more" in one
    few, _s, _ = _part(st, rids[:3], "runs", "why")
    assert "five runs at least" in few


def test_sweep_why_asks_the_same_of_a_tables_columns(monkeypatch):
    import app.reportparts_sweep as sw
    rng = np.random.default_rng(2)
    n = 60
    gain = rng.uniform(0.5, 3, n)
    df = pd.DataFrame({"gain": gain, "mass": rng.uniform(1, 2, n), "mode": np.where(gain > 2.2, "fast", "slow"),
                       "overshoot": np.where(gain > 2.2, 30.0, 4.0) + rng.normal(0, 0.5, n)})
    monkeypatch.setattr(sw, "_table_df", lambda tid: df)
    st = Store()
    body, summary, items = _part(st, [], "sweep", "why overshoot", sweep={"table": {"id": "t1"}})
    assert items[0]["kind"] == "done" and "overshoot falls into two groups" in body
    assert "| gain |" in body and "| mode | fast | slow | other values |" in body and "rows" in body
    assert "overshoot is different in" in summary
    _b, _s, bad = _part(st, [], "sweep", "why nope", sweep={"table": {"id": "t1"}})
    assert bad[0]["kind"] == "error" and "no column" in bad[0]["error"]
    _b, _s, bare = _part(st, [], "sweep", "why", sweep={"table": {"id": "t1"}})
    assert bare[0]["kind"] == "error"


def test_health_is_the_checks_panels_findings_in_its_words(tmp_path):
    f = {"code": "vibration", "level": "warning", "vals": {"max": 49.3, "axis": "VibeZ", "warn": 30.0, "err": 60.0}, "t": None, "spans": [[138.4, 142.4], [150, 151]]}
    assert sentence(f, "en") == "Vibration above 30 m/s² – highest 49.3 (VibeZ)"
    assert sentence({"code": "battCrit", "level": "error", "vals": {"limit": 14.0, "secs": 10, "min": 13.2}}, "en") \
        == "Battery below its critical limit (14 V) for 10 s or longer: lowest 13.2 V"       # 14.0 as the page writes it
    assert "VibeZ" in sentence(f, "he") and sentence(f, "he") != sentence(f, "en")
    t = np.arange(0, 30, 0.01)
    y = np.sin(t)
    y[1200:1210] = np.nan
    p = tmp_path / "rec.csv"
    pd.DataFrame({"time": t, "A": y, "B": np.cos(t)}).to_csv(p, index=False)
    st = Store()
    rid = st.open_file(str(p)).id
    body, summary, items = _part(st, [rid], "health")
    assert items[0]["kind"] == "done" and "**rec.csv** - " in body
    from app.reportparts_health import checked, findings
    found = checked(st, rid)
    assert ("1 finding" in body) == (found["found"] == 1) and found["warnings"] + found["errors"] == sum(1 for ln in body.split("\n") if ln.startswith("| ⚠") or ln.startswith("| ✖"))
    if found["warnings"]:
        assert "⚠" in summary
    with pytest.raises(KeyError):
        findings(st, "gone")
    empty = Part(st, [], {}, "he")
    from app.reportparts_health import health
    health(empty, [], "", {})
    assert "אין קובץ פתוח" in empty.md[0]
