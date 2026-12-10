#!/usr/bin/env python3
"""The ArduPilot example's layout and report (Help > Examples > a flight log, start to finish).

The recording is `examples/copter_flight.bin` (make_example_bin.py: a 4-minute quad-copter flight written as a real
DataFlash log - STABILIZE, ALT_HOLD, LOITER, an AUTO mission of five waypoints, RTL, LAND - with a loose-propeller
vibration burst planted mid-leg at 137 - 143 s). This module writes what makes it open as a first look:

    ardupilot/flight.template.json, flight.template.he.json   the tabs (the track on the map with the flight modes'
                                                              colours, the same flight in 3D, the attitude view, the
                                                              health plots) and the written report
    ardupilot/flight_report.md, flight_report.he.md           the same report text, for `signalviewer-cli report --doc`

The names are the ones ArduPilot logs write, matched loosely (no unit, no instance number), so the same layout fits
any copter's .bin. Deterministic: only fixed text and numbers.
"""
import json
import os
from typing import Any, Dict, Optional

from . import REPO_EXAMPLES

FILE = "copter_flight.bin"
VEHICLE = "#E5534B"
GREY, BLUE, ORANGE, GREEN, RED, PINK = "#8FA3B8", "#3D8BFD", "#F2A93B", "#4CC38A", "#E5534B", "#F778BA"
WORDS: Dict[str, Dict[str, Any]] = {
    "en": {"name": "A flight log, start to finish (copter)",
           "desc": "The log's tabs - the track on the map and in 3D coloured by flight mode, the attitude view, the health plots - and its written report.",
           "slot": "ArduPilot log (.bin)", "tabs": ["Flight", "3D", "Attitude", "Health"], "vehicle": "Copter",
           "map": "Track, coloured by flight mode", "alt": "Altitude against its command", "speed": "Ground speed",
           "climb": "Roll rate against its command (deg/s)", "g3d": "The flight in 3D, coloured by flight mode", "att": "Attitude view",
           "roll": "Roll against its command", "pitch": "Pitch against its command", "yaw": "Yaw against its command",
           "vib": "Vibration (m/s/s)", "clip": "Accelerometer clipping (count)", "bat": "Battery voltage (V)", "cur": "Battery current (A)"},
    "he": {"name": "קובץ טיסה מההתחלה ועד הסוף (רב-רוטור)",
           "desc": "הלשוניות של הקובץ - המסלול על המפה ובתלת-ממד בצבעי מצבי הטיסה, מבט העמדה, גרפי הבריאות - והדוח הכתוב שלו.",
           "slot": "קובץ ArduPilot (.bin)", "tabs": ["טיסה", "תלת-ממד", "עמדה", "בריאות"], "vehicle": "רב-רוטור",
           "map": "המסלול, בצבעי מצבי הטיסה", "alt": "גובה מול הפקודה שלו", "speed": "מהירות קרקע",
           "climb": "קצב גלגול מול הפקודה שלו (°/ש')", "g3d": "הטיסה בתלת-ממד, בצבעי מצבי הטיסה", "att": "מבט העמדה",
           "roll": "גלגול מול הפקודה שלו", "pitch": "עלרוד מול הפקודה שלו", "yaw": "סבסוב מול הפקודה שלו",
           "vib": "רעידות (מ'/ש'²)", "clip": "חיתוך מד-התאוצה (ספירה)", "bat": "מתח הסוללה (V)", "cur": "זרם הסוללה (A)"},
}
# the vibration plots read the instance-numbered names exactly (a report's [[plot ]] does not match "VIBE.VibeX" loosely)
VIBE = ("VIBE[0].VibeX [m/s/s]", "VIBE[0].VibeY [m/s/s]", "VIBE[0].VibeZ [m/s/s]")


def _sig(name: str, color: str, **kw) -> dict:
    return {"name": name, "slot": "log", "color": color, "width": 1.5, **kw}


def _pair(cmd: str, act: str) -> list:
    return [_sig(cmd, GREY, width=1.25), _sig(act, ORANGE, width=1.75)]


def _vehicle(name: str) -> dict:
    """The copter as a map object: its position from the GPS, its attitude from ATT, the track coloured by the flight mode."""
    r = {"lat": "GPS.Lat|POS.Lat", "lon": "GPS.Lng|POS.Lng", "alt": "GPS.Alt|POS.Alt", "yaw": "ATT.Yaw", "pitch": "ATT.Pitch", "roll": "ATT.Roll"}
    return {"name": name, "kind": "drone", "color": VEHICLE, "roles": {k: {"name": v, "slot": "log"} for k, v in r.items()},
            "angleUnit": "deg", "altRef": "msl", "trail": True, "trackColor": "state", "colorSig": {"name": "MODE.Mode", "slot": "log"}}


def template(lang: str) -> dict:
    """The layout as a Signal Viewer template (version 2): signals by name from one file slot - it opens on this log or on
    any other ArduPilot copter log - and the written report."""
    W = WORDS[lang]
    lane = [{"name": "MODE.Mode", "slot": "log"}]
    tabs = [
        {"name": W["tabs"][0], "rows": 2, "cols": 2, "linkX": True, "lanes": lane, "rowSizes": [1.3, 1], "plots": [
            {"title": W["map"], "mode": "geo", "signals": [], "tail": 0, "objects": [_vehicle(W["vehicle"])]},
            {"title": W["alt"], "signals": _pair("CTUN.DAlt", "CTUN.Alt|BARO.Alt")},
            {"title": W["speed"], "signals": [_sig("GPS.Spd", BLUE)]},
            {"title": W["climb"], "signals": _pair("RATE.RDes", "RATE.R")}]},
        {"name": W["tabs"][1], "rows": 1, "cols": 1, "linkX": True, "plots": [
            {"title": W["g3d"], "mode": "3d", "signals": [], "tail": 0, "objects": [_vehicle(W["vehicle"])]}]},
        {"name": W["tabs"][2], "rows": 2, "cols": 2, "linkX": True, "lanes": lane, "plots": [
            {"title": W["att"], "mode": "att", "signals": [], "objects": [_vehicle(W["vehicle"])]},
            {"title": W["roll"], "signals": _pair("ATT.DesRoll", "ATT.Roll")},
            {"title": W["pitch"], "signals": _pair("ATT.DesPitch", "ATT.Pitch")},
            {"title": W["yaw"], "signals": _pair("ATT.DesYaw", "ATT.Yaw")}]},
        {"name": W["tabs"][3], "rows": 2, "cols": 2, "linkX": True, "lanes": lane, "plots": [
            {"title": W["vib"], "signals": [_sig(n, c) for n, c in zip(VIBE, (BLUE, GREEN, RED))]},
            {"title": W["clip"], "signals": [_sig("VIBE.Clip", PINK)]},
            {"title": W["bat"], "signals": [_sig("BAT.Volt", GREEN), _sig("BAT.VoltR", GREY, width=1.25)]},
            {"title": W["cur"], "signals": [_sig("BAT.Curr", ORANGE)]}]},
    ]
    return {"version": 2, "id": f"ardupilot-flight-{lang}", "name": W["name"], "description": W["desc"],
            "slots": [{"id": "log", "name": W["slot"], "file": FILE}], "tabs": tabs, "report": {"v": 1, "text": REPORT[lang]}}


REPORT_EN = r"""# A flight log, start to finish

**The question:** was the flight sound, and is there anything to fix before the next one?

**The answer:** sound - the modes, the altitude and the attitude followed their commands; inspect the propellers before the next flight: one vibration burst mid-mission (137 - 143 s) is the only thing the check marks.

[[summary]]

## The flight

A 4-minute quad-copter flight from a field by the Sea of Galilee: a hand take-off in STABILIZE, ALT_HOLD, LOITER, an AUTO mission of five waypoints at 40 m in a 3 m/s westerly, then RTL and LAND. The recording is in the real ArduPilot DataFlash format (`copter_flight.bin`, generated for this example); everything below was written by the app from it, with no setting made.

The copter climbed to {{ max({CTUN.Alt [m]}) :.1f }} m and flew as fast as {{ max({GPS[0].Spd [m/s]}) :.1f }} m/s. The battery went from {{ max({BAT[0].Volt [V]}) :.1f }} V to {{ min({BAT[0].Volt [V]}) :.1f }} V and {{ final({BAT[0].CurrTot [Ah]}) :.2f }} Ah were used.

[[trajectory]]

## The flight modes

[[states]]

## Altitude against what was commanded

The altitude followed its command to {{ rms({CTUN.Alt [m]} - {CTUN.DAlt [m]}) :.2f }} m RMS (at most {{ absmax({CTUN.Alt [m]} - {CTUN.DAlt [m]}) :.2f }} m): the two lines lie on each other. The inner rate loop is where the effort shows - the command twitches at every turn and the copter follows it.

[[plot CTUN.DAlt, CTUN.Alt]]

[[plot RATE.RDes, RATE.R]]

## Attitude against its command

The app paired each command with its response by their names (`DesRoll` with `Roll`, and so on) and measured how well the copter followed: the error, the delay, the overshoot after each step.

[[tracking ATT]]

## Health

The app's own check of a flight log, as in the Checks panel: vibration, accelerometer clipping, GPS, battery, EKF, motors, board power and the log's own messages.

[[health]]

One thing to look at: the vibration. In the middle of the AUTO mission, at 137 - 143 s, the vibration rises to {{ max({VIBE[0].VibeZ [m/s/s]}) :.1f }} m/s/s (its limit for a healthy copter is 30), the accelerometer clips {{ max({VIBE[0].Clip}) :.0f }} times and the log says *Vibration compensation ON*. The attitude and the rates twitch with it - the signature of a loose or damaged propeller.

[[plot VIBE[0].VibeX [m/s/s], VIBE[0].VibeY [m/s/s], VIBE[0].VibeZ [m/s/s] | 120..160]]

[[plot ATT.Roll, ATT.DesRoll | 120..160]]

## Conclusion

- The flight itself was sound: the modes changed as planned, the altitude and the attitude followed their commands, the GPS held its 3D fix and the battery ended at {{ final({BAT[0].Volt [V]}) :.1f }} V.
- **Before the next flight:** inspect the propellers - the one vibration burst, mid-leg, is the only thing the check marks.
- Open the same layout on any ArduPilot log: *Templates* applies it, *Report* writes this text again from the new flight.
"""

REPORT_HE = r"""# קובץ טיסה מההתחלה ועד הסוף

**השאלה:** האם הטיסה הייתה תקינה, ויש מה לתקן לפני הטיסה הבאה?

**התשובה:** תקינה - המצבים, הגובה והעמדה עקבו אחרי הפקודות; לבדוק את המדחפים לפני הטיסה הבאה: פרץ רעידות אחד באמצע המשימה (137 - 143 ש') הוא הדבר היחיד שהבדיקה מסמנת.

[[summary]]

## הטיסה

טיסה של ארבע דקות של רב-רוטור מרובע משדה ליד הכינרת: המראה ביד ב-STABILIZE, ALT_HOLD, LOITER, משימת AUTO של חמש נקודות ציון בגובה 40 מ' ברוח מערבית של 3 מ'/ש', ואחר כך RTL ו-LAND. ההקלטה בפורמט DataFlash האמיתי של ArduPilot (`copter_flight.bin`, נוצרה לדוגמה זו); כל מה שמופיע מתחת נכתב על ידי האפליקציה מתוכו, בלי שום הגדרה.

הרב-רוטור עלה עד {{ max({CTUN.Alt [m]}) :.1f }} מ' וטס במהירות של עד {{ max({GPS[0].Spd [m/s]}) :.1f }} מ'/ש'. הסוללה ירדה מ-{{ max({BAT[0].Volt [V]}) :.1f }} V ל-{{ min({BAT[0].Volt [V]}) :.1f }} V ונצרכו {{ final({BAT[0].CurrTot [Ah]}) :.2f }} Ah.

[[trajectory]]

## מצבי הטיסה

[[states]]

## גובה מול מה שנפקד

הגובה עקב אחרי הפקודה שלו בסטיית RMS של {{ rms({CTUN.Alt [m]} - {CTUN.DAlt [m]}) :.2f }} מ' (לכל היותר {{ absmax({CTUN.Alt [m]} - {CTUN.DAlt [m]}) :.2f }} מ'): שני הקווים מונחים זה על זה. בלולאת הקצב הפנימית רואים את המאמץ - הפקודה מזדעזעת בכל פנייה והרב-רוטור עוקב אחריה.

[[plot CTUN.DAlt, CTUN.Alt]]

[[plot RATE.RDes, RATE.R]]

## עמדה מול הפקודה שלה

האפליקציה צירפה כל פקודה לתגובה שלה לפי השמות (`DesRoll` עם `Roll` וכן הלאה) ומדדה עד כמה הרב-רוטור עקב: השגיאה, העיכוב, החריגה אחרי כל מדרגה.

[[tracking ATT]]

## בריאות

הבדיקה העצמית של האפליקציה לקובץ טיסה, כמו בלוח הבדיקות: רעידות, חיתוך מד-התאוצה, GPS, סוללה, EKF, מנועים, מתח הלוח והודעות הקובץ עצמו.

[[health]]

דבר אחד שכדאי לראות: הרעידות. באמצע משימת ה-AUTO, בין 137 ל-143 שניות, הרעידות עולות עד {{ max({VIBE[0].VibeZ [m/s/s]}) :.1f }} מ'/ש'² (הגבול לרב-רוטור בריא הוא 30), מד-התאוצה נחתך {{ max({VIBE[0].Clip}) :.0f }} פעמים והקובץ אומר *Vibration compensation ON*. העמדה והקצבים מזדעזעים איתן - החתימה של מדחף רופף או פגום.

[[plot VIBE[0].VibeX [m/s/s], VIBE[0].VibeY [m/s/s], VIBE[0].VibeZ [m/s/s] | 120..160]]

[[plot ATT.Roll, ATT.DesRoll | 120..160]]

## מסקנה

- הטיסה עצמה הייתה תקינה: המצבים התחלפו כמתוכנן, הגובה והעמדה עקבו אחרי הפקודות, ה-GPS שמר על נעילת 3D והסוללה הסתיימה ב-{{ final({BAT[0].Volt [V]}) :.1f }} V.
- **לפני הטיסה הבאה:** לבדוק את המדחפים - פרץ הרעידות האחד, באמצע קטע, הוא הדבר היחיד שהבדיקה מסמנת.
- אפשר לפתוח את אותה פריסה על כל קובץ ArduPilot: *תבניות* מחילה אותה, *דוח* כותב את הטקסט הזה מחדש מהטיסה החדשה.
"""
REPORT: Dict[str, str] = {"en": REPORT_EN, "he": REPORT_HE}


def _write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main(out: Optional[str] = None) -> None:
    """Writes the layout and the report into `out` (the examples folder; default: the repository's) / ardupilot/."""
    folder = os.path.join(out or REPO_EXAMPLES, "ardupilot")
    os.makedirs(folder, exist_ok=True)
    for lang, suffix in (("en", ""), ("he", ".he")):
        _write(os.path.join(folder, f"flight.template{suffix}.json"), json.dumps(template(lang), indent=1, ensure_ascii=False) + "\n")
        _write(os.path.join(folder, f"flight_report{suffix}.md"), REPORT[lang])
    print("ardupilot ->", folder)


if __name__ == "__main__":
    main()
