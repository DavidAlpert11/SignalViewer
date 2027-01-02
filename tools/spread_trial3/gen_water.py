"""A NEW generator for the third trial: a small water-treatment loop. A tank is filled through a motorized valve from a
pumped header and held at its level (1 Hz); what leaves it is dosed with acid to a set pH and warmed to a set temperature
(both 0.5 Hz). Pipes delay what the dose and the heater do. Every event acts on one physical input, so any can be left out."""
import math
from collections import deque
from typing import Dict, List

import numpy as np

DT = 0.01
AREA, CV, CO = 200.0, 4.9, 8.0              # litres per metre of level, the inlet's and outlet's flow coefficients
DOSE_K, MIXER, DOSE_PIPE, HEAT_PIPE = 0.78, 25.0, 8.0, 6.0       # -, litres, s, s
EVERY = {"ops": 50, "ctl": 20, "valve": 5, "pump": 1, "tank": 20, "quality": 100, "thermal": 200}

DRIVERS = {
    "level_set": "the operator: the level set point events",
    "ph_set": "the operator: the pH set point events",
    "temp_set": "the operator: the temperature set point events",
    "demand": "the consumer: the demand events (the outlet valve's opening)",
    "valve_cmd": "the level controller (1 Hz): level_set less tank.level",
    "dose_cmd": "the pH controller (0.5 Hz): quality.ph less ph_set",
    "heat_cmd": "the temperature controller (0.5 Hz): temp_set less thermal.temp",
    "position": "the inlet valve's actuator: to ctl.valve_cmd, at most 8 % each second",
    "flow_in": "valve.position and the header's pressure",
    "pressure": "the supply pump's header: the supply faults, less the flow drawn; cavitation shakes it",
    "current": "the supply pump's motor: the flow drawn; cavitation shakes it",
    "vibration": "the pump's casing: cavitation alone",
    "level": "the tank: valve.flow_in less tank.flow_out",
    "flow_out": "tank.demand and the level",
    "dose_flow": "ctl.dose_cmd through the dosing pump (1.5 s)",
    "ph": "the dose (8 s of pipe later), the raw water's pH and the flow; a probe of 3 s",
    "heater_power": "ctl.heat_cmd through 2 s",
    "temp": "the raw water's temperature and heater_power over the flow, 6 s of pipe later",
}


def _extra(e: dict, since: float) -> float:
    if since < -1e-9:
        return 0.0
    if e["kind"] == "step":
        return e["amp"]
    x = min(1.0, since / e["long"])
    return e["amp"] * (x if e["kind"] == "ramp" else 0.5 - 0.5 * math.cos(math.pi * x))


def simulate(events: List[dict], on: frozenset, k: float, seed: int, length: float) -> List[tuple]:
    ev = [e for e in events if e["id"] in on]
    n = int(round(length / DT)) + 1
    names = ("level_set", "ph_set", "temp_set", "demand", "valve_cmd", "dose_cmd", "heat_cmd", "position", "flow_in", "pressure",
             "current", "vibration", "level", "flow_out", "dose_flow", "ph", "heater_power", "temp")
    rec: Dict[str, list] = {x: [] for x in names}
    level, pos, q_in, press, dose, power, mixed, probe, temp_in, temp = 1.5, 50.0, 4.9, 4.0, 5.0, 10.0, 0.2, 7.24, 40.0, 40.0
    valve_cmd, integ, dose_cmd, dose_i, heat_cmd, heat_i = 50.0, 50.0, 50.0, 50.0, 40.0, 40.0
    dose_pipe = deque([dose] * int(DOSE_PIPE / DT))
    heat_pipe = deque([temp] * int(HEAT_PIPE / DT))
    for i in range(n):
        t = i * DT
        sp, ph_sp, t_sp, demand, supply, raw, raw_t, cav = 1.5, 7.24, 40.0, 50.0, 4.0, 1.0, 15.0, 0.0
        for e in ev:
            of, since = e["what_of"], t - e["at"]
            if of == "level_set":
                sp += _extra(e, since)
            elif of == "ph_set":
                ph_sp += _extra(e, since)
            elif of == "temp_set":
                t_sp += _extra(e, since)
            elif of == "demand":
                demand += _extra(e, since)
            elif of == "raw_ph":
                raw += _extra(e, since)
            elif since < -1e-9:
                continue
            elif of == "supply" and since < e["long"]:          # the header's supply falls, again and again
                supply -= e["amp"]
            elif of == "cavitation" and since < e["long"]:
                cav += e["amp"] * math.sin(2 * math.pi * 17.0 * since + 1.0)
            elif of == "warming":                                 # the raw water warms slowly
                raw_t += e["amp"] * since
        if i % 100 == 0:
            err = sp - level
            integ = max(0.0, min(100.0, integ + 6.0 * err))
            valve_cmd = max(0.0, min(100.0, integ + 120.0 * err))
        if i % 200 == 0:
            err = probe - ph_sp
            dose_i = max(0.0, min(100.0, dose_i + 7.0 * err))
            dose_cmd = max(0.0, min(100.0, dose_i + 25.0 * err))
            err = t_sp - temp
            heat_i = max(0.0, min(100.0, heat_i + 0.1 * err))
            heat_cmd = max(0.0, min(100.0, heat_i + 0.5 * err))
        q_out = CO * demand / 100 * math.sqrt(max(level, 0.0))
        now = (sp, ph_sp, t_sp, demand, valve_cmd, dose_cmd, heat_cmd, pos, q_in, press, 3.0 + 0.4 * q_in + 0.8 * cav, 1.5 * abs(cav) + 0.2,
               level, q_out, dose, probe, power, temp)                # what is there at t; the step to t + DT comes after
        pos += DT * max(-8.0, min(8.0, 4.0 * (valve_cmd - pos)))
        header = supply - 0.05 * (q_in - 4.9) + 0.25 * cav
        flow_in = CV * pos / 100 * math.sqrt(max(press, 0.0))
        press += DT * (header - press) / 0.15
        level += DT * (q_in - q_out) / AREA
        q_in += DT * (flow_in - q_in) / 0.3
        flow = max(q_out, 0.5)
        dose_pipe.append(dose)
        mixed += DT * (flow * (raw - mixed) - DOSE_K * dose_pipe.popleft()) / MIXER
        probe += DT * (7.0 + 1.2 * mixed - probe) / 3.0
        dose += DT * (dose_cmd * 0.1 - dose) / 1.5
        heat_pipe.append(temp_in)
        temp = heat_pipe.popleft()
        temp_in += DT * (raw_t + power * 12.25 / flow - temp_in) / 4.0
        power += DT * (heat_cmd * 0.25 - power) / 2.0                # kW
        for key, val in zip(rec, now):
            rec[key].append(val)
    t = np.round(np.arange(n) * DT, 6)
    rng = np.random.default_rng(seed)
    noise = {"position": 0.15, "flow_in": 0.04, "pressure": 0.02, "current": 0.05, "vibration": 0.02, "level": 0.003, "flow_out": 0.04,
             "dose_flow": 0.03, "ph": 0.01, "heater_power": 0.05, "temp": 0.05}
    for name in rec:
        y = np.array(rec[name], dtype=float)
        if name in noise:
            y = y + k * noise[name] * rng.standard_normal(n)
        rec[name] = y
    groups = {"ops": ("level_set", "ph_set", "temp_set", "demand"), "ctl": ("valve_cmd", "dose_cmd", "heat_cmd"),
              "valve": ("position", "flow_in"), "pump": ("pressure", "current", "vibration"), "tank": ("level", "flow_out"),
              "quality": ("dose_flow", "ph"), "thermal": ("heater_power", "temp")}
    units = {"level_set": " [m]", "temp_set": " [degC]", "demand": " [%]", "valve_cmd": " [%]", "dose_cmd": " [%]", "heat_cmd": " [%]",
             "position": " [%]", "flow_in": " [l/s]", "pressure": " [bar]", "current": " [A]", "vibration": " [g]", "level": " [m]",
             "flow_out": " [l/s]", "dose_flow": " [ml/s]", "heater_power": " [kW]", "temp": " [degC]"}
    return [(g, t, {m + units.get(m, ""): rec[m] for m in ms}) for g, ms in groups.items()]
