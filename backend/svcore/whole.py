"""Rule V (docs/dev/RUN_SWEEPS_FLOW.md): a round that is not whole. Runs that never ran go on by themselves (rule U); here:

* never sent - a scenario value added after some rounds: every combination that ran without it is judged on less than was
  asked. `never_sent` is the warning, the same in every ranking; `todo` the combinations worth completing, in the order of
  what they gave so far; `completing` the runs the next round adds (`next.complete` {round, on: false}: not this time);
* failed - `failures` says what a person needs of a round's failed runs: how many, the program's own reason, whether they are
  all the runs of one value, whether they failed for the same reason before. Never sent again by themselves, but once in a loop
  nobody watches (`once_more`)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from dataclasses import replace
from typing import Any, Dict, List, Optional, Sequence, Tuple


from svcore import launcher as L
from svcore import night
from svcore import study as studies

KEY = "complete"


def judged_on(ran: Any, asked: Any, ready: bool, sampled: bool = False) -> Any:
    """THE rule of what a combination may be judged on - every screen, file and command asks here (people test, round 3).
    ran: in how many scenarios it has a result; asked: how many there are.

    * a ready table (C4): where it was measured - each may have been measured at another wind, and "in every scenario" has no
      answer there;
    * a study with rounds: in every scenario it should have had - one that lacks a scenario is missing, it does not hold -
      unless the study itself chose or sampled the scenarios (`sampled`)."""
    return (ran > 0) if ready or sampled else (ran == asked) & (ran > 0)


def plans_runs(study: Any) -> bool:
    """A study that says which scenarios its combinations are to run in (it sent rounds, or its start names them - the runs may
    be made outside the app): one that lacks a scenario is missing, whatever file its rows came in. Else its table is a
    ready one."""
    return bool(study.history or (study.start is not None and getattr(study.start, "scenarios", None)))


FIRST = 10                                   # combinations completed in one round, the best so far first


# ------------------------------------------------------------------ never sent

def never_sent(values: Dict[str, List[Any]], incomplete: int, completed: int, ahead: int, open_: int, best: bool, proves: bool) -> Optional[Dict[str, Any]]:
    """The warning of a ranking. values: {scenario column: the values never sent}; incomplete / completed: combinations;
    ahead: how many of the incomplete are better, on what they ran, than the best of the completed (none completed: that hold
    so far); open_: how many hold so far. A scenario more can only make a worst case worse, so with none ahead the best is
    the best (`star`). Judged by a mean or a share that proves nothing: no star before all are completed."""
    if not incomplete:
        return None
    left = ahead if proves else open_
    return {"code": "never_sent", "values": values, "combinations": incomplete, "completed": completed, "of": incomplete + completed,
            "ahead": left, "next": min(FIRST, left), "proves": proves, "star": best and left == 0}


def no_star(warnings: Optional[Sequence[Dict[str, Any]]]) -> bool:
    """Whether a best may not be called the best yet - for every place that shows one."""
    return any(w["code"] in ("runs_missing", "round_not_matched") or (w["code"] == "never_sent" and not w["star"]) for w in warnings or [])


def lacking_values(levels: Dict[str, List[Any]], missing: Sequence[Dict[str, Any]]) -> Dict[str, List[Any]]:
    """{column: values} that say the missing scenarios: the columns of which only some values are missing (wind 10 - not
    `payload 100, 120` beside it); all of them when no column alone says it."""
    out = {c: [v for v in vs if any(_same(m.get(c), v) for m in missing)] for c, vs in levels.items()}
    some = {c: v for c, v in out.items() if v and len(v) < len(levels[c])}
    return some or {c: v for c, v in out.items() if v}


def _same(a: Any, b: Any) -> bool:
    from svcore.scenarios import _key
    return _key(a) == _key(b)


def todo(s: studies.Study, all_: bool = False) -> List[Dict[str, Any]]:
    """The combinations to complete, the best so far first: those that could still be the best, FIRST at most."""
    from svcore import branches, sweeps_common
    if not s.history or branches.tree(s) is not None:
        return []
    try:
        r = sweeps_common.rank(s)
    except sweeps_common.StudyError:
        return []
    w = next((x for x in r.get("warnings") or [] if x["code"] == "never_sent"), None)
    if w is None:
        return []
    rows = sorted((x for x in r["rows"] if x.get("so_far") is not None), key=lambda x: x["so_far_rank"])
    return [x["values"] for x in rows[:None if all_ else w["next"]]]


def short_said(s: studies.Study) -> Optional[Dict[str, Any]]:
    """Every combination was run, but some not in every scenario: how many, and where they were not (10: "Nothing is left to run", with 6 never sent at
    wind 8). None: nothing is missing."""
    from svcore import sweeps_common
    from svcore.sweep.conclude import said as sentence
    from svcore.sweep.headline import _at
    try:
        w = next((x for x in sweeps_common.rank(s)["warnings"] if x["code"] == "never_sent"), None) if s.history else None
    except sweeps_common.StudyError:
        return None
    return None if w is None else sentence("tried_short", k=w["combinations"], at=_at(w["values"]))


def is_on(s: studies.Study) -> bool:
    """Ticked as usual; unticked for the round after this one (`next.complete`)."""
    v = s.next.extra.get(KEY)
    if isinstance(v, dict):
        return bool(v.get("on", True)) or v.get("round") != (s.history[-1].round if s.history else 0)
    return v is not False


def completing(s: studies.Study) -> List[Tuple[str, Dict[str, Any]]]:
    """(table, a run's values) of what completes `todo`."""
    from svcore import scenarios
    sets = todo(s)
    if not sets:
        return []
    runs = scenarios.missing_runs(s, only=sets)
    names = list(sets[0])
    own = {t.id: {c: o for o, c in t.rename.items()} for t in s.tables}
    at = {tuple(scenarios._key(x[n]) for n in names): i for i, x in enumerate(sets)}
    return sorted(runs, key=lambda x: at.get(tuple(scenarios._key(x[1].get(own[x[0]].get(n, n))) for n in names), len(at)))


def offered(s: studies.Study, up: Any = None) -> Optional[Dict[str, Any]]:
    """The line above the table of the next round: {kind: never_sent, n, runs, ticked, round, values, left, numbers}: n
    combinations, `runs` runs of them; `round`: the last one that ran them short; `left`: how many more after these;
    `numbers`: the runs of the shown round that are these."""
    from svcore import sweeps_common
    runs = completing(s)
    if not runs:
        return None
    w = next(x for x in sweeps_common.rank(s)["warnings"] if x["code"] == "never_sent")
    sets = todo(s)
    want = {json.dumps(v, sort_keys=True, default=str) for v in sets}
    names = list(sets[0])
    rounds = [r.round for r in s.history for p in r.proposals
              if json.dumps({n: _own(s, p, n) for n in names}, sort_keys=True, default=str) in want]
    ticked = is_on(s)
    mine = {studies.same_run(studies.Proposal(table=t, values=v)) for t, v in runs}
    return {"kind": "never_sent", "n": len(sets), "runs": len(runs), "ticked": ticked, "round": max(rounds, default=s.history[-1].round),
            "values": w["values"], "left": max(0, w["ahead"] - len(sets)),
            "numbers": [studies.run_index(p) for p in up.runs if studies.same_run(p) in mine] if up is not None and ticked else []}


def _own(s: studies.Study, p: studies.Proposal, name: str) -> Any:
    t = next((x for x in s.tables if x.id == p.table), None)
    own = {c: o for o, c in t.rename.items()} if t else {}
    return p.values.get(own.get(name, name))


# ------------------------------------------------------------------ failed

def _reason(x: Dict[str, Any]) -> str:
    return str((x.get("why") or {}).get("said") or x.get("reason") or "").strip()


def _alike(x: Dict[str, Any]) -> str:
    """Two failures are one reason when they say the same but for the numbers in it."""
    why = x.get("why") or {}
    return f"{why.get('code')}|{night.alike(_reason(x))}"


KINDS = ("no_file", "bad_file", "time_limit", "marker", "not_back", "not_started", "stopped", "far", "unmatched")
SHOWN_REASONS = 3


def reasons_of(runs: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Why these runs (of a round's status) have no result, the most first: [{code, n, reason, same}] - a program's own words are one reason when they differ
    only in their numbers (`same` false: `reason` is one of them, an example)."""
    by: Dict[str, List[Dict[str, Any]]] = {}
    for x in runs:
        code = str((x.get("why") or {}).get("code") or "not_back")
        by.setdefault(code if code in KINDS else _alike(x), []).append(x)
    out = [{"code": str((g[0].get("why") or {}).get("code") or "not_back"), "n": len(g), "reason": str((g[0].get("why") or {}).get("said") or "").strip(),
            "same": len({_reason(x) for x in g}) == 1} for g in by.values()]
    return sorted(out, key=lambda g: -g["n"])


def reasons_said(groups: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """THE sentence of why runs have no result: each reason with how many it is true of - never one after a total."""
    from svcore.sweep.conclude import said as sentence
    out = []
    for g in groups[:SHOWN_REASONS]:
        code = g["code"] if g["code"] in KINDS else "exit" if not g["reason"] else "exit_said" if g["same"] else "exit_like"
        out.append(sentence(f"r_{code}", n=g["n"], **({"reason": str(g["reason"]).strip().rstrip(".")} if code in ("exit_said", "exit_like") else {})))
    more = sum(g["n"] for g in groups[SHOWN_REASONS:])
    return out + ([sentence("r_more", n=more)] if more else [])


def why_missing(s: studies.Study, runs: Sequence[Any]) -> List[Dict[str, Any]]:
    """For counted.missing's runs: {round, run_index, table, values, why} of each, as the status of its round has it."""
    want: Dict[int, set] = {}
    for x in runs:
        want.setdefault(x.round, set()).add(x.run_id)
    out: List[Dict[str, Any]] = []
    for k, ids in sorted(want.items()):
        r = next((r for r in s.history if r.round == k), None)
        if r is None:
            continue
        try:
            st = {y["run_id"]: y for y in L.status(s, k, collect=False, save=False)["runs"]}
        except (L.LauncherError, OSError, ValueError):
            st = {}
        out += [{"round": k, "run_index": studies.run_index(p), "table": p.table, "values": p.values, **{a: b for a, b in (st.get(p.run_id) or {}).items() if a in ("why", "reason", "state", "live")}}
                for p in r.proposals if p.run_id in ids]
    return out


def _stamp(s: studies.Study) -> Dict[str, Any]:
    """Which program and command a run failed with: another one now, and what failed twice is offered again."""
    ran = L.program_identity(s) or {}
    return {"program": ran.get("sha256"), "command": hashlib.sha1(json.dumps(s.launcher.submit, default=str).encode("utf-8")).hexdigest()[:12]}


def remember(s: studies.Study, r: studies.Round, st: Dict[str, Any], to: Optional[Sequence[studies.Proposal]] = None) -> None:
    """Before failed runs are sent again: why each failed, kept with the run (`failed_before`) - told after, when it fails for
    the same reason. to: the new runs of another round."""
    why = {x["run_id"]: _alike(x) for x in st["runs"] if x["state"] in ("failed", "missing")}
    by = {studies.same_run(p): why[p.run_id] for p in r.proposals if p.run_id in why}
    stamp = _stamp(s)
    for p in to if to is not None else r.proposals:
        said = by.get(studies.same_run(p))
        if said is not None:
            p.extra["failed_before"] = {"why": said, **stamp}


def lost_runs(s: studies.Study, rounds: Sequence[int], table: Optional[str] = None) -> List[Tuple[str, Dict[str, Any]]]:
    """(table, the run's values) of every run of these rounds that has no result, nor had in another round - each combination once: what
    *Run the N again* and *Run the N that are missing* send, and the N they say. table: of this one (a screen of one table counts its own)."""
    from svcore import scenarios
    mine = {studies.same_run(p) for r in s.history if r.round in rounds for p in r.proposals}
    return [(t, v) for t, v in scenarios.failed_runs(s) if (table is None or t == table) and studies.same_run(studies.Proposal(table=t, values=v)) in mine]


def offered_again(s: studies.Study, r: studies.Round, twice: Sequence[studies.Proposal]) -> List[Tuple[str, Dict[str, Any]]]:
    """`lost_runs` of one round less those that failed twice for the same reason."""
    out = {studies.same_run(p) for p in twice}
    return [(t, v) for t, v in lost_runs(s, [r.round]) if studies.same_run(studies.Proposal(table=t, values=v)) not in out]


def failures(s: studies.Study, st: Optional[Dict[str, Any]] = None, round_: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """The last round's failed runs (round_: that round's), for its one line: {round, n, sent, reason, reasons: [{reason, n}], at: {column, value, n,
    reason, fix} - every run at one value failed and no other did -, at_values: {column, values, n}: the same of several values too
    (one: that one) -, again: the sentence that such runs would fail again, outside: the same reason on different values (a licence, the
    disk: not the values), twice: {n, reason, combinations} - failed for the same reason again -, offer: how many *Run them
    again* sends (a run that failed twice alike is not offered)}. None: none failed."""
    if not s.history:
        return None
    r = next((x for x in s.history if x.round == round_), None) if round_ is not None else s.history[-1]
    if r is None:
        return None
    if not any(p.state in ("failed", "submitted") for p in r.proposals):
        return None
    if st is None:
        try:
            st = L.status(s, r.round, collect=False, save=False)
        except (L.LauncherError, OSError, ValueError):
            return None
    if not st["finished"]:
        return None
    of = {p.run_id: p for p in r.proposals}
    bad = [x for x in st["runs"] if x["state"] in ("failed", "missing") and x["live"] not in ("far", "unmatched")
           and (x.get("why") or {}).get("code") not in ("stopped", "not_started") and x["run_id"] in of
           and of[x["run_id"]].state != "done"]          # (its rows are in the table; only its files are gone)
    if not bad:
        return None
    by: Dict[str, List[Dict[str, Any]]] = {}
    for x in bad:
        by.setdefault(_alike(x), []).append(x)
    groups = sorted(by.values(), key=len, reverse=True)
    stamp = _stamp(s)
    again = [x for x in bad if (was := of[x["run_id"]].extra.get("failed_before")) and was.get("why") == _alike(x)
             and was.get("program") == stamp["program"] and was.get("command") == stamp["command"]]
    lost = [of[x["run_id"]] for x in bad]
    # what ran well: of this round, and of the others - a round at one azimuth alone says nothing of the others by itself
    good = [p for p in r.proposals if p.run_id not in {x["run_id"] for x in bad}] + [p for k in s.history if k is not r for p in k.proposals if p.state == "done"]
    reason = _reason(groups[0][0])
    at = _at_one_value(s, r, lost, good, reason)
    if at is not None:
        at["reason"] = reason
    tied = {"column": at["column"], "values": [at["value"]], "n": at["n"]} if at is not None else _at_values(s, lost, good, reason)
    vary = {c for p in lost for c, v in p.values.items() if not _same(v, lost[0].values.get(c))}
    why = reasons_of(bad)
    out: Dict[str, Any] = {"round": r.round, "n": len(bad), "sent": len(r.proposals), "reason": reason, "said": reasons_said(why),
                           "one": len(why) == 1 and why[0]["same"],        # all said the same, word for word: it may stand after the total
                           "reasons": [{"reason": _reason(g[0]), "n": len(g)} for g in groups[:5]], "at": at, "at_values": tied, "again": None,
                           "outside": tied is None and len(groups) == 1 and len(bad) > 1 and bool(vary) and not _their_own(s, lost, good, reason) and _elsewhere(s, lost, good, reason), "twice": None, "offer": len(bad) - len(again)}
    # no file of theirs was found: where it was looked for, and where the program did write (it is never said to have written none while they are there)
    out["looked"] = out["elsewhere"] = out["one_file"] = None
    if (groups[0][0].get("why") or {}).get("code") == "no_file":
        at_ = L.read_dir(s, lost[0].table, r.round)
        out["looked"] = L._rel(s, at_)
        since = float(L._read_record(L.round_dir(s, r)).get("started") or time.time())
        got = L.written_elsewhere(s, since)
        out["elsewhere"] = got if got and os.path.normpath(os.path.join(s.folder, got["folder"])) != os.path.normpath(at_) else None
        try:
            out["one_file"] = None if out["elsewhere"] else L.one_file_for_all(s, r, len(groups[0]), since)
        except OSError:                                       # (the file went meanwhile)
            pass
    try:
        out["offer"] = len(offered_again(s, r, [of[x["run_id"]] for x in again]))
    except (ValueError, OSError):                             # (nothing came back at all: there is no table yet)
        pass
    if tied is not None:                                      # (nothing in them is left to chance: said before they are offered again)
        from svcore.sweep.conclude import said as sentence
        out["again"] = sentence("fail_again", column=tied["column"], among=tied["values"])
    if again:
        out["twice"] = {"n": len(again), "reason": _reason(again[0]), "one": len({_reason(x) for x in again}) == 1, "combinations": [_common(s, of[x["run_id"]]) for x in again[:50]]}
    return out


def _common(s: studies.Study, p: studies.Proposal) -> Dict[str, Any]:
    t = next((x for x in s.tables if x.id == p.table), None)
    return {(t.rename.get(c, c) if t else c): v for c, v in p.values.items()}


def _varied(s: studies.Study, bad: List[Dict[str, Any]]) -> List[str]:
    """What the runs differ in: the inputs, then the scenarios (a wind whose table is missing fails every run at it)."""
    from svcore.loop import start_names
    return list(dict.fromkeys([*start_names(s), *(c for x in bad for c in x)]))


def _names(reason: str, column: str) -> bool:
    return re.search(rf"(?<![A-Za-z0-9]){re.escape(column)}(?![A-Za-z0-9])", reason, re.I) is not None


def _the_one(found: List[Dict[str, Any]], reason: str) -> Optional[Dict[str, Any]]:
    """Of the columns that could explain the failures: the one the program itself names, else the one with the fewest values.
    Two that do it as well - two new values at once -: nobody knows which."""
    found = [x for x in found if _names(reason, x["column"])] or found
    few = min((len(x["values"]) for x in found), default=0)
    best = [x for x in found if len(x["values"]) == few]
    return best[0] if len(best) == 1 else None


_OUTSIDE = re.compile(r"licen[cs]e|disk|space|memory|permission|denied|network|connect|time[d ]*out|server|token|busy|locked", re.I)


def _elsewhere(s: studies.Study, lost: List[studies.Proposal], good: List[studies.Proposal], reason: str) -> bool:
    """Something says that the cause is outside the runs: the program's words, or the very same run that went well before. The
    good ones that crash at one wind say nothing of it - then nothing is said."""
    ok = [_common(s, p) for p in good]
    return bool(_OUTSIDE.search(reason)) or any(all(_same(y.get(c), v) for c, v in x.items()) for x in (_common(s, p) for p in lost) for y in ok)


def _their_own(s: studies.Study, lost: List[studies.Proposal], good: List[studies.Proposal], reason: str) -> bool:
    """The reason may be in the runs themselves - then nobody is sent to look for a licence or a full disk: the program names one
    of their inputs, or they all share a value that never ran well."""
    bad, ok = [_common(s, p) for p in lost], [_common(s, p) for p in good]
    for c in _varied(s, bad):
        v = bad[0].get(c)
        if _names(reason, c) or v is not None and all(_same(x.get(c), v) for x in bad) and not any(_same(x.get(c), v) for x in ok):
            return True
    return False


def _at_one_value(s: studies.Study, r: studies.Round, lost: List[studies.Proposal], good: List[studies.Proposal], reason: str = "") -> Optional[Dict[str, Any]]:
    if len(lost) < 2 or not good:
        return None
    bad, ok = [_common(s, p) for p in lost], [_common(s, p) for p in good]
    found: List[Dict[str, Any]] = []
    for c in _varied(s, bad):
        v = bad[0].get(c)
        if v is not None and all(_same(x.get(c), v) for x in bad) and not any(_same(x.get(c), v) for x in ok):
            text = without(s, c, v)
            fix = {"code": "leave_out", "args": {"column": c, "value": v}, "edits": [{"do": "values", "name": c, "values": text}],
                   "gone_on_without": r.round} if text is not None else None
            found.append({"column": c, "value": v, "n": len(bad), "fix": fix, "values": [v]})
    one = _the_one(found, reason)
    return None if one is None else {k: x for k, x in one.items() if k != "values"}


def _at_values(s: studies.Study, lost: List[studies.Proposal], good: List[studies.Proposal], reason: str = "") -> Optional[Dict[str, Any]]:
    """The input or scenario at some of whose values every run failed (two at least of each), while none failed at its others: the one with
    the fewest such values. None: nothing of the runs explains the failures."""
    bad, ok = [_common(s, p) for p in lost], [_common(s, p) for p in good]
    found: List[Dict[str, Any]] = []
    for c in _varied(s, bad) if good else []:
        v = [x.get(c) for x in bad]
        each = [y for k, y in enumerate(v) if not any(_same(y, z) for z in v[:k])]
        if any(y is None or sum(_same(y, z) for z in v) < 2 or any(_same(y, x.get(c)) for x in ok) for y in each):
            continue
        found.append({"column": c, "values": sorted(each, key=lambda y: (isinstance(y, str), y)), "n": len(bad)})
    return _the_one(found, reason)


def without(s: studies.Study, column: str, value: Any) -> Optional[str]:
    """The values typed of a column less one: a range that ends there is a step shorter, else the list of the rest. None: a
    range with no step, or nothing would be left."""
    from svcore import run_pool, typed_values, values_reader
    text = typed_values.texts(s).get(column, "")
    try:
        ax = run_pool.axis_of(column, studies.SearchParam(extra={"text": text}))
    except (run_pool.PoolError, ValueError):
        return None
    if ax.values is None:
        return None
    have = [x.item() if hasattr(x, "item") else x for x in ax.values]
    rest = [x for x in have if not _same(x, value)]
    if not rest or len(rest) == len(have):
        return None
    say = lambda x: values_reader.number_text(x) if isinstance(x, (int, float)) else str(x)      # noqa: E731
    m = re.fullmatch(r"([^:,;]+):([^:,;]+):([^:,;]+)", text)
    if m and len(rest) > 1 and (_same(have[0], value) or _same(have[-1], value)):
        return f"{say(rest[0])}:{m[2].strip()}:{say(rest[-1])}"
    return ", ".join(say(x) for x in rest)


def once_more(s: studies.Study, st: Dict[str, Any]) -> bool:
    """V6, a loop nobody watches: whether the round's failed runs are to be sent once more, now that it has ended - when the
    study does not itself retry a run (`on_fail.retries`: not both), nobody stopped it, and this round was not tried so yet. The
    study in memory is then marked; launcher.rerun_failed sends them."""
    if not s.history or not L.workers(s) or L.run_settings(s)["retries"] or s.launcher.run_as == "wrapper":
        return False
    r = s.history[-1]
    rec = L._read_record(L.round_dir(s, r))
    if r.extra.get("tried_again") or rec.get("stopped_at") or rec.get("halted") or not st["finished"] or st.get("round_state") == "unmatched":
        return False
    if not any(x["state"] in ("failed", "missing") and x["live"] not in ("far", "unmatched") for x in st["runs"]):
        return False
    r.extra["tried_again"] = True
    return True


# ------------------------------------------------------------------ in words (the command line, the study's report)

def said(w: Dict[str, Any]) -> str:
    """The warning in English."""
    what = "; ".join(f"{c} {', '.join(_text(v) for v in vs)}" for c, vs in w["values"].items())
    if not w["completed"]:
        return f"No combination was run at {what} yet ({w['combinations']} to complete): there is no best."
    return f"{w['completed']} of {w['of']} combinations were run at {what}" + (
        ": none of the others is better on what it did run." if w["star"] else
        f": the best of those only - {w['ahead']} of the others {'were better on what they did run' if w['proves'] else 'may still be better'}.")


def _text(v: Any) -> str:
    return f"{v:g}" if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v)


def failed_said(f: Dict[str, Any]) -> List[str]:
    out = []
    if f["at"]:
        out.append(f"All {f['at']['n']} runs at {f['at']['column']} {_text(f['at']['value'])} failed: {f['at']['reason']}")
    else:
        out.append(f"{f['n']} of {f['sent']} runs of round {f['round']} failed: {f['reason']}"
                   + (" The same on different values: look outside them (a licence, the disk, a file)." if f["outside"] else ""))
    if f.get("again"):
        out.append(f["again"]["text"])
    if f["twice"]:
        out.append(f"Failed twice: {f['twice']['reason']} ({f['twice']['n']} runs)")
    return out




def no_result(s: studies.Study, table: Optional[str] = None, rounds: Optional[Sequence[int]] = None) -> List[Dict[str, Any]]:
    """What *Why?* lists: the runs with no result (of this table; of these rounds), each once, by its newest send, with its reason - as many as the sentence it
    stands beside counts. A round taken out of the calculation has its own: every run of it that gave none."""
    from svcore import counted
    from svcore.sweeps_common import StudyError, load_tables
    off = studies.round_choice(s, "not_counted") | studies.round_choice(s, "left_out")
    of = replace(s, tables=[x for x in s.tables if table is None or x.id == table])
    if rounds is not None and set(rounds) <= off:
        return why_missing(s, [counted.Run(r.round, p.run_id, p.state) for r in s.history if r.round in rounds for p in r.proposals
                               if p.state not in ("done", "partly done") and (table is None or p.table == table)])
    try:
        tds = load_tables(of)
    except StudyError:                                # (nothing came back at all: no table yet)
        last: Dict[Any, counted.Run] = {}
        for r in s.history:
            if r.round not in off and not L.only_written(s, r):
                last.update({studies.same_run(p): counted.Run(r.round, p.run_id, p.state) for p in r.proposals if table is None or p.table == table})
        runs = [x for x in last.values() if x.state != "done"]
    else:
        runs = [x for td in tds if td.raw is not None and td.rows is not None and td.counting is not None for _, x in counted.missing(td.raw, td.counting, td.rows, every=True)]
    # (the round's table is written at the first look after its end: a run back since then has its result, and is not asked why)
    return [x for x in why_missing(s, [x for x in runs if rounds is None or x.round in rounds]) if x.get("state") != "done"]


def other_tables(s: studies.Study, t: studies.TableSpec) -> List[Dict[str, Any]]:
    """Each other table of the study: its own best and how many of its runs came back - a page about one of them says that they are there."""
    from svcore.sweep.conclude import said as sentence
    from svcore.sweep.headline import _set
    from svcore.sweeps_common import StudyError, rank
    out = []
    for x in s.tables:
        if x.id == t.id:
            continue
        name = str(x.name or x.id)
        try:
            r = rank(replace(s, tables=[x]))
        except (StudyError, ValueError, OSError):
            continue
        on, top = r.get("computed_on") or {}, next((y for y in r["rows"] if y["feasible"] and y["score"] is not None), None)
        k = {"name": name, "k": on.get("back", 0), "of": on.get("sent", 0)}
        out.append(sentence("h_table_best", goal=x.objective.expr, then=top["score"], set=_set(top["values"]), **k) if top is not None and x.objective.expr.strip() else sentence("h_table_none", **k))
    return out
