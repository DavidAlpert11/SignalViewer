"""The third trial's recordings: the second's makers (tools/spread_trial2) with other seeds, event times, rates and noise,
and two generators of its own. Nothing here asks the engine anything."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.normpath(os.path.join(HERE, "..", "spread_trial2")), HERE,
                os.path.normpath(os.path.join(HERE, "..", "..", "backend"))]

import numpy as np  # noqa: E402
import gen_battery  # noqa: E402
import gen_lift  # noqa: E402
import gen_press  # noqa: E402
import gen_water  # noqa: E402
import trial_existing as old  # noqa: E402
import trial_new  # noqa: E402

_ev = trial_new._ev


# ------------------------------------------------------------------ the shipped generators

def shipped():
    out = []
    for j, (seed, noise, rate, payload) in enumerate([(2101, .7, 40, 2.2), (2102, 1.6, 80, 2.6), (2103, .25, 20, 2.3), (2104, 1.3, 64, 1.4),
                                                      (2105, 2.5, 40, 2.5), (2106, .7, 32, 1.8)]):
        r = np.random.default_rng(seed)
        gusts = [round(float(x + r.uniform(0, 8)) * 5) / 5 for x in (20, 47, 72)]
        out.append(old.investigate(f"t3_investigate_{j + 1}", seed, noise, rate, payload, gusts))
    for j, (seed, noise, every, fault) in enumerate([(2111, .7, 3, 34.6), (2112, 1.6, 4, 36.2)]):
        out.append(old.nav_fault(f"t3_nav_fault_{j + 1}", seed, noise, every, fault))
    for j, (seed, noise, rate, kt) in enumerate([(2121, .7, 40, .047), (2122, 1.3, 80, .058), (2123, 2.5, 16, .043), (2124, .25, 32, .054)]):
        r = np.random.default_rng(seed)
        at = [round(float(a + r.uniform(0, 4)), 1) for a in (5, 17, 29)]
        vals = [float(v) for v in r.permutation([6, 14, 22, 32, 40])[:3]]
        out.append(old.param_change(f"t3_param_change_{j + 1}", seed, noise, rate, kt, list(zip(at, vals))))
    for j, (seed, noise, every) in enumerate([(2131, .7, 3), (2132, 1.6, 4), (2133, 1.3, 5)]):
        r = np.random.default_rng(seed)
        doublets = [(round(float(a + r.uniform(0, 4)), 2), ax, float(r.choice([10, 14, 18, 24])), float(r.choice([.7, 1.0, 1.4])))
                    for a, ax in zip((5, 15, 25, 35), r.permutation(["roll", "roll", "pitch", "pitch"]).tolist())]
        out.append(old.sim_vs_flight(f"t3_sim_vs_flight_{j + 1}", seed, noise, every, doublets, 45.0))
    for j, (seed, noise, every) in enumerate([(2141, .7, 3), (2142, 1.6, 4), (2143, 1.3, 3)]):
        r = np.random.default_rng(seed)
        u = lambda a, w=3.0: round(float(a + r.uniform(0, w)), 2)                                           # noqa: E731
        speeds = [(u(8), float(r.choice([15, 25, 35])), float(r.choice([2, 4]))), (u(35), float(r.choice([-28, -15])), float(r.choice([2, 4])))]
        turns = [(u(25), float(r.choice([4, 7])), float(r.choice([-75, -40, 60])))]
        out.append(old.can_bus(f"t3_can_bus_{j + 1}", seed, noise, every, 55.0, 53.0, speeds, turns, dropout=u(18), lock=u(44, 2) if j != 1 else None))
    for j, (seed, noise, rate, ramp) in enumerate([(2151, .7, 2.5, 1.0), (2152, 1.3, 2, .1), (2153, .25, 1.25, 1.0)]):
        r = np.random.default_rng(seed)                   # these rates keep the generator's time, rounded to 0.1 s, without repeats
        points = [(int(a), int(b)) for a, b in zip(r.choice([1200, 2200, 3200, 4200, 5200], 5, replace=False), r.choice([25, 40, 55, 70, 90], 5, replace=False))]
        out.append(old.dyno(f"t3_dyno_{j + 1}", seed, noise, rate, float(r.choice([8, 10, 12])), ramp, points))
    for j, (seed, noise, every) in enumerate([(2161, .7, 3), (2162, 1.6, 4), (2163, 1.3, 3)]):
        r = np.random.default_rng(seed)
        kinds = r.permutation(["step", "ramp", "smooth start", "step"]).tolist()
        moves = [(kd, round(float(a + r.uniform(0, .8)), 3), float(r.choice([-7, -5, 4, 7, 11])), 0.0 if kd == "step" else float(r.choice([.4, .8])))
                 for kd, a in zip(kinds, (1.2, 4, 6.8, 9.6))]
        out.append(old.servo(f"t3_servo_{j + 1}", seed, noise, every, float(r.choice([.7, 1.1, 1.5])), float(r.choice([.5, .9])), moves))
    out.append(old.homework("t3_homework_1", 2171, 1.3, 2.18))
    return out


# ------------------------------------------------------------------ the press and the battery, other mixtures

PRESS = [(1.3, 3, ["load", "fault3", "burst"]), (.7, 3, ["pair", "drift", "load", "smooth"]), (1.6, 4, ["load", "ramp", "step", "burst"]),
         (2.5, 3, ["drift", "pair", "ramp", "load"])]
BATTERY = [(1.3, 3, ["pair", "burst", "ramp"]), (.7, 4, ["fault3", "smooth", "step", "drift"]), (1.6, 3, ["drift", "pair", "ramp"]),
           (.25, 4, ["burst", "step", "fault3"])]


def press_events(r, plan):
    """The second set's, with the load really put on the ram: there it was a `step`, which gen_press gives to the command."""
    events, length = trial_new.press_events(r, plan)
    return [{**e, "kind": "load"} if e.get("amp") == 6000.0 else e for e in events], length


def old_new():
    out = []
    for label, module, plans, events, base in (("press", gen_press, PRESS, press_events, 2201),
                                               ("battery", gen_battery, BATTERY, trial_new.battery_events, 2301)):
        for j, (noise, rate, plan) in enumerate(plans):
            r = np.random.default_rng(base + j)
            ev, length = events(r, plan)
            out.append(trial_new._recipe(module, f"t3_{label}_{j + 1}", base + j, noise, rate, ev, length))
    return out


# ------------------------------------------------------------------ the two new generators

def lift_events(r, plan):
    """The events of a lift recording. Each item of `plan` has its own stretch; most of them ride on a car call."""
    out, at, floor = [], 2.0, 0
    for j, item in enumerate(r.permutation(plan).tolist()):
        t = round(at + float(r.uniform(0, 1.5)), 2)
        i = f"e{j + 1}_{item}"
        if item in ("load", "boarding"):                                  # passengers, while the car stands with its door open
            kg = float(r.choice([160, 240, 320, -90]))
            kind = "step" if item == "load" else "ramp"
            out.append(_ev(i, kind, t, f"passengers: {kg:g} kg {'at once' if kind == 'step' else 'over 3 s'}", what_of="load", amp=kg, long=3.0))
            at += 7.0
            continue
        floor = int(r.choice([f for f in range(6) if abs(f - floor) >= 2]))
        out.append(_ev(i + "_call", "call", t, f"a car call to floor {floor}", what_of="call", floor=floor))
        ride = round(t + 5.0 + float(r.uniform(0, 0.6)), 2)              # the car is under way by then
        if item == "safety3":
            for n in range(3):
                out.append(_ev(f"{i}{n + 1}", "fault", ride + 2.6 * n, f"a loose safety contact opens for 0.35 s, time {n + 1} of 3",
                               what_of="safety", long=0.35))
        elif item == "dip":
            out.append(_ev(i, "smooth", ride, "the mains sags smoothly by 175 V over 1.5 s and stays for 5 s", what_of="mains", amp=175.0, long=1.5, until=5.0))
        elif item == "burst":
            out.append(_ev(i, "burst", ride, "a bad rail joint: the car shakes at 23 Hz for 1.2 s", what_of="rail", amp=0.6, long=1.2))
        elif item == "drift":
            out.append(_ev(i, "drift", ride - 1.0, "the guides run dry: friction grows by 90 N each second, from here on", what_of="friction", amp=90.0))
            out.append(_ev(i + "_mains", "step", ride, "the mains steps down by 165 V (beside the drift)", what_of="mains", amp=165.0, until=4.0))
        elif item == "pair":
            out.append(_ev(i + "_load", "step", t, "200 kg step in, in the same sample as the call", what_of="load", amp=200.0))
        at += 30.0 if item == "safety3" else 18.0
    return out, round(at + 4.0, 1)


def water_events(r, plan):
    out, at = [], 12.0
    for j, item in enumerate(r.permutation(plan).tolist()):
        t = round(at + float(r.uniform(0, 4)), 2)
        i = f"e{j + 1}_{item}"
        sign = float(r.choice([-1, 1]))
        if item == "level":
            out.append(_ev(i, "step", t, f"the level set point steps by {0.3 * sign:g} m", what_of="level_set", amp=0.3 * sign))
        elif item == "demand":
            out.append(_ev(i, "ramp", t, f"the demand ramps by {22 * sign:g} % over 2 s", what_of="demand", amp=22 * sign, long=2.0))
        elif item == "ph":
            out.append(_ev(i, "smooth", t, f"the pH set point moves smoothly by {0.35 * sign:g} over 3 s", what_of="ph_set", amp=0.35 * sign, long=3.0))
        elif item == "raw":
            out.append(_ev(i, "step", t, f"the raw water's alkalinity steps ({0.5 * sign:g})", what_of="raw_ph", amp=0.5 * sign))
        elif item == "temp":
            out.append(_ev(i, "step", t, f"the temperature set point steps by {6 * sign:g} degC", what_of="temp_set", amp=6 * sign))
        elif item == "burst":
            out.append(_ev(i, "burst", t, "the supply pump cavitates for 2.5 s (17 Hz)", what_of="cavitation", amp=1.0, long=2.5))
        elif item == "fault3":
            for n in range(3):
                out.append(_ev(f"{i}{n + 1}", "fault", t + 9.0 * n, f"the header's supply falls by 2.5 bar for 2 s, time {n + 1} of 3",
                               what_of="supply", amp=2.5, long=2.0))
        elif item == "pair":
            out.append(_ev(i + "_demand", "step", t, f"the demand steps by {25 * sign:g} % (in the same sample as the raw water's change)", what_of="demand", amp=25 * sign))
            out.append(_ev(i + "_raw", "step", t, f"the raw water's alkalinity steps ({-0.45 * sign:g}) (in the same sample as the demand)", what_of="raw_ph", amp=-0.45 * sign))
        elif item == "drift":
            out.append(_ev(i + "_warm", "drift", t - 2.0, "the raw water begins to warm, 0.06 degC each second, from here on", what_of="warming", amp=0.06))
            out.append(_ev(i + "_level", "step", t, f"the level set point steps by {0.25 * sign:g} m (beside the drift)", what_of="level_set", amp=0.25 * sign))
        at += 45.0 if item == "fault3" else 35.0
    return out, round(at + 8.0, 1)


# (noise times, every how many of the recorder's usual samples, the plan)
LIFT = [(1.15, 1, ["load", "safety3", "trip"]), (.7, 1, ["pair", "dip", "boarding", "trip"]), (1.6, 2, ["burst", "drift", "load"]),
        (1.3, 1, ["safety3", "pair", "boarding"]), (.25, 1, ["trip", "dip", "burst", "load"]), (2.5, 1, ["drift", "pair", "trip"]),
        (1.15, 2, ["dip", "safety3", "boarding"]), (.7, 1, ["drift", "burst", "pair", "load"]), (1.3, 2, ["trip", "safety3", "dip"])]
WATER = [(1.15, 1, ["level", "ph", "fault3"]), (.7, 1, ["demand", "burst", "temp", "raw"]), (1.6, 2, ["pair", "level", "ph"]),
         (1.3, 1, ["drift", "raw", "fault3"]), (.25, 1, ["level", "temp", "pair", "burst"]), (2.5, 1, ["demand", "raw", "ph"]),
         (1.15, 2, ["fault3", "temp", "drift"]), (.7, 1, ["pair", "demand", "burst", "level"]), (1.3, 2, ["ph", "raw", "temp", "demand"])]


def brand_new():
    out = []
    for label, module, plans, events, base in (("lift", gen_lift, LIFT, lift_events, 2401), ("water", gen_water, WATER, water_events, 2501)):
        for j, (noise, rate, plan) in enumerate(plans):
            r = np.random.default_rng(base + j)
            ev, length = events(r, plan)
            out.append(trial_new._recipe(module, f"t3_{label}_{j + 1}", base + j, noise, rate, ev, length))
    return out


def recipes():
    return shipped() + old_new() + brand_new()
