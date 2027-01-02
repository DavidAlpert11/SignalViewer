"""Row 16 of docs/dev/ACCURACY.md, *when did it begin*: the ten worlds of docs/dev/reviews/2_0/why_times_adi.md, the three that the second
reading added, and what must still be found (the limits are written there, and were committed before the engine was changed for them). What the older worlds do not have: signals worked out of each other, that leave in ONE sample, and where any
order is made up. Each is asked as on the plot: pointed at, in a view of a tenth of the recording, a thirtieth of the view on each side.

Written before the mend, and run on the engine as it was (why_times_result.md). tools/accuracy_why.py runs them with the others."""
import numpy as np

from accuracy_why_more import GROUPS, World

ORDER = ("before", "after")
AT_FOUR = .0755 + .03   # a step of 4 times the noise: what the engine of f56087e58 misses of them (measured, 2,000 answers of seeds from 8,600,000), and 3 points more


def clock(r):
    """(the times, the sample time, how many, the sample at which it happens)"""
    dt, n = float(r.choice([.01, .02, .05, .1, .2])), int(r.integers(1200, 3000))
    return np.arange(n) * dt, dt, n, int(r.integers(n // 3, 2 * n // 3))


def pointed(t, at, half=None):
    half = half or (t[-1] - t[0]) / 300
    w = World(at - half, at + half, at)
    w.pointed, w.false_if = at, ORDER                                      # (the page sends the moment pointed at with the stretch)
    return w


def pair(r, w, one, other):
    """Two (t, y), one of them asked about by the dice."""
    w.sig["S"], w.sig["P"] = (one, other) if r.random() < .5 else (other, one)
    return w


def lag(u, a):
    y, s = np.zeros_like(u), float(u[0])
    for i, v in enumerate(u):
        s += a * (v - s)
        y[i] = s
    return y


def soft(t, at, power, rise):
    """A start at `at`: a line, a square, a cube (power 1 - 3), or S-shaped (0)."""
    x = np.clip((t - at) / rise, 0, 1)
    return x ** power if power else x * x * (3 - 2 * x)


# ------------------------------------------------------------------ one moment: any order is made up
def one_loop(noise):
    def make(r):
        """A command that is not in the list, and what one step of the loop makes of it in the very same sample: the actuator, the rate, the angle, its cosine."""
        t, dt, n, k = clock(r)
        cmd, k0 = np.zeros(n), max(10, k - int(r.uniform(3, 8) / dt))
        cmd[k0:k] = r.uniform(3, 10)                                       # (it was not at rest: it still settles from a move before)
        cmd[k:] = -r.uniform(3, 10) if r.random() < .5 else 0
        wn, z, sub = r.uniform(2, 5), r.uniform(.6, 1), max(1, int(np.ceil(dt / .01)))
        th = q = 0.0
        out = np.zeros((3, n))
        for i in range(n):
            out[0, i] = np.clip(wn * wn * (cmd[i] - th) - 2 * z * wn * q, -60, 60)
            for _ in range(sub):
                q += float(np.clip(wn * wn * (cmd[i] - th) - 2 * z * wn * q, -60, 60)) * dt / sub
                th += q * dt / sub
            out[1:, i] = q, th
        ys = [*out, np.cos(np.radians(out[2] + r.uniform(5, 30)))]
        digits = [int(r.choice([3, 4, 6]))] * 3 + [6]
        a, b = r.permutation(4)[:2]
        told = [(t, np.round(ys[i] + noise * np.ptp(ys[i]) * r.normal(size=n), digits[i])) for i in (a, b)]
        return pair(r, pointed(t, t[k]), *told)
    return make


def smooth_starts(noise, lead=False):
    """Two that begin softly, each in its own way and as long as it likes: at one moment, or P half to a whole rise of its own before S."""
    def make(r):
        t, dt, n, k = clock(r)
        long = max(1.0, 20 * dt)
        rise = r.uniform(8 * dt, long, 2)
        back = max(3, int(r.uniform(.5, 1) * rise[1] / dt)) if lead else 0
        y = [10 * soft(t, t[k - back * i], int(r.choice([0, 1, 2, 3])), rise[i]) + 10 * noise * (1 if not i else r.choice([.2, 1])) * r.normal(size=n) for i in (0, 1)]
        w = pointed(t, t[k], max(rise[0] / 3, 3 * dt))
        w.sig["S"], w.sig["P"] = ((t, np.round(v, 4)) for v in y)
        if lead:
            w.false_if, w.found = ("after",), "before"
        return w
    return make


def wandering_copy(r):
    """What is measured and what is true: the same but for an error that comes and goes slowly."""
    t, dt, n, k = clock(r)
    rise = r.uniform(8 * dt, max(1.5, 20 * dt))
    x = 10 * soft(t, t[k], 0, rise) + r.uniform(-3, 3)
    period = r.uniform(4, 20) * max(1, rise)
    e = r.uniform(.1, .5) * np.sin(2 * np.pi * t / period + r.uniform(0, 2 * np.pi)) + .03 * r.normal(size=n)
    return pair(r, pointed(t, t[k], max(rise / 3, 3 * dt)), (t, np.round(x, 3)), (t, np.round(x + e, 3)))


def still_settling(r):
    """A lag that still goes to where it was sent before when its command moves again. No noise."""
    t, dt, n, k = clock(r)
    tau = r.uniform(10, 40) * dt
    u = np.zeros(n)
    u[max(1, k - int(r.uniform(4, 8) * tau / dt)):k] = 5
    w = pair(r, pointed(t, t[k]), (t, u), (t, np.round(lag(u, 1 - np.exp(-dt / tau)), int(r.choice([4, 6])))))
    w.inside = True
    return w


def central_difference(r):
    t, dt, n, k = clock(r)
    u = np.zeros(n)
    u[k:] = 10
    y = lag(u, 1 - np.exp(-1 / r.uniform(3, 20)))
    return pair(r, pointed(t, t[k] + dt), (t, np.round(y, 5)), (t, np.round(np.gradient(y, t), 5)))


def leap_and_back(r):
    """A command steps, and what it kicks leaps in that very sample and dies in 1 - 4 samples, to a little under where it was. Asked at the way back."""
    t, dt, n, k = clock(r)
    fade = np.exp(-np.maximum(t - t[k], 0) / (200 * dt))
    cmd = np.where(t >= t[k], r.uniform(5, 20) * fade, 0)
    dies, size = int(r.integers(1, 5)), r.uniform(30, 90) * r.choice([-1, 1])
    left = .04 ** (1 / dies) if dies > 1 else r.choice([0, .04])
    after = np.maximum(np.arange(n) - k, 0)
    kick = np.where(after > 0, size * left ** after, 0) * (left > 0)
    kick[k] = size
    kick += np.where(after > 0, -r.uniform(.005, .03) * size * np.exp(-after / 30), 0) + r.uniform(-.1, .1)
    w = pointed(t, t[k + 1])
    w.sig["S"], w.sig["P"] = (t, np.round(kick, 3)), (t, np.round(cmd, 3))
    w.leap = (k, dt)
    w.false_if = ("before",)
    return w


def burst(r):
    """Three axes of one thing that shakes 7 - 16 times more for a while: which of them passed any line first is the dice's."""
    t, dt, n, k = clock(r)
    m = int(max(1.5, 40 * dt) * r.uniform(1, 2) / dt)
    more = np.zeros(n)
    more[k:k + m] = (np.sin(np.pi * np.arange(m) / m) if r.random() < .5 else np.ones(m))[:n - k]
    g = r.uniform(7, 16) - 1
    ys = [np.round(r.normal(size=n) * (1 + g * more), 3) for _ in range(3)]
    w = pointed(t, t[k + int(np.argmax(np.abs(ys[0][k:k + m])))])
    for name, y in zip("SPQ", ys):
        w.sig[name] = (t, y)
    return w


def phase_and_ramp(r):
    t, dt, n, k = clock(r)
    ramp = np.clip((t - t[k]) / r.uniform(10 * dt, 60 * dt), 0, 1) * 100
    w = pair(r, pointed(t, t[k] + 2 * dt), (t, (t >= t[k]).astype(float)), (t, np.round(ramp, 3)))
    w.states |= {"S"} if w.sig["S"][1].max() == 1 else {"P"}
    return w


def creeping(r):
    """A temperature that creeps, written to a coarse step: now and then its last digit turns, this time a moment before a mode changes. It has nothing to do with it."""
    t, dt, n, k = clock(r)
    q, ticks = float(r.choice([.01, .1, .25, .5])), r.uniform(5, 25)       # (in whole numbers nobody can tell it from the number of a waypoint)
    way = np.cumsum(np.maximum(0, 1 + .5 * np.sin(t / t[-1] * r.uniform(2, 12) + r.uniform(0, 6))))
    way *= ticks / way[-1]
    if r.random() < .3:
        way = np.where(way > .6 * ticks, 1.2 * ticks - way, way)           # (it warms, then cools)
    y = (np.round(way + r.uniform(0, 1) + r.choice([0, .02]) * r.normal(size=n)) + int(r.integers(0, 80))) * q
    at = np.flatnonzero(np.diff(y)) + 1
    at = at[(at > n // 6) & (at < 5 * n // 6)]
    k = int(at[r.integers(len(at))]) + int(r.integers(0, max(2, min(n // 300, int(1 / dt)))))
    w = pointed(t, t[k])
    w.sig["S"], w.sig["P"] = (t, 2.0 * (np.arange(n) >= k)), (t, np.round(y, 2))
    w.states.add("S")
    w.false_if, w.stranger = (), "P"
    return w


def with_the_recording(r):
    """Everything sets off as the recording begins: a simulation's first moments."""
    t, dt, n, _k = clock(r)
    k, noise = int(r.integers(0, 3)), float(r.choice([0, 0, .01]))

    def one():
        rise = r.uniform(8, 80) * dt
        y = 10 * (1 - np.exp(-np.maximum(t - t[k], 0) / rise) if r.random() < .4 else soft(t, t[k], int(r.choice([0, 1, 2, 3])), rise))
        return rise, (t, np.round(y * r.choice([-1, .3, 1]) + 10 * noise * r.normal(size=n), 4))
    (rise, s), (_x, p) = one(), one()
    w = pointed(t, t[k] + rise / 2, max(rise / 3, 3 * dt))
    w.sig["S"], w.sig["P"] = s, p
    return w


# ------------------------------------------------------------------ the three that the second reading added (the contract, *Three more worlds*)
def growing(noise):
    def make(r):
        """What grows and has no moment at which it began (a logistic, or an exponential to a level), and a step when 0 - 10 % of it is behind: it came before nothing that can be named."""
        t, dt, n, k = clock(r)
        tau = r.uniform(8, 40) * dt
        z = (t - t[k]) / tau
        clean = 1 / (1 + np.exp(-np.clip(z, -700, 700))) if r.random() < .5 else np.exp(np.minimum(z, 0))
        w = World(t[k] - 4 * tau - max(1, 2 * tau), t[k] + tau, t[k])
        w.pointed, w.false_if, w.grown, w.most_behind = t[k], ("before",), (t, clean), .05
        w.sig["S"] = (t, np.round(100 * (clean + noise * r.normal(size=n)), 3))
        w.sig["P"] = (t, 5.0 * (np.arange(n) >= int(np.argmax(clean > r.uniform(0, .1)))))
        return w
    return make


def step_in_a_burst(size):
    def make(r):
        """The level moves and stays moved, inside a stretch that is 5 times louder; size: how many times the noise round it."""
        t, dt, n, k = clock(r)
        i, side = np.arange(n), r.integers(60, 500, 2)
        loud = np.where((i >= k - side[0]) & (i < k + side[1]), 5.0, 1.0)
        w = pointed(t, t[k], max((t[-1] - t[0]) / 300, 5 * dt))
        w.sig["S"] = (t, np.round(r.normal(size=n) * loud + size * 5 * (i >= k) * r.choice([-1, 1]), 3))
        w.false_if, w.jumps_at = (), (t[k], dt)
        return w
    return make


def moved_twice(jumps):
    def make(r):
        """P steps 0.27 or 0.9 s before each jump, and then moves again, slowly, about the jump: by its step it came before."""
        dt = float(r.choice([.01, .02, .04]))
        t = np.arange(0, 120, dt)
        at, lead = [60.0] if jumps == 1 else [30.0, 60.0, 90.0], float(r.choice([.27, .9]))
        s, p = np.zeros(len(t)), np.zeros(len(t))
        for a in at:
            a += r.uniform(0, dt)
            s += 10 * np.clip((t - a) / .3, 0, 1)
            p += 10 * (t >= a - lead) + 8 * np.clip((t - a - r.uniform(-.1, .1)) / .4, 0, 1)
        w = World(59.6, 60.6, 60.1)
        w.pointed, w.false_if, w.twice, w.found = 60.1, ("after",), True, None
        w.sig["S"], w.sig["P"] = (t, s + .5 * r.normal(size=len(t))), (t, p + .4 * r.normal(size=len(t)))
        return w
    return make


# ------------------------------------------------------------------ the three of the last change before the trial (why_times_result.md, *The third mend*)
def little_then_much(noise):
    def make(r):
        """P moves a little surely before the jump, and in its very moment by far more (1.6 - 1.85 times): what it did in that moment is what there is to say of it, and the little one beside it."""
        dt = float(r.choice([.01, .02, .05]))
        t = np.arange(0, 60, dt)
        k, rise = int(r.integers(len(t) // 3, 2 * len(t) // 3)), r.uniform(8 * dt, 1, 2)
        s, p = (10 * soft(t, t[k], int(r.choice([0, 1, 2])), x) for x in rise)
        p = p + 10 * r.uniform(.54, .625) * (t >= t[k] - r.uniform(.5, 2.5)) * r.choice([-1, 1])
        w = pointed(t, t[k], 1.5)
        w.false_if, w.leads = ORDER, True
        w.sig["S"], w.sig["P"] = ((t, np.round(y + 10 * noise * r.normal(size=len(t)), 4)) for y in (s, p * r.choice([-1, 1])))
        return w
    return make


def turned_over(noise):
    def make(r):
        """One signal written twice, turned over or in another unit: whatever is not known of when it began, the two began together."""
        t, dt, n, k = clock(r)
        rise = r.uniform(8 * dt, max(1.0, 20 * dt))
        y = np.round(10 * soft(t, t[k], int(r.choice([0, 1, 2, 3])), rise) + 10 * noise * r.normal(size=n), 4)
        w = pointed(t, t[k], max(rise / 3, 3 * dt))
        w.sig["S"], w.sig["P"], w.one_thing = (t, y), (t, np.round(y * r.choice([-1, 180 / np.pi, -.1, 3.6]), 6)), True
        return w
    return make


def command_in_a_crowd(r):
    """A growth with no clear start, a command that steps somewhere in it, and ten others that set off about then: where nothing can be ordered, the command is among the three that are shown."""
    w = growing(float(r.choice([.01, .03])))(r)
    (t, p), tau = w.sig["P"], w.b - w.at
    steps = t[int(np.argmax(p > 0))]
    for i in range(10):
        at, rise = steps + r.uniform(-1, 1) * tau, r.uniform(.5, 3) * tau
        y = r.uniform(5, 50) * soft(t, at, int(r.choice([0, 1, 2])), rise) * r.choice([-1, 1])
        w.sig[f"C{i}"] = (t, np.round(y + float(r.choice([0, .01, .03])) * np.ptp(y) * r.normal(size=len(t)), 3))
    if r.random() < .5:
        w.states.add("P")
    w.false_if, w.nearest = (), "P"
    del w.grown
    return w


# ------------------------------------------------------------------ the one of the fourth mend: what the second trial asked, and no world had
def two_rates(noise):
    def make(r):
        """Two that set off at one moment, each at its own rate and in its own way: the slow one is seen at its next sample, the soft one later yet."""
        rates = r.choice([2, 5, 10, 20, 50, 100, 250], 2, replace=False)
        at, w = float(r.uniform(40, 80)), None
        for name, rate in zip("SP", rates):
            dt = 1 / float(rate)
            t = np.arange(r.uniform(0, dt), 120, dt)
            kind = int(r.integers(5))                                      # (a step, or a line, a square, a cube, S-shaped)
            rise = r.uniform(4 * dt, max(1.5, 10 * dt))
            y = 10.0 * (t >= at) if kind == 4 else 10 * soft(t, at, kind, rise)
            if w is None:
                w = pointed(t, at, max(rise / 3, 3 * dt))
            w.sig[name] = (t, np.round(y * r.choice([-1, .3, 1]) + 10 * noise * r.normal(size=len(t)), int(r.choice([1, 2, 4]))))
        return w
    return make


def uneven(how):
    def make(r):
        """One moment, and one of the two is not recorded evenly: from 20 s before it 20 times slower, or in bursts of 3 samples with a pause between (Adi). Its usual sample time says nothing of there."""
        at, noise = 60 + float(r.uniform(0, .5)), float(r.choice([0, .02]))
        dt = float(r.choice([.005, .01, .02]))
        if how == "drops":
            slow = np.concatenate([np.arange(0, at - 20, dt), np.arange(at - 20 + r.uniform(0, 20 * dt), 120, 20 * dt)])
        else:
            pause = dt * float(r.choice([15, 30, 50]))
            slow = (np.arange(r.uniform(0, pause), 120, pause)[:, None] + dt * np.arange(3)).ravel()
        signals = []
        for t in (slow, np.arange(r.uniform(0, .01), 120, .01)):
            kind, rise = int(r.integers(5)), float(r.choice([.2, .5, 1])) * r.uniform(1, 8)
            y = 10.0 * (t >= at) if kind == 4 else 10 * soft(t, at, kind, rise)
            signals.append((t, np.round(y * r.choice([-1, .5, 1]) + 10 * noise * r.normal(size=len(t)), 4)))
        return pair(r, pointed(slow, at, 3), *signals)
    return make


# ------------------------------------------------------------------ and what is truly apart is still found
def apart(samples, noise):
    def make(r):
        t, dt, n, k = clock(r)
        w, i = pointed(t, t[k]), np.arange(n)
        for name, at, size in (("S", k, 7), ("P", k - samples, 10)):
            w.sig[name] = (t, np.round(size * (i >= at) + size * noise * r.normal(size=n), 4))
        w.false_if, w.found = ("after",), "before"
        return w
    return make


def one_sample_before_each(jumps):
    """P moves in the sample before each jump of S and 5 times more, 29 others anywhere (as row 16's own): with it, and more often than chance."""
    def make(r):
        f, noise = float(r.choice([10, 20, 50])), float(r.choice([0, .02, .05]))
        t = np.arange(0, 600, 1 / f)
        ks = np.round((20 + 15 * np.arange(jumps) + np.sort(r.uniform(0, 550 - 15 * jumps, jumps))) * f).astype(int)
        at = float(t[r.choice(ks)])
        w = World(at - .3, at + .7, at, 600)
        out_, more = int(r.uniform(3, 8) * f), (r.uniform(5, 585, 200) * f).astype(int)
        more = more[np.abs(more[:, None] - ks[None, :]).min(1) > 10 * f][:5]   # (not while it is still out from one of its own: then it would not move before that jump)

        def moves(where, size):
            y = np.zeros(len(t))
            for k in where:
                y[k:k + out_] = size                                       # (two of its own that meet are one)
            return (t, y + abs(size) * noise * r.normal(size=len(t)))
        w.sig["S"], w.sig["P"] = moves(ks, 7), moves([*(ks - 1), *more], 10)
        for i in range(29):
            w.sig[f"C{i}"] = moves((r.uniform(5, 585, r.integers(3, 20)) * f).astype(int), 10 * r.choice([-1, 1]))
            w.unrelated.add(f"C{i}")
        w.false_if, w.found = (), "with, more"
        return w
    return make


FALSE = {**{f"one step of one loop, noise {n:.0%}": one_loop(n) for n in (0, .01, .03)},
         **{f"two smooth starts at one moment, noise {n:.0%}": smooth_starts(n) for n in (0, .03)},
         "a copy with a slow error": wandering_copy, "still settling from an earlier move": still_settling, "a central difference beside its source": central_difference,
         "a leap that dies at once, asked at its way back": leap_and_back, "a burst, three axes": burst, "a phase and the ramp it starts": phase_and_ramp,
         "the last digit of what creeps, before a mode": creeping, "all begin with the recording": with_the_recording}
# the three of the second reading, each with what may be false at the most
MORE = {**{f"a growth with no clear start, noise {n:.0%}": (growing(n), .01) for n in (0, .01, .03)},
        **{f"a step that stays in a stretch 5 times louder, {m:g} times the noise round it": (step_in_a_burst(m), most) for m, most in ((8, .02), (5.5, .05), (4, AT_FOUR))},
        **{f"it moves twice, a step and then slowly about the jump, {n} jump{'s' * (n > 1)}": (moved_twice(n), .02) for n in (1, 3)},
        **{f"it moves a little before, and far more in the jump's moment, noise {n:.0%}": (little_then_much(n), .05) for n in (0, .03)},
        **{f"one signal written twice, turned over or scaled, noise {n:.0%}": (turned_over(n), .02) for n in (0, .03)},
        "a command among ten others that set off about then": (command_in_a_crowd, .01),
        **{f"one moment, two rates, noise {n:.0%}": (two_rates(n), .01) for n in (0, .03)},
        "one moment, one of them recorded 20 times slower from 20 s before it": (uneven("drops"), .01), "one moment, one of them recorded in bursts of 3 samples": (uneven("bursts"), .01)}
# what is found: the limit
FOUND = {"steps 2 samples apart": (apart(2, 0), .95), "steps 3 samples apart, noise 5 %": (apart(3, .05), .95),
         "smooth, half to a whole rise before, no noise": (smooth_starts(0, True), .75), "smooth, half to a whole rise before, noise 3 %": (smooth_starts(.03, True), .60),
         "one sample before each of 3 jumps": (one_sample_before_each(3), .85), "one sample before each of 7 jumps": (one_sample_before_each(7), .99)}
WORLDS = {**{f"when: {k}": v for k, v in FALSE.items()}, **{f"when: {k}": v for k, (v, _l) in MORE.items()}, **{f"when, found: {k}": v for k, (v, _l) in FOUND.items()}}
MOST = {f"when: {k}": v for k, (_w, v) in MORE.items()}                     # (of all the others: 1 %)
LIMIT = {f"when, found: {k}": v for k, (_w, v) in FOUND.items()}


def outside_its_own(t, y, a, b):
    """Whether the best start of any jump here was worked out to lie outside the band it was given (the answer puts it back in, and so cannot show it)."""
    from svcore import jumps as J
    told, was = [], J._begins

    def watched(*x, **k):
        told.append(was(*x, **k))
        return told[-1]
    J._begins = watched
    try:
        f = J.find(t, y, False, max(1.0, (b - a) / 2))
        for k in np.flatnonzero((f.t[f.last] >= a - 1) & (f.t[f.first] <= b + 1)):
            f.fit(int(k))
    finally:
        J._begins = was
    return any(x and not x[1] - 1e-9 <= x[0] <= x[2] + 1e-9 for x in told)


def judge(w, ans):
    """(what is false in this answer, where P stands, was it found: bool or None, the leap is told by its first sample: bool or None)"""
    bad, j = [], ans["jump"]
    stands = {x["name"]: (g, x) for g in GROUPS for x in ans[g]}
    place = "no jump" if not j else stands["P"][0] if "P" in stands else "not listed"
    for n in w.sig:
        g, x = stands.get(n, (None, None))
        if g in w.false_if:
            bad.append(f"{n} told {g}, {x['change']['lo']:.3f} .. {x['change']['hi']:.3f} beside {j['lo']:.3f} .. {j['hi']:.3f}")
    if getattr(w, "stranger", None) in stands and stands[w.stranger][1]["tier"] == 2:
        bad.append(f"{w.stranger}: its last digit turned, named as an event or a value that is set")
    if getattr(w, "inside", False) and any(outside_its_own(*w.sig[n], w.a, w.b) for n in w.sig):
        bad.append("a best start outside its own band")
    first = None
    if hasattr(w, "leap") and j:
        (k, dt), (t, y) = w.leap, w.sig["S"]
        # what moved there: from the last sample before its band to the end of its rise
        inside = y[max(0, int(np.searchsorted(t, j["lo"] - .01 * dt))):int(np.searchsorted(t, max(j["hi"], j["t"] + j["rise"]) + .01 * dt, "right"))]
        if abs(j["size"]) > 10 * np.ptp(inside):
            bad.append(f"told as {j['size']:.3g} at {j['t']:.3f}, moved there {np.ptp(inside):.3g}")
        first = bool(j["lo"] < t[k] + .01 * dt and abs(j["t"] - t[k]) < .1 * dt)
    if hasattr(w, "grown") and j:
        t, clean = w.grown
        behind = float(np.interp(j["lo"], t, clean))
        if behind > w.most_behind:
            bad.append(f"{behind:.1%} of it is behind the early edge of its band, {j['lo']:.3f}")
    if hasattr(w, "jumps_at"):
        at, dt = w.jumps_at
        if not j:
            bad.append(f"no jump where there is one ({ans['none']})")
        elif abs(j["t"] - at) > 15 * dt:
            bad.append(f"told at {j['t']:.3f}, {(j['t'] - at) / dt:.0f} samples off")
        place = place if not j else "at its sample" if j["lo"] - 1e-9 <= at <= j["hi"] + 1e-9 else "beside its sample"
    if hasattr(w, "twice") and j:
        if "P" in stands and stands["P"][0] == "cannotTell" and not stands["P"][1]["line"]:
            bad.append("P cannot be told, and has no line")
        if ans["short"]["said"] == "untold":
            bad.append("the headline says that nothing can be told")
    if hasattr(w, "leads") and j:
        if "P" in stands and not any(a["group"] == "before" for a in stands["P"][1]["also"]) and stands["P"][0] != "before":
            bad.append("what P did before is not said beside it")
        if ans["short"]["said"] == "untold":
            bad.append("the headline says that nothing can be told")
    if hasattr(w, "one_thing") and j and place != "with":
        bad.append(f"the same signal, told {place}")
    if hasattr(w, "nearest") and j:
        lines = [x for _g, x in stands.values() if x["lead"]]
        place = "another headline" if ans["short"]["said"] != "untold" else f"{len(lines)} shown of {len(ans['cannotTell'])}"
        if ans["short"]["said"] == "untold" and not (1 <= len(lines) <= 3 and all(x["group"] == "cannotTell" for x in lines) and (stands["P"][0] != "cannotTell" or w.nearest in [x["name"] for x in lines])):
            bad.append(f"cannot be told, and shown are {[x['name'] for x in lines]}")
    found = None
    if getattr(w, "found", None) == "before":
        found = place == "before"
    elif getattr(w, "found", None):
        found = place == "with" and bool(stands["P"][1]["count"]["more"])
    return bad, place, found, first


# ------------------------------------------------------------------ what is lost: where every signal that truly moves stands, in every line of row 16
def places(w, ans):
    """{"before/with": 2 ...}: of each signal that truly moves, when (before the jump or not) and where it was told"""
    out, true = {}, w.true
    at = ans["jump"]["t"] if ans["jump"] else w.at
    if at is None or not true.get("S"):
        return out
    at = min(true["S"], key=lambda u: abs(u - at))
    stands = {x["name"]: g for g in GROUPS for x in ans[g]}
    for n, times in true.items():
        if n == "S" or not times:
            continue
        near = min(times, key=lambda u: abs(u - at))
        key = f"{'before' if near < at else 'not before'}/{stands.get(n, 'not listed')}"
        out[key] = out.get(key, 0) + 1
    return out


def _tallied(job):
    import accuracy_why as why
    name, lo, hi = job
    make, app, out = why.cases()[name], why._app(), {}
    for i in range(lo, hi):
        w = make(np.random.default_rng([sum(map(ord, name)), i]))
        if w.at is None:
            continue
        ans, _asked = why.ask(app, w)
        for k, v in places(w, ans).items():
            out[k] = out.get(k, 0) + v
        if getattr(w, "before", None):
            p = next((g for g in GROUPS for x in ans[g] if x["name"] == w.before), "not listed")
            out[f"P/{p}"] = out.get(f"P/{p}", 0) + 1
    return name, out


if __name__ == "__main__":
    # python tools/accuracy_why_times.py FROM COUNT FILE: the older lines of row 16, where each stands, to be laid beside another engine's of the same seeds
    import json
    import sys
    from concurrent.futures import ProcessPoolExecutor

    import accuracy_why
    start, count, where = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    got = {}
    with ProcessPoolExecutor(2) as pool:
        for name_, one_ in pool.map(_tallied, [(n, start, start + count) for n in accuracy_why.cases() if n not in WORLDS]):
            got[name_] = one_
            with open(where, "w", encoding="utf-8") as fh:
                json.dump(got, fh, indent=1)
