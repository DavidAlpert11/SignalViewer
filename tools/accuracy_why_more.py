"""More worlds of ACCURACY.md row 16: kinds the rules were not built on, written by the senior who read them (2027-01-01) - slow processes, second order, lags, rounded
values, smoothed copies, holes and uneven clocks, states, counters, shared manoeuvres of every length - and the ones asked for after that reading. His judge: what the
answer says of a world is false when it differs from when the signals truly changed. tools/accuracy_why.py runs them."""
import numpy as np
from scipy.signal import butter, filtfilt, lfilter, savgol_filter

RATES = [10, 20, 50, 100, 250]
GROUPS = ("before", "with", "after", "cannotTell")


def clock(r, T, f=None):
    f = f or float(r.choice(RATES if T < 100 else RATES[:3]))
    return np.arange(r.uniform(0, 1 / f), T, 1 / f)


def scatter(r):
    return float(r.choice([0, .3, .5, 1.0]))


class World:
    def __init__(self, a, b, at, T=60):
        self.a, self.b, self.at, self.T = a, b, at, T
        self.sig, self.true, self.files = {}, {}, {}
        self.unrelated, self.made, self.states = set(), set(), set()
        self.nojump = self.small = False                                  # small: under 8 noises, so "no jump" is no false answer

    def step(self, r, name, times, size=10, sd=.3, f=None, rise=0, t=None):
        t = clock(r, self.T, f) if t is None else t
        y = np.zeros(len(t))
        for u, z in zip(times, np.broadcast_to(size, (len(times),))):
            y += z * (np.clip((t - u) / rise, 0, 1) if rise else (t >= u))
        self.sig[name] = (t, y + r.normal(0, sd, len(t)))
        self.true[name] = list(times)

    def quiet(self, r, k):
        for i in range(k):
            t, m = clock(r, self.T), r.integers(3)
            y = r.normal(0, 1, len(t)) if m == 0 else 4 * np.sin(t / r.uniform(.5, 5) + r.uniform(0, 6)) + r.normal(0, .2, len(t)) if m == 1 else np.cumsum(r.normal(0, .03, len(t)))
            self.sig[f"q{i}"], self.true[f"q{i}"] = (t, y), []


def pulses(r, times, hold):
    e, z, last = [], [], -9
    for u in np.sort(times):
        if u > last + .05:
            last = u + hold * r.uniform(.5, 1.5)
            e += [u, last]
            z += [1, -1]
    return np.array(e), np.array(z)


def manoeuvre(length, most, others, even=True):
    """S jumps once in each of 4 - 9 busy stretches, and the others move 1 .. most times in each, anywhere: none of them has to do with it."""
    def make(r):
        m = np.sort(r.uniform(30, 560, r.integers(4, 10)))
        inside = (lambda n: r.uniform(0, length, n)) if even else (lambda n: np.abs(r.normal(0, length / 3, n)))
        jumps = np.sort(m + inside(len(m)))
        e, z = pulses(r, jumps, .9)
        at = float(r.choice(e[z > 0]))
        w = World(at - .3, at + .7, at, 600)
        w.step(r, "S", e, 10 * z, scatter(r))
        for i in range(others):
            ev = np.concatenate([x + inside(r.integers(1, most + 1)) for x in m])
            e, z = pulses(r, ev, .6) if r.random() < .5 else (np.sort(ev), np.ones(len(ev)))
            w.step(r, f"C{i}", e, 10 * z * r.choice([-1, 1]), scatter(r))
            w.unrelated.add(f"C{i}")
        return w
    return make


def slow_one_side(r):
    at = r.uniform(20, 40)
    w, slow, s = World(at - .5, at + 1.2, at), r.random() < .5, scatter(r)
    w.step(r, "S", [at], 10, s, f=float(r.uniform(1, 4)) if slow else 100)
    for i in range(5):
        w.step(r, f"P{i}", [at + r.uniform(-.6, .6)], 10 * r.choice([-1, 1]), s, f=100 if slow else float(r.uniform(1, 4)))
    w.quiet(r, 4)
    return w


def smoothed(rounded=None):
    def make(r):
        at = r.uniform(20, 40)
        w, f, k, fc = World(at - .3, at + 1, at), float(r.choice([50, 100, 250])), r.integers(5), r.uniform(.7, 4)
        w.step(r, "S", [at], 10, scatter(r), f=f)
        t, y = w.sig["S"]
        n = int(f * r.uniform(.3, 1)) | 1
        if k < 2:
            z = filtfilt(*butter(2 - k, fc / (f / 2)), y)
        elif k == 4:
            z = savgol_filter(y, n, 2)
        else:
            h = np.ones(n) if k == 2 else np.hanning(n + 2)[1:-1]
            z = np.convolve(np.pad(y, n // 2, "edge"), h / h.sum(), "valid")
        z = z * r.choice([1, -2, .5]) + r.choice([0, 7])
        if r.random() < .4:
            q = int(r.integers(2, 5))
            t, z = t[::q], z[::q]
        if r.random() < .3 if rounded is None else rounded:
            z = np.round(z, 1)
        w.sig["M"], w.true["M"] = (t, z), [at]
        w.made.add("M")
        w.quiet(r, 4)
        return w
    return make


def two_clocks(r):
    at = r.uniform(20, 40)
    w, s = World(at - .3, at + 1, at), scatter(r)
    w.step(r, "S", [at], 10, s)
    for i in range(4):
        w.step(r, f"P{i}", [at + r.uniform(-.5, .5)], 10, s)
        t, y = w.sig[f"P{i}"]
        w.sig[f"P{i}"], w.files[f"P{i}"] = (t + r.uniform(-.1, .1), y), "B"
    w.quiet(r, 3)
    return w


def counters(r):
    jumps = np.sort(r.uniform(20, 560, int(r.choice([1, 3, 7]))))
    at = float(r.choice(jumps))
    w = World(at - .3, at + .7, at, 600)
    w.step(r, "S", jumps, 10, scatter(r))
    for i, per in enumerate([None, .5, 1, 5, 20]):
        t = clock(r, 600, 50)
        y = np.arange(len(t)) * 1.0 if per is None else np.floor((t + r.uniform(0, per)) / per)
        mod = r.choice([0, 64, 256])
        w.sig[f"N{i}"], w.true[f"N{i}"] = (t, y % mod if mod else y), None
        w.unrelated.add(f"N{i}")
        if r.random() < .5:
            w.states.add(f"N{i}")
    w.quiet(r, 4)
    return w


def mode_with_the_cause(r):
    n = int(r.choice([1, 3, 7]))
    jumps = 20 + np.cumsum(r.uniform(15, 70, n))
    at, lead, s = float(r.choice(jumps)), r.uniform(.02, .6, n), scatter(r)
    w = World(at - .3, at + .7, at, 600)
    w.step(r, "S", jumps, 10, s)
    w.step(r, "P", jumps - lead, 10, s)
    w.step(r, "Mode", jumps - lead, 1, 0, f=float(r.choice([1, 2, 5, 50])))
    w.states.add("Mode")
    w.step(r, "After", jumps + r.uniform(.02, .5, n), 10, s)
    w.quiet(r, 6)
    return w


def back_after_2s(r):
    at, out_ = r.uniform(20, 35), r.random() < .5
    w, s, o = World(at - .3, at + .8, at), scatter(r), at + (2 if out_ else -2)
    w.step(r, "S", sorted([at, o]), [10, -10], s)
    for i in range(4):
        w.step(r, f"P{i}", [at + r.uniform(-.8, .7)], 10, s)
    w.step(r, "O", [o + r.uniform(-.3, .3)], 10, s)
    w.quiet(r, 4)
    return w


def many_together(r):
    n = int(r.choice([3, 7]))
    g = 20 + np.cumsum(r.uniform(15, 70, n))
    at, s = float(r.choice(g)), scatter(r)
    w = World(at - .3, at + .7, at, 600)
    w.step(r, "S", g, 10, s)
    for i in range(19):
        w.step(r, f"G{i}", g + r.uniform(-.3, .3, n), 10 * r.choice([-1, 1]), s)
    for i in range(20):
        w.step(r, f"C{i}", np.sort(r.uniform(5, 595, int(r.integers(2, 40)))), 10, s)
        w.unrelated.add(f"C{i}")
    w.quiet(r, 20)
    return w


def second_order(r):
    at = r.uniform(20, 40)
    w, s = World(at - .3, at + 2, at), scatter(r)
    for n, u in (("S", at), ("P", at - r.uniform(.05, .6)), ("R", at + r.uniform(.05, .6))):
        t, wn, z = clock(r, 60), r.uniform(3, 20), r.uniform(.15, .9)
        x, wd = np.maximum(t - u, 0), wn * np.sqrt(1 - z * z)
        w.sig[n] = (t, 10 * (1 - np.exp(-z * wn * x) * (np.cos(wd * x) + z * wn / wd * np.sin(wd * x))) * (t >= u) + r.normal(0, s, len(t)))
        w.true[n] = [u]
    w.step(r, "Cmd", [at - r.uniform(.05, .6)], 10, 0)
    w.quiet(r, 5)
    return w


def rounded(r):
    at = r.uniform(20, 40)
    w = World(at - .3, at + 1, at)
    for n, u in (("S", at), ("P", at - r.uniform(.05, .8)), ("R", at + r.uniform(.05, .6)), ("X", at + r.uniform(-.7, .7))):
        size = float(r.choice([3, 5, 8]))
        w.step(r, n, [u], size, .4, rise=float(r.choice([0, 0, .3, .8])))
        t, y = w.sig[n]
        w.sig[n] = (t, np.round(y + r.uniform(0, 1)))
        if n == "S":
            w.small = size < 8 * np.sqrt(.4 ** 2 + 1 / 12)
    w.quiet(r, 5)
    return w


def telegraph(r):
    jumps = np.sort(r.uniform(20, 560, int(r.choice([3, 5, 7]))))
    e, z = pulses(r, jumps, 3)
    at = float(r.choice(e[z > 0]))
    w = World(at - .3, at + .7, at, 600)
    w.step(r, "S", e, 10 * z, scatter(r))
    for i in range(30):
        ev, t = np.sort(r.uniform(3, 597, int(r.integers(4, 250)))), clock(r, 600)
        w.sig[f"C{i}"], w.true[f"C{i}"] = (t, np.searchsorted(ev, t, "right") % (2 if r.random() < .6 else 5) * 1.0), list(ev)
        w.unrelated.add(f"C{i}")
        w.states.add(f"C{i}")
    return w


def holes(r):
    at = r.uniform(20, 40)
    w, s = World(at - .3, at + 1, at), scatter(r)
    for n in ("S", "P0", "P1", "P2", "P3"):
        u, f = at if n == "S" else at + r.uniform(-.8, .8), float(r.choice([20, 50, 100]))
        t = clock(r, 60, f)
        t = np.sort(t + r.uniform(-.3, .3, len(t)) / f)
        if r.random() < .7:
            c, h = u + r.uniform(-.4, .4), r.uniform(.3, 1.5) / 2
            t = t[(t < c - h) | (t > c + h)]
        w.step(r, n, [u], 10, s, t=t[r.random(len(t)) > .1])
    w.quiet(r, 4)
    return w


def no_jump(r):
    c = r.uniform(20, 40)
    w, t, k = World(c - .5, c + 1, None), clock(r, 60), r.integers(6)
    w.nojump = True
    w.sig["S"] = (t, [lambda: r.normal(0, 1, len(t)) * np.where(t > c, 4, 1), lambda: 5 * np.sin(2 * np.pi * .02 * t * t / 2 + 1),             # shakes more; a chirp
                      lambda: np.cumsum(r.normal(0, .1, len(t))) + r.normal(0, .05, len(t)), lambda: lfilter([1], [1, -.95], r.normal(0, 1, len(t))),
                      lambda: r.standard_t(4, len(t)), lambda: np.where(t > c, .8 * (t - c), 0) + r.normal(0, .3, len(t))][k]())                # a heavy tail; begins to climb
    w.true["S"], w.kind = [], int(k)
    w.step(r, "P", [c - .2], 10, .3)
    w.quiet(r, 4)
    return w


def on_a_moving_ground(r):
    at = r.uniform(20, 40)
    w, t, k = World(at - .4, at + .8, at), clock(r, 60), r.integers(6)
    ground = [3 * np.sin(2 * np.pi * t / r.uniform(4, 20)), .2 * t, np.cumsum(r.normal(0, .05, len(t))), lfilter([.1], [1, -.9], r.normal(0, 1, len(t))), 0 * t, 0 * t][k]
    y = ground + 10 * (t >= at) + r.normal(0, .1 if k != 5 else 1.0, len(t))
    for u in (at - 9, at - 5, at + 4) if k == 4 else ():
        y += 10 * (t >= u)
    w.sig["S"], w.true["S"] = (t, y), [at]
    w.step(r, "P", [at - r.uniform(.1, .8)], 10, .3)
    w.quiet(r, 4)
    return w


def two_steps(r):
    at, g = r.uniform(20, 40), r.uniform(.15, .7)
    w, s = World(at - .4, at + 1, at), min(scatter(r), .5)
    w.step(r, "S", [at, at + g], [10, r.choice([6, 12, 10])], s, f=float(r.choice([50, 100, 250])))
    for i in range(4):
        w.step(r, f"P{i}", [at + r.uniform(-.5, 1)], 10, s)
    w.quiet(r, 4)
    return w


def chain_of_lags(r):
    at = r.uniform(20, 40)
    w, f, s = World(at - .3, at + 1.5, at), 100.0, scatter(r) / 3
    t = clock(r, 60, f)
    lag = lambda x, tc: lfilter([1 - np.exp(-1 / f / tc)], [1, -np.exp(-1 / f / tc)], x)                 # noqa: E731
    u, d = 10.0 * (t >= at), int(r.integers(5, 40))
    first = lag(u, r.uniform(.05, .4))
    for n, x, tt in (("S", first, at), ("Cmd", np.r_[u[d:], np.full(d, 10.0)], at - d / f), ("R", lag(first, r.uniform(.1, .5)), at + 1e-6)):
        w.sig[n], w.true[n] = (t, x + r.normal(0, s, len(t))), [tt]
    w.quiet(r, 4)
    return w


def nearly_steady(r):
    p, j = r.uniform(8, 40), r.uniform(.12, .35)
    def moments(q):
        x = np.cumsum(q * np.maximum(.3, 1 + r.normal(0, j, int(600 / q) + 3)))
        return x[(x > 5) & (x < 590)]
    jumps = moments(p)
    at = float(r.choice(jumps))
    w = World(at - .3, at + .7, at, 600)
    e, z = pulses(r, jumps, 1.5)                                         # (at least 2 s apart: every one of them is there)
    w.step(r, "S", e, 10 * z, scatter(r))
    for i in range(20):
        e, z = pulses(r, moments(p * r.choice([1, 1, .5, 2])), 1)
        w.step(r, f"C{i}", e, 10 * z, scatter(r))
        w.unrelated.add(f"C{i}")
    return w


def slow_process(r):
    at, h = r.uniform(50, 70), r.uniform(.5, 6)
    w, still = World(at - h, at + h, at, 160), r.random() < .5
    for n, d in (("S", 0), ("P", -r.uniform(.05, 1.5)), ("R", r.uniform(.05, 1.5))):
        u, t, tc = at + d, clock(r, 160), r.uniform(2, 25)
        x = np.maximum(t - u, 0)
        y = 100 * ((1 - np.exp(-x / tc)) if r.random() < .6 else np.clip(x / (2 * tc), 0, 1))
        if r.random() < .3:
            y += 3 * (t >= u)
        sd = r.choice([.05, .3, 1])
        e = r.normal(0, sd, len(t))
        if n == "S":
            w.small = bool(y[min(len(t) - 1, int(np.searchsorted(t, at + h)))] < 8 * sd)      # (under 8 noises by the end of the stretch: nothing to see in it)
        w.sig[n], w.true[n] = (t, y + e * ((t >= u) if still else 1)), [u]
    w.step(r, "Cmd", [at - r.uniform(.02, .5)], 1, 0, f=50)
    w.step(r, "Late", [at + r.uniform(.02, .5)], 1, 0, f=50)
    w.states |= {"Cmd", "Late"}
    w.quiet(r, 3)
    return w


def still_then_a_lag(r):
    """Exactly still, as a simulation's output is; the command steps in the very sample in which its answer begins - and another 1 - 5 samples before, one after."""
    dt = float(r.choice([.1, .05, .02]))
    t = np.arange(0, 60, dt)
    k, n, m = int(r.integers(20 / dt, 50 / dt)), int(r.integers(1, 6)), int(r.integers(1, 6))
    w, tc = World(t[k] - 1, t[k] + 1, float(t[k])), r.uniform(.05, 5)
    answer = lambda k: r.choice([-1, 1]) * 10 * (1 - np.exp(-np.maximum(t - t[k] + dt, 0) / tc))      # noqa: E731
    for name, y, at in (("S", answer(k), k), ("Cmd", 8.0 * (np.arange(len(t)) >= k), k), ("P", 5.0 * (np.arange(len(t)) >= k - n), k - n), ("Q", answer(k - n), k - n), ("R", answer(k + m), k + m)):
        w.sig[name], w.true[name] = (t, np.round(y, int(r.choice([3, 4, 12])))), [float(t[at])]
    w.quiet(r, 4)
    return w


WORLDS = {"a slow process": slow_process, "exactly still, then a lag, its command in the same sample": still_then_a_lag, "one side at 1 - 4 Hz": slow_one_side,
          "a smoothed copy": smoothed(), "a smoothed copy, rounded to one decimal": smoothed(True), "four in another file": two_clocks, "counters": counters,
          "a mode that changes with the cause": mode_with_the_cause, "back after 2 s": back_after_2s, "60 signals, 20 of them together": many_together,
          "second order": second_order, "rounded to whole numbers": rounded, "states": telegraph, "an uneven clock, holes": holes, "no jump, but it changes": no_jump,
          "on a moving ground": on_a_moving_ground, "two steps close together": two_steps, "a chain of lags": chain_of_lags, "nearly steady cycles": nearly_steady,
          **{f"shared manoeuvres of {s} s, to {c} changes, {n} others": manoeuvre(s, c, n) for s, c, n in ((1, 1, 10), (2, 2, 10), (3, 3, 10), (4, 4, 20), (5, 3, 20), (10, 20, 10), (20, 15, 20), (30, 10, 20))},
          "shared manoeuvres, most in the middle, 6 s, to 6 changes, 30 others": manoeuvre(6, 6, 30, False)}


def judge(w, r):
    """What is false in this answer."""
    bad, j = [], r["jump"]
    told = [(g, x) for g in GROUPS for x in r[g]]
    if r["about"]["name"] != "S":
        bad.append("answered for another")
    if w.nojump:
        # (a heavy tail now and then throws one sample ten scatters off: that is a spike, by any eye)
        return [f"a jump where there is none ({j['kind']}, world {w.kind})"] if j and not (w.kind == 4 and j["kind"] == "spike" and abs(j["size"]) > 10) else []
    if not j:
        if r.get("nearest") is not None and w.a <= r["nearest"] <= w.b:
            return ["no jump here, and its nearest is here"]
        return [] if w.small else [f"no jump where there is one ({r['none']})"]
    at = min(w.true["S"], key=lambda u: abs(u - j["t"]))
    dt = float(np.median(np.diff(w.sig["S"][0])))
    # (a soft beginning is hidden by the noise for a while: what counts is a band that misses by more than two samples and more than a tenth of the rise)
    if min(at - j["lo"], j["hi"] - at) < -max(2 * dt, .1 * j["rise"]) - 1e-9:
        bad.append(f"S truly at {min(at - j['lo'], j['hi'] - at):+.3f} outside its band ({j['kind']})")
    for g, x in told:
        n, c = x["name"], x["count"]
        true = w.true.get(n)
        if n in w.made:
            if g != "cannotTell":
                bad.append(f"{n} is made of S: {g}")
            continue
        if (n in w.unrelated or c["n"] < 3) and (c["more"] or c["every"]):
            bad.append(f"{n}: a word of strength, {c['k']} of {c['n']}")
        if true is None:
            continue
        if n in w.files:
            if g != "cannotTell":
                bad.append(f"{n} on another clock: {g}")
            continue
        if not true:
            bad.append(f"{n} never moved: {g}")
            continue
        # (the change that is told of: one inside the band it is told in - up and back at once is two -, else the nearest)
        u = min([v for v in true if x["change"]["lo"] - 1e-9 <= v <= x["change"]["hi"] + 1e-9] or true, key=lambda v: abs(v - x["change"]["t"]))
        if g == "before" and u >= at or g == "after" and u < at - 1e-9 or g == "with" and abs(u - at) > dt + float(np.median(np.diff(w.sig[n][0]))) + .02:
            bad.append(f"{n} came {u - at:+.3f} s: {g}")
    bad += [f"{x['name']} left out as made of S, and is not" for x in r["madeFrom"] if x["name"] not in w.made]
    return bad
