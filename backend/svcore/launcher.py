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

This file is the door: the code is in ``svcore/launch/``, in three parts that lean only on the ones before them -

* what to run:     ``basics`` (the round, its record, the settings), ``places`` (where results go), ``calls`` (commands, files, the program)
* running it:      ``processes`` (a run as a process, Stop now, the farm's queue), ``sending`` (a round sent, started and ended; last of all)
* what came back:  ``reading``, ``matching``, ``aside``, ``collected``, ``results`` (each run's state, the round's end and report), ``trial`` (a tried run counted in its round)

``launcher.X`` is the X of the part that has it, now and not as it was when this was loaded: also when a test puts something else there.
"""
from __future__ import annotations

import sys
from types import FunctionType, ModuleType
from typing import TYPE_CHECKING, Any, Dict, List

from svcore.launch import aside, basics, calls, collected, matching, places, processes, reading, results, sending, trial

if TYPE_CHECKING:
    from svcore.launch.aside import *        # noqa: F403
    from svcore.launch.basics import *       # noqa: F403
    from svcore.launch.calls import *        # noqa: F403
    from svcore.launch.collected import *    # noqa: F403
    from svcore.launch.matching import *     # noqa: F403
    from svcore.launch.places import *       # noqa: F403
    from svcore.launch.processes import *    # noqa: F403
    from svcore.launch.reading import *      # noqa: F403
    from svcore.launch.results import *      # noqa: F403
    from svcore.launch.sending import *      # noqa: F403
    from svcore.launch.trial import *        # noqa: F403
    # the names with _ are said one by one
    from svcore.launch.aside import _aside, _move_aside  # noqa: F401
    from svcore.launch.basics import _PROCS, _RUNNING, _STOPS, _TIMES, _inside, _read_record, _rel, _stat, _tail  # noqa: F401
    from svcore.launch.calls import _program_words  # noqa: F401
    from svcore.launch.places import _pattern_files, _result_files  # noqa: F401
    from svcore.launch.processes import _attempts, _end, _last_said, _run_command  # noqa: F401
    from svcore.launch.reading import _plain_names  # noqa: F401
    from svcore.launch.results import _round_lock  # noqa: F401


def _own(part: ModuleType) -> Dict[str, ModuleType]:
    """The names a part has of its own (not what it imports)."""
    return {k: part for k, v in vars(part).items() if not k.startswith("__") and not isinstance(v, ModuleType) and k != "annotations"
            and not (isinstance(v, (FunctionType, type)) and v.__module__ != part.__name__) and getattr(v, "__module__", None) != "typing"}


_HOME = {k: p for part in (basics, places, calls, processes, reading, matching, aside, collected, results, trial, sending) for k, p in _own(part).items()}
_WAS: Dict[str, List[Any]] = {}              # what a part had before something else was put there through the door


class _Door(ModuleType):
    def __getattr__(self, name: str) -> Any:
        if name not in _HOME:
            raise AttributeError(f"module {self.__name__!r} has no attribute {name!r}")
        return getattr(_HOME[name], name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name not in _HOME and not name.startswith("__"):
            raise AttributeError(f"no part of the launcher has {name!r}: put here, it would change nothing")
        if name not in _HOME:
            return super().__setattr__(name, value)
        _WAS.setdefault(name, []).append(getattr(_HOME[name], name))
        setattr(_HOME[name], name, value)

    def __delattr__(self, name: str) -> None:
        """What was put here is taken back: the part has what it had before (pytest 9.2 undoes a patch this way, as the name is not in this module's own dict)."""
        if not _WAS.get(name):
            raise AttributeError(f"nothing was put at {name!r} here")
        setattr(_HOME[name], name, _WAS[name].pop())


sys.modules[__name__].__class__ = _Door
