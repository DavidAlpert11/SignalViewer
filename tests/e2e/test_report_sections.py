"""RP2 (owner, 2026-12-10): the delivered report folds its sections - the answer open, each section one line with its
status and first sentence; a stage opens to its table and plots (drawn at their width); a link opens its section;
Open all / Close all; printing opens everything."""
import os
import subprocess
import sys

import pytest

pytest.importorskip("playwright.sync_api")

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
EX = os.path.join(ROOT, "examples", "gnc_end_to_end")


@pytest.fixture(scope="module")
def page_file(tmp_path_factory):
    out = str(tmp_path_factory.mktemp("rep") / "gnc.html")
    subprocess.run([sys.executable, "-m", "signalviewer.cli", "report", "--doc", os.path.join(EX, "mission_run_report.md"),
                    os.path.join(EX, "mission_run.csv"), "--out", out], cwd=os.path.join(ROOT, "backend"), check=True,
                   capture_output=True, timeout=300)
    return out


def test_the_end_to_end_report_folds_by_stage(browser, page_file):
    pg = browser.new_page(viewport={"width": 1280, "height": 900})
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto("file://" + page_file)
    pg.wait_for_function("document.querySelectorAll('details.sec').length > 5")
    assert pg.evaluate("[...document.querySelectorAll('details.sec')].every((d) => !d.open)")
    assert pg.evaluate("document.body.scrollHeight") < 2500                       # was 13,400 px, everything open
    stage = pg.locator("details.sec2", has=pg.locator("h2", has_text="Stage by stage"))
    # the worst under it - the chain's own bounds give observations (spec ★ A2): amber, never the red of a Fail
    summ = stage.locator(":scope > summary")
    assert summ.locator(".st-error").count() == 0 and (summ.locator(".st-limit").count() == 1 or "⚠" in summ.inner_text())
    stage.locator(":scope > summary").click()
    control = stage.locator("details.sec3", has=pg.locator("h3", has_text="Control"))
    control.locator(":scope > summary").click()
    canvas = control.locator("section.plot canvas").first
    canvas.wait_for()
    pg.wait_for_function("(c) => c.getBoundingClientRect().width > 600", arg=canvas.element_handle())   # at its width
    pg.locator(".sec-ctl button[data-sec='close']").click()
    assert pg.evaluate("[...document.querySelectorAll('details.sec')].every((d) => !d.open)")
    pg.evaluate("location.hash = 'h-navigation'")                              # a link to a heading opens its sections
    pg.wait_for_function("document.getElementById('h-navigation').closest('details.sec3').open"
                         " && document.getElementById('h-navigation').closest('details.sec2').open")
    pg.locator(".sec-ctl button[data-sec='close']").click()
    pg.locator("details.more > summary").click()                               # and N more - unfolds in place
    more = pg.locator("details.more li")
    assert more.count() >= 3                             # (what the list of findings says is not said again in it)
    pg.locator("main li", has_text="ctrl.q was up to").first.locator("a", has_text="details").click()
    pg.wait_for_function("document.getElementById('h-control').closest('details.sec3').open")   # the stage it was found in
    pg.emulate_media(media="print")
    pg.evaluate("window.dispatchEvent(new Event('beforeprint'))")
    assert pg.evaluate("[...document.querySelectorAll('details.sec')].every((d) => d.open)")
    assert errors == []
    pg.close()
