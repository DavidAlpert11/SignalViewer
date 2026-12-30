"""SF-2 (H1, D4, D5, F): a command line that works, pasted as it is typed in a terminal, read into a study.

    Program.exe -o stat/round_1 -per 7 -perdata 3 azimuth 40 ../model/config.xml:distance 1500 wind 0
      program         Program.exe
      -o stat/round_1 the results folder           each round gets its own:  -o {{results_dir}}
      -per 7          the run's number             another in every run:     -per {{run_index}}
      -perdata 3 ...  the inputs, how many first   the values to run:        -perdata {{param_count}} {{param_pairs}}
      distance        an input, a field of ../model/config.xml

Shapes: pairs after an option (with their count or without), `--name value`, `--name=value`, `name=value`, `-name value`.
Nothing is guessed in silence: every word is in a row that says what was understood and what changes, each row can be
corrected (`corrections`), what is not sure is said (`unsure`), and which inputs must hold in all their values is always
asked (`columns[].vary` = ask). No state: the page sends the line and the corrections, the answer is the whole reading.
"""
from __future__ import annotations

import glob
import os
import re
import shutil
from typing import Any, Dict, List, Optional, Sequence, Tuple

from svcore import placeholders as ph
from svcore import study_edit as se
from svcore import values_reader
from svcore.launcher import MC_BUILTINS, RUN_BUILTINS

# option names, lower case with - and _ taken out
NUMBER_FLAGS = {"per", "run", "runid", "runnumber", "runno", "runindex", "id", "idx", "index", "perm", "permutation", "sweep", "trial", "iter", "iteration",
                "case", "caseid", "caseno", "number", "num", "sim", "simid"}
OUT_FLAGS = {"o", "out", "output", "outdir", "outputdir", "outfolder", "outputfolder", "outfile", "outputfile", "results", "resultsdir", "resultdir",
             "resultsfolder", "resultsfile", "savedir", "saveto", "logdir"}
# numbers that say how the program runs, not what is studied
HOW_FLAGS = {"j", "jobs", "threads", "nthreads", "workers", "cores", "procs", "np", "timeout", "verbose", "v", "verbosity", "loglevel", "log", "port",
             "gpu", "device", "debug", "mc", "montecarlo"}
SEED_FLAGS = {"seed", "randomseed", "rngseed"}
_NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_INT = re.compile(r"\d+")
_FLAG_WORD = re.compile(r"(--?|/)([A-Za-z_][\w.\-]*)(?:([=:])(.*))?", re.S)
# in quotes, named as a table names it: "--feed rate [kg/s]"
_FLAG_NAME = re.compile(r"(--?)([^\W\d_][^={}\\]*[\s\[(][^={}\\]*)(?:(=)(.*))?", re.S)
_FILE = re.compile(r"\.[A-Za-z][A-Za-z0-9]{1,5}$")
_RUNS = re.compile(r"\.(exe|bat|cmd|com|py|sh|jar|m)$", re.I)
_NAME = re.compile(r"[^\W\d][\w.\-]*")
_HOLES = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")

# what a row can mean, what changes then, and the English of it (the page says it by the code)
MEANINGS: Dict[str, Tuple[str, str]] = {
    "program": ("never", "the program"),
    "run_number": ("each_run", "the run's number"),
    "results_folder": ("each_round", "the results folder of this round, the round is in it already: {first}, then {second}"),
    "results_file": ("each_run", "the run's result file"),
    "input": ("by_values", "the input {name}"),
    "count": ("by_itself", "how many inputs follow"),
    "fixed": ("never", "stays as it is"),
    "app": ("by_itself", "filled by the app"),
}
CHANGES = {"never": "the same in every run", "each_run": "another in every run", "each_round": "a new one for every round",
           "by_values": "the values to run", "by_itself": "follows by itself"}
UNSURE = {
    "positional": "'{typed}' stands alone, with no name before it: kept as it is in every run.",
    "text_value": "'{typed}' is a word, not a number: kept as it is. Is it an input?",
    "how_it_runs": "'{typed}' looks like a setting of the program: kept as it is. Is it an input?",
    "file": "'{typed}' looks like a file the program reads: kept as it is.",
    "seed": "'{typed}' is a random seed: kept as it is, so every run has the same noise. Is it an input?",
    "count_mismatch": "'{typed}' says {said}, and {found} inputs follow it: the number sent will be how many there are.",
    "same_name": "'{name}' is written twice: this one is kept as it is.",
    "app_name": "'{name}' is a name the app uses itself: kept as it is. To vary it, give the column another name.",
    "shell": "'{typed}' belongs to the terminal, not to the program: left out.",
    "no_run_number": "Nothing here is the run's number: if the program writes one file with a fixed name, every run would write over it.",
    "no_results_folder": "Nothing here says where the program writes: say in which folder its results are.",
}
ERRORS = {
    "empty": "Paste a command that works, as you type it in the terminal.",
    "no_program": "The line does not begin with a program: paste all of it, from the program's name on.",
    "open_quote": "A quote is opened and never closed: {part}",
}


# ------------------------------------------------------------------ the line -> its words

def split(text: str) -> Tuple[List[str], Optional[str]]:
    """A command's words as a terminal gives them to a program: quotes keep a part whole (inside a word too), a
    backslash is a letter (a Windows path). The second: a quote that is never closed."""
    out: List[str] = []
    word, quote, began, at = "", "", False, 0
    for i, ch in enumerate(text):
        if quote:
            if ch == quote:
                quote = ""
            else:
                word += ch
        elif ch in "\"'" and (not word or word[-1] in "=:\\/" or ch == '"'):
            quote, began, at = ch, True, i
        elif ch.isspace():
            if began or word:
                out.append(word)
            word, began = "", False
        else:
            word += ch
    if quote:
        return out, text[at:at + 60]
    if began or word:
        out.append(word)
    return out, None


def _tidy(text: str) -> Tuple[str, str]:
    """The line without the terminal's own: its prompt (`C:\\work\\bin>`, `$`), a `cd` before the command, lines broken by
    ^ or \\ . The second: the folder those said."""
    t = re.sub(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]", "", text).replace("\u00a0", " ")
    t = t.replace("\u201c", '"').replace("\u201d", '"').replace("\r", "")
    t = re.sub(r"\s*(?:\^|\\|`)\s*\n\s*", " ", t).strip().replace("\n", " ")
    cwd = ""
    m = re.match(r"(?:PS\s+)?([A-Za-z]:\\[^<>|\"]*)>\s*(.+)", t) or re.match(r"[\w.\-]+@[\w.\-]+:([^$#\s]+)[$#]\s+(.+)", t)
    if m:
        cwd, t = m[1], m[2]
    t = re.sub(r"^[$>#]\s+", "", t)
    m = re.match(r"cd\s+(?:/d\s+)?(\"[^\"]+\"|'[^']+'|\S+?)\s*(?:&&|&|;)\s*(.+)", t, re.I)
    if m:
        cwd, t = m[1].strip("\"'"), m[2]
    return t.strip(), cwd


def _words(text: str) -> Tuple[List[str], Optional[str]]:
    """The words; a program's path with spaces needs no quotes: it ends where its .exe / .py ends."""
    m = re.match(r"((?:\S*?(?:python|py)[\d.]*(?:\.exe)?\s+(?=[^-]))?)([^\"'{}]*?[\\/][^\"'{}]*?\.(?:exe|bat|cmd|com|py|sh))(?=\s|$)", text, re.I)
    # (not `/usr/bin/python3 sim.py`: an interpreter by its full path, then its script)
    if m and " " in m[2] and not re.search(r"\s-", m[2]) and not re.match(r"\S*?(?:python|py)[\d.]*(?:\.exe)?\s", m[2], re.I):
        rest, bad = split(text[m.end():])
        return [*m[1].split(), m[2], *rest], bad
    return split(text)


def _program_at(words: Sequence[str]) -> int:
    """Which of a command's program words is the program: the script given to an interpreter, never the interpreter. The last one that is a file -
    `C:\\Python311\\python.exe sim.py` was taken for python.exe, and sim.py looked for in Python's own folder (Windows, 2026-12-27)."""
    return next((k for k in reversed(range(len(words))) if _RUNS.search(words[k])), 0)


def _program_words(words: Sequence[str]) -> int:
    from svcore import launcher
    n = launcher._program_words(words)
    if n > 1 and words[1:2] == ["-m"]:
        return min(3, len(words))
    return n


def _plain_flag(name: str) -> str:
    return re.sub(r"[-_.]", "", name).lower()


def _source(word: str) -> Tuple[str, str]:
    """`../model/config.xml:distance` -> (the file, distance); else ("", the word)."""
    f, _, name = word.rpartition(":")
    return (f, name) if name and f and (_FILE.search(f) or re.search(r"[\\/]", f)) and _NAME.fullmatch(name) else ("", word)


def one_value(text: str) -> Optional[Dict[str, Any]]:
    """One thing as a line sends it, pasted into a name's field: `../model/config.xml:record 1`, `config.xml:record`,
    `record=1`, `record 1` -> {name, file, value (None: not said)}. None: it is nothing of the kind (a plain name also)."""
    words, bad = split(_tidy(text)[0])
    if bad or len(words) not in (1, 2):
        return None
    word, value = words[0], words[1] if len(words) == 2 else None
    file, name = _source(word)
    if not file and value is None and "=" in word:
        word, _, value = word.partition("=")
        file, name = _source(word)
    if not _NAME.fullmatch(name) or not value and not file:
        return None
    return {"name": name, "file": file, "value": value or None}


# ------------------------------------------------------------------ the words -> rows

class _Row:
    """One thing the line says: its words, what it means, how it is written with the app's placeholders."""

    def __init__(self, typed: List[str], meaning: str, flag: str = "", eq: str = "", value: str = "", name: str = "", file: str = "",
                 unsure: str = "", can: Sequence[str] = (), **args: Any):
        self.typed, self.meaning, self.flag, self.eq, self.value, self.name, self.file = typed, meaning, flag, eq, value, name, file
        self.unsure, self.can, self.args = unsure, list(can), args
        self.pair = False                          # one of the pairs {{param_pairs}} sends

    def words(self) -> List[str]:
        if self.meaning == "results_folder" and "results_dir" in ph.names(self.value):
            return self.typed                      # what is added after it stays: the app reads the results there
        put = {"run_number": "{{run_index}}", "results_folder": "{{results_dir}}", "results_file": "{{results_file}}", "count": "{{param_count}}",
               "input": "{{" + self.name + "}}"}.get(self.meaning)
        if put is None:
            return self.typed
        if self.eq:
            return [f"{self.flag}{self.eq}{put}"]
        return [self.flag, put] if self.flag else [put]


def _flag(w: str) -> Optional[re.Match]:
    """An option: (its dashes, its name, = or :, its value) - also one whose name has spaces and a unit."""
    return _FLAG_WORD.fullmatch(w) or _FLAG_NAME.fullmatch(w)


def _is_name(w: str) -> bool:
    """A name a line gives a value to: a plain word, or - in quotes - one as a table has it: `fin angle [deg]`, `speed [m/s]`."""
    return bool(_NAME.fullmatch(w)) or bool(re.match(r"[^\W\d_]", w) and re.search(r"[\s\[(]", w) and not _HOLES.search(w) and not _FILE.search(w))


def _is_value(w: str) -> bool:
    return bool(_NUM.fullmatch(w)) or not _flag(w)


def _pairs_at(words: List[str], i: int, n: Optional[int]) -> List[Tuple[str, str]]:
    """The `name value` pairs from i on: n of them, or as many as there are."""
    out: List[Tuple[str, str]] = []
    while i + 1 < len(words) and (n is None or len(out) < n):
        name, value = words[i], words[i + 1]
        if _NUM.fullmatch(name) or _flag(name) or "=" in name or not (_NAME.fullmatch(_source(name)[1]) or _is_name(name)) or not _is_value(value):
            break
        if n is None and not _NUM.fullmatch(value):          # with no count, only numbers make a pair
            break
        out.append((name, value))
        i += 2
    return out


def _flagged(typed: List[str], flag: str, eq: str, name: str, value: str) -> _Row:
    """An option with its value: what it is by its name and by the value's shape."""
    f = _plain_flag(name)
    row = _Row(typed, "input", flag, eq, value, re.sub(r"[.\-]", "_", name) if re.fullmatch(r"[\w.\-]+", name) else name, can=["input", "fixed"])
    if _HOLES.search(value):
        row.meaning, row.can = "app", []
        # rule R: the app's own folder pasted back, with or without more after it - and one that says only the round
        if f in OUT_FLAGS and not _FILE.search(_HOLES.sub("", value)):
            if re.match(r"\{\{\s*results_dir\s*\}\}(?:[\\/]|$)", value) or set(ph.names(value)) == {"round"}:
                row.meaning = "results_folder"
    elif f in NUMBER_FLAGS and _INT.fullmatch(value):
        row.meaning, row.can = "run_number", ["run_number", "input", "fixed"]
    elif f in OUT_FLAGS and not _NUM.fullmatch(value):
        row.meaning, row.can = "results_file" if _FILE.search(value) else "results_folder", ["results_folder", "results_file", "fixed"]
    elif f in SEED_FLAGS:
        row.meaning, row.unsure = "fixed", "seed"
    elif f in HOW_FLAGS:
        row.meaning, row.unsure = "fixed", "how_it_runs"
    elif not _NUM.fullmatch(value):
        row.meaning, row.unsure = "fixed", "file" if _FILE.search(value) or re.search(r"[\\/]", value) else "text_value"
    if _INT.fullmatch(value) and "run_number" not in row.can and row.can:
        row.can.insert(1, "run_number")
    return row


def _rows(words: List[str]) -> List[_Row]:
    out: List[_Row] = []
    i = 0
    while i < len(words):
        w = words[i]
        if re.fullmatch(r"\d?>{1,2}(&\d)?|[|;]|&&?|<", w) or re.match(r"\d?>", w):
            out.append(_Row(words[i:], "shell", unsure="shell"))
            break
        nxt = words[i + 1] if i + 1 < len(words) else None
        m = None if _NUM.fullmatch(w) else _flag(w)
        if m and m[1] == "/" and (re.search(r"/", m[2]) or _FILE.search(m[2])):
            m = None                                                       # a path, not a Windows option
        if m and m[3]:
            out.append(_flagged([w], m[1] + m[2], m[3], m[2], m[4]))
            i += 1
            continue
        if m:
            # pairs after it, their count first or not
            n = int(nxt) if nxt is not None and _INT.fullmatch(nxt) else None
            pairs = _pairs_at(words, i + 2, None if n is None else max(n, 1)) if n else []
            free = _pairs_at(words, i + 1, None) if not n else []
            # (`-n 7` before two pairs is the run's number, not how many they are)
            number = n is not None and len(pairs) != n and _plain_flag(m[2]) in {*NUMBER_FLAGS, "n"}
            if number and pairs:
                row = _flagged([w, nxt or ""], w, "", m[2], nxt or "")
                row.meaning, row.can, row.unsure = "run_number", ["run_number", "input", "fixed"], ""
                out.append(row)
                i += 2
                continue
            if n and pairs and not number and (len(pairs) == n or len(pairs) > 1):
                more = _pairs_at(words, i + 2 + 2 * len(pairs), None) if len(pairs) == n else []       # more than it says
                pairs += more
                head = _Row([w, nxt or ""], "count", w, "", nxt or "", unsure="count_mismatch" if len(pairs) != n else "", said=n, found=len(pairs))
                out.append(head)
                i += 2
            elif len(free) > 1:
                pairs = free
                out.append(_Row([w], "fixed"))
                i += 1
            else:
                pairs = []
            if pairs:
                for name, value in pairs:
                    f, own = _source(name) if _NAME.fullmatch(_source(name)[1]) else ("", name)
                    row = _Row([name, value], "app" if _HOLES.search(value) else "input", "", "", value, own, f)
                    row.pair = True
                    out.append(row)
                i += 2 * len(pairs)
                continue
            if nxt is not None and _is_value(nxt) and not re.fullmatch(r"\d?>{1,2}|[|;]|&&?", nxt) and not ("=" in nxt and not _HOLES.search(nxt)):
                out.append(_flagged([w, nxt], w, "", m[2], nxt))
                i += 2
            else:
                out.append(_Row([w], "fixed"))                              # a switch
                i += 1
            continue
        k, eq, v = w.partition("=")
        if eq and (_NAME.fullmatch(_source(k)[1]) or _is_name(k)):
            f, own = _source(k)
            row = _flagged([w], k, "=", own, v)
            if not f:
                row.name = own if re.fullmatch(r"\w+", own) or not _NAME.fullmatch(own) else row.name
            out.append(row)
        elif _HOLES.fullmatch(w):
            out.append(_Row([w], "app"))
        elif _INT.fullmatch(w) and int(w) > 1 and len(_pairs_at(words, i + 1, None)) == int(w):      # `3 gain 1 cross 0 mass 10`: how many follow
            out.append(_Row([w], "count", value=w))
        elif len(free := _pairs_at(words, i, None)) > 1:                     # `name value name value`, with no option before them
            for name, value in free:
                f, own = _source(name) if _NAME.fullmatch(_source(name)[1]) else ("", name)
                row = _Row([name, value], "input", "", "", value, own, f)
                row.pair = True
                out.append(row)
            i += 2 * len(free)
            continue
        else:
            row = _Row([w], "fixed", "", "", w, unsure="file" if _FILE.search(w) or re.search(r"[\\/]", w) else "positional", can=["fixed", "input"])
            if _INT.fullmatch(w):
                row.can.insert(1, "run_number")
            if not _NUM.fullmatch(w):
                row.can += ["results_folder", "results_file"]
            out.append(row)
        i += 1
    return out


# ------------------------------------------------------------------ the folders

def _abs(p: str) -> bool:
    return bool(re.match(r"([A-Za-z]:[\\/]|[\\/]|~)", p))


def _parent(p: str) -> str:
    m = re.match(r"(.*)[\\/][^\\/]*$", p)
    return (m[1] or p[: 1]) if m else ""


def _find(program: Sequence[str], sources: Sequence[str], said: str, folder: str) -> Dict[str, Any]:
    """Where the line was typed (its relative names count from there) and the program: {folder, found, path, how}.
    how: said (the prompt, a `cd`, the caller) | program (its own folder) | near (beside the study) | "" (ask)."""
    prog = program[_program_at(program)] if program else ""
    prog = prog.replace("\\", os.sep) if os.sep == "/" and not re.match(r"[A-Za-z]:", prog) else prog

    def file_in(base: str) -> str:
        full = prog if _abs(prog) else os.path.join(base, prog) if base else ""
        return next((os.path.normpath(full + x) for x in ("", ".exe") if full and os.path.isfile(full + x)), "")
    tries: List[Tuple[str, str]] = []
    if said:
        tries.append((said, "said"))
    if _abs(prog):
        tries.append((_parent(prog), "program"))
    if folder:
        tries += [(folder, "near"), *((os.path.join(folder, x), "near") for x in ("bin", "build", "Release", "x64/Release") if os.path.isdir(os.path.join(folder, x)))]
    best = None
    for base, how in tries:
        p = file_in(base)
        score = (bool(p), sum(os.path.isfile(os.path.join(base, f.replace("\\", os.sep) if os.sep == "/" else f)) for f in sources))
        if best is None or score > best[0]:
            best = (score, base, how, p)
    # a name the system finds by itself (python, matlab; G16: looked for, not taken from how it is written): nothing to ask
    known = bool(prog) and prog == program[0] and not re.search(r"[\\/]", prog) and shutil.which(prog) is not None
    if best and (best[0][0] or best[2] in ("said", "program") and not known):
        return {"folder": best[1], "found": best[0][0], "path": best[3], "how": best[2]}
    return {"folder": "", "found": known, "path": "", "how": "path" if known else ""}


def _results(row: Optional[_Row], number: str, cwd: str) -> Dict[str, Any]:
    """The study's results folder from the one typed (`stat/round_1` -> a folder per round of the same name) and the
    files' pattern, from what is there now when it can be seen."""
    if row is None or "results_dir" in ph.names(row.value):
        return {"typed": "", "folder": se.RESULTS["dir"], "pattern": "*.csv", "relative": False, "said": False}
    v = row.value.replace("\\", "/").rstrip("/") or "."
    name, d = "", v
    if row.meaning == "results_file":
        d, _, name = v.rpartition("/")
        name = re.sub(rf"(?<!\d){re.escape(number)}(?!\d)", "*", name, count=1) if number else name
        if "*" not in name:
            stem, ext = os.path.splitext(name)
            name = f"{stem}_*{ext}"
    base = re.sub(r"^\./", "", d)
    m = re.fullmatch(r"(.*?)(round|sweep|batch|set)?([_\-]?)(\d+)", base, re.I)
    per = base if "{{" in base else f"{m[1]}{m[2] or ''}{m[3]}{{{{round}}}}" if m and (m[2] or m[3] or m[1].endswith("/")) else f"{base}/round_{{{{round}}}}" if base not in ("", ".") \
        else "results/round_{{round}}"
    if not name:
        there = os.path.join(cwd, d) if cwd and not _abs(d) else d
        there = ph.render(there, {"round": "*"}, "raw", "-o") if "{{" in there else there
        files = [os.path.basename(f) for f in sorted(glob.glob(os.path.join(glob.escape(there), "*.*")))[:200]]
        hit = next((f for f in files if number and re.search(rf"(?<!\d){re.escape(number)}(?!\d)", f)), files[0] if len(files) == 1 else None)
        name = (re.sub(r"\d+", "*", hit, count=1) if hit and re.search(r"\d", hit) else "*" + os.path.splitext(hit)[1] if hit else "") or "*.csv"
    full = _abs(v)
    return {"typed": row.value, "folder": per if full else "{{program_dir}}/" + per, "pattern": name, "relative": not full, "said": True}


# ------------------------------------------------------------------ the reading

def read(text: str, folder: str = "", corrections: Sequence[Dict[str, Any]] = ()) -> Dict[str, Any]:
    """The line read -> {program, command, columns, results, understood, unsure, ask, error}. folder: where the user is
    (the study's folder, or the one chosen for the program). corrections: [{i, meaning?, name?}] on rows of `understood`,
    by their number, and {program_folder} for the folder the line is typed in."""
    line, cwd = _tidy(text or "")
    blank: Dict[str, Any] = {"typed": text, "program": None, "command": [], "command_text": "", "columns": [], "results": None, "understood": [],
                             "unsure": [], "ask": [], "error": None}

    def failed(code: str, **a: Any) -> Dict[str, Any]:
        return {**blank, "error": {"code": code, "args": a, "text": ERRORS[code].format(**a)}}
    if not line:
        return failed("empty")
    words, bad = _words(line)
    if bad:
        return failed("open_quote", part=bad)
    if not words or not re.search(r"\w", words[0]) or (_flag(words[0]) and not re.search(r"/.*/|\.\w+$", words[0])) or _NUM.fullmatch(words[0]) or \
            (_HOLES.match(words[0]) and not re.match(r"\{\{\s*(study_cli|study_dir|sim_exe)", words[0])):
        return failed("no_program")
    n = _program_words(words)
    program, rows = list(words[:n]), _rows(words[n:])
    cwd = next((str(c["program_folder"]) for c in corrections if c.get("program_folder")), cwd)
    fixes = {int(c["i"]): c for c in corrections if isinstance(c.get("i"), (int, float))}
    for i, r in enumerate(rows, 1):
        c = fixes.get(i)
        if not c:
            continue
        if c.get("meaning") in r.can:
            r.meaning, r.unsure = c["meaning"], ""
        if c.get("name"):
            r.name = str(c["name"]).strip()
    # one run number, one results place; an input's name once, and never one of the app's
    seen: set = set()
    for i, r in enumerate(rows, 1):
        if r.meaning == "input":
            if not r.name:
                r.name = f"input_{i}"
            why = "same_name" if r.name in seen else "app_name" if r.name in RUN_BUILTINS + MC_BUILTINS else ""
            if why and r.pair:
                r.unsure = why
            elif why:
                r.meaning, r.unsure, r.args = "fixed", why, {"name": r.name}
            seen.add(r.name)
    number = next((r.value for r in rows if r.meaning == "run_number"), "")
    inputs = [r for r in rows if r.meaning == "input" and not (r.pair and r.unsure == "same_name")]
    where = _find(program, [r.file for r in inputs if r.file], cwd, folder)
    out_row = next((r for r in rows if r.meaning in ("results_folder", "results_file")), None)

    cmd = list(program)
    prog_i = _program_at(cmd)
    if where["folder"] and _parent(cmd[prog_i]) and os.path.normpath(_parent(cmd[prog_i])) in (os.path.normpath(where["folder"]), "."):
        cmd[prog_i] = re.split(r"[\\/]", cmd[prog_i])[-1]
    paired = False
    for r in rows:
        if r.meaning == "shell":
            continue
        if r.pair:
            if not paired:
                cmd.append("{{param_pairs}}")
            paired = True
        else:
            cmd += r.words()

    understood: List[Dict[str, Any]] = [{"i": 0, "typed": join(program), "meaning": "program", "args": {"program": cmd[prog_i]}, "changes": "never",
                                         "can": [], "put": join(cmd[:n])}]
    unsure: List[Dict[str, Any]] = []
    for i, r in enumerate(rows, 1):
        typed = join(r.typed)
        if r.meaning != "shell":
            args = {"name": r.name, "value": r.value, **({"file": r.file} if r.file else {})} if r.meaning == "input" else {"value": r.value} if r.value else {}
            understood.append({"i": i, "typed": typed, "meaning": r.meaning, "args": args, "changes": MEANINGS[r.meaning][0], "can": r.can,
                               "put": f"{r.name} {{{{{r.name}}}}}" if r.pair else join(r.words())})
        if r.unsure:
            a = {"typed": typed, **({"name": r.name} if r.name else {}), **r.args}
            unsure.append({"i": i, "typed": typed, "code": r.unsure, "args": a, "text": UNSURE[r.unsure].format(**a), "can": r.can})
    for u in understood:
        if u["meaning"] == "results_folder":              # J18: the folders as they will be, not an example of them
            of = _results(next((r for r in rows if r.meaning == "results_folder"), None), number, cwd)["folder"].replace("{{program_dir}}/", "")
            u["args"].update(first=of.replace("{{round}}", "1"), second=of.replace("{{round}}", "2"))
        u["text"] = MEANINGS[u["meaning"]][1].format(**{"name": "", **u["args"]}) + " - " + CHANGES[u["changes"]]
    told = {h for w in cmd for h in ph.names(w)}
    if not number and not told & {"run_index", "run_id", "results_file", "params_file", "param_pairs"}:
        unsure.append({"i": None, "typed": "", "code": "no_run_number", "args": {}, "text": UNSURE["no_run_number"], "can": []})
    if out_row is None and not told & {"results_dir", "results_file", "params_file"}:
        unsure.append({"i": None, "typed": "", "code": "no_results_folder", "args": {}, "text": UNSURE["no_results_folder"], "can": []})
    cols = [{"name": r.name, "value": values_reader.plain(float(r.value)) if _NUM.fullmatch(r.value) else r.value, "file": r.file or None, "vary": "ask", "i": rows.index(r) + 1}
            for r in inputs]
    for h in dict.fromkeys(h for w in cmd[n:] for h in ph.names(w)):       # a command with the app's own {{names}} pasted back
        if h not in RUN_BUILTINS + MC_BUILTINS and h not in {c["name"] for c in cols}:
            cols.append({"name": h, "value": None, "file": None, "vary": "ask", "i": None})
    ask: List[Dict[str, Any]] = []
    if not where["found"]:
        ask.append({"code": "program_folder", "args": {"program": cmd[prog_i], "folder": where["folder"]},
                    "text": f"{cmd[prog_i]} was not found{' in ' + where['folder'] if where['folder'] else ''}: which folder do you run it from?"})
    if cols:
        ask.append({"code": "kinds", "args": {"names": [c["name"] for c in cols]},
                    "text": "For each input that will vary: is it chosen, or must the answer hold in all its values?"})
    return {**blank, "program": {"words": cmd[:n], "name": re.split(r"[\\/]", cmd[prog_i])[-1], **where}, "command": cmd, "command_text": join(cmd), "columns": cols,
            "own_argument": [r.name for r in inputs if not r.pair] if paired else [],
            "results": _results(out_row, number, where["folder"]), "understood": understood, "unsure": unsure, "ask": ask}


def join(args: Sequence[str]) -> str:
    return " ".join(f'"{a}"' if re.search(r"\s", a) or not a else a for a in args)


# ------------------------------------------------------------------ the reading -> a study

SMALL_ROUND = 200                 # round 1 runs all of the sets up to this many (rule 4), else a spread of SPREAD
SPREAD = 50


def to_study(reading: Dict[str, Any], answers: Optional[Dict[str, Dict[str, Any]]] = None, name: str = "", base: Optional[se.Study] = None) -> se.Study:
    """The study the line says. answers: {input: {role: param | hold | ..., values: as typed, name?: another name}}; an
    input with no answer stays at its one value, its kind asked for when it gets a second (D5). base: the study in hand
    (its goal, outputs and rounds stay). study_edit.EditError when an answer cannot be read."""
    if reading.get("error") or not reading.get("command"):
        raise ValueError((reading.get("error") or {}).get("text") or ERRORS["empty"])
    d = se.new_study(name or "") if base is None else {**base}
    for c in reading["columns"]:
        a = (answers or {}).get(c["name"]) or {}
        d = _input(d, c["name"], a.get("role"), a.get("values"), c["value"], c["file"] or "")
        d = _assumed(d, c["name"], a)
    d = _with_run(d, reading["command"], reading["program"]["folder"], reading["results"])
    # an input the line gives an argument of its own (`-per {{per}}`) is not sent once more among the pairs
    lch, mine = d["launcher"], {c["name"] for c in reading["columns"]}
    was = lch.get("pairs_exclude") or []
    out = [*(n for n in ([was] if isinstance(was, str) else was) if n not in mine), *(reading.get("own_argument") or [])]
    if out:
        lch["pairs_exclude"] = out
    else:
        lch.pop("pairs_exclude", None)
    return d


def _assumed(d: se.Study, name: str, a: Dict[str, Any]) -> se.Study:
    """T3: the value an assumption is judged at, said with it: one of its values, or its only one."""
    if a.get("role") != "assume" or a.get("assumed") in (None, ""):
        return d
    vals = {values_reader.number_text(v) if isinstance(v, (int, float)) else str(v): v
            for v in values_reader.read(se.column(d, name)["text"], True)["values"]}
    v = vals.get(str(a["assumed"]).strip())
    return d if v is None else {**d, "assumed": {**(d.get("assumed") or {}), name: v}}


def _input(d: se.Study, name: str, role: Optional[str], values: Any, now: Any, file: str = "") -> se.Study:
    typed = str(values).strip() if values not in (None, "") else "" if now is None else str(now)
    if any(r["name"] == name for r in se.columns(d)):
        if role:
            d = se.set_role(d, name, role)
        if values not in (None, ""):
            d = se.set_values(d, name, typed, words=isinstance(now, str))
        return se.set_file(d, name, file) if file else d
    if role == "param" and isinstance(now, str):         # the line has a word here (`material steel`): words are its values, also one alone
        return se.set_role(se.add_column(d, name, None, typed, file), name, role)
    return se.add_column(d, name, role or None, typed, file)


def _with_run(d: se.Study, command: Sequence[str], folder: str, results: Dict[str, Any]) -> se.Study:
    lch = {**(d.get("launcher") or {}), "submit": list(command), "submit_mode": "run"}
    for k in ("run_as", "submit_returns", "poll", "cancel", "by_number", "local_workers"):        # a line pasted is run on this PC
        lch.pop(k, None)
    if folder:
        lch["workdir"] = {"folder": folder.replace("\\", "/")}
    else:
        lch.pop("workdir", None)
    res = {**(lch.get("results") or {}), "format": "csv_row", "pattern": results["pattern"]}
    # {{program_dir}} needs a program folder: none known yet - beside the study until it is said
    res["dir"] = results["folder"] if folder or "{{program_dir}}" not in results["folder"] else se.RESULTS["dir"]
    res.setdefault("clean", "ask")
    res.pop("relative", None)
    if results["relative"] and folder:
        res["relative"] = True
    d = {**d, "launcher": {**lch, "results": res}}
    if not d.get("history"):
        sets = 1
        for c in se.columns(d):
            sets *= (c["count"] or 1) if c["role"] in ("param", "option") else 1
        d["start"] = {**(d.get("start") or {}), "pick": {"how": "all"} if sets <= SMALL_ROUND else {"how": "spread", "n": SPREAD}}
    return se._template(d)


def build(program: str, names: Sequence[Any], folder: str = "", style: str = "pairs", results: str = "stat", name: str = "") -> Dict[str, Any]:
    """*Build it with me* (H1), no line at hand: the program, then the names -> {study, command, command_text, program,
    results}, the line written as they are filled. names: text or {name, role?, values?, file?}. style: pairs (`-per 7
    -perdata 3 name value ...`) | flags (`--name value`)."""
    words, bad = _words(_tidy(program or "")[0]) if (program or "").strip() else (["Program.exe"], None)
    if bad:
        raise ValueError(ERRORS["open_quote"].format(part=bad))
    words = words[: _program_words(words)]
    d = se.new_study(name)
    cols: List[Dict[str, Any]] = [{"name": x} if isinstance(x, str) else dict(x) for x in names]
    for c in cols:
        if str(c.get("name") or "").strip():
            d = se.add_column(d, c["name"], c.get("role") or None, c.get("values") or "", c.get("file") or "")
    sent = [r["name"] for r in se.columns(d) if r["role"] in ("param", "option", "hold", "assume")]
    where = _find(words, [], "", folder)
    i = _program_at(words)
    if where["folder"] and _parent(words[i]) and os.path.normpath(_parent(words[i])) in (os.path.normpath(where["folder"]), "."):
        words[i] = re.split(r"[\\/]", words[i])[-1]
    cmd = [*words, "-o", "{{results_dir}}", "-per", "{{run_index}}"]
    if style == "flags":
        for x in sent:
            cmd += ["--" + x, "{{" + x + "}}"]
    elif sent:
        cmd += ["-perdata", "{{param_count}}", "{{param_pairs}}"]
    res = _results(_Row([], "results_folder", value=results or "stat"), "", where["folder"])
    return {"study": _with_run(d, cmd, where["folder"], res), "command": cmd, "command_text": join(cmd),
            "program": {"words": words, "name": re.split(r"[\\/]", words[i])[-1], **where}, "results": res}
