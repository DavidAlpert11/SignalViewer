"""ACCURACY row 5: the peak that is said holds 2 % between two bins too, with each window; the drawn spectrum stays the FFT's."""
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app
from svcore.analysis import fft_display
from svcore.ops import compute_fft

FS, N = 1000.0, 8192
T = np.arange(N) / FS


@pytest.mark.parametrize("window", ["hanning", "hamming", "blackman", "none"])
@pytest.mark.parametrize("off", [0.0, 0.1, 0.25, 0.5, 0.7])
def test_the_said_peak_between_two_bins(window, off):
    hz = (400 + off) * FS / N
    f, m = compute_fft(T, 0.3 * np.sin(2 * np.pi * hz * T + 1.0) + 0.006 * np.random.default_rng(5).standard_normal(N), window)
    fx, fy, peak, amp = fft_display(f, m, 20000, window)
    assert amp == pytest.approx(0.3, rel=0.02) and peak == pytest.approx(hz, abs=0.1 * FS / N)
    assert np.array_equal(fy, m) and np.array_equal(fx, f)


def test_the_api_and_the_command_line_say_it(tmp_path, capsys):
    hz = 100.5 * FS / N
    np.savetxt(tmp_path / "tone.csv", np.c_[T, np.sin(2 * np.pi * hz * T)], delimiter=",", header="time,y", comments="", fmt="%.9f")
    c = TestClient(app)
    rid = c.post("/api/files/open", json={"paths": [str(tmp_path / "tone.csv")]}).json()["opened"][0]["id"]
    got = c.post("/api/fft", json={"signals": [f"{rid}/y"]}).json()["series"][0]
    assert got["peakAmp"] == pytest.approx(1.0, rel=0.02) and got["peak"] == pytest.approx(hz, abs=0.01)
    welch = c.post("/api/fft", json={"signals": [f"{rid}/y"], "method": "welch"}).json()["series"][0]
    assert welch["peakAmp"] is None
    from signalviewer import cli
    assert cli.main(["plot", str(tmp_path / "tone.csv"), "--signals", "y", "--mode", "fft", "--out", str(tmp_path / "f.png")]) == 0
    assert f"largest peak 1 at {hz:.4g} Hz" in capsys.readouterr().out
