"""GN6: units, frames, wrapping and time bases across the chain - svcore/chain_units.py on known pairs"""
import math

import numpy as np

from svcore import chain_units as cu

T = np.arange(0, 120, 0.1)
ROLL = 20 * np.sin(0.2 * T) + 5 * np.sin(0.9 * T)          # degrees


def codes(c):
    return [k for k, _ in cu.findings(c, 0.5)]


def test_the_same_signal_finds_nothing():
    c = cu.compare(T, ROLL, T, ROLL + np.random.default_rng(0).normal(0, 0.1, len(T)))
    assert codes(c) == [] and abs(c["scale"] - 1) < 0.01


def test_degrees_against_radians_and_its_needle():
    c = cu.compare(T, ROLL, T, np.radians(ROLL))
    assert codes(c) == ["unitPair"] and c["factor"][1] == "deg → rad"
    # one short stretch only in the wrong unit is still a sound pair overall - the fit sees the mass, not the needle
    b = ROLL.copy()
    b[500:503] = np.radians(b[500:503])
    assert "unitPair" not in codes(cu.compare(T, ROLL, T, b))


def test_km_h_against_m_s_and_feet_apart():
    v = 20 + 3 * np.sin(0.1 * T)
    assert cu.compare(T, v, T, v * 3.6)["factor"][1] == "m/s → km/h"
    assert cu.compare(T, v, T, v * 3.28084)["factor"][1] == "m → ft"


def test_up_against_down_and_height_above_home():
    h = 100 + 30 * np.sin(0.05 * T)
    assert codes(cu.compare(T, h, T, -h, height=True)) == ["frameSign"]
    assert codes(cu.compare(T, h, T, h + 412.0, height=True)) == ["heightRef"]
    assert codes(cu.compare(T, h, T, h + 2.0, height=True)) == []


def test_wrapping_180_against_360():
    hdg = (40 * T) % 360                                  # turning circles, 0-360
    other = (hdg + 180) % 360 - 180                       # the same, ±180
    c = cu.compare(T, hdg, T, other, wraps=True)
    assert codes(c) == ["wrapMix"] and abs(c["scale"] - 1) < 0.01


def test_milliseconds_and_a_delay_between_stages():
    assert codes(cu.compare(T, ROLL, T * 1000, ROLL)) == ["timeBase"]
    late = np.interp(T - 0.8, T, ROLL)
    c = cu.compare(T, ROLL, T, late)
    assert codes(c) == ["stageLag"] and abs(c["lag"] - 0.8) < 0.15


def test_north_and_east_swapped():
    n, e = 50 * np.sin(0.3 * T), 80 * np.cos(0.17 * T)
    assert cu.swapped(n, e, e, n) and not cu.swapped(n, e, n, e)


def _plan(ins_roll, ins_alt):
    from svcore import chain as ch
    sig = {"r/6dof.att.roll": (T, ROLL), "r/ins.att.roll": (T, ins_roll), "r/6dof.alt": (T, 100 + 20 * np.sin(0.04 * T)),
           "r/ins.alt": (T, ins_alt)}
    p = {"truth": {"prefix": "6dof"}, "navigation": [{"prefix": "ins"}], "sensors": [], "loops": []}
    return ch.units_across(p, sig.__getitem__, list(sig), ch.options({}))


def test_units_across_names_both_signals_in_the_later_stage():
    alt = 100 + 20 * np.sin(0.04 * T)
    out = _plan(np.radians(ROLL), alt)
    el = out["navigation"][0]
    assert el["status"] == "doubt" and el["element"] == "6dof.att.roll ↔ ins.att.roll"
    assert el["why"][0][0] == "unitPair" and el["why"][0][1]["b"] == "ins.att.roll"
    out = _plan(ROLL, -alt)
    assert [w[0] for w in out["navigation"][0]["why"]] == ["frameSign"]


def test_units_across_finds_nothing_in_a_sound_chain():
    out = _plan(ROLL, 100 + 20 * np.sin(0.04 * T))
    assert [(e["status"], e["why"][0][0], e["numbers"]["pairs"]) for e in out["navigation"]] == [("ok", "unitsOk", 2)]
