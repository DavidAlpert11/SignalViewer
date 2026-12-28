"""WA-3: a file moved to line up with another is moved once - the plots of *Where they parted* already draw the two runs
lined up, and Compare's *Align* then shifted them a second time (the curves came 1.7 s apart).

    python -m pytest tests/e2e/test_align_once.py -q
"""
import os
import re

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_story_where_parted import _parted  # noqa: E402

LATER = 1.7
SHIFTS = """() => { const s = window.__sv.state(), off = Object.fromEntries(s.runs.map((r) => [r.id, r.timeOffset ?? 0]));
  return s.ws.tabs.flatMap((t) => t.plots).filter((p) => p.signals.length === 2)
    .map((p) => { const [a, b] = p.signals.map((x) => (x.tOffset ?? 0) + off[x.sig.split('/')[0]]); return Math.abs(a - b); }); }"""


def _run(path, later, dt, bias):
    """A loop flown through a few steps (nothing periodic: the delay is told); in B the rate q goes off from 35 s."""
    t = np.arange(0, 60, dt)
    r = np.random.default_rng(int(1 / dt))
    ref = np.select([t < 8, t < 20, t < 26, t < 31], [2.0, 5.0, 2.0, -3.0], 2.0)
    x = np.zeros_like(t)
    for k in range(1, t.size):
        x[k] = x[k - 1] + dt * (ref[k - 1] - x[k - 1]) / 1.2
    q = np.gradient(x, dt) + np.where(t > 35, bias * np.minimum(1, np.maximum(0, t - 35) / 2), 0)
    np.savetxt(path, np.c_[t + later, ref, x + r.normal(0, .02, t.size), q + r.normal(0, .05, t.size), 3 * (ref - x) + r.normal(0, .05, t.size)],
               delimiter=",", header="time,ref,x,q,cmd", comments="", fmt="%.5f")


def test_align_after_where_they_parted_shifts_once(pg):
    _run(os.path.join(pg.env["data"], "al_a.csv"), 0.0, 0.01, 0.0)
    _run(os.path.join(pg.env["data"], "al_b.csv"), LATER, 0.02, 4.0)
    _parted(pg, "al_a.csv", "al_b.csv")
    pg.get_by_role("button", name=re.compile("^Plot the ")).first.click()
    pg.wait_for_function(f"({SHIFTS})().length > 0")
    lined = pg.evaluate(SHIFTS)
    assert all(abs(d - LATER) < 0.05 for d in lined), lined                  # drawn lined up already
    pg.evaluate("window.__sv.setState({ panel: 'compare', panelChosen: true })")
    pg.locator(".cmp-shift-align").first.click()
    pg.wait_for_function("window.__sv.state().runs.some((r) => Math.abs(r.timeOffset ?? 0) > 1)")
    pg.wait_for_timeout(300)
    after = pg.evaluate(SHIFTS)
    assert all(abs(d - LATER) < 0.05 for d in after), after                  # still, not twice (3.4)
    pg.locator(".toast").get_by_role("button", name="Undo").last.click()
    pg.wait_for_function("window.__sv.state().runs.every((r) => !(r.timeOffset ?? 0))")
    pg.wait_for_timeout(300)
    assert np.allclose(pg.evaluate(SHIFTS), lined)
