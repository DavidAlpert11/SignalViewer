"""RES-1 C: what the search's own estimates (svcore/steer.py) say about a study, in numbers for the page: which parameters move
each limit, how well each estimate foretells a run it has not seen, and what one more run may still bring."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from svcore import branches, next_sets, steer
from svcore import study as studies

FEWEST = 8                    # fewer runs than this say nothing of what moves what
SHARE = 0.1                   # a parameter that moves a limit by less is not named


def about(s: studies.Study, names: List[str], ranked: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """{moves: [{limit, by: [{name, part}]}], foretold: [{of, share}], promise}; None: the app does not search this study, or too few runs."""
    if branches.tree(s) is not None or not s.search.params or not ranked.get("rows") or "away" not in ranked["rows"][0]:
        return None
    try:
        kn = next_sets.known_of(s, names, ranking=ranked)
        if len(kn.rows) < FEWEST:
            return None
        engine = steer.Steer(kn.space, kn.space.words, kn.runs)
        limits = [x["limit"] for x in ranked["limits"]]
        moves = [{"limit": name, "by": [{"name": n, "part": round(float(p), 2)} for p, n in sorted(zip(part, names), reverse=True)[:2] if p >= SHARE]}
                 for name, part in zip(limits, engine.moves()) if part is not None]
        foretold = [{"of": name, "share": round(share, 2)} for name, e in zip([*limits, "#goal"], [*engine.limits, engine.goal])
                    if e is not None and (share := e.foretells()) is not None]
        return {"moves": [m for m in moves if m["by"]], "foretold": foretold, "promise": round(engine.promise(), 5) if engine.any and engine.goal is not None else None}
    except (ValueError, KeyError, ArithmeticError):
        return None
