"""Rounds one after the other until something ends them: when to stop, in a thread here or in a manager process, and the start over."""
from __future__ import annotations

import os
import threading
from typing import Any, Dict, List, Optional, Tuple

from svcore import launcher as L
from svcore.launch import begin as begins, jobs, manager, outside, remote, told
from svcore import study as studies
from svcore import branches, night, reach, round_edit, study_lock, whole
from svcore.rounds import loop_state, loop_start, loop_goal, loop_propose, loop_watch, loop_run, loop_points


def stop_reason(s: studies.Study, pts: List[Dict[str, Any]], rounds: int, t0: float,
                plan: Optional[Tuple[str, int]] = None) -> Optional[str]:
    """EV5 `next.stop` - the first that holds: max_rounds (rounds this run of the loop), max_runs (runs done in all),
    converge_rounds / converge_pct (the best better by less than pct % over that many rounds; 0 %: unchanged),
    target (the goal's value reached with every condition held), hours. No `next.stop`: today's rule (the best
    unchanged for two rounds). With no end of the user's (rounds, runs, hours): no combination meets the limits and the
    nearest comes no nearer (`reach.stuck`) - no solution found, never "converged"."""
    rules = loop_goal.next_settings(s)["stop"]
    plan = plan or loop_start.round_plan(s)
    if plan:                                  # SWP-5: a number of rounds or runs was said - a target and hours stop sooner
        rules = {k: v for k, v in (rules or {}).items() if k in ("target", "target_goal", "hours")}
        if plan[0] == "rounds" and rounds >= plan[1]:
            return "max_rounds"
    elif not any((rules or {}).get(x) for x in ("max_rounds", "max_runs", "hours")) and reach.stuck(loop_propose.judged_points(pts, s)):
        return "no_solution"
    if rules is None:
        return "converged" if loop_points.converged(pts, s) else None
    num = lambda k: float(rules[k]) if isinstance(rules.get(k), (int, float)) and not isinstance(rules.get(k), bool) and rules[k] > 0 else None   # noqa: E731
    last = pts[-1] if pts else None
    mr, mx, hrs = num("max_rounds"), num("max_runs"), num("hours")
    if mr and rounds >= mr:
        return "max_rounds"
    if mx and last and last["runs"] >= mx:
        return "max_runs"
    tgt = loop_goal.target_of(s)[0]              # MS-1: None when it was typed for another goal (the page says so)
    if tgt is not None and last and last["best"] is not None and loop_goal.goal_same(loop_goal._goal_at(last), loop_goal.goal_of(s), s):
        sense = s.tables[0].objective.sense if s.tables else "min"
        if (last["best"] <= tgt) if sense != "max" else (last["best"] >= tgt):
            return "target"
    n = int(num("converge_rounds") or 0)
    pts = loop_propose.judged_points(pts, s)
    if n and len(pts) > n:
        a, b = pts[-1 - n]["best"], pts[-1]["best"]
        pct = num("converge_pct") or 0.0
        if a is not None and b is not None:
            # (of how much the goal changes between the runs: a share of its value says nothing near 0, or at 101,325 Pa)
            gain = abs(b - a) / max(float(pts[-1].get("spread") or abs(a)), 1e-300) * 100.0
            if (gain <= pct) if pct and not pts[-1].get("front") else loop_points.still(pts, n, s):
                return "converged"
    if hrs and outside.now() - t0 >= hrs * 3600:
        return "time"
    return None


def round_limit(s: studies.Study, max_rounds: Optional[int] = None) -> int:
    """The most rounds one press (or one `study loop`) makes: asked for, the study's own `next.stop.max_rounds` (or the demo's),
    and - when the study sets no number of rounds, runs or hours - MAX_ROUNDS_UNSAID."""
    rules = loop_goal.next_settings(s)["stop"] or {}
    said = {k for k in ("max_rounds", "max_runs", "hours") if isinstance(rules.get(k), (int, float)) and rules[k] > 0}
    if max_rounds:
        return max_rounds
    if plan := loop_start.round_plan(s):
        return plan[1] if plan[0] == "rounds" else 100_000            # ("runs in all" ends by its runs)
    if "max_rounds" in said:
        return int(rules["max_rounds"])
    if said:
        return 1000
    return s.demo.max_rounds if s.demo and not rules else loop_state.MAX_ROUNDS_UNSAID


def run_until(s: studies.Study, max_rounds: Optional[int] = None, on_round=None, measure_fn: Optional[loop_state.Measure] = None,
              clean: Optional[bool] = None, strategy: Optional[str] = None) -> int:
    with loop_state.runner(s):
        return _run_until(s, max_rounds, on_round, measure_fn, clean, strategy)


def _run_until(s: studies.Study, max_rounds: Optional[int], on_round: Any, measure_fn: Optional[loop_state.Measure],
               clean: Optional[bool], strategy: Optional[str]) -> int:
    """Rounds until a stop condition (EV5's `next.stop`, else converged = the best unchanged for two rounds), nothing
    left to propose (3), stopped by hand or the round limit (0); runs that failed (4) or a round that timed out (5) are
    said, and the loop goes on. The last progress point says which condition stopped it (`stop`)."""
    rules = loop_goal.next_settings(s)["stop"]
    plan = loop_start.round_plan(s)
    limit = round_limit(s, max_rounds)
    code = 0
    loop_state._STOP[loop_state._key(s)] = False
    start = s.history[-1].round if s.history else 0
    t0 = outside.now()
    # SM-E16: the question (`clean: ask`) is asked for the first round only. A later one finds files from before: with a
    # folder per round it stops and says so; one folder for every round keeps the answer (emptied before each round, as
    # `study loop --clean` does: its earlier rounds are collected already, and left there they came back as the next
    # round's rows - SM-E19)
    asked = L.results_settings(s)["dir"] and L.results_settings(s)["clean"] == "ask"
    elsewhere = False                                # the next round is the one before *converged* (check_due)
    while (s.history[-1].round if s.history else 0) - start < limit and not loop_state._STOP.get(loop_state._key(s)):
        if s.path and study_lock.stop_asked(s.path) in ("after", "now"):      # asked between two looks of `_hear_stop`
            loop_state._STOP[loop_state._key(s)] = True
            break
        pts = loop_run.counted_points(s)
        # MC adaptive: while the leaders are not told apart, the next round gives them more samples
        # (RN-2: the first round of the press is the one the user changed by hand, when there is one)
        by_hand = (s.history[-1].round if s.history else 0) == start and round_edit.block(s) is not None
        manual = {"samples": True, "adaptive": True} if not by_hand and loop_run.samples_due(s, pts) else {"elsewhere": True} if elsewhere else None
        if asked and (s.history[-1].round if s.history else 0) > start:
            if L.per_round(s) and clean is None and (pv := loop_run.clean_preview(s))["files"]:
                raise L.LauncherError(f"Round {pv['round']} was not started: its results folder "
                                      f"{next(d['path'] for d in pv['dirs'] if d['files'])} holds {pv['files']} files from "
                                      f"before. Press Run round {pv['round']} to say whether to empty it, or empty it always "
                                      "(The results > Empty before a round).")
        most = loop_start.combos_left(s, plan, start)
        if most == 0:                                # not one more whole combination fits in the runs that were said
            loop_points.mark(s, stop="max_runs")
            return code
        token = loop_run._UNWATCHED.set(True)
        try:
            with loop_start.at_most(most):
                out = loop_run.run_round(s, measure_fn=measure_fn, clean=clean, strategy=strategy, manual=manual)
        finally:
            loop_run._UNWATCHED.reset(token)
        s = studies.load(s.path)
        if on_round:
            on_round(out)
        if out["code"] == 3 and elsewhere:           # nowhere else is left: the best stands
            loop_points.mark(s, stop="converged")
            return 0
        if out["code"] == 3:
            loop_points.mark(s, exhausted=True, stop="exhausted")
            return 3
        code = out["code"] if out["code"] in (4, 5) else code
        branches.apply_rule(s, loop_run.counted_points(s), s.tables[0].objective.sense if s.tables else "min")     # SX3: drop a branch
        s = studies.load(s.path)
        why = stop_reason(s, loop_run.counted_points(s), (s.history[-1].round if s.history else 0) - start, t0)
        elsewhere = why == "converged" and s.history[-1].round - start < limit and loop_propose.check_due(s, loop_run.counted_points(s))
        if why and not elsewhere:
            if rules is not None or why == "no_solution" or plan:
                loop_points.mark(s, stop=why)
            return 0
    capped = limit == loop_state.MAX_ROUNDS_UNSAID and not max_rounds and (s.history[-1].round if s.history else 0) - start >= limit
    if (rules is not None or capped or plan) and loop_goal.points(s):
        loop_points.mark(s, stop="stopped" if loop_state._STOP.get(loop_state._key(s)) else "max_rounds")
    return code


def start_background(s: studies.Study, action: str, max_rounds: Optional[int] = None, measure_fn: Optional[loop_state.Measure] = None,
                     clean: Optional[bool] = None, strategy: Optional[str] = None, manual: Optional[Dict[str, Any]] = None,
                     shown: Optional[str] = None, begin: Optional[Dict[str, Any]] = None) -> None:
    """The panel's Next round / Run until converged, in a process of its own (`manage`); the panel polls progress(). begin: later (begin.py).
    In a thread of this process: a test's study on its own clock (SV_ROUNDS_IN_PROCESS), or a measure only this process has."""
    measure = "demo" if getattr(measure_fn, "__module__", "") == "svcore.demo" else None
    ask: Dict[str, Any] = {"action": action, "max_rounds": max_rounds, "clean": clean, "strategy": strategy, "manual": manual, "shown": shown}
    with loop_state._LOCK:
        if loop_goal.busy(s):
            raise loop_state._running_already(s)
        if not s.launcher.submit:
            raise L.LauncherError("The study has no launcher command yet: say how one run (or one round) is started "
                                  "- your program, or your launcher - in the panel's Runs section.")
        apart = loop_watch._apart_or_refused(s, measure_fn)           # (a recording is this process's: the thread says it)
        if begin is not None:
            if remote.chosen(s):
                raise remote.NotStarted("no_later", name=remote.chosen(s))
            if not apart:
                raise L.LauncherError("Only a study that is saved in a file, and whose runs are programs, can begin later: run it now.")
            try:
                ask["begin"] = begins.asked(s.path, begin)
            except ValueError as e:
                raise L.LauncherError(str(e)) from None
            ask["shown"] = None                            # (by then the table shows something else: the round is chosen as it begins)
        loop_goal.ERRORS.pop(loop_state._key(s), None)
        loop_state._STOP_NEXT.discard(loop_state._key(s))
        there: Optional[Dict[str, Any]] = None
        if apart:
            loop_watch._wait_free(s)                                  # (not while a round handed over by Send runs here)
            there = loop_watch._claim_there(s)
            if there is None and loop_watch._start_manager(s, {**ask, "measure": measure}):
                return
            if begin is not None:
                raise L.LauncherError("Nothing can be written in the study's folder, so it cannot wait there: save the study in another folder.")
        if there is None:
            _in_a_thread(s, ask, measure_fn)
            return
    loop_watch._start_there(s, {**ask, "measure": measure}, there)


def _in_a_thread(s: studies.Study, ask: Dict[str, Any], measure_fn: Optional[loop_state.Measure]) -> None:
    lock = loop_state.runner(s)
    lock.__enter__()                             # here, not in the thread: the refusal is this call's answer

    def job() -> None:
        try:
            _job(s, measure_fn=measure_fn, **ask)
        finally:
            lock.__exit__(None, None, None)

    th = threading.Thread(target=job, daemon=True, name="sweep-loop")
    loop_state._RUN[loop_state._key(s)] = th
    th.start()


def _job(s: studies.Study, action: str, max_rounds: Optional[int], measure_fn: Optional[loop_state.Measure], clean: Optional[bool],
         strategy: Optional[str], manual: Optional[Dict[str, Any]], shown: Optional[str]) -> None:
    st = s
    try:
        st = studies.load(s.path)
        if action == "next":
            loop_state._STOP[loop_state._key(st)] = False
            out = loop_run.run_round(st, measure_fn=measure_fn, clean=clean, strategy=strategy, manual=manual, shown=shown)
            if out.get("code") == 3:
                loop_points.mark(studies.load(s.path), exhausted=True)
        else:
            run_until(st, max_rounds, measure_fn=measure_fn, clean=clean, strategy=strategy)
    except Exception as e:      # noqa: BLE001 - shown in the panel, not lost in a thread
        loop_goal.ERRORS[loop_state._key(st)] = night.disk_said(e, st.folder)


def manage(path: str, token: str, measures: Dict[str, loop_state.Measure], far: bool = False) -> int:
    """The manager process (`study _manage STUDY`): what the app asked, run as its own thread would have. measures: those
    the app may ask for by name (the demo's). far: the app is on another computer (remote.py) - the lock is taken here, not handed over."""
    manager.as_the_app()
    key = os.path.abspath(path)
    asked = manager.read_state(key) or {}
    ask = dict(asked.get("ask") or {})
    if not ask or asked.get("token") != token:          # (another one was started since: the study is that one's)
        return 2
    try:
        if far:
            if not remote.take(key, token):
                return remote.NO_LOCK
            if (manager.read_state(key) or {}).get("token") != token:      # (given up there while the lock was waited for: he was told it did not start)
                study_lock.release(study_lock.lock_file(key))
                return 2
        else:
            study_lock.take_over(key, token)
    except study_lock.StudyBusy:
        return 2
    said = loop_state._MANAGING[key] = {"token": token, "at": asked.get("at"), "pid": os.getpid(), "ended": False, **({"far": asked.get("far")} if far else {})}
    manager.tell(key, said)
    listed = loop_state._ENTRY[key] = manager.entry(key, who="app", action=ask.get("action") or ask.get("send"), **(remote.beside(key, token) if far else {}))
    if far:
        remote.live_on(key, token, listed)
    jobs.ME = listed["id"]
    measure_fn = measures.get(ask.pop("measure", None) or "")
    loop_state._RUN[key] = threading.current_thread()
    try:
        s = studies.load(key)
    except (OSError, ValueError) as e:
        return _unread(key, said, e)
    begin = ask.pop("begin", None)
    if begin:
        listed.update(name=s.name or os.path.basename(key).replace(studies.STUDY_SUFFIX, ""), begin=begin, left=0, demo=s.demo is not None)
        said["begin"] = True                           # (killed now, or moved: what it left says that nothing ran)
        manager.tell(key, said)                        # before the list shows it waiting: who sees that may end it at once
        jobs.write(listed)
        loop_state._BEGINS[key] = None
        with loop_state.runner(s):                                # (it is the study's runner while it waits: a stop is heard, and nobody else runs it)
            came = _wait_to_begin(key, begin)
            if came == "gone":
                return _never_began(key)
            said.pop("begin")
            if study_lock.lost(key) is None:
                manager.tell(key, {**said, "ended": came == "back"})
            if came == "back":                         # taken back: nothing ran
                with loop_state._LIST_LOCK:
                    listed["ended_at"] = outside.now()
                    jobs.remove(listed["id"])
                return 0
            if (moved := _moved_meanwhile(key)) is not None:
                return _unread(key, said, moved)
            return _run_asked(key, ask, said, measure_fn)
    return _run_asked(key, ask, said, measure_fn)


def _moved_meanwhile(key: str) -> Optional[Exception]:
    """A study that waited on this computer, and says another one by now: neither starts it behind the user's back."""
    try:
        name = remote.chosen(studies.load(key))
        return remote.NotStarted("moved", name=name) if name else None
    except remote.NotStarted as e:
        return e
    except (OSError, ValueError):                      # (it cannot be read: said where it is)
        return None


def _unread(key: str, said: Dict[str, Any], e: Exception) -> int:
    """The study cannot be read: nothing was run."""
    with study_lock.running(key):
        manager.tell(key, {**said, "ended": True, "error": str(e)})
    loop_state._list_ended(key, ended_at=outside.now(), how="error", error=str(e), unseen=jobs.unseen())
    told.over(loop_state._ENTRY[key], None, None)
    return 1


def _never_began(key: str) -> int:
    """The study was moved or deleted while it waited: said, in the list and by the system, and nothing is written where it was."""
    e = loop_state._ENTRY[key]
    with loop_state._LIST_LOCK:
        e.update(ended_at=outside.now(), how="not_begun", gone=True, unseen=jobs.unseen(), told=False)
        if (jobs.read(e["id"]) or {}).get("pid") == e["pid"]:                     # (another study may have been started at its old place)
            jobs.write(e)
    told.over(e, None, None)
    return 1


def _wait_to_begin(key: str, begin: Dict[str, Any]) -> str:
    """Waits. "go": it is time (or *Start now*); "back": taken back, by its lock or by the list; "gone": the study is not there any more -
    its lock is somebody else's, or away for longer than a drive that comes back as the computer wakes."""
    came, away, job = None, None, loop_state._ENTRY[key]["id"]
    while True:
        begins_now = came is not None or loop_state._BEGINS[key] is not None or jobs.begin_said(job) is not None
        if not begins_now or away is not None:
            outside.sleep(begins.LOOK_S)
        lost = study_lock.lost(key)
        away = None if lost is None else outside.tick() if away is None else away
        given_up = lost == "other" or away is not None and outside.tick() - away > begins.GONE_S
        if not begins_now and not given_up:
            came = begins.come(begin) if lost is None else None
            continue
        with loop_state._LIST_LOCK:
            # (asked a last time: a *Cancel* of this moment is a cancel, not a round that is stopped)
            if loop_state._BEGINS[key] not in (None, "go_on") or jobs.begin_said(job) == "never" or study_lock.stop_asked(key) in ("after", "now"):
                loop_state._BEGINS.pop(key)
                return "back"
            lost = study_lock.lost(key)
            if lost is not None and given_up:
                loop_state._BEGINS.pop(key)
                return "gone"
            if lost is None and begins_now:
                loop_state._BEGINS.pop(key)
                e = loop_state._ENTRY[key]
                e.update(began=outside.now(), begin=None, **({"after": {"name": begin["name"], "how": came.get("how")}} if came and begin.get("after") else {}))
                jobs.write(e)
                return "go"
        # (its drive went away as its time came, or came back as it was given up: it waits on)


def _run_asked(key: str, ask: Dict[str, Any], said: Dict[str, Any], measure_fn: Optional[loop_state.Measure]) -> int:
    """In the manager: the rounds, to their end, and how they ended said."""
    listed = loop_state._ENTRY[key]
    try:
        s = studies.load(key)
    except (OSError, ValueError) as e:                 # (deleted or renamed while it waited)
        return _unread(key, said, e)
    sending = "send" in ask
    typed, per = s.launcher.local_workers, s.launcher.extra.get("cores_per_run")
    listed.update(name=s.name or os.path.basename(key).replace(studies.STUDY_SUFFIX, ""), at_once=int(typed) if typed else None,
                  cores_per_run=per if isinstance(per, int) and not isinstance(per, bool) and per > 1 else 1,
                  limit=None if sending or ask.get("action") == "next" else _limit_said(s, ask.get("max_rounds")), left=L.workers(s) or 0,
                  here=L.workers(s) is not None, workers=L.workers(s), demo=s.demo is not None,
                  first_round=(s.history[-1].round if s.history else 0) + 1, had=sum(p.state == "done" for p in s.history[-1].proposals) if s.history else 0)
    jobs.write(listed)
    with loop_state.runner(s):
        if sending:
            loop_watch._job_send(s, ask, said)
        else:
            _job(s, measure_fn=measure_fn, **ask)
        how = "paused_alone" if key in loop_state._ALONE else None
        if how:
            loop_goal.ERRORS[key] = PAUSED_ALONE
        # said before the lock is let go: who finds no runner finds the last word
        manager.tell(key, {**said, "ended": True, "error": loop_goal.ERRORS.get(key), "slept": loop_state.SLEPT.get(key), "late": L.LATE.get(key)})
        now = loop_goal.points(studies.load(key))
        if "refused" in said:                          # nothing was started: it is not something that ran
            with loop_state._LIST_LOCK:
                listed["ended_at"] = outside.now()
                jobs.remove(listed["id"])
            return 0
        by_user = bool(loop_state._STOP.get(key)) and not how
        loop_state._list_ended(key, ended_at=outside.now(), error=loop_goal.ERRORS.get(key), unseen=jobs.unseen(),
                    how=how or ("error" if loop_goal.ERRORS.get(key) else "stopped" if loop_state._STOP.get(key) else "sent" if sending and _still_out(key) else (now[-1].get("stop") if now else None) or "done"))
    _over(listed, by_user=by_user)
    return 0


def _over(e: Dict[str, Any], by_user: bool = False) -> None:
    """The study's rounds ended, as its line says: told, with the best they left."""
    s: Optional[studies.Study] = None
    last: Optional[Dict[str, Any]] = None
    try:
        s = studies.load(e["study"])
        last = next((dict(p, values=loop_points.named_values(p.get("values"), s)) for p in loop_goal.points(s)[-1:]), None)
    except (OSError, ValueError):
        pass
    told.over(e, s, last, by_user)


jobs.FOUND_DEAD = _over


PAUSED_ALONE = ("The round paused after its first runs failed alike, nobody answered for an hour, and it was stopped. What came "
                "back is kept: mend the program, then press Run again.")


def _still_out(key: str) -> bool:
    """The last round was handed to somebody else's queue (a farm) and is not back."""
    s = studies.load(key)
    rec = L._read_record(L.round_dir(s, s.history[-1])) if s.history else {}
    return bool(rec.get("started") and not rec.get("ended"))


def _limit_said(s: studies.Study, max_rounds: Optional[int]) -> Dict[str, Any]:
    """When *until it converges* ends at the latest: {rounds} (and the study's {runs} / {hours})."""
    rules = loop_goal.next_settings(s)["stop"] or {}
    n, plan = round_limit(s, max_rounds), loop_start.round_plan(s)
    said = {w: rules[k] for k, w in (("max_runs", "runs"), ("hours", "hours")) if rules.get(k) and not (plan and w == "runs")}
    most = {} if plan and plan[0] == "rounds" else {"most": True}       # (FIN-1 A2: not so many rounds, at most so many)
    return {**({"rounds": n, **most} if n < 1000 else {}), **({"runs": plan[1]} if plan and plan[0] == "runs" else {}), **said}


def reset(s: studies.Study, path: Optional[str] = None) -> None:
    """Forget the loop's progress file (the rounds and their results stay where they are) and its last error. path:
    which file that is, found before the rounds it is known by were forgotten."""
    loop_watch.refuse_other(s)
    loop_goal.ERRORS.pop(loop_state._key(s), None)
    try:
        os.remove(path or loop_goal.progress_path(s))
    except OSError:
        pass


def start_over(s: studies.Study) -> Dict[str, Any]:
    """Round 1 again (the owner, 2026-12-14: "to run anew I had to delete the whole folder"): the rounds sent are
    forgotten (the study's history and the progress file), and their folders, with the whole tables made from them, are
    moved aside into `<rounds' folder>/old_<date-time>/` - kept, never deleted, and no longer read (the study reads
    `round_*`). SM-E16: a results folder of the round's own elsewhere (`stat/round_1`) is moved too, beside itself
    (`stat/old_<date-time>/round_1`). The study's settings (envelope, goal, how to run) stay as they are."""
    if loop_goal.busy(s) or L.running(s):
        raise L.LauncherError("A round is running: stop it (Stop now) and wait for it to end, then start over.")
    loop_watch.refuse_other(s)
    base = os.path.normpath(os.path.join(s.folder, os.path.dirname(s.next.folder.replace("\\", "/")) or "."))
    dirs = {L.round_dir(s, r) for r in s.history}
    pattern = os.path.basename(s.next.folder.replace("\\", "/")).replace("{{round}}", "*")
    if os.path.isdir(base) and "*" in pattern:                   # rounds on disk the history no longer names
        import fnmatch
        dirs |= {os.path.join(base, d) for d in os.listdir(base) if fnmatch.fnmatch(d, pattern) and os.path.isdir(os.path.join(base, d))}
    whole = [L.whole_path(s, t.id) for t in s.tables]
    moving = sorted(d for d in dirs if os.path.isdir(d)) + [f for f in whole if os.path.isfile(f)]
    name = L.old_name()
    old = os.path.join(base, name) if moving else ""
    apart = L.set_aside(s, [r.round for r in s.history], name) + L.shared_results(s, name)            # (the results where they are not in the rounds' own folders)
    pairs = apart + [(src, os.path.join(old, os.path.basename(src))) for src in moving]
    loop_run._move_all(pairs, "Start over")                   # a file open in Excel: all of it back, nothing forgotten
    progress = loop_goal.progress_path(s)
    s.history.clear()
    studies.forget_choices(s)
    s.next.extra.pop(round_edit.KEY, None)
    studies.save(s)
    reset(s, progress)
    loop_state._STOP.pop(loop_state._key(s), None)
    # where each thing went: the result files are where a person looks for them, not where the rounds are (L3)
    tops = {os.path.join(to[:to.rindex(os.sep + name + os.sep)], name) for _f, to in apart if os.sep + name + os.sep in to} - {old}
    files = sum(len(L._pattern_files(d, os.path.join("**", L.results_settings(s)["pattern"]))) for d in tops)
    return {"moved_to": old, "moved": len(pairs), "results": sorted(tops), "files": files}
