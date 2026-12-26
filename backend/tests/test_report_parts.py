"""RE2: the report's ready-made parts - each finds its signals by name, computes on every sample, and writes Markdown
that the page, the PDF and Word draw like any other text. The numbers are checked on signals whose answers are
known; the demo recordings (examples/report_demo) are checked end to end."""
import json
import os
import re

import numpy as np
import pandas as pd
import pytest

from app.reportdoc import build_doc_docx, build_doc_html, build_doc_pdf, resolve
from app.reportparts import expand_all, options, PartError, scan
from app.store import Store
from svcore import reportparts as rp

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.join(HERE, "..", "..", "examples", "report_demo")


def test_the_shared_pair_cases():
    cases = json.load(open(os.path.join(HERE, "data", "setpoint_cases.json"), encoding="utf-8"))["cases"]
    for c in cases:
        got = [[p["setpoint"][2:], p["measured"][2:]] for p in rp.setpoint_pairs(["a/" + n for n in c["names"]])]
        assert got == c["pairs"], c["why"]
    assert rp.setpoint_pairs(["a/ATT.DesRoll", "b/ATT.Roll"]) == []          # never across files


def test_tracking_a_known_step_response():
    # a first-order follower (tau 0.5 s) of a 0 -> 10 step at 5 s, delayed by 0.2 s: no overshoot, settles in about
    # 3 tau = 1.5 s (5 %) after the delay; the error's largest is the step itself, at the step
    t = np.arange(0, 20, 0.001)
    cmd = np.where(t >= 5, 10.0, 0.0)
    y = np.where(t >= 5.2, 10 * (1 - np.exp(-(t - 5.2) / 0.5)), 0.0)
    r = rp.tracking((t, cmd), (t, y), "x", tol=1.0)
    assert r["steps"] == 1 and r["overshoot"] == pytest.approx(0, abs=0.01)
    assert r["settling"] == pytest.approx(0.2 + 0.5 * np.log(20), abs=0.02)
    assert r["max"] == pytest.approx(10, abs=0.01) and r["tmax"] == pytest.approx(5.0, abs=0.002)
    assert r["outside"] == pytest.approx((0.2 + 0.5 * np.log(10)) / 20 * 100, abs=0.05)
    # an overshoot of 20 %: a second-order response, zeta from 20 % = exp(-pi z / sqrt(1 - z^2))
    z = -np.log(0.2) / np.sqrt(np.pi ** 2 + np.log(0.2) ** 2)
    wn = 4.0
    wd = wn * np.sqrt(1 - z * z)
    s = np.clip(t - 5, 0, None)
    y2 = np.where(t >= 5, 10 * (1 - np.exp(-z * wn * s) * (np.cos(wd * s) + z / np.sqrt(1 - z * z) * np.sin(wd * s))), 0.0)
    assert rp.tracking((t, cmd), (t, y2), "x")["overshoot"] == pytest.approx(20, abs=0.3)


def test_the_needle_is_the_reported_maximum():
    # one sample in two million: the error's maximum, never a thinned line's
    t = np.arange(2_000_000) * 0.001
    cmd = np.sin(t / 50)
    y = cmd.copy()
    y[1_234_567] += 42.0
    r = rp.tracking((t, cmd), (t, y), "x")
    assert r["max"] == pytest.approx(42.0) and r["tmax"] == pytest.approx(1234.567)


def test_a_difference_in_one_region_is_found_there():
    t = np.arange(0, 100, 0.01)
    a = np.sin(t / 3)
    b = a.copy()
    m = (t >= 40) & (t < 50)
    b[m] += 0.5 * np.sin((t[m] - 40) / 10 * np.pi)
    d = rp.difference((t, a), (t, b), "x")
    assert d["region"][0] == pytest.approx(40, abs=2) and d["region"][1] == pytest.approx(50, abs=2)
    assert d["first"] == pytest.approx(40, abs=1.0)
    assert d["peak"] > 4 * d["overall"]                       # mostly the same, one region different
    assert rp.level(d) == "large"
    same = rp.difference((t, a), (t, a + 1e-6), "x")
    assert rp.level(same) == "same" and same["first"] is None
    reg = rp.region([dict(d, name="x")])
    assert reg["a"] == pytest.approx(40, abs=3) and reg["b"] == pytest.approx(50, abs=3) and reg["firstName"] == "x"


def test_options_are_checked():
    assert options("tracking", ["top 3", "tol 2", "outside 1%", "skip yaw", "table"]) == {"top": 3, "tol": 2.0, "outside": 0.01, "skip": ["yaw"], "table": True}
    assert options("navigation", ["ref GPS", "position"]) == {"ref": "GPS", "what": ["position"]}
    with pytest.raises(PartError):
        options("tracking", ["bogus"])


@pytest.fixture(scope="module")
def demo():
    s = Store()
    a = s.open_file(os.path.join(DEMO, "mission_ref.csv")).id
    b = s.open_file(os.path.join(DEMO, "mission_gust.csv")).id
    return s, a, b


def parts(s, runs, *names, lang="en", opts=None):
    items = [{"kind": "part", "part": n, "arg": "", "opts": (opts or {}).get(n, []), "runs": runs} for n in names]
    text = "\n\n".join("⟦%d⟧" % k for k in range(len(items)))
    out, extra = expand_all(s, text, items, lang)
    return out, items, extra


def test_the_demo_is_found(demo):
    s, a, b = demo
    sc = scan(s, [a])
    assert {(p["setpoint"], p["measured"]) for p in sc["pairs"]} == {
        ("ctrl.alt_cmd [m]", "ctrl.alt [m]"), ("ctrl.speed_cmd [m/s]", "ctrl.speed [m/s]"),
        ("ctrl.roll_cmd [deg]", "ctrl.roll [deg]"), ("ctrl.pitch_cmd [deg]", "ctrl.pitch [deg]")}
    assert {o["name"] for o in sc["objects"]} == {"sim", "nav", "gps"} and sc["reference"] == "sim"
    assert [x["name"] for x in sc["states"]][0] == "mission.phase"


def test_the_demo_differences_point_at_the_gust(demo):
    s, a, b = demo
    md, items, _ = parts(s, [a, b], "differences")
    assert "The central region of the change: 14" in md                # 140-171 s: the gust and the lost receiver
    assert "ctrl.roll, nav.att.roll, sim.att.roll came first, together, at 140.1 s" in md      # the gust began at 140 s
    assert "gps.status - mission_ref.csv: OK; mission_gust.csv: OK → LOST → OK" in md
    plots = [it for it in items if it.get("kind") == "plots"]
    zoom = [p["plots"][0] for p in plots if p["plots"][0].get("range")]
    assert zoom and all(140 - 30 <= p["range"][0] and p["range"][1] <= 171 + 30 for p in zoom)


def test_the_demo_parts_in_hebrew_and_the_summary_first(demo):
    s, a, b = demo
    md, items, _ = parts(s, [a, b], "summary", "tracking", "navigation", "states", "trajectory", "moments", "differences", lang="he")
    assert md.index("על מה להסתכל") < md.index("זוגות פקודה / ביצוע")
    seen = re.sub("[\u2066-\u2069]", "", md)                       # (as it is read: a file's name is held in its own direction)
    assert "| mission_gust.csv | ctrl.roll_cmd | ctrl.roll |" in seen and "שגיאות ניווט מול mission_ref.csv: sim" in seen
    assert "TAKEOFF" in md and "gps.status: \u2066OK → LOST\u2069" in md   # the moments: a state change, read left to right
    assert not [it for it in items if it.get("kind") == "error"]


def test_the_chain_without_stages_has_no_stray_asterisks(demo):
    from app.reportparts_chain import H
    for lang in ("en", "he"):
        assert "*" not in H[lang]["none"]


def test_a_part_that_finds_nothing_says_so_and_a_bad_option_says_why(demo):
    s, a, b = demo
    md, items, _ = parts(s, [a], "differences")
    assert "One file is open" in md
    md, items, _ = parts(s, [a], "tracking", opts={"tracking": ["bogus"]})
    assert items[0]["kind"] == "error" and '"bogus"' in items[0]["error"] and "top N" in items[0]["error"]
    md, items, _ = parts(s, [a], "tracking", opts={"tracking": ["tol xx"]})
    assert items[0]["kind"] == "error" and "needs a number" in items[0]["error"] and "tol 2" in items[0]["error"]
    md, items, _ = parts(s, [a], "navigation", opts={"navigation": ["ref nothing"]})
    assert items[0]["kind"] == "error" and "nothing" in items[0]["error"]


def test_the_parts_go_into_every_format(demo, tmp_path):
    s, a, b = demo
    items = [{"kind": "part", "part": n, "arg": "", "opts": [], "runs": [a, b]} for n in ("summary", "tracking", "differences")]
    req = {"text": "# Demo\n\n⟦0⟧\n\n## Tracking\n\n⟦1⟧\n\n## Files\n\n⟦2⟧", "items": items, "lang": "en"}
    page = build_doc_html(s, dict(req))
    assert "What to look at" in page and "The central region of the change" in page and page.count('class="plot') >= 3
    build_doc_pdf(s, dict(req), str(tmp_path / "r.pdf"))
    build_doc_docx(s, dict(req), str(tmp_path / "r.docx"))
    assert (tmp_path / "r.pdf").stat().st_size > 20000 and (tmp_path / "r.docx").stat().st_size > 20000


def test_a_picture_kept_in_the_session(demo, tmp_path):
    import base64
    import io
    import zipfile
    from PIL import Image
    s, a, b = demo
    buf = io.BytesIO()
    Image.new("RGB", (40, 20), (200, 30, 30)).save(buf, "PNG")
    data = base64.b64encode(buf.getvalue()).decode()
    req = {"text": "# Pictures\n\n![the rig](asset:ab12)\n\nafter", "items": [], "lang": "en",
           "assets": {"ab12": {"name": "rig", "mime": "image/png", "data": data, "w": 40, "h": 20}}}
    assert "data:image/png;base64," + data[:20] in build_doc_html(s, dict(req))
    build_doc_docx(s, dict(req), str(tmp_path / "p.docx"))
    with zipfile.ZipFile(tmp_path / "p.docx") as z:
        assert any(n.startswith("word/media/") for n in z.namelist())
    build_doc_pdf(s, dict(req), str(tmp_path / "p.pdf"))
    assert (tmp_path / "p.pdf").stat().st_size > 1000


def test_a_long_appendix_table_goes_on_over_pages(tmp_path):
    s = Store()
    req = {"text": "# Long\n\n" + "| a | b |\n|---|---|\n" + "\n".join("| %d | x |" % i for i in range(150)), "items": [], "lang": "en"}
    build_doc_pdf(s, req, str(tmp_path / "long.pdf"))
    from pypdf import PdfReader
    assert len(PdfReader(str(tmp_path / "long.pdf")).pages) >= 3


def test_the_overview_fits_any_recording(tmp_path):
    # not a flight log: a bench run with a needle, missing values and a text state - the overview finds them all
    t = np.arange(0, 100, 0.01)
    pressure = np.sin(t)
    pressure[7777] = 99.0
    temp = 20 + t / 10
    temp[100:150] = np.nan
    pd.DataFrame({"Time": t, "Pressure": pressure, "Temp": temp, "Valve": np.where(t < 50, "OPEN", "SHUT")}).to_csv(tmp_path / "bench.csv", index=False)
    s = Store()
    rid = s.open_file(str(tmp_path / "bench.csv")).id
    md, items, _ = parts(s, [rid], "overview", "summary")
    assert "**bench.csv** - 3 signals" in md and "about 100 samples a second" in md
    assert "| Pressure | -1 | 99 |" in md and "| 77.8 |" in md                 # the needle, on every sample
    assert "Temp (missing values)" in md and "Valve (2)" in md
    assert "Samples: 30,000 read; every number in this report uses all of them" in md   # OR-N8: nothing sampled
    assert "data-quality problems" in md                                     # in What to look at
    assert sum(1 for it in items if it.get("kind") == "plots") == 2         # Pressure and Temp, one plot each


def test_what_to_look_at_puts_a_flag_before_changes_of_state(tmp_path):
    # review 2026-11-25 (C11): a log's boot messages (changes of a text state) filled What to look at, ahead of the
    # recording's own flags; a change of state is a moment, a signal flat at its limit is something to look at
    t = np.arange(0, 60, 0.01)
    motor = 1500 + 300 * np.sin(t)
    motor[2000:2600] = 2000.0                                                   # flat at its limit for 6 s
    msgs = np.array(["boot %d" % min(int(x // 5), 9) for x in t])            # ten changes of a text state
    pd.DataFrame({"Time": t, "Motor": motor, "Message": msgs}).to_csv(tmp_path / "run.csv", index=False)
    s = Store()
    rid = s.open_file(str(tmp_path / "run.csv")).id
    md, _, _ = parts(s, [rid], "moments", "summary")
    look = md[md.index("What to look at"):].split("\n\n")[1]
    assert "Motor" in look.splitlines()[0]                                     # the flag first
    assert "boot" not in look                                                  # the changes of state: not "to look at"
    assert "boot 3" in md                                                      # but still moments in the table


SIM = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "simulation")


def test_the_requirements_part_judges_each_run_against_its_checks_file(tmp_path):
    """CC15: [[requirements]] - the servo against servo_step.checks.json (one run: a row per requirement, a verdict),
    several Monte-Carlo runs against their folder's checks.json (a column per run), the same verdicts as Checks;
    a file with no checks file says so in one line."""
    from app.checks import load_checks, run_checks
    s = Store()
    servo = s.open_file(os.path.join(SIM, "servo_step.mat")).id
    md, items, _ = parts(s, [servo], "requirements")
    want = run_checks(os.path.join(SIM, "servo_step.mat"), load_checks(os.path.join(SIM, "servo_step.checks.json")), s, servo)["results"]
    for r in want:
        assert r["name"] in md
    bad = [r for r in want if r["status"] == "fail"]
    assert ("✖ %d requirement" % len(bad) if bad else "every requirement is met") in md
    assert sum(1 for it in items if it.get("kind") == "plots") == min(len(bad), 4)     # a plot per failure
    mc = os.path.join(SIM, "montecarlo")
    rids = [s.open_file(os.path.join(mc, f)).id for f in sorted(f for f in os.listdir(mc) if f.endswith(".csv"))[:3]]
    md, items, _ = parts(s, rids, "requirements", opts={"requirements": ["table"]})
    assert "of 3 runs meet every requirement" in md
    head = next(line for line in md.splitlines() if line.startswith("| Requirement"))
    assert head.count("|") == 3 + 2                                   # the requirement and a column per run
    assert not any(it.get("kind") == "plots" for it in items)         # table only
    plain = tmp_path / "plain.csv"
    plain.write_bytes(b"Time,x\n0,1\n1,2\n")
    md, _, _ = parts(s, [s.open_file(str(plain)).id], "requirements")
    assert "No checks file" in md
    md, _, _ = parts(s, [servo], "requirements", lang="he")
    assert "דרישות" in md
    assert "חריגה לכל היותר 8 %" in md and "Overshoot at most 8 %" not in md     # FI 13: the file's Hebrew names
    assert scan(s, [servo])["checks"] == 1


def test_the_differences_top_and_tolerance_are_the_users(demo):
    """TR18: `top N` and `small X%` (the Report's library writes them from Settings): the tolerance is a share of how
    much each signal moves - raised, more signals are "the same"; above 10 % nothing under it is "large"."""
    import re
    s, a, b = demo
    count = lambda md: tuple(float(x) for x in re.search(r"under ([\d.]+) % .*: (\d+) the same, (\d+) with small differences, \*\*(\d+) with large", md).groups())
    md, items, _ = parts(s, [a, b], "differences")
    assert "By your limits" not in md and re.search(r"\*\*\d+ beyond their own noise\*\*", md)      # none given: each signal's own noise decides
    md1, _, _ = parts(s, [a, b], "differences", opts={"differences": ["small 2%"]})
    tol, same, small, large = count(md1)
    assert tol == 2
    md2, _, _ = parts(s, [a, b], "differences", opts={"differences": ["small 30%", "top 2"]})
    tol2, same2, small2, large2 = count(md2)
    assert tol2 == 30
    assert same2 > same and small2 == 0 and same2 + large2 == same + small + large
    _, items3, _ = parts(s, [a, b], "differences", opts={"differences": ["top 2"]})
    zooms = lambda its: sum(1 for it in its if it.get("kind") == "plots" and it["plots"][0].get("range"))
    assert zooms(items3) == 2 < zooms(items)                             # each top signal zoomed on its region
    _, items4, _ = parts(s, [a, b], "differences", lang="he", opts={"differences": ["base nothing"]})
    assert items4[0]["kind"] == "error" and items4[0]["error"].startswith("אין קובץ פתוח בשם כמו")   # said in Hebrew too


# ------------------------------------------------------------------------------------------------ 1.50: any recording

def _bench(tmp_path):
    """A bench run with nothing of a flight in it: a phase, two temperatures of one unit, a pressure, a counter."""
    n = 3000
    t = np.arange(n) * 0.1
    phase = np.where(t < 60, "IDLE", np.where(t < 200, "RUN", "STOP"))
    df = pd.DataFrame({"time": t, "Phase": phase, "sys.mode": np.where(t < 60, 0, np.where(t < 200, 1, 2)),
                       "Inlet [degC]": 20 + 0.01 * t, "Outlet [degC]": 22 + 0.012 * t,
                       "Pressure [bar]": np.where(t < 60, 1.0, np.where(t < 200, 5.0, 2.0)), "Flow": np.sin(t / 7.0), "seq": np.arange(n)})
    f = tmp_path / "bench.csv"
    df.to_csv(f, index=False)
    s = Store()
    return s, s.open_file(str(f)).id


def test_a_signals_mean_in_each_state_weighted_by_time():
    tl = [{"a": 0.0, "b": 10.0, "label": "A"}, {"a": 10.0, "b": 20.0, "label": "B"}, {"a": 20.0, "b": 30.0, "label": "A"}]
    # A is sampled ten times denser in its first stretch than in its last: the mean counts time, not samples
    t = np.concatenate([np.arange(0, 10, 0.1), np.arange(10, 20, 1.0), np.arange(20, 30.5, 1.0)])
    y = np.where(t < 10, 1.0, np.where(t < 20, 5.0, 3.0))
    m = rp.state_means(tl, t, y)
    assert m["B"] == pytest.approx(5.0) and m["A"] == pytest.approx(2.0, abs=0.12)
    assert rp.state_means(tl, t, np.full(len(t), np.nan)) == {}
    y[5] = 1e6                                                                    # a needle counts
    assert rp.state_means(tl, t, y)["A"] > 1000


def test_signals_of_one_unit_share_a_plot_only_when_each_still_shows():
    g = rp.plot_groups([("Roll [deg]", -10, 10), ("Lat [deg]", 32.08, 32.11), ("Pitch [deg]", -5, 8), ("Lon [deg]", 34.78, 34.81),
                        ("Speed", 0, 20), ("Climb", 0, 20), ("Yaw [deg]", 0, 360)])
    assert g == [["Roll [deg]", "Pitch [deg]"], ["Lat [deg]"], ["Lon [deg]"], ["Speed"], ["Climb"], ["Yaw [deg]"]]
    assert [len(x) for x in rp.plot_groups([("s%d [V]" % k, 0, 1) for k in range(6)])] == [4, 2]


def test_a_general_recording_its_states_means_and_its_plots(tmp_path):
    s, a = _bench(tmp_path)
    md, items, _ = parts(s, [a], "states")
    assert "Each signal's mean in each state of Phase" in md and "| Signal | IDLE | RUN | STOP |" in md
    assert "| Inlet [degC] | 20.3 | 21.3 | 22.5 |" in md and "| seq |" not in md         # a counter is not a measurement
    assert "| Pressure [bar] | 1 | 5 | 2 |" in md          # FI 11: three whole levels, but its unit says a measurement
    assert "sys.mode: the same stretches as Phase." in md and md.count("stretches, 2 changes") == 1
    md, items, _ = parts(s, [a], "overview")
    titles = [it["plots"][0]["title"] for it in items if it.get("kind") == "plots"]
    assert titles[0] == "Inlet, Outlet" and "Flow" in titles                           # every measurement is seen
    md, items, _ = parts(s, [a], "overview", opts={"overview": ["plots 1"]})
    assert sum(1 for it in items if it.get("kind") == "plots") == 1 and "more signals are not plotted here" in md


def test_what_to_look_at_says_a_repeated_flag_once(tmp_path):
    """A signal spiking five times, and three signals spiking in the same second, filled What to look at."""
    n = 4000
    t = np.arange(n) * 0.05
    rng = np.random.default_rng(1)
    a, b, c = (np.sin(t / 5.0) + 0.01 * rng.standard_normal(n) for _ in range(3))
    for k in (1000, 1020, 1040, 1060, 1080):
        a[k] += 40
    for y in (b, c):
        y[3000] += 40
    a[3001] += 40
    f = tmp_path / "spikes.csv"
    pd.DataFrame({"time": t, "a": a, "b": b, "c": c}).to_csv(f, index=False)
    s = Store()
    r = s.open_file(str(f)).id
    md, items, _ = parts(s, [r], "summary", "moments")
    top = md[:md.index("moments worth a look")]
    assert top.count("\n- ") == 2 and "a spike ×5 at 50.0 – 54.0 s" in top and "2 signals at 150.0 s - b spike, c spike" in top
    assert "- • " not in md and "\n- ⚠ " in md
    # the moments' table: a signal's spikes within 2 s of each other are one row that says how many (review 2026-12)
    rows = [ln for ln in md.split("\n") if ln.startswith("| ") and "spike" in ln]
    assert len(rows) == 3 and rows[0].startswith("| 50.0 | a spike | ") and "(the largest of 5 spikes, until 54.0 s) |" in rows[0]
    assert "3 moments worth a look" in md and sum("a spike" in r for r in rows) == 1      # b and c (other signals) stay their own


def test_the_pages_own_findings_reach_what_to_look_at(demo):
    s, a, b = demo
    items = [{"kind": "part", "part": "summary", "arg": "", "opts": [], "runs": [a]},
             {"kind": "sections", "sections": [], "highlights": [{"level": "fail", "score": 3, "text": "Battery below its critical limit"},
                                                                 {"level": "nonsense", "text": "x"}, "junk"]}]
    out, _ = expand_all(s, "⟦0⟧\n\n⟦1⟧", items, "en")
    assert "✖ Battery below its critical limit" in out and "nonsense" not in out


def test_a_throttle_in_whole_percent_is_a_measurement(tmp_path):
    s = Store()
    r = s.open_file(os.path.join(HERE, "..", "..", "examples", "engine_dyno", "dyno_sweep.csv")).id
    assert scan(s, [r])["streams"] == []
    md, _, _ = parts(s, [r], "overview")
    assert "| Throttle_pct |" in md and "Byte streams" not in md


def test_hebrew_report_says_a_failed_requirement_and_what_to_record_in_hebrew():
    from app.reportparts import _req_msg
    from app.reportparts_base import S
    from app.reportparts_chain import record_words
    from svcore import chain as ch
    r = {"status": "fail", "message": "Bank: 70 time(s) outside, first at 120.800 s; worst 1.76 above hi at 121.100 s",
         "violations": 70, "first": 120.8, "worst": 1.76, "worstT": 121.1}
    he = _req_msg(S["he"], r)
    # times as the rest of the report writes them (checks._sec: "120.8", never "120.800")
    assert he.startswith("Bank: 70 ") and "time(s)" not in he and "ב-120.8 ש'" in he and "1.76" in he and "ב-121.1 ש'" in he and ".800" not in he
    # English: the same sentence from the same numbers - and "worst" carries the signal's unit when one is known
    assert _req_msg(S["en"], r) == "Bank: 70 times outside, first at 120.8 s; worst 1.76 above the upper limit at 121.1 s"
    assert "worst 1.76 deg above the upper limit" in _req_msg(S["en"], {**r, "signal": "Bank [deg]"})
    assert "החמורה 1.76 מעלות מעל הגבול העליון" in _req_msg(S["he"], {**r, "unit": "deg"})
    assert _req_msg(S["he"], {"status": "skipped", "message": "x has no samples"}) == "x has no samples"
    assert "beside the recording" not in record_words(ch.RECORD["model"], "he") and "<name>.model.json" in record_words(ch.RECORD["model"], "he")
    assert record_words(ch.RECORD["model"], "en") == ch.RECORD["model"]


def test_requirement_sentences_count_in_the_singular_too():
    from app.reportparts import _count, _req_msg
    from app.reportparts_base import S
    assert _count(S["en"], "n_runs", 1) == "1 run" and _count(S["en"], "n_runs", 3) == "3 runs"
    assert _count(S["he"], "n_reqs", 1) == "דרישה אחת" and _count(S["he"], "n_reqs", 2) == "2 דרישות"
    r = {"status": "fail", "message": "Bank: 1 time outside, first at 1.000 s; worst 2 above hi at 1.000 s",
         "violations": 1, "first": 1.0, "worst": 2.0, "worstT": 1.0}
    assert _req_msg(S["he"], r).startswith("Bank: 1 חריגה,")


def test_overview_row_is_one_style_and_quality_names_the_kind_once(tmp_path):
    import numpy as np
    import pandas as pd
    from app.store import Store
    from app.reportparts import expand_all
    t = np.arange(0, 20, 0.1)
    y = np.sin(t * 40) * 3.0
    y = y - y.mean()
    g = 109818.0 + t * 2.1 + 0.5
    g[0] = 109818.0
    df = pd.DataFrame({"time": t, "Sig": y, "Big": g, "Other": t})
    df.loc[50:52, "Sig"] = np.nan
    df.loc[60:62, "Big"] = np.nan
    pd.DataFrame(df).to_csv(tmp_path / "a.csv", index=False)
    st = Store()
    rid = st.open_file(str(tmp_path / "a.csv")).id
    items = [{"kind": "part", "part": "overview", "runs": [rid], "opts": ["table"]}]
    md, _ = expand_all(st, "\u27e60\u27e7", items, "en")
    assert "Sig (missing values)" not in md and "Sig, Big" in md.replace("Big, Sig", "Sig, Big")
    big = [ln for ln in md.splitlines() if ln.startswith("| Big")][0]
    assert "," not in big.replace("| ", "").replace(" |", "")
    sig = [ln for ln in md.splitlines() if ln.startswith("| Sig")][0]
    assert "e-" not in sig                                            # the mean of 1e-17 is a zero
    # follow-up E: | no quality - the data quality is said by [[quality]] in this report: not here, and not in What to look at
    items = [{"kind": "part", "part": "overview", "runs": [rid], "opts": ["table", "no quality"]}]
    quiet, _ = expand_all(st, "\u27e60\u27e7", items, "en")
    assert items[0]["kind"] == "done" and "missing values" in md and "missing values" not in quiet and "| Sig" in quiet
    assert [ln for ln in quiet.splitlines() if ln.startswith("| Big")] == [big]           # the rest is the same


def test_a_figure_of_a_stretch_scales_to_the_stretch_and_a_state_has_whole_ticks():
    import numpy as np
    from app import report as R
    t = np.linspace(0, 600, 3000)
    y = np.where(t < 560, 60 + (t - 460) * 0.2, 77.0)
    sig = {"label": "Temp", "color": "#3D8BFD", "x": t, "y": y, "width": 1.5}
    fig = R.render_figure({"mode": "time", "title": "x", "range": [460, 600], "signals": [sig]}, "light", size=(9, 3.4), dpi=50)
    lo, hi = fig.axes[0].get_ylim()
    assert lo > 55 and hi < 90                                      # not 0..90 of the whole recording
    st = {"label": "Phase", "color": "#3D8BFD", "x": t, "y": np.round(t / 200), "state": True, "states": [], "width": 1.5}
    fig = R.render_figure({"mode": "time", "title": "x", "range": None, "signals": [st]}, "light", size=(9, 3.4), dpi=50)
    assert all(float(v).is_integer() for v in fig.axes[0].get_yticks())


def test_a_second_state_with_the_same_stretches_is_not_said_again_and_no_column_of_dashes(tmp_path):
    import numpy as np
    import pandas as pd
    from app.store import Store
    from app.reportparts import expand_all
    t = np.arange(0, 60, 0.5)
    mode = np.where(t < 20, "IDLE", np.where(t < 40, "RUN", "STOP"))
    pd.DataFrame({"time": t, "Mode": mode, "ModeCopy": mode, "x": np.sin(t)}).to_csv(tmp_path / "m.csv", index=False)
    st = Store()
    rid = st.open_file(str(tmp_path / "m.csv")).id
    items = [{"kind": "part", "part": "moments", "runs": [rid], "opts": []}, {"kind": "part", "part": "states", "runs": [rid], "opts": []}]
    md, _ = expand_all(st, "\u27e60\u27e7\n\u27e61\u27e7", items, "en")
    assert "RUN begins" in md and "ModeCopy:" not in md.split("| State |")[0]
    assert "| Where |" not in md


def test_ar1_the_answer_is_computed_from_what_the_parts_found(demo, tmp_path):
    """AR 1 (owner, 2026-12-10): [[answer]] - one sentence from the parts' findings (the worst first, linked to its
    section) and the key numbers at a glance - in the automatic report in place of the table of contents."""
    s, a, b = demo
    md, items, _ = parts(s, [a], "answer", "overview", "states", "trajectory", "tracking", "summary")
    head = md.split("What to look at")[0]
    assert head.lstrip().startswith("**The answer:**")
    assert "At a glance:**" in head and "Duration **" in head and "Travelled **" in head and "Most of the time **" in head
    assert "Highest above the start **" in head
    assert not [it for it in items if it.get("kind") == "error"]
    # nothing found: says so; Hebrew keeps each number with its unit whole (isolated) in the right-to-left line
    p = tmp_path / "quiet.csv"
    t = np.arange(0, 60, 0.1)
    pd.DataFrame({"time": t, "Temp [C]": 20 + 0 * t}).to_csv(p, index=False)
    q = Store()
    rid = q.open_file(str(p)).id
    md, _, _ = parts(q, [rid], "answer", "overview", "summary")
    assert "nothing out of the ordinary" in md and "Duration **59.9 s**" in md
    md, _, _ = parts(q, [rid], "answer", "overview", lang="he")
    assert "**התשובה:** לא נמצא דבר חריג" in md and "משך **⁨59.9 ש'⁩**" in md


def test_ar1_the_answer_counts_problems_and_warnings_once():
    from app.reportparts import Part, answer
    hl = [{"level": "warn", "score": 1, "text": "A: slow; more words", "at": "a"},
          {"level": "fail", "score": 5, "text": "B: off its command; and so on", "at": "b"},
          {"level": "fail", "score": 9, "text": "C: outside its limit", "at": "c"},
          {"level": "fail", "score": 9, "text": "C: outside its limit", "at": "c2"},       # said twice: once, the later link
          {"level": "info", "score": 1, "text": "D: a note"}]
    p = Part(Store(), [], {}, "en")
    answer(p, hl, [{"key": "dur", "label": "Duration", "value": "10 s", "order": 10},
                   {"key": "dur", "label": "Duration", "value": "99 s", "order": 10}], {})
    assert p.md[0] == "**The answer:** 2 problems to look at - the largest: C: outside its limit ([details](#c2)); and one warning."
    assert p.md[1] == "**At a glance:** Duration **10 s**"                 # the first file's number
    p = Part(Store(), [], {}, "en")
    answer(p, hl[:1], [], {})
    assert p.md == ["**The answer:** nothing stands out. One point worth knowing: A: slow ([details](#a))."]


def test_stretches_lines_up_every_stretch_at_its_start(tmp_path):
    # REV-S1: [[stretches CONDITION; SIGNAL]] - each stretch where the condition held from its start, on all its samples
    t = np.arange(0, 60, 0.01)
    on = ((t % 20) >= 5) & ((t % 20) < 5 + 2 + (t // 20))           # three stretches: 2, 3 and 4 s long
    temp = np.where(on, 50 + (t % 20 - 5) * 10, 20.0)
    temp[np.argmax(on & (t > 45))] = 999.0                            # a needle in the third stretch
    pd.DataFrame({"Time": t, "Pump": on.astype(int), "Temp": temp}).to_csv(tmp_path / "bench.csv", index=False)
    s = Store()
    rid = s.open_file(str(tmp_path / "bench.csv")).id
    items = [{"kind": "part", "part": "stretches", "arg": "{Pump} > 0; Temp", "opts": [], "runs": [rid]}]
    md, extra = expand_all(s, "⟦0⟧", items, "en")
    assert "{Pump} > 0 held in 3 stretches, 9 s in all; the longest 4 s (from 45" in md
    assert "| 3 | 45" in md and "| 4 | 72.19 |" in md                  # the needle counts in its stretch's mean
    plots = [it for it in items if it.get("kind") == "plots"]
    lines = plots[0]["plots"][0]["signals"]
    assert [l["label"] for l in lines][:3] == ["#1", "#2", "#3"] and lines[3]["label"] == "mean"
    t3, y3 = extra[lines[2]["id"]]
    assert t3[0] == 0 and float(np.nanmax(y3)) == 999.0                 # from its start, the needle kept
    md, _ = expand_all(s, "⟦0⟧", [{"kind": "part", "part": "stretches", "arg": "{Pump} > 5", "opts": [], "runs": [rid]}], "en")
    assert "never held" in md
    md, _ = expand_all(s, "⟦0⟧", [{"kind": "part", "part": "stretches", "arg": "", "opts": [], "runs": [rid]}], "en")
    assert "Write the condition" in md


def test_b1_requirements_a_row_per_run_above_four_runs_and_failures_only():
    """Lecturer's review B1: 30 students as 30 columns could not be read - above four runs a row per run, a column per
    requirement with the measured value and its mark, and how many it meets; `| failures` keeps the failing runs."""
    from app.reportparts import REQ_RUN_COLUMNS
    s = Store()
    mc = os.path.join(SIM, "montecarlo")
    files = sorted(f for f in os.listdir(mc) if f.endswith(".csv"))
    assert len(files) > REQ_RUN_COLUMNS
    rids = [s.open_file(os.path.join(mc, f)).id for f in files]
    md, _, _ = parts(s, rids, "requirements", opts={"requirements": ["table"]})
    head = next(line for line in md.splitlines() if line.startswith("| File"))
    assert head.rstrip(" |").endswith("Met")
    body = [line for line in md.splitlines() if line.startswith("| ") and not line.startswith("| File")]
    assert len(body) == len(rids)                                     # a row per run
    assert all(re.search(r"\| \d+ / \d+ \|$", line) for line in body)
    assert any("✔" in line for line in body)
    n_bad = int(re.search(r"(\d+) of %d runs meet" % len(rids), md).group(1))
    md2, _, _ = parts(s, rids, "requirements", opts={"requirements": ["table", "failures"]})
    rows2 = [line for line in md2.splitlines() if line.startswith("| ") and not line.startswith("| File")]
    assert len(rows2) == len(rids) - n_bad and all("✖" in line for line in rows2)
    if not rows2:
        assert "No run fails" in md2
