"""SWP-1: what the rounds so far say of the limits - after every round: how many combinations meet all of them, how far the
nearest one is from each, whether it came nearer since the round before; and when a search that found nothing has nothing
more to learn (`stuck`). Read off the ranking (`sweeps_common.rank(detail=True)`), nothing is kept."""
from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Dict, List, Optional, Sequence

from svcore import how_far
from svcore import study as studies

NEARER = 0.01                   # the nearest has come nearer: by one part in a hundred at least
STUCK_ROUNDS = 6                # so many rounds with none nearer, and
STUCK_FROM = 8                  # so many rounds in all, and
STUCK_RUNS = 10                 # so many combinations for each parameter: no solution was found


def _num(x: Any) -> Optional[float]:
    return float(x) if x is not None and math.isfinite(x) else None


def nearest(rows: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The combination nearest to all the limits together (None: not one is known)."""
    known = [r for r in rows if _num(r["away"]["total"]) is not None]
    return min(known, key=lambda r: (not r["feasible"], r["away"]["total"])) if known else None


def _each(r: Dict[str, Any], limits: Sequence[Dict[str, Any]], many: bool) -> List[Dict[str, Any]]:
    a = r["away"]
    return [{"limit": x["limit"], **({"table": x["table"]} if many else {}), "by": _num(b), "far": _num(f), **({"flag": True} if x.get("flag") else {}), **({"in": w} if w else {})}
            for x, b, f, w in zip(limits, a["margins"], a["far"], a["where"])]


def of(ranked: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """{meets, sets, unknown, closest: {values, total, round, limits: [{limit, by, far, in}], blocks}, rounds: [{round, sets,
    meets, total, nearer}]}; None: the study has no limit. `by` is in the limit's own units (+ broken, - met); flag: the limit says only yes or no. `meets` and
    `total` of a round count all the rounds up to it; `nearer`: true / false against the round before, None for the first.
    blocks: the limit that keeps the closest one out - the farthest on its own scale."""
    rows, limits = ranked.get("rows") or [], ranked.get("limits") or []
    if not limits or not rows or "away" not in rows[0]:
        return None
    many = len({x["table"] for x in limits}) > 1
    rounds: List[Dict[str, Any]] = []
    meets, best = 0, None
    for k in sorted({r["away"]["round"] for r in rows}):
        mine = [r for r in rows if r["away"]["round"] == k]
        meets += sum(1 for r in mine if r["feasible"])
        got = nearest(mine)
        d = None if got is None else 0.0 if got["feasible"] else float(got["away"]["total"])
        was = best
        if d is not None and (best is None or d < best):
            best = d
        rounds.append({"round": k, "sets": len(mine), "meets": meets, "here": sum(1 for r in mine if r["feasible"]), "total": best,
                       "nearer": None if len(rounds) == 0 or best is None else was is None or best < was * (1 - NEARER)})
    top = nearest(rows)
    closest = None
    if top is not None:
        each = _each(top, limits, many)
        worst = max(range(len(each)), key=lambda i: each[i]["far"] or 0.0)
        closest = {"values": top["values"], "total": 0.0 if top["feasible"] else float(top["away"]["total"]), "round": top["away"]["round"], "limits": each,
                   "blocks": None if top["feasible"] or not each[worst]["far"] else worst}
    return {"meets": meets, "sets": len(rows), "unknown": sum(1 for r in rows if not r["feasible"] and _num(r["away"]["total"]) is None),
            "closest": closest, "rounds": rounds}


def lines(r: Optional[Dict[str, Any]]) -> List[str]:
    """The same in words, for the command line."""
    if r is None or not r["rounds"]:
        return []
    now, top = r["rounds"][-1], r["closest"]
    if r["meets"]:
        return [f"{r['meets']} of {r['sets']} combinations meet every limit ({now['here']} of them from round {now['round']})."]
    out = [f"None of {r['sets']} combinations meets every limit yet."]
    if top is not None:
        def each(x: Dict[str, Any]) -> str:
            return x["limit"] + ": " + ("not known" if x["by"] is None else "met" if not x["far"] else "not met" if x.get("flag")
                                        else "exactly at it" if x["far"] < 1e-6 else f"{abs(x['by']):.4g} over")
        out.append("The nearest (" + ", ".join(f"{k} {v:g}" if isinstance(v, (int, float)) else f"{k} {v}" for k, v in top["values"].items()) + "): "
                   + "; ".join(map(each, top["limits"])) + "."
                   + {None: "", True: " Nearer than the round before.", False: " No nearer than the round before."}[now["nearer"]])
        if top["blocks"] is not None and len(top["limits"]) > 1:
            out.append(f"What keeps it out most: {top['limits'][top['blocks']]['limit']}.")
    return out


def _asked(s: studies.Study) -> str:
    """What a search is after: the limits and the ranges. Another one of them: its rounds are counted anew."""
    d = studies.to_dict(s)
    return hashlib.sha1(json.dumps([[t.get("constraints") for t in d.get("tables", [])], d.get("search")], sort_keys=True, default=str).encode()).hexdigest()[:10]


def point(ranked: Dict[str, Any], s: Optional[studies.Study] = None) -> Dict[str, Any]:
    """What a round's progress point keeps of it."""
    r = of(ranked)
    asked = {"asked": _asked(s)} if s is not None else {}
    return asked if r is None else {"meets": r["meets"], "sets": r["sets"], "free": len((r["closest"] or {}).get("values") or ()),
                                    "away": None if r["closest"] is None else r["closest"]["total"], **asked}


def stuck(pts: Sequence[Dict[str, Any]]) -> bool:
    """Nothing meets the limits, and the nearest has not come nearer for STUCK_ROUNDS rounds: said as *no solution found*,
    never as converged. Pressed again, or with other limits or ranges, it goes on as many rounds more before it says so again."""
    since = max((i + 1 for i, p in enumerate(pts[:-1]) if p.get("stop") == "no_solution" or p.get("asked") != pts[-1].get("asked")), default=0)
    pts = pts[since:]
    if len(pts) < STUCK_FROM or any(p.get("meets") != 0 for p in pts):
        return False
    if pts[-1].get("sets") is not None and pts[-1]["sets"] < STUCK_RUNS * max(1, pts[-1].get("free") or 1):
        return False                         # (rounds of one or two: many rounds, hardly a look)
    pts = [p for p in pts if p.get("sets") is None or p["sets"] >= how_far.ENOUGH]       # the limits' scales are settled from then on
    if len(pts) <= STUCK_ROUNDS:
        return False
    d = [math.inf if p.get("away") is None else float(p["away"]) for p in pts]
    was = min(d[:-STUCK_ROUNDS])
    return not min(d) < was * (1 - NEARER) if math.isfinite(was) else not math.isfinite(min(d))
