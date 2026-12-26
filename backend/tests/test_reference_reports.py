"""TM sign-off (spec ★ D): the reference reports the five reviewers signed are tested - the build fails on an exponent
in a report (A9), an inconclusive check counted as met (A1), a channel written only on change read as a gap (A5), or
a model-against-test failure off the test's own clock (A3)."""
import os
import re

import pytest

from signalviewer.cli import main

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples")
EXPONENT = re.compile(r"(?<![\w.])-?\d+(\.\d+)?e[-+]\d{1,3}\b")
CASES = {
    "copter": ["copter_flight.bin"],
    "pump": ["bench/pump_run_08.parquet"],
    "svf": ["sim_vs_flight/sim_attitude_doublets.mat", "sim_vs_flight/flight_attitude_doublets.bin"],
    "step": ["homework/step_measured.csv"],
}


@pytest.fixture(scope="module")
def reports(tmp_path_factory):
    d = tmp_path_factory.mktemp("ref")
    out = {}
    for k, files in CASES.items():
        md = d / (k + ".md")
        assert main(["report", "--auto", *[os.path.join(EX, f) for f in files], "--out", str(md)]) == 0
        out[k] = md.read_text(encoding="utf-8")
    return out


def test_no_exponent_in_any_reference_report(reports):
    for k, md in reports.items():
        text = re.sub(r"```.*?```", "", md, flags=re.S)          # a command line may hold anything
        bad = [m.group(0) for m in EXPONENT.finditer(text)]
        assert not bad, (k, bad[:5])


def test_an_inconclusive_check_is_never_met(reports):
    top = reports["pump"].split("\n## ")[0]
    # the verdict is the first thing said, whole ("2 of 5 failed" alone reads as three that passed), then which; what else departs after it
    lines = [ln for ln in top.split("\n") if ln.strip()]
    assert lines[1].startswith("*Automatic - not reviewed* · ") and lines[2] == "✖ **FAIL** - 2 of 5 declared criteria failed, 3 could not be judged."
    assert "No limit was given" not in top and top.index("**Failed:**") < top.index("- ✖ Flow at least 115 l/min") < top.index("**What else stands out:**")
    assert "Motor temperature" in top[top.index("**Failed:**"):top.index("**What else stands out:**")]          # both that failed are named
    assert "✔ 0 passed · ✖ 2 failed · ? 3 inconclusive" in top and "Requirements met **0 / 5 (3 inconclusive)**" in top


def test_a_model_against_its_test_is_on_one_clock(reports):
    top = reports["svf"].split("\n## ")[0]
    # MODE.Rsn, written on change, is not a gap (RP-1: said with the method, at the end; no Data quality section)
    assert "data quality: usable" in reports["svf"].split("## How it was checked")[1] and "## Data quality" not in reports["svf"]
    # the failure's line names the flight, when it was worst and from when to when it was outside, all on the flight's own
    # clock (it runs 95 - 200 s; the model's starts at 0)
    m = re.search(r"✖ flight_attitude_doublets\.bin · .+? at ([\d.]+) s · outside ([\d.]+) – ([\d.]+) s", top)
    assert m and 95 <= float(m.group(2)) <= float(m.group(1)) <= float(m.group(3)) <= 200, top
    assert "Differences between the files" not in reports["svf"]


def test_a_persons_own_navigation_limit_is_named_with_the_rule():
    from app.reportparts_method import _own_nav
    from svcore import chain as ch
    assert _own_nav(dict(ch.DEFAULTS), "en") == ""
    said = _own_nav({**ch.DEFAULTS, "navErr": 5.0}, "en")
    assert "your own limits" in said and "5 m" in said
