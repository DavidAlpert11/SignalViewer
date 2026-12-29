"""EV7: study templates - a study run from the app (Columns, Goal, how it runs, how the next round is chosen) kept to
start the next one from. Not the table templates of Sweeps (`/api/sweep/templates`: the roles and view of a table).

A template is the study file without what belongs to one study's life - its rounds (`history`), its workspace, its
view, a demo's block - plus the small files it runs from its own folder (`{{study_dir}}/pid_run.py` in a command or a
template: up to MAX_FILE each), kept inside it (`template.files`), so a template works wherever the new study is saved:
the files are written beside it then (never over a file already there).

    mine       <folder>/<name>.svstudy.json (the user's: ~/.signalviewer/study_templates)
    examples   the example studies that run from the app (examples/run_envelope/*.svstudy.json), read where they are
"""
from __future__ import annotations

import copy
import datetime
import glob
import json
import os
import re
from typing import Any, Dict, List, Optional

from svcore import study as studies
from svcore import study_check
from svcore.atomic import atomic_write

DROP = ("history", "recordings", "workspace", "view", "demo", "template", "ready_tables", "tables_not_counted", "table_doubles", "chosen", "my_conclusion",
        *studies.ROUND_CHOICES)     # a choice about a round goes with the rounds
MAX_FILE = 1_000_000
_REF = re.compile(r"\{\{study_dir\}\}[/\\]([^\s\"'{}<>|]+)")


class TemplateError(ValueError):
    """A template cannot be saved or used as asked - the message says what to change."""


NEW_PATHS = "next/round_*/collected_{0}.csv"                  # where a study with no round reads (study_edit.new_study)
# of `next`: a round's choices, not the plan of rounds (size, number, how chosen, stop), which is part of a template
_ROUND_NEXT = ("edited_runs", "branches", "not_typed", "manual", "around", "folder")
_FULL = re.compile(r"^([A-Za-z]:[\\/]|[\\/])")


def full_path(p: Any) -> bool:
    return isinstance(p, str) and bool(_FULL.match(p))


def _name_back(path: str, slug: str) -> str:
    """The study's own name in its results folder (`stat/Alpha`, filled in when round 1 was sent) is `{{study}}` again."""
    from svcore.launch import places
    head, own = places._base_of(path)
    root, sep, last = head.rpartition("/")
    if slug in ("", "study", "stat", "results", "next") or not re.fullmatch(re.escape(slug) + r"(-\d+)?", last):
        return path
    head = root + sep + "{{study}}"
    return f"{head}/{own}" if own else head


def strip(d: Dict[str, Any], study_path: str = "") -> Dict[str, Any]:
    """The one rule for what of a study starts another (*Save as a template*, *From a template*, *Take from a template*):
    not its rounds, its screen, the choices made about rounds, nor the places that are its own. study_path: its file,
    when known (an unnamed study's folders are named by it). `d` is not changed."""
    from svcore.launch import places
    d = copy.deepcopy({k: v for k, v in d.items() if k not in DROP})
    slug = places.study_slug(studies.Study(name=str(d.get("name") or ""), path=study_path))
    for i, t in enumerate(d.get("tables") or []):
        if isinstance(t, dict) and t.get("paths"):
            t["paths"] = [NEW_PATHS.format(t.get("id") or f"T{i + 1}")]
    nx = d.get("next")
    if isinstance(nx, dict):
        if nx.get("strategy") == "manual":                        # the hand-made envelope goes: back to the way before
            before = nx.get("strategy_before")
            nx.pop("strategy")
            if before and before != "manual":
                nx["strategy"] = before
        for k in _ROUND_NEXT:
            nx.pop(k, None)
    lch = d.get("launcher")
    res = lch.get("results") if isinstance(lch, dict) else None
    if isinstance(res, dict):
        if res.get("clean") == "always":                          # deleting without asking is never taken in silence
            res["clean"] = "ask"
        if full_path(res.get("dir")):
            res["dir"] = places.DEFAULT_RESULTS
        for k in ("dir", "glob"):
            if isinstance(res.get(k), str):
                res[k] = _name_back(res[k], slug)
    return d


def _param_files(d: Dict[str, Any]) -> List[str]:
    """The parameters templates named as files, and a relative program: they are beside the study."""
    blocks = [d.get("launcher") or {}, *(t for t in d.get("tables") or [] if isinstance(t, dict))]
    return [str(b[k]) for b in blocks for k in ("params_template_file", "sim_exe") if b.get(k) and isinstance(b[k], str)]


def companion_paths(d: Dict[str, Any], folder: str) -> List[str]:
    """The files a study runs from its own folder that are there, as paths from it ("/"): those its commands and
    templates name (`{{study_dir}}/<file>`, or a word that is a file there) and its parameters template files."""
    words = [str(a) for a in ((d.get("launcher") or {}).get("submit") or []) if "{{" not in str(a)]
    out = []
    for rel in sorted({*_REF.findall(json.dumps(d)), *_param_files(d), *words}):
        rel = rel.replace("\\", "/")
        if "{{" in rel or rel.startswith("../") or "/../" in rel or full_path(rel) or os.path.isabs(rel):
            continue
        if os.path.isfile(os.path.join(folder, rel)):
            out.append(os.path.normpath(rel).replace("\\", "/"))
    return out


def companions(d: Dict[str, Any], folder: str) -> Dict[str, str]:
    """The texts of those files (up to MAX_FILE each): a template carries them inside itself."""
    out: Dict[str, str] = {}
    for rel in companion_paths(d, folder):
        p = os.path.join(folder, rel)
        if os.path.getsize(p) <= MAX_FILE:
            try:
                with open(p, encoding="utf-8") as f:
                    out[rel] = f.read()
            except (OSError, UnicodeDecodeError):
                continue
    return out


def found_from_anywhere(d: Dict[str, Any], folder: str, files: Dict[str, Any]) -> Dict[str, Any]:
    """The study as it can be used from another place than `folder`, where it is: what its command, its optimizer and its
    templates name beside the study, its program and its program folder are full paths - but the companion `files`, which
    go along."""
    if not folder:
        return d

    def full(rel: str) -> str:
        return os.path.normpath(os.path.join(folder, rel)).replace("\\", "/")

    def one(m: "re.Match[str]") -> str:
        rel = m.group(1).replace("\\", "/")
        return m.group(0) if rel in files or not os.path.exists(os.path.join(folder, rel)) else full(rel)

    def fix(v: Any) -> Any:
        if isinstance(v, str):
            return _REF.sub(one, v)
        return [fix(x) for x in v] if isinstance(v, list) else {k: fix(x) for k, x in v.items()} if isinstance(v, dict) else v

    def beside(b: Dict[str, Any]) -> Dict[str, Any]:
        for k in ("params_template_file", "sim_exe"):             # named from the study's folder, and not going along
            x = b.get(k)
            if isinstance(x, str) and x and "{{" not in x and not full_path(x) and os.path.normpath(x).replace("\\", "/") not in files \
                    and os.path.isfile(os.path.join(folder, x)):
                b = {**b, k: full(x)}
        return b

    out = dict(d)
    lch = d.get("launcher")
    if isinstance(lch, dict):
        # (never the results folder: that is a folder of the new study)
        lch = beside({k: v if k == "results" else fix(v) for k, v in lch.items()})
        at = lch["workdir"].get("folder") if isinstance(lch.get("workdir"), dict) else None
        if isinstance(at, str) and at and "{{" not in at and not full_path(at):
            lch["workdir"] = {**lch["workdir"], "folder": full(at)}
        out["launcher"] = lch
    nx = d.get("next")
    if isinstance(nx, dict) and nx.get("external"):
        out["next"] = {**nx, "external": fix(nx["external"])}
    if isinstance(d.get("tables"), list):
        out["tables"] = [beside(t) if isinstance(t, dict) else t for t in d["tables"]]
    return out


def _name_ok(name: str) -> str:
    name = (name or "").strip()
    if not name or re.search(r'[\\/:*?"<>|]', name) or name.startswith("."):
        raise TemplateError(f"'{name}' cannot be a template's name: use letters, digits, spaces, - or _ (no / \\ : * ? \" < > |).")
    return name


def save(folder: str, name: str, study: Dict[str, Any], study_folder: Optional[str] = None, study_path: str = "") -> str:
    """The study as a template named `name` in `folder` (replaced when it exists); its companion files kept inside."""
    name = _name_ok(name)
    plain = strip(study, study_path)
    files = companions(plain, study_folder) if study_folder else {}
    d = found_from_anywhere(plain, os.path.abspath(study_folder) if study_folder else "", files)
    d["template"] = {"name": name, "saved": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "files": files}
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name + studies.STUDY_SUFFIX)
    atomic_write(path, json.dumps(d, indent=2, ensure_ascii=False) + "\n")
    return path


def _entry(path: str, kind: str) -> Optional[Dict[str, Any]]:
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or d.get("demo") or not d.get("launcher"):
        return None                                      # a demo, or a study that does not run from the app
    tpl: Dict[str, Any] = d["template"] if isinstance(d.get("template"), dict) else {}
    name = tpl.get("name") or d.get("name") or os.path.basename(path)[: -len(studies.STUDY_SUFFIX)]
    return {"name": str(name), "kind": kind, "path": os.path.abspath(path), "saved": tpl.get("saved", "")}


def listing(folder: str, examples: List[str], lab: Optional[str] = None) -> List[Dict[str, Any]]:
    """The examples' studies first (as listed), then the lab's (RC2: read-only, by name), then the user's, by name."""
    out = [e for e in (_entry(p, "example") for p in examples if os.path.isfile(p)) if e]
    if lab:
        labs = [e for e in (_entry(p, "lab") for p in glob.glob(os.path.join(lab, "*" + studies.STUDY_SUFFIX))) if e]
        out += sorted(labs, key=lambda e: e["name"].lower())
    mine = [e for e in (_entry(p, "mine") for p in glob.glob(os.path.join(folder, "*" + studies.STUDY_SUFFIX))) if e]
    return out + sorted(mine, key=lambda e: e["name"].lower())


def left_out(study: Dict[str, Any], saved: str, study_folder: str = "") -> Dict[str, Any]:
    """What a template does not hold of the study it was saved from, and what in it is only this computer's (B1):
    {results: [its results files], rounds: how many, only_here: [full paths]}."""
    with open(saved, encoding="utf-8") as f:
        d = json.load(f)
    files = (d.get("template") or {}).get("files") or {}
    only: List[str] = []

    def walk(v: Any) -> None:
        if isinstance(v, str):
            if full_path(v.strip()) and v.strip() not in only:
                only.append(v.strip())
        elif isinstance(v, (list, dict)):
            for x in (v.values() if isinstance(v, dict) else v):
                walk(x)
    walk({k: v for k, v in d.items() if k != "template"})
    results: List[str] = []
    for i, t in enumerate(study.get("tables") or []):
        for p in (t.get("paths") or []) if isinstance(t, dict) else []:
            if p != NEW_PATHS.format(t.get("id") or f"T{i + 1}") and "round_" not in p:
                results.append(os.path.basename(p))
    results += [os.path.basename(str(x["path"])) for x in study.get("ready_tables") or [] if isinstance(x, dict) and x.get("path")]
    return {"results": list(dict.fromkeys(n for n in results if n not in files)), "rounds": len(study.get("history") or []), "only_here": only}


def start(path: str) -> Dict[str, Any]:
    """A new study from a template: {study (no rounds, no workspace - and no file yet), files: the companions}."""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError) as e:
        raise TemplateError(f"The template {path} could not be read ({e}): save it again, or delete it.") from None
    try:
        study_check.refuse(d, os.path.basename(path))
    except ValueError as e:
        raise TemplateError(str(e)) from None
    tpl = d.get("template") if isinstance(d.get("template"), dict) else None
    own = "" if tpl else path                            # (a saved template's name is not the study's)
    plain = strip(d, own)
    files = tpl.get("files") if tpl and isinstance(tpl.get("files"), dict) else companions(plain, os.path.dirname(path))
    if tpl is None:                                      # a study used as one (an example, the lab's): found from where it is
        plain = found_from_anywhere(plain, os.path.dirname(os.path.abspath(path)), files)
    study = studies.to_dict(studies.loads(json.dumps(plain), ""))
    return {"study": strip(study, own), "files": {str(k): str(v) for k, v in files.items()}}


def write_companions(path: str, study_folder: str) -> List[str]:
    """The template's files written beside a study saved from it (a file already there is left as it is)."""
    written = []
    for rel, text in start(path)["files"].items():
        target = os.path.normpath(os.path.join(study_folder, rel))
        if not target.startswith(os.path.normpath(study_folder) + os.sep) or os.path.exists(target):
            continue
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        written.append(target)
    return written
