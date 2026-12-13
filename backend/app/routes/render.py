"""AG10: the app's own page, run headless by `signalviewer-cli render`, makes a saved session's report or tab page.

The command line starts a private server with SV_RENDER_JOB naming a job file (the session, the output, its kind)
and opens `/?render=1` in the computer's headless browser. The page reads the job here, opens the session and makes
the file through the same code as the Report screen's and the tab's buttons, then says here how it went; the result
is written beside the job file, where the command line waits for it. Such a server is private: it writes nothing of
the user's (the last work, settings, places, recent files) - see PrivateWritesMiddleware.
"""
import json
import os
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException

router = APIRouter()


def job_file() -> Optional[str]:
    return os.environ.get("SV_RENDER_JOB") or None


def result_file(job: str) -> str:
    return os.path.splitext(job)[0] + ".result.json"


@router.get("/api/render/job")
def render_job():
    job = job_file()
    if not job:
        raise HTTPException(404, "This app was not started to make a file.")
    with open(job, encoding="utf-8") as f:
        return json.load(f)


@router.post("/api/render/done")
def render_done(result: Dict[str, Any]):
    job = job_file()
    if not job:
        raise HTTPException(404, "This app was not started to make a file.")
    tmp = result_file(job) + ".part"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(result, f)
    os.replace(tmp, result_file(job))       # whole or not at all: the command line reads it once it is there
    return {"ok": True}


# what a private server answers without writing (the page saves these by itself as it works)
_QUIET = {("POST", "/api/autosave"), ("POST", "/api/sweep/autosave"), ("PUT", "/api/settings"), ("PUT", "/api/places"),
          ("POST", "/api/recent/forget")}
_EMPTY = {("GET", "/api/autosave"), ("GET", "/api/sweep/autosave")}


class PrivateWritesMiddleware:
    """With SV_RENDER_JOB: the writes of the user's own state answer ok and write nothing; the last work reads empty."""

    def __init__(self, app):
        self.inner = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and job_file():
            key = (scope.get("method", ""), scope.get("path", ""))
            if key in _QUIET or key in _EMPTY:
                body = json.dumps({"ok": True} if key in _QUIET else {"state": None}).encode()
                await send({"type": "http.response.start", "status": 200,
                            "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
                await send({"type": "http.response.body", "body": body})
                return
        return await self.inner(scope, receive, send)
