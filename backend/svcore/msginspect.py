"""MSG4 (owner, 2026-11-21): the guided way from a raw byte signal to the variables in its messages - "the app should
recognise identical patterns that can be the header or the footer and propose the message's template; the user must be
able to define the template, and it must be clear how" (the demo film showed it, but alone it was not clear how).

`inspect` is what the Messages panel's steps 2 and 3 show (backend/app/routes/messages.py /api/messages/inspect):

  patterns   the byte sequences (2-4 bytes) that recur through the stream - each with how often, how regularly (the
             share of gaps that are the usual one) and the role it plays in the structure (header / footer) - the
             candidates the user picks from
  structure  the user's, else the one proposed (protocol.suggest) - and `suggested`
  frames     the first messages by that structure: their bytes in hex, each byte's role (header, length, type,
             field, checksum, footer, payload = not yet a field), the fields' spans, and each field's decoded value -
             so a wrong offset, byte order or scale shows at once, before the recording is made
  summary    the whole stream by the structure: messages, bad (checksum / footer), unknown types, bytes outside
             (every message counts - CLAUDE.md; nothing sampled); and the one count shown everywhere (MSG-1):
             found = good + bad (checksum) + broken
  head       the stream's first bytes, for a stream no structure frames yet (a click there sets the header)
"""
import hashlib
import json
import math
import re
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.offload import offloaded
from svcore import bytestream as bs
from svcore import protocol as P

ROLE_ORDER = ("header", "length", "type", "field", "checksum", "footer", "payload")


def patterns(raw: np.ndarray, top: int = 6, gaps: Optional[np.ndarray] = None) -> List[Dict[str, Any]]:
    """Byte sequences of 2..4 bytes that recur, best first: score = count x regularity (a header comes every message,
    at the same distance when the messages are one length). A longer sequence that is (nearly) always there with a
    shorter one at its start replaces it - "AA 55 10" rather than "AA 55" when the 10 always follows (a footer is
    then often shown with the next header after it: "0D 0A A5 5A")."""
    b = np.asarray(raw, dtype=np.uint8)
    n = len(b)
    if n < 16:
        return []
    pause = gaps if gaps is not None and len(gaps) == n else None
    found: Dict[bytes, Dict[str, Any]] = {}
    for k in (2, 3, 4):
        if n < k + 4:
            continue
        code = np.zeros(n - k + 1, dtype=np.uint64)
        for j in range(k):
            code = code * np.uint64(256) + b[j:n - k + 1 + j].astype(np.uint64)
        vals, counts = np.unique(code, return_counts=True)
        order = np.argsort(counts)[::-1][:12]
        for i in order:
            c = int(counts[i])
            if c < 4:
                break
            seq = int(vals[i]).to_bytes(k, "big")
            if len(set(seq)) == 1 and k > 2:
                continue                                     # 00 00 00: padding, not a pattern
            at = np.flatnonzero(code == vals[i])
            gaps = np.diff(at)
            gaps = gaps[gaps >= k]                            # overlaps of a repeated byte are one place
            if len(gaps) < 3:
                continue
            g, share = bs._mode(gaps)
            found[seq] = {"hex": seq.hex(" ").upper(), "bytes": k, "count": int(len(gaps) + 1), "every": int(g),
                          "regular": round(float(share), 3), "first": int(at[0])}
            # MSG6: right after a pause (a message's start) or right before one (its end) - when the stream has pauses
            bt = bs.by_time(pause, at, k)
            if pause is not None:                    # a pause inside it: the end of one message and the start of the next
                inside = np.zeros(len(at), dtype=bool)
                for j in range(1, k):
                    inside |= pause[np.minimum(at + j, n - 1)]
                found[seq]["across"] = float(np.mean(inside))
            if bt:
                found[seq].update(afterPause=round(bt[0], 3), beforePause=round(bt[1], 3),
                                  time="start" if bt[0] >= 0.6 and bt[0] > bt[1] + 0.3 else "end" if bt[1] >= 0.6 and bt[1] > bt[0] + 0.3 else None)
    # MSG6: a sequence across a pause is two messages' bytes, not a pattern of one
    found = {s: v for s, v in found.items() if v.pop("across", 0.0) < 0.5}
    # a sequence that its longer extension (almost) always continues: keep the longer one
    for seq in sorted(found, key=len):
        for longer in [s for s in found if len(s) > len(seq) and s.startswith(seq)]:
            if found[longer]["count"] >= 0.9 * found[seq]["count"]:
                found[seq]["drop"] = True
                break
    out = [v for v in found.values() if not v.get("drop")]
    for v in out:
        v["score"] = round(v["count"] * (0.25 + v["regular"]) * math.sqrt(v["bytes"]), 2)
    out.sort(key=lambda v: -v["score"])
    return out[:top]


def _roles(L: int, proto: Dict, m: Optional[Dict]) -> Tuple[List[str], List[Optional[int]]]:
    """Each byte's role in a frame of length L, and the field index it belongs to (None when not a field)."""
    hl = len(bytes.fromhex(re.sub(r"[^0-9a-fA-F]", "", str(proto.get("header") or ""))))
    ft = len(bytes.fromhex(re.sub(r"[^0-9a-fA-F]", "", str(proto.get("footer") or ""))))
    cs = proto.get("checksum")
    ck = bs.ck_len(cs) if cs else 0
    role = ["payload"] * L
    fld: List[Optional[int]] = [None] * L
    for j, f in enumerate((m or {}).get("fields") or []):
        size = P.field_size(f)
        reps = int(f["count"]) if isinstance(f.get("count"), (int, float)) else 1      # MS3: a fixed array's every element
        stride = int(f.get("stride") or size)
        for r_ in range(reps):
            o_ = int(f.get("offset", 0)) + r_ * stride
            for x in range(o_, min(L, o_ + size)):
                role[x], fld[x] = "field", j
    for x in range(min(hl, L)):
        role[x] = "header"
    for key in ("length", "type"):                                  # MS3: 1-4 bytes each
        spec = proto.get(key) or {}
        if spec.get("offset") is not None:
            for x in range(int(spec["offset"]), min(L, int(spec["offset"]) + int(spec.get("size") or 1))):
                role[x] = key
    for x in range(max(0, L - ft - ck), max(0, L - ft)):
        role[x] = "checksum"
    for x in range(max(0, L - ft), L):
        role[x] = "footer"
    for x in range(L):
        if role[x] != "field":
            fld[x] = None
    return role, fld


def _binary(t: np.ndarray, raw: np.ndarray, proto: Dict, n: int) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    t, raw, pk = P.unstuffed(t, raw, proto)                       # MS2: a stuffed link's bytes as sent
    data = raw.tobytes()
    cands = P.messages_by_id(proto)
    every, report = P.frames_binary(data, proto, packets=pk)      # the whole stream: every message counted
    counts: Dict[str, int] = {}
    when: Dict[str, List[Tuple[int, int]]] = {}
    for _p, _L, mid, status in every:
        if status == "ok":
            nm = P.msg_name(P.pick(cands.get(mid), data, _p) or {"id": mid})
            counts[nm] = counts.get(nm, 0) + 1
            when.setdefault(nm, []).append((_p, _p + _L - 1))
    frames = []
    for p, L, mid, status in every[:n]:
        m = P.pick(cands.get(mid), data, p)
        role, fld = _roles(L, proto, m)
        values: List[Any] = []
        for f in (m or {}).get("fields") or []:
            if f.get("type") == "ascii":                 # MSG8: its text
                values.append(P.ascii_values(raw, np.asarray([p], dtype=np.int64), f)[2][0])
                continue
            try:
                v = float(P._value(raw, np.asarray([p], dtype=np.int64), f)[0]) if p + int(f.get("offset", 0)) < len(raw) else math.nan
            except Exception:                                   # a field past the frame's end: said, not raised
                v = math.nan
            values.append(None if not math.isfinite(v) else v)
        frames.append({"t": float(t[p]), "at": int(p), "len": int(L), "id": int(mid), "message": str((m or {}).get("name") or ""),
                       "status": status, "bytes": [int(x) for x in data[p:p + L]], "roles": role, "fields": fld, "values": values})
    summary = {"messages": int(report["frames"]), "bad": int(report["bad"]), "outside": int(report["outside"]),
               "unknown": {str(k): int(v) for k, v in report["unknown"].items()}, "byMessage": counts, "bytes": int(len(raw)),
               "timing": _timing(t, when), **P.counts(report)}      # MSG-1: `bad` is now the bad checksums alone
    rep: Dict[str, Any] = {}                                    # MS6: the marked counter's and clock's numbers
    for m in proto["messages"]:
        nm = str(m.get("name") or m.get("id"))
        if nm in when and any(f.get("role") for f in m.get("fields") or []):
            at = np.asarray([p for p, _e in when[nm]], dtype=np.int64)
            P.field_roles(nm, m, t[at], lambda f, at=at: P._value(raw, at, f), {}, {}, rep)
    summary.update(counters=rep.get("counters", {}), clocks=rep.get("clocks", {}))
    return frames, summary


def _timing(t: np.ndarray, when: Dict[str, List[Tuple[int, int]]]) -> Dict[str, Dict]:
    """MS-T: per message, what its intervals show (bytestream.timing_shape) - from every message of the stream."""
    out: Dict[str, Dict] = {}
    for nm, pe in when.items():
        a = np.asarray(pe, dtype=np.int64).reshape(-1, 2)
        a = np.clip(a, 0, len(t) - 1)
        ts, te = t[a[:, 0]], t[a[:, 1]]
        out[nm] = bs.timing_shape(np.diff(ts), te - ts)
    return out


def _text(t: np.ndarray, raw: np.ndarray, proto: Dict, n: int) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    text = raw.tobytes().decode("latin-1")
    start, sep = str(proto.get("start") or "$"), str(proto.get("sep") or ",")
    by_id = {str(m["id"]).upper(): m for m in proto["messages"]}
    all_ = P.sentences(text, start, proto.get("end") or None)
    counts: Dict[str, int] = {}
    bad = 0
    unknown: Dict[str, int] = {}
    when: Dict[str, List[Tuple[int, int]]] = {}
    shown: List[Dict[str, Any]] = []
    for pos, line in all_:
        ok = not (proto.get("checksum") == "nmea" and P.nmea_ok(line) is False)
        parts = line[len(start):].split("*")[0].split(sep)
        sid = parts[0].strip().upper()
        m = by_id.get(sid) or by_id.get(sid[2:])
        if not ok:
            bad += 1
        elif m is None:
            unknown[sid] = unknown.get(sid, 0) + 1
        else:
            nm = str(m.get("name") or m["id"])
            counts[nm] = counts.get(nm, 0) + 1
            when.setdefault(nm, []).append((pos, pos + len(line) - 1))
        if len(shown) < n:
            values: List[Any] = []
            for f in (m or {}).get("fields") or []:
                ix = int(f["index"])
                s = parts[ix] if ix < len(parts) else ""
                if f.get("type") == "text":
                    values.append(s.strip() or None)
                    continue
                hemi = f.get("hemi")
                v = P._num(s, f.get("type", "number"), parts[int(hemi)] if hemi is not None and int(hemi) < len(parts) else "")
                v = v * float(f.get("scale", 1) or 1) + float(f.get("add", 0) or 0)
                values.append(None if not math.isfinite(v) else v)
            shown.append({"t": float(t[min(pos, len(t) - 1)]) if len(t) else 0.0, "at": int(pos), "text": line, "parts": parts,
                          "id": sid, "message": str((m or {}).get("name") or ""),
                          "status": "bad" if not ok else ("ok" if m is not None else "unknown"), "values": values})
    summary = {"messages": int(sum(counts.values())), "bad": bad, "outside": 0, "unknown": unknown, "byMessage": counts,
               "bytes": int(len(raw)), "timing": _timing(t, when) if len(t) else {},
               **P.counts({"sentences": len(all_), "bad": bad})}
    return shown, summary


@offloaded
def inspect(signals: Sequence[Tuple[np.ndarray, np.ndarray]], params: Optional[Dict] = None,
            structure: Optional[Dict] = None, n: int = 10) -> Dict[str, Any]:
    """What steps 2 and 3 show: the patterns, the structure (given or proposed), the first frames with each byte's role
    and each field's value, and the whole stream's counts. Never raises for a stream it cannot frame: says why."""
    params = params or {}
    t, raw = P.stream_of(signals, params)
    out: Dict[str, Any] = {"bytes": int(len(raw)), "head": [int(x) for x in raw[:64]],
                           "text": bool(P.looks_text(raw)), "patterns": [], "frames": [], "summary": None}
    if not out["text"]:
        g = bs.pauses(t)
        out["patterns"] = patterns(raw, gaps=g)
        out["pauses"] = g is not None              # MSG6: the stream's pauses tell a message's start from its end
    suggested = False
    if not structure:
        try:
            structure = P.suggest(signals, params)
            suggested = True
        except (bs.StreamError, P.ProtocolError) as e:
            out["error"] = str(e)
            return out
    try:
        proto = P.check(dict(structure))
    except P.ProtocolError as e:
        out.update(structure=structure, suggested=suggested, error=str(e))
        return out
    out.update(structure=proto, suggested=suggested)
    frames, summary = (_text if proto["kind"] == "text" else _binary)(t, raw, proto, n)
    out.update(frames=frames, summary=summary)
    hdr = re.sub(r"[^0-9a-fA-F]", "", str(proto.get("header") or "")).upper()
    ftr = re.sub(r"[^0-9a-fA-F]", "", str(proto.get("footer") or "")).upper()
    for p in out["patterns"]:
        h = p["hex"].replace(" ", "")
        # the header itself; a message's start (the header and the bytes that always follow it: a type, a length);
        # the footer; else a pattern the structure does not use yet
        p["role"] = ("header" if hdr and (h == hdr or hdr.startswith(h)) else "start" if hdr and h.startswith(hdr)
                     else "footer" if ftr and (ftr.endswith(h) or h.startswith(ftr)) else "")
    # the tail of a message's start ("90 A0 0C" inside "EB 90 A0 0C", always together) says nothing more: left out -
    # never the header or the footer themselves
    pats = out["patterns"]
    out["patterns"] = [p for p in pats if p["role"] or not any(
        q is not p and q["bytes"] > p["bytes"] and q["hex"].endswith(p["hex"]) and q["count"] >= 0.9 * p["count"] for q in pats)]
    if not frames or not summary.get("good"):               # what happened and what to do (protocol.why_none)
        cs = proto.get("checksum")
        out["error"] = P.why_none({"report": {**summary, "frames": summary.get("good", 0), "badChecksum": summary.get("bad", 0),
                                              "sentences": summary.get("found", 0), "messages": summary.get("byMessage")},
                                   "framing": {"kind": proto["kind"], "header": proto.get("header"), "start": proto.get("start"),
                                               "checksum": cs.get("scheme") if isinstance(cs, dict) else cs}})
    return out


_COUNTED: "OrderedDict[str, Dict[str, int]]" = OrderedDict()


def count(signals: Sequence[Tuple[np.ndarray, np.ndarray]], params: Optional[Dict], structure: Dict) -> Optional[Dict[str, int]]:
    """MSG-1: the whole stream's count by a structure - found, good, bad checksum, broken (`protocol.counts`) - for the
    Messages list's row of a stream that has one, so the row says what step 2 says. None when the structure is not
    valid (the row keeps the count of the framing found by itself). Kept for the same bytes and structure."""
    params = params or {}
    t, raw = P.stream_of(signals, params)
    key = hashlib.sha1(raw.tobytes() + json.dumps(structure, sort_keys=True, default=str).encode()).hexdigest()
    if key in _COUNTED:
        _COUNTED.move_to_end(key)
        return _COUNTED[key]
    try:
        proto = P.check(dict(structure))
    except P.ProtocolError:
        return None
    if proto["kind"] == "text":
        start = str(proto.get("start") or "$")
        lines = P.sentences(raw.tobytes().decode("latin-1"), start, proto.get("end") or None)
        bad = sum(1 for _p, ln in lines if P.nmea_ok(ln) is False) if proto.get("checksum") == "nmea" else 0
        out = P.counts({"sentences": len(lines), "bad": bad})
    else:
        _t, u, pk = P.unstuffed(t, raw, proto)
        out = P.counts(P.frames_binary(u.tobytes(), proto, packets=pk)[1])
    _COUNTED[key] = out
    while len(_COUNTED) > 64:
        _COUNTED.popitem(last=False)
    return out


# ------------------------------------------------------------------------------------------------ MS4: search, table

def _pattern(text: str) -> List[Optional[int]]:
    """A byte pattern typed in hex: pairs, spaces allowed, `??` (or `..`) for any byte - `AA 55 ?? 10`."""
    s = re.sub(r"[\s,:-]|0x", "", str(text or "")).upper().replace("..", "??")
    if not s or len(s) % 2 or not re.fullmatch(r"([0-9A-F]{2}|\?\?)+", s) or set(s) <= {"?"}:
        raise ValueError("Type the bytes in hex, e.g. AA 55 ?? 10 (?? for any byte).")
    return [None if s[i:i + 2] == "??" else int(s[i:i + 2], 16) for i in range(0, len(s), 2)]


def _bytes_as_sent(t: np.ndarray, raw: np.ndarray, proto: Optional[Dict], params: Dict):
    """The stream's bytes as they were sent: a stuffed link's undone (by its structure, else as the stream says)."""
    if proto and proto.get("kind") == "binary" and proto.get("stuffing"):
        return P.unstuffed(t, raw, proto)[:2]
    k = str(params.get("stuffing") or "").lower()
    if k in ("slip", "hdlc", "cobs"):
        from svcore.stuffing import unstuff
        return unstuff(t, raw, k)[:2]
    return t, raw


@offloaded
def search(signals: Sequence[Tuple[np.ndarray, np.ndarray]], params: Optional[Dict], pattern: str,
           structure: Optional[Dict] = None, n: int = 50) -> Dict[str, Any]:
    """MS4 (owner, 2026-12-09): where a byte pattern sits in the WHOLE stream - every place counted, the first `n`
    shown (time, the bytes around it), how regularly it comes, and with a structure the message each one is in."""
    params = params or {}
    pat = _pattern(pattern)
    t, raw = P.stream_of(signals, params)
    proto = None
    if structure:
        try:
            proto = P.check(dict(structure))
        except P.ProtocolError:
            proto = None
    t, raw = _bytes_as_sent(t, raw, proto, params)
    k = len(pat)
    if len(raw) < k:
        return {"count": 0, "hits": [], "every": None, "regular": 0.0, "byMessage": {}, "bytes": int(len(raw))}
    win = np.lib.stride_tricks.sliding_window_view(raw, k)
    hit = np.ones(len(win), dtype=bool)
    for j, v in enumerate(pat):
        if v is not None:
            hit &= win[:, j] == v
    at = np.flatnonzero(hit)
    gaps = np.diff(t[at]) if len(at) > 1 else np.zeros(0)
    every = float(np.median(gaps)) if len(gaps) else None
    regular = float(np.mean(np.abs(gaps - every) <= 0.1 * every + 1e-9)) if every else 0.0
    by_msg: Dict[str, int] = {}
    where: Dict[int, str] = {}
    if proto and proto.get("kind") == "binary":            # the message each place is in (the frames by the structure)
        cands = P.messages_by_id(proto)
        packets = None
        if proto.get("stuffing"):                           # raw is already unstuffed: its packets again, by the same rule
            _tt, _uu, packets = P.unstuffed(*P.stream_of(signals, params), proto)
        data_ = raw.tobytes()
        frames, _rep = P.frames_binary(data_, proto, packets=packets)
        if frames:
            st = np.array([f[0] for f in frames], dtype=np.int64)
            en = st + np.array([f[1] for f in frames], dtype=np.int64)
            i = np.searchsorted(st, at, side="right") - 1
            inside = (i >= 0) & (at < en[np.clip(i, 0, None)])
            for a, j, ok in zip(at.tolist(), i.tolist(), inside.tolist()):
                fm = P.pick(cands.get(frames[j][2]), data_, frames[j][0]) if ok and frames[j][3] == "ok" else None
                nm = (P.msg_name(fm) if fm else "? 0x%02X" % frames[j][2]) if ok and frames[j][3] != "bad" else ("bad" if ok else "outside")
                by_msg[nm] = by_msg.get(nm, 0) + 1
                if len(where) < n:
                    where[a] = nm
    hits = []
    for a in at[:n].tolist():
        hits.append({"t": float(t[a]), "at": int(a), "before": [int(x) for x in raw[max(0, a - 4):a]],
                     "match": [int(x) for x in raw[a:a + k]], "after": [int(x) for x in raw[a + k:a + k + 4]],
                     "message": where.get(a)})
    return {"count": int(len(at)), "hits": hits, "every": every, "regular": round(regular, 3), "byMessage": by_msg,
            "bytes": int(len(raw))}


@offloaded
def frames_table(signals: Sequence[Tuple[np.ndarray, np.ndarray]], params: Optional[Dict], structure: Dict) -> List[List[Any]]:
    """MS4: every message of the stream by the structure as a row - time, message, id, length, status (ok / bad /
    unknown), its bytes in hex (as sent). The table a colleague opens in a spreadsheet; nothing left out."""
    params = params or {}
    t, raw = P.stream_of(signals, params)
    proto = P.check(dict(structure))
    rows: List[List[Any]] = [["time", "message", "id", "length", "status", "bytes"]]
    if proto.get("kind") == "text":
        text = raw.tobytes().decode("latin-1")
        start = str(proto.get("start") or "$")
        names = {str(m["id"]).upper(): str(m.get("name") or m["id"]) for m in proto["messages"]}
        for pos, line in P.sentences(text, start, proto.get("end") or None):
            sid = line[len(start):].split("*")[0].split(str(proto.get("sep") or ","))[0].strip().upper()
            ok = not (proto.get("checksum") == "nmea" and P.nmea_ok(line) is False)
            nm = names.get(sid) or names.get(sid[2:])
            rows.append(["%.6f" % float(t[min(pos, len(t) - 1)]), nm or sid, sid, len(line),
                         "bad" if not ok else "ok" if nm else "unknown", line.encode("latin-1").hex(" ").upper()])
        return rows
    t, raw, pk = P.unstuffed(t, raw, proto)
    cands = P.messages_by_id(proto)
    data = raw.tobytes()
    frames, _rep = P.frames_binary(data, proto, packets=pk)
    for p, L, mid, status in frames:
        fm = P.pick(cands.get(mid), data, p)
        rows.append(["%.6f" % float(t[p]), P.msg_name(fm) if fm else "", "0x%02X" % mid, L, status, data[p:p + L].hex(" ").upper()])
    return rows
