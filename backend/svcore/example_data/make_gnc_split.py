"""RG4 (owner, 2026-12-16): one simulation written as one file per part - the way many simulations write it - in three
scenarios. Each scenario is the end-to-end example's flight (make_automations_example.build) cut into five files at the
rates such files usually have: the 6-DOF and the control at the full rate, the sensors, the navigation and the guidance
at half of it. Opened together, the app offers to join each scenario into one recording (RG1 - RG3); the scenarios are
three flights of one kind (RG8).

    nominal   the flight as planned, no fault
    gusty     the same mission a little faster, other noise
    faults    the example's planted faults (a manual phase, the INS's velocity jump and walk, the second solution's
              radians, the frequency sweep)
"""
import csv
import os
import tempfile

from svcore.example_data import make_automations_example as ae

PARTS = {"6dof": ("6dof.",), "sensors": ("imu.", "gps.", "baro.", "mag.", "airspeed."), "nav": ("ins.", "ekf."),
         "guidance": ("mode", "gdn.", "wp.", "target."), "control": ("ctrl.", "act.", "mix.")}
HALF = {"sensors", "nav", "guidance"}
SCENARIOS = {"nominal": {"variant": 0.0, "faults": False}, "gusty": {"variant": 0.6, "faults": False},
             "faults": {"variant": 0.0, "faults": True}}
FILES = ["%s_%s.csv" % (s, p) for s in SCENARIOS for p in PARTS]


def split(src: str, folder: str, stem: str) -> list:
    with open(src, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    head, body = rows[0], rows[1:]
    out = []
    for part, pre in PARTS.items():
        keep = [0] + [i for i, n in enumerate(head) if i and n.startswith(pre)]
        path = os.path.join(folder, "%s_%s.csv" % (stem, part))
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow([head[i] for i in keep])
            for r in body[::2 if part in HALF else 1]:
                w.writerow([r[i] for i in keep])
        out.append(path)
    return out


def main(out=None):
    folder = os.path.join(out or ae.REPO_EXAMPLES, "gnc_split")
    os.makedirs(folder, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for name, o in SCENARIOS.items():
            src = ae.build(os.path.join(tmp, name + ".csv"), ae.END_TO_END, variant=o["variant"], faults=o["faults"], gn8=o["faults"])
            split(src, folder, name)
            model = os.path.join(tmp, name + ".model.json")      # the model file beside the joined recording (<name>.model.json)
            if os.path.exists(model):
                os.replace(model, os.path.join(folder, name + ".model.json"))
            else:
                ae.write_model(os.path.join(folder, name + ".model.json"), faults=False, mixer=True)
    print("wrote", folder)
    return folder


if __name__ == "__main__":
    main()
