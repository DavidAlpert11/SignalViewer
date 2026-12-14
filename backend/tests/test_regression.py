"""TM5 (spec ★): a report against an earlier one - its results file - says what newly fails, what was fixed, what still
fails and what moved, on the first page and in its own section; the results file carries the change for CI."""
import json
import os

import numpy as np
import pandas as pd

from signalviewer.cli import main
from svcore import verdicts as vd


def _run(tmp_path, name, peak, limit):
    t = np.arange(0, 10, 0.1)
    pd.DataFrame({"time": t, "Temp": peak * np.sin(t / 3) ** 2, "Press": np.ones(len(t))}).to_csv(tmp_path / name, index=False)
    (tmp_path / "checks.json").write_text(json.dumps({"checks": [
        {"name": "Temp below limit", "signal": "Temp", "hi": limit},
        {"name": "Pressure below 2", "signal": "Press", "hi": 2}]}))


def test_new_failures_fixed_and_moved_against_the_baseline(tmp_path):
    _run(tmp_path, "rig_a.csv", 40, 50)
    assert main(["report", "--auto", str(tmp_path / "rig_a.csv"), "--out", str(tmp_path / "a.md")]) == 0
    _run(tmp_path, "rig_b.csv", 60, 50)                      # the next build runs hotter: the limit is crossed
    assert main(["report", "--auto", str(tmp_path / "rig_b.csv"), "--out", str(tmp_path / "b.md"),
                 "--against", str(tmp_path / "a.results.json")]) == 0
    md = (tmp_path / "b.md").read_text(encoding="utf-8")
    top = md.split("## Results")[0]
    assert "**Against the baseline** `" in top and "✖ 1 newly failing" in top             # page 1 says what changed
    sec = md.split("## Change against the baseline")[1]
    assert "| ✖ new | Temp below limit" in sec
    res = json.loads((tmp_path / "b.results.json").read_text(encoding="utf-8"))
    base = json.loads((tmp_path / "a.results.json").read_text(encoding="utf-8"))
    assert res["against"]["baseline"] == base["configuration"]["hash"] and res["against"]["counts"]["new_fail"] == 1
    assert res["reproduce"].endswith("--against a.results.json --out b.md")
    assert res["reproduce"] in (tmp_path / "b.md").read_text(encoding="utf-8")         # the same command in the report


def test_the_comparison_itself():
    a = [vd.row("T", vd.FAIL, run="a", basis="requirement", limit=50, margin=-3), vd.row("P", vd.PASS, run="a", basis="requirement", limit=2, margin=1),
         vd.row("old", vd.PASS, run="a", basis="requirement", limit=1, margin=0.5)]
    b = [vd.row("T", vd.PASS, run="b", basis="requirement", limit=50, margin=4), vd.row("P", vd.PASS, run="b", basis="requirement", limit=2, margin=0.2),
         vd.row("new", vd.PASS, run="b", basis="requirement")]
    g = vd.regression(b, vd.results_doc(a, {"hash": "abcd1234", "inputs": [{"name": "a.csv"}]}))
    assert g["counts"] == {"new_fail": 0, "fixed": 1, "still_fail": 0, "changed": 1, "new": 1, "gone": 1}
    assert g["baseline"]["hash"] == "abcd1234"


def test_a_missing_baseline_is_said_in_place(tmp_path):
    _run(tmp_path, "rig.csv", 40, 50)
    doc = tmp_path / "d.md"
    doc.write_text("# T\n\n[[regression nowhere.results.json]]\n", encoding="utf-8")
    assert main(["report", "--doc", str(doc), str(tmp_path / "rig.csv"), "--out", str(tmp_path / "r.md")]) == 0
    assert "The baseline nowhere.results.json cannot be read" in (tmp_path / "r.md").read_text(encoding="utf-8")
