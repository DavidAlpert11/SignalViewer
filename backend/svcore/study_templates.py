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

import datetime
import glob
import json
import os
import re
from typing import Any, Dict, List, Optional

from svcore import study as studies
from svcore.atomic import atomic_write

DROP = ("history", "recordings", "workspace", "view", "demo", "template", "ready_tables", "tables_not_counted", "table_doubles", "chosen", "my_conclusion",
        *studies.ROUND_CHOICES)     # a choice about a round goes with the rounds
MAX_FILE = 1_000_000
_REF = re.compile(r"\{\{study_dir\}\}[/\\]([^\s\"'{}<>|]+)")


class TemplateError(ValueError):
    """A template cannot be saved or used as asked - the message says what to change."""


def _strip(d: Dict[str, Any]) -> Dict[str, Any]:
    d = {k: v for k, v in d.items() if k not in DROP}
    if isinstance(d.get("next"), dict) and "edited_runs" in d["next"]:           # RN-2: one round's changes by hand
        d["next"] = {k: v for k, v in d["next"].items() if k != "edited_runs"}
    return d


def companions(d: Dict[str, Any], folder: str) -> Dict[str, str]:
    """The files a study runs from its own folder ({{study_dir}}/<file> in its commands and templates) that are there."""
    out: Dict[str, str] = {}
    for rel in sorted(set(_REF.findall(json.dumps(d)))):
        rel = rel.replace("\\", "/")
        if rel.startswith("../") or "/../" in rel or os.path.isabs(rel):
            continue
        p = os.path.join(folder, rel)
        if os.path.isfile(p) and os.path.getsize(p) <= MAX_FILE:
            try:
                with open(p, encoding="utf-8") as f:
                    out[rel] = f.read()
            except (OSError, UnicodeDecodeError):
                continue
    return out


def found_from_anywhere(d: Dict[str, Any], folder: str, files: Dict[str, str]) -> Dict[str, Any]:
    """The study as it can be used from another place than `folder`, where it is: the program's folder (kept relative to the
    study) and what its command names beside the study are full paths - but the companion `files`, which go along."""
    lch = d.get("launcher")
    if not isinstance(lch, dict) or not folder:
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
    # (never the results folder: that is a folder of the new study)
    lch = {k: v if k == "results" else fix(v) for k, v in lch.items()}
    at = lch["workdir"].get("folder") if isinstance(lch.get("workdir"), dict) else None
    if isinstance(at, str) and at and "{{" not in at and not re.match(r"[A-Za-z]:|[\\/]", at):
        lch["workdir"] = {**lch["workdir"], "folder": full(at)}
    return {**d, "launcher": lch}


def _name_ok(name: str) -> str:
    name = (name or "").strip()
    if not name or re.search(r'[\\/:*?"<>|]', name) or name.startswith("."):
        raise TemplateError(f"'{name}' cannot be a template's name: use letters, digits, spaces, - or _ (no / \\ : * ? \" < > |).")
    return name


def save(folder: str, name: str, study: Dict[str, Any], study_folder: Optional[str] = None) -> str:
    """The study as a template named `name` in `folder` (replaced when it exists); its companion files kept inside."""
    name = _name_ok(name)
    files = companions(study, study_folder) if study_folder else {}
    d = found_from_anywhere(_strip(study), os.path.abspath(study_folder) if study_folder else "", files)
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


def start(path: str) -> Dict[str, Any]:
    """A new study from a template: {study (no rounds, no workspace - and no file yet), files: the companions}."""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError) as e:
        raise TemplateError(f"The template {path} could not be read ({e}): save it again, or delete it.") from None
    tpl = d.get("template") if isinstance(d.get("template"), dict) else None
    files = tpl.get("files") if tpl and isinstance(tpl.get("files"), dict) else companions(d, os.path.dirname(path))
    if tpl is None:                                      # a study used as one (an example, the lab's): found from where it is
        d = found_from_anywhere(d, os.path.dirname(os.path.abspath(path)), files)
    study = studies.to_dict(studies.loads(json.dumps(_strip(d)), ""))
    return {"study": _strip(study), "files": {str(k): str(v) for k, v in files.items()}}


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
