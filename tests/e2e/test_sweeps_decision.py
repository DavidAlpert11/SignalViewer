"""TR14 / TR16 (owner, 2026-12-07): one Across report - saved from Sweeps ▸ Across (*Save the report…*) it is the
Report document's own page (the same writer as *Put in the report*), its decision part the live decision page; opened
as a file by itself (no server): the recommendation and the decision needed, Tune for…, Apply, Present (9 slides, the
keys, Esc, the whole window), and the Hebrew page right to left."""
import os
import subprocess
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg, save_as, open_example  # noqa: E402,F401
from test_report_doc import preview_has  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EXAMPLE = os.path.join(ROOT, "examples", "sweeps", "mission_assumptions_report.html")


class _Block:
    """The report page's decision block (its own frame): its locators and scripts, the page's keyboard."""
    def __init__(self, page, frame, errors):
        self.page, self.frame, self.errors, self.keyboard = page, frame, errors, page.keyboard

    def __getattr__(self, name):
        return getattr(self.frame, name)


def _page(browser, path, hash_=""):
    ctx = browser.new_context(viewport={"width": 1400, "height": 900}, locale="en-US")
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("file://" + path + hash_)
    page.wait_for_selector("iframe.sv-dec")
    frame = None
    for _ in range(100):
        frame = page.frame(name="sv-decision")
        if frame:
            break
        page.wait_for_timeout(100)
    frame.wait_for_function("window.__svDecision && document.querySelector('#mVerdict .big')")
    return _Block(page, frame, errors)


def test_saved_from_sweeps(pg, browser):
    open_example(pg, "sweepAssumptions")
    pg.wait_for_function("window.__svSweeps && window.__svSweeps.idle() && window.__svSweeps.doc()?.view.center === 'across'")
    btn = pg.locator("[data-testid=across] .sw-across-save")          # TR16: one report - the decision page with it in
    btn.wait_for(state="visible", timeout=60000)
    pg.wait_for_function("!document.querySelector('[data-testid=across] .sw-across-save').disabled", timeout=60000)
    btn.click()
    save_as(pg, "decision.html")
    path = os.path.join(pg.env["out"], "decision.html")
    for _ in range(200):
        if os.path.exists(path) and "</html>" in open(path, encoding="utf-8").read()[-200:]:       # all of it written
            break
        pg.wait_for_timeout(100)
    page = _page(browser, path)
    assert "Same answer as Signal Viewer for every case" in page.locator("#check").text_content()
    assert page.locator("#mVerdict .big").inner_text().startswith("Tune for 2 / 6 / 20")   # the study's 3 assumptions
    assert page.locator("#tuneBtns button.tb").count() == 26
    # the report's own page around it: the block as tall as its content, the part's printed words hidden, every part after
    page.page.wait_for_function("parseInt(document.querySelector('iframe.sv-dec').style.height) > 1500")
    assert page.page.locator(".sv-dec-static").count() >= 3 and page.page.locator(".sv-dec-static:visible").count() == 0
    assert "payload_kg / wind_mps / air_temp_c is not known" in page.page.locator("h1").first.inner_text()
    assert page.page.locator("h2", has_text="Summary").count() == 1
    assert not page.errors
    # Put in the report: the same report as the writer's own text in the Report, the decision first
    pg.locator("[data-testid=across] .sw-across-report").click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('[[sweep across decision]]')")
    text = pg.evaluate("window.__sv.state().ws.report.doc.text")
    assert text.index("[[sweep across decision]]") < text.index("[[sweep across summary]]")
    preview_has(pg, "Recommendation", "Decision needed")                    # the part made live in the Report


def test_tune_for_apply_and_present(browser):
    page = _page(browser, EXAMPLE)
    rec = page.locator("#mVerdict")
    assert "Tune for payload_kg = 2: kp = 1.4, kd = 0.12, filter_hz = 60" in rec.locator(".big").inner_text()
    assert "tracking_error_deg limit broken by 6.2%" in page.locator("#mDecide").inner_text()   # TR23: the risk in the decision
    items = page.locator("#mDecide li")
    # R48-B5: the loosened limits said once - in What it would take (bars, one Apply); the decision links to it
    assert items.count() == 3 and "What it would take" in items.nth(1).inner_text() and items.nth(1).locator("button").count() == 0
    assert "4.21" in page.locator("#trade").inner_text() and "+5.2%" in page.locator("#trade").inner_text()
    # Tune for the least likely case: the chart follows, the cost of being wrong in one click
    page.locator("#tuneBtns button.tb", has_text="Tune for payload_kg = 3").click()
    page.wait_for_function("document.querySelector('#mTitle').textContent.startsWith('Tune for payload_kg = 3')")
    assert "overshoot_pct" in page.locator("#mViolin").inner_text() or page.locator("#mViolin circle.dot").count() > 0
    assert page.locator("#mViolin circle.dot").count() == 3 * 18                      # every run of the set a dot
    # Apply the loosened limits: one setting for 2 and 3
    page.locator("#trade button[data-act=apply]").click()
    page.wait_for_function("document.querySelector('#mVerdict .big').textContent.startsWith('Use the combination')")
    assert "kp = 1.4, kd = 0.12, filter_hz = 20" in rec.locator(".big").inner_text()
    assert page.evaluate("window.__svDecision.state().limits") == [4.21, 12.2, 85]
    assert "what-if" in page.locator("#check").text_content()
    # Present: 9 slides with the keys - the question, the three offers, the main picture (here: what it would take),
    # the recommended setting...; slide 8 applies the limits and asks for the decision; Esc gives the page back
    page.locator("#resetAll").click()
    page.locator("#presentBtn").click()
    page.wait_for_selector("#present:not([hidden])")
    page.page.wait_for_function("getComputedStyle(document.querySelector('iframe.sv-dec')).position === 'fixed'")   # the whole window
    assert page.locator("#pNum").inner_text() == "1 / 9" and page.locator("#pTitle").inner_text() == "The question"
    page.keyboard.press("ArrowRight")
    assert page.locator("#pTitle").inner_text() == "Three offers" and page.locator("#pBody .prop").count() == 1 \
        and page.locator("#pBody .pnone").count() == 1        # best = compromise; no safe one - one line (R48-B4)
    page.keyboard.press("ArrowRight")
    assert page.locator("#pTitle").inner_text() == "What it would take"
    page.keyboard.press("ArrowRight")
    assert page.locator("#pBody svg").count() >= 1                                   # slide 4: the chart (it was empty)
    for _ in range(4):
        page.keyboard.press("ArrowRight")
    assert page.locator("#pNum").inner_text() == "8 / 9"
    body = page.locator("#pBody").inner_text()
    assert "Use the combination that works" in body and "decision needed" in body.lower()
    page.keyboard.press("PageDown")
    assert page.locator("#pNum").inner_text() == "9 / 9" and '"kp": 1.4' in page.locator("#pBody").inner_text()
    page.keyboard.press("Escape")
    page.wait_for_selector("#present", state="hidden")
    page.page.wait_for_function("getComputedStyle(document.querySelector('iframe.sv-dec')).position !== 'fixed'")
    assert page.evaluate("window.__svDecision.state().limits") == [4, 12, 85]             # the talk changed nothing
    assert not page.errors


def test_present_from_the_link_and_hebrew(browser, tmp_path):
    page = _page(browser, EXAMPLE, "#present=1")
    page.wait_for_selector("#present:not([hidden])")
    assert page.locator("#pNum").inner_text() == "1 / 9"
    # the Hebrew page: right to left, the arrows follow the reading direction
    out = tmp_path / "he.html"
    code = ("import sys; from signalviewer.cli import main; sys.exit(main(sys.argv[1:]))")
    ex = os.path.join(ROOT, "examples", "sweeps")
    conf = tmp_path / "c.json"
    conf.write_text('{"anchors": [], "drop": []}', encoding="utf-8")
    subprocess.run([sys.executable, "-c", code, "sweep-across", os.path.join(ex, "mission_assumptions.csv"), "--question",
                    os.path.join(ex, "mission_assumptions.svsweep"), "--config", str(conf), "--column", "payload_kg",
                    "--order", "payload_kg=2,1,3", "--format", "decision", "--lang", "he", "--out", str(out)],
                   cwd=os.path.join(ROOT, "backend"), check=False, capture_output=True)
    he = _page(browser, str(out))
    assert he.evaluate("document.documentElement.dir") == "rtl" and he.page.evaluate("document.documentElement.dir") == "rtl"
    assert "פשרה" in he.locator("#props").inner_text() and "ההחלטה הנדרשת" in he.locator("#mDecide").inner_text()
    box = he.locator("#qSum").bounding_box(), he.locator("#editBtn").bounding_box()
    assert box[1]["x"] < box[0]["x"]                                                  # the button on the left in RTL
    he.locator("#presentBtn").click()
    he.keyboard.press("ArrowLeft")
    assert he.locator("#pNum").inner_text() == "2 / 9"
    assert not he.errors


def test_the_trade_off_chooses_between_the_best(browser):
    """TR22 (owner, 2026-12-07: "the 2nd or 3rd best in one assumption may fall less in the other and be better overall -
    a visual chart to decide"): every candidate a point - given up in the plan against the most lost elsewhere; the best
    trade said in words (the 4th best for payload 1 holds everywhere, the best for 1 breaks a limit in 2 others); a click
    shows that setting in Tune for…; in the Hebrew page the block grows to the left of its column."""
    page = _page(browser, os.path.join(ROOT, "examples", "sweeps", "payload_transfer_report.html"))
    say = page.locator("#tradeSay").inner_text()
    assert "The #4 combination for payload_kg = 1 (kp 1.2 · kd 0.15 · filter_hz 40) gives up 3.3%" in say and "loses at most 1.5%" in say
    assert "breaks a limit in 2 other case(s)" in say
    chart = page.locator("#tradeChart svg.trade")
    assert chart.locator("g.tpt").count() == 9 and chart.locator("g.tpt.front").count() == 1 and chart.locator("text.star").count() == 1
    assert chart.locator("g.tpt.bad").count() == 8
    page.locator("#steps a[data-to=trade]").wait_for()
    chart.locator("g.tpt[data-set='15']").click()                                  # the best for payload 1: shown below
    page.wait_for_function("document.querySelector('#mTitle').textContent.includes('kp = 1, kd = 0.1, filter_hz = 20')")
    assert page.locator("#tradeChart g.tpt.shown").get_attribute("data-set") == "15"
    assert not page.errors
    he = _page(browser, os.path.join(ROOT, "examples", "sweeps", "payload_transfer_report_he.html"))
    assert "הצירוף ה-" in he.locator("#tradeSay").inner_text()
    vw = he.page.viewport_size["width"]
    box = he.page.locator("iframe.sv-dec").bounding_box()
    assert box["x"] >= 0 and box["x"] + box["width"] <= vw + 1                       # not cut on the right
    assert not he.errors


def test_undo_and_redo_on_the_page(browser):
    """The owner (2026-12-10): choosing a solution that changes the limits had no way back. Every change of the
    settings is undone and redone - the buttons and Ctrl+Z / Ctrl+Y - Apply, a limit typed, Reset; the page as it was."""
    page = _page(browser, EXAMPLE)
    page.evaluate("localStorage.clear()")
    undo, redo = page.locator("#undoBtn"), page.locator("#redoBtn")
    assert undo.is_disabled() and redo.is_disabled() and undo.get_attribute("aria-label") == "Undo"
    before = page.locator("#mVerdict .big").inner_text()
    page.locator("#trade button[data-act=apply]").click()                       # the loosened limits
    page.wait_for_function("document.querySelector('#mVerdict .big').textContent.startsWith('Use the combination')")
    assert page.evaluate("window.__svDecision.state().limits") == [4.21, 12.2, 85] and not undo.is_disabled()
    undo.click()
    page.wait_for_function("JSON.stringify(window.__svDecision.state().limits) === '[4,12,85]'")
    assert page.locator("#mVerdict .big").inner_text() == before and not redo.is_disabled()
    assert "Same answer as Signal Viewer" in page.locator("#check").text_content()     # the settings as sent again
    redo.click()
    page.wait_for_function("JSON.stringify(window.__svDecision.state().limits) === '[4.21,12.2,85]'")
    page.locator("body").click(position={"x": 5, "y": 5})
    page.keyboard.press("Control+z")                                             # the keys too
    page.wait_for_function("JSON.stringify(window.__svDecision.state().limits) === '[4,12,85]'")
    page.keyboard.press("Control+y")
    page.wait_for_function("JSON.stringify(window.__svDecision.state().limits) === '[4.21,12.2,85]'")
    page.locator("#resetAll").click()                                            # Reset is a step too
    page.wait_for_function("JSON.stringify(window.__svDecision.state().limits) === '[4,12,85]'")
    undo.click()
    page.wait_for_function("JSON.stringify(window.__svDecision.state().limits) === '[4.21,12.2,85]'")
    assert page.evaluate("window.__svDecision.history()") == {"undo": 1, "redo": 1}         # Apply back, Reset ahead
    assert not page.errors
