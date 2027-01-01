"""The command line's report (app/autoreport.py): the ready reports' one builder (TM0: the page asks it too), a written report's references, the files it makes; the words copied from the
page's strings are current."""
import json
import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from app import autoreport
from app.store import Store

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


SCAN = {"files": [{"id": "a", "name": "mission_ref.csv"}, {"id": "b", "name": "mission_gust.csv"}],
        "pairs": [{"setpoint": "ctrl.roll_cmd [deg]", "measured": "ctrl.roll [deg]", "file": "mission_ref.csv"}],
        "objects": [{"name": "sim", "cls": "truth", "pos": "lla"}, {"name": "nav", "cls": "navigation", "pos": "lla"}],
        "reference": "sim", "base": "mission_ref.csv", "states": [{"name": "mission.phase", "file": "mission_ref.csv"}], "tracks": 2}
ONE = {"files": [{"id": "a", "name": "bench.csv"}], "pairs": [], "objects": [], "reference": None, "base": "bench.csv",
       "states": [], "tracks": 0}


def more(n):
    return dict(SCAN, files=[{"id": "r%d" % i, "name": "run_%d.csv" % (i + 1)} for i in range(n)])


def ids(scan, sweeps=()):
    return [r["id"] for r in autoreport.ready_list(scan, "en", sweeps)]


def test_tm0_the_ready_reports_that_fit_and_none_of_the_deleted_ones():
    """TM0 (spec ★, the audit): Verification, Full test, Control, Navigation and Messages are gone - the automatic report
    has everything they had (requirements, tracking, navigation, messages, reproduce).
    RP-1 (owner, 2026-12-22: keep only what is needed): four ready reports - the automatic one, the comparison for
    exactly two files, the chain's where one is found, the Sweeps report; the lab sheet only with a checks file."""
    assert ids(SCAN) == ["auto", "debrief", "compare"]
    assert ids(ONE) == ["auto"]
    assert ids(dict(ONE, checks=1)) == ["auto", "lab"]                  # a lab sheet judges against a checks file
    assert ids(dict(ONE, files=[]), ["drone_tuning"]) == ["sweeps"]     # tables and no recording: not two nearly equal reports
    assert ids(dict(ONE, files=[])) == ["auto"]
    assert ids(SCAN, ["drone_tuning"]) == ["auto", "debrief", "compare", "sweeps"]  # recordings and tables: the automatic one has both
    assert "chain" in ids(dict(SCAN, chain=["x.csv"])) and "chain" not in ids(SCAN)
    assert ids(more(3)) == ["auto"]                                     # three files: the automatic report IS the runs report
    for l in ("en", "he"):
        for r in autoreport.ready_list(dict(SCAN, chain=["x.csv"], checks=1), l, ["t"]):
            assert r["label"] and r["hint"] and autoreport.ready_text(r["id"], SCAN, l, {"sweeps": ["t"]}).startswith("# ")


def test_rp1_every_ready_report_id_still_builds():
    """Backward compatibility: an id taken out of the list (runs, lab without a checks file, combined) is still built -
    a saved choice, a session template, the command line's --runs."""
    assert set(autoreport.READY_IDS) == {"auto", "debrief", "chain", "compare", "runs", "lab", "sweeps", "combined"}
    for rid in autoreport.READY_IDS:
        for scan in (ONE, SCAN, more(4), dict(SCAN, chain=["mission_ref.csv"], checks=2)):
            for l in ("en", "he"):
                text = autoreport.ready_text(rid, scan, l, {"sweeps": ["t"]})
                assert text.startswith("# ") and "[[" in text, (rid, l)
    comb = autoreport.ready_text("combined", SCAN, "en", {"sweeps": ["drone_tuning", "drone_tuning_refine", "bad|name"]})
    assert "### drone_tuning\n\n[[sweep drone_tuning]]" in comb and "bad|name" not in comb and "[[overview]]" in comb
    assert autoreport.ready_text("lab", ONE, "en").startswith("# Lab sheet")


def _order(text, parts):
    at = [text.index(x) for x in parts]
    assert at == sorted(at), [p for p, _ in sorted(zip(parts, at), key=lambda x: x[1])]


def test_the_automatic_report_is_everything_found():
    full = autoreport.ready_text("auto", SCAN, "en")
    for p in ("[[bottomline]]", "[[quality | quiet]]", "[[method]]", "[[trajectory | map]]", "[[moments | run, quiet]]", "[[tracking]]", "[[navigation]]", "[[differences]]"):
        assert p in full
    bare = autoreport.ready_text("auto", ONE, "he")
    assert bare.startswith("# דוח ניסוי - bench.csv") and "[[overview | table]]" in bare and "[[moments | run, quiet]]" in bare
    for p in ("[[tracking]]", "[[navigation]]", "[[differences]]", "[[states]]", "[[requirements]]", "[[chain table]]"):
        assert p not in bare
    assert "### What the automatic checks found\n\n[[health | quiet]]\n\n[[verdicts | observations]]" in autoreport.ready_text("auto", ONE, "en")
    allx = autoreport.ready_text("auto", dict(ONE, checks=1, chain=["bench.csv"], states=SCAN["states"], pairs=SCAN["pairs"], tracks=1), "en")
    # REP (2026-12-25): the answer first - the opening, the scene, the results, the departures and their plots;
    # then *Details*, folded (the time line and the loops too: three people found it too long): the chain, the checks, the scenario with its states, the statistics, what was judged and how
    _order(allx, ["[[bottomline]]", "[[trajectory | map]]", "[[verdicts]]", "[[requirements | failures, plots]]", "[[quality | quiet]]", "[[gaps | quiet]]",
                  "## Conclusion", "## Details", "[[moments | run, quiet]]", "[[tracking]]", "[[chain table | recorded]]", "[[health | quiet]]", "[[trajectory | table]]", "[[states | times]]",
                  "[[overview | table]]", "### Coverage", "[[coverage]]", "signalviewer-cli check bench.csv", "### How it was checked", "[[method]]"])
    assert allx.count("\n## ") == 5 and "\n## " not in allx.split("## Details")[1]      # one fold holds all that is looked up
    assert allx.rstrip().endswith("[[method]]") and "[[chain sixdof]]" not in allx
    assert "[[verdicts | observations]]" not in allx                   # with criteria the Results table has them
    # what Verification had: how to judge the same files again outside the app
    assert "signalviewer-cli check mission_gust.csv mission_ref.csv" in autoreport.ready_text("auto", dict(SCAN, checks=2), "en")
    streams = dict(ONE, streams=[{"name": "tx", "file": "a", "count": 3}])
    assert "[[messages]]" in autoreport.ready_text("auto", streams, "en") and "[[messages]]" not in bare
    assert "[[differences | base mission_gust.csv]]" in autoreport.ready_text("compare", SCAN, "en", {"base": "mission_gust.csv"})
    assert "[[differences | top 10, small 5%]]" in autoreport.ready_text("compare", SCAN, "en", {"top": 10, "small": 5})
    # follow-up A: two files that look like runs of one set-up (the page's looksLikeRuns) - where they parted, after the rest
    runs = autoreport.ready_text("compare", SCAN, "en", {"runs": True})
    assert "## Where the two runs parted\n\n[[parted | top 10]]" in runs and runs.index("[[differences") < runs.index("[[parted")
    assert "[[parted" not in autoreport.ready_text("compare", SCAN, "en")                      # not runs: unchanged
    four = autoreport.ready_text("compare", dict(SCAN, files=SCAN["files"] * 2), "en", {"runs": True})
    assert "[[parted" not in four and "[[differences]]" in four
    assert "היכן שתי הריצות נפרדו" in autoreport.ready_text("compare", SCAN, "he", {"runs": True})
    assert "[[navigation | ref nav]]" in autoreport.ready_text("auto", SCAN, "en", {"reference": "nav"})
    assert "[[notes]]" in autoreport.ready_text("auto", ONE, "en", notes=True) and "[[notes]]" not in bare


def test_rp1_each_section_only_when_it_has_something_to_say():
    """The review's table (2026-12-22): Results / Coverage only with criteria, the profile only when one is guessed or
    chosen, Navigation only with two objects in ONE recording, the capability from 30 runs, per-file parts only for one
    or two files, a pair's states and its files' statistics once."""
    bare = autoreport.ready_text("auto", ONE, "en")
    for gone in ("## Results", "[[verdicts]]", "## Coverage", "[[coverage]]", "[[profile", "## Navigation", "Capability"):
        assert gone not in bare, gone
    for scan, choice in ((dict(ONE, checks=1), {}), (ONE, {"profile": "drone"})):          # a checks file / a chosen profile
        text = autoreport.ready_text("auto", scan, "en", choice)
        assert "## Results\n\n[[verdicts]]" in text and "### Coverage\n\n[[coverage]]" in text and "[[verdicts | observations]]" not in text
    assert "[[profile]]\n\n[[method]]" in autoreport.ready_text("auto", dict(ONE, profile="drone"), "en")        # guessed
    assert "[[profile uav]]\n\n[[method]]" in autoreport.ready_text("auto", dict(ONE, profile="drone"), "en", {"profile": "uav"})
    assert "## Results" not in autoreport.ready_text("auto", dict(ONE, profile="drone"), "en")   # a guess declares nothing
    # A1: a GPS in each of two files is not two objects to compare (the heading stood over "Fewer than two map objects")
    gps = [{"name": "a.csv:GPS", "cls": "receiver", "pos": "lla", "file": "a.csv"}, {"name": "b.csv:GPS", "cls": "receiver", "pos": "lla", "file": "b.csv"}]
    pair = dict(SCAN, objects=gps, reference="a.csv:GPS")
    assert not autoreport.two_in_one(pair) and "[[navigation" not in autoreport.ready_text("auto", pair, "en")
    assert "[[navigation" not in autoreport.ready_text("auto", dict(more(10), objects=gps * 5), "en")              # nor a folder
    assert "[[navigation | ref b.csv:GPS]]" in autoreport.ready_text("auto", pair, "en", {"reference": "b.csv:GPS"})   # asked for: across the files
    both = dict(ONE, objects=[dict(o, file="bench.csv") for o in gps], tracks=2)
    assert autoreport.two_in_one(both) and "### Navigation, in numbers\n\n[[navigation]]" in autoreport.ready_text("auto", both, "en")
    assert autoreport.two_in_one(SCAN)                                  # a scan with no file on its objects: as before
    # two files: what changed comes first; one map, no states table per file
    two = autoreport.ready_text("auto", SCAN, "en")
    _order(two, ["[[bottomline]]", "[[trajectory | map]]", "[[differences]]", "[[comparison]]", "[[gaps | quiet]]", "## Details", "[[tracking]]", "[[health | quiet]]", "[[trajectory | table]]", "[[overview | table]]", "[[method]]"])
    assert "[[states]]" not in two and "[[states | times]]" in autoreport.ready_text("auto", dict(ONE, states=SCAN["states"]), "en")
    # three files or more: nothing per file
    for n in (3, 10, 40):
        text = autoreport.ready_text("auto", more(n), "en")
        for gone in ("[[states]]", "[[overview", "[[moments", "[[tracking]]", "[[chain table", "[[navigation", "[[trajectory]]"):
            assert gone not in text, (n, gone)
        assert ("[[campaign cpk]]" in text) == (n >= 30)
        assert "[[health | quiet, table]]" in text and "[[trajectory | map]]" in text


def test_several_runs_and_the_sweeps_tables():
    text = autoreport.ready_text("runs", more(5), "en")
    assert text.startswith("# Runs review - 5 runs (run_1.csv … run_5.csv)")
    _order(text, ["[[bottomline]]", "## Across the runs", "[[campaign]]", "## The runs side by side\n\n[[runs]]\n\n## What sets the different runs apart\n\n[[runs why]]",
                  "## What the automatic checks found\n\n[[health | quiet, table]]", "## The tracks together\n\n[[trajectory | map]]", "## Differences between the files\n\n[[differences]]", "[[method]]"])
    assert "[[runs why]]" not in autoreport.ready_text("runs", more(3), "en")
    # RP-1: three files or more - the automatic report is the several-runs one (the command line's --runs gives the same)
    for n in (3, 5, 12):
        assert autoreport.ready_text("auto", more(n), "en") == autoreport.ready_text("runs", more(n), "en")
        assert autoreport.auto_text(more(n), "he", "auto", for_file=True) == autoreport.auto_text(more(n), "he", "runs", for_file=True)
    assert "[[runs" not in autoreport.ready_text("auto", SCAN, "en") and "[[campaign" not in autoreport.ready_text("auto", SCAN, "en")
    assert "## מה מייחד את הריצות השונות" in autoreport.ready_text("runs", more(5), "he")
    assert "## The tuning (Sweeps)\n\n[[sweep auto]]" in autoreport.ready_text("auto", ONE, "en", {"sweeps": ["gains"]})
    two = autoreport.ready_text("auto", ONE, "en", {"sweeps": ["a.csv", "b.csv"]})
    assert "### a.csv\n\n[[sweep a.csv auto]]\n\n### b.csv\n\n[[sweep b.csv auto]]" in two
    one = autoreport.ready_text("sweeps", ONE, "he", {"sweeps": ["drone_tuning"]})
    assert "[[sweep]]" in one and "[[overview]]" not in one


def test_the_chain_and_the_lab_sheet():
    scan = dict(SCAN, chain=["mission_run.csv"])
    both = autoreport.ready_text("chain", dict(scan, chain=["sim.csv", "field.csv"], site=True), "en")
    # RG8: two flights - each its own section (the mission in it), then the comparison, the model against reality
    assert both.index("[[chain mission | of sim.csv]]") < both.index("[[chain table | of field.csv]]") < both.index("[[chain scenarios")
    assert both.index("[[chain scenarios") < both.index("[[chain fidelity | of sim.csv, of field.csv]]") < both.index("[[chain identify | of sim.csv, of field.csv]]")
    text = autoreport.ready_text("chain", scan, "he")
    assert text.startswith("# טיסה מקצה לקצה - mission_run.csv")
    # WA-13: the owner's order (2026-12-24) - the trajectory, the navigation and its sensors, guidance, control, the 6-DOF last
    order = ["[[chain strip]]", "[[trajectory | 3d]]", "[[chain navigation]]", "[[chain sensors]]",
             "[[chain guidance]]", "[[chain control]]", "[[chain mixer]]", "[[chain sixdof]]", "[[chain model]]", "[[chain table]]", "[[chain method]]"]
    assert [text.index(x) for x in order] == sorted(text.index(x) for x in order)
    assert "[[chain mission]]" not in text                           # the mission only with a site file
    md = autoreport.ready_text("lab", ONE, "en")
    assert md.startswith("# Lab sheet\n\n**The question:**") and md.index("## Your answer") < md.index("[[requirements]]")
    assert "## התשובה שלך" in autoreport.ready_text("lab", ONE, "he")


def test_flight_end_to_end_says_what_the_recording_is():
    """RG5: under the title - the recording, the files it was joined from, its span; the trajectory first, folding"""
    scan = dict(SCAN, chain=["nominal"], files=[{"id": "g0", "name": "nominal", "span": [0.0, 240.0],
                                                 "members": ["nominal_6dof.csv", "nominal_nav.csv"]}])
    text = autoreport.ready_text("chain", scan, "en", for_file=True)
    assert text.startswith("# Flight end to end - nominal\n\n*nominal: one recording joined from 2 files "
                           "(nominal_6dof.csv, nominal_nav.csv) · 0 – 240 s (4:00 min)*")
    assert "## The trajectory\n\n### The track\n\n[[trajectory | 3d]]" in text and "[[findings]]" not in text   # nothing to mark outside the app
    one = autoreport.ready_text("chain", dict(scan, files=[{"id": "a", "name": "nominal", "span": [5.0, 47.5]}]), "he")
    assert "*nominal: קובץ אחד · 5 – 47.5 ש' (42.5 ש')*" in one and "[[findings]]" in one


def test_how_to_reproduce_names_the_files_in_order():
    assert autoreport.check_args([{"name": "s03.csv"}, {"name": "s01.csv"}, {"name": "s10.csv"}, {"name": "s02 b.csv"}]) == 's01.csv "s02 b.csv" s03.csv s10.csv'
    assert autoreport.check_args([]) == "<files>"


def test_the_page_asks_the_server_for_the_ready_reports():
    from fastapi.testclient import TestClient
    from app.main import app
    r = TestClient(app).post("/api/report/ready", json={"scan": SCAN, "lang": "he", "choice": {"sweeps": ["t"]}, "notes": True})
    assert r.status_code == 200
    got = {x["id"]: x for x in r.json()["reports"]}
    assert list(got) == ["auto", "debrief", "compare", "sweeps"]
    assert got["auto"]["text"] == autoreport.ready_text("auto", SCAN, "he", {"sweeps": ["t"]}, True)


def test_for_a_file_nobody_writes_in_there_are_no_prompts_and_no_empty_conclusion():
    scan = {"files": [{"id": "a", "name": "a.csv"}], "pairs": [], "objects": [], "states": [], "tracks": 0}
    text = autoreport.auto_text(scan, "en", for_file=True)
    assert "Write " not in text and "Conclusion" not in text and "[[health | quiet]]" in text


def test_the_servers_words_are_the_pages():
    """app/report_words.py is written from the page's strings: `python tools/report_words.py` after changing one."""
    assert subprocess.run([sys.executable, os.path.join(ROOT, "tools", "report_words.py"), "--check"]).returncode == 0


@pytest.fixture()
def runs(tmp_path):
    """Six bench runs: in two of them the supply is low - and only there the temperature climbs."""
    paths = []
    t = np.arange(0, 20, 0.02)
    rng = np.random.default_rng(5)
    for k in range(6):
        low = k in (1, 4)
        supply = (22.0 if low else 28.0) + 0.1 * k + rng.normal(0, 0.02, len(t))
        temp = 40 + (30 if low else 6) * (1 - np.exp(-t / 6)) + rng.normal(0, 0.05, len(t))
        flow = 5 + 0.3 * np.sin(t + k) + rng.normal(0, 0.02, len(t))
        p = tmp_path / ("bench_%d.csv" % (k + 1))
        pd.DataFrame({"time": t, "Supply [V]": supply, "Temp [C]": temp, "Flow": flow}).to_csv(p, index=False)
        paths.append(str(p))
    return paths


def _open(paths):
    st = Store()
    return st, [st.open_file(p).id for p in paths]


def test_a_written_report_parts_plots_and_values_and_what_only_the_app_can_fill(runs):
    st, rids = _open(runs[:2])
    text = "# Bench\n\n[[overview | table]]\n\n[[plot Temp, Flow | 2..8]]\n\nPeak {{ max(Temp) :.1f }} C, `[[not this]]`\n\n[[notes]]\n\n[[plot Nope]]\n"
    body, items, problems = autoreport.prepare(st, text, rids, "en")
    assert [it["kind"] for it in items] == ["part", "plots", "value", "error", "error"]
    assert "`[[not this]]`" in body                                   # code is left as written
    assert items[1]["plots"][0]["range"] == [2.0, 8.0] and len(items[1]["plots"][0]["signals"]) == 4     # both files' lines
    assert items[2]["expr"] == "max(v0)" and items[2]["sources"] == [rids[0] + "/Temp [C]"] and items[2]["fmt"] == ".1f"
    assert "only the app fills it" in items[3]["error"] and "[[" not in items[3]["error"] and "Nope" in items[4]["error"] and len(problems) == 2


def test_a_signal_name_with_brackets_is_a_reference(runs):
    st, rids = _open(runs[:1])
    _body, items, _ = autoreport.prepare(st, "[[runs max VIBE[0].Clip > 3]] and [[tracking]] [[states]]", rids)
    assert [(it["part"], it["arg"]) for it in items] == [("runs", "max VIBE[0].Clip > 3"), ("tracking", ""), ("states", "")]


def test_the_automatic_report_of_several_runs_says_what_sets_the_different_ones_apart(runs, tmp_path):
    st, rids = _open(runs)
    out = str(tmp_path / "out" / "bench.html")
    res = autoreport.make(st, rids, out, lang="en")
    page = open(out, encoding="utf-8").read()
    assert res["report"] == out and res["parts"] >= 8 and not res["problems"]
    assert "The runs side by side" in page and "What sets the different runs apart" in page
    assert "Supply [V]" in page and "all below" in page               # the low supply is what the hot runs share
    assert "bench_2.csv, bench_5.csv" in page


def test_the_command_line_one_report_of_all_or_one_per_file_and_a_written_one(runs, tmp_path, capsys):
    from signalviewer.cli import main
    one = str(tmp_path / "all.html")
    assert main(["report", "--auto", *runs, "--out", one]) == 0 and os.path.getsize(one) > 10_000
    each = str(tmp_path / "each")
    assert main(["report", "--auto", *runs[:2], "--out", each, "--lang", "he"]) == 0
    # TM1: each report has its verdicts beside it
    assert sorted(os.listdir(each)) == ["bench_1.html", "bench_1.results.json", "bench_2.html", "bench_2.results.json"]
    doc = tmp_path / "mine.md"
    doc.write_text("# Mine\n\n[[runs max Temp > 60]]\n\nPeak {{ max(Temp) :.0f }}\n", encoding="utf-8")
    pdf = str(tmp_path / "mine.pdf")
    assert main(["report", "--doc", str(doc), *runs, "--out", pdf]) == 0
    with open(pdf, "rb") as f:
        assert f.read(5) == b"%PDF-"
    assert main(["report", *runs, "--out", each]) == 1                 # neither --template nor --auto / --doc: said
    assert main(["report", "--auto", str(tmp_path / "missing.csv"), "--out", str(tmp_path / "x.html")]) == 1
    # a notes file among the recordings (a wildcard over a folder): skipped by name, the report is of the rest
    notes = tmp_path / "README.md"
    notes.write_text("notes", encoding="utf-8")
    capsys.readouterr()
    rest = str(tmp_path / "rest.html")
    assert main(["report", "--runs", str(notes), *runs, "--out", rest]) == 0 and os.path.getsize(rest) > 10_000
    err = capsys.readouterr().err
    assert "skip %s" % notes in err and "%d files" % len(runs) in err
    assert main(["report", "--auto", str(notes), "--out", str(tmp_path / "y.html")]) == 1


def test_why_on_a_table_from_the_command_line(tmp_path, capsys):
    from signalviewer.cli import main
    rng = np.random.default_rng(1)
    n = 40
    wind = rng.uniform(0, 10, n)
    df = pd.DataFrame({"kp": rng.uniform(1, 2, n), "wind": wind, "site": np.where(wind > 7, "ridge", "field"),
                       "overshoot": np.where(wind > 7, 12.0, 2.0) + rng.normal(0, 0.3, n)})
    p = tmp_path / "table.csv"
    df.to_csv(p, index=False)
    assert main(["why", str(p), "--result", "overshoot"]) == 0
    out = capsys.readouterr().out
    assert "overshoot falls into two groups" in out and "| wind |" in out and "| site | ridge | field |" in out
    assert out.index("| wind |") < out.index("| kp |") if "| kp |" in out else True
    assert main(["why", str(p), "--result", "overshoot", "--rule", "> 5", "--json"]) == 0
    got = json.loads(capsys.readouterr().out)
    assert sum(1 for d in got["odd"] if d) == int((wind > 7).sum()) and got["found"][0]["name"] in ("wind", "site")
    assert main(["why", os.path.join(ROOT, "examples", "sweeps", "drone_tuning.csv"), "--result", "crashed", "--rule", "== 1"]) == 0
    out = capsys.readouterr().out                                      # a corner of the parameters: one value each, counted together
    assert "| kp_roll | 0.1 |" in out and "one value (20 % of the others have it)" in out
    assert "Together: every one of the different rows has kp_roll = 0.1, filter_hz = 40" in out and "only 5 of the other 806" in out
    assert main(["why", str(p), "--result", "nothing"]) == 2
    html = str(tmp_path / "why.html")
    assert main(["why", str(p), "--result", "overshoot", "--out", html]) == 0 and "wind" in open(html, encoding="utf-8").read()


def test_a_checks_file_made_for_other_recordings_is_no_requirements_section(tmp_path):
    """A checks.json beside other recordings: one it names no signal of gets no Requirements heading (it said
    "No checks file" under it); one it judges still does."""
    from app.reportparts import scan
    t = np.arange(0, 10, 0.1)
    pd.DataFrame({"time": t, "Altitude": t}).to_csv(tmp_path / "flight.csv", index=False)
    pd.DataFrame({"time": t, "Temp": t}).to_csv(tmp_path / "bench.csv", index=False)
    (tmp_path / "checks.json").write_text(json.dumps({"checks": [{"name": "Temp below 5", "signal": "Temp", "hi": 5}]}))
    st = Store()
    a, b = st.open_file(str(tmp_path / "flight.csv")).id, st.open_file(str(tmp_path / "bench.csv")).id
    assert scan(st, [a])["checks"] == 0 and "[[requirements" not in autoreport.auto_text(scan(st, [a]))
    assert scan(st, [b])["checks"] == 1 and "[[requirements | failures, plots]]" in autoreport.auto_text(scan(st, [b]))


def test_the_verdicts_picture_is_of_the_steps_own_window_and_a_pass_has_no_red_mark(tmp_path):
    """A servo's second step drew the first one's "final value" at 5 where it settled at 10; "✖ 0 failed" marked a passed report red."""
    from app.reportparts import expand_all
    for f, passed in (("simulation/servo_step.mat", False), ("run_012.csv", True)):
        st, ids = _open([os.path.join(ROOT, "examples", *f.split("/"))])
        it = [{"kind": "part", "part": "bottomline", "arg": "", "opts": [], "runs": ids}, {"kind": "part", "part": "method", "arg": "", "opts": [], "runs": ids}]
        md, extra = expand_all(st, "\u27e60\u27e7\n\n\u27e61\u27e7", it, "en", final=True)
        assert ("✖" in md.split("**Checked against")[0]) is not passed and ("✔ **PASS**" in md) is passed
        autoreport.make(st, ids, str(tmp_path / "r.html"))
        page = (tmp_path / "r.html").read_text(encoding="utf-8")
        heads = page.split("<summary>")[1:]
        assert any('class="sec-st"><span class="stw"><span class="st st-error"' in h.split("</summary>")[0] for h in heads) is not passed
        if not passed:
            # (LEAP C: the picture is the one Checks draws - its own target and window, on the signal)
            plot = next(x["plots"][0] for x in it if x.get("kind") == "plots" and x["plots"][0].get("answer"))
            level, _over, peak = plot["answer"]["marks"][0]["parts"]
            assert peak["from"] == pytest.approx(10, abs=0.1) and level["spans"][0][0] >= 1.0 and level["spans"][0][1] == pytest.approx(3.99) and plot["range"][1] <= 3.99


def test_a_small_file_has_no_empty_sections_in_the_automatic_report(tmp_path):
    """Nothing to check, no scenario, no moments: the headings were there over "Nothing to check" / "Nothing special"."""
    t = np.arange(0, 2, 0.1)
    p = tmp_path / "tiny.csv"
    pd.DataFrame({"t": t, "a": np.sin(t), "b": np.cos(t) * 3}).to_csv(p, index=False)
    out = tmp_path / "r.html"
    st, ids = _open([str(p)])
    autoreport.make(st, ids, str(out))
    html = out.read_text(encoding="utf-8")
    assert "The recording's statistics" in html and "Data quality" in html
    for gone in ("What the automatic checks found", "The scenario", "What happened", "Departures", "Nothing special found", "Nothing to check"):
        assert gone not in html, gone
    # a part written by hand still says it has nothing
    autoreport.make(st, ids, str(tmp_path / "w.html"), doc="# T\n\n## M\n\n[[moments]]\n")
    assert "Nothing special found" in (tmp_path / "w.html").read_text(encoding="utf-8")
