"""TR1 - TR3: Sweeps' Results ▸ Across a column - the tuning chosen for one payload, run at the others (the study
examples/sweeps/payload_transfer.svsweep - EX: no longer an example in the menu, opened as a saved study): the summary per choice, the loss table with the condition that fails, the
margins with the limiting one, the settings kept in the study, and its report saved."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, goto_folder, pg, save_as, open_example  # noqa: E402,F401
from test_report_doc import preview_has  # noqa: E402


ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

# TR23: the tab shows the decision view (the saved page's own) - read through its frame
D = "document.querySelector('iframe.sw-decision')?.contentDocument"


def _open(pg):
    from test_sweeps_flow import _bar_menu, _to_sweeps
    _to_sweeps(pg)
    _bar_menu(pg, "Open", "Open a saved study")
    goto_folder(pg, os.path.join(ROOT, "examples", "sweeps"))
    pg.locator(".dialog .fs-row", has_text="payload_transfer.svsweep").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("window.__svSweeps && window.__svSweeps.idle() && window.__svSweeps.doc()?.view.center === 'across'")
    pg.wait_for_function(f"{D}?.querySelector('#props .prop')", timeout=60000)


def test_the_study_opens_on_the_decision(pg):
    """TR23 (owner, 2026-12-07: "a tool to decide, nothing unnecessary"; "one greedy offer, one really safe, a compromise
    in between" - "★"): the tab is *Decide* and opens on the offers - the best result for the planned payload (a risk at
    the others) and the compromise, which is also the safest (one card) and recommended; the decision needed; the
    trade-off as the main picture; nothing else of the engineers' detail on the tab."""
    _open(pg)
    v = pg.locator("[data-testid=across]")
    tab = pg.locator("[role=tab][data-tab=across]")
    assert tab.get_attribute("aria-selected") == "true" and tab.inner_text().strip() == "Decide"
    cards = pg.evaluate(f"[...{D}.querySelectorAll('#props .prop')].map(p => [p.dataset.kind, p.querySelector('.kicker').textContent, p.querySelector('.pset').textContent])")
    assert cards == [["greedy", "Best result", "kp 1 · kd 0.1 · filter_hz 20"], ["compromise", "Compromise = Safest", "kp 1.2 · kd 0.15 · filter_hz 40"]]
    # R48-B3: one colour meaning - the recommended one holds everywhere: green, with the accent badge; the other breaks: red
    tones = pg.evaluate(f"[...{D}.querySelectorAll('#props .prop')].map(p => [p.classList.contains('t-ok') ? 'ok' : p.classList.contains('t-warn') ? 'warn' : 'bad', !!p.querySelector('.recb')])")
    assert tones == [["bad", False], ["ok", True]]
    assert "breaks a limit in 2 other case(s)" in pg.evaluate(f"{D}.querySelector('#props .prop[data-kind=greedy]').textContent")
    items = pg.evaluate(f"[...{D}.querySelectorAll('#mDecide li')].map(l => l.textContent)")
    assert items[0].startswith("Use kp 1.2 · kd 0.15 · filter_hz 40") and items[1].startswith("Or take the best result if payload_kg = 1")
    assert pg.evaluate(f"{D}.querySelectorAll('#tradeChart text.star').length") == 1
    # R48-B7: in the app no header of its own (the side panel says the goal), the self-check under For engineers, the
    # charts' ticks round
    assert pg.evaluate(f"getComputedStyle({D}.querySelector('header')).display") == "none"
    assert pg.evaluate(f"!!{D}.querySelector('#engD #check')")
    ticks = pg.evaluate(f"[...{D}.querySelectorAll('#mViolin text.tick')].map(t => t.textContent).filter(x => /^[0-9.]+$/.test(x))")
    assert ticks and all(float(x) % 5 == 0 for x in ticks), ticks
    assert v.locator(".sw-across-sec").count() == 0                       # the old charts are not on the tab
    # Show on an offer: that setting in Tune for…, every run of it a dot
    pg.evaluate(f"{D}.querySelector('#props .prop[data-kind=greedy] button').click()")
    pg.wait_for_function(f"{D}.querySelector('#mTitle').textContent.includes('kp = 1, kd = 0.1, filter_hz = 20')")
    assert pg.evaluate(f"{D}.querySelectorAll('#mViolin circle.dot').length") == 3 * 6


def test_settings_follow_and_are_kept(pg):
    _open(pg)
    v = pg.locator("[data-testid=across]")
    # the report: the decision alone, or with the engineers' appendix - kept in the study, one Undo
    v.locator("select[aria-label='The report shows']").select_option("short")
    pg.wait_for_function("window.__svSweeps.doc().question.across.include?.summary === false && window.__svSweeps.doc().question.across.include?.decision === true")
    pg.evaluate("document.activeElement.blur()")
    pg.keyboard.press("Control+z")
    pg.wait_for_function("!window.__svSweeps.doc().question.across.include")
    v.locator("select[aria-label='Column']").select_option("filter_hz")
    # TR21: a parameter is a choice - its options side by side (no set run at the other options)
    pg.wait_for_selector("[data-testid=across] .sw-across-options tr.sw-across-fail[data-option='80']")


def test_the_report_is_saved(pg):
    _open(pg)
    v = pg.locator("[data-testid=across]")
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
    assert "Each chosen set, run by run" in text and "Recommendation" in text      # the decision, then the appendix


def test_put_in_the_report_as_the_writer_s_own_text(pg):
    """TR5: the study goes into the one report document as text - its headings and notes words to edit there, each part
    a live [[sweep across KEY]] - and the Report beside the areas shows it."""
    _open(pg)
    pg.locator("[data-testid=across] .sw-across-report").click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('[[sweep across violins]]')")
    text = pg.evaluate("window.__sv.state().ws.report.doc.text")
    assert "## Summary\n\n[[sweep across summary]]" in text and "[[sweep across parallel]]" in text
    assert pg.locator(".areas button[data-area=report]").get_attribute("aria-current") == "page"
    preview_has(pg, "Robust (every value)", 'class="svl"')                # the live parts made from the table in Sweeps (TR12: live figures)
    pg.locator(".areas button[data-area=report]").click()                # the same button goes back
    pg.wait_for_function("window.__sv.state().panel !== 'report'")


def test_the_same_report_for_the_next_table_by_a_template(pg, tmp_path):
    """The study as a template in the app (File ▾ ▸ Save as a template…): the next table with the same columns, opened
    and the template applied, is on Across a column with the same settings and words - its report made again."""
    from test_sweeps_flow import _bar_menu, _open_table
    _open(pg)
    v = pg.locator("[data-testid=across]")
    v.locator(".sw-across-words summary").click()
    v.locator(".sw-across-word[data-key='summary'] input").fill("In short")
    pg.evaluate("document.activeElement.blur()")
    pg.wait_for_function("window.__svSweeps.doc().question.across.texts?.en?.summary === 'In short'")
    _bar_menu(pg, "Study", "Save as a template")
    pg.fill(".dialog input", "payload report"); pg.keyboard.press("Enter")
    pg.wait_for_selector(".dialog", state="detached")
    src = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "sweeps", "payload_transfer.csv")
    (tmp_path / "next_flight_tests.csv").write_bytes(open(src, "rb").read())     # the next table: the same columns
    _open_table(pg, tmp_path, "next_flight_tests.csv")
    pg.wait_for_selector(".sw-banner:has-text('payload report')")
    pg.locator(".sw-banner .btn", has_text="Apply").click()
    pg.wait_for_function("window.__svSweeps.idle() && window.__svSweeps.doc().question.across?.column === 'payload_kg'")
    a = pg.evaluate("window.__svSweeps.doc().question.across")
    assert a["texts"]["en"]["summary"] == "In short"
    if pg.evaluate("window.__svSweeps.doc().view.center") != "across":
        pg.locator("[role=tab][data-tab=across]").click()
    pg.wait_for_function(f"{D}?.querySelector('#props .prop.rec .pset')?.textContent === 'kp 1.2 · kd 0.15 · filter_hz 40'", timeout=60000)


def test_a_parameter_is_compared_as_options(pg):
    """TR21 (owner, 2026-12-07: "a parameter we hesitate to choose - the set of the other parameters best for one option
    and for another; like an assumption but without 'what if we are wrong'"): Across on a parameter - each option's best
    set, its price against the best option, what else changes with it; the parts that speak of a wrong guess are gone."""
    open_example(pg, "sweepTable")
    pg.wait_for_function("window.__svSweeps.idle() && window.__svSweeps.doc()?.view.step === 'results'")
    pg.locator("[role=tab][data-tab=across]").click()
    v = pg.locator("[data-testid=across]")
    sel = v.locator("select[aria-label='Column']")
    assert sel.locator("optgroup[label='Parameters - compare the options'] option").all_inner_texts() == ["kp_roll", "ki_roll", "filter_hz"]
    sel.select_option("filter_hz")
    pg.wait_for_selector("[data-testid=across] [data-part=options] .sw-across-options", timeout=30000)
    assert "The best option: filter_hz = 10" in v.locator(".sw-across-summary").inner_text()
    assert "ki_roll" in v.locator(".sw-across-differs").inner_text()
    rows = v.locator(".sw-across-options tbody tr")
    assert rows.count() == 3
    assert "the best" in rows.nth(0).inner_text() and "+1.1 %" in rows.nth(1).inner_text() and "+3.2 %" in rows.nth(2).inner_text()
    assert v.locator(".sw-across-options-fig g[data-option]").count() == 3
    for gone in (".sw-across-anchors", ".sw-across-matrix", "figure[data-parallel]", ".sw-across-order"):
        assert v.locator(gone).count() == 0, gone
    parts = v.locator("select[aria-label='The report shows'] option").all_inner_texts()
    assert parts == ["the options", "with the engineers' appendix"]        # TR23: the options alone, or with the rest
    v.locator("input[aria-label='Best sets per option']").fill("2")
    pg.wait_for_function("document.querySelectorAll('[data-testid=across] .sw-across-options tbody tr').length === 6")


def test_a_plain_sweep_opens_on_its_own_answer(pg):
    """R48-B1 (design review, 2026-12-07): Decide on a sweep with no column studied value by value opened on an empty
    page with one dropdown, though the study has an answer - now its best set by name, its goal and margin to each
    limit, the runners-up and what each gives up; the column chooser stays, below, as the next step."""
    open_example(pg, "sweepTable")
    pg.wait_for_function("window.__svSweeps.idle() && window.__svSweeps.doc()?.view.step === 'results'")
    pg.locator("[role=tab][data-tab=across]").click()
    pg.wait_for_function(f"{D}?.querySelector('#props .prop.rec .pset')?.textContent === 'kp_roll 0.2 · ki_roll 0.02 · filter_hz 10'", timeout=60000)
    props = pg.evaluate(f"{D}.querySelector('#props').textContent")
    assert "47.86" in props and "overshoot_pct <= 15: worst 12.71 · 15.3% margin" in props
    assert pg.evaluate(f"{D}.querySelectorAll('#props table.runners tr.clk').length") >= 3
    assert pg.evaluate(f"{D}.querySelector('#all').hidden") and not pg.evaluate(f"{D}.querySelector('#tuneBtns').children.length")
    nxt = pg.locator("[data-testid=across] .sw-across-next select[aria-label='Column']")
    assert nxt.is_visible()
    nxt.select_option("filter_hz")                                     # the next step: a column value by value
    pg.wait_for_selector("[data-testid=across] [data-part=options] .sw-across-options", timeout=30000)


def test_no_set_holds_the_showing_line_says_what_breaks(pg):
    """R48-B8 (session A found it): with no set holding, the Showing line said "holds every limit" next to "No parameter
    set holds every limit" - it now follows the cards' rule and names the limit the shown set breaks."""
    open_example(pg, "sweepTable")
    pg.wait_for_function("window.__svSweeps.idle() && window.__svSweeps.doc()?.view.step === 'results'")
    pg.locator("[role=tab][data-tab=across]").click()
    pg.wait_for_function(f"{D}?.querySelector('#props .prop.rec .pset')", timeout=60000)
    pg.evaluate(f"""(() => {{ const d = {D}; d.querySelector('#engD').open = true;
      const i = [...d.querySelectorAll('#dConds input[data-act=lim]')].find(x => x.getAttribute('aria-label').endsWith('roll_error_deg'));
      i.value = '1.5'; i.dispatchEvent(new Event('change', {{ bubbles: true }})); }})()""")
    pg.wait_for_function(f"{D}.querySelector('#props').textContent.includes('No parameter set holds every limit')")
    verdict = pg.evaluate(f"{D}.querySelector('#verdict').textContent")
    assert "holds every limit" not in verdict and "✗ roll_error_deg limit broken by" in verdict, verdict
