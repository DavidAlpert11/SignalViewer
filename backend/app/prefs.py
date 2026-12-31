"""
Small JSON stores in ~/.signalviewer: recent files/sessions, work templates and
import settings remembered per folder. Every write is atomic (temp file + rename),
and a damaged file is treated as empty instead of breaking the app.
"""
import json
import logging
import os
import re
import sys
import threading
import time
from typing import Any, Dict, List, Optional

from svcore.atomic import atomic_open

log = logging.getLogger("signalviewer").getChild(__name__)

# The one definition of the app folder (F15): common, store, tiles and the rest take it from here.
APP_DIR = os.path.join(os.path.expanduser("~"), ".signalviewer")
_lock = threading.Lock()


def _path(name: str) -> str:
    return os.path.join(APP_DIR, name)


def _read(name: str, default):
    return _read_file(_path(name), default)


def _read_file(path: str, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            value = json.load(f)
        if isinstance(default, (dict, list)) and not isinstance(value, type(default)):
            # valid JSON of the wrong shape (e.g. "null" after a crash): callers index it as the
            # default's type, so it must not get through (T36)
            log.warning("settings file %s holds a %s, not a %s; using defaults", path,
                        type(value).__name__, type(default).__name__)
            return default
        return value
    except FileNotFoundError:
        return default
    except (OSError, ValueError):       # damaged settings must not stop the app: defaults, and say so
        log.warning("settings file %s could not be read; using defaults", path, exc_info=True)
        return default


# ------------------------------------------------------------------ the lab folder (RL-I, lecturer M3)
# A lab installs the app once per machine, but every student logs in as another user, so ~/.signalviewer is
# per student. A lab folder is read as well, BEFORE the user's own: its templates/*.json are offered to every
# user of the machine (read-only: they are listed with the built-in ones; a user's template of the same id wins)
# and its settings.json holds default settings (the same keys as ui_settings.json; what a user changed wins).
# Where: the folder named by SV_LAB_DIR (a network share too), else a folder "lab" beside the app - beside
# "Signal Viewer.bat" in the portable package and the installed one (<folder>/app/run.py: <folder>/lab), beside
# run.py in a source checkout. The app never writes there. No lab folder: nothing changes.
LAB_ENV = "SV_LAB_DIR"
LAB_FOLDERS = ("templates", "study_templates", "structures", "examples")     # what the lab folder may hold
_RUN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))     # <run.py's folder>/backend/app


def _beside_app() -> List[str]:
    if getattr(sys, "frozen", False):
        return [os.path.join(os.path.dirname(sys.executable), "lab")]
    if not os.path.isfile(os.path.join(_RUN_DIR, "run.py")):       # a pip install: only SV_LAB_DIR
        return []
    out = [os.path.join(_RUN_DIR, "lab")]
    if os.path.basename(_RUN_DIR).lower() == "app":                  # the packages: runtime/ and app/ side by side
        out.insert(0, os.path.join(os.path.dirname(_RUN_DIR), "lab"))
    return out


def lab_dir() -> Optional[str]:
    env = os.environ.get(LAB_ENV, "").strip()
    if env:
        return os.path.abspath(os.path.expanduser(env))
    return next((d for d in _beside_app() if os.path.isdir(d)), None)


def lab_sub(name: str) -> Optional[str]:
    """RC2: one of the lab folder's own folders (study_templates, structures, examples) when it is there."""
    d = lab_dir()
    sub = os.path.join(d, name) if d else ""
    return sub if sub and os.path.isdir(sub) else None


def lab_settings() -> Dict[str, Any]:
    d = lab_dir()
    return _read_file(os.path.join(d, "settings.json"), {}) if d else {}


def lab_templates(skip_ids=()) -> List[Dict[str, Any]]:
    """The lab's templates, read-only (builtin: the UI offers no delete, only a copy). A broken file is left out
    and logged: a student cannot fix the lab's folder, the lecturer reads the log."""
    d = lab_dir()
    folder = os.path.join(d, "templates") if d else ""
    if not folder or not os.path.isdir(folder):
        return []
    out = []
    for fn in sorted(os.listdir(folder)):
        path = os.path.join(folder, fn)
        if not fn.lower().endswith(".json") or fn[:-5] in skip_ids:
            continue
        try:
            if os.path.getsize(path) > TEMPLATE_MAX:
                raise ValueError("too large")
            with open(path, encoding="utf-8") as f:
                t = _validate({**json.load(f), "id": None})
        except (OSError, ValueError, TypeError, AttributeError):
            log.warning("lab template %s could not be read; left out", path, exc_info=True)
            continue
        t["id"] = fn[:-5]
        out.append({**t, "group": t.get("group") or "Lab", "builtin": True, "lab": True, "file": path})
    return out


def lab_info() -> Dict[str, Any]:
    d = lab_dir()
    return {"folder": d, "exists": bool(d and os.path.isdir(d)), "fromEnv": bool(os.environ.get(LAB_ENV, "").strip()),
            "templates": len(lab_templates()) if d else 0, "settings": sorted(lab_settings()),
            "folders": [n for n in LAB_FOLDERS if lab_sub(n)]}


def _write(name: str, data) -> None:
    # O3: one temporary file per process (".tmp" was shared: two apps saving at once wrote into one)
    with atomic_open(_path(name)) as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


# ------------------------------------------------------------------ recent
RECENT_MAX = 12
RECENT_STUDIES = 50                 # *All my studies...* of Sweeps' start screen (B2)


def add_recent(path: str, kind: str) -> None:
    """kind: 'file', 'session' or 'study' (a study of Sweeps, of either kind). Uploaded temp copies are not remembered."""
    if os.environ.get("SV_RENDER_JOB"):        # AG10: a private server (signalviewer-cli render) remembers nothing
        return
    path = os.path.abspath(path)
    if os.sep + "uploads" + os.sep in path and APP_DIR in path:
        return
    with _lock:
        items = [x for x in _read("recent.json", []) if x.get("path") != path]
        items.insert(0, {"path": path, "kind": kind, "time": time.time()})
        kept: Dict[str, int] = {}
        out = []
        for x in items:                      # each kind has its own room: many files never push the studies out
            k = x.get("kind", "file")
            kept[k] = kept.get(k, 0) + 1
            if kept[k] <= (RECENT_STUDIES if k == "study" else RECENT_MAX):
                out.append(x)
        _write("recent.json", out)


def list_recent() -> List[Dict[str, Any]]:
    out = []
    for x in _read("recent.json", []):
        p = x.get("path", "")
        out.append({**x, "name": os.path.basename(p), "folder": os.path.dirname(p), "exists": os.path.isfile(p)})
    files = [x for x in out if x["kind"] == "file"][:RECENT_MAX]
    sessions = [x for x in out if x["kind"] == "session"][:RECENT_MAX]
    studies = [x for x in out if x["kind"] == "study"][:RECENT_STUDIES]
    return files + sessions + studies


def add_recent_study(path: str) -> None:
    """V9: a study opened or saved. The shipped examples are not the user's; the one already first is not written again
    (the page reads its study's file after every round)."""
    from app.routes.fs import EXAMPLES
    path = os.path.abspath(path)
    if os.path.normcase(path).startswith(os.path.normcase(os.path.abspath(EXAMPLES)) + os.sep):
        return
    if (_read("recent.json", []) or [{}])[0].get("path") != path:
        add_recent(path, "study")


def recent_folders(limit: int = 8) -> List[Dict[str, Any]]:
    """T24: the folders of recently opened files and sessions, newest first, each once."""
    seen, out = set(), []
    for x in _read("recent.json", []):
        folder = os.path.dirname(x.get("path", "") or "")
        key = os.path.normcase(folder)
        if not folder or key in seen or (os.sep + "uploads" + os.sep) in folder + os.sep and APP_DIR in folder:
            continue
        seen.add(key)
        out.append({"path": folder, "exists": os.path.isdir(folder)})
        if len(out) >= limit:
            break
    return out


FAVOURITES_MAX = 30


def favourite_folders() -> List[Dict[str, Any]]:
    """T24: the folders pinned in the file dialog, in the user's order (settings.json)."""
    favs = _read("settings.json", {}).get("favouriteFolders", [])
    return [{"path": p, "exists": os.path.isdir(p)} for p in favs if isinstance(p, str) and p]


def set_favourite_folders(paths: List[str]) -> List[Dict[str, Any]]:
    seen, clean = set(), []
    for p in paths:
        if not isinstance(p, str) or not p.strip():
            continue
        p = os.path.abspath(os.path.expanduser(p.strip()))
        if os.path.normcase(p) not in seen:
            seen.add(os.path.normcase(p)); clean.append(p)
    with _lock:
        settings = _read("settings.json", {})
        settings["favouriteFolders"] = clean[:FAVOURITES_MAX]
        _write("settings.json", settings)
    return favourite_folders()


def forget_recent(path: str) -> None:
    with _lock:
        _write("recent.json", [x for x in _read("recent.json", []) if x.get("path") != path])


# --------------------------------------------------------------- templates
# One JSON file per template in ~/.signalviewer/templates, so templates can be edited, shared,
# backed up, imported and exported. Format (version 2):
#   {version: 2, id, name, description, group, slots: [{id, name, formats}], tabs: [tab...],
#    includes: [template ids], defaultTabs: [tab names] (optional, U1), saved}
# A tab: {name, rows, cols, rowSizes, colSizes, linkX, linkY, lanes: [{name, slot}], plots: [...]};
# a plot's signals are stored by NAME with the slot (file) they come from.
DEFAULT_TEMPLATE_DIR = os.path.join(APP_DIR, "templates")


def _configured_template_dir() -> str:
    """The folder the user chose for templates (settings.json), else the default one."""
    chosen = _read("settings.json", {}).get("templateDir")
    return chosen if isinstance(chosen, str) and chosen.strip() else DEFAULT_TEMPLATE_DIR


TEMPLATE_DIR = _configured_template_dir()


def _same(a: str, b: str) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def template_folder_info() -> Dict[str, Any]:
    # F14: the DEFAULT folder is ours - make it, so a first run does not report it "not available"
    # (it was created only by the first save). A folder the user chose is never created here: if it
    # is gone (a network drive, a USB stick) that is worth saying.
    if _same(TEMPLATE_DIR, DEFAULT_TEMPLATE_DIR) and not os.path.isdir(TEMPLATE_DIR):
        try:
            os.makedirs(TEMPLATE_DIR, exist_ok=True)
        except OSError:
            log.warning("could not create the templates folder %s", TEMPLATE_DIR, exc_info=True)
    return {"folder": TEMPLATE_DIR, "default": os.path.normcase(os.path.abspath(TEMPLATE_DIR)) == os.path.normcase(os.path.abspath(DEFAULT_TEMPLATE_DIR)),
            "exists": os.path.isdir(TEMPLATE_DIR), "defaultFolder": DEFAULT_TEMPLATE_DIR}


def set_template_dir(path: Optional[str]) -> Dict[str, Any]:
    """Use another folder for templates (None: back to the default). The templates of the current
    folder are copied there (never overwriting a file of the same name), so nothing is lost; the old
    files stay where they were. The choice is remembered in settings.json."""
    global TEMPLATE_DIR
    new = os.path.abspath(os.path.expanduser(path)) if path else DEFAULT_TEMPLATE_DIR
    try:
        os.makedirs(new, exist_ok=True)
        probe = os.path.join(new, ".sv-write-test")
        with open(probe, "w") as f:
            f.write("ok")
        os.remove(probe)
    except OSError as e:
        raise ValueError(f"Templates cannot be saved in this folder: {e.strerror or e}") from None
    copied = 0
    with _lock:
        old = TEMPLATE_DIR
        if os.path.isdir(old) and os.path.normcase(os.path.abspath(old)) != os.path.normcase(new):
            for fn in sorted(os.listdir(old)):
                src, dst = os.path.join(old, fn), os.path.join(new, fn)
                if fn.lower().endswith(".json") and os.path.isfile(src) and not os.path.exists(dst):
                    try:
                        with open(src, "rb") as a, open(dst, "wb") as b:
                            b.write(a.read())
                        copied += 1
                    except OSError:
                        pass
        settings = _read("settings.json", {})
        if path:
            settings["templateDir"] = new
        else:
            settings.pop("templateDir", None)
        _write("settings.json", settings)
        TEMPLATE_DIR = new
    return {**template_folder_info(), "copied": copied}
TEMPLATE_MAX = 2_000_000          # bytes per template file


def _slug(name: str) -> str:
    s = re.sub(r"[^\w\u0590-\u05FF -]+", "", name, flags=re.UNICODE).strip().replace(" ", "-")
    return (s or "template")[:80]


def template_v2(t: Dict[str, Any], tid: Optional[str] = None) -> Dict[str, Any]:
    """Any template (a version-1 single tab, or version 2) as version 2."""
    v = t.get("version")
    if v == 2 or (isinstance(v, int) and not isinstance(v, bool) and v > 2 and isinstance(t.get("tabs"), list)):
        # RB-1: a template of a newer version is read as far as this version knows it (it was taken for version 1:
        # "A tab of the template has no plots list"); import says it was made by a newer Signal Viewer
        out = {**t, "version": 2}
    else:                                                 # version 1: one tab, one file
        tab = {k: v for k, v in t.items() if k in ("rows", "cols", "rowSizes", "colSizes", "linkX", "linkY", "lanes", "plots")}
        tab["name"] = t.get("name") or "Tab"
        out = {"version": 2, "name": t.get("name") or "Template", "slots": [{"id": "main", "name": "File"}],
               "tabs": [tab], "saved": t.get("saved")}
    out["id"] = tid or out.get("id") or _slug(out.get("name", ""))
    out.setdefault("slots", [{"id": "main", "name": "File"}])
    out.setdefault("tabs", [])
    return out


def _validate(t: Dict[str, Any]) -> Dict[str, Any]:
    t = template_v2(t)
    if not str(t.get("name") or "").strip():
        raise ValueError("A template needs a name.")
    if not isinstance(t["tabs"], list) or not isinstance(t["slots"], list) or not t["slots"]:
        raise ValueError("Not a Signal Viewer template (it needs tabs and at least one file slot).")
    if not t["tabs"] and not t.get("includes"):
        raise ValueError("The template has no tabs and includes no other template.")
    for tab in t["tabs"]:
        if not isinstance(tab, dict) or not isinstance(tab.get("plots"), list):
            raise ValueError("A tab of the template has no plots list.")
    t["name"] = str(t["name"]).strip()
    # U1: the tabs opened without asking (by name); optional - absent means every tab, as before
    dt = t.get("defaultTabs")
    if dt is not None:
        names = [str(x) for x in dt if isinstance(x, str) and x.strip()] if isinstance(dt, list) else []
        if names:
            t["defaultTabs"] = list(dict.fromkeys(names))
        else:
            t.pop("defaultTabs", None)
    _clean_profile(t)   # D14
    return t


def _clean_profile(t: Dict[str, Any]) -> None:
    """D14: a profile's *at a glance* numbers ({name, stat, label?}, at most 4) and pinned searches ({q,
    label?}) - optional; what is malformed is dropped, an empty list removed (old templates have none)."""
    from svcore.windowstats import GLANCE_STATS
    g = t.get("glance")
    if g is not None:
        ok = [{k: str(x[k]) for k in ("name", "stat", "label") if x.get(k)} for x in (g if isinstance(g, list) else [])
              if isinstance(x, dict) and str(x.get("name") or "").strip() and x.get("stat") in GLANCE_STATS][:4]
        if ok:
            t["glance"] = ok
        else:
            t.pop("glance", None)
    q = t.get("searches")
    if q is not None:
        ok = [{k: str(x[k]).strip() for k in ("q", "label") if str(x.get(k) or "").strip()} for x in (q if isinstance(q, list) else [])
              if isinstance(x, dict) and str(x.get("q") or "").strip()]
        if ok:
            t["searches"] = ok
        else:
            t.pop("searches", None)
    ins = t.get("instruments")        # F4: the live instruments' tiles - signal names, at most 8
    if ins is not None:
        names = [str(x).strip() for x in (ins if isinstance(ins, list) else []) if isinstance(x, str) and x.strip()]
        names = list(dict.fromkeys(names))[:8]
        if names:
            t["instruments"] = names
        else:
            t.pop("instruments", None)


def _migrate_v1():
    """templates.json (all templates in one file, version 1) -> one file per template."""
    old = os.path.join(APP_DIR, "templates.json")
    if not os.path.isfile(old):
        return
    try:
        items = _read("templates.json", [])
        os.makedirs(TEMPLATE_DIR, exist_ok=True)
        for t in items:
            v2 = template_v2(t)
            path = os.path.join(TEMPLATE_DIR, v2["id"] + ".json")
            if not os.path.exists(path):
                with atomic_open(path) as f:
                    json.dump(v2, f, ensure_ascii=False, indent=1)
        os.replace(old, old + ".migrated")
    except (OSError, ValueError):
        pass


def list_templates(include_lab: bool = True) -> List[Dict[str, Any]]:
    """The user's templates, then (include_lab) the lab's that no own template of the same id replaces - the
    command line sees both; the app's route lists the lab's with the built-in ones (read-only)."""
    mine = _own_templates()
    return mine + lab_templates({t["id"] for t in mine}) if include_lab else mine


def _own_templates() -> List[Dict[str, Any]]:
    with _lock:
        _migrate_v1()
        out = []
        if os.path.isdir(TEMPLATE_DIR):
            for fn in sorted(os.listdir(TEMPLATE_DIR)):
                if not fn.lower().endswith(".json"):
                    continue
                path = os.path.join(TEMPLATE_DIR, fn)
                try:
                    if os.path.getsize(path) > TEMPLATE_MAX:
                        continue
                    with open(path, encoding="utf-8") as f:
                        t = json.load(f)
                    out.append({**template_v2(t, fn[:-5]), "file": path})
                except (OSError, ValueError):
                    out.append({"version": 2, "id": fn[:-5], "name": fn[:-5], "broken": True, "file": path, "slots": [], "tabs": []})
        return out


def save_template(tpl: Dict[str, Any], replace: bool = True) -> Dict[str, Any]:
    """Save (create or replace) a template; returns it with its id. A new template whose name is taken
    gets a free id ("Name-2")."""
    t = _validate(tpl)
    t.pop("file", None); t.pop("builtin", None)
    t["saved"] = time.time()
    with _lock:
        os.makedirs(TEMPLATE_DIR, exist_ok=True)
        tid = _slug(t["id"])
        if not replace or not tpl.get("id"):
            base, k = _slug(t["name"]), 2
            tid = base
            while os.path.exists(os.path.join(TEMPLATE_DIR, tid + ".json")):
                tid = f"{base}-{k}"; k += 1
        t["id"] = tid
        path = os.path.join(TEMPLATE_DIR, tid + ".json")
        with atomic_open(path) as f:
            json.dump(t, f, ensure_ascii=False, indent=1)
        return {**t, "file": path}


def delete_template(tid: str) -> None:
    with _lock:
        path = os.path.join(TEMPLATE_DIR, _slug(tid) + ".json")
        if os.path.isfile(path):
            os.remove(path)


def import_templates(path: str) -> List[Dict[str, Any]]:
    """A .json file with one template or a list of them (as exported) -> saved as new templates."""
    if os.path.getsize(path) > TEMPLATE_MAX * 20:
        raise ValueError("The file is too large to be a template.")
    from app.common import read_json_file
    data = read_json_file(path, "template")
    items = data if isinstance(data, list) else data.get("templates") if isinstance(data, dict) and "templates" in data else [data]
    if not isinstance(items, list) or not items or not all(isinstance(t, dict) for t in items):
        raise ValueError("This file does not hold Signal Viewer templates.")
    return [save_template({**t, "id": None}, replace=False) for t in items]


def import_newer(path: str) -> Dict[str, Any]:
    """RB-1: {"newer": {version, reads}} when a template of the file was made by a newer version (else {})."""
    from app.common import TEMPLATE_VERSION, newer_than, read_json_file
    data = read_json_file(path, "template")
    items = data if isinstance(data, list) else data.get("templates") if isinstance(data, dict) and "templates" in data else [data]
    found = [n for n in (newer_than(t, TEMPLATE_VERSION) for t in items or []) if n]
    return {"newer": max(found, key=lambda n: n["version"])} if found else {}


# ------------------------------------------------- import settings per folder
DEFAULTS = {"has_header": True, "header_row": 0, "skip_rows": 0, "delimiter": None, "time_column": "Time", "time_pairs": True, "sparse_columns": True}


def _is_default(settings: Optional[dict]) -> bool:
    if not settings:
        return True
    s = {k: settings.get(k, DEFAULTS[k]) for k in DEFAULTS}
    return all((s[k] in (None, "") and DEFAULTS[k] in (None, "Time")) or s[k] == DEFAULTS[k] for k in DEFAULTS)


def _columns(path: str, settings: Optional[dict]) -> Optional[List[str]]:
    """The names over the columns, read with the settings (the first lines only); None where the file names none."""
    from svcore.csv_loader import CSVImportSettings, preview_csv
    names = preview_csv(path, CSVImportSettings.from_dict(settings))[1]
    return names if names and names != [f"Col{i}" for i in range(len(names))] else None


def remember_import(path: str, settings: Optional[dict], text: bool = False) -> None:
    """Remember non-default CSV import settings for the file's folder; `text`: a file with a header line - its columns' names go
    with them, so the next file of the same columns is read the same way (import_same)."""
    if settings is None or _is_default(settings) or path.lower().endswith(".mat"):
        return
    if settings.get("part_rows") or settings.get("segment") is not None:    # a part of one file: no habit of the folder
        return
    folder = os.path.dirname(os.path.abspath(path))
    columns = _columns(path, settings) if text else None
    with _lock:
        prefs = _read("import_prefs.json", {})
        prefs[folder] = {k: settings.get(k) for k in DEFAULTS if k in settings}
        if columns:
            prefs[folder]["columns"] = columns
        _write("import_prefs.json", prefs)


def import_for(path: str) -> Optional[dict]:
    return _read("import_prefs.json", {}).get(os.path.dirname(os.path.abspath(path)))


def import_same(path: str) -> bool:
    """Is this file of the same columns as the one the folder's settings were chosen for? (what was chosen for it holds here too)"""
    kept = import_for(path)
    return bool(kept and kept.get("columns") and not path.lower().endswith(".mat") and _columns(path, kept) == kept["columns"])


def forget_import(path: str) -> None:
    folder = os.path.dirname(os.path.abspath(path))
    with _lock:
        prefs = _read("import_prefs.json", {})
        if prefs.pop(folder, None) is not None:
            _write("import_prefs.json", prefs)


# ------------------------------------------------------------------ UI settings (T18, F30)
# What the user chose in the app (language, theme, text size, time format, panel widths, the file
# dialog's sort and folders...): kept HERE, not in the browser's storage - the app runs on a new
# port at every start, and a browser keeps its storage per address, so it was forgotten (F30).
UI_SETTINGS = "ui_settings.json"
UI_SETTINGS_MAX = 64 * 1024          # bytes of JSON: settings, not data


def ui_settings() -> Dict[str, Any]:
    """The user's settings over the lab's defaults (RL-I): a key the user never set takes the lab's value."""
    return {**lab_settings(), **_read(UI_SETTINGS, {})}


def update_ui_settings(changes: Dict[str, Any]) -> Dict[str, Any]:
    """Merge `changes` into the settings (a key set to None is removed)."""
    with _lock:
        cur = _read(UI_SETTINGS, {})
        for k, v in changes.items():
            if v is None:
                cur.pop(str(k), None)
            else:
                cur[str(k)[:100]] = v
        if len(json.dumps(cur, ensure_ascii=False)) > UI_SETTINGS_MAX:
            raise ValueError("Settings too large.")
        _write(UI_SETTINGS, cur)
        return {**lab_settings(), **cur}
