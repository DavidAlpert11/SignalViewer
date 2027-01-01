"""The points read: has the best changed, does it only repeat itself, and the values by the names the user gave."""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional, Sequence

from svcore.atomic import atomic_write
from svcore import study as studies
from svcore.rounds import loop_state, loop_goal, loop_propose


def progress_follows(s: studies.Study, was: str) -> None:
    """A study kept under another name (launcher.folders_follow) takes its points along: a file of its own name, and none of
    them left under the name the new study has."""
    names = [os.path.basename(p)[:-len(studies.STUDY_SUFFIX)] for p in (was, s.path)]
    own, first = (os.path.join(s.folder, f"loop_progress_{names[0]}.json"), os.path.join(s.folder, loop_state.PROGRESS))
    at = own if os.path.isfile(own) else first
    pts = loop_goal._read_points(at)
    mine = [p for p in pts if p.get("study") in (None, os.path.basename(was))]
    if not mine:
        return
    atomic_write(os.path.join(s.folder, f"loop_progress_{names[1]}.json"), json.dumps([{**p, "study": os.path.basename(s.path)} for p in mine], indent=1))
    rest = [p for p in pts if p not in mine]
    if rest:
        atomic_write(at, json.dumps(rest, indent=1))
    else:
        os.unlink(at)


def mark(s: studies.Study, **flags: Any) -> None:
    pts = loop_goal.points(s)
    if pts:
        pts[-1].update(flags)
        atomic_write(loop_goal.progress_path(s), json.dumps(pts))


def converged(pts: List[Dict[str, Any]], s: Optional[studies.Study] = None) -> bool:
    """The best unchanged for two rounds after it was found (the proposer's own rule: no reference)."""
    pts = loop_propose.judged_points(pts, s)
    if len(pts) < 3:
        return False
    return pts[-3].get("values") is not None and still(pts, 2, s)


def still(pts: Sequence[Dict[str, Any]], n: int, s: Optional[studies.Study] = None) -> bool:
    """The last n rounds brought nothing better: the best is the same - of several goals that are not one score, their front did not grow
    (svcore/front.py; the one of it that has the star may well change)."""
    along = pts[-1].get("front")
    if along:
        return all(p["round"] > along["grew"] for p in pts[-n:])
    first, *more = (named_values(p.get("values"), s) for p in pts[-1 - n:])
    return all(x == first for x in more)


def named_values(values: Optional[Dict[str, Any]], s: Optional[studies.Study]) -> Optional[Dict[str, Any]]:
    """A point's best set under the study's names of now: a column renamed since (the table's `rename`, MS-1) is the
    same parameter - else the best "changed" at the rename."""
    if values is None or s is None:
        return values
    names = {own: name for t in s.tables for own, name in t.rename.items()}
    return {names.get(k, k): v for k, v in values.items()}


STOP_STATES = ("converged", "no_solution", "target", "max_rounds", "max_runs", "exhausted", "time", "stopped")
