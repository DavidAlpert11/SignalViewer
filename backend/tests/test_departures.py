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


@pytest.mark.parametrize("after", [0.1, -0.08, 0.3])
def test_a_fault_beside_two_commands_that_pulse_is_said(tmp_path, after):
    """What jumped within half a second of two commands was taken for their answer, and a supply that dipped just then was in no list."""
    r = np.random.default_rng(5)
    cols = {}
    for name in ("aa", "bb"):
        cmd, y = _loop(r)
        cols |= {name + "_cmd": cmd + 30 * ((T >= 100) & (T < 100.2)), name: y}
    cols["load"] = 12 + r.normal(0, 0.02, T.size) - 4.0 * ((T >= 100 + after) & (T < 101 + after))
    s, rid = _open(tmp_path, cols)
    first = next(q for q in departures(s, rid)["items"] if q["kind"] in ("dip", "spike"))
    assert first["signals"] == ["load"] and first["t0"] == pytest.approx(100 + after, abs=0.06)


def test_every_column_dropping_out_is_said(tmp_path):
    """The commands dropped too: the others looked like them (one great jump each) and were called their twins."""
    r = np.random.default_rng(6)
    cmd, y = _loop(r)
    cols = {"pos_cmd": cmd, "pos": y, "vbat": 12 + r.normal(0, 0.05, T.size), "temp": 40 + r.normal(0, 0.1, T.size)}
    for v in cols.values():
        v[2000:2010] = 0.0
    s, rid = _open(tmp_path, cols)
    top = departures(s, rid)["items"][0]
    assert {n for q in [top, *top["with"]] for n in q["signals"]} >= {"vbat", "temp"} and top["t0"] == pytest.approx(100.0, abs=0.06), plain(text_of(top))


def test_glitches_of_unequal_sizes_are_all_counted_and_the_first_is_the_first(tmp_path):
    """Twelve of 15 to 45 times the noise, up and down: "8 times, first at 96 s", the first at 40 s."""
    for seed in range(5):
        r = np.random.default_rng(seed)
        y = 5 + r.normal(0, 0.1, T.size)
        at = np.sort(r.choice(np.arange(6, 94), 12, replace=False)) * 40 + r.integers(0, 20, 12)
        for i, a in enumerate(at):
            y[a] += r.uniform(1.5, 4.5) * (-1) ** i
        s, rid = _open(tmp_path, {"flow": y, "x": r.normal(0, 1, T.size)}, "u%d.csv" % seed)
        q = departures(s, rid)["items"][0]
        said = plain(text_of(q))
        assert "flow jumped and came back 12 times" in said and "first at" in said and q["t0"] == pytest.approx(T[at[0]]), said


def test_a_count_that_is_not_certain_is_at_least_and_has_no_first(tmp_path):
    """Some at the edge of what can be seen in the noise: nobody knows that these were all, nor that the first seen was the first."""
    r = np.random.default_rng(11)
    y = r.normal(0, 1, T.size)
    for k, a in enumerate(range(400, 3600, 320)):
        y[a] += 40 if k % 2 else 7
    s, rid = _open(tmp_path, {"flow": y, "x": r.normal(0, 1, T.size)})
    for lang, want, never in (("en", "at least", "first"), ("he", "לפחות", "ראשונה")):
        said = plain(text_of(departures(s, rid, lang)["items"][0], lang))
        assert want in said and never not in said, said


@pytest.mark.parametrize("late", [0.0, 0.15, 0.4])
def test_a_late_copy_of_a_commanded_signal_is_not_said(tmp_path, late):
    """A pot behind its filter: the same quantity, a moment later - it was called a fault of its own."""
    r = np.random.default_rng(12)
    cmd, y = _loop(r)
    jump, k = 4.0 * ((T >= 90) & (T < 91)), int(round(late / 0.05))
    pot = 2 * (y + jump) + 1 + r.normal(0, 0.05, T.size)
    s, rid = _open(tmp_path, {"pos_cmd": cmd + jump, "pos": y + jump, "pot": np.r_[np.full(k, pot[0]), pot[: T.size - k]], "x": r.normal(0, 1, T.size)})
    assert not [q for q in departures(s, rid)["items"] if q["kind"] in ("dip", "spike")]


@pytest.mark.parametrize("both", [True, False])
def test_what_moves_as_a_commanded_signal_is_not_said_twice_but_its_own_fault_is(tmp_path, both):
    r = np.random.default_rng(7)
    cmd, y = _loop(r)
    jump = 3.0 * ((T >= 120) & (T < 120.5))
    s, rid = _open(tmp_path, {"pos_cmd": cmd + (jump if both else 0), "pos": y + (jump if both else 0), "copy": 2 * y + r.normal(0, 0.02, T.size) + 2 * jump, "x": r.normal(0, 1, T.size)})
    assert [q["signals"] for q in departures(s, rid)["items"] if q["kind"] in ("dip", "spike")] == ([] if both else [["copy"]])


def test_what_comes_again_and_again_says_how_often_and_leads_to_the_first(tmp_path):
    r = np.random.default_rng(8)
    y = 5 + r.normal(0, 0.1, T.size)
    for a in (31.0, 88.0, 140.0):
        y[(T >= a - 1e-6) & (T < a + 2 - 1e-6)] -= 3
    s, rid = _open(tmp_path, {"flow": y, "x": r.normal(0, 1, T.size)})
    for lang, want in (("en", "left its level and came back 3 times, the farthest to 1."), ("en", "for 2 s the first time, at 31 s"), ("he", "עזב את הרמה שלו וחזר 3 פעמים"), ("he", "בפעם הראשונה למשך 2 שניות, בשנייה 31")):
        q = departures(s, rid, lang)["items"][0]
        assert want in plain(text_of(q, lang)) and q["t0"] == pytest.approx(31.0) and [round(a) for a, _b in q["spans"]] == [31, 88, 140], plain(text_of(q, lang))


def test_a_swing_that_ended_is_said_while_it_swung(tmp_path):
    y = np.random.default_rng(9).normal(0, 0.05, T.size) + np.where(T < 90, np.sin(2 * np.pi * 0.7 * T), 0)
    s, rid = _open(tmp_path, {"x": y})
    for lang, want in (("en", "for 90 s (0 – "), ("he", "במשך 90 שניות (0 – ")):
        q = departures(s, rid, lang)["items"][0]
        assert want in plain(text_of(q, lang)) and q["t0"] == 0.0 and q["t1"] == pytest.approx(90, abs=1), plain(text_of(q, lang))
