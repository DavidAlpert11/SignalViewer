"""IV4 (owner, 2026-12-17): join and link chosen files; a new file joins the plots.
- The links act on the ticked files: with A and B linked, C is left out of add / remove / new signals.
- A file opened after the plots were built gets their signals in one click (one Undo), with its edits and made signals.
- The Join offer asks: one recording in parts (the Join dialog, the set's files ticked - two of three joined) or runs of
  one system (nothing joined, not offered again). A joined recording takes a file in and lets one go."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import settings_section  # noqa: E402
from test_features import S, env, goto_folder, menu_item, open_files, pg, save_as, sig  # noqa: E402,F401
from test_join_visible import _csv  # noqa: E402

GROUPS = "window.__sv.state().runs.filter((r) => r.format === 'group')"
PLOT = "s.ws.tabs.find(t => t.id === s.ws.activeTab).plots[0].signals.map(x => x.sig)"


def _rid(pg, name):
    return S(pg, f"s.runs.find(r => r.name === '{name}').id")


def _plot(pg):
    return S(pg, PLOT)


def test_a_and_b_linked_leave_c_untouched(pg):
    open_files(pg, "run_a.csv", "run_b.csv", "run_c.csv")
    a, b, c = (_rid(pg, f"run_{x}.csv") for x in "abc")
    pg.locator(".link-toggle").click()
    pg.locator(".link-edits").click()
    # the list of files to tick opens from the line that says the links are on
    pg.locator(".link-set-btn").click()
    dlg = pg.locator(".pick-files")
    dlg.locator(f".pick-file[data-id='{c}'] input").uncheck()
    dlg.locator(".pick-files-go").click()
    pg.wait_for_function(f"JSON.stringify(window.__sv.state().ws.linkSet) === JSON.stringify(['{a}', '{b}'])")
    assert "2 of 3" in pg.locator(".link-set-btn").inner_text()
    # add: A's Speed brings B's, not C's
    sig(pg, "Speed", 0).click()
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); return {PLOT}.length === 2; }})()")
    assert sorted(_plot(pg)) == sorted([f"{a}/Speed", f"{b}/Speed"])
    # C's own line: alone (C is not linked); it stays when A's leaves (and with it B's)
    sig(pg, "Speed", 2).click()
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); return {PLOT}.length === 3; }})()")
    i = _plot(pg).index(f"{a}/Speed")
    pg.locator(".plot").first.locator(".chip").nth(i).locator(".rm").click()
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); return {PLOT}.length === 1; }})()")
    assert _plot(pg) == [f"{c}/Speed"]
    # a new signal from A is made for B only (Link operations)
    pg.evaluate(f"() => window.__sv.setState({{ listSel: ['{a}/RPM'], listSelUsed: false }})")
    pg.locator(".sig-wrap:has(.sig-pick:checked) .sig").first.click(button="right")
    pg.locator(".menu.ctx button[aria-haspopup=menu]", has_text="Create signal").first.hover()
    pg.locator(".menu.ctx button", has_text="Derivative").first.click()
    pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).length === 2", timeout=20000)
    srcs = S(pg, "s.runs.find(r => r.format === 'derived').signals.map(x => x.sources[0]).sort()")
    assert srcs == sorted([f"{a}/RPM", f"{b}/RPM"]), srcs


def test_a_file_opened_later_gets_the_plots_signals_in_one_click(pg):
    open_files(pg, "run_a.csv", "run_c.csv")
    a = _rid(pg, "run_a.csv")
    sig(pg, "Speed", 0).click()
    sig(pg, "RPM", 0).click()
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); return {PLOT}.length === 2; }})()")
    pg.locator(".link-toggle").click()
    undo0 = S(pg, "s.past.length")
    open_files(pg, "run_b.csv", clear=False)
    b = _rid(pg, "run_b.csv")
    toast = pg.locator(".toast", has_text="Add its 2 signals to the plots")
    toast.wait_for(timeout=20000)
    toast.locator("button", has_text="Add").first.click()
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); return {PLOT}.length === 4; }})()", timeout=20000)
    assert sorted(_plot(pg)) == sorted([f"{a}/Speed", f"{a}/RPM", f"{b}/Speed", f"{b}/RPM"])
    assert S(pg, "s.past.length") == undo0 + 1                       # one Undo
    pg.evaluate("document.activeElement && document.activeElement.blur && document.activeElement.blur()")
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); return {PLOT}.length === 2; }})()")
    # Always: a setting (Settings dialog), off by default
    assert S(pg, "s.addNewFiles") is False
    pg.evaluate("() => window.__sv.setState({ settingsOpen: true })")
    settings_section(pg, "work")
    pg.locator(".set-add-new button", has_text="Always").click()
    assert S(pg, "s.addNewFiles") is True


def _parts(d, stem):
    _csv(os.path.join(d, f"{stem}_6dof.csv"), ["Time", "lat", "lon", "alt"], 0, 300, lambda i: (32 + i * 1e-5, 34 + i * 1e-5, i * 0.3))
    _csv(os.path.join(d, f"{stem}_nav.csv"), ["Time", "nav_lat", "nav_lon"], 0, 300, lambda i: (32 + i * 1.1e-5, 34 + i * 0.9e-5))
    _csv(os.path.join(d, f"{stem}_ctl.csv"), ["Time", "cmd_q", "cmd_r"], 0, 300, lambda i: (i * 0.01, -i * 0.01))


def test_join_two_of_three_then_add_and_remove_one(pg):
    _parts(pg.env["data"], "flt5")
    open_files(pg, "flt5_6dof.csv", "flt5_nav.csv", "flt5_ctl.csv")
    ids = {x: _rid(pg, f"flt5_{x}.csv") for x in ("6dof", "nav", "ctl")}
    toast = pg.locator(".toast", has_text="look like they go together")
    toast.wait_for(timeout=30000)
    btns = toast.locator("button.btn").all_inner_texts()
    assert btns.index("One recording, in parts…") < btns.index("Runs of one system"), btns      # other names: parts first
    toast.locator("button", has_text="One recording, in parts").click()
    dlg = pg.locator(".join-dialog")
    dlg.wait_for()
    pg.wait_for_function("document.querySelectorAll('.join-dialog .join-file input:checked').length === 3", timeout=20000)
    dlg.locator(".join-file", has_text="flt5_ctl").locator("input").uncheck()
    pg.locator("[data-testid=join-go]").click()
    pg.wait_for_function(GROUPS + ".length === 1", timeout=20000)
    assert sorted(S(pg, "s.ws.recordingGroups[0].members")) == sorted([ids["6dof"], ids["nav"]])
    # Add a file to the recording… (the joined recording's row: it carries "2 files")
    pg.locator(".tree .run-head:not(.ugroups-head)").filter(has=pg.locator(".badge-fmt")).first.click(button="right")
    menu_item(pg, "Add a file to the recording")
    pf = pg.locator(".pick-files")
    pf.locator(f".pick-file[data-id='{ids['ctl']}'] input").check()
    pf.locator(".pick-files-go").click()
    pg.wait_for_function("window.__sv.state().ws.recordingGroups?.[0]?.members.length === 3", timeout=20000)
    # Remove this file from the recording (a file of it, in its menu)
    pg.locator(".rg-parts").click()
    part = pg.locator(".run-head.rg-part", has_text="flt5_ctl")
    part.wait_for()
    part.click(button="right")
    menu_item(pg, "Remove this file from the recording")
    pg.wait_for_function("window.__sv.state().ws.recordingGroups?.[0]?.members.length === 2", timeout=20000)
    assert ids["ctl"] not in S(pg, "s.ws.recordingGroups[0].members")


def test_runs_of_one_system_join_nothing_and_are_not_offered_again(pg):
    _parts(pg.env["data"], "flt6")
    open_files(pg, "flt6_6dof.csv", "flt6_nav.csv", "flt6_ctl.csv")
    toast = pg.locator(".toast", has_text="look like they go together")
    toast.wait_for(timeout=30000)
    toast.locator("button", has_text="Runs of one system").click()
    said = pg.locator(".toast", has_text="Nothing joined")
    said.wait_for()
    assert said.locator("button", has_text="Compare: where they parted").count() == 1
    assert S(pg, "(s.ws.recordingGroups || []).length") == 0
    assert S(pg, "(s.ws.notJoined || []).length") == 1 and S(pg, "s.joinHints.length") == 0
    said.locator("button[aria-label='Dismiss']").click()
    assert pg.locator(".mrj-chip").count() == 0
    # another file opened (the offer is looked for again): these are not offered again
    open_files(pg, "run_a.csv", clear=False)
    pg.wait_for_timeout(3000)
    assert pg.locator(".toast", has_text="look like they go together").count() == 0
    assert S(pg, "(s.ws.recordingGroups || []).length") == 0
    # the answer is kept with the session: saved, opened again - not asked again
    pg.keyboard.press("Control+s"); save_as(pg, "runs_answer")
    pg.wait_for_selector(".toast:has-text('Saved')")
    pg.evaluate("() => window.__sv.setState({ toasts: [] })")
    pg.keyboard.press("Control+Shift+O")
    goto_folder(pg, pg.env["out"])
    pg.locator(".dialog .dialog-body .fs-row", has_text="runs_answer.svsession").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("(window.__sv.state().ws.notJoined || []).length === 1 && window.__sv.state().busy === 0", timeout=30000)
    open_files(pg, "run_b.csv", clear=False)                     # the offer is looked for again
    pg.wait_for_timeout(3000)
    assert pg.locator(".toast", has_text="look like they go together").count() == 0
    assert pg.locator(".mrj-chip").count() == 0


def test_a_file_outside_the_link_set_is_told_and_linked_in_one_click(pg):
    open_files(pg, "run_a.csv", "run_c.csv")
    a, c = _rid(pg, "run_a.csv"), _rid(pg, "run_c.csv")
    sig(pg, "Speed", 0).click()
    sig(pg, "RPM", 0).click()
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); return {PLOT}.length === 2; }})()")
    pg.locator(".link-toggle").click()
    pg.locator(".link-set-btn").click()
    pg.locator(f".pick-files .pick-file[data-id='{c}'] input").uncheck()
    pg.locator(".pick-files .pick-files-go").click()
    pg.wait_for_function(f"JSON.stringify(window.__sv.state().ws.linkSet) === JSON.stringify(['{a}'])")
    undo0 = S(pg, "s.past.length")
    open_files(pg, "run_b.csv", clear=False)
    b = _rid(pg, "run_b.csv")
    toast = pg.locator(".toast", has_text="is not among the linked files")
    toast.wait_for(timeout=20000)
    assert "run_b.csv" in toast.inner_text()
    toast.locator("button", has_text="Link it and add its 2 signals").click()
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); return {PLOT}.length === 4; }})()", timeout=20000)
    pg.wait_for_function(f"(window.__sv.state().ws.linkSet || []).includes('{b}')")
    assert S(pg, "s.past.length") == undo0 + 1                       # one Undo: the link and the lines
    pg.evaluate("document.activeElement && document.activeElement.blur && document.activeElement.blur()")
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); return {PLOT}.length === 2 && !s.ws.linkSet.includes('{b}'); }})()")
