"""1.40 (owner, 2026-11-29): the app starts empty - reopening every file of the last work made the start slow - and
the start page offers the last work in one click; Settings can open it by itself again. A reload of the window
(its files still open) keeps the work as it was (test_features: test_N05_autosave_restore).

    python -m pytest tests/e2e/test_start_empty.py -q
"""
import json
import urllib.request

import pytest

pw = pytest.importorskip("playwright.sync_api")
from test_features import S, autosaved, chips, env, open_files, pg, sig, until  # noqa: E402,F401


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


def test_settings_can_open_the_last_work_by_itself(pg):
    pg.evaluate("window.__sv.setState({ startWith: 'last' })")
    until(pg, "async () => (await (await fetch('/api/settings')).json()).settings.startWith === 'last'")
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    autosaved(pg)
    _new_start(pg)
    pg.wait_for_selector(".plot .chip")
    assert chips(pg) == ["Speed"] and pg.locator(".last-work").count() == 0
