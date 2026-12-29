"""What to run (1): where a round's results go and are read from - the results folder as the study says it, where a program puts
its own files, whose folder it is (the mark of another study), one file or folder for every run."""
from __future__ import annotations

import fnmatch
import glob
import json
import os
import re
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

from svcore import placeholders as ph
from svcore import study as studies
from svcore.atomic import atomic_write
from svcore.launch import outside, basics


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
    d = basics.results_settings(s)["dir"]
    if d and "round_dir" not in ph.names(d):
        base = _base_of(d)[0]
        try:
            vals = {"study_dir": s.folder, "study": study_slug(s), "program_dir": basics.program_dir(s)}
            b = ph.render(base, vals, "raw", "results.dir")
        except (basics.LauncherError, ValueError):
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
                return ("mine", "") if basics._fkey(f) == basics._fkey(s.path) else ("other", str(mark.get("name") or os.path.basename(f)))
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
        dirs = [basics.round_dir(s, r)]
        try:
            dirs += [read_dir(s, t.id, r.round) for t in s.tables]
        except (basics.LauncherError, ValueError):
            pass
        for f in [os.path.join(dirs[0], basics.ENVELOPE_JSON), *(os.path.join(d, f"round_{r.round}_runs.json") for d in dict.fromkeys(dirs[1:]))]:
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
    slug, pattern = study_slug(s), basics.results_settings(s)["pattern"]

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
    d = basics.results_settings(s)["dir"]
    if not at["results"] or not results_told(s):
        return s, said
    base, own = _base_of(d)
    whole = _results_own(s)                          # (what the command adds is in the folder too)
    whose, by = _whose(s, at["results"], whole, pattern)
    new = d
    if whose in ("other", "unmarked"):
        vals = {"study_dir": s.folder, "study": slug, "program_dir": basics.program_dir(s)}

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
    """The study `s` was kept under another name because a new one is written over its file `was` (study_save.save_edits): its
    folders of rounds go on being its own - their mark names it now - so the new one takes folders of its own (`claimed`)
    and never writes over these results. A folder whose mark names a third study is left."""
    for base in _bases(s).values():
        mark = _read_mark(base) if base else {}
        at = os.path.join(base, str(mark.get("study") or "")) if mark else ""
        if not base or not os.path.isdir(base) or (mark and basics._fkey(at) != basics._fkey(was) and basics._fkey(str(mark.get("path") or "")) != basics._fkey(was)):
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
    R = basics.results_settings(s)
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


# ------------------------------------------------------------------ D4: every run a place of its own

OUT_OPTS = {"o", "out", "output", "outdir", "outputdir", "results", "resultsdir"}
# what is the same for every run of every round
SAME = {"study_dir", "program_dir", "sim_exe", "study_cli", "table", "study"}


def _round_path(s: studies.Study, k: Optional[int]) -> Tuple[int, str]:
    """A round's number and folder - also of a round not proposed yet (its folder by the study's `next.folder`)."""
    if k is None:
        k = s.history[-1].round if s.history else 1
    r = next((x for x in s.history if x.round == k), None)
    return k, (basics.round_dir(s, r) if r else os.path.normpath(os.path.join(s.folder, s.next.folder.replace("{{round}}", str(k)))))


def results_dir(s: studies.Study, table: str, k: Optional[int] = None) -> str:
    """Where a table's runs write (EV2's {{results_dir}}): EV3's results folder of round k, else the folder part of
    the results glob, before any wildcard."""
    R = basics.results_settings(s)
    if R["dir"]:
        k, rdir = _round_path(s, k)
        vals = {"round": k, "table": table, "round_dir": rdir, "study_dir": s.folder, "study": study_slug(s)}
        if "program_dir" in ph.names(R["dir"]):
            vals["program_dir"] = basics.program_dir(s)
            if not vals["program_dir"]:
                raise basics.LauncherError("The results go into the program folder, and there is no Program folder: "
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
    R = basics.results_settings(s)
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
    vals = {"round": k, "table": table, "round_dir": rdir, "study_dir": s.folder, "study": study_slug(s), "program_dir": basics.program_dir(s)}
    return os.path.normpath(os.path.join(d, *(ph.render(p, vals, "raw", "launcher.submit") for p in x.fixed)))


def _result_files(s: studies.Study, d: str) -> List[str]:
    """The files of a round's results folder (`read_dir`): those its pattern finds there, in the folder of each run when
    the command names one, and beside it when what the command adds was the beginning of the files' names."""
    pattern = basics.results_settings(s)["pattern"]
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
    own, x = _base_of(basics.results_settings(s)["dir"])[1], added(s)
    return "/".join([*([own] if own else []), *(x.fixed + x.run if x else [])])


def round_twice(s: studies.Study) -> Optional[Dict[str, Any]]:
    """The results folder has its round and the command adds one: it works as written; `arg`: the word without it."""
    x = added(s)
    if x is None or not x.has_round or not {"round", "round_dir"} & set(ph.names(basics.results_settings(s)["dir"])):
        return None
    m = _TOLD.search(x.typed)
    assert m is not None
    rest = "".join(p for p in re.findall(r"[\\/][^\\/]*", x.typed[m.end():]) if "round" not in ph.names(p))
    return {"at": x.at, "arg": x.typed[:m.end()] + rest, "words": x.typed}


def results_file(s: studies.Study, table: str, run_id: str, k: Optional[int] = None) -> str:
    """The exact file a run must write (EV2's {{results_file}}): in EV3's folder, the pattern with its wildcard made
    the run's id (`statistics_*.csv` -> `statistics_<run_id>.csv`); else its results glob with the wildcard made `.csv`."""
    R = basics.results_settings(s)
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


def _needs_params_files(s: studies.Study) -> bool:
    """Whether the runs need parameters files: a wrapper, or a command that names one ({{params_file}}, {{params_files}})
    - else (A1: the values on the command line) a study needs no params_template."""
    L = s.launcher
    return L.run_as == "wrapper" or L.submit_mode == "round" and not basics.workers(s) or any(
        n in ("params_file", "params_files") for a in L.submit for n in ph.names(a))


LOOK_AT = 30_000                          # files looked at for results written elsewhere


def written_elsewhere(s: studies.Study, since: float) -> Optional[Dict[str, Any]]:
    """Result files (the study's pattern) written since a moment in another folder than the one that is read - a program that chooses its own place:
    {folder, dir (as the study says a folder), n, file}, the folder with most of them. Looked for in the study's folder, where the program starts and beside
    it; not in the rounds' own folders, nor in what was kept aside. Only looked at."""
    pattern = os.path.basename(basics.results_settings(s)["pattern"].replace("\\", "/")) or "*.csv"
    home = basics.program_dir(s)
    roots = [s.folder, *([home] if home else [])]
    up = os.path.dirname(home) if home else ""
    if up and up != os.path.expanduser("~") and up.count(os.sep) > 2 and not basics._inside(s.folder, up):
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
                        if outside.of_file(os.stat(os.path.join(b, f)).st_mtime) >= since - 0.05:       # (a file's time is the kernel's tick, a little behind)
                            found.setdefault(os.path.normpath(b), []).append(f)
                    except OSError:
                        continue
    if not found:
        return None
    folder = max(found, key=lambda d: (len(found[d]), d))
    rel = "" if not basics._inside(folder, s.folder) else os.path.relpath(folder, s.folder).replace(os.sep, "/")
    return {"folder": rel or folder, "dir": f"{{{{study_dir}}}}/{rel}" if rel and rel != "." else "{{study_dir}}" if rel else folder, "n": len(found[folder]), "file": sorted(found[folder])[0]}


def folder_a_run(s: studies.Study) -> Optional[List[Dict[str, Any]]]:
    """The command with a folder of its own for each run's results, [{at, arg}]; None: it has one, or the program is not told where to write."""
    x = added(s)
    return None if x and x.run else [{"at": i, "arg": _TOLD.sub("{{results_dir}}/run_{{run_index}}", a, count=1)}
                                     for i, a in enumerate(s.launcher.submit or []) if _TOLD.search(a)] or None


def one_file_for_all(s: studies.Study, r: studies.Round, lost: int, since: float) -> Optional[Dict[str, Any]]:
    """The one file a program that gives every run's result the same name leaves: each run wrote over the one before, and none is known by it.
    {file, own_folder: every run has a folder of its own by now (the command was changed), fix: folder_a_run}. None: that is not what happened.
    lost: the runs that ended with no result."""
    if lost < 2 or basics.run_settings(s)["per_run"] and not any(_TOLD.search(a) for a in s.launcher.submit or []):
        return None
    new = [f for f in _pattern_files(read_dir(s, r.proposals[0].table, r.round), basics.results_settings(s)["pattern"]) if outside.of_file(os.stat(f).st_mtime) >= since - 0.05]
    if len(new) != 1 or {int(n) for n in re.findall(r"\d+", os.path.basename(new[0])) if len(n) < 10} & {studies.run_index(p) for p in r.proposals}:
        return None                                  # (none, several, or one that a run's number is in)
    x = added(s)
    return {"file": os.path.basename(new[0]), "own_folder": bool(x and x.run), "fix": folder_a_run(s)}


def _result_glob(s: studies.Study, table: str, run_id: str) -> str:
    pat = ph.render(s.launcher.results.glob, {"run_id": run_id, "table": table}, "raw", "results.glob")
    return pat if os.path.isabs(pat) else os.path.join(s.folder, pat)


def _matches(s: studies.Study, table: str, run_id: str, path: str) -> bool:
    return fnmatch.fnmatch(os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(_result_glob(s, table, run_id))))


def per_round(s: studies.Study) -> bool:
    """Each round's results go to a folder of its own."""
    x = added(s)
    return any(n in ("round", "round_dir") for n in ph.names(basics.results_settings(s)["dir"])) or (x is not None and any("round" in ph.names(p) for p in x.fixed))


def _pattern_files(d: str, pattern: str) -> List[str]:
    return sorted(f for f in glob.glob(os.path.join(d, pattern), recursive=True)
                  if os.path.isfile(f) and not basics.ROUND_COPY.fullmatch(os.path.basename(f)))


def _by_results_dir(s: studies.Study, r: studies.Round) -> Dict[str, List[studies.Proposal]]:
    """The round's runs by the results folder they write to (the folder found once per table)."""
    dirs = {tb: read_dir(s, tb, r.round) for tb in dict.fromkeys(q.table for q in r.proposals)}
    out: Dict[str, List[studies.Proposal]] = {}
    for q in r.proposals:
        out.setdefault(dirs[q.table], []).append(q)
    return out
