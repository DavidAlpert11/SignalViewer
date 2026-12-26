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
    assert "✔ 2 passed · ✖ 2 failed" in top
    # A11: a delivered file's stamp and sign-off line. RP-1 (owner, 2026-12-22: findings first, paperwork last): in a
    # document that has [[method]] they are said there, with the hashes - page 1 keeps the verdict and what stands out
    paper = md.split("## Method")[1]
    # REP (2026-12-25): that nobody read it stands at the top, small - his engineer had sent a machine's page unread
    assert top.split("\n")[2].startswith("*Automatic - not reviewed* · step_measured.csv") and "not reviewed" not in paper and paper.rstrip().endswith("**Date:** ________")
    assert "**Checked against:** checks.json (4 criteria)" in paper
    for late in ("Reviewed by", "Checked against", "**report**", "configuration"):
        assert late not in top, late
    assert "Overshoot at most 10 % (y overshoot ≤ 10 %) and 1 more criterion - it was 20.22 %" in top     # A3: name, criterion, measured (the margin is the Results table's)
    # the failed criteria are ✖ once, with their numbers - not again as a ⚠ event
    assert "⚠ Overshoot" not in top
    rows = [ln for ln in md.split("## Results")[1].split("## Coverage")[0].splitlines() if ln.startswith("| ✖") or ln.startswith("| ✔")]
    assert [r[2] for r in rows] == ["✖", "✖", "✔", "✔"]                                 # worst first
    res = json.loads((tmp_path / "r.results.json").read_text(encoding="utf-8"))
    assert res["summary"]["counts"]["fail"] == 2 and res["summary"]["counts"]["pass"] == 2
    assert "**Report** `TR-%s` rev 1" % res["configuration"]["hash"] in paper           # the report's id is the file's hash
    # with no [[method]] in the document the opening says all of it, as before
    doc = tmp_path / "alone.md"
    doc.write_text("# T\n\n[[bottomline]]\n\n## Results\n\n[[verdicts]]\n", encoding="utf-8")
    assert main(["report", "--doc", str(doc), os.path.join(EX, "homework", "step_measured.csv"), "--out", str(tmp_path / "alone_out.md")]) == 0
    alone = _opening((tmp_path / "alone_out.md").read_text(encoding="utf-8"))
    assert "*Automatic - not reviewed*" in alone and "**Reviewed by:**" in alone and "**Checked against:**" in alone
    assert "`%s`" % res["configuration"]["hash"] in alone


def test_findings_alone_are_observations_never_a_fail(tmp_path):
    md = _md(tmp_path, [os.path.join(EX, "copter_flight.bin")])
    top = _opening(md)
    assert top.count("No limit was given") == 1 and "✖" not in top
    assert "airborne 29.6 – 231.6 s" in top.replace("\u00a0", " ").replace("\u2060", "") and "judged while airborne" in md.split("## Method")[1]
    said = [ln.replace("\u2068", "").replace("\u2066", "").replace("\u2069", "") for ln in top.splitlines() if ln[:3] in ("1. ", "2. ", "3. ", "4. ")]
    # REP: at most three sentences, the heaviest first; what came in the same stretch is named with it, no event's code
    assert 1 <= len(said) <= 3 and said[0].startswith("1. **RATE.R was up to 73.5 deg/s away from its command**, at 139.9 s, for 5.9 s (137.4 – 143.3 s), in AUTO")
    assert "At the same time: " in said[0] and "VIBE[0].VibeY out of its level" in said[0] and "RATE.P away from its command" in said[0] and "E7bcee675" not in top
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
    assert "✖ **נכשל** - 2 מתוך 4 הקריטריונים המוצהרים נכשלו." in top and "*נכתב אוטומטית - אדם עוד לא עבר עליו*" in top


def test_page_one_items_are_in_results_json(tmp_path):
    """Engineer, sign-off round 5 (A7 / A11): every item of page 1 is in results.json's `opening`, in its order, with its span -
    a failed criterion by its event, a departure with the rows of the model at its moment."""
    for extra in ([], ["--profile", "drone"]):
        out = tmp_path / ("a%d.md" % len(extra))
        assert main(["report", "--auto", os.path.join(EX, "copter_flight.bin"), *extra, "--out", str(out)]) == 0
        top = _opening(out.read_text(encoding="utf-8")).split("\n## ")[0]
        res = json.loads(out.with_name(out.stem + ".results.json").read_text(encoding="utf-8"))
        evs = {e["id"]: e for e in res["events"]}
        failed = [ln for ln in top.splitlines() if ln.startswith("- ✖")]
        said = [ln for ln in top.splitlines() if ln[:3] in ("1. ", "2. ", "3. ")]
        assert len(failed) + len(said) == len(res["opening"]) <= 3 and bool(failed) == bool(extra)
        for o in res["opening"][:len(failed)]:
            e = evs[o["id"]]
            assert o["kind"] == "failed" and o["rows"] == e["rows"] and (o["t0"], o["t1"]) == (round(e["t0"], 3), round(e["t1"], 3))
        rows = {r["id"] for r in res["rows"]}
        for ln, o in zip(said, res["opening"][len(failed):]):
            assert o["kind"] == "observation" and set(o["rows"]) <= rows and o["t0"] <= o["t1"] and "m/s/s" not in ln
            assert "%.1f" % o["t0"] in ln or "at %.1f" % o["t0"] in ln

