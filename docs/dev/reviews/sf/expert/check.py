"""How often would the app say something untrue? svcore/sweep/conclude.py on tables whose truth is known (SF-8).

    python docs/dev/reviews/sf/expert/check.py            # the full run, about three minutes
    python docs/dev/reviews/sf/expert/check.py 0.2        # a fifth of the tables

A small part of it is a test: backend/tests/test_sweep_conclude.py. Run it whole when a rule or a threshold changes, and
write what it gave in ../expert.md."""
import itertools
import os
import sys
from collections import Counter

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 5, "backend"))
from svcore.sweep.conclude import read, split  # noqa: E402
from svcore.sweep.grid import Grid  # noqa: E402

rng = np.random.default_rng


def line(a, b, n):
    return np.round(np.linspace(a, b, n), 6)


def grid(**k):
    return pd.DataFrame(list(itertools.product(*k.values())), columns=list(k))


# ------------------------------------------------------------------ tables whose truth is known: (inputs, goal)

def clear(noise=0.0, seed=0):
    d = grid(gain=line(10, 90, 9), delay=line(1, 7, 7))
    return d, (2 + ((d.gain - 50) / 15) ** 2 + ((d.delay - 4) / 1.2) ** 2 + noise * rng(seed).normal(size=len(d))).to_numpy()


def edge(noise=0.0, seed=0):
    d = grid(gain=line(10, 90, 9), delay=line(1, 7, 7))
    return d, (60 * np.exp(-d.gain / 70) + ((d.delay - 4) / 1.2) ** 2 + noise * rng(seed).normal(size=len(d))).to_numpy()


def together(noise=0.0, seed=0):
    d = grid(gain=line(1, 9, 9), delay=line(1, 9, 9))
    return d, (3 + (d.gain - d.delay) ** 2 / 2 + .05 * (d.gain - 5) ** 2 + noise * rng(seed).normal(size=len(d))).to_numpy()


def idle(noise=0.0, seed=0):
    d = grid(gain=line(10, 90, 9), delay=line(1, 5, 5), mass=line(100, 400, 4))
    return d, (2 + ((d.gain - 50) / 15) ** 2 + ((d.delay - 3) / .8) ** 2 + .0005 * (d.mass - 100) / 100 + noise * rng(seed).normal(size=len(d))).to_numpy()


def few(noise=0.0, seed=0):
    d = grid(gain=line(10, 90, 9), delay=line(1, 7, 7), mass=line(100, 400, 4)).sample(5, random_state=3).reset_index(drop=True)
    return d, (d.gain + d.delay + d.mass).to_numpy()


def pure_noise(levels, seed, kind="normal", worst_of=1):
    d = grid(**{f"x{i}": line(1, n, n) for i, n in enumerate(levels)})
    r = rng(seed)
    v = r.normal(size=(len(d), worst_of)) if kind == "normal" else r.lognormal(0, 1.5, size=(len(d), worst_of))
    return d, v.max(axis=1)


def sampled(n, k, seed):
    r = rng(seed)
    return pd.DataFrame({f"x{i}": r.uniform(size=n) for i in range(k)}), r.normal(size=n)


NOISE = [("grid 9x7", lambda s: pure_noise((9, 7), s)), ("grid 5x5", lambda s: pure_noise((5, 5), s)), ("one input, 20", lambda s: pure_noise((20,), s)),
         ("grid 3x3x3", lambda s: pure_noise((3, 3, 3), s)), ("grid 5x4x3", lambda s: pure_noise((5, 4, 3), s)), ("two values x5", lambda s: pure_noise((2,) * 5, s)),
         ("grid 4x4x4x4", lambda s: pure_noise((4,) * 4, s)), ("one input, 40", lambda s: pure_noise((40,), s)),
         ("9x7, long tail", lambda s: pure_noise((9, 7), s, "lognormal")), ("9x7, worst of 5", lambda s: pure_noise((9, 7), s, "normal", 5)),
         ("sampled 60x3", lambda s: sampled(60, 3, s))]


def smooth(seed, k, length):
    """A random smooth function on the unit cube: what is said is checked on the function itself, between and beyond the values."""
    r = rng(seed)
    w, ph, a = r.normal(size=(24, k)) / length, r.uniform(0, 2 * np.pi, 24), r.normal(size=24)
    return lambda u: np.cos(np.atleast_2d(u) @ w.T + ph) @ a / np.sqrt(12)


def judged(seed, k, sizes, length, noise, limit=0.0):
    """[(code, true?)] of what is said on one such table. limit: a share of the sets is ruled out by a limit on another
    random function."""
    r, f = rng(seed + 10_000), smooth(seed, k, length)
    n = [int(r.integers(*sizes)) for _ in range(k)]
    d = grid(**{f"x{i}": line(0, 1, m) for i, m in enumerate(n)})
    u = d.to_numpy()
    t = f(u)
    g = t + noise * t.std() * r.normal(size=len(t))
    holds = np.ones(len(d), bool)
    if limit:
        other = smooth(seed + 20_000, k, length)(u)
        holds = other > np.quantile(other, limit)
    best = u[np.argmin(np.where(holds, g, np.inf))]
    out = []
    for s in read(d, g, holds, "goal"):
        code, a = s["code"], s["args"]
        if code.startswith("edge"):
            ends = a.get("ends") or [{"input": a["input"], "side": code[5:]}]
            ok = True
            for e in ends:                            # better somewhere in the next step out
                j = int(e["input"][1])
                step = np.eye(k)[j] * (1 if e["side"] == "high" else -1) / (n[j] - 1)
                ok &= bool(min(f(best + step * q)[0] for q in (.25, .5, 1)) < f(best)[0])
        elif code == "together":
            i, j = int(a["a"][1]), int(a["b"][1])

            def at(v):
                q = np.tile(best, (n[i], 1))
                q[:, i], q[:, j] = line(0, 1, n[i]), v
                return line(0, 1, n[i])[np.argmin(f(q))]
            ok = (at(a["b2"]) - at(a["b1"])) * (a["a2"] - a["a1"]) > 0
        elif code.startswith("idle"):                 # nowhere on the function a change above a tenth of its spread
            names = a.get("inputs") or [a["input"]]
            ok = all(np.ptp(f(np.column_stack([np.full(21, x) if c != int(m[1]) else np.linspace(0, 1, 21) for c, x in enumerate(best)]))) <= .1 * np.ptp(t)
                     for m in names)
        else:
            ok = False                                # every one of these has an effect: "no effect" and "too few" are wrong
        out.append((code.split("_")[0].replace("edges", "edge"), ok))
    return out


def splits(seed, share, levels=(9, 7)):
    """What `split` says when which sets hold is a draw."""
    d, v = pure_noise(levels, seed) if levels else sampled(60, 3, seed)
    return split(Grid(None, d), v < np.quantile(v, share))


def main(part=1.0):
    print("Pure noise: anything but 'not yet' is untrue")
    for name, make in NOISE:
        c = Counter()
        m = max(1, int(400 * part))
        for s in range(m):
            d, g = make(s)
            c.update({x["code"] for x in read(d, g, np.ones(len(d), bool), "goal")} or {"-"})
        print(f"  {name:18s}", {k: f"{100 * v / m:.1f} %" for k, v in c.most_common()})
    print("Known truth, with noise (its deviation)")
    for f in (clear, edge, together, idle):
        for noise in (0, .3, 1, 3):
            c = Counter()
            m = max(1, int(200 * part)) if noise else 1
            for s in range(m):
                d, g = f(noise, s)
                c.update({x["code"] for x in read(d, g, np.ones(len(d), bool), "goal")} or {"-"})
            print(f"  {f.__name__:9s} {noise:<4}", {k: f"{100 * v / m:.0f} %" for k, v in c.most_common()})
    print("Random smooth functions: said, and wrong of them")
    for limit in (0, .3):
        for noise in (0, .2, .6):
            n, bad = Counter(), Counter()
            for (k, sizes), length in itertools.product(((2, (5, 10)), (3, (4, 6))), (.3, .6, 1.2)):
                for s in range(max(1, int(150 * part))):
                    for code, ok in judged(s, k, sizes, length, noise, limit):
                        n[code] += 1
                        bad[code] += not ok
            print(f"  {'a limit out ' + str(limit) if limit else 'no limit':14s} noise {noise:<4}", {k: f"{bad[k]} of {v}" for k, v in sorted(n.items())})
    print("What holds is a draw: a cut said (untrue), and 'no single input'")
    for levels in ((9, 7), (5, 4, 3), None):
        for share in (.15, .5, .85):
            c = Counter((splits(s, share, levels) or {"code": "-"})["code"] for s in range(max(1, int(1000 * part))))
            print(f"  {str(levels or 'sampled'):10s} {share:<4}", dict(c))


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 1.0)
