"""EX: the CAN bus example (svcore/example_data/make_can_bus.py) - a car's candump log decoded by the DBC beside it: its
messages and value tables, the planted faults, its checks, its layout (en + he) and written report."""
import json
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from svcore.example_data import make_can_bus as mc  # noqa: E402

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "can_bus")
LOG = os.path.join(EX, "vehicle.log")


def _run():
    from svcore.can_loader import load_can
    return load_can(LOG, "vehicle.log")


def test_the_dbc_decodes_every_message_at_its_rate():
    """Eight messages at their own rates, the tester's ids counted as unknown, value names from VAL_, the multiplexed
    pages, signed and Motorola signals - each read back as the generator wrote it."""
    run, rep = _run()
    assert rep["format"] == "candump" and rep["dbc"] == ["vehicle.dbc"] and rep["unknownIds"] == {"0x7df": 5, "0x7e8": 5}
    assert rep["messages"] == {"WheelSpeeds": 8000, "Motor": 8000, "Drive": 1600, "Brake": 8000, "Steering": 4000,
                               "Battery": 1585, "Thermal": 640, "GPS": 800}
    s = run.signals
    assert s["Drive.gear"].labels == {3: "D", 2: "N", 1: "R", 0: "P"} and s["Brake.wss_fault"].labels[1] == "FL"
    assert len(s["Thermal.motor_temp [degC]"].data) == len(s["Thermal.coolant_temp [degC]"].data) == 320
    d = mc.drive()
    t0 = min(f[0] for f in mc.frames())                                  # the log's time starts at its first frame
    for name, key, res in (("Steering.angle [deg]", "hand", 0.1), ("Motor.torque [Nm]", "torque", 0.1), ("Battery.current [A]", "cur", 0.1)):
        sig = s[name]
        i = np.round((sig.time + t0) / mc.DT).astype(int)
        near = np.min([np.abs(sig.data - d[key][np.clip(i + k, 0, len(d["t"]) - 1)]) for k in (-1, 0, 1)], axis=0)
        assert near.max() <= res / 2 + 1e-6, name                         # Motorola, signed: the values as written
    assert s["Steering.angle [deg]"].data.min() < -200 and s["Battery.current [A]"].data.min() < -100
    from svcore.objects import addable, detect
    found = [c for c in detect([(f"r/{n}", n) for n in s], "r", "vehicle.log")["candidates"] if addable(c)]
    assert [(c["prefix"], c["cls"]) for c in found] == [("GPS", "receiver")]


def test_the_planted_faults():
    run, _rep = _run()
    s = run.signals
    fl, fr, rl = s["WheelSpeeds.fl [km/h]"], s["WheelSpeeds.fr [km/h]"], s["WheelSpeeds.rl [km/h]"]
    drop = fl.time[(fl.data == 0) & (rl.data > 50)]
    assert drop.min() == pytest.approx(95.0, abs=0.03) and drop.max() == pytest.approx(96.0, abs=0.03)
    lock = fr.time[(fr.data < 1) & (rl.data > 20)]
    assert lock.min() == pytest.approx(125.6, abs=0.2) and lock.max() == pytest.approx(126.3, abs=0.1)
    f = s["Brake.wss_fault"]
    assert f.time[f.data == 1].min() == pytest.approx(95.12, abs=0.03) and set(f.data[f.time > 96]) == {1}
    st = s["Brake.abs_state"]
    assert set(st.data[st.time < 95]) == {0} and set(st.data[st.time > 95.2]) == {2}
    b = s["Battery.voltage [V]"].time
    gap = np.diff(b).argmax()
    assert b[gap] == pytest.approx(141.9, abs=0.05) and b[gap + 1] == pytest.approx(143.5, abs=0.05)
    assert np.diff(s["Motor.speed [rpm]"].time).max() < 0.03                # the other messages went on


def test_the_checks():
    """Its checks file beside the log: the front wheels and the sensor fault fail at 95 s; the conditions named by the
    DBC's value tables (gear P, mode ECO) and the rest pass."""
    from app import checks as ck
    path = ck.checks_file_for(LOG)
    assert path.endswith("vehicle.checks.json")
    res = {r["name"]: r for r in ck.run_checks(LOG, ck.load_checks(path))["results"]}
    failed = sorted(n for n, r in res.items() if r["status"] == "fail")
    assert failed == ["Front wheel speeds agree within 5 km/h", "No wheel-speed sensor fault"], res
    assert all(r["status"] == "pass" for n, r in res.items() if n not in failed)
    assert res["No wheel-speed sensor fault"]["first"] == pytest.approx(95.12, abs=0.03)


@pytest.mark.parametrize("lang,suffix", [("en", ""), ("he", ".he")])
def test_the_layout_and_report_fit_the_log(lang, suffix):
    from app.autoreport import prepare
    from app.reportdoc import field_context
    from app.store import Store
    from svcore import templates as tplm
    from svcore.docfields import evaluate_fields
    with open(os.path.join(EX, f"vehicle.template{suffix}.json"), encoding="utf-8") as f:
        tpl = json.load(f)
    with open(os.path.join(EX, f"vehicle_report{suffix}.md"), encoding="utf-8") as f:
        assert tpl["report"]["text"] == f.read()
    assert tpl["id"].endswith(f"-{lang}")
    st = Store()
    rid = st.open_file(LOG).id
    runs = st.list()
    bind = tplm.auto_bind(tplm.expand(tpl, [tpl]), runs)
    assert bind["can"] == rid
    res = tplm.resolve(tpl, [tpl], bind, runs)
    assert res["missing"] == [] and res["dropped"] == [] and len(res["tabs"]) == 4
    obj = res["tabs"][0]["plots"][0]["objects"][0]
    assert obj["lat"].endswith("GPS.lat [deg]") and obj["alt"].endswith("GPS.alt [m]") and obj["colorSig"].endswith("Drive.vehicle_speed [km/h]")
    assert res["tabs"][1]["sharedStates"] == [f"{rid}/Brake.abs_state", f"{rid}/Brake.wss_fault"]
    _, items, problems = prepare(st, tpl["report"]["text"], [rid], lang)
    assert problems == [] and not [it for it in items if it.get("error")]
    assert {it["part"] for it in items if it["kind"] == "part"} == {"toc", "summary", "trajectory", "states", "moments", "requirements",
                                                                    "tracking", "overview"}
    values = [it for it in items if it["kind"] == "value"]
    out = evaluate_fields(values, field_context(st))
    assert not [r for r in out if r.get("error")]
    text = {v["src"].strip(): r["text"] for v, r in zip(values, out)}
    assert text["max({Drive.vehicle_speed [km/h]}) :.0f"] == "85" and text["samples({Battery.voltage [V]}) :,.0f"] == "1,585"


def test_the_multiplexer_switch_is_a_state_not_a_signal_to_judge():
    """FI 7: Thermal.page (the DBC's `M`) is marked as the switch; the automatic checks find no oscillation in it."""
    from svcore import autocheck
    run, _rep = _run()
    assert run.signals["Thermal.page"].role == "mux" and run.signals["Thermal.motor_temp [degC]"].role is None
    assert not [r for r in autocheck.scan(run) if "page" in str(r.get("vals", {}).get("sig", ""))]
