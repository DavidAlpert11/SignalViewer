"""ANC C4 / C5: the delay and correlation of two signals and the frequency response A -> B, from two selected."""
import numpy as np
import pytest

from svcore.chain_freq import frequency_response
from test_backend import _open, client


def _first_order(t, x, tau):
    """y' = (x - y) / tau, discretised exactly for a held input."""
    dt = t[1] - t[0]
    a = np.exp(-dt / tau)
    y = np.zeros_like(x)
    for i in range(1, len(x)):
        y[i] = a * y[i - 1] + (1 - a) * x[i - 1]
    return y


def test_first_order_filter_gain_and_phase():
    rng = np.random.default_rng(5)
    t = np.arange(0, 120, 0.01)
    x = rng.normal(size=len(t))
    tau = 0.05                                                  # corner at 1 / (2 pi tau) = 3.2 Hz
    y = _first_order(t, x, tau)
    r = frequency_response(t, x, t, y)
    assert r["status"] == "ok"
    f, g, ph, coh = (np.asarray(r[k]) for k in ("f", "gain", "phase", "coh"))
    ok = (coh > 0.95) & (f < 10)
    assert ok.sum() > 20
    w = 2 * np.pi * f[ok]
    # a sample-and-hold first order: 1 / (1 + j w tau) and half a sample of delay
    h = 1 / (1 + 1j * w * tau) * np.exp(-1j * w * 0.005)
    assert np.allclose(g[ok], 20 * np.log10(np.abs(h)), atol=0.5)
    assert np.allclose(ph[ok], np.degrees(np.angle(h)), atol=4)


def test_short_and_apart():
    t = np.arange(0, 1, 0.1)
    assert frequency_response(t, t, t, t)["status"] == "short"
    assert frequency_response(t, t, t + 10, t)["status"] == "nooverlap"


def test_routes(tmp_path):
    t = np.arange(0, 60, 0.01)
    rng = np.random.default_rng(1)
    a = np.convolve(rng.normal(size=len(t)), np.ones(5) / 5, mode="same")
    b = np.interp(t - 0.18, t, a)                               # B follows A by 0.18 s
    sigs, run = _open(tmp_path, "fl.csv", ["Time", "A", "B"], [t, a, b])
    ia, ib = sigs["A"]["id"], sigs["B"]["id"]
    lag = client.post("/api/lag", json={"a": ia, "b": ib, "t0": 5, "t1": 55}).json()
    assert lag["status"] == "ok" and lag["lag"] == pytest.approx(0.18, abs=0.011) and lag["r"] > 0.9
    r = client.post("/api/frf", json={"a": ia, "b": ib, "t0": 0, "t1": 60}).json()
    assert r["status"] == "ok" and len(r["f"]) == 200
    f, ph, coh = np.asarray(r["f"]), np.asarray(r["phase"]), np.asarray(r["coh"])
    ok = (coh > 0.9) & (f < 5)
    assert np.allclose(ph[ok], -360 * f[ok] * 0.18, atol=8)       # a pure delay: phase -360 f tau
    assert client.post("/api/frf", json={"a": ia, "b": "nope/x"}).status_code == 404
    # a page / picture of the response: the plot's signal is the output, `frf.a` the input, on log frequency
    from app.store import store
    from app.report import plot_data
    spec = {"mode": "fft", "frf": {"a": ia, "part": "phase"}, "signals": [{"id": ib, "label": "B"}]}
    pd = plot_data(store, spec, for_html=False)
    assert pd["logx"] and not pd["log"] and pd["yLabel"] == "deg"
    assert len(pd["signals"]) == 1 and len(pd["signals"][0]["x"]) == 200
    client.delete(f"/api/runs/{run['id']}")
