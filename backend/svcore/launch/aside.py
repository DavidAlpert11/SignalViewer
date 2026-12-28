"""What came back (3): results that stand in the way of a new round are never deleted, they are kept in `old_<date-time>`."""
from __future__ import annotations

import glob
import json
import os
import shutil
import time
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from svcore import placeholders as ph
from svcore import study as studies
from svcore.launch import basics, matching, outside, places, reading


def _made_here(s: studies.Study, d: str) -> bool:
    """The folder holds a round's list (keep_round_file) of a round of this study."""
    for f in glob.glob(os.path.join(glob.escape(d), "round_*_runs.json")):
        try:
            with open(f, encoding="utf-8") as fh:
                if basics._inside(str(json.load(fh)["round_dir"]), s.folder):
                    return True
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return False


def set_aside(s: studies.Study, rounds: Sequence[int], name: str) -> List[Tuple[str, str]]:
    """SM-E16: the results folders of these rounds that are outside the rounds' own folders (`stat/round_1`), to be moved
    by Start over beside themselves (`stat/<name>/round_1`: the same drive): (from, to). Left where they are: one folder
    for every round, and a folder outside the study's that this study did not make."""
    places.mark_folders(s)                                  # (its rounds are forgotten next: it knows a folder of before by them)
    if not basics.results_settings(s)["dir"] or not places.per_round(s):
        return []
    out: Dict[str, str] = {}
    for k in rounds:
        for t in s.tables:
            read, rdir = places.read_dir(s, t.id, k), places._round_path(s, k)[1]
            # (all of the round's own folder, when {{results_dir}} is one)
            d = places.results_dir(s, t.id, k) if {"round", "round_dir"} & set(ph.names(basics.results_settings(s)["dir"])) else read
            if os.path.isdir(d) and not basics._inside(d, rdir) and not basics._inside(rdir, d) and not basics._inside(s.folder, d) \
                    and (basics._inside(d, s.folder) or _made_here(s, read)):
                out[d] = os.path.join(os.path.dirname(d), name, os.path.basename(d))
    return sorted(out.items())


def _clean_refused(s: studies.Study, d: str, rdir: str) -> str:
    """Why a results folder may not be emptied ("" = it may): only a folder inside the study's folder, or (SM-E16: a
    program that writes into its own `bin`) a folder of the round's own elsewhere that this study made - never the
    study's folder, one holding the study file, or one holding the round's own files."""
    base = places._bases(s)["results"]
    if base:
        whose, by = places._whose(s, base, places._results_own(s), basics.results_settings(s)["pattern"])
        if whose == "other":
            return (f"The results folder {d} holds the files of another study ({by or 'its mark names another file'}), so it is never "
                    "emptied: choose another folder.")
        if whose == "unmarked" and basics._inside(d, s.folder) and not basics._inside(s.folder, d):
            return (f"The results folder {d} holds files, and it was not made by this study, so it is never emptied: move them "
                    "away, or choose another folder.")
    if basics._inside(s.folder, d) or not basics._inside(d, s.folder) and not places.per_round(s):
        return (f"The results folder {d} is not inside the study's folder ({s.folder}), so it is never emptied. Choose "
                f"a folder inside it (e.g. {{{{round_dir}}}}/results), one per round (add /round_{{{{round}}}}), or set "
                "*Empty it before the round* to Never.")
    if not basics._inside(d, s.folder) and places._result_files(s, d) and not _made_here(s, d):
        return (f"The results folder {d} holds files, and it was not made by this study (it has no round_<k>_runs.json of "
                "its rounds), so it is never emptied: move them away, or choose another folder.")
    if s.path and basics._inside(s.path, d):
        return f"The results folder {d} holds the study file, so it is never emptied. Choose a folder of its own."
    if basics._inside(rdir, d):
        return (f"The results folder {d} holds the round's own files (its parameters, envelope.json), so it is never "
                f"emptied. Choose a folder of its own, e.g. {{{{round_dir}}}}/results.")
    return ""


def clean_preview(s: studies.Study, k: Optional[int] = None) -> Dict[str, Any]:
    """EV3: what *Empty it before the round* would delete - per results folder its path, the files its pattern finds
    there and whether it may be emptied at all (the reason when not). A study without `results.dir`: nothing."""
    s = places.claimed(s)[0]                                # E1: the folder the round would really take
    k, rdir = places._round_path(s, k)
    R = basics.results_settings(s)
    dirs = []
    if R["dir"]:
        for d in sorted({places.read_dir(s, t.id, k) for t in s.tables}):
            why = _clean_refused(s, d, rdir)
            dirs.append({"path": d, "files": len(places._result_files(s, d)), "allowed": not why, "reason": why})
    return {"round": k, "clean": R["clean"], "pattern": R["pattern"], "dirs": dirs, "files": sum(x["files"] for x in dirs)}


def folders_of(s: studies.Study, k: Optional[int] = None) -> Dict[str, Any]:
    """SM-E19 (owner, 2026-12-22: "where do I change the results dir ... if a path is relative to bin where is it defined,
    and will the app clean it"): the folders of round k as they would be used, before anything runs - the study's, the
    program's, the one each run starts in (`start`: on this PC with a program folder), where the round's results go
    (`results_dir`, a full path) and how the command gets it (`results_arg`: relative when the study says so), and
    what *Empty before a round* would delete there (`clean`; None: no results folder set). `error`: why one of them
    cannot be resolved. `saved` false: the study has no file yet, so its folder is not known. Read only."""
    s, moved = places.claimed(s)                            # E1: as the next round would have them
    k, rdir = places._round_path(s, k)
    R, cfg = basics.results_settings(s), basics.run_settings(s)
    out: Dict[str, Any] = {"round": k, "saved": bool(s.path), "study_dir": s.folder, "program_dir": "", "start": "", "results_dir": "",
                           "results_arg": "", "pattern": R["pattern"] if R["dir"] else "", "error": "", "clean": None, "moved": moved,
                           "added": x.typed if (x := places.added(s)) else "", "run_folder": "/".join(x.run) if x else ""}      # rule R
    try:
        pc = bool(basics.workers(s))
        out["program_dir"] = basics.program_dir(s) if pc else ""
        out["start"] = out["program_dir"] or ("" if pc and cfg["in_program"] else rdir)
        d = places.read_dir(s, s.tables[0].id if s.tables else "", k)
        out["results_dir"] = out["results_arg"] = d
        if pc and cfg["relative"] and out["start"] and not cfg["per_run"]:
            try:
                out["results_arg"] = os.path.relpath(d, out["start"])
            except ValueError:                       # Windows: another drive
                out["error"] = (f"The results folder {d} is on another drive than {out['start']}, where the program starts, so "
                                "it has no relative path: send the full path, or choose a results folder on that drive.")
        if R["dir"]:
            why = _clean_refused(s, d, rdir)
            out["clean"] = {"files": len(places._result_files(s, d)), "allowed": not why, "reason": why}
    except (basics.LauncherError, ValueError) as e:
        out["error"] = str(e)
    return out


def empty_results(s: studies.Study, k: Optional[int] = None) -> int:
    """Empty the round's results folders (the files their pattern finds - nothing else): moved into `old_<date-time>/` beside
    the folder, never deleted (L1); refused with what to change when a folder may not be emptied, or a file stays (open in
    Excel): the round would read it as its own. Returns how many files were moved."""
    pv = clean_preview(s, k)
    now = places.claimed(s)[0]
    bad = next((x for x in pv["dirs"] if not x["allowed"]), None)
    if bad:
        raise basics.LauncherError(bad["reason"])
    pairs = [p for x in pv["dirs"] for p in _aside(places._result_files(now, x["path"]), x["path"])]
    _move_aside(pairs)
    return len(pairs)


_OLD_NAMES: Set[str] = set()


def old_name() -> str:
    """`old_<date-time>`, a new one each time: twice in one second must not put one copy over the other."""
    base = "old_" + time.strftime("%Y-%m-%d_%H%M%S", time.localtime(outside.now()))
    name, n = base, 1
    while name in _OLD_NAMES:
        n += 1
        name = f"{base}_{n}"
    _OLD_NAMES.add(name)
    return name


def _aside(files: Sequence[str], d: str) -> List[Tuple[str, str]]:
    """Where these result files of folder d are kept: (from, to) in a new `old_<date-time>/` beside the folder, under its name."""
    top, name = os.path.dirname(os.path.abspath(d)), old_name()
    return [(f, os.path.join(top, name, os.path.relpath(os.path.abspath(f), top))) for f in files]


def _move_aside(pairs: Sequence[Tuple[str, str]], copy: bool = False) -> None:
    """Result files kept before others take their place. One that cannot be moved (open in Excel): said, and nothing is sent."""
    for f, to in pairs:
        try:
            os.makedirs(os.path.dirname(to), exist_ok=True)
            if os.path.lexists(to):
                raise FileExistsError(17, "a file of that name is kept there already")
            if copy:
                shutil.copy2(f, to)
            else:
                os.replace(f, to)
        except OSError as e:
            raise basics.LauncherError(f"{f} from before could not be moved aside to {os.path.dirname(to)} ({e.strerror or e}): close it if a "
                                "program has it open, then send the round again.") from None


def _keep_old(s: studies.Study, r: studies.Round, ids: Set[str], rerun: bool) -> None:
    """L1: a run about to start may write over a file that is there already (its own of the time before, or, in one folder for every
    round, an older run's of the same number): that file is moved aside first. Runs sent again into a folder with files that say no run
    (one table of the whole round): those are copied, the round still reads them."""
    if not basics.results_settings(s)["dir"]:
        for tid in dict.fromkeys(p.table for p in r.proposals):
            hits = [f for f in glob.glob(places._result_glob(s, tid, "*")) if os.path.isfile(f) and any(i in os.path.basename(f) for i in ids)]
            for d in sorted({os.path.dirname(f) for f in hits}):
                _move_aside(_aside([f for f in hits if os.path.dirname(f) == d], d))
        return
    for d in sorted({places.read_dir(s, t.id, r.round) for t in s.tables}):
        files = places._result_files(s, d)
        if not files:
            continue
        named, number = matching._name_owner(s, r, r.proposals, files), matching._index_owner(r.proposals, files, d)
        _move_aside(_aside([f for f in files if named.get(f) in ids], d))
        # (by a number in its name only: it may be the user's own, kept to be read - a copy of it is enough)
        _move_aside(_aside([f for f in files if f not in named and (number.get(f) in ids or rerun and f not in number)], d), copy=True)
        # (named by its inputs, a program's own way: the same combination ran before, in whatever round, and this run writes that name again)
        same = [] if rerun else _of_inputs(s, r, [f for f in files if f not in named and f not in number], ids)
        _move_aside(_aside(same, d), copy=True)


def _of_inputs(s: studies.Study, r: studies.Round, files: Sequence[str], ids: Set[str]) -> List[str]:
    """The result files whose rows are of the same inputs as these runs."""
    if not files:
        return []
    try:
        df = reading._rows_of(s, basics.round_dir(s, r), files)
        run = matching._by_inputs(df, [p for p in r.proposals if p.run_id in ids], basics.results_settings(s)["tol"]) if not df.empty else None
    except (basics.LauncherError, OSError, ValueError):
        return []
    return [] if run is None else sorted({str(f) for f in df.loc[run.notna(), "__file"]})


def shared_results(s: studies.Study, name: str) -> List[Tuple[str, str]]:
    """Start over with one results folder for every round: its files, moved into `<name>/` beside it (they are the forgotten rounds',
    and the new ones begin at the same numbers). Not where the folder may not be emptied (others' files)."""
    if not basics.results_settings(s)["dir"] or places.per_round(s) or not s.history:
        return []
    out: List[Tuple[str, str]] = []
    k = s.history[-1].round
    for d in sorted({places.read_dir(s, t.id, k) for t in s.tables}):
        if os.path.isdir(d) and not _clean_refused(s, d, places._round_path(s, k)[1]):
            out += [(f, os.path.join(os.path.dirname(d), name, os.path.relpath(f, os.path.dirname(d)))) for f in places._result_files(s, d)]
    return out
