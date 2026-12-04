"""TR1's example: a delivery drone's controller tuned for one payload, and the same tuning at the other payloads.

What we choose - the PARAMETERS:      kp, kd, filter_hz                       (5 x 4 x 3 = 60 sets)
What we don't choose - the SCENARIOS: wind_mps, gusts                         (3 x 2 = 6 combinations)
The column studied value by value:    payload_kg 1 / 2 / 3                     (the mission sets it, not us)
What we measure - the OUTPUTS:        tracking_error_deg, overshoot_pct, motor_temp_c, energy_wh

1,080 runs. The study (payload_transfer.svsweep): tracking_error_deg <= 4, overshoot_pct <= 12, motor_temp_c <= 85 in
every scenario, then the least energy_wh; *Across a column* on payload_kg. What it shows: the 1 kg tuning is too soft
for 2 and 3 kg (the tracking error fails), the 2 kg tuning overshoots at 1 kg and is too soft at 3 kg, the 3 kg tuning
overshoots at 1 kg - and one robust tuning holds at every payload for at most ~3 % more energy, its limit moving from
the overshoot (1 kg) to the tracking error (2 kg) to the motor temperature (3 kg).
"""
import itertools
import json
import os

import numpy as np
import pandas as pd

GUST = {"none": 0.0, "strong": 1.0}


def make() -> pd.DataFrame:
    rng = np.random.default_rng(31)
    rows = []
    run = 1
    for payload, kp, kd, fhz, wind, gust in itertools.product((1, 2, 3), (0.8, 1.0, 1.2, 1.4, 1.6), (0.05, 0.1, 0.15, 0.2),
                                                              (20, 40, 80), (0, 6, 12), GUST):
        load = 0.08 * wind + 0.9 * GUST[gust]                                   # how hard the scenario is
        err = 1.0 + (0.45 * payload + load) * (1.25 / kp) ** 1.6 * 0.8 + 6 * abs(kd - 0.12) + 0.01 * abs(fhz - 40)
        over = 2 + 40 * max(0.0, kp - 0.5 - 0.3 * payload) / (1 + 8 * kd) + 1.6 * load + 0.04 * max(0, 40 - fhz) + 14 * max(0.0, kd - 0.15)
        temp = 44 + 6 * payload + 3.2 * kp * payload + 20 * kd + 2.2 * load + 0.05 * fhz
        energy = 30 + 11 * payload + 0.5 * wind + 4 * kp + 9 * kd + 2.5 * GUST[gust] + 0.02 * fhz
        rows.append({"payload_kg": payload, "kp": kp, "kd": kd, "filter_hz": fhz, "wind_mps": wind, "gusts": gust,
                     "run_id": run,
                     "tracking_error_deg": round(err + rng.normal(0, 0.05), 3),
                     "overshoot_pct": round(over + rng.normal(0, 0.15), 2),
                     "motor_temp_c": round(temp + rng.normal(0, 0.3), 1),
                     "energy_wh": round(energy + rng.normal(0, 0.1), 2)})
        run += 1
    return pd.DataFrame(rows)


ROLES = [("payload_kg", "hold", "ordinal"), ("kp", "param", "linear"), ("kd", "param", "linear"), ("filter_hz", "param", "ordinal"),
         ("wind_mps", "hold", "ordinal"), ("gusts", "hold", "category"), ("run_id", "id", "linear"),
         ("tracking_error_deg", "output", "linear"), ("overshoot_pct", "output", "linear"), ("motor_temp_c", "output", "linear"),
         ("energy_wh", "output", "linear")]
CONDITIONS = [{"column": "tracking_error_deg", "op": "<=", "value": 4, "mode": "all"},
              {"column": "overshoot_pct", "op": "<=", "value": 12, "mode": "all"},
              {"column": "motor_temp_c", "op": "<=", "value": 85, "mode": "all"}]


def study() -> dict:
    """The study the example opens with: the goal, and Across a column on payload_kg (its view on screen)."""
    goal = {"column": "energy_wh", "direction": "min"}
    return {
        "kind": "signalviewer-sweep", "version": 1, "path": "payload_transfer.csv",
        "columns": [{"name": n, "role": r, "scale": sc} for n, r, sc in ROLES],
        "question": {"holdValues": {}, "goal": goal, "conditions": CONDITIONS, "derived": [], "outputAgg": "mean",
                     "objectives": [], "exclude": [], "active": 0, "combine": "and", "removed": [],
                     "goals": [{"name": "1", "conditions": CONDITIONS, "combine": "and", "optimize": [{**goal, "weight": 1}]}],
                     "across": {"column": "payload_kg", "top": 1, "robust": True}},
        "view": {"mode": "sets", "axes": ["kp", "kd", "filter_hz", "tracking_error_deg", "overshoot_pct", "motor_temp_c", "energy_wh", "#goal", "#rank"],
                 "colorBy": "#holds", "filters": {}, "reversed": {}, "scales": {}, "hideConstant": True, "hideFlat": False,
                 "rerun": [], "onlyMissing": False, "center": "across", "mapX": None, "mapY": None, "scatterX": None, "scatterY": None,
                 "left": "question", "step": "results", "follow": False, "scope": {"key": "", "steps": []}},
        "merged": [], "log": [], "iterations": [],
    }


def main(folder: str) -> None:
    out = folder
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, "payload_transfer.csv")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        make().to_csv(f, index=False, lineterminator="\n")
    with open(os.path.join(out, "payload_transfer.svsweep"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(study(), f, indent=1)
        f.write("\n")
    print(path)


if __name__ == "__main__":
    main(os.path.join(os.path.dirname(__file__), "..", "..", "..", "examples", "sweeps"))
