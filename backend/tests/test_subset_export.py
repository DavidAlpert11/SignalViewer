"""E1: Export recording… - a part of a recording as a new file that opens again with the same values."""
import json
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.store import store  # noqa: E402
from svcore.subset import Column, SubsetError, build  # noqa: E402

client = TestClient(app)


@pytest.fixture
def run(tmp_path):
    t = np.arange(4000) / 400.0                         # 10 s at 400 Hz
    mode = (t >= 4).astype(int) + (t >= 7).astype(int)  # 0, 1, 2 - a state
    p = tmp_path / "rec.csv"
    with open(p, "w", encoding="utf-8") as f:
        f.write("Time,Speed,Mode\n")
        for ti, m in zip(t, mode):
            f.write(f"{ti:.4f},{3 * ti:.6f},{m}\n")
    r = client.post("/api/files/open", json={"paths": [str(p)]}).json()["opened"][0]
    yield {s["name"]: s["id"] for s in r["signals"]}, r
    for rid in list(store.order):
        store.remove(rid)


def _reopen(path):
    r = client.post("/api/files/open", json={"paths": [path]}).json()
    assert not r["errors"], r["errors"]
    got = r["opened"][0]
    out = {}
    for s in got["signals"]:
        t, y = store.signal(s["id"])
        out[s["name"]] = (np.asarray(t), np.asarray(y))
    return out


@pytest.mark.parametrize("ext", [".csv", ".parquet", ".mat", ".h5"])
def test_round_trip_each_format(run, tmp_path, ext):
    ids, rec = run
    body = {"path": str(tmp_path / f"part{ext}"), "source": rec["path"], "t0": 2, "t1": 5, "rate": 50,
            "signals": [{"id": ids["Speed"], "label": "Speed", "unit": "m/s"}, {"id": ids["Mode"], "label": "Mode"}]}
    e = client.post("/api/export/recording", json=body)
    assert e.status_code == 200, e.text
    assert e.json()["rows"] == 151                      # 2..5 s at 50 Hz
    back = _reopen(e.json()["path"])
    speed = next(v for k, v in back.items() if k.startswith("Speed"))
    t, y = speed
    assert len(t) == 151 and t[0] == pytest.approx(2) and t[-1] == pytest.approx(5)
    assert np.allclose(y, 3 * t, atol=1e-3)            # linear: a straight line stays straight
    m = back["Mode"][1]
    assert set(np.unique(m)) <= {0.0, 1.0}             # held: never between two states
    side = json.loads(open(os.path.splitext(e.json()["path"])[0] + ".export.json", encoding="utf-8").read())
    assert side["rate"] == 50 and side["source"] == rec["path"] and side["signals"][0]["unit"] == "m/s"


def test_only_where_a_condition_holds(run, tmp_path):
    ids, _ = run
    e = client.post("/api/export/recording", json={"path": str(tmp_path / "w.csv"), "where": "Mode == 1", "margin": 0,
                                                   "signals": [{"id": ids["Speed"], "label": "Speed"}]}).json()
    lines = open(e["path"], encoding="utf-8-sig").read().splitlines()
    assert lines[0] == "Time,Speed,Segment"
    t = np.array([float(x.split(",")[0]) for x in lines[1:]])
    assert t.min() == pytest.approx(4, abs=0.01) and t.max() == pytest.approx(7, abs=0.01)
    bad = client.post("/api/export/recording", json={"path": str(tmp_path / "x.csv"), "where": "Nope > 1",
                                                     "signals": [{"id": ids["Speed"]}]})
    assert bad.status_code == 400 and "Nope" in bad.json()["detail"]


def test_as_recorded_keeps_the_samples_and_time_from_zero(run, tmp_path):
    ids, _ = run
    e = client.post("/api/export/recording", json={"path": str(tmp_path / "a.parquet"), "t0": 1, "t1": 2, "fromZero": True,
                                                   "signals": [{"id": ids["Speed"]}]}).json()
    assert e["rows"] == 401
    t, y = next(iter(_reopen(e["path"]).values()))
    assert t[0] == pytest.approx(0) and y[0] == pytest.approx(3.0)


def test_anti_alias_when_the_rate_goes_down():
    t = np.arange(0, 10, 0.0025)
    slow = np.sin(2 * np.pi * 0.5 * t)
    y = slow + np.sin(2 * np.pi * 97 * t)              # 97 Hz folds onto 3 Hz at 10 Hz without a filter
    for aa, worst in ((True, 0.01), (False, 0.5)):
        s = build([Column("a", t, y)], timing="rate", rate=10, antialias=aa)
        err = np.abs(s.cols["a"] - np.sin(2 * np.pi * 0.5 * s.t))[5:-5]
        assert (err.max() < worst) if aa else (err.max() > worst)


def test_mistakes_are_said():
    t = np.arange(10.0)
    with pytest.raises(SubsetError):
        build([], timing="rate", rate=10)
    with pytest.raises(SubsetError):
        build([Column("a", t, t)], timing="rate", rate=0)
    with pytest.raises(SubsetError, match="rows"):
        build([Column("a", t, t)], timing="rate", rate=1e9)


def test_mat_names_valid_and_unique():
    """One MATLAB-name maker (the export and the Python package's Comparison.to_mat)."""
    from svcore.subset import mat_name
    taken = set()
    names = [mat_name(n, taken) for n in ("ATT.Roll [deg]", "ATT Roll deg", "1st", "", "x" * 80)]
    assert names[:4] == ["ATT_Roll_deg", "ATT_Roll_deg_2", "s_1st", "signal"]
    assert len(names[4]) <= 60 and len(set(names)) == 5


def test_an_angle_is_resampled_the_short_way_round():
    """W9: a heading through north (350 -> 10 deg) at 2.5 Hz put on 25 Hz never passes through 180, and keeps 0..360."""
    t = np.arange(0, 10, 0.4)
    hdg = np.mod(340 + 5 * t, 360.0)
    s = build([Column("GPS.GCrs [deg]", t, hdg), Column("ctrl.out", t, t)], timing="rate", rate=25)
    y = s.cols["GPS.GCrs [deg]"]
    assert y.min() >= 0 and y.max() < 360
    assert np.abs((np.diff(y) + 180) % 360 - 180).max() < 1          # no step through the wrap
    signed = build([Column("ATT.Yaw [deg]", t, hdg - 180)], timing="rate", rate=25).cols["ATT.Yaw [deg]"]
    assert signed.min() >= -180 and signed.max() <= 180


@pytest.mark.parametrize("ext", [".csv", ".parquet", ".mat", ".h5"])
def test_a_recording_exported_and_read_again_is_the_same(tmp_path, ext):
    """W9: export, read back, compare with the original by Where they parted - nothing parts; the same names (units
    in them: "[km/h]" is not "[km_h]"), the same state texts. As recorded and on a time base."""
    import contextlib
    from app.store import Store
    from svcore.investigate_runs import PartedRequest, where_parted
    from signalviewer.cli import main
    src = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "run_012.csv")
    for rate in ([], ["--rate", "50"]):
        out = str(tmp_path / f"copy{len(rate)}{ext}")
        assert main(["export", src, "--out", out, *rate]) == 0
        st = Store()
        with contextlib.redirect_stdout(sys.stderr):
            a, b = st.open_file(src).id, st.open_file(out).id
        sa, sb = st._source().signals(a), st._source().signals(b)
        assert set(sa) == set(sb), (sorted(sa), sorted(sb))
        assert sb["DriveMode"] and set(sb["DriveMode"].values()) == set(sa["DriveMode"].values())
        res = where_parted(st._source(), PartedRequest(runsA=[a], runsB=[b]))
        assert not res["ranked"] and not res["onlyA"] and not res["onlyB"] and not res.get("pairedAs")


def test_a_state_with_a_code_without_text_is_said_in_a_csv(tmp_path, capsys):
    from svcore.subset import Subset, write
    t = np.arange(5.0)
    sub = Subset(t, {"mode": np.array([0, 1, 2, 1, 0.0])}, labels={"mode": {0: "IDLE", 1: "RUN"}})
    write(str(tmp_path / "m.csv"), sub, sidecar=False)
    assert sub.info["statesAsCodes"] == ["mode"]
    write(str(tmp_path / "m.parquet"), sub, sidecar=False)          # the others keep codes and texts
    back = _reopen(str(tmp_path / "m.parquet"))
    assert list(back["mode"][1]) == [0, 1, 2, 1, 0]
    assert store.labels(next(i for i in store.order if store.runs[i].name == "m.parquet") + "/mode") == {0: "IDLE", 1: "RUN"}


def test_files_exported_before_still_open(tmp_path):
    """Backward compatibility: an .h5 / .mat without the kept names opens as it always did."""
    import h5py
    from scipy.io import savemat
    with h5py.File(tmp_path / "old.h5", "w") as f:
        f.create_dataset("Time", data=np.arange(5.0))
        f.create_dataset("Speed [m_s]", data=np.arange(5.0) * 2)
    savemat(str(tmp_path / "old.mat"), {"Time": np.arange(5.0), "Speed_m_s": np.arange(5.0)})
    assert "Speed [m_s]" in _reopen(str(tmp_path / "old.h5"))
    assert "Speed_m_s" in _reopen(str(tmp_path / "old.mat"))


@pytest.mark.parametrize("ext,rate", [(".csv", ["--rate", "25"]), (".h5", [])])
def test_a_log_with_sparse_text_messages_exported_and_read_again_is_the_same(tmp_path, ext, rate):
    """copter_flight.bin against its own export: MSG.Message (texts, a few start messages at ONE time stamp in the log,
    held at 25 Hz in the export) 'parted at 0.412 s' with a largest difference of 0 - the two-rates rule read the five
    samples at one moment as five moments. A run holds the last of several samples at one time (`divergence._samples`)."""
    import contextlib
    from app.store import Store
    from svcore.investigate_runs import PartedRequest, where_parted
    from signalviewer.cli import main
    src = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "copter_flight.bin")
    out = str(tmp_path / f"c{ext}")
    with contextlib.redirect_stdout(sys.stderr):
        assert main(["export", src, "--out", out, *rate]) == 0
        st = Store()
        a, b = st.open_file(src).id, st.open_file(out).id
    res = where_parted(st._source(), PartedRequest(runsA=[a], runsB=[b]))
    assert not res["ranked"], [(x["name"], x["t"]) for x in res["ranked"]]


def test_the_anti_alias_average_never_overshoots_a_step():
    """N-W2: a command 20 -> 150 at 100 Hz put on 3.7 Hz - every value written lies within what the recording held
    around it (a sharp low-pass wrote 15.95 and 157.82)."""
    t = np.arange(0, 20, 0.01)
    y = np.where(t < 7.3, 20.0, 150.0) + np.where((t > 12) & (t < 12.4), 30.0, 0.0)
    s = build([Column("ctrl.alt_cmd", t, y)], timing="rate", rate=3.7)
    out, half = s.cols["ctrl.alt_cmd"], 4 * 0.39 / 3.7 + 1 / 3.7      # the average's reach and one new sample
    for ti, v in zip(s.t, out):
        near = y[(t >= ti - half) & (t <= ti + half)]
        assert near.min() - 1e-9 <= v <= near.max() + 1e-9


def test_the_anti_alias_average_keeps_what_the_new_rate_can_hold():
    t = np.arange(0, 60, 0.001)                         # 1 kHz put on 10 Hz
    for f, lo, hi in ((0.5, 0.99, 1.0), (1.0, 0.96, 1.0), (9.7, 0.0, 0.1)):
        s = build([Column("x", t, np.sin(2 * np.pi * f * t))], timing="rate", rate=10)
        # amplitude of the written wave at its own frequency (9.7 Hz folds onto 0.3 Hz at 10 Hz)
        seen = abs(f - 10 * round(f / 10))
        y = s.cols["x"][20:-20]
        tt = s.t[20:-20]
        amp = 2 * abs(np.mean(y * np.exp(-2j * np.pi * seen * tt)))
        assert lo <= amp <= hi, (f, amp)


def test_a_csv_gives_back_the_same_numbers(tmp_path):
    """Ten digits were written: a clock that is the date in seconds had the same time on every row, and a counter of microseconds lost its end."""
    from svcore.subset import CSV_ROWS, Subset, write
    n = CSV_ROWS + 5                                           # (more than one block)
    t = 1767139200 + np.arange(n) * 0.005
    cols = {"us": 1767139200123456.0 + np.arange(n), "x": np.random.default_rng(1).normal(size=n) * 1e-7, "far": 6378137.123456789 + np.arange(n) / 7, "whole": np.arange(n) * 1.0}
    write(str(tmp_path / "s.csv"), Subset(t, cols), sidecar=False)
    text = (tmp_path / "s.csv").read_text(encoding="utf-8-sig").splitlines()
    back = np.loadtxt(text[1:], delimiter=",")
    assert len(back) == n
    for i, y in enumerate([t, *cols.values()]):
        assert np.array_equal(back[:, i], y), i
    assert text[2].startswith("1767139200.005,1767139200123457,") and text[2].endswith(",1")     # in no more digits than that takes


@pytest.mark.parametrize("route, name", [("/api/export/csv", "d.csv"), ("/api/export/recording", "r.csv")])
def test_a_recording_with_the_date_as_its_clock_keeps_its_times(tmp_path, route, name):
    t = 1767139200 + np.arange(2000) * 0.005
    src = tmp_path / "log.csv"
    src.write_text("time,a\n" + "".join(f"{x:.3f},{i % 7}\n" for i, x in enumerate(t)))
    run = client.post("/api/files/open", json={"paths": [str(src)]}).json()["opened"][0]
    try:
        sig = next(s["id"] for s in run["signals"] if s["name"] == "a")
        r = client.post(route, json={"path": str(tmp_path / name), "signals": [{"id": sig, "label": "a"}]})
        assert r.status_code == 200, r.text
        got = np.loadtxt((tmp_path / name).read_text(encoding="utf-8-sig").splitlines()[1:], delimiter=",")[:, 0]
        assert len(got) == 2000 and np.allclose(np.diff(got), 0.005, atol=1e-6)
    finally:
        store.remove(run["id"])


def test_a_missing_value_is_an_empty_cell_in_a_csv(tmp_path):
    from svcore.subset import Subset, write
    sub = Subset(np.arange(3.0), {"a": np.array([1.0, np.nan, 3.0]), "b": np.array([4.0, 5.0, 6.0])})
    write(str(tmp_path / "s.csv"), sub, sidecar=False)
    lines = open(tmp_path / "s.csv", encoding="utf-8-sig").read().splitlines()
    assert lines[2] == "1,,5" and "nan" not in "".join(lines)


def test_the_anti_alias_average_keeps_a_ramp_to_its_ends():
    t = np.arange(0, 10, 0.01)
    s = build([Column("x", t, 3 * t + 1)], timing="rate", rate=2)
    assert np.allclose(s.cols["x"], 3 * s.t + 1, atol=1e-9)


@pytest.mark.parametrize("rel,ext,args", [
    ("can_bus/vehicle_start.blf", ".csv", []), ("can_bus/vehicle_start.blf", ".parquet", []),
    ("can_bus/vehicle_start.mf4", ".mat", []), ("can_bus/vehicle_start.mf4", ".h5", []),
    ("sim_vs_flight/sim_attitude_doublets.mat", ".csv", []),
    ("simulation/servo_step.mat", ".csv", ["--rate", "370", "--no-antialias"]),
    ("folder_of_flights/X8-A_2026-09-02.bin", ".csv", ["--rate", "1.8519", "--no-antialias"])])
def test_an_example_against_its_own_export_parts_nowhere(tmp_path, rel, ext, args):
    """N-W2 (second tester pass): CAN against its export on WheelSpeeds.fl's times ('Drive.accel_pedal parted 6.54 s',
    'GPS.alt largest A - B 0'), a simulation written with 10 significant digits ('ATT.DesRoll parted, largest
    -4.96e-23'), servo_step.mat at another rate ('drive.current parted 1.605 s, largest 0'), a float32 level signal at
    another rate ('GPS[0].HDop parted, largest -3.2e-11'). Every rule reads the two-grids allowance; written precision
    is relative to each value's size; float32 is told from a level that is no short decimal."""
    if rel.startswith("can_bus/"):                  # Vector files need the optional CAN readers (not in ci)
        pytest.importorskip("can")
        pytest.importorskip("asammdf")
    import contextlib
    from app.store import Store
    from svcore.investigate_runs import PartedRequest, where_parted
    from signalviewer.cli import main
    src = os.path.join(os.path.dirname(__file__), "..", "..", "examples", rel)
    out = str(tmp_path / f"x{ext}")
    with contextlib.redirect_stdout(sys.stderr):
        assert main(["export", src, "--out", out, *args]) == 0
        st = Store()
        a, b = st.open_file(src).id, st.open_file(out).id
    res = where_parted(st._source(), PartedRequest(runsA=[a], runsB=[b]))
    assert not res["ranked"], [(x["name"], x["t"], x.get("peak")) for x in res["ranked"]]
