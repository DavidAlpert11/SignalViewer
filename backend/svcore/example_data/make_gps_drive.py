"""EX (owner, 2026-12-09): the GPS receiver's example as a short story - a car's receiver on a city drive passes under a
bridge: the satellites drop, the HDOP rises, the fix is lost for 4 s, and when it comes back the position jumps off the
road (multipath) before it settles. Written beside the older receiver.nmea / receiver_uart.csv (test fixtures, left as
they are):

    city_drive.nmea          the receiver's NMEA output as it was logged: GGA / RMC 5 Hz, VTG / GSA / GSV 1 Hz, and
                             $PRCVS 1 Hz - the maker's own status sentence (mean C/N0, a jamming indicator, the antenna),
                             which the NMEA reader does not know (counted, not read)
    city_drive_uart.csv      the same receiver's serial port byte by byte (time, rx_byte; 38400 baud) for the minute
                             around the bridge - on the drive's own clock. *Decode as messages* proposes NMEA and reads
                             $PRCVS by place: its C/N0 falls under the bridge while the jamming indicator stays low (the
                             sky was blocked, nobody jammed it); one sentence has a bit error on the wire (checksum)
    city_drive.checks.json   the receiver's requirements (satellites, HDOP, a valid fix, the altitude's rate, the speed)
    city_drive.template.json / .he.json   the example's layout (tabs, the map's object, the written report)
    city_drive_report.md / .he.md          the same report text, for `signalviewer-cli report --doc`

The answer: the fix is lost 71.0 - 75.0 s; from 64 s the satellites fall from 12 to 7 and the HDOP passes 2.5 by ~69 s; at 75.0 s
the position comes back ~30 m off the road and the altitude ~15 m high, both settling by ~82 s.
Deterministic (a fixed seed, fixed number formats).    python tools/make_gps_drive.py [folder]
"""
import json
import math
import os
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

SEED = 20261209
LAT0, LON0, R_EARTH = 32.0650, 34.7850, 6378137.0
DT = 0.2                                    # GGA / RMC at 5 Hz
T_PARK0, T_PARK1 = 3.0, 4.0                 # parked before, parked after (s)
BRIDGE = (71.0, 75.0)                       # the fix lost (under the bridge)
APPROACH, SETTLED = 64.0, 82.0              # the sky narrows from; the position settled by
UART = (50.0, 110.0)                        # the serial port's capture
BAUD = 38400
BAD_ON_WIRE = 61.2                          # one GGA with a bit error on the serial port (the .nmea has it right)
ROUTE = [(150, 90), (220, -90), (260, 0), (240, 90), (170, -90), (200, 0)]   # (straight m, turn deg after it); R 15 m
RADIUS = 15.0
STOP = (95.0, 8.0)                          # a red light 95 m into the third leg: the car waits 8 s (~53 - 61 s)
NAMES = ("city_drive.nmea", "city_drive_uart.csv")


# ------------------------------------------------------------------------------------------------ the drive

def _path(ds: float = 0.25) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """x (east), y (north), heading (rad from north) and the curvature limit's radius (inf on a straight) every ds m."""
    xs, ys, hs, rs = [0.0], [0.0], [math.radians(20.0)], [math.inf]
    for length, turn in ROUTE:
        for _ in range(int(round(length / ds))):
            h = hs[-1]
            xs.append(xs[-1] + ds * math.sin(h))
            ys.append(ys[-1] + ds * math.cos(h))
            hs.append(h)
            rs.append(math.inf)
        if turn:
            n = int(round(abs(math.radians(turn)) * RADIUS / ds))
            dh = math.radians(turn) / n
            for _ in range(n):
                h = hs[-1] + dh
                xs.append(xs[-1] + ds * math.sin(h))
                ys.append(ys[-1] + ds * math.cos(h))
                hs.append(h)
                rs.append(RADIUS)
    return np.array(xs), np.array(ys), np.array(hs), np.array(rs)


def _profile(ds: float = 0.25):
    """The speed along the path: 50 km/h at most, a corner at 2.5 m/s^2 sideways, 2 m/s^2 up, 3 down, a red light."""
    x, y, h, r = _path(ds)
    n = len(x)
    vlim = np.minimum(13.9, np.sqrt(2.5 * r))
    stop_i = int((ROUTE[0][0] + ROUTE[1][0] + 2 * RADIUS * math.pi / 2 + STOP[0]) / ds)
    vlim[stop_i] = 0.0
    vlim[0] = vlim[-1] = 0.0
    v = vlim.copy()
    for i in range(n - 2, -1, -1):                       # brake in time for what is ahead
        v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * 3.0 * ds))
    for i in range(1, n):                                # and accelerate no faster than 2 m/s^2
        v[i] = min(v[i], math.sqrt(v[i - 1] ** 2 + 2 * 2.0 * ds))
    # time along the path (the mean speed over each step; a step from or to rest by its own acceleration)
    vm = np.maximum((v[1:] + v[:-1]) / 2, 0.05)
    dt = ds / vm
    t = np.concatenate([[0.0], np.cumsum(dt)])
    t = t + T_PARK0
    t[stop_i:] += STOP[1]                                # waits at the light
    return t, x, y, h, v, stop_i


def truth(times: np.ndarray) -> Dict[str, np.ndarray]:
    """The car's true east, north (m), altitude (m), speed (m/s) and course (deg) at these times."""
    t, x, y, h, v, stop_i = _profile()
    tt = np.asarray(times, dtype=np.float64)
    # at the light the car stands: t jumps by the dwell at stop_i - interpolate on the time, which holds the place
    tk = np.concatenate([t[:stop_i], [t[stop_i] - STOP[1]], t[stop_i:]])
    pk = np.concatenate([np.arange(stop_i), [stop_i], np.arange(stop_i, len(t))]).astype(np.float64)
    i = np.interp(tt, tk, pk)
    s = i * 0.25
    e = np.interp(i, np.arange(len(x)), x)
    nn = np.interp(i, np.arange(len(y)), y)
    hd = np.interp(i, np.arange(len(h)), h)
    sp = np.interp(i, np.arange(len(v)), v)
    sp = np.where((tt < T_PARK0) | (tt > t[-1]) | ((tt > t[stop_i] - STOP[1]) & (tt < t[stop_i])), 0.0, sp)
    alt = 24.0 + 3.0 * np.sin(s / 300.0) - 4.0 * np.exp(-((tt - 73.0) / 2.5) ** 2)     # the road dips under the bridge
    return {"e": e, "n": nn, "alt": alt, "v": sp, "course": np.degrees(hd) % 360.0}


def duration() -> float:
    t, *_ = _profile()
    return float(math.ceil((t[-1] + T_PARK1) / DT) * DT)


def _ramp(t: np.ndarray, t0: float, t1: float) -> np.ndarray:
    return np.clip((t - t0) / (t1 - t0), 0.0, 1.0)


def receiver(times: np.ndarray) -> Dict[str, np.ndarray]:
    """What the receiver reports at each GGA epoch: lat / lon / alt (NaN without a fix), satellites used, HDOP (NaN
    without a fix), fix quality, C/N0, jamming indicator."""
    rng = np.random.default_rng(SEED)
    tr = truth(times)
    t = times
    under = (t >= BRIDGE[0]) & (t < BRIDGE[1])
    narrow = _ramp(t, APPROACH, BRIDGE[0])                   # 0 -> 1 as the sky narrows before the bridge
    back = np.where(t >= BRIDGE[1], np.exp(-(t - BRIDGE[1]) / 2.2), 0.0)    # 1 -> 0 after it
    sats = 12 + np.round(np.sin(t / 37.0)) - np.round(5 * narrow * (t < BRIDGE[0])) - np.round(7 * back)
    sats = np.where(under, np.maximum(0, 3 - np.floor((t - BRIDGE[0]) * 1.5)), sats)
    hdop = 0.75 + 0.08 * np.sin(t / 23.0) + 2.3 * narrow ** 2 * (t < BRIDGE[0]) + 3.6 * back
    fix = np.where(sats >= 8, 2, 1)
    fix = np.where(under, 0, fix)
    # the position error: a slow wander (Gauss-Markov, 0.6 m), larger with the HDOP; the multipath jump after the bridge
    k = len(t)
    a = math.exp(-DT / 20.0)
    w = rng.normal(0.0, 0.6 * math.sqrt(1 - a * a), size=(k, 3))
    err = np.zeros((k, 3))
    for i in range(1, k):
        err[i] = a * err[i - 1] + w[i]
    err *= (hdop / 0.8)[:, None]
    hd = np.radians(tr["course"])
    side = np.stack([np.cos(hd), -np.sin(hd)], axis=1)         # to the left of the road (east, north)
    jump = 31.0 * back
    e = tr["e"] + err[:, 0] + jump * side[:, 0]
    n = tr["n"] + err[:, 1] + jump * side[:, 1]
    alt = tr["alt"] + 1.6 * err[:, 2] + 22.0 * back
    lat = LAT0 + np.degrees(n / R_EARTH)
    lon = LON0 + np.degrees(e / (R_EARTH * math.cos(math.radians(LAT0))))
    nan = np.where(under, np.nan, 1.0)
    cn0 = 41.0 + 0.6 * np.sin(t / 11.0) - 9.0 * narrow * (t < BRIDGE[0]) - 27.0 * under - 14.0 * back
    jam = 11.0 + 2.0 * np.sin(t / 5.3)
    return {"lat": lat * nan, "lon": lon * nan, "alt": alt * nan, "sats": sats, "hdop": hdop * nan, "fix": fix,
            "v": tr["v"], "course": tr["course"], "cn0": cn0, "jam": jam, "under": under}


# ------------------------------------------------------------------------------------------------ NMEA

def _cs(body: str) -> str:
    x = 0
    for c in body:
        x ^= ord(c)
    return "%02X" % x


def _s(body: str) -> str:
    return "$%s*%s" % (body, _cs(body))


def _hms(t: float) -> str:
    s = 14 * 3600 + 25 * 60 + t
    return "%02d%02d%05.2f" % (int(s // 3600), int(s % 3600 // 60), s % 60)


def _deg(v: float, lat: bool) -> Tuple[str, str]:
    a = abs(v)
    d = int(a)
    m = (a - d) * 60
    return (("%02d%08.5f" if lat else "%03d%08.5f") % (d, m)), (("N" if v >= 0 else "S") if lat else ("E" if v >= 0 else "W"))


# the satellites the receiver tracks (PRN, elevation, azimuth); the first `sats` of them are used
SKY = [(5, 62, 41), (13, 48, 300), (15, 71, 182), (18, 35, 96), (20, 27, 221), (23, 55, 135), (24, 18, 18), (25, 40, 262),
       (26, 22, 330), (29, 66, 76), (31, 12, 155), (32, 30, 200), (10, 9, 290), (12, 6, 60)]


def sentences() -> List[Tuple[float, str]]:
    """(time on the drive's clock, sentence) of the whole drive, in the order the receiver wrote them."""
    T = duration()
    times = np.round(np.arange(0.0, T + 1e-9, DT), 6)
    rx = receiver(times)
    out: List[Tuple[float, str]] = []
    for i, t in enumerate(times):
        t = float(t)
        sats, fix = int(rx["sats"][i]), int(rx["fix"][i])
        v_kn, crs = float(rx["v"][i]) / 0.514444, float(rx["course"][i])
        if rx["under"][i]:
            gga = "GNGGA,%s,,,,,0,%02d,,,M,,M,," % (_hms(t), sats)
            rmc = "GNRMC,%s,V,,,,,,,091226,,,N" % _hms(t)
        else:
            la, ns = _deg(float(rx["lat"][i]), True)
            lo, ew = _deg(float(rx["lon"][i]), False)
            gga = "GNGGA,%s,%s,%s,%s,%s,%d,%02d,%.1f,%.1f,M,18.4,M,%s,%s" % (
                _hms(t), la, ns, lo, ew, fix, sats, float(rx["hdop"][i]), float(rx["alt"][i]),
                "1.2" if fix == 2 else "", "0131" if fix == 2 else "")
            rmc = "GNRMC,%s,A,%s,%s,%s,%s,%.2f,%.1f,091226,,,%s" % (_hms(t), la, ns, lo, ew, v_kn, crs, "D" if fix == 2 else "A")
        out.append((t, _s(gga)))
        out.append((t + 0.02, _s(rmc)))
        if i % 5 == 0:
            h = float(rx["hdop"][i])
            if rx["under"][i]:
                vtg = "GNVTG,,T,,M,,N,,K,N"
                gsa = "GNGSA,A,1,,,,,,,,,,,,,,,"                     # no fix: no DOP
            else:
                vtg = "GNVTG,%.1f,T,,M,%.2f,N,%.2f,K,%s" % (crs, v_kn, v_kn * 1.852, "D" if fix == 2 else "A")
                used = [p for p, _e, _a in SKY[:sats]][:12]
                v_ = 1.45 * h
                gsa = "GNGSA,A,%d,%s,%.1f,%.1f,%.1f" % (3 if sats >= 4 else 2, ",".join(["%02d" % p for p in used] + [""] * (12 - len(used))),
                                                     math.hypot(h, v_), h, v_)
            out.append((t + 0.04, _s(vtg)))
            out.append((t + 0.06, _s(gsa)))
            seen = SKY[:min(len(SKY), sats + 2)]
            cn0 = float(rx["cn0"][i])
            groups = [seen[k:k + 4] for k in range(0, len(seen), 4)] or [[]]
            for g_i, g in enumerate(groups):
                body = "GPGSV,%d,%d,%02d" % (len(groups), g_i + 1, len(seen))
                for p, el, az in g:
                    body += ",%02d,%02d,%03d,%02d" % (p, el, az, max(0, round(cn0 - 6 + el / 9)))
                out.append((t + 0.08 + 0.01 * g_i, _s(body)))
            out.append((t + 0.13, _s("PRCVS,%.1f,%d,1" % (cn0, round(float(rx["jam"][i]))))))
    return out


def _uart_rows(ss: List[Tuple[float, str]]) -> List[str]:
    out = ["time,rx_byte"]
    byte_s = 10.0 / BAUD
    free = 0.0
    hit = False
    for t, s in ss:
        if not UART[0] <= t < UART[1]:
            continue
        line = s
        if not hit and t >= BAD_ON_WIRE and s.startswith("$GNGGA"):
            line = s[:20] + chr(ord(s[20]) ^ 0x04) + s[21:]          # one bit flipped on the wire
            hit = True
        at = max(t + 0.005, free)
        for c in (line + "\r\n").encode("ascii"):
            out.append("%.6f,%d" % (at, c))
            at += byte_s
        free = at
    return out


# ------------------------------------------------------------------------------------------------ the checks

CHECKS = {"checks": [
    {"name": "At least 6 satellites in use", "names": {"he": "לפחות 6 לוויינים בשימוש"}, "signal": "GGA.sats", "lo": 6},
    {"name": "HDOP at most 2.5", "names": {"he": "HDOP לכל היותר 2.5"}, "signal": "GGA.hdop", "hi": 2.5},
    {"name": "A valid fix all the way (quality 1 or better)", "names": {"he": "קיבוע תקף לאורך כל הדרך (איכות 1 ומעלה)"}, "signal": "GGA.fix", "lo": 1},
    {"name": "Altitude changes at most 4 m/s (a car on a road)", "names": {"he": "הגובה משתנה לכל היותר 4 מ'/ש' (מכונית על כביש)"}, "kind": "rate", "signal": "GGA.alt", "max": 4},
    {"name": "Speed at most 60 km/h", "names": {"he": "מהירות לכל היותר 60 קמ\"ש"}, "signal": "VTG.speed_kmh", "hi": 60},
    {"name": "Altitude between 0 and 80 m", "names": {"he": "גובה בין 0 ל-80 מ'"}, "signal": "GGA.alt", "lo": 0, "hi": 80},
]}


# ------------------------------------------------------------------------------------------------ the layout

COLORS = {"sats": "#3D8BFD", "hdop": "#E5534B", "alt": "#B083F0", "speed": "#4CC38A", "vtg": "#F2A93B", "inview": "#8B949E",
          "fix": "#F2A93B", "byte": "#3D8BFD", "pdop": "#8B949E", "vdop": "#B083F0"}

WORDS: Dict[str, Dict[str, Any]] = {
    "en": {"name": "A GPS receiver under a bridge", "desc": "A car's GPS receiver on a city drive: the track, the satellites, "
           "the accuracy and the fix - and the same receiver's serial port byte by byte.",
           "slots": {"nmea": "The receiver's NMEA log", "uart": "Its serial port, byte by byte"},
           "tabs": ["The drive", "Under the bridge", "Speed and course", "The serial port"],
           "map": "The track, coloured by HDOP", "sats": "Satellites in use and HDOP", "speed": "Speed", "alt": "Altitude",
           "fix": "Fix quality (GGA) and fix mode (GSA)", "inview": "Satellites: in use and in view", "dop": "Dilution of precision (GSA)",
           "hvs": "HDOP against the satellites in use", "spd2": "Speed: RMC (5 Hz) and VTG (1 Hz)", "crs": "Course: RMC and VTG", "byte": "rx_byte - the serial port's bytes"},
    "he": {"name": "מקלט GPS מתחת לגשר", "desc": "מקלט GPS של מכונית בנסיעה עירונית: המסלול, הלוויינים, הדיוק והקיבוע - "
           "ויציאה הטורית של אותו מקלט, בית אחר בית.",
           "slots": {"nmea": "יומן ה-NMEA של המקלט", "uart": "היציאה הטורית שלו, בית אחר בית"},
           "tabs": ["הנסיעה", "מתחת לגשר", "מהירות וכיוון", "היציאה הטורית"],
           "map": "המסלול, צבוע לפי HDOP", "sats": "לוויינים בשימוש ו-HDOP", "speed": "מהירות", "alt": "גובה",
           "fix": "איכות הקיבוע (GGA) ומצב הקיבוע (GSA)", "inview": "לוויינים: בשימוש ובטווח ראייה", "dop": "מקדמי דיוק (GSA)",
           "hvs": "HDOP מול מספר הלוויינים בשימוש", "spd2": "מהירות: RMC (5 הרץ) ו-VTG (1 הרץ)", "crs": "כיוון התנועה: RMC ו-VTG", "byte": "rx_byte - הבתים ביציאה הטורית"},
}


def _sig(name: str, slot: str = "nmea", color: Optional[str] = None, **kw) -> dict:
    return {"name": name, "slot": slot, **({"color": color} if color else {}), "width": 1.5, **kw}


def _plot(title: str, sigs: Sequence[dict], **kw) -> dict:
    return {"title": title, "signals": list(sigs), **kw}


def template(lang: str) -> dict:
    """The example's layout as a Signal Viewer template (version 2): signals by name from two file slots - it opens on
    these recordings, or on any receiver's NMEA log - and the written report."""
    W = WORDS[lang]
    gps = {"name": "GPS", "kind": "vehicle", "color": "#3D8BFD", "trail": True, "cls": "receiver", "track": "line",
           "roles": {r: {"name": f"GGA.{r}", "slot": "nmea"} for r in ("lat", "lon", "alt")},
           "trackColor": "value", "colorSig": {"name": "GGA.hdop", "slot": "nmea"}}
    lanes = [{"name": "RMC.status", "slot": "nmea"}]
    speed = _sig("VTG.speed_kmh", color=COLORS["speed"])
    tabs = [
        {"name": W["tabs"][0], "rows": 2, "cols": 2, "linkX": True, "colSizes": [1.5, 1], "rowSizes": [1.4, 1], "lanes": lanes, "plots": [
            {"title": W["map"], "mode": "geo", "signals": [], "objects": [gps]},
            _plot(W["sats"], [_sig("GGA.sats", color=COLORS["sats"]), _sig("GGA.hdop", color=COLORS["hdop"], axis="right")]),
            _plot(W["speed"], [speed]),
            _plot(W["alt"], [_sig("GGA.alt", color=COLORS["alt"])])]},
        {"name": W["tabs"][1], "rows": 2, "cols": 2, "linkX": True, "lanes": lanes, "plots": [
            _plot(W["fix"], [_sig("GGA.fix", color=COLORS["fix"]), _sig("GSA.mode", color=COLORS["inview"])]),
            _plot(W["inview"], [_sig("GGA.sats", color=COLORS["sats"]), _sig("GSV.in_view", color=COLORS["inview"])]),
            _plot(W["dop"], [_sig("GSA.hdop", color=COLORS["hdop"]), _sig("GSA.vdop", color=COLORS["vdop"]), _sig("GSA.pdop", color=COLORS["pdop"])]),
            _plot(W["hvs"], [_sig("GGA.hdop", color=COLORS["hdop"])], mode="xy", xSignal="GGA.sats", xSlot="nmea")]},
        {"name": W["tabs"][2], "rows": 2, "cols": 1, "linkX": True, "lanes": lanes, "plots": [
            _plot(W["spd2"], [_sig("RMC.speed", color=COLORS["speed"]), _sig("VTG.speed_kn", color=COLORS["vtg"])]),
            _plot(W["crs"], [_sig("RMC.course", color=COLORS["speed"]), _sig("VTG.course", color=COLORS["vtg"])])]},
        {"name": W["tabs"][3], "rows": 1, "cols": 1, "linkX": True, "plots": [
            _plot(W["byte"], [_sig("rx_byte", "uart", COLORS["byte"], width=1)])]},
    ]
    return {"version": 2, "id": f"gps-city-drive-{lang}", "name": W["name"], "description": W["desc"],
            "slots": [{"id": "nmea", "name": W["slots"]["nmea"], "file": NAMES[0]}, {"id": "uart", "name": W["slots"]["uart"], "file": NAMES[1]}],
            "tabs": tabs, "report": {"v": 1, "text": REPORT[lang]}}


REPORT_EN = r"""# A GPS receiver under a bridge

**The question:** can the receiver's position be trusted under a bridge and just after it?

**The answer:** under it, yes - it said it had no fix (fix void, HDOP up) rather than guess; just after it, no - for a few seconds it reported a confident position 30 m off the road. Weigh the position by its HDOP and satellites, and distrust the first seconds after a fix returns.

## What was recorded

A car's GPS receiver on a {{ duration({GGA.sats}) / 60 :.1f }}-minute city drive: its NMEA output as it was logged (`city_drive.nmea` - position, altitude, speed, satellites, accuracy, at 5 Hz) and, for the minute around a bridge, the same receiver's serial port byte by byte (`city_drive_uart.csv`). Its requirements are in `city_drive.checks.json` beside it.

[[summary]]

## The drive

[[trajectory]]

| | |
|---|---|
| Top speed | {{ max({VTG.speed_kmh [km/h]}) :.0f }} km/h |
| Satellites in use | {{ max({GGA.sats}) :.0f }} at most, {{ min({GGA.sats}) :.0f }} at {{ tmin({GGA.sats}) :.1f }} s |
| HDOP | {{ min({GGA.hdop}) :.1f }} at best, {{ max({GGA.hdop}) :.1f }} at {{ tmax({GGA.hdop}) :.1f }} s |
| Altitude | {{ min({GGA.alt [m]}) :.0f }} - {{ max({GGA.alt [m]}) :.0f }} m |

## The requirements

[[requirements]]

## What happened under the bridge

- **Before it** (from about 64 s) the street narrows between buildings and the bridge's edge: the satellites in use fall from 12 to 7 and the HDOP climbs past 2.5. The receiver drops from a differential fix (quality 2) to a plain one (1).
- **Under it** (71 - 75 s) the sky is gone: no position at all - GGA's fields are empty, RMC says `V` (void), GSA says no fix.
- **After it** the receiver's first fixes use few satellites and the reflections off the bridge: the position jumps about 30 m off the road and the altitude about 15 m up, then both settle within about 7 s. The altitude's rate (a car does not climb 5 m/s) is the requirement that catches it.

[[plot GGA.sats, GGA.hdop | 55..95]]

[[plot GGA.alt | 55..95]]

The fix as a time line - `A` valid, `V` void:

[[states RMC.status]]

## The serial port

The same receiver's bytes for 50 - 110 s, as a logger on its serial port caught them. Decoded as messages they hold the same sentences - and one the NMEA reader skipped: `$PRCVS`, the maker's own status (the mean signal strength C/N0 in dB-Hz, a jamming indicator, the antenna). Its C/N0 falls under the bridge while the jamming indicator stays where it was: the sky was blocked, nobody jammed the receiver. One sentence was damaged on the wire (its checksum does not match). The capture: {{ samples({rx_byte}) :,.0f }} bytes in {{ duration({rx_byte}) :.0f }} s.

[[plot rx_byte | 70..72]]

[[messages rx_byte]]

## Conclusions

- The receiver did what receivers do under a bridge: it said so (fix void, HDOP up) rather than guess - except for the first few seconds after it, when it reported a confident position 30 m off the road.
- Anything that uses this position (a map, a navigation filter) should weigh it by its HDOP and the number of satellites, and distrust the first seconds after a fix comes back.
"""

REPORT_HE = r"""# מקלט GPS מתחת לגשר

**השאלה:** האם אפשר לסמוך על המיקום של המקלט מתחת לגשר ומיד אחריו?

**התשובה:** מתחתיו כן - הוא דיווח שאין לו קיבוע (קיבוע לא תקף, HDOP גבוה) במקום לנחש; מיד אחריו לא - במשך כמה שניות דיווח בביטחון על מיקום 30 מטר מחוץ לכביש. לשקלל את המיקום לפי ה-HDOP ומספר הלוויינים, ולא לסמוך על השניות הראשונות אחרי שהקיבוע חוזר.

## מה הוקלט

מקלט GPS של מכונית בנסיעה עירונית של {{ duration({GGA.sats}) / 60 :.1f }} דקות: פלט ה-NMEA שלו כפי שנרשם (`city_drive.nmea` - מיקום, גובה, מהירות, לוויינים ודיוק, ב-5 הרץ), ובדקה שסביב הגשר גם היציאה הטורית של אותו מקלט, בית אחר בית (`city_drive_uart.csv`). הדרישות שלו נמצאות לידו, בקובץ `city_drive.checks.json`.

[[summary]]

## הנסיעה

[[trajectory]]

| | |
|---|---|
| מהירות מרבית | {{ max({VTG.speed_kmh [km/h]}) :.0f }} קמ"ש |
| לוויינים בשימוש | עד {{ max({GGA.sats}) :.0f }}, ורק {{ min({GGA.sats}) :.0f }} ב-{{ tmin({GGA.sats}) :.1f }} שניות |
| HDOP | {{ min({GGA.hdop}) :.1f }} במיטבו, {{ max({GGA.hdop}) :.1f }} ב-{{ tmax({GGA.hdop}) :.1f }} שניות |
| גובה | {{ min({GGA.alt [m]}) :.0f }} - {{ max({GGA.alt [m]}) :.0f }} מטר |

## הדרישות

[[requirements]]

## מה קרה מתחת לגשר

- **לפניו** (בערך מ-64 שניות) הרחוב נעשה צר בין הבניינים ושפת הגשר: מספר הלוויינים בשימוש יורד מ-12 ל-7, וה-HDOP עולה מעל 2.5. המקלט עובר מקיבוע דיפרנציאלי (איכות 2) לקיבוע רגיל (1).
- **מתחתיו** (71 - 75 שניות) אין שמיים: אין מיקום בכלל - השדות של GGA ריקים, RMC מדווח `V` (לא תקף), ו-GSA מדווח שאין קיבוע.
- **אחריו** הקיבועים הראשונים נשענים על מעט לוויינים ועל החזרים מהגשר: המיקום קופץ כ-30 מטר הצידה מהכביש והגובה עולה בכ-15 מטר, ושניהם מתייצבים תוך כ-7 שניות. הדרישה על קצב שינוי הגובה (מכונית לא מטפסת 5 מטר בשנייה) היא זו שתופסת את זה.

[[plot GGA.sats, GGA.hdop | 55..95]]

[[plot GGA.alt | 55..95]]

הקיבוע כציר זמן - `A` תקף, `V` לא תקף:

[[states RMC.status]]

## היציאה הטורית

הבתים של אותו מקלט בין 50 ל-110 שניות, כפי שרשם אותם רשם שהיה מחובר ליציאה הטורית שלו. כשמפענחים אותם כהודעות מתקבלים אותם משפטים - ועוד אחד שקורא ה-NMEA דילג עליו: `$PRCVS`, משפט הסטטוס של היצרן (עוצמת האות הממוצעת C/N0 ב-dB-Hz, מדד שיבוש ומצב האנטנה). ה-C/N0 שלו צונח מתחת לגשר, ומדד השיבוש נשאר במקומו: השמיים הוסתרו, איש לא שיבש את המקלט. משפט אחד נפגם בדרך (סכום הביקורת שלו לא מתאים). הלכידה: {{ samples({rx_byte}) :,.0f }} בתים ב-{{ duration({rx_byte}) :.0f }} שניות.

[[plot rx_byte | 70..72]]

[[messages rx_byte]]

## מסקנות

- המקלט עשה מה שמקלטים עושים מתחת לגשר: הוא דיווח על כך (קיבוע לא תקף, HDOP גבוה) במקום לנחש - חוץ מהשניות הראשונות אחרי הגשר, שבהן דיווח בביטחון על מיקום 30 מטר מחוץ לכביש.
- כל מה שמשתמש במיקום הזה (מפה, מסנן ניווט) צריך לשקלל אותו לפי ה-HDOP ומספר הלוויינים, ולא לסמוך על השניות הראשונות אחרי שהקיבוע חוזר.
"""

REPORT = {"en": REPORT_EN, "he": REPORT_HE}


def _json(path: str, obj) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
        f.write("\n")


def main(folder: str) -> None:
    os.makedirs(folder, exist_ok=True)
    ss = sentences()
    with open(os.path.join(folder, NAMES[0]), "w", newline="\r\n", encoding="ascii") as f:
        for _t, s in ss:
            f.write(s + "\n")
    with open(os.path.join(folder, NAMES[1]), "w", newline="\n", encoding="ascii") as f:
        f.write("\n".join(_uart_rows(ss)) + "\n")
    _json(os.path.join(folder, "city_drive.checks.json"), CHECKS)
    for lang, suffix in (("en", ""), ("he", ".he")):
        _json(os.path.join(folder, f"city_drive.template{suffix}.json"), template(lang))
        with open(os.path.join(folder, f"city_drive_report{suffix}.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(REPORT[lang])
