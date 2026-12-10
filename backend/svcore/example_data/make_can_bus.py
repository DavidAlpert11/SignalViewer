"""EX (owner, 2026-12-09): a CAN bus with its DBC - a NEW example. A generic electric car's bus recorded with
`candump -l` on a 2.7-minute drive, and the DBC beside it that turns the frames into named signals with units:

    vehicle.log           the bus as candump wrote it: `(unix time) can0 ID#DATA`, eight messages at their own rates -
                          WheelSpeeds 50 Hz, Motor 50 Hz, Brake 50 Hz, Steering 25 Hz (Motorola byte order), Drive and
                          Battery 10 Hz, Thermal 4 Hz (multiplexed: two pages), GPS 5 Hz; and a diagnostic tester's
                          request / reply (0x7DF / 0x7E8) the DBC does not describe (counted, not decoded)
    vehicle.dbc           the database: units, factors and offsets, signed values, value names (gear P / R / N / D,
                          drive mode, the ABS's state and its wheel-speed sensor fault), a multiplexed message
    vehicle.checks.json   the vehicle's requirements - two of them judged only in a state the DBC names (gear P, ECO)
    vehicle.template.json / .he.json   the example's layout (tabs, the map's object, the written report)
    vehicle_report.md / .he.md         the same report text, for `signalviewer-cli report --doc`

The planted faults (the answers): the front-left wheel-speed sensor drops out at 95.0 s for 1.0 s at 85 km/h; the ABS
sees an implausible wheel, latches the sensor fault (FL) at 95.12 s and switches itself off (DISABLED). Its price
shows in the hard stop at 125 s: the front-right wheel locks for 0.6 s (125.6 - 126.2 s) - an ABS would have
released it. The battery controller's message goes silent for 1.5 s at 142.0 s (it restarts).
Deterministic (a fixed seed, fixed number formats).    python tools/make_can_bus.py [folder]
"""
import json
import math
import os
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

SEED = 20261209
T0_UNIX = 1796803200                 # 2026-12-09 08:00:00 UTC: candump's clock
DUR = 160.0
DT = 0.002                           # the simulation's step
LAT0, LON0, R_EARTH = 32.1500, 34.8800, 6378137.0
MASS, WHEEL_R, RATIO, WHEELBASE, STEER_RATIO = 1800.0, 0.33, 9.0, 2.8, 15.0
DROPOUT = (95.0, 96.0)               # the front-left sensor reads 0
FAULT_AT = 95.12                     # the ABS latches the fault and switches itself off
LOCK = (125.6, 126.2)                # the front-right wheel locked in the hard stop
SILENT = (142.0, 143.5)              # the battery controller restarts: no Battery frames
# (time s, km/h): the drive - town in ECO, a stop, a fast road in SPORT, a hard stop, town again
SPEED = [(0, 0), (7, 0), (17, 50), (32, 50), (38, 0), (44, 0), (54, 50), (58, 50), (66, 85), (100, 85), (110, 70), (125, 70),
         (129, 0), (134, 0), (142, 40), (146, 40), (152, 0), (160, 0)]
GEAR = [(0, "P"), (6, "D"), (154, "P")]
MODE = [(0, "ECO"), (55, "SPORT"), (120, "NORMAL")]
GEARS = {"P": 0, "R": 1, "N": 2, "D": 3}
MODES = {"ECO": 0, "NORMAL": 1, "SPORT": 2}
# turns: (centre s, length s, heading change deg; + right)
TURNS = [(46.5, 5.0, 90.0), (72.0, 6.0, -25.0), (115.0, 6.0, 40.0), (138.5, 5.0, -90.0)]
NAMES = ("vehicle.log", "vehicle.dbc")


# ------------------------------------------------------------------------------------------------ the drive

def _steps(table, t: np.ndarray) -> np.ndarray:
    out = np.zeros(len(t), dtype=np.int64)
    for at, v in table:
        out[t >= at] = v
    return out


def _bump(t: np.ndarray, c: float, d: float) -> np.ndarray:
    x = np.clip((t - (c - d / 2)) / d, 0.0, 1.0)
    return 0.5 - 0.5 * np.cos(2 * np.pi * x)


def drive() -> Dict[str, np.ndarray]:
    """The car's states every DT: speed (m/s), acceleration, heading, position, the driver's inputs, the powertrain,
    the brakes, the battery and the temperatures."""
    rng = np.random.default_rng(SEED)
    t = np.round(np.arange(0.0, DUR + 1e-9, DT), 6)
    kt, kv = zip(*SPEED)
    v = np.interp(t, kt, np.array(kv) / 3.6)
    k = int(round(0.8 / DT))                                  # smoothed over 0.8 s: no step in the acceleration
    v = np.convolve(np.pad(v, (k // 2, k - 1 - k // 2), mode="edge"), np.ones(k) / k, mode="valid")
    v = np.maximum(v, 0.0)
    a = np.gradient(v, DT)
    # steering: a raised-cosine handwheel bump per turn, its amplitude found so the heading turns as wanted
    hand = np.zeros(len(t))
    for c, d, ang in TURNS:
        b = _bump(t, c, d)
        lo, hi = 0.0, 600.0
        for _ in range(60):
            mid = (lo + hi) / 2
            turned = np.degrees(np.sum(v / WHEELBASE * np.tan(np.radians(mid * b / STEER_RATIO))) * DT)
            lo, hi = (mid, hi) if turned < abs(ang) else (lo, mid)
        hand += math.copysign((lo + hi) / 2, ang) * b
    yaw_rate = v / WHEELBASE * np.tan(np.radians(hand / STEER_RATIO))
    heading = np.radians(35.0) + np.cumsum(yaw_rate) * DT
    east = np.cumsum(v * np.sin(heading)) * DT
    north = np.cumsum(v * np.cos(heading)) * DT
    # the powertrain: the force the speed needs; the motor gives it (regeneration down to -120 Nm), the brakes the rest
    drag = 0.5 * 1.2 * 0.62 * v * v + MASS * 9.81 * 0.011 * (v > 0.05)
    force = MASS * a + drag
    cmd = np.clip(force * WHEEL_R / RATIO, -120.0, 320.0)
    cmd = np.maximum(cmd, -120.0 * np.clip((v - 0.3) / 1.5, 0.0, 1.0))     # regeneration fades out at a crawl
    tau = 0.03
    torque = np.zeros(len(t))
    for i in range(1, len(t)):
        torque[i] = torque[i - 1] + (cmd[i] - torque[i - 1]) * DT / tau
    torque += rng.normal(0.0, 0.4, len(t))
    fric = np.maximum(0.0, -force - np.maximum(-cmd, 0.0) * RATIO / WHEEL_R)
    pressure = fric / 70.0
    hold = (v < 0.05) & (_steps([(g_at, GEARS[g]) for g_at, g in GEAR], t) == GEARS["D"])        # standing in D: the driver holds the brake
    pressure = np.where(hold, 12.0, pressure)
    brake_pedal = np.clip(pressure * 0.85, 0.0, 100.0)
    accel_pedal = np.clip(np.maximum(cmd, 0.0) / 320.0 * 100.0 * 1.4, 0.0, 100.0)
    omega = v / WHEEL_R * RATIO                                # motor rad/s
    rpm = omega * 60 / (2 * math.pi)
    p_mech = torque * omega
    p_elec = np.where(p_mech >= 0, p_mech / 0.91, p_mech * 0.88) + 1500.0
    soc = np.zeros(len(t))
    volt = np.zeros(len(t))
    cur = np.zeros(len(t))
    s = 78.0
    for i in range(len(t)):
        vv = 396.0 + (s - 78.0) * 1.2
        ii = p_elec[i] / vv
        vv -= 0.06 * ii
        s -= ii * DT / 3600.0 / 190.0 * 100.0
        soc[i], volt[i], cur[i] = s, vv, p_elec[i] / vv
    heat = np.cumsum(cur * cur) * DT
    batt_temp = 31.0 + heat / heat[-1] * 2.6
    motor_temp = 55.0 + np.cumsum(np.abs(p_mech)) * DT / np.sum(np.abs(p_mech) * DT) * 17.0
    # the four wheels: their own radius error, the turn's inner / outer track, a little noise
    ws = {}
    for w, err, side in (("fl", 0.0012, -1), ("fr", -0.0008, 1), ("rl", 0.0005, -1), ("rr", -0.0015, 1)):
        ws[w] = (v + side * 0.8 * yaw_rate) * (1 + err) * 3.6 + rng.normal(0.0, 0.04, len(t))
        ws[w] = np.where(v < 0.05, 0.0, np.maximum(ws[w], 0.0))     # a wheel standing reads 0
    ws["fl"] = np.where((t >= DROPOUT[0]) & (t < DROPOUT[1]), 0.0, ws["fl"])
    # the front-right locks in the hard stop (the ABS is off): down to 0 in 0.15 s, held, back up in 0.15 s
    down = np.clip((t - LOCK[0]) / 0.15, 0, 1) * (t < LOCK[1])
    up = np.clip((LOCK[1] + 0.15 - t) / 0.15, 0, 1) * (t >= LOCK[1])
    ws["fr"] = ws["fr"] * (1 - np.maximum(down, up))
    fault = np.where(t >= FAULT_AT, 1, 0)
    abs_state = np.where(t >= FAULT_AT, 2, 0)
    return {"t": t, "v": v, "east": east, "north": north, "hand": hand, "yaw_rate": yaw_rate, "cmd": cmd, "torque": torque,
            "rpm": rpm, "pressure": pressure, "brake_pedal": brake_pedal, "accel_pedal": accel_pedal, "volt": volt,
            "cur": cur, "soc": soc, "batt_temp": batt_temp, "motor_temp": motor_temp,
            "inv_temp": 44.0 + (motor_temp - 55.0) * 0.45, "coolant": 37.0 + (motor_temp - 55.0) * 0.3,
            "cabin": 21.5 + 0.5 * np.sin(t / 40.0), "gear": _steps([(a, GEARS[g]) for a, g in GEAR], t),
            "mode": _steps([(a, MODES[m]) for a, m in MODE], t), "fault": fault, "abs_state": abs_state, **{f"ws_{w}": ws[w] for w in ws}}


# ------------------------------------------------------------------------------------------------ the database

# message: (id, name, sender, period s, first frame s, [(signal, start, length, intel, signed, factor, offset, min, max, unit,
#           mux, value names, the drive's key)])
MESSAGES: List[Tuple[int, str, str, float, float, List[Tuple[Any, ...]]]] = [
    (0x0C8, "WheelSpeeds", "ABS", 0.02, 0.001, [
        ("fl", 0, 16, True, False, 0.01, 0, 0, 655.35, "km/h", None, None, "ws_fl"),
        ("fr", 16, 16, True, False, 0.01, 0, 0, 655.35, "km/h", None, None, "ws_fr"),
        ("rl", 32, 16, True, False, 0.01, 0, 0, 655.35, "km/h", None, None, "ws_rl"),
        ("rr", 48, 16, True, False, 0.01, 0, 0, 655.35, "km/h", None, None, "ws_rr")]),
    (0x0D0, "Motor", "INV", 0.02, 0.004, [
        ("speed", 0, 16, True, True, 1, 0, -16000, 16000, "rpm", None, None, "rpm"),
        ("torque", 16, 16, True, True, 0.1, 0, -400, 400, "Nm", None, None, "torque"),
        ("torque_cmd", 32, 16, True, True, 0.1, 0, -400, 400, "Nm", None, None, "cmd")]),
    (0x120, "Brake", "ABS", 0.02, 0.007, [
        ("pressure", 0, 16, True, False, 0.1, 0, 0, 250, "bar", None, None, "pressure"),
        ("pedal", 16, 8, True, False, 0.5, 0, 0, 100, "%", None, None, "brake_pedal"),
        ("abs_state", 24, 2, True, False, 1, 0, 0, 3, "", None, {0: "READY", 1: "ACTIVE", 2: "DISABLED"}, "abs_state"),
        ("wss_fault", 28, 3, True, False, 1, 0, 0, 4, "", None, {0: "OK", 1: "FL", 2: "FR", 3: "RL", 4: "RR"}, "fault")]),
    (0x130, "Steering", "EPS", 0.04, 0.011, [
        ("angle", 7, 16, False, True, 0.1, 0, -780, 780, "deg", None, None, "hand"),
        ("rate", 23, 16, False, True, 0.1, 0, -2000, 2000, "deg/s", None, None, "hand_rate")]),
    (0x110, "Drive", "VCU", 0.1, 0.013, [
        ("mode", 0, 4, True, False, 1, 0, 0, 15, "", None, {0: "ECO", 1: "NORMAL", 2: "SPORT"}, "mode"),
        ("gear", 4, 4, True, False, 1, 0, 0, 15, "", None, {0: "P", 1: "R", 2: "N", 3: "D"}, "gear"),
        ("accel_pedal", 8, 8, True, False, 0.4, 0, 0, 100, "%", None, None, "accel_pedal"),
        ("vehicle_speed", 16, 16, True, False, 0.01, 0, 0, 655.35, "km/h", None, None, "kmh")]),
    (0x2F0, "Battery", "BMS", 0.1, 0.017, [
        ("voltage", 0, 16, True, False, 0.1, 0, 0, 1000, "V", None, None, "volt"),
        ("current", 16, 16, True, True, 0.1, 0, -1000, 1000, "A", None, None, "cur"),
        ("soc", 32, 8, True, False, 0.5, 0, 0, 100, "%", None, None, "soc"),
        ("temp", 40, 8, True, False, 0.5, -40, -40, 87.5, "degC", None, None, "batt_temp")]),
    (0x310, "Thermal", "VCU", 0.25, 0.019, [
        ("page", 0, 8, True, False, 1, 0, 0, 1, "", "M", None, None),
        ("motor_temp", 8, 8, True, False, 0.5, -40, -40, 87.5, "degC", 0, None, "motor_temp"),
        ("inverter_temp", 16, 8, True, False, 0.5, -40, -40, 87.5, "degC", 0, None, "inv_temp"),
        ("coolant_temp", 8, 8, True, False, 0.5, -40, -40, 87.5, "degC", 1, None, "coolant"),
        ("cabin_temp", 16, 8, True, False, 0.5, -40, -40, 87.5, "degC", 1, None, "cabin")]),
    (0x400, "GPS", "GNSS", 0.2, 0.023, [
        ("lat", 0, 28, True, True, 1e-06, 0, -90, 90, "deg", None, None, "lat"),
        ("lon", 28, 28, True, True, 1e-06, 0, -180, 180, "deg", None, None, "lon"),
        ("alt", 56, 8, True, False, 0.5, -50, -50, 77.5, "m", None, None, "alt")]),
]


def _num(x: float) -> str:
    return ("%.10g" % x) if x != int(x) or abs(x) >= 1e15 else "%d" % int(x)


def dbc() -> str:
    """The database as a Vector .dbc file."""
    nodes = sorted({m[2] for m in MESSAGES} | {"VCU"})
    out = ['VERSION ""', "", "", "NS_ :", "\tCM_", "\tBA_DEF_", "\tBA_", "\tVAL_", "\tSIG_VALTYPE_", "", "BS_:", "",
           "BU_: " + " ".join(nodes), "", ""]
    for mid, name, sender, _p, _o, sigs in MESSAGES:
        out.append("BO_ %d %s: 8 %s" % (mid, name, sender))
        for sn, start, ln, intel, signed, fac, off, lo, hi, unit, mux, _labels, _key in sigs:
            m = " M" if mux == "M" else (" m%d" % mux if mux is not None else "")
            out.append(' SG_ %s%s : %d|%d@%d%s (%s,%s) [%s|%s] "%s" VCU' % (
                sn, m, start, ln, 1 if intel else 0, "-" if signed else "+", _num(fac), _num(off), _num(lo), _num(hi), unit))
        out.append("")
    out.append("")
    out.append('CM_ "A generic electric car\'s vehicle bus - a Signal Viewer example (svcore/example_data/make_can_bus.py).";')
    out.append('CM_ BO_ %d "Wheel speeds from the ABS module.";' % 0x0C8)
    out.append('CM_ SG_ %d wss_fault "The wheel whose speed sensor the ABS found implausible (latched).";' % 0x120)
    out.append('CM_ SG_ %d page "Multiplexer: page 0 motor / inverter, page 1 coolant / cabin.";' % 0x310)
    for mid, _name, _s, _p, _o, sigs in MESSAGES:
        for sn, *_rest, labels, _key in sigs:
            if labels:
                out.append("VAL_ %d %s %s ;" % (mid, sn, " ".join('%d "%s"' % (k, v) for k, v in sorted(labels.items(), reverse=True))))
    return "\n".join(out) + "\n"


def _put(buf: int, raw: int, start: int, length: int, intel: bool) -> int:
    raw &= (1 << length) - 1
    if intel:
        return buf | (raw << start)                            # bit 8i+j = byte i, bit j
    b = start                                                  # Motorola: from the MSB, the DBC's sawtooth numbering
    for k in range(length - 1, -1, -1):
        if (raw >> k) & 1:
            buf |= 1 << b
        b = b + 15 if b % 8 == 0 else b - 1
    return buf


def frames() -> List[Tuple[float, int, bytes]]:
    """(time from the start s, id, data) of every frame on the bus, in time order."""
    d = drive()
    t = d["t"]
    d["kmh"] = d["v"] * 3.6
    d["hand_rate"] = np.gradient(d["hand"], DT)
    d["lat"] = LAT0 + np.degrees(d["north"] / R_EARTH)
    d["lon"] = LON0 + np.degrees(d["east"] / (R_EARTH * math.cos(math.radians(LAT0))))
    d["alt"] = 42.0 + 6.0 * np.sin(d["north"] / 400.0) + 0.004 * d["east"]
    rng = np.random.default_rng(SEED + 1)
    out: List[Tuple[float, int, bytes]] = []
    for mid, name, _s, period, first, sigs in MESSAGES:
        at = np.arange(first, DUR, period)
        at = np.round(at + rng.uniform(-0.00015, 0.00015, len(at)), 6)     # the senders' clocks jitter a little
        idx = np.clip(np.round(at / DT).astype(int), 0, len(t) - 1)
        for k, (when, i) in enumerate(zip(at, idx)):
            if name == "Battery" and SILENT[0] <= when < SILENT[1]:
                continue
            page = k % 2
            buf = 0
            for sn, start, ln, intel, signed, fac, off, lo, hi, unit, mux, labels, key in sigs:
                if mux == "M":
                    raw = page
                elif mux is not None and mux != page:
                    continue
                elif labels:
                    raw = int(d[key][i])
                else:
                    val = min(max(float(d[key][i]), lo), hi)
                    raw = int(round((val - off) / fac))
                buf = _put(buf, raw, start, ln, intel)
            out.append((float(when), mid, buf.to_bytes(8, "little")))
    # a diagnostic tester's request and the motor's reply: ids the DBC does not describe
    for k in range(5):
        w = 20.0 + k * 0.5
        out.append((w, 0x7DF, bytes([0x02, 0x01, 0x0D, 0, 0, 0, 0, 0])))
        out.append((w + 0.012, 0x7E8, bytes([0x03, 0x41, 0x0D, int(d["kmh"][int(w / DT)]) & 0xFF, 0, 0, 0, 0])))
    out.sort(key=lambda f: (f[0], f[1]))
    return out


def log_text() -> str:
    return "".join("(%.6f) can0 %03X#%s\n" % (T0_UNIX + w, mid, data.hex().upper()) for w, mid, data in frames())


# ------------------------------------------------------------------------------------------------ the checks

CHECKS = {"checks": [
    {"name": "Front wheel speeds agree within 5 km/h", "names": {"he": "מהירויות הגלגלים הקדמיים מתאימות בתוך 5 קמ\"ש"}, "kind": "track", "signal": "WheelSpeeds.fl", "ref": "WheelSpeeds.fr", "abs": 5},
    {"name": "Rear wheel speeds agree within 5 km/h", "names": {"he": "מהירויות הגלגלים האחוריים מתאימות בתוך 5 קמ\"ש"}, "kind": "track", "signal": "WheelSpeeds.rl", "ref": "WheelSpeeds.rr", "abs": 5},
    {"name": "No wheel-speed sensor fault", "names": {"he": "אין תקלה בחיישן מהירות גלגל"}, "signal": "Brake.wss_fault", "hi": 0},
    {"name": "The motor follows its torque command within 25 Nm", "names": {"he": "המנוע עוקב אחרי פקודת המומנט שלו בתוך 25 ניוטון־מטר"}, "kind": "track", "signal": "Motor.torque", "ref": "Motor.torque_cmd", "abs": 25},
    {"name": "Standing still in P", "names": {"he": "עומד במקום ב-P"}, "signal": "WheelSpeeds.rr", "hi": 0.5, "during": {"state": "Drive.gear", "value": "P"}},
    {"name": "At most 52 km/h in ECO", "names": {"he": "לכל היותר 52 קמ\"ש ב-ECO"}, "signal": "Drive.vehicle_speed", "hi": 52, "during": {"state": "Drive.mode", "value": "ECO"}},
    {"name": "Battery current within -150 to 350 A", "names": {"he": "זרם הסוללה בין ‎-150 ל-350 A"}, "signal": "Battery.current", "lo": -150, "hi": 350},
    {"name": "Battery temperature at most 45 °C", "names": {"he": "טמפרטורת הסוללה לכל היותר 45 °C"}, "signal": "Battery.temp", "hi": 45},
    {"name": "Motor temperature at most 120 °C", "names": {"he": "טמפרטורת המנוע לכל היותר 120 °C"}, "signal": "Thermal.motor_temp", "hi": 120},
]}


# ------------------------------------------------------------------------------------------------ the layout

C = {"fl": "#E5534B", "fr": "#F2A93B", "rl": "#3D8BFD", "rr": "#4CC38A", "cmd": "#8B949E", "torque": "#3D8BFD", "rpm": "#B083F0",
     "pressure": "#E5534B", "pedal": "#F2A93B", "accel": "#4CC38A", "volt": "#3D8BFD", "cur": "#F2A93B", "soc": "#4CC38A",
     "temp": "#B083F0", "motor": "#E5534B", "inv": "#F2A93B", "cool": "#3D8BFD", "cabin": "#4CC38A", "steer": "#B083F0"}

WORDS: Dict[str, Dict[str, Any]] = {
    "en": {"name": "A CAN bus with its DBC", "desc": "A car's CAN log decoded by the DBC beside it: the drive on the map, the "
           "wheels and brakes, the powertrain, the battery - a sensor that drops out, and what it costs.",
           "slot": "The vehicle's CAN log",
           "tabs": ["The drive", "Wheels and brakes", "Powertrain", "Battery and temperatures"],
           "map": "The drive, coloured by speed", "wheels": "Wheel speeds", "torque": "Motor torque and its command",
           "battery": "Battery voltage and current", "brake": "Brake pressure and pedal", "steer": "Steering wheel angle",
           "rpm": "Motor speed", "pedal": "Accelerator pedal", "cur": "Battery current",
           "soc": "State of charge", "temps": "Temperatures: the multiplexed Thermal message and the battery"},
    "he": {"name": "אפיק CAN עם קובץ ה-DBC שלו", "desc": "יומן CAN של מכונית מפוענח בעזרת קובץ ה-DBC שלצידו: הנסיעה על "
           "המפה, הגלגלים והבלמים, ההנעה והסוללה - חיישן שנופל, ומה זה עולה.",
           "slot": "יומן ה-CAN של הרכב",
           "tabs": ["הנסיעה", "גלגלים ובלמים", "הנעה", "סוללה וטמפרטורות"],
           "map": "הנסיעה, צבועה לפי מהירות", "wheels": "מהירויות הגלגלים", "torque": "מומנט המנוע והפקודה שלו",
           "battery": "מתח וזרם הסוללה", "brake": "לחץ הבלמים והדוושה", "steer": "זווית ההגה",
           "rpm": "מהירות המנוע", "pedal": "דוושת ההאצה", "cur": "זרם הסוללה",
           "soc": "מצב הטעינה", "temps": "טמפרטורות: הודעת Thermal המרובבת והסוללה"},
}


def _sig(name: str, color: Optional[str] = None, **kw) -> dict:
    return {"name": name, "slot": "can", **({"color": color} if color else {}), "width": 1.5, **kw}


def _plot(title: str, sigs: Sequence[dict], **kw) -> dict:
    return {"title": title, "signals": list(sigs), **kw}


def template(lang: str) -> dict:
    """The example's layout as a Signal Viewer template (version 2): signals by name from one file slot - it opens on
    this log, or on another log of the same bus decoded with the same DBC - and the written report."""
    W = WORDS[lang]
    car = {"name": "GPS", "kind": "vehicle", "color": "#3D8BFD", "trail": True, "cls": "receiver", "track": "line",
           "roles": {r: {"name": f"GPS.{r}", "slot": "can"} for r in ("lat", "lon", "alt")},
           "trackColor": "value", "colorSig": {"name": "Drive.vehicle_speed", "slot": "can"}}
    drive_lanes = [{"name": "Drive.gear", "slot": "can"}, {"name": "Drive.mode", "slot": "can"}]
    abs_lanes = [{"name": "Brake.abs_state", "slot": "can"}, {"name": "Brake.wss_fault", "slot": "can"}]
    wheels = [_sig(f"WheelSpeeds.{w}", C[w]) for w in ("fl", "fr", "rl", "rr")]
    tabs = [
        {"name": W["tabs"][0], "rows": 2, "cols": 2, "linkX": True, "colSizes": [1.5, 1], "rowSizes": [1.4, 1], "lanes": drive_lanes, "plots": [
            {"title": W["map"], "mode": "geo", "signals": [], "objects": [car]},
            _plot(W["torque"], [_sig("Motor.torque_cmd", C["cmd"]), _sig("Motor.torque", C["torque"])]),
            _plot(W["wheels"], wheels),
            _plot(W["battery"], [_sig("Battery.voltage", C["volt"]), _sig("Battery.current", C["cur"], axis="right")])]},
        {"name": W["tabs"][1], "rows": 3, "cols": 1, "linkX": True, "rowSizes": [1.6, 1, 1], "lanes": abs_lanes, "plots": [
            _plot(W["wheels"], wheels), _plot(W["brake"], [_sig("Brake.pressure", C["pressure"]), _sig("Brake.pedal", C["pedal"], axis="right")]),
            _plot(W["steer"], [_sig("Steering.angle", C["steer"])])]},
        {"name": W["tabs"][2], "rows": 2, "cols": 2, "linkX": True, "lanes": drive_lanes, "plots": [
            _plot(W["torque"], [_sig("Motor.torque_cmd", C["cmd"]), _sig("Motor.torque", C["torque"])]),
            _plot(W["rpm"], [_sig("Motor.speed", C["rpm"])]), _plot(W["pedal"], [_sig("Drive.accel_pedal", C["accel"])]),
            _plot(W["cur"], [_sig("Battery.current", C["cur"])])]},
        {"name": W["tabs"][3], "rows": 3, "cols": 1, "linkX": True, "plots": [
            _plot(W["battery"], [_sig("Battery.voltage", C["volt"]), _sig("Battery.current", C["cur"], axis="right")]),
            _plot(W["soc"], [_sig("Battery.soc", C["soc"])]),
            _plot(W["temps"], [_sig("Thermal.motor_temp", C["motor"]), _sig("Thermal.inverter_temp", C["inv"]),
                               _sig("Thermal.coolant_temp", C["cool"]), _sig("Thermal.cabin_temp", C["cabin"]),
                               _sig("Battery.temp", C["temp"], width=2)])]},
    ]
    return {"version": 2, "id": f"can-bus-vehicle-{lang}", "name": W["name"], "description": W["desc"],
            "slots": [{"id": "can", "name": W["slot"], "file": NAMES[0]}], "tabs": tabs, "report": {"v": 1, "text": REPORT[lang]}}


REPORT_EN = r"""# A vehicle's CAN bus, decoded with its DBC

**The question:** what does the vehicle bus say about this drive - is anything wrong?

**The answer:** one fault: the front-left wheel-speed sensor dropped out at 95 s and the ABS stayed off for the rest of the drive - check its connector, wire and tone ring. The motor, the battery, the gear and the speed limit are fine; the battery controller restarted once.

## What was recorded

A generic electric car's vehicle bus, recorded with `candump -l` on a {{ duration({WheelSpeeds.fl [km/h]}) / 60 :.1f }}-minute drive (`vehicle.log`). The database beside it (`vehicle.dbc`) turned every frame into named signals with units: eight messages from six modules, each at its own rate - wheel speeds, the motor, the brakes and the ABS, the steering (Motorola byte order), the drive selector, the battery, the temperatures (a multiplexed message: two pages on one id) and the GPS. The diagnostic tester's frames (0x7DF / 0x7E8) are in no database: they are counted, not decoded. The vehicle's requirements are in `vehicle.checks.json` beside the log.

| | |
|---|---|
| Wheel speeds (50 Hz) | {{ samples({WheelSpeeds.fl [km/h]}) :,.0f }} frames |
| Motor (50 Hz) | {{ samples({Motor.torque [Nm]}) :,.0f }} frames |
| Steering (25 Hz) | {{ samples({Steering.angle [deg]}) :,.0f }} frames |
| Battery (10 Hz) | {{ samples({Battery.voltage [V]}) :,.0f }} frames |
| Thermal, page 0 / page 1 | {{ samples({Thermal.motor_temp [degC]}) :,.0f }} / {{ samples({Thermal.coolant_temp [degC]}) :,.0f }} frames |

[[summary]]

## The drive

[[trajectory]]

Top speed {{ max({Drive.vehicle_speed [km/h]}) :.0f }} km/h; the motor peaked at {{ max({Motor.speed [rpm]}) :,.0f }} rpm and {{ max({Motor.torque [Nm]}) :.0f }} Nm, the battery gave up to {{ max({Battery.current [A]}) :.0f }} A and took back {{ -min({Battery.current [A]}) :.0f }} A braking. The state of charge went from {{ first({Battery.soc [%]}) :.1f }} % to {{ final({Battery.soc [%]}) :.1f }} %.

The gear, the drive mode and the ABS as time lines (their names come from the DBC's value tables):

[[states]]

Every moment worth a look - the changes of state, the highest and farthest, the largest error of a command:

[[moments]]

## The requirements

[[requirements]]

## What happened at 95 s

- **The sensor.** At 95.0 s, at 85 km/h with no one braking, the front-left wheel speed fell to 0 for a second while the other three wheels went on - a wheel cannot stop that fast: its sensor (or its wire) dropped out.
- **The ABS.** It saw the implausible wheel, latched a sensor fault (`wss_fault` = FL) at 95.1 s and switched itself off (`abs_state` = DISABLED) - for the rest of the drive, as it should.
- **The price.** In the hard stop at 125 s (from 70 km/h, {{ max({Brake.pressure [bar]}) :.0f }} bar) the front-right wheel locked for about 0.6 s - an ABS would have released it. The same requirement that caught the sensor catches the lock.

[[plot WheelSpeeds.fl, WheelSpeeds.fr, WheelSpeeds.rl, WheelSpeeds.rr | 93..98]]

[[plot WheelSpeeds.fl, WheelSpeeds.fr, WheelSpeeds.rl, WheelSpeeds.rr | 123..130]]

## The motor and its command

[[tracking]]

## The bus itself

The battery controller's message (0x2F0, 10 Hz) is missing for 1.5 s at 142 s - it restarted. The other messages went on; a gap of one message is what a bus log shows of a module's reset.

[[plot Battery.voltage, Battery.current | 138..148]]

The app finds the gap by itself - the recording's data quality:

[[overview | plots 0]]

## Conclusions

- The front-left wheel-speed sensor needs a look (the connector, the wire, the tone ring): it dropped out once, and the ABS was off for the rest of the drive because of it.
- The motor follows its torque command, the battery stays within its current and temperature, the car stands still in P and keeps to ECO's speed.
- The battery controller restarted once: worth a look in its own log.
"""

REPORT_HE = r"""# אפיק ה-CAN של רכב, מפוענח בעזרת ה-DBC שלו

**השאלה:** מה אפיק הרכב מספר על הנסיעה הזאת - האם משהו לא תקין?

**התשובה:** תקלה אחת: חיישן מהירות הגלגל הקדמי השמאלי נפל ב-95 ש' וה-ABS נשאר כבוי עד סוף הנסיעה - לבדוק את המחבר, החוט וטבעת החיישן. המנוע, הסוללה, ההילוך וגבול המהירות תקינים; בקר הסוללה אותחל פעם אחת.

## מה הוקלט

אפיק הרכב של מכונית חשמלית כללית, שהוקלט ב-`candump -l` בנסיעה של {{ duration({WheelSpeeds.fl [km/h]}) / 60 :.1f }} דקות (`vehicle.log`). מסד הנתונים שלצידו (`vehicle.dbc`) הפך כל מסגרת לסיגנלים בעלי שם ויחידות: שמונה הודעות משש יחידות, כל אחת בקצב שלה - מהירויות הגלגלים, המנוע, הבלמים וה-ABS, ההגה (בסדר בתים Motorola), בורר הנסיעה, הסוללה, הטמפרטורות (הודעה מרובבת: שני עמודים על מזהה אחד) וה-GPS. המסגרות של מכשיר האבחון (0x7DF / 0x7E8) אינן באף מסד נתונים: הן נספרות ולא מפוענחות. דרישות הרכב נמצאות לצד היומן, בקובץ `vehicle.checks.json`.

| | |
|---|---|
| מהירויות הגלגלים (50 הרץ) | {{ samples({WheelSpeeds.fl [km/h]}) :,.0f }} מסגרות |
| המנוע (50 הרץ) | {{ samples({Motor.torque [Nm]}) :,.0f }} מסגרות |
| ההגה (25 הרץ) | {{ samples({Steering.angle [deg]}) :,.0f }} מסגרות |
| הסוללה (10 הרץ) | {{ samples({Battery.voltage [V]}) :,.0f }} מסגרות |
| Thermal, עמוד 0 / עמוד 1 | {{ samples({Thermal.motor_temp [degC]}) :,.0f }} / {{ samples({Thermal.coolant_temp [degC]}) :,.0f }} מסגרות |

[[summary]]

## הנסיעה

[[trajectory]]

מהירות מרבית {{ max({Drive.vehicle_speed [km/h]}) :.0f }} קמ"ש; המנוע הגיע ל-{{ max({Motor.speed [rpm]}) :,.0f }} סל"ד ול-{{ max({Motor.torque [Nm]}) :.0f }} ניוטון-מטר, הסוללה נתנה עד {{ max({Battery.current [A]}) :.0f }} אמפר וקיבלה בחזרה {{ -min({Battery.current [A]}) :.0f }} אמפר בבלימה. מצב הטעינה ירד מ-{{ first({Battery.soc [%]}) :.1f }}% ל-{{ final({Battery.soc [%]}) :.1f }}%.

ההילוך, מצב הנסיעה וה-ABS כצירי זמן (השמות שלהם באים מטבלאות הערכים של ה-DBC):

[[states]]

כל רגע שכדאי להסתכל בו - שינויי המצב, הנקודה הגבוהה והרחוקה ביותר, השגיאה הגדולה ביותר של פקודה:

[[moments]]

## הדרישות

[[requirements]]

## מה קרה ב-95 שניות

- **החיישן.** ב-95.0 שניות, ב-85 קמ"ש ובלי שאיש בולם, מהירות הגלגל הקדמי השמאלי צנחה ל-0 למשך שנייה, ושלושת הגלגלים האחרים המשיכו כרגיל - גלגל לא נעצר כל כך מהר: החיישן שלו (או החוט שלו) נפל.
- **ה-ABS.** הוא זיהה את הגלגל הבלתי סביר, נעל תקלת חיישן (`wss_fault` = FL) ב-95.1 שניות וכיבה את עצמו (`abs_state` = DISABLED) - עד סוף הנסיעה, כפי שהוא אמור.
- **המחיר.** בבלימת החירום ב-125 שניות (מ-70 קמ"ש, {{ max({Brake.pressure [bar]}) :.0f }} בר) הגלגל הקדמי הימני ננעל לכ-0.6 שניות - ABS היה משחרר אותו. אותה דרישה שתפסה את החיישן תופסת גם את הנעילה.

[[plot WheelSpeeds.fl, WheelSpeeds.fr, WheelSpeeds.rl, WheelSpeeds.rr | 93..98]]

[[plot WheelSpeeds.fl, WheelSpeeds.fr, WheelSpeeds.rl, WheelSpeeds.rr | 123..130]]

## המנוע והפקודה שלו

[[tracking]]

## האפיק עצמו

ההודעה של בקר הסוללה (0x2F0, 10 הרץ) חסרה למשך 1.5 שניות ב-142 שניות - הבקר אותחל. שאר ההודעות המשיכו; פער בהודעה אחת הוא מה שיומן אפיק מראה כשיחידה אחת מתאפסת.

[[plot Battery.voltage, Battery.current | 138..148]]

האפליקציה מוצאת את הפער בעצמה - איכות הנתונים של ההקלטה:

[[overview | plots 0]]

## מסקנות

- חיישן מהירות הגלגל הקדמי השמאלי צריך בדיקה (המחבר, החוט, טבעת החיישן): הוא נפל פעם אחת, ובגללו ה-ABS היה כבוי עד סוף הנסיעה.
- המנוע עוקב אחרי פקודת המומנט, הסוללה נשארת בגבולות הזרם והטמפרטורה, הרכב עומד במקום ב-P ושומר על המהירות של ECO.
- בקר הסוללה אותחל פעם אחת: כדאי לבדוק זאת ביומן שלו.
"""

REPORT = {"en": REPORT_EN, "he": REPORT_HE}


def _json(path: str, obj) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
        f.write("\n")


VECTOR = ("vehicle_start.blf", "vehicle_start.mf4")
VECTOR_S = 30.0                        # the first half minute: small files kept in git (not in GENERATORS)


def vector(folder: str) -> None:
    """REV B2: the drive's first half minute as a Vector BLF and an ASAM MF4 bus log (python-can, asammdf: the
    optional [can] extra) - beside vehicle.dbc, so they open as vehicle.log does. `--vector` of tools/make_can_bus.py."""
    import can
    for name in VECTOR:
        path = os.path.join(folder, name)
        if os.path.exists(path):
            os.remove(path)
        log = can.Logger(path)
        for w, mid, data in frames():
            if w >= VECTOR_S:
                break
            log.on_message_received(can.Message(timestamp=T0_UNIX + w, arbitration_id=mid, data=data,
                                                is_extended_id=False, channel=0))
        log.stop()
        print(path)


def main(folder: Optional[str] = None) -> None:
    if folder is None:
        from svcore.example_data import REPO_EXAMPLES
        folder = os.path.join(REPO_EXAMPLES, "can_bus")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, NAMES[0]), "w", encoding="ascii", newline="\n") as f:
        f.write(log_text())
    with open(os.path.join(folder, NAMES[1]), "w", encoding="ascii", newline="\n") as f:
        f.write(dbc())
    _json(os.path.join(folder, "vehicle.checks.json"), CHECKS)
    for lang, suffix in (("en", ""), ("he", ".he")):
        _json(os.path.join(folder, f"vehicle.template{suffix}.json"), template(lang))
        with open(os.path.join(folder, f"vehicle_report{suffix}.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(REPORT[lang])
    print(folder)
