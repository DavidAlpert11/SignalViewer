"""The report's `[[messages]]` part (app/reportparts.py): the byte streams of the open files - defined in Messages or
found by their names (one signal byte by byte, byte columns, a direction column) - their messages, how often, the
packet make-up, requests and replies of a link. Split out of app/reportparts.py (UX5.5).
"""
import math
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from app.reportparts_base import (fmt, _name, Part, PartError, pct, secs, _sig, sig_line, table)


# ------------------------------------------------------------------------------------------------ messages

_COLS = re.compile(r"^(.*?)(?:byte|b|data)[_\[]?(\d+)\]?$", re.I)
_DIR = re.compile(r"^(.*[._ ])?(dir|direction|rxtx|tx_rx|rx_tx|txrx|port|channel|src|source)$", re.I)


def hexb(v: int) -> str:
    return "0x%02X" % int(v)


def type_names(d: Dict, label: str) -> Dict[int, str]:
    """MSG-1: the names the user gave a direction's message types in step 3 (its structure): type id -> name. A name
    the app proposed (MSG_20, MSG) says nothing more than the id and is left out."""
    st = (d.get("structures") or {}).get(label) or {}
    out: Dict[int, str] = {}
    if st.get("kind", "binary") != "binary":
        return out
    for m in st.get("messages") or []:
        nm = str(m.get("name") or "")
        try:
            mid = int(m.get("id"))
        except (TypeError, ValueError):
            continue
        if nm and not re.fullmatch(r"MSG(_[0-9A-Fa-f]+)?\d*", nm):
            out.setdefault(mid, nm)
    return out


def defined_streams(store, rids: Sequence[str], defs: Sequence[Dict]) -> List[Tuple[str, str, List[str], Dict, Dict[int, str]]]:
    """The streams the user defined (ws.messageStreams, owner 2026-11-19): only TX, only RX, or both with a direction
    column (txValue = its code for TX; the other values are RX). (rid, name, ids, params, type names) each."""
    out: List[Tuple[str, str, List[str], Dict, Dict[int, str]]] = []
    for d in defs or []:
        src = [str(x) for x in d.get("sources") or []]
        if not src or any(x.split("/")[0] not in rids or not _has(store, x) for x in src):
            continue
        rid = src[0].split("/")[0]
        name = src[0].split("/", 1)[1] if len(src) == 1 else "%s…%s" % (src[0].split("/", 1)[1], src[-1].split("/", 1)[1])
        prm = {k: d[k] for k in ("header", "checksum", "stuffing", "reply") if d.get(k)}
        carries = d.get("carries") or "tx"
        dir_ = d.get("dir")
        if carries == "pair" and len(src) == 2:         # two signals: the first TX, the second RX
            out.append((rid, "%s TX" % src[0].split("/", 1)[1], src[:1], prm, type_names(d, "TX")))
            out.append((rid, "%s RX" % src[1].split("/", 1)[1], src[1:], prm, type_names(d, "RX")))
        elif carries == "both" and dir_ and _has(store, dir_) and len(src) == 1:
            from svcore import bytestream as bs
            vals = bs.directions(_sig(store, dir_)[1])
            tx = d.get("txValue")
            tx = float(tx) if tx is not None else (vals[0] if vals else 0.0)
            out.append((rid, "%s TX" % name, src + [dir_], {**prm, "dir": tx}, type_names(d, "TX")))
            if d.get("rxValue") is not None:            # MSG5: the user's value for RX (the column's other values left out)
                out.append((rid, "%s RX" % name, src + [dir_], {**prm, "dir": float(d["rxValue"])}, type_names(d, "RX")))
                continue
            for v in vals:
                if abs(v - tx) > 1e-9:
                    out.append((rid, "%s RX" % name if len(vals) == 2 else "%s RX %g" % (name, v), src + [dir_], {**prm, "dir": v},
                                type_names(d, "RX") if len(vals) == 2 else {}))
        else:
            out.append((rid, "%s %s" % (name, "RX" if carries == "rx" else "TX"), src, prm, type_names(d, "RX" if carries == "rx" else "TX")))
    return out


def _has(store, sid: str) -> bool:
    try:
        store.signal(sid)
        return True
    except KeyError:
        return False


def _text(sigs, prm: Dict) -> Optional[Dict]:
    """FI 15: the stream's sentences when its bytes are NMEA-like text (the binary framing would find none)."""
    from svcore import protocol as P
    t, raw = P.stream_of(sigs, prm)
    return P.text_stream(t, raw)


def tname(s_: Dict, v: int, short: bool = False) -> str:
    """A message type as the report writes it: a text stream's sentence id; a binary one's name from its structure
    with the type byte ("SETPOINT (0x20)" - MSG-1: the names given in step 3 were ignored), else the byte in hex.
    `short`: the name alone (a long sequence, a plot's line)."""
    r = s_["r"]
    if r.get("text"):
        return str(r["names"].get(int(v), v))
    nm = (s_.get("tnames") or {}).get(int(v))
    return hexb(v) if not nm else nm if short else "%s (%s)" % (nm, hexb(v))


_TX = re.compile(r"(^|[^a-z])(tx|send|sent|transmit|out|up|uplink|cmd|command|request|req)([^a-z]|$)", re.I)
_RX = re.compile(r"(^|[^a-z])(rx|recv|receive|received|in|down|downlink|tlm|telemetry|reply|resp|response)([^a-z]|$)", re.I)


def shown(name: str) -> str:
    """MSG-1: one naming of a direction - a defined stream is "<signal> TX"; when the signal's own name already says
    it (tx_byte), the report writes the name alone, as it does for the same signal found by itself in another file."""
    m = re.match(r"^(.*) (TX|RX)$", name)
    if not m:
        return name
    tx, rx = bool(_TX.search(m.group(1))), bool(_RX.search(m.group(1)))
    return m.group(1) if (tx and not rx and m.group(2) == "TX") or (rx and not tx and m.group(2) == "RX") else name


def nw(S_: Dict, key: str, n: int) -> str:
    """A count with its word in the report's language - the singular when it is one ("1 gap", never "1 gap(s)"),
    thousands apart as the Messages panel writes them ("1,830 messages")."""
    one, many = S_[key]
    return (one if int(n) == 1 else many).format(n=f"{int(n):,}")


def count_words(S_: Dict, r: Dict) -> str:
    """MSG-1: one count, one wording - what the Messages panel says: "1,830 messages found: 1,827 good, 2 bad checksum,
    1 broken" (svcore/protocol.py counts)."""
    from svcore.protocol import counts
    c = counts(r)
    if not c["bad"] and not c["broken"]:
        return nw(S_, "msg_cnt_all", c["found"])
    parts = [nw(S_, "msg_n_good", c["good"])] + ([nw(S_, "msg_n_bad", c["bad"])] if c["bad"] else []) \
        + ([nw(S_, "msg_n_broken", c["broken"])] if c["broken"] else [])
    return S_["msg_cnt_found"].format(msgs=nw(S_, "msg_n_msgs", c["found"]), parts=", ".join(parts))


def find_streams(store, rids: Sequence[str], defs: Optional[Sequence[Dict]] = None) -> List[Dict]:
    """The byte streams of these files, decoded: the ones the user defined (TX / RX / both with a direction column),
    and in the other signals the ones found by themselves - a byte-by-byte signal (split by a direction column beside
    it), or columns byte_0..byte_N (one message per row). Each: name, rid, ids, params, the decode."""
    from svcore import bytestream as bs
    out: List[Dict] = []
    mine = defined_streams(store, rids, defs or [])
    taken = {i for _r, _n, ids, _p, _t in mine for i in ids}
    for rid, name, ids, prm, tn in mine:
        try:
            sigs = [_sig(store, i) for i in ids]
            out.append({"name": name, "rid": rid, "ids": ids, "params": prm, "tnames": tn, "r": _text(sigs, prm) or bs.decode(sigs, prm)})
        except bs.StreamError as e:
            out.append({"name": name, "rid": rid, "ids": ids, "params": prm, "error": str(e)})
    for rid in rids:
        run = store.get(rid).run
        names = list(run.signals)
        dirs = [n for n in names if _DIR.match(n)]
        groups: Dict[str, List[Tuple[int, str]]] = {}
        for n in names:
            m = _COLS.match(n)
            if m:
                groups.setdefault(m.group(1), []).append((int(m.group(2)), n))
        in_cols: set = set()
        tried: List[Tuple[str, List[str], Dict]] = []
        for pre, cols in groups.items():
            if len(cols) >= 4 and not any(f"{rid}/{n}" in taken for _i, n in cols):
                cols.sort()
                in_cols.update(n for _i, n in cols)
                tried.append(("%s%s…%s" % (pre, cols[0][1][len(pre):], cols[-1][1][len(pre):]), [f"{rid}/{n}" for _i, n in cols], {}))
        for n in names:
            sid = f"{rid}/{n}"
            if n in in_cols or n in dirs or sid in taken or store.is_state(sid):
                continue
            y_ = _sig(store, sid)[1]
            if not bs.is_byte_like(y_) or (bs.is_measurement(y_) and not bs._BYTE_NAME.search(n)):
                continue
            split = False
            for dn in dirs:
                yd = _sig(store, f"{rid}/{dn}")[1]
                vals = bs.directions(yd)
                if vals:
                    lab = store.labels(f"{rid}/{dn}") or {}
                    for v in vals:
                        tried.append(("%s %s" % (n, lab.get(int(v), lab.get(str(int(v)), "%s=%g" % (dn, v)))), [sid, f"{rid}/{dn}"], {"dir": v}))
                    split = True
                    break
            if not split:
                tried.append((n, [sid], {}))
        for name, ids, prm in tried:
            sigs = [_sig(store, i) for i in ids]
            try:
                r = _text(sigs, prm) or bs.decode(sigs, prm)
            except bs.StreamError:
                continue
            out.append({"name": name, "rid": rid, "ids": ids, "params": prm, "r": r})
    return out


def messages(p: Part, rids: List[str], arg: str, o: Dict, defs: Optional[Sequence[Dict]] = None):
    """MSG1: each byte stream's messages - the framing found, a table per type, the order, the gaps; one plot per
    quantity (messages per second by type, the interval by type, the checksum errors) with every stream's lines."""
    from svcore import bytestream as bs
    st, S_ = p.store, p.S
    force = {k: o[k] for k in ("header", "length", "type", "checksum", "stuffing") if k in o}
    streams = find_streams(st, rids, defs)
    for s_ in [x for x in streams if x.get("error")]:
        p.say("⚠ **%s**: %s" % (shown(s_["name"]), s_["error"]))
    streams = [x for x in streams if not x.get("error")]
    if force:                                            # forced framing: decode the byte-like signals again with it
        again = []
        for s_ in streams:
            try:
                again.append({**s_, "r": bs.decode([_sig(st, i) for i in s_["ids"]], {**s_["params"], **force})})
            except bs.StreamError as e:
                raise PartError("%s: %s" % (s_["name"], e))
        streams = again
    flts = [x.strip() for x in arg.lower().split(",") if x.strip()]     # MSG3: "tx_byte, rx_byte" - either
    if flts:
        streams = [s_ for s_ in streams if any(f in s_["name"].lower() for f in flts)]
    if not streams:
        p.say("*%s*" % S_["none_msg"])
        return
    rate_lines: List[dict] = []
    int_lines: List[dict] = []
    err_lines: List[dict] = []
    seq_lines: List[Tuple[dict, float, float]] = []
    hist_int: List[dict] = []
    hist_dur: List[dict] = []
    totals(p, streams, rids)
    k = 0
    # the same signal with the same framing in another file (the same channel recorded again): its types are named as
    # the user named them once
    named = {(shown(x["name"]), repr(structure(x["r"], S_))): x["tnames"] for x in streams if x.get("tnames") and not x["r"].get("text")}
    streams = [x if x.get("tnames") or x["r"].get("text") else {**x, "tnames": named.get((shown(x["name"]), repr(structure(x["r"], S_))), {})} for x in streams]
    packets: Dict[str, str] = {}                         # MSG-1: a packet's make-up is written once per distinct framing
    for s_ in streams:
        r, name = s_["r"], shown(s_["name"])
        file = " (%s)" % _name(st, s_["rid"]) if len(rids) > 1 else ""
        cs = r["checksum"]
        cst = S_["msg_cs"].format(s=cs["scheme"]) if cs else S_["msg_nocs"]
        lost = S_["msg_lost"].format(o=nw(S_, "msg_n_bytes", r["outside"])) if r["outside"] else ""
        p.say(S_["msg_intro"].format(name=name, file=file, cnt=count_words(S_, r), d=secs(r["duration"]), bytes=nw(S_, "msg_n_bytes", r["bytes"]),
                                     h=r["header"] or r.get("stuffing", "").upper(), cs=cst) + lost)
        if r.get("text"):
            p.say(S_["msg_text"].format(s=r["header"]))
        else:
            same = repr(structure(r, S_))                 # the framing itself, whatever the types are named
            if same in packets:
                p.say(S_["msg_struct_same"].format(name=packets[same]))
            else:
                packets[same] = name + file
                p.say(S_["msg_struct"])
                p.say(table(S_["msg_struct_head"], structure(r, S_, s_)))
        rows = [[tname(s_, x["type"]) if r["typeOffset"] is not None else "—", str(x["count"]), pct(x["share"]),
                 ", ".join(str(v) for v in x["lengths"]), fmt(x["rate"]), secs(x["period"]),
                 "—" if x["jitter"] is None else "0" if x["jitter"] < 1e-9 else "%.3g" % (x["jitter"] * 1000),
                 "—" if x.get("duration") is None else "%.3g / %.3g" % (x["duration"] * 1000, x["maxDuration"] * 1000),
                 secs(x["maxInterval"]), secs(x["first"]), secs(x["last"]),
                 str(x["errors"]) if cs else "—"] for x in r["types"]]
        p.say(table(S_["msg_head"], rows))
        od = r["order"]
        if od["period"]:
            seq = " ".join(tname(s_, v, True) for v in od["sequence"][:24]) + (" …" if len(od["sequence"]) > 24 else "")
            p.say(S_["msg_order"].format(p=od["period"], seq=seq, f=pct(od["fit"])))
        elif od["transitions"]:
            p.say(S_["msg_trans"].format(list=", ".join("%s → %s (%d)" % (tname(s_, x["from"], True), tname(s_, x["to"], True), x["count"]) for x in od["transitions"][:6])))
        if r["gaps"]:
            p.say(S_["msg_gaps"].format(list=", ".join(S_["msg_gap"].format(dt=secs(g["dt"]), a=secs(g["from"])) for g in r["gaps"])))
        label = name + file
        if r["errors"]:
            p.hl("warn", 5 + r["errors"], S_["msg_hl_err"].format(name=label, errs=nw(S_, "msg_n_errs", r["errors"]), msgs=nw(S_, "msg_n_msgs", r["count"])))
        for g in r["gaps"][:2]:
            p.hl("warn", 3 + g["dt"], S_["msg_hl_gap"].format(name=label, dt=secs(g["dt"]), a=secs(g["from"])))
        if r["resyncs"]:
            p.hl("info", 1 + r["resyncs"], S_["msg_hl_resync"].format(name=label, broken=nw(S_, "msg_n_brokenf", r["resyncs"])))
        p.hl("info", 0.5, S_["msg_hl"].format(name=label, msgs=nw(S_, "msg_n_msgs", r["count"] + r["resyncs"]), types=nw(S_, "msg_n_types", len(r["types"])),
                                              h=r["header"] or r.get("stuffing", "").upper()))
        m = r["messages"]
        t = np.asarray(m["t"], dtype=np.float64)
        if len(t) < 2:
            continue
        edges = np.arange(math.floor(t[0]), math.ceil(t[-1]) + 1.0, 1.0)
        if len(edges) < 2:
            edges = np.array([t[0], t[0] + 1.0])
        for x in r["types"][:8]:
            sel = m["type"] == x["type"] if r["typeOffset"] is not None else np.ones(len(t), dtype=bool)
            tt = t[sel]
            lab = "%s %s" % (name, tname(s_, x["type"], True)) if r["typeOffset"] is not None else name
            cnt, _e = np.histogram(tt, edges)
            rate_lines.append(sig_line(p.series(lab, edges[:-1] + 0.5, cnt.astype(np.float64)), lab, k))
            if len(tt) > 1:
                int_lines.append(sig_line(p.series(lab + " Δt", tt[1:], np.diff(tt)), lab, k))
                if len(hist_int) < 9 and len(tt) > 10:   # RG9: each type's intervals as a histogram - their shape at a glance
                    hist_int.append(sig_line(p.series(lab + " Δt ms", tt[1:], np.diff(tt) * 1000.0), lab + file, k))   # its file: two days alike
            end = m.get("end")
            if end is not None and len(hist_dur) < 8:
                dur = (np.asarray(end, dtype=np.float64)[sel] - tt) * 1000.0
                if len(dur) > 1 and np.nanmax(dur) > 0:
                    hist_dur.append(sig_line(p.series(lab + " ms", tt, dur), lab + file, k))
            k += 1
        if r["typeOffset"] is not None:
            span = min(2.0, float(t[-1] - t[0]))
            seq_lines.append((sig_line(p.series(name + " type", t, m["type"].astype(np.float64)), name, len(seq_lines), state=True), t[0], span))
        if cs and r["errors"]:
            err_lines.append(sig_line(p.series(name + " errors", t, np.cumsum(~m["ok"]).astype(np.float64)), name, len(err_lines)))
    binary = [x for x in streams if not x["r"].get("text")]       # the link's pairs and anomalies read frames
    hist_lat: List[dict] = []
    lat_lines = links(p, binary, rids, hist_lat)
    anomaly_table(p, binary, rids)
    if o.get("table"):
        return
    if lat_lines:
        p.plot(S_["msg_lat"], lat_lines, caption=S_["msg_lat_cap"])
    if seq_lines:
        t0 = min(x[1] for x in seq_lines)
        span = max(x[2] for x in seq_lines)
        p.plot(S_["msg_seq_plot"].format(s="%g" % span), [x[0] for x in seq_lines], rng=[float(t0), float(t0 + span)], caption=S_["msg_seq_cap"])
    if rate_lines:
        p.plot(S_["msg_rate"], rate_lines, caption=S_["msg_rate_cap"])
    if int_lines:
        p.plot(S_["msg_int"], int_lines, caption=S_["msg_int_cap"])
    if err_lines:
        p.plot(S_["msg_err"], err_lines)
    # RG9 (owner, 2026-12-16: "how long a message took - a histogram"): every interval, answer time and duration counted
    # (a type every 20 ms and one every 20 s share no axis: the intervals one histogram per type, two a row)
    for key, lines in (("int", hist_int), ("lat", hist_lat), ("dur", hist_dur)):
        if not lines:
            continue
        hs = [{"title": x["label"], "caption": "", "mode": "hist", "range": None, "signals": [x], "histNorm": "pct"} for x in lines] \
            if key == "int" and len(lines) > 1 else [{"title": S_["msg_h_" + key], "caption": S_["msg_h_%s_cap" % key], "mode": "hist",
                                                      "range": None, "signals": lines, "histNorm": "pct"}]
        if len(hs) > 1:
            p.say("**%s** - %s" % (S_["msg_h_int"], S_["msg_h_int_cap"]))
        p.items.append({"kind": "plots", "plots": hs, "table": "none", "tab": "", "auto": True, **({"grid": {"cols": 2}} if len(hs) > 1 else {})})
        p.md.append("\u27e6%d\u27e7" % (len(p.items) - 1))


def totals(p: Part, streams: List[Dict], rids: Sequence[str]):
    """RG9: how many messages were found in all - per stream and together: types, bytes, the bytes in no message (lost to
    a broken frame or outside any), checksum errors, gaps, the rate"""
    S_ = p.S
    rows: List[List[str]] = []
    tot: Dict[str, Any] = {"n": 0, "types": set(), "bytes": 0, "un": 0, "e": 0, "g": 0, "lg": 0.0}
    for s_ in streams:
        r = s_["r"]
        un = max(0, int(r["bytes"]) - int(r.get("inFrames") or r["bytes"])) if not r.get("text") else 0
        lg = max((g["dt"] for g in r["gaps"]), default=0.0)
        rate = (r["count"] + r["resyncs"]) / r["duration"] if r.get("duration") else None
        name = shown(s_["name"]) + (" (%s)" % _name(p.store, s_["rid"]) if len(rids) > 1 else "")
        found = r["count"] + r["resyncs"]               # MSG-1: the one count - the broken ones are messages found too
        rows.append([name, str(found), str(len(r["types"])), str(r["bytes"]), "%d (%s)" % (un, pct(un / r["bytes"] if r["bytes"] else 0.0)),
                     str(r["errors"]) if r["checksum"] else "—", str(len(r["gaps"])), secs(lg) if lg else "—", fmt(rate) if rate else "—"])
        tot["n"] += found
        tot["types"] |= {(s_["name"], x["type"]) for x in r["types"]}
        tot["bytes"] += r["bytes"]
        tot["un"] += un
        tot["e"] += r["errors"]
        tot["g"] += len(r["gaps"])
        tot["lg"] = max(tot["lg"], lg)
    p.say(S_["msg_tot"].format(msgs=nw(S_, "msg_n_msgs", tot["n"]), types=nw(S_, "msg_n_types", len(tot["types"])), streams=nw(S_, "msg_n_streams", len(streams)),
                               bytes=nw(S_, "msg_n_bytes", tot["bytes"]), un=tot["un"], unp=pct(tot["un"] / tot["bytes"] if tot["bytes"] else 0.0),
                               errs=nw(S_, "msg_n_errs", tot["e"]), gaps=nw(S_, "msg_n_gaps", tot["g"]),
                               lg=nw(S_, "msg_tot_lg", tot["g"]).format(lg=secs(tot["lg"])) if tot["g"] else ""))
    if len(rows) > 1:
        rows.append(["**%s**" % S_["msg_tot_all"], str(tot["n"]), str(len(tot["types"])), str(tot["bytes"]),
                     "%d (%s)" % (tot["un"], pct(tot["un"] / tot["bytes"] if tot["bytes"] else 0.0)), str(tot["e"]), str(tot["g"]),
                     secs(tot["lg"]) if tot["lg"] else "—", ""])
    p.say(table(S_["msg_tot_head"], rows))


def _times(ts: Sequence[float], n: int = 12) -> str:
    return ", ".join(secs(x) for x in list(ts)[:n]) + (" …" if len(ts) > n else "")


def links(p: Part, streams: List[Dict], rids: Sequence[str], hist: Optional[List[dict]] = None) -> List[dict]:
    """Both directions of a link (two streams of one file: TX and RX, or one signal split by its direction): which
    message answers which, the latency, what went unanswered or was sent again, the handshake and reconnects."""
    from svcore import bytestream as bs
    S_ = p.S
    lines: List[dict] = []
    by: Dict[str, List[Dict]] = {}
    for s_ in streams:
        by.setdefault(s_["rid"], []).append(s_)
    for rid, ss in by.items():
        if len(ss) != 2:
            continue
        # the side that sends (TX) first
        ss = sorted(ss, key=lambda x: (0 if re.search(r"tx|send|out|up", x["name"], re.I) else 1, x["name"]))
        a, b = shown(ss[0]["name"]), shown(ss[1]["name"])
        e = bs.exchange(ss[0]["r"], ss[1]["r"], (a, b), bs.reply_within(ss[0].get("params"), ss[1].get("params")))
        of = {a: ss[0], b: ss[1]}                        # a direction's stream: its types by their names
        hs = e["handshake"]
        if hs:
            seq = lambda h: " → ".join("%s %s" % (x["dir"], tname(of[x["dir"]], x["type"], True)) for x in h["steps"])
            p.say(S_["msg_hs"].format(t=secs(hs[0]["t"]), seq=seq(hs[0])))
            for h in hs[1:]:
                p.say(S_["msg_hs_again"].format(t=secs(h["t"]), seq=seq(h)))
                p.hl("warn", 4, S_["msg_hl_reconnect"].format(a=a, b=b, t=secs(h["t"])))
        if not e["pairs"]:
            p.say(S_["msg_link_none"].format(a=a, b=b))
            continue
        p.say(S_["msg_link"].format(a=a, b=b, to=secs(e["timeout"])))
        rows = []
        for q in e["pairs"]:
            lt = q["latency"] or {}
            ms = lambda v: "—" if v is None else "%.3g" % (v * 1000)
            rows.append(["%s %s" % (q["from"], tname(of[q["from"]], q["request"])), "%s %s" % (q["to"], tname(of[q["to"]], q["reply"])),
                         S_["msg_by_id"].format(j=q["echo"]["request"]) if q["echo"] else S_["msg_by_next"],
                         str(q["requests"]), str(q["replies"]), str(len(q["unanswered"])), str(len(q["retries"])),
                         ms(lt.get("mean")), ms(lt.get("p95")), ms(lt.get("max")), secs(lt.get("tmax")), str(len(q["orphans"]))])
        p.say(table(S_["msg_link_head"], rows))
        for k, q in enumerate(e["pairs"]):
            req = tname(of[q["from"]], q["request"], True)
            if q["unanswered"]:
                p.say(S_["msg_unans"].format(req=req, n=len(q["unanswered"]), list=_times(q["unanswered"])))
                p.hl("warn", 4 + len(q["unanswered"]), S_["msg_hl_unans"].format(a=a, b=b, n=len(q["unanswered"]), m=q["requests"] - len(q["retries"]), req=req))
            if q["retries"]:
                p.say(S_["msg_retry"].format(req=req, list=_times(q["retries"])))
                p.hl("info", 2 + len(q["retries"]), S_["msg_hl_retry"].format(a=a, b=b, req=req, n=len(q["retries"])))
            lt = q["latency"]
            if lt and q["replies"] >= 5:
                p.hl("info", 1, S_["msg_hl_lat"].format(a=a, b=b, req=req, mean="%.3g" % (lt["mean"] * 1000), max="%.3g" % (lt["max"] * 1000), t=secs(lt["tmax"])))
                lab = "%s → %s" % (req, tname(of[q["to"]], q["reply"], True))
                if len(rids) > 1:
                    lab = "%s: %s" % (_name(p.store, rid), lab)
                lines.append(sig_line(p.series(lab + " latency", q["t"], q["lat"]), lab, len(lines)))
                if hist is not None:                     # RG9: the answer times counted (ms)
                    hist.append(sig_line(p.series(lab + " ms", q["t"], np.asarray(q["lat"], dtype=np.float64) * 1000.0), lab, len(hist)))
    return lines


def channels(streams: List[Dict]) -> List[Tuple[str, str, List[Tuple[str, Dict]]]]:
    """The channels of these streams: a file's two streams are one link (TX first, as `links`), else each stream alone.
    (rid, name, [(direction, decode)]) each."""
    by: Dict[str, List[Dict]] = {}
    for s_ in streams:
        by.setdefault(s_["rid"], []).append(s_)
    out = []
    for rid, ss in by.items():
        if len(ss) == 2:
            ss = sorted(ss, key=lambda x: (0 if re.search(r"tx|send|out|up", x["name"], re.I) else 1, x["name"]))
            out.append((rid, "%s ↔ %s" % (ss[0]["name"], ss[1]["name"]), [("TX", ss[0]["r"]), ("RX", ss[1]["r"])]))
        else:
            out += [(rid, s_["name"], [("TX", s_["r"])]) for s_ in ss]
    return out


def anomaly_table(p: Part, streams: List[Dict], rids: Sequence[str]):
    """CH4: the anomalies of each channel (svcore/channel.py) - a row per file and channel, a column per kind found;
    with several files, each cell against the first file's (the same channel in similar recordings)."""
    from svcore.channel import KINDS, anomalies
    S_ = p.S
    from svcore.bytestream import reply_within
    within = {(s_["rid"], s_["name"]): s_.get("params") for s_ in streams}
    rows = [(rid, name, anomalies(sides, timeout=reply_within(*[within.get((rid, n)) for n in name.split(" ↔ ")])))
            for rid, name, sides in channels(streams)]
    if not rows:
        return
    kinds = [k for k in KINDS if any(r["counts"][k] for _i, _n, r in rows)]
    if not kinds:
        p.say(S_["msg_anom_none"])
        return
    files = len({rid for rid, _n, _r in rows}) > 1
    base = rows[0][2]
    def cell(v: int, b: int, first: bool) -> str:
        return str(v) if first or not files or v == b else "%d (%+d)" % (v, v - b)
    out = []
    for k_, (rid, name, r) in enumerate(rows):
        out.append([_name(p.store, rid), " ↔ ".join(shown(x) for x in name.split(" ↔ ")), cell(r["total"], base["total"], k_ == 0)]
                   + [cell(r["byCause"][c], base["byCause"][c], k_ == 0) for c in ("link", "capture", "none")]
                   + [cell(r["counts"][k], base["counts"][k], k_ == 0) for k in kinds])
    p.say(S_["msg_anom_files"].format(n=len({rid for rid, _n, _r in rows}), f=_name(p.store, rows[0][0])) if files else S_["msg_anom"])
    p.say(table(S_["msg_anom_head"] + [S_["msg_anom_k"][k] for k in kinds], out))
    p.say(S_["msg_anom_cause"])
    if files:
        differences(p, [("%s (%s)" % (_name(p.store, rid), name) if len(rows) > len({x for x, _n, _r in rows}) else _name(p.store, rid), r)
                        for rid, name, r in rows])


def differences(p: Part, rows: List[Tuple[str, Dict]]):
    """CH10: what differs between the files (svcore/channel.compare_files) - a file that stands out, the patterns that
    changed; each a line, a file that stands out also a highlight."""
    from svcore.channel import compare_files
    S_ = p.S
    c = compare_files(rows)
    lines = []
    for x in c["standsOut"]:
        lines.append(S_["msg_cmp_out"].format(file=x["file"], n=x["value"], kind=S_["msg_anom_k"][x["kind"]], o=fmt(x["others"])))
        p.hl("warn", 3 + x["value"] - x["others"], S_["msg_cmp_out"].format(file=x["file"], n=x["value"], kind=S_["msg_anom_k"][x["kind"]],
                                                                         o=fmt(x["others"])).replace("**", ""))
    for x in c["patterns"]:
        w = x["what"]
        args = dict(file=x["file"], dir=x["dir"], t=hexb(x["type"]) if "type" in x else "", v=x.get("value"), o=x.get("others"), n=x.get("count"))
        if w in ("rate",):
            args.update(v=fmt(x["value"]), o=fmt(x["others"]))
        if w == "latency":
            args.update(v="%.3g" % (x["value"] * 1000), o="%.3g" % (x["others"] * 1000), r=hexb(x["reply"]))
        lines.append(S_["msg_cmp_" + w].format(**args))
    if lines:
        p.say(S_["msg_cmp"])
        p.say("\n".join("- " + ln for ln in lines))


def structure(r: Dict, S_: Dict[str, Any], s_: Optional[Dict] = None) -> List[List[str]]:
    """The packet's parts: the fixed header, the length / type bytes, the payload (per type), the checksum. `s_`: the
    stream, for its types' names (without it the type bytes in hex - the framing alone)."""
    from svcore.bytestream import ck_len
    tn = (lambda v: tname(s_, v)) if s_ else hexb
    F, W = S_["msg_f"], S_["msg_w"]
    rule, toff, cs = r["rule"], r["typeOffset"], r["checksum"]
    k = ck_len(cs["scheme"]) if cs else 0
    hl = len(r["header"].split())
    rows = [[F["header"], "0–%d" % (hl - 1), W["header"].format(h=r["header"])]] if hl else []
    if rule["how"] == "packets":                          # MS2: a stuffed link
        rows.insert(0, ["", "", W["stuffed"].format(kind=rule["kind"].upper())])
    fields = []
    if rule["how"] == "length":
        n2 = int(rule.get("size", 1))
        fields.append((rule["off"], [F["length"], str(rule["off"]) if n2 == 1 else "%d–%d" % (rule["off"], rule["off"] + n2 - 1),
                                     W["length"].format(a=rule["add"]) if n2 == 1 else W["length2"].format(n=n2, o="LSB" if rule.get("endian", "le") == "le" else "MSB", a=rule["add"])]))
    if toff is not None:
        kinds = ", ".join(tn(x["type"]) for x in sorted(r["types"], key=lambda x: x["type"]))
        fields.append((toff, [F["type"], str(toff), W["type_len" if rule["how"] == "type" else "type"].format(n=len(r["types"]), list=kinds)]))
    fields.sort()
    rows += [f for _o, f in fields]
    start = max([hl - 1] + [o for o, _f in fields]) + 1
    lens = sorted({L for x in r["types"] for L in x["lengths"]})
    if len(lens) == 1:
        rows.append([F["payload"], "%d–%d" % (start, lens[0] - k - 1), nw(S_, "msg_n_bytes", lens[0] - k - start)])
    else:
        per = ", ".join(S_["msg_per"].format(t=tn(x["type"]) if toff is not None else "?", bytes=nw(S_, "msg_n_bytes", x["lengths"][0] - k - start))
                        for x in sorted(r["types"], key=lambda x: x["type"]))
        rows.append([F["payload"], "%d…" % start, W["payload"].format(list=per)])
    if cs:
        a = 2 if cs["over"].startswith("without") else 0
        rows.append([F["checksum"], S_["msg_last"][k - 1], W["checksum"].format(s=cs["scheme"], a=a)])
    else:
        rows.append([F["checksum"], "—", W["none"]])
    if rule["how"] == "fixed":
        rows.append(["", "", W["fixed"].format(bytes=nw(S_, "msg_n_bytes", rule["len"]))])
    return rows


def byte_streams(store, rid: str, defs: Optional[Sequence[Dict]] = None) -> List[str]:
    """The names of a file's signals that are byte streams (the overview leaves their statistics out)."""
    out: List[str] = []
    for s_ in find_streams(store, [rid], defs):
        out += [i.split("/", 1)[1] for i in s_["ids"]]
    return out
