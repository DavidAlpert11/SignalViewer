"""RT1 (owner, 2026-12-06): three report templates in Help -> Examples - a full flight / test, Sweeps, and the two
together. Each opens its data (the mission and its requirements file in Recordings, the tuning table in Sweeps), writes
the template from it in the Report, and its one step keeps it as the user's report template (Ready reports ★). The
template names no file: the data comes from what is open.

    python -m pytest tests/e2e/test_report_templates.py -q
"""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, open_example, pg  # noqa: E402,F401
from test_report_doc import preview_has  # noqa: E402

DOC = "window.__sv.state().ws.report?.doc?.text || ''"


def _open(pg, ex):
    open_example(pg, ex)
    pg.wait_for_selector(f".rd .demo-guide[data-demo='{ex}']", timeout=60000)
    pg.wait_for_selector(".rd .rd-text")


def _keep(pg, name):
    pg.click(".rd .demo-guide .demo-next")                              # Save as my report template…
    pg.locator(".dialog input").fill(name)
    pg.locator(".dialog .btn.primary").click()
    pg.wait_for_selector(".rd .demo-guide[data-step='done']")
    pg.wait_for_selector(f".rd-mine .rd-lib-item:has-text('{name}')")


def test_full_flight_template(pg):
    _open(pg, "reportFullTemplate")
    doc = pg.evaluate(DOC)
    for part in ["[[overview]]", "[[requirements]]", "[[states]]", "[[tracking]]", "[[navigation]]", "signalviewer-cli check"]:
        assert part in doc, (part, doc)
    assert "[[sweep" not in doc
    preview_has(pg, "Bank angle at most 25 deg", 'class="plot"')   # the requirements file beside the mission
    _keep(pg, "My flight")
    assert pg.evaluate("window.__sv.state().area") == "recordings"


def test_sweeps_template_and_back_to_sweeps(pg):
    _open(pg, "reportSweepsTemplate")
    doc = pg.evaluate(DOC)
    assert "[[sweep]]" in doc and "[[overview]]" not in doc, doc
    preview_has(pg, "kp_roll", "drone_tuning")
    _keep(pg, "My sweeps")
    # the Report was opened from Sweeps: closing it goes back there, the table open once
    pg.locator(".areas button[data-area=report]").click()
    pg.wait_for_function("window.__sv.state().area === 'sweeps'")
    pg.wait_for_selector(".sw-study-wrap")
    assert pg.locator(".sw-pills .sw-tbl-pill").count() == 1


def test_combined_template(pg):
    _open(pg, "reportCombinedTemplate")
    doc = pg.evaluate(DOC)
    assert doc.index("[[sweep]]") < doc.index("[[overview]]") and "[[requirements]]" in doc, doc
    preview_has(pg, "kp_roll", "Bank angle at most 25 deg")
    _keep(pg, "My round")
    # the kept template is offered in the library; picked again it writes the same parts (from what is open now)


def test_sweep_why_what_sets_the_rows_where_a_column_is_different_apart(pg):
    """1.50: [[sweep why COLUMN rule]] - the open table's rows where a result is different, and the columns that set
    them apart: the crashes of the tuning table all sit in one corner of the parameters."""
    _open(pg, "reportSweepsTemplate")
    pg.evaluate("() => window.__sv.state().commit(w => { w.report.doc.text = '# T\\n\\n[[summary]]\\n\\n[[sweep why crashed == 1]]\\n\\n[[sweep why nothing]]\\n'; return w; })")
    preview_has(pg, "The different ones are where crashed == 1", "4 of the 810 rows", "kp_roll", "one value (20 % of the others have it)",
                "only 5 of the other 806 have all of these at once", "crashed is different in 4 of 810 rows", "The table has no column")
