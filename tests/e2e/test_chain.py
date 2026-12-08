"""N16: the guidance-navigation-control chain end to end - the example's *End to end* find opens a tab per stage, each
element titled with its status; the toast counts the errors and opens the ready report *End to end*, whose final table
names each planted fault in its stage; Settings carry the chain's bounds; Name your signals builds such a recording.

    python -m pytest tests/e2e/test_chain.py -q
"""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_example, pg  # noqa: E402,F401
from test_report_doc import preview_has  # noqa: E402


def test_end_to_end_tabs_and_the_report_with_its_final_table(pg):
    open_example(pg, "gncEndToEnd")
    chip = pg.locator(".found-chip.found-gnc")
    chip.wait_for(timeout=30000)
    assert "7 stages of the chain" in chip.inner_text()
    chip.click()
    # a tab per stage, named with its status mark; the model's data has no time plot (it is in the report)
    pg.wait_for_function("['✖ 6-DOF on its own', '✖ Sensors', '✖ Guidance', '✖ Control', '◐ Actuators (servos)', '◐ Mixer']"
                         ".every(n => window.__sv.state().ws.tabs.some(t => t.name === n))", timeout=40000)
    titles = S(pg, "s.ws.tabs.find(t => t.name === '✖ Control').plots.map(p => p.title)")
    assert "✖ ctrl.q · rate" in titles and "✔ ctrl.p · rate" in titles, titles
    # the command dashed under its response, the mode a lane over the plots
    q = S(pg, "s.ws.tabs.find(t => t.name === '✖ Control').plots.find(p => p.title.includes('ctrl.q'))")
    assert [x["sig"].split("/", 1)[1] for x in q["signals"]] == ["ctrl.q", "ctrl.q_cmd"] and q["signals"][1].get("lineStyle") == "dash"
    assert S(pg, "s.ws.tabs.find(t => t.name === '✖ Control').sharedStates[0]").endswith("/mode")
    toast = pg.locator(".toast", has_text="End to end is open")
    toast.wait_for(timeout=40000)
    assert "6 errors" in toast.inner_text(), toast.inner_text()
    toast.locator("button", has_text="The report with the final table").click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('[[chain table]]')", timeout=20000)
    text = S(pg, "s.ws.report.doc.text")
    assert text.index("[[chain sixdof]]") < text.index("[[chain mixer]]") < text.index("[[chain table]]")
    preview_has(pg, "Which part has errors or limitations", "Verdict: 6 error(s)", "Cnβ &gt; 0", "bias 8.00",
                "waypoint 3 passed 150 m away", "a V-tail mixer", "moves at most 30.0/s", "not in control in MANUAL")


def test_settings_have_the_chains_bounds_and_the_guide_its_rows(pg):
    pg.locator(".topbar .menubar-btn", has_text="Help").click()
    pg.locator(".menu.ctx button", has_text="Name your signals").first.click()
    pg.locator(".dialog.naming").wait_for()
    for r in ("sixdof", "sensors", "loops", "rates", "servos", "mixer"):
        assert pg.locator(f".naming-row.naming-{r}").count() == 1, r
    pg.locator(".naming-end-to-end").click()
    head = pg.locator(".dialog.naming pre.naming-header").inner_text()
    assert "gdn.spd_weight" in head and "mix.thrust" in head and "6dof.alpha" in head, head[:400]
    pg.keyboard.press("Escape")
    assert S(pg, "s.autoEvents.wpRadius") == 50 and S(pg, "s.autoEvents.alphaMax") == 20
