"""TM2 (spec docs/dev/SPEC_TEST_METHOD.md ★ A4-A7): findings that happen together are one event; loops are judged only
while the vehicle worked; a signal against itself is not judged; rounding noise around zero is not a frozen sensor."""
import os

import numpy as np
import pandas as pd

from app import reportparts as R
from app.reportparts_base import S
from svcore import overview

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def _h(level, score, text, t0=None, t1=None, run="r"):
    h = {"level": level, "score": score, "text": text, "key": "", "weak": False}
    if t0 is not None:
        h.update(t0=t0, t1=t0 if t1 is None else t1, run=run)
    return h


def test_findings_of_one_moment_are_one_event_with_its_span_and_count():
    hs = [_h("fail", 20, "Control · RATE.R: off its command", 137.4, 143.4),
          _h("warn", 2.2, "Vibration above 30 m/s² – highest 49.3 (VibeZ)", 140.4),
          _h("warn", 2.2, "21 accelerometer clipping events", 138.8),
          _h("warn", 2.0, "RATE.Y overshoots", 202.4),                     # another moment: its own line
          _h("warn", 2.0, "spikes from 60 to 139 s", 60.4, 138.9),         # spread over a long stretch: on its own
          _h("warn", 1.0, "no time"),
          _h("warn", 2.0, "the other file at 140 s", 140.0, run="other")]   # another run: never the same event
    out = R.ranked_highlights(hs, S["en"])
    ev = [h for h in out if h.get("merged")]
    assert len(ev) == 1 and ev[0]["merged"] == 3 and ev[0]["level"] == "fail"
    assert ev[0]["text"].startswith("137.4 – 143.4 s: Control · RATE.R") and "2 more findings" in ev[0]["text"]
    assert out[0] is ev[0]                                               # the worst first
    assert len(out) == 5
    he = [h for h in R.ranked_highlights(hs, S["he"]) if h.get("merged")][0]
    assert "ממצאים" in he["text"]


def test_rounding_noise_around_zero_is_not_a_frozen_sensor():
    t = np.arange(0, 200, 0.1)
    y = np.sin(t) + 0.01 * np.cos(7 * t)
    y[600:900] = -2.132e-14                       # a computed vertical speed at rest in level flight
    assert not [f for f in overview.scan("GPS.VZ", t, y, False) if f["kind"] == "stuck"]
    y[600:900] = 0.4321                           # a sensor that holds one value: frozen
    assert [f for f in overview.scan("GPS.VZ", t, y, False) if f["kind"] == "stuck"]


def test_a_signal_against_itself_is_not_judged(tmp_path):
    from app import autoreport
    from app.store import Store
    t = np.arange(0, 20, 0.01)
    cmd = np.where(t > 5, 1.0, 0.0)
    pd.DataFrame({"time": t, "ctrl.roll_cmd": cmd, "ctrl.roll": cmd,
                  "ctrl.pitch_cmd": cmd, "ctrl.pitch": np.convolve(cmd, np.ones(30) / 30, "same")}).to_csv(tmp_path / "b.csv", index=False)
    st = Store()
    rid = st.open_file(str(tmp_path / "b.csv")).id
    autoreport.make(st, [rid], str(tmp_path / "r.md"), "md")
    md = (tmp_path / "r.md").read_text(encoding="utf-8")
    assert "Not judged - identical to its command" in md and "ctrl.roll = ctrl.roll_cmd" in md
    rows = [ln for ln in md.splitlines() if ln.startswith("| ctrl.roll_cmd |")]
    assert not rows                                              # no row of a pair that proves nothing


def test_loops_are_judged_only_while_airborne():
    from app.store import Store
    from app.validity import active_window
    st = Store()
    rid = st.open_file(os.path.join(ROOT, "examples", "copter_flight.bin")).id
    w = active_window(st, rid)
    assert w["how"] == "airborne" and 28 < w["t0"] < 32 and 229 < w["t1"] < 234
    r = R._tracking(R.Part(st, [], {}, "en"), {"setpoint": rid + "/RATE.RDes [deg/s]", "measured": rid + "/RATE.R [deg/s]"}, None)
    assert r["window"] == w
    if r.get("tOvershoot") is not None:                          # the overshoot at 26.4 s was on the ground
        assert w["t0"] <= r["tOvershoot"] <= w["t1"]
    bench = st.open_file(os.path.join(ROOT, "examples", "homework", "step_measured.csv")).id
    assert active_window(st, bench) is None                      # a bench run is judged whole
