"""LY4 (audit, 2026-12-16): the everyday actions - a line to a new plot, Show all for one plot, a double-click on a
plot's header maximises it, a file's lines out of this tab only, closing a file says what went (Undo opens it again),
Show B instead of A, hide a recording everywhere, the recordings' order (who is A), a plot over a whole row (kept in
a session, drawn so in a report), and actions on several selected plots - each one Undo.

    python -m pytest tests/e2e/test_everyday_actions.py -q
"""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import (S, clear_everything, env, goto_folder, menu_item, open_files, pg, save_as,  # noqa: E402,F401
                           set_layout, sig)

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


def _shot(pg, name):
    """SV_SHOTS=<folder>: a picture of the screen for the owner (not needed by the test)"""
    if os.environ.get("SV_SHOTS"):
        pg.wait_for_timeout(800)
        pg.screenshot(path=os.path.join(os.environ["SV_SHOTS"], f"ly4_{name}.png"))


def _undo(pg):
    pg.locator(".toast button:has-text('Undo')").last.click()


def _wait(pg, cond, timeout=10000):
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); const t = {TAB}; return {cond}; }})()", timeout=timeout)


def test_ly4_1_a_line_to_a_new_plot_beside_it_and_one_undo(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click(); sig(pg, "RPM").click()
    _wait(pg, "t.plots[0].signals.length === 2")
    pg.locator(".plot").first.locator(".chip", has_text="RPM").click(button="right")
    menu_item(pg, "Move to plot"); menu_item(pg, "New plot (beside this one)")
    _wait(pg, "t.cols === 2 && t.plots[1].signals.length === 1 && t.plots[0].signals.length === 1")
    assert S(pg, f"{TAB}.plots[1].signals[0].sig").endswith("/RPM")
    pg.keyboard.press("Control+z")
    _wait(pg, "t.plots.length === 1 && t.plots[0].signals.length === 2")


def test_ly4_2_3_show_all_for_one_plot_and_double_click_maximises(pg):
    open_files(pg, "run_a.csv")
    set_layout(pg, 1, 2)
    _fill(pg, 2)
    pg.evaluate("() => window.__sv.state().commit(ws => { ws.tabs[0].linkX = false; return ws; })")
    pg.locator(".plot").first.click(button="right", position={"x": 300, "y": 200})
    pg.locator(".menu.ctx button[data-cmd='plot-view']").hover()            # (DS2: in the plot's View ▸)
    assert pg.locator(".menu.ctx.sub button", has_text="Show all - this plot").count() == 1
    pg.keyboard.press("Escape")
    pg.evaluate("() => window.__sv.state().commit(ws => { ws.tabs[0].linkX = true; return ws; })")
    pg.locator(".plot").first.click(button="right", position={"x": 300, "y": 200})
    pg.locator(".menu.ctx button[data-cmd='plot-view']").hover()            # (DS2: in the plot's View ▸)
    assert pg.locator(".menu.ctx.sub button", has_text="every plot with the linked time axis").count() == 1
    pg.keyboard.press("Escape")
    # a double-click on the header's empty part: that plot alone, again: all of them
    pg.locator(".plot").nth(1).locator(".plot-head").dispatch_event("dblclick")
    pg.wait_for_function("window.__sv.state().soloPlot === true")
    assert S(pg, f"{TAB}.active") == 1
    pg.locator(".plot.active .plot-head").dispatch_event("dblclick")
    pg.wait_for_function("window.__sv.state().soloPlot === false")


def test_ly4_4_a_files_lines_out_of_this_tab_only(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    _wait(pg, "t.plots[0].signals.length === 1")
    pg.evaluate("() => window.__sv.state().commit(ws => { const t = JSON.parse(JSON.stringify(ws.tabs[0])); t.id = 'tab2'; "
                "t.name = 'Two'; t.plots.forEach((p, i) => p.id = 'p2_' + i); ws.tabs.push(t); return ws; })")
    pg.locator(".run-head").first.click(button="right")
    menu_item(pg, "Clear this file"); menu_item(pg, "out of this tab's plots only")
    _wait(pg, "!t.plots[0].signals.length && s.ws.tabs[1].plots[0].signals.length === 1")
    _undo(pg)
    _wait(pg, "t.plots[0].signals.length === 1")


def test_ly4_5_closing_a_file_says_what_went_and_undo_opens_it_again(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    set_layout(pg, 1, 2)
    _fill(pg, 1)
    pg.keyboard.press("2"); sig(pg, "Speed", 0).click()
    _wait(pg, "t.plots[1].signals.length === 1")
    pg.locator(".run-head", has_text="run_a").first.click(button="right")
    menu_item(pg, "Close this file")
    pg.locator(".toast", has_text="2 lines in 2 plots were removed").wait_for()
    _wait(pg, "!t.plots[0].signals.length && !t.plots[1].signals.length")
    _undo(pg)
    pg.wait_for_function("window.__sv.state().runs.some(r => r.name === 'run_a.csv')", timeout=20000)
    _wait(pg, "t.plots[0].signals.length === 1 && t.plots[1].signals.length === 1", timeout=20000)
    rid = S(pg, "s.runs.find(r => r.name === 'run_a.csv').id")
    assert S(pg, f"{TAB}.plots[0].signals[0].sig") == f"{rid}/Speed"


def test_ly4_6_show_b_instead_of_a_from_the_tab(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    a, b = S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => r.id)")
    set_layout(pg, 1, 2)
    _fill(pg, 2)                                   # run_a's Speed and RPM
    pg.locator(".tabs .tab").first.click(button="right")
    menu_item(pg, "Show"); menu_item(pg, "instead of")
    _wait(pg, f"t.plots.every(p => p.signals[0].sig.startsWith('{b}/'))")
    pg.locator(".toast", has_text="2 lines").wait_for()
    _undo(pg)
    _wait(pg, f"t.plots.every(p => p.signals[0].sig.startsWith('{a}/'))")


def test_ly4_7_hide_a_recording_everywhere_is_ui_only(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    a = S(pg, "s.runs.find(r => r.name === 'run_a.csv').id")
    _fill(pg, 1)
    ws = S(pg, "JSON.stringify(s.ws)")
    head = pg.locator(".run-head", has_text="run_a").first
    head.hover()                                  # the row's buttons show on hover
    head.locator(".rec-eye").click()
    pg.wait_for_function(f"window.__sv.state().hiddenRecs.includes('{a}')")
    pg.locator(".run-head.rec-hidden", has_text="run_a").wait_for()
    pg.locator(".plot .chip.rec-hidden").first.wait_for()
    _shot(pg, "hidden")
    assert S(pg, "JSON.stringify(s.ws)") == ws                # not a workspace change: nothing to undo, not saved
    pg.keyboard.press("Control+k"); pg.keyboard.type("Show recording again"); pg.keyboard.press("Enter")
    pg.wait_for_function("window.__sv.state().hiddenRecs.length === 0")
    assert pg.locator(".plot .chip.rec-hidden").count() == 0


def test_ly4_8_move_a_recording_up_makes_it_a_and_one_undo(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    tag = "n => window.__sv.state().runs.find(r => r.name === n).tag"
    assert pg.evaluate(tag, "run_a.csv") == "A" and pg.evaluate(tag, "run_b.csv") == "B"
    pg.locator(".run-head", has_text="run_b").first.click(button="right")
    menu_item(pg, "Move up")
    pg.wait_for_function(f"({tag})('run_b.csv') === 'A' && ({tag})('run_a.csv') === 'B'", timeout=10000)
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"({tag})('run_a.csv') === 'A' && ({tag})('run_b.csv') === 'B'", timeout=10000)


def test_ly4_9_remove_one_of_2x2_the_neighbour_spans_the_row_kept_in_a_session_and_a_report(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    set_layout(pg, 2, 2)
    a, b, c, d = _fill(pg, 4)
    pg.locator(".plot").nth(1).locator(".plot-more").click()
    menu_item(pg, "Remove this plot")
    _wait(pg, "t.rows === 2 && t.cols === 2 && t.plots[0].colSpan === 2")
    assert pg.locator(".plot").count() == 3
    assert _lines(pg) == [a, "", c, d]
    assert "span 2" in pg.locator(".plot").first.get_attribute("style")
    _undo(pg)
    _wait(pg, "!t.plots[0].colSpan && t.plots.length === 4")
    assert _lines(pg) == [a, b, c, d]
    pg.keyboard.press("Control+y")
    _wait(pg, "t.plots[0].colSpan === 2")
    _shot(pg, "span")

    # a report of the tab draws the plot across the row
    pg.evaluate("() => window.__sv.state().commit(ws => { ws.tabs[0].name = 'Drive'; "
                "ws.report = { title: 'R', intro: '', summary: '', lang: 'en', theme: 'light', scope: 'tab', doc: { text: '# R\\n\\n[[Drive]]' } }; return ws; })")
    pg.locator(".areas button[data-area=report]").click()
    pg.wait_for_function("(window.__sv.state().reportPreviewHtml || '').includes('span 2')", timeout=30000)
    pg.locator(".areas button[data-area=report]").click()
    pg.wait_for_selector(".plot")

    # saved in a session and opened again
    pg.keyboard.press("Control+s"); save_as(pg, "span")
    pg.wait_for_selector(".toast:has-text('Saved')")
    pg.evaluate("() => window.__sv.state().commit(ws => { ws.tabs[0].plots.forEach(p => { delete p.colSpan; }); return ws; })")
    _wait(pg, "!t.plots[0].colSpan")
    pg.keyboard.press("Control+Shift+O")
    goto_folder(pg, pg.env["out"])
    pg.locator(".dialog .dialog-body .fs-row", has_text="span.svsession").click(); pg.click(".dialog-foot .btn.primary")
    anyway = pg.locator(".dialog .btn", has_text="Open anyway")
    try:
        anyway.wait_for(timeout=3000); anyway.click()
    except Exception:
        pass
    _wait(pg, "t.plots[0].colSpan === 2", timeout=20000)
    pg.wait_for_function("document.querySelectorAll('.plot').length === 3")


def _select(pg, i, how="Control"):
    opts = {"button": 0, "ctrlKey": how == "Control", "shiftKey": how == "Shift", "bubbles": True}
    pg.locator(".plot").nth(i).locator(".plot-head").dispatch_event("mousedown", opts)


def test_ly4_10_select_three_plots_remove_them_and_one_undo_clear_two(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    set_layout(pg, 2, 2)
    a, b, c, d = _fill(pg, 4)
    pg.keyboard.press("1")
    _select(pg, 1); _select(pg, 3)
    pg.wait_for_function("window.__sv.state().plotSel.length === 3")
    assert pg.locator(".plot.multi-sel").count() == 3
    pg.locator(".plot").nth(1).locator(".plot-more").click()
    menu_item(pg, "Remove these 3 plots")
    _wait(pg, "t.plots.length === 1")
    assert _lines(pg) == [c]
    assert S(pg, "s.plotSel.length") == 0
    _undo(pg)
    _wait(pg, "t.plots.length === 4")
    assert _lines(pg) == [a, b, c, d]

    # clear the signals of two: Shift+click from the active plot makes a range
    pg.keyboard.press("1")
    _select(pg, 1, "Shift")
    pg.wait_for_function("window.__sv.state().plotSel.length === 2")
    pg.locator(".plot").first.locator(".plot-more").click()
    menu_item(pg, "Clear the signals of 2 plots")
    _wait(pg, "!t.plots[0].signals.length && !t.plots[1].signals.length")
    assert _lines(pg) == ["", "", c, d]
    pg.keyboard.press("Control+z")
    _wait(pg, "t.plots[0].signals.length === 1 && t.plots[1].signals.length === 1")
    # Esc clears the selection
    _select(pg, 2)
    pg.wait_for_function("window.__sv.state().plotSel.length >= 2")
    pg.keyboard.press("Escape")
    pg.wait_for_function("window.__sv.state().plotSel.length === 0")
