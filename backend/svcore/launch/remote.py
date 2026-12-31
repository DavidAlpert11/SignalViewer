"""RMT-1: a study's rounds run on another computer, started there by the user's own SSH. The study's folder is one both computers see; what
goes over SSH is one question and one answer, and everything after that goes through the folder - no port is opened, no key or password is
asked for, kept or shown, and every SSH option that has to do with trust is left as the user's own SSH has it.

    here    start(path, ask, name)     the study's manager is started there; returns once it holds the study's lock
            view(), look(path)         how it goes there, from `.<study>.job` beside the study (jobs.beside)
            take_back(path)            the user's word that the computer is off: its lock is taken away
            check(...), save(...)      *Add a computer...*
    there   answer(question)           `study _far` (signalviewer/study_far.py)
            take, live_on              in the manager: its lock, and that it still has it

Three things hold everywhere: only the manager there takes the study's lock, by an exclusive create, so two can never have it; from here a
lock is removed by *Take it back* alone, never after an SSH that failed; and no two computers' clocks are compared - life is a count that
grows (`beat`), timed by this computer's clock. The command and the address come from this computer's own list; a study says only a name."""
from __future__ import annotations

import collections
import json
import os
import platform
import re
import secrets
import shlex
import signal
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from svcore import study as studies
from svcore import atomic, study_files, study_lock
from svcore.atomic import atomic_write, read_text
from svcore.launch import basics, calls, jobs, manager, outside, processes

MOST_SAID = 2_000_000            # more than this is no answer: it is not waited for
SSH_S = 45.0                     # one question: ten seconds to connect, what it waits for there, its answer
TOKEN_S = 10.0                   # there: until the folder shows what was written here
LOCK_S = 20.0                    # there: until the manager has the study
WATCH_S = 30.0                   # here: the link dropped, and the lock says how it went
SEEN_S = 60.0                    # here: it started, until the folder shows it
SILENT_S = 120.0                 # no beat for so long: *Take it back* is offered
BEAT_S = 10.0
LOST_LOOK_S = 1.0
STAYS_S = 3.0
CLOCK_S = 2.0
NO_LOCK = 3                      # the manager's exit code: no file can be made in the study's folder there
VERSION = ""                     # this program's, said by whoever uses this (the engine does not know the app's)
ANSWER = "SV1 "                  # the line of the answer: a login may print lines of its own


# ------------------------------------------------------------------ what is said

WORDS = {
    # why it was not started
    "no_computer": "{name} is not in this computer's list of computers: add it (Run on > Add a computer...), or choose This computer.",
    "no_folder": "{name} does not see this study's folder ({folder}) as far as is known here: add the folder to it (Run on > Add a computer...), or choose This computer.",
    "bad_run_on": "The study file says run_on as something that is not a computer's name: choose where it runs again (Run on).",
    "moved": "The study waited to begin on this computer, and by now it says to run on {name}: it was not begun. Press Run to start it there.",
    "starting": "It is being started on {name}: wait a moment.",
    "bad_list": "The list of computers cannot be read, so nothing was changed in it: {file}. Mend it, or delete it and add the computers again.",
    "check_first": "Check it first.",
    "not_away": "The study's folder cannot be read from here now, so it cannot be taken back.",
    "here": "The study runs on this computer: stop it here.",
    "not_ours": "It was not started from this computer: {said}",
    "alive": "{name} gave a sign of life in the last {seconds} s: stop the study instead. If it was just switched off, wait until it has given none for so long.",
    "no_later": "A later start is for runs on this computer for now: run it now, or choose This computer.",
    "not_apart": "Only a study that is saved in a file, and is not being recorded now, can run on {name}.",
    "refused": "The study was not started on {name}: {said}",
    "dropped": "The link to {name} dropped, and nothing there has the study: press Run again.",
    "unseen": "It started on {name}, but this computer does not see that in the folder yet: look again in a minute, before anything else is run.",
    # the link
    "no_ssh": "There is no ssh program on this computer: install OpenSSH's client.",
    "unknown_host": "No computer of this name or address was found: {said}",
    "no_answer": "It does not answer: {said}",
    "host_key": "This computer has not met it yet: connect once yourself in a terminal (ssh {ssh}), and answer its question.",
    "host_changed": "Its key is not the one it had before. Ask whoever looks after it, then connect once yourself in a terminal (ssh {ssh}).",
    "password": "It asks for a password. Signal Viewer never asks for or keeps one: set up an SSH key and connect once yourself.",
    "ssh": "SSH did not connect: {said}",
    "late": "It did not answer in {seconds} s.",
    # the program there
    "no_command": "The command was not found there: {said}",
    "old_version": "Signal Viewer there is an older one: install version {version} there.",
    "version": "Signal Viewer there is version {there}, and here {here}: the same version is needed.",
    "no_program_answer": "The command there gave no answer: {said}",
    "same_name": "It calls itself {host}, as this computer does: two computers of one name cannot take turns with a study.",
    "same_host": "It calls itself {host}, as {name} of your list does: two computers of one name cannot take turns with a study.",
    "bad_name": "A name of one line, up to 60 letters.",
    "bad_address": "The address is a name, an IP address or user@host, as you would write after ssh.",
    "bad_command": "Say how Signal Viewer's command line is started there, e.g. signalviewer-cli study.",
    "bad_folder": "The folder, here and as that computer sees it: each a full path.",
    "not_in": "The study is not in {here}: give the folder that holds it, or one above it.",
    # the folder and the study there
    "folder_here": "There is no folder {path} here that can be written.",
    "folder": "A file written here in {here} is not seen there in {path}.",
    "folder_write": "The folder {path} is seen there, but nothing can be written in it.",
    "no_study": "The study is not found there at {path}.",
    "busy": "{said}",
    "missing": "Not found there: {files}.",
    "stays": "A program started there ends when the link closes, so rounds would too. On Linux, whoever looks after it can allow it: loginctl enable-linger.",
    "clock": "Its clock and the folder's are {seconds} s apart: times said of its runs may be wrong by that much.",
    "overtaken": "Another start of this study came in between.",
    "ended": "Its manager ended at once: {said}",
}


def words(code: str, **values: Any) -> str:
    return WORDS[code].format_map(collections.defaultdict(str, values)) if code in WORDS else code       # (what the other computer did not say is left out)


class NotDone(ValueError):
    """A refusal of the list, of *Add* or of *Take it back*: `code`, `info` for the page and an agent."""

    def __init__(self, code: str, **values: Any) -> None:
        super().__init__(words(code, **values))
        self.code, self.info = code, values


def headers(e: Any) -> Dict[str, str]:
    """A refusal for the page, which says it in the user's language: its code, and what the words need."""
    return {"X-Sweeps-Code": e.code, "X-Sweeps-Values": json.dumps({k: v for k, v in e.info.items() if isinstance(v, (str, int, float))} | ({} if "values" not in e.info else e.info["values"]))[:6000]}


class NotStarted(basics.LauncherError):
    """`code`, `info`: for the page and an agent."""

    def __init__(self, code: str, **values: Any) -> None:
        super().__init__(words(code, **values))
        self.code, self.info = code, values


# ------------------------------------------------------------------ this computer's own list

def _own(name: str) -> str:
    return os.path.join(os.path.dirname(jobs.folder()), name)


def _put(file: str, d: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(file), exist_ok=True)
    atomic_write(file, json.dumps(d, ensure_ascii=False, indent=1))


def _text(v: Any) -> str:
    return v.strip() if isinstance(v, str) else ""


def number(v: Any) -> Optional[float]:
    """A number another program or computer wrote; None: it is not one (or no clock, no count is that large)."""
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e15 else None


def _load(file: str) -> Dict[str, Any]:
    """A list of this computer's, to be changed: one that is there and cannot be read is never written over."""
    try:
        d = json.loads(read_text(file))
        if isinstance(d, dict):
            return d
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        pass
    raise NotDone("bad_list", file=file)


def computers() -> List[Dict[str, Any]]:
    """[{name, ssh, command, folders: [{here, there}], checked: {at, version, host, platform, cores}}]"""
    got = jobs._json(_own("computers.json")).get("computers")
    out: List[Dict[str, Any]] = []
    for c in got if isinstance(got, list) else []:
        if isinstance(c, dict) and _text(c.get("name")) and _text(c.get("ssh")) and _text(c.get("command")):
            pairs = [{"here": _text(f.get("here")), "there": _text(f.get("there"))} for f in (c["folders"] if isinstance(c.get("folders"), list) else []) if isinstance(f, dict)]
            out.append({"name": _text(c["name"]), "ssh": _text(c["ssh"]), "command": _text(c["command"]),
                        "folders": [f for f in pairs if f["here"] and f["there"]], "checked": c.get("checked") if isinstance(c.get("checked"), dict) else {}})
    return out


def named(name: str) -> Optional[Dict[str, Any]]:
    return next((c for c in computers() if c["name"].casefold() == name.strip().casefold()), None)


def chosen(s: studies.Study) -> str:
    """The computer the study says it runs on ("": this one). Asked only where rounds are started: the manager there reads the same study.
    Raises NotStarted: it says something that is no name - never run here instead."""
    v = s.launcher.extra.get("run_on")
    if v is not None and not isinstance(v, str):
        raise NotStarted("bad_run_on")
    return study_lock.plain(v)


def _full(p: str) -> bool:
    return p.startswith("/") or bool(re.match(r"[A-Za-z]:[\\/]", p)) or p.startswith("\\\\")


class Mistyped(ValueError):
    """What to type instead; `step`, `code`: the check it belongs to, for the page."""

    def __init__(self, step: str, code: str, **values: Any) -> None:
        super().__init__(words(code, **values))
        self.step, self.code, self.info = step, code, values


def asked(name: str, ssh: str, command: str, here: str, there: str) -> Dict[str, str]:
    """What the user typed, as it is used. Raises Mistyped."""
    d = {k: _text(v) for k, v in (("name", name), ("ssh", ssh), ("command", command), ("here", here), ("there", there))}
    if any(re.search(r"[\x00-\x1f\x7f]", v) for v in d.values()) or not d["name"] or len(d["name"]) > 60:
        raise Mistyped("reached", "bad_name")
    if d["ssh"].startswith("-") or not re.fullmatch(r"[\w.@:/\[\]%+\\-]+", d["ssh"]):
        raise Mistyped("reached", "bad_address")
    if not d["command"]:
        raise Mistyped("there", "bad_command")
    if not os.path.isabs(d["here"]) or not _full(d["there"]):
        raise Mistyped("folder", "bad_folder")
    d["here"] = os.path.abspath(d["here"])
    return d


_CHECKED: Dict[Tuple[str, ...], Dict[str, Any]] = {}       # what was checked in this process and is well


def save(name: str, ssh: str, command: str, here: str, there: str) -> None:
    """Added - or, a name that is there, changed, with one more folder. Only what `check` found well."""
    d = asked(name, ssh, command, here, there)
    seen = _CHECKED.get((d["ssh"], d["command"], d["here"], d["there"]))
    if seen is None:
        raise NotDone("check_first")
    if same := _namesake(d["name"], seen["host"]):
        raise NotDone("same_host", host=seen["host"], name=same)
    file = _own("computers.json")
    os.makedirs(os.path.dirname(file), exist_ok=True)
    with study_lock.writing(file):
        _load(file)
        all_ = computers()
        old = next((c for c in all_ if c["name"].casefold() == d["name"].casefold()), None)
        folders = [f for f in (old or {}).get("folders", []) if os.path.normcase(f["here"]) != os.path.normcase(d["here"])]
        new = {"name": old["name"] if old else d["name"], "ssh": d["ssh"], "command": d["command"], "folders": [*folders, {"here": d["here"], "there": d["there"]}], "checked": seen}
        _put(file, {"computers": [new if c is old else c for c in all_] + ([] if old else [new])})


def _namesake(name: str, host: Any) -> Optional[str]:
    """Another computer of the list that calls itself the same: its dead lock would pass for this one's."""
    return next((c["name"] for c in computers() if c["name"].casefold() != name.strip().casefold() and c["checked"].get("host") == host), None)


def remove(name: str) -> bool:
    file = _own("computers.json")
    os.makedirs(os.path.dirname(file), exist_ok=True)
    with study_lock.writing(file):
        _load(file)
        all_ = computers()
        left = [c for c in all_ if c["name"].casefold() != name.strip().casefold()]
        if len(left) == len(all_):
            return False
        _put(file, {"computers": left})
    return True


def path_there(folders: List[Dict[str, str]], path: str) -> Optional[str]:
    """A path of here as the other computer sees it: by the longest folder that holds it. None: none does."""
    path = os.path.abspath(path)
    best: Tuple[int, Optional[str]] = (-1, None)
    for f in folders:
        base = os.path.abspath(f["here"]).rstrip(os.sep)
        if len(base) > best[0] and (os.path.normcase(path) + os.sep).startswith(os.path.normcase(base) + os.sep):
            sep = "\\" if re.match(r"[A-Za-z]:|\\\\", f["there"]) else "/"
            rest = [x for x in path[len(base):].split(os.sep) if x]
            top = f["there"].rstrip("\\/") if sep == "\\" else f["there"].rstrip("/")
            best = (len(base), sep.join([top, *rest]) or sep)
    return best[1]


# ------------------------------------------------------------------ one question by SSH

def _ssh() -> List[str]:
    """The user's ssh program. SIGNALVIEWER_SSH: another one, with its first arguments."""
    said = os.environ.get("SIGNALVIEWER_SSH")
    return (shlex.split(said, posix=os.name != "nt") if said else []) or ["ssh"]


def _env() -> Dict[str, str]:
    """The packed app on Linux puts its own libraries first: the system's ssh is started without them."""
    env = dict(os.environ)
    if getattr(sys, "frozen", False):
        for k in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"):
            was = env.pop(f"{k}_ORIG", None)
            env.pop(k, None)
            if was:
                env[k] = was
    return env


def ask_there(ssh: str, command: str, question: Dict[str, Any]) -> Dict[str, Any]:
    """{answer} - or {code, said, sent}: what went wrong; sent False: nothing can have been started there.
    The command line holds the address, the user's own command and one fixed word; the question goes to its input."""
    args = [*_ssh(), "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "-o", "ServerAliveInterval=5", "-o", "ServerAliveCountMax=3", "--", ssh, f"{command} _far"]
    how = outside.quiet()
    how.pop("stdin", None)
    line = json.dumps(question).encode("ascii") + b"\n"
    # (files, not pipes: an SSH that keeps its connection open for the next time holds them after it has ended)
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=out, stderr=err, env=_env(), **how)
        except OSError as e:
            return {"code": "no_ssh", "said": str(e), "sent": False}
        late = False
        try:
            assert proc.stdin is not None
            try:
                proc.stdin.write(line)
                proc.stdin.close()
            except OSError:                                    # (it ended before it read: its words say why)
                pass
            end = time.monotonic() + SSH_S
            while True:
                try:
                    proc.wait(min(0.5, max(0.01, end - time.monotonic())))
                    break
                except subprocess.TimeoutExpired:
                    if time.monotonic() > end or os.fstat(out.fileno()).st_size + os.fstat(err.fileno()).st_size > MOST_SAID:
                        raise
        except subprocess.TimeoutExpired:
            late = True
            proc.kill()
            proc.wait(10)
        said = _end_of(err, 8000)
        lines = _end_of(out, 200_000).splitlines()
    got = next((x[len(ANSWER):] for x in reversed(lines) if x.startswith(ANSWER)), None)
    if got is not None:
        d = _as_answered(got)
        if d:
            return {"answer": d}
    if late:
        return {"code": "late", "seconds": int(SSH_S), "said": _last(said), "sent": True}
    return _why(proc.returncode, said)


def _end_of(f: Any, most: int) -> str:
    f.seek(max(0, f.seek(0, os.SEEK_END) - most))
    return f.read(most).decode("utf-8", errors="replace")


def _as_answered(text: str) -> Dict[str, Any]:
    """What the other computer answered: only what is known, each of its kind, text as it may be shown. {}: it is no answer."""
    try:
        d = json.loads(text)
    except (ValueError, RecursionError):
        return {}
    out: Dict[str, Any] = {}
    for k, v in d.items() if isinstance(d, dict) else ():
        if k == "started" and (v is None or isinstance(v, bool)) or k == "wrote" and isinstance(v, bool):
            out[k] = v
        elif k in ("code", "version", "host", "platform", "read") and isinstance(v, str):
            out[k] = study_lock.plain(v)
        elif k in ("cores", "clock", "pid") and number(v) is not None:
            out[k] = v
        elif k == "values" and isinstance(v, dict):
            out[k] = {study_lock.plain(a, 40): b if number(b) is not None else study_lock.plain(b) for a, b in list(v.items())[:20]}
        elif k == "missing" and isinstance(v, list):
            out[k] = [study_lock.plain(x) for x in v[:20]]
    return out


def _last(text: str) -> str:
    return next((x for x in map(study_lock.plain, reversed(text.splitlines())) if x), "")


def _why(code: int, said: str) -> Dict[str, Any]:
    """What SSH said, or the shell there. SSH's own failures all end with 255."""
    low, last = said.lower(), _last(said)
    if code == 255:
        # (only its own last line, as it writes it: a login there may print any of these words)
        for what, pattern in (("host_key", r"host key verification failed"), ("unknown_host", r"ssh: could not resolve"), ("no_answer", r"ssh: connect to host|banner exchange: "),
                              ("password", r"\S+@\S+: permission denied \(")):
            if re.match(pattern, last.lower()):
                changed = what == "host_key" and "remote host identification has changed" in low
                return {"code": "host_changed" if changed else what, "said": last, "sent": False}
        return {"code": "ssh", "said": last or "exit code 255", "sent": True}
    if "invalid choice" in low and "_far" in low:
        return {"code": "old_version", "said": last, "sent": False}
    if code == 127 or re.search(r"not recognized|not found|no such file", low):
        return {"code": "no_command", "said": last or f"exit code {code}", "sent": code != 127}
    return {"code": "no_program_answer", "said": last or f"exit code {code}", "sent": True}


# ------------------------------------------------------------------ here: started there

def job_file(path: str) -> str:
    return manager.state_file(path, "job")


def _runs() -> Dict[str, Dict[str, Any]]:
    """{study path here: {computer, token, at}}: what was started from here on other computers."""
    return {k: v for k, v in jobs._json(_own("far_runs.json")).items() if isinstance(v, dict) and isinstance(v.get("token"), str) and isinstance(v.get("computer"), str)}


def starting(path: str) -> Optional[str]:
    """The computer the study is being started on this moment, by this program or another one of this user's (the command line)."""
    run = _runs().get(os.path.abspath(path)) or {}
    by = run.get("by")
    if not isinstance(by, dict) or by.get("host") != study_lock.host() or not isinstance(by.get("pid"), int):
        return None
    return run["computer"] if study_lock._pid_alive(by["pid"]) and by.get("born") == study_lock._born(by["pid"]) else None


def from_here(info: Dict[str, Any]) -> bool:
    """Of a lock (its `file`): the rounds that hold it were started from here."""
    d, name = os.path.split(str(info.get("file") or ""))
    return os.path.join(d, name[1:-len(".running")]) in _runs()


def _may_take(path: str, st: Dict[str, Any]) -> bool:
    """manager.ended, of rounds on another computer: a state somebody wrote before that computer has the study is not one that was
    left. While they are started it is nobody's; one with no end is only for whoever started them."""
    if starting(path) is not None:
        return False
    return bool(st.get("ended")) or (_runs().get(os.path.abspath(path)) or {}).get("token") == st.get("token")


manager.MAY_TAKE = _may_take


def _remember(path: str, run: Optional[Dict[str, Any]], token: Optional[str] = None) -> bool:
    """run None: forgotten - with `token`, only when it is still that one. False: there was nothing to forget."""
    file = _own("far_runs.json")
    if run is None and path not in _runs():
        return False
    os.makedirs(os.path.dirname(file), exist_ok=True)
    with study_lock.writing(file):
        try:
            _load(file)
        except NotDone:                                  # (it cannot be read: kept aside, and begun anew)
            os.replace(file, file + ".bad")
        all_ = _runs()
        if run is None and token and (all_.get(path) or {}).get("token") != token:
            return False
        all_.pop(path, None)
        _put(file, {**all_, **({path: run} if run else {})})
    return True


def forget(path: str) -> None:
    """The study is not one that runs on another computer any more: its line goes."""
    path = os.path.abspath(path)
    if _remember(path, None):
        _SEEN.pop(path, None)
        _unlink(job_file(path))


def _unlink(file: str) -> None:
    try:
        os.unlink(file)
    except OSError:
        pass


def _holds(path: str, token: str) -> bool:
    """The manager asked for by `token` has the study, or had it and has ended."""
    if (study_lock._read(study_lock.lock_file(path)) or {}).get("token") == token:
        return True
    st = manager.read_state(path) or {}
    return st.get("token") == token and bool(st.get("ended"))


def _until(what: Any, seconds: float) -> bool:
    end = time.monotonic() + seconds
    while not what():
        if time.monotonic() > end:
            return False
        time.sleep(0.2)
    return True


def claim(path: str, name: str) -> Dict[str, Any]:
    """The study is about to be started on `name`: whoever asks sees it from now on (`starting`), until `arrived`. Raises NotStarted and
    study_lock.StudyBusy."""
    path = os.path.abspath(path)
    c = named(name)
    if c is None:
        raise NotStarted("no_computer", name=name)
    there = path_there(c["folders"], path)
    if there is None:
        raise NotStarted("no_folder", name=c["name"], folder=os.path.dirname(path))
    if (other := study_lock.runner(path)) is not None:
        raise study_lock.StudyBusy(other)
    if (on := starting(path)) is not None:
        raise NotStarted("starting", name=on)
    run = {"computer": c["name"], "token": f"far-{time.time_ns()}-{secrets.token_hex(4)}", "at": time.time(),
           "by": {"pid": os.getpid(), "born": study_lock._born(os.getpid()), "host": study_lock.host()}}
    _remember(path, run)
    return run


def arrived(path: str, token: str) -> None:
    """It is there, or it is not: no longer being started."""
    path = os.path.abspath(path)
    run = _runs().get(path)
    if run and run["token"] == token and "by" in run:
        _remember(path, {k: v for k, v in run.items() if k != "by"})


def stop_starting(path: str, now: bool = False) -> Optional[Dict[str, Any]]:
    """*Stop* while the study is being started there: nobody has its lock yet, so the request is left in the folder for the manager that
    will - by the start's own name, so it stops no other. Who was asked; None: none is being started."""
    path = os.path.abspath(path)
    run = _runs().get(path) or {}
    st = manager.read_state(path) or {}
    token = run["token"] if starting(path) is not None else None
    if token is None and st.get("far") and not st.get("ended") and not os.path.exists(study_lock.lock_file(path)):       # (another computer's start)
        token = st.get("token")
    if not token:
        return None
    atomic_write(study_lock._stop_file(path), json.dumps({"token": token, "now": now}))
    far = st.get("far")
    return {"by": study_lock.MANAGER, "pid": None, "host": run.get("computer") or study_lock.plain(far.get("computer") if isinstance(far, dict) else ""), "since": None, "round": None, "file": study_lock.lock_file(path)}


def start(path: str, ask: Dict[str, Any], name: str, run: Optional[Dict[str, Any]] = None) -> None:
    """The study's manager started on the computer `name` of the list; returns when it has the study's lock. Raises NotStarted,
    study_lock.StudyBusy and OSError: nothing runs there then. run: as `claim` gave it, whose caller says `arrived` himself."""
    path = os.path.abspath(path)
    mine = run is None
    run = run or claim(path, name)
    token, c = run["token"], named(run["computer"])
    there = path_there(c["folders"], path) if c else None
    started = False
    try:
        if c is None or there is None:                   # (taken out of the list since)
            raise NotStarted("no_computer", name=name)
        _unlink(job_file(path))
        atomic_write(manager.state_file(path), json.dumps({"token": token, "at": time.time(), "ask": ask, "ended": False,
                                                          "far": {"from": study_lock.host(), "computer": c["name"]}}, default=str))
        got = ask_there(c["ssh"], c["command"], {"do": "start", "study": there, "token": token, "version": VERSION, "from": study_lock.host()})
        said = got.get("answer") or {}
        if said.get("started"):
            started = True
            if not _until(lambda: _holds(path, token), SEEN_S):
                raise NotStarted("unseen", name=c["name"])
            return
        if "started" in said and said["started"] is None or not said and got["sent"]:       # nobody told: the lock does
            if _until(lambda: _holds(path, token), WATCH_S):
                started = True
                return
            raise NotStarted("dropped", name=c["name"], said=got.get("said") or "")
        code = str(said.get("code") or got.get("code") or "")
        values = {"ssh": c["ssh"], "version": VERSION, "said": "", **got, **(said.get("values") or {})}
        raise NotStarted("refused", why=code, values={k: v for k, v in values.items() if k not in ("answer", "sent", "code", "name")} | {"name": c["name"]}, name=c["name"],
                         said=words(code, **{k: v for k, v in values.items() if k not in ("code", "answer")}))
    finally:
        # nothing of it runs there: what was written here is taken away, when it is still this start's. The lock never is
        if not started:
            if (manager.read_state(path) or {}).get("token") == token:
                manager._remove(path)
            if (study_lock._read(study_lock._stop_file(path)) or {}).get("token") == token:
                _unlink(study_lock._stop_file(path))
            _remember(path, None, token)
        elif mine:
            arrived(path, token)


# ------------------------------------------------------------------ here: how it goes there

_SEEN: Dict[str, Dict[str, Any]] = {}          # study path here -> what was read of it last, and for how long its beat has not grown
_LOOKING: List[Optional[threading.Thread]] = [None]
_LOOK_LOCK = threading.Lock()
_NUMBERS = ("began", "ends_at", "ended_at", "at_once", "cores_per_run", "sent", "done", "failed", "left", "running", "round", "first_round")


def look(path: str) -> Dict[str, Any]:
    """One look at the study's lock and line. Life is the beat, by this computer's clock and only while it could be read."""
    path = os.path.abspath(path)
    now = time.monotonic()
    lock, job = study_lock._read(study_lock.lock_file(path)), study_lock._read(job_file(path))
    away = lock == {} or job == {} or lock is None and not os.path.isfile(path)
    had = _SEEN.get(path)
    if had is None:
        had = _SEEN[path] = {"key": None, "silent": 0.0, "last": now, "job": None, "lock": None, "off": 0.0, "gone": 0, "away": away, "starting": ""}
    passed, had["last"], had["away"] = min(now - had["last"], 1.5 * BEAT_S), now, away
    if away:
        return had
    lock, job = lock or None, job or None
    # (no lock yet: is it being started this moment?)
    state = manager.read_state(path) if lock is None else None
    had["starting"] = str(state.get("token")) if state and not state.get("ended") else ""
    if job is not None and lock is not None and job.get("token") != lock.get("token"):
        job = None                                       # (the line of a run before this one)
    key = ((lock or {}).get("token"), (job or {}).get("beat"))
    if key != had["key"]:
        if job is not None and number(job.get("now")) is not None and not (had["job"] is None and job.get("ended_at")):
            had["off"] = time.time() - job["now"]        # (one read for the first time after its end: how old it is nobody knows)
        had.update(key=key, silent=0.0, gone=0)
    else:
        had["silent"] += passed
        had["gone"] = had["gone"] + 1 if lock is None else 0
    had["lock"], had["job"] = lock, job
    return had


def _look_all(paths: List[str]) -> None:
    for p in paths:
        try:
            look(p)
        except OSError:
            pass


def view() -> List[Dict[str, Any]]:
    """The computers of the list, with what was started on them from here: [{name, ssh, known, cores, set, of, used, running, ended}], each
    row as the Runs page has them (jobs.view), with `study` the path HERE, `on`, `silent_s`, `away` (its folder cannot be read from here) and
    `can_take_back`. The folders are read beside this: one on a network that does not answer never holds the page."""
    runs = _runs()
    if runs:
        with _LOOK_LOCK:
            th = _LOOKING[0]
            if th is None or not th.is_alive():
                th = _LOOKING[0] = threading.Thread(target=_look_all, args=(list(runs),), daemon=True, name="far-look")
                th.start()
        th.join(0.5)
    all_ = computers()
    out = {c["name"]: {"name": c["name"], "ssh": c["ssh"], "command": c["command"], "folders": c["folders"], "known": False, "cores": None, "set": False, "of": c["checked"].get("cores"), "used": None,
                       "running": [], "ended": []} for c in all_}
    for path, run in runs.items():
        got = _SEEN.get(path)
        if got is None:
            continue
        job = got["job"] if (got["job"] or {}).get("token") == run["token"] else None
        lock = got["lock"] if (got["lock"] or {}).get("token") == run["token"] else None
        begins = got["starting"] == run["token"] or starting(path) is not None
        if not got["away"] and lock is None and not begins and not (job or {}).get("ended_at"):
            if got["lock"] is not None or got["gone"] > 1:               # its lock went (taken back elsewhere), or somebody else's run came after it
                if _remember(path, None, run["token"]) and job is not None:
                    _unlink(job_file(path))
                continue
        c = out.setdefault(run["computer"], {"name": run["computer"], "ssh": "", "command": "", "folders": [], "known": False, "cores": None, "set": False, "of": None, "used": None, "running": [], "ended": []})
        row = _row(path, run, got, job, lock)
        if begins and lock is None and not row["ended_at"]:
            row["state"] = "starting"
        c["ended" if row.get("ended_at") else "running"].append(row)
        cores = (job or {}).get("computer")
        if isinstance(cores, dict) and not row.get("ended_at") and got["silent"] < SILENT_S and not got["away"]:
            c.update(known=True, **{k: int(cores[k]) for k in ("cores", "of", "used") if number(cores.get(k)) is not None}, set=bool(cores.get("set")))
    return list(out.values())


def _row(path: str, run: Dict[str, Any], got: Dict[str, Any], job: Optional[Dict[str, Any]], lock: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    j = job or {}
    e: Dict[str, Any] = {k: number(j.get(k)) for k in _NUMBERS}
    for k in ("began", "ends_at", "ended_at"):
        if e[k] is not None:
            e[k] += got["off"]
    name = study_lock.plain(j.get("name"), 200) or os.path.basename(path).replace(studies.STUDY_SUFFIX, "")
    away = got["away"] or time.monotonic() - got["last"] > 3 * BEAT_S
    e.update(id="far-" + jobs.id_of(path), study=path, on=run["computer"], name=name, how=study_lock.plain(j.get("how"), 40) or None, error=study_lock.plain(j.get("error"), 4000, True) or None,
             stopping=bool(j.get("stopping")), silent_s=round(got["silent"]), away=away, held=lock is not None,
             limit={k: v for k, v in j["limit"].items() if k in ("rounds", "runs", "hours") and number(v) is not None} if isinstance(j.get("limit"), dict) else None,
             state="paused" if j.get("held") else "stuck" if j.get("stuck") else "running")
    e["can_take_back"] = lock is not None and not away and _silent(got, job)
    return e


def _silent(got: Dict[str, Any], job: Optional[Dict[str, Any]]) -> bool:
    return got["silent"] >= SILENT_S or (job or {}).get("how") == "died" and bool((job or {}).get("ended_at"))


def of_id(id_: str) -> Optional[str]:
    """The study's path here, of a row's id."""
    return next((p for p in _runs() if "far-" + jobs.id_of(p) == id_), None)


def dismiss(ids: List[str]) -> None:
    """Ended ones that were seen."""
    for i in ids:
        path = of_id(i)
        if path and (_SEEN.get(path) or {}).get("away"):       # (its folder was renamed, deleted or is not there: only our own line of it)
            _remember(path, None)
            _SEEN.pop(path, None)
        elif path and ((_SEEN.get(path) or {}).get("job") or {}).get("ended_at"):
            forget(path)


def take_back(path: str) -> None:
    """The one place where another computer's lock is removed, at the user's word: he knows that computer is off. Refused while there is a
    sign of life. Should it wake up after all, its manager finds that the lock is not its own and ends itself (`live_on`)."""
    path = os.path.abspath(path)
    got = look(path)
    lock, job, run = got["lock"], got["job"], _runs().get(path) or {}
    if got["away"]:
        raise NotDone("not_away")
    if lock is None:
        _remember(path, None)
        return
    if lock.get("host") == study_lock.host():
        raise NotDone("here")
    if lock.get("token") not in (run.get("token"), (job or {}).get("token")):
        raise NotDone("not_ours", said=study_lock.busy_text({**lock, "file": study_lock.lock_file(path)}))
    if not _silent(got, job):
        raise NotDone("alive", name=run.get("computer") or study_lock.plain(lock.get("host"), 80), seconds=int(SILENT_S))
    study_lock._remove_dead(study_lock.lock_file(path), lock)
    # it may have fallen asleep in the middle of a save, the lock looked at already: without its new file there is nothing to put in the study's place
    for f in atomic.unfinished(os.path.dirname(path), lock.get("pid")):
        _unlink(f)
    _unlink(study_lock._stop_file(path))
    if (manager.read_state(path) or {}).get("token") == lock.get("token"):
        manager._remove(path)
    _unlink(job_file(path))
    _SEEN.pop(path, None)
    _remember(path, None)


# ------------------------------------------------------------------ here: is a computer fit for it?

NOT_REACHED = ("no_ssh", "ssh", "late", "unknown_host", "no_answer", "host_key", "host_changed", "password")
NEEDED = ("reached", "there", "folder", "stays")       # without these a study cannot run there


def check(ssh: str, command: str, here: str, there: str, study_path: str = "", name: str = "") -> Dict[str, Any]:
    """{steps: [{key, ok, code, values, text}], ok}: one after the other - reached, there (the program, its version), folder (a file written
    here is read there), program (the study's files there), stays (a program goes on after the link closes), clock."""
    steps: List[Dict[str, Any]] = []

    def say(key: str, ok: bool, code: str = "", **values: Any) -> bool:
        steps.append({"key": key, "ok": ok, "code": code, "values": values, "text": words(code, **values) if code else ""})
        return ok

    def done() -> Dict[str, Any]:
        return {"steps": steps, "ok": all(any(x["key"] == k and x["ok"] for x in steps) for k in NEEDED)}

    try:
        d = asked(name or "x", ssh, command, here, there)
        folders = [{"here": d["here"], "there": d["there"]}]
        if study_path and path_there(folders, study_path) is None:
            raise Mistyped("folder", "not_in", here=d["here"])
    except Mistyped as e:
        say(e.step, False, e.code, **e.info)
        return done()
    got = ask_there(d["ssh"], d["command"], {"do": "hello"})
    him = got.get("answer") or {}
    why = got.get("code") or "no_program_answer"
    if not him and why in NOT_REACHED:
        say("reached", False, why, ssh=d["ssh"], said=got.get("said") or "", seconds=got.get("seconds"))
        return done()
    say("reached", True)
    if not him:
        say("there", False, why, said=got.get("said") or "", version=VERSION)
        return done()
    if him.get("version") != VERSION:
        say("there", False, "version", there=him.get("version"), here=VERSION)
        return done()
    if him.get("host") == study_lock.host():
        say("there", False, "same_name", host=him.get("host"))
        return done()
    if name and (same := _namesake(name, him.get("host"))):
        say("there", False, "same_host", host=him.get("host"), name=same)
        return done()
    say("there", True, version=him.get("version"), host=him.get("host"), platform=him.get("platform"), cores=him.get("cores"))

    token, second = secrets.token_hex(8), secrets.token_hex(8)
    probe = os.path.join(d["here"], f".sv-check-{token}")
    try:
        try:
            if not os.path.isdir(d["here"]):
                raise OSError
            atomic_write(probe, token)
        except OSError:
            say("folder", False, "folder_here", path=d["here"])
            return done()
        got = ask_there(d["ssh"], d["command"], {"do": "look", "probe": path_there(folders, probe), "token": token, "second": second,
                                               "study": path_there(folders, study_path) if study_path else None})
        a = got.get("answer") or {}
        if a.get("read") != token:
            say("folder", False, "folder", here=d["here"], path=d["there"], said=got.get("said") or "")
            return done()
        if not a.get("wrote"):
            say("folder", False, "folder_write", path=d["there"])
            return done()
        say("folder", True, path=d["there"])
        if study_path:
            gone = [str(x) for x in a.get("missing") or []]
            say("program", not gone, "missing" if gone else "", **({"files": ", ".join(gone)} if gone else {}))
        end = time.monotonic() + STAYS_S + 20
        stayed = False
        while not stayed and time.monotonic() < end:
            try:
                stayed = read_text(probe + ".there") == second
            except OSError:
                pass
            if not stayed:
                time.sleep(0.2)
        say("stays", stayed, "" if stayed else "stays")
        off = abs(float(a.get("clock") or 0))
        say("clock", off <= CLOCK_S, "" if off <= CLOCK_S else "clock", **({"seconds": round(off)} if off > CLOCK_S else {}))
    finally:
        _unlink(probe)
        _unlink(probe + ".there")
    out = done()
    if out["ok"]:
        _CHECKED[(d["ssh"], d["command"], d["here"], d["there"])] = {"at": time.time(), "version": him.get("version"), "host": him.get("host"), "platform": him.get("platform"), "cores": him.get("cores")}
    return out


# ------------------------------------------------------------------ there: the answer to one question

def answer(q: Dict[str, Any]) -> Dict[str, Any]:
    """`study _far`, on the other computer."""
    if q.get("do") == "hello":
        return {"version": VERSION, "host": study_lock.host(), "platform": platform.platform(), "cores": os.cpu_count() or 1}
    if q.get("do") == "look":
        return _look_there(q)
    if q.get("do") == "start":
        return _start_there(os.path.abspath(str(q["study"])), str(q["token"]), q)
    return {"code": "old_version", "values": {}}


def _spawn(args: List[str], log: Optional[str]) -> subprocess.Popen:
    """A process of this program that goes on when the link closes: a session of its own, nothing of the link's to read or write."""
    env, cwd = manager.way_in()
    how = manager.of_its_own()
    with open(log or os.devnull, "wb") as out:
        def go(**more: Any) -> subprocess.Popen:
            return subprocess.Popen([*basics.study_cli(), *args], cwd=cwd, env=env, stdout=out, stderr=subprocess.STDOUT, **{**how, **more})
        if sys.platform != "win32":
            return go()
        try:                                             # (Windows' SSH server ends what is in its job; not every job lets go)
            return go(creationflags=how["creationflags"] | subprocess.CREATE_BREAKAWAY_FROM_JOB)
        except OSError:
            return go()


def _start_there(path: str, token: str, q: Dict[str, Any]) -> Dict[str, Any]:
    def no(code: str, **values: Any) -> Dict[str, Any]:
        return {"started": False, "code": code, "values": values}
    if q.get("version") != VERSION:
        return no("version", there=VERSION, here=q.get("version"))
    if q.get("from") == study_lock.host():
        return no("same_name", host=study_lock.host())
    if not _until(lambda: os.path.isfile(path), TOKEN_S / 2):
        return no("no_study", path=path)
    if not _until(lambda: (manager.read_state(path) or {}).get("token") == token, TOKEN_S):
        return no("overtaken")
    try:
        proc = _spawn(["_manage", path, token, "far"], manager.state_file(path, "rounds.log"))
    except OSError as e:
        return no("folder_write" if isinstance(e, PermissionError) else "ended", path=os.path.dirname(path), said=str(e))
    outside.behind(proc.pid)
    _until(lambda: _holds(path, token) or proc.poll() is not None, LOCK_S)
    if _holds(path, token):
        return {"started": True, "pid": proc.pid, "host": study_lock.host()}
    code = proc.poll()
    if code is None:                                     # (still on its way: the lock will say)
        return {"started": None}
    if code == 2:
        other = study_lock.runner(path)
        return no("busy", said=study_lock.busy_text(other)) if other else no("overtaken")
    if code == NO_LOCK:
        return no("folder_write", path=os.path.dirname(path))
    return no("ended", said=_last(basics._tail(manager.state_file(path, "rounds.log"))) or f"exit code {code}")


def _look_there(q: Dict[str, Any]) -> Dict[str, Any]:
    probe = str(q["probe"])
    out: Dict[str, Any] = {"read": None, "wrote": False, "missing": [], "clock": 0.0}

    def read() -> bool:
        try:
            out["read"] = read_text(probe)
        except (OSError, ValueError):
            return False
        return out["read"] == q["token"]
    if not _until(read, TOKEN_S / 2):
        return out
    mine = f"{probe}.{os.getpid()}"
    try:
        with open(mine, "w", encoding="ascii") as f:
            f.write("x")
        now = time.time()
        out.update(wrote=True, clock=now - os.path.getmtime(mine))
    except OSError:
        return out
    finally:
        _unlink(mine)
    if q.get("study"):
        out["missing"] = _missing(str(q["study"]))
    try:
        _spawn(["_far", "stay", probe, str(q["second"])], None)
    except OSError:
        pass
    return out


def _missing(path: str) -> List[str]:
    """The files the study names that this computer does not have: its program, its tables."""
    try:
        s = studies.load(path)
    except (OSError, ValueError):
        return [path]
    try:
        prog = calls.program_file(s)
    except (basics.LauncherError, ValueError):
        prog = None
    names = [str(prog.get("folder_gone") or prog["path"])] if prog and prog["found"] is False else []
    return list(dict.fromkeys([*names, *(x["full"] for x in study_files.missing(s))]))


def stay(probe: str, second: str) -> None:
    """Whether a program goes on after the link closed: it says so three seconds later, if somebody still waits for it."""
    time.sleep(STAYS_S)
    if os.path.exists(probe):
        atomic_write(probe + ".there", second)


# ------------------------------------------------------------------ there: in the manager

def take(path: str, token: str) -> bool:
    """The study's lock, taken by the manager itself: the exclusive create is the one step that decides. A program that only looks holds it
    for a moment: waited for. False: no file can be made in the folder. Raises StudyBusy."""
    end = time.monotonic() + TOKEN_S
    while True:
        try:
            return bool(study_lock.acquire(path, token=token, by=study_lock.MANAGER))
        except study_lock.StudyBusy as e:
            if e.info.get("by") == study_lock.MANAGER or time.monotonic() > end:
                raise
            time.sleep(0.2)


def beside(path: str, token: str) -> Dict[str, Any]:
    return {"beside": job_file(path), "token": token}


def live_on(path: str, token: str, entry: Dict[str, Any]) -> None:
    """Beside the rounds, until they end: a beat for the computer that looks - and, should the lock be another's or gone (it was taken back
    while this computer slept), the end of everything here. Asked by the clock, and before anything is started and each save of the study:
    a computer that wakes up does the next thing before the clock looks."""
    def still() -> None:
        file = study_lock.lock_file(path)
        info = study_lock._read(file)
        if info is None and os.path.isfile(path):        # (a folder that is not there now says nothing)
            time.sleep(0.05)
            info = study_lock._read(file)                # (our own lock is written anew at each round)
            lost = info is None and os.path.isfile(path)
        else:
            lost = bool(info) and (info or {}).get("token") not in (None, token)
        if lost and study_lock.held(path):               # (else: let go of by the manager itself, as it ended)
            _lost(path, entry)
    study_lock.STILL_MINE[os.path.realpath(path)] = still
    atomic.BEFORE_REPLACE[os.path.realpath(path)] = still    # (a computer may fall asleep between that and the write)
    outside.BEFORE.append(still)

    def go() -> None:
        beat = time.monotonic()
        while study_lock.held(path):
            still()
            if time.monotonic() - beat >= BEAT_S:
                beat = time.monotonic()
                try:
                    jobs.beside(dict(entry))
                except (OSError, ValueError, RuntimeError):       # (the next beat says it)
                    pass
            time.sleep(LOST_LOOK_S)
    threading.Thread(target=go, daemon=True, name="far-live").start()


def _lost(path: str, entry: Dict[str, Any]) -> None:
    jobs.write({**entry, "beside": None, "ended_at": time.time(), "how": "stopped", "error": "The study was taken back by the computer that started it here."})
    try:
        print("The study was taken back: its lock is not this manager's any more. Its runs are ended.", flush=True)
    except (OSError, ValueError):                        # (its log's disk is full: it ends all the same)
        pass
    # last, and no `.saving` is made from here on: another thread of this process may be about to save
    study_lock.MAKING.acquire(timeout=5)
    saving = os.path.join(os.path.dirname(os.path.realpath(path)), f".{os.path.basename(path)}.saving")
    by = study_lock._read(saving) or {}
    if by.get("pid") == os.getpid() and by.get("host") == study_lock.host():
        _unlink(saving)
    outside.STARTING.acquire(timeout=5)                  # one that is being started is this process's child and in the list, and no other will be
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(os.getpid())], capture_output=True, timeout=20, **outside.quiet())
    else:
        for proc in list(outside.STARTED):
            try:
                if proc.poll() is None:
                    os.killpg(proc.pid, signal.SIGKILL) if os.getpgid(proc.pid) == proc.pid else proc.kill()
            except OSError:
                pass
        if os.getpgrp() == os.getpid():
            os.killpg(0, signal.SIGKILL)
    os._exit(1)
