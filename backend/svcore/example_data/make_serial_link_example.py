#!/usr/bin/env python3
"""EX (owner, 2026-12-09): *a serial link, from bytes to signals* - one example that tells the whole story of the
Messages area on one vehicle's wiring, beside the files of make_serial_link.py (which it does not change - they are
fixtures of many tests):

    link_tx_rx.csv          (make_serial_link) the vehicle's link: TX and RX in two signals - the framing found by
                            itself, the structure files link_tx.svmsg.json / link_rx.svmsg.json turn the messages into
                            signals (SETPOINT's armed / auto bits, STATUS.mode MANUAL / AUTO)
    link_mixed.csv          (make_serial_link) the same link with both ways in one signal and a dir column (TX / RX)
    sensor_uart.csv         (make_serial_link) a sensor board: a footer, no length byte, xor8 (sensor.svmsg.json)
    power_uart.csv          NEW - the battery's controller: header C3 3C, type, length, CRC-16 Modbus (LSB first);
                            a 24-bit pack voltage, a double, two texts back to back - the proposal reads them wrong on
                            purpose (the voltage as 16 bits: it wraps when the pack sags below 65.536 V; the two texts as
                            one), so the click-a-byte repair is taught; power.svmsg.json is the answer
    link_tx_rx_day2.csv     NEW - the same link recorded the next day (the same signal names): no dropout, but five
                            replies 60 ms late, seven commands lost, two retries, AUTO later - met by the decoding template, compared
    link.svdecode.json      NEW - the link's decoding template (signals tx_byte / rx_byte, the two structures): copy it
                            to the structure library and every recording of this link decodes in one click
    link.template.json / link.template.he.json      the example's layout and written report (en / he)
    link_report.md / link_report.he.md              the same report text, for `signalviewer-cli report --doc`

Deterministic (a fixed seed, fixed number formats).    python tools/make_serial_link_example.py [folder]
"""
import json
import math
import os
import struct
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.bytestream import crc16_modbus
from svcore.example_data.make_serial_link import (BYTE_S, RX_STRUCTURE, TX_STRUCTURE, _fld, attitude, roll_cmd, rx_frame,
                                                  tx_frame)

FOLDER = "serial_link"
# the template's slots: (slot, file) - the first is what the guide's helpers read the structure files beside
FILES = [("link", "link_tx_rx.csv"), ("mixed", "link_mixed.csv"), ("sensor", "sensor_uart.csv"), ("power", "power_uart.csv"),
         ("day2", "link_tx_rx_day2.csv")]

# ------------------------------------------------------------------------------------------------ the second day

DURATION = 30.0
DAY2: Dict[str, Any] = {"lost": (12, 47, 63, 88, 119, 131, 150), "retry": (30, 96), "late": (40, 55, 92, 118, 140), "tx_bad": (150, 377, 902, 1211),
        "rx_bad": (640,), "auto_at": 14.0, "seed": 20261210}
LATE_S = 0.060                                       # a late ACK: 60 ms instead of 3-6 ms


def setpoint2(t: float, auto_at: float) -> bytes:
    flags = (1 if t > 1 else 0) | (2 if t > auto_at else 0)
    return struct.pack("<hhHBB", round(roll_cmd(t) * 100), round(5 * math.sin(2 * math.pi * t / 5) * 100),
                       round(((90 + 10 * t) % 360) * 100), round(50 + 20 * math.sin(t / 3)), flags)


def status2(t: float, k: int, auto_at: float) -> bytes:
    return struct.pack("<Hhb", round(16700 - 45 * t), round((13 + 3 * math.sin(t / 2)) * 100), round(27 + t / 6)) \
        + bytes([11, 2 if t > auto_at else 1, round(72 + 10 * math.sin(t / 4))]) + struct.pack(">H", k // 200)


def day2() -> Tuple[List[Tuple[float, int]], List[Tuple[float, int]]]:
    """(time, byte) of TX and RX: the protocol of make_serial_link.link() on another day (its faults in DAY2)."""
    rng = np.random.default_rng(DAY2["seed"])
    ev_tx: List[Tuple[float, bytes]] = []
    ev_rx: List[Tuple[float, bytes]] = []
    ev_tx.append((0.0003, tx_frame(0x01, bytes([1, 0]))))
    ev_rx.append((0.0043, rx_frame(0x81, bytes([1]))))
    ev_tx.append((0.0103, tx_frame(0x02, bytes([50, 1, 0, 0]))))
    ev_rx.append((0.0143, rx_frame(0x82, bytes([0]))))
    seq = 0
    for k in range(1, int(DURATION * 50)):
        t = k * 0.02
        b = bytearray(tx_frame(0x20, setpoint2(t, DAY2["auto_at"])))
        if k in DAY2["tx_bad"]:                          # a byte hit by noise: a checksum error
            b[6] ^= 0x10
        ev_tx.append((t + 0.0003, bytes(b)))
        if k % 50 == 25:
            ev_tx.append((t + 0.0025, tx_frame(0x05, bytes([(k // 50) & 0xFF]))))
        if k % 5 == 0:
            n = seq
            payload = bytes([n & 0xFF, 1 + n % 3]) + struct.pack("<f", 1.5 * (n % 20))
            ev_tx.append((t + 0.0020, tx_frame(0x10, payload)))
            late = float(rng.uniform(0.003, 0.006))
            if n in DAY2["retry"]:                       # no answer: sent again 20 ms later, answered
                ev_tx.append((t + 0.0220, tx_frame(0x10, payload)))
                ev_rx.append((t + 0.0220 + late + 0.002, rx_frame(0x90, bytes([n & 0xFF, 0]))))
            elif n in DAY2["late"]:
                ev_rx.append((t + 0.0020 + LATE_S, rx_frame(0x90, bytes([n & 0xFF, 0]))))
            elif n not in DAY2["lost"]:
                ev_rx.append((t + 0.0020 + late + 0.002, rx_frame(0x90, bytes([n & 0xFF, 0]))))
            seq += 1
        b = bytearray(rx_frame(0xA0, attitude(t, float(rng.normal(0, 0.3)))))
        if k in DAY2["rx_bad"]:
            b[9] ^= 0x01
        ev_rx.append((t + 0.0101, bytes(b)))
        if k % 5 == 2:
            ev_rx.append((t + 0.0131, rx_frame(0xA1, status2(t, k, DAY2["auto_at"]))))
    return _serial(ev_tx), _serial(ev_rx)


def _serial(ev: List[Tuple[float, bytes]]) -> List[Tuple[float, int]]:
    """One byte at a time on the wire (as make_serial_link)."""
    out: List[Tuple[float, int]] = []
    free = 0.0
    for t, f in sorted(ev, key=lambda x: x[0]):
        at = max(t, free)
        for x in f:
            out.append((round(at, 6), x))
            at += BYTE_S
        free = at + 0.0001
    return out


# ------------------------------------------------------------------------------------------------ the battery's controller

# C3 3C | type | length (the payload's) | payload from 4 | CRC-16 Modbus over type..payload, LSB first
POWER_STRUCTURE = {
    "kind": "binary", "name": "Battery controller", "header": "C33C",
    "length": {"offset": 3, "add": 6}, "type": {"offset": 2}, "checksum": {"scheme": "crc16modbus", "from": 2},
    "messages": [
        {"id": 0x10, "name": "PACK", "fields": [
            _fld("voltage", 4, "u24", "le", 0.001, "V"), _fld("current", 7, "i16", "le", 0.01, "A"), _fld("temp", 9, "i8", unit="degC"),
            _fld("soc", 10, "u8", unit="%"), _fld("balancing", 11, "u8", bits=[0, 1]), _fld("charging", 11, "u8", bits=[1, 1]),
            _fld("fault", 11, "u8", bits=[2, 1])]},
        {"id": 0x11, "name": "ENERGY", "fields": [_fld("energy", 4, "f64", "le", unit="Wh"), _fld("cycles", 12, "u16", "le")]},
        {"id": 0x12, "name": "IDENT", "fields": [
            {"name": "serial", "offset": 4, "type": "ascii", "size": 8}, {"name": "firmware", "offset": 12, "type": "ascii", "size": 6}]},
    ]}
POWER_BAD = (131, 231)                         # PACK messages (by number) with a byte hit on the wire: the CRC fails
SAG_AT = (6.0, 24.0)                           # the load (the climb and the cruise): the pack sags below 65.536 V


def power_frame(typ: int, payload: bytes) -> bytes:
    body = bytes([typ, len(payload)]) + payload
    c = crc16_modbus(body)
    return bytes([0xC3, 0x3C]) + body + bytes([c & 0xFF, c >> 8])


def power_current(t: float) -> float:
    on = 1 / (1 + math.exp(-(t - SAG_AT[0]) * 4)) - 1 / (1 + math.exp(-(t - SAG_AT[1]) * 4))
    return 3.0 + 52.0 * on + 6.0 * on * math.sin(t * 1.3)


def power() -> List[Tuple[float, int]]:
    """30 s of the controller: PACK 10 Hz, ENERGY 1 Hz, IDENT at power-on and every 2 s."""
    rng = np.random.default_rng(20261211)
    ev: List[Tuple[float, bytes]] = []
    energy = 0.0
    n_pack = 0
    for k in range(int(DURATION * 10)):
        t = k * 0.1
        i = power_current(t)
        v = 67.15 - 0.0115 * i * 4.0 - 0.02 * t + float(rng.normal(0, 0.004))          # 16 cells: the internal resistance sags it
        energy += v * i * 0.1 / 3600.0
        status = (1 if 10 <= t < 13 else 0)                                             # balancing a while; never charging, no fault
        f = bytearray(power_frame(0x10, struct.pack("<I", round(v * 1000))[:3] + struct.pack("<hbBB", round(i * 100), round(31 + t / 3 + i / 20),
                                                                                         round(96 - t * 0.4 - energy / 20), status)))
        n_pack += 1
        if n_pack in POWER_BAD:
            f[8] ^= 0x20
        ev.append((t + 0.0004, bytes(f)))
        if k % 10 == 5:
            ev.append((t + 0.0021, power_frame(0x11, struct.pack("<dH", round(energy, 6), 412))))
        if k % 20 == 0:                                   # who it is: at power-on (the second message) and every 2 s
            ev.append((t + 0.0042, power_frame(0x12, b"BP16-073" + b"FW2.41")))
    return _serial(ev)


# ------------------------------------------------------------------------------------------------ the layout and the report

WORDS: Dict[str, Dict[str, Any]] = {
    "en": {"name": "A serial link, from bytes to signals", "desc": "The link's raw bytes, both ways in one signal, two more devices "
           "(a footer, another checksum) and the next day's recording - and the link's written report.",
           "slots": {"link": "The link (TX and RX)", "mixed": "The link, both ways in one signal", "sensor": "The sensor board",
                     "power": "The battery controller", "day2": "The link, the next day"},
           "tabs": ["The link's bytes", "Both ways in one signal", "Two more devices", "The next day"],
           "tx": "TX - ground to vehicle (bytes)", "rx": "RX - vehicle to ground (bytes)", "txh": "TX - the byte values (histogram)",
           "rxh": "RX - the byte values (histogram)", "byte": "Both ways (bytes) - the lane under them: whose byte (dir)",
           "sensor": "The sensor board (bytes)", "sensorh": "The sensor board - the byte values (histogram)", "power": "The battery controller (bytes)",
           "powerh": "The battery controller - the byte values (histogram)", "tx2": "TX, the next day (bytes)", "rx2": "RX, the next day (bytes)",
           "tx2h": "TX, the next day - the byte values (histogram)", "rx2h": "RX, the next day - the byte values (histogram)",
           "cond": ["The vehicle in AUTO", "Armed, AUTO commanded"]},
    "he": {"name": "קו תקשורת טורי, מבתים לסיגנלים", "desc": "הבתים הגולמיים של הקו, שני הכיוונים בסיגנל אחד, שני רכיבים נוספים "
           "(סיומת, סכום ביקורת אחר) וההקלטה של היום הבא - והדוח הכתוב של הקו.",
           "slots": {"link": "הקו (TX ו-RX)", "mixed": "הקו, שני הכיוונים בסיגנל אחד", "sensor": "כרטיס החיישנים",
                     "power": "בקר הסוללה", "day2": "הקו, למחרת"},
           "tabs": ["הבתים של הקו", "שני כיוונים בסיגנל אחד", "עוד שני רכיבים", "למחרת"],
           "tx": "TX - מהקרקע לכלי (בתים)", "rx": "RX - מהכלי לקרקע (בתים)", "txh": "TX - ערכי הבתים (היסטוגרמה)",
           "rxh": "RX - ערכי הבתים (היסטוגרמה)", "byte": "שני הכיוונים (בתים) - הנתיב מתחת: של מי הבית (dir)",
           "sensor": "כרטיס החיישנים (בתים)", "sensorh": "כרטיס החיישנים - ערכי הבתים (היסטוגרמה)", "power": "בקר הסוללה (בתים)",
           "powerh": "בקר הסוללה - ערכי הבתים (היסטוגרמה)", "tx2": "TX למחרת (בתים)", "rx2": "RX למחרת (בתים)",
           "tx2h": "TX למחרת - ערכי הבתים (היסטוגרמה)", "rx2h": "RX למחרת - ערכי הבתים (היסטוגרמה)",
           "cond": ["הכלי ב-AUTO", "חמוש, AUTO בפקודה"]},
}
TX_C, RX_C, DIR_C, SENSOR_C, POWER_C = "#3D8BFD", "#E5534B", "#B083F0", "#4CC38A", "#F2A93B"


def _sig(name: str, slot: str, color: Optional[str] = None, **kw) -> dict:
    return {"name": name, "slot": slot, **({"color": color} if color else {}), **kw}


def _plot(title: str, sigs: Sequence[dict], **kw) -> dict:
    return {"title": title, "signals": list(sigs), **kw}


def template(lang: str) -> dict:
    """The example's layout as a Signal Viewer template (version 2): the raw bytes of each stream as the files hold them -
    in time and as a histogram of the byte values, where the header and footer bytes stand out before anything is
    decoded - and the written report. Decoding is the guide's: a template lays out signals, not message streams."""
    W = WORDS[lang]

    def two(a: str, ah: str, name: str, slot: str, c: str) -> List[dict]:
        return [_plot(W[a], [_sig(name, slot, c)]), _plot(W[ah], [_sig(name, slot, c)], mode="hist")]
    tabs = [
        {"name": W["tabs"][0], "rows": 2, "cols": 2, "linkX": False, "plots": [
            *two("tx", "txh", "tx_byte", "link", TX_C), *two("rx", "rxh", "rx_byte", "link", RX_C)]},
        {"name": W["tabs"][1], "rows": 1, "cols": 1, "linkX": True, "lanes": [{"name": "dir", "slot": "mixed"}], "plots": [
            _plot(W["byte"], [_sig("byte", "mixed", DIR_C)])]},
        {"name": W["tabs"][2], "rows": 2, "cols": 2, "linkX": False, "plots": [
            *two("sensor", "sensorh", "sensor_byte", "sensor", SENSOR_C), *two("power", "powerh", "power_byte", "power", POWER_C)]},
        {"name": W["tabs"][3], "rows": 2, "cols": 2, "linkX": False, "plots": [
            *two("tx2", "tx2h", "tx_byte", "day2", TX_C), *two("rx2", "rx2h", "rx_byte", "day2", RX_C)]},
    ]
    return {"version": 2, "id": f"serial-link-{lang}", "name": W["name"], "description": W["desc"],
            "slots": [{"id": s, "name": W["slots"][s], "file": f} for s, f in FILES],
            "tabs": tabs, "report": {"v": 1, "text": REPORT[lang]},
            # on the decoded recordings (the guide makes them): a state's text and two bit fields - evaluated on every open
            # file, they hold in the recordings that have these names
            "conditions": [{"id": "link-auto", "name": W["cond"][0], "color": "#4CC38A", "text": '{STATUS.mode} == "AUTO"'},
                           {"id": "link-armed-auto", "name": W["cond"][1], "color": "#F2A93B",
                            "text": "{SETPOINT.armed} == 1 and {SETPOINT.auto} == 1"}]}


REPORT_EN = """# A serial link, from bytes to signals

**The question:** what was on the vehicle's serial lines, and how did the link differ between the two days?

**The answer:** every frame was decoded and counted (a bad checksum is left out of the values, and counted); on the first day the RX went silent for 1.5 s (18 commands unanswered), on the next there was no dropout but five replies came 60 ms late instead of about 5 ms.

## What is on the line

One vehicle's wiring, recorded byte by byte - nothing but whole numbers 0..255 and their times:

- **The link** between the ground station and the vehicle (`link_tx_rx.csv`): TX and RX in two signals. Opened in
  *Messages*, the framing of each direction is found by itself - TX: header `AA 55`, a length byte, a type byte, sum8;
  RX: `EB 90`, CRC-16 CCITT - and the structure files beside it (`link_tx.svmsg.json`, `link_rx.svmsg.json`) name every
  field: the angles, the altitude, the battery, the bit fields `armed` and `auto`, the state `STATUS.mode`
  (MANUAL / AUTO).
- **The same link, both ways in one signal** (`link_mixed.csv`): a `dir` column says whose byte each one is; step 1 of
  the panel splits it.
- **A sensor board** (`sensor_uart.csv`): no length byte - each message ends with a footer `0D 0A`, xor8 before it.
- **The battery controller** (`power_uart.csv`): CRC-16 Modbus, a 24-bit voltage, a double, two texts back to back -
  the proposal reads the voltage as 16 bits (it jumps by 65.5 V when the pack sags) and the texts as one: a click on a
  byte, or the field's type in step 3, repairs it (`power.svmsg.json` is the answer).
- **The link the next day** (`link_tx_rx_day2.csv`): the same signals - the decoding template `link.svdecode.json`
  decodes it in one click, and the channel compares the two days.

## The link: its messages, requests and replies, anomalies

[[messages tx_byte, rx_byte]]

## The vehicle's state, decoded

The structure files turn `STATUS.mode` into a state (MANUAL / AUTO) and SETPOINT's flags byte into two bits, `armed`
and `auto` - plotted as lanes, used in a condition (`{STATUS.mode} == "AUTO"`), and here, once the recordings are
made (the guide's second step, or *Make the recording* in Messages):

[[states mode]]

## The sensor board

[[messages sensor_byte]]

## The battery controller

[[messages power_byte]]

## What to take from it

- Every message counts: a frame with a bad checksum is left out of the values **and counted** - none is sampled.
- The two days differ, and the channel's comparison says by what: the first day's RX went silent for 1.5 s (18
  commands unanswered, then the handshake again); the next day had no dropout, but five replies came 60 ms late
  instead of about 5 ms.
- A structure saved once - or the whole decoding, as a template - decodes the next recording of the link in one click.
"""

REPORT_HE = """# קו תקשורת טורי, מבתים לסיגנלים

**השאלה:** מה עבר על הקווים הטוריים של הכלי, ובמה הקו היה שונה בין שני הימים?

**התשובה:** כל מסגרת פוענחה ונספרה (סכום ביקורת שגוי לא נכנס לערכים, ונספר); ביום הראשון ה-RX שתק 1.5 שניות (18 פקודות בלי תשובה), למחרת לא הייתה נפילה אבל חמש תשובות הגיעו באיחור של 60 ms במקום כ-5 ms.

## מה עובר בקו

החיווט של כלי אחד, מוקלט בית אחר בית - רק מספרים שלמים 0..255 והזמנים שלהם:

- **הקו** בין תחנת הקרקע לכלי (`link_tx_rx.csv`): ‏TX ו-RX בשני סיגנלים. כשפותחים אותו ב*הודעות*, המסגור של כל
  כיוון נמצא לבד - TX: כותרת `AA 55`, בית אורך, בית סוג, sum8; ‏RX: ‏`EB 90`, ‏CRC-16 CCITT - וקובצי המבנה שלידו
  (`link_tx.svmsg.json`, ‏`link_rx.svmsg.json`) נותנים שם לכל שדה: הזוויות, הגובה, הסוללה, שדות הביטים `armed`
  ו-`auto`, והמצב `STATUS.mode` ‏(MANUAL / AUTO).
- **אותו קו, שני הכיוונים בסיגנל אחד** (`link_mixed.csv`): עמודת `dir` אומרת של מי כל בית; שלב 1 בחלונית מפצל אותו.
- **כרטיס חיישנים** (`sensor_uart.csv`): אין בית אורך - כל הודעה נגמרת בסיומת `0D 0A`, ולפניה xor8.
- **בקר הסוללה** (`power_uart.csv`): ‏CRC-16 Modbus, מתח של 24 ביט, מספר double ושני טקסטים צמודים - ההצעה
  קוראת את המתח כ-16 ביט (הוא קופץ ב-65.5 V כשהסוללה צונחת) ואת שני הטקסטים כאחד: לחיצה על בית, או סוג השדה בשלב 3,
  מתקנת (`power.svmsg.json` הוא התשובה).
- **הקו למחרת** (`link_tx_rx_day2.csv`): אותם סיגנלים - תבנית הפענוח `link.svdecode.json` מפענחת אותו בלחיצה אחת,
  והערוץ משווה בין שני הימים.

## הקו: ההודעות, בקשות ותשובות, חריגות

[[messages tx_byte, rx_byte]]

## מצב הכלי, מפוענח

קובצי המבנה הופכים את `STATUS.mode` למצב (MANUAL / AUTO) ואת בית הדגלים של SETPOINT לשני ביטים, `armed` ו-`auto` -
מוצגים כנתיבים, משמשים בתנאי (`{STATUS.mode} == "AUTO"`), וכאן - אחרי שההקלטות נוצרו (הצעד השני של המדריך, או
*צור את ההקלטה* ב*הודעות*):

[[states mode]]

## כרטיס החיישנים

[[messages sensor_byte]]

## בקר הסוללה

[[messages power_byte]]

## מה לקחת מזה

- כל הודעה נספרת: מסגרת עם סכום ביקורת שגוי לא נכנסת לערכים **ונספרת** - שום דבר לא נדגם.
- שני הימים שונים, וההשוואה של הערוץ אומרת במה: ביום הראשון ה-RX שתק 1.5 שניות (18 פקודות בלי תשובה, ואז שוב
  לחיצת היד); למחרת לא הייתה נפילה, אבל חמש תשובות הגיעו באיחור של 60 ms במקום כ-5 ms.
- מבנה שנשמר פעם אחת - או הפענוח כולו, כתבנית - מפענח את ההקלטה הבאה של הקו בלחיצה אחת.
"""

REPORT = {"en": REPORT_EN, "he": REPORT_HE}


def decoding() -> Dict:
    """The link's decoding template (the app's .svdecode.json): the signals by name, TX and RX, each one's structure."""
    return {"kind": "signalviewer-decoding", "version": 1, "name": "Serial link", "sources": ["tx_byte", "rx_byte"], "carries": "pair",
            "dir": None, "txValue": None, "rxValue": None, "structures": {"TX": TX_STRUCTURE, "RX": RX_STRUCTURE}}


def _json(path: str, d: Dict) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, indent=1, ensure_ascii=False)
        f.write("\n")


def main(folder: str) -> None:
    os.makedirs(folder, exist_ok=True)
    tx, rx = day2()
    both = sorted([(t, b, "TX") for t, b in tx] + [(t, b, "RX") for t, b in rx])
    with open(os.path.join(folder, "link_tx_rx_day2.csv"), "w", newline="\n", encoding="utf-8") as f:
        f.write("time,tx_byte,rx_byte\n")
        for t, b, d in both:
            f.write("%.6f,%s,%s\n" % (t, b if d == "TX" else "", b if d == "RX" else ""))
    with open(os.path.join(folder, "power_uart.csv"), "w", newline="\n", encoding="utf-8") as f:
        f.write("time,power_byte\n")
        for t, b in power():
            f.write("%.6f,%d\n" % (t, b))
    _json(os.path.join(folder, "power.svmsg.json"), POWER_STRUCTURE)
    _json(os.path.join(folder, "link.svdecode.json"), decoding())
    for lang, suffix in (("en", ""), ("he", ".he")):
        _json(os.path.join(folder, f"link.template{suffix}.json"), template(lang))
        with open(os.path.join(folder, f"link_report{suffix}.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(REPORT[lang])
    print(folder)


if __name__ == "__main__":
    from svcore.example_data import REPO_EXAMPLES
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO_EXAMPLES, FOLDER))
