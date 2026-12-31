"""Background jobs: long operations with progress and cancel."""

import os

from fastapi import APIRouter
from pydantic import BaseModel

from app import report as reports, report_office
from svcore.atomic import write_text as _write_text
from app.common import atomic_path, fail, open_paths
from app.jobs import JobCancelled, jobs
from app.routes.compare import CompareAllRequest, _tolerances, compare_shifts, compare_table
from app.routes.export import ReportRequest, _check_target
from app.store import LoadError, store

router = APIRouter()




# =============================================================================
# BACKGROUND JOBS (phase 5): progress + cancel for long operations
# =============================================================================

class JobRequest(BaseModel):
    kind: str                         # open | report | compareAll | exportCsv
    body: dict = {}
    label: str = ""



@router.post("/api/jobs")
def start_job(req: JobRequest):
    b = req.body
    if req.kind == "open":
        paths, settings = list(b.get("paths") or []), b.get("settings")

        def work(job):
            # P4: several at once within the memory budget; each file its share of the bar
            opened, errors = open_paths(paths, settings, job.report, job.cancelled)
            if job.cancelled():
                raise JobCancelled()
            return {"opened": opened, "errors": errors}
    elif req.kind == "report":
        rr = ReportRequest(**b)
        # RP-1: + md - the Markdown the command line's `report --format md` writes, from the Report screen's Save as
        ext = {"html": ".html", "pdf": ".pdf", "docx": ".docx", "tex": ".zip", "texpdf": ".pdf", "deck": ".html", "pptx": ".pptx", "md": ".md"}.get(rr.format)
        if not ext:
            fail(400, "Unknown report format.")
        path = _check_target(rr.path, ext)

        if rr.format in ("deck", "pptx") and rr.text is None:
            fail(400, "A presentation is made from a written report: open Report and write or insert one first.")
        if rr.format == "md" and rr.text is None:
            fail(400, "Markdown is made from a written report: open Report and write or insert one first.")

        def work(job):
            body = rr.model_dump()
            job.report(0.05, "prepare")
            with atomic_path(path) as tmp:     # O3: the old report stays until the new one is complete
                if rr.text is not None:        # RE1: the report the user wrote
                    from app.reportdoc import build_doc
                    # Markdown's pictures go into <name>_files beside the report: named after the file itself, not after
                    # the temporary one its text is written to
                    page = build_doc(store, body, rr.format, path if rr.format == "md" else tmp, progress=job.report)
                    if page is not None:
                        _write_text(tmp, page)
                elif rr.format == "html":
                    _write_text(tmp, reports.build_html(store, body, progress=job.report))
                elif rr.format == "pdf":
                    report_office.build_pdf(store, body, tmp, progress=job.report)
                else:
                    report_office.build_docx(store, body, tmp, progress=job.report)
            out = {"path": path, "size": os.path.getsize(path)}
            if rr.text is not None and store.runs:     # TM1 (spec ★ A11): the verdicts beside the written report
                from app.verdict_rows import against_in, profile_in, write_beside
                try:
                    out["results"] = write_beside(store, list(store.runs), path, rr.lang or "en", "", profile_in(rr.text),
                                                  against_in(rr.text))
                except Exception as e:                  # the report is made; its results file is a bonus - said, not fatal
                    out["resultsError"] = str(e) or e.__class__.__name__
            return out
    elif req.kind == "reloadAll":
        def work(job):
            res = store.reload_all(progress=lambda f, name: job.report(f, name), cancelled=job.cancelled)
            job.report(1.0, "read")
            return res
    elif req.kind == "reload":
        # one file read again from the disk, in the background with progress (a big log used to be
        # one long request: the page waited without a sign of life and could give up on it)
        rid = str(b.get("id") or "")
        if rid not in store.runs:
            fail(404, "File is not open.")

        def work(job):
            try:
                lr = store.reload(rid)
            except KeyError:
                raise LoadError("This file is no longer open.") from None
            job.report(1.0, "read")
            return store.describe(lr)
    elif req.kind == "timeAxis":
        # another time column / unit for one file: it is read again (a big file takes a while)
        rid = str(b.get("id") or "")
        if rid not in store.runs:
            fail(404, "File is not open.")
        try:
            scale, own, offset = float(b.get("scale", 1.0)), float(b.get("ownScale", 1.0)), float(b.get("offset", 0.0))
        except (TypeError, ValueError):
            fail(400, "The scale and the offset must be numbers.")
        column = b.get("column") or None
        # positions on the old axis, in the page's order (not numbers -> None in the answer)
        times = [float(t) if isinstance(t, (int, float)) else float("nan") for t in (b.get("times") or [])]

        parts = b.get("parts") if isinstance(b.get("parts"), dict) else None

        def work(job):
            try:
                res = store.set_time_axis(rid, column, scale, own, offset, times, parts)
            except KeyError:
                raise LoadError("This file is no longer open.") from None
            job.report(1.0, "read")
            return res
    elif req.kind == "summarizeFolder":
        # M2: the Runs matrix's measures over a folder of recordings that are not open - each read into a store
        # of its own, measured and closed (memory: one file's); the rows go to Sweeps
        # FL1: no measures given -> the folder's own measures.json (and its name pattern, unless one is given)
        from app.store import Store
        from svcore import summary
        folder = os.path.abspath(os.path.expanduser(str(b.get("folder") or "")))
        if not os.path.isdir(folder):
            fail(400, f"Folder not found: {folder}")
        measures, pattern = b.get("measures") or [], str(b.get("pattern") or "")
        try:
            summary.check(measures)
            kept = None if measures else summary.folder_measures(folder)
        except summary.SummaryError as e:
            fail(400, str(e))
        if kept:
            measures, pattern = kept[0], pattern or kept[1]
        if not measures:
            fail(400, f"No measures for {folder}: define them in Investigate > Runs matrix on one of its recordings, "
                      f"or put a {summary.MEASURES_FILE} beside the recordings.")
        files = summary.folder_files([folder])
        if not files:
            fail(400, f"No recordings in {folder}.")

        def open_one(path):
            st = Store()
            return st, st.open_file(path).id

        def work(job):
            from app.checks import verdict_columns     # CC13: each run's requirements, a column each
            from app import pyops                      # 1.40: Python measures run in the operations worker
            cols, rows, skipped = summary.summarize_files(files, measures, pattern, open_one,
                                                          job.report, job.cancelled, more=verdict_columns, pyop=pyops.measure)
            if job.cancelled():
                raise JobCancelled()
            return {"columns": cols, "rows": rows, "skipped": skipped}
    elif req.kind == "sweepAcross":
        # TR9: across a column / the working assumptions - one answer per combination (a big table: seconds each); in
        # the background with progress, and cancelled when the user changes the question meanwhile
        from app.routes.sweep import _get, counting_of
        from svcore import sweep as _sweep
        from svcore.sweep.transfer import for_page, transfer_spec
        tid, q, spec = str(b.get("id") or ""), b.get("question") or {}, b.get("across") or {}
        t = _get(tid)
        q = counting_of(t, q)

        def work(job):
            try:
                return for_page(transfer_spec(t["df"], q, spec, progress=lambda n, m: job.report(n / max(1, m), f"{n} / {m}")))
            except (_sweep.QuestionError, _sweep.DerivedError) as e:
                raise LoadError(str(e)) from None
    elif req.kind == "sweepCall":
        # LF2 (c): a Sweeps question on millions of runs (evaluate / summary / run-charts) as a job - the jobs bar and
        # Stop instead of a page that waits with no word; the page keeps its last answer meanwhile
        from fastapi import HTTPException
        from app.routes import sweep as sw
        calls = {"evaluate": (sw.QuestionReq, sw.sweep_evaluate), "summary": (sw.SummaryReq, sw.sweep_summary),
                 "run-charts": (sw.RunChartsReq, sw.sweep_run_charts)}
        what = calls.get(str(b.get("call") or ""))
        if not what:
            fail(400, f"Unknown Sweeps call: {b.get('call')}")
        model, fn = what
        args = model(**(b.get("body") or {}))

        def work(job):
            job.report(0.05, "work")
            try:
                return fn(args)
            except HTTPException as e:
                raise LoadError(str(e.detail)) from None
    elif req.kind == "sweepOpen":
        # a Sweeps table opened in the background (owner, 2026-12-06: "an 800 MB file took long - the app must not get
        # stuck"): its phases on the bar, Stop between them
        from app.routes.sweep import open_table
        from svcore import sweep as _sweep
        path = str(b.get("path") or "")

        def work(job):
            try:
                return open_table(path, progress=job.report)
            except _sweep.SweepError as e:
                raise LoadError(str(e)) from None
    elif req.kind == "compareAll":
        ca = CompareAllRequest(**b)
        _tolerances(ca)                       # 26.U5: a wrong tolerance is said now, not as a failed job

        def work(job):
            rows = compare_table(ca, job.report)
            return {"signals": rows, "shifts": compare_shifts(ca, rows)}     # IV10: a file shifted in time, said
    else:
        fail(400, f"Unknown job: {req.kind}")
    job = jobs.start(req.kind, req.label or req.kind, work)
    return job.to_dict()



@router.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    job = jobs.get(job_id)
    if not job:
        fail(404, "Unknown job.")
    return job.to_dict()



@router.post("/api/jobs/{job_id}/cancel")
def job_cancel(job_id: str):
    return {"cancelled": jobs.cancel(job_id)}
