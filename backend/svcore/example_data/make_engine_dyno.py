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
"""
import os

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


def main(out=None) -> None:
    out = out or os.path.join(REPO_EXAMPLES, "engine_dyno")
    os.makedirs(out, exist_ok=True)
    write(os.path.join(out, "dyno_sweep.csv"), sweep())
    print("written to", os.path.abspath(out))


if __name__ == "__main__":
    main()
