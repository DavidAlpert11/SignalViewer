"""SM-E17 (owner, 2026-12-22: "the goal, weights included, belongs with the columns - the proposal of the next run is
based on it"): several outputs to optimise, each with a weight, as ONE number per run - so the ranking, *near the best*,
the genetic algorithm, convergence and a program that only knows `objective.expr` all aim at the same thing.

In the study file: `objective: {expr, sense: "min", terms: [{column, direction, weight, lo, hi, expr?}], made}`. `expr` is
made from the terms: the sum of weight x the output scaled between lo (best) and hi (worst), 0 is the best on every one.
`made` is the expression as it was made: when `expr` was written by hand since, it is the goal and the terms are not.

`front: true` beside them (FIN-1 B4): not one best by the weights but the whole front - every combination that none is better than in
everything (svcore/front.py). The weights then only say which of the front has the star; an app that does not know the word goes by them.

lo / hi are measured once - over the runs that meet the limits - and kept: scaled again every round, the best score would
move by itself and the loop would never settle. Not measured yet (before round 1's results): filled for one ranking only."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from svcore import study as studies
from svcore.formula import readable, ref
from svcore.how_far import spread

Term = Dict[str, Any]


def terms(o: studies.Objective) -> List[Term]:
    """The weighted outputs of an objective; [] when it is one column or an expression written by hand."""
    t = o.extra.get("terms")
    if not isinstance(t, list) or len(t) < 2 or o.extra.get("made") != o.expr:
        return []
    return t if all(isinstance(x, dict) and x.get("column") for x in t) else []


def whole_front(o: studies.Objective) -> bool:
    """Several outputs to optimise, and what is looked for is their front, not the one best by the weights."""
    return o.extra.get("front") is True and bool(terms(o))


def front_of(s: studies.Study) -> bool:
    """The study looks for a whole front: only one of one table does. With several tables the word in the file is not gone by, anywhere -
    how their goals go together is the study's own choice (`combine`)."""
    return len(s.tables) == 1 and whole_front(s.tables[0].objective)


def scale_of(t: Term) -> Optional[Tuple[float, float]]:
    lo, hi = t.get("lo"), t.get("hi")
    if isinstance(lo, (int, float)) and isinstance(hi, (int, float)) and hi > lo:
        return float(lo), float(hi)
    return None


def shares(ts: Sequence[Term]) -> List[float]:
    """The weights as parts of 1 (none given, or all 0: the same for each)."""
    w = []
    for t in ts:
        v = t.get("weight", 1)
        w.append(max(0.0, float(v)) if isinstance(v, (int, float)) and np.isfinite(v) else 1.0)
    s = sum(w)
    return [x / s for x in w] if s > 0 else [1 / len(ts)] * len(ts) if ts else []


def expression(ts: Sequence[Term]) -> str:
    """The sum, minimised (frontend sweeps/objective.ts writes the same one)."""
    out = []
    for t, w in zip(ts, shares(ts)):
        x, sc = f"({t.get('expr') or ref(t['column'])})", scale_of(t)
        up = t.get("direction") == "max"
        if sc is None:
            out.append(f"{-w if up else w:.6g} * {x}")
        else:
            lo, hi = sc
            out.append(f"{w:.6g} * ({hi!r} - {x}) / {hi - lo!r}" if up else f"{w:.6g} * ({x} - {lo!r}) / {hi - lo!r}")
    return " + ".join(out)


ENOUGH = 8


def measure(values: np.ndarray, ok: np.ndarray) -> Tuple[float, float]:
    """An output's scale: its smallest and largest value over the runs that count (`ok`), else over every run - also while hardly any
    count and they are almost equal: that gave a scale of nothing, and it is kept for good."""
    v = np.asarray(values, dtype=float)
    ok = np.asarray(ok, bool) & np.isfinite(v)
    alike = 0 < ok.sum() < ENOUGH and np.ptp(v[ok]) < 0.25 * spread(v)
    for mask in (() if alike else (ok,)) + (np.ones(len(v), bool),):
        f = v[mask & np.isfinite(v)]
        if len(f) and f.max() > f.min():
            return float(f.min()), float(f.max())
    f = v[np.isfinite(v)]
    lo = float(f.min()) if len(f) else 0.0
    return lo, lo + 1.0


def filled(o: studies.Objective, df: pd.DataFrame, ok: np.ndarray, value: Any) -> studies.Objective:
    """The objective with every term's scale: the ones kept, the others measured on these runs. `value(df, expr)`
    evaluates a term."""
    ts = terms(o)
    if not ts or all(scale_of(t) for t in ts):
        return o
    out = []
    for t in ts:
        if scale_of(t) is None:
            lo, hi = measure(value(df, str(t.get("expr") or ref(t["column"]))), ok)
            t = {**t, "lo": lo, "hi": hi}
        out.append(t)
    e = expression(out)
    return studies.Objective(expr=e, sense="min", extra={**o.extra, "terms": out, "made": e})


def same(o: studies.Objective) -> Tuple[Any, ...]:
    """What two tables' objectives are compared by: the weighted outputs whatever their scales."""
    ts = terms(o)
    if ts:
        return tuple((str(t.get("expr") or t["column"]).replace(" ", ""), t.get("direction"), round(w, 9)) for t, w in zip(ts, shares(ts)))
    return o.expr.replace(" ", ""), o.sense


def describe(o: studies.Objective) -> List[Dict[str, Any]]:
    """The weighted outputs for a reader: each one's direction, its share of the score and its scale (None: not
    measured yet - the first results set it)."""
    ts = terms(o)
    return [{"column": t["column"], "direction": "max" if t.get("direction") == "max" else "min", "share": w, "scale": scale_of(t)}
            for t, w in zip(ts, shares(ts))]


def label(o: studies.Objective, front: bool = False) -> str:
    """The goal in words: `min energy`, or `min miss_m x2 + max margin x1` - what a score is of. front (`front_of` the study): what is
    looked for, `the front of min miss_m, max margin`."""
    ts = terms(o)
    if ts:
        return ("the front of " if front else "") + (", " if front else " + ").join(f"{'max' if t.get('direction') == 'max' else 'min'} {t['column']}" + ("" if front else f" x{t.get('weight', 1):g}") for t in ts)
    return f"{'min' if o.sense == 'min' else 'max'} {readable(o.expr)}" if o.expr else ""
