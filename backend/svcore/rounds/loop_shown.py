"""What the panel shows: the progress, the rounds and what was tried, and what changed in the table between them."""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Sequence

import pandas as pd

from svcore import launcher as L
from svcore.launch import manager, pace, remote, told
from svcore import study as studies
from svcore import branches, estimates, next_sets, reach, steady, study_lock, sweeps_common, whole
from svcore.rounds import loop_state, loop_start, loop_goal, loop_propose, loop_watch, loop_run, loop_points

_RANKED: Dict[str, Dict[str, Any]] = {}     # the last rankings the progress was read from (read only)


def _ranking(s: studies.Study) -> Dict[str, Any]:
    """The ranking for the progress. The page asks every second while a round runs, and what it is made of changes when results
    are read, not before: worked out again only then."""
    try:
        key = loop_run._made_of(s, launcher=studies.to_dict(s).get("launcher"))
    except OSError:                                                  # (a table is being written now)
        return sweeps_common.rank(s, detail=True)
    with loop_run._PROPOSED_LOCK:
        had = _RANKED.get(key)
    if had is None:
        had = sweeps_common.rank(s, detail=True)
        with loop_run._PROPOSED_LOCK:
            while len(_RANKED) >= 2:
                _RANKED.pop(next(iter(_RANKED)))
            _RANKED[key] = had
    return had


# ------------------------------------------------------------------ what the panel shows

def so_far(s: studies.Study, now: Dict[str, Any], ranked: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """U5: the best while the round runs: {round, back, sent, best, held, of, at} - no star: some of it is still to come. None:
    nothing of this round is in the ranking yet."""
    on = ranked.get("computed_on") or {}
    if now["round"] not in (on.get("rounds") or []) or "counts" not in ranked:          # (no goal yet: nothing is ranked)
        return None
    top = next((x for x in ranked.get("rows") or [] if x["feasible"]), None)
    try:
        at = os.path.getmtime(os.path.join(L.round_dir(s, L.get_round(s, now["round"])), f"collected_{s.tables[0].id}.csv"))
    except OSError:
        return None
    return {"round": now["round"], "back": now["done"], "sent": now["sent"], "best": top and {"values": top["values"], "score": top["score"], "results": ranked.get("best_results")},
            "held": ranked["counts"]["feasible"], "of": ranked["counts"]["values"], "at": at}


def _now_or_none(s: studies.Study) -> Optional[Dict[str, Any]]:
    try:
        return pace.now_of(s)
    except (OSError, ValueError, KeyError, L.LauncherError):
        return None


def _other(s: studies.Study) -> Optional[Dict[str, Any]]:
    """E2: the command line (or another window) runs the study - never the app's own manager."""
    if not s.path or study_lock.manager(s.path):
        return None
    return study_lock.runner(s.path)


def live_counts(s: studies.Study, now: Optional[Dict[str, Any]] = None) -> Dict[str, int]:
    states = [p.state for r in s.history for p in r.proposals]
    other = _other(s)
    running_now = loop_goal.busy(s) or L.running(s) or other is not None
    live = {"done": states.count("done"), "running": states.count("submitted") + states.count("pending") if running_now else 0,       # (a stopped round's: they never ran)
            "failed": states.count("failed"), "waiting": 0}
    if now is not None:                              # U4: waiting is not running
        last = [p.state for r in s.history if r.round == now["round"] for p in r.proposals]
        return {"done": live["done"] - last.count("done") + now["done"], "running": now["running"], "waiting": now["waiting"],
                "failed": live["failed"] - last.count("failed") + now["failed"]}
    if running_now and s.history:
        try:
            st = L.status(s, collect=False, save=False)
            live = {"done": live["done"] - sum(1 for p in s.history[-1].proposals if p.state == "done") + st["counts"]["done"],
                    "running": st["counts"]["submitted"], "failed": live["failed"] + st["counts"]["failed"], "waiting": 0}
        except L.LauncherError:
            pass
    return live


def tried(s: studies.Study, ranked: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Every value of the shared parameters proposed so far, with its round and whether it holds everywhere. ranked: given
    the ranking it was read from."""
    feas: Dict[tuple, bool] = {}
    try:
        rk = _ranking(s)
        if ranked is not None:
            ranked.update(rk)
        for row in rk["rows"]:
            feas[tuple(sorted(row["values"].items()))] = row["feasible"]
    except sweeps_common.StudyError:
        if ranked is not None:                       # no goal yet: nothing to rank, and runs that did not come back all the same
            try:
                ranked.update(sweeps_common.computed_on(sweeps_common.load_tables(s)))
            except (sweeps_common.StudyError, OSError, ValueError):
                pass
    names = [p.name for p in s.shared]
    out, seen = [], set()
    for r in s.history:
        for p in r.proposals:
            t = next((x for x in s.tables if x.id == p.table), None)
            own = {c: o for o, c in (t.rename.items() if t else [])}
            fill = sweeps_common.table_fill(t) if t else {}          # MS-1: an input added since - its value then
            v = {n: p.values.get(own.get(n, n), fill.get(n)) for n in names}
            key = tuple(sorted(v.items()))
            if key in seen:
                continue
            seen.add(key)
            out.append({"values": v, "round": r.round, "feasible": bool(feas.get(key, False)), "state": p.state})
    return out


CHANGE_VALUES = 20                 # the values of a removed input listed (for the choice of the one to keep)


def changes(s: studies.Study) -> Dict[str, Any]:
    """MS-1: what changed in the columns since the earlier rounds, for Next runs to say (and to ask the one thing
    each needs) - never a silent mix:
    * added:   an input the study varies, or a scenario, that earlier rounds' runs were not given - {column, rounds, fill}: `fill`
               (tables[].fill) is the value those runs had; without it their sets are kept out of the best;
    * removed: an input earlier rounds varied that the study no longer names as one - {column, rounds, values, only}:
               runs that differ only in it now count as one set; `only` (tables[].only) keeps the runs of one value;
    * empty:   an output the goal or a limit reads that some rounds have no value for - {column, rounds, runs};
    * unsent:  inputs the command does not carry (launcher.unsent_inputs)."""
    out: Dict[str, Any] = {"added": [], "removed": [], "empty": [], "unsent": []}
    if not s.history or not any(q.state == "done" for r in s.history for q in r.proposals):
        if s.history:                                # no run gave a result: there is no earlier run to ask about
            try:
                out["unsent"] = L.unsent_inputs(s)
            except L.LauncherError:
                pass
        return out
    try:
        out["unsent"] = L.unsent_inputs(s)
    except L.LauncherError:
        pass
    try:
        tds = {td.spec.id: td for td in sweeps_common.load_tables(s)}
    except (sweeps_common.StudyError, OSError, ValueError):
        tds = {}
    names = loop_start.start_names(s)
    numbers = set(L.index_columns(s))
    for t in s.tables:
        own = {c: o for o, c in t.rename.items()}
        common = dict(t.rename)
        fill, only = sweeps_common.table_fill(t), sweeps_common.table_only(t)
        mine = [(r.round, p) for r in s.history for p in r.proposals if p.table == t.id]
        inputs = list(dict.fromkeys([*names, *sweeps_common.scenario_names(s, t)]))
        late = set(sweeps_common.late_inputs(s, t, inputs))
        for n in inputs:
            lack = sorted({k for k, p in mine if own.get(n, n) not in p.values}) if n in late else []
            if lack and not any(x["column"] == n for x in out["added"]):
                out["added"].append({"column": n, "rounds": lack, "fill": fill.get(n)})
        td = tds.get(t.id)
        if td is None:
            continue
        seen: Dict[str, Dict[Any, None]] = {}
        where: Dict[str, set] = {}
        for k, p in mine:
            for c, v in p.values.items():
                c = common.get(c, c)
                seen.setdefault(c, {})[v] = None
                where.setdefault(c, set()).add(k)
        said = set(names) | sweeps_common.said_inputs(s, t)
        for c, vals in seen.items():
            if c in said or c.lower() in numbers or len(vals) < 2:
                continue
            if not any(x["column"] == c for x in out["removed"]):
                out["removed"].append({"column": c, "rounds": sorted(where[c]), "values": list(vals)[:CHANGE_VALUES],
                                       "only": only.get(c)})
        if "round" in td.df.columns:
            exprs = [t.objective.expr, *t.constraints]
            for c in dict.fromkeys(c for e in exprs if e for c in sweeps_common.columns_in(e, td.df)):
                if td.roles.get(c) in ("shared", "scenario", "local"):
                    continue
                blank = td.df[c].isna()
                if not blank.any():
                    continue
                per = blank.groupby(td.df["round"]).all()
                rounds = sorted(int(k) for k, v in per.items() if v and pd.notna(k))
                out["empty"].append({"column": c, "rounds": rounds, "runs": int(blank.sum())})
    return out


TABLE_TEXTS = {
    "table_added": "The table gets a column {column}; {rounds} have {value}.",
    "table_added_empty": "The table gets a column {column}; {rounds} have it empty until you say what it was.",
    "table_removed": "The column {column} stays in the table with what {rounds} ran; from round {next} it has what the program reports.",
    "table_renamed": "The column {was} is called {column} in the table, in every round.",
    "table_output": "The table gets a result {column}; in {rounds} it is there if the files have it.",
}


def table_changes(s: studies.Study) -> List[Dict[str, Any]]:
    """K4: what the columns changed since the last round do to the final table, before the next one is sent:
    [{code, args, text}] (TABLE_TEXTS); `rounds` in the arguments is the list of their numbers. [] - nothing changes."""
    out: List[Dict[str, Any]] = []
    if not s.history or not any(p.state == "done" for r in s.history for p in r.proposals):
        return out
    last = s.history[-1]
    every = [r.round for r in s.history]

    def say(code: str, **args: Any) -> None:
        if not any(x["code"] == code and x["args"].get("column") == args.get("column") for x in out):
            shown = {**args, "rounds": _rounds_said(args.get("rounds") or [])}
            out.append({"code": code, "args": args, "text": TABLE_TEXTS[code].format(**shown)})
    record = L._read_record(L.round_dir(s, last)).get("columns") or {}
    for t in s.tables:
        plan = L.table_plan(s, t)
        own = {c: o for o, c in t.rename.items()}
        had = {c for p in last.proposals if p.table == t.id for c in p.values}
        if not had:
            continue
        given = {r.round: [p.values for p in r.proposals if p.table == t.id] for r in s.history}
        ever = {c for vs in given.values() for v in vs for c in v}
        for c in plan["inputs"]:
            o = own.get(c, c)
            if o not in had and (o in ever or c in plan["new"]):
                lack = [k for k, vs in given.items() if any(o not in v for v in vs)]
                v = plan["fill"].get(c)
                say("table_added_empty" if v is None else "table_added", column=c, rounds=lack, **({} if v is None else {"value": v}))
        for o in sorted(had):
            c = t.rename.get(o, o)
            if c not in plan["inputs"]:
                say("table_removed", column=c, rounds=[k for k, vs in given.items() if any(o in v for v in vs)], next=last.round + 1)
        was = record.get(t.id)                       # (a round of before this was kept: its names are not known)
        if was:
            for o in dict.fromkeys([*was["rename"], *t.rename]):
                a, b = was["rename"].get(o, o), t.rename.get(o, o)
                if a != b:
                    say("table_renamed", was=a, column=b)
            told = {own_ for c in was["outputs"] for own_ in [next((o for o, x in was["rename"].items() if x == c), c)]}
            for c in plan["outputs"]:
                if own.get(c, c) not in told:
                    say("table_output", column=c, rounds=every)
    return out


def _rounds_said(ks: Sequence[int]) -> str:
    """`round 1`, `rounds 1-3`, `rounds 1, 3-4`."""
    parts: List[List[int]] = []
    for k in sorted(ks):
        if parts and k == parts[-1][-1] + 1:
            parts[-1].append(k)
        else:
            parts.append([k])
    return ("round " if len(ks) == 1 else "rounds ") + ", ".join(str(p[0]) if len(p) == 1 else f"{p[0]}-{p[-1]}" for p in parts)


def _failed_round(s: studies.Study) -> Optional[Dict[str, Any]]:
    try:
        return whole.failures(s)
    except Exception:   # noqa: BLE001 - as _changes_or_none
        return None


def _table_changes_or_none(s: studies.Study) -> List[Dict[str, Any]]:
    try:
        return table_changes(s)
    except Exception:   # noqa: BLE001 - as _changes_or_none
        return []


def _changes_or_none(s: studies.Study) -> Optional[Dict[str, Any]]:
    try:
        return changes(s)
    except Exception:   # noqa: BLE001 - a note beside the round's button: never the reason the progress is not shown
        return None


def _offer(s: studies.Study, ranked: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """SWP-2: what can be checked of the best before it is chosen: {steady: runs of that round (0: its answer is there), change, still,
    elsewhere: runs of the round in other places}. None: there is no best, or the study's runs are not chosen this way."""
    if not s.history or branches.tree(s) is not None or not s.launcher.submit or not any(r["feasible"] for r in ranked.get("rows") or []) or not ranked.get("limits"):
        return None
    try:
        names = loop_start.start_names(s)
        got = steady.look(s, next_sets.known_of(s, names, ranking=ranked))
    except (sweeps_common.StudyError, ValueError):
        return None
    per = got["per"]
    return {"steady": len(got["sets"]) * per, "change": got["change"], "still": got["still"], "why_not": got["error"], "elsewhere": max(1, int(s.next.batch)) * per}


def _steady_said(s: studies.Study, ranked: Dict[str, Any], pts: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    a = steady.answer(s, ranked)
    if a is None:
        return None
    return {**a, "instead": next((p.get("instead") for p in reversed(pts) if p.get("round") == a["round"]), None)}


def late_of(path: str) -> Dict[int, float]:
    """The rounds whose results are still looked for - asked BEFORE the study is read, for `progress`: what stops being looked for is in the
    study by then (another request may read the last results while this answer is made). A round being read is one of them until its point is
    there: a page told "all of it is back, no more to come" beside no round asks no further, and its Results never opened."""
    path = os.path.abspath(path)
    loop_goal._hear_manager(path)
    return {**loop_goal._READING.get(path, {}), **L.looking(studies.Study(path=path))}


def progress(s: studies.Study, late: Optional[Dict[int, float]] = None, saved: bool = False) -> Dict[str, Any]:
    """The /api/sweeps/loop/progress shape: the rounds so far, the runs now, the best, every value tried. saved: `s` is its file as it was read
    a moment ago - read again when nothing runs any more: the round may have ended in between, and the page asks no further."""
    mine = loop_goal.busy(s)                       # first: what a manager that is over left is taken before the answer is made
    if saved and not mine:
        s = studies.load(s.path)
    pts = loop_run.counted_points(s)
    last = pts[-1] if pts else None
    other = _other(s)
    running_now = mine or L.running(s) or loop_state._key(s) in loop_watch._SENDING or other is not None
    # MS-1: the goal of now against the goal each round was judged by. Changed since the last round: that round's best
    # is another goal's number - not "the best", not "the answer"; the next round judges by the new one
    now = loop_goal.goal_of(s)
    round_now = _now_or_none(s) if running_now else None
    # pressed, and the round is still being made: what is there is the one before it, which has ended (its point is there)
    # (or runs of an earlier round are about to be sent again: the last one is not what runs)
    starting = running_now and not L.running(s) and (loop_state._key(s) in loop_watch._SENDING or loop_goal.busy(s) and bool(s.history) and (
        L.only_written(s, s.history[-1]) or any(p.get("round") == s.history[-1].round for p in loop_goal.points(s))))
    there = remote.starting(s.path) if s.path and running_now else None       # by SSH: seconds, and more when nobody answers
    starting = starting or there is not None
    if starting:
        round_now = None
    ranked: Dict[str, Any] = {}
    current = [loop_goal.goal_same(loop_goal._goal_at(p), now, s) for p in pts]
    unaimed = bool(pts) and not current[-1] and loop_goal.no_goal(pts[-1].get("goal"))       # the last round had no goal: the first one is set now
    changed = bool(pts) and not current[-1] and not unaimed
    since, goal_was = loop_goal.goal_since(s, pts)                                         # the goal changed after this round
    said = last.get("stop") if last and last.get("stop") in loop_points.STOP_STATES else None     # EV5: which condition stopped it
    if changed and said in ("converged", "target"):
        said = None
    done = loop_points.converged(pts, s) and not changed
    late = {**(late or {}), **L.looking(s)}
    look = None if running_now else loop_watch._looking(s, late)
    reason = ("running" if running_now else said if said else "exhausted" if last and last.get("exhausted")
              else "converged" if done else "error" if loop_watch._error_now(s) and not look else "stopped" if pts else "")
    target_was = loop_goal.target_of(s)[1]
    # the columns varied changed since the last round's best was found: that set is not a set of the study now
    best = None if not last or last["values"] is None or changed else loop_points.named_values(last["values"], s)
    if best is not None and set(best) != set(loop_start.start_names(s)):
        best = None
    tried_ = tried(s, ranked)
    # one star: the ranking's own, as Results has it (a round taken out, a table joined since the last round)
    top = next((x for x in ranked.get("rows") or [] if x["feasible"]), None)
    score = last["best"] if last else None
    if unaimed and top is not None:                  # the rounds there are, ranked by the first goal
        best, score = top["values"], top["score"]
    if best is not None and "rows" in ranked:
        best, score = (top["values"], top["score"]) if top is not None else (None, None)
    begin = loop_state.waits(s) if running_now and s.path else None
    return {"study": s.name, "begin": begin, "round": round_now["round"] if round_now else s.history[-1].round if s.history else 0, "running": running_now, "runner": other, "starting": starting or begin is not None, "starting_on": there,
            "converged": (reason == "converged" or (said is None and done)) and not changed,
            "exhausted": bool(last and last.get("exhausted")), "state": reason,
            "last": loop_watch.last_said(s), "error": "" if look else loop_watch._error_now(s), "arriving": bool(late), "looking": look,      # the page looks again by itself, and says so
            "written": None if running_now else L.written_now(s),       # a round nobody sent, and how many of its results are there all the same
            "again": loop_run.nothing_back(s),            # the next press sends the last round again (none of it came back)
            "outdated": not running_now and loop_run.outdated(s),             # ... made anew: its columns are not the study's any more
            "runs": live_counts(s, round_now),
            "now": round_now, "so_far": so_far(s, round_now, ranked) if round_now else None,         # U4, U5: the round that runs
            "interrupted": None if running_now else loop_goal.interrupted(s),                                   # U1: what to go on with
            "estimate": None if running_now else pace.estimate(s, 0), "slept": loop_state.SLEPT.get(loop_state._key(s)) or (manager.read_state(s.path) or {}).get("slept") if s.path else None,    # what one run takes, by the last round or the test run
            "points": [{"round": p["round"], "runs": p["runs"], "best": p["best"], "gap_pct": p.get("gap_pct"), "goal": p.get("goal"),
                        # MS-1: judged by the goal of now; the first round of another goal than the round before
                        "current": current[i], "new_goal": i > 0 and not loop_goal.no_goal(pts[i - 1].get("goal")) and not loop_goal.goal_same(loop_goal._goal_at(pts[i - 1]), loop_goal._goal_at(p), s),
                        **({k: p[k] for k in ("samples", "mc_open", "mc_verdict", "counted", "check", "steady", "within", "jumps", "front") if k in p})} for i, p in enumerate(pts)],   # MC: said per round
            # (SX3: the best has no value of another branch's parameters)
            "best": None if best is None or last is None else {"values": {k: v for k, v in best.items() if v is not None}, "score": score,
                                                                "results": ranked.get("best_results") if top is not None else None},
            "goal_changed": changed, "goal_since": since,
            "goal_was": goal_was,
            # the stop rule's target typed for another goal: not applied until it is typed again (or taken over)
            "target_ignored": None if target_was is None else {"target": (loop_goal.next_settings(s)["stop"] or {}).get("target"), "goal": target_was},
            # (not while a round runs: the page shows it between rounds, and the poll stays light)
            "changes": None if running_now else _changes_or_none(s),
            "table_changes": [] if running_now else _table_changes_or_none(s),
            "failed_round": None if running_now or look else _failed_round(s),        # V2, V5: the last round's failed runs, for its one line
            "estimates": None if running_now else estimates.about(s, loop_start.start_names(s), ranked),        # RES-1 C: what moves what, how well it is foretold
            "reach": reach.of(ranked), "checked": loop_propose.checked(s, pts), "steady": _steady_said(s, ranked, pts), "offer": None if running_now else _offer(s, ranked), "tried": tried_, "warnings": ranked.get("warnings", []), "computed_on": ranked.get("computed_on"),     # C1: what the best was computed on
            "axes": [p.name for p in s.shared], "strategy": loop_goal.next_settings(s)["strategy"],
            "launcher": {"command": list(s.launcher.submit), "mode": "run" if s.launcher.local_workers else s.launcher.submit_mode,
                         "local_workers": s.launcher.local_workers, "run_as": s.launcher.run_as or None, "results": loop_run.reads(s),
                         # A4: the pool size used when the study sets none (None: no default applies) - Run settings shows it
                         "default_workers": L.default_workers(s)}}
