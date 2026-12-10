"""Columns with a time column of their own, found by name (owner's request 2026-10-19: telemetry
exports - "the time column and the value column can be told apart by their names")."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.store import store  # noqa: E402
from svcore.csv_loader import CSVImportSettings, load_csv  # noqa: E402
from svcore.time_pairs import find_time_pairs  # noqa: E402

client = TestClient(app)


def test_naming_rules():
    assert find_time_pairs(["Time", "Speed", "Speed_time", "RPM", "time_RPM", "Alt [m]", "Alt_t [s]"], "Time") == \
        {"Speed": "Speed_time", "RPM": "time_RPM", "Alt [m]": "Alt_t [s]"}
    assert find_time_pairs(["time", "Speed", "time_1", "RPM", "time_2", "Alt"], "time") == {"RPM": "time_1", "Alt": "time_2", "Speed": "time"}
    assert find_time_pairs(["Time", "ATTITUDE.time_boot_ms", "ATTITUDE.roll", "ATTITUDE.pitch", "GPS.timestamp", "GPS.lat", "VFR.alt"], "Time") == \
        {"ATTITUDE.roll": "ATTITUDE.time_boot_ms", "ATTITUDE.pitch": "ATTITUDE.time_boot_ms", "GPS.lat": "GPS.timestamp"}
    assert find_time_pairs(["Time", "ATTITUDE_time_boot_ms", "ATTITUDE_roll"], "Time") == {"ATTITUDE_roll": "ATTITUDE_time_boot_ms"}
    # ordinary files are left alone - a data column called gps_time is not the time of gps_lat
    assert find_time_pairs(["Time", "gps_time", "gps_lat", "gps_lon"], "Time") == {}
    assert find_time_pairs(["Time", "Speed", "RPM", "Gear"], "Time") == {}


def _write(path, header, rows):
    with open(path, "w") as f:
        f.write(",".join(header) + "\n")
        for r in rows:
            f.write(",".join("" if v is None else repr(float(v)) for v in r) + "\n")
    return str(path)


def test_alternating_columns_of_different_lengths(tmp_path):
    # time,Speed (10 Hz, 50 rows) | time,RPM (2 Hz, 10 rows, starts later) - the shorter pair is padded
    rows = []
    for i in range(50):
        rpm = (2.0 + i * 0.5, 1000 + i) if i < 10 else (None, None)
        rows.append([i * 0.1, 10 + i, *rpm])
    p = _write(tmp_path / "pairs.csv", ["time", "Speed", "time", "RPM"], rows)
    run = load_csv(p, [p])
    assert set(run.signals) == {"Speed", "RPM"}                       # the time columns are not signals
    rpm = run.signals["RPM"]
    assert rpm.time is not None and len(rpm.time) == 10 and abs(rpm.time[0] - 2.0) < 1e-9 and rpm.data[3] == 1003
    assert len(run.signals["Speed"].data) == 50                       # no row of the longer pair lost
    assert run.load_report["timePairs"] >= 1 and run.load_report["droppedRows"] == 0


def test_own_time_next_to_a_main_time(tmp_path):
    rows = [[i, i * 2, (i * 0.5 if i < 6 else None), (i * 100 if i < 6 else None)] for i in range(12)]
    p = _write(tmp_path / "own.csv", ["Time", "Speed", "Volt_time", "Volt"], rows)
    run = load_csv(p, [p])
    assert run.signals["Speed"].time is None and len(run.signals["Speed"].data) == 12
    assert list(run.signals["Volt"].time) == [0, 0.5, 1, 1.5, 2, 2.5]
    off = load_csv(p, [p], CSVImportSettings(time_pairs=False))       # the import option turns it off
    assert "Volt_time" in off.signals and off.signals["Volt"].time is None


def test_message_time_columns(tmp_path):
    rows = [[i, 1000 + i * 20, 0.01 * i, 2000 + i * 200, 32.1 + i * 1e-5] for i in range(20)]
    p = _write(tmp_path / "msgs.csv", ["Time", "ATTITUDE.time_boot_ms", "ATTITUDE.roll", "GPS.time_boot_ms", "GPS.lat"], rows)
    run = load_csv(p, [p])
    assert run.signals["ATTITUDE.roll"].time[1] == 1020 and run.signals["GPS.lat"].time[1] == 2200
    assert "ATTITUDE.time_boot_ms" not in run.signals


def test_a_text_tlog_opens_as_a_table(tmp_path):
    rows = [[i * 0.2, i, (i * 0.5 if i < 5 else None), (i * 3 if i < 5 else None)] for i in range(10)]
    p = _write(tmp_path / "flight.tlog", ["Speed_time", "Speed", "Alt_time", "Alt"], rows)
    r = client.post("/api/files/open", json={"paths": [p]}).json()
    o = r["opened"][0]
    try:
        assert o and o.get("id"), r
        names = {s["name"] for s in o["signals"]}
        assert names == {"Speed", "Alt"}
        t, _ = store.signal(f"{o['id']}/Alt")
        assert len(t) == 5 and abs(t[-1] - 2.0) < 1e-9
    finally:
        client.delete(f"/api/runs/{o['id']}")


def test_mat_pairs_with_their_own_length(tmp_path):
    from scipy.io import savemat
    p = str(tmp_path / "m.mat")
    savemat(p, {"time": np.arange(100) * 0.01, "Speed": np.arange(100.0),
                "Volt_time": np.arange(7) * 1.0, "Volt": np.linspace(16, 15, 7)})
    from svcore.mat_loader import load_mat
    run, skipped = load_mat(p, "m.mat")
    assert "Volt" in run.signals and len(run.signals["Volt"].time) == 7 and "Volt" not in skipped
    assert "Volt_time" not in run.signals


def _sparse_file(tmp_path, name="sparse.csv"):
    # 10 Hz rows: Fast every row (a dropout of 1 s in the middle), Speed every 2nd row (5 Hz), Alt every 10th (1 Hz)
    rows = []
    for i in range(101):
        t = i / 10
        fast = None if 40 <= i < 50 else np.sin(t)
        rows.append([t, fast, float(i) if i % 2 == 0 else None, 100.0 + i if i % 10 == 0 else None])
    return _write(tmp_path / name, ["Time", "Fast", "Speed", "Alt"], rows)


def test_slower_signals_in_empty_cells_keep_their_own_samples(tmp_path):
    run = load_csv(_sparse_file(tmp_path), [])
    alt, speed, fast = run.signals["Alt"], run.signals["Speed"], run.signals["Fast"]
    assert alt.time is not None and len(alt.data) == 11 and np.isfinite(alt.data).all()
    assert np.allclose(alt.time, np.arange(11.0))
    assert speed.time is not None and len(speed.data) == 51 and np.allclose(np.diff(speed.time), 0.2)
    # a dropout of a dense signal stays a gap on the file's time
    assert fast.time is None and len(fast.data) == 101 and np.isnan(fast.data).sum() == 10
    assert run.load_report["sparseColumns"] == 2 and not run.load_report.get("timePairs")


def test_sparse_columns_can_be_turned_off(tmp_path):
    run = load_csv(_sparse_file(tmp_path, "off.csv"), [], settings=CSVImportSettings(sparse_columns=False))
    assert run.signals["Alt"].time is None and len(run.signals["Alt"].data) == 101
    assert "sparseColumns" not in run.load_report


def test_messages_on_their_own_rows(tmp_path):
    # each row holds one message (the time it was received): every column is sparse, each on its own times
    rows = [[0.0, 1.0, None], [0.013, None, 5.0], [0.1, 2.0, None], [0.17, None, 6.0], [0.2, 3.0, None], [0.31, None, 7.0], [0.3, 4.0, None]]
    run = load_csv(_write(tmp_path / "msgs.csv", ["Time", "A", "B"], rows), [])
    assert np.allclose(run.signals["A"].time, [0, 0.1, 0.2, 0.3]) and np.allclose(run.signals["B"].time, [0.013, 0.17, 0.31])
    assert np.allclose(run.signals["B"].data, [5, 6, 7])


def test_a_fast_signal_skipped_where_another_came_has_no_holes(tmp_path):
    # IMU every 0.02 s; a radio packet in between now and then (its row holds only the radio)
    rows = [[i * 0.02, float(i), None] for i in range(200)]
    rows += [[0.33 + k * 0.4, None, -60.0 - k] for k in range(9)]
    rows.sort(key=lambda r: r[0])
    run = load_csv(_write(tmp_path / "imu.csv", ["Time", "IMU", "RSSI"], rows), [])
    imu = run.signals["IMU"]
    assert imu.time is not None and len(imu.data) == 200 and not np.isnan(imu.data).any()
    assert len(run.signals["RSSI"].data) == 9


def test_a_dropout_of_a_slower_signal_stays_a_gap(tmp_path):
    # 1 Hz in a 10 Hz table, lost from 20 s to 30 s: no straight line over the 10 s
    rows = [[i / 10, float(i), (100.0 + i) if i % 10 == 0 and not 200 < i < 300 else None] for i in range(401)]
    run = load_csv(_write(tmp_path / "drop.csv", ["Time", "Fast", "Slow"], rows), [])
    slow = run.signals["Slow"]
    assert slow.time is not None and np.isnan(slow.data).sum() == 1
    k = int(np.flatnonzero(np.isnan(slow.data))[0])
    assert slow.time[k - 1] == pytest.approx(20) and slow.time[k + 1] == pytest.approx(30)


def test_a_missing_sample_on_its_own_grid_stays_missing(tmp_path):
    # 0, 1, _, 3: one missing value of a dense column - a NaN on the file's time, not a column taken apart
    f = tmp_path / "one.csv"
    f.write_bytes(b"time,A,B\n0,1,2\n1,1,\n2,1,2\n3,1,2\n")
    run = load_csv(str(f), [])
    assert run.signals["B"].time is None and np.isnan(run.signals["B"].data[1])
