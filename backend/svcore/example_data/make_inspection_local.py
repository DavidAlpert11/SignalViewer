#!/usr/bin/env python3
"""INS-L4: an inspection simulator's runs in LOCAL METRES - synthetic data made here, of no real vehicle, site or study.

Ten boxes in a row with a metre between them, and 27 points on a wall behind them. A vehicle goes along the row, swinging
between y = -2 and y = 0, at three heights. Near the row (|y| < 1) it has no satellites: its position error grows there and
closes when they return. It steers by the position it believes, so its true place is off by that error. Three runs, each with
its own drift.

    inspection_local/location_error_run1.csv  run2  run3      the exact header of such a simulator, a row per 0.01 s
    inspection_local/site.json                                the boxes, the points, the origin of the metres, the camera

The recordings hold no attitude: where the camera pointed is not known, and the mission's report says what it assumed.

    python tools/make_inspection_local.py                     # writes examples/inspection_local/
"""
import json
import os

import numpy as np

from . import REPO_EXAMPLES

HEADER = ("time_s,gnss_available,true_x,true_y,true_z,nav_x,nav_y,nav_z,target_x,target_y,target_z,"
          "err_x,err_y,err_z,location_error_m,ekf_sigma_x")
ORIGIN = [32.5200, 35.0200, 99.5]
DT, SPAN = 0.01, 36.0
RUNS = {"run1": (11, 0.10), "run2": (12, 0.32), "run3": (13, 1.75)}      # name: (seed, how fast the position drifts with no satellites, m/s)


def run(seed: int, drift: float) -> np.ndarray:
    r = np.random.default_rng(seed)
    t = np.round(np.arange(0.0, SPAN, DT), 2)
    leg = np.minimum((t // 12).astype(int), 2)                            # three passes along the row, one per height
    along = (t % 12) / 12
    tx = np.where(leg % 2 == 0, -15 + 30 * along, 15 - 30 * along)
    ty = -1.0 - np.cos(2 * np.pi * t / 6.0)                               # -2 .. 0
    tz = np.array([-3.0, 0.0, 3.0])[leg]
    k = np.exp(-DT / 0.25)
    z = np.empty(t.size)                                                   # it climbs to the next height, it does not jump
    z[0] = tz[0]
    for i in range(1, t.size):
        z[i] = z[i - 1] + np.clip(tz[i] - z[i - 1], -3 * DT, 3 * DT)
    dark = np.abs(ty) < 1
    way = r.normal(0, 1, 3) * np.array([0.7, 0.0, 0.4])
    way[1] = -1.0                                                          # believed farther from the row than it is
    way /= np.linalg.norm(way)
    err = np.zeros((t.size, 3))
    sigma = np.zeros(t.size)
    sigma[0] = 0.05
    e, noise = np.zeros(3), np.zeros(3)
    for i in range(1, t.size):
        noise = k * noise + np.sqrt(1 - k * k) * 0.03 * r.normal(size=3)
        e = e + way * drift * DT * (1 + 0.2 * r.normal()) if dark[i] else e * np.exp(-DT / 0.4)
        err[i] = e + noise
        sigma[i] = sigma[i - 1] + 0.12 * DT if dark[i] else 0.05 + (sigma[i - 1] - 0.05) * np.exp(-DT / 0.4)
    target = np.c_[tx, ty, z]
    nav = target + 0.02 * np.c_[np.sin(t * 1.7), np.sin(t * 2.3), np.cos(t * 1.9)]
    true = nav - err
    return np.c_[t, (~dark).astype(int), true, nav, target, nav - true, np.linalg.norm(nav - true, axis=1), sigma]


def site() -> dict:
    boxes = [{"name": f"Box {k + 1}", "xy": [[-14.5 + 3 * k, 2], [-12.5 + 3 * k, 2], [-12.5 + 3 * k, 3], [-14.5 + 3 * k, 3]], "base": -5, "top": 5} for k in range(10)]
    points = [{"name": f"P{3 * i + j + 1:02d}", "east": -12 + 3 * i, "north": 4, "up": z, "facing": 180} for i in range(9) for j, z in enumerate((-3, 0, 3))]
    return {"name": "Ten boxes in a row (synthetic)", "origin": ORIGIN, "structures": boxes, "points": points,
            "sensor": {"range": 10, "fov": 70, "incidence": 70}, "limits": {"clearance": 1.5, "collision": 0.3, "coverage": 90}}


def main(out: str = os.path.join(REPO_EXAMPLES, "inspection_local")) -> None:
    os.makedirs(out, exist_ok=True)
    for name, (seed, drift) in RUNS.items():
        rows = run(seed, drift)
        with open(os.path.join(out, f"location_error_{name}.csv"), "w", encoding="utf-8", newline="\n") as f:
            f.write(HEADER + "\n")
            for v in rows:
                f.write("%.2f,%d," % (v[0], v[1]) + ",".join("%.3f" % (x + 0.0) for x in v[2:]) + "\n")
    with open(os.path.join(out, "site.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(site(), f, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()
