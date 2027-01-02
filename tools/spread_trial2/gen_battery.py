"""A NEW generator for the second trial: an electric vehicle's battery pack with its cooling. The load asks a current;
the BMS limits it (it derates on a hot cell or a low voltage); the current drops the voltage, empties the pack and
heats the cells; the cooling controller (2 Hz) drives a pump whose coolant takes the heat to a radiator."""
import math
from typing import Dict, List

import numpy as np

DT = 0.01
CAPACITY, R0, R1, TAU1 = 60.0 * 3600, 0.08, 0.05, 4.0           # As, ohm, ohm, s
C_CELL, C_COOL = 900.0, 1500.0                                  # J/K
EVERY = {"load": 2, "pack": 2, "heat": 25, "bms": 10, "pump": 25, "env": 100}     # steps between two samples of each recorder

DRIVERS = {
    "demand": "the driver / test bench: the load events (step, ramp, smooth change, pulses)",
    "current": "the demand, held under bms.limit, through 60 ms",
    "voltage": "the open-circuit voltage (charge) less pack.current x resistance (a connector fault raises it) and a slow RC part",
    "power": "pack.voltage x pack.current",
    "heat": "pack.current squared x resistance (a connector fault raises it)",
    "soc": "the integral of pack.current",
    "limit": "the BMS: lower when the cell is over 40 degC or the pack under 338 V",
    "cell": "the cells' temperature: heat.heat less what the coolant and the air take",
    "coolant": "the coolant: takes heat from the cells (the flow), gives it to the radiator (ambient)",
    "duty": "the cooling controller (2 Hz): the cell temperature and the pack current",
    "rpm": "the pump: pump.duty through 0.8 s (a pump failure: to zero)",
    "flow": "the coolant flow: pump.rpm",
    "ambient": "the weather: the slow drift event alone",
}


def _load(e: dict, since: float) -> float:
    if since < -1e-9:
        return 0.0
    if e["kind"] == "step":
        return e["amp"]
    if e["kind"] == "burst":                                      # pulses at 4 Hz for a while
        return e["amp"] if since < e["long"] and (since * 4) % 1 < 0.5 else 0.0
    x = min(1.0, since / e["long"])
    return e["amp"] * (x if e["kind"] == "ramp" else 0.5 - 0.5 * math.cos(math.pi * x))


def simulate(events: List[dict], on: frozenset, k: float, seed: int, length: float) -> List[tuple]:
    ev = [e for e in events if e["id"] in on]
    n = int(round(length / DT)) + 1
    names = ("demand", "current", "voltage", "power", "heat", "soc", "limit", "cell", "coolant", "duty", "rpm", "flow", "ambient")
    rec: Dict[str, list] = {x: [] for x in names}
    cur, vrc, soc, cell, cool, rpm, duty, limit = 40.0, 40.0 * R1, 0.80, 33.0, 28.0, 2850.0, 0.57, 250.0
    for i in range(n):
        t = i * DT
        demand, ohm, pump_ok, ambient = 40.0, R0, True, 22.0
        for e in ev:
            kind, since = e["kind"], t - e["at"]
            if kind in ("step", "ramp", "smooth", "burst"):
                demand += _load(e, since)
            elif since < -1e-9:
                continue
            elif kind == "fault" and since < e["long"]:           # a loose connector, again and again
                ohm += e["amp"]
            elif kind == "pump":                                  # the pump stops
                pump_ok = False
            elif kind == "drift":                                 # the day warms
                ambient += e["amp"] * since
        ocv = 330.0 + 70.0 * soc
        volt = ocv - cur * ohm - vrc
        heat = cur * cur * ohm
        flow = rpm * 0.004
        if i % 50 == 0:
            duty = max(0.0, min(1.0, 0.25 + 0.08 * (cell - 30.0) + 0.002 * cur))
        if i % 10 == 0:
            limit = 250.0 - 12.0 * max(0.0, cell - 40.0) - 6.0 * max(0.0, 338.0 - volt)
        now = (demand, cur, volt, volt * cur / 1000, heat, soc * 100, limit, cell, cool, duty * 100, rpm, flow, ambient)
        for key, val in zip(rec, now):
            rec[key].append(val)
        to_cool = (3.0 + 2.5 * flow) * (cell - cool)
        cell += DT * (heat - to_cool - 1.5 * (cell - ambient)) / C_CELL
        cool += DT * (to_cool - 25.0 * (cool - ambient)) / C_COOL
        soc -= DT * cur / CAPACITY
        vrc += DT * (cur * R1 - vrc) / TAU1
        cur += DT * (min(demand, limit) - cur) / 0.06
        rpm += DT * ((5000.0 * duty if pump_ok else 0.0) - rpm) / 0.8
    t = np.round(np.arange(n) * DT, 6)
    rng = np.random.default_rng(seed)
    noise = {"current": 0.6, "voltage": 0.25, "power": 0.25, "heat": 8.0, "cell": 0.05, "coolant": 0.05, "rpm": 15.0, "flow": 0.06, "ambient": 0.04}
    for name in rec:
        y = np.array(rec[name])
        if name in noise:
            y = y + k * noise[name] * rng.standard_normal(n)
        rec[name] = y
    groups = {"load": ("demand",), "pack": ("current", "voltage", "power"), "heat": ("heat", "cell"), "bms": ("soc", "limit"),
              "pump": ("duty", "rpm", "flow", "coolant"), "env": ("ambient",)}
    units = {"demand": " [A]", "current": " [A]", "voltage": " [V]", "power": " [kW]", "heat": " [W]", "soc": " [%]", "limit": " [A]",
             "cell": " [degC]", "coolant": " [degC]", "duty": " [%]", "rpm": " [rpm]", "flow": " [l/min]", "ambient": " [degC]"}
    return [(g, t, {m + units[m]: rec[m] for m in ms}) for g, ms in groups.items()]
