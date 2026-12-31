"""Files: open / locate / upload / suggest, signal lists and previews, the open runs, log health."""

import asyncio
import logging
import json
import os
import shutil
import tempfile
import time
from typing import Any, Dict, List, Optional

import numpy as np
from fastapi import APIRouter, File, UploadFile
from pydantic import BaseModel

from app import prefs
from app.common import UPLOAD_DIR, supported_now, open_paths, _log_signal_names, fail
from app.patterns import name_pattern as _name_pattern
from app.store import LoadError, store
from svcore.csv_loader import CSVImportSettings, detect_delimiter, preview_csv
from svcore.mat_loader import choose_time, read_mat_vectors

router = APIRouter()
log = logging.getLogger("signalviewer.files")




# =============================================================================
# FILES
# =============================================================================

class OpenRequest(BaseModel):
    paths: List[str]
    settings: Optional[dict] = None



@router.post("/api/files/open")
async def open_files(req: OpenRequest):
    # P4: several at once within the memory budget (app/openmany.py); never crashes on bad data
    opened, errors = await asyncio.to_thread(open_paths, req.paths, req.settings)
    return {"opened": opened, "errors": errors}



class LocateItem(BaseModel):
    name: str
    size: int
    mtime: float                     # seconds (the browser's File.lastModified / 1000)



class LocateRequest(BaseModel):
    files: List[LocateItem]



def _locate_roots() -> List[str]:
    """Where dragged files usually come from: folders of open files, recently used folders,
    the last folder of the file dialog, and the usual user folders (OneDrive included)."""
    home = os.path.expanduser("~")
    roots = [os.path.dirname(lr.run.file_path) for lr in list(store.runs.values())]
    roots += [x.get("folder", "") for x in prefs.list_recent()]
    for base in (home, os.path.join(home, "OneDrive")):
        for sub in ("Desktop", "Downloads", "Documents", "שולחן העבודה", "מסמכים", "הורדות"):
            roots.append(os.path.join(base, sub))
    roots.append(home)
    seen, out = set(), []
    for r in roots:
        r = os.path.abspath(r) if r else ""
        if r and r not in seen and os.path.isdir(r) and not r.startswith(UPLOAD_DIR):
            seen.add(r); out.append(r)
    return out



LOCATE_DEPTH = 5            # folder levels searched below each root

LOCATE_SECONDS = 4.0        # time budget PER dropped file



def locate_file(name: str, size: int, mtime: float, deadline: float) -> Optional[str]:
    """The original of a dragged file: same name, same size, same modified time (2 s tolerance
    for FAT / zip timestamps). A browser hides the real path, so it is searched: first in the
    folders you work in (open files, recent files, the file dialog's last folder), then Desktop /
    Downloads / Documents, and only last the whole profile. The search stops at the first group of
    roots that contains the file. Only a single exact match counts - never a guess; if the same
    file exists in two places (a copy of the same file) it is opened as a copy instead."""
    found: List[str] = []
    for root in _locate_roots():
        queue = [(root, 0)]
        while queue and time.time() < deadline:
            folder, depth = queue.pop(0)
            try:
                with os.scandir(folder) as it:
                    for e in it:
                        try:
                            if e.is_file(follow_symlinks=False) and e.name == name:
                                st = e.stat()
                                path = os.path.abspath(e.path)
                                if st.st_size == size and abs(st.st_mtime - mtime) <= 2.0 and path not in found:
                                    found.append(path)
                            elif depth < LOCATE_DEPTH and e.is_dir(follow_symlinks=False) and not e.name.startswith((".", "$")) \
                                    and e.name not in ("node_modules", "AppData", "Library", "__pycache__", "Windows", "Program Files", "Program Files (x86)"):
                                queue.append((e.path, depth + 1))
                        except OSError:
                            continue
            except OSError:
                continue
        if len(found) > 1:
            return None                         # ambiguous: do not guess
        if found:
            return found[0]                     # found in this root: no need to search the rest
    return None



@router.post("/api/files/locate")
async def locate_files(req: LocateRequest):
    """Drag & drop: find each dropped file's ORIGINAL on disk, so it is opened from there
    (refresh and live mode then follow edits). Unfound files are uploaded as a copy instead."""
    out: list = []
    for f in req.files:
        deadline = time.time() + LOCATE_SECONDS
        out.append(await asyncio.to_thread(locate_file, os.path.basename(f.name), f.size, f.mtime, deadline))
    return {"paths": out}



@router.post("/api/files/upload")
async def upload_files(files: List[UploadFile] = File(...)):
    """Drag & drop from the OS: the browser gives file contents, not paths."""
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    paths, skipped = [], []
    for f in files:
        name = os.path.basename(f.filename or "upload.csv")
        if not name.lower().endswith(supported_now()):
            skipped.append(name)       # reported to the user, never dropped silently
            continue
        dest_dir = tempfile.mkdtemp(dir=UPLOAD_DIR)
        dest = os.path.join(dest_dir, name)
        with open(dest, "wb") as out:
            shutil.copyfileobj(f.file, out)
        paths.append(dest)
    return {"paths": paths, "skipped": skipped}



class SuggestRequest(BaseModel):
    path: str



@router.post("/api/files/suggest")
def suggest_files(req: SuggestRequest):
    """New runs for a saved file: files in the same folder with the same extension, newest
    first; 'best' is the newest one whose name has the same pattern (run_012 -> run_013)."""
    folder, name = os.path.dirname(req.path), os.path.basename(req.path)
    ext = os.path.splitext(name)[1].lower()
    if not os.path.isdir(folder):
        return {"candidates": [], "best": None}
    pat = _name_pattern(name)
    cands: List[Dict[str, Any]] = []
    try:
        with os.scandir(folder) as it:
            for e in it:
                try:
                    if e.is_file() and e.name.lower().endswith(ext) and os.path.abspath(e.path) != os.path.abspath(req.path):
                        st = e.stat()
                        cands.append({"path": os.path.abspath(e.path), "name": e.name, "mtime": st.st_mtime,
                                      "size": st.st_size, "similar": _name_pattern(e.name) == pat})
                except OSError:
                    continue
    except OSError:
        return {"candidates": [], "best": None}
    cands.sort(key=lambda c: (not c["similar"], -c["mtime"]))
    best = next((c["path"] for c in cands if c["similar"]), None)
    return {"candidates": cands[:12], "best": best}



class SignalsRequest(BaseModel):
    path: str
    settings: Optional[dict] = None



@router.post("/api/files/signals")
def file_signals(req: SignalsRequest):
    """Signal names of a file WITHOUT loading its data (header / variable names), to check
    that a new run has what the saved layout needs."""
    if not os.path.isfile(req.path):
        fail(404, "File not found.")
    if req.path.lower().endswith((".bin", ".tlog", ".ulg")):
        try:
            return {"signals": _log_signal_names(req.path)}
        except Exception as e:
            fail(400, f"Could not read the flight log: {e}")
    if req.path.lower().endswith(".mat"):
        try:
            vectors = read_mat_vectors(req.path)
        except Exception as e:
            fail(400, f"Could not read MAT file: {e}")
        return {"signals": list(vectors.keys())}
    s = CSVImportSettings.from_dict({k: v for k, v in (req.settings or {}).items() if k != "format"})
    try:
        _rows, header = preview_csv(req.path, s, max_rows=1)
    except Exception as e:
        fail(400, f"Could not read the file: {e}")
    return {"signals": [h for h in header if h]}



class PreviewRequest(BaseModel):
    path: str
    settings: Optional[dict] = None



@router.post("/api/files/preview")
def preview(req: PreviewRequest):
    if not os.path.isfile(req.path):
        fail(404, "File not found.")
    if req.path.lower().endswith((".bin", ".tlog", ".ulg")):
        try:
            names = _log_signal_names(req.path)
        except Exception as e:
            fail(400, f"Could not read the flight log: {e}")
        return {"format": "bin", "variables": [{"name": n, "length": 0} for n in names], "timeColumn": "TimeUS", "length": 0}
    if req.path.lower().endswith(".mat"):
        try:
            vectors = read_mat_vectors(req.path)
        except Exception as e:
            fail(400, f"Could not read MAT file: {e}")
        tname, n = choose_time(vectors, (req.settings or {}).get("time_column"))
        return {"format": "mat", "variables": [{"name": k, "length": int(len(v))} for k, v in vectors.items()],
                "timeColumn": tname, "length": n}
    s = CSVImportSettings.from_dict(req.settings or {})
    rows, header = preview_csv(req.path, s, max_rows=12)
    detected = detect_delimiter(req.path, skip_rows=s.skip_rows or 0)
    return {"format": "csv", "header": header, "rows": rows, "detectedDelimiter": detected,
            "size": os.path.getsize(req.path)}



@router.get("/api/runs")
def list_runs():
    return store.list()



class GroupsBody(BaseModel):
    groups: List[dict]


@router.put("/api/groups")
def put_groups(body: GroupsBody):
    """RG1: the workspace's recordings joined from several files - all of them (idempotent); the runs after it."""
    changed = store.set_groups(body.groups)
    return {"changed": changed, "runs": store.list()}


@router.get("/api/groups/suggest")
def groups_suggest():
    """RG2: the open files that look like one recording (offered, never joined by themselves) and the recordings
    that look like different flights of the same kind."""
    return store.group_suggestions()


class OrderBody(BaseModel):
    ids: List[str]


@router.put("/api/runs/order")
def put_run_order(body: OrderBody):
    """LY4: the recordings in this order (ws.recordingOrder) - their tags and colours follow it; the runs after it."""
    changed = store.set_order(body.ids)
    return {"changed": changed, "runs": store.list()}


@router.delete("/api/runs/{run_id}")
def remove_run(run_id: str):
    store.remove(run_id)
    return {"ok": True}



class RunPatch(BaseModel):
    name: Optional[str] = None
    timeOffset: Optional[float] = None
    description: Optional[str] = None
    tag: Optional[str] = None            # T46: the file's short tag (A, B... or the user's)
    color: Optional[str] = None          # T46: "#RRGGBB"
    byHand: Optional[bool] = None        # LY4: False - given back (Undo of a close), not chosen: a new order renews it



@router.patch("/api/runs/{run_id}")
def patch_run(run_id: str, patch: RunPatch):
    try:
        if patch.name is not None:
            store.rename(run_id, patch.name)
        if patch.timeOffset is not None:
            store.set_time_offset(run_id, patch.timeOffset)
        if patch.description is not None:
            store.set_description(run_id, patch.description)
        if patch.tag is not None or patch.color is not None:
            store.get(run_id)
            store.set_mark(run_id, patch.tag, patch.color, by_hand=patch.byHand is not False)
        return store.describe(store.get(run_id))
    except KeyError:
        fail(404, "File is not open.")



class TimeAxisCheck(BaseModel):
    column: Optional[str] = None         # a signal of the file that would become its time
    spans: Optional[list] = None         # the parts of its clock as the person cut them: [[row, row after | null], ...]



@router.post("/api/runs/{run_id}/time-axis/check")
def check_time_axis(run_id: str, req: TimeAxisCheck):
    """The Time axis dialog, before anything changes: the column as a time axis (order, repeats,
    gaps, unit by its name) and what of the work computes against time."""
    try:
        return store.check_time_axis(run_id, req.column, req.spans)
    except KeyError:
        fail(404, "File is not open.")
    except LoadError as e:
        fail(400, str(e))



class ReplaceRequest(BaseModel):
    path: str



@router.post("/api/runs/{run_id}/replace")
async def replace_run(run_id: str, req: ReplaceRequest):
    try:
        lr = await asyncio.to_thread(store.replace_path, run_id, req.path)
        return store.describe(lr)
    except KeyError:
        fail(404, "File is not open.")
    except LoadError as e:
        fail(400, str(e))



@router.get("/api/runs/newer-on-disk")
def newer_on_disk():
    """Q123: open files saved again since they were read (id -> when), for the file list."""
    return store.newer_on_disk()


@router.post("/api/runs/{run_id}/reload")
async def reload_run(run_id: str):
    try:
        lr = await asyncio.to_thread(store.reload, run_id)
        return store.describe(lr)
    except KeyError:
        fail(404, "File is not open.")
    except LoadError as e:
        fail(400, str(e))



@router.get("/api/runs/{run_id}/health")
def run_health(run_id: str):
    """The automatic research of a file, by profile (CC12): the flight-log profile for ArduPilot / MAVLink / PX4 logs
    (vibration, GPS, battery, EKF, motors, board power, errors), the "Any data" profile for every file (holes in the
    numbers, oscillation, commanded / measured pairs and their steps - svcore/autocheck.py), and the user's own
    profiles (JSON files in the profiles folder whose signals match). {findings, errors, warnings, profiles}; a file with nothing to judge answers
    an empty `findings` (not an error: only a run that is not open is a 404)."""
    from app.reportparts_health import checked
    try:
        return checked(store, run_id)
    except KeyError:
        fail(404, "This file is no longer open.")


@router.get("/api/runs/{run_id}/line")
def run_line(run_id: str, lang: str = "en"):
    """WA-8: the one line over any recording - what stands out in it most and when, how many other findings, and what was
    looked at (app/run_line.py)."""
    from app.run_line import line
    try:
        return line(store, run_id, lang)
    except KeyError:
        fail(404, "This file is no longer open.")


@router.get("/api/runs/{run_id}/moving")
def run_moving(run_id: str, kind: str, n: int = 3000):
    """WA-14: the parts of a vehicle that move in this recording (surfaces, rotors, wheels), found by their names: the
    model's node, the axis and its angle in degrees at the times `t` (not wrapped). An empty `parts`: nothing moves."""
    from app.scene3d import moving_of
    try:
        run = store.get(run_id).run
        off = float(run.time_offset or 0.0)
        t = np.linspace(float(run.start_time) + off, float(run.end_time) + off, max(2, min(int(n), 20000)))
        parts = moving_of(store, run_id, kind, t)
    except KeyError:
        fail(404, "This file is no longer open.")
    return {"t0": float(t[0]), "t1": float(t[-1]), "parts": [{**p, "deg": np.round(p["deg"], 2).tolist()} for p in parts]}


class ThresholdsBody(BaseModel):
    thresholds: dict
    note: str = ""
    vehicle: Optional[str] = None                 # REV B3: the kind of vehicle the thresholds are of


def _thresholds_answer(run_id: str) -> dict:
    from app import thresholds
    from svcore import thresholds as lm
    path = thresholds.recording_of(store, run_id)
    res = thresholds.for_run(store, run_id)
    own = lm.own_file(path) if path else None
    return {**thresholds.public(res), "thresholds": res["values"], "defaults": lm.DEFAULTS, "canKeep": bool(path),
            "own": bool(own and res["file"] and os.path.abspath(own) == os.path.abspath(res["file"])),
            "fileThresholds": lm.load(res["file"])["values"] if res["file"] and not res["error"] else None,
            "fileVehicle": lm.load(res["file"])["vehicle"] if res["file"] and not res["error"] else None,
            "wouldWrite": res["file"] or own}


@router.get("/api/runs/{run_id}/thresholds")
def run_thresholds(run_id: str):
    """The thresholds the automatic checks judge this file by (svcore/thresholds.py): the defaults, the user's Settings over
    them, the recording's thresholds file (`<name>.thresholds.json`, or `thresholds.json` in its folder) over both. {thresholds, defaults,
    file, own, fileThresholds, error, note, changed: {name: {value, default, from}}, canKeep, wouldWrite}."""
    if run_id not in store.runs:
        fail(404, "This file is no longer open.")
    return _thresholds_answer(run_id)


@router.put("/api/runs/{run_id}/thresholds")
def run_thresholds_keep(run_id: str, body: ThresholdsBody):
    """Keep thresholds with the recording: written to its thresholds file (the one it has, else `<name>.thresholds.json` beside
    it) - every threshold, so the file judges the same on any computer and in the command line."""
    from app import thresholds
    from svcore import thresholds as lm
    if run_id not in store.runs:
        fail(404, "This file is no longer open.")
    path = thresholds.recording_of(store, run_id)
    if not path:
        fail(400, "This is not a recording on the disk (a derived file, a script's output, a live link) - there is no place to keep a thresholds file beside it.")
    target = lm.file_for(path) or lm.own_file(path)
    try:
        lm.save(target, body.thresholds, body.note, body.vehicle)
    except ValueError as e:
        fail(400, str(e))
    except OSError as e:
        fail(400, f"Cannot write {target}: {e.strerror or e} - is the folder read-only?")
    return _thresholds_answer(run_id)


@router.delete("/api/runs/{run_id}/thresholds")
def run_thresholds_remove(run_id: str):
    """Remove the recording's thresholds file: the user's Settings judge it again."""
    from app import thresholds
    from svcore import thresholds as lm
    if run_id not in store.runs:
        fail(404, "This file is no longer open.")
    cur = lm.file_for(thresholds.recording_of(store, run_id))
    if cur:
        try:
            os.remove(cur)
        except OSError as e:
            fail(400, f"Cannot remove {cur}: {e.strerror or e}.")
    return _thresholds_answer(run_id)


class NamesBody(BaseModel):
    pairs: list = []
    notPairs: list = []
    ignore: list = []
    states: list = []
    note: str = ""


def _names_answer(run_id: str) -> dict:
    """REV-S3: the recording's names file and what was found with it - each pair the guesser found or the file named"""
    from app.names import names_of
    from app.thresholds import recording_of
    from svcore import names as nm
    from svcore import reportparts as rp
    path = recording_of(store, run_id)
    n = names_of(store, run_id)
    run = store.runs[run_id].run
    ids = [f"{run_id}/{k}" for k, sg in run.signals.items() if not sg.labels]
    cut = len(run_id) + 1
    found = [{"setpoint": p["setpoint"][cut:], "measured": p["measured"][cut:], "by": p.get("by", "guess")}
             for p in rp.setpoint_pairs(ids)]
    own = nm.own_file(path) if path else None
    return {"file": n["file"], "error": n["error"], "note": n["note"], "pairs": [list(p) for p in n["pairs"]],
            "notPairs": [list(p) for p in n["notPairs"]], "ignore": list(n["ignore"]), "states": list(n["states"]),
            "roles": dict(n.get("roles") or {}), "objects": list(n.get("objects") or []), "units": dict(n.get("units") or {}), "reference": n.get("reference") or None, "origin": n.get("origin"),
            "found": found, "canKeep": bool(path),
            "own": bool(own and n["file"] and os.path.abspath(own) == os.path.abspath(n["file"])),
            "wouldWrite": n["file"] or own}


@router.get("/api/runs/{run_id}/names")
def run_names(run_id: str):
    """REV-S3: what was guessed from this file's signal names (the commanded / measured pairs) and its names file's
    corrections (`<name>.names.json` beside it, or `names.json` in its folder). {found: [{setpoint, measured, by:
    guess|names}], pairs, notPairs, file, own, error, canKeep, wouldWrite}."""
    if run_id not in store.runs:
        fail(404, "This file is no longer open.")
    return _names_answer(run_id)


@router.put("/api/runs/{run_id}/names")
def run_names_keep(run_id: str, body: NamesBody):
    """Keep the corrections with the recording: written to its names file (the one it has, else `<name>.names.json`)."""
    from app.thresholds import recording_of
    from svcore import names as nm
    if run_id not in store.runs:
        fail(404, "This file is no longer open.")
    path = recording_of(store, run_id)
    if not path:
        fail(400, "This is not a recording on the disk (a derived file, a script's output, a live link) - there is no place to keep a names file beside it.")
    target = nm.file_for(path) or nm.own_file(path)
    ok = lambda ps: all(isinstance(p, list) and len(p) >= 2 and all(isinstance(x, str) for x in p[:2]) for p in ps)
    if not ok(body.pairs) or not ok(body.notPairs):
        fail(400, "pairs and notPairs are lists of [command, response] signal names.")
    if not all(isinstance(x, str) for x in [*body.ignore, *body.states]):
        fail(400, "ignore and states are lists of signal names.")
    try:
        nm.save(target, body.pairs, body.notPairs, body.note, body.ignore, body.states)
    except OSError as e:
        fail(400, f"Cannot write {target}: {e.strerror or e} - is the folder read-only?")
    return _names_answer(run_id)


class AsideBody(BaseModel):
    code: str
    signals: list = []
    name: Optional[str] = None                    # a user rule's name (code "rule")
    here: bool = False                            # this recording only; else never for these signals
    remove: bool = False                          # take it back


@router.post("/api/runs/{run_id}/names/aside")
def run_names_aside(run_id: str, body: AsideBody):
    """OR-N2: a finding set aside - *Not a problem here* (this recording) or *Never for this signal* - written to the
    recording's names file (or taken back: `remove`). The automatic check then counts it apart."""
    from app.thresholds import recording_of
    from svcore import names as nm
    if run_id not in store.runs:
        fail(404, "This file is no longer open.")
    path = recording_of(store, run_id)
    if not path:
        fail(400, "This is not a recording on the disk (a derived file, a script's output, a live link) - there is no place to keep a names file beside it.")
    target = nm.file_for(path) or nm.own_file(path)
    entry = {"code": body.code, "signals": [str(x) for x in body.signals], "name": body.name,
             "file": os.path.basename(path) if body.here else None}
    try:
        nm.set_aside(target, entry, body.remove)
    except nm.NamesError as e:
        fail(400, str(e))
    except OSError as e:
        fail(400, f"Cannot write {target}: {e.strerror or e} - is the folder read-only?")
    return _names_answer(run_id)


class NamedObject(BaseModel):
    object: dict
    remove: bool = False


@router.post("/api/runs/{run_id}/names/object")
def run_names_object(run_id: str, body: NamedObject):
    """REV-S3: an object defined by its signals' names (Objects ▸ Advanced… ▸ Keep with the recording) written to the
    recording's names file - found on every recording with those names, by the app, the report and the command line."""
    from app.thresholds import recording_of
    from svcore import names as nm
    if run_id not in store.runs:
        fail(404, "This file is no longer open.")
    path = recording_of(store, run_id)
    if not path:
        fail(400, "This is not a recording on the disk (a derived file, a script's output, a live link) - there is no place to keep a names file beside it.")
    target = nm.file_for(path) or nm.own_file(path)
    try:
        nm.set_object(target, body.object, body.remove)
    except nm.NamesError as e:
        fail(400, str(e))
    except OSError as e:
        fail(400, f"Cannot write {target}: {e.strerror or e} - is the folder read-only?")
    return _names_answer(run_id)


class OriginBody(BaseModel):
    origin: Optional[List[float]] = None          # [lat, lon, alt]; None: taken back


@router.post("/api/runs/{run_id}/names/origin")
def run_names_origin(run_id: str, body: OriginBody):
    """GEN 7: where a recording in local metres started, typed by a person - kept in its names file: the map, the navigation
    and the report place it there from then on."""
    from svcore import names as nm
    return _keep_in_names(run_id, lambda target: nm.set_origin(target, body.origin))


class ReferenceBody(BaseModel):
    reference: Optional[str] = None               # an object's name; None: the usual choice again


@router.post("/api/runs/{run_id}/names/reference")
def run_names_reference(run_id: str, body: ReferenceBody):
    """What the navigation of this recording is compared with (svcore/reference.py's choice corrected): kept in its names
    file, so the map, the checks, the report and the command line all compare with it."""
    from svcore import names as nm
    return _keep_in_names(run_id, lambda target: nm.set_reference(target, body.reference))


def _keep_in_names(run_id: str, put):
    """Something of a recording written into its names file (`put(path)`), and the names as they are then."""
    from app.thresholds import recording_of
    from svcore import names as nm
    if run_id not in store.runs:
        fail(404, "This file is no longer open.")
    path = recording_of(store, run_id)
    if not path:
        fail(400, "This is not a recording on the disk (a derived file, a script's output, a live link) - there is no place to keep a names file beside it.")
    target = nm.file_for(path) or nm.own_file(path)
    try:
        put(target)
    except nm.NamesError as e:
        fail(400, str(e))
    except OSError as e:
        fail(400, f"Cannot write {target}: {e.strerror or e} - is the folder read-only?")
    return _names_answer(run_id)


@router.get("/api/runs/{run_id}/history")
def run_history(run_id: str):
    """OR-N4 / OR-N5: this recording against the last one with the same signals (what changed, which findings are
    new), the rows of its kind (the trend) and when each finding began. {kept, previous, changes, newFindings, rows,
    began, good, goodRuns, goodNeeded}; kept false for what is not a file on the disk."""
    from app import history as ah
    if run_id not in store.runs:
        fail(404, "This file is no longer open.")
    return ah.since_last(store, run_id)


class GoodBody(BaseModel):
    good: bool = True


@router.post("/api/runs/{run_id}/history/good")
def run_history_good(run_id: str, body: GoodBody):
    """OR-N3: mark this recording a good run (or not) - the good runs of a kind are its baseline"""
    from app import history as ah
    from svcore import history as hi
    if run_id not in store.runs:
        fail(404, "This file is no longer open.")
    row = ah.row_of(store, run_id)
    if not row:
        fail(400, "This is not a recording on the disk (a derived file, a script's output, a live link) - it has no place in the history.")
    ah.since_last(store, run_id)                         # its row first, when it has none yet
    hi.mark_good(row["path"], body.good, ah.table_path())
    return ah.since_last(store, run_id)


@router.delete("/api/runs/{run_id}/names")
def run_names_remove(run_id: str):
    """Remove the recording's names file: the names are guessed again."""
    from app.thresholds import recording_of
    from svcore import names as nm
    if run_id not in store.runs:
        fail(404, "This file is no longer open.")
    cur = nm.file_for(recording_of(store, run_id))
    if cur:
        try:
            with open(cur, encoding="utf-8") as f:
                old = json.load(f)
        except (OSError, ValueError):
            old = None
        rest = {k: v for k, v in old.items() if k not in ("kind", "version", "pairs", "notPairs", "ignore", "states", "note") and v} \
            if isinstance(old, dict) else {}
        try:
            if rest:                                      # what else it keeps (set-aside findings, units) stays
                nm.save(cur, [], [])
            else:
                os.remove(cur)
        except OSError as e:
            fail(400, f"Cannot remove {cur}: {e.strerror or e}.")
    return _names_answer(run_id)


@router.get("/api/runs/{run_id}/checks-file")
async def run_checks_file(run_id: str, lang: Optional[str] = None):
    """The checks file kept with a recording (`<name>.checks.json`, or `checks.json` in its folder - what
    `signalviewer-cli check --checks` reads), run on the open file: the window shows the verdict CI gives.
    {file: null} when there is none. `lang`: the requirements' names in the app's language where the file has them.
    `answers`: what was not met, as it is drawn on its signal (app/on_the_line.py)."""
    from app.checks import ChecksError, checks_file_for, in_language, load_checks, run_checks
    lr = store.runs.get(run_id)
    if lr is None:
        fail(404, "This file is no longer open.")
    path = lr.run.file_path
    cf = checks_file_for(path) if path else None
    if not cf:
        return {"file": None, "results": []}
    try:
        checks = in_language(load_checks(cf), lang)
    except ChecksError as e:
        return {"file": cf, "error": str(e), "results": []}
    res = await asyncio.to_thread(run_checks, path, checks, store, run_id)
    if not any(r["status"] in ("pass", "fail") for r in res["results"]):
        return {"file": None, "results": []}         # a folder's checks file made for other recordings
    from app.on_the_line import answers, card
    for r, c in zip(res["results"], checks):
        r["said"] = card(r, c, lang)
    return {**res, "file": cf, "answers": answers(res["results"], checks, lang)}      # times as on the plots: the store's signals carry the offset



class BesideBody(BaseModel):
    kind: str
    path: str = ""                       # a file to copy beside the recording; "" - write one from what was set in the window
    replace: bool = False
    limits: List[dict] = []              # checks: [{signal, lo, hi, scale, offset}]
    places: List[dict] = []              # site: the map's places
    like: Optional[dict] = None          # like (places like a shape): {name, signal, at_most | at_least}, with its shape
    shape: Optional[dict] = None
    drop: str = ""                       # like: the name of a kept check to take out again (Undo, a condition deleted)
    dry: bool = False                    # like, drop: only say which files have it


@router.get("/api/runs/{run_id}/beside")
def beside_files(run_id: str):
    """The files beside a recording that it is judged by (app/beside.py): {checks, site, model: {file, error?}, stem}."""
    from app import beside
    if run_id not in store.runs:
        fail(404, "This file is no longer open.")
    return beside.state(store.get(run_id).run)


@router.post("/api/runs/{run_id}/beside")
async def put_beside(run_id: str, body: BesideBody):
    """Copy a checks / site / model file beside a recording, or write one there from what was set in the window. The answer
    carries the recording as it is described now (a site file says where its local metres start)."""
    from app import beside
    if run_id not in store.runs or body.kind not in (*beside.KINDS, "like"):
        fail(404, "This file is no longer open.")
    lr = store.get(run_id)

    def work():
        if body.kind == "like":
            return beside.drop_like(lr.run, body.drop, body.dry) if body.drop else beside.save_like(lr.run, body.like or {}, body.shape or {})
        if body.path:
            return beside.use(lr.run, body.kind, body.path, body.replace)
        return beside.save_checks(lr.run, body.limits) if body.kind == "checks" else beside.save_site(lr.run, body.places) if body.kind == "site" \
            else beside.save_model(lr.run, store, run_id)
    try:
        got = await asyncio.to_thread(work)
    except beside.BesideError as e:
        fail(400, str(e))
    return {**got, "run": store.describe(lr)}


@router.get("/api/runs/{run_id}/quality")
async def run_quality_route(run_id: str):
    """26.U7: the data-quality summary of a file's signals (missing values, gaps, repeated or backwards
    time stamps, rate changes) - checked once per file as read (kept until it is read again)."""
    from svcore.quality import run_quality
    lr = store.runs.get(run_id)
    if lr is None:
        fail(404, "This file is no longer open.")
    run = lr.run
    hit = getattr(lr, "_quality", None)
    if hit is not None and hit[0] is run:
        return hit[1]

    def work():
        from svcore.bytestream import is_byte_stream

        def kind(name, s, t):
            if store.is_state(f"{run_id}/{name}"):
                return True
            return "stream" if is_byte_stream(name, t, s.data) else False
        items = ((name, t, s.data, kind(name, s, t))
                 for name, s in list(run.signals.items()) for t in [s.time if s.time is not None else run.time])
        res = run_quality(items)
        res["sorted"] = bool((lr.load_report or {}).get("sorted"))     # the CSV reader put rows in time order
        return res
    res = await asyncio.to_thread(work)
    lr._quality = (run, res)             # type: ignore[attr-defined]
    return res



@router.get("/api/runs/{run_id}/log")
def run_log(run_id: str):
    """Parameters and events (messages, mode changes, events, errors) of a flight log."""
    info = store.log_info(run_id)
    if info is None:
        fail(404, "This file has no flight-log parameters or messages.")
    # 1.21: the hardware the log describes (ArduPilot: devices, frame, board) - svcore/hardware.py
    fl = getattr(store.get(run_id).run, "_flightlog", None)
    if fl is not None and getattr(fl, "params", None) and any(k.startswith(("INS_", "COMPASS_", "FRAME_")) for k in fl.params):
        try:
            from svcore.hardware import hardware
            info = {**info, "hardware": hardware(dict(fl.params), list(getattr(fl, "texts", []) or []), info.get("firmware"))}
        except Exception:                           # a summary that fails must not hide the log
            log.warning("hardware summary failed", exc_info=True)
    return info
