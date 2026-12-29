"""*Save the study as*: what of its rounds goes to the new place (SAVE-1 A3 / A4).

Another folder, and the study has rounds - the user says which:

    take    the rounds' folders, the results, the tables and the program's files beside the study are copied
    leave   they stay, and the new study reads them there (full paths); new rounds go beside the new study
    none    the new study starts without rounds (the program's files are copied)

The same folder (or "" - nothing said): the files are there already. In both cases the progress points go to a file of
the new study's name. Nothing is ever written over a different file, and nothing is changed in the old study.
"""
from __future__ import annotations

import copy
import filecmp
import glob
import json
import os
import shutil
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Tuple

from svcore import study as studies
from svcore import study_templates
from svcore.atomic import atomic_write, read_text

ROUNDS = ("", "take", "leave", "none")


@dataclass
class Plan:
    was: str
    target: str
    rounds: str
    copies: Dict[str, str] = field(default_factory=dict)       # file -> where it goes
    points: List[Dict[str, Any]] = field(default_factory=list)

    def size(self) -> int:
        return sum(os.path.getsize(f) for f in self.copies if os.path.isfile(f))


def _rel(p: str, folder: str) -> str:
    """p from inside `folder` ("/"), or "" when it is not inside it."""
    try:
        r = os.path.relpath(p, folder)
    except ValueError:
        return ""
    return "" if r == "." or r == ".." or r.startswith(".." + os.sep) else r.replace(os.sep, "/")


def _full(p: str, folder: str) -> str:
    return os.path.normpath(p if os.path.isabs(p) or study_templates.full_path(p) else os.path.join(folder, p)).replace("\\", "/")


def _ours(name: str) -> bool:
    """A file that goes along in a folder of rounds: not the study's marks, locks and study files."""
    from svcore.launch import places
    return name != places.MARK and not name.endswith((studies.STUDY_SUFFIX, ".lock", ".tmp"))


def _rounds_files(old: studies.Study) -> List[str]:
    """Every file of the study's rounds that is inside its folder."""
    from svcore.launch import basics, collected, places
    home = old.folder
    out: List[str] = []

    def tree(d: str, results: bool = False) -> None:
        if _rel(d, home):
            for root, _dirs, files in os.walk(d):
                out.extend(os.path.join(root, f) for f in files if _ours(f))
        elif results and (d == home or home.startswith(d + os.sep)):     # results beside the study: the result files alone
            out.extend(places._result_files(old, d))

    for r in old.history:
        tree(basics.round_dir(old, r))
        for t in old.tables:
            for place in (places.read_dir, places.results_dir):
                try:
                    tree(os.path.normpath(place(old, t.id, r.round)), results=True)
                except (basics.LauncherError, ValueError):
                    pass
    for t in old.tables:
        whole = collected.whole_path(old, t.id)
        out += [f for f in (whole, collected._parts_path(whole)) if os.path.isfile(f)]
    return out


def _table_files(old: studies.Study) -> List[str]:
    ready = [_full(str(x["path"]), old.folder) for x in old.extra.get("ready_tables") or [] if isinstance(x, dict) and x.get("path")]
    return [f for t in old.tables for f in old.table_files(t)] + [f for f in ready if os.path.isfile(f)]


def _paths(d: Dict[str, Any], to: Callable[[str], List[str]]) -> None:
    """Each file the tables (and ready tables) name, replaced by what `to` says of it."""
    for t in d.get("tables") or []:
        if isinstance(t, dict) and isinstance(t.get("paths"), list):
            t["paths"] = list(dict.fromkeys(x for p in t["paths"] for x in to(p)))
    for x in d.get("ready_tables") or []:
        if isinstance(x, dict) and x.get("path"):
            x["path"] = (to(x["path"]) or [x["path"]])[0]


def plan(was: str, target: str, mine: Dict[str, Any], rounds: str = "") -> Tuple[Dict[str, Any], Plan]:
    """The study `mine` (read at `was`) as it is to be written at `target`, and what is copied for it. Writes nothing."""
    if rounds not in ROUNDS:
        raise ValueError(f"rounds: {' or '.join(x for x in ROUNDS if x)}.")
    from svcore import loop, study_lock
    from svcore.launch import places
    was, target = os.path.abspath(was), os.path.abspath(target)
    home, new = os.path.dirname(was), os.path.dirname(target)
    d = copy.deepcopy(mine)
    saved = studies.load(was)
    if saved.history:                                    # the rounds are the file's: only the engine writes them
        d["history"] = studies.to_dict(saved)["history"]
    old = studies.loads(json.dumps(d), was)
    p = Plan(was, target, rounds)
    moved = os.path.normcase(home) != os.path.normcase(new)
    if rounds and rounds != "none" and old.history and study_lock.runner(was):
        raise ValueError("A round of this study is running: wait for it (or stop it) and save then.")
    if rounds != "none":
        p.points = loop.points(old)
    if not rounds and not (moved and not old.history):     # nothing was asked: the study file, its points (and, with no
        return d, p                                        # round yet, the program's files)
    if rounds == "none":
        _without_rounds(d, old)
    if not moved:
        return d, p

    files: List[str] = []
    if rounds != "leave":                                 # the program's own files beside the study go along
        rels = study_templates.companion_paths(d, home)
        files = [os.path.join(home, r) for r in rels]
        d = study_templates.found_from_anywhere(d, home, dict.fromkeys(rels))
    if rounds == "take":
        files += _rounds_files(old) + _table_files(old)

        def keep(x: str) -> List[str]:                    # inside: copied, named from the new folder; else read where it is
            full = _full(x, home)
            return [_rel(full, home) or full]
        _paths(d, keep)
        for r in d.get("history") or []:
            if r.get("folder"):
                r["folder"] = keep(r["folder"])[0]
    elif rounds == "leave":
        d = study_templates.found_from_anywhere(d, home, {})

        def there(x: str) -> List[str]:
            if study_templates.full_path(x):
                return [x]
            # (the pattern of the rounds reads the new ones too, beside the new study)
            return [_full(x, home), x] if "round_" in x and any(c in x for c in "*?[") else [_full(x, home)]
        _paths(d, there)
        for r in d.get("history") or []:
            r["folder"] = _full(r.get("folder") or old.next.folder.replace("{{round}}", str(r.get("round"))), home)
    for f in files:
        rel = _rel(f, home)
        if rel and os.path.isfile(f) and os.path.basename(f) != places.MARK:
            p.copies[os.path.abspath(f)] = os.path.join(new, rel)
    return d, p


def _without_rounds(d: Dict[str, Any], old: studies.Study) -> None:
    """The study as it was before its first round."""
    home = old.folder
    for k in ("history", "recordings", "tables_not_counted", *studies.ROUND_CHOICES):
        d.pop(k, None)
    nx = d.get("next")
    if isinstance(nx, dict):
        for k in study_templates._ROUND_NEXT:
            if k != "folder":
                nx.pop(k, None)
        if nx.get("strategy") == "manual":
            nx.pop("strategy")
    for t in d.get("tables") or []:
        if not isinstance(t, dict) or not t.get("paths"):
            continue
        out: List[str] = []
        for x in t["paths"]:
            if "round_" not in x:                         # a table of the user's own: read where it is
                out.append(_full(x, home))
            elif any(c in x for c in "*?["):
                out.append(x)
        t["paths"] = out or [study_templates.NEW_PATHS.format(t.get("id") or "T1")]
    res = (d.get("launcher") or {}).get("results")
    if isinstance(res, dict) and isinstance(res.get("dir"), str):
        from svcore.launch import places
        res["dir"] = study_templates._name_back(res["dir"], places.study_slug(old))


def check(p: Plan) -> None:
    """Refused before anything is copied: the new folder has another file under one of these names."""
    for src, dst in p.copies.items():
        if os.path.exists(dst) and not (os.path.isfile(dst) and filecmp.cmp(src, dst, shallow=False)):
            raise ValueError(f"{os.path.dirname(p.target)} already has a different {os.path.relpath(dst, os.path.dirname(p.target))}: "
                             "save into an empty folder, or leave the rounds where they are.")


def carry_out(p: Plan) -> int:
    """The files copied (after `check`) and the progress points written under the new study's name."""
    check(p)
    for src, dst in p.copies.items():
        if not os.path.exists(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
    if p.points:
        new = os.path.basename(p.target)
        stem = new[: -len(studies.STUDY_SUFFIX)] if new.endswith(studies.STUDY_SUFFIX) else new
        mine = [{**x, "study": new} for x in p.points if x.get("study") in (None, os.path.basename(p.was))]
        if mine:
            atomic_write(os.path.join(os.path.dirname(p.target), f"loop_progress_{stem}.json"), json.dumps(mine, indent=1))
    return len(p.copies)


def preview(was: str, target: str, mine: Dict[str, Any]) -> Dict[str, Any]:
    """What the question of *Save as* says: the rounds there are and what taking them copies."""
    if not os.path.isfile(was):
        return {"rounds": 0, "done": 0, "files": 0, "bytes": 0, "other_folder": False}
    d, p = plan(was, target, mine, "take")
    runs = [r for x in d.get("history") or [] for r in x.get("proposals") or []]
    return {"rounds": len(d.get("history") or []), "done": sum(r.get("state") == "done" for r in runs), "files": len(p.copies),
            "bytes": p.size(), "other_folder": os.path.normcase(os.path.dirname(os.path.abspath(was))) != os.path.normcase(os.path.dirname(os.path.abspath(target)))}


# ------------------------------------------------------------------ A7: a file that is not where the study says

def _wild(p: str) -> bool:
    return any(c in p for c in "*?[")


def missing(s: studies.Study) -> List[Dict[str, str]]:
    """The files the study names that are not there: [{table, path (as the study says it), full, name}]. A pattern counts
    when runs came back and no file of the table is found."""
    if s.demo is not None:
        return []
    came = any(p.state in ("done", "partly done") for r in s.history for p in r.proposals)
    out: List[Dict[str, str]] = []

    def say(table: str, p: str) -> None:
        full = _full(p, s.folder)
        out.append({"table": table, "path": p, "full": full, "name": os.path.basename(full)})

    for t in s.tables:
        have = bool(s.table_files(t))
        for p in t.paths:
            if _wild(p):
                if came and not have:
                    say(t.id, p)
            elif not os.path.isfile(_full(p, s.folder)):
                say(t.id, p)
    for x in s.extra.get("ready_tables") or []:
        if isinstance(x, dict) and x.get("path") and not os.path.isfile(_full(str(x["path"]), s.folder)):
            say(str(x.get("table") or (s.tables[0].id if s.tables else "")), str(x["path"]))
    return out


def not_found(gone: List[Dict[str, str]]) -> str:
    """The missing files in words."""
    first = gone[0]
    more = f" (and {len(gone) - 1} more)" if len(gone) > 1 else ""
    return f"{first['name']} was not found at {first['full']}{more}. Locate it (choose its folder), or leave it out of the study."


def _found_in(full: str, folder: str) -> str:
    """The file (or pattern) `full` as it is under `folder`: by the longest end of its path that is there; "" when none."""
    parts = [x for x in full.replace("\\", "/").split("/") if x]
    last = next((i for i, x in enumerate(parts) if _wild(x)), len(parts) - 1)        # a pattern keeps its wildcard folders
    for i in range(last + 1):
        cand = os.path.join(folder, *parts[i:])
        if (glob.glob(cand) if _wild(cand) else os.path.isfile(cand)):
            return cand.replace("\\", "/")
    return ""


def locate(d: Dict[str, Any], study_path: str, folder: str) -> Tuple[Dict[str, Any], int]:
    """Every missing file that is in `folder` named from there: (the study, how many were found)."""
    s = studies.loads(json.dumps(d), os.path.abspath(study_path) if study_path else "")
    home = s.folder
    new: Dict[str, str] = {}
    for x in missing(s):
        if at := _found_in(x["full"], os.path.abspath(folder)):
            new[x["path"]] = studies.near_path(at, home) if study_path else at
    out = copy.deepcopy(d)
    _paths(out, lambda p: [new.get(p, p)])
    return out, len(new)
