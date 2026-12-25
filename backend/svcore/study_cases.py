"""SX8: the guided examples of *Run from the app* - one PID example (examples/run_envelope), many cases.

Each case is the same model (`pid_run.py`, a step of an angle loop in wind - the stand-in for the user's program)
with one choice changed: how the runs are started, how their results come back, how the next round is chosen. A case
is written into a folder of its own, fresh, so it runs from round 1 with its defaults: the user only presses the
round's button and sees it work, then puts his own program where the case's checklist says.

Every case runs on any machine: the commands start the app's own Python (`{{study_cli}} wrap <script>`), never a
`python` of the user's, and every file a case needs is copied beside its study.
"""
from __future__ import annotations

import copy
import json
import os
import shutil
from typing import Any, Dict, List, Optional, Tuple

# the files of examples/run_envelope a case copies beside its study (the model, the wrapper, the merge, optimizers)
SCRIPTS = ["pid_run.py", "controller_run.py", "sweep_wrapper.py", "merge_example.py", "my_optimizer.py", "optuna_optimizer.py",
           "own_program.py"]

# a small round (8 sets x the 3 winds = 24 runs, under a second each) and a stop the example reaches by itself
_SMALL = {
    "start.pick": {"how": "spread", "n": 8},
    "next.batch": 8,
    "next.strategy": "pool",
    "next.pick": {"how": "spread", "n": 8},
    "next.stop": {"max_rounds": 2},                 # Run until: 2 more rounds after round 1
    "launcher.results.clean": "always",          # the example's own folder: emptied without asking
}

_PID_PARAMS = ("{\"run_id\": \"{{run_id}}\", \"Kp\": {{Kp}}, \"Ki\": {{Ki}}, \"Kd\": {{Kd}}, \"wind\": {{wind}}, "
               "\"out\": \"{{results_file}}\"}\n")
_WRAP = ["{{study_cli}}", "wrap", "{{study_dir}}/sweep_wrapper.py"]

# the design choices' example (controller_run.py): a tree two levels deep, each branch its own parameters
_TREE = {"column": "controller", "values": {
    "PID": {"params": ["kp", "kd"], "options": {"column": "filter_type", "values": {"A": {"params": ["fa"]}, "B": {"params": ["fb"]}}}},
    "LQR": {"params": ["q", "r"]}}}
_OPTIONS = {
    "name": "Try it: design choices", "options": _TREE,
    "tables": [{"id": "T1", "name": "Controllers in wind", "paths": ["next/round_*/collected_T1.csv"],
                "roles": {"wind": "scenario", "overshoot": "output", "settling_time": "output", "energy": "output",
                          "phase_margin": "output"},
                "constraints": ["overshoot < 5", "phase_margin > 45"], "objective": {"expr": "energy", "sense": "min"},
                "aggregate": "worst"}],
    "shared": [{"name": n} for n in ("controller", "filter_type", "kp", "kd", "fa", "fb", "q", "r")],
    "search": {"params": {"controller": {"text": "PID, LQR"}, "filter_type": {"text": "A, B"}, "kp": {"text": "1, 2"},
                          "kd": {"text": "6:2:16"}, "fa": {"text": "1, 2, 4"}, "fb": {"text": "1, 3"},
                          "q": {"text": "20:10:40"}, "r": {"text": "1, 2, 3"}}, "constraints": []},
    "start.pick": {"how": "spread", "n": 4},
    "launcher.submit": ["{{study_cli}}", "wrap", "{{study_dir}}/controller_run.py", "{{params_file}}"],
    "launcher.local_workers": 4,
    "launcher.params_template": ("{\"run_id\": \"{{run_id}}\", \"controller\": \"{{controller}}\", \"filter_type\": \"{{filter_type}}\", "
                                 "\"kp\": {{kp}}, \"kd\": {{kd}}, \"fa\": {{fa}}, \"fb\": {{fb}}, \"q\": {{q}}, \"r\": {{r}}, "
                                 "\"wind\": {{wind}}, \"out\": \"{{results_file}}\"}\n"),
    "launcher.results": {"dir": "{{round_dir}}/results", "pattern": "*.csv", "clean": "always"},
}

# case id -> (the base study in examples/run_envelope, its overrides by dotted path, the program its checklist shows,
# kind: "study" (run from the app) or "table" (a finished table, for I have results))
CASES: Dict[str, Dict[str, Any]] = {
    # how the runs are started
    "one_at_a_time": {"base": "pid.svstudy.json", "program": "pid_run.py", "set": {
        **_SMALL, "name": "Try it: one run at a time", "launcher.local_workers": 1}},
    "parallel": {"base": "pid.svstudy.json", "program": "pid_run.py", "set": {
        **_SMALL, "name": "Try it: runs in parallel", "launcher.local_workers": 4,
        "start.pick": {"how": "spread", "n": 20}, "next.batch": 20, "next.pick": {"how": "spread", "n": 20}}},
    "wrapper": {"base": "pid.svstudy.json", "program": "sweep_wrapper.py", "set": {
        **_SMALL, "name": "Try it: a wrapper gets the whole round",
        "launcher.submit": [*_WRAP, "--list", "{{params_files}}", "--sim", "{{study_dir}}/pid_run.py", "--workers", "3"],
        "launcher.submit_mode": "round", "launcher.run_as": "wrapper", "launcher.local_workers": None,
        "launcher.params_template": _PID_PARAMS,
        "launcher.results": {"dir": "{{round_dir}}/results", "pattern": "*.csv", "clean": "always"}}},
    "envelope_json": {"base": "pid_wrapper.svstudy.json", "program": "sweep_wrapper.py", "set": {
        **_SMALL, "name": "Try it: the round as one envelope.json", "launcher.results.clean": "always"}},
    # A6: a program with its own command line (-o -mc -seed -per -perdata name value ...): no parameters file; a seed
    # column (Monte Carlo) would go by -seed, so pairs_exclude already leaves it out of {{param_pairs}}
    "own_format": {"base": "own_format.svstudy.json", "program": "own_program.py", "set": {
        "launcher.local_workers": 3}},
    # SM-E10: a program in a bin folder, some of its values fields of an XML (../model/config.xml:distance); by_number:
    # the same, started as `program -sweep 7` with its arguments in bin/permutations/permutations.json
    "bin_xml": {"base": "bin_xml.svstudy.json", "program": "bin/program.py", "files": ["bin/program.py", "model/config.xml", "columns.csv"], "set": {
        "launcher.local_workers": 3}},
    "by_number": {"base": "bin_xml.svstudy.json", "program": "bin/program.py", "files": ["bin/program.py", "model/config.xml", "columns.csv"], "set": {
        "name": "Your own program by number: -sweep 7", "launcher.local_workers": 3, "launcher.by_number": {"flag": "-sweep"}}},
    # how the results come back
    "merge_program": {"base": "pid.svstudy.json", "program": "merge_example.py", "set": {
        **_SMALL, "name": "Try it: merged by a program of yours", "launcher.local_workers": 3,
        "launcher.merge": {"by": "command", "command": ["{{study_cli}}", "wrap", "{{study_dir}}/merge_example.py",
                                                        "{{results_dir}}", "{{out}}"]}}},
    "clean_ask": {"base": "pid.svstudy.json", "program": "pid_run.py", "set": {
        **_SMALL, "name": "Try it: the results folder emptied first", "launcher.local_workers": 3,
        "launcher.results": {"dir": "{{study_dir}}/results", "pattern": "statistics_*.csv", "clean": "ask"}}},   # one folder for every round
    "failing": {"base": "pid.svstudy.json", "program": "pid_run.py", "set": {
        **_SMALL, "name": "Try it: a run that fails", "launcher.local_workers": 3,
        "search.params.Kd.text": "14:2:18",
        "launcher.params_template": ("{\"run_id\": \"{{run_id}}\", \"Kp\": {{Kp}}, \"Ki\": {{Ki}}, \"Kd\": {{Kd}}, "
                                     "\"wind\": {{wind}}, \"out_dir\": \"{{results_dir}}\", \"fail_kd\": 18}\n"),
        "launcher.on_fail": {"retries": 0, "then": "continue"}}},
    # how the next round is chosen, and when the loop stops
    "next_pool": {"base": "pid.svstudy.json", "program": "pid_run.py", "set": {
        **_SMALL, "name": "Try it: the envelope's next part", "launcher.local_workers": 3}},
    "next_near": {"base": "pid.svstudy.json", "program": "pid_run.py", "set": {
        **_SMALL, "name": "Try it: near the best", "launcher.local_workers": 3, "next.strategy": "near",
        "next.stop": {"max_rounds": 4, "converge_rounds": 2}}},
    "next_genetic": {"base": "pid.svstudy.json", "program": "pid_run.py", "set": {
        **_SMALL, "name": "Try it: genetic", "launcher.local_workers": 3, "next.strategy": "genetic",
        "next.stop": {"max_rounds": 4, "target": 1.2}}},
    "next_optimizer": {"base": "pid.svstudy.json", "program": "my_optimizer.py", "set": {
        **_SMALL, "name": "Try it: my optimizer", "launcher.local_workers": 3, "next.strategy": "external",
        "next.external": {"command": ["{{study_cli}}", "wrap", "{{study_dir}}/my_optimizer.py", "{{state}}", "{{out}}"]}}},
    "next_manual": {"base": "pid.svstudy.json", "program": "pid_run.py", "set": {
        **_SMALL, "name": "Try it: a new envelope by hand", "launcher.local_workers": 3, "next.strategy": "manual",
        "next.manual": {"envelope": {"Kp": "2", "Kd": "12:1:15"}, "pick": {"how": "spread", "n": 8}},
        "next.stop": {"max_rounds": 1}}},
    # design choices
    "options": {"base": "pid.svstudy.json", "program": "controller_run.py", "set": {**_SMALL, **_OPTIONS}},
    "options_table": {"base": "pid.svstudy.json", "program": "controller_run.py", "kind": "table", "set": {}},
}

GROUPS = {"start": ["one_at_a_time", "parallel", "wrapper", "envelope_json", "own_format", "bin_xml", "by_number"],
          "results": ["merge_program", "clean_ask", "failing"],
          "next": ["next_pool", "next_near", "next_genetic", "next_optimizer", "next_manual"],
          "options": ["options", "options_table"]}


def examples_dir() -> str:
    """The examples folder: SV_EXAMPLES (the packages set it), else the one beside the code (every kind of install)."""
    from svcore.example_data import shipped_dir
    return shipped_dir()


def default_optimizer(study_dir: str) -> List[str]:
    """*My optimizer* with no command of the user's yet: the my_optimizer.py beside the study, else the bundled one -
    run by the app's own Python (`{{study_cli}} wrap`), so it works on any machine."""
    own = os.path.join(study_dir, "my_optimizer.py")
    script = own if os.path.isfile(own) else os.path.join(examples_dir(), "run_envelope", "my_optimizer.py")
    return ["{{study_cli}}", "wrap", os.path.abspath(script), "{{state}}", "{{out}}"]


def names() -> List[str]:
    return list(CASES)


def _set(d: Dict[str, Any], dotted: str, value: Any) -> None:
    keys = dotted.split(".")
    for k in keys[:-1]:
        if not isinstance(d.get(k), dict):
            d[k] = {}
        d = d[k]
    d[keys[-1]] = copy.deepcopy(value)


def study_of(case: str, src: str) -> Dict[str, Any]:
    """The case's study (a dict, as in the file): its base from `src` with the case's choices."""
    c = CASES[case]
    with open(os.path.join(src, c["base"]), encoding="utf-8") as f:
        d = json.load(f)
    for k, v in c["set"].items():
        _set(d, k, v)
    return d


def _study_file(case: str) -> str:
    return "controllers.svsweep" if CASES[case].get("kind", "study") == "table" else f"{case}.svstudy.json"


def worked_in(case: str, src: str, folder: str) -> bool:
    """Whether something was done in this copy of the example: a round, a changed study, or any other folder of the user's."""
    if not os.path.isdir(folder) or not os.listdir(folder):
        return False
    try:
        with open(os.path.join(folder, _study_file(case)), encoding="utf-8") as f:
            now = json.load(f)
    except (OSError, ValueError):
        return True
    return now != (_SWEEP if CASES[case].get("kind", "study") == "table" else study_of(case, src)) or os.path.isdir(os.path.join(folder, "next"))


def place(case: str, src: str, folder: str) -> Tuple[str, Optional[Dict[str, Any]]]:
    """Where the app opens the example: `folder` while nothing was done in it, else the next free one beside it (`next_near_2`) - an
    example never replaces work (L2). And the last copy that has rounds: {path, rounds}, or None."""
    n, at, kept = 1, folder, None
    while worked_in(case, src, at):
        path = os.path.join(at, _study_file(case))
        try:
            with open(path, encoding="utf-8") as f:
                rounds = len(json.load(f).get("history") or [])
        except (OSError, ValueError, AttributeError):
            rounds = 0
        if rounds:
            kept = {"path": os.path.abspath(path), "rounds": rounds}
        n += 1
        at = f"{folder}_{n}"
    return at, kept


def make(case: str, src: str, folder: str) -> Dict[str, Any]:
    """Write the case into `folder`, at round 1 - its study and the scripts. What was done there before is moved aside whole, to
    `<folder>_old_<date-time>`, never deleted (L2).
    Returns {case, path (the study), program (the script that stands for the user's), source (its text)}."""
    if case not in CASES:
        raise KeyError(f"No example '{case}'. The examples: {', '.join(CASES)}.")
    kind = CASES[case].get("kind", "study")
    d = study_of(case, src) if kind == "study" else {}
    if worked_in(case, src, folder):
        from svcore.launcher import old_name
        folder = os.path.abspath(folder)
        os.replace(folder, f"{folder}_{old_name()}")
    os.makedirs(folder, exist_ok=True)
    for name in SCRIPTS + CASES[case].get("files", []):
        os.makedirs(os.path.dirname(os.path.join(folder, name)), exist_ok=True)
        # the content only: a read-only install's mode would make the case unwritable (and undeletable on Windows)
        shutil.copyfile(os.path.join(src, name), os.path.join(folder, name))
    if kind == "table":
        _write_table(folder, os.path.join(folder, "controllers.csv"))
        path = os.path.join(folder, "controllers.svsweep")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(_SWEEP, f, indent=1)
            f.write("\n")
    else:
        path = os.path.join(folder, f"{case}.svstudy.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2)
            f.write("\n")
    program = os.path.join(folder, CASES[case]["program"])
    with open(program, encoding="utf-8") as f:
        source = f.read()
    return {"case": case, "kind": kind, "path": os.path.abspath(path), "program": os.path.abspath(program), "source": source}


# the table's question (roles, goal, limits) - and no design choices: the app finds the tree in the empty cells
_LIMITS = [{"column": "overshoot", "op": "<", "value": 5, "mode": "all"}, {"column": "phase_margin", "op": ">", "value": 45, "mode": "all"}]
_SWEEP = {
    "kind": "signalviewer-sweep", "version": 1, "path": "controllers.csv",
    "columns": [{"name": n, "role": r} for n, r in [
        ("controller", "param"), ("filter_type", "param"), ("kp", "param"), ("kd", "param"), ("fa", "param"), ("fb", "param"),
        ("q", "param"), ("r", "param"), ("wind", "hold"), ("overshoot", "output"), ("settling_time", "output"),
        ("energy", "output"), ("phase_margin", "output"), ("run_id", "id")]],
    "question": {"holdValues": {}, "goal": {"column": "energy", "direction": "min"}, "conditions": _LIMITS, "combine": "and",
                 "goals": [{"name": "1", "conditions": _LIMITS, "combine": "and",
                            "optimize": [{"column": "energy", "direction": "min", "weight": 1}]}]},
    "view": {"step": "columns"},
}


def _write_table(folder: str, path: str) -> None:
    """The design choices as a finished table (I have results): every branch's grid x the winds, run by
    controller_run.py - a parameter outside its branch an empty cell, for the app to recognise the tree by itself."""
    import importlib.util
    import itertools
    import sys
    sys.path.insert(0, folder)
    try:
        spec = importlib.util.spec_from_file_location("sv_controller_run", os.path.join(folder, "controller_run.py"))
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(folder)
    branches = [({"controller": "PID", "filter_type": "A"}, {"kp": [1, 2], "kd": [6, 10, 14], "fa": [1, 4]}),
                ({"controller": "PID", "filter_type": "B"}, {"kp": [1, 2], "kd": [6, 10, 14], "fb": [1, 3]}),
                ({"controller": "LQR"}, {"q": [20, 30, 40], "r": [1, 2, 3]})]
    rows: List[Dict[str, Any]] = []
    for fixed, grid in branches:
        for combo in itertools.product(*grid.values()):
            for wind in (0, 5, 10):
                p = {**fixed, **dict(zip(grid, combo)), "wind": wind, "run_id": f"r{len(rows) + 1:03d}"}
                rows.append(mod.row_of(p))
    mod.write(path, rows)
