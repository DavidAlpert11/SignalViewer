"""T1: a chosen few combinations run again with a recording (svcore/recorded.py) - what the page asks."""
from typing import Any, Dict, List, Union

from fastapi import APIRouter

from app.common import fail
from app.routes.sweeps_common import StudyReq, study_of
from app.routes.sweeps_farm import refuse
from svcore import launcher, recorded

router = APIRouter()


class RecordReq(StudyReq):
    sets: List[Dict[str, Any]] = []                      # combinations by their inputs
    scenarios: Union[str, List[Dict[str, Any]]] = "worst"        # worst | all | the ones named
    runs: List[Dict[str, Any]] = []                      # or runs of the rounds: {round, run_id} | {run_index}
    table: str = ""
    many: bool = False                                   # more than recorded.MANY: the user said yes


@router.post("/api/sweeps/record/plan")
def record_plan(req: RecordReq):
    """The runs a choice is (the number on the button), before anything runs; `refused`: what is missing first."""
    s = study_of(req)
    refused = None
    try:
        runs = recorded.plan(s, req.sets, req.scenarios, req.runs, req.table)
    except launcher.LauncherError as e:
        refuse(e)
    try:
        recorded.refuse(s)
    except launcher.LauncherError as e:
        refused = {"code": getattr(e, "code", ""), "args": getattr(e, "info", {}), "text": str(e)}
    return {"count": len(runs), "many": len(runs) > recorded.MANY, "runs": [r.said() for r in runs], "record": recorded.settings(s), "refused": refused}


@router.post("/api/sweeps/record/start")
def record_start(req: RecordReq):
    """Run them now, in the background, from the SAVED study; followed by /status."""
    if req.study is not None:
        fail(400, "The study's command runs only from its file: save it, then send study_path.")
    s = study_of(req)
    try:
        return recorded.start(s, recorded.plan(s, req.sets, req.scenarios, req.runs, req.table), req.many)
    except launcher.LauncherError as e:
        refuse(e)


@router.post("/api/sweeps/record/status")
def record_status(req: StudyReq):
    """The runs going (`now`, None: none in this session) and the recordings kept, with those whose file is gone."""
    s = study_of(req)
    return {"now": recorded.status(s), "record": recorded.settings(s), "recordings": recorded.look(s)}


@router.post("/api/sweeps/record/stop")
def record_stop(req: StudyReq):
    return {"stopped": recorded.stop(study_of(req))}


class FileReq(StudyReq):
    id: str
    file: str


@router.post("/api/sweeps/record/file")
def record_file(req: FileReq):
    """*Choose the file*: the recording of one run shown by hand; the pattern made from it finds the others'. The study with
    both - nothing is saved: one Undo of the page."""
    if req.study is None:
        fail(400, "Send the study as it is now.")
    try:
        return recorded.choose_file(req.study, req.study_path or "", req.id, req.file)
    except launcher.LauncherError as e:
        refuse(e)

