"""WP-D2 (owner, 2026-12-21: "should look like the contourf with x-y-z in Recordings"): contours as a chart of the
Sweeps Charts beside Points - added at once from *Add chart ▾*, Recordings' drawing and Bands control, the first two
parameters and the goal by default, the other parameters held at the best set and said, the best set starred, the
conditions' boundary dashed; *Others ▾* frees them (every set) or holds one at a chosen value."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_flow import _fresh, _step, _tab, _the_goal  # noqa: E402

PANE = ".sw-pane[data-kind='contour']"


def _held(pg):
    return pg.locator(f"{PANE} .sw-contour").get_attribute("data-held")


def test_contours_beside_points_held_at_the_best_set(pg):
    _fresh(pg)
    _the_goal(pg)
    _step(pg, "results")
    pg.wait_for_selector(".sw-table tbody tr")
    _tab(pg, "charts")
    pg.wait_for_selector(".sw-desk .sw-pane")
    pg.locator(".sw-desk-bar .sw-add-kind").click()                       # a chart of a kind, at once
    kinds = pg.locator(".menu.ctx button").all_inner_texts()
    assert kinds.index("Contours (X-Y-Z)") == kinds.index("Points") + 1     # beside the points
    pg.locator(".menu.ctx button", has_text="Contours (X-Y-Z)").click()
    pg.wait_for_selector(f"{PANE} .sw-contour[data-points] canvas", timeout=30000)
    pane = pg.locator(PANE)
    # the first two parameters on the axes, the goal as the colour, the third parameter held at the best set
    fields = pane.locator(".sw-pane-fields > label > select")              # Group, then X, Y and the colour
    axes = [fields.nth(i).input_value() for i in (1, 2, 3)]
    assert axes == ["kp_roll", "ki_roll", "#goal"], axes
    held = _held(pg)
    assert held.startswith("filter_hz="), held
    box = pg.locator(f"{PANE} .sw-contour")
    assert box.get_attribute("data-best") == "1" and box.get_attribute("data-edge") == "1"
    at_best = int(box.get_attribute("data-points"))
    # the value under the mouse, as in Recordings
    pane.scroll_into_view_if_needed()
    c = pg.locator(f"{PANE} .contour-wrap canvas").bounding_box()
    pg.mouse.move(c["x"] + c["width"] * 0.45, c["y"] + c["height"] * 0.5)
    pg.wait_for_selector(f"{PANE} .contour-hover")
    assert "kp_roll" in pg.locator(f"{PANE} .contour-hover").inner_text()
    pg.screenshot(path="/tmp/wpd_contour.png", clip=pane.bounding_box())
    # Recordings' Bands control
    pane.locator("select.sw-contour-levels").select_option("5")
    pg.wait_for_function(f"window.__svSweeps.doc().view.desk.panes.some((p) => p.kind === 'contour' && p.levels === 5)")
    # Others ▾: every set (each cell the mean) - more runs in the grid
    pane.locator(".sw-contour-others summary").click()
    pane.locator(".sw-contour-others label", has_text="every combination").click()
    pg.wait_for_function(f"document.querySelector(\"{PANE} .sw-contour\").dataset.held === 'all'")
    pg.wait_for_function(f"+document.querySelector(\"{PANE} .sw-contour\").dataset.points > {at_best}")
    # ... or held at a value chosen for it
    pane.locator(".sw-contour-others label", has_text="at the best combination").click()
    pick = pane.locator(".sw-contour-held[data-param='filter_hz'] select")
    other = [v for v in pick.locator("option").evaluate_all("os => os.map((o) => o.value)") if v and f"filter_hz={v}" != held][0]
    pick.select_option(other)
    pg.wait_for_function(f"document.querySelector(\"{PANE} .sw-contour\").dataset.held.startsWith('filter_hz={other}')")
    # Hebrew and the dark theme: the same chart, its words in Hebrew
    pg.evaluate("window.__sv.setState({ lang: 'he', theme: 'dark' })")
    pg.wait_for_selector(f"{PANE} .sw-contour canvas")
    pg.screenshot(path="/tmp/wpd_contour_he_dark.png", clip=pg.locator(PANE).bounding_box())
