"""W17 / W18: hand a study's runs to the user's launcher application, and the smart-sweep demo.
The shapes are the W0 contract (tests/fixtures/sweeps/)."""
import os
from typing import Any, Dict, List, NoReturn, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.common import fail
from app.routes.sweeps_common import StudyReq, study_of, study_or_demo_work
from svcore import demo, launcher, loop, study_lock, sweeps_common
from svcore.launch import jobs, remote
from svcore import study as studies
from svcore import study_edit
from svcore.launch import sample

router = APIRouter()


def refuse(e: launcher.LauncherError) -> NoReturn:
    """409 with what happened; `X-Sweeps-Code` names the kind (study_busy: another program runs the study - who and
    which round is `runner` of /api/sweeps/loop/progress)."""
    code = getattr(e, "code", None)
    raise HTTPException(status_code=409, detail=str(e), headers=remote.headers(e) if isinstance(e, remote.NotStarted) else {"X-Sweeps-Code": code} if code else None)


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
        return loop.send(s, lambda: launcher.submit(s, req.round, wait=False, clean=req.clean), {"send": "submit", "round": req.round, "clean": req.clean})
    except launcher.LauncherError as e:
        refuse(e)


class CommandsReq(StudyReq):
    round: Optional[int] = None            # the round whose folders are answered (default: the last round, or round 1)
    view: Optional[str] = None             # RN-2: one run of the table - "next" (the round about to be sent) | "sent" (the last)
    run: Optional[int] = None              # ... by its number (default: the first)
    place: str = ""                        # SWP-4: a study with no file yet - the file it would first be saved as
    fill: bool = False                     # SWP-4: values not typed yet are sample ones (launch/sample.py): `sampled` says which


@router.post("/api/sweeps/launcher/commands")
def launcher_commands(req: CommandsReq):
    """SM-E3: the whole command of a few real runs, for Run settings - the panel's study as it is now (unsaved edits
    too) - and (SM-E19) the folders of the round, resolved: answered without a command too (`runs` is then empty).
    Read only: nothing is written, saved or started."""
    sampled: List[Dict[str, str]] = []
    no_columns = False
    if req.fill and req.study is not None:
        try:
            study, sampled, no_columns = sample.filled(req.study)
        except (study_edit.EditError, ValueError) as e:
            fail(409, str(e))
        req = req.model_copy(update={"study": study})
    s = study_of(req)
    unsaved = req.study is not None and not req.study_path
    if unsaved:
        s.path = os.path.abspath(req.place) if req.place else ""      # not saved, and no place for it yet: its folder is not known
    try:
        out = loop.command_preview(s, req.round, req.view, req.run)
        if unsaved and out.get("folders"):
            out["folders"]["saved"] = False                              # (the folders are where the first save would put them)
        if unsaved and not req.place:
            out = sample.unplaced(out)
        return {**out, "sampled": sampled, "no_columns": no_columns}
    except (launcher.LauncherError, sweeps_common.StudyError, ValueError) as e:
        fail(409, str(e))


class TryReq(StudyReq):
    run_id: str = ""                       # which of the shown runs (default: the first)
    view: Optional[str] = None             # RN-2: the table's run, as /commands
    run: Optional[int] = None


@router.post("/api/sweeps/launcher/try")
def launcher_try(req: TryReq):
    """SM-E4: one run of the SAVED study started now, to see what happens - apart from every round (next/try_run)."""
    if req.study is not None:
        fail(400, "The launcher runs only a saved study: save it, then send study_path.")
    s = study_of(req)
    try:
        return loop.try_run(s, req.run_id, req.view, req.run)
    except (launcher.LauncherError, sweeps_common.StudyError, ValueError) as e:
        fail(409, str(e))


class CountReq(StudyReq):
    id: str                                # which try (its answer's `count.id`)
    on: bool = True


@router.post("/api/sweeps/launcher/try/count")
def launcher_try_count(req: CountReq):
    """FIN-1 B2 *Count it in round 1*: the tried run is not run again when its round is sent; on false: it is, as any other."""
    if req.study is not None:
        fail(400, "The launcher runs only a saved study: save it, then send study_path.")
    try:
        return launcher.count_tried(study_of(req), req.id, req.on)
    except (launcher.LauncherError, OSError) as e:
        fail(409, str(e))


class RoundTableReq(StudyReq):
    view: str = "next"                     # "next": the round about to be sent, with the user's changes | "sent": the last one
    offset: int = 0
    limit: int = 100
    only: str = ""                         # sent: "failed" - the runs that failed or gave no result
    runs: Optional[List[int]] = None       # sent: only the runs of these numbers (the starred ones: the page has them, saved or not)
    ask: bool = False                      # my optimizer run now for the round (its answer is kept, and sent)


@router.post("/api/sweeps/round")
def round_table(req: RoundTableReq):
    """RN-2: a page of the round's runs, before it is sent and after. Nothing is written, saved or started - but `ask`,
    which runs the user's optimizer in the round's folder."""
    s = study_of(req)
    if req.ask and not req.study_path:
        fail(400, "Save the study first: your optimizer runs in the round's folder, beside it.")
    if req.study is not None and not req.study_path:
        s.path = ""
    try:
        return loop.round_table(s, req.view, req.offset, req.limit, req.only, req.ask, req.runs)
    except (launcher.LauncherError, sweeps_common.StudyError, ValueError) as e:
        fail(409, str(e))


class AroundReq(StudyReq):
    of: Optional[Any] = None               # "best" | {input: value}; missing: what the study says, else the best
    without: Optional[List[str]] = None    # the inputs unticked now; missing: those the study remembers


@router.post("/api/sweeps/around")
def around_look(req: AroundReq):
    """W4, *Look closer around ★*: what a round around one combination would run, input by input, before it is chosen. The page
    then writes `next.around` = {of, not} with `next.strategy` near; the round's table (/round) shows and sends just that."""
    from svcore import around
    try:
        return around.look(study_of(req), req.of, req.without)
    except (sweeps_common.StudyError, ValueError) as e:
        fail(409, str(e))


class RoundFileReq(StudyReq):
    path: str                              # the CSV to write / read


@router.post("/api/sweeps/round/export")
def round_export(req: RoundFileReq):
    """The runs that would be sent, as a CSV (their numbers and inputs)."""
    from svcore.atomic import atomic_write
    try:
        text = loop.round_file(study_of(req))
        atomic_write(req.path, text)
    except (launcher.LauncherError, sweeps_common.StudyError, ValueError) as e:
        fail(409, str(e))
    except OSError as e:
        fail(400, f"The runs could not be written to {req.path}: {e.strerror or e}.")
    return {"path": req.path, "rows": text.count("\n") - 1}


@router.post("/api/sweeps/round/import")
def round_import(req: RoundFileReq):
    """A CSV of runs read as changes to the round about to be sent (`next.edited_runs`); nothing is written."""
    try:
        with open(req.path, encoding="utf-8-sig") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError) as e:
        fail(400, f"The file {req.path} could not be read: {e}")
    try:
        return {"edits": loop.round_file(study_of(req), text)}
    except (launcher.LauncherError, sweeps_common.StudyError, ValueError) as e:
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
        return loop.clean_preview(s) if req.next else launcher.clean_preview(s, req.round if req.round is not None else (w.round if (w := launcher.written(s)) else None))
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
        return loop.read_round(s, launcher.get_round(s, req.round).round)
    except (launcher.LauncherError, ValueError, OSError) as e:
        fail(409, str(e))


@router.post("/api/sweeps/launcher/rerun-failed")
def launcher_rerun_failed(req: RoundReq):
    """EV4 *Re-run failed*: the round's failed runs (and those with no result) sent again, in the background."""
    if req.study is not None:
        fail(400, "The launcher runs only a saved study: save it, then send study_path.")
    s = study_of(req)
    try:
        return loop.send(s, lambda: launcher.rerun_failed(s, req.round), {"send": "rerun", "round": req.round})
    except launcher.LauncherError as e:
        refuse(e)


class AgainReq(StudyReq):
    rounds: List[int]
    table: Optional[str] = None           # of this table alone: a screen of one table counts its own


class NoResultReq(StudyReq):
    rounds: Optional[List[int]] = None
    table: Optional[str] = None


@router.post("/api/sweeps/no-result")
def no_result(req: NoResultReq):
    """*Why?*: the runs with no result - of a table, of these rounds - each once, with its reason."""
    from svcore import whole
    return {"runs": whole.no_result(study_of(req), req.table, req.rounds)}


@router.post("/api/sweeps/loop/again")
def loop_again(req: AgainReq):
    """*Run the N that are missing*: of these rounds, each run that has no result, once."""
    s = study_of(req)
    try:
        return loop.run_again(s, req.rounds, req.table)
    except launcher.LauncherError as e:
        refuse(e)
    except ValueError as e:
        fail(409, str(e))


class UnmatchedReq(StudyReq):
    round: Optional[int] = None
    choice: Optional[str] = None           # "by_number" | "left_out" | null (neither)


@router.post("/api/sweeps/launcher/unmatched")
def launcher_unmatched(req: UnmatchedReq):
    """B7: *Count by number* / *Leave out* for a round whose rows came back with other inputs than its runs were sent -
    kept in the SAVED study. The round's status, counted anew."""
    if req.study is not None:
        fail(400, "The choice is kept in the saved study: save it, then send study_path.")
    s = study_of(req)
    try:
        return loop.choose_unmatched(s, launcher.get_round(s, req.round).round, req.choice)
    except launcher.LauncherError as e:
        refuse(e)
    except (ValueError, OSError) as e:
        fail(409, str(e))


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
    s = study_or_demo_work(req.study_path) if req.study_path and req.study is None else study_of(req)
    try:
        return {"path": launcher.whole_table(s, req.table)}
    except (launcher.LauncherError, sweeps_common.StudyError, OSError, ValueError) as e:
        fail(409, str(e))


def _demo_study(req_path: Optional[str]) -> studies.Study:
    if not req_path:
        fail(400, "No demo study: send study_path.")
    try:
        return demo.prepare(req_path)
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
    if req.action == "reset":
        if not req.study_path:
            fail(400, "No demo study: send study_path.")
        try:
            s, kept = demo.reset(req.study_path)
        except (OSError, ValueError, launcher.LauncherError) as e:
            fail(409, str(e))
        return {**_progress(s), "started_over": {"moved_to": kept}}
    s = _demo_study(req.study_path)
    try:
        if req.action in ("next", "run"):
            demo.start_background(s, req.action, req.max_rounds)
        elif req.action == "stop":
            loop.stop(s)
        else:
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
    begin: Optional[dict] = None           # C2: later - {at: seconds since 1970} | {after: the id of a study in the list}
    shown: Optional[str] = None            # RN-2: the proposal the table showed (another one now is not sent in its place)


@router.post("/api/sweeps/loop")
def loop_step(req: LoopReq):
    """Signal Viewer as the manager of the runs: propose -> run (your program or launcher) -> wait for the results
    in their folder -> rank -> propose ..., in the background; poll /api/sweeps/loop/progress."""
    if req.study is not None:
        fail(400, "The loop runs a saved study: save it, then send study_path.")
    if req.action in ("stop", "stop_now") and req.study_path and not os.path.isfile(req.study_path):
        # renamed, moved or deleted while it runs: its manager still hears it, by its lock - and one that only waits, by the list
        job = jobs.id_of(req.study_path)
        if (jobs.read(job) or {}).get("begin"):
            jobs.change(job, {"begin": "never"})
        elif study_lock.ask_stop(req.study_path, req.action == "stop_now") is None:
            fail(404, f"The study file is not there any more ({req.study_path}), and nothing runs for it.")
        return {"running": True}
    s = study_of(req)
    try:
        if req.action in ("next", "run"):
            loop.start_background(s, req.action, req.max_rounds, clean=req.clean, strategy=req.strategy,
                                  manual=req.manual if req.action == "next" else None,
                                  shown=req.shown if req.action == "next" else None, begin=req.begin)
        elif req.action == "stop":
            loop.stop(s)
        elif req.action == "stop_now":                 # EV2: the running processes ended, the rest never started
            loop.stop(s, now=True)
        elif req.action == "go_on":                    # U6: a round that paused after its first failures
            if not loop.go_on_anyway(s):
                fail(409, "No round of this study is paused.")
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
            fail(400, f"Unknown loop action '{req.action}' (next, run, stop, stop_now, go_on, reset, start_over).")
    except launcher.LauncherError as e:
        refuse(e)
    return loop.progress(studies.load(s.path), saved=True)


@router.post("/api/sweeps/rounds-stop")
def rounds_stop(waiting: bool = True):
    """U2 *Stop, go on later*: every round this app runs is ended now, its end written; the next press runs what is missing. waiting
    false: those that wait to begin go on waiting (the app closes, they need it not)."""
    loop.stop_all(waiting=waiting)
    return {"rounds": loop.running_here()}


@router.post("/api/sweeps/rounds-release")
def rounds_release():
    """U2 *Go on in the background*: the app closes; the rounds go on, and an app opened again shows them."""
    loop.let_go()
    return {"rounds": loop.running_here()}


def _runs() -> dict:
    """This computer's, and what was started from here on others (`computers`)."""
    return {**jobs.view(), "computers": remote.view()}


@router.get("/api/sweeps/running")
def running_list(lang: str = "", visible: bool = True):
    """What runs in the background on this computer (svcore/launch/jobs.py `view`), and what ended and was not dismissed. lang:
    the page's, for what is said when no page is in sight; visible: this one is."""
    jobs.seen(visible=visible)
    jobs.speak(lang)
    return _runs()


class ChangeReq(BaseModel):
    id: str
    what: Dict[str, Any]                   # {at_once | cores_per_run | priority | paused}, or {begin: now | never} of one that waits


@router.post("/api/sweeps/running/set")
def running_set(req: ChangeReq):
    """Changed while it runs: taken from the next run that starts."""
    try:
        jobs.change(req.id, req.what)
    except jobs.Unknown as e:
        fail(404, str(e))
    except (OSError, ValueError) as e:
        fail(409, str(e))
    return _runs()


class CoresReq(BaseModel):
    cores: Optional[int] = None            # None: the default again


@router.post("/api/sweeps/running/cores")
def running_cores(req: CoresReq):
    try:
        jobs.set_computer(req.cores)
    except (OSError, ValueError) as e:
        fail(409, str(e))
    return _runs()


@router.get("/api/sweeps/running/history")
def running_history():
    """What ran in the last 30 days, the newest first - also what was dismissed from the list."""
    return {"history": loop.told.history()}


@router.get("/api/sweeps/running/there")
def running_there(id: str):
    """Whether the file of a study that ran is still where it was."""
    return {"there": loop.told.there(id)}


class ToldReq(BaseModel):
    tell: Optional[bool] = None            # a notice of the operating system when a study ends with no page in sight; None: as it is
    command: Optional[str] = None          # the user's own command, run when a study ends ("": none)


@router.post("/api/sweeps/running/told")
def running_told(req: ToldReq):
    try:
        jobs.set_told(req.tell, req.command)
    except (OSError, ValueError) as e:
        fail(409, str(e))
    return _runs()


FAILED_SHOWN = 5


@router.get("/api/sweeps/running/detail")
def running_detail(id: str):
    """What runs now in a study of the list (a line of the Runs page opened): {round, going, failed: the last few} - each run
    with its number, its inputs, how long, and whether it has a log. Read only."""
    path = remote.of_id(id) or (jobs.read(id) or {}).get("study")
    if path is None:
        fail(404, "This study is not in the list any more.")
    s = study_of(StudyReq(study_path=path))
    if not s.history:
        return {"round": 0, "going": [], "failed": []}
    try:
        r = launcher.running_round(s) or s.history[-1]
        st = launcher.status(s, r.round, collect=False, save=False)
    except (launcher.LauncherError, OSError, ValueError) as err:
        fail(409, str(err))
    values = {p.run_id: p.values for p in r.proposals}
    rdir = launcher.round_dir(s, r)

    def why(x: Dict[str, Any]) -> str:
        """What it said last (the round's own word for it comes when the round has ended)."""
        lines = [ln for ln in launcher._tail(launcher.run_log(rdir, x["run_id"]), 5).splitlines() if ln and not ln.startswith("$ ")] if x["log"] else []
        return str(x.get("reason") or (lines[-1][:200] if lines else f"exit code {x['code']}"))

    def said(x: Dict[str, Any]) -> Dict[str, Any]:
        return {"run_id": x["run_id"], "run_index": x["run_index"], "values": values.get(x["run_id"], {}), "seconds": x["seconds"],
                "log": bool(x["log"])}
    return {"round": r.round, "going": [said(x) for x in st["runs"] if x["state"] == "submitted" and x["live"] == "running"],
            "failed": [{**said(x), "reason": why(x)} for x in [x for x in st["runs"] if x["state"] == "failed" or x["live"] == "failed"][-FAILED_SHOWN:]]}


class SeenReq(BaseModel):
    ids: List[str]                         # ended ones that were told
    keep: bool = False                     # told once in a message: its line stays until it is dismissed


@router.post("/api/sweeps/running/seen")
def running_seen(req: SeenReq):
    if not req.keep:
        remote.dismiss(req.ids)
    for e in jobs.entries():
        if e.get("ended_at") and e["id"] in req.ids:
            if req.keep:
                jobs.note(e["id"], e.get("began"), unseen=False)
            else:
                jobs.remove(e["id"])
    return jobs.view()


@router.get("/api/sweeps/rounds-running")
def rounds_running():
    """U2: the rounds this app runs now, for the question before it closes."""
    return {"rounds": loop.running_here()}


@router.get("/api/sweeps/loop/progress")
def loop_progress(study_path: str):
    late = loop.late_of(study_path)
    s = study_of(StudyReq(study_path=study_path))
    return loop.progress(s, late, saved=True)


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
