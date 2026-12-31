"""Rule U: what a round of hours needs beside running - kept in the round's folder while it runs, so that another program,
or the app opened again after a crash, can tell what happened.

    round_<k>/runs.jsonl   a line when the round is sent, when a run starts (its process) and when it ends (its code), and
                           when the round pauses. submit.json is written at the round's start and end only; a runner that
                           is killed never writes the end - from these lines the round is ended for it (`settle`).

`settle` is the whole of U1: a round sent from here whose runner is gone is stopped, with the codes and times known, and the
loop goes on with exactly the runs that have no result. The rest is what the lines are good for: which runs run now, how
long they take (the estimate), one that takes much longer than the others, five equal failures at the start.
"""
from __future__ import annotations

import errno
import json
import os
import re
import shutil
import subprocess
import threading
from typing import Any, Dict, List, Optional, Set

from svcore import study_lock
from svcore.launch import basics, outside

JOURNAL = "runs.jsonl"
SAME_FAILURES = 5                       # so many first failures alike, and nothing good yet: the round pauses
NO_ROOM = 5_000_000                     # bytes free: a run that failed with less was the disk's fault
LOG_HEAD = LOG_TAIL = 1_000_000         # U7: a run's log keeps its first and its last part
_LOCK = threading.Lock()


# ------------------------------------------------------------------ the lines

def write(rdir: str, **line: Any) -> None:
    """One more line. A disk that is full or a folder that is gone loses the line, never the run."""
    try:
        with _LOCK, open(os.path.join(rdir, JOURNAL), "a", encoding="utf-8") as f:
            f.write(json.dumps(line) + "\n")
    except OSError:
        pass


def read(rdir: str) -> Dict[str, Any]:
    """The lines since the round was last sent: {runs: {key: {t0, t1, code, pid, born}}, paused, sent}."""
    out: Dict[str, Any] = {"runs": {}, "paused": None, "sent": None}
    try:
        with open(os.path.join(rdir, JOURNAL), encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        return out
    for text in lines:
        try:
            x = json.loads(text)
        except ValueError:                               # cut off by the crash
            continue
        if "sent" in x:
            out = {"runs": {}, "paused": None, "sent": x["sent"]}
        elif "paused" in x:
            out["paused"] = x["paused"]
        elif "run" in x:
            r = out["runs"].setdefault(x["run"], {})
            if "t0" in x:
                # (a tried run that is counted is written whole, in one line: its end is not still to come)
                r.update(t0=x["t0"], t1=x.get("t1"), code=x.get("code"), pid=x.get("pid"), born=x.get("born"))
            else:
                r.update(t1=x["t1"], code=x["code"])
    return out


def times(rdir: str) -> Dict[str, List[Optional[float]]]:
    """Run -> [started, ended], as launcher._TIMES has them in the program that runs the round."""
    return {k: [r.get("t0"), r.get("t1")] for k, r in read(rdir)["runs"].items()}


def _alive(r: Dict[str, Any]) -> bool:
    pid = r.get("pid")
    if not pid or r.get("t1") or study_lock.other_boot(r.get("boot")) or not study_lock._pid_alive(int(pid)):
        return False
    born = study_lock._born(int(pid))
    return not (born and r.get("born") and born != r["born"])


# ------------------------------------------------------------------ U1: the runner is gone

SENDING: Dict[str, int] = {}            # round folder -> the thread that is sending it now (its pool is not up yet)


def here() -> Dict[str, Any]:
    """Who runs a round's runs, for its record."""
    return {"pid": os.getpid(), "host": study_lock.host(), "born": study_lock._born(os.getpid()), "boot": study_lock.boot()}


def _gone(s: Any, rdir: str, rec: Dict[str, Any]) -> bool:
    """The round was sent from a PC's own pool (or wrapper) and nobody runs it any more. A farm's round is not ours to end."""
    own = rec.get("here")
    if rec.get("finished") or rec.get("ended") or not rec.get("started"):
        return False
    if own is None and not (basics.workers(s) or rec.get("run_as") == "wrapper"):
        return False
    key = os.path.abspath(rdir)
    th = basics._RUNNING.get(key)
    if key in SENDING or (th is not None and th.is_alive()):
        return False
    if s.path and study_lock.runner(s.path) is not None:                 # another program has the study: its round
        return False
    if own is None or own.get("pid") == os.getpid() and own.get("born") in (None, study_lock._born(os.getpid())):
        return True
    if own.get("host") != study_lock.host():                             # cannot be looked up from here; its lock is gone
        return (study_lock.held(s.path) or not os.path.exists(study_lock.lock_file(s.path))) if s.path else False      # (or it is ours now: taken to end the round)
    return not _alive(own)


def settle(s: Any, r: Any, rdir: str, rec: Dict[str, Any]) -> Dict[str, Any]:
    """The round's record, ended for a runner that is gone: the codes and times its lines tell, `stopped_at` when a run
    never ended - what has no result is then sent again, and only that. In memory also when it cannot be written."""
    if not _gone(s, rdir, rec):
        return rec
    j = read(rdir)
    codes = {**(rec.get("exit_codes") or {}), **{k: v["code"] for k, v in j["runs"].items() if v.get("code") is not None}}
    last = max([float(rec["started"]), *(float(v[t]) for v in j["runs"].values() for t in ("t0", "t1") if v.get(t))])
    want = {p.table for p in r.proposals} if rec.get("mode") == "round" else {p.run_id for p in r.proposals}
    whole = want <= set(codes) and basics.STOPPED not in codes.values()
    rec = {**rec, "exit_codes": codes, "times": {**(rec.get("times") or {}), **{k: [v.get("t0"), v.get("t1")] for k, v in j["runs"].items() if v.get("t1")}},
           "finished": last, "timed_out": sorted(k for k, c in codes.items() if c == basics.TIMED_OUT),
           # the runs that had started: a file one of them left may be half of one
           "cut": sorted(k for k, v in j["runs"].items() if v.get("code") is None),
           **({} if whole else {"stopped_at": last, "interrupted": {"at": last, "why": rec.get("halted") or "closed"}})}
    try:
        with basics._RECORD_LOCK:
            now = basics._read_record(rdir)
            if now.get("finished") or now.get("ended"):                  # ended by its own runner after all
                return now
            basics._write_record(rdir, rec)
    except OSError:
        pass
    try:
        basics._note(rdir, f"round {r.round}: the program that ran it is gone; " + ("every run had ended" if whole else "what has no result is not run"))
    except OSError:                                                      # the disk is full still
        pass
    return rec


def cut_off(rec: Dict[str, Any], rid: Optional[str], path: str) -> bool:
    """A file left by a run that never ended is whole only when its last line is: the power went while it was written - or
    its program, still going without the app, writes it now."""
    cut = rec.get("cut")
    if not cut or (rid is not None and rid not in cut) or not path.lower().endswith((".csv", ".txt", ".tsv", ".dat")):
        return False
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            if not f.tell():
                return True
            f.seek(-1, os.SEEK_END)
            return f.read(1) != b"\n"
    except OSError:
        return True


def end_leftovers(rdir: str, keys: Any) -> int:
    """The programs of a runner that is gone may go on by themselves: before their runs are sent again they are ended, so a
    run is never two programs writing one file."""
    n = 0
    for k, r in read(rdir)["runs"].items():
        if k not in keys or not _alive(r):
            continue
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(r["pid"])], capture_output=True, timeout=10, **outside.quiet())
            else:
                os.kill(int(r["pid"]), 15)
                for _ in range(30):
                    if not _alive(r):
                        break
                    outside.sleep(0.1)
                else:
                    os.kill(int(r["pid"]), 9)
            n += 1
        except (OSError, subprocess.TimeoutExpired):
            pass
    return n


def is_full(e: BaseException) -> bool:
    return isinstance(e, OSError) and (e.errno == errno.ENOSPC or getattr(e, "winerror", None) in (39, 112))


def disk_said(e: BaseException, folder: str = "") -> str:
    """An error for the user: a full disk in words (never "[Errno 28]"), anything else as it is."""
    if isinstance(e, OSError) and is_full(e):
        return disk_full(folder or os.path.dirname(str(e.filename or "")))
    return str(e)


def disk_full(folder: str) -> str:
    return (f"The disk is full ({folder or 'the study folder'}): the round has stopped, and what came back is kept. Make room, then "
            "run again: only the runs that are missing are run.")


# ------------------------------------------------------------------ U6: a bad start

_NUMBER = re.compile(r"[-+]?(?:[0-9]+(?:[.][0-9]*)?|[.][0-9]+)(?:[eE][-+]?[0-9]+)?|\b(?:nan|inf)\b", re.I)


def alike(said: str) -> str:
    """A message with its numbers taken out, whole ones and 1.5 and 2e-3 alike: two failures that differ in no more than those are one failure."""
    return _NUMBER.sub("#", said)[:200]


class Watch:
    """The round being sent, run by run: five first failures alike pause it, a full disk stops it. Not when the program has
    worked in this study and the failures are all at one value that never did (Kd = 18): that is the value, not the night - the
    others of the round go on, and one that fails elsewhere too pauses it."""

    def __init__(self, rdir: str, stop: threading.Event, values: Optional[Dict[str, Dict[str, Any]]] = None,
                 worked: Optional[List[Dict[str, Any]]] = None):
        self.rdir, self.stop = rdir, stop
        self.values, self.worked = values or {}, worked or []       # each run's inputs; those of the runs that gave a result before
        self.failed: List[str] = []
        self.good = 0
        self.alike: List[str] = []
        self.words: Set[str] = set()
        self.first = True                               # until something good, a different failure, or "go on anyway"
        self.paused: Optional[Dict[str, Any]] = None
        self.halted = ""
        self.lock = threading.Lock()

    def gate(self) -> None:
        """Before a run starts: waits while the round is paused (Stop ends the wait)."""
        while self.paused is not None and not outside.wait(self.stop, 0.2):
            pass

    def ended(self, key: str, code: int, said: str) -> int:
        """After a run: its code, STOPPED when it was the disk that failed it (then it is sent again with the others)."""
        if code in (basics.STOPPED,) or self.stop.is_set():
            return code
        with self.lock:
            if code == 0:
                self.good, self.first = self.good + 1, False
                return code
            if _free(self.rdir) < NO_ROOM:
                self.halted = "disk_full"
                self.stop.set()
                return basics.STOPPED
            if self.first:
                why = f"{code}|{alike(said)}"
                self.words = {said} if not self.alike or self.alike[-1] != why else {*self.words, said}
                self.alike = [*self.alike, why] if not self.alike or self.alike[-1] == why else [why]
                self.first = len(set(self.alike)) == 1
                self.failed = [*self.failed, key] if len(self.alike) > 1 else [key]
                if len(self.alike) >= SAME_FAILURES and self.paused is None and not self._one_value():
                    self.paused = {"why": "same_failure", "runs": len(self.alike), "said": said, "exit": code, "at": outside.now(),
                                   "differ": len(self.words) > 1,         # (told: alike but for the numbers in the message)
                                   **({"start": start} if (start := outside.never_started(said)) else {})}
                    write(self.rdir, paused=self.paused)
        return code

    def _one_value(self) -> bool:
        """What failed so far has one value in common that no run with a result ever had."""
        bad = [self.values[k] for k in self.failed if k in self.values]
        if not self.worked or len(bad) < len(self.failed):
            return False
        return any(all(v.get(c) == x for v in bad) and not any(v.get(c) == x for v in self.worked) for c, x in bad[0].items())

    def go_on(self) -> None:
        with self.lock:
            self.first, self.alike, was, self.paused = False, [], self.paused, None
        if was is not None:
            write(self.rdir, paused=None)


WATCHES: Dict[str, Watch] = {}


def _free(folder: str) -> int:
    try:
        return shutil.disk_usage(folder).free
    except OSError:
        return NO_ROOM


# ------------------------------------------------------------------ U7: a run's log

def pump(src: Any, dst: Any) -> threading.Thread:
    """A run's output into its log: the first LOG_HEAD bytes, and the last LOG_TAIL of what comes after (written again now and
    then, so the log can be read while the run goes on). dst: the log, open for reading and writing in bytes."""
    def job() -> None:
        head = dst.tell() + LOG_HEAD
        tail, left_out, at, shown = bytearray(), 0, None, 0.0

        def show() -> None:
            dst.seek(at)
            dst.truncate()
            dst.write(f"\n... {left_out:,} bytes left out ...\n".encode() if left_out else b"")
            dst.write(bytes(tail))
            dst.flush()
        try:
            while True:
                b = src.read1(65536)
                if not b:
                    break
                if at is None:
                    room = max(0, head - dst.tell())
                    dst.write(b[:room])
                    dst.flush()
                    b = b[room:]
                    if not b:
                        continue
                    at = dst.tell()
                tail += b
                if len(tail) > LOG_TAIL:
                    left_out += len(tail) - LOG_TAIL
                    del tail[: len(tail) - LOG_TAIL]
                if outside.tick() - shown > 1.0:
                    show()
                    shown = outside.tick()
            if at is not None:
                show()
        except (OSError, ValueError):                    # the disk is full, or the log was closed: the run still ends
            try:
                while src.read1(65536):
                    pass
            except (OSError, ValueError):
                pass
    th = threading.Thread(target=job, daemon=True, name="run-log")
    th.start()
    return th
