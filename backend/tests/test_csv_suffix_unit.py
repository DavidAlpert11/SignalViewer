"""RL-H (student review): a CSV column named with its unit as the ending ("pitch_deg", "alt_m") carries that unit -
shown, used by made signals - while its name, and so its id "<runId>/pitch_deg", stays as in the file."""
import numpy as np
import pytest
from fastapi.testclient import TestClient

from svcore.csv_loader import suffix_unit


@pytest.mark.parametrize("name,want", [
    ("pitch_deg", "deg"), ("alt_m", "m"), ("rate_deg_s", "deg/s"), ("v_m_s", "m/s"), ("a_m_s2", "m/s^2"),
    ("temp_degC", "°C"), ("P_kPa", "kPa"), ("speed_kmh", "km/h"),
    ("pitch [deg]", None), ("Temp (C)", None), ("x", None), ("imu_1", None), ("pos_n", None), ("dt_ms", None),
    ("_m", None), ("mode", None),
])
def test_suffix_unit(name, want):
    assert suffix_unit(name) == want


def test_csv_column_unit_without_renaming(tmp_path):
    from app.main import app
    c = TestClient(app)
    p = tmp_path / "meas.csv"
    t = np.arange(0, 1, 0.1)
    np.savetxt(p, np.c_[t, t * 10, t, t], delimiter=",", header="t [s],pitch_deg,alt_m,cmd", comments="")
    run = c.post("/api/files/open", json={"paths": [str(p)]}).json()["opened"][0]
    sigs = {s["name"]: s for s in run["signals"]}
    assert set(sigs) >= {"pitch_deg", "alt_m", "cmd"}                 # the names as in the file
    assert sigs["pitch_deg"]["id"] == f"{run['id']}/pitch_deg"
    assert sigs["pitch_deg"]["unit"] == "deg" and sigs["alt_m"]["unit"] == "m"
    assert "unit" not in sigs["cmd"]
    made = c.post("/api/derived", json={"op": "expr", "sources": [f"{run['id']}/pitch_deg"],
                                        "params": {"expr": "v0 * pi / 180"}, "name": "suffix_pitch", "unit": "auto"}).json()
    assert made["name"] == "suffix_pitch [rad]"                          # the made signal follows the read unit
