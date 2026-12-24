"""E2: a save never drops what another program wrote since the file was read.

Three copies of one study: `base` (the file as this program read it), `mine` (what it wants to save) and `theirs`
(the file now). A setting changed on one side is kept; changed on both to different values it is a conflict - the
page asks which. Compared key by key, tables by their id and shared parameters by their name; what belongs together
(a goal with its scales, a parameter's typed values with the numbers read from them) is taken whole, never half of each.

Rounds are written by the engine only: a page's save takes the file's (`rounds="file"`), an engine's save keeps both
sides' (`rounds="engine"`) and drops only the rounds it took out itself (Start over, a round made anew).

frontend/src/sweeps/studyMerge.ts is the same for the page, which must merge while the user types; both read
tests/fixtures/sweeps/study_merge.json.
"""
from __future__ import annotations

import copy
from typing import Any, Callable, Dict, List, Optional, Tuple

ROUND_CHOICES = ("not_counted", "by_number", "left_out", "gone_on_without")
EDITED = "edited_runs"           # RN-2: the user's changes to the round about to be sent - an edit of the page, not a round
_NONE: Any = type("Missing", (), {"__repr__": lambda s: "<none>", "__deepcopy__": lambda s, m: s, "__copy__": lambda s: s})()
KEYED = {"tables": "id", "ready_tables": "id", "recordings": "id", "shared": "name", "proposals": "run_id"}


def _goal(o: Any) -> Any:
    """What the user said of a goal: the scales the engine measured (lo, hi - and expr, made from them) are not an edit."""
    if isinstance(o, dict) and o.get("terms") and (not o.get("made") or o.get("made") == o.get("expr")):
        return [[t.get(k) for k in ("column", "direction", "weight", "expr")] for t in o["terms"] if isinstance(t, dict)]
    return o


def _stop(o: Any) -> Any:
    """`target_goal` is written by the engine for the target typed: not an edit."""
    return {k: v for k, v in o.items() if k != "target_goal"} if isinstance(o, dict) else o


def _whole(path: Tuple[str, ...]) -> Optional[Callable[[Any], Any]]:
    """The keys taken whole, with what counts as a change of them; None: merged key by key."""
    if len(path) == 3 and path[0] == "tables" and path[2] == "objective":
        return _goal
    if path == ("next", "stop"):
        return _stop
    if path in (("options",), ("table_doubles",), ("next", "around"), ("workspace",), ("next", EDITED), ("start", "pick"), ("next", "pick")) or (len(path) == 3 and path[:2] == ("search", "params")):
        return lambda v: v
    return None


def same(a: Any, b: Any) -> bool:
    """Equal as JSON (1 and 1.0 are; True and 1 are not; no key and a key with null are)."""
    if isinstance(a, dict) and isinstance(b, dict):
        return all(same(a.get(k), b.get(k)) for k in {**a, **b})
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if a is _NONE or b is _NONE:
        return (a is _NONE or a is None) and (b is _NONE or b is None)
    return a == b


def _by(key: str, v: Any) -> Optional[Dict[Any, Dict[str, Any]]]:
    if v is _NONE or v is None:
        return {}
    if not isinstance(v, list) or not all(isinstance(x, dict) and x.get(key) for x in v):
        return None
    out = {x[key]: x for x in v}
    return out if len(out) == len(v) else None


def _order(base: List[Any], mine: List[Any], theirs: List[Any]) -> List[Any]:
    """The order of the side that changed it, the other's new names after."""
    first, second = (theirs, mine) if [k for k in mine if k in base] == [k for k in base if k in mine] else (mine, theirs)
    return first + [k for k in second if k not in first]


class _Merge:
    def __init__(self, prefer: str):
        self.prefer = prefer
        self.conflicts: List[str] = []

    def value(self, b: Any, m: Any, t: Any, path: Tuple[str, ...]) -> Any:
        whole = _whole(path)
        eq = same if whole is None else (lambda x, y: same(whole(x), whole(y)))
        if same(m, t) or eq(m, b):
            return t
        if eq(t, b):
            return m
        if whole is None:
            if path[-1:] == ("column_order",) and isinstance(m, list) and isinstance(t, list):
                return m + [c for c in t if c not in m]
            if path == ("tables_not_counted",) and all(v is _NONE or v is None or isinstance(v, list) for v in (b, m, t)):
                had, my, their = [[] if v is _NONE or v is None else list(v) for v in (b, m, t)]       # table by table, as the rounds
                return [x for x in their if x not in had or x in my] + [x for x in my if x not in had and x not in their]
            key = KEYED.get(path[-1]) if path and (len(path) == 1 or path[-1] == "proposals") else None
            if key:
                B, M, T = _by(key, b), _by(key, m), _by(key, t)
                if B is not None and M is not None and T is not None:
                    out = self.keys(B, M, T, path, _order(list(B), list(M), list(T)))
                    return list(out.values())
            if isinstance(m, dict) and isinstance(t, dict):
                b = b if isinstance(b, dict) else {}
                return self.keys(b, m, t, path, list(t) + [k for k in m if k not in t])
        if path == ("next", EDITED) and (t is _NONE or t is None):
            return t                                            # its round was sent meanwhile: the changes were that round's only
        if path != ("workspace",):                              # the page's own view of the study: nothing to ask
            self.conflicts.append(".".join(map(str, path)))
        return m if self.prefer == "mine" else t

    def keys(self, b: Dict[Any, Any], m: Dict[Any, Any], t: Dict[Any, Any], path: Tuple[str, ...], order: List[Any]) -> Dict[Any, Any]:
        out: Dict[Any, Any] = {}
        for k in order:
            v = self.value(b.get(k, _NONE), m.get(k, _NONE), t.get(k, _NONE), (*path, k))
            if v is not _NONE:
                out[k] = v
        return out


def _rounds(M: _Merge, b: List[Any], m: List[Any], t: List[Any]) -> List[Any]:
    """An engine's save: both sides' rounds, but those one side took out."""
    B, X, T = ({r.get("round"): r for r in v or []} for v in (b, m, t))
    out = []
    for k in sorted({*X, *T}, key=lambda x: x or 0):
        if k in X and k in T:
            out.append(M.value(B.get(k, _NONE), X[k], T[k], ("history", str(k))) if k in B or same(X[k], T[k]) else X[k])
        elif k in X:
            if k not in B or not same(X[k], B[k]):
                out.append(X[k])
        elif k not in B:
            out.append(T[k])
    return out


def _choice(b: Any, m: Any, t: Any, rounds: set) -> List[int]:
    """A list of rounds, round by round: ticked or unticked on one side is kept; a round that is gone leaves the list."""
    B, X, T = ({int(k) for k in v if isinstance(k, (int, float)) and not isinstance(k, bool)} if isinstance(v, list) else set() for v in (b, m, t))
    return sorted(((T | (X - B)) - (B - X)) & rounds)


def merge(base: Dict[str, Any], mine: Dict[str, Any], theirs: Dict[str, Any], prefer: str = "mine",
          rounds: str = "file") -> Tuple[Dict[str, Any], List[str]]:
    """The study with both sides' changes, and the keys changed on both (dotted; for those `prefer` says whose value
    is in the result). The inputs are not changed."""
    M = _Merge(prefer)
    skip = ("history", *ROUND_CHOICES)
    b, m, t = ({k: v for k, v in d.items() if k not in skip} for d in (base, mine, theirs))
    out = M.keys(b, m, t, (), [k for k in theirs if k in t] + [k for k in m if k not in t])
    if rounds == "engine":
        E = _Merge("mine")                                  # a run's state is the engine's: nothing to ask
        hist: Any = _rounds(E, base.get("history") or [], mine.get("history") or [], theirs.get("history") or [])
    else:
        hist = theirs.get("history")
    if hist is not None:
        out["history"] = hist
    there = {r.get("round") for r in hist or []}
    for c in ROUND_CHOICES:
        v = _choice(base.get(c), mine.get(c), theirs.get(c), there)
        if v:
            out[c] = v
    return copy.deepcopy(out), M.conflicts
