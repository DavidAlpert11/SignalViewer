"""Investigation step 7: phases and conservative automatic flags."""
import os

import numpy as np
import pytest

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


def test_the_crest_of_a_slow_wave_is_not_a_limit():
    """a person read "sixdof.beta at its limit" of the peaks of a sine: written with three decimals its crest is flat for two
    seconds, but the wave comes to it gently - a clip is reached at speed"""
    t = np.arange(0, 240, 0.1)
    for period in (20.0, 60.0, 126.0):
        for digits in (2, 3):
            wave = np.round(0.4 * np.sin(2 * np.pi * t / period), digits)
            assert [f for f in scan("beta", t, wave, False) if f["kind"] == "saturated"] == [], (period, digits)
    clipped = np.round(np.minimum(0.4 * np.sin(2 * np.pi * t / 60), 0.39), 3)
    assert any(f["kind"] == "saturated" for f in scan("clip", t, clipped, False))


def test_demo_runs():
    st = Store()
    heavy = st.open_file(os.path.join(DEMO, "heavy_payload.csv")).id
    light = st.open_file(os.path.join(DEMO, "light_payload.csv")).id
    h, li = st.overview(heavy), st.overview(light)
    assert [p["label"] for p in h["phases"]] == ["TAKEOFF", "AUTO", "LOITER", "LAND"]
    assert [(f["signal"]) for f in h["flags"] if f["kind"] == "saturated"] == ["Motor3"] * 3
    # the three disturbances the demo has, in the motors, the roll, the vibration and the battery too - and nothing else
    for f in h["flags"] + li["flags"]:
        assert f["kind"] in ("saturated", "dip") and any(a - 0.5 <= f["a"] and f["b"] <= a + 1.5 for a in (38.3, 63.3, 91.3)), f
    assert not any(f["kind"] == "saturated" for f in li["flags"])
    # each of the three, in every signal that shook, and said as three - not only that nothing else is there
    for got, names in ((h, ["Motor1", "Motor3", "Roll", "Vibe_Z", "Wind"]), (li, ["Motor1", "Motor3", "Vibe_Z"])):
        for at in (38.3, 63.3, 91.3):
            here = [f for f in got["flags"] if f["kind"] == "dip" and abs(f["a"] - at) < 0.5]
            assert {f["signal"] for f in here} >= set(names) and all(f["times"] == 3 for f in here), (at, here)


def test_no_signal_takes_the_room_of_the_others():
    """A command that pulses many ways filled the thirty flags; the sensors' own were not among them."""
    r, t = np.random.default_rng(4), np.arange(0, 600, 0.05)
    y = 0.01 * r.standard_normal(len(t))
    for k in range(14):                                 # each of a size of its own: fourteen things, not one that came fourteen times
        y[600 + 800 * k:600 + 800 * k + 2] += 1.8 ** k
    fl = scan("cmd", t, y, False)
    assert len(fl) == 5 and max(abs(f["value"]) for f in fl) > 1.8 ** 12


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


def test_a_short_burst_is_a_spike_and_a_step_is_not():
    """1.50: a pressure jumping for ten samples (0.2 s) and back was in no list - the spike rule looked one sample
    to each side. A level that changes and stays is not a spike; nor is a bump half a second long."""
    rng = np.random.default_rng(3)
    t = np.arange(20000) * 0.02
    y = 14.5 + 0.05 * rng.standard_normal(len(t))
    y[10000:10010] += 6.5                                # ten samples
    y[15000:] += 3.0                                     # a step that stays
    y[5000:5030] += 6.5                                  # 0.6 s: an event with a length, not a glitch
    fl = [f for f in scan("Pressure", t, y, False) if f["kind"] == "spike"]
    assert len(fl) == 1 and fl[0]["a"] == pytest.approx(200.0) and fl[0]["b"] == pytest.approx(200.18) and fl[0]["value"] > 20
    y2 = 14.5 + 0.05 * rng.standard_normal(len(t))
    y2[7000] += 6.5                                      # the one-sample glitch, as before
    fl = [f for f in scan("Pressure", t, y2, False) if f["kind"] == "spike"]
    assert len(fl) == 1 and fl[0]["a"] == pytest.approx(140.0)


@pytest.mark.parametrize("hz,longest", [(50, 12), (100, 25)])
def test_every_burst_up_to_a_quarter_second_is_one_spike_from_its_start_to_its_end(hz, longest):
    """FI 9: a burst of 1..25 samples - flat, noisy or a bump - is found whole. Capped at 16 samples, a 0.2 s burst at
    100 Hz was missed; one sample failing the before / after test by its noise broke a burst into pieces none of which
    counted. A longer event (0.3 s) is not a spike, nor a piece of it."""
    for n in range(1, longest + 1):
        for shape in ("flat", "noisy", "bump"):
            rng = np.random.default_rng(n)
            t = np.arange(20000) / hz
            y = 14.5 + 0.05 * rng.standard_normal(len(t))
            a = 10000
            y[a:a + n] += {"flat": 6.5 + 0 * t[:n], "noisy": 6.5 + 0.8 * rng.standard_normal(n),
                           "bump": 6.5 * (0.6 + 0.4 * np.sin(np.linspace(0, np.pi, n)))}[shape]
            fl = [f for f in scan("P", t, y, False) if f["kind"] == "spike"]
            assert len(fl) == 1, (n, shape, fl)
            assert fl[0]["a"] == pytest.approx(t[a]) and fl[0]["b"] == pytest.approx(t[a + n - 1]), (n, shape)
    t = np.arange(20000) / 50
    y = 14.5 + 0.05 * np.random.default_rng(1).standard_normal(len(t))
    y[10000:10015] += 6.5 + 0.8 * np.random.default_rng(2).standard_normal(15)
    assert not [f for f in scan("P", t, y, False) if f["kind"] == "spike"]


def _bench_csv(tmp_path, spike=True):
    """US-1: the first-time reviewer's file - 100 Hz, a 4-sample spike of +2.5 on a pressure of 1 +- 0.1 (a 0.5 Hz
    ripple and a little noise), rows 45-48 s missing, a slow temperature written with 5 digits (it repeats a value
    for a few samples just before the hole)."""
    rng = np.random.default_rng(1)
    t = np.arange(0, 60, 0.01)
    speed = 20 + 10 * np.tanh(t - 5) - 8 * np.tanh(t - 40) + rng.normal(0, 0.05, t.size)
    temp = 60 + 0.5 * t + 2 * np.sin(t / 3)
    press = 1.0 + 0.1 * np.sin(2 * np.pi * 0.5 * t) + rng.normal(0, 0.005, t.size)
    if spike:
        press[3000:3004] += 2.5
    rows = np.c_[t, speed, temp, press]
    rows = np.r_[rows[:4500], rows[4800:]]
    p = tmp_path / "bench.csv"
    p.write_text("Time,Speed,Temp,Pressure\n" + "\n".join(",".join(f"{x:.5g}" for x in r) for r in rows) + "\n")
    return str(p)


def test_a_hole_in_the_rows_is_a_gap_not_a_frozen_sensor_and_the_short_spike_is_found(tmp_path):
    st = Store()
    o = st.overview(st.open_file(_bench_csv(tmp_path)).id)
    kinds = [(f["kind"], f["signal"]) for f in o["flags"]]
    assert ("gap", "") in kinds
    assert not any(k == "stuck" for k, _ in kinds), o["flags"]            # the hole itself is not "holds X"
    sp = [f for f in o["flags"] if f["kind"] == "spike"]
    assert [f["signal"] for f in sp] == ["Pressure"]
    assert sp[0]["a"] == pytest.approx(30.0, abs=0.011) and sp[0]["b"] == pytest.approx(30.03, abs=0.011)
    assert sp[0]["value"] == pytest.approx(3.5, abs=0.15)
    # the same file without the spike: nothing but the gap
    o2 = st.overview(st.open_file(_bench_csv(tmp_path, spike=False)).id)
    assert [f["kind"] for f in o2["flags"]] == ["gap"]


def test_a_value_held_on_both_sides_of_a_hole_is_judged_by_its_samples_only():
    rng = np.random.default_rng(3)
    t = np.r_[np.arange(0, 50, 0.02), np.arange(60, 100, 0.02)]
    y = rng.normal(0, 1, len(t))
    y[(t > 49.5) & (t < 60.5)] = 0.25                    # one second of samples around ten seconds without any
    assert scan("s", t, y, False) == []
    y[(t > 20) & (t < 26)] = 0.5                         # a real frozen stretch is still found, to the sample that differs
    f = scan("s", t, y, False)
    assert [x["kind"] for x in f] == ["stuck"] and f[0]["b"] == pytest.approx(26.0, abs=0.03)
