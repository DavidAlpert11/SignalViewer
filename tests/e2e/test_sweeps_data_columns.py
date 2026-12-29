"""The owner's spec of 2026-11-02 for the Sweeps steps Data and Columns: tables apart, a merge that
makes a new table (join on keys, a source column), Continue with, a saved study keeping its tables;
the Columns step's condition cards (a search, +N more, All / None, a range), the runs "n of m", new
columns with completion and a preview, a Template saved to a file and loaded with its summary; the
side panel folded in a narrow window."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from columns_ui import good, part, set_kind  # noqa: E402
from test_sweeps_flow import _files  # noqa: E402
from test_features import env, goto_folder, pg, save_as  # noqa: E402,F401
from test_sweeps_flow import _add_ready, _holding, _panel, _ranking, _tab  # noqa: E402
from test_sweeps_flow import _bar_menu, _close_studies, _fresh, _open_table, _step, _to_sweeps  # noqa: E402


def _add_table(pg, folder, name, n):
    _add_ready(pg)                                              # on the strip: read and joined at once, a chip each
    goto_folder(pg, str(folder))
    pg.locator(".dialog .fs-row", has_text=name).click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function(f"document.querySelectorAll('.tp-chip').length === {n}", timeout=20000)


def test_join_on_keys_continue_with_and_reopen(pg, tmp_path):
    (tmp_path / "sim.csv").write_text("gain,wind,roll\n" + "".join(f"{g},{w},{g * 0.1 + w}\n" for g in (1, 2, 3) for w in (0, 5)))
    (tmp_path / "hw.csv").write_text("gain,wind,roll,energy\n" + "".join(f"{g},{w},{g * 0.2 + w},{10 * g + w}\n" for g in (1, 2) for w in (0, 5)))
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "sim.csv")
    _add_table(pg, tmp_path, "hw.csv", 2)
    # side by side on key columns: Data's merge card, in sight with two tables
    pg.locator(".sw-merge").wait_for()
    # FIN-1 A1: put together already on the way in - said, and not offered a second time (it made "(2)")
    pg.wait_for_selector(".sw-merge-made:has-text('sim + hw')")
    assert pg.locator(".sw-merge-go").is_disabled()
    pg.locator(".sw-merge input[value=join]").check()
    boxes = pg.locator(".tp-merge-tables input")
    boxes.nth(0).uncheck()
    assert "Tick two tables" in pg.locator(".sw-merge").inner_text()
    boxes.nth(0).check()
    for key in ("gain", "wind"):
        pg.locator(".sw-join-keys .sw-pill", has_text=key).click()
    pg.wait_for_selector(".sw-merge-preview:has-text('6 rows')")                 # an outer join: every key once
    pg.locator(".sw-merge-go").click()
    pg.wait_for_function("document.querySelector('.sw-tbl-pill.on').innerText.includes('sim + hw (2)')")   # it is on the screen, Details closed
    pg.locator(".tp-details-btn").click()
    pg.wait_for_function("document.querySelectorAll('.sw-table-item').length === 4")
    # shown at once (UR11: in the Tables list - the copy beside the Table / Parallel tabs is gone)
    assert "sim + hw (2)" in pg.locator(".sw-table-item").nth(3).inner_text()
    # SF-1: the merged table is the one worked on at once, its row marked and its name on the tab (it was only shown)
    pg.wait_for_function("document.querySelectorAll('.sw-table-item')[3].classList.contains('used')")
    pg.wait_for_function("document.querySelector('.sw-tbl-pill.on').innerText.includes('sim + hw (2)')")
    pg.wait_for_function("document.querySelector('footer.status').innerText.includes('6 runs · 5 columns')")
    _step(pg, "roles")
    pg.wait_for_selector(".sw-goal-table tr[data-col='roll [hw.csv]'][data-role='output']")
    # saved and opened again: every table, the merged one in use
    _bar_menu(pg, "Study", "Save the study")
    save_as(pg, "joined.svsweep")
    pg.wait_for_selector(".toast:has-text('Saved')")
    pg.locator(".sw-pills .sw-tbl-pill.on .x").click()
    pg.wait_for_selector(".sw-welcome")
    _bar_menu(pg, "Open", "Open a saved study")                           # W16: from Open ▾ (selector change by L8)
    goto_folder(pg, pg.env["out"])
    pg.locator(".dialog .fs-row", has_text="joined.svsweep").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".sw-steps")
    # the opening is over: its tables come one after the other, and the last one used is shown at the end
    pg.wait_for_function("document.querySelector('.sw-tbl-pill.on')?.innerText.includes('sim + hw (2)') && window.__svSweeps.idle()")
    _step(pg, "raw")
    if pg.locator(".tp-details-btn").get_attribute("aria-expanded") == "false":      # (Details are as they were left)
        pg.locator(".tp-details-btn").click()
    pg.wait_for_function("document.querySelectorAll('.sw-table-item').length === 4")
    assert "used" in pg.locator(".sw-table-item").nth(3).get_attribute("class").split()


def test_source_column_and_closing_tables(pg):
    _fresh(pg)
    ex = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "sweeps"))
    _add_table(pg, ex, "drone_tuning_refine.csv", 2)
    pg.locator(".sw-merge input[value=concat]").check()
    pg.locator(".sw-source-name").fill("version")
    pg.locator(".sw-merge-go").click()
    pg.wait_for_function("document.querySelector('.sw-tbl-pill.on').innerText.includes('drone_tuning + drone_tuning_refine (2)')")
    from test_sweeps_flow import _tab
    _tab(pg, "runs")
    pg.wait_for_selector(".sw-raw th:has-text('version')")
    # closing the table in use: the next steps go on with another
    pg.locator(".tp-details-btn").click()
    pg.wait_for_function("document.querySelectorAll('.sw-table-item').length === 4")
    assert pg.locator(".tp-details table").count() == 1                            # the tables once (G14)
    pg.locator(".sw-table-item").nth(0).locator("button[aria-label^='Remove']").click()
    pg.wait_for_function("document.querySelectorAll('.sw-table-item').length === 3")
    assert pg.locator(".sw-pills .sw-tbl-pill").count() >= 1


def test_condition_cards_runs_and_range(pg):
    _fresh(pg)
    _step(pg, "roles")
    part(pg, "scenarios")
    card = pg.locator(".sw-cond-card", has_text="scenario_wind_mps")
    card.locator("summary").click()
    total = pg.locator(".ec-runs").inner_text()                                     # T2: the answer on top
    card.locator(".sw-pill").first.click()                                          # one value out
    pg.wait_for_function("document.querySelector('.ec-runs').innerText.includes(' of ')")
    runs = pg.locator(".ec-runs").inner_text()
    assert runs.endswith(f"of {total}")
    assert " of " in card.locator("summary").inner_text()
    pg.locator(".topbar button[aria-label='Undo']").click()
    pg.wait_for_function("!document.querySelector('.ec-runs').innerText.includes(' of ')")


def test_new_column_completion_preview_and_edit(pg):
    _fresh(pg)
    _step(pg, "roles")
    part(pg, "new").locator(".btn", has_text="Add").click()
    ed = pg.locator(".sw-derived-editor")
    ed.locator("input").first.fill("energy_x2")
    f = ed.locator("input[role=combobox]")
    f.click(); f.type("energ")
    pg.wait_for_selector(".sw-complete-list li:has-text('energy_wh')")
    f.press("Tab")
    assert f.input_value() == "energy_wh"
    f.type(" * 2")
    pg.wait_for_selector(".sw-formula-ok:has-text('First run')")
    f.fill("nope + 1")
    pg.wait_for_selector(".sw-derived-editor .sw-warn:has-text('nope')")
    f.fill("energy_wh * 2")
    pg.wait_for_selector(".sw-formula-ok")
    ed.locator(".btn", has_text="Add the column").click()
    pg.wait_for_selector(".sw-derived b:has-text('energy_x2')")
    # changed: renamed in place
    pg.locator(".sw-derived button[aria-label^='Change']").click()
    pg.locator(".sw-derived-editor input").first.fill("energy_double")
    pg.locator(".sw-derived-editor .btn", has_text="Save the column").click()
    pg.wait_for_selector(".sw-derived b:has-text('energy_double')")


def test_template_file_saved_and_loaded_with_its_summary(pg, tmp_path):
    _fresh(pg)
    _step(pg, "roles")
    set_kind(pg, "ki_roll", "hold")
    _files(pg, "The template to a file…")
    save_as(pg, "drone_tpl.json")
    pg.wait_for_selector(".toast:has-text('drone_tpl.json')")
    assert os.path.isfile(os.path.join(pg.env["out"], "drone_tpl.json"))
    pg.locator(".sw-reset-roles").click()
    pg.wait_for_function("document.querySelector(\".sw-goal-table tr[data-col='ki_roll'][data-role='param']\") !== null")
    _files(pg, "A template from a file…")
    goto_folder(pg, pg.env["out"])
    pg.locator(".dialog .fs-row", has_text="drone_tpl.json").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".toast:has-text('Template applied:'):has-text('columns matched')")
    pg.wait_for_function("document.querySelector(\".sw-goal-table tr[data-col='ki_roll'][data-role='hold']\") !== null")


def test_a_text_column_is_a_scenario(pg):
    """S1: if() with text answers makes a text column - a scenario, with its own card and values."""
    _fresh(pg)
    _step(pg, "roles")
    part(pg, "new").locator(".btn", has_text="Add").click()
    ed = pg.locator(".sw-derived-editor")
    ed.locator("input").first.fill("gust")
    ed.locator("input[role=combobox]").fill('if(scenario_wind_mps > 4, "strong", "mild")')
    pg.wait_for_selector(".sw-formula-ok:has-text('a text column')")
    assert ed.locator("[role=radiogroup][aria-label='Use as']").count() == 0      # text: a scenario by itself
    ed.locator(".btn", has_text="Add the column").click()
    part(pg, "scenarios")
    card = pg.locator(".sw-cond-card", has=pg.locator("summary [title='gust']"))    # not the example's own scenario_gusts
    card.wait_for()
    card.locator("summary").click()
    card.locator(".sw-pill", has_text="mild").wait_for()
    assert card.locator(".sw-pill", has_text="strong").count() == 1


def test_table_tools_keep_runs_name_unit_drop_unused_and_undo(pg):
    """S2: the table's own tools are steps of the study - the runs kept by a condition ("n of m"), a
    column's shown name and unit, every Not used column dropped - each undone with Undo."""
    _fresh(pg)
    _step(pg, "roles")
    tools = part(pg, "tools").locator(".sw-table-tools")
    lead = pg.locator(".ec-runs")
    total = lead.inner_text()
    f = tools.locator("label", has_text="Keep only the runs where").locator("input")
    f.fill("scenario_wind_mps > 0"); f.press("Enter")
    pg.wait_for_function("document.querySelector('.ec-runs').innerText.includes(' of ')")
    assert lead.inner_text().endswith(f"of {total}")
    pg.locator(".topbar button[aria-label='Undo']").click()
    pg.wait_for_function("!document.querySelector('.ec-runs').innerText.includes(' of ')")
    # a shown name and unit
    tools.locator("select[aria-label='Column']").first.select_option("energy_wh")
    tools.locator("input[aria-label='Shown as']").fill("energy")
    tools.locator("input[aria-label='Unit']").fill("Wh")
    tools.locator(".sw-tt-group").filter(has=pg.locator("input[aria-label='Shown as']")).locator(".btn", has_text="Apply").click()
    tools.locator(".sw-tt-item", has_text="energy [Wh]").wait_for()
    # every Not used column out, then back
    drop = tools.locator(".btn", has_text="Drop every Not used")
    if drop.is_enabled():
        drop.click()
        tools.locator(".btn", has_text="Bring back the dropped").wait_for()
        pg.locator(".topbar button[aria-label='Undo']").click()
        tools.locator(".btn", has_text="Bring back the dropped").wait_for(state="detached")


def test_a_narrow_window_keeps_results_whole(pg):
    """T: Results has no side panel - in a narrow window the good places come under the picture, nothing is cut."""
    _fresh(pg)
    pg.set_viewport_size({"width": 820, "height": 700})
    try:
        pg.locator(".sw-step-btn[data-flow=results]").click()
        pg.wait_for_selector(".fr-results .fr-answer")
        assert pg.evaluate("document.querySelector('.app').scrollWidth") <= 820
    finally:
        pg.set_viewport_size({"width": 1440, "height": 900})


def test_goal_rows_edited_together_and_the_column_search(pg):
    """The Goal step: Ctrl / Shift choose several rows, the bar sets their limits (a value or a % of
    each one's range) and what to optimize; a new column says "new" until touched; a column chosen by
    typing part of its name."""
    from test_sweeps_flow import _more
    _fresh(pg)
    _step(pg, "roles")
    part(pg, "new").locator(".btn", has_text="Add").click()
    ed = pg.locator(".sw-derived-editor")
    ed.locator("input").first.fill("energy_x2")
    ed.locator("input[role=combobox]").fill("energy_wh * 2")
    pg.wait_for_selector(".sw-formula-ok")
    ed.locator(".btn", has_text="Add the column").click()
    _step(pg, "goals")
    pg.wait_for_selector(".sw-goal-table tr[data-col='energy_x2'] .sw-new")
    name = lambda c: pg.locator(f".sw-goal-table tr[data-col='{c}'] td.sw-col-name")
    name("roll_error_deg").click()
    name("energy_wh").click(modifiers=["Shift"])
    n = pg.locator(".sw-goal-table tr.sw-sel").count()
    assert n >= 2 and pg.locator(".sw-bulk").count() == 1
    pg.locator(".sw-bulk select[aria-label='Value or % of range']").select_option("pct")
    pg.locator(".sw-bulk input[aria-label^='At most']").fill("50")
    pg.locator(".sw-bulk .btn", has_text="Apply").click()
    pg.wait_for_function(f"document.querySelectorAll('.sw-goal-table .sw-limit-met').length >= {n}")
    v = float(good(pg, "roll_error_deg").locator("input[aria-label='roll_error_deg at most']").input_value())
    lo, hi = [float(x) for x in pg.locator(".sw-goal-table tr[data-col='roll_error_deg'] td.sw-range-cell").inner_text().replace("–", " ").split()]
    assert abs(v - (lo + hi) / 2) < (hi - lo) * 0.01                                # half of its own range
    # the column search: "roll err" finds roll_error_deg
    _more(pg)
    pg.locator(".sw-goal-part .btn", has_text="+ condition").click()
    box = pg.locator(".sw-cond").last.locator("input[aria-label='Column']")
    box.click(); box.fill("over pct")
    pg.wait_for_selector(".sw-complete-list li:has-text('overshoot_pct')")
    assert "results" in pg.locator(".sw-complete-list li").first.inner_text().lower()
    box.press("Enter")
    pg.wait_for_function("[...document.querySelectorAll(\".sw-cond input[aria-label='Column']\")].at(-1)?.value === 'overshoot_pct'")


def test_show_holds_and_the_ticked_ones_run_again(pg):
    """Which combinations are shown (All / Holds / Fail / a group) - Holds first, the table and the lines alike; the ones
    ticked are counted on a line of their own: Export the runs, or Run them, which adds the Run step with the list."""
    from test_sweeps_flow import _the_goal
    _fresh(pg)
    _the_goal(pg)
    _step(pg, "raw")
    sel = pg.locator(".sw-show select")
    pg.wait_for_selector(".sw-sets-table tbody tr")
    assert sel.input_value() == "all"                                            # T3: those that fail are drawn too, dashed
    sel.select_option("holds")
    pg.wait_for_function("!document.querySelector('.sw-sets-table tbody tr:not(.holds)')")
    holds = pg.locator(".sw-sets-table tbody tr").count()
    sel.select_option("all")
    pg.wait_for_function(f"document.querySelectorAll('.sw-sets-table tbody tr').length > {holds}")
    shown_all = pg.locator(".sw-plotbar .sw-count").inner_text()
    sel.select_option("fail")
    pg.wait_for_function(f"document.querySelector('.sw-plotbar .sw-count').innerText !== {shown_all!r}")
    sel.select_option("holds")
    _step(pg, "results")
    pg.locator(".sw-sets-table tbody tr").first.locator("input[type=checkbox]").check()
    line = pg.locator(".sw-ticked")
    assert "1 ticked" in line.inner_text() and line.locator(".sw-export-ticked").count() == 1
    assert line.locator(".sw-run-ticked").count() == 0                             # T3.8: a ready table has no button that runs
    _tab(pg, "next")                                                               # Run more from the app: the ticked wait there
    pg.wait_for_selector(".sw-flow[data-flow=next] .sw-rerun li")
    assert "(1)" in pg.locator(".sw-rerun h3").inner_text()
    pg.locator(".sw-rerun li button[aria-label='Untick']").click()
    pg.wait_for_selector(".sw-rerun .hint:has-text('Nothing is ticked')")


def test_split_by_a_condition_and_the_best_set_per_value(pg):
    """Split by: a condition's values studied apart - Columns' toggle, the bar above the results
    (All together | each value), the best set per value."""
    from test_sweeps_flow import _tab, _the_goal
    _fresh(pg)
    _step(pg, "roles")
    part(pg, "scenarios")
    card = pg.locator(".sw-cond-card", has_text="scenario_payload_kg")
    card.locator("summary").click()
    card.locator(".sw-split-toggle input").check()
    _the_goal(pg)
    _step(pg, "results")
    together = _holding(pg)
    _panel(pg, "scenario_payload_kg by itself")
    bar = pg.locator(".sw-split-bar")
    bar.wait_for()
    # the table of the good places has a column a limit: wider than its card it scrolls there, never out of the window
    wide = pg.evaluate("(() => { const c = document.querySelector('.pl-card').getBoundingClientRect(), w = document.querySelector('.pl-card .pl-wrap').getBoundingClientRect(); return [w.left - c.left, c.right - w.right]; })()")
    assert min(wide) >= 0 and pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), wide
    values = bar.locator(".sw-pill").all_inner_texts()
    assert values[0] == "All together" and len(values) >= 3
    bar.locator(".sw-pill").nth(1).click()
    pg.wait_for_function("document.querySelector('.sw-split-bar .sw-pill.on').innerText !== 'All together'")
    pg.wait_for_function(f"+document.querySelector('.sw-answer-n').innerText.split(' ')[0].replace(/,/g, '') >= {together}")
    bar.locator(".linklike", has_text="Best combination per value").click()
    pg.wait_for_function(f"document.querySelectorAll('.sw-split-table tbody tr').length === {len(values)}")
    # a group of each value: the sets that hold for it, a colour each
    groups = "(window.__svSweeps.doc().view.groups || []).length"
    groups_before = pg.evaluate(groups)
    pg.locator(".sw-split-groups").click()
    pg.wait_for_function(f"{groups} === {groups_before + len(values) - 1}")
    # a set chosen for this value: ticked with it
    pg.locator(".fr-back").click()
    _ranking(pg)
    pg.locator(".sw-sets-table tbody tr").first.locator("input[type=checkbox]").check()
    pg.wait_for_selector(".sw-ticked:has-text('1 ticked')")
    _panel(pg, "scenario_payload_kg by itself")
    if not pg.locator(".sw-split-table").count():
        pg.locator(".sw-split-bar .linklike", has_text="Best combination per value").click()
    pg.locator(".sw-split-table tbody tr").first.click()
    pg.wait_for_function("document.querySelector('.sw-split-bar .sw-pill.on').innerText === 'All together'")
    _tab(pg, "next")
    pg.wait_for_selector(".sw-rerun li:has-text('for scenario_payload_kg = ')")
    # the export: its parameters with the combinations of that value only
    pg.locator(".sw-rerun .btn", has_text="Export the ticked").click()
    pg.locator(".menu.ctx button", has_text="Every scenario").click()
    save_as(pg, "split_rerun.csv")
    pg.wait_for_selector(".toast:has-text('split_rerun.csv')")
    import csv
    rows = list(csv.DictReader(open(os.path.join(pg.env["out"], "split_rerun.csv"))))
    assert rows and len({r["scenario_payload_kg"] for r in rows}) == 1


def test_next_runs_budget_shared_by_mode(pg):
    from test_sweeps_flow import _tab, _the_goal
    _fresh(pg)
    _the_goal(pg)
    _step(pg, "results")
    _tab(pg, "next")
    pg.locator(".sw-next-side select[aria-label='Share the budget']").select_option("manual")
    shares = pg.locator(".sw-share")
    assert shares.count() >= 2
    for i in range(shares.count()):
        shares.nth(i).fill("2")
    budget = pg.locator(".sw-next-side input[type=number]").first
    assert budget.is_disabled() and budget.input_value() == str(2 * shares.count())
    pg.locator(".sw-next-side .btn", has_text="Suggest").click()
    pg.wait_for_selector(".sw-next-main .sw-table tbody tr")
    assert pg.locator(".sw-next-main .sw-table tbody tr").count() <= 2 * shares.count()
