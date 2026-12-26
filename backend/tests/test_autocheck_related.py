"""WA-2 (the whole-app review, 2026-12-24): two signals named as a pair are not judged as a loop when they have nothing in
common, and a command nobody gives in a mode is no lost data."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore import autocheck as ac  # noqa: E402
from svcore.csv_loader import load_csv  # noqa: E402

T = np.arange(0, 60, 0.01)


def _codes(cmd, meas):
    return {r["code"]: r["level"] for r in ac.pair(("x_cmd", T, cmd), ("x", T, meas))}


@pytest.mark.parametrize("kind", ["white", "walk"])
def test_unrelated_noise_is_asked_about_never_called_a_loops_error(kind):
    r = np.random.default_rng(3)
    make = (lambda: r.normal(0, 1, T.size)) if kind == "white" else (lambda: np.cumsum(r.normal(0, 0.05, T.size)))
    wrong = sum(_codes(make(), make()) == {"tracking": "warning"} for _ in range(100))
    assert wrong <= 3                                            # it was 100 of 100


@pytest.mark.parametrize("bad", ["late", "weak", "offset", "noisy", "reversed", "swinging"])
def test_a_loop_that_answers_badly_is_still_a_loop(bad):
    r = np.random.default_rng(5)
    cmd = 10 * np.sin(2 * np.pi * T / 7) + 4 * np.sin(2 * np.pi * T / 2.3)
    meas = {"late": np.interp(T - 1.2, T, cmd), "weak": 0.3 * cmd, "offset": cmd + 6, "noisy": cmd + r.normal(0, 16, T.size), "reversed": -cmd,
            "swinging": 0.8 * cmd + 12 * np.sin(2 * np.pi * T * 0.9)}[bad]            # held about its command, swinging hard
    assert _codes(cmd, meas + r.normal(0, 0.05, T.size))["tracking"] == "warning"


def test_a_dead_actuator_is_not_hidden():
    r = np.random.default_rng(6)
    cmd = 10 * np.sin(2 * np.pi * T / 7)
    out = _codes(cmd, r.normal(0, 0.02, T.size))                 # the sensor's noise only: nothing answers
    assert out == {"noRelation": "warning"}
    assert _codes(cmd, np.zeros(T.size)) == {"tracking": "warning"}


def _file(tmp_path, hole):
    p = tmp_path / "a.csv"
    rows = ["time,mode,roll_cmd,roll"]
    for i in range(600):
        t = i * 0.1
        mode = "AUTO" if t < 20 else "MANUAL" if t < 30 else "AUTO"
        v = 5 * np.sin(t)
        rows.append(f"{t:.1f},{mode},{'' if hole(t) else f'{v:.4f}'},{v + 0.01 * (i % 3):.4f}")
    p.write_text("\n".join(rows) + "\n")
    return {f["code"]: f for f in ac.scan(load_csv(str(p), [str(p)]))}


def test_a_command_nobody_gives_in_a_mode_is_no_lost_data(tmp_path):
    f = _file(tmp_path, lambda t: 20 <= t < 30)
    assert "nonFinite" not in f and f["noCommand"]["level"] == "ok"
    assert f["noCommand"]["vals"] == {"modes": "MANUAL", "list": "roll_cmd"}


def test_a_hole_inside_a_mode_is_still_a_hole(tmp_path):
    f = _file(tmp_path, lambda t: 23 <= t < 26)
    assert f["noSamples"]["level"] == "warning" and "nonFinite" not in f and "noCommand" not in f
