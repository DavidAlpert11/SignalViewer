"""E4: the test-bench example (examples/bench/) - a pump on a bench, not a flight: one Parquet run and the
checks it must pass (examples/bench/checks.json, for the Checks view's limits and `signalviewer-cli check`).

    python tools/make_bench_example.py

Deterministic (fixed seed). What it holds, on purpose, for the tools to find:
- phases as a state (IDLE, RAMP, STEADY, STOP), 50 Hz, 10 minutes;
- the motor temperature creeps over its 85 °C limit late in STEADY (Checks: one limit fails);
- one pressure spike of 0.2 s (it must survive decimation on screen);
- 2 s with no samples in the middle of STEADY (data quality: a gap)."""
import json
import os

import numpy as np
import pandas as pd

from . import REPO_EXAMPLES


SEED_08 = 8
WEAR_FROM, WEAR_TO = 330.0, 530.0           # s: the impeller wears from here, fully by there


def run_08(out: str) -> None:
    """The second bench run (pump_run_08): the same pump, 7 days later, with a worn impeller. From 330 s the flow falls,
    the current and the vibration rise and the motor warms past its limit - one cause, seen in four signals. The command
    (RPM_cmd) and the supply (Voltage) are recorded too, so the speed is tracked and the efficiency can be worked out."""
    rng = np.random.default_rng(SEED_08)
    t = np.round(np.arange(0, 600, 0.02), 3)
    phase = np.where(t < 30, "IDLE", np.where(t < 96, "RAMP", np.where(t < 560, "STEADY", "STOP")))      # STEADY once the speed has settled
    cmd = np.interp(t, [0, 30, 90, 560, 590, 600], [0, 0, 2900, 2900, 0, 0])
    rpm = np.empty_like(cmd)                                                           # the speed follows its command, 1.5 s late
    a, rpm[0] = 0.02 / 1.5, 0.0
    for k in range(1, t.size):
        rpm[k] = rpm[k - 1] + a * (cmd[k] - rpm[k - 1])
    rpm += rng.normal(0, 8, t.size) * (cmd > 0)
    wear = np.clip((t - WEAR_FROM) / (WEAR_TO - WEAR_FROM), 0, 1) ** 1.5                                 # 0 = new, 1 = worn
    flow = 0.042 * rpm * (1 - 0.10 * wear) + rng.normal(0, 0.6, t.size) * (rpm > 50)                    # l/min
    pressure = 1.0 + 1.6e-6 * rpm ** 2 + rng.normal(0, 0.03, t.size)                                    # bar
    pressure[(t >= 412.0) & (t < 412.1)] += 6.5                                                         # a 0.1 s water-hammer spike
    current = 1.0 + 0.0075 * rpm * (1 + 0.10 * wear) + rng.normal(0, 0.08, t.size)                      # A
    voltage = 230.0 - 0.12 * current + rng.normal(0, 0.5, t.size)                                       # V
    heat = np.cumsum(np.clip(rpm, 0, None)) * 0.02 / 2900                                               # s at full speed
    temp = 24 + 56 * (1 - np.exp(-heat / 260)) + 16 * wear + rng.normal(0, 0.08, t.size)                # degC
    stop = t >= 560                                                                                      # stopped: it cools down
    temp[stop] = 30 + (temp[np.argmax(stop)] - 30) * np.exp(-(t[stop] - 560) / 60) + rng.normal(0, 0.08, stop.sum())
    vib = 0.02 + 0.00012 * rpm * (1 + 0.03 * np.sin(2 * np.pi * t / 37)) * (1 + 0.5 * wear) + np.abs(rng.normal(0, 0.01, t.size))
    keep = ~((t >= 300.0) & (t < 302.0))                                                                 # a 2 s gap
    df = pd.DataFrame({
        "Time": t, "Phase": phase, "RPM_cmd": cmd, "RPM": rpm, "Flow [l/min]": flow, "Pressure [bar]": pressure,
        "Voltage [V]": voltage, "Current [A]": current, "MotorTemp [°C]": temp, "Vibration [g]": vib,
    })[keep]
    df["Phase"] = df["Phase"].astype("category")
    df.to_parquet(os.path.join(out, "pump_run_08.parquet"), index=False, compression="zstd")


def run_07(out: str) -> None:
    rng = np.random.default_rng(7)
    t = np.round(np.arange(0, 600, 0.02), 3)
    phase = np.where(t < 30, "IDLE", np.where(t < 90, "RAMP", np.where(t < 560, "STEADY", "STOP")))
    rpm_target = np.interp(t, [0, 30, 90, 560, 590, 600], [0, 0, 2900, 2900, 0, 0])
    rpm = rpm_target + rng.normal(0, 8, t.size) * (rpm_target > 0)
    flow = 0.042 * rpm + rng.normal(0, 0.6, t.size) * (rpm > 50)                        # l/min
    pressure = 1.0 + 1.6e-6 * rpm ** 2 + rng.normal(0, 0.03, t.size)                    # bar
    spike = (t >= 412.0) & (t < 412.2)
    pressure[spike] += 6.5                                                              # a short spike
    current = 0.6 + 0.0042 * rpm + rng.normal(0, 0.05, t.size)                          # A
    heat = np.cumsum(np.clip(rpm, 0, None)) * 0.02 / 2900                               # s at full speed
    temp = 24 + 62 * (1 - np.exp(-heat / 260)) + 0.02 * np.clip(t - 380, 0, None) ** 1.18 * (phase == "STEADY")
    temp += rng.normal(0, 0.08, t.size)
    vib = 0.02 + 0.00012 * rpm * (1 + 0.15 * np.sin(2 * np.pi * t / 37)) + np.abs(rng.normal(0, 0.01, t.size))
    keep = ~((t >= 300.0) & (t < 302.0))                                                # a 2 s gap
    df = pd.DataFrame({
        "Time": t, "Phase": phase, "RPM": rpm, "Flow [l/min]": flow, "Pressure [bar]": pressure,
        "Current [A]": current, "MotorTemp [°C]": temp, "Vibration [g]": vib,
    })[keep]
    df["Phase"] = df["Phase"].astype("category")
    os.makedirs(out, exist_ok=True)
    df.to_parquet(os.path.join(out, "pump_run_07.parquet"), index=False, compression="zstd")
    print(len(df), "rows ->", out)


# ----------------------------------------------------------------------------- run 08's requirements, layout and report
CHECKS_08 = {"checks": [
    {"name": "Speed 2850 - 2950 rpm while steady", "names": {"he": "מהירות 2850 - 2950 סל\"ד בהחזקה היציבה"}, "signal": "RPM", "lo": 2850, "hi": 2950, "during": {"state": "Phase", "value": "STEADY"}},
    {"name": "Flow at least 115 l/min while steady", "names": {"he": "ספיקה של 115 ל'/דקה לפחות בהחזקה היציבה"}, "signal": "Flow", "lo": 115, "during": {"state": "Phase", "value": "STEADY"}},
    {"name": "Pressure below 25 bar", "names": {"he": "לחץ מתחת ל-25 בר"}, "signal": "Pressure", "hi": 25},
    {"name": "Motor temperature below 85 °C", "names": {"he": "טמפרטורת המנוע מתחת ל-85 °C"}, "signal": "MotorTemp", "hi": 85},
    {"name": "Vibration below 0.7 g", "names": {"he": "רעידות מתחת ל-0.7 g"}, "signal": "Vibration", "hi": 0.7},
]}
FILE = "pump_run_08.parquet"
COLORS = {"rpm": "#3D8BFD", "cmd": "#8B949E", "flow": "#39C5CF", "pressure": "#B083F0", "temp": "#E5534B", "vib": "#F2A93B",
          "current": "#F778BA", "volt": "#8B949E"}
WORDS = {
    "en": {"name": "A pump on a test bench (run 08)",
           "desc": "The run's tabs - each requirement beside its signal with its limit, one cause in the current and the vibration, the pump's curve - and its written report.",
           "slot": "The bench run (Parquet)", "tabs": ["Requirements", "One cause", "Pump curve"],
           "flow": "Flow (at least 115 l/min while steady)", "press": "Pressure (below 25 bar)", "temp": "Motor temperature (below 85 °C)",
           "vib": "Vibration (below 0.7 g)", "speed": "Speed and its command", "cur": "Motor current (A)",
           "rel": "Flow, current and vibration against their early values (100 % = the first 300 s of the hold)",
           "rel_flow": "Flow %", "rel_cur": "Current %", "rel_vib": "Vibration %",
           "fvr": "Flow over speed", "cvr": "Current over speed"},
    "he": {"name": "משאבה בעמדת ניסוי (ריצה 08)",
           "desc": "הלשוניות של הריצה - כל דרישה לצד הסיגנל שלה עם הגבול, סיבה אחת בזרם ובתנודות, עקומת המשאבה - והדוח הכתוב שלה.",
           "slot": "ריצת העמדה (Parquet)", "tabs": ["דרישות", "סיבה אחת", "עקומת המשאבה"],
           "flow": "ספיקה (לפחות 115 ל'/דקה במצב יציב)", "press": "לחץ (מתחת ל-25 בר)", "temp": "טמפרטורת המנוע (מתחת ל-85 °C)",
           "vib": "תנודות (מתחת ל-0.7 g)", "speed": "מהירות ופקודת המהירות", "cur": "זרם המנוע (A)",
           "rel": "ספיקה, זרם ותנודות מול ערכיהם בהתחלה (100% = 300 השניות הראשונות של ההחזקה)",
           "rel_flow": "ספיקה %", "rel_cur": "זרם %", "rel_vib": "תנודות %",
           "fvr": "ספיקה מול מהירות", "cvr": "זרם מול מהירות"},
}


def _sig(name: str, color: str, **kw) -> dict:
    return {"name": name, "slot": "run", "color": color, "width": 1.5, **kw}


def template(lang: str) -> dict:
    """The run's layout as a Signal Viewer template (version 2): the tabs, each limit drawn on its signal, the phases as
    a band, the written report. (A template cannot carry a derived signal - the efficiency is worked out in the report.)"""
    W = WORDS[lang]
    C = COLORS
    lane = [{"name": "Phase", "slot": "run"}]
    tabs = [
        {"name": W["tabs"][0], "rows": 2, "cols": 2, "linkX": True, "lanes": lane, "plots": [
            {"title": W["flow"], "signals": [_sig("Flow", C["flow"], limits={"lo": 115})]},
            {"title": W["temp"], "signals": [_sig("MotorTemp", C["temp"], limits={"hi": 85})]},
            {"title": W["press"], "signals": [_sig("Pressure", C["pressure"], limits={"hi": 25})]},
            {"title": W["vib"], "signals": [_sig("Vibration", C["vib"], limits={"hi": 0.7})]}]},
        {"name": W["tabs"][1], "rows": 3, "cols": 1, "linkX": True, "lanes": lane, "rowSizes": [1.8, 1, 1], "plots": [
            {"title": W["rel"], "signals": [
                _sig("Flow", C["flow"], scale=100 / 121.8, label=W["rel_flow"]),
                _sig("Current", C["current"], scale=100 / 22.75, label=W["rel_cur"]),
                _sig("Vibration", C["vib"], scale=100 / 0.37, label=W["rel_vib"])]},
            {"title": W["cur"], "signals": [_sig("Current", C["current"])]},
            {"title": W["speed"], "signals": [_sig("RPM_cmd", C["cmd"]), _sig("RPM", C["rpm"])]}]},
        {"name": W["tabs"][2], "rows": 1, "cols": 2, "linkX": False, "plots": [
            {"title": W["fvr"], "mode": "xy", "xSignal": "RPM", "xSlot": "run", "signals": [_sig("Flow", C["flow"])]},
            {"title": W["cvr"], "mode": "xy", "xSignal": "RPM", "xSlot": "run", "signals": [_sig("Current", C["current"])]}]},
    ]
    return {"version": 2, "id": f"bench-run-{lang}", "name": W["name"], "description": W["desc"],
            "slots": [{"id": "run", "name": W["slot"], "file": FILE}], "tabs": tabs, "report": {"v": 1, "text": REPORT[lang]}}


REPORT_EN = r"""# Pump bench run 08: does it meet its requirements?

**The answer:** no - the flow dropped below 115 l/min and the motor passed 85 °C, both late in the hold; the speed, the pressure and the vibration stay inside their limits. Inspect the impeller and the inlet, then repeat run 08.

[[summary]]

## The verdict

The pump ran its schedule - idle, a ramp to 2900 rpm, a steady hold, stop - and the run is judged against the five requirements of `pump_run_08.checks.json` (the same file `signalviewer-cli check` reads in CI):

[[requirements]]

## What changed during the hold

Two requirements fail, and they fail for one reason. From about 330 s the pump wears: its flow falls, it draws more current, it vibrates harder and it runs hotter. The speed does not move - it is held at the command - so the cause is in the pump, not in the drive.

| Steady hold | Early (100 - 300 s) | Late (520 - 560 s) |
|---|---|---|
| Flow [l/min] | {{ mean(Flow, 100, 300) :.1f }} | {{ mean(Flow, 520, 560) :.1f }} |
| Current [A] | {{ mean(Current, 100, 300) :.1f }} | {{ mean(Current, 520, 560) :.1f }} |
| Vibration [g] | {{ mean(Vibration, 100, 300) :.2f }} | {{ mean(Vibration, 520, 560) :.2f }} |
| Motor temperature [°C] | {{ mean(MotorTemp, 100, 300) :.1f }} | {{ mean(MotorTemp, 520, 560) :.1f }} |
| Hydraulic power [kW] (flow x pressure / 600) | {{ mean(Flow * Pressure / 600, 100, 300) :.2f }} | {{ mean(Flow * Pressure / 600, 520, 560) :.2f }} |
| Efficiency [%] (hydraulic / electrical power) | {{ mean(Flow * Pressure / 600 / (Voltage * Current / 1000) * 100, 100, 300) :.1f }} | {{ mean(Flow * Pressure / 600 / (Voltage * Current / 1000) * 100, 520, 560) :.1f }} |

The efficiency falls by {{ mean(Flow * Pressure / 600 / (Voltage * Current / 1000) * 100, 100, 300) - mean(Flow * Pressure / 600 / (Voltage * Current / 1000) * 100, 520, 560) :.1f }} points: the same electricity moves less water. (No signal of the recording holds it - the app works it out from four of them, with the formula in the table.)

[[plot Flow]]

[[plot Current]]

[[plot Vibration]]

[[plot MotorTemp]]

## The phases

[[states Phase]]

## What the app found by itself

[[moments]]

## Did the speed follow its command?

Yes - the app paired `RPM_cmd` with `RPM` by their names. The pump follows its command about 1.5 s late (the largest error is on the ramps); in the hold the speed is the command, so the drive is not the cause.

[[tracking]]

## The recording

[[overview | plots 2]]

## Conclusion

- **Fail:** the flow dropped below 115 l/min and the motor passed 85 °C, both late in the hold; the speed, the pressure (a 0.1 s water-hammer spike at 412 s, to {{ max(Pressure) :.1f }} bar - below its limit) and the vibration stay inside theirs.
- **Next:** inspect the impeller and the inlet before the next run; repeat run 08 with the same checks file to show the repair.
"""

REPORT_HE = r"""# ריצת עמדה 08 של משאבה: האם היא עומדת בדרישות?

**התשובה:** לא - הספיקה ירדה מתחת ל-115 ל'/דקה והמנוע עבר 85 °C, שניהם בסוף ההחזקה; המהירות, הלחץ והתנודות נשארו בגבולות. לבדוק את גלגל המשאבה ואת הכניסה, ואז להריץ שוב את ריצה 08.

[[summary]]

## פסק הדין

המשאבה הריצה את התוכנית שלה - סרק, עלייה ל-2900 סל"ד, החזקה יציבה, עצירה - והריצה נשפטת מול חמש הדרישות של `pump_run_08.checks.json` (אותו קובץ ש-`signalviewer-cli check` קורא ב-CI):

[[requirements]]

## מה השתנה בזמן ההחזקה

שתי דרישות נכשלות, ומאותה סיבה. מכ-330 שניות המשאבה נשחקת: הספיקה שלה יורדת, היא מושכת יותר זרם, רוטטת חזק יותר ועובדת חם יותר. המהירות לא זזה - היא נשארת על הפקודה - ולכן הסיבה במשאבה ולא בהנעה.

| החזקה יציבה | בהתחלה (100 - 300 ש') | בסוף (520 - 560 ש') |
|---|---|---|
| ספיקה [ל'/דקה] | {{ mean(Flow, 100, 300) :.1f }} | {{ mean(Flow, 520, 560) :.1f }} |
| זרם [A] | {{ mean(Current, 100, 300) :.1f }} | {{ mean(Current, 520, 560) :.1f }} |
| תנודות [g] | {{ mean(Vibration, 100, 300) :.2f }} | {{ mean(Vibration, 520, 560) :.2f }} |
| טמפרטורת המנוע [°C] | {{ mean(MotorTemp, 100, 300) :.1f }} | {{ mean(MotorTemp, 520, 560) :.1f }} |
| הספק הידראולי [קוט"ש] (ספיקה x לחץ / 600) | {{ mean(Flow * Pressure / 600, 100, 300) :.2f }} | {{ mean(Flow * Pressure / 600, 520, 560) :.2f }} |
| נצילות [%] (הספק הידראולי / הספק חשמלי) | {{ mean(Flow * Pressure / 600 / (Voltage * Current / 1000) * 100, 100, 300) :.1f }} | {{ mean(Flow * Pressure / 600 / (Voltage * Current / 1000) * 100, 520, 560) :.1f }} |

הנצילות יורדת ב-{{ mean(Flow * Pressure / 600 / (Voltage * Current / 1000) * 100, 100, 300) - mean(Flow * Pressure / 600 / (Voltage * Current / 1000) * 100, 520, 560) :.1f }} נקודות: אותו חשמל מזיז פחות מים. (אין בהקלטה סיגנל כזה - האפליקציה מחשבת אותו מארבעה סיגנלים, והנוסחה בטבלה.)

[[plot Flow]]

[[plot Current]]

[[plot Vibration]]

[[plot MotorTemp]]

## השלבים

[[states Phase]]

## מה האפליקציה מצאה בעצמה

[[moments]]

## האם המהירות עקבה אחרי הפקודה?

כן - האפליקציה צירפה את `RPM_cmd` ל-`RPM` לפי השמות. המשאבה עוקבת אחרי הפקודה בפיגור של כ-1.5 שניות (השגיאה הגדולה ביותר בעליות); בהחזקה המהירות היא הפקודה, ולכן ההנעה אינה הסיבה.

[[tracking]]

## ההקלטה

[[overview | plots 2]]

## מסקנה

- **נכשל:** הספיקה ירדה מתחת ל-115 ל'/דקה והמנוע עבר 85 °C, שניהם בסוף ההחזקה; המהירות, הלחץ (דקירה של 0.1 שניות ב-412 ש', עד {{ max(Pressure) :.1f }} בר - מתחת לגבול) והתנודות נשארו בתוך הגבולות.
- **הלאה:** לבדוק את גלגל המשאבה (impeller) ואת הכניסה לפני הריצה הבאה; להריץ שוב עם אותו קובץ דרישות כדי להראות את התיקון.
"""
REPORT = {"en": REPORT_EN, "he": REPORT_HE}


def _write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main(out=None) -> None:
    out = out or os.path.join(REPO_EXAMPLES, "bench")
    os.makedirs(out, exist_ok=True)
    run_07(out)
    run_08(out)
    _write(os.path.join(out, "pump_run_08.checks.json"), json.dumps(CHECKS_08, indent=1, ensure_ascii=False) + "\n")
    for lang, suffix in (("en", ""), ("he", ".he")):
        _write(os.path.join(out, f"pump_run_08.template{suffix}.json"), json.dumps(template(lang), indent=1, ensure_ascii=False) + "\n")
        _write(os.path.join(out, f"pump_run_08_report{suffix}.md"), REPORT[lang])
    print("bench ->", out)


if __name__ == "__main__":
    main()
