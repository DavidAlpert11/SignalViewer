"""
MSG2 (owner, 2026-11-20): a message structure turns a byte stream into a recording - "define the structure of the
messages, the type of the variables and the messages there are, and the app turns it into a recording's signals;
or the app finds the repeating pattern and proposes a structure (header1, header2, length, checksum if any);
NMEA sentences with commas between the values, the number written as text; LSB / MSB".

A structure (a dict, saved as JSON - `.svmsg.json` - and in the session):

  binary   {"kind": "binary", "name": "...", "header": "AA55",
            "length": {"offset": 2, "add": 5} | null,        # frame length = that byte + add (null: by type / fixed)
            "type": {"offset": 3} | null,                    # the byte that tells the message (null: one message)
            "size": 13 | null,                               # every frame this long (no length byte, one length)
            "checksum": {"scheme": "sum8", "from": 2} | null,  # in the last 1 / 2 bytes (before the footer), over
                                                             # the bytes from `from` up to it
            "footer": "0D0A" | null,                         # fixed end bytes; without a length / size a message
                                                             # ends at its footer
            "messages": [{"id": 32, "name": "SETPOINT", "size": 13 | null, "fields": [
                {"name": "roll_cmd", "offset": 4, "type": "i16", "endian": "le", "scale": 0.01, "add": 0, "unit": "deg"},
                {"name": "armed", "offset": 11, "type": "u8", "bits": [0, 1]},       # bit 0, one bit long
                ...]}]}
  text     {"kind": "text", "name": "NMEA 0183", "start": "$", "sep": ",", "checksum": "nmea" | null,
            "end": "#" | null,                              # a sentence's end (default: the end of its line)
            "messages": [{"id": "GGA", "name": "GGA", "fields": [
                {"name": "time", "index": 1, "type": "hhmmss"},       # seconds of the day
                {"name": "lat", "index": 2, "type": "lat", "hemi": 3}, # ddmm.mmmm + N/S -> degrees
                {"name": "lon", "index": 4, "type": "lon", "hemi": 5},
                {"name": "sats", "index": 7, "type": "number"},
                {"name": "status", "index": 2, "type": "text"}, ...]}]}
           A sentence's id is its first field without the start ("GPGGA"); a message's id matches it whole or
           without the 2-letter talker ("GGA" matches GPGGA, GNGGA).

Field types (binary): u8 i8 u16 i16 u24 i24 u32 i32 u64 i64 f32 f64, ascii (text of "size" bytes - MSG8), endian "le" (LSB first) or "be" (MSB first);
value = raw * scale + add (after `bits`: [first bit, how many]). Text: number, int, text (text values), lat, lon
(ddmm.mmmm / dddmm.mmmm with the hemisphere field), hhmmss (s of the day), ddmmyy (days since 2000-01-01).

Every message counts (CLAUDE.md): a frame with a bad checksum is left out and counted; nothing is sampled.
"""
import math
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.offload import offloaded
from svcore import bytestream as bs

BIN_TYPES = {"u8": ("u", 1), "i8": ("i", 1), "u16": ("u", 2), "i16": ("i", 2), "u24": ("u", 3), "i24": ("i", 3),
             "u32": ("u", 4), "i32": ("i", 4), "u64": ("u", 8), "i64": ("i", 8), "f32": ("f", 4), "f64": ("f", 8)}
TEXT_TYPES = ("number", "int", "text", "lat", "lon", "hhmmss", "ddmmyy")


class ProtocolError(ValueError):
    """A structure that cannot be used - said so the engineer can fix it."""


# ------------------------------------------------------------------------------------------------ NMEA

def _f(name, index, type_="number", unit="", **kw):
    return {"name": name, "index": index, "type": type_, "unit": unit, **kw}


NMEA: Dict[str, Any] = {
    "kind": "text", "name": "NMEA 0183", "start": "$", "sep": ",", "checksum": "nmea",
    "messages": [
        {"id": "GGA", "name": "GGA", "fields": [
            _f("time", 1, "hhmmss", "s"), _f("lat", 2, "lat", "deg", hemi=3), _f("lon", 4, "lon", "deg", hemi=5),
            _f("fix", 6, "int"), _f("sats", 7, "int"), _f("hdop", 8), _f("alt", 9, "number", "m"), _f("geoid", 11, "number", "m")]},
        {"id": "RMC", "name": "RMC", "fields": [
            _f("time", 1, "hhmmss", "s"), _f("status", 2, "text"), _f("lat", 3, "lat", "deg", hemi=4),
            _f("lon", 5, "lon", "deg", hemi=6), _f("speed", 7, "number", "kn"), _f("course", 8, "number", "deg"),
            _f("date", 9, "ddmmyy", "d")]},
        {"id": "VTG", "name": "VTG", "fields": [
            _f("course", 1, "number", "deg"), _f("speed_kn", 5, "number", "kn"), _f("speed_kmh", 7, "number", "km/h")]},
        {"id": "GSA", "name": "GSA", "fields": [_f("mode", 2, "int"), _f("pdop", 15), _f("hdop", 16), _f("vdop", 17)]},
        {"id": "GSV", "name": "GSV", "fields": [_f("in_view", 3, "int")]},
        {"id": "GLL", "name": "GLL", "fields": [_f("lat", 1, "lat", "deg", hemi=2), _f("lon", 3, "lon", "deg", hemi=4),
                                                _f("time", 5, "hhmmss", "s"), _f("status", 6, "text")]},
        {"id": "ZDA", "name": "ZDA", "fields": [_f("time", 1, "hhmmss", "s"), _f("day", 2, "int"), _f("month", 3, "int"), _f("year", 4, "int")]},
    ]}


# ------------------------------------------------------------------------------------------------ checks

def _hex_only(v: Any, what: str, example: str) -> str:
    """The hex digits of a header / footer (spaces, commas, colons and dashes between bytes are fine); anything else
    is an error, not silently dropped (AAZZ was read as the header AA)."""
    s = re.sub(r"[\s,:\-]", "", str(v or ""))
    if re.search(r"[^0-9a-fA-F]", s):
        raise ProtocolError(f"The {what} \"{v}\" has characters that are not hex: use pairs of 0-9 and A-F, e.g. {example}.")
    return s


def check(proto: Dict) -> Dict:
    """The structure, tidied; anything wrong raises ProtocolError (what and where)."""
    if not isinstance(proto, dict) or proto.get("kind") not in ("binary", "text"):
        raise ProtocolError("A structure has \"kind\": \"binary\" or \"text\".")
    msgs = proto.get("messages")
    if not isinstance(msgs, list) or not msgs:
        raise ProtocolError("The structure has no messages: add at least one, with its fields.")
    names = set()
    for m in msgs:
        nm = str(m.get("name") or m.get("id") or "").strip()
        if not nm:
            raise ProtocolError("A message has no name.")
        if nm in names:
            raise ProtocolError(f"Two messages are named \"{nm}\".")
        names.add(nm)
        seen = set()
        for f in m.get("fields") or []:
            fn = str(f.get("name") or "").strip()
            if not fn:
                raise ProtocolError(f"{nm}: a field has no name.")
            if fn in seen:
                raise ProtocolError(f"{nm}: two fields are named \"{fn}\".")
            seen.add(fn)
            ty = f.get("type", "u8" if proto["kind"] == "binary" else "number")
            if str(f.get("formula") or "").strip():
                from svcore.formula import FormulaError, parse_rows
                try:
                    parse_rows(str(f["formula"]))
                except FormulaError as e:
                    raise ProtocolError(f"{nm}.{fn}: the formula: {e}.") from None
            if proto["kind"] == "binary":
                if ty == "ascii":
                    if not isinstance(f.get("size"), (int, float)) or not 1 <= int(f["size"]) <= 255:
                        raise ProtocolError(f"{nm}.{fn}: an ascii field says how many bytes it is (size 1-255).")
                elif ty not in BIN_TYPES:
                    raise ProtocolError(f"{nm}.{fn}: the type \"{ty}\" is not known (use {', '.join(BIN_TYPES)}, ascii).")
                if not isinstance(f.get("offset"), (int, float)) or f["offset"] < 0:
                    raise ProtocolError(f"{nm}.{fn}: give its offset - the byte it starts at, counted from 0 at the header.")
                if f.get("endian", "le") not in ("le", "be"):
                    raise ProtocolError(f"{nm}.{fn}: endian is \"le\" (LSB first) or \"be\" (MSB first).")
                if f.get("role") is not None:                # MS6: the sequence counter / the device's clock
                    if f["role"] not in ROLES:
                        raise ProtocolError(f"{nm}.{fn}: role is \"counter\" (a sequence number) or \"time\" (the device's clock).")
                    if ty not in BIN_TYPES or BIN_TYPES[ty][0] == "f":
                        raise ProtocolError(f"{nm}.{fn}: a {f['role']} is a whole number - give it an integer type (u8, u16, u32...).")
                    if f.get("tick") is not None and not (isinstance(f["tick"], (int, float)) and f["tick"] > 0):
                        raise ProtocolError(f"{nm}.{fn}: tick is the seconds one count of the clock is (0.001 for ms), above 0.")
            else:
                if ty not in TEXT_TYPES:
                    raise ProtocolError(f"{nm}.{fn}: the type \"{ty}\" is not known (use {', '.join(TEXT_TYPES)}).")
                if not isinstance(f.get("index"), (int, float)) or f["index"] < 0:
                    raise ProtocolError(f"{nm}.{fn}: give its index - its place after the sentence's name (the name is 0).")
    if proto["kind"] == "binary":
        from svcore.stuffing import KINDS
        stuffed = proto.get("stuffing") not in (None, "", "none")
        if stuffed and proto["stuffing"] not in KINDS:
            raise ProtocolError(f"Unknown stuffing \"{proto['stuffing']}\": use one of {', '.join(KINDS)} or none.")
        h = _hex_only(proto.get("header"), "header", "AA55")
        if (len(h) < 2 and not stuffed) or len(h) % 2:     # MS2: a stuffed link's delimiters frame it - a header is optional
            raise ProtocolError("The header is one or more bytes in hex, e.g. AA55.")
        if proto.get("footer") not in (None, ""):
            f_ = _hex_only(proto["footer"], "footer", "0D0A")
            if not f_ or len(f_) % 2:
                raise ProtocolError("The footer is one or more bytes in hex, e.g. 0D0A.")
        if not stuffed and not proto.get("length") and not proto.get("size") and not proto.get("footer") and not all(m.get("size") for m in msgs):
            raise ProtocolError("Say how long a message is: a length byte, one size for all, a size for each message, or a footer it ends with.")
        if len(msgs) > 1 and not proto.get("type"):
            raise ProtocolError("Several messages need the byte that tells them apart (\"type\").")
        for key, most in (("length", 4), ("type", 4)):              # MS3: a 2-4 byte length, an id of 1-4 (MAVLink 2: 3)
            spec = proto.get(key)
            if spec:
                if not isinstance(spec, dict) or not isinstance(spec.get("offset"), (int, float)) or spec["offset"] < 0:
                    raise ProtocolError(f"The {key} says the byte it is at: {{\"offset\": 2}}.")
                if not 1 <= int(spec.get("size") or 1) <= most:
                    raise ProtocolError(f"The {key} is 1 to {most} bytes long (size).")
                if spec.get("endian", "le") not in ("le", "be"):
                    raise ProtocolError(f"The {key}'s endian is \"le\" (LSB first) or \"be\" (MSB first).")
        ids: Dict[Any, int] = {}
        for m in msgs:
            nm = str(m.get("name") or m.get("id"))
            w = m.get("when")
            if w is not None:                                       # MS3: a layout chosen by a mode byte
                if not isinstance(w, dict) or not isinstance(w.get("offset"), (int, float)) or not isinstance(w.get("value"), (int, float)):
                    raise ProtocolError(f"{nm}: \"when\" names the mode byte and its value: {{\"offset\": 5, \"value\": 2}}.")
            else:
                ids[m.get("id")] = ids.get(m.get("id"), 0) + 1
            for f in m.get("fields") or []:
                c = f.get("count")
                if c is None:
                    continue
                names_ = {g.get("name") for g in m.get("fields") or []}
                if isinstance(c, str):
                    if c not in names_ or c == f.get("name"):
                        raise ProtocolError(f"{nm}.{f.get('name')}: count names the field that says how many (\"{c}\" is not one).")
                elif not isinstance(c, (int, float)) or not 1 <= int(c) <= 255:
                    raise ProtocolError(f"{nm}.{f.get('name')}: count is how many times it repeats (1-255), or the field that says it.")
        twice = [str(k) for k, v in ids.items() if v > 1]
        if twice:
            raise ProtocolError(f"Two messages have the id {twice[0]}: give one a \"when\" (the mode byte that tells them apart).")
        cs = proto.get("checksum")
        if cs:
            try:
                bs.Check(cs)                              # MS1: a name, or a CRC by its parameters
            except bs.StreamError as e:
                raise ProtocolError(str(e))
    return proto


# ------------------------------------------------------------------------------------------------ binary

def convert(f: Dict, v: np.ndarray) -> np.ndarray:
    """MSG8 (owner, 2026-11-22: "a variable of several bytes with a conversion formula, as on the other variables"):
    the field's formula on its raw value `x` (e.g. "x*0.01 - 40", "(x - 32) / 1.8", "where(x > 32767, x - 65536, x)")
    - the app's row formulas (svcore.formula's whitelist, no eval); no formula: scale and add."""
    expr = str(f.get("formula") or "").strip()
    if not expr:
        return v * float(f.get("scale", 1) or 1) + float(f.get("add", 0) or 0)
    import pandas as pd
    from svcore.sweep.derived import DerivedError, row_formula
    try:
        out = row_formula(pd.DataFrame({"x": np.asarray(v, dtype=np.float64)}), expr)
    except DerivedError as e:
        raise ProtocolError("%s: %s (x is the field's raw value)." % (f.get("name", "field"), str(e).replace("No column named", "unknown name"))) from None
    if out.dtype == object:
        raise ProtocolError("%s: the formula gives text - it must give a number." % f.get("name", "field"))
    return np.asarray(out, dtype=np.float64)


def field_size(f: Dict) -> int:
    """How many bytes a binary field takes."""
    if f.get("type") == "ascii":
        return int(f.get("size") or 1)
    return BIN_TYPES.get(f.get("type", "u8"), ("u", 1))[1]


def ascii_text(b: bytes) -> str:
    """MSG8: bytes as text - up to the first NUL, the trailing spaces off, a byte that is not a printable character as
    a dot (so the text stays one line and its length shows)."""
    b = b.split(b"\0", 1)[0]
    return "".join(chr(x) if 32 <= x < 127 or x >= 160 else "." for x in b).rstrip()


def ascii_values(raw: np.ndarray, at: np.ndarray, f: Dict) -> Tuple[np.ndarray, Dict[int, str], List[Optional[str]]]:
    """An ascii field of every frame: a code per text (a state, as a text column), the texts by code, and each frame's
    text (None past the stream's end)."""
    off, n = int(f["offset"]), int(f.get("size") or 1)
    data = np.asarray(raw, dtype=np.uint8).tobytes()
    texts: List[Optional[str]] = [ascii_text(data[a + off:a + off + n]) if a + off + n <= len(data) else None for a in at.tolist()]
    code: Dict[str, int] = {}
    for s_ in texts:
        if s_ is not None and s_ not in code:
            code[s_] = len(code)
    v = np.array([code[s_] if s_ is not None else np.nan for s_ in texts], dtype=np.float64)
    return v, {i: s_ for s_, i in code.items()}, texts


def _value(raw: np.ndarray, at: np.ndarray, f: Dict) -> np.ndarray:
    """One field of every frame: raw bytes at `at` (frame starts) + offset, as the field's type says."""
    kind, size = BIN_TYPES[f.get("type", "u8")]
    off = int(f["offset"])
    idx = at[:, None] + off + np.arange(size)[None, :]
    ok = idx[:, -1] < len(raw)
    by = np.zeros((len(at), size), dtype=np.uint8)
    by[ok] = raw[idx[ok]]
    if f.get("endian", "le") == "be":
        by = by[:, ::-1]
    if kind == "f":
        v = by.copy().view("<f4" if size == 4 else "<f8").reshape(-1).astype(np.float64)
    else:
        u = np.zeros(len(at), dtype=np.uint64)
        for k in range(size):
            u |= by[:, k].astype(np.uint64) << np.uint64(8 * k)
        if f.get("bits"):
            lo, n = int(f["bits"][0]), int(f["bits"][1])
            u = (u >> np.uint64(lo)) & np.uint64((1 << n) - 1)
            v = u.astype(np.float64)
        elif kind == "i":
            top = np.uint64(1) << np.uint64(8 * size - 1)
            v = np.where(u >= top, u.astype(np.float64) - float(1 << (8 * size)), u.astype(np.float64))
        else:
            v = u.astype(np.float64)
    v = convert(f, v)
    v[~ok] = np.nan
    return v


def unstuffed(t: np.ndarray, raw: np.ndarray, proto: Dict):
    """MS2: a stuffed link's bytes as sent and its packets (svcore/stuffing.py); else the stream as it is, no packets."""
    k = proto.get("stuffing")
    if k in (None, "", "none"):
        return t, raw, None
    from svcore.stuffing import unstuff
    t2, u, pk = unstuff(t, raw, str(k))
    return t2, u, pk


def head_value(data: bytes, p: int, spec: Optional[Dict]) -> Optional[int]:
    """MS3: a frame's length / type field - `offset` from the frame's start, `size` 1-4 bytes, `endian` le / be. None:
    past the data's end."""
    if not spec:
        return None
    o, size = p + int(spec["offset"]), int(spec.get("size") or 1)
    if o + size > len(data):
        return None
    return int.from_bytes(data[o:o + size], "big" if spec.get("endian") == "be" else "little")


def messages_by_id(proto: Dict) -> Dict[int, List[Dict]]:
    """Each message id's messages - more than one when a mode byte chooses the layout (MS3 `when`); those with a `when`
    are tried first, one without is the default."""
    toff = (proto.get("type") or {}).get("offset")
    out: Dict[int, List[Dict]] = {}
    for m in proto["messages"]:
        out.setdefault(int(m["id"]) if toff is not None else 0, []).append(m)
    for v in out.values():
        v.sort(key=lambda m: 0 if m.get("when") else 1)
    return out


def pick(cands: Optional[List[Dict]], data: bytes, p: int) -> Optional[Dict]:
    """MS3: the message a frame at p is - its id's message whose `when` (a mode byte's value: {offset, value, size?})
    matches, else the one without a `when`. None: no message fits."""
    for m in cands or ():
        w = m.get("when")
        if not w:
            return m
        if head_value(data, p, w) == int(w["value"]):
            return m
    return None


def msg_name(m: Dict) -> str:
    return str(m.get("name") or m.get("id"))


def array_columns(f: Dict, value, count_of=None) -> List[Tuple[str, np.ndarray]]:
    """MS3: a field repeated `count` times (a number, or the name of the field holding how many: a GSV's satellites),
    `stride` bytes apart (its size by default) - one signal per element, NaN where a message has fewer."""
    stride = int(f.get("stride") or field_size(f))
    c = f["count"]
    if isinstance(c, str):
        k = np.asarray(count_of(c), dtype=np.float64)
        n = int(min(255, np.nanmax(k))) if len(k) and np.isfinite(k).any() else 0
    else:
        k, n = None, int(c)
    out = []
    for j in range(n):
        g = {kk: vv for kk, vv in f.items() if kk not in ("count", "stride")}
        g["offset"] = int(f.get("offset", 0)) + j * stride
        v = np.asarray(value(g), dtype=np.float64)
        if k is not None:
            v = np.where(k > j, v, np.nan)
        out.append(("%s[%d]" % (f["name"], j), v))
    return out


def frames_binary(data: bytes, proto: Dict, limit: Optional[int] = None, packets=None) -> Tuple[List[Tuple[int, int, int, str]], Dict[str, Any]]:
    """The frames by a (checked) binary structure: [(start, length, message id, status)] - status "ok", "bad" (its
    checksum or footer does not match: left out of the recording and counted) or "unknown" (a type the structure has
    no message for) - and the counts. `limit`: stop after that many frames (the guided view's first frames)."""
    h = bytes.fromhex(re.sub(r"[^0-9a-fA-F]", "", str(proto["header"])))
    tspec = proto.get("type") or None
    toff = (tspec or {}).get("offset")
    by_id = messages_by_id(proto)
    starts = [m.start() for m in re.finditer(re.escape(h), data)] if len(h) else []
    cs = proto.get("checksum")
    ck = bs.Check(cs) if cs else None
    ft = bytes.fromhex(re.sub(r"[^0-9a-fA-F]", "", str(proto.get("footer") or "")))
    out: List[Tuple[int, int, int, str]] = []
    # MSG-1: `badChecksum` (a whole frame whose checksum fails) and `broken` (a frame cut short or with a wrong end) are
    # counted apart, so one stream has one count everywhere: found = frames + badChecksum + broken (`counts`).
    # `bad` and `outside` stay as they were (a broken frame with a bad checksum is in both).
    report: Dict[str, Any] = {"frames": 0, "bad": 0, "unknown": {}, "outside": 0, "badChecksum": 0, "broken": 0}
    if packets is not None:                               # MS2: the packets between a stuffed link's delimiters
        for p, L, broken in zip(*(x.tolist() for x in packets)):
            fr = data[p:p + L]
            mid = (head_value(fr, 0, tspec) or 0) if toff is not None else 0
            cut = broken or (h and not fr.startswith(h)) or (ft and not fr.endswith(ft))
            bad = cut or (ck is not None and not bs.checksum_ok(fr[:L - len(ft)], ck, int((cs or {}).get("from", 0)), (cs or {}).get("to")))
            if bad:
                report["bad"] += 1
                report["broken" if cut else "badChecksum"] += 1
                out.append((p, L, mid, "bad"))
            else:
                report["frames"] += 1
                m = pick(by_id.get(mid), fr, 0)
                if m is None:
                    report["unknown"][hex(mid)] = report["unknown"].get(hex(mid), 0) + 1
                out.append((p, L, mid, "ok" if m is not None else "unknown"))
            if limit is not None and len(out) >= limit:
                break
        return out, report
    i, j = 0, 0
    n = len(data)
    while j < len(starts):
        p = starts[j]
        if p < i:
            j += 1
            continue
        if toff is not None:
            v_ = head_value(data, p, tspec)
            if v_ is None:
                break
            mid = v_
        else:
            mid = 0
        m = pick(by_id.get(mid), data, p)
        if proto.get("length"):
            lv = head_value(data, p, proto["length"])
            L = lv + int(proto["length"].get("add", 0)) if lv is not None else -1
        elif (m or {}).get("size") or proto.get("size"):
            L = int((m or {}).get("size") or proto.get("size") or -1)
        else:                                             # no length: the message ends at its footer
            e_ = data.find(ft, p + len(h) + 1) if ft else -1
            L = e_ + len(ft) - p if e_ >= 0 else -1
        end = p + L
        good = L >= len(h) + 1 and end <= n
        if good and ft and data[end - len(ft):end] != ft:  # its end is not the footer: a broken frame
            report["bad"] += 1
            good = False
        if good and cs and not bs.checksum_ok(data[p:end - len(ft)], ck, int(cs.get("from", 0)), cs.get("to")):
            nxt_ok = end == n or data[end:end + len(h)] == h
            report["bad"] += 1
            if nxt_ok:                                    # a frame whose end is right: its bytes were hit - skip it
                report["badChecksum"] += 1
                out.append((p, L, mid, "bad"))
                i = end
                j += 1
                continue
            good = False
        if not good:
            report["outside"] += 1
            report["broken"] += 1
            j += 1
            continue
        report["frames"] += 1
        if m is None:
            report["unknown"][hex(mid)] = report["unknown"].get(hex(mid), 0) + 1
        out.append((p, L, mid, "ok" if m is not None else "unknown"))
        i = end
        j += 1
        if limit is not None and len(out) >= limit:
            break
    return out, report


def parse_binary(t: np.ndarray, raw: np.ndarray, proto: Dict) -> Dict:
    """The frames by the structure (its header, length / size, type, checksum) -> the fields as signals."""
    proto = check(proto)
    msgs = proto["messages"]
    by_id = messages_by_id(proto)
    t, raw, pk = unstuffed(t, raw, proto)
    data = raw.tobytes()
    found, report = frames_binary(data, proto, packets=pk)
    named: Dict[int, str] = {}                            # each ok frame's message (a mode byte may choose it)
    frames: Dict[str, List[int]] = {}
    flen: Dict[int, int] = {}
    for p, L_, mid, status in found:
        if status == "ok":
            nm_ = msg_name(pick(by_id.get(mid), data, p) or {"id": mid})
            named[p] = nm_
            flen[p] = L_
            frames.setdefault(nm_, []).append(p)
    tail = 0.0 if proto.get("zeroTail") else np.nan     # MS5: a field past a short frame's end (MAVLink 2 drops trailing zeros)

    def _in(f: Dict, at: np.ndarray, Ls: np.ndarray) -> np.ndarray:
        v = np.asarray(_value(raw, at, f), dtype=np.float64)
        past = int(f.get("offset", 0)) + field_size(f) > Ls
        if past.any():                                  # dropped zeros read as a raw 0 (converted); else nothing
            v = np.where(past, convert(f, np.zeros(len(v))) if tail == 0.0 else np.nan, v)
        return v
    by_name = {msg_name(m): m for m in msgs}
    signals: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
    labels: Dict[str, Dict[int, str]] = {}
    units_extra: Dict[str, str] = {}
    counts = {}
    for name, ps in frames.items():
        m = by_name[name]
        at = np.asarray(ps, dtype=np.int64)
        Ls = np.asarray([flen[x] for x in ps], dtype=np.int64)
        tm = t[at]
        counts[name] = len(at)
        for f in m.get("fields") or []:
            if f.get("count") is not None and f.get("type") != "ascii":      # MS3: an array - a signal per element
                by_f = {g["name"]: g for g in m.get("fields") or []}
                for nm2, v in array_columns(f, lambda g, at=at, Ls=Ls: _in(g, at, Ls), lambda c, at=at, Ls=Ls: _in(by_f[c], at, Ls)):
                    signals[f"{name}.{nm2}"] = (tm, v)
                    if f.get("unit"):
                        units_extra[f"{name}.{nm2}"] = str(f["unit"])
                continue
            if f.get("type") == "ascii":                 # MSG8: text in a binary message - a state of its texts
                v, lab, _texts = ascii_values(raw, at, f)
                signals[f"{name}.{f['name']}"] = (tm, v)
                labels[f"{name}.{f['name']}"] = lab
                continue
            signals[f"{name}.{f['name']}"] = (tm, _in(f, at, Ls))
            if f.get("labels"):
                labels[f"{name}.{f['name']}"] = {int(a): str(b) for a, b in f["labels"].items()}
    report["messages"] = counts
    seq = [(float(t[p]), named[p] if status == "ok" else "? 0x%02X" % mid)
           for p, _L, mid, status in found if status != "bad"]
    units = {**_units(msgs), **units_extra}
    # MT1: each message's timing - its first and last byte's times, the line's silence before it (any frame, bad too)
    rows: List[Tuple[str, float, float, int]] = []
    prev_end: Dict[int, float] = {}
    last_end: Optional[float] = None
    for p, L, mid, status in found:
        end_t = float(t[min(p + L - 1, len(t) - 1)])
        if status == "ok":
            if last_end is not None:
                prev_end[len(rows)] = last_end
            rows.append((named[p], float(t[p]), end_t, int(L)))
        last_end = end_t
    _timing(rows, prev_end, signals, units)
    for name, ps in frames.items():                     # MS6: the counter's missing messages, the device's clock
        at = np.asarray(ps, dtype=np.int64)
        field_roles(name, by_name[name], t[at], lambda f, at=at: _value(raw, at, f), signals, units, report)
    return {"signals": signals, "labels": labels, "report": report, "units": units,
            "sequence": _sequence(seq, [str(m.get("name") or m.get("id")) for m in msgs])}


TIMING = ("duration", "interval", "gap_before", "bytes")
TIMING_UNITS = {"duration": "s", "interval": "s", "gap_before": "s", "bytes": "B"}


def _timing(rows: List[Tuple[str, float, float, int]], prev_end: Dict[int, float], signals: Dict, units: Dict) -> None:
    """MT1 (owner, 2026-12-02: "once a message's structure is known - how long each whole message took, as a variable
    to show as a histogram and more"): per message type, every message (CLAUDE.md: none left out) -
      <msg>.timing.duration    its first byte to its last (header to footer) - the time it took on the line
      <msg>.timing.interval    since the previous message of the same type (its rate, its jitter)
      <msg>.timing.gap_before  the line's silence before it: since the previous frame's last byte (any type)
      <msg>.timing.bytes       its length
    `rows`: (message, start time, end time, bytes) in the stream's order; `prev_end`: row index -> the previous frame's
    end time. The times are the bytes' receive times: a capture that stamps a block of bytes at once gives 0 s."""
    by: Dict[str, List[int]] = {}
    for i, r in enumerate(rows):
        by.setdefault(r[0], []).append(i)
    for name, ix in by.items():
        st = np.array([rows[i][1] for i in ix], dtype=np.float64)
        en = np.array([rows[i][2] for i in ix], dtype=np.float64)
        cols = {"duration": en - st,
                "interval": np.concatenate([[np.nan], np.diff(st)]) if len(st) else st,
                "gap_before": np.array([st[k] - prev_end[i] if i in prev_end else np.nan for k, i in enumerate(ix)], dtype=np.float64),
                "bytes": np.array([rows[i][3] for i in ix], dtype=np.float64)}
        for k in TIMING:
            key = f"{name}.timing.{k}"
            # to the nanosecond: a difference of two float64 times carries ~1e-16 s of noise, not a real spread
            signals[key] = (st, cols[k] if k == "bytes" else np.round(cols[k], 9))
            units[key] = TIMING_UNITS[k]


ROLES = ("counter", "time")
TICKS = (1.0, 1e-1, 1e-2, 1e-3, 1e-4, 1e-5, 1e-6, 1e-7, 1e-8, 1e-9)


def unwrap(v: np.ndarray, bits: int) -> np.ndarray:
    """A counter / clock of `bits` bits that wraps (255 -> 0): the steps taken modulo 2^bits, summed from its first value."""
    v = np.asarray(v, dtype=np.float64)
    if len(v) < 2 or not 1 <= bits <= 52:
        return v
    d = np.mod(np.diff(v), float(2 ** bits))
    return np.concatenate([[v[0]], v[0] + np.cumsum(d)])


def clock_tick(v: np.ndarray, tm: np.ndarray, bits: int) -> Optional[float]:
    """MS6: a field that is the device's clock - it moves forward with every message (wraps allowed), by as many ticks
    as the receive times moved: the tick (s per count, a power of ten) whose reading follows the receive time within
    20 % (the median of their ratios). None when the field is not a clock."""
    v = np.asarray(v, dtype=np.float64)
    if len(v) < 10 or not np.isfinite(v).all():
        return None
    dv = np.diff(unwrap(v, bits))
    dt = np.diff(np.asarray(tm, dtype=np.float64))
    ok = dt > 0
    if ok.sum() < 9 or np.mean(dv[ok] > 0) < 0.95 or len(np.unique(v)) < 0.9 * len(v):
        return None
    k = float(np.median(dv[ok] / dt[ok]))                 # counts per second
    for tick in TICKS:
        if abs(k * tick - 1) <= 0.2:
            # a clock never runs far ahead of the receive time (an angle ramping at the same rate wraps at 360 deg:
            # a step of thousands of counts in 20 ms), and follows it within 20 % at 9 messages of 10
            ahead = dv * tick > 5 * np.maximum(dt, 0) + 10 * tick
            near = np.abs(dv[ok] * tick - dt[ok]) <= 0.2 * dt[ok] + 2 * tick
            return tick if not ahead.any() and float(np.mean(near)) >= 0.9 else None
    return None


def field_roles(name: str, m: Dict, tm: np.ndarray, value, signals: Dict, units: Dict, report: Dict) -> None:
    """MS6 (owner, 2026-12-09: "a field marked as the sequence counter (any width, wrap-aware) and as the device's
    time"): per message type, from every message of it -
      counter  <msg>.timing.lost   the messages missing before each one (its step - 1, modulo the field's width); the
               report's `counters`: lost, the jumps, the repeats (a step of 0)
      time     <msg>.timing.delay  receive time - the device's time (its tick; unwrapped), less the smallest: how much
               later than the quickest each message came; the report's `clocks`: the largest delay, its spread, and the
               device clock's drift against the capture's (ppm)
    `value(f)`: the field's values, one per message."""
    for f in m.get("fields") or []:
        role = f.get("role")
        if role not in ROLES or f.get("type") not in BIN_TYPES or BIN_TYPES[f["type"]][0] == "f" or len(tm) < 2:
            continue
        bits = BIN_TYPES[f["type"]][1] * 8
        raw_v = np.asarray(value({k: v for k, v in f.items() if k not in ("scale", "add", "formula")}), dtype=np.float64)
        if role == "counter":
            d = np.mod(np.diff(raw_v), float(2 ** bits))
            lost = np.concatenate([[np.nan], np.where(d == 0, 0, d - 1)])
            key = f"{name}.timing.lost"
            signals[key], units[key] = (tm, lost), ""
            report.setdefault("counters", {})[name] = {"field": f["name"], "lost": int(np.nansum(lost)),
                                                        "jumps": int(np.count_nonzero(d > 1)), "repeats": int(np.count_nonzero(d == 0))}
        else:
            tick = float(f.get("tick") or 0) or clock_tick(raw_v, tm, bits) or 1.0
            dev = unwrap(raw_v, bits) * tick
            lag = tm - dev
            delay = lag - np.min(lag)
            key = f"{name}.timing.delay"
            signals[key], units[key] = (tm, np.round(delay, 9)), "s"
            slope = float(np.polyfit(dev - dev[0], tm - tm[0], 1)[0]) if np.ptp(dev) > 0 else 1.0
            report.setdefault("clocks", {})[name] = {"field": f["name"], "tick": tick, "delayMax": float(np.max(delay)),
                                                      "delaySpread": float(np.std(delay)), "driftPpm": round((slope - 1) * 1e6, 1)}


def _sequence(seq: List[Tuple[float, str]], names: List[str]) -> Tuple[np.ndarray, np.ndarray, Dict[int, str]]:
    """MSG7 (owner, 2026-11-22: "plot which messages passed, in order"): each message's time and which message it was -
    a code per name (the structure's messages first, in its order; types it does not describe after, "? 0x20"), the
    recording's `message` signal. Bad frames (checksum / footer) are not in it."""
    code: Dict[str, int] = {n: i for i, n in enumerate(dict.fromkeys(names))}
    for _t, n in seq:
        code.setdefault(n, len(code))
    order = np.argsort(np.array([x[0] for x in seq], dtype=np.float64), kind="stable") if seq else np.zeros(0, dtype=np.int64)
    tm = np.array([seq[i][0] for i in order], dtype=np.float64)
    y = np.array([code[seq[i][1]] for i in order], dtype=np.float64)
    seen = set(int(v) for v in y)
    return tm, y, {i: n for n, i in code.items() if i in seen}


def _units(msgs) -> Dict[str, str]:
    return {f"{m.get('name') or m.get('id')}.{f['name']}": str(f.get("unit") or "") for m in msgs for f in m.get("fields") or [] if f.get("unit")}


# ------------------------------------------------------------------------------------------------ text

def nmea_ok(line: str) -> Optional[bool]:
    """The `*HH` checksum (XOR of the characters between $ and *): True / False, None when the line has none."""
    if "*" not in line:
        return None
    body, _, hh = line[1:].partition("*")
    x = 0
    for c in body:
        x ^= ord(c)
    try:
        return x == int(hh[:2], 16)
    except ValueError:
        return False


def _num(s: str, ty: str, hemi: str = "") -> float:
    s = s.strip()
    if not s:
        return math.nan
    try:
        if ty in ("lat", "lon"):
            d = 2 if ty == "lat" else 3
            v = float(s[:d]) + float(s[d:]) / 60.0
            return -v if hemi.strip().upper() in ("S", "W") else v
        if ty == "hhmmss":
            return int(s[0:2]) * 3600 + int(s[2:4]) * 60 + float(s[4:])
        if ty == "ddmmyy":
            import datetime as _dt
            return float((_dt.date(2000 + int(s[4:6]), int(s[2:4]), int(s[0:2])) - _dt.date(2000, 1, 1)).days)
        return float(s)
    except (ValueError, IndexError):
        return math.nan


def sentences(text: str, start: str = "$", end: Optional[str] = None) -> List[Tuple[int, str]]:
    """(position, sentence) of each sentence: from a start character to the end of its line (or the next start), or
    to `end` when the structure gives one (the end itself left out)."""
    out = []
    if end:
        for m in re.finditer(re.escape(start) + r"(.*?)" + re.escape(end), text, re.S):
            out.append((m.start(), (start + m.group(1)).strip()))
        return out
    for m in re.finditer(re.escape(start) + r"[^\r\n" + re.escape(start) + r"]*", text):
        out.append((m.start(), m.group(0).strip()))
    return out


def parse_text(text: str, proto: Dict, times: Optional[np.ndarray] = None) -> Dict:
    """Sentences by the structure -> the fields as signals. The time of a sentence: its first character's time in the
    byte stream when there is one (`times`), else its own time field (hhmmss, the last one seen for a sentence that
    has none), else its place in the file."""
    proto = check(proto)
    start, sep = str(proto.get("start") or "$"), str(proto.get("sep") or ",")
    msgs = proto["messages"]
    by_id = {str(m["id"]).upper(): m for m in msgs}
    report: Dict[str, Any] = {"sentences": 0, "bad": 0, "unknown": {}, "noTime": 0}
    rows: Dict[str, List[Tuple[float, List[str]]]] = {}
    seq: List[Tuple[float, str]] = []
    trows: List[Tuple[str, float, float, int]] = []      # MT1: (message, start, end, bytes) - with byte times only
    tprev: Dict[int, float] = {}
    tlast: Optional[float] = None
    tend = str(proto.get("end") or "")
    last_t: Optional[float] = None
    day0: Optional[float] = None
    day = 0.0
    for pos, line in sentences(text, start, proto.get("end") or None):
        report["sentences"] += 1
        if times is not None:
            n_b = len(line) + len(tend)
            end_t = float(times[min(pos + n_b - 1, len(times) - 1)])
        if proto.get("checksum") == "nmea" and nmea_ok(line) is False:
            report["bad"] += 1
            if times is not None:
                tlast = end_t
            continue
        body = line[len(start):].split("*")[0]
        parts = body.split(sep)
        sid = parts[0].strip().upper()
        m = by_id.get(sid) or by_id.get(sid[2:])
        if m is None:
            report["unknown"][sid] = report["unknown"].get(sid, 0) + 1
            if times is not None:
                seq.append((float(times[min(pos, len(times) - 1)]), "? " + sid))
                tlast = end_t
            elif last_t is not None:
                seq.append((last_t, "? " + sid))
            continue
        if times is not None:
            tt = float(times[min(pos, len(times) - 1)])
        else:
            own = next((f for f in m.get("fields") or [] if f.get("type") == "hhmmss"), None)
            tod = _num(parts[int(own["index"])], "hhmmss") if own and int(own["index"]) < len(parts) else math.nan
            if not math.isnan(tod):
                if day0 is None:
                    day0 = tod
                if last_t is not None and tod + day - day0 < last_t - 43200:     # past midnight
                    day += 86400.0
                tt = tod + day - day0
                last_t = tt
            elif last_t is not None:
                tt = last_t
            else:
                report["noTime"] += 1
                continue
        rows.setdefault(str(m.get("name") or m["id"]), []).append((tt, parts))
        seq.append((tt, str(m.get("name") or m["id"])))
        if times is not None:
            if tlast is not None:
                tprev[len(trows)] = tlast
            trows.append((str(m.get("name") or m["id"]), tt, end_t, n_b))
            tlast = end_t
    signals: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
    labels: Dict[str, Dict[int, str]] = {}
    counts = {}
    for m in msgs:
        name = str(m.get("name") or m["id"])
        rs = rows.get(name)
        if not rs:
            continue
        counts[name] = len(rs)
        tm = np.array([r[0] for r in rs], dtype=np.float64)
        for f in m.get("fields") or []:
            ix, ty = int(f["index"]), f.get("type", "number")
            col = [r[1][ix] if ix < len(r[1]) else "" for r in rs]
            key = f"{name}.{f['name']}"
            if ty == "text":
                vals = sorted({c.strip() for c in col if c.strip()})
                code = {v: i for i, v in enumerate(vals)}
                signals[key] = (tm, np.array([code.get(c.strip(), np.nan) for c in col], dtype=np.float64))
                labels[key] = {i: v for v, i in code.items()}
                continue
            hemi = f.get("hemi")
            y = np.array([_num(c, ty, r[1][int(hemi)] if hemi is not None and int(hemi) < len(r[1]) else "")
                          for c, r in zip(col, rs)], dtype=np.float64)
            signals[key] = (tm, convert(f, y))
    report["messages"] = counts
    units = _units(msgs)
    if times is not None:
        _timing(trows, tprev, signals, units)
    return {"signals": signals, "labels": labels, "report": report, "units": units,
            "sequence": _sequence(seq, [str(m.get("name") or m["id"]) for m in msgs])}


def looks_text(raw: np.ndarray) -> Optional[str]:
    """The start character when the bytes are sentences of printable text (NMEA-like), else None."""
    if not len(raw):
        return None
    s = raw[: 20000]
    printable = np.mean(((s >= 32) & (s < 127)) | (s == 10) | (s == 13))
    if printable < 0.97:
        return None
    text = s.tobytes().decode("ascii", "replace")
    for c in "$!#>":
        lines = [ln for ln in text.splitlines() if ln.strip()]
        if lines and sum(1 for ln in lines if ln.lstrip().startswith(c)) >= 0.8 * len(lines) and text.count(",") >= len(lines):
            return c
    return None


def text_stream(t: np.ndarray, raw: np.ndarray) -> Optional[Dict]:
    """FI 15: a byte stream of NMEA-like text described as the binary decode describes frames (`bytestream.decode`'s
    keys), each sentence id a type (`names`: its code -> the id): the counts, rates, periods, the order, the gaps, the
    NMEA checksum's errors. None when the bytes are not sentences of text."""
    start = looks_text(raw)
    if not start:
        return None
    rows = sentences(raw.tobytes().decode("latin-1"), start)
    if len(rows) < 3:
        return None
    last = len(t) - 1
    ids = [(ln[len(start):].split("*")[0].split(",")[0].strip().upper() or "?") for _p, ln in rows]
    oks = [nmea_ok(ln) for _p, ln in rows]
    names = sorted(set(ids))
    code = {n: i for i, n in enumerate(names)}
    tm = np.array([t[min(p_, last)] for p_, _l in rows], dtype=np.float64)
    te = np.array([t[min(p_ + len(ln) - 1, last)] for p_, ln in rows], dtype=np.float64)
    ty = np.array([code[i] for i in ids])
    ok = np.array([o is not False for o in oks])
    checked = any(o is not None for o in oks)
    ch = bs.characterise(tm, ty, np.array([len(ln) for _p, ln in rows]), ok, checked, te)
    return {"text": True, "names": dict(enumerate(names)), "bytes": int(len(raw)), "count": len(rows), "header": start,
            "framing": "text sentences from %s to the line's end" % start, "checksum": {"scheme": "NMEA"} if checked else None, "errors": int((~ok).sum()) if checked else 0,
            "resyncs": 0, "outside": 0, "typeOffset": 0, "messages": {"t": tm, "type": ty, "ok": ok}, **ch}


# ------------------------------------------------------------------------------------------------ from a stream

def stream_of(signals: Sequence[Tuple[np.ndarray, np.ndarray]], params: Optional[Dict] = None) -> Tuple[np.ndarray, np.ndarray]:
    params = params or {}
    if params.get("dir") not in (None, ""):
        signals = bs.one_direction(signals, params["dir"])
    return bs.join_stream(signals)


@offloaded
def parse(signals: Sequence[Tuple[np.ndarray, np.ndarray]], proto: Dict, params: Optional[Dict] = None) -> Dict:
    """A byte stream (one signal, columns, or one direction of a signal with a direction column) by a structure."""
    t, raw = stream_of(signals, params)
    out = parse_text(raw.tobytes().decode("latin-1"), proto, t) if proto.get("kind") == "text" else parse_binary(t, raw, proto)
    # MSG7: the messages the user left out of the recording - their values not made, counted (still in `message`)
    skip = {str(x) for x in (params or {}).get("skip") or []}
    if skip:
        out["signals"] = {k: v for k, v in out["signals"].items() if k.split(".", 1)[0] not in skip}
        out["report"]["skipped"] = {k: v for k, v in (out["report"].get("messages") or {}).items() if k in skip}
    cs = proto.get("checksum")
    out["framing"] = {"kind": proto.get("kind", "binary"), "header": proto.get("header"), "start": proto.get("start"),
                      "checksum": cs.get("scheme") if isinstance(cs, dict) else cs}        # for `why_none`
    return out


def why_none(out: Dict) -> str:
    """MSG-1: a structure that gives no recording - what happened and what to do next (it said "No message matched the
    structure ()." with empty brackets). The steps are the Messages panel's: 2 the frame, 3 the fields, 4 the list."""
    rep, fr = out.get("report") or {}, out.get("framing") or {}
    unknown = rep.get("unknown") or {}
    again = "or use Propose again (step 3)"
    if fr.get("kind") == "text":
        start = fr.get("start") or "$"
        if not rep.get("sentences"):
            return "No sentence starts with %s: set what a sentence starts with in step 2, %s." % (start, again)
        if rep.get("bad") == rep.get("sentences"):
            return "%d sentences start with %s but every one fails its checksum: set the checksum in step 2 to none, %s." % (rep["sentences"], start, again)
        if unknown:
            return ("%d sentences were found, none of a kind the structure describes (seen: %s): add a message with that id in step 3, %s."
                    % (rep["sentences"], ", ".join(list(unknown)[:6]), again))
        return "The sentences were found but none gives a value: add fields in step 3, or tick a message in step 4."
    h = re.sub(r"[^0-9a-fA-F]", "", str(fr.get("header") or "")).upper()
    hx = " ".join(h[i:i + 2] for i in range(0, len(h), 2)) or "the packet delimiter"
    if not rep.get("frames"):
        if rep.get("badChecksum"):
            return ("%d messages start with %s but every one has a bad checksum (%s): set the checksum in step 2 - its scheme and the "
                    "bytes it covers - %s." % (rep["badChecksum"], hx, fr.get("checksum") or "?", again))
        if rep.get("broken"):
            return ("%s is there %d times but no whole message follows it: check the length (or the size) and the footer in step 2, %s."
                    % (hx, rep["broken"], again))
        return "No message starts with %s: set the header in step 2 (click the byte where a message starts), %s." % (hx, again)
    if unknown and not rep.get("messages"):
        return ("%d messages were found, none of a type the structure describes (seen: %s): describe one in step 3, %s."
                % (rep["frames"], ", ".join(list(unknown)[:6]), again))
    return "%d messages were found but none gives a value: add fields in step 3, or tick a message in step 4." % rep["frames"]


# ------------------------------------------------------------------------------------------------ suggesting

def _rough(v: np.ndarray) -> float:
    """How much a value jumps from one message to the next, against its spread (0 = smooth, ~1 = noise)."""
    v = v[np.isfinite(v)]
    if len(v) < 8:
        return 1.0
    spread = float(np.percentile(v, 95) - np.percentile(v, 5))
    if spread <= 0:
        return 0.0 if np.all(v == v[0]) else 1.0
    return float(np.median(np.abs(np.diff(v)))) / spread


def _guess_fields(raw: np.ndarray, at: np.ndarray, first: int, last: int, tm: Optional[np.ndarray] = None) -> List[Dict]:
    """The payload bytes first..last (inclusive, from the frame's start) as fields, guessed from how they move
    from one message to the next: a 32-bit float, a 32-bit integer (its top bytes only a sign), a 16-bit value LSB or
    MSB first - whichever reads smooth - signed when it crosses zero, a counter, flags, else a byte."""
    out: List[Dict] = []

    def val(f):
        with np.errstate(invalid="ignore", over="ignore"):
            return _value(raw, at, f)

    def u8(j):
        return val({"type": "u8", "offset": j})

    def moves(j):                                       # a byte that takes many values
        return len(np.unique(u8(j))) > 8

    def counter(j):
        v = u8(j)
        return len(v) > 8 and float(np.mean(np.diff(v) % 256 == 1)) > 0.9

    def carries(lo_b: int, hi_b: int) -> bool:
        """MSG9: the byte hi_b goes up by one exactly when the counter byte lo_b wraps - one 16-bit counter."""
        lo, hi = u8(lo_b), u8(hi_b)
        dh = np.diff(hi) % 256
        wrap = lo[1:] == 0
        return bool(np.any(dh != 0) and np.all((dh == 0) | (wrap & (dh == 1))))

    j = first
    while j <= last:
        best: Optional[Dict] = None
        if j + 1 <= last and (counter(j) and carries(j, j + 1) or counter(j + 1) and carries(j + 1, j)):
            out.append({"name": "counter", "type": "u16", "offset": j, "endian": "le" if counter(j) and carries(j, j + 1) else "be", "role": "counter"})
            j += 2
            continue
        # MSG9: text - 3 or more printable characters in every message (a NUL or the payload's end closes it)
        k = j
        while k <= last and bool(np.all(((u8(k) >= 32) & (u8(k) < 127)) | ((k > j) & (u8(k) == 0)))):
            k += 1
        if k - j >= 3 and bool(np.all((u8(j) >= 32) & (u8(j) < 127))):
            out.append({"name": "text_%d" % j, "type": "ascii", "offset": j, "size": k - j})
            j = k
            continue
        # MSG9: a double - 8 bytes that read as a smooth, plausible value (before a float tries their first 4)
        if j + 7 <= last:
            for en in ("le", "be"):
                v = val({"type": "f64", "offset": j, "endian": en})
                if np.isfinite(v).all() and len(np.unique(v)) > 3 and np.nanmax(np.abs(v)) < 1e12 \
                        and np.all((v == 0) | (np.abs(v) > 1e-9)) and _rough(v) < 0.2:
                    best = {"type": "f64", "offset": j, "endian": en}
                    break
            if best is not None:
                out.append({**best, "name": "value_%d" % j})
                j += 8
                continue
        if counter(j):                                  # a sequence number: one byte, +1 each message
            out.append({"name": "counter", "type": "u8", "offset": j, "role": "counter"})
            j += 1
            continue
        if j + 3 <= last:
            for en in ("le", "be"):
                v = val({"type": "f32", "offset": j, "endian": en})
                big = np.nanmax(np.abs(v)) if np.isfinite(v).all() else np.inf
                if np.isfinite(v).all() and big < 1e7 and len(np.unique(v)) > 3 and _rough(v) < 0.2 \
                        and np.all((v == 0) | (np.abs(v) > 1e-6)):
                    best = {"type": "f32", "offset": j, "endian": en}
                    break
            if best is None:
                for en, lo, hi in (("le", j, j + 3), ("be", j + 3, j)):
                    tops = [u8(j + 2), u8(j + 3)] if en == "le" else [u8(j), u8(j + 1)]
                    # the top two bytes hardly move (a sign, or a large value that changes slowly)
                    still = all(len(np.unique(x)) <= 2 for x in tops) and not all(len(np.unique(x)) == 1 and int(x[0]) not in (0, 255) for x in tops)
                    v = val({"type": "i32", "offset": j, "endian": en})
                    if still and moves(lo) and _rough(v) < 0.05:
                        neg = bool((tops[0 if en == "be" else 1] >= 0x80).any())
                        best = {"type": "i32" if neg or bool((tops[1 if en == "le" else 0] == 255).any()) else "u32", "offset": j, "endian": en}
                        break
        if best is None and j + 1 <= last:
            cands = []
            for en in ("le", "be"):
                lo, hi = (j, j + 1) if en == "le" else (j + 1, j)
                f = {"type": "u16", "offset": j, "endian": en}
                u = val(f)
                # crosses zero (both ends), or sits just below it
                signed = bool(((u >= 0xC000).any() and (u < 0x4000).any()) or (u >= 0xC000).all())
                if signed:
                    f["type"] = "i16"
                cands.append((_rough(val(f)), f, lo, hi))
            # the byte order: the high byte changes less often than the low one (then the smoother reading)
            changes = lambda b: int(np.count_nonzero(np.diff(u8(b))))
            right = [c for c in cands if changes(c[3]) < changes(c[2])] or cands
            r, f, lo, hi = min(right, key=lambda x: x[0])
            # a real 16-bit value: its low byte moves a lot and alone it is not smooth (it wraps); a byte next to a
            # nearly constant one (flags, a status) is two bytes
            wraps = bool(np.any(np.abs(np.diff(u8(lo))) > 128))
            two_bytes = len(np.unique(u8(hi))) <= 3 and _rough(u8(lo)) < 0.05 and not wraps
            if r < 0.05 and moves(lo) and not two_bytes:
                best = f
        if best is None:
            v = u8(j)
            d = np.diff(v) % 256
            uniq = len(np.unique(v))
            name = "b%d" % j
            if len(v) > 8 and np.mean(d == 1) > 0.9:
                name = "counter"
            elif 2 <= uniq <= 4 and np.all(v <= 15):
                name = "flags"
            out.append({"name": name, "type": "u8", "offset": j})
            j += 1
            continue
        best["name"] = "value_%d" % j
        out.append(best)
        j += BIN_TYPES[best["type"]][1]
    if tm is not None and len(tm) == len(at):             # MS6: the device's own clock - the first that fits
        for f in out:
            if f.get("role") is None and f["type"] in ("u16", "u32", "i32", "u24"):
                tick = clock_tick(val(f), tm, BIN_TYPES[f["type"]][1] * 8)
                if tick:
                    f.update(name="time", role="time", tick=tick)
                    break
    names: Dict[str, int] = {}
    for f in out:                                         # unique names (two counters...)
        n = str(f["name"])
        names[n] = names.get(n, 0) + 1
        if names[n] > 1:
            f["name"] = "%s_%d" % (n, names[n])
    return out


def suggest(signals: Sequence[Tuple[np.ndarray, np.ndarray]], params: Optional[Dict] = None) -> Dict:
    """A structure proposed from the stream: NMEA (or any `$…,…*HH` text) when the bytes are sentences, else the
    framing found (header, length, type, checksum) with each message's payload as guessed fields."""
    params = params or {}
    t, raw = stream_of(signals, params)
    start = looks_text(raw)
    if start:
        text = raw.tobytes().decode("latin-1")
        ids: Dict[str, int] = {}
        for _p, line in sentences(text, start):
            sid = line[len(start):].split("*")[0].split(",")[0].strip().upper()
            ids[sid] = ids.get(sid, 0) + 1
        known = {str(m["id"]): m for m in NMEA["messages"]}
        msgs: List[Dict] = []
        for sid, _n in sorted(ids.items(), key=lambda x: -x[1]):
            m = known.get(sid) or known.get(sid[2:])
            if m is not None and all(x["id"] != m["id"] for x in msgs):
                msgs.append(m)
            elif m is None:
                # an unknown sentence: its fields by place, numbers where they read as numbers
                sample = [line for _p, line in sentences(text, start)
                          if line[len(start):].split(",")[0].strip().upper() == sid][:20]
                parts = [s_[len(start):].split("*")[0].split(",") for s_ in sample]
                width = max(len(p) for p in parts)
                fields = []
                for i in range(1, width):
                    col = [p[i] for p in parts if i < len(p) and p[i].strip()]
                    is_num = col and all(re.fullmatch(r"[-+]?\d+(\.\d*)?", c.strip()) for c in col)
                    fields.append(_f("f%d" % i, i, "number" if is_num else "text"))
                msgs.append({"id": sid, "name": sid, "fields": fields})
        has_cs = any(nmea_ok(line) is not None for _p, line in sentences(text[:5000], start))
        return {"kind": "text", "name": "NMEA 0183" if start == "$" else "Text sentences", "start": start, "sep": ",",
                "checksum": "nmea" if has_cs else None, "messages": msgs}
    r = bs.decode(signals, params)
    rule, toff = r["rule"], r["typeOffset"]
    proto: Dict = {"kind": "binary", "name": "Found in the stream", "header": r["header"].replace(" ", ""),
                   "length": {"offset": rule["off"], "add": rule["add"], **({"size": rule["size"], "endian": rule.get("endian", "le")} if int(rule.get("size", 1)) > 1 else {})}
                   if rule["how"] == "length" else None,
                   "type": {"offset": toff} if toff is not None else None,
                   "size": rule["len"] if rule["how"] == "fixed" else None,
                   "checksum": None if not r["checksum"] else {"scheme": r["checksum"]["scheme"],
                                                                "from": 2 if r["checksum"]["over"].startswith("without") else 0},
                   "messages": []}
    if r.get("stuffing"):                                 # MS2: the delimiters frame it; the header only if all share one
        proto["stuffing"] = r["stuffing"]
    k = r["ckLen"]
    m = r["messages"]
    ok = m["ok"]
    # a footer: the same last 1 or 2 bytes in (nearly) every message - then a checksum may sit just before it
    data = r["raw"].tobytes()
    ends = [data[int(p_) + int(L_) - 2: int(p_) + int(L_)] for p_, L_ in zip(m["start"], m["len"])]
    foot = b""
    if not r["checksum"] and len(ends) >= 4:
        for size in (2, 1):
            tails = [e[-size:] for e in ends]
            v, c = max(((x, tails.count(x)) for x in set(tails)), key=lambda z: z[1])
            # MSG9: 00 / FF at the end is padding or a text's NUL, not a footer
            if c >= 0.95 * len(tails) and not all(x in (0x00, 0xFF) for x in v):
                foot = v
                break
    if foot:
        proto["footer"] = foot.hex().upper()
        frames_ = [data[int(p_): int(p_) + int(L_) - len(foot)] for p_, L_ in zip(m["start"], m["len"])][:400]
        best = None
        for scheme in bs.SCHEMES:
            for skip in (2, 0):
                f = float(np.mean([bs.checksum_ok(fr, scheme, skip) for fr in frames_]))
                if f >= 0.8 and (best is None or f > best[2]):
                    best = (scheme, skip, f)
        if best:
            proto["checksum"] = {"scheme": best[0], "from": best[1]}
            k = bs.ck_len(best[0])
        k += len(foot)
    used = [o for o in ((rule["off"] + int(rule.get("size", 1)) - 1) if rule["how"] == "length" else None, toff) if o is not None]
    first = max([len(proto["header"]) // 2 - 1] + used) + 1     # after the header (2 bytes, or none when stuffed)
    for x in sorted(r["types"], key=lambda x: x["type"]):
        sel = ((m["type"] == x["type"]) if toff is not None else np.ones(len(m["t"]), dtype=bool)) & ok
        L = x["lengths"][0]
        at = m["start"][sel & (m["len"] == L)]
        tm_ = m["t"][sel & (m["len"] == L)]
        fields = _guess_fields(r["raw"], at, first, L - k - 1, tm_) if len(at) else []
        msg = {"id": x["type"] if toff is not None else 0, "name": "MSG_%02X" % x["type"] if toff is not None else "MSG",
               "fields": fields}
        if rule["how"] == "type":
            msg["size"] = L
        proto["messages"].append(msg)
    return proto


def counts(report: Dict) -> Dict[str, int]:
    """MSG-1: one count for one stream, wherever it is shown (the Messages list, step 2, the report): the messages
    found = good + bad checksum + broken. From a structure's report (`frames_binary`, `parse_text`) or from the
    framing found by itself (`bytestream.decode`: count holds the bad-checksum ones, resyncs the broken)."""
    if "frames" in report:
        good, bad, broken = int(report["frames"]), int(report.get("badChecksum", report.get("bad", 0))), int(report.get("broken", 0))
    elif "sentences" in report:
        bad, broken = int(report.get("bad", 0)), 0
        good = int(report["sentences"]) - bad
    else:
        bad, broken = int(report.get("errors", 0)), int(report.get("resyncs", 0))
        good = int(report.get("count", 0)) - bad
    return {"found": good + bad + broken, "good": good, "bad": bad, "broken": broken}


# ------------------------------------------------------------------------------------------------ a recording

def to_run(name: str, file_path: str, out: Dict):
    """The parsed fields as a recording (each field with its message's own times)."""
    from svcore.models import Run, Signal
    sig = out["signals"]
    if not sig:
        raise ProtocolError(why_none(out))
    seq = out.get("sequence")
    alls = np.unique(np.concatenate([t for t, _y in sig.values()] + ([seq[0]] if seq is not None and len(seq[0]) else [])))
    run = Run(file_path=file_path, csv_display_name=name, time=alls)
    if seq is not None and len(seq[0]):                 # MSG7: which message passed when (its name: a state)
        run.signals["message"] = Signal(name="message", data=seq[1], time=seq[0], labels=seq[2])
    for k_, (t, y) in sig.items():
        unit = out.get("units", {}).get(k_)
        nm = f"{k_} [{unit}]" if unit else k_
        run.signals[nm] = Signal(name=nm, data=np.asarray(y, dtype=np.float64), time=np.asarray(t, dtype=np.float64),
                                 labels=out.get("labels", {}).get(k_))
    run.compute_metadata()
    run.load_report = {"messages": out.get("report")}
    return run


def load_nmea(path: str, name: str):
    """A raw NMEA file (.nmea): its sentences by the NMEA structure, the time from their own time fields."""
    with open(path, "rb") as fh:
        text = fh.read().decode("latin-1")
    out = parse_text(text, NMEA)
    return to_run(name, path, out), out["report"]


def from_icd(layout: Dict) -> Dict:
    """An ICD layout (T61, svcore/icd.py - binary files with a time field of their own) as a structure, so the one
    description serves a recorded stream too: the sync -> the header, the id -> the type byte, the payload length ->
    the length byte (frame = header + payload), the packets' fields at their offset after the header; `enum` ->
    labels, `offset_value` -> add. The ICD's own time fields are kept as ordinary fields (a stream has receive times)."""
    h = layout.get("header") or {}
    size = int(h.get("size", 0) or 0)
    sync = str(h.get("sync") or "").replace("0x", "").replace("0X", "")
    big = str(layout.get("byte_order", "little")).lower().startswith("b")
    out: Dict[str, Any] = {"kind": "binary", "name": str(layout.get("name") or "ICD"), "header": sync,
                           "type": {"offset": int(h["id"]["offset"])} if h.get("id") else None,
                           "length": {"offset": int(h["length"]["offset"]), "add": size} if h.get("length") else None,
                           "checksum": None, "messages": []}
    for p in layout.get("packets") or []:
        fields = []
        for f in p.get("fields") or []:
            g: Dict[str, Any] = {"name": f["name"], "offset": int(f.get("offset", 0)) + size, "type": f.get("type", "u8"),
                                 "endian": ("be" if (f.get("byte_order") or ("big" if big else "little")).startswith("b") else "le")}
            for a, b in (("scale", "scale"), ("offset_value", "add"), ("unit", "unit"), ("bits", "bits"), ("enum", "labels")):
                if f.get(a) is not None:
                    g[b] = f[a]
            fields.append(g)
        m: Dict[str, Any] = {"id": int(p.get("id", 0)), "name": str(p.get("name") or p.get("id")), "fields": fields}
        if not h.get("length") and p.get("size"):
            m["size"] = size + int(p["size"])
        out["messages"].append(m)
    return out
