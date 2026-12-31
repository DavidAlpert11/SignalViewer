"""
MATLAB .mat loader (v4/v5/v7 via scipy, v7.3 via HDF5/h5py).

MAT files have no fixed layout, so the loader:
  1. flattens every numeric vector it can find (top-level variables, struct fields
     recursively as "parent.field", N x K matrices as "name[1]".."name[K]");
  2. picks the time vector: a variable named like time (t, time, Time, timestamp...)
     whose length is shared by the most other vectors; without one, the sample index;
  3. keeps every vector with the same length as the time vector as a signal.
Vectors of other lengths are reported as skipped (shown in the load report).
"""

import json
import os
import re
from typing import Dict, List, Optional, Tuple

import numpy as np

from svcore import clock_parts
from svcore.models import Run, Signal
from svcore.time_pairs import clean_pair, find_time_pairs
from svcore.extras import missing

TIME_NAMES = ("time", "t", "timestamp", "time_s", "tout", "times")


def _is_numeric(a) -> bool:
    return isinstance(a, np.ndarray) and a.dtype.kind in "fiub" and a.size > 1


def _add_array(out: Dict[str, np.ndarray], name: str, a: np.ndarray):
    a = np.asarray(a)
    if a.dtype.kind == "b":
        a = a.astype(np.float64)
    if a.ndim == 1:
        out[name] = a
    elif a.ndim == 2 and 1 in a.shape:
        out[name] = a.reshape(-1)
    elif a.ndim == 2:
        # columns are channels if there are more rows than columns
        if a.shape[0] < a.shape[1]:
            a = a.T
        if a.shape[1] <= 64:
            for k in range(a.shape[1]):
                out[f"{name}[{k + 1}]"] = a[:, k]


def _text(a) -> Optional[str]:
    """A MATLAB char array as text (None when it is not one, or too long to be a setting)."""
    if isinstance(a, str):
        s = a
    elif isinstance(a, np.ndarray) and a.dtype.kind == "U" and a.size >= 1:
        s = "".join(str(x) for x in a.reshape(-1))
    else:
        return None
    s = s.strip()
    return s if 0 < len(s) <= 200 else None


def _const(consts: Optional[Dict[str, object]], name: str, obj) -> None:
    """F3: a scalar (gain, mass, seed) or a short text (a mode, a case name) - the run's parameters."""
    if consts is None or not name:
        return
    txt = _text(obj)
    if txt is not None:
        consts[name] = txt
    elif isinstance(obj, np.ndarray) and obj.dtype.kind in "fiub" and obj.size == 1:
        v = float(obj.reshape(-1)[0])
        if np.isfinite(v):
            consts[name] = v


OPAQUE = "__opaque__"         # consts key: the MATLAB objects (classdef) scipy cannot open - said in the load report


def _walk_scipy(obj, prefix: str, out: Dict[str, np.ndarray], depth: int = 0,
                consts: Optional[Dict[str, object]] = None):
    if depth > 6:
        return
    # CC14: a MATLAB object (Simulink.SimulationData.Dataset - logsout, SimulationOutput - out, timeseries) is stored
    # in MATLAB's own class format, which only MATLAB reads: named, so the user is told how to save it readably
    if type(obj).__name__ == "MatlabOpaque" or (isinstance(obj, np.ndarray) and obj.dtype.names
                                                  and set(obj.dtype.names) >= {"s0", "s1", "s2", "arr"}):
        if consts is not None:
            found = consts.setdefault(OPAQUE, [])
            if isinstance(found, list):
                found.append(prefix)
        return
    if isinstance(obj, np.ndarray) and obj.dtype.names:  # struct array
        recs = obj.reshape(-1, order="F")
        # a 1x1 struct is "var.field"; a struct ARRAY (Simulink's Structure with time with several root outports:
        # yout.signals is 1xN) is walked element by element as "var(k).field", MATLAB's own indexing (B1)
        for k, rec in enumerate(recs[:256]):
            base = prefix if len(recs) == 1 else f"{prefix}({k + 1})"
            for f in obj.dtype.names:
                _walk_scipy(rec[f], f"{base}.{f}" if base else f, out, depth + 1, consts)
        return
    if isinstance(obj, np.ndarray) and obj.dtype == object:
        cells = obj.reshape(-1, order="F")
        # a cell array of vectors: "var{k}" (MATLAB's indexing), each walked like a variable of its own
        for k, cell in enumerate(cells[:256]):
            # (texts inside a cell list are not run parameters: only its vectors are kept)
            _walk_scipy(cell, prefix if len(cells) == 1 else f"{prefix}{{{k + 1}}}", out, depth + 1,
                        consts if len(cells) == 1 else None)
        return
    if hasattr(obj, "_fieldnames"):  # mat_struct (squeeze_me/struct_as_record=False)
        for f in obj._fieldnames:
            _walk_scipy(getattr(obj, f), f"{prefix}.{f}" if prefix else f, out, depth + 1, consts)
        return
    if _is_numeric(obj):
        _add_array(out, prefix, obj)
    else:
        _const(consts, prefix, obj)


def _read_scipy(path: str, consts: Optional[Dict[str, object]] = None) -> Tuple[Dict[str, np.ndarray], bool]:
    """(vectors, cut_off). A v5 file that ends in the middle (MATLAB stopped while saving, a
    half-copied file) keeps every variable that was complete before the cut (T33)."""
    from scipy.io import loadmat
    try:
        data = loadmat(path, squeeze_me=False, struct_as_record=True)
        cut = False
    except Exception:
        data = _read_v5_until_damage(path)
        if not data:
            raise
        cut = True
    out: Dict[str, np.ndarray] = {}
    for k, v in data.items():
        if not k.startswith("__"):
            _walk_scipy(v, k, out, 0, consts)
    return out, cut


def _read_v5_until_damage(path: str) -> Dict:
    """The variables of a MATLAB v5 file one by one, stopping at the first one that cannot be
    read. Empty when the file is not v5 or its header is damaged."""
    try:
        from scipy.io.matlab._mio5 import MatFile5Reader
    except ImportError:                # scipy moved its private module: no recovery, the caller reports
        return {}
    out: Dict = {}
    with open(path, "rb") as f:
        try:
            r = MatFile5Reader(f, squeeze_me=False, struct_as_record=True)
            r.initialize_read()
            r.read_file_header()
        except Exception:
            return {}
        while True:
            try:
                if r.end_of_stream():
                    break
                hdr, next_pos = r.read_var_header()
                name = hdr.name.decode("latin1") if isinstance(hdr.name, bytes) else str(hdr.name)
                value = r.read_var_array(hdr, True)
            except Exception:
                break                  # the damaged / missing part: keep what came before
            if name and not name.startswith("__"):
                out[name] = value
            f.seek(next_pos)
    return out


def _read_h5(path: str, consts: Optional[Dict[str, object]] = None) -> Dict[str, np.ndarray]:
    import h5py
    out: Dict[str, np.ndarray] = {}

    def cls_of(node) -> str:
        cls = node.attrs.get("MATLAB_class", b"")
        return cls.decode("latin1") if isinstance(cls, bytes) else str(cls)

    def leaf(key: str, node, keep_consts: bool = True):
        if node.dtype.kind not in "fiub":
            return
        cls = cls_of(node)
        if cls == "char":
            if keep_consts and consts is not None and node.size <= 200:
                # v7.3 keeps text as uint16 code points
                _const(consts, key, np.array(["".join(chr(int(c)) for c in np.asarray(node[()]).reshape(-1))]))
        elif node.size > 1:
            # MATLAB stores arrays transposed in HDF5
            _add_array(out, key, np.asarray(node[()]).T)
        elif node.size == 1 and keep_consts:
            _const(consts, key, np.asarray(node[()]))

    def visit(name, node):
        if not isinstance(node, h5py.Dataset) or name.startswith("#refs#"):
            return
        key = name.replace("/", ".")
        if h5py.check_ref_dtype(node.dtype) is not None:
            # B1: a struct ARRAY's field (Simulink's yout.signals for several root outports) or a cell array is a
            # dataset of references, one per element: "var(k).field" / "var{k}", as in the scipy reader
            refs = np.asarray(node[()]).reshape(-1, order="F")[:256]
            cell = cls_of(node) == "cell"
            parent, _, field = key.rpartition(".")
            for k, ref in enumerate(refs):
                if not ref:
                    continue
                target = f[ref]
                if not isinstance(target, h5py.Dataset):
                    continue
                if len(refs) == 1:
                    sub = key
                elif cell:
                    sub = f"{key}{{{k + 1}}}"
                else:
                    sub = f"{parent}({k + 1}).{field}" if parent else f"{field}({k + 1})"
                leaf(sub, target, keep_consts=not cell or len(refs) == 1)
            return
        leaf(key, node)

    with h5py.File(path, "r") as f:
        f.visititems(visit)
    return out


class MatNeedsExtra(Exception):
    """T59: a MATLAB v7.3 file (HDF5 inside) and h5py is not installed."""


def _is_hdf5(path: str) -> bool:
    try:
        import h5py
    except ImportError:
        with open(path, "rb") as f:
            if f.read(128).startswith(b"MATLAB 7.3"):
                raise MatNeedsExtra(missing("Reading MATLAB v7.3 files", "hdf5")) from None
        return False
    try:
        return bool(h5py.is_hdf5(path))
    except Exception:
        return False


def read_mat_vectors(path: str) -> Dict[str, np.ndarray]:
    return _read_mat(path)[0]


def _read_mat(path: str, consts: Optional[Dict[str, object]] = None) -> Tuple[Dict[str, np.ndarray], bool]:
    # v7.3 files are HDF5 containers: detect by content, not by scipy's error text
    if _is_hdf5(path):
        return _read_h5(path, consts), False
    return _read_scipy(path, consts)


def choose_time(vectors: Dict[str, np.ndarray], wanted: Optional[str] = None) -> Tuple[Optional[str], int]:
    """Return (time variable name or None, signal length)."""
    lengths: Dict[int, int] = {}
    for a in vectors.values():
        lengths[len(a)] = lengths.get(len(a), 0) + 1
    if wanted and wanted in vectors:
        return wanted, len(vectors[wanted])
    candidates = []
    for name, a in vectors.items():
        leaf = name.split(".")[-1].lower()
        if leaf in TIME_NAMES and np.all(np.diff(a[:1000].astype(np.float64)) >= 0):
            candidates.append((lengths[len(a)], name))
    if candidates:
        candidates.sort(reverse=True)
        name = candidates[0][1]
        return name, len(vectors[name])
    best_len = max(lengths.items(), key=lambda kv: (kv[1], kv[0]))[0] if lengths else 0
    return None, best_len


def _restarting_time(vectors: Dict[str, np.ndarray], n: int) -> Optional[Tuple[str, dict]]:
    """A variable named as the time that was not taken for it because it starts again, with its parts."""
    for name, a in vectors.items():
        if name.split(".")[-1].lower() in TIME_NAMES and len(a) == n:
            got = clock_parts.find(np.asarray(a, dtype=np.float64))
            if got and len(got["parts"]) > 1 and got["back"]:
                return name, got
    return None


def load_mat(path: str, display_name: str, time_variable: Optional[str] = None,
             settings: Optional[dict] = None) -> Tuple[Optional[Run], List[str]]:
    """Returns (Run or None, list of skipped variable names)."""
    consts: Dict[str, object] = {}
    vectors, cut = _read_mat(path, consts)
    if not vectors:
        return None, []
    tname, n = choose_time(vectors, time_variable)
    again = None if tname else _restarting_time(vectors, n)
    if again and clock_parts.asked(settings):
        tname = again[0]
    time = np.asarray(vectors[tname], dtype=np.float64) if tname else np.arange(n, dtype=np.float64)
    order = None
    read = clock_parts.arrange(time, settings) if tname else None
    clock = clock_parts.find(time, (settings or {}).get("clock_spans")) if tname and read is None else None
    if read is not None:                    # a clock that starts again, read as asked
        order, time = read["rows"], read["time"]
    elif len(time) > 1 and np.any(np.diff(time) < 0):
        order = np.argsort(time, kind="stable")
        time = time[order]
    run = Run(file_path=path, csv_display_name=display_name, time=time)
    skipped = []
    # variables with a time variable of their own, by name (Speed + Speed_time, msg.roll + msg.time...):
    # their own length, their own time (owner, 2026-10-19)
    pairs = {v: t for v, t in find_time_pairs(list(vectors), tname).items()
             if t != tname and len(vectors[v]) == len(vectors[t])}
    used_times = set(pairs.values())
    for name, a in vectors.items():
        if name == tname or name in used_times:
            continue
        if name in pairs:
            own_t = np.asarray(vectors[pairs[name]], dtype=np.float64)
            if read is not None:                # its own clock starts again with the file's: cut and moved as that is
                if len(a) != n:
                    skipped.append(name)        # (of another length: which of its samples are in the part is not known)
                    continue
                own_t, a = clock_parts.own_time(own_t[order], read), np.asarray(a)[order]
            t, y = clean_pair(own_t, np.asarray(a, dtype=np.float64))
            if len(t):
                run.signals[name] = Signal(name=name, data=y, time=t)
                continue
        if len(a) != n:
            skipped.append(name)
            continue
        a = np.asarray(a, dtype=np.float64)
        if order is not None:
            a = a[order]
        run.signals[name] = Signal(name=name, data=a)
    if read is not None and read["part"] is not None:
        part = clock_parts.free_name(read["settings"]["part_signal"], run.signals)
        run.signals[part] = Signal(name=part, data=read["part"])
    opaque = consts.pop(OPAQUE, None)
    consts.pop(EXPORTED, None)
    _simulink_names(run, consts)
    _exported_names(run, path)
    run.file_params = consts
    run.import_settings = {"format": "mat", "time_column": tname}
    run.time_source = tname
    if pairs:
        run.load_report = {"timePairs": sum(1 for v in pairs if v in run.signals)}
    run.byte_offset = os.path.getsize(path)
    run.compute_metadata()
    if again and read is None:              # a `time` that starts again was not taken as the time: said
        clock = {**again[1], "column": again[0]}
    said = dict(read["report"]) if read is not None else {"clock": clock} if clock else {}
    if read is None and order is not None:
        said["sorted"] = True
    if read is not None:
        run.import_settings.update(read["settings"])
    if said:
        run.load_report = {**(getattr(run, "load_report", None) or {}), **said}
    if cut:
        run.load_report = {**(getattr(run, "load_report", None) or {}), "cutOff": True}
    if isinstance(opaque, list) and opaque:
        run.load_report = {**(getattr(run, "load_report", None) or {}), "matObjects": [str(x) for x in opaque]}
    return run, skipped


EXPORTED = "signalviewer_export"     # svcore/subset.py MAT_NAMES: what Signal Viewer's export keeps beside the values


def _exported_names(run: Run, path: str) -> None:
    """W9: a file Signal Viewer exported - each variable back under its exact name ("Speed_km_h" -> "Speed [km/h]",
    which a MATLAB variable cannot hold) with its state texts."""
    if _is_hdf5(path):
        return
    try:
        from scipy.io import loadmat
        raw = loadmat(path, variable_names=[EXPORTED]).get(EXPORTED)
        kept = json.loads("".join(str(x) for x in np.asarray(raw).reshape(-1)))     # a char array: one text
    except Exception:                       # not one of ours, or damaged: the names as they are
        return
    if not isinstance(kept, dict):
        return
    names, labels = kept.get("names") or {}, kept.get("labels") or {}
    out: Dict[str, Signal] = {}
    for var, sig in run.signals.items():
        new = names.get(var, var) if isinstance(names.get(var, var), str) else var
        lab = labels.get(var)
        if isinstance(lab, dict) and lab:
            sig.labels = {int(k): str(v) for k, v in lab.items()}
        if new in out or (new != var and new in run.signals and new not in names):
            new = var
        sig.name = new
        out[new] = sig
    run.signals.clear()
    run.signals.update(out)


_SIM_VALUES = re.compile(r"^(?P<var>.+?)\.signals(?P<idx>\(\d+\))?(?:\.values|\.values\[(?P<k>\d+)\])$")


def _simulink_names(run: Run, consts: Dict[str, object]) -> None:
    """CC14: Simulink's *Structure with time* (To Workspace, scope data) keeps a signal as `var.signals.values` with
    its name in `var.signals.label` (or the block in `var.signals.blockName`): named `var.<label>` - the name the
    model gave it - instead of the container's path. A name already taken keeps its path."""
    renamed: Dict[str, Signal] = {}
    for name, sig in run.signals.items():
        m = _SIM_VALUES.match(name)
        label = None
        if m:
            var, idx = m.group("var"), m.group("idx") or ""
            lab = consts.get(f"{var}.signals{idx}.label") or consts.get(f"{var}.signals{idx}.blockName")
            k = m.group("k")
            if isinstance(lab, str) and lab.strip():
                lab = lab.strip()
                parts = [x.strip() for x in lab.split(",")]
                if k and len(parts) > 1 and int(k) <= len(parts) and all(parts) and \
                        f"{var}.signals{idx}.values[{len(parts)}]" in run.signals and \
                        f"{var}.signals{idx}.values[{len(parts) + 1}]" not in run.signals:
                    lab, k = parts[int(k) - 1], None     # N7: label "u,y" over N x 2 values names each column
                label = re.sub(r"[\s/]+", "_", lab.split("/")[-1] if "/" in lab else lab)
            new = f"{var}.{label}" if label else (f"{var}{idx}" if idx else var)
            if k:
                new += f"[{k}]"
            if new not in run.signals and new not in renamed:
                sig.name = new
                renamed[new] = sig
                continue
        renamed[name] = sig
    run.signals.clear()
    run.signals.update(renamed)
