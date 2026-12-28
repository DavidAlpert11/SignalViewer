"""A person's own table (the fourth checker, 2026-12-25): the column that numbers the runs is no input, one count of the rows with no result on every screen, a
cell that is not a number is told until it is answered, a combination whose result is missing is neither ✓ nor ✗, one ★ on the picture, no empty Pareto chart."""
import re

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_flow import _close_studies, _idle, _open_table, _step, _to_sweeps  # noqa: E402
from columns_ui import row_of  # noqa: E402


def _table(folder):
    rows = ["run #,Kp gain,Ki gain,load,settling,fuel [kg],overshoot (%)"]
    n = 0
    for kp in (1, 1.5, 2, 2.5):
        for ki in (0.1, 0.3, 0.6):
            for k, load in enumerate(("light", "heavy")):
                n += 1
                time, fuel, over = 10 / kp + k * .4 + ki / 9, 2 * kp + k + ki, 3 * kp + 5 * ki + k
                rows.append(f"{n},{kp},{ki},{load},{'' if n == 5 else round(time, 3)},{'not measured' if n == 9 else round(fuel, 3)},{round(over, 2)}")
    (folder / "supplier.csv").write_bytes(("\n".join(rows) + "\n").encode())


def test_a_persons_own_table(pg, tmp_path):
    _table(tmp_path)
    _to_sweeps(pg); _close_studies(pg); _open_table(pg, str(tmp_path), "supplier.csv"); _idle(pg)
    ask = lambda *cols: (pg.evaluate("""(cols) => { const c = [{column: "overshoot (%)", op: "<=", value: 8, mode: "all"}], o = cols.map((x) => ({column: x, direction: "min", weight: 1}));
        window.__svSweeps.ask({goals: [{name: "", combine: "and", conditions: c, optimize: o}], conditions: c, objectives: o.length > 1 ? o : [], goal: {column: cols[0], direction: "min"}}); }""", list(cols)), _idle(pg))    # noqa: E731
    ask("settling", "fuel [kg]")
    _step(pg, "roles")
    assert row_of(pg, "run #").get_attribute("data-role") == "ident"
    pg.wait_for_function("() => document.querySelector('[data-n=\"2\"].sw-warn-txt')?.innerText.includes('2 rows have no result')")
    note = pg.locator("[data-testid=sw-not-numbers]")
    assert "not measured" in note.inner_text()
    _step(pg, "results")
    pg.wait_for_selector("[data-testid=sw-places] tbody")
    assert "2 of 24 rows have no result" in pg.locator(".fr").inner_text() and note.count() == 1
    note.locator("button").click()
    note.wait_for(state="detached")
    head = pg.locator("[data-testid=sw-places] thead").inner_text()
    assert "settling" in head and "fuel [kg]" in head                     # each goal's number, not the first one's alone
    pg.locator("[data-act=all]").click()
    marks = pg.locator(".sw-sets-table tbody tr td.st-2").all_inner_texts()
    shown = pg.locator(".sw-show select").first.inner_text()
    assert f"({marks.count('✓')})" in shown and f"Fail ({marks.count('✗')})" in shown and marks.count("–") >= 1, (marks, shown)
    pg.locator(".fr-list [data-act=picture]").click()
    # one goal: what was asked about has no star of its own
    ask("settling")
    pg.locator("[data-act=what-if]").click()
    pg.locator(".ask-form select").nth(0).select_option("Kp gain")
    pg.locator(".ask-form select").nth(1).select_option(index=1)
    pg.wait_for_selector(".ask-form .ask")
    assert re.search(r"settling\W+[\d.]+", pg.locator(".ask-form .ask").inner_text())
    pg.wait_for_function("() => document.querySelectorAll('[data-testid=sw-picture] [data-mark=star]').length === 1")


def test_a_second_goal_taken_back_leaves_no_empty_chart(pg, tmp_path):
    _table(tmp_path)
    _to_sweeps(pg); _close_studies(pg); _open_table(pg, str(tmp_path), "supplier.csv"); _idle(pg)
    ask = lambda *cols: (pg.evaluate("""(cols) => { const o = cols.map((x) => ({column: x, direction: "min", weight: 1}));
        window.__svSweeps.ask({goals: [{name: "", combine: "and", conditions: [], optimize: o}], conditions: [], objectives: o.length > 1 ? o : [], goal: {column: cols[0], direction: "min"}}); }""", list(cols)), _idle(pg))    # noqa: E731
    ask("settling", "fuel [kg]")
    _step(pg, "results")
    pg.locator(".fr-acts [data-act=more]").click()
    pg.locator(".menu.ctx button", has_text="trade").first.click()
    pg.wait_for_selector(".sw-pane")
    kinds = "() => [...document.querySelectorAll('.sw-pane select')].map((x) => x.value)"
    assert "pareto" in pg.evaluate(kinds)
    ask("settling")
    pg.wait_for_function("() => ![...document.querySelectorAll('.sw-pane select')].some((x) => x.value === 'pareto')")
    assert "Pareto needs" not in pg.locator(".app").inner_text()


def test_results_shows_the_answer_not_the_combination_opened_over_it(pg, tmp_path):
    _table(tmp_path)
    _to_sweeps(pg); _close_studies(pg); _open_table(pg, str(tmp_path), "supplier.csv"); _idle(pg)
    pg.evaluate("window.__svSweeps.ask({goal: {column: 'settling', direction: 'min'}})"); _idle(pg)
    _step(pg, "results")
    pg.locator("[data-testid=sw-places] tbody").first.click()
    pg.wait_for_selector("[data-act=choose-this]")
    pg.locator(".sw-step-btn[data-flow=results]").click()
    pg.wait_for_selector("[data-act=choose-this]", state="detached")
