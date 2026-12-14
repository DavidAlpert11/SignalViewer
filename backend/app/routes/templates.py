"""Recent files, templates and remembered import settings."""

import json
import os
import subprocess
import sys
from typing import Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app import prefs
from app.common import atomic_open, fail
from app.routes.export import _check_target
from app.store import store
from svcore import templates as tplm

router = APIRouter()




# =============================================================================
# RECENT, TEMPLATES, IMPORT PREFERENCES
# =============================================================================

@router.get("/api/recent")
def recent():
    return {"items": prefs.list_recent()}



class PathOnly(BaseModel):
    path: str



@router.post("/api/recent/forget")
def recent_forget(req: PathOnly):
    prefs.forget_recent(req.path)
    return {"items": prefs.list_recent()}



@router.post("/api/import/forget")
def import_forget(req: PathOnly):
    prefs.forget_import(req.path)
    return {"ok": True}



@router.get("/api/templates")
def templates():
    """The user's templates (one JSON file each, in the templates folder); the lab's (RL-I) come with the built-in
    ones - read-only, a copy can be made - unless the user has one of the same id."""
    mine = prefs.list_templates(include_lab=False)
    lab = prefs.lab_templates({t["id"] for t in mine})
    return {"templates": mine, "builtin": tplm.builtin_templates() + lab, **prefs.template_folder_info()}


@router.get("/api/lab")
def lab():
    """RL-I: the lab folder this machine reads (templates and default settings for every user), for Settings."""
    return prefs.lab_info()



# Template matching (T11b): ONE implementation in svcore/templates.py, used by the UI through these
# and by the command line (batch reports). Templates are sent by the UI (built-in + the user's, as
# shown), the open files are the server's own.
class TplFit(BaseModel):
    templates: List[dict]



@router.post("/api/templates/fit")
def templates_fit(req: TplFit):
    runs = store.list()
    return {"fits": {t.get("id"): tplm.fit(t, req.templates, runs) for t in req.templates}}



class TplBind(BaseModel):
    template: dict
    all: List[dict] = []
    prefer: Optional[str] = None



@router.post("/api/templates/bind")
def templates_bind(req: TplBind):
    runs = store.list()
    e = tplm.expand(req.template, req.all)
    return {"bind": tplm.auto_bind(e, runs, req.prefer), "slots": tplm.slot_report(e, runs)}



class TplResolve(BaseModel):
    template: dict
    all: List[dict] = []
    bind: Dict[str, str]
    chosen: Optional[List[int]] = None
    extraTabs: Optional[List[dict]] = None



@router.post("/api/templates/resolve")
def templates_resolve(req: TplResolve):
    return tplm.resolve(req.template, req.all, req.bind, store.list(), req.chosen, req.extraTabs)



class TemplateFolder(BaseModel):
    path: Optional[str] = None     # None: back to the default folder



@router.post("/api/templates/folder")
def template_folder(req: TemplateFolder):
    """Where templates are kept: the user can pick any folder (a shared drive, say). The current
    templates are copied there; the app looks for templates in that folder from now on."""
    try:
        return prefs.set_template_dir(req.path)
    except ValueError as e:
        fail(400, str(e))



class TemplateSave(BaseModel):
    template: dict
    replace: bool = True           # False: always a new template (a free name is found)



@router.post("/api/templates")
def template_save(req: TemplateSave):
    try:
        return {"template": prefs.save_template(req.template, req.replace)}
    except ValueError as e:
        fail(400, str(e))



@router.delete("/api/templates/{tid:path}")
def template_delete(tid: str):
    prefs.delete_template(tid)
    return {"ok": True}



class TemplatePath(BaseModel):
    path: str
    ids: List[str] = []



@router.post("/api/templates/import")
def template_import(req: TemplatePath):
    if not os.path.isfile(req.path):
        fail(404, "File not found.")
    try:
        return {"templates": prefs.import_templates(req.path)}
    except (ValueError, OSError, json.JSONDecodeError) as e:
        fail(400, f"Could not import: {e}")



@router.post("/api/templates/export")
def template_export(req: TemplatePath):
    """Templates (by id) to one .json file - to share them or keep a copy."""
    path = _check_target(req.path, ".json")
    mine = {t["id"]: t for t in prefs.list_templates()}
    items = [{k: v for k, v in mine[i].items() if k != "file"} for i in req.ids if i in mine]
    if not items:
        fail(400, "Nothing to export.")
    with atomic_open(path) as f:
        json.dump(items[0] if len(items) == 1 else {"templates": items}, f, ensure_ascii=False, indent=1)
    return {"path": path}



@router.post("/api/templates/reveal")
def template_reveal():
    """Open the templates folder in the file manager (to edit, copy or share the files)."""
    os.makedirs(prefs.TEMPLATE_DIR, exist_ok=True)
    try:
        if sys.platform.startswith("win"):
            os.startfile(prefs.TEMPLATE_DIR)                     # type: ignore[attr-defined]
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", prefs.TEMPLATE_DIR],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        fail(400, f"Could not open the folder: {e}")
    return {"folder": prefs.TEMPLATE_DIR}


# REV B1: the report library's own templates and parts (kept in this computer's settings, frontend reportReady.ts)
# to a file a colleague imports - {"kind": "signalviewer.reportLibrary", "reports": [...], "parts": [...]}
LIBRARY_KIND = "signalviewer.reportLibrary"


class ReportLibrary(BaseModel):
    path: str
    reports: List[dict] = []
    parts: List[dict] = []


def _named(items, what: str, where: str) -> List[dict]:
    out = []
    for x in items or []:
        if not isinstance(x, dict) or not str(x.get("name", "")).strip() or not isinstance(x.get("text"), str):
            raise ValueError(f"{where}: a {what} without a name or a text - not a report library file?")
        out.append({"name": str(x["name"]).strip(), "text": x["text"], "at": x.get("at") or 0})
    return out


@router.post("/api/report/library/export")
def report_library_export(req: ReportLibrary):
    path = _check_target(req.path, ".json")
    if not req.reports and not req.parts:
        fail(400, "Nothing to export: save a report template or a part first (Report ▸ Insert ▸ Save as mine).")
    try:
        reports, parts = _named(req.reports, "report", "export"), _named(req.parts, "part", "export")
    except ValueError as e:
        fail(400, str(e))
    with atomic_open(path) as f:
        json.dump({"kind": LIBRARY_KIND, "v": 1, "reports": reports, "parts": parts}, f, ensure_ascii=False, indent=1)
    return {"path": path, "reports": len(reports), "parts": len(parts)}


@router.post("/api/report/library/import")
def report_library_import(req: TemplatePath):
    if not os.path.isfile(req.path):
        fail(404, f"File not found: {req.path}")
    name = os.path.basename(req.path)
    try:
        with open(req.path, encoding="utf-8-sig") as f:
            d = json.load(f)
        if not isinstance(d, dict) or d.get("kind") != LIBRARY_KIND:
            raise ValueError(f"{name} is not a report library file (made by Report ▸ Insert ▸ Export my templates…)")
        return {"reports": _named(d.get("reports"), "report", name), "parts": _named(d.get("parts"), "part", name)}
    except (OSError, ValueError) as e:
        fail(400, f"Could not import: {e}.")
