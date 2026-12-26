"""Which of the open recordings are the same kind of thing - runs of one system, to be compared - and which hold different
things, each to be reported by itself. The test is the app's one test of "runs of one system" (svcore/investigate_runs.few_shared:
half the names of the smaller side in common; the Join question asks the same, recGroups.ts looksLikeRuns); nothing else decides."""
from typing import Dict, List, Sequence

import numpy as np


def alike(store, a: str, b: str) -> bool:
    from svcore.investigate_runs import few_shared, pair_names
    na, nb = (list(store.get(r).run.signals) for r in (a, b))
    both, apart = pair_names(na, nb)
    return bool(na) and bool(nb) and not few_shared(len(na), len(nb), len(both) + len(apart))


def kinds(store, rids: Sequence[str]) -> List[List[str]]:
    """The recordings in groups of one kind, in the order they were given; one group: all of them can be compared."""
    out: List[List[str]] = []
    for r in rids:
        mine = next((g for g in out if any(alike(store, x, r) for x in g)), None)
        if mine is None:
            out.append([r])
        else:
            mine.append(r)
    return out


FAR = 20.0                  # times the size of the larger: two tracks this far apart are two dots on one map
FAR_M = 50e3                # ... and never under this (m)


def places(tracks: Dict[str, Dict[str, np.ndarray]]) -> List[List[str]]:
    """The tracks (lat, lon by a key) in groups that are seen on one map; the groups are too far apart for one."""
    from svcore.reportparts import distance_m
    mid, size = {}, {}
    for k, tr in tracks.items():
        la, lo = (np.asarray(tr[q], dtype=np.float64) for q in ("lat", "lon"))
        ok = np.isfinite(la) & np.isfinite(lo)
        if not ok.any():
            continue
        mid[k] = (float(np.median(la[ok])), float(np.median(lo[ok])))
        size[k] = float(np.max(distance_m(*mid[k], la[ok], lo[ok])))
    out: List[List[str]] = []
    for k in mid:
        near = lambda x: float(distance_m(*mid[x], np.array([mid[k][0]]), np.array([mid[k][1]]))[0]) <= max(FAR_M, FAR * max(size[x], size[k]))      # noqa: E731,B023
        mine = next((g for g in out if any(near(x) for x in g)), None)
        if mine is None:
            out.append([k])
        else:
            mine.append(k)
    return out
