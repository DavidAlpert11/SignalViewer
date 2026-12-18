"""IV10 on the screen: two runs that differ only by a shift in time (the manager's probe: a command, a lag of it, a
second lag; B the same 0.37 s later). *Where they parted* lined up from the start says it first - in *What differs
between the runs* and as the account's first line - with *Line up by 0.37 s*; asked that way nothing parts; *Back*
returns. Hebrew too.

    python -m pytest tests/e2e/test_shift_screen.py -q
"""
import os
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg, settled  # noqa: E402,F401
from test_where_parted import _answered  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend", "tests"))
SHOTS = "/tmp/iv10"


@pytest.fixture(autouse=True)
def _files(pg):
    import pathlib
    from test_time_shift import _chain, _csvs
    d = pathlib.Path(pg.env["data"])
    if not (d / "shifted_a.csv").exists():
        _csvs(d, _chain(), _chain(0.37), stem="shifted")
    yield


def _shot(pg, name):
    pg.evaluate("window.__sv.setState({ toasts: [] })")
    os.makedirs(SHOTS, exist_ok=True)
    pg.screenshot(path=f"{SHOTS}/{name}.png", full_page=True)


def _plain(s):
    return s.replace("\u2066", "").replace("\u2068", "").replace("\u2069", "")


def _open(pg):
    open_files(pg, "shifted_a.csv", "shifted_b.csv")
    pg.evaluate("window.__sv.setState({ panel: 'investigate', panelChosen: true, cursor: { ...window.__sv.state().cursor, on: false, dual: false, t1: null, t2: null } })")
    pg.click(".investigate .inv-wc[data-mode='parted']")
    pg.wait_for_selector(".pv-section")
    _answered(pg)


def test_said_first_and_lined_up_by_it_nothing_parts_and_back(pg):
    _open(pg)
    assert S(pg, "s.parted.settings.align") == "start" and pg.locator(".pv-section").get_attribute("data-n") == "3"
    # said once in full: where to look first, with its one action beside it
    head = _plain(pg.locator(".pv-look .pv-look-line").first.inner_text())
    assert head.startswith("B is A, 0.37 s later (3 signals agree): lined up that way nothing parts") and "±" not in head
    assert pg.locator(".pv-look .pv-lineup").count() == 1 and pg.locator(".pv-lineup").count() == 1
    # what differs between the runs: a short row; the account: not again, one note that it is the shift's
    assert _plain(pg.locator(".pv-inputs .pv-shift").inner_text()).strip() == "Time: B 0.37 s later than A"
    assert pg.locator(".pv-shift").get_attribute("data-explains") == "all"
    assert all(k != "shift" for k in pg.locator(".pv-story .pv-line-ev").evaluate_all("els => els.map(e => e.dataset.kind)"))
    assert pg.locator(".pv-story .pv-shift-note").inner_text() == "Lined up as now, every parting below is the shift."
    assert pg.locator(".pv-before .pv-asrecorded").inner_text().startswith("As recorded, before lining up by")
    assert float(pg.evaluate("getComputedStyle(document.querySelector('.pv-before .pv-rank')).opacity")) < 1
    assert _plain(pg.evaluate("document.body.innerText")).count("0.37 s later (3 signals agree)") == 1
    _shot(pg, "probe_before_en")
    pg.click(".pv-lineup")
    pg.wait_for_function("window.__sv.state().parted.settings.align === 'shift'")
    _answered(pg)
    pg.wait_for_function("document.querySelector('.pv-section').dataset.n === '0'")
    assert S(pg, "s.parted.settings.shiftBy") == pytest.approx(-0.37, abs=3e-3)
    assert pg.locator(".pv-shift").count() == 0 and pg.locator(".pv-rank").count() == 0      # nothing parts
    assert pg.locator(".pv-align").input_value() == "shift"
    assert float(pg.locator(".pv-shiftby").input_value()) == pytest.approx(0.37, abs=3e-3)    # as the sentence says it
    assert pg.locator(".pv-before").count() == 0
    _shot(pg, "probe_after_en")
    pg.click(".pv-lineup-back")
    pg.wait_for_function("window.__sv.state().parted.settings.align === 'start'")
    _answered(pg)
    pg.wait_for_function("document.querySelector('.pv-section').dataset.n === '3'")
    assert pg.locator(".pv-shift").count() == 1 and S(pg, "s.parted.settings.shiftBy") is None


def test_hebrew(pg):
    _open(pg)
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    pg.wait_for_function("document.documentElement.dir === 'rtl'")
    pg.wait_for_function("/[\\u0590-\\u05FF]/.test(document.querySelector('.pv-shift')?.innerText || '')")
    pg.wait_for_function("/[\\u0590-\\u05FF]/.test(document.querySelector('.pv-look-line')?.innerText || '')")
    text = pg.locator(".pv-look .pv-look-line").first.inner_text()
    assert "מאוחר יותר" in _plain(text) and "\u2066" in text and "±" not in text      # the numbers isolated
    assert _plain(pg.locator(".pv-shift").inner_text()).strip() == "זמן: B מאוחרת ב-0.37 שנ׳ מ-A"
    assert "יישור לפי" in pg.locator(".pv-lineup").inner_text()
    _shot(pg, "probe_before_he")
