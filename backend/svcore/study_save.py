"""The page's save of a study file (E2): merged over what is there, another study's rounds kept beside it, a new study
given folders of its own, and *Save as* taking the rounds along (svcore/study_move.py). Above svcore/study.py, so that
it may use what is built on it."""
from __future__ import annotations

import json
import os
from dataclasses import replace
from typing import Any, Dict, Optional

from svcore import launcher, loop, study_lock, study_merge, study_move, study_templates
from svcore import study as studies
from svcore.atomic import atomic_write, read_text


def save_edits(path: str, mine: Dict[str, Any], base: Optional[Dict[str, Any]], prefer: Optional[str] = None,
               was: str = "", rounds: str = "") -> Dict[str, Any]:
    """The page's save: its copy `mine`, edited from `base` (the file as the page read it), over the file as it is now.
    The file's rounds stay (only the engine writes rounds) and so does each setting changed outside; changed on both
    sides and no `prefer` ("mine" / "theirs"): nothing is written and `conflicts` names the keys. No base, or no file:
    written as it is (a new file, or another one the user chose to replace: one with rounds is kept beside it, `kept`).
    *Save as*: `was` the study's file until now, `rounds` what goes to the new place (svcore/study_move.py)."""
    target = os.path.abspath(path)
    plan = None
    if was and os.path.isfile(was) and os.path.normcase(os.path.abspath(was)) != os.path.normcase(target):
        mine, plan = study_move.plan(was, target, mine, rounds)
        study_move.check(plan)
    with study_lock.writing(target):
        mine = studies.portable(mine, target, base)
        base = studies.near_paths(base, target) if base is not None else None          # (compared as they are written)
        s = studies.loads(json.dumps(mine), target)
        try:
            now = read_text(target) if base is not None else None
            theirs = studies.near_paths(studies._plain(now), target) if now is not None else None
        except (OSError, ValueError):
            now = theirs = None
        if theirs is not None and base is not None:
            merged, conflicts = study_merge.merge(studies._plain(json.dumps(base)), studies.to_dict(s), theirs, prefer=prefer or "mine")
            if conflicts and prefer is None:
                return {"path": target, "saved": False, "conflicts": conflicts}
            s = studies.loads(json.dumps(merged), target)
            s.base = now
        kept = _keep_old(target, s) if base is None else None
        if kept:                                             # the folders are the old one's: the new one has its own from now
            s.path = target
            s = launcher.claimed(s)[0]
        if base is None and not kept:
            s = own_folders(s, target)
        if plan is not None:                                  # first the files: a study never points at what is not there
            study_move.carry_out(plan)
        studies.save(s)
        if plan is not None and plan.rounds == "take":
            launcher.mark_folders(s)
        return {"path": target, "saved": True, "conflicts": [], "study": studies.to_dict(s), **({"kept": kept} if kept else {})}


def own_folders(s: studies.Study, target: str) -> studies.Study:
    """A study with no round yet, reading where a new one does, about to be written beside another's rounds: it takes
    folders of its own, so it never counts them (A1; launcher.claimed, which a round's send asks too). Its rounds' folder alone:
    a results folder with files of somebody else's is said on Run, and another one taken as its first round is sent."""
    if s.history or not all(p == study_templates.NEW_PATHS.format(t.id) for t in s.tables for p in t.paths):
        return s
    s.path = target
    own = launcher.claimed(s)[0]
    return replace(s, next=own.next, tables=own.tables)


def _keep_old(target: str, new: studies.Study) -> Optional[str]:
    """Another study is about to be written over one that has rounds (a new one saved under its name): the old one is kept
    beside it - its rounds are days of runs, and nothing else knows them. Its new path, or None: nothing to keep."""
    try:
        text = read_text(target)
        rounds = json.loads(text).get("history") or []
    except (OSError, ValueError, AttributeError):
        return None
    mine = {(r.round, r.date) for r in new.history}
    if all((r.get("round"), r.get("date") or "") in mine for r in rounds):
        return None
    stem = target[: -len(studies.STUDY_SUFFIX)] if target.endswith(studies.STUDY_SUFFIX) else target
    n = 1
    while os.path.exists(to := f"{stem} (before{'' if n == 1 else f' {n}'}){studies.STUDY_SUFFIX}"):
        n += 1
    atomic_write(to, text, newline="\n")
    try:                                                     # its results stay its own: the new study takes other folders
        old = studies.load(to)
        launcher.folders_follow(old, target)
        loop.progress_follows(old, target)
    except Exception:                                        # noqa: BLE001 - a study too old or damaged to read: its file is kept all the same
        pass
    return to
