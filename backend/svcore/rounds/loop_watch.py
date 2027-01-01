"""The rounds seen from outside the loop: what runs here, a round handed to a manager process or to another computer, and the refusals."""
from __future__ import annotations

import os
import re
import threading
from dataclasses import replace
from typing import Any, Callable, Dict, List, Optional, Set

from svcore import launcher as L
from svcore.launch import jobs, manager, outside, pace, remote
from svcore import study as studies
from svcore import study_lock, sweeps_common
from svcore.rounds import loop_state, loop_goal


def last_said(s: studies.Study) -> Optional[Dict[str, Any]]:
    """The last round that was sent, as it is now: {round, sent, back, stopped} - what every notice of a round's end is made of."""
    r = next((x for x in reversed(s.history) if not L.only_written(s, x)), None)
    if r is None:
        return None
    states = [p.state for p in r.proposals]
    return {"round": r.round, "sent": len(states), "back": states.count("done"), "stopped": bool(L._read_record(L.round_dir(s, r)).get("stopped_at"))}


def _error_now(s: studies.Study) -> str:
    """How the last start ended, while it is still so: "No run of round 1 gave a result" is not said once some of it came back (sent again, read later)."""
    text = loop_goal.ERRORS.get(loop_state._key(s), "")
    m = _NONE_BACK.match(text)
    if m and any(r.round == int(m[1]) and any(p.state == "done" for p in r.proposals) for r in s.history):
        loop_goal.ERRORS.pop(loop_state._key(s), None)
        return ""
    return text


def _looking(s: studies.Study, late: Dict[int, float]) -> Optional[Dict[str, Any]]:
    """The last round, while results of it may still land: {round, sent, back, seconds}. Until then nothing is said to have given no result."""
    last = last_said(s)
    at = late.get(last["round"]) if last else None
    return {"round": last["round"], "sent": last["sent"], "back": last["back"], "seconds": int(at)} if last and at is not None else None


def running_here() -> List[Dict[str, Any]]:
    """U2: the rounds this app runs now, for the question before it closes: {study, name, round, sent, done, left, ends_at,
    background: they can go on without the app, begin: it only waits to begin - for what}."""
    out = []
    apart = manager.listed()
    here = [p for p, th in list(loop_state._RUN.items()) if th.is_alive() or any(t.is_alive() and d.startswith(os.path.dirname(p) + os.sep) for d, t in list(L._RUNNING.items()))]
    for path in dict.fromkeys([*here, *apart]):
        try:
            s = studies.load(path)
            n = pace.now_of(s)
        except (OSError, ValueError, L.LauncherError):
            n, s = None, studies.Study()
        out.append({"study": path, "name": s.name or os.path.basename(path).replace(studies.STUDY_SUFFIX, ""), "round": n["round"] if n else 0,
                    "sent": n["sent"] if n else 0, "done": n["done"] if n else 0, "left": n["running"] + n["waiting"] if n else 0,
                    "ends_at": ((n or {}).get("estimate") or {}).get("ends_at"), "background": path in apart, "begin": _waiting(path) if path in apart else None,
                    "limit": (jobs.read(jobs.id_of(path)) or {}).get("limit") if path in apart else None})
    return out


def _waiting(path: str) -> Optional[Dict[str, Any]]:
    """In the app: what its manager of this study waits for before it begins; None: it has begun."""
    e = jobs.read(jobs.id_of(path)) or {}
    return e.get("begin") if not e.get("ended_at") else None


def rounds_running(waiting: bool = False) -> bool:
    """Rounds run here. One that only waits to begin does so without the app and holds nothing up; waiting: it counts too."""
    return any(th.is_alive() for th in [*loop_state._RUN.values(), *L._RUNNING.values()]) or any(waiting or not _waiting(p) for p in manager.listed())


def stop_all(wait_s: float = 30.0, waiting: bool = True) -> None:
    """U2 *Stop, go on later*: every round here ended now, and its end written - the next press runs what is missing. waiting: those
    that wait to begin are taken back too (an update replaces the program they would run); False: they go on waiting."""
    for path in manager.listed():
        if waiting or not _waiting(path):
            study_lock.ask_stop(path, now=True)
    for path, th in list(loop_state._RUN.items()):
        if th.is_alive():
            loop_state._STOP[path] = True
            try:
                L.stop_now(studies.load(path))
            except (OSError, ValueError, L.LauncherError):
                continue
    end = outside.now() + wait_s
    while rounds_running(waiting) and outside.now() < end:
        outside.sleep(0.1)


def let_go() -> None:
    """U2 *Go on in the background*: the app closes, the rounds of its manager processes go on."""
    manager.let_go()


def refuse_other(s: studies.Study) -> None:
    """Refused while another program runs the study (an act that takes no lock of its own)."""
    other = study_lock.runner(s.path) if s.path else None
    if other:
        raise loop_state.Busy(study_lock.StudyBusy(other), s.path)


class Refused(L.LauncherError):
    """What the manager could not start, in the words and the code it said."""

    def __init__(self, text: str, code: Optional[str]):
        super().__init__(text)
        self.code = code


def _apart(s: studies.Study, measure_fn: Optional[loop_state.Measure] = None) -> bool:
    """A process of its own runs it: not a test's study on its own clock (SV_ROUNDS_IN_PROCESS), a measure only this process
    has, or a recording of this process's."""
    return (bool(s.path) and not os.environ.get("SV_ROUNDS_IN_PROCESS")
            and (measure_fn is None or getattr(measure_fn, "__module__", "") == "svcore.demo") and not _recording(s))


def _apart_or_refused(s: studies.Study, measure_fn: Optional[loop_state.Measure] = None) -> bool:
    """`_apart`; a study that is to run on another computer never runs here instead."""
    apart = _apart(s, measure_fn)
    if remote.chosen(s) and not apart:
        raise remote.NotStarted("not_apart", name=remote.chosen(s))
    return apart


def _claim_there(s: studies.Study) -> Optional[Dict[str, Any]]:
    """The study is about to be started on the computer it says; None: it runs here."""
    try:
        return remote.claim(s.path, remote.chosen(s)) if remote.chosen(s) else None
    except study_lock.StudyBusy as e:
        raise loop_state.Busy(e) from None


def _start_there(s: studies.Study, ask: Dict[str, Any], run: Dict[str, Any], then: Optional[Callable[[], Any]] = None) -> Any:
    """Started by SSH, which takes seconds or, when nobody answers, more than a minute: no lock of this process is held meanwhile. then: what
    is still read of it before anybody else may."""
    path = os.path.abspath(s.path)
    try:
        remote.start(path, ask, run["computer"], run)
        return then() if then else None
    except study_lock.StudyBusy as e:
        raise loop_state.Busy(e) from None
    except OSError as e:
        raise L.LauncherError(f"The rounds could not be started: {e.strerror or e}. Nothing was run.") from None
    finally:
        remote.arrived(path, run["token"])


def take_back(path: str) -> None:
    """The study another computer had is this one's to run again (remote.take_back): its round is a stopped one."""
    path = os.path.abspath(path)
    with loop_goal._hear(path):
        remote.take_back(path)
        loop_goal.ERRORS.pop(path, None)
        loop_goal._LOOKED.pop(path, None)
        loop_goal.settle(path)


def _wait_free(s: studies.Study) -> None:
    """The study is this process's to hand to a manager: a look that holds it for a moment (settle) is waited for; a round
    this process itself runs is not."""
    end = outside.tick() + 10
    while study_lock.held(s.path) and loop_state._key(s) not in _SENDING and outside.tick() < end:
        outside.sleep(0.05)
    if study_lock.held(s.path):
        raise L.LauncherError("A round is already running.")


def _start_manager(s: studies.Study, ask: Dict[str, Any]) -> bool:
    """False: a folder no lock can be made in - this process runs it."""
    try:
        with loop_goal._hear(s.path):                # (nobody takes what is being written for what an old manager left)
            started = manager.start(s.path, ask)
            if started:
                remote.forget(s.path)      # (what ran on another computer before is not this one's line any more)
            return started
    except study_lock.StudyBusy as e:
        raise loop_state.Busy(e, s.path) from None
    except OSError as e:
        raise L.LauncherError(f"The rounds could not be started: {e.strerror or e}. Nothing was run.") from None


def send(s: studies.Study, start: Callable[[], Dict[str, Any]], ask: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """A round handed over outside the loop (Send, Re-run failed): the study is this program's until the round's runs
    here have ended. ask: the same as words, for the app - a manager process does it then, and `start`'s answer (or its
    refusal) is this call's."""
    if ask is not None and _apart_or_refused(s):
        with loop_state._LOCK:
            if loop_goal.busy(s):
                raise loop_state._running_already(s)
            _wait_free(s)
            path = os.path.abspath(s.path)
            there = _claim_there(s)
            if there is None:
                loop_goal._hear(path).acquire()                 # (nobody takes what the manager says before this call has its answer; the other studies' pages go on)
                try:
                    apart = _start_manager(s, ask)
                except BaseException:
                    loop_goal._hear(path).release()
                    raise
        if there is not None:
            return _start_there(s, ask, there, lambda: _answered(path, 40))      # (a network folder may show neither for a moment)
        try:
            if apart:
                return _answered(path)
        finally:
            loop_goal._hear(path).release()
    lock = loop_state.runner(s)
    lock.__enter__()
    k: Optional[int] = None
    try:
        out = start()
        k = out.get("round") if isinstance(out, dict) else None
    except BaseException:
        lock.__exit__(None, None, None)
        raise

    def end() -> None:
        try:
            _followed(s, k)
        finally:
            _SENDING.discard(loop_state._key(s))
            lock.__exit__(None, None, None)
    _SENDING.add(loop_state._key(s))
    if L.running(s, k):
        threading.Thread(target=end, daemon=True, name="sweep-runner").start()
    else:
        end()
    return out


def _answered(path: str, looks: int = 0) -> Dict[str, Any]:
    """What a manager answers to `send`; one that is gone without an answer is looked for `looks` times more."""
    unseen = 0
    while True:
        going = manager.alive(path) or study_lock.runner(path) is not None          # (asked first: one that ends between the two is read again)
        said = manager.read_state(path) or {}
        if isinstance(said.get("answer"), dict):
            return said["answer"]
        if "refused" in said:
            raise Refused(study_lock.plain(said["refused"], 4000, True), study_lock.plain(said.get("code"), 60) or None)
        unseen = 0 if going else unseen + 1
        if unseen > looks:
            raise L.LauncherError(loop_goal.ENDED_UNSAID)
        outside.sleep(0.05)


def _followed(s: studies.Study, k: Optional[int]) -> None:
    """The runs handed over, waited for, and their round read with its point."""
    while L.running(s, k):
        outside.sleep(0.2)
    _point_of_sent(s, k)


def _job_send(s: studies.Study, ask: Dict[str, Any], said: Dict[str, Any]) -> None:
    """In the manager: what `send` was asked, its answer told to the app at once, then the runs followed to their end."""
    key = loop_state._key(s)
    try:
        st = studies.load(s.path)
        if ask["send"] == "submit":
            out = L.submit(st, ask.get("round"), wait=False, clean=ask.get("clean"))
        else:
            out = L.rerun_failed(st, ask.get("round"), only=set(ask["only"]) if ask.get("only") else None)
    except (L.LauncherError, OSError, ValueError) as e:
        said.update(refused=str(e), code=getattr(e, "code", None))
        return
    said["answer"] = out
    manager.tell(key, said)
    if out.get("round") and key in loop_state._ENTRY:
        loop_state._ENTRY[key]["round"] = out["round"]
        loop_state._list(key, os.path.abspath(L.round_dir(st, L.get_round(studies.load(s.path), out["round"]))))
    _followed(st, out.get("round"))


_SENDING: Set[str] = set()                  # studies whose round was handed over and is not read to its end yet (progress says running)


def _point_of_sent(s: studies.Study, sent: Optional[int] = None) -> None:
    """A round handed over by hand has ended here: read as the loop reads its own, with its point - the best after it and the goal
    it was judged by. Nothing of it back, or it cannot be ranked: no point, as in the loop."""
    try:
        now = studies.load(s.path)
        if not now.history:
            return
        last = now.history[-1].round
        k = last if sent is None else sent
        L.status(now, k)
        now = studies.load(s.path)
        if k != last:                                # an earlier round, written then and run now: its own point, and the last one's again
            _point_between(now, k)
            k = last
        had = next((p for p in loop_goal.points(now) if p["round"] == k), None)
        if any(q.state == "done" for q in now.history[-1].proposals) and (had is None or loop_goal.goal_same(loop_goal._goal_at(had), loop_goal.goal_of(now), now)):
            loop_goal.append_point(now, loop_goal.measure(now))
    except (OSError, ValueError, L.LauncherError, sweeps_common.StudyError):
        return


def _point_between(s: studies.Study, k: int) -> None:
    """The point of a round run after later ones: the best of the rounds up to it."""
    r = next((x for x in s.history if x.round == k), None)
    if r is None or not any(q.state == "done" for q in r.proposals):
        return
    loop_goal.append_point(s, {**loop_goal.measure(replace(s, history=[x for x in s.history if x.round <= k], extra={
        **s.extra, "not_counted": sorted(studies.round_choice(s, "not_counted") | {x.round for x in s.history if x.round > k})})), "round": k})


def _recording(s: studies.Study) -> Optional[Exception]:
    """A recording of the study's runs, or a search over them (also between two of its batches), goes on in this process: the refusal
    of a round."""
    from svcore import recorded, which_input
    return recorded.RecordError("recording") if recorded.running(s) or which_input.running(s) else None
_NONE_BACK = re.compile(r"No run of round (\d+) gave a result")
