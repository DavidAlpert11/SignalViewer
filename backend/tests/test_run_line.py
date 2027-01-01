"""WA-8: the one line over any recording, made by itself - and it must not cry over noise."""
import os
import re
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.departures import front  # noqa: E402
from app.run_line import line  # noqa: E402
from app.store import Store  # noqa: E402
from svcore import overview as ov  # noqa: E402

T = np.arange(0, 120, 0.02)


def _dips(y):
    return [f for f in ov.scan("x", T, y, False) if f["kind"] == "dip"]


def test_a_level_lost_and_regained_is_found_wherever_it_is_and_whatever_its_size():
    r = np.random.default_rng(0)
    found = 0
    for k in range(120):
        y = [3 * np.sin(T / 20), 0 * T, 0.02 * T][k % 3] + r.normal(0, 0.1, T.size)
        a, w = r.uniform(12, 100), r.uniform(0.4, 2.3)
        y[(T > a) & (T < a + w)] += r.uniform(2, 6) * (1 if k % 2 else -1)
        d = _dips(y)
        found += len(d) == 1 and abs(d[0]["a"] - a) < 0.1 and abs(d[0]["b"] - a - w) < 0.1
    assert found >= 105, found


def test_noise_walks_waves_steps_and_pulse_trains_have_none():
    r = np.random.default_rng(1)
    for k in range(120):
        y = [r.normal(0, 1, T.size), np.cumsum(r.normal(0, 0.1, T.size)), 5 * np.sin(T * r.uniform(0.2, 6)) + r.normal(0, 0.2, T.size),
             np.where(T > 60, 5, 0) + r.normal(0, 0.1, T.size), np.where((T % 10) < 1, 5, 0) + r.normal(0, 0.1, T.size)][k % 5]
        assert _dips(y) == [], k


def _write(tmp_path, cols, name="a.csv"):
    p = tmp_path / name
    names = list(cols)
    p.write_text(",".join(names) + "\n" + "\n".join(",".join(f"{v:.5f}" if not isinstance(v, str) else v for v in row) for row in zip(*cols.values())) + "\n", encoding="utf-8")
    s = Store()
    s.open_file(str(p))
    return s, next(k for k in s.runs if k != "derived")


def test_the_line_says_what_when_and_in_which_mode_and_what_was_looked_at(tmp_path):
    r = np.random.default_rng(2)
    y = 7.4 + r.normal(0, 0.02, T.size)
    y[(T > 70) & (T < 71.2)] = 5.1 + r.normal(0, 0.02, ((T > 70) & (T < 71.2)).sum())
    s, rid = _write(tmp_path, {"time": T, "p_out": y, "x": r.normal(0, 1, T.size), "mode": ["RAMP" if t < 30 else "STEADY" for t in T]})
    a = line(s, rid)
    head = a["head"].replace("\u2068", "").replace("\u2069", "")
    assert head.startswith("p_out went from 7.") and "for 1.2 s and came back, at 70" in head and head.endswith("in STEADY."), head
    assert a["short"] == a["head"].split(", in ")[0] + ", in \u2068STEADY\u2069"          # one short line: the finding alone, no full stop
    assert (a["signal"], a["n"]) == ("p_out", 1) and a["t0"] == pytest.approx(70, abs=0.05)
    assert a["lead"].startswith("Looked at 2 of 2 signals") and "Not looked for" in a["lead"]
    # what is skipped is said (finding 6 of the reading of 2026-12-31): the ends, a state, one that holds, one away too long
    for lang, words in (("en", ("first or last 5 %", "a few whole numbers", "often repeats its value", "over a fifth")), ("he", ("5% הראשונים או האחרונים", "מספרים שלמים", "על אותו ערך", "מחמישית"))):
        assert all(x in line(s, rid, lang)["looked"] for x in words)
    assert a["brief"] == "" and a["looked"] == a["lead"]              # the screen's line: what was looked at only when nothing else is said
    assert "עבר מ" in line(s, rid, "he")["head"]


def test_noise_with_the_names_of_a_loop_says_nothing_stands_out_but_what_was_looked_at(tmp_path):
    r = np.random.default_rng(3)
    s, rid = _write(tmp_path, {"time": T, "a": r.normal(0, 1, T.size), "b": np.cumsum(r.normal(0, 0.1, T.size))})
    a = line(s, rid)
    assert (a["head"], a["n"], a["t0"]) == ("Nothing stands out.", 0, None) and "Looked at 2 of 2" in a["lead"] and a["short"] == ""


def test_a_commands_own_pulse_is_what_was_asked_for(tmp_path):
    r = np.random.default_rng(4)
    cmd = np.where((T > 50) & (T < 51.5), 10.0, 0.0) + r.normal(0, 0.01, T.size)
    s, rid = _write(tmp_path, {"time": T, "roll_cmd": cmd, "roll": cmd + r.normal(0, 0.05, T.size), "z": r.normal(0, 1, T.size)})
    assert line(s, rid)["signal"] != "roll_cmd"


@pytest.mark.parametrize("took", [0, 60, 1500])
def test_the_line_opens_with_a_change_of_level_never_with_nothing(tmp_path, took):
    """A coolant that went from 8 to 3.1 and stayed: "Nothing stands out. It also holds: ..." - and a loss of 25 minutes was in no line."""
    r, t = np.random.default_rng(4), np.arange(0, 30000, 5.0)
    s, rid = _write(tmp_path, {"time": t, "coolant": 8 + r.normal(0, 0.05, t.size) - 4.9 * np.clip((t - 18600) / max(took, 1), 0, 1), "x": r.normal(0, 1, t.size)})
    for lang, open_, stay, none in (("en", "coolant went from 8 to 3.", "stayed there.", "Nothing stands out"), ("he", "coolant עבר מ־8 ל־3.", "ונשאר שם.", "שום דבר לא בולט")):
        a = {k: v.replace("\u2068", "").replace("\u2069", "") if isinstance(v, str) else v for k, v in line(s, rid, lang).items()}
        assert a["head"].startswith(open_) and a["head"].endswith(stay) and none not in a["head"] + a["lead"] and a["short"] + "." == a["head"] and a["n"] == 0, a
        assert 18000 <= a["t0"] <= 18750 and a["signal"] == "coolant"
        assert front(s, rid, lang)["none"].replace("\u2068", "").startswith("coolant")
    if took == 1500:
        a, b = (float(x) for x in re.search(r"between (?:about )?(\d+) s and (\d+) s", line(s, rid)["head"]).groups())
        assert abs(a - 18600) <= 150 and abs(b - 20100) <= 150         # a two-hundredth of the recording


def test_the_loss_leads_and_what_heated_after_it_is_never_before_it(tmp_path):
    from app.reportparts import expand_all
    r, t = np.random.default_rng(6), np.arange(0, 30000, 5.0)
    after = np.maximum(t - 18600, 0)
    for delay, want in ((0, "and bearing with it"), (1500, "It also holds: bearing went from 62.")):
        bearing = 62 + 3 * np.sin(2 * np.pi * t / 3600) + r.normal(0, 0.3, t.size) + 48 * (1 - np.exp(-np.maximum(after - delay, 0) / 1800))
        s, rid = _write(tmp_path, {"time": t, "coolant": 8 + r.normal(0, 0.05, t.size) - 4.9 * (t >= 18600), "bearing": bearing, "x": r.normal(0, 1, t.size)}, "c%d.csv" % delay)
        a = line(s, rid)
        said = (a["head"] + " " + a["brief"]).replace("\u2068", "").replace("\u2069", "")
        assert said.startswith("coolant went from 8 to 3.1 at 18600 s and stayed there") and want in said, said
        if delay:
            assert 20000 <= float(re.search(r"between about (\d+) s", said).group(1)) <= 20400, said
        # the report opens as the line does
        for lang, none in (("en", "nothing stands out"), ("he", "שום דבר לא בולט")):
            md, _ = expand_all(s, "⟦0⟧", [{"kind": "part", "part": "bottomline", "arg": "", "opts": [], "runs": [rid]}], lang)
            assert none not in md.lower() and "coolant" in md[:300], md[:500]


def test_a_machine_that_works_at_two_levels_is_a_note_not_what_stands_out(tmp_path):
    r = np.random.default_rng(5)
    y = 5 + r.normal(0, 0.1, T.size) + 4 * (((T > 25) & (T < 45)) | (T > 70))
    s, rid = _write(tmp_path, {"time": T, "flow": y, "x": r.normal(0, 1, T.size)})
    a = line(s, rid)
    assert a["n"] == 0 and "goes between" in a["brief"] and "3 changes" in a["brief"], a["brief"]


def test_a_persons_pump_file_is_read_whole(tmp_path):
    """NC-2 / NC-3 / NC-7: "2 findings" and "One more finding." hid that a sensor had frozen; the flow's dip was counted
    apart from the pressure's; the speed's step and the temperature in F were said nowhere."""
    r = np.random.default_rng(5)
    n = 3600
    t = 1793697300 + np.arange(n) * 0.5
    p, q = 6.19 + r.normal(0, 0.03, n), 41 + r.normal(0, 0.5, n)
    p[1979:1991] -= 1.9
    q[1979:1991] -= 9
    base = 38 + 3.4 * np.arange(n) / n
    vib = np.round(0.8 + r.normal(0, 0.1, n), 3)
    vib[2600:] = 0.821
    cols = {"Time": [""] + [__import__("datetime").datetime.fromtimestamp(x, __import__("datetime").timezone.utc).strftime("%d/%m/%Y %H:%M:%S.%f")[:-5] for x in t]}
    for name, unit, y in (("Pressure", "bar", p), ("Flow", "l/min", q), ("Temp in", "C", base + r.normal(0, 0.15, n)),
                          ("Temp out", "F", (base - 0.4 + r.normal(0, 0.15, n)) * 1.8 + 32), ("Vibration", "g", vib), ("Speed", "rpm", np.where(np.arange(n) < 1800, 1450, 1750) + np.round(r.normal(0, 3, n)))):
        cols[name] = [unit] + ["%.3f" % v for v in y]
    s, rid = _write(tmp_path, cols)
    a = {k: (v.replace("\u2068", "").replace("\u2069", "") if isinstance(v, str) else v) for k, v in line(s, rid).items()}
    assert a["short"].startswith("Pressure went from 6.") and a["short"].endswith("for 6 s and came back, at 09:31:29.5, and Flow with it") and a["n"] == 2, a["short"]
    assert "Also: Vibration held 0.821 g and never moved again, from 09:36:40 to the end of the recording (500 s)" in a["brief"], a["brief"]
    assert "Speed went from 1450 to 1750 rpm at 09:30:00 and stayed there" in a["brief"]
    assert "Temp in (C) and Temp out (F) are one quantity in two units" in a["brief"]
    assert "UTC" not in s.get(rid).load_report["clockStart"]
