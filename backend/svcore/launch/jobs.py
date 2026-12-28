"""SWP-1: what runs in the background on this computer, and how its studies share the processor.

`<app folder>/running/<id>.json`, one per study, is written by the study's manager process (svcore/launch/manager.py): who and
since when, the round's counts (cheap to read: nobody works them out again), how it ended. An ended one stays until it has been
told once. `at_once` (null: by the rule - the study's `local_workers`), `cores_per_run`, `priority` and `paused` are what the user
says of it; `running_settings.json` beside the folder says how many cores of this computer are for runs.

How many runs a study may have going is asked before each run starts (`slot`), and answered by one pure function (`allot`):
runs that go on are never cut, a change is taken from the next run that starts."""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from contextlib import contextmanager
from typing import Any, Dict, Iterator, List, Optional

from svcore import study_lock
from svcore.atomic import atomic_write, read_text
from svcore.launch import basics

PRIORITIES = ("first", "normal", "free")
LOOK_S = 1.0                      # the list is read at most so often while runs wait for their turn
SEEN_EVERY_S = 30.0


def folder() -> str:
    return os.path.join(os.path.expanduser("~"), ".signalviewer", "running")


def id_of(study_path: str) -> str:
    return hashlib.sha1(os.path.normcase(os.path.abspath(study_path)).encode("utf-8")).hexdigest()[:12]


def _file(job: str) -> str:
    return os.path.join(folder(), f"{job}.json")


def read(job: str) -> Optional[Dict[str, Any]]:
    try:
        d = json.loads(read_text(_file(job)))
        return d if isinstance(d, dict) and d.get("id") == job else None
    except (OSError, ValueError):
        return None


def write(entry: Dict[str, Any]) -> None:
    try:
        os.makedirs(folder(), exist_ok=True)
        atomic_write(_file(entry["id"]), json.dumps(entry, default=str))
    except OSError:
        pass                                              # (a list that cannot be written never stops a run)


def remove(job: str) -> None:
    try:
        os.unlink(_file(job))
    except OSError:
        pass


def alive(e: Dict[str, Any]) -> bool:
    pid = int(e.get("pid") or 0)
    if not pid or not study_lock._pid_alive(pid):
        return False
    born = study_lock._born(pid)
    return not (born and e.get("born") and born != e["born"])


def entries() -> List[Dict[str, Any]]:
    """Every entry, the oldest first; one whose process is gone without saying how it ended is ended as `died`."""
    try:
        names = os.listdir(folder())
    except OSError:
        return []
    out = []
    for name in names:
        e = read(name[:-5]) if name.endswith(".json") else None
        if e is None:
            continue
        if not e.get("ended_at") and e.get("host") == study_lock.host() and not alive(e):
            e = read(e["id"]) or e                        # (it may have written its end as it left)
            if not e.get("ended_at"):
                e.update(ended_at=time.time(), how="died")
                write(e)
        out.append(e)
    return sorted(out, key=lambda e: e.get("began") or 0)


# ------------------------------------------------------------------ the computer's cores

def settings_file() -> str:
    return os.path.join(os.path.dirname(folder()), "running_settings.json")


def settings() -> Dict[str, Any]:
    """{cores: the computer's cores for runs; set: the user said how many}. Default: every core but one."""
    try:
        n = json.loads(read_text(settings_file())).get("cores")
    except (OSError, ValueError, AttributeError):
        n = None
    ok = isinstance(n, int) and not isinstance(n, bool) and n >= 1
    return {"cores": n if ok else basics.cores_default(), "set": ok}


def allot(studies_: List[Dict[str, Any]], cores: int) -> Dict[str, int]:
    """How many runs each study may have going now: {id: n}. studies_ (the oldest first): {id, most: its own number of runs at
    once (None: no number), per: cores one run takes (None: 1), left: runs it still has to do, priority, paused}. Whole runs are
    handed out while they fit in the cores: `first` takes what it needs, one study after the other; then the `normal` ones, a run
    at a time to the one with the fewest cores; then `free`, of what nobody else uses (it may be none). A `first` or `normal`
    study whose run is larger than what is left, and that has none, gets one all the same: it would otherwise never start on a
    small computer. A paused one starts nothing."""
    per = {x["id"]: max(1, int(x.get("per") or 1)) for x in studies_}
    need = {x["id"]: 0 if x.get("paused") else max(0, min(x["left"], x["most"] if x.get("most") else x["left"])) for x in studies_}
    got = dict.fromkeys(need, 0)
    free = max(0, cores)
    for priority in PRIORITIES:
        of = [x["id"] for x in studies_ if (x.get("priority") if x.get("priority") in PRIORITIES else "normal") == priority]
        for group in ([[i] for i in of] if priority == "first" else [of]):
            going = [i for i in group if need[i]]
            while going and free:
                i = min(going, key=lambda i: got[i] * per[i])
                if got[i] < need[i] and (per[i] <= free or not got[i] and priority != "free"):
                    got[i] += 1
                    free = max(0, free - per[i])
                else:
                    going.remove(i)
    return got


def may_run(job: str, own: int) -> int:
    """`allot` for this study, from the list and the settings. own: the runs at once its round was started with (the study's
    number, or the default). Alone and nothing said of the computer's cores, its own number is kept as it is."""
    live = [e for e in entries() if not e.get("ended_at") and e.get("host") == study_lock.host()]      # (this processor's)
    computer = settings()
    said = [{"id": e["id"], "most": e.get("at_once"), "per": e.get("cores_per_run"), "priority": e.get("priority"),
             "paused": e.get("paused") or e["id"] != job and e.get("stuck"),        # (a round waiting for an answer needs no core)
             "left": max(e.get("left") or 0, own) if e["id"] == job else e.get("left") or 0} for e in live]
    if not any(x["id"] == job for x in said):
        return own
    cores = computer["cores"]
    mine = next(x for x in said if x["id"] == job)
    if mine["most"]:
        mine["left"] = max(mine["left"], mine["most"])         # (the number may have been raised since the round began)
    if not computer["set"] and not any(x["left"] for x in said if x["id"] != job):
        cores = max(cores, (mine["most"] or own) * max(1, int(mine["per"] or 1)))
    return allot(said, cores)[job]


def pool_size(own: int) -> int:
    """How many threads a round's pool has: in a manager as many as the computer could ever allow, so that the number can grow
    while it runs - each start waits for its turn (`slot`)."""
    return own if ME is None else max(own, os.cpu_count() or 1, settings()["cores"])


# ------------------------------------------------------------------ in the manager process

ME: Optional[str] = None           # the manager's own entry; None: this process is in no list and takes what it was given
_GOING = 0
_COND = threading.Condition()
_LAST = [0.0, 0]                   # when the list was read, and what it said


class Turns:
    """The turns of a round's runs: they start in their order, as many at once as the study may have going now."""

    def __init__(self, own: int) -> None:
        self.own, self.next = own, 0

    @contextmanager
    def slot(self, i: int, stop: threading.Event) -> Iterator[None]:
        """The i-th run's turn: waited for (or Stop)."""
        global _GOING
        if ME is None:                                   # (the pool has `own` threads, and takes its runs in order)
            yield
            return
        with _COND:
            while not stop.is_set():
                if time.monotonic() - _LAST[0] >= LOOK_S:
                    _LAST[:] = [time.monotonic(), may_run(ME, self.own)]
                if self.next == i and _GOING < _LAST[1]:
                    break
                _COND.wait(0.2)
            _GOING += 1
            self.next = i + 1
            _COND.notify_all()
        try:
            yield
        finally:
            with _COND:
                _GOING -= 1
                _COND.notify_all()


# ------------------------------------------------------------------ is somebody looking?

_SEEN = [0.0]


def seen() -> None:
    """An open page of the app asked for something: somebody is there (kept only while something is listed)."""
    if time.time() - _SEEN[0] < SEEN_EVERY_S or not os.path.isdir(folder()):
        return
    _SEEN[0] = time.time()
    try:
        with open(os.path.join(folder(), "page"), "w", encoding="utf-8") as f:
            f.write("")
    except OSError:
        pass


def seen_at() -> float:
    try:
        return os.path.getmtime(os.path.join(folder(), "page"))
    except OSError:
        return 0.0
