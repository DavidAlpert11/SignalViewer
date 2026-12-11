"""OR-N6: units the app understands - a unit named in a signal's name (or in the names file) is used where two signals
are compared: a command and its response, one signal in two files, a signal and the limits of a checks file."""
import json

import numpy as np
import pandas as pd
import pytest

from app.reportparts import expand_all
from app.routes.compare import CompareAllRequest, compare_table
from app.store import Store, store
from svcore import units as un


def test_conversions_between_units_of_one_kind():
    assert un.convert(np.array([1.0]), "km/h", "m/s")[0] == pytest.approx(1 / 3.6)
    assert un.convert(np.array([180.0]), "deg", "rad")[0] == pytest.approx(np.pi)
    assert un.convert(np.array([1.0]), "bar", "mbar")[0] == pytest.approx(1000.0)
    assert un.convert(np.array([100.0]), "°C", "F")[0] == pytest.approx(212.0)
    assert un.convert(np.array([60.0]), "rpm", "rad/s")[0] == pytest.approx(2 * np.pi)
    assert un.conversion("m", "deg") is None and un.conversion("furlong", "m") is None   # never guessed
    assert un.match("Speed [m/s]", "Speed [km/h]")["how"] == "converted"
    assert un.match("Speed [m/s]", "Speed")["how"] == "one"
    assert un.match("Roll [deg]", "Roll [degrees]")["how"] == "same"
    assert un.match("Speed", "Speed")["how"] is None
    assert un.match("Rpm", "Speed", {"Rpm": "rpm", "Speed": "rad/s"})["how"] == "converted"   # the names file's units


def _parts(s, runs, name):
    items = [{"kind": "part", "part": name, "arg": "", "opts": [], "runs": runs}]
    return expand_all(s, "⟦0⟧", items, "en")[0]


def test_a_response_in_another_unit_is_converted_to_its_commands(tmp_path):
    t = np.arange(0, 20, 0.01)
    cmd = np.where(t > 5, 90.0, 0.0)                                 # deg/s
    resp = np.radians(np.convolve(cmd, np.ones(20) / 20, mode="full")[:len(t)])   # the same, in rad/s
    pd.DataFrame({"Time": t, "roll_rate_cmd [deg/s]": cmd, "roll_rate [rad/s]": resp}).to_csv(tmp_path / "a.csv", index=False)
    s = Store()
    rid = s.open_file(str(tmp_path / "a.csv")).id
    md = _parts(s, [rid], "tracking")
    assert "roll_rate was converted to deg/s before they were compared" in md
    row = next(line for line in md.split("\n") if line.startswith("| roll_rate_cmd"))
    assert float(row.split("|")[4]) > 50                             # the largest error: the step's lag, in deg/s - not 89


def test_one_signal_in_two_files_in_two_units(tmp_path):
    t = np.arange(0, 10, 0.01)
    pd.DataFrame({"Time": t, "Speed [km/h]": 36 + np.sin(t)}).to_csv(tmp_path / "a.csv", index=False)
    pd.DataFrame({"Time": t, "Speed [m/s]": (36 + np.sin(t)) / 3.6}).to_csv(tmp_path / "b.csv", index=False)
    pd.DataFrame({"Time": t, "Speed": 36 + np.sin(t)}).to_csv(tmp_path / "c.csv", index=False)
    a, b, c = (store.open_file(str(tmp_path / f)).id for f in ("a.csv", "b.csv", "c.csv"))
    try:
        rows = compare_table(CompareAllRequest(runs=[a, b], baselineRun=a))
        assert rows[0]["units"]["how"] == "converted" and rows[0]["worstRmsDiff"] == pytest.approx(0, abs=1e-6)
        rows = compare_table(CompareAllRequest(runs=[a, c], baselineRun=a))
        assert rows[0]["units"] == {"how": "one", "a": "km/h", "b": None}
    finally:
        for r in (a, b, c):
            store.remove(r)


def test_limits_in_a_unit_of_their_own(tmp_path, capsys):
    from signalviewer.cli import main
    t = np.arange(0, 10, 0.1)
    pd.DataFrame({"Time": t, "Pressure [bar]": 1 + t / 10}).to_csv(tmp_path / "p.csv", index=False)  # 1 .. 1.99 bar
    (tmp_path / "c.json").write_text(json.dumps({"checks": [
        {"name": "under 2500 mbar", "signal": "Pressure", "hi": 2500, "unit": "mbar"},
        {"name": "under 1500 mbar", "signal": "Pressure", "hi": 1500, "unit": "mbar"},
        {"name": "in metres", "signal": "Pressure", "hi": 3, "unit": "m"}]}))
    main(["check", str(tmp_path / "p.csv"), "--checks", str(tmp_path / "c.json"), "--json"])
    r = {x["name"]: x for x in json.loads(capsys.readouterr().out)["files"][0]["results"]}
    assert r["under 2500 mbar"]["status"] == "pass" and "converted from bar to mbar" in r["under 2500 mbar"]["message"]
    assert r["under 1500 mbar"]["status"] == "fail"
    assert r["in metres"]["status"] == "error" and "do not convert" in r["in metres"]["message"]
