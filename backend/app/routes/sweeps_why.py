"""*Why are they different?* (svcore/which_input.py): two runs of a study - what the page asks."""
import os
from typing import Any, Dict, List

from fastapi import APIRouter

from app.common import fail
from app.routes.sweeps_common import StudyReq, study_of
from app.routes.sweeps_farm import refuse
from svcore import launcher, which_input
from svcore import study as studies

router = APIRouter()


class WhyReq(StudyReq):
    sets: List[Dict[str, Any]] = []                      # two combinations by their inputs
    runs: List[Dict[str, Any]] = []                      # or two runs of the rounds: {round, run_id} | {run_index}
    output: str = ""                                     # default: the goal
    table: str = ""
    scenario: Dict[str, Any] = {}                        # of those both ran (default: where the output differs most)


@router.post("/api/sweeps/why/plan")
def why_plan(req: WhyReq):
    """The two runs, what differs and how many runs the search takes; `error`: why it cannot be asked."""
    s = study_of(req)
    try:
        return which_input.shown(s, which_input.plan(s, req.runs, req.sets, req.output, req.table, req.scenario))
    except launcher.LauncherError as e:
        return {"error": {"code": getattr(e, "code", ""), "args": getattr(e, "info", {}), "text": str(e)}}


@router.post("/api/sweeps/why/start")
def why_start(req: WhyReq):
    """Run it now, in the background, from the SAVED study; followed by /status."""
    if req.study is not None:
        fail(400, "The study's command runs only from its file: save it, then send study_path.")
    s = study_of(req)
    try:
        return which_input.start(s, which_input.plan(s, req.runs, req.sets, req.output, req.table, req.scenario))
    except launcher.LauncherError as e:
        refuse(e)


@router.post("/api/sweeps/why/status")
def why_status(req: StudyReq):
    """The search going (`now`, None: none in this session) and the answers kept on the study, in words."""
    if req.study is None and req.study_path and not os.path.isfile(req.study_path):        # moved while it was searched: how that ended is still said
        gone = which_input.status(studies.Study(path=os.path.abspath(req.study_path)))
        if gone and not gone["running"]:
            return {"now": {**gone, "record": None}, "answers": []}
    s = study_of(req)
    now = which_input.status(s)
    if now and now["record"]:
        now["record"] = which_input.looked(s, now["record"])
    return {"now": now, "answers": [which_input.looked(s, x) for x in which_input.answers(s)]}


@router.post("/api/sweeps/why/stop")
def why_stop(req: StudyReq):
    return {"stopped": which_input.stop(study_of(req))}
