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
from typing import Any, Dict, List, Optional, Tuple

from svcore import loop, study_move, study_templates
from svcore import study as studies
from svcore.launch import basics, places
from svcore.study_files import full_in, is_pattern, missing

OUTSIDE = "outside"                       # where a results file from outside the study's folder goes in the zip


class _Zip:
    """What goes into one zip, and what could not."""

    def __init__(self, home: str):
        self.home = home
        self.files: Dict[str, str] = {}                      # name in the zip -> file
        self.texts: Dict[str, str] = {}                      # name in the zip -> text
        self.gone: List[Dict[str, Any]] = []
        self.outside: Dict[str, str] = {}                    # a results file from elsewhere -> its name in the zip

    def add(self, src: str) -> bool:
        rel = study_move._rel(src, self.home)
        if rel and os.path.isfile(src):
            self.files[rel] = src
        return bool(rel)

    def say(self, code: str, **more: Any) -> None:
        x = {"code": code, **more}
        if x not in self.gone:
            self.gone.append(x)

    def data(self, p: str) -> str:
        """A table file's place in the zip: inside the folder as it is, else copied under `outside/`."""
        full = full_in(p, self.home)
        if rel := study_move._rel(full, self.home):
            return rel
        if not os.path.isfile(full):
            return p
        if full not in self.outside:
            self.outside[full] = f"{OUTSIDE}/{len(self.outside) + 1}_{os.path.basename(full)}"
            self.files[self.outside[full]] = full
        return self.outside[full]


def _rounds(z: _Zip, old: studies.Study) -> None:
    """The rounds' folders and results; those outside the study's folder, or gone, are said."""
    home = z.home
    for r in old.history:
        rd = basics.round_dir(old, r)
        if not study_move._rel(rd, home):
            z.say("round_folder_outside", round=r.round, path=rd)
        elif not os.path.isdir(rd):
            z.say("round_folder_gone", round=r.round, path=rd)
        for t in old.tables:
            for place in (places.read_dir, places.results_dir):
                try:
                    at = os.path.normpath(place(old, t.id, r.round))
                except (basics.LauncherError, ValueError):
                    continue
                if os.path.isdir(at) and not study_move._rel(at, home) and at != home and not home.startswith(at + os.sep):
                    z.say("results_outside", path=at)
    for f in study_move._rounds_files(old):
        z.add(f)
    if pts := loop.points(old):
        stem = os.path.basename(old.path)[: -len(studies.STUDY_SUFFIX)]
        z.texts[f"loop_progress_{stem}.json"] = json.dumps(pts, indent=1)


def _tables(z: _Zip, d: Dict[str, Any], old: studies.Study, results: bool) -> None:
    """The tables' own files (and, with the results, what the patterns of the rounds find), named as in the zip."""
    for t in old.tables:
        for f in old.table_files(t):
            if results or "round_" not in study_move._rel(f, z.home):
                z.add(f)
    for t in d.get("tables") or []:
        if isinstance(t.get("paths"), list):
            t["paths"] = [p if is_pattern(p) else z.data(p) for p in t["paths"]]
            for p in t["paths"]:
                if is_pattern(p) and not study_move._rel(full_in(p, z.home), z.home):
                    z.say("file_outside", path=full_in(p, z.home))
    for x in d.get("ready_tables") or []:
        if isinstance(x, dict) and x.get("path"):
            x["path"] = z.data(x["path"])
            z.add(full_in(x["path"], z.home))


def _programs(z: _Zip, d: Dict[str, Any], old: studies.Study) -> None:
    """What the command names, the parameters templates, the program's folder."""
    for rel in study_templates.companion_paths(d, z.home):
        z.add(os.path.join(z.home, rel))
    program = basics.program_dir(old)
    if program and program != z.home:
        if study_move._rel(program, z.home):
            for root, _dirs, names in os.walk(program):
                for n in names:
                    if study_move._ours(n):
                        z.add(os.path.join(root, n))
        else:
            z.say("program_folder", path=program)
    for b in [d.get("launcher") or {}, *(d.get("tables") or [])]:
        for k in ("sim_exe", "params_template_file"):
            if b.get(k) and isinstance(b[k], str) and "{{" not in b[k]:
                full = full_in(b[k], z.home)
                if not z.add(full):
                    z.say("file_outside", path=full)
                elif not os.path.isfile(full):
                    z.say("missing", path=full)


def _plan(study_path: str, mine: Optional[Dict[str, Any]], results: bool) -> Tuple[Dict[str, Any], _Zip]:
    """(the study as it goes in, what goes with it)."""
    path = os.path.abspath(study_path)
    home = os.path.dirname(path)
    saved = studies.load(path)
    d = studies.to_dict(saved) if mine is None else json.loads(json.dumps(mine))
    if saved.history:                                        # the rounds are the file's: only the engine writes them
        d["history"] = studies.to_dict(saved)["history"]
    z = _Zip(home)
    old = studies.loads(json.dumps(d), path)
    for x in missing(old):
        z.say("missing", path=x["full"])
    if results:
        _rounds(z, old)
    else:
        study_move._without_rounds(d, old)
        old = studies.loads(json.dumps(d), path)
    _tables(z, d, old, results)
    _programs(z, d, old)

    # the paths from the study's own folder; a results folder of this computer becomes the usual one
    d = studies.near_paths(d, path)
    lch = d.get("launcher")
    res = lch.get("results") if isinstance(lch, dict) else None
    at = str(res.get("dir") or "") if isinstance(res, dict) else ""
    if isinstance(res, dict) and (study_templates.full_path(at) or at.replace("\\", "/").startswith(("../", "{{study_dir}}/.."))):
        z.say("results_folder", path=at.replace("{{study_dir}}", home.replace("\\", "/")))
        res["dir"] = places.DEFAULT_RESULTS
    for r in d.get("history") or []:
        if r.get("folder"):
            r["folder"] = r["folder"].replace("\\", "/")
    return d, z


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


def _said(z: _Zip, d: Dict[str, Any], target: str) -> Dict[str, Any]:
    texts = z.texts
    keep = {k: v for k, v in z.files.items() if not target or os.path.abspath(v) != os.path.abspath(target)}
    return {"files": len(keep) + len(texts) + 1,                      # (the study file is one of them)
            "bytes": sum(os.path.getsize(v) for v in keep.values()) + sum(map(len, texts.values())) + len(json.dumps(d, indent=2, ensure_ascii=False).encode()),
            "not_in": z.gone, "only_here": _only_here(d)}


def preview(study_path: str, mine: Dict[str, Any]) -> Dict[str, Any]:
    """Both ways of packing, sized: {with: {files, bytes, not_in, only_here}, without: {...}}."""
    out = {}
    for name, results in (("with", True), ("without", False)):
        d, z = _plan(study_path, mine, results)
        out[name] = _said(z, d, "")
    return out


def pack(study_path: str, mine: Optional[Dict[str, Any]], target: str, results: bool = True) -> Dict[str, Any]:
    """The zip written at `target` (whole, then renamed into place): {path, files, bytes, not_in, only_here}."""
    target = os.path.abspath(target if target.lower().endswith(".zip") else target + ".zip")
    d, z = _plan(study_path, mine, results)
    out = _said(z, d, target)
    tmp = target + ".tmp"
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as out_zip:
            out_zip.writestr(os.path.basename(study_path), json.dumps(d, indent=2, ensure_ascii=False) + "\n")
            for name, text in sorted(z.texts.items()):
                out_zip.writestr(name, text)
            for name, src in sorted(z.files.items()):
                if os.path.abspath(src) not in (target, tmp):
                    out_zip.write(src, name)
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return {"path": target, **out}
