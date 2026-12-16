"""UP2: the updates API (docs/dev/contracts_up_mr.md §1). The logic is app/updates.py; the fetch is a background job
(app/jobs.py, kind "update-fetch") polled and cancelled through /api/jobs/{id}."""
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app import updates
from app.common import fail
from app.jobs import jobs

router = APIRouter()


class SettingsReq(BaseModel):
    mode: Optional[str] = None
    folder: Optional[str] = None
    asked: Optional[bool] = None


class CheckReq(BaseModel):
    manual: bool = False


class VersionReq(BaseModel):
    version: str


@router.get("/api/updates/state")
def updates_state():
    return updates.state()


@router.post("/api/updates/settings")
def updates_settings(req: SettingsReq):
    try:
        updates.save_settings(req.mode, req.folder, req.asked)
    except ValueError as e:
        fail(400, str(e))
    return updates.state()


@router.post("/api/updates/check")
def updates_check(req: CheckReq):
    return updates.check(req.manual)


@router.post("/api/updates/fetch")
def updates_fetch(req: VersionReq):
    try:
        updates.fetchable(req.version)
    except updates.UpdatesError as e:
        fail(409, str(e))
    job = jobs.start("update-fetch", "Signal Viewer %s" % req.version, lambda job: updates.fetch(req.version, job.report))
    return job.to_dict()


@router.post("/api/updates/apply")
def updates_apply(req: VersionReq):
    try:
        return updates.apply(req.version)
    except updates.UpdatesError as e:
        fail(409, str(e))


@router.post("/api/updates/skip")
def updates_skip(req: VersionReq):
    try:
        updates.skip(req.version)
    except ValueError as e:
        fail(400, str(e))
    return updates.state()


@router.post("/api/updates/message/dismiss")
def updates_dismiss_message():
    updates.dismiss_message()
    return {"ok": True}
