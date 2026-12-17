"""UP2: the updates API (docs/dev/contracts_up_mr.md §1). The logic is app/updates.py; the fetch is a background job
(app/jobs.py, kind "update-fetch") polled and cancelled through /api/jobs/{id}."""
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app import updates
from app.common import fail, reveal_folder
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


class PathReq(BaseModel):
    path: str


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


# UPl (additive): Try again, a pending update's Cancel, and Open folder for the files the notice names


@router.post("/api/updates/retry")
def updates_retry(req: VersionReq):
    """A failed or pending update's kept package becomes the offer again (the page then runs Update now with it)."""
    try:
        return {"offer": updates.prepare_retry(req.version)}
    except updates.UpdatesError as e:
        fail(409, str(e))


@router.post("/api/updates/pending/cancel")
def updates_pending_cancel():
    updates.cancel_pending()
    return updates.state()


@router.post("/api/updates/reveal")
def updates_reveal(req: PathReq):
    try:
        folder = updates.reveal_target(req.path)
    except updates.UpdatesError as e:
        fail(400, str(e))
    reveal_folder(folder)
    return {"folder": folder}


# UG: Help ▸ About Signal Viewer - where this installation is and where it keeps each user's settings and logs (the
# updates' own state stays /api/updates/state; this only adds the places, for the person who looks after the computer)


@router.get("/api/updates/about")
def updates_about():
    import os

    from app import prefs
    logs = os.environ.get("SV_LOG_DIR") or os.path.join(prefs.APP_DIR, "logs")
    kind = updates.install_kind()
    # a package: its own folder; from source the folder of run.py; pip: where Python keeps the app's code (the program
    # itself is Python's, so app_dir would name Python's folder)
    if kind in updates.UPDATING or kind == "windows-x64-onefile":
        where = updates.app_dir(kind)
    elif kind == "pip":
        where = os.path.dirname(os.path.dirname(os.path.abspath(updates.__file__)))
    else:
        where = prefs._RUN_DIR
    return {"appDir": where, "dataDir": prefs.APP_DIR, "updateLog": os.path.join(logs, "update.log")}
