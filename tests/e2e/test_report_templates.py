"""RT1 (owner, 2026-12-06) / EX (2026-12-09): the report example (*a report and its template* - its card, and Help ->
Examples -> Reports) opens two runs of a test mission with their written report; its steps read it, keep it as the
user's report template (Ready reports ★ - the template names no file: its parts fill from what is open), and join a
Sweeps table's answer to it. (The three template examples of RT1 - a full flight, Sweeps, the two together - are
this one example now; their tests went with them.)

    python -m pytest tests/e2e/test_report_templates.py -q
"""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import edit_report, S, env, open_example, pg  # noqa: E402,F401
from test_report_doc import preview_has  # noqa: E402

DOC = "window.__sv.state().ws.report?.doc?.text || ''"


def _open(pg):
    open_example(pg, "reportDemo")
    pg.wait_for_selector(".demo-guide[data-demo='reportDemo'] .demo-next", timeout=60000)
    pg.click(".demo-guide .demo-next")                                  # Open the report
    pg.wait_for_selector(".rd .demo-guide[data-demo='reportDemo'][data-step='2'] .demo-next", timeout=60000)
    edit_report(pg)                                                     # the library, where my templates are


def _keep(pg, name):
    assert pg.locator(".rd .demo-guide .demo-next").inner_text() == "Keep as my template…"
    pg.click(".rd .demo-guide .demo-next")
    pg.locator(".dialog input").fill(name)
    pg.locator(".dialog .btn.primary").click()
    pg.wait_for_selector(".rd .demo-guide[data-step='3'] .demo-next")
    pg.wait_for_selector(f".rd-mine .rd-lib-item:has-text('{name}')")


def test_the_written_report_is_kept_as_my_template(pg):
    _open(pg)
    doc = pg.evaluate(DOC)
    for part in ["[[summary]]", "[[requirements]]", "[[overview]]", "[[states]]", "[[tracking]]", "[[navigation]]", "[[differences]]"]:
        assert part in doc, (part, doc)
    assert "[[sweep" not in doc and "mission_ref" not in doc           # it names no file: the data is what is open
    preview_has(pg, "The mission and its verdict", 'class="plot"')
    _keep(pg, "My flight")
    assert pg.evaluate("window.__sv.state().area") == "recordings"
    assert pg.evaluate(DOC) == doc                                      # keeping it changes nothing in the report


def test_a_cancelled_name_keeps_nothing(pg):
    _open(pg)
    pg.click(".rd .demo-guide .demo-next")
    pg.locator(".dialog input").wait_for()
    pg.keyboard.press("Escape")
    pg.wait_for_function("!window.__sv.state().demoGuide")             # the line goes; the Report's own button stays
    assert pg.locator(".rd-mine .rd-lib-item").count() == 0


def test_a_sweeps_table_joins_the_report(pg):
    _open(pg)
    doc = pg.evaluate(DOC)
    _keep(pg, "My round")
    assert pg.locator(".rd .demo-guide .demo-next").inner_text() == "Add the Sweeps table"
    pg.click(".rd .demo-guide .demo-next")
    pg.wait_for_selector(".rd .demo-guide[data-step='done']", timeout=90000)
    now = pg.evaluate(DOC)
    # FINB (placePiece): the table's section goes in before the closing Conclusions, the rest of the text unchanged
    block = "## The tuning (Sweeps)\n\n[[sweep drone_tuning]]\n\n"
    assert now.count("[[sweep drone_tuning]]") == 1 and now.replace(block, "", 1).rstrip() == doc.rstrip(), now[len(doc) - 50:]
    assert now.index("[[differences]]") < now.index("[[sweep drone_tuning]]") < now.index("## Conclusions")
    preview_has(pg, "kp_roll", "drone_tuning", "The mission and its verdict")
    assert pg.evaluate("window.__sv.state().panel") == "report"         # the Report stays on screen
    # the table is open in Sweeps, once
    pg.evaluate("window.__sv.setState({ panel: null, area: 'sweeps' })")
    pg.wait_for_selector(".sw-study-wrap", timeout=30000)
    pg.locator(".sw-pills .sw-tbl-pill").first.wait_for(timeout=30000)
    assert pg.locator(".sw-pills .sw-tbl-pill").count() == 1
    # one Undo takes the section back out of the report
    pg.evaluate("window.__sv.setState({ area: 'recordings' })")
    pg.evaluate("window.__sv.state().undo()")
    pg.wait_for_function("d => (window.__sv.state().ws.report?.doc?.text || '') === d", arg=doc, timeout=10000)


def test_sweep_why_what_sets_the_rows_where_a_column_is_different_apart(pg):
    """1.50: [[sweep why COLUMN rule]] - the open table's rows where a result is different, and the columns that set
    them apart: the crashes of the tuning table all sit in one corner of the parameters."""
    from test_sweeps_flow import _idle
    open_example(pg, "sweepTable")                                      # the tuning table open in Sweeps
    pg.wait_for_selector(".sw-study-wrap", timeout=30000)
    _idle(pg)
    pg.locator(".areas button[data-area=report]").click()
    pg.wait_for_selector(".rd .rd-text")
    pg.locator(".rd-start-sweeps").click()                              # the Sweeps report, then its text replaced
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('[[sweep]]')")
    pg.evaluate("() => window.__sv.state().commit(w => { w.report.doc.text = '# T\\n\\n[[summary]]\\n\\n[[sweep why crashed == 1]]\\n\\n[[sweep why nothing]]\\n'; return w; })")
    preview_has(pg, "The different ones are where crashed == 1", "4 of the 810 rows", "kp_roll", "one value (20 % of the others have it)",
                "only 5 of the other 806 have all of these at once", "crashed is different in 4 of 810 rows", "The table has no column")


def test_ar4_the_open_table_read_by_itself(pg):
    """AR 4: [[sweep auto]] - the table open in Sweeps read with no question: the best set by its worst case answers
    first ([[answer]] quotes it), then what moves each result, the failures, the sets that hold up, what to try next."""
    from test_sweeps_flow import _idle
    open_example(pg, "sweepTable")
    pg.wait_for_selector(".sw-study-wrap", timeout=30000)
    _idle(pg)
    pg.locator(".areas button[data-area=report]").click()
    pg.wait_for_selector(".rd .rd-text")
    pg.evaluate("() => window.__sv.state().commit(w => { w.report = { ...(w.report || {}), doc: { ...(w.report?.doc || {}), text: '# T\\n\\n[[answer]]\\n\\n## Tuning\\n\\n[[sweep auto]]\\n' } }; return w; })")
    preview_has(pg, "The answer:", "Nothing was chosen. The best so far: ", "What moves each result", "Failures",
                "What to try next", "crashed: 4 of 810 runs", "data:image/png;base64")
    html = S(pg, "s.reportPreviewHtml")
    assert "Sweeps&#x27; guess" not in html and "Sweeps' guess" not in html          # the study's own roles: no guess said
