"""E1: a part of a recording as a new file - some signals, a time range or only where a condition holds,
as recorded or on one time base at a chosen rate. The plot's *Export CSV*, the *Export recording…* dialog
and `cli.py export` all write through here (one way to do it).

Resampling to a rate: values linearly, states (modes, gears, texts) held - the value in force, never
between two states - and, when the rate goes down, a zero-phase average first (anti-alias: a Gaussian, which
cannot overshoot - `_lowpass`) so a 400 Hz vibration does not come back as a slow wave at 10 Hz.

An angle that wraps (a heading in degrees: svcore/compare.py `angle_period`) is resampled the short way round, so
350 -> 10 never passes through 180, and keeps its range (0..360 or ±180).

Formats: .csv, .parquet (pyarrow), .mat (scipy) and .h5 (h5py) - the app's own readers' dependencies; every
file opens again in the app with the same names, values and state texts (W9): a name a format cannot hold (a
MATLAB variable is letters, digits and _; an HDF5 name cannot hold "/") is written in a form it can and the exact
name beside it, which the app's reader reverses; a state's texts go into the file (CSV: the texts themselves; the
others: the codes with their texts beside). Beside it, `<file>.export.json` says what was taken (source, signals,
time, rate)."""
import json
import os
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.analysis import align_to, hold_to
from svcore.compare import _unwrap, _wrap, angle_period
from svcore.atomic import atomic_path
from svcore.extras import missing

FORMATS = (".csv", ".parquet", ".mat", ".h5")
MAX_ROWS = 50_000_000          # a typo in the rate (1e6 Hz over an hour) is said, not written


class SubsetError(ValueError):
    """Something the user has to change (no signals, a rate too high, an unknown format)."""


@dataclass
class Column:
    name: str
    t: np.ndarray
    y: np.ndarray
    state: bool = False        # held when resampled, never filtered
    unit: str = ""
    labels: Optional[Dict[int, str]] = None     # a state's texts by code


@dataclass
class Subset:
    t: np.ndarray
    cols: Dict[str, np.ndarray]
    units: Dict[str, str] = field(default_factory=dict)
    segment: Optional[np.ndarray] = None       # the stretch each row belongs to (only-where-a-condition-holds)
    info: dict = field(default_factory=dict)   # what the sidecar says
    labels: Dict[str, Dict[int, str]] = field(default_factory=dict)   # a state's texts, by column


def _f64(a) -> np.ndarray:
    return np.asarray(a, dtype=np.float64)


def _rate(t: np.ndarray) -> float:
    d = np.diff(t[np.isfinite(t)])
    d = d[d > 0]
    return float(1.0 / np.median(d)) if len(d) else 0.0


SMOOTH = 0.39       # the anti-alias average's width, x the new sample period (its sigma)


def _lowpass(t: np.ndarray, y: np.ndarray, rate: float) -> np.ndarray:
    """y averaged (zero phase) for sampling at `rate` - only when its own rate is clearly higher. A Gaussian average:
    its weights are never negative, so it cannot ring or overshoot - every value written lies within what the
    recording held around that moment (a step 20 -> 150 stays within 20 .. 150; a sharp low-pass wrote 15.95 and
    157.82). Sigma = SMOOTH / rate: a tenth of the new rate keeps 97 % of its amplitude, half of it (where it would
    fold) 47 %, the new rate itself (folding onto a slow wave) 5 %."""
    fs = _rate(t)
    if fs <= rate * 1.25 or len(y) < 30 or not np.all(np.isfinite(y)):
        return y
    from scipy.ndimage import gaussian_filter1d
    y = np.asarray(y, dtype=np.float64)
    sigma = SMOOTH * fs / rate
    out = gaussian_filter1d(y, sigma, mode="nearest", truncate=4.0)
    # near either end the average is kept symmetric (a window as wide on both sides, cut to what is there), so a
    # ramp stays exactly a ramp up to its first and last sample - padding would bend it there
    h = min(int(np.ceil(4.0 * sigma)), len(y) // 2)
    for i in range(h):
        w = np.exp(-0.5 * (np.arange(-i, i + 1) / sigma) ** 2)
        w /= w.sum()
        out[i] = float(np.dot(w, y[:2 * i + 1]))
        out[-1 - i] = float(np.dot(w, y[len(y) - 1 - 2 * i:]))
    return out


def _merged(ranges: Sequence[Tuple[float, float]], margin: float, lo: float, hi: float) -> List[Tuple[float, float]]:
    out: List[Tuple[float, float]] = []
    for a, b in sorted((min(a, b) - margin, max(a, b) + margin) for a, b in ranges):
        a, b = max(a, lo), min(b, hi)
        if b < a:
            continue
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def build(cols: Sequence[Column], timing: str = "first", rate: Optional[float] = None,
          t0: Optional[float] = None, t1: Optional[float] = None,
          ranges: Optional[Sequence[Tuple[float, float]]] = None, margin: float = 0.0,
          antialias: bool = True, from_zero: bool = False, alignment: str = "linear") -> Subset:
    """The table to write. timing: "first" - the first signal's own samples (the plot's Export CSV);
    "fastest" - the samples of the signal with the most in the range (as recorded); "rate" - one time base
    at `rate` Hz. ranges: keep only these stretches (+ margin), each row numbered by its stretch."""
    if not cols:
        raise SubsetError("No signals to export - choose at least one.")
    starts = [float(c.t[0]) for c in cols if len(c.t)]
    ends = [float(c.t[-1]) for c in cols if len(c.t)]
    if not starts:
        raise SubsetError("The chosen signals have no samples.")
    lo = min(starts) if t0 is None else min(t0, t1 if t1 is not None else t0)
    hi = max(ends) if t1 is None else max(t1, t0 if t0 is not None else t1)
    spans = [(lo, hi)] if ranges is None else _merged(ranges, max(0.0, margin), lo, hi)
    if not spans:
        raise SubsetError("The condition does not hold anywhere in the chosen time.")

    base = cols[0]
    if timing == "rate":
        if not rate or rate <= 0:
            raise SubsetError("Write the rate in Hz (a number above 0).")
        n = sum(int((b - a) * rate) + 1 for a, b in spans)
        if n > MAX_ROWS:
            raise SubsetError(f"{rate:g} Hz gives {n:,} rows - more than {MAX_ROWS:,}. Lower the rate or the time.")
        parts = [a + np.arange(int(np.floor((b - a) * rate + 1e-9)) + 1) / rate for a, b in spans]
    else:
        if timing == "fastest":
            def inside(c):
                return int(np.searchsorted(c.t, hi, "right") - np.searchsorted(c.t, lo, "left"))
            base = max(cols, key=inside)
        tb = _f64(base.t)
        parts = [tb[np.searchsorted(tb, a, "left"):np.searchsorted(tb, b, "right")] for a, b in spans]
    t = np.concatenate(parts) if parts else np.zeros(0)
    segment = np.concatenate([np.full(len(p), k + 1.0) for k, p in enumerate(parts)]) if ranges is not None else None

    out: Dict[str, np.ndarray] = {}
    units: Dict[str, str] = {}
    labels: Dict[str, Dict[int, str]] = {}
    taken: set = set()
    for c in cols:
        name, k = c.name, 2
        while name in taken or name in ("Time", "Segment"):
            name = f"{c.name} ({k})"; k += 1
        taken.add(name)
        ts, ys = _f64(c.t), _f64(c.y)
        if c.state:
            out[name] = hold_to(t, ts, ys)
        elif timing != "rate" and c is base:
            out[name] = ys[np.searchsorted(ts, t)] if len(t) else np.zeros(0)   # its own samples, unchanged
        else:
            period = angle_period(_header(c.name, c.unit), [ys])
            if period:                                 # the short way round: unwrapped, then back into its range
                ys = _unwrap(ys, period)
            if timing == "rate" and antialias:
                ys = _lowpass(ts, ys, float(rate or 0))
            y = align_to(t, ts, ys, alignment)
            if period:
                lo0 = float(np.nanmin(c.y)) if np.isfinite(c.y).any() else 0.0
                y = np.mod(y, period) if lo0 >= 0 else _wrap(y, period)
            out[name] = y
        if c.unit:
            units[name] = c.unit
        if c.labels:
            labels[name] = {int(k): str(v) for k, v in c.labels.items()}
    shown_t = t - t[0] if from_zero and len(t) else t
    info = {"timing": timing, **({"rate": rate, "antialias": bool(antialias)} if timing == "rate" else {}),
            "from": lo, "to": hi, **({"stretches": [list(s) for s in spans], "margin": margin} if ranges is not None else {}),
            "timeFromZero": bool(from_zero), "rows": int(len(t))}
    return Subset(shown_t, out, units, segment, info, labels)


LABELS = "signalviewer_labels"     # a state's texts beside its codes (Parquet field metadata, HDF5 attribute): {code: text}
H5_NAME = "signalviewer_name"      # an HDF5 dataset's exact name when it holds what HDF5 cannot ("/")
MAT_NAMES = "signalviewer_export"  # a .mat's exact names and state texts: {"names": {variable: name}, "labels": {...}}


def _all_named(y: np.ndarray, lab: Dict[int, str]) -> bool:
    codes = np.unique(y[np.isfinite(y)])
    return bool(lab) and all(float(c).is_integer() and int(c) in lab for c in codes)


CSV_ROWS = 100_000


def _numbers(y: np.ndarray) -> List[str]:
    """Each value in the fewest digits that read back as the same number, a missing one empty. (A fixed number of digits is a fixed share of the value: ten of
    them wrote the same time on every row of a recording whose clock is the date in seconds, 1767139200.005.)"""
    y = np.asarray(y, dtype=np.float64)
    known = y[np.isfinite(y)]
    if len(known) == len(y) and (np.abs(y) < 2.0 ** 53).all() and (y == np.rint(y)).all():
        return [str(v) for v in y.astype(np.int64).tolist()]             # whole numbers: 3, not 3.0
    return ["" if v != v else repr(v).removesuffix(".0") for v in y.tolist()]


def _texts(y: np.ndarray, lab: Dict[int, str]) -> List[str]:
    """A state column as its texts (empty where there is no value), quoted where a text holds a comma or a quote."""
    def cell(x: str) -> str:
        return '"' + x.replace('"', '""') + '"' if ("," in x or '"' in x) else x
    shown = {c: cell(x) for c, x in lab.items()}
    return [shown[int(v)] if np.isfinite(v) else "" for v in y]


def _header(name: str, unit: str) -> str:
    return (f"{name} [{unit}]" if unit and "[" not in name else name).replace(",", " ")


def mat_name(name: str, taken: set) -> str:
    """A valid, unique MATLAB variable name for a signal ("ATT.Roll [deg]" -> "ATT_Roll_deg")."""
    v = re.sub(r"[^0-9A-Za-z_]+", "_", name).strip("_") or "signal"
    if not v[0].isalpha():
        v = "s_" + v
    v = v[:60]
    base, k = v, 2
    while v in taken:
        v = f"{base[:56]}_{k}"; k += 1
    taken.add(v)
    return v


def write(path: str, sub: Subset, meta: Optional[dict] = None, sidecar: bool = True) -> str:
    """Write the table as the path's extension says; returns the path. Written to a temporary file first,
    so a failed export never leaves half a file in place of a good one."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".hdf5":
        ext = ".h5"
    if ext not in FORMATS:
        raise SubsetError(f"Unknown format {ext or '(none)'} - use {', '.join(FORMATS)}.")
    names = list(sub.cols)
    extra = {"Segment": sub.segment} if sub.segment is not None else {}
    with atomic_path(path) as tmp:
        if ext == ".csv":
            header = ["Time"] + [_header(n, sub.units.get(n, "")) for n in names] + list(extra)
            texts = {n: lab for n, lab in sub.labels.items() if _all_named(sub.cols[n], lab)}
            sub.info.pop("statesAsCodes", None)
            if set(sub.labels) - set(texts):          # a code without a text: a CSV column is texts or numbers
                sub.info["statesAsCodes"] = sorted(set(sub.labels) - set(texts))
            with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
                f.write(",".join(header) + "\n")
                for a in range(0, len(sub.t), CSV_ROWS):          # (in blocks: the texts of a big recording at once are many times its numbers)
                    cols = [_numbers(v[a:a + CSV_ROWS]) if n not in texts else _texts(v[a:a + CSV_ROWS], texts[n])
                            for n, v in [("Time", sub.t), *sub.cols.items(), *extra.items()]]
                    f.writelines(",".join(row) + "\n" for row in zip(*cols))
        elif ext == ".parquet":
            try:
                import pyarrow as pa
                import pyarrow.parquet as pq
            except ImportError:
                raise SubsetError(missing("Writing Parquet", "parquet")) from None
            fields = [pa.field("Time", pa.float64())] + [
                pa.field(n, pa.float64(), metadata={**({"unit": sub.units[n]} if n in sub.units else {}),
                                                    **({LABELS: json.dumps(sub.labels[n])} if n in sub.labels else {})}
                         or None) for n in names
            ] + [pa.field(n, pa.float64()) for n in extra]
            table = pa.Table.from_arrays([pa.array(sub.t)] + [pa.array(v) for v in sub.cols.values()]
                                         + [pa.array(v) for v in extra.values()], schema=pa.schema(fields))
            pq.write_table(table, tmp)
        elif ext == ".mat":
            from scipy.io import savemat
            taken = {"Time", "Segment", MAT_NAMES}
            var = {n: mat_name(n, taken) for n in names}
            data: Dict[str, object] = {"Time": sub.t, **{var[n]: v for n, v in sub.cols.items()}, **extra}
            kept = {"names": {v: n for n, v in var.items() if v != n},
                    "labels": {var[n]: lab for n, lab in sub.labels.items()}}
            if kept["names"] or kept["labels"]:       # the exact names and the texts, which mat_loader reads back
                data[MAT_NAMES] = json.dumps(kept, ensure_ascii=False)
            with open(tmp, "wb") as f:
                savemat(f, data, do_compression=True)
        else:
            try:
                import h5py
            except ImportError:
                raise SubsetError(missing("Writing HDF5 (.h5)", "hdf5")) from None
            with h5py.File(tmp, "w") as f:
                f.create_dataset("Time", data=sub.t)
                made = {"Time"}
                for n, v in [*sub.cols.items(), *extra.items()]:
                    key, k = n.replace("/", "_"), 2                 # "/" would make a group: the exact name beside it
                    while key in made:
                        key, k = f"{n.replace('/', '_')}_{k}", k + 1
                    made.add(key)
                    d = f.create_dataset(key, data=v, compression="gzip")
                    if key != n:
                        d.attrs[H5_NAME] = n
                    if n in sub.units:
                        d.attrs["unit"] = sub.units[n]
                    if n in sub.labels:
                        d.attrs[LABELS] = json.dumps(sub.labels[n], ensure_ascii=False)
    if sidecar:
        side = {**(meta or {}), **sub.info, "signals": [{"name": n, **({"unit": sub.units[n]} if n in sub.units else {})} for n in names]}
        with open(os.path.splitext(path)[0] + ".export.json", "w", encoding="utf-8") as f:
            json.dump(side, f, indent=1, ensure_ascii=False)
    return path


def from_store(store, signals: Sequence[dict], where: str = "", margin: float = 0.0, **opts) -> Subset:
    """The table from the open files (the app's Store): signals [{id, label?, scale?, offset?, tOffset?,
    unit?}] as shown; `where` a condition (Investigate's language) in the first signal's run - only its
    stretches are kept. opts: build()'s timing, rate, t0, t1, antialias, from_zero, alignment."""
    cols: List[Column] = []
    for s in signals:
        t, y = store.signal(s["id"])
        t = _f64(t) + float(s.get("tOffset") or 0)
        scale, offset = float(s.get("scale", 1) or 1), float(s.get("offset", 0) or 0)
        y = _f64(y) * scale + offset
        same = scale == 1 and offset == 0                 # a state's texts name its codes as recorded
        cols.append(Column(str(s.get("label") or s["id"].split("/", 1)[-1]), t, y, bool(store.is_state(s["id"])),
                           str(s.get("unit") or ""), (store.labels(s["id"]) or None) if same else None))
    ranges = None
    if where.strip() and signals:
        rid = signals[0]["id"].split("/", 1)[0]
        got = store.evaluate_condition(where, run_ids=[rid]).get(rid) or {}
        if got.get("missing"):
            raise SubsetError(f"The condition reads signals this file does not have: {', '.join(got['missing'])}.")
        if got.get("error"):
            raise SubsetError(str(got["error"]))
        ranges = [tuple(iv) for iv in got.get("intervals") or []]
        if not ranges:
            raise SubsetError("The condition does not hold anywhere in this file.")
    sub = build(cols, ranges=ranges, margin=margin, **opts)
    if ranges is not None:
        sub.info["where"] = where
    return sub
