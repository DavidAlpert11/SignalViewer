"""The built-in file browser: folders, path completion, the example files."""

import json
import os
import re
import shutil
import string
import threading
from typing import Any, Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app import prefs
from app.common import UPLOAD_DIR, fail, supported_now
from app.store import store
from app.version import __version__
from svcore import example_data

router = APIRouter()




# =============================================================================
# BUILT-IN FILE BROWSER (replaces tkinter; works on every OS)
# =============================================================================

class ListDirRequest(BaseModel):
    path: Optional[str] = None
    exts: Optional[List[str]] = None
    look_for: str = ""                      # a file (a program, `bin/Program`) looked for from this folder: `here` says it is there



def _windows_drives() -> List[str]:
    """Drive letters from the OS bitmask: never touches a drive, so a disconnected network
    drive cannot stall the listing (probing A:-Z: with os.path.exists could hang for seconds)."""
    try:
        import ctypes
        mask = ctypes.windll.kernel32.GetLogicalDrives()  # type: ignore[attr-defined]  # Windows only
        return [f"{d}:\\" for i, d in enumerate(string.ascii_uppercase) if mask >> i & 1]
    except (AttributeError, OSError):   # not Windows / no kernel32: probe the letters instead
        return [f"{d}:\\" for d in string.ascii_uppercase if os.path.exists(f"{d}:\\")]



_BESIDE_STUDY = re.compile(r"(?:loop_progress.*|try|submit|envelope|round_report|round_\d+_runs)\.json")


def _wanted(exts: Optional[List[str]]):
    """Which files a listing shows: the requested extensions, else the supported data files."""
    allowed = tuple(x.lower() for x in exts) if exts else supported_now()
    if ".svstudy.json" in allowed:                   # looking for a study: what the app keeps beside one is not one
        return lambda name: name.lower().endswith(allowed) and not _BESIDE_STUDY.fullmatch(name)
    return lambda name: name.lower().endswith(allowed)



def _entry(e: "os.DirEntry", is_dir: bool) -> dict:
    st = e.stat()                       # once per entry (slow on network drives)
    return {"name": e.name, "path": e.path, "dir": is_dir,
            "size": None if is_dir else st.st_size, "mtime": st.st_mtime}



# the examples' own files: SV_EXAMPLES, else found beside the code (svcore/example_data.shipped_dir - every kind of install)
EXAMPLES = example_data.shipped_dir()

# EX (owner, 2026-12-09: "the old examples cleaned and renewed - new, orderly examples by the app's abilities"): 17
# examples, each a short finished story that gathers one area's abilities. The order here is the order of Help ->
# Examples (frontend exampleTasks.ts groups them). A set with a missing file (a trimmed install) is left out whole.
# "open" says how: "layout" = the recordings opened with the example's own template (the two .json files at the end:
# its tabs, map objects and written report, one per language - sent with the files by /prepare); "sweep" / "study" =
# the last file opened in Sweeps; "summary" = the folder of the first file summed up, a row per recording in Sweeps.
# A file that must sit beside a recording without being opened (checks.json, a .dbc, tolerances.json, a structure
# file) is not listed: /prepare copies the folder's small files, and the generators write the rest.
EXAMPLE_SETS: List[Dict[str, Any]] = [
    # --- first look
    {"id": "ardupilot", "open": "layout", "files": ["copter_flight.bin", "ardupilot/flight.template.json", "ardupilot/flight.template.he.json"]},
    {"id": "bench", "open": "layout", "files": ["bench/pump_run_08.parquet", "bench/pump_run_08.template.json", "bench/pump_run_08.template.he.json"]},
    # --- a model against its requirements and against reality
    {"id": "servoStep", "open": "layout", "files": ["simulation/servo_step.mat", "simulation/process_plant.h5",
                                                    "simulation/servo_step.template.json", "simulation/servo_step.template.he.json"]},
    # RL / student review N2: a homework - a second-order step, simulated and measured, its requirements and report
    {"id": "homework", "open": "layout", "files": ["homework/step_sim.mat", "homework/step_measured.csv",
                                                   "homework/homework.template.json", "homework/homework.template.he.json"]},
    {"id": "simVsFlight", "open": "layout", "files": ["sim_vs_flight/sim_attitude_doublets.mat", "sim_vs_flight/flight_attitude_doublets.bin",
                                                      "sim_vs_flight/sim_vs_flight.template.json", "sim_vs_flight/sim_vs_flight.template.he.json"]},
    # N13: end to end - guidance, control, actuators, navigation with its IMU, the modes; a manual phase, an INS fault
    {"id": "gncEndToEnd", "open": "layout", "files": ["gnc_end_to_end/mission_run.csv", "gnc_end_to_end/mission_run.template.json",
                                                     "gnc_end_to_end/mission_run.template.he.json"]},
    # RG4: one simulation written one file per part, in three scenarios - offered to join into one recording each
    {"id": "gncSplit", "open": "files", "files": ["gnc_split/%s_%s.csv" % (s, p) for s in ("nominal", "gusty", "faults")
                                                  for p in ("6dof", "sensors", "nav", "guidance", "control")]},
    # IN3: a multirotor inspects a bridge - the simulation and the field test of one mission, judged by site.json
    {"id": "bridgeInspection", "open": "layout", "files": ["bridge_inspection/sim_run.csv", "bridge_inspection/field_test.csv",
                                                          "bridge_inspection/bridge_inspection.template.json",
                                                          "bridge_inspection/bridge_inspection.template.he.json"]},
    {"id": "ballistics", "open": "layout", "files": ["ballistics/vacuum.csv", "ballistics/model_nominal.csv", "ballistics/radar_track.csv",
                                                     "ballistics/model_with_met.csv", "ballistics/lecture.template.json",
                                                     "ballistics/lecture.template.he.json"]},
    # --- find what went wrong
    {"id": "investigate", "open": "layout", "files": ["investigate/heavy_payload.csv", "investigate/light_payload.csv",
                                                      "investigate/heavy_payload_new_props.csv", "investigate/investigate.template.json",
                                                      "investigate/investigate.template.he.json"]},
    {"id": "engineMap", "open": "layout", "files": ["engine_dyno/dyno_sweep.csv", "engine_dyno/runup_vibration.csv",
                                                    "engine_dyno/engine_dyno.template.json", "engine_dyno/engine_dyno.template.he.json"]},
    # IV5: two runs of one pump model, one parameter changed (kt) - where did the runs part? (opened with their view;
    # the guided line opens What changed's *where two runs parted*)
    {"id": "paramChange", "files": ["param_change/pump_kt050.csv", "param_change/pump_kt055.csv"]},
    # IV9: two runs of one simulated vehicle, one goes wrong step by step - the account of how they parted
    {"id": "navFault", "files": ["nav_fault/ref.csv", "nav_fault/fault.csv"]},
    # --- bytes, messages and buses
    {"id": "serialLink", "open": "layout", "files": ["serial_link/link_tx_rx.csv", "serial_link/link_mixed.csv", "serial_link/sensor_uart.csv",
                                                     "serial_link/power_uart.csv", "serial_link/link_tx_rx_day2.csv",
                                                     "serial_link/link.template.json", "serial_link/link.template.he.json"]},
    {"id": "gpsNmea", "open": "layout", "files": ["gps_nmea/city_drive.nmea", "gps_nmea/city_drive_uart.csv",
                                                  "gps_nmea/city_drive.template.json", "gps_nmea/city_drive.template.he.json"]},
    {"id": "canBus", "open": "layout", "files": ["can_bus/vehicle.log", "can_bus/vehicle.template.json", "can_bus/vehicle.template.he.json"]},
    # --- reports
    {"id": "reportDemo", "open": "layout", "files": ["report_demo/mission_ref.csv", "report_demo/mission_gust.csv",
                                                     "report_demo/mission.template.json", "report_demo/mission.template.he.json"]},
    # --- many runs (Sweeps)
    {"id": "sweepTable", "open": "sweep", "files": ["sweeps/drone_tuning.csv", "sweeps/drone_tuning_refine.csv", "sweeps/drone_tuning.svsweep"]},
    {"id": "sweepAssumptions", "open": "sweep", "files": ["sweeps/mission_assumptions.csv", "sweeps/mission_assumptions.svsweep"]},
    # the folder of flights, and (the guide's last step) the Monte-Carlo folder of a simulation
    {"id": "folderOfFlights", "open": "summary", "files": ["folder_of_flights/measures.json", "folder_of_flights/X8-A_2026-09-02.bin",
                                                           "folder_of_flights/X8-A_2026-10-07.bin", "simulation/montecarlo/measures.json",
                                                           "simulation/montecarlo/mc_m1_f1_s1.csv"]},
    # the study opened is the last file; the three drones' study before it is the guide's last step (one gain set for all)
    {"id": "smartSweepDemo", "open": "study", "files": ["drones/drone_a.csv", "drones/drone_b.csv", "drones/drone_c.csv", "drones/drones.svstudy.json",
                                                        "smart_sweep_demo/sim.py", "smart_sweep_demo/demo.svstudy.json"]},
    # EV7: an envelope run from the app round after round - the PID stand-in for the user's program, the wrapper way,
    # a merge program, two optimizers; the study opened is the last file (an exe per run, statistics_<n>.csv).
    # "work": it writes its rounds beside it, so it opens from a copy of its own (work_copy)
    {"id": "runEnvelope", "open": "study", "work": True, "files": ["run_envelope/pid_run.py", "run_envelope/controller_run.py", "run_envelope/sweep_wrapper.py",
                                                     "run_envelope/merge_example.py", "run_envelope/my_optimizer.py",
                                                     "run_envelope/optuna_optimizer.py", "run_envelope/pid_wrapper.svstudy.json",
                                                     "run_envelope/pid.svstudy.json"]},
]



# owner, 2026-11-18: the packages carry no heavy example recordings - the app writes them on first use (svcore/
# example_data), once per version, here; the small files beside them (checks.json, measures.json...) are copied in
EXAMPLES_MADE = os.path.join(prefs.APP_DIR, "examples", __version__)
_MAKING = threading.Lock()


def _example_root(ex: Dict[str, Any]) -> Optional[str]:
    """Where an example's files are: the shipped folder when it has them all (from source: the files in git),
    else the folder they are written to - None when a file is neither shipped nor can be written here."""
    if all(os.path.isfile(os.path.join(EXAMPLES, f)) for f in ex["files"]):
        return EXAMPLES
    if all(os.path.isfile(os.path.join(EXAMPLES, f)) or example_data.can_write(f) for f in ex["files"]):
        return EXAMPLES_MADE
    return None


def _inside(path: str, folder: str) -> bool:
    p, f = os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(folder))
    return p == f or p.startswith(f.rstrip(os.sep) + os.sep)


def _example_entry(ex: Dict[str, Any], root: str) -> Dict[str, Any]:
    paths = [os.path.abspath(os.path.join(root, f)) for f in ex["files"]]
    return {"id": ex["id"], "paths": paths, **({"open": ex["open"]} if "open" in ex else {})}


def _read_json(path: str) -> Any:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class NamingRecordingRequest(BaseModel):
    parts: List[str]
    position: str = "lla"


NAMED_DIR = os.path.join(prefs.APP_DIR, "recordings")


@router.post("/api/naming/recording")
def naming_recording(req: NamingRecordingRequest):
    """MT4 (owner, 2026-12-08): a recording named the way the app finds things by itself, with the finds the user picked
    (Help ▸ Name your signals) - written to the app's folder (recordings/), its paths to open. "envelope" makes three
    runs of it (run_001..003, a little different each), the others are its columns."""
    from svcore.example_data import make_automations_example as auto
    parts = [p for p in req.parts if p in auto.PARTS]
    envelope = "envelope" in req.parts
    if req.position not in ("lla", "xyz", "ecef"):
        fail(400, f"Position '{req.position}' is not known: choose lla (lat / lon / alt), xyz (posx / posy / posz from an "
                  "origin) or ecef (posx / posy / posz from the Earth's centre).")
    if not parts and not envelope:
        fail(400, "Choose at least one thing the recording should have.")
    tag = "_".join(sorted(parts)) + (f"_{req.position}" if req.position != "lla" and ("objects" in parts or "truthnav" in parts) else "")
    try:
        if envelope:
            folder = os.path.join(NAMED_DIR, "runs_" + (tag or "basic"))
            paths = [auto.build(os.path.join(folder, f"run_{k:03d}.csv"), parts, req.position, seed=20261208 + k, variant=0.6 * (k - 2))
                     for k in (1, 2, 3)]
        else:
            paths = [auto.build(os.path.join(NAMED_DIR, f"my_recording_{tag}.csv"), parts, req.position)]
    except OSError as e:
        fail(500, f"Could not write the recording in {NAMED_DIR}: {e}. Check that the folder can be written to.")
    return {"paths": [os.path.abspath(p) for p in paths], "columns": auto.columns(parts, req.position)}


@router.get("/api/examples")
def list_examples():
    return [_example_entry(ex, root) for ex in EXAMPLE_SETS if (root := _example_root(ex))]


def work_copy(ex: Dict[str, Any], root: str) -> str:
    """EV7: an example that runs from the app writes its rounds beside its study - it opens from a copy in
    ~/.signalviewer/examples_work (the installed folder may not be writable; from source it is the repository's).
    A file already there is kept: the rounds run before are still there the next time."""
    work = os.path.join(prefs.APP_DIR, "examples_work")
    try:
        for f in ex["files"]:
            dst = os.path.join(work, f)
            if not os.path.isfile(dst):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(os.path.join(root, f), dst)     # the content only: never the install's read-only mode
    except OSError as e:
        fail(500, f"Could not copy the example to {work}: {e}. Check that this folder can be written (disk space, permissions).")
    return work


@router.post("/api/examples/sweep-case/{case}")
def sweep_case(case: str):
    """SX8: a guided example of *Run from the app* - the PID example with one choice changed (svcore/study_cases.py),
    written fresh into ~/.signalviewer/examples_work/cases/<case>: at round 1 each time, beside a copy that was worked in
    (`kept`: that one, when it has rounds)."""
    from svcore import study_cases
    if case not in study_cases.CASES:
        fail(404, f"No example '{case}'. The examples: {', '.join(study_cases.CASES)}.")
    # from the shipped files, never the runEnvelope example's work copy (that keeps a user's own edits and older files)
    ex = next(e for e in EXAMPLE_SETS if e["id"] == "runEnvelope")
    root = _example_root(ex)
    if root is None:
        fail(404, "The run_envelope example is not part of this installation: reinstall, or run from the source.")
    src = os.path.join(root, "run_envelope")
    folder = os.path.join(prefs.APP_DIR, "examples_work", "cases", case)
    try:
        folder, kept = study_cases.place(case, src, folder)
        return {**study_cases.make(case, src, folder), **({"kept": kept} if kept else {})}
    except OSError as e:
        fail(500, f"Could not write the example to {folder}: {e}. Check that this folder can be written (disk space, permissions).")


@router.post("/api/examples/{ex_id}/prepare")
def prepare_example(ex_id: str):
    """The example's files ready to open: written now if they are not yet (a second or two, once per version)."""
    ex = next((e for e in EXAMPLE_SETS if e["id"] == ex_id), None)
    root = _example_root(ex) if ex else None
    if ex is None:
        fail(404, f"There is no example '{ex_id}'.")
    if root is None:
        missing = [f for f in ex["files"] if not os.path.isfile(os.path.join(EXAMPLES, f)) and not example_data.can_write(f)]
        fail(404, f"The example {ex_id} is missing from this installation: {', '.join(missing)} not found in {EXAMPLES}. "
                  "Reinstall Signal Viewer (or run it from the source); Help > Copy error details has what is needed to report it.")
    if root == EXAMPLES_MADE:
        with _MAKING:
            try:
                for folder in sorted({os.path.dirname(f) for f in ex["files"]}):     # the small files beside them
                    src, dst = os.path.join(EXAMPLES, folder), os.path.join(EXAMPLES_MADE, folder)
                    os.makedirs(dst, exist_ok=True)
                    for name in os.listdir(src) if os.path.isdir(src) else []:
                        p = os.path.join(src, name)
                        if os.path.isfile(p) and not os.path.isfile(os.path.join(dst, name)):
                            shutil.copyfile(p, os.path.join(dst, name))   # content only (a read-only install: a
                            # copied mode left the file unwritable for its generator - EX2)
                missing = [f for f in ex["files"] if not os.path.isfile(os.path.join(EXAMPLES_MADE, f))]
                if missing:
                    example_data.write(missing, EXAMPLES_MADE)
            except OSError as e:
                gone = getattr(e, "filename", None)
                if isinstance(e, FileNotFoundError) and gone and not _inside(str(gone), EXAMPLES_MADE):
                    # a file the installation should carry (EX 1.58.1: a table the packages left out) - not the user's disk
                    fail(500, f"The example {ex_id} could not be written: this installation is missing {gone}. Reinstall "
                              "Signal Viewer (or run it from the source); Help > Copy error details has what is needed to report it.")
                fail(500, f"Could not write the example's files to {EXAMPLES_MADE}: {e}. "
                          "Check that this folder can be written (disk space, permissions) and try again.")
    if ex.get("work"):
        root = work_copy(ex, root)
    entry = _example_entry(ex, root)
    if ex.get("open") == "layout":                        # its templates, read here (the page reads no file itself)
        try:
            entry["templates"] = [_read_json(p) for p in entry["paths"] if p.endswith(".json")]
        except (OSError, ValueError) as e:
            fail(500, f"The example's layout could not be read: {e}. Run tools/make_*.py again (from source) or reinstall.")
    return entry



@router.post("/api/fs/list")
def list_dir(req: ListDirRequest):
    path = os.path.expanduser(req.path) if req.path else os.path.expanduser("~")
    if os.name == "nt" and path in ("", "/", "\\"):
        return {"path": "", "parent": None,
                "entries": [{"name": d, "path": d, "dir": True} for d in _windows_drives()]}
    path = os.path.abspath(path)
    if not os.path.isdir(path):
        fail(404, f"Folder not found: {path}. Pick a place on the left or type another path.")
    wanted = _wanted(req.exts)
    entries = []
    hidden = 0                          # files of other types: "N other files hidden" in an empty folder
    try:
        for e in os.scandir(path):
            if e.name.startswith("."):
                continue
            try:
                is_dir = e.is_dir()
                if is_dir or wanted(e.name):
                    entries.append(_entry(e, is_dir))
                else:
                    hidden += 1
            except OSError:
                continue
    except PermissionError:
        fail(403, "No permission to open this folder.")
    entries.sort(key=lambda x: (not x["dir"], x["name"].lower()))
    parent = os.path.dirname(path)
    return {"path": path, "parent": parent if parent != path else ("" if os.name == "nt" else None),
            "entries": entries, "hidden": hidden, **({"here": _here(path, req.look_for)} if req.look_for else {})}


def _here(folder: str, name: str) -> bool:
    if os.path.isabs(name):
        return False
    full = os.path.join(folder, name.replace("\\", os.sep))
    return any(os.path.isfile(full + x) for x in ("", ".exe"))


# ------------------------------------------------------------------ places (T24)
# The side column of the file dialog: folders of the open files, the user's favourites, recent
# folders, and this computer's usual places. Nothing here touches a folder that may hang (a network
# drive): drives come from the OS bitmask; the standard folders are a few isdir checks in the profile.

_STANDARD = (("desktop", ("Desktop", "שולחן העבודה")), ("documents", ("Documents", "מסמכים")),
             ("downloads", ("Downloads", "הורדות")))


def _standard_folders() -> List[Dict[str, str]]:
    home = os.path.expanduser("~")
    out = [{"id": "home", "path": home}]
    for key, names in _STANDARD:
        for base in (home, os.path.join(home, "OneDrive")):
            hit = next((os.path.join(base, n) for n in names if os.path.isdir(os.path.join(base, n))), None)
            if hit:
                out.append({"id": key, "path": hit})
                break
    lab = prefs.lab_sub("examples")          # RC2: the lab's own files (the lecturer's examples), one click away
    if lab:
        out.append({"id": "lab", "path": lab})
    return out


def _drives() -> List[str]:
    if os.name == "nt":
        return _windows_drives()
    roots: List[str] = []
    user = os.environ.get("USER") or os.path.basename(os.path.expanduser("~"))
    for base in ("/Volumes", f"/media/{user}", f"/run/media/{user}", "/media", "/mnt"):
        try:
            for e in os.scandir(base):
                if e.is_dir() and not e.name.startswith(".") and e.path != f"/media/{user}" and e.path not in roots:
                    roots.append(e.path)
        except OSError:
            continue
    return roots[:12]


@router.get("/api/fs/places")
def places():
    open_folders: List[str] = []
    for lr in list(store.runs.values()):
        fp = getattr(lr.run, "file_path", "") or ""
        d = os.path.dirname(fp)
        if d and os.path.isdir(d) and d not in open_folders and not d.startswith(UPLOAD_DIR):
            open_folders.append(d)
    return {"open": open_folders, "favourites": prefs.favourite_folders(), "recent": prefs.recent_folders(),
            "standard": _standard_folders(), "drives": _drives()}


class FavouritesRequest(BaseModel):
    paths: List[str]


@router.put("/api/fs/favourites")
def set_favourites(req: FavouritesRequest):
    """The whole list, in order (pin, unpin and reorder all send it)."""
    return {"favourites": prefs.set_favourite_folders(req.paths)}



class CompleteRequest(BaseModel):
    text: str
    base: Optional[str] = None           # the folder shown now: relative text completes from here
    exts: Optional[List[str]] = None
    limit: int = 50



def _common_prefix(names: List[str]) -> str:
    if not names:
        return ""
    lo = [n.lower() for n in names]
    k = 0
    while all(len(n) > k for n in lo) and len({n[k] for n in lo}) == 1:
        k += 1
    return names[0][:k]



@router.post("/api/fs/complete")
def complete_path(req: CompleteRequest):
    """Path autocomplete for the file browser: the folders / files whose names start with
    what was typed after the last separator (case-insensitive). `common` is the longest
    completion all matches share - what Tab fills in."""
    text = os.path.expanduser(req.text or "")
    empty: Dict[str, Any] = {"dir": None, "items": [], "common": req.text or ""}
    if not text.strip():
        return empty
    # "c:" (or a lone "c" with no folder to complete in) -> drives; with a folder shown,
    # "c" is the start of a name in that folder
    if os.name == "nt" and (re.fullmatch(r"[A-Za-z]:", text) or (re.fullmatch(r"[A-Za-z]", text) and not req.base)):
        drives = [d for d in _windows_drives() if d.lower().startswith(text.lower())]
        items: list = [{"name": d, "path": d, "dir": True} for d in drives]
        return {"dir": "", "items": items, "common": drives[0] if len(drives) == 1 else text}
    if not os.path.isabs(text) and req.base:
        text = os.path.join(req.base, text)
    seps = "\\/" if os.name == "nt" else "/"
    cut = max(text.rfind(c) for c in seps) + 1
    folder, prefix = text[:cut], text[cut:]
    if not folder or not os.path.isdir(folder):
        return empty
    wanted, low = _wanted(req.exts), prefix.lower()
    items = []
    try:
        for e in os.scandir(folder):
            if not e.name.lower().startswith(low) or (e.name.startswith(".") and not prefix.startswith(".")):
                continue
            try:
                is_dir = e.is_dir()
            except OSError:
                continue
            if is_dir or wanted(e.name):
                items.append({"name": e.name, "path": e.path + (os.sep if is_dir else ""), "dir": is_dir})
    except OSError:
        return empty
    items.sort(key=lambda x: (not x["dir"], x["name"].lower()))
    items = items[:max(1, min(req.limit, 200))]
    common = _common_prefix([i["name"] for i in items])
    if len(items) == 1:
        common_path = items[0]["path"]
    else:
        common_path = folder + (common if len(common) >= len(prefix) else prefix)
    return {"dir": folder, "items": items, "common": common_path}


# ------------------------------------------------------------------ New folder, Rename, Delete (PLAN 2026-11-16 §7b)
# The file dialog works like a browser's: a folder made where you save, a file renamed or moved to the recycle bin
# (app/trash.py - never deleted for good). Only in the user's own folders: under the home folder or on a data drive
# (another drive than the system's; /media, /mnt, /Volumes) - never the system's folders, a hidden one (the app's own
# ~/.signalviewer among them), a drive itself or the home / Desktop / Documents / Downloads folders themselves.

_BAD_CHARS = set('<>:"|?*') if os.name == "nt" else set()
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def _norm(p: str) -> str:
    return os.path.normcase(os.path.realpath(os.path.expanduser(p)))


def _under(p: str, root: str) -> bool:
    return p == root or p.startswith(root.rstrip("\\/") + os.sep)


def _own_roots() -> List[str]:
    roots = [_norm("~")]
    if os.name == "nt":
        system = (os.environ.get("SystemDrive") or "C:").upper()
        roots += [_norm(d) for d in _windows_drives() if not d.upper().startswith(system)]
    else:
        roots += [_norm(d) for d in ("/media", "/mnt", "/Volumes", "/run/media") if os.path.isdir(d)]
    return roots


def _check_own(path: str, target: bool) -> str:
    """The real path of `path` if it is in the user's own folders (else a 403 that says so). `target`: it is the
    thing renamed or deleted (not only where something is made) - a drive or a standard folder itself is refused."""
    p = _norm(path)
    root = next((r for r in _own_roots() if _under(p, r)), None)
    if root is None:
        fail(403, f"{path} is not in your own folders (your home folder or a data drive) - "
                  "Signal Viewer does not change system folders. Use your file manager for it.")
    if any(part.startswith(".") for part in os.path.relpath(p, root).split(os.sep) if part != "."):
        fail(403, f"{path} is in a hidden folder - Signal Viewer does not change hidden folders (its own settings live there).")
    home = _norm("~")
    if target:
        fixed = {home, *(_norm(s["path"]) for s in _standard_folders()), *_own_roots(), *(_norm(d) for d in _drives())}
        if p in fixed:
            fail(403, f"{path} is a drive or one of your main folders - it is not renamed or deleted from here.")
        open_files = {_norm(getattr(lr.run, "file_path", "") or "") for lr in list(store.runs.values())}
        if any(f and _under(f, p) for f in open_files):
            fail(409, f"{os.path.basename(path)} is open in Signal Viewer - close it first (File > Close), then try again.")
    return os.path.realpath(os.path.expanduser(path))


def _check_name(name: str) -> str:
    n = (name or "").strip()
    if not n or n in (".", "..") or any(c in n for c in "\\/") or any(c in _BAD_CHARS for c in n) \
            or len(n) > 255 or (os.name == "nt" and n.split(".")[0].upper() in _RESERVED):
        fail(400, f"\"{name}\" cannot be a file or folder name - use letters, digits, spaces, - and _"
                  + (", without < > : \" | ? *." if os.name == "nt" else ", without /."))
    if n.startswith("."):
        fail(400, f"\"{name}\" would be hidden (it starts with a dot) - choose a name without the dot at the start.")
    return n


class MkdirRequest(BaseModel):
    parent: str
    name: str


@router.post("/api/fs/mkdir")
def make_folder(req: MkdirRequest):
    parent = _check_own(req.parent, target=False)
    if not os.path.isdir(parent):
        fail(404, f"Folder not found: {req.parent}")
    path = os.path.join(parent, _check_name(req.name))
    if os.path.lexists(path):
        fail(409, f"{os.path.basename(path)} already exists in this folder - choose another name.")
    try:
        os.mkdir(path)
    except PermissionError:
        fail(403, f"No permission to make a folder in {parent}.")
    except OSError as e:
        fail(500, f"Could not make the folder: {e.strerror or e}.")
    return {"path": path}


class RenameRequest(BaseModel):
    path: str
    name: str


@router.post("/api/fs/rename")
def rename_entry(req: RenameRequest):
    src = _check_own(req.path, target=True)
    if not os.path.lexists(src):
        fail(404, f"Not found: {req.path} - it may have been moved or deleted; the folder is listed again.")
    dst = os.path.join(os.path.dirname(src), _check_name(req.name))
    if os.path.normcase(dst) != os.path.normcase(src) and os.path.lexists(dst):
        fail(409, f"{os.path.basename(dst)} already exists in this folder - choose another name.")
    try:
        os.rename(src, dst)
    except PermissionError:
        fail(403, f"No permission to rename {os.path.basename(src)} - is it open in another program?")
    except OSError as e:
        fail(500, f"Could not rename it: {e.strerror or e}.")
    return {"path": dst}


class DeleteRequest(BaseModel):
    path: str


@router.post("/api/fs/delete")
def delete_entry(req: DeleteRequest):
    """To the recycle bin (app/trash.py): it can be put back from there."""
    from app.trash import to_trash
    path = _check_own(req.path, target=True)
    if not os.path.lexists(path):
        fail(404, f"Not found: {req.path} - it may have been moved or deleted already.")
    try:
        where = to_trash(path)
    except PermissionError:
        fail(403, f"No permission to delete {os.path.basename(path)} - is it open in another program?")
    except OSError as e:
        fail(500, f"Could not move {os.path.basename(path)} to the recycle bin: {e.strerror or e}. Nothing was deleted.")
    return {"path": path, "trash": where}
