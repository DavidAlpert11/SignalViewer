"""SWP-4 (owner, 2026-12-28: "nowhere did I see how run 1 will look"): a run's line before the study's values are typed.
The study is filled in memory with sample values - a column with none takes 10, a study with no input gets azimuth 40 and
wind 0 - and then asked for its commands as ever (loop.command_preview): the same code that makes a run's line.
Nothing is written, saved or started."""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional, Tuple

from svcore import launcher, loop, sweeps_common
from svcore import study as studies
from svcore import study_edit as se

SAMPLE_VALUE = "10"
SAMPLE_COLUMNS = (("azimuth", "40"), ("wind", "0"))
_INPUTS = ("param", "option", "hold", "assume")
ELSEWHERE = "…"                                     # the study's folder while nobody knows where it will be saved


def filled(d: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, str]], bool]:
    """(the study with every input holding a value, [{name, value}] of those that were given one, whether the columns are
    the sample's own). A study that lacked nothing is returned as it is; one that did is read as before its first round."""
    cols = se.columns(d)
    inputs = [c for c in cols if c["role"] in _INPUTS]
    sampled: List[Dict[str, str]] = []
    none = not inputs
    if none:
        taken = {c["name"] for c in cols}
        for name, value in SAMPLE_COLUMNS:
            if name not in taken:
                d = se.add_column(d, name, "param", value)
                sampled.append({"name": name, "value": value})
    for c in inputs:
        if not c["text"] and c["role"] != "option":          # a design option's values are its tree's
            d = se.set_values(d, c["name"], SAMPLE_VALUE)
            sampled.append({"name": c["name"], "value": SAMPLE_VALUE})
    return ({**d, "history": []} if sampled else d), sampled, none


def _hidden(x: Any, folder: str) -> Any:
    """The answer with the folder the server runs in out of it: it is not the study's."""
    if isinstance(x, str):
        return x.replace(folder, ELSEWHERE)
    if isinstance(x, list):
        return [_hidden(v, folder) for v in x]
    return {k: _hidden(v, folder) for k, v in x.items()} if isinstance(x, dict) else x


def unplaced(out: Dict[str, Any]) -> Dict[str, Any]:
    """The runs of a study with no place: its folder reads `…`."""
    return {**out, "runs": _hidden(out.get("runs", []), os.getcwd())}


def line_of(d: Dict[str, Any], submit: List[str], path: str = "") -> Optional[str]:
    """Run 1's line with this command, or None where there is none to make."""
    d = {**filled(d)[0], "history": [], "launcher": {**(d.get("launcher") or {}), "submit": submit}}
    d["launcher"].pop("by_number", None)
    try:
        out = loop.command_preview(studies.loads(json.dumps(d), path), 1)
    except (launcher.LauncherError, sweeps_common.StudyError, ValueError):
        return None
    runs = (out if path else unplaced(out))["runs"]
    return runs[0]["command_text"] if runs else None


def results_of(d: Dict[str, Any], folder: str, path: str = "") -> Optional[str]:
    """The whole path round 1 writes, a file's name in it, when the results folder is this one; None: it cannot be told."""
    L = d.get("launcher") or {}
    d = {**filled(d)[0], "history": [], "launcher": {**L, "results": {**(L.get("results") or {}), "dir": folder}}}
    f = launcher.folders_of(studies.loads(json.dumps(d), path), 1)
    if not f["results_dir"] or f["error"]:
        return None
    at = os.path.join(f["results_dir"], f["pattern"] or "*.csv")
    return at if path else at.replace(os.getcwd(), ELSEWHERE)
