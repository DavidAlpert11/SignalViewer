"""What to look at first in the answer of *Why did this jump here?* (svcore/jump_here.py): one sentence and at most LINES lines, by a rule that reads only
what the engine has said. Nothing is worked out here, and nothing is taken out of the answer: the lines are marked on the candidates themselves.

The rule:
  1. more often than chance, wherever it stands - before the jump, with it, not to be ordered, after it (in that order);
  then, over those that moved BEFORE the jump or WITH it:
  2. an event or a command: a state that changed, then a value that is set (written only when it changes, or standing still but for its steps);
  3. the rest.
Within each: the larger against its own scatter first (no scatter at all: the largest), then the nearer in time. Names are never looked at for the order.

An event or a command that surely moved before the jump and again, by more, in what may be its moment stands by the earlier move (`_before`): that it was before is known.

An event is *worth a look* only with one jump to judge by (and then it is said that it may be chance). With more jumps and no more than chance it is
told as a fact with its counts - with how many of them it changed, before how many more; with a cycle that repeats by itself, that it cannot be told
whether it says anything.

Where whether anything moved before the jump cannot be told (`untold`), the lines are the nearest of those that could not be ordered: the events and commands
first, then the same order as above; one that may be the asked signal itself, smoothed, after all the others. None of them is said to be before another or before
the jump. The asked signal itself, written twice, comes last of all, here as above: it says nothing of what moved it. One in another file is not among them: how far off it was is not known.

Only entries written only when they change, of one record (the same file, the same name up to its last dot), one unit and one kind, in the very same
moment, are one thing said twice and stand as one line; sampled signals stand each alone. Entries of the asked signal's own record (written with its
jump) are that signal, said again: they are not ranked."""
import re
from typing import Any, Dict, List, Optional, Tuple

LINES = 3
GROUPS = ("before", "with", "cannotTell", "after")
_UNIT = re.compile(r"\s*\[([^\]]*)\]$")


def _record(sid: str) -> Optional[Tuple[str, str]]:
    """(file, record) a signal is written in - None: its name says of none, and it stands alone."""
    run, _, name = sid.partition("/")
    record, dot, _field = _UNIT.sub("", name).rpartition(".")
    return (run, record) if dot else None


def _same(x: Dict[str, Any]) -> Optional[tuple]:
    record, unit, c = _record(x["id"]), _UNIT.search(x["name"]), x["change"]
    if record is None or not x["written"] or c["lo"] != c["hi"]:
        return None
    return record, unit.group(1) if unit else "", x["group"], c["kind"], c["t"]


def _tier(x: Dict[str, Any]) -> int:
    if x["count"]["more"]:
        return 1
    return 2 if x["change"]["kind"] == "state" or x["written"] or x["change"]["kind"] == "step" and x["scatter"] is None else 3


def _before(x: Dict[str, Any]) -> Optional[float]:
    """Seconds before the jump at which it surely moved, of one whose larger move cannot be ordered; None: it did not."""
    at = [-a["rel"] for a in x["also"] if a["group"] == "before"] if x["group"] == "cannotTell" and x["why"] != "clock" else []
    return min(at) if at else None


def _strength(x: Dict[str, Any]) -> tuple:
    tier = _tier(x)
    size = float("inf") if x["scatter"] is None else x["scatter"]
    return bool(x.get("itself")), tier, GROUPS.index(x["group"]) if tier == 1 else 0, tier == 2 and x["change"]["kind"] != "state", -size, abs(x["rel"])


def _untold(x: Dict[str, Any]) -> tuple:
    return bool(x.get("itself")), x["why"] == "smoothed", *_strength(x)


def _counts(c: Dict[str, Any]) -> Dict[str, int]:
    """same: with how many of the n jumps it changed; extra: before how many more; none: at how many neither."""
    same, either = c.get("same", 0), c.get("either", c["k"])
    return {"same": same, "extra": either - same, "none": c["n"] - either}


def _first(heads: List[Dict[str, Any]], answer: Dict[str, Any]) -> str:
    """The key of the first sentence."""
    first = heads[0] if heads else None
    if first and first["tier"] == 1:
        return {"before": "moreSeen" if first["count"].get("close") else "more", "with": "moreWith", "cannotTell": "moreUntold", "after": "moreAfter"}[first["group"]]
    if first and first["tier"] == 2:
        c, how = first["count"], "with" if first["group"] == "with" else "before"
        if c["n"] < 2:
            return how
        m = _counts(c)
        if c["steady"] or 2 * m["none"] >= c["n"]:                         # (half or more of them without it)
            return how + ("Steady" if c["steady"] else "Few")
        if how == "with":
            return "withManyMore" if m["extra"] else "withMany"
        return "beforeMany" if not m["same"] else "beforeSameMore" if m["extra"] else "beforeSame"
    # nothing to name: what is said must not say more than is known of those that could not be ordered, nor of those left out
    if first:
        return "chance"
    # (of one whose larger move may be in the jump's moment, a smaller one was surely before it: then something was)
    if answer["cannotTell"] and not any(a["group"] == "before" for x in answer["cannotTell"] if x["why"] != "clock" for a in x["also"]):
        return "untold"
    if any(answer[g] for g in GROUPS):
        return "chance"
    return "alone" if answer["busy"] or answer["madeFrom"] else "moving" if answer.get("moving") else "nothing"


def brief(answer: Dict[str, Any]) -> Dict[str, Any]:
    """Marks the candidates (line: 1 .. LINES, 0: folded; lead: the one its line is named by; tier) and returns what the first sentence says:
    {said, name, s: seconds from the jump, k, n: before k of its n jumps, same, extra, none: _counts} - all but `said` None when no signal is named."""
    everyone = [x for g in GROUPS for x in answer[g]]
    for x in everyone:
        x.update(line=0, lead=False, tier=0)
    jump, mine = answer["jump"], _record(answer["about"]["id"])

    def own(x: Dict[str, Any]) -> bool:
        return mine is not None and _record(x["id"]) == mine and jump["lo"] == jump["hi"] == x["change"]["lo"] == x["change"]["hi"]
    ranked = sorted((x for x in everyone if not own(x) and (x["count"]["more"] or x["group"] in ("before", "with") or _tier(x) == 2 and _before(x) is not None)), key=_strength)
    untold = [x for x in answer["cannotTell"] if not own(x) and x["why"] != "clock"]
    near = bool(untold) and all(x.get("itself") and not x["count"]["more"] for x in ranked)      # nothing else surely before it or with it: the nearest of what cannot be ordered
    if near:
        ranked = sorted([*ranked, *untold], key=_untold)
    lines: Dict[tuple, int] = {}
    heads: List[Dict[str, Any]] = []
    for x in ranked:
        key = _same(x) or (x["id"],)
        if key in lines:
            x.update(line=lines[key], tier=_tier(x))
        elif len(lines) < LINES:
            lines[key] = len(lines) + 1
            x.update(line=lines[key], lead=True, tier=_tier(x))
            heads.append(x)
    said = _first([] if near else heads, answer)
    if near or not heads or heads[0]["tier"] == 3:
        return {"said": said, "name": None, "s": None, "k": None, "n": None, "same": None, "extra": None, "none": None}
    first = heads[0]
    return {"said": said, "name": first["name"], "s": abs(first["rel"]) if _before(first) is None or first["tier"] == 1 else _before(first), "k": first["count"]["k"], "n": first["count"]["n"], **_counts(first["count"])}
