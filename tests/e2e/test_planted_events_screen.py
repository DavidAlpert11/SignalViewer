"""WCH-1 on the screen: the planted events (backend/tests/test_planted_events.py) as *What changed* and *Where they parted* show them - what
each did in words, a swing that went on not among them; the order told, each signal's time a bar on one axis."""
import os
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from test_features import S, env, open_files, pg, span_action  # noqa: E402,F401
from test_what_changed import _all_open  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend", "tests"))
from test_planted_events import planted, runs  # noqa: E402


def shot(pg, name):
    if os.environ.get("SV_SHOTS"):
        pg.wait_for_timeout(600)
        pg.screenshot(path=os.path.join(os.environ["SV_SHOTS"], name))


def test_what_changed_says_what_each_signal_did(pg):
    planted().to_csv(os.path.join(pg.env["data"], "planted.csv"), index=False)
    open_files(pg, "planted.csv")
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 29.5, t2: 33, active: 1 } })")
    pg.evaluate("const s = window.__sv.state(); s.commit(w => { w.tabs[0].plots[0].signals = []; return w; })")
    pg.locator(".sig", has_text="step").first.click()
    span_action(pg, "What changed?")
    pg.wait_for_selector(".wc-section")
    pg.select_option(".wc-scope", "all")
    pg.wait_for_selector(".wc-chead")
    _all_open(pg)
    said = {r.locator(".wc-name").inner_text().strip(): plain(r.locator(".wc-what").inner_text()) for r in pg.locator(".wc-row").all()}
    assert set(said) == {"vibration", "small_shake", "climb_faster", "frozen", "step", "slow_step"}, said        # not the swing, not the climb
    assert "shakes more 2.1×" in said["small_shake"] and "climbs faster" in said["climb_faster"] and "froze still for 2.7 s" in said["frozen"] and "rose 23×" in said["step"]
    for r in pg.locator(".wc-row").all():                                # the words stand beside the small picture and the time, not over them
        spark, what, rel = (r.locator(c).bounding_box() for c in (".wc-spark", ".wc-what", ".wc-rel"))
        assert spark["x"] + spark["width"] <= what["x"] + 1 and what["x"] + what["width"] <= rel["x"] + 1
    assert "2 did not change" in pg.locator(".wc-section").inner_text()
    pg.locator(".wc-section").evaluate("e => e.scrollIntoView()")
    shot(pg, "what_changed.png")
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    pg.wait_for_function("[...document.querySelectorAll('.wc-what')].some(e => e.textContent.includes('קפא'))")
    shot(pg, "what_changed_he.png")


def test_the_order_is_drawn_as_windows_on_one_axis(pg):
    for name, df in (("runA.csv", runs(1, 0, 1)), ("runB.csv", runs(2, 1, 1))):
        df.to_csv(os.path.join(pg.env["data"], name), index=False)
    open_files(pg, "runA.csv", "runB.csv")
    pg.evaluate("window.__sv.setState({ panel: 'investigate', panelChosen: true, cursor: { ...window.__sv.state().cursor, on: false, dual: false, t1: null, t2: null } })")
    pg.click(".investigate .inv-wc[data-mode='parted']")
    pg.wait_for_function("(() => { const s = document.querySelector('.pv-section'); return s && s.dataset.busy === '0' && s.dataset.n === '3'; })()", timeout=60000)
    text = plain(pg.locator(".pv-section").inner_text())
    assert "cause came first" in text and "slow is known only to between 12 and 28 s: it may have been earlier" in text and "Followed by effect" in text
    assert pg.locator(".pv-tie").count() == 0
    bar = lambda n: [float(pg.locator(f".pv-row[data-name='{n}'] .pv-lane").get_attribute(k)) for k in ("data-from", "data-to")]       # noqa: E731
    assert bar("cause")[1] < bar("effect")[0]                       # two bars apart: their order is known
    assert bar("slow") == [0, 100] and pg.locator(".pv-row[data-name='slow'] .pv-lane.vague").count() == 1
    pg.locator(".pv-rank").evaluate("e => e.scrollIntoView()")
    shot(pg, "where_parted.png")
