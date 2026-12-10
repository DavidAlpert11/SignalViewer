"""T40b: CAN bus logs decoded with .dbc files (svcore/dbc.py) - our own readers, MIT.

Log formats:
  * candump log (`candump -l`):      (1436509052.249713) can0 123#DEADBEEF   (FD: 123##1DEADBEEF)
  * candump screen output:           (1436509052.249713)  can0  123   [4]  DE AD BE EF
  * Vector ASC (classic CAN lines):     0.010000 1  123x  Rx   d 8 01 02 03 04 05 06 07 08
    and CAN FD lines (REV B2):          0.500000 CANFD 1 Rx 18FF0010x [name] 1 0 9 12 00 01 ... 0B ...
  * Vector BLF and ASAM MF4 bus logging (REV B2) - binary: read through python-can (and asammdf for MF4), the
    optional `[can]` extra (LGPL, and asammdf brings pandas / lxml / canmatrix: kept out of the packages; the
    app says what to install). An MF4 with no CAN frames is a measurement file: its channels are read as signals
    (no .dbc needed).
  * CSV with a time, an id and a data column (data as hex bytes): time,id,data / 0.01,0x123,DEADBEEF

The .dbc files used: every .dbc next to the log and in the readers folder (T60); a message in
several of them is taken from the first (the log's folder first). Without any .dbc the reader
says where to put one. Frames whose id is in no .dbc are counted in the load report.
"""
import csv
import io
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from svcore.dbc import DbcError, decode_message, frame_key, parse_dbc
from svcore.models import Run, Signal

CAN_EXTS = (".asc", ".log", ".blf", ".mf4")
BINARY_CAN = (".blf", ".mf4")

_CANDUMP_LOG = re.compile(r"^\((\d+(?:\.\d+)?)\)\s+(\S+)\s+([0-9A-Fa-f]{1,8})(##?)([0-9A-Fa-f.]*|R\d*)\s*$")
_CANDUMP_SCREEN = re.compile(r"^(?:\((\d+(?:\.\d+)?)\)\s+)?(\S+)\s+([0-9A-Fa-f]{1,8})\s+\[(\d+)\]\s*((?:[0-9A-Fa-f]{2}\s*)*)")
_ASC = re.compile(r"^\s*(\d+(?:\.\d+)?)\s+(\d+)\s+([0-9A-Fa-f]+)(x?)\s+(Rx|Tx)\s+d\s+(\d+)\s*((?:[0-9A-Fa-f]{2}\s*)*)", re.I)


class CanError(ValueError):
    pass


class CanExtraMissing(CanError):
    """A .blf / .mf4 with the optional [can] extra not installed (the app says it in its own language)."""


def _frames_text(text: str) -> Tuple[List[Tuple[float, int, bool, bytes, str]], str]:
    """(time, id, extended, data, channel) for every frame line, and the format found."""
    out: List[Tuple[float, int, bool, bytes, str]] = []
    fmt = ""
    lines = text.splitlines()
    head = "\n".join(lines[:5]).lower()
    if "," in (lines[0] if lines else "") and "id" in head.split("\n")[0]:
        return _frames_csv(text), "csv"
    for line in lines:
        m = _CANDUMP_LOG.match(line)
        if m:
            fmt = fmt or "candump"
            ident, payload = m.group(3), m.group(5)
            if payload.startswith("R"):                       # remote request: no data
                continue
            if m.group(4) == "##":                            # CAN FD: one flags nibble, then the data
                payload = payload[1:]
            payload = payload.replace(".", "")
            out.append((float(m.group(1)), int(ident, 16), len(ident) > 3, bytes.fromhex(payload), m.group(2)))
            continue
        m = _ASC.match(line)
        if m:
            fmt = fmt or "asc"
            data = bytes.fromhex(m.group(7).replace(" ", ""))[:int(m.group(6))]
            out.append((float(m.group(1)), int(m.group(3), 16), bool(m.group(4)), data, m.group(2)))
            continue
        if "CANFD" in line:
            fd = _asc_fd(line)
            if fd:
                fmt = fmt or "asc"
                out.append(fd)
                continue
        m = _CANDUMP_SCREEN.match(line)
        if m and m.group(1):                                  # without a time stamp there is no time axis
            fmt = fmt or "candump"
            ident = m.group(3)
            out.append((float(m.group(1)), int(ident, 16), len(ident) > 3,
                        bytes.fromhex(m.group(5).replace(" ", ""))[:int(m.group(4))], m.group(2)))
    return out, fmt


def _asc_fd(line: str) -> Optional[Tuple[float, int, bool, bytes, str]]:
    """A Vector ASC CAN FD line: time CANFD channel Rx|Tx id[x] [symbolic name] BRS ESI DLC length bytes... (then
    the message's duration, length, flags, CRC... - not read). None for anything else (an error frame, a remote)."""
    tok = line.split()
    try:
        if len(tok) < 9 or tok[1].upper() != "CANFD" or tok[3].lower() not in ("rx", "tx"):
            return None
        ident = tok[4]
        ext = ident.lower().endswith("x")
        can_id = int(ident[:-1] if ext else ident, 16)
        i = 5 if tok[5] in ("0", "1") else 6              # a symbolic name (from the logger's database) is optional
        n = int(tok[i + 3])
        data = bytes.fromhex("".join(tok[i + 4:i + 4 + n]))
        if len(data) != n:
            return None
        return float(tok[0]), can_id, ext, data, tok[2]
    except (ValueError, IndexError):
        return None


def _frames_binary(path: str) -> Tuple[List[Tuple[float, int, bool, bytes, str]], str, str]:
    """A Vector BLF or ASAM MF4 bus log's frames through python-can: (frames, format, problem). A file cut short or
    damaged keeps the frames read before the damage (problem says so); one with none raises."""
    ext = os.path.splitext(path)[1].lower()
    name = os.path.basename(path)
    fmt, what = ("blf", "a Vector BLF log") if ext == ".blf" else ("mf4", "an ASAM MF4 file")
    try:
        import can
        if ext == ".mf4":
            import asammdf  # noqa: F401 - python-can's MF4 reader needs it
            from can.io import MF4Reader
    except ImportError:
        from svcore.extras import missing
        raise CanExtraMissing(missing(f"{name} ({what})", "can")) from None
    out: List[Tuple[float, int, bool, bytes, str]] = []
    problem = ""
    reader = None
    try:
        reader = can.BLFReader(path) if ext == ".blf" else MF4Reader(path)
        for m in reader:
            if m.is_error_frame or m.is_remote_frame:
                continue
            out.append((float(m.timestamp), int(m.arbitration_id), bool(m.is_extended_id), bytes(m.data),
                        "" if m.channel is None else str(m.channel)))
        # a BLF cut short ends without an error: its header says how long it was written
        written = int(getattr(reader, "file_size", 0) or 0) if ext == ".blf" else 0
        if os.path.getsize(path) < written:
            problem = f"{name} is cut short ({os.path.getsize(path)} of {written} bytes): the {len(out)} frames before the cut are shown"
    except Exception as e:                                # the readers raise struct / zlib / their own errors
        why = str(e) or e.__class__.__name__
        if not out:
            raise CanError(f"{name} cannot be read as {what} ({why}): the file is damaged or not this format. "
                           "Export the log again from the logger's software.") from None
        problem = f"{name} is damaged or cut short after {len(out)} frames ({why}): the frames before it are shown"
    finally:
        try:
            if reader is not None:
                reader.stop()
        except Exception:
            pass
    return out, fmt, problem


def _mf4_channels(path: str, display_name: str) -> Tuple[Optional[Run], Dict[str, Any]]:
    """An MF4 measurement file (no CAN frames): every numeric channel a signal on its group's own time, its unit in
    its name; a channel with a value-to-text table a state. Names met in several groups get the group's number."""
    from asammdf import MDF
    name = os.path.basename(path)
    try:
        mdf = MDF(path)
        try:
            chans = list(mdf.iter_channels(skip_master=True, raw=True))
        finally:
            mdf.close()
    except Exception as e:
        raise CanError(f"{name} cannot be read as an ASAM MF4 file ({str(e) or e.__class__.__name__}): the file is "
                       "damaged or not this format.") from None
    sigs: Dict[str, Signal] = {}
    seen: Dict[str, int] = {}
    for c in chans:
        seen[c.name] = seen.get(c.name, 0) + 1
    for c in chans:
        y = np.asarray(c.samples)
        t = np.asarray(c.timestamps, dtype=np.float64)
        if y.ndim != 1 or y.dtype.kind not in "biuf" or len(y) != len(t) or not len(t):
            continue
        labels = None
        conv = getattr(c, "conversion", None)
        if conv is not None:
            vals = np.unique(y)
            try:
                txt = conv.convert(vals)
            except Exception:
                txt = None
            if txt is not None and len(vals) <= 256 and np.asarray(txt).dtype.kind in "SOU":
                labels = {int(v): (x.decode("utf-8", "replace") if isinstance(x, bytes) else str(x)) for v, x in zip(vals, txt)}
            elif txt is not None and np.asarray(txt).dtype.kind in "biuf":
                y = np.asarray(conv.convert(y), dtype=np.float64)
        nm = c.name + (f" ({getattr(c, 'group_index', 0)})" if seen[c.name] > 1 else "")
        if c.unit and not labels:
            nm += f" [{c.unit}]"
        sigs[nm] = Signal(name=nm, data=y.astype(np.float64), time=t, labels=labels)
    if not sigs:
        return None, {"format": "mf4"}
    longest = max((s.time for s in sigs.values() if s.time is not None), key=len)
    run = Run(file_path=path, csv_display_name=display_name, time=longest)
    run.signals = sigs
    run.compute_metadata()
    run.start_time = min(float(s.time[0]) for s in sigs.values() if s.time is not None)
    run.end_time = max(float(s.time[-1]) for s in sigs.values() if s.time is not None)
    run.import_settings = {"format": "mf4"}
    return run, {"format": "mf4", "channels": len(sigs)}


def _frames_csv(text: str) -> List[Tuple[float, int, bool, bytes, str]]:
    rows = list(csv.reader(io.StringIO(text)))
    head = [h.strip().lower() for h in rows[0]]
    def col(*names):
        return next((i for i, h in enumerate(head) for n in names if h == n or h.startswith(n)), None)
    it, ii, idd = col("time", "timestamp", "t"), col("id", "can_id", "arbitration"), col("data", "payload", "bytes")
    ich = col("channel", "bus")
    if it is None or ii is None or idd is None:
        raise CanError("A CAN .csv needs a time, an id and a data column (e.g. time,id,data).")
    out = []
    for r in rows[1:]:
        try:
            ident = r[ii].strip()
            can_id = int(ident, 0) if ident.lower().startswith("0x") else int(ident, 16)
            data = bytes.fromhex(r[idd].replace(" ", "").replace("0x", ""))
            out.append((float(r[it]), can_id, can_id > 0x7FF or len(ident.lower().replace("0x", "")) > 3, data,
                        r[ich].strip() if ich is not None else ""))
        except (ValueError, IndexError):
            continue
    return out




def find_dbcs(path: str, extra_folders: List[str]) -> List[str]:
    out = []
    for d in [os.path.dirname(os.path.abspath(path))] + extra_folders:
        try:
            out += [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.lower().endswith(".dbc")]
        except OSError:
            pass
    return out


def load_can(path: str, display_name: str, dbc_folders: Optional[List[str]] = None) -> Tuple[Optional[Run], Dict[str, Any]]:
    binary = os.path.splitext(path)[1].lower() in BINARY_CAN
    problem = ""
    if binary:
        frames, fmt, problem = _frames_binary(path)
        if not frames and fmt == "mf4":                       # a measurement MF4: its own channels, no .dbc
            run_, rep_ = _mf4_channels(path, display_name)
            if run_ is None:
                raise CanError(f"{os.path.basename(path)} has no CAN frames and no numeric channels to show.")
            return run_, rep_
    dbcs = find_dbcs(path, dbc_folders or [])
    if not dbcs:
        raise CanError(f"No CAN database (.dbc) for {os.path.basename(path)}: put the .dbc next to the log, "
                       "or in your readers folder (signalviewer-cli readers shows where).")
    db: Dict[int, Dict[str, Any]] = {}
    used = []
    for p in dbcs:
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                msgs = parse_dbc(f.read(), os.path.basename(p))
        except (OSError, DbcError) as e:
            raise CanError(str(e)) from None
        for k, m in msgs.items():
            if not m["skip"] and k not in db:
                db[k] = m
        used.append(os.path.basename(p))
    if not binary:
        with open(path, encoding="utf-8", errors="replace") as f:
            frames, fmt = _frames_text(f.read())
    if not frames:
        raise CanError(f"{os.path.basename(path)} has no CAN frames this reader knows (candump, Vector ASC, BLF, MF4, CSV).")
    t_all = np.array([x[0] for x in frames], dtype=np.float64)
    keys = np.array([frame_key(x[1], x[2]) for x in frames], dtype=np.int64)
    channels = sorted({x[4] for x in frames if x[4]})
    t0 = float(t_all.min())                                   # candump times are Unix seconds: start at 0
    sigs: Dict[str, Signal] = {}
    unknown: Dict[str, int] = {}
    counts: Dict[str, int] = {}
    for k in np.unique(keys):
        idx = np.flatnonzero(keys == k)
        msg = db.get(int(k))
        if msg is None:
            unknown[hex(int(k) & 0x1FFFFFFF)] = int(len(idx))
            continue
        width = max(max(len(frames[i][3]) for i in idx), 8)
        data = np.zeros((len(idx), width), dtype=np.uint8)
        lens = np.zeros(len(idx), dtype=np.int64)
        for r, i in enumerate(idx):
            d = frames[i][3]
            data[r, :len(d)] = np.frombuffer(d, dtype=np.uint8)
            lens[r] = len(d)
        t = t_all[idx] - t0
        order = np.argsort(t, kind="stable")
        t, data, lens = t[order], data[order], lens[order]
        counts[msg["name"]] = int(len(idx))
        switch = next((f"{msg['name']}.{x['name']}" for x in msg["signals"] if x["mux_switch"]), None)
        for name, tt, y, labels in decode_message(msg, t, data, lens):
            sigs[name] = Signal(name=name, data=y, time=tt, labels=dict(labels) if labels else None,
                                role="mux" if switch and name.split(" [")[0] == switch else None)
    report: Dict[str, Any] = {"format": fmt, "dbc": used, "frames": len(frames), "messages": counts}
    if problem:
        report.update(problem=problem, cutOff=True)
    if channels:
        report["channels"] = channels
    if unknown:
        report["unknownIds"] = dict(sorted(unknown.items(), key=lambda kv: -kv[1])[:20])
    if t0 > 1e8:
        report["startUnixTime"] = t0
    if not sigs:
        return None, report
    longest = max((s.time for s in sigs.values() if s.time is not None), key=len)
    run = Run(file_path=path, csv_display_name=display_name, time=longest)
    run.signals = sigs
    run.compute_metadata()
    run.start_time = min(float(s.time[0]) for s in sigs.values() if s.time is not None and len(s.time))
    run.end_time = max(float(s.time[-1]) for s in sigs.values() if s.time is not None and len(s.time))
    run.import_settings = {"format": "can"}
    return run, report
