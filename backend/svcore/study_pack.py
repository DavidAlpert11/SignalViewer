"""SAVE-1 B3: *Pack the study to send* - one zip with the study file, its programs and templates and, as asked, its
results, every path in it from the study's own folder, so it opens wherever it is unpacked (another computer, another
system). What could not go in is listed, never left out in silence.

    not_in      [{code, path?, round?}]: a file or folder that is not in the zip
    only_here   the full paths the packed study still names (a program of this computer's)
"""
from __future__ import annotations

import json
import os
import zipfile
from typing import Any, Dict, List, Tuple

from svcore import study as studies
from svcore import study_move, study_templates

OUTSIDE = "outside"                       # where a results file from outside the study's folder goes in the zip


def _plan(study_path: str, mine: Dict[str, Any], results: bool) -> Tuple[Dict[str, Any], Dict[str, str], Dict[str, str], List[Dict[str, Any]]]:
    """(the study as it goes in, {name in the zip: file}, {name in the zip: text}, what could not go in)."""
    from svcore import loop
    from svcore.launch import basics, places
    path = os.path.abspath(study_path)
    home = os.path.dirname(path)
    d = json.loads(json.dumps(mine))
    saved = studies.load(path)
    if saved.history:                                        # the rounds are the file's: only the engine writes them
        d["history"] = studies.to_dict(saved)["history"]
    files: Dict[str, str] = {}
    texts: Dict[str, str] = {}
    gone: List[Dict[str, Any]] = []
    outside: Dict[str, str] = {}                             # a results file from elsewhere -> its name in the zip

    def add(src: str) -> bool:
        rel = study_move._rel(src, home)
        if rel and os.path.isfile(src):
            files[rel] = src
        return bool(rel)

    def say(code: str, **more: Any) -> None:
        x = {"code": code, **more}
        if x not in gone:
            gone.append(x)

    def data(p: str) -> str:
        """A table file's place in the zip: inside the folder as it is, else copied under `outside/`."""
        full = study_move._full(p, home)
        if rel := study_move._rel(full, home):
            return rel
        if not os.path.isfile(full):
            return p
        if full not in outside:
            outside[full] = f"{OUTSIDE}/{len(outside) + 1}_{os.path.basename(full)}"
            files[outside[full]] = full
        return outside[full]

    old = studies.loads(json.dumps(d), path)
    for x in study_move.missing(old):
        say("missing", path=x["full"])
    if results:
        for r in old.history:
            rd = basics.round_dir(old, r)
            if not study_move._rel(rd, home):
                say("round_folder_outside", round=r.round, path=rd)
            elif not os.path.isdir(rd):
                say("round_folder_gone", round=r.round, path=rd)
            for t in old.tables:
                for place in (places.read_dir, places.results_dir):
                    try:
                        at = os.path.normpath(place(old, t.id, r.round))
                    except (basics.LauncherError, ValueError):
                        continue
                    if os.path.isdir(at) and not study_move._rel(at, home) and at != home and not home.startswith(at + os.sep):
                        say("results_outside", path=at)
        for f in study_move._rounds_files(old):
            add(f)
        if pts := loop.points(old):
            stem = os.path.basename(path)[: -len(studies.STUDY_SUFFIX)]
            texts[f"loop_progress_{stem}.json"] = json.dumps(pts, indent=1)
    else:
        study_move._without_rounds(d, old)
        old = studies.loads(json.dumps(d), path)

    # the tables' own files (and, with the results, what the patterns of the rounds find)
    for t in old.tables:
        for f in old.table_files(t):
            if results or "round_" not in study_move._rel(f, home):
                add(f)
    for t in d.get("tables") or []:
        if isinstance(t.get("paths"), list):
            t["paths"] = [data(p) if not any(c in p for c in "*?[") else p for p in t["paths"]]
            for p in t["paths"]:
                if any(c in p for c in "*?[") and not study_move._rel(study_move._full(p, home), home):
                    say("file_outside", path=study_move._full(p, home))
    for x in d.get("ready_tables") or []:
        if isinstance(x, dict) and x.get("path"):
            x["path"] = data(x["path"])
            add(study_move._full(x["path"], home))

    # the programs: what the command names, the parameters templates, the program's folder
    for rel in study_templates.companion_paths(d, home):
        add(os.path.join(home, rel))
    program = basics.program_dir(old)
    if program and program != home:
        if study_move._rel(program, home):
            for root, _dirs, names in os.walk(program):
                for n in names:
                    if study_move._ours(n):
                        add(os.path.join(root, n))
        else:
            say("program_folder", path=program)
    for b in [d.get("launcher") or {}, *(d.get("tables") or [])]:
        for k in ("sim_exe", "params_template_file"):
            if b.get(k) and isinstance(b[k], str) and "{{" not in b[k]:
                full = study_move._full(b[k], home)
                if not add(full):
                    say("file_outside", path=full)
                elif not os.path.isfile(full):
                    say("missing", path=full)

    # the paths from the study's own folder; a results folder of this computer becomes the usual one
    d = studies.near_paths(d, path)
    lch = d.get("launcher")
    res = lch.get("results") if isinstance(lch, dict) else None
    at = str(res.get("dir") or "") if isinstance(res, dict) else ""
    if isinstance(res, dict) and (study_templates.full_path(at) or at.replace("\\", "/").startswith(("../", "{{study_dir}}/.."))):
        say("results_folder", path=at.replace("{{study_dir}}", home.replace("\\", "/")))
        res["dir"] = places.DEFAULT_RESULTS
    for r in d.get("history") or []:
        if r.get("folder"):
            r["folder"] = r["folder"].replace("\\", "/")
    return d, files, texts, gone


def _only_here(d: Dict[str, Any]) -> List[str]:
    out: List[str] = []

    def walk(v: Any) -> None:
        if isinstance(v, str):
            if study_templates.full_path(v.strip()) and v.strip() not in out:
                out.append(v.strip())
        elif isinstance(v, (list, dict)):
            for x in (v.values() if isinstance(v, dict) else v):
                walk(x)
    walk({k: v for k, v in d.items() if k not in ("history", "workspace", "recordings", "template")})
    return out


def _said(files: Dict[str, str], texts: Dict[str, str], d: Dict[str, Any], gone: List[Dict[str, Any]], path: str, target: str) -> Dict[str, Any]:
    keep = {k: v for k, v in files.items() if not target or os.path.abspath(v) != os.path.abspath(target)}
    return {"files": len(keep) + len(texts) + 1,                      # (the study file is one of them)
            "bytes": sum(os.path.getsize(v) for v in keep.values()) + sum(map(len, texts.values())) + len(json.dumps(d, indent=2, ensure_ascii=False).encode()),
            "not_in": gone, "only_here": _only_here(d)}


def preview(study_path: str, mine: Dict[str, Any]) -> Dict[str, Any]:
    """Both ways of packing, sized: {with: {files, bytes, not_in, only_here}, without: {...}}."""
    out = {}
    for name, results in (("with", True), ("without", False)):
        d, files, texts, gone = _plan(study_path, mine, results)
        out[name] = _said(files, texts, d, gone, study_path, "")
    return out


def pack(study_path: str, mine: Dict[str, Any], target: str, results: bool = True) -> Dict[str, Any]:
    """The zip written at `target` (whole, then renamed into place): {path, files, bytes, not_in, only_here}."""
    target = os.path.abspath(target if target.lower().endswith(".zip") else target + ".zip")
    d, files, texts, gone = _plan(study_path, mine, results)
    out = _said(files, texts, d, gone, study_path, target)
    tmp = target + ".tmp"
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(os.path.basename(study_path), json.dumps(d, indent=2, ensure_ascii=False) + "\n")
            for name, text in sorted(texts.items()):
                z.writestr(name, text)
            for name, src in sorted(files.items()):
                if os.path.abspath(src) not in (target, tmp):
                    z.write(src, name)
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return {"path": target, **out}
