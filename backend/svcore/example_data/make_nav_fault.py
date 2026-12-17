"""Writes examples/nav_fault/: one simulated vehicle flown twice, the second with a fault in its navigation model - the
example of *the story of a divergence* (IV9).

    python tools/make_nav_fault.py

A pitch loop at 50 Hz for 40 s, the same command in both runs (0 deg, 5 deg from 2 s to 6 s, then 0). The airframe's
short period is unstable on its own (q' = 2 q + elevator, deg/s/s), held by a controller on the NAVIGATION's pitch and
rate (elevator = -9 (pitch_nav - cmd) - kq rate_nav, within +-25 deg; ctrl.limited 1 when the limit holds it). The rate
gain kq is SCHEDULED on the navigation's speed (6 below 27 m/s, 4.5 below 30, 3 above); the speed asked rises from
25 to 32 m/s at 20 s, so the reference switches its gain at about 21 and 23 s. The navigation integrates the gyro, and
its speed integrates the accelerometer less gravity taken at ITS pitch:
  ref.csv     the navigation is right
  fault.csv   from 8 s its model of the gyro is wrong: a bias growing 0.5 deg/s each second is taken off a gyro that
              has none - its rate is wrong by the bias, its pitch drifts, the controller holds the WRONG pitch.
So, in order: the navigation's rate parts at 8 s; the true pitch climbs away (0.25 (t - 8)^2 deg) and leaves
everything the reference did; the navigation's speed runs high (its pitch is wrong), so the scheduled gain switches
earlier than the reference's - a second error caused by the first; its status turns DEGRADED when the gyro and the accelerometers disagree by 10 deg; the
pitch passes 90 deg (about 27 s) - the Euler angles are singular there and roll and yaw jump by 180 deg; the trim
grows until the elevator rests on its limit (about 33 s); unheld, the rate runs away (doubling every 0.35 s), the
high rates couple into the lateral sensors and commands - most of the remaining signals part at once - and the
simulation stops when the rate passes 400 deg/s, before the reference's end.
The attitude is written as Euler angles (true.roll / pitch / yaw, 3-2-1) and as a quaternion (true.qw .. qz); the
truth of what the navigation estimates as true.pitch / q / speed beside nav.pitch / q / speed. The
sensors (imu.*) carry their own noise in each run (a fixed seed per run); the lateral commands are computed from them;
the rest is noise-free, written with 6 significant digits. Bystanders: the bus voltage, the wind, the temperature."""
import os
from typing import Dict, List

import numpy as np

from . import REPO_EXAMPLES

RATE, DUR, FAULT = 50.0, 40.0, 8.0
FILES = {"ref.csv": (False, 1), "fault.csv": (True, 2)}
# IV7: the report a reader builds on a run that went wrong against one that did not - its live parts tell what happened,
# in order, on whichever two runs it is given: signalviewer-cli report --doc nav_fault_report.md ref.csv fault.csv --out r.html
REPORTS = {
    "nav_fault_report.md": """# What happened in the failed run

**The question:** the second run failed where the first did not - what happened, and in what order?

**The answer:** the first line of *What to look at* below - which signal parted first and when - and the account under *Where the runs parted*, from *Where to look first* to the run's end; both are computed again on whichever two runs this report is built on. An order of events, never a cause.

[[summary]]

The first file is the run that went well (A, the reference), the second the one that did not (B). The account below is
computed again each time the report is built, on the two files it is given.

## Where the runs parted, and what happened after

The brief account; `[[parted | story full]]` tells every line of it.

[[parted]]
""",
    "nav_fault_report.he.md": """# מה קרה בריצה שנכשלה

**השאלה:** הריצה השנייה נכשלה במקום שבו הראשונה לא - מה קרה, ובאיזה סדר?

**התשובה:** השורה הראשונה של *על מה להסתכל* למטה - איזה סיגנל נפרד ראשון ומתי - והתיאור תחת *היכן הריצות נפרדו*, מ*היכן להסתכל ראשון* ועד סוף הריצה; שניהם מחושבים מחדש על כל שתי ריצות שהדוח נבנה עליהן. סדר של אירועים, אף פעם לא סיבה.

[[summary]]

הקובץ הראשון הוא הריצה שהצליחה (A, הייחוס), השני זו שלא (B). התיאור למטה מחושב מחדש בכל פעם שהדוח נבנה, על שני
הקבצים שניתנו לו.

## היכן הריצות נפרדו, ומה קרה אחר כך

התיאור המקוצר; `[[parted | story full]]` מספר את כל השורות שלו.

[[parted]]
"""}
ORDER = ["nav.q", "true.pitch", "ctrl.kq", "nav.status", "true.roll", "ctrl.elevator"]      # the account, in the model's order


def _quat(roll: np.ndarray, pitch: np.ndarray, yaw: np.ndarray) -> np.ndarray:
    """3-2-1 angles (deg) -> (4, n) w-first."""
    r, p, y = (np.radians(a) / 2 for a in (roll, pitch, yaw))
    cr, sr, cp, sp, cy, sy = np.cos(r), np.sin(r), np.cos(p), np.sin(p), np.cos(y), np.sin(y)
    return np.array([cr * cp * cy + sr * sp * sy, sr * cp * cy - cr * sp * sy,
                     cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy])


def run(fault: bool, seed: int) -> Dict[str, np.ndarray]:
    """One run's columns (explicit Euler at the sample step: deterministic)."""
    from svcore.vectors import dcm_to_euler, quat_to_dcm
    rng = np.random.default_rng(seed)
    dt = 1.0 / RATE
    t_all = np.round(np.arange(0.0, DUR, dt), 6)
    cmd = np.where((t_all >= 2) & (t_all < 6), 5.0, 0.0)
    thrust = np.where(t_all >= 20, 7.0, 0.0)             # the speed asked: 25 m/s, 32 m/s from 20 s
    theta = q = th_nav = 0.0
    v = v_nav = 25.0
    cols: Dict[str, List[float]] = {k: [] for k in ("theta", "q", "qn", "thn", "el", "bias", "v", "vn", "kq", "lim")}
    for i, t in enumerate(t_all):
        bias = 0.5 * (t - FAULT) if fault and t >= FAULT else 0.0
        q_nav = q - bias                                 # the navigation's rate: the gyro minus the bias it believes in
        kq = 6.0 if v_nav < 27.0 else 4.5 if v_nav < 30.0 else 3.0     # the rate gain, scheduled on the ESTIMATED speed
        raw = -9.0 * (th_nav - cmd[i]) - kq * q_nav
        el = float(np.clip(raw, -25.0, 25.0))
        for k, x in (("theta", theta), ("q", q), ("qn", q_nav), ("thn", th_nav), ("el", el), ("bias", bias),
                     ("v", v), ("vn", v_nav), ("kq", kq), ("lim", float(abs(raw) > 25.0))):
            cols[k].append(x)
        if abs(q) > 400.0:                               # the simulation stops: out of its envelope
            break
        theta += q * dt
        th_nav += q_nav * dt
        q += (2.0 * q + el) * dt
        # the speed: towards its target, slowed by climbing; the navigation's speed integrates the accelerometer
        # (which feels the true pitch) and takes off gravity at ITS pitch - a wrong pitch makes a wrong speed
        accel = 0.2 * (25.0 + thrust[i] - v) - 2.94 * np.sin(np.radians(theta))
        f_x = accel + 2.94 * np.sin(np.radians(theta))
        v += accel * dt
        v_nav += (f_x - 2.94 * np.sin(np.radians(th_nav))) * dt
    n = len(cols["q"])
    t = t_all[:n]
    th, qq = np.array(cols["theta"]), np.array(cols["q"])
    gust = 0.3 * np.sin(2 * np.pi * t / 7.0)            # the same calm air in both runs
    # the attitude: a fixed heading of 30 deg, a small roll from the air, the pitch as flown (it may pass 90 deg);
    # read back as 3-2-1 angles from the quaternion, as a recorder would - at 90 deg roll and yaw jump by 180
    quat = _quat(gust, th, np.full(n, 30.0))
    eul = dcm_to_euler(quat_to_dcm(quat), "321")
    coup = 0.004 * qq * np.abs(qq)                       # high rates couple into the lateral axes
    p_m = gust * 0.5 + coup + rng.normal(0, 0.3, n)
    r_m = 0.5 * coup + rng.normal(0, 0.3, n)
    ay = 0.02 * coup + rng.normal(0, 0.05, n)
    innov = th - np.array(cols["thn"])                   # what the accelerometers say against the navigation
    return {
        "time": t,
        "ctrl.pitch_cmd [deg]": cmd[:n],
        "nav.pitch [deg]": np.array(cols["thn"]),
        "nav.q [deg/s]": np.array(cols["qn"]),
        "nav.status": np.where(np.abs(innov) > 10.0, "DEGRADED", "OK"),
        "true.roll [deg]": eul[0], "true.pitch [deg]": eul[1], "true.yaw [deg]": eul[2],
        "true.qw": quat[0], "true.qx": quat[1], "true.qy": quat[2], "true.qz": quat[3],
        "ctrl.elevator [deg]": np.array(cols["el"]),
        "ctrl.kq": np.array(cols["kq"]),
        "ctrl.limited": np.array(cols["lim"]),
        "nav.speed [m/s]": np.array(cols["vn"]),
        "air.speed [m/s]": np.array(cols["v"]) + rng.normal(0, 0.1, n),
        "true.q [deg/s]": qq,
        "true.speed [m/s]": np.array(cols["v"]),
        "imu.q [deg/s]": qq + rng.normal(0, 0.2, n),
        "imu.p [deg/s]": p_m,
        "imu.r [deg/s]": r_m,
        "imu.ay [m/s/s]": ay,
        "imu.ax [m/s/s]": 0.5 + 0.01 * coup + rng.normal(0, 0.05, n),
        "imu.az [m/s/s]": -9.81 + 0.03 * coup + rng.normal(0, 0.08, n),
        "air.beta [deg]": 0.2 * coup / 4 + rng.normal(0, 0.1, n),
        "ctrl.throttle [%]": 60.0 + 0.05 * coup + rng.normal(0, 0.2, n),
        "ctrl.aileron [deg]": -2.0 * p_m,
        "ctrl.rudder [deg]": -1.5 * r_m + 0.5 * ay,
        "power.bus [V]": 28.0 + rng.normal(0, 0.05, n),
        "env.wind [m/s]": 3.0 + 0.5 * np.sin(2 * np.pi * t / 23.0) + rng.normal(0, 0.1, n),
        "ambient.temp [degC]": 15.0 + 0.01 * t + rng.normal(0, 0.05, n),
    }


def write(path: str, cols: Dict[str, np.ndarray]) -> None:
    names = list(cols)

    def cell(n: str, v) -> str:
        if n == "time":
            return f"{v:.2f}"
        return str(v) if isinstance(v, str) else f"{v:.6g}"
    lines = [",".join(names)]
    for i in range(len(cols["time"])):
        lines.append(",".join(cell(n, cols[n][i]) for n in names))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def main(out=None) -> None:
    out = out or os.path.join(REPO_EXAMPLES, "nav_fault")
    os.makedirs(out, exist_ok=True)
    for name, (fault, seed) in FILES.items():
        write(os.path.join(out, name), run(fault, seed))
    for name, text in REPORTS.items():
        with open(os.path.join(out, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    print("written to", os.path.abspath(out))


if __name__ == "__main__":
    main()
