"""MS7 (owner, 2026-12-09: "pcap / pcapng and a raw .bin dump as input"): bytes captured off a network or a wire,
opened like any recording - each stream a signal of bytes for the Messages panel to frame and decode.

    .pcap / .pcapng / .cap   a network capture (Wireshark, tcpdump): every UDP and TCP stream (source -> destination
                             port) a signal of its payload bytes, each byte at its packet's time (a packet arrives
                             whole: a message's duration inside one is 0). Ethernet (VLAN tags too), raw IP, Linux
                             cooked (SLL / SLL2) and loopback; IPv4 and IPv6. Other packets are counted, not read.
    .bin (not an ArduPilot log), .raw, .dump
                             a raw dump of a wire, nothing but bytes: one signal `byte`, timed as the line would send it
                             (115200 baud, 10 bits a byte) - a raw dump has no times, so durations and rates read in
                             that scale and the load report says so.

Pure Python (struct): no new dependency."""
import os
import struct
from typing import Dict, List, Optional, Tuple

import numpy as np

RAW_BAUD = 115200


class CaptureError(ValueError):
    """A capture that cannot be read - said with what to do."""


def _blocks_pcapng(data: bytes):
    """(interface's link type, time [s], packet bytes) for every packet of a pcapng file."""
    i, n = 0, len(data)
    ifaces: List[Tuple[int, float]] = []                  # (link type, seconds per tick)
    end = "<"
    while i + 12 <= n:
        btype = struct.unpack_from(end + "I", data, i)[0]
        if btype == 0x0A0D0D0A:                           # section header: its byte order
            bom = data[i + 8:i + 12]
            end = "<" if bom == b"\x4d\x3c\x2b\x1a" else ">"
            ifaces = []
        blen = struct.unpack_from(end + "I", data, i + 4)[0]
        if blen < 12 or i + blen > n:
            break
        body = data[i + 8:i + blen - 4]
        if btype == 1:                                    # interface description: link type, its time resolution
            link = struct.unpack_from(end + "H", body, 0)[0]
            res = 1e-6
            j = 8
            while j + 4 <= len(body):
                code, ln = struct.unpack_from(end + "HH", body, j)
                if code == 0:
                    break
                if code == 9 and ln >= 1:                 # if_tsresol: 10^-x or 2^-x
                    v = body[j + 4]
                    res = 2.0 ** -(v & 0x7F) if v & 0x80 else 10.0 ** -v
                j += 4 + ((ln + 3) & ~3)
            ifaces.append((link, res))
        elif btype == 6 and ifaces is not None:           # enhanced packet
            iid, hi, lo, cap = struct.unpack_from(end + "IIII", body, 0)
            if iid < len(ifaces):
                link, res = ifaces[iid]
                yield link, ((hi << 32) | lo) * res, body[20:20 + cap]
        elif btype == 3 and ifaces:                       # simple packet: no time - the previous one's
            plen = struct.unpack_from(end + "I", body, 0)[0]
            yield ifaces[0][0], None, body[4:4 + plen]
        i += blen


def _blocks_pcap(data: bytes):
    magic = data[:4]
    table = {b"\xd4\xc3\xb2\xa1": ("<", 1e-6), b"\xa1\xb2\xc3\xd4": (">", 1e-6),
             b"\x4d\x3c\xb2\xa1": ("<", 1e-9), b"\xa1\xb2\x3c\x4d": (">", 1e-9)}
    end, res = table[magic]
    link = struct.unpack_from(end + "I", data, 20)[0] & 0x0FFFFFFF
    i = 24
    while i + 16 <= len(data):
        sec, frac, cap, _orig = struct.unpack_from(end + "IIII", data, i)
        i += 16
        if i + cap > len(data):
            break
        yield link, sec + frac * res, data[i:i + cap]
        i += cap


def _ip(link: int, p: bytes) -> Optional[bytes]:
    """The IP packet inside a link-layer frame (None: not IP)."""
    if link == 1:                                         # Ethernet, VLAN tags skipped
        if len(p) < 14:
            return None
        et, off = struct.unpack_from(">H", p, 12)[0], 14
        while et in (0x8100, 0x88A8) and len(p) >= off + 4:
            et, off = struct.unpack_from(">H", p, off + 2)[0], off + 4
        return p[off:] if et in (0x0800, 0x86DD) else None
    if link in (101, 12, 14, 228, 229):                   # raw IP
        return p
    if link == 113:                                       # Linux cooked (SLL)
        return p[16:] if len(p) >= 16 and struct.unpack_from(">H", p, 14)[0] in (0x0800, 0x86DD) else None
    if link == 276:                                       # SLL2
        return p[20:] if len(p) >= 20 and struct.unpack_from(">H", p, 0)[0] in (0x0800, 0x86DD) else None
    if link in (0, 108):                                  # loopback: a 4-byte address family
        return p[4:]
    return None


def _transport(ip: bytes) -> Optional[Tuple[str, str, int, str, int, bytes]]:
    """(protocol, source, its port, destination, its port, payload) of a UDP / TCP packet."""
    if not ip:
        return None
    v = ip[0] >> 4
    if v == 4 and len(ip) >= 20:
        ihl = (ip[0] & 0x0F) * 4
        total = struct.unpack_from(">H", ip, 2)[0]
        proto = ip[9]
        frag = struct.unpack_from(">H", ip, 6)[0] & 0x1FFF
        if frag:                                          # a later fragment: no ports in it
            return None
        src, dst = ".".join(map(str, ip[12:16])), ".".join(map(str, ip[16:20]))
        seg = ip[ihl:total] if total >= ihl else ip[ihl:]
    elif v == 6 and len(ip) >= 40:
        proto = ip[6]
        plen = struct.unpack_from(">H", ip, 4)[0]
        src, dst = ip[8:24].hex(), ip[24:40].hex()
        seg = ip[40:40 + plen]
    else:
        return None
    if proto == 17 and len(seg) >= 8:
        sp, dp = struct.unpack_from(">HH", seg, 0)
        return "udp", src, sp, dst, dp, seg[8:]
    if proto == 6 and len(seg) >= 20:
        sp, dp = struct.unpack_from(">HH", seg, 0)
        return "tcp", src, sp, dst, dp, seg[(seg[12] >> 4) * 4:]
    return None


def read_capture(path: str) -> Tuple[Dict[str, Tuple[np.ndarray, np.ndarray]], Dict]:
    """Every UDP / TCP stream of a capture: {"udp 14550>14555": (t, bytes)}, and the counts."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] == b"\x0a\x0d\x0d\x0a":
        packets = _blocks_pcapng(data)
    elif data[:4] in (b"\xd4\xc3\xb2\xa1", b"\xa1\xb2\xc3\xd4", b"\x4d\x3c\xb2\xa1", b"\xa1\xb2\x3c\x4d"):
        packets = _blocks_pcap(data)
    else:
        raise CaptureError("%s is not a pcap / pcapng capture (save it from Wireshark as pcap or pcapng)." % os.path.basename(path))
    flows: Dict[Tuple, Tuple[List[float], List[bytes]]] = {}
    other, last_t, seen = 0, 0.0, set()
    for link, t, p in packets:
        t = last_t if t is None else t
        last_t = t
        tr = _transport(_ip(link, p) or b"")
        if tr is None:
            other += 1
            continue
        proto, src, sp, dst, dp, pay = tr
        if not pay:
            continue
        if proto == "tcp":                                # a TCP segment seen twice (a retransmission): once
            key_ = (src, sp, dst, dp, hash(pay), round(t, 3))
            if key_ in seen:
                continue
            seen.add(key_)
        fl = flows.setdefault((proto, src, sp, dst, dp), ([], []))
        fl[0].append(t)
        fl[1].append(pay)
    if not flows:
        raise CaptureError("%s has no UDP or TCP data (%d other packets)." % (os.path.basename(path), other))
    t0 = min(fl[0][0] for fl in flows.values())
    ports = [(k[2], k[4]) for k in flows]
    out: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
    report: Dict = {"streams": [], "otherPackets": other, "start": t0}
    for (proto, src, sp, dst, dp), (ts, pays) in sorted(flows.items(), key=lambda kv: kv[1][0][0]):
        name = "%s %d>%d" % (proto, sp, dp)
        if ports.count((sp, dp)) > 1:                     # the same ports between other hosts: their addresses too
            name = "%s %s:%d>%s:%d" % (proto, src, sp, dst, dp)
        lens = np.fromiter((len(x) for x in pays), dtype=np.int64, count=len(pays))
        t = np.repeat(np.asarray(ts, dtype=np.float64) - t0, lens)
        b = np.frombuffer(b"".join(pays), dtype=np.uint8).astype(np.float64)
        out[name] = (t, b)
        report["streams"].append({"name": name, "packets": len(pays), "bytes": int(lens.sum()), "from": "%s:%d" % (src, sp), "to": "%s:%d" % (dst, dp)})
    return out, report


def load_capture(path: str, name: str):
    """A capture as a recording: a byte signal per stream (each with its own time)."""
    from svcore.models import Run, Signal
    flows, report = read_capture(path)
    first = next(iter(flows.values()))
    run = Run(file_path=path, csv_display_name=name, time=first[0],
              signals={k: Signal(name=k, data=b, time=t) for k, (t, b) in flows.items()})
    run.compute_metadata()
    run.import_settings = {**(run.import_settings or {}), "format": "capture"}
    return run, report


def load_raw(path: str, name: str, baud: int = RAW_BAUD):
    """A raw dump: one signal of bytes, timed as the line would send them (no times in the file)."""
    from svcore.models import Run, Signal
    b = np.fromfile(path, dtype=np.uint8)
    if not len(b):
        raise CaptureError("%s is empty." % os.path.basename(path))
    t = np.arange(len(b), dtype=np.float64) * (10.0 / baud)
    run = Run(file_path=path, csv_display_name=name, time=t, signals={"byte": Signal(name="byte", data=b.astype(np.float64))})
    run.compute_metadata()
    run.import_settings = {**(run.import_settings or {}), "format": "rawbytes"}
    return run, {"bytes": int(len(b)), "timedAs": "%d baud (a raw dump has no times)" % baud}
