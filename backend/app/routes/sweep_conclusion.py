"""Rules T - T3: the page's conclusion, of the open table's answer (svcore/sweep/conclusion.py) - a request of its own, so the
answer on screen never waits for it."""
from typing import Any, Dict, Optional, Tuple

from fastapi import APIRouter
from pydantic import BaseModel

from app.common import fail
from app.routes.sweep import _answer, _get, _jsonable
from app.routes.sweeps_common import StudyReq, study_of
from svcore import counted, sweep, what_matters
from svcore.sweep import conclusion as concluding

router = APIRouter()
NEAR_ROWS = 50_000                           # above it the next round's runs are not counted for the button


class ConclusionReq(BaseModel):
    id: str
    study: Optional[Dict[str, Any]] = None   # the study in hand, saved or not: its next round is planned from it, never from the file as last saved
    question: Dict[str, Any]                 # with the page's own `assume`, `assumed`, `prefer`, `chosen` (none: the study file's)


def _of(req: ConclusionReq) -> Tuple[Any, Dict[str, Any], Dict[str, Any], Any, Any]:
    """The answer to the question, and whose it is. What only the conclusion reads is no part of the question."""
    asked = {k: v for k, v in req.question.items() if k not in ("assume", "prefer", "chosen")}
    p, a = _answer(req.id, asked)
    s, t = counted.study_and_table(_get(req.id).get("path") or "", req.question.get("study")) or (None, None)
    if s is not None and t is not None and req.study is not None:
        own = t.id
        now = study_of(StudyReq(study=req.study, study_path=s.path))
        mine = next((x for x in now.tables if x.id == own), None)
        s, t = (now, mine) if mine is not None else (s, t)
    return p, a, req.question, s, t


@router.post("/api/sweep/conclusion")
def sweep_conclusion(req: ConclusionReq):
    return _jsonable(concluded(req)[5])


def concluded(req: ConclusionReq) -> Tuple[Any, Dict[str, Any], Dict[str, Any], Any, Any, Dict[str, Any]]:
    """The answer, whose it is, and its conclusion with how to go on - what the page and the one-page summary both tell."""
    p, a, q, s, t = _of(req)
    out = concluding.conclusion(p, a, q, s, t)
    ready = p.counting.ready if p.counting is not None else []
    if ready:
        from app.routes.sweep_strip import chips_of
        from svcore.sweep.strip import same_place
        each, compared, _, _ = chips_of(req.id, {k: v for k, v in q.items() if k not in ("assume", "prefer", "chosen")}, p)
        bests = {r.id: (compared.get(r.id) or {}).get("best") if r.compare else (each.get(f"t:{r.id}") or {}).get("best") for r in ready}
        out["other_tables"] = same_place(ready, bests, out)
    out["next"] = []
    if s is not None and len(p.df) <= NEAR_ROWS:
        concluding.look_closer(s, out, p.counting.twins if p.counting is not None else None)
    return p, a, q, s, t, out


@router.post("/api/sweeps/study/knows")
def study_knows(req: StudyReq) -> Optional[Dict[str, Any]]:
    """FIN-1: what the search's estimates know of the study's runs (svcore/what_matters.py). The page asks once for an answer, never while a round runs."""
    return _jsonable(what_matters.about(study_of(req)))


class WhatIfReq(ConclusionReq):
    column: str
    value: Any


@router.post("/api/sweep/what-if")
def sweep_what_if(req: WhatIfReq):
    """One column at one value, asked by hand (T2.1): an input as a preferred value, anything else as an assumption."""
    p, a, q, s, t = _of(req)
    try:
        return _jsonable(concluding.what_if(p, a, q, req.column, req.value, s, t))
    except sweep.QuestionError as e:
        fail(400, str(e))


class ChooseReq(ConclusionReq):
    set: Dict[str, Any]
    why: str = ""


@router.post("/api/sweep/choose")
def sweep_choose(req: ChooseReq) -> Optional[Dict[str, Any]]:
    """The block to keep for a decision (the study's `chosen`, a table's `question.chosen`); nothing is saved here: the page
    saves its study as every other edit."""
    p, a, q, s, t = _of(req)
    try:
        return _jsonable(concluding.decide(p, a, q, req.set, req.why, s, t))
    except ValueError as e:
        fail(400, str(e))
