"""The curves of *Why did this jump here?* drawn out (docs/dev/briefs/LEAP.md, B): each row's signal round the jump, and round every other jump of the signal
asked about, laid on it by that jump's own time. Only the curves: when each began, and what may be said of it, is the answer's (svcore/jump_here.py).

Each piece is reduced to the smallest and the largest value of every pixel (svcore/decimate.py): no point is left out of the picture."""
from typing import Any, Dict, List, Sequence

import numpy as np

from svcore.decimate import decimate_for_view

MOST = 40               # other jumps laid behind: the nearest in order (the screen says how many of how many)


def _piece(t, y, at: float, a: float, b: float, px: int, held: bool) -> Dict[str, List[Any]]:
    """The signal over [at + a, at + b], with the sample before and the one after (the line reaches both edges), its time told from `at`."""
    i, j = max(0, int(np.searchsorted(t, at + a, "left")) - 1), min(len(t), int(np.searchsorted(t, at + b, "right")) + 1)
    x, v, _ = decimate_for_view(t[i:j], y[i:j], None, 2 * max(2, px), held)
    return {"t": [float(q) for q in np.asarray(x, dtype=np.float64) - at], "y": [float(q) if np.isfinite(q) else None for q in np.asarray(v, dtype=np.float64)]}


def nearest(others: Sequence[float], at: float) -> List[float]:
    """Of very many jumps, those nearest to this one in the recording; in the order of time."""
    return sorted(sorted(others, key=lambda x: abs(x - at))[:MOST])


def curves(src, ids: Sequence[str], at: float, others: Sequence[float], a: float, b: float, px: int) -> Dict[str, Any]:
    """{drawn: the other jumps laid behind, of: how many there are, rows: {id: {own, behind: [..]}}}. KeyError: a signal is not open."""
    drawn = nearest(others, at)
    rows = {}
    for i in ids:
        t, y = src.signal(i)
        t, held = np.asarray(t, dtype=np.float64), bool(src.discrete(i))
        rows[i] = {"own": _piece(t, y, at, a, b, px, held), "behind": [_piece(t, y, x, a, b, px, held) for x in drawn]}
    return {"drawn": drawn, "of": len(others), "rows": rows}
