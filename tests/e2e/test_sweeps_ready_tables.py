"""SF-1: ready tables whose parameter sets were each measured at one wind only - put together, the answer is what was
measured (never "0 hold"), a best per wind; with wind left out no word of scenarios; the report and the reopened study
name the table worked on."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from test_features import edit_report, env, goto_folder, pg, save_as  # noqa: E402,F401
from test_sweeps_flow import _holding  # noqa: E402
from test_sweeps_data_columns import _add_table  # noqa: E402
from test_sweeps_flow import _bar_menu, _close_studies, _idle, _open_table, _step, _sweep_report, _to_sweeps  # noqa: E402
from columns_ui import row_of, set_kind  # noqa: E402

LIMIT = "[{column:'overshoot',op:'<=',value:10,mode:'all'}]"
LIMITS = "{ conditions: %s, goals: [{name:'',combine:'and',conditions:%s,optimize:[]}], goal: {column:'fuel',direction:'min'} }" % (LIMIT, LIMIT)


def _write(folder):
    """Kp is unique in each run; overshoot 5 or 15 (every third fails); fuel = 7 + the run's number / 10 + the table's."""
    want = {}
    for k, name in enumerate("ABC"):
        rows, hold = [], 0
        for i in range(30):
            over = 15 if i % 3 == 0 else 5
            hold += over <= 10
            rows.append(f"{1 + i * 0.13 + k * 0.01:.2f},{(i * 7 % 30) / 30 + 0.01:.2f},{(0, 5, 10)[(i + k) % 3]},{over + i / 100:.2f},{7 + i / 10 + k / 100:.2f}")
        (folder / f"design_{name}.csv").write_text("Kp,Ki,wind,overshoot,fuel\n" + "\n".join(rows) + "\n")
        want[f"design_{name}.csv"] = hold
    return want


def _limits(pg):
    pg.evaluate(f"window.__svSweeps.ask({LIMITS})")
    _idle(pg)


def test_three_tables_together_then_wind_left_out(pg, tmp_path):
    want = _write(tmp_path)
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "design_A.csv")
    _step(pg, "roles")
    for c, r in {"Kp": "param", "Ki": "param", "wind": "hold", "overshoot": "output", "fuel": "output"}.items():
        assert row_of(pg, f"{c}").get_attribute("data-role") == r, c
    _step(pg, "raw")
    _add_table(pg, tmp_path, "design_B.csv", 2)
    _add_table(pg, tmp_path, "design_C.csv", 3)
    _idle(pg)
    _step(pg, "roles")
    assert row_of(pg, "_source").get_attribute("data-role") == "option"      # compared, never a scenario
    # G12: with no goal the black button sets it, and nothing says "no axes"
    pg.locator(".sw-step-btn[data-flow=results]").click()
    pg.wait_for_selector(".rv-body[data-state=no_goal][data-busy='0']")
    assert pg.locator(".fr .btn.primary").all_inner_texts() == ["Set the goal"] and "No axes" not in pg.locator(".fr").inner_text()
    _step(pg, "roles")
    _limits(pg)
    # people test 8, 13: one count on every screen, where each was measured; and a ready table has no program
    bare = "document.querySelector('.ec-page').textContent.replace(/[\u2066-\u2069]/g, '')"
    pg.wait_for_function(f"{bare}.includes('60 meet it where they were measured')")
    text = pg.evaluate(bare)
    assert "each run at one wind of 3" in text and "60 of 90 combinations meet the limits, each at the wind it was run at" in text.replace("\u00a0", " "), text[:600]
    assert "program" not in text.lower() and "Values to run" not in text
    _step(pg, "results")
    card = pg.locator("[data-testid=sw-missed]")
    card.wait_for()
    assert "60 of 90 combinations meet the limit where they were measured" in plain(pg.locator(".fr-say").inner_text())
    pg.locator(".fr-back").first.click()                                         # (the helper opens the list)
    pg.wait_for_selector("[data-testid=sw-small] tbody tr")
    for name, n in want.items():
        row = pg.locator(f"[data-testid=sw-small] tr[data-who='{name[:-4]}']")               # W: each table at each wind, in one small table
        assert sum(int(x.split(" of ")[0]) for x in row.locator("td .linklike").all_inner_texts()) == n
    assert card.locator("[data-at]").count() == 3 and _holding(pg) == 60
    # K2, K3: *More* says no more than the headline - the choices at each wind, by the tables' names; the decision page the best at each wind
    pg.locator(".fr-acts [data-act=more]").click()
    pg.locator(".menu.ctx button", has_text="The design choices, compared").click()
    pg.wait_for_selector("[data-testid=sw-options-tree] .sw-opt-each li")
    text = pg.locator("[data-testid=sw-options-tree]").inner_text()
    assert pg.locator("[data-testid=sw-options-tree] .sw-opt-each li").count() == 9 and pg.locator(".sw-opt-each [data-star='1']").count() == 3
    assert "design_A" in text and "_source" not in text and ".csv" not in text and " vs " not in text, text
    pg.locator("[data-act=picture]").first.click()
    pg.locator(".fr-acts [data-act=more]").click()
    pg.locator(".menu.ctx button", has_text="Decide, in full").click()
    page = pg.frame_locator("iframe[name=sv-decision-app]")
    page.locator(".runners").wait_for()
    text = page.locator("body").inner_text()
    assert "best at each wind" in text.lower() and not [x for x in ("ecommended", "worst case", "every scenario", "_source", ".csv") if x in text], text
    pg.locator("[data-act=picture]").first.click()
    card.wait_for()
    # the report says the same, and names no worst case and no best over all
    html = _sweep_report(pg, "ready.html")
    assert "Each combination was measured at one wind only" in html and "The best at each wind" in html and "worst case" not in html
    _to_sweeps(pg)
    # G13: one table counted alone - the report is of that one by its name, says which are not counted, and tells no answer to an earlier question
    pg.locator(".tp-chip[data-chip='t:design_B.csv'] .tp-menu").click()
    pg.locator(".menu.ctx [data-cmd=tp-only]").click()
    pg.wait_for_selector(".tp-chip[data-chip='t:design_A.csv'][data-counted='0']")
    _idle(pg)
    pg.wait_for_function("document.querySelector('[data-testid=sw-picture]')?.dataset.points === '30'")          # the picture has its rows, and no other table's
    html = _sweep_report(pg, "only_b.html")
    assert "merged (" not in html and "Not counted: design_A, design_C" in html and "Iterations" not in html
    # J3: the report's own title follows what is counted ("design_A + design_B + design_C" was written before)
    edit_report(pg)                                                # read until now: its title is in the editor
    title = "() => document.querySelector('.rd-text').value.split('\\n').find((l) => l.startsWith('# '))"
    assert "<title>design_B</title>" in plain(html) and pg.evaluate(title) == "# design_B"
    _to_sweeps(pg)
    # J2: so does the page for the boss, under the name the study was saved by
    _bar_menu(pg, "Study", "Save the study")
    import time
    pg.route("**/api/sweep/save-text", lambda r: (time.sleep(3), r.continue_()))
    save_as(pg, "three_b.svsweep")
    pg.wait_for_selector(".toast:has-text('three_b.svsweep')")          # this save's own word: the report's "Saved: ...html" is still up
    pg.locator("[data-act=export]").click()
    pg.locator(".menu.ctx [data-cmd=sw-boss]").click()
    pg.wait_for_selector(".tp-boss-page[data-busy='0']")
    page = plain(pg.locator(".tp-boss-frame").get_attribute("srcdoc"))
    assert "three_b · design_B" in page and "merged (" not in page and "No recommendation yet" in page
    # my own words are the conclusion: the page does not say beside them that there is none
    pg.locator(".tp-boss-mine textarea").fill("Take design_B.")
    pg.wait_for_function("document.querySelector('.tp-boss-frame')?.srcdoc.includes('Take design_B.')")
    page = plain(pg.locator(".tp-boss-frame").get_attribute("srcdoc"))
    assert "<h1>My conclusion</h1>" in page and "No recommendation yet" not in page and "Choose one" not in page
    pg.keyboard.press("Escape")
    # a title that was typed stays, whatever is counted next
    _bar_menu(pg, "Study", "Report…")
    edit_report(pg)                                                # put there from Sweeps: it opens read
    pg.locator(".rd-text").fill(pg.locator(".rd-text").input_value().replace("# design_B", "# My three designs", 1))
    pg.locator(".rd-text").press("Tab")
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('# My three designs')")
    _to_sweeps(pg)
    pg.locator(".tp-all").click()
    pg.wait_for_selector(".tp-chip[data-chip='t:design_A.csv'][data-counted='1']")
    _idle(pg)
    _bar_menu(pg, "Study", "Report…")
    pg.wait_for_selector(".rd-text")
    assert pg.evaluate(title) == "# My three designs"
    _to_sweeps(pg)
    # wind left out: every Kp + Ki is one run - no word of scenarios, and where the best was measured
    _step(pg, "roles")
    set_kind(pg, "wind", "ignore")
    _idle(pg)
    _step(pg, "results")
    pg.wait_for_selector("[data-testid=sw-best]")
    text = pg.locator("[data-testid=sw-best]").inner_text() + pg.locator("[data-testid=sw-worth]").inner_text() + f" {_holding(pg)} of 90"
    assert "wind was not taken into account; the best was measured at wind" in text and "60 of 90" in text.replace("\n", " ")
    assert "worst" not in text and "scenario" not in text, text            # (a combination is a choice of Kp + Ki)
    # the whole-screen decision and the design choices say the same: no scenario, and where each was measured
    pg.locator(".fr-acts [data-act=more]").click()
    pg.locator(".menu.ctx button", has_text="Decide, in full").click()
    page = pg.frame_locator("iframe[name=sv-decision-app]")
    page.locator(".runners").wait_for()
    text = plain(page.locator("body").inner_text())
    assert "wind was not taken into account; the best was measured at wind" in text and "worst" not in text and "scenario" not in text, text
    pg.locator("[data-act=picture]").first.click()
    pg.locator(".fr-acts [data-act=more]").click()
    pg.locator(".menu.ctx button", has_text="The design choices, compared").click()
    pg.wait_for_selector("[data-testid=sw-options-tree] [data-at]")
    assert pg.locator("[data-testid=sw-options-tree] [data-at]").count() == 3


def test_the_table_worked_on_names_the_report_and_the_reopened_study(pg, tmp_path):
    _write(tmp_path)
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "design_A.csv")
    _add_table(pg, tmp_path, "design_B.csv", 2)
    pg.locator(".tp-details-btn").click()
    pg.locator(".sw-table-item .sw-table-name", has_text="design_B.csv").click()                      # one of them by itself
    pg.wait_for_function("document.querySelector('.sw-tbl-pill.on').innerText.includes('design_B.csv')")
    _limits(pg)
    _bar_menu(pg, "Study", "Report…")
    edit_report(pg)
    pg.wait_for_function("(document.querySelector('.rd-text')?.value || '').includes('[[sweep design_B]]')", timeout=30000)
    _to_sweeps(pg)
    _bar_menu(pg, "Study", "Save the study")
    save_as(pg, "three.svsweep")
    pg.wait_for_selector(".toast:has-text('Saved')")
    pg.wait_for_function("document.querySelector('.sw-tbl-pill.on').innerText.includes('three')")
    _close_studies(pg)
    _bar_menu(pg, "Open", "Open a saved study")
    goto_folder(pg, pg.env["out"])
    pg.locator(".dialog .fs-row", has_text="three.svsweep").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".sw-steps")
    pg.wait_for_function("document.querySelector('.sw-tbl-pill.on').innerText.replace(/\\s+/g, ' ').includes('three · design_B.csv')")
    assert "design_B.csv" in pg.locator("footer.status").inner_text() and "design_A" not in pg.locator("footer.status").inner_text()


def test_a_study_of_before_says_which_edits_it_knows_by_row_only(pg, tmp_path):
    """A value fixed by hand was kept by its row: the study opens, uses it, and says so; from then on it is kept with its run - and one whose run is
    gone is not used, and named."""
    _write(tmp_path)
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "design_A.csv")
    _limits(pg)
    doc = pg.evaluate("window.__svSweeps.doc()")
    _close_studies(pg)
    doc["question"]["cells"] = [{"row": 2, "column": "fuel", "value": 1}]
    side = "[data-testid=sw-worth]"
    pg.evaluate("d => window.__svSweeps.state().open(d.path, d)", doc)
    pg.wait_for_function("window.__svSweeps.doc()?.question.cells?.[0].run?.Kp > 0")
    _step(pg, "results")
    pg.wait_for_selector(f"{side}:has-text('kept by its row number only')")
    doc = pg.evaluate("window.__svSweeps.doc()")
    assert doc["question"]["cells"][0]["old"] is True
    _close_studies(pg)
    f = tmp_path / "design_A.csv"
    rows = f.read_text().splitlines()
    f.write_text("\n".join([*rows[:3], *rows[4:]]) + "\n")                       # that run is gone
    pg.evaluate("d => window.__svSweeps.state().open(d.path, d)", doc)
    pg.wait_for_selector(".sw-steps")
    _step(pg, "results")
    pg.wait_for_selector(f"{side}:has-text('its run is not in the table any more')")
    assert "Kp 1.26" in pg.locator(side).inner_text()


def test_a_ready_table_saves_its_columns_and_loads_them_on_another(pg, tmp_path):
    """FIN-1 A4: *Save these columns...* and *Load columns...* stand in a ready table's Columns too."""
    _write(tmp_path)
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "design_A.csv")
    _step(pg, "roles")
    set_kind(pg, "Ki", "ignore")
    pg.locator(".ec-page .pl-save-columns").click()
    pg.locator(".dialog input").fill("my columns")
    pg.locator(".dialog-foot .btn.primary").click()
    pg.wait_for_selector(".toast:has-text('my columns')")
    set_kind(pg, "Ki", "param")
    pg.locator(".ec-page .pl-load-columns").click()
    pg.locator(".sw-tpl .sw-tpl-item", has_text="my columns").dblclick()
    pg.wait_for_function("document.querySelector('.sw-goal-table tr[data-col=\"Ki\"]').dataset.role === 'ignore'")
