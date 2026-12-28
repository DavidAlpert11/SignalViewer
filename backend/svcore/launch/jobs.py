"""SWP-1: what runs in the background on this computer, and how its studies share the processor.

`<app folder>/running/<id>.json`, one per study, is written by the study's manager process (svcore/launch/manager.py): who and
since when, the round's counts (cheap to read: nobody works them out again), how it ended. An ended one stays until it has been
told once. Its `cores` (null: by the rule), `priority` and `paused` are what the user says of it; `running_settings.json` beside
the folder says how many cores of this computer are for runs.

How many runs a study may have going is asked before each run starts (`slot`), and answered by one pure function (`allot`)."""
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
    """How many runs each study may have going now: {id: n}. studies_ (the oldest first): {id, most: its own number (None: no
    number), left: runs it still has to do, priority, paused}. `first` takes what it needs up to its own number; the
    `normal` ones share what is left evenly, at least one each while there is a core; `free` takes only what nobody else
    uses (maybe none). A paused one starts nothing."""
    need = {x["id"]: 0 if x.get("paused") else max(0, min(x["left"], x["most"] if x.get("most") else x["left"])) for x in studies_}
    got = dict.fromkeys(need, 0)
    free = max(0, cores)
    for priority in PRIORITIES:
        of = [x["id"] for x in studies_ if (x.get("priority") if x.get("priority") in PRIORITIES else "normal") == priority]
        if priority == "first":                           # one after the other, as they began
            for i in of:
                got[i] = min(need[i], free)
                free -= got[i]
            continue
        while free:
            going = [i for i in of if got[i] < need[i]]
            if not going:
                break
            for i in sorted(going, key=lambda i: got[i])[:free]:
                got[i] += 1
                free -= 1
    return got


def may_run(job: str, own: int) -> int:
    """`allot` for this study, from the list and the settings. own: the runs at once its study says (or the default). Alone
    and nothing said of the computer's cores, its own number is kept as it is."""
    live = [e for e in entries() if not e.get("ended_at")]
    computer = settings()
    said = [{"id": e["id"], "most": e.get("cores") or e.get("typed"), "priority": e.get("priority"),
             "paused": e.get("paused") or e["id"] != job and e.get("stuck"),        # (a round waiting for an answer needs no core)
             "left": max(e.get("left") or 0, own) if e["id"] == job else e.get("left") or 0} for e in live]
    if not any(x["id"] == job for x in said):
        return own
    cores = computer["cores"]
    if not computer["set"] and not any(x["left"] for x in said if x["id"] != job):
        cores = max(cores, own)
    return allot(said, cores)[job]


# ------------------------------------------------------------------ in the manager process

ME: Optional[str] = None           # the manager's own entry; None: this process is in no list and takes what it was given
_GOING = 0
_LOCK = threading.Lock()
_LAST = [0.0, 0]                   # when the list was read, and what it said


@contextmanager
def slot(own: int, stop: threading.Event) -> Iterator[None]:
    """A run's turn: waits until the study may start one more (or Stop)."""
    global _GOING
    if ME is None:
        yield
        return
    while True:
        with _LOCK:
            if time.monotonic() - _LAST[0] >= LOOK_S:
                _LAST[:] = [time.monotonic(), may_run(ME, own)]
            if _GOING < _LAST[1] or stop.is_set():
                _GOING += 1
                break
        stop.wait(0.2)
    try:
        yield
    finally:
        with _LOCK:
            _GOING -= 1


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
