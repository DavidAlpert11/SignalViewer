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
from typing import Any, Dict, List

# the files of examples/run_envelope a case copies beside its study (the model, the wrapper, the merge, optimizers)
SCRIPTS = ["pid_run.py", "sweep_wrapper.py", "merge_example.py", "my_optimizer.py", "optuna_optimizer.py"]

# a small round (8 sets x the 3 winds = 24 runs, under a second each) and a stop the example reaches by itself
_SMALL = {
    "start.pick": {"how": "spread", "n": 8},
    "next.batch": 8,
    "next.strategy": "pool",
    "next.pick": {"how": "spread", "n": 8},
    "next.stop": {"max_rounds": 2},                 # Run until: 2 more rounds after round 1
    "launcher.results.clean": "always",          # the example's own folder: emptied without asking
}

# case id -> (the base study in examples/run_envelope, its overrides by dotted path, the program its checklist shows)
CASES: Dict[str, Dict[str, Any]] = {
    # how the runs are started
    "one_at_a_time": {"base": "pid.svstudy.json", "program": "pid_run.py", "set": {
        **_SMALL, "name": "Try it: one run at a time", "launcher.local_workers": 1}},
    "parallel": {"base": "pid.svstudy.json", "program": "pid_run.py", "set": {
        **_SMALL, "name": "Try it: runs in parallel", "launcher.local_workers": 4,
        "start.pick": {"how": "spread", "n": 20}, "next.batch": 20, "next.pick": {"how": "spread", "n": 20}}},
}


def examples_dir() -> str:
    """The examples folder: SV_EXAMPLES (the packages set it), else the repository's."""
    return os.environ.get("SV_EXAMPLES") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "examples")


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


def make(case: str, src: str, folder: str) -> Dict[str, Any]:
    """Write the case into `folder` (emptied first: the case starts at round 1) - its study and the scripts.
    Returns {case, path (the study), program (the script that stands for the user's), source (its text)}."""
    if case not in CASES:
        raise KeyError(f"No example '{case}'. The examples: {', '.join(CASES)}.")
    d = study_of(case, src)
    if os.path.isdir(folder):
        shutil.rmtree(folder)
    os.makedirs(folder, exist_ok=True)
    for name in SCRIPTS:
        shutil.copy2(os.path.join(src, name), os.path.join(folder, name))
    path = os.path.join(folder, f"{case}.svstudy.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2)
        f.write("\n")
    program = os.path.join(folder, CASES[case]["program"])
    with open(program, encoding="utf-8") as f:
        source = f.read()
    return {"case": case, "path": os.path.abspath(path), "program": os.path.abspath(program), "source": source}
