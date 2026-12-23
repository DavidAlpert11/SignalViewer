"""Rule C2, how sure the best is: the sets beside it (one step away on one input; where the table is no grid, the closest
ones) with what they give, and how far the best is from each limit. Facts, no grade: the page says them in words."""
from __future__ import annotations

from typing import Any, Dict, List

import numpy as np

from svcore.sweep.evaluate import Prepared, _py, grid_of

CLOSEST = 6                                  # sets told where none is one step away


def _closest(p: Prepared, i: int) -> List[int]:
    """The nearest sets by the numeric inputs, each over its own span; the text inputs the same."""
    g = grid_of(p)
    far = np.zeros(p.n_sets)
    for j, c in enumerate(p.params):
        if g.numeric[j]:
            v = np.asarray(g.values[c], dtype=float)
            span = float(np.nanmax(v) - np.nanmin(v))
            if span > 0:
                far += np.nan_to_num(((v - v[i]) / span) ** 2, nan=np.inf)
        else:
            far[g.idx[:, j] != g.idx[i, j]] = np.inf
    far[i] = np.inf
    return [int(k) for k in np.argsort(far, kind="stable")[:CLOSEST] if np.isfinite(far[k])]


def sure(p: Prepared, a: Dict, q: Dict) -> Dict[str, Any]:
    """{best: {values, goal}, column, direction, how: steps | closest | none, beside: [{values, column?, goal, holds}],
    hold, limits: [{label, column, margin, pct}] (the closest limit first)}; best null: none is ranked."""
    d = a["data"]
    rank = d["#rank"]
    if not np.isfinite(rank).any():
        return {"best": None}
    i = int(np.nanargmin(rank))
    many = len(q.get("objectives") or []) >= 2 and "#score" in d
    v = d["#score"] if many else d["#goal"] if "#goal" in d else None
    g = grid_of(p)

    def one(k: int) -> Dict[str, Any]:
        return {"values": {c: _py(d[c][k]) for c in p.params}, "goal": None if v is None else _py(v[k]), "holds": bool(d["#holds"][k] == 1)}
    steps = g.line_neighbours(i)
    beside = [{**one(k), "column": p.params[j]} for k, j, _ in steps] if steps else [one(k) for k in _closest(p, i)]
    limits = []
    for n, c in enumerate(q.get("conditions") or []):
        m = d.get(f"#c{n}.margin")
        if m is None or not np.isfinite(m[i]) or c.get("in") is not None:
            continue
        lim = c.get("value")
        limits.append({"label": a["conditions"][n]["label"], "column": c.get("column"), "margin": _py(m[i]),
                       "pct": 100.0 * float(m[i]) / abs(float(lim)) if isinstance(lim, (int, float)) and lim else None})
    limits.sort(key=lambda x: x["pct"] if x["pct"] is not None else np.inf)
    goal = q.get("goal") or {}
    return {"best": one(i), "column": "#score" if many else goal.get("column"), "direction": "max" if many or goal.get("direction") != "min" else "min",
            "how": "steps" if steps else "closest" if beside else "none", "beside": beside, "hold": sum(x["holds"] for x in beside), "limits": limits}
