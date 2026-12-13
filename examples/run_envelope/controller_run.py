"""One run of a controller in wind, with DESIGN CHOICES - it stands in for YOUR program when a choice opens its own
parameters (Signal Viewer: Columns - Option (compare)).

    python controller_run.py params.json

The choices, a tree two levels deep:

    controller = PID  -> kp, kd, and a filter: filter_type = A -> fa   |   filter_type = B -> fb
    controller = LQR  -> q, r

A parameter outside the run's branch comes as null (an LQR run has no kp) and is written as an empty cell. The run
writes ONE row into {"out": ...} (or a statistics_<n>.csv in "out_dir"), with the columns

    controller,filter_type,kp,kd,fa,fb,q,r,wind,overshoot,settling_time,energy,phase_margin,run_id

Built on pid_run.py's loop (beside this file). Python 3.8+, standard library only.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pid_run  # noqa: E402

COLUMNS = ["controller", "filter_type", "kp", "kd", "fa", "fb", "q", "r", "wind",
           "overshoot", "settling_time", "energy", "phase_margin", "run_id"]


def simulate(p):
    wind = float(p["wind"])
    if p["controller"] == "LQR":
        q, r = float(p["q"]), float(p["r"])
        out = pid_run.simulate(min(2.0, q / 20.0), 2.0, min(18.0, 12.0 + q / (5.0 * r)), wind)
        out["energy"] *= 1.0 + 0.04 * r
        return out
    out = pid_run.simulate(float(p["kp"]), 2.0, float(p["kd"]), wind)
    if p["filter_type"] == "A":                 # a low-pass on the rate: calmer motor, a little more overshoot
        fa = float(p["fa"])
        out["overshoot"] *= 1.0 + 0.4 / fa
        out["energy"] *= 0.92 + 0.08 / fa
    else:                                       # a notch: cheaper, costs phase
        fb = float(p["fb"])
        out["energy"] *= 0.86
        out["phase_margin"] -= 6.0 / fb
    return out


def _cell(v):
    return "" if v is None or v == "" else pid_run._fmt(float(v)) if isinstance(v, (int, float)) else str(v)


def row_of(p):
    row = {k: p.get(k) for k in COLUMNS}
    if p.get("controller") == "LQR":
        row["filter_type"] = None
    row.update(simulate(p))
    row["run_id"] = p.get("run_id", "")
    return row


def write(path, rows, header=True):
    with open(path, "a" if not header else "w", newline="") as f:
        if header:
            f.write(",".join(COLUMNS) + "\n")
        for row in rows:
            f.write(",".join(_cell(row.get(c)) for c in COLUMNS) + "\n")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__)
        return 2
    with open(argv[0], encoding="utf-8") as f:
        p = json.load(f)
    row = row_of(p)
    if p.get("out") and not p.get("out_dir"):
        os.makedirs(os.path.dirname(os.path.abspath(p["out"])), exist_ok=True)
        write(p["out"], [row])
        print(p["out"])
        return 0
    folder = p.get("out_dir") or "."
    os.makedirs(folder, exist_ok=True)
    n = 1
    while os.path.exists(os.path.join(folder, f"statistics_{n}.csv")):
        n += 1
    write(os.path.join(folder, f"statistics_{n}.csv"), [row])
    return 0


if __name__ == "__main__":
    sys.exit(main())
