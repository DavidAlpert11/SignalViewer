"""FI 11: a whole-number measurement with a few levels (a temperature in whole degrees, an altitude in metres) is not
read as a state - its unit or its name says so; a state's own word keeps a state a state."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from svcore.analysis import is_discrete, named_as_measurement  # noqa: E402


def test_the_name_weighs_in():
    temp = np.repeat([21.0, 22, 23, 24, 23, 22], 50)                  # whole degrees, six levels
    assert is_discrete(temp)                                           # by its values alone: a state, as before
    for name in ("Thermal.motor_temp [degC]", "egt", "BARO.Alt [m]", "coolantTemperature", "cell [V]"):
        assert named_as_measurement(name) and not is_discrete(temp, name=name), name
    for name in ("MODE.Mode", "Drive.gear", "GPS[0].Status", "flags [-]", "ctrl.mode", "Thermal.page", "x"):
        assert not named_as_measurement(name) and is_discrete(temp, name=name), name


def test_the_store_reads_a_whole_degree_temperature_as_a_value(tmp_path):
    from app.store import Store
    p = tmp_path / "bench.csv"
    t = np.arange(400) * 0.1
    rows = ["time,oil_temp [degC],pump_mode"] + [f"{a:.1f},{20 + int(a // 8)},{int(a // 10) % 3}" for a in t]
    p.write_bytes(("\n".join(rows) + "\n").encode())
    st = Store()
    r = st.open_file(str(p))
    assert not st.is_state(f"{r.id}/oil_temp [degC]") and st.is_state(f"{r.id}/pump_mode")
