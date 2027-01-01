"""What runs next: each way of choosing it (the pool, near the best, the genetic one, an outside optimizer), and why each set was chosen."""
from __future__ import annotations

import json
import os
from contextvars import ContextVar
from dataclasses import replace
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

from svcore import launcher as L
from svcore.atomic import atomic_write, read_text
from svcore.launch import outside, told
from svcore import study as studies
from svcore import around, branches, front, next_sets, ran_before, round_edit, steady, steer, sweeps_common, typed_left, typed_values, whole
from svcore.rounds import loop_start, loop_goal


def _all_left_out(s: studies.Study) -> bool:
    """B7: every round was left out: the next one is the start again."""
    out = L.round_choice(s, "left_out")
    return bool(s.history) and all(r.round in out for r in s.history)


def _add_round(s: studies.Study, k: int, rs: List[round_edit.Row], extra: Dict[str, Any]) -> Dict[str, Any]:
    """A round of exactly these runs, written into the study's history (each with the number it was shown with)."""
    round_edit.refuse(rs)
    runs = round_edit.proposals(s, k, rs)
    twice = studies.add_round(s, studies.Round(round=k, date=outside.date(),
                                               folder=s.next.folder.replace("{{round}}", str(k)), proposals=runs, extra=extra))
    studies.save(s)
    names = loop_start.start_names(s)
    return {"round": k, "candidates": len({tuple(studies.same_cell(r.values.get(n)) for n in names) for r in rs if not r.off}), "runs": len(runs) - twice,
            "exhausted": False}


def _template_runs(s: studies.Study) -> List[studies.Proposal]:
    """Runs that show which inputs a run of this study has: the last round's, else round 1's as it would be."""
    c = replace(s, history=list(s.history))
    studies.assign_run_indices(c)
    k = max((r.round for r in s.history), default=0) + 1
    try:
        names, sets, _ = loop_start.start_sets(replace(c, history=[]))
        loop_start.round_from_sets(c, k, names, sets[:1], "start", {}, save=False)
        return c.history[-1].proposals
    except L.LauncherError:
        if not c.history:
            raise
        top = max(studies.outside_number(c), *(studies.run_index(p) or 0 for r in c.history for p in r.proposals))
        return [replace(p, extra={"run_index": top + 1 + i}) for i, p in enumerate(c.history[-1].proposals)]


def missing_round(s: studies.Study, k: int, only: Optional[List[Dict[str, Any]]] = None, again: bool = False, rounds: Optional[Sequence[int]] = None, table: Optional[str] = None) -> Dict[str, Any]:
    """SC: run the missing scenarios - every set that ran some scenarios and not others gets the rest (only: just these
    sets), one round, reason "missing". again: *Run them again* - the runs that were sent and gave no result instead (a
    crash is not a scenario nobody asked for); rounds: of these rounds alone, each combination once."""
    from svcore import scenarios
    try:
        if again and rounds:
            f = whole.failures(s, round_=rounds[0]) if len(rounds) == 1 else None
            spent = {json.dumps(x, sort_keys=True, default=str) for x in ((f or {}).get("twice") or {}).get("combinations") or []}
            todo = [(t, v) for t, v in whole.lost_runs(s, rounds, table)
                    if json.dumps(whole._common(s, studies.Proposal(table=t, values=v)), sort_keys=True, default=str) not in spent]
        else:
            todo = scenarios.failed_runs(s, only=only) if again else scenarios.missing_runs(s, only=only)
    except sweeps_common.StudyError as e:
        raise L.LauncherError(str(e)) from None
    def same(tid: str, vals: Dict[str, Any]) -> Any:
        return tid, studies.same_values(vals)
    # a run already waiting is not asked for twice - in a round that is written, or runs (one that was stopped keeps "pending" on what never ran)
    # - unless these rounds' lost runs were asked for by their number: a round that is only written sends nothing by itself, and the button counted them
    waits = [r for r in s.history if L.only_written(s, r) and not (again and rounds) or L.running(s, r.round)]
    pend = {same(p.table, p.values) for r in waits for p in r.proposals if p.state in ("pending", "submitted")}
    runs = []
    for tid, vals in todo:
        if same(tid, vals) not in pend:
            runs.append(studies.Proposal(run_id=next_sets.run_id(s.name, k, tid, vals), table=tid, values=vals,
                                         reason="missing", state="pending"))
    if not runs:
        return {"round": k, "candidates": 0, "runs": 0, "exhausted": True}
    if again:
        for r in s.history:
            if any(p.state in ("failed", "submitted") for p in r.proposals):
                try:
                    whole.remember(s, r, L.status(s, r.round, collect=False, save=False), runs)
                except (L.LauncherError, OSError, ValueError):
                    continue
    raw = {shared: col for t in s.tables for col, shared in t.rename.items()}
    sets = {tuple(studies.same_cell(p.values.get(raw.get(n, n))) for n in loop_start.start_names(s)) for p in runs}
    twice = studies.add_round(s, studies.Round(round=k, date=outside.date(),
                                               folder=s.next.folder.replace("{{round}}", str(k)), proposals=runs,
                                               extra={"strategy": "again" if again else "missing", "runs": len(runs)}))
    studies.save(s)
    return {"round": k, "candidates": len(sets), "runs": len(runs) - twice, "exhausted": False}


def leaders(s: studies.Study, top: int) -> List[Dict[str, Any]]:
    """The best `top` sets that hold, as ranked now."""
    try:
        rows = sweeps_common.rank(s)["rows"]
    except sweeps_common.StudyError:
        return []
    return [r["values"] for r in rows if r["feasible"]][:top]


def more_samples_round(s: studies.Study, k: int, sets: Optional[List[Dict[str, Any]]] = None,
                       seeds: Optional[List[int]] = None) -> Dict[str, Any]:
    """MC (C5): more samples for the leading sets only (the given sets, else the adaptive block's `top`); one round,
    reason "samples". First each leader gets the seeds the other leaders ran and it did not (a set that became a
    leader late), then the next seeds (after every seed the study used) - the same for each, so the seeds they share
    keep growing (common random numbers). At most `up_to` samples per set (adaptive), `step` new seeds a round
    (default count). seeds: exactly these (each set the ones it lacks)."""
    from svcore import montecarlo, scenarios
    mc = montecarlo.settings(s)
    if mc is None:
        raise L.LauncherError("More samples need Monte Carlo: give the study its Monte Carlo block (the seeds, how many "
                              "per set) first.")
    if not mc.per_run:
        raise L.LauncherError("More samples run more seeds of a set - only with Monte Carlo per run. With the samples "
                              "drawn inside the program (mode inside), raise the count and run the sets again.")
    ad = mc.adaptive
    names = loop_start.start_names(s)
    if sets is None:
        sets = leaders(s, ad.top if ad else montecarlo.Adaptive().top)
    if not sets:
        return {"round": k, "candidates": 0, "runs": 0, "exhausted": True}
    _, rows, _ = _given_sets(s, names, sets)
    asked = loop_goal.seeds_asked(s)
    own = [asked.get(loop_goal._set_key(s, dict(zip(names, r))), set()) for r in rows]
    cap = ad.up_to if ad is not None else 1 << 30
    keep = [i for i in range(len(rows)) if len(own[i]) < cap]         # a set with up_to samples already gets no more
    rows, own = [rows[i] for i in keep], [own[i] for i in keep]
    if seeds is not None:
        new = [int(x) for x in seeds]
        union: set = set()
    else:
        union = set().union(*own) if own else set()
        used = max([max(mc.seeds)] + [max(x) for x in asked.values() if x])
        n = min(ad.step if ad else mc.count, cap - len(union))
        new = list(range(used + 1, used + 1 + max(0, n)))
    take = [(sorted(union - o) + [x for x in new if x not in o])[:max(0, cap - len(o))] for o in own]
    rows, take = [r for r, x in zip(rows, take) if x], [x for x in take if x]
    if not rows:
        return {"round": k, "candidates": 0, "runs": 0, "exhausted": True}
    st = scenarios.settings(s)
    return loop_start.round_from_sets(s, k, names, rows, "samples",
                           {"strategy": "samples", "seeds": new, "filled": sum(len(set(x) - set(new)) for x in take),
                            "sets": len(rows)}, st=st, seeds_of=take)


def _tables_empty(s: studies.Study) -> bool:
    if not s.history and s.path:
        s = L.claimed(s)[0]                 # E1: what is there may be another study's rounds - this one starts beside them
    return all(not s.table_files(t) for t in s.tables)


def propose(s: studies.Study, strategy: Optional[str] = None, manual: Optional[Dict[str, Any]] = None, save: bool = True,
            cap: Optional[int] = None) -> Dict[str, Any]:
    """`_propose`, and K7: a run that came back in a round not counted is not sent again in silence - what is written is without
    them (`held` {runs, sets, rounds}; nothing else: exhausted), unless `ran_before.again`. In a preview they are marked, for
    the table to show. Runs or combinations given by hand (manual) are sent as given."""
    p = _propose(s, strategy, manual, save, cap)
    if p["exhausted"] or (manual and not {around.KEY, "complete", "elsewhere"} & manual.keys()) or not studies.round_choice(s, "not_counted"):
        return p
    now = studies.load(s.path) if save and s.path else s
    r = now.history[-1]
    ran_before.mark(replace(now, history=now.history[:-1]), r.proposals)
    if not save:
        return p
    gone = ran_before.take_out(r)
    if gone:
        names, own = loop_start.start_names(now), {t.id: {c: o for o, c in t.rename.items()} for t in now.tables}
        every = {tuple(studies.same_cell(q.values.get(own.get(q.table, {}).get(n, n))) for n in names) for q in r.proposals}
        apart = ran_before.said(gone, names, own)
        if not r.proposals:
            now.history.pop()
        elif p.get("files"):
            next_sets.write_tables(now, r.round, r.folder, [{"run_id": q.run_id, "table": q.table, "reason": q.reason, "values": q.values} for q in r.proposals])
        p = {**p, "held": apart, "candidates": len(every), "runs": len(r.proposals), "exhausted": not r.proposals}
    studies.save(now)
    s.history, s.base = now.history, now.base
    return p


def _propose(s: studies.Study, strategy: Optional[str] = None, manual: Optional[Dict[str, Any]] = None, save: bool = True,
             cap: Optional[int] = None) -> Dict[str, Any]:
    """The next round (`_chosen_round`) and - rule V - the runs that complete combinations a scenario value added since was
    never sent for, unless the user unticked them (`next.complete`). manual {complete: true}: those alone (*Complete 3 more*)."""
    alone = bool(manual and manual.get("complete"))
    more = whole.completing(s) if alone or (not manual and s.history and whole.is_on(s)) else []
    sets = len({loop_goal._set_key(s, v) for _t, v in more})
    k = max((r.round for r in s.history), default=0) + 1
    p = {"round": k, "candidates": 0, "runs": 0, "exhausted": True} if alone else _chosen_round(s, strategy, manual, save, cap)
    if not more:
        return p
    if save and s.path and not p["exhausted"]:
        now = studies.load(s.path)                   # (near the best writes the file itself)
        s.history, s.base = now.history, now.base
    runs = [studies.Proposal(run_id=next_sets.run_id(s.name, k, tid, v), table=tid, values=v, reason="missing", state="pending") for tid, v in more]
    if p["exhausted"]:
        twice = studies.add_round(s, studies.Round(round=k, date=outside.date(),
                                                   folder=s.next.folder.replace("{{round}}", str(k)), proposals=runs, extra={"strategy": "complete"}))
    else:
        s.history[-1].proposals += runs
        twice = studies.once(s.history[-1])
        studies.assign_run_indices(s)
    r = s.history[-1]
    r.extra["completed"] = len(runs) - twice
    if save:
        studies.save(s)
        if p.get("files"):
            next_sets.write_tables(s, k, r.folder, [{"run_id": q.run_id, "table": q.table, "reason": q.reason, "values": q.values} for q in r.proposals])
    return {**p, "candidates": p["candidates"] + sets, "runs": p["runs"] + len(runs) - twice, "exhausted": False}


def _chosen_round(s: studies.Study, strategy: Optional[str] = None, manual: Optional[Dict[str, Any]] = None, save: bool = True,
                  cap: Optional[int] = None) -> Dict[str, Any]:
    """The next round: the start (round 1: the start grid or its pick), else as the study says it is chosen (EV5) -
    the next part of the envelope (pool), near the best (the next-sets engine), genetic (EV6), my optimizer (external), a new
    envelope by hand (manual: {envelope: {param: text}, pick}, exactly the given sets: {sets: [{param: value}]}, or
    exactly the given runs: {runs: [{table, values}]} - scenarios and seeds included).
    strategy / manual: this round only. save False (RN-2): the round is only in `s` - nothing is written (`upcoming`)."""
    if manual and isinstance(manual.get("runs"), list):
        k = max((r.round for r in s.history), default=0) + 1
        return _add_round(s, k, round_edit.exact_rows(s, manual["runs"], _template_runs(s)), {"strategy": "manual", "given": len(manual["runs"])})
    if not s.history and _tables_empty(s) and not manual:
        if s.start_plan() is None:
            raise L.LauncherError("The tables have no runs yet: give the study a start (Set up - the start grid and the "
                                  "scenarios; in the file: start.grid and start.scenarios) or a first table of runs to begin from.")
        if branches.tree(s) is not None:          # SX3: round 1 of each branch, as one round
            return _propose_branches(s, "pool", None, 1, save, cap)
        return loop_start.start_round(s, save, cap)
    if manual and manual.get("missing"):           # SC: run the missing scenarios (every set, or the ones given)
        k = max((r.round for r in s.history), default=0) + 1
        only = manual.get("missing") if isinstance(manual.get("missing"), list) else None
        return missing_round(s, k, only)
    if manual and manual.get("failed"):            # ... or those that failed, again
        k = max((r.round for r in s.history), default=0) + 1
        of = manual["failed"]
        return missing_round(s, k, of if isinstance(of, list) else None, again=True, rounds=of.get("rounds") if isinstance(of, dict) else None, table=of.get("table") if isinstance(of, dict) else None)
    if manual and manual.get("samples"):           # MC: more samples for the leaders (or the sets given)
        k = max((r.round for r in s.history), default=0) + 1
        given = manual.get("samples") if isinstance(manual.get("samples"), list) else None
        seeds = manual.get("seeds") if isinstance(manual.get("seeds"), list) else None
        return more_samples_round(s, k, given, seeds)
    if s.history and not manual and _all_left_out(s) and s.start_plan() is not None and branches.tree(s) is None:
        names, grid, extra = loop_start.start_sets(s)           # B7: every round was left out - nothing to go on from: the start again
        return loop_start.round_from_sets(s, max(r.round for r in s.history) + 1, names, grid, "start", extra, save=save, cap=cap)
    if manual and isinstance(manual.get(around.KEY), dict) or not manual and not strategy and s.history and around.asked(s):
        return _around_round(s, (manual or {}).get(around.KEY) or around.block(s), save, cap)        # W4: around one combination, and nothing else
    if not manual and not strategy and loop_goal.next_settings(s)["strategy"] != "left" and (typed := _typed(s)) is not None:      # D1: what was typed since the last round wins
        k = max((r.round for r in s.history), default=0) + 1
        return loop_start.round_from_sets(s, k, loop_start.start_names(s), typed, "pool", {"strategy": "typed"}, save=save, cap=cap)
    if manual and steady.KEY in manual:              # SWP-2: is it steady? - around one combination, and nothing else
        return _steady_round(s, manual[steady.KEY], save, cap)
    if manual and manual.get("elsewhere"):           # SWP-2: is another place better?
        if branches.tree(s) is not None:
            raise L.LauncherError("Checking elsewhere does not go with design choices yet: each branch is searched by itself.")
        return _near_round(s, max((r.round for r in s.history), default=0) + 1, save, elsewhere=True)
    how = "manual" if manual else (strategy or loop_goal.next_settings(s)["strategy"])
    if how == "manual" and not manual:
        # SX2: the envelope edited in Next runs (next.manual); a parameter it does not name runs as in the space
        kept = loop_goal.next_settings(s)["manual"]
        env = {n: str(t) for n, t in (kept.get("envelope") or {}).items() if str(t).strip()} if isinstance(kept.get("envelope"), dict) else {}
        manual = {"envelope": env, "pick": kept.get("pick") if isinstance(kept.get("pick"), dict) else {"how": "all"}}
    if how not in loop_goal.STRATEGIES:
        raise L.LauncherError(f"Choose the next round by '{how}'? One of: {', '.join(loop_goal.STRATEGIES)}.")
    k = max((r.round for r in s.history), default=0) + 1
    if branches.tree(s) is not None:
        return _propose_branches(s, how, manual, k, save, cap)
    if how == "near":
        return _near_round(s, k, save)
    names, sets, extra = _engine(s, how, manual, k)
    if not len(sets):
        return {"round": k, "candidates": 0, "runs": 0, "exhausted": True}
    return loop_start.round_from_sets(s, k, names, sets, REASONS[how], extra, save=save, cap=cap)


def _near_round(s: studies.Study, k: int, save: bool, elsewhere: bool = False) -> Dict[str, Any]:
    """The next-sets engine's round (near the best; elsewhere: the one that checks the other places, `check` in its record)."""
    r = next_sets.next_runs(s, write=save, held=not elsewhere, elsewhere=elsewhere)
    extra = {"strategy": "near", **({"check": True} if elsewhere else {"around": r["around"]}), **_whys(r)}
    if not save and r["runs"]:
        studies.add_round(s, studies.Round(round=k, folder=r["folder"], extra=extra, proposals=[studies.Proposal(
            run_id=x["run_id"], table=x["table"], values=x["values"], reason=x["reason"], state="pending") for x in r["runs"]]))
    if r["written"]:
        s2 = studies.load(s.path)
        s2.history[-1].extra.update(extra)
        studies.save(s2)
    return {"round": r["round"], "candidates": r["counts"]["candidates"], "runs": r["counts"]["runs"], "exhausted": r["exhausted"], "files": r["files"]}


def _steady_round(s: studies.Study, of: Any, save: bool, cap: Optional[int]) -> Dict[str, Any]:
    """SWP-2: the round of svcore/steady.py around the best (or a combination given)."""
    k, names = max((r.round for r in s.history), default=0) + 1, loop_start.start_names(s)
    if branches.tree(s) is not None:
        raise L.LauncherError("This check does not go with design choices yet.")
    try:
        got = steady.look(s, next_sets.known_of(s, names), of if isinstance(of, dict) else None)
    except sweeps_common.StudyError:
        got = {"error": "no_best"}
    if got["error"]:
        raise L.LauncherError("No combination meets every limit yet: there is nothing to check." if got["error"] == "no_best" else
                              "No parameter can move a little: each is a word, or a list of the values it can be. Give one a tolerance.")
    if not got["sets"]:                              # all of them ran in earlier rounds: the answer is there
        s.history[-1].extra[steady.KEY] = steady.record(got, names)
        if save:
            studies.save(s)
        return {"round": k, "candidates": 0, "runs": 0, "exhausted": True}
    return loop_start.round_from_sets(s, k, names, [[x[n] for n in names] for x in got["sets"]], steady.KEY,
                           {"strategy": steady.KEY, steady.KEY: steady.record(got, names)}, save=save, cap=cap)


MORE_ROUNDS = 5                  # so many rounds more at most before *converged*
EXPECTED = 0.002                 # a better goal is expected still: by so much of what the goal changes over the space


def check_due(s: studies.Study, pts: Sequence[Dict[str, Any]]) -> bool:
    """SWP-2: the best stayed for two rounds - is one more round worth it before *converged* is said? Yes while the estimates expect a
    better goal somewhere, MORE_ROUNDS times at most; those rounds look elsewhere too. Measured (tools/steer_bench.py, five hard cases): the best missed in 16
    of 60 without it, 5 with it; a case that is easy stays as short. Not where the app does not choose the runs, where the user said
    himself what is little (`converge_pct`), or does not want it (`next.stop.check: false`)."""
    rules = loop_goal.next_settings(s)["stop"] or {}
    if rules.get("check") is False or rules.get("converge_pct") or loop_goal.next_settings(s)["strategy"] not in ("near", "genetic") or branches.tree(s) is not None:
        return False
    pts = judged_points(list(pts), s)
    same = 0
    along = pts[-1].get("front") if pts else None
    for p in reversed(pts):
        if p["round"] <= along["grew"] if along else p.get("values") != pts[-1].get("values"):
            break
        same += bool(p.get("check"))
    if same >= MORE_ROUNDS:
        return False
    try:
        kn = next_sets.known_of(s, loop_start.start_names(s))
    except sweeps_common.StudyError:
        return False
    g = kn.runs.goal[np.isfinite(kn.runs.goal)]
    if len(g) > 1 and s.tables and s.tables[0].objective.expr and np.ptp(g) == 0:
        return True                                       # the goal the same in every run: nothing was learnt of it yet, not "the best"
    return steer.Steer(kn.space, kn.space.words, kn.runs).promise() >= (front.GROWS if kn.runs.goals is not None else EXPECTED)      # (between two of a front there is always a little to gain)


def checked(s: studies.Study, pts: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The rounds that looked elsewhere since the best was found, none of them better: {rounds, sets, runs}; None: there was none."""
    if not pts or pts[-1].get("values") is None:
        return None
    along = pts[-1].get("front")
    since = next((i + 1 for i in range(len(pts) - 1, -1, -1) if (pts[i]["round"] < along["grew"] if along else pts[i].get("values") != pts[-1]["values"])), 0)
    ks = {p["round"] for p in pts[since + 1:] if p.get("check")}
    mine = [r for r in s.history if r.round in ks]
    names = loop_start.start_names(s)
    return {"rounds": sorted(ks), "sets": sum(len({tuple(studies.same_cell(p.values.get(n)) for n in names) for p in r.proposals}) for r in mine),
            "runs": sum(len(r.proposals) for r in mine)} if mine else None


WHY_KEPT = 200                  # a round's combinations whose reason is kept in the study file (the first ones)


def _whys(r: Dict[str, Any]) -> Dict[str, Any]:
    """Why each combination of the round was chosen, beside its values - for the table of the runs."""
    got = [{"values": c["values"], **c["why"]} for c in (r.get("candidates") or [])[:WHY_KEPT] if c.get("why")]
    return {"why": got} if got else {}


def _around_round(s: studies.Study, b: Dict[str, Any], save: bool, cap: Optional[int]) -> Dict[str, Any]:
    """W4, *Look closer*: the round of svcore/around.py - nothing left there: exhausted, never a round around something else."""
    k = max((r.round for r in s.history), default=0) + 1
    got = around.look(s, b.get("of"), b.get("not"))
    if got["error"]:
        return {"round": k, "candidates": 0, "runs": 0, "exhausted": True, "around": got}
    names = loop_start.start_names(s)
    r = loop_start.round_from_sets(s, k, names, around.sets_of(got, names), REASONS["near"], {"strategy": "near", "around": {w: got[w] for w in ("mode", "values", "best")}},
                        save=save, cap=cap)
    return {**r, "around": got}


def _typed(s: studies.Study) -> Any:
    """The sets of *the values I typed* (svcore/typed_values.py), or None: the round is chosen as always."""
    from svcore import run_pool
    try:
        return typed_values.sets(s, loop_start.start_names(s))
    except run_pool.PoolError:
        return None


COUNTED = ("limits", "refine", "boundary", "explore", "gap")          # near the best says how many of each
REASONS = {"pool": "pool", "left": "pool", "manual": "manual", "external": "external", "genetic": "genetic", "near": "refine"}


def _engine(s: studies.Study, how: str, manual: Optional[Dict[str, Any]], k: int) -> Any:
    """The sets one engine proposes for the study (or one branch's view of it): (names, sets, the record's extra)."""
    from svcore import run_pool
    names = loop_start.start_names(s)
    try:
        if how == "near":
            r = next_sets.next_runs(s, write=False, round_no=k, held=True)
            seen, rows = set(), []
            for one in r.get("candidates") or []:             # (by the study's names: a run says a renamed input by the program's - and it was sent without it)
                row = [one["values"].get(n) for n in names]
                key = tuple(studies.same_cell(x) for x in row)
                if key not in seen:
                    seen.add(key)
                    rows.append(row)
            return names, rows, {"strategy": "near", **_whys(r)}
        if how == "external":
            sets, extra = external_sets(s, k, names)
        elif how == "left":                              # T3: every typed combination not sent yet
            sets, extra = typed_left.sets(s, names)
        elif how == "genetic":
            from svcore import genetic
            sets, extra = genetic.next_sets(s, k, names)
        elif how == "manual" and manual is not None and isinstance(manual.get("sets"), list):
            return _given_sets(s, names, manual["sets"])
        else:
            texts = (manual or {}).get("envelope") if how == "manual" else None
            pool = run_pool.of_study(s, texts=texts if isinstance(texts, dict) else None)
            pick = (manual or {}).get("pick") if how == "manual" else loop_goal.next_settings(s)["pick"]
            if not isinstance(pick, dict) or not pick.get("how"):
                pick = {"how": "spread" if pool.continuous else "first", "n": max(1, int(s.next.batch))}
            sets = pool.pick(pick["how"], pick.get("n"), pick.get("where", ""))["sets"][names]
            extra = {"strategy": how, "pick": dict(pick)}
            if how == "manual":
                extra["envelope"] = {n: str(t) for n, t in (texts or {}).items()}
    except run_pool.PoolError as e:
        raise L.LauncherError(str(e)) from None
    return names, sets, extra


def _given_sets(s: studies.Study, names: List[str], given: List[Any]) -> Any:
    """The owner (2026-12-14: "how do I run THIS suggestion, not the algorithm"): the next round is exactly these sets
    ({parameter: value} each - Next runs' suggestions, or sets picked by hand), each in every scenario as always."""
    rows, seen = [], set()
    raw = {shared: col for t in s.tables for col, shared in t.rename.items()}     # a table's own name for a parameter
    for i, g in enumerate(given):
        if not isinstance(g, dict):
            raise L.LauncherError(f"Set {i + 1} of the round is not a list of parameter values: {g!r}.")
        g = {n: g.get(n) if g.get(n) is not None else g.get(raw.get(n, n)) for n in names}
        miss = [n for n in names if g.get(n) is None]
        if miss:
            raise L.LauncherError(f"Set {i + 1} of the round gives no value for {', '.join(miss)} - every set needs one "
                                  f"for each parameter the study varies ({', '.join(names)}).")
        row = [g[n] for n in names]
        key = tuple(studies.same_cell(x) for x in row)
        if key not in seen:                          # the same set twice runs once
            seen.add(key)
            rows.append(row)
    if not rows:
        raise L.LauncherError("No set was given for the round: choose the sets to run first.")
    return names, rows, {"strategy": "manual", "sets": len(rows)}


def _propose_branches(s: studies.Study, how: str, manual: Optional[Dict[str, Any]], k: int, save: bool = True,
                      cap: Optional[int] = None) -> Dict[str, Any]:
    """SX3: every live branch proposes by the same engine on its own view (svcore/branches.py); the round is the union.
    A branch with no runs yet starts as a new study does (the start grid / its pick)."""
    from svcore.sweep.options import path_label
    paths = branches.live(s)
    if not paths:
        raise L.LauncherError("Every branch of the design choices is stopped: start one again in Run > Advanced (Branches of the design choices).")
    per, counts, notes = [], {}, {}
    given = manual["sets"] if how == "manual" and manual and isinstance(manual.get("sets"), list) else None
    if given is not None:                            # exactly these, each to its own choice - also one that was stopped: a person asked for it
        paths = [p for p in branches.all_branches(s) if any(branches.matches(branches.named(s, g), p) for g in given)]
        lost = [g for g in given if not any(branches.matches(branches.named(s, g), p) for p in paths)]
        if lost:
            cols = ", ".join(sorted(branches.tree_columns(branches.tree(s))[0]))
            raise L.LauncherError(f"{len(lost)} of the {len(given)} combinations given do not say which design choice they are of ({cols}), so nothing was sent. "
                                  f"The first: {', '.join(f'{c} {v}' for c, v in lost[0].items() if v is not None) or 'an empty one'}.")
    for path in paths:
        b = branches.view(s, path)
        lab = path_label(path)
        try:
            if given is not None:
                names, sets, _ = _given_sets(b, loop_start.start_names(b), [g for g in given if branches.matches(branches.named(s, g), path)])
            elif not any(r.proposals for r in b.history) and _branch_empty(b):
                names, sets, _ = loop_start.start_sets(b)
            else:
                m = manual
                if how == "manual" and manual and isinstance(manual.get("envelope"), dict):
                    keep = branches.keeps(s, path)
                    m = {**manual, "envelope": {n: t for n, t in manual["envelope"].items() if keep(n)}}
                names, sets, _ = _engine(b, how, m, k)
        except (L.LauncherError, sweeps_common.StudyError) as e:
            if given is not None:                    # all of what was ticked, or nothing
                raise
            notes[lab] = str(e)
            continue
        rows = [list(x) for x in (sets.to_numpy() if hasattr(sets, "to_numpy") else sets)]
        counts[lab] = len(rows)
        if rows:
            per.append((path, names, rows))
    if not per:
        if notes and len(notes) == len(paths):
            raise L.LauncherError("No branch could propose a round: " + "; ".join(f"{k_}: {v}" for k_, v in notes.items()))
        return {"round": k, "candidates": 0, "runs": 0, "exhausted": True}
    names, rows = branches.union(per, loop_start.start_names(s))
    extra: Dict[str, Any] = {"strategy": how, "branches": counts}
    if notes:
        extra["branch_notes"] = notes
    return loop_start.round_from_sets(s, k, names, rows, REASONS.get(how, how), extra, save=save, cap=cap)


def _branch_empty(b: studies.Study) -> bool:
    """No row of the branch in any table yet."""
    try:
        sweeps_common.load_tables(b)
    except sweeps_common.StudyError:
        return True
    return False


def _state(s: studies.Study, k: int, names: List[str], want: int) -> Dict[str, Any]:
    """What an outside optimizer is told (ask / tell): the envelope, every run so far (inputs, holds, score, each
    table's state), the conditions, the goal, how many sets are wanted and what was tried."""
    from svcore import run_pool
    pool = run_pool.of_study(s)
    try:
        ranked = sweeps_common.rank(s, detail=True)
    except sweeps_common.StudyError:
        ranked = {"rows": [], "limits": []}
    rows = ranked["rows"]

    def number(x: Any) -> Optional[float]:
        return float(x) if x is not None and np.isfinite(x) else None
    sign = [1.0 if t.objective.sense == "min" else -1.0 for t in s.tables]
    return {
        # SWP-1: every limit with its scale (one unit of `far`), and per run how far it is from each - `by` in the limit's
        # own units (+ broken, - met), `far` over the scale, in its worst scenario; `distance`: all together (0: holds).
        # null: not known (the run failed, or gave no such result) - not far
        "limits": ranked["limits"],
        "study": s.name, "round": k, "want": want, "names": names,
        "envelope": {n: (s.search.params[n].extra.get("text") if n in s.search.params else "") or "" for n in names},
        "params": [{"name": a.name, **({"values": [x if isinstance(x, str) else float(x) for x in a.values]} if a.values is not None
                                       else {"min": a.lo, "max": a.hi, "log": a.log})} for a in pool.axes],
        "conditions": list(pool.constraints),
        "goal": [{"table": t.id, "objective": {"expr": t.objective.expr, "sense": t.objective.sense}, "constraints": list(t.constraints)}
                 for t in s.tables],
        "runs": [{"values": r["values"], "holds": bool(r["feasible"]), "score": r["score"],
                  "tables": {x["table"]: x["status"] for x in r.get("tables", [])}, "failed": r["away"]["failed"],
                  "distance": number(r["away"]["total"]),
                  "limits": [{"by": number(b), "far": number(f), **({"in": w} if w else {})}
                             for b, f, w in zip(r["away"]["margins"], r["away"]["far"], r["away"]["where"])],
                  "goals": [number(g * k_) for g, k_ in zip(r["away"]["scores"], sign)]} for r in rows],
        "tried": [list(x) for x in sorted(pool.taken, key=str)],
    }


def snap(pool: Any, df: Any) -> Any:
    """Each value to the envelope: a list's nearest value, a continuous range's clip."""
    import pandas as pd
    out = df.copy()
    for a in pool.axes:
        col = pd.to_numeric(out[a.name], errors="coerce") if a.values is None or a.values.dtype != object else out[a.name]
        if a.values is None:
            out[a.name] = np.clip(col.astype(float), a.lo, a.hi)
        elif a.values.dtype != object:
            v = np.asarray(a.values, float)
            x = col.astype(float).to_numpy()
            out[a.name] = v[np.abs(v[None, :] - x[:, None]).argmin(axis=1)]
    return out


class NotAsked(Exception):
    """RN-2: the next round is my optimizer's, and looking at it does not run a program - it is asked by a press."""


# how an outside optimizer is asked: "run" (a round is sent: its kept answer, else run it), "kept" (a look: only the kept
# answer), "ask" (*Ask my optimizer*: run it and keep the answer - what is shown is what is sent)
_ASK: ContextVar[str] = ContextVar("ask_optimizer", default="run")


def external_sets(s: studies.Study, k: int, names: List[str]) -> Any:
    """My optimizer (EV5, ask / tell): the app writes {{state}} (JSON) and runs the command (no shell, in the round's
    folder); it writes {{out}} - CSV, or JSON (a list of sets or {"sets": [...]}); the sets are snapped to the
    envelope (unless `snap: false`), the ones tried already and those the conditions refuse are dropped."""
    import pandas as pd
    from svcore import placeholders as ph
    from svcore import run_pool
    ex = loop_goal.next_settings(s)["external"]
    cmd = ex.get("command")
    cmd = [str(a) for a in cmd] if isinstance(cmd, list) else L.ph_split(cmd) if isinstance(cmd, str) else []
    # SX8: no command yet - the example optimizer, run by the app itself (also for the app's old default, which ran a
    # `python` the machine may not have, in the round's folder where no my_optimizer.py is)
    if not cmd or cmd == ["python", "my_optimizer.py", "{{state}}", "{{out}}"]:
        from svcore.study_cases import default_optimizer
        cmd = default_optimizer(s.folder)
    want = max(1, int(s.next.batch))
    rdir = os.path.join(s.folder, s.next.folder.replace("{{round}}", str(k)))
    tag = getattr(s, "_branch_tag", "")              # SX3: each branch its own files
    tag = f"_{tag}" if tag else ""
    state, out = os.path.join(rdir, f"optimizer_state{tag}.json"), os.path.join(rdir, f"optimizer_out{tag}.csv")
    told = json.dumps(_state(s, k, names, want), indent=1, default=str)
    kept, key = os.path.join(rdir, f"optimizer_proposal{tag}.json"), round_edit.key_of({"state": told, "command": cmd, "snap": ex.get("snap", True)})
    record = {"strategy": "external", "asked": want, "snap": ex.get("snap", True) is not False}
    if _ASK.get() != "ask":
        try:
            had = json.loads(read_text(kept))
        except (OSError, ValueError):
            had = {}
        if had.get("key") == key:                    # asked already for this very state: that answer
            return pd.DataFrame(had["sets"], columns=names), record
        if _ASK.get() == "kept":
            raise NotAsked()
    os.makedirs(rdir, exist_ok=True)
    atomic_write(state, told)
    if os.path.exists(out):
        os.remove(out)
    args = ph.render_args(cmd, {"state": state, "out": out, "round_dir": rdir, "study_dir": s.folder, "round": k, "n": want},
                          {"study_cli": L.study_cli()}, "next.external.command")
    log = os.path.join(rdir, f"optimizer{tag}.log")
    code = L._run_command(args, rdir, log)
    if code != 0 or not os.path.isfile(out):
        raise L.LauncherError(f"Your optimizer " + (f"exited with {code}" if code else f"wrote no {out}")
                              + f" - its output is in {log}:\n{L._tail(log)}")
    try:
        with open(out, encoding="utf-8-sig") as f:
            text = f.read()
        if text.lstrip().startswith(("[", "{")):
            d = json.loads(text)
            df = pd.DataFrame(d["sets"] if isinstance(d, dict) else d)
        else:
            import io
            df = pd.read_csv(io.StringIO(text))
    except (ValueError, KeyError) as e:
        raise L.LauncherError(f"Your optimizer's {out} could not be read ({e}): write a CSV with a column per parameter "
                              f"({', '.join(names)}), or JSON - a list of sets.") from None
    lack = [n for n in names if n not in df.columns]
    if lack:
        raise L.LauncherError(f"Your optimizer's sets have no {', '.join(lack)}: a column (or key) per parameter, "
                              f"{', '.join(names)}.")
    pool = run_pool.of_study(s)
    df = df[names]
    if ex.get("snap", True) is not False:
        df = snap(pool, df)
    df = df.drop_duplicates()
    df = df[pool.holds(df) & pool._fresh(df)].reset_index(drop=True)
    if _ASK.get() == "ask":
        atomic_write(kept, json.dumps({"key": key, "sets": [[round_edit.plain(v) for v in x] for x in df.itertuples(index=False)]}))
    return df, record


def same_goal(pts: List[Dict[str, Any]], s: Optional[studies.Study] = None) -> List[Dict[str, Any]]:
    """The last points judged by the last point's goal: a change of the goal starts the comparison again (points written
    before goals were kept have none - they count as the same goal; `goal_same`). s: the study, for a column renamed
    since."""
    if not pts:
        return pts
    g = loop_goal._goal_at(pts[-1])
    i = len(pts)
    while i > 0 and loop_goal.goal_same(loop_goal._goal_at(pts[i - 1]), g, s):
        i -= 1
    return pts[i:]


def judged_points(pts: List[Dict[str, Any]], s: Optional[studies.Study] = None) -> List[Dict[str, Any]]:
    """The points convergence reads: the last goal's (same_goal), without the rounds not counted (K8) and MC's of more samples only - and none
    while the leaders are still being told apart by more samples (mc_open)."""
    if pts and pts[-1].get("mc_open"):
        return []
    pts = same_goal(pts, s)
    # other limits, ranges or conditions than the last point's: what stayed the best among those says nothing of these
    now = pts[-1].get("asked") if pts else None
    since = max((i + 1 for i, p in enumerate(pts) if now and p.get("asked") and p["asked"] != now), default=0)
    # (where the best lies outside what is typed now, the search goes on from the best inside)
    pts = [{**p, **(p["within"] or {"values": None, "best": None})} if "within" in p else p for p in pts]
    return [p for p in pts[since:] if not p.get("samples") and not p.get("steady") and p.get("counted") is not False]
