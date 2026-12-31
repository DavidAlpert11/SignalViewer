"""SWP-1: what runs in the background on this computer, and how its studies share the processor.

`<app folder>/running/<id>.json`, one per study, is written by the study's manager process (svcore/launch/manager.py): who and
since when, the round's counts (cheap to read: nobody works them out again), how it ended. An ended one stays until it is
dismissed. What the user says of it while it runs - `at_once` (null: by the rule), `cores_per_run`, `priority`, `paused` - is
in `<id>.asked`, which the manager never writes (`change`); the first two are saved in the study too, one value. The
`running_settings.json` beside the folder is the computer's own: how many of its cores are for runs, and what happens when a study
ends (told.py) - never a study file's to say.

How many runs a study may have going is asked before each run starts (`slot`), and answered by one pure function (`allot`):
runs that go on are never cut, a change is taken from the next run that starts."""
from __future__ import annotations

import hashlib
import json
import os
import sys
import threading
import time
from contextlib import contextmanager
from typing import Any, Callable, Dict, Iterator, List, Optional

from svcore import study as studies
from svcore import study_lock
from svcore.atomic import atomic_write, read_text
from svcore.launch import basics, outside

PRIORITIES = ("first", "normal", "free")
LOOK_S = 1.0                      # the list is read at most so often while runs wait for their turn
SEEN_EVERY_S = 5.0
UNSEEN_S = 25.0                   # no page in sight for so long (the page asks every 10 s): what ends now the system tells, else the next page
TELL_AGAIN_S = 15.0               # an end that was written and not told for so long: who had to tell it was gone before it could
AT_ONCE_MOST = 256                # runs at once of one round, at most: each has a thread that waits for its program
FILES_PER_RUN, FILES_MARGIN = 3, 64      # open files a run takes of its manager, and what the manager needs besides


def folder() -> str:
    return os.path.join(os.path.expanduser("~"), ".signalviewer", "running")


def id_of(study_path: str) -> str:
    return hashlib.sha1(os.path.normcase(os.path.abspath(study_path)).encode("utf-8")).hexdigest()[:12]


def _file(job: str) -> str:
    return os.path.join(folder(), f"{job}.json")


def _json(path: str) -> Dict[str, Any]:
    try:
        d = json.loads(read_text(path))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def _to_change(path: str) -> Dict[str, Any]:
    """A file that is about to be written again with something changed. One that is there and cannot be read (held by another program)
    is never written from nothing: refused, in words."""
    for k in range(3):
        try:
            d = json.loads(read_text(path))               # (it waits a second by itself)
            return d if isinstance(d, dict) else {}
        except FileNotFoundError:
            return {}
        except ValueError:                                # (damaged: nothing in it can be kept)
            return {}
        except OSError as e:
            if k == 2:
                raise ValueError(f"Nothing was changed: {path} could not be read ({e.strerror or e}). Another program holds it - try again in a moment.") from None
            time.sleep(0.2)
    raise AssertionError("unreachable")


def _asked(job: str) -> str:
    return os.path.join(folder(), f"{job}.asked")


def read(job: str) -> Optional[Dict[str, Any]]:
    """One study's entry, with what the user said of it since."""
    d = _json(_file(job))
    if d.get("id") != job:
        return None
    said = _json(_asked(job))
    return {**d, **_json(_taken(job)), **said, **({"by_rule": True} if "at_once" in said and said["at_once"] is None else {})}


def write(entry: Dict[str, Any]) -> None:
    if entry["id"] == ME and _MOST:
        entry["most"] = _MOST                             # (what the pool of its round can run)
    try:
        os.makedirs(folder(), exist_ok=True)
        atomic_write(_file(entry["id"]), json.dumps(entry, default=str))
        if entry.get("beside"):
            beside(entry)
    except OSError:
        pass                                              # (a list that cannot be written never stops a run)


_BEAT = [0]


def beside(entry: Dict[str, Any]) -> None:
    """The line of rounds another computer asked for (remote.py), beside the study as well, where that computer reads it: with a count
    that grows for as long as this process lives, this computer's clock, and its cores. Not over the line of whoever has the study now."""
    lock = study_lock._read(study_lock.lock_file(entry["study"])) or {}
    if lock.get("token") != entry.get("token"):
        return
    mine = settings()
    cores = {"cores": mine["cores"], "set": mine["set"], "of": os.cpu_count() or 1, "used": sum(map(_cores_of, _live()))}
    _BEAT[0] += 1
    atomic_write(entry["beside"], json.dumps({**entry, "beat": f"{os.getpid()}-{_BEAT[0]}", "now": time.time(), "computer": cores}, default=str))


def remove(job: str) -> None:
    for f in (_file(job), _asked(job), _taken(job)):
        try:
            os.unlink(f)
        except OSError:
            pass


def forget_asked(job: str) -> None:
    """A study that starts anew is not paused, has no priority from before, and no run going."""
    for f in (_asked(job), _taken(job)):
        try:
            os.unlink(f)
        except OSError:
            pass


def note(job: str, began: Any, **what: Any) -> bool:
    """Something more said in an ended line, if it is still there and still the same one. True: it was."""
    with study_lock.writing(_file(job)):
        e = _json(_file(job))
        if e.get("id") != job or not e.get("ended_at") or str(e.get("began")) != str(began):
            return False
        write({**e, **what})
    return True


def _died(e: Dict[str, Any]) -> Dict[str, Any]:
    """The line of a process that is gone: ended here - by one of those who find it at the same moment - and told."""
    with study_lock.writing(_file(e["id"])):
        now = read(e["id"]) or e                          # (it may have written its end as it left)
        if now.get("ended_at") or now.get("pid") != e.get("pid"):
            return now
        # (when it died nobody knows: the next page says it. One that only waited never began)
        now.update(ended_at=time.time(), how="not_begun" if now.get("begin") else "died", unseen=True, told=False)
        if FOUND_DEAD is not None:
            now["telling"] = time.time()
        write(now)
    if FOUND_DEAD is not None:
        FOUND_DEAD(now)
    return now


def _untold(e: Dict[str, Any]) -> None:
    """An end that was written, and whose teller (its manager, or who found it dead) was gone before it told it: told now, by one of
    those who see it."""
    def due(x: Dict[str, Any]) -> bool:
        return bool(x.get("ended_at")) and x.get("told") is False and abs(time.time() - max(float(x["ended_at"]), float(x.get("telling") or 0))) > TELL_AGAIN_S

    if FOUND_DEAD is None or not due(e) or alive(e):
        return
    with study_lock.writing(_file(e["id"])):
        now = _json(_file(e["id"]))
        if now.get("id") != e["id"] or not due(now):
            return
        now["telling"] = time.time()
        write(now)
    FOUND_DEAD(now)


BESIDE = "-beside"                 # the line of runs that are no round (Aside)


def _aside_gone(e: Dict[str, Any]) -> bool:
    """A search that was cut off (the app was closed): its line goes. It is not the end of the study's rounds - nothing is told, and
    the user's own command for that end does not run."""
    if not e.get("ended_at") and alive(e):
        return False
    with study_lock.writing(_file(e["id"])):
        if (_json(_file(e["id"])).get("pid"), _json(_file(e["id"])).get("began")) == (e.get("pid"), e.get("began")):       # (not a new one's, begun this moment)
            remove(e["id"])
    return True


FOUND_DEAD: Optional[Callable[[Dict[str, Any]], None]] = None       # what else is done of one that died: told, kept (loop.py says it)


def alive(e: Dict[str, Any]) -> bool:
    pid = int(e.get("pid") or 0)
    if pid <= 0 or study_lock.other_boot(e.get("boot")) or not study_lock._pid_alive(pid):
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
        if e is None or e["id"].endswith(BESIDE) and e.get("host") == study_lock.host() and _aside_gone(e):
            continue
        if not e.get("ended_at") and e.get("host") == study_lock.host() and not alive(e):
            e = _died(e)
        elif e.get("told") is False and e.get("host") == study_lock.host():
            _untold(e)
        out.append(e)
    return sorted(out, key=lambda e: e.get("began") or 0)


# ------------------------------------------------------------------ the computer's settings: its cores, what happens at an end

def settings_file() -> str:
    return os.path.join(os.path.dirname(folder()), "running_settings.json")


def settings() -> Dict[str, Any]:
    """{cores: the computer's cores for runs (default: every core but one); set: the user said how many; tell: a notice of the
    operating system when a study ends (default: yes); command: the user's own, run when one ends ("": none); lang: the page's}"""
    d = _json(settings_file())
    n, line = d.get("cores"), d.get("command")
    ok = isinstance(n, int) and not isinstance(n, bool) and n >= 1
    return {"cores": n if ok else basics.cores_default(), "set": ok, "tell": d.get("tell") is not False, "command": line if isinstance(line, str) else "",
            "lang": "he" if d.get("lang") == "he" else "en"}


def _set(**what: Any) -> None:
    """One of them written; the others stay as they are."""
    os.makedirs(os.path.dirname(settings_file()), exist_ok=True)
    with study_lock.writing(settings_file()):
        atomic_write(settings_file(), json.dumps({**_to_change(settings_file()), **what}))


def set_told(tell: Optional[bool] = None, command: Optional[str] = None) -> None:
    """What happens when a study ends. None: as it is."""
    if command is not None and ("\n" in command.strip() or "\0" in command or len(command) > 4000):
        raise ValueError("The command at a study's end: one line.")
    _set(**({} if tell is None else {"tell": bool(tell)}), **({} if command is None else {"command": command.strip()}))


def speak(lang: str) -> None:
    """The page's language, for what is said without a page."""
    if lang in ("en", "he") and lang != settings()["lang"]:
        try:
            _set(lang=lang)
        except (OSError, ValueError):                     # (asked again at the page's next look)
            pass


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


def _live() -> List[Dict[str, Any]]:
    return [e for e in entries() if not e.get("ended_at") and e.get("host") == study_lock.host()]      # (this processor's)


def _shares(live: List[Dict[str, Any]], me: Optional[str] = None, own: int = 0) -> Dict[str, int]:
    """`allot` for the studies that run, with the computer's cores. me, own: the study that asks, and the runs at once its
    round was started with. One study alone, and nothing said of the computer's cores: its own number is kept as it is."""
    computer = settings()
    said = [{"id": e["id"], "most": e.get("at_once"), "per": e.get("cores_per_run"), "priority": e.get("priority"), "left": 0 if e.get("here") is False and e["id"] != me else e.get("left") or 0,      # (a wrapper's, a farm's: no share of these cores)
             "paused": e.get("paused") or e["id"] != me and e.get("stuck")} for e in live]      # (a round waiting for an answer needs no core)
    for x, e in zip(said, live):
        if x["id"] == me:                                      # (the number may have been raised since the round began)
            x["left"] = max(x["left"], x["most"] or own)
    cores = computer["cores"]
    wanting = [(x, e) for x, e in zip(said, live) if x["left"]]
    if not computer["set"] and len(wanting) == 1:
        x, e = wanting[0]
        kept = 0 if e.get("by_rule") else x["most"] or (own if x["id"] == me else e.get("workers") or 0)
        cores = max(cores, kept * max(1, int(x["per"] or 1)))
    got = allot(said, cores)
    # a study's share is of what is free: runs of the others that go on are never cut, and nothing is started on top of them
    for x, e in zip(said, live):
        per = max(1, int(x["per"] or 1))
        others = sum(_cores_of(o) for o in live if o["id"] != x["id"])
        room = max(0, cores - others) // per
        most = _MOST if x["id"] == ME and _MOST else e.get("most")
        got[x["id"]] = min(got[x["id"]], room if others else max(room, 1), most or sys.maxsize)
    return got


def _held_by(e: Dict[str, Any], may: int) -> Optional[str]:
    """Why a study may have fewer at once than its number: shared (the other studies) | cores (the computer's cores for runs) | most
    (what its round's pool can run); None: nothing holds it."""
    asked = e.get("at_once") or (None if e.get("by_rule") else e.get("workers"))
    n = min(asked or 0, e.get("left") or 0)
    if e.get("paused") or e.get("stuck") or e.get("begin") or may >= n:
        return None
    alone = _shares([e])[e["id"]]
    return "shared" if may < alone else "most" if alone >= (e.get("most") or sys.maxsize) else "cores"


def _cores_of(e: Dict[str, Any]) -> int:
    """The cores of this computer its runs use now (a farm's or a wrapper's are not ours to count)."""
    return 0 if e.get("here") is False else max(e.get("running") or 0, e.get("taken") or 0) * max(1, int(e.get("cores_per_run") or 1))


def may_run(job: str, own: int) -> int:
    """How many runs this study may have going now, from the list and the settings."""
    return _shares(_live(), job, own).get(job, own)


def view() -> Dict[str, Any]:
    """The list as a person reads it: {running, ended, computer: {cores, set, of}, used}. Each running one with its `state`
    (running | begins: at a time or after another study | waiting: no core for it | paused | stuck: its round waits for an answer), `may` (runs at once by the rule now; None:
    what its pool can run is not known - an older manager's line, a wrapper's, a farm's), `shared` (other studies run beside it) and
    `capped` (why it may have fewer than its number: `_held_by`)."""
    all_ = [e for e in entries() if e.get("host") == study_lock.host()]        # (a home folder on the network has other computers' lines too)
    live = [e for e in all_ if not e.get("ended_at")]
    may = _shares(live)
    many = sum(not e.get("begin") for e in live) > 1
    running = [{**e, "may": may.get(e["id"]) if "most" in e else None, "shared": many, "capped": _held_by(e, may.get(e["id"]) or 0) if "most" in e else None,
                "state": "begins" if e.get("begin") else "paused" if e.get("paused") else "stuck" if e.get("stuck") else
                "waiting" if e.get("here") and e.get("left") and not e.get("running") and not may.get(e["id"]) else "running"} for e in live]
    computer = settings()
    return {"running": running, "ended": sorted((e for e in all_ if e.get("ended_at")), key=lambda e: -float(e["ended_at"])), "computer": {**computer, "of": os.cpu_count() or 1},
            "used": sum(map(_cores_of, running))}


class Unknown(ValueError):
    """No study of that id is in the list."""


def change(job: str, what: Dict[str, Any]) -> None:
    """What the user says of a study while it runs: {at_once: n | None (by the rule), cores_per_run: n, priority, paused}, or of one
    that waits to begin: {begin: now | never}. Taken from the next run that starts; runs that go on are never cut. The first two are
    saved in the study too."""
    e = read(job)
    if e is None:
        raise Unknown(f"No study '{job}' is running (study-running lists them).")
    if "begin" in what:
        return _begin(e, what["begin"])
    for k, v in what.items():
        whole = isinstance(v, int) and not isinstance(v, bool) and v >= 1
        if not (k == "at_once" and (v is None or whole) or k == "cores_per_run" and whole
                or k == "priority" and v in PRIORITIES or k == "paused" and isinstance(v, bool)):
            raise ValueError(f"{k} = {v!r}: at_once and cores_per_run are numbers from 1, priority one of {', '.join(PRIORITIES)}.")
    with study_lock.writing(_asked(job)):            # (two changes made together - a number typed, then *Pause* - both stay)
        said = _to_change(_asked(job))
        if {"at_once", "cores_per_run"} & what.keys() and os.path.isfile(e["study"]):
            kept = _keep_in_study(e["study"], what)
            what = {**what, "kept": kept}
        atomic_write(_asked(job), json.dumps({**said, **what}))


def _begin(e: Dict[str, Any], how: Any) -> None:
    """*Start now* or *Cancel* of one that waits to begin: by this list, which it reads wherever its folder went, and by its lock,
    which is heard also when it has begun a moment ago."""
    if how not in ("now", "never"):
        raise ValueError(f"begin = {how!r}: now or never.")
    if e.get("ended_at"):
        return
    if e.get("begin"):
        with study_lock.writing(_asked(e["id"])):
            atomic_write(_asked(e["id"]), json.dumps({**_to_change(_asked(e["id"])), "begin_said": how}))
    if (study_lock.runner(e["study"]) or {}).get("pid") == e.get("pid"):           # (not another one's, at the place it was moved from)
        study_lock.ask_stop(e["study"], now=how == "never", go_on=how == "now")


def begin_said(job: str) -> Optional[str]:
    """In the one that waits: now | never, when it was said."""
    return _json(_asked(job)).get("begin_said")


def study_says(job: str, at_once: Optional[int], cores_per_run: int) -> None:
    """In the manager, when its study file changed: runs at once and cores per run are one value wherever they are typed (Run's settings,
    this list). What was asked here before is in the study by now; *by the rule* over a number the study keeps stays asked."""
    with study_lock.writing(_asked(job)):
        try:
            said = _to_change(_asked(job))
        except ValueError:                                # (held by another program: as it was)
            return
        kept = {k: v for k, v in said.items() if k not in ("at_once", "cores_per_run") or k == "at_once" and v is None and at_once == said.get("kept")}
        if kept != said:
            atomic_write(_asked(job), json.dumps(kept))


def _keep_in_study(path: str, what: Dict[str, Any]) -> Optional[int]:
    """-> the number of runs at once the study says now."""
    s = studies.load(path)
    lau = s.launcher
    # ("by the rule" in a study that runs per run here only because it says a number keeps the number: without one it would
    # start one command for the whole round)
    if "at_once" in what and (what["at_once"] is not None or lau.submit_mode == "run"):
        lau.local_workers = what["at_once"]
    if "cores_per_run" in what:
        if what["cores_per_run"] > 1:
            lau.extra["cores_per_run"] = what["cores_per_run"]
        else:
            lau.extra.pop("cores_per_run", None)
    studies.save(s)
    return lau.local_workers


def set_computer(cores: Optional[int]) -> None:
    """The computer's cores for runs; None: the default again (every core but one)."""
    if cores is not None and (not isinstance(cores, int) or isinstance(cores, bool) or cores < 1):
        raise ValueError(f"The computer's cores for runs: a number from 1, not {cores!r}.")
    _set(cores=cores)


def _files_allow() -> int:
    """Runs at once that the limit on open files lets one process have. The soft limit is raised towards the hard one first, as
    far as is needed (macOS starts at 256: a round of 256 at once failed there, "Too many open files")."""
    try:
        import resource
    except ImportError:                                   # (Windows: no such limit)
        return AT_ONCE_MOST
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    if soft == resource.RLIM_INFINITY:
        return AT_ONCE_MOST
    want = AT_ONCE_MOST * FILES_PER_RUN + FILES_MARGIN
    if hard != resource.RLIM_INFINITY:
        want = min(want, hard)
    if soft < want:
        try:
            resource.setrlimit(resource.RLIMIT_NOFILE, (want, hard))
            soft = want
        except (OSError, ValueError):                     # (the system allows less than it says: the soft one stays)
            pass
    return max(1, min(AT_ONCE_MOST, (soft - FILES_MARGIN) // FILES_PER_RUN))


def pool_size(own: int, processes: bool = False) -> int:
    """How many threads a round's pool has. In a manager: all this round can ever run at once (`most`, said in its line), so that
    the number can grow while it runs, whatever the computer's cores - a thread only waits for its program, none is made beyond the
    round's runs, and each start waits for its turn (`slot`). processes: a pool of processes (`{{study_cli}}` commands)."""
    global _MOST
    if ME is None:
        return own
    _MOST = min(AT_ONCE_MOST, _files_allow(), outside.WINDOWS_WORKERS if processes and sys.platform == "win32" else AT_ONCE_MOST)
    return _MOST


# ------------------------------------------------------------------ in the manager process

ME: Optional[str] = None           # the manager's own entry; None: this process is in no list and takes what it was given
_MOST: Optional[int] = None        # in the manager: what the pool of its round can run
_GOING = 0
_COND = threading.Condition()
_LAST = [0.0, 0]                   # when the list was read, and what it said


def _taken(job: str) -> str:
    return os.path.join(folder(), f"{job}.taken")


def _say_taken(n: int) -> None:
    """The runs this manager has going or is about to start, where the other studies' managers count them (`_cores_of`)."""
    if ME is not None:
        try:
            atomic_write(_taken(ME), json.dumps({"taken": n}))
        except OSError:
            pass


def _take(own: int) -> bool:
    """One more run, if the study may still have it: looked at anew and said before it starts, under one lock of the computer, so
    that two studies that start at one moment never both take the last core."""
    with study_lock.writing(os.path.join(folder(), "turns")):
        _LAST[:] = [time.monotonic(), may_run(ME or "", own)]
        if _GOING >= _LAST[1]:
            return False
        _say_taken(_GOING + 1)
    return True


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
                if self.next == i and _GOING < _LAST[1] and _take(self.own):
                    break
                _COND.wait(0.2)
            _GOING += 1
            self.next = i + 1
            _COND.notify_all()
        if not stop.is_set():
            outside._may()
        try:
            yield
        finally:
            with _COND:
                _GOING -= 1
                _say_taken(_GOING)
                _COND.notify_all()


class Aside:
    """The runs a study makes beside its rounds, in this process (svcore/which_input.py): a line in the list while they go, and
    each run takes its turn in the computer's shares - `slot` waits for it."""

    def __init__(self, path: str, own: int, per: int, name: str, action: str) -> None:
        path = os.path.abspath(path)
        self.own, self.going, self._cond = own, 0, threading.Condition()
        self.e: Dict[str, Any] = {"id": f"{id_of(path)}{BESIDE}", "study": path, "name": name, "action": action, "pid": os.getpid(), "born": study_lock._born(os.getpid()),
                  "boot": study_lock.boot(), "host": study_lock.host(), "began": time.time(), "at_once": None, "cores_per_run": per, "priority": "normal",
                  "paused": False, "here": True, "workers": own, "sent": 0, "done": 0, "failed": 0, "left": own, "running": 0}
        with study_lock.writing(_file(self.e["id"])):
            remove(self.e["id"])
            write(self.e)

    def counted(self, sent: int, done: int, failed: int) -> None:
        self.e.update(sent=sent, done=done, failed=failed, left=max(0, sent - done - failed))
        write(self.e)

    def _take(self) -> bool:
        with study_lock.writing(os.path.join(folder(), "turns")):
            if self.going >= may_run(self.e["id"], self.own):
                return False
            self.going += 1
            atomic_write(_taken(self.e["id"]), json.dumps({"taken": self.going}))
        return True

    @contextmanager
    def slot(self, stop: threading.Event) -> Iterator[None]:
        """One run's turn: waited for (or Stop)."""
        took = False
        with self._cond:
            while not stop.is_set() and not took:
                took = self._take()
                if not took:
                    self._cond.wait(0.5)
        try:
            yield
        finally:
            with self._cond:
                if took:
                    self.going -= 1
                    atomic_write(_taken(self.e["id"]), json.dumps({"taken": self.going}))
                    self._cond.notify_all()

    def close(self) -> None:
        remove(self.e["id"])


# ------------------------------------------------------------------ is somebody looking?

_SEEN: Dict[str, float] = {}


def seen(active: bool = False, visible: bool = True) -> None:
    """An open page of the app asked for something. visible: it is in sight - not minimised, not a tab behind another (`page`);
    active: somebody pressed a key or moved the pointer in it in the last hour (`somebody`)."""
    for name in [*(["page"] if visible else []), *(["somebody"] if active else [])]:
        if time.time() - _SEEN.get(name, 0.0) < SEEN_EVERY_S:
            continue
        _SEEN[name] = time.time()
        try:
            os.makedirs(folder(), exist_ok=True)            # (before the first study ever: how that one ends is told once too)
            with open(os.path.join(folder(), name), "w", encoding="utf-8") as f:
                f.write("")
        except OSError:
            pass


def _when(name: str) -> float:
    try:
        return os.path.getmtime(os.path.join(folder(), name))
    except OSError:
        return 0.0


def unseen() -> bool:
    """No page is in sight: what ends now is told by the system, or when one is."""
    return time.time() - _when("page") > UNSEEN_S


def somebody_at() -> float:
    """When somebody was last there, by an open page."""
    return _when("somebody")
