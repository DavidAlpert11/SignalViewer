"""A table as a supplier sends it - a title above the names, units under them, blanks that mean "as above", a mean at the bottom: what was read so is
said on Columns with its row, and a person may choose otherwise, and take it back."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg, set_language  # noqa: E402,F401
from test_sweeps_flow import _idle, _to_sweeps  # noqa: E402
from test_sweeps_ready_tables import _close_studies, _open_table, _step  # noqa: E402

BODY = "Test report 2281;;;;\n\nSample;Primer;Cure;Repeat;Peel\nNo.;;°C;;N/mm\n" + "".join(
    f"{i * 6 + c * 2 + k + 1};{p if c == k == 0 else ''};{80 + 20 * c if k == 0 else ''};{k + 1};{3 + i + c / 3 + k / 7:.2f}\n".replace(".", ",")
    for i, p in enumerate(("P-10", "P-20", "P-30")) for c in range(3) for k in range(2)).replace("P,", "P-") + "Total / mean;;;;4,5\n"


def _plain(x):
    return "".join(c for c in x if c not in "\u2066\u2067\u2068\u2069\u200e")


def test_the_reading_is_said_and_may_be_chosen(pg, tmp_path):
    (tmp_path / "lab.csv").write_text("\ufeff" + BODY, encoding="utf-8")
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "lab.csv")
    _step(pg, "roles")
    line, note = pg.locator("[data-testid=sw-read-as]"), pg.locator("[data-testid=sw-file-read]")
    assert "18 runs" in _plain(line.inner_text()) and "names in row 3" in _plain(line.inner_text()) and "decimal comma" in _plain(line.inner_text())
    line.locator("[data-act=file-read-all]").click()
    assert "The names of the columns are in row 3 of the file" in _plain(note.inner_text()) and "Row 4 of the file has the units" in _plain(note.inner_text())
    assert pg.evaluate("window.__svSweeps.doc().columns.map((c) => c.name)") == ["Sample", "Primer", "Cure", "Repeat", "Peel"]
    assert pg.locator("tr[data-col='Peel']").inner_text().startswith("Peel [N/mm]")
    pg.locator(".ec-more").click()                                               # the tools that put a table right are in front
    assert "Table tools" in [x.strip() for x in pg.locator(".menu.ctx button").all_inner_texts()]
    pg.keyboard.press("Escape")
    line.locator("[data-act=file-read]").click()
    rows = pg.locator(".frd-rows tr")
    assert rows.nth(0).inner_text().split()[1:3] == ["Test", "report"] and pg.locator(".frd-rows tr.names").get_attribute("data-row") == "3"
    lead = pg.locator(".ec-lead").inner_text()
    pg.locator("[data-act=frd-fill]").uncheck()
    pg.locator("[data-act=frd-take]").click()
    pg.wait_for_selector(".frd", state="detached")
    _idle(pg)
    pg.wait_for_function("() => window.__svSweeps.doc().tables[0].recipe.read?.fill === false")
    pg.wait_for_function("(was) => document.querySelector('.ec-lead').innerText !== was", arg=lead)         # (blank is one more Primer)
    line.locator("[data-act=file-read]").click()
    pg.locator("[data-act=frd-auto]").click()
    pg.wait_for_function("(was) => document.querySelector('.ec-lead').innerText === was", arg=lead)
    assert not pg.evaluate("window.__svSweeps.doc().tables[0].recipe.read")


def _press():
    out = "Druck;Zeit;Temp;Kraft;Leck\n"
    for p in (40, 80, 100):
        for z in ("1,5", "2,5"):
            for w in (20, 60):
                v = 1450 - abs(p - 80) * 9 - (w - 20) * 4 + p % 7 - (90 if z == "1,5" else 0)
                out += f"{p};{z};{w};{f'{v:,}'.replace(',', '.')};{f'{p / 32:.2f}'.replace('.', ',')}\n"
    return out


def test_what_can_be_read_in_two_ways_is_asked_and_answered_with_a_click(pg, tmp_path):
    (tmp_path / "press.csv").write_text(_press(), encoding="utf-8")
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "press.csv")
    _step(pg, "roles")
    ask = pg.locator("[data-testid=sw-asks]")
    assert "What do the numbers of Kraft mean" in _plain(ask.inner_text()) and ask.locator("button").count() == 2
    assert "(now)" in ask.locator("[data-now='1']").inner_text() and "." not in _plain(ask.locator("[data-now='1']").inner_text())
    kraft = "() => { const s = window.__svSweeps.state(); return s.studies[s.active].columns.find((c) => c.name === 'Kraft').max; }"
    assert pg.evaluate(kraft) > 1000
    _step(pg, "results")                                                        # ... on Results too: a best that hangs on it is not shown alone
    pg.wait_for_selector("[data-testid=sw-asks]")
    assert "12 runs" in _plain(pg.locator("[data-testid=sw-worth] [data-testid=sw-read-as]").inner_text())
    ask.locator("[data-now='0']").click()
    pg.wait_for_selector("[data-testid=sw-asks]", state="detached")
    _idle(pg)
    assert pg.evaluate(kraft) < 1000 and pg.evaluate("Object.values(window.__svSweeps.doc().tables[0].recipe.read.marks).join()") == "."
    # taken back in the dialog; there a row is left out, a unit is written
    pg.locator("[data-testid=sw-read-as] [data-act=file-read]").click()
    pg.locator("[data-act=frd-mark]").select_option(",")
    pg.locator("[data-act=frd-drop]").fill("12-13")
    pg.locator(".frd-way select").last.select_option("Kraft")
    pg.locator("[data-act=frd-unit]").fill("N")
    pg.locator("[data-act=frd-take]").click()
    pg.wait_for_selector(".frd", state="detached")
    _idle(pg)
    pg.wait_for_function("() => { const s = window.__svSweeps.state(); return s.studies[s.active].rows === 10; }")
    assert pg.evaluate(kraft) > 1000 and "2" in _plain(pg.locator("[data-testid=sw-read-as]").inner_text())
    _step(pg, "roles")
    assert pg.locator("tr[data-col='Kraft']").inner_text().startswith("Kraft [N]")
    # Undo right after a reading takes the reading back, not the limit set before it; Redo reads it so again
    pg.evaluate("window.__svSweeps.state().updateGoal({ conditions: [{ column: 'Kraft', op: '>=', value: 1100, mode: 'all' }] })")
    _idle(pg)
    pg.wait_for_timeout(1100)
    pg.locator("[data-testid=sw-read-as] [data-act=file-read]").click()
    pg.locator("[data-act=frd-mark]").select_option(".")
    pg.locator("[data-act=frd-take]").click()
    pg.wait_for_selector(".frd", state="detached")
    pg.wait_for_function(f"() => ({kraft})() < 1000")
    limits = "window.__svSweeps.doc().question.conditions.length"
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"() => ({kraft})() > 1000")
    assert pg.evaluate(limits) == 1
    pg.keyboard.press("Control+y")
    pg.wait_for_function(f"() => ({kraft})() < 1000")
    assert pg.evaluate(limits) == 1
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"() => ({kraft})() > 1000")
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"() => {limits} === 0")


def test_another_sheet_and_a_bound_that_meets_the_limit(pg, tmp_path):
    import pandas as pd
    with pd.ExcelWriter(tmp_path / "two.xlsx") as x:
        pd.DataFrame({"duty": [1, 2, 3], "temp": [54.1, 66, 77]}).to_excel(x, sheet_name="Heater", index=False)
        pd.DataFrame({"valve": ["A", "A", "A", "B", "B", "B"], "gap": [20, 30, 40] * 2, "leak": ["1.6", "<0.05", "0.2", "1.5", "0.1", "0.4"], "cycles": [39516, 42548, 28883, 9983, 24855, 21800],
                      "remark": ["rerun"] + [None] * 5}).to_excel(x, sheet_name="Valves", index=False)
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "two.xlsx")
    _step(pg, "roles")
    pg.locator("[data-testid=sw-read-as] [data-act=file-read]").click()
    pg.locator("[data-act=frd-sheet]").select_option("Valves")
    pg.wait_for_selector("tr[data-col='leak']")
    _idle(pg)
    assert "filled in 1 of 6 runs" in pg.locator("tr[data-col='remark']").inner_text() and pg.locator("[data-testid=sw-not-numbers]").count() == 1
    pg.evaluate("window.__svSweeps.state().updateGoal({ conditions: [{ column: 'leak', op: '<=', value: 0.3, mode: 'all' }], optimize: [{ column: 'cycles', direction: 'max', weight: 1 }] })")
    _idle(pg)
    pg.wait_for_selector("[data-testid=sw-not-numbers]", state="detached")                    # (it is judged: nothing of it is read as empty)
    _step(pg, "results")
    pg.wait_for_function("() => document.querySelector('.sw-flow[data-flow=results]').innerText.includes('42548')")
    assert "are bounds" in pg.locator("[data-testid=sw-worth]").inner_text() or "is a bound" in pg.locator("[data-testid=sw-worth]").inner_text()


def test_a_file_that_is_no_table_is_refused_in_the_language_of_the_page(pg, tmp_path):
    (tmp_path / "page.xls").write_text("<html><table><tr><td>Kp</td></tr></table></html>")
    _to_sweeps(pg)
    _close_studies(pg)
    set_language(pg, "he")
    try:
        pg.evaluate("(p) => { void window.__svSweeps.state().open(p); }", str(tmp_path / "page.xls"))
        pg.wait_for_function("() => window.__sv.state().toasts.some((x) => x.text.includes('אינו טבלה') && x.text.includes('דף אינטרנט'))")
    finally:
        set_language(pg, "en")
