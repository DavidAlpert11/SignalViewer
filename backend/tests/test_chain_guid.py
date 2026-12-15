"""GN3: guidance per mode and its command chain (svcore/chain_guid.py, chain.guidance_modes) - known answers, a
needle, and a recording with nothing to find."""
import numpy as np
import pytest

from svcore import chain as ch
from svcore import chain_guid as cg


def test_segments_and_the_chain_order():
    t = np.arange(0, 30, 1.0)
    lab = ["A"] * 10 + ["B"] * 10 + ["A"] * 10
    s = cg.segments((t, lab), 0, 29)
    assert [(x["mode"], x["t0"], x["t1"]) for x in s] == [("A", 0, 10), ("B", 10, 20), ("A", 20, 29)]
    assert cg.chain_text(["rate", "accel", "path", "attitude"]) == ["path", "accel", "attitude", "rate"]


def test_settling_and_chattering():
    t = np.arange(0, 20, 0.1)
    sp = (t, np.where(t < 10, 0.0, 10.0))
    ms = (t, np.where(t < 10, 0.0, 10.0 * (1 - np.exp(-(t - 10) / 0.5))))
    s = cg.settle(sp, ms, 10.0, 0.5, 20.0)
    assert s == pytest.approx(1.5, abs=0.15)                   # 10·e^(-t/0.5) < 0.5 from t = 1.5 s
    assert cg.chatter([10, 11, 12.5, 30]) == [{"t0": 10, "t1": 12.5, "n": 3}]
    assert cg.chatter([10, 30, 60]) == []


def test_a_clipped_command_and_a_held_setpoint():
    t = np.arange(0, 100, 0.1)
    clipped = np.clip(30 * np.sin(t / 5), -20, 20)             # moves, and is held at ±20 for a while
    lim = cg.at_limit(t, clipped)
    assert lim["share"] > 0.15 and lim["value"] in (20.0, -20.0)
    held = np.where(t < 50, 0.0, 150.0)                       # a setpoint: at its largest half the time, by design
    assert cg.at_limit(t, held)["share"] == 0.0


def test_the_acceleration_achieved_with_a_delay_and_a_needle():
    t = np.arange(0, 60, 0.05)
    cmd = 3 * np.sin(t / 3)
    ach = 3 * np.sin((t - 0.4) / 3)
    ach[600] += 25.0                                          # one sample far off: the largest error, not averaged away
    r = cg.accel_achieved((t, cmd), (t, ach), 0, 60)
    assert r["delay"] == pytest.approx(0.4, abs=0.06) and r["max"] > 20 and r["tMax"] == pytest.approx(30 - 0.4, abs=0.1)


def test_a_moving_target():
    t = np.arange(0, 20, 0.1)
    z = np.zeros(len(t))
    # the vehicle north at 50 m/s from 0; the target from 1000 m north and 100 m east, still
    g = cg.target_geometry(t, 50 * t, z, z, 1000 + z, 100 + z, z)
    assert g["miss"] == pytest.approx(100, abs=0.5) and g["t"] == pytest.approx(19.9, abs=0.15)
    assert g["closing"] > 40 and g["range0"] == pytest.approx(np.hypot(1000, 100))


def plan_two_modes():
    """an acceleration loop in mode GUIDE, not running in mode DIRECT (its command frozen while the response moves);
    a pitch loop running in both"""
    t = np.arange(0, 60, 0.1)
    acc_cmd = np.where(t < 30, 2 * np.sin(t / 2), 2 * np.sin(15))
    acc = np.where(t < 30, 2 * np.sin((t - 0.2) / 2), 5 * np.sin(t))
    pit_cmd = 5 * np.sin(t / 4)
    sig = {"r/gdn.acc_y_cmd": (t, acc_cmd), "r/gdn.acc_y": (t, acc), "r/ctrl.pitch_cmd": (t, pit_cmd), "r/ctrl.pitch": (t, pit_cmd)}
    sig["r/ctrl.pitch"] = (t, 5 * np.sin((t - 0.1) / 4))
    modes = (t, ["GUIDE" if x < 30 else "DIRECT" for x in t])
    return sig, modes


def test_the_chain_per_mode_finds_what_left_it():
    sig, modes = plan_two_modes()
    ids = list(sig)
    p = ch.plan(ids, [])
    r = ch.check(p, lambda i: sig[i], lambda i: False, modes, None, None, ids)
    el = next(e for e in r["stages"]["guidance"]["elements"] if e["element"] == "modes")
    segs = el["numbers"]["segments"]
    assert [s["mode"] for s in segs] == ["GUIDE", "DIRECT"]
    assert "accel" in segs[0]["chain"] and "accel" not in segs[1]["chain"] and "attitude" in segs[1]["chain"]
    assert el["numbers"]["changes"][0]["left"] == ["accel"]


def test_nothing_to_find_with_one_mode():
    t = np.arange(0, 60, 0.1)
    sig = {"r/ctrl.pitch_cmd": (t, 5 * np.sin(t / 4)), "r/ctrl.pitch": (t, 5 * np.sin((t - 0.1) / 4))}
    p = ch.plan(list(sig), [])
    r = ch.check(p, lambda i: sig[i], lambda i: False, (t, ["CRUISE"] * len(t)), None, None, list(sig))
    assert "guidance" not in r["stages"] or not any(e["element"] == "modes" for e in r["stages"]["guidance"]["elements"])
    assert r["stages"]["control"]["status"] == "ok"
