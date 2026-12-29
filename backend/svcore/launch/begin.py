"""Rounds that begin later (FIN-1 C2): at a time, or when another study ends. The study's manager is started at once and waits, with
the study's lock and no core, so it begins with the app closed too; `begin` in its line in the list says until when, or for whom.

    asked(study, {at: seconds since 1970} | {after: a study's id in the list})   -> what the manager is given; refused in words
    come(begin)                                                                  -> None: not yet; else {how}: how the other one ended
"""
from __future__ import annotations

import math
import os
import time
from typing import Any, Dict, List, Optional

from svcore import study_lock
from svcore.launch import jobs, outside, told

LOOK_S = 0.5
GONE_S = 30.0                    # its lock not there for so long, awake: the study was moved or deleted (sooner: a network drive on waking)
AHEAD_S = 366 * 86400.0


def _live() -> Dict[str, Dict[str, Any]]:
    return {e["id"]: e for e in jobs.entries() if not e.get("ended_at") and e.get("host") == study_lock.host()}


def asked(study_path: str, said: Dict[str, Any]) -> Dict[str, Any]:
    """Raises ValueError: a time that has passed, a study that does not run any more, two that would wait for each other."""
    at, after, now = said.get("at"), said.get("after"), outside.now()
    if (at is None) == (after is None):
        raise ValueError("Begin at a time, or after another study: one of the two.")
    if at is not None:
        if not isinstance(at, (int, float)) or isinstance(at, bool) or not math.isfinite(at):
            raise ValueError(f"{at!r} is not a time.")
        if at <= now:
            raise ValueError("That time has passed: choose a later one, or run now.")
        if at > now + AHEAD_S:
            raise ValueError("That is more than a year ahead: choose a sooner time.")
        return {"at": float(at), "asked": now}
    live, me = _live(), jobs.id_of(study_path)
    e = live.get(str(after))
    if e is None:
        raise ValueError("The study to wait for does not run any more: run now, or choose another one.")
    waits: Optional[str] = str(after)
    seen: List[str] = []
    while waits and waits not in seen:
        if waits == me:
            raise ValueError("The two studies would wait for each other, and neither would begin: run one of them now.")
        seen.append(waits)
        waits = ((live.get(waits) or {}).get("begin") or {}).get("after")
    # (named by its process too: the same study started again later is another run, not the one waited for)
    return {"after": e["id"], "pid": e.get("pid"), "born": e.get("born"), "boot": e.get("boot"), "name": e.get("name") or os.path.basename(e["study"]), "study": e["study"], "asked": now}


def come(begin: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """By the clock of the wall: one that slept through its time begins as it wakes."""
    if begin.get("at") is not None:
        return {} if outside.now() >= begin["at"] else None
    e = next((x for x in jobs.entries() if x["id"] == begin["after"]), None)
    if e is not None and e.get("pid") == begin.get("pid"):
        return {"how": e.get("how") or "done"} if e.get("ended_at") else None
    if jobs.alive(begin):                                  # (its study is free already, and how it ended is being written)
        return None
    # dismissed since, or started again: how it ended is in what ran; one taken back before it began left nothing
    ran = [x for x in told.history() if x.get("id") == begin["after"]]
    x = next((x for x in ran if x.get("pid") == begin.get("pid")), None) or next((x for x in ran if x["ended_at"] >= begin["asked"]), {"how": "stopped"})
    return {"how": x.get("how") or "done"}


def words(begin: Dict[str, Any], study_id: str) -> str:
    """Why a press is refused while the study waits."""
    until = f"until {time.strftime('%Y-%m-%d %H:%M', time.localtime(begin['at']))}" if begin.get("at") else f"for {begin.get('name')} to end"
    return (f"Not started: this study waits already {until}, and begins then by itself. Start it now or take it back: its line on the Runs page, or "
            f"study-running {study_id} --go-on / --stop-now.")
