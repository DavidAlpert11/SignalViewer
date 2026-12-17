"""Writes examples/param_change/: one simulation run twice with one input parameter changed - the example of
*Where did the runs part* (IV5).

    python tools/make_param_change.py

A pump driven by an electric motor, 50 Hz, 40 s, the same current command in both runs (0 A, 20 A at 3 s, 30 A at
20 s, 10 A at 30 s); only the motor's torque constant differs:
  pump_kt050.csv   kt = 0.050 N*m/A
  pump_kt055.csv   kt = 0.055 N*m/A (+10 %)
The model, in its order (each block feeds the next, nothing feeds back): the motor's torque (kt x current, at once) ->
the shaft's speed (its inertia against friction and the pump's load) -> the pump's flow (lags the speed) -> the line's
pressure (lags the flow squared) -> the tank's level (filled through the line at its pressure, drains through an
orifice). So the runs part in that order, each later than the one before. The rest does not depend on kt: the command, the supply voltage (constant,
the same), the ambient temperature (each run its own sensor noise), and the parameter itself as a constant column
(param.kt). Speed, flow, pressure, level and temperature carry sensor noise, each run its own (a fixed seed per run).

IV7: param_change_report.md / .he.md - the report an engineer builds on every new version of the model (live parts,
computed again on whichever two runs it is given):
    signalviewer-cli report --doc param_change_report.md pump_kt050.csv pump_kt055.csv --out report.html
"""
import os
from typing import Dict

import numpy as np

from . import REPO_EXAMPLES

RATE, DUR = 50.0, 40.0
ORDER = ["motor.torque", "shaft.speed", "pump.flow", "line.pressure", "tank.level"]   # the model's order
FILES = {"pump_kt050.csv": (0.050, 1), "pump_kt055.csv": (0.055, 2)}
REPORTS = {
    "param_change_report.md": """# The new run against the reference

**The question:** one input was changed between the reference run (A) and the new one (B) - which signals parted first, and in what order?

**The answer:** the first line of *What to look at* below - which signal parted first, when, and what differs in the inputs - and the account under *Where the runs parted*; both are computed again on whichever two runs this report is built on. An order of events, never a cause.

[[summary]]

The first file is the reference (A), the second the new run (B). Every number below is computed again each time the
report is built, on the two files it is given.

## Where the runs parted

[[parted]]

## What changed when the current was switched on

[[changed B | from 2, to 8, compare A]]
""",
    "param_change_report.he.md": """# הריצה החדשה מול ריצת הייחוס

**השאלה:** קלט אחד שונה בין ריצת הייחוס (A) לחדשה (B) - אילו סיגנלים נפרדו ראשונים, ובאיזה סדר?

**התשובה:** השורה הראשונה של *על מה להסתכל* למטה - איזה סיגנל נפרד ראשון, מתי, ומה שונה בקלטים - והתיאור תחת *היכן הריצות נפרדו*; שניהם מחושבים מחדש על כל שתי ריצות שהדוח נבנה עליהן. סדר של אירועים, אף פעם לא סיבה.

[[summary]]

הקובץ הראשון הוא הייחוס (A), השני הריצה החדשה (B). כל מספר כאן מחושב מחדש בכל פעם שהדוח נבנה, על שני הקבצים שניתנו לו.

## היכן הריצות נפרדו

[[parted]]

## מה השתנה כשהזרם הופעל

[[changed B | from 2, to 8, compare A]]
"""}


def run(kt: float, seed: int) -> Dict[str, np.ndarray]:
    """One run's columns (Euler at the sample step: deterministic)."""
    rng = np.random.default_rng(seed)
    dt = 1.0 / RATE
    t = np.round(np.arange(0.0, DUR, dt), 6)
    cmd = np.select([t >= 30, t >= 20, t >= 3], [10.0, 30.0, 20.0], 0.0)
    torque = kt * cmd
    J, b, cp = 0.02, 0.002, 4.4e-6                  # inertia, friction, the pump's load (x speed^2)
    w = flow = press = 0.0
    level = 0.5
    cols = {k: np.empty(len(t)) for k in ("w", "q", "p", "l")}
    for i in range(len(t)):
        w += (torque[i] - b * w - cp * w * w) / J * dt
        flow += (0.1 * w - flow) / 0.4 * dt          # l/min, lags the speed by 0.4 s
        press += (0.005 * flow * flow - press) / 1.0 * dt
        level += (0.25 * np.sqrt(max(press, 0.0)) - 0.35 * np.sqrt(max(level, 0.0))) / 1.5 * dt   # the line fills it
        cols["w"][i], cols["q"][i], cols["p"][i], cols["l"][i] = w, flow, press, level
    n = len(t)
    return {
        "time": t,
        "cmd.current [A]": cmd,
        "motor.torque [N*m]": torque,
        "shaft.speed [rad/s]": cols["w"] + rng.normal(0, 0.5, n),
        "pump.flow [l/min]": cols["q"] + rng.normal(0, 0.05, n),
        "line.pressure [bar]": cols["p"] + rng.normal(0, 0.01, n),
        "tank.level [m]": cols["l"] + rng.normal(0, 0.002, n),
        "supply.voltage [V]": np.full(n, 48.0),
        "ambient.temp [degC]": 21.0 + 0.5 * np.sin(2 * np.pi * t / 40.0) + rng.normal(0, 0.05, n),
        "param.kt [N*m/A]": np.full(n, kt),
    }


def write(path: str, cols: Dict[str, np.ndarray]) -> None:
    names = list(cols)
    lines = [",".join(names)]
    for i in range(len(cols["time"])):
        lines.append(",".join(f"{cols[n][i]:.2f}" if n == "time" else f"{cols[n][i]:.5g}" for n in names))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def main(out=None) -> None:
    out = out or os.path.join(REPO_EXAMPLES, "param_change")
    os.makedirs(out, exist_ok=True)
    for name, (kt, seed) in FILES.items():
        write(os.path.join(out, name), run(kt, seed))
    for name, text in REPORTS.items():
        with open(os.path.join(out, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    print("written to", os.path.abspath(out))


if __name__ == "__main__":
    main()
