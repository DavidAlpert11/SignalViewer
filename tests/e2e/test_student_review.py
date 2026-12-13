"""The student's review (docs/dev/review_student.md), the parts outside Sweeps: units on made signals (M3), picking a
signal into a formula (M4) and the like.

    python -m pytest tests/e2e/test_student_review.py -q
"""
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg, sig  # noqa: E402,F401


def _meas_csv(d: Path):
    t = np.arange(0, 5, 0.02)
    with open(d / "step_meas.csv", "w") as f:
        f.write("t [s],cmd,pitch [deg]\n" + "".join(f"{a:.2f},{float(a >= 1):g},{30 * (a >= 1.05):.3f}\n" for a in t))


def _formula_mode(pg):
    pg.click("[aria-label='Create signals']")
    pg.locator(".analysis select.kind-select").select_option("fx")


def test_made_signal_has_its_unit(pg):
    _meas_csv(Path(pg.env["data"]))
    open_files(pg, "step_meas.csv")
    _formula_mode(pg)
    pg.fill(".fx-input", "{pitch [deg]} * pi / 180")
    pg.locator(".analysis .afield", has_text="Result name").locator("input").fill("pitch_rad")
    pg.get_by_role("button", name="Create signal", exact=True).click()
    pg.wait_for_function("window.__sv.state().runs.some(r => r.format === 'derived' && r.signals.some(s => s.name === 'pitch_rad [rad]'))")
    # a unit typed wins
    pg.fill(".fx-input", "{pitch [deg]} * 2")
    pg.locator(".analysis .afield", has_text="Result name").locator("input").fill("twice")
    pg.locator(".analysis .res-unit input").fill("deg")
    pg.get_by_role("button", name="Create signal", exact=True).click()
    pg.wait_for_function("window.__sv.state().runs.some(r => r.format === 'derived' && r.signals.some(s => s.name === 'twice [deg]'))")
