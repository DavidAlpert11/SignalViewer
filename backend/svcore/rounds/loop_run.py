"""One round, from what is proposed to its results: what the next press sends, sending it, waiting for it, one that came to nothing sent again."""
from __future__ import annotations

import os
import threading
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

from svcore import launcher as L
from svcore.launch import pace
from svcore import objective as goals
from svcore import study as studies
from svcore import around, night, ran_before, round_edit, study_lock, sweeps_common, typed_left, typed_values, whole
from svcore.rounds import loop_state, loop_start, loop_goal, loop_propose, loop_watch


# ------------------------------------------------------------------ RN-2: the round about to be sent, before it is

@dataclass
class Upcoming:
    """The round the next press sends, with nothing written. kind: new (proposed now), again (the last one: nothing of
    it came back), resend (what Stop now left of the last one), exhausted (nothing left to propose)."""
    study: studies.Study                    # a copy, the round its last one
    round: int
    kind: str
    runs: List[studies.Proposal]
    total: int                              # the round's runs; `runs` holds the first BUILD_CAP of them
    sets: int
    proposal: str                           # the fingerprint: what the table showed is what is sent

    @property
    def extra(self) -> Dict[str, Any]:
        return self.study.history[-1].extra if self.kind != "exhausted" else {}


_PROPOSED: Dict[str, Any] = {}              # the last proposals by what they were made of: a page of the table asks again
_PROPOSED_LOCK = threading.Lock()


def _made_of(c: studies.Study, **more: Any) -> str:
    """What a ranking or a proposal is made of: the study as it is and its tables' files as they are."""
    d = studies.to_dict(c)
    d.pop("workspace", None)
    d.pop("launcher", None)
    d.get("next", {}).pop(round_edit.KEY, None)
    files = [(f, os.path.getmtime(f), os.path.getsize(f)) for t in c.tables for f in c.table_files(t)]
    return round_edit.key_of({"study": d, "folder": c.folder, "files": files, **more})


def _proposed(c: studies.Study, strategy: Optional[str]) -> Dict[str, Any]:
    """`propose` on a copy, its answer kept for the same study and the same tables."""
    if strategy == "external":                                       # (its own answer is kept beside the round)
        return loop_propose.propose(c, save=False, cap=round_edit.BUILD_CAP)
    key = _made_of(c, own=os.path.exists(os.path.join(c.folder, "my_optimizer.py")))
    with _PROPOSED_LOCK:
        had = _PROPOSED.get(key)
    if had is None:
        before = len(c.history)
        p = loop_propose.propose(c, save=False, cap=round_edit.BUILD_CAP)
        had = (p, c.history[before] if len(c.history) > before else None)
        with _PROPOSED_LOCK:
            while len(_PROPOSED) >= 4:
                _PROPOSED.pop(next(iter(_PROPOSED)))
            _PROPOSED[key] = had
    elif had[1] is not None:
        c.history.append(had[1])
    return had[0]


def upcoming(s: studies.Study, ask: bool = False) -> Upcoming:
    """The round run_round would send now. ask: my optimizer is run for it (and its answer kept); without it a round that
    is the optimizer's and was not asked yet raises NotAsked."""
    left = loop_goal._left_of_stopped(s)
    last = s.history[-1] if s.history else None
    if last is not None and not outdated(s) and (left or nothing_back(s)):          # (as _run_round decides: "4 runs" was said, and 8 of the values typed since were sent)
        c = replace(s, history=list(s.history))
        studies.assign_run_indices(c)
        runs = [q for q in last.proposals if not left or q.run_id in left]
        names = loop_start.start_names(c)                  # a combination is the chosen values: its scenarios are not others of it
        own = {t.id: {o: n for o, n in t.rename.items()} for t in c.tables}
        n = len({tuple(studies.same_cell({own.get(q.table, {}).get(x, x): v for x, v in q.values.items()}.get(y)) for y in names) for q in runs})
        return Upcoming(c, last.round, "resend" if left else "again", runs, len(runs), n, round_edit.fingerprint(last.round, runs, len(runs)))
    c = replace(_scaled(s), history=list(s.history[:-1] if outdated(s) else s.history))
    k = max((r.round for r in c.history), default=0) + 1
    token = loop_propose._ASK.set("ask" if ask else "kept")
    try:
        p = _proposed(c, None if not c.history and loop_propose._tables_empty(c) or loop_propose._typed(c) is not None else loop_goal.next_settings(c)["strategy"])
    finally:
        loop_propose._ASK.reset(token)
    if p["exhausted"] or not c.history or c.history[-1].round != k:
        return Upcoming(c, k, "exhausted", [], 0, 0, "")
    runs = c.history[-1].proposals
    return Upcoming(c, k, "new", runs, p["runs"], p["candidates"], round_edit.fingerprint(k, runs, p["runs"]))


def _scaled(s: studies.Study) -> studies.Study:
    """The study with its weighted outputs' scales measured, as keep_scales writes them when a round starts."""
    if all(all(goals.scale_of(x) for x in goals.terms(t.objective)) for t in s.tables):
        return s
    try:
        found = sweeps_common.scales(s)
    except sweeps_common.StudyError:
        return s
    return replace(s, tables=[replace(t, objective=found[t.id]) if t.id in found else t for t in s.tables])


def edited(s: studies.Study, up: Upcoming) -> Optional[List[round_edit.Row]]:
    """The round's runs with the user's changes (those that came back in a round not counted are off until ticked, K7); None: no
    changes, or they were made on another proposal."""
    if up.kind not in ("new", "again") or up.total > round_edit.EDIT_CAP:
        return None
    fits = round_edit.fits(s, up.round, up.proposal)
    if not fits and not any(ran_before.held(p) for p in up.runs):
        return None
    return round_edit.rows(up.study, up.runs, round_edit.block(s) if fits else None)


def _as_shown(up: Upcoming, shown: Optional[str], what: str) -> None:
    """What the table showed is what is sent: another proposal now (the study changed meanwhile, here or by another
    program) is said, not sent."""
    if shown and up.proposal and shown != up.proposal:
        raise L.LauncherError(f"Round {up.round} was not {what}: its runs are not the ones the table showed (the study or its "
                              "results changed since). Look at the table again, then run it.")


class NotReady(L.LauncherError):
    """The study still has an error of study_advice.check. `code`, `info` {checks}: for the page and an agent."""
    code = "not_ready"

    def __init__(self, checks: List[Dict[str, Any]]) -> None:
        super().__init__("The round was not sent. " + " ".join(x["text"] for x in checks))
        self.info = {"checks": checks}


def before_round(s: studies.Study, sets_given: bool = False, runs: bool = True) -> studies.Study:
    """The one gate of every round, the page's and study-loop's: refused while the study has an error, and only then its
    folders are taken and marked (D4 / E1: each run its own place, the study its own folders)."""
    if (refused := loop_watch._recording(s)) is not None:
        raise refused
    L.refuse_one_place(s)
    refuse_errors(s, sets_given, runs)
    return L.ready_to_send(s)


def refuse_errors(s: studies.Study, sets_given: bool = False, runs: bool = True) -> None:
    """What Columns and Run say as an error stops the round here too, whoever asked for it. sets_given: the sets come with
    the question - the columns' own values are not what runs. runs: the app starts the program (else its command is not
    looked at: only the files are written, or a test measures)."""
    from svcore import study_advice
    if s.demo is not None or not s.tables:
        return
    d = studies.to_dict(replace(s, history=[replace(r, proposals=r.proposals[:1]) for r in s.history[-1:]]))
    bad = [x for x in study_advice.check(d, s.path) if x["level"] == "error"
           and (runs or x["where"].get("field") not in ("command", "program_folder"))
           and not (sets_given and x["code"] in ("no_values", "which_step", "links", "values"))]
    if bad:
        raise NotReady(bad)


def run_round(s: studies.Study, on_poll=None, measure_fn: Optional[loop_state.Measure] = None, clean: Optional[bool] = None,
              strategy: Optional[str] = None, manual: Optional[Dict[str, Any]] = None, shown: Optional[str] = None) -> Dict[str, Any]:
    with loop_state.runner(s), to_send():
        return _run_round(s, on_poll, measure_fn, clean, strategy, manual, shown)


@contextmanager
def to_send() -> Iterator[None]:
    """What is proposed inside is run at once."""
    token = studies.TO_SEND.set(True)
    try:
        yield
    finally:
        studies.TO_SEND.reset(token)


def _run_round(s: studies.Study, on_poll: Any, measure_fn: Optional[loop_state.Measure], clean: Optional[bool],
               strategy: Optional[str], manual: Optional[Dict[str, Any]], shown: Optional[str]) -> Dict[str, Any]:
    """Propose, hand the runs over (the launcher block: a local pool or your launcher), wait for their results
    in the folder, collect them; record the progress point. clean: empty the results folder first (EV3; None: as the
    study says). RN-2: the user's changes to this round's runs (`next.edited_runs`) are sent as they are and then
    dropped; shown: the proposal the page showed - another one now is not sent in its place."""
    s = loop_goal._settle_rounds(s) if s.path and s.history else s           # U1: a round left by a program that is gone, first
    s = before_round(s, sets_given=bool(manual and manual.get("sets")), runs=measure_fn is None)
    s = loop_goal.keep_target(keep_scales(s))                # an output weighted since the last round; the target's goal
    if s.path and _ran_outside(s):                   # its results are read, and the next round goes on from them: never run again over them
        L.status(s, s.history[-1].round)
        s = studies.load(s.path)
        if all(p["round"] != s.history[-1].round for p in loop_goal.points(s)):
            loop_goal.append_point(s, (measure_fn or loop_goal.measure)(s))
    s, by_hand = (s, None) if manual or strategy else _edited_round(s, shown)
    if by_hand is not None:
        return _send(s, by_hand, on_poll, measure_fn, clean)
    anew = not manual and outdated(s)              # (a new round then, as `upcoming` shows it: never the round before it again, which brought nothing back either)
    if anew:
        s = forget_last(s)                         # its number again, its runs made of the columns of now
    resend = resend_stopped(s) if not anew and (not manual or manual.get("adaptive")) else None
    again = nothing_back(s) and not manual and not anew and resend is None
    if resend is not None:
        p = resend
    elif again:
        # a round that brought nothing back (every run failed - the program fixed since) is sent again, not followed
        # by a new round chosen from nothing (the student's review: a failed round 1 was a dead end)
        last = s.history[-1]
        for q in last.proposals:
            q.state = "pending"
        studies.forget_choices(s, last.round, said=False)     # sent anew: what was chosen about it was about the old results (its note and stars: about its runs)
        studies.save(s)
        p = {"round": last.round, "candidates": len({tuple(sorted(q.values.items(), key=str)) for q in last.proposals}),
             "runs": len(last.proposals), "exhausted": False, "again": True}
    elif manual and manual.get("adaptive"):
        p = propose_next(s, strategy)
    else:
        p = loop_propose.propose(s, strategy, manual)
    return _send(s, p, on_poll, measure_fn, clean, rerun=resend is not None and resend["again"])     # a resend keeps the round's results (never emptied)


def _edited_round(s: studies.Study, shown: Optional[str]) -> Tuple[studies.Study, Optional[Dict[str, Any]]]:
    """RN-2: the round as the user changed it, written into the study; None when nothing was changed (the round is then
    proposed as always). A round that failed whole and was changed takes the failed one's place."""
    if not shown and round_edit.block(s) is None:
        return s, None
    try:
        up = upcoming(s)
    except loop_propose.NotAsked:
        return s, None
    _as_shown(up, shown, "started")
    rs = edited(s, up)
    if rs is None:
        return s, None
    round_edit.refuse(rs)
    n = round_edit.counts(rs)
    extra = {**up.extra, **({"edited": n} if any(n.values()) else {})}
    if up.kind == "again" or outdated(s):
        s = forget_last(s)
    return s, loop_propose._add_round(s, up.round, rs, extra)


def try_once_more(s: studies.Study, st: Dict[str, Any], timeout: Optional[float], on_poll: Any = None) -> Optional[Tuple[int, Dict[str, Any]]]:
    """V6: in a loop nobody watches the failed runs are sent once more when the round has ended, never twice - a licence that
    was taken, a disk that was busy. (code, status) after it; None: there was nothing to try."""
    if not whole.once_more(s, st):
        return None
    studies.save(s)
    L.rerun_failed(s, s.history[-1].round)
    return pace.wait(studies.load(s.path), timeout=timeout, poll=0.2, on_poll=on_poll)


_UNWATCHED: ContextVar[bool] = ContextVar("unwatched", default=False)       # Run until a stop condition


def _send(s: studies.Study, p: Dict[str, Any], on_poll: Any, measure_fn: Optional[loop_state.Measure], clean: Optional[bool],
          rerun: bool = False) -> Dict[str, Any]:
    """The round just written into the study: started, waited for, read, its progress point added."""
    if p["exhausted"]:
        return {**p, "code": 3}
    unwatched = _UNWATCHED.get()
    s = studies.load(s.path)
    study_lock.say_round(s.path, s.history[-1].round)
    if loop_state._key(s) in loop_state._ENTRY:
        loop_state._ENTRY[loop_state._key(s)]["round"] = s.history[-1].round
    mine = s.next.extra.pop(round_edit.KEY, None) is not None    # the changes were this round's only
    mine |= s.next.extra.pop(typed_values.DECLINED, None) is not None
    mine |= isinstance(s.next.extra.get(whole.KEY), dict) and s.next.extra.pop(whole.KEY) is not None
    mine |= around.done(s)
    mine |= typed_left.done(s)
    if typed_values.keep(s) or mine:
        studies.save(s)
    _start(s, clean, rerun)
    if loop_state._key(s) in loop_state._ENTRY:                          # at once: the other studies count its runs
        loop_state._list(loop_state._key(s), os.path.abspath(L.round_dir(s, s.history[-1])))
    if loop_state._key(s) in loop_state._STOP_NEXT:
        loop_state._STOP_NEXT.discard(loop_state._key(s))
        L.stop_now(s)
    # C3: the round's own time limit (status.timeout_s; Run settings warns when a wrapper or a farm has none) - without
    # one the round still ends: its wrapper ends (C1), the farm's queue check (C4), Stop now, a failed merge (C7)
    code, st = pace.wait(s, timeout=L.round_timeout(s), poll=0.2, on_poll=on_poll)
    s = studies.load(s.path)
    if unwatched and not loop_state._STOP.get(loop_state._key(s)) and (more := try_once_more(s, st, L.round_timeout(s), on_poll)) is not None:
        code, st = more
        s = studies.load(s.path)
    said = (st.get("report") or {}).get("merge_error")
    if said and not loop_state._STOP.get(loop_state._key(s)):
        # C7: the merge program failed - every later round would too; the loop stops and says why
        raise L.LauncherError(f"Round {st['round']}: {said}")
    L.refuse_unmatched(st)                         # B7: it came back, and not one row could be trusted to its run
    if (L._read_record(L.round_dir(s, s.history[-1])).get("halted")) == "disk_full":
        if st["counts"]["done"]:
            loop_goal.append_point(s, (measure_fn or loop_goal.measure)(s))
        raise L.LauncherError(night.disk_full(s.folder))
    if not st["counts"]["done"] and not loop_state._STOP.get(loop_state._key(s)):        # stopped by hand: no error, the round says it
        rdir = L.round_dir(s, s.history[-1])
        rep = st.get("report") or {}
        # EV4: the round's report, and the end of the first run's own log (else the round's submit.log)
        logs = [os.path.join(s.folder, x["log"]) for x in st["runs"] if x.get("log")]
        log = logs[0] if logs else os.path.join(rdir, "submit.log")
        tail = L._tail(log)
        said = (f"sent {rep.get('sent', 0)}, failed {len(rep.get('failed', []))}, missing {rep.get('missing', 0)}"
                + (f", rows of no run {rep['unmatched']}" if rep.get("unmatched") else ""))
        raise L.LauncherError(f"No run of round {st['round']} gave a result in the results folder ({reads(s)}) - {said}. "
                              f"The output ({log}) ends with:\n{tail or '(nothing)'}")
    s = keep_scales(s)
    point = (measure_fn or loop_goal.measure)(s)
    loop_goal.append_point(s, point)
    return {**p, "code": code, "status": st, "point": point}


def _start(s: studies.Study, clean: Optional[bool], rerun: bool) -> None:
    """The round handed over. One that could not be started (a folder that is gone, a value that cannot be written) keeps the reason:
    nobody closed the app on it (B4)."""
    last = s.history[-1]
    last.extra.pop("not_started", None)
    try:
        L.submit(s, last.round, clean=clean, rerun=rerun)
    except (L.LauncherError, OSError, ValueError) as e:
        if not L._read_record(L.round_dir(s, last)):
            now = studies.load(s.path)
            now.history[-1].extra["not_started"] = str(e)
            studies.save(now)
        raise


def keep_scales(s: studies.Study) -> studies.Study:
    """SM-E17: the weighted outputs' scales measured on the runs there are, once, and kept in the study file - the score
    of a set must not move from round to round. The study as it was when there is nothing to measure."""
    if not s.path or all(all(goals.scale_of(x) for x in goals.terms(t.objective)) for t in s.tables):
        return s
    try:
        found = sweeps_common.scales(s)
    except sweeps_common.StudyError:
        return s
    s = studies.load(s.path)
    for t in s.tables:
        if t.id in found:
            t.objective = found[t.id]
    studies.save(s)
    return s


def samples_due(s: studies.Study, pts: Optional[List[Dict[str, Any]]] = None) -> bool:
    """MC adaptive: the next round gives the leaders more samples - as the last round's point says when it is that
    round's point, else judged now (a round run without its point: stopped, then merged by hand)."""
    pts = counted_points(s) if pts is None else pts
    last = s.history[-1].round if s.history else 0
    if pts and pts[-1].get("round") == last:
        return bool(pts[-1].get("mc_open"))
    return loop_goal.wants_samples(s)


def propose_next(s: studies.Study, strategy: Optional[str] = None) -> Dict[str, Any]:
    """The loop's next round: more samples for the leaders while they are not told apart (MC adaptive), else - and when
    no set can get more (each has `up_to`) - the round the study's strategy chooses. Never a silent end because the
    samples are used up."""
    if samples_due(s):
        p = loop_propose.propose(s, None, {"samples": True})
        if not p["exhausted"] and p["runs"]:
            return p
        s = studies.load(s.path) if s.path else s
    return loop_propose.propose(s, strategy)


def resend_stopped(s: studies.Study) -> Optional[Dict[str, Any]]:
    """B2: the last round ended by Stop now with runs that did not run to their end (stopped, or no result): continuing
    sends those runs again in the same round (its other results kept - as *Re-run failed*), not a new round over them.
    None when there is nothing to send again. The proposal's shape (`again`)."""
    left = loop_goal._left_of_stopped(s)
    if not left:
        return None
    s2 = studies.load(s.path)
    for q in s2.history[-1].proposals:
        if q.run_id in left:
            q.state = "pending"
    studies.save(s2)
    last = s.history[-1]
    return {"round": last.round, "candidates": len({tuple(sorted(q.values.items(), key=str)) for q in last.proposals
                                                    if q.run_id in left}),
            "runs": len(left), "exhausted": False, "resent": sorted(left),
            "again": bool(L._read_record(L.round_dir(s, last)))}         # False: none of it ever ran - sent as a new round is


def clean_preview(s: studies.Study) -> Dict[str, Any]:
    """What emptying before the round the loop sends next would delete (launcher.clean_preview) - of the round it really
    sends: the last one again when nothing of it came back; nothing when a stopped round goes on (its results stay)."""
    if s.history and not nothing_back(s):
        try:
            if (L._read_record(L.round_dir(s, s.history[-1])).get("ended") or {}).get("reason") == "stopped":
                st = L.status(s, s.history[-1].round, collect=False, save=False)
                if any(x["state"] == "missing" for x in st["runs"]):
                    return {"round": s.history[-1].round, "clean": L.results_settings(s)["clean"],
                            "pattern": L.results_settings(s)["pattern"], "dirs": [], "files": 0}
        except L.LauncherError:
            pass
    k = 1 if not s.history else s.history[-1].round + (0 if nothing_back(s) else 1)
    return L.clean_preview(s, k)


def choose_unmatched(s: studies.Study, k: int, choice: Optional[str]) -> Dict[str, Any]:
    """B7: *Count by number* / *Leave out* (launcher.choose_unmatched). Counted, the round gets the progress point it could
    not have when it came back - the best is said again; and the error it ended with is answered. The round's status."""
    st = L.choose_unmatched(s, k, choice)
    loop_goal.ERRORS.pop(loop_state._key(s), None)
    s = studies.load(s.path)
    if choice == "by_number" and k == s.history[-1].round and all(p["round"] != k for p in loop_goal.points(s)):
        loop_goal.append_point(s, loop_goal.measure(s))
    return st


def nothing_back(s: studies.Study) -> bool:
    """The last round was sent and no run of it gave a result (its runs failed, or never came back) - or all there is was only written."""
    if not s.history or not s.history[-1].proposals:
        return False
    if s.history[-1].round in L.round_choice(s, "left_out"):
        return False                                 # B7: the user left it out - the next round is a new one
    states = {q.state for q in s.history[-1].proposals}
    if states == {"pending"} and all(L.only_written(s, r) for r in s.history):
        return not _ran_outside(s)                   # nothing ran yet, and a round is written: it is the one to run, there is no best to go near
    return "done" not in states and bool(states & {"failed", "submitted", "missing"})


def _ran_outside(s: studies.Study) -> bool:
    """The last round was only written here, and its results are there: a program of the user's own started its runs. Only looked at."""
    if not s.history or not L.only_written(s, s.history[-1]):
        return False
    return bool((L.written_now(s) or {}).get("there"))


def outdated(s: studies.Study) -> bool:
    """The last round gave no result, and the study's inputs are not the ones its runs were made of (the owner,
    2026-12-23: a failed round 1, then other columns - pressing Run sent the old columns again). Such a round is made
    again from the study of now; so is one whose parameters have other values typed now than when it was sent (D1: a
    changed value always reaches the next run). A round of before (nothing kept of what was typed): the names only."""
    if not nothing_back(s) or L.running(s):          # (not `busy`: the loop's own thread asks before it sends)
        return False
    from svcore import montecarlo
    mc = montecarlo.settings(s)
    names = set(loop_start.start_names(s))
    if not names:
        return False
    for t in s.tables:
        had = {t.rename.get(c, c) for p in s.history[-1].proposals if p.table == t.id for c in p.values}
        if not had:
            continue
        scen = {c for c, r in t.roles.items() if r in ("scenario", "local")} | set((s.start.scenarios if s.start else {}).get(t.id, {}))
        known = names | scen | ({mc.column} if mc is not None else set())
        if names - had or had - known:
            return True
    return typed_values.KEY in s.history[-1].extra and s.history[-1].extra.get("strategy") != "manual" and bool(typed_values.changed(s))


def _move_all(pairs: Sequence[Tuple[str, str]], what: str) -> None:
    """Folders and files moved aside, all or none (a file open in Excel holds its folder on Windows)."""
    done: List[Tuple[str, str]] = []
    for src, to in pairs:
        try:
            os.makedirs(os.path.dirname(to), exist_ok=True)
            if os.path.lexists(to):
                raise FileExistsError(17, "something of that name is kept there already")
            os.replace(src, to)
            done.append((src, to))
        except OSError as e:
            for a, b in reversed(done):
                os.replace(b, a)
            raise L.LauncherError(f"{what} could not move {src} ({e.strerror or e}): close the program that has a file of it "
                                  "open, then try again. Nothing was changed.") from None


def forget_last(s: studies.Study) -> studies.Study:
    """The last round taken out of the study, its folders moved aside (old_<date-time>, as Start over): nothing came
    back from it, and its number is used again."""
    last = s.history[-1]
    rdir = L.round_dir(s, last)
    name = L.old_name()
    pairs = L.set_aside(s, [last.round], name)
    if os.path.isdir(rdir):
        pairs = pairs + [(rdir, os.path.join(os.path.dirname(rdir), name, os.path.basename(rdir)))]
    _move_all(pairs, f"Making round {last.round} again")
    s.history.pop()
    studies.forget_choices(s, last.round)
    studies.save(s)
    return s


def reads(s: studies.Study) -> str:
    """Where the results are read from, as the study says it: EV3's folder and pattern, else the results glob."""
    R = L.results_settings(s)
    return f"{R['dir'].rstrip('/')}/{R['pattern']}" if R["dir"] else s.launcher.results.glob


_COUNTED: Dict[str, Tuple[Any, Dict[int, Tuple[Optional[float], Optional[Dict[str, Any]]]]]] = {}


def counted_points(s: studies.Study) -> List[Dict[str, Any]]:
    """A3: the points with the best after each round as the one ranking has it now - a round the user took out since
    (`not_counted`, `left_out`) gives no best, neither in its own point (`counted` false) nor in the later ones. A point
    of another goal stays as it was judged."""
    pts = loop_goal.points(s)
    out_ = studies.round_choice(s, "not_counted") | studies.round_choice(s, "left_out")
    skip = out_ & {p.get("round") for p in pts}
    if not skip:
        return pts
    now = loop_goal.goal_of(s)
    key = (sorted(out_), now, [_stamp(f) for t in s.tables for f in s.table_files(t)], studies.stamp(s.path) if s.path else len(pts))
    held = _COUNTED.get(loop_state._key(s))
    best = held[1] if held is not None and held[0] == key else {}
    _COUNTED[loop_state._key(s)] = (key, best)
    rounds = [r.round for r in s.history]
    res = []
    for p in pts:
        k = p["round"]
        if k >= min(skip) and loop_goal.goal_same(loop_goal._goal_at(p), now, s):
            if k not in best:
                then = replace(s, extra={**s.extra, "not_counted": sorted(out_ | {x for x in rounds if x > k})})
                try:
                    top = next((x for x in sweeps_common._rank(then, None)["rows"] if x["feasible"]), None)
                except (sweeps_common.StudyError, OSError, ValueError):
                    top = None
                best[k] = (None, None) if top is None else (None if top["score"] is None else float(top["score"]), top["values"])
            p = {**p, "best": best[k][0], "values": best[k][1]}
        res.append({**p, "counted": False} if k in skip else p)
    return res


def _stamp(f: str) -> Any:
    try:
        st = os.stat(f)
        return [f, st.st_mtime_ns, st.st_size]
    except OSError:
        return [f]
