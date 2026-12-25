"""The automatic report, second pass: counts that read right, no editing hints in a delivered file, one unit style, and the
other findings of the audit (autoreport2)."""
from app.reportparts_base import Part
from app.reportparts_chain import _table
from app.reportparts_health import sentence, _count
from app.report_words import WORDS


def test_a_count_of_one_reads_in_the_singular_in_both_languages():
    f = {"code": "stepResponse", "level": "ok", "vals": {"meas": "Alt", "n": 1, "os": 3, "settle": 2}}
    assert sentence(f, "en") == "Alt: 1 step – overshoot up to 3 %, settled within 2 s of the step (inside ±5 % of it)"
    assert "מדרגה אחת" in sentence(f, "he")
    f["vals"]["n"] = 4
    assert "4 steps" in sentence(f, "en") and "4 מדרגות" in sentence(f, "he")
    f = {"code": "logErrors", "level": "error", "vals": {"n": 1, "first": "x"}}
    assert sentence(f, "en") == "1 error in the log – first: x"
    f = {"code": "gpsFix", "level": "error", "vals": {"n": 1}}
    assert sentence(f, "en") == "GPS 3D fix lost once"
    assert _count(WORDS["en"], "healthProblems", 1) == "1 problem" and _count(WORDS["en"], "healthWarnings", 5) == "5 warnings"
    assert _count(WORDS["he"], "healthProblems", 1) == "בעיה אחת"


def _verdict(lang, bad, lim, dbt):
    p = Part(None, [], {}, lang)
    rows = [{"stage": "control", "label": "x", "status": s, "text": "t"} for s, n in (("error", bad), ("limit", lim), ("doubt", dbt)) for _ in range(n)]
    _table(p, {"table": rows, "statusWords": {"error": "e", "limit": "l", "doubt": "d", "ok": "o"}}, lang, "", False)
    return p.md[-1]


def test_the_chain_verdict_has_plurals():
    # TM (spec ★ A2): the chain's own bounds give observations - never "Verdict", never ✖
    assert _verdict("en", 1, 2, 0).startswith("**Observed: 1 off, 2 limitations, 0 doubtful**")
    assert _verdict("en", 6, 1, 1).startswith("**Observed: 6 off, 1 limitation, 1 doubtful**")
    assert "חריגה אחת, 2 מגבלות" in _verdict("he", 1, 2, 0)


# ---------------------------------------------------------------- editing hints: the preview keeps them, a delivered file has none
import io
import re
import numpy as np
import pandas as pd
import pytest

from app import autoreport
from app.reportparts import expand_all
from app.store import Store

HINTS = ("| top N", "| plots N", "[[runs max", "| ref NAME", "| ref שם", "ליותר")


@pytest.fixture()
def many(tmp_path):
    st, rids = Store(), []
    t = np.arange(0, 20, 0.05)
    rng = np.random.default_rng(3)
    for k in range(6):
        df = pd.DataFrame({"time": t, **{"s%d" % j: np.sin(t * (1 + j / 7) + k) + rng.normal(0, 0.01, len(t)) for j in range(90)}})
        p = tmp_path / ("run%d.csv" % k)
        df.to_csv(p, index=False)
        rids.append(st.open_file(str(p)).id)
    return st, rids


def _expand(st, rids, final, lang="en"):
    items = [{"kind": "part", "part": x, "arg": "", "opts": o, "runs": rids[:1] if x == "overview" else rids} for x, o in (("overview", ["top 10", "plots 2"]), ("runs", []))]
    return expand_all(st, "⟦0⟧\n\n⟦1⟧", items, lang, final)[0]


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_preview_keeps_the_editing_hints_and_a_final_part_has_none(many, lang):
    st, rids = many
    preview, final = _expand(st, rids, False, lang), _expand(st, rids, True, lang)
    assert "[[runs max" in preview and "| top N" in preview and "| plots N" in preview
    assert not any(h in final for h in HINTS), [h for h in HINTS if h in final]
    assert "{h}" not in final


def test_the_command_line_report_has_no_editing_hints(many, tmp_path):
    st, rids = many
    out = str(tmp_path / "r.html")
    autoreport.make(st, rids[:1], out, "html", "en", "light", None, "# R\n\n[[overview | top 10, plots 2]]")
    page = open(out, encoding="utf-8").read()
    assert "runs max" not in page and "top N" not in page and "plots N" not in page
    assert "more signals are not plotted here" in page          # the sentence stays, only its hint goes


def test_an_authors_hint_is_in_no_page_the_preview_neither(many):
    """The preview shows the page that will be sent: a manager read "choose another with | ref NAME" in it."""
    from app.reportdoc import build_doc_html
    st, rids = many
    req = {"text": "# R\n\n⟦0⟧", "lang": "en", "items": [{"kind": "part", "part": "overview", "arg": "", "opts": ["top 10", "plots 2"], "runs": rids[:1]}]}
    assert "| top N" not in build_doc_html(st, {**req, "preview": True})
    assert "| top N" not in build_doc_html(st, req)


# ---------------------------------------------------------------- several runs: title, legends, noise is not a difference
def test_compact_run_labels():
    from app.reportparts_base import short_names
    assert short_names(["X8-A_2026-09-02.bin", "X8-B_2026-10-17.bin"]) == ["A_2026-09-02", "B_2026-10-17"]
    assert short_names(["a.csv", "a.csv"]) == ["a.csv", "a.csv"]                # nothing to tell them apart: unchanged
    assert short_names(["only.csv"]) == ["only.csv"]


def test_the_title_names_the_count_and_the_ends_beyond_three_files():
    scan = lambda n: {"files": [{"id": str(i), "name": "f%d.csv" % i} for i in range(n)], "pairs": [], "objects": [], "states": [], "tracks": 0}
    assert autoreport.auto_text(scan(3), "en", "runs").startswith("# Runs review - f0.csv, f1.csv, f2.csv\n")
    assert autoreport.auto_text(scan(10), "en", "runs").startswith("# Runs review - 10 runs (f0.csv … f9.csv)\n")
    assert autoreport.auto_text(scan(10), "he", "runs").startswith("# סקירת ריצות - 10 ריצות (f0.csv … f9.csv)\n")


@pytest.fixture()
def noisy_runs(tmp_path):
    """Six runs of the same wobbling signal; the mean of S differs by a hair (a 'group' of three runs), Flat is equal."""
    st, rids = Store(), []
    t = np.arange(0, 20, 0.05)
    for k in range(6):
        pd.DataFrame({"time": t, "S": 10 * np.sin(t) + (0.01 if k < 3 else 0.0), "Flat": 1.0 + 0 * t}).to_csv(tmp_path / ("n%d.csv" % k), index=False)
        rids.append(st.open_file(str(tmp_path / ("n%d.csv" % k))).id)
    return st, rids


@pytest.mark.parametrize("lang,word", [("en", "No signal sets these runs apart"), ("he", "אין סיגנל שמייחד את הריצות האלה")])
def test_runs_why_does_not_name_a_difference_that_is_noise(noisy_runs, lang, word):
    st, rids = noisy_runs
    items = [{"kind": "part", "part": "runs", "arg": "why", "opts": [], "runs": rids}]
    out = expand_all(st, "⟦0⟧", items, lang, True)[0]
    assert word in out and "splits the runs most clearly" not in out


def test_the_legend_of_a_runs_plot_is_the_run_only(many):
    st, rids = many
    items = [{"kind": "part", "part": "runs", "arg": "", "opts": [], "runs": rids}]
    expand_all(st, "⟦0⟧", items, "en", True)
    labels = {s["label"] for it in items if it.get("kind") == "plots" for pl in it["plots"] for s in pl["signals"]}
    assert labels == {"run%d" % k for k in range(6)}, labels


# ---------------------------------------------------------------- Hebrew requirements table: one unit style
def test_the_hebrew_requirements_table_has_one_unit_style():
    import os
    demo = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "examples", "report_demo")
    st = Store()
    rid = st.open_file(os.path.join(demo, "mission_ref.csv")).id
    items = [{"kind": "part", "part": "requirements", "arg": "", "opts": [], "runs": [rid]}]
    out = expand_all(st, "⟦0⟧", items, "he", True)[0]
    table_rows = [ln for ln in out.split("\n") if ln.startswith("|")]
    assert table_rows and "נכשלה לראשונה (ש')" in table_rows[0]
    failed = next(ln for ln in table_rows if "✖" in ln).split("|")
    assert "ש'" in failed[3] and not re.search(r"\bs\b", failed[3]), failed          # the Measured cell, in the report's unit


# ---------------------------------------------------------------- overview of two files: one table with a column group per file
def test_two_files_with_the_same_signals_share_one_overview_table(tmp_path):
    st, rids = Store(), []
    t = np.arange(0, 10, 0.1)
    for tag, k in (("ref", 1.0), ("gust", 2.0)):
        pd.DataFrame({"time": t, "A": k * t, "B": np.cos(t)}).to_csv(tmp_path / (tag + ".csv"), index=False)
        rids.append(st.open_file(str(tmp_path / (tag + ".csv"))).id)
    items = [{"kind": "part", "part": "overview", "arg": "", "opts": ["table"], "runs": rids}]
    out = expand_all(st, "⟦0⟧", items, "en", True)[0]
    heads = [ln for ln in out.split("\n") if ln.startswith("| Signal")]
    # RP (1.58): the columns by the recordings' tags, as the app's legend says them, with a key under the table
    assert len(heads) == 1 and "Max · A" in heads[0] and "Max · B" in heads[0], out
    assert "**A** ref.csv · **B** gust.csv" in out
    assert out.count("| A |") == 1
    # a file with other signals: each keeps its own table
    pd.DataFrame({"time": t, "C": t}).to_csv(tmp_path / "other.csv", index=False)
    rids.append(st.open_file(str(tmp_path / "other.csv")).id)
    items = [{"kind": "part", "part": "overview", "arg": "", "opts": ["table"], "runs": rids}]
    out = expand_all(st, "⟦0⟧", items, "en", True)[0]
    assert len([ln for ln in out.split("\n") if ln.startswith("| Signal")]) == 3


# ---------------------------------------------------------------- a big log: constants take no plot, a free-text log is no scenario
def test_free_text_is_not_a_scenario():
    from svcore.overview import free_text
    assert free_text({str(i): "ArduCopter V4.6.2 (8b2c1d7e)" + str(i) for i in range(17)})
    assert not free_text({str(i): m for i, m in enumerate(["STABILIZE", "ALT_HOLD", "LOITER", "AUTO", "RTL", "LAND", "GUIDED", "BRAKE", "POSHOLD"])})
    assert not free_text({"0": "a long label but", "1": "only two of them"})


def test_a_constant_signal_takes_no_plot_and_is_marked_in_the_table(tmp_path):
    st = Store()
    t = np.arange(0, 10, 0.1)
    pd.DataFrame({"time": t, "Flat": 3.0 + 0 * t, "Wave": np.sin(t)}).to_csv(tmp_path / "c.csv", index=False)
    rid = st.open_file(str(tmp_path / "c.csv")).id
    items = [{"kind": "part", "part": "overview", "arg": "", "opts": [], "runs": [rid]}]
    out = expand_all(st, "⟦0⟧", items, "en", True)[0]
    assert "| Flat (constant) |" in out and "| Wave |" in out
    plotted = [s["id"] for it in items if it.get("kind") == "plots" for pl in it["plots"] for s in pl["signals"]]
    assert plotted == [rid + "/Wave"], plotted


def test_the_changes_line_says_how_many_more(tmp_path):
    st = Store()
    t = np.arange(0, 100, 0.1)
    pd.DataFrame({"time": t, "mode": (t // 10).astype(int) % 9 + np.where(t >= 50, 0, 0)}).to_csv(tmp_path / "m.csv", index=False)
    rid = st.open_file(str(tmp_path / "m.csv")).id
    items = [{"kind": "part", "part": "states", "arg": "mode", "opts": [], "runs": [rid]}]
    out = expand_all(st, "⟦0⟧", items, "en", True)[0]
    assert "Changes:" in out and ", and 3 more." in out, out
    he = expand_all(st, "⟦0⟧", [{"kind": "part", "part": "states", "arg": "mode", "opts": [], "runs": [rid]}], "he", True)[0]
    assert ", ועוד 3." in he, he


# ---------------------------------------------------------------- a column of no values: the loader leaves it out, the report says so
def test_a_column_with_no_values_is_named_in_the_overview(tmp_path):
    t = np.arange(0, 10, 0.1)
    path = tmp_path / "e.csv"
    pd.DataFrame({"t": t, "ok": np.sin(t), "nans": np.nan * t, "also": np.nan * t}).to_csv(path, index=False)
    for _ in range(2):                                   # the second open may come from the loader's cache: the record stays
        st = Store()
        rid = st.open_file(str(path)).id
        assert st.get(rid).load_report["skippedColumns"] == ["nans", "also"]
        items = [{"kind": "part", "part": "overview", "arg": "", "opts": ["table"], "runs": [rid]}]
        out = expand_all(st, "⟦0⟧", items, "en", True)[0]
        assert "2 columns have no values and are left out: nans, also." in out and "no missing values" not in out
    he = expand_all(st, "⟦0⟧", [{"kind": "part", "part": "overview", "arg": "", "opts": ["table"], "runs": [rid]}], "he", True)[0]
    assert "2 עמודות ללא ערכים הושמטו: nans, also." in he


# ---------------------------------------------------------------- the automatic check says how many more it found
def test_the_check_says_how_many_more_oscillations(tmp_path):
    from app.reportparts_health import findings
    t = np.arange(0, 60, 0.05)
    pd.DataFrame({"t": t, **{"s%d" % j: (1 + j) * np.sin(2 * np.pi * 0.5 * t) for j in range(9)}}).to_csv(tmp_path / "o.csv", index=False)
    st = Store()
    rid = st.open_file(str(tmp_path / "o.csv")).id
    found = findings(st, rid)["findings"]
    osc = [f for f in found if f["code"] == "oscillation"]
    more = [f for f in found if f["code"] == "oscillationMore"]
    assert len(osc) == 5 and len(more) == 1 and more[0]["vals"]["n"] == 4, [f["code"] for f in found]
    assert sentence(more[0], "en").startswith("4 more signals oscillate too: ")
    assert sentence({**more[0], "vals": {"n": 1, "list": "s8"}}, "en") == "1 more signal oscillates too: s8"
    assert sentence(more[0], "he").startswith("עוד 4 סיגנלים מתנדנדים: ")


# ---------------------------------------------------------------- the trajectory's speed is the track's, and says so
@pytest.mark.parametrize("lang,word", [("en", "Fastest (from the positions)"), ("he", "המהירות הגבוהה ביותר (מחושבת מהמיקומים)")])
def test_the_trajectory_says_its_speed_comes_from_the_positions(lang, word):
    import os
    st = Store()
    rid = st.open_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "examples", "uav_flight.csv")).id
    items = [{"kind": "part", "part": "trajectory", "arg": "", "opts": ["table"], "runs": [rid]}]
    out = expand_all(st, "⟦0⟧", items, lang, True)[0]
    assert word in out and "(ground speed)" not in out


# ---------------------------------------------------------------- a time plot in a picture says its unit
@pytest.mark.parametrize("lang,label", [("en", "Time [s]"), ("he", "זמן [ש']")])
def test_a_time_plot_in_a_picture_has_the_time_unit(tmp_path, lang, label):
    from app import report as R
    st = Store()
    t = np.arange(0, 10, 0.1)
    pd.DataFrame({"time": t, "A": np.sin(t)}).to_csv(tmp_path / "x.csv", index=False)
    rid = st.open_file(str(tmp_path / "x.csv")).id
    spec = {"title": "A", "mode": "time", "lang": lang, "signals": [{"id": rid + "/A", "label": "A", "color": "#000", "width": 1.5, "scale": 1, "offset": 0, "state": False, "tOffset": 0}]}
    fig = R.render_figure(R.plot_data(st, spec, for_html=False))
    texts = [ax.get_xlabel() for ax in fig.axes]
    want = R._bidi(label)               # an older matplotlib (no libraqm, Python 3.9) gets the Hebrew already reordered
    assert len(texts) == 1 and want.replace("[", "").replace("]", "") in texts[0].replace("[", "").replace("]", ""), texts


def test_a_hebrew_caption_keeps_its_number_apart_from_the_word():
    from app.reportparts import _req_msg
    from app.reportparts_base import S
    r = {"status": "fail", "violations": 1, "first": 412.0, "worst": 5.0, "worstT": 412.0, "message": "Pressure [bar]: 1 time outside, first at 412.000 s; worst 5 above hi at 412.000 s"}
    msg = _req_msg(S["he"], r)
    assert "1 חריגה," in msg and "1time" not in msg and not re.search(r"\d[א-ת]", msg), msg
    assert "30 חריגות," in _req_msg(S["he"], {**r, "violations": 30, "message": r["message"].replace("1 time", "30 times")})


@pytest.mark.parametrize("with_values", [False, True])
def test_state_names_on_a_picture_never_overlap(tmp_path, with_values):
    """A5 (review of 1.51.0): "ALT_HOLD" was drawn under "LOITER" (12 s apart on a 220 s plot). Each name stays over its
    own stretch - cut with "…" or left out; the band above a plot of values (`with_values`) the same."""
    from app import report as R
    st = Store()
    t = np.arange(0, 220, 0.1)
    mode = np.select([t < 34, t < 46, t < 60, t < 177], [0, 2, 5, 3], 6)
    pd.DataFrame({"time": t, "Mode": mode, "Alt": np.sin(t / 9)}).to_csv(tmp_path / "m.csv", index=False)
    rid = st.open_file(str(tmp_path / "m.csv")).id
    names = {0: "STABILIZE", 2: "ALT_HOLD", 5: "LOITER", 3: "AUTO", 6: "RTL"}
    sig = lambda n, state: {"id": f"{rid}/{n}", "label": n, "color": "#3d8bfd", "width": 1.5, "scale": 1, "offset": 0,   # noqa: E731
                            "state": state, "tOffset": 0}
    pdata = R.plot_data(st, {"title": "M", "mode": "time", "lang": "en",
                             "signals": [sig("Mode", True)] + ([sig("Alt", False)] if with_values else [])}, for_html=False)
    for p in pdata["signals"][0]["states"]:
        p[1] = names[int(p[2])]
    fig = R.render_figure(pdata, "light", size=(7.2, 3.4), dpi=110)
    fig.savefig(io.BytesIO(), format="png")                 # drawn: each name fitted in the final layout
    r = fig.canvas.get_renderer()
    drawn = [a for a in fig.axes[0].texts if a.get_text() and a.get_window_extent(r).width > 0]
    texts = [a.get_text() for a in drawn]
    loiter = [x for x in texts if x == "LOITER" or (x.endswith("…") and len(x) >= 4 and "LOITER".startswith(x[:-1]))]
    assert "STABILIZE" in texts and loiter, texts           # cut where its font ends: "LOI…" here, "LOIT…" on CI
    assert any(x.endswith("…") for x in texts) or "ALT_HOLD" not in texts, texts
    boxes = sorted((a.get_window_extent(r).x0, a.get_window_extent(r).x1) for a in drawn)
    assert all(b[0] >= a[1] - 0.5 for a, b in zip(boxes, boxes[1:])), (texts, boxes)


def test_a_requirement_is_said_in_hebrew_in_a_hebrew_report():
    """Lecturer review 3.6: the requirements' sentences (English in svcore/requirements.py) are said again in the
    report's language; a sentence it has no words for stays as written."""
    import numpy as np
    from app.reportparts import _req_say
    from app.reportparts_base import S
    from svcore import requirements as req
    t = np.linspace(0, 6, 601)
    y = 1 - np.exp(-3 * t) * np.cos(5 * t)
    for v in (req.overshoot(t, y, 1, 10), req.settle(t, y, 1, 0.02, 3), req.rise(t, y, 1, 0.5),
              req.sserror(t, y, 1, 0.1, 1), req.rate(t, y, 50), req.rise(t, y * 0.5, 1, 0.5)):
        he = _req_say(S["he"], "Pos: " + v["message"])
        assert he.startswith("Pos: ") and not any(w in he for w in ("settles", "overshoot ", "rise time", "error", "change", "reaches"))
    assert "יותר מ־" in _req_say(S["he"], "Pos: " + req.overshoot(t, y, 1, 10)["message"])
    assert "(\u206610 → 90%\u2069)" in _req_say(S["he"], "Pos: " + req.rise(t, y, 1, 0.5)["message"])   # not "(90% → 10)" in RTL
    assert _req_say(S["en"], "Pos: x") == "Pos: x" and _req_say(S["he"], "Pos: something new") == "Pos: something new"


def test_the_requirements_intro_counts_one_run_in_hebrew():
    from app.reportparts import _count
    from app.reportparts_base import S
    s = S["he"]["req_intro"].format(n=2, file="checks.json", runs=_count(S["he"], "n_runs", 1), ok=0, bad=2)
    assert "ריצה אחת:" in s and "ריצה אחת ריצות" not in s
