"""Where two runs parted - how the two runs are READ and PAIRED (svcore/investigate_runs.py): a joined recording read
whole (W1), a state with texts on one side and codes on the other (W2), names paired as the app pairs them across files
(U3), dates that are not inputs (M2), a table that is not a recording (M8). On the repository's real files where they
are small."""
import contextlib
import os
import shutil
import sys

import numpy as np
import pytest

from signalviewer.cli import main
from svcore.investigate import Source
from svcore.investigate_runs import PartedRequest, RequestError, pair_names, where_parted

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
EX = os.path.join(ROOT, "examples")


def _run(capsys, *argv):
    rc = main(list(argv))
    got = capsys.readouterr()
    return rc, got.out, got.err


def _client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


def _src(files):
    def signal(sid):
        rid, name = sid.split("/", 1)
        return files[rid][name]
    return Source(signal=signal, signals=lambda rid: {n: None for n in files[rid]} if rid in files else None,
                  span=lambda rid: (min(float(t[0]) for t, _ in files[rid].values()),
                                    max(float(t[-1]) for t, _ in files[rid].values())), runs=list(files))


# ------------------------------------------------------------------ W1: a joined recording read whole
@pytest.fixture
def joined(tmp_path):
    """A = run_012 + run_013 joined (013 60 s later), B = run_012 + run_014 joined (014 60 s later), in the app's store."""
    from app.store import store
    ids = {}
    with contextlib.redirect_stdout(sys.stderr):
        for key, name in (("a1", "run_012"), ("a2", "run_013"), ("b1", "run_012"), ("b2", "run_014")):
            p = tmp_path / f"{key}_{name}.csv"
            shutil.copy(os.path.join(EX, f"{name}.csv"), p)
            ids[key] = store.open_file(str(p), {}).id
    for key in ("a2", "b2"):
        store.set_time_offset(ids[key], 60.0)
    store.set_groups([{"id": "gA", "name": "A", "members": [ids["a1"], ids["a2"]]},
                      {"id": "gB", "name": "B", "members": [ids["b1"], ids["b2"]]}])
    yield ids
    store.set_groups([])
    for rid in ids.values():
        store.remove(rid)


def test_a_joined_recording_is_compared_in_every_file(joined):
    """The page sends a joined recording as [its id, its files]: run_013 and run_014 differ from their first seconds,
    and the parts after 60 s are compared - the range said is the time really compared."""
    r = _client().post("/api/divergence", json={"runsA": ["gA", joined["a1"], joined["a2"]],
                                                "runsB": ["gB", joined["b1"], joined["b2"]]})
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["range"]["t1"] > 110
    assert res["ranked"] and min(x["t"] for x in res["ranked"]) >= 60
    assert not res["onlyA"] and not res["onlyB"]           # one name per signal: never "012.Speed" beside "Speed"
    # alone, each of A's files is still a run of its own (a joined recording never stops a tool from choosing a file)
    one = _client().post("/api/divergence", json={"runsA": [joined["a1"]], "runsB": [joined["b1"]]}).json()
    assert not one["ranked"] and one["range"]["t1"] < 60


def test_files_over_the_same_time_with_one_name_are_refused_not_read_half():
    t = np.arange(0, 10, 0.1)
    src = _src({"a1": {"x": (t, np.sin(t))}, "a2": {"x": (t, np.cos(t))}, "b": {"x": (t, np.sin(t))}})
    with pytest.raises(RequestError, match="2 of A's files have a signal 'x' over the same time"):
        where_parted(src, PartedRequest(runsA=["a1", "a2"], runsB=["b"]))


def test_a_joined_recording_split_by_signal_reads_each_name_where_it_is():
    """gnc_split: the joined recording's files hold different signals - every one of them is compared."""
    from app.store import Store
    st = Store()
    sides = {}
    with contextlib.redirect_stdout(sys.stderr):
        for side, scen in (("A", "nominal"), ("B", "faults")):
            ids = [st.open_file(os.path.join(EX, "gnc_split", f"{scen}_{p}.csv")).id for p in ("6dof", "nav")]
            st.set_groups([*({"id": g, "name": g, "members": m} for g, m in sides.values()),
                           {"id": f"g{side}", "name": side, "members": ids}])
            sides[side] = (f"g{side}", ids)
    alone = sum(len(st._source().signals(i) or {}) for i in sides["A"][1]) - 2   # the files' own "time" each
    res = where_parted(st._source(), PartedRequest(runsA=["gA", *sides["A"][1]], runsB=["gB", *sides["B"][1]]))
    names = [x["name"] for k in ("ranked", "already", "same") for x in res[k] if not x.get("pseudo")]
    assert len(set(names)) == len(names) and len(names) + len(res.get("skipped") or {}) >= alone - 1
    assert all(x["idA"].startswith("gA/") for x in res["ranked"])        # read where the screen shows them


# ------------------------------------------------------------------ W2: texts on one side, codes on the other
@pytest.mark.parametrize("ext", [".parquet", ".mat", ".h5", ".csv"])
def test_a_file_against_its_own_export_does_not_part(capsys, tmp_path, ext):
    src = os.path.join(EX, "run_012.csv")
    out = str(tmp_path / f"copy{ext}")
    assert main(["export", src, "--out", out, *(["--rate", "50"] if ext == ".csv" else [])]) == 0
    capsys.readouterr()
    rc, text, err = _run(capsys, "parted", src, out)
    assert rc == 3, text + err
    assert "only in" not in text


def test_two_texts_of_one_code_are_a_difference():
    t = np.round(np.arange(0, 20, 0.1), 9)
    y = (t >= 5).astype(float)
    files = {"A": {"mode": (t, y)}, "B": {"mode": (t, y.copy())}}
    base = _src(files)
    texts = {"A": {0: "IDLE", 1: "RUN"}, "B": {0: "IDLE", 1: "FAIL"}}
    src = Source(signal=base.signal, signals=lambda rid: {"mode": texts[rid]} if rid in texts else None, span=base.span)
    res = where_parted(src, PartedRequest(runsA=["A"], runsB=["B"]))
    assert [x["name"] for x in res["ranked"]] == ["mode"] and res["ranked"][0]["t"] == pytest.approx(5, abs=0.11)


# ------------------------------------------------------------------ U3: the names paired as the app pairs them
def test_names_pair_apart_from_a_unit_or_a_separator_and_not_across_units():
    got, apart = pair_names(["ATT.Roll", "BARO/alt", "Speed [km/h]", "x", "Gyr [rad/s]"],
                            ["ATT.Roll [deg]", "BARO.alt", "Speed [m/s]", "x", "Gyr [ rad/s ]"])
    assert got == [("ATT.Roll [deg]", "ATT.Roll", "ATT.Roll [deg]"), ("BARO/alt", "BARO/alt", "BARO.alt"),
                   ("x", "x", "x"), ("Gyr [rad/s]", "Gyr [rad/s]", "Gyr [ rad/s ]")]
    assert apart == [("Speed [km/h]", "Speed [m/s]")]
    # two of B's names fit one of A's: never a guess
    assert pair_names(["a"], ["a [m]", "a [s]"])[0] == []


def test_the_shipped_sim_vs_flight_pair_is_compared(capsys):
    d = os.path.join(EX, "sim_vs_flight")
    rc, text, err = _run(capsys, "parted", os.path.join(d, "sim_attitude_doublets.mat"),
                         os.path.join(d, "flight_attitude_doublets.bin"), "--json")
    assert rc in (0, 3), err
    import json
    inv = json.loads(text)["investigation"]
    named = {x["name"] for k in ("ranked", "already", "same") for x in inv[k]}
    assert "ATT.Roll [deg]" in named and "ATT.Roll [deg]" not in inv["onlyB"]
    assert {"name": "ATT.Roll [deg]", "a": "ATT.Roll", "b": "ATT.Roll [deg]"} in inv["pairedAs"]


def test_an_hdf5_recording_pairs_with_its_csv(capsys):
    d = os.path.join(EX, "multirate")
    rc, text, err = _run(capsys, "parted", os.path.join(d, "recorder.h5"), os.path.join(d, "recorder_empty_cells.csv"))
    assert rc == 3 and "only in" not in text, text + err


def test_the_hint_names_a_prefix_one_odd_name_does_not_hide(capsys):
    d = os.path.join(EX, "ballistics")
    rc, _, err = _run(capsys, "parted", os.path.join(d, "model_nominal.csv"), os.path.join(d, "model_with_met.csv"))
    assert rc == 1 and "prefix 'model.' in A and 'met.' in B" in err


def test_the_hint_names_units_case_and_separators():
    from svcore.investigate_runs import no_common
    assert "units differ ('v [m/s]' in A, 'v [km/h]' in B)" in no_common(["v [m/s]"], ["v [km/h]"], [("v [m/s]", "v [km/h]")])
    assert "upper / lower case" in no_common(["Roll", "Pitch"], ["roll", "pitch"])
    assert "separators" in no_common(["imu_ax", "imu_ay"], ["imu:ax", "imu:ay"])


# ------------------------------------------------------------------ M2: a date is not an input
def test_a_date_or_a_gps_week_is_not_an_input():
    t = np.round(np.arange(0, 20, 0.1), 9)
    one = np.ones_like(t)

    def run(week, day, gain):
        return {"GPS.GWk": (t, week * one), "GPS.GMS [s]": (t, 1000.0 * week + t), "RMC.date [d]": (t, day * one),
                "ctrl.Kp": (t, gain * one), "ctrl.err": (t, np.sin(t))}
    res = where_parted(_src({"A": run(2434, 9839, 2.0), "B": run(2435, 9635, 2.5)}), PartedRequest(runsA=["A"], runsB=["B"]))
    assert [x["name"] for x in res["inputs"]] == ["ctrl.Kp"]
    assert sorted(x["name"] for x in res["stampsDiffer"]) == ["GPS.GWk", "RMC.date [d]"]


def test_the_cli_says_the_dates_apart_from_the_inputs(capsys):
    rc, text, _ = _run(capsys, "parted", os.path.join(EX, "gps_nmea", "city_drive.nmea"),
                       os.path.join(EX, "gps_nmea", "receiver.nmea"))
    head = text.split("Parted, earliest first")[0]
    assert "also differ, as any two recordings' dates do: RMC.date [d]" in head
    assert "RMC.date [d]  " not in head                   # not in the inputs' table


# ------------------------------------------------------------------ M8: a table of results is not a recording
def test_a_table_of_results_is_refused_with_what_to_use(capsys):
    d = os.path.join(EX, "drones")
    rc, _, err = _run(capsys, "parted", os.path.join(d, "drone_a.csv"), os.path.join(d, "drone_b.csv"))
    assert rc == 1 and "looks like a table of results, not a recording: its column 'Kp'" in err
    assert "Sweeps" in err and "signalviewer-cli why" in err
    rc, _, err = _run(capsys, "changed", os.path.join(d, "drone_a.csv"), "--from", "1", "--to", "2")
    assert rc == 1 and "table of results" in err


def test_a_clock_named_as_a_time_with_repeated_stamps_is_a_recording(tmp_path):
    from app.store import Store
    t = np.floor(np.arange(0, 30, 0.1))                    # whole seconds written at 10 Hz
    p = tmp_path / "rounded.csv"
    p.write_bytes(("time,x\n" + "".join(f"{a:g},{np.sin(i / 10):.4f}\n" for i, a in enumerate(t))).encode())
    st = Store()
    with contextlib.redirect_stdout(sys.stderr):
        a, b = st.open_file(str(p)).id, st.open_file(str(p)).id
    res = where_parted(st._source(), PartedRequest(runsA=[a], runsB=[b]))
    assert not res["ranked"]


def test_the_report_part_says_the_table_refusal_in_hebrew():
    from app.reportparts_base import S
    import re
    msg = ("A looks like a table of results, not a recording: its column 'Kp', read as the time, repeats its value in "
           "99 % of the rows (one row per run?). This compares recordings over time. Open the table in Sweeps, or on "
           "the command line: signalviewer-cli why TABLE --result COLUMN, signalviewer-cli sweep TABLE.")
    assert any(re.fullmatch(pat, msg) for pat, _ in S["he"]["pa_err"])


def test_degrees_against_radians_under_a_bare_name_are_not_compared():
    """N-M8: "pitch [deg]" against "pitch" holding radians - a likely unit mismatch, kept apart, not 'parts at 0.01 s'."""
    t = np.round(np.arange(0, 20, 0.01), 9)
    deg = 10 * np.sin(t)
    res = where_parted(_src({"A": {"pitch [deg]": (t, deg), "x": (t, t)}, "B": {"pitch": (t, np.radians(deg)), "x": (t, t)}}),
                       PartedRequest(runsA=["A"], runsB=["B"]))
    assert res["unitsDiffer"] == [{"a": "pitch [deg]", "b": "pitch"}] and not res["ranked"]
    same = where_parted(_src({"A": {"pitch [deg]": (t, deg)}, "B": {"pitch": (t, deg.copy())}}),
                        PartedRequest(runsA=["A"], runsB=["B"]))
    assert not same.get("unitsDiffer") and [x["name"] for x in same["same"]] == ["pitch [deg]"]


def test_a_results_table_numbered_by_run_is_refused(capsys):
    """M8: the firing table's first column is run_id (1 .. N) - a table of results, not a time."""
    f = os.path.join(EX, "ballistics", "firing_table.csv")
    rc, _, err = _run(capsys, "parted", f, f)
    assert rc == 1 and "its column 'run_id', read as the time, numbers the runs" in err
