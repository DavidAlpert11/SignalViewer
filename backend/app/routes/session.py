"""Sessions: save / load, autosave and restoring the files of a session."""

import asyncio
import json
import os
from typing import List

from fastapi import APIRouter
from pydantic import BaseModel

from app import prefs
from app.common import AUTOSAVE, SESSION_VERSION, atomic_open, fail, log, newer_than, read_autosave, read_json_file, write_autosave
from app.routes.export import _check_target
from app.store import store
from svcore.palette import TRACE_COLORS

router = APIRouter()




class SessionSave(BaseModel):
    path: str
    state: dict



@router.post("/api/session/save")
def session_save(req: SessionSave):
    path = _check_target(req.path, ".svsession")
    doc = {"format": "signalviewer-session", "version": SESSION_VERSION, "saved": __import__("datetime").datetime.now().isoformat(), **req.state}
    with_relative_paths(doc, path)
    with atomic_open(path) as f:          # O3: a failed save keeps the session that was there
        json.dump(doc, f, indent=1, ensure_ascii=False)
    prefs.add_recent(path, "session")
    return {"path": path}



class SessionLoad(BaseModel):
    path: str



@router.post("/api/session/load")
def session_load(req: SessionLoad):
    if not os.path.isfile(req.path):
        fail(404, "File not found.")
    try:
        doc = read_json_file(req.path, "session")
    except ValueError as e:              # RB-1: where it is damaged, not the parser's words
        fail(400, str(e))
    except OSError as e:
        fail(400, f"The file {os.path.basename(req.path)} could not be read: {e.strerror or e}.")
    if not isinstance(doc, dict):        # a JSON list / number: answered 500 "'list' object has no attribute 'get'"
        fail(400, f"The file {os.path.basename(req.path)} is not a valid session: it holds no session (another program's JSON?).")
    prefs.add_recent(req.path, "session")
    if doc.get("format") == "signalviewer-session":
        newer = newer_than(doc, SESSION_VERSION)     # RB-1: opened, and the page says what that means
        return {"state": find_beside(doc, req.path), "converted": False, **({"newer": newer} if newer else {})}
    if "run_paths" in doc and ("view_state" in doc or "signal_settings" in doc):
        return {"state": find_beside(convert_v2_session(doc), req.path), "converted": True}
    fail(400, "This file is not a Signal Viewer session.")


def _files_of(doc: dict) -> List[tuple]:
    """Everything a session keeps by its path: [(the dict, the key of its path)] - its recordings, the 3D files of its places
    and of the vehicles on its maps."""
    got = doc.get("ws")
    ws: dict = got if isinstance(got, dict) else {}
    models = [p.get("model") for p in ws.get("places") or [] if isinstance(p, dict)]
    models += [o.get("model") for tab in ws.get("tabs") or [] for p in tab.get("plots") or [] for o in p.get("objects") or []]
    return [(r, "path") for r in doc.get("runs") or [] if isinstance(r, dict)] + [(m, "file") for m in models if isinstance(m, dict)]


def with_relative_paths(doc: dict, session_path: str) -> dict:
    """B2 (lecturer's review): each file is also stored relative to the session's folder (`relPath`, optional), so a
    folder copied whole - to a USB stick, a share, 30 lab PCs - opens with its files. Another drive: none."""
    base = os.path.dirname(os.path.abspath(session_path))
    for r, key in _files_of(doc):
        p = r.get(key)
        if not isinstance(p, str) or not p:
            continue
        try:
            r["relPath"] = os.path.relpath(os.path.abspath(p), base).replace(os.sep, "/")
        except ValueError:                  # Windows: another drive has no relative path
            r.pop("relPath", None)
    return doc


def find_beside(doc: dict, session_path: str) -> dict:
    """B2: a file not at its stored path is looked for beside the session file - by its relative path (sessions saved
    since B2), then by its name in the session's folder - before the app says it is missing and offers Locate…
    Older sessions (no relPath) are found by name. The run's path is changed only when the file is found."""
    base = os.path.dirname(os.path.abspath(session_path))
    for r, key in _files_of(doc):
        p = r.get(key)
        if not isinstance(p, str) or not p or os.path.isfile(p):
            continue
        tries = []
        rel = r.get("relPath")
        if isinstance(rel, str) and rel:
            tries.append(os.path.normpath(os.path.join(base, rel)))
        tries.append(os.path.join(base, p.replace("\\", "/").split("/")[-1]))
        for c in tries:
            if os.path.isfile(c):
                r[key] = os.path.abspath(c)
                break
    return doc



def convert_v2_session(doc: dict) -> dict:
    """One-way import of a Signal Viewer 2.x session (layout, signals, styling, import settings).
    2.x derived signals were stored as raw numbers without a formula and are not imported."""
    paths = doc.get("run_paths", [])
    meta = doc.get("runs_meta", [])
    runs = []
    for i, p in enumerate(paths):
        m = meta[i] if i < len(meta) else {}
        runs.append({"id": f"r{i}", "path": p, "name": m.get("csv_display_name") or os.path.basename(p),
                     "importSettings": m.get("import_settings") or {}, "timeOffset": m.get("time_offset") or 0})
    settings = doc.get("signal_settings", {})
    palette = TRACE_COLORS                          # MR1: the app's palette
    color_i = [0]

    def key(k):
        if not k or ":" not in k:
            return None
        idx, name = k.split(":", 1)
        return f"r{idx}/{name}" if idx.lstrip("-").isdigit() and int(idx) >= 0 else None

    def tab_from(vs, n):
        rows, cols = int(vs.get("layout_rows", 1) or 1), int(vs.get("layout_cols", 1) or 1)
        plots = []
        for i, sp in enumerate((vs.get("subplots") or [])[: rows * cols]):
            sigs = []
            for k in sp.get("assigned_signals", []):
                if sp.get("mode") == "xy" and k == sp.get("x_signal"):
                    continue
                nk = key(k)
                if not nk:
                    continue
                st = settings.get(k, {})
                color = st.get("color") or palette[color_i[0] % len(palette)]
                color_i[0] += 1
                sigs.append({"sig": nk, "color": color, "width": st.get("line_width") or 1.5,
                             "scale": 1 if st.get("scale") is None else st.get("scale"), "offset": st.get("offset") or 0,
                             "label": st.get("display_name") or None, "state": bool(st.get("is_state"))})
            plots.append({"id": f"p{n}_{i}", "title": sp.get("title") or "", "signals": sigs,
                          "mode": sp.get("mode") or "time", "xSignal": key(sp.get("x_signal")),
                          "xyAlign": sp.get("xy_alignment") or "linear", "fftWindow": sp.get("fft_window") or "hanning",
                          "fftLog": sp.get("fft_log_scale", True), "caption": sp.get("caption") or ""})
        while len(plots) < rows * cols:
            plots.append({"id": f"p{n}_{len(plots)}", "title": "", "signals": []})
        return {"id": f"t{n}", "name": "", "rows": rows, "cols": cols, "plots": plots, "active": 0, "linkX": True}

    tabs = [tab_from(doc.get("view_state") or {}, 0)]
    for n, (tid, vs) in enumerate((doc.get("tab_view_states") or {}).items(), start=1):
        if vs:
            tabs.append(tab_from(vs, n))
    return {"format": "signalviewer-session", "version": 3, "ws": {"tabs": tabs, "activeTab": tabs[0]["id"]},
            "runs": runs, "derived": [], "ui": {}, "skippedDerived": len(doc.get("derived_signals") or {})}



# =============================================================================
# AUTOSAVE / SESSIONS
# =============================================================================

@router.get("/api/autosave")
def get_autosave():
    return read_autosave(AUTOSAVE)



@router.post("/api/autosave")
def put_autosave(state: dict):
    return write_autosave(AUTOSAVE, state)



class RestoreRequest(BaseModel):
    runs: List[dict]   # [{id, path, name, importSettings, timeOffset, tag?, color?, markHand?}]



def _give_mark(run_id: str, r: dict) -> None:
    """The saved tag and colour back, each as chosen by hand when the session says so (FX: `markHand`; a session saved
    before it has none - store._renumber then takes a tag or colour no automatic order gives as chosen)."""
    hand = r.get("markHand") or []
    store.set_mark(run_id, r.get("tag"), None, by_hand="tag" in hand)
    store.set_mark(run_id, None, r.get("color"), by_hand="color" in hand)


@router.post("/api/session/restore")
async def restore(req: RestoreRequest):
    """Re-open the files of a saved workspace, keeping their ORIGINAL ids so every
    signal reference in the saved layout stays valid. Missing files are reported."""
    restored, missing = [], []
    for r in req.runs:
        path = r.get("path")
        existing = store.runs.get(r.get("id") or "")
        if existing is not None and os.path.abspath(existing.run.file_path) == os.path.abspath(path or ""):
            # already open (browser reload while the server kept running): keep it, with the saved colour and tag (MR1:
            # a session opens with its recordings' colours even when its files were open)
            if r.get("tag") or r.get("color"):
                _give_mark(existing.id, r)
            restored.append(store.describe(existing))
            continue
        if not path or not os.path.isfile(path):
            missing.append(r)
            continue
        settings = dict(r.get("importSettings") or {})
        settings.pop("format", None)
        settings.setdefault("time_scale", 1.0)      # OR-S1: a saved work keeps the time it was saved on (its cursor,
        try:                                        # zoom and notes are on it) - no unit read from the column's name
            lr = await asyncio.to_thread(store.open_file, path, settings)
        except Exception:               # listed to the user as missing; the reason goes to the log
            log.warning("restore: %s did not open", path, exc_info=True)
            missing.append(r)
            continue
        with store._lock:
            store.runs.pop(lr.id)
            store.order.remove(lr.id)
            lr.id = r.get("id") or lr.id
            lr.name = r.get("name") or lr.name
            lr.run.time_offset = float(r.get("timeOffset") or 0)
            store.runs[lr.id] = lr
            if lr.id not in store.order:
                store.order.append(lr.id)
            store.marks.pop(lr.id, None)
            if r.get("tag") or r.get("color"):           # T46: the saved file colour and tag
                _give_mark(lr.id, r)
        restored.append(store.describe(lr))
    return {"restored": restored, "missing": missing}
