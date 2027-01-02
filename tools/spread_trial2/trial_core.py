"""What the makers of the second trial's recordings share (docs/dev/reviews/2_0/spread_trial2.md): the noise switch, the
recording, the truth from the twins, the file, the questions. Nothing here asks the engine anything."""
import contextlib
import hashlib
import json
import os
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Tuple

import numpy as np

# ------------------------------------------------------------------ a generator's numpy, with the noise in our hand


class _Rng:
    """A seeded generator whose normal() draws are scaled: 0 gives the noise-free twin, and the stream is used up alike."""

    def __init__(self, seed: int, k: float):
        self._g, self._k = np.random.default_rng(seed), k

    def normal(self, loc=0.0, scale=1.0, size=None):
        return loc + self._k * (self._g.normal(loc, scale, size) - loc)

    def __getattr__(self, name):
        return getattr(self._g, name)


class NP:
    """numpy as a generator module sees it: its seeds moved by `off`, its noise by `k`; `over` replaces functions."""

    def __init__(self, k: float, off: int = 0, **over):
        class _Random:
            @staticmethod
            def default_rng(seed=0):
                return _Rng(seed + off, k)
        self.random = _Random
        self.__dict__.update(over)

    def __getattr__(self, name):
        return getattr(np, name)


@contextlib.contextmanager
def patched(module, **values):
    """A module's globals replaced for one run, then put back: the shipped generators are never changed."""
    old = {k: getattr(module, k) for k in values}
    try:
        for k, v in values.items():
            setattr(module, k, v)
        yield module
    finally:
        for k, v in old.items():
            setattr(module, k, v)


# ------------------------------------------------------------------ a recording

Group = Tuple[str, np.ndarray, Dict[str, np.ndarray]]          # (name; "" for the only one), its times, its signals


@dataclass
class Recipe:
    """One recording: `world(on, k)` simulates it with the events named in `on` and the noise times `k`."""
    name: str
    generator: str
    new: bool
    seed: int
    noise: float
    rates: str
    events: List[dict]                                         # {id, kind, at, what}
    world: Callable[[frozenset, float], List[Group]]
    drivers: Dict[str, str] = field(default_factory=dict)      # a signal's name without its group's -> what drives it

    def ids(self) -> frozenset:
        return frozenset(e["id"] for e in self.events)


def cut(t: np.ndarray, cols: Dict[str, np.ndarray], a: float, b: float, every: int = 1) -> Tuple[np.ndarray, Dict[str, np.ndarray]]:
    """The recorder started at a, stopped at b and kept each `every`-th sample."""
    i = np.flatnonzero((t >= a - 1e-9) & (t <= b + 1e-9))[::every]
    return t[i], {k: v[i] for k, v in cols.items()}


def flat(groups: List[Group]) -> Dict[str, Tuple[np.ndarray, np.ndarray]]:
    return {(f"{g}.{n}" if g else n): (t, np.asarray(y)) for g, t, cols in groups for n, y in cols.items()}


def _cell(v) -> str:
    if isinstance(v, str):
        return v
    return "" if np.isnan(v) else "%.7g" % v


def write_csv(path: str, groups: List[Group]) -> None:
    """One group: a `time` column. More: each group its own time column (`G.time`), the shorter ones ending in empty cells."""
    head, cols = [], []
    for g, t, sig in groups:
        head.append(f"{g}.time" if g else "time")
        cols.append(["%.10g" % round(float(x), 6) for x in t])
        for n, y in sig.items():
            head.append(f"{g}.{n}" if g else n)
            cols.append([_cell(v) for v in y])
    rows = max(map(len, cols))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(",".join(head) + "\n")
        for i in range(rows):
            f.write(",".join(c[i] if i < len(c) else "" for c in cols) + "\n")


# ------------------------------------------------------------------ the truth, from twins

def _differs(a: np.ndarray, b: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Where two noise-free runs differ by more than rounding, and by how much (a text: 1)."""
    n = min(len(a), len(b))                                   # a run that stops early: the part both have
    a, b = a[:n], b[:n]
    if a.dtype.kind in "US" or b.dtype.kind in "US":
        d = (a != b).astype(float)
        return np.flatnonzero(d), d
    a, b = a.astype(float), b.astype(float)
    d = np.where(np.isnan(a) & np.isnan(b), 0.0, np.abs(a - b))
    d = np.where(np.isnan(a) != np.isnan(b), np.inf, d)
    top = np.nanmax(np.abs(a)) if np.isfinite(a).any() else 0.0
    return np.flatnonzero(d > 1e-9 * max(1.0, top)), d


def _onset(t: np.ndarray, a: np.ndarray, b: np.ndarray, std: float) -> dict:
    at, d = _differs(a, b)
    if not len(at):
        return {"first_i": None, "first_t": None, "size": 0.0, "over_noise_t": None}
    size = d[np.isfinite(d)]
    seen = at[d[at] > std]                                    # the first sample that is further off than one noise
    return {"first_i": int(at[0]), "first_t": round(float(t[at[0]]), 6),
            "size": float("%.6g" % size.max()) if len(size) else None,
            "over_noise_t": round(float(t[seen[0]]), 6) if len(seen) else None}


def make(rec: Recipe) -> Tuple[List[Group], dict, Dict[str, np.ndarray]]:
    """The recording, its truth and the noise-free twins."""
    noisy = rec.world(rec.ids(), rec.noise)
    clean = flat(rec.world(rec.ids(), 0.0))
    none = flat(rec.world(frozenset(), 0.0))
    without = {e["id"]: flat(rec.world(rec.ids() - {e["id"]}, 0.0)) for e in rec.events}
    signals = {}
    for name, (t, y) in flat(noisy).items():
        c = clean[name][1]
        if y.dtype.kind in "US":
            std = 0.0
        else:
            e = y.astype(float) - c.astype(float)
            e = e[np.isfinite(e)]
            std = float(e.std()) if len(e) else 0.0
        short = name[len(name.split(".")[0]) + 1:] if name not in rec.drivers else name
        signals[name] = {"noise_std": float("%.6g" % std), "driven_by": rec.drivers.get(name, rec.drivers.get(short, "")),
                         **_onset(t, c, none[name][1], std),
                         "by_event": {k: v for k, v in ((i, _onset(t, c, w[name][1], std)) for i, w in without.items())
                                      if v["first_i"] is not None}}
        if not signals[name]["driven_by"]:
            raise ValueError(f"{rec.name}: nothing is written of what drives {name}")
    truth = {"recording": f"{rec.name}/recording.csv", "generator": rec.generator, "seed": rec.seed, "noise_times": rec.noise,
             "rates": rec.rates, "events": rec.events, "signals": signals}
    twins = {f"clean|{n}": y for n, (_t, y) in clean.items()}
    twins.update({f"time|{n}": t for n, (t, _y) in clean.items()})
    twins.update({f"without_{i}|{n}": y for i, w in without.items() for n, (_t, y) in w.items()})
    twins.update({f"without_all|{n}": y for n, (_t, y) in none.items()})
    return noisy, truth, twins


# ------------------------------------------------------------------ the questions, by the rule of the first trial

SIGNALS, SEEN, WIDEST = 3, .1, 1.0


def ask(path: str, rel: str) -> List[dict]:
    """Of one recording as the app opens it (tools/spread_trial.py): its signals in the order of the SHA-1 of
    `<path>/<signal>`, the first three with a jump one can see, pointed at the middle of its rise."""
    from svcore import csv_loader
    from svcore import jumps as J
    from svcore.analysis import is_discrete
    from svcore.units import turn
    with patched(csv_loader, CACHE_ENABLED=False), contextlib.redirect_stdout(None):
        run = csv_loader.load_csv(path, [path])
    out: List[dict] = []
    for name in sorted(run.signals, key=lambda n: hashlib.sha1(f"{rel}/{n}".encode()).hexdigest()):
        if len(out) == SIGNALS:
            break
        t, y = run.get_signal_data(name)
        u = run.signals[name].unit
        full = turn(u) if u else None
        try:
            g = J.find(t, y, is_discrete(y, name=name), WIDEST, full, bool(u) and full is None)
        except (KeyError, ValueError, TypeError):
            continue
        js = [x for x in map(g.fit, range(len(g))) if x and not x.slow]
        if not js:
            continue
        x = max(js, key=lambda j: abs(j.size))
        if abs(x.size) < SEEN * float(np.nanmax(g.y) - np.nanmin(g.y)):
            continue
        at, view = x.t + x.rise / 2, float(g.t[-1] - g.t[0]) / 10
        out.append({"recording": rel, "signal": name, "at": float(at), "view": view, "a": float(at - view / 30), "b": float(at + view / 30)})
    return out


def first_to_move(q: dict, truth: dict) -> str:
    """Of a question, for the count only (it goes into no question): was its signal the first that its event moved?
    "first" / "later" / "none" (no event has moved it by then). The event: the last to have moved it by the pointed time."""
    sig = truth["signals"][q["signal"]]
    near = [(v["first_t"], i) for i, v in sig["by_event"].items() if v["first_t"] <= q["b"]]
    if not near:
        return "none"
    t, event = max(near)
    lead = min(s["by_event"][event]["first_t"] for s in truth["signals"].values() if event in s["by_event"])
    return "later" if t > lead + 1e-9 else "first"


def sha(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def dump(path: str, value) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(value, f, indent=1)
        f.write("\n")


def folder(out: str, rec: Recipe) -> str:
    d = os.path.join(out, rec.name)
    os.makedirs(d, exist_ok=True)
    return d
