"""Nothing meets the limits: which combination is the closest to it - the one measure of the headline, of the list beside the picture, of the design
choices and of the report: how far each limit would have to move, over the limit itself, and of a combination the largest of them (the stretch of *What
it would take*, svcore/sweep/decision.py). Two that are as close: the better goal first."""
from typing import Any, Dict, List, Sequence

import numpy as np
import pandas as pd

from svcore.sweep.derived import hold_mask
from svcore.sweep.evaluate import Prepared, off_branch

SAME = 9                     # digits after the point: closer than this, two are as close


def shortfall(p: Prepared, q: Dict[str, Any], margins: Sequence[Any], complete: Any, judged: Any = None) -> np.ndarray:
    """Per combination how far it is from meeting every limit (0: it meets them); inf - not known: a result a limit reads is missing in one of its runs, or it
    did not run everywhere - how far it is there nobody knows. Where that is so of them all, by what did come back of those judged to fail.
    margins: per limit of the question, below 0 where it is broken; complete, judged: the answer's `#complete`, `#judged`."""
    out, lacks = np.zeros(p.n_sets), ~np.asarray(complete, bool)
    for c, m in zip(q.get("conditions") or [], margins):
        m, lim, col = np.asarray(m, float), c.get("value"), str(c.get("column"))
        size = abs(float(lim)) if isinstance(lim, (int, float)) and not isinstance(lim, bool) and lim else 1.0
        asked = ~off_branch(p, q, col)                       # (a design choice that never gives this result is not asked for it)
        out = np.maximum(out, np.where(asked, np.where(np.isfinite(m), np.maximum(-m, 0.0) / size, np.inf), 0.0))
        if col in p.df.columns and p.mc is None:
            none = ~np.isfinite(pd.to_numeric(p.df[col], errors="coerce").to_numpy(dtype=float))
            scope = hold_mask(p.df, c.get("where")) if c.get("mode") == "only" else None
            lacks[p.set_id[none if scope is None else none & scope]] |= asked[p.set_id[none if scope is None else none & scope]]
    whole = np.where(lacks, np.inf, out)
    if np.isfinite(whole).any() or judged is None:
        return whole
    return np.where(np.asarray(judged, bool), out, np.inf)


def nearest(short: np.ndarray, goal: Any = None, maximize: bool = False) -> List[int]:
    """The combinations from the closest on, without those whose distance is not known. goal: what each gives (None: no goal)."""
    y = np.zeros(len(short)) if goal is None else np.asarray(goal, float) * (-1.0 if maximize else 1.0)
    order = np.lexsort((np.arange(len(short)), np.where(np.isfinite(y), y, np.inf), np.round(short, SAME)))
    return [int(i) for i in order if np.isfinite(short[i])]
