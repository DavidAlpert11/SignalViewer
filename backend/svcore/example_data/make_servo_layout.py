#!/usr/bin/env python3
"""EX: the layout and the written report of the "simulation against its requirements" example (`servoStep`).

The recordings are written by make_simulation_examples.py (servo_step.mat, process_plant.h5 and their checks files);
this module writes what makes the example open ready: a Signal Viewer template in each language (the tabs, the limit
lines, the written report) and the same report as plain text for `signalviewer-cli report --doc`:

    simulation/servo_step.template.json      simulation/servo_step.template.he.json
    simulation/servo_step_report.md          simulation/servo_step_report.he.md

    python tools/make_servo_layout.py        # writes examples/simulation/
"""
import json
import os
from typing import Any, Dict, List, Optional, Sequence

from . import REPO_EXAMPLES

FILES = ["servo_step.mat", "process_plant.h5"]
GREY, BLUE, RED, GREEN, AMBER, PURPLE = "#8B949E", "#3D8BFD", "#E5534B", "#4CC38A", "#F2A93B", "#B083F0"
OVERSHOOT_LIMIT = 10.8            # 8 % above the 10-unit step: servo_step.checks.json's first requirement

WORDS: Dict[str, Dict[str, Any]] = {
    "en": {
        "name": "A simulation against its requirements",
        "desc": "A Simulink servo and an HDF5 process model, each judged by its requirements file.",
        "slots": {"servo": "Servo step (Simulink .mat)", "plant": "Process plant (HDF5)"},
        "tabs": ["Step response", "Drive current", "Process: set point", "Process: disturbance"],
        "pos": "Position against the command - the line is the 8 % overshoot limit",
        "cur": "Motor current - the lines are the drive's ±60 A",
        "cur2": "Motor current and position",
        "cmd": "command", "posl": "position", "curl": "current",
        "temp": "Tank temperature against its set point", "heater": "Heater power: the controller's output and the plant's input",
        "inflow": "Inflow - the disturbance from 1500 s", "temp2": "Tank temperature", "setp": "set point", "templ": "temperature",
    },
    "he": {
        "name": "סימולציה מול הדרישות שלה",
        "desc": "סרוו של Simulink ומודל תהליך ב-HDF5, כל אחד נשפט לפי קובץ הדרישות שלו.",
        "slots": {"servo": "מדרגת סרוו (Simulink .mat)", "plant": "מפעל תהליך (HDF5)"},
        "tabs": ["תגובת מדרגה", "זרם המנוע", "תהליך: נקודת העבודה", "תהליך: הפרעה"],
        "pos": "המיקום מול הפקודה - הקו הוא גבול החריגה של 8%",
        "cur": "זרם המנוע - הקווים הם ‎±60 A של הדרייבר",
        "cur2": "זרם המנוע והמיקום",
        "cmd": "פקודה", "posl": "מיקום", "curl": "זרם",
        "temp": "טמפרטורת המיכל מול נקודת העבודה שלו", "heater": "הספק החימום: פלט הבקר וכניסת המפעל",
        "inflow": "הזרימה הנכנסת - ההפרעה מ-1500 שניות", "temp2": "טמפרטורת המיכל", "setp": "נקודת עבודה", "templ": "טמפרטורה",
    },
}


def _sig(name: str, slot: str, color: str, label: Optional[str] = None, **kw) -> dict:
    return {"name": name, "slot": slot, "color": color, "width": 1.5, **({"label": label} if label else {}), **kw}


def _plot(title: str, sigs: Sequence[dict], **kw) -> dict:
    return {"title": title, "signals": list(sigs), **kw}


def template(lang: str) -> dict:
    """The layout as a Signal Viewer template (version 2): signals by name from two file slots - it opens on these
    recordings, or on another servo / process run recorded with the same names - and the written report."""
    W = WORDS[lang]
    tabs = [
        {"name": W["tabs"][0], "rows": 2, "cols": 1, "linkX": True, "rowSizes": [2, 1], "plots": [
            _plot(W["pos"], [_sig("cmd.pos_cmd", "servo", GREY, W["cmd"]),
                             _sig("plant.pos", "servo", BLUE, W["posl"], limits={"hi": OVERSHOOT_LIMIT})]),
            _plot(W["cur"], [_sig("drive.current", "servo", AMBER, W["curl"], limits={"lo": -60, "hi": 60})])]},
        {"name": W["tabs"][1], "rows": 1, "cols": 1, "linkX": True, "plots": [
            _plot(W["cur2"], [_sig("drive.current", "servo", AMBER, W["curl"]),
                              _sig("plant.pos", "servo", BLUE, W["posl"], axis="right")])]},
        {"name": W["tabs"][2], "rows": 2, "cols": 1, "linkX": True, "rowSizes": [2, 1], "plots": [
            _plot(W["temp"], [_sig("controller/setpoint_C", "plant", GREY, W["setp"]),
                              _sig("plant/temperature_C", "plant", RED, W["templ"])]),
            _plot(W["heater"], [_sig("controller/output_kW", "plant", PURPLE), _sig("plant/heater_kW", "plant", GREEN)])]},
        {"name": W["tabs"][3], "rows": 2, "cols": 1, "linkX": True, "plots": [
            _plot(W["inflow"], [_sig("plant/inflow_lps", "plant", AMBER)]),
            _plot(W["temp2"], [_sig("controller/setpoint_C", "plant", GREY, W["setp"]),
                               _sig("plant/temperature_C", "plant", RED, W["templ"])])]},
    ]
    return {"version": 2, "id": f"servo-step-{lang}", "name": W["name"], "description": W["desc"],
            "slots": [{"id": s, "name": W["slots"][s], "file": f} for s, f in zip(("servo", "plant"), FILES)],
            "tabs": tabs, "report": {"v": 1, "text": REPORT[lang]}}


REPORT_EN = r"""# A simulation against its requirements

**The question:** do two simulations - a servo and a heated tank - meet the requirements files beside them?

**The answer:** each fails one: the servo its overshoot (raise `Kd` or rate-limit the command), the tank staying within 1 °C of the set point after the inflow returns (add feed-forward from the inflow); every other requirement holds.

## The question

Two simulation outputs, each judged by a requirements file that sits beside it (`servo_step.checks.json`, `process_plant.checks.json`) - the same files *Checks* and `signalviewer-cli check` read:

1. **A servo** logged by Simulink (a MATLAB `.mat`): the command, the position at 1 kHz and the motor current at 200 Hz. The command steps from 0 to 10 at 1 s and back down by 5 at 4 s. Required: rise in 0.6 s, overshoot at most 8 %, settle within 2 % in 1.5 s, steady-state error at most 0.05, current within the drive's 60 A.
2. **A heated tank** (an HDF5 file): temperature, heater power and inflow at 10 Hz, the controller's set point and output at 1 Hz. Required: reach the new set point in 6 minutes, stay within 1 °C of it, heater within 4 kW.

## The verdict

[[requirements]]

## What the servo does

The step is 0 to 10, so 8 % is 10.8. The position peaks at {{ max({plant.pos}) :.2f }}: that is {{ (max({plant.pos}) - 10) * 10 :.1f }} % of the step - over the limit, so the overshoot requirement fails while the rise time, the settling and the steady-state error all hold. The current peaks at {{ max({drive.current}) :.1f }} A: during the rise the controller asks for more than the drive's 60 A and the drive saturates there - the current requirement holds, with no margin.

[[plot cmd.pos_cmd, plant.pos]]

The step measures, as *Checks* reads them from the position on every sample (the first step, 0 to 10 at 1 s):

| Measure | Measured | Required | |
|---|---|---|---|
| Rise time, 10 to 90 % | 0.478 s | at most 0.6 s | ✔ |
| Overshoot | 10.78 % at 1.913 s | at most 8 % | ✖ |
| Settling within 2 % | 1.127 s | at most 1.5 s | ✔ |
| Steady-state error, last 0.5 s | 0.0001 | at most 0.05 | ✔ |

The step back down (10 to 5 at 4 s) rings the same way.

The likely cause is in the gains: `Kp = 90`, `Kd = 7.2` for a 1 kg mass - a damping ratio of about 0.49 where an overshoot of 8 % needs about 0.63. More `Kd` closes it; rerun the model and open the new `.mat` beside this one to see it.

## The same check on a second kind of file

The tank is read from an HDF5 file with its time axes in two groups (`plant/` at 10 Hz, `controller/` at 1 Hz); the same requirements machinery judges it. The set point goes from 55 to 65 °C at 600 s and the tank reaches it in about 352 s - inside the 6 minutes. Then the inflow rises from 1.0 to 1.8 l/s at 1500 s: the temperature sags to 57.8 °C at 1738 s - 7.2 °C under the set point - and, when the inflow returns to normal at 1800 s, overshoots to 67.9 °C and takes minutes to come back, so the requirement to stay within 1 °C of the set point fails - the loop is too slow to reject the disturbance.

[[plot plant/temperature_C, controller/setpoint_C]]

[[plot plant/inflow_lps]]

## What to do next

- Servo: raise `Kd`, or slow the command with a rate limit; the overshoot limit is the only failing requirement.
- Tank: add feed-forward from the inflow, or raise the controller's gain; the settling requirement already holds.
- Keep the checks files with the models - every new run is judged by the same requirements: `signalviewer-cli check run.mat` for a pipeline.
"""

REPORT_HE = r"""# סימולציה מול הדרישות שלה

**השאלה:** האם שתי סימולציות - סרוו ומיכל מחומם - עומדות בקובצי הדרישות שלידן?

**התשובה:** כל אחת נכשלת באחת: הסרוו בחריגה (להגדיל את `Kd` או להגביל את קצב הפקודה), המיכל בהישארות בטווח 1 °C מנקודת הקביעה אחרי שהזרימה חוזרת (להוסיף קדימה-הזנה מהזרימה); כל שאר הדרישות מתקיימות.

## השאלה

שני פלטים של סימולציה, וכל אחד נשפט לפי קובץ דרישות שיושב לידו (`servo_step.checks.json`, `process_plant.checks.json`) - אותם קבצים ש*בדיקות* ו-`signalviewer-cli check` קוראים:

1. **סרוו** שנרשם ב-Simulink (קובץ `.mat` של MATLAB): הפקודה, המיקום ב-1 קילוהרץ וזרם המנוע ב-200 הרץ. הפקודה עולה מ-0 ל-10 בשנייה 1 וחוזרת למטה ב-5 בשנייה 4. הדרישות: עלייה תוך 0.6 שניות, חריגה של 8% לכל היותר, התייצבות בתוך 2% תוך 1.5 שניות, שגיאה במצב מתמיד של 0.05 לכל היותר, זרם בתוך 60 A של הדרייבר.
2. **מיכל מחומם** (קובץ HDF5): טמפרטורה, הספק חימום וזרימה ב-10 הרץ, נקודת העבודה והפלט של הבקר ב-1 הרץ. הדרישות: להגיע לנקודת העבודה החדשה תוך 6 דקות, להישאר בטווח 1 מעלה ממנה, חימום עד 4 קילוואט.

## פסק הדין

[[requirements]]

## מה הסרוו עושה

המדרגה היא מ-0 ל-10, ולכן 8% הם 10.8. המיקום מגיע לשיא של {{ max({plant.pos}) :.2f }}: זה {{ (max({plant.pos}) - 10) * 10 :.1f }}% מהמדרגה - מעל הגבול, ולכן דרישת החריגה נכשלת בזמן שזמן העלייה, ההתייצבות והשגיאה במצב מתמיד כולם מתקיימים. הזרם מגיע ל-{{ max({drive.current}) :.1f }} A: בזמן העלייה הבקר מבקש יותר מ-60 A של הדרייבר והדרייבר רווי שם - דרישת הזרם מתקיימת, בלי שום מרווח.

[[plot cmd.pos_cmd, plant.pos]]

מדדי המדרגה, כפי ש*בדיקות* קוראת אותם מהמיקום על כל דגימה (המדרגה הראשונה, מ-0 ל-10 בשנייה 1):

| מדד | נמדד | נדרש | |
|---|---|---|---|
| זמן עלייה, 10 עד 90% | 0.478 שניות | עד 0.6 שניות | ✔ |
| חריגה | 10.78% ב-1.913 שניות | עד 8% | ✖ |
| התייצבות בתוך 2% | 1.127 שניות | עד 1.5 שניות | ✔ |
| שגיאה במצב מתמיד, 0.5 שניות אחרונות | 0.0001 | עד 0.05 | ✔ |

המדרגה חזרה למטה (מ-10 ל-5 בשנייה 4) מתנודדת באותו אופן.

הסיבה הסבירה היא בבקרה: `Kp = 90`, `Kd = 7.2` למסה של 1 ק"ג נותנים יחס שיכוך של כ-0.49, בעוד שחריגה של 8% מחייבת כ-0.63. הגדלת `Kd` סוגרת את זה; מריצים את המודל מחדש ופותחים את ה-`.mat` החדש ליד זה כדי לראות.

## אותה בדיקה על סוג קובץ שני

המיכל נקרא מקובץ HDF5 שצירי הזמן שלו בשתי קבוצות (`plant/` ב-10 הרץ, `controller/` ב-1 הרץ); אותו מנגנון דרישות שופט אותו. נקודת העבודה עולה מ-55 ל-65 מעלות בשנייה 600 והמיכל מגיע אליה אחרי כ-352 שניות - בתוך 6 הדקות. אחר כך הזרימה עולה מ-1.0 ל-1.8 ליטר לשנייה בשנייה 1500: הטמפרטורה שוקעת עד 57.8 מעלות בשנייה 1738 - 7.2 מעלות מתחת לנקודת העבודה - וכשהזרימה חוזרת לרגילה בשנייה 1800 היא חורגת עד 67.9 מעלות וחוזרת רק אחרי דקות, ולכן הדרישה להישאר בטווח מעלה אחת מנקודת העבודה נכשלת - הלולאה איטית מדי לדחיית ההפרעה.

[[plot plant/temperature_C, controller/setpoint_C]]

[[plot plant/inflow_lps]]

## מה עושים עכשיו

- סרוו: מגדילים את `Kd`, או מאטים את הפקודה בעזרת מגביל קצב; דרישת החריגה היא היחידה שנכשלת.
- מיכל: מוסיפים קדימה-הזנה מהזרימה, או מגדילים את הגבר של הבקר; דרישת ההתייצבות כבר מתקיימת.
- שומרים את קובצי הדרישות ליד המודלים - כל הרצה חדשה נשפטת לפי אותן דרישות: `signalviewer-cli check run.mat` לצינור אוטומטי.
"""
REPORT = {"en": REPORT_EN, "he": REPORT_HE}


def main(out: Optional[str] = None) -> str:
    folder = out or os.path.join(REPO_EXAMPLES, "simulation")
    os.makedirs(folder, exist_ok=True)
    for lang, suffix in (("en", ""), ("he", ".he")):
        with open(os.path.join(folder, f"servo_step.template{suffix}.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(template(lang), f, indent=1, ensure_ascii=False)
            f.write("\n")
        with open(os.path.join(folder, f"servo_step_report{suffix}.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(REPORT[lang])
    return folder


if __name__ == "__main__":
    print(main())
