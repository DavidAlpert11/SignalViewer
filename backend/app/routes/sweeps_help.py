"""SF-2: what a person types, understood in one place - values, a pasted command, the study's checks, a field's help, the
saved set-up taken in parts, a study edited. The page sends text or its study as it is now and gets a study and messages
back (each with a code it translates by); the command line calls the same functions of svcore. Nothing here runs a
program; the one thing written is a template where the user chose to keep it (/setups/save). What cannot be understood is
an answer (`error` / `refused`), not a failed request."""
import os
from typing import Any, Dict, List, Optional, Union

from fastapi import APIRouter
from pydantic import BaseModel

from app.common import fail, reveal_folder
from svcore import command_reader, field_help, rounds_reader, setup_file, study_advice, study_edit, study_templates, table_match, values_reader
from svcore import study as studies

router = APIRouter()
TEXT_MAX = 100_000


class ValuesReq(BaseModel):
    text: str = ""
    words: bool = False                     # the column takes text values too (a scenario, a design choice)


@router.post("/api/sweeps/read-values")
def read_values(req: ValuesReq):
    """Rule 1: what was typed as values, in the app's syntax - or a question, or an error."""
    if len(req.text) > TEXT_MAX:
        fail(400, "That is too long to be the values of one column.")
    return values_reader.read(req.text, req.words)


class RoundReq(BaseModel):
    round: int
    runs: int = 0


class RoundsReq(BaseModel):
    text: str = ""
    rounds: List[Union[int, RoundReq]] = []          # the rounds there are (their numbers, or with their runs)


@router.post("/api/sweeps/read-rounds")
def read_rounds(req: RoundsReq):
    """Rule M: which rounds were typed, as `1-5, 9, 10` with how many rounds and runs that is - or a question, or an error."""
    if len(req.text) > TEXT_MAX:
        fail(400, "That is too long to be a list of rounds.")
    whole = {r.round: r.runs for r in req.rounds if isinstance(r, RoundReq)}
    return rounds_reader.read(req.text, whole if len(whole) == len(req.rounds) else [r.round if isinstance(r, RoundReq) else r for r in req.rounds])


class CommandReq(BaseModel):
    text: str = ""
    folder: str = ""                        # the study's folder, or where the user is: the program is looked for there
    corrections: List[Dict[str, Any]] = []  # [{i, meaning?, name?}], {program_folder}
    answers: Optional[Dict[str, Dict[str, Any]]] = None    # {input: {role, values}}; given: the study is made too
    study: Optional[Dict[str, Any]] = None  # the study in hand (its goal, outputs and rounds stay); None: a new one
    name: str = ""
    program: str = ""                       # no line at hand (*Build it with me*): the program and the names
    names: Optional[List[Any]] = None
    style: str = "pairs"


@router.post("/api/sweeps/read-command")
def read_command(req: CommandReq):
    """H1: a pasted line read; with `answers` also the study it makes. With `names`: the line written from them."""
    if len(req.text) > TEXT_MAX:
        fail(400, "That is too long to be one command line.")
    try:
        if req.names is not None:
            return command_reader.build(req.program, req.names, req.folder, req.style, name=req.name)
        out = command_reader.read(req.text, req.folder, req.corrections)
        if req.answers is not None and not out["error"]:
            out["study"] = command_reader.to_study(out, req.answers, req.name, _study(req.study) if req.study is not None else None)
        return out
    except study_edit.EditError as e:
        return {"refused": e.as_dict()}
    except (ValueError, TypeError, AttributeError) as e:
        fail(400, str(e))


class ValueReq(BaseModel):
    text: str


@router.post("/api/sweeps/read-one-value")
def read_one_value(req: ValueReq):
    """V2: `../model/config.xml:record 1` pasted into a field that asks for a name: its name, file and value; `one` null: as typed."""
    return {"one": command_reader.one_value(req.text[:4000])}


def _study(d: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not isinstance(d, dict) or not isinstance(d.get("tables"), list) or not d["tables"] or not isinstance(d["tables"][0], dict):
        fail(400, "No study: send the study as it is now.")
    return d


class CheckReq(BaseModel):
    study: Optional[Dict[str, Any]] = None
    study_path: str = ""


def _checked(study: Dict[str, Any], path: str) -> Dict[str, Any]:
    try:
        checks = study_advice.check(study, path)
    except (ValueError, TypeError, AttributeError, KeyError) as e:
        fail(400, f"The study could not be read: {e}")
    return {"checks": checks, "ready": study_advice.ready(checks), "counts": study_advice.counts(study, path)}


@router.post("/api/sweeps/check")
def check(req: CheckReq):
    """What the study still needs before a round: one list, each thing at its column or field."""
    return _checked(_study(req.study), req.study_path)


class HelpReq(BaseModel):
    study: Optional[Dict[str, Any]] = None
    field: str
    column: str = ""
    study_path: str = ""
    place: str = ""                         # a study with no file yet: the file it would first be saved as


@router.post("/api/sweeps/field-help")
def help_beside(req: HelpReq):
    """I1: a field's help, its example made of the study's own columns and program."""
    try:
        at = req.study_path or req.place
        return field_help.help_for(_study(req.study), req.field, req.column, os.path.abspath(at) if at else "")
    except ValueError as e:
        fail(400, str(e))


class SetupReq(BaseModel):
    study: Optional[Dict[str, Any]] = None
    path: str = ""                          # a set-up's file: a template, a study, a columns CSV, a saved command
    setup: Optional[Dict[str, Any]] = None  # or the set-up itself (a study)
    parts: List[str] = list(setup_file.PARTS)
    missing: bool = False                   # SWP-4: only the columns the study does not have, at its end


def _setup(req: SetupReq) -> Dict[str, Any]:
    if req.setup is not None:
        d = _study(req.setup)
        return {"study": d, "has": setup_file.has(d), "kind": "study", "name": str(d.get("name") or ""), "home": ""}
    if not req.path:
        fail(400, "No set-up: send its file (path) or the set-up itself.")
    return setup_file.load(req.path)


@router.get("/api/sweeps/setups")
def setups():
    """Every set-up there is, in one list (the user's own of all three kinds, the lab's, the examples)."""
    from app import prefs
    from app.routes.sweeps_common import _example_studies
    mine = os.path.join(prefs.APP_DIR, "study_templates")      # the user's own: a template is saved there unless another folder is chosen
    try:
        os.makedirs(mine, exist_ok=True)                       # (the save dialog opens in it)
    except OSError:
        pass
    return {"setups": setup_file.listing(prefs.APP_DIR, _example_studies(), prefs.lab_sub("study_templates") or ""), "folder": mine}


@router.post("/api/sweeps/setup/parts")
def setup_parts(req: SetupReq):
    """What a set-up holds, to be ticked - and which columns would go from the study in hand, before anything is taken."""
    try:
        s = _setup(req)
        return {"name": s["name"], "kind": s["kind"], **setup_file.parts(s["study"], _study(req.study) if req.study is not None else None, s["has"])}
    except setup_file.SetupError as e:
        return {"error": {"code": e.code, "args": e.args_, "text": str(e)}}


@router.post("/api/sweeps/setup/take")
def setup_take(req: SetupReq):
    """The study with the ticked parts of a set-up in place of its own (nothing is saved: one Undo of the page)."""
    try:
        s = _setup(req)
        which = [p for p in req.parts if p in s["has"] or p not in setup_file.PARTS]
        if req.missing:
            out = {**setup_file.add_missing(_study(req.study), s["study"], which), "taken": which, "not_taken": []}
        else:
            out = setup_file.take(_study(req.study), s["study"], which, s["home"], s["name"])
        return {**out, **_checked(out["study"], "")}
    except setup_file.SetupError as e:
        return {"error": {"code": e.code, "args": e.args_, "text": str(e)}}


class EditReq(BaseModel):
    study: Optional[Dict[str, Any]] = None  # None: a new study
    study_path: str = ""
    name: str = ""
    edits: List[Dict[str, Any]] = []        # [{do: add | remove | rename | role | values | file | link | order | limits | goal | judge | conditions, ...}]


@router.post("/api/sweeps/edit")
def edit(req: EditReq):
    """Columns, goal and limits changed, all the edits or none: the study, its columns and what it still needs. One
    that cannot be done: `refused`, and the study as it was sent."""
    d = _study(req.study) if req.study is not None else study_edit.new_study(req.name)
    refused = None
    try:
        from svcore import loop
        d = study_edit.apply(d, loop.with_results(d, req.study_path, req.edits)[0] if req.study_path else req.edits)
    except study_edit.EditError as e:
        refused = e.as_dict()
    return {"study": d, "columns": study_edit.columns(d), "refused": refused, **_checked(d, req.study_path)}


class TableReq(BaseModel):
    study: Optional[Dict[str, Any]] = None
    study_path: str = ""
    file: str = ""                          # the table from outside (a full path, or from the study's folder)
    table: str = ""                         # the study's table it belongs to (default: the first)
    answers: Optional[Dict[str, Dict[str, Any]]] = None    # {match: {file column: study column | ""}, unit: {column: same | convert | other | number}, values: {column: value | null}}
    as_: str = ""                           # apply: join | compare
    name: str = ""
    id: str = ""                            # apply, remove: one the study has already
    remove: bool = False


@router.post("/api/sweeps/table/check")
def table_check(req: TableReq):
    """N2, N3: a table from outside against the study: its columns, what to ask, whether it may join, what both ran."""
    d = _study(req.study)
    try:
        return table_match.check(d, req.study_path, req.file, req.answers, req.table)
    except table_match.MatchError as e:
        return {"refused": e.as_dict()}


@router.post("/api/sweeps/table/apply")
def table_apply(req: TableReq):
    """The study with the table in it (`as_`: join | compare), changed (`id`) or taken out (`id`, `remove`). Nothing is saved:
    one Undo of the page. `refused`: why not, with the check it was refused by."""
    d = _study(req.study)
    try:
        if req.remove:
            return {"study": table_match.remove(d, req.id), "id": req.id}
        new, said = table_match.apply(d, req.study_path, req.file, req.answers, req.as_, req.name, req.table, req.id)
        return {"study": new, "id": said["id"], "check": said}
    except table_match.MatchError as e:
        return {"refused": e.as_dict(), "check": e.checked}


@router.post("/api/sweeps/table/changed")
def table_changed(req: CheckReq):
    """N4: the added tables whose file changed since, or is gone: [{code, args: {id, name, path}, text}]."""
    folder = os.path.dirname(os.path.abspath(req.study_path)) if req.study_path else ""
    return {"changed": [x for e in table_match.entries(_study(req.study)) if (x := table_match.changed(e, folder))]}


class DoublesReq(CheckReq):
    table: str = ""
    without: List[str] = []                 # the joined tables not counted now
    keep: Optional[Any] = None              # a choice made: "both" | [ids, the first wins]
    equal_once: Optional[bool] = None


@router.post("/api/sweeps/table/doubles")
def table_doubles(req: DoublesReq):
    """Rule O: the combinations that are in two of a study's joined tables, in words, with the choice there is; `keep` /
    `equal_once`: the study with the choice made (nothing is saved: one Undo of the page)."""
    try:
        d = table_match.keep(_study(req.study), req.keep, req.equal_once)
        return {"study": d, "doubles": table_match.joined(d, req.study_path, req.table, req.without)[1] or None}
    except table_match.MatchError as e:
        return {"refused": e.as_dict()}


class SaveSetupReq(BaseModel):
    path: str                               # the file chosen: its name is the template's
    study: Dict[str, Any]
    study_path: str = ""
    parts: List[str] = list(setup_file.PARTS)   # SWP-4: *Save these columns…* keeps the columns (and their limits) alone


@router.post("/api/sweeps/setups/save")
def save_setup(req: SaveSetupReq):
    """A study template in the folder the user chose (study_templates.save: the study without its rounds)."""
    path = os.path.abspath(os.path.expanduser(req.path))
    name = os.path.basename(path)
    name = name[: -len(studies.STUDY_SUFFIX)] if name.lower().endswith(studies.STUDY_SUFFIX) else name
    home = os.path.dirname(os.path.abspath(req.study_path)) if req.study_path else None
    try:
        study = _study(req.study)
        saved = setup_file.save(os.path.dirname(path), name, study, req.parts, home or "")
        return {"path": saved, "name": name, "left": study_templates.left_out(study, saved, home or "")}
    except study_templates.TemplateError as e:
        fail(400, str(e))
    except OSError as e:
        fail(400, f"The template could not be saved: {e}")


class FolderReq(BaseModel):
    path: str


@router.post("/api/sweeps/open-folder")
def open_folder(req: FolderReq):
    """*Open* beside *Results go to*: the folder in the system's file manager; not made yet (no round ran): the one it
    will be in."""
    path = os.path.abspath(os.path.expanduser(req.path))
    folder = path if os.path.isdir(path) else os.path.dirname(path)
    if not req.path or not os.path.isdir(folder):
        fail(400, f"There is no folder {path} yet: it is made when a round runs.")
    reveal_folder(folder)
    return {"folder": folder}
