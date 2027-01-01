"""The round about to be sent as a table: shown, edited, written to a file, tried with one run - and runs sent again with their results beside them."""
from __future__ import annotations

import copy
import json
from dataclasses import replace
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pandas as pd

from svcore import launcher as L
from svcore.launch import pace
from svcore import study as studies
from svcore import around, branches, next_sets, round_edit, sweeps_common, typed_left, typed_values, whole
from svcore.rounds import loop_state, loop_start, loop_goal, loop_propose, loop_watch, loop_run, loop_until


def round_table(s: studies.Study, view: str = "next", offset: int = 0, limit: int = 100, only: str = "", ask: bool = False,
                runs: Optional[Sequence[int]] = None) -> Dict[str, Any]:
    """RN-2, the table of Next runs: a page of the round about to be sent (view next: its runs with the user's changes,
    what is wrong with them) or of the last one sent (view sent: each run's state, as launcher.status reads it, and
    the round's report). Nothing is written (ask: my optimizer is run, in the round's folder). only: failed; runs: only these, by their numbers (sent)."""
    offset, limit = max(0, offset), max(1, min(500, limit))
    if view == "sent":
        return _sent_table(s, offset, limit, only, runs)
    out: Dict[str, Any] = {"view": "next", "kind": "none", "round": (s.history[-1].round if s.history else 0) + 1, "total": 0, "shown": 0, "offset": 0,
                           "rows": [], "columns": [], "tables": [], "error": "", "proposal": "", "editable": False, "stale": 0, "problems": [],
                           "last": 0, "problem_count": 0, "counts": {"runs": 0, "sets": 0, "changed": 0, "added": 0, "off": 0}, "cap": round_edit.EDIT_CAP,
                           "typed": None, "new_values": {}, "set_runs": [], "complete": None, "start": not s.history or loop_propose._all_left_out(s), "way": "", "around": None, "left": None, "held": None, "unsent": None, "tried": L.waiting(s)}
    if loop_goal.busy(s) or L.running(s):
        return {**out, "kind": "running", "round": (L.running_round(s) or s.history[-1]).round if s.history else 1}
    b = round_edit.block(s)
    try:
        up = loop_run.upcoming(s, ask)
    except loop_propose.NotAsked:
        return {**out, "kind": "ask"}
    except (L.LauncherError, sweeps_common.StudyError, ValueError) as e:
        off = L.round_choice(s, "left_out") | studies.round_choice(s, "not_counted")
        return {**out, "error": str(e), **({"code": "none_counted"} if s.history and all(r.round in off for r in s.history) else {})}
    rs = loop_run.edited(s, up)
    stale = _changes_of(b) if b and not round_edit.fits(s, up.round, up.proposal) else 0
    if up.kind == "exhausted":
        return {**out, "kind": "exhausted", "round": up.round, "stale": stale, "complete": whole.offered(s), "around": around.look(s) if s.history and around.asked(s) else None,
                "left": typed_left.left(s) if s.history else None, "way": loop_goal.next_settings(s)["strategy"], "unsent": _unsent(s), "short": whole.short_said(s), "rest": _rest(s)}
    rs = rs if rs is not None else round_edit.rows(up.study, up.runs, None)
    n = round_edit.counts(rs)
    apart = _held(up, rs)
    # (the combinations of the runs that will be sent: 7 ticked of 8 are 7)
    names, whole_ = loop_start.start_names(up.study), len(rs) >= up.total
    sets_on = len({tuple(studies.same_cell(r.values.get(c)) for c in names) for r in rs if not r.off}) if whole_ else up.sets - (apart["sets"] if apart else 0)
    bad = [r for r in rs if r.problem]
    tables = sorted({r.table for r in rs})
    return {**out, "kind": up.kind, "round": up.round, "proposal": up.proposal, "stale": stale, "offset": offset, "total": up.total + len(rs) - len(up.runs),
            "shown": len(rs), "last": max((r.n for r in rs if not r.added), default=0), "rows": _with_new(s, up, rs[offset:offset + limit]), "columns": round_edit.columns(up.study, up.runs),
            "tables": tables if len(tables) > 1 else [], "editable": up.kind != "resend" and up.total <= round_edit.EDIT_CAP,
            "problems": [{"n": r.n, "at": i, **(r.problem or {})} for i, r in enumerate(rs) if r.problem][:5], "problem_count": len(bad),
            "counts": {"runs": up.total + n["added"] - n["off"] - (apart["runs"] if apart else 0), "sets": sets_on, **n}, "held": apart, **_said_of(s, up),
            "estimate": pace.estimate(s, up.total + n["added"] - n["off"] - (apart["runs"] if apart else 0)),         # U4: before the press
            "set_runs": _set_runs(up, rs, {id(r) for r in rs[offset:offset + limit]}),
            "complete": whole.offered(s, up) if up.kind == "new" else None,          # V3
            "around": around.look(s) if up.kind == "new" and s.history and around.asked(s) else up.extra.get("around"),          # W4: around which
            "left": typed_left.left(s) if up.kind == "new" and s.history else None,          # T3: beside the way it is in the list
            "way": "start" if out["start"] else str(up.extra.get("strategy") or "near")}


def _unsent(s: studies.Study) -> Optional[Dict[str, int]]:
    """The last round when only its files were written: "every combination was run" is not so."""
    from svcore import counted
    r = s.history[-1] if counted.written(s) else None
    return None if r is None else {"round": r.round, "runs": len(r.proposals)}


def _rest(s: studies.Study) -> Optional[Dict[str, Any]]:
    """The way chosen has nothing new - and of the values typed some never ran: {n: how many (as Columns counts them), how: "typed" - the next of the values
    typed are they; "missing" - they were sent and cut off, rounds}. None: every one ran."""
    from svcore import run_pool
    try:
        pool = run_pool.summary(s)
    except (run_pool.PoolError, ValueError):
        return None
    n = pool.get("not_run_runs")
    if not n:
        return None
    if loop_goal.next_settings(s)["strategy"] != "pool" and pool.get("remaining_runs"):
        return {"n": n, "how": "typed"}
    rounds = [r.round for r in s.history if r.round not in studies.round_choice(s, "left_out") | studies.round_choice(s, "not_counted")]
    try:
        lost = whole.lost_runs(s, rounds)
    except (sweeps_common.StudyError, ValueError):
        lost = []
    return {"n": n, "how": "missing", "rounds": rounds, "runs": len(lost)} if lost else {"n": n, "how": None}


def _held(up: loop_run.Upcoming, rs: List[round_edit.Row]) -> Optional[Dict[str, Any]]:
    """K7: the round's runs that came back in a round not counted and are not ticked: {runs, sets, rounds}. sets: combinations of
    which nothing is sent."""
    gone = {r.n for r in rs if r.off and r.ran is not None}
    if not gone:
        return None
    names = loop_start.start_names(up.study)
    of: Dict[Any, List[bool]] = {}
    for r in rs:
        if not r.added:
            of.setdefault(tuple(studies.same_cell({**r.values, **r.was}.get(n)) for n in names), []).append(r.n in gone)
    return {"runs": len(gone), "sets": sum(1 for x in of.values() if all(x)), "rounds": sorted({int(r.ran) for r in rs if r.n in gone and r.ran is not None})}


def _said_of(s: studies.Study, up: loop_run.Upcoming) -> Dict[str, Any]:
    """D1 / D2, for the round's bar: whether it is *the values I typed* and what was changed, the values no round ran."""
    c = typed_values.offered(s if up.kind == "new" else replace(s, history=s.history[:-1])) if up.kind != "resend" else []
    return {"typed": {"on": up.extra.get("strategy") == "typed", "changed": [x.as_json() for x in c]} if c else None,
            "new_values": typed_values.new_values(up.study, up.runs, loop_start.start_names(s)) if up.kind == "new" else {}}


def _with_new(s: studies.Study, up: loop_run.Upcoming, page: List[round_edit.Row]) -> List[Dict[str, Any]]:
    """The page's rows, each with why it was chosen and what is new in it (`fresh`, from the second round on)."""
    got = _with_why(s, up.study.history[-1], round_edit.as_json(page))
    # (a round that was only written did not run: its values are not among those that did)
    before = [replace(r, proposals=ran) for r in up.study.history[:-1] if r.round not in L.round_choice(s, "left_out") and (ran := [q for q in r.proposals if q.state != "pending"])]
    if not before or up.kind != "new":
        return got
    return [{**d, "fresh": f} for d, f in zip(got, typed_values.what_is_new(s, before, [r.values for r in page], loop_start.start_names(s)))]


def _with_why(s: studies.Study, r: studies.Round, rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """SWP-1: each row with why its combination was chosen (`why`, kept on the round's record - `next_sets._said`), for the
    Why cell. A run added by hand, or with a value changed, is not the combination that was chosen."""
    kept = r.extra.get("why")
    if not kept:
        return rows
    names = loop_start.start_names(s)
    key = lambda v: tuple(studies.same_cell(v.get(n)) for n in names)          # noqa: E731
    by = {key(w["values"]): {k: v for k, v in w.items() if k != "values"} for w in kept}
    return [d if d.get("added") or (got := by.get(key(d["values"]))) is None else {**d, "why": got} for d in rows]


def _set_runs(up: loop_run.Upcoming, rs: List[round_edit.Row], page: set) -> List[List[int]]:
    """D3: the runs of each set that has a row on the page - its scenarios (tables, seeds) go together. By the values
    proposed, so a run changed by hand stays with its set; a run added by hand is alone."""
    names = loop_start.start_names(up.study)
    by: Dict[Any, List[int]] = {}
    shown: Dict[Any, None] = {}
    for r in rs:
        v = {**r.values, **r.was}
        key = ("added", r.n) if r.added else tuple(studies.same_cell(v.get(n)) for n in names)
        by.setdefault(key, []).append(r.n)
        if id(r) in page:
            shown[key] = None
    return [by[key] for key in shown]


def _changes_of(b: Dict[str, Any]) -> int:
    return len(b.get("set") or {}) + len(b.get("off") or []) + len(b.get("add") or [])


def _sent_table(s: studies.Study, offset: int, limit: int, only: str, runs: Optional[Sequence[int]] = None) -> Dict[str, Any]:
    going = loop_goal.busy(s) or L.running(s)                    # first: a round that ends while this is worked out is asked about once more, not left as it was a moment before
    r = L.running_round(s) or s.history[-1]            # (an earlier round's runs sent again: they are what runs)
    st = L.status(s, r.round, collect=False, save=False)
    c = replace(s, history=list(s.history))
    studies.assign_run_indices(c)
    rs = round_edit.rows(c, r.proposals, None)
    pairs = [(x, y) for x, y in zip(rs, st["runs"]) if (only != "failed" or y["state"] in ("failed", "missing")) and (runs is None or x.n in runs)]
    tables = sorted({x.table for x in rs})
    look = r.round in L.looking(s)                   # (its files may still land: awaited, and not offered again)
    return {"view": "sent", "kind": "sent", "round": r.round, "total": len(pairs), "shown": len(pairs), "offset": offset, "all": len(rs),
            "columns": round_edit.columns(c, r.proposals), "tables": tables if len(tables) > 1 else [],
            "rows": _with_why(c, r, [{**d, "run": y} for d, (_, y) in zip(round_edit.as_json([x for x, _ in pairs[offset:offset + limit]]), pairs[offset:offset + limit])]),
            "live": going or (not st["finished"] and any(q["state"] == "submitted" for q in st["runs"])) or look,
            "status": {k: v for k, v in st.items() if k != "runs"},
            "written": L.only_written(s, r), "again": 0 if look else sum(1 for y in st["runs"] if y["state"] in ("failed", "missing")), "edited": r.extra.get("edited")}


def round_file(s: studies.Study, text: Optional[str] = None) -> Any:
    """The round about to be sent as a CSV (text None), or a CSV read as the user's changes to it."""
    try:
        up = loop_run.upcoming(s)
    except loop_propose.NotAsked:
        raise L.LauncherError("Ask your optimizer for the round first: its runs are not known yet.") from None
    if up.kind not in ("new", "again"):
        raise L.LauncherError("There is no new round to list: " + ("the envelope is used up." if up.kind == "exhausted" else
                              "the round that was stopped goes on first, as it was."))
    if text is not None:
        if up.total > round_edit.EDIT_CAP:
            raise L.LauncherError(f"The round has {up.total} runs; at most {round_edit.EDIT_CAP} can be changed by hand. Take fewer first.")
        return round_edit.import_csv(up.study, up.round, up.proposal, up.runs, text)
    if up.total > len(up.runs):                      # a huge round: all of it, for the file
        c = replace(up.study, history=up.study.history[:-1])
        loop_propose.propose(c, save=False)
        up = replace(up, study=c, runs=c.history[-1].proposals)
    rs = loop_run.edited(s, up) or round_edit.rows(up.study, up.runs, None)
    return round_edit.export_csv(rs, [c["name"] for c in round_edit.columns(up.study, up.runs)], len(s.tables) > 1, _commands(up, rs))


def _commands(up: loop_run.Upcoming, rs: List[round_edit.Row]) -> Dict[int, str]:
    """H5: the whole command of each run of the table, by the run's number ({}: there is none to show yet)."""
    s = L.claimed(up.study)[0]
    if not s.launcher.submit or len(rs) > round_edit.BUILD_CAP or any(r.problem for r in rs):
        return {}
    try:
        got = L.commands_of(s, s.history[-1], round_edit.proposals(s, up.round, rs))
    except (L.LauncherError, ValueError, OSError):
        return {}
    return {int(r["run_index"]): r["command_text"] for r in got["runs"]} if got["per_run"] else {}


def write_next(s: studies.Study, shown: Optional[str] = None) -> Dict[str, Any]:
    with loop_state.runner(s):                              # a round is written into the study: one program at a time (E2)
        return _write_next(s, shown)


def _write_next(s: studies.Study, shown: Optional[str]) -> Dict[str, Any]:
    """*Only write the files* (W15): the round the table shows, written into the study's history and one file per table
    into the round's folder, for a launcher of the user's own - nothing runs. The /api/sweeps/next-runs shape."""
    s = loop_run.before_round(s, runs=False)
    up = loop_run.upcoming(s)
    loop_run._as_shown(up, shown, "written")
    one = bool(s.history) and around.asked(s) is not None          # W4: around one combination - nothing left there is said, not another round
    if up.kind in ("again", "resend"):               # it is there already: its files are the ones to run
        if branches.tree(s) is not None or any(isinstance(v, str) for p in s.history[-1].proposals for v in p.values.values()):
            raise L.LauncherError(f"Round {up.round} is not done: its runs that gave no result are next, and its files are in {s.history[-1].folder}. Nothing new was written.")
        return next_sets.next_runs(s, write=True)
    if up.kind != "new":
        return {"study": s.name, "round": up.round, "written": False, "folder": "", "files": [], "candidates": [], "runs": [],
                "counts": {"candidates": 0, "runs": 0, **dict.fromkeys(loop_propose.COUNTED, 0)}, "pending": 0, "exhausted": True, "around": around.look(s)}
    rs = loop_run.edited(s, up)
    apart = _held(up, rs) if rs is not None else None
    if rs is not None and apart and all(x.off for x in rs):          # K7: only what a round not counted ran already
        return {"study": s.name, "round": up.round, "written": False, "folder": "", "files": [], "candidates": [], "runs": [],
                "counts": {"candidates": 0, "runs": 0, **dict.fromkeys(loop_propose.COUNTED, 0)}, "pending": 0, "exhausted": True, "held": apart}
    if rs is None and up.runs and not one and not studies.round_choice(s, "not_counted") and loop_goal.next_settings(s)["strategy"] == "near" and not up.extra.get("branches") and not up.extra.get("completed") and up.runs[0].reason in loop_propose.COUNTED:
        return next_sets.next_runs(s, write=True)    # its own notes on each set
    if rs is None:
        p = loop_propose.propose(s)
    else:
        round_edit.refuse(rs)
        if loop_run.outdated(s):
            s = loop_run.forget_last(s)
        p = loop_propose._add_round(s, up.round, rs, {**up.extra, "edited": round_edit.counts(rs)})
    s = studies.load(s.path)
    s.next.extra.pop(round_edit.KEY, None)
    s.next.extra.pop(typed_values.DECLINED, None)
    around.done(s)
    typed_left.done(s)
    typed_values.keep(s)
    studies.save(s)
    r = s.history[-1]
    runs: List[Dict[str, Any]] = [{"run_id": q.run_id, "table": q.table, "round": r.round, "reason": q.reason, "values": q.values} for q in r.proposals]
    files = next_sets.write_tables(s, r.round, r.folder, runs)
    names = loop_start.start_names(s)
    maps: Dict[Any, Dict[str, str]] = {t.id: t.rename for t in s.tables}
    seen: Dict[tuple, Dict[str, Any]] = {}
    for x in runs:
        v = {maps[x["table"]].get(o, o): y for o, y in dict(x["values"]).items()}
        v = {n: v.get(n) for n in names}
        seen.setdefault(tuple(map(str, v.values())), {"values": v, "reason": x["reason"], "note": ""})
    return {"study": s.name, "round": r.round, "written": True, "folder": r.folder, "files": files, "candidates": list(seen.values()), "runs": runs,
            "counts": {"candidates": len(seen), "runs": p["runs"], **{w: sum(1 for c in seen.values() if c["reason"] == w) for w in loop_propose.COUNTED}},
            "pending": 0, "exhausted": False, **({"held": apart} if apart else {}), **({"around": up.extra["around"]} if "around" in up.extra else {})}


def command_preview(s: studies.Study, k: Optional[int] = None, view: Optional[str] = None, n: Optional[int] = None) -> Dict[str, Any]:
    """SM-E3: the whole command of a few real runs, with nothing written, saved or started (launcher.commands_of), and
    the folders of round k (launcher.folders_of; default: the last round, or round 1). view (RN-2): one run of the
    table - of the round about to be sent (`next`) or of the last one sent (`sent`), by its number (default: the
    first)."""
    if not s.launcher.submit:                        # SM-E19: no command yet - the folders are known all the same
        return {"round": k or 1, "per_run": True, "runs": [], "problems": [], "unsent": [], "sources": [], "warnings": [],
                "folders": L.folders_of(s, k)}
    folders = L.folders_of(s, k)
    s = L.claimed(s)[0]                              # E1: the command as the round would be sent
    s, r, runs = _one_run(s, view, n) if view else _some_runs(s)
    return {**L.commands_of(s, r, runs), "folders": folders}


def try_run(s: studies.Study, run_id: str = "", view: Optional[str] = None, n: Optional[int] = None) -> Dict[str, Any]:
    """SM-E4: one of the preview's runs started now, apart from every round (launcher.try_run)."""
    s, r, runs = _try_of(s, view, n) if view else _some_runs(s)
    out = L.try_run(s, r, next((p for p in runs if p.run_id == run_id), runs[0]))
    if out["exit_code"] == 0:
        pace.keep_tried(s, out["seconds"])
    return {**out, "outputs_found": _offered(s, out)}


def _offered(s: studies.Study, tried: Dict[str, Any]) -> List[str]:
    """D6: the columns a test run wrote that the study does not have yet - its outputs, to be taken: numbers, and no
    input, run number or id among them."""
    known = {c.lower() for t in s.tables for c in [*t.roles, *t.rename]} | {n.lower() for n in loop_start.start_names(s)} | set(L.index_columns(s)) \
        | {c.lower() for t in s.tables for c in [*((s.start.scenarios if s.start else {}).get(t.id) or {}),
                                                 *(((s.start.extra.get("ranges") or {}) if s.start else {}).get(t.id) or {})]} \
        | {"run_id", "run_index", "round", "table", "matched", "state"}

    def number(v: Any) -> bool:
        try:
            float(v)
        except (TypeError, ValueError):
            return False
        return True
    return [c for i, c in enumerate(tried["columns"]) if c.lower() not in known and not c.lower().endswith("_returned")
            and any(number(r[i]) for r in tried["sample"])]


def round_results(s: studies.Study) -> List[str]:
    """J4: the results the rounds brought that the study does not have as columns yet (as a test run's `outputs_found`), of its
    first table - so a goal can name what came back."""
    if not s.path or not s.history or not s.tables:
        return []
    try:
        df = L.read_small_csvs([f for f in [L.whole_table(s, s.tables[0].id)] if f])
    except (OSError, ValueError, L.LauncherError):
        return []
    rows = df.dropna(how="all").tail(200)
    return _offered(s, {"columns": [str(c) for c in df.columns], "sample": [[None if pd.isna(v) else v for v in x] for x in rows.itertuples(index=False)]})


def with_results(d: Dict[str, Any], path: str, edits: Sequence[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Column edits (study_edit.apply) with what they need first: a goal, a limit or a condition on a result that is not a
    column yet, but came back with the rounds, makes it one. (The edits, the columns that are made.)"""
    from svcore import study_edit as se
    have = {c["name"] for c in se.columns(d)} | {str(e.get("to") or e.get("name")) for e in edits if e.get("do") in ("add", "rename")}
    named: List[str] = []
    for e in edits:
        terms = e.get("terms")
        try:
            named += [str(e.get("name"))] if e.get("do") == "limits" else [str(x.get("column")) for x in terms] if e.get("do") == "goal" and isinstance(terms, list) \
                else se.names_in(str(terms.get("expr") or "0")) if e.get("do") == "goal" and isinstance(terms, dict) \
                else [n for line in e.get("lines") or [] for n in se.names_in(str(line))] if e.get("do") == "conditions" and e.get("on") != "inputs" else []
        except (se.EditError, AttributeError):
            continue                                 # said by the edit itself
    want = [n for n in dict.fromkeys(named) if n not in have]
    if not want or not d.get("history"):
        return list(edits), []
    try:
        found = round_results(studies.loads(json.dumps(d), path))
    except ValueError:
        return list(edits), []
    made = [n for n in want if n in found]
    return [*({"do": "add", "name": n, "role": "output"} for n in made), *edits], made


class NothingLeft(L.LauncherError):
    """Every combination typed was proposed already."""


def _try_of(s: studies.Study, view: str, n: Optional[int]) -> Any:
    """The run to try. Asked for one of the next round when there is none to make (J17: no goal yet to choose it by; every
    value ran): one that was sent already is run again - it shows what the program writes as well."""
    try:
        return _one_run(s, view, n)
    except (sweeps_common.StudyError, NothingLeft):
        if view != "next" or not s.history or (n is not None and all(studies.run_index(p) != n for p in s.history[-1].proposals)):
            raise
        return _one_run(s, "sent", n)


def try_command(s: studies.Study, n: Optional[int] = None) -> Dict[str, Any]:
    """The command `try_run` would run, nothing started: {command_text, cwd}."""
    s, r, runs = _try_of(L.claimed(s)[0], "next", n)
    return (L.commands_of(s, r, runs)["runs"] or [{}])[0]


def _one_run(s: studies.Study, view: str, n: Optional[int]) -> Any:
    """The study's copy, the round and one run of it, as the table shows it (with the user's changes)."""
    if view == "sent":
        c = replace(s, history=list(s.history))
        studies.assign_run_indices(c)
        r = L.get_round(c)
        runs = r.proposals
    else:
        try:
            up = loop_run.upcoming(s)
        except loop_propose.NotAsked:
            raise L.LauncherError("Ask your optimizer for the round first: its runs are not known yet.") from None
        c, runs = up.study, up.runs
        rs = loop_run.edited(s, up)
        if rs:
            row = next((x for x in rs if x.n == n), next((x for x in rs if not x.off), rs[0]))
            if row.problem and row.problem["code"] != "same":
                raise L.LauncherError(round_edit.said(row))
            runs, n = round_edit.proposals(c, up.round, rs, everyone=True), row.n
        if not runs:
            raise NothingLeft("There is nothing left to run: every set of the envelope was proposed already.")
        r = c.history[-1]
    if not runs:
        raise L.LauncherError("The round has no run.")
    return replace(c, history=list(c.history)), r, [replace(next((p for p in runs if studies.run_index(p) == n), runs[0]))]


def _some_runs(s: studies.Study) -> Any:
    """A copy of the study, and a few real runs in it: the last round's (its first, second and last), or round 1's as it
    would be sent."""
    import copy
    s = copy.deepcopy(s)
    if not loop_goal.busy(s) and loop_run.outdated(s):                  # the round is made again from the study of now (run_round)
        s.history.pop()
    if not s.history or not s.history[-1].proposals:
        names, grid, extra = loop_start.start_sets(s)
        rows = grid if len(grid) <= loop_start.PREVIEW_SETS else grid[:1]      # whole: each run's number is the one it will be sent with
        loop_start.round_from_sets(s, 1, names, rows, "start", extra, save=False)
    r = s.history[-1]
    ps = r.proposals
    if not ps:                                       # nothing to show or try: say why (an empty list crashed the preview)
        raise L.LauncherError("There is no run to show yet: " + (
            "the study has no table - add one (its outputs) in Columns and goal." if not s.tables else
            "the scenarios chosen leave none - tick at least one value of each scenario in Columns and goal."))
    pick = ps if len(ps) <= loop_start.PREVIEW_RUNS else [ps[0], ps[1], ps[-1]]
    return s, r, pick


def run_again(s: studies.Study, rounds: Sequence[int], table: Optional[str] = None) -> Dict[str, Any]:
    """*Run the N that are missing*: the runs of these rounds that have no result (whole.lost_runs), each once, in the background - of one round
    in that round, of several as a round of their own. {again: how many}."""
    todo = whole.lost_runs(s, rounds, table)
    if not todo:
        raise L.LauncherError("Every run of these rounds has its result: there is nothing to send again.")
    r = next((x for x in s.history if x.round == rounds[0]), None)
    if len(rounds) == 1 and r is not None:
        want = {studies.same_run(studies.Proposal(table=t, values=v)) for t, v in todo}
        ids = {p.run_id for p in r.proposals if studies.same_run(p) in want}
        return {**loop_watch.send(s, lambda: L.rerun_failed(s, r.round, only=ids), {"send": "rerun", "round": r.round, "only": sorted(ids)}), "again": len(ids)}
    loop_until.start_background(s, "next", None, manual={"failed": {"rounds": list(rounds), **({"table": table} if table else {})}})
    return {"round": None, "again": len(todo)}
