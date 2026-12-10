"""One recorder, signals at different rates, written three ways (owner, 2026-12-10: "which file should a recorder
write when every signal has its own rate?").

    recorder.h5               recommended: a group per source, each with its own `time` and its signals
    recorder_own_time.csv     recommended for a text file: each group's own time column (IMU.time, GPS.time ...),
                              its columns as long as its samples (the shorter ones end in empty cells)
    recorder_empty_cells.csv  supported: one Time column (every moment something came), each row holding only the
                              signals that came then - the rest empty

The same samples in all three: IMU 50 Hz, barometer 10 Hz, GPS 5 Hz, and the radio's signal strength whenever a
packet arrived (irregular). Opened in the app, the three give the same signals on the same times.
"""
import csv
import os
import sys

import numpy as np

DURATION = 60.0


def samples():
    """{group: (time, {name: values})} - deterministic."""
    rng = np.random.default_rng(12)
    imu_t = np.round(np.arange(0, DURATION, 1 / 50), 3)
    baro_t = np.round(np.arange(0, DURATION, 1 / 10), 3)
    gps_t = np.round(np.arange(0, DURATION, 1 / 5), 3)
    radio_t = np.round(np.cumsum(rng.uniform(0.15, 0.9, 200)), 3)
    radio_t = radio_t[radio_t < DURATION]
    climb = lambda t: 40 * (1 - np.cos(np.pi * np.clip(t / 30, 0, 1))) / 2 + 2 * np.sin(t / 7)      # noqa: E731
    return {
        "IMU": (imu_t, {"ax": np.round(0.3 * np.sin(2 * np.pi * 0.4 * imu_t) + rng.normal(0, 0.05, len(imu_t)), 4),
                        "gyro_z": np.round(0.2 * np.sin(2 * np.pi * imu_t / 20) + rng.normal(0, 0.01, len(imu_t)), 4)}),
        "BARO": (baro_t, {"alt": np.round(climb(baro_t) + rng.normal(0, 0.3, len(baro_t)), 2)}),
        "GPS": (gps_t, {"lat": np.round(32.7775 + 0.002 * np.sin(2 * np.pi * gps_t / 60), 7),
                        "lon": np.round(35.0215 + 0.002 * (1 - np.cos(2 * np.pi * gps_t / 60)), 7),
                        "speed": np.round(2 * np.pi * 220 / 60 + rng.normal(0, 0.2, len(gps_t)), 2)}),
        "RADIO": (radio_t, {"rssi": np.round(-60 - 15 * radio_t / DURATION + rng.normal(0, 2, len(radio_t)), 1)}),
    }


def _cell(v) -> str:
    return "" if v is None else repr(float(v))


def write_own_time(path: str, data) -> None:
    header, cols = [], []
    for g, (t, sig) in data.items():
        header.append(f"{g}.time")
        cols.append(t)
        for n, y in sig.items():
            header.append(f"{g}.{n}")
            cols.append(y)
    rows = max(len(c) for c in cols)
    with open(path, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        for i in range(rows):
            w.writerow([_cell(c[i]) if i < len(c) else "" for c in cols])


def write_empty_cells(path: str, data) -> None:
    names = [f"{g}.{n}" for g, (_t, sig) in data.items() for n in sig]
    rows: dict = {}
    for g, (t, sig) in data.items():
        for i, ti in enumerate(t):
            r = rows.setdefault(float(ti), {})
            for n, y in sig.items():
                r[f"{g}.{n}"] = y[i]
    with open(path, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["Time"] + names)
        for ti in sorted(rows):
            w.writerow([repr(ti)] + [_cell(rows[ti].get(n)) for n in names])


def write_h5(path: str, data) -> None:
    import h5py
    with h5py.File(path, "w", track_order=True) as f:
        for g, (t, sig) in data.items():
            grp = f.create_group(g, track_order=True)
            grp.create_dataset("time", data=t)
            for n, y in sig.items():
                grp.create_dataset(n, data=y)


def main(out: str) -> None:
    os.makedirs(out, exist_ok=True)
    data = samples()
    write_h5(os.path.join(out, "recorder.h5"), data)
    write_own_time(os.path.join(out, "recorder_own_time.csv"), data)
    write_empty_cells(os.path.join(out, "recorder_empty_cells.csv"), data)
    print(f"Wrote recorder.h5, recorder_own_time.csv, recorder_empty_cells.csv to {out}")


if __name__ == "__main__":
    from svcore.example_data import REPO_EXAMPLES
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO_EXAMPLES, "multirate"))
