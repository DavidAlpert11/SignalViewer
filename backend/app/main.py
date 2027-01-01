"""
Signal Viewer - local API server.

Runs only on 127.0.0.1. The React UI (frontend/dist) is served from the same
origin. All heavy work happens here, on full-resolution data; the UI receives
only decimated display points (binary-packed, base64) and computed values.
"""

import json
import logging
import math
import os
import re

from svcore.closed import FileClosed
from svcore.one_thread import load_numpy

load_numpy()                      # before anything else brings numpy

import numpy as np  # noqa: E402
from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.common import CURRENT_HTTP, write_error_text
from app import crashlog
from app import storage  # noqa: F401  (the CSV cache must know which entries open files read)
from app import userreaders
from app.routes import (
    analysis,
    compare,
    data,
    divergence,
    export,
    files,
    fs,
    heights,
    jobs,
    live,
    maps,
    mesh,
    messages,
    objects,
    push,
    pyops,
    readers,
    render,
    session,
    sweep,
    sweep_boss,
    sweep_conclusion,
    sweep_strip,
    sweep_tables,
    sweeps_common,
    sweeps_compare,
    sweeps_far,
    sweeps_farm,
    sweeps_help,
    sweeps_record,
    sweeps_why,
    sweeps_report,
    sweeps_templates,
    system,
    templates,
    updates,
    video,
)

# kept importable from here: run.py and the tests use them
from app.routes.system import WATCHDOG, idle_too_long, seen_page  # noqa: F401

DIST = os.environ.get("SV_DIST") or os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist")


class SafeJSONResponse(JSONResponse):
    """JSON cannot carry NaN or infinity: any that slips into a response becomes null
    instead of failing the whole request with a server error."""
    def render(self, content) -> bytes:
        def clean(v):
            if isinstance(v, float):
                return v if math.isfinite(v) else None
            if isinstance(v, dict):
                return {k: clean(x) for k, x in v.items()}
            if isinstance(v, (list, tuple)):
                return [clean(x) for x in v]
            if isinstance(v, np.generic):
                return clean(v.item())
            return v
        return json.dumps(clean(content), ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")



app = FastAPI(default_response_class=SafeJSONResponse, title="Signal Viewer", docs_url="/api/docs")
userreaders.isolate()        # 26.A2: in the app, the user's file readers run in a process of their own



# =============================================================================
# LOCAL-ONLY GUARD
# =============================================================================
# Binding to 127.0.0.1 keeps other computers out, but not a web page open in the user's own
# browser: with DNS rebinding such a page can make "evil.example" resolve to 127.0.0.1 and then
# read folders, open files and write files through this API. Browsers always send the name
# they used in Host / Origin, so answering only to loopback names closes that door.
# SV_ALLOWED_HOSTS (comma separated names) adds names on purpose, e.g. for the test client.

_LOOPBACK_NAMES = {"localhost", "127.0.0.1", "::1"}



def _hostname(value: str) -> str:
    """'127.0.0.1:8765' -> '127.0.0.1', '[::1]:8765' -> '::1', 'http://localhost:5173' -> 'localhost'."""
    v = value.strip().lower()
    if "://" in v:
        v = v.split("://", 1)[1].split("/", 1)[0]
    if v.startswith("["):
        return v[1:].split("]", 1)[0]
    return v.rsplit(":", 1)[0] if v.count(":") == 1 else v



def _allowed_names() -> set:
    extra = os.environ.get("SV_ALLOWED_HOSTS", "")
    return _LOOPBACK_NAMES | {x.strip().lower() for x in extra.split(",") if x.strip()}



class LocalOnlyMiddleware:
    """Plain ASGI middleware (no buffering, so downloads and long jobs are unaffected)."""

    def __init__(self, app):
        # named `app`: Starlette before 0.37 passes it by that keyword (fastapi>=0.110 allows those) - with any
        # other name every request failed there
        self.inner = app

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            return await self.inner(scope, receive, send)
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        ok = _allowed_names()
        host = headers.get("host")
        origin = headers.get("origin")
        bad = None
        if host is None or _hostname(host) not in ok:
            bad = "this server only answers requests addressed to localhost"
        elif origin is not None and (origin == "null" or _hostname(origin) not in ok):
            bad = "requests from other web sites are not accepted"
        elif headers.get("sec-fetch-site") == "cross-site" and scope.get("path", "").startswith("/api"):
            # a picture or a script in another site's page: such a GET says no Origin, and even looking up a path it names
            # gives something away. (The app's window, the browser page and `npm run dev` ask from their own address; what is
            # no browser says nothing here.) The page itself may be opened by a link from anywhere
            bad = "requests from other web sites are not accepted"
        if bad is None:
            if scope["type"] == "http" and scope.get("path", "") not in ("/api/bye",):
                seen_page()                     # any request of the page: a tab is open (watchdog)
            if scope["type"] == "http":
                CURRENT_HTTP.set((scope, receive))      # app.common.heavy: is the asker still there?
            return await self.inner(scope, receive, send)
        if scope["type"] == "websocket":
            return await send({"type": "websocket.close", "code": 1008})
        body = json.dumps({"detail": f"Blocked: {bad}. Open Signal Viewer at http://127.0.0.1:<port>."}).encode()
        await send({"type": "http.response.start", "status": 403,
                    "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})



app.add_middleware(render.PrivateWritesMiddleware)    # AG10: a server started to make a file writes nothing of the user's
app.add_middleware(LocalOnlyMiddleware)

# T38: what went wrong goes to ~/.signalviewer/logs (Help > Copy error details); a request that
# fails unexpectedly answers with a readable message instead of a bare "Internal Server Error".
crashlog.install()
log = logging.getLogger("signalviewer").getChild(__name__)


@app.exception_handler(Exception)
async def _unexpected_error(request: Request, exc: Exception):
    log.error("unexpected error in %s %s", request.method, request.url.path, exc_info=exc)
    return SafeJSONResponse({"detail": f"Unexpected error: {exc or exc.__class__.__name__}. "
                                       "Help > Copy error details has what is needed to report it."},
                            status_code=500)


@app.exception_handler(RequestValidationError)
async def _not_understood(request: Request, exc: RequestValidationError):
    # FastAPI's own answer repeats what it was sent: a NaN there is no JSON, and the refusal itself failed (a 500)
    return SafeJSONResponse({"detail": jsonable_encoder(exc.errors())}, status_code=422)


@app.exception_handler(FileClosed)
async def _closed(request: Request, exc: FileClosed):
    # an answer that came after its file was closed: no fault, and nothing in the error log (the page says nothing of a file it closed)
    return SafeJSONResponse({"detail": f"This file was closed (run {exc.args[0]})."}, status_code=404)


@app.exception_handler(OSError)
async def _write_error(request: Request, exc: OSError):
    # RB-1: every failed save (a session, an export, a report, the autosave) answers the same way
    text = write_error_text(exc)
    if text is None:
        return await _unexpected_error(request, exc)
    log.warning("could not write in %s %s: %s", request.method, request.url.path, exc)
    return SafeJSONResponse({"detail": text}, status_code=409)


# =============================================================================
# API ROUTES (T35: one module per area in app/routes)
# =============================================================================

app.include_router(files.router)
app.include_router(sweep.router)
app.include_router(sweep_conclusion.router)   # rules T - T3: the conclusion, what if, the decision
app.include_router(sweep_boss.router)      # J16: the one-page summary, one maker
app.include_router(sweep_strip.router)     # rule L: the strip on top, what is only looked at, the best to take elsewhere (H6)
app.include_router(sweep_tables.router)    # UX5.5: the open tables' other endpoints
app.include_router(sweeps_common.router)    # W14 / W15
app.include_router(sweeps_compare.router)   # FIN-1 B1: two or three studies side by side
app.include_router(sweeps_far.router)       # RMT-1
app.include_router(sweeps_farm.router)      # W17 / W18
app.include_router(sweeps_help.router)      # SF-2
app.include_router(sweeps_record.router)    # T1: a chosen few run again with a recording
app.include_router(sweeps_why.router)       # why two runs differ: mixtures of the two
app.include_router(sweeps_templates.router)
app.include_router(sweeps_report.router)
app.include_router(live.router)
app.include_router(data.router)
app.include_router(analysis.router)
app.include_router(messages.router)      # MSG3
app.include_router(compare.router)
app.include_router(divergence.router)    # IV5
app.include_router(export.router)
app.include_router(heights.router)    # M1
app.include_router(maps.router)
app.include_router(mesh.router)
app.include_router(pyops.router)
app.include_router(readers.router)
app.include_router(push.router)
app.include_router(jobs.router)
app.include_router(system.router)
app.include_router(templates.router)
app.include_router(fs.router)
app.include_router(session.router)
app.include_router(video.router)
app.include_router(objects.router)
app.include_router(render.router)     # AG10
app.include_router(updates.router)    # UP2

# =============================================================================
# STATIC UI
# =============================================================================

_HASHED = re.compile(r"-[A-Za-z0-9_-]{8}\.[A-Za-z0-9]+$")


class HashedAssets(StaticFiles):
    """PF-1: the build's files under /assets carry a hash of their content in their name (index-hgfEz95L.js): a name
    never means other bytes, so the window keeps them for good - no request and no "has it changed?" per file at
    every start (130 of them). A new build has new names, and the page that lists them (index.html, below) is never
    kept. A file without a hash in its name is served as before."""

    async def get_response(self, path: str, scope):         # type: ignore[no-untyped-def]
        res = await super().get_response(path, scope)
        if res.status_code in (200, 304) and _HASHED.search(path):
            res.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return res


if os.path.isdir(DIST):
    app.mount("/assets", HashedAssets(directory=os.path.join(DIST, "assets")), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(404)
        candidate = os.path.realpath(os.path.join(DIST, full_path))
        inside = candidate.startswith(os.path.realpath(DIST) + os.sep)     # no "../" out of the UI folder
        if full_path and inside and os.path.isfile(candidate) and os.path.basename(candidate) != "index.html":
            return FileResponse(candidate)
        # UR4: the page's splash in the user's language and theme - the window's splash hands over without a flash
        from app import splash
        from app.version import __version__
        with open(os.path.join(DIST, "index.html"), encoding="utf-8") as f:
            # (never kept by the window: it names the build's files - a new build is seen at the next start)
            return HTMLResponse(splash.stamp(splash.personalise(f.read(), *splash.look()), __version__),
                                headers={"Cache-Control": "no-cache"})
