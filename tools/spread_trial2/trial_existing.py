"""The shipped generators run again with other seeds, event times, sample rates and noise, each event one that can be
left out. Nothing of theirs is changed: a wrapper sets a module's globals for one run and puts them back."""
import os
from types import SimpleNamespace

import trial_core as core
import numpy as np

from svcore.example_data import (make_can_bus, make_engine_dyno, make_homework, make_investigation_demo, make_nav_fault,
                                 make_param_change, make_report_demo, make_sim_vs_flight, make_simulation_examples,
                                 make_test_bin)

NEVER = 1e9


def _ev(i, kind, at, what):
    return {"id": i, "kind": kind, "at": round(float(at), 3), "what": what}


# ------------------------------------------------------------------ investigate: a quadcopter in three gusts

def investigate(name, seed, noise, rate, payload, gusts):
    events = [_ev(f"gust{j + 1}", "smooth (a fault that comes back)", g, "a wind gust, raised-cosine up and down") for j, g in enumerate(gusts)]

    def world(on, k):
        live = tuple(g for e, g in zip(events, gusts) if e["id"] in on)
        with core.patched(make_investigation_demo, np=core.NP(k), GUSTS=live, RATE=float(rate)):
            c = make_investigation_demo.run(payload, seed)
        t = c.pop("Time")
        del c["Mode"], c["Payload_kg"]
        return [("", *core.cut(t, c, 14.0, 98.0))]
    drivers = {"Alt": "its own noise only", "DesRoll": "the mission (a sine of 30 s in AUTO); no event", "Pitch": "its own noise only",
               "Wind": "the gusts (and its own random walk)", "Vibe_Z": "the gust, 0.1 s later", "Motor3": "the gust, 0.2 s later; held at 2000",
               "Motor1": "the gust, 0.2 s later", "Motor2": "its own noise only", "Motor4": "its own noise only",
               "Roll": "its command and what Motor3 could not give, 0.15 s after it (a light payload: the gust, 0.2 s later)",
               "Battery_V": "the time and the four motors' mean"}
    return core.Recipe(name, "make_investigation_demo", False, seed, noise, f"{rate} Hz", events, world, drivers)


# ------------------------------------------------------------------ nav_fault: a navigation model goes wrong

def nav_fault(name, seed, noise, every, fault):
    events = [_ev("gyro_bias", "slow drift that ends in divergence", fault, "the navigation takes off a gyro bias that grows 0.5 deg/s each second")]

    def world(on, k):
        with core.patched(make_nav_fault, np=core.NP(k), FAULT=float(fault), DUR=float(fault) + 32.0):
            c = make_nav_fault.run("gyro_bias" in on, seed)
        t = c.pop("time")
        return [("", *core.cut(t, c, 27.0, NEVER, every))]
    d = {"ctrl.pitch_cmd": "the mission (zero here)", "nav.pitch": "the navigation's integral of nav.q", "nav.q": "true.q less the bias the fault takes off",
         "nav.status": "true.pitch less nav.pitch over 10 deg", "true.pitch": "the integral of true.q", "true.q": "the airframe: true.pitch's own instability and ctrl.elevator",
         "ctrl.elevator": "nav.pitch, nav.q, the command and ctrl.kq", "ctrl.kq": "nav.speed (scheduled)", "ctrl.limited": "ctrl.elevator at its limit",
         "nav.speed": "the accelerometer less gravity at nav.pitch", "air.speed": "true.speed", "true.speed": "the speed asked and true.pitch",
         "true.roll": "the quaternion read back: jumps when true.pitch passes 90 deg", "true.yaw": "as true.roll",
         "true.qw": "true.pitch", "true.qx": "true.pitch and the gust", "true.qy": "true.pitch", "true.qz": "true.pitch and the gust",
         "imu.q": "true.q", "imu.p": "the air's roll, and high pitch rates couple in (true.q)", "imu.r": "high pitch rates couple in (true.q)",
         "imu.ay": "high pitch rates couple in (true.q)", "imu.ax": "true.q (coupling)", "imu.az": "true.q (coupling)", "air.beta": "true.q (coupling)",
         "ctrl.throttle": "true.q (coupling)", "ctrl.aileron": "imu.p", "ctrl.rudder": "imu.r and imu.ay", "power.bus": "its own noise only",
         "env.wind": "the weather; no event", "ambient.temp": "the time; no event"}
    units = {n: f"{n}" for n in d}
    drivers = {}
    with core.patched(make_nav_fault, np=core.NP(0), DUR=2.0):
        for full in make_nav_fault.run(False, seed):
            if full != "time":
                drivers[full] = d[units[full.split(" [")[0]]]
    return core.Recipe(name, "make_nav_fault", False, seed, noise, f"{50 / every:g} Hz", events, world, drivers)


# ------------------------------------------------------------------ param_change: a pump on a motor

def param_change(name, seed, noise, rate, kt, steps):
    events = [_ev(f"step{j + 1}", "step", at, f"the current command goes to {val} A") for j, (at, val) in enumerate(steps)]

    def world(on, k):
        live = [s for e, s in zip(events, steps) if e["id"] in on]

        def select(_conds, _choices, default=0.0):
            t = np.round(np.arange(0.0, make_param_change.DUR, 1.0 / rate), 6)
            cmd = np.full(len(t), default)
            for at, val in live:
                cmd[t >= at - 1e-9] = val
            return cmd
        with core.patched(make_param_change, np=core.NP(k, select=select), RATE=float(rate)):
            c = make_param_change.run(kt, seed)
        t = c.pop("time")
        return [("", t, c)]
    drivers = {"cmd.current [A]": "the current steps", "motor.torque [N*m]": "cmd.current x param.kt", "shaft.speed [rad/s]": "motor.torque less friction and the pump's load",
               "pump.flow [l/min]": "shaft.speed, through 0.4 s", "line.pressure [bar]": "pump.flow squared, through 1 s",
               "tank.level [m]": "line.pressure fills it, the level empties it", "supply.voltage [V]": "constant", "ambient.temp [degC]": "the time; no event",
               "param.kt [N*m/A]": "constant"}
    return core.Recipe(name, "make_param_change", False, seed, noise, f"{rate} Hz", events, world, drivers)


# ------------------------------------------------------------------ sim_vs_flight: attitude doublets, ATT and IMU at their own rates

def sim_vs_flight(name, seed, noise, every, doublets, length):
    events = [_ev(f"doublet{j + 1}", "smooth start (a stick doublet)", at, f"{ax} doublet of {amp} deg, half {half} s, through the stick's filter")
              for j, (at, ax, amp, half) in enumerate(doublets)]

    def world(on, k):
        got = {"ATT": [], "RATE": [], "IMU": []}

        def msg(kind, *vals):
            if kind in got:
                got[kind].append(vals)
            return make_test_bin.msg(kind, *vals)
        mk = SimpleNamespace(FMTS=make_test_bin.FMTS, fmt_msg=make_test_bin.fmt_msg, msg=msg)
        live = tuple(d for e, d in zip(events, doublets) if e["id"] in on)
        with core.patched(make_sim_vs_flight, np=core.NP(k, seed), mk=mk, DOUBLETS=live, BOOT_END=make_sim_vs_flight.BOOT_AT_SIM0 + length):
            make_sim_vs_flight.write_flight(os.devnull)
        out = []
        for kind, names, cols, step in (
                ("ATT", ("DesRoll", "Roll", "DesPitch", "Pitch", "DesYaw", "Yaw"), (1, 2, 3, 4, 5, 6), every),
                ("RATE", ("RDes", "R", "PDes", "P"), (1, 2, 3, 4), every),
                ("IMU", ("GyrX", "GyrY", "GyrZ", "AccX", "AccY", "AccZ"), (2, 3, 4, 5, 6, 7), every)):
            a = np.array(got[kind], dtype=float)
            t = np.round(a[:, 0] * 1e-6 - make_sim_vs_flight.BOOT_AT_SIM0, 6)
            out.append((kind, *core.cut(t, {n: a[:, c] for n, c in zip(names, cols)}, -3.0, length, step)))
        return out
    drivers = {"DesRoll": "the pilot's roll doublets", "Roll": "DesRoll: a second-order loop, 45 ms late", "DesPitch": "the pilot's pitch doublets",
               "Pitch": "DesPitch: a second-order loop, 45 ms late", "DesYaw": "constant", "Yaw": "a slow swing of its own; no event",
               "RDes": "DesRoll's rate (a central difference: a sample before it)", "R": "Roll's rate (a central difference)",
               "PDes": "DesPitch's rate (a central difference: a sample before it)", "P": "Pitch's rate (a central difference)",
               "GyrX": "the roll rate (and 82 Hz vibration)", "GyrY": "the pitch rate (and 82 Hz vibration)", "GyrZ": "its own noise only",
               "AccX": "82 Hz vibration only", "AccY": "82 Hz vibration only", "AccZ": "gravity and 82 Hz vibration only"}
    return core.Recipe(name, "make_sim_vs_flight", False, seed, noise, f"ATT / RATE {50 / every:g} Hz, IMU {250 / every:g} Hz", events, world, drivers)


# ------------------------------------------------------------------ can_bus: a car, each module at its own rate

def can_bus(name, seed, noise, every, v0, length, speeds, turns, dropout=None, lock=None):
    events = [_ev(f"speed{j + 1}", "ramp", at, f"the speed set point moves by {dv} km/h over {d} s") for j, (at, dv, d) in enumerate(speeds)]
    events += [_ev(f"turn{j + 1}", "smooth start", c - d / 2, f"a turn of {ang} deg over {d} s") for j, (c, d, ang) in enumerate(turns)]
    if dropout:
        events.append(_ev("dropout", "step (a fault, and what it latches 0.12 s later)", dropout, "the front-left sensor reads 0 for 1 s; the ABS latches it"))
    if lock:
        events.append(_ev("lock", "ramp (0.15 s down and up)", lock, "the front-right wheel locks for 0.6 s"))

    def world(on, k):
        knots, v = [(0.0, v0)], v0
        for j, (at, dv, d) in enumerate(speeds):
            if f"speed{j + 1}" in on:
                knots += [(at, v), (at + d, v + dv)]
                v += dv
        knots.append((length, v))
        off = (NEVER, NEVER + 1)
        with core.patched(make_can_bus, np=core.NP(k), SEED=seed, DUR=float(length), SPEED=knots, GEAR=[(0, "D")], MODE=[(0, "NORMAL")],
                          TURNS=[x for j, x in enumerate(turns) if f"turn{j + 1}" in on],
                          DROPOUT=(dropout, dropout + 1.0) if "dropout" in on else off, FAULT_AT=dropout + 0.12 if "dropout" in on else NEVER,
                          LOCK=(lock, lock + 0.6) if "lock" in on else off):
            d = make_can_bus.drive()
        out = []
        for group, step, cols in (("WheelSpeeds", 10, {"fl": d["ws_fl"], "fr": d["ws_fr"], "rl": d["ws_rl"], "rr": d["ws_rr"]}),
                                  ("Motor", 10, {"speed": d["rpm"], "torque": d["torque"], "torque_cmd": d["cmd"]}),
                                  ("Brake", 10, {"pressure": d["pressure"], "pedal": d["brake_pedal"], "abs_state": d["abs_state"], "wss_fault": d["fault"]}),
                                  ("Steering", 20, {"angle": d["hand"]}),
                                  ("Drive", 50, {"accel_pedal": d["accel_pedal"], "vehicle_speed": d["v"] * 3.6}),
                                  ("Battery", 50, {"voltage": d["volt"], "current": d["cur"], "soc": d["soc"]})):
            out.append((group, *core.cut(d["t"], cols, 4.0, length - 1.0, step * every)))
        return out
    ws = "the speed and the yaw rate of the turns"
    drivers = {"fl": ws + "; the dropout", "fr": ws + "; the lock", "rl": ws, "rr": ws, "speed": "the vehicle's speed (motor rpm)",
               "torque": "torque_cmd through 30 ms", "torque_cmd": "the force the speed set point needs", "pressure": "what braking the motor cannot give",
               "pedal": "brake pressure", "abs_state": "the latched sensor fault", "wss_fault": "the latched sensor fault",
               "angle": "the turns (its size from the speed)", "accel_pedal": "torque_cmd", "vehicle_speed": "the speed set point (smoothed 0.8 s, centred: begins 0.4 s early)",
               "voltage": "the charge and the current", "current": "torque x motor speed", "soc": "the integral of the current"}
    return core.Recipe(name, "make_can_bus", False, seed, noise, f"{50 / every:g} / {25 / every:g} / {10 / every:g} Hz", events, world, drivers)


# ------------------------------------------------------------------ engine_dyno: an engine stepped between set points

def dyno(name, seed, noise, rate, hold, ramp, points):
    events = [_ev(f"point{j}", "ramp" if ramp > .5 else "step", j * (hold + ramp) - ramp,
                  f"the set point moves from {points[j - 1]} to {points[j]} (rpm, throttle %)") for j in range(1, len(points))]

    def world(on, k):
        pts = [points[0]]
        for j in range(1, len(points)):
            pts.append(points[j] if f"point{j}" in on else pts[-1])
        with core.patched(make_engine_dyno, np=core.NP(k), RATE=float(rate), HOLD=float(hold), RAMP=float(ramp), schedule=lambda: pts):
            c = make_engine_dyno.sweep(seed)
        t = c.pop("Time")
        del c["Exhaust_C"]                      # smoothed by a centred window: it would move before its cause
        return [("", t, c)]
    drivers = {"RPM": "the speed set point", "Throttle_pct": "the throttle set point", "Torque_Nm": "Throttle_pct and RPM",
               "Power_kW": "Torque_Nm x RPM", "BSFC_g_kWh": "RPM and Throttle_pct", "Coolant_C": "Power_kW",
               "Vibration_g": "RPM (a resonance near 4250) and Throttle_pct"}
    return core.Recipe(name, "make_engine_dyno (sweep)", False, seed, noise, f"{rate} Hz", events, world, drivers)


# ------------------------------------------------------------------ simulation: the servo

def servo(name, seed, noise, every, mass, friction, moves, length=12.0):
    events = [_ev(f"move{j + 1}", kind, at, f"the position command moves by {amp} ({kind}, {d} s)") for j, (kind, at, amp, d) in enumerate(moves)]

    def world(on, k):
        t = np.round(np.arange(0, length, 0.001), 6)
        cmd = np.zeros(len(t))
        for e, (kind, at, amp, d) in zip(events, moves):
            if e["id"] in on:
                x = np.clip((t - at) / d, 0, 1) if d else (t >= at - 1e-9).astype(float)
                cmd += amp * (0.5 - 0.5 * np.cos(np.pi * x) if kind == "smooth start" else x)
        with core.patched(make_simulation_examples, np=core.NP(k)):
            pos, cur = make_simulation_examples._servo(t, cmd, mass=mass, friction=friction, noise=noise and 0.004, seed=seed)
        return [("cmd", *core.cut(t, {"pos_cmd": cmd}, 0, NEVER, 5 * every)), ("plant", *core.cut(t, {"pos": pos}, 0, NEVER, 2 * every)),
                ("drive", *core.cut(t, {"current": cur}, 0, NEVER, 5 * every))]
    drivers = {"pos_cmd": "the command moves", "pos": "drive.current, against the friction", "current": "pos_cmd less plant.pos (and its rate), within 60"}
    return core.Recipe(name, "make_simulation_examples (servo)", False, seed, noise, f"cmd / current {200 / every:g} Hz, pos {500 / every:g} Hz", events, world, drivers)


# ------------------------------------------------------------------ homework: a step, simulated and measured

def homework(name, seed, noise, step_at):
    events = [_ev("step", "step", step_at, "the command steps from 0 to 1, in the model and on the bench")]

    def world(on, k):
        with core.patched(make_homework, np=core.NP(k, seed), STEP_AT=float(step_at) if "step" in on else NEVER):
            ts, us, ys = make_homework.simulation()
            tm, um, ym = make_homework.measurement()
        return [("sim", ts, {"u": us, "y": ys}), ("meas", tm, {"u": um, "y": ym})]
    drivers = {"sim.u": "the step", "sim.y": "sim.u: a second-order system", "meas.u": "the step", "meas.y": "meas.u: a second-order system, 20 ms late"}
    return core.Recipe(name, "make_homework", False, seed, noise, "sim 500 Hz, meas 100 Hz", events, world, drivers)


# ------------------------------------------------------------------ report_demo: a mission in a gust with the GPS lost

def report_demo(name, seed, noise, every):
    # from 75 s: a roll doublet at 60-70 s has no switch; the ground speeds are left out (constant here, and their float dust is a "jump")
    events = [_ev("gust", "burst and a fault in one (they share one switch in the generator)", 140.0,
                  "a gust on the roll at 140-160 s; the GPS receiver lost, and the navigation drifting, at 150-170 s")]
    names = {"ctrl.alt_cmd [m]": "alt_cmd", "ctrl.alt [m]": "m_alt", "ctrl.speed_cmd [m/s]": "speed_cmd", "ctrl.speed [m/s]": "m_speed",
             "ctrl.roll_cmd [deg]": "roll_cmd", "ctrl.roll [deg]": "m_roll", "ctrl.pitch_cmd [deg]": "pitch_cmd", "ctrl.pitch [deg]": "m_pitch",
             "act.elevator [deg]": "elevator", "sim.att.roll [deg]": "roll", "sim.att.pitch [deg]": "pitch", "sim.att.yaw [deg]": "yaw",
             "nav.n [m]": "nav_n", "nav.e [m]": "nav_e", "nav.alt [m]": "nav_alt",
             "gps.n [m]": "gps_n", "gps.e [m]": "gps_e", "gps.alt [m]": "gps_alt"}

    def world(on, k):
        with core.patched(make_report_demo, np=core.NP(k, seed), PHASES=[(0, "CRUISE")]):
            t, o = make_report_demo.simulate("gust" in on)
        return [("", *core.cut(t, {n: o[key] for n, key in names.items()}, 75.0, 169.9, every))]
    d = dict.fromkeys(names, "the mission's set points; no event")
    d.update({"ctrl.roll [deg]": "the gust's own roll response (150-170 none)", "sim.att.roll [deg]": "the gust",
              "nav.n [m]": "the truth and a drift while the GPS is lost (150 s on)", "nav.e [m]": "as nav.n", "nav.alt [m]": "the truth, a slow wave; no event",
              "gps.n [m]": "the truth and noise; nothing while lost (150-170 s)", "gps.e [m]": "as gps.n", "gps.alt [m]": "as gps.n"})
    return core.Recipe(name, "make_report_demo", False, seed, noise, f"{10 / every:g} Hz", events, world, d)


# ------------------------------------------------------------------ the recordings, from written seeds

def recipes():
    out = []
    for j, (seed, noise, rate, payload) in enumerate([(101, 1, 50, 2.4), (102, 2, 100, 2.4), (103, .5, 25, 2.4), (104, 1, 100, 1.2), (105, 0, 50, 2.4), (106, 2, 50, 1.6)]):
        r = np.random.default_rng(seed)
        gusts = [round(float(x + r.uniform(0, 8)) * 4) / 4 for x in (22, 45, 70)]
        out.append(investigate(f"investigate_{j + 1}", seed, noise, rate, payload, gusts))
    for j, (seed, noise, every, fault) in enumerate([(111, 1, 1, 30.4), (112, 2, 2, 31.7), (113, .5, 1, 33.1)]):
        out.append(nav_fault(f"nav_fault_{j + 1}", seed, noise, every, fault))
    for j, (seed, noise, rate, kt) in enumerate([(121, 1, 50, .050), (122, .5, 20, .056), (123, 2, 100, .045), (124, 0, 50, .052), (125, 1, 25, .048)]):
        r = np.random.default_rng(seed)
        at = [round(float(a + r.uniform(0, 4)), 1) for a in (4, 16, 28)]
        vals = [float(v) for v in r.permutation([8, 18, 28, 36])[:3]]
        out.append(param_change(f"param_change_{j + 1}", seed, noise, rate, kt, list(zip(at, vals))))
    for j, (seed, noise, every) in enumerate([(131, 1, 1), (132, 2, 2), (133, .5, 1), (134, 1, 1)]):
        r = np.random.default_rng(seed)
        doublets = [(round(float(a + r.uniform(0, 4)), 2), ax, float(r.choice([8, 12, 16, 22])), float(r.choice([.8, 1.2, 1.5])))
                    for a, ax in zip((4, 14, 24, 34), r.permutation(["roll", "roll", "pitch", "pitch"]).tolist())]
        out.append(sim_vs_flight(f"sim_vs_flight_{j + 1}", seed, noise, every, doublets, 44.0))
    for j, (seed, noise, every) in enumerate([(141, 1, 1), (142, 2, 2), (143, .5, 1), (144, 1, 1)]):
        r = np.random.default_rng(seed)
        u = lambda a, w=3.0: round(float(a + r.uniform(0, w)), 2)                                           # noqa: E731
        speeds = [(u(9), float(r.choice([20, 30])), float(r.choice([3, 5]))), (u(36), float(r.choice([-25, -18])), float(r.choice([1.5, 3])))]
        turns = [(u(24), float(r.choice([5, 6])), float(r.choice([-60, 45, 90])))]
        out.append(can_bus(f"can_bus_{j + 1}", seed, noise, every, 45.0, 52.0, speeds, turns, dropout=u(17), lock=u(45, 2) if j % 2 == 0 else None))
    for j, (seed, noise, rate, ramp) in enumerate([(151, 1, 10, 1.0), (152, 2, 20, .1), (153, .5, 5, 1.0), (154, 1, 20, 1.0)]):
        r = np.random.default_rng(seed)
        points = [(int(a), int(b)) for a, b in zip(r.choice([1500, 2500, 3500, 4500, 5500], 5, replace=False), r.choice([20, 35, 50, 65, 80, 95], 5, replace=False))]
        out.append(dyno(f"dyno_{j + 1}", seed, noise, rate, float(r.choice([7, 9, 11])), ramp, points))
    for j, (seed, noise, every) in enumerate([(161, 1, 1), (162, 2, 2), (163, .5, 1), (164, 1, 1)]):
        r = np.random.default_rng(seed)
        kinds = r.permutation(["step", "ramp", "smooth start", "step"]).tolist()
        moves = [(kd, round(float(a + r.uniform(0, .8)), 3), float(r.choice([-6, -4, 5, 8, 10])), 0.0 if kd == "step" else float(r.choice([.3, .6])))
                 for kd, a in zip(kinds, (1, 3.8, 6.6, 9.4))]
        out.append(servo(f"servo_{j + 1}", seed, noise, every, float(r.choice([.8, 1, 1.3])), float(r.choice([.6, 1])), moves))
    out.append(homework("homework_1", 171, 1, 1.46))
    out.append(report_demo("report_demo_1", 181, 1, 1))
    out.append(report_demo("report_demo_2", 182, 2, 2))
    return out
