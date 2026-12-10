"""MS2 (owner, 2026-12-09): byte stuffing undone before the messages are framed - SLIP (RFC 1055), HDLC-like (7E flags,
7D escapes: PPP, many radios) and COBS (00 between packets). A stuffed link has no header to find: its delimiter is
where a message ends, and its escapes change the bytes inside (a header search or a checksum over the raw bytes fails).

  unstuff(t, b, kind)  the bytes as sent (delimiters gone, escapes undone), each with the time of the first raw byte
                       it came from, and the packets as (start, length) in them - a packet whose stuffing is broken (an
                       escape with nothing valid after it, a COBS chain that does not end on its 00) is kept and marked,
                       so it is counted as a broken message, never dropped silently
  found(b)             the kind the stream itself shows, else None: its delimiter recurs, every escape is a valid one
                       (at least one seen - SLIP / HDLC) or every COBS chain lands on its 00

Pure: arrays in, arrays out."""
from typing import List, Optional, Tuple

import numpy as np

KINDS = ("slip", "hdlc", "cobs")
_SLIP = (0xC0, 0xDB, {0xDC: 0xC0, 0xDD: 0xDB})


def _escaped(t: np.ndarray, b: np.ndarray, delim: int, esc: int, valid: np.ndarray, value: np.ndarray):
    """SLIP / HDLC: the delimiter ends a packet; ESC x stands for value[x] (valid[x]: x may follow ESC)."""
    n = len(b)
    isdel = b == delim
    isesc = (b == esc) & ~isdel
    nxt = np.r_[b[1:], delim].astype(np.int64)
    bad_esc = isesc & ~valid[nxt]                        # ESC at a packet's end, or followed by a byte it cannot stand for
    after = np.zeros(n, dtype=bool)
    after[1:] = isesc[:-1]
    val = b.astype(np.int64).copy()
    val[after] = value[val[after]]
    keep = ~isdel & ~isesc
    pid = np.cumsum(isdel)                               # which packet each byte is in
    badp = np.zeros(int(pid[-1]) + 2 if n else 1, dtype=bool)
    badp[pid[bad_esc]] = True
    return _packets(t[keep], val[keep].astype(np.uint8), pid[keep], badp), int(isesc.sum()), int(bad_esc.sum())


def _packets(t: np.ndarray, v: np.ndarray, pid: np.ndarray, badp: np.ndarray):
    if not len(v):
        z = np.zeros(0, dtype=np.int64)
        return t, v, (z, z, np.zeros(0, dtype=bool))
    cut = np.flatnonzero(np.diff(pid)) + 1
    starts = np.r_[0, cut].astype(np.int64)
    lens = np.diff(np.r_[starts, len(v)]).astype(np.int64)
    return t, v, (starts, lens, badp[pid[starts]])


def _cobs(t: np.ndarray, b: np.ndarray):
    """COBS: each packet ends at 00; inside it a code byte k says k - 1 data bytes follow, then a 00 (none after FF or at
    the packet's end). Every 00 put back takes the time of the code byte standing in its place."""
    zs = np.flatnonzero(b == 0)
    bounds = np.r_[-1, zs]
    out_v: List[int] = []
    out_t: List[float] = []
    starts, lens, bad = [], [], []
    raw = b.tobytes()
    for a, e in zip(bounds[:-1] + 1, bounds[1:]):     # a packet: raw[a:e], its 00 at e (a tail with no 00: left out)
        if e <= a:
            continue
        s0, i, broken = len(out_v), int(a), False
        while i < e:
            k = raw[i]
            if i + k > e:                                # the chain runs past the 00: broken
                out_v.extend(raw[i + 1:e])
                out_t.extend(t[i + 1:e].tolist())
                broken = True
                break
            out_v.extend(raw[i + 1:i + k])
            out_t.extend(t[i + 1:i + k].tolist())
            i += k
            if k < 0xFF and i < e:
                out_v.append(0)
                out_t.append(float(t[i]))                # the 00 stands where the next code byte is
        starts.append(s0)
        lens.append(len(out_v) - s0)
        bad.append(broken)
    return (np.asarray(out_t, dtype=np.float64), np.asarray(out_v, dtype=np.uint8),
            (np.asarray(starts, dtype=np.int64), np.asarray(lens, dtype=np.int64), np.asarray(bad, dtype=bool)))


def unstuff(t: np.ndarray, b: np.ndarray, kind: str):
    """(t, bytes, (starts, lengths, broken)) of the bytes as sent; packets of no byte left out (two delimiters)."""
    t = np.asarray(t, dtype=np.float64)
    b = np.asarray(b, dtype=np.uint8)
    if kind == "cobs":
        tt, vv, (s, L, bad) = _cobs(t, b)
    elif kind in ("slip", "hdlc"):
        if kind == "slip":
            delim, esc, m = _SLIP
            valid = np.zeros(257, dtype=bool)
            value = np.arange(257, dtype=np.int64)
            for k_, v_ in m.items():
                valid[k_], value[k_] = True, v_
        else:                                            # HDLC: 7D x = x ^ 20 (a flag, an escape or a control char)
            delim, esc = 0x7E, 0x7D
            value = np.arange(257, dtype=np.int64) ^ 0x20
            valid = (value == 0x7E) | (value == 0x7D) | (value < 0x20)
            valid[256] = False
        (tt, vv, (s, L, bad)), _n, _b = _escaped(t, b, delim, esc, valid, value)
    else:
        raise ValueError("Unknown stuffing \"%s\": use one of %s." % (kind, ", ".join(KINDS)))
    keep = L > 0
    return tt, vv, (s[keep], L[keep], bad[keep])


def found(b: np.ndarray) -> Optional[str]:
    """The stuffing the stream shows by itself: its delimiter makes >= 8 packets of >= 3 bytes on average, and its
    escapes are all valid with at least one seen (SLIP / HDLC), or 95 % of its COBS chains land on their 00; the
    packets' lengths repeat (messages, not chance); never a quantity that moves in small steps."""
    b = np.asarray(b, dtype=np.uint8)
    n = len(b)
    if n < 32 or np.mean(np.abs(np.diff(b.astype(np.int64))) <= 2) >= 0.9 or len(np.unique(b)) < 16:
        return None                                      # too short, a quantity in small steps or a few states: not bytes
    best: Optional[Tuple[float, str]] = None
    for kind, delim, esc in (("slip", 0xC0, 0xDB), ("hdlc", 0x7E, 0x7D), ("cobs", 0x00, None)):
        d = int(np.count_nonzero(b == delim))
        if d < 8 or n / d < 3 or n / d > 2048:
            continue
        _t, _v, (s, L, bad) = unstuff(np.zeros(n), b, kind)
        if len(s) < 8:
            continue
        # messages, not chance: their lengths repeat (at most 32 lengths make 90 % of the packets)
        _v, c = np.unique(L, return_counts=True)
        if np.sort(c)[::-1][:32].sum() < 0.9 * len(L):
            continue
        share = 1.0 - float(np.mean(bad))
        if esc is not None:
            seen = int(np.count_nonzero(b == esc))
            if seen == 0 or share < 0.98:
                continue
        elif share < 0.95:
            continue
        if best is None or share > best[0]:
            best = (share, kind)
    return best[1] if best else None
