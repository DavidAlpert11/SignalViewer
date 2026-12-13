"""M1 (student review): the Inspector's Step response - MATLAB's stepinfo for the selected signal.

    python -m pytest tests/e2e/test_step_info.py -q
"""
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg, sig  # noqa: E402,F401


def _step_csv(d):
    t = np.arange(0, 10, 0.01)
    wn, z = 4.0, 0.3
    wd, s = wn * np.sqrt(1 - z * z), np.clip(t - 1, 0, None)
    y = np.where(t >= 1, 1 - np.exp(-z * wn * s) * (np.cos(wd * s) + z / np.sqrt(1 - z * z) * np.sin(wd * s)), 0)
    with open(d / "step_sim.csv", "w") as f:
        f.write("time,u,y\n" + "".join(f"{a:.2f},{b:g},{c:.6f}\n" for a, b, c in zip(t, (t >= 1).astype(float), y)))


def test_step_response_in_the_inspector(pg):
    _step_csv(Path(pg.env["data"]))
    open_files(pg, "step_sim.csv")
    sig(pg, "y").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    pg.evaluate("""(() => { const s = window.__sv.state(); const p = s.ws.tabs[0].plots[0];
        window.__sv.setState({ selected: { plotId: p.id, sig: p.signals[0].sig }, inspectorOpen: true }); })()""")
    pg.locator(".si-toggle").click()
    row = pg.locator(".si-table tr[data-k=settling]")
    row.wait_for(timeout=15000)
    assert "±2 %" in row.inner_text() and "2.8" in row.inner_text(), row.inner_text()
    assert "37.2" in pg.locator(".si-table tr[data-k=overshoot]").inner_text()
    assert "u" in pg.locator(".si-table tr[data-k=stepAt]").inner_text()       # the command found beside it
    pg.select_option(".si-band", "5")
    pg.wait_for_function("document.querySelector('.si-table tr[data-k=settling]')?.innerText.includes('2.5')")
