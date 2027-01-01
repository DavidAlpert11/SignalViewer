"""What to look at first in the answer of *Why did this jump here?* (svcore/jump_here.py): one sentence and at most LINES lines, by a rule that reads only
what the engine has said. Nothing is worked out here, and nothing is taken out of the answer: the lines are marked on the candidates themselves.

The rule, over those that moved BEFORE the jump or WITH it (never after, never one whose place cannot be told):
  1. moved before it, more often than chance;
  2. an event or a command: a state that changed, then a value that is set (written only when it changes, or standing still but for its steps);
  3. the rest.
Within each: the larger against its own scatter first (no scatter at all: the largest), then the nearer in time. Names are never looked at for the order.

One thing said twice stands as one line: of one record (the same file, the same name up to its last dot), one unit, one kind, in the very same moment.
Entries of the asked signal's own record (written with its jump) are that signal, said again: they are not ranked."""
import re
from typing import Any, Dict, List, Optional, Tuple

LINES = 3
_UNIT = re.compile(r"\s*\[([^\]]*)\]$")


def _record(sid: str) -> Optional[Tuple[str, str]]:
    """(file, record) a signal is written in - None: its name says of none, and it stands alone."""
    run, _, name = sid.partition("/")
    record, dot, _field = _UNIT.sub("", name).rpartition(".")
    return (run, record) if dot else None


def _same(x: Dict[str, Any]) -> Optional[tuple]:
    record, unit, c = _record(x["id"]), _UNIT.search(x["name"]), x["change"]
    return None if record is None else (record, unit.group(1) if unit else "", x["group"], c["kind"], c["t"], c["lo"], c["hi"])


def _tier(x: Dict[str, Any]) -> int:
    if x["group"] == "before" and x["count"]["more"]:
        return 1
    return 2 if x["change"]["kind"] == "state" or x["written"] or x["change"]["kind"] == "step" and x["scatter"] is None else 3


def _strength(x: Dict[str, Any]) -> tuple:
    tier = _tier(x)
    size = float("inf") if x["scatter"] is None else x["scatter"]
    return tier, tier == 2 and x["change"]["kind"] != "state", -size, abs(x["rel"])


def brief(answer: Dict[str, Any]) -> Dict[str, Any]:
    """Marks the candidates (line: 1 .. LINES, 0: folded; lead: the one its line is named by; tier) and returns what the first sentence says:
    {said: more / with / before / chance / nothing, name, s}."""
    everyone = [x for g in ("before", "with", "cannotTell", "after") for x in answer[g]]
    for x in everyone:
        x.update(line=0, lead=False, tier=0)
    jump, mine = answer["jump"], _record(answer["about"]["id"])

    def own(x: Dict[str, Any]) -> bool:
        return mine is not None and _record(x["id"]) == mine and jump["lo"] == jump["hi"] == x["change"]["lo"] == x["change"]["hi"]
    ranked = sorted((x for g in ("before", "with") for x in answer[g] if not own(x)), key=_strength)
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
    if not everyone:
        return {"said": "nothing", "name": None, "s": None}
    first = heads[0] if heads else None
    if first is None or first["tier"] == 3:              # (only by how large: nothing that says more than chance would)
        return {"said": "chance", "name": None, "s": None}
    said = "more" if first["tier"] == 1 else "with" if first["group"] == "with" else "before"
    return {"said": said, "name": first["name"], "s": abs(first["rel"])}
