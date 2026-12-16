"""TB3 / TB4: the numbers behind the histogram and the filled contours - every point counts."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore.plotgrid import histograms, xyz_grid  # noqa: E402


def test_histograms_share_edges_and_count_every_value():
    rng = np.random.default_rng(1)
    a, b = rng.normal(0, 1, 10000), rng.normal(2, 0.5, 5000)
    h = histograms([a, b])
    assert len(h["edges"]) - 1 == len(h["series"][0]["counts"]) == len(h["series"][1]["counts"])
    assert h["series"][0]["counts"].sum() == 10000 and h["series"][1]["counts"].sum() == 5000
    assert h["series"][1]["mean"] == pytest.approx(2, abs=0.05) and h["series"][0]["std"] == pytest.approx(1, abs=0.05)
    # a range: what falls outside is counted apart, never lost
    r = histograms([a], bins=20, lo=-1, hi=1)
    s = r["series"][0]
    assert len(r["edges"]) == 21 and s["counts"].sum() + s["below"] + s["above"] == 10000


def test_histogram_needle_and_constant():
    v = np.zeros(1_000_000)
    v[123456] = 50.0                                   # one extreme sample: it has its own bar
    h = histograms([v], bins=50)
    assert h["series"][0]["counts"][-1] == 1
    one = histograms([np.full(10, 3.0)])               # one value only: a bin around it
    assert one["series"][0]["counts"].sum() == 10
    # RG12: one value within rounding (a period of exactly 20 ms read from times: 20 ± 3e-12) is one value too - numpy
    # cannot cut 3e-12 into bins; the messages report's histogram of a perfect clock said "its signals are not open"
    near = histograms([20.0 + np.array([0.0, 3e-12, -2e-12, 1e-12])])
    assert near["series"][0]["counts"].sum() == 4 and near["edges"][0] < 20 < near["edges"][-1]
    with pytest.raises(ValueError):
        histograms([np.array([np.nan])])


def test_xyz_grid_recovers_a_plane_and_stays_inside_the_hull():
    rng = np.random.default_rng(2)
    x, y = rng.uniform(0, 10, 20000), rng.uniform(100, 200, 20000)
    z = 2 * x + 0.1 * y
    g = xyz_grid(x, y, z, n=50)
    assert g["z"].shape == (50, 50) and g["method"] == "linear" and g["points"] == 20000
    gx, gy = np.meshgrid(np.linspace(g["x0"], g["x1"], 50), np.linspace(g["y0"], g["y1"], 50))
    ok = np.isfinite(g["z"])
    assert ok.mean() > 0.9 and np.allclose(g["z"][ok], (2 * gx + 0.1 * gy)[ok], atol=0.3)
    # points on a triangle: the corner outside it stays empty
    t = rng.uniform(0, 1, (5000, 2))
    t = t[t[:, 0] + t[:, 1] <= 1]
    g = xyz_grid(t[:, 0], t[:, 1], t[:, 0], n=40)
    assert np.isnan(g["z"][-1, -1]) and np.isfinite(g["z"][2, 2])        # the far corner empty, the near one drawn


def test_xyz_grid_on_a_line_and_errors():
    x = np.linspace(0, 1, 100)
    g = xyz_grid(x, x, x * 3, n=20)                    # collinear: no triangles - the cells' means
    assert g["method"] == "cells" and np.nanmax(g["z"]) == pytest.approx(3, abs=0.2)
    with pytest.raises(ValueError):
        xyz_grid([1, 2], [1, 2], [1, 2])
    with pytest.raises(ValueError):
        xyz_grid(x, np.ones(100), x)


def test_hist_contour_and_grid_endpoints(tmp_path):
    import base64
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)
    p = tmp_path / "flight.csv"
    rows = ["time,speed,alt,temp"] + ["%g,%g,%g,%g" % (i * 0.1, i % 50, (i * 7) % 90, (i % 50) * 2 + ((i * 7) % 90) * 0.5)
                                      for i in range(3000)]
    p.write_text("\n".join(rows) + "\n", encoding="utf-8")
    run = client.post("/api/files/open", json={"paths": [str(p)]}).json()["opened"][0]
    rid = run["id"]
    try:
        h = client.post("/api/hist", json={"signals": [f"{rid}/speed", f"{rid}/gone"], "bins": 50}).json()
        counts = np.frombuffer(base64.b64decode(h["series"][0]["counts"]), dtype=np.float64)
        assert h["nb"] == 50 and counts.sum() == 3000 and h["missing"] == [f"{rid}/gone"]
        part = client.post("/api/hist", json={"signals": [f"{rid}/speed"], "t0": 0, "t1": 9.95}).json()   # the cursors' stretch
        assert part["series"][0]["n"] == 100
        c = client.post("/api/contour", json={"x": f"{rid}/speed", "y": f"{rid}/alt", "z": f"{rid}/temp", "n": 40}).json()
        z = np.frombuffer(base64.b64decode(c["z"]), dtype=np.float32).reshape(40, 40)
        assert c["points"] == 3000 and np.nanmax(z) <= c["zhi"] + 1e-6 and np.isfinite(z).mean() > 0.5
        assert client.post("/api/contour", json={"x": f"{rid}/speed", "y": f"{rid}/speed", "z": "x/none"}).status_code == 404
        enc = lambda a: base64.b64encode(np.asarray(a, dtype=np.float64).tobytes()).decode()
        g = client.post("/api/grid", json={"x": enc([0, 1, 0, 1]), "y": enc([0, 0, 1, 1]), "z": enc([0, 1, 1, 2]), "n": 10}).json()
        assert g["zlo"] == pytest.approx(0) and g["zhi"] == pytest.approx(2)
        assert client.post("/api/grid", json={"x": enc([0, 1]), "y": enc([0]), "z": enc([0])}).status_code == 400
    finally:
        client.delete(f"/api/runs/{rid}")


def test_report_draws_a_histogram_and_contours(tmp_path):
    """TB3 / TB4: the report (page, PDF, Word) shows both as pictures, computed on every sample."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.store import store
    from app.reportdoc import build_doc_html
    from app.report import plot_data, render_figure
    client = TestClient(app)
    p = tmp_path / "bench.csv"
    p.write_text("time,a,b,c\n" + "".join("%g,%g,%g,%g\n" % (i * 0.1, i % 13, (i * 3) % 17, (i % 13) + (i * 3) % 17)
                                          for i in range(2000)), encoding="utf-8")
    rid = client.post("/api/files/open", json={"paths": [str(p)]}).json()["opened"][0]["id"]
    sig = lambda n: {"id": f"{rid}/{n}", "label": n, "color": "#e33", "scale": 1, "offset": 0}
    try:
        h = plot_data(store, {"mode": "hist", "signals": [sig("a"), sig("b")], "histBins": 13, "histNorm": "pct"}, False)
        assert len(h["hist"]["edges"]) == 14 and h["hist"]["series"][0]["counts"].sum() == 2000 and h["hist"]["pct"]
        c = plot_data(store, {"mode": "contour", "signals": [sig("a"), sig("b"), sig("c")], "contourLevels": 8}, False)
        assert c["contour"]["points"] == 2000 and c["contour"]["labels"] == ["a", "b", "c"] and c["contour"]["levels"] == 8
        for d in (h, c):
            render_figure(d, "dark", size=(7, 5), dpi=60)                  # PDF / Word draw the same figure
        page = build_doc_html(store, {"text": "⟦0⟧\n\n⟦1⟧", "items": [
            {"kind": "plots", "plots": [{"mode": "hist", "title": "H", "signals": [sig("a")]}]},
            {"kind": "plots", "plots": [{"mode": "contour", "title": "C", "signals": [sig("a"), sig("b"), sig("c")]}]}]})
        assert page.count('class="specimg') == 2
        two = plot_data(store, {"mode": "contour", "signals": [sig("a"), sig("b")]}, False)
        assert "contour" not in two                                            # two signals: nothing to draw, no error
    finally:
        client.delete(f"/api/runs/{rid}")


def test_xyz_grid_leaves_a_gap_empty():
    """A ring of points (a track's loop): the hole in the middle has no points - left empty, not painted."""
    a = np.linspace(0, 2 * np.pi, 20000)
    r = 1 + 0.05 * np.sin(40 * a)
    g = xyz_grid(r * np.cos(a), r * np.sin(a), a, n=60)
    assert np.isnan(g["z"][30, 30]) and np.isfinite(g["z"][30, 1])     # the centre empty, the ring drawn


def test_xyz_grid_fills_a_coarse_grid_of_parameters():
    """Sweeps: 5 x 5 parameter values, a run each - filled between the nodes, not only at them."""
    px, py = np.meshgrid(np.arange(5.0), np.arange(5.0) * 10)
    g = xyz_grid(px.ravel(), py.ravel(), (px + py).ravel(), n=40)
    assert np.isfinite(g["z"]).mean() > 0.95


def test_xyz_grid_fills_between_lines_of_measurements():
    """TB6: an engine swept at fixed speeds - dense along each speed, 10 % of the plot between speeds: filled between."""
    rpm = np.repeat(np.arange(1000, 6001, 500), 400).astype(float)
    thr = np.tile(np.linspace(10, 100, 400), 11)
    g = xyz_grid(rpm, thr, rpm / 100 + thr, n=80)
    assert np.isfinite(g["z"][5:-5, 5:-5]).all()


def test_a_constant_tiny_value_keeps_its_scale():
    """MT1: messages that all take 0.521 ms - one bar near 0.521 ms, not a window of a second around it."""
    h = histograms([np.full(50, 5.21e-4)])
    assert h["edges"][0] > 5.1e-4 and h["edges"][-1] < 5.3e-4 and h["series"][0]["counts"].sum() == 50
