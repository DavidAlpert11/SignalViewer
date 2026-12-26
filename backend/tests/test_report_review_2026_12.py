"""The recordings' reports, read cold (review 2026-12-22): counts that match what is listed, one way of writing a
time and a unit, no heading over nothing, no editor syntax in a reader's text, Hebrew decided by keys and not by the
translated words."""
import re
import os

import numpy as np
import pandas as pd
import pytest

from signalviewer.cli import main

EX = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "examples"))
COPTER = os.path.join(EX, "copter_flight.bin")
UAV = [os.path.join(EX, "uav_flight.csv"), os.path.join(EX, "uav_flight_windy.csv")]
DEMO = os.path.join(EX, "report_demo")


def _auto(tmp_path, files, lang="en", name="r"):
    out = tmp_path / ("%s_%s.md" % (name, lang))
    assert main(["report", "--auto", *files, "--lang", lang, "--out", str(out)]) == 0
    return out.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def flight(tmp_path_factory):
    d = tmp_path_factory.mktemp("flight")
    return {lang: _auto(d, [COPTER], lang) for lang in ("en", "he")}


@pytest.fixture(scope="module")
def pair(tmp_path_factory):
    d = tmp_path_factory.mktemp("pair")
    return {lang: _auto(d, UAV, lang) for lang in ("en", "he")}


def _table_rows(md: str, after: str) -> int:
    """The body rows of the first table under the line that holds `after`."""
    lines = md.split("\n")
    i = next(k for k, ln in enumerate(lines) if after in ln)
    j = next(k for k in range(i, len(lines)) if lines[k].startswith("|---"))
    n = 0
    while j + 1 + n < len(lines) and lines[j + 1 + n].startswith("|"):
        n += 1
    return n


# 1 ------------------------------------------------------------------------------------------------------------------

def test_a_suggested_profiles_observations_are_counted_as_the_profiles_in_hebrew_too(flight):
    from app.reportparts_verdicts import W, _obs_src
    from svcore import verdicts as vd
    rows = [vd.row("a", vd.FAIL, run="r", source=vd.AUTO_SOURCE)] + [vd.row("b%d" % i, vd.FAIL, run="r", criterion="x ≤ 1", source="פרופיל drone v1, מוצע - תצפיות") for i in range(3)]
    assert _obs_src(W["en"], rows) == " (1 by the app's automatic check, 3 by the suggested profile's limits)"
    assert _obs_src(W["he"], rows) == " (1 בבדיקה האוטומטית של האפליקציה, 3 בגבולות הפרופיל המוצע)"
    assert "**Outside the suggested profile's limits**" in flight["en"] and "**מחוץ לגבולות הפרופיל המוצע**" in flight["he"]


def test_a_profiles_row_is_known_by_what_it_is_not_by_its_source_words():
    from svcore import verdicts as vd
    he = vd.row("|גלגול| לכל היותר 45 deg", vd.FAIL, run="a", criterion="ATT.Roll ∈ [-45, 45]", source="פרופיל drone v1, מוצע - תצפיות")
    auto = vd.row("Vibration above 30", vd.FAIL, run="a", source=vd.AUTO_SOURCE)
    assert vd.of_profile(he) and not vd.of_profile(auto)
    assert vd.of_profile(vd.row("x", vd.PASS, run="a", basis="profile", source="profile mine"))
    assert not vd.of_profile(vd.row("x", vd.PASS, run="a", basis="requirement", criterion="x ≤ 1", source="checks.json 1234"))
    # a campaign / comparison with nothing declared reads the suggested profile's rows - in any language
    assert vd._judged_rows([he, auto]) == [he]


# 2 ------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("lang,word", [("en", "commanded / measured pairs**"), ("he", "זוגות פקודה / ביצוע**")])
def test_tracking_counts_the_pairs_it_lists(flight, lang, word):
    md = flight[lang]
    line = next(ln for ln in md.split("\n") if word in ln)
    said = int(line.replace("*", "").split()[0])
    assert said == _table_rows(md, word) == 7              # the 8th pair is an exact copy: named apart, not counted


# 3 ------------------------------------------------------------------------------------------------------------------

def test_a_limit_left_is_said_with_the_reports_times_and_the_signals_unit(tmp_path):
    out = {}
    for lang, doc in (("en", "mission_report.md"), ("he", "mission_report.he.md")):
        o = tmp_path / ("demo_%s.md" % lang)
        assert main(["report", "--doc", os.path.join(DEMO, doc), os.path.join(DEMO, "mission_ref.csv"),
                     os.path.join(DEMO, "mission_gust.csv"), "--lang", lang, "--out", str(o)]) == 0
        out[lang] = o.read_text(encoding="utf-8")
    assert "70 times outside, first at 120.8 s; worst 1.76 deg above the upper limit at 121.1 s" in out["en"]
    assert "70 חריגות, הראשונה ב-120.8 ש'; החמורה 1.76 מעלות מעל הגבול העליון ב-121.1 ש'" in out["he"]
    assert "120.800" not in out["he"] and "121.100" not in out["he"]
    # 10: "not settled (1)" is explained once under the table that says it
    assert "| not settled (1) |" in out["en"] and out["en"].count("*not settled (n): n of the pair's steps had not settled") == 1
    assert "| לא התייצב (1) |" in out["he"] and out["he"].count("*לא התייצב (n): n מהמדרגות של הזוג לא התייצבו") == 1
    # 5: the list under the main table holds the ones NOT shown above
    assert "**The other differences** (" in out["en"] and "All differences" not in out["en"]
    assert "**שאר ההבדלים** (" in out["he"] and "כל ההבדלים" not in out["he"]
    # 6: one way to head a time column; the states' position is where the state began; a Hebrew word for the overshoot
    assert "| Finding | At (s) |" in out["en"] and "When [s]" not in out["en"]
    assert "| ממצא | בזמן (ש') |" in out["he"] and "מתי [s]" not in out["he"]
    assert "| Duration (s) | Where it began |" in out["en"] and "| משך (ש') | איפה התחיל |" in out["he"]
    assert "| מדרגות | חריגת יתר |" in out["he"] and "| Overshoot |" not in out["he"]


def test_the_checks_note_on_units_stays_in_the_english_sentence():
    from app.reportparts import _req_msg
    from app.reportparts_base import S
    r = {"status": "fail", "violations": 1, "first": 2.0, "worst": -0.5, "worstT": 2.25, "unit": "m/s/s",
         "message": "Acc: 1 time outside, first at 2 s; worst 0.5 below the lower limit at 2.25 s (Acc converted from g to m/s/s)"}
    assert _req_msg(S["en"], r) == "Acc: 1 time outside, first at 2 s; worst 0.5 m/s² below the lower limit at 2.25 s (Acc converted from g to m/s/s)"
    assert "החמורה 0.5 מ/ש² מתחת לגבול התחתון ב-2.25 ש'" in _req_msg(S["he"], r)


# 4, 8, 9 ------------------------------------------------------------------------------------------------------------

def test_two_runs_with_nothing_declared_have_no_heading_over_nothing(pair):
    en, he = pair["en"], pair["he"]
    assert "## What changed between the runs" not in en and "No check was judged" not in en
    assert "## מה השתנה בין הריצות" not in he and "אף בדיקה לא הוערכה" not in he
    for md in (en, he):
        assert "--profile" not in md.split("```")[0] and "[[profile" not in md      # no command line / markup for a reader
    # 9: ONE line says nothing was declared; no Results line and no Coverage table about verdicts that do not exist
    assert en.count("**No limit was given**") == 1 and "acceptable or not (no limit was given)" in en
    assert "## Results" not in en and "## Coverage" not in en and "| 0 | 0 | 0 | 0 |" not in en
    assert "No verdict was affected" not in en and "**Verdicts.**" not in en and "**Data quality gate.**" not in en
    # RP-1: both recordings usable - no Data quality table of two "usable" rows (the method's line says it)
    assert "## Data quality" not in en and "data quality: usable" in en and "**What can fail.**" in en and "## Differences between the files" in en
    # ... and a pair's first page says what changed (it said only "found nothing to judge")
    top = en.split("\n## ")[0]
    assert "**Between the files:** 9 of 9 signals differ beyond their own noise. The files differ most in 30.0 – 102.0 s; ATT.Yaw came first" in top
    assert "**בין הקבצים:** 9 מתוך 9 סיגנלים שונים מעבר לרעש של עצמם" in he.split("\n## ")[0]
    assert en.index("## Differences between the files") < en.index("### The scenario") < en.index("### The recording's statistics") < en.index("## How it was checked")
    assert "Fewer than two map objects" not in en and "## Navigation" not in en          # A1: one GPS per file is nothing to compare
    assert he.count("**לא הוגדר גבול**") == 1 and "## תוצאות" not in he and "## כיסוי" not in he and "**הכרעות.**" not in he
    # 8: each window names its file
    assert "uav_flight.csv: judged while airborne 29.6 – 575.3 s · uav_flight_windy.csv: judged while airborne 41.6 – 581.3 s" in en
    he = re.sub("[\u2066-\u2069]", "", he)                       # (as it is read: a file's name is held in its own direction)
    assert "uav_flight.csv: נשפט בזמן באוויר 29.6 – 575.3 ש' · uav_flight_windy.csv: נשפט בזמן באוויר 41.6 – 581.3 ש'" in he


def test_one_run_keeps_its_window_unnamed_and_the_opening_counts_the_observations(flight):
    en = flight["en"]
    top = en.split("## ")[0]
    how = en.split("## How it was checked")[1]
    assert "· judged while airborne " in how and "copter_flight.bin: judged" not in en and "judged while" not in top
    assert "looked at" not in top and "Observations (never a Fail)" not in top     # REP: a count of findings is not an answer
    # RP-1: no Results heading with nothing declared - what a suggested profile's limits saw is listed under Observations,
    # after the automatic check's own table (not the same three rows twice); the empty Coverage is not written
    obs = en.split("### What the automatic checks found")[1].split("\n### ")[0]
    assert "## Results" not in en and "**Outside the suggested profile's limits**" in obs
    assert obs.count("Vibration above 30 m/s²") == 1 and obs.count("· VibeZ |") == 1
    assert "## Coverage" not in en and "No declared criteria. Put a checks file" not in en


def test_parts_written_alone_still_say_their_one_line_and_campaign_has_no_markup(tmp_path):
    """Without [[bottomline]] above them nothing said it yet: each part keeps its italic line (never an empty section)."""
    doc = tmp_path / "doc.md"
    doc.write_text("# T\n\n## Results\n\n[[verdicts]]\n\n## Coverage\n\n[[coverage]]\n\n## Changed\n\n[[comparison]]\n", encoding="utf-8")
    out = tmp_path / "alone.md"
    assert main(["report", "--doc", str(doc), *UAV, "--out", str(out)]) == 0
    md = out.read_text(encoding="utf-8")
    assert "*No declared criteria. Put a checks file" in md and "*Nothing declared to cover" in md
    assert "*No check was judged in these runs: no checks file beside them and no profile with signals they hold.*" in md
    assert "[[profile" not in md and "--profile" not in md


def test_a_report_with_criteria_is_as_it_was(tmp_path):
    md = _auto(tmp_path, [os.path.join(EX, "homework", "step_measured.csv")])
    assert "✖ **FAIL** - 2 of 4 declared criteria failed." in md and "## Results" in md and "## Coverage" in md
    assert "**Verdicts.** ✔ pass" in md and "**Data quality gate.**" in md
    assert "## Data quality" not in md and "data quality: usable" in md          # RP-1: usable - said in one line, no table
    # RP-1: findings first, paperwork last
    order = ["## Results", "### The recording's statistics", "## Coverage", "## How to reproduce", "## How it was checked", "**Reviewed by:**"]
    assert [md.index(x) for x in order] == sorted(md.index(x) for x in order)
    assert "| step_measured.csv | 4 | 4 | 0 | 0 |" in md


# 6 ------------------------------------------------------------------------------------------------------------------

def test_the_coverage_window_is_written_in_the_reports_language(tmp_path):
    doc = tmp_path / "doc.md"
    doc.write_text("# T\n\n## C\n\n[[coverage]]\n", encoding="utf-8")
    out = {}
    for lang in ("en", "he"):
        o = tmp_path / ("cov_%s.md" % lang)
        assert main(["report", "--doc", str(doc), UAV[0], "--lang", lang, "--out", str(o)]) == 0
        out[lang] = o.read_text(encoding="utf-8")
    assert "| airborne 29.6 – 575.3 s |" in out["en"]
    assert "| באוויר 29.6 – 575.3 ש' |" in out["he"] and "575.3 s" not in out["he"]


# 7 ------------------------------------------------------------------------------------------------------------------

def test_the_chains_counts_say_one_in_the_singular():
    from app.reportparts_chain import why_text
    assert why_text("modeChains", {"n": 6, "k": 5, "c": 1}, "en") == "6 mode segments, 5 changes, 1 command chain"
    assert why_text("modeChains", {"n": 6, "k": 5, "c": 2}, "en") == "6 mode segments, 5 changes, 2 different command chains"
    assert why_text("modeChains", {"n": 6, "k": 5, "c": 1}, "he") == "6 קטעי מוד, 5 מעברים, שרשרת פקודה אחת"
    assert why_text("modeChains", {"n": 6, "k": 5, "c": 2}, "he") == "6 קטעי מוד, 5 מעברים, 2 שרשראות פקודה שונות"
    assert why_text("ctrlModes", {"n": 1, "modes": []}, "en").startswith("1 control mode:")
    assert why_text("ctrlModes", {"n": 2, "modes": []}, "en").startswith("2 control modes:")
    assert why_text("ctrlModes", {"n": 1, "modes": []}, "he").startswith("מוד בקרה אחד:")
    assert why_text("unitsOk", {"n": 1}, "en").startswith("1 pair of the same quantity agrees ")
    assert why_text("unitsOk", {"n": 3}, "en").startswith("3 pairs of the same quantity agree ")
    assert why_text("unitsOk", {"n": 1}, "he").startswith("זוג אחד של אותו גודל מסכים ")
    for code in ("modeChains", "ctrlModes", "unitsOk"):
        for lang in ("en", "he"):
            assert "(s)" not in why_text(code, {"n": 1, "k": 1, "c": 1, "modes": []}, lang)


def test_the_flights_chain_table_reads_without_bracketed_plurals(flight, tmp_path):
    doc = tmp_path / "doc.md"         # the whole table (the automatic report's glance names the sound elements in a line)
    doc.write_text("# T\n\n[[chain table]]\n", encoding="utf-8")
    full = {}
    for lang in ("en", "he"):
        assert main(["report", "--doc", str(doc), COPTER, "--lang", lang, "--out", str(tmp_path / ("c_%s.md" % lang))]) == 0
        full[lang] = (tmp_path / ("c_%s.md" % lang)).read_text(encoding="utf-8")
    assert "1 command chain |" in full["en"] and "1 control mode:" in full["en"]
    assert "chain(s)" not in full["en"] and "mode(s)" not in full["en"] and "pair(s)" not in full["en"]
    assert "שרשרת פקודה אחת |" in full["he"] and "1 שרשראות" not in full["he"] and "1 מודי בקרה" not in full["he"]
    # RP-1: at a glance - the rows are what is off, limited or partly checked; the sound elements in one line
    glance = flight["en"].split("## Which part is off")[1].split("\n### ")[0]
    assert "| ○ sound |" not in glance and "*Sound (10): " in glance and "Guidance · modes" in glance
    assert "| Control | RATE.R | ⚠ off |" in glance and "chain(s)" not in flight["en"]


# a window that is every run's is said once, unnamed -------------------------------------------------------------------

def test_two_runs_with_the_same_window_say_it_once(tmp_path):
    t = np.arange(0, 60, 0.02)
    alt = np.clip(np.minimum(t - 5, 55 - t), 0, 20) * 5.0
    files = []
    for name, k in (("a.csv", 1.0), ("b.csv", 1.0)):
        f = tmp_path / name
        pd.DataFrame({"time": t, "GPS.Alt [m]": alt * k, "GPS.Lat [deg]": 32 + t * 1e-5, "GPS.Lng [deg]": 34 + t * 1e-5}).to_csv(f, index=False)
        files.append(str(f))
    md = _auto(tmp_path, files, name="same")
    top = md.split("## ")[0]
    if "judged while" in top:                                 # a window was found: one, and no file named before it
        assert top.count("judged while") == 1 and "a.csv: judged" not in top
