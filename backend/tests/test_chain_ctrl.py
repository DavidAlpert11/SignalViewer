"""GN4: control per mode (svcore/chain_ctrl.py, chain.control_modes) - known answers, a needle, and a controller with
nothing to find."""
import numpy as np
import pytest

from svcore import chain as ch
from svcore import chain_ctrl as cc


def test_the_control_mode_from_the_kinds_in_control():
    assert cc.control_mode(["course", "attitude", "rate"], True) == "attitude → rate → actuators"
    assert cc.control_mode(["altitude", "speed", "attitude"], True) == "attitude → actuators + energy → throttle"
    assert cc.control_mode(["speed", "throttle"], True) == "speed → throttle"
    assert cc.control_mode([], True) == "direct" and cc.control_mode([], False) == "none"


def test_an_integrator_winding_up_and_its_reset():
    t = np.arange(0, 40, 0.1)
    p_ = np.where(t < 10, 2 * np.sin(t), 0.0)
    i_ = np.where(t < 10, 0.0, np.where(t < 30, 20.0, 0.0))     # the integrator holds the output at its stop 10-30 s
    tot_stop = p_ + i_
    terms = {"p": p_, "i": i_, "d": 0 * t}
    r = cc.pid_terms(t, terms)
    assert len(r["windup"]) == 1 and r["windup"][0]["t0"] == pytest.approx(10, abs=0.15) and r["windup"][0]["t1"] == pytest.approx(29.9, abs=0.15)
    assert float(np.max(tot_stop)) == 20.0
    rs = cc.integrator_resets(t, i_, [30.0])
    assert rs[0]["reset"] and rs[0]["before"] == 20.0


def test_a_sound_controller_has_no_windup():
    t = np.arange(0, 40, 0.1)
    r = cc.pid_terms(t, {"p": 3 * np.sin(t), "i": 0.2 * np.sin(t / 7), "d": 0.5 * np.cos(t)})
    assert r["windup"] == [] and r["share"]["p"] > r["share"]["i"]


def test_throttle_against_pitch():
    t = np.arange(0, 100, 0.1)
    rng = np.random.default_rng(3)
    pitch = np.cumsum(rng.normal(0, 0.2, len(t)))
    thr = 0.5 + 0.02 * np.interp(t - 0.5, t, pitch)                    # follows the pitch 0.5 s later
    c = cc.coupling((t, pitch), (t, thr))
    assert c["r"] > 0.95 and c["lag"] == pytest.approx(0.5, abs=0.11)
    other = np.cumsum(rng.normal(0, 0.2, len(t)))
    assert abs(cc.coupling((t, pitch), (t, other))["r"]) < 0.2


def test_the_pid_terms_found_by_their_names():
    ids = [f"r/PIDR.{x}" for x in ("Tar", "Act", "P", "I", "D", "FF")] + ["r/PIDP.P", "r/PIDP.I"]
    g = ch.pid_groups(ids)
    assert g["PIDR"] == {"p": "r/PIDR.P", "i": "r/PIDR.I", "d": "r/PIDR.D", "ff": "r/PIDR.FF"}
    assert set(g["PIDP"]) == {"p", "i"}
