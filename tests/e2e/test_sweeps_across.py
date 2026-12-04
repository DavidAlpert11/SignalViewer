"""TR1 - TR3: Sweeps' Results ▸ Across a column - the tuning chosen for one payload, run at the others (the example
*a sweep: one tuning at every payload*): the summary per choice, the loss table with the condition that fails, the
margins with the limiting one, the settings kept in the study, and its report saved."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, goto_folder, pg, save_as, open_example  # noqa: E402,F401


def _open(pg):
    open_example(pg, "sweepAcross")
    pg.wait_for_function("window.__svSweeps && window.__svSweeps.idle() && window.__svSweeps.doc()?.view.center === 'across'")
    pg.wait_for_selector("[data-testid=across] .sw-across-summary li >> nth=3", timeout=30000)


def test_the_example_opens_on_across_a_column(pg):
    _open(pg)
    v = pg.locator("[data-testid=across]")
    assert pg.locator("[role=tab][data-tab=across]").get_attribute("aria-selected") == "true"
    one = v.locator(".sw-across-summary li[data-anchor='1']").inner_text()
    assert "holds at 1 of 3 values" in one and "fails at 2 (tracking_error_deg <= 4)" in one
    rob = v.locator(".sw-across-summary li[data-anchor='*']").inner_text()
    assert "kp = 1.2, kd = 0.15, filter_hz = 40" in rob and "holds at 3 of 3 values" in rob
    assert "motor_temp_c <= 85" in rob                                   # its limit at 3 kg
    m = v.locator(".sw-across-matrix")
    assert m.locator("td[data-holds='0']").count() == 5                  # every failing cell of the example
    assert "overshoot_pct <= 12" in m.locator("tbody tr").nth(2).locator("td").first.inner_text()
    assert v.locator(".sw-across-col.binding").count() == 12             # 4 sets x 3 values: one limiting each
    assert v.locator("svg circle.sw-across-pt").count() + v.locator("svg text.sw-across-x").count() == 12
    # TR2: the goal and each condition run by run - 4 sets x 3 values x 6 scenarios on each of the 4 charts, none left out
    assert v.locator("figure[data-violins]").count() == 4
    assert v.locator("figure[data-violins='energy_wh'] circle.sw-across-run").count() == 72
    assert v.locator("figure[data-violins='energy_wh'] .sw-across-violin.fails").count() == 5
    over = v.locator("figure[data-violins='overshoot_pct <= 12']")
    assert over.locator("circle.sw-across-run.past").count() == 10       # 6 of 6 (chosen for 2) + 4 of 6 (for 3) at 1 kg
    assert any("6/6" in x for x in over.locator(".sw-across-vlabel").all_text_contents())
    # TR3: each chosen set run by run as a parallel plot - 4 plots, 18 runs each (3 payloads x 6 scenarios)
    assert v.locator("figure[data-parallel]").count() == 4
    assert v.locator("figure[data-parallel] path.sw-across-pline").count() == 72
    assert v.locator(".sw-across-parallel").get_attribute("data-colour") == "energy_wh"   # the goal by default


def test_settings_follow_and_are_kept(pg):
    _open(pg)
    v = pg.locator("[data-testid=across]")
    v.locator(".sw-across-anchors label", has_text="2").locator("input").uncheck()
    pg.wait_for_function("JSON.stringify(window.__svSweeps.doc().question.across.anchors) === '[1,3]'")
    pg.wait_for_function("document.querySelectorAll('[data-testid=across] .sw-across-summary li').length === 3")
    v.locator("input[aria-label='Best sets per value']").fill("2")
    pg.wait_for_function("document.querySelectorAll('[data-testid=across] .sw-across-matrix tbody tr').length === 5")   # 2 + 2 + the robust one: one set only holds at every payload
    pg.evaluate("document.activeElement.blur()")                         # out of the field: the app's Undo, not the field's
    pg.keyboard.press("Control+z")                                       # one undo step per change
    pg.wait_for_function("(window.__svSweeps.doc().question.across.top ?? 1) === 1")
    v.locator("select[aria-label='Column']").select_option("filter_hz")
    pg.wait_for_selector("[data-testid=across] .sw-across-matrix th:has-text('at filter_hz = 80')")


def test_the_report_is_saved(pg):
    _open(pg)
    v = pg.locator("[data-testid=across]")
    v.locator("select[aria-label='Colour by']").select_option("#rank")       # the parallel plot by the set's rank there
    pg.wait_for_function("window.__svSweeps.doc().question.across.colour === '#rank'")
    assert v.locator("figure[data-parallel='1'] path.sw-across-pline.none").count() == 12   # no rank where it fails (2 kg, 3 kg)
    v.locator(".sw-across-words summary").click()                         # the report's own words, kept in the study
    field = v.locator(".sw-across-word[data-key='summary'] input")
    field.fill("In short")
    pg.evaluate("document.activeElement.blur()")
    pg.wait_for_function("window.__svSweeps.doc().question.across.texts?.en?.summary === 'In short'")
    pg.locator("[data-testid=across] .sw-across-save").click()
    save_as(pg, "across.md")
    path = os.path.join(pg.env["out"], "across.md")
    for _ in range(100):
        if os.path.exists(path) and os.path.getsize(path) > 1000:
            break
        pg.wait_for_timeout(100)
    text = open(path, encoding="utf-8").read()
    assert "## In short" in text and "Robust (every value)" in text and "data:image/png;base64," in text
    assert "Each chosen set, run by run" in text and "the set's rank at that value" in text
