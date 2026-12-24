#!/usr/bin/env python3
"""INS-L4: a small bridge inspected by a multirotor in LOCAL METRES - synthetic data made here, of no real vehicle, site or study.

The bridge is the 3D model of the bridge-inspection example (make_bridge_inspection.write_bridge_obj), placed by the site file
at 0.4 of its size: 35 m long, its deck 8 m over the ground. The multirotor passes along both sides of the deck and under it,
between the piers. Under the deck it has no satellites: its navigation drifts there and closes when they return. It steers by
the position it believes, so its true place is off by that error. Three flights, each with its own drift: one clear of the
bridge, one nearer than the distance to keep, one into a pier.

    inspection_local/flight_1.csv  flight_2.csv  flight_3.csv      where it was, where it believed it was, where it was sent
    inspection_local/site.json                                     the bridge, the points, the origin of the metres, the camera
    inspection_local/bridge.obj

Nothing here is known to the app: any columns named so, beside any site file with an origin, are read the same way. No attitude
is recorded: where the camera pointed is not known, and the mission's report says what it assumed.

    python tools/make_inspection_local.py                          # writes examples/inspection_local/
"""
import json
import math
import os
from typing import Any, Dict, List, Tuple

import numpy as np

from . import REPO_EXAMPLES
from .make_bridge_inspection import write_bridge_obj

HEADER = "time,true_x,true_y,true_z,nav_x,nav_y,nav_z,target_x,target_y,target_z,satellites,nav_sigma"
ORIGIN = [32.6, 35.3, 55.0]                                            # the ground under the middle of the bridge
SCALE = 0.4                                                            # of the model's 88 m
DT = 0.05
# (east, north, up, m/s) - where it is sent, a leg from each to the next
PATH: List[Tuple[float, float, float, float]] = [
    (-19, -6, 1.0, 1), (-19, -5, 7.4, 1.2), (19, -5, 7.4, 1.6), (21, 0, 8.4, 1.6), (19, 5, 7.4, 1.6), (-12, 5, 7.4, 1.6), (-12, 5, 4, 1.2),
    (-12, -4.5, 4, 1.2), (-4, -4.5, 4, 1.2), (-4, 0, 5, 1.0), (4, 0, 5, 0.8), (4, 4.5, 4, 1.0), (12, 4.5, 4, 1.2), (12, -5, 4, 1.2), (12, -8, 1.0, 1.2)]
# seed, how fast the believed position drifts with no satellites (m/s) and to where (east, north, up)
RUNS = {"flight_1": (21, 0.03, (0.6, 0.7, -0.2)), "flight_2": (22, 0.19, (-0.9, 0.3, 0.25)), "flight_3": (23, 0.36, (-0.95, -0.1, 0.1))}


def path() -> np.ndarray:
    """the commanded point, one row per DT: along each leg, easing in and out of its corners"""
    out = [np.asarray(PATH[0][:3], dtype=float)[None, :]] * 40           # 2 s before it goes
    for a, b in zip(PATH, PATH[1:]):
        p, q = np.asarray(a[:3], dtype=float), np.asarray(b[:3], dtype=float)
        n = max(2, int(math.ceil(float(np.linalg.norm(q - p)) / b[3] / DT * 1.15)))
        s = np.arange(1, n + 1) / n
        s = 0.7 * s + 0.3 * s * s * (3 - 2 * s)
        out.append(p + s[:, None] * (q - p))
    return np.vstack(out)


def fly(seed: int, drift: float, to: Tuple[float, float, float]) -> np.ndarray:
    """time; true, navigation, target x / y / z; satellites; the navigation's own sigma"""
    r = np.random.default_rng(seed)
    target = path()
    t = np.arange(len(target)) * DT
    way = np.asarray(to) / np.linalg.norm(to)
    under = (np.abs(target[:, 0]) < 17) & (np.abs(target[:, 1]) < 2.5) & (target[:, 2] < 7)      # the deck over it
    lag, k = 1 - math.exp(-DT / 0.35), math.exp(-DT / 0.4)
    believed, err, noise = target[0].copy(), np.zeros(3), np.zeros(3)
    sigma, rows = 0.05, []
    for i in range(len(t)):
        believed = believed + lag * (target[i] - believed)               # it flies what it believes onto the path
        noise = k * noise + math.sqrt(1 - k * k) * 0.03 * r.normal(size=3)
        err = err + way * drift * DT if under[i] else err * math.exp(-DT / 1.5)
        sigma = sigma + 0.05 * DT if under[i] else 0.05 + (sigma - 0.05) * math.exp(-DT / 1.5)
        rows.append([t[i], *(believed - err - noise), *believed, *target[i], int(r.integers(0, 4) if under[i] else r.integers(11, 15)), sigma])
    return np.asarray(rows)


def site() -> Dict[str, Any]:
    points: List[Dict[str, Any]] = []
    for side, y, face in (("S", -1.6, 180), ("N", 1.6, 0)):
        points += [{"name": f"{side}{i + 1}", "east": x, "north": y, "up": 7.8, "facing": face} for i, x in enumerate((-14, -7, 0, 7, 14))]
    for n, x in ((1, -8), (2, 8)):
        points += [{"name": f"P{n}W", "east": x - 0.36, "north": 0, "up": 4, "facing": 270}, {"name": f"P{n}E", "east": x + 0.36, "north": 0, "up": 4, "facing": 90}]
    points += [{"name": f"U{i + 1}", "east": x, "north": 0, "up": 7.5} for i, x in enumerate((-3, 3))]
    return {"name": "A small bridge (synthetic)", "origin": ORIGIN, "vehicle": "drone",
            "models": [{"name": "Bridge", "file": "bridge.obj", "east": 0, "north": 0, "up": 0, "scale": SCALE}],
            "points": points, "sensor": {"range": 8, "fov": 70, "incidence": 70}, "limits": {"clearance": 1.5, "collision": 0.3, "coverage": 90}}


def main(out: str = os.path.join(REPO_EXAMPLES, "inspection_local")) -> None:
    os.makedirs(out, exist_ok=True)
    for name, how in RUNS.items():
        with open(os.path.join(out, f"{name}.csv"), "w", encoding="utf-8", newline="\n") as f:
            f.write(HEADER + "\n")
            for v in fly(*how):
                f.write("%.2f," % v[0] + ",".join("%.3f" % (round(x, 3) + 0.0) for x in v[1:10]) + ",%d,%.3f\n" % (v[10], v[11]))
    with open(os.path.join(out, "site.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(site(), f, indent=1)
        f.write("\n")
    write_bridge_obj(os.path.join(out, "bridge.obj"))


if __name__ == "__main__":
    main()
