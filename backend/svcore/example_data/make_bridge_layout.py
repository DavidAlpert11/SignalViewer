#!/usr/bin/env python3
"""EX: the layout and the written report of the bridge-inspection example (`bridgeInspection`).

The recordings, the site file and the bridge's 3D model are written by make_bridge_inspection.py (sim_run.csv,
field_test.csv, site.json, bridge.obj, montecarlo/). This module writes what makes the example open ready: a Signal
Viewer template in each language (the tabs, the maps' objects, the written report) and the same report as plain text
for `signalviewer-cli report --doc`:

    bridge_inspection/bridge_inspection.template.json      bridge_inspection/bridge_inspection.template.he.json
    bridge_inspection/bridge_inspection_report.md          bridge_inspection/bridge_inspection_report.he.md

    python tools/make_bridge_layout.py                     # writes examples/bridge_inspection/

A template cannot carry the site: the bridge's 3D model is a file beside the recordings (a place holds its full path,
which is another on every computer). The example's guide line puts the site on the maps (frontend demoGuide.ts).
"""
import json
import os
from typing import Any, Dict, List, Optional, Sequence

from . import REPO_EXAMPLES

SIM_FILE, FIELD_FILE = "sim_run.csv", "field_test.csv"
GREY, BLUE, RED, GREEN, AMBER, PURPLE, CYAN = "#8B949E", "#3D8BFD", "#E5534B", "#4CC38A", "#F2A93B", "#B083F0", "#39C5CF"

WORDS: Dict[str, Dict[str, Any]] = {
    "en": {
        "name": "A bridge inspection - simulation and field test",
        "desc": "One inspection mission simulated and then flown: the two paths and what the vehicle believed on the maps, the navigation under the deck, the loops of the model against the vehicle's - and the written report.",
        "slots": {"sim": "The simulation (CSV)", "field": "The field test (CSV)"},
        "tabs": ["The mission", "Navigation under the deck", "The model against the vehicle", "Camera and battery"],
        "map3d": "The mission in 3D: simulated, flown, and what the vehicle believed", "map": "From above",
        "alt": "Altitude (m above sea level)", "sats": "GPS satellites - none under and beside the deck",
        "std": "The navigation's own uncertainty (m)", "veln": "Field test: north velocity, the navigation against the truth",
        "baro": "Field test: the barometer against the true altitude", "lidar": "Range to the structure (lidar, m)",
        "roll_sim": "Simulation: roll against its command", "roll_field": "Field test: roll against its command",
        "thrust": "Thrust level - the vehicle hovers higher than its model", "motor": "Motor 1 against its command (field test)",
        "gimbal": "Camera gimbal against its command (field test)", "shutter": "Photographs taken (shutter)",
        "volt": "Battery voltage (V)", "cur": "Battery current (A)",
        "sim": "simulation", "field": "field test", "believed": "believed (navigation)", "wp": "waypoint", "cmd": "command",
        "truth": "truth", "barol": "barometer",
    },
    "he": {
        "name": "בדיקת גשר - סימולציה וניסוי שדה",
        "desc": "משימת בדיקה אחת בסימולציה ואחר כך בטיסה: שני המסלולים ומה שהכלי האמין על המפות, הניווט מתחת לסיפון, החוגים של המודל מול אלה של הכלי - והדוח הכתוב.",
        "slots": {"sim": "הסימולציה (CSV)", "field": "ניסוי השדה (CSV)"},
        "tabs": ["המשימה", "ניווט מתחת לסיפון", "המודל מול הכלי", "מצלמה וסוללה"],
        "map3d": "המשימה בתלת־ממד: הסימולציה, הטיסה, ומה שהכלי האמין", "map": "מלמעלה",
        "alt": "גובה (מ' מעל פני הים)", "sats": "לווייני GPS - אין מתחת לסיפון ולצידו",
        "std": "אי־הוודאות של הניווט עצמו (מ')", "veln": "ניסוי השדה: מהירות צפונה, הניווט מול האמת",
        "baro": "ניסוי השדה: הברומטר מול הגובה האמיתי", "lidar": "טווח אל המבנה (לידאר, מ')",
        "roll_sim": "סימולציה: גלגול מול הפקודה", "roll_field": "ניסוי השדה: גלגול מול הפקודה",
        "thrust": "רמת הדחף - הכלי מרחף גבוה יותר מהמודל שלו", "motor": "מנוע 1 מול הפקודה (ניסוי השדה)",
        "gimbal": "גימבל המצלמה מול הפקודה (ניסוי השדה)", "shutter": "צילומים (תריס)",
        "volt": "מתח הסוללה (V)", "cur": "זרם הסוללה (A)",
        "sim": "סימולציה", "field": "ניסוי שדה", "believed": "האמין (ניווט)", "wp": "נקודת ציון", "cmd": "פקודה",
        "truth": "אמת", "barol": "ברומטר",
    },
}


def _sig(name: str, slot: str, color: str, label: Optional[str] = None, **kw) -> dict:
    return {"name": name, "slot": slot, "color": color, "width": 1.5, **({"label": label} if label else {}), **kw}


def _plot(title: str, sigs: Sequence[dict], **kw) -> dict:
    return {"title": title, "signals": list(sigs), **kw}


def _drone(name: str, group: str, slot: str, color: str, cls: str, track: str) -> dict:
    def role(n: str) -> dict:
        return {"name": f"{group}.{n}", "slot": slot}
    return {"name": name, "kind": "drone", "color": color, "angleUnit": "deg", "altRef": "msl", "trail": True, "cls": cls, "track": track,
            "roles": {"lat": role("lat"), "lon": role("lon"), "alt": role("alt"),
                      "roll": role("att.roll"), "pitch": role("att.pitch"), "yaw": role("att.yaw")}}


def _objects(W: Dict[str, Any]) -> List[dict]:
    """The simulation's path, the path flown (the field test's reference track) and the navigation's own position in
    the field test - where the vehicle believed it was; the waypoint in force as a point aimed at."""
    wp = {"name": W["wp"], "kind": "drone", "color": AMBER, "aim": "waypoint", "altRef": "msl", "trail": False,
          "roles": {k: {"name": f"wp.{k}", "slot": "field"} for k in ("lat", "lon", "alt")}}
    return [_drone(W["field"], "truth", "field", RED, "truth", "line"), _drone(W["believed"], "ins", "field", GREEN, "navigation", "dash"),
            _drone(W["sim"], "6dof", "sim", BLUE, "other", "line"), wp]


def template(lang: str) -> dict:
    """The layout as a Signal Viewer template (version 2) over two file slots: the simulation blue, the field test red,
    a command grey, the mission's phases as a lane over every time plot, the written report."""
    W = WORDS[lang]
    lane = [{"name": "mode", "slot": "field"}]
    objs = _objects(W)

    def both(title: str, name: str, **kw) -> dict:
        return _plot(title, [_sig(name, "sim", BLUE, W["sim"]), _sig(name, "field", RED, W["field"])], **kw)

    def pair(title: str, cmd: str, resp: str, slot: str, color: str) -> dict:
        return _plot(title, [_sig(cmd, slot, GREY, W["cmd"]), _sig(resp, slot, color)])
    tabs = [
        {"name": W["tabs"][0], "rows": 2, "cols": 2, "linkX": True, "lanes": lane, "rowSizes": [1.7, 1], "plots": [
            {"title": W["map3d"], "mode": "3d", "tail": 0, "signals": [], "objects": objs},
            {"title": W["map"], "mode": "geo", "tail": 0, "signals": [], "objects": objs},
            _plot(W["alt"], [_sig("6dof.alt", "sim", BLUE, W["sim"]), _sig("truth.alt", "field", RED, W["field"])]),
            both(W["lidar"], "lidar.range")]},
        {"name": W["tabs"][1], "rows": 2, "cols": 2, "linkX": True, "lanes": lane, "plots": [
            both(W["std"], "ins.pos_std"),
            both(W["sats"], "gps.sats"),
            _plot(W["veln"], [_sig("ins.vel.n", "field", GREEN, W["believed"]), _sig("truth.vel.n", "field", GREY, W["truth"])]),
            _plot(W["baro"], [_sig("baro.alt", "field", CYAN, W["barol"]), _sig("truth.alt", "field", GREY, W["truth"])])]},
        {"name": W["tabs"][2], "rows": 2, "cols": 2, "linkX": True, "lanes": lane, "plots": [
            pair(W["roll_sim"], "ctrl.roll_cmd", "ctrl.roll", "sim", BLUE),
            pair(W["roll_field"], "ctrl.roll_cmd", "ctrl.roll", "field", RED),
            both(W["thrust"], "mix.thrust"),
            pair(W["motor"], "act.motor1_cmd", "act.motor1", "field", AMBER)]},
        {"name": W["tabs"][3], "rows": 2, "cols": 2, "linkX": True, "lanes": lane, "plots": [
            pair(W["gimbal"], "gimbal.pitch_cmd", "gimbal.pitch", "field", PURPLE),
            both(W["shutter"], "cam.shutter"),
            both(W["volt"], "batt.voltage"),
            both(W["cur"], "batt.current")]},
    ]
    return {"version": 2, "id": f"bridge-inspection-{lang}", "name": W["name"], "description": W["desc"],
            "slots": [{"id": "sim", "name": W["slots"]["sim"], "file": SIM_FILE}, {"id": "field", "name": W["slots"]["field"], "file": FIELD_FILE}],
            "tabs": tabs, "report": {"v": 1, "text": REPORT[lang]}}


REPORT_EN = r"""# A bridge inspection: the simulation and the field test

**The question:** does the inspection plan that passed in the simulation hold in the field?

**The answer:** no - the simulation said 100 % with room to spare; in the field the vehicle inspected fewer points than required and came inside the distance to keep, because its navigation without GPS drifts more, and it answers slower, than its model allows.

[[summary]]

## The mission

A small multirotor with a camera inspects a road bridge: 32 points to photograph on the deck's two faces, on the four faces of each pier and under the deck. The mission was planned and flown in a simulation (`sim_run.csv`), then flown for real (`field_test.csv`, its reference a track processed after the flight, `truth.*`). Both are judged by one file beside them, `site.json`: the bridge's bodies, the points, the camera's range and field of view, the distance to keep and the coverage required.

Three questions decide whether an inspection worked, and a fourth comes with every simulation:

1. Were the points inspected - in range, in view, from the front of their surface, nothing in between, when a photograph was taken?
2. How near did the vehicle come to the structure?
3. Does the vehicle know? Under the deck there is no GPS; the navigation drifts and the controller flies the drifted position along the plan.
4. Is the model right - and what in it should change?

## Inspected, clear of the structure - and what the vehicle believes

The simulation passes all three. The field test does not: the coverage falls below the share required, the vehicle comes nearer to an abutment than the distance to keep, and its navigation **believes every point was photographed**. The mission report the vehicle would hand in is wrong, and only the reference track shows it.

[[chain mission]]

## Where the navigation went

Each recording's navigation against its own reference. In the simulation the error stays small under the deck; in the field the GPS is lost for longer and the error grows to several metres - the size of the gap between the camera and a pier's face.

[[navigation | position, top 1]]

## The model against reality

The same measures taken on the simulation and on the test, each on its own samples, the different ones first with what in the model to look at.

[[chain fidelity]]

## The physical model from the flight

The vehicle's physics fitted from each recording - thrust, drag, the moments, each loop's time constant. The flight's value over the simulation's is the factor to put on the model's parameter.

[[chain identify]]

## Conclusion

- **The plan is not valid as simulated:** the simulation said 100 % with room to spare; the vehicle inspected fewer points than required and came inside the distance to keep.
- **Why:** the navigation without GPS drifts more than the model allows (longer outages, a compass bent near the steel, a noisier barometer), and the vehicle answers slower and with more drag than its model.
- **What to do:** put the factors of the last section into the model, widen the GPS outage and the sensors' errors to the levels measured, and run the Monte-Carlo again (`montecarlo/`, twelve runs here) - the plan is chosen by the share of runs that reach the coverage with no body approached, with its interval:

```
signalviewer-cli report "examples/bridge_inspection/montecarlo/*.csv" --doc runs.md --out runs.html
```

with `runs.md` holding `[[chain mission | table]]`.
"""

REPORT_HE = r"""# בדיקת גשר: הסימולציה וניסוי השדה

**השאלה:** האם תוכנית הבדיקה שעברה בסימולציה מחזיקה בשדה?

**התשובה:** לא - הסימולציה אמרה 100% עם מרווח; בשדה הכלי בדק פחות נקודות מהנדרש ונכנס לתוך המרחק שיש לשמור, כי הניווט שלו בלי GPS נסחף יותר, והוא מגיב לאט יותר, ממה שהמודל שלו מניח.

[[summary]]

## המשימה

רחפן קטן עם מצלמה בודק גשר כביש: 32 נקודות לצילום על שתי הפאות של הסיפון, על ארבע הפאות של כל עמוד ומתחת לסיפון. המשימה תוכננה והוטסה בסימולציה (`sim_run.csv`), ואחר כך הוטסה באמת (`field_test.csv`; הייחוס שלו הוא מסלול שעובד אחרי הטיסה, `truth.*`). שתיהן נשפטות לפי קובץ אחד שלצידן, `site.json`: גופי הגשר, הנקודות, הטווח ושדה הראייה של המצלמה, המרחק שיש לשמור והכיסוי הנדרש.

שלוש שאלות מכריעות אם בדיקה הצליחה, ורביעית באה עם כל סימולציה:

1. האם הנקודות נבדקו - בטווח, בשדה הראייה, מול חזית המשטח שלהן, בלי שום דבר באמצע, ברגע שצולמה תמונה?
2. כמה קרוב הכלי הגיע למבנה?
3. האם הכלי יודע? מתחת לסיפון אין GPS; הניווט נסחף והבקר מטיס את המיקום הסחוף לאורך התוכנית.
4. האם המודל נכון - ומה בו צריך להשתנות?

## נבדק, רחוק מהמבנה - ומה שהכלי מאמין

הסימולציה עוברת את שלוש השאלות. ניסוי השדה לא: הכיסוי יורד מתחת לנדרש, הכלי מתקרב לאחד מנציבי הקצה יותר מהמרחק שיש לשמור, והניווט שלו **מאמין שכל נקודה צולמה**. דוח המשימה שהכלי היה מגיש שגוי, ורק מסלול הייחוס מראה את זה.

[[chain mission]]

## לאן הלך הניווט

הניווט של כל הקלטה מול הייחוס שלה. בסימולציה השגיאה נשארת קטנה מתחת לסיפון; בשדה ה-GPS אובד לזמן ארוך יותר והשגיאה גדלה לכמה מטרים - גודל המרווח שבין המצלמה לפאה של עמוד.

[[navigation | position, top 1]]

## המודל מול המציאות

אותם מדדים נלקחים בסימולציה ובניסוי, כל אחד על הדגימות שלו; השונים ראשונים, ולצד כל אחד מה לבדוק במודל.

[[chain fidelity]]

## המודל הפיזיקלי מתוך הטיסה

הפיזיקה של הכלי מותאמת מכל הקלטה - דחף, גרר, המומנטים, קבוע הזמן של כל חוג. הערך של הטיסה חלקי הערך של הסימולציה הוא המקדם שיש לשים על הפרמטר של המודל.

[[chain identify]]

## מסקנה

- **התוכנית אינה תקפה כפי שהודמתה:** הסימולציה אמרה 100% עם מרווח; הכלי בדק פחות נקודות מהנדרש ונכנס לתוך המרחק שיש לשמור.
- **למה:** הניווט בלי GPS נסחף יותר ממה שהמודל מניח (נפילות ארוכות יותר, מצפן שמוסט ליד הפלדה, ברומטר רועש יותר), והכלי מגיב לאט יותר ועם יותר גרר מהמודל שלו.
- **מה לעשות:** להכניס למודל את המקדמים של הפרק האחרון, להרחיב את נפילת ה-GPS ואת שגיאות החיישנים לרמות שנמדדו, ולהריץ שוב את המונטה־קרלו (`montecarlo/`, כאן שתים־עשרה ריצות) - תוכנית נבחרת לפי חלק הריצות שמגיעות לכיסוי בלי להתקרב לאף גוף, עם רווח הסמך שלו:

```
signalviewer-cli report "examples/bridge_inspection/montecarlo/*.csv" --doc runs.md --out runs.html
```

כש-`runs.md` מחזיק את `[[chain mission | table]]`.
"""
REPORT = {"en": REPORT_EN, "he": REPORT_HE}


def _write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main(out=None) -> None:
    out = out or os.path.join(REPO_EXAMPLES, "bridge_inspection")
    os.makedirs(out, exist_ok=True)
    for lang, suffix in (("en", ""), ("he", ".he")):
        _write(os.path.join(out, f"bridge_inspection.template{suffix}.json"), json.dumps(template(lang), indent=1, ensure_ascii=False) + "\n")
        _write(os.path.join(out, f"bridge_inspection_report{suffix}.md"), REPORT[lang])
    print("bridge layout ->", out)


if __name__ == "__main__":
    main()
