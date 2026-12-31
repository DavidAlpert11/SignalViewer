"""The known answers of docs/dev/ACCURACY.md, run: every row against the limit that was written before the first run.

    python tools/accuracy.py                  # every row (large files: a few GB in a temporary folder, deleted after)
    python tools/accuracy.py --rows 1,5,T2    # these rows
    python tools/accuracy.py --quick          # small files: tries the machinery, proves nothing about the large ones
    python tools/accuracy.py --write          # also add the results under ACCURACY.md's *Results*

The measured value is always the product's own: the routes the app and the report call (through Starlette's test client),
and the page's units.ts for the units. The reference is computed here from the definition - never by calling the product.
Rows are ACCURACY.md's numbers; T1-T4 are its time table (goals: said, they do not set the exit code).
Exit code 1: an accuracy limit was missed, or a row asked for is not built.
"""
import argparse
import datetime
import json
import os
import platform
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from decimal import Decimal

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND = os.path.join(ROOT, "backend")
DOC = os.path.join(ROOT, "docs", "dev", "ACCURACY.md")
LD = np.longdouble


class Check:
    """One measured thing against its limit."""

    def __init__(self, what, measured, limit, ok, example=""):
        self.what, self.measured, self.limit, self.ok, self.example = what, measured, limit, bool(ok), example


def worst(what, errors, limit, unit="", fmt="{:.3g}", examples=None):
    """A check of many errors against one limit: the largest is what is measured; its example is shown when it misses."""
    errors = np.asarray(list(errors), dtype=np.float64)
    bad = ~np.isfinite(errors)
    errors = np.where(bad, np.inf, errors)
    i = int(np.argmax(errors))
    n_bad = int(np.sum(errors > limit))
    said = fmt.format(errors[i]) + unit
    if n_bad:
        said += f" ({n_bad} of {len(errors)} over)"
    example = ""
    if n_bad and examples is not None:
        # the smallest example: the first that misses, and the worst
        first = int(np.flatnonzero(errors > limit)[0])
        example = f"first: {examples[first]} -> {fmt.format(errors[first])}{unit}; worst: {examples[i]}"
    return Check(what, said, fmt.format(limit) + unit, not n_bad, example)


# ------------------------------------------------------------------------------------------------- the product

class Product:
    """The app, in this process, with a home and a cache of its own inside the run's temporary folder."""

    def __init__(self, work):
        home = os.path.join(work, "home")
        os.makedirs(home, exist_ok=True)
        os.environ.update(HOME=home, USERPROFILE=home, XDG_CONFIG_HOME=os.path.join(home, ".config"), SV_OFFLINE="1", SV_NO_NOTICES="1",
                          SV_LOG_DIR=os.path.join(work, "logs"), SV_CACHE_DIR=os.path.join(work, "cache"))
        sys.path.insert(0, BACKEND)
        from fastapi.testclient import TestClient

        from app.main import app
        from app.store import store
        self.store = store
        self.client = TestClient(app, base_url="http://127.0.0.1")

    def get(self, url, **params):
        return self._answer(url, self.client.get(url, params=params))

    def post(self, url, body):
        return self._answer(url, self.client.post(url, json=body))

    @staticmethod
    def _answer(url, r):
        if r.status_code != 200:
            raise RuntimeError(f"{url} answered {r.status_code}: {r.text[:200]}")
        return r.json()

    def push(self, name, t, signals):
        """A recording as *Send from Python* gives one: {name: values} on the time t."""
        from svcore.models import Run, Signal
        run = Run(file_path=name, csv_display_name=name, time=t)
        for n, y in signals.items():
            run.signals[n] = Signal(name=n, data=y, time=t)
        run.compute_metadata()
        return self.store.add_pushed(name, run)[0].id

    def open(self, path):
        got = self.post("/api/files/open", {"paths": [path]})
        if not got.get("opened"):
            raise RuntimeError(f"{path} did not open: {got}")
        return got["opened"][0]["id"]

    def derive(self, op, sources, params=None):
        """A new signal as *Create signals* makes it; (time, values) of it."""
        got = self.post("/api/derived", {"op": op, "sources": sources, "params": params or {}})
        t, y = self.store.signal(f"derived/{got['name']}")
        return np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64)

    def clear(self):
        for name in list(self.store.derived):
            try:
                self.store.remove_derived(name)
            except KeyError:
                pass
        self.store.transforms.clear()
        for rid in list(self.store.order):
            self.store.remove(rid)


class Context:
    def __init__(self, work, quick):
        self.work, self.quick = work, quick
        self._product = self._large = None

    @property
    def app(self):
        if self._product is None:
            self._product = Product(self.work)
        return self._product

    def path(self, name):
        return os.path.join(self.work, name)

    def large(self):
        """The large file of rows 2 and 11, made once and opened through the app."""
        if self._large is None:
            self._large = LargeFile(self)
        return self._large


def need_disk(folder, gb):
    free = shutil.disk_usage(folder).free / 1e9
    if free < gb:
        raise RuntimeError(f"{free:.1f} GB free in {folder}: {gb} GB are needed for the large files. Free space, or set TMPDIR.")


class LargeFile:
    """20,000,000 rows x 6 float64 signals in Parquet: an uneven clock (+-20 % jitter, stretches logged 4 x slower),
    runs of NaN and single NaNs, and one-sample spikes at known places."""
    N, N_QUICK = 20_000_000, 400_000
    NAMES = [f"s{i}" for i in range(6)]

    def __init__(self, ctx):
        import pyarrow as pa
        import pyarrow.parquet as pq
        n = self.n = self.N_QUICK if ctx.quick else self.N
        need_disk(ctx.work, 0.2 if ctx.quick else 3)
        rng = np.random.default_rng(2)
        step = 0.001 * rng.uniform(0.8, 1.2, n)
        for a, b in ((0.2, 0.25), (0.6, 0.68)):
            step[int(a * n):int(b * n)] *= 4.0
        self.t = np.cumsum(step)
        offs = [5.0, -3.0, 100.0, 1.7e9, 0.002, 7.0]
        amps = [1.0, 2.0, 30.0, 50.0, 0.001, 3.0]
        self.y, self.gap_runs, self.spikes = {}, {}, {}
        apart = n // 16                                   # further apart than a bin of the whole view
        for k, name in enumerate(self.NAMES):
            y = offs[k] + amps[k] * (np.sin(self.t * (0.3 + 0.2 * k)) + 0.2 * rng.standard_normal(n))
            # no two in one pixel column (a column shows one largest and one smallest): each signal takes one of the
            # places at the start (block edges) and one at the end
            where = [(1, 1023, 1024, 3 * 1024, 0, 1025)[k], n // 3 + k * 7, n // 2 + apart, n - 1 - k % 2, int(rng.integers(2 * apart, n // 3 - apart))]
            gap_a = [int(n * f) + k * 1000 for f in (0.12, 0.45, 0.8)]
            where.append(gap_a[1] - 1)                    # right before a gap
            where.append(gap_a[2] + max(200, n // 4000))  # and right after one
            for j, i in enumerate(where):
                y[i] = offs[k] + amps[k] * (8.0 if j % 2 == 0 else -8.0)
            for a in gap_a:
                y[a:a + max(200, n // 4000)] = np.nan
            single = rng.integers(0, n, 300)
            y[single[~np.isin(single, where)]] = np.nan
            self.y[name], self.gap_runs[name], self.spikes[name] = y, gap_a, sorted(set(where))
        path = ctx.path("large.parquet")
        pq.write_table(pa.table({"time": self.t, **self.y}), path)
        self.path = path
        self.rid = ctx.app.open(path)
        t, y = ctx.app.store.signal(f"{self.rid}/s0")
        if len(t) != n or y.dtype != np.float64:
            raise RuntimeError(f"the large file was read as {len(t)} samples of {y.dtype}")


# ------------------------------------------------------------------------------------------------- rows 1-3

STATS = ("min", "max", "mean", "rms", "std", "samples")


def reference_stats(y, t=None, gap_steps=None):
    """The definition, in long double. With `t` (an uneven clock) each sample stands for half the time to each of its
    neighbours (docs/validation.md: mean, RMS and std are time statistics there); a step over a planted gap
    (`gap_steps`, their indices) is time with no data and counts as the shorter step beside it."""
    ok = np.isfinite(y)
    v = y[ok].astype(LD)
    if t is None:
        mean, ms = v.mean(), (v * v).mean()
        var = ((v - mean) ** 2).mean()
    else:
        h = np.diff(t[ok].astype(LD))
        if gap_steps is not None:
            for i in gap_steps:
                h[i] = min(h[max(i - 1, 0)], h[min(i + 1, len(h) - 1)])
        w = np.zeros(len(v), dtype=LD)
        w[:-1] += h / 2
        w[1:] += h / 2
        total = w.sum()
        mean, ms = (w * v).sum() / total, (w * v * v).sum() / total
        var = (w * (v - mean) ** 2).sum() / total
    return {"min": v.min(), "max": v.max(), "mean": mean, "rms": np.sqrt(ms), "std": np.sqrt(var), "samples": int(ok.sum())}


def compare_stats(got, ref, label, rel, exact):
    for key in STATS:
        if key in ("min", "max", "samples"):
            exact.append((0.0 if got.get(key) == float(ref[key]) else 1.0, f"{label} {key}: {got.get(key)!r} against {float(ref[key])!r}"))
        else:
            e = abs(LD(got[key]) - ref[key]) / abs(ref[key]) if key in got else np.inf
            rel.append((float(e), f"{label} {key}: {got.get(key)!r} against {float(ref[key])!r}"))


def stats_checks(rel, exact):
    return [worst("mean, RMS, std: relative error", [e for e, _ in rel], 1e-9, examples=[x for _, x in rel]),
            Check("min, max, count exact", f"{sum(1 for e, _ in exact if e)} of {len(exact)} differ", "0 differ", not any(e for e, _ in exact),
                  next((x for e, x in exact if e), ""))]


def row1(ctx):
    n = 20_000 if ctx.quick else 300_000
    rng = np.random.default_rng(1)
    t = np.arange(n) / 1000.0
    signals = {"noise": 3.7 + rng.standard_normal(n), "offset": 1.7e9 + np.sin(t) + 0.01 * rng.standard_normal(n),
               "tiny": 2e-6 + 1e-7 * rng.standard_normal(n), "counter": np.arange(n, dtype=np.float64) * 3 + 10,
               "big": 1e12 + 1e9 * rng.standard_normal(n)}
    path = ctx.path("row1.csv")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("time," + ",".join(signals) + "\n")
        for row in zip(t.tolist(), *(v.tolist() for v in signals.values())):
            fh.write(",".join(map(repr, row)) + "\n")
    rid = ctx.app.open(path)
    ids = [f"{rid}/{s}" for s in signals]
    spans = [(None, None), (float(t[n // 7]), float(t[n // 2])), (float(t[5]) + 0.0004, float(t[n - 9]) - 0.0004), (float(t[100]), float(t[102]))]
    rel, exact = [], []
    for t0, t1 in spans:
        got = ctx.app.post("/api/stats", {"signals": ids, "t0": t0, "t1": t1})["stats"]
        sel = np.ones(n, dtype=bool) if t0 is None else (t >= t0) & (t <= t1)
        for name, y in signals.items():
            label = f"{name} {'whole' if t0 is None else f'{t0:.4f}..{t1:.4f} s'}"
            compare_stats(got[f"{rid}/{name}"], reference_stats(y[sel]), label, rel, exact)
    return stats_checks(rel, exact)


def row2(ctx):
    f = ctx.large()
    ids = [f"{f.rid}/{s}" for s in f.NAMES]
    t = f.t
    spans = [(None, None), (float(t[f.n // 10]), float(t[f.n // 2])), (float(t[int(f.n * 0.61)]), float(t[int(f.n * 0.62)]))]
    rel, exact, plain = [], [], []
    for t0, t1 in spans:
        got = ctx.app.post("/api/stats", {"signals": ids, "t0": t0, "t1": t1})["stats"]
        i0, i1 = (0, f.n) if t0 is None else (int(np.searchsorted(t, t0, "left")), int(np.searchsorted(t, t1, "right")))
        for name in f.NAMES:
            y, tt = f.y[name][i0:i1], t[i0:i1]
            ok = np.flatnonzero(np.isfinite(y))
            # a planted run of NaN, among the finite samples: the step that jumps over more than 100 of the file's
            gaps = np.flatnonzero(np.diff(ok) > 100)
            ref = reference_stats(y, tt, gaps)
            label = f"{name} {'whole' if t0 is None else f'{t0:.1f}..{t1:.1f} s'}"
            answer = got[f"{f.rid}/{name}"]
            compare_stats(answer, ref, label, rel, exact)
            mean = float(np.mean(y[ok]))
            plain.append(abs(answer["mean"] - mean) / abs(mean))
    checks = stats_checks(rel, exact)
    checks.append(Check("(said, not judged) mean against the plain sample mean", f"differs by up to {max(plain):.3g}", "-", True))
    return checks


def row3(ctx):
    rng = np.random.default_rng(3)
    n = 5000
    checks = []
    for label, times, digits in (("seconds with 6 decimals", [f"{i * 0.001 + 0.000123:.6f}" for i in range(n)], 6),
                                 ("epoch seconds with 3 decimals", [f"{1767225600 + i * 0.005:.3f}" for i in range(n)], 3)):
        cols = {"lat": [f"{32.0 + v:.10f}" for v in rng.random(n)], "random17": ["%.17g" % v for v in rng.standard_normal(n) * 1e3],
                "tiny": ["%.6e" % (v * 1e-12) for v in rng.random(n)], "wholes": [str(1234567890123000 + i) for i in range(n)],
                "money": [f"{v:.2f}" for v in rng.random(n) * 1e6]}
        path = ctx.path(f"row3_{digits}.csv")
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("time," + ",".join(cols) + "\n")
            for row in zip(times, *cols.values()):
                fh.write(",".join(row) + "\n")
        rid = ctx.app.open(path)
        ids = [f"{rid}/{c}" for c in cols]
        picks = [0, 1, 2, n - 2, n - 1] + [int(i) for i in rng.integers(0, n, 60)]
        wrong, seen, moved = [], 0, []
        for i in picks:
            # where the app puts the cursor for this sample: the time of its own arrow keys
            at = ctx.app.post("/api/neighbor", {"signal": ids[0], "t": float(times[i]), "steps": 0})
            vals = ctx.app.post("/api/cursor", {"signals": ids, "t": at["t"]})["values"]
            for c, col in cols.items():
                seen += 1
                if vals[f"{rid}/{c}"] != float(col[i]):
                    wrong.append(f"{c} at t={times[i]}: {vals[f'{rid}/{c}']!r}, written {col[i]}")
        half = Decimal(1).scaleb(-digits) / 2
        for a, b in zip(picks[:-1], picks[1:]):
            ta, tb = (ctx.app.post("/api/neighbor", {"signal": ids[0], "t": float(times[k]), "steps": 0})["t"] for k in (a, b))
            off = abs(Decimal(tb - ta) - (Decimal(times[b]) - Decimal(times[a])))
            moved.append((float(off), f"{times[a]} -> {times[b]}: {tb - ta!r}"))
        checks.append(Check(f"values at the cursor, {label}", f"{len(wrong)} of {seen} differ", "0 differ", not wrong, wrong[0] if wrong else ""))
        checks.append(worst(f"time between cursors, {label}", [e for e, _ in moved], float(half), " s", examples=[x for _, x in moved]))
    return checks


# ------------------------------------------------------------------------------------------------- rows 4-7

def row4(ctx):
    t = np.arange(10_000) / 1000.0
    u = (t - 5) / 5
    cases = {}                                            # name: (values, derivative, integral from the first sample)
    for hz in (0.5, 2.0, 10.0):
        w = 2 * np.pi * hz
        cases[f"sine_{hz:g}Hz"] = (3 * np.sin(w * t + 0.4), 3 * w * np.cos(w * t + 0.4), -3 / w * (np.cos(w * t + 0.4) - np.cos(0.4)))
    for name, c in (("cubic", [2.0, -1.0, 0.5, 3.0]), ("quintic", [1.0, -2.0, 0.0, 1.0, 4.0, -1.0])):
        p = np.polynomial.Polynomial(c)
        P = p.integ()
        cases[name] = (p(u), p.deriv()(u) / 5, 5 * (P(u) - P(u[0])))
    rid = ctx.app.push("row4", t, {k: v[0] for k, v in cases.items()})
    checks = []
    for op, which in (("derivative", 1), ("integral", 2)):
        errs, names = [], []
        for name, ref in cases.items():
            tt, got = ctx.app.derive(op, [f"{rid}/{name}"])
            if len(tt) != len(t) or not np.allclose(tt, t, rtol=0, atol=1e-12):
                raise RuntimeError(f"the {op} of {name} is on other times")
            errs.append(float(np.max(np.abs(got - ref[which])[1:-1]) / np.ptp(ref[which])) * 100)
            names.append(name)
        checks.append(worst(f"{op}, % of the range", errs, 0.1, " %", examples=names))
    return checks


def _spectrum(ctx, t, signals, window="hanning"):
    rid = ctx.app.push(f"spectrum{len(ctx.app.store.order)}", t, signals)
    got = ctx.app.post("/api/fft", {"signals": [f"{rid}/{s}" for s in signals], "window": window, "points": 20000})["series"]
    import base64
    return [(np.frombuffer(base64.b64decode(g["x"]), dtype=np.float64), np.frombuffer(base64.b64decode(g["y"]), dtype=np.float32), g["peak"]) for g in got]


def row5(ctx):
    fs, n = 1000.0, 8192
    t = np.arange(n) / fs
    bin_ = fs / n
    rng = np.random.default_rng(5)
    checks, freq, on, off, ex_f, ex_on, ex_off = [], [], [], [], [], [], []
    for off_bin in (0.0, 0.1, 0.25, 0.5):
        tones = [(100 + off_bin, 1.0), (400 + off_bin, 0.3), (1200 + off_bin, 2.0)]
        y = sum(a * np.sin(2 * np.pi * k * bin_ * t + rng.uniform(0, 6.28)) for k, a in tones) + 0.02 * rng.standard_normal(n)
        (f, m, _), = _spectrum(ctx, t, {"y": y})
        for k, a in tones:
            f0 = k * bin_
            near = np.flatnonzero(np.abs(f - f0) <= 3 * bin_)
            i = near[int(np.argmax(m[near]))]
            said = f"tone {a:g} at {f0:.4f} Hz (bin {k:g}), 1000 Hz x 8192: shown {m[i]:.4f} at {f[i]:.4f} Hz"
            freq.append(abs(f[i] - f0) / bin_)
            ex_f.append(said)
            (on if off_bin == 0 else off).append(abs(float(m[i]) - a) / a * 100)
            (ex_on if off_bin == 0 else ex_off).append(said)
    # the frequency the spectrum calls the peak (the largest tone)
    (_, _, peak), = _spectrum(ctx, t, {"y": 2 * np.sin(2 * np.pi * 300.3 * bin_ * t) + 0.02 * rng.standard_normal(n)})
    freq.append(abs(peak - 300.3 * bin_) / bin_)
    ex_f.append(f"the peak of a tone at bin 300.3: {peak}")
    # the smallest case off a bin: one tone, no noise, half way between two bins
    (f, m, _), = _spectrum(ctx, t, {"y": np.sin(2 * np.pi * 100.5 * bin_ * t)})
    off.append(abs(float(m.max()) - 1) * 100)
    ex_off.append(f"one tone of amplitude 1 at bin 100.5, no noise: shown {m.max():.4f}")
    checks.append(worst("frequency, in bins", freq, 0.5 + 1e-6, " bin", examples=ex_f))
    checks.append(worst("amplitude on a bin", on, 1.0, " %", examples=ex_on))
    checks.append(worst("amplitude off a bin (Hann, as shown)", off, 2.0, " %", examples=ex_off))
    return checks


def _fit(t, y, hz):
    """Least squares a sin + b cos on the middle half: (gain, phase in degrees) against sin."""
    k = slice(len(t) // 4, -len(t) // 4)
    A = np.c_[np.sin(2 * np.pi * hz * t[k]), np.cos(2 * np.pi * hz * t[k]), np.ones(len(t[k]))]
    a, b, _ = np.linalg.lstsq(A, y[k], rcond=None)[0]
    return float(np.hypot(a, b)), float(np.degrees(np.arctan2(b, a)))


def row6(ctx):
    half_power = 20 * np.log10(np.sqrt(0.5))              # the design: -3.0103 dB at the cut-off of the result, no phase
    gains, phases, names = [], [], []
    for fs, fc in ((1000, 1), (1000, 10), (1000, 100), (200, 10), (100, 40), (1000, 450)):
        t = np.arange(int(max(40.0, 200.0 / fc) * fs)) / fs
        x = np.sin(2 * np.pi * fc * t)
        rid = ctx.app.push(f"row6_{fs}_{fc}", t, {"x": x})
        cases = [("lowpass", {"cutoff": fc}), ("highpass", {"cutoff": fc})]
        # a band-pass has two cut-offs: each asked at its own, the other far away
        if fc * 20 < 0.45 * fs:
            cases.append(("bandpass", {"f1": fc, "f2": fc * 20}))
        if fc / 20 >= 0.5:
            cases.append(("bandpass", {"f1": fc / 20, "f2": fc}))
        for op, params in cases:
            if op == "bandpass":                          # its card is a formula
                _, y = ctx.app.derive("expr", [f"{rid}/x"], {"expr": f"bandpass(v0, {params['f1']}, {params['f2']})"})
            else:
                _, y = ctx.app.derive(op, [f"{rid}/x"], params)
            g, p = _fit(t, y, fc)
            gains.append(abs(20 * np.log10(g) - half_power))
            phases.append(abs(p))
            names.append(f"{op} {params} at {fc} Hz, fs {fs} Hz: {20 * np.log10(g):.4f} dB, {p:.3f} deg")
    return [worst("gain at the cut-off", gains, 0.1, " dB", examples=names), worst("phase at the cut-off", phases, 1.0, " deg", examples=names)]


def second_order(z, wn, tau):
    """The unit step response of wn^2 / (s^2 + 2 z wn s + wn^2), tau seconds after the step."""
    wd = wn * np.sqrt(1 - z * z)
    tau = np.maximum(tau, 0.0)
    return 1 - np.exp(-z * wn * tau) * (np.cos(wd * tau) + z / np.sqrt(1 - z * z) * np.sin(wd * tau))


def step_reference(z, wn, y0, step, end):
    """The numbers of the formula, on a grid fine enough to be the continuous answer."""
    tau = np.arange(0, end, 2e-6)
    y = second_order(z, wn, tau)
    over = np.exp(-z * np.pi / np.sqrt(1 - z * z))
    rise = tau[int(np.argmax(y >= 0.9))] - tau[int(np.argmax(y >= 0.1))]
    settle = tau[int(np.flatnonzero(np.abs(y - 1) > 0.02)[-1])]
    return {"overshootPct": 100 * over, "peak": y0 + step * (1 + over), "peakTime": np.pi / (wn * np.sqrt(1 - z * z)),
            "riseTime": rise, "settlingTime": settle, "final": y0 + step}


def row7(ctx):
    out = {}
    for label in ("with a command in the file", "the response alone"):
        rel, names = {}, {}
        for z in (0.1, 0.3, 0.5, 0.7):
            for wn in (2.0, 10.0):
                for fs in (100.0, 1000.0):
                    if ctx.quick and (fs, wn) != (100.0, 10.0):
                        continue
                    step_at, y0, step = 1.0, 2.0, 5.0
                    end = 12.0 / (z * wn)
                    t = np.arange(int((step_at + end) * fs) + 1) / fs
                    y = y0 + step * second_order(z, wn, t - step_at)
                    signals = {"y": y}
                    if label.startswith("with"):
                        signals["u"] = y0 + step * (t >= step_at)
                    rid = ctx.app.push(f"row7_{len(ctx.app.store.order)}", t, signals)
                    got = ctx.app.post("/api/stepinfo", {"signal": f"{rid}/y"})
                    for key, ref in step_reference(z, wn, y0, step, end).items():
                        one = 1 / fs if key.endswith("Time") else 0.0
                        lim = max(0.01 * abs(ref), one)
                        v = got.get(key)
                        rel.setdefault(key, []).append(np.inf if v is None else abs(v - ref) / lim)
                        names.setdefault(key, []).append(f"z={z} wn={wn:g} fs={fs:g}: {v} against {ref:.5g} (allowed {lim:.3g}; step at {got.get('stepAt'):.3f} s)")
        out[label] = [worst(f"{key}, {label} (1 = the limit)", errs, 1.0, "", examples=names[key]) for key, errs in rel.items()]
    return [c for checks in out.values() for c in checks]


# ------------------------------------------------------------------------------------------------- rows 8-10

def broadband(rng, fs, k=60):
    """A signal that can be read at any moment: sines of random frequencies up to fs / 20."""
    hz = rng.uniform(0.02, fs / 20, k)
    ph = rng.uniform(0, 2 * np.pi, k)
    return lambda t: sum(np.sin(2 * np.pi * f * t + p) for f, p in zip(hz, ph)) / np.sqrt(k / 2)


def row8(ctx):
    n = 6000
    rng = np.random.default_rng(8)
    errs = {"compare's auto shift": [], "align in time (signal match)": []}
    names = []
    delays = (0.25, 0.5, 1.0, 2.5, 5.0, 10.75, 20.0, 40.0)
    for fs in (100.0, 1000.0):
        for d in delays if not ctx.quick else (0.25, 40.0):
            f = broadband(rng, fs)
            t = np.arange(n) / fs
            a = ctx.app.push(f"A{fs:g}_{d}", t, {"y": f(t) + 0.05 * rng.standard_normal(n)})
            b = ctx.app.push(f"B{fs:g}_{d}", t, {"y": f(t - d / fs) + 0.05 * rng.standard_normal(n)})
            shift = ctx.app.post("/api/compare/shift", {"base": f"{a}/y", "other": f"{b}/y"})["shift"]
            errs["compare's auto shift"].append(abs(shift + d / fs) * fs)
            cands = ctx.app.post("/api/sync/suggest", {"ref": a, "other": b, "refSignal": "y", "otherSignal": "y"})["candidates"]
            got = next((c["delta"] for c in cands if c.get("method") == "signal"), np.nan)
            errs["align in time (signal match)"].append(abs(got + d / fs) * fs)
            names.append(f"{d} samples late at {fs:g} Hz: shift {shift * fs:.3f} / match {got * fs:.3f} samples")
            ctx.app.clear()
    return [worst(f"{k}: error in samples", v, 0.5, " samples", examples=names) for k, v in errs.items()]


def row9(ctx):
    rng = np.random.default_rng(9)
    base = lambda t: 4 * np.sin(2 * np.pi * 0.11 * t) + 2 * np.sin(2 * np.pi * 0.47 * t + 1) + np.sin(2 * np.pi * 0.9 * t + 2)      # noqa: E731
    diff = lambda t: 0.6 * np.sin(2 * np.pi * 0.29 * t + 0.5) + 0.2 * np.sin(2 * np.pi * 0.8 * t)                                 # noqa: E731
    errs, names = {}, []
    for fa, fb, shift in ((100.0, 73.0, 0.0037), (73.0, 100.0, 0.011), (50.0, 211.0, 0.0), (1000.0, 64.0, 0.25)):
        ta = np.arange(0, 60, 1 / fa)
        tb = shift + np.arange(0, 60, 1 / fb) + rng.uniform(-0.1 / fb, 0.1 / fb, len(np.arange(0, 60, 1 / fb)))
        a = ctx.app.push(f"A{fa:g}_{fb:g}", ta, {"y": base(ta)})
        b = ctx.app.push(f"B{fa:g}_{fb:g}", tb, {"y": base(tb) + diff(tb)})
        lo, hi = max(ta[0], tb[0]), min(ta[-1], tb[-1])
        on = ta[(ta >= lo) & (ta <= hi)]
        dense = np.arange(lo, hi, 1e-4)
        rms, top = float(np.sqrt(np.mean(diff(on) ** 2))), float(np.max(np.abs(diff(dense))))
        rng_ = float(np.ptp(base(dense)))
        row = ctx.app.post("/api/compare", {"signals": [f"{a}/y", f"{b}/y"], "baseline": f"{a}/y"})["rows"][0]
        err = ctx.app.post("/api/error-segments", {"a": f"{b}/y", "b": f"{a}/y"})["total"]
        on_b = tb[(tb >= lo) & (tb <= hi)]
        for key, got, ref in (("Compare: RMS", row["rmsDiff"], rms), ("Compare: max", row["maxAbsDiff"], top),
                              ("error plot: RMS", err["rms"], float(np.sqrt(np.mean(diff(on_b) ** 2)))), ("error plot: max", err["maxAbs"], top)):
            errs.setdefault(key, []).append(abs(got - ref) / rng_ * 100)
        names.append(f"{fa:g} Hz against {fb:g} Hz: rms {row['rmsDiff']:.5f} ({rms:.5f}), max {row['maxAbsDiff']:.5f} ({top:.5f})")
        ctx.app.clear()
    return [worst(f"{k}, % of the range", v, 0.5, " %", examples=names) for k, v in errs.items()]


def row10(ctx):
    rng = np.random.default_rng(10)
    checks = []
    for label, jitter, text in (("one signal, even clock", 0.0, "{x} > 0.5"), ("uneven clock", 0.3, "{x} > 0.5"),
                                ("with a mode that changes by itself", 0.0, "{x} > 0.5 and {mode} == 5")):
        n = 200_000
        dt = 0.001
        t = np.arange(n) * dt + (rng.uniform(-jitter, jitter, n) * dt if jitter else 0.0)
        on = np.zeros(n, dtype=bool)
        mode = np.zeros(n)
        mode[n // 4:3 * n // 4] = 5
        lengths = [1, 1, 2, 3, 10, 100, 1000, 5000] + [int(v) for v in np.exp(rng.uniform(0, np.log(2000), 60))]
        at = 0
        planted = []
        for k, length in enumerate(lengths):
            at = 0 if k == 0 else at + int(rng.integers(2, 2400))
            if at + length >= n - 500:
                break
            planted.append((at, at + length))
            at += length
        planted.append((n - 300, n))                      # still holding at the end of the file
        for a, b in planted:
            on[a:b] = True
        x = np.where(on, 1.0, 0.0) + 0.1 * rng.standard_normal(n) * (not jitter)
        if "mode" in text:
            truth_mask = on & (mode == 5)
            d = np.diff(np.r_[False, truth_mask, False].astype(int))
            planted = list(zip(np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist()))
        rid = ctx.app.push(f"row10_{label}", t, {"x": x, "mode": mode})
        got = ctx.app.post("/api/conditions/eval", {"text": text, "runs": [rid]})["results"][rid]
        iv = got.get("intervals") or []
        checks.append(Check(f"count, {label}", f"{len(iv)} of {len(planted)}", "exact", len(iv) == len(planted)))
        if len(iv) == len(planted):
            # edges in samples: the first sample that holds, and the first after it that does not
            errs, names = [], []
            for (a, b), (s, e) in zip(planted, [(q[0], q[1]) for q in iv]):
                errs.append(max(abs(s - t[a]), abs(e - t[min(b, n - 1)])) / dt)
                names.append(f"samples {a}..{b}: {t[a]:.4f}..{t[min(b, n - 1)]:.4f} s, said {s:.4f}..{e:.4f}")
            checks.append(worst(f"edges and lengths, {label}", errs, 1.0 + 2 * jitter + 1e-6, " samples", examples=names))
    return checks


# ------------------------------------------------------------------------------------------------- row 11

def row11(ctx):
    """The server's decimation decides what the time plot, the file list's small picture, X-Y and 3D draw."""
    import base64
    f = ctx.large()
    n, t = f.n, f.t
    rng = np.random.default_rng(11)
    widths = [n]
    while widths[-1] > 16:
        widths.append(widths[-1] // 2)
    seen, lost = 0, []
    for name in f.NAMES:
        y = f.y[name]
        for i in f.spikes[name]:
            for w in widths:
                for where in ("middle", "left edge", "right edge", "anywhere"):
                    frac = {"middle": 0.5, "left edge": 0.0, "right edge": 1.0, "anywhere": rng.random()}[where]
                    i0 = int(np.clip(i - frac * (w - 1), 0, n - w))
                    body = {"signals": [f"{f.rid}/{name}"], "points": 1600 if where != "anywhere" else 200}
                    if w < n:
                        body.update(x0=float(t[i0]), x1=float(t[i0 + w - 1]))
                    s = ctx.app.post("/api/data", body)["series"][0]
                    xd = np.frombuffer(base64.b64decode(s["x"]), dtype=np.float64)
                    yd = np.frombuffer(base64.b64decode(s["y"]), dtype=np.float32)
                    k = np.searchsorted(xd, t[i])
                    ok = bool(np.any((xd[k:k + 3] == t[i]) & (yd[k:k + 3] == np.float32(y[i]))))
                    seen += 1
                    if not ok:
                        lost.append(f"{name} sample {i} ({y[i]:g}) in a window of {w} samples, {where}, {body['points']} points")
                    if w == n:
                        break
    checks = [Check("time plot, every zoom and place", f"{seen - len(lost)} of {seen} drawn", "100 %", not lost, lost[0] if lost else "")]
    others = {"X-Y": [], "3D": [], "the file list's small picture": []}
    for k, name in enumerate(f.NAMES):
        sid, other, third = (f"{f.rid}/{f.NAMES[(k + i) % 6]}" for i in range(3))
        finite = f.y[name][np.isfinite(f.y[name])]
        top, bottom = float(finite.max()), float(finite.min())
        xy = ctx.app.post("/api/xy", {"x": other, "ys": [sid], "relative": True})["series"][0]
        xyz = ctx.app.post("/api/xyz", {"tracks": [{"x": sid, "y": other, "z": third}]})["tracks"][0]
        spark = ctx.app.post("/api/sparks", {"signals": [sid]})["sparks"][sid]
        # what each answer can carry: float32 (around a reference for X-Y), six digits for the small picture
        big = max(abs(top), abs(bottom))
        for view, drawn, eps in (("X-Y", _floats(xy, "y"), float(np.spacing(np.float32(top - bottom)))),
                                 ("3D", _floats(xyz, "x"), float(np.spacing(np.float32(big)))),
                                 ("the file list's small picture", np.array([v for v in spark["lo"] + spark["hi"] if v is not None]), 5e-6 * big)):
            if not (abs(np.nanmax(drawn) - top) <= eps and abs(np.nanmin(drawn) - bottom) <= eps):
                others[view].append(f"{name}: the extremes are {bottom:g} and {top:g}, drawn {np.nanmin(drawn):g} to {np.nanmax(drawn):g}")
    for view, bad in others.items():
        checks.append(Check(f"{view}: the largest and smallest sample", f"{6 - len(bad)} of 6 signals", "100 %", not bad, bad[0] if bad else ""))
    checks.append(Check("(not here) map track, error trace, envelope: backend/tests/test_needle.py; pixels: tests/e2e/test_needle.py "
                        "(the Sweeps parallel plot); the canvas of a time plot is checked by neither", "-", "-", True))
    return checks


def _floats(answer, key):
    """A drawn column of an X-Y or 3D answer: base64 float32, relative to "yRef" where one is given."""
    import base64
    return np.frombuffer(base64.b64decode(answer[key]), dtype=np.float32).astype(np.float64) + float(answer.get(key + "Ref") or 0.0)


# ------------------------------------------------------------------------------------------------- row 12

KINDS = ("noise", "walk", "wave")
FS12, N12 = 50.0, 3000


def recording(kind, seed):
    """Three signals of one kind, 60 s at 50 Hz, and the noise (sigma) of each: a walk's is that of its steps."""
    rng = np.random.default_rng(seed)
    t = np.arange(N12) / FS12
    signals, sigma = {}, {}
    for i in range(3):
        level, s = rng.uniform(-50, 50), float(np.exp(rng.uniform(np.log(0.05), np.log(5))))
        if kind == "noise":
            y = level + s * rng.standard_normal(N12)
        elif kind == "walk":
            y = level + np.cumsum(s * rng.standard_normal(N12))
        else:
            amp = s * rng.uniform(5, 40)
            y = level + amp * np.sin(2 * np.pi * rng.uniform(0.05, 1.0) * t + rng.uniform(0, 6.28)) + s * rng.standard_normal(N12)
        signals[f"s{i + 1}"], sigma[f"s{i + 1}"] = y, s
    return t, signals, sigma, rng


def row12(ctx):
    count = 12 if ctx.quick else 100                       # of each kind: 300 quiet, 300 with a fault
    false, where = {k: 0 for k in KINDS}, {}
    said_false, missed, first, anywhere = [], [], 0, 0
    found = {k: 0 for k in KINDS}
    by_len = {"1 sample": [0, 0], "2-10": [0, 0], "11-50": [0, 0], "51-300": [0, 0]}
    ctx.app                                                # (the product's path first)
    from app.departures import kept
    for k, kind in enumerate(KINDS):
        for j in range(count):
            t, signals, _, _ = recording(kind, 1000 * k + j)
            rid = ctx.app.push(f"quiet_{kind}_{j}", t, signals)
            line = ctx.app.get(f"/api/runs/{rid}/line")
            if line["n"] or line["short"]:
                false[kind] += 1
                said_false.append(f"{kind} seed {1000 * k + j}: \"{line['head']}\"")
            ctx.app.clear()

            seed = 100_000 + 1000 * k + j
            t, signals, sigma, rng = recording(kind, seed)
            sig = f"s{rng.integers(1, 4)}"
            size = float(np.exp(rng.uniform(np.log(8), np.log(40))))
            length = int(np.exp(rng.uniform(0, np.log(300.99))))
            a = int(rng.integers(N12 // 20, N12 - N12 // 20 - length))
            sign = 1 if rng.random() < 0.5 else -1
            signals[sig] = signals[sig].copy()
            signals[sig][a:a + length] += sign * size * sigma[sig]
            rid = ctx.app.push(f"fault_{kind}_{j}", t, signals)
            line = ctx.app.get(f"/api/runs/{rid}/line")
            items = kept(ctx.app.store, rid, "en")["items"]

            def there(q):
                names = [n for x in [q, *q.get("with", [])] for n in x["signals"]]
                lo = q.get("t0")
                # it begins where the fault is (within a second): what is said of the whole recording is no finding of it
                return sig in names and lo is not None and t[a] - 1.0 <= lo <= t[a + length - 1] + 1.0
            # what the line says: its first item, and the three it names after it
            hit = any(there(q) for q in items[:4])
            first += bool(items) and there(items[0])
            anywhere += any(there(q) for q in items)
            bucket = "1 sample" if length == 1 else "2-10" if length <= 10 else "11-50" if length <= 50 else "51-300"
            by_len[bucket][1] += 1
            by_len[bucket][0] += hit
            found[kind] += hit
            if not hit:
                missed.append((length, size, f"{kind} seed {seed}: {sig} {sign * size:+.1f} sigma for {length} samples at t={t[a]:.2f} s; line: \"{line['head']}\""))
            ctx.app.clear()
    total = 3 * count
    hits, wrong = sum(found.values()), sum(false.values())
    missed.sort(key=lambda m: (m[0], -m[1]))              # the shortest and largest first: the smallest example that shows it
    detail = ", ".join(f"{k} {found[k]}/{count}" for k in KINDS) + "; by length " + ", ".join(f"{b}: {h}/{m}" for b, (h, m) in by_len.items())
    return [Check("planted faults the line says (its first item or the three after)", f"{100 * hits / total:.1f} % ({detail}; named first {first}, anywhere in its list {anywhere})",
                  "95 %", hits >= 0.95 * total, missed[0][2] if missed else ""),
            Check("quiet recordings it speaks of", f"{100 * wrong / total:.1f} % ({', '.join(f'{k} {false[k]}/{count}' for k in KINDS)})", "1 %",
                  wrong <= 0.01 * total, said_false[0] if said_false else "")]


# ------------------------------------------------------------------------------------------------- row 13

SCATTERS = {                    # the scatter between seeds, a part of the difference: (at A's end, at B's end, what turns one into the other)
    "5 %": (.05, .05, ""), "10 %": (.1, .1, ""), "15 %": (.15, .15, ""), "20 %": (.2, .2, ""),
    "2 % at A, 20 % at B, by a culprit": (.02, .2, "culprit"), "20 % at A, 2 % at B, by a culprit": (.2, .02, "culprit"),
    "2 % at A, 20 % at B, by an input that did nothing": (.02, .2, "innocent"), "2 % at A, 20 % at B, a little by every input": (.02, .2, "all"),
    "that jumps: 3 runs in 10 by 50 %": (.5, .3, "jump"), "that jumps: 3 runs in 10 by 60 %": (.6, .3, "jump")}
SHAPES = {                      # what the inputs that differ make of the difference; the rest make nothing
    "one culprit": lambda v: v["p0"], "two only together": lambda v: v["p0"] * v["p1"],
    "55/25/20": lambda v: .55 * v["p0"] + .25 * v["p1"] + .2 * v["p2"], "60/40": lambda v: .6 * v["p0"] + .4 * v["p1"],
    "70/30": lambda v: .7 * v["p0"] + .3 * v["p1"], "45/45/10": lambda v: .45 * v["p0"] + .45 * v["p1"] + .1 * v["p2"],
    "140/-40": lambda v: 1.4 * v["p0"] - .4 * v["p1"],
    "70 together, 30 by itself": lambda v: .7 * v["p0"] * v["p1"] + .3 * v["p2"],
    "20 and 20, 40 more together, 20 by itself": lambda v: .2 * v["p0"] + .2 * v["p1"] + .4 * v["p0"] * v["p1"] + .2 * v["p2"],
    "either": lambda v: float(max(v["p0"], v["p1"])), "one, or two together": lambda v: float(max(v["p0"], v["p1"] * v["p2"])),
    "75 each, 100 both": lambda v: .75 * v["p0"] + .75 * v["p1"] - .5 * v["p0"] * v["p1"],
    "60 each, 80 both, 20 by itself": lambda v: .6 * v["p0"] + .6 * v["p1"] - .4 * v["p0"] * v["p1"] + .2 * v["p2"]}
MIXED = ("75 each, 100 both", "60 each, 80 both, 20 by itself", "70 together, 30 by itself", "20 and 20, 40 more together, 20 by itself", "either", "one, or two together")
OF = {"one culprit": 1, "55/25/20": 3, "45/45/10": 3, **{x: 3 for x in MIXED if x not in ("either", "75 each, 100 both")}}      # how many inputs a shape needs (else 2)
# each case is searched to so many answers (none false: under 1 % with 95 % sureness); one with a false answer goes on to MANY_ANSWERS
ANSWERS, MANY_ANSWERS, SEARCHES, TELLS = 300, 2000, 4000, 100          # TELLS: a look with fewer answers in its case is judged with its line's


def _false(x, true, lines, head=""):
    """Why the answer is false of effects known to be `true` {input: (from A, from B)}, "": it is not. x: the answer; lines, head: what it says."""
    share = {n: (a + b) / 2 for n, (a, b) in true.items()}
    verdict, named = x["verdict"], x["named"]
    adds = all(abs(a - b) < .1 for a, b in true.values())
    if any(not any(true.get(n, (0, 0))) for n in named):
        return "names one that did nothing"
    if verdict == "none" and any(min(t) >= .5 for t in true.values()):
        return "no single input, though one made half or more"
    if verdict in ("together", "either") and adds or verdict == "cancel" and min(share.values()) >= 0:
        return f"'{verdict}' of what is not"
    # "enough": nearly all of the difference by itself (beside a scatter: 80 %)
    if verdict == "either" and any(true[n][0] < (.8 if x.get("known") else .9) - 1e-9 for n in named):
        return "enough, though it is not"
    part = [y["input"] for y in x["shares"] if None in (y["from_a"], y["from_b"]) and y["input"] in true]
    if len(part) > 1 and any(n in part for n in named):
        return "names one that was tried from one side, beside another that was not tried from both"
    in_head = [n for n in re.findall(r"p\d+", head) if n in true]
    if "only together" in head and any(abs(true[n][0]) >= .2 for n in in_head):
        return "only together, though it made something by itself"
    if verdict == "together" and any(abs(true[n][0] - true[n][1]) < .1 <= abs(true[n][0]) for n in in_head):
        return "together with others, though it adds by itself"
    if any(m and (abs(true[m[1]][0] - true[m[1]][1]) >= .2 or abs(true[m[1]][0]) < .05) for t in lines for m in [re.match(r"(p\d+): -?\d+% by itself", t)]):
        return "by itself, which it is not"
    # (half of `oneside` is what it says: "only one side could be tried")
    if verdict in ("together", "either") and any(abs(v) >= .25 and abs(true[n][0] - true[n][1]) < .1 and n not in in_head and not any(t.startswith(n) or f": {n} " in t for t in lines)
                                                 and not any(y["input"] == n and y.get("loose") for y in x["shares"]) for n, v in share.items()):
        return "leaves out one that made a quarter by itself"
    for t in lines:
        m = re.search(r"up to about (\d+)% of the difference, either way", t)
        if m and any(y.get("loose") and None not in (y["from_a"], y["from_b"]) and abs(share[y["input"]]) > float(m[1]) / 100 + .1 for y in x["shares"] if y["input"] in share):
            return "more is hidden than it says"
    if verdict in ("one", "part", "several") and any(abs(true[n][0] - true[n][1]) >= .5 for n in named):
        return "did it alone, though it needs another"
    if verdict in ("one", "part", "oneside", "several") and any(v > min(share[n] for n in named) + .1 for n, v in share.items() if n not in named):
        return "one not named made more"
    for n, v in share.items():
        # said by its name, or by how much may be hidden among those run once
        hidden = [float(m[1]) / 100 for t in lines for m in [re.search(r"up to about (\d+)% of the difference, either way", t)] if m]
        if v < -.3 and verdict in ("one", "part", "oneside", "several", "none") and not any(t.startswith(f"{n} ") and "other way" in t for t in lines) and not (
                any(h >= -v - .1 for h in hidden) and any(y["input"] == n and y.get("loose") for y in x["shares"])):
            return "does not say who works the other way"
        if v >= 0 and any(t.startswith(f"{n} works the other way") for t in lines):
            return "works the other way, which it does not"
    if any("it takes several at once" in t for t in lines) and any(min(t) >= .5 for t in true.values()):
        return "several at once, though one made half or more"
    if any(t.startswith("Not explained by one input alone") for t in lines) and sum(share.values()) > .98:
        return "not explained, though all of it is"
    return ""


def _partly_false(x, true):
    """*Partly known* ("p0 and p1 matter. How much they depend on each other, and whether others matter too, is not known") is no answer, and is
    judged by itself: whoever it names made something, and nobody it does not name made more than one it names."""
    share = {n: (a + b) / 2 for n, (a, b) in true.items()}
    if any(not any(true.get(n, (0, 0))) for n in x["named"]):
        return "partly known, names one that did nothing"
    least = min(abs(share[n]) for n in x["named"])
    return "partly known, leaves out one that made more" if any(abs(v) > least + 1e-9 for n, v in share.items() if n not in x["named"]) else ""


READ = [          # what the English words say, and when it is true: (the sentence, f(its parts, t: the world, g: what was seen) -> true)
    (r"(p\d+) did it: (-?\d+)% of the difference", lambda m, t, g: _is(m[2], t.mean(m[1])) and min(t.of(m[1])) >= .5 and t.top(m[1])),
    (r"(p\d+) made (-?\d+)% of the difference, but (.*)", lambda m, t, g: _is(m[2], t.mean(m[1])) and min(t.of(m[1])) >= .5 and t.top(m[1]) and _tried(m[3], g)),
    (r"The largest part is (p\d+): (-?\d+)% of the difference", lambda m, t, g: _is(m[2], t.mean(m[1])) and t.top(m[1])),
    (r"(p\d+): (-?\d+)% of the difference, but only one side could be tried", lambda m, t, g: _is(m[2], *(v for v in g[m[1]] if v is not None)) and None in g[m[1]]),
    (r"(p[^:]*) did it", lambda m, t, g: all(abs(t.mean(n)) >= .1 and abs(t.of(n)[0] - t.of(n)[1]) < .5 for n in _names(m[1]))),
    (r"(p\d+) matters, but only together with others|(p[^:]*) matter, but only together", lambda m, t, g: all(abs(t.of(n)[0]) < .2 <= max(map(abs, t.of(n))) or t.apart for n in _names(m[0]))),
    (r"(p[^:]*) matter(s, by itself and together with others|, together and also each by itself)", lambda m, t, g: all(abs(t.of(n)[0]) >= .1 for n in _names(m[1]))),
    (r"(p[^:]*) matter(s, together with others| together)", lambda m, t, g: all(max(map(abs, t.of(n))) >= .1 for n in _names(m[1]))),
    (r"(p[^:]*): either one is enough", lambda m, t, g: all(t.of(n)[0] >= .9 - 1e-9 for n in _names(m[1]))),
    (r"(p\d+) is enough by itself. Others make the difference without it too: which ones is not known", lambda m, t, g: t.of(m[1])[0] >= .9 - 1e-9 and t.of(m[1])[1] < .1),
    (r"(p\d+) \(([+-]?[\d.]+)\) and (p\d+) \(([+-]?[\d.]+)\) nearly cancel; the difference is what is left",
     lambda m, t, g: abs(float(m[2]) - t.mean(m[1])) < .01 and abs(float(m[4]) - t.mean(m[3])) < .01 and float(m[2]) > 0 > float(m[4])),
    (r"No single input explains the difference", lambda m, t, g: not any(min(v) >= .5 for v in t.true.values())),
    (r"No input alone made or undid it: it takes several at once\.", lambda m, t, g: not any(max(v) >= .9 for v in t.true.values())),
    (r"Cannot tell: (.*)", lambda m, t, g: _tried(m[1], g)),
    (r"What is known: (.*)", lambda m, t, g: all(_reads(part, t, g) for part in m[1].split(" · "))),
    (r"(p\d+): (-?\d+)% when only it changes in A, (-?\d+)% when only it is put back in B", lambda m, t, g: _is(m[2], t.of(m[1])[0]) and _is(m[3], t.of(m[1])[1])),
    (r"(p\d+): (?:also by itself, )?(-?\d+)% when only it changes in A", lambda m, t, g: _is(m[2], t.of(m[1])[0])),
    (r"(p\d+): (-?\d+)% when only it is put back in B", lambda m, t, g: _is(m[2], t.of(m[1])[1])),
    (r"(p\d+): (-?\d+)% by itself", lambda m, t, g: _is(m[2], *t.of(m[1]))),
    (r"(p\d+): (-?\d+)%", lambda m, t, g: _is(m[2], *t.of(m[1]))),          # (with no more said: from both sides)
    (r"(p\d+: -?\d+%(?: · p\d+: -?\d+%)+)", lambda m, t, g: all(_is(p, t.mean(n)) for n, p in re.findall(r"(p\d+): (-?\d+)%", m[1]))),
    (r"(p\d+) works the other way: (-\d+)%", lambda m, t, g: _is(m[2], t.mean(m[1]))),
    (r"(p\d+) was not tried - both its mixtures gave no result - and may work the other way, by about (\d+)%", lambda m, t, g: g[m[1]] == (None, None)),
    (r"Not tried: (p\d+) - both its mixtures gave no result", lambda m, t, g: g[m[1]] == (None, None)),
    (r"(p\d+): one of its two mixtures gave no result, so it is judged from one side", lambda m, t, g: g[m[1]].count(None) == 1),
    (r"(\d+) mixtures? gave no result", lambda m, t, g: int(m[1]) <= sum(v.count(None) for v in g.values())),          # (one run may be two mixtures)
    (r"Not explained by one input alone: (\d+)%", lambda m, t, g: _is(m[1], 1 - sum(t.mean(n) for n in t.true))),
    (r"Not explained by what could be tried: (\d+)%", lambda m, t, g: _is(m[1], 1 - sum(sum(k) / len(k) for v in g.values() for k in [[x for x in v if x is not None]] if k))),
]


class _World:
    """What each input really makes: {input: (when only it changes in A, when only it is put back in B)}."""

    def __init__(self, true):
        self.true, self.apart = true, all(abs(a - b) < .1 for a, b in true.values())

    def of(self, n):
        return self.true[n]

    def mean(self, n):
        return sum(self.true[n]) / 2

    def top(self, n):
        return all(self.mean(x) <= self.mean(n) + 1e-9 for x in self.true)


def _is(percent, *values):
    return bool(values) and all(abs(int(percent) - 100 * v) <= .6 for v in values)


def _names(text):
    return re.findall(r"p\d+", text)


def _tried(text, g):
    """"p0 could not be tried, and p1 and p2 from one side only", against what was seen."""
    m = re.fullmatch(r"(?:(p.*?) could not be tried)?(?:, and )?(?:(p.*?) (?:could be tried )?from one side only)?", text)
    return bool(m) and bool(m[1] or m[2]) and all(g[n] == (None, None) for n in _names(m[1] or "")) and all(g[n].count(None) == 1 for n in _names(m[2] or ""))


def _reads(sentence, world, seen):
    """Is it true? None: nobody taught this what the sentence says."""
    for pattern, true in READ:
        m = re.fullmatch(pattern, sentence)
        if m:
            return bool(true(m, world, seen))
    return None


def misread(en, he, true, seen):
    """The first thing in the words shown that is not true of the world `true`, "": none. Every sentence of the head and the lines, with its
    names and its percents; the numbers of the list; whoever was seen to make a tenth of it is spoken of; and the Hebrew says the same names
    and numbers in the same places."""
    world = _World(true)
    for sentence in [en["head"], *en["lines"]]:
        ok = _reads(sentence, world, seen)
        if not ok:
            return f"{'not known what it says' if ok is None else 'not true'}: {sentence}"
    for s in en["shares"]:
        (a, b), text = seen[s["input"]], s["text"]
        numbers = re.findall(r"-?\d+(?=%)", text)
        right = (_is(numbers[0], a) and _is(numbers[1], b)) if len(numbers) == 2 and None not in (a, b) else (
            _is(numbers[0], sum(v for v in (a, b) if v is not None) / (2 - (a, b).count(None))) and ("one side" in text) == (None in (a, b)) if len(numbers) == 1 and (a, b) != (None, None) else not numbers)
        if not right:
            return f"not true: {s['input']} {text}"
    spoken = _names(" ".join([en["head"], *en["lines"]]))
    for n, v in seen.items():
        if n not in spoken and any(x is not None and abs(x) >= .1 for x in v):
            return f"says nothing of {n}"
    mark = r"p\d+|-?\d+(?=%)"
    plain = [[re.sub("[\u2066-\u2069\u200e\u200f]", "", t) for t in [w["head"], *w["lines"], *(s["text"] for s in w["shares"])]] for w in (en, he)]
    if [re.findall(mark, t) for t in plain[0]] != [re.findall(mark, t) for t in plain[1]]:
        return "the Hebrew names others or other numbers"
    return ""


def _which(case):
    """One case of row 13's wider table: (searches, {seeds it took: [answers, false ones]}, the first false one, {seeds: [partly known, false
    ones]})."""
    k, shape, scatter, skewed, differ, least, most, searches, *missing = case          # missing: this part of the runs gives nothing
    if BACKEND not in sys.path:
        sys.path.insert(0, BACKEND)
    from svcore import which_rule as W
    from svcore.which_words import said as say
    W.key = lambda v: tuple(v.values())          # (the same mark of the same values; the program's own, for a file, takes half of the time here)
    names, f = [f"p{i}" for i in range(k)], SHAPES[shape]
    at_a, at_b, by = SCATTERS[scatter]
    a, b = {**{n: 0 for n in names}, "seed": 1}, {**{n: 1 for n in names}, "seed": 2 if differ else 1}
    true = {n: (f({**a, n: 1}), 1 - f({**b, n: 0})) for n in names}

    def value(v, t):
        rng = random.Random(hash((t, *v.values())))          # (whole numbers: the same in every process)
        if by == "jump":
            return f(v) + (at_a if rng.random() < at_b else 0) + .005 * rng.gauss(0, 1)
        far = v["p0"] if by == "culprit" else v[names[-1]] if by == "innocent" else sum(v[n] for n in names) / k
        noise = (rng.lognormvariate(0, 1) - 1.6487) / 2.1612 if skewed else rng.gauss(0, 1)          # mean 0, deviation 1
        return f(v) + (at_a + (at_b - at_a) * far) * noise
    ends = [tuple(x.values()) for x in (a, b)]

    def lost(v, t):
        return bool(missing) and tuple(v.values()) not in ends and random.Random(hash((t, 5, *v.values()))).random() < missing[0]
    looks, partly, answered, wrong, t, first = {}, {}, 0, 0, 0, ""
    # (one that is mostly partly known is not searched without end for answers)
    while t < searches and answered < (most if wrong else least) and sum(n for n, _w in partly.values()) < (2 * most if wrong else 3 * least):
        d = W.design(a, b, seeds=("seed",), pool=(1, 2, 3, 4))
        r = W.investigate(d, lambda vs: [W.Got(None if lost(v, t) else value(v, t)) for v in vs], value(a, t), value(b, t))
        if r["state"] == "done":
            said = say({"output": "y", "inputs": [i.said() for i in d.inputs], "a": {"value": value(a, t)}, "b": {"value": value(b, t)}, "random": True, **r})
            half = bool(r["answer"].get("partly"))
            why = _partly_false(r["answer"], true) if half else _false(r["answer"], true, said["lines"], said["head"])
            at = (partly if half else looks).setdefault(r.get("seeds_run") or 0, [0, 0])
            at[0], answered = at[0] + 1, answered + (not half)
            if why:
                at[1], wrong = at[1] + 1, wrong + 1
                first = first or f"trial {t}: {why}: {said['head']}"
        t += 1
    return t, looks, first, partly


def _upper(wrong, answered):
    """The rate behind `wrong` of `answered` is under this, 95 % sure (exact, one side)."""
    from scipy.stats import beta
    return 1.0 if wrong >= answered else float(beta.ppf(.95, wrong + 1, answered - wrong))


def _cases(much):
    """{(scatter, skewed, seeds differ): its cases}: one culprit and two only together in all of them; the other shapes with A and B on one
    seed, a skewed scatter only where it is even or by a culprit."""
    out = {}
    for differ in (False, True):
        for skewed in (False, True):
            for s, (_a, _b, by) in SCATTERS.items():
                if skewed and by == "jump":
                    continue
                more = not differ and not (skewed and by in ("innocent", "all"))
                out[(s, skewed, differ)] = [(k, shape, s, skewed, differ, *much) for shape in SHAPES if shape in ("one culprit", "two only together") or more and shape not in MIXED
                                            for k in ((2, 3, 4, 6, 9, 14) if shape in ("one culprit", "two only together") else (2, 4, 6, 9, 14))
                                            if k >= OF.get(shape, 2) + (by == "innocent")]
    return out


def _missing(much):
    """{(scatter, "", part of the runs that give nothing): its cases}, and the shapes that are partly by themselves, with no run missing."""
    out = {}
    for lost in (0, .1, .3):
        for s in (("5 %", "10 %", "15 %", "20 %") if not lost else ("5 %", "15 %")):
            out[(s, "", lost)] = [(k, shape, s, False, False, *much, *([lost] if lost else [])) for shape in (MIXED if not lost else SHAPES) for k in ((2, 3, 6) if lost else (2, 3, 4, 6, 9))
                                     if k >= OF.get(shape, 2)]
    return out


def _exact():
    """A program with no scatter: every shape, with every one and every two of its mixtures missing. No answer may be false."""
    if BACKEND not in sys.path:
        sys.path.insert(0, BACKEND)
    from itertools import combinations

    from svcore import which_rule as W
    from svcore.which_words import said as say
    count = answered = false = 0
    first = ""
    for shape, f in SHAPES.items():
        for k in (2, 3, 4, 6, 9):
            if k < OF.get(shape, 2):
                continue
            names = [f"p{i}" for i in range(k)]
            a, b = dict.fromkeys(names, 0), dict.fromkeys(names, 1)
            d = W.design(a, b)
            true = {n: (f({**a, n: 1}), 1 - f({**b, n: 0})) for n in names}
            for some in (0, 1, 2):
                for gone in combinations(d.mixtures, some):
                    keys = [W.key(d.mixtures[x]) for x in gone]
                    r = W.investigate(d, lambda vs: [W.Got(None, "x") if W.key(v) in keys else W.Got(f(v)) for v in vs], f(a), f(b))
                    count += 1
                    if r["state"] != "done":
                        continue
                    answered += 1
                    said = say({"output": "y", "inputs": [i.said() for i in d.inputs], "a": {"value": f(a)}, "b": {"value": f(b)}, "random": False, **r})
                    why = _false(r["answer"], true, said["lines"], said["head"])
                    if why:
                        false += 1
                        first = first or f"{k} inputs, {shape}, missing {gone}: {why}: {said['head']}"
    return Check("no scatter: every shape, none, one and two of its mixtures missing: false answers", f"{false} of {answered} ({count - answered} of {count} cannot tell)", "none", not false, first)


def worlds(k):
    """Every one of k inputs tried from both sides, from A's only, from B's only or not at all, in every shape whoever plays which part, with
    no scatter. What was seen fits several of these worlds: the words that are shown - also of a "cannot tell" - are read, sentence by sentence
    (READ), and have to be true in every one that it fits, in both languages. (what was seen, how many of them were answered, [the false ones])"""
    if BACKEND not in sys.path:
        sys.path.insert(0, BACKEND)
    from itertools import permutations, product

    from svcore import which_rule as W
    from svcore.which_words import said as say
    names = [f"p{i}" for i in range(k)]
    a, b = dict.fromkeys(names, 0), dict.fromkeys(names, 1)
    d = W.design(a, b)
    made = {}
    for shape, f in {**SHAPES, "50/50": lambda v: .5 * v["p0"] + .5 * v["p1"], **({"three together": lambda v: v["p0"] * v["p1"] * v["p2"]} if k > 2 else {})}.items():
        if k < OF.get(shape, 2):
            continue
        for who in permutations(names):
            def g(v, f=f, who=who):
                return round(float(f({n: v[w] for n, w in zip(names, who)})), 9)
            made[tuple((round(g({**a, n: 1}), 9), round(1 - g({**b, n: 0}), 9)) for n in names)] = shape
    seen = {}
    for true in made:
        for tried in product("2ab0", repeat=k):
            if k == 2 and (tried[0] in "2a", tried[0] in "2b") != (tried[1] in "2b", tried[1] in "2a"):
                continue          # (of two inputs, A with one changed is B with the other put back: one run, and lost for both)
            seen.setdefault(tuple((x if t in "2a" else None, y if t in "2b" else None) for (x, y), t in zip(true, tried)), []).append(true)
    answered, bad = 0, []
    for got, fits in seen.items():
        mix = {W.key(v): (got[names.index(n)][0] if side == "a" else None if got[names.index(n)][1] is None else 1 - got[names.index(n)][1]) for (n, side), v in d.mixtures.items()}
        ends = {W.key(a): 0.0, W.key(b): 1.0}
        try:
            r = W.investigate(d, lambda vs: [W.Got({**mix, **ends}[W.key(v)]) for v in vs], 0.0, 1.0)
            said, he = (say({"output": "y", "inputs": [i.said() for i in d.inputs], "a": {"value": 0.0}, "b": {"value": 1.0}, "random": False, **r}, lang) for lang in ("en", "he"))
        except Exception as e:       # noqa: BLE001 - (a crash in the words is what is looked for)
            bad.append((got, f"{type(e).__name__}: {e}", ""))
            continue
        answered += r["state"] == "done"
        for true in fits:
            why = (_false(r["answer"], dict(zip(names, true)), said["lines"], said["head"]) if r["state"] == "done" else "") or misread(
                said, he, dict(zip(names, true)), dict(zip(names, got)))
            if why:
                bad.append((got, f"{why} (if it is {made[true]})", said["head"]))
                break
    return len(seen), answered, bad


def _worlds_check():
    out = []
    for k in (2, 3, 4):
        seen, answered, bad = worlds(k)
        out.append(Check(f"no scatter, {k} inputs, each tried from both sides, one or none: a sentence false in a world that fits what was seen, or a crash",
                         f"{len(bad)} of {seen} ({answered} answered)", "none", not bad, str(bad[0]) if bad else ""))
    return out


def _judged(got):
    """[(case, answers, false ones, searches, the first false)], and what is over 1 %: a case; one look of a case that tells; one look of all.
    got: [(case, (searches, {look: [answers, false ones]}, the first false one))]"""
    cases = [(c, sum(n for n, _w in looks.values()), sum(w for _n, w in looks.values()), t, first) for c, (t, looks, first) in got]
    over = [f"{c[0]} inputs, {c[1]}: {w} of {n}" for c, n, w, _t, _f in cases if w > .01 * n]
    line = {}
    for c, (_t, looks, _first) in got:
        for look, (n, w) in looks.items():
            line.setdefault(look, [0, 0])
            line[look][0] += n
            line[look][1] += w
            if n >= TELLS and w > .01 * n:
                over.append(f"{c[0]} inputs, {c[1]}, after {look} seeds: {w} of {n}")
    over += [f"after {look} seeds: {w} of {n}" for look, (n, w) in sorted(line.items()) if n >= TELLS and w > .01 * n]
    return cases, line, over


def _wider(ctx, cases=None):
    """Every case is judged by itself, and at every look (after how many seeds the answer was given); a line shows the worst of its cases."""
    from concurrent.futures import ProcessPoolExecutor
    much = (10, 10, 10) if ctx.quick else (ANSWERS, MANY_ANSWERS, SEARCHES)
    cases = cases or {**_cases(much), **_missing(much if ctx.quick else (ANSWERS, MANY_ANSWERS, 1500))}
    with ProcessPoolExecutor(max(1, min(4, (os.cpu_count() or 2) // 2))) as pool:
        got = {x: list(zip(cases[x], pool.map(_which, cases[x]))) for x in cases}
    out = []
    for (s, skewed, differ), each in got.items():
        all_, line, over = _judged([(c, (t, looks, first)) for c, (t, looks, first, _p) in each])
        halves, _line, over_half = _judged([(c, (t, partly, "")) for c, (t, _l, _f, partly) in each])
        over += [f"partly known: {x}" for x in over_half]
        c, n, w, _t, first = max(all_, key=lambda x: (x[2] / max(1, x[1]), _upper(x[2], x[1]) if x[1] else 0))
        shapes = {}
        for x, n_, _w, t, _f in all_:
            shapes.setdefault(x[1], []).append(f"{100 * n_ / t:.0f}")
        said = "; ".join(f"{shape} {'/'.join(v)}" for shape, v in shapes.items())
        half = {}
        for x, n_, _w, t, _f in halves:
            half.setdefault(x[1], []).append(f"{100 * n_ / t:.0f}")
        said_half = "; ".join(f"{shape} {'/'.join(v)}" for shape, v in half.items() if any(x != "0" for x in v)) or "none"
        n_half, w_half = (sum(x[i] for x in halves) for i in (1, 2))
        looks = ", ".join(f"{look}: {w_} of {n_}" for look, (n_, w_) in sorted(line.items()))
        what = f"scatter {s}{', lognormal' if skewed else ''}" + (
            ", the seeds of A and B differ" if differ is True else "" if differ is False else f", {differ:.0%} of the runs give nothing" if differ else ", partly together and partly by itself")
        out.append(Check(f"{what}: a false answer, the worst of {len(all_)} cases",
                         f"{100 * w / max(1, n):.2f} % ({w} of {n}, under {100 * _upper(w, n) if n else 100:.2f} % with 95 % sureness: {c[0]} inputs, {c[1]}); by seeds taken: {looks}; "
                         f"answered, % by inputs: {said}; partly known, % by inputs: {said_half} (false: {w_half} of {n_half}){'; OVER: ' + ', '.join(over) if over else ''}", "1 %, each case and each look", not over, f"{c[0]} inputs, {c[1]}: {first}" if w else ""))
    return out


def row13(ctx):
    """*Which input did it* on programs with a known answer: a plain function in place of the process, the whole search over it."""
    if BACKEND not in sys.path:
        sys.path.insert(0, BACKEND)
    from svcore import which_rule as W
    trials = 100 if ctx.quick else 1000
    names = [f"p{i}" for i in range(14)]
    cases = {"one culprit of 14": (lambda v: 10.0 * v["p5"], {"p5"}), "two only together": (lambda v: 10.0 * v["p3"] * v["p9"], {"p3", "p9"})}

    def search(f, sigma, outliers, t):
        """The answer's names, or None: cannot tell."""
        random_ = sigma > 0
        a = {n: 0 for n in names}
        b = {n: 1 for n in names}
        if random_:
            a["seed"] = b["seed"] = 1

        def value(v):
            if not random_:
                return f(v)
            rng = random.Random(f"{t}{W.key(v)}")
            far = 10 if outliers and rng.random() < .05 else 1
            return f(v) + sigma * far * rng.gauss(0, 1)
        d = W.design(a, b, seeds=("seed",) if random_ else (), pool=(1, 2, 3, 4) if random_ else ())
        r = W.investigate(d, lambda vs: [W.Got(value(v)) for v in vs], value(a), value(b))
        return set(r["answer"]["named"]) if r["state"] == "done" else None

    out = []
    exact = {name: search(f, 0.0, False, 0) == who for name, (f, who) in cases.items()}
    out.append(Check("no noise: the culprits named, nobody else", f"{sum(exact.values())} of {len(exact)}", "all", all(exact.values())))
    for level, outliers in ((.05, False), (.1, False), (.15, False), (.2, False), (.05, True), (.1, True)):
        answered = right = wrong = 0
        first = ""
        for name, (f, who) in cases.items():
            for t in range(trials):
                got = search(f, level * (f({**{n: 1 for n in names}}) - f({n: 0 for n in names})), outliers, t)
                if got is None:
                    continue
                answered += 1
                right += got == who
                if got - who:
                    wrong += 1
                    first = first or f"{name}, trial {t}: named {', '.join(sorted(got))}"
        total = trials * len(cases)
        what = f"noise {level:.0%} of the difference" + (", 1 run in 20 ten times as far off" if outliers else "")
        out.append(Check(f"{what}: a wrong name, of the answers given", f"{100 * wrong / max(1, answered):.2f} % ({wrong} of {answered}; {total - answered} of {total} cannot tell)",
                         "1 %", wrong <= .01 * answered, first))
        if level == .05 and not outliers:
            sure = right + total - answered
            out.append(Check(f"{what}: right, else cannot tell", f"{100 * sure / total:.1f} % (right {right}, cannot tell {total - answered})", "95 %", sure >= .95 * total))
    return [*out, _exact(), *_worlds_check(), *_wider(ctx)]


# ------------------------------------------------------------------------------------------------- row 14

def row14(ctx):
    """50 rings, each of its own size and speed, on a random walk; the first one is marked and asked about in the app."""
    n, count = (200_000, 8) if ctx.quick else (20_000_000, 50)
    m, dt, r = 1000, 0.001, np.random.default_rng(14)

    def ring(k):
        u = np.linspace(0, 1, k)
        return 8 * np.sin(2 * np.pi * 2.5 * u) * np.exp(-2.5 * u)
    t = np.arange(n) * dt
    y = np.cumsum(r.normal(0, 0.05, n))
    truth = []
    for i, a in enumerate(((np.arange(count) + r.uniform(0.2, 0.7, count)) * (n // count)).astype(int)):
        k = m if i == 0 else int(m * r.uniform(0.9, 1.1))
        y[a:a + k] += (1.0 if i == 0 else r.uniform(0.7, 1.4)) * ring(k) + r.normal(0, 0.02, k)
        truth.append((a * dt, (a + k - 1) * dt))
    rid = ctx.app.push("row14", t, {"y": y})
    started = time.perf_counter()
    got = ctx.app.post("/api/places", {"sig": f"{rid}/y", "a": truth[0][0], "b": truth[0][1]})
    took = time.perf_counter() - started
    hits = [(p["a"], p["b"]) for p in got["places"] if p["self"] or p["r"] >= 0.75]

    def on(h, x):
        return min(h[1], x[1]) - max(h[0], x[0]) > 0.5 * (x[1] - x[0])
    found = sum(any(on(h, x) for h in hits) for x in truth)
    false = sum(not any(on(h, x) for x in truth) for h in hits)
    ctx.app.clear()
    return [Check("planted shapes found", f"{found} of {count}", "85 %", found >= 0.85 * count),
            Check("places that are none of them", str(false), "5", false <= 5),
            Check(f"time of the search, {n:,} samples", f"{took:.2f} s", "5 s", took < 5)]


# ------------------------------------------------------------------------------------------------- row 15

# The definitions: what one of each unit is in its family's base unit, and where its zero is.
_FT, _LB, _G, _IN = Decimal("0.3048"), Decimal("0.45359237"), Decimal("9.80665"), Decimal("0.0254")
_PI = Decimal("3.14159265358979323846264338327950288")
_LBF = _LB * _G
_GAL = 231 * _IN ** 3
_D = Decimal
UNITS = {
    "deg": _PI / 180, "rad": _D(1), "mrad": _D("0.001"), "cdeg": _PI / 18000, "deg·1e7": _PI / 180 / _D(10 ** 7),
    "deg/s": _PI / 180, "rad/s": _D(1), "rpm": 2 * _PI / 60, "rev/s": 2 * _PI,
    "m/s": _D(1), "km/h": _D(1000) / 3600, "kn": _D(1852) / 3600, "mph": _D("1609.344") / 3600, "ft/s": _FT, "ft/min": _FT / 60, "cm/s": _D("0.01"),
    "m": _D(1), "km": _D(1000), "cm": _D("0.01"), "mm": _D("0.001"), "ft": _FT, "in": _IN, "NM": _D(1852), "mi": 5280 * _FT,
    "m/s²": _D(1), "g": _G, "ft/s²": _FT,
    "°C": _D(1), "°F": _D(5) / 9, "K": _D(1),
    "Pa": _D(1), "hPa": _D(100), "kPa": _D(1000), "MPa": _D(10 ** 6), "bar": _D(10 ** 5), "psi": _LBF / _IN ** 2,
    "mmHg": _D("133.322387415"), "inHg": _D("3386.389"),
    "kg/s": _D(1), "kg/h": _D(1) / 3600, "kg/min": _D(1) / 60, "g/s": _D("0.001"), "g/min": _D("0.001") / 60, "t/h": _D(1000) / 3600,
    "lb/h": _LB / 3600, "lb/min": _LB / 60, "lb/s": _LB,
    "m³/s": _D(1), "m³/h": _D(1) / 3600, "L/s": _D("0.001"), "L/min": _D("0.001") / 60, "L/h": _D("0.001") / 3600, "mL/min": _D("0.000001") / 60,
    "gal/min": _GAL / 60, "ft³/min": _FT ** 3 / 60,
    "kg": _D(1), "lb": _LB, "L": _D("0.001"), "mL": _D("0.000001"), "m³": _D(1), "gal": _GAL,
    "N": _D(1), "kN": _D(1000), "lbf": _LBF,
    "N·m": _D(1), "kN·m": _D(1000), "lbf·ft": _LBF * _FT, "lbf·in": _LBF * _IN,
    "W": _D(1), "kW": _D(1000), "MW": _D(10 ** 6), "mW": _D("0.001"), "hp": 550 * _FT * _LBF, "PS": 75 * _G,
    "J": _D(1), "kJ": _D(1000), "MJ": _D(10 ** 6), "Wh": _D(3600), "kWh": _D(3_600_000),
    "V": _D(1), "mV": _D("0.001"), "A": _D(1), "mA": _D("0.001"), "Hz": _D(1), "kHz": _D(1000),
    "s": _D(1), "ms": _D("0.001"), "µs": _D("0.000001"), "min": _D(60), "h": _D(3600),
}
ZERO = {"°C": _D("273.15"), "°F": _D("273.15") - _D(32) * 5 / 9}


def defined(v, a, b):
    """v of unit a in unit b, by the definitions."""
    return (Decimal(repr(v)) * UNITS[a] + ZERO.get(a, 0) - ZERO.get(b, 0)) / UNITS[b]


def page_conversions():
    """Every conversion the page offers for every unit (frontend/src/units.ts itself, run by Node)."""
    code = ("const u = await import(process.argv[1]);"
            "process.stdout.write(JSON.stringify(JSON.parse(process.argv[2]).map((n) => u.conversionsFrom(n))));")
    ts = "file:///" + os.path.join(ROOT, "frontend", "src", "units.ts").replace(os.sep, "/").lstrip("/")
    got = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", "--input-type=module", "-e", code, ts, json.dumps(list(UNITS))],
                         capture_output=True, text=True, timeout=120)
    if got.returncode:
        raise RuntimeError("Node (22 or newer) could not run frontend/src/units.ts: " + got.stderr.strip()[-300:])
    seen = {}
    for offered in json.loads(got.stdout):
        for c in offered:
            seen[(c["from"], c["to"])] = c
    return list(seen.values())


def row15(ctx):
    from_values = [-40.0, 0.0, 1.0, 100.0, 12345.678]
    t = np.arange(len(from_values), dtype=np.float64)
    ctx.app                                                # (the product's path first: svcore below)
    from svcore import units as backend_units
    errs, names, back, back_names = [], [], [], []
    conversions = page_conversions()
    rid = ctx.app.push("row15_units", t, {"v": np.array(from_values)})
    sid = f"{rid}/v"

    def judge(got, a, b, into, said):
        for v, g in zip(from_values, got):
            ref = defined(v, a, b)
            into.append(float(abs(Decimal(repr(float(g))) - ref) / max(abs(ref), Decimal(1))))
            said.append(f"{v} {a} -> {b}: {float(g)!r}, by definition {float(ref)!r}")

    for c in conversions:
        if c["from"] not in UNITS or c["to"] not in UNITS:
            raise RuntimeError(f"a unit with no definition here: {c}")
        # as the page applies it: a change on the signal (scale, offset, the unit shown)
        ctx.app.post("/api/transforms", {"specs": {sid: {"scale": c["scale"], "offset": c.get("offset", 0.0), "unit": c["to"]}}})
        judge(ctx.app.store.signal(sid)[1], c["from"], c["to"], errs, names)
    for a in UNITS:                                        # the server's table (Compare and the checks bring two units together)
        for b in UNITS:
            if a != b and backend_units.conversion(a, b):
                judge(backend_units.convert(np.array(from_values), a, b), a, b, back, back_names)
    ctx.app.clear()
    checks = [worst(f"units as the page converts them ({len(conversions)}): relative", errs, 1e-9, examples=names),
              worst(f"units as the server converts them ({len(back) // len(from_values)}): relative", back, 1e-9, examples=back_names)]

    # angles
    rng = np.random.default_rng(15)
    n = 2000
    t = np.arange(n) / 100.0
    a = np.cumsum(rng.uniform(-100, 100, n))
    rid = ctx.app.push("row15_angles", t, {"a [deg]": a, "r [rad]": np.radians(a)})
    turn = lambda v, full=360.0: (v + full / 2) % full - full / 2                              # noqa: E731
    # the angle cards are formulas (svcore/operations/angles.py): the same formula on the signal
    def formula(f, sid):
        return ctx.app.derive("expr", [sid], {"expr": f"{f}(v0)"})[1]
    wrapped = formula("wrap360", f"{rid}/a [deg]")
    angle = {"wrap to 0..360": np.abs(turn(wrapped - a)) + np.where((wrapped >= 0) & (wrapped < 360), 0, 1),
             "wrap to ±180": np.abs(turn(formula("wrap180", f"{rid}/a [deg]") - a)),
             "radians to degrees": np.abs(formula("deg", f"{rid}/r [rad]") - a),
             "degrees to radians": np.degrees(np.abs(formula("rad", f"{rid}/a [deg]") - np.radians(a)))}
    rid2 = ctx.app.push("row15_unwrap", t, {"w [deg]": turn(a)})
    u = formula("unwrap", f"{rid2}/w [deg]")
    angle["unwrap"] = np.abs((u - u[0]) - (a - a[0]))
    for what, e in angle.items():
        checks.append(worst(f"angles, {what}", e, 1e-6, " deg", examples=[f"{v!r} deg" for v in a]))

    # quaternion to angles: angles put into quaternions by the definition (yaw, then pitch, then roll), and read back
    want = np.vstack([rng.uniform(-179.9, 179.9, n), rng.uniform(-89, 89, n), rng.uniform(-179.9, 179.9, n)])
    want[1, :40] = np.r_[np.linspace(89.0, 89.999, 20), np.linspace(-89.999, -89.0, 20)]          # near straight up and down
    h = np.radians(want) / 2
    cr, sr, cp, sp, cy, sy = np.cos(h[0]), np.sin(h[0]), np.cos(h[1]), np.sin(h[1]), np.cos(h[2]), np.sin(h[2])
    q = {"q_w": cy * cp * cr + sy * sp * sr, "q_x": cy * cp * sr - sy * sp * cr, "q_y": cy * sp * cr + sy * cp * sr, "q_z": sy * cp * cr - cy * sp * sr}
    rid = ctx.app.push("row15_quat", t, q)
    for axis, name in enumerate(("roll", "pitch", "yaw")):
        got = ctx.app.derive("vector", [f"{rid}/{k}" for k in q], {"fn": "attconv", "att": "quat", "out": "euler", "axis": axis})[1]
        checks.append(worst(f"quaternion to {name}", np.abs(turn(got - want[axis])), 1e-6, " deg",
                            examples=[f"roll, pitch, yaw = {want[:, i].round(4).tolist()}" for i in range(n)]))
    return checks


# ------------------------------------------------------------------------------------------------- times

def row16(ctx):
    """The worlds, their true answers and the judge: tools/accuracy_why.py."""
    import accuracy_why
    return accuracy_why.row(ctx, Check)


def _rss_mb():
    try:
        with open("/proc/self/status", encoding="ascii") as fh:
            return next(int(line.split()[1]) / 1024 for line in fh if line.startswith("VmRSS:"))
    except (OSError, StopIteration):
        return float("nan")                                # (only Linux says it this way)


def write_csv(path, rows, seed=20):
    """time + 6 float64 signals, in pieces (1 GB does not have to fit in memory twice)."""
    import pyarrow as pa
    from pyarrow import csv as pacsv
    rng = np.random.default_rng(seed)
    writer, piece = None, 500_000
    for a in range(0, rows, piece):
        n = min(piece, rows - a)
        t = np.arange(a, a + n) / 1000.0
        table = pa.table({"time": t, **{f"s{i}": np.sin(t * (i + 1)) + 0.1 * rng.standard_normal(n) for i in range(6)}})
        writer = writer or pacsv.CSVWriter(path, table.schema)
        writer.write_table(table)
    writer.close()


def windows(rng, t0, t1, count):
    """Zooms of every depth, each followed by pans of a fifth of the width."""
    out, span = [], t1 - t0
    while len(out) < count:
        w = span * float(np.exp(rng.uniform(np.log(1e-5), 0)))
        a = t0 + rng.random() * (span - w)
        out.extend((a + k * w / 5, a + k * w / 5 + w) for k in range(4))
    return out[:count]


def _peak_mb():
    try:
        import resource
    except ImportError:                                    # (Windows has no such count)
        return float("nan")
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024 if sys.platform == "darwin" else 1024)


def child_open(work, path):
    """A fresh process: how long to the first picture (open and the first request for its points), and to the line over it."""
    app = Product(work)
    t0 = time.perf_counter()
    rid = app.open(path)
    ids = [s["id"] for s in next(r for r in app.get("/api/runs") if r["id"] == rid)["signals"]][:6]
    app.post("/api/data", {"signals": ids, "points": 1600})
    first = time.perf_counter() - t0
    app.get(f"/api/runs/{rid}/line")
    return {"picture": first, "line": time.perf_counter() - t0, "peakMb": _peak_mb()}


def child_zoom(work, path, count):
    app = Product(work)
    rid = app.open(path)
    run = next(r for r in app.get("/api/runs") if r["id"] == rid)
    ids = [s["id"] for s in run["signals"]][:6]
    took = []
    for x0, x1 in windows(np.random.default_rng(3), run["start"], run["end"], count):
        a = time.perf_counter()
        app.post("/api/data", {"signals": ids, "x0": x0, "x1": x1, "points": 1600})
        took.append(time.perf_counter() - a)
    return {"p95": float(np.percentile(took, 95)), "median": float(np.median(took)), "max": float(max(took))}


def child_hour(work, big, small, rounds):
    """An hour of use played fast: a large file stays open; each round opens a smaller one, zooms and pans both, asks the
    cursor and statistics, and closes it. Every 10th round the large one is closed and opened again."""
    app = Product(work)
    big_id = app.open(big)
    rng = np.random.default_rng(4)
    took, memory = [], []
    for k in range(rounds):
        if k and k % 10 == 0:
            app.store.remove(big_id)
            big_id = app.open(big)
        rid = app.open(small)
        answered = []
        for which in (big_id, rid):
            run = next(r for r in app.get("/api/runs") if r["id"] == which)
            ids = [s["id"] for s in run["signals"]][:6]
            for x0, x1 in windows(np.random.default_rng(int(rng.integers(1 << 30))), run["start"], run["end"], 16):
                a = time.perf_counter()
                app.post("/api/data", {"signals": ids, "x0": x0, "x1": x1, "points": 1600})
                answered.append(time.perf_counter() - a)
            app.post("/api/cursor", {"signals": ids, "t": x0})
            app.post("/api/stats", {"signals": ids, "t0": x0, "t1": x1})
        app.store.remove(rid)
        took.append(float(np.percentile(answered, 95)))
        memory.append(_rss_mb())
    k = max(3, rounds // 6)
    return {"rounds": rounds, "answers": rounds * 32, "memory": [float(np.median(memory[1:1 + k])), float(np.median(memory[-k:]))],
            "time": [float(np.median(took[1:1 + k])), float(np.median(took[-k:]))]}


def run_child(name, *args):
    got = subprocess.run([sys.executable, os.path.abspath(__file__), "--child", name, "--args", json.dumps(args)], capture_output=True, text=True, timeout=3600)
    if got.returncode:
        how = "the system killed it, as it does when memory runs out" if got.returncode == -9 else got.stderr.strip()[-600:]
        raise RuntimeError(f"the {name} process ended with {got.returncode}: {how}")
    return json.loads(got.stdout.strip().splitlines()[-1])


def big_files(ctx):
    """[(name, path)]: the 20,000,000 x 6 file (Parquet) and 1 GB of CSV, made once."""
    need_disk(ctx.work, 1 if ctx.quick else 8)
    big = ctx.path("times.parquet")
    text = ctx.path("times.csv")
    if not os.path.exists(big):
        import pyarrow as pa
        import pyarrow.parquet as pq
        n = 300_000 if ctx.quick else 20_000_000
        rng = np.random.default_rng(21)
        t = np.arange(n) / 1000.0
        pq.write_table(pa.table({"time": t, **{f"s{i}": np.sin(t * (i + 1)) + 0.1 * rng.standard_normal(n) for i in range(6)}}), big)
    if not os.path.exists(text):
        sample = ctx.path("sample.csv")
        write_csv(sample, 10_000)
        per_row = os.path.getsize(sample) / 10_000
        write_csv(text, int((3e6 if ctx.quick else 1e9) / per_row))
    rows = "20,000,000 x 6" if not ctx.quick else "300,000 x 6"
    mb = os.path.getsize(text) / 1e6
    return [(f"{rows} (Parquet)", big), (f"CSV of {mb / 1000:.2f} GB" if mb >= 100 else f"CSV of {mb:.0f} MB", text)]


def goal(what, value, limit, unit="s"):
    return Check(what, f"{value:.3g} {unit}", f"{limit:g} {unit}", value <= limit)


def time1(ctx):
    path = ctx.path("ordinary.csv")
    write_csv(path, 2_000 if ctx.quick else 74_000)        # about 10 MB
    got = run_child("open", ctx.path("t1"), path)
    mb = os.path.getsize(path) / 1e6
    return [goal(f"the first picture ({mb:.1f} MB)", got["picture"], 2), goal("the line over it", got["line"], 5)]


def time2(ctx):
    checks = []
    for i, (name, path) in enumerate(big_files(ctx)):
        try:                                               # one file that cannot be opened leaves the other measured
            first = run_child("open", ctx.path(f"t2_{i}"), path)
            second = run_child("open", ctx.path(f"t2_{i}"), path)
        except RuntimeError as e:
            checks.append(Check(f"{name}: open", str(e), "15 s / 3 s", False))
            continue
        checks += [goal(f"{name}: first open", first["picture"], 15), goal(f"{name}: second open", second["picture"], 3),
                   Check(f"(said) {name}: the line over it, first / second; most memory in the first", f"{first['line']:.1f} / {second['line']:.1f} s; {first['peakMb'] / 1000:.1f} GB", "-", True)]
    return checks


def time3(ctx):
    checks = []
    for i, (name, path) in enumerate(big_files(ctx)):
        got = run_child("zoom", ctx.path(f"t2_{i}"), path, 40 if ctx.quick else 200)
        checks.append(goal(f"{name}: zoom and pan, 95 % of the answers (median {got['median'] * 1000:.0f} ms, slowest {got['max'] * 1000:.0f} ms)",
                           got["p95"] * 1000, 200, "ms"))
    return checks


def time4(ctx):
    big = big_files(ctx)[0][1]
    small = ctx.path("small.csv")
    write_csv(small, 2_000 if ctx.quick else 74_000, seed=5)
    got = run_child("hour", ctx.path("t4"), big, small, 8 if ctx.quick else 120)
    m, s = got["memory"], got["time"]
    said = f"{got['rounds']} files opened and closed, {got['answers']} zooms and pans"
    return [Check(f"memory, end against start ({said}): {m[0]:.0f} -> {m[1]:.0f} MB", f"{100 * (m[1] / m[0] - 1):+.0f} %", "+20 %", m[1] <= 1.2 * m[0]),
            Check(f"answer time (95th of a round), end against start: {s[0] * 1000:.0f} -> {s[1] * 1000:.0f} ms", f"{100 * (s[1] / s[0] - 1):+.0f} %", "+20 %",
                  s[1] <= 1.2 * s[0])]


# ------------------------------------------------------------------------------------------------- the list

# row -> (its name as ACCURACY.md writes it, the function). None: not built.
ROWS = {
    "1": ("Min, max, mean, RMS, std, count over a whole file and over a span", row1),
    "2": ("The same on the large file, with NaN gaps and an uneven clock", row2),
    "3": ("Values at the cursor; time between cursors", row3),
    "4": ("Derivative, integral of analytic signals (sine, polynomial, 1 kHz)", row4),
    "5": ("Spectrum: frequency and amplitude of planted tones, in noise", row5),
    "6": ("Filters: gain and phase at the cut-off", row6),
    "7": ("Step response numbers of a 2nd-order system", row7),
    "8": ("Delay between two recordings", row8),
    "9": ("Difference of two runs on different clocks (max, RMS)", row9),
    "10": ("Stretches of a condition: count, start, length", row10),
    "11": ("A one-sample spike in the large file", row11),
    "12": ("The line over a recording: planted faults / quiet recordings", row12),
    "13": ("*Which input did it*: one culprit of 14; two only together", row13),
    "14": ("*Where else*: 50 shapes planted in a wandering signal of 20 M samples, at the default strictness", row14),
    "15": ("Units converted, angles, quaternion to angles", row15),
    "16": ("*Why did this jump here?*: about the signal asked, and no other", row16),
    "T1": ("An ordinary file (up to 10 MB): the first picture / the line over it", time1),
    "T2": ("The large file, first open / second open", time2),
    "T3": ("Zoom and pan on the large file, 95 % of the answers", time3),
    "T4": ("An hour of zoom, pan, open and close: memory, and the answers' time at the end against the start", time4),
}


def run_row(ctx, key):
    """-> (verdict, checks, seconds). A row that cannot run is a failed row with the reason, never a skip."""
    fn = ROWS[key][1]
    if fn is None:
        return "NOT BUILT", [], 0.0
    started = time.time()
    try:
        checks = fn(ctx)
    except Exception as e:
        traceback.print_exc()
        checks = [Check("the row did not run", f"{type(e).__name__}: {e}", "-", False)]
    finally:
        if ctx._product is not None and key not in ("2", "11"):
            ctx.app.clear()
            ctx._large = None
    ok = all(c.ok for c in checks)
    verdict = ("goal met" if ok else "goal MISSED") if key.startswith("T") else ("pass" if ok else "MISS")
    return verdict, checks, time.time() - started


def lines_of(key, verdict, checks, seconds):
    out = [f"row {key}: {ROWS[key][0]} - {verdict}" + (f" ({seconds:.0f} s)" if seconds else "")]
    for c in checks:
        mark = "    " if c.ok else " !! "
        out.append(f"{mark}{c.what}: {c.measured}" + (f"   [limit {c.limit}]" if c.limit != "-" else ""))
        if c.example and not c.ok:
            out.append(f"       e.g. {c.example}")
    return out


def commit():
    def git(*args):
        return subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True).stdout.strip()
    dirty = [ln for ln in git("status", "--porcelain", "-uno").splitlines() if not ln.endswith("docs/dev/ACCURACY.md")]
    return git("rev-parse", "--short", "HEAD") + (" with changes not committed" if dirty else "")


def machine():
    try:
        gb = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1e9
        mem = f"{gb:.0f} GB"
    except (AttributeError, ValueError, OSError):
        mem = "memory unknown"
    load = f", load {os.getloadavg()[0]:.1f} at the start" if hasattr(os, "getloadavg") else ""
    return f"{os.cpu_count()} cores, {mem}, {platform.system()} {platform.machine()}, Python {platform.python_version()}{load}"


def markdown(results, header):
    cell = lambda s: str(s).replace("|", "\\|").replace("\n", " ")                  # noqa: E731
    out = [f"### {header}", "", "| Row | Measured | Limit | |", "|---|---|---|---|"]
    for key, (verdict, checks, _) in results.items():
        if not checks:
            out.append(f"| {key} | - | - | {verdict} |")
        for c in checks:
            out.append(f"| {key} | {cell(c.what)}: {cell(c.measured)} | {cell(c.limit)} | {'ok' if c.ok else '**MISS**'} |")
    misses = [(k, c) for k, (_, checks, _s) in results.items() for c in checks if not c.ok and c.example]
    if misses:
        out += ["", "What misses, the smallest example:", ""] + [f"- row {k}, {cell(c.what)}: {cell(c.example)}" for k, c in misses]
    return "\n".join(out) + "\n"


def write_results(text, path=DOC):
    with open(path, encoding="utf-8") as fh:
        doc = fh.read()
    head, mark, tail = doc.partition("\n## Results\n")
    if not mark:
        raise RuntimeError(f"{path} has no '## Results' section")
    tail = tail.replace("\nNone yet.\n", "")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(head + mark + tail.rstrip("\n") + ("\n\n" if tail.strip() else "\n") + text)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rows", help="row numbers with commas, e.g. 1,5,8,T2 (default: all)")
    ap.add_argument("--quick", action="store_true", help="small files")
    ap.add_argument("--write", action="store_true", help="add the results to docs/dev/ACCURACY.md")
    ap.add_argument("--child", help=argparse.SUPPRESS)
    ap.add_argument("--args", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.child:
        fn = {"open": child_open, "zoom": child_zoom, "hour": child_hour}[a.child]
        print(json.dumps(fn(*json.loads(a.args))))
        return 0
    keys = [k.strip().upper() for k in a.rows.split(",")] if a.rows else list(ROWS)
    unknown = [k for k in keys if k not in ROWS]
    if unknown:
        ap.error(f"no such row: {', '.join(unknown)} (rows: {', '.join(ROWS)})")
    header = (f"{datetime.date.today().isoformat()}, commit {commit()}, {machine()}" + (", --quick (small files)" if a.quick else "")
              + (f", rows {','.join(keys)}" if a.rows else ""))
    print(header, flush=True)
    results = {}
    with tempfile.TemporaryDirectory(prefix="sv-accuracy-", ignore_cleanup_errors=True) as work:
        ctx = Context(work, a.quick)
        for key in keys:
            results[key] = run_row(ctx, key)
            print("\n".join(lines_of(key, *results[key])), flush=True)
    if a.write:
        write_results(markdown(results, header))
        print("written to", os.path.relpath(DOC, ROOT))
    failed = [k for k, (v, _, _s) in results.items() if v in ("MISS", "NOT BUILT")]
    slow = [k for k, (v, _, _s) in results.items() if v == "goal MISSED"]
    if slow:
        print("time goals missed: " + ", ".join(slow))
    print("FAILED: rows " + ", ".join(failed) if failed else "no limit missed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
