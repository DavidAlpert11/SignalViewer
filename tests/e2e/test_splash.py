"""1.40 (owner, 2026-11-29): a splash while the app starts - in the page from its first byte, gone once the app has
drawn (the window's own splash, before the server is up, is tested in backend/tests/test_splash.py)."""
import urllib.request

import pytest

pw = pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401


def test_the_page_starts_with_the_splash_and_drops_it(pg):
    first = urllib.request.urlopen(pg.env["url"] + "/").read().decode("utf-8")
    assert 'id="sv-splash"' in first and "Signal Viewer" in first
    pg.reload()
    pg.wait_for_selector(".app")
    pg.wait_for_selector("#sv-splash", state="detached", timeout=5000)
    assert pg.locator("#sv-boot-fail").is_hidden()
