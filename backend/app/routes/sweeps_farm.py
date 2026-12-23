"""W17 / W18: hand a study's runs to the user's launcher application, and the smart-sweep demo.
The shapes are the W0 contract (tests/fixtures/sweeps/)."""
from typing import NoReturn, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.common import fail
from app.routes.sweeps_common import StudyReq, study_of, study_or_demo_work
from svcore import demo, launcher, loop, sweeps_common
from svcore import study as studies

router = APIRouter()


def refuse(e: launcher.LauncherError) -> NoReturn:
    """409 with what happened; `X-Sweeps-Code` names the kind (study_busy: another program runs the study - who and
    which round is `runner` of /api/sweeps/loop/progress)."""
    code = getattr(e, "code", None)
    raise HTTPException(status_code=409, detail=str(e), headers={"X-Sweeps-Code": code} if code else None)


class SubmitReq(StudyReq):
    round: Optional[int] = None            # default: the last round
    confirmed: bool = False                # the user saw the exact command this session (the panel asks once)
    dry_run: bool = False
    clean: Optional[bool] = None           # EV3: empty the results folder first (None: as the study says)


class DemoReq(StudyReq):
    action: str = "next"                   # "next" | "run" (until converged) | "reset" | "stop"
    max_rounds: Optional[int] = None


@router.post("/api/sweeps/launcher/submit")
def launcher_submit(req: SubmitReq):
    """Write the round's parameter files and run the launcher command from the SAVED study (never from a
    table or a result). Not confirmed yet: the exact command comes back with needs_confirm, nothing runs."""
    if req.study is not None:
        fail(400, "The launcher runs only a saved study: save it, then send study_path.")
    s = study_of(req)
    try:
        if req.dry_run or not req.confirmed:
            out = launcher.submit(s, req.round, dry_run=True)
            out["needs_confirm"] = not req.dry_run
            return out
        return loop.send(s, lambda: launcher.submit(s, req.round, wait=False, clean=req.clean))
    except launcher.LauncherError as e:
        refuse(e)


class CommandsReq(StudyReq):
    round: Optional[int] = None            # the round whose folders are answered (default: the last round, or round 1)


@router.post("/api/sweeps/launcher/commands")
def launcher_commands(req: CommandsReq):
    """SM-E3: the whole command of a few real runs, for Run settings - the panel's study as it is now (unsaved edits
    too) - and (SM-E19) the folders of the round, resolved: answered without a command too (`runs` is then empty).
    Read only: nothing is written, saved or started."""
    s = study_of(req)
    if req.study is not None and not req.study_path:
        s.path = ""                        # not saved: its folder is not known (study_of gives it a place to count from)
    try:
        return loop.command_preview(s, req.round)
    except (launcher.LauncherError, ValueError) as e:
        fail(409, str(e))


class TryReq(StudyReq):
    run_id: str = ""                       # which of the shown runs (default: the first)


@router.post("/api/sweeps/launcher/try")
def launcher_try(req: TryReq):
    """SM-E4: one run of the SAVED study started now, to see what happens - apart from every round (next/try_run)."""
    if req.study is not None:
        fail(400, "The launcher runs only a saved study: save it, then send study_path.")
    s = study_of(req)
    try:
        return loop.try_run(s, req.run_id)
    except (launcher.LauncherError, ValueError) as e:
        fail(409, str(e))


class CleanReq(StudyReq):
    round: Optional[int] = None            # default: the last round (the one a launcher sends)
    next: bool = False                     # the round the loop proposes next (the last + 1, or round 1)


@router.post("/api/sweeps/launcher/clean-preview")
def launcher_clean_preview(req: CleanReq):
    """EV3: what *Empty it before the round* would delete - each results folder, how many files its pattern finds,
    and whether it may be emptied (only a folder inside the study's folder; the reason when not). Nothing deleted."""
    s = study_of(req)
    try:
        return loop.clean_preview(s) if req.next else launcher.clean_preview(s, req.round)
    except (launcher.LauncherError, ValueError) as e:
        fail(409, str(e))


@router.get("/api/sweeps/launcher/status")
def launcher_status(study_path: str, round: Optional[int] = None, collect: bool = True):
    """The round's runs and their states; collect false (EV4's live table, polled): read only, nothing written."""
    s = study_of(StudyReq(study_path=study_path))
    try:
        return launcher.status(s, round, collect=collect, save=collect)
    except launcher.LauncherError as e:
        fail(409, str(e))


class RoundReq(StudyReq):
    round: Optional[int] = None            # default: the last round


@router.post("/api/sweeps/launcher/merge")
def launcher_merge(req: RoundReq):
    """EV4 *Merge again*: the merge program run again (when the study merges by one), the round's rows read again,
    its table and round_report.json written; the report."""
    s = study_of(req)
    try:
        return launcher.merge(s, req.round)
    except (launcher.LauncherError, ValueError, OSError) as e:
        fail(409, str(e))


@router.post("/api/sweeps/launcher/rerun-failed")
def launcher_rerun_failed(req: RoundReq):
    """EV4 *Re-run failed*: the round's failed runs (and those with no result) sent again, in the background."""
    if req.study is not None:
        fail(400, "The launcher runs only a saved study: save it, then send study_path.")
    s = study_of(req)
    try:
        return loop.send(s, lambda: launcher.rerun_failed(s, req.round))
    except launcher.LauncherError as e:
        refuse(e)


@router.get("/api/sweeps/launcher/log")
def launcher_log(study_path: str, run_id: str, round: Optional[int] = None):
    """EV4: the end of one run's own log (its program's output) - the live table's *log*."""
    import os
    s = study_of(StudyReq(study_path=study_path))
    try:
        rdir = launcher.round_dir(s, launcher.get_round(s, round))
    except launcher.LauncherError as e:
        fail(409, str(e))
    if not run_id.replace("_", "").replace("-", "").isalnum():
        fail(400, "run_id: letters, digits, - and _ only.")
    path = launcher.run_log(rdir, run_id)
    if not os.path.isfile(path):
        fail(404, f"Run {run_id} has no log of its own (it has not started, or the study's command line ran it).")
    return {"path": path, "text": launcher._tail(path, 200)}


class WholeReq(StudyReq):
    table: str                             # the study table's id


@router.post("/api/sweeps/whole-table")
def whole_table(req: WholeReq):
    """EV0f: a system's one table (every round, a `round` column) written beside the round folders; its path."""
    s = study_or_demo_work(req.study_path) if req.study_path else study_of(req)
    try:
        return {"path": launcher.whole_table(s, req.table)}
    except (launcher.LauncherError, sweeps_common.StudyError, OSError, ValueError) as e:
        fail(409, str(e))


def _demo_study(req_path: Optional[str], reset: bool = False) -> studies.Study:
    if not req_path:
        fail(400, "No demo study: send study_path.")
    try:
        return demo.prepare(req_path, reset=reset)
    except (OSError, ValueError, launcher.LauncherError) as e:
        fail(409, str(e))


def _progress(s: studies.Study) -> dict:
    try:
        return demo.progress(s)
    except (launcher.LauncherError, sweeps_common.StudyError) as e:
        fail(409, str(e))


@router.post("/api/sweeps/demo/step")
def demo_step(req: DemoReq):
    """Next round / Run until converged (in the background; poll /progress), Reset, Stop."""
    s = _demo_study(req.study_path, reset=req.action == "reset")
    try:
        if req.action in ("next", "run"):
            demo.start_background(s, req.action, req.max_rounds)
        elif req.action == "stop":
            loop.stop(s)
        elif req.action != "reset":
            fail(400, f"Unknown demo action '{req.action}' (next, run, reset, stop).")
    except launcher.LauncherError as e:
        fail(409, str(e))
    return _progress(s)


@router.get("/api/sweeps/demo/progress")
def demo_progress(study_path: str):
    return _progress(_demo_study(study_path))


# ------------------------------------------------------------------ the loop for any study (owner, 2026-11-13)

class LoopReq(StudyReq):
    action: str = "run"                    # "next" (one round) | "run" (until converged) | "stop" | "stop_now" | "reset" | "start_over"
    max_rounds: Optional[int] = None
    clean: Optional[bool] = None           # EV3: empty the results folder before each round (None: as the study says)
    strategy: Optional[str] = None         # EV5: how the next round is chosen, this time only (None: the study's next.strategy)
    manual: Optional[dict] = None          # EV5: a new envelope by hand for the next round {envelope: {param: text}, pick}


@router.post("/api/sweeps/loop")
def loop_step(req: LoopReq):
    """Signal Viewer as the manager of the runs: propose -> run (your program or launcher) -> wait for the results
    in their folder -> rank -> propose ..., in the background; poll /api/sweeps/loop/progress."""
    if req.study is not None:
        fail(400, "The loop runs a saved study: save it, then send study_path.")
    s = study_of(req)
    try:
        if req.action in ("next", "run"):
            loop.start_background(s, req.action, req.max_rounds, clean=req.clean, strategy=req.strategy,
                                  manual=req.manual if req.action == "next" else None)
        elif req.action == "stop":
            loop.stop(s)
        elif req.action == "stop_now":                 # EV2: the running processes ended, the rest never started
            loop.stop(s)
            launcher.stop_now(s)
        elif req.action == "reset":
            if loop.busy(s):
                fail(409, "A round is running: stop the loop and wait for the round to finish first.")
            loop.reset(s)
        elif req.action == "start_over":               # round 1 again: the rounds' folders moved aside, not deleted
            try:
                moved = loop.start_over(s)
            except OSError as e:
                fail(409, f"The rounds' folders could not be moved aside: {e}. Close any program that has a file of "
                          "them open (Excel, an editor, a running run) and try again.")
            return {**loop.progress(studies.load(s.path)), "started_over": moved}
        else:
            fail(400, f"Unknown loop action '{req.action}' (next, run, stop, stop_now, reset, start_over).")
    except launcher.LauncherError as e:
        refuse(e)
    return loop.progress(studies.load(s.path))


@router.get("/api/sweeps/loop/progress")
def loop_progress(study_path: str):
    s = study_of(StudyReq(study_path=study_path))
    return loop.progress(s)


@router.post("/api/sweeps/loop/progress")
def loop_progress_now(req: StudyReq):
    """MS-1: the progress of the study as the panel has it now (unsaved edits: `study`, with `study_path` for its
    folder) - a goal or a column changed in the middle of the rounds is said at once, before the study is saved or a
    round is run. Nothing is written."""
    return loop.progress(study_of(req))


class CopyDemoReq(BaseModel):
    study_path: str                        # the demo study (the examples' one)
    folder: str                            # a new or empty folder


@router.post("/api/sweeps/demo/copy")
def demo_copy(req: CopyDemoReq):
    """Make the demo your own: its study and program copied into a folder, ready to change and run."""
    try:
        return {"path": demo.copy_to(req.study_path, req.folder)}
    except (OSError, launcher.LauncherError) as e:
        fail(409, str(e))
