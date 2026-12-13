"""Beyond holding or not: several goals at once (Pareto front, a weighted score), two parameters
together (a map). What to run next: svcore/next_sets.py (EV0g: one engine for a table and a study)."""
from typing import Dict, List, Optional

import numpy as np

from svcore.sweep.evaluate import Prepared, _agg, judge_op
from svcore.sweep.grid import Grid


# ----------------------------------------------------------------------------- several goals
def pareto_levels(m: np.ndarray, max_level: int = 10) -> np.ndarray:
    """Non-dominated sorting of the rows of m (bigger is better on every column): 1 = the Pareto front,
    2 = the front once the first is taken away, ... Two columns: a sort and a sweep per level
    (n log n); more: each row against the front found so far (rows sorted best-first). Rows past `max_level`
    fronts get max_level + 1 (deep levels say nothing more, and peeling them all is slow)."""
    n = len(m)
    level = np.zeros(n, dtype=int)
    left = np.arange(n)
    k = 1
    while len(left):
        if k > max_level:
            level[left] = max_level + 1
            break
        sub = m[left]
        if sub.shape[1] == 2:
            # by the first column (then the second) descending: a row is on the front when its second
            # is above every second seen so far (ties on both: both on the front)
            order = np.lexsort((-sub[:, 1], -sub[:, 0]))
            on = np.zeros(len(sub), bool)
            best = -np.inf
            prev = None
            for i in order:
                row = (sub[i, 0], sub[i, 1])
                if sub[i, 1] > best or row == prev:
                    on[i] = True
                    best = max(best, sub[i, 1])
                    prev = row
        else:
            # sorted best-first on every column: a row can only be dominated by one before it, and
            # whatever dominates it is dominated by (or is) a front row - so the front seen so far
            # is enough to compare with (n x front, not n x n)
            order = np.lexsort(tuple(-sub[:, j] for j in range(sub.shape[1] - 1, -1, -1)))
            on = np.zeros(len(sub), bool)
            front_rows = np.empty((0, sub.shape[1]))
            for i in order:
                x = sub[i]
                if len(front_rows) and np.any(np.all(front_rows >= x, axis=1) & np.any(front_rows > x, axis=1)):
                    continue
                on[i] = True
                front_rows = np.vstack([front_rows, x])
        level[left[on]] = k
        left = left[~on]
        k += 1
    return level


def objectives(p: Prepared, objs: List[Dict], holds: np.ndarray, only_holding: bool = True):
    """objs: [{column, direction, weight}]. Worst case of each per set. Returns (pareto 0/1, score
    0..1, Pareto level 1.., distance to the ideal 0..1 - NaN outside the pool). A set is on the front
    when no other set is at least as good on every objective and better on one. The score is the
    weighted mean of each objective scaled 0 (worst set) .. 1; the distance is from the point best on
    every objective, in the same scaled units (weighted), 0 = ideal; and the balanced choice (1 on
    the front's set closest to the ideal, every objective counted the same)."""
    n = p.n_sets
    if not objs:
        return None, None, None, None, None
    cols = []
    for o in objs:
        maximize = o.get("direction", "max") != "min"
        v = _agg(p, o["column"], judge_op(maximize, o.get("judge")))     # SX5: as the goal is judged
        cols.append(v if maximize else -v)                      # bigger is better for all
    m = np.vstack(cols).T
    pool = np.where((holds.astype(bool) if only_holding else np.ones(n, bool)) & np.all(np.isfinite(m), axis=1))[0]
    front = np.zeros(n)
    level = np.full(n, np.nan)
    score = np.full(n, np.nan)
    dist = np.full(n, np.nan)
    knee = np.zeros(n)
    if len(pool):
        sub = m[pool]
        lv = pareto_levels(sub)
        level[pool] = lv
        front[pool[lv == 1]] = 1
        lo, hi = np.nanmin(sub, axis=0), np.nanmax(sub, axis=0)
        span = np.where(hi > lo, hi - lo, 1.0)
        w = np.array([float(o.get("weight", 1) or 0) for o in objs])
        w = w / w.sum() if w.sum() > 0 else np.full(len(objs), 1 / len(objs))
        scaled = (sub - lo) / span
        score[pool] = scaled @ w
        dist[pool] = np.sqrt(((1 - scaled) ** 2) @ w)
        # the balanced choice: on the front, the closest to the ideal with every objective counted
        # the same (the weights rank; "balanced" means none favoured)
        if len(objs) >= 2:
            eq = np.sqrt(((1 - scaled) ** 2).mean(axis=1))
            on = np.where(lv == 1)[0]
            knee[pool[on[np.argmin(eq[on])]]] = 1
    return front, score, level, dist, knee


def best_set(rank: np.ndarray, holds: np.ndarray) -> Optional[int]:
    """The set ranked first, else the first that holds, else none."""
    if np.isfinite(rank).any():
        return int(np.nanargmin(rank))
    h = np.where(holds == 1)[0]
    return int(h[0]) if len(h) else None


def slice_mask(p: Prepared, base: int, free: List[str]) -> np.ndarray:
    """The sets equal to `base` on every parameter but those in `free`: a map's slice through it."""
    g = Grid(p)
    fixed = [j for j, c in enumerate(p.params) if c not in free]
    if not fixed:
        return np.ones(p.n_sets, bool)
    return np.all(g.idx[:, fixed] == g.idx[base, fixed], axis=1)


def pair_map(p: Prepared, x: str, y: str, value: np.ndarray, holds: np.ndarray, only: Optional[np.ndarray] = None) -> Dict:
    """Two parameters against each other: per pair of values, the share of sets that hold and the
    best `value` among those that hold (over every value of the other parameters, or only the sets
    in `only` - a slice)."""
    g = Grid(p)
    jx, jy = p.params.index(x), p.params.index(y)
    nx, ny = len(g.levels[jx]), len(g.levels[jy])
    share = np.full((ny, nx), np.nan); best = np.full((ny, nx), np.nan); count = np.zeros((ny, nx), int)
    for s in range(p.n_sets):
        if only is not None and not only[s]:
            continue
        a, b = g.idx[s, jx], g.idx[s, jy]
        count[b, a] += 1
        share[b, a] = (0 if np.isnan(share[b, a]) else share[b, a]) + holds[s]
        if holds[s] and np.isfinite(value[s]):
            best[b, a] = value[s] if np.isnan(best[b, a]) else max(best[b, a], value[s])
    with np.errstate(invalid="ignore"):
        share = share / np.where(count > 0, count, np.nan)
    tolist = lambda a: [[None if not np.isfinite(v) else float(v) for v in r] for r in a]
    lv = lambda j: [v.item() if hasattr(v, "item") else v for v in g.levels[j]]
    return {"x": x, "y": y, "xs": lv(jx), "ys": lv(jy), "share": tolist(share), "best": tolist(best), "count": count.tolist()}


def map_for(p: Prepared, a: Dict, q: Dict, x: str, y: str, rest: str = "all") -> Dict:
    """The map of two parameters for an answer, as the page and the report show it: per cell the
    share of sets that hold and the best goal among them (the smallest when minimizing; without a
    goal, none); `goal` / `direction` say which, `bestAt` the cell of the best set. rest "best": a slice through the best set - the other parameters at its values
    (`fixed`; None when no set holds, and then the map is over every value)."""
    d = a["data"]
    v = d["#goal"] if "#goal" in d else d["#holds"]
    mini = (q.get("goal") or {}).get("direction") == "min" and "#goal" in d
    only, fixed = None, None
    if rest == "best":
        b = best_set(d["#rank"], d["#holds"])
        if b is not None:
            from svcore.sweep.evaluate import _py
            only = slice_mask(p, b, [x, y])
            fixed = {c: _py(d[c][b]) for c in p.params if c not in (x, y)}
    m = pair_map(p, x, y, -v if mini else v, d["#holds"], only)       # pair_map keeps the largest
    if "#goal" not in d:
        m["best"] = [[None for _ in r] for r in m["best"]]                 # no goal: no number (it was the share, 1)
    elif mini:
        m["best"] = [[None if b is None else -b for b in r] for r in m["best"]]
    # where the best set is (rank 1), for its star on the map
    at = None
    b = best_set(d["#rank"], d["#holds"]) if "#goal" in d or np.isfinite(d["#rank"]).any() else None
    if b is not None:
        from svcore.sweep.evaluate import _py
        bx, by = _py(d[x][b]), _py(d[y][b])
        if bx in m["xs"] and by in m["ys"]:
            at = [m["xs"].index(bx), m["ys"].index(by)]
    return {**m, "rest": rest, "fixed": fixed, "goal": "#goal" in d, "direction": "min" if mini else "max", "bestAt": at}
