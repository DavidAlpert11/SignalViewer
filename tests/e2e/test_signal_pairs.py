"""TR19: operations on several signals at once - Two signals ▸ Pairs (A_i − B_i for every pair, named by the pair,
one group, one Undo), and a selection's own operations in Ctrl+K (A − B of two, the pairs of two files, the
magnitude and the RMS across them)."""
import os

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg  # noqa: E402,F401


def _files(d):
    t = np.arange(0, 10, 0.1)
    for name, k in (("pr_a.csv", 1.0), ("pr_b.csv", 2.0)):
        with open(os.path.join(d, name), "w") as f:
            f.write("Time,IMU.x,IMU.y,IMU.z\n")
            for x in t:
                f.write(f"{x:.2f},{k * x:.3f},{k * 2 * x:.3f},{k * 3:.3f}\n")


def _ids(pg, run):
    return pg.evaluate("n => window.__sv.state().runs.find(r => r.name === n).signals.map(s => s.id)", run)


def _derived(pg):
    return pg.evaluate("() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).map(s => s.name)")


def _in_plots(pg):
    return pg.evaluate("() => window.__sv.state().ws.tabs.flatMap(t => t.plots.flatMap(p => p.signals.map(s => s.sig))).filter(s => s.startsWith('derived/')).length")


def test_pairs_in_the_panel_and_a_selection_in_ctrl_k(pg):
    _files(pg.env["data"])
    open_files(pg, "pr_a.csv", "pr_b.csv")
    a, b = _ids(pg, "pr_a.csv"), _ids(pg, "pr_b.csv")
    pg.click("[aria-label='Create signals']")
    pg.locator(".analysis select.kind-select").select_option("two")
    pg.locator(".pair-mode button", has_text="Pairs").click()
    # B chosen in another order: the names pair them (x with x)
    for side, ids in ((".pair-a", a), (".pair-b", list(reversed(b)))):
        pg.evaluate("ids => window.__sv.setState({ listSel: ids })", ids)
        pg.locator(f"{side} .msp-top .linklike", has_text="list").click()
    assert "3 pairs" in pg.locator(".pair-list").inner_text()
    before = _in_plots(pg)
    pg.get_by_role("button", name="Create signal", exact=True).click()
    pg.wait_for_function("() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).length === 3")
    names = _derived(pg)
    assert sorted(names) == ["pr_a − pr_b.x", "pr_a − pr_b.y", "pr_a − pr_b.z"], names
    pg.wait_for_function(f"() => (window.__sv.state().ws.tabs.flatMap(t => t.plots.flatMap(p => p.signals.map(s => s.sig))).filter(s => s.startsWith('derived/')).length) === {before + 3}")
    pg.keyboard.press("Escape")
    pg.locator(".plot").first.click()
    pg.keyboard.press("Control+z")                                       # one Undo takes the three off the plot
    pg.wait_for_function(f"() => window.__sv.state().ws.tabs.flatMap(t => t.plots.flatMap(p => p.signals.map(s => s.sig))).filter(s => s.startsWith('derived/')).length === {before}")
    # a selection of two in Ctrl+K: A − B in one step; of six: the pairs of the two files, magnitude, RMS
    pg.evaluate("ids => window.__sv.setState({ listSel: ids })", [a[0], b[0]])
    pg.keyboard.press("Control+k")
    pg.keyboard.type("IMU.x − IMU.x")
    pg.keyboard.press("Enter")
    pg.wait_for_function("() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).length === 4")
    pg.evaluate("ids => window.__sv.setState({ listSel: ids })", a + b)
    pg.keyboard.press("Control+k")
    pg.keyboard.type("RMS across the 6")
    pg.keyboard.press("Enter")
    pg.wait_for_function("() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).some(s => s.name.startsWith('rms('))")
    pg.keyboard.press("Control+k")
    pg.keyboard.type("Differences in pairs")
    assert "A − B (3 pairs)" in pg.locator(".pal-item").first.inner_text()   # the recordings by their tags (as the selection's right-click)
