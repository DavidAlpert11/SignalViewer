"""A NEW generator for the second trial: a hydraulic press. A position controller (100 Hz) drives a proportional valve;
the valve's spool lags its command; the flow through it fills the two chambers of a cylinder from a pump with a relief
valve; the pressures move a ram that meets a workpiece. Every event acts on one physical input, so any can be left out."""
import math
from typing import Dict, List

import numpy as np

DT, CTRL = 0.0005, 20                       # the simulation's step, and the steps between two control ticks (10 ms)
A, STROKE, V0, BETA, MASS, DAMP = 5e-3, 0.30, 1e-3, 7e8, 200.0, 3e4
P_SET, Q_PUMP, K_VALVE, K_RELIEF, V_SUPPLY = 160e5, 1.5e-3, 4.2e-7, 1e-9, 2e-3
X_TOUCH, K_WORK = 0.160, 4e5                # where the ram meets the workpiece (m), and its stiffness (N/m)
EVERY = {"ctrl": 20, "valve": 4, "ram": 10, "pump": 40, "oil": 200}     # steps between two samples of each recorder

DRIVERS = {
    "pos_cmd": "the press program: the command events (step, ramp, smooth move)",
    "valve_cmd": "the controller: pos_cmd less the ram position (100 Hz), so pos_cmd, then ram.pos",
    "spool": "valve_cmd through the spool's lag of 8 ms; a sticking-contaminant fault adds an offset to it",
    "p_a": "chamber A: the flow through the spool (spool, p_supply) less the ram's motion and the leak across the piston",
    "p_b": "chamber B: the flow through the spool (spool, p_supply) and the ram's motion and the leak across the piston",
    "p_supply": "the pump (its dips and ripple) less what the valve draws (spool) and the relief valve",
    "pos": "the ram: p_a - p_b, damping, the workpiece and the outside load",
    "vel": "the ram: as ram.pos, its rate",
    "force": "the load cell: the workpiece (ram.pos past its face) and the outside load",
    "current": "the pump motor: the pump's flow times p_supply, through 50 ms",
    "temp": "the oil: warms with the leak and relief losses, cools to the room (very slow)",
}


def _command(e: dict, t: float) -> float:
    u = t - e["at"]
    if u < 0:
        return 0.0
    if e["kind"] == "step":
        return e["amp"]
    x = min(1.0, u / e["long"])
    return e["amp"] * (x if e["kind"] == "ramp" else 0.5 - 0.5 * math.cos(math.pi * x))


def simulate(events: List[dict], on: frozenset, k: float, seed: int, length: float) -> List[tuple]:
    """[(group, t, {signal: values})]. `on`: the ids of the events that happen; `k`: the noise, times."""
    ev = [e for e in events if e["id"] in on]
    n = int(round(length / DT)) + 1
    rec: Dict[str, list] = {x: [] for x in ("pos_cmd", "valve_cmd", "spool", "p_a", "p_b", "p_supply", "pos", "vel", "force", "current", "temp")}
    x, v, spool, u, pa, pb, ps, temp = 0.10, 0.0, 0.0, 0.0, P_SET / 2, P_SET / 2, P_SET + 3.75e5, 40.0
    cur = 2.0 + Q_PUMP * ps / 3e4
    for i in range(n):
        t = i * DT
        pump, ripple, offset, outside, leak = 1.0, 0.0, 0.0, 0.0, 2e-12
        cmd = 0.10
        for e in ev:
            kind, since = e["kind"], t - e["at"]
            if kind in ("step", "ramp", "smooth"):
                cmd += _command(e, t)
            elif since < -1e-9:
                continue
            elif kind == "burst" and since < e["long"]:                  # the pump cavitates: its flow shakes
                ripple += e["amp"] * math.sin(2 * math.pi * 37.0 * since + 1.0)
            elif kind == "fault" and since < e["long"]:                  # a contaminant in the spool, again and again
                offset += e["amp"]
            elif kind == "dip" and since < e["long"]:                    # the pump's supply falls
                pump -= e["amp"]
            elif kind == "load":                                          # something is put on the ram
                outside += e["amp"]
            elif kind == "drift":                                         # the seal wears: the leak grows slowly
                leak += e["amp"] * since
        work = K_WORK * max(0.0, x - X_TOUCH)
        if i % CTRL == 0:
            u = max(-1.0, min(1.0, 25.0 * (cmd - x)))
        now = (cmd * 1000, u, spool, pa / 1e5, pb / 1e5, ps / 1e5, x * 1000, v * 1000, (work + outside) / 1000, cur, temp)
        for key, val in zip(rec, now):
            rec[key].append(val)
        s = max(-1.0, min(1.0, spool))
        if s >= 0:
            qa, qb = K_VALVE * s * math.sqrt(max(ps - pa, 0.0)), -K_VALVE * s * math.sqrt(max(pb, 0.0))
        else:
            qa, qb = K_VALVE * s * math.sqrt(max(pa, 0.0)), -K_VALVE * s * math.sqrt(max(ps - pb, 0.0))
        draw = qa if s >= 0 else qb
        flow = Q_PUMP * (pump + ripple)
        relief = K_RELIEF * max(ps - P_SET, 0.0) + (Q_PUMP if ps > P_SET else 0.0) * min(1.0, max(ps - P_SET, 0.0) / 5e5)
        across = leak * (pa - pb)
        pa += DT * BETA / (V0 + A * x) * (qa - A * v - across)
        pb += DT * BETA / (V0 + A * (STROKE - x)) * (qb + A * v + across)
        ps += DT * BETA / V_SUPPLY * (flow - draw - relief)
        ps = max(ps, 0.0)
        v += DT * (A * (pa - pb) - DAMP * v - work - outside) / MASS
        x += DT * v
        spool += DT * (u + offset - spool) / 0.008
        cur += DT * (2.0 + flow * ps / 3e4 - cur) / 0.05
        temp += DT * (abs(across * (pa - pb)) * 2e-5 + relief * ps * 2e-6 - (temp - 40.0) * 2e-3)
    t = np.round(np.arange(n) * DT, 6)
    rng = np.random.default_rng(seed)
    noise = {"spool": 0.004, "p_a": 0.35, "p_b": 0.35, "p_supply": 0.6, "pos": 0.03, "vel": 0.8, "force": 0.05, "current": 0.08, "temp": 0.03}
    for name in rec:
        y = np.array(rec[name])
        if name in noise:
            y = y + k * noise[name] * rng.standard_normal(n)
        rec[name] = y
    names = {"ctrl": ("pos_cmd", "valve_cmd"), "valve": ("spool", "p_a", "p_b", "p_supply"), "ram": ("pos", "vel", "force"), "pump": ("current",),
             "oil": ("temp",)}
    units = {"pos_cmd": " [mm]", "p_a": " [bar]", "p_b": " [bar]", "p_supply": " [bar]", "pos": " [mm]", "vel": " [mm/s]", "force": " [kN]",
             "current": " [A]", "temp": " [degC]"}
    return [(g, t, {m + units.get(m, ""): rec[m] for m in ms}) for g, ms in names.items()]
