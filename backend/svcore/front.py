"""Several goals that are not one score (FIN-1 B4): the combinations none of which is better than another in everything - the front.

Every goal is smaller-is-better here, a column each. They are put side by side by the front's own range: 0 the best found of a goal,
1 the worst of it on the front. How good a front is, is one number: the part of the space of goals that it leaves behind (its volume)."""
from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

import numpy as np

from svcore.how_far import spread
from svcore.run_pool import halton
from svcore.sweeps_common import pareto_mask

LEAST = 0.1                     # a goal's range on the front is never less than so much of how it changes over the runs
BEYOND = 0.1                    # the best there may be is looked for so much further than the best found
GROWS = 0.01                    # rounds that add less than this part of the volume did not make the front grow
PLACES = 4096                   # the places a volume of three goals and more is counted in


def scaled(goals: np.ndarray, holds: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """(the goals on the front's scale, which are on the front). None holds: over all the runs, nobody on it."""
    known = np.isfinite(goals).all(axis=1)
    ok = holds & known
    on = np.zeros(len(goals), bool)
    at = np.flatnonzero(ok)
    on[at] = pareto_mask(goals[at])
    of = goals[on] if on.any() else goals[known]
    if not len(of):
        return goals, on
    low = of.min(axis=0)
    wide = np.array([spread(goals[ok if ok.any() else known, j]) for j in range(goals.shape[1])])
    return (goals - low) / np.maximum(np.ptp(of, axis=0), LEAST * wide), on


def volume(points: np.ndarray, corner: np.ndarray) -> float:
    """What the points leave behind them, up to the corner (every goal smaller is better): exact for two goals, counted in places for more."""
    p = points[(points < corner).all(axis=1)]
    if not len(p):
        return 0.0
    if p.shape[1] == 2:
        p = p[np.lexsort((p[:, 1], p[:, 0]))]
        low = np.minimum.accumulate(p[:, 1])
        return float(np.sum((np.append(p[1:, 0], corner[0]) - p[:, 0]) * (corner[1] - low)))
    p = p[pareto_mask(p)]
    base = p.min(axis=0)
    at = base + np.asarray(halton(PLACES, p.shape[1], 1), float) * (corner - base)
    under = np.zeros(len(at), bool)
    for x in p:
        under |= (at >= x).all(axis=1)
    return float(under.mean() * np.prod(corner - base))


def weights(k: int, m: int) -> np.ndarray:
    """The k-th way to weigh m goals, their sum 1: each next one far from those before it, all of them spread evenly."""
    root = 2.0
    for _ in range(40):
        root = (1 + root) ** (1 / m)                          # (two goals: the golden ratio)
    cut = np.sort((0.5 + (k + 1) * root ** -np.arange(1.0, m)) % 1.0)
    w = np.diff(np.concatenate([[0.0], cut, [1.0]]))
    return (w + 0.02) / (1 + 0.02 * m)


def growth(goals: np.ndarray, holds: np.ndarray, rounds: np.ndarray) -> Optional[Dict[str, Any]]:
    """{n: how many are on the front, grew: the last round that made it grow, by: what the rounds after that one added, a part of its
    volume}; None: nothing holds yet. By the front's scale of now, so the rounds are compared with one another."""
    g, on = scaled(goals, holds)
    if not on.any():
        return None
    corner, ok = np.full(g.shape[1], 1 + BEYOND), holds & np.isfinite(g).all(axis=1)
    last: Optional[int] = None                                # (a ready table's runs are of round 0)
    was = now = 0.0
    for r in np.unique(rounds[ok]):
        now = volume(g[ok & (rounds <= r)], corner)
        if last is None or now > was * (1 + GROWS):               # (against the front as it last grew: many small steps are a growth too)
            last, was = int(r), now
    return {"n": int(on.sum()), "grew": last, "by": round(now / was - 1, 4) if was > 0 else 0.0}
