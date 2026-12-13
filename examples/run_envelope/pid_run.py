"""One run of a PID loop in wind - it stands in for YOUR program (an .exe, a MATLAB script, a simulator).

    python pid_run.py params.json

It reads one JSON file with the run's inputs - {"run_id": "...", "Kp": 1, "Ki": 1.5, "Kd": 10, "wind": 5,
"out_dir": "<the results folder>"} - simulates a step of an angle loop (inertia, friction, a motor that saturates,
a gusting wind) and writes ONE file, statistics_<n>.csv (n: the next free number in the folder; with only "out" in
the JSON: exactly that file - the way sweep_wrapper.py runs it), with a header and one row:

    Kp,Ki,Kd,wind,overshoot,settling_time,motor_sat,energy,phase_margin,run_id

The file's name says nothing about the run: Signal Viewer finds each row's run by its run_id column (or, without
one, by its inputs). Python 3.8+, standard library only; about a millisecond a run.
"""
import cmath
import json
import math
import os
import sys

J, B, UMAX, DT, T = 0.05, 0.1, 6.0, 0.002, 6.0     # inertia, friction, motor limit, time step, length (s)
SP, SI, SD = 5.0, 0.8, 0.12                           # the gains as typed -> the loop's own units
COLUMNS = ["Kp", "Ki", "Kd", "wind", "overshoot", "settling_time", "motor_sat", "energy", "phase_margin", "run_id"]


def phase_margin(kp, ki, kd):
    """Of the open loop PID(s) x 1 / (J s^2 + B s), at the frequency where its gain is 1 (degrees)."""
    p, i, d = SP * kp, SI * ki, SD * kd
    loop = lambda w: (d * (1j * w) ** 2 + p * 1j * w + i) / (1j * w) / (J * (1j * w) ** 2 + B * 1j * w)
    lo, hi = 1e-3, 1e4
    if abs(loop(hi)) > 1:
        return 90.0
    for _ in range(100):
        m = math.sqrt(lo * hi)
        lo, hi = (m, hi) if abs(loop(m)) > 1 else (lo, m)
    return 180 + math.degrees(cmath.phase(loop(hi)))


def simulate(kp, ki, kd, wind):
    p, i, d = SP * kp, SI * ki, SD * kd
    angle = rate = integral = peak = energy = last_out = 0.0
    sat = 0
    n = int(T / DT)
    for k in range(n):
        t = k * DT
        e = 1.0 - angle
        u = p * e + i * integral - d * rate                # the derivative on the measurement: no kick
        if abs(u) > UMAX:
            sat += 1
            u = math.copysign(UMAX, u)
        else:
            integral += e * DT                             # no wind-up while the motor is at its limit
        gust = 0.015 * wind * (math.sin(1.3 * t) + 0.5 * math.sin(3.7 * t + 1)) - 0.01 * wind
        rate += (u - B * rate + gust) / J * DT
        angle += rate * DT
        peak = max(peak, angle)
        energy += u * u * DT
        if abs(1.0 - angle) > 0.05:
            last_out = t
    return {"overshoot": max(0.0, (peak - 1) * 100), "settling_time": last_out + DT, "motor_sat": sat / n * 100,
            "energy": energy, "phase_margin": phase_margin(kp, ki, kd)}


def write_row(folder, row):
    """statistics_<n>.csv, n the next free number - runs side by side never take the same name."""
    os.makedirs(folder, exist_ok=True)
    n = 1
    while True:
        path = os.path.join(folder, f"statistics_{n}.csv")
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
        except FileExistsError:
            n += 1
            continue
        with os.fdopen(fd, "w", newline="") as f:
            f.write(",".join(COLUMNS) + "\n")
            f.write(",".join(_fmt(row[c]) for c in COLUMNS) + "\n")
        return path


def _fmt(v):
    return f"{v:.6g}" if isinstance(v, float) else str(v)


def run(params_path):
    """The sweep wrapper's way (sweep_wrapper.py --sim pid_run.py): one run, in its process."""
    if main([params_path]):
        raise RuntimeError(f"pid_run.py: no run for {params_path}")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__)
        return 2
    with open(argv[0], encoding="utf-8") as f:
        p = json.load(f)
    kp, ki, kd, wind = (float(p[k]) for k in ("Kp", "Ki", "Kd", "wind"))
    if p.get("fail_kd") is not None and kd == float(p["fail_kd"]):       # a run that fails on purpose (an example)
        print(f"pid_run.py: Kd = {kd:g} - this run fails on purpose, to show how a failed run is shown", file=sys.stderr)
        return 1
    row = {"Kp": kp, "Ki": ki, "Kd": kd, "wind": wind, **simulate(kp, ki, kd, wind), "run_id": p.get("run_id", "")}
    if p.get("out") and not p.get("out_dir"):              # the exact file asked for (the wrapper's way)
        os.makedirs(os.path.dirname(os.path.abspath(p["out"])), exist_ok=True)
        with open(p["out"], "w", newline="") as f:
            f.write(",".join(COLUMNS) + "\n" + ",".join(_fmt(row[c]) for c in COLUMNS) + "\n")
        print(p["out"])
        return 0
    print(write_row(p.get("out_dir") or ".", row))
    return 0


if __name__ == "__main__":
    sys.exit(main())
