"""FIN-1 B2: the run of *Try one*, counted in its round when the user says so. With a program whose runs take hours the round need not run it again: its files are put
where the run would have written them, and from there the round reads them as any other run's. Only while everything it was made of is the same, and only where
its result is surely this run's: else it is run again, and that is said (`Round.extra["trial"]`)."""
from __future__ import annotations

import copy
import dataclasses
import json
import os
import shutil
import uuid
from typing import Any, Dict, List, Optional, Sequence, Tuple

from svcore import montecarlo, night
from svcore import placeholders as ph
from svcore import study as studies
from svcore.atomic import atomic_write
from svcore.launch import basics, calls, places, results

TRY_FOLDER = "next/try_run"                 # the app's own: emptied before each try
COUNTED = "next/counted"                    # the tried runs that wait for their round, a folder each
RECORD = "trial.json"


def at_try(s: studies.Study, r: studies.Round, p: studies.Proposal) -> Tuple[studies.Study, studies.Round, studies.Proposal]:
    """The study as a try of this run sees it: one round of one run, in a folder of its own with its results inside. A copy."""
    p = dataclasses.replace(p, state="pending", extra=dict(p.extra))
    r = studies.Round(round=r.round, date=r.date, folder=TRY_FOLDER, proposals=[p], extra={})
    s = dataclasses.replace(s, history=[r], launcher=copy.deepcopy(s.launcher))
    pattern = basics.results_settings(s)["pattern"]
    s.launcher.results.extra["dir"], s.launcher.results.extra["pattern"] = "{{round_dir}}/results", pattern
    return s, r, p


def made_of(s: studies.Study, r: studies.Round, p: studies.Proposal) -> Dict[str, Any]:
    """Everything the run is made of, by the words the page says a change in: told the same way whether the round's folder is known or not."""
    program = calls.program_identity(s)
    R = {k: v for k, v in basics.results_settings(s).items() if k in ("pattern", "tol")}
    at, _r, q = at_try(s, r, p)
    cmd = calls.commands_of(at, _r, [q])
    run = cmd["runs"][0]
    t = next(x for x in s.tables if x.id == p.table)
    text = calls._template(at, t)[0] if places._needs_params_files(s) else ""
    read = {k: v for k, v in dataclasses.asdict(s.launcher.results).items() if k != "extra"}
    return json.loads(json.dumps({
        "command": [run["command"], run["cwd"], run["numbers"], text],
        "program": (program or {}).get("sha256"),
        "values": [[k, studies.same_cell(v)] for k, v in sorted(p.values.items())] + [montecarlo.placeholders(montecarlo.settings(s), p)],
        "files": [[x, _stat(x.get("path"))] for x in cmd["sources"]],
        "read": [R, read, basics.merge_settings(s)]}, default=str))


def _stat(path: Any) -> List[int]:
    try:
        return basics._stat(str(path))
    except OSError:
        return []


def _surely(s: studies.Study, r: studies.Round, p: studies.Proposal, files: Sequence[str], fresh: Any = None) -> bool:
    """The round's reader gives these files to this run, all their rows, and to no other."""
    try:
        got = results._dir_results(s, r, basics.round_dir(s, r), None, fresh)
    except (basics.LauncherError, OSError, ValueError):
        return False
    mine = {basics._fkey(f) for f in files}
    theirs = {k for k, f in {**got.src, **got.bad_src}.items() if basics._fkey(f) in mine}
    others = [x for x in [*got.lost.values(), got.far] if len(x) and "__file" in x.columns]
    return theirs == {p.run_id} and p.run_id not in got.bad and not any(basics._fkey(str(f)) in mine for x in others for f in x["__file"].unique())


def keep(s: studies.Study, r: studies.Round, p: studies.Proposal, out: Dict[str, Any], files: Sequence[str], took: Tuple[float, float]) -> Optional[Dict[str, Any]]:
    """After a try: {id, round} when its run can be counted in that round, None: it gave no whole result, or it cannot be sure that the round would take
    the result for this run's. What the round will need is written beside the try."""
    if out["exit_code"] != 0 or not files or not out["rows"] or out["missing_outputs"] or not basics.workers(s) or not basics.results_settings(s)["dir"]:
        return None
    if basics.merge_settings(s)["by"] != "app" or any(x.round == r.round and basics.was_sent(s, x) for x in s.history):
        return None
    t = next(x for x in s.tables if x.id == p.table)
    at, one, q = at_try(s, r, p)
    text = calls._template(at, t)[0] if places._needs_params_files(s) else ""
    if "envelope" in {n for a in [*s.launcher.submit, text] for n in ph.names(a)}:
        return None                                  # the program is told of the whole round: a try's was another one
    # among the runs of its round, not alone: read as the round will read it
    one.proposals = [q if studies.same_run(x) == studies.same_run(p) else x for x in r.proposals]
    if q not in one.proposals:
        one.proposals.append(q)
    made = made_of(s, r, p)
    if not made["program"] or not _surely(at, one, q, files):
        return None
    said = {"id": uuid.uuid4().hex, "round": r.round, "run_index": studies.run_index(p), "table": p.table, "values": p.values, "made_of": made,
            "files": [os.path.relpath(f, out["folder"]).replace(os.sep, "/") for f in files], "times": list(took), "count": False}
    atomic_write(os.path.join(out["folder"], RECORD), json.dumps(said, default=str))
    return {"id": said["id"], "round": r.round}


def _read(folder: str) -> Dict[str, Any]:
    try:
        with open(os.path.join(folder, RECORD), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _waiting(s: studies.Study) -> List[Tuple[str, Dict[str, Any]]]:
    top = os.path.join(s.folder, *COUNTED.split("/"))
    try:
        names = sorted(os.listdir(top))
    except OSError:
        return []
    return [(os.path.join(top, n), d) for n in names if (d := _read(os.path.join(top, n)))]


def _mark(folder: str, said: Dict[str, Any], on: bool) -> None:
    atomic_write(os.path.join(folder, RECORD), json.dumps({**said, "count": on}))


def count_tried(s: studies.Study, id: str, on: bool = True) -> Dict[str, Any]:
    """*Count it in round 1*, and taken back. The try's folder is moved aside, so the next try does not empty it."""
    at = os.path.join(s.folder, *TRY_FOLDER.split("/"))
    d = _read(at)
    if d.get("id") == id:
        to = os.path.join(s.folder, *COUNTED.split("/"), id)
        os.makedirs(os.path.dirname(to), exist_ok=True)
        shutil.move(at, to)
    found = next(((f, x) for f, x in _waiting(s) if x.get("id") == id), None)
    if found is None:
        raise basics.LauncherError("This run is not kept any more: another run was tried since. Try it again.")
    for f, x in _waiting(s) if on else []:           # the same run tried twice: the last one said
        if x["count"] and x["table"] == found[1]["table"] and studies.same_values(x["values"]) == studies.same_values(found[1]["values"]):
            _mark(f, x, False)
    _mark(*found, on)
    return {"id": id, "round": found[1]["round"], "count": on}


def take(s: studies.Study, r: studies.Round, sent: Sequence[studies.Proposal], rdir: str) -> Dict[str, Dict[str, Any]]:
    """The round is being sent: of the tried runs to be counted in it, those whose result is in its place now - run_id -> the try. The others are run, and
    `r.extra["trial"]` says of each what happened: {run, counted, why: [command | program | values | files | read] | not_in_round | place}."""
    out: Dict[str, Dict[str, Any]] = {}
    told: List[Dict[str, Any]] = []
    for folder, d in _waiting(s):
        if not d.get("count") or d["round"] != r.round:
            continue
        p = next((x for x in sent if x.table == d["table"] and studies.same_values(x.values) == studies.same_values(d["values"])), None)
        why: Any = None
        if p is None:
            why = "not_in_round"
        else:
            now = made_of(s, r, p)
            why = [k for k in now if now[k] != d["made_of"].get(k)] or (None if _place(s, r, p, folder, d, rdir) else "place")
        told.append({"run": studies.run_index(p) if p is not None else d["run_index"], "counted": why is None, **({"why": why} if why else {})})
        if p is not None and why is None:
            out[p.run_id] = d
            t0, t1 = d["times"]
            basics._TIMES.setdefault(os.path.abspath(rdir), {})[p.run_id] = [t0, t1]
            night.write(rdir, run=p.run_id, t0=t0, t1=t1, code=0)
            shutil.rmtree(folder, ignore_errors=True)
        else:
            _mark(folder, d, False)
        basics._note(rdir, f"run {told[-1]['run']}: " + ("counted from the run that was tried, not run again" if why is None else
                     f"tried before, and not counted ({why if isinstance(why, str) else 'changed since: ' + ', '.join(why)})"))
    if told:
        r.extra["trial"] = told
    return out


def _place(s: studies.Study, r: studies.Round, p: studies.Proposal, folder: str, d: Dict[str, Any], rdir: str) -> bool:
    """The try's files where this run would write them; taken away again when one is there already, or the round would not read them as this run's."""
    real = places.results_dir(s, p.table, r.round)
    put: List[str] = []
    try:
        for base, _dirs, names in os.walk(os.path.join(folder, "results")):
            for n in names:
                f = os.path.join(base, n)
                to = os.path.join(real, os.path.relpath(f, os.path.join(folder, "results")))
                if os.path.exists(to):
                    raise FileExistsError(to)
                os.makedirs(os.path.dirname(to), exist_ok=True)
                put.append(to)
                shutil.copy2(f, to)
        files = [os.path.join(real, *os.path.relpath(f, "results").replace(os.sep, "/").split("/")) for f in d["files"]]
        if _surely(s, r, p, files, results._fresh(s, basics._read_record(rdir))):
            log = basics.run_log(rdir, p.run_id)
            os.makedirs(os.path.dirname(log), exist_ok=True)
            if os.path.isfile(basics.run_log(folder, "try")):
                shutil.copy2(basics.run_log(folder, "try"), log)
            return True
    except OSError:
        pass
    for f in put:
        try:
            os.remove(f)
        except OSError:
            pass
    return False
