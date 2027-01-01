"""Row 12 of docs/dev/ACCURACY.md: the recordings the one line is measured on, and what counts as said. Run by tools/accuracy.py;
beside another tree's code (main's, or an older commit's) with

    python tools/accuracy_line.py --backend /path/to/other/backend --count 100

Every recording is made here from its seed: 1 - 1000 Hz and 300 - 30 000 samples, both drawn on a logarithmic scale, unless the
family says otherwise. A size is in the signal's own noise (a walk's is that of its steps)."""
import argparse
import multiprocessing
import os
import sys

import numpy as np

EDGE = 0.06                 # of the recording: nothing is planted nearer to its ends (the app says it does not look there)


def _log(r, a, b):
    return float(np.exp(r.uniform(np.log(a), np.log(b))))


def axis(r, fs=(1.0, 1000.0), n=(300, 30_000)):
    rate, count = _log(r, *fs), int(_log(r, *n))
    return np.arange(count) / rate, rate


def _places(r, n, lengths, apart):
    """Where stretches of these lengths begin: at random, `apart` samples between them, away from the ends."""
    lo, hi = int(np.ceil(EDGE * n)), int((1 - EDGE) * n)
    free = hi - lo - sum(lengths) - apart * (len(lengths) - 1)
    if free < 1:
        raise ValueError("no room")
    cuts = np.sort(r.integers(0, free, len(lengths)))
    out, at = [], lo
    for k, c in enumerate(cuts):
        out.append(at + int(c))
        at += lengths[k] + apart
    return out


# ---------------------------------------------------------------------------------- what a recording is made of

def today(kind, r):
    """The first row 12: 60 s at 50 Hz, three signals of one kind. -> t, signals, sigmas"""
    t = np.arange(3000) / 50.0
    signals, sigma = {}, {}
    for i in range(3):
        level, s = r.uniform(-50, 50), _log(r, 0.05, 5)
        if kind == "noise":
            y = level + s * r.standard_normal(len(t))
        elif kind == "walk":
            y = level + np.cumsum(s * r.standard_normal(len(t)))
        else:
            y = level + s * r.uniform(5, 40) * np.sin(2 * np.pi * r.uniform(0.05, 1.0) * t + r.uniform(0, 6.28)) + s * r.standard_normal(len(t))
        signals[f"s{i + 1}"], sigma[f"s{i + 1}"] = y, s
    return t, signals, sigma


def background(r, n):
    """One of: noise, a walk, a wave (3 cycles at least and 50 samples a cycle, as the first row 12), a drift. -> y, sigma"""
    s, e = _log(r, 0.05, 5), r.standard_normal(n)
    kind = r.integers(4)
    if kind == 0:
        return r.uniform(-50, 50) + s * e, s
    if kind == 1:
        return np.cumsum(s * e), s
    x = np.arange(n) / n
    if kind == 2:
        return s * r.uniform(5, 40) * np.sin(2 * np.pi * _log(r, 3, n / 50) * x + r.uniform(0, 6.28)) + s * e, s
    return s * r.uniform(20, 100) * x + s * e, s


def answer(u, zeta, wn):
    """A second-order system's answer to a step of 1 at u = 0."""
    u = np.maximum(u, 0.0)
    if zeta >= 0.999:
        return 1 - np.exp(-wn * u) * (1 + wn * u)
    k = np.sqrt(1 - zeta * zeta)
    return 1 - np.exp(-zeta * wn * u) * (np.cos(wn * k * u) + zeta / k * np.sin(wn * k * u))


def steps_answered(r, n, channels, times):
    """10 -> 110 and it stays (twice: a second step, the same way or back by 0.3 - 0.8 of the first). Zeta 0.2 - 1, 3 samples to a
    tenth of the recording a period, noise 0.2 - 2 % of the step; the channels begin together, each with its own answer."""
    at = np.sort(r.uniform(0.1, 0.85, times)) * n
    size = [1.0, r.uniform(0.3, 1.0) if r.random() < 0.5 else -r.uniform(0.3, 0.8)][:times]
    out = {}
    for c in range(channels):
        wn, zeta, high = 2 * np.pi / _log(r, 3, n / 10), r.uniform(0.2, 1.0), 100 * r.uniform(0.5, 2)
        out[f"x{c + 1}"] = 10 + high * sum(s * answer(np.arange(n) - a, zeta, wn) for s, a in zip(size, at)) + high * _log(r, 0.002, 0.02) * r.standard_normal(n)
    return out


def level_changes(r, n, count):
    """Noise of 0.3 and `count` sudden changes of 5 - 15, no level taken twice (3 apart at least: one that comes back to a level it
    had IS what the line looks for). -> y, sigma, where"""
    while True:
        jumps = r.uniform(5, 15, count) * r.choice([-1, 1], count)
        levels = np.r_[0, np.cumsum(jumps)]
        if min(abs(a - b) for i, a in enumerate(levels) for b in levels[:i]) >= 3:
            break
    at = _places(r, n, [0] * count, max(3, n // 100))
    y = 0.3 * r.standard_normal(n)
    for a, j in zip(at, jumps):
        y[a:] += j
    return y, 0.3, at


# ---------------------------------------------------------------------------------- quiet

QUIET = ("noise", "walk", "wave", "wander", "one step", "two steps", "a step, 3 channels", "two steps, 3 channels", "start-up with ringing", "a swing that ends or begins",
         "level changes", "warm-up and drift", "press strokes", "pump", "counters", "rounded values")
TOLD = ("student t, 5 degrees",)


def quiet(kind, seed):
    """-> t, signals, the stretch of its swing (s, s) or None"""
    r = np.random.default_rng(seed)
    if kind in ("noise", "walk", "wave"):
        t, signals, _ = today(kind, r)
        return t, signals, None
    t, _fs = axis(r)
    n = len(t)
    e, x = r.standard_normal(n), np.arange(n) / n
    swing = None
    if kind == "wander":                                                  # noise that remembers: 2 - 50 samples
        from scipy.signal import lfilter
        a = float(np.exp(-1 / _log(r, 2, 50)))
        y = lfilter([1], [1, -a], e)
    elif kind in ("one step", "two steps", "a step, 3 channels", "two steps, 3 channels"):
        return t, steps_answered(r, n, 3 if "3" in kind else 1, 2 if "two" in kind else 1), None
    elif kind == "start-up with ringing":
        u = np.maximum(x - r.uniform(0.06, 0.2), 0)
        w = 2 * np.pi * _log(r, 5, min(80, n / 8))
        y = 100 * (1 - np.exp(-r.uniform(0.1, 0.5) * w * u) * np.cos(w * u)) * (u > 0) + r.uniform(0.2, 2) * e
    elif kind == "a swing that ends or begins":
        a, b = [(0.0, r.uniform(0.3, 0.8)), (r.uniform(0.2, 0.7), 1.0), (r.uniform(0.1, 0.4), r.uniform(0.6, 0.9))][r.integers(3)]
        cycles = _log(r, 8, min(300, (b - a) * n / 10))                   # in it; 10 samples a cycle at least
        on = (x >= a) & (x <= b)
        y = np.where(on, np.sin(2 * np.pi * cycles * (x - a) / (b - a)), 0.0) * r.uniform(1, 5) + _log(r, 0.02, 0.2) * e
        swing = (float(t[on][0]), float(t[on][-1]))
    elif kind == "level changes":
        y = level_changes(r, n, int(r.integers(2, 4)))[0]
    elif kind == "warm-up and drift":
        y = (90 - 65 * np.exp(-x / r.uniform(0.03, 0.4)) if r.random() < 0.5 else 20 * x) + r.uniform(0.1, 0.5) * e
    elif kind == "press strokes":
        k = int(r.choice([3, 8, 40]))
        y = 0.2 * e
        for c in (np.arange(k) + r.uniform(0.3, 0.7, k)) / k * 0.88 + 0.06:
            y = y + 20 * np.exp(-0.5 * ((x - c) / 0.004) ** 2)
    elif kind == "pump":
        y = np.maximum(np.sin(2 * np.pi * r.uniform(18, 60) * x), 0) ** 2 * 10 + 0.2 * e
    elif kind == "counters":
        y = np.cumsum(r.poisson(3, n)).astype(float) if r.random() < 0.5 else (np.arange(n) * 7 % (256 * max(1, n // 900))).astype(float)
    elif kind == "rounded values":
        y = np.round(20 + 3 * np.sin(2 * np.pi * x * 1.5) + 0.4 * e) if r.random() < 0.5 else np.round(e * 4) / 4
    else:
        y = r.standard_t(5, n)
    return t, {"x1": y}, swing


# ---------------------------------------------------------------------------------- faults

FAULTS = tuple(["noise", "walk", "wave"] + [f"{a}, {b}" for a in ("one sample", "1 s", "long") for b in ("once", "3 times", "12 times")]
               + [f"{a}, beside level changes" for a in ("one sample", "1 s", "long")] + ["0.1 s after two commands pulse", "0.1 s before two commands pulse", "every column drops out"])


def _length(r, what, n, fs, times):
    """`long`: up to a tenth of the recording. All of them together at most a fifth of it: more is how it works."""
    most = min(0.1, 0.18 / times) * n
    if what == "one sample":
        return 1
    if what == "1 s":
        return int(np.clip(round(fs), 1, max(1, most)))
    return int(_log(r, min(0.02 * n, most / 2), most))


def fault(kind, seed):
    """-> t, signals, the signals it is in, [(first, last sample)]"""
    r = np.random.default_rng(100_000 + seed)
    if kind in ("noise", "walk", "wave"):
        t, signals, sigma = today(kind, r)
        n = len(t)
        sig, size, length = f"s{r.integers(1, 4)}", _log(r, 8, 40), int(np.exp(r.uniform(0, np.log(300.99))))
        a = int(r.integers(n // 20, n - n // 20 - length))
        signals[sig][a:a + length] += r.choice([-1, 1]) * size * sigma[sig]
        return t, signals, [sig], [(a, a + length - 1)]
    if "command" in kind or "column" in kind:
        fs = _log(r, 10, 1000)
        n = int(_log(r, max(300, 10 * fs), 30_000))
        t = np.arange(n) / fs
        x, d = t / t[-1], {}
        for k, name in enumerate(("roll", "pitch")):
            d[name + "_cmd"] = (5 - 2 * k) * np.sin(2 * np.pi * (2 + k) * x)
            d[name] = d[name + "_cmd"] + 0.05 * r.standard_normal(n)
        d["vbat"], d["temp"] = 12 + 0.05 * r.standard_normal(n), 40 + 0.1 * r.standard_normal(n)
        length = [1, max(1, round(fs)), max(1, round(0.05 * n))][r.integers(3)]
        a = int(r.integers(int(0.1 * n), int(0.9 * n) - length))
        if "column" in kind:
            low = float(r.choice([0.0, -999.0]))
            for name in d:
                d[name][a:a + length] = low
            return t, d, ["vbat", "temp"], [(a, a + length - 1)]
        c = a - max(1, round(0.1 * fs)) if "after" in kind else a + max(1, round(0.1 * fs))
        for name in ("roll_cmd", "pitch_cmd"):
            d[name][c:c + max(2, round(0.2 * fs))] += 20
        d["vbat"][a:a + length] -= _log(r, 8, 40) * 0.05
        return t, d, ["vbat"], [(a, a + length - 1)]
    what, _, how = kind.partition(", ")
    times = {"3 times": 3, "12 times": 12}.get(how, 1)
    t, fs = axis(r, n=(1200 if times == 12 else 300, 30_000))              # (12 in fewer: one in every 25 samples is a pulse train)
    n = len(t)
    length = _length(r, what, n, fs, times)
    size = _log(r, 8, 40) * r.choice([-1, 1])
    if "beside" in how:
        y, s, at = level_changes(r, n, int(r.integers(2, 4)))
        away = max(10, int(0.03 * n))                                     # (nearer to a change it is part of it to any eye)
        while True:
            a = int(r.integers(int(EDGE * n) + 1, int((1 - EDGE) * n) - length))
            if all(c + away <= a or a + length + away <= c for c in at):
                break
            if r.random() < 0.01:                                         # (no room between these)
                y, s, at = level_changes(r, n, int(r.integers(2, 4)))
        y[a:a + length] += size * s
        return t, {"x1": y}, ["x1"], [(a, a + length - 1)]
    signals = {}
    for i in range(3):
        signals[f"x{i + 1}"], s = background(r, n)
        if i == 0:
            sigma = s
    lengths = [max(1, int(round(length * r.uniform(0.8, 1.2)))) if length > 1 else 1 for _ in range(times)]
    at = _places(r, n, lengths, max(10, min(length, int(0.02 * n))))
    for a, k in zip(at, lengths):
        signals["x1"][a:a + k] += size * sigma * r.uniform(0.9, 1.1)
    return t, signals, ["x1"], [(a, a + k - 1) for a, k in zip(at, lengths)]


# ---------------------------------------------------------------------------------- what is said

def plain(s):
    return "".join(c for c in s if c not in "\u2066\u2067\u2068\u2069")


class Line:
    """The product: the recording's line as the route gives it, and its list (backend: this tree's, or another's)."""

    def __init__(self, backend):
        sys.path.insert(0, backend)
        from app.departures import kept
        from app.run_line import line
        from app.store import Store
        from svcore.models import Run, Signal
        self.kept, self.line, self.store, self.Run, self.Signal = kept, line, Store(), Run, Signal

    def of(self, t, signals):
        for rid in list(self.store.order):
            self.store.remove(rid)
        run = self.Run(file_path="x", csv_display_name="x", time=t)
        for n, y in signals.items():
            run.signals[n] = self.Signal(name=n, data=y, time=t)
        run.compute_metadata()
        rid = self.store.add_pushed("x", run)[0].id
        return self.line(self.store, rid, "en"), self.kept(self.store, rid, "en")["items"]


CHANGES = ("one step", "two steps", "a step, 3 channels", "two steps, 3 channels", "start-up with ringing", "level changes", "warm-up and drift")        # a level did change there


def quiet_said(app, kind, seed):
    """What the line says of a quiet recording that is not so; "" when nothing. A swing that ends may be said, where it is."""
    t, signals, swing = quiet(kind, seed)
    got, items = app.of(t, signals)
    if swing is not None:
        near = 1 / 12 * (t[-1] - t[0])
        items = [q for q in items if not (q["id"].startswith("check:oscillation") and swing[0] - near <= q["t0"] <= q["t1"] <= swing[1] + near)]
        return plain(items[0]["head"]) if items else ""
    # a change of level that stayed opens the line as a note, no finding: true where the recording has one, false anywhere else
    if not got["n"] and kind in CHANGES and any(got["short"] == x["text"] and x["kind"] == "level" for x in got["notes"]):
        return ""
    return plain(got["head"]) if got["n"] or got["short"] else ""


def fault_said(app, kind, seed):
    """Does the line (its first item, or the three it names after it) say the fault, or any of the times it came: beginning within a
    sixtieth of the recording of it (two samples at least)? -> found, first, the head"""
    t, signals, where, spans = fault(kind, seed)
    got, items = app.of(t, signals)
    tol = max((t[-1] - t[0]) / 60, 2.001 * (t[1] - t[0]))

    def there(q):
        names = {n for x in [q, *q.get("with", [])] for n in x["signals"]}
        return bool(names & set(where)) and q.get("t0") is not None and any(t[a] - tol <= q["t0"] <= t[b] + tol for a, b in spans)
    return any(there(q) for q in items[:4]), bool(items) and there(items[0]), plain(got["head"])


_APP = None


def _begin(backend):
    global _APP
    _APP = Line(backend)


def _one(job):
    way, kind, seed = job
    return (kind, seed, quiet_said(_APP, kind, seed)) if way == "quiet" else (kind, seed, *fault_said(_APP, kind, seed))


def measure(backend, count, base=0, families=None, workers=2):
    """{quiet: {family: [(seed, what was said)]}, faults: {family: [(seed, found, first, head)]}}: `count` recordings of each."""
    jobs = [(way, k, base + 1000 * i + j) for way, ks in (("quiet", QUIET + TOLD), ("fault", FAULTS)) for i, k in enumerate(ks)
            if not families or f"{way}:{k}" in families for j in range(count)]
    out = {"quiet": {}, "faults": {}}
    with multiprocessing.get_context("spawn").Pool(workers, _begin, (backend,)) as pool:
        for job, got in zip(jobs, pool.imap(_one, jobs, chunksize=8)):
            out["quiet" if job[0] == "quiet" else "faults"].setdefault(got[0], []).append(got[1:])
    return out


def table(got):
    rows = [f"quiet | {k} | {sum(bool(q[1]) for q in v)}/{len(v)} | {next((f'seed {q[0]}: {q[1]}' for q in v if q[1]), '')}" for k, v in got["quiet"].items()]
    rows += [f"fault | {k} | {sum(q[1] for q in v)}/{len(v)} (first {sum(q[2] for q in v)}) | {next((f'seed {q[0]}: {q[3]}' for q in v if not q[1]), '')}" for k, v in got["faults"].items()]
    n = [q[1] for v in got["faults"].values() for q in v]
    return "\n".join(rows + ([f"found in all | {100 * sum(n) / len(n):.1f} %"] if n else []))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backend", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend"))
    ap.add_argument("--count", type=int, default=100)
    ap.add_argument("--base", type=int, default=0, help="added to every seed: recordings nothing was tuned on")
    ap.add_argument("--only", action="append", help="a family, as quiet:pump or fault:walk (may be given again)")
    a_ = ap.parse_args()
    print(table(measure(a_.backend, a_.count, a_.base, a_.only)))
