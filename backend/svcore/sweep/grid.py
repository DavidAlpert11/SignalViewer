"""The parameter grid: each set's place on every parameter (the index of its value among the
values that parameter takes), and its neighbours - the sets one step away on one numeric
parameter, the same on all the others. What "near", "edge" and "stable" mean everywhere else."""
import itertools
import math
from typing import Dict, List, Optional, Set, Tuple

import numpy as np
import pandas as pd

from svcore.sweep.evaluate import Prepared


class Grid:
    def __init__(self, p: Optional[Prepared], values: Optional[pd.DataFrame] = None):
        """From a table (Prepared), or from one row of values per set (the study's sets: svcore/next_sets.py)."""
        self.p = p
        if p is not None:
            vals = p.df[p.params].iloc[p.first_row].reset_index(drop=True)
        else:
            assert values is not None, "a Grid needs a table or the sets' values"
            vals = values.reset_index(drop=True)
        self.params: List[str] = [str(c) for c in vals.columns]
        self.values = vals                                   # one row per set
        self.numeric: List[bool] = []
        self.levels: List[np.ndarray] = []
        idx = np.zeros((len(vals), len(self.params)), dtype=np.int64)
        self._lines: Dict[int, Dict[Tuple, np.ndarray]] = {}
        for j, c in enumerate(self.params):
            col = vals[c]
            num = pd.api.types.is_numeric_dtype(col) and not pd.api.types.is_bool_dtype(col)
            self.numeric.append(bool(num))
            # a text column's empty cells (a design choice's "not applicable") as "": astype(str) may keep NaN (pandas'
            # string dtype), and sorting floats among strings fails (SX8)
            if num:
                key: np.ndarray = col.to_numpy(dtype=float)
                lv = np.unique(key)
            else:
                words = ["" if v is None or (isinstance(v, float) and v != v) else str(v) for v in col.tolist()]
                key = np.asarray(words, dtype=object)
                lv = np.asarray(sorted(set(words)), dtype=object)
            self.levels.append(lv)
            idx[:, j] = np.searchsorted(lv, key)
        self.idx = idx
        self.at: Dict[Tuple, int] = {tuple(r): i for i, r in enumerate(idx.tolist())}
        self._steps: Optional[List[Tuple[int, np.ndarray, np.ndarray]]] = None

    def steps(self) -> List[Tuple[int, np.ndarray, np.ndarray]]:
        """Per numeric parameter and direction: (parameter, the set one step that way or -1, whether that step is past
        the edge of the grid). Found once; stability() then works on whole arrays (a limit changed on a table of
        100 000 sets walked them one by one in Python every time)."""
        if self._steps is None:
            n, idx = len(self.idx), self.idx
            dims = [max(1, len(lv)) for lv in self.levels]
            fits = math.prod(dims) < 2 ** 62
            if fits and n:                               # each place on the grid as one number: found by bisection
                code = np.asarray(np.ravel_multi_index(tuple(idx.T), dims), dtype=np.int64)
                order = np.argsort(code, kind="stable")
                sorted_code = code[order]
                stride = np.cumprod([1] + dims[::-1])[::-1][1:]
            out = []
            for j, num in enumerate(self.numeric):
                if not num:
                    continue
                for d in (-1, 1):
                    k = idx[:, j] + d
                    edge = (k < 0) | (k >= len(self.levels[j]))
                    nxt = np.full(n, -1, dtype=np.int64)
                    inside = np.flatnonzero(~edge)
                    if fits and len(inside):
                        want = code[inside] + d * int(stride[j])
                        pos = np.minimum(np.searchsorted(sorted_code, want), n - 1)
                        hit = sorted_code[pos] == want
                        nxt[inside[hit]] = order[pos[hit]]
                    else:
                        for s in inside:
                            nb = list(idx[s]); nb[j] += d
                            nxt[s] = self.at.get(tuple(nb), -1)
                    out.append((j, nxt, edge))
            self._steps = out
        return self._steps

    def neighbours(self, s: int, only: Optional[Set[int]] = None) -> List[Tuple[int, int, int]]:
        """(set, parameter, step) one step away on one numeric parameter (of `only`, when given)."""
        out = []
        base = list(self.idx[s])
        for j, num in enumerate(self.numeric):
            if not num or (only is not None and j not in only):
                continue
            for step in (-1, 1):
                k = base[j] + step
                if 0 <= k < len(self.levels[j]):
                    nb = base.copy(); nb[j] = k
                    t = self.at.get(tuple(nb))
                    if t is not None:
                        out.append((t, j, step))
        return out

    def line_neighbours(self, s: int, only: Optional[Set[int]] = None) -> List[Tuple[int, int, int]]:
        """(set, parameter, side) - the nearest set on each side along one numeric parameter, the same on all
        the others. On a full grid the same as `neighbours`; on sets added round after round (not a grid any
        more) it still finds the closest value tried on that line."""
        out = []
        for j, num in enumerate(self.numeric):
            if not num or (only is not None and j not in only):
                continue
            if j not in self._lines:
                lines: Dict[Tuple, List[int]] = {}
                for t, r in enumerate(self.idx.tolist()):
                    lines.setdefault(tuple(r[:j] + r[j + 1:]), []).append(t)
                self._lines[j] = {k: np.array(sorted(v, key=lambda t: self.idx[t, j])) for k, v in lines.items()}
            r = self.idx[s].tolist()
            line = self._lines[j][tuple(r[:j] + r[j + 1:])]
            pos = int(np.flatnonzero(line == s)[0])
            if pos > 0:
                out.append((int(line[pos - 1]), j, -1))
            if pos < len(line) - 1:
                out.append((int(line[pos + 1]), j, 1))
        return out

    def params_of(self, s: int) -> Dict:
        from svcore.sweep.evaluate import _py
        return {c: _py(self.values[c].iloc[s]) for c in self.params}


def stability(g: Grid, holds: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Per set: the share of its neighbours that also hold, and how many steps it can move on every
    numeric parameter, either way, and still hold - the smallest over them: its tolerance (0: a step
    anywhere can break it; the edge of the grid counts as the end of what is known)."""
    n = len(g.values)
    h = np.asarray(holds, dtype=float)
    ok = h != 0
    total, count = np.zeros(n), np.zeros(n)
    tol = np.full(n, np.inf)
    for j, nxt, edge in g.steps():
        has = nxt >= 0
        to = np.where(has, nxt, 0)
        total += np.where(has, h[to], 0.0)
        count += has
        if len(g.levels[j]) < 2:
            continue
        # the run of holding sets that way: a set's is one more than its neighbour's when the neighbour holds
        run = np.zeros(n, dtype=np.int64)
        step_ok = has & ok[to]
        for _ in range(len(g.levels[j])):
            nxt_run = np.where(step_ok, run[to] + 1, 0)
            if np.array_equal(nxt_run, run):
                break
            run = nxt_run
        tol = np.where(~edge, np.minimum(tol, run), tol)
    with np.errstate(invalid="ignore", divide="ignore"):
        share = np.where(count > 0, total / np.maximum(count, 1), np.nan)
    tol = np.where(ok & np.isfinite(tol), tol, np.nan)
    return share, tol.astype(float)



# ----------------------------------------------------------------------------- robust to a parameter
def tolerance_levels(g: Grid, j: int, s: int, tol: Dict) -> List[int]:
    """The levels of numeric parameter j within the tolerance of set s's value: {"mode": "pct" |
    "abs" | "steps", "value": v}. Its own level always."""
    k = int(g.idx[s, j])
    lv = g.levels[j].astype(float)
    mode, v = tol.get("mode", "pct"), abs(float(tol.get("value", 0) or 0))
    if mode == "steps":
        n = int(round(v))
        return list(range(max(0, k - n), min(len(lv) - 1, k + n) + 1))
    x = lv[k]
    d = abs(x) * v / 100 if mode == "pct" else v
    return [i for i in range(len(lv)) if abs(lv[i] - x) <= d * (1 + 1e-9)]


def tolerance_band(g: Grid, j: int, s: int, tol: Dict) -> Tuple[float, float]:
    """The values at the ends of set s's tolerance on parameter j."""
    lv = g.levels[j].astype(float)
    k = int(g.idx[s, j])
    mode, v = tol.get("mode", "pct"), abs(float(tol.get("value", 0) or 0))
    if mode == "steps":
        n = int(round(v))
        return float(lv[max(0, k - n)]), float(lv[min(len(lv) - 1, k + n)])
    d = abs(lv[k]) * v / 100 if mode == "pct" else v
    return float(lv[k] - d), float(lv[k] + d)


def robustness(g: Grid, holds: np.ndarray, goal: Optional[np.ndarray], maximize: bool, robust: Dict[str, Dict]):
    """Per set, over the sets within the tolerance of each robust parameter (the others the same):
    whether all of them hold, the goal's worst case among them, and how many other sets that is (0:
    the tolerance falls between the grid's values - nothing measured, run the edges: next runs'
    'robust'). Only numeric parameters can have a tolerance."""
    p = g.p
    assert p is not None, "robustness is a table's (a Grid made from Prepared)"
    js = [p.params.index(c) for c in robust if c in p.params and g.numeric[p.params.index(c)]]
    n = p.n_sets
    rh = np.zeros(n); rg = np.full(n, np.nan); seen = np.zeros(n)
    for s in range(n):
        base = list(g.idx[s])
        choices = [tolerance_levels(g, j, s, robust[p.params[j]]) for j in js]
        ok, worst, count = bool(holds[s]), (goal[s] if goal is not None else np.nan), 0
        for combo in itertools.product(*choices):
            cur = base.copy()
            for j, k in zip(js, combo):
                cur[j] = k
            t = g.at.get(tuple(cur))
            if t is None or t == s:
                continue
            count += 1
            ok = ok and bool(holds[t])
            if goal is not None and np.isfinite(goal[t]):
                worst = goal[t] if not np.isfinite(worst) else (min(worst, goal[t]) if maximize else max(worst, goal[t]))
        rh[s] = float(ok); rg[s] = worst; seen[s] = count
    return rh, rg, seen
