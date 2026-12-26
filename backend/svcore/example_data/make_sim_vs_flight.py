#!/usr/bin/env python3
"""
C13: the "simulation against flight" example - the same attitude test flown in a simulation
(MATLAB .mat, as a Simulink model logs it) and on the vehicle (ArduPilot DataFlash .bin).

    python tools/make_sim_vs_flight.py [out_dir]        # default: examples/sim_vs_flight/

The test: in ALT_HOLD the pilot flies roll doublets (10, 15, 20 deg) and then pitch doublets - the
usual way to check an attitude loop against its model. Both sides follow the SAME commands
(ATT.DesRoll / ATT.DesPitch); what they do with them differs on purpose, so the example has
something to find:

  * pitch: the vehicle behaves like the model (natural frequency 7 rad/s, damping 0.8);
  * roll: the vehicle is LESS damped than the model (0.5 instead of 0.8, 6.5 rad/s) - it
    overshoots each doublet by ~15 % where the model barely does;
  * the vehicle answers 25 ms later than the model (the model leaves out the ESC and motor lag);
  * a motor vibration at 82 Hz on the IMU, which the model does not have (see it in the spectrum);
  * the clocks differ: the simulation starts at 0 s, the flight log counts from boot and the test
    starts 104.37 s after boot - aligning them in time is the first step.

Files:
  sim_attitude_doublets.mat     tout + ATT (DesRoll, Roll, DesPitch, Pitch, DesYaw, Yaw) + RATE
                                (RDes, R, PDes, P), 100 Hz, 0 .. 90 s
  flight_attitude_doublets.bin  ATT / RATE at 50 Hz, IMU at 250 Hz, MODE, PARM, MSG; boot 95 .. 200 s
  tolerances.json               the limits for `signalviewer-cli compare` (roll fails, pitch passes)

Deterministic (fixed seed). The numbers the documentation shows come from this script.
"""
import json
from typing import Any, Dict
import os
import sys

import numpy as np

from . import REPO_EXAMPLES
from . import make_test_bin as mk      # FMT / message writer

T_TEST = 90.0                     # s, length of the test
BOOT_AT_SIM0 = 104.37             # the flight's boot time at the simulation's t = 0
BOOT_START, BOOT_END = 95.0, 200.0
SIM_HZ, ATT_HZ, IMU_HZ = 100.0, 50.0, 250.0
VIB_HZ = 82.0

# (start s in test time, axis, amplitude deg, half-length s): a doublet is +A for half, -A for half
DOUBLETS = ((5.0, "roll", 10.0, 1.5), (17.0, "roll", 15.0, 1.5), (29.0, "roll", 20.0, 1.5),
            (41.0, "roll", 15.0, 0.8),
            (53.0, "pitch", 10.0, 1.5), (65.0, "pitch", 15.0, 1.5), (77.0, "pitch", 15.0, 0.8))
MODEL = {"roll": (7.0, 0.8), "pitch": (7.0, 0.8)}            # the model: (natural frequency rad/s, damping)
VEHICLE = {"roll": (6.5, 0.5), "pitch": (7.0, 0.8)}          # the vehicle: roll less damped
MODEL_DELAY, VEHICLE_DELAY = 0.020, 0.045                    # s
YAW0 = 92.0                                                  # deg, heading during the test


def commands(t: np.ndarray):
    """The pilot's commands (deg), smoothed like a stick and the RC input filter (first order, 120 ms)."""
    raw = {"roll": np.zeros_like(t), "pitch": np.zeros_like(t)}
    for t0, ax, a, h in DOUBLETS:
        raw[ax] += np.where((t >= t0) & (t < t0 + h), a, 0.0) + np.where((t >= t0 + h) & (t < t0 + 2 * h), -a, 0.0)
    dt = t[1] - t[0]
    k = 1 - np.exp(-dt / 0.12)
    out = {}
    for ax, x in raw.items():
        y = np.empty_like(x)
        acc = 0.0
        for i, v in enumerate(x):
            acc += k * (v - acc)
            y[i] = acc
        out[ax] = y
    return out


def second_order(t: np.ndarray, u: np.ndarray, wn: float, zeta: float, delay: float) -> np.ndarray:
    """Closed-loop attitude: y'' = wn^2 (u(t - delay) - y) - 2 zeta wn y' (semi-implicit Euler, fine step)."""
    sub = 10
    dt = (t[1] - t[0]) / sub
    tf = np.arange(t[0], t[-1] + dt / 2, dt)
    uf = np.interp(tf - delay, t, u, left=0.0)
    y = v = 0.0
    out = np.empty_like(tf)
    for i, ui in enumerate(uf):
        v += dt * (wn * wn * (ui - y) - 2 * zeta * wn * v)
        y += dt * v
        out[i] = y
    return np.interp(t, tf, out)


def formats():
    mk.FMTS.clear()
    f = mk.fmt_msg
    return [
        f(128, "FMT", "BBnNZ", ["Type", "Length", "Name", "Format", "Columns"]),
        f(177, "UNIT", "QbZ", ["TimeUS", "Id", "Label"]),
        f(178, "MULT", "Qbd", ["TimeUS", "Id", "Mult"]),
        f(179, "FMTU", "QBNN", ["TimeUS", "FmtType", "UnitIds", "MultIds"]),
        f(130, "PARM", "QNff", ["TimeUS", "Name", "Value", "Default"]),
        f(131, "MSG", "QZ", ["TimeUS", "Message"]),
        f(133, "MODE", "QMBB", ["TimeUS", "Mode", "ModeNum", "Rsn"]),
        f(134, "ATT", "QffffffB", ["TimeUS", "DesRoll", "Roll", "DesPitch", "Pitch", "DesYaw", "Yaw", "AEKF"]),
        f(135, "RATE", "Qffffff", ["TimeUS", "RDes", "R", "PDes", "P", "YDes", "Y"]),
        f(136, "IMU", "QBffffff", ["TimeUS", "I", "GyrX", "GyrY", "GyrZ", "AccX", "AccY", "AccZ"]),
    ]


def metadata():
    out = []
    for i, label in (("s", "s"), ("d", "deg"), ("k", "deg/s"), ("E", "rad/s"), ("o", "m/s/s"), ("#", "instance"), ("-", "")):
        out.append(mk.msg("UNIT", 0, ord(i), label.encode()))
    for i, v in (("-", 0), ("F", 1e-6)):
        out.append(mk.msg("MULT", 0, ord(i), v))
    for name, (u, m) in {"ATT": ("sdddddd-", "F-------"), "RATE": ("skkkkkk", "F------"),
                         "IMU": ("s#EEEooo", "F-------"), "MODE": ("s---", "F---")}.items():
        out.append(mk.msg("FMTU", 0, mk.FMTS[name][0], u.encode(), m.encode()))
    return out


def write_sim(path: str):
    from scipy.io import savemat
    t = np.round(np.arange(0, T_TEST + 1e-9, 1 / SIM_HZ), 6)
    c = commands(t)
    roll = second_order(t, c["roll"], *MODEL["roll"], MODEL_DELAY)
    pitch = second_order(t, c["pitch"], *MODEL["pitch"], MODEL_DELAY)
    g = lambda x: np.gradient(x, t)  # noqa: E731
    savemat(path, {
        "tout": t,
        "ATT": {"DesRoll": c["roll"], "Roll": roll, "DesPitch": c["pitch"], "Pitch": pitch,
                "DesYaw": np.full_like(t, YAW0), "Yaw": np.full_like(t, YAW0)},
        "RATE": {"RDes": g(c["roll"]), "R": g(roll), "PDes": g(c["pitch"]), "P": g(pitch)},
    }, do_compression=True, oned_as="column")


def write_flight(path: str):
    rng = np.random.default_rng(13)
    out = formats() + metadata()
    us = lambda tb: int(round(tb * 1e6))  # noqa: E731
    out.append(mk.msg("MSG", us(BOOT_START), b"ArduCopter V4.5.7 (sim vs flight example)"))
    for name, val in (("ATC_RAT_RLL_P", 0.135), ("ATC_RAT_RLL_D", 0.0024), ("ATC_RAT_PIT_P", 0.135),
                      ("ATC_RAT_PIT_D", 0.0036), ("INS_HNTCH_ENABLE", 0.0)):
        out.append(mk.msg("PARM", us(BOOT_START), name.encode(), val, val))
    modes = ((BOOT_START + 0.5, "STABILIZE", 0, 1), (BOOT_AT_SIM0 - 3.0, "ALT_HOLD", 2, 1),
             (BOOT_AT_SIM0 + T_TEST + 2.0, "LOITER", 5, 1))
    events = [(tb, mk.msg("MODE", us(tb), num, num, rsn)) for tb, _n, num, rsn in modes]
    events.append((BOOT_AT_SIM0 + 0.2, mk.msg("MSG", us(BOOT_AT_SIM0 + 0.2), b"Doublets: roll, then pitch")))
    # attitude at 50 Hz
    tb = np.arange(BOOT_START, BOOT_END, 1 / ATT_HZ)
    ts = tb - BOOT_AT_SIM0                                       # test time
    fine = np.round(np.arange(ts[0], ts[-1] + 1e-9, 1 / SIM_HZ), 6)    # on the simulation's 10 ms grid
    c = commands(fine)
    roll = second_order(fine, c["roll"], *VEHICLE["roll"], VEHICLE_DELAY)
    pitch = second_order(fine, c["pitch"], *VEHICLE["pitch"], VEHICLE_DELAY)
    at = lambda x: np.interp(ts, fine, x)  # noqa: E731
    des_r, des_p, r, p = at(c["roll"]), at(c["pitch"]), at(roll), at(pitch)
    r = r + rng.normal(0, 0.15, len(ts))
    p = p + rng.normal(0, 0.15, len(ts))
    yaw = YAW0 + 0.6 * np.sin(2 * np.pi * ts / 37) + rng.normal(0, 0.1, len(ts))
    rr, pr = np.gradient(r, ts), np.gradient(p, ts)
    rdes, pdes = np.gradient(des_r, ts), np.gradient(des_p, ts)
    for i in range(len(tb)):
        events.append((tb[i], mk.msg("ATT", us(tb[i]), des_r[i], r[i], des_p[i], p[i], YAW0, yaw[i], 1)))
        events.append((tb[i], mk.msg("RATE", us(tb[i]), rdes[i], rr[i], pdes[i], pr[i], 0.0, 0.0)))
    # IMU at 250 Hz: the body rates plus the 82 Hz motor vibration
    ti = np.arange(BOOT_START, BOOT_END, 1 / IMU_HZ)
    tti = ti - BOOT_AT_SIM0
    gx = np.radians(np.interp(tti, fine, np.gradient(roll, fine)))
    gy = np.radians(np.interp(tti, fine, np.gradient(pitch, fine)))
    vib = np.sin(2 * np.pi * VIB_HZ * ti)
    gx = gx + 0.04 * vib + rng.normal(0, 0.01, len(ti))
    gy = gy + 0.03 * np.sin(2 * np.pi * VIB_HZ * ti + 0.7) + rng.normal(0, 0.01, len(ti))
    gz = rng.normal(0, 0.008, len(ti))
    ax = 0.6 * vib + rng.normal(0, 0.15, len(ti))
    ay = 0.5 * np.sin(2 * np.pi * VIB_HZ * ti + 1.1) + rng.normal(0, 0.15, len(ti))
    az = -9.81 + 2.4 * np.sin(2 * np.pi * VIB_HZ * ti + 0.3) + rng.normal(0, 0.25, len(ti))
    for i in range(len(ti)):
        events.append((ti[i], mk.msg("IMU", us(ti[i]), 0, gx[i], gy[i], gz[i], ax[i], ay[i], az[i])))
    events.sort(key=lambda e: e[0])
    with open(path, "wb") as f:
        f.write(b"".join(out) + b"".join(m for _, m in events))


def write_tolerances(path: str):
    tol = {
        "_comment": "Simulation (golden) against the flight. Angles in degrees, rates in deg/s. "
                    "Run: signalviewer-cli compare sim_attitude_doublets.mat flight_attitude_doublets.bin "
                    "--align auto --align-on ATT.DesRoll --tolerances tolerances.json",
        "default": {"abs": 3.0},
        "signals": {
            "ATT.DesYaw": {"skip": True},
            "ATT.Yaw": {"abs": 3.0},
            "RATE.RDes": {"skip": True},
            "RATE.PDes": {"skip": True},
            "RATE.R": {"abs": 30.0},
            "RATE.P": {"abs": 30.0},
        },
    }
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(tol, f, indent=2)
        f.write("\n")


# ----------------------------------------------------------------------------- EX: the layout and the written report
GREY, BLUE, RED, AMBER = "#8B949E", "#3D8BFD", "#E5677A", "#F2A93B"
WORDS: Dict[str, Dict[str, Any]] = {
    "en": {
        "name": "A model against its flight",
        "desc": "A Simulink run and the real flight of the same attitude doublets: two clocks, then the differences.",
        "slots": {"sim": "Simulation (.mat)", "flight": "Flight (.bin)"},
        "tabs": ["Two clocks", "Roll doublets", "Pitch doublets", "Flight only: vibration"],
        "cmd": "Roll command - the simulation counts from 0 s, the flight from boot", "roll": "Roll angle", "pitch": "Pitch angle",
        "rrate": "Roll rate", "prate": "Pitch rate", "acc": "Vertical acceleration: the 82 Hz motor vibration", "gyr": "Roll rate from the IMU",
        "sim": "simulation", "flight": "flight",
    },
    "he": {
        "name": "מודל מול הטיסה שלו",
        "desc": "הרצה של Simulink והטיסה האמיתית של אותם דאבלטים בגובה: שני שעונים, ואחר כך ההבדלים.",
        "slots": {"sim": "סימולציה (.mat)", "flight": "טיסה (.bin)"},
        "tabs": ["שני שעונים", "דאבלטים בגלגול", "דאבלטים בעלרוד", "בטיסה בלבד: רעידות"],
        "cmd": "פקודת הגלגול - הסימולציה סופרת מ-0, הטיסה מההדלקה", "roll": "זווית גלגול", "pitch": "זווית עלרוד",
        "rrate": "קצב גלגול", "prate": "קצב עלרוד", "acc": "תאוצה אנכית: רעידות המנוע ב-82 הרץ", "gyr": "קצב גלגול מה-IMU",
        "sim": "סימולציה", "flight": "טיסה",
    },
}


def _sig(name: str, slot: str, color: str, label: str) -> dict:
    return {"name": name, "slot": slot, "color": color, "width": 1.5, "label": label}


def _both(W: dict, name: str) -> list:
    return [_sig(name, "sim", BLUE, W["sim"]), _sig(name, "flight", RED, W["flight"])]


def template(lang: str) -> dict:
    """The layout as a Signal Viewer template (version 2): signals by name from two file slots, and the written report.
    The two runs share a plot on purpose: before the clocks are aligned the doublets sit apart (0-90 s and 105-200 s)."""
    W = WORDS[lang]
    tabs = [
        {"name": W["tabs"][0], "rows": 3, "cols": 1, "linkX": True, "plots": [
            {"title": W["cmd"], "signals": _both(W, "ATT.DesRoll")},
            {"title": W["roll"], "signals": _both(W, "ATT.Roll")},
            {"title": W["pitch"], "signals": _both(W, "ATT.Pitch")}]},
        {"name": W["tabs"][1], "rows": 2, "cols": 1, "linkX": True, "plots": [
            {"title": W["roll"], "signals": _both(W, "ATT.Roll")}, {"title": W["rrate"], "signals": _both(W, "RATE.R")}]},
        {"name": W["tabs"][2], "rows": 2, "cols": 1, "linkX": True, "plots": [
            {"title": W["pitch"], "signals": _both(W, "ATT.Pitch")}, {"title": W["prate"], "signals": _both(W, "RATE.P")}]},
        {"name": W["tabs"][3], "rows": 2, "cols": 1, "linkX": True, "plots": [
            {"title": W["acc"], "signals": [_sig("IMU.AccZ", "flight", AMBER, W["flight"])]},
            {"title": W["gyr"], "signals": [_sig("IMU.GyrX", "flight", RED, W["flight"])]}]},
    ]
    return {"version": 2, "id": f"sim-vs-flight-{lang}", "name": W["name"], "description": W["desc"],
            "slots": [{"id": "sim", "name": W["slots"]["sim"], "file": "sim_attitude_doublets.mat"},
                      {"id": "flight", "name": W["slots"]["flight"], "file": "flight_attitude_doublets.bin"}],
            "tabs": tabs, "report": {"v": 1, "text": REPORT[lang]}}


REPORT_EN = r"""# A model against its flight

**The question:** does the simulation model fly like the vehicle?

**The answer:** in pitch, yes; in roll, no - the vehicle is less damped (about 0.5 against the model's 0.8, so the roll angle and rate fail their tolerances) and answers about 25 ms later. Raise the model's roll damping, add the lag, and run the same check again.

## The test and the question

The same attitude test was flown twice: in the simulation (a Simulink run, `sim_attitude_doublets.mat`, 100 Hz from 0 s) and on the vehicle (an ArduPilot log, `flight_attitude_doublets.bin`, 50 Hz, time counted from boot). In ALT_HOLD the pilot flies roll doublets of 10, 15 and 20 degrees and then pitch doublets; both sides follow the same commands. Question: does the model predict the vehicle - within the tolerances in `tolerances.json` (3 degrees on the angles, 30 degrees per second on the rates)?

## Two clocks

The simulation's time starts at 0 s; the flight's counts from boot, and the test began 104.37 s after it. Plotted together the doublets sit apart. Aligning the two on the **command** (`ATT.DesRoll`) - not on a response, which carries the vehicle's own delay, one of the things to measure - brings them together at a shift of -104.37 s. The verdict below aligns the two on that command by itself (`alignOn` in `tolerances.json`) and judges each signal against the tolerance declared for it beforehand. The differences after it are made on the clock you have set - align first (before that the two files share no time).

## The model against its tolerances

[[fidelity]]

## Where the model and the flight differ

[[differences]]

## What was found

Aligned, the files differ most in the roll doublets: the central region of the change is 27 to 36 s, the 20 degree doublet. The yaw stands slightly apart from the start (it was not commanded); of the test's own signals the roll leaves its noise first, at the first doublet (5 s).

- **Roll is less damped in flight.** The simulation's roll follows the doublets and settles; the vehicle overshoots each one by about 15 % and rings once (the 20 degree doublet reaches about 24 degrees). The model assumes a damping ratio of 0.8; the vehicle behaves like 0.5. The roll angle and the roll rate **fail** their tolerances.
- **Pitch is as the model.** Natural frequency 7 rad/s, damping 0.8 in both: the pitch angle and rate **pass**.
- **The vehicle answers about 25 ms later** than the model - the ESC and motor lag the model leaves out.
- **A motor vibration at 82 Hz** on the IMU that the model has no source for: look at the vertical acceleration (the last tab) or its spectrum.

[[plot ATT.Roll]]

[[plot ATT.Pitch]]

## What to do next

Raise the model's roll damping to about 0.5 (or lower the roll gains in the vehicle), add the 25 ms lag, and run the same check again: `signalviewer-cli compare sim_attitude_doublets.mat flight_attitude_doublets.bin --align auto --align-on ATT.DesRoll --tolerances tolerances.json` gives the pass / fail for a pipeline.
"""

REPORT_HE = r"""# מודל מול הטיסה שלו

**השאלה:** האם מודל הסימולציה טס כמו הכלי?

**התשובה:** בעלרוד כן; בגלגול לא - הכלי מרוסן פחות (כ-0.5 מול 0.8 של המודל, ולכן זווית הגלגול וקצבו נכשלים בסבולות) ומגיב כ-25 אלפיות השנייה מאוחר יותר. להעלות את השיכוך של הגלגול במודל, להוסיף את ההשהיה ולהריץ את אותה בדיקה שוב.

## הניסוי והשאלה

אותו ניסוי בגובה הוטס פעמיים: בסימולציה (הרצה של Simulink, `sim_attitude_doublets.mat`, ‏100 הרץ מ-0) ועל הכלי (יומן ArduPilot, ‏`flight_attitude_doublets.bin`, ‏50 הרץ, הזמן נספר מההדלקה). ב-ALT_HOLD הטייס מטיס דאבלטים של גלגול ב-10, 15 ו-20 מעלות ואחר כך דאבלטים של עלרוד; שני הצדדים מקבלים אותן פקודות. השאלה: האם המודל חוזה את הכלי - בתוך הסבולות שב-`tolerances.json` (3 מעלות לזוויות, 30 מעלות לשנייה לקצבים)?

## שני שעונים

הזמן של הסימולציה מתחיל ב-0; הזמן של הטיסה נספר מההדלקה, והניסוי התחיל 104.37 שניות אחריה. כשמציירים את שניהם יחד הדאבלטים רחוקים זה מזה. ישור לפי **הפקודה** (`ATT.DesRoll`) - ולא לפי תגובה, שנושאת את ההשהיה של הכלי עצמו, אחד הדברים שרוצים למדוד - מביא אותם יחד בהיסט של -104.37 שניות. ההכרעה שלמטה מיישרת את השניים לפי הפקודה הזו בעצמה (`alignOn` שב-`tolerances.json`) ושופטת כל סיגנל מול הסבולת שהוצהרה לו מראש. ההבדלים שאחריה נעשים על השעון שקבעתם - קודם מיישרים (לפני כן לשני הקבצים אין זמן משותף).

## המודל מול הסבולות שלו

[[fidelity]]

## איפה המודל והטיסה שונים

[[differences]]

## מה נמצא

אחרי הישור הקבצים שונים יותר מכול בדאבלטים של הגלגול: האזור המרכזי של השינוי הוא 27 עד 36 שניות, הדאבלט של 20 מעלות. הכיוון רחוק מעט כבר מההתחלה (לא ניתנה לו פקודה); מבין הסיגנלים של הבדיקה הגלגול יוצא ראשון מהרעש שלו, בדאבלט הראשון (5 שניות).

- **הגלגול מרוסן פחות בטיסה.** הגלגול בסימולציה עוקב אחרי הדאבלטים ומתייצב; הכלי חורג בכ-15% בכל אחד ומתנודד פעם אחת (הדאבלט של 20 מעלות מגיע לכ-24 מעלות). המודל מניח יחס שיכוך של 0.8; הכלי מתנהג כמו 0.5. זווית הגלגול וקצב הגלגול **נכשלים** בסבולות שלהם.
- **העלרוד כמו במודל.** תדר עצמי 7 רדיאן לשנייה ושיכוך 0.8 בשניהם: זווית העלרוד והקצב שלו **עוברים**.
- **הכלי מגיב כ-25 אלפיות השנייה מאוחר יותר** מהמודל - ההשהיה של הבקר והמנועים שהמודל משמיט.
- **רעידות מנוע ב-82 הרץ** ב-IMU שאין למודל מקור בשבילן: מסתכלים על התאוצה האנכית (הלשונית האחרונה) או על הספקטרום שלה.

[[plot ATT.Roll]]

[[plot ATT.Pitch]]

## מה עושים עכשיו

מעלים את השיכוך של הגלגול במודל לכ-0.5 (או מורידים את הגברים של הגלגול בכלי), מוסיפים השהיה של 25 אלפיות השנייה, ומריצים את אותה בדיקה שוב: `signalviewer-cli compare sim_attitude_doublets.mat flight_attitude_doublets.bin --align auto --align-on ATT.DesRoll --tolerances tolerances.json` נותן עבר / נכשל לצינור אוטומטי.
"""
REPORT = {"en": REPORT_EN, "he": REPORT_HE}


def write_layout(out_dir: str) -> None:
    for lang, suffix in (("en", ""), ("he", ".he")):
        with open(os.path.join(out_dir, f"sim_vs_flight.template{suffix}.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(template(lang), f, indent=1, ensure_ascii=False)
            f.write("\n")
        with open(os.path.join(out_dir, f"sim_vs_flight_report{suffix}.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(REPORT[lang])


def main(out_dir=None) -> str:
    out_dir = out_dir or (sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO_EXAMPLES, "sim_vs_flight"))
    os.makedirs(out_dir, exist_ok=True)
    write_sim(os.path.join(out_dir, "sim_attitude_doublets.mat"))
    write_flight(os.path.join(out_dir, "flight_attitude_doublets.bin"))
    write_tolerances(os.path.join(out_dir, "tolerances.json"))
    write_layout(out_dir)
    return out_dir


if __name__ == "__main__":
    print(main())
