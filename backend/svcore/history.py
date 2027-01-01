"""The history of a rig (OR-N4 / OR-N5 / OR-N3): every recording the app (or `check --auto`) checked, kept as one row of a
small local table - its verdict and each signal's key numbers - so that

  * a file with the same signals as one opened before is told what changed against it, by itself (OR-N4);
  * the rows of one kind of recording read as a trend: which finding began when (OR-N5);
  * recordings marked good make a baseline - "outside what your good runs did" (OR-N3).

Recordings with the same numeric signal names are one kind (their `key`). One row per recording (its path): checked
again, its row is replaced (its *good* mark kept). The table is a JSON file in the app's folder; nothing leaves it."""
import hashlib
import json
import os
import threading
import time
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

KIND = "signalviewer.history"
MAX_ROWS = 500
MAX_SIGNALS = 200
GOOD_NEEDED = 3                          # a baseline needs at least this many good runs
_LOCK = threading.Lock()


def kind_key(names: Iterable[str]) -> str:
    """recordings with the same numeric signals are one kind (one rig, one test)"""
    return hashlib.sha1("\n".join(sorted(names)).encode("utf-8")).hexdigest()[:12]


# a finding that got a truer code of its own, by the code it was said with up to 1.62: what was saved then (this table, a results
# file, a script that reads `check --auto`) still meets it
WAS = {"noSamples": "nonFinite"}


def known_as(key: str) -> str:
    """A finding's key (code|signals), or its code alone, as it was kept before its code was split."""
    code, bar, rest = key.partition("|")
    return WAS.get(code, code) + bar + rest


def finding_key(f: Dict[str, Any]) -> str:
    return "%s|%s" % (f.get("code"), ",".join(sorted(f.get("signals") or [])))


def summarize(signals: Iterable[Tuple[str, np.ndarray]]) -> Dict[str, List[Optional[float]]]:
    """each signal's [mean, std, min, max] on all its samples"""
    out: Dict[str, List[Optional[float]]] = {}
    for name, y in signals:
        if len(out) >= MAX_SIGNALS:
            break
        a = np.asarray(y, dtype=np.float64)
        ok = np.isfinite(a)
        if not ok.all():
            a = a[ok]
        if not len(a):
            continue
        out[name] = [float("%.6g" % v) for v in (np.mean(a), np.std(a), np.min(a), np.max(a))]
    return out


_READ: Dict[str, Tuple[Tuple[int, int], List[Dict[str, Any]]]] = {}


def load(path: str) -> List[Dict[str, Any]]:
    """the table's rows (read again only when the file changed)"""
    try:
        st = os.stat(path)
        stamp = (st.st_size, st.st_mtime_ns)
        if path in _READ and _READ[path][0] == stamp:
            return [dict(r) for r in _READ[path][1]]
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return []
    rows = d.get("rows") if isinstance(d, dict) else None
    rows = [r for r in rows if isinstance(r, dict) and r.get("path") and r.get("key")] if isinstance(rows, list) else []
    _READ[path] = (stamp, rows)
    return [dict(r) for r in rows]


def _save(rows: List[Dict[str, Any]], path: str) -> None:
    from svcore.atomic import write_text
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    write_text(path, json.dumps({"kind": KIND, "version": 1, "rows": rows[-MAX_ROWS:]}, ensure_ascii=False) + "\n")


def _same(a: str, b: str) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def record(row: Dict[str, Any], path: str) -> Dict[str, Any]:
    """keep a recording's row (replacing its earlier one, its *good* mark kept); the row as kept"""
    with _LOCK:
        rows = load(path)
        old = next((r for r in rows if _same(r["path"], row["path"])), None)
        if old and all(old.get(k) == row.get(k) for k in ("mtime", "key", "errors", "warnings", "findings")):
            return old                                    # checked again, nothing new: the file is not written
        row = {**row, "seen": time.time(), "good": bool(old and old.get("good"))}
        rows = [r for r in rows if not _same(r["path"], row["path"])] + [row]
        try:
            _save(rows, path)
        except OSError:
            pass                                          # a read-only home: the history is a help, never a failure
    return row


def mark_good(recording: str, good: bool, path: str) -> bool:
    with _LOCK:
        rows = load(path)
        hit = False
        for r in rows:
            if _same(r["path"], recording):
                r["good"] = bool(good)
                hit = True
        if hit:
            _save(rows, path)
    return hit


def of_kind(key: str, path: str) -> List[Dict[str, Any]]:
    """the rows of one kind, oldest recording first (by the file's time: the order the tests were made)"""
    return sorted((r for r in load(path) if r["key"] == key), key=lambda r: (r.get("mtime") or 0, r.get("seen") or 0))


def previous(rows: Sequence[Dict[str, Any]], recording: str) -> Optional[Dict[str, Any]]:
    """the recording of this kind checked last before this one (another file)"""
    others = [r for r in rows if not _same(r["path"], recording)]
    return max(others, key=lambda r: r.get("seen") or 0) if others else None


def changes(cur: Dict[str, List[Optional[float]]], prev: Dict[str, List[Optional[float]]], top: int = 3) -> List[Dict[str, Any]]:
    """the signals whose mean moved most against the earlier recording - by more than their own spread"""
    found: List[Tuple[float, Dict[str, Any]]] = []
    for name, c in cur.items():
        p = prev.get(name)
        if not p or c[0] is None or p[0] is None:
            continue
        d = float(c[0]) - float(p[0])
        span = max(abs(float(p[3] or 0) - float(p[2] or 0)), abs(float(c[3] or 0) - float(c[2] or 0)))
        scale = max(float(p[1] or 0), float(c[1] or 0), 1e-3 * span, 1e-12)
        if abs(d) >= scale and abs(d) > 0.01 * max(span, abs(float(p[0])), 1e-12):
            found.append((abs(d) / scale, {"signal": name, "delta": d, "prev": p[0], "cur": c[0]}))
    found.sort(key=lambda x: -x[0])
    return [x[1] for x in found[:top]]


def began(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """each finding of the latest recording and the recording it began in (the first of its unbroken streak)"""
    if not rows:
        return []
    last = rows[-1]
    out = []
    for k in last.get("findings") or []:
        first = last
        for r in reversed(rows[:-1]):
            if known_as(k) not in map(known_as, r.get("findings") or []):
                break
            first = r
        out.append({"finding": k, "since": first["name"], "sincePath": first["path"], "runs": sum(1 for r in rows if known_as(k) in map(known_as, r.get("findings") or []))})
    return out


def baseline(rows: Sequence[Dict[str, Any]], recording: str, cur: Dict[str, List[Optional[float]]]) -> List[Dict[str, Any]]:
    """OR-N3: each signal against what the good runs of its kind did - its extremes beyond theirs by a tenth of their
    range, or its mean outside their means by half their spread. Needs GOOD_NEEDED good runs (not this one)."""
    good = [r for r in rows if r.get("good") and not _same(r["path"], recording)][-20:]
    if len(good) < GOOD_NEEDED:
        return []
    out = []
    for name, c in cur.items():
        g = [r["stats"][name] for r in good if name in (r.get("stats") or {})]
        if len(g) < GOOD_NEEDED or c[0] is None:
            continue
        lo, hi = min(x[2] for x in g), max(x[3] for x in g)
        span = max(hi - lo, 1e-12)
        mlo, mhi = min(x[0] for x in g), max(x[0] for x in g)
        sd = max(x[1] for x in g)
        if c[3] is not None and c[3] > hi + 0.1 * span:
            out.append({"signal": name, "side": "above", "value": c[3], "lo": lo, "hi": hi, "n": len(g)})
        elif c[2] is not None and c[2] < lo - 0.1 * span:
            out.append({"signal": name, "side": "below", "value": c[2], "lo": lo, "hi": hi, "n": len(g)})
        elif not (mlo - 0.5 * sd <= c[0] <= mhi + 0.5 * sd):
            out.append({"signal": name, "side": "mean", "value": c[0], "lo": mlo, "hi": mhi, "n": len(g)})
    return out
