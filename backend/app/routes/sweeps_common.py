"""W14 / W15: one parameter set for many sweep tables, and the next runs to try - the study file's
routes (svcore/study.py). The shapes are the W0 contract (tests/fixtures/sweeps/,
backend/tests/test_study_contract.py)."""
import glob
import json
import os
import re
from typing import Any, Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app import prefs
from app.common import fail
from svcore import study as studies
from svcore import launcher, loop, next_sets, ready_tables, run_pool, study_check, study_files, study_move, study_pack, study_save, study_templates, sweep, sweeps_common
from svcore.atomic import read_text

router = APIRouter()


class StudyReq(BaseModel):
    study_path: Optional[str] = None       # a saved .svstudy.json
    study: Optional[Dict[str, Any]] = None  # or the panel's study as it is now (unsaved edits); relative paths
                                           # are then read against study_path's folder (or `folder`)
    folder: Optional[str] = None
    write: bool = False                    # next-runs: write the round's files and the history (as `study next`)


def study_of(req: StudyReq) -> studies.Study:
    """The study a request names: its dict (with the saved file's place for relative paths) or the file."""
    if req.study_path and os.path.isfile(req.study_path):
        from svcore import loop
        loop.settle(req.study_path)            # U1: a round whose runner is gone is stopped, the moment it is asked about
    try:
        if req.study is not None:
            base = req.study_path or (os.path.join(req.folder, "study" + studies.STUDY_SUFFIX) if req.folder else "")
            return studies.loads(json.dumps(req.study), os.path.abspath(base) if base else "")
        if req.study_path:
            return studies.load(req.study_path)
    except (OSError, ValueError) as e:
        fail(400, f"The study could not be read: {e}")
    fail(400, "No study: send study_path or study.")


@router.post("/api/sweeps/common")
def common(req: StudyReq):
    """W14: the ranked table of the shared values (svcore/sweeps_common.py)."""
    s = study_of(req)
    try:
        return sweeps_common.rank(s)
    except sweeps_common.StudyError as e:
        fail(400, str(e))


@router.post("/api/sweeps/study/head")
def study_head(req: StudyReq):
    """W9: the head of the study's conclusion (svcore/sweep/headline.py) - what the card of the best run prints while no table is open."""
    from svcore.sweep.from_study import conclusion_of_study
    try:
        c = conclusion_of_study(study_of(req))
        # best: the combination the head stars - of several that give the same, the ranking's first may be another one
        return {"head": c["head"], "best": (c.get("best") or {}).get("values")}
    except (sweeps_common.StudyError, ValueError) as e:
        fail(400, str(e))


class NextReq(StudyReq):
    as_shown: bool = False                 # RN-2: the round Next runs' table shows (any strategy, the user's changes in it)
    shown: Optional[str] = None            # the proposal that table showed: another one now is said, not written


@router.post("/api/sweeps/next-runs")
def next_runs(req: NextReq):
    """W15: the next batch of candidate values of S, expanded to their runs; `write` also writes the round's
    files and the history into the saved study (as `study next`)."""
    s = study_of(req)
    if req.write and not s.path:
        fail(400, "Save the study first: the round's files are written next to it.")
    if req.write and req.study is not None and os.path.isfile(s.path):
        # the round goes into the file: its rounds are the file's, never those of the copy that was sent (E2)
        saved = study_of(StudyReq(study_path=s.path))
        s.history, s.base = saved.history, saved.base
    try:
        if req.write:
            with loop.runner(s):           # E2: a round is written by one program at a time
                return loop.write_next(s, req.shown) if req.as_shown else next_sets.next_runs(s, write=True)
        return next_sets.next_runs(s)
    except (sweeps_common.StudyError, launcher.LauncherError) as e:
        fail(400, str(e))


class PoolReq(StudyReq):
    pick: Optional[Dict[str, Any]] = None  # {how: all | first | spread | where, n, where}: what a round would take
    preview: int = 20


@router.post("/api/sweeps/pool")
def pool(req: PoolReq):
    """EV1: the envelope as a pool - how many sets and runs, how many left, each parameter (continuous: no count),
    and what a pick would take (a preview); the page never lists the envelope itself (svcore/run_pool.py)."""
    s = study_of(req)
    try:
        return run_pool.summary(s, max(0, min(200, req.preview)), req.pick)
    except run_pool.PoolError as e:
        fail(400, str(e))


class MappingReq(BaseModel):
    paths: Dict[str, List[str]]            # table id -> its files (or globs), absolute


@router.post("/api/sweeps/mapping")
def mapping(req: MappingReq):
    """W14: the columns of each table, the names proposed to pair across tables, and the guessed roles."""
    cols: Dict[str, List[str]] = {}
    roles: Dict[str, Dict[str, str]] = {}
    for tid, paths in req.paths.items():
        files = sorted({f for p in paths for f in (glob.glob(p) if any(c in p for c in "*?[") else [p]) if os.path.isfile(f)})
        if not files:
            fail(400, f"Table {tid}: no file found ({', '.join(paths)}).")
        df = sweeps_common.read_table_files(files[:1])
        cols[tid] = [str(c) for c in df.columns]
        roles[tid] = sweeps_common.guessed_roles(df)
    return {"columns": cols, "roles": roles, "mapping": sweeps_common.propose_mapping(cols)}


class SaveReq(BaseModel):
    path: str
    study: Dict[str, Any]
    template: Optional[str] = None          # EV7: a study started from this template - its files written beside it
    base: Optional[Dict[str, Any]] = None   # E2: the study as it was read from this file - what others wrote since is kept
    prefer: Optional[str] = None            # a setting changed on both sides: "mine" | "theirs" (none: asked, nothing written)
    was: Optional[str] = None               # Save as: the study's file until now
    rounds: Optional[str] = None            # ... and what of its rounds goes along: "take" | "leave" | "none"


@router.post("/api/sweeps/study/save")
def save_study(req: SaveReq):
    """W14: write the panel's study to a .svstudy.json (unknown keys kept); a study started from a template gets the
    template's files beside it (EV7: never over a file already there). With `base`, what another program wrote since is
    kept (study_save.save_edits): the answer holds the study as saved, or `conflicts` - the settings changed on both sides -
    and nothing written. Without it the file is written as sent."""
    path = req.path if req.path.endswith(studies.STUDY_SUFFIX) else req.path + studies.STUDY_SUFFIX
    try:
        if req.prefer not in (None, "mine", "theirs"):
            fail(400, "prefer: mine or theirs.")
        out = study_save.save_edits(path, req.study, req.base, req.prefer, was=req.was or "", rounds=req.rounds or "")
        written = study_templates.write_companions(req.template, os.path.dirname(out["path"])) if req.template and out["saved"] else []
        if out["saved"]:
            prefs.add_recent_study(out["path"])
        return {**out, "written": written, "stamp": studies.stamp(out["path"])}
    except study_templates.TemplateError as e:
        fail(400, str(e))
    except (OSError, ValueError) as e:
        fail(400, f"The study could not be saved: {e}")


class SaveAsReq(BaseModel):
    was: str                                # the study's file
    path: str                               # where *Save as* would write it
    study: Dict[str, Any]


@router.post("/api/sweeps/study/save-as/preview")
def save_as_preview(req: SaveAsReq):
    """The question of *Save as* into another folder: {rounds, done, files, bytes, other_folder} (svcore/study_move.py)."""
    path = req.path if req.path.endswith(studies.STUDY_SUFFIX) else req.path + studies.STUDY_SUFFIX
    try:
        return study_move.preview(req.was, path, req.study)
    except (OSError, ValueError) as e:
        fail(400, f"The study could not be read: {e}")


class PackReq(BaseModel):
    study_path: str                         # the study's file
    study: Dict[str, Any]                   # as it is in hand
    target: str = ""                        # the zip to write; "": only say what each way would hold
    results: bool = True


@router.post("/api/sweeps/study/pack")
def study_packed(req: PackReq):
    """*Pack the study to send*: one zip with relative paths (svcore/study_pack.py); what could not go in is listed."""
    try:
        if not req.target:
            return study_pack.preview(req.study_path, req.study)
        return study_pack.pack(req.study_path, req.study, req.target, req.results)
    except (OSError, ValueError) as e:
        fail(400, f"The study could not be packed: {e}")


# ------------------------------------------------------------------ EV7: study templates

def _study_templates_dir() -> str:
    return os.path.join(prefs.APP_DIR, "study_templates")


def _example_studies() -> List[str]:
    from app.routes.fs import EXAMPLES
    return [os.path.join(EXAMPLES, "run_envelope", f) for f in ("pid.svstudy.json", "pid_wrapper.svstudy.json")]


@router.get("/api/sweeps/study/templates")
def study_template_list():
    """The study templates: the examples' studies that run from the app, the lab's (RC2), then the user's own."""
    return {"templates": study_templates.listing(_study_templates_dir(), _example_studies(), prefs.lab_sub("study_templates")),
            "folder": _study_templates_dir()}


class StudyTemplateSaveReq(BaseModel):
    name: str
    study: Dict[str, Any]
    study_path: Optional[str] = None        # the study's file: the scripts it runs from its folder go into the template


@router.post("/api/sweeps/study/templates/save")
def study_template_save(req: StudyTemplateSaveReq):
    folder = os.path.dirname(os.path.abspath(req.study_path)) if req.study_path else None
    try:
        path = study_templates.save(_study_templates_dir(), req.name, req.study, folder, req.study_path or "")
    except study_templates.TemplateError as e:
        fail(400, str(e))
    except OSError as e:
        fail(400, f"The template could not be written to {_study_templates_dir()}: {e}. Check that the folder can be written.")
    return {"path": path, **study_template_list()}


class StudyTemplateReq(BaseModel):
    path: str


@router.post("/api/sweeps/study/templates/start")
def study_template_start(req: StudyTemplateReq):
    """A new study from a template (not saved yet): the study, and the names of the files saved beside it later."""
    try:
        r = study_templates.start(req.path)
    except study_templates.TemplateError as e:
        fail(400, str(e))
    return {"study": r["study"], "files": sorted(r["files"])}


@router.post("/api/sweeps/study/templates/delete")
def study_template_delete(req: StudyTemplateReq):
    """One of the user's templates removed (the examples' are not the user's to delete)."""
    path = os.path.abspath(req.path)
    if os.path.dirname(path) != os.path.abspath(_study_templates_dir()) or not path.endswith(studies.STUDY_SUFFIX):
        fail(400, "Only your own study templates can be deleted (those in the study templates folder).")
    try:
        os.remove(path)
    except OSError as e:
        fail(400, f"The template could not be deleted: {e}")
    return study_template_list()


# ------------------------------------------------------------------ SM-E15: the columns' definition as a file / a template

COLUMNS_MAX = 2_000_000


def _user_dir(kind: str) -> str:
    """The folder of the user's own templates of one kind, in the app's folder (~/.signalviewer/<kind>)."""
    return os.path.join(prefs.APP_DIR, kind)


def _user_template(kind: str, ext: str, name: Optional[str]) -> str:
    """The file of one of the user's templates by its name - the name checked, so it is only ever inside the folder."""
    name = (name or "").strip()
    if not name or name in (".", "..") or any(c in name for c in '<>:"/\\|?*') or any(ord(c) < 32 for c in name) or len(name) > 100:
        fail(400, 'Give the template a name without < > : " / \\ | ? * (at most 100 characters).')
    return os.path.join(_user_dir(kind), name + ext)


def _columns_dir() -> str:
    return _user_dir("column_templates")


@router.get("/api/sweeps/columns/templates")
def columns_templates():
    """The user's own templates of the Columns step (CSV files: frontend sweeps/columnsFile.ts)."""
    d = _columns_dir()
    names = sorted((f[:-4] for f in os.listdir(d) if f.lower().endswith(".csv")), key=str.lower) if os.path.isdir(d) else []
    return {"folder": d, "templates": [{"name": n, "path": os.path.join(d, n + ".csv")} for n in names]}


class ColumnsFileReq(BaseModel):
    path: Optional[str] = None              # a file the user chose
    name: Optional[str] = None              # or a template by its name
    text: Optional[str] = None


def _columns_path(req: ColumnsFileReq) -> str:
    if req.path:
        return os.path.abspath(req.path)
    return _user_template("column_templates", ".csv", req.name)


@router.post("/api/sweeps/columns/save")
def columns_save(req: ColumnsFileReq):
    path = _columns_path(req)
    if req.path and not path.lower().endswith(".csv"):
        path += ".csv"
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8-sig", newline="") as f:      # Excel reads Hebrew names only with a BOM
            f.write((req.text or "").replace("\n", "\r\n"))
    except OSError as e:
        fail(400, f"The columns could not be saved to {path}: {e.strerror or e}. Close the file if Excel has it open, or choose another folder.")
    return {"path": path, **columns_templates()}


@router.post("/api/sweeps/columns/load")
def columns_load(req: ColumnsFileReq):
    """A columns file's text; of a study file (.svstudy.json), the study - its columns are taken from it."""
    path = _columns_path(req)
    try:
        if path.endswith(studies.STUDY_SUFFIX):
            return {"path": path, "text": None, "study": studies.to_dict(studies.load(path))}
        if os.path.getsize(path) > COLUMNS_MAX:
            fail(400, f"{path} is too big to be a list of columns: a table of results opens in Data.")
        with open(path, "rb") as f:
            raw = f.read()
    except (OSError, ValueError) as e:
        fail(400, f"{path} could not be read: {e}")
    try:
        text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1255", errors="replace")                     # Excel's plain CSV in Hebrew Windows
    return {"path": path, "text": text, "study": None}


@router.post("/api/sweeps/columns/delete")
def columns_delete(req: ColumnsFileReq):
    """One of the user's column templates removed (by name: only inside their folder)."""
    try:
        os.remove(_columns_path(ColumnsFileReq(name=req.name)))
    except OSError as e:
        fail(400, f"The template could not be deleted: {e}")
    return columns_templates()


# ------------------------------------------------------------------ SM-E19: a command kept as a template ("My commands")

COMMAND_WAY_KEYS = ("run_as", "submit_returns", "poll", "cancel", "by_number", "pairs_exclude")


def _full_path(p: str) -> bool:
    return bool(re.match(r"^([A-Za-z]:[\\/]|[\\/])", p.strip()))


def command_template(launcher: Any) -> Dict[str, Any]:
    """What a saved command keeps of a launcher block, under the block's own key names (taking it is a merge; frontend
    sweeps/commandPresets.ts): the command's words with their placeholders, the way of running, by number, what the pairs
    leave out, the program folder when it was sent, and of the results the folder (never a full path), its files and
    its path form. Everything else is dropped here whatever was posted - above all `results.clean`: taking a saved
    command must never switch deleting on - and the workers, limits, retries, the variables' files (`sources`), the
    per-way memory (`commands`)."""
    L = launcher if isinstance(launcher, dict) else {}
    submit = L.get("submit")
    out: Dict[str, Any] = {"submit": [str(a) for a in submit] if isinstance(submit, list) else [],
                           "submit_mode": "round" if L.get("submit_mode") == "round" else "run"}
    for k in COMMAND_WAY_KEYS:
        if L.get(k) not in (None, "", [], {}):
            out[k] = L[k]
    wd = L.get("workdir")
    if isinstance(wd, dict) and isinstance(wd.get("folder"), str) and wd["folder"].strip():
        out["workdir"] = {"folder": wd["folder"].strip()}
    r = L.get("results")
    if isinstance(r, dict):
        keep: Dict[str, Any] = {}
        d = r.get("dir")
        if isinstance(d, str) and d.strip() and not _full_path(d):
            keep["dir"] = d.strip()
        if isinstance(r.get("pattern"), str) and r["pattern"].strip():
            keep["pattern"] = r["pattern"].strip()
        if r.get("relative") is True:
            keep["relative"] = True
        if keep:
            out["results"] = keep
    return out


def _command_read(path: str) -> Dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    return command_template(d.get("launcher") if isinstance(d, dict) else None)


@router.get("/api/sweeps/commands/templates")
def command_templates():
    """The user's saved commands (Run settings > My commands), each with its launcher keys - they are small."""
    d = _user_dir("command_templates")
    out = []
    for f in sorted((x for x in os.listdir(d) if x.lower().endswith(".json")), key=str.lower) if os.path.isdir(d) else []:
        try:
            out.append({"name": f[:-5], "path": os.path.join(d, f), "launcher": _command_read(os.path.join(d, f))})
        except (OSError, ValueError):
            continue                        # a file that is not a saved command: not listed
    return {"folder": d, "templates": out}


class CommandTemplateReq(BaseModel):
    name: Optional[str] = None
    text: Optional[str] = None              # {"version": 1, "launcher": {...}} as JSON


@router.post("/api/sweeps/commands/save")
def command_save(req: CommandTemplateReq):
    path = _user_template("command_templates", ".json", req.name)
    try:
        d = json.loads(req.text or "")
    except ValueError as e:
        fail(400, f"The command could not be saved: it is not JSON ({e}).")
    keep = command_template(d.get("launcher") if isinstance(d, dict) else None)
    if not keep["submit"]:
        fail(400, "There is no command to save: write it in Run first.")
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"version": 1, "launcher": keep}, f, indent=2, ensure_ascii=False)
    except OSError as e:
        fail(400, f"The command could not be saved to {path}: {e.strerror or e}.")
    return {"path": path, **command_templates()}


@router.post("/api/sweeps/commands/load")
def command_load(req: CommandTemplateReq):
    path = _user_template("command_templates", ".json", req.name)
    try:
        return {"name": (req.name or "").strip(), "path": path, "launcher": _command_read(path)}
    except (OSError, ValueError) as e:
        fail(400, f"The saved command {path} could not be read: {e}")


@router.post("/api/sweeps/commands/delete")
def command_delete(req: CommandTemplateReq):
    """One of the user's saved commands removed (by name: only inside their folder)."""
    try:
        os.remove(_user_template("command_templates", ".json", req.name))
    except OSError as e:
        fail(400, f"The saved command could not be deleted: {e}")
    return command_templates()


@router.post("/api/sweeps/study/open")
def open_study(req: StudyReq):
    """W14: a saved study as the panel edits it (defaults filled in), with its path."""
    if req.study_path:
        from svcore import loop
        loop.settle(req.study_path)            # (writes the study: before its stamp is taken)
    stamp = studies.stamp(req.study_path) if req.study_path else ""       # before it is read: a write in between is seen
    s = study_of(req)
    if req.study_path and s.path:
        prefs.add_recent_study(s.path)
    typos: List[Dict[str, str]] = []
    if req.study_path and req.study is None:
        typos = study_check.typos(studies.parse(read_text(req.study_path), req.study_path))     # as typed, before defaults
    return {"path": s.path, "study": studies.to_dict(s), "stamp": stamp, "missing": study_files.missing(s), "typos": typos}


@router.post("/api/sweeps/study/missing")
def study_missing(req: StudyReq):
    """The files the study (as it is in hand) names that are not there (svcore/study_move.py)."""
    return {"missing": study_files.missing(study_of(req))}


class LocateReq(BaseModel):
    study_path: str = ""
    study: Dict[str, Any]
    folder: str                            # where to look for the missing files


@router.post("/api/sweeps/study/locate")
def study_locate(req: LocateReq):
    """*Locate...*: every missing file that is in the folder chosen is named from there - the study (not saved), how many
    were found, and those still missing."""
    d, found = study_move.locate(req.study, req.study_path, req.folder)
    return {"study": d, "found": found, "missing": study_files.missing(study_of(StudyReq(study_path=req.study_path or None, study=d)))}


@router.get("/api/sweeps/study/changed")
def study_changed(study_path: str, stamp: str = ""):
    """E2: did anyone write the study file since the page read it (`stamp` of open / save)? Polled by the page."""
    now = studies.stamp(study_path)
    return {"stamp": now, "changed": bool(now) and now != stamp, "missing": not now}


class WrapperReq(BaseModel):
    study_path: str                        # the saved study: the wrapper goes beside it


@router.post("/api/sweeps/study/wrapper")
def copy_wrapper(req: WrapperReq):
    """The example sweep wrapper (one simulation per parameters file) copied beside a study, to adapt; an existing
    one is left as it is."""
    from app.routes.fs import EXAMPLES
    import shutil
    folder = os.path.dirname(os.path.abspath(req.study_path))
    if not os.path.isdir(folder):
        fail(400, "Save the study first: the wrapper goes into the study's folder.")
    target = os.path.join(folder, "sweep_wrapper.py")
    existed = os.path.isfile(target)
    if not existed:
        try:
            shutil.copy2(os.path.join(EXAMPLES, "smart_sweep_demo", "sweep_wrapper.py"), target)
        except OSError as e:
            fail(400, f"The example wrapper could not be copied to {folder}: {e}")
    return {"path": target, "existed": existed}


@router.get("/api/sweeps/study/tables")
def study_tables(study_path: str, since: Optional[float] = None):
    """C2: each table's files grouped by round (rows counted once per file version), and the history's rounds -
    the navigator's Tables, polled with the loop's progress. A demo study is listed from its work folder."""
    s = study_or_demo_work(study_path)
    return {**sweeps_common.tables_by_round(s, since), "demo_work": s.path if s.demo is not None else None}


def study_or_demo_work(study_path: str) -> studies.Study:
    """A study as its files are now - a demo study from its work folder (where its rounds are written)."""
    s = study_of(StudyReq(study_path=study_path))
    if s.demo is not None:
        from svcore import demo
        work = os.path.join(demo.workdir(s.path), os.path.basename(s.path))
        if os.path.isfile(work) and os.path.abspath(work) != os.path.abspath(s.path):
            s = study_of(StudyReq(study_path=work))
    return s


class FromTableReq(BaseModel):
    id: Optional[str] = None               # an open table of the Sweeps area (/api/sweep/open)
    path: Optional[str] = None             # or a file
    roles: Optional[Dict[str, str]] = None  # the area's roles as set on the table (param / hold / output / ...)


@router.post("/api/sweeps/setup/from-table")
def setup_from_table(req: FromTableReq):
    """C2: *I have results* - the study's set-up guessed from a table: parameters (range, values seen),
    scenarios, outputs, and the study's `shared` / `search` / roles for it."""
    if req.id:
        from app.routes.sweep import _get
        df = _get(req.id)["df"]
    elif req.path:
        try:
            df = sweeps_common.read_table_files([os.path.abspath(os.path.expanduser(req.path))])
        except sweeps_common.StudyError as e:
            fail(400, str(e))
    else:
        fail(400, "No table: send the open table's id or a file's path.")
    return sweeps_common.setup_from_table(df, req.roles)


class FromHeaderReq(BaseModel):
    names: List[str]


@router.post("/api/sweeps/setup/from-header")
def setup_from_header(req: FromHeaderReq):
    """EV0c: Columns' *Paste a header line* - each name's role guessed from the name alone (param / hold / output /
    ignore), for a table that does not exist yet."""
    from svcore.sweep.columns import guess_from_names
    names = [n.strip() for n in req.names if n.strip()]
    return {"roles": guess_from_names(list(dict.fromkeys(names)))}


class FileHeaderReq(BaseModel):
    path: str


@router.post("/api/sweeps/setup/file-header")
def setup_file_header(req: FileHeaderReq):
    """SWP-1: Columns' *From a results file* - the names of the line that names the columns of a CSV or Excel file (found
    as when the file is opened: a title above and a line of units are passed over). Only its head is read: no rows are needed."""
    path = os.path.abspath(os.path.expanduser(req.path))
    try:
        top = sweep.first_rows(path)
    except Exception as e:                  # noqa: BLE001 - whatever the reader says of the file
        fail(400, f"{path}: the column names could not be read ({e}). Choose a CSV or Excel file with the names on a line of their own.")
    row = top["rows"][top["header"] - 1] if 0 < top["header"] <= len(top["rows"]) else []
    return {"names": list(dict.fromkeys(c.strip() for c in row if c.strip()))}


class RunsReq(StudyReq):
    table: str
    rows: List[int]


@router.post("/api/sweeps/common/runs")
def common_runs(req: RunsReq):
    """W14: the runs of one value in one table (row indices from /api/sweeps/common), as the table has them -
    what the panel shows when a ranked row is opened."""
    s = study_of(req)
    try:
        t = s.table(req.table)
        df = sweeps_common.read_table_files(s.table_files(t)).rename(columns=t.rename)
        df = ready_tables.with_rows(s, t, df) if s.history else df            # (as the ranking counted the rows)
    except (KeyError, sweeps_common.StudyError) as e:
        fail(400, str(e))
    rows = [r for r in req.rows if 0 <= r < len(df)][:500]
    sub = df.iloc[rows]
    cols = [str(c) for c in sub.columns]
    return {"table": t.id, "columns": cols,
            "rows": [[None if (isinstance(v, float) and v != v) else (v.item() if hasattr(v, "item") else v) for v in r]
                     for r in sub.itertuples(index=False, name=None)]}


class ExportReq(StudyReq):
    path: str


@router.post("/api/sweeps/common/export")
def common_export(req: ExportReq):
    """W14: the ranked table as a CSV (one row per value, a group of columns per table)."""
    s = study_of(req)
    try:
        df = sweeps_common.to_csv_rows(sweeps_common.rank(s))
    except sweeps_common.StudyError as e:
        fail(400, str(e))
    path = req.path if req.path.lower().endswith(".csv") else req.path + ".csv"
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return {"path": path, "rows": int(len(df))}


class ReportReq(ExportReq):
    labels: Dict[str, str] = {}
    lang: str = "en"


@router.post("/api/sweeps/study/report")
def study_report(req: ReportReq):
    """C10: one report of the study (an HTML page): its set-up, each table's goal, the shared answer, the rounds.
    A study whose tables have no rows yet still gets its set-up and rounds."""
    s = study_of(req)
    try:
        result: Optional[Dict[str, Any]] = sweeps_common.rank(s) if len(s.tables) else None
    except sweeps_common.StudyError:
        result = None
    path = req.path if req.path.lower().endswith((".html", ".htm")) else req.path + ".html"
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(sweeps_common.report_html(s, result, req.labels, req.lang))
    except OSError as e:
        fail(400, f"The report could not be written to {path}: {e}. Choose a folder you can write to.")
    return {"path": path, "values": len(result["rows"]) if result else 0}
