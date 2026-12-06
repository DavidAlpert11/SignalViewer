"""TR9's example: a delivery drone's controller tuned for a planned mission - three working assumptions that may turn
out otherwise on the day.

What we choose - the PARAMETERS:                 kp, kd, filter_hz                  (4 x 3 x 2 = 24 sets)
What we assume when choosing - the ASSUMPTIONS:  payload_kg 1 / 2 / 3, wind_mps 0 / 6 / 12, air_temp_c 0 / 20 / 40
What we never know ahead - a SCENARIO:           gusts none / strong (a set must hold in both)
What we measure - the OUTPUTS:                   tracking_error_deg, overshoot_pct, motor_temp_c, energy_wh

1,296 runs. The study (mission_assumptions.svsweep): tracking_error_deg <= 4, overshoot_pct <= 12, motor_temp_c <= 85
in every scenario, then the least energy_wh; the three columns are working assumptions (the Columns step), so Results
▸ Across studies their combinations - 26 of 27: a 3 kg delivery in a 12 m/s wind on a 40 °C day is left out (not
flown). What it shows: a tuning chosen for the planned mission is run at every other combination; *Each working
assumption alone wrong* says which assumption costs most when it is wrong - the payload (the tracking error and the
overshoot), the air temperature (the motor temperature, on a hot day), the wind least.
"""
import itertools
import json
import os

import numpy as np
import pandas as pd

GUST = {"none": 0.0, "strong": 1.0}
NAME = "mission_assumptions"


def make() -> pd.DataFrame:
    rng = np.random.default_rng(97)
    rows = []
    run = 1
    for payload, wind, air, kp, kd, fhz, gust in itertools.product((1, 2, 3), (0, 6, 12), (0, 20, 40), (0.8, 1.1, 1.4, 1.7),
                                                                   (0.05, 0.12, 0.2), (20, 60), GUST):
        load = 0.08 * wind + 0.9 * GUST[gust]                                   # how hard the air is
        err = 1.0 + (0.45 * payload + load) * (1.25 / kp) ** 1.6 * 0.8 * (1 + 0.02 * max(0, 20 - air)) + 6 * abs(kd - 0.12) + 0.01 * abs(fhz - 40)
        over = 2 + 40 * max(0.0, kp - 0.5 - 0.3 * payload) / (1 + 8 * kd) + 1.6 * load + 0.04 * max(0, 40 - fhz) + 14 * max(0.0, kd - 0.15)
        temp = 24 + 0.5 * air + 5.5 * payload + 3.4 * kp * payload + 20 * kd + 2.2 * load + 0.05 * fhz
        energy = 30 + 11 * payload + 0.5 * wind + 4 * kp + 9 * kd + 2.5 * GUST[gust] + 0.02 * fhz + 0.12 * abs(air - 20)
        rows.append({"payload_kg": payload, "wind_mps": wind, "air_temp_c": air, "kp": kp, "kd": kd, "filter_hz": fhz,
                     "gusts": gust, "run_id": run,
                     "tracking_error_deg": round(err + rng.normal(0, 0.05), 3),
                     "overshoot_pct": round(over + rng.normal(0, 0.15), 2),
                     "motor_temp_c": round(temp + rng.normal(0, 0.3), 1),
                     "energy_wh": round(energy + rng.normal(0, 0.1), 2)})
        run += 1
    return pd.DataFrame(rows)


ASSUME = ["payload_kg", "wind_mps", "air_temp_c"]
ROLES = [("payload_kg", "hold", "ordinal"), ("wind_mps", "hold", "ordinal"), ("air_temp_c", "hold", "ordinal"),
         ("kp", "param", "linear"), ("kd", "param", "linear"), ("filter_hz", "param", "ordinal"),
         ("gusts", "hold", "category"), ("run_id", "id", "linear"),
         ("tracking_error_deg", "output", "linear"), ("overshoot_pct", "output", "linear"), ("motor_temp_c", "output", "linear"),
         ("energy_wh", "output", "linear")]
CONDITIONS = [{"column": "tracking_error_deg", "op": "<=", "value": 4, "mode": "all"},
              {"column": "overshoot_pct", "op": "<=", "value": 12, "mode": "all"},
              {"column": "motor_temp_c", "op": "<=", "value": 85, "mode": "all"}]


def study() -> dict:
    """The study the example opens with: the goal, the three working assumptions, Across with one combination left
    out and a set chosen for the planned mission (2 kg, 6 m/s, 20 °C) and for the heaviest (3 kg, 12 m/s, 20 °C)."""
    goal = {"column": "energy_wh", "direction": "min"}
    return {
        "kind": "signalviewer-sweep", "version": 1, "path": f"{NAME}.csv",
        "columns": [{"name": n, "role": r, "scale": sc} for n, r, sc in ROLES],
        "question": {"holdValues": {}, "goal": goal, "conditions": CONDITIONS, "derived": [], "outputAgg": "mean",
                     "objectives": [], "exclude": [], "active": 0, "combine": "and", "removed": [],
                     "goals": [{"name": "1", "conditions": CONDITIONS, "combine": "and", "optimize": [{**goal, "weight": 1}]}],
                     "assume": ASSUME,
                     "across": {"column": ASSUME[0], "columns": ASSUME, "pairing": "all", "drop": [[3, 12, 40]],
                                "anchors": ["2 / 6 / 20", "3 / 12 / 20"], "top": 1, "robust": True,
                                # the owner, 2026-12-06: the values from the most likely to the least
                                "order": {"payload_kg": [2, 1, 3], "wind_mps": [6, 0, 12], "air_temp_c": [20, 0, 40]}}},
        "view": {"mode": "sets", "axes": ["kp", "kd", "filter_hz", "tracking_error_deg", "overshoot_pct", "motor_temp_c", "energy_wh", "#goal", "#rank"],
                 "colorBy": "#holds", "filters": {}, "reversed": {}, "scales": {}, "hideConstant": True, "hideFlat": False,
                 "rerun": [], "onlyMissing": False, "center": "across", "mapX": None, "mapY": None, "scatterX": None, "scatterY": None,
                 "left": "question", "step": "results", "follow": False, "scope": {"key": "", "steps": []}},
        "merged": [], "log": [], "iterations": [],
    }


def main(folder: str) -> None:
    out = folder
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, f"{NAME}.csv")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        make().to_csv(f, index=False, lineterminator="\n")
    with open(os.path.join(out, f"{NAME}.svsweep"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(study(), f, indent=1)
        f.write("\n")
    print(path)


if __name__ == "__main__":
    main(os.path.join(os.path.dirname(__file__), "..", "..", "..", "examples", "sweeps"))
