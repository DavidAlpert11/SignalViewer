"""IN6: the physical model fitted from a recording (svcore/identify.py) and the report part [[chain identify]]."""
import os

import numpy as np
import pytest

from app.reportparts import expand_all
from app.reportparts_chain import run_chain
from app.store import Store
from svcore import identify as idn

BRIDGE = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "bridge_inspection")


def test_a_straight_line_with_its_interval_and_the_part_it_did_not_see():
    rng = np.random.default_rng(3)
    x = rng.normal(size=4000)
    f = idn.ols(x, 2.5 * x + 1.0 + rng.normal(scale=0.5, size=4000))
    assert f is not None and f["coef"][0] == pytest.approx(2.5, abs=0.05) and f["coef"][1] == pytest.approx(1.0, abs=0.05)
    assert f["r2"] > 0.9 and f["r2test"] > 0.9 and 1.96 * np.sqrt(f["cov"][0, 0]) < 0.05
    noise = idn.ols(x, rng.normal(size=4000))                      # no relation: said so, not a number to trust
    assert noise is not None and noise["r2"] < 0.05 and noise["r2test"] < 0.05
    assert idn.ols(x[:10], x[:10]) is None                         # too few samples to fit anything


def _recording(tau=0.2, drag=0.3, hover=0.5, n=6000, dt=0.02, seed=1):
    """a body flying north and back with a known first-order roll loop, linear drag and thrust: the plan and the reader"""
    rng = np.random.default_rng(seed)
    t = np.arange(n) * dt
    vn = 4.0 * np.sin(2 * np.pi * t / 20.0)
    climb = 0.8 * np.sin(2 * np.pi * t / 7.0)                      # the vertical acceleration (up)
    pitch = -np.degrees((np.gradient(vn, t) + drag * vn) / 9.80665)
    cmd = 10.0 * np.sign(np.sin(2 * np.pi * t / 6.0))
    roll = np.zeros(n)
    for k in range(1, n):
        roll[k] = roll[k - 1] + (cmd[k - 1] - roll[k - 1]) * dt / tau
    sig = {"r/s.roll": 0 * t, "r/s.pitch": pitch, "r/s.yaw": 0 * t, "r/s.vn": vn, "r/s.ve": 0 * t, "r/s.vd": -np.cumsum(climb) * dt,
           "r/acc_x": -drag * vn + rng.normal(scale=0.05, size=n), "r/acc_y": rng.normal(scale=0.05, size=n),
           "r/acc_z": -(9.80665 + climb) / np.cos(np.radians(pitch)) + rng.normal(scale=0.05, size=n),
           "r/mix.thrust": hover * (9.80665 + climb) / (9.80665 * np.cos(np.radians(pitch))),
           "r/ctrl.roll_cmd": cmd, "r/ctrl.roll": roll + rng.normal(scale=0.05, size=n)}
    picks = {k: {"id": "r/s." + k} for k in ("roll", "pitch", "yaw", "vn", "ve", "vd")}
    plan = {"truth": {"name": "s", "picks": picks}, "navigation": [], "mixer": {"inputs": {"thrust": "r/mix.thrust"}},
            "sensors": [{"quantity": "acc", "name": "acc_" + a, "id": "r/acc_" + a} for a in "xyz"],
            "loops": [{"layer": "control", "kind": "roll", "name": "ctrl.roll", "setpoint": "r/ctrl.roll_cmd", "measured": "r/ctrl.roll"}]}
    return plan, lambda i: (t, sig[i])


def test_the_values_a_recording_was_made_with_come_back():
    out = idn.fit(*_recording(tau=0.2, drag=0.3, hover=0.5))
    rows = {r["key"]: r for r in out["rows"]}
    assert out["state"] == "s" and out["imu"] and set(out["missing"]) == {"roll", "pitch", "yaw"}
    assert rows["lag.ctrl.roll"]["value"] == pytest.approx(0.2, rel=0.08) and rows["lag.ctrl.roll"]["found"]
    assert rows["drag.x"]["value"] == pytest.approx(0.3, rel=0.05) and rows["drag.x"]["found"] and "drag.y" not in rows   # never flew sideways
    assert rows["thrust.hover"]["value"] == pytest.approx(0.5, rel=0.02) and rows["thrust.gain"]["value"] == pytest.approx(9.80665 / 0.5, rel=0.05)
    for r in rows.values():
        assert r["ci"] > 0 and r["n"] > 100


def test_the_flight_against_the_simulation_is_a_factor_on_the_model():
    sim, real = idn.fit(*_recording(0.2, 0.3, 0.5)), idn.fit(*_recording(0.3, 0.3, 0.6, seed=2))
    cmp_ = {r["key"]: r for r in idn.compare(sim["rows"], real["rows"])}
    assert cmp_["lag.ctrl.roll"]["differs"] and cmp_["lag.ctrl.roll"]["factor"] == pytest.approx(1.5, rel=0.1)
    assert cmp_["thrust.hover"]["differs"] and cmp_["thrust.hover"]["factor"] == pytest.approx(1.2, rel=0.03)
    assert not cmp_["drag.x"]["differs"] and cmp_["drag.x"]["factor"] == pytest.approx(1.0, abs=0.1)     # the same drag: no correction
    fix = idn.corrections(list(cmp_.values()))
    assert set(fix) == {"lag.ctrl.roll", "thrust.hover", "thrust.gain"} and fix["thrust.hover"]["multiply"] == pytest.approx(1.2, rel=0.03)
    same = idn.compare(sim["rows"], idn.fit(*_recording(0.2, 0.3, 0.5, seed=5))["rows"])
    assert same and not any(r["differs"] for r in same)            # the same vehicle, another noise: nothing to correct


def _part(rids):
    return {"kind": "part", "part": "chain", "arg": "identify", "opts": [], "runs": list(rids)}


def test_the_bridge_example_what_the_flight_says_about_the_model():
    s = Store()
    sim, field = (s.open_file(os.path.join(BRIDGE, f)).id for f in ("sim_run.csv", "field_test.csv"))
    r = run_chain(s, field, None, "en", series=True)
    rows = {x["key"]: x for x in idn.fit(r["_plan"], r["_read"])["rows"]}
    assert rows["thrust.hover"]["value"] == pytest.approx(0.58, abs=0.01) and rows["drag.y"]["value"] == pytest.approx(0.40, rel=0.1)
    items = [_part([sim, field])]
    md = expand_all(s, "⟦0⟧", items, "en")[0]
    assert "is taken as the model's simulation" in md and "Factor on the model" in md and '"thrust.hover"' in md and '"multiply": 1.16' in md
    assert "Drag, sideways" in md and "×1.5" in md and "Time constant - gimbal.pitch" in md and "agrees" in md
    assert "Looked for and not found" in md and "keep a correction only when a second flight" in md
    one = expand_all(s, "⟦0⟧", [_part([field])], "en")[0]
    assert "R² unseen" in one and "Command that holds the weight (hover)" in one and "Factor on the model" not in one
    he = expand_all(s, "⟦0⟧", [_part([sim, field])], "he")[0]
    assert "מקדם על המודל" in he and "גרר, הצידה" in he


def test_a_fall_with_the_drag_the_recording_shows():
    """IN8: a recording that ends in the air and has no parameters file - the fall uses the drag fitted from it"""
    import math

    from svcore import ballistic as bl
    from svcore import chain as ch
    s0 = {"t": 0.0, "lat": 32.0, "lon": 34.0, "alt": 100.0, "vn": 20.0, "ve": 0.0, "vd": 0.0}
    free, held = bl.fly(s0, 0.0)["impact"], bl.fly(s0, 0.0, lin=0.3)["impact"]
    assert free["distance"] == pytest.approx(20.0 * math.sqrt(200.0 / 9.80665), rel=0.01)
    assert held["distance"] == pytest.approx(20.0 / 0.3 * (1 - math.exp(-0.3 * held["fall"])), rel=0.01) and held["fall"] > free["fall"]
    plan, read = _recording(drag=0.3, n=5750)                                # ends moving at 4 m/s
    t = read("r/s.vn")[0]
    extra = {"r/s.lat": 32.0 + np.cumsum(read("r/s.vn")[1]) * 0.02 / 111320.0, "r/s.lon": 34.0 + 0 * t, "r/s.alt": np.minimum(120.0, 4.0 * t)}      # climbs from the ground, ends 120 m up
    read2 = lambda i: (t, extra[i]) if i in extra else read(i)                # noqa: E731
    for k in ("lat", "lon", "alt"):
        plan["truth"]["picks"][k] = {"id": "r/s." + k}
    o = ch.options()
    end = ch.end_of_recording(plan["truth"], read2, o, {}, plan)
    assert end is not None and end["numbers"]["lin"] == pytest.approx(0.3, rel=0.1) and end["why"][0][1]["drag"] == "lin"
    assert ch.end_of_recording(plan["truth"], read2, o, {})["why"][0][1]["drag"] == "none"          # nothing to fit from: said so
    with_model = ch.end_of_recording(plan["truth"], read2, o, {"mass": 2.0, "aero.CD0": 0.5, "aero.S": 0.1}, plan)
    assert with_model["why"][0][1]["drag"] == "bc" and with_model["numbers"]["lin"] == 0.0       # the model's own drag comes first


def test_the_report_opens_with_what_is_checked_and_how():
    s = Store()
    field = s.open_file(os.path.join(BRIDGE, "field_test.csv")).id
    part = {"kind": "part", "part": "chain", "arg": "method", "opts": [], "runs": [field]}
    md = expand_all(s, "⟦0⟧", [part], "en")[0]
    assert "**The method.**" in md and "What is checked, and how" in md and "**The verdicts.**" in md
    assert "| Model data | – not recorded |" in md and "<name>.model.json" in md                    # what to record when it is not there
    assert "coverage ≥ 90 %" in md and "| Mission | ✔ 3 checked |" in md
    # the navigation: against what and from how much it is judged, the numbers the check itself uses
    from svcore import nav_judge as nj
    assert "the median of the position's error over %g s" % nj.WINDOW in md and "over %g × the median error of the vehicle's GNSS" % nj.TIMES in md
    assert "over %g × the uncertainty the filter logs of itself" % nj.SIGMAS in md and "1.7 % in doubt" in md and "your own limits" not in md
    gnc = s.open_file(os.path.join(BRIDGE, "..", "gnc_end_to_end", "mission_run.csv")).id
    he = expand_all(s, "⟦0⟧", [dict(part, runs=[gnc])], "he")[0]
    assert "**השיטה.**" in he and "משימה" not in he.split("**ההכרעות.**")[0].split("|---|")[1]     # no site file: no mission row


def test_a_sensors_noise_fitted_from_the_flight():
    """IN6: each sensor's noise (1 sigma against the truth, bias and delay out) is a parameter of the fit - the field's
    barometer is about five times noisier than the simulation's, its rangefinder as modelled"""
    s = Store()
    sim, field = (s.open_file(os.path.join(BRIDGE, f)).id for f in ("sim_run.csv", "field_test.csv"))
    rows = {}
    for rid in (sim, field):
        r = run_chain(s, rid, None, "en", series=True)
        rows[rid] = {x["key"]: x for x in idn.fit(r["_plan"], r["_read"])["rows"] if x["key"].startswith("noise.")}
    assert rows[sim]["noise.baro.alt"]["value"] == pytest.approx(0.1, rel=0.1) and rows[sim]["noise.baro.alt"]["unit"] == "m"
    assert rows[field]["noise.baro.alt"]["value"] == pytest.approx(0.5, rel=0.1) and rows[field]["noise.baro.alt"]["found"]
    cmp = {c["key"]: c for c in idn.compare(list(rows[sim].values()), list(rows[field].values()))}
    assert cmp["noise.baro.alt"]["differs"] and cmp["noise.baro.alt"]["factor"] == pytest.approx(5.0, rel=0.15)
    assert not cmp["noise.lidar.range"]["differs"]
    md = expand_all(s, "⟦0⟧", [_part([sim, field])], "en")[0]
    assert "Noise (1 sigma) - baro.alt" in md and "set the sensor model's noise to the flight's value" in md
    assert '"noise.baro.alt"' in md
