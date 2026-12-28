"""T2, T3: the combinations typed in Columns that no round was sent for yet, and the round that runs them - *All that are left*
(`next.strategy` left). The best may be among them, so they are offered before a closer look around the best so far; after one,
beside it. Once the last ones are sent the study goes back to the way it had.
Too many for one press (more than MOST runs, or longer than the hours the user said, `next.stop.hours`): the next spread of
them, of the last spread's size, and what is left in all is said beside it."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from svcore import run_pool
from svcore import study as studies

MOST = 20_000                    # runs one press sends at most
BEFORE = "strategy_before"       # `next`: the way the study had before `left`
SPREAD = 50                      # combinations of a spread, when no round was one


def _pick(r: studies.Round) -> Dict[str, Any]:
    p = r.extra.get("pick")
    return p if isinstance(p, dict) else {}


def closer_last(s: studies.Study) -> bool:
    """The last round looked closer (around one combination, or near the best few): what is left is then the second offer."""
    return bool(s.history) and s.history[-1].extra.get("strategy") == "near"


def choose(nx: Dict[str, Any], way: str) -> None:
    """How the next round is chosen, into the study's `next` (near: nothing written). `left` remembers the way before it."""
    was = nx.get("strategy")
    if way != "left":
        nx.pop(BEFORE, None)
    elif was and was not in ("left", "near"):
        nx[BEFORE] = was
    if way == "near":
        nx.pop("strategy", None)
    else:
        nx["strategy"] = way


def done(s: studies.Study) -> bool:
    """The last ones were sent: the study goes back to the way it had before, or near the best."""
    if s.next.extra.get("strategy") != "left":
        return False
    now = left(s)
    if now is None or now["sets"]:
        return False
    choose(s.next.extra, str(s.next.extra.get(BEFORE) or "near"))
    return True


def _seconds(s: studies.Study, runs: int) -> Optional[float]:
    from svcore.launch import pace
    try:
        return (pace.estimate(s, runs) or {}).get("left_s")
    except (OSError, ValueError):
        return None


def left(s: studies.Study) -> Optional[Dict[str, Any]]:
    """{sets, runs, seconds, all, rest: {sets, runs, seconds}}: what *All that are left* sends now, whether that is all of them,
    and all of them. sets 0: every typed combination was sent. seconds None: no time is known yet. None: there is no count - a
    range with no step, design choices (each branch has its own), nothing typed."""
    from svcore import branches
    if branches.tree(s) is not None:
        return None
    try:
        pool = run_pool.of_study(s)
        n = None if pool.continuous else pool.count()["remaining"]
    except run_pool.PoolError:
        return None
    if n is None:
        return None
    per = max(1, pool.combos)
    rest = {"sets": n, "runs": n * per, "seconds": _seconds(s, n * per) if n else None}
    stop = s.next.extra.get("stop")
    hours = stop.get("hours") if isinstance(stop, dict) else None
    long = isinstance(hours, (int, float)) and not isinstance(hours, bool) and hours > 0 and (rest["seconds"] or 0) > hours * 3600
    if rest["runs"] <= MOST and not long:
        return {**rest, "all": True, "rest": rest}
    size = next((x for r in reversed(s.history) if _pick(r).get("how") == "spread" and isinstance(x := _pick(r).get("n"), int) and x > 0), SPREAD)
    k = max(1, min(size, n, MOST // per))
    return {"sets": k, "runs": k * per, "seconds": _seconds(s, k * per), "all": k == n, "rest": rest}


def sets(s: studies.Study, names: List[str]) -> Tuple[Any, Dict[str, Any]]:
    """The round's combinations, and what its record says of them."""
    now = left(s)
    pool = run_pool.of_study(s)
    if now is None and pool.continuous:
        raise run_pool.PoolError(f"{', '.join(pool.continuous)} has a range with no step: there is no list of what is left. Give it a step (start:step:end).")
    if now is None or now["all"]:
        # K7: those a round not counted ran are in the list too, marked and not sent by themselves (svcore/ran_before.py)
        pool.taken = run_pool.taken_sets(s, names, sorted(studies.round_choice(s, "not_counted")))
        return pool.pick("all")["sets"][names], {"strategy": "left", "all": True}
    return pool.pick("spread", now["sets"])["sets"][names], {"strategy": "left", "all": False, "pick": {"how": "spread", "n": now["sets"]}}
