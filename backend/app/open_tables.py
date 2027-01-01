"""The tables the Sweeps area has open. The dicts change only under `_BACK`, which is never held while a file is read: reading
one again takes that table's own lock, so that a request for another table does not wait."""
import os
import threading
from collections import OrderedDict
from typing import Any, Dict, NoReturn

from app.common import fail
from svcore import sweep

_TABLES: "OrderedDict[str, Dict]" = OrderedDict()
MAX_TABLES = 12                      # ... with their rows in memory; more are open all the same (_AWAY)
_AWAY: Dict[str, Dict] = {}          # an open table whose rows were let go: everything of it but them, to read it again when it is asked for
_BACK = threading.RLock()
_READING: Dict[str, Any] = {}        # table -> the lock of whoever reads it again


def _recipe(t: Dict) -> Dict:
    """How a table was made: a merged table's recipe, or its file with what was merged into it in place."""
    r = t.get("recipe") or {}
    if "merge" in r:
        return r
    return {"path": t.get("path") or "", **({"read": r["read"]} if r.get("read") else {}), "merged": [{"path": m["path"], "keys": m["keys"], "prefer": m["prefer"]} for m in t.get("merged", [])]}


def _gone() -> NoReturn:
    fail(404, "This table is no longer open - open it again.")


def _get(tid: str) -> Dict:
    """An open table. How many are open is nobody's concern: one whose rows were let go is read again here, as it was made (its recipe) - a person's
    fourteenth table must not cost them the decision in the first."""
    with _BACK:
        t = _TABLES.get(tid)
        if t is not None:
            _TABLES.move_to_end(tid)
            return t
        if tid not in _AWAY:
            _gone()
        one = _READING.setdefault(tid, threading.Lock())
    try:
        with one:                                              # (two who ask for one table: it is read once)
            with _BACK:
                t, away = _TABLES.get(tid), _AWAY.get(tid)
            if t is None:
                if away is None:
                    _gone()
                try:
                    df = sweep.build(_recipe(away))
                except Exception as e:                         # (its file is gone, or is another one now)
                    fail(400, f"Could not read the table again: {e}")
                with _BACK:
                    if _AWAY.get(tid) is away:                 # still open, and as it was: not closed or made anew while it was read
                        t = _TABLES[tid] = {**away, "df": df}
                        del _AWAY[tid]
                        _let_go()
                    else:
                        t = _TABLES.get(tid)
                        if t is None:
                            _gone()
    finally:
        with _BACK:
            _READING.pop(tid, None)
    return t


def _about(tid: str) -> Dict:
    """What an open table is, its rows in memory or not; {}: none."""
    with _BACK:
        return _TABLES.get(tid) or _AWAY.get(tid) or {}


def _keep(tid: str, table: Dict) -> None:
    """A table opened, or opened anew under its id."""
    with _BACK:
        _TABLES[tid] = table
        _AWAY.pop(tid, None)
        _let_go()


def _let_go() -> None:
    """The rows of the tables asked for longest ago, out of memory - only of those that can be read again from their files. Under `_BACK`."""
    def again(t: Dict) -> bool:
        files = sweep.recipe_files(_recipe(t))
        return bool(files) and all(os.path.exists(f) for f in files)
    for tid in [t for t in list(_TABLES)[:-1] if len(_TABLES) > MAX_TABLES and again(_TABLES[t])][:max(0, len(_TABLES) - MAX_TABLES)]:
        t = _TABLES.pop(tid)
        _AWAY[tid] = {k: t[k] for k in ("path", "stat", "stats", "recipe", "merged") if k in t}


def _drop(tid: str) -> None:
    with _BACK:
        _TABLES.pop(tid, None)
        _AWAY.pop(tid, None)
