"""The recordings of the two new generators: each takes some of its events, at times thrown from the written seed."""
import gen_battery
import trial_core as core
import numpy as np
import gen_press


def _ev(i, kind, at, what, **kw):
    return {"id": i, "kind": kind, "at": round(float(at), 2), "what": what, **kw}


def _recipe(module, name, seed, noise, rate, events, length):
    every = {g: s * rate for g, s in module.EVERY.items()}

    def world(on, k):
        return [(g, *core.cut(t, cols, 0.0, length, every[g])) for g, t, cols in module.simulate(events, on, k, seed, length)]
    drivers = {}
    for g, t, cols in module.simulate([], frozenset(), 0, seed, 0.1):
        for n in cols:
            drivers[f"{g}.{n}"] = module.DRIVERS[n.split(" [")[0]]
    rates = ", ".join(f"{g} {1 / (module.DT * s):g} Hz" for g, s in every.items())
    return core.Recipe(name, module.__name__, True, seed, noise, rates, events, world, drivers)


def press_events(r, plan):
    """The events of a press recording: `plan` names them; each gets its own stretch of 7 s, in a thrown order."""
    out, at = [], 2.0
    for j, kind in enumerate(r.permutation(plan).tolist()):
        t = round(at + r.uniform(0, 1.5), 2)
        move = float(r.choice([-0.03, 0.025, 0.04, 0.07]))
        i = f"e{j + 1}_{kind}"
        if kind == "step":
            out.append(_ev(i, "step", t, f"the command steps by {move * 1000:g} mm", amp=move))
        elif kind == "ramp":
            out.append(_ev(i, "ramp", t, f"the command ramps by {move * 1000:g} mm over 1.2 s", amp=move, long=1.2))
        elif kind == "smooth":
            out.append(_ev(i, "smooth", t, f"the command moves smoothly by {move * 1000:g} mm over 1.5 s", amp=move, long=1.5))
        elif kind == "burst":
            out.append(_ev(i, "burst", t, "the pump cavitates: its flow shakes at 37 Hz for 0.8 s", amp=0.9, long=0.8))
        elif kind == "fault3":
            for n in range(3):
                out.append(_ev(f"{i}{n + 1}", "fault", t + 1.6 * n, f"a contaminant pushes the spool, time {n + 1} of 3", amp=0.12, long=0.25))
        elif kind == "load":
            out.append(_ev(i, "step", t, "a 6 kN load is put on the ram", amp=6000.0))
        elif kind == "pair":                                    # two that start in the same sample
            out.append(_ev(i + "_cmd", "step", t, f"the command steps by {move * 1000:g} mm (in the same sample as the pump's dip)", amp=move))
            out.append(_ev(i + "_dip", "dip", t, "the pump's flow falls to a tenth for 1.5 s (in the same sample as the step)", amp=0.9, long=1.5))
        elif kind == "drift":                                   # a slow drift that begins just beside a command
            out.append(_ev(i + "_leak", "drift", t - 0.5, "the piston's seal begins to wear: the leak grows slowly, from here on", amp=4e-12))
            out.append(_ev(i + "_cmd", "step", t, f"the command steps by {move * 1000:g} mm (beside the drift)", amp=move))
        at += 7.0 if kind != "fault3" else 8.5
    return out, round(at + 3.0, 1)


def battery_events(r, plan):
    out, at = [], 8.0
    for j, kind in enumerate(r.permutation(plan).tolist()):
        t = round(at + r.uniform(0, 3), 2)
        amp = float(r.choice([-25, 60, 90, 130]))
        i = f"e{j + 1}_{kind}"
        if kind == "step":
            out.append(_ev(i, "step", t, f"the load demand steps by {amp:g} A", amp=amp))
        elif kind == "ramp":
            out.append(_ev(i, "ramp", t, f"the load demand ramps by {amp:g} A over 3 s", amp=amp, long=3.0))
        elif kind == "smooth":
            out.append(_ev(i, "smooth", t, f"the load demand moves smoothly by {amp:g} A over 2.5 s", amp=amp, long=2.5))
        elif kind == "burst":
            out.append(_ev(i, "burst", t, "the load pulses by 110 A at 4 Hz for 2 s", amp=110.0, long=2.0))
        elif kind == "fault3":
            for n in range(3):
                out.append(_ev(f"{i}{n + 1}", "fault", t + 3.0 * n, f"a loose connector adds 60 mOhm, time {n + 1} of 3", amp=0.06, long=0.6))
        elif kind == "pair":
            out.append(_ev(i + "_load", "step", t, "the load demand steps by 120 A (in the same sample as the pump's failure)", amp=120.0))
            out.append(_ev(i + "_pump", "pump", t, "the coolant pump fails and stays off (in the same sample as the step)"))
        elif kind == "drift":
            out.append(_ev(i + "_day", "drift", t - 1.0, "the air begins to warm, 0.08 degC each second, from here on", amp=0.08))
            out.append(_ev(i + "_load", "step", t, f"the load demand steps by {amp:g} A (beside the drift)", amp=amp))
        at += 13.0 if kind != "fault3" else 17.0
    return out, round(at + 6.0, 1)


# (noise times, every how many of the recorder's usual samples, the events)
PRESS = [(1, 1, ["step", "ramp", "fault3", "pair"]), (2, 1, ["smooth", "burst", "drift", "load"]), (.5, 2, ["step", "pair", "burst", "smooth"]),
         (1, 1, ["fault3", "drift", "load", "ramp"]), (0, 1, ["pair", "step", "smooth", "burst"]), (1, 2, ["drift", "fault3", "step"]),
         (2, 2, ["load", "ramp", "pair", "burst"]), (.5, 1, ["smooth", "drift", "fault3"]), (1, 1, ["step", "load", "pair", "drift"]),
         (3, 1, ["ramp", "step", "burst", "fault3"])]
BATTERY = [(1, 1, ["step", "ramp", "fault3", "pair"]), (2, 1, ["smooth", "burst", "drift", "step"]), (.5, 2, ["step", "burst", "smooth", "pair"]),
           (1, 1, ["fault3", "drift", "ramp"]), (0, 1, ["step", "smooth", "burst", "pair"]), (1, 2, ["drift", "fault3", "step"]),
           (2, 1, ["ramp", "burst", "pair"]), (.5, 1, ["smooth", "drift", "fault3"]), (1, 1, ["step", "pair", "drift", "burst"]),
           (3, 2, ["ramp", "step", "burst", "fault3"])]


def recipes():
    out = []
    for label, module, plans, events, base in (("press", gen_press, PRESS, press_events, 201), ("battery", gen_battery, BATTERY, battery_events, 301)):
        for j, (noise, rate, plan) in enumerate(plans):
            r = np.random.default_rng(base + j)
            ev, length = events(r, plan)
            out.append(_recipe(module, f"{label}_{j + 1}", base + j, noise, rate, ev, length))
    return out
