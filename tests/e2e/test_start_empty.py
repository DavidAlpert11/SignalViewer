"""1.40 (owner, 2026-11-29): the app starts empty - reopening every file of the last work made the start slow - and
the start page, File ▾ and Ctrl+K offer the last work in one click. A reload of the window
(its files still open) keeps the work as it was (test_features: test_N05_autosave_restore).

    python -m pytest tests/e2e/test_start_empty.py -q
"""
import json
import urllib.request

import pytest

pw = pytest.importorskip("playwright.sync_api")
from test_features import S, autosaved, chips, env, file_menu, open_files, pg, sig  # noqa: E402,F401


def _new_start(pg):
    """As after the app was closed: the server has no file open, then the window loads."""
    for r in json.loads(urllib.request.urlopen(pg.env["url"] + "/api/runs").read()):
        if r["format"] != "derived":
            urllib.request.urlopen(urllib.request.Request(f"{pg.env['url']}/api/runs/{r['id']}", method="DELETE"))
    pg.reload()
    pg.wait_for_selector(".app")


def test_starts_empty_and_offers_the_last_work(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    autosaved(pg)
    _new_start(pg)
    card = pg.locator(".last-work")
    card.wait_for()
    assert "run_a.csv" in card.inner_text() and S(pg, "s.runs.length") == 0
    pg.wait_for_timeout(1200)                     # past the autosave's 0.8 s: the last work is not written over
    saved = json.loads(urllib.request.urlopen(pg.env["url"] + "/api/autosave").read())["state"]
    assert len(saved["runs"]) == 1
    pg.click(".last-work-open")
    pg.wait_for_selector(".plot .chip")
    assert chips(pg) == ["Speed"] and S(pg, "s.lastWork") is None
    assert S(pg, "s.wsRev !== s.savedRev")        # the work was unsaved when the app closed: it still is, as after a reload


def test_the_last_work_from_the_file_menu_beside_open_files(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    autosaved(pg)
    _new_start(pg)
    pg.locator(".last-work").wait_for()
    open_files(pg, "run_b.csv")                   # this start's work: the last one is still offered, not written over
    file_menu(pg, "Open the last work")
    pg.click(".dialog-foot .btn.primary")        # it replaces the tabs on screen (asked)
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.some(s => s.sig.endsWith('/Speed'))")
    assert S(pg, "s.lastWork") is None and S(pg, "s.runs.filter(r => r.format !== 'derived').length") == 2


def test_sweeps_start_empty_and_offer_the_last_studies(pg):
    from test_sweeps_flow import _fresh, _saved, _to_sweeps
    _fresh(pg)
    _saved(pg)
    # a new start of the app: another page with its own session storage (the app gets a new address each start)
    page = pg.context.browser.new_context(viewport={"width": 1440, "height": 900}, locale="en-US").new_page()
    page.goto(pg.env["url"])
    page.wait_for_selector(".app")
    _to_sweeps(page)
    offer = page.locator(".sw-way[data-start=continue] .last-work-open")
    offer.wait_for()
    assert page.locator(".sw-steps").count() == 0
    offer.click()
    page.wait_for_selector(".sw-steps")
    page.context.close()


def test_an_empty_start_is_the_welcome_alone(pg):
    """UR5 (two reviewers, 2026-11-29): no file and nothing chosen - no plots' bar, the side panel collapsed (the rail
    stays), the welcome centred with its six cards in view at 1411 x 885; a file brings both back."""
    _new_start(pg)
    pg.set_viewport_size({"width": 1411, "height": 885})
    pg.wait_for_selector(".ex-card:nth-child(6)")
    pg.evaluate("window.__sv.setState({ recent: [], lastWork: null })")          # a first start: nothing to come back to
    pg.wait_for_function("!document.querySelector('.last-work, .recent')")
    assert pg.locator(".stage .stagebar, .stage .stage-bar").count() == 0 and pg.locator("aside.side").count() == 0
    assert pg.locator("nav.rail button").count() == 1                # H: the tools that need a file come with one
    bottom = pg.evaluate("document.querySelectorAll('.ex-card')[5].getBoundingClientRect().bottom")
    status = pg.evaluate("document.querySelector('footer.status').getBoundingClientRect().top")
    assert bottom <= status + 1, (bottom, status)
    open_files(pg, "run_a.csv")
    pg.wait_for_selector("aside.side")
    assert pg.locator(".stage-bar, .stagebar").count() >= 1 and pg.locator("nav.rail button").count() == 5
