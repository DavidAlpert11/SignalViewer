"""TM3 (spec ★ skeleton B): the opening and the tables of a verification report read from one verdict model - the
badge and the counts on page 1, the Results table and results.json say the same; the app's own findings are never ✖;
a recording in doubt turns a Pass into inconclusive."""
import json
import os

import numpy as np
import pandas as pd

from signalviewer.cli import main

EX = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "examples"))
DOC = ("# T\n\n[[bottomline]]\n\n## Results\n\n[[verdicts | all]]\n\n## Coverage\n\n[[coverage]]\n\n"
       "## Data quality\n\n[[quality]]\n\n## Method\n\n[[method]]\n")


def _md(tmp_path, files, name="r.md", lang=None):
    doc = tmp_path / "doc.md"
    doc.write_text(DOC, encoding="utf-8")
    out = tmp_path / name
    args = ["report", "--doc", str(doc), *files, "--out", str(out)] + (["--lang", lang] if lang else [])
    assert main(args) == 0
    return out.read_text(encoding="utf-8")


def _opening(md: str) -> str:
    return md.split("## Results")[0]


def test_the_opening_the_table_and_the_results_file_agree(tmp_path):
    md = _md(tmp_path, [os.path.join(EX, "homework", "step_measured.csv")])
    top = _opening(md)
    assert "✖ **FAIL** - 2 of 4 declared criteria failed." in top
    assert "✔ 2 passed · ✖ 2 failed · ? 0 inconclusive · – 0 not evaluated" in top
    assert "*Automatic - not reviewed*" in top and "**Reviewed by:**" in top           # A11: a delivered file
    assert "Overshoot at most 10 % (y overshoot ≤ 10 %) and 1 more criterion - 20.22 % (margin -10.22 %)" in top     # A3: name, criterion, measured, margin
    # the failed criteria are ✖ once, with their numbers - not again as a ⚠ event
    assert "⚠ Overshoot" not in top
    rows = [ln for ln in md.split("## Results")[1].split("## Coverage")[0].splitlines() if ln.startswith("| ✖") or ln.startswith("| ✔")]
    assert [r[2] for r in rows] == ["✖", "✖", "✔", "✔"]                                 # worst first
    res = json.loads((tmp_path / "r.results.json").read_text(encoding="utf-8"))
    assert res["summary"]["counts"]["fail"] == 2 and res["summary"]["counts"]["pass"] == 2
    assert "`%s`" % res["configuration"]["hash"] in top                                 # the identity line's hash is the file's


def test_findings_alone_are_observations_never_a_fail(tmp_path):
    md = _md(tmp_path, [os.path.join(EX, "copter_flight.bin")])
    top = _opening(md)
    assert top.count("No declared criteria - observations only") == 1 and "✖" not in top
    assert "judged while airborne" in top
    events = [ln for ln in top.splitlines() if ln.startswith("- ⚠")]
    assert 1 <= len(events) <= 3 and events[0].startswith("- ⚠ E") and " · 138.4 – 140.4 s" in events[0]        # one event for the jolt of 138 - 140 s
    assert "49.33 m/s² (margin -19.33 m/s²) at 140.4 s" in events[0] and "6 findings merged" in events[0]   # the automatic check's own, folded in
    assert "| ⚠ | Vibration above 30" in md                                              # [[verdicts | all]]: the observations


def test_a_recording_in_doubt_makes_a_pass_inconclusive(tmp_path):
    t = np.arange(0, 20, 0.1)
    press = np.ones(len(t))
    press[50:80] = np.nan                                                                # a sensor lost for 3 s: 7.5 % missing
    pd.DataFrame({"time": t, "Temp": np.full(len(t), 20.0), "Press": press}).to_csv(tmp_path / "rig.csv", index=False)
    (tmp_path / "checks.json").write_text(json.dumps({"checks": [{"name": "Temp below 50", "signal": "Temp", "hi": 50}]}))
    md = _md(tmp_path, [str(tmp_path / "rig.csv")])
    assert "? **INCONCLUSIVE** - Every declared criterion passed (1), but the data quality is in doubt" in _opening(md)
    assert "? in doubt" in md.split("## Data quality")[1]
    res = json.loads((tmp_path / "r.results.json").read_text(encoding="utf-8"))
    assert res["summary"]["state"] == "inconclusive" and res["quality"]["rig.csv"]["doubt"]


def test_the_opening_in_hebrew(tmp_path):
    md = _md(tmp_path, [os.path.join(EX, "homework", "step_measured.csv")], "he.md", "he")
    top = _opening(md)
    assert "✖ **נכשל** - 2 מתוך 4 הקריטריונים המוצהרים נכשלו." in top and "*אוטומטי - לא נסקר*" in top


def test_page_one_items_are_the_events_of_results_json(tmp_path):
    """Engineer, sign-off round 5 (A7 / A11): an item of page 1 is an event of the one model - its id, span and merged
    rows are results.json's `events`, its line not cut (the lead's value with its unit and time), nothing joined to it
    that is not a row; every item of page 1 is in results.json's `opening`."""
    import re
    for extra in ([], ["--profile", "drone"]):
        out = tmp_path / ("a%d.md" % len(extra))
        assert main(["report", "--auto", os.path.join(EX, "copter_flight.bin"), *extra, "--out", str(out)]) == 0
        top = _opening(out.read_text(encoding="utf-8"))
        res = json.loads(out.with_name(out.stem + ".results.json").read_text(encoding="utf-8"))
        evs = {e["id"]: e for e in res["events"]}
        items = [ln for ln in top.splitlines() if ln.startswith("- ✖") or ln.startswith("- ⚠")]
        assert items and [o["id"] for o in res["opening"]] == [ln.split()[2] for ln in items]
        for ln, o in zip(items, res["opening"]):
            e = evs[o["id"]]
            assert o["rows"] == e["rows"] and (o["t0"], o["t1"]) == (round(e["t0"], 3), round(e["t1"], 3))
            m = re.search(r"(\d+) findings merged", ln)
            assert (int(m.group(1)) if m else 1) == len(e["rows"]) or not m and all(r for r in e["rows"])
            assert "…" not in ln and "with it" not in ln and "m/s/s" not in ln
        assert "49.33 m/s²" in items[0] and "at 140.4 s" in items[0]
