"""FIN-1 B1: *Compare studies* (svcore/study_compare.py). The studies are only read."""
from typing import Any, Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app.common import fail
from app.routes.sweep import _jsonable
from svcore import study_compare
from svcore.sweeps_common import StudyError

router = APIRouter()


class ComparedStudy(BaseModel):
    path: str = ""
    study: Optional[Dict[str, Any]] = None       # the open one, as it is now (with what was not saved)


class CompareReq(BaseModel):
    studies: List[ComparedStudy]


@router.post("/api/sweeps/study/compare")
def compare_studies(req: CompareReq):
    """What differs in two or three studies, the best of each, which is better, and their combinations for one picture."""
    try:
        return _jsonable(study_compare.compare([x.model_dump() for x in req.studies]))
    except StudyError as e:
        fail(400, str(e))
