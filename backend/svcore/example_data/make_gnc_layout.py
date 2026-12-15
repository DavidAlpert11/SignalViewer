#!/usr/bin/env python3
"""EX: the layout and the written report of the end-to-end example (`gncEndToEnd`).

The recording and its model file are written by make_automations_example.py (gnc_example: mission_run.csv,
mission_run.model.json - a fault planted in each stage of the chain). This module writes what makes the example open
ready: a Signal Viewer template in each language (the tabs, the map's objects, the attitude view, the written report)
and the same report as plain text for `signalviewer-cli report --doc`:

    gnc_end_to_end/mission_run.template.json      gnc_end_to_end/mission_run.template.he.json
    gnc_end_to_end/mission_run_report.md          gnc_end_to_end/mission_run_report.he.md

    python tools/make_gnc_layout.py               # writes examples/gnc_end_to_end/

A template cannot carry what the app works out on the recording - the navigation's consistency checks, the track
continued to the ground, the events found by themselves: the example's guide line does those (frontend demoGuide.ts).
"""
import json
import os
from typing import Any, Dict, List, Optional, Sequence

from . import REPO_EXAMPLES

FILE = "mission_run.csv"
GREY, BLUE, RED, GREEN, AMBER, PURPLE, CYAN = "#8B949E", "#3D8BFD", "#E5534B", "#4CC38A", "#F2A93B", "#B083F0", "#39C5CF"
ALPHA_LIMIT = 20.0                # deg: the 6-DOF check's default bound on the angle of attack (svcore/chain.py DEFAULTS)
SURFACE_STOP = 20.0               # deg: the ailerons' stops (make_automations_example.LIMITS)

WORDS: Dict[str, Dict[str, Any]] = {
    "en": {
        "name": "Guidance, control and navigation - end to end",
        "desc": "One recording of an autopilot's whole chain: the path with its waypoints, the attitude, each loop against its command, the navigation against the truth - and its written report.",
        "slot": "The recording (CSV)",
        "tabs": ["The flight", "Guidance and control", "Navigation and sensors", "6-DOF and mixer"],
        "map": "The path: truth, navigation, GPS, the waypoints and the target", "att": "Attitude: the truth and the navigation",
        "alt": "Altitude against its command", "roll": "Roll against its command - flown by hand 112 - 132 s",
        "course": "Course against its command", "accy": "Lateral acceleration against its command",
        "q": "Pitch rate against its command - the loop rings 160 - 170 s", "ail": "Right aileron against its command - a slow servo",
        "veln": "North velocity: navigation against the truth - a jump at 170 s", "mag": "Heading: the magnetometer reads 8° off the truth (the straight legs)",
        "alts": "Altitude: GPS (silent 60 - 64 s) and barometer against the truth", "imu": "IMU: specific force in the body (m/s²)",
        "alpha": "Angle of attack - the line is the 20° bound", "nz": "Load factor", "mix": "Mixer inputs: roll, pitch, yaw",
        "surf": "Aileron commands - the lines are the ±20° stops",
        "cmd": "command", "truth": "truth", "nav": "navigation", "gps": "GPS", "baro": "barometer", "magl": "magnetometer",
        "wp": "waypoint", "target": "target",
    },
    "he": {
        "name": "הנחיה, בקרה וניווט - מקצה לקצה",
        "desc": "הקלטה אחת של כל השרשרת של טייס אוטומטי: המסלול עם נקודות הציון, המצב הזוויתי, כל חוג מול הפקודה שלו, הניווט מול האמת - והדוח הכתוב שלה.",
        "slot": "ההקלטה (CSV)",
        "tabs": ["הטיסה", "הנחיה ובקרה", "ניווט וחיישנים", "6DOF ומיקסר"],
        "map": "המסלול: אמת, ניווט, GPS, נקודות הציון והמטרה", "att": "מצב זוויתי: האמת והניווט",
        "alt": "גובה מול הפקודה", "roll": "גלגול מול הפקודה - הטסה ידנית 112 - 132 ש'",
        "course": "כיוון מסלול מול הפקודה", "accy": "תאוצה צידית מול הפקודה",
        "q": "קצב עלרוד מול הפקודה - החוג מתנדנד 160 - 170 ש'", "ail": "מאזנת ימין מול הפקודה - סרוו איטי",
        "veln": "מהירות צפונה: ניווט מול האמת - קפיצה ב-170 ש'", "mag": "כיוון: המגנטומטר סוטה 8° מהאמת (הקטעים הישרים)",
        "alts": "גובה: GPS (שותק 60 - 64 ש') וברומטר מול האמת", "imu": "IMU: כוח סגולי בצירי הגוף (מ'/ש²)",
        "alpha": "זווית התקפה - הקו הוא הגבול של 20°", "nz": "מקדם עומס", "mix": "כניסות המיקסר: גלגול, עלרוד, סבסוב",
        "surf": "פקודות המאזנות - הקווים הם המעצורים ב-‎±20°",
        "cmd": "פקודה", "truth": "אמת", "nav": "ניווט", "gps": "GPS", "baro": "ברומטר", "magl": "מגנטומטר",
        "wp": "נקודת ציון", "target": "מטרה",
    },
}


def _sig(name: str, color: str, label: Optional[str] = None, **kw) -> dict:
    return {"name": name, "slot": "run", "color": color, "width": 1.5, **({"label": label} if label else {}), **kw}


def _plot(title: str, sigs: Sequence[dict], **kw) -> dict:
    return {"title": title, "signals": list(sigs), **kw}


def _role(name: str) -> dict:
    return {"name": name, "slot": "run"}


def _vehicle(group: str, color: str, cls: str, track: str) -> dict:
    """A track of the vehicle with its attitude: the simulation's truth or the navigation solution."""
    return {"name": group, "kind": "aircraft", "color": color, "angleUnit": "deg", "altRef": "home", "trail": True, "cls": cls, "track": track,
            "roles": {"lat": _role(f"{group}.lat"), "lon": _role(f"{group}.lon"), "alt": _role(f"{group}.alt"),
                      "roll": _role(f"{group}.att.roll"), "pitch": _role(f"{group}.att.pitch"), "yaw": _role(f"{group}.att.yaw")}}


def _objects(W: Dict[str, Any]) -> List[dict]:
    """The map's objects, as *Found in this file* makes them: the truth (a line), the navigation (dashed), the GPS
    (points), the waypoint in force and the target (points aimed at, not tracks)."""
    gps = {"name": "gps", "kind": "aircraft", "color": PURPLE, "altRef": "home", "trail": True, "cls": "receiver", "track": "points",
           "roles": {"lat": _role("gps.lat"), "lon": _role("gps.lon"), "alt": _role("gps.alt")}}
    wp = {"name": W["wp"], "kind": "aircraft", "color": AMBER, "aim": "waypoint", "trail": False,
          "roles": {"lat": _role("wp.lat"), "lon": _role("wp.lon")}}
    target = {"name": W["target"], "kind": "aircraft", "color": RED, "aim": "target", "altRef": "home", "trail": False,
              "roles": {"lat": _role("target.lat"), "lon": _role("target.lon"), "alt": _role("target.alt")}}
    return [_vehicle("6dof", BLUE, "truth", "line"), _vehicle("ins", GREEN, "navigation", "dash"), gps, wp, target]


def template(lang: str) -> dict:
    """The layout as a Signal Viewer template (version 2): every command grey under its response, the mode as a lane
    over every time plot, the bounds drawn as limit lines, the written report."""
    W = WORDS[lang]
    lane = [{"name": "mode", "slot": "run"}]
    objs = _objects(W)

    def pair(title: str, cmd: str, resp: str, color: str = BLUE) -> dict:
        return _plot(title, [_sig(cmd, GREY, W["cmd"]), _sig(resp, color)])
    tabs = [
        {"name": W["tabs"][0], "rows": 2, "cols": 2, "linkX": True, "lanes": lane, "rowSizes": [1.5, 1], "plots": [
            {"title": W["map"], "mode": "3d", "tail": 0, "signals": [], "objects": objs},
            {"title": W["att"], "mode": "att", "signals": [], "objects": objs[:2]},
            pair(W["alt"], "gdn.alt_cmd", "gdn.alt"),
            pair(W["roll"], "ctrl.roll_cmd", "ctrl.roll", RED)]},
        {"name": W["tabs"][1], "rows": 2, "cols": 2, "linkX": True, "lanes": lane, "plots": [
            pair(W["course"], "gdn.course_cmd", "gdn.course"),
            pair(W["accy"], "gdn.acc_y_cmd", "gdn.acc_y", CYAN),
            pair(W["q"], "ctrl.q_cmd", "ctrl.q", RED),
            pair(W["ail"], "act.aileron_r_cmd", "act.aileron_r", AMBER)]},
        {"name": W["tabs"][2], "rows": 2, "cols": 2, "linkX": True, "lanes": lane, "plots": [
            # the navigation first and the truth over it: where the two part, the navigation shows
            _plot(W["veln"], [_sig("ins.vel.n", GREEN, W["nav"]), _sig("6dof.vel.n", GREY, W["truth"])]),
            # zoomed on the straight legs' heading (30 deg): a bias of 8 deg does not show on a 0 - 360 axis
            _plot(W["mag"], [_sig("mag.heading", AMBER, W["magl"]), _sig("6dof.att.yaw", GREY, W["truth"])], ylim=[20, 50]),
            _plot(W["alts"], [_sig("6dof.alt", GREY, W["truth"]), _sig("gps.alt", PURPLE, W["gps"]), _sig("baro.alt", CYAN, W["baro"])]),
            _plot(W["imu"], [_sig("imu.acc_x", BLUE), _sig("imu.acc_y", GREEN), _sig("imu.acc_z", RED)])]},
        {"name": W["tabs"][3], "rows": 2, "cols": 2, "linkX": True, "lanes": lane, "plots": [
            _plot(W["alpha"], [_sig("6dof.alpha", RED, limits={"hi": ALPHA_LIMIT})]),
            _plot(W["nz"], [_sig("6dof.nz", BLUE)]),
            _plot(W["mix"], [_sig("mix.roll", BLUE), _sig("mix.pitch", GREEN), _sig("mix.yaw", AMBER)]),
            _plot(W["surf"], [_sig("act.aileron_l_cmd", CYAN, limits={"lo": -SURFACE_STOP, "hi": SURFACE_STOP}),
                              _sig("act.aileron_r_cmd", PURPLE)])]},
    ]
    return {"version": 2, "id": f"gnc-end-to-end-{lang}", "name": W["name"], "description": W["desc"],
            "slots": [{"id": "run", "name": W["slot"], "file": FILE}], "tabs": tabs, "report": {"v": 1, "text": REPORT[lang]}}


REPORT_EN = r"""# An autopilot's recording, checked end to end

**The question:** is the whole chain - the model, the sensors, the navigation, guidance, control, the actuators - valid on this run?

**The answer:** not as it is: the navigation fault at 170 - 200 s, the second solution's roll logged in radians, the missed waypoint, the ringing pitch-rate loop, the magnetometer's bias and the model's `Cnb` each need a fix. The strip below gives each stage's status; a click opens it.

[[chain strip]]

[[summary]]

## What was recorded

One synthetic flight of a generic autonomous vehicle, 240 s at 10 Hz: a take-off, a climb, a cruise with 20 s flown by hand, a turn and a descent. The recording holds the whole chain - the simulation's truth (`6dof.*`) with its model file, the sensors, two navigation solutions (`ins.*`, `ekf.*`) and the IMU, guidance with its waypoints and target (`gdn.*`, `wp.*`, `target.*`), the attitude and rate loops (`ctrl.*`), the servos (`act.*`) and the mixer (`mix.*`). The names are the ones of *Help ▸ Name your signals*, so the app recognises every stage by itself and checks each against the next: a command against what followed it, a sensor and the navigation against the truth, the model's data against physics.

A fault was planted in each stage for the checks to find. Nothing below was marked by hand.

## The verdict: every stage, every element

[[chain table]]

## The scenario

The modes are read from the text column `mode`, and each mode has its own command chain: in `MANUAL` (20 s) no acceleration, attitude or rate command is recorded - the pilot is on the surfaces (the roll swings to {{ max(abs(ctrl.roll), 112, 132) :.0f }}°), and those loops are **not counted** while they are not in control; in `ATT_HOLD` (8 s) the attitude is commanded with no acceleration command above it. A manual phase is an event, not a failure of the controller.

[[states mode | table]]

## What the app found by itself

[[moments]]

## Stage by stage

### The simulation on its own

The angle of attack passes its {{ALPHA}}° bound for half a second at 150 s (to {{ max({6dof.alpha}) :.0f }}°). The recording also ends in the air: the app continues the track to the ground as a body with no lift and no thrust and says where and when it would arrive (a map's ⋯ ▸ *Continue to the ground* draws it).

[[chain sixdof]]

### The model's data

The parameters file beside the recording (`mission_run.model.json`) is checked against physical rules - signs, ranges, the centre of gravity against the neutral point. One datum is wrong: `Cnb` has the sign of a directionally unstable aircraft.

[[chain model]]

### Sensors

Each sensor against the truth: the magnetometer reads {{ mean({mag.heading} - {6dof.att.yaw}, 20, 60) :.0f }}° off, the GPS is silent for 4 s from 60 s, the barometer is 2 m high (inside its bound).

[[chain sensors]]

### Navigation

Two faults that the truth shows and that the navigation's own consistency shows too, without the truth: its north velocity jumps 6 m/s for 6 s from 170 s (it stops agreeing with its own position and with the IMU), and its position walks 25 m away between 185 and 200 s. The second solution (`ekf.*`) resets 9 m at 120 s, and its roll is logged in radians among degrees - the units check across the chain names both signals.

[[chain navigation]]

[[navigation | ref 6dof, position, top 2]]

### Guidance

The loops follow; the path does not: the cruise's waypoint is passed 150 m away, and the leg to it is off its line.

[[chain guidance]]

### Control

The pitch-rate loop rings at 1.5 Hz between 160 and 170 s (a gain too high: up to {{ max(abs(ctrl.q - ctrl.q_cmd), 160, 170) :.0f }}°/s off its command). The roll loop is sound outside the manual phase. A frequency sweep in the roll-rate command (82 - 98 s, 0.2 - 2 Hz) gives the loop's response - its bandwidth, delay and margins - in `[[chain response]]`; its tracking is judged outside the sweep.

[[chain control]]

[[chain response]]

### Actuators and mixer

The right aileron's servo moves at most 30°/s where the left one keeps up with its command; the mixer is recognised as a V-tail mixer, the mixer written in the model file is the one the recording shows, and both ailerons sit at their ±{{STOP}}° stops through the turn (the roll gives way first).

[[chain actuators]]

[[chain mixer]]

## Conclusion

- **Not valid as it is:** the navigation fault at 170 - 200 s, the second solution's roll in radians, the missed waypoint, the ringing pitch-rate loop, the magnetometer's bias and the model's `Cnb` each need a fix before the next run; the angle of attack at 150 s needs an explanation.
- **Limitations to accept or fix:** the slow right aileron, the ailerons at their stops in the turn, the GPS gap.
- **Not a failure:** the manual phase - found as an event (its own command chain) and left out of the roll loop's verdict.
- **Next:** fix, record the same names again and open this report on the new file - every part fills itself.
"""

REPORT_HE = r"""# הקלטה של טייס אוטומטי, נבדקת מקצה לקצה

**השאלה:** האם השרשרת כולה - המודל, החיישנים, הניווט, ההנחיה, הבקרה, המפעילים - תקפה בריצה הזאת?

**התשובה:** לא כמו שהיא: תקלת הניווט ב-170 - 200 ש', הגלגול של פתרון הניווט השני שנרשם ברדיאנים, נקודת הציון שהוחמצה, חוג קצב העלרוד המתנדנד, ההטיה של המגנטומטר וה-`Cnb` של המודל - כל אחד דורש תיקון. הרצועה למטה נותנת את המצב של כל שלב; לחיצה פותחת אותו.

[[chain strip]]

[[summary]]

## מה הוקלט

טיסה סינתטית אחת של כלי אוטונומי גנרי, 240 שניות ב-10 הרץ: המראה, טיפוס, שיוט עם 20 שניות של הטסה ידנית, פנייה והנמכה. ההקלטה מחזיקה את כל השרשרת - האמת של הסימולציה (`6dof.*`) עם קובץ המודל שלה, החיישנים, שני פתרונות ניווט (`ins.*`, `ekf.*`) וה-IMU, ההנחיה עם נקודות הציון והמטרה (`gdn.*`, `wp.*`, `target.*`), חוגי המצב הזוויתי והקצב (`ctrl.*`), הסרווים (`act.*`) והמיקסר (`mix.*`). השמות הם אלה של *עזרה ▸ תנו שמות לסיגנלים*, ולכן האפליקציה מזהה כל שלב בעצמה ובודקת כל אחד מול הבא אחריו: פקודה מול מה שעקב אחריה, חיישן והניווט מול האמת, נתוני המודל מול הפיזיקה.

בכל שלב הושתלה תקלה כדי שהבדיקות ימצאו אותה. שום דבר בהמשך לא סומן ביד.

## פסק הדין: כל שלב, כל רכיב

[[chain table]]

## התרחיש

המודים נקראים מעמודת הטקסט `mode`, ולכל מוד שרשרת פקודות משלו: ב-`MANUAL` (20 ש') לא נרשמת פקודת תאוצה, זווית או קצב - הטייס על המשטחים (הגלגול מגיע ל-{{ max(abs(ctrl.roll), 112, 132) :.0f }}°), והחוגים האלה **אינם נספרים** כשהם לא בשליטה; ב-`ATT_HOLD` (8 ש') הזווית מפוקדת בלי פקודת תאוצה מעליה. שלב ידני הוא אירוע, לא כישלון של הבקר.

[[states mode | table]]

## מה האפליקציה מצאה בעצמה

[[moments]]

## שלב אחרי שלב

### הסימולציה לבדה

זווית ההתקפה עוברת את הגבול של {{ALPHA}}° לחצי שנייה ב-150 ש' (עד {{ max({6dof.alpha}) :.0f }}°). ההקלטה גם נגמרת באוויר: האפליקציה ממשיכה את המסלול עד הקרקע כגוף בלי עילוי ובלי דחף, ואומרת איפה ומתי הוא היה מגיע (במפה: ⋯ ▸ *המשך עד הקרקע* מצייר את זה).

[[chain sixdof]]

### נתוני המודל

קובץ הפרמטרים שלצד ההקלטה (`mission_run.model.json`) נבדק מול כללים פיזיקליים - סימנים, תחומים, מרכז הכובד מול הנקודה הנייטרלית. נתון אחד שגוי: ל-`Cnb` יש סימן של מטוס לא יציב כיוונית.

[[chain model]]

### חיישנים

כל חיישן מול האמת: המגנטומטר סוטה ב-{{ mean({mag.heading} - {6dof.att.yaw}, 20, 60) :.0f }}°, ה-GPS שותק 4 שניות מ-60 ש', הברומטר גבוה ב-2 מ' (בתוך הגבול שלו).

[[chain sensors]]

### ניווט

שתי תקלות שהאמת מראה, ושגם העקביות של הניווט עם עצמו מראה - בלי האמת: המהירות צפונה קופצת ב-6 מ'/ש' למשך 6 שניות מ-170 ש' (היא מפסיקה להתאים למיקום של הניווט עצמו ול-IMU), והמיקום מתרחק 25 מ' בין 185 ל-200 ש'. פתרון הניווט השני (`ekf.*`) מתאפס ב-9 מ' ב-120 ש', והגלגול שלו נרשם ברדיאנים בין מעלות - בדיקת היחידות לאורך השרשרת נוקבת בשני הסיגנלים.

[[chain navigation]]

[[navigation | ref 6dof, position, top 2]]

### הנחיה

החוגים עוקבים; המסלול לא: נקודת הציון של השיוט נחלפת במרחק 150 מ', והקטע אליה רחוק מהקו שלו.

[[chain guidance]]

### בקרה

חוג קצב העלרוד מתנדנד ב-1.5 הרץ בין 160 ל-170 ש' (הגבר גבוה מדי: עד {{ max(abs(ctrl.q - ctrl.q_cmd), 160, 170) :.0f }}°/ש' מהפקודה). חוג הגלגול תקין מחוץ לשלב הידני. סריקת תדר בפקודת קצב הגלגול (82 - 98 ש', 0.2 - 2 הרץ) נותנת את תגובת החוג - רוחב הסרט, ההשהיה והשוליים - ב-`[[chain response]]`; העקיבה שלו נשפטת מחוץ לסריקה.

[[chain control]]

[[chain response]]

### מפעילים ומיקסר

הסרוו של מאזנת ימין נע לכל היותר 30°/ש', בעוד השמאלי עומד בקצב הפקודה; המיקסר מזוהה כמיקסר של זנב V, המיקסר שבקובץ המודל הוא זה שההקלטה מראה, ושתי המאזנות יושבות על המעצורים שלהן ב-‎±{{STOP}}° לאורך הפנייה (הגלגול מוותר ראשון).

[[chain actuators]]

[[chain mixer]]

## מסקנה

- **לא תקף כמו שהוא:** תקלת הניווט ב-170 - 200 ש', הגלגול של פתרון הניווט השני ברדיאנים, נקודת הציון שהוחמצה, חוג קצב העלרוד המתנדנד, ההטיה של המגנטומטר וה-`Cnb` של המודל - כל אחד דורש תיקון לפני הריצה הבאה; זווית ההתקפה ב-150 ש' דורשת הסבר.
- **מגבלות לקבל או לתקן:** מאזנת ימין האיטית, המאזנות על המעצורים בפנייה, הפער ב-GPS.
- **לא כישלון:** השלב הידני - נמצא כאירוע (עם שרשרת פקודות משלו) והושאר מחוץ לפסק הדין של חוג הגלגול.
- **הלאה:** לתקן, להקליט שוב באותם שמות ולפתוח את הדוח הזה על הקובץ החדש - כל חלק מתמלא מעצמו.
"""
REPORT = {lang: text.replace("{{ALPHA}}", "%g" % ALPHA_LIMIT).replace("{{STOP}}", "%g" % SURFACE_STOP)
          for lang, text in (("en", REPORT_EN), ("he", REPORT_HE))}


def _write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main(out=None) -> None:
    out = out or os.path.join(REPO_EXAMPLES, "gnc_end_to_end")
    os.makedirs(out, exist_ok=True)
    for lang, suffix in (("en", ""), ("he", ".he")):
        _write(os.path.join(out, f"mission_run.template{suffix}.json"), json.dumps(template(lang), indent=1, ensure_ascii=False) + "\n")
        _write(os.path.join(out, f"mission_run_report{suffix}.md"), REPORT[lang])
    print("gnc layout ->", out)


if __name__ == "__main__":
    main()
