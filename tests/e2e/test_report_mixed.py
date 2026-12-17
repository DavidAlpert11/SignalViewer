"""TR8: one report document combines Recordings and Sweeps - a recording's plot tab and two Sweeps tables by name
([[sweep NAME]]) in one page; a table not open says so; after a reload, before Sweeps is visited, the report opens
the last studies by itself and [[sweep NAME]] is drawn.

    python -m pytest tests/e2e/test_report_mixed.py -q
"""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import autosaved, env, open_files, pg, save_as, sig  # noqa: E402,F401
from test_sweeps_flow import _idle, _open_table, _saved  # noqa: E402
from test_report_doc import preview_has, write  # noqa: E402

EX = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "sweeps"))
DOC = "# Mixed\n\n[[Drive]]\n\n## A\n\n[[sweep drone_tuning]]\n\n## B\n\n[[sweep payload_transfer.csv]]\n\n[[sweep nosuch]]"


def _recording_and_two_tables(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    pg.evaluate("() => window.__sv.state().commit(ws => { ws.tabs[0].name = 'Drive'; return ws; })")
    _open_table(pg, EX, "drone_tuning.csv")
    _open_table(pg, EX, "payload_transfer.csv")
    pg.wait_for_function("document.querySelectorAll('.sw-pills .sw-tbl-pill').length === 2")
    _idle(pg)


def test_one_report_of_a_recording_and_two_sweeps_tables(pg):
    _recording_and_two_tables(pg)
    pg.locator(".areas button[data-area=report]").click()
    pg.wait_for_selector(".rd .rd-text")
    write(pg, DOC)
    # both tables by name, whichever is active in Sweeps; a name not open said in its place
    preview_has(pg, 'class="plot"', "kp_roll", "tracking_error_deg", "nosuch is not open in Sweeps")
    pg.locator(".replay-make").click()
    # the broken reference ([[sweep nosuch]]) is always asked about - once the document is prepared (async): waited for,
    # not looked for at once (it came late under load, and the save dialog then waited behind it). Answered with Enter
    # on its button: a mouse click a few ms after the question appears can go to the preview's frame under it (a
    # sandboxed iframe, its own process, whose hit-test data Chromium updates late) - no click reached the page
    pg.locator(".dialog .btn", has_text="Make it anyway").press("Enter")
    save_as(pg, "mixed.html")
    pg.wait_for_selector(".toast:has-text('mixed.html')", timeout=90000)
    page = open(os.path.join(pg.env["out"], "mixed.html"), encoding="utf-8").read()
    assert 'class="plot"' in page                                        # the recording's plot
    assert "kp_roll" in page and "drone_tuning.csv" in page              # table A
    assert "tracking_error_deg" in page and "payload_transfer.csv" in page   # table B
    assert "nosuch is not open in Sweeps" in page
    # back in Sweeps: the area mounted again is not a reload - its studies are not opened a second time
    pg.locator(".areas .area-btn", has_text="Sweeps").click()
    pg.wait_for_selector(".sw-study-wrap")
    _idle(pg)
    assert pg.locator(".sw-pills .sw-tbl-pill").count() == 2


def test_after_a_reload_the_report_opens_the_last_studies(pg):
    _recording_and_two_tables(pg)
    pg.locator(".areas button[data-area=report]").click()
    pg.wait_for_selector(".rd .rd-text")
    write(pg, "# After\n\n[[sweep payload_transfer]]")
    preview_has(pg, "tracking_error_deg")
    _saved(pg)                                                         # the Sweeps studies' autosave
    autosaved(pg)                                                      # the workspace's (the report's text)
    pg.reload(); pg.wait_for_selector(".app")
    if pg.locator(".last-work-open").count():                         # Recordings' last work, as the start page offers it
        pg.locator(".last-work-open").first.click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('[[sweep payload_transfer]]')", timeout=30000)
    assert pg.evaluate("window.__sv.state().area") == "recordings"     # Sweeps not visited
    pg.locator(".areas button[data-area=report]").click()
    pg.wait_for_selector(".rd .rd-text")
    preview_has(pg, "tracking_error_deg")
    assert "Nothing open in Sweeps" not in (pg.evaluate("window.__sv.state().reportPreviewHtml") or "")
