"""What else was not as usual while the headline's item lasted (svcore/alongside.py): facts of the same seconds, from the same recording; quiet elsewhere."""
import os
import re
import sys

import numpy as np
import pandas as pd

from app.departures import kept
from app.store import Store
from svcore.alongside import beside

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "recordings"))
from test_one_step_number import _bench  # noqa: E402


def test_a_stuck_shaft_says_its_current_and_its_heat(tmp_path):
    r = np.random.default_rng(4)
    at = _bench(5, noise=0.05)[3]
    a = float(at[14])
    t, cmd, pos, _ = _bench(5, (a - 0.02, a + 3.3), 0.05)
    on = (t >= a) & (t < a + 3.3)
    amp = 0.4 + np.where(on, 12.6, 0.0) + 7 * np.exp(-np.min(np.abs(t[:, None] - at[None, :]), axis=1) / 0.1) + r.normal(0, 0.05, len(t))
    heat = 22 + 0.01 * t + 17 * np.clip((t - a) / 3.3, 0, 1) + r.normal(0, 0.03, len(t))
    pd.DataFrame({"Time": t, "Arm_Command_deg": cmd, "Arm_Response_deg": pos, "Motor_Current_A": amp, "Winding_Temperature_C": heat, "Bus_V": 28 + r.normal(0, 0.02, len(t))}).to_csv(tmp_path / "b.csv", index=False, float_format="%.4f")
    s = Store()
    d = kept(s, s.open_file(str(tmp_path / "b.csv")).id)
    said = re.sub("[\u2066-\u2069]", "", d["meanwhile"])
    assert d["items"][0]["signals"][-1] == "Arm_Response_deg"
    assert said.startswith("At the same time ") and re.search(r"Motor_Current_A stood at 13\D.*\(0\.4\d? in the rest of the recording\)", said)
    assert re.search(r"Winding_Temperature_C rose by 1[4-7][\d.]* °C", said) and "Bus_V" not in said, said


def test_random_stretches_of_healthy_recordings_name_nothing():
    """Measured: a random stretch of 1 - 8 s names any of a flight's 30 - 60 signals in about 1 of 100."""
    import variants
    named = total = 0
    for k in range(8):
        df = variants.healthy(300 + k)[1]
        t, r = df.iloc[:, 0].to_numpy(float), np.random.default_rng(k)
        for _ in range(10):
            long = r.uniform(1, 8)
            a = r.uniform(t[0], t[-1] - long)
            total += 1
            named += any(beside(t, df[c].to_numpy(float), a, a + long) for c in df.columns[1:] if df[c].dtype.kind in "fi")
    assert total == 80 and named <= 4, named


def test_what_comes_back_again_and_again_is_usual():
    t = np.arange(0, 200, 0.05)
    turns = 30.0 * (np.sin(2 * np.pi * t / 40) > 0.8)
    assert beside(t, turns + np.random.default_rng(1).normal(0, 0.1, len(t)), 48.0, 52.0) is None
