"""SX4 (owner, 2026-12-13: "changes of values by a formula: deg -> rad, sin, cos, the mean of colA and colB"): Table
tools opens with *New column from a formula* - a column and a one-click transform fill the one editor; the mean of
several columns too; a column's axis menu leads to the same editor. *Correct one cell* is last, folded."""
import re

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_flow import _fresh, _idle, _step  # noqa: E402


def _tools(pg):
    if not pg.locator(".ec-part[data-part=tools]").count():
        pg.locator(".ec-more").click()
        pg.locator(".menu.ctx [data-cmd=sw-all-tools]").click()
        pg.locator(".menu.ctx button", has_text=re.compile("Table tools|כלי טבלה")).click()
    return pg.locator(".sw-table-tools")


def test_a_transform_and_the_mean_of_several(pg):
    _fresh(pg)
    _step(pg, "roles")
    tools = _tools(pg)
    # the first entry is the formula; the cell correction is the last part, folded
    groups = tools.locator(":scope > .sw-tt-group")
    assert "sw-tt-formula" in groups.first.get_attribute("class")
    assert "sw-tt-cell" in groups.last.get_attribute("class") and not groups.last.evaluate("e => e.open")
    tools.locator(".sw-tt-formula select").select_option("roll_error_deg")
    tools.locator(".sw-pill[data-transform=deg2rad]").click()
    ed = tools.locator(".sw-derived-editor")
    assert ed.locator("input").first.input_value() == "roll_error_deg_rad"
    assert ed.locator("input[role=combobox]").input_value() == "deg2rad(roll_error_deg)"
    pg.wait_for_selector(".sw-derived-editor .sw-formula-ok")
    ed.locator(".sw-derived-save").click()
    pg.wait_for_selector(".sw-goal-table tr[data-col='roll_error_deg_rad']")
    # the mean of two columns: picked, the formula filled in
    tools.locator(".sw-pill[data-several=mean]").click()
    dlg = pg.locator(".dialog")
    dlg.locator("label.acheck", has_text="roll_error_deg").first.click()
    dlg.locator("label.acheck", has_text="overshoot_pct").click()
    dlg.locator(".dialog-foot .btn.primary").click()
    assert tools.locator(".sw-derived-editor input[role=combobox]").input_value() == "mean(roll_error_deg, overshoot_pct)"
    pg.wait_for_selector(".sw-derived-editor .sw-formula-ok")
    tools.locator(".sw-derived-save").click()
    pg.wait_for_selector(".sw-goal-table tr[data-col='mean_roll_error_deg_overshoot_pct']")
    _idle(pg)


def test_from_a_columns_axis_menu(pg):
    _fresh(pg)
    _step(pg, "raw")                                            # the lines are Data's
    pg.wait_for_selector(".pp-axis-name")
    _idle(pg)
    pg.locator(".pp-axis-name").nth(1).click()
    name = pg.locator(".sw-axis-menu h3").inner_text()
    pg.locator(".sw-axis-menu .sw-axis-formula").click()
    pg.wait_for_selector(".sw-table-tools[open] .sw-derived-editor")
    assert name in pg.locator(".sw-table-tools .sw-derived-editor input[role=combobox]").input_value()


def test_table_tools_in_hebrew(pg):
    import os
    from test_features import set_language
    _fresh(pg)
    set_language(pg, "he")
    _step(pg, "roles")
    tools = _tools(pg)
    tools.locator(".sw-tt-formula .sw-pill[data-transform=wrap180]").click()
    assert "wrap180(" in tools.locator(".sw-derived-editor input[role=combobox]").input_value()
    assert pg.evaluate("document.documentElement.dir") == "rtl"
    if os.environ.get("SV_SHOTS"):
        tools.scroll_into_view_if_needed()
        pg.screenshot(path=os.path.join(os.environ["SV_SHOTS"], "sx4_tools_he.png"))
