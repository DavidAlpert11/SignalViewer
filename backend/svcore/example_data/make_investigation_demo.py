"""Writes examples/investigate/: three quadcopter runs made to try the Investigate tools on - "find what went wrong".

    python tools/make_investigation_demo.py

The same mission (takeoff, AUTO with three wind gusts, loiter, land) flown three times, 50 Hz, 120 s:
  heavy_payload.csv            2.4 kg - at each gust motor 3 runs out of headroom (saturates near 2000) and
                               the roll leaves its set point for about a second;
  light_payload.csv            1.2 kg - the same gusts, enough headroom, the roll holds;
  heavy_payload_new_props.csv  2.4 kg again with larger propellers (the fix, flown to check it): the same thrust at a
                               lower motor output - motor 3 peaks near 1950 at the gusts, the roll holds.
(The first two are fixtures of many tests: their bytes stay as they are - the third run's own draws come after theirs.)
Built in this order on purpose, so the tools have a known answer: the gust (Wind) comes first,
the vibration (Vibe_Z) follows about 0.1 s later, motor 3 saturates about 0.1 s after that, and the
roll error comes about 0.15 s after the saturation. See examples/investigate/README.md.

And the example's layout and report: investigate.template.json / investigate.template.he.json (the tabs, the two
conditions - the roll error and motor 3 at its limit - and the written report) and investigate_report.md / .he.md (the
same report for `signalviewer-cli report --doc`, without the part only the app fills: the investigation's own steps).
"""
import json
import os
from typing import Dict, List, Optional

import numpy as np

from . import REPO_EXAMPLES

RATE, DUR = 50.0, 120.0
GUSTS = (38.0, 63.0, 91.0)
MODES = [(0, "TAKEOFF"), (12, "AUTO"), (100, "LOITER"), (110, "LAND")]


def bump(t, at, rise=0.25, hold=0.8, fall=0.6):
    """0 -> 1 -> 0: a smooth step up at `at`, held, then down."""
    up = np.clip((t - at) / rise, 0, 1)
    down = np.clip((t - (at + rise + hold)) / fall, 0, 1)
    return (0.5 - 0.5 * np.cos(np.pi * up)) * (1 - (0.5 - 0.5 * np.cos(np.pi * down)))


def run(payload: float, seed: int, props: bool = False):
    """One run's columns. props: the larger propellers - the hover (and so every motor) 230 lower, the gust's extra
    demand the same."""
    rng = np.random.default_rng(seed)
    t = np.arange(0, DUR, 1 / RATE)
    mode_i = np.zeros(len(t), int)
    for k, (start, _) in enumerate(MODES):
        mode_i[t >= start] = k
    alt = np.interp(t, [0, 12, 100, 110, 120], [0, 30, 30, 30, 0])
    wind = 2.0 + 0.3 * rng.normal(size=len(t)).cumsum() / 40
    vibe = 0.8 + 0.05 * rng.normal(size=len(t))
    sat = np.zeros(len(t))
    for g in GUSTS:
        wind += 9.0 * bump(t, g)
        vibe += 2.5 * bump(t, g + 0.1)
        sat += bump(t, g + 0.2, rise=0.15, hold=0.6, fall=0.4)
    hover = 1450 + 120 * payload - (230 if props else 0)
    m = [hover + 15 * rng.normal(size=len(t)) for _ in range(4)]
    # motor 3 works against the gust: with the heavy payload it reaches its limit
    need = hover + 260 * sat * (1.0 + 0.6 * (payload > 2))
    m[2] = np.minimum(need + 15 * rng.normal(size=len(t)), 2000)
    m[0] = m[0] - 120 * sat
    des_roll = 2.0 * np.sin(2 * np.pi * t / 30) * (mode_i == 1)
    lacking = np.clip(need - 2000, 0, None) / 60                       # what the motor could not give
    roll_err = np.zeros(len(t))
    shift = int(0.15 * RATE)
    roll_err[shift:] = lacking[:-shift] * 6.0                          # the roll answers 0.15 s later
    roll = des_roll + roll_err + 0.4 * rng.normal(size=len(t)) + (0.0 if payload > 2 else 0.8 * sat)
    batt = 16.8 - 0.012 * t * (1 + 0.3 * payload) - 0.002 * (sum(m) / 4 - 1450)
    cols = {
        "Time": t, "Mode": np.array([MODES[i][1] for i in mode_i]), "Alt": alt + 0.2 * rng.normal(size=len(t)),
        "DesRoll": des_roll, "Roll": roll, "Pitch": 1.5 * rng.normal(size=len(t)) / 3,
        "Motor1": m[0], "Motor2": m[1], "Motor3": m[2], "Motor4": m[3],
        "Vibe_Z": vibe, "Wind": wind, "Battery_V": batt, "Payload_kg": np.full(len(t), payload),
    }
    return cols


def write(path, cols):
    names = list(cols)
    n = len(cols["Time"])
    with open(path, "w", newline="\n", encoding="utf-8") as f:
        f.write(",".join(names) + "\n")
        for i in range(n):
            f.write(",".join(c[i] if isinstance(c[i], str) else f"{c[i]:.4f}".rstrip("0").rstrip(".") for c in (cols[k] for k in names)) + "\n")


# ------------------------------------------------------------------------------------------------ the layout and report

FILES = ("heavy_payload.csv", "light_payload.csv", "heavy_payload_new_props.csv")
SLOTS = ("heavy", "light", "props")
COLORS = {"heavy": "#D55E00", "light": "#0072B2", "props": "#009E73", "cmd": "#7F7F7F", "wind": "#56B4E9", "vibe": "#CC79A7"}

WORDS: Dict[str, Dict] = {
    "en": {
        "name": "Find what went wrong - the roll in the gusts",
        "desc": "Three runs of one quadcopter mission: the roll leaves its command in one of them. The tabs, the two "
                "conditions (the roll error, motor 3 at its limit) and the written report.",
        "slots": {"heavy": "The run that went wrong (2.4 kg)", "light": "The good run (1.2 kg)",
                  "props": "The fix, flown (2.4 kg, larger propellers)"},
        "tabs": ["Three runs", "The chain (heavy run)", "The fix"],
        "roll3": "Roll in the three runs (dashed: the command)", "m3": "Motor 3 in the three runs (its limit: 2000)",
        "wind3": "Wind in the three runs", "wind": "Wind", "vibe": "Vibration (Vibe_Z)", "motors": "Motor 3 and motor 1",
        "roll": "Roll and its command", "m3fix": "Motor 3: heavy against new propellers", "rollfix": "Roll: heavy against new propellers",
        "batt": "Battery voltage", "allm": "The four motors (new propellers)",
        "cond_roll": "Roll error", "cond_m3": "Motor 3 at its limit",
    },
    "he": {
        "name": "למצוא מה השתבש - הגלגול במשבים",
        "desc": "שלוש טיסות של אותה משימת רחפן: באחת מהן הגלגול עוזב את הפקודה. הלשוניות, שני התנאים (שגיאת הגלגול, "
                "מנוע 3 בגבול שלו) והדוח הכתוב.",
        "slots": {"heavy": "הטיסה שהשתבשה (2.4 ק\"ג)", "light": "הטיסה התקינה (1.2 ק\"ג)",
                  "props": "התיקון, בטיסה (2.4 ק\"ג, מדחפים גדולים)"},
        "tabs": ["שלוש טיסות", "שרשרת האירועים (הטיסה הכבדה)", "התיקון"],
        "roll3": "גלגול בשלוש הטיסות (בקו מקווקו: הפקודה)", "m3": "מנוע 3 בשלוש הטיסות (הגבול: 2000)",
        "wind3": "רוח בשלוש הטיסות", "wind": "רוח", "vibe": "רעידות (Vibe_Z)", "motors": "מנוע 3 ומנוע 1",
        "roll": "גלגול והפקודה שלו", "m3fix": "מנוע 3: כבדה מול מדחפים חדשים", "rollfix": "גלגול: כבדה מול מדחפים חדשים",
        "batt": "מתח הסוללה", "allm": "ארבעת המנועים (מדחפים חדשים)",
        "cond_roll": "שגיאת גלגול", "cond_m3": "מנוע 3 בגבול",
    },
}


def _sig(name: str, slot: str, color: Optional[str] = None, width: float = 1.5) -> dict:
    return {"name": name, "slot": slot, **({"color": color} if color else {}), "width": width}


def _plot(title: str, sigs: List[dict]) -> dict:
    return {"title": title, "signals": sigs}


def template(lang: str) -> dict:
    """The investigation's layout (a Signal Viewer template, version 2): three file slots, the Mode as a band over the
    plots, its two conditions (counted in every run by the Runs matrix) and the written report."""
    W = WORDS[lang]

    def three(name: str) -> List[dict]:
        return [_sig(name, w, COLORS[w]) for w in SLOTS]
    lanes = [{"name": "Mode", "slot": "heavy"}]
    tabs = [
        {"name": W["tabs"][0], "rows": 3, "cols": 1, "linkX": True, "lanes": lanes, "rowSizes": [1.4, 1, 1], "plots": [
            _plot(W["roll3"], three("Roll") + [_sig("DesRoll", "heavy", COLORS["cmd"], 1.0)]),
            _plot(W["m3"], three("Motor3")),
            _plot(W["wind3"], three("Wind"))]},
        {"name": W["tabs"][1], "rows": 4, "cols": 1, "linkX": True, "lanes": lanes, "plots": [
            _plot(W["wind"], [_sig("Wind", "heavy", COLORS["wind"])]),
            _plot(W["vibe"], [_sig("Vibe_Z", "heavy", COLORS["vibe"])]),
            _plot(W["motors"], [_sig("Motor3", "heavy", COLORS["heavy"]), _sig("Motor1", "heavy", "#0072B2", 1.0)]),
            _plot(W["roll"], [_sig("Roll", "heavy", COLORS["heavy"]), _sig("DesRoll", "heavy", COLORS["cmd"], 1.0)])]},
        {"name": W["tabs"][2], "rows": 2, "cols": 2, "linkX": True, "plots": [
            _plot(W["m3fix"], [_sig("Motor3", "heavy", COLORS["heavy"]), _sig("Motor3", "props", COLORS["props"])]),
            _plot(W["rollfix"], [_sig("Roll", "heavy", COLORS["heavy"]), _sig("Roll", "props", COLORS["props"])]),
            _plot(W["batt"], three("Battery_V")),
            _plot(W["allm"], [_sig(f"Motor{k}", "props") for k in range(1, 5)])]},
    ]
    conds = [{"id": "c_roll", "name": W["cond_roll"], "color": "#D55E00", "text": "abs({Roll} - {DesRoll}) > 5"},
             {"id": "c_m3", "name": W["cond_m3"], "color": "#E69F00", "text": "{Motor3} > 1990"}]
    return {"version": 2, "id": f"investigate-gusts-{lang}", "name": W["name"], "description": W["desc"],
            "slots": [{"id": w, "name": W["slots"][w], "file": f} for w, f in zip(SLOTS, FILES)],
            "tabs": tabs, "conditions": conds, "report": {"v": 1, "text": report(lang, app=True)}}


H, L, P = "heavy_payload.csv", "light_payload.csv", "heavy_payload_new_props.csv"


def _err(f: str) -> str:
    return "absmax({%s:Roll} - {%s:DesRoll})" % (f, f)


REPORT_EN = """# Find what went wrong: the roll in the gusts

**The question:** why is the roll lost in the gusts on the heavy run, and do the new propellers fix it?

**The answer:** with 2.4 kg motor 3 saturates at 2000 in each gust, so the roll cannot be held (the error reaches {{ absmax({heavy_payload.csv:Roll} - {heavy_payload.csv:DesRoll}) :.1f }}°); the light run has room to spare; with larger propellers the same 2.4 kg keeps motor 3 at most {{ max({heavy_payload_new_props.csv:Motor3}) :.0f }} - the fix holds for these gusts.

## The question

One quadcopter mission - takeoff, AUTO through three wind gusts, loiter, land - flown three times:

| Run | Payload | Largest roll error [°] | Motor 3, highest |
|---|---|---|---|
| `heavy_payload.csv` - went wrong | 2.4 kg | {{ %(eh)s :.1f }} | {{ max({%(H)s:Motor3}) :.0f }} |
| `light_payload.csv` - good | 1.2 kg | {{ %(el)s :.1f }} | {{ max({%(L)s:Motor3}) :.0f }} |
| `heavy_payload_new_props.csv` - the fix, flown | 2.4 kg, larger propellers | {{ %(ep)s :.1f }} | {{ max({%(P)s:Motor3}) :.0f }} |

In the heavy run the roll leaves its command three times, at the three gusts - each time for about a second. Why there,
and why not in the other runs?

## The command and the response

[[tracking roll]]

## The runs compared, the differences ranked

The good run is the baseline; every signal the runs share is compared with it on every sample, and ranked by how far it
differs as a share of how much it moves.

[[differences | base light_payload.csv]]

Two kinds of difference: the motors differ all the run long - their level follows the weight and the propellers; the
roll differs only in short regions, the first at 38.4 s. The short ones are the event.

## What sets the bad run apart

Motor 3 at its limit (above 1990) names the run that went wrong; the payload alone does not - the fix carries the same
2.4 kg.

[[runs max Motor3 > 1990]]

## The order of events

Around the first gust, in the heavy run: the wind rises first, the vibration about 0.1 s later, motor 3 reaches its
limit 0.1 s after that, and the roll leaves its command about 0.15 s after the motor (in the app: two cursors on the
first bump, then **What changed?**).

[[plot {heavy_payload.csv:Wind}, {heavy_payload.csv:Vibe_Z} | 36..42]]

[[plot {heavy_payload.csv:Motor3}, {heavy_payload.csv:Motor1} | 36..42]]

[[plot {heavy_payload.csv:Roll}, {heavy_payload.csv:DesRoll} | 36..42]]
%(app)s
## The answer

- **The cause.** A gust asks motor 3 for more thrust. With 2.4 kg it already hovers near its limit: it saturates at
  2000 for {{ integral({%(H)s:Motor3} > 1990) :.1f }} s over the three gusts, and the roll cannot be held - the error
  reaches {{ %(eh)s :.1f }}°.
- **Not the payload alone.** The light run (1.2 kg) meets the same gusts with room to spare (motor 3 at most
  {{ max({%(L)s:Motor3}) :.0f }}); its roll holds.
- **The fix holds.** Larger propellers give the same thrust at a lower output: with the same 2.4 kg motor 3 peaks at
  {{ max({%(P)s:Motor3}) :.0f }} and the roll error stays at {{ %(ep)s :.1f }}°. The margin is
  {{ 2000 - max({%(P)s:Motor3}) :.0f }} - enough for these gusts; a stronger gust would find the limit again.
"""

REPORT_HE = """# למצוא מה השתבש: הגלגול במשבים

**השאלה:** למה הגלגול אובד במשבים בטיסה הכבדה, והאם המדחפים החדשים מתקנים זאת?

**התשובה:** עם 2.4 ק"ג מנוע 3 נתקע על 2000 בכל משב, והגלגול לא מוחזק (השגיאה מגיעה ל-{{ absmax({heavy_payload.csv:Roll} - {heavy_payload.csv:DesRoll}) :.1f }}°); בטיסה הקלה יש מרווח; עם מדחפים גדולים אותם 2.4 ק"ג משאירים את מנוע 3 לכל היותר על {{ max({heavy_payload_new_props.csv:Motor3}) :.0f }} - התיקון מחזיק במשבים האלה.

## השאלה

משימת רחפן אחת - המראה, AUTO דרך שלושה משבי רוח, ריחוף, נחיתה - טסה שלוש פעמים:

| טיסה | מטען | שגיאת הגלגול הגדולה [°] | מנוע 3, הכי גבוה |
|---|---|---|---|
| `heavy_payload.csv` - השתבשה | 2.4 ק"ג | {{ %(eh)s :.1f }} | {{ max({%(H)s:Motor3}) :.0f }} |
| `light_payload.csv` - תקינה | 1.2 ק"ג | {{ %(el)s :.1f }} | {{ max({%(L)s:Motor3}) :.0f }} |
| `heavy_payload_new_props.csv` - התיקון, בטיסה | 2.4 ק"ג, מדחפים גדולים | {{ %(ep)s :.1f }} | {{ max({%(P)s:Motor3}) :.0f }} |

בטיסה הכבדה הגלגול עוזב את הפקודה שלוש פעמים, בשלושת המשבים - כל פעם לשנייה בערך. למה דווקא שם, ולמה לא בטיסות
האחרות?

## הפקודה והתגובה

[[tracking roll]]

## הטיסות זו מול זו, ההבדלים מדורגים

הטיסה התקינה היא הבסיס; כל סיגנל שמשותף לטיסות מושווה אליה בכל דגימה, ומדורג לפי כמה הוא שונה ביחס לכמה שהוא זז.

[[differences | base light_payload.csv]]

שני סוגי הבדלים: המנועים שונים לאורך כל הטיסה - הרמה שלהם הולכת אחרי המשקל והמדחפים; הגלגול שונה רק באזורים קצרים,
הראשון ב-38.4 שנ'. הקצרים הם האירוע.

## מה מייחד את הטיסה שהשתבשה

מנוע 3 בגבול שלו (מעל 1990) מסמן את הטיסה שהשתבשה; המטען לבדו לא - התיקון נושא אותם 2.4 ק"ג.

[[runs max Motor3 > 1990]]

## סדר האירועים

סביב המשב הראשון, בטיסה הכבדה: קודם עולה הרוח, הרעידות כ-0.1 שנ' אחריה, מנוע 3 מגיע לגבול 0.1 שנ' אחר כך, והגלגול
עוזב את הפקודה כ-0.15 שנ' אחרי המנוע (באפליקציה: שני סמנים על הקפיצה הראשונה, ואז **מה השתנה?**).

[[plot {heavy_payload.csv:Wind}, {heavy_payload.csv:Vibe_Z} | 36..42]]

[[plot {heavy_payload.csv:Motor3}, {heavy_payload.csv:Motor1} | 36..42]]

[[plot {heavy_payload.csv:Roll}, {heavy_payload.csv:DesRoll} | 36..42]]
%(app)s
## התשובה

- **הסיבה.** משב מבקש ממנוע 3 עוד דחף. עם 2.4 ק"ג הוא כבר מרחף קרוב לגבול שלו: הוא נתקע על 2000 במשך
  {{ integral({%(H)s:Motor3} > 1990) :.1f }} שנ' בשלושת המשבים, והגלגול לא מוחזק - השגיאה מגיעה ל-{{ %(eh)s :.1f }}°.
- **לא המטען לבדו.** הטיסה הקלה (1.2 ק"ג) פוגשת אותם משבים עם מרווח (מנוע 3 לכל היותר
  {{ max({%(L)s:Motor3}) :.0f }}); הגלגול שלה מוחזק.
- **התיקון מחזיק.** מדחפים גדולים נותנים אותו דחף ביציאה נמוכה יותר: עם אותם 2.4 ק"ג מנוע 3 מגיע לכל היותר ל-
  {{ max({%(P)s:Motor3}) :.0f }} ושגיאת הגלגול נשארת {{ %(ep)s :.1f }}°. המרווח הוא {{ 2000 - max({%(P)s:Motor3}) :.0f }} -
  מספיק למשבים האלה; משב חזק יותר ימצא את הגבול שוב.
"""

# the part only the app fills (the conditions counted in each run, the steps taken, how to reproduce them): in the
# layout's report, not in the .md the command line reads
APP_PART = {
    "en": "\n## The investigation\n\nThe layout's two conditions counted in each run, the steps taken here, and how to reproduce them.\n\n[[investigation]]\n",
    "he": "\n## החקירה\n\nשני התנאים של הפריסה, נספרים בכל טיסה, הצעדים שנעשו כאן, ואיך לשחזר אותם.\n\n[[investigation]]\n",
}


def report(lang: str, app: bool) -> str:
    return (REPORT_EN if lang == "en" else REPORT_HE) % {
        "H": H, "L": L, "P": P, "eh": _err(H), "el": _err(L), "ep": _err(P), "app": APP_PART[lang] if app else ""}


def main(out=None) -> None:
    out = out or os.path.join(REPO_EXAMPLES, "investigate")
    os.makedirs(out, exist_ok=True)
    write(os.path.join(out, "heavy_payload.csv"), run(2.4, 7))
    write(os.path.join(out, "light_payload.csv"), run(1.2, 8))
    write(os.path.join(out, "heavy_payload_new_props.csv"), run(2.4, 9, props=True))
    for lang, suffix in (("en", ""), ("he", ".he")):
        with open(os.path.join(out, f"investigate.template{suffix}.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(template(lang), f, indent=1, ensure_ascii=False)
            f.write("\n")
        with open(os.path.join(out, f"investigate_report{suffix}.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(report(lang, app=False))
    print("written to", os.path.abspath(out))


if __name__ == "__main__":
    main()
