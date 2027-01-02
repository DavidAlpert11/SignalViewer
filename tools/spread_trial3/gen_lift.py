"""A NEW generator for the third trial: a traction lift. A car call closes the door; the closed door lets the brake coil be
fed; the released brake lets the drive follow a speed profile; the motor moves the car against its counterweight; at the
floor the brake drops and the door opens. Passengers, the mains, a loose safety contact, a rail joint and the guides'
friction act from outside. Every event acts on one physical input, so any can be left out."""
import math
from typing import Dict, List

import numpy as np

DT, PLC = 0.002, 5                          # the simulation's step, and the steps between two ticks of the controller (10 ms)
FLOOR, CAR, WEIGHT, LOAD0 = 3.0, 900.0, 1150.0, 150.0         # m, kg, kg, kg
KF, MAINS, FRICTION = 300.0, 400.0, 250.0                     # N per A of motor current, V, N
EVERY = {"panel": 50, "plc": 10, "brake": 4, "drive": 2, "car": 5, "door": 25, "mains": 100, "thermal": 1000}

DRIVERS = {
    "floor_asked": "the car call events alone",
    "safety": "the loose safety contact fault alone (1 closed, 0 open)",
    "door_cmd": "the controller: closes on a new floor_asked, opens once the brake has closed at the floor",
    "brake_cmd": "the controller: 0.3 s after the door is closed and the safety contact is; off at the floor or when safety opens",
    "drive_on": "the controller: with brake_cmd; off once the brake has closed (at once when safety opens)",
    "speed_ref": "the controller: the speed profile, from 0.2 s after the brake's open contact, to the floor asked",
    "coil_current": "plc.brake_cmd through the coil's lag",
    "open_contact": "brake.coil_current: releases above 0.8 A, drops below 0.35 A and 60 ms",
    "motor_current": "plc.speed_ref less the speed, the load's unbalance and friction; limited by the mains voltage",
    "speed": "the car: motor_current, unbalance (load), friction; held by the brake",
    "position": "the integral of drive.speed",
    "accel": "the car's acceleration, the rope's spring at 6 Hz and the rail joint's shake",
    "load": "the passengers (the load events), through the load cell's 0.2 s",
    "position_door": "door_cmd: the door moves in 2 s",
    "current_door": "the door motor: while the door moves",
    "voltage": "the mains (the dip events), less the drive's own draw (motor_current x speed)",
    "motor_temp": "motor_current squared: very slow",
}


def _extra(e: dict, since: float) -> float:
    """An outside input of an event `since` seconds after it: a step, a ramp or a smooth move to its size."""
    if since < -1e-9:
        return 0.0
    if e["kind"] == "step":
        return e["amp"]
    x = min(1.0, since / e["long"])
    return e["amp"] * (x if e["kind"] == "ramp" else 0.5 - 0.5 * math.cos(math.pi * x))


def simulate(events: List[dict], on: frozenset, k: float, seed: int, length: float) -> List[tuple]:
    """[(group, t, {signal: values})]. `on`: the ids of the events that happen; `k`: the noise, times."""
    ev = [e for e in events if e["id"] in on]
    n = int(round(length / DT)) + 1
    names = ("floor_asked", "safety", "door_cmd", "brake_cmd", "drive_on", "speed_ref", "coil_current", "open_contact",
             "motor_current", "speed", "position", "accel", "load", "position_door", "current_door", "voltage", "motor_temp")
    rec: Dict[str, list] = {x: [] for x in names}
    target = x = v = acc = v_ref = a_ref = integ = coil = door = rope = rope_v = drop = 0.0
    door, door_i, cell, temp, i_mot, volt = 1.0, 0.0, LOAD0, 35.0, 0.0, MAINS
    state, wait, asked, brake_cmd, drive_on, door_cmd, opened = "idle", 0.0, 0, 0, 0, 1, False
    for i in range(n):
        t = i * DT
        load, dip, friction, shake, safety = LOAD0, 0.0, FRICTION, 0.0, 1
        for e in ev:
            kind, since = e["kind"], t - e["at"]
            if e["what_of"] == "load":
                load += _extra(e, since)
            elif since < -1e-9:
                continue
            elif kind == "call":
                asked = e["floor"] if e["at"] >= max(f["at"] for f in ev if f["kind"] == "call" and t >= f["at"] - 1e-9) else asked
            elif e["what_of"] == "mains":
                dip += _extra(e, since) if "until" not in e or since < e["until"] else 0.0
            elif kind == "fault" and since < e["long"]:                  # a loose safety contact, again and again
                safety = 0
            elif kind == "burst" and since < e["long"]:                  # the car runs over a bad rail joint
                shake += e["amp"] * math.sin(2 * math.pi * 23.0 * since + 1.0)
            elif kind == "drift":                                         # the guides run dry: friction grows
                friction += e["amp"] * since
        if i % PLC == 0:
            dt = DT * PLC
            if state == "idle" and abs(asked * FLOOR - x) > 0.05:         # a call made on the way waits its turn
                target, state, door_cmd = asked * FLOOR, "closing", 0
            elif state == "closing" and door < 0.02 and safety:
                wait += dt
                if wait >= 0.3:
                    state, wait, brake_cmd, drive_on = "release", 0.0, 1, 1
            elif state in ("release", "move") and not safety:
                state, wait, brake_cmd, drive_on, v_ref, a_ref, integ = "closing", 0.0, 0, 0, 0.0, 0.0, 0.0
            elif state == "release" and opened:
                wait += dt
                if wait >= 0.2:
                    state, wait = "move", 0.0
            elif state == "move":
                rem = target - x
                want = math.copysign(min(1.6, math.sqrt(0.9 * abs(rem)), 1.1 * abs(rem)), rem)
                a_ref += (max(-0.8, min(0.8, 5.0 * (want - v_ref))) - a_ref) * dt / 0.12
                v_ref += a_ref * dt
                if abs(rem) < 0.02 and abs(v) < 0.06:
                    state, brake_cmd, v_ref, a_ref = "stopping", 0, 0.0, 0.0
            elif state == "stopping" and not opened:
                state, drive_on, door_cmd, integ = "idle", 0, 1, 0.0
        now = (asked, safety, door_cmd, brake_cmd, drive_on, v_ref, coil, int(opened), i_mot, v, x, acc + rope + shake, cell, door * 100,
               door_i, volt, temp)                                    # what is there at t; the step to t + DT comes after
        coil += DT * (1.4 * brake_cmd - coil) / 0.12
        if coil > 0.8:
            opened, drop = True, 0.0
        elif coil < 0.35 and opened:
            drop += DT
            opened = drop < 0.06
        moved = door
        door = max(0.0, min(1.0, door + DT * (0.5 if door_cmd else -0.5)))
        door_i = 1.1 if door != moved else 0.0      # shown at the next step
        mass = CAR + WEIGHT + load
        unbalance = (CAR + load - WEIGHT) * 9.81
        if drive_on:
            err = v_ref - v
            integ += DT * 25.0 * err * mass
            want_i = (12.0 * err * mass + integ + mass * a_ref) / KF
            top = 25.0 * max(0.0, volt / MAINS - 0.55) / 0.45       # a low mains leaves the drive less current
            i_cmd = max(-top, min(top, want_i))
        else:
            i_cmd = 0.0
        i_mot += DT * (i_cmd - i_mot) / 0.01
        if opened:
            force = KF * i_mot - unbalance - friction * math.tanh(v / 0.02)
            acc = force / mass
            v += DT * acc
        else:
            acc, v = 0.0, 0.0
        x += DT * v
        rope_v += DT * (-(2 * math.pi * 6.0) ** 2 * rope - 2 * 0.08 * 2 * math.pi * 6.0 * rope_v + 0.4 * (2 * math.pi * 6.0) ** 2 * acc)
        rope += DT * rope_v
        cell += DT * (load - cell) / 0.2
        volt = MAINS - dip - 0.012 * abs(i_mot * v * KF) / 10
        temp += DT * (i_mot * i_mot * 4e-4 - (temp - 35.0) * 3e-3)
        for key, val in zip(rec, now):
            rec[key].append(val)
    t = np.round(np.arange(n) * DT, 6)
    rng = np.random.default_rng(seed)
    noise = {"coil_current": 0.008, "motor_current": 0.12, "speed": 0.004, "position": 0.002, "accel": 0.03, "load": 2.0,
             "position_door": 0.15, "current_door": 0.03, "voltage": 0.7, "motor_temp": 0.03}
    for name in rec:
        y = np.array(rec[name], dtype=float)
        if name in noise:
            y = y + k * noise[name] * rng.standard_normal(n)
        rec[name] = y
    groups = {"panel": ("floor_asked", "safety"), "plc": ("door_cmd", "brake_cmd", "drive_on", "speed_ref"),
              "brake": ("coil_current", "open_contact"), "drive": ("motor_current", "speed"), "car": ("position", "accel", "load"),
              "door": ("position_door", "current_door"), "mains": ("voltage",), "thermal": ("motor_temp",)}
    units = {"speed_ref": " [m/s]", "coil_current": " [A]", "motor_current": " [A]", "speed": " [m/s]", "position": " [m]",
             "accel": " [m/s2]", "load": " [kg]", "position_door": " [%]", "current_door": " [A]", "voltage": " [V]", "motor_temp": " [degC]"}
    return [(g, t, {m + units.get(m, ""): rec[m] for m in ms}) for g, ms in groups.items()]
