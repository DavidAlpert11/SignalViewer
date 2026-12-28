"""26.U5: one rule for tolerances - the Compare panel and `signalviewer-cli compare` read the same file
and judge a signal the same way, so the GUI and CI give the same result.

The file (the format `cli compare --tolerances` has read since T58):
    {"default": {"abs": 0.5, "pct": 2, "time": 0.05, "outside_pct": 0.1},
     "signals": {"Speed": {"abs": 1}, "Gear": {"skip": true}, "ATT.Roll": {"as": "roll_deg"}}}
  abs          allowed |difference|, in the signal's unit
  pct          allowed difference in % of the baseline's value
  pct_range    allowed difference in % of how much the BASELINE moves around that moment (its range over a tenth of the
               comparison): narrow where it is quiet, wide where it swings - never of the run judged (CMP-1)
  time         seconds a run may be early or late (the baseline's band is its lowest / highest within +-time)
  outside_pct  share of samples (%) that may be outside and still pass (default 0: every sample)
  skip         leave the signal out of the judgement
  as           the other file's name for this signal (y in the simulation, pitch_deg in the measurement): Compare and
               cli compare pair them
  gain, offset the paired signal on the baseline's scale: other * gain + offset (Compare's *Pair signals*; M2)
Several limits: the widest of them. None is narrower than what two samples of the same thing differ by (4 x the noise of
the difference, 1.5 x the last written digit): a tolerance under that would judge the noise.
Three answers (`judge`): within, outside, and cannot tell - where data is missing for more than outside_pct allows.
A signal's entry is merged over the default. Keys are signal names, with or without their unit."""
from typing import Any, Dict, Optional, Sequence, Tuple

import numpy as np

from svcore import against_noise
from svcore.compare import compare
from svcore.naming import without_unit

NUMBERS = ("abs", "pct", "pct_range", "time", "outside_pct")


def _entry(v: Any, where: str) -> Dict[str, Any]:
    if v is None:
        return {}
    if not isinstance(v, dict):
        raise ValueError(f'{where}: expected {{"abs": .., "pct": ..}}, not {v!r}')
    out: Dict[str, Any] = {}
    for k, x in v.items():
        if k in NUMBERS:
            if x is None or x == "":
                continue
            try:
                f = float(x)
            except (TypeError, ValueError):
                f = float("nan")
            if k == "outside_pct" and not 0.0 <= f <= 100.0:
                raise ValueError(f"{where}: outside_pct is the share of samples allowed outside, from 0 to 100 (%), not {x!r}")
            if not f >= 0:
                raise ValueError(f"{where}: {k} is a number of 0 or more, not {x!r}")
            out[k] = f
        elif k == "skip":
            if x:
                out[k] = True
        else:
            out[k] = x                     # "as", and keys of later versions: kept as written
    return out


def parse(d: Any) -> Dict[str, Any]:
    """The tolerances as {"default": {...}, "signals": {name: {...}}}, checked; ValueError says what is wrong."""
    if d is None:
        return {"default": {}, "signals": {}}
    if not isinstance(d, dict):
        raise ValueError('expected {"default": {...}, "signals": {...}}')
    sigs = d.get("signals") or {}
    if not isinstance(sigs, dict):
        raise ValueError('"signals" is {"name": {"abs": ..}, ...}')
    return {"default": _entry(d.get("default"), "default"),
            "signals": {str(k): _entry(v, str(k)) for k, v in sigs.items()}}


def from_fields(abs_: Optional[float], pct: Optional[float], time: Optional[float]) -> Dict[str, Any]:
    """The tolerances of the older requests (one tolerance for every signal)."""
    return parse({"default": {"abs": abs_, "pct": pct, "time": time or None}})


def entry_key(tol: Dict[str, Any], name: str) -> Optional[str]:
    """The key of `name`'s own entry: the same name, else the same without its unit, else either in any case."""
    sigs = tol.get("signals") or {}
    if name in sigs:
        return name
    w = without_unit(name)
    for fold in (lambda s: s, str.casefold):
        hits = [k for k in sigs if fold(k) == fold(name) or fold(without_unit(k)) == fold(w)]
        if len(hits) == 1:
            return hits[0]
    return None


def for_signal(tol: Dict[str, Any], name: str, key: Optional[str] = None) -> Dict[str, Any]:
    """The default with the signal's own entry over it (`key`: the entry already resolved)."""
    k = key if key is not None else entry_key(tol, name)
    return {**(tol.get("default") or {}), **((tol.get("signals") or {}).get(k) or {} if k else {})}


def has_limit(t: Dict[str, Any]) -> bool:
    return any(t.get(k) not in (None, "") for k in ("abs", "pct", "pct_range")) or bool(t.get("time"))



def compared(series: Sequence[Tuple[str, np.ndarray, np.ndarray]], baseline: str, t: Dict[str, Any], alignment: str = "linear",
             name: str = "", files: Optional[Tuple[float, float]] = None, trace: int = 0,
             trace_of: Optional[Sequence[float]] = None) -> Dict[str, Any]:
    """`compare` of one signal judged by its tolerance `t`: the one way the Compare panel and `cli compare` do it. Each row
    has `within` ("pass" / "fail" / "unknown"; none without a limit), `pass` (true / false, none when it cannot be told) and
    `outsidePct`."""
    k = {} if t.get("skip") else {key: float(t[key]) for key in ("abs", "pct", "pct_range", "time") if t.get(key) not in (None, "")}
    r = compare(list(series), baseline, alignment, k.get("abs"), k.get("pct"), tol_time=k.get("time"), tol_range=k.get("pct_range"),
                floor=lambda a, b: against_noise.floor(a, b, name), files=files, trace=trace, trace_of=trace_of)
    for row in r["rows"]:
        if not row.get("valid"):
            continue
        ok, outside = judge(row, t)
        row.pop("pass", None)
        if outside is not None:
            row["outsidePct"], row["within"] = outside, "unknown" if ok is None else "pass" if ok else "fail"
            if ok is not None:
                row["pass"] = ok
    r["tol"] = t
    return r


def judge(row: Dict[str, Any], t: Dict[str, Any]) -> Tuple[Optional[bool], Optional[float]]:
    """(pass, % of samples outside) of one compared run (a row of svcore.compare.compare made with t's
    abs / pct / time): pass when every sample is within, or all but outside_pct % of them (T65).
    (None, None) without a limit or when the row has no verdict; (None, %) when it cannot be told (CMP-1): nothing
    outside in what there is, but data is missing for more of the time than outside_pct allows."""
    if t.get("skip") or not has_limit(t) or "pass" not in row or row.get("withinPct") is None:
        return None, None
    outside = 100.0 - float(row["withinPct"])
    allowed = float(t["outside_pct"]) if t.get("outside_pct") not in (None, "") else None
    if not row["pass"] and (allowed is None or outside > allowed + 1e-9):
        return False, outside
    lost = float(row.get("missingPct") or 0.0)
    if lost and lost + outside * (1.0 - lost / 100.0) > (allowed or 0.0) + 1e-9:
        return None, outside
    return True, outside
