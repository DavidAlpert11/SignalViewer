"""SF-2 (rules 3, 5; D4, D5): what a study still needs before a round, as one list - for Columns, Run, the start screen,
`study-preview` and `study-set`. Each thing is said once, with where it is (a column, a field), and what fixes it when one
press can. (Not svcore/study_check.py: that is the file's schema. What a round's runs would be: loop.command_preview.)

    [{code, level: error | warning | info, where: {column} | {field}, args, text (English), fix: {code, args} | None}]

error: a round is not sent until it is fixed. The page translates by code and args. Nothing is run or written.
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

from svcore import formula, launcher, montecarlo, run_pool, values_reader
from svcore import placeholders as ph
from svcore import study as studies
from svcore import study_edit as se

LEVELS = ("error", "warning", "info")
TEXTS = {
    "no_inputs": "Nothing varies yet: add a column to choose (its name and the values to run).",
    "no_values": "{column} has no values to run yet: type them, e.g. 20, 40, 60.",
    "not_sent": "{column} has no values yet: it will not be sent.",
    "values": "{column}: {why}",
    "which_step": "{column}: from {start} to {end} - in which step?",
    "kind": "Does {column} get chosen, or must the answer hold in all its values?",
    "links": "{columns} move together, and do not have the same number of values ({counts}).",
    "no_command": "There is no command yet: paste a line that works.",
    "unknown_names": "The command asks for {names}, and there is no such column.",
    "unsent": "The command does not send {columns}: the program would never know their values.",
    "one_file": "Every run would write the same file: {words} is the same in all of them.",
    "round_twice": "The round is in the folder twice: {words} adds it to a results folder that has it already. It works as it is.",
    "fixed_folder": "Every round would write to the same folder: {words} is typed as it is.",
    "same_command": "Every run would get the same command: nothing in it differs between them.",
    "no_program_folder": "The results go into the program's folder, and it is not known which: say where the program is run from.",
    "program_folder_gone": "There is no folder {folder} on this PC: say in which folder the program is.",
    "program_not_found": "There is no {program}: say which folder it is run from.",
    "condition": "The condition '{expr}' cannot be read: {why}",
    "condition_names": "The condition '{expr}' uses {names}, which is no input of the study.",
    "goal_names": "'{expr}' uses {names}, and there is no such column.",
    "no_outputs": "What the program writes is not known yet: a test run finds it.",
    "no_goal": "Nothing says what is a good result yet: smallest, largest, or a limit.",
    "big_round": "Several smaller rounds find more than one big one: {rounds} rounds of {size} combinations instead of rounds of {n}.",
}

BIG_ROUND = 60                                      # combinations: over this, and more than one round asked for, it is said


def check(study: Dict[str, Any], path: str = "") -> List[Dict[str, Any]]:
    """What is wrong or missing, errors first, in the order of the steps. path: the study's file (or where it will be):
    with it the program is looked for."""
    out: List[Dict[str, Any]] = []

    def say(code: str, level: str, where: Dict[str, str], fix: Optional[Dict[str, Any]] = None, **args: Any) -> None:
        shown = {k: ", ".join(map(str, v)) if isinstance(v, list) else v for k, v in args.items()}
        out.append({"code": code, "level": level, "where": where, "args": args, "text": TEXTS[code].format(**shown), "fix": fix})
    cols = se.columns(study)
    inputs = [c for c in cols if c["role"] in ("param", "option", "hold", "assume")]
    s = studies.loads(json.dumps(study), os.path.abspath(path) if path else "")
    if not any(c["role"] in ("param", "option") for c in cols):
        say("no_inputs", "error", {"field": "columns"})
    for c in inputs:
        _values(study, c, say)
    for group in dict.fromkeys(c["link"] for c in inputs if c["link"]):
        mine = [c for c in inputs if c["link"] == group]
        counts = [c["count"] if c["count"] is not None else "?" for c in mine]
        if len(set(counts)) > 1:
            say("links", "error", {"column": mine[-1]["name"]}, {"code": "unlink", "args": {"names": [c["name"] for c in mine]}}, columns=[c["name"] for c in mine], counts=counts)
    names = {c["name"] for c in cols}
    for e in (study.get("search") or {}).get("constraints") or []:
        _expression(say, e, {c["name"] for c in inputs}, "conditions", "condition_names", "error")
    _command(s, study, names, path, say)
    _goal(study, cols, say)
    size = s.next.batch                              # SWP-5: advice, never a stop (152 runs found more as 4 x 38 than as 1 x 152)
    if s.next.extra.get("run") in ("rounds", "runs", "converge") and size > BIG_ROUND:
        say("big_round", "info", {"field": "next.batch"}, rounds=4, size=-(-size // 4), n=size)
    rank = {x: i for i, x in enumerate(LEVELS)}
    return sorted(out, key=lambda x: rank[x["level"]])


def ready(checks: List[Dict[str, Any]]) -> bool:
    return not any(x["level"] == "error" for x in checks)


def counts(study: Dict[str, Any], path: str = "") -> Dict[str, Any]:
    """How many sets and runs the values typed make (None: a range with no step, or not readable yet)."""
    try:
        n = run_pool.of_study(studies.loads(json.dumps(study), os.path.abspath(path) if path else "")).count()
        return {"sets": n["sets"], "runs": n["runs"], "left": n["remaining"]}
    except (ValueError, KeyError, TypeError, OSError):
        return {"sets": None, "runs": None, "left": None}


def _values(study: Dict[str, Any], c: Dict[str, Any], say: Any) -> None:
    n, held, here = c["name"], c["role"] in ("hold", "assume"), {"column": c["name"]}
    if not c["text"]:
        if not held:
            say("no_values", "error", here, column=n)
        elif not se.has_runs(study):                       # (a table's scenarios, a round's: their values are there)
            say("not_sent", "warning", here, column=n)
        return
    if held:
        r: Dict[str, Any] = {"ask": None, "error": None}   # read when typed; kept as values
    else:
        r = values_reader.read(c["text"], words=c["role"] == "option" or c["asked"])
        if r["error"] and r["error"]["code"] in ("not_numbers", "units"):         # words (`soft, hard`): a parameter is searched over them too (SWP-1)
            as_words = values_reader.read(c["text"], words=True)
            if not as_words["error"] and not run_pool.mistyped(as_words["values"]):
                r = as_words
    if r["error"]:
        fix = {"code": "put_values", "args": {"column": n, "values": r["error"]["fix"]}} if r["error"]["fix"] else None
        say("values", "error", here, fix, column=n, why=r["error"]["text"], reading=r["error"]["code"], reading_args=r["error"]["args"])
    elif r["ask"]:
        # a range with no step: some ways of choosing sets sample it as it is; what runs *all* of it cannot
        fix = {"code": "choose_values", "args": {"column": n, "choices": r["ask"]["choices"]}}
        say("which_step", "error" if _lists(study) else "info", here, fix, column=n, **r["ask"]["args"])
    if c["asked"] and (c["count"] is None or c["count"] > 1):
        say("kind", "error", here, {"code": "choose_kind", "args": {"column": n, "choices": ["param", "hold"]}}, column=n)


def _lists(study: Dict[str, Any]) -> bool:
    """The next round takes sets from the list of all of them (a range with no step has none)."""
    if not study.get("history"):
        pick = (study.get("start") or {}).get("pick")
        return isinstance(pick, dict) and pick.get("how") != "spread"
    nx = study.get("next") or {}
    if nx.get("strategy") == "pool":
        return (nx.get("pick") or {}).get("how") != "spread"
    return False


def _expression(say: Any, expr: str, known: Any, field: str, code: str, level: str) -> None:
    try:
        lost = [x for x in se.names_in(expr) if x not in known and x not in ("pi", "e", "nan", "inf")]
    except se.EditError as e:
        say("condition", "error", {"field": field}, expr=expr, why=e.args_["why"])
        return
    if lost:
        say(code, level, {"field": field}, expr=formula.readable(expr), names=lost)


def _command(s: studies.Study, study: Dict[str, Any], names: Any, path: str, say: Any) -> None:
    here = {"field": "command"}
    submit = [str(a) for a in s.launcher.submit or []]
    if not submit:
        say("no_command", "error", here, {"code": "paste_command", "args": {}})
        return
    own = {k for t in s.tables for k in t.rename}                 # a renamed column: the program knows the old name
    held = {k for t in study.get("tables") or [] for k in t.get("only") or {}}        # one no longer varied, kept at a value
    app = set(launcher.RUN_BUILTINS) | (set(launcher.MC_BUILTINS) if montecarlo.settings(s) is not None else set())
    lost = [h for h in dict.fromkeys(h for a in submit for h in ph.names(a)) if h not in names | own | held | app]
    if lost:
        say("unknown_names", "error", here, {"code": "add_columns", "args": {"names": lost}}, names=lost)
    try:
        unsent = launcher.unsent_inputs(s)
    except (launcher.LauncherError, ph.PlaceholderError):
        unsent = []
    place = launcher.one_place(s)
    if place:
        fix = {"code": "put_words", "args": {"fixes": [{k: f[k] for k in ("at", "arg", "words", "put")} for f in place["fixes"]]}}
        say(place["code"], "error", here, fix, words=place["words"], put=place["put"])
    twice = launcher.round_twice(s)
    if twice:
        say("round_twice", "info", here, {"code": "put_words", "args": {"fixes": [{**twice, "put": twice["arg"]}]}}, words=twice["words"], put=twice["arg"])
    if unsent and not (place and place["code"] == "same_command"):
        say("unsent", "error", here, {"code": "put_words", "args": {"fixes": [{"at": len(submit), "arg": "{{param_pairs}}", "words": "", "put": "{{param_pairs}}"}]}}, columns=unsent)
    where = launcher.program_dir(s)
    if "{{program_dir}}" in launcher.results_settings(s)["dir"].replace(" ", "") and not where:
        say("no_program_folder", "error", {"field": "program_folder"}, {"code": "choose_folder", "args": {}})
        return
    p = launcher.program_file(s) if path else None
    if p and p["found"] is False:
        fix = {"code": "choose_folder", "args": {}}
        if p["folder_gone"] and not os.path.dirname(submit[0]):
            say("program_folder_gone", "error", {"field": "program_folder"}, fix, folder=p["folder_gone"], program=p["path"])
        else:
            say("program_not_found", "error", {"field": "program_folder"}, fix, program=p["path"])


def _goal(study: Dict[str, Any], cols: List[Dict[str, Any]], say: Any) -> None:
    t = study["tables"][0]
    outs = [c["name"] for c in cols if c["role"] == "output"]
    exprs = [str(c) for c in t.get("constraints") or []]
    if not se.goal_terms(study) or len(se.goal_terms(study)) == 1:
        exprs += [e for e in [(t.get("objective") or {}).get("expr") or ""] if e]
    if not outs:
        if not se.has_runs(study):
            say("no_outputs", "info", {"field": "outputs"}, {"code": "test_run", "args": {}})
    elif not exprs and not se.goal_terms(study):
        say("no_goal", "info", {"field": "goal"})
    # columns made in the table's own tools are not in the study's list: a name not known is worth a look, no more
    if outs:
        for e in exprs:
            _expression(say, e, {c["name"] for c in cols}, "goal", "goal_names", "warning")
