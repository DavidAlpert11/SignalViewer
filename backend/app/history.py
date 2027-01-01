"""The app's side of a rig's history (svcore/history.py): the table in the app's folder, one row per checked recording -
kept when the automatic check runs (the app's Checks, `check --auto`), read for *what changed since last time* (OR-N4),
the trend of one kind of recording (OR-N5) and the baseline from good runs (OR-N3)."""
import os
from typing import Any, Dict, List, Optional

from svcore import history as hi


def table_path() -> str:
    from app import prefs
    return os.path.join(prefs.APP_DIR, "history.json")


_ROWS: Dict[str, Any] = {}                                # run id -> (the loaded run object, its row)


def row_of(store, run_id: str) -> Optional[Dict[str, Any]]:
    """a recording's row without its verdict (no row for what is not a file on the disk: a derived run, a live link);
    its numbers computed once per loaded run"""
    from app.thresholds import recording_of
    path = recording_of(store, run_id)
    if not path or not os.path.isfile(path):
        return None
    lr = store.get(run_id)
    got = _ROWS.get(run_id)
    names = [n for n, sg in lr.run.signals.items() if not sg.labels and not store.is_state(f"{run_id}/{n}")
             and getattr(sg.data, "dtype", None) is not None and sg.data.dtype.kind in "fiub"]
    # (the same signals still counted as values: one that is read as a state since then was still "above the good runs")
    hit = got[1] if got and got[0] is lr.run and got[2] == names else None
    if hit is not None and hit["path"] == os.path.abspath(path) and hit["mtime"] == os.path.getmtime(path):
        return dict(hit)
    row = {"path": os.path.abspath(path), "name": lr.name, "mtime": os.path.getmtime(path), "key": hi.kind_key(names),
           "stats": hi.summarize((n, lr.run.signals[n].data) for n in names)}
    for k in [k for k in list(_ROWS) if k not in store.runs]:  # closed files: their numbers go
        _ROWS.pop(k, None)
    _ROWS[run_id] = (lr.run, row, names)
    return dict(row)


def baseline_findings(row: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """OR-N3: findings for the signals outside what the good runs of this kind did"""
    if not row:
        return []
    g = lambda v: "%.4g" % v
    return [{"code": "baseline", "level": "warning", "t": None, "spans": [], "signals": [b["signal"]],
             "vals": {"sig": b["signal"], "value": g(b["value"]), "lo": g(b["lo"]), "hi": g(b["hi"]), "n": b["n"],
                      "side": b["side"]}}
            for b in hi.baseline(hi.of_kind(row["key"], table_path()), row["path"], row["stats"])]


def keep(row: Optional[Dict[str, Any]], found: List[Dict[str, Any]], n: int) -> Optional[Dict[str, Any]]:
    """the row with its verdict, kept in the table; `n`: how many things stand out in it (the one list)"""
    if not row:
        return None
    bad = [f for f in found if f.get("level") in ("error", "warning")]
    return hi.record({**row, "found": n, "errors": sum(f["level"] == "error" for f in bad), "warnings": sum(f["level"] == "warning" for f in bad),
                      "findings": sorted({hi.finding_key(f) for f in bad})}, table_path())


def since_last(store, run_id: str) -> Dict[str, Any]:
    """OR-N4 / OR-N5: this recording against the last one of its kind, the trend of its kind and when each finding
    began. Keeps this recording's row first when it has none yet (the check runs for it)."""
    row = row_of(store, run_id)
    if not row:
        return {"kept": False, "rows": [], "previous": None, "changes": [], "newFindings": [], "began": []}
    rows = hi.of_kind(row["key"], table_path())
    mine = next((r for r in rows if os.path.normcase(r["path"]) == os.path.normcase(row["path"])
                 and r.get("mtime") == row["mtime"]), None)
    if mine is None:
        from app.reportparts_health import checked
        checked(store, run_id)                           # keeps the row
        rows = hi.of_kind(row["key"], table_path())
        mine = next((r for r in rows if os.path.normcase(r["path"]) == os.path.normcase(row["path"])), None)
    prev = hi.previous(rows, row["path"])
    out: Dict[str, Any] = {"kept": True, "good": bool(mine and mine.get("good")), "goodNeeded": hi.GOOD_NEEDED,
                           "goodRuns": sum(1 for r in rows if r.get("good")),
                           "rows": [{k: r.get(k) for k in ("name", "path", "mtime", "found", "errors", "warnings", "good")} for r in rows],
                           "previous": None, "changes": [], "newFindings": [], "began": []}
    if mine is not None:
        upto = [r for r in rows if (r.get("mtime") or 0) <= (mine.get("mtime") or 0)]
        out["began"] = hi.began(upto if upto and upto[-1] is mine else upto + [mine])
    if prev is not None:
        out["previous"] = {"name": prev["name"], "path": prev["path"], "mtime": prev.get("mtime"), "seen": prev.get("seen"),
                           "exists": os.path.isfile(prev["path"])}
        out["changes"] = hi.changes(row["stats"], prev.get("stats") or {})
        before = set(map(hi.known_as, prev.get("findings") or []))
        out["newFindings"] = [k for k in (mine or {}).get("findings") or [] if hi.known_as(k) not in before]
    return out
