"""RP-1 (owner, 2026-12-22: "the automatic reports should be more relevant, keeping only what is needed"): the three
bugs of the automatic report, the parts' options it is written with, every old name still read, Markdown from the
Report screen. The ready reports' texts and their conditions: tests/test_autoreport.py."""
import json
import os
import time

import numpy as np
import pandas as pd
import pytest

from app import autoreport
from app.reportparts import scan
from app.reportparts_base import PARTS
from app.store import Store
from signalviewer.cli import main

EX = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "examples"))
COPTER = os.path.join(EX, "copter_flight.bin")
UAV = [os.path.join(EX, "uav_flight.csv"), os.path.join(EX, "uav_flight_windy.csv")]


def _auto(tmp_path, files, name="r.md", *more):
    out = tmp_path / name
    assert main(["report", "--auto", *files, *more, "--out", str(out)]) == 0
    return out.read_text(encoding="utf-8")


def _doc(tmp_path, text, files, name="d.md", lang="en"):
    doc = tmp_path / (name + ".src")
    doc.write_text(text, encoding="utf-8")
    out = tmp_path / name
    assert main(["report", "--doc", str(doc), *files, "--lang", lang, "--out", str(out)]) == 0
    return out.read_text(encoding="utf-8")


# A1 -------------------------------------------------------------------------------------------------------------------

def test_a1_a_gps_in_each_of_two_files_is_no_navigation_section(tmp_path):
    st = Store()
    rids = [st.open_file(f).id for f in UAV]
    sc = scan(st, rids)
    assert [o["file"] for o in sc["objects"]] == ["uav_flight.csv", "uav_flight_windy.csv"] and not autoreport.two_in_one(sc)
    md = _auto(tmp_path, UAV)
    assert "## Navigation" not in md and "Fewer than two map objects" not in md
    one = scan(st, rids[:1])                              # one recording with one object: none either
    assert not autoreport.two_in_one(one)
    gnc = Store()
    g = gnc.open_file(os.path.join(EX, "gnc_end_to_end", "mission_run.csv")).id
    assert autoreport.two_in_one(scan(gnc, [g]))           # several solutions in ONE recording: compared


# A2 -------------------------------------------------------------------------------------------------------------------

def test_a2_the_first_page_says_what_went_wrong_most(tmp_path):
    """A waypoint missed by 150 m was the fourth warning, under two about samples that are not numbers. REP (2026-12-25): at
    most three sentences in tiers - what the run was sent to do, the navigation, the control, then limits and sensors - each linked to its own row, how near the target it came, and what was not checked."""
    plain = lambda t: t.replace("\u2068", "").replace("\u2066", "").replace("\u2069", "")                    # noqa: E731
    md = plain(_auto(tmp_path, [os.path.join(EX, "gnc_end_to_end", "mission_run.csv")]))
    top = md.split("\n## ")[0]
    said = [ln for ln in top.splitlines() if ln[:3] in ("1. ", "2. ", "3. ", "4. ")]
    assert len(said) == 3
    assert said[0].startswith("1. **Waypoint 3 was passed 150 m away**, at 139.9 s, in ATT_HOLD; the others within 1 m; guidance itself recorded 2.5 m to it")
    assert "At the same time: act.aileron_l_cmd · act.aileron_r_cmd at their largest recorded values for 60 s" in said[1] and "end of" not in top    # no range was declared
    assert "**ins was off by up to 25.8 m horizontally**, at 199.9 s, over 4.08 m for 13 s (186.7 – 200.0 s), in TURN; gps itself is usually off by 1.44 m" in said[1]
    assert said[2].startswith("3. **ekf: ")          # the navigation before the control
    assert top.index("ctrl.q away from its command") > top.index(said[2])
    assert "**The recording ends 12 m from the target**, still closing." in top and "**Not checked:**" in top
    for gone in ("not numbers", "NaN", "of flight", "gdn.acc_y"):                        # guidance is off in MANUAL: how it works, no finding
        assert gone not in top, gone
    ref = md.split("## Details")[1]
    assert "| Model data | aero.Cnb | ⚠ off |" in ref and "No command in MANUAL, ATT_HOLD: gdn.acc_y_cmd, gdn.acc_y" in ref
    he = plain(_doc(tmp_path, "# T\n\n[[bottomline]]\n\n## שרשרת\n\n[[gaps]]\n", [os.path.join(EX, "gnc_end_to_end", "mission_run.csv")], "he.md", "he"))
    assert "1. **נקודת ציון 3 נחלפה במרחק 150 מ׳**" in he.split("\n## ")[0]


# A3 -------------------------------------------------------------------------------------------------------------------

def test_a3_a_tx_and_an_rx_column_that_take_turns_are_not_missing_data(tmp_path):
    """link_tx_rx.csv: each row has a tx byte or an rx byte - half of each column is empty by format. The gate said
    "in doubt - 55411 missing (50 %)"."""
    from app.reportparts_verdicts import data_quality
    st = Store()
    rid = st.open_file(os.path.join(EX, "serial_link", "link_tx_rx.csv")).id
    q = data_quality(st, rid)
    assert not q["doubt"] and q["missing"] == 0
    md = _auto(tmp_path, [os.path.join(EX, "serial_link", "link_tx_rx.csv")])
    assert "in doubt" not in md and "## Data quality" not in md and "data quality: usable" in md
    assert md.index("## Messages") < md.index("## How it was checked")
    # a measurement with half its values missing is still in doubt, and its section is written
    t = np.arange(0, 20, 0.1)
    press = np.ones(len(t))
    press[: len(t) // 2] = np.nan
    pd.DataFrame({"time": t, "Temp": np.full(len(t), 20.0), "Press": press}).to_csv(tmp_path / "rig.csv", index=False)
    bad = _auto(tmp_path, [str(tmp_path / "rig.csv")], "bad.md")
    assert "? in doubt" in bad.split("## Data quality")[1].split("\n## ")[0] and "data quality: in doubt" in bad


# the parts' options the automatic report is written with ---------------------------------------------------------------

def test_the_new_options_and_every_part_written_alone(tmp_path):
    # nine signals that glitch in the same five seconds are one moment (planted: the copter's shake is said as levels that left, below)
    r, t = np.random.default_rng(3), np.arange(0, 300, 0.05)
    cols = {"s%d" % k: r.normal(0, 1, len(t)) for k in range(1, 10)}
    at = [137.4 + 0.245 * i for i in range(21)]
    for i, a in enumerate(at):
        cols["s%d" % (i % 9 + 1)][int(round(a / 0.05))] += 60
    pd.DataFrame({"time": t, **cols}).to_csv(tmp_path / "nine.csv", index=False)
    nine = _doc(tmp_path, "# T\n\n## M\n\n[[moments | flags]]\n", [str(tmp_path / "nine.csv")], "nine.md")
    assert "9 signals spike together" in nine and "21 spikes until 142.3 s: s1" in nine, nine
    flags = _doc(tmp_path, "# T\n\n## M\n\n[[moments | flags]]\n", [COPTER], "flags.md")
    assert all("| VIBE[0].Vibe%s" % x in flags for x in "XYZ") and "ATT.Yaw" not in flags, flags             # (its yaw passed north: no level it left)
    for gone in ("begins", "Leaves the ground", "Highest", "Largest RATE"):      # the states', the track's, the tracking's
        assert gone not in flags, gone
    assert "LOITER begins" in _doc(tmp_path, "# T\n\n[[moments]]\n", [COPTER], "all.md")
    quiet = _doc(tmp_path, "# T\n\n## Data quality\n\n[[quality | quiet]]\n\n## Next\n\nText.\n", [COPTER], "q.md")
    assert "Data quality" not in quiet and "## Next" in quiet                    # usable: nothing, and its heading goes
    assert "✔ usable" in _doc(tmp_path, "# T\n\n## Data quality\n\n[[quality]]\n", [COPTER], "q2.md")
    obs = _doc(tmp_path, "# T\n\n## O\n\n[[health]]\n\n[[verdicts | observations]]\n", [COPTER], "o.md")
    assert "**Outside the suggested profile's limits**" in obs and obs.count("Vibration above 30 m/s²") == 1
    alone = _doc(tmp_path, "# T\n\n## O\n\n[[verdicts | observations]]\n", [COPTER], "o2.md")       # no [[health]]: its rows too
    assert "| ⚠ | Vibration above 30 m/s²" in alone and "· VibeZ |" in alone


def test_several_runs_observations_are_one_table(tmp_path):
    files = sorted(os.path.join(EX, "folder_of_flights", f) for f in os.listdir(os.path.join(EX, "folder_of_flights")) if f.endswith(".bin"))[:6]
    md = _doc(tmp_path, "# T\n\n## Observations\n\n[[health | quiet, table]]\n", files, "h.md")
    sec = md.split("## Observations")[1]
    assert "runs** have something outside the app's own bounds" in sec and "|  | Run | Finding | At (s) |" in sec
    assert "✓" not in sec and sec.count("\n|---") == 1                              # what is outside only, in ONE table
    assert "| ✖ | X8-A_2026-10-07.bin | Vibration very high" in sec
    one = _doc(tmp_path, "# T\n\n[[health | table]]\n", files[:1], "h1.md")       # one file: as without the option
    assert "✓" in one and "| Run |" not in one


# the whole reports ------------------------------------------------------------------------------------------------------

def test_a_flight_report_is_the_answer_first_and_what_is_looked_up_behind(tmp_path):
    md = _auto(tmp_path, [COPTER])
    order = ["*Automatic - not reviewed*", "**No limit was given**", "1. **", "**Not checked:**", "**At a glance:**", "## Departures and what came with them", "## Details", "### What happened, in time order",
             "### Commanded vs actual", "### Which part is off", "### What the automatic checks found", "### The scenario", "**MODE.Mode** - 6 stretches", "### The recording's statistics",
             "### How it was checked", "**Profile (suggested): Multirotor drone**", "**Checked against:**", "**Configuration**", "**Report** `TR-",
             "**Reproduce:**", "**Reviewed by:**"]
    assert [md.index(x) for x in order] == sorted(md.index(x) for x in order)
    for gone in ("## Results", "## Coverage", "## Data quality", "Profile: none"):
        assert gone not in md, gone
    first = md.split("\n## ")[0]                           # page 1: no hash, no report id, no sign-off line
    assert "`" not in first and "Reviewed by" not in first and "TR-" not in first


def test_a_folder_of_runs_has_nothing_per_file(tmp_path):
    md = _auto(tmp_path, [os.path.join(EX, "folder_of_flights")])
    assert md.startswith("# Runs review - 10 runs (")
    heads = [ln[3:] for ln in md.split("\n") if ln.startswith("## ")]
    assert heads == ["Across the runs - pass rate, worst run, intermittent", "The runs side by side", "What sets the different runs apart",
                     "What the automatic checks found", "The tracks together", "Differences between the files", "How it was checked"]
    assert len(md.split("\n")) < 400 and "needs at least 30 runs" not in md and "## Navigation" not in md
    # the command line's --runs is the same report
    same = _auto(tmp_path, [os.path.join(EX, "folder_of_flights")], "runs.md", "--runs")
    strip = lambda t: [ln for ln in t.split("\n") if "made 20" not in ln and "--out" not in ln and "_files/" not in ln]   # noqa: E731
    assert strip(same) == strip(md)


# backward compatibility -----------------------------------------------------------------------------------------------

OLD = ["[[toc]]", "[[requirements]]", "[[requirements | table]]", "[[requirements | failures, plots]]", "[[overview]]", "[[overview | table]]",
       "[[health]]", "[[health | quiet]]", "[[tracking]]", "[[tracking | table]]", "[[tracking | tol 2, outside 1%]]", "[[navigation]]",
       "[[navigation | position]]", "[[navigation | table]]", "[[states]]", "[[stretches {GPS.Alt} > 100; GroundSpeed]]", "[[trajectory]]",
       "[[trajectory | 3d]]", "[[trajectory | map]]", "[[gaps]]", "[[gaps | table]]", "[[moments]]", "[[moments | quiet]]", "[[differences]]", "[[differences | table]]",
       "[[runs]]", "[[runs why]]", "[[runs max GroundSpeed]]", "[[parted]]", "[[parted | table]]", "[[comparison]]", "[[fidelity]]", "[[campaign]]",
       "[[campaign cpk]]", "[[messages]]", "[[chain]]", "[[chain table]]", "[[chain table | recorded]]", "[[chain strip]]", "[[chain method]]",
       "[[summary]]", "[[answer]]", "[[bottomline]]", "[[verdicts]]", "[[verdicts | all]]", "[[coverage]]", "[[quality]]", "[[method]]",
       "[[profile]]", "[[profile drone]]", "[[profile generic]]"]


def test_every_part_name_and_option_a_saved_report_may_hold_still_renders(tmp_path):
    """Saved sessions, report templates and typed reports hold these: none may become an error (a red ⚠ in the report)."""
    assert {x[2:-2].split()[0].split("|")[0].strip() for x in OLD} >= set(PARTS) - {"sweep", "changed", "regression"}
    st = Store()
    rids = [st.open_file(f).id for f in UAV]
    text = "# Old\n\n" + "\n\n".join("## %d\n\n%s" % (k, x) for k, x in enumerate(OLD)) + "\n"
    res = autoreport.make(st, rids, str(tmp_path / "old.md"), "md", doc=text)
    assert res["problems"] == [] and res["parts"] == len(OLD)
    md = (tmp_path / "old.md").read_text(encoding="utf-8")
    assert "> ⚠" not in md and "[[" not in md
    # the old automatic report's own text (1.61: bottomline, verdicts, coverage, quality, profile, method up front)
    old_auto = ("# Test report - a\n\n[[bottomline]]\n\n## Results\n\n[[verdicts]]\n\n## Coverage\n\n[[coverage]]\n\n## Data quality\n\n[[quality]]\n\n"
                "## How it was checked\n\n[[profile]]\n\n[[method]]\n\n## Observations\n\n[[health | quiet]]\n\n## Appendix\n\n[[states]]\n\n[[overview]]\n\n"
                "### Special moments\n\n[[moments | quiet]]\n")
    res = autoreport.make(st, rids[:1], str(tmp_path / "old_auto.md"), "md", doc=old_auto)
    assert res["problems"] == [] and "✔ usable" in (tmp_path / "old_auto.md").read_text(encoding="utf-8")


# Markdown from the Report screen ---------------------------------------------------------------------------------------

def test_the_report_screen_saves_markdown(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.store import store
    client = TestClient(app)
    for rid in list(store.runs):
        store.remove(rid)
    rid = store.open_file(UAV[0]).id
    try:
        text, items, _ = autoreport.prepare(store, "# Flight\n\nHighest {{ max(GPS.Alt) }} m.\n\n[[plot GPS.Alt]]\n", [rid])
        out = tmp_path / "flight.md"
        j = client.post("/api/jobs", json={"kind": "report", "body": {"path": str(out), "format": "md", "title": "Flight", "text": text, "items": items}}).json()
        for _ in range(600):
            s = client.get("/api/jobs/%s" % j["id"]).json()
            if s["state"] != "running":
                break
            time.sleep(0.1)
        assert s["state"] == "done", s
        md = out.read_text(encoding="utf-8")
        assert md.startswith("# Flight") and "Highest 500 m." in md and "](flight_files/plot-1.png)" in md
        assert os.path.getsize(tmp_path / "flight_files" / "plot-1.png") > 1000
        assert [f for f in os.listdir(tmp_path) if f.endswith(".tmp") or "_files" in f] == ["flight_files"]      # nothing named after a temporary file
        r = client.post("/api/jobs", json={"kind": "report", "body": {"path": str(tmp_path / "x.md"), "format": "md"}})
        assert r.status_code == 400
    finally:
        store.remove(rid)


# one rule for one run, two and many ---------------------------------------------------------------------------------

def _top(md):
    top = md.replace("\u2068", "").replace("\u2066", "").replace("\u2069", "").split("\n## ")[0]
    return top, [ln for ln in top.split("\n") if ln.strip()][1:]


def test_many_runs_open_with_what_they_are_the_verdict_and_which_failed_in_how_many(tmp_path):
    """2026-12-25: a report of three runs or more opened with a question, and listed one criterion three times, a run each."""
    top, lines = _top(_auto(tmp_path, [os.path.join(EX, "simulation", "montecarlo")]))
    assert lines[0].startswith("*Automatic - not reviewed* · **Files:** 24 runs")
    assert lines[1] == "✖ **FAIL** - 2 of 2 declared criteria failed in at least one run (12 of 24 runs)."
    failed = [ln for ln in lines if ln.startswith("- ✖")]
    assert len(failed) == 2                                                      # one line a criterion, the one that failed in most runs first
    assert failed[0] == "- ✖ **Overshoot at most 20 %** failed in 8 of 24 runs; the worst mc_m1.3_f0.6_s3.csv: 26.12 %, at 1.57 s"      # farthest past its limit
    assert failed[1].startswith("- ✖ **Settles within 2 % in 1.5 s** failed in 8 of 24 runs; the worst mc_m1.3_f0.6_s1.csv: 1.776 s")
    assert lines.index(failed[1]) < next(i for i, ln in enumerate(lines) if ln.startswith("*Did every run meet the same criteria"))
    assert "No limit was given" not in top and "not reviewed" not in top.replace(lines[0], "")


def test_many_runs_with_no_criteria_say_the_heaviest_across_them(tmp_path):
    md = _auto(tmp_path, [os.path.join(EX, "folder_of_flights")])
    top, lines = _top(md)
    assert lines[0].startswith("*Automatic - not reviewed* · **Files:** 10 runs") and lines[1].startswith("**No limit was given** - ")
    said = [ln for ln in lines if ln[:3] in ("1. ", "2. ", "3. ", "4. ")]
    assert len(said) == 3 and len({ln.split("**")[1] for ln in said}) == 3        # one list over the runs, no departure twice
    assert said[0].startswith("1. **RATE.P was up to 52.5 deg/s away from its command**, in 1 of 10 runs: X8-A_2026-10-07.bin")      # (judged while they flew: how the other nine answer a step is none)
    assert next(i for i, ln in enumerate(lines) if "Did every run meet" in ln) > lines.index(said[2])
    assert "![" in top                                                           # and the picture of the first


def test_two_runs_say_a_departure_of_both_once(tmp_path):
    d = os.path.join(EX, "report_demo")
    top, lines = _top(_auto(tmp_path, [os.path.join(d, "mission_ref.csv"), os.path.join(d, "mission_gust.csv")]))
    assert lines[0].startswith("*Automatic - not reviewed* · mission_ref.csv, mission_gust.csv")
    assert [ln for ln in lines if ln.startswith("- ✖")] == [
        "- ✖ **Bank angle at most 25 deg** failed in 2 of 2 runs; the worst mission_gust.csv: 34.22 deg, at 148.8 s, outside 120.8 – 150.1 s"]
    said = [ln for ln in lines if ln[:3] in ("1. ", "2. ", "3. ")]
    assert not any("nav was off" in ln for ln in lines)       # the GNSS was lost: a fact beside it, no departure of the navigation
    assert not any("ctrl.alt was up to" in ln for ln in lines)      # its climbs lag as they always do: no departure
    assert sum("never settle after a mode change" in ln for ln in lines) == 1 and "in 2 of 2 runs" in next(ln for ln in said if "never settle" in ln)
