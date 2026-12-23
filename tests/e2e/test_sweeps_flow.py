"""Sweeps area, step by step: the raw results, cleaning the columns, scenarios and parameters, goals
(several, compared), the results (the parallel plot filtered as in HiPlot, keep / exclude, export),
the report of the process, and the plot alone. The example: a drone's roll controller - parameters
kp_roll, ki_roll, filter_hz; scenarios wind, payload, gusts; outputs roll error, overshoot, energy..."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, goto_folder, menu_item, pg, save_as, open_example  # noqa: E402,F401

# the steps by the names the tests use: "raw" is Data (the one parallel plot), "goals" / "clean" are parts of Columns and
# goal, "report" is Results with its journal unfolded (TR7: the report itself is the top row's)
NAV = {"raw": "raw", "clean": "roles", "roles": "roles", "goals": "roles", "results": "results", "report": "results"}


def _idle(pg):
    """W11: every answer asked for has arrived (the evaluate debounce included) - not a sleep."""
    pg.wait_for_function("window.__svSweeps && window.__svSweeps.idle()")


def _saved(pg):
    """W11: the autosave of the last change is written - before a reload."""
    _idle(pg)
    pg.wait_for_function("window.__svSweeps && window.__svSweeps.saved()")


def _to_sweeps(pg):
    pg.locator(".areas .area-btn", has_text="Sweeps").click()
    pg.wait_for_selector(".sw-welcome, .sw-study-wrap")


def _bar_menu(pg, button, item):
    """CC2: the area's Open / Study / Clear menus are one File ▾ in the top row (`button` names the old menu, kept
    for reading the tests); the study's resets are in its Clear ▸. H2: the templates are in the area's bar (Save ▾, and
    From a template… beside it)."""
    if item == "Templates…":
        pg.locator(".sa-open").click()
        pg.locator(".sa-row[data-save=from]").click()
        return
    if "as a template" in item:
        pg.locator(".sa-open").click()
        pg.locator(".sa-row[data-save=template]").click()
        return
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button").first.wait_for()
    if pg.locator(".menu.ctx > button", has_text=item).count() == 0:
        pg.locator(".menu.ctx button", has_text="Clear").first.hover()
    pg.locator(".menu.ctx button", has_text=item).first.click()


def _close_studies(pg):
    """Every study closed (its tab's ×): the welcome page."""
    while pg.locator(".sw-pills .sw-tbl-pill").count():
        n = pg.locator(".sw-pills .sw-tbl-pill").count()
        pg.locator(".sw-pills .sw-tbl-pill .x").first.click()
        pg.wait_for_function(f"document.querySelectorAll('.sw-pills .sw-tbl-pill').length === {n - 1}")
    pg.wait_for_selector(".sw-welcome")


def _merged_example(pg):
    """The example's two sweeps, each a table, merged into a third one the next steps work on."""
    _to_sweeps(pg)
    _close_studies(pg)
    pg.locator(".sw-examples").click(); pg.locator(".menu.ctx button", has_text="two sweeps, merged").click()
    pg.wait_for_selector(".sw-steps")
    pg.wait_for_function("document.querySelectorAll('.tp-chip').length === 2 && window.__svSweeps.doc().tables.length === 3")   # the merged one in use


def _fresh(pg):
    """The example, from the start: its first step, no goals, the guessed roles."""
    _to_sweeps(pg)
    if pg.locator(".sw-welcome").count():
        pg.locator(".sw-examples").click(); pg.locator(".menu.ctx button", has_text="Try an example").click()
    else:
        _bar_menu(pg, "Study", "Reset this table's settings")
    pg.wait_for_selector(".sw-steps")
    pg.wait_for_function("document.querySelector('.sw-step-btn.on').dataset.step === 'raw'")       # a ready table opens on Data


def _sweep_report(pg, name, fmt="HTML"):
    """COH-5: Sweeps' File ▾ ▸ Report… puts [[sweep]] in the one report document; the Report screen makes the file
    (TR7: the Sweeps Report tab is gone - File ▾ and Ctrl+K are the ways in)."""
    _bar_menu(pg, "Study", "Report…")
    pg.wait_for_function("(document.querySelector('.rd-text')?.value || '').includes('[[sweep')", timeout=30000)
    if fmt == "HTML":
        pg.locator(".replay-make").click()
    else:
        pg.locator(".rd-export").click()
        pg.locator(".menu.ctx button", has_text=fmt).first.click()
    save_as(pg, name)
    pg.wait_for_selector(f".toast:has-text('{name}')", timeout=90000)
    path = os.path.join(pg.env["out"], name)
    return open(path, encoding="utf-8").read() if name.endswith(".html") else path


def _step(pg, name):
    """A step (the four of the 2026-11-01 redesign); "report": Results with the side panel's journal unfolded (TR7)."""
    pg.locator(f".sw-step-btn[data-step='{NAV[name]}']").click()
    pg.wait_for_function(f"document.querySelector('.sw-step-btn.on').dataset.step === '{NAV[name]}'")
    if name == "report":
        _panel(pg, "Journal")
        pg.locator(".sw-journal-fold .sw-journal").first.wait_for()
    elif name == "results":
        _ranking(pg)
    elif name == "raw":
        _tools(pg)


def _panel(pg, item):
    """T: what is not Results' answer itself is in its *More* - two presses."""
    pg.wait_for_selector(".fr-answer")
    _idle(pg)
    if pg.locator(".rv-body").count():
        pg.wait_for_selector(".rv-body[data-busy='0']")
    pg.locator(".fr-acts [data-act=more]").click()
    pg.locator(".menu.ctx button", has_text=item).first.click()


def _ranking(pg):
    """T: all the combinations, in the picture's place, with every column of theirs (where there is an answer)."""
    pg.wait_for_selector(".fr-answer")
    _idle(pg)
    if not pg.evaluate("!!window.__svSweeps.col('#holds')"):
        return
    if not pg.locator(".rv-body").count():
        return
    if pg.locator(".fr-back").count() == 0:
        pg.locator("[data-act=all]").click()
    if pg.locator(".sw-sets").count() == 0:
        pg.locator(".fr-back").click()
        pg.locator("[data-act=all]").click()
    pg.wait_for_selector(".sw-sets")
    if pg.locator(".sw-every").count():
        pg.locator(".sw-every").click()


def _tools(pg, what="sw-tools", shows=".sw-plotbar"):
    """T3: Data's plot has its tools (columns, colour, which lines, zoom) and the groups behind *More*."""
    pg.wait_for_selector(".fr-answer")
    _idle(pg)
    if pg.evaluate("!!window.__svSweeps.col('#holds')") and not pg.locator(shows).count():
        pg.locator(".fr-acts [data-act=more]").click()
        pg.locator(f".menu.ctx [data-cmd={what}]").click()
        pg.wait_for_selector(shows)
    if what == "sw-tools" and pg.locator(".sw-every").count():
        pg.locator(".sw-every").click()


def _add_ready(pg):
    """A table from outside: Data's More > + Table... asks for the file at once."""
    if not pg.locator(".sw-flow[data-flow=data]").count():
        pg.locator(".sw-step-btn[data-flow=data]").click()
    pg.wait_for_selector(".fr-answer")
    _idle(pg)
    pg.locator(".fr-acts [data-act=more]").click()
    pg.locator(".menu.ctx [data-cmd=sw-table]").click()


def _groups(pg):
    _tools(pg, "sw-groups", ".sw-groups")


def _checked(pg):
    """T: what was checked, opened: the values, the strip of what is computed, how many hold."""
    pg.wait_for_selector(".ck-line")
    if pg.locator(".ck").get_attribute("data-open") != "all":
        pg.locator(".ck-line").click()
    pg.wait_for_selector(".ck[data-open=all]")


def _tab(pg, name):
    """What is looked at, wherever it is: Data's lines (sets: per combination, runs: per run), Results' views (ranking,
    charts, across), the Run step (next) - a ready table's after Run more from the app."""
    if name == "next":
        if not pg.locator(".sw-step-btn[data-flow=next]").count():
            _bar_menu(pg, "Study", "Run more from the app")
        else:
            pg.locator(".sw-step-btn[data-flow=next]").click()
        pg.wait_for_selector(".sw-flow[data-flow=next]")
        return
    _step(pg, "raw" if name in ("sets", "runs") else "results")
    if name in ("sets", "runs"):
        pg.locator(f".sw-line-per button[data-tab='{name}']").click()
    elif name in ("charts", "across"):
        _panel(pg, {"charts": "Charts and maps", "across": "Decide, in full"}[name])
        pg.wait_for_selector(f".rv-body[data-panel={name}]")


def _more(pg):
    """The goal's More options (the full condition editor, robustness, several goals)."""
    d = pg.locator("details.sw-more")
    if d.count() and not d.evaluate("e => e.open"):
        d.locator("summary").click()


def _condition(pg, column, op, value):
    """At least / at most in the goal's table; other comparisons through More options."""
    if op in ("<=", ">="):
        box = pg.locator(f"input[aria-label='{column} {'at most' if op == '<=' else 'at least'}']")
        box.fill(str(value)); box.press("Enter")
        # the end state: the answer has this limit (its count beside it)
        pg.locator(f".sw-goal-table tr[data-col='{column}'] .sw-limit-met").first.wait_for()
        return
    _more(pg)
    pg.locator(".sw-goal-part .btn", has_text="+ condition").click()
    row = pg.locator(".sw-cond").last
    col = row.locator("input[aria-label='Column']")                              # typed: part of the name finds it
    col.click(); col.fill(column.replace("_", " ")); col.press("Enter")
    row.locator("select[aria-label='Comparison']").select_option(op)
    box = row.locator("input[aria-label='Limit']")
    box.fill(str(value)); box.press("Enter")


def _optimize(pg, column, direction):
    pg.locator(f"select[aria-label='Optimize {column}']").select_option(direction)


def _the_goal(pg):
    """Roll error <= 5 and overshoot <= 15 in every scenario, the least energy."""
    _step(pg, "goals")
    _condition(pg, "roll_error_deg", "<=", 5)
    _condition(pg, "overshoot_pct", "<=", 15)
    _optimize(pg, "energy_wh", "min")


def _holding(pg):
    """How many sets hold - with no limit in the goal nothing is judged (review C1): then every set, as the no-goal
    line says it (its data-n)."""
    if pg.locator(".ck-line").count():
        _checked(pg)
    pg.wait_for_selector(".sw-answer .sw-answer-n, .sw-answer .sw-no-goal")
    nogoal = pg.locator(".sw-answer .sw-no-goal")
    if nogoal.count():
        return int(nogoal.first.get_attribute("data-n"))
    return int(pg.locator(".sw-answer-n").inner_text().split()[0].replace(",", ""))


def _compared(pg):
    """Results' goals side by side, unfolded."""
    _step(pg, "results")
    _panel(pg, "The goals, compared")
    pg.wait_for_selector(".sw-variants tbody tr:nth-child(2)")


def _variant_holding(pg, i):
    if not pg.locator(".sw-goal-tab").nth(1).count():          # one goal: no comparison table, the count
        return _holding(pg)
    _compared(pg)
    cell = pg.locator(".sw-variants tbody tr").nth(i).locator("td").nth(2)
    pg.wait_for_function("el => !el.innerText.includes('…')", arg=cell.element_handle())
    return int(cell.inner_text().split("/")[0])


def test_area_switch_keeps_recordings(pg):
    assert pg.locator(".areas .area-btn").count() == 3                       # Recordings, Sweeps (U9; Fleet dropped, FL1), Report (TR5)
    _to_sweeps(pg)
    assert not pg.locator(".rail").is_visible()                              # UR18: kept, hidden, under Sweeps
    pg.locator(".areas .area-btn", has_text="Recordings").click()
    pg.wait_for_selector(".rail", state="visible")


def test_data_has_one_plot_with_its_table(pg, tmp_path):
    """SF: Data draws a line per combination or per run with the table of the same lines under it; a ready table opens on
    it, says how it read the columns, and its main button is Set the goal."""
    _fresh(pg)
    assert "810 runs" in pg.locator("footer.status").inner_text()
    assert "3 columns that you choose, 3 that must hold in all their values, 5 results" in pg.locator("[data-testid=sw-read-as]").inner_text()
    assert pg.locator(".sw-main-act").inner_text() == "Set the goal"
    assert pg.locator(".pp canvas").count() == 1
    pg.wait_for_selector(".sw-sets-table tbody tr")
    _tab(pg, "runs")
    pg.wait_for_selector(".sw-raw:has-text('Rows 1–100 of 810')")
    pg.locator(".sw-raw .sw-table th", has_text="energy_wh").click()                 # sort
    assert "810 of 810" in pg.locator(".sw-plotbar .sw-count").inner_text()
    # zoom: the buttons (and the wheel); kept when another step was shown
    pg.locator(".sw-zoom button[aria-label^='Zoom in']").click()
    pg.wait_for_function("document.querySelector('.pp canvas')?.dataset.zoom === '1.25'")
    _step(pg, "results")
    _step(pg, "raw")
    pg.wait_for_function("document.querySelector('.pp canvas')?.dataset.zoom === '1.25'")
    pg.locator(".pp-axis-name", has_text="energy_wh").click()
    pg.locator(".sw-axis-menu button", has_text="Colour the lines by this").click()
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".sw-colour-key:has-text('energy_wh')")
    # the table with its plot as a page: as it was
    pg.locator(".fr-acts .sw-export-menu").click()
    pg.locator(".menu.ctx button", has_text="the table with its plot").click()
    assert pg.locator(".savename select").input_value() == "3"
    save_as(pg, "raw_plot.html")
    pg.wait_for_selector(".toast:has-text('raw_plot.html')")
    html = open(os.path.join(pg.env["out"], "raw_plot.html"), encoding="utf-8").read()
    assert "<canvas" in html and "kp_roll" in html and '"colorBy": "energy_wh"' in html and '"k": 1.25' in html
    pg.locator(".sw-zoom .btn", has_text="Reset zoom").click()
    pg.wait_for_function("document.querySelector('.pp canvas')?.dataset.zoom === '1.00'")
    pg.locator(".fr-acts .sw-export-menu").click()
    pg.locator(".menu.ctx button", has_text="the whole table").click()
    assert pg.locator(".savename select").input_value() == "0"
    save_as(pg, "raw.csv")
    pg.wait_for_selector(".toast:has-text('raw.csv')")
    assert len(open(os.path.join(pg.env["out"], "raw.csv")).read().splitlines()) == 811
    # S2c: Parquet, the table as the study edits it, with its recipe beside it 
    pg.locator(".fr-acts .sw-export-menu").click()
    pg.locator(".menu.ctx button", has_text="the whole table").click()
    save_as(pg, "raw.parquet")
    pg.wait_for_selector(".toast:has-text('raw.parquet')")
    import pandas as pd
    assert len(pd.read_parquet(os.path.join(pg.env["out"], "raw.parquet"))) == 810
    assert os.path.exists(os.path.join(pg.env["out"], "raw.parquet.recipe.json"))


def test_results_has_no_plot_and_show_in_data_brings_the_line(pg):
    """SF: Results is where it is decided - the best with every input, the ranking, why the others fail; the lines are
    Data's. A range dragged there stays when the lines switch and never changes the ranking; the star's line is thick."""
    _fresh(pg)
    _the_goal(pg)
    _step(pg, "raw")
    pg.wait_for_function("document.querySelector('.pp canvas')?.dataset.star === '1'")
    assert "0.2, 0.02, 10" in pg.locator("[data-testid=sw-star-line]").inner_text()
    pg.evaluate("window.__svSweeps.filter('kp_roll', {kind: 'ranges', ranges: [[0.24, 0.31]]})")
    pg.wait_for_selector(".sw-pickbar .sw-clear")
    kept = pg.locator(".sw-sets-table tbody tr").count()
    _tab(pg, "runs")
    pg.wait_for_function(f"document.querySelector('.sw-plotbar .sw-count').innerText.startsWith('{kept * 18} of 810')")
    pg.wait_for_selector(f".sw-raw:has-text('of {kept * 18}')")
    _step(pg, "results")
    assert pg.locator(".pp canvas").count() == 0 and pg.locator(".sw-plotbar").count() == 0
    assert pg.locator(".sw-sets-table tbody tr.holds").count() == 12 and pg.locator(".sw-sets-table tbody tr").count() == 45
    card = pg.locator("[data-testid=sw-best]").inner_text()
    assert all(x in card for x in ("kp_roll 0.2", "ki_roll 0.02", "filter_hz 10", "47.86"))
    _panel(pg, "do not hold")
    assert "roll_error_deg <= 5" in pg.locator("[data-testid=sw-why-others]").inner_text()
    pg.evaluate("window.__svSweeps.filter('kp_roll', null)")
    _panel(pg, "Show ★ in Data")
    pg.wait_for_selector(".sw-flow[data-flow=data] .sw-detail")
    _tools(pg)
    assert pg.locator(".sw-line-per [data-tab=sets]").get_attribute("aria-selected") == "true"
    pg.wait_for_selector(".sw-sets-table tr.pinned")


def test_clean_scenarios_and_parameters(pg):
    _fresh(pg)
    _step(pg, "roles")
    radio = lambda col, role: pg.locator(f"select[aria-label='Role of {col}'][data-role='{role}']").count() == 1
    if not radio("sim_version", "ignore"):                              # the constant one: not used
        pg.locator(".sw-side-step .btn", has_text="as not used").click()
    pg.wait_for_function("document.querySelector(\"select[aria-label='Role of sim_version'][data-role='ignore']\") !== null")
    for c in ("scenario_wind_mps", "scenario_payload_kg", "scenario_gusts"):
        assert radio(c, "hold")
    for c in ("kp_roll", "ki_roll", "filter_hz"):
        assert radio(c, "param")
    stat = lambda label: pg.locator(".sw-shape .sw-stat", has_text=label).first.locator(".sw-stat-value").inner_text()
    assert stat("Combinations") == "45" and stat("Scenarios to hold in") == "18"
    pg.locator("select[aria-label='Role of ki_roll']").select_option("hold")                                                 # what if ki were a scenario
    pg.wait_for_function("[...document.querySelectorAll('.sw-shape .sw-stat')].some(e => e.innerText.includes('Scenarios') && e.innerText.includes('54'))")
    assert stat("Combinations") == "15"
    pg.locator(".sw-toolrow .btn", has_text="Reset to guessed roles").click()
    pg.wait_for_function("[...document.querySelectorAll('.sw-shape .sw-stat')].some(e => e.innerText.includes('Scenarios') && e.innerText.includes('18'))")


def test_goals_compared_and_or(pg):
    _fresh(pg)
    _the_goal(pg)
    first = _variant_holding(pg, 0)
    assert 5 <= first <= 20
    pg.locator(".sw-goal-tabs .linklike", has_text="copy this goal").click()        # goal 2: a tighter roll limit
    _condition(pg, "roll_error_deg", "<=", 4)
    _compared(pg)
    pg.wait_for_function(f"(() => {{ const c = document.querySelectorAll('.sw-variants tbody tr')[1].querySelectorAll('td')[2].innerText; return !c.includes('…') && +c.split('/')[0] < {first}; }})()")
    # or: either condition is enough - more sets (More options)
    _step(pg, "goals")
    _more(pg)
    pg.locator(".sw-andor button", has_text="or").first.click()
    _compared(pg)
    pg.wait_for_function(f"(() => {{ const c = document.querySelectorAll('.sw-variants tbody tr')[1].querySelectorAll('td')[2].innerText; return !c.includes('…') && +c.split('/')[0] > {first}; }})()")
    pg.locator(".sw-variants tbody tr").first.click()                               # goal 1 is the one shown
    _idle(pg)
    assert _holding(pg) == first


def test_results_filter_keep_exclude_export_and_why(pg):
    _fresh(pg)
    _the_goal(pg)
    _step(pg, "raw")
    pg.wait_for_selector(".sw-table tbody tr")
    rows = lambda: pg.locator(".sw-table-wrap .sw-table tbody tr").count()
    total = rows()
    b = pg.locator(".pp canvas").bounding_box()
    x = b["x"] + 56
    pg.mouse.move(x, b["y"] + 50); pg.mouse.down(); pg.mouse.move(x, b["y"] + 150, steps=5); pg.mouse.up()
    pg.wait_for_selector(".sw-pickbar .sw-clear")
    kept = rows()
    assert 0 < kept < total
    pg.locator(".sw-pickbar .btn", has_text="Keep").click()
    pg.wait_for_selector(".sw-pickbar .btn:has-text('Restore all (1)')")
    assert rows() == kept
    pg.locator(".fr-acts .sw-export-menu").click()
    pg.locator(".menu.ctx button", has_text="Export shown").click()
    save_as(pg, "shown.csv")
    pg.wait_for_selector(".toast:has-text('runs written')")
    assert len(open(os.path.join(pg.env["out"], "shown.csv")).read().splitlines()) - 1 == kept * 18
    pg.locator(".sw-pickbar .btn", has_text="Restore all").click()
    pg.wait_for_function(f"document.querySelectorAll('.sw-table-wrap .sw-table tbody tr').length === {total}")
    # a set that fails says why
    pg.locator(".sw-show select").select_option("all")                           # every set, not only those that hold
    pg.locator(".sw-table tbody tr:not(.holds)").first.click()
    pg.wait_for_selector(".sw-detail .sw-why")
    assert "roll_error_deg" in pg.locator(".sw-why").inner_text() or "overshoot_pct" in pg.locator(".sw-why").inner_text()
    pg.locator(".sw-detail [aria-label='Close']").click()
    # the plot alone, from the results
    pg.locator(".fr-acts .sw-export-menu").click()
    pg.locator(".menu.ctx button", has_text="Export the plot").click()
    save_as(pg, "sets_plot.html")
    pg.wait_for_selector(".toast:has-text('sets_plot.html')")


def test_new_column_in_the_cleaning_step(pg):
    _fresh(pg)
    _step(pg, "roles")
    pg.locator(".sw-fold .btn", has_text="Add").click()                            # the form opens only on + Add
    pg.locator(".sw-seg button", has_text="per parameter set").click()
    pg.locator(".sw-derived-editor input").first.fill("energy_strong_max")
    pg.select_option(".sw-derived-editor select[aria-label='Operation']", "max")
    pg.select_option(".sw-derived-editor select[aria-label='Of the column']", "energy_wh")
    pg.locator(".sw-derived-editor .sw-pill", has_text="strong").click()
    pg.locator(".sw-derived-editor .btn", has_text="Add the column").click()
    pg.wait_for_selector(".sw-derived b:has-text('energy_strong_max')")
    _step(pg, "goals")
    _condition(pg, "energy_strong_max", "<=", 50)
    assert _variant_holding(pg, 0) > 0


def test_report_of_the_process(pg):
    _fresh(pg)
    _step(pg, "roles")
    _the_goal(pg)
    pg.locator(".sw-goal-tabs .linklike", has_text="copy this goal").click()
    # the map and the point plots are those on screen (Charts' first pane: points; next runs' map)
    html = _sweep_report(pg, "process.html")
    # R48-C3: the page draws the charts live (SVG, as the Across charts); PDF and Word still carry them as pictures
    assert "Goal 2" in html and 'class="svl"' in html and "How the answer was reached" in html
    assert "Which parameter matters" not in html
    _to_sweeps(pg)
    import zipfile
    docx = _sweep_report(pg, "process.docx", "Word")
    assert len([n for n in zipfile.ZipFile(docx).namelist() if n.startswith("word/media/")]) >= 2      # the Lines, the points...
    _to_sweeps(pg)
    pdf = open(_sweep_report(pg, "process.pdf", "PDF"), "rb").read()
    assert pdf.count(b"/Subtype /Image") >= 2


def test_save_reopen_and_close(pg):
    _fresh(pg)
    _the_goal(pg)
    _bar_menu(pg, "Study", "Save the study")
    save_as(pg, "drone.svsweep")
    pg.wait_for_selector(".toast:has-text('Saved')")
    n = pg.locator(".sw-pills .sw-tbl-pill").count()
    _bar_menu(pg, "Open", "Open a saved study")
    goto_folder(pg, pg.env["out"])
    pg.locator(".dialog .fs-row", has_text="drone.svsweep").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function(f"document.querySelectorAll('.sw-pills .sw-tbl-pill').length === {n + 1}")
    assert pg.locator(".sw-step-btn.on").get_attribute("data-step") == "roles"              # where it was saved: Columns and goal
    pg.wait_for_function("document.querySelectorAll('.sw-limit-met').length === 2")
    pg.locator(".sw-pills .sw-tbl-pill.on .x").click()
    pg.wait_for_function(f"document.querySelectorAll('.sw-pills .sw-tbl-pill').length === {n}")


def test_two_sweeps_merged(pg):
    _merged_example(pg)
    _step(pg, "roles")
    pg.wait_for_function("+[...document.querySelectorAll('.sw-shape .sw-stat')].find(e => e.innerText.includes('Combinations')).querySelector('.sw-stat-value').innerText > 45")


def test_a_table_with_no_parameter_still_opens(pg, tmp_path):
    (tmp_path / "flat.csv").write_text("a,b\n1.5,2.25\n3.75,4.125\n5.5,6.875\n7.25,8.5\n")
    _to_sweeps(pg)
    _bar_menu(pg, "Open", "Open a table") if pg.locator(".sw-welcome").count() == 0 else pg.locator(".sw-welcome .sw-open-any").click()
    goto_folder(pg, str(tmp_path))
    pg.locator(".dialog .fs-row", has_text="flat.csv").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".sw-raw .sw-table")                                        # drawn and listed as it is, always
    pg.wait_for_selector(".pp canvas")
    assert pg.locator(".sw-line-per [data-tab=sets]").is_disabled()                  # no combination before a parameter
    _step(pg, "results")
    pg.wait_for_selector(".sw-banner:has-text('No column is a parameter')")
    pg.locator(".sw-banner .btn", has_text="Columns").click()
    pg.locator("select[aria-label='Role of a']").select_option("param")
    pg.wait_for_function("+[...document.querySelectorAll('.sw-shape .sw-stat')].find(e => e.innerText.includes('Combinations')).querySelector('.sw-stat-value').innerText === 4")


def test_one_place_for_each_control(pg):
    _fresh(pg)
    _the_goal(pg)
    _step(pg, "raw")
    pg.wait_for_selector(".pp-axis-name")
    _idle(pg)                                     # W11: the answer (and its rank axis) in before the axes are read
    names = lambda: [x.strip() for x in pg.locator(".pp-axis-name").all_inner_texts()]
    first = names()[0]
    pg.locator(".pp-axis-name").nth(1).click()
    pg.locator(".sw-axis-menu button", has_text="Colour the lines by this").click()
    pg.keyboard.press("Escape")
    _idle(pg)
    assert names()[1].split(" ·")[0] in pg.locator(".sw-colour-key").inner_text()
    a = pg.locator(".pp-axis-name").nth(0).bounding_box(); c = pg.locator(".pp-axis-name").nth(2).bounding_box()
    pg.mouse.move(a["x"] + a["width"] / 2, a["y"] + a["height"] / 2); pg.mouse.down()
    pg.mouse.move(c["x"] + c["width"] / 2, a["y"] + a["height"] / 2, steps=8); pg.mouse.up()
    pg.wait_for_function(f"document.querySelectorAll('.pp-axis-name')[2].innerText.trim() === {first!r}")


def _open_table(pg, folder, name):
    _to_sweeps(pg)
    if pg.locator(".sw-welcome").count():
        pg.locator(".sw-welcome .sw-open-any").click()
    else:
        _bar_menu(pg, "Open", "Open a table")
    goto_folder(pg, str(folder))
    pg.locator(".dialog .fs-row", has_text=name).click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".sw-steps")


def test_a_sets_recordings_open_in_recordings(pg, tmp_path):
    ex = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "examples"))
    rows = ["recording,gain,scenario,score"]
    for i, f in enumerate(("run_012.csv", "run_013.csv", "run_014.csv")):
        for g in (1, 2):
            rows.append(f"{os.path.join(ex, f)},{g},{'abc'[i]},{g * 10 + i + 0.37 * g * i}")
    (tmp_path / "with_recordings.csv").write_text("\n".join(rows) + "\n")
    _open_table(pg, tmp_path, "with_recordings.csv")
    _step(pg, "roles")
    assert pg.locator("select[aria-label='Role of recording'][data-role='ident']").count() == 1
    assert pg.locator(".sw-ident-kind").input_value() == "recording"
    pg.locator("select[aria-label='Role of scenario']").select_option("hold")
    _step(pg, "results")
    pg.locator(".sw-table tbody tr").first.click()
    pg.locator(".sw-detail .btn", has_text="recordings in Recordings").click()
    pg.wait_for_selector(".rail")
    pg.wait_for_function("document.querySelectorAll('.run-head').length >= 3")


def test_a_runs_recording_found_by_its_number(pg, tmp_path):
    """M3: no recording column - the folder and a name made from the row (flight_{run_id}.csv) once, then a set's
    runs open their recordings; a run with no file is said with the name looked for."""
    import shutil
    ex = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "examples"))
    recs = tmp_path / "recs"
    recs.mkdir()
    rows = ["run_id,gain,scenario,score"]
    for i in range(6):
        if i != 5:                                        # run 6 has no recording
            shutil.copy(os.path.join(ex, f"run_{12 + i % 3:03d}.csv"), recs / f"flight_{i + 1}.csv")
        rows.append(f"{i + 1},{1 + i // 3},{'abc'[i % 3]},{10 * (1 + i // 3) + i + 0.37}")
    (tmp_path / "by_number.csv").write_text("\n".join(rows) + "\n")
    _open_table(pg, tmp_path, "by_number.csv")
    _step(pg, "roles")
    pg.locator("select[aria-label='Role of scenario']").select_option("hold")
    if not pg.locator("select[aria-label='Role of run_id'][data-role='ident']").count() == 1:
        pg.locator("select[aria-label='Role of run_id']").select_option("ident")
    pg.locator(".sw-ident-kind").first.select_option("id")
    _step(pg, "results")
    pg.locator(".sw-table tbody tr", has_text="2").first.click()        # gain 2: runs 4, 5, 6
    pg.wait_for_selector(".sw-detail .sw-rec-find")
    pg.fill(".sw-rec-find input", "flight_{run_id}.csv")
    pg.locator(".sw-rec-find .btn", has_text="Choose").click()
    goto_folder(pg, str(recs))
    pg.click(".dialog button:has-text('Use this folder')")
    pg.wait_for_selector(".sw-detail .sw-warn:has-text('flight_6.csv')")
    pg.locator(".sw-detail .btn", has_text="recordings in Recordings").click()
    pg.wait_for_selector(".rail")
    pg.wait_for_function("document.querySelectorAll('.run-head').length >= 2")


def test_follow_the_file_and_templates(pg, tmp_path):
    f = tmp_path / "grow.csv"
    rows = ["scenario,p,out"] + [f"{sc},{p},{p * 10 + i * 0.37}" for i, (sc, p) in enumerate((s, p) for s in "ab" for p in (1, 2, 3))]
    f.write_text("\n".join(rows) + "\n")
    _open_table(pg, tmp_path, "grow.csv")
    _step(pg, "goals")
    _optimize(pg, "out", "max")
    f.write_text("\n".join(rows + [f"{sc},4,{40 + i * 0.37}" for i, sc in enumerate("ab")]) + "\n")
    pg.wait_for_selector(".sw-banner:has-text('changed')", timeout=15000)
    pg.locator(".sw-banner .btn", has_text="Read the table again").click()
    _step(pg, "results")
    pg.wait_for_function("document.querySelectorAll('.sw-table tbody tr').length === 4")
    _bar_menu(pg, "Study", "Save as a template")
    pg.fill(".dialog input", "grow check"); pg.keyboard.press("Enter")
    pg.wait_for_selector(".dialog", state="detached")
    (tmp_path / "grow2.csv").write_text(f.read_text())
    _open_table(pg, tmp_path, "grow2.csv")
    pg.wait_for_selector(".sw-banner:has-text('grow check')")
    pg.locator(".sw-banner .btn", has_text="Apply").click()
    _step(pg, "goals")
    assert pg.locator("select[aria-label='Optimize out']").input_value() in ("min", "max")


def test_take_out_a_merged_table_delete_a_goal_and_column_groups(pg):
    _merged_example(pg)
    pg.locator(".tp-details-btn").click()                                        # each table by itself: the strip's Details
    pg.locator(".sw-table-item").nth(2).locator("button[aria-label^='Remove']").click()   # the merged table out again
    pg.locator(".dialog .btn.primary").click()                                   # it cannot be read again: asked first
    pg.wait_for_function("document.querySelectorAll('.sw-table-item').length === 2")
    pg.wait_for_function("document.querySelector('footer.status').innerText.includes('810 runs')")   # back on the first table
    pg.locator(".sw-table-item .sw-table-name").first.click()
    # the runs' table: only the outputs
    _tab(pg, "runs")
    pg.locator(".sw-raw .sw-colpick-btn").click()
    pg.locator(".sw-colpick-pop .linklike", has_text="Outputs only").click()
    pg.keyboard.press("Escape")
    heads = [h.strip() for h in pg.locator(".sw-raw thead th").all_inner_texts()]
    assert heads[0].startswith("roll_error_deg") and "kp_roll" not in " ".join(heads)
    _tab(pg, "sets")
    # a goal deleted from its tab
    _the_goal(pg)
    pg.locator(".sw-goal-tabs .linklike", has_text="copy this goal").click()
    pg.wait_for_function("document.querySelectorAll('.sw-goal-tab').length === 2")
    pg.locator(".sw-goal-tab").nth(1).locator(".sw-tag-x").click()
    pg.wait_for_function("document.querySelectorAll('.sw-goal-tab').length === 1")
    # the lines: parameters and the goal only
    _step(pg, "raw")
    pg.wait_for_selector(".sw-table th:has-text('worst')")                          # the answer to this goal is in
    pg.locator(".sw-plotbar .sw-colpick-btn").click()
    pg.locator(".sw-colpick-pop .linklike", has_text="Parameters and the goal").click()
    pg.keyboard.press("Escape")
    _idle(pg)
    pg.wait_for_function("[...document.querySelectorAll('.pp-axis-name')].filter((e) => e.innerText.trim() !== 'rank').length === 6")
    names = [x.strip() for x in pg.locator(".pp-axis-name").all_inner_texts()]
    # (the rank's axis is added when an answer with it arrives after the choice: S19)
    names = [x for x in names if x != "rank"]
    assert names[:3] == ["kp_roll", "ki_roll", "filter_hz"] and len(names) == 6, " | ".join(names)


def test_a_goals_weight_is_its_own_and_template_saved_says_so(pg):
    """S01: switching goals shows each goal's own weight; saving a template says it was saved."""
    _fresh(pg)
    _step(pg, "goals")
    _optimize(pg, "energy_wh", "min")
    _optimize(pg, "roll_error_deg", "min")
    w = pg.locator(".sw-goal-table input[aria-label^='Weight of']").last
    w.fill("3"); w.press("Tab")
    pg.locator(".sw-goal-tabs .linklike", has_text="+ empty goal").click()
    _optimize(pg, "energy_wh", "min")
    _optimize(pg, "roll_error_deg", "min")
    assert pg.locator(".sw-goal-table input[aria-label^='Weight of']").last.input_value() == "1"
    pg.locator(".sw-goal-tabs button[role='tab']").first.click()
    assert pg.locator(".sw-goal-table input[aria-label^='Weight of']").last.input_value() == "3"
    _bar_menu(pg, "Study", "Save as a template")
    pg.fill(".dialog input", "weights check"); pg.keyboard.press("Enter")
    pg.wait_for_selector(".toast:has-text('Template saved: weights check')")
    _bar_menu(pg, "Study", "Templates…")
    pg.locator(".sw-tpl-item", has_text="weights check").click()
    pg.locator(".sw-tpl .dialog-foot .btn", has_text="Delete").click()
    pg.locator(".dialog.small .btn.primary").click()                           # yes, delete
    pg.wait_for_selector(".toast:has-text('Template deleted: weights check')")
    pg.keyboard.press("Escape")


def test_undo_redo_and_the_studies_open_again(pg):
    """S02: a change to the question is undone and redone (buttons, Ctrl+Z / Ctrl+Y, Ctrl+K); the
    open studies come back after the app starts again, where they were."""
    _fresh(pg)
    _step(pg, "goals")
    undo = pg.locator(".topbar .area-tools button[aria-label='Undo']")
    redo = pg.locator(".topbar .area-tools button[aria-label='Redo']")
    assert undo.is_disabled()                                         # opening a table is not a change
    _condition(pg, "roll_error_deg", "<=", 5)
    pg.wait_for_function("document.querySelectorAll('.sw-goal-table tr.sw-goal-on').length === 1")
    undo.click()
    pg.wait_for_function("document.querySelectorAll('.sw-goal-table tr.sw-goal-on').length === 0")
    redo.click()
    pg.wait_for_function("document.querySelectorAll('.sw-goal-table tr.sw-goal-on').length === 1")
    pg.locator(".sw-side-step").click(position={"x": 5, "y": 5})     # out of any input
    pg.keyboard.press("Control+z")
    pg.wait_for_function("document.querySelectorAll('.sw-goal-table tr.sw-goal-on').length === 0")
    pg.keyboard.press("Control+y")
    pg.wait_for_function("document.querySelectorAll('.sw-goal-table tr.sw-goal-on').length === 1")
    pg.keyboard.press("Control+k")
    pg.fill(".palette-input", "Undo"); pg.keyboard.press("Enter")
    pg.wait_for_function("document.querySelectorAll('.sw-goal-table tr.sw-goal-on').length === 0")
    _condition(pg, "overshoot_pct", "<=", 15)
    _saved(pg)                                                       # the autosave, a moment after the change
    pg.reload()
    pg.wait_for_selector(".app")
    _to_sweeps(pg)
    pg.wait_for_selector(".sw-steps")
    assert pg.locator(".sw-step-btn.on").get_attribute("data-step") == "roles"
    assert pg.locator(".sw-goal-table tr.sw-goal-on").count() == 1
    assert undo.is_disabled()                                        # what was reopened is not a change to undo


def test_many_columns_scroll_pick_and_panels(pg, tmp_path):
    """S03: with many columns the plot keeps room per axis and scrolls sideways (the wheel too), or
    fits the width; columns are chosen by typing; the side panels are dragged wider and hidden."""
    f = tmp_path / "wide.csv"
    outs = [f"out_{i:02d}" for i in range(40)]
    rows = ["scenario,p,q," + ",".join(outs)]
    for sc in "ab":
        for p in (1, 2, 3):
            for q in (10, 20):
                rows.append(f"{sc},{p},{q}," + ",".join(str(p * q + i * 0.1 + (sc == 'b')) for i in range(40)))
    f.write_text("\n".join(rows) + "\n")
    _open_table(pg, tmp_path, "wide.csv")
    _step(pg, "raw")
    pg.wait_for_selector(".pp canvas")
    # every column: the plot is wider than the screen and scrolls
    pg.locator(".sw-plotbar .sw-colpick-btn").click()
    pg.locator(".sw-colpick-pop .linklike", has_text="All columns").click()
    pg.keyboard.press("Escape")
    sc = pg.locator(".pp-scroll")
    pg.wait_for_function("(() => { const e = document.querySelector('.pp-scroll'); return e.scrollWidth > e.clientWidth + 100; })()")
    sc.hover()
    pg.mouse.wheel(0, 400)
    pg.wait_for_function("document.querySelector('.pp-scroll').scrollLeft > 100")
    # S13: a slider under the plot says where the view is and moves it
    slider = pg.locator(".pp-slider input[type='range']")
    assert "axes 1–" not in pg.locator(".pp-slider-at").inner_text()             # the wheel moved it already
    slider.focus(); pg.keyboard.press("End")
    pg.wait_for_function("(() => { const e = document.querySelector('.pp-scroll'); return e.scrollLeft >= e.scrollWidth - e.clientWidth - 2; })()")
    pg.wait_for_function("document.querySelector('.pp-slider-at').innerText.endsWith('–42 of 42 on screen')")
    slider.focus(); pg.keyboard.press("Home")
    pg.wait_for_function("document.querySelector('.pp-scroll').scrollLeft === 0")
    pg.wait_for_function("document.querySelector('.pp-slider-at').innerText.startsWith('axes 1–')")
    pg.locator(".sw-plotbar .btn", has_text="Fit to width").click()
    pg.wait_for_function("(() => { const e = document.querySelector('.pp-scroll'); return e.scrollWidth <= e.clientWidth + 1; })()")
    assert pg.locator(".pp-slider").count() == 0
    # typed: only the columns whose name matches
    pg.locator(".sw-plotbar .sw-colpick-btn").click()
    pg.locator(".sw-colpick-pop input[aria-label='Type part of a name…']").fill("out_0")
    pg.locator(".sw-colpick-pop .btn", has_text="Choose these 10 only").click()
    pg.wait_for_function("document.querySelectorAll('.pp-axis-name').length === 10")
    pg.keyboard.press("Escape")
    assert pg.locator(".sw-colpick-pop").count() == 0
    # the steps' panel: dragged wider, then hidden and shown again
    _step(pg, "roles")
    left = pg.locator(".sw-left")
    w0 = left.bounding_box()["width"]
    r = pg.locator(".sw-study > .resizer").first.bounding_box()
    pg.mouse.move(r["x"] + 3, r["y"] + 200); pg.mouse.down(); pg.mouse.move(r["x"] + 103, r["y"] + 200, steps=4); pg.mouse.up()
    assert left.bounding_box()["width"] > w0 + 30                                # wider, up to 320 px (owner, 2026-11-02)
    assert left.bounding_box()["width"] <= 321
    pg.locator(".sw-panel-toggle").click()
    assert pg.locator(".sw-left").count() == 0
    pg.locator(".sw-panel-toggle").click()
    pg.wait_for_selector(".sw-left")


def test_the_sets_that_hold_sorted_and_exported(pg):
    """S04: only the sets that hold, sorted by a column, with a column added - and exported as shown
    (a row per set) and as their runs."""
    import csv
    _fresh(pg)
    _the_goal(pg)
    _step(pg, "results")
    pg.wait_for_selector(".sw-table th:has-text('worst')")
    holding = _holding(pg)
    rows = lambda: pg.locator(".sw-sets-table tbody tr").count()
    pg.wait_for_function("document.querySelectorAll('.sw-sets-table tbody tr').length === 45")
    pg.locator(".sw-show select").select_option("holds")
    pg.wait_for_function(f"document.querySelectorAll('.sw-sets-table tbody tr').length === {holding}")
    assert pg.locator(".sw-sets-table td.st-2.bad").count() == 0
    # sorted by kp_roll, the largest first (a second click)
    pg.locator(".sw-sets-table th", has_text="kp_roll").click()
    pg.locator(".sw-sets-table th", has_text="kp_roll").click()
    col = pg.locator(".sw-sets-table thead th").all_inner_texts().index(next(h for h in pg.locator(".sw-sets-table thead th").all_inner_texts() if h.startswith("kp_roll")))
    kp = [float(x) for x in pg.locator(f".sw-sets-table tbody tr td:nth-child({col + 1})").all_inner_texts()]
    assert kp == sorted(kp, reverse=True)
    # a column more: the settle time
    pg.locator(".sw-sets-bar .sw-colpick-btn").click()
    pg.locator(".sw-colpick-pop input[aria-label='Type part of a name…']").fill("settle")
    pg.locator(".sw-colpick-pop .msp-item", has_text="settle_time_s").locator("input").check()
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".sw-sets-table th:has-text('settle_time_s')")
    # export: the sets, as shown
    pg.locator(".fr-acts [data-act=export]").click()
    pg.locator(".menu.ctx button", has_text="The ranking").hover()
    pg.locator(".menu.ctx button", has_text="a row each").click()
    save_as(pg, "holding_sets.csv")
    pg.wait_for_selector(".toast:has-text('combinations written')")
    with open(os.path.join(pg.env["out"], "holding_sets.csv"), encoding="utf-8-sig") as f:
        got = list(csv.reader(f))
    assert len(got) - 1 == holding and any(h.startswith("settle_time_s") for h in got[0])
    k = next(j for j, h in enumerate(got[0]) if h == "kp_roll")
    assert [float(r[k]) for r in got[1:]] == kp                                     # the table's order
    assert {r[1] for r in got[1:]} == {"1"}                                         # every one holds
    # and their runs
    pg.locator(".fr-acts [data-act=export]").click()
    pg.locator(".menu.ctx button", has_text="The ranking").hover()
    pg.locator(".menu.ctx button", has_text="Their runs").click()
    save_as(pg, "holding_runs.csv")
    pg.wait_for_selector(".toast:has-text('runs written')")
    assert len(open(os.path.join(pg.env["out"], "holding_runs.csv")).read().splitlines()) - 1 == holding * 18
    # undone in one step each: the column, the sort, Show (holds, all) - back to every set
    pg.locator(".sw-sets-table").click(position={"x": 5, "y": 5})
    for _ in range(4):
        pg.keyboard.press("Control+z")
    pg.wait_for_function("document.querySelectorAll('.sw-sets-table tbody tr').length === 45")


def test_optimize_says_how_it_ranks_and_weights_count(pg):
    """Optimize: the step says by what the sets that hold are ranked; with two objectives the
    weights decide the order (the first alone used to)."""
    _fresh(pg)
    _step(pg, "goals")
    now = pg.locator(".sw-optimize-now")
    assert "Nothing to optimize" in now.inner_text()
    _condition(pg, "roll_error_deg", "<=", 5)
    _optimize(pg, "energy_wh", "min")
    pg.wait_for_function("document.querySelector('.sw-optimize-now').innerText.includes('energy_wh (worst case), the smallest first')")
    _optimize(pg, "roll_error_deg", "min")
    pg.wait_for_function("document.querySelector('.sw-optimize-now').innerText.includes('weighted score')")

    def best():
        _step(pg, "results")
        pg.wait_for_selector(".sw-sets-table tbody tr")
        _idle(pg)
        _idle(pg)
        heads = pg.locator(".sw-sets-table thead th").all_inner_texts()
        cells = pg.locator(".sw-sets-table tbody tr").first.locator("td").all_inner_texts()
        return tuple(cells[heads.index(h)] for h in heads if h.strip() in ("kp_roll", "ki_roll", "filter_hz"))
    w = lambda i, v: (pg.locator(".sw-goal-table input[aria-label^='Weight of']").nth(i).fill(v),
                      pg.locator(".sw-goal-table input[aria-label^='Weight of']").nth(i).press("Tab"))
    _step(pg, "goals"); w(0, "10"); w(1, "0")
    by_energy = best()
    _step(pg, "goals"); w(0, "0"); w(1, "10")
    by_error = best()
    assert by_energy != by_error


def test_robust_to_a_parameter_and_next_runs_on_chosen_ones(pg):
    """S06: robust to kp_roll (± a grid step) - only the sets that hold robustly are ranked; next
    runs explore ki_roll only, 'Is it robust?' among the kinds; the suggestions stay with the study."""
    _fresh(pg)
    _the_goal(pg)
    _step(pg, "goals")
    _more(pg)
    sec = pg.locator(".sw-goal-part", has_text="Robust to")
    box = sec.locator("input[aria-label^='Add a parameter']")
    box.click(); box.fill("kp"); box.press("Enter")
    row = sec.locator(".sw-robust-row", has_text="kp_roll")
    assert row.locator("select").first.input_value() == "steps"          # the mode (then the distribution, MF08)
    pg.wait_for_function("document.querySelector('.sw-optimize-now').innerText.includes('hold robustly')")
    _step(pg, "results")
    pg.wait_for_selector(".sw-sets-table th:has-text('holds robustly')")
    # next runs: only ki_roll moves
    _tab(pg, "next")
    pg.locator(".sw-next-side .sw-colpick-btn").click()
    pg.locator(".sw-colpick-pop .msp-item", has_text="kp_roll").locator("input").uncheck()
    pg.locator(".sw-colpick-pop .msp-item", has_text="filter_hz").locator("input").uncheck()
    pg.keyboard.press("Escape")
    assert "1 of 3 parameters" in pg.locator(".sw-next-side .sw-colpick-btn").inner_text()
    pg.locator(".sw-kind", has_text="Is it robust?").locator("input").check()
    pg.locator(".sw-next-side .btn", has_text="Suggest").click()
    pg.wait_for_selector(".sw-next .sw-table tbody tr")
    assert "exploring ki_roll" in pg.locator(".sw-next-main").inner_text()
    heads = pg.locator(".sw-next .sw-table thead th").all_inner_texts()
    moved = pg.locator(".sw-next .sw-table td.sw-moved")
    for k in range(moved.count()):                                   # each moved value is in the ki_roll column
        idx = moved.nth(k).evaluate("td => td.cellIndex")
        assert heads[idx] == "ki_roll"
    n = pg.locator(".sw-next .sw-table tbody tr").count()
    # kept with the study: after a restart they are still there
    _saved(pg)
    pg.reload(); pg.wait_for_selector(".app"); _to_sweeps(pg)
    pg.wait_for_selector(".sw-steps")
    _tab(pg, "next")
    pg.wait_for_function(f"document.querySelectorAll('.sw-next .sw-table tbody tr').length === {n}")
    # a change to the question: they are out of date
    _step(pg, "goals")
    _more(pg)
    pg.locator(".sw-robust-row button[aria-label='Remove']").click()
    _step(pg, "results")
    _tab(pg, "next")
    pg.wait_for_selector(".sw-banner:has-text('The question changed')")


def test_templates_dialog_save_replace_export_import_apply(pg):
    """S07: the templates dialog - save (asks before replacing), export to a file, import it back
    under a new name, apply it to another study."""
    _fresh(pg)
    _the_goal(pg)
    _bar_menu(pg, "Study", "Templates…")
    pg.fill(".sw-tpl-save input", "drone tpl")
    pg.locator(".sw-tpl-save .btn", has_text="Save this study").click()
    pg.wait_for_selector(".sw-tpl-item:has-text('drone tpl')")
    pg.locator(".sw-tpl-save .btn", has_text="Save this study").click()            # the same name: asks
    pg.wait_for_selector(".dialog.small:has-text('Replace the template?')")
    pg.locator(".dialog.small .btn.primary").click()
    assert pg.locator(".sw-tpl-item", has_text="drone tpl").count() == 1
    assert "this table has 13 of its 13 columns" in pg.locator(".sw-tpl-item", has_text="drone tpl").inner_text()
    pg.locator(".sw-tpl-item", has_text="drone tpl").click()
    pg.locator(".sw-tpl .dialog-foot .btn", has_text="Export to a file").click()
    save_as(pg, "drone_tpl.json")
    pg.wait_for_selector(".toast:has-text('drone_tpl.json')")
    pg.locator(".sw-tpl-save .btn", has_text="Import a file").click()
    goto_folder(pg, pg.env["out"])
    pg.locator(".scrim-top .dialog .fs-row", has_text="drone_tpl.json").click(); pg.click(".scrim-top .dialog-foot .btn.primary")
    pg.wait_for_selector(".sw-tpl-item:has-text('drone tpl (2)')")
    # applied to the study after starting over: the goal comes back
    pg.keyboard.press("Escape")
    _bar_menu(pg, "Study", "Reset this table's settings")
    _step(pg, "goals")
    pg.wait_for_function("document.querySelectorAll('.sw-goal-table tr.sw-goal-on').length === 0")
    _bar_menu(pg, "Study", "Templates…")
    pg.locator(".sw-tpl-item", has_text="drone tpl (2)").dblclick()
    pg.wait_for_selector(".toast:has-text('Template applied:'):has-text('columns matched')")
    _step(pg, "goals")
    pg.wait_for_function("document.querySelectorAll('.sw-goal-table tr.sw-goal-on').length >= 2")
    for n in ("drone tpl", "drone tpl (2)"):
        _bar_menu(pg, "Study", "Templates…")
        pg.locator(".sw-tpl-item b").get_by_text(n, exact=True).click()
        pg.locator(".sw-tpl .dialog-foot .btn", has_text="Delete").click()
        pg.locator(".dialog.small .btn.primary").click()
        pg.wait_for_selector(f".toast:has-text('Template deleted: {n}')")
        pg.keyboard.press("Escape")


def test_the_whole_process_in_the_report(pg):
    """S08: the journal (what was done, in order), the iterations (each table merged in) and where
    it comes from (the table's SHA-256, the app's version) - on screen and in the report; the
    journal stays with the study."""
    import hashlib
    ex = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "sweeps"))
    _fresh(pg)
    _the_goal(pg)
    _step(pg, "results")
    pg.wait_for_selector(".sw-table th:has-text('worst')")
    # a second iteration: the finer sweep merged in
    _step(pg, "raw")
    pg.locator(".fr-acts [data-act=more]").click(); pg.locator(".menu.ctx [data-cmd=sw-table]").click()      # joined at once
    goto_folder(pg, ex)
    pg.locator(".dialog .fs-row", has_text="drone_tuning_refine.csv").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("document.querySelectorAll('.tp-chip').length === 2 && window.__svSweeps.doc().tables.length === 3")
    _step(pg, "report")
    j = pg.locator(".sw-journal").first
    pg.wait_for_function("document.querySelectorAll('.sw-iterations li').length === 2")      # two iterations
    text = j.inner_text()
    assert "Opened" not in text and "Merged" in text and "drone_tuning_refine.csv" in text      # S20: opening is not a step
    assert "Goal 1: roll_error_deg <= 5 & overshoot_pct <= 15 · ↓energy_wh" in text
    html = _sweep_report(pg, "process.html")
    sha = hashlib.sha256(open(os.path.join(ex, "drone_tuning_refine.csv"), "rb").read()).hexdigest()
    for want in ("The journal: what was done, in order", "Iterations: each table merged in", "Where it comes from", sha, "Signal Viewer "):
        assert want in html, want
    # the report itself is in the journal now, and the journal survives a restart
    _to_sweeps(pg)
    _step(pg, "report")
    pg.wait_for_function("document.querySelector('.sw-journal').innerText.includes('Report made')")
    _saved(pg)
    pg.reload(); pg.wait_for_selector(".app"); _to_sweeps(pg)
    pg.wait_for_selector(".sw-steps")
    _step(pg, "report")
    pg.wait_for_function("document.querySelector('.sw-journal').innerText.includes('Report made')")


def test_a_narrow_window_nothing_overlaps(pg):
    """S09: at 1024 px the app is no wider than the window, the step's two buttons do not overlap
    (with the side panel narrow), the plot's bar wraps rather than scrolls."""
    pg.set_viewport_size({"width": 1024, "height": 700})
    _fresh(pg)
    _the_goal(pg)
    for step in ("roles", "goals", "results"):
        _step(pg, step)
        assert pg.evaluate("document.querySelector('.app').scrollWidth") <= 1024
        boxes = [x.bounding_box() for x in pg.locator(".sw-step-foot .btn").all()]
        if len(boxes) < 2:
            continue                                                        # the last step: Back only
        a, b = boxes[:2]
        assert a["x"] + a["width"] <= b["x"] + 1 or a["y"] + a["height"] <= b["y"] + 1      # side by side, or one under the other
    _step(pg, "raw")
    assert pg.evaluate("document.querySelector('.app').scrollWidth") <= 1024
    bar = pg.locator(".sw-plotbar")
    assert bar.evaluate("e => e.scrollWidth <= e.clientWidth + 1")
    pg.set_viewport_size({"width": 1440, "height": 900})


def test_goal_distributions_and_what_blocks(pg):
    """R48-A3: the Range column draws each column's distribution on the whole table (every run of an output, every set
    of a parameter) with the limit on it; with no set holding, the line under the table says which limit blocks -
    how many would hold without it - and moves it to where the first set holds (one Undo step)."""
    _fresh(pg)
    _the_goal(pg)
    row = pg.locator(".sw-goal-table tr[data-col='roll_error_deg']")
    spark = row.locator("svg.sw-dist")
    spark.wait_for()
    assert spark.locator("line.sw-dist-limit").count() == 1                         # at most 5
    assert pg.locator(".sw-goal-table tr[data-col='kp_roll'] svg.sw-dist rect").count() == 5   # its five values
    assert pg.locator("[data-testid=sw-blockers]").count() == 0                     # some sets hold
    _condition(pg, "roll_error_deg", "<=", 1.5)                                     # tighter than any set's worst run
    pg.wait_for_function("document.querySelector('.sw-goal-count')?.innerText.trim().startsWith('0 ')")
    line = pg.locator("[data-testid=sw-blockers]")
    line.wait_for()
    first = line.locator(".sw-blocker").first
    assert "roll_error_deg <= 1.5" in first.inner_text() and "would hold" in first.inner_text()
    pg.wait_for_timeout(1100)              # edits of one kind within a second are one Undo step (studyState.UNDO_MERGE_MS)
    first.locator("button").click()                                                 # move it where the first holds
    pg.wait_for_function("document.querySelector('.sw-goal-count')?.innerText.trim().startsWith('1 ')")
    assert pg.locator("[data-testid=sw-blockers]").count() == 0
    pg.locator(".topbar .area-tools button[aria-label='Undo']").click()
    pg.wait_for_function("document.querySelector('.sw-goal-count')?.innerText.trim().startsWith('0 ')")


def test_the_next_runs_map_fills_its_place(pg):
    """R48-A5: the Next runs map is as wide as its place allows (not a ~400 px tile in an empty middle) and drawn at
    1:1 - its labels keep their size."""
    _fresh(pg)
    _the_goal(pg)
    _tab(pg, "next")
    svg = pg.locator(".sw-next-main .sw-map svg").first
    svg.wait_for()
    pg.wait_for_function("document.querySelector('.sw-next-main .sw-map svg')?.querySelectorAll('rect').length >= 15")
    r = svg.evaluate("""s => ({ w: s.getBoundingClientRect().width, vb: s.viewBox.baseVal.width,
      main: document.querySelector('.sw-next-main').clientWidth,
      font: parseFloat(getComputedStyle(s.querySelector('text.sw-ax')).fontSize) })""")
    assert abs(r["w"] - r["vb"]) < 2, r                              # not scaled down
    assert r["w"] >= 0.6 * r["main"], r                              # 5 x 3 cells: most of the width
    assert r["font"] >= 11.99, r                     # 12 px as the type scale writes it (0.923rem of 13)


def test_nothing_holds_leads_somewhere(pg):
    """R48-A6: with no set holding, the best set's box is not a dead end - it names the limit that blocks most and leads
    to what blocks (Why the others do not hold, open), and to Decide's "what it would take"."""
    _fresh(pg)
    _the_goal(pg)
    _condition(pg, "roll_error_deg", "<=", 1.5)
    pg.wait_for_function("document.querySelector('.sw-goal-count')?.innerText.trim().startsWith('0 ')")
    assert pg.locator("[data-testid=sw-best-none]").count() == 0     # SX6: on the Goal step only its line (and what blocks)
    _step(pg, "results")
    _panel(pg, "do not hold")
    box = pg.locator("[data-testid=sw-best-none]")
    box.wait_for()
    why = pg.locator("[data-testid=sw-why-others]")                  # Results' More
    assert "roll_error_deg <= 1.5" in why.inner_text()
    why.locator("[data-testid=sw-blockers]").wait_for()
    # R48-J2: said once - "0 of 45 hold" is the count's
    pg.locator(".sw-center button[data-go=decide]").click()
    pg.wait_for_function("window.__svSweeps.doc().view.center === 'across'")
    pg.wait_for_selector(".rv-body[data-panel=across]")


def test_the_side_panel_scrolls_wholly_above_its_buttons(pg):
    """R48-A2: the step's buttons are the side panel's foot, outside its scrolling body - scrolled to its end, the
    last block is wholly above them, not under them."""
    pg.set_viewport_size({"width": 1600, "height": 900})
    _fresh(pg)
    _the_goal(pg)
    _step(pg, "roles")
    r = pg.evaluate("""() => { const b = document.querySelector('.sw-left-body'); b.scrollTop = 1e6;
      const last = b.querySelector('.sw-side-step').lastElementChild.getBoundingClientRect();
      const foot = document.querySelector('.sw-left > .sw-step-foot').getBoundingClientRect();
      return { last: last.bottom, foot: foot.top, body: b.getBoundingClientRect().bottom, inBody: !!b.querySelector('.sw-step-foot') }; }""")
    assert not r["inBody"] and r["last"] <= r["foot"] + 1 and r["body"] <= r["foot"] + 1, r
    pg.set_viewport_size({"width": 1440, "height": 900})


def test_the_optimization_in_the_plots(pg):
    """S19: the lines get the score when two objectives rank the sets (T3: the inputs and what is judged, no more)."""
    _fresh(pg)
    _step(pg, "goals")
    _condition(pg, "roll_error_deg", "<=", 5)
    _optimize(pg, "energy_wh", "min")
    _optimize(pg, "settle_time_s", "min")
    _step(pg, "raw")
    pg.wait_for_selector(".sw-sets-table tbody tr")
    pg.wait_for_function("[...document.querySelectorAll('.pp-axis-name')].some(e => e.innerText.startsWith('score'))")
    names = pg.locator(".pp-axis-name").all_inner_texts()
    assert names[:3] == ["kp_roll", "ki_roll", "filter_hz"] and not any(n.startswith("overshoot") for n in names), names
    assert any(n.startswith("score") for n in names), names


def test_the_sets_that_hold_as_an_interactive_plot(pg):
    """S14: the table's Export writes the sets shown (only those that hold) as an interactive plot."""
    _fresh(pg)
    _the_goal(pg)
    _step(pg, "results")
    pg.wait_for_selector(".sw-table th:has-text('worst')")
    holding = _holding(pg)
    pg.locator(".sw-show select").select_option("holds")
    pg.wait_for_function(f"document.querySelectorAll('.sw-sets-table tbody tr').length === {holding}")   # Show: Holds
    pg.locator(".fr-acts [data-act=export]").click()
    pg.locator(".menu.ctx button", has_text="The ranking").hover()
    pg.locator(".menu.ctx button", has_text="interactive plot").click()
    save_as(pg, "holding_plot.html")
    pg.wait_for_selector(".toast:has-text('holding_plot.html')")
    html = open(os.path.join(pg.env["out"], "holding_plot.html"), encoding="utf-8").read()
    assert f'"n": {holding}' in html and "<canvas" in html


def test_an_axis_taken_off_comes_back(pg):
    """S15: an axis hidden from its menu, or taken off in the column picker, is offered back under
    the bar - one click brings it back."""
    _fresh(pg)
    _the_goal(pg)
    _step(pg, "raw")
    pg.wait_for_selector(".pp-axis-name")
    assert "(add / remove)" in pg.locator(".sw-plotbar .sw-colpick-btn").inner_text()
    pg.locator(".pp-axis-name", has_text="ki_roll").click()
    pg.locator("button", has_text="Hide this axis").click()
    pg.wait_for_selector(".sw-axes-off .sw-tag:has-text('ki_roll')")
    assert pg.locator(".pp-axis-name", has_text="ki_roll").count() == 0
    pg.locator(".sw-plotbar .sw-colpick-btn").click()
    pg.locator(".sw-colpick-pop .msp-item", has_text="filter_hz").locator("input").uncheck()
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".sw-axes-off .sw-tag:has-text('filter_hz')")
    pg.locator(".sw-axes-off .sw-tag", has_text="ki_roll").click()
    pg.wait_for_selector(".pp-axis-name:has-text('ki_roll')")
    assert pg.locator(".sw-axes-off .sw-tag", has_text="ki_roll").count() == 0
    pg.locator(".sw-axes-off .iconbtn").click()
    assert pg.locator(".sw-axes-off").count() == 0


def test_next_runs_numbers_add_up(pg):
    """S16: each kind says what it found and took, and the takes add up to what is suggested; the
    runs are the sets times the combinations; fewer than asked says why; a small budget: one each."""
    import re
    _fresh(pg)
    _the_goal(pg)
    _step(pg, "results")
    pg.wait_for_selector(".sw-table th:has-text('worst')")
    _tab(pg, "next")
    side = pg.locator(".sw-next-side")
    side.locator("input[type='number']").fill("80")
    assert "up to 80 sets × 18 combinations each = up to 1,440 runs" in side.inner_text()
    side.locator(".btn", has_text="Suggest").click()
    pg.wait_for_selector(".sw-next .sw-table tbody tr")
    taken = sum(int(n) for n in re.findall(r"taken (\d+)", side.inner_text()))
    n = pg.locator(".sw-next .sw-table tbody tr").count()
    assert taken == n
    main = pg.locator(".sw-next-main").inner_text()
    assert f"{n} sets × 18 combinations = {n * 18:,} runs" in main
    if n < 80:
        assert f"the kinds ticked found only {n}" in main
    side.locator("input[type='number']").fill("2")
    side.locator(".btn", has_text="Suggest").click()
    pg.wait_for_function("document.querySelectorAll('.sw-next .sw-table tbody tr').length === 2")
    assert sorted(int(x) for x in re.findall(r"taken (\d+)", side.inner_text()) if x != "0") == [1, 1]


def test_next_runs_compact_and_formats(pg):
    """S17: a parameter the same in every suggestion is said once and left out of the table (back
    with 'show every column'); the sets alone as JSON, the run list as MATLAB."""
    _fresh(pg)
    _the_goal(pg)
    _step(pg, "results")
    pg.wait_for_selector(".sw-table th:has-text('worst')")
    _tab(pg, "next")
    side = pg.locator(".sw-next-side")
    side.locator(".sw-colpick-btn").click()                                     # explore ki_roll only
    for p in ("kp_roll", "filter_hz"):
        pg.locator(".sw-colpick-pop .msp-item", has_text=p).locator("input").uncheck()
    pg.keyboard.press("Escape")
    for k in ("Sharpen the edge", "Where scenarios disagree", "Finish what's missing"):
        side.locator(".sw-kind", has_text=k).locator("input").uncheck()
    side.locator("input[type='number']").fill("1")                              # one set: everything is the same
    side.locator(".btn", has_text="Suggest").click()
    pg.wait_for_selector(".sw-next .sw-table tbody tr")
    heads = lambda: [h for h in pg.locator(".sw-next .sw-table thead th").all_inner_texts() if h != "Why"]
    side.locator("input[type='number']").fill("5")
    side.locator(".btn", has_text="Suggest").click()
    pg.wait_for_function("document.querySelectorAll('.sw-next .sw-table tbody tr').length >= 2")
    if pg.locator(".sw-next-same").count():
        n_same = pg.locator(".sw-next-same b").inner_text().count(" = ")
        assert len(heads()) == 3 - n_same
        pg.locator(".sw-next-same .linklike").click()
        assert len(heads()) == 3
    n = pg.locator(".sw-next .sw-table tbody tr").count()
    # the sets alone, as JSON
    pg.locator(".sw-next-main .btn", has_text="Export the next runs").click()
    pg.locator(".menu.ctx button", has_text="sets alone").hover()
    pg.locator(".menu.ctx button", has_text="JSON").click()
    save_as(pg, "next_sets.json")
    pg.wait_for_selector(".toast:has-text('next_sets.json')")
    import json as _json
    sets = _json.load(open(os.path.join(pg.env["out"], "next_sets.json")))
    assert len(sets) == n and set(sets[0]) == {"kp_roll", "ki_roll", "filter_hz"}
    # the run list, as MATLAB
    pg.locator(".sw-next-main .btn", has_text="Export the next runs").click()
    pg.locator(".menu.ctx button", has_text="The run list").hover()
    pg.locator(".menu.ctx button", has_text="MATLAB").click()
    save_as(pg, "next_runs.m")
    pg.wait_for_selector(".toast:has-text('next_runs.m')")
    assert open(os.path.join(pg.env["out"], "next_runs.m")).read().startswith(f"% {n * 18} runs")


def test_the_journal_tells_the_final_story(pg):
    """S20: the report's journal is the final story by default - each goal's last version, a
    tolerance added and taken away is no step, files opened are not lines; a line can be hidden,
    and 'the analysis starts here' leaves out what came before; the report follows."""
    _fresh(pg)
    _the_goal(pg)
    _step(pg, "goals")
    _more(pg)
    sec = pg.locator(".sw-goal-part", has_text="Robust to")                      # a trial: on, then off
    box = sec.locator("input[aria-label^='Add a parameter']")
    box.click(); box.fill("kp"); box.press("Enter")
    pg.locator(".sw-robust-row button[aria-label='Remove']").click()
    _condition(pg, "settle_time_s", "<=", 3)                                     # the goal again, after it
    _step(pg, "report")
    lines = lambda: pg.locator(".sw-journal-lines li").all_inner_texts()
    final = lines()
    assert not any("Robust to" in x for x in final) and not any("Opened" in x for x in final)
    assert sum("Goal 1:" in x for x in final) == 1 and "settle_time_s <= 3" in next(x for x in final if "Goal 1:" in x)
    pg.locator(".sw-journal-fold .sw-seg button", has_text="Everything").click()
    everything = lines()
    assert len(everything) > len(final) and any("Robust to" in x for x in everything)
    # the analysis starts at the trial with the tolerance: the goal's first version is out
    pg.locator(".sw-journal-lines li", has_text="Robust to").locator("button[aria-label^='The analysis starts here']").click()
    pg.locator(".sw-journal-fold .sw-seg button", has_text="The final story").click()
    pg.wait_for_function("document.querySelector('.sw-journal h3').innerText.includes('(1 line in the report)')")
    assert "settle_time_s <= 3" in lines()[0]
    # and that line hidden by hand: nothing is left - its older version does not come back
    pg.locator(".sw-journal-lines li", has_text="Goal 1:").locator("button[aria-label='Leave this line out of the report']").click()
    pg.wait_for_function("document.querySelector('.sw-journal h3').innerText.includes('(0 lines in the report)')")
    pg.locator(".sw-journal-fold .sw-seg button", has_text="Everything").click()
    pg.locator(".sw-journal-lines li.hidden").locator("button[aria-label='Put this line back in the report']").click()
    pg.locator(".sw-journal-fold .sw-seg button", has_text="The final story").click()
    pg.wait_for_function("document.querySelector('.sw-journal h3').innerText.includes('(1 line in the report)')")
    # the report tells the same
    html = _sweep_report(pg, "story.html")
    story = html.split("The journal: what was done, in order")[1]
    assert "settle_time_s &lt;= 3" in story or "settle_time_s <= 3" in story
    assert "Robust to" not in story and "Opened" not in story


def test_the_best_set_while_editing_a_goal(pg):
    """S22: the Goals step shows how many hold and the best set while it is edited - a weight moved
    there changes it, without going to the results; Open it goes to the results with the set open."""
    _fresh(pg)
    _step(pg, "goals")
    _condition(pg, "roll_error_deg", "<=", 5)
    _optimize(pg, "energy_wh", "min")
    # SX6: the Goal step keeps one live line - how many hold, the best goal, the way to Results; the card is Results'
    pg.wait_for_selector(".sw-side-step .sw-best-line:has-text('best energy_wh')")
    assert "combinations hold" in pg.locator(".sw-goal-count").inner_text()
    assert pg.locator(".fr-results").count() == 0
    _optimize(pg, "roll_error_deg", "min")
    w = lambda i, v: (pg.locator(".sw-goal-table input[aria-label^='Weight of']").nth(i).fill(v),
                      pg.locator(".sw-goal-table input[aria-label^='Weight of']").nth(i).press("Tab"))
    w(0, "10"); w(1, "0")
    _idle(pg)
    a = pg.locator(".sw-side-step .sw-best-line").inner_text()
    w(0, "0"); w(1, "10")
    pg.wait_for_function(f"document.querySelector('.sw-side-step .sw-best-line').innerText !== {a!r}")
    pg.locator(".sw-best-line button[data-go=results]").click()
    card = pg.locator(".sw-center [data-testid=sw-best]")
    card.wait_for()
    assert "kp_roll " in card.inner_text()
    _panel(pg, "Every run of ★")
    pg.wait_for_selector(".sw-detail .sw-best-margins")
    assert pg.locator(".sw-step-btn.on").get_attribute("data-step") == "results"
    assert pg.locator("[data-act=closer]").count() == 0                       # a ready table has no button that runs (T3.8)


def test_four_steps_five_tabs_and_the_goal_as_one_table(pg):
    """SF: columns and goal, data, results (Run once it is asked for); the
    goal is one table - a limit on a column is a filter on it (an output in every scenario, a parameter too), emptied
    it is gone; what to optimize beside it; the results: parameter sets, all runs, charts, report; undo beside Keep."""
    _fresh(pg)
    names = lambda: [x.split("\n")[-1][1:].strip() if x[0].isdigit() and "\n" not in x else x.split("\n")[-1] for x in pg.locator(".sw-step-btn").all_inner_texts()]
    assert names() == ["Columns and goal", "Data", "Results"]
    _tab(pg, "next")
    assert names() == ["Columns and goal", "Run", "Data", "Results"] and pg.locator(".sw-kind").count() == 6
    _step(pg, "raw")
    assert len(names()) == 4                                      # it stays
    _step(pg, "goals")
    # review C1: no limit yet - not "45 of 45 hold" but every set shown, none judged
    pg.wait_for_selector(".sw-goal-count .sw-no-goal")
    assert "none judged" in pg.locator(".sw-goal-count").inner_text() and _holding(pg) == 45
    _condition(pg, "kp_roll", "<=", 0.2)                          # a parameter: 3 of its 5 values
    pg.wait_for_function("document.querySelector('.sw-answer-n').innerText.startsWith('27 ')")
    _condition(pg, "roll_error_deg", "<=", 4)
    row = pg.locator(".sw-goal-table tr[data-col='roll_error_deg']")
    pg.wait_for_selector(".sw-goal-table tr[data-col='roll_error_deg'] .sw-limit-met")
    assert "combinations meet it" in row.inner_text()
    n = _holding(pg)
    assert 0 < n < 27
    box = pg.locator("input[aria-label='kp_roll at most']")
    box.fill(""); box.press("Enter")                              # emptied: no limit
    pg.wait_for_function(f"+document.querySelector('.sw-answer-n').innerText.split(' ')[0] > {n}")
    _optimize(pg, "energy_wh", "min")
    pg.wait_for_selector(".sw-best-line:has-text('best energy_wh')")
    _step(pg, "results")
    pg.locator("[data-act=more]").click()                                        # TR7: no Report (the top row's)
    assert {"Charts and maps", "Decide, in full", "Journal"} <= {x.strip() for x in pg.locator(".menu.ctx button").all_inner_texts()} and pg.locator(".menu.ctx button").count() <= 12
    pg.keyboard.press("Escape")
    _step(pg, "raw")
    # the two kinds of lines say how many they draw (owner, 2026-11-03: the tabs looked the same)
    assert pg.locator(".sw-line-per button").all_inner_texts() == ["One line per combination · 45", "One line per run · 810"]
    _step(pg, "results")
    assert pg.locator(".sw-plotbar .sw-undo").count() == 0       # SM-E20: one Undo for the area - the top row's
    pg.locator(".topbar button[aria-label='Undo']").click()                   # the last change undone (the optimize choice with it)
    pg.wait_for_function("!document.querySelector('[data-testid=sw-best]')")
    pg.locator(".topbar button[aria-label='Redo']").click()
    pg.wait_for_selector("[data-testid=sw-best]:has-text('kp_roll ')")
    _tab(pg, "runs")
    pg.wait_for_selector(".sw-what-line[data-mode=runs][title^='A line per run']")


def test_all_runs_shows_the_scenarios(pg):
    """Owner (2026-11-13): in All runs each scenario column is an axis (how the runs spread over each scenario),
    after the parameters; Parameter sets has none (a set holds over all of them)."""
    open_example(pg, "sweepTable")
    pg.wait_for_function("window.__svSweeps.idle() && window.__svSweeps.doc()?.view.step === 'results'")
    _tab(pg, "sets")
    sets = pg.evaluate("window.__svAxes()")
    assert not any(a.startswith("scenario_") for a in sets), sets
    _tab(pg, "runs")
    pg.wait_for_function("window.__svSweeps.idle() && window.__svAxes().includes('scenario_gusts')")
    runs = pg.evaluate("window.__svAxes()")
    assert runs[3:6] == ["scenario_wind_mps", "scenario_payload_kg", "scenario_gusts"], runs
    _tab(pg, "sets")
    pg.wait_for_function("!window.__svAxes().includes('scenario_gusts')")


# FR12: from the owner's notes of 2026-11-03 (1.20; the file was test_owner_notes_1_20.py)
def test_sweeps_runs_tab_pareto_and_clear(pg):
    pg.locator(".areas .area-btn", has_text="Sweeps").click()
    pg.locator(".sw-examples").click(); pg.locator(".menu.ctx button", has_text="Try an example").click()
    pg.wait_for_selector(".sw-steps")
    pg.locator(".sw-step-btn[data-step='roles']").click()
    pg.locator("select[aria-label='Optimize energy_wh']").select_option("min")
    pg.wait_for_selector(".sw-optimize-now:has-text('energy_wh')")                # (CC3: the "more than one?" hint is the column's tooltip)
    assert "More than one to optimize?" in pg.locator(".sw-goal-table th[title]").last.get_attribute("title")
    pg.locator("select[aria-label='Optimize roll_error_deg']").select_option("min")
    pg.locator(".sw-rankby select").select_option("pareto")
    pg.wait_for_selector(".sw-optimize-now:has-text('Pareto front of')")
    pg.locator(".sw-rankby .btn").click()
    pg.wait_for_selector(".sw-pane select >> nth=0")
    assert pg.locator(".sw-pane").first.locator("select").first.input_value() == "pareto"
    assert pg.locator(".sw-line-per button").all_inner_texts() == ["One point per combination · 45", "One point per run · 810"]
    # Clear > everything: closed, the notice's Undo opens it again
    pg.locator(".topbar .file-menu-btn").click()                                   # CC2: File ▾ → Clear ▸
    pg.locator(".menu.ctx button", has_text="Clear").first.hover()
    menu_item(pg, "Everything")
    pg.locator(".dialog-foot .btn").last.click()
    pg.wait_for_selector(".sw-welcome")
    pg.locator(".toast button:has-text('Undo')").click()
    pg.wait_for_selector(".sw-steps")


def test_no_limit_in_the_goal_nothing_holds_or_fails(pg):
    """Review 2026-11-25 (C1, round 2): with no limit the results said "none judged" beside "Hold every condition 45 /
    Fail 0", "Show: Holds (45)" and a green ✓ on every row. Now "–" there, every set shown; a limit brings them back."""
    _fresh(pg)
    _step(pg, "raw")
    _groups(pg)
    pg.wait_for_selector(".sw-groups .sw-group[data-group='holds']")
    assert pg.inner_text(".sw-group[data-group='holds'] .sw-group-n") == "–"
    assert pg.inner_text(".sw-group[data-group='fails'] .sw-group-n") == "–"
    assert pg.locator(".sw-show select").input_value() == "all"
    pg.wait_for_selector(".sw-sets-table td.st-2")
    assert pg.locator(".sw-sets-table td.st-2.ok").count() == 0 and pg.locator(".sw-sets-table td.st-2", has_text="✓").count() == 0
    _step(pg, "goals")
    _condition(pg, "roll_error_deg", "<=", 5)
    _step(pg, "raw")
    pg.wait_for_function("document.querySelector(\".sw-group[data-group='holds'] .sw-group-n\").innerText !== '–'")
    assert pg.locator(".sw-sets-table td.st-2.ok").count() > 0


def test_the_report_has_one_place_and_returns_to_sweeps(pg):
    """TR7: Sweeps ▸ Results has no Report tab (the report is the top row's); the top row's Report from Sweeps shows the
    report and pressing it again comes back to Sweeps; Ctrl+K ▸ Report from Sweeps shows the report too; an area's
    button while it shows goes to that area (the report does not stay behind it)."""
    _fresh(pg)
    _the_goal(pg)
    _step(pg, "results")
    pg.locator(".fr-answer").wait_for()
    assert pg.locator("[data-tab='report']").count() == 0
    _panel(pg, "Journal")                                              # the journal is in Results' More
    assert pg.locator("details.sw-journal-fold").count() == 1
    report = pg.locator(".areas button[data-area=report]")
    shown = "(() => { const s = window.__sv.state(); return s.area === 'recordings' && s.panel === 'report'; })()"
    report.click()
    pg.wait_for_function(shown)
    pg.wait_for_selector(".rd")
    report.click()                                                     # the same button goes back where it came from
    pg.wait_for_function("window.__sv.state().area === 'sweeps' && window.__sv.state().panel !== 'report'")
    pg.wait_for_selector(".sw-study-wrap")
    pg.keyboard.press("Control+k")
    pg.fill(".palette-input", "Report"); pg.keyboard.press("Enter")
    pg.wait_for_function(shown)
    pg.wait_for_selector(".rd")
    # an area's button while the report shows: that area, and Recordings then shows its plots, not the report
    pg.locator(".areas .area-btn", has_text="Sweeps").click()
    pg.wait_for_function("window.__sv.state().area === 'sweeps' && window.__sv.state().panel === null")
    pg.locator(".areas .area-btn", has_text="Recordings").click()
    pg.wait_for_function("window.__sv.state().area === 'recordings' && window.__sv.state().panel !== 'report'")


def test_how_each_set_is_judged_is_chosen_and_said(pg):
    """SX5: *Judge each set by* on the goal - the worst case by default, the mean ranks the sets otherwise; the goal's
    label says the choice; *Other outputs shown per set as* sits by the sets table and changes only the outputs."""
    _fresh(pg)
    _step(pg, "goals")
    _condition(pg, "roll_error_deg", "<=", 5)
    _optimize(pg, "energy_wh", "min")
    pg.wait_for_selector(".sw-side-step .sw-best-line:has-text('best energy_wh')")
    assert pg.locator("[data-testid=sw-judge]").input_value() == "worst"
    assert pg.locator(".sw-goal-part .sw-agg").count() == 0          # not in the Goal step any more
    _idle(pg)
    worst = pg.evaluate("window.__svSweeps.col('#goal').values")
    pg.locator("[data-testid=sw-judge]").select_option("mean")
    pg.wait_for_function("window.__svSweeps.col('#goal') && window.__svSweeps.col('#goal').judge === 'mean'")
    _idle(pg)
    mean = pg.evaluate("window.__svSweeps.col('#goal').values")
    assert mean != worst
    assert all(m <= w + 1e-3 for m, w in zip(mean, worst) if m == m and w == w)   # minimised: the mean is below the worst
    _step(pg, "results")
    pg.wait_for_selector(".sw-sets-bar [data-testid=sw-output-agg]")
    assert "mean over scenarios (minimize)" in pg.locator(".sw-sets-table thead").inner_text()
    pg.locator(".sw-sets-bar [data-testid=sw-output-agg]").select_option("max")
    _idle(pg)
    pg.wait_for_function("window.__svSweeps.col('overshoot_pct').agg === 'max'")
    assert pg.evaluate("window.__svSweeps.col('#goal').judge") == "mean"
