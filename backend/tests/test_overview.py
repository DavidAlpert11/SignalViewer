"""Investigation step 7: phases and conservative automatic flags."""
import os

import numpy as np

from app.store import Store
from svcore.overview import gaps, phase_signal, phases, rank, scan

DEMO = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "investigate")


def test_phase_signal_and_phases():
    assert phase_signal([("Speed", False), ("Gear", True), ("FlightMode", True)]) == "FlightMode"
    assert phase_signal([("Speed", False)]) is None
    p = phases(np.arange(6.0), np.array([0, 0, 1, 1, 1, 0]), {"0": "IDLE", "1": "RUN"})
    assert [(x["label"], x["a"], x["b"]) for x in p] == [("IDLE", 0, 2), ("RUN", 2, 5), ("IDLE", 5, 5)]
    assert [x["v"] for x in p] == [0.0, 1.0, 0.0]                  # the code, for the plots' colour


def test_phases_hold_to_the_end_of_the_run():
    # a mode logged only when it changes: its last value holds until the end of the run, as on the plots
    p = phases([0.0, 12.0, 30.0], [1, 2, 3], {"1": "TAKEOFF", "2": "AUTO", "3": "LAND"}, end=95.0)
    assert [(x["label"], x["a"], x["b"]) for x in p] == [("TAKEOFF", 0, 12), ("AUTO", 12, 30), ("LAND", 30, 95)]
    assert phases([0.0, 5.0], [1, 1], {}, end=2.0)[-1]["b"] == 5.0      # never before its own last sample


def test_flags_are_conservative():
    rng = np.random.default_rng(0)
    t = np.arange(0, 100, 0.02)
    noisy = rng.normal(0, 1, len(t))
    assert scan("quiet", t, noisy, False) == []
    frozen = noisy.copy(); frozen[(t > 40) & (t < 46)] = 0.123
    assert [f["kind"] for f in scan("frozen", t, frozen, False)] == ["stuck"]
    clipped = np.minimum(noisy + 3 * ((t > 50) & (t < 51)), 3.5)
    clipped[(t > 50.2) & (t < 50.8)] = 3.5
    assert any(f["kind"] == "saturated" and f["edge"] == "max" for f in scan("clip", t, clipped, False))
    setpoint = np.where(t > 30, 5.0, 0.0)                         # a held set point is not "stuck"
    assert scan("sp", t, setpoint, False) == []
    tt = np.r_[np.arange(0, 10, 0.1), np.arange(20, 30, 0.1)]
    assert [g["kind"] for g in gaps(tt)] == ["gap"]
    many = [{"kind": "spike", "signal": "a", "a": 1.0 + i * 0.01, "b": 1.0, "score": i} for i in range(50)]
    assert len(rank(many)) == 1


def test_demo_runs():
    st = Store()
    heavy = st.open_file(os.path.join(DEMO, "heavy_payload.csv")).id
    light = st.open_file(os.path.join(DEMO, "light_payload.csv")).id
    h, li = st.overview(heavy), st.overview(light)
    assert [p["label"] for p in h["phases"]] == ["TAKEOFF", "AUTO", "LOITER", "LAND"]
    assert [(f["kind"], f["signal"]) for f in h["flags"]] == [("saturated", "Motor3")] * 3
    assert li["flags"] == []


def test_rows_of_state_signals():
    st = Store()
    heavy = st.open_file(os.path.join(DEMO, "heavy_payload.csv")).id
    o = st.overview(heavy, ["Mode", "Payload_kg", "Nope"])
    assert [p["label"] for p in o["rows"]["Mode"]] == ["TAKEOFF", "AUTO", "LOITER", "LAND"]
    assert [p["label"] for p in o["rows"]["Payload_kg"]] == ["2.4"] and "Nope" not in o["rows"]


def test_phases_vectorised_keep_nan_out_and_counts():
    from svcore.overview import changes
    p = phases([0.0, 1, 2, 3, 4], [1, np.nan, np.nan, 1, 2], {"1": "A"})
    assert [(x["label"], x["a"], x["b"]) for x in p] == [("A", 0, 1), ("A", 3, 4), ("2", 4, 4)]
    assert changes([1, 1, 2, 2, 1]) == 2 and changes([5]) == 0 and changes([]) == 0


def test_a_text_signal_changing_at_every_message_is_not_the_runs_phases():
    # 1.40 (owner, 2026-11-29: zoom was slow on decoded messages): a decoded stream's "message" (a type per message)
    # made the strip draw one button per message; a mode signal beside it is still found
    from svcore.models import Run, Signal
    from svcore.overview import MAX_PHASES
    t = np.arange(0, 100, 0.01)
    run = Run(file_path="python:messages/x", csv_display_name="x", time=t)
    run.signals["message"] = Signal(name="message", data=(np.arange(len(t)) % 3).astype(float), time=t,
                                    labels={0: "A", 1: "B", 2: "C"})
    run.signals["status"] = Signal(name="status", data=np.floor(t / 25), time=t, labels={0: "S0", 1: "S1", 2: "S2", 3: "S3"})
    run.compute_metadata()
    st = Store()
    rid, _ = st.add_pushed("x", run)
    o = st.overview(rid.id)
    assert o["phaseSignal"] == "status" and [p["label"] for p in o["phases"]] == ["S0", "S1", "S2", "S3"]
    run.signals.pop("status")
    o = st.overview(rid.id)
    assert o["phaseSignal"] is None and o["phases"] == [] and len(t) > MAX_PHASES
