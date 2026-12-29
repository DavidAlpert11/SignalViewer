"""RMT-1: the other computers that run a study's rounds (svcore/launch/remote.py): this computer's own list of them, the checks of
*Add a computer...*, and *Take it back*. How a study goes there is in /api/sweeps/running (`computers`)."""
from typing import Any, Dict, List, NoReturn, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.version import __version__
from svcore import loop
from svcore.launch import remote

router = APIRouter()
remote.VERSION = __version__


def _refuse(e: Exception) -> NoReturn:
    raise HTTPException(status_code=409, detail=str(e), headers=remote.headers(e) if isinstance(e, (remote.NotDone, remote.Mistyped)) else None)


class FarFolder(BaseModel):
    """One folder both computers see: its path here, and there."""
    here: str
    there: str


class FarComputer(BaseModel):
    name: str
    ssh: str
    command: str
    folders: List[FarFolder]
    checked: Dict[str, Any]                # {at, version, host, platform, cores} of its last check


class FarList(BaseModel):
    computers: List[FarComputer]


class FarStep(BaseModel):
    key: str                               # reached | there | folder | program | stays | clock
    ok: bool
    code: str                              # why not (the page says it in the user's language)
    values: Dict[str, Any]
    text: str                              # the same in English


class FarChecked(BaseModel):
    steps: List[FarStep]
    ok: bool                               # it can be added: everything a round needs is there


class FarReq(BaseModel):
    name: str = ""
    ssh: str
    command: str
    here: str
    there: str
    study_path: Optional[str] = None


class FarName(BaseModel):
    name: str


class FarStudy(BaseModel):
    study_path: str


class FarTaken(BaseModel):
    taken: bool


@router.get("/api/sweeps/computers", response_model=FarList)
def far_list():
    return {"computers": remote.computers()}


@router.post("/api/sweeps/computers/check", response_model=FarChecked)
def far_check(req: FarReq):
    """The checks, one after the other; seconds, as SSH takes."""
    return remote.check(req.ssh, req.command, req.here, req.there, req.study_path or "", req.name)


@router.post("/api/sweeps/computers", response_model=FarList)
def far_add(req: FarReq):
    """Only what was checked and is well; a name that is there gets the new folder too."""
    try:
        remote.save(req.name, req.ssh, req.command, req.here, req.there)
    except (OSError, ValueError) as e:
        _refuse(e)
    return {"computers": remote.computers()}


@router.delete("/api/sweeps/computers", response_model=FarList)
def far_remove(req: FarName):
    try:
        remote.remove(req.name)
    except (OSError, ValueError) as e:
        _refuse(e)
    return {"computers": remote.computers()}


@router.post("/api/sweeps/computers/take-back", response_model=FarTaken)
def far_take_back(req: FarStudy):
    """The user's word that the computer is off; refused while it gives signs of life."""
    try:
        loop.take_back(req.study_path)
    except (OSError, ValueError) as e:
        _refuse(e)
    return {"taken": True}
