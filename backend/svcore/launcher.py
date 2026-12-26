"""W17: run a study's rounds through the user's own launcher application (Launcher mode).

Signal Viewer does not replace the launcher, does not talk to the farm's scheduler and is never installed on
compute nodes. It speaks the launcher's language, all of it written in the study's ``launcher`` block:

    study --> one parameters file per run (params_template) --> the launcher (submit: sim.exe + params) --> farm
      ^                                                                                                 |
      +----------- results read from where the runs write them (results.glob, by run_id) <--------------+

* ``params_template`` (per table allowed) - one run's parameters file, `{{column}}` from the run's values
  (svcore/placeholders.py; escaped for .xml / .json); written as ``params_name`` (default
  ``{{table}}/{{run_id}}.xml`` / ``.json``) inside the round folder.
* ``submit`` - the launcher's command line as an argument list (never a shell), cwd = the round folder, output to
  ``round_<k>/submit.log``; ``submit_mode`` ``round`` = one command per table with ``{{params_files}}`` (a list
  file of that table's parameter files) and ``{{sim_exe}}``; ``run`` = one command per run with
  ``{{params_file}}`` and ``{{run_id}}``. Placeholders also: ``{{round_dir}}``, ``{{study_dir}}``, ``{{round}}``,
  ``{{table}}`` and ``{{study_cli}}`` (this program's study command line: ``SignalViewer.exe study`` in the
  Portable, ``python -m signalviewer.study`` from the sources).
* A1-A3 - a command per run (``run`` mode, the local pool) may also name the run's input values by their column
  (``{{azimuth}}``), ``{{run_index}}`` (the run's number in the study, kept for good: a program's ``-per``),
  ``{{param_pairs}}`` (an argument of its own: ``name value name value ...`` in the study's column order (CO-1), without
  ``launcher.pairs_exclude``) and ``{{param_count}}`` (how many pairs). Built in by ``run_placeholders`` - the one
  place a run's placeholders are made; a built-in wins over a column of the same name (``placeholder_clashes``).
  A value is always exactly one argument; an integral number is written as an integer, any other repr-exact.
  MC: with a ``monte_carlo`` block also ``{{seed}}`` ``{{mc_index}}`` ``{{mc_count}}`` (svcore/montecarlo.py
  ``placeholders``; ``inside``: ``{{seed}}`` is the base seed) - and the seed column is left out of ``{{param_pairs}}``.
* ``results`` - where a run's result appears (a glob relative to the study, with ``{{run_id}}`` / ``{{table}}``),
  its format (a CSV row, a CSV time series reduced by expressions, JSON with a key path per output) and an
  optional converter command (gets the path, prints one CSV row). A result is found by run_id, else by the run's
  input values; the same run twice counts once (reported).
* ``status`` - done = a result is present; a failure-marker glob; a timeout per round.
* ``local_workers`` - when set, the "launcher" is a local process pool of that size running the command per run
  on this PC: the same path, used to try things without a farm. A4: a study that runs per run on this PC
  (``submit_mode: "run"``, no wrapper, no farm keys) and does not set it gets the number of cores - 1
  (``default_workers``); ``local_workers: 1`` stays one run at a time.
* ``run_as: "wrapper"`` - the round's command (submit_mode ``round``, ``{{params_files}}``) is a sweep wrapper on this
  PC (examples/smart_sweep_demo/sweep_wrapper.py: one simulation per parameters file, its own workers), run in the
  background; the smart-sweep demo (W18) runs this way.

* C2 / C4 / C5 - a farm whose submit command returns at once: ``launcher.submit_returns`` ``"queued"`` (the command
  only queued the runs: its return ends no run - the round ends on results, ``status.failed_glob``, the round's time
  limit, the queue check or Stop now; default ``"done"``: as before), ``launcher.poll`` (the queue check: a command,
  e.g. ``squeue``, run every ``every_s`` seconds; a run whose ``match`` text - default its ``{{run_id}}`` - is no longer
  in its output and that has no result is missing) and ``launcher.cancel`` (run by Stop now, per run when it names
  ``{{run_id}}``, else once per table).

* EV2 - how a run is started: ``launcher.status.run_timeout_s`` (a run stopped after that long: failed, the log
  says so), ``launcher.on_fail`` ``{retries, then: continue | stop}``, ``launcher.workdir`` ``{per_run, keep}`` (each
  run in its own folder ``round_<k>/work/<run_id>`` - for programs that write beside themselves - kept or deleted).
  The local pool runs an external command as a process of its own from threads (``stop_now`` ends them; what has
  not started never starts); the study command line itself keeps its process pool - unless a run has a time limit
  (RB-1): then it too is a process per run, ended at the limit. Placeholders ``{{results_file}}``
  (the exact file a run must write: the results glob of the run), ``{{results_dir}}`` and ``{{envelope}}`` (the
  round's ``envelope.json``: the envelope as typed, the scenarios, the links, the pick and every run with its
  parameters file and results file - for a wrapper that gets the whole round, ``sweep_wrapper.py --envelope``).

What comes back is collected per round into ``round_<k>/collected_<table>.csv`` (the run's inputs, the outputs,
``run_id``): a table whose paths include ``next/round_*/collected_<table>.csv`` grows with each round.

Safety: the command comes only from the study file the user saved (the app shows it before the first run of a
session); values from tables or results never become commands; no shell.
"""
from __future__ import annotations

import concurrent.futures as cf
import fnmatch
import glob
import io
import copy
import datetime
import json
import multiprocessing
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

import pandas as pd

from svcore import montecarlo, night, study_lock
from svcore import placeholders as ph
from svcore.atomic import atomic_path, atomic_write
from svcore import study as studies

SUBMIT_JSON = "submit.json"
ENVELOPE_JSON = "envelope.json"
ROUND_COPY = re.compile(r"round_\d+_runs\.json")         # SM-E7: the round's record beside its results (keep_round_file)
TIMED_OUT, STOPPED = 124, 143        # a run's exit code when its time limit or Stop now ended it


class LauncherError(ValueError):
    """The launcher block cannot be used as it is: the message says what to change."""


def study_cli() -> List[str]:
    """How this program's own study command line is started (a frozen Portable has no python of its own)."""
    if getattr(sys, "frozen", False):
        return [sys.executable, "study"]
    return [sys.executable, "-m", "signalviewer.study"]


# ------------------------------------------------------------------ the round and its files

def get_round(s: studies.Study, k: Optional[int] = None) -> studies.Round:
    if not s.history:
        raise LauncherError("The study has no round yet: run round 1 first (Run, or `signalviewer-study run`).")
    if k is None:
        return s.history[-1]
    for r in s.history:
        if r.round == k:
            return r
    raise LauncherError(f"The study has no round {k} (rounds: {', '.join(str(r.round) for r in s.history)}).")


def written(s: studies.Study) -> Optional[studies.Round]:
    """The last round that was written (*Only write the files*) and never sent - the one *Run the written files* runs; None: there is none."""
    return next((r for r in reversed(s.history) if only_written(s, r)), None)


def written_now(s: studies.Study) -> Optional[Dict[str, Any]]:
    """{round, runs, there}: the round `written`, and how many of its runs have their result already - his own program ran them. Only looked at."""
    r = written(s)
    if r is None:
        return None
    return {"round": r.round, "runs": len(r.proposals), "there": _theirs(s, r)}


def _theirs(s: studies.Study, r: studies.Round) -> int:
    """Of a round only written: how many of its runs have their result, by the run's id or its inputs - or by the number in a file's name when
    the file has a result the study reads (a `notes_1.csv` left in the folder is nobody's result). Only looked at."""
    s = copy.deepcopy(s)
    try:
        st = status(s, r.round, collect=False, save=False)
        if st["counts"]["done"] and st["report"].get("rows_by_number"):
            t = {c for x in s.tables for c in [*(c for c, role in (x.roles or {}).items() if role == "output"), *_asked_names(x)]}
            own = {o for x in s.tables for o, c in x.rename.items() if c in t}
            if t and not (t | own) & set(map(str, _dir_results(s, get_round(s, r.round), round_dir(s, r)).rows.columns)):
                return 0
        return int(st["counts"]["done"])
    except (LauncherError, OSError, ValueError):
        return 0


def was_sent(s: studies.Study, r: studies.Round) -> bool:
    """The app sent this round: its record is there."""
    try:
        return bool(_read_record(round_dir(s, r)).get("started"))
    except LauncherError:
        return False


def ran_to_its_end(s: studies.Study, r: studies.Round) -> Set[str]:
    """The runs of a round whose program was started and ended by itself, whatever came of it - failed and wrote nothing included. Not those Stop, or the
    end of the app, cut off or never let start: those are "not run yet"."""
    done = {p.run_id for p in r.proposals if p.state not in ("pending", "submitted")}
    if len(done) == len(r.proposals) or only_written(s, r):
        return done
    try:
        rdir = round_dir(s, r)
    except LauncherError:
        return done
    rec = _read_record(rdir)
    codes = {**{k: x["code"] for k, x in night.read(rdir)["runs"].items() if x.get("code") is not None}, **(rec.get("exit_codes") or {})}
    done |= {k for k, c in codes.items() if c is not None and c != STOPPED}
    if (rec.get("ended") or {}).get("reason") not in (None, "stopped") and not codes:        # (a launcher of the user's own: the round ended, and that is all that is known)
        done |= {p.run_id for p in r.proposals}
    return done


def only_written(s: studies.Study, r: studies.Round) -> bool:
    return bool(r.proposals) and all(p.state == "pending" for p in r.proposals) and not r.extra.get("sent") and not _read_record(round_dir(s, r))


def _to_send(s: studies.Study, k: Optional[int]) -> studies.Round:
    """The round a submit is of: the one named, else the one that was only written (L1: *Run the written files* took the last round,
    which had run, and emptied its results), else the last. A round that ran whole is never sent again."""
    r = (written(s) if k is None else None) or get_round(s, k)
    if r.proposals and not any(p.state in ("pending", "failed", "submitted") for p in r.proposals):
        raise LauncherError(f"Round {r.round} already ran: every run of it has its result, so nothing was sent and nothing was touched.")
    return r


def round_dir(s: studies.Study, r: studies.Round) -> str:
    # normpath: `next.folder` is written with "/" - one spelling per folder on Windows too (paths are compared)
    return os.path.normpath(os.path.join(s.folder, r.folder or s.next.folder.replace("{{round}}", str(r.round))))


def _template(s: studies.Study, table: studies.TableSpec) -> Tuple[str, str]:
    """The parameters template of a table (its own, else the launcher's) and the format it is escaped for."""
    L = s.launcher
    for text, file in ((table.params_template, table.params_template_file), (L.params_template, L.params_template_file)):
        if text:
            fmt = "json" if text.lstrip().startswith(("{", "[")) else "xml" if text.lstrip().startswith("<") else "raw"
            return text, fmt
        if file:
            path = file if os.path.isabs(file) else os.path.join(s.folder, file)
            try:
                with open(path, encoding="utf-8") as f:
                    return f.read(), ph.fmt_for(path)
            except OSError as e:
                raise LauncherError(f"The parameters template {path} could not be read ({e}).") from None
    raise LauncherError("The launcher block has no params_template: take one real parameters file of your launcher, "
                        "replace its values with {{column}} placeholders and set it as the template.")


def _sim_exe(s: studies.Study, table: studies.TableSpec) -> str:
    exe = table.sim_exe or s.launcher.sim_exe
    return exe if not exe or os.path.isabs(exe) else os.path.join(s.folder, exe)


def _base_values(s: studies.Study, rdir: str, k: int, table: str, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    # a demo study's settings are placeholders too ({{sleep_ms}}, {{noise}}, {{seed}}: W18)
    demo = {"sleep_ms": int(s.demo.sleep_ms), "noise": float(s.demo.noise), "seed": int(s.demo.seed)} if s.demo else {}
    # MC: what every run of the round shares - {{mc_count}}; inside, {{seed}} the base seed (wins over a demo's seed)
    mc = montecarlo.placeholders(montecarlo.settings(s), None)
    return {"round_dir": rdir, "study_dir": s.folder, "round": k, "table": table, "results_dir": results_dir(s, table, k),
            "envelope": os.path.join(rdir, ENVELOPE_JSON), **demo, **mc, **(extra or {})}


# A1: what the app gives every run - a column of the same name cannot override these (placeholder_clashes says so)
RUN_BUILTINS = ("run_id", "run_index", "table", "round", "round_dir", "study_dir", "results_dir", "results_file",
                "envelope", "sim_exe", "params_file", "params_files", "param_pairs", "param_count", "study_cli")


# MC: Monte Carlo's placeholders - built-ins too while the study has a `monte_carlo` block (montecarlo.placeholders)
MC_BUILTINS = ("seed", "mc_index", "mc_count")


def pairs_exclude(s: studies.Study) -> List[str]:
    """A3: the columns `{{param_pairs}}` leaves out (`launcher.pairs_exclude`, e.g. a seed passed by `-seed`)."""
    v = s.launcher.extra.get("pairs_exclude")
    return [v] if isinstance(v, str) else [str(x) for x in v] if isinstance(v, list) else []


def pairs_skipped(s: studies.Study) -> List[str]:
    """What `{{param_pairs}}` leaves out: `pairs_exclude`, and with Monte Carlo on its seed column (a seed is not a
    parameter - it goes by `-seed {{seed}}`), without being asked."""
    mc = montecarlo.settings(s)
    return pairs_exclude(s) + ([mc.column] if mc is not None and mc.column not in pairs_exclude(s) else [])


def sources(s: studies.Study) -> Dict[str, str]:
    """SM-E8 (owner, 2026-12-22: "distance, or Path_to_file.xml:distance - a file for each variable"): the file a value
    replaces a field of (`launcher.sources`: column -> path, as the program is to get it)."""
    v = s.launcher.extra.get("sources")
    return {str(k): x.strip() for k, x in v.items() if isinstance(x, str) and x.strip()} if isinstance(v, dict) else {}


def param_pairs(s: studies.Study, p: studies.Proposal) -> List[str]:
    """A3: `name value name value ...` of the run's input values (the table's own column names) in the study's column
    order (`pair_columns`).
    Left out: `pairs_skipped` (by the table's own or the common name) and a parameter off its branch (SX3: no value).
    One with a file of its own (`sources`) goes as `<file>:<name>`."""
    src, out = sources(s), []
    for own, common in pair_columns(s, p):
        f = src.get(own) or src.get(common)
        f = ph.render(f, {"study_dir": s.folder}, "raw", "launcher.sources") + ":" if f else ""
        out += [f + own, ph.arg_text(p.values[own])]
    rec = s.launcher.extra.get("_recording")         # rule T1: a run with a recording (svcore/recorded.py: a copy's, never saved)
    return out + ([ph.render(str(rec[0]), {"study_dir": s.folder}, "raw", "launcher.record"), ph.arg_text(rec[1])] if rec else [])


def pair_columns(s: studies.Study, p: studies.Proposal) -> List[Tuple[str, str]]:
    """The columns of a run's {{param_pairs}}, in order: (the table's own name, the common name). CO-1: the order the
    user gave the columns (`column_order`, the study's common names) when the study has one, a name it does not list
    after; else the shared parameters, then the rest as the run holds them."""
    t = next((x for x in s.tables if x.id == p.table), None)
    common = dict(t.rename) if t else {}
    own = {c: o for o, c in common.items()}
    skip = set(pairs_skipped(s))
    order = list(dict.fromkeys([own.get(sh.name, sh.name) for sh in s.shared] + list(p.values)))
    mine = s.extra.get("column_order")
    if isinstance(mine, list):
        at = {str(n): i for i, n in enumerate(mine)}

        def place(n: str) -> int:
            return at.get(common.get(n, n), len(at))
        order.sort(key=place)
    return [(n, common.get(n, n)) for n in order
            if n in p.values and p.values[n] is not None and n not in skip and common.get(n, n) not in skip]


SOURCE_MAX = 20_000_000              # a bigger file is not searched for its field (only: it is there)


def source_checks(s: studies.Study, start: str) -> List[Dict[str, Any]]:
    """SM-E8: each file of `sources` as the program would find it from its start folder: is it there, and - an XML -
    does it have the field (<distance>30</distance>), how many times, and its value now. Read only. Found by text, not
    by an XML parser: a file that is not strictly well formed is still the program's to read."""
    out: List[Dict[str, Any]] = []
    for name, given in sources(s).items():
        f = ph.render(given, {"study_dir": s.folder}, "raw", "launcher.sources")
        path = os.path.normpath(os.path.join(start, f))
        row: Dict[str, Any] = {"name": name, "file": f, "path": path, "exists": os.path.isfile(path), "count": None, "value": None}
        out.append(row)
        try:
            if not row["exists"] or not f.lower().endswith(".xml") or os.path.getsize(path) > SOURCE_MAX:
                continue
            with open(path, "rb") as fh:
                raw = fh.read()
        except OSError:
            row["exists"] = False
            continue
        text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", errors="replace")
        text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
        hits = re.findall(rf"<(?:[\w.\-]+:)?{re.escape(name)}(?:\s[^<>]*)?>([^<]*)<", text)
        row["count"], row["value"] = len(hits), hits[0].strip()[:80] if hits else None
    return out


def _plain_names(s: studies.Study, df: pd.DataFrame) -> pd.DataFrame:
    """SM-E8: a result column named as it was sent (`cfg/scen.xml:distance`) is the study's `distance`."""
    src = sources(s)

    def base(f: str) -> str:
        return re.split(r"[\\/]", f)[-1].lower()
    cols = [str(c) for c in df.columns]
    for i, c in enumerate(cols):
        f, _, name = c.rpartition(":")
        if f and name in src and name not in cols and base(f) == base(src[name]):
            cols[i] = name
    df.columns = pd.Index(cols)
    return _one_name(s, df)


def _one_name(s: studies.Study, df: pd.DataFrame) -> pd.DataFrame:
    """Names equal but for case are one column (`Azimuth` for the study's `azimuth`), and an input echoed under the
    study's common name is the table's own. Two inputs of the study that differ in case alone stay two."""
    know: Dict[str, set] = {}
    for t in s.tables:
        back = {c: o for o, c in t.rename.items()}
        own = [back.get(x.name, x.name) for x in s.shared] + list(t.rename) + list(t.roles)
        own += [c for r in s.history for p in r.proposals if p.table == t.id for c in p.values]
        for c in own:
            know.setdefault(c.strip().lower(), set()).add(c)
        inputs = {c for r in s.history for p in r.proposals if p.table == t.id for c in p.values}
        for o, c in t.rename.items():
            if o in inputs and c.strip().lower() not in know:
                know[c.strip().lower()] = {o}
    out = df
    for c in list(df.columns):
        mine = know.get(str(c).strip().lower(), set())
        if len(mine) != 1 or c in mine:
            continue
        to = next(iter(mine))
        if to in out.columns:                        # both are there: one column, the study's name first
            out[to] = out[to].where(out[to].notna(), out[c])
            out = out.drop(columns=c)
        else:
            out = out.rename(columns={c: to})
    if out is not df:
        out.attrs.update(df.attrs)
    return out


def run_placeholders(s: studies.Study, r: studies.Round, p: studies.Proposal, rdir: str,
                     extra: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Any], Dict[str, List[str]]]:
    """A1: the one place a run's placeholders are made - for its parameters file, its command (`run` mode, the local
    pool) and `cancel`. The values: the run's input columns ({{azimuth}}: its table's own names; they override a demo
    setting), the built-ins (RUN_BUILTINS: they win over a column of the same name), Monte Carlo's (MC_BUILTINS, with a
    `monte_carlo` block: per_run {{seed}} {{mc_index}} {{mc_count}} of this run, inside {{seed}} {{mc_count}}; they win
    over a column too) and `extra` (what the caller adds for the round: it wins over all). The lists: {{study_cli}} and
    {{param_pairs}}."""
    t = next((x for x in s.tables if x.id == p.table), None)
    pairs = param_pairs(s, p)
    fixed = {**_base_values(s, rdir, r.round, p.table, extra), "sim_exe": _sim_exe(s, t) if t else "",
             "results_file": results_file(s, p.table, p.run_id, r.round), "run_index": studies.run_index(p),
             "param_count": len(pairs) // 2}
    mc = {k: v for k, v in montecarlo.placeholders(montecarlo.settings(s), p).items() if k not in (extra or {})}
    won = set(RUN_BUILTINS) | set(extra or {}) | set(mc)
    # MS-1: an input no longer varied, fixed at one value (`tables[].only`): the command that still names it gets it
    from svcore.sweeps_common import table_only
    held = {k: v for k, v in (table_only(t) if t else {}).items() if k not in p.values}
    # K2: a renamed input is given by the program's own name - and by the study's, for a command written after the rename
    called = {t.rename[c]: v for c, v in p.values.items() if t.rename.get(c, c) not in {**p.values, **held}} if t else {}
    # an input of another design choice: this run has none, and is written so (null) - whether its values say it or leave it out
    none = {n: None for x in s.shared for n in (x.name, next((o for o, c in (t.rename if t else {}).items() if c == x.name), x.name))} if s.extra.get("options") else {}
    vals = ph.run_values({**fixed, **{k: v for k, v in {**none, **called, **held, **p.values}.items() if k not in won}, **mc}, p.run_id, p.table, r.round)
    return vals, {"study_cli": study_cli(), "param_pairs": pairs}


def placeholder_clashes(s: studies.Study, props: Sequence[studies.Proposal]) -> List[str]:
    """A1: the runs' columns named like a built-in placeholder - in the launcher block that name is the built-in, never
    the column (said with what to do; the column still goes into {{param_pairs}})."""
    mc = montecarlo.settings(s)
    # MC: with the block on, seed / mc_index / mc_count are Monte Carlo's - per_run's own seed column is not a clash
    mine = set(MC_BUILTINS) - ({mc.column} if mc.per_run else set()) if mc is not None else set()
    out = []
    for tid, col in dict.fromkeys((p.table, c) for p in props for c in p.values if c in RUN_BUILTINS or c in mine):
        whose = "the app's" if col in RUN_BUILTINS else "Monte Carlo's"
        out.append(f"Table {tid}: the column '{col}' has the name of a built-in placeholder - {{{{{col}}}}} in the launcher "
                   f"block is {whose} {col}, not the column's value (the column is still in {{{{param_pairs}}}}). "
                   f"To pass it by name, rename the column (in the table and in your program).")
    return out


def cores_default() -> int:
    """A4: how many runs this PC runs at once when the study does not say: every core but one (for the app), at least 1."""
    return max(1, (os.cpu_count() or 2) - 1)


FARM_KEYS = ("submit_returns", "poll", "cancel")     # a study that names one runs on a farm, not on this PC


def default_workers(s: studies.Study) -> Optional[int]:
    """A4: the pool size a study gets when it runs per run on this PC (`submit_mode: "run"`, not a wrapper, no farm
    keys) and sets no `local_workers` - so a round never goes one run at a time by accident; None otherwise (it set
    its own, or the runs are not started here one per run). Shown in Next runs (loop.progress `launcher`)."""
    L = s.launcher
    if L.local_workers or L.submit_mode != "run" or L.run_as == "wrapper" or any(L.extra.get(k) for k in FARM_KEYS):
        return None
    return cores_default()


def workers(s: studies.Study) -> Optional[int]:
    """How many runs the local pool runs at once: `local_workers`, else the A4 default; None: no pool."""
    return max(1, int(s.launcher.local_workers)) if s.launcher.local_workers else default_workers(s)


def command_text(args: Sequence[str]) -> str:
    """A command line as text to read (the preview, the logs): quoted as this OS's shell would need it, so an argument
    with spaces or quotes reads as one argument. Only shown - commands always run as an argument list."""
    import shlex
    return subprocess.list2cmdline(list(args)) if os.name == "nt" else shlex.join(list(args))


CLEAN = ("ask", "always", "never")


def results_settings(s: studies.Study) -> Dict[str, Any]:
    """EV3: where the runs write - a folder (`results.dir`, placeholders {{round_dir}} {{round}} {{table}}
    {{study_dir}} {{program_dir}}) and a pattern (`results.pattern`, default `*.csv`); whether it is emptied before a round
    (`results.clean`: ask / always / never - a study without it: never); how close a row's inputs must be to a run's
    to be its result (`results.match_tol`, relative, default 1e-6). No `dir`: the results glob, as before."""
    ex = s.launcher.results.extra
    d, tol = ex.get("dir"), ex.get("match_tol")
    return {"dir": d.strip() if isinstance(d, str) else "", "pattern": str(ex.get("pattern") or "*.csv").strip() or "*.csv",
            "clean": ex.get("clean") if ex.get("clean") in CLEAN else "never",
            "tol": float(tol) if isinstance(tol, (int, float)) and not isinstance(tol, bool) and tol >= 0 else 1e-6}


# ------------------------------------------------------------------ E1: whose folder it is

MARK = ".signalviewer_study.json"            # in a folder of rounds: the study it is of (a dot file: no pattern finds it)
DEFAULT_RESULTS = "{{study_dir}}/stat/{{study}}/round_{{round}}"       # a new study's (its name filled in when round 1 is sent)


def study_slug(s: studies.Study) -> str:
    """The study's name as a folder's."""
    stem = os.path.basename(s.path)
    stem = stem[:-len(studies.STUDY_SUFFIX)] if stem.endswith(studies.STUDY_SUFFIX) else stem
    return re.sub(r"[^\w\-]+", "_", s.name or stem).strip("_")[:60] or "study"


def _base_of(template: str) -> Tuple[str, str]:
    """A rounds' folder as (the part every round shares, the round's own part): `stat/round_{{round}}` -> `stat`,
    `round_{{round}}`. One folder for every round: ('results', '')."""
    parts = template.replace("\\", "/").rstrip("/").split("/")
    i = next((i for i, x in enumerate(parts) if {"round", "table", "round_dir"} & set(ph.names(x))), len(parts))
    return "/".join(parts[:i]), "/".join(parts[i:])


def _bases(s: studies.Study) -> Dict[str, str]:
    """The two folders a study's rounds are kept in, as full paths: `rounds` (next/) and `results` ('' when the results are
    inside the rounds' own folders, or read by a glob)."""
    out = {"rounds": os.path.normpath(os.path.join(s.folder, _base_of(s.next.folder)[0] or ".")), "results": ""}
    d = results_settings(s)["dir"]
    if d and "round_dir" not in ph.names(d):
        base = _base_of(d)[0]
        try:
            vals = {"study_dir": s.folder, "study": study_slug(s), "program_dir": program_dir(s)}
            b = ph.render(base, vals, "raw", "results.dir")
        except (LauncherError, ValueError):
            return out
        if "program_dir" not in ph.names(base) or vals["program_dir"]:
            out["results"] = os.path.normpath(b if os.path.isabs(b) else os.path.join(s.folder, b or "."))
    return out


def _read_mark(base: str) -> Dict[str, Any]:
    try:
        with open(os.path.join(base, MARK), encoding="utf-8") as f:
            d = json.load(f)
        return d if base and isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _holds(base: str, own: str, pattern: str) -> bool:
    """Whether a folder of rounds holds anything of a round (own: the round's part of the path), or files of the pattern."""
    if not own:
        return bool(_pattern_files(base, pattern))
    at = os.path.join(glob.escape(base), *PLACED.sub("*", own).split("/"))
    return any(os.path.isfile(d) or (os.path.isdir(d) and next(os.scandir(d), None) is not None) for d in glob.glob(at))


PLACED = re.compile(r"\{\{[^{}]*\}\}")


def _whose(s: studies.Study, base: str, own: str, pattern: str) -> Tuple[str, str]:
    """Whose a folder of rounds is: (free | mine | other | unmarked, the other study's name). By its mark; the mark of a
    study file that is gone (renamed, moved) and a folder with no mark (of before) are known by the rounds recorded."""
    mark = _read_mark(base)
    if mark:
        for f in (os.path.join(base, str(mark.get("study") or "")), str(mark.get("path") or "")):
            if f and os.path.isfile(f):
                return ("mine", "") if _fkey(f) == _fkey(s.path) else ("other", str(mark.get("name") or os.path.basename(f)))
    if not _holds(base, own, pattern):
        return "free", ""
    if s.history and _recorded(s):
        return "mine", ""
    return ("other", str(mark.get("name") or "")) if mark else ("unmarked", "")


def _recorded(s: studies.Study) -> bool:
    """The rounds on the disk are this study's: a run of its history is in one of their lists (or no list was kept - a
    study of before them - and it did run rounds)."""
    mine = {p.run_id for r in s.history for p in r.proposals}
    seen = False
    for r in s.history:
        dirs = [round_dir(s, r)]
        try:
            dirs += [read_dir(s, t.id, r.round) for t in s.tables]
        except (LauncherError, ValueError):
            pass
        for f in [os.path.join(dirs[0], ENVELOPE_JSON), *(os.path.join(d, f"round_{r.round}_runs.json") for d in dict.fromkeys(dirs[1:]))]:
            try:
                with open(f, encoding="utf-8") as fh:
                    ids = {str(x.get("run_id")) for x in json.load(fh)["runs"]}
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                continue
            seen = True
            if ids & mine:
                return True
    return not seen and bool(mine)


def results_told(s: studies.Study) -> bool:
    """The program is told where to write (a placeholder names the folder) - else the app cannot move it. A wrapper is
    told by its runs' parameters files as any program: one whose template has the folder typed in it (the smart sweep
    demo) went on writing there, and a whole round came back as missing."""
    L = s.launcher
    if _needs_params_files(s) and (L.params_template_file or any(t.params_template_file for t in s.tables)):
        return True
    # (a template the command does not send tells the program nothing: the app writes one for every study)
    told = [L.params_template or "", *(t.params_template or "" for t in s.tables)] if _needs_params_files(s) else []
    text = " ".join([*(L.submit or []), *told])
    return bool({"results_dir", "results_file", "envelope"} & set(ph.names(text)))


def claimed(s: studies.Study) -> Tuple[studies.Study, List[Dict[str, Any]]]:
    """E1: the study with folders of its own - a folder of rounds that another study's rounds are in, or files nobody
    marked, is left to them and the next free name taken (`stat/study-2`); a study that has its folder keeps it. Returns the
    study (itself, when nothing changes; else a copy - nothing is saved) and what was changed: [{code: folder_taken, what:
    rounds | results, path, by, to}]. Read only."""
    from dataclasses import replace
    if not s.path:
        return s, []
    said: List[Dict[str, Any]] = []
    slug, pattern = study_slug(s), results_settings(s)["pattern"]

    def free(full: Callable[[str], str], own: str, base: str) -> str:
        head, sep, last = base.rpartition("/")
        root = head + sep if re.fullmatch(re.escape(slug) + r"(-\d+)?", last) else base + "/" if base else ""
        for i in range(1, 1000):
            b = f"{root}{slug}{f'-{i}' if i > 1 else ''}"
            if _whose(s, full(b), own, pattern)[0] in ("free", "mine"):
                return b
        return base

    base, own = _base_of(s.next.folder)
    at = _bases(s)
    whose, by = _whose(s, at["rounds"], own, pattern)
    if whose in ("other", "unmarked") and own:
        def in_study(b: str) -> str:
            return os.path.normpath(os.path.join(s.folder, b or "."))
        b = free(in_study, own, base)
        was, now = PLACED.sub("*", s.next.folder), PLACED.sub("*", f"{b}/{own}")
        tables = []
        for t in s.tables:
            paths = []
            for p in t.paths:
                if not p.replace("\\", "/").startswith(was + "/"):
                    paths.append(p)
                    continue
                name = p[len(was) + 1:]              # the rounds it did run stay read, each by its name
                paths += [f"{(r.folder or s.next.folder.replace('{{round}}', str(r.round)))}/{name}" for r in s.history] + [f"{now}/{name}"]
            tables.append(replace(t, paths=list(dict.fromkeys(paths))))
        s = replace(s, next=replace(s.next, folder=f"{b}/{own}"), tables=tables)
        said.append({"code": "folder_taken", "what": "rounds", "path": at["rounds"], "by": by, "to": in_study(b)})
    d = results_settings(s)["dir"]
    if not at["results"] or not results_told(s):
        return s, said
    base, own = _base_of(d)
    whole = _results_own(s)                          # (what the command adds is in the folder too)
    whose, by = _whose(s, at["results"], whole, pattern)
    new = d
    if whose in ("other", "unmarked"):
        vals = {"study_dir": s.folder, "study": slug, "program_dir": program_dir(s)}

        def full(b: str) -> str:
            x = ph.render(b, vals, "raw", "results.dir")
            return os.path.normpath(x if os.path.isabs(x) else os.path.join(s.folder, x))
        base = PLACED.sub(lambda m: slug if m.group(0)[2:-2].strip() == "study" else m.group(0), base)
        b = free(full, whole, base)
        new = f"{b}/{own}" if own else b
        said.append({"code": "folder_taken", "what": "results", "path": at["results"], "by": by, "to": full(b)})
    # the study's name in its folder is settled when a round is sent: renamed later, it keeps its folder
    new = PLACED.sub(lambda m: slug if m.group(0)[2:-2].strip() == "study" else m.group(0), new)
    if new != d:
        R = s.launcher.results
        s = replace(s, launcher=replace(s.launcher, results=replace(R, extra={**R.extra, "dir": new})))
    return s, said


def folders_follow(s: studies.Study, was: str) -> None:
    """The study `s` was kept under another name because a new one is written over its file `was` (studies.save_edits): its
    folders of rounds go on being its own - their mark names it now - so the new one takes folders of its own (`claimed`)
    and never writes over these results. A folder whose mark names a third study is left."""
    for base in _bases(s).values():
        mark = _read_mark(base) if base else {}
        at = os.path.join(base, str(mark.get("study") or "")) if mark else ""
        if not base or not os.path.isdir(base) or (mark and _fkey(at) != _fkey(was) and _fkey(str(mark.get("path") or "")) != _fkey(was)):
            continue
        if not mark and not _recorded(s):
            continue
        try:
            atomic_write(os.path.join(base, MARK), json.dumps({**mark, "study": _from(base, s.path), "path": os.path.abspath(s.path),
                                                               "name": s.name or os.path.basename(s.path)}, indent=1, ensure_ascii=False))
        except OSError:
            pass


def mark_folders(s: studies.Study, moved: Sequence[Dict[str, Any]] = ()) -> None:
    """The study's name in its folders of rounds (E1), written when a round is sent; never over another study's.
    moved: what `claimed` changed, kept in the mark (the round's report says it)."""
    if not s.path:
        return
    R = results_settings(s)
    for what, base in _bases(s).items():
        own = _base_of(s.next.folder)[1] if what == "rounds" else _results_own(s)
        if not base or _whose(s, base, own, R["pattern"])[0] not in ("free", "mine"):
            continue
        said = next((m for m in moved if m["what"] == what), None) or _read_mark(base).get("instead_of")
        try:
            os.makedirs(base, exist_ok=True)
            atomic_write(os.path.join(base, MARK), json.dumps({
                "study": _from(base, s.path), "path": os.path.abspath(s.path), "name": s.name or os.path.basename(s.path),
                **({"instead_of": said} if said else {})}, indent=1, ensure_ascii=False))
        except OSError:                              # a folder that takes no file fails at the runs, with its own words
            pass


def _from(base: str, f: str) -> str:
    try:
        return os.path.relpath(f, base).replace(os.sep, "/")
    except ValueError:                               # another drive
        return ""


def ready_to_send(s: studies.Study) -> studies.Study:
    """What every round passes before it is made: its runs do not write over each other (D4, refused), and its folders
    are this study's own (E1: the next free name taken, marked and saved in the study)."""
    refuse_one_place(s)
    now, moved = claimed(s)
    if now is not s and s.path and os.path.isfile(s.path):
        s.tables, s.next, s.launcher = now.tables, now.next, now.launcher
        studies.save(s)
        mark_folders(s, moved)
    return s


# ------------------------------------------------------------------ D4: every run a place of its own

OUT_OPTS = {"o", "out", "output", "outdir", "outputdir", "results", "resultsdir"}
NUMBER_OPTS = {"per", "run", "runid", "id", "idx", "index", "runindex", "perm", "permutation", "sweep"}
# what is the same for every run of every round
SAME = {"study_dir", "program_dir", "sim_exe", "study_cli", "table", "study"}
SAME_IN_ROUND = SAME | {"round", "round_dir", "results_dir", "param_count", "mc_count"}
OWN_NUMBER = {"run_index", "run_id", "results_file", "params_file", "params_files", "envelope"}


class OnePlace(LauncherError):
    """All the runs of a round (or every round) would write to one place. `code`, `info`: for the page and an agent."""
    code = "one_place"

    def __init__(self, info: Dict[str, Any]) -> None:
        super().__init__(info["message"])
        self.info = info


def one_place(s: studies.Study) -> Optional[Dict[str, Any]]:
    """D4: read from the command alone, before anything is proposed - a run's number typed as it is (`-per 7`: every run
    writes the one file), the results folder typed as it is (`-o stat/round_1`: every round writes there), or nothing in
    the command that differs between runs. {code: one_file | fixed_folder | same_command, words, put, message, fixes:
    [{at, arg, words, put, code}]} - `at` the place in the command's list, `arg` what to write there; None: all well."""
    L = s.launcher
    args = list(L.submit or [])
    if not args or L.run_as == "wrapper" or not (workers(s) or L.submit_mode == "run"):
        return None
    used = {n for a in args for n in ph.names(a)}
    fixes: List[Dict[str, Any]] = []

    def fixed(v: str) -> bool:
        return bool(v) and set(ph.names(v)) <= SAME

    def fix(code: str, at: int, arg: str, words: str, put: str) -> None:
        fixes.append({"code": code, "at": at, "arg": arg, "words": words, "put": put})
    in_own_folder = run_settings(s)["per_run"]           # (a relative place is then the run's own)
    for i, a in enumerate(args[1:], 1):
        m = re.fullmatch(r"([-/]{1,2})([A-Za-z][\w\-]*)(?:([=:])(.*))?", a, re.S)
        if not m:
            continue
        name = re.sub(r"[_\-]", "", m.group(2).lower())
        joined = m.group(3) is not None
        v, at = (m.group(4), i) if joined else (args[i + 1] if i + 1 < len(args) else "", i + 1)
        head = a[:len(a) - len(v)] if joined else ""
        words = a if joined else f"{a} {v}"

        def say(code: str, put: str) -> None:
            fix(code, at, head + put, words, f"{head}{put}" if joined else f"{a} {put}")
        if name in OUT_OPTS and fixed(v) and not v.startswith("-") and not re.fullmatch(r"[\d.]+", v):
            if in_own_folder and not os.path.isabs(v) and not ph.names(v):
                continue
            if not results_settings(s)["dir"] and used & {"run_id", "results_file", "params_file"}:
                continue                             # read by a glob, each file named by its run's own id: never the same twice
            is_file = bool(re.search(r"\.[A-Za-z]\w{1,4}$", v))
            say("one_file" if is_file else "fixed_folder", "{{results_file}}" if is_file else "{{results_dir}}")
        elif name in NUMBER_OPTS and re.fullmatch(r"\d+", v) and not used & OWN_NUMBER and not by_number(s):
            say("one_file", "{{run_index}}")
    if not fixes and used <= SAME_IN_ROUND and not by_number(s) \
            and not in_own_folder and _many(s):
        fix("same_command", len(args), "{{param_pairs}}", command_text(args[_program_words(args):]), "{{param_pairs}}")
    if not fixes:
        return None
    one = fixes[0]
    why = {"one_file": f"every run would write the same file: {one['words']} is typed as it is",
           "fixed_folder": f"every round would write to the same folder: {one['words']} is typed as it is",
           "same_command": "every run would get the same command: it says nothing that differs between them"}[one["code"]]
    put = " and ".join(f"{f['put']} in place of {f['words']}" if f["code"] != "same_command" else f"{f['put']} at its end" for f in fixes)
    return {"code": one["code"], "words": one["words"], "put": one["put"], "fixes": fixes,
            "message": f"The round was not sent, because {why}. Write {put} in the command."}


def _many(s: studies.Study) -> bool:
    """More than one run can be asked of the study (one run may well take no value)."""
    from svcore import run_pool
    if any(len(r.proposals) > 1 for r in s.history):
        return True
    try:
        n = run_pool.of_study(s).count()["runs"]
        return n is None or n > 1
    except (ValueError, KeyError, TypeError):
        return False


def refuse_one_place(s: studies.Study) -> None:
    info = one_place(s)
    if info:
        raise OnePlace(info)


def _round_path(s: studies.Study, k: Optional[int]) -> Tuple[int, str]:
    """A round's number and folder - also of a round not proposed yet (its folder by the study's `next.folder`)."""
    if k is None:
        k = s.history[-1].round if s.history else 1
    r = next((x for x in s.history if x.round == k), None)
    return k, (round_dir(s, r) if r else os.path.normpath(os.path.join(s.folder, s.next.folder.replace("{{round}}", str(k)))))


def results_dir(s: studies.Study, table: str, k: Optional[int] = None) -> str:
    """Where a table's runs write (EV2's {{results_dir}}): EV3's results folder of round k, else the folder part of
    the results glob, before any wildcard."""
    R = results_settings(s)
    if R["dir"]:
        k, rdir = _round_path(s, k)
        vals = {"round": k, "table": table, "round_dir": rdir, "study_dir": s.folder, "study": study_slug(s)}
        if "program_dir" in ph.names(R["dir"]):
            vals["program_dir"] = program_dir(s)
            if not vals["program_dir"]:
                raise LauncherError("The results go into the program folder, and there is no Program folder: "
                                    "give the program with its folder in Run > Program.")
        d = ph.render(R["dir"], vals, "raw", "results.dir")
        return os.path.normpath(d if os.path.isabs(d) else os.path.join(s.folder, d))
    pat = ph.render(s.launcher.results.glob, {"run_id": "*", "table": table}, "raw", "results.glob")
    pat = pat if os.path.isabs(pat) else os.path.join(s.folder, pat)
    head = pat.replace("\\", "/").split("/")
    keep = []
    for part in head:
        if any(c in part for c in "*?["):
            break
        keep.append(part)
    return os.path.normpath("/".join(keep) or s.folder)


_TOLD = re.compile(r"\{\{\s*results_dir\s*\}\}")
NOT_RESULTS = {"log", "logs", "logdir", "logfile", "logfolder"}       # an option whose folder is not the results'


@dataclass
class Added:
    """Rule R: what the command adds to {{results_dir}} - `-o {{results_dir}}\\round{{round}}`: the program writes there."""
    fixed: List[str]                                 # its folders that are one for a round: the results are read there
    run: List[str]                                   # then those of one run (`run_{{run_index}}`): read inside each
    typed: str                                       # the word as it is typed
    at: int                                          # its place in the command

    @property
    def has_round(self) -> bool:
        return any("round" in ph.names(x) for x in [*self.fixed, *self.run])


def submit_args(s: studies.Study) -> List[str]:
    """The study's command; a `\\` after {{results_dir}} is this system's separator (his line, typed on Windows)."""
    args = list(s.launcher.submit or [])
    if os.sep == "\\":
        return args
    return [a[:m.end()] + a[m.end():].replace("\\", "/") if (m := _TOLD.search(a)) and a[m.end():m.end() + 1] in ("\\", "/") else a for a in args]


def added(s: studies.Study) -> Optional[Added]:
    """What the command adds after {{results_dir}}, None when it adds nothing: {{results_dir}} as it is anywhere, a file's
    name after it (`{{results_dir}}/out_{{run_index}}.csv`), or the exact file told ({{results_file}})."""
    R = results_settings(s)
    if not R["dir"] or s.launcher.run_as == "wrapper":
        return None
    args = list(s.launcher.submit or [])
    used = {n for a in args for n in ph.names(a)}
    if "results_dir" not in used or "results_file" in used:
        return None
    uses: List[Tuple[bool, Optional[Added]]] = []    # (the option says it is the output, what it adds)
    for i, a in enumerate(args):
        m = _TOLD.search(a)
        if not m:
            continue
        flag = re.fullmatch(r"[-/]{0,2}([A-Za-z][\w\-]*)[=:]?", a[:m.start()] or (args[i - 1] if i else ""))
        name = re.sub(r"[_\-]", "", flag[1].lower()) if flag else ""
        if name in NOT_RESULTS:
            continue
        uses.append((name in OUT_OPTS, _added(a[m.end():], R["pattern"], a, i)))
    said = [x for out, x in uses if out] or ([] if used & {"params_file", "params_files", "envelope"} else [x for _o, x in uses])
    return said[0] if said and all(x is not None and (x.fixed, x.run) == (said[0].fixed, said[0].run) for x in said if said[0]) else None


def _added(rest: str, pattern: str, typed: str, at: int) -> Optional[Added]:
    if rest[:1] not in ("/", "\\"):
        return None
    parts = [x for x in rest.replace("\\", "/").split("/") if x not in ("", ".")]
    if not parts or ".." in parts:
        return None
    name, files = PLACED.sub("0", parts[-1]), os.path.basename(pattern.replace("\\", "/"))
    stem = os.path.splitext(files)[0]
    if re.search(r"\.[A-Za-z]\w{0,5}$", name) or (stem.strip("*.") and (fnmatch.fnmatch(name, files) or fnmatch.fnmatch(name, stem))):
        parts.pop()                                  # a file's name, or how it begins
    n = next((i for i, x in enumerate(parts) if set(ph.names(x)) - SAME - {"round"}), len(parts))
    return Added(parts[:n], parts[n:], typed, at) if parts else None


def read_dir(s: studies.Study, table: str, k: Optional[int] = None) -> str:
    """Where the round's results are read from: {{results_dir}} and the folders the command adds to it (rule R)."""
    d, x = results_dir(s, table, k), added(s)
    if x is None or not x.fixed:
        return d
    k, rdir = _round_path(s, k)
    vals = {"round": k, "table": table, "round_dir": rdir, "study_dir": s.folder, "study": study_slug(s), "program_dir": program_dir(s)}
    return os.path.normpath(os.path.join(d, *(ph.render(p, vals, "raw", "launcher.submit") for p in x.fixed)))


def _result_files(s: studies.Study, d: str) -> List[str]:
    """The files of a round's results folder (`read_dir`): those its pattern finds there, in the folder of each run when
    the command names one, and beside it when what the command adds was the beginning of the files' names."""
    pattern = results_settings(s)["pattern"]
    out, x = _pattern_files(d, pattern), added(s)
    if x is None:
        return out
    if x.run:
        out += _pattern_files(os.path.join(d, *(PLACED.sub("*", p) for p in x.run)), pattern)
    else:
        head, first = os.path.split(d)
        for f in _pattern_files(head, pattern):
            name = os.path.basename(f)
            # (`round1` is not the beginning of round 12's `round12_7.csv`)
            if os.path.dirname(f) == head and name.startswith(first) and not (first[-1:].isdigit() and name[len(first):][:1].isdigit()):
                out.append(f)
    return sorted(dict.fromkeys(out))


def _in_results(f: str, d: str) -> str:
    """A result file's name as its run is read from it: its path in the folder; beside it, what follows the folder's name."""
    rel = os.path.relpath(f, d)
    return os.path.basename(f)[len(os.path.basename(d)):] if rel.startswith("..") else rel


def _results_own(s: studies.Study) -> str:
    """The part of the results folder's path that is a round's (or a run's) own, the command's additions with it."""
    own, x = _base_of(results_settings(s)["dir"])[1], added(s)
    return "/".join([*([own] if own else []), *(x.fixed + x.run if x else [])])


def round_twice(s: studies.Study) -> Optional[Dict[str, Any]]:
    """The results folder has its round and the command adds one: it works as written; `arg`: the word without it."""
    x = added(s)
    if x is None or not x.has_round or not {"round", "round_dir"} & set(ph.names(results_settings(s)["dir"])):
        return None
    m = _TOLD.search(x.typed)
    assert m is not None
    rest = "".join(p for p in re.findall(r"[\\/][^\\/]*", x.typed[m.end():]) if "round" not in ph.names(p))
    return {"at": x.at, "arg": x.typed[:m.end()] + rest, "words": x.typed}


def results_file(s: studies.Study, table: str, run_id: str, k: Optional[int] = None) -> str:
    """The exact file a run must write (EV2's {{results_file}}): in EV3's folder, the pattern with its wildcard made
    the run's id (`statistics_*.csv` -> `statistics_<run_id>.csv`); else its results glob with the wildcard made `.csv`."""
    R = results_settings(s)
    if R["dir"]:
        return _file_in(results_dir(s, table, k), R["pattern"], run_id)
    pat = _result_glob(s, table, run_id)
    base = re.sub(r"[*?]+$", "", pat)
    base = re.sub(r"[*?]", "", base)
    return os.path.normpath(base if os.path.splitext(base)[1] else base + ".csv")


def _file_in(d: str, pattern: str, run_id: str) -> str:
    name = os.path.basename(pattern.replace("\\", "/"))
    name = name.replace("*", run_id, 1) if "*" in name else run_id + (os.path.splitext(name)[1] or ".csv")
    return os.path.join(d, re.sub(r"[*?]", "", name))


def run_settings(s: studies.Study) -> Dict[str, Any]:
    """EV2's options (kept as the study file's own keys; a study without them runs as before)."""
    st, ex = s.launcher.status.extra, s.launcher.extra
    of: Dict[str, Any] = ex["on_fail"] if isinstance(ex.get("on_fail"), dict) else {}
    wd: Dict[str, Any] = ex["workdir"] if isinstance(ex.get("workdir"), dict) else {}
    t = st.get("run_timeout_s")
    return {"timeout": float(t) if isinstance(t, (int, float)) and t > 0 else None,
            "retries": max(0, int(of.get("retries") or 0)), "then": "stop" if of.get("then") == "stop" else "continue",
            "per_run": bool(wd.get("per_run")), "keep": wd.get("keep", True) is not False,
            "in_program": bool(wd.get("in_program")) and not wd.get("per_run"),
            "folder": wd["folder"].strip() if isinstance(wd.get("folder"), str) and not wd.get("per_run") else "",
            "relative": s.launcher.results.extra.get("relative") is True}


def program_dir(s: studies.Study) -> str:
    """The program folder as a full path (`workdir.folder`, relative: to the study); "" when none is given."""
    f = run_settings(s)["folder"]
    return os.path.normpath(os.path.join(s.folder, ph.render(f, {"study_dir": s.folder}, "raw", "workdir.folder"))) if f else ""


def run_command(s: studies.Study, vals: Dict[str, Any], lists: Dict[str, List[str]], rdir: str) -> Tuple[List[str], str]:
    """One run's command on this PC and the folder it starts in: the program folder (SM-E9, `workdir.folder` - the
    program may then be given by its file name alone), the program's own (`in_program`), else the round's. With
    `results.relative` the results folder goes to the program relative to that folder (`-o stat/round_1`): the same
    place, so the results are read as always."""
    args = ph.render_args(submit_args(s), vals, lists)
    if not args:
        raise LauncherError("The command is empty: start it with your program, e.g. Program.exe -o {{results_dir}}.")
    cfg = run_settings(s)
    start = rdir
    if cfg["folder"]:
        start = program_dir(s)
        if not os.path.isdir(start):
            raise LauncherError(f"There is no program folder {start}: check it in Run > Program.")
    elif cfg["in_program"]:
        start = program_folder(args)
    if cfg["relative"]:
        run_in = os.path.join(rdir, "work", str(vals["run_id"])) if cfg["per_run"] else start
        try:
            rel = {k: os.path.relpath(vals[k], run_in) for k in ("results_dir", "results_file") if vals.get(k)}
        except ValueError:                           # Windows: another drive
            raise LauncherError(f"The results folder {vals['results_dir']} is on another drive than {run_in}, where the "
                                "program starts, so it has no relative path: send the full path, or choose a results "
                                "folder on that drive.") from None
        args = ph.render_args(submit_args(s), {**vals, **rel}, lists)
    if cfg["folder"] and not os.path.isabs(args[0]):
        # Windows looks for a program by the app's folder, not by the one the run starts in: its full path
        there = next((f for f in (os.path.join(start, args[0] + x) for x in ("", ".exe")) if os.path.isfile(f)), None)
        args[0] = os.path.normpath(there) if there else args[0]
    return args, start


def program_folder(args: Sequence[str]) -> str:
    """SM-E1: the folder of the program a run's command starts (`workdir.in_program`) - for a program that reads files
    beside itself by a relative name. The program: the command's first word, or the script given to python / to
    {{study_cli}} wrap."""
    n = _program_words(args)
    prog = args[n - 1] if n <= len(args) else ""
    if not os.path.isabs(prog) or not os.path.isfile(prog):
        raise LauncherError(f"The study says the program starts in its own folder, but there is no file {prog or '(none)'}. "
                            "Give the command the program's full path, e.g. \"C:/Tools/bin/Program.exe\" "
                            "(or {{study_dir}}/bin/Program.exe).")
    return os.path.dirname(os.path.abspath(prog))


POLL_EVERY_S = 30.0                  # the queue check's default interval: a scheduler is not asked every 0.2 s
POLL_MIN_S = 1.0
GONE_GRACE_S = 2.0                   # a result written just before its job left the queue may still be on its way


def _command(v: Any) -> List[str]:
    return [str(a) for a in v] if isinstance(v, list) else ph_split(v) if isinstance(v, str) and v.strip() else []


def farm_settings(s: studies.Study) -> Dict[str, Any]:
    """C2 / C4 / C5 (kept as the study file's own keys; a study without them runs as before): what the submit command's
    return means (`submit_returns`: done / queued), the queue check (`poll`: a command, or {command, match, every_s})
    and the command Stop now runs (`cancel`)."""
    ex = s.launcher.extra
    poll = ex.get("poll")
    pd_: Dict[str, Any] = poll if isinstance(poll, dict) else {"command": poll}
    every = pd_.get("every_s")
    match = pd_.get("match")
    return {"returns": "queued" if ex.get("submit_returns") == "queued" else "done",
            "poll": _command(pd_.get("command")),
            "poll_match": match.strip() if isinstance(match, str) and match.strip() else "{{run_id}}",
            "poll_every": max(POLL_MIN_S, float(every)) if isinstance(every, (int, float)) and not isinstance(every, bool) else POLL_EVERY_S,
            "cancel": _command(ex.get("cancel"))}


def round_timeout(s: studies.Study) -> Optional[float]:
    """The round's time limit (`status.timeout_s`), None when there is none."""
    t = s.launcher.status.timeout_s
    return float(t) if isinstance(t, (int, float)) and not isinstance(t, bool) and t > 0 else None


def write_params(s: studies.Study, r: studies.Round, extra: Optional[Dict[str, Any]] = None) -> Dict[str, List[Tuple[studies.Proposal, str]]]:
    """One parameters file per run of the round (pending and failed ones), and a list file per table.
    Returns table -> [(proposal, absolute path)]."""
    rdir = round_dir(s, r)
    studies.assign_run_indices(s)                    # a study written before A2: its runs numbered now (saved by submit)
    out: Dict[str, List[Tuple[studies.Proposal, str]]] = {}
    more = added(s)
    # (those that wait to be sent, when there are any: runs of it that failed are sent again only when that is what was asked - they are "pending" then)
    send = ("pending",) if any(p.state == "pending" for p in r.proposals) else ("failed", "submitted")
    for t in s.tables:
        mine = [p for p in r.proposals if p.table == t.id and p.state in send]
        if not mine:
            continue
        try:
            text, fmt = _template(s, t)
        except LauncherError:
            if _needs_params_files(s):
                raise
            text, fmt = "", ""                       # A1: the values go on the command line - no parameters file
        name_pat = _params_name(s, fmt)
        paths = []
        for p in mine:
            vals, _lists = run_placeholders(s, r, p, rdir, extra)
            rf = vals["results_file"]
            if rf:                                   # a program's plain open() of its result must not fail (review)
                try:
                    os.makedirs(os.path.dirname(rf), exist_ok=True)
                except OSError:                      # a file of that name there (a launcher's own naming): left to it
                    pass
            if more is not None and more.run:        # rule R: `{{results_dir}}/run_{{run_index}}` - many programs do not make it
                try:
                    os.makedirs(os.path.join(read_dir(s, t.id, r.round), *(ph.render(x, vals, "raw", "launcher.submit") for x in more.run)), exist_ok=True)
                except OSError:                      # a file of that name: the program's own way
                    pass
            if not fmt:
                paths.append((p, ""))
                continue
            rel = ph.render(name_pat, vals, "raw", "params_name")
            path = os.path.join(rdir, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(ph.render(text, vals, fmt, f"the parameters template of table {t.id}"))
            paths.append((p, path))
        with open(os.path.join(rdir, f"params_files_{t.id}.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write("".join(path + "\n" for _, path in paths if path))
        out[t.id] = paths
    write_envelope(s, r, out)
    return out


def _needs_params_files(s: studies.Study) -> bool:
    """Whether the runs need parameters files: a wrapper, or a command that names one ({{params_file}}, {{params_files}})
    - else (A1: the values on the command line) a study needs no params_template."""
    L = s.launcher
    return L.run_as == "wrapper" or L.submit_mode == "round" and not workers(s) or any(
        n in ("params_file", "params_files") for a in L.submit for n in ph.names(a))


def write_envelope(s: studies.Study, r: studies.Round, files: Dict[str, List[Tuple[studies.Proposal, str]]]) -> str:
    """The round as one file (EV2): what a wrapper needs to run it all - the envelope as typed, the scenarios, the
    links, the pick, and each run with its values, parameters file and results file."""
    rdir = round_dir(s, r)
    plan = s.start_plan() or studies.Start()
    sp = s.search.params
    env = {
        "study": s.name, "round": r.round, "table": s.tables[0].id if s.tables else "", "tables": [t.id for t in s.tables],
        "round_dir": rdir, "results_dir": results_dir(s, s.tables[0].id, r.round) if s.tables else "",
        "envelope": {n: (p.extra.get("text") or _envelope_text(p)) for n, p in sp.items()},
        "scenarios": plan.scenarios, "links": {n: p.extra["link"] for n, p in sp.items() if p.extra.get("link")},
        "pick": r.extra.get("pick"),
        # SC: how this round met the scenarios (every one for each set unless chosen or sampled): the runs below say it
        "scenario_mode": (r.extra.get("scenarios") or {}).get("mode", "all"),
        "runs": [{"run_id": p.run_id, "run_index": studies.run_index(p), "table": tid, **p.values, **_branch_of(s, p.values),
                  "params_file": path, "results_file": results_file(s, tid, p.run_id, r.round)}
                 for tid, items in files.items() for p, path in items],
    }
    tree = s.extra.get("options")
    if isinstance(tree, dict):                       # SX3: the design choices; a run's parameters off its branch are null
        env["options"] = tree
    path = os.path.join(rdir, ENVELOPE_JSON)
    atomic_write(path, json.dumps(env, indent=1, default=str))
    return path


def keep_round_file(s: studies.Study, r: studies.Round, commands: Dict[str, str]) -> None:
    """SM-E7 (owner, 2026-12-22: "the round's json in the round's folder too"): the round's envelope.json beside its
    results, as `round_<k>_runs.json`, with the command each run was started with. The app never reads it as a result
    nor empties it (_pattern_files). Not written where the user's own merge program could take it for a result."""
    R = results_settings(s)
    name = f"round_{r.round}_runs.json"
    if not R["dir"] or (merge_settings(s)["by"] != "app" and fnmatch.fnmatch(name, os.path.basename(R["pattern"]))):
        return
    rdir = round_dir(s, r)
    try:
        with open(os.path.join(rdir, ENVELOPE_JSON), encoding="utf-8") as f:
            env = json.load(f)
        for run in env["runs"]:
            if run["run_id"] in commands:
                run["command"] = commands[run["run_id"]]
        for d in {read_dir(s, t.id, r.round) for t in s.tables}:
            atomic_write(os.path.join(d, name), json.dumps(env, indent=1, default=str))
    except OSError as e:                             # a copy: the round runs without it
        _note(rdir, f"{name} could not be written beside the results: {e}")


def _branch_of(s: studies.Study, values: Dict[str, Any]) -> Dict[str, Any]:
    """SX3: a run's branch in words (controller=PID / filter_type=A), for a wrapper that runs the round itself."""
    from svcore import branches
    from svcore.sweep.options import path_label
    for path in branches.all_branches(s):
        if branches.matches(values, path):
            return {"branch": path_label(path)}
    return {}


def _envelope_text(p: studies.SearchParam) -> str:
    if p.values:
        return ", ".join(f"{v:g}" if isinstance(v, (int, float)) else str(v) for v in p.values)
    if p.min is not None and p.max is not None:
        return f"{p.min:g}:{p.step:g}:{p.max:g}" if p.step else f"{p.min:g}:{p.max:g}"
    return ""


# ------------------------------------------------------------------ running commands

def _run_command(args: Sequence[str], cwd: str, log: str) -> int:
    """One command, no shell, output appended to the log. The study command line itself runs in this
    process when it is the program asked for (a pool worker already has it loaded)."""
    cli = study_cli()
    with open(log, "a", encoding="utf-8") as lf:
        lf.write(f"$ {command_text(args)}\n")
        lf.flush()
        if list(args[:len(cli)]) == cli:
            from contextlib import redirect_stderr, redirect_stdout
            from signalviewer.study import main as study_main
            old = os.getcwd()
            try:
                os.chdir(cwd)
                with redirect_stdout(lf), redirect_stderr(lf):
                    try:
                        return int(study_main(list(args[len(cli):])) or 0)
                    except SystemExit as e:
                        return int(e.code or 0) if isinstance(e.code, int) else 1
                    except Exception as e:   # noqa: BLE001 - a run that crashes is a failed run, logged
                        lf.write(f"failed: {e}\n")
                        return 1
            finally:
                os.chdir(old)
        try:
            return subprocess.run(list(args), cwd=cwd, stdout=lf, stderr=subprocess.STDOUT, shell=False).returncode
        except OSError as e:
            lf.write(f"could not start: {e}\n")
            return 127


def _pool_job(args: List[str], cwd: str, log: str) -> int:
    return _run_command(args, cwd, log)


_RUNNING: Dict[str, threading.Thread] = {}       # round folder -> its local pool, while it runs
_PROCS: Dict[str, Dict[str, subprocess.Popen]] = {}   # round folder -> run -> its process (EV2: Stop now ends them)
_STOPS: Dict[str, threading.Event] = {}          # round folder -> set by Stop now: nothing more starts
_TIMES: Dict[str, Dict[str, List[Optional[float]]]] = {}   # round folder -> run -> [started, ended] (EV4: the live table)
_RECORD_LOCK = threading.Lock()                  # submit.json read and written again (a round's end, Stop now)
_POOLS: Dict[str, cf.ProcessPoolExecutor] = {}   # round folder -> the process pool of the study's own command line


def _is_cli(args: Sequence[str]) -> bool:
    cli = study_cli()
    return list(args[:len(cli)]) == cli


_TREES: set = set()          # C6: processes started with their own children (a wrapper's runs): ended with them


def _end(proc: subprocess.Popen) -> None:
    """Terminate, then kill what does not end within 3 s; a wrapper with the runs it started (C6: a wrapper's own
    workers would otherwise go on after Stop now)."""
    if proc.pid in _TREES and proc.poll() is None:
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, timeout=10, shell=False)
            else:
                import signal
                os.killpg(proc.pid, signal.SIGTERM)    # its own session (start_new_session): the wrapper and its runs
        except (OSError, subprocess.TimeoutExpired):
            pass
    try:
        proc.terminate()
        proc.wait(timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        try:
            proc.kill()
        except OSError:
            pass


def _cli_env() -> Dict[str, str]:
    """C6: the environment of `{{study_cli}}` run as a process of its own - from the sources, the backend folder on the
    path (`python -m signalviewer.study` runs in the round's folder); the Portable is an exe of its own."""
    env = dict(os.environ)
    if not getattr(sys, "frozen", False):
        import signalviewer
        root = os.path.dirname(os.path.dirname(os.path.abspath(signalviewer.__file__)))
        env["PYTHONPATH"] = os.pathsep.join(x for x in (root, env.get("PYTHONPATH", "")) if x)
    return env


def run_log(rdir: str, key: str) -> str:
    """EV4: a run's own log (its program's output), beside the round's submit.log."""
    return os.path.join(rdir, "logs", f"{key}.log")


def _tail(path: str, n: int = 6) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-n:]).rstrip()
    except OSError:
        return ""


def _run_process(args: Sequence[str], cwd: str, log: str, rdir: str, key: str, timeout: Optional[float],
                 env: Optional[Dict[str, str]] = None, tree: bool = False) -> int:
    """An external command as a process of its own (no shell), registered so that Stop now can end it; stopped after
    `timeout` seconds (TIMED_OUT). Its output goes to its own log (EV4: `logs/<run>.log`, shown per run); submit.log
    says how it ended, with the end of its log when it failed. tree (C6, a wrapper): the processes it starts end with it."""
    stop = _STOPS.get(rdir)
    plog = run_log(os.path.dirname(log), key)
    os.makedirs(os.path.dirname(plog), exist_ok=True)
    kept = rdir in night.WATCHES                     # a round's run: its start and end in the round's lines (U1)
    with open(log, "a", encoding="utf-8") as lf, open(plog, "a", encoding="utf-8") as pf:
        if stop is not None and stop.is_set():
            lf.write(f"run {key}: not started (stopped)\n")
            return STOPPED
        lf.write(f"$ {command_text(args)}\n")
        pf.write(f"$ {command_text(args)}\n")
        lf.flush()
        pf.flush()
        times = _TIMES.setdefault(rdir, {})
        times[key] = [time.time(), None]
        try:
            proc = subprocess.Popen(list(args), cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, shell=False, env=env,
                                    start_new_session=tree and os.name != "nt")
        except OSError as e:
            if kept:
                night.write(rdir, run=key, t0=times[key][0])
                night.write(rdir, run=key, t1=time.time(), code=127)
            lf.write(f"could not start: {e}\n")
            pf.write(f"could not start: {e}\n")
            times[key][1] = time.time()
            return 127
        _PROCS.setdefault(rdir, {})[key] = proc
        if tree:
            _TREES.add(proc.pid)
        if kept:
            night.write(rdir, run=key, t0=times[key][0], pid=proc.pid, born=study_lock._born(proc.pid))
        out = open(plog, "r+b")
        out.seek(0, os.SEEK_END)
        pumped = night.pump(proc.stdout, out)        # U7: the log's first and last part
        code: Optional[int] = None
        try:
            code = proc.wait(timeout=timeout)
            code = STOPPED if code != 0 and stop is not None and stop.is_set() else code
            return code
        except subprocess.TimeoutExpired:
            _end(proc)
            pumped.join(2)
            pf.seek(0, os.SEEK_END)
            lf.write(f"run {key}: ran longer than {timeout:g} s (its time limit) - stopped, counted as failed\n")
            pf.write(f"ran longer than {timeout:g} s (the run's time limit) - stopped\n")
            code = TIMED_OUT
            return code
        finally:
            times[key][1] = time.time()
            pumped.join(2)                           # (a process it left behind may hold its output open: not waited for)
            if not pumped.is_alive():
                out.close()
            if kept and code is not None:
                night.write(rdir, run=key, t1=times[key][1], code=code)
            _PROCS.get(rdir, {}).pop(key, None)
            _TREES.discard(proc.pid)
            if stop is not None and stop.is_set() and proc.returncode not in (0, None):
                lf.write(f"run {key}: stopped (Stop now)\n")
            elif code not in (0, None, TIMED_OUT, STOPPED):
                pf.flush()
                lf.write(f"run {key}: exit {code}; its log ({os.path.relpath(plog, os.path.dirname(log))}) ends with:\n"
                         f"{_tail(plog)}\n")


def _attempts(args: Sequence[str], rdir: str, log: str, key: str, cfg: Dict[str, Any], stop: threading.Event, start: str) -> int:
    """One run, retried `retries` times when it fails; started in `start` (the round's folder, or the program's own), or
    in its own work folder when asked (deleted after unless kept)."""
    cwd = os.path.join(rdir, "work", key) if cfg["per_run"] else start
    code = 0
    watch = night.WATCHES.get(rdir)
    if watch is not None:
        watch.gate()                                 # U6: the round is paused
    for attempt in range(cfg["retries"] + 1):
        if stop.is_set():
            return STOPPED
        if cfg["per_run"]:
            os.makedirs(cwd, exist_ok=True)
        # RB-1: the study's own command line (`{{study_cli}} wrap script.py`) as a process of its own when a run has a
        # time limit - with the script's own children, so the limit ends all of it
        cli = _is_cli(args)
        code = _run_process(args, cwd, log, rdir, key, cfg["timeout"], env=_cli_env() if cli else None, tree=cli)
        if code == 0 or stop.is_set():
            break
        if attempt < cfg["retries"]:
            with open(log, "a", encoding="utf-8") as lf:
                lf.write(f"run {key}: failed (exit {code}) - trying again ({attempt + 1} of {cfg['retries']})\n")
    if cfg["per_run"] and not cfg["keep"]:
        shutil.rmtree(cwd, ignore_errors=True)
    if watch is not None:
        code = watch.ended(key, code, _last_said(run_log(rdir, key)) if code not in (0, STOPPED) else "")
    if code not in (0, STOPPED) and cfg["then"] == "stop" and not stop.is_set():
        stop.set()
        with open(log, "a", encoding="utf-8") as lf:
            lf.write(f"run {key} failed: the round stops here (If a run fails: stop the round) - what has not started is not run\n")
    return code


def stop_now(s: studies.Study, k: Optional[int] = None) -> Dict[str, Any]:
    """EV2: end the round now - its running processes terminated (a wrapper with its runs, C6), the runs not started
    never start (the study's command line run in a process pool: its workers ended with their runs, the runs not
    started cancelled). C5: the study's `cancel` command takes the runs still waiting off the farm. The round's record says it
    was stopped: what has not come back is then missing, and the round ends (a farm's runs too)."""
    try:
        r = get_round(s, k)
        rdir = os.path.abspath(round_dir(s, r))
    except LauncherError:
        return {"stopped": 0, "cancelled": 0}
    _STOPS.setdefault(rdir, threading.Event()).set()
    procs = list(_PROCS.get(rdir, {}).values())
    for proc in procs:
        _end(proc)
    stopped = len(procs) + _end_pool(rdir)
    cancelled = _cancel(s, r, rdir)
    with _RECORD_LOCK:                          # not over the record a pool's end is writing now
        rec = _read_record(rdir)
        if rec:
            rec["stopped_at"] = time.time()
            _write_record(rdir, rec)
    return {"stopped": stopped, "cancelled": cancelled}


def _end_pool(rdir: str) -> int:
    """Stop now on the study's own command line run in a process pool (`{{study_cli}} wrap ...` per run): its worker
    processes are terminated (killed when one does not end within 3 s) - the runs in them end, and the pool, broken,
    starts no other (each counted as stopped). Its futures are left to the pool: a future cancelled behind its back
    is never reported done. Returns how many workers were ended."""
    ex = _POOLS.get(rdir)
    if ex is None:
        return 0
    workers = [w for w in list((getattr(ex, "_processes", None) or {}).values()) if w.is_alive()]
    for w in workers:
        w.terminate()
    for w in workers:
        w.join(3)
        if w.is_alive():
            w.kill()
    return len(workers)


def _cancel(s: studies.Study, r: studies.Round, rdir: str) -> int:
    """C5: the `cancel` command (no shell, in the round's folder, output to submit.log) for the runs still waiting - one
    command per run when it names {{run_id}}, else once per table (the same command line is run once). Returns how many
    commands were run."""
    cmd = farm_settings(s)["cancel"]
    if not cmd or not _read_record(rdir):
        return 0
    waiting = [p for p in r.proposals if p.state == "submitted"]
    seen: List[Tuple[str, ...]] = []
    for p in waiting:
        vals, lists = run_placeholders(s, r, p, rdir)
        try:
            args = tuple(ph.render_args(cmd, vals, lists, "launcher.cancel"))
        except ValueError as e:
            _note(rdir, f"Stop now: the cancel command was not run - {e}")
            return len(seen)
        if args not in seen:
            seen.append(args)
    for args in seen:
        _run_quick(list(args), rdir, "cancel")
    return len(seen)


def _note(rdir: str, text: str) -> None:
    with open(os.path.join(rdir, "submit.log"), "a", encoding="utf-8") as lf:
        lf.write(text.rstrip() + "\n")


def _run_quick(args: List[str], rdir: str, what: str, timeout: float = 60.0) -> Optional[subprocess.CompletedProcess]:
    """C4 / C5: a short command of the study's (the queue check, cancel) - no shell, in the round's folder, ended after
    `timeout` s; its output kept (returned); submit.log says how it ended when it failed (cancel: always)."""
    try:
        cp = subprocess.run(args, cwd=rdir, capture_output=True, text=True, shell=False, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        _note(rdir, f"$ {' '.join(args)}\nthe {what} command could not run: {e}")
        return None
    if cp.returncode != 0 or what == "cancel":
        _note(rdir, f"$ {' '.join(args)}\n{(cp.stdout + cp.stderr).strip()[-2000:]}\n{what}: exit {cp.returncode}")
    return cp


def running(s: studies.Study, k: Optional[int] = None) -> bool:
    """Whether this program runs runs of round k; None: of any round (an earlier one's failed runs sent again too)."""
    if k is None:
        return running_round(s) is not None
    try:
        rdir = round_dir(s, get_round(s, k))
    except LauncherError:
        return False
    th = _RUNNING.get(os.path.abspath(rdir))
    return bool(th and th.is_alive())


# SM-E4: the placeholders worth offering beside the ones a command uses (Next runs' table of what each is)
PARTS_OFFERED = ("param_pairs", "param_count", "results_dir", "results_file", "run_index", "run_id", "seed", "mc_index",
                 "mc_count", "round", "table", "round_dir", "study_dir")
TRY_FOLDER = "next/try_run"                 # the app's own: emptied before each try
TRY_TIMEOUT_S = 120.0


def running_round(s: studies.Study) -> Optional[studies.Round]:
    """The round whose runs run now; None: none does, or it cannot be told from here."""
    return next((r for r in reversed(s.history) if running(s, r.round)), None)


def try_run(s: studies.Study, r: studies.Round, p: studies.Proposal) -> Dict[str, Any]:
    """SM-E4: one run of the study, started now as a round would start it, to see what happens: its exit code, what it
    printed, the files it wrote and the rows read from them. In a folder of its own (TRY_FOLDER, its results folder
    inside), so no round, result or history changes. `s` is a copy. Waits for the run (its time limit, else 120 s)."""
    L = s.launcher
    if not s.path:
        raise LauncherError("Save the study first: the run needs its folder.")
    if not workers(s) and L.run_as != "wrapper":
        raise LauncherError("Trying one run works when the runs go on this PC; a farm's launcher gets the whole round.")
    num = by_number(s)
    if num and any(running(s, x.round) for x in s.history):
        raise LauncherError("A round is running, and its runs read their commands from the same file: try a run when it ends.")
    ran = program_identity(s)
    before = next((x for x in reversed(s.history) if isinstance(x.extra.get("program"), dict)), None)
    changed = {"code": "program_changed", "round": None, "was_round": before.round} \
        if ran and before and before.extra["program"].get("sha256") != ran["sha256"] else None
    r = studies.Round(round=r.round, date=r.date, folder=TRY_FOLDER, proposals=[p], extra={})
    # a program that is not told where to write writes where it always does: what it writes there is the try's, and what was there stays (rule T)
    whole, own = copy.deepcopy(s), []
    if not results_told(s) and results_settings(s)["dir"]:
        own = [read_dir(s, p.table, r.round)]
    s.history = [r]
    p.state = "pending"
    rdir = round_dir(s, r)
    shutil.rmtree(rdir, ignore_errors=True)
    pattern = results_settings(s)["pattern"]
    L.results.extra["dir"], L.results.extra["pattern"] = "{{round_dir}}/results", pattern
    out_dir = read_dir(s, p.table, r.round)
    os.makedirs(out_dir, exist_ok=True)
    sent = {os.path.normpath(f) for pairs in write_params(s, r).values() for _p, f in pairs if f}
    cmd = commands_of(s, r, [p])
    if cmd["problems"]:
        raise LauncherError(" ".join(cmd["problems"]))
    run = cmd["runs"][0]
    from svcore import recorded
    was_there = recorded._Earlier(whole, [recorded.Run(p.table, dict(p.values), {}, {}, {"run_id": p.run_id})], [], True, own)
    limit = run_settings(s)["timeout"] or TRY_TIMEOUT_S
    nums, was = run["numbers"], None
    if num and nums:                                 # the try's entry only while it runs: a round's own file is put back
        if os.path.isfile(nums["file"]):
            with open(nums["file"], "rb") as f:
                was = f.read()
        write_numbers({nums["file"]: {nums["key"]: nums["value"]}}, num["format"])
    old = {f: _stat(f) for f in _result_files(s, out_dir)}      # (a file of an earlier try that could not be deleted)
    t0 = time.time()
    code = _run_process(run["command"], run["cwd"], os.path.join(rdir, "submit.log"), os.path.abspath(rdir), "try", limit,
                        env=_cli_env() if _is_cli(run["command"]) else None, tree=True)
    took = time.time() - t0
    if nums and was is not None:
        atomic_write(nums["file"], was)            # the bytes as they were (text mode doubled Windows' line ends)
    was_there.close(out_dir)
    files = [f for f in _result_files(s, out_dir) if old.get(f) != _stat(f)]
    df = _plain_names(s, read_small_csvs(files)) if files else pd.DataFrame()
    t = next(x for x in s.tables if x.id == p.table)
    outputs = [c for c, role in t.roles.items() if role == "output"]
    ours = {"submit.log", ENVELOPE_JSON}
    wrote = [os.path.relpath(os.path.join(b, f), rdir).replace(os.sep, "/") for b, _d, fs in os.walk(rdir) for f in fs]
    wrote = sorted(f for f in wrote if f not in ours and not f.startswith(("logs/", "params_files_"))
                   and os.path.normpath(os.path.join(rdir, *f.split("/"))) not in sent | {os.path.normpath(a) for a in run["command"]})
    return {"command_text": run["command_text"], "cwd": run["cwd"], "folder": rdir, "results_dir": out_dir, "pattern": pattern,
            "program": ran, "warnings": [changed] if changed else [],       # another build than the last round's
            "exit_code": code, "timed_out": code == TIMED_OUT, "limit_s": limit, "seconds": round(took, 2),
            "output": "\n".join(_tail(run_log(rdir, "try"), 40).splitlines()[1:]), "files": wrote[:20], "matched": len(files),
            "elsewhere": None if files else written_elsewhere(whole, t0),
            "rows": len(df), "columns": [str(c) for c in df.columns],
            "sample": [[None if pd.isna(v) else str(v) for v in row] for row in df.head(3).itertuples(index=False)],
            "missing_outputs": [c for c in outputs if c not in df.columns] if len(df) else []}


LOOK_AT = 30_000                          # files looked at for results written elsewhere


def written_elsewhere(s: studies.Study, since: float) -> Optional[Dict[str, Any]]:
    """Result files (the study's pattern) written since a moment in another folder than the one that is read - a program that chooses its own place:
    {folder, dir (as the study says a folder), n, file}, the folder with most of them. Looked for in the study's folder, where the program starts and beside
    it; not in the rounds' own folders, nor in what was kept aside. Only looked at."""
    pattern = os.path.basename(results_settings(s)["pattern"].replace("\\", "/")) or "*.csv"
    home = program_dir(s)
    roots = [s.folder, *([home] if home else [])]
    up = os.path.dirname(home) if home else ""
    if up and up != os.path.expanduser("~") and up.count(os.sep) > 2 and not _inside(s.folder, up):
        roots.append(up)
    skip = {os.path.normpath(os.path.join(s.folder, _base_of(s.next.folder)[0] or "next"))}
    seen, found = 0, {}                              # type: int, Dict[str, List[str]]
    done: Set[str] = set()
    for root in roots:
        for b, dirs, fs in os.walk(root):
            dirs[:] = [d for d in dirs if not d.startswith((".", "old_")) and d not in ("node_modules", "__pycache__") and (x := os.path.normpath(os.path.join(b, d))) not in skip and x not in done]
            done.add(os.path.normpath(b))
            seen += len(fs)
            if seen > LOOK_AT:
                break
            for f in fs:
                if fnmatch.fnmatch(f, pattern) and not f.startswith("collected_"):
                    try:
                        if os.stat(os.path.join(b, f)).st_mtime >= since - 0.05:       # (a file's time is the kernel's tick, a little behind)
                            found.setdefault(os.path.normpath(b), []).append(f)
                    except OSError:
                        continue
    if not found:
        return None
    folder = max(found, key=lambda d: (len(found[d]), d))
    rel = "" if not _inside(folder, s.folder) else os.path.relpath(folder, s.folder).replace(os.sep, "/")
    return {"folder": rel or folder, "dir": f"{{{{study_dir}}}}/{rel}" if rel and rel != "." else "{{study_dir}}" if rel else folder, "n": len(found[folder]), "file": sorted(found[folder])[0]}


def _params_name(s: studies.Study, fmt: str) -> str:
    return s.launcher.params_name or ("{{table}}/{{run_id}}" + {"json": ".json", "xml": ".xml"}.get(fmt, ".txt"))


NUMBERS_FILE = "permutations/permutations.json"


def by_number(s: studies.Study) -> Optional[Dict[str, str]]:
    """SM-E11 (owner, 2026-12-22: "Program.exe -sweep 1, the json in the permutations folder maps 1 to its command"):
    `launcher.by_number` - each run on this PC is started as `<program> <flag> <run number>`, the rest of its command
    written in one JSON file the program reads. None: the values go on the command line."""
    v = s.launcher.extra.get("by_number")
    if not isinstance(v, dict) or not workers(s):
        return None
    return {"flag": str(v.get("flag") or "-sweep").strip(), "file": str(v.get("file") or NUMBERS_FILE).strip(),
            "format": "rows" if v.get("format") == "rows" else "map"}


def _program_words(args: Sequence[str]) -> int:
    """How many of a command's first words name the program: `x.exe` 1, `python x.py` 2, `{{study_cli}} wrap x.py`."""
    cli = study_cli()
    if list(args[:len(cli)]) == cli:
        return min(len(args), len(cli) + 2)
    if args and re.match(r"(python|py)[\d.]*(\.exe)?$", re.split(r"[\\/]", args[0])[-1], re.I):
        return next((i + 1 for i, a in enumerate(args) if i and not a.startswith("-")), len(args))
    return 1


def numbered(s: studies.Study, cfg: Dict[str, str], args: List[str], start: str, index: Any, k: int) -> Tuple[List[str], str, str]:
    """A run's command by its number: (what is started, the JSON file, the run's entry in it - the arguments)."""
    if run_settings(s)["per_run"]:
        raise LauncherError("A run by its number reads its command from one file in the folder the program starts in, so it "
                            "does not go with a work folder per run: turn one of them off in Run > Advanced.")
    f = ph.render(cfg["file"], {"study_dir": s.folder, "round": k}, "raw", "by_number.file")
    n = _program_words(args)
    return [*args[:n], cfg["flag"], str(index)], os.path.normpath(os.path.join(start, f)), command_text(args[n:])


def write_numbers(entries: Dict[str, Dict[str, str]], fmt: str, keep: bool = False) -> None:
    """The JSON files of numbered runs: path -> run number -> its arguments; as `{"1": "-o ..."}` or, `rows`,
    `[["1", "-o ..."], ...]`. keep (runs sent again): the round's other entries stay."""
    for path, new in entries.items():
        old: Dict[str, str] = {}
        if keep and os.path.isfile(path):
            try:
                with open(path, encoding="utf-8") as f:
                    old = {str(a): str(b) for a, b in dict(json.load(f)).items()}
            except (OSError, ValueError, TypeError):
                pass
        rows = {**old, **new}
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            atomic_write(path, json.dumps([list(x) for x in rows.items()] if fmt == "rows" else rows, indent=1, ensure_ascii=False))
        except OSError as e:
            raise LauncherError(f"The runs' file {path} cannot be written: {e.strerror or e}. Choose another place in Run "
                                "settings > How the values reach the program.") from None


def unsent_inputs(s: studies.Study) -> List[str]:
    """MS-1: the inputs the study varies that the command and its parameters file do not carry - read from the study
    alone (no run proposed), so Next runs can say it before a round is spent: the table would say Kf = 0, 1, 2 while
    the program never got it. [] when it cannot be told (no command, a command per round, {{envelope}})."""
    L = s.launcher
    used = {n for a in L.submit or [] for n in ph.names(a)}
    if not L.submit or not (workers(s) or L.submit_mode == "run") or "envelope" in used:
        return []
    out: List[str] = []
    skip = set(pairs_skipped(s))
    for t in s.tables:
        try:
            text = _template(s, t)[0] if _needs_params_files(s) else ""
        except (LauncherError, OSError):
            return []
        own = {c: o for o, c in t.rename.items()}
        carried = used | set(ph.names(text))
        for sh in s.shared:
            n = own.get(sh.name, sh.name)
            if n in carried or sh.name in carried or ("param_pairs" in used and n not in skip and sh.name not in skip):
                continue
            if sh.name not in out:
                out.append(sh.name)
        # a scenario with several values: not sent, its runs are one run said several times
        for c in _scenarios_of(s, t):
            n = own.get(c, c)
            if not (n in carried or c in carried or ("param_pairs" in used and n not in skip and c not in skip)) and c not in out:
                out.append(c)
    return out


def _scenarios_of(s: studies.Study, t: studies.TableSpec) -> List[str]:
    """The scenarios a round gives the table more than one value of (the Monte Carlo seed is not one)."""
    st = s.start
    if st is None:
        return []
    mc = montecarlo.settings(s)
    r = st.extra.get("ranges")
    wide = (r.get(t.id) or {}) if isinstance(r, dict) else {}
    return [c for c in [*(c for c, v in (st.scenarios.get(t.id) or {}).items() if len(v) > 1), *wide] if mc is None or c != mc.column]


def _program_there(args: Sequence[str], start: str) -> Dict[str, Any]:
    """RN-2: what a run's command starts - its program, or the script given to python - as a full path, and whether it
    is there (None: it cannot be told, e.g. a python module)."""
    n = _program_words(args)
    own = list(args[:len(study_cli())]) == study_cli()
    if not own and any(a in ("-m", "-c") for a in args[1:n]) or n > len(args):
        return {"path": command_text(args[:n]), "found": None}
    prog = args[n - 1]
    full = os.path.normpath(os.path.join(start, prog))
    if os.path.isfile(full) or (os.name == "nt" and os.path.isfile(full + ".exe")):
        return {"path": full, "found": True}
    on_path = shutil.which(prog) if n == 1 and not re.search(r"[\\/]", prog) else None
    return {"path": on_path or full, "found": bool(on_path)}


def program_file(s: studies.Study) -> Optional[Dict[str, Any]]:
    """The file a run starts, found before anything is sent - the program, the script given to python, or the interpreter
    when that is what is missing: {path, found (None: it cannot be told), folder_gone: the program folder is not there}.
    None: there is no command, or a run's own values are in the program's name."""
    known = {"study_dir": s.folder, "program_dir": program_dir(s), "sim_exe": _sim_exe(s, s.tables[0]) if s.tables else ""}
    words: List[str] = []
    for a in submit_args(s):
        ours = set(ph.names(a)) <= {*known, "study_cli"}
        words += ph.render_args([a], known, {"study_cli": study_cli()}) if ours else [a]
    n = _program_words(words)
    if not words or any(ph.names(a) for a in words[:n]):
        return None
    here = bool(workers(s)) or s.launcher.run_as == "wrapper"
    if not here and not os.path.isabs(words[0]):
        return None                                  # a farm's own command, found by its shell
    folder = program_dir(s)
    if here and folder and not os.path.isdir(folder):
        return {"path": os.path.normpath(os.path.join(folder, words[min(n, len(words)) - 1])), "found": False, "folder_gone": folder}
    if here and not folder and not s.path and not os.path.isabs(words[min(n, len(words)) - 1]):
        return None                                  # a study with no file yet: no folder to look from
    start = folder if here and folder else _round_path(s, None)[1]
    got = _program_there(words, start)
    if n > 1 and got["found"] is not False and not (os.path.isfile(words[0]) or shutil.which(words[0])):
        got = {"path": words[0], "found": False}
    return {**got, "folder_gone": ""}


class NoProgram(LauncherError):
    """The program is not on this PC (a study copied from another one, a build deleted). `code`, `info` {path}."""
    code = "program_not_found"

    def __init__(self, path: str) -> None:
        super().__init__(f"Nothing was sent: there is no {path} on this PC. Say in which folder the program is (Run > The program).")
        self.info = {"path": path}


_HASHED: Dict[Tuple[str, int, int], str] = {}


def program_identity(s: studies.Study) -> Optional[Dict[str, Any]]:
    """Which program a round ran: its file's {name, size, mtime, sha256}. None: it cannot be told or read. No folder is kept:
    the study is sent to others."""
    import hashlib
    try:
        p = program_file(s)
        if not p or not p["found"]:
            return None
        path = p["path"] if os.path.isfile(p["path"]) else p["path"] + ".exe"
        st = os.stat(path)
        key = (path, int(st.st_size), int(st.st_mtime_ns))
        if key not in _HASHED:
            h = hashlib.sha256()
            with open(path, "rb") as f:
                for block in iter(lambda: f.read(1 << 20), b""):
                    h.update(block)
            _HASHED[key] = h.hexdigest()
        return {"name": os.path.basename(path), "size": key[1], "mtime": float(st.st_mtime), "sha256": _HASHED[key]}
    except (OSError, ValueError):
        return None


def commands_of(s: studies.Study, r: studies.Round, runs: Sequence[studies.Proposal]) -> Dict[str, Any]:
    """SM-E3: what would be started for these runs - each one's full command, its values, and what looks wrong before
    anything runs (`problems`: the program is not there; `unsent`: inputs the command and its parameters file do not
    carry). Nothing is written. A command per round (a wrapper, a farm's list): the round's one command."""
    L = s.launcher
    if not L.submit:
        raise LauncherError("There is no command yet: write it above.")
    rdir = round_dir(s, r)
    nw = workers(s)
    per_run = bool(nw) or L.submit_mode == "run"
    used = {n for a in L.submit for n in ph.names(a)}
    out: List[Dict[str, Any]] = []
    problems: List[str] = []
    unsent: List[str] = []
    placed = True                                    # the folder the runs start in is known
    program: Optional[Dict[str, Any]] = None         # RN-2: the program as it would be started, and whether it is there
    for p in runs if per_run else runs[:1]:
        t = next(x for x in s.tables if x.id == p.table)
        vals, lists = run_placeholders(s, r, p, rdir)
        text = fmt = ""
        if _needs_params_files(s):
            text, fmt = _template(s, t)
        lf = os.path.join(rdir, f"params_files_{t.id}.txt")
        pf = os.path.join(rdir, ph.render(_params_name(s, fmt), vals, "raw", "params_name")) if text else ""
        start = rdir
        if per_run:
            full = {**vals, "params_files": lf, "params_file": pf}
            try:
                args, start = run_command(s, full, lists, rdir) if nw else (ph.render_args(submit_args(s), full, lists), rdir)
            except LauncherError as e:
                problems.append(str(e))
                placed = False
                args = ph.render_args(submit_args(s), full, lists)
                if args and run_settings(s)["folder"] and not os.path.isdir(program_dir(s)):
                    program = {"path": os.path.normpath(os.path.join(program_dir(s), args[min(len(args), _program_words(args)) - 1])), "found": False}
        else:
            args = ph.render_args(submit_args(s), {**_base_values(s, rdir, r.round, t.id), "sim_exe": _sim_exe(s, t), "params_files": lf},
                                  {"study_cli": study_cli()})
        if not args:                                     # e.g. {{param_pairs}} alone, and no input is sent in it
            problems.append("The command is empty: start it with your program, e.g. Program.exe -o {{results_dir}}.")
        if not problems and os.path.isabs(args[0]) and not os.path.isfile(args[0]):
            problems.append(f"There is no program {args[0]}: check the path in the command.")
        elif not problems and nw and run_settings(s)["folder"] and not os.path.isabs(args[0]) and not shutil.which(args[0]):
            problems.append(f"There is no program {args[0]} in the program folder {start}.")
        if program is None and nw and placed and args:
            program = _program_there(args, start) if s.path or program_dir(s) else {"path": "", "found": None}
        num = by_number(s) if not problems else None
        numbers = None
        if num:
            try:
                args, nfile, entry = numbered(s, num, args, start, vals["run_index"], r.round)
                numbers = {"file": nfile, "key": str(vals["run_index"]), "value": entry}
            except LauncherError as e:
                problems.append(str(e))
        if program and program["found"] is False and not problems:
            problems.append(f"There is no program {program['path']}: check it, or choose it with Browse.")
        carried = set(used) | set(ph.names(text))
        if "param_pairs" in used:
            carried |= {own for own, _c in pair_columns(s, p)}
        if "seed" in used:
            mc = montecarlo.settings(s)
            carried |= {mc.column} if mc is not None else set()
        carried |= {own for own, common in t.rename.items() if common in carried}
        if per_run and "envelope" not in used:
            unsent += [n for n, v in p.values.items() if v is not None and n not in carried and n not in unsent]
        # what each {{...}} is in this run: those of the command first (in its order), then what else it could use
        if nw and run_settings(s)["relative"] and start and not problems:      # as the command has it
            run_in = os.path.join(rdir, "work", p.run_id) if run_settings(s)["per_run"] else start
            vals = {**vals, **{k: os.path.relpath(vals[k], run_in) for k in ("results_dir", "results_file") if vals.get(k)}}
        known: Dict[str, Any] = {**vals, "params_file": pf, "params_files": lf, **{k: command_text(v) for k, v in lists.items()}}
        order = dict.fromkeys([n for a in L.submit for n in ph.names(a) if n in known]
                              + (list(p.values) + [n for n in PARTS_OFFERED if n in known] if per_run else []))
        parts = [{"name": n, "value": ph.arg_text(known[n]), "used": n in used, "column": n in p.values} for n in order]
        out.append({"run_id": p.run_id, "run_index": vals["run_index"], "command": args, "command_text": command_text(args),
                    "values": dict(p.values), "cwd": start, "results_dir": read_dir(s, p.table, r.round), "parts": parts,
                    "numbers": numbers})
    return {"round": r.round, "per_run": per_run, "runs": out, "problems": list(dict.fromkeys(problems)), "unsent": unsent, "program": program,
            "one_place": one_place(s),               # D4: why the round would be refused, and what to write instead
            "sources": source_checks(s, out[0]["cwd"]) if nw and placed and out else [],
            "warnings": placeholder_clashes(s, list(runs))}


def submit(s: studies.Study, k: Optional[int] = None, wait: bool = False, extra: Optional[Dict[str, Any]] = None,
           dry_run: bool = False, on_done: Optional[Callable[[], None]] = None, clean: Optional[bool] = None,
           rerun: bool = False) -> Dict[str, Any]:
    """`_submit`, known as being sent until its pool is up (night.settle: a round nobody runs is ended for its runner).
    A round that was only written and that the user's own program ran (L1): its results are read first, where they are, and only the runs
    that have none are sent - whichever button sends it. `there`: how many had theirs."""
    try:
        r = _to_send(s, k)
        there = 0
        if only_written(s, r) and _theirs(s, r):
            if dry_run:                              # (looked at only: nothing is read into the study yet)
                s = copy.deepcopy(s)
                r = get_round(s, r.round)
            status(s, r.round, collect=not dry_run, save=not dry_run)
            there = sum(p.state == "done" for p in r.proposals)
            if there == len(r.proposals):
                return {"study": s.name, "round": r.round, "mode": s.launcher.submit_mode, "command": [], "command_text": "", "cwd": "", "results_dir": "", "params_files": [], "submitted": 0,
                        "log": "", "exit_code": None, "needs_confirm": False, "warnings": [], "there": there}
        out = _submit(s, r.round, wait, extra, dry_run, on_done, clean, rerun)
        return {**out, "there": there} if there else out
    finally:
        me = threading.get_ident()
        for key in [d for d, t in list(night.SENDING.items()) if t == me]:
            night.SENDING.pop(key, None)


def _submit(s: studies.Study, k: Optional[int], wait: bool, extra: Optional[Dict[str, Any]], dry_run: bool,
            on_done: Optional[Callable[[], None]], clean: Optional[bool], rerun: bool) -> Dict[str, Any]:
    """Write the round's parameter files and run the launcher command (or the local pool). The /api shape
    (tests/fixtures/sweeps/launcher_submit.json). dry_run: the files and the exact command, nothing run.
    clean (EV3): empty the results folder first - None: as the study says (`results.clean` always; ask and never:
    not emptied - the page asks and sends the answer). rerun (EV4): the round's failed runs sent again - the
    others' exit codes and times kept."""
    refuse_one_place(s)
    if not dry_run and (gone := program_file(s)) and gone["found"] is False:
        raise NoProgram(gone["path"])                # before a folder is made: not a tree of another PC's folders here
    r = _to_send(s, k)
    now, moved = claimed(s)                          # (the round's own folder is settled: its results may still move)
    if any(m["what"] == "results" for m in moved) or now.launcher is not s.launcher:
        s.launcher = now.launcher
        moved = [m for m in moved if m["what"] == "results"]
    else:
        moved = []
    rdir = round_dir(s, r)
    os.makedirs(rdir, exist_ok=True)
    L = s.launcher
    if results_settings(s)["dir"]:                   # SM-E2: there before the first run - many programs do not make it
        for t in s.tables:
            d = read_dir(s, t.id, r.round)
            try:
                os.makedirs(d, exist_ok=True)
            except OSError as e:
                raise LauncherError(f"The results folder {d} cannot be made: {e.strerror or e}. Choose another folder in "
                                    "Run > Results.") from None
    if not L.submit:
        raise LauncherError("The launcher block has no submit command: set it to your launcher's command line, "
                            "e.g. [\"C:/Tools/launcher.exe\", \"--exe\", \"{{sim_exe}}\", \"--list\", \"{{params_files}}\"].")
    # (a round of which something came back is gone on with: what it has stays)
    rerun = rerun or any(p.state in ("done", "partly done") for p in r.proposals)
    emptied = 0
    if not dry_run and not rerun and (clean if clean is not None else results_settings(s)["clean"] == "always"):
        emptied = empty_results(s, r.round)
    files = write_params(s, r, extra)
    nw = workers(s)                                  # A4: a study run per run on this PC gets a pool by default
    mode = "run" if nw else L.submit_mode
    jobs: List[Tuple[List[str], studies.Proposal | None, str]] = []
    starts: List[str] = []                           # the folder each starts in
    said: Dict[str, str] = {}                        # run -> its whole command (round_<k>_runs.json)
    num = by_number(s)
    numbers: Dict[str, Dict[str, str]] = {}          # SM-E11: the JSON file -> run number -> its arguments
    try:
        for t in s.tables:
            if t.id not in files:
                continue
            lf = os.path.join(rdir, f"params_files_{t.id}.txt")
            if mode == "round":
                base = {**_base_values(s, rdir, r.round, t.id, extra), "sim_exe": _sim_exe(s, t), "params_files": lf}
                jobs.append((ph.render_args(submit_args(s), base, {"study_cli": study_cli()}), None, t.id))
                starts.append(rdir)
            else:
                for p, path in files[t.id]:
                    vals, lists = run_placeholders(s, r, p, rdir, extra)
                    full = {**vals, "params_files": lf, "params_file": path}
                    args, start = run_command(s, full, lists, rdir) if nw else (ph.render_args(submit_args(s), full, lists), rdir)
                    said[p.run_id] = command_text(args)
                    if num:
                        args, nfile, entry = numbered(s, num, args, start, vals["run_index"], r.round)
                        numbers.setdefault(nfile, {})[str(vals["run_index"])] = entry
                    jobs.append((args, p, t.id))
                    starts.append(start)
    except ph.PlaceholderError as e:
        per_run = {c for p in r.proposals for c in p.values} | {"run_id", "run_index", "params_file", "param_pairs", "param_count"}
        mcs = montecarlo.settings(s)
        if mcs is not None and mcs.per_run:
            per_run |= {"seed", "mc_index"}          # MC per_run: a run's own sample
        used = {n for a in L.submit for n in ph.names(a)}
        hint = (" A run's own placeholders ({{column}}, {{run_id}}, {{run_index}}, {{param_pairs}}) exist only when the "
                "command is run once per run: set submit_mode to \"run\"." if mode == "round" and used & per_run else "")
        raise LauncherError(f"{e}{hint}") from None
    log = os.path.join(rdir, "submit.log")
    shown = jobs[0][0] if jobs else []
    warnings = placeholder_clashes(s, [p for v in files.values() for p, _ in v])
    out = {"study": s.name, "round": r.round, "mode": mode, "command": shown, "command_text": command_text(shown),
           "cwd": (starts[0] if starts and starts[0] != rdir else os.path.relpath(rdir, s.folder)).replace(os.sep, "/"),
           "results_dir": read_dir(s, jobs[0][2], r.round).replace(os.sep, "/") if jobs else "",
           "params_files": [os.path.relpath(pth, rdir).replace(os.sep, "/") for v in files.values() for _, pth in v if pth],
           "submitted": sum(len(v) for v in files.values()), "log": os.path.relpath(log, s.folder).replace(os.sep, "/"),
           "exit_code": None, "needs_confirm": False, "workers": nw, "workers_default": default_workers(s) is not None,
           "warnings": warnings}
    if numbers:
        out["numbers_file"] = next(iter(numbers)).replace(os.sep, "/")
    if emptied:
        out["emptied"] = emptied
    if moved:
        out["folders_moved"] = moved                 # E1: [{code: folder_taken, path, by, to}]
    if dry_run or not jobs:
        return out
    _keep_old(s, r, {p.run_id for v in files.values() for p, _ in v}, rerun)
    for w in warnings:
        _note(rdir, w)
    if not rerun:                                    # runs sent again: the file keeps the whole round
        keep_round_file(s, r, said)
    if num:
        write_numbers(numbers, num["format"], keep=rerun)
    wrapper = L.run_as == "wrapper" and not nw
    # `ends` (B1): this round's merge runs when the round has ended (end_round) - a record without it is older
    record: Dict[str, Any] = {"started": time.time(), "mode": mode, "commands": [j[0] for j in jobs], "exit_codes": {}, "finished": None,
                              "ends": 1}
    record["columns"] = {t.id: {k2: v for k2, v in table_plan(s, t).items() if k2 in ("rename", "outputs")} for t in s.tables}      # K4
    record["before"] = _there_before(s, r, rdir, {p.run_id for v in files.values() for p, _ in v} if rerun else None)
    mark_folders(s, moved)
    if wrapper:
        record["run_as"] = "wrapper"              # C1: the round's command ran the runs - its end is theirs
    before = _read_record(rdir) if rerun else {}
    again = {(p.run_id if p else tid) for _a, p, tid in jobs}
    if nw or wrapper:                             # U1: whose runs they are, and each one's start and end as it goes
        night.SENDING[os.path.abspath(rdir)] = threading.get_ident()
        record["here"] = night.here()
        night.end_leftovers(rdir, again)
        night.write(rdir, sent=record["started"])
        record["exit_codes"] = {k2: c for k2, c in (before.get("exit_codes") or {}).items() if k2 not in again}
        record["times"] = {k2: t for k2, t in (before.get("times") or {}).items() if k2 not in again}
    _TIMES[os.path.abspath(rdir)] = {k2: v for k2, v in (before.get("times") or {}).items() if k2 not in again}
    _STOPS[os.path.abspath(rdir)] = threading.Event()
    if nw or wrapper:
        night.WATCHES[os.path.abspath(rdir)] = night.Watch(
            os.path.abspath(rdir), _STOPS[os.path.abspath(rdir)], {q.run_id: q.values for q in r.proposals},
            [q.values for x in s.history if x is not r for q in x.proposals if q.state == "done"])
    in_jobs = {id(j[1]) for j in jobs}
    for prop in r.proposals:
        if id(prop) in in_jobs or (mode == "round" and prop.table in files):
            prop.state = "submitted"
    _write_record(rdir, record)
    ran, had = program_identity(s), r.extra.get("program")
    if ran is not None:                              # the runs sent again may be another build's than the ones kept
        other = rerun and isinstance(had, dict) and had.get("sha256") != ran["sha256"]
        r.extra["program"] = {**ran, **({"mixed": True} if other or rerun and isinstance(had, dict) and had.get("mixed") else {})}
    if s.path:
        studies.save(s)

    def finish(codes: Dict[str, int]) -> None:
        codes = {**{k2: c for k2, c in (before.get("exit_codes") or {}).items() if k2 not in again}, **codes}
        record["exit_codes"] = codes
        record["timed_out"] = sorted(k2 for k2, c in codes.items() if c == TIMED_OUT)
        record["stopped"] = sorted(k2 for k2, c in codes.items() if c == STOPPED)
        record["times"] = {k2: v for k2, v in _TIMES.get(os.path.abspath(rdir), {}).items()}
        record["finished"] = time.time()
        watch = night.WATCHES.get(os.path.abspath(rdir))
        if watch is not None and watch.halted:
            record["halted"] = watch.halted           # the round stopped itself: a full disk
        with _RECORD_LOCK:
            now_rec = _read_record(rdir)
            for kept in ("stopped_at", "ended", "merge_error", "collected_at"):
                if now_rec.get(kept):          # Stop now / the round's end while it ran: kept (its record is written again)
                    record[kept] = now_rec[kept]
            _write_record(rdir, record)
        if farm_settings(s)["returns"] != "queued" and (mode == "run" or wrapper):
            # B1: the commands' return ended the runs - the round has ended: its merge (EV4: the user's program) runs
            # now, once; a farm that only queued them, or a launcher's one command per table that hands them on, ends
            # on its results (status)
            _arrive(s, r.round, rdir)
            end_round(s, r.round, "stopped" if record.get("stopped_at") or _STOPS[os.path.abspath(rdir)].is_set() else "runs_ended")
        if on_done:
            on_done()

    if wrapper:
        # a sweep wrapper on this PC runs the round's runs itself (its own workers): one command per table, in the
        # background like the local pool, so the app keeps showing the results as they come. C6: always a process of
        # its own (`{{study_cli}} wrap` too), registered - Stop now ends it with its runs, the round's time limit applies
        def wrapped() -> None:
            key = os.path.abspath(rdir)
            limit = round_timeout(s)
            codes: Dict[str, int] = {}
            for a, _p, tid in jobs:
                if _STOPS[key].is_set():
                    codes[tid] = STOPPED
                    continue
                left = None if limit is None else max(0.1, limit - (time.time() - record["started"]))
                codes[tid] = _run_process(a, rdir, log, key, tid, left, env=_cli_env() if _is_cli(a) else None, tree=True)
            finish(codes)

        th = threading.Thread(target=wrapped, daemon=True, name=f"study-wrapper-{r.round}")
        _RUNNING[os.path.abspath(rdir)] = th
        th.start()
        if wait:
            th.join()
        out["exit_code"] = 0
        return out
    if nw:
        cfg = run_settings(s)
        key = os.path.abspath(rdir)

        def pool() -> None:
            codes: Dict[str, int] = {}
            stop = _STOPS[key]
            if all(_is_cli(a) for a, _p, _t in jobs) and cfg["timeout"] is None:
                # the study's own command line (the demo's simulator): in a process pool, as before. RB-1: not when
                # a run has a time limit (run_timeout_s) - a pool's worker cannot be ended alone, so the limit had no
                # effect on `{{study_cli}} wrap` runs and a hung run held the round for ever; those go the way below
                ctx = multiprocessing.get_context("spawn")       # the same on every OS; safe from a server thread
                with cf.ProcessPoolExecutor(max_workers=nw, mp_context=ctx) as ex:
                    _POOLS[key] = ex                              # Stop now ends its workers (the runs in them)
                    futs = {ex.submit(_pool_job, a, wd, log): (p.run_id if p else tid) for (a, p, tid), wd in zip(jobs, starts)}
                    try:
                        for f in cf.as_completed(futs):
                            if stop.is_set():
                                for g in futs:
                                    g.cancel()
                            try:
                                codes[futs[f]] = f.result()
                            except cf.CancelledError:
                                codes[futs[f]] = STOPPED
                            except Exception:                     # noqa: BLE001 - a worker that died: that run failed
                                codes[futs[f]] = STOPPED if stop.is_set() else 1    # (or Stop now ended it)
                            night.write(rdir, run=futs[f], t1=time.time(), code=codes[futs[f]])
                    finally:
                        _POOLS.pop(key, None)
            else:
                # EV2: an external program - a process of its own per run, from threads (Stop now, a time limit)
                with cf.ThreadPoolExecutor(max_workers=nw) as ex:
                    tfuts = {ex.submit(_attempts, a, key, log, p.run_id if p else tid, cfg, stop, wd): (p.run_id if p else tid)
                             for (a, p, tid), wd in zip(jobs, starts)}
                    for tf in cf.as_completed(tfuts):
                        try:
                            codes[tfuts[tf]] = tf.result()
                        except Exception as e:                    # noqa: BLE001 - logged as a failed run
                            codes[tfuts[tf]] = 1
                            if night.is_full(e):                  # its log had no room: not the run's fault
                                night.WATCHES[key].halted = "disk_full"
                                stop.set()
                                codes[tfuts[tf]] = STOPPED
            finish(codes)

        th = threading.Thread(target=pool, daemon=True, name=f"study-pool-{r.round}")
        _RUNNING[os.path.abspath(rdir)] = th
        th.start()
        if wait:
            th.join()
        out["exit_code"] = 0
        return out
    codes = {}
    for a, job_p, tid in jobs:
        codes[job_p.run_id if job_p else tid] = _run_command(a, rdir, log)
    finish(codes)
    out["exit_code"] = max(codes.values()) if codes else 0
    return out


ARRIVE_S = 5.0                       # after a round's last run has ended: how long a result of a run that ended well may still be on its way
LATE: Dict[str, Dict[int, float]] = {}          # study -> its rounds that ended with such runs, since when: looked at again (loop.settle)
LOOK_S = 60.0                        # for so long the page asks again by itself, and says "still looking" - nobody is told that a run did not come back


def looking(s: studies.Study) -> Dict[int, float]:
    """The rounds whose last results are still looked for: {round: seconds since it ended}."""
    now = time.time()
    return {k: now - since for k, since in (LATE.get(os.path.abspath(s.path)) or {}).items() if now - since < LOOK_S} if s.path else {}


def _arrive(s: studies.Study, k: int, rdir: str) -> None:
    """A program may be over before its result is there - a child of it writes it, a network folder shows it late. The round is not judged at the instant its
    processes exit: while a run that ended well has no result, it is waited for - not long, and not when the program writes somewhere else."""
    end = time.time() + max(ARRIVE_S, complete_settings(s)["settle"])
    stop = _STOPS.get(os.path.abspath(rdir))
    while time.time() < end and not (stop and stop.is_set()):
        try:
            now = studies.load(s.path) if s.path else copy.deepcopy(s)
            st = status(now, k, collect=False, save=False)
        except (LauncherError, OSError, ValueError):
            return
        codes = _read_record(rdir).get("exit_codes") or {}
        if not any(x["state"] == "submitted" and codes.get(x["run_id"]) == 0 for x in st["runs"]):
            return
        if not st["counts"]["done"] and time.time() > end - ARRIVE_S + 1 and written_elsewhere(s, float(_read_record(rdir).get("started") or 0)):
            return
        time.sleep(.2)


def _write_record(rdir: str, rec: Dict[str, Any]) -> None:
    atomic_write(os.path.join(rdir, SUBMIT_JSON), json.dumps(rec))


def _read_record(rdir: str) -> Dict[str, Any]:
    try:
        with open(os.path.join(rdir, SUBMIT_JSON), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


# ------------------------------------------------------------------ results

READ_THREADS = 16                    # B3: result files read at once (a thread waiting on the disk or the network frees the GIL)
READ_CHUNK = 32                      # files per task


def read_bytes(files: Sequence[str]) -> List[Optional[bytes]]:
    """B3 (the owner's design): every file's bytes, read in parallel - a slot per file, allocated first; each thread
    fills only its own slot, none writes the shared output. None: the file could not be read."""
    slots: List[Optional[bytes]] = [None] * len(files)

    def some(lo: int, hi: int) -> None:
        for i in range(lo, hi):
            try:
                with open(files[i], "rb") as fh:
                    slots[i] = fh.read()
            except OSError:
                pass
    step = READ_CHUNK
    if len(files) <= step:
        some(0, len(files))
    else:                               # a task per chunk of files: a future per file costs more than a local read
        with cf.ThreadPoolExecutor(max_workers=READ_THREADS) as ex:
            for f in [ex.submit(some, lo, min(lo + step, len(files))) for lo in range(0, len(files), step)]:
                f.result()
    return slots


def _one_line(e: BaseException) -> str:
    """An error's text on one line, without pandas' "C error:" prefix and a final full stop."""
    t = " ".join(str(e).split())
    return t.replace("Error tokenizing data. C error: ", "").rstrip(".")


def read_small_csvs(files: Sequence[str], source: bool = False, bad: Optional[Dict[str, str]] = None, cut: bool = False) -> pd.DataFrame:
    """Many small CSV files (one row each, or several) as one table, fast: the bytes read in parallel (read_bytes), the
    texts joined under their header and parsed once. Files with another header are parsed as their own group.
    source: a `__file` column says which file each row came from (EV3: a row is matched to its run by its file).
    B4: empty lines, lines of spaces and rows of empty cells skipped, a cell of spaces empty, a header with no rows =
    no rows; df.attrs["skipped"] = {rows, where: [{file, lines}]} says what was skipped.
    RB-1: `bad` (file -> why) takes the files that are not a readable table - binary data, a line that cannot be parsed,
    every row cut off (fewer values than the header) - and the other files are read; without it such a file raises a
    LauncherError that names it. cut (the runs' own files, not a table merged by the user's program): a row with fewer
    values than the header is cut off - skipped and counted like an empty line; a file of nothing else is a bad file."""
    import numpy as np
    from svcore.sweep.io import SKIPPED_LINES_SHOWN, SweepError, read_csv_rows, tidy
    raw = read_bytes(files)
    unreadable = (SweepError, pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeError)

    def refuse(i: int, why: str) -> None:
        if bad is None:
            raise LauncherError(f"The result file {files[i]} {why}") from None
        bad[files[i]] = why

    def parse(i: int) -> pd.DataFrame:
        # MS-1: a row that ends with a comma keeps its values under their names (read_csv_rows); values past the last
        # name are refused, with the file
        try:
            return read_csv_rows(io.StringIO(heads[i] + "\n" + bodies[i]), skip_blank_lines=False)
        except unreadable as e:
            if bad is None:
                raise LauncherError(f"The result file {files[i]}: {_one_line(e)}") from None
            bad[files[i]] = f"is not a readable table: {_one_line(e)}. Check what the run wrote there, then run it again."
            return pd.DataFrame()
    heads: Dict[int, str] = {}
    groups: Dict[str, List[int]] = {}
    bodies: List[str] = [""] * len(files)
    lead = np.zeros(len(files), dtype=np.int64)      # lines before the header (empty lines at the top)
    for i, b in enumerate(raw):                      # a step per file, not per row
        if b is None:
            continue
        if b"\x00" in b:
            refuse(i, "is not a text table (it holds binary data). Check what the run wrote there, then run it again.")
            continue
        text = b.decode("utf-8-sig", errors="replace")
        rest = text.lstrip()
        lead[i] = text[:len(text) - len(rest)].count("\n")
        head, _, body = rest.partition("\n")
        body = body.rstrip()                         # a file's trailing newlines (and spaces) are not rows
        if not body:
            continue                                 # a header only: no rows
        nsep = head.count(",")
        if cut and nsep and '"' not in rest and body.count(",") != nsep * (body.count("\n") + 1):
            # RB-1: a row with fewer values than the header is cut off (the program stopped while writing): it is not
            # a result. Its line is emptied (skipped and counted below); a file with nothing else is a bad file
            lines = body.split("\n")
            short = [(n, ln.count(",") + 1) for n, ln in enumerate(lines) if ln.strip() and ln.count(",") < nsep]
            if short:
                for n, _k in short:
                    lines[n] = ""
                if not any(ln.strip() for ln in lines):
                    refuse_cut = (f"is cut off: line {short[0][0] + 2 + int(lead[i])} has {short[0][1]} of {nsep + 1} values - the program "
                                  "stopped while writing? Run it again.")
                    if bad is not None:
                        bad[files[i]] = refuse_cut
                        continue
                body = "\n".join(lines)
        bodies[i] = body + "\n"
        heads[i] = head.strip()
        groups.setdefault(head.strip(), []).append(i)
    parts = []
    where: Dict[int, List[int]] = {}
    for h, idx in groups.items():
        ix = np.array(idx, dtype=np.int64)
        counts = np.array([bodies[i].count("\n") for i in idx], dtype=np.int64)
        # every line a row (empty ones too): a row's file and line follow from the counts, no step per row
        try:
            df = read_csv_rows(io.StringIO(h + "\n" + "".join(bodies[i] for i in idx)), skip_blank_lines=False)
        except unreadable:
            df = pd.DataFrame()                      # file by file below: the message names the file
        if len(df) == int(counts.sum()):
            first = np.repeat(np.cumsum(counts) - counts, counts)
            fi = np.repeat(ix, counts)
            line = np.arange(len(df)) - first + 2 + lead[fi]
        else:                                        # a quoted line break somewhere: file by file
            one = [parse(i) for i in idx]
            fi = np.concatenate([np.full(len(d), i, dtype=np.int64) for d, i in zip(one, idx)])
            line = np.concatenate([np.arange(len(d)) + 2 + lead[i] for d, i in zip(one, idx)])
            df = pd.concat(one, ignore_index=True, sort=False)
        df, dropped = tidy(df)
        for k in dropped:
            where.setdefault(int(fi[k]), []).append(int(line[k]))
        if source:
            keep = np.ones(len(fi), dtype=bool)
            keep[dropped] = False
            df["__file"] = np.asarray(files, dtype=object)[fi[keep]]
        parts.append(df)
    out = pd.concat(parts, ignore_index=True, sort=False) if parts else pd.DataFrame()
    out.attrs["skipped"] = {"rows": sum(len(v) for v in where.values()),
                            "where": [{"file": files[i], "lines": sorted(v)[:SKIPPED_LINES_SHOWN]} for i, v in sorted(where.items())]}
    return out


def _result_glob(s: studies.Study, table: str, run_id: str) -> str:
    pat = ph.render(s.launcher.results.glob, {"run_id": run_id, "table": table}, "raw", "results.glob")
    return pat if os.path.isabs(pat) else os.path.join(s.folder, pat)


def _matches(s: studies.Study, table: str, run_id: str, path: str) -> bool:
    return fnmatch.fnmatch(os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(_result_glob(s, table, run_id))))


def _parse_result(s: studies.Study, path: str, rdir: str) -> Dict[str, Any]:
    """One run's outputs from its result file, in the results block's format."""
    R = s.launcher.results
    if R.converter:
        args = ph.render_args(R.converter, {"path": path}, {"study_cli": study_cli()}, "results.converter")
        cp = subprocess.run(args, cwd=rdir, capture_output=True, text=True, shell=False)
        if cp.returncode != 0:
            raise LauncherError(f"The converter failed on {path}: {cp.stderr.strip()[:200]}")
        df = pd.read_csv(io.StringIO(cp.stdout), index_col=False)
        return df.iloc[-1].to_dict() if len(df) else {}
    if R.format == "json":
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        out = {}
        for name, keys in (R.json_keys or {}).items():
            v: Any = d
            for k in keys.split("."):
                v = v[int(k)] if isinstance(v, list) else v[k]
            out[name] = v
        return out if R.json_keys else {k: v for k, v in d.items() if not isinstance(v, (dict, list))}
    if R.format in ("csv_series", "loader"):
        if R.format == "loader":                    # any file the app reads (.bin, .mat, .csv…), one time base
            from signalviewer import load
            df = load(path).to_dataframe()
        else:
            df = pd.read_csv(path)
        return {name: _reduce(df, expr) for name, expr in (R.reduce or {}).items()}
    df = pd.read_csv(path, index_col=False)
    return df.iloc[-1].to_dict() if len(df) else {}


_REDUCERS: Dict[str, Callable[[pd.Series], float]] = {
    "max": lambda x: float(x.max()), "min": lambda x: float(x.min()), "mean": lambda x: float(x.mean()),
    "last": lambda x: float(x.iloc[-1]), "first": lambda x: float(x.iloc[0]), "std": lambda x: float(x.std()),
    "absmax": lambda x: float(x.abs().max()), "rms": lambda x: float((x ** 2).mean() ** 0.5)}


def _reduce(df: pd.DataFrame, expr: str) -> float:
    """`max(x)`, `absmax(roll)`, `last(t)`… - one reducer of one column of a time series."""
    import re
    m = re.fullmatch(r"\s*(\w+)\(\s*([^()]+?)\s*\)\s*", expr)
    if not m or m.group(1) not in _REDUCERS or m.group(2) not in df.columns:
        raise LauncherError(f"results.reduce '{expr}': write reducer(column), reducer one of {', '.join(_REDUCERS)}, "
                            f"column one of {', '.join(map(str, df.columns[:10]))}.")
    return _REDUCERS[m.group(1)](pd.to_numeric(df[m.group(2)], errors="coerce"))


# ------------------------------------------------------------------ EV3: the results folder, emptied and matched

def _inside(path: str, folder: str) -> bool:
    """path is folder or under it (both made absolute and real: a link does not escape)."""
    a, b = os.path.normcase(os.path.realpath(path)), os.path.normcase(os.path.realpath(folder))
    try:
        return os.path.commonpath([a, b]) == b
    except ValueError:                  # another drive
        return False


def per_round(s: studies.Study) -> bool:
    """Each round's results go to a folder of its own."""
    x = added(s)
    return any(n in ("round", "round_dir") for n in ph.names(results_settings(s)["dir"])) or (x is not None and any("round" in ph.names(p) for p in x.fixed))


def _made_here(s: studies.Study, d: str) -> bool:
    """The folder holds a round's list (keep_round_file) of a round of this study."""
    for f in glob.glob(os.path.join(glob.escape(d), "round_*_runs.json")):
        try:
            with open(f, encoding="utf-8") as fh:
                if _inside(str(json.load(fh)["round_dir"]), s.folder):
                    return True
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return False


def set_aside(s: studies.Study, rounds: Sequence[int], name: str) -> List[Tuple[str, str]]:
    """SM-E16: the results folders of these rounds that are outside the rounds' own folders (`stat/round_1`), to be moved
    by Start over beside themselves (`stat/<name>/round_1`: the same drive): (from, to). Left where they are: one folder
    for every round, and a folder outside the study's that this study did not make."""
    mark_folders(s)                                  # (its rounds are forgotten next: it knows a folder of before by them)
    if not results_settings(s)["dir"] or not per_round(s):
        return []
    out: Dict[str, str] = {}
    for k in rounds:
        for t in s.tables:
            read, rdir = read_dir(s, t.id, k), _round_path(s, k)[1]
            # (all of the round's own folder, when {{results_dir}} is one)
            d = results_dir(s, t.id, k) if {"round", "round_dir"} & set(ph.names(results_settings(s)["dir"])) else read
            if os.path.isdir(d) and not _inside(d, rdir) and not _inside(rdir, d) and not _inside(s.folder, d) \
                    and (_inside(d, s.folder) or _made_here(s, read)):
                out[d] = os.path.join(os.path.dirname(d), name, os.path.basename(d))
    return sorted(out.items())


def _clean_refused(s: studies.Study, d: str, rdir: str) -> str:
    """Why a results folder may not be emptied ("" = it may): only a folder inside the study's folder, or (SM-E16: a
    program that writes into its own `bin`) a folder of the round's own elsewhere that this study made - never the
    study's folder, one holding the study file, or one holding the round's own files."""
    base = _bases(s)["results"]
    if base:
        whose, by = _whose(s, base, _results_own(s), results_settings(s)["pattern"])
        if whose == "other":
            return (f"The results folder {d} holds the files of another study ({by or 'its mark names another file'}), so it is never "
                    "emptied: choose another folder.")
        if whose == "unmarked" and _inside(d, s.folder) and not _inside(s.folder, d):
            return (f"The results folder {d} holds files, and it was not made by this study, so it is never emptied: move them "
                    "away, or choose another folder.")
    if _inside(s.folder, d) or not _inside(d, s.folder) and not per_round(s):
        return (f"The results folder {d} is not inside the study's folder ({s.folder}), so it is never emptied. Choose "
                f"a folder inside it (e.g. {{{{round_dir}}}}/results), one per round (add /round_{{{{round}}}}), or set "
                "*Empty it before the round* to Never.")
    if not _inside(d, s.folder) and _result_files(s, d) and not _made_here(s, d):
        return (f"The results folder {d} holds files, and it was not made by this study (it has no round_<k>_runs.json of "
                "its rounds), so it is never emptied: move them away, or choose another folder.")
    if s.path and _inside(s.path, d):
        return f"The results folder {d} holds the study file, so it is never emptied. Choose a folder of its own."
    if _inside(rdir, d):
        return (f"The results folder {d} holds the round's own files (its parameters, envelope.json), so it is never "
                f"emptied. Choose a folder of its own, e.g. {{{{round_dir}}}}/results.")
    return ""


def _pattern_files(d: str, pattern: str) -> List[str]:
    return sorted(f for f in glob.glob(os.path.join(d, pattern), recursive=True)
                  if os.path.isfile(f) and not ROUND_COPY.fullmatch(os.path.basename(f)))


def clean_preview(s: studies.Study, k: Optional[int] = None) -> Dict[str, Any]:
    """EV3: what *Empty it before the round* would delete - per results folder its path, the files its pattern finds
    there and whether it may be emptied at all (the reason when not). A study without `results.dir`: nothing."""
    s = claimed(s)[0]                                # E1: the folder the round would really take
    k, rdir = _round_path(s, k)
    R = results_settings(s)
    dirs = []
    if R["dir"]:
        for d in sorted({read_dir(s, t.id, k) for t in s.tables}):
            why = _clean_refused(s, d, rdir)
            dirs.append({"path": d, "files": len(_result_files(s, d)), "allowed": not why, "reason": why})
    return {"round": k, "clean": R["clean"], "pattern": R["pattern"], "dirs": dirs, "files": sum(x["files"] for x in dirs)}


def folders_of(s: studies.Study, k: Optional[int] = None) -> Dict[str, Any]:
    """SM-E19 (owner, 2026-12-22: "where do I change the results dir ... if a path is relative to bin where is it defined,
    and will the app clean it"): the folders of round k as they would be used, before anything runs - the study's, the
    program's, the one each run starts in (`start`: on this PC with a program folder), where the round's results go
    (`results_dir`, a full path) and how the command gets it (`results_arg`: relative when the study says so), and
    what *Empty before a round* would delete there (`clean`; None: no results folder set). `error`: why one of them
    cannot be resolved. `saved` false: the study has no file yet, so its folder is not known. Read only."""
    s, moved = claimed(s)                            # E1: as the next round would have them
    k, rdir = _round_path(s, k)
    R, cfg = results_settings(s), run_settings(s)
    out: Dict[str, Any] = {"round": k, "saved": bool(s.path), "study_dir": s.folder, "program_dir": "", "start": "", "results_dir": "",
                           "results_arg": "", "pattern": R["pattern"] if R["dir"] else "", "error": "", "clean": None, "moved": moved,
                           "added": x.typed if (x := added(s)) else "", "run_folder": "/".join(x.run) if x else ""}      # rule R
    try:
        pc = bool(workers(s))
        out["program_dir"] = program_dir(s) if pc else ""
        out["start"] = out["program_dir"] or ("" if pc and cfg["in_program"] else rdir)
        d = read_dir(s, s.tables[0].id if s.tables else "", k)
        out["results_dir"] = out["results_arg"] = d
        if pc and cfg["relative"] and out["start"] and not cfg["per_run"]:
            try:
                out["results_arg"] = os.path.relpath(d, out["start"])
            except ValueError:                       # Windows: another drive
                out["error"] = (f"The results folder {d} is on another drive than {out['start']}, where the program starts, so "
                                "it has no relative path: send the full path, or choose a results folder on that drive.")
        if R["dir"]:
            why = _clean_refused(s, d, rdir)
            out["clean"] = {"files": len(_result_files(s, d)), "allowed": not why, "reason": why}
    except (LauncherError, ValueError) as e:
        out["error"] = str(e)
    return out


def empty_results(s: studies.Study, k: Optional[int] = None) -> int:
    """Empty the round's results folders (the files their pattern finds - nothing else): moved into `old_<date-time>/` beside
    the folder, never deleted (L1); refused with what to change when a folder may not be emptied, or a file stays (open in
    Excel): the round would read it as its own. Returns how many files were moved."""
    pv = clean_preview(s, k)
    now = claimed(s)[0]
    bad = next((x for x in pv["dirs"] if not x["allowed"]), None)
    if bad:
        raise LauncherError(bad["reason"])
    pairs = [p for x in pv["dirs"] for p in _aside(_result_files(now, x["path"]), x["path"])]
    _move_aside(pairs)
    return len(pairs)


_OLD_NAMES: Set[str] = set()


def old_name() -> str:
    """`old_<date-time>`, a new one each time: twice in one second must not put one copy over the other."""
    base = "old_" + time.strftime("%Y-%m-%d_%H%M%S")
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
            raise LauncherError(f"{f} from before could not be moved aside to {os.path.dirname(to)} ({e.strerror or e}): close it if a "
                                "program has it open, then send the round again.") from None


def _keep_old(s: studies.Study, r: studies.Round, ids: Set[str], rerun: bool) -> None:
    """L1: a run about to start may write over a file that is there already (its own of the time before, or, in one folder for every
    round, an older run's of the same number): that file is moved aside first. Runs sent again into a folder with files that say no run
    (one table of the whole round): those are copied, the round still reads them."""
    if not results_settings(s)["dir"]:
        for tid in dict.fromkeys(p.table for p in r.proposals):
            hits = [f for f in glob.glob(_result_glob(s, tid, "*")) if os.path.isfile(f) and any(i in os.path.basename(f) for i in ids)]
            for d in sorted({os.path.dirname(f) for f in hits}):
                _move_aside(_aside([f for f in hits if os.path.dirname(f) == d], d))
        return
    for d in sorted({read_dir(s, t.id, r.round) for t in s.tables}):
        files = _result_files(s, d)
        if not files:
            continue
        named, number = _name_owner(s, r, r.proposals, files), _index_owner(r.proposals, files, d)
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
        df = _rows_of(s, round_dir(s, r), files)
        run = _by_inputs(df, [p for p in r.proposals if p.run_id in ids], results_settings(s)["tol"]) if not df.empty else None
    except (LauncherError, OSError, ValueError):
        return []
    return [] if run is None else sorted({str(f) for f in df.loc[run.notna(), "__file"]})


def shared_results(s: studies.Study, name: str) -> List[Tuple[str, str]]:
    """Start over with one results folder for every round: its files, moved into `<name>/` beside it (they are the forgotten rounds',
    and the new ones begin at the same numbers). Not where the folder may not be emptied (others' files)."""
    if not results_settings(s)["dir"] or per_round(s) or not s.history:
        return []
    out: List[Tuple[str, str]] = []
    k = s.history[-1].round
    for d in sorted({read_dir(s, t.id, k) for t in s.tables}):
        if os.path.isdir(d) and not _clean_refused(s, d, _round_path(s, k)[1]):
            out += [(f, os.path.join(os.path.dirname(d), name, os.path.relpath(f, os.path.dirname(d)))) for f in _result_files(s, d)]
    return out


def _name_owner(s: studies.Study, r: studies.Round, props: List[studies.Proposal], files: Sequence[str]) -> Dict[str, str]:
    """EV3: the run each file belongs to by its name - the run's {{results_file}}, else the run's id inside the file's
    name. A step per file (not per row). file -> run_id, files of no run left out."""
    ids = {p.run_id for p in props}
    R = results_settings(s)
    if R["dir"]:                         # the folder once per table, not once per run
        dirs = {tb: results_dir(s, tb, r.round) for tb in {p.table for p in props}}
        by_path = {_fkey(_file_in(dirs[p.table], R["pattern"], p.run_id)): p.run_id for p in props}
        reads = [read_dir(s, tb, r.round) for tb in dirs] if added(s) else []
    else:
        by_path = {_fkey(results_file(s, p.table, p.run_id, r.round)): p.run_id for p in props}
        reads = []
    lens = sorted({len(i) for i in ids})
    out: Dict[str, str] = {}
    for f in files:
        rid = by_path.get(_fkey(f))
        if rid is None:
            name = min((_in_results(f, d) for d in reads), key=len, default="") or os.path.basename(f)       # (a run's folder too)
            rid = next((name[i:i + n] for n in lens for i in range(len(name) - n + 1) if name[i:i + n] in ids), None)
        if rid is not None:
            out[f] = rid
    return out


_DIGITS = re.compile(r"\d+")


def _index_owner(props: List[studies.Proposal], files: Sequence[str], d: str) -> Dict[str, str]:
    """B1: the run each file belongs to by the run's number ({{run_index}}: a program's `-per` names its file
    `statistics_<per>.csv`) - a whole number in the file's path under the results folder (7 is not 17 or 70; 007 is
    7). A file with numbers of two runs of the round says nothing. Tells that a run's result is there (a merge program
    makes the table), and - with the app's merge - places the rows of the file that nothing else placed (the last
    rule of match: run_id, the inputs, then this)."""
    by_index = {i: p.run_id for p in props if (i := studies.run_index(p)) is not None}
    if not by_index:
        return {}
    out: Dict[str, str] = {}
    for f in files:
        hit = {by_index[n] for n in map(int, _DIGITS.findall(_in_results(f, d))) if n in by_index}
        if len(hit) == 1:
            out[f] = hit.pop()
    return out


def index_columns(s: studies.Study) -> List[str]:
    """SM-E6: the result columns that hold the run's number, lower case - the option the command gives {{run_index}} by
    (`-per {{run_index}}` or `--per={{run_index}}`: a column `per`), and `run_index` itself."""
    out = ["run_index"]
    prev = ""
    for a in s.launcher.submit or []:
        m = re.fullmatch(r"(?:[-/]*([\w.\-]+)[=:])?\{\{\s*run_index\s*\}\}", a.strip())
        if m:
            out.append((m.group(1) or (prev.lstrip("-/") if prev[:1] in ("-", "/") else "")).lower())
        prev = a.strip()
    num = by_number(s)
    if num:
        out.append(num["flag"].strip("-/=:").lower())
    return [c for c in dict.fromkeys(out) if c]


def _by_index_column(s: studies.Study, df: pd.DataFrame, props: List[studies.Proposal], left: pd.Series) -> pd.Series:
    """SM-E6 (owner, 2026-12-22): the run of each row `left` by its column of the run's number (index_columns); NaN: none.
    A column that disagrees with a row whose run is known (by its inputs, its run_id) is the program's own counter, not
    the number it was given: not used."""
    by_index = {float(i): p.run_id for p in props if (i := studies.run_index(p)) is not None}
    inputs = {c for p in props for c in p.values}
    names = index_columns(s)
    for c in df.columns:
        if str(c).strip().lower() not in names or c in inputs:
            continue
        got = pd.to_numeric(df[c], errors="coerce").map(by_index)
        known = df["__run"].notna() & df[c].notna()
        if not (got[known] != df.loc[known, "__run"]).any():
            return got[left]
    return pd.Series(dtype=object)


def _fkey(f: str) -> str:
    return os.path.normcase(os.path.abspath(f))


def _rows_of(s: studies.Study, rdir: str, files: Sequence[str]) -> pd.DataFrame:
    """Every row of these result files as one table with a `__file` column: CSV rows read in parallel and parsed once
    (read_small_csvs); another format (JSON, a series reduced, a converter) a row per file."""
    if not files:
        return pd.DataFrame()
    if s.launcher.results.format == "csv_row" and not s.launcher.results.converter:
        bad: Dict[str, str] = {}
        own = merge_settings(s)["by"] == "app"       # each file is a run's own (a merged table is the user's program's)
        df = _plain_names(s, read_small_csvs(files, source=True, bad=bad, cut=own))
        # RB-1: a file whose rows have none of the outputs Columns expects (all there, all empty) is no result either
        outs = [c for t in s.tables for c, role in (t.roles or {}).items() if role == "output" and c in df.columns]
        if own and outs and len(df):
            empty = df[outs].isna().all(axis=1)
            for f in df.loc[empty, "__file"].unique():
                if bool(empty[df["__file"] == f].all()):
                    bad[str(f)] = (f"has no output value ({', '.join(outs[:4])}{'...' if len(outs) > 4 else ''} are empty) - the program "
                                   "stopped before writing them? See the run's log, then run it again.")
            if any(f in bad for f in df["__file"].unique()):
                keep, at = df[~df["__file"].isin(list(bad))].reset_index(drop=True), df.attrs
                df = keep
                df.attrs.update(at)
        df.attrs["bad"] = bad
        return df
    recs = []
    for f in files:
        try:
            recs.append({**_parse_result(s, f, rdir), "__file": f})
        except LauncherError:                    # the converter failed, a reducer is wrong: said, as before
            raise
        except (OSError, ValueError, KeyError, IndexError):     # half written, or not this format: no row (yet)
            continue
    return _plain_names(s, pd.DataFrame.from_records(recs)) if recs else pd.DataFrame()


def match_rows(df: pd.DataFrame, props: List[studies.Proposal], owner: Dict[str, str], tol: float) -> pd.Series:
    """B3: each row's run, vectorised - its file's run (by name: `owner`), else a `run_id` column naming a run, else
    its input values: the same values (a pandas merge on them), else within `tol` (relative) of the closest run (only
    the rows the merge left - numpy over every run). A run keeps EVERY row that matches it (a Monte Carlo run: a row
    per sample), in file order. Returns the run_id of each row (NaN: no run)."""
    run = _by_ids(df, props, owner)
    left = run.isna()
    if left.any():
        run.loc[left] = _by_inputs(df.loc[left], props, tol)
    return run


def _by_ids(df: pd.DataFrame, props: List[studies.Proposal], owner: Dict[str, str]) -> pd.Series:
    """Each row's run by the study's own run ids: its file's (`owner`), else a `run_id` column naming a run."""
    import numpy as np
    run = (df["__file"].map(owner) if "__file" in df.columns else pd.Series(np.nan, index=df.index)).astype(object)
    ids = {p.run_id for p in props}
    left = run.isna()
    if left.any() and "run_id" in df.columns:
        col = df.loc[left, "run_id"]
        txt = col.astype(str)
        hit = txt.where(txt.isin(ids))
        if pd.api.types.is_integer_dtype(col.dtype) and ids:        # the program wrote 7 for r007
            z = txt.str.zfill(max(len(i) for i in ids))
            hit = hit.fillna(z.where(z.isin(ids)))
        run.loc[left] = hit
    return run


def _own_inputs(p: studies.Proposal) -> Tuple[str, ...]:
    """The inputs a run has: one its design choice does not have is not among them - the program was not given it, and its result says nothing of it."""
    return tuple(sorted(c for c, v in p.values.items() if studies.same_cell(v)))


def _by_inputs(df: pd.DataFrame, props: List[studies.Proposal], tol: float) -> pd.Series:
    """Each row's run by its input values alone: the same values, else within `tol` (relative) of the closest run."""
    import numpy as np
    run = pd.Series(np.nan, index=df.index, dtype=object)
    if len(df):
        rest = df
        by_cols: Dict[Tuple[str, ...], List[studies.Proposal]] = {}
        for p in props:
            by_cols.setdefault(_own_inputs(p), []).append(p)
        for cols, ps in by_cols.items():
            if not cols or not set(cols) <= set(rest.columns) or rest.empty:
                continue
            num = [c for c in cols if all(isinstance(p.values[c], (int, float)) and not isinstance(p.values[c], bool) for p in ps)]
            keys = pd.DataFrame({c: (pd.to_numeric(rest[c], errors="coerce").round(12) if c in num else rest[c].astype(str))
                                 for c in cols}, index=rest.index)
            mine = pd.DataFrame([{**{c: _kv(p.values[c]) for c in cols}, "__run": p.run_id} for p in ps])
            for c in num:
                mine[c] = mine[c].astype(float)
            mine = mine.drop_duplicates(subset=list(cols), keep="last")
            got = keys.reset_index().merge(mine, on=list(cols), how="left").set_index("index")["__run"]
            run.loc[got.index] = run.loc[got.index].where(run.loc[got.index].notna(), got)
            rest = df.loc[run.isna()]
        if not rest.empty:                       # within the tolerance: only the rows no exact value matched
            near = _Inputs(props, tol)
            for i, row in zip(rest.index, rest.to_dict("records")):
                q = near.find(row)
                if q is not None:
                    run.loc[i] = q.run_id
    return run


CLOSE_REL, CLOSE_SPAN = 0.01, 0.02      # B3: an input is *close*: within 1 % of the value sent, or 2 % of its span over the study


def number_sent(s: studies.Study) -> bool:
    """The program is told the run's number ({{run_index}}: its command, its parameters file, by_number, envelope.json) -
    else a number in its files or columns is a counter of its own."""
    L = s.launcher
    text = " ".join([*(L.submit or []), L.params_template or "", *(t.params_template or "" for t in s.tables)])
    if {"run_index", "envelope"} & set(ph.names(text)) or by_number(s):
        return True
    for t in s.tables:
        if t.params_template_file or L.params_template_file:
            try:
                return "run_index" in ph.names(_template(s, t)[0])
            except LauncherError:
                return False
    return False


def _match(s: studies.Study, df: pd.DataFrame, props: List[studies.Proposal], owner: Dict[str, str], d: str, tol: float
           ) -> Tuple[pd.Series, pd.Series, Dict[str, int]]:
    """The agreed rules B2, B3, B6: each row's run - by its number (the run's id or number in the file's name or in a
    column), and by its inputs. When every row that has inputs exactly equals one run's while its number points
    elsewhere, the inputs decide (the number is a counter of the program's own); else the number does, and a row with
    no number belongs only to the run whose inputs it has exactly. Returns the runs, which rows have a number, and how
    many rows went by_inputs / by_number (the number of the file's name, nothing else said it)."""
    ids = _by_ids(df, props, owner)
    ins = sorted({c for p in props for c in p.values if p.values[c] is not None})
    have = [c for c in ins if c in df.columns]
    whole = df[have].notna().all(axis=1) if ins and len(have) == len(ins) else pd.Series(False, index=df.index)
    exact = _by_inputs(df, props, tol)
    whole |= exact.notna()                           # (a branch's run has only its own inputs)
    app = merge_settings(s)["by"] == "app"
    num = ids.copy()
    if whole.any() and number_sent(s):
        col = _number_column(s, df, props)
        num = num.where(num.notna(), col)
        if app and num[whole].isna().any():          # a file of rows with different inputs is not one run's
            mixed = df.groupby("__file")[have].nunique(dropna=False).gt(1).any(axis=1)
            files = [f for f in df.loc[num.isna(), "__file"].unique() if not mixed.get(f, False)]
            num = num.where(num.notna(), df["__file"].map(_index_owner(props, files, d)))
    num = num.where(whole, ids)
    same = pd.Series(False, index=df.index)
    if (at := whole & num.notna()).any():
        same.loc[at] = _compare(s, df[at], num[at], props, tol).exact
    off = whole & num.notna() & ~same
    n = {"by_inputs": 0, "by_number": 0}
    if off.any() and exact[whole].notna().all():
        n["by_inputs"] = int(off.sum())
        run = num.where(~whole, exact.where(~same, num))
        num = num.where(~whole)
    else:
        run = num.where(num.notna(), exact)
    left = run.isna() & ~whole
    if left.any():
        # rows that do not carry the inputs (a program that does not echo them). SM-E6: by the column of the run's number
        df = df.assign(__run=run)
        run = run.where(run.notna(), _by_index_column(s, df, props, left))
        left = run.isna() & ~whole
        if app and left.any():
            # the last owner: the run's number ({{run_index}}, a program's `-per`) as the one whole number of the file's name
            f = df.loc[left, "__file"]
            by = f.map(_index_owner(props, list(dict.fromkeys(f)), d))
            run.loc[left] = by
            n["by_number"] = int(by.notna().sum())
        num = num.where(num.notna() | whole, run)
    return run.astype(object), num.notna(), n


def _number_column(s: studies.Study, df: pd.DataFrame, props: List[studies.Proposal]) -> pd.Series:
    """The run each row names by its column of the run's number (index_columns); NaN: none."""
    by = {float(i): p.run_id for p in props if (i := studies.run_index(p)) is not None}
    inputs = {c for p in props for c in p.values}
    names = index_columns(s)
    for c in df.columns:
        if str(c).strip().lower() in names and c not in inputs:
            return pd.to_numeric(df[c], errors="coerce").map(by).astype(object)
    return pd.Series(index=df.index, dtype=object)


@dataclass
class _Compared:
    """Rows against the inputs of the runs they are given to."""
    checked: pd.Series                               # the row holds an input of its run
    exact: pd.Series                                 # every one it holds is the value sent
    far: pd.Series                                   # one of them is not even close
    back: pd.DataFrame                               # <name>_returned: what came back where it is not the value sent
    worst: Optional[Dict[str, Any]] = None           # the largest difference among the close rows
    example: Optional[Dict[str, Any]] = None         # ... and among the far ones
    which: Optional[pd.Series] = None                # per far row: the input that differs most


def _compare(s: studies.Study, df: pd.DataFrame, run: pd.Series, props: List[studies.Proposal], tol: float) -> _Compared:
    """B3 / B4: each row's inputs against what its run was sent - column by column, no Python step per row."""
    import numpy as np
    by = {p.run_id: p for p in props}
    mc = montecarlo.settings(s)
    no = pd.Series(False, index=df.index)
    out = _Compared(no.copy(), ~no, no.copy(), pd.DataFrame(index=df.index))
    share = pd.DataFrame(index=df.index)
    for c in dict.fromkeys(c for p in props for c in p.values):
        if c not in df.columns:
            continue
        sent = run.map({rid: p.values.get(c) for rid, p in by.items()}).astype(object)
        got = df[c]
        have = got.notna() & (got.astype(str).str.strip() != "") & sent.notna()
        if not have.any():
            continue
        vals = [p.values[c] for p in props if p.values.get(c) is not None]
        if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vals):
            a, b = pd.to_numeric(sent, errors="coerce").astype(float), pd.to_numeric(got, errors="coerce").astype(float)
            diff = (a - b).abs().where(b.notna(), np.inf)            # a word where a number was sent: far
            span = _span(s, props[0].table, c)
            exact = diff <= tol * np.maximum(a.abs(), b.abs().fillna(0.0)) + 1e-12
            # a seed is a name, not a measure: the next one is another sample
            close = exact if mc is not None and c == mc.column else diff <= np.maximum(CLOSE_REL * a.abs(), CLOSE_SPAN * span) + 1e-12
            share[c] = (diff / np.maximum(np.maximum(a.abs(), span), 1e-300)).where(have & ~exact)
        else:
            a, b = sent.map(_text_key), got.map(_text_key)
            exact, close = a == b, a.str.lower() == b.str.lower()
            share[c] = pd.Series(np.where(close, 0.0, 1.0), index=df.index).where(have & ~exact)
        out.checked |= have
        out.exact &= exact | ~have
        out.far |= have & ~close
        if (have & ~exact).any():
            out.back[f"{c}_returned"] = got.where(have & ~exact)
    if not share.empty:
        for mask, name in ((~out.far, "worst"), (out.far, "example")):
            part = share[mask]
            if part.notna().any().any():
                top = part.max(axis=1)
                i = top.idxmax() if name == "worst" else top.first_valid_index()
                c = part.loc[i].idxmax()
                p = by[run[i]]
                if name == "example":
                    out.which = part.dropna(how="all").idxmax(axis=1)
                setattr(out, name, {"run": studies.run_index(p), "run_id": p.run_id, "column": c, "sent": p.values[c], "back": _plain(df.loc[i, c])})
    return out


def _plain(v: Any) -> Any:
    v = v.item() if hasattr(v, "item") else v
    return None if isinstance(v, float) and v != v else v


def _text_key(v: Any) -> str:
    """A text value as it is compared: `3`, `3.0` and "3" are one."""
    try:
        return repr(float(v)) if not isinstance(v, bool) else str(v)
    except (TypeError, ValueError):
        return str(v).strip()


def _span(s: studies.Study, table: str, c: str) -> float:
    """How far apart a column's values are over all the runs of the study."""
    v = [float(x) for r in s.history for p in r.proposals if p.table == table and isinstance(x := p.values.get(c), (int, float))
         and not isinstance(x, bool)]
    return max(v) - min(v) if v else 0.0


@dataclass
class Judged:
    """The rows given to runs, told apart by what their inputs say (the agreed rules B3 - B7)."""
    rows: pd.DataFrame                               # counted; `<name>_returned` where a value came back a little different
    far: pd.DataFrame                                # kept, not counted (`__state`: far, or unmatched - the whole round)
    said: Dict[str, Any]                             # the report's `match`


def _judge(s: studies.Study, r: studies.Round, df: pd.DataFrame, numbered_: pd.Series, notes: Dict[str, int]) -> Judged:
    """Whether each row's inputs are those its run was sent. Far for more than half of the rows with a number and inputs:
    none of the round counts (`unmatched`), unless the user said the number decides (`by_number`, kept on the study)."""
    by_number_ = r.round in round_choice(s, "by_number")
    far = pd.Series(False, index=df.index)
    checked = far.copy()
    back: List[pd.DataFrame] = []
    which = pd.Series(index=df.index, dtype=object)
    worst: Optional[Dict[str, Any]] = None
    example: Optional[Dict[str, Any]] = None
    tab = {p.run_id: p.table for p in r.proposals}
    for tid, at in df.groupby(df["__run"].map(tab), sort=False).groups.items() if len(df) else ():
        c = _compare(s, df.loc[at], df.loc[at, "__run"], [p for p in r.proposals if p.table == tid], results_settings(s)["tol"])
        far.loc[at], checked.loc[at] = c.far, c.checked
        back.append(c.back)
        if c.which is not None:
            which.loc[c.which.index] = c.which
        worst, example = worst or c.worst, example or c.example
    n = int((checked & numbered_).sum())
    n_far = int((far & numbered_).sum())
    lost = n_far * 2 > n and not by_number_
    said: Dict[str, Any] = {"state": "unmatched" if lost else "by_number" if by_number_ and n_far else "ok", "rows": n, "far": n_far,
                            "by_inputs": notes.get("by_inputs", 0), "unchecked": int((~checked).sum()), "example": example if n_far else None,
                            "returned": None}
    if any(len(b.columns) for b in back):
        extra = pd.concat(back)
        df = pd.concat([df.drop(columns=[c for c in extra.columns if c in df.columns]), extra], axis=1)
        if not lost and worst is not None:
            close = extra.notna().any(axis=1) & ~far
            said["returned"] = {"rows": int(close.sum()), **worst}
    out = pd.Series(True, index=df.index) if lost else far & (not by_number_)
    rest = df[out].copy()
    rest["__state"] = "unmatched" if lost else "far"
    rest["__col"] = which[out]
    return Judged(df[~out], rest, said) if len(df) else Judged(df, rest, {**said, "state": "ok"})


def round_choice(s: studies.Study, key: str) -> set:
    """The rounds the user chose something for (`by_number`, `left_out`: kept on the study, svcore/study.py)."""
    f = getattr(studies, "round_choice", None)
    if f is not None:
        return set(f(s, key))
    v = s.extra.get(key)
    return {int(k) for k in v if isinstance(k, (int, float)) and not isinstance(k, bool)} if isinstance(v, list) else set()


class Unmatched(LauncherError):
    """B7: most rows of a round came back with other inputs than their runs were sent."""
    code = "unmatched"

    def __init__(self, k: int, said: Dict[str, Any]) -> None:
        e = said.get("example") or {}
        super().__init__(f"Round {k} came back, and its rows do not match the runs that were sent: {said.get('far')} of "
                         f"{said.get('rows')} rows have other inputs. For example run {e.get('run')}: {e.get('column')} was sent as "
                         f"{e.get('sent')} and came back as {e.get('back')}. None of the round is counted. Count it by the runs' "
                         "numbers, or leave it out.")
        self.info = {"round": k, **said}


def refuse_unmatched(st: Dict[str, Any]) -> None:
    if st.get("round_state") == "unmatched":
        raise Unmatched(st["round"], st["report"]["match"])


def choose_unmatched(s: studies.Study, k: int, choice: Optional[str]) -> Dict[str, Any]:
    """B7: what the user says of a round that was not matched - `by_number` (its rows are its runs', by their numbers),
    `left_out`, or None (neither) - kept on the study beside `not_counted`; its table is written again. The round's status."""
    if choice not in (None, "by_number", "left_out"):
        raise LauncherError(f"'{choice}': say by_number or left_out.")
    get_round(s, k)
    for key in ("by_number", "left_out"):
        on = round_choice(s, key) - {k} | ({k} if key == choice else set())
        if on:
            s.extra[key] = sorted(on)
        else:
            s.extra.pop(key, None)
    st = status(s, k)                                # (saves the study)
    if s.path and os.path.isfile(s.path):
        studies.save(s)
    return st


def _newest_file(df: pd.DataFrame) -> Tuple[pd.DataFrame, int]:
    """A run answered by two files (the same run written twice, a run sent again): the rows of its newest file kept
    (its modification time, then its name), the other files' rows counted as duplicates. Rows of ONE file are all
    kept - several rows per run are samples, not duplicates."""
    if df.empty or "__file" not in df.columns:
        return df, 0
    pairs = df[["__run", "__file"]].drop_duplicates()
    many = pairs[pairs.duplicated("__run", keep=False)]
    if many.empty:
        return df, 0

    def age(f: str) -> Tuple[float, str]:
        try:
            return os.path.getmtime(f), f
        except OSError:
            return 0.0, f
    best = {rid: max(g["__file"], key=age) for rid, g in many.groupby("__run", sort=False)}
    drop = df["__run"].isin(list(best)) & (df["__file"] != df["__run"].map(best))
    return df[~drop], int(drop.sum())


@dataclass
class _Read:
    """What a round's results folders hold."""
    rows: pd.DataFrame                               # the rows that count, with their run in `__run`, in file order
    src: Dict[str, str]                              # run_id -> its file
    lost: Dict[str, pd.DataFrame]                    # table -> the rows of no run (kept: they are results too)
    far: pd.DataFrame                                # rows whose inputs are not their run's (Judged.far)
    dup: int                                         # rows of a second file of a run: counted, not kept
    skipped: Dict[str, Any]                          # what reading skipped (B4)
    by_number: int                                   # rows placed by the run's number in the file's name (the last rule)
    bad: Dict[str, str]                              # run_id (or the file, when it is no run's) -> why its file is no result
    said: Dict[str, Any]                             # Judged.said
    bad_src: Dict[str, str]                          # ... -> that file


def _of_sent(s: studies.Study, r: studies.Round, df: pd.DataFrame, table: str, tol: float) -> pd.Series:
    """The rows that are a sent round's: of the inputs of a run of it, in a file made since it was sent."""
    out = pd.Series(False, index=df.index)
    made = df["__file"].map({f: _mtime(f) for f in df["__file"].unique()})
    for x in s.history:
        started = float(_read_record(round_dir(s, x)).get("started") or 0) if x.round != r.round else 0.0
        if started:
            out |= _by_inputs(df, [p for p in x.proposals if p.table == table], tol).notna() & (made >= started)
    return out


def _dir_results(s: studies.Study, r: studies.Round, rdir: str, ready: Optional[Callable[[str, Optional[str]], bool]] = None,
                 fresh: Optional[Callable[[str], bool]] = None) -> _Read:
    """EV3: every file of the round's results folders (the pattern), each row given to its run (_match) and its inputs
    checked (_judge). ready: whether a file is fully written (B1) - one that is not is left for the next look. fresh:
    whether it was written since the round was sent - an older one is not this round's."""
    from svcore.sweep.io import skipped_merge
    R = results_settings(s)
    parts, nums, notes = [], [], []
    lost: Dict[str, pd.DataFrame] = {}
    how = {"by_inputs": 0, "by_number": 0}
    bad_runs: Dict[str, str] = {}
    bad_src: Dict[str, str] = {}
    for d, props in _by_results_dir(s, r).items():
        files = _sources(s, r.round, d, list(dict.fromkeys(q.table for q in props)))
        if fresh is not None:
            files = [f for f in files if fresh(f)]
        owner = _name_owner(s, r, props, files)
        if ready is not None and merge_settings(s)["by"] == "app":     # a merged table is whole when it is read
            files = [f for f in files if ready(f, owner.get(f))]
        df = _rows_of(s, rdir, files)
        for f, why in (df.attrs.get("bad") or {}).items():       # RB-1: a file that is not a result fails ITS run
            rid = owner.get(f) or _index_owner(props, [f], d).get(f) or f
            bad_runs[rid], bad_src[rid] = f"{os.path.basename(f)} {why}", f
        if df.empty:
            continue
        notes.append(df.attrs.get("skipped"))
        others = [] if per_round(s) else [p for x in s.history if x.round != r.round for p in x.proposals if p.table == props[0].table]
        if others:                                   # one folder for every round: rows of another round's inputs, and of none of this one's, are never
            theirs = _by_inputs(df, others, R["tol"]).notna() & _by_inputs(df, props, R["tol"]).isna()      # given to a run here by a number in the file's name
            if only_written(s, r):                   # (nobody sent this one: a file made since another round was sent, of a run of it, is that round's)
                theirs |= _of_sent(s, r, df, props[0].table, R["tol"])
            if theirs.any():
                df = df[~theirs].reset_index(drop=True)
            if df.empty:
                continue
        df["__run"], num, n = _match(s, df, props, owner, d, R["tol"])
        how = {k2: how[k2] + n[k2] for k2 in how}
        hit = df["__run"].notna()
        if (~hit).any():
            left = df[~hit].drop(columns="__run")
            if others:                               # (nor are the files of another round's runs "rows of no run")
                files = list(dict.fromkeys(map(str, left["__file"])))
                left = left[~left["__file"].astype(str).isin(list({**_name_owner(s, r, others, files), **_index_owner(others, files, d)}))]
            if len(left):
                lost[props[0].table] = left
        parts.append(df[hit])
        nums.append(num[hit])
    rows = pd.concat(parts, ignore_index=True, sort=False) if parts else pd.DataFrame(columns=["__run", "__file"])
    j = _judge(s, r, rows, pd.concat(nums, ignore_index=True) if nums else pd.Series(dtype=bool), how)
    rows, dup = _newest_file(j.rows)                 # (a far file never takes the place of a good one)
    one = rows.drop_duplicates("__run", keep="last") if len(rows) else rows      # a file per run now
    src = dict(zip(one["__run"], one["__file"])) if "__file" in one.columns else {}
    return _Read(rows, {k2: str(v) for k2, v in src.items()}, lost, j.far, dup, skipped_merge(notes), how["by_number"], bad_runs, j.said, bad_src)


def _kv(v: Any) -> Any:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return round(float(v), 12)
    return str(v)


class _Inputs:
    """The runs of a results folder by their inputs: the same values first (one look-up), else the closest run whose
    every input is within tol (relative) - numpy over all the runs at once, a row at a time."""

    def __init__(self, props: List[studies.Proposal], tol: float) -> None:
        import numpy as np
        self.np, self.tol = np, tol
        self.groups = []
        by_cols: Dict[Tuple[str, ...], List[studies.Proposal]] = {}
        for p in props:
            by_cols.setdefault(_own_inputs(p), []).append(p)
        for cols, ps in by_cols.items():
            exact = {tuple(_kv(p.values[c]) for c in cols): p for p in ps}
            num = [c for c in cols if all(isinstance(p.values[c], (int, float)) and not isinstance(p.values[c], bool) for p in ps)]
            txt = [c for c in cols if c not in num]
            M = np.array([[float(p.values[c]) for c in num] for p in ps], dtype=float).reshape(len(ps), len(num))
            T = [[str(p.values[c]) for c in txt] for p in ps]
            self.groups.append((cols, exact, num, txt, M, T, ps))

    def find(self, row: Dict[str, Any]) -> Optional[studies.Proposal]:
        np = self.np
        for cols, exact, num, txt, M, T, ps in self.groups:
            if not set(cols) <= set(row):
                continue
            hit = exact.get(tuple(_kv(row[c]) for c in cols))
            if hit is not None:
                return hit
            try:
                v = np.array([float(row[c]) for c in num], dtype=float)
            except (TypeError, ValueError):
                continue
            scale = np.maximum(np.abs(M), np.abs(v))
            rel = np.abs(M - v)
            ok = (rel <= self.tol * scale + 1e-12).all(axis=1) if num else np.ones(len(ps), dtype=bool)
            if txt:
                want = [str(row[c]) for c in txt]
                ok &= np.array([t == want for t in T])
            if ok.any():
                err = (rel / np.where(scale > 0, scale, 1.0)).max(axis=1) if num else np.zeros(len(ps))
                return ps[int(np.argmin(np.where(ok, err, np.inf)))]
        return None


# ------------------------------------------------------------------ EV4: the merge, the round's report

MERGES = ("app", "file", "command")
REPORT_JSON = "round_report.json"


def merge_settings(s: studies.Study) -> Dict[str, Any]:
    """EV4 (`launcher.merge`): who makes the round's table - the app (every file of the results folder), the
    wrapper's file (`file`: one path) or the user's program (`command`: an argument list, no shell, with
    {{results_dir}} {{out}} {{round_dir}}; its {{out}} is the table). Absent: the app."""
    m = s.launcher.extra.get("merge")
    m = m if isinstance(m, dict) else {}
    by = m.get("by") if m.get("by") in MERGES else "app"
    cmd = m.get("command")
    return {"by": by, "file": str(m.get("file") or "").strip(),
            "command": [str(a) for a in cmd] if isinstance(cmd, list) else ph_split(cmd) if isinstance(cmd, str) else []}


def ph_split(text: str) -> List[str]:
    import shlex
    try:
        return shlex.split(text, posix=os.name != "nt")
    except ValueError:
        return text.split()


def _merge_values(s: studies.Study, k: int, table: str) -> Dict[str, Any]:
    k, rdir = _round_path(s, k)
    return {"round_dir": rdir, "round": k, "table": table, "study_dir": s.folder, "results_dir": read_dir(s, table, k),
            "out": os.path.join(rdir, f"merged_{table}.csv")}


def merged_file(s: studies.Study, k: int, table: str) -> str:
    """The one file the round's rows are read from when the app does not merge: the wrapper's (`merge.file`) or
    what the user's program wrote (`{{out}}`)."""
    m, v = merge_settings(s), _merge_values(s, k, table)
    if m["by"] == "file":
        f = ph.render(m["file"], v, "raw", "merge.file")
        return os.path.normpath(f if os.path.isabs(f) else os.path.join(s.folder, f))
    return v["out"]


def run_merge(s: studies.Study, k: Optional[int] = None) -> List[str]:
    """Run the user's merge program for each table of the round (cwd = the round folder, no shell, output to
    submit.log); refused with what to change when it fails or writes nothing."""
    m = merge_settings(s)
    if m["by"] != "command":
        return []
    if not m["command"]:
        # it runs in the round's folder: a script beside the study is named by {{study_dir}}, not by a bare name
        raise LauncherError("Merge by my program: the command is empty. Give it, e.g. "
                            "[\"python\", \"{{study_dir}}/merge.py\", \"{{results_dir}}\", \"{{out}}\"] "
                            "(it runs in the round's folder: name your script by {{study_dir}}).")
    k, rdir = _round_path(s, k)
    log = os.path.join(rdir, "submit.log")
    outs = []
    for tid in dict.fromkeys(p.table for p in get_round(s, k).proposals):
        v = _merge_values(s, k, tid)
        args = ph.render_args(m["command"], v, {"study_cli": study_cli()}, "merge.command")
        code = _run_command(args, rdir, log)
        if code != 0 or not os.path.isfile(v["out"]):
            raise LauncherError(f"The merge program of round {k} " + (f"exited with {code}" if code else f"wrote no {v['out']}")
                                + f" - its output is in {log}. Fix it, then *Read the results again*.")
        outs.append(v["out"])
    return outs


def _sources(s: studies.Study, k: int, d: str, tables: Sequence[str]) -> List[str]:
    """The files a results folder's rows are read from: the folder's files (the app) or the one merged file."""
    m = merge_settings(s)
    if m["by"] == "app":
        return [f for f in _result_files(s, d) if not f.endswith(".tmp")]
    return [f for f in dict.fromkeys(merged_file(s, k, t) for t in tables) if os.path.isfile(f)]


def matched_mode(s: studies.Study) -> bool:
    """EV3 / EV4: rows read and matched to runs (a results folder, or a merge that is not the app's)."""
    return bool(results_settings(s)["dir"]) or merge_settings(s)["by"] != "app"


def _live(state: str, code: Optional[int], times: Optional[List[Optional[float]]], ended: Optional[int] = None) -> str:
    """A run's state as the live table says it: queued / running / done / failed / timed out / no results. ended: the code its
    program ended with, known before the round is over."""
    if state == "submitted":
        if ended and times and times[1]:
            return "timed_out" if ended == TIMED_OUT else "failed"
        return "running" if times and times[0] and not times[1] else "queued" if not times else "arriving" if times[1] else "running"
    if state == "failed" and code == TIMED_OUT:
        return "timed_out"
    return state


NO_RESULT_SHOWN = 200                # the runs without a result the report names (the count says how many in all)


def round_report(s: studies.Study, st: Dict[str, Any], rec: Dict[str, Any], columns: Sequence[str],
                 ended: Optional[Dict[str, Any]] = None, skipped: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """EV4: the check of a round - sent, back, missing, failed (exit code / time limit), rows of no run, duplicate rows,
    the outputs Columns expects that no row has. B1: why the round ended (`ended.reason`, one of END_REASONS; None while
    it runs). B2: `partial` - merged before the round ended (*Merge now*: a snapshot), or stopped by Stop now with runs
    that gave no result; `no_result` the runs without a result. B4: `skipped` - the empty lines / rows of empty cells the reading skipped, by file and line."""
    runs = st["runs"]
    failed = [{"run_id": x["run_id"], "code": x.get("code"), "timed_out": x.get("live") == "timed_out",
               **({"reason": x["reason"]} if x.get("reason") else {})}
              for x in runs if x["state"] == "failed"]
    expected = sorted({c for t in s.tables for c, role in (t.roles or {}).items() if role == "output"})
    none = [x["run_id"] for x in runs if x["state"] != "done"]
    return {"round": st["round"], "sent": len(runs), "back": st["counts"]["done"], "missing": st["counts"]["missing"],
            "stopped": sum(1 for x in runs if x.get("live") in ("stopped", "not_started")),       # (of the missing: Stop ended them, or never let them start)
            "running": st["counts"]["submitted"], "failed": failed, "timed_out": sum(1 for f in failed if f["timed_out"]),
            "unmatched": st.get("unmatched", 0), "duplicates": st["duplicates"],
            "outputs_missing": [c for c in expected if c not in columns] if st["counts"]["done"] else [],
            "merge": merge_settings(s)["by"], "finished": st["finished"], "at": time.time(),
            "ended": {k2: ended[k2] for k2 in ("reason", "at", "detail") if k2 in ended} if ended else None,
            # B2: partial - merged before the round ended, or the round was stopped with runs that gave no result
            "partial": bool(rec) and (not ended or (ended.get("reason") == "stopped" and bool(none))),
            "no_result": none[:NO_RESULT_SHOWN], "no_result_count": len(none),
            "skipped": skipped or {"rows": 0, "where": []},
            **({"merge_error": str(rec["merge_error"])} if rec.get("merge_error") else {})}


def merge(s: studies.Study, k: Optional[int] = None) -> Dict[str, Any]:
    """*Merge now* / *Merge again* (and `study merge`) - one command: the user's program run (by command) on the files
    there now, the round's rows read again, the round's table and report written. B2: on a round still running (or
    stopped) it is a snapshot - the report says `partial` and names the runs without a result; the round's own merge
    still runs once when it ends (end_round). Returns the report."""
    rdir = round_dir(s, get_round(s, k))
    # one merge of a round at a time: Merge now pressed while the round ends waits for its end's merge (or the end
    # waits for it) - the user's program never writes the round's table twice at once, and the last one written is
    # the round's final merge (after the end, Merge again IS that merge, on everything)
    with _round_lock(rdir):
        run_merge(s, k)
        with _RECORD_LOCK:
            rec = _read_record(rdir)
            if rec.get("ended") and rec.pop("merge_error", None) is not None:      # C7: merged now - the error is gone
                _write_record(rdir, rec)
        return status(s, k, snapshot=True)["report"]


def _round_lock(rdir: str) -> threading.RLock:
    """The round's merge lock (re-entrant: a snapshot that finds the round has ended runs its end inside it)."""
    with _RECORD_LOCK:
        return _END_LOCKS.setdefault(os.path.abspath(rdir), threading.RLock())


def rerun_failed(s: studies.Study, k: Optional[int] = None, wait: bool = False, only: Optional[Set[str]] = None) -> Dict[str, Any]:
    """*Re-run failed*: the round's failed runs (and those that gave no result) sent again, the rest kept. only: these of them, by their ids."""
    r = get_round(s, k)
    st = status(s, r.round)
    never = only_written(s, r)      # (it was only written: nothing of it ran, all of it is sent)
    again = {x["run_id"] for x in st["runs"] if x["state"] in ("failed", "missing", "pending") or never}
    again = again if only is None else again & only
    if not again:
        raise LauncherError(f"Round {r.round} has no failed run to send again.")
    if running(s, r.round):
        raise LauncherError(f"Round {r.round} is still running: wait for it to end (or Stop now) first.")
    tried = r.extra.get("tried_again")
    s = studies.load(s.path) if s.path else s
    r = get_round(s, r.round)
    if tried:
        r.extra["tried_again"] = tried
    from svcore import whole
    if not never:
        whole.remember(s, r, st)                     # V5: why each failed, to know the same reason again
    for p in r.proposals:
        if p.run_id in again:
            p.state = "pending"
    out = submit(s, r.round, wait=wait, rerun=True)
    return {**out, "again": len(again)}


_POLLS: Dict[str, Dict[str, Any]] = {}          # round folder -> the queue check: last asked, runs gone since when


def _poll_gone(s: studies.Study, r: studies.Round, rdir: str, rec: Dict[str, Any], farm: Dict[str, Any]) -> set:
    """C4: the runs that have left the farm's queue - the `poll` command (no shell, in the round's folder, at most every
    `every_s` seconds) prints the jobs still there; a run waiting whose `match` text (default its run_id) is not in that
    output has left. Counted once it has been gone GONE_GRACE_S (its result may still be on its way); a check that
    fails (exit code, could not run) changes nothing."""
    if not farm["poll"]:
        return set()
    key = os.path.abspath(rdir)
    mem = _POLLS.get(key)
    if mem is None or mem.get("started") != rec.get("started"):
        mem = _POLLS[key] = {"started": rec.get("started"), "at": 0.0, "gone": {}}
    now = time.time()
    if now - mem["at"] >= farm["poll_every"]:
        mem["at"] = now
        try:
            args = ph.render_args(farm["poll"], {"round_dir": rdir, "study_dir": s.folder, "round": r.round},
                                  {"study_cli": study_cli()}, "launcher.poll")
        except ValueError as e:
            _note(rdir, f"The queue check was not run - {e}")
            args = []
        cp = _run_quick(args, rdir, "queue check") if args else None
        if cp is not None and cp.returncode == 0:
            out = cp.stdout or ""
            for p in r.proposals:
                if p.state != "submitted":
                    continue
                try:
                    m = ph.render(farm["poll_match"], ph.run_values({**p.values, "round_dir": rdir, "study_dir": s.folder},
                                                                    p.run_id, p.table, r.round), "raw", "launcher.poll.match")
                except ValueError:
                    m = p.run_id
                if m and m in out:
                    mem["gone"].pop(p.run_id, None)
                else:
                    mem["gone"].setdefault(p.run_id, now)
    return {rid for rid, t in mem["gone"].items() if now - t >= GONE_GRACE_S}


SETTLE_S = 1.0                       # B1: a result file whose size has not changed this long is fully written
END_REASONS = ("runs_ended", "results_in", "time_limit", "queue_gone", "stopped")
_SEEN: Dict[str, Dict[str, Any]] = {}            # round folder -> its record's start, file -> [size, mtime, seen since]
_END_LOCKS: Dict[str, threading.RLock] = {}      # round folder -> held while its merge runs (its end, Merge now)


def complete_settings(s: studies.Study) -> Dict[str, Any]:
    """B1: when a run's result file counts as fully written - its run's process has ended, else its size unchanged for
    `status.settle_s` seconds (default 1), or - when the study gives `status.done_glob` - the run's marker file
    exists (written by the run after its result: then no settle time)."""
    ex = s.launcher.status.extra
    st = ex.get("settle_s")
    done = ex.get("done_glob")
    return {"settle": float(st) if isinstance(st, (int, float)) and not isinstance(st, bool) and st >= 0 else SETTLE_S,
            "done_glob": done.strip() if isinstance(done, str) and done.strip() else ""}


def _settled(rdir: str, started: Any, path: str, settle: float, now: float) -> bool:
    """The file's size and modification time unchanged for `settle` s - as seen by earlier looks of this round, or by
    the file's own modification time (a result written before the app looked)."""
    try:
        st = os.stat(path)
    except OSError:
        return False
    mem = _SEEN.get(rdir)
    if mem is None or mem.get("started") != started:
        mem = _SEEN[rdir] = {"started": started, "files": {}}
    sig = (st.st_size, st.st_mtime_ns)
    old = mem["files"].get(path)
    if old is None or old[0] != sig:
        mem["files"][path] = (sig, now)
        since = now
    else:
        since = old[1]
    return now - since >= settle or 0 <= now - st.st_mtime >= settle


def status(s: studies.Study, k: Optional[int] = None, collect: bool = True, save: bool = True,
           snapshot: bool = False) -> Dict[str, Any]:
    """Each run of the round: done (a result found, fully written), failed (a marker, or its command failed),
    submitted, or missing (the round timed out). The proposals in the history marked. The /api shape
    (tests/fixtures/sweeps/launcher_status.json).
    B1: when the round has ended (end_round: every run's process ended, every result in, the time limit, the queue
    check, Stop now) its merge runs once and the round's table (collected_<table>.csv, the whole table) and its report
    are written - with `collect`; a round still running is only looked at. snapshot (B2, *Merge now*): the table and
    the report written now from what is there (the report says partial until the round has ended)."""
    r = get_round(s, k)
    rdir = round_dir(s, r)
    key = os.path.abspath(rdir)
    rec = night.settle(s, r, rdir, _read_record(rdir))             # U1: its runner is gone - the round is stopped
    codes = rec.get("exit_codes") or {}
    times = {**(rec.get("times") or {}), **(night.times(rdir) if rec and not rec.get("finished") else {}), **_TIMES.get(key, {})}
    live_codes = {k2: x.get("code") for k2, x in night.read(rdir)["runs"].items()} if rec and not rec.get("finished") else {}
    timeout = round_timeout(s)
    # past the round's time limit: what has not come back is missing (a farm's submit has returned long before - C3)
    late = bool(timeout and rec.get("started") and time.time() - rec["started"] > timeout)
    fin = float(rec.get("finished") or 0.0)
    farm = farm_settings(s)
    gone = _poll_gone(s, r, rdir, rec, farm) if fin else set()     # C4: before the results are read (no race)
    # C1 / C2 / C7 / Stop now: the round's command ended and nothing more will come for a run with no result
    # (a record written before C1 has no run_as: the study's own setting then)
    wrapper = rec.get("run_as") == "wrapper" if "run_as" in rec or not rec else (
        s.launcher.run_as == "wrapper" and not s.launcher.local_workers and rec.get("mode") == "round")
    queued = farm["returns"] == "queued"
    stopped = bool(rec.get("stopped_at")) or bool(_STOPS.get(key) and _STOPS[key].is_set())
    closed = bool(fin and (stopped or rec.get("merge_error")))
    ended = rec.get("ended") if isinstance(rec.get("ended"), dict) else None
    by_time: set = set()                         # the runs only the time limit ended
    tables = {t.id: t for t in s.tables}
    in_dir = matched_mode(s)
    mby = merge_settings(s)["by"]
    comp = complete_settings(s)
    now = time.time()
    # every command returned and that ended its runs (or nothing of the app's runs: no record; or the round has ended):
    # what is there is whole
    # (one command per table that is not a wrapper - a launcher that hands the runs on - ends no run by its return)
    procs_ended = bool(fin) and not queued and (rec.get("mode") == "run" or wrapper)
    every_ended = procs_ended or not rec or ended is not None

    def marker(rid: str, table: str) -> bool:
        return bool(comp["done_glob"]) and bool(glob.glob(os.path.join(s.folder, ph.render(
            comp["done_glob"], {"run_id": rid, "table": table}, "raw", "status.done_glob"))))
    tab_of = {p.run_id: p.table for p in r.proposals}
    in_table = {p.run_id for p in r.proposals if p.state == "done"}         # as the study has it, before this look

    def ready(path: str, rid: Optional[str]) -> bool:
        """B1: the file is fully written - its run's process has ended, its marker is there, or it has settled."""
        if night.cut_off(rec, rid, path):
            return False
        if every_ended or (rid is not None and not queued and rid in codes) or (rid is not None and marker(rid, tab_of.get(rid, ""))):
            return True
        if comp["done_glob"] and rid is not None:
            return False                         # the study says when a result is whole: its marker
        return _settled(key, rec.get("started"), path, comp["settle"], now)
    fresh = _fresh(s, rec) if rec or not only_written(s, r) else _since_written(r)
    choice = "by_number" if r.round in round_choice(s, "by_number") else ""
    rows = pd.DataFrame(columns=["__run", "__file"])
    far = pd.DataFrame(columns=["__run", "__file", "__state"])
    said: Dict[str, Any] = {}
    src: Dict[str, str] = {}
    lost: Dict[str, pd.DataFrame] = {}
    dup = 0
    skipped: Dict[str, Any] = {"rows": 0, "where": []}
    by_number = 0
    bad_runs: Dict[str, str] = {}                # RB-1: run_id -> why its result file is no result (the run failed)
    if in_dir:                                   # EV3: the results folder, each row given to its run
        got = _dir_results(s, r, rdir, ready, fresh)
        rows, src, lost, far, dup, skipped, by_number, bad_runs, said = (
            got.rows, got.src, got.lost, got.far, got.dup, got.skipped, got.by_number, got.bad, got.said)
    in_rows = set(rows["__run"].unique()) if len(rows) else set()
    far_runs = dict(zip(far["__run"], far["__state"])) if len(far) else {}
    # B1: the user's merge program (or the wrapper's file) has not made the round's table yet - a run's result is seen
    # in the results folder by its name (that tells when the round has ended; its rows come from the merged table)
    raw: set = set()
    raw_how = ""                                 # how the results were seen: by their names, or by their count
    if in_dir and mby != "app" and not ended:
        for d, props in _by_results_dir(s, r).items():
            # only this round's files: a results folder every round shares holds the earlier rounds' too
            files = [f for f in _result_files(s, d) if not f.endswith(".tmp")
                     and (fresh(f) if "before" in rec else _mtime(f) >= float(rec.get("started") or 0))]
            owner = _name_owner(s, r, props, files)
            owner.update({f: rid for f, rid in _index_owner(props, files, d).items() if f not in owner})
            mine = {rid for f, rid in owner.items() if ready(f, rid)}
            if len(mine) < len(props) and sum(1 for f in files if ready(f, owner.get(f))) >= len(props):
                # the names say nothing (or not enough): as many whole result files as runs - the folder's runs are in
                mine = {p.run_id for p in props}
                raw_how = "count"
            raw |= mine
        raw_how = raw_how or "names"
    # results by table: one listing per table, not one glob per run (thousands of runs in a folder)
    hits_of: Dict[str, List[str]] = {}
    for tid in ({p.table for p in r.proposals} if not in_dir else ()):
        ids = {p.run_id for p in r.proposals if p.table == tid}
        n = len(next(iter(ids)))
        for f in glob.glob(_result_glob(s, tid, "*")):
            if f.endswith(".tmp") or not fresh(f):
                continue
            name = os.path.relpath(f, s.folder)
            for i in range(len(name) - n + 1):
                if name[i:i + n] in ids and _matches(s, tid, name[i:i + n], f):
                    if ready(f, name[i:i + n]):
                        hits_of.setdefault(name[i:i + n], []).append(f)
                    break
    # L1: a run whose result was read keeps it when its file has moved aside (the folder emptied before another round, a hand):
    # only sending the run again (its state is not "done" then) puts something else in its place
    kept = _read_before(s, r, rdir, {p.run_id for p in r.proposals if p.state == "done"} - in_rows - set(far_runs) - set(hits_of))
    runs = []
    run_limit = run_settings(s)["timeout"]
    files_of: Dict[str, List[Tuple[studies.Proposal, str]]] = {}
    pending_by_values: List[studies.Proposal] = []
    for p in r.proposals:
        hits = hits_of.get(p.run_id, []) or ([src[p.run_id]] if p.run_id in src else [])
        marked = s.launcher.status.failed_glob and glob.glob(os.path.join(s.folder, ph.render(
            s.launcher.status.failed_glob, {"run_id": p.run_id, "table": p.table}, "raw", "status.failed_glob")))
        # a run's exit code - its own (run mode), else its table's command's (round mode: one command per table)
        code = codes.get(p.run_id, codes.get(p.table) if rec.get("mode") == "round" else None)
        if p.run_id in kept and not hits:
            state, res = "done", None
        elif p.run_id in bad_runs and p.run_id not in in_rows:
            state, res = "failed", None
        elif p.run_id in far_runs and p.run_id not in in_rows:
            state, res = "missing", None                 # it came back, with other inputs than it was sent: not its result
        elif hits or p.run_id in raw:
            if len(hits_of.get(p.run_id, [])) > 1:
                dup += len(hits_of[p.run_id]) - 1
            state, res = "done", (sorted(hits, key=_newest)[-1] if hits else None)
        elif marked or (code is not None and code not in (0, STOPPED)):
            state, res = "failed", None
        elif code == STOPPED:                        # Stop ended it, or never let it start: not a failure of the program's (its word: _say_why)
            state, res = "missing", None
        elif p.state == "pending" and not rec:
            state, res = "pending", None
        else:
            # one command per run (run mode) and that command is done, or the wrapper that ran the round has ended
            # (C1): nothing more will come for it - unless the command only queued it (C2: submit_returns "queued")
            over = bool(fin) and not queued and (
                (rec.get("mode") == "run" and p.run_id in codes and time.time() - fin > max(2.0, ARRIVE_S + 1))
                or (rec.get("mode") == "round" and wrapper))
            over = over or closed or p.run_id in gone or ended is not None      # ended: nothing more is waited for
            if late and not over:
                by_time.add(p.run_id)
            state, res = ("missing" if late or over else "submitted"), None
            pending_by_values.append(p)
        tm = times.get(p.run_id)
        plog = run_log(rdir, p.run_id)
        runs.append({"run_id": p.run_id, "run_index": studies.run_index(p), "table": p.table, "state": state, "result": res and os.path.relpath(res, s.folder).replace(os.sep, "/"),
                     "live": _live(state, code, tm, live_codes.get(p.run_id)), "code": code,
                     "seconds": round((tm[1] or time.time()) - tm[0], 2) if tm and tm[0] else None,
                     "log": os.path.relpath(plog, s.folder).replace(os.sep, "/") if os.path.isfile(plog) else None})
        if p.run_id in far_runs and state == "missing":
            runs[-1]["live"] = far_runs[p.run_id]
        if p.run_id in bad_runs and state == "failed":
            runs[-1].update(reason=bad_runs[p.run_id], why={"code": "bad_file", "said": bad_runs[p.run_id]})
        elif state == "failed" and code == TIMED_OUT and run_limit:
            runs[-1]["reason"] = (f"ran longer than {run_limit:g} s (the run's time limit) and was stopped. Raise the limit in "
                                  "Run > Advanced, or see the run's log for where it hung.")
            runs[-1]["why"] = {"code": "time_limit", "limit_s": run_limit}
        if state == "failed" or (state == "done" and (not in_dir or p.run_id in in_rows or p.run_id in kept)):
            p.state = state                      # (a result seen only by its name waits for the merged table)
        elif state == "missing" and p.run_id in far_runs:
            p.state = "submitted"                # (counted before, when the user's choice about the round was another)
        if state == "done" and not in_dir and res:
            files_of.setdefault(p.table, []).append((p, res))
    # not found by run_id: by the run's input values (a launcher that names its results its own way)
    if pending_by_values and not in_dir and s.launcher.results.format == "csv_row":
        for tid in {p.table for p in pending_by_values}:
            want = [q for q in pending_by_values if q.table == tid]
            files = [f for f in glob.glob(_result_glob(s, tid, "*")) if not f.endswith(".tmp") and fresh(f) and ready(f, None)]
            df = _plain_names(s, read_small_csvs(files, source=True)) if files else pd.DataFrame()
            if df.empty:
                continue
            df["__run"] = match_rows(df, want, {}, 1e-9)
            df, n = _newest_file(df[df["__run"].notna()])
            dup += n
            for rid in set(df["__run"]):
                p = next(q for q in want if q.run_id == rid)
                p.state = "done"
                entry = next(x for x in runs if x["run_id"] == rid)
                entry["state"] = entry["live"] = "done"
            rows = pd.concat([rows, df], ignore_index=True, sort=False)
    if files_of:                                 # the glob's files of the runs done: every row of each (B3)
        for tid, items in files_of.items():
            owner = {f: p.run_id for p, f in items}
            df = _rows_of(s, rdir, list(owner))
            for f, why in (df.attrs.get("bad") or {}).items():       # RB-1: seen by its name, but not a result
                q = next(p for p, g in items if g == f)
                q.state = "failed"
                entry = next(x for x in runs if x["run_id"] == q.run_id)
                entry.update(state="failed", live="failed", result=None, reason=f"{os.path.basename(f)} {why}", why={"code": "bad_file", "said": f"{os.path.basename(f)} {why}"})
            if not df.empty:
                df["__run"] = df["__file"].map(owner)
                rows = pd.concat([rows, df], ignore_index=True, sort=False)
                skipped = _skipped_sum(skipped, df.attrs.get("skipped"))
        j = _judge(s, r, rows.reset_index(drop=True), pd.Series(True, index=range(len(rows))), {})      # found by the run's id
        rows, far, said = j.rows, j.far, j.said
        of = dict(zip(far["__run"], far["__state"])) if len(far) else {}
        for p, x in zip(r.proposals, runs):
            if p.run_id in of and x["state"] == "done":
                p.state = "submitted"
                x.update(state="missing", live=of[p.run_id], result=None)
    timed_out = late and (not fin or any(x["state"] == "missing" for x in runs if x["run_id"] in by_time))
    counts = {k2: sum(1 for x in runs if x["state"] == k2) for k2 in ("submitted", "done", "failed", "missing")}
    finished = counts["submitted"] == 0 and not any(x["state"] == "pending" for x in runs)
    if collect and rec and finished and not ended and (fin or late or stopped):
        # B1: the round has just ended - its merge, once (end_round is idempotent); then read again from what it made
        why = ("stopped" if stopped else "time_limit" if by_time else
               "queue_gone" if any(x["run_id"] in gone for x in runs if x["state"] == "missing") else
               "runs_ended" if procs_ended else "results_in")
        rec = end_round(s, r.round, why, raw_how if why == "results_in" and raw_how else ("rows" if why == "results_in" else ""))
        if mby != "app":                         # the user's program (or the wrapper's file) made the table: read it
            return status(s, k, collect, save, snapshot)
        ended = rec.get("ended")
    _say_why(s, runs, r.proposals, far, rdir, stopped)
    path = os.path.abspath(s.path) if s.path else ""
    if path and ended is None and r.round in LATE.get(path, {}):      # (sent again: its results are looked for anew when it ends)
        LATE[path].pop(r.round)
    if path and ended is not None:
        if any(isinstance(w := x.get("why"), dict) and w.get("code") == "no_file" for x in runs):
            LATE.setdefault(path, {}).setdefault(r.round, float(ended.get("at") or time.time()) - (LOOK_S if ended.get("reason") == "stopped" else 0))      # (a stopped round, or one the app was closed in, says so and can go on: read when it lands, and not waited for)
        elif collect and path in LATE:               # (a look alone says nothing of what the study has)
            LATE[path].pop(r.round, None)
            if not LATE[path]:
                LATE.pop(path, None)
    write = collect and (snapshot or not rec or (ended is not None and (
        float(rec.get("collected_at") or 0) < float(ended["at"])
        # (a result that came after the round had ended: a program the app had started went on without it)
        or bool(len(rows)) and any(x["state"] == "done" and x["run_id"] not in in_table for x in runs) or (str(rec.get("choice") or "") != choice and bool(len(rows) or len(far))))))
    if write:
        if kept:
            rows = pd.concat([*([rows] if len(rows) else []), *kept.values()], ignore_index=True, sort=False)      # (an empty one would make whole numbers of 19 digits floats)
        tbl = {tid: g for tid, g in rows[rows["__run"].isin({x["run_id"] for x in runs if x["state"] == "done"})].groupby(
            rows["__run"].map(tab_of), sort=False)} if len(rows) else {}
        _collect(s, r, rdir, tbl, tables, lost, far, _no_result(runs, rec, far))
    if save and s.path:
        studies.save(s)
    out = {"study": s.name, "round": r.round, "counts": counts, "runs": runs, "duplicates": dup,
           "timed_out": timed_out, "finished": finished}
    if in_dir:
        out["unmatched"] = sum(len(v) for v in lost.values())
    for x in runs:                                 # the live table: a run that ended with no result
        if x["state"] == "missing" and x["live"] not in ("far", "unmatched", "stopped", "not_started"):
            x["live"] = "missing"
    cols: List[str] = []
    for tid in {p.table for p in r.proposals}:
        try:
            cols += list(pd.read_csv(os.path.join(rdir, f"collected_{tid}.csv"), nrows=0).columns)
        except (OSError, ValueError):
            pass
    report = round_report(s, out, rec, cols, ended, skipped)
    if by_number:
        report["rows_by_number"] = by_number             # rows given to their run by the run's number in the file's name
    if said:
        report["match"] = said
    if kept:
        report["kept"] = {"n": len(kept), "where": _where_kept(s, r)}
    odd = [x["run_index"] for x in runs if x.get("note")]
    if odd:                                          # kept, and said: the program ended with an error after writing
        report["exit_with_result"] = {"runs": odd[:NO_RESULT_SHOWN], "count": len(odd)}
    out["round_state"] = "unmatched" if said.get("state") == "unmatched" else "ok"
    moved = _read_mark(_bases(s)["results"]).get("instead_of") if s.path and rec else None
    if moved:
        report["folder"] = moved
    out["report"] = report
    if write and rec:
        atomic_write(os.path.join(rdir, REPORT_JSON), json.dumps(out["report"]))
        if ended is not None and not snapshot:
            with _RECORD_LOCK:
                now_rec = _read_record(rdir)
                now_rec["collected_at"] = time.time()
                now_rec["choice"] = choice
                _write_record(rdir, now_rec)
    return out


def _read_before(s: studies.Study, r: studies.Round, rdir: str, want: Set[str]) -> Dict[str, pd.DataFrame]:
    """The rows the round's own table has of these runs' results: run_id -> its rows, as `_collect` takes them."""
    out: Dict[str, pd.DataFrame] = {}
    for tid in dict.fromkeys(p.table for p in r.proposals if p.run_id in want):
        try:
            df = pd.read_csv(os.path.join(rdir, f"collected_{tid}.csv"), dtype={"run_id": str}, low_memory=False)
        except (OSError, ValueError):
            continue
        if "run_id" not in df.columns or "state" not in df.columns:
            continue
        # (the app's word of a run without a result; a program's own `state` is any other)
        df = df[df["run_id"].isin(want) & ~df["state"].isin(["failed", "not_run", "foreign", "far", "unmatched"])]
        for rid, g in df.groupby("run_id", sort=False):
            out[str(rid)] = g.drop(columns=[c for c in ("run_id", "round", "state", "matched") if c in g.columns]).assign(__run=str(rid))
    return out


def _where_kept(s: studies.Study, r: studies.Round) -> str:
    """The `old_<date-time>` folders beside the round's results folder that hold files moved aside, from the study's folder; "": none."""
    top = {os.path.dirname(os.path.abspath(read_dir(s, t.id, r.round))) for t in s.tables}
    return ", ".join(_rel(s, d) for x in sorted(top) for d in sorted(glob.glob(os.path.join(glob.escape(x), "old_*"))) if os.path.isdir(d) and any(fs for _d, _s, fs in os.walk(d)))


# why a run has no result: every code the page has words for (frontend i18n rxWhy_*)
RUN_WHY = ("bad_file", "exit", "far", "marker", "no_file", "not_back", "not_started", "stopped", "time_limit", "unmatched")


def _say_why(s: studies.Study, runs: List[Dict[str, Any]], props: Sequence[studies.Proposal], far: pd.DataFrame, rdir: str, halted: bool = False) -> None:
    """C3: a run without a result says why, short - `why` {code, ...} for the page, `reason` in words - with the values it
    was sent; one that ended with an error and still wrote a good result carries a `note`."""
    logs = 0
    got = set(night.read(rdir)["runs"])
    began = got if got & {p.run_id for p in props} or os.path.isfile(os.path.join(rdir, night.JOURNAL)) else None      # (None: not kept - a farm, a round of before)
    first = far.drop_duplicates("__run").set_index("__run") if len(far) else far
    for p, x in zip(props, runs):
        code = x["code"]
        if x["state"] == "done":
            if code not in (None, 0):
                x["note"] = {"code": "exit_with_result", "exit": code}
            continue
        if x["state"] not in ("failed", "missing"):
            continue
        x["values"] = dict(p.values)
        if x.get("why"):
            continue
        if x["live"] in ("far", "unmatched"):
            c = first.at[p.run_id, "__col"] if p.run_id in first.index else None
            sent, back = (p.values.get(c), _plain(first.at[p.run_id, f"{c}_returned"])) if isinstance(c, str) else (None, None)
            x["why"] = {"code": x["live"], **({"column": c, "sent": sent, "back": back} if sent is not None else {})}
            x["reason"] = (f"it came back with {c} = {back}, and was sent {sent}." if sent is not None else
                           "most rows of the round came back with other inputs than their runs were sent.")
        elif (code == STOPPED or code is None and halted) and began is not None and p.run_id not in began:
            x["why"], x["reason"], x["live"] = {"code": "not_started"}, "the round was stopped before this run started.", "not_started"
        elif code == STOPPED or code is None and halted and began is not None and p.run_id in began:
            x["why"], x["reason"], x["live"] = {"code": "stopped"}, "stopped before it ended.", "stopped"
        elif code not in (None, 0):
            said = _last_said(run_log(rdir, p.run_id)) if logs < NO_RESULT_SHOWN else ""
            logs += 1
            unread = logs > NO_RESULT_SHOWN          # (its log is not read: what it said is not known, which is not "nothing")
            x["why"] = {"code": "exit", "exit": code, "said": said}
            x["reason"] = said or f"the program ended with exit code {code}{'' if unread else ' and printed nothing'}."
        elif x["state"] == "failed":
            x["why"], x["reason"] = {"code": "marker"}, "the run's failure file is there."
        elif code == 0:
            x["why"], x["reason"] = {"code": "no_file"}, "the program ended, and no result file of this run was found."
        else:
            x["why"], x["reason"] = {"code": "not_back"}, "no result came back."


def _last_said(path: str) -> str:
    """The last line a run printed (its log's end), short."""
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 4096))
            lines = [x.strip() for x in f.read().decode("utf-8", errors="replace").splitlines()]
    except OSError:
        return ""
    said = [x for x in lines if x and not x.startswith("$ ")]
    return said[-1][:200] if said else ""


def _no_result(runs: List[Dict[str, Any]], rec: Dict[str, Any], far: pd.DataFrame) -> Dict[str, str]:
    """The sent runs with no result, for the kept table: run_id -> failed | not_run (stopped, or never started). Not a run
    still awaited, nor one whose own rows are in the table as far."""
    back = set(far["__run"]) if len(far) else set()
    halted = bool(rec.get("stopped_at"))
    out = {}
    for x in runs:
        if x["state"] in ("failed", "missing") and x["run_id"] not in back:
            never = x["code"] == STOPPED or (x["code"] is None and halted)
            out[x["run_id"]] = "not_run" if never and x["live"] != "timed_out" else "failed"
    return out


def _since_written(r: studies.Round) -> Callable[[str], bool]:
    """Of a round nobody sent from here: a result is the user's own program's when it was made since the round was written - a file that was there
    before it, of the same number or the same inputs, is an earlier run's. (A clock that is behind: its runs are sent, and nothing is lost.)"""
    try:
        at = datetime.datetime.fromisoformat(r.date).timestamp()
    except (TypeError, ValueError):
        return lambda f: True

    def new(f: str) -> bool:
        try:
            return os.stat(f).st_mtime >= at - 2
        except OSError:
            return False
    return new


def _fresh(s: studies.Study, rec: Dict[str, Any]) -> Callable[[str], bool]:
    """B1: whether a result file was written since the round was sent: it was not there then, or it has changed (its size
    or time - `before` of the round's record). By what was there and not by the clock: a file system that keeps times to
    two seconds, or a server whose clock is behind, would lose good files. A round sent before this was kept: every file."""
    old = rec.get("before")
    # one folder for every round: a file written since a later round was sent is that round's - never this one's, read again (its values
    # taken for the earlier run's, its rows for "rows of no run")
    later = [] if per_round(s) or not rec.get("started") else [
        x["before"] for r in s.history if isinstance((x := _read_record(round_dir(s, r))).get("before"), dict) and float(x.get("started") or 0) > float(rec["started"])]

    def new(f: str) -> bool:
        if later:
            try:
                now = _stat(f)
            except OSError:
                return False
            if any(list(b.get(_rel(s, f)) or []) != now for b in later):
                return False
        if not isinstance(old, dict) or not old:
            return True
        was = old.get(_rel(s, f))
        if was is None:
            return True
        try:
            return list(was) != _stat(f)
        except OSError:
            return False
    return new


def _rel(s: studies.Study, f: str) -> str:
    """A file's place as the study's records keep it: from the study's folder (they move together)."""
    try:
        return os.path.relpath(f, s.folder).replace(os.sep, "/")
    except ValueError:                               # another drive
        return os.path.abspath(f)


def _there_before(s: studies.Study, r: studies.Round, rdir: str, again: Optional[set] = None) -> Dict[str, List[int]]:
    """The result files there now, as the round is sent: not its results (_fresh). again (runs sent again): the files the
    other runs' results are in stay the round's."""
    files: List[str] = []
    keep: set = set()
    if matched_mode(s):
        for d, props in _by_results_dir(s, r).items():
            files += _sources(s, r.round, d, list(dict.fromkeys(q.table for q in props)))
            if merge_settings(s)["by"] != "app":     # its table is read from the merged file, its end seen in the folder
                files += _result_files(s, d)
        if again is not None and files:
            got = _dir_results(s, r, rdir, None, _fresh(s, _read_record(rdir)))
            # (one that cannot be read is its run's too: sent again without it, that run "wrote no result file")
            keep = {_fkey(f) for rid, f in [*got.src.items(), *got.bad_src.items()] if rid not in again}
    else:
        for tid in dict.fromkeys(p.table for p in r.proposals):
            hits = [f for f in glob.glob(_result_glob(s, tid, "*")) if os.path.isfile(f)]
            files += hits if again is None else [f for f in hits if any(i in f for i in again)]
    out = {}
    for f in files:
        if _fkey(f) not in keep:
            try:
                out[_rel(s, f)] = _stat(f)
            except OSError:
                continue
    return out


def _skipped_sum(a: Dict[str, Any], b: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    from svcore.sweep.io import skipped_merge
    return skipped_merge([a, b])


def _mtime(f: str) -> float:
    try:
        return os.path.getmtime(f)
    except OSError:
        return 0.0


def _newest(f: str) -> Tuple[float, str]:
    try:
        return os.path.getmtime(f), f
    except OSError:
        return 0.0, f


def _by_results_dir(s: studies.Study, r: studies.Round) -> Dict[str, List[studies.Proposal]]:
    """The round's runs by the results folder they write to (the folder found once per table)."""
    dirs = {tb: read_dir(s, tb, r.round) for tb in dict.fromkeys(q.table for q in r.proposals)}
    out: Dict[str, List[studies.Proposal]] = {}
    for q in r.proposals:
        out.setdefault(dirs[q.table], []).append(q)
    return out


def end_round(s: studies.Study, k: Optional[int], reason: str, detail: str = "") -> Dict[str, Any]:
    """B1: the round has ended (`reason`, one of END_REASONS) - the user's merge program (by command) runs now, ONCE:
    a second call, from the pool's end and from a status look at the same moment, does nothing. The record says why
    and when (`ended`); the next status with collect writes the round's table and its report. A merge that fails is
    said in the record (C7: `merge_error`) - the round has ended all the same. detail (results_in): how the results were
    seen - `rows` (matched to their runs), `names` (a run's id or number in its file's name), `count` (as many whole
    result files as runs). Returns the record."""
    r = get_round(s, k)
    rdir = round_dir(s, r)
    with _round_lock(rdir):
        rec = _read_record(rdir)
        if not rec or rec.get("ended"):
            return rec
        err = ""
        # a record from before B1 (no `ends`) had its merge run when its commands returned
        if rec.get("ends") and merge_settings(s)["by"] == "command":
            try:
                run_merge(s, r.round)
            except (ValueError, OSError) as e:
                err = str(e)
                _note(rdir, err)
        with _RECORD_LOCK:
            rec = _read_record(rdir)
            rec["ended"] = {"reason": reason if reason in END_REASONS else "runs_ended", "at": time.time(),
                            **({"detail": detail} if detail else {})}
            if err:
                rec["merge_error"] = err
            _write_record(rdir, rec)
        _note(rdir, f"round {r.round} ended ({rec['ended']['reason']})" + ("" if err else
                    " - merged" if merge_settings(s)["by"] == "command" and rec.get("ends") else ""))
    return rec


def _collect(s: studies.Study, r: studies.Round, rdir: str, rows: Dict[str, pd.DataFrame], tables: Dict[str, studies.TableSpec],
             lost: Optional[Dict[str, pd.DataFrame]] = None, far: Optional[pd.DataFrame] = None,
             none: Optional[Dict[str, str]] = None) -> None:
    """The round's results, one CSV per table - the kept table: the runs' inputs as sent, their outputs, `run_id`,
    `round`, `state`; `<name>_returned` where an input came back a little different. EV3 / B3: a run may answer with
    several rows (each one a row here, in its file's order; the runs in the round's order). `rows`: table -> the rows that
    count (`done`), with their run in `__run`; `far`: rows whose inputs are not their run's (`__state` far / unmatched);
    `none`: run_id -> failed / not_run, a run with no result: a row with its outputs empty; `lost`: rows that match no run
    (`foreign`, `matched` = 0, their inputs as the file gives them) - then every row says `matched`. Column by column
    (no Python step per row); one atomic write per table."""
    import numpy as np
    lost, none = lost or {}, none or {}
    for tid in dict.fromkeys(p.table for p in r.proposals):
        props = [p for p in r.proposals if p.table == tid]
        order = {p.run_id: i for i, p in enumerate(props)}
        parts = [rows.get(tid, pd.DataFrame(columns=["__run"])).assign(__state="done")]
        if far is not None and len(far):
            parts.append(far[far["__run"].isin(list(order))])
        # here every row has its run (`__run`) and a run's rows are in their file's order: Monte Carlo `inside` - a
        # run's rows are its samples, numbered 1..n in the seed column when the program wrote none (every way a row
        # was matched comes through here; a study without the block: unchanged)
        parts = [montecarlo.label_samples(p.reset_index(drop=True), montecarlo.settings(s), by="__run") for p in parts if len(p)]
        gone = [(rid, st) for rid, st in none.items() if rid in order]
        if gone:
            parts.append(pd.DataFrame(gone, columns=["__run", "__state"]))
        if not parts and not len(lost.get(tid, ())):
            continue
        fr = pd.concat(parts, ignore_index=True, sort=False) if parts else pd.DataFrame(columns=["__run", "__state"])
        if len(fr):
            fr = fr.iloc[np.argsort(fr["__run"].map(order).to_numpy(dtype=float), kind="stable")].reset_index(drop=True)
        # the inputs are the run's own (as proposed); a result that echoes them under other names (Kp for P_gain)
        # must not add a second copy of the column
        # MS-1: only an input's two names - an output renamed in the study (energy -> E) is the result's own column
        sent = {c for p in props for c in p.values}
        echo_names = {n for own, name in tables[tid].rename.items() if own in sent or name in sent for n in (own, name)} \
            if tid in tables else set()
        echo = sent | echo_names
        pos = fr["__run"].map(order).to_numpy(dtype=np.int64) if len(fr) else np.zeros(0, dtype=np.int64)
        inputs = pd.DataFrame.from_records([p.values for p in props]).iloc[pos].reset_index(drop=True) if props else pd.DataFrame()
        out = pd.concat([_own_columns(fr, echo, fr["__run"]), inputs], axis=1)
        out = out.loc[:, ~out.columns.duplicated()]
        if tid in tables:                            # no run gave a result: the outputs are there, empty
            back = {c: o for o, c in tables[tid].rename.items()}
            if not (set(out.columns) - set(inputs.columns)):      # (what the goal and the limits read too: "no column named energy" of a round stopped at once)
                for c in dict.fromkeys([*(c for c, role in (tables[tid].roles or {}).items() if role == "output"), *(back.get(c, c) for c in _asked_names(tables[tid]))]):
                    if c not in out.columns:
                        out[c] = np.nan
        out["run_id"] = fr["__run"].to_numpy()
        out["round"] = r.round
        # (a program's own `state` stays in the rows of its results; the app's words are never its values)
        out["state"] = out["state"].where(out["state"].notna() & (fr["__state"] == "done"), fr["__state"]) if "state" in out.columns else fr["__state"]
        if len(lost.get(tid, ())):
            out["matched"] = 1
            more = _own_columns(lost[tid].reset_index(drop=True), set(), None)
            more["run_id"] = ""
            more["round"] = r.round
            more["state"] = "foreign"
            more["matched"] = 0
            out = pd.concat([out, more], ignore_index=True, sort=False)
        path = os.path.join(rdir, f"collected_{tid}.csv")
        with atomic_path(path) as tmp:
            out.to_csv(tmp, index=False, lineterminator="\n")
        try:
            whole_table(s, tid)
        except Exception:   # noqa: BLE001 - the round's own file is what counts; the whole table is made again on open
            pass


def _asked_names(t: studies.TableSpec) -> List[str]:
    """The columns the goal and the limits read, by the study's names."""
    from svcore import formula
    out: List[str] = []
    for e in [t.objective.expr, *t.constraints]:
        try:
            out += formula.row_names(str(e or ""))
        except formula.FormulaError:
            continue
    return [c for c in dict.fromkeys(out) if c]


def _own_columns(df: pd.DataFrame, echo: set, mine: Optional[pd.Series]) -> pd.DataFrame:
    """_own for a whole table: a result's own columns - not the inputs it echoes, not `round`, not the reading's own
    (`__file`, `__run`); a `run_id` of the program's own kept as `program_run_id` (not where it is the study's)."""
    keep = [c for c in df.columns if c not in echo and c not in ("round", "run_id", "__file", "__run", "__state", "__col")]
    out = df[keep].reset_index(drop=True).copy()
    if "run_id" in df.columns:
        rid = df["run_id"].reset_index(drop=True)
        txt = rid.astype(str)
        own = rid.notna() & (txt != "")
        if mine is not None:
            own &= txt != mine.reset_index(drop=True).astype(str)
        if own.any():
            out["program_run_id"] = rid.where(own)
    # the kept table's `state` says how the run went: a program's own column of that name must not be read as it
    return out.rename(columns={"state": "program_state"})


_ROUND_DIR = re.compile(r"(?:^|[\\/])round_(\d+)(?:[\\/]|$)")


def round_of_path(path: str) -> Optional[int]:
    """The round a file belongs to, from its folder (`.../round_3/collected_A.csv` -> 3): older rounds' files have no
    `round` column."""
    m = _ROUND_DIR.search(os.path.dirname(os.path.abspath(path)) + os.sep)
    return int(m.group(1)) if m else None


def whole_path(s: studies.Study, tid: str) -> str:
    """EV0f: the one table of a system, every round in it - beside the round folders (`next/collected_<table>.csv`)."""
    base = os.path.dirname(s.next.folder.replace("\\", "/"))       # "next/round_{{round}}" -> "next"
    return os.path.abspath(os.path.join(s.folder, base or ".", f"collected_{tid}.csv"))


_WHOLE_LOCK = threading.RLock()


class _Changed(Exception):
    """The study's table is not what its list of parts says any more."""


def whole_table(s: studies.Study, tid: str) -> str:
    """`_whole_table`, one reader at a time: the page's poll and the loop's own thread both added a round's rows to it, and its runs counted twice."""
    with _WHOLE_LOCK:
        return _whole_table(s, tid)


def _whole_table(s: studies.Study, tid: str) -> str:
    """EV0f (owner, 2026-12-12: "rounds are not tables of their own"): a system's files (its `paths`: every round's
    collected file, the seed table ...) as ONE table with a `round` column - a file without the column gets its round
    from its folder (`round_<k>`), else none. The study reads the same files; this is the table the Sweeps area opens
    and a user opens alone later. Returns its path: a table of one file and no rounds is that file (nothing written);
    with rounds, `next/collected_<table>.csv` beside the round folders; several files and no rounds, a copy in the
    app's folder (an example's folder is never written to)."""
    from svcore.sweep.io import read_any
    t = next((x for x in s.tables if x.id == tid), None)
    if t is None:
        raise LauncherError(f"The study has no table '{tid}'. Its tables: {', '.join(x.id for x in s.tables)}.")
    out = whole_path(s, tid)
    files = [f for f in s.table_files(t) if os.path.abspath(f) != out]
    if not files:
        raise LauncherError(f"Table '{t.name or tid}' has no files yet (paths: {', '.join(t.paths) or 'none'}). Run a round first.")
    rounds = [round_of_path(f) for f in files]
    from svcore import ready_tables
    ready = {r.path: r for r in ready_tables.of_table(s, t) if r.joins and r.path not in files} if any(k is not None for k in rounds) else {}
    files, rounds = [*ready, *files], [*[None] * len(ready), *rounds]             # L6: older than round 1
    if len(files) == 1 and rounds[0] is None:
        return os.path.abspath(files[0])
    if all(k is None for k in rounds):
        import hashlib
        key = hashlib.sha1(os.path.abspath(s.path or s.folder).encode("utf-8")).hexdigest()[:10]
        out = os.path.join(os.path.expanduser("~"), ".signalviewer", "study_tables", key, f"collected_{tid}.csv")
    # B3: the rounds in their order (round_10 after round_9, not after round_1); the files of no round first
    order = sorted(range(len(files)), key=lambda i: (rounds[i] is not None, rounds[i] or 0))
    files, rounds = [files[i] for i in order], [rounds[i] for i in order]
    stats = [_stat(f) for f in files]
    os.makedirs(os.path.dirname(out), exist_ok=True)
    side = _parts_path(out)
    plan = table_plan(s, t)
    if ready:
        plan["ready"] = [r.entry for r in ready.values()]
    index = {p.run_id: i for r in s.history for p in r.proposals if p.table == tid and (i := studies.run_index(p)) is not None}
    held = _read_parts(side, out)
    held = held if held and held.get("plan") == plan else None       # K: a column added, renamed, moved, a value given since
    n = len(held["files"]) if held else 0
    if held and n <= len(files) and held["files"] == [[f, *st] for f, st in zip(files[:n], stats[:n])]:
        # B3: only new files since the last time (the files it holds unchanged: their size and modification time) -
        # their rows appended (the old rows copied as bytes, not read); a new file with a column the table lacks: rebuilt
        if n == len(files):
            return out
        new = [_round_part(read_any(f), k, plan, index) for f, k in zip(files[n:], rounds[n:])]
        if all(set(map(str, d.columns)) <= set(held["columns"]) for d in new):
            try:
                with atomic_path(out) as tmp:
                    shutil.copyfile(out, tmp)
                    if os.path.getsize(tmp) != held["table"][0]:
                        raise _Changed()
                    with open(tmp, "a", encoding="utf-8", newline="") as fh:
                        for d in new:
                            d.reindex(columns=held["columns"]).to_csv(fh, header=False, index=False, lineterminator="\n")
                _write_parts(side, out, files, stats, held["columns"], plan)
                return out
            except _Changed:                                       # another program wrote it since it was looked at: made again whole
                pass
    own = [_round_part(read_any(f), k, plan, index) for f, k in zip(files, rounds) if f not in ready]
    known = [*plan["inputs"], *plan["outputs"], *(str(c) for d in own for c in d.columns)]
    parts = [ready_tables.rows_of(ready[f], s.folder, known, known) for f in files if f in ready] + own
    df = _in_order(pd.concat(_same_names(parts), ignore_index=True, sort=False), plan)
    with atomic_path(out) as tmp:
        df.to_csv(tmp, index=False, lineterminator="\n")
    _write_parts(side, out, files, stats, [str(c) for c in df.columns], plan)
    return out


def table_plan(s: studies.Study, t: studies.TableSpec) -> Dict[str, Any]:
    """Rule K: what the final table's columns are now, by the study's names - `inputs` and `outputs` in the user's order,
    `gone` (inputs earlier rounds were given and the study no longer names), `rename` (the files' name -> the study's) and
    `fill` (the value an input added later had before)."""
    from dataclasses import replace

    from svcore import study_edit
    from svcore.sweeps_common import table_fill
    try:
        cols = study_edit.columns(studies.to_dict(replace(s, tables=[t], history=[])))
    except (ValueError, KeyError, TypeError, AttributeError):        # a study half written: the names it gives its columns
        cols = [{"name": n, "role": "output" if r == "output" else "hold", "text": ""} for n, r in t.roles.items()]
    inputs = [c["name"] for c in cols if c["role"] not in ("output", "ignore")] + [c for c, r in t.roles.items() if r in ("local", "mc_seed")]
    sent = dict.fromkeys(t.rename.get(c, c) for r in s.history for p in r.proposals if p.table == t.id for c in p.values)
    return {"inputs": list(dict.fromkeys(inputs)), "outputs": [c["name"] for c in cols if c["role"] == "output"],
            "gone": [c for c in sent if c not in inputs], "rename": dict(t.rename), "fill": table_fill(t),
            # an input with values that no round has yet: there, and empty until its value then is given
            "new": [c["name"] for c in cols if s.history and c["text"] and c["role"] not in ("output", "ignore") and c["name"] not in sent]}


def _in_order(df: pd.DataFrame, plan: Dict[str, Any]) -> pd.DataFrame:
    """K1: round, the run's number, state, the inputs, the outputs, the inputs no longer varied, what else the program
    wrote, then the app's own - the same after every round. A table of no rounds keeps its own order."""
    if "state" not in df.columns or "round" not in df.columns:
        return df
    for c in plan["new"]:
        if c not in df.columns:
            df[c] = pd.Series(index=df.index, dtype=float)
    own = [c for c in df.columns if str(c).endswith("_returned") and str(c)[:-len("_returned")] in df.columns] \
        + ["program_run_id", "program_run_index", "program_state", "run_id", "matched", "_source"]
    first = ["round", "run_index", "state", *plan["inputs"], *plan["outputs"], *plan["gone"]]
    head = [c for c in dict.fromkeys(first) if c in df.columns]
    tail = [c for c in dict.fromkeys(own) if c in df.columns and c not in head]
    return df[head + [c for c in df.columns if c not in head and c not in tail] + tail]


def _study_names(df: pd.DataFrame, rename: Dict[str, str]) -> pd.DataFrame:
    """K2: a round's columns by the study's names (`<name>_returned` too); a column there under both names is one."""
    names = {**{f"{o}_returned": f"{c}_returned" for o, c in rename.items()}, **rename}
    to = [names.get(str(c), str(c)) for c in df.columns]
    if to == list(df.columns):
        return df
    cols: Dict[str, pd.Series] = {}
    for i, c in enumerate(to):
        v = df.iloc[:, i]
        cols[c] = cols[c].where(cols[c].notna(), v) if c in cols else v
    return pd.DataFrame(cols, index=df.index)


def _round_part(df: pd.DataFrame, k: Optional[int], plan: Dict[str, Any], index: Dict[str, int]) -> pd.DataFrame:
    """One file's rows as the whole table holds them: the study's names, its round, its runs' numbers (index), each row's
    state (a file of before has none), and the value an input added later had in these runs (`fill`; not in a row of no
    run: its inputs are its own)."""
    df = _study_names(df, plan["rename"])
    fill = plan["fill"]
    if index and k is not None and "run_id" in df.columns:
        if "run_index" in df.columns:                # the program's own count of its runs
            df = df.rename(columns={"run_index": "program_run_index"})
        df["run_index"] = df["run_id"].astype(str).map(index).astype("Int64")
    if "round" not in df.columns:
        df["round"] = k if k is not None else pd.NA
    foreign = pd.to_numeric(df["matched"], errors="coerce") == 0 if "matched" in df.columns else pd.Series(False, index=df.index)
    if k is not None and "state" not in df.columns:
        df["state"] = "done"
        df.loc[foreign, "state"] = "foreign"
    for c, v in (fill or {}).items():
        if c not in df.columns:
            df[c] = pd.Series(v, index=df.index).where(~foreign)
        else:
            df[c] = df[c].where(df[c].notna() | foreign, v)
    return df


def _same_names(parts: List[pd.DataFrame]) -> List[pd.DataFrame]:
    """Rounds whose files name a column the same but for case (`Miss`, then `miss`): one column, by the first name - not
    where one file has both."""
    first: Dict[str, str] = {}
    out = []
    for d in parts:
        low = [str(c).lower() for c in d.columns]
        names = {c: first.setdefault(x, str(c)) for c, x in zip(d.columns, low) if low.count(x) == 1}
        out.append(d.rename(columns={c: n for c, n in names.items() if c != n and n not in d.columns}))
    return out


def _stat(f: str) -> List[int]:
    st = os.stat(f)
    return [int(st.st_size), int(st.st_mtime_ns)]


def _parts_path(out: str) -> str:
    d, name = os.path.split(out)
    return os.path.join(d, f".{name}.parts.json")


def _read_parts(side: str, out: str) -> Optional[Dict[str, Any]]:
    """B3: what the whole table holds (its files with their size and modification time, its columns) - None when the
    table itself has changed since (written by someone else, or gone): then it is made again."""
    try:
        with open(side, encoding="utf-8") as fh:
            held = json.load(fh)
        return held if held.get("table") == _stat(out) else None
    except (OSError, ValueError, AttributeError):
        return None


def _write_parts(side: str, out: str, files: Sequence[str], stats: Sequence[List[int]], columns: Sequence[str],
                 plan: Dict[str, Any]) -> None:
    atomic_write(side, json.dumps({"files": [[f, *st] for f, st in zip(files, stats)], "columns": list(columns), "plan": plan,
                                   "table": _stat(out)}))


def wait(s: studies.Study, k: Optional[int] = None, timeout: Optional[float] = None, poll: float = 0.5,
         on_poll: Optional[Callable[[Dict[str, Any]], None]] = None) -> Tuple[int, Dict[str, Any]]:
    """Until every run of the round is done or failed: 0 all done, 4 some failed, 5 timed out. The time limit is
    `timeout`, else the round's (`status.timeout_s`); a round with neither ends when its runs end, are stopped (Stop
    now), leave the farm's queue (C4) or the merge fails (C7)."""
    t0 = time.time()
    limit = timeout if timeout is not None else s.launcher.status.timeout_s
    while True:
        st = status(s, k)
        if on_poll:
            on_poll(st)
        if st["timed_out"]:
            return 5, st
        if st["finished"] and not running(s, k):
            st = status(s, k)
            return (4 if st["counts"]["failed"] or st["counts"]["missing"] else 0), st
        if limit and time.time() - t0 > limit:
            return 5, st
        time.sleep(poll)
