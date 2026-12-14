"""
F3 - the parameters of a run, for every format, and two runs compared.

One source for "what was this run set to": the Log panel's Parameters, Compare's *two runs
compared* and Investigate's *Runs x conditions* all read it.

Where the values come from (the first that names a value wins, in this order):
  - ``log``:      a flight log's own parameters (ArduPilot PARM, MAVLink PARAM_VALUE, PX4) - the value
                  at the start of the log; the ones changed during it carry their changes;
  - ``file``:     settings the file states itself (MATLAB scalars, short texts, struct fields);
  - ``side``:     a side file of parameters (REV B1): ``<name>.params.json`` beside the recording
                  ({"mass": 2.4, "config": "B"}), else a ``params.csv`` in its folder - a column ``file`` (the
                  recording's name, with or without its extension) and a column per parameter;
  - ``constant``: signals that hold one value the whole run (a payload, a gain, a seed) - only for
                  files with a modest number of signals (a log's thousand would cost time and say little);
  - ``name``:     numbers in the file name (``mass2.4``, ``wind=8``, ``run_012``).
"""

import csv
import json
import math
import os
import re
from typing import Any, Dict, List, Optional, Union

import numpy as np

Value = Union[float, str]

_TOKEN = re.compile(r"^([A-Za-z][A-Za-z]*)[=]?(-?\d+(?:\.\d+)?)$")
_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


def name_numbers(path: str) -> Dict[str, float]:
    """Numbers in a file name: "mc_mass2.4_wind=8_run_012" -> mass 2.4, wind 8, run 12."""
    ps: Dict[str, float] = {}
    stem = os.path.splitext(os.path.basename(path))[0]
    parts = [x for x in re.split(r"[_\s-]+", stem) if x]
    for i, part in enumerate(parts):
        m = _TOKEN.match(part)
        # lecturer 3.8: a lone letter before a number ("s01_cohen", "t3") names a student, a test, a take - an id,
        # not a parameter; "k=3" says it is one
        if m and (len(m.group(1)) > 1 or "=" in part):
            ps[m.group(1)] = float(m.group(2))
        elif i + 1 < len(parts) and _NUMBER.fullmatch(parts[i + 1]) and part.isalpha() and len(part) > 1:
            ps[part] = float(parts[i + 1])
    return ps


SIDE_JSON, SIDE_CSV = ".params.json", "params.csv"


def _num(v: Any) -> Any:
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(float(v)) else None
    v = str(v).strip()
    if not v:
        return None
    try:
        return float(v)
    except ValueError:
        return v


_CSV_CACHE: Dict[str, Any] = {}


def side_params(path: str) -> Dict[str, Value]:
    """A recording's parameters from a side file (see the module's note); {} when there is none. A side file that
    cannot be read is said by an error that names it (a wrong file must not pass silently)."""
    if not path:
        return {}
    own = os.path.splitext(path)[0] + SIDE_JSON
    if os.path.isfile(own):
        try:
            with open(own, encoding="utf-8-sig") as f:
                d = json.load(f)
        except (OSError, ValueError) as e:
            raise ValueError(f"The parameters file {own} cannot be read ({e}) - a JSON object of names and values.") from None
        d = d.get("params", d) if isinstance(d, dict) else None
        if not isinstance(d, dict):
            raise ValueError(f"The parameters file {own} is not a JSON object of names and values ({{\"mass\": 2.4}}).")
        return {str(k): v for k, v in ((k, _num(v)) for k, v in d.items()) if v is not None}
    table = os.path.join(os.path.dirname(path), SIDE_CSV)
    if not os.path.isfile(table):
        return {}
    key = (table, os.path.getmtime(table))
    rows = _CSV_CACHE.get(table)
    if rows is None or rows[0] != key:
        try:
            with open(table, encoding="utf-8-sig", newline="") as f:
                got = list(csv.DictReader(f))
        except (OSError, csv.Error, UnicodeDecodeError) as e:
            raise ValueError(f"The parameters table {table} cannot be read ({e}).") from None
        by: Dict[str, Dict[str, Any]] = {}
        for r in got:
            name = next((v for k, v in r.items() if k and k.strip().lower() == "file"), None)
            if name:
                by[os.path.basename(name.strip()).lower()] = {k.strip(): _num(v) for k, v in r.items() if k and k.strip().lower() != "file"}
        rows = (key, by)
        _CSV_CACHE[table] = rows
    base = os.path.basename(path).lower()
    hit = rows[1].get(base) or rows[1].get(os.path.splitext(base)[0]) or {}
    return {k: v for k, v in hit.items() if v is not None}


def constant_signals(run, wide: int = 300) -> Dict[str, float]:
    """Signals that hold one value the whole run (only already-read signals of a modest file)."""
    ps: Dict[str, float] = {}
    if len(run.signals) > wide:
        return ps
    for name, sg in run.signals.items():
        if sg.labels or not getattr(sg, "loaded", True):
            continue
        y = np.asarray(sg.data, dtype=np.float64)
        y = y[np.isfinite(y)]
        if len(y) > 1 and float(y.min()) == float(y.max()):
            ps[name] = float(y[0])
    return ps


def parameters(run, wide: int = 300) -> List[Dict[str, Any]]:
    """Every parameter of a run: {name, value, source[, last, changes, default]}, sorted by name."""
    out: Dict[str, Dict[str, Any]] = {}
    fl = getattr(run, "_flightlog", None)
    if fl is not None:
        for nm, (_t0, v0, d) in getattr(fl, "param_first", {}).items():
            row: Dict[str, Any] = {"name": nm, "value": float(v0), "source": "log"}
            ch = fl.param_changes.get(nm) if getattr(fl, "param_changes", None) else None
            if ch:
                row["changes"] = [[float(t), float(v)] for t, v in ch]
                row["last"] = float(fl.params.get(nm, v0))
            if d is not None:
                row["default"] = float(d)
            out[nm] = row
    for nm, v in (getattr(run, "file_params", None) or {}).items():
        out.setdefault(nm, {"name": nm, "value": v, "source": "file"})
    try:
        side = side_params(getattr(run, "file_path", "") or "")
    except ValueError as e:                      # said in the parameters' list, the rest still read
        side = {"parameters file": str(e)}
    for nm, sv in side.items():
        out.setdefault(nm, {"name": nm, "value": sv, "source": "side"})
    for nm, fv in constant_signals(run, wide).items():
        out.setdefault(nm, {"name": nm, "value": fv, "source": "constant"})
    for nm, fv in name_numbers(getattr(run, "file_path", "") or "").items():
        out.setdefault(nm, {"name": nm, "value": fv, "source": "name"})
    return [out[k] for k in sorted(out, key=str.lower)]


def numeric(rows: List[Dict[str, Any]]) -> Dict[str, float]:
    """The numbers only (Runs x conditions draws them against each other)."""
    return {r["name"]: float(r["value"]) for r in rows if isinstance(r["value"], (int, float))}


def same(a: Optional[Value], b: Optional[Value], rel: float = 1e-6) -> bool:
    """Equal - numbers within a relative 1e-6 (a float32 parameter read twice is not "changed")."""
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(float(a), float(b), rel_tol=rel, abs_tol=1e-12)
    return a == b


def compare(a: List[Dict[str, Any]], b: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Two runs' parameters, differences only: {differ, onlyA, onlyB, same (a count)}. A parameter
    changed during either run differs when its start or its end differs."""
    da = {r["name"]: r for r in a}
    db = {r["name"]: r for r in b}
    differ, only_a, only_b, n_same = [], [], [], 0
    for nm in sorted(set(da) | set(db), key=str.lower):
        ra, rb = da.get(nm), db.get(nm)
        if ra is None:
            only_b.append(rb)
            continue
        if rb is None:
            only_a.append(ra)
            continue
        end_a, end_b = ra.get("last", ra["value"]), rb.get("last", rb["value"])
        if same(ra["value"], rb["value"]) and same(end_a, end_b):
            n_same += 1
            continue
        row: Dict[str, Any] = {"name": nm, "a": ra["value"], "b": rb["value"], "source": ra["source"]}
        if "last" in ra or "last" in rb:
            row["aLast"], row["bLast"] = end_a, end_b
        if isinstance(ra["value"], (int, float)) and isinstance(rb["value"], (int, float)):
            row["delta"] = float(rb["value"]) - float(ra["value"])
        differ.append(row)
    return {"differ": differ, "onlyA": only_a, "onlyB": only_b, "same": n_same}
