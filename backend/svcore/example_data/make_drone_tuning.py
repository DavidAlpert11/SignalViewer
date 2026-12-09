"""The Sweeps example "which settings hold": tuning a drone's roll controller (examples/sweeps/drone_tuning.*).

What we choose - the PARAMETERS:      kp_roll, ki_roll, filter_hz
What we don't choose - the SCENARIOS: scenario_wind_mps, scenario_payload_kg, scenario_gusts
   (a controller is good only if it is good in every scenario)
What we measure - the OUTPUTS:        roll_error_deg, settle_time_s, overshoot_pct, energy_wh, crashed

45 parameter sets x 18 scenarios = 810 runs, one row each, columns mixed the way run envelopes write them (scenario and
parameter columns first, outputs last), plus a run id and a constant column. The study (drone_tuning.svsweep) asks for
roll_error_deg <= 5 and overshoot_pct <= 15 and kp_roll <= 0.25 in every scenario, then the least energy_wh: 12 of the
45 sets hold, the best at 47.86 Wh; it opens on Results. Two runs went wrong quietly (energy far off) for Data health.
drone_tuning_refine.csv is a second sweep, finer where the first looked good (the Merge example).

The recipe is also a script of its own beside the data (examples/sweeps/make_drone.py, standalone: pandas and numpy
only) - a test keeps the two writing the same table.
"""
import itertools
import json
import os

import numpy as np
import pandas as pd

GUST = {"none": 0.0, "mild": 0.45, "strong": 1.0}


def make(refine: bool = False) -> pd.DataFrame:
    rng = np.random.default_rng(11 if refine else 7)
    kps = [0.18, 0.20, 0.22, 0.24, 0.26] if refine else [0.10, 0.15, 0.20, 0.25, 0.30]
    kis = [0.015, 0.02, 0.03] if refine else [0.01, 0.02, 0.04]
    filt = [15, 20, 30] if refine else [10, 20, 40]
    rows = []
    run = 5000 if refine else 1
    for wind, kp, payload, ki, gust, fhz in itertools.product((0, 5, 10), kps, (0.5, 1.5), kis, GUST, filt):
        load = 0.06 * wind + 0.35 * payload + 1.4 * GUST[gust]                     # how hard the scenario is
        err = 1.2 + load * (0.9 + 9 * max(0.0, 0.22 - kp)) + 25 * abs(ki - 0.02) + 0.02 * abs(fhz - 20)
        over = 4 + 90 * max(0.0, kp - 0.21) + 180 * max(0.0, ki - 0.02) + 2.2 * load + 0.08 * max(0, 20 - fhz) * 4
        settle = 0.6 + 0.09 / kp + 6 * ki + 0.25 * load + (8 / fhz)
        energy = 18 + 9 * payload + 0.6 * wind + 30 * kp + 4 * GUST[gust] + 0.05 * fhz
        crashed = int(err + rng.normal(0, 0.4) > 6.8)
        rows.append({
            "scenario_wind_mps": wind, "kp_roll": kp, "scenario_payload_kg": payload, "ki_roll": ki, "scenario_gusts": gust, "filter_hz": fhz,
            "run_id": run, "sim_version": "5.1.0" if refine else "5.0.3",
            "roll_error_deg": round(err + rng.normal(0, 0.15), 3), "settle_time_s": round(settle + rng.normal(0, 0.03), 3),
            "overshoot_pct": round(over + rng.normal(0, 0.5), 2), "energy_wh": round(energy + rng.normal(0, 0.3), 2),
            "crashed": crashed,
        })
        run += 1
    df = pd.DataFrame(rows)
    if not refine:
        odd = rng.choice(len(df), 2, replace=False)                                # two runs that broke quietly
        df.loc[odd, "energy_wh"] = df.loc[odd, "energy_wh"] * 3.1
    return df


CONDITIONS = [{"column": "roll_error_deg", "op": "<=", "value": 5, "mode": "all"},
              {"column": "overshoot_pct", "op": "<=", "value": 15, "mode": "all"},
              {"column": "kp_roll", "op": "<=", "value": 0.25, "mode": "all"}]
ROLES = [("scenario_wind_mps", "hold", "ordinal"), ("kp_roll", "param", "linear"), ("scenario_payload_kg", "hold", "linear"),
         ("ki_roll", "param", "linear"), ("scenario_gusts", "hold", "category"), ("filter_hz", "param", "ordinal"),
         ("run_id", "id", "linear"), ("sim_version", "ignore", "category"), ("roll_error_deg", "output", "linear"),
         ("settle_time_s", "output", "linear"), ("overshoot_pct", "output", "linear"), ("energy_wh", "output", "linear"),
         ("crashed", "output", "ordinal")]


def study() -> dict:
    """The study the example opens with (saved by the app, 2026-11-13): the goal, and Results with the sets that hold
    drawn as parallel lines. Its journal and iteration are the ones the app wrote then, with their stamps."""
    goal = {"column": "energy_wh", "direction": "min"}
    text = "roll_error_deg <= 5 & overshoot_pct <= 15 & kp_roll <= 0.25 \u00b7 \u2193energy_wh"
    return {
        "kind": "signalviewer-sweep", "version": 1, "path": "drone_tuning.csv",
        "columns": [{"name": n, "role": r, "scale": sc} for n, r, sc in ROLES],
        "question": {"holdValues": {}, "goal": goal, "conditions": CONDITIONS, "derived": [], "outputAgg": "mean", "objectives": [],
                     "exclude": [], "goals": [{"name": "1", "conditions": CONDITIONS, "combine": "and", "optimize": [{**goal, "weight": 1}]}],
                     "active": 0, "combine": "and", "removed": [], "rankBy": None},
        "view": {"mode": "sets", "axes": ["kp_roll", "ki_roll", "filter_hz", "roll_error_deg", "settle_time_s", "overshoot_pct", "energy_wh",
                                          "crashed", "#goal", "#rank"],
                 "colorBy": "#holds", "filters": {}, "reversed": {}, "scales": {}, "hideConstant": True, "hideFlat": False,
                 "rerun": [], "onlyMissing": False, "center": "lines", "mapX": None, "mapY": None, "scatterX": None, "scatterY": None,
                 "left": "question", "step": "results", "follow": False, "scope": {"key": "", "steps": []}},
        "merged": [],
        "log": [{"at": "2026-11-13T09:24:01.323Z", "kind": "goal", "args": {"key": "goal:0", "name": "1", "goal": 1, "text": text}}],
        "iterations": [{"n": 1, "label": "drone_tuning.csv", "at": "2026-11-13T09:24:02.465Z", "sets": 45, "holding": 12,
                        "best": float(np.float32(47.86))}],
        "tables": [{"name": "drone_tuning.csv", "recipe": {"path": "drone_tuning.csv"}}],
        "use": 0,
    }


def main(folder: str) -> None:
    os.makedirs(folder, exist_ok=True)
    for refine, name in ((False, "drone_tuning.csv"), (True, "drone_tuning_refine.csv")):
        with open(os.path.join(folder, name), "w", encoding="utf-8", newline="\n") as f:
            make(refine).to_csv(f, index=False, lineterminator="\n")
    with open(os.path.join(folder, "drone_tuning.svsweep"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(study(), f, indent=1)                       # (the app saves it without a last newline)
