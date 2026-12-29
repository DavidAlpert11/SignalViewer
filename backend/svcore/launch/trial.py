"""FIN-1 B2: the run of *Try one*, counted in its round when the user says so. With a program whose runs take hours the round need not run it again: its files are put
where the run would have written them, and from there the round reads them as any other run's. Only while everything it was made of is the same, and only where
its result is surely this run's: else it is run again, and that is said (`Round.extra["trial"]`)."""
from __future__ import annotations

import copy
import dataclasses
import json
import os
import re
import shutil
import uuid
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from svcore import montecarlo, night
from svcore import placeholders as ph
from svcore import study as studies
from svcore.atomic import atomic_write
from svcore.launch import basics, calls, places, results

TRY_FOLDER = "next/try_run"                 # the app's own: emptied before each try
ROUNDS = "next"                             # where studies keep their rounds, this one and others beneath the program
COUNTED = "next/counted"                    # the tried runs that wait for their round, a folder each
RECORD = "trial.json"
MOST_BESIDE = 2000                          # files watched beside the program: with more of them the try is not offered to be counted
# what a program is made of: one of these that is new is a change of it. Those and what it is told by, changed while the try ran, are never taken for something it wrote
MADE_OF = (".py", ".pyd", ".dll", ".so", ".dylib", ".exe", ".com", ".bat", ".cmd", ".sh", ".ps1", ".m", ".p", ".slx", ".mdl", ".mexw64", ".mexa64", ".mexmaci64", ".mexmaca64",
           ".jar", ".class", ".jl", ".r", ".lua", ".js")
TOLD_BY = (".ini", ".cfg", ".conf", ".toml", ".yaml", ".yml", ".json", ".xml")
_IN_TRY = re.compile(r"next[\\/]+try_run(?![\w-])", re.I)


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


def beside(s: studies.Study, r: studies.Round, p: studies.Proposal) -> Optional[Dict[str, List[int]]]:
    """The files of the program's own folder (a script's: the script's), each with its size and time: a DLL, a module it imports, a table it reads there. Not what
    the runs and the app write: the rounds, the results, logs, the study. A script's folders three deep, another program's one. None: there is no telling, or too many."""
    at = calls.program_file(s)
    if not at or not at["found"]:
        return None
    home = os.path.dirname(os.path.abspath(at["path"]))
    read = places.read_dir(s, p.table, r.round)
    apart = {basics._fkey(d) for d in [os.path.join(s.folder, ROUNDS), *places._bases(s).values(), places.results_dir(s, p.table, r.round), read,
                                       *(basics.round_dir(s, x) for x in [r, *s.history])] if d}
    theirs = {basics._fkey(f) for f in places._result_files(s, read)}
    deep = 3 if at["path"].lower().endswith((".py", ".m", ".jl", ".r")) else 1
    out: Dict[str, List[int]] = {}
    for base, dirs, names in os.walk(home):
        rel = os.path.relpath(base, home)
        level = 0 if rel == "." else rel.count(os.sep) + 1
        dirs[:] = [] if level >= deep else [d for d in dirs if d not in ("__pycache__", ROUNDS) and not d.startswith(".") and basics._fkey(os.path.join(base, d)) not in apart]
        for n in names:
            f = os.path.join(base, n)
            if n.startswith((".", "loop_progress")) or studies.STUDY_SUFFIX in n or n.lower().endswith((".pyc", ".log", ".tmp", ".lock")) or basics._fkey(f) in theirs:
                continue
            if len(out) >= MOST_BESIDE:
                return None
            out[os.path.relpath(f, home).replace(os.sep, "/")] = _stat(f)
    return out


def _wrote(before: Dict[str, List[int]], after: Dict[str, List[int]]) -> Optional[Set[str]]:
    """What the try itself wrote beside the program (a list of its starts). None: a file the program is made of changed while it ran - which of them it ran with
    cannot be told."""
    if any(n.lower().endswith(MADE_OF + TOLD_BY) and after.get(n) != x for n, x in before.items()):
        return None
    return {n for n in {**before, **after} if after.get(n) != before.get(n)}


def _beside_changed(s: studies.Study, r: studies.Round, p: studies.Proposal, d: Dict[str, Any], files: Sequence[Any]) -> bool:
    """A file beside the program is another than when the run was tried, is gone, or is a new part of it. files: the variables' own, said by their own word."""
    was, now, wrote = d.get("beside"), beside(s, r, p), set(d.get("wrote") or [])
    if not isinstance(was, dict) or now is None:
        return True
    home = os.path.dirname(os.path.abspath((calls.program_file(s) or {})["path"]))
    said = {basics._fkey(str(x.get("path"))) for x, _st in files if x.get("path")}
    odd = [n for n, x in was.items() if now.get(n) != x] + [n for n in now if n not in was and n not in wrote and n.lower().endswith(MADE_OF)]
    return any(basics._fkey(os.path.join(home, n)) not in said for n in odd)


def _paths_in(text: str, at: str) -> Optional[List["re.Match[str]"]]:
    """The cells of a result file that are a path under `at`, the try's results folder. None: its folder is named in some other way too."""
    under = r"[\\/]+".join(re.escape(x) for x in re.split(r"[\\/]+", at)) + r"[\\/]+"
    alone, end = r"(?<![^,\r\n])", r"(?![^,\r\n])"
    cell = re.compile(f'{alone}(?:"(?P<head>{under})(?P<rel>[^"\r\n]+)"|(?P<head1>{under})(?P<rel1>[^,"\r\n]+)){end}', re.I if os.name == "nt" else 0)
    got = list(cell.finditer(text))
    return got if len(got) == len(_IN_TRY.findall(text)) else None


def _can_follow(s: studies.Study, files: Sequence[str], at: str, rows: Any) -> bool:
    """The rows still say where their files are once those are in the round's place: each path in them is a whole cell and its file goes along (_follow)."""
    if s.launcher.results.format != "csv_row" or s.launcher.results.converter:
        return not any(isinstance(v, str) and _IN_TRY.search(v) for c in rows.columns for v in rows[c])
    for f in files:
        with open(f, "rb") as h:
            got = _paths_in(h.read().decode("utf-8", "surrogateescape"), at)
        if got is None:
            return False
        for m in got:
            rel = re.split(r"[\\/]+", m["rel"] or m["rel1"])
            if ".." in rel or not os.path.isfile(os.path.join(at, *rel)):
                return False
    return True


def _follow(f: str, at: str, real: str) -> bool:
    """The paths in a result file name the round's place, not the try's folder, which is deleted; the file keeps its time. False: it cannot be written so."""
    with open(f, "rb") as h:
        text = h.read().decode("utf-8", "surrogateescape")
    got = _paths_in(text, at)
    if got is None:
        return False
    for m in reversed(got):
        head, rel = m["head"] or m["head1"], m["rel"] or m["rel1"]
        to = (real.replace("/", "\\") if "\\" in head else real.replace("\\", "/")) if os.name == "nt" else real
        new = to.rstrip("\\/") + head[-1] + rel
        text = text[:m.start()] + (f'"{new}"' if m["head"] or "," in new else new) + text[m.end():]
    if got:
        st = os.stat(f)
        with open(f, "wb") as h:
            h.write(text.encode("utf-8", "surrogateescape"))
        os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns))
    return True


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


def keep(s: studies.Study, r: studies.Round, p: studies.Proposal, out: Dict[str, Any], files: Sequence[str], took: Tuple[float, float],
         before: Optional[Dict[str, List[int]]], rows: Any) -> Optional[Dict[str, Any]]:
    """After a try: {id, round} when its run can be counted in that round, None: it gave no whole result, or it cannot be sure that the round would take
    the result for this run's. What the round will need is written beside the try. before: `beside` as the try started; rows: what was read of it."""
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
    after = beside(s, r, p) if before is not None else None
    wrote = _wrote(before, after) if before is not None and after is not None else None
    if not made["program"] or before is None or wrote is None or not _surely(at, one, q, files):
        return None
    here = places.results_dir(at, p.table, r.round)
    if not _can_follow(s, files, here, rows):
        return None
    said = {"id": uuid.uuid4().hex, "study": os.path.basename(s.path), "round": r.round, "run_index": studies.run_index(p), "table": p.table, "values": p.values, "made_of": made,
            "beside": {n: x for n, x in before.items() if n not in wrote}, "wrote": sorted(wrote), "at": here,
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


def _mine(s: studies.Study, d: Dict[str, Any]) -> bool:
    """Tried by this study, not by another one of the folder: by its file's name, as the progress points are told apart (loop.progress_path) - one whose file is
    gone is this one renamed."""
    who = d.get("study")
    return not who or who == os.path.basename(s.path) or not os.path.isfile(os.path.join(s.folder, str(who)))


def _waiting(s: studies.Study) -> List[Tuple[str, Dict[str, Any]]]:
    if not s.path:
        return []
    top = os.path.join(s.folder, *COUNTED.split("/"))
    try:
        names = os.listdir(top)
    except OSError:
        return []
    return sorted(((os.path.join(top, n), d) for n in names if (d := _read(os.path.join(top, n))) and _mine(s, d)), key=lambda x: (x[1]["round"], x[1]["run_index"] or 0))


def waiting(s: studies.Study) -> List[Dict[str, Any]]:
    """The tried runs that will be counted in a round not sent yet, for the page: [{id, run, round, stayed}]. stayed: its result is with the study this one was saved
    from, so it will be run."""
    sent = {x.round for x in s.history if basics.was_sent(s, x)}
    return [{"id": d["id"], "run": d["run_index"], "round": d["round"], "stayed": bool(d.get("stayed"))} for _f, d in _waiting(s) if d.get("count") and d["round"] not in sent]


def saved_as(old: studies.Study, target: str) -> None:
    """*Save as*: the tried runs stay with the old study (what they were made of names its folders); the new one knows of them, says so and runs them."""
    new = dataclasses.replace(old, path=os.path.abspath(target))
    has = [(d["round"], d["table"], studies.same_values(d["values"])) for _f, d in _waiting(new) if d.get("count")]
    open_ = {x["id"] for x in waiting(old)}
    for _f, d in _waiting(old):
        if d["id"] in open_ and (d["round"], d["table"], studies.same_values(d["values"])) not in has:
            said = {**{k: d[k] for k in ("round", "run_index", "table", "values")}, "id": uuid.uuid4().hex, "study": os.path.basename(target), "count": True, "stayed": True}
            to = os.path.join(new.folder, *COUNTED.split("/"), said["id"])
            os.makedirs(to, exist_ok=True)
            atomic_write(os.path.join(to, RECORD), json.dumps(said, default=str))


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
        _mark(to, {**d, "study": os.path.basename(s.path)}, False)         # (tried, saved under another name, and counted there)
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
    `r.extra["trial"]` says of each what happened: {run, counted, why: [command | program | values | files | read] | not_in_round | place |
    gone (it stayed with the study this one was saved from)}."""
    out: Dict[str, Dict[str, Any]] = {}
    told: List[Dict[str, Any]] = []
    for folder, d in _waiting(s):
        if not d.get("count") or d["round"] != r.round:
            continue
        p = next((x for x in sent if x.table == d["table"] and studies.same_values(x.values) == studies.same_values(d["values"])), None)
        why: Any = None
        if p is None:
            why = "not_in_round"
        elif d.get("stayed"):
            why = "gone"
        else:
            now = made_of(s, r, p)
            why = [k for k in now if now[k] != d["made_of"].get(k) or k == "program" and _beside_changed(s, r, p, d, now["files"])] or (None if _place(s, r, p, folder, d, rdir) else "place")
        told.append({"run": studies.run_index(p) if p is not None else d["run_index"], "counted": why is None, **({"why": why} if why else {})})
        if p is not None and why is None:
            out[p.run_id] = d
            t0, t1 = d["times"]
            basics._TIMES.setdefault(os.path.abspath(rdir), {})[p.run_id] = [t0, t1]
            night.write(rdir, run=p.run_id, t0=t0, t1=t1, code=0)
            shutil.rmtree(folder, ignore_errors=True)
        elif d.get("stayed"):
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
        if all(_follow(f, d["at"], real) for f in files) and _surely(s, r, p, files, results._fresh(s, basics._read_record(rdir))):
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
