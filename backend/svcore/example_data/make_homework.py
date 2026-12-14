#!/usr/bin/env python3
"""RL / student review N2: a "homework" example - what most students' first file looks like: a second-order system's
unit step, the simulation and a noisy measurement of the same step, the requirements, and a two-page written report.

    homework/step_sim.mat             the model's step, as MATLAB writes it (`t`, `u`, `y` at 500 Hz: lsim + save):
                                      G(s) = wn^2 / (s^2 + 2 zeta wn s + wn^2), zeta = 0.6, wn = 5 rad/s
    homework/step_measured.csv        the same step on the bench (time, u, y at 100 Hz): the real system is less damped
                                      (zeta about 0.45), a little slower, 20 ms of delay, a DC gain of 0.995, sensor
                                      noise (0.003) and the ADC's 0.001 steps
    homework/checks.json              the requirements of the assignment (both files are judged by it): overshoot at
                                      most 10 %, rise (10 - 90 %) in 0.4 s, settling within 2 % in 1.5 s, steady-state
                                      error at most 0.02. The model meets all four; the measurement fails two - the
                                      overshoot (20.2 %) and the settling (1.73 s)
    homework/homework.template.json   the layout (en, he): the step - model, measurement, command - with the overshoot
    homework/homework.template.he.json  limit; each file alone in its 2 % band; and the written report
    homework/homework_report.md       the report as plain text (`signalviewer-cli report --doc`), en and he
    homework/homework_report.he.md

Deterministic: a fixed seed and fixed number formats (the CSV byte for byte).

    python tools/make_homework.py        # writes examples/homework/
"""
import json
import os
from typing import Any, Dict, Optional, Sequence

import numpy as np

from . import REPO_EXAMPLES

FILES = ["step_sim.mat", "step_measured.csv"]
STEP_AT = 1.0                     # s: the command steps from 0 to 1 here, in both files
MODEL = {"zeta": 0.6, "wn": 5.0}
BENCH = {"zeta": 0.45, "wn": 5.0, "gain": 0.995, "delay": 0.02, "noise": 0.003}
OVERSHOOT_PCT, RISE_S, SETTLE_S, BAND_PCT, SSE = 10, 0.4, 1.5, 2, 0.02
GREY, BLUE, RED = "#8B949E", "#3D8BFD", "#E5534B"


def step2(t: np.ndarray, zeta: float, wn: float, gain: float = 1.0, delay: float = 0.0) -> np.ndarray:
    """The unit-step response of a second-order system (under-damped), the step at STEP_AT + delay."""
    tau = np.maximum(t - STEP_AT - delay, 0.0)
    wd, phi = wn * np.sqrt(1 - zeta ** 2), np.arccos(zeta)
    y = 1 - np.exp(-zeta * wn * tau) / np.sqrt(1 - zeta ** 2) * np.sin(wd * tau + phi)
    return gain * np.where(t >= STEP_AT + delay, y, 0.0)


def simulation():
    t = np.round(np.arange(0, 5.0 + 1e-9, 0.002), 6)
    return t, np.where(t >= STEP_AT, 1.0, 0.0), step2(t, MODEL["zeta"], MODEL["wn"])


def measurement():
    rng = np.random.default_rng(2)
    t = np.round(np.arange(0, 5.0 + 1e-9, 0.01), 6)
    y = step2(t, BENCH["zeta"], BENCH["wn"], BENCH["gain"], BENCH["delay"]) + rng.normal(0, BENCH["noise"], len(t))
    return t, np.where(t >= STEP_AT, 1.0, 0.0), np.round(y, 3)


def _req(kind: str, en: str, he: str, **kw) -> dict:
    return {"name": en, "names": {"he": he}, "kind": kind, "signal": "y", "ref": "u", "t0": STEP_AT, **kw}


CHECKS = {"checks": [
    _req("overshoot", f"Overshoot at most {OVERSHOOT_PCT} %", f"חריגה לכל היותר {OVERSHOOT_PCT} %", max_pct=OVERSHOOT_PCT),
    _req("rise", f"Rises (10 - 90 %) in {RISE_S} s", f"זמן עלייה (10 - 90 %) עד {RISE_S} ש'", within=RISE_S),
    _req("settle", f"Settles within {BAND_PCT} % in {SETTLE_S} s", f"מתייצב בתוך {BAND_PCT} % תוך {SETTLE_S} ש'",
         band_pct=BAND_PCT, by=SETTLE_S),
    _req("sserror", f"Steady-state error at most {SSE}", f"שגיאה במצב מתמיד לכל היותר {SSE}", max=SSE, last=1.0),
]}

WORDS: Dict[str, Dict[str, Any]] = {
    "en": {
        "name": "Homework: a second-order step",
        "desc": "A second-order system's step - the simulation (.mat) and the bench measurement (.csv) - judged by the "
                "assignment's requirements, with a two-page report.",
        "slots": {"sim": "The simulation (MATLAB .mat)", "meas": "The measurement (CSV)"},
        "tabs": ["Step response", "Simulation", "Measurement"],
        "step": "The step: the model against the measurement - the line is the 10 % overshoot limit",
        "sim": "The simulation in its 2 % band", "meas": "The measurement in its 2 % band",
        "u": "command u", "ys": "y simulated", "ym": "y measured",
    },
    "he": {
        "name": "תרגיל בית: מדרגה של מערכת מסדר שני",
        "desc": "תגובת מדרגה של מערכת מסדר שני - הסימולציה (‎.mat) והמדידה בניסוי (‎.csv) - נשפטות לפי דרישות התרגיל, "
                "עם דוח של שני עמודים.",
        "slots": {"sim": "הסימולציה (MATLAB ‏.mat)", "meas": "המדידה (CSV)"},
        "tabs": ["תגובת מדרגה", "סימולציה", "מדידה"],
        "step": "המדרגה: המודל מול המדידה - הקו הוא גבול החריגה של 10%",
        "sim": "הסימולציה ברצועת ה-2% שלה", "meas": "המדידה ברצועת ה-2% שלה",
        "u": "פקודה u", "ys": "y מסימולציה", "ym": "y נמדד",
    },
}


def _sig(name: str, slot: str, color: str, label: str, **kw) -> dict:
    return {"name": name, "slot": slot, "color": color, "width": 1.5, "label": label, **kw}


def _plot(title: str, sigs: Sequence[dict]) -> dict:
    return {"title": title, "signals": list(sigs)}


def template(lang: str) -> dict:
    """The layout as a Signal Viewer template (version 2): signals by name from two file slots - it opens on these
    two files, or on a student's own pair with the same names (u, y) - and the written report."""
    W = WORDS[lang]
    band = {"lo": 1 - BAND_PCT / 100, "hi": 1 + BAND_PCT / 100}
    tabs = [
        {"name": W["tabs"][0], "rows": 1, "cols": 1, "linkX": True, "plots": [
            _plot(W["step"], [_sig("u", "sim", GREY, W["u"]), _sig("y", "sim", BLUE, W["ys"]),
                              _sig("y", "meas", RED, W["ym"], limits={"hi": 1 + OVERSHOOT_PCT / 100})])]},
        {"name": W["tabs"][1], "rows": 1, "cols": 1, "linkX": True, "plots": [
            _plot(W["sim"], [_sig("u", "sim", GREY, W["u"]), _sig("y", "sim", BLUE, W["ys"], limits=band)])]},
        {"name": W["tabs"][2], "rows": 1, "cols": 1, "linkX": True, "plots": [
            _plot(W["meas"], [_sig("u", "meas", GREY, W["u"]), _sig("y", "meas", RED, W["ym"], limits=band)])]},
    ]
    return {"version": 2, "id": f"homework-{lang}", "name": W["name"], "description": W["desc"],
            "slots": [{"id": s, "name": W["slots"][s], "file": f} for s, f in zip(("sim", "meas"), FILES)],
            "tabs": tabs, "report": {"v": 1, "text": REPORT[lang]}}


# The measured numbers in the tables are the Inspector's *Step response* (svcore/stepinfo.py) and the requirements'
# (svcore/requirements.py) on these files - backend/tests/test_example_data.py keeps them true.
REPORT_EN = r"""# Homework: a second-order step

**The question:** does the system meet the assignment's requirements - in the simulation, and on the bench?

**The answer:** the model meets all four; the measured system overshoots about twice as much and settles too late. It is less damped than the model ($\zeta \approx 0.45$ against 0.6).

## 1. The task

The plant is modelled as a standard second-order system,

$$G(s) = \frac{\omega_n^2}{s^2 + 2\zeta\omega_n s + \omega_n^2}, \qquad \zeta = 0.6, \quad \omega_n = 5\ \mathrm{rad/s}$$

A unit step is applied at $t = 1$ s. The requirements (`checks.json`, beside the two files):

| Requirement | Limit |
|---|---|
| Overshoot | at most 10 % |
| Rise time, 10 to 90 % | at most 0.4 s |
| Settling time, within 2 % | at most 1.5 s |
| Steady-state error | at most 0.02 |

**Theory.** For this $\zeta$, $M_p = e^{-\pi\zeta/\sqrt{1-\zeta^2}} = 9.5\ \%$, $t_s \approx 4/(\zeta\omega_n) = 1.33$ s and $t_r \approx (1 - 0.42\zeta + 2.92\zeta^2)/\omega_n = 0.36$ s: the design meets every requirement on paper.

## 2. Method

- **Simulation:** `lsim` of $G(s)$ at 500 Hz, saved from MATLAB as `step_sim.mat` (`t`, `u`, `y`).
- **Measurement:** the same step on the bench, logged at 100 Hz to `step_measured.csv` (`time`, `u`, `y`).
- Both files opened in Signal Viewer; the step numbers read with the Inspector's *Step response*, the two files set side by side with *Compare*, and the requirements checked on every sample by *Checks* (the verdict below).

## 3. Results

[[requirements | table]]

[[plot u, y | 0..5]]

| Measure | Theory | Simulation | Measurement | Required |
|---|---|---|---|---|
| Overshoot | 9.5 % | 9.48 % | 20.2 % | at most 10 % |
| Rise time, 10 to 90 % | 0.36 s | 0.372 s | 0.31 s | at most 0.4 s |
| Settling time, 2 % | 1.33 s | 1.19 s | 1.73 s | at most 1.5 s |
| Steady-state error | 0 | 0.0000 | 0.005 | at most 0.02 |

Times are counted from the step. The peak: {{ max({step_measured.csv:y}) :.3f }} measured (at 0.74 s), {{ max({step_sim.mat:y}) :.3f }} simulated (at 0.79 s); over the last second the measurement holds {{ mean({step_measured.csv:y}, 4, 5) :.4f }}, the simulation {{ mean({step_sim.mat:y}, 4, 5) :.4f }}.

## 4. Discussion

- **The model is too well damped.** The damping ratio that gives the measured overshoot, $\zeta = -\ln M_p / \sqrt{\pi^2 + \ln^2 M_p}$, is about **0.45** - not the model's 0.6. Less damping means more overshoot and a longer ring-down: the two requirements that fail.
- **Rise time and steady-state error hold** in both. The measurement starts about 20 ms late (the bench's delay) and ends 0.5 % short of the command (a DC gain of 0.995) - well inside the 0.02 allowed.
- **The noise** (about 0.003, the sensor) does not change the verdict: the 2 % band is 0.02, about seven times the noise.

## 5. Conclusion

The design meets the requirements only on paper: on the bench the overshoot is about 20 % (limit 10 %) and the settling time 1.73 s (limit 1.5 s). Redesign for the measured damping (more derivative action, or a pre-filter on the command) and measure again: the same `checks.json` judges the new run.
"""

REPORT_HE = r"""# תרגיל בית: מדרגה של מערכת מסדר שני

**השאלה:** האם המערכת עומדת בדרישות התרגיל - בסימולציה, ובניסוי?

**התשובה:** המודל עומד בכל ארבע הדרישות; המערכת הנמדדת חורגת בערך פי שניים ומתייצבת מאוחר מדי. השיכוך שלה קטן מזה של המודל ($\zeta \approx 0.45$ לעומת 0.6).

## 1. המשימה

המערכת ממודלת כמערכת סטנדרטית מסדר שני,

$$G(s) = \frac{\omega_n^2}{s^2 + 2\zeta\omega_n s + \omega_n^2}, \qquad \zeta = 0.6, \quad \omega_n = 5\ \mathrm{rad/s}$$

מדרגת יחידה מופעלת ב-$t = 1$ שניות. הדרישות (`checks.json`, ליד שני הקבצים):

| דרישה | גבול |
|---|---|
| חריגה | עד 10% |
| זמן עלייה, 10 עד 90% | עד 0.4 שניות |
| זמן התייצבות, בתוך 2% | עד 1.5 שניות |
| שגיאה במצב מתמיד | עד 0.02 |

**תאוריה.** עבור $\zeta$ זה, $M_p = e^{-\pi\zeta/\sqrt{1-\zeta^2}} = 9.5\ \%$, ‏$t_s \approx 4/(\zeta\omega_n) = 1.33$ שניות ו-$t_r \approx (1 - 0.42\zeta + 2.92\zeta^2)/\omega_n = 0.36$ שניות: על הנייר התכן עומד בכל הדרישות.

## 2. שיטה

- **סימולציה:** `lsim` של $G(s)$ ב-500 הרץ, נשמר מ-MATLAB כ-`step_sim.mat` (`t`, `u`, `y`).
- **מדידה:** אותה מדרגה בניסוי, נרשמה ב-100 הרץ ל-`step_measured.csv` (`time`, `u`, `y`).
- שני הקבצים נפתחו ב-Signal Viewer; מדדי המדרגה נקראו ב*תגובת מדרגה* של חלונית הפרטים, שני הקבצים הושוו זה לצד זה ב*השוואה*, והדרישות נבדקו על כל דגימה ב*בדיקות* (פסק הדין להלן).

## 3. תוצאות

[[requirements | table]]

[[plot u, y | 0..5]]

| מדד | תאוריה | סימולציה | מדידה | נדרש |
|---|---|---|---|---|
| חריגה | 9.5% | 9.48% | 20.2% | עד 10% |
| זמן עלייה, 10 עד 90% | 0.36 שניות | 0.372 שניות | 0.31 שניות | עד 0.4 שניות |
| זמן התייצבות, 2% | 1.33 שניות | 1.19 שניות | 1.73 שניות | עד 1.5 שניות |
| שגיאה במצב מתמיד | 0 | 0.0000 | 0.005 | עד 0.02 |

הזמנים נמדדים מרגע המדרגה. השיא: {{ max({step_measured.csv:y}) :.3f }} במדידה (ב-0.74 שניות), {{ max({step_sim.mat:y}) :.3f }} בסימולציה (ב-0.79 שניות); בשנייה האחרונה המדידה מחזיקה {{ mean({step_measured.csv:y}, 4, 5) :.4f }} והסימולציה {{ mean({step_sim.mat:y}, 4, 5) :.4f }}.

## 4. דיון

- **השיכוך במודל גדול מדי.** יחס השיכוך שנותן את החריגה הנמדדת, $\zeta = -\ln M_p / \sqrt{\pi^2 + \ln^2 M_p}$, הוא כ-**0.45** - לא 0.6 של המודל. פחות שיכוך פירושו יותר חריגה ודעיכה ארוכה יותר: שתי הדרישות שנכשלות.
- **זמן העלייה והשגיאה במצב מתמיד מתקיימים** בשניהם. המדידה מתחילה כ-20 מילישניות באיחור (ההשהיה של מערך הניסוי) ונגמרת 0.5% מתחת לפקודה (הגבר DC של 0.995) - הרבה בתוך ה-0.02 המותר.
- **הרעש** (כ-0.003, של החיישן) לא משנה את פסק הדין: רצועת ה-2% היא 0.02, בערך פי שבעה מהרעש.

## 5. מסקנה

התכן עומד בדרישות רק על הנייר: בניסוי החריגה היא כ-20% (הגבול 10%) וזמן ההתייצבות 1.73 שניות (הגבול 1.5 שניות). יש לתכנן מחדש לפי השיכוך הנמדד (יותר פעולה גוזרת, או מסנן מקדים על הפקודה) ולמדוד שוב: אותו `checks.json` ישפוט את ההרצה החדשה.
"""
REPORT = {"en": REPORT_EN, "he": REPORT_HE}


def _json(path: str, obj: Any) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
        f.write("\n")


def main(out: Optional[str] = None) -> str:
    import scipy.io as sio
    folder = out or os.path.join(REPO_EXAMPLES, "homework")
    os.makedirs(folder, exist_ok=True)
    t, u, y = simulation()
    sio.savemat(os.path.join(folder, "step_sim.mat"), {"t": t[:, None], "u": u[:, None], "y": y[:, None]})
    t, u, y = measurement()
    with open(os.path.join(folder, "step_measured.csv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("time,u,y\n")
        for a, b, c in zip(t, u, y):
            f.write(f"{a:.2f},{b:.0f},{c:.3f}\n".replace(",-0.000", ",0.000"))
    _json(os.path.join(folder, "checks.json"), CHECKS)
    for lang, suffix in (("en", ""), ("he", ".he")):
        _json(os.path.join(folder, f"homework.template{suffix}.json"), template(lang))
        with open(os.path.join(folder, f"homework_report{suffix}.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(REPORT[lang])
    return folder


if __name__ == "__main__":
    print(main())
