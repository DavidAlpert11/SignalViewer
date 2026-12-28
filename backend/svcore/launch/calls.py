"""What to run (2): each run's command, its placeholders, its parameters file or its line in the numbers' file, the program itself -
and what is wrong with them before anything is started (`commands_of`, `one_place`)."""
from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import shutil
from typing import Any, Dict, List, Optional, Sequence, Tuple

from svcore import montecarlo
from svcore import placeholders as ph
from svcore import study as studies
from svcore.atomic import atomic_write
from svcore.launch import basics, places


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
                raise basics.LauncherError(f"The parameters template {path} could not be read ({e}).") from None
    raise basics.LauncherError("The launcher block has no params_template: take one real parameters file of your launcher, "
                        "replace its values with {{column}} placeholders and set it as the template.")


def _sim_exe(s: studies.Study, table: studies.TableSpec) -> str:
    exe = table.sim_exe or s.launcher.sim_exe
    return exe if not exe or os.path.isabs(exe) else os.path.join(s.folder, exe)


def _base_values(s: studies.Study, rdir: str, k: int, table: str, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    # a demo study's settings are placeholders too ({{sleep_ms}}, {{noise}}, {{seed}}: W18)
    demo = {"sleep_ms": int(s.demo.sleep_ms), "noise": float(s.demo.noise), "seed": int(s.demo.seed)} if s.demo else {}
    # MC: what every run of the round shares - {{mc_count}}; inside, {{seed}} the base seed (wins over a demo's seed)
    mc = montecarlo.placeholders(montecarlo.settings(s), None)
    return {"round_dir": rdir, "study_dir": s.folder, "round": k, "table": table, "results_dir": places.results_dir(s, table, k),
            "envelope": os.path.join(rdir, basics.ENVELOPE_JSON), **demo, **mc, **(extra or {})}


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
             "results_file": places.results_file(s, p.table, p.run_id, r.round), "run_index": studies.run_index(p),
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
    return vals, {"study_cli": basics.study_cli(), "param_pairs": pairs}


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


def ready_to_send(s: studies.Study) -> studies.Study:
    """What every round passes before it is made: its runs do not write over each other (D4, refused), and its folders
    are this study's own (E1: the next free name taken, marked and saved in the study)."""
    refuse_one_place(s)
    now, moved = places.claimed(s)
    if now is not s and s.path and os.path.isfile(s.path):
        s.tables, s.next, s.launcher = now.tables, now.next, now.launcher
        studies.save(s)
        places.mark_folders(s, moved)
    return s
NUMBER_OPTS = {"per", "run", "runid", "id", "idx", "index", "runindex", "perm", "permutation", "sweep"}
SAME_IN_ROUND = places.SAME | {"round", "round_dir", "results_dir", "param_count", "mc_count"}
OWN_NUMBER = {"run_index", "run_id", "results_file", "params_file", "params_files", "envelope"}


class OnePlace(basics.LauncherError):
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
    if not args or L.run_as == "wrapper" or not (basics.workers(s) or L.submit_mode == "run"):
        return None
    used = {n for a in args for n in ph.names(a)}
    fixes: List[Dict[str, Any]] = []

    def fixed(v: str) -> bool:
        return bool(v) and set(ph.names(v)) <= places.SAME

    def fix(code: str, at: int, arg: str, words: str, put: str) -> None:
        fixes.append({"code": code, "at": at, "arg": arg, "words": words, "put": put})
    in_own_folder = basics.run_settings(s)["per_run"]           # (a relative place is then the run's own)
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
        if name in places.OUT_OPTS and fixed(v) and not v.startswith("-") and not re.fullmatch(r"[\d.]+", v):
            if in_own_folder and not os.path.isabs(v) and not ph.names(v):
                continue
            if not basics.results_settings(s)["dir"] and used & {"run_id", "results_file", "params_file"}:
                continue                             # read by a glob, each file named by its run's own id: never the same twice
            is_file = bool(re.search(r"\.[A-Za-z]\w{1,4}$", v))
            say("one_file" if is_file else "fixed_folder", "{{results_file}}" if is_file else "{{results_dir}}")
        elif name in NUMBER_OPTS and re.fullmatch(r"\d+", v) and not used & OWN_NUMBER and not by_number(s):
            say("one_file", "{{run_index}}")
    if not fixes and used <= SAME_IN_ROUND and not by_number(s) \
            and not in_own_folder and _many(s):
        fix("same_command", len(args), "{{param_pairs}}", basics.command_text(args[_program_words(args):]), "{{param_pairs}}")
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


def run_command(s: studies.Study, vals: Dict[str, Any], lists: Dict[str, List[str]], rdir: str) -> Tuple[List[str], str]:
    """One run's command on this PC and the folder it starts in: the program folder (SM-E9, `workdir.folder` - the
    program may then be given by its file name alone), the program's own (`in_program`), else the round's. With
    `results.relative` the results folder goes to the program relative to that folder (`-o stat/round_1`): the same
    place, so the results are read as always."""
    args = ph.render_args(places.submit_args(s), vals, lists)
    if not args:
        raise basics.LauncherError("The command is empty: start it with your program, e.g. Program.exe -o {{results_dir}}.")
    cfg = basics.run_settings(s)
    start = rdir
    if cfg["folder"]:
        start = basics.program_dir(s)
        if not os.path.isdir(start):
            raise basics.LauncherError(f"There is no program folder {start}: check it in Run > Program.")
    elif cfg["in_program"]:
        start = program_folder(args)
    if cfg["relative"]:
        run_in = os.path.join(rdir, "work", str(vals["run_id"])) if cfg["per_run"] else start
        try:
            rel = {k: os.path.relpath(vals[k], run_in) for k in ("results_dir", "results_file") if vals.get(k)}
        except ValueError:                           # Windows: another drive
            raise basics.LauncherError(f"The results folder {vals['results_dir']} is on another drive than {run_in}, where the "
                                "program starts, so it has no relative path: send the full path, or choose a results "
                                "folder on that drive.") from None
        args = ph.render_args(places.submit_args(s), {**vals, **rel}, lists)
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
        raise basics.LauncherError(f"The study says the program starts in its own folder, but there is no file {prog or '(none)'}. "
                            "Give the command the program's full path, e.g. \"C:/Tools/bin/Program.exe\" "
                            "(or {{study_dir}}/bin/Program.exe).")
    return os.path.dirname(os.path.abspath(prog))


def write_params(s: studies.Study, r: studies.Round, extra: Optional[Dict[str, Any]] = None) -> Dict[str, List[Tuple[studies.Proposal, str]]]:
    """One parameters file per run of the round (pending and failed ones), and a list file per table.
    Returns table -> [(proposal, absolute path)]."""
    rdir = basics.round_dir(s, r)
    studies.assign_run_indices(s)                    # a study written before A2: its runs numbered now (saved by submit)
    out: Dict[str, List[Tuple[studies.Proposal, str]]] = {}
    more = places.added(s)
    # (those that wait to be sent, when there are any: runs of it that failed are sent again only when that is what was asked - they are "pending" then)
    send = ("pending",) if any(p.state == "pending" for p in r.proposals) else ("failed", "submitted")
    for t in s.tables:
        mine = [p for p in r.proposals if p.table == t.id and p.state in send]
        if not mine:
            continue
        try:
            text, fmt = _template(s, t)
        except basics.LauncherError:
            if places._needs_params_files(s):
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
                    os.makedirs(os.path.join(places.read_dir(s, t.id, r.round), *(ph.render(x, vals, "raw", "launcher.submit") for x in more.run)), exist_ok=True)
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


def write_envelope(s: studies.Study, r: studies.Round, files: Dict[str, List[Tuple[studies.Proposal, str]]]) -> str:
    """The round as one file (EV2): what a wrapper needs to run it all - the envelope as typed, the scenarios, the
    links, the pick, and each run with its values, parameters file and results file."""
    rdir = basics.round_dir(s, r)
    plan = s.start_plan() or studies.Start()
    sp = s.search.params
    env = {
        "study": s.name, "round": r.round, "table": s.tables[0].id if s.tables else "", "tables": [t.id for t in s.tables],
        "round_dir": rdir, "results_dir": places.results_dir(s, s.tables[0].id, r.round) if s.tables else "",
        "envelope": {n: (p.extra.get("text") or _envelope_text(p)) for n, p in sp.items()},
        "scenarios": plan.scenarios, "links": {n: p.extra["link"] for n, p in sp.items() if p.extra.get("link")},
        "pick": r.extra.get("pick"),
        # SC: how this round met the scenarios (every one for each set unless chosen or sampled): the runs below say it
        "scenario_mode": (r.extra.get("scenarios") or {}).get("mode", "all"),
        "runs": [{"run_id": p.run_id, "run_index": studies.run_index(p), "table": tid, **p.values, **_branch_of(s, p.values),
                  "params_file": path, "results_file": places.results_file(s, tid, p.run_id, r.round)}
                 for tid, items in files.items() for p, path in items],
    }
    tree = s.extra.get("options")
    if isinstance(tree, dict):                       # SX3: the design choices; a run's parameters off its branch are null
        env["options"] = tree
    path = os.path.join(rdir, basics.ENVELOPE_JSON)
    atomic_write(path, json.dumps(env, indent=1, default=str))
    return path


def keep_round_file(s: studies.Study, r: studies.Round, commands: Dict[str, str]) -> None:
    """SM-E7 (owner, 2026-12-22: "the round's json in the round's folder too"): the round's envelope.json beside its
    results, as `round_<k>_runs.json`, with the command each run was started with. The app never reads it as a result
    nor empties it (_pattern_files). Not written where the user's own merge program could take it for a result."""
    R = basics.results_settings(s)
    name = f"round_{r.round}_runs.json"
    if not R["dir"] or (basics.merge_settings(s)["by"] != "app" and fnmatch.fnmatch(name, os.path.basename(R["pattern"]))):
        return
    rdir = basics.round_dir(s, r)
    try:
        with open(os.path.join(rdir, basics.ENVELOPE_JSON), encoding="utf-8") as f:
            env = json.load(f)
        for run in env["runs"]:
            if run["run_id"] in commands:
                run["command"] = commands[run["run_id"]]
        for d in {places.read_dir(s, t.id, r.round) for t in s.tables}:
            atomic_write(os.path.join(d, name), json.dumps(env, indent=1, default=str))
    except OSError as e:                             # a copy: the round runs without it
        basics._note(rdir, f"{name} could not be written beside the results: {e}")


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


# SM-E4: the placeholders worth offering beside the ones a command uses (Next runs' table of what each is)
PARTS_OFFERED = ("param_pairs", "param_count", "results_dir", "results_file", "run_index", "run_id", "seed", "mc_index",
                 "mc_count", "round", "table", "round_dir", "study_dir")


def _params_name(s: studies.Study, fmt: str) -> str:
    return s.launcher.params_name or ("{{table}}/{{run_id}}" + {"json": ".json", "xml": ".xml"}.get(fmt, ".txt"))


NUMBERS_FILE = "permutations/permutations.json"


def by_number(s: studies.Study) -> Optional[Dict[str, str]]:
    """SM-E11 (owner, 2026-12-22: "Program.exe -sweep 1, the json in the permutations folder maps 1 to its command"):
    `launcher.by_number` - each run on this PC is started as `<program> <flag> <run number>`, the rest of its command
    written in one JSON file the program reads. None: the values go on the command line."""
    v = s.launcher.extra.get("by_number")
    if not isinstance(v, dict) or not basics.workers(s):
        return None
    return {"flag": str(v.get("flag") or "-sweep").strip(), "file": str(v.get("file") or NUMBERS_FILE).strip(),
            "format": "rows" if v.get("format") == "rows" else "map"}


def _program_words(args: Sequence[str]) -> int:
    """How many of a command's first words name the program: `x.exe` 1, `python x.py` 2, `{{study_cli}} wrap x.py`."""
    cli = basics.study_cli()
    if list(args[:len(cli)]) == cli:
        return min(len(args), len(cli) + 2)
    if args and re.match(r"(python|py)[\d.]*(\.exe)?$", re.split(r"[\\/]", args[0])[-1], re.I):
        return next((i + 1 for i, a in enumerate(args) if i and not a.startswith("-")), len(args))
    return 1


def numbered(s: studies.Study, cfg: Dict[str, str], args: List[str], start: str, index: Any, k: int) -> Tuple[List[str], str, str]:
    """A run's command by its number: (what is started, the JSON file, the run's entry in it - the arguments)."""
    if basics.run_settings(s)["per_run"]:
        raise basics.LauncherError("A run by its number reads its command from one file in the folder the program starts in, so it "
                            "does not go with a work folder per run: turn one of them off in Run > Advanced.")
    f = ph.render(cfg["file"], {"study_dir": s.folder, "round": k}, "raw", "by_number.file")
    n = _program_words(args)
    return [*args[:n], cfg["flag"], str(index)], os.path.normpath(os.path.join(start, f)), basics.command_text(args[n:])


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
            raise basics.LauncherError(f"The runs' file {path} cannot be written: {e.strerror or e}. Choose another place in Run "
                                "settings > How the values reach the program.") from None


def unsent_inputs(s: studies.Study) -> List[str]:
    """MS-1: the inputs the study varies that the command and its parameters file do not carry - read from the study
    alone (no run proposed), so Next runs can say it before a round is spent: the table would say Kf = 0, 1, 2 while
    the program never got it. [] when it cannot be told (no command, a command per round, {{envelope}})."""
    L = s.launcher
    used = {n for a in L.submit or [] for n in ph.names(a)}
    if not L.submit or not (basics.workers(s) or L.submit_mode == "run") or "envelope" in used:
        return []
    out: List[str] = []
    skip = set(pairs_skipped(s))
    for t in s.tables:
        try:
            text = _template(s, t)[0] if places._needs_params_files(s) else ""
        except (basics.LauncherError, OSError):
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
    own = list(args[:len(basics.study_cli())]) == basics.study_cli()
    if not own and any(a in ("-m", "-c") for a in args[1:n]) or n > len(args):
        return {"path": basics.command_text(args[:n]), "found": None}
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
    known = {"study_dir": s.folder, "program_dir": basics.program_dir(s), "sim_exe": _sim_exe(s, s.tables[0]) if s.tables else ""}
    words: List[str] = []
    for a in places.submit_args(s):
        ours = set(ph.names(a)) <= {*known, "study_cli"}
        words += ph.render_args([a], known, {"study_cli": basics.study_cli()}) if ours else [a]
    n = _program_words(words)
    if not words or any(ph.names(a) for a in words[:n]):
        return None
    here = bool(basics.workers(s)) or s.launcher.run_as == "wrapper"
    if not here and not os.path.isabs(words[0]):
        return None                                  # a farm's own command, found by its shell
    folder = basics.program_dir(s)
    if here and folder and not os.path.isdir(folder):
        return {"path": os.path.normpath(os.path.join(folder, words[min(n, len(words)) - 1])), "found": False, "folder_gone": folder}
    if here and not folder and not s.path and not os.path.isabs(words[min(n, len(words)) - 1]):
        return None                                  # a study with no file yet: no folder to look from
    start = folder if here and folder else places._round_path(s, None)[1]
    got = _program_there(words, start)
    if n > 1 and got["found"] is not False and not (os.path.isfile(words[0]) or shutil.which(words[0])):
        got = {"path": words[0], "found": False}
    return {**got, "folder_gone": ""}


class NoProgram(basics.LauncherError):
    """The program is not on this PC (a study copied from another one, a build deleted). `code`, `info` {path}."""
    code = "program_not_found"

    def __init__(self, path: str) -> None:
        super().__init__(f"Nothing was sent: there is no {path} on this PC. Say in which folder the program is (Run > The program).")
        self.info = {"path": path}


_HASHED: Dict[Tuple[str, int, int], str] = {}


def program_identity(s: studies.Study) -> Optional[Dict[str, Any]]:
    """Which program a round ran: its file's {name, size, mtime, sha256}. None: it cannot be told or read. No folder is kept:
    the study is sent to others."""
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
        raise basics.LauncherError("There is no command yet: write it above.")
    rdir = basics.round_dir(s, r)
    nw = basics.workers(s)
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
        if places._needs_params_files(s):
            text, fmt = _template(s, t)
        lf = os.path.join(rdir, f"params_files_{t.id}.txt")
        pf = os.path.join(rdir, ph.render(_params_name(s, fmt), vals, "raw", "params_name")) if text else ""
        start = rdir
        if per_run:
            full = {**vals, "params_files": lf, "params_file": pf}
            try:
                args, start = run_command(s, full, lists, rdir) if nw else (ph.render_args(places.submit_args(s), full, lists), rdir)
            except basics.LauncherError as e:
                problems.append(str(e))
                placed = False
                args = ph.render_args(places.submit_args(s), full, lists)
                if args and basics.run_settings(s)["folder"] and not os.path.isdir(basics.program_dir(s)):
                    program = {"path": os.path.normpath(os.path.join(basics.program_dir(s), args[min(len(args), _program_words(args)) - 1])), "found": False}
        else:
            args = ph.render_args(places.submit_args(s), {**_base_values(s, rdir, r.round, t.id), "sim_exe": _sim_exe(s, t), "params_files": lf},
                                  {"study_cli": basics.study_cli()})
        if not args:                                     # e.g. {{param_pairs}} alone, and no input is sent in it
            problems.append("The command is empty: start it with your program, e.g. Program.exe -o {{results_dir}}.")
        if not problems and os.path.isabs(args[0]) and not os.path.isfile(args[0]):
            problems.append(f"There is no program {args[0]}: check the path in the command.")
        elif not problems and nw and basics.run_settings(s)["folder"] and not os.path.isabs(args[0]) and not shutil.which(args[0]):
            problems.append(f"There is no program {args[0]} in the program folder {start}.")
        if program is None and nw and placed and args:
            program = _program_there(args, start) if s.path or basics.program_dir(s) else {"path": "", "found": None}
        num = by_number(s) if not problems else None
        numbers = None
        if num:
            try:
                args, nfile, entry = numbered(s, num, args, start, vals["run_index"], r.round)
                numbers = {"file": nfile, "key": str(vals["run_index"]), "value": entry}
            except basics.LauncherError as e:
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
        if nw and basics.run_settings(s)["relative"] and start and not problems:      # as the command has it
            run_in = os.path.join(rdir, "work", p.run_id) if basics.run_settings(s)["per_run"] else start
            vals = {**vals, **{k: os.path.relpath(vals[k], run_in) for k in ("results_dir", "results_file") if vals.get(k)}}
        known: Dict[str, Any] = {**vals, "params_file": pf, "params_files": lf, **{k: basics.command_text(v) for k, v in lists.items()}}
        order = dict.fromkeys([n for a in L.submit for n in ph.names(a) if n in known]
                              + (list(p.values) + [n for n in PARTS_OFFERED if n in known] if per_run else []))
        parts = [{"name": n, "value": ph.arg_text(known[n]), "used": n in used, "column": n in p.values} for n in order]
        out.append({"run_id": p.run_id, "run_index": vals["run_index"], "command": args, "command_text": basics.command_text(args),
                    "values": dict(p.values), "cwd": start, "results_dir": places.read_dir(s, p.table, r.round), "parts": parts,
                    "numbers": numbers})
    return {"round": r.round, "per_run": per_run, "runs": out, "problems": list(dict.fromkeys(problems)), "unsent": unsent, "program": program,
            "one_place": one_place(s),               # D4: why the round would be refused, and what to write instead
            "sources": source_checks(s, out[0]["cwd"]) if nw and placed and out else [],
            "warnings": placeholder_clashes(s, list(runs))}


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
            except basics.LauncherError:
                return False
    return False
