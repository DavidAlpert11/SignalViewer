"""numpy with one thread for its linear algebra. The estimates (steer.py) solve many small matrices, several requests at a time: with a thread a
core for each (OpenBLAS' own default) they wait for one another - six estimates of 150 runs took 46 s in the app and 0.5 s so, and Results stood on
*Finding the best...* for minutes. For the app's own processes: called where they begin (app/main.py, the command line), never by the package a
person imports into a program of his own.

Before numpy is loaded it is told by the variables it reads then, put back at once: a user's program that this one starts has its own threads, as it
had. Loaded already (the package brings it): the library is told itself."""
from __future__ import annotations

import ctypes
import glob
import os
import sys
from typing import Any, Iterator

NAMES = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS")


def load_numpy() -> None:
    ours = [k for k in NAMES if k not in os.environ]          # (one the user set is kept)
    if "numpy" in sys.modules:
        if len(ours) == len(NAMES):
            for lib, name in openblas("set_num_threads"):
                getattr(lib, name)(1)
        return
    os.environ.update(dict.fromkeys(ours, "1"))
    try:
        import numpy  # noqa: F401
    finally:
        for k in ours:
            os.environ.pop(k, None)


def openblas(what: str) -> Iterator[Any]:
    """(numpy's own OpenBLAS, the name of its function `what`); none: another library (macOS' Accelerate), or numpy was built here."""
    at = os.path.dirname(os.path.abspath(sys.modules["numpy"].__file__ or ""))
    for f in [*glob.glob(os.path.join(at + ".libs", "*openblas*")), *glob.glob(os.path.join(at, ".dylibs", "*openblas*"))]:
        try:
            lib = ctypes.CDLL(f)                              # (loaded already: the same one)
        except OSError:
            continue
        for name in (f"{pre}openblas_{what}{end}" for pre in ("scipy_", "") for end in ("64_", "")):
            if hasattr(lib, name):
                yield lib, name
                break
