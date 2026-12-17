"""Four pairs from other fields - written with what a careful engineer would say BEFORE running the code."""
import numpy as np

DT = 0.01


def loop(kp, t_end=20.0, dist=None):
    """A P controller on 1/(s(s+1)): r steps 0 -> 1 at 1 s; u = kp (r - y) (+ a disturbance on the plant's input)."""
    t = np.round(np.arange(0, t_end, DT), 6)
    y = v = 0.0
    out = {k: [] for k in ("r", "e", "u", "y", "v")}
    for ti in t:
        r = 1.0 if ti >= 1.0 else 0.0
        e = r - y
        u = kp * e + (dist(ti) if dist else 0.0)
        for k, x in zip(out, (r, e, u, y, v)):
            out[k].append(x)
        v += (u - v) * DT
        y += v * DT
    return {"ctl.r": (t, np.array(out["r"])), "ctl.e": (t, np.array(out["e"])), "ctl.u": (t, np.array(out["u"])),
            "plant.y": (t, np.array(out["y"])), "plant.v": (t, np.array(out["v"]))}


# (a) EXPECTED: ctl.u parts first at 1.0 s (the gain multiplies the step at once); e, v, y follow within a few samples
# (one line with them); nothing dramatic: no cascade, no limit, no runaway, no state. u in B goes to 3 against A's 2:
# that is beyond A's range by half of it - one "left everything A did" line at most. 2 to 3 brief lines.
def pair_a():
    return loop(2.0), loop(3.0)


# (b) EXPECTED: the measurement has a small offset from the start: plant.y parts at the very beginning (measured
# regime, "about"); u's delayed step parts near 1 s; no event (the offset is small against the range). 1 to 2 lines.
def pair_b(seed=5):
    rng = np.random.default_rng(seed)
    a = loop(2.0)
    b = {}
    for n, (t, y) in a.items():
        if n == "ctl.r":
            b[n] = (t, y)
            continue
        late = np.interp(t - 0.05, t, y)
        b[n] = (t, late + (0.02 if n == "plant.y" else 0.0) + rng.normal(0, 0.005, len(t)))
    return a, b


def thermal(extra):
    """A heater held at 60 degC by a P controller (0..100 %); a trip above 80 degC cuts the heater and starts a fan
    until it is back below 70; `extra` heat from 100 s to 200 s."""
    dt = 0.5
    t = np.round(np.arange(0, 400, dt), 6)
    T, trip = 20.0, 0.0
    cols = {k: [] for k in ("T", "P", "trip", "fan", "load")}
    for ti in t:
        load = extra if 100 <= ti < 200 else 0.0
        if T > 80:
            trip = 1.0
        elif T < 70:
            trip = 0.0
        P = 0.0 if trip else float(np.clip(8.0 * (60.0 - T), 0.0, 100.0))
        for k, x in zip(cols, (T, P, trip, trip, load)):
            cols[k].append(x)
        T += (0.5 * P + load - 0.4 * (T - 20.0) - (2.0 * (T - 20.0) if trip else 0.0) * 0.1) / 30.0 * dt
    return {"oven.temp [degC]": (t, np.array(cols["T"])), "oven.heater [%]": (t, np.array(cols["P"])),
            "prot.trip": (t, np.array(cols["trip"])), "prot.fan": (t, np.array(cols["fan"])),
            "oven.load [W]": (t, np.array(cols["load"])), "room.temp [degC]": (t, np.full(len(t), 20.0) + 0.1 * np.sin(t / 50))}


# (c) EXPECTED: at 100 s the load (an input) and then the temperature / heater part (the heater backs off to its lower
# limit 0 % while A's moves); the temperature climbs beyond anything A did (well outside: A stayed 20..60); at 80 degC
# the trip and the fan switch on in B only - and come back (the same again) when the oven is below 70; the heater
# rests at 0 and comes back. ~5 lines, each event saying when it ENDS.
def pair_c():
    return thermal(0.0), thermal(40.0)


# (d) EXPECTED: identical until a 0.3 s disturbance at 15 s: ctl.u parts first at 15.0 s, then v, y, e - one line;
# nothing else (the disturbance is small; no cascade: everything parts within the first window). 1 line.
def pair_d():
    return loop(2.0), loop(2.0, dist=lambda ti: 0.5 if 15.0 <= ti < 15.3 else 0.0)
