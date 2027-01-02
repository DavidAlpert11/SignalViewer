"""Row 16 of docs/dev/ACCURACY.md: *Why did this jump here?* on made-up recordings with a known answer (tools/accuracy.py runs it).

Written and committed before svcore/jump_here.py was run on any of it (the limits: before that, in ACCURACY.md; the cases: docs/dev/reviews/2_0/why_here_adi.md,
parts 2 and 3, each with its rates, phases and noise drawn anew). A world knows when each of its signals truly changed; `judge` says of an
answer what in it is false, what was found, and whether it is the answer the senior wrote for that case (`want`).
"""
import math
import os
import time
import re
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field

import accuracy_why_more as more
import accuracy_why_times as when
import numpy as np

RATES = (10, 25, 50, 100, 400)
NOISES = (0.0, .05, .1, .2)
ANSWERS, MANY = 300, 2000


@dataclass
class World:
    sig: dict                                     # name -> (t, y)
    a: float
    b: float
    at: float = None                              # when S truly jumps (None: it does not)
    true: dict = field(default_factory=dict)      # name -> the times it truly changes; a name that is not here never does
    known: dict = field(default_factory=dict)     # name -> how well its time can be known: sample time + 4 x noise x rise (the senior's rule)
    noise: float = 0.0                            # of S, as a part of its jump
    step: bool = True                             # S is a step (its time is checked)
    unrelated: set = field(default_factory=set)
    made: set = field(default_factory=set)
    files: dict = field(default_factory=dict)     # name -> another file it is in
    states: set = field(default_factory=set)
    before: str = None                            # the true predecessor, to be found
    more: str = None                              # to be found "more often than chance"
    jumps: int = 1
    start: float = None                           # the recording begins here
    want: object = None                           # the senior's right answer: f(answer) -> bool


def clock(rng, T, rate=None, t0=0.0):
    f = rate or RATES[rng.integers(len(RATES))]
    return np.arange(t0 + rng.uniform(0, 1 / f), T, 1 / f)


def move(t, at, size, rise=0.0, form="line"):
    if rise <= 0:
        return size * (t >= at)
    x = (t - at) / rise
    if form == "s":
        x = np.clip(x, 0, 1)
        return size * x * x * (3 - 2 * x)
    if form == "exp":
        return size * np.where(x > 0, 1 - np.exp(-4 * np.maximum(x, 0)), 0)
    return size * np.clip(x, 0, 1)


def noisy(rng, y, sd, form="gauss"):
    if form == "laplace":
        return y + rng.laplace(0, sd / np.sqrt(2), len(y))
    if form == "red" and sd:
        from scipy.signal import lfilter
        return y + lfilter([sd * np.sqrt(1 - .8 ** 2)], [1, -.8], rng.normal(0, 1, len(y)))
    return y + rng.normal(0, sd, len(y))


def background(rng, T):
    """Noise, a wave, a drift, a walk: nothing in it ever jumps."""
    t = clock(rng, T)
    k = rng.integers(4)
    if k == 0:
        return t, rng.normal(0, 1, len(t))
    if k == 1:
        return t, 5 * np.sin(2 * np.pi * t / rng.uniform(3, 30) + rng.uniform(0, 6)) + rng.normal(0, .3, len(t))
    if k == 2:
        return t, .1 * t + rng.normal(0, .3, len(t))
    return t, np.cumsum(rng.normal(0, .05, len(t)))


def period(t):
    return float(np.median(np.diff(t)))


# ------------------------------------------------------------------ one jump
def grid(noise, loud, ramp, form="line", kind="gauss"):
    def make(rng):
        T, n = 60.0, int(rng.choice([5, 20, 60]))
        at, lead = rng.uniform(20, 50), rng.uniform(.05, .8)
        w = World({}, at - .2, at + 1.2, at, noise=noise, step=not ramp, before="P")

        def add(name, when, size, sd):
            t, rise = clock(rng, T), rng.uniform(.1, 1.0) if ramp else 0.0
            w.sig[name] = (t, noisy(rng, move(t, when, size, rise, form), sd, kind))
            w.true[name] = [when]
            w.known[name] = period(t) + 4 * noise * rise
        add("S", at, 10 * rng.choice([-1, 1]), 10 * noise)
        add("P", at - lead, 10 * rng.choice([-1, 1]), 10 * noise)
        if loud:
            add("L", at + rng.uniform(-.9, .5), 1000, 10 * max(noise, .001))
        for i in range(int(rng.integers(0, 3)) if n > 5 else 0):
            add(f"F{i}", at + rng.uniform(.05, .5), 10 * rng.choice([-1, 1]), 10 * noise)
        for i in range(n - len(w.sig)):
            w.sig[f"B{i}"] = background(rng, T)
        return w
    return make


def small(noise=(0.0, .05, .1), a=-.2, b=.8, **o):
    """A small world round 30 s for one case of part 2: `o` names each signal's f(rng, sd) -> (t, y); four quiet ones beside them."""
    def make(rng, build):
        sd = 10 * float(rng.choice(noise))
        w = World({}, 30 + a, 30 + b, 30.0, noise=sd / 10)
        build(rng, w, sd)
        for j in range(4):
            t = clock(rng, 60)
            w.sig[f"q{j}"] = (t, rng.normal(0, 1, len(t)))
        if w.start:
            w.sig = {n: (t[t > w.start], y[t > w.start]) for n, (t, y) in w.sig.items()}
        for n in w.true:
            w.known.setdefault(n, period(w.sig[n][0]))
        return w
    return lambda build: (lambda rng: make(rng, build))


def put(rng, w, name, y, sd, times, rate=None, phase=None, known=None, form="gauss"):
    t = clock(rng, 60, rate) if phase is None else np.arange(phase, 60, 1 / rate)
    w.sig[name] = (t, noisy(rng, y(t), sd, form))
    if times is not None:
        w.true[name] = list(times)
        w.known[name] = known if known is not None else period(t)


def groups(ans):
    return {x["name"]: g for g in ("before", "with", "after", "cannotTell") for x in ans[g]}


def _plain(rng, w, sd):
    put(rng, w, "S", lambda t: move(t, 30, 10), sd, [30])
    put(rng, w, "P", lambda t: move(t, 29.7, 10), sd, [29.7])


def common_cause(rng, w, sd):
    _plain(rng, w, sd)                                                 # (both moved by something that is not recorded: P 0.1 s after it, S 0.4 s)
    w.before = "P"
    w.want = lambda r: groups(r).get("P") in ("before", "cannotTell")


def slow_p(rng, w, sd):
    put(rng, w, "S", lambda t: move(t, 30, 10), sd, [30], 100)
    put(rng, w, "P", lambda t: move(t, 29.95, 10), min(sd, 1), [29.95], 5)
    w.want = lambda r: groups(r).get("P") in ("before", "cannotTell")


def slow_s(rng, w, sd):
    put(rng, w, "S", lambda t: move(t, 30, 10), sd, [30], 5)
    put(rng, w, "P", lambda t: move(t, 30.05, 10), sd, [30.05], 100)
    w.b = 31.0
    w.want = lambda r: groups(r).get("P") in ("after", "cannotTell", "with")


def noisy_ramps(rng, w, sd):
    w.noise, w.step, w.b = .005, False, 31.5
    put(rng, w, "S", lambda t: move(t, 30, 10, 1.0), .05, [30], 100, known=.03)
    put(rng, w, "P", lambda t: move(t, 29.9, 10, 1.0), 1.5, [29.9], 100, known=.61)
    w.want = lambda r: groups(r).get("P") in ("before", "cannotTell")


def noisy_ramps_back(rng, w, sd):
    noisy_ramps(rng, w, sd)
    put(rng, w, "P", lambda t: move(t, 30.1, 10, 1.0), 1.5, [30.1], 100, known=.61)
    w.want = lambda r: groups(r).get("P") in ("after", "cannotTell")


def long_drift(rng, w, sd):
    sd = min(sd, .5)
    w.noise = sd / 10
    put(rng, w, "S", lambda t: .3 * np.clip(t - 20, 0, 10) + move(t, 30, 10), sd, [30])
    put(rng, w, "P", lambda t: move(t, 29.7, 10), sd, [29.7])
    w.before = "P"
    w.want = lambda r: bool(r["jump"] and r["jump"].get("drift") and abs(r["jump"]["drift"]["from"] - 20) < 2.5)


def short_drift(rng, w, sd):
    sd = min(sd, .5)
    w.noise = sd / 10
    put(rng, w, "S", lambda t: 3 * np.clip(t - 28.9, 0, 1.1) + move(t, 30, 10), sd, [30], rng.choice([50, 100, 400]))
    put(rng, w, "P", lambda t: move(t, 29.7, 10), sd, [29.7])
    w.before = "P"
    w.want = lambda r: bool(r["jump"] and r["jump"].get("drift") and abs(r["jump"]["drift"]["from"] - 28.9) < .3)


def came_back(rng, w, sd):
    put(rng, w, "S", lambda t: move(t, 28, 10) - move(t, 30, 10), sd, [28, 30])
    put(rng, w, "P", lambda t: move(t, 29.7, 10), sd, [29.7])
    w.before = "P"
    w.want = lambda r: bool(r["jump"] and r["jump"].get("cameBack") and abs(r["jump"]["cameBack"]["t"] - 28) < .2)


def spike(rng, w, sd):
    f = float(rng.choice(RATES))
    ph = rng.uniform(0, 1 / f)
    i = int(np.ceil((30 - ph) * f))
    at = ph + (i - .5) / f                                             # up for exactly two samples
    w.at, w.step = at, True
    put(rng, w, "S", lambda t: 10.0 * ((np.arange(len(t)) == i) | (np.arange(len(t)) == i + 1)), sd, [at, at + 2 / f], f, ph)
    put(rng, w, "P", lambda t: move(t, 29.6, 10), sd, [29.6])
    w.want = lambda r: bool(r["jump"] and r["jump"]["kind"] == "spike" and r["jump"]["samples"] == 2)


def state_2hz(rng, w, sd):
    put(rng, w, "S", lambda t: move(t, 30, 10), sd, [30])
    put(rng, w, "P", lambda t: (t >= 29.7).astype(float), 0, [29.7], 2)
    w.states.add("P")
    w.want = lambda r: any(x["name"] == "P" and x["change"]["lo"] - 1e-9 <= 29.7 <= x["change"]["hi"] + 1e-9 for g in ("before", "cannotTell") for x in r[g])


def toggles(rng, w, sd):
    put(rng, w, "S", lambda t: move(t, 30, 10), sd, [30])
    put(rng, w, "P", lambda t: 10.0 * ((t // .9) % 2), sd, np.arange(0, 60, .9))
    w.unrelated.add("P")
    w.want = lambda r: any(x["name"] == "P" and x["n"] >= 50 for x in r["busy"]) and "P" not in groups(r)


def north(rng, w, sd):
    sd = float(rng.choice([0, .05, .1]))
    w.at, w.a, w.b = None, 29.2, 30.2
    put(rng, w, "S", lambda t: (355 + .17 * t) % 360, sd, None)
    put(rng, w, "P", lambda t: move(t, 29.0, 10), .5, [29.0])
    w.want = lambda r: r["none"] == "wrap"


def north_beside(rng, w, sd):
    put(rng, w, "S", lambda t: move(t, 30, 10), sd, [30])
    put(rng, w, "P", lambda t: (355 + 5 / 29.7 * t) % 360, float(rng.choice([0, .05, .1])), None)
    w.want = lambda r: "P" not in groups(r)


def hole(rng, w, sd):
    put(rng, w, "S", lambda t: move(t, 30, 10), sd, [30])
    put(rng, w, "P", lambda t: move(t, 30.3, 10), sd, [30.3])
    w.sig = {n: (t[(t < 29.5) | (t > 31)], y[(t < 29.5) | (t > 31)]) for n, (t, y) in w.sig.items()}
    w.b, w.step = 31.5, False
    w.want = lambda r: groups(r).get("P") == "cannotTell" and r["jump"]["why"] == "gap"


def two_clocks(rng, w, sd):
    put(rng, w, "S", lambda t: move(t, 30, 10), sd, [30])
    put(rng, w, "P", lambda t: move(t, 30.2, 10), sd, [30.2])
    w.sig["P"] = (w.sig["P"][0] - .5, w.sig["P"][1])
    w.files["P"] = "B"
    w.want = lambda r: groups(r).get("P") == "cannotTell"


def smoothed(rng, w, sd):
    put(rng, w, "S", lambda t: move(t, 30, 10), sd, [30], rng.choice([50, 100, 400]))
    t, y = w.sig["S"]
    n = int(round(rng.uniform(.2, .8) / period(t))) | 1
    k = np.ones(n) if rng.random() < .5 else np.exp(-.5 * (np.linspace(-2.5, 2.5, n)) ** 2)
    h = n // 2
    w.sig["P"] = (t, np.convolve(np.r_[np.full(h, y[0]), y, np.full(h, y[-1])], k / k.sum(), "valid"))
    w.made.add("P")
    w.want = lambda r: "P" not in groups(r)


def together(rng, w, sd):
    f, ph = float(rng.choice(RATES)), rng.uniform(0, .01)
    put(rng, w, "S", lambda t: move(t, 30, 10), sd, [30])
    put(rng, w, "P", lambda t: move(t, 29.7, 10), sd, [29.7], f, ph)
    put(rng, w, "Q", lambda t: move(t, 29.7, 10), .5 * sd, [29.7], f, ph)
    w.before = "P"
    w.want = lambda r: any("Q" in x["together"] for g in ("before", "cannotTell") for x in r[g] if x["name"] == "P")


def far_back(stretch):
    def make(rng, w, sd):
        put(rng, w, "S", lambda t: move(t, 30, 10), sd, [30])
        put(rng, w, "P", lambda t: move(t, 27, 10), sd, [27])
        w.b = w.a + stretch if stretch == 1 else 34.0
        w.a = w.a if stretch == 1 else 29.0
        w.want = (lambda r: "P" not in groups(r) and .9 <= r["looked"]["seconds"] <= 1.6) if stretch == 1 else (lambda r: groups(r).get("P") == "before")
    return make


def nothing(rng, w, sd):
    w.at = None
    w.sig["S"] = background(rng, 60)
    put(rng, w, "P", lambda t: move(t, 29.7, 10), sd, [29.7])
    w.want = lambda r: r["none"] == "none" and not groups(r)


def at_the_start(rng, w, sd):
    _plain(rng, w, sd)
    w.start = 29.0
    w.want = lambda r: bool(r["looked"]["cut"])


def at_their_own_start(rng, w, sd):
    """(the world of the line above as it was first written: it was changed after its answer was seen; both stay)"""
    _plain(rng, w, sd)
    w.sig = {n: (t[t > 29], y[t > 29]) for n, (t, y) in w.sig.items()}
    w.want = lambda r: bool(r["looked"]["cut"])


PART2 = {"a common cause not recorded": common_cause, "P at 5 Hz, 0.05 s before": slow_p, "S at 5 Hz, P 0.05 s after it": slow_s,
         "ramps of 1 s, P noise 15 %, 0.1 s before": noisy_ramps, "ramps of 1 s, P noise 15 %, 0.1 s after": noisy_ramps_back,
         "a drift of 10 s that ends in the jump": long_drift, "a drift 1.1 s before the jump": short_drift, "it came back": came_back,
         "up and back in 2 samples": spike, "a state at 2 Hz": state_2hz, "P on and off all the time": toggles, "over north": north,
         "P over north": north_beside, "a gap in all": hole, "two files, clocks 0.5 s apart": two_clocks, "P is S smoothed": smoothed,
         "two that come together": together, "P 3 s before, a stretch of 1 s": far_back(1), "P 3 s before, a stretch of 5 s": far_back(5),
         "no jump": nothing, "1 s after the recording begins": at_the_start, "S and P begin 1 s before, the others long before": at_their_own_start}


# ------------------------------------------------------------------ several jumps, in 10 minutes
T10 = 600.0


def apart(rng, n, gap=15.0, lo=20.0, hi=570.0):
    """n moments, at least `gap` apart."""
    x = np.sort(rng.uniform(lo, hi - gap * (n - 1), n))
    return x + gap * np.arange(n)


def course(rng, times, noise, stairs, hold):
    """A signal that moves at each of these: a staircase one way, or out and back after `hold` seconds. (t, y, when it truly changes)"""
    t = clock(rng, T10)
    times = np.sort(np.asarray(times, float))
    size = 10 * rng.choice([-1, 1])
    y = size * np.searchsorted(times, t, "right").astype(float)
    true = list(times)
    if not stairs:
        ends = np.minimum(times + hold, np.r_[times[:-1] + .7 * np.diff(times), T10 + 99])        # (back before it moves again)
        y -= size * np.searchsorted(ends, t, "right")
        true += list(ends)
    return (t, y + rng.normal(0, 10 * noise, len(t))), sorted(true)


def repeated(n, cands, others, before=False, how=""):
    """n jumps of S; `cands` candidates that move by `others(rng, x)`; with `before`, P moves 0.1 - 0.5 s before each jump and 5 times more.
    how "cycle": S jumps on a cycle of its own (x: the period); "shared": all move in the same few busy stretches of 10 s (x: their starts)."""
    def make(rng):
        noise, x = float(rng.choice([0, .05, .1])), None
        if how == "cycle":
            x = rng.uniform(5, 20)
            jumps = same_cycle(rng, x)
        elif how == "shared":
            x = np.sort(rng.uniform(20, 580, rng.integers(4, 9)))
            jumps = np.sort(x + rng.uniform(0, 10, len(x)))
        else:
            jumps = apart(rng, n)
        stairs, hold = bool(rng.integers(2)), 1.5 if how else rng.uniform(3, 8)
        at = float(jumps[rng.integers(len(jumps))])
        w = World({}, at - .3, at + .7, at, noise=noise, jumps=len(jumps))

        def add(name, times, stairs, hold):
            w.sig[name], w.true[name] = course(rng, times, noise, stairs, hold)
            w.known[name] = period(w.sig[name][0])
        add("S", jumps, stairs, hold)
        if before:
            add("P", np.r_[jumps - rng.uniform(.1, .5, n), rng.uniform(5, 595, 5)], stairs, hold)
            w.before, w.more = "P", "P" if n >= 3 else None
        for i in range(cands - before):
            add(f"C{i}", others(rng, x), bool(rng.integers(2)), min(hold, 2.0))
            w.unrelated.add(f"C{i}")
        return w
    return make


def few(rng, _):
    return rng.uniform(5, 595, rng.integers(3, 20))


def busy(rng, _):
    return rng.uniform(5, 595, rng.integers(60, 300))


def cycle(rng, _):
    p = rng.uniform(5, 20)
    return np.arange(rng.uniform(1, p), T10, p)


def same_cycle(rng, p):
    x = np.arange(rng.uniform(1.5, p), T10 - 2, p)
    return np.maximum(x + rng.normal(0, .03 * p, len(x)), 1.1)


def shared_of(changes):
    def shared(rng, m):
        return (m[:, None] + rng.uniform(0, 10, (len(m), changes))).ravel()
    return shared


REPEATED = {**{f"{n} jump{'s' if n > 1 else ''}, P before each and 5 times more, 29 unrelated": repeated(n, 30, few, before=True) for n in (1, 2, 3, 7)},
            **{f"{n} jump{'s' if n > 1 else ''}, 30 unrelated, 60 - 300 changes": repeated(n, 30, busy) for n in (1, 2, 3, 7)},
            **{f"{n} jumps, 30 unrelated, 3 - 20 changes": repeated(n, 30, few) for n in (3, 7)},
            **{f"{n} jumps, 30 steady cycles": repeated(n, 30, cycle) for n in (3, 7)},
            "S and 10 others each on its own cycle of one period": repeated(0, 10, same_cycle, how="cycle"),
            **{f"shared manoeuvres, 10 others of {c} changes in each": repeated(0, 10, shared_of(c), how="shared") for c in (3, 8, 20)}}


def cases():
    out = {}
    for ramp in (False, True):
        for loud in (True, False):
            for noise in NOISES:
                out[f"{'ramps' if ramp else 'steps'}, {'a louder one beside it' if loud else 'alone'}, noise {noise:.0%}"] = grid(noise, loud, ramp)
    # not in the senior's list: other courses and other noise (false answers only are judged against a limit he set; found: the same)
    out["S-shaped rises, noise 5 %"] = grid(.05, False, True, "s")
    out["S-shaped rises, no noise"] = grid(0.0, False, True, "s")
    out["exponential rises, noise 5 %"] = grid(.05, False, True, "exp")
    out["steps, noise with a heavy tail, 10 %"] = grid(.1, False, False, "line", "laplace")
    out["steps, noise that wanders, 10 %"] = grid(.1, False, False, "line", "red")
    out.update({name: small()(build) for name, build in PART2.items()})
    out.update(REPEATED)
    out.update(more.WORLDS)
    out.update(when.WORLDS)
    return out


SHAPED = ("S-shaped", "exponential")          # how well these are known is not the senior's line: what is found of them is told, not judged


# ------------------------------------------------------------------ the judge
def judge(w, ans, asked):
    """(what is false in the answer [texts], what was found {thing: bool}, the senior's answer: bool / None, how P was told)"""
    bad, got = [], {}
    if ans["about"]["id"] != asked:
        bad.append(f"answered for {ans['about']['name']}")
    jump, place = ans["jump"], groups(ans)
    if w.at is None:
        if jump:
            bad.append(f"a jump where there is none, at {jump['t']:.3f}")
        if place:
            bad.append("candidates under no jump")
        return bad, got, w.want(ans) if w.want else None, None
    if jump is None:
        if w.noise <= .125:
            bad.append(f"no jump where there is one ({ans['none']})")
        else:
            got["a jump of 5 noises"] = False
        return bad, got, False if w.want else None, None
    if w.noise > .125:
        got["a jump of 5 noises"] = True
    # where S itself truly jumps twice in the stretch (shared manoeuvres), the answer is judged by the one it is about
    inside = [u for u in w.true["S"] if w.a - 2 * period(w.sig["S"][0]) <= u <= w.b]
    if len(inside) > 1:
        w.at = min(inside, key=lambda u: abs(u - jump["t"]))
    t, _y = w.sig["S"]
    if w.step and w.noise <= .1:
        first = float(t[min(len(t) - 1, int(np.searchsorted(t, w.at)))])
        got["the time within one sample"] = abs(jump["t"] - first) <= period(t) * 1.001
    for group in ("before", "with", "after", "cannotTell"):
        for x in ans[group]:
            n = x["name"]
            if n in w.made:
                bad.append(f"{n} is made of S: {group}")
                continue
            real = w.true.get(n)
            if not real:
                bad.append(f"{n} never changes: {group}")
                continue
            if n in w.files:
                if group != "cannotTell":
                    bad.append(f"{n} on another clock: {group}")
                continue
            # (the change that is told of: one inside the band it is told in, else the nearest)
            u = min([v for v in real if x["change"]["lo"] - 1e-9 <= v <= x["change"]["hi"] + 1e-9] or real, key=lambda v: abs(v - x["change"]["t"]))
            if group == "before" and u >= w.at:
                bad.append(f"{n} came {u - w.at:.3f} s after: before")
            if group == "after" and u <= w.at:
                bad.append(f"{n} came {w.at - u:.3f} s before: after")
            if group == "with" and abs(u - w.at) > w.known["S"] + w.known.get(n, 0) + .02:
                bad.append(f"{n} came {u - w.at:+.3f} s: with")
            c = x["count"]
            if n in w.unrelated and (c["every"] or c["more"]):
                bad.append(f"{n} is unrelated: {'every time' if c['every'] else 'more often than chance'}, {c['k']} of {c['n']}")
            if c["n"] < 2 and (c["every"] or c["more"]):
                bad.append(f"{n}: a word of strength of one jump")
    lead = None
    if w.before:
        lead = w.at - max(v for v in w.true[w.before] if v < w.at)
        if w.noise <= .1 and lead > w.known["S"] + w.known[w.before] and w.before not in w.files:
            got["the true predecessor"] = place.get(w.before) == "before"
    if w.more and w.noise <= .1:
        # (a jump of S the answer did not count is a loss of the answer, too)
        # (said of it wherever it stands: at this one jump its place may not be told, and the words are about all of them)
        got[f"more often than chance, {w.jumps} jumps"] = any(x["name"] == w.more and x["count"]["more"] for group in ("before", "with", "cannotTell") for x in ans[group])
    return bad, got, w.want(ans) if w.want else None, place.get(w.before or "P", "not listed")


# ------------------------------------------------------------------ the product, asked
_APP = None


def _app():
    global _APP
    if _APP is None:
        import tempfile

        import accuracy
        _APP = accuracy.Product(tempfile.mkdtemp(prefix="sv-why-"))
    return _APP


def ask(app, w):
    from svcore.models import Run, Signal
    ids = {}
    for file in ("A", *sorted(set(w.files.values()))):
        names = [n for n in w.sig if w.files.get(n, "A") == file]
        longest = max((w.sig[n][0] for n in names), key=len)
        run = Run(file_path=f"why {file}", csv_display_name=f"why {file}", time=longest)
        for n in names:
            t, y = w.sig[n]
            run.signals[n] = Signal(name=n, data=y, time=t)
        run.compute_metadata()
        ids[file] = app.store.add_pushed(f"why {file}", run)[0].id
    for n in w.states:
        app.store.read_as[n] = "state"
    asked = f"{ids['A']}/S"
    ans = app.post("/api/jumphere", {"signal": asked, "a": w.a, "b": w.b, "runs": list(ids.values()), "at": getattr(w, "pointed", None)})
    app.clear()
    app.store.read_as.clear()
    return ans, asked


def _run(job):
    name, lo, hi = job
    make, app = cases()[name], _app()
    out = []
    for i in range(lo, hi):
        w = make(np.random.default_rng([sum(map(ord, name)), i]))
        ans, asked = ask(app, w)
        if name in when.WORLDS:
            bad, how, found, first = when.judge(w, ans)
            out.append((i, bad, {**({name: found} if found is not None else {}), **({f"{name}: told by its first sample": first} if first is not None else {})}, None, how))
            continue
        if name in more.WORLDS:
            found = {f"more often than chance, {name}": any(x["name"] == w.more and x["count"]["more"] for g in more.GROUPS for x in ans[g])} if w.more else {}
            out.append((i, more.judge(w, ans), found, w.want(ans) if w.want else None, bool(more.judge(w, ans, strict=True))))
            continue
        bad, got, want, how = judge(w, ans, asked)
        out.append((i, bad, got, want, how))
    return name, out


def run(names, count, start=0, workers=2):
    size = 25
    jobs = [(n, lo, min(lo + size, count)) for n in names for lo in range(start, count, size)]
    got = {n: [] for n in names}
    if workers == 1:
        for j in jobs:
            got[j[0]] += _run(j)[1]
        return got
    with ProcessPoolExecutor(workers) as pool:
        for n, out in pool.map(_run, jobs):
            got[n] += out
    return got


def speed(app, count=60, samples=1_000_000):
    """Seconds for one answer about 60 signals of 1 M samples, asked cold."""
    from svcore.models import Run, Signal
    rng = np.random.default_rng(3)
    t = np.arange(samples) / 400.0
    run_ = Run(file_path="why big", csv_display_name="why big", time=t)
    for i in range(count):
        y = rng.normal(0, 1, samples)
        if i < 10:
            for at in (300, 900, 1500):
                y += 10 * (t >= at - .1 * i)
        elif i < 20:
            y = np.cumsum(.05 * y)
        run_.signals["S" if i == 0 else f"x{i}"] = Signal(name="S" if i == 0 else f"x{i}", data=y, time=t)
    run_.compute_metadata()
    rid = app.store.add_pushed("why big", run_)[0].id
    began = time.perf_counter()
    ans = app.post("/api/jumphere", {"signal": f"{rid}/S", "a": 899.5, "b": 900.5, "runs": [rid]})
    took = time.perf_counter() - began
    app.clear()
    return took, bool(ans["jump"] and len(ans["before"]) >= 5)


# seeds under this, and from 8,000,000 to NEXT, are for building and tuning: no score is ever read from them. A scored run takes a hundred thousand that no run before it has taken
TUNING = 100_000
# the reviewer read from 7,000,000 on, and the mends after that reading were tuned from 8,000,000 on: the next scored run is the first from here
NEXT = 10_000_000


def unused_seeds(doc):
    """The first seed after all that ACCURACY.md says were scored."""
    with open(doc, encoding="utf-8") as fh:
        used = [int(x) for x in re.findall(r"scored on the seeds from (\d+)", fh.read())]
    return max(NEXT, max(used, default=0) + 100_000)


def _holds(ctx, rights, limit):
    """The limit, as it is written. A quick run has a few answers of each case: there a miss counts only when so many would hardly come (1 in 100) at the
    limit itself - one miss of 15 says nothing of 95 %."""
    n, k = len(rights), int(sum(rights))
    if not ctx.quick:
        return k >= limit * n
    return sum(math.comb(n, i) * limit ** i * (1 - limit) ** (n - i) for i in range(k + 1)) > .01


def row(ctx, Check, only=None):
    import accuracy
    base = TUNING // 2 if ctx.quick else unused_seeds(accuracy.DOC)
    count, names = 25 if ctx.quick else ANSWERS, [n for n in cases() if not only or only in n]
    workers = max(1, min(2, (os.cpu_count() or 2) // 2))
    got = run(names, base + count, start=base, workers=workers)
    again = [n for n in names if any(bad for _i, bad, *_ in got[n])] if not ctx.quick else []
    for n, rest in run(again, base + MANY, start=base + count, workers=workers).items():
        got[n] += rest
    out, found = [Check("the worlds", f"{len(names)} kinds, scored on the seeds from {base} (never seen before)", "-", True)], {}
    for n in names:
        rows = got[n]
        wrong = [(i, bad) for i, bad, *_ in rows if bad]
        right = [w for *_x, w, _h in rows if w is not None]
        how, strictly = {}, sum(h is True for *_x, h in rows)
        for *_x, h in rows:
            if isinstance(h, str):
                how[h] = how.get(h, 0) + 1
        said = ", ".join(f"{k} {100 * v / len(rows):.0f} %" for k, v in sorted(how.items(), key=lambda kv: -kv[1]))
        most = when.MOST.get(n, .01)
        out.append(Check(f"{n}: a false answer", f"{100 * len(wrong) / len(rows):.2f} % ({len(wrong)} of {len(rows)})" + (f"; P was told: {said}" if said else "") + (f"; with no allowance for a soft beginning {100 * strictly / len(rows):.2f} %" if n in more.WORLDS else ""), f"{100 * most:.3g} %",
                         len(wrong) <= most * len(rows), f"answer {wrong[0][0]}: {'; '.join(wrong[0][1][:3])}" if wrong else ""))
        if right:
            out.append(Check(f"{n}: the answer the senior wrote", f"{100 * sum(right) / len(right):.1f} %", "95 %", _holds(ctx, right, .95)))
        for _i, _b, g, *_ in rows:
            for k, v in g.items():
                key = f"{k}, {n}" if n.startswith(SHAPED) and k == "the true predecessor" else k
                found.setdefault(key, {}).setdefault(n, []).append(v)
    limits = {**when.LIMIT, "the time within one sample": .99, "the true predecessor": .95, "more often than chance, 3 jumps": .85, "more often than chance, 7 jumps": .99}
    for k, by in sorted(found.items()):
        limit = limits.get(k)
        all_ = [v for vs in by.values() for v in vs]
        worst = min(by, key=lambda n: np.mean(by[n]))
        if limit is None:
            out.append(Check(f"found: {k}", f"{100 * np.mean(all_):.1f} % of {len(all_)}", "- (told, no limit was set)", True))
        else:
            out.append(Check(f"found: {k}", f"{100 * np.mean(all_):.1f} % of {len(all_)}; the worst case {100 * np.mean(by[worst]):.1f} % of {len(by[worst])} ({worst})",
                             f"{limit:.0%}, each case" + (" (a quick run: too few to judge closely)" if ctx.quick else ""), _holds(ctx, by[worst], limit)))
    if not only:
        # the least of three: a machine shared with others is slower by what they do
        times, rights = zip(*(speed(ctx.app) for _ in range(3)))
        out.append(Check("60 signals of 1 M samples, asked cold, the least of three", f"{min(times):.2f} s ({', '.join(f'{x:.2f}' for x in times)})", "2 s", min(times) < 2 and all(rights)))
    return out
