"""TM7 (spec ★ C): several runs on the one verdict model - a campaign (pass rate per check, the worst run, the
intermittent checks; Cpk only with >= 30 runs, in the appendix) and a comparison with the change first."""
import json

import numpy as np
import pandas as pd

from signalviewer.cli import main
from svcore import verdicts as vd


def _runs(tmp_path, peaks, limit=50):
    t = np.arange(0, 10, 0.1)
    for k, peak in enumerate(peaks):
        pd.DataFrame({"time": t, "Temp": peak * np.sin(t / 3) ** 2, "Press": np.ones(len(t))}).to_csv(
            tmp_path / ("rig_%02d.csv" % k), index=False)
    (tmp_path / "checks.json").write_text(json.dumps({"checks": [
        {"name": "Temp below limit", "signal": "Temp", "hi": limit},
        {"name": "Pressure below 2", "signal": "Press", "hi": 2}]}))


def test_campaign_counts_rate_worst_and_intermittent():
    rows = [vd.row("T", vd.PASS if k != 2 else vd.FAIL, run="r%d" % k, basis="requirement", measured=40 + k * 3, limit=50,
                   margin=10 - k * 3) for k in range(4)]
    rows += [vd.row("P", vd.PASS, run="r%d" % k, basis="requirement", measured=1, limit=2, margin=1) for k in range(4)]
    rows += [vd.row("app's own", vd.FAIL, run="r0")]                     # an observation: never counted here
    c = vd.campaign(rows, ["r0", "r1", "r2", "r3"])
    t = next(ch for ch in c["checks"] if ch["name"] == "T")
    assert (t["pass"], t["fail"], t["rate"], t["intermittent"]) == (3, 1, 0.75, True)
    assert t["worst"]["run"] == "r3"                                     # the smallest margin, even though it passed
    assert c["runs_failed"] == ["r2"] and c["worst_run"] == "r2" and c["intermittent"] == ["T"]
    assert c["cells"] == {"pass": 7, "fail": 1, "not_evaluated": 0}
    assert all(ch["cpk"] is None for ch in c["checks"])                 # 4 runs: no capability index


def test_cpk_only_from_thirty_runs():
    rows = [vd.row("T", vd.PASS, run="r%d" % k, basis="requirement", limit=50, margin=10 + (k % 5)) for k in range(29)]
    assert vd.campaign(rows, ["r%d" % k for k in range(29)])["checks"][0]["cpk"] is None
    rows.append(vd.row("T", vd.PASS, run="r29", basis="requirement", limit=50, margin=12))
    cpk = vd.campaign(rows, ["r%d" % k for k in range(30)])["checks"][0]["cpk"]
    assert cpk is not None and 1.0 < cpk < 3.0


def test_comparison_change_first():
    rows = [vd.row("T", vd.PASS, run="a", basis="requirement", measured=45, limit=50, margin=5),
            vd.row("T", vd.FAIL, run="b", basis="requirement", measured=55, limit=50, margin=-5),
            vd.row("P", vd.PASS, run="a", basis="requirement", measured=1, limit=2, margin=1),
            vd.row("P", vd.PASS, run="b", basis="requirement", measured=1, limit=2, margin=1)]
    d = vd.comparison(rows, "a", "b")
    assert [x["what"] for x in d["rows"]] == ["only_b", "same"]
    assert d["rows"][0]["delta"] == 10 and d["counts"]["only_b"] == 1 and d["counts"]["same"] == 1


def test_runs_report_opens_with_the_campaign(tmp_path):
    _runs(tmp_path, [40, 42, 60, 41])                    # the third run crosses the limit
    out = tmp_path / "runs.md"
    assert main(["report", "--runs", *[str(tmp_path / ("rig_%02d.csv" % k)) for k in range(4)], "--out", str(out)]) == 0
    md = out.read_text(encoding="utf-8")
    top = md.split("\n## ")[0]
    assert "1 of 2 declared criteria failed in at least one run (1 of 4 runs)" in top
    assert "counted per criterion × run" in top and "**Across 4 runs:** 3 met every check" in top
    camp = md.split("## Across the runs")[1].split("\n## ")[0]
    assert "intermittent" in camp and "| 75 % | 3 | 1 |" in camp and "rig_02.csv" in camp
    # RP-1: the capability index is computed from 30 runs - under that there is no heading over "not computed"
    assert "Capability across the runs" not in md and "needs at least 30 runs" not in md
    assert md.index("## Across the runs") < md.index("## Results") < md.index("## The runs side by side") < md.index("## How it was checked")
    alone = tmp_path / "cpk.md"       # written by hand it still says why there is none
    (tmp_path / "doc.md").write_text("# T\n\n[[campaign cpk]]\n", encoding="utf-8")
    assert main(["report", "--doc", str(tmp_path / "doc.md"), *[str(tmp_path / ("rig_%02d.csv" % k)) for k in range(4)], "--out", str(alone)]) == 0
    assert "needs at least 30 runs" in alone.read_text(encoding="utf-8")


def test_compare_report_says_the_change_first(tmp_path):
    _runs(tmp_path, [40, 60])
    out = tmp_path / "cmp.md"
    assert main(["report", "--auto", str(tmp_path / "rig_00.csv"), str(tmp_path / "rig_01.csv"), "--out", str(out),
                 "--lang", "he"]) == 0
    md = out.read_text(encoding="utf-8")
    top = md.split("\n## ")[0]
    assert "**rig_01.csv מול rig_00.csv:** ✖ 1 נכשלות רק ב-rig_01.csv" in top
    assert "נספר לפי קריטריון × ריצה" in top
