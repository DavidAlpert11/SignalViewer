"""
Data store: every loaded file gets a STABLE id (never an index), and every signal
is addressed as "<run_id>/<signal name>". Removing or reloading a file therefore
never shifts other files' signals (the root cause of many 2.x bugs).
"""

import contextlib
import logging
import os
import threading
from contextlib import contextmanager
import time
import uuid
from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Optional, Sequence, Set, Tuple

import numpy as np

from svcore.closed import FileClosed, OpenRuns
from svcore.moving import vehicle_of
from svcore import shape as sh
from svcore.naming import SignalNameError, resolve_signal_name
from svcore import memory
from svcore.palette import TRACE_COLORS
from svcore.csv_loader import CSVImportSettings, load_csv
from svcore.mat_loader import MatNeedsExtra, load_mat
from svcore.derived_units import infer_unit, rate_time, unit_of
from svcore.can_loader import CAN_EXTS, CanError, CanExtraMissing, load_can
from svcore.readers import ReaderError
from svcore.reportparts import units_of
from svcore.readers import read as user_read
from svcore.bin_loader import BinFormatError, load_bin
from svcore.tlog_loader import TLogError, load_tlog
from svcore.ulog_loader import ULogError, load_ulog
from svcore.mcap_loader import McapError, load_mcap
from svcore.hdf5_loader import Hdf5Error, load_hdf5
from svcore.parquet_loader import ParquetError, load_parquet
from svcore.models import Run
from svcore import time_axis
from svcore import clock_parts
from svcore import units as un
from svcore.units import suffix_stem, suffix_unit
from svcore import investigate as inv
# A1: parts moved to their own modules - imported back, so `from app.store import ...` keeps working
from app.filecheck import (LoadError, SUPPORTED_EXTS, TEXT_EXTS, _can_csv, _csv_failure, _display_names, _text_file,  # noqa: F401
                           _text_with_zero_block, check_file, sniff_kind)
from svcore.transforms import REF, apply_transform, normalize_transform, ref_run, transform_refs  # noqa: F401
from app.livewatch import SETTLE_MAX, SETTLE_QUIET, TIME_SLACK, UPLOAD_DIR, LiveWatcher, _stat, run_format  # noqa: F401
from app import fall_ground, userreaders  # noqa: F401  (fall_ground: the terrain a fall ends on, in the command line and the reports too)
from svcore.operations import with_rule
from svcore.analysis import HOLD_OPS, NAN_OPS, SAMPLING_OPS, DerivedDef, OpError, compute, is_discrete
from svcore.memcache import CACHE as MEMCACHE, own_bytes
import copy
import json
import re

log = logging.getLogger("signalviewer").getChild(__name__)

DERIVED_ID = "derived"


WIDE = 300          # files with more signals than this skip per-signal work at load


# MR1 (2026-12-16): the recordings' colours, in this FIXED order (A the first, B the second... - not "the least used"):
# the first recording is always the same colour. The same palette as the lines' (frontend store/model.ts TRACE_COLORS):
# blue, vermilion, green, purple, sky blue, amber, then deeper magenta, green, red and violet - checked for the light
# and the dark plot and for colour blindness (tools/palette_picture.py draws it). A recording's chosen colour is kept.
FILE_COLORS = list(TRACE_COLORS)                 # svcore/palette.py: the one Python definition
# T46 / RV10's colours before MR1: an old session's recording in one of them keeps it (restore passes it back as chosen)
LEGACY_FILE_COLORS = ["#3D8BFD", "#E5677A", "#2FBF9F", "#9B7BFF", "#7CC35A", "#F07B3F", "#4FC3E8", "#D08CE8", "#B8A33A", "#FF8FB1"]
MAX_TAG = 4


def _tags():
    """A, B, ... Z, AA, AB, ... - as many as needed."""
    letters = [chr(c) for c in range(ord("A"), ord("Z") + 1)]
    yield from letters
    n = 0
    while True:
        a, b = divmod(n, 26)
        yield letters[a % 26] + letters[b]
        n += 1


AUTO_TAG = re.compile(r"[A-Z]{1,2}")      # what _tags() gives: any other tag was chosen by hand (an old session's)


def _tags_upto(n: int):
    """The first n tags in order (A, B, ... Z, AA...)."""
    it = _tags()
    return [next(it) for _ in range(n)]


AUTO_NAME_MAX = 48     # CC20: a derived signal named by its formula - at most this many characters


def _likeness_counts(places: List[dict]) -> Dict[str, List[int]]:
    """Per file, how many places at each hundredth of likeness from the loosest (the screen's slider counts by it)."""
    first, n = round(sh.LOOSEST_R * 100), 101 - round(sh.LOOSEST_R * 100)
    out: Dict[str, List[int]] = {}
    for p in places:
        k = min(max(int(p["r"] * 100 + 1e-6) - first, 0), n - 1)
        out.setdefault(p["rid"], [0] * n)[k] += 1
    return out


@dataclass
class LoadedRun:
    id: str
    run: Run
    name: str
    load_report: Dict = field(default_factory=dict)
    stat: Optional[Tuple[int, int]] = None        # (size, mtime_ns) of the file as last read
    last_change: float = 0.0                      # time.time() when new data was last read (live mode)
    pending_stat: Optional[Tuple[int, int]] = None   # changed file seen once, waiting until it is stable
    pending_since: float = 0.0                    # when a rewritten-as-a-whole file started changing
    read_at: float = 0.0                          # time.time() when its data was last read from the disk


def _dataflash(path: str) -> bool:
    """An ArduPilot DataFlash log starts with a message header (A3 95); a .bin without it is a raw dump (MS7)."""
    try:
        with open(path, "rb") as f:
            return f.read(2) == b"\xa3\x95"
    except OSError:
        return True


# the command line's --time-column / --time-part: how every recording of this call is read (cli.main sets it)
CALL: Dict = {}


def _part_ending(run: Run, report: Optional[dict]) -> str:
    """What the name of one part of a file ends with (OR-S7c: "(2/3)", as sessions up to 1.65.1 have it)."""
    if not (report or {}).get("segment"):
        return ""
    k, n = (report or {})["segment"]
    word = (run.import_settings or {}).get("part_signal")
    return f" · {word} {k + 1}" if word else f" ({k + 1}/{n})"


def _vkey(v) -> str:
    """A short text for a version tuple (F34: sent to the UI as a cache key)."""
    import hashlib
    return hashlib.sha1(repr(v).encode()).hexdigest()[:12]


def _rate_of(sg, run) -> dict:
    """T22: samples and mean sample rate (Hz) of a signal, from its own time vector (or the run's).
    O(1): the length and the two ends only - cheap even for very wide files."""
    t = sg.time if sg.time is not None else run.time
    k = len(t) if t is not None else 0
    if k < 2:
        return {"n": int(k)}
    span = float(t[-1]) - float(t[0])
    return {"n": int(k), "rate": float(f"{(k - 1) / span:.4g}")} if span > 0 and np.isfinite(span) else {"n": int(k)}


def spark(t: np.ndarray, y: np.ndarray, points: int = 40) -> Optional[dict]:
    """T22: a tiny picture of a whole signal for the file list: min and max of `points` equal
    slices (by sample), so spikes still show. None for an empty or all-NaN signal.
    PF-1: the signal is read where it is - no float64 copy, no mask and no filled copies the size of it (three of
    them per signal before: 330 times the cost of a plot's view); kept per array (`spark_of`)."""
    y = np.asarray(y)
    if y.dtype.kind not in "fiu":
        y = np.asarray(y, dtype=np.float64)
    k = len(y)
    if k == 0:
        return None
    if k <= points:
        lo = hi = np.asarray(y, dtype=np.float64)
    else:
        edges = np.linspace(0, k, points + 1).astype(np.int64)[:-1]
        # fmin / fmax pass a NaN by, so every finite sample counts with nothing copied
        lo = np.fmin.reduceat(y, edges).astype(np.float64)
        hi = np.fmax.reduceat(y, edges).astype(np.float64)
        # a slice with an infinite value in it (or nothing finite): that slice again, its finite values only
        ends = np.append(edges[1:], k)
        for i in np.flatnonzero(~(np.isfinite(lo) & np.isfinite(hi))):
            seg = np.asarray(y[edges[i]:ends[i]], dtype=np.float64)
            seg = seg[np.isfinite(seg)]
            lo[i], hi[i] = (seg.min(), seg.max()) if len(seg) else (np.nan, np.nan)
    if not np.isfinite(lo).any():
        return None
    r = lambda a: [None if not np.isfinite(v) else float(f"{v:.6g}") for v in a]
    return {"lo": r(lo), "hi": r(hi)}


def spark_of(t: np.ndarray, y: np.ndarray, points: int = 40) -> Optional[dict]:
    """PF-1: `spark`, worked out once per array (the shared memory cache, owned by the array as a plot's block
    summaries are - svcore/decimate.py `_summary`: gone when the file is read again, closed, or the signal edited)."""
    key = ("spark", id(y), len(y), int(points))
    hit = MEMCACHE.get(key)
    if hit is not None:
        return hit[0]
    val = spark(t, y, points)
    MEMCACHE.put(key, (val,), "spark", nbytes=16 * int(points) + 64, owners=(y,))
    return val


class Store:
    def __init__(self):
        self._lock = threading.RLock()
        self.runs: Dict[str, LoadedRun] = OpenRuns()
        from app import names as _names                 # REV-S3: the pair finders read this store's names files
        _names.install(self)
        self.order: List[str] = []
        self.derived: Dict[str, DerivedDef] = {}
        self._naming: Set[str] = set()  # names of new signals being computed (add_derived)
        # Changes made ON a signal itself (not new signals): {sig_id: {"expr", "scale", "offset", "dt"}}.
        # Applied every time the signal is read, so plots, cursor, stats, compare, reports and
        # exports all see the same values. The file's data is never modified.
        self.transforms: Dict[str, dict] = {}
        self._turn: Dict[str, tuple] = {}         # turn_of: signal -> (its version and unit, the turn)
        self._discrete: Dict[str, Tuple[str, bool]] = {}     # signal id -> (version, discrete)
        # T46: every open data file has a colour and a short tag (A, B, C...) - kept by id, so a
        # reload / replace / live update keeps them; given when a file is first described
        self.marks: Dict[str, Dict[str, str]] = {}
        # LY4: which of a mark's parts ("tag", "color") the user chose (the file menu) - a new order of the recordings
        # gives the others the tag and colour of their new place, these stay
        self.hand: Dict[str, Set[str]] = {}
        # LY4: the order last asked for (ws.recordingOrder) - a joined recording made after it still takes its place
        self.order_wanted: List[str] = []
        self.drawn: List[Dict[str, Any]] = []           # the kind / own 3D file a person chose for an object of a map (routes/mesh.py)
        self.site_models: List[Dict[str, Any]] = []     # the 3D models placed on the map as structures to keep away from (app/sites.py)
        self.live = LiveWatcher(self)             # live mode: what was added to the open files (A1)
        self._pending: set = set()                # P4: files of a batch being opened at once (their names)
        # 26.A5: how a numeric signal is read between its samples, by signal NAME (every file), as the
        # user corrected it: "state" (held - the value in force) or "value" (interpolated); absent =
        # detected (is_discrete). Kept in the workspace (ws.readAs) and sent here (/api/read_as).
        self.read_as: Dict[str, str] = {}
        # flagship 3: the kept shapes like() looks for, by name - the session's, as the page's conditions sent them (a report reads them too)
        self.shapes: Dict[str, dict] = {}
        # IV perf: the versions of made signals worked out once per moment (`_one_moment`), per thread
        self._overviews: Dict[str, Tuple[str, dict]] = {}        # `overview` of each recording, with what it was made from
        self._vmemo = threading.local()
        # RG1: recordings joined from several files - {group id: {"name", "members": [run ids], "labels": [part]}};
        # each is also a run (format "group") whose signals link to the members' (svcore/recgroup.py)
        self.groups: Dict[str, dict] = {}

    # ------------------------------------------------------------------ files
    def open_file(self, path: str, settings: Optional[dict] = None) -> LoadedRun:
        path = os.path.abspath(path)
        if not os.path.isfile(path):
            raise LoadError(f"File not found: {path}", "notFound")
        if CALL:
            settings = {**CALL, **(settings or {})}
        check_file(path, settings)
        # the file as it was when the read began: a file still growing while it is read is "newer on
        # the disk" afterwards, so the next refresh reads the rest (taken after the read, it looked
        # unchanged and a refresh read nothing new until the writing stopped)
        before = _stat(path)
        ext = os.path.splitext(path)[1].lower()
        short = memory.short_of(path)               # LF2 (e): say so instead of swapping for minutes
        if short:
            raise LoadError(f"This file needs about {memory.gb(short[0])} GB of memory to open and {memory.gb(short[1])} GB "
                            "is free. Close other programs to free memory, or split the file into parts.", "noMemory", need=memory.gb(short[0]), free=memory.gb(short[1]))
        with self._lock:                          # P4: the other files of the batch count for the names too
            all_paths = [r.run.file_path for r in self.runs.values()] + sorted(self._pending - {path}) + [path]
        if clock_parts.asked(settings):          # parts of one file: told apart by the part, not by their folder
            all_paths = list(dict.fromkeys(all_paths))
        name = _display_names(all_paths)[path]
        report: Dict = {}
        run = None
        for r in userreaders.for_ext(ext):          # T60: the user's readers first; None = not theirs
            try:
                run = user_read(r, path, name)
            except ReaderError as e:
                raise LoadError(str(e), "readerFailed") from None
            if run is not None:
                report["reader"] = r["name"]
                break
        if run is not None:
            pass
        elif ext not in SUPPORTED_EXTS:
            names = ", ".join(r["name"] for r in userreaders.for_ext(ext))
            raise LoadError(f"Your reader ({names}) found nothing to read in {os.path.basename(path)}.", "readerEmpty")
        elif ext in CAN_EXTS or (ext == ".csv" and _can_csv(path)):     # T40b: CAN bus logs + .dbc
            try:
                run, rep = load_can(path, name, [userreaders.folder()])
            except CanExtraMissing as e:
                raise LoadError(str(e), "needsCan", name=os.path.basename(path)) from None
            except CanError as e:
                raise LoadError(str(e), "badCan") from None
            if run is None:
                ids = ", ".join(list(rep.get("unknownIds", {}))[:8])
                raise LoadError(f"None of the CAN ids in {os.path.basename(path)} are in the .dbc files ({', '.join(rep.get('dbc', []))})"
                                + (f"; the log has {ids}." if ids else "."), "badCan")
            report.update(rep)
        elif ext == ".nmea":                            # MSG2: raw NMEA sentences -> a recording
            from svcore.protocol import ProtocolError, load_nmea
            try:
                run, rep = load_nmea(path, name)
            except ProtocolError as e:
                raise LoadError(f"{os.path.basename(path)}: {e}", "noSignals") from None
            report["messages"] = rep
        elif ext in (".pcap", ".pcapng", ".cap") or ext in (".raw", ".dump") or (ext == ".bin" and not _dataflash(path)):
            # MS7: a network capture (a byte signal per UDP / TCP stream), or a raw dump of a wire (a .bin that is not
            # an ArduPilot log) - bytes for the Messages panel
            from svcore.capture import CaptureError, load_capture, load_raw
            try:
                run, rep = (load_capture if ext in (".pcap", ".pcapng", ".cap") else load_raw)(path, name)
            except CaptureError as e:
                raise LoadError(str(e), "noSignals") from None
            report["bytes"] = rep
        elif ext == ".svraw":                           # LINK1: a byte link recorded, by its structure if any
            from svcore.protocol import ProtocolError
            from svcore.rawlink import RawLinkError, load_svraw
            try:
                run, rep = load_svraw(path, name)
            except (RawLinkError, ProtocolError) as e:
                raise LoadError(f"{os.path.basename(path)}: {e}", "noSignals") from None
            report["link"] = rep
        elif ext == ".mat":
            try:
                run, skipped = load_mat(path, name, (settings or {}).get("time_column"), settings)
            except LoadError:
                raise
            except clock_parts.ClockError as e:
                raise LoadError(str(e), "clockPart") from None
            except MatNeedsExtra as e:              # its own code: "badMat" would show "damaged" instead
                raise LoadError(str(e), "needsExtra") from None
            except Exception as e:
                if e.__class__.__name__ == "LoadCancelled":
                    raise
                raise LoadError("This is not a valid MATLAB .mat file, or it is damaged.", "badMat") from None
            if run is None:
                raise LoadError("No numeric vectors found in this MAT file.", "matNoData")
            if not run.signals and (getattr(run, "load_report", None) or {}).get("cutOff"):
                raise LoadError("This .mat file is cut off before its first complete signal "
                                "(MATLAB stopped while saving, or the copy is incomplete).", "badMat")
            report["skipped"] = skipped
        elif ext in (".parquet", ".pq"):                # T40
            try:
                run, rep = load_parquet(path, name, (settings or {}).get("time_column"), settings)
            except clock_parts.ClockError as e:
                raise LoadError(str(e), "clockPart") from None
            except ParquetError as e:
                raise LoadError(str(e), "badParquet") from None
            if run is None:
                why = "; ".join((rep.get("skipped") or [])[:4])
                raise LoadError("No numeric columns found in this file" + (f" (left out: {why})." if why else "."),
                                "noSignals")
            report.update(rep)
        elif ext in (".mcap", ".h5", ".hdf5"):         # T27
            loader2 = load_mcap if ext == ".mcap" else load_hdf5
            try:
                run, rep = loader2(path, name)
            except (McapError, Hdf5Error) as e:
                raise LoadError(str(e), "badMcap" if ext == ".mcap" else "badHdf5") from None
            if run is None:
                why = "; ".join((rep.get("skipped") or [])[:4])
                raise LoadError("No time series found in this file" + (f" (left out: {why})." if why else "."),
                                "noSignals")
            report.update(rep)
        elif ext in (".bin", ".tlog", ".ulg") and not (ext == ".tlog" and _text_file(path)):
            loader = {".bin": load_bin, ".tlog": load_tlog, ".ulg": load_ulog}[ext]
            try:
                run, rep = loader(path, name)
            except (BinFormatError, TLogError, ULogError) as e:
                raise LoadError(str(e)) from None
            if run is None:
                raise LoadError("No timed numeric data found in this flight log.", "logNoData")
            report.update(rep)
        else:
            s = CSVImportSettings.from_dict(settings or {})
            try:
                run = load_csv(path, all_paths, s)
            except clock_parts.ClockError as e:
                raise LoadError(str(e), "clockPart") from None
            if run is None:
                raise _csv_failure(path, s)
        if not run.signals:
            raise LoadError("The file has no numeric signal columns.", "noSignals")
        # the time in the unit the user chose (Time axis dialog): kept in the import settings, so a
        # refresh, live mode and a saved session read it the same way
        scale = time_axis.scale_of(settings, "time_scale")
        own_scale = time_axis.scale_of(settings, "own_time_scale")
        scalable = run_format(run) in time_axis.TIME_SCALE_FORMATS
        # OR-S1: a time column that names its unit (`time [ms]`, `t_us`) is put in seconds when the file is opened
        # with no word about its scale - the report, the checks and the command line wrote its numbers as seconds
        # and Hz, a thousand times off. A word about the scale (the Time axis dialog's choice, 1 included; a session
        # saved before, which the restore opens with 1) is kept as it is.
        named = time_axis.UNIT_SECONDS.get(time_axis.unit_from_name(run.time_source or "") or "s", 1.0) if scalable else 1.0
        said = "time_scale" in (settings or {})
        if named != 1.0 and not said:
            scale = named
            report["timeUnit"] = time_axis.unit_from_name(run.time_source or "")
        if (scale != 1.0 or own_scale != 1.0 or (named != 1.0 and said)) and scalable:
            time_axis.apply_scales(run, scale, own_scale)
            run.import_settings = dict(run.import_settings or {})
            for k, v in (("time_scale", scale), ("own_time_scale", own_scale)):
                if v != 1.0 or (k == "time_scale" and named != 1.0):   # "left as written" is a choice too
                    run.import_settings[k] = v
        report.update(getattr(run, "load_report", None) or {})
        clock = time_axis.clock_start(run.time, zone=not report.get("noZone"))
        if clock:                                    # OR-S2: a time that is a date (1.7e9 s) is said as one
            report["clockStart"] = clock
        if clock_parts.asked(settings) and not clock_parts.asked(run.import_settings):
            raise LoadError("Only one part of this file was asked for, and its time is not cut into parts: that is for the time "
                            "column of a CSV, MAT or Parquet file. Read it without a part.", "clockPart")
        if report.get("segment"):                    # OR-S7c: one part of a file whose time starts again
            name += _part_ending(run, report)
        if CALL.get("from_zero") and report.get("segment"):          # parts compared: each from its own start
            run.time_offset = -float(run.time[0])
        lr = LoadedRun(id=uuid.uuid4().hex[:8], run=run, name=name, load_report=report)
        lr.stat = before
        lr.read_at = time.time()
        with self._lock:
            self.runs[lr.id] = lr
            self.order.append(lr.id)
        return lr

    @contextlib.contextmanager
    def batch(self, paths: List[str]):
        """P4: files opened at once - each file's name knows the others (two log.bin from different
        folders are named by their folders, as one after the other); afterwards `order_as`."""
        full = {os.path.abspath(p) for p in paths}
        with self._lock:
            self._pending |= full
        try:
            yield
        finally:
            with self._lock:
                self._pending -= full

    def order_as(self, ids: List[str]) -> None:
        """P4: the files of a batch listed in the order asked, not the order they finished in."""
        with self._lock:
            want = [i for i in ids if i in self.order]
            slots = sorted(self.order.index(i) for i in want)
            for k, i in zip(slots, want):
                self.order[k] = i

    def add_pushed(self, name: str, run: Run, replace: bool = True) -> Tuple[LoadedRun, bool]:
        """T39: data sent from Python. With replace, a pushed run of the same name keeps its id
        (plots and derived signals follow the new data). Returns (run, is_new)."""
        with self._lock:
            if replace:
                for rid in self.order:
                    old = self.runs.get(rid)
                    if old and old.run.file_path == run.file_path:
                        fresh = LoadedRun(id=rid, run=run, name=old.name, load_report=dict(run.load_report or {}))
                        fresh.run.time_offset = old.run.time_offset
                        fresh.run.description = old.run.description
                        fresh.last_change = fresh.read_at = time.time()
                        self.runs[rid] = fresh
                        return fresh, False
            lr = LoadedRun(id=uuid.uuid4().hex[:8], run=run, name=name, load_report=dict(run.load_report or {}))
            lr.last_change = lr.read_at = time.time()
            self.runs[lr.id] = lr
            self.order.append(lr.id)
            return lr, True

    def mark(self, run_id: str) -> Dict[str, str]:
        """The recording's colour and tag (MR1): the first free tag (A..Z, then AA...) and the colour of that place in
        the fixed order. A joined recording (RG) takes its first file's tag and colour; files inside a joined recording
        do not use up a place (its first file's place is the recording's). Joining or splitting renumbers them all
        (`_renumber`, FX)."""
        with self._lock:
            m = self.marks.get(run_id)
            if m is not None:
                return m
            g = self.groups.get(run_id)
            if g and g["members"]:
                return dict(self.mark(g["members"][0]))      # follows its first file (a colour chosen there too)
            in_group = {x for gid, d in self.groups.items() if gid in self.runs for x in d["members"][1:]}
            live = [self.marks[i] for i in self.order if i in self.marks and i in self.runs and i not in in_group]
            tags = {x["tag"] for x in live}
            places = list(_tags_upto(len(tags) + 1))
            tag = next(t for t in places if t not in tags)
            color = FILE_COLORS[places.index(tag) % len(FILE_COLORS)]
            m = self.marks[run_id] = {"tag": tag, "color": color}
            return m

    def set_mark(self, run_id: str, tag: Optional[str] = None, color: Optional[str] = None, by_hand: bool = False) -> None:
        g = self.groups.get(run_id)
        if g and g["members"] and run_id not in self.marks:
            run_id = g["members"][0]        # a joined recording's tag and colour are its first file's (saved with it)
        m = dict(self.mark(run_id))
        hand = self.hand.setdefault(run_id, set())
        if tag is not None:
            tag = " ".join(tag.split())[:MAX_TAG]
            if tag:
                (hand.add if by_hand else hand.discard)("tag")
                m["tag"] = tag
        if color is not None and re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            (hand.add if by_hand else hand.discard)("color")
            m["color"] = color.upper()
        self.marks[run_id] = m

    def set_order(self, ids: List[str]) -> bool:
        """LY4: the recordings in this order (who is A): the ids named take the places they hold, in the order named
        (others stay where they are). The marks follow the new order (`_renumber`). True when the order changed (an
        unchanged order - a session opened again - keeps every mark as it was)."""
        with self._lock:
            self.order_wanted = list(ids)
            if not self._apply_order():
                return False
            self._renumber()
            return True

    def _apply_order(self) -> bool:
        """The ids of the order last asked for in the places they hold, in that order. True when self.order changed."""
        want = [i for i in dict.fromkeys(self.order_wanted) if i in self.order]
        slots = sorted(self.order.index(i) for i in want)
        new = list(self.order)
        for k, i in zip(slots, want):
            new[k] = i
        if new == self.order:
            return False
        self.order = new
        return True

    def _renumber(self) -> None:
        """MR1 / FX: each recording the tag and the colour of its place among the recordings (the 1st A and the
        palette's 1st colour, the 2nd B and the 2nd colour...), except a tag / colour the user chose (`hand`; a colour
        no palette gives, a tag _tags() does not give, count as chosen - an old session's). A joined recording's mark
        is kept on its first file."""
        members = {m for gid, d in self.groups.items() if gid in self.runs for m in d["members"]}
        recs = [i for i in self.order if i in self.runs and i not in members]
        keys = [self.groups[i]["members"][0] if self.groups.get(i, {}).get("members") else i for i in recs]
        for key in keys:
            self.mark(key)
        palette = {c.upper() for c in FILE_COLORS + LEGACY_FILE_COLORS}

        def chose_tag(key: str) -> bool:
            return "tag" in self.hand.get(key, set()) or not AUTO_TAG.fullmatch(self.marks[key]["tag"])
        hand_tags = {self.marks[key]["tag"] for key in keys if chose_tag(key)}
        auto = (t for t in _tags() if t not in hand_tags)
        for n, key in enumerate(keys):
            m, hand = dict(self.marks[key]), self.hand.get(key, set())
            if not chose_tag(key):
                m["tag"] = next(auto)
            if "color" not in hand and m["color"].upper() in palette:
                m["color"] = FILE_COLORS[n % len(FILE_COLORS)]
            self.marks[key] = m

    def remove(self, run_id: str):
        for gid in self.groups_of([run_id]):          # RG1: a joined recording goes with any of its files
            self.groups.pop(gid, None)
            self.remove(gid)
        self.groups.pop(run_id, None)
        with self._lock:
            for k in [k for k in self._discrete if k.startswith(run_id + "/")]:
                self._discrete.pop(k, None)
            self.marks.pop(run_id, None)
            self.hand.pop(run_id, None)
            self.runs.pop(run_id, None)
            if run_id in self.order:
                self.order.remove(run_id)

    def replace_path(self, run_id: str, path: str) -> LoadedRun:
        """Point an open file at another file (same id, same import settings), so every
        plot that uses its signals keeps working (D-06)."""
        lr = self.get(run_id)
        settings = dict(lr.run.import_settings or {})
        settings.pop("format", None)
        fresh = self.open_file(path, settings)
        with self._lock:
            self.runs.pop(fresh.id)
            self.order.remove(fresh.id)
            fresh.run.time_offset = lr.run.time_offset
            fresh.run.description = lr.run.description
            fresh.id = lr.id
            fresh.name = os.path.basename(path)
            self.runs[lr.id] = fresh
        return fresh

    def set_description(self, run_id: str, text: str):
        self.get(run_id).run.description = text

    def rename(self, run_id: str, name: str):
        self.get(run_id).name = name

    def set_time_offset(self, run_id: str, offset: float):
        self.get(run_id).run.time_offset = float(offset)

    # ------------------------------------------------------------ the investigation (A1: svcore/investigate.py)
    def _source(self) -> "inv.Source":
        """The open files as the investigation reads them: signals as shown, names and state texts."""
        def signals(rid: str):
            lr = self.runs.get(rid)
            return None if lr is None else {n: sg.labels for n, sg in lr.run.signals.items()}
        def end(rid: str):                    # AUTO-1: where a file ends as shown (as routes/data._stretches)
            lr = self.runs.get(rid)
            return None if lr is None or lr.run.end_time is None else float(lr.run.end_time) + float(lr.run.time_offset or 0)
        def span(rid: str):                   # IV8: where a file starts and ends as shown (its time axis, offset applied)
            lr = self.runs.get(rid)
            if lr is None or not len(lr.run.time):
                return None
            off = float(lr.run.time_offset or 0)
            return float(lr.run.time[0]) + off, float(lr.run.time[-1]) + off
        return inv.Source(signal=self.signal, signals=signals, discrete=self.is_discrete, derived=list(self.derived),
                          runs=list(self.order), derived_run=DERIVED_ID, end=end, span=span,
                          version=self.version, unit=self.unit_shown,
                          shapes=self.shapes, own=lambda sid: (*self.own_signal(sid), self.file_unit(sid)), parts=lambda rid: list(self.groups[rid]["members"]) if rid in self.groups else [],
                          clock=lambda rid: getattr(self.runs[rid].run, "time_source", None) if rid in self.runs else None,
                          made=lambda sid: list(d.sources) if (d := self._recipe(sid)) else None, remade=self.remade, clock_of=self._whose_clock)

    def _recipe(self, sig_id: str) -> Optional[DerivedDef]:
        return self.derived.get(sig_id.partition("/")[2]) if sig_id.startswith(DERIVED_ID + "/") else None

    def remade(self, sig_id: str, instead: Dict[str, Tuple[np.ndarray, np.ndarray]]) -> Tuple[np.ndarray, np.ndarray]:
        """A made signal worked out again with other values for some of its sources; nothing is kept. KeyError: it is not made."""
        d = self._recipe(sig_id)
        if d is None:
            raise KeyError(sig_id)
        with self._one_moment():
            made = compute(d.op, [instead[s] if s in instead else self.signal(s) for s in d.sources], d.params, [self.is_state(s) for s in d.sources], {})
            spec = self.transforms.get(sig_id)
            return apply_transform(made[0], made[1], spec, self._ref_reader(sig_id)) if spec and set(spec) - {"unit"} else made

    def _whose_clock(self, sig_id: str) -> str:
        """Whose clock a signal's times are on: its file's, its joined recording's (its files were lined up when they were joined), a made one's sources'."""
        seen: Set[str] = set()
        d = self._recipe(sig_id)
        while d and d.sources and sig_id not in seen:
            seen.add(sig_id)
            sig_id = d.sources[0]
            d = self._recipe(sig_id)
        rid = sig_id.partition("/")[0]
        return next(iter(self.groups_of([rid])), rid)

    def evaluate_condition(self, text: str, exit_text: str = "", min_dur: float = 0.0, merge_gap: float = 0.0,
                           run_ids: Optional[List[str]] = None, shapes: Optional[Dict[str, dict]] = None) -> Dict[str, dict]:
        self.shapes.update(shapes or {})
        try:
            return inv.evaluate_condition(self._source(), text, exit_text, min_dur, merge_gap, run_ids)
        except inv.InvestigateError as e:
            raise LoadError(str(e)) from None

    def occurrence_rows(self, runs: Dict[str, List[List[float]]], names: List[str]) -> List[dict]:
        return inv.occurrence_rows(self._source(), runs, names)

    def occurrence_windows(self, items: List[dict], align: str, pad: float) -> List[dict]:
        return inv.occurrence_windows(self._source(), items, align, pad)

    def occurrence_differ(self, runs: Dict[str, List[List[float]]], top: int = 25) -> List[dict]:
        return inv.occurrence_differ(self._source(), runs, top)

    def data_key(self, run_id: str) -> str:
        """What a recording's data is now: how it is read, its edits, its signals - the same key, the same answers."""
        run = self.get(run_id).run
        own = run_id + "/"
        # (lists of their own: a signal made or edited by another request while this one looks)
        return repr((self._raw_version(own), [(n, id(sg.data), len(sg.data), sg.unit) for n, sg in list(run.signals.items())], sorted((str(k), str(v)) for k, v in list(self.read_as.items())), sorted((k, json.dumps(v, sort_keys=True, default=str)) for k, v in list(self.transforms.items()) if k.startswith(own))))

    def overview(self, run_id: str, rows: Optional[List[str]] = None) -> dict:
        # read by every place that says what stands out (eight times for one line): kept while the recording's data, the way it is
        # read and its edits stay as they are
        run = self.get(run_id).run
        if rows or run_id == DERIVED_ID:
            return inv.overview(self._source(), run, run_id, rows, WIDE)
        key = self.data_key(run_id)
        kept = self._overviews.get(run_id)
        if kept is None or kept[0] != key:
            kept = self._overviews[run_id] = (key, inv.overview(self._source(), run, run_id, rows, WIDE))
        return copy.deepcopy(kept[1])

    def run_params(self, run_ids: Optional[List[str]] = None) -> Dict[str, Dict[str, float]]:
        return {rid: inv.run_params(self.runs[rid].run, WIDE) for rid in (run_ids or list(self.order))
                if rid in self.runs and rid != DERIVED_ID}

    def first_changes(self, sig_ids: List[str], run_ids: List[str], a: float, b: float,
                      base: Optional[Tuple[float, float]] = None, k: float = 4.0, persist: int = 3) -> List[dict]:
        return inv.first_changes(self._source(), sig_ids, run_ids, a, b, base, k, persist)

    def change_clusters(self, items: List[dict], a: float, b: float, refs: List[str], k: float = 4.0,
                        persist: int = 3, event: Optional[str] = None, shape_top: int = 30) -> dict:
        return inv.change_clusters(self._source(), items, a, b, refs, k, persist, event, shape_top)

    def suggest_condition(self, sig_ids: List[str], a: float, b: float) -> dict:
        return inv.suggest_condition(self._source(), sig_ids, a, b)

    def file_unit(self, sig_id: str) -> Optional[str]:
        """The unit the file's own values are in: its names file's, the one the reader found, or in the name's brackets."""
        rid, name = sig_id.split("/", 1)
        sg = self.runs[rid].run.signals.get(name) if rid in self.runs else None
        return un.unit_of(name, units_of(rid)) or getattr(sg, "unit", None) or None

    def own_signal(self, sig_id: str) -> Tuple[np.ndarray, np.ndarray]:
        """A file's signal with its own values (no change made on the screen), at the times shown. What a shape is kept in
        and looked for in - so the command line, which has no screen, says the same. A made signal has none."""
        rid, name = sig_id.split("/", 1)
        if rid == DERIVED_ID:
            raise sh.ShapeError("made", f"{name} is made by a formula - a shape is looked for in a file's own signals.")
        lr = self.get(rid)
        if name not in lr.run.signals:
            raise KeyError(sig_id)
        t, y = lr.run.get_signal_data(name)
        dt = (self.transforms.get(sig_id) or {}).get("dt")
        return (t + dt if dt else t), y

    def places(self, sig: str, a: float, b: float, shape: Optional[dict] = None) -> dict:
        """flagship 3: {shape, places: [{rid, sig, a, b, r, x, self}], counts: {rid: [...]}, missed: [{rid, s}],
        skipped: [{rid, code}]} - or {code} when there is nothing to look for (made, state, flat, short, gaps). The marked
        stretch itself comes first (self), then the most alike, at most MAX_PLACES; `counts` is of all of them (but the
        marked one), per file and per hundredth of likeness from LOOSEST_R up."""
        rid, name = sig.split("/", 1)
        try:
            if rid != DERIVED_ID and self.is_state(sig):
                return {"code": "state"}
            made = shape
            if made is None:
                made = sh.make(*self.own_signal(sig), a, b)
                if unit := self.file_unit(sig):
                    made["unit"] = unit
        except sh.ShapeError as e:
            return {"code": e.code}
        except KeyError:
            raise LoadError("This signal is no longer open.") from None
        found, skipped, missed = self._places_of(rid, name, made)
        mine = [p for p in found if p["rid"] == rid and min(p["b"], b) - max(p["a"], a) > 0.5 * (b - a)]
        own = mine[0] if mine else {"rid": rid, "sig": sig, "a": a, "b": b, "r": 1.0, "x": 1.0}
        own["self"] = True
        rest = [p for p in found if p is not own and not (p["rid"] == rid and p["a"] < own["b"] and p["b"] > own["a"])]
        rest.sort(key=lambda p: -p["r"])
        return {"shape": made, "places": [own, *rest[:sh.MAX_PLACES]], "counts": _likeness_counts(rest),
                "skipped": skipped, "missed": missed}

    def places_upside(self, sig: str, shape: dict) -> dict:
        """How often the shape turns up upside down where no better place of the shape lies: {counts} as places()."""
        rid, name = sig.split("/", 1)
        real, _, _ = self._places_of(rid, name, shape)
        turned, _, _ = self._places_of(rid, name, sh.upside(shape))
        out: List[dict] = []
        for other in {p["rid"] for p in turned}:
            mine = sh.unbeaten([(p["a"], p["b"], p["r"]) for p in real if p["rid"] == other],
                               [(p["a"], p["b"], p["r"]) for p in turned if p["rid"] == other])
            out += [{"rid": other, "r": p[2]} for p in mine]
        return {"counts": _likeness_counts(out)}

    def _places_of(self, rid: str, name: str, shape: dict) -> Tuple[List[dict], List[dict], List[dict]]:
        """The shape in the signal `name` of every open file, at the loosest: (places, files skipped, time not looked at)."""
        found: List[dict] = []
        skipped: List[dict] = []
        missed: List[dict] = []
        for other in [r for r in self.order if r != DERIVED_ID]:
            try:
                hit = name if other == rid else resolve_signal_name(list(self.runs[other].run.signals), name, other)
                sid = f"{other}/{hit}"
                got = sh.find(*self.own_signal(sid), shape, sh.LOOSEST_R, unit=self.file_unit(sid))
                found += [{"rid": other, "sig": sid, "a": p, "b": q, "r": round(r, 4), "x": round(x, 2), "self": False}
                          for p, q, r, x in got.places]
                if got.missed:
                    missed.append({"rid": other, "s": got.missed})
            except (SignalNameError, KeyError):
                skipped.append({"rid": other, "code": "no_signal"})
            except sh.ShapeError as e:
                skipped.append({"rid": other, "code": e.code})
        return found, skipped, missed

    def lag_between(self, a_id: str, b_id: str, t0: float, t1: float) -> dict:
        return inv.lag_between(self._source(), a_id, b_id, t0, t1)

    # ------------------------------------------------------------ time axis
    def time_axis_info(self, lr: "LoadedRun", candidates: bool = False) -> dict:
        """What the Time axis dialog may change in this file, and how it is set now (with
        `candidates`, the columns that can become the time - not in every file description: a
        file can have thousands)."""
        r = lr.run
        fmt = run_format(r)
        st = r.import_settings or {}
        pushed = r.file_path.startswith("python:")
        can_column = fmt in time_axis.TIME_COLUMN_FORMATS and not pushed
        return {
            "canColumn": can_column,
            "canScale": fmt in time_axis.TIME_SCALE_FORMATS and not pushed,
            "column": r.time_source,
            "columnUnit": time_axis.unit_from_name(r.time_source or ""),
            "scale": time_axis.scale_of(st, "time_scale"),
            "ownScale": time_axis.scale_of(st, "own_time_scale"),
            "offset": float(r.time_offset or 0.0),
            "ownTimes": sum(1 for sg in r.signals.values() if sg.time is not None),
            # signals that can become the time: numbers on the main time (not text, not on a time
            # of their own) - shown by their name in the app, chosen by their name in the file
            **({"candidates": [n for n, sg in r.signals.items() if sg.time is None and not sg.labels] if can_column else []}
               if candidates else {}),
            "sorted": bool((lr.load_report or {}).get("sorted")),
            "parts": clock_parts.kept(st),             # how its clock's parts are read now ({} = the whole file)
        }

    def _clock_of(self, lr: "LoadedRun", column: Optional[str], spans: Optional[list]) -> Optional[dict]:
        """The parts of `column` (None: the file's time) as the clock, its rows in the FILE's order: the open
        recording's own values where they are still in that order, else the file read again with that column."""
        r = lr.run
        report = lr.load_report or {}
        in_parts = bool(clock_parts.kept(r.import_settings))
        if column is None and spans is None:
            return None if in_parts else report.get("clock")
        every = (r.load_report or {}).get("everyRow") if run_format(r) == "csv" else not report.get("droppedRows")
        if every and not (in_parts or report.get("sorted")):
            values = r.time / time_axis.scale_of(r.import_settings, "time_scale") if column is None else r.signals[column].data
            return clock_parts.find(np.asarray(values), spans)
        name = r.original_names.get(column, column) if column else r.time_source
        if not name:
            return None
        settings = {k: v for k, v in (r.import_settings or {}).items()
                    if k not in ("format", "segment", "time_scale", *clock_parts.KEYS)}
        fresh = self.open_file(r.file_path, {**settings, "time_column": name, "time_scale": 1.0, "clock_spans": spans})
        self.remove(fresh.id)
        return (fresh.load_report or {}).get("clock")

    @staticmethod
    def _rises(sg) -> bool:
        """Has this column a stretch that rises like a clock (all of it counts)."""
        v = np.asarray(sg.data, dtype=np.float64)
        v = v[np.isfinite(v)]
        if len(v) > 1 and np.all(np.diff(v) >= 0):
            return len(np.unique(v[:: max(1, len(v) // 1000)])) >= 5
        got = clock_parts.find(v)
        return bool(got and got["inside"] >= 0.01 * got["total"])          # (less: a lucky run in noise)

    def check_time_axis(self, run_id: str, column: Optional[str], spans: Optional[list] = None) -> dict:
        """Before a change: what the column would look like as the time, the parts of its clock where it
        starts again (`spans`: the person's own cuts), and which of the file's new signals and edits compute
        against time (their meaning changes with the axis)."""
        lr = self.get(run_id)
        info = self.time_axis_info(lr, candidates=True)
        out: dict = {"info": info}
        if column:
            sg = lr.run.signals.get(column)
            if sg is None or sg.time is not None or sg.labels:
                raise LoadError(f"{column} can not be the time of this file (it is not a numeric column on the file's time).")
            out["column"] = time_axis.analyze(np.asarray(sg.data), lr.run.original_names.get(column, column))
            out["brokenDerived"] = [n for n, d in list(self.derived.items()) if f"{run_id}/{column}" in d.sources]
        clock = self._clock_of(lr, column or None, spans) if info["canColumn"] else None
        if clock:
            out["clock"] = clock
            if not clock["parts"]:                       # nothing rises here: the columns of this file that do
                out["rising"] = [n for n in info["candidates"][:200] if n != column and self._rises(lr.run.signals[n])]
        out.update(self._time_dependent(run_id))
        return out

    def _time_dependent(self, run_id: str) -> dict:
        """New signals (and edits) of this file computed against time: derivative, integral,
        filters (a cut-off in Hz), expressions with deriv / integ / lowpass / highpass / t, and the
        user's Python operations (they may). Followed through signals made from signals."""
        timed = re.compile(r"\b(deriv|integ|lowpass|highpass|t)\b")

        def is_timed(d: DerivedDef) -> bool:
            if d.op in with_rule("timed") or d.op == "py":
                return True
            return d.op == "expr" and bool(timed.search(str(d.params.get("text") or d.params.get("expr") or "")))

        mine: Dict[str, bool] = {}

        def belongs(name: str, seen: frozenset = frozenset()) -> bool:
            if name in mine:
                return mine[name]
            d = self.derived.get(name)
            if d is None or name in seen:
                return False
            hit = any(src.startswith(run_id + "/") or (src.startswith(DERIVED_ID + "/")
                      and belongs(src.split("/", 1)[1], seen | {name})) for src in d.sources)
            mine[name] = hit
            return hit

        derived = [n for n, d in list(self.derived.items()) if belongs(n) and is_timed(d)]
        edits = [sid.split("/", 1)[1] for sid, spec in list(self.transforms.items())
                 if sid.startswith(run_id + "/") and (spec.get("dt") or timed.search(str(spec.get("expr") or "")))]
        return {"timedDerived": derived, "timedEdits": edits}

    def set_time_axis(self, run_id: str, column: Optional[str], scale: float, own_scale: float,
                      offset: float, times: Optional[List[float]] = None, parts: Optional[dict] = None) -> dict:
        """Change the file's time: another column (CSV / MAT / Parquet), a scale (the unit) and the
        offset, and `parts` (svcore/clock_parts.py: one part, all in a row, unwrapped; {} = the whole file;
        None = as it is, the whole file for another column). The file is read again in its place; signals made
        from it follow by themselves.
        Returns the file, the settings before (for Undo) and `times` (positions on the old axis:
        cursor, zoom, notes) on the new one - None where the rows moved."""
        lr = self.get(run_id)
        info = self.time_axis_info(lr)
        before = {"column": info["column"], "scale": info["scale"], "ownScale": info["ownScale"], "offset": info["offset"],
                  "parts": info["parts"]}
        settings = dict(lr.run.import_settings or {})
        settings.pop("format", None)
        # the column by its name in the app, or (Undo: the old time is a signal now, perhaps
        # renamed) by its name in the file
        target = None
        if column:
            col = str(column)
            if col in lr.run.signals:
                target = lr.run.original_names.get(col, col)
            elif col in lr.run.original_names.values() or col == info["column"]:
                target, col = col, next((n for n, o in lr.run.original_names.items() if o == col), col)
            else:
                raise LoadError(f"{col} is not a column of this file.")
        changes_column = target is not None and target != info["column"]
        if changes_column:
            if not info["canColumn"]:
                raise LoadError("The time of this file comes from the file itself; only its offset can be changed.")
            sg = lr.run.signals.get(col)
            if sg is None or sg.time is not None or sg.labels:
                raise LoadError(f"{col} can not be the time of this file (it is not a numeric column on the file's time).")
            settings["time_column"] = target
        if parts is not None or changes_column:
            if parts and not info["canColumn"]:
                raise LoadError("The time of this file comes from the file itself: it is not cut into parts.")
            for k in clock_parts.KEYS:
                settings.pop(k, None)
            settings.update({k: v for k, v in (parts or {}).items() if k in clock_parts.KEYS})
        reread = clock_parts.kept(settings) != info["parts"]      # the rows move; its name says which part
        for key, val in (("time_scale", scale), ("own_time_scale", own_scale)):
            v = float(val)
            if not np.isfinite(v) or v <= 0:
                raise LoadError("The scale must be a positive number (a negative one would turn time backwards).")
            if v != 1.0 and not info["canScale"]:
                raise LoadError("The time of this file comes from the file itself in seconds; only its offset can be changed.")
            if v == 1.0 and not (key == "time_scale" and time_axis.unit_from_name(info["column"] or "") not in (None, "s")):
                settings.pop(key, None)
            else:                                   # (1 kept where the column names a unit: the user's "as written")
                settings[key] = v
        old_time, old_offset = np.asarray(lr.run.time), float(lr.run.time_offset or 0.0)
        old_sorted = bool((lr.load_report or {}).get("sorted"))
        fresh = self._read_again(lr, settings, offset=float(offset), rename=reread)
        new_sorted = bool((fresh.load_report or {}).get("sorted"))
        same_rows = not reread and (not changes_column or (not old_sorted and not new_sorted))
        mapped = time_axis.map_times(old_time, old_offset, np.asarray(fresh.run.time), float(fresh.run.time_offset or 0.0),
                                     same_rows, list(times or []))
        return {"run": self.describe(fresh), "before": before, "times": mapped}

    def reload(self, run_id: str) -> LoadedRun:
        lr = self.get(run_id)
        if run_id in self.groups:                       # RG1: a joined recording is read again through its files
            for m in self.groups[run_id]["members"]:
                if m in self.runs:
                    self.reload(m)
            return self.get(run_id)
        if lr.run.file_path.startswith("python:"):      # T39: no file behind it
            raise LoadError("This data was sent from Python: send it again to update it.", "pushed")
        settings = dict(lr.run.import_settings or {})
        settings.pop("format", None)
        return self._read_again(lr, settings)

    def _read_again(self, lr: "LoadedRun", settings: dict, offset: Optional[float] = None,
                    rename: bool = False) -> "LoadedRun":
        """Read an open file again with these import settings, in its place: the same id (and
        therefore every signal reference), name, description and - unless given - time offset."""
        fresh = self.open_file(lr.run.file_path, settings)
        with self._lock:  # keep the id (and therefore every signal reference)
            self.runs.pop(fresh.id)
            self.order.remove(fresh.id)
            fresh.run.time_offset = lr.run.time_offset if offset is None else float(offset)
            fresh.run.description = lr.run.description
            # (rename: another part of its file than before - the ending the app gave goes, the new part's comes; a user's stays)
            own = lr.name
            if rename:
                own = own.removesuffix(_part_ending(lr.run, lr.load_report)) + _part_ending(fresh.run, fresh.load_report)
            fresh.id, fresh.name = lr.id, own
            fresh.last_change = lr.last_change
            self.runs[lr.id] = fresh
        if run_format(fresh.run) == "csv":
            from svcore.csv_loader import prune_cache
            prune_cache(source=os.path.abspath(fresh.run.file_path))   # its copy as it was: no longer read
        return fresh

    # live mode (A1: app/livewatch.py)
    def poll_appends(self) -> List[str]:
        changed = self.live.poll_appends()
        return changed + [g for g in self.groups_of(changed) if g not in changed]

    def activity(self) -> Dict[str, float]:
        return self.live.activity()

    def reload_all(self, progress=None, cancelled=None) -> Dict[str, list]:
        """Read every open file again (refresh all). Files dragged in as copies are skipped (they
        cannot follow the original). Returns {"reloaded": [...], "unchanged": [...], "errors": [...]}."""
        out: Dict[str, list] = {"reloaded": [], "unchanged": [], "errors": [], "skipped": []}
        ids = [rid for rid in self.order if rid in self.runs]
        for i, rid in enumerate(ids):
            if cancelled and cancelled():
                break
            lr = self.runs.get(rid)
            if lr is None:
                continue
            if lr.run.file_path.startswith((UPLOAD_DIR + os.sep, "python:")):   # copies, data sent from Python
                out["skipped"].append(rid)
                continue
            if progress:
                progress(i / max(1, len(ids)), lr.name)
                # the loader's own progress, inside this file's share of the bar
                from svcore.csv_loader import set_progress_context
                set_progress_context(lambda f, _ph, i=i, nm=lr.name: progress((i + f) / max(1, len(ids)), nm), cancelled)
            try:
                if _stat(lr.run.file_path) == lr.stat and lr.stat is not None:
                    out["unchanged"].append(rid)
                else:
                    self.reload(rid)
                    out["reloaded"].append(rid)
            except Exception as e:
                out["errors"].append({"id": rid, "name": lr.name, "message": str(e) or e.__class__.__name__})
        return out

    def newer_on_disk(self) -> Dict[str, float]:
        return self.live.newer_on_disk()

    def new_files(self, since: float, known: Optional[set] = None) -> List[dict]:
        return self.live.new_files(since, known)

    # the watcher's state, where callers (and tests) have always looked for it
    @property
    def poll_errors(self) -> Dict[str, str]:
        return self.live.poll_errors

    @property
    def writing(self) -> List[str]:
        return self.live.writing

    @property
    def _poll_lock(self) -> threading.Lock:
        return self.live.lock

    # ---------------------------------------------------------------- lookups
    def get(self, run_id: str) -> LoadedRun:
        lr = self.runs.get(run_id)
        if lr is None:
            raise FileClosed(run_id)
        return lr

    def folders_of(self, run_id: Optional[str]) -> Tuple[Optional[str], ...]:
        """The folder a file kept beside this recording is in (none: it is not open)."""
        lr = self.runs.get(run_id or "")
        path = (lr.run.beside or lr.run.file_path) if lr else None
        return (os.path.dirname(os.path.abspath(path)),) if path and not path.startswith("python:") else ()

    @contextmanager
    def _one_moment(self) -> Iterator[None]:
        """IV perf: inside it (one thread) a made signal's version is worked out once - a made signal of made signals
        (each read by several, a step naming another) was walked once per PATH to it: exponential in the depth, on
        every plot request. Opened by version(), signal() and describe_derived(); nested ones share the outer's."""
        if getattr(self._vmemo, "memo", None) is not None:
            yield
            return
        self._vmemo.memo = {}
        try:
            yield
        finally:
            self._vmemo.memo = None

    def unit_shown(self, sig_id: str) -> Optional[str]:
        """The unit a signal is shown in: a conversion's, else the file's own (a row of units, a name's ending) - None when
        its name says it in brackets, or nothing does."""
        spec = self.transforms.get(sig_id)
        rid, _, name = sig_id.partition("/")
        sg = self.runs[rid].run.signals.get(name) if rid in self.runs else None
        return (spec or {}).get("unit") or getattr(sg, "unit", None) or None

    def signal(self, sig_id: str) -> Tuple[np.ndarray, np.ndarray]:
        """Time (with run offset) and data for "<run_id>/<name>" or "derived/<name>"."""
        run_id, _, name = sig_id.partition("/")
        if run_id == DERIVED_ID:
            d = self.derived.get(name)
            if d is None:
                raise KeyError(sig_id)
            with self._one_moment():
                made = self._refresh_derived(d)
                # IV1: an edit in place on a made signal is a step on top of its recipe - applied after it, as on a file's
                spec = self.transforms.get(sig_id)
                return self._transformed(sig_id, made, spec) if spec and set(spec) - {"unit"} else made
        lr = self.get(run_id)
        if name not in lr.run.signals:
            raise KeyError(sig_id)
        raw = lr.run.get_signal_data(name)
        spec = self.transforms.get(sig_id)
        return self._transformed(sig_id, raw, spec) if spec and set(spec) - {"unit"} else raw   # (a unit alone: same values)

    def covers(self, run_ids: Sequence[str], later: Sequence[float] = ()) -> Optional[Tuple[float, float]]:
        """The time all these files cover (CMP-1): from where most signals of each have begun to where most have not ended -
        a signal that stops before is missing there. The middle signal's, not the first and last sample of any: one stray
        time in a file says nothing about the others. `later`: seconds added to each file's time."""
        ends = []
        for k, rid in enumerate(run_ids):
            r = self.get(rid).run
            own = [(float(t[0]) + off, float(t[-1]) + off) for t, _, off in (r.signal_parts(n) for n in r.signals) if len(t) >= 20]
            if not own:
                return None
            add = float(later[k]) if later else 0.0
            ends.append((float(np.median([a for a, _ in own])) + add, float(np.median([b for _, b in own])) + add))
        lo, hi = max(a for a, _ in ends), min(b for _, b in ends)
        return (lo, hi) if hi > lo else None

    def signal_parts(self, sig_id: str) -> Tuple[np.ndarray, np.ndarray, float]:
        """P1: (time, data, offset) with signal(sig_id) == (time + offset, data) - the run's time offset
        NOT applied, so a lookup (a plot window, the cursor, statistics) costs no copy of the time
        vector. A changed signal (transform) or a derived one: its own time, offset 0."""
        run_id, _, name = sig_id.partition("/")
        if run_id != DERIVED_ID:
            lr = self.get(run_id)
            if name not in lr.run.signals:
                raise KeyError(sig_id)
            spec = self.transforms.get(sig_id)
            if not (spec and set(spec) - {"unit"}):
                t, y, off = lr.run.signal_parts(name)
                return t, y, off
        t, y = self.signal(sig_id)
        return t, y, 0.0

    def _transformed(self, sig_id: str, raw, spec: dict):
        # P2: the shared memory cache (bytes, locked; the private OrderedDict raced: a KeyError from
        # it read as "signal missing" when two requests came at once)
        key = ("transform", sig_id, self._base_version(sig_id), self._ref_versions(sig_id, spec), json.dumps(spec, sort_keys=True))
        hit = MEMCACHE.get(key)
        if hit is not None:
            return hit
        t, y = apply_transform(raw[0], raw[1], spec, self._ref_reader(sig_id))
        MEMCACHE.drop(lambda k: k[0] == "transform" and k[1] == sig_id and k != key)   # an older version
        return MEMCACHE.put(key, (t, y), "transform", nbytes=own_bytes((t, y), [raw[0]]))

    def set_transforms(self, specs: Dict[str, Optional[dict]]) -> Dict[str, Optional[dict]]:
        """Set (or clear, with None) transforms; validates every one first. Returns the previous ones."""
        clean = {}
        new = {sid: normalize_transform(spec) for sid, spec in specs.items()}
        for sid in new:                               # IV1: a step that would make a signal read itself
            self._refuse_cycle(sid, specs=new)
        for sid, spec in specs.items():
            run_id, _, name = sid.partition("/")
            if run_id == DERIVED_ID:                  # IV1: a made signal's edit, on top of its recipe
                if name not in self.derived:
                    raise KeyError(sid)
            elif run_id not in self.runs or name not in self.runs[run_id].run.signals:
                raise KeyError(sid)
            spec = normalize_transform(spec)
            if spec:
                raw = (self._refresh_derived(self.derived[name]) if run_id == DERIVED_ID
                       else self.runs[run_id].run.get_signal_data(name))
                n = None if transform_refs(spec) else 64     # with other signals: all of x (they may start later)
                apply_transform(raw[0][:n], raw[1][:n], spec, self._ref_reader(sid))   # fails fast on a bad expression
            clean[sid] = spec
        previous = {sid: self.transforms.get(sid) for sid in clean}
        with self._lock:
            for sid, spec in clean.items():
                if spec:
                    self.transforms[sid] = spec
                else:
                    self.transforms.pop(sid, None)
        return previous

    def _ref_reader(self, sig_id: str):
        """Q89 / Q90: the reader of the other signals an edit of `sig_id` names, as read (raw):
        {Name} from its own file, {@<run id>:Name} from that file."""
        own = sig_id.partition("/")[0]

        def read(token: str):
            rid = ref_run(token) or own
            name = token[token.index(":") + 1:] if ref_run(token) else token
            if rid == DERIVED_ID:                     # IV1: {Name} in a made signal's edit - another made signal
                if name not in self.derived:          # deleted since: say what and what to do
                    on = sig_id.partition("/")[2] if sig_id.startswith(DERIVED_ID + "/") else self.short_name(sig_id)
                    raise OpError(f"The step on {on} uses {name}, which is not a made signal (deleted, or never made): "
                                  f"remove the step or make {name}.")
                return self.signal(f"{DERIVED_ID}/{name}") if f"{DERIVED_ID}/{name}" != sig_id else None
            lr = self.runs.get(rid)
            if lr is None and ref_run(token):
                # like a derived signal whose source file was closed: not shown, never made up
                raise KeyError(f"{name}: its file is no longer open.")
            if lr is None or name not in lr.run.signals:
                return None
            return lr.run.get_signal_data(name)
        return read

    def _ref_versions(self, sig_id: str, spec: Optional[dict]):
        """Q90: the data versions of the OTHER files an edit reads - part of its cache key, so a
        reload of such a file (live mode) recomputes it."""
        own = sig_id.partition("/")[0]
        refs = [self._ref_id(sig_id, tk) for tk in transform_refs(spec)]
        rids = sorted({r.partition("/")[0] for r in refs} - {own, DERIVED_ID})
        # IV1: a made signal named in a step - its own version (its recipe, its sources, its steps); the edited
        # signal's own file is in the base version already
        made = tuple(self.version(r) for r in sorted(r for r in refs if r.startswith(DERIVED_ID + "/")))
        return tuple(self._raw_version(f"{r}/") for r in rids) + made

    @staticmethod
    def _ref_id(sig_id: str, token: str) -> str:
        """The signal id a step's {Name} / {@<run id>:Name} names - {Name}: of the edited signal's own file."""
        rid = ref_run(token)
        return f"{rid}/{token[token.index(':') + 1:]}" if rid else f"{sig_id.partition('/')[0]}/{token}"

    def _reads(self, sig_id: str, specs: Optional[Dict[str, Optional[dict]]] = None,
               recipes: Optional[Dict[str, List[str]]] = None) -> List[Tuple[str, str]]:
        """IV1: what reading a signal reads that can lead back to it, as (id, "made" | "step") - a made signal's recipe
        sources (read with their own steps) and the MADE signals a step on any signal names (a file's signal named in a
        step is read as recorded: not followed). `specs` / `recipes`: steps and recipes about to be set, in place of the
        ones there are."""
        run_id, _, name = sig_id.partition("/")
        out: List[Tuple[str, str]] = []
        if run_id == DERIVED_ID:
            d = self.derived.get(name)
            src = (recipes or {}).get(name, d.sources if d else [])
            out += [(x, "made") for x in src]
        spec = specs[sig_id] if specs is not None and sig_id in specs else self.transforms.get(sig_id)
        # a step reads a FILE's signal as recorded (_ref_reader: raw, never its own step) - no way back from there; a
        # made signal it reads with its recipe and steps, which may lead back
        out += [(r, "step") for r in (self._ref_id(sig_id, tk) for tk in transform_refs(spec)) if r.startswith(DERIVED_ID + "/")]
        return out

    def _refuse_cycle(self, sig_id: str, specs: Optional[Dict[str, Optional[dict]]] = None,
                      recipes: Optional[Dict[str, List[str]]] = None) -> None:
        """IV1: the one check that a signal would not be read from itself - through recipes (a made signal of a made
        signal) and through steps that name other signals, both. OpError (a 400) saying the way round."""
        path: List[Tuple[str, str]] = []
        seen: Set[str] = set()

        def walk(at: str) -> bool:
            for nxt, kind in self._reads(at, specs, recipes):
                path.append((nxt, kind))
                if nxt == sig_id:
                    return True
                if nxt not in seen:
                    seen.add(nxt)
                    if walk(nxt):
                        return True
                path.pop()
            return False
        if not walk(sig_id):
            return
        label = lambda x: x.partition("/")[2] if x.startswith(DERIVED_ID + "/") else self.short_name(x)  # noqa: E731
        me = label(sig_id)
        words = []
        for i, (nxt, kind) in enumerate(path):
            if i == 0:
                words.append(f"its step uses {label(nxt)}" if kind == "step" else f"it is made from {label(nxt)}")
            else:
                words.append(f"whose step uses {label(nxt)}" if kind == "step" else f"which is made from {label(nxt)}")
        raise OpError(f"{me} would depend on itself: {', '.join(words)}. Use a signal that is not made from {me}.")

    def _base_version(self, sig_id: str):
        """What an edit of `sig_id` is applied to: the file's data, or (IV1) a made signal's recipe and its sources."""
        run_id, _, name = sig_id.partition("/")
        if run_id == DERIVED_ID:
            d = self.derived.get(name)
            return ("d", name, d.serial, tuple(self.version(s) for s in d.sources)) if d else None
        return self._raw_version(sig_id)

    def _raw_version(self, sig_id: str):
        run_id = sig_id.partition("/")[0]
        lr = self.runs.get(run_id)
        g = self.groups.get(run_id)
        if lr and g:                                  # RG1: a joined recording changes when one of its files does
            return (run_id, lr.run.uid, tuple(self._raw_version(m + "/") for m in g["members"]), lr.run.time_offset)
        return (run_id, lr.run.uid, lr.run.data_version, lr.run.time_offset) if lr else None

    def version(self, sig_id: str):
        """Changes whenever the signal's data changes (cache key)."""
        run_id, _, name = sig_id.partition("/")
        if run_id == DERIVED_ID:
            memo = getattr(self._vmemo, "memo", None)
            if memo is None:
                with self._one_moment():
                    return self.version(sig_id)
            if sig_id not in memo:
                made = self._base_version(sig_id)
                spec = self.transforms.get(sig_id)
                memo[sig_id] = (made, self._ref_versions(sig_id, spec), json.dumps(spec, sort_keys=True)) if (made and spec) else made
            return memo[sig_id]
        base = self._raw_version(sig_id)
        fix = self.read_as.get(name)
        if base and fix is not None:                  # 26.A5: read another way -> what is made from it changes
            base = (*base, fix)
        spec = self.transforms.get(sig_id)
        return (base, self._ref_versions(sig_id, spec), json.dumps(spec, sort_keys=True)) if (base and spec) else base

    # -------------------------------------------------------------- derived
    def _refresh_derived(self, d: DerivedDef) -> Tuple[np.ndarray, np.ndarray]:
        """The derived signal's (time, data), computed again when a source changed."""
        versions = tuple(self.version(s) for s in d.sources)
        # P2: kept in the shared memory cache (bounded in bytes) - computed again when pushed out
        key = ("derived", d.name, d.serial, versions)
        hit = MEMCACHE.get(key)
        if hit is not None:
            return hit
        if any(v is None for v in versions):
            raise KeyError("A source signal of this derived signal is no longer open.")
        rep: dict = {}
        t, y = compute(d.op, [self.signal(s) for s in d.sources], d.params, [self.is_state(s) for s in d.sources], rep)
        d.report = rep
        MEMCACHE.drop(lambda k: k[0] == "derived" and k[1] == d.name and k != key)
        return MEMCACHE.put(key, (t, y), "derived", nbytes=own_bytes((t, y), [self.signal_parts(s)[0] for s in d.sources]))

    def short_name(self, sig_id: str) -> str:
        run_id, _, name = sig_id.partition("/")
        if run_id == DERIVED_ID:
            return name
        lr = self.runs.get(run_id)
        # add the file name only when another open file has a signal with the same name
        clash = any(rid != run_id and name in o.run.signals for rid, o in list(self.runs.items()))
        return f"{name} ({lr.name})" if lr and clash else name

    def add_derived(self, op: str, sources: List[str], params: dict, name: Optional[str] = None,
                    legacy: bool = False, unit: Optional[str] = None) -> DerivedDef:
        """legacy: a recipe restored from a session / autosave. C3: an operation with a missing-data
        policy always stores it explicitly - a new recipe "propagate", a restored one WITHOUT `nan`
        (saved before 1.23) "legacy", so its numbers stay what they were; Undo and Clear re-send the
        listed params, which carry it. C2b: the same for `hold` (an operation that aligns sources) -
        new true, restored without it false (a state source interpolated as before 1.23)."""
        for s in sources:
            self.signal(s)  # validates ids (KeyError)
        params = dict(params or {})
        if op in NAN_OPS and "nan" not in params:
            params["nan"] = "legacy" if legacy else "propagate"
        if op in HOLD_OPS and "hold" not in params:
            params["hold"] = not legacy     # C2b: saved before 1.23 -> the old alignment, old numbers
        if op in SAMPLING_OPS and "sampling" not in params:
            params["sampling"] = "samples" if legacy else "time"   # 26.A3: likewise
        if len(sources) > 1 and op != "py" and "holes" not in params:
            params["holes"] = not legacy    # saved up to 1.62: read across the time a source was not measured, old numbers
        if not legacy:
            self._angles_of(op, sources, params)
        # NC2-F: the integral of a rate per hour counts in hours (lb/h -> lb) - where the unit follows from the sources; kept
        # with the recipe, so a recipe saved before keeps its numbers
        if op in with_rule("per") and not legacy and "per" not in params and (unit == "auto" or (unit is None and not (name or "").strip())):
            per = rate_time(self._unit_of_signal(sources[0])) if sources else None
            if per:
                params["per"] = per
        d = DerivedDef(name="", op=op, sources=list(sources), params=params)
        base = (name or "").strip()
        if not base:                       # CC20 (advocate N4): a long formula is not a name - cut, the whole formula
            base = d.formula(self.short_name)          # stays the signal's formula (its tooltip, the Inspector)
            if len(base) > AUTO_NAME_MAX:
                base = base[:AUTO_NAME_MAX - 1].rstrip() + "…"
        # M3 (student review): the result's unit, written after its name as a file's header writes it ("x [rad]"):
        # given, or followed from the operation and its sources' units ("auto"; also for a name made here).
        # A name given by a caller without unit= (a template, a session) is kept exactly - others refer to it.
        # ("rad(Roll)": what stands in the brackets is the signal it is made of, not a unit)
        of_source = unit_of(base) in {re.sub(r"\s*\[[^\[\]]*\]\s*$", "", s.partition("/")[2]) for s in sources}
        if not legacy and unit != "" and (of_source or not unit_of(base)):
            want = unit.strip() if unit and unit != "auto" else None
            if want is None and (unit == "auto" or not (name or "").strip()):
                want = infer_unit(op, params, [self._unit_of_signal(s) for s in sources])
            if want:
                base = f"{base} [{want}]"
        base = base.replace("/", "∕")  # "/" separates run id and name in signal ids
        # the name chosen and held under the lock: two signals made at once took the same free name, and the
        # second replaced the first (a stress test, 2026-11-18); the computing itself runs outside the lock
        with self._lock:
            final, k = base, 2
            while final in self.derived or final in self._naming:
                final, k = f"{base} ({k})", k + 1
            self._naming.add(final)
        try:
            d.name = final
            self.check_recipe(final, d.sources)   # IV1: a step or recipe left naming this name must not lead back
            self._refresh_derived(d)       # compute now so errors surface immediately
            with self._lock:
                self.derived[final] = d
        finally:
            with self._lock:
                self._naming.discard(final)
        return d

    def _angles_of(self, op: str, sources: List[str], params: dict) -> None:
        """A source that is an angle going through its wrap here (359 -> 1): written into a NEW recipe, so its derivative, its
        filter and a difference of it have no jump of a turn - a saved recipe keeps its numbers (as `nan`, `hold`)."""
        wraps = op in with_rule("wrap")                  # a difference: `wrap`, the short way round
        if not (wraps or op == "expr" or op in with_rule("angle") | with_rule("turns")) or "angle" in params or wraps and "wrap" in params:
            return
        per = [self.turn_of(s) for s in sources[:8]]
        if wraps:
            if len(per) == 2 and any(per) and len({p for p in per if p}) == 1 and self._unit_of_signal(sources[0]) == self._unit_of_signal(sources[1]):
                params["wrap"] = 360 if next(p for p in per if p) == 360.0 else "2pi"
        elif any(per):
            params["angle"] = per

    def turn_of(self, sig_id: str) -> Optional[float]:
        """The full turn (360, 2 pi) of a signal that is an angle going through its wrap, else None; looked for once per
        version of its data (the cursor asks at every move)."""
        from svcore.reportparts import turns_over
        unit = self._unit_of_signal(sig_id)
        if un.turn(unit) is None:
            return None
        key, hit = (self.version(sig_id), unit), self._turn.get(sig_id)
        if hit is None or hit[0] != key:
            hit = self._turn[sig_id] = (key, turns_over(sig_id.partition("/")[2], unit, self.signal(sig_id)[1]))
        return hit[1]

    def _unit_of_signal(self, sig_id: str) -> Optional[str]:
        """A signal's unit: a unit set on it (a conversion), else the one written after its name."""
        spec = self.transforms.get(sig_id) or {}
        if spec.get("unit"):
            return str(spec["unit"])
        run_id, _, name = sig_id.partition("/")          # RL-H: the unit the reader found ("pitch_deg")
        if run_id == DERIVED_ID:
            return self._made_unit(name)
        own = unit_of(name.replace("∕", "/"))
        if own:
            return own
        lr = self.runs.get(run_id)
        sg = lr.run.signals.get(name) if lr else None
        return getattr(sg, "unit", None) if sg is not None else None

    def _made_unit(self, name: str, deep: int = 0) -> Optional[str]:
        """The unit of a made signal: in square brackets after its name ("derivative(heading_deg)" has the name of a signal in round
        ones), else what follows from its operation and its sources' units."""
        m = re.search(r"\[([^\[\]]*[A-Za-z%°µΩ‰/][^\[\]]*)\]\s*$", name.replace("∕", "/"))
        if m:
            return m.group(1).strip()
        d = self.derived.get(name)
        if d is None or deep > 20:
            return None
        units = [(self.transforms.get(s) or {}).get("unit") or self._made_unit(s.partition("/")[2], deep + 1) if s.startswith(f"{DERIVED_ID}/")
                 else self._unit_of_signal(s) for s in d.sources]
        try:
            return infer_unit(d.op, d.params, units)
        except (TypeError, ValueError):
            return None

    def remove_derived(self, name: str, edit: bool = False):
        """edit: its edit in place goes too (a delete); a recipe replaced under its name (restore, Edit how it is
        made) keeps it (IV1)."""
        with self._lock:
            self.derived.pop(name, None)
            if edit:
                self.transforms.pop(f"{DERIVED_ID}/{name}", None)

    def order_derived(self, order: List[str]) -> None:
        """The made signals in the list as `order` says; those it does not name after them, as they are."""
        with self._lock:
            self.derived = {n: self.derived[n] for n in [*(x for x in order if x in self.derived), *(x for x in self.derived if x not in order)]}

    def rename_derived(self, old: str, new: str) -> str:
        """A derived signal's new name, in place (its place in the list kept): the signals made from
        it now name it so - their sources, and the {name} in a formula's text. Returns the name
        given ("/" is replaced: it separates the run id and the name in signal ids)."""
        new = new.strip().replace("/", "∕")
        if not new:
            raise ValueError("The name is empty.")
        with self._lock:
            if old not in self.derived:
                raise KeyError(old)
            if new == old:
                return new
            if new in self.derived:
                raise ValueError(f"A signal named \"{new}\" already exists - choose another name.")
            items = list(self.derived.items())
            before = ([(d, d.name, list(d.sources), d.params) for _n, d in items], dict(self.transforms))   # IV1: to roll back
            self.derived.clear()
            for name, d in items:
                if name == old:
                    d.name = new
                    name = new
                    if f"{DERIVED_ID}/{old}" in self.transforms:     # IV1: its edit in place follows it
                        self.transforms[f"{DERIVED_ID}/{new}"] = self.transforms.pop(f"{DERIVED_ID}/{old}")
                d.sources = [f"{DERIVED_ID}/{new}" if x == f"{DERIVED_ID}/{old}" else x for x in d.sources]
                text = d.params.get("text") if isinstance(d.params, dict) else None
                if isinstance(text, str) and "{" + old + "}" in text:
                    d.params = {**d.params, "text": text.replace("{" + old + "}", "{" + new + "}")}
                self.derived[name] = d
            # IV1: a step that names it ({old} on a made signal, {@derived:old} anywhere) follows it too
            for sid, spec in list(self.transforms.items()):
                expr = str(spec.get("expr") or "")
                hits = {tk for tk in transform_refs(spec) if self._ref_id(sid, tk) == f"{DERIVED_ID}/{old}"}
                for tk in hits:
                    expr = expr.replace("{" + tk + "}", "{" + tk[:len(tk) - len(old)] + new + "}")
                if hits:
                    self.transforms[sid] = {**spec, "expr": expr}
        try:                    # a reference left by a deleted signal of that name would now reach it again
            self._refuse_cycle(f"{DERIVED_ID}/{new}")
        except OpError:
            with self._lock:
                self.derived.clear()
                for d, nm, src, prm in before[0]:
                    d.name, d.sources, d.params = nm, src, prm
                    self.derived[nm] = d
                self.transforms.clear()
                self.transforms.update(before[1])
            raise
        return new

    def check_recipe(self, name: str, sources: List[str]) -> None:
        """IV1: a recipe about to be made (or made again) under `name` would not read itself (OpError)."""
        self._refuse_cycle(f"{DERIVED_ID}/{name}", recipes={name: list(sources)})

    def invalidate_derived(self, op: Optional[str] = None) -> List[str]:
        """F34: recompute these derived signals on their next read (op None = all) - for the
        Python operations, whose code can change while their sources do not."""
        hit = []
        with self._lock:
            for name, d in self.derived.items():
                if op is None or d.op == op:
                    d.invalidate()
                    hit.append(name)
        return hit

    @staticmethod
    def _log_summary(run: Run) -> Optional[dict]:
        """Counts for files that carry a flight log's parameters / events (ArduPilot .bin).
        None for every other file, so nothing log-related appears for them."""
        df = getattr(run, "_flightlog", None)
        if df is None or not (df.param_first or df.events):
            return None
        return {"params": len(df.param_first), "events": len(df.events),
                "errors": sum(1 for e in df.events if e["level"] == "error"),
                "warnings": sum(1 for e in df.events if e["level"] == "warning")}

    def log_info(self, run_id: str) -> Optional[dict]:
        lr = self.runs.get(run_id)
        if lr is None:
            return None
        df = getattr(lr.run, "_flightlog", None)
        if df is None:
            return None
        info = df.log_info()
        info["timeOffset"] = float(lr.run.time_offset or 0.0)
        return info

    def labels(self, sig_id: str) -> Optional[Dict[int, str]]:
        run_id, _, name = sig_id.partition("/")
        lr = self.runs.get(run_id)
        sg = lr.run.signals.get(name) if lr else None
        return sg.labels if sg is not None else None

    def is_state(self, sig_id: str) -> bool:
        """Text values, or a numeric signal with a few whole-number levels (gear, mode number...) - or
        what the user said it is (26.A5; texts are always states)."""
        return bool(self.labels(sig_id)) or self.is_discrete(sig_id)

    def set_read_as(self, names: Dict[str, str]) -> None:
        """26.A5: the user's corrections, all of them (the workspace's map replaces the old one)."""
        clean = {str(k): v for k, v in (names or {}).items() if v in ("state", "value")}
        with self._lock:
            self.read_as = clean

    def is_discrete(self, sig_id: str) -> bool:
        """A numeric signal read as a state: the user's correction for its name (the session's *Read as*), else the
        recording's names file (`states`), else detected."""
        rid, _, name = sig_id.partition("/")
        fix = self.read_as.get(name)
        if fix is not None and rid != DERIVED_ID:
            return fix == "state"
        if rid != DERIVED_ID and rid in self.runs:      # REV-S3: the recording's names file, under the session's choice
            from app.names import names_of
            if name in (names_of(self, rid).get("states") or []):
                return True
        return self.detected_discrete(sig_id)

    def detected_discrete(self, sig_id: str) -> bool:
        # one entry per signal, for its current version: keyed by version it gained an entry per
        # signal on every live update (a slow leak over a long live session)
        # the same loaded file and the same edit: rows appended in live mode do not turn a signal
        # into a state one or back - re-testing every signal on every live update (up to 200k
        # samples each, for files of up to WIDE signals) cost more than a second per poll
        run_id, _, _name = sig_id.partition("/")
        lr = self.runs.get(run_id)
        ver = repr((lr.run.uid, json.dumps(self.transforms.get(sig_id), sort_keys=True)) if lr is not None
                   else self.version(sig_id))
        hit = self._discrete.get(sig_id)
        if hit is None or hit[0] != ver:
            try:
                val = is_discrete(self.signal(sig_id)[1], name=_name)
            except (KeyError, ValueError, TypeError):    # closed, or not numbers
                val = False
            hit = self._discrete[sig_id] = (ver, val)
        return hit[1]

    # ------------------------------------------------------------ RG1: recordings joined from several files
    def groups_of(self, rids) -> List[str]:
        """The joined recordings that have one of these runs as a file."""
        want = set(rids)
        return [g for g, d in self.groups.items() if want & set(d["members"])]

    def collapse_groups(self, rids) -> List[str]:
        """A report's or a check's recordings: a joined recording in place of its files (never both - the same
        signals would be counted twice). A file whose joined recording is open counts only through it."""
        rids = list(rids)
        hidden = {m for g, d in self.groups.items() if g in self.runs for m in d["members"]}
        out = [r for r in rids if r not in hidden]
        for g in self.groups:                         # a file asked for alone: its joined recording instead
            if g not in out and any(r in self.groups[g]["members"] for r in rids):
                out.append(g)
        return out

    def set_groups(self, groups: List[dict]) -> List[str]:
        """The workspace's joined recordings (ws.recordingGroups), all of them: what is missing is made, what is
        gone is removed, a group whose files changed is made again. Idempotent (Undo, Redo and a restored session
        all come here). Returns the ids that changed."""
        from svcore import recgroup
        want: Dict[str, dict] = {}
        for g in groups or []:
            gid, members = str(g.get("id") or ""), [m for m in (g.get("members") or []) if m in self.runs and m not in self.groups]
            if not gid or "/" in gid or gid == DERIVED_ID or len(members) < 2 or (gid in self.runs and gid not in self.groups):
                continue
            want[gid] = {"name": str(g.get("name") or "recording"), "members": members}
        changed, joined = [], False
        for gid in [g for g in self.groups if g not in want]:
            joined = True
            self.groups.pop(gid, None)
            with self._lock:
                self.runs.pop(gid, None)
                if gid in self.order:
                    self.order.remove(gid)
            changed.append(gid)
        for gid, d in want.items():
            old = self.groups.get(gid)
            if old and old["members"] == d["members"]:
                if old["name"] != d["name"]:
                    old["name"] = d["name"]
                    self.runs[gid].name = d["name"]
                    changed.append(gid)
                continue
            labels = recgroup.part_labels([self.runs[m].name for m in d["members"]])

            def resolver(mid: str):
                return lambda: (self.runs[mid].run if mid in self.runs else None)
            run = recgroup.link_run(d["name"], [(lb, self.runs[m].name, resolver(m)) for lb, m in zip(labels, d["members"])],
                                    "python:group/" + gid, beside=self._beside_of(d["members"][0], d["name"]))
            lr = LoadedRun(id=gid, run=run, name=d["name"])
            lr.last_change = lr.read_at = time.time()
            if old:
                run.time_offset = self.runs[gid].run.time_offset
            with self._lock:
                self.runs[gid] = lr
                if gid not in self.order:           # FX: in its first file's place (A's files joined stay first)
                    first = d["members"][0]
                    self.order.insert(self.order.index(first) if first in self.order else len(self.order), gid)
            self.groups[gid] = {**d, "labels": labels}
            changed.append(gid)
            joined = True
        if joined:
            # FX (owner, 2026-12-17): the recordings read A, B, C... in their order after a join or a split, each the
            # palette colour of its place - not the first file's letter (three recordings of eleven files were A, F, K
            # and K was A's blue again)
            with self._lock:
                self._apply_order()
                self._renumber()
        return changed

    def _beside_of(self, member: str, name: str) -> Optional[str]:
        path = self.runs[member].run.file_path
        if path.startswith("python:"):
            return None
        return os.path.join(os.path.dirname(os.path.abspath(path)), re.sub(r"[\\/:*?\"<>|]+", "_", name) + ".csv")

    def group_suggestions(self) -> dict:
        """RG2: the open files that look like one recording, and the recordings that look like different flights."""
        from svcore import chain as ch
        from svcore import recgroup
        files = []
        for rid in self.order:
            lr = self.runs.get(rid)
            if lr is None or rid in self.groups or lr.run.file_path.startswith("python:"):
                continue
            names = list(lr.run.signals)
            try:
                stages = list(ch.plan([f"{rid}/{n}" for n in names]).get("stages") or [])
            except Exception:                            # the names alone: never a reason to fail the offer
                stages = []
            r = lr.run
            files.append({"id": rid, "name": lr.name, "path": r.file_path, "start": float(r.start_time) + float(r.time_offset or 0),
                          "end": float(r.end_time) + float(r.time_offset or 0), "names": names, "stages": stages})
        out = recgroup.suggest(files)
        in_group = {m for d in self.groups.values() for m in d["members"]}
        out["groups"] = [g for g in out["groups"] if not (set(g["ids"]) & in_group)]
        return out

    @staticmethod
    def _site_of(r) -> dict:
        """what the site file beside a recording says of it: where its local metres start (INS-L3), the vehicle to draw"""
        from svcore.site import origin_beside, vehicle_beside
        path = r.beside or r.file_path
        o, v = origin_beside(path), vehicle_beside(path)
        return {**({"siteOrigin": {"at": o["at"], "via": o["via"]}} if o else {}), "vehicle": v.get("kind") or vehicle_of(list(r.signals)),
                **({"vehicleReach": v["reach"]} if v.get("reach") else {})}

    def describe(self, lr: LoadedRun) -> dict:
        r = lr.run
        g = self.groups.get(lr.id)
        if g:                                         # RG1: its span as its files are now
            from svcore import recgroup
            recgroup.refresh(r, [self.runs[m].run if m in self.runs else None for m in g["members"]])
        return {
            "id": lr.id,
            "name": lr.name,
            "path": r.file_path,
            "format": "group" if g else (run_format(r) if run_format(r) in ("mat", "bin", "tlog", "ulg", "mcap", "hdf5", "parquet") else "csv"),
            **({"group": {"members": list(g["members"]), "labels": list(g["labels"])}} if g else {}),
            **({"log": self._log_summary(r)} if self._log_summary(r) else {}),
            **self._site_of(r),                                  # INS-L3; WA-14: the model its map draws
            "samples": int(r.sample_count),
            "version": f"{r.uid}.{r.data_version}" + ("." + ".".join("%d.%d" % (self.runs[m].run.uid, self.runs[m].run.data_version) for m in g["members"] if m in self.runs) if g else ""),  # F34
            "start": float(r.start_time) + float(r.time_offset or 0),
            "end": float(r.end_time) + float(r.time_offset or 0),
            "timeOffset": float(r.time_offset or 0),
            **self.mark(lr.id),                                  # T46: "tag", "color"
            # FX: which of them the user chose (saved with the session, so a join after it opens keeps them)
            **({"markHand": sorted(self.hand[lr.id])} if self.hand.get(lr.id) else {}),
            "importSettings": {k: v for k, v in (r.import_settings or {}).items()},
            "timeAxis": self.time_axis_info(lr),
            # discrete detection reads every column: for wide files it is done on demand instead
            "signals": [{"id": f"{lr.id}/{n}", "name": n, **_rate_of(sg, r),
                         # (a big log's values not read yet: on demand too - describing must not read them all)
                         "discrete": True if sg.labels else (self.is_discrete(f"{lr.id}/{n}")
                                                             if len(r.signals) <= WIDE and getattr(sg, "loaded", True) else None),
                         **({"labels": {str(k): v for k, v in sg.labels.items()}} if sg.labels else {}),
                         **({"unit": sg.unit} if getattr(sg, "unit", None) else {}),     # RL-H: "pitch_deg" is in deg
                         **({"stem": suffix_stem(n)} if getattr(sg, "unit", None) and suffix_unit(n) == sg.unit else {}),   # NC2-E: its name without that ending
                         **({"transform": self.transforms[f"{lr.id}/{n}"]} if f"{lr.id}/{n}" in self.transforms else {})}
                        for n, sg in list(r.signals.items())],
            "report": lr.load_report,
            **self._names_info(lr.id),
            "description": r.description or "",
            # dragged into a browser window: the app works on a COPY, edits to the original are not seen
            "copy": os.path.abspath(lr.run.file_path).startswith(UPLOAD_DIR + os.sep),
            # Q123: when the version shown was saved to the disk (the file list shows it) and when the
            # app read it
            **({"fileTime": lr.stat[1] / 1e9} if lr.stat else {}),
            **({"readAt": lr.read_at} if lr.read_at else {}),
        }

    def _names_info(self, rid: str) -> dict:
        """REV-S3: the recording's names file, when it has one - the page's pair finder (desired.ts) reads it too"""
        from app.names import names_of
        n = names_of(self, rid)
        if not n["file"]:
            return {}
        return {"names": {"file": n["file"], "pairs": [list(p) for p in n["pairs"]], "notPairs": [list(p) for p in n["notPairs"]],
                          "ignore": list(n["ignore"]), "states": list(n["states"]),
                          **({"objects": list(n["objects"])} if n.get("objects") else {}),
                          **({"roles": dict(n["roles"])} if n.get("roles") else {}),
                          **({"reference": n["reference"]} if n.get("reference") else {}),
                          **({"error": n["error"]} if n["error"] else {})}}

    def describe_derived(self) -> Optional[dict]:
        if not self.derived:
            return None
        with self._lock:                           # a copy under the lock: another request may add one meanwhile
            items = list(self.derived.items())
        with self._one_moment():                   # IV perf: each made signal's version once for the whole list
            return self._describe_derived(items)

    def _describe_derived(self, items: List[Tuple[str, DerivedDef]]) -> dict:
        sigs = []
        for name, d in items:
            unit = self._made_unit(name)
            try:
                t, y = self.signal(f"{DERIVED_ID}/{name}")
                ok, n = True, len(t)
                finite = int(np.count_nonzero(np.isfinite(np.asarray(y, dtype=float))))
            except (KeyError, ValueError):     # a source was closed / the formula fails now
                ok, n, finite = False, 0, 0
            sigs.append({"id": f"{DERIVED_ID}/{name}", "name": name, "discrete": False, "op": d.op,
                         "sources": d.sources, "params": d.params, "formula": d.formula(self.short_name),
                         "valid": ok, "samples": n, "finite": finite, "version": _vkey(self.version(f"{DERIVED_ID}/{name}")),
                         **({"unit": unit} if unit else {}),
                         **({"transform": self.transforms[f"{DERIVED_ID}/{name}"]} if f"{DERIVED_ID}/{name}" in self.transforms else {}),
                         **({"quality": d.report} if ok and d.report else {})})
        return {"id": DERIVED_ID, "name": "Derived", "path": "", "format": "derived", "samples": 0,
                "start": 0, "end": 0, "timeOffset": 0, "importSettings": {}, "signals": sigs, "report": {}}

    def list(self) -> List[dict]:
        # the open files taken under the lock, described outside it: a request that opens, closes or makes a
        # signal meanwhile cannot change what is being walked (48 requests at once: "dictionary changed size")
        with self._lock:
            loaded = [self.runs[i] for i in self.order if i in self.runs]
        out = [self.describe(lr) for lr in loaded]
        d = self.describe_derived()
        return out + ([d] if d else [])


store = Store()
