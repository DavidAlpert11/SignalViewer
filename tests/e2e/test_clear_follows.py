"""1.40 (owner, 2026-11-29: "when the recordings panel is cleared, are Messages, Investigate... cleared too?"): a file
closed takes its byte streams, its lanes and every panel's result about it with it; Clear everything leaves no
investigation step, condition result or quality of the files it closed.

    python -m pytest tests/e2e/test_clear_follows.py -q
"""
import os
import shutil

import pytest

pw = pytest.importorskip("playwright.sync_api")
from test_features import S, clear_everything, env, open_files, pg, settled  # noqa: E402,F401

CH = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "channel")


def _messages(pg):
    pg.keyboard.press("Control+k")
    pg.keyboard.type("Messages")
    pg.keyboard.press("Enter")
    pg.wait_for_selector(".page.messages, .side.messages")


def _two_channels(pg):
    for n in ("link_run1.csv", "link_run2.csv"):
        shutil.copy(os.path.join(CH, n), os.path.join(pg.env["data"], n))
    open_files(pg, "link_run1.csv", "link_run2.csv")
    _messages(pg)
    pg.locator(".ch-offer .ch-make").first.click(timeout=30000)
    pg.wait_for_function("(window.__sv.state().ws.messageStreams || []).length >= 1", timeout=30000)
    pg.wait_for_function("Object.keys(window.__sv.state().quality).length === 2", timeout=30000)
    return dict(S(pg, "s.runs.map(r => [r.name, r.id])"))


def test_a_closed_file_takes_its_streams_and_results(pg):
    ids = _two_channels(pg)
    gone = ids["link_run1.csv"]
    pg.evaluate("window.__sv.setState({ panel: 'data' })")       # the file list
    pg.locator(".run-head", has_text="link_run1.csv").first.click(button="right")
    pg.locator(".menu.ctx button", has_text="Close this file").click()
    pg.wait_for_function(f"!window.__sv.state().runs.some(r => r.id === '{gone}')")
    assert S(pg, f"(s.ws.messageStreams || []).filter(m => m.sources.some(x => x.startsWith('{gone}/'))).length") == 0
    assert S(pg, f"'{gone}' in s.quality") is False
    _messages(pg)
    pg.wait_for_function("document.querySelectorAll('.msgp-stream').length > 0", timeout=30000)
    assert "link_run1.csv" not in pg.locator(".msgp-streams").inner_text()


def test_clear_everything_leaves_no_result_of_the_files(pg):
    _two_channels(pg)
    pg.evaluate("window.__sv.setState({ journal: [{ id: 'j1', at: 0, text: 'a step', include: true }], condResults: { c1: { x: { intervals: [[0, 1]] } } }, sessionPath: '/x/work.svsession' })")
    clear_everything(pg)
    pg.wait_for_function("window.__sv.state().runs.length === 0")
    pg.wait_for_function("window.__sv.state().sessionPath === null && !window.__sv.state().inspectorOpen")   # UAT: a new start - Ctrl+S does not write it over the session
    assert S(pg, "s.journal.length") == 0 and S(pg, "Object.keys(s.condResults).length") == 0
    assert S(pg, "Object.keys(s.quality).length") == 0 and S(pg, "(s.ws.messageStreams || []).length") == 0
    assert pg.locator(".msgp-stream").count() == 0


def test_clear_work_takes_all_the_work_and_undo_puts_it_back(pg):
    from test_features import open_clear_menu
    _two_channels(pg)
    pg.evaluate("""() => { const st = window.__sv.state(); st.commit((ws) => { ws.conditions = [{ id: 'c1', name: 'fast', text: 'tx_byte > 1' }]; return ws; });
        window.__sv.setState({ journal: [{ id: 'j1', at: 0, text: 'a step', include: true }] }); }""")
    open_clear_menu(pg)
    pg.locator(".menu.ctx button", has_text="All the work").click()
    pg.wait_for_function("(window.__sv.state().ws.messageStreams || []).length === 0 && (window.__sv.state().ws.conditions || []).length === 0")
    assert S(pg, "s.journal.length") == 0 and S(pg, "s.runs.filter(r => r.format !== 'derived').length") == 2
    pg.locator(".toast .btn", has_text="Undo").first.click()
    pg.wait_for_function("(window.__sv.state().ws.messageStreams || []).length >= 1 && window.__sv.state().ws.conditions.length === 1")
    assert S(pg, "s.journal.length") == 1


def test_clear_everything_asks_the_server_nothing_about_the_removed_file(pg):
    """The strip / checks did ask /quality of the file just removed (404 in the console); a condition was evaluated
    with no file open (UAT2: 400 in the console)."""
    bad = []
    pg.on("response", lambda r: bad.append(r.url) if r.status in (400, 404) else None)
    open_files(pg, "run_a.csv")
    pg.wait_for_function("Object.keys(window.__sv.state().quality).length > 0")
    pg.evaluate("""() => window.__sv.state().commit((ws) => { ws.conditions = [{ id: 'c1', name: 'x', text: 'Speed > 0' }]; return ws; })""")
    clear_everything(pg)
    pg.wait_for_function("window.__sv.state().runs.length === 0")
    pg.wait_for_timeout(1500)
    assert bad == []
