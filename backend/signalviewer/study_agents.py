"""SX10: a study's choices set and read without the app - for AI agents and scripts (owner, 2026-12-13: "support for
AI agents: the API, the agents' skills, the MCP tools - for everything of this round").

    study set  STUDY [--space Kd="1:1:15, 18"] [--strategy genetic] [--run-on pc --workers 4] [--stop-rounds 3] ...
    study show STUDY [--json]          # the space, round 1, the next round, the run, the stop, the judge, the option
                                       # tree, its branches and each one's best, the rounds done and the best set

`set` changes the study file as the app's Columns / Next runs / Run settings do (the same fields, the same meaning -
frontend/src/sweeps/setup.ts setRun / setNext / setEnvelope / setResults / setMerge), keeping every other key; `show`
reads it back as one JSON document. Both are `signalviewer-cli study-set` / `study-show` too, and so MCP tools.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import sys
from typing import Any, Callable, Dict, List, Optional

EXIT_OK, EXIT_ERROR = 0, 1
JUDGES = ("worst", "mean", "median", "p90", "best")
STRATEGIES = ("pool", "left", "near", "genetic", "external", "manual")
PICKS = ("all", "first", "spread", "where")
STOPS = {"stop_rounds": "max_rounds", "stop_runs": "max_runs", "stop_converge": "converge_rounds",
         "stop_converge_pct": "converge_pct", "stop_target": "target", "stop_hours": "hours"}
WRAPPER_COMMAND = "{{study_cli}} wrap {{study_dir}}/sweep_wrapper.py --list {{params_files}} --workers 2"


def _err(msg: str) -> int:
    print(f"error: {msg}", file=sys.stderr)
    return EXIT_ERROR


def _split(text: str) -> List[str]:
    """A command line as its arguments (no shell): spaces split, quotes keep a part whole (setup.ts splitCommand)."""
    import shlex
    return shlex.split(text, posix=True)


def _pair(text: str, what: str) -> tuple:
    if "=" not in text:
        raise ValueError(f"{what} '{text}': write NAME=VALUE.")
    k, v = text.split("=", 1)
    return k.strip(), v.strip()


def _value(text: str) -> Any:
    """A --set value: JSON when it reads as JSON (numbers, true, null, lists, objects), else the text itself."""
    try:
        return json.loads(text)
    except ValueError:
        return text


# where a field has a flag of its own: named when --set is refused there (the longest prefix wins)
FLAGS = {"tables": "--column, --rename, --goal, --condition or --judge",
         "shared": "--column NAME=ROLE:VALUES", "search": "--column NAME=ROLE:VALUES, --only-where",
         "start.pick": "--start-pick, --start-n, --start-where", "start.scenarios": "--space NAME=VALUES",
         "start.ranges": "--scenario-range COLUMN=LO:HI", "next.strategy": "--strategy", "next.pick": "--pick, --n, --where",
         "next.batch": "--batch", "next.manual": "--hand, --hand-pick", "next.scenarios": "--scenarios, --scenario-values, --draws",
         "next.stop": "--stop-rounds, --stop-runs, --stop-converge, --stop-target, --stop-hours, --no-stop",
         "next.external": "--optimizer", "next.branches": "--drop-branch, --keep-branch", "next.branch_rule": "--branch-rule",
         "monte_carlo": "--mc, --mc-seeds, --mc-mode, --mc-statistic, --mc-adaptive", "options": "--options",
         "launcher.submit": "--command", "launcher.local_workers": "--workers", "launcher.run_as": "--run-on", "launcher.submit_mode": "--run-on",
         "launcher.results": "--results-dir, --pattern, --clean", "launcher.merge": "--merge-by, --merge-file, --merge-command"}


def _flag_for(dotted: str, near: str = "") -> str:
    """The flag that changes a field, for a refusal; "" when it has none."""
    for path in (near, dotted):
        keys = path.split(".")
        for n in range(len(keys), 0, -1):
            f = FLAGS.get(".".join(keys[:n]))
            if f:
                return f" Use {f}."
    return ""


def _set_path(d: Dict[str, Any], dotted: str, value: Any) -> None:
    from svcore.study_cases import _set
    at: Any = d
    keys = dotted.split(".")
    if not all(keys):
        raise ValueError(f"--set {dotted}: write a field by its path, e.g. next.genetic.population=40.")
    if keys[0] == "history":
        raise ValueError(f"--set {dotted}: the rounds are written by the app and study-loop only, never by hand.")
    for i, k in enumerate(keys):
        if isinstance(at, dict) and at.get(k) is None:
            break
        if not isinstance(at, dict):
            here = ".".join(keys[:i])
            raise ValueError(f"--set {dotted}: {here} is {'a list' if isinstance(at, list) else 'a value'}, not an object - a "
                             f"path cannot go into it." + (_flag_for(dotted) or f" Give the whole of it: --set {here}=..."))
        at = at[k]
    if value is None:                                   # null takes the key away
        keys = dotted.split(".")
        node: Dict[str, Any] = d
        for k in keys[:-1]:
            nxt = node.get(k)
            node = nxt if isinstance(nxt, dict) else {}
        node.pop(keys[-1], None)
        return
    _set(d, dotted, value)


def _pick(how: Optional[str], n: Optional[int], where: Optional[str]) -> Optional[Dict[str, Any]]:
    if how is None:
        return None
    p: Dict[str, Any] = {"how": how}
    if n is not None:
        p["n"] = int(n)
    if where:
        p["where"] = where
    if how in ("first", "spread") and "n" not in p:
        raise ValueError(f"A round that takes the {how} sets needs how many: --n (or --start-n).")
    if how == "where" and not where:
        raise ValueError("A round that takes where an expression holds needs it: --where (or --start-where).")
    return p


def _space(d: Dict[str, Any], name: str, text: str) -> str:
    """A column's values in the space (Columns), read and written as the page does it (study_edit.set_values)."""
    from svcore import run_pool, study_edit
    from svcore.sweep.options import tree_columns
    row = next((c for c in study_edit.columns(d) if c["name"] == name), None) if d.get("tables") else None
    owned = set().union(*tree_columns(d["options"])) if isinstance(d.get("options"), dict) else set()
    if row is None and name in owned:                # a choice, or its own parameter, named only in the tree so far
        d.setdefault("search", {}).setdefault("params", {})[name] = {}
        d.setdefault("shared", []).append({"name": name})
        row = {"role": "param"}
    if row is not None and row["role"] not in ("output", "ignore"):
        new = study_edit.set_values(d, name, text)
        d.clear()
        d.update(new)
        return "scenario" if row["role"] in ("hold", "assume") else "param"
    scen = ((d.get("start") or {}).get("scenarios") or {})
    tid = next((t for t, cols in scen.items() if isinstance(cols, dict) and name in cols), None)       # another table's
    if tid is None:
        known = sorted({c["name"] for c in study_edit.columns(d) if c["role"] not in ("output", "ignore")} if d.get("tables") else set())
        raise ValueError(f"'{name}' is neither a parameter nor a scenario of the study (they are: {', '.join(known)}).")
    scen[tid][name] = [int(v) if isinstance(v, float) and v.is_integer() else v for v in run_pool.parse_values(text)]
    return "scenario"


def _run(d: Dict[str, Any], where: Optional[str], workers: Optional[int], command: Optional[str]) -> None:
    """How the runs start (setup.ts setRun): pc - a pool here runs the command per run; wrapper - the command is a sweep
    wrapper here that gets the whole round; farm - the farm's launcher gets the round. Not said (only a new command):
    as the study runs now - a study per run with no pool of its own and no farm key is a pool here (A4), not a farm."""
    from svcore.launcher import FARM_KEYS
    lch = d.setdefault("launcher", {})
    if command is not None:
        lch["submit"] = _split(command)
    if where is None:
        where = "pc" if lch.get("local_workers") or workers else "wrapper" if lch.get("run_as") == "wrapper" else \
            "farm" if any(lch.get(k) for k in FARM_KEYS) else None
    if where in ("pc", "wrapper") and lch.get("submit_returns") == "done":
        lch.pop("submit_returns")                  # written only to say "a farm" (below): no longer one
    if where is None:                              # the default pool (A4) kept; only the command's mode follows it
        lch["submit_mode"] = "round" if any("{{params_files}}" in a for a in lch.get("submit") or []) else "run"
    elif where == "pc":
        if command is None and lch.get("run_as") == "wrapper":
            lch["submit"] = []
        # as the panel's setRun("pc"): runs at once only when given (else the study's own, else none written - the
        # default, cores - 1: launcher.default_workers); every farm key goes
        if workers is not None:
            if workers > 0:
                lch["local_workers"] = max(1, int(workers))
            else:
                lch.pop("local_workers", None)
        elif not lch.get("local_workers"):
            lch.pop("local_workers", None)
        lch["submit_mode"] = "run"
        lch.pop("run_as", None)
        for k in FARM_KEYS:
            lch.pop(k, None)
    elif where == "wrapper":
        if command is None and not any(x in a for a in lch.get("submit") or [] for x in ("{{params_files}}", "{{envelope}}")):
            lch["submit"] = _split(WRAPPER_COMMAND)
        lch["local_workers"] = None
        lch["submit_mode"] = "round"
        lch["run_as"] = "wrapper"
    else:
        lch["local_workers"] = None
        lch.pop("run_as", None)
        lch["submit_mode"] = "round" if any("{{params_files}}" in a for a in lch.get("submit") or []) else "run"
        if not any(lch.get(k) for k in FARM_KEYS):
            # a farm said in the file: without a farm key a study run per run would be a pool on this PC (A4) - "done"
            # is today's farm (the round ends when the submit commands return, sent one after another)
            lch["submit_returns"] = "done"


def _scenarios(d: Dict[str, Any], nx: Dict[str, Any], a: argparse.Namespace) -> List[str]:
    """SC: how each proposed set meets the scenarios (next.scenarios) and a continuous scenario's range (start.ranges)."""
    from svcore import scenarios
    said: List[str] = []
    tid = ((d.get("tables") or [{}])[0] or {}).get("id") or "T1"
    for item in a.scenario_range or []:
        k, v = _pair(item, "--scenario-range")
        rng = d.setdefault("start", {}).setdefault("ranges", {}).setdefault(tid, {})
        if not v.strip():
            rng.pop(k, None)
            said.append(f"{k}: no longer a continuous scenario")
            continue
        lo, sep, hi = v.partition(":")
        try:
            rng[k] = [float(lo), float(hi)]
        except ValueError:
            raise ValueError(f"--scenario-range {item}: write COLUMN=LO:HI, e.g. gust=0:12") from None
        d.setdefault("tables", [{}])[0].setdefault("roles", {})[k] = "scenario"
        said.append(f"{k}: a continuous scenario {lo} .. {hi} (common draws per set)")
    sc = dict(nx.get("scenarios") or {})
    mode = a.scenarios or ("chosen" if a.scenario_values else None)
    if mode:
        sc["mode"] = mode
        said.append({"all": "every scenario for each proposed set", "sample": "one scenario per proposed set (sampled)",
                     "chosen": "the chosen scenarios for each proposed set"}[mode])
    if a.scenario_values:
        sc["chosen"] = scenarios.parse_chosen(a.scenario_values, tid)
        said.append(f"scenarios chosen: {sc['chosen'][tid] if sc['chosen'] else 'all'}")
    if a.draws is not None:
        sc["draws"] = max(1, int(a.draws))
        said.append(f"{sc['draws']} common draws of each continuous scenario per set")
    if sc:
        nx["scenarios"] = sc
    return said


def _monte_carlo(d: Dict[str, Any], a: argparse.Namespace) -> List[str]:
    """MC: the study's Monte Carlo block (svcore/montecarlo.py) - --mc COUNT (0: off), the seeds, the mode, the
    statistic, the adaptive leaders."""
    said: List[str] = []
    if all(getattr(a, k, None) is None for k in ("mc", "mc_seeds", "mc_mode", "mc_statistic", "mc_adaptive")):
        return said
    mc = dict(d.get("monte_carlo") or {})
    if a.mc is not None:
        if a.mc <= 0:
            d.pop("monte_carlo", None)
            return ["Monte Carlo off"]
        mc["count"] = int(a.mc)
        mc.pop("enabled", None)
    if a.mc_seeds is not None:
        if a.mc_seeds.strip():
            mc["seeds"] = a.mc_seeds.strip()
        else:
            mc.pop("seeds", None)
    if a.mc_mode:
        mc["mode"] = a.mc_mode
    if a.mc_statistic:
        mc["statistic"] = a.mc_statistic
    if a.mc_adaptive is not None:
        if not a.mc_adaptive.strip():
            mc.pop("adaptive", None)
        else:
            top, _, up = a.mc_adaptive.partition(",")
            try:
                mc["adaptive"] = {"top": int(top), "up_to": int(up)} if up.strip() else {"top": int(top)}
            except ValueError:
                raise ValueError(f"--mc-adaptive {a.mc_adaptive}: write TOP,UP_TO, e.g. 5,100") from None
    d["monte_carlo"] = mc
    from svcore import montecarlo
    st = montecarlo.from_block(mc)
    if st is not None:
        said += [f"warning: {w}" for w in montecarlo.warnings(st)]
        said.append(f"Monte Carlo: {st.count} samples per set ({st.mode}, seeds {st.seeds[0]}..{st.seeds[-1]}), each set judged "
                    f"by the {st.statistic} of its samples in a scenario" + (f"; more samples for the best {st.adaptive.top} "
                                                                           f"up to {st.adaptive.up_to}" if st.adaptive else ""))
    return said


def apply(d: Dict[str, Any], a: argparse.Namespace) -> List[str]:
    """The study (as in the file) changed as the flags say; returns what was changed, in words."""
    said: List[str] = []
    from svcore import study as studies
    from svcore import study_edit
    from .study_build import edits_of
    edits, words = edits_of(a, d)               # the columns and the goal, by the functions the page's editor calls
    if edits:
        from svcore import loop
        path = getattr(_options, "path", "")
        edits, made = loop.with_results(d, path, edits)      # J4: a result that came back with the rounds can be aimed at
        said += [f"{n} added (a result of the rounds)" for n in made]
        try:
            new = study_edit.apply(d, edits)
        except study_edit.EditError as e:
            more = loop.round_results(studies.loads(json.dumps(d), path)) if e.code == "no_column" else []
            raise ValueError(f"{e}" + (f" The rounds also brought: {', '.join(more)}." if more else "")) from None
        d.clear()
        d.update(new)
        said += words
    if a.options is not None:                   # first: an option column and its own parameters are in the space
        said.append(_options(d, a.options))
    for item in a.space or []:
        k, v = _pair(item, "--space")
        said.append(f"{k}: {_space(d, k, v)} values '{v}'")
    st = d.setdefault("start", {})
    sp = _pick(a.start_pick, a.start_n, a.start_where)
    if sp is not None:
        st["pick"] = sp
        said.append(f"round 1 takes {sp}")
    nx = d.setdefault("next", {})
    if a.strategy:
        from svcore import typed_left
        typed_left.choose(nx, a.strategy)
        said.append(f"the next round chosen by {a.strategy}")
    np_ = _pick(a.pick, a.n, a.where)
    if np_ is not None:
        nx["pick"] = np_
        said.append(f"the envelope's next part takes {np_}")
    if a.batch:
        nx["batch"] = int(a.batch)
        said.append(f"a round proposes {a.batch} sets")
    said += _scenarios(d, nx, a)
    said += _monte_carlo(d, a)
    for item in a.hand or []:
        k, v = _pair(item, "--hand")
        env = nx.setdefault("manual", {}).setdefault("envelope", {})
        if v:
            env[k] = v
        else:
            env.pop(k, None)
        said.append(f"by hand: {k} '{v}'")
    hp = _pick(a.hand_pick, a.n, a.where)
    if hp is not None:
        m = nx.setdefault("manual", {})
        if hp["how"] == "all":
            m.pop("pick", None)
        else:
            m["pick"] = hp
        said.append(f"the round by hand takes {hp}")
    if a.optimizer is not None:
        ext = nx.setdefault("external", {})
        if a.optimizer.strip():
            ext["command"] = _split(a.optimizer)
        else:
            ext.pop("command", None)          # the example optimizer, run by the app itself
        said.append("my optimizer's command")
    stop = dict(nx.get("stop") or {})
    if a.no_stop:
        stop = {}
    for flag, key in STOPS.items():
        v = getattr(a, flag)
        if v is not None:
            if key != "target" and not v > 0:
                stop.pop(key, None)
            else:
                stop[key] = v
            if key == "target":
                stop.pop("target_goal", None)      # MS-1: set again - the next round ties it to the goal of then
    if stop:
        nx["stop"] = stop
    elif "stop" in nx and (a.no_stop or any(getattr(a, f) is not None for f in STOPS)):
        nx.pop("stop")
    if a.no_stop or any(getattr(a, f) is not None for f in STOPS):
        said.append(f"stop: {stop or 'the best unchanged for two rounds'}")
    br = dict(nx.get("branches") or {})
    for lab in a.drop_branch or []:
        br[lab] = {"stopped": True}
    for lab in a.keep_branch or []:
        br.pop(lab, None)
    if a.drop_branch or a.keep_branch:
        if br:
            nx["branches"] = br
        else:
            nx.pop("branches", None)
        said.append(f"branches stopped: {', '.join(br) or 'none'}")
    if a.branch_rule is not None:
        if a.branch_rule.strip():
            pct, _, rounds = a.branch_rule.partition(",")
            nx["branch_rule"] = {"pct": float(pct), "rounds": int(rounds or 2)}
        else:
            nx.pop("branch_rule", None)
        said.append(f"branch rule: {nx.get('branch_rule')}")
    if a.run_on or a.workers or a.command is not None:
        _run(d, a.run_on, a.workers, a.command)
        said.append(f"runs: {a.run_on or 'as before'}" + (f", {a.workers} at once" if a.workers else ""))
    res = d.setdefault("launcher", {}).setdefault("results", {})
    if a.results_dir is not None:
        if a.results_dir.strip():
            res["dir"] = a.results_dir.strip()
            res.setdefault("pattern", "*.csv")
            res.setdefault("clean", "ask")
        else:
            res.pop("dir", None)
        said.append(f"results read from {a.results_dir or 'the results glob'}")
    if a.pattern:
        res["pattern"] = a.pattern
    if a.clean:
        res["clean"] = a.clean
        said.append(f"results folder emptied first: {a.clean}")
    if a.merge_by:
        lch = d["launcher"]
        if a.merge_by == "app":
            lch.pop("merge", None)
        else:
            m = dict(lch.get("merge") or {}, by=a.merge_by)
            if a.merge_by == "file":
                m["file"] = a.merge_file or m.get("file") or "{{round_dir}}/sweep.csv"
            else:
                m["command"] = _split(a.merge_command) if a.merge_command else (
                    m.get("command") or ["python", "merge.py", "{{results_dir}}", "{{out}}"])
            lch["merge"] = m
        said.append(f"results merged by {a.merge_by}")
    if a.judge:
        for t in d.get("tables") or []:
            t["aggregate"] = a.judge
        said.append(f"each set judged by its {a.judge} over the scenarios")
    for item in a.set or []:
        k, v = _pair(item, "--set")
        _set_path(d, k, _value(v))
        said.append(f"{k} = {v}")
    for k in ("start", "next"):
        if d.get(k) == {}:
            d.pop(k)
    return said


def _options(d: Dict[str, Any], how: str) -> str:
    """The study's design choices: a tree from a JSON file, recognised in its tables (auto), or none."""
    if how in ("", "none"):
        d.pop("options", None)
        return "no design choices"
    if how == "auto":
        from svcore import study as studies
        from svcore.sweep.options import recognise
        from svcore.sweeps_common import load_tables
        s = studies.from_dict(studies.Study, copy.deepcopy(d))
        s.path = getattr(_options, "path", "")
        td = load_tables(s)[0]
        tree = recognise(td.df, {c: ("param" if c in td.shared else r) for c, r in td.roles.items()})
        if tree is None:
            raise ValueError("No design choices were found in the study's table: no column is empty exactly where "
                             "another has certain values. Write the tree in a JSON file and give it: --options tree.json")
    else:
        with open(how, encoding="utf-8") as f:
            tree = json.load(f)
        if not isinstance(tree, dict) or not tree.get("column") or not isinstance(tree.get("values"), dict):
            raise ValueError(f"{how}: a tree is {{\"column\": ..., \"values\": {{value: {{\"params\": [...], "
                             "\"options\": {...}}}}} (svcore/sweep/options.py).")
    d["options"] = tree
    from svcore.sweep.options import leaves, path_label
    return "design choices: " + "; ".join(path_label(p) for p in leaves(tree))


def _refuse_unfit(before: Dict[str, Any], after: Dict[str, Any]) -> None:
    """E3: the whole changed study against the schema - nothing is written when the change brought something that does
    not fit (a typo in a path, a text where a number goes)."""
    import re
    from svcore.study_check import problems_of_change
    bad = problems_of_change(before, after)
    if bad:
        said = []
        for where, what in bad[:5]:
            near = re.search(r"did you mean ([\w.]+)\?", what)
            said.append(f"{where} {what}.{_flag_for(where, near.group(1) if near else '')}")
        raise ValueError(" ".join(said) + (f" (and {len(bad) - 5} more)" if len(bad) > 5 else ""))


def change_file(path: str, f: Callable[[Dict[str, Any]], Dict[str, Any]]) -> Dict[str, Any]:
    """A study file changed by `f` (its dict -> the changed one), checked whole, written; E2: with no other save in between
    (the app may have the study open). What cannot be done raises, and the file stays byte for byte."""
    from svcore import study as studies
    from svcore import study_lock
    from svcore.atomic import atomic_write
    with study_lock.writing(os.path.abspath(path)):
        with open(path, encoding="utf-8") as fh:
            before = studies.parse(fh.read(), path)
        d = studies.portable(f(copy.deepcopy(before)), path, before)
        if d != before:
            _refuse_unfit(before, d)
            text = json.dumps(d, indent=2, ensure_ascii=False) + "\n"
            studies.loads(text, os.path.abspath(path))    # still a study the app and the loop read
            atomic_write(path, text)
    return d


def cmd_set(a: argparse.Namespace) -> int:
    said: List[str] = []

    def change(d: Dict[str, Any]) -> Dict[str, Any]:
        said.extend(apply(d, a))
        return d
    _options.path = os.path.abspath(a.study)                # type: ignore[attr-defined]
    try:
        d = change_file(a.study, change)
    except (OSError, ValueError, KeyError) as e:
        return _err(f"The study '{a.study}' was not changed: {e}")
    except Exception as e:                               # a table that cannot be read for --options auto
        return _err(f"The study '{a.study}' was not changed: {e}")
    if a.json:
        from .study_build import state_of
        print(json.dumps({"study": os.path.abspath(a.study), "changed": said, **state_of(d, os.path.abspath(a.study)), "show": show(a.study)},
                         ensure_ascii=False, default=float))
    else:
        print("\n".join(said) if said else "Nothing to change: give a flag (study set --help).")
    return EXIT_OK


# ------------------------------------------------------------------ show

def _best(s) -> Optional[Dict[str, Any]]:
    from svcore.sweeps_common import StudyError, rank
    try:
        r = rank(s)
    except (StudyError, OSError, ValueError):
        return None
    b = next((x for x in r["rows"] if x["feasible"]), None)
    out: Dict[str, Any] = {"values": b["values"], "score": b["score"], "held": r["counts"]["feasible"], "of": r["counts"]["values"]} if b else \
        {"values": None, "score": None, "held": 0, "of": r["counts"]["values"]}
    if r.get("monteCarlo") is not None:              # MC: the best's interval and the best against the runner-up
        out["interval"] = (b or {}).get("mc")
        out["compare"] = r["monteCarlo"].get("compare")
    if r.get("computed_on"):                         # E4: what the star stands on, as the page says it
        out["computed_on"], out["warnings"] = r["computed_on"], r.get("warnings") or []
    return out


def _concluded(s: Any) -> Optional[Dict[str, Any]]:
    """The page's conclusion of the rounds; None: no results to read yet."""
    from svcore.sweep.from_study import conclusion_of_study
    from svcore.sweeps_common import StudyError
    try:
        return conclusion_of_study(s)
    except (StudyError, OSError, ValueError):
        return None


def show(path: str) -> Dict[str, Any]:
    """The study as an agent reads it: the space, round 1, the next round, the run, the stop, the judge, the option tree
    and its branches (each one's best), the rounds done, the loop's points and the best set."""
    from svcore import branches, loop, run_pool
    from svcore import launcher as L
    from svcore import study as studies
    from svcore.objective import label as goal_label
    from svcore.objective import terms as goal_terms
    from svcore.objective import whole_front
    from svcore.sweep.headline import before
    from svcore.sweep.options import path_label
    loop.settle(path)                          # U1: a round whose runner is gone is stopped, the moment it is asked about
    s = studies.load(path)
    lch = s.launcher
    ns = loop.next_settings(s)
    space = {n: (p.extra.get("text") or (f"{p.min}:{p.max}" if p.min is not None else p.values)) for n, p in s.search.params.items()}
    plan = s.start_plan()
    try:
        pool = run_pool.summary(s, 0, None)
        pool_counts = {k: pool.get(k) for k in ("sets", "combos", "runs", "remaining", "estimated")}
    except Exception as e:                               # a space that cannot be counted: said, not a failure
        pool_counts = {"error": str(e)}
    from svcore import counted
    only = counted.written(s)
    tree = branches.tree(s)
    best, concluded = _best(s), _concluded(s)
    out: Dict[str, Any] = {
        "study": os.path.abspath(path), "name": s.name,
        "space": {"params": space, "scenarios": plan.scenarios if plan else {}, "pool": pool_counts},
        "round1": {"pick": (plan.extra.get("pick") if plan else None), "grid": plan.grid if plan else None},
        "next": {"strategy": ns["strategy"], "pick": ns["pick"], "manual": ns["manual"] or None,
                 "optimizer": ns["external"].get("command") or "the example optimizer (my_optimizer.py, run by the app)",
                 "genetic": s.next.extra.get("genetic"), "batch": s.next.batch,
                 "scenarios": _scenario_show(s)},
        "stop": ns["stop"] or {"converged": "the best unchanged for two rounds (no next.stop)"},
        "run": {"on": "pc" if L.workers(s) else "wrapper" if lch.run_as == "wrapper" else "farm",
                "workers": L.workers(s), "workers_default": L.default_workers(s) is not None, "command": list(lch.submit), "mode": lch.submit_mode,
                "results": {k: v for k, v in lch.results.extra.items() if k in ("dir", "pattern", "clean")} or {"glob": lch.results.glob},
                "merge": lch.extra.get("merge") or {"by": "app"}},
        "judge": {t.id: t.aggregate for t in s.tables},
        "monte_carlo": _mc_show(s),
        "goal": {t.id: {"expr": t.objective.expr, "sense": t.objective.sense, "constraints": t.constraints,
                         **({"label": goal_label(t.objective), "terms": goal_terms(t.objective), "best": "front" if whole_front(t.objective) else "one"} if goal_terms(t.objective) else {})} for t in s.tables},
        "rounds": [{"round": r.round, "runs": len(r.proposals), "strategy": r.extra.get("strategy"),
                    "states": {st: sum(1 for p in r.proposals if p.state == st) for st in {p.state for p in r.proposals}},
                    **({"written": True} if r.round in only else {})}               # (its files are there, nobody sent it)
                   for r in s.history],
        "points": loop.counted_points(s),
        "best": best, "conclusion": concluded, "head": before(s) if not s.history else (concluded or {}).get("head"),
        "computed_on": (best or {}).get("computed_on"), "warnings": (best or {}).get("warnings") or [],
        "interrupted": loop.interrupted(s),
    }
    if s.history:
        # MS-1: what changed in the middle of the rounds - the goal (since which round, what it was), a stop target
        # typed for another goal, inputs added / removed, outputs with no value in some rounds, inputs not sent
        since, goal_was = loop.goal_since(s, out["points"])
        ignored = loop.target_of(s)[1]
        mid = {**{k: v for k, v in loop.changes(s).items() if v},
               **({"goal_changed_after_round": since, "goal_was": goal_was} if since is not None else {}),
               **({"target_ignored": f"the stop target was set for: {ignored}"} if ignored else {})}
        if mid:
            out["mid_study"] = mid
    if tree is not None:
        per = []
        for p in branches.all_branches(s):
            lab = path_label(p)
            per.append({"branch": lab, "stopped": branches.stopped(s, lab), "best": _best(branches.view(s, p))})
        out["options"] = {"tree": tree, "branches": per, "rule": s.next.extra.get("branch_rule")}
    return out


def cmd_show(a: argparse.Namespace) -> int:
    try:
        d = show(a.study)
    except (OSError, ValueError) as e:
        return _err(f"The study '{a.study}' could not be read: {e}")
    if a.json:
        print(json.dumps(d, ensure_ascii=False, default=float))
        return EXIT_OK
    print(f"{d['name'] or d['study']}")
    print("  space: " + "; ".join(f"{k} {v}" for k, v in d["space"]["params"].items())
          + "".join(f"; {c} {v}" for t in d["space"]["scenarios"].values() for c, v in t.items()))
    pc = d["space"]["pool"]
    if pc.get("sets") is not None:
        print(f"  {pc['sets']:,} combinations x {pc['combos']} scenarios = {pc['runs']:,} runs; {pc['remaining']:,} not proposed yet")
    print(f"  round 1: {d['round1']['pick'] or {'grid': d['round1']['grid']}}; next: {d['next']['strategy']}"
          + (f" {d['next']['pick']}" if d['next']['pick'] else "") + f"; stop: {d['stop']}")
    sc = d["next"]["scenarios"]
    print(f"  scenarios: {sc['mode']}" + (f" {sc['chosen']}" if sc["chosen"] else "")
          + (f" - {sc['runs_per_set']} runs per set" if sc["runs_per_set"] else ""))
    r = d["run"]
    print(f"  runs on {r['on']}" + (f", {r['workers']} at once" if r["workers"] else "") + f": {' '.join(r['command'])}")
    print(f"  judged by: {', '.join(f'{k} {v}' for k, v in d['judge'].items())}; {sum(not x.get('written') for x in d['rounds'])} round(s) done"
          + "".join(f"; round {x['round']} is written, not sent (runs: {x['runs']})" for x in d['rounds'] if x.get('written')))
    cut = d.get("interrupted")
    if cut:
        why = {"closed": "the app was closed", "disk_full": "the disk was full", "not_started": f"it could not be started ({cut.get('said', '')})"}.get(cut["why"], "it was stopped")
        print(f"  round {cut['round']} is not whole ({why}): {cut['back']} of {cut['sent']} came back; "
              f"study-loop --yes goes on with the missing {cut['left']}")
    m = d.get("monte_carlo")
    if m:
        print(f"  Monte Carlo: {m['count']} samples per combination ({m['mode']}), judged by the {m['statistic']} of its samples "
              f"in each scenario" + (f"; more samples for the best {m['adaptive']['top']} up to {m['adaptive']['up_to']}"
                                     if m.get("adaptive") else ""))
        for w in m.get("warnings") or []:
            print(f"  warning: {w}")
    for k, v in (d.get("mid_study") or {}).items():
        print(f"  changed in the middle - {k.replace('_', ' ')}: {v}")
    b = d["best"]
    from svcore import counted
    for line in counted.said(b or {}):
        print("  " + line)
    if b and b["values"]:
        print(f"  best: {', '.join(f'{k}={v}' for k, v in b['values'].items())} (score {b['score']:.4g}; {b['held']} of {b['of']} meet the limits)")
        iv = b.get("interval")
        if iv and iv.get("ci_low") is not None:
            print(f"    95 % interval {iv['ci_low']:.4g} .. {iv['ci_high']:.4g} ({iv['n']} samples)")
        if m and "compare" in b:
            from svcore.montecarlo import verdict_text
            print(f"    {verdict_text(b['compare'], m['statistic'])}")
    from svcore.sweep.conclusion import lines_of
    for line in lines_of(d["conclusion"]) if d["conclusion"] else [d["head"]["title"]["text"]] if d["head"] else []:
        print("  " + line)
    for x in (d.get("options") or {}).get("branches", []):
        bb = x["best"] or {}
        print(f"  branch {x['branch']}{' (stopped)' if x['stopped'] else ''}: "
              + (f"best {bb['values']} score {bb['score']:.4g}" if bb.get("values") else "none meets the limits yet"))
    return EXIT_OK


def _mc_show(s: Any) -> Optional[Dict[str, Any]]:
    """MC: the study's Monte Carlo as resolved (None: off)."""
    from svcore import montecarlo
    return montecarlo.describe(montecarlo.settings(s))


def _scenario_show(s: Any) -> Dict[str, Any]:
    """SC: how each proposed set meets the scenarios, and what one set costs in runs."""
    from svcore import scenarios
    from svcore.sweeps_common import StudyError
    st = scenarios.settings(s)
    try:
        per = scenarios.per_point(s)
    except (StudyError, ValueError):
        per = None
    return {"mode": st.mode, "chosen": st.chosen or None, "draws": st.draws, "runs_per_set": per}


def add_agent_commands(sub, prefix: str, commands: Dict[str, Callable[[argparse.Namespace], int]]) -> None:
    commands.update({"set": cmd_set, "show": cmd_show})
    p = sub.add_parser(prefix + "set", help="change a study's choices as the app does: the space, round 1, how the next "
                       "round is chosen, how runs start, the stop, the judge, the design choices (then study-loop)",
                       description="Every flag is optional; what is not given is not changed.")
    p.set_defaults(fn=cmd_set)
    p.add_argument("study", help="the .svstudy.json file")
    from .study_build import add_build_commands, add_column_flags
    add_column_flags(p)
    p.add_argument("--space", action="append", metavar="NAME=VALUES", help="a column's values in the space (Columns): "
                   "a parameter's envelope as typed (Kd=\"1:1:15, 18\", Ki=0.5:2 continuous) or a scenario's values (wind=0,5,10)")
    p.add_argument("--start-pick", choices=PICKS, help="what round 1 takes from the space")
    p.add_argument("--start-n", type=int, help="round 1: how many sets (first, spread)")
    p.add_argument("--start-where", help="round 1: where this expression over the inputs holds")
    p.add_argument("--strategy", choices=STRATEGIES, help="how each next round is chosen: pool (the envelope's next "
                   "part), near (the best), genetic, external (my optimizer), manual (a new envelope by hand: --hand)")
    p.add_argument("--pick", choices=PICKS, help="pool: what each next round takes from the envelope")
    p.add_argument("--n", type=int, help="pool: how many sets a round takes")
    p.add_argument("--where", help="pool: take where this expression holds")
    p.add_argument("--batch", type=int, help="near / genetic: how many sets a round proposes")
    p.add_argument("--scenarios", choices=("all", "sample", "chosen"), help="how each proposed set meets the scenarios: "
                   "all (every scenario for each set - the default), sample (one per set, balanced), chosen "
                   "(--scenario-values)")
    p.add_argument("--scenario-values", action="append", metavar="COLUMN=VALUES", help="chosen: the values of a scenario "
                   "each proposed set runs (wind=0,10); the columns not named run every value")
    p.add_argument("--draws", type=int, help="a continuous scenario: how many draws per set (the same for every set)")
    p.add_argument("--scenario-range", action="append", metavar="COLUMN=LO:HI", help="a continuous scenario (no list "
                   "of values): its range, drawn --draws times per set; empty: no longer continuous")
    p.add_argument("--mc", type=int, metavar="COUNT", help="Monte Carlo: samples per set (each set judged over them; "
                   "the same seeds for every set); 0: off")
    p.add_argument("--mc-seeds", metavar="VALUES", help="Monte Carlo: the seeds (1:20, or 3,7,11); empty: 1..COUNT")
    p.add_argument("--mc-mode", choices=("per_run", "inside"), help="Monte Carlo: per_run (one run per seed - {{seed}}) "
                   "or inside (one run per set and scenario; the program writes a row per sample - {{mc_count}})")
    p.add_argument("--mc-statistic", choices=("mean", "median", "p90", "worst"), help="Monte Carlo: how a set's samples "
                   "in one scenario are judged (default mean); then --judge across the scenarios")
    p.add_argument("--mc-adaptive", metavar="TOP,UP_TO", help="Monte Carlo: while the best and the runner-up cannot be "
                   "told apart, more seeds for the best TOP sets, up to UP_TO per set; empty: off")
    p.add_argument("--hand", action="append", metavar="NAME=VALUES", help="manual: a parameter's envelope for the next "
                   "round by hand (narrower, or values between the space's); empty: as in the space")
    p.add_argument("--hand-pick", choices=PICKS, help="manual: what the round takes from the hand envelope (--n, --where)")
    p.add_argument("--optimizer", help="external: my optimizer's command ({{state}} {{out}}); empty: the example optimizer")
    p.add_argument("--stop-rounds", type=int, help="stop after this many rounds (0: no such rule)")
    p.add_argument("--stop-runs", type=int, help="stop when this many runs are done")
    p.add_argument("--stop-converge", type=int, help="stop when the best did not improve over this many rounds")
    p.add_argument("--stop-converge-pct", type=float, help="... by more than this %% (with --stop-converge)")
    p.add_argument("--stop-target", type=float, help="stop when the goal reaches this value with every limit met")
    p.add_argument("--stop-hours", type=float, help="stop after this many hours")
    p.add_argument("--no-stop", action="store_true", help="no stop rules (the best unchanged for two rounds)")
    p.add_argument("--run-on", choices=("pc", "wrapper", "farm"), help="pc: the command per run, here (--workers at "
                   "once); wrapper: one command gets the whole round; farm: the launcher command gets the round")
    p.add_argument("--workers", type=int, help="pc: how many runs at once (1: one at a time; not given: the study's own, "
                   "else the default - the cores - 1; 0: back to the default)")
    p.add_argument("--command", help="the run command ({{params_file}} {{results_dir}} {{study_cli}} {{study_dir}} {{run_index}} "
                   "{{param_pairs}} {{param_count}} {{<column>}}...)")
    p.add_argument("--results-dir", help="the folder the runs write their results to ({{round_dir}}/results)")
    p.add_argument("--pattern", help="the results files in it (default *.csv)")
    p.add_argument("--clean", choices=("always", "ask", "never"), help="empty the results folder before a round")
    p.add_argument("--merge-by", choices=("app", "file", "command"), help="who makes the round's table: the app, the "
                   "wrapper's one file (--merge-file), or a merge program (--merge-command)")
    p.add_argument("--merge-file", help="file: the table the wrapper writes ({{round_dir}}/sweep.csv)")
    p.add_argument("--merge-command", help="command: the merge program ({{results_dir}} {{out}})")
    p.add_argument("--judge", choices=JUDGES, help="each set judged by its worst case over the scenarios (default), "
                   "mean, median, p90 or best")
    p.add_argument("--options", help="the design choices: a tree in a JSON file, auto (recognised in the study's "
                   "table), or none")
    p.add_argument("--drop-branch", action="append", metavar="LABEL", help="stop a branch (controller=LQR)")
    p.add_argument("--keep-branch", action="append", metavar="LABEL", help="start a stopped branch again")
    p.add_argument("--branch-rule", metavar="PCT,ROUNDS", help="stop a branch whose best is worse than the best "
                   "branch's by more than PCT %% for ROUNDS rounds; empty: no rule")
    p.add_argument("--set", action="append", metavar="PATH=JSON", help="any field by its path in the file "
                   "(next.genetic.population=40; null takes it away)")
    p.add_argument("--json", action="store_true", help="print JSON: what changed and the study as study show reads it")
    add_build_commands(sub, prefix, commands)
    p = sub.add_parser(prefix + "show", help="a study as one JSON document: the space, round 1, the next round, the run, "
                       "the stop, the judge, the design choices and each branch's best, the rounds and the best set")
    p.set_defaults(fn=cmd_show)
    p.add_argument("study", help="the .svstudy.json file")
    p.add_argument("--json", action="store_true", help="print JSON (the API's shape) instead of text")
