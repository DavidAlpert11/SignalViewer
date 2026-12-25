"""H (fewer controls): the step-response tools are shown where a signal makes a step - never for noise, a ramp or a sine."""
import numpy as np
import pytest

from svcore.stepinfo import has_step

T = np.arange(0, 100, 0.01)
N = np.random.default_rng(0).normal(0, 1, T.size)


@pytest.mark.parametrize("name,y,want", [
    ("noise", N, False), ("a sine", np.sin(T / 5), False), ("a ramp", T, False), ("a spike", np.where(abs(T - 50) < .2, 10, 0) + N / 10, False),
    ("a walk", np.cumsum(N), False), ("a heading that wraps", (T * 30 + 180) % 360 - 180, False), ("flat", np.ones(T.size), False), ("empty", np.full(T.size, np.nan), False),
    ("a step", (T > 50) + N / 20, True), ("near the end", (T > 95) * 1.0, True), ("a pulse", ((T > 40) & (T < 50)) * 1.0, True),
    ("a loop's response", np.where(T > 50, 1 - np.exp(-(T - 50) / .4) * np.cos((T - 50) * 4), 0), True),
])
def test_a_step_is_told(name, y, want):
    assert has_step(T, y) is want


def test_a_slow_response_beside_its_command(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    t = np.arange(0, 10, 0.01)
    s = np.clip(t - 1, 0, None)
    np.savetxt(tmp_path / "loop.csv", np.c_[t, t >= 1, 1 - np.exp(-0.4 * s) * np.cos(4 * s), np.sin(t)], delimiter=",", header="time,u,y,z", comments="", fmt="%.5f")
    rid = c.post("/api/files/open", json={"paths": [str(tmp_path / "loop.csv")]}).json()["opened"][0]["id"]
    got = c.post("/api/has_step", json={"signals": [f"{rid}/{n}" for n in ("u", "y", "gone")]}).json()["steps"]
    assert got == {f"{rid}/u": True, f"{rid}/y": True, f"{rid}/gone": False}
