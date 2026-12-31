"""REP (owner, 2026-12-25): the first screen of a report answers in thirty seconds - what departed most, in order of weight.
The order is one rule (the run's own aims, then how far over its usual x for how long), measured here on planted faults."""
import os

import numpy as np
import pandas as pd
import pytest

from app.departures import departures, front, text_of
from app.store import Store

T = np.arange(0, 200, 0.05)


def _open(tmp_path, cols, name="a.csv"):
    p = tmp_path / name
    pd.DataFrame({"time": T, **cols}).to_csv(p, index=False, float_format="%.5f")
    s = Store()
    return s, s.open_file(str(p)).id


def _loop(r, lag=0.0):
    cmd = 5 * np.sin(T / 7)
    return cmd, cmd + r.normal(0, 0.05, T.size)


def plain(s):
    return s.replace("\u2068", "").replace("\u2066", "").replace("\u2069", "").replace("**", "")


def test_nothing_is_said_of_noise_walks_waves_and_loops_that_follow(tmp_path):
    """Measured: 30 recordings of 8 signals each."""
    r = np.random.default_rng(0)
    wrong = []
    for k in range(30):
        cmd, y = _loop(r)
        cols = {"noise": r.normal(0, 1, T.size), "walk": np.cumsum(r.normal(0, 0.1, T.size)), "wave": 3 * np.sin(T * r.uniform(0.2, 0.5)) + r.normal(0, 0.05, T.size),
                "pos_cmd": cmd, "pos": y, "coarse": np.round(np.sin(T / r.uniform(5, 30)), 3), "n2": r.normal(5, 0.2, T.size), "ramp": 0.1 * T + r.normal(0, 0.1, T.size)}
        s, rid = _open(tmp_path, cols, "n%d.csv" % k)
        # (a sine all along is said to swing - by the automatic check, last, and never of the noise)
        wrong += [plain(text_of(q)) for q in departures(s, rid)["items"] if not q["id"].startswith("check:oscillation:wave")]
    assert not wrong, wrong


def test_the_heavier_of_two_faults_leads_wherever_they_are(tmp_path):
    r = np.random.default_rng(1)
    for k in range(12):
        ca, a = _loop(r)
        cb, b = _loop(r)
        ta, tb = (30, 120) if k % 2 else (120, 30)
        a[(T >= ta) & (T < ta + 15)] += 0.6                                      # 12 x its usual for 15 s
        b[(T >= tb) & (T < tb + 3)] += 0.6                                       # the same size for 3 s
        s, rid = _open(tmp_path, {"p1_cmd": ca, "p1": a, "p2_cmd": cb, "p2": b, "x": r.normal(0, 1, T.size)}, "h%d.csv" % k)
        got = departures(s, rid)["items"]
        assert [q["signals"][-1] for q in got[:2]] == ["p1", "p2"], [plain(text_of(q)) for q in got]
        assert got[0]["t0"] == pytest.approx(ta, abs=0.5) and got[0]["t1"] == pytest.approx(ta + 15, abs=0.5)
        said = plain(text_of(got[0]))
        assert "for 15 s (%.1f" % ta in said and "of flight" not in said          # how long it lasted, as a time


def test_faults_of_one_moment_are_one_sentence(tmp_path):
    r = np.random.default_rng(2)
    cols = {}
    for n in ("p1", "p2", "p3"):
        c, y = _loop(r)
        y[(T >= 80) & (T < 88)] += {"p1": 2.0, "p2": 1.0, "p3": 1.0}[n]
        cols.update({n + "_cmd": c, n: y})
    s, rid = _open(tmp_path, cols)
    got = departures(s, rid)["items"]
    assert len(got) == 1 and got[0]["signals"][-1] == "p1" and {q["signals"][-1] for q in got[0]["with"]} == {"p2", "p3"} and "At the same time: p" in plain(text_of(got[0]))


def test_the_same_list_in_the_report_the_line_and_the_map(tmp_path):
    from app import autoreport
    from app.run_line import line
    r = np.random.default_rng(3)
    v = r.normal(0.8, 0.1, T.size)
    v[T >= 150] = 0.82
    p = 6.2 + r.normal(0, 0.02, T.size)
    p[(T >= 90) & (T < 93)] = 4.3
    s, rid = _open(tmp_path, {"Pressure [bar]": p, "Vib [g]": v, "x": r.normal(0, 1, T.size), "y": r.normal(0, 1, T.size)})
    f = front(s, rid)
    assert plain(f["lines"][1]).startswith("Vib held 0.82 g and never moved again, from 150.0 s to the end of the recording (50 s)") and "Pressure went from" in plain(f["lines"][0]) and "At the same time" not in f["lines"][0]
    assert line(s, rid)["head"] == f["lines"][0]
    autoreport.make(s, [rid], str(tmp_path / "r.md"))
    md = plain((tmp_path / "r.md").read_text(encoding="utf-8"))
    top = md.split("\n## ")[0]
    assert "1. " + plain(f["lines"][0]) in top and "2. " + plain(f["lines"][1]) in top and "![" in top       # the answer, and a picture of it


def test_a_recordings_clock_is_read_as_one_everywhere_in_the_report(tmp_path):
    """A pump test at 09:31:29 read "1793698289.5" in every table and "1.794e+9" in the text."""
    import re

    from app import autoreport
    t0 = 1793697300.0
    r = np.random.default_rng(4)
    p = 6.2 + r.normal(0, 0.02, T.size)
    p[(T >= 90) & (T < 93)] = 4.3
    f = tmp_path / "pump.csv"
    f.write_text("Time,Pressure,Flow\n,bar,l/min\n" + "\n".join("%s,%.3f,%.2f" % (pd.Timestamp(t0 + t, unit="s").strftime("%d/%m/%Y %H:%M:%S.%f")[:-3], a, b)
                                                               for t, a, b in zip(T, p, 41 + r.normal(0, 0.3, T.size))) + "\n", encoding="utf-8")
    s = Store()
    rid = s.open_file(str(f)).id
    autoreport.make(s, [rid], str(tmp_path / "r.md"))
    md = (tmp_path / "r.md").read_text(encoding="utf-8")
    assert "went from 6.2" in plain(md) and "bar for 3 s and came back, at 09:16:30" in plain(md)
    assert not re.search(r"(?<!\d)1793\d{6}|1\.79\d*e\+", md), re.findall(r".*1793\d{6}.*|.*1\.79\d*e\+.*", md)[:3]
    assert "Max at" in md and "09:15 UTC" not in md                # (the file names no zone)
    from app.report import plot_data
    d = plot_data(s, {"mode": "time", "signals": [{"id": f"{rid}/Pressure"}]}, for_html=True)
    assert d["yLabel"] == "Pressure [bar]"


def test_what_the_navigation_did_without_a_gnss_stands_beside_the_loss_and_is_no_departure():
    """report_demo's gust: the receiver lost for 20 s, the navigation 12 m off and back - the fact is told once, where the
    receiver has no samples, and the navigation itself is not marked."""
    s = Store()
    rid = s.open_file(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "report_demo", "mission_gust.csv")).id
    items = departures(s, rid, "en")["items"]
    gone = next(i for i in items if i["kind"] == "missing")
    assert plain(gone["more"][-1]) == "meanwhile the horizontal error of nav reached 12.5 m and came back"
    assert not any(i["kind"] == "nav" for i in items)


@pytest.mark.parametrize("told", [2, 1])
def test_what_jumps_right_after_commands_jump_together_answers_them_and_is_no_news(tmp_path, told):
    """A waypoint switch: two commands jump at once and a signal with no command of its own jumps with them - what was asked.
    After one command alone it is news (a glitch on one line says nothing was asked of the machine)."""
    r = np.random.default_rng(5)
    cols = {}
    for k, name in enumerate(("aa", "bb")):
        cmd, y = _loop(r)
        if k < told:
            cmd = cmd + 30 * ((T >= 100) & (T < 100.1))
        cols |= {name + "_cmd": cmd, name: y}
    cols["load"] = 1 + r.normal(0, 0.02, T.size) + 1.0 * ((T >= 100.1) & (T < 101.1))
    s, rid = _open(tmp_path, cols)
    said = [q["signals"][-1] for q in departures(s, rid)["items"] if q["kind"] in ("dip", "spike")]
    assert said == ([] if told == 2 else ["load"]), said
