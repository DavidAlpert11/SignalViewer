"""EV6: the next round bred by a genetic algorithm (numpy only), beside the next-sets engine (`next_sets.py`).

Genes are value indices on the envelope's grid - one per digit of the pool (`run_pool`: a parameter, or a linked
group moving together) - so every child is a set of the envelope. The parents are the sets run so far, ranked as
the table ranks them: sets that hold (by their score) before sets that fail (by how far they fail - the ranking's
`failed.by`, summed over the tables; a table not run counts as failing far). Each round:

    population   the best `population` sets so far are the parents (default: the round's size, `next.batch`)
    elite        the best `elite` of them each give one child by mutation alone (a step or two around the best)
    the rest     tournament of two -> uniform crossover -> mutation (each gene with probability `mutation`
                 moves 1-2 steps along its values)
    replaced     a child already tried, already bred this round, or refused by the conditions on the inputs is
                 bred again (more genes moved each try, and farther once the near values are all tried)

Seeded (`seed` + the round's number): the same study gives the same rounds. Several systems: genes are the shared
parameters; `loop.round_from_sets` expands each child to every table's scenarios.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np
import pandas as pd

from svcore import run_pool
from svcore import study as studies
from svcore import sweeps_common

DEFAULTS = {"mutation": 0.3, "elite": 2, "seed": 0}
FAR = 1e12                                    # how far a table that was not run (or gave no `by`) fails


def settings(s: studies.Study) -> Dict[str, Any]:
    """`next.genetic` (all optional): population (default next.batch), mutation (0..1), elite, seed."""
    g = s.next.extra.get("genetic")
    g = g if isinstance(g, dict) else {}
    want = max(1, int(s.next.batch))

    def num(k: str, d: float) -> float:
        try:
            return float(g[k]) if g.get(k) is not None else d
        except (TypeError, ValueError):
            return d
    return {"population": max(2, int(num("population", want))), "mutation": min(1.0, max(0.0, num("mutation", DEFAULTS["mutation"]))),
            "elite": max(0, int(num("elite", DEFAULTS["elite"]))), "seed": int(num("seed", DEFAULTS["seed"]))}


def _fitness(row: Dict[str, Any]) -> Tuple[int, float]:
    """Smaller is better: (0, rank) for a set that holds, (1, how far it fails) for one that does not."""
    if row.get("feasible") and row.get("rank") is not None:
        return 0, float(row["rank"])
    by = 0.0
    for p in row.get("tables", []):
        if p.get("status") == "pass":
            continue
        f = (p.get("failed") or {}).get("by")
        by += FAR if f is None else abs(float(f))
    return 1, by


def _digit_of(a: run_pool.Axis, v: Any) -> Optional[int]:
    vals = a.values
    if vals is None:
        return None
    if vals.dtype == object:
        hit = [i for i, x in enumerate(vals) if x == v or str(x) == str(v)]
        return hit[0] if hit else None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    i = int(np.abs(np.asarray(vals, float) - x).argmin())
    tol = 1e-6 * max(1.0, abs(x))
    return i if abs(float(vals[i]) - x) <= tol else None


def parents(pool: run_pool.Pool, rows: List[Dict[str, Any]]) -> Tuple[np.ndarray, List[Tuple[int, float]]]:
    """The ranked rows as genes (one value index per digit), best first; rows outside the envelope are left out."""
    genes: List[List[int]] = []
    fit: List[Tuple[int, float]] = []
    for r in rows:
        g: List[int] = []
        for axes in pool.digits:
            d = _digit_of(pool.axes[axes[0]], r["values"].get(pool.axes[axes[0]].name))
            if d is None:
                break
            g.append(d)
        else:
            genes.append(g)
            fit.append(_fitness(r))
    order = sorted(range(len(genes)), key=lambda i: fit[i])
    return np.array([genes[i] for i in order], dtype=np.int64).reshape(-1, len(pool.digits)), [fit[i] for i in order]


def breed(pool: run_pool.Pool, par: np.ndarray, want: int, cfg: Dict[str, Any], rng: np.random.Generator) -> pd.DataFrame:
    """`want` children of the parents (best first): new, held by the conditions, each a set of the envelope."""
    radix = np.array([int(r or 1) for r in pool.radix], dtype=np.int64)
    n, d = par.shape
    pop = par[:max(2, int(cfg["population"]))] if n else par
    m = len(pop)
    seen: Set[int] = set()
    out: List[np.ndarray] = []

    def mutate(g: np.ndarray, rate: float, reach: int = 2) -> np.ndarray:
        g = g.copy()
        hit: np.ndarray = np.asarray(rng.random(d) < rate)
        if not hit.any():
            hit[rng.integers(d)] = True                   # a child always moves at least one gene
        step = rng.integers(1, reach + 1, size=d) * rng.choice(np.array([-1, 1]), size=d)
        g[hit] = np.clip(g[hit] + step[hit], 0, radix[hit] - 1)
        return g

    def pick() -> np.ndarray:
        i, j = rng.integers(m, size=2)                     # tournament of two: the better (smaller index) wins
        return pop[min(i, j)]

    def keep(g: np.ndarray) -> bool:
        idx = int(pool.index_of(g[None, :])[0])
        if idx in seen:
            return False
        df = pool.values_of(g[None, :])
        if not (pool.holds(df)[0] and pool._fresh(df)[0]):
            return False
        seen.add(idx)
        out.append(g)
        return True

    if m == 0:
        return pd.DataFrame(columns=pool.names)
    for e in range(min(int(cfg["elite"]), m, want)):
        for t in range(20):
            if keep(mutate(pop[e], cfg["mutation"] * (1 + t / 4))):
                break
    tries = 0
    limit = 100 * want + 400
    while len(out) < want and tries < limit:
        a, b = pick(), pick()
        child = np.where(rng.random(d) < 0.5, a, b)
        # children already tried: bred again, more genes moved and, once the near ones are used up, farther
        rate = cfg["mutation"] * (1 + tries / max(1, want))
        keep(mutate(child, min(1.0, rate), 2 + tries // (2 * want + 10)))
        tries += 1
    if not out:
        return pd.DataFrame(columns=pool.names)
    return pool.values_of(np.array(out, dtype=np.int64))


def next_sets(s: studies.Study, k: int, names: List[str]) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """The genetic round: (the sets, the round's record). The envelope must have values (a step) on every
    parameter; with no ranked set yet, the first generation is a spread of the envelope."""
    pool = run_pool.of_study(s)
    if pool.continuous:
        raise run_pool.PoolError(f"The genetic algorithm walks the envelope's values: {', '.join(pool.continuous)} has a range "
                                 "with no step - give it one (start:step:end) or choose the next round another way.")
    cfg = settings(s)
    want = max(1, int(s.next.batch))
    try:
        rows = sweeps_common.rank(s)["rows"]
    except sweeps_common.StudyError:
        rows = []
    par, _ = parents(pool, rows)
    rng = np.random.default_rng([cfg["seed"], k])
    extra: Dict[str, Any] = {"strategy": "genetic", "genetic": dict(cfg), "parents": int(min(len(par), cfg["population"]))}
    if not len(par):
        sets = pool.pick("spread", want)["sets"]
        extra["first_generation"] = True
    else:
        sets = breed(pool, par, want, cfg, rng)
    return sets[names].reset_index(drop=True), extra
