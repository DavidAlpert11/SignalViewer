"""Writes examples/engine_dyno/dyno_sweep.csv: an engine on a dynamometer, swept over speed and load - the data a
contour map (fuel per kWh over RPM and throttle) and a histogram (how the vibration is spread) are made for.

    python tools/make_engine_dyno.py

TB6 (owner, 2026-12-02: "add examples for the histogram and contourf"). 10 Hz, about 12 minutes: RPM from 1000 to
6000 in steps of 500, at each speed the throttle walked from 10 % to 100 % and back down at the next (each point held
4 s, 1 s ramps between) - so the points cover the RPM x throttle plane. The answers are known:
  BSFC_g_kWh   the least fuel per kWh near 3200 RPM and 80 % throttle (an island on the map), highest at light load;
  Exhaust_C    rises with both speed and load;
  Vibration_g  two humps in its histogram: calm most of the run (near 0.3 g), a resonance band at 4000-4500 RPM adds
               the second (near 0.8 g);
  Coolant_C    held near 90 C by the thermostat, a little higher at full power.

EX (2026-12-09): and runup_vibration.csv - the engine block's accelerometer at 2 kHz through a run-up, with the answers
its spectra must find (see `runup`): the orders rising with the speed, the mount's resonance where the vibration's hump of
the sweep comes from, and a bearing defect seen in the envelope. With the example's layout and report:
engine_dyno.template.json / engine_dyno.template.he.json (the tabs - the map as contours, the run-up's spectrogram, the
spectra and the envelope, the spread - and the written report) and engine_dyno_report.md / .he.md (the same report for
`signalviewer-cli report --doc`, without the tabs' figures only the app draws).
"""
import json
import os
from typing import Dict, List, Optional

import numpy as np

from . import REPO_EXAMPLES

RATE = 10.0
RPMS = list(range(1000, 6001, 500))
THROTTLES = list(range(10, 101, 10))
HOLD, RAMP = 4.0, 1.0


def schedule():
    """The set points in order (a serpentine: up the throttle at one speed, down at the next) and when each starts."""
    pts = []
    for k, rpm in enumerate(RPMS):
        for thr in (THROTTLES if k % 2 == 0 else THROTTLES[::-1]):
            pts.append((rpm, thr))
    return pts


def sweep(seed: int = 11):
    rng = np.random.default_rng(seed)
    pts = schedule()
    knots_t, knots_r, knots_q = [], [], []
    t0 = 0.0
    for rpm, thr in pts:
        knots_t += [t0, t0 + HOLD]
        knots_r += [rpm, rpm]
        knots_q += [thr, thr]
        t0 += HOLD + RAMP
    t = np.round(np.arange(0, knots_t[-1], 1 / RATE), 1)
    rpm = np.interp(t, knots_t, knots_r)
    thr = np.interp(t, knots_t, knots_q)
    r, q = (rpm - 1000) / 5000, thr / 100                                     # 0..1 each
    torque = 260 * q ** 0.85 * (1 - 0.45 * ((rpm - 3800) / 3500) ** 2)
    torque = torque + 2.0 * rng.normal(size=len(t))
    power = torque * rpm * 2 * np.pi / 60 / 1000
    bsfc = 235 + 70 * ((rpm - 3200) / 2600) ** 2 + 140 * (1 - q) ** 2 + 25 * np.clip(q - 0.85, 0, None) / 0.15
    bsfc = bsfc + 3.0 * rng.normal(size=len(t))
    exhaust = 320 + 230 * r + 280 * q + 60 * r * q
    exhaust = np.convolve(exhaust, np.ones(15) / 15, mode="same") + 4 * rng.normal(size=len(t))
    exhaust[:8], exhaust[-8:] = exhaust[8], exhaust[-9]                      # the smoothing's edges
    band = 1 / (1 + np.exp((np.abs(rpm - 4250) - 300) / 40))              # the resonance: 4000 and 4500 RPM
    vib = 0.25 + 0.05 * q + 0.75 * band * (0.8 + 0.2 * q)
    vib = np.abs(vib + 0.06 * rng.normal(size=len(t)))
    coolant = 88 + 4 * np.clip(power / 140, 0, 1) + 0.3 * rng.normal(size=len(t))
    return {"Time": t, "RPM": rpm, "Throttle_pct": thr, "Torque_Nm": torque, "Power_kW": power,
            "BSFC_g_kWh": bsfc, "Exhaust_C": exhaust, "Coolant_C": coolant, "Vibration_g": vib}


def write(path, cols):
    names = list(cols)
    n = len(cols["Time"])
    with open(path, "w", newline="\n", encoding="utf-8") as f:
        f.write(",".join(names) + "\n")
        for i in range(n):
            f.write(",".join(f"{cols[k][i]:.3f}".rstrip("0").rstrip(".") for k in names) + "\n")


# ------------------------------------------------------------------------------------------------ the run-up's vibration

FS = 2000.0                      # Hz - the accelerometer's rate
RESONANCE_HZ, RESONANCE_Q = 142.0, 8.0          # the engine mount's resonance (fixed, whatever the speed)
RING_HZ, RING_TAU = 760.0, 0.0012               # the bearing housing's ring after each impact, and how fast it dies
BPFO = 3.57                      # the bearing's outer-race defect frequency, per shaft revolution (its data sheet)
ENV_BAND = (550.0, 950.0)        # the envelope channel's band-pass (the DAQ's demodulator)
PHASES = [(0.0, "IDLE"), (2.0, "RUN-UP"), (12.0, "COAST"), (14.0, "HOLD")]
KNOTS = ([0.0, 2.0, 12.0, 14.0, 20.0], [1000.0, 1000.0, 6000.0, 3000.0, 3000.0])


def _resonator(x: np.ndarray, f0: float, q: float) -> np.ndarray:
    """x through a lightly damped 2nd-order resonance at f0 (a fixed structural mode): white noise in, a line out."""
    w = 2 * np.pi * f0 / FS
    r = 1 - w / (2 * q)
    a1, a2 = 2 * r * np.cos(w), -r * r
    y = np.zeros(len(x))
    for n in range(2, len(x)):
        y[n] = a1 * y[n - 1] + a2 * y[n - 2] + x[n]
    return y * (1 - r)


def _gain(f: np.ndarray) -> np.ndarray:
    """The mount's amplification of a force at frequency f (a single-degree-of-freedom magnifier, Q at resonance)."""
    u = f / RESONANCE_HZ
    return 1 / np.sqrt((1 - u ** 2) ** 2 + (u / RESONANCE_Q) ** 2)


def _band(y: np.ndarray, lo: float, hi: float) -> np.ndarray:
    """A brick-wall band-pass through the FFT - its analytic signal (complex): its magnitude is the envelope."""
    n = len(y)
    spec = np.fft.fft(y)
    f = np.fft.fftfreq(n, 1 / FS)
    spec[(f < lo) | (f > hi)] = 0                    # the negative frequencies go too: the analytic signal, x 2
    return np.fft.ifft(2 * spec)


def runup(seed: int = 21):
    """A 20 s recording of the engine block's accelerometer at 2 kHz: idle, a run-up 1000 -> 6000 RPM, a coast down
    to 3000 and a hold there. Its content, with known answers:
      the engine's orders   1x (imbalance) and 2x (a four-cylinder's firing) and 4x - lines that rise with the speed;
      the mount resonance   142 Hz: a line that stays, and the 2nd order rings it hard as it crosses - at 4260 RPM
                            (in the sweep, the vibration's hump at 4000-4500 RPM);
      a bearing defect      impacts at 3.57 x the shaft speed (not an engine order), each ringing the housing at
                            760 Hz - amplitude-modulated bursts; the DAQ's envelope channel (550-950 Hz, demodulated)
                            shows their rate: 178.5 Hz in the hold at 3000 RPM, and its multiples."""
    rng = np.random.default_rng(seed)
    n = int(round(KNOTS[0][-1] * FS))
    t = np.arange(n) / FS
    cmd = np.interp(t, *KNOTS)
    rpm = np.zeros(n)
    rpm[0] = cmd[0]
    k = 1 / (0.25 * FS)                              # the speed follows its command with a 0.25 s lag
    for i in range(1, n):
        rpm[i] = rpm[i - 1] + k * (cmd[i - 1] - rpm[i - 1])
    rpm = rpm + 4.0 * rng.normal(size=n)
    hz = rpm / 60
    theta = 2 * np.pi * np.cumsum(hz) / FS          # the crank's angle
    s = (rpm / 3000.0)
    acc = (0.040 * s ** 2 * np.sin(theta + 0.3)
           + 0.070 * s * _gain(2 * hz) * np.sin(2 * theta)
           + 0.030 * s * _gain(4 * hz) * np.sin(4 * theta + 1.1))
    acc = acc + _resonator(rng.normal(size=n), RESONANCE_HZ, RESONANCE_Q) * 0.4
    # the bearing: one impact per pass of a ball over the defect - the balls slip a little, so each impact comes a
    # little early or late (8 % of its period, at random): the high harmonics of its rate smear into a band
    passes = BPFO * theta / (2 * np.pi)
    hit = np.flatnonzero(np.diff(np.floor(passes)) > 0) + 1
    period = 1 / (BPFO * hz[hit])
    when = t[hit] + 0.08 * period * rng.normal(size=len(hit))
    amp = 0.6 * s[hit] * (1 + 0.15 * rng.normal(size=len(hit)))
    span = int(0.012 * FS)
    for t0, a0, i0 in zip(when, amp, hit.tolist()):
        j = np.arange(max(0, int(i0) - 2), min(n, int(i0) + span))
        tau = t[j] - t0
        acc[j] += np.where(tau >= 0, a0 * np.exp(-np.clip(tau, 0, None) / RING_TAU) * np.sin(2 * np.pi * RING_HZ * tau), 0.0)
    acc = acc + 0.02 * rng.normal(size=n)
    env = np.abs(_band(acc, *ENV_BAND))
    phase = np.array([PHASES[int(np.searchsorted([p[0] for p in PHASES], x, "right")) - 1][1] for x in t])
    return {"time": t, "phase": phase, "engine.rpm_cmd": cmd, "engine.rpm": rpm, "block.accel [g]": acc, "block.accel_env [g]": env}


def write_runup(path, cols):
    names = list(cols)
    fmt = {"time": "%.4f", "engine.rpm_cmd": "%.1f", "engine.rpm": "%.1f", "block.accel [g]": "%.4f", "block.accel_env [g]": "%.4f"}
    with open(path, "w", newline="\n", encoding="utf-8") as f:
        f.write(",".join(names) + "\n")
        for i in range(len(cols["time"])):
            f.write(",".join(cols[k][i] if k == "phase" else (fmt[k] % cols[k][i]).rstrip("0").rstrip(".") for k in names) + "\n")


# ------------------------------------------------------------------------------------------------ the layout and report

FILES = ("dyno_sweep.csv", "runup_vibration.csv")
COLORS = {"cmd": "#7F7F7F", "rpm": "#0072B2", "acc": "#D55E00", "env": "#009E73", "vib": "#CC79A7", "exh": "#E69F00"}

WORDS: Dict[str, Dict] = {
    "en": {
        "name": "An engine on a dyno - its map and its vibration",
        "desc": "A steady-state sweep (the map as contours, the spread as histograms) and a run-up recorded at 2 kHz "
                "(spectrogram, spectrum, envelope) - and the written report.",
        "slots": {"sweep": "The steady-state sweep (10 Hz)", "runup": "The run-up's vibration (2 kHz)"},
        "tabs": ["Engine map", "Run-up", "Spectrum and envelope", "Spread"],
        "bsfc": "Fuel per kWh (BSFC) over RPM and throttle", "power": "Power over RPM and throttle",
        "vibmap": "Vibration over RPM and throttle", "exhmap": "Exhaust temperature over RPM and throttle",
        "spec": "Spectrogram of the block's vibration: the orders rise, the mount's line stays",
        "rpm": "Engine speed and its command", "acc": "The block's vibration",
        "fft": "Spectrum of the vibration", "envfft": "Envelope spectrum: the bearing's rate",
        "envspec": "Spectrogram of the envelope", "env": "The envelope channel",
        "hvib": "Vibration level in the sweep", "hexh": "Exhaust temperature in the sweep",
    },
    "he": {
        "name": "מנוע על דינמומטר - המפה שלו והרעידות שלו",
        "desc": "סריקה במצב יציב (המפה בקווי גובה, הפיזור בהיסטוגרמות) והאצה שנרשמה ב-2 קילו-הרץ (ספקטרוגרמה, ספקטרום, "
                "מעטפת) - והדוח הכתוב.",
        "slots": {"sweep": "הסריקה במצב יציב (10 הרץ)", "runup": "הרעידות בהאצה (2 קילו-הרץ)"},
        "tabs": ["מפת המנוע", "האצה", "ספקטרום ומעטפת", "פיזור"],
        "bsfc": "דלק לקוט\"ש (BSFC) לפי סל\"ד ומצערת", "power": "הספק לפי סל\"ד ומצערת",
        "vibmap": "רעידות לפי סל\"ד ומצערת", "exhmap": "טמפרטורת הפליטה לפי סל\"ד ומצערת",
        "spec": "ספקטרוגרמה של רעידות הבלוק: הסדרים עולים, קו התושבת נשאר",
        "rpm": "מהירות המנוע והפקודה שלה", "acc": "רעידות הבלוק",
        "fft": "ספקטרום הרעידות", "envfft": "ספקטרום המעטפת: הקצב של המיסב",
        "envspec": "ספקטרוגרמה של המעטפת", "env": "ערוץ המעטפת",
        "hvib": "רמת הרעידות בסריקה", "hexh": "טמפרטורת הפליטה בסריקה",
    },
}


def _sig(name: str, slot: str, color: Optional[str] = None, width: float = 1.5) -> dict:
    return {"name": name, "slot": slot, **({"color": color} if color else {}), "width": width}


def _plot(title: str, sigs: List[dict], **kw) -> dict:
    return {"title": title, "signals": sigs, **kw}


def template(lang: str) -> dict:
    """The example's layout (a Signal Viewer template, version 2): the sweep's map and spread, the run-up's spectra -
    and the written report. Every plot names its signals by name in its file's slot."""
    W = WORDS[lang]

    def contour(title: str, z: str) -> dict:
        return _plot(title, [_sig("RPM", "sweep"), _sig("Throttle_pct", "sweep"), _sig(z, "sweep")], mode="contour")
    acc, env = "block.accel", "block.accel_env"
    tabs = [
        {"name": W["tabs"][0], "rows": 2, "cols": 2, "linkX": False, "plots": [
            contour(W["bsfc"], "BSFC_g_kWh"), contour(W["power"], "Power_kW"),
            contour(W["vibmap"], "Vibration_g"), contour(W["exhmap"], "Exhaust_C")]},
        {"name": W["tabs"][1], "rows": 3, "cols": 1, "linkX": True, "rowSizes": [2, 1, 1],
         "lanes": [{"name": "phase", "slot": "runup"}], "plots": [
            _plot(W["spec"], [_sig(acc, "runup")], mode="spec"),
            _plot(W["rpm"], [_sig("engine.rpm_cmd", "runup", COLORS["cmd"], 1.0), _sig("engine.rpm", "runup", COLORS["rpm"])]),
            _plot(W["acc"], [_sig(acc, "runup", COLORS["acc"], 1.0)])]},
        {"name": W["tabs"][2], "rows": 2, "cols": 2, "linkX": True, "plots": [
            _plot(W["fft"], [_sig(acc, "runup", COLORS["acc"])], mode="fft", fftMethod="welch", fftLog=True),
            _plot(W["envfft"], [_sig(env, "runup", COLORS["env"])], mode="fft", fftMethod="welch", fftLog=True),
            _plot(W["env"], [_sig(env, "runup", COLORS["env"], 1.0)]),
            _plot(W["envspec"], [_sig(env, "runup")], mode="spec")]},
        {"name": W["tabs"][3], "rows": 1, "cols": 2, "linkX": False, "plots": [
            _plot(W["hvib"], [_sig("Vibration_g", "sweep", COLORS["vib"])], mode="hist"),
            _plot(W["hexh"], [_sig("Exhaust_C", "sweep", COLORS["exh"])], mode="hist")]},
    ]
    return {"version": 2, "id": f"engine-dyno-{lang}", "name": W["name"], "description": W["desc"],
            "slots": [{"id": w, "name": W["slots"][w], "file": f} for w, f in zip(("sweep", "runup"), FILES)],
            "tabs": tabs, "report": {"v": 1, "text": report(lang, app=True)}}


REPORT_EN = """# An engine on a dyno: its map, and what its vibration says

**The question:** where does the engine use the least fuel, and what makes it vibrate?

**The answer:** the least fuel per kWh is at high load in the middle of the speed range (the map's island); the vibration hump at 4000-4500 RPM is the mount's resonance, not the engine; and the envelope shows an outer-race bearing defect - replace the bearing.

## The two recordings

- `dyno_sweep.csv` - the engine held at steady points, 10 Hz: the speed from 1000 to 6000 RPM in steps of 500, at each
  speed the throttle from 10 to 100 % (each point held 4 s); torque, power, fuel per kWh (BSFC), exhaust and coolant
  temperatures and the vibration level.
- `runup_vibration.csv` - the engine block's accelerometer at 2 kHz for 20 s: idle, a run-up to 6000 RPM, a coast down
  to 3000 and a hold there; with the speed, its command and the data system's envelope channel (a band-pass of
  550-950 Hz, demodulated).

## The engine map

{{ tb = tmin({BSFC_g_kWh}) }}{{ tv = tmax({Vibration_g}) }}

- **Least fuel per kWh:** {{ min({BSFC_g_kWh}) :.0f }} g/kWh, at {{ mean({RPM}, tb - 0.2, tb + 0.2) :.0f }} RPM and
  {{ mean({Throttle_pct}, tb - 0.2, tb + 0.2) :.0f }} % throttle - an island on the map; light loads cost the most
  (up to {{ max({BSFC_g_kWh}) :.0f }} g/kWh).
- **Most power:** {{ max({Power_kW}) :.0f }} kW; most torque {{ max({Torque_Nm}) :.0f }} N·m.
- **Exhaust** from {{ min({Exhaust_C}) :.0f }} to {{ max({Exhaust_C}) :.0f }} °C, rising with both speed and load;
  **coolant** held at {{ mean({Coolant_C}) :.1f }} °C by the thermostat.
@map@
## The vibration: a hump, and where it comes from

The sweep's vibration level is calm most of the time - about {{ mean({Vibration_g}, 0, 300) :.2f }} g below 4000 RPM -
and has a second hump in its spread: up to {{ max({Vibration_g}) :.2f }} g, at {{ mean({RPM}, tv - 0.2, tv + 0.2) :.0f }} RPM.
The map shows it as a band across every throttle between 4000 and 4500 RPM: a speed, not a load.

The run-up tells why. Its spectrogram has three kinds of line:

1. **The engine's orders** - 1×, 2× (a four-cylinder fires twice a revolution) and 4× the shaft speed: lines that rise
   and fall with the speed.
2. **The mount's resonance** - a line at 142 Hz that stays whatever the speed. The 2nd order crosses it at
   142 × 60 / 2 = 4260 RPM, and the block shakes hardest there - on the way up and again on the way down
   (the largest vibration below 300 Hz at {{ tr = tmax(abs(lowpass({block.accel [g]}, 300))) }}{{ tr :.1f }} s, at
   {{ mean({engine.rpm}, tr - 0.05, tr + 0.05) :.0f }} RPM). That is the hump of the sweep.
3. **Lines at 3.57× and 7.14× the shaft speed, and a band near 760 Hz** that grows with the speed - no whole order of
   the engine: a bearing's defect, striking its housing, which rings at 760 Hz.

[[plot engine.rpm_cmd, engine.rpm]]

## The bearing, in the envelope

The envelope channel follows the 760 Hz ring's amplitude: its spectrum in the hold at
{{ mean({engine.rpm}, 15, 20) :.0f }} RPM ({{ mean({engine.rpm}, 15, 20) / 60 :.1f }} Hz on the shaft) has its line at
the rate of the impacts. The bearing's data sheet gives its outer-race defect frequency as 3.57 × the shaft:
{{ 3.57 * mean({engine.rpm}, 15, 20) / 60 :.1f }} Hz - not a multiple of the shaft speed, so not the engine. The line
(and its multiples) is there: an outer-race defect.

[[plot block.accel_env [g] | 16..16.2]]
@spectra@
## The run-up's phases

[[states phase]]

## The engine's speed against its command

[[tracking]]

## What to do

- Move the mount's resonance away from the 2nd order's running range, or damp it - the vibration hump at 4000-4500 RPM
  is the mount, not the engine.
- Replace the bearing; watch the envelope line at 3.57 × the shaft on the next run.
- Run the engine in its island of least fuel ({{ mean({RPM}, tb - 0.2, tb + 0.2) :.0f }} RPM, high load) where the
  application allows.
"""

REPORT_HE = """# מנוע על דינמומטר: המפה שלו, ומה הרעידות שלו מספרות

**השאלה:** היכן המנוע צורך הכי מעט דלק, ומה גורם לו לרעוד?

**התשובה:** הדלק הנמוך ביותר לקוט"ש בעומס גבוה באמצע תחום המהירויות (האי שבמפה); גבשושית הרעידות ב-4000-4500 סל"ד היא התהודה של התושבת, לא המנוע; והמעטפת מראה פגם במסלול החיצוני של המיסב - להחליף את המיסב.

## שתי ההקלטות

- `dyno_sweep.csv` - המנוע מוחזק בנקודות יציבות, 10 הרץ: המהירות מ-1000 עד 6000 סל"ד בצעדים של 500, ובכל מהירות
  המצערת מ-10 עד 100% (כל נקודה מוחזקת 4 שנ'); מומנט, הספק, דלק לקוט"ש (BSFC), טמפרטורות הפליטה ונוזל הקירור
  ורמת הרעידות.
- `runup_vibration.csv` - מד התאוצה של בלוק המנוע ב-2 קילו-הרץ במשך 20 שנ': סרק, האצה עד 6000 סל"ד, האטה עד 3000
  והחזקה שם; עם המהירות, הפקודה שלה וערוץ המעטפת של מערכת המדידה (מסנן מעביר פס 550-950 הרץ, אחרי גלאי).

## מפת המנוע

{{ tb = tmin({BSFC_g_kWh}) }}{{ tv = tmax({Vibration_g}) }}

- **הכי מעט דלק לקוט"ש:** {{ min({BSFC_g_kWh}) :.0f }} גרם לקוט"ש, ב-{{ mean({RPM}, tb - 0.2, tb + 0.2) :.0f }} סל"ד
  ו-{{ mean({Throttle_pct}, tb - 0.2, tb + 0.2) :.0f }}% מצערת - אי במפה; עומסים קלים עולים הכי הרבה
  (עד {{ max({BSFC_g_kWh}) :.0f }} גרם לקוט"ש).
- **הכי הרבה הספק:** {{ max({Power_kW}) :.0f }} קוט"ש; מומנט מרבי {{ max({Torque_Nm}) :.0f }} ניוטון-מטר.
- **הפליטה** מ-{{ min({Exhaust_C}) :.0f }} עד {{ max({Exhaust_C}) :.0f }} מעלות, עולה גם עם המהירות וגם עם העומס;
  **נוזל הקירור** מוחזק ב-{{ mean({Coolant_C}) :.1f }} מעלות על ידי התרמוסטט.
@map@
## הרעידות: גבשושית, ומאיפה היא באה

רמת הרעידות בסריקה שקטה רוב הזמן - בערך {{ mean({Vibration_g}, 0, 300) :.2f }} g מתחת ל-4000 סל"ד - ויש בפיזור שלה
גבשושית שנייה: עד {{ max({Vibration_g}) :.2f }} g, ב-{{ mean({RPM}, tv - 0.2, tv + 0.2) :.0f }} סל"ד. המפה מראה אותה
כפס לרוחב כל פתיחות המצערת בין 4000 ל-4500 סל"ד: מהירות, לא עומס.

ההאצה מסבירה למה. בספקטרוגרמה שלה שלושה סוגי קווים:

1. **הסדרים של המנוע** - פי 1, פי 2 (מנוע ארבעה צילינדרים מצית פעמיים בסיבוב) ופי 4 ממהירות הגל: קווים שעולים
   ויורדים עם המהירות.
2. **התהודה של התושבת** - קו ב-142 הרץ שנשאר בכל מהירות. הסדר השני חוצה אותו ב-142 × 60 / 2 = 4260 סל"ד, ושם הבלוק
   רועד הכי חזק - בעלייה ושוב בירידה (הרעידה הגדולה מתחת ל-300 הרץ ב-{{ tr = tmax(abs(lowpass({block.accel [g]}, 300))) }}{{ tr :.1f }}
   שנ', ב-{{ mean({engine.rpm}, tr - 0.05, tr + 0.05) :.0f }} סל"ד). זו הגבשושית של הסריקה.
3. **קווים בפי 3.57 ובפי 7.14 ממהירות הגל, ופס ליד 760 הרץ** שגדל עם המהירות - אף אחד מהם אינו סדר שלם של המנוע:
   פגם במיסב, שמכה בבית המיסב, והבית מצלצל ב-760 הרץ.

[[plot engine.rpm_cmd, engine.rpm]]

## המיסב, במעטפת

ערוץ המעטפת עוקב אחרי המשרעת של הצלצול ב-760 הרץ: הספקטרום שלו בהחזקה ב-{{ mean({engine.rpm}, 15, 20) :.0f }} סל"ד
({{ mean({engine.rpm}, 15, 20) / 60 :.1f }} הרץ על הגל) מראה קו בקצב המכות. דף הנתונים של המיסב נותן את תדר הפגם
בטבעת החיצונית: פי 3.57 ממהירות הגל, {{ 3.57 * mean({engine.rpm}, 15, 20) / 60 :.1f }} הרץ - לא כפולה של מהירות הגל,
ולכן לא המנוע. הקו (והכפולות שלו) שם: פגם בטבעת החיצונית.

[[plot block.accel_env [g] | 16..16.2]]
@spectra@
## שלבי ההאצה

[[states phase]]

## מהירות המנוע מול הפקודה

[[tracking]]

## מה לעשות

- להרחיק את התהודה של התושבת מתחום העבודה של הסדר השני, או לרסן אותה - גבשושית הרעידות ב-4000-4500 סל"ד היא
  התושבת, לא המנוע.
- להחליף את המיסב; לעקוב אחרי קו המעטפת בפי 3.57 ממהירות הגל בהרצה הבאה.
- להפעיל את המנוע באי של הדלק הנמוך ({{ mean({RPM}, tb - 0.2, tb + 0.2) :.0f }} סל"ד, עומס גבוה) כשהשימוש מאפשר.
"""

# the tabs' figures (contours, spectrogram, spectra) are drawn from the session's tabs: in the layout's report only,
# not in the .md the command line reads
def _app_parts(lang: str) -> Dict[str, str]:
    W = WORDS[lang]
    return {"map": "\n[[%s.%s]]\n\n[[%s.%s]]\n" % (W["tabs"][0], W["bsfc"], W["tabs"][0], W["vibmap"]),
            "spectra": "\n[[%s]]\n\n[[%s]]\n" % (W["tabs"][1], W["tabs"][2])}


def report(lang: str, app: bool) -> str:
    text = REPORT_EN if lang == "en" else REPORT_HE
    for k in ("map", "spectra"):
        text = text.replace(f"@{k}@", _app_parts(lang)[k] if app else "")
    return text


def main(out=None) -> None:
    out = out or os.path.join(REPO_EXAMPLES, "engine_dyno")
    os.makedirs(out, exist_ok=True)
    write(os.path.join(out, "dyno_sweep.csv"), sweep())
    write_runup(os.path.join(out, "runup_vibration.csv"), runup())
    for lang, suffix in (("en", ""), ("he", ".he")):
        with open(os.path.join(out, f"engine_dyno.template{suffix}.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(template(lang), f, indent=1, ensure_ascii=False)
            f.write("\n")
        with open(os.path.join(out, f"engine_dyno_report{suffix}.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(report(lang, app=False))
    print("written to", os.path.abspath(out))


if __name__ == "__main__":
    main()
