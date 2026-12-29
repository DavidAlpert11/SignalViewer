"""The study file (W14, W15, W17, W18): one definition of a "one parameter set for many systems" question.

A study (``<name>.svstudy.json``, JSON, ``version: 1``, schema ``docs/dev/study.schema.json``) is built and
saved in the Sweeps panel; the same file drives the panel, the API (``/api/sweeps/*``) and the command line
(``python -m signalviewer.study``). It holds:

* ``tables``  - N sweep tables (paths or globs relative to the study file: new result files in the folder are
  picked up on the next open), each with its column roles, name mapping, active scenarios, constraints,
  objective and aggregation over scenarios;
* ``shared``  - the shared parameters S (one value chosen for all tables) and their matching tolerance;
* ``combine`` - how the tables' scores are combined (min of the worst table, or a Pareto front);
* ``search``  - the space new runs are proposed in (W15);
* ``next``    - the next-run settings (batch size counted in candidate values of S);
* ``launcher``- how runs are handed to the user's launcher application (W17);
* ``start``   - round 1 of a study that has no runs yet: a start grid and each table's scenarios (C1);
* ``demo``    - the smart-sweep demo's reference settings (W18);
* ``history`` - written by the app: each round's proposals and their state;
* ``workspace`` - what only the Sweeps area needs (C5): each table as the area shows it (its roles as set, the
  whole question, the view, merged tables' recipes) and the place last shown. The engine never reads it;
* ``not_counted``, ``by_number``, ``left_out``, ``gone_on_without`` - the user's choices about single rounds, lists of
  round numbers (``round_choice``); outside ``history``, which only the engine writes.

A study read from its file remembers what it read (``base``): ``save`` keeps what another program wrote since
(``svcore/study_merge.py``), and only one program runs a study at a time (``svcore/study_lock.py``).

Loading is backward compatible: unknown keys are kept (``extra``) and written back; missing keys take their
defaults. Nothing here computes anything - see ``svcore/sweeps_common.py`` (W14), ``next_sets.py`` (W15, EV0g),
``launcher.py`` (W17) and ``demo.py`` (W18).
"""
from __future__ import annotations

import dataclasses
import glob
import json
import os
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Set, Type, TypeVar

import numpy as np

from svcore import study_lock, study_merge
from svcore.atomic import atomic_write, read_text

STUDY_VERSION = 1
STUDY_SUFFIX = ".svstudy.json"
ROLES = ("shared", "scenario", "local", "output", "ignore", "mc_seed")     # mc_seed: the Monte Carlo seed (svcore/montecarlo.py)
REASONS = ("limits", "refine", "boundary", "explore", "gap", "start")
ROUND_CHOICES = study_merge.ROUND_CHOICES       # not_counted, by_number, left_out, gone_on_without
RUN_STATES = ("pending", "submitted", "done", "failed", "partly done")

T = TypeVar("T")


@dataclass
class Objective:
    expr: str = ""                     # an expression over the row's columns (svcore/formula.py syntax)
    sense: str = "min"                 # "min" | "max"
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TableSpec:
    id: str = ""                       # short, stable: used in run ids and file names
    name: str = ""                     # shown to the user
    paths: List[str] = field(default_factory=list)       # files or globs, relative to the study file
    rename: Dict[str, str] = field(default_factory=dict)  # this table's column -> the common name (mapping)
    roles: Dict[str, str] = field(default_factory=dict)   # common column name -> one of ROLES (missing: default)
    drop: Dict[str, List[Any]] = field(default_factory=dict)  # scenario column -> values left out (inactive)
    constraints: List[str] = field(default_factory=list)  # boolean expressions, all must hold
    objective: Objective = field(default_factory=Objective)
    aggregate: str = "worst"           # over scenarios: "worst" | "mean" | "median" | "p90" | "best" (SX5)
    sim_exe: str = ""                  # W17: this table's simulation program (launcher's {{sim_exe}})
    params_template: str = ""          # W17: inline template for one run's parameters file (overrides the launcher's)
    params_template_file: str = ""     # W17: or a template file, relative to the study file
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SharedParam:
    name: str = ""
    tolerance: float = 0.0             # 0 = exact value matching
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Combine:
    mode: str = "auto"                 # "auto" (same objective everywhere -> minworst, else pareto) | "minworst" | "pareto"
    weights: Dict[str, float] = field(default_factory=dict)   # table id -> weight on its min-max normalised score
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SearchParam:
    min: Optional[float] = None
    max: Optional[float] = None
    step: Optional[float] = None       # the smallest step a proposal may use
    values: Optional[List[float]] = None   # or an explicit list of allowed values
    integer: bool = False
    log: bool = False
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Search:
    params: Dict[str, SearchParam] = field(default_factory=dict)   # shared parameter -> its space
    constraints: List[str] = field(default_factory=list)          # on S itself, e.g. "Kp * Ki < 3"
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class NextSettings:
    batch: int = 20                    # candidate values of S per round (each expands to its runs in every table)
    mix: Dict[str, float] = field(default_factory=lambda: {"refine": 0.5, "boundary": 0.3, "gap": 0.2})
    folder: str = "next/round_{{round}}"   # relative to the study file
    columns: Optional[List[str]] = None    # None = the table's own input columns + run_id, reason, round
    format: str = "csv"                # "csv" | "xlsx"
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Results:
    glob: str = "results/{{table}}/{{run_id}}*"
    format: str = "csv_row"            # "csv_row" | "csv_series" | "json" | "loader"
    reduce: Dict[str, str] = field(default_factory=dict)      # csv_series: output -> expression over the series
    json_keys: Dict[str, str] = field(default_factory=dict)   # json: output -> key path ("a.b.c")
    converter: List[str] = field(default_factory=list)        # optional command: gets the path, prints one CSV row
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Status:
    failed_glob: str = ""              # a file that marks a failed run
    timeout_s: Optional[float] = None  # per round
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Launcher:
    params_template: str = ""          # inline text template ({{name}}, {{run_id}}, {{table}}, {{round}})
    params_template_file: str = ""     # or a file, relative to the study file
    params_name: str = ""              # default "{{table}}/{{run_id}}.xml" (".json" for a JSON template)
    submit: List[str] = field(default_factory=list)   # argument list (no shell): {{round_dir}} {{params_files}} {{sim_exe}} {{run_id}} {{params_file}}
    submit_mode: str = "round"         # "round" | "run"
    sim_exe: str = ""
    results: Results = field(default_factory=Results)
    status: Status = field(default_factory=Status)
    local_workers: Optional[int] = None    # set: a local process pool of that size runs `submit` per run
    run_as: str = ""                   # "wrapper": `submit` (round mode) is a sweep wrapper run on this PC, in the background
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Demo:
    sleep_ms: int = 30                 # added to each simulated run, to make the workers visible
    noise: float = 0.01                # relative seeded noise on the outputs (0 = off)
    seed: int = 1
    tolerance_pct: float = 0.5         # "reached the full-grid optimum" = within this % of it
    max_rounds: int = 12
    reference: str = "reference.json"  # the cached full-grid reference, next to the study
    start_grid: int = 4                # the start round: this many values per shared parameter
    scenarios: Dict[str, Dict[str, List[Any]]] = field(default_factory=dict)   # table -> scenario / local column -> values
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Start:
    """Round 1 of a study with no runs yet (any study, C1): per shared parameter how many values of its range
    (``grid``: a count for all, or parameter -> count) x each table's scenario / local columns' values."""
    grid: Any = 4                      # int (every parameter) or {param: n}
    scenarios: Dict[str, Dict[str, List[Any]]] = field(default_factory=dict)   # table -> scenario / local column -> values
    extra: Dict[str, Any] = field(default_factory=dict)

    def count(self, name: str) -> int:
        g = self.grid
        n = g.get(name, 4) if isinstance(g, dict) else g
        return max(1, int(n))


def no_nan(values: Dict[str, Any]) -> Dict[str, Any]:
    """A run's values as they are written: an input another design choice has is empty (null), never NaN - no program and no JSON reads
    that, and a round with one could not be started (B4)."""
    return {k: None if isinstance(v, float) and v != v else v for k, v in values.items()} if isinstance(values, dict) else values


@dataclass
class Proposal:
    run_id: str = ""
    table: str = ""
    values: Dict[str, Any] = field(default_factory=dict)   # the table's own input columns -> value
    reason: str = "refine"             # one of REASONS
    state: str = "pending"             # one of RUN_STATES
    extra: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.values = no_nan(self.values)


@dataclass
class Round:
    round: int = 0
    date: str = ""
    folder: str = ""
    proposals: List[Proposal] = field(default_factory=list)
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Study:
    version: int = STUDY_VERSION
    name: str = ""
    tables: List[TableSpec] = field(default_factory=list)
    shared: List[SharedParam] = field(default_factory=list)
    combine: Combine = field(default_factory=Combine)
    search: Search = field(default_factory=Search)
    next: NextSettings = field(default_factory=NextSettings)
    launcher: Launcher = field(default_factory=Launcher)
    start: Optional[Start] = None
    demo: Optional[Demo] = None
    history: List[Round] = field(default_factory=list)
    workspace: Optional[Dict[str, Any]] = None
    extra: Dict[str, Any] = field(default_factory=dict)
    path: str = ""                     # where it was read from (not saved)
    base: Optional[str] = field(default=None, repr=False, compare=False)   # E2: the file's text as read or last written (not saved)

    @property
    def folder(self) -> str:
        return os.path.dirname(os.path.abspath(self.path)) if self.path else os.getcwd()

    def table(self, tid: str) -> TableSpec:
        for t in self.tables:
            if t.id == tid:
                return t
        raise KeyError(f"No table '{tid}' in the study (tables: {', '.join(t.id for t in self.tables)}).")

    def table_files(self, t: TableSpec) -> List[str]:
        """The files of a table now: its globs expanded (relative to the study file), sorted, each once."""
        out: List[str] = []
        for p in t.paths:
            full = p if os.path.isabs(p) else os.path.join(self.folder, p)
            hits = sorted(glob.glob(full)) if any(c in p for c in "*?[") else ([full] if os.path.isfile(full) else [])
            out += [os.path.abspath(h) for h in hits if os.path.abspath(h) not in out]
        return out

    def start_plan(self) -> Optional[Start]:
        """The start round as the study says it: ``start`` first, else the demo's ``start_grid`` / ``scenarios``
        (studies written before C1); None when neither says the scenarios."""
        if self.start is not None:
            if not self.start.scenarios and self.demo is not None and self.demo.scenarios:
                # a start block written only for its grid or its pick (EV1) keeps the demo's scenarios
                return Start(grid=self.start.grid, scenarios=self.demo.scenarios, extra=self.start.extra)
            return self.start
        if self.demo is not None and self.demo.scenarios:
            return Start(grid=int(self.demo.start_grid), scenarios=self.demo.scenarios)
        return None

    def pending(self) -> List[Proposal]:
        return [p for r in self.history for p in r.proposals if p.state in ("pending", "submitted")]


def round_choice(study: Any, key: str) -> Set[int]:
    """The rounds (by number) of one of the study's choices about its rounds (ROUND_CHOICES), read safely: `study` a
    Study or its dict; a choice not made, or a value that is no list of numbers, is the empty set."""
    d = study if isinstance(study, dict) else getattr(study, "extra", None) or {}
    v = d.get(key)
    return {int(k) for k in v if isinstance(k, (int, float)) and not isinstance(k, bool) and k == int(k)} if isinstance(v, list) else set()


def by_column(study: Any, key: str) -> Dict[str, Any]:
    """T3: a column -> value choice of the study's top level (`assumed`, `prefer`), read safely."""
    d = study if isinstance(study, dict) else getattr(study, "extra", None) or {}
    v = d.get(key)
    return {str(c): x for c, x in v.items() if x is not None and not isinstance(x, (dict, list))} if isinstance(v, dict) else {}


def set_round_choice(s: Study, key: str, k: int, on: bool) -> None:
    """One round into (or out of) a choice; an empty list leaves the file."""
    if key not in ROUND_CHOICES:
        raise ValueError(f"'{key}' is no choice about a round (one of: {', '.join(ROUND_CHOICES)}).")
    now = round_choice(s, key)
    now = now | {k} if on else now - {k}
    if now:
        s.extra[key] = sorted(now)
    else:
        s.extra.pop(key, None)


# U1: a round proposed to be run at once is written with the mark `sent`: one that was cut off before its first run started (the
# disk full, the power gone) is known from one that *Only write the files* left for the user, and is not passed over
TO_SEND: "ContextVar[bool]" = ContextVar("to_send", default=False)


def sent_mark() -> Dict[str, Any]:
    return {"sent": True} if TO_SEND.get() else {}


def forget_choices(s: Study, k: Optional[int] = None) -> None:
    """The choices about round k (it is sent anew under the same number), or about every round (Start over)."""
    if k is None:
        s.extra.pop("tables_not_counted", None)              # (the ready tables themselves stay: they are not rounds)
    for key in ROUND_CHOICES:
        if k is None:
            s.extra.pop(key, None)
        elif key in s.extra:
            set_round_choice(s, key, k, False)


def run_index(p: Proposal) -> Optional[int]:
    """A2: the run's number in the whole study ({{run_index}}, e.g. a program's `-per`), None before it has one."""
    i = p.extra.get("run_index")
    return i if isinstance(i, int) and not isinstance(i, bool) and i >= 1 else None


def same_cell(v: Any) -> str:
    """A value as it is compared, wherever combinations are: a number as a number (4, 4.0 and "4" are one), else the word; nothing - a value an input does not
    have, because another design choice has it - is nothing, however it is held (None, NaN, an empty cell)."""
    if v is None or isinstance(v, str) and not v.strip() or isinstance(v, (float, np.floating)) and v != v:
        return ""
    if isinstance(v, (bool, np.bool_)):
        return repr(bool(v))
    try:
        return repr(round(float(v), 9) + 0.0)
    except (TypeError, ValueError):
        return repr(str(v))


def same_values(values: Mapping[str, Any]) -> Any:
    """THE key of a combination, a run's values with it: an input that says nothing is not in it, said or not."""
    return tuple(sorted((str(c), k) for c, v in values.items() if (k := same_cell(v))))


def same_run(p: Proposal) -> Any:
    """What makes two runs of a round one: the table and every value sent - set, scenario, seed."""
    return p.table, same_values(p.values)


def once(r: Round) -> int:
    """Each run of a round once, the first of them (its number, its place) with the furthest state; returns how many went."""
    had: Dict[Any, Proposal] = {}
    order = ("done", "failed", "submitted", "pending")
    for p in r.proposals:
        first = had.setdefault(same_run(p), p)
        if first is not p and p.state in order and (first.state not in order or order.index(p.state) < order.index(first.state)):
            first.state = p.state
    n = len(r.proposals) - len(had)
    if n:
        r.proposals = list(had.values())
    return n


def add_round(s: Study, r: Round) -> int:
    """The one way a round comes into the history, whoever chose its runs: one combination, scenario and seed is in it once,
    and every run has its number; one that is run at once is marked `sent`. Returns how many were there twice."""
    n = once(r)
    r.extra.update(sent_mark())
    s.history.append(r)
    assign_run_indices(s)
    return n


def assign_run_indices(s: Study) -> int:
    """A2: every run of the study gets `run_index` - an integer from 1, unique in the study, kept with the run (in its
    `extra`, never in its values: they make its run_id and its table row). A run keeps its number for good (a rerun,
    later rounds); runs without one (a new round, a study written before A2) get the next numbers in history order -
    an old study gets the same numbers every time. A number used twice (a file edited by hand) is given again to the
    later run. Returns how many runs got a number."""
    seen: set = set()
    todo: List[Proposal] = []
    for r in s.history:
        for p in r.proposals:
            i = run_index(p)
            if i is None or i in seen:
                todo.append(p)
            else:
                seen.add(i)
    nxt = max(seen, default=0) + 1
    for p in todo:
        p.extra["run_index"] = nxt
        nxt += 1
    return len(todo)


# ------------------------------------------------------------------ dict <-> dataclass (unknown keys kept)

_NESTED: Dict[Any, Dict[str, Any]] = {}


def _field_types(cls) -> Dict[str, Any]:
    if cls not in _NESTED:
        import typing
        _NESTED[cls] = typing.get_type_hints(cls)
    return _NESTED[cls]


def _build(tp: Any, v: Any) -> Any:
    import typing
    origin = typing.get_origin(tp)
    args = typing.get_args(tp)
    if origin is typing.Union:                       # Optional[X]
        inner = [a for a in args if a is not type(None)]
        return None if v is None else _build(inner[0], v)
    if dataclasses.is_dataclass(tp) and isinstance(tp, type):
        return from_dict(tp, v if isinstance(v, dict) else {})
    if origin in (list, List) and args and isinstance(args[0], type) and dataclasses.is_dataclass(args[0]):
        item: Any = args[0]
        return [from_dict(item, x if isinstance(x, dict) else {}) for x in (v or [])]
    if origin in (dict, Dict) and len(args) == 2 and isinstance(args[1], type) and dataclasses.is_dataclass(args[1]):
        val: Any = args[1]
        return {k: from_dict(val, x if isinstance(x, dict) else {}) for k, x in (v or {}).items()}
    return v


_NOT_SAVED = ("extra", "path", "base")


def from_dict(cls: Type[T], d: Dict[str, Any]) -> T:
    """A dataclass from a dict: known keys typed (nested blocks too), missing keys defaulted, unknown kept in `extra`."""
    hints = _field_types(cls)
    kw: Dict[str, Any] = {}
    extra: Dict[str, Any] = {}
    for k, v in d.items():
        if k in hints and k not in _NOT_SAVED:
            kw[k] = _build(hints[k], v)
        else:
            extra[k] = v
    obj = cls(**kw)
    if "extra" in hints:
        obj.extra = extra   # type: ignore[attr-defined]
    return obj


# optional blocks written only when there (a study without them stays as it was: older versions read it unchanged)
_OMIT_NONE = ("start", "workspace")


def to_dict(obj: Any) -> Any:
    """Back to plain JSON values, the unknown keys of `extra` written where they were."""
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        out: Dict[str, Any] = {}
        for f in dataclasses.fields(obj):
            if f.name in _NOT_SAVED or (f.name in _OMIT_NONE and getattr(obj, f.name) is None):
                continue
            out[f.name] = to_dict(getattr(obj, f.name))
        out.update(getattr(obj, "extra", {}) or {})
        return out
    if isinstance(obj, list):
        return [to_dict(x) for x in obj]
    if isinstance(obj, dict):
        return {k: to_dict(v) for k, v in obj.items()}
    return obj


def defaults() -> Study:
    return Study()


def parse(text: str, path: str = "") -> Dict[str, Any]:
    """A study file's text as plain JSON; what is wrong with it is said in words."""
    try:
        d = json.loads(text, parse_constant=lambda c: None if c == "NaN" else float(c))      # (NaN: a file written before B4)
    except json.JSONDecodeError as e:    # RB-1: the file and where, not "Expecting property name enclosed in double quotes"
        name = os.path.basename(path) if path else "study"
        raise ValueError(f"The file {name} is not a valid study: it is cut off or damaged at line {e.lineno}, column {e.colno} "
                         f"({e.msg}). Use an earlier copy of it.") from None
    if not isinstance(d, dict):
        raise ValueError("A study file holds one JSON object.")
    return d


def _quote_names(s: Study) -> None:
    """A goal that is a column's bare name, with a space or a unit ("miss [m]"), as a file of before has it: written as the formulas
    read it. (A limit on such a name is read as it is: formula.parse_rows.)"""
    from svcore.formula import ref
    for t in s.tables:
        name = str(t.objective.expr or "").strip()
        if name in {*t.roles, *t.rename.values(), *(p.name for p in s.shared)} and ref(name) != name:
            t.objective.expr = ref(name)


def _version(d: Dict[str, Any]) -> None:
    v = d.get("version", STUDY_VERSION)
    if isinstance(v, str) and v.strip() == str(STUDY_VERSION):                  # (A9: typed by hand, not a newer file)
        raise ValueError(f'The study says "version": "{v}", in quotes: write "version": {STUDY_VERSION}.')
    if not isinstance(v, int):
        raise ValueError(f'The study says "version": {json.dumps(v)}: write "version": {STUDY_VERSION}.')
    if v > STUDY_VERSION:
        raise ValueError(f"This study file is version {v}; this Signal Viewer reads version {STUDY_VERSION}. "
                         "Update Signal Viewer to open it.")


def loads(text: str, path: str = "") -> Study:
    d = parse(text, path)
    _version(d)
    s = from_dict(Study, d)
    _quote_names(s)
    s.version = STUDY_VERSION
    s.path = path
    for r in s.history:                              # sent twice before add_round: counted once everywhere
        if len({p.run_id for p in r.proposals}) < len(r.proposals):
            once(r)
    return s


def load(path: str) -> Study:
    text = read_text(path)                                   # read_text: also while a save renames it (Windows)
    d = parse(text, path)
    _version(d)
    from svcore import study_check
    study_check.refuse(d, os.path.basename(path))             # A8: a wrong type is said here, not as an error further on
    s = loads(text, os.path.abspath(path))
    s.base = text
    return s


def dumps(s: Study) -> str:
    return json.dumps(to_dict(s), indent=2, ensure_ascii=False)


def _plain(text: str) -> Dict[str, Any]:
    """A study file's text as `save` would write it (the defaults filled in), to compare with another copy."""
    return to_dict(loads(text))


def _take_outside(s: Study, now: str) -> None:
    """What another program wrote since `s` was read, taken into `s` (the same object, its rounds and runs too: the
    engine holds them). A setting changed on both sides: the file's - the user typed it while the engine ran."""
    merged, _ = study_merge.merge(_plain(s.base or "{}"), to_dict(s), _plain(now), prefer="theirs", rounds="engine")
    new = from_dict(Study, merged)
    mine = {r.round: r for r in s.history}
    rounds: List[Round] = []
    for r in new.history:
        old = mine.get(r.round)
        if old is None:
            rounds.append(r)
            continue
        runs = {p.run_id: p for p in old.proposals}
        for p in r.proposals:
            if p.run_id in runs:
                runs[p.run_id].__dict__.update(p.__dict__)
        old.proposals[:] = [runs.get(p.run_id, p) for p in r.proposals]
        old.date, old.folder, old.extra = r.date, r.folder, r.extra
        rounds.append(old)
    s.history[:] = rounds
    for f in dataclasses.fields(Study):
        if f.name not in ("history", "path", "base"):
            setattr(s, f.name, getattr(new, f.name))


def save(s: Study, path: Optional[str] = None) -> str:
    """Written whole and then renamed into place (a crash never leaves half a study). A study that was read from this
    file keeps what another program wrote there since (E2): the rounds of both, a setting changed on one side."""
    target = os.path.abspath(path or s.path)
    if not target:
        raise ValueError("No path to save the study to.")
    with study_lock.writing(target):
        if s.base is not None and s.path and os.path.abspath(s.path) == target:
            try:
                now = read_text(target)
                if now != s.base:
                    _take_outside(s, now)
            except (OSError, ValueError):
                pass                                         # gone or damaged meanwhile: written again whole
        text = dumps(s)
        atomic_write(target, text, newline="\n")
    s.path, s.base = target, text
    return target


def near_path(p: Any, home: str) -> Any:
    """A full path inside the folder `home` (the study's) or beside it, written from there: the study and its files moved
    together to another disk or system are found. Anything else - farther, another drive, already relative - as it is."""
    if not isinstance(p, str) or "{{" in p or not os.path.isabs(p):
        return p
    try:
        rel = os.path.relpath(p, home).replace(os.sep, "/")
    except ValueError:                                       # another drive
        return p
    up = os.path.dirname(home)
    if rel.startswith("..") and (rel == ".." or rel.startswith("../..") or up == os.path.dirname(up)):     # farther than beside, or the disk's root
        return p
    return rel


def near_paths(d: Dict[str, Any], path: str) -> Dict[str, Any]:
    """The study as it is written into `path`: the files it names that are inside its folder or beside it, from there
    (tables, ready tables, parameters templates, the program, the results folder). `d` is not changed."""
    if not path or not isinstance(d, dict):
        return d
    home = os.path.dirname(os.path.abspath(path))

    def block(b: Dict[str, Any]) -> Dict[str, Any]:
        return {**b, **{k: near_path(b[k], home) for k in ("params_template_file", "sim_exe") if k in b}}

    out = dict(d)
    if isinstance(d.get("tables"), list):
        out["tables"] = [({**block(t), "paths": [near_path(x, home) for x in t["paths"]]} if isinstance(t.get("paths"), list) else block(t))
                         if isinstance(t, dict) else t for t in d["tables"]]
    if isinstance(d.get("ready_tables"), list):
        out["ready_tables"] = [{**x, "path": near_path(x["path"], home)} if isinstance(x, dict) and "path" in x else x for x in d["ready_tables"]]
    lch = d.get("launcher")
    if isinstance(lch, dict):
        lch = block(lch)
        res = lch.get("results")
        if isinstance(res, dict) and isinstance(res.get("dir"), str):
            parts = res["dir"].replace("\\", "/").split("/")
            i = next((i for i, x in enumerate(parts) if "{{" in x), len(parts))        # the whole folders before a placeholder
            head = "/".join(parts[:i])
            rel = near_path(head, home)
            if rel != head:
                lch["results"] = {**res, "dir": "/".join(["{{study_dir}}", *([] if rel == "." else [rel]), *parts[i:]])}
        out["launcher"] = lch
    return out


def portable(d: Dict[str, Any], path: str, was: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The paths written from the study's own folder (`near_paths`), and the program's folder from it when it is inside
    it or beside it (`{{study_dir}}/../bin`): copied together, the copy runs its own program. The program's folder only
    when chosen now - was: the study before, whose folder stays as it says."""
    d = near_paths(d, path)
    def folder(x: Any) -> Any:
        wd = ((x or {}).get("launcher") or {}).get("workdir")
        return wd.get("folder") if isinstance(wd, dict) else None
    f = folder(d)
    if not path or not isinstance(f, str) or not os.path.isabs(f) or (was is not None and folder(was) == f):
        return d
    home = os.path.dirname(os.path.abspath(path))
    try:
        rel = os.path.relpath(f, home).replace(os.sep, "/")
    except ValueError:                                       # another drive
        return d
    up = os.path.dirname(home)
    if rel == ".." or rel.startswith("../../") or up == os.path.dirname(up):       # farther than beside, or the disk's root
        if rel.startswith(".."):
            return d
    new = "{{study_dir}}" if rel == "." else "{{study_dir}}/" + rel
    return {**d, "launcher": {**d["launcher"], "workdir": {**d["launcher"]["workdir"], "folder": new}}}


def save_edits(path: str, mine: Dict[str, Any], base: Optional[Dict[str, Any]], prefer: Optional[str] = None,
               was: str = "", rounds: str = "") -> Dict[str, Any]:
    """The page's save: its copy `mine`, edited from `base` (the file as the page read it), over the file as it is now.
    The file's rounds stay (only the engine writes rounds) and so does each setting changed outside; changed on both
    sides and no `prefer` ("mine" / "theirs"): nothing is written and `conflicts` names the keys. No base, or no file:
    written as it is (a new file, or another one the user chose to replace: one with rounds is kept beside it, `kept`).
    *Save as*: `was` the study's file until now, `rounds` what goes to the new place (svcore/study_move.py)."""
    target = os.path.abspath(path)
    plan = None
    if was and os.path.isfile(was) and os.path.normcase(os.path.abspath(was)) != os.path.normcase(target):
        from svcore import study_move
        mine, plan = study_move.plan(was, target, mine, rounds)
        study_move.check(plan)
    with study_lock.writing(target):
        mine = portable(mine, target, base)
        base = near_paths(base, target) if base is not None else None          # (compared as they are written)
        s = loads(json.dumps(mine), target)
        try:
            now = read_text(target) if base is not None else None
            theirs = near_paths(_plain(now), target) if now is not None else None
        except (OSError, ValueError):
            now = theirs = None
        if theirs is not None and base is not None:
            merged, conflicts = study_merge.merge(_plain(json.dumps(base)), to_dict(s), theirs, prefer=prefer or "mine")
            if conflicts and prefer is None:
                return {"path": target, "saved": False, "conflicts": conflicts}
            s = loads(json.dumps(merged), target)
            s.base = now
        kept = _keep_old(target, s) if base is None else None
        if kept:                                             # the folders are the old one's: the new one has its own from now
            from svcore import launcher
            s.path = target
            s = launcher.claimed(s)[0]
        if base is None and not kept:
            s = own_folders(s, target)
        if plan is not None:                                  # first the files: a study never points at what is not there
            from svcore import study_move
            study_move.carry_out(plan)
        save(s)
        if plan is not None and plan.rounds == "take":
            from svcore import launcher
            launcher.mark_folders(s)
        return {"path": target, "saved": True, "conflicts": [], "study": to_dict(s), **({"kept": kept} if kept else {})}


def own_folders(s: Study, target: str) -> Study:
    """A study with no round yet, reading where a new one does, about to be written beside another's rounds: it takes
    folders of its own, so it never counts them (A1; launcher.claimed, which a round's send asks too)."""
    from svcore import study_templates
    if s.history or not all(p == study_templates.NEW_PATHS.format(t.id) for t in s.tables for p in t.paths):
        return s
    from svcore import launcher
    s.path = target
    return launcher.claimed(s)[0]


def _keep_old(target: str, new: Study) -> Optional[str]:
    """Another study is about to be written over one that has rounds (a new one saved under its name): the old one is kept
    beside it - its rounds are days of runs, and nothing else knows them. Its new path, or None: nothing to keep."""
    try:
        text = read_text(target)
        rounds = json.loads(text).get("history") or []
    except (OSError, ValueError, AttributeError):
        return None
    mine = {(r.round, r.date) for r in new.history}
    if all((r.get("round"), r.get("date") or "") in mine for r in rounds):
        return None
    stem = target[: -len(STUDY_SUFFIX)] if target.endswith(STUDY_SUFFIX) else target
    n = 1
    while os.path.exists(to := f"{stem} (before{'' if n == 1 else f' {n}'}){STUDY_SUFFIX}"):
        n += 1
    atomic_write(to, text, newline="\n")
    try:                                                     # its results stay its own: the new study takes other folders
        from svcore import launcher, loop
        old = load(to)
        launcher.folders_follow(old, target)
        loop.progress_follows(old, target)
    except Exception:                                        # noqa: BLE001 - a study too old or damaged to read: its file is kept all the same
        pass
    return to


def stamp(path: str) -> str:
    """The file's version on the disk (its time and size): another one when anyone wrote it. "" when it is not there."""
    try:
        st = os.stat(path)
        return f"{st.st_mtime_ns}-{st.st_size}"
    except OSError:
        return ""
