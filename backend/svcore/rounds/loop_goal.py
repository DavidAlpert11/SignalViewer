"""The goal and what was reached: the goal of the rounds, the best so far, the point of each round (``loop_progress.json``) - and whether a round
still runs: ``busy``, ``settle`` and ``_hear_manager`` need each other, so they are together here."""
from __future__ import annotations

import copy
import json
import os
import re
import threading
from dataclasses import replace
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import launcher as L
from svcore.atomic import atomic_write, read_text
from svcore.launch import jobs, manager, outside, remote
from svcore import objective as goals
from svcore import study as studies
from svcore import branches, how_far, next_sets, night, reach, steady, steer, study_lock, sweeps_common
from svcore.rounds import loop_state, loop_start


# ------------------------------------------------------------------ U1: a round whose runner is gone

_LOOKED: Dict[str, float] = {}
_CUT: Dict[str, float] = {}                 # studies whose round the app left in the middle: looked at again, a few seconds apart
LOOK_AGAIN_S = 3.0
LATE_FOR_S = 900.0                          # how long a round that ended is looked at again for results that come late


def _late(path: str) -> List[int]:
    return [k for k, since in list((L.LATE.get(path) or {}).items()) if outside.now() - since < LATE_FOR_S]


_READING: Dict[str, Dict[int, float]] = {}      # study -> the round whose late results are being read now, since when: in the study, and its point not yet


def _landed(s: studies.Study, k: int) -> bool:
    """More of a round's results are there than the study has."""
    r = next((x for x in s.history if x.round == k), None)
    return r is not None and L.status(copy.deepcopy(s), k, collect=False, save=False)["counts"]["done"] > sum(p.state == "done" for p in r.proposals)


def _no_end(s: studies.Study, r: studies.Round, rec: Dict[str, Any]) -> bool:
    """Every program of the round has ended, and the app was gone in the seconds it waits for what they wrote: nobody ended the round.
    (Only one of this PC's pool or a wrapper: a farm's is not ours to end.)"""
    return bool(rec.get("finished")) and not rec.get("ended") and any(p.state == "submitted" for p in r.proposals) and bool(L.workers(s) or rec.get("run_as") == "wrapper")


def _came_since(path: str) -> bool:
    """A round the app was closed in: a run it had started may go on without it, and its result be there only now. Only looked at."""
    if outside.now() - _CUT.get(path, 0.0) < LOOK_AGAIN_S:
        return False
    try:
        s = studies.load(path)
        saved = sum(q.state == "done" for q in s.history[-1].proposals) if s.history else 0
        rec = L._read_record(L.round_dir(s, s.history[-1])) if s.history else {}
        if s.history and _no_end(s, s.history[-1], rec):
            _CUT[path] = outside.now()
            return True
        if any(_landed(s, k) for k in _late(path)):               # it ended, and a run that ended well had no result yet
            _CUT[path] = outside.now()
            return True
        if _late(path):
            _CUT[path] = outside.now()
            if (rec.get("interrupted") or {}).get("why") != "closed":
                return False
        if (rec.get("interrupted") or {}).get("why") != "closed":
            _CUT.pop(path, None)
            return False
        _CUT[path] = outside.now()
        now = interrupted(s)                                      # (looks at the files too: `back` is as they are)
        if now is None:                                           # every run of it came
            _CUT.pop(path, None)
        return now is None and saved < len(s.history[-1].proposals) or now is not None and now["back"] > saved
    except (OSError, ValueError, L.LauncherError):
        return False


def settle(path: str) -> None:
    """The study is opened, or asked about: a round that nobody runs any more is ended for the program that ran it - its
    results read, its table written, its point added - and is then a stopped round, which goes on. Looked at once per
    study, and again when a runner died since (its lock is there still)."""
    path = os.path.abspath(path)
    lock = study_lock.lock_file(path)
    if study_lock.held(path) or study_lock.runner(path) is not None or remote.starting(path) is not None or (
            path in _LOOKED and not os.path.exists(lock) and not ((path in _CUT or path in L.LATE) and _came_since(path))):
        return
    try:
        s = studies.load(path)
        _LOOKED[path] = outside.now()
        if s.demo is not None or not s.history or busy(s):
            return
        with study_lock.running(path):                           # nobody starts it meanwhile; a dead lock is taken over, and released
            for k in _late(path):
                if _landed(s, k):
                    _READING[path] = {k: 0.0}
                    try:
                        read_round(s, k)
                    finally:
                        _READING.pop(path, None)
                    s = studies.load(path)
            s = _settle_rounds(s)
        # (by what the study has: a result that lands between that look and this one is one to come back for too)
        last = s.history[-1]
        rec = L._read_record(L.round_dir(s, last))
        if (rec.get("interrupted") or {}).get("why") == "closed" and any(q.state != "done" for q in last.proposals) or _no_end(s, last, rec):
            _CUT[path] = outside.now()
    except (OSError, ValueError, study_lock.StudyBusy, L.LauncherError, sweeps_common.StudyError):
        return


def read_round(s: studies.Study, k: int) -> Dict[str, Any]:
    """A round's results read again (*Read the results again*, or by itself when they came late): its table, its point - so its best is said beside the others' -
    and what was said of a round that gave nothing is no longer said. The round's report."""
    rep = L.merge(s, k)
    s = studies.load(s.path) if s.path else s
    r = L.get_round(s, k)
    if any(p.state == "done" for p in r.proposals):
        at = replace(s, history=[x for x in s.history if x.round <= k])
        try:
            append_point(s, measure(at))
        except (sweeps_common.StudyError, ValueError):       # no goal yet, or a table that cannot be ranked: the round is read all the same
            pass
        if r is s.history[-1]:
            ERRORS.pop(loop_state._key(s), None)
    return rep


def _settle_rounds(s: studies.Study) -> studies.Study:
    """Each round with no end written that has no runner: ended (launcher.status does it), and the last one's point."""
    for r in list(s.history):
        rdir = L.round_dir(s, r)
        rec = L._read_record(rdir)
        # (ended, and the app was gone before its results were in the table: they are read now)
        unread = bool(rec.get("ended")) and float(rec.get("collected_at") or 0) < float(rec["ended"].get("at") or 0) and any(p.state == "submitted" for p in r.proposals)
        unread = unread or _no_end(s, r, rec)
        if not rec or rec.get("ended") and not rec.get("interrupted") and not unread or not night._gone(s, rdir, rec) and not rec.get("interrupted") and not unread:
            continue
        L.status(s, r.round)
        s = studies.load(s.path)
        if any(q.state == "done" for q in s.history[-1].proposals) and all(p["round"] != s.history[-1].round for p in points(s)):
            append_point(s, measure(s))
    return s


def interrupted(s: studies.Study) -> Optional[Dict[str, Any]]:
    """The last round, when it was stopped with runs that never ran: {round, sent, back, failed, left, why, at}. why: closed (the
    program that ran it is gone) | not_started (`said`: why it could not be) | disk_full | stopped (Stop now). None: nothing to go on with."""
    left = _left_of_stopped(s)
    if not left:
        return None
    r = s.history[-1]
    rec = L._read_record(L.round_dir(s, r))
    states = [q.state for q in r.proposals]
    failed_to = None if rec else r.extra.get("not_started")
    return {**({"said": str(failed_to)} if failed_to else {}), "round": r.round, "sent": len(states), "back": states.count("done"), "failed": sum(q.state == "failed" and q.run_id not in left for q in r.proposals),
            "left": len(left), "why": (rec.get("interrupted") or {}).get("why") or rec.get("halted") or ("stopped" if rec else "not_started" if failed_to else "closed"),
            "at": (rec.get("interrupted") or {}).get("at") or rec.get("stopped_at")}


def stop_elsewhere(s: studies.Study, now: bool = False) -> Optional[Dict[str, Any]]:
    """Stop the loop of another program (the command line's from another, or the app's): who was asked, or None."""
    return study_lock.ask_stop(s.path, now) or remote.stop_starting(s.path, now) if s.path else None


def _hear(path: str) -> Any:
    return loop_state._HEARS.setdefault(os.path.abspath(path), threading.RLock())


def busy(s: studies.Study) -> bool:
    th = loop_state._RUN.get(loop_state._key(s))
    return bool(th and th.is_alive()) or bool(s.path) and (remote.starting(s.path) is not None or _hear_manager(os.path.abspath(s.path)))


ENDED_UNSAID = ("The rounds stopped unexpectedly: the program that manages them ended (it was closed by the system, or the "
                "computer ran out of memory). What came back is kept - press Run again: only the runs that are missing are run.")


def _hear_manager(path: str) -> bool:
    """Whether the app's manager runs the study; when it is over, what it left is taken: its error, a sleep, results it
    still awaited - and one that ended without a word is said, and its round ended."""
    if manager.alive(path):
        return True
    if study_lock.who() != "app":                # a command that only looks leaves it for the app to say
        return False
    with _hear(path):
        st = manager.ended(path)
        if st is None:
            return False
        if st.get("error"):
            ERRORS[path] = st["error"]
        if st.get("slept"):
            loop_state.SLEPT[path] = st["slept"]
        if st.get("late"):
            L.LATE[path] = {int(k): v for k, v in st["late"].items()}
        if not st.get("ended"):
            _unsaid(path, st)
            study_lock.clear_dead(path)
            _LOOKED.pop(path, None)
            settle(path)
    return False


NOT_BEGUN = ("The rounds did not begin: the study was waiting, and its folder was moved, or the computer or the program that waited was "
             "stopped. Nothing ran - press Run again.")


def _unsaid(path: str, st: Dict[str, Any]) -> None:
    """A manager that is over and whose state does not say how: on a full disk its last word could not be written beside the
    study - the list's line may have it; else the disk, else: it ended without a word."""
    if st.get("begin"):
        ERRORS[path] = NOT_BEGUN
        return
    e = jobs.read(jobs.id_of(path)) or {}
    if e.get("ended_at") and e.get("how") != "died" and st.get("pid") in (None, e.get("pid")) and float(e.get("began") or 0) >= float(st.get("at") or 0) - 1:
        if e.get("error"):
            ERRORS[path] = e["error"]
    elif night._free(os.path.dirname(path)) < night.NO_ROOM:
        ERRORS[path] = night.disk_full(os.path.dirname(path))
    else:
        log = st.get("log") or ""
        ERRORS[path] = ENDED_UNSAID + (f" Its output ends with:\n{log}" if "Traceback" in log else "")


def _set_key(s: studies.Study, vals: Dict[str, Any]) -> tuple:
    """A run's set (the shared parameters, by their common names) as a key - numbers compared as numbers."""
    raw = {shared: col for t in s.tables for col, shared in t.rename.items()}
    out = []
    for n in loop_start.start_names(s):
        v = vals.get(n) if vals.get(n) is not None else vals.get(raw.get(n, n))
        out.append(studies.same_cell(v))
    return tuple(out)


def seeds_asked(s: studies.Study) -> Dict[tuple, set]:
    """MC: per set, the seeds asked of it in any round so far (whatever came of them)."""
    from svcore import montecarlo
    mc = montecarlo.settings(s)
    out: Dict[tuple, set] = {}
    if mc is None:
        return out
    for r in s.history:
        for p in r.proposals:
            v = p.values.get(mc.column)
            if v is not None:
                out.setdefault(_set_key(s, p.values), set()).add(int(round(float(v))))
    return out


def wants_samples(s: studies.Study, rk: Optional[Dict[str, Any]] = None) -> bool:
    """MC adaptive: the best and the runner-up are not told apart yet and the leaders can still get more samples."""
    from svcore import montecarlo
    mc = montecarlo.settings(s)
    if mc is None or mc.adaptive is None or not mc.per_run:
        return False
    if rk is None:
        try:
            rk = sweeps_common.rank(s)
        except sweeps_common.StudyError:
            return False
    cmp = (rk.get("monteCarlo") or {}).get("compare")
    if not cmp or cmp.get("verdict") == "better":
        return False
    asked = seeds_asked(s)
    tops = [r["values"] for r in rk["rows"] if r["feasible"]][:mc.adaptive.top]
    return any(len(asked.get(_set_key(s, v), set())) < mc.adaptive.up_to for v in tops)


STRATEGIES = ("pool", "left", "near", "genetic", "external", "manual")


def next_settings(s: studies.Study) -> Dict[str, Any]:
    """EV5 (`next.strategy`, `next.pick`, `next.external`, `next.stop`): how the next round is chosen and when the loop
    stops. A study without them: near the best (W15's kinds), today's stop rule."""
    ex = s.next.extra
    st = ex.get("strategy")
    pick = ex.get("pick") if isinstance(ex.get("pick"), dict) else None
    ext = ex.get("external") if isinstance(ex.get("external"), dict) else {}
    stop = ex.get("stop") if isinstance(ex.get("stop"), dict) else None
    manual = ex.get("manual") if isinstance(ex.get("manual"), dict) else {}      # SX2: the hand envelope kept in Next runs
    return {"strategy": st if st in STRATEGIES else "near", "pick": pick, "external": ext, "stop": stop, "manual": manual}


GOAL_MORE = " ## "            # after it: how the sets are judged (MS-1); a goal recorded before has none


def goal_of(s: studies.Study) -> str:
    """The goal a round was judged by, as one string (each table's objective and limits): a best found under another
    goal is not compared with it (the owner, 2026-12-14: the goal changed between rounds). MS-1: after GOAL_MORE, how a
    set is judged - over its scenarios (aggregate), the scenario values left out, a weighted goal's outputs and shares,
    Monte Carlo's statistic and chance, how the tables combine. Compare two with `goal_same`, never with ==."""
    base = "; ".join(f"{t.id}: {t.objective.sense} {t.objective.expr.replace(' ', '')} | {', '.join(c.replace(' ', '') for c in t.constraints)}"
                     for t in s.tables)
    more = []
    for t in s.tables:
        drop = {str(c): sorted(map(str, v)) for c, v in sorted(t.drop.items(), key=lambda x: str(x[0])) if v}
        ts = goals.terms(t.objective)
        more.append(f"{t.id}: over={t.aggregate or 'worst'}"
                    + (f" without={json.dumps(drop, sort_keys=True)}" if drop else "")
                    + (f" weights={json.dumps([list(x) for x in goals.same(t.objective)])}" if ts else ""))
    from svcore import montecarlo
    mc = montecarlo.settings(s)
    if mc is not None:
        more.append(f"mc={mc.statistic}@{mc.chance:g}")
    if goals.front_of(s):
        more.append("combine=front")
    if len(s.tables) > 1:
        w = {k: v for k, v in sorted(s.combine.weights.items()) if v != 1}
        more.append(f"combine={sweeps_common.combine_mode(s)}" + (f" {json.dumps(w)}" if w else ""))
    return base + GOAL_MORE + "; ".join(more)


def _own_names(goal: str, s: Optional[studies.Study]) -> str:
    """A goal string with each renamed column under the table's own name (`rename`: own -> the study's name): a column
    renamed in the middle of a study (energy -> E, MS-1) is the same goal."""
    if s is None:
        return goal
    import re

    from svcore.formula import ref
    for t in s.tables:
        for own, name in t.rename.items():
            if name and name != own:
                # (the names as an expression has them, and the goal string without its spaces)
                a, b = (ref(x).replace(" ", "") for x in (name, own))
                goal = goal.replace(a, b) if a != name else re.sub(rf"(?<![\w.]){re.escape(a)}(?![\w.])", lambda _m, o=b: o, goal)   # type: ignore[misc]
    return goal


def _goal_at(p: Dict[str, Any]) -> Optional[str]:
    """A round's goal as it is compared: by the files' own names - a column renamed since, and the rename undone, is the same goal."""
    return p.get("goal_own") or p.get("goal")


def _by_shares(base: str, more: str) -> str:
    """The first part of a goal, a weighted table's expression left out: it is made of the results' shares (in the second part) and their scales, and is written
    a little differently by whoever made it last."""
    for tid in re.findall(r"(?:^|; )([^:;]+): over=[^;]*? weights=", more):
        base = re.sub(rf"(?:(?<=; )|^){re.escape(tid)}: \w+ [^|]*\|", f"{tid}: |", base)
    return base


def goal_same(a: Optional[str], b: Optional[str], s: Optional[studies.Study] = None) -> bool:
    """Two recorded goals are one goal. A point written before goals were kept has none: the same. One written before
    MS-1 says only the objective and the limits (no GOAL_MORE part): compared by those - it is not "another goal"
    because the string grew."""
    if a is None or b is None or a == b:
        return True
    a, b = _own_names(a, s), _own_names(b, s)
    (a0, am, a1), (b0, bm, b1) = a.partition(GOAL_MORE), b.partition(GOAL_MORE)
    return (a0 == b0 or bool(am and bm) and _by_shares(a0, a1) == _by_shares(b0, b1)) and (not am or not bm or a1 == b1)


def goal_words(goal: Optional[str], s: Optional[studies.Study] = None) -> str:
    """A recorded goal for a reader: the objective and the limits (`min energy | overshoot<4`), the table's id only
    when the study has several."""
    import re
    base = re.sub(r'\bcol\("((?:[^"\\]|\\.)*)"\)', r"\1", (goal or "").partition(GOAL_MORE)[0])       # (a name as a person reads it)
    if s is not None and len(s.tables) == 1 and base.startswith(f"{s.tables[0].id}: "):
        base = base[len(s.tables[0].id) + 2:]
    return base.strip().rstrip("|").strip()


def goal_parts(goal: Optional[str], table: str) -> Optional[Dict[str, Any]]:
    """A recorded goal of one table, for the page's words: {sense, expr, limits, over (how a set is judged; None: not recorded)}."""
    base, _, more = (goal or "").partition(GOAL_MORE)
    mine = next((x.partition(": ")[2] for x in base.split("; ") if x.startswith(f"{table}: ")), None)
    if mine is None:
        return None
    aim, _, limits = mine.partition("|")
    sense, _, expr = aim.strip().partition(" ")
    over = next((x.partition(": over=")[2].split(" ")[0] for x in more.split("; ") if x.startswith(f"{table}: over=")), None)
    return {"sense": sense, "expr": expr.strip(), "limits": [x.strip() for x in limits.split(", ") if x.strip()], "over": over}


def no_goal(goal: Optional[str]) -> bool:
    """A recorded goal of a study that aimed at nothing yet: no output, no limit (J20: the first goal is set, not changed)."""
    if goal is None:
        return False
    import re
    base = goal.partition(GOAL_MORE)[0]
    return all(re.fullmatch(r"\s*(?:[^:|]*:)?\s*(?:min|max)\s*\|?\s*", x) for x in base.split(";"))


def goal_since(s: studies.Study, pts: Sequence[Dict[str, Any]]) -> Tuple[Optional[int], Optional[str]]:
    """(the round after which the goal of now came, the goal before it in words); (None, None): the goal is the one it always
    was, or the first there is."""
    now = goal_of(s)
    same = [goal_same(_goal_at(p), now, s) for p in pts]
    first = next((i for i in range(len(pts)) if all(same[i:])), len(pts))
    if not first or no_goal(pts[first - 1].get("goal")):
        return None, None
    return pts[first - 1]["round"], goal_words(pts[first - 1].get("goal"), s)


def keep_target(s: studies.Study) -> studies.Study:
    """MS-1: the stop rule *The goal reaches* belongs to the goal it was typed for: `next.stop.target_goal`, written
    once - at the first round after the number was typed (the page drops it when the number changes). A number typed
    for `min energy` must not stop a loop that now maximises phase_margin."""
    rules = next_settings(s)["stop"]
    if not s.path or rules is None or not _is_number(rules.get("target")) or rules.get("target_goal"):
        return s
    s = studies.load(s.path)
    s.next.extra["stop"] = {**s.next.extra["stop"], "target_goal": goal_of(s)}
    studies.save(s)
    return s


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def target_of(s: studies.Study) -> Tuple[Optional[float], Optional[str]]:
    """(the target that applies to the goal of now, the goal an ignored target was typed for - in words)."""
    rules = next_settings(s)["stop"] or {}
    tgt = rules.get("target")
    if not isinstance(tgt, (int, float)) or isinstance(tgt, bool):
        return None, None
    was = rules.get("target_goal")
    if isinstance(was, str) and was and not no_goal(was) and not goal_same(was, goal_of(s), s):
        return None, goal_words(was, s)
    return float(tgt), None


def _seen_by_search(s: studies.Study, rk: Dict[str, Any]) -> Optional[next_sets.Known]:
    """The ranking's rows that lie in the ranges and conditions typed now; None: the app does not search this study (a design's branches,
    no ranges)."""
    if branches.tree(s) is not None or not s.search.params:
        return None
    try:
        return next_sets.known_of(s, loop_start.start_names(s), ranking=rk)
    except (sweeps_common.StudyError, ValueError, KeyError):
        return None


def measure(s: studies.Study) -> Dict[str, Any]:
    """After a round: runs done so far and the best value found (no reference: the loop's own view)."""
    done = sum(1 for r in s.history for p in r.proposals if p.state == "done")
    try:
        rk = sweeps_common.rank(s, detail=True)
    except sweeps_common.StudyError:
        rk = {"rows": []}
    best = within = next((x for x in rk["rows"] if x["feasible"]), None)
    kn = _seen_by_search(s, rk) if best is not None else None
    if kn is not None:                               # one run before a range or a condition was changed is a fact, not what the search is after now
        within = next((x for x in kn.rows if x["feasible"]), None)
    out = {"round": s.history[-1].round if s.history else 0, "runs": done,
           "best": None if best is None else float(best["score"]), "values": None if best is None else best["values"],
           "gap_pct": None, "at": outside.now(), "goal": goal_of(s), "goal_own": _own_names(goal_of(s), s), **reach.point(rk, s)}
    if kn is not None and np.isfinite(kn.runs.goal).any():
        out["spread"] = float(how_far.spread(kn.runs.goal))
        if rk.get("monteCarlo") is None and (by := steer.jumps(kn.runs, steer.units(kn.space, np.asarray(kn.space.words, bool), kn.runs.x), kn.space.words)) is not None:
            out["jumps"] = round(by, 3)                 # (said with *converged*: the best may be a lucky run)
    if kn is not None and (along := kn.front()) is not None:
        out["front"] = along                         # several goals: converged is a front that does not grow (still)
    if within is not best:                           # the best lies outside the ranges typed now: the best of those inside, by which the search goes on
        out["within"] = None if within is None else {"values": within["values"], "best": None if within["score"] is None else float(within["score"])}
    if s.history and s.history[-1].extra.get("check"):
        out["check"] = True
    if s.history and s.history[-1].extra.get("strategy") == steady.KEY:
        out["steady"] = True                         # (a round beside the search: convergence skips it)
        a = steady.answer(s, rk)
        if a is not None and not a["steady"]:
            out["instead"] = steady.instead(s, next_sets.known_of(s, loop_start.start_names(s)))
    if rk.get("monteCarlo") is not None:
        # MC: a round of more samples only is not a round the best "stayed" (convergence skips it); while the leaders
        # can still be told apart by more samples the loop has not converged
        if s.history and s.history[-1].extra.get("strategy") == "samples":
            out["samples"] = True
        out["mc_open"] = wants_samples(s, rk)
        cmp = rk["monteCarlo"].get("compare")
        out["mc_verdict"] = cmp.get("verdict") if cmp else None
    if branches.tree(s) is not None:                 # SX3: each branch's best (the rule that stops a branch reads it)
        from svcore.sweep.options import path_label
        per: Dict[str, Any] = {}
        for path in branches.all_branches(s):
            try:
                rows = sweeps_common.rank(branches.view(s, path))["rows"]
            except sweeps_common.StudyError:
                rows = []
            b = next((x for x in rows if x["feasible"]), None)
            per[path_label(path)] = None if b is None or b["score"] is None else float(b["score"])
        out["branches"] = per
    return out


def busy_elsewhere(s: studies.Study) -> bool:
    """Another program runs the study: its round may have no record yet."""
    return bool(s.path) and study_lock.runner(s.path) is not None


def _left_of_stopped(s: studies.Study) -> Optional[set]:
    """The runs Stop now left without a result in the last round (their ids)."""
    if not s.history or not s.path:
        return None
    last = s.history[-1]
    try:
        rdir = L.round_dir(s, last)
        if L.running(s, last.round):
            return None
        rec = L._read_record(rdir)
        if not rec and last.extra.get("sent") and not busy_elsewhere(s) and all(q.state in ("pending", "submitted") for q in last.proposals):
            return {q.run_id for q in last.proposals} or None        # cut off before its first run started
        ended = (rec.get("ended") or {}).get("reason")
        if ended != "stopped":
            return None
        st = L.status(s, last.round, collect=False, save=False)
    except L.LauncherError:
        return None
    left = {x["run_id"] for x in st["runs"] if x["state"] == "missing"}
    return left or None


# ------------------------------------------------------------------ the progress file

def progress_path(s: studies.Study) -> str:
    """`loop_progress.json` beside the study - unless it is another study's of the same folder (A5: a new study showed
    the rounds of the one before): then a file of its own, `loop_progress_<study>.json`."""
    first = os.path.join(s.folder, loop_state.PROGRESS)
    if not s.path:
        return first
    stem = os.path.basename(s.path)
    stem = stem[:-len(studies.STUDY_SUFFIX)] if stem.endswith(studies.STUDY_SUFFIX) else stem
    own = os.path.join(s.folder, f"loop_progress_{stem}.json")
    if os.path.isfile(own):
        return own
    pts = _read_points(first)
    said = {p.get("study") for p in pts} - {None}
    if said:
        me = os.path.basename(s.path)
        # written by a study whose file is gone: this one renamed
        return first if me in said or not any(os.path.isfile(os.path.join(s.folder, str(x))) for x in said) else own
    # a file of before studies were named in it: the study knows its own by its rounds
    return first if not pts or {p.get("round") for p in pts} <= {r.round for r in s.history} else own


def _read_points(path: str) -> List[Dict[str, Any]]:
    try:
        d = json.loads(read_text(path))
    except (OSError, ValueError):
        return []
    return [p for p in d if isinstance(p, dict)] if isinstance(d, list) else []


def points(s: studies.Study) -> List[Dict[str, Any]]:
    """The points as each round wrote them (append_point, mark). What is shown or decided by: counted_points."""
    return _read_points(progress_path(s))


def append_point(s: studies.Study, point: Dict[str, Any]) -> None:
    pts = [p for p in points(s) if p["round"] != point["round"]] + [{**point, **({"study": os.path.basename(s.path)} if s.path else {})}]
    pts.sort(key=lambda p: p["round"])
    atomic_write(progress_path(s), json.dumps(pts))      # whole: the page reads it while the loop writes


ERRORS: Dict[str, str] = {}


def stop(s: studies.Study, now: bool = False) -> None:
    """Stop after the round that is running (its runs finish; nothing new is sent); now: its runs are ended too."""
    if stop_elsewhere(s, now) is None:               # another program's loop hears it through its lock
        loop_state._STOP[loop_state._key(s)] = True
        if not now:
            return
        k = loop_state._going_round(s)
        if k is None and busy(s):
            loop_state._STOP_NEXT.add(loop_state._key(s))
        else:
            L.stop_now(s, k)
