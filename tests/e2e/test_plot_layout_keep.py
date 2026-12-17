"""LY (owner, 2026-12-16): a plot is removed from its own menu (the others keep their places; one Undo brings it
back), and a change of layout keeps every plot in its row and column (3 x 1 -> 3 x 2: the first column)."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, menu_item, open_files, pg, set_layout, sig  # noqa: E402,F401

TAB = "s.ws.tabs.find(t => t.id === s.ws.activeTab)"


LINES = [("Speed", 0), ("RPM", 0), ("Speed", 1), ("RPM", 1)]


def _fill(pg, n):
    """one line in each of the first n plots, in reading order (run_a's Speed, RPM, then run_b's)"""
    for k, (name, run) in enumerate(LINES[:n]):
        pg.keyboard.press(str(k + 1)); sig(pg, name, run).click()
        pg.wait_for_function(f"window.__sv.state().ws.tabs[0].plots[{k}].signals.length === 1")
    return S(pg, f"{TAB}.plots.slice(0, {n}).map(p => p.signals[0].sig)")


def _lines(pg):
    return S(pg, f"{TAB}.plots.map(p => p.signals.length ? p.signals[0].sig : '')")


def test_LY1_remove_this_plot_from_its_menu_and_undo(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    set_layout(pg, 2, 2)
    a, b, c, d = _fill(pg, 4)
    pg.locator(".plot").nth(1).locator(".plot-more").click()
    menu_item(pg, "Remove this plot")
    # 2 x 2 with lines in every plot, minus the top right -> the top left takes the whole row (LY4)
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); const t = {TAB}; return t.plots[0].colSpan === 2; }})()")
    assert pg.locator(".plot").count() == 3
    assert _lines(pg) == [a, "", c, d]
    pg.locator(".toast button:has-text('Undo')").click()
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); const t = {TAB}; return t.rows === 2 && t.cols === 2; }})()")
    assert _lines(pg) == [a, b, c, d]


def test_LY1_remove_from_ctrl_k_and_the_last_plot_stays_empty(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    set_layout(pg, 3, 1)
    a, b, c = _fill(pg, 3)
    pg.keyboard.press("2")
    pg.keyboard.press("Control+k"); pg.keyboard.type("Remove this plot"); pg.keyboard.press("Enter")
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); return {TAB}.rows === 2; }})()")
    assert _lines(pg) == [a, c]
    for _ in range(2):
        pg.locator(".plot").first.locator(".plot-more").click(); menu_item(pg, "Remove this plot")
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); const t = {TAB}; return t.plots.length === 1 && !t.plots[0].signals.length; }})()")
    assert pg.locator(".plot").count() == 1


def test_LY2_layout_change_keeps_rows_and_columns(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    set_layout(pg, 3, 1)
    a, b, c = _fill(pg, 3)
    set_layout(pg, 3, 2)
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); return {TAB}.plots.length === 6; }})()")
    # the three stay in the first column; the new column is empty
    assert _lines(pg) == [a, "", b, "", c, ""]
    # the layout chooser says before the click what a smaller layout would remove
    pg.click(".stage-bar .layout-btn")
    pg.locator(".gridpick-cells button[aria-label='1 × 1']").hover()
    assert "2 plots with signals" in pg.locator(".gridpick-drops").inner_text()
    pg.locator(".gridpick-cells button[aria-label='3 × 1']").hover()
    assert pg.locator(".gridpick-drops").count() == 0
    pg.locator(".gridpick-cells button[aria-label='3 × 1']").click()
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); return {TAB}.plots.length === 3; }})()")
    assert _lines(pg) == [a, b, c]


def test_LY3_empty_plot_beside_and_one_recordings_lines_out(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    a, = _fill(pg, 1)
    pg.locator(".plot").first.locator(".plot-more").click()
    menu_item(pg, "Beside it")                         # (DS2: This plot ▸ Add an empty plot: Beside it / Below it)
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); const t = {TAB}; return t.cols === 2 && t.active === 1; }})()")
    assert _lines(pg) == [a, ""]
    # two recordings in the first plot: the lines of one go, the other's stay
    pg.keyboard.press("1"); sig(pg, "Speed", 1).click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 2")
    pg.locator(".plot").first.locator(".plot-more").click()
    pg.locator(".menu.ctx button[data-cmd='plot-lines']").hover()   # (DS2: Its lines ▸ Remove the lines of)
    pg.locator(".menu.ctx.sub .menu-head", has_text="Remove the lines of").wait_for()
    pg.locator(".menu.ctx.sub button[data-cmd='plot-reclines']", has_text="run_b").last.click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    assert _lines(pg) == [a, ""]
