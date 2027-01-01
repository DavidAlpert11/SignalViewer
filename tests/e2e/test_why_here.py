"""Why did this jump here?: asked on a line at its jump, and between two cursors about the line under the pointer - What changed told which signal it is
about (WhyHere.tsx): its jump, the others by when they moved, no score. No signal chosen: What changed as it was."""
import os
import re
import shutil

import pytest

from conftest import plain
from test_features import ROOT, S, env, open_files, pg, set_language  # noqa: F401


@pytest.fixture
def heavy(pg):  # noqa: F811
    d = os.path.join(pg.env["data"], "why")
    os.makedirs(d, exist_ok=True)
    shutil.copy(os.path.join(ROOT, "examples", "investigate", "heavy_payload.csv"), d)
    data, pg.env["data"] = pg.env["data"], d
    open_files(pg, "heavy_payload.csv")
    pg.env["data"] = data
    pg.locator(".sig", has_text=re.compile(r"^\s*Roll")).first.dblclick()
    pg.wait_for_function("window.__sv.state().ws.tabs.some((t) => t.plots.some((p) => p.signals.some((s) => s.sig.endsWith('/Roll'))))")
    show(pg, 36, 42)
    return pg


def show(p, a, b):
    p.evaluate("""([a, b]) => { const st = window.__sv.state(), tb = st.ws.tabs.find((t) => t.id === st.ws.activeTab);
      window.__sv.setState({ ranges: Object.fromEntries(tb.plots.flatMap((x) => [[x.id, [a, b]], [tb.id, [a, b]]])) }); }""", [a, b])
    p.wait_for_function("window.__sv.state().busy === 0 && !document.querySelector('.plot-loading')")


def right_click_at(p, t, a=36, b=42):
    """On the upright of the jump, half way up the plot."""
    box = p.locator(".plot .u-over").first.bounding_box()
    p.mouse.click(box["x"] + (t - a) / (b - a) * box["width"], box["y"] + box["height"] / 2, button="right")


def answered(p):
    p.wait_for_selector(".wh-section[data-ready='1']", timeout=30000)


def test_asked_on_the_line_at_its_jump(heavy):
    p = heavy
    right_click_at(p, 38.44)
    row = p.locator(".menu.ctx button", has_text="Why did Roll jump here?")
    assert row.count() == 1
    row.click()
    answered(p)
    assert "Roll" in plain(p.locator(".wh-section h3").inner_text())
    t = float(p.locator(".wh-jump").get_attribute("data-t"))
    assert abs(t - 38.43) < .05
    names = p.locator(".wh-group[data-group=before] .wh-row").evaluate_all("(xs) => xs.map((x) => x.dataset.name)")
    assert names[:3] == ["Wind", "Vibe_Z", "Motor3"]
    first = plain(p.locator(".wh-group[data-group=before] .wh-row").first.inner_text())
    assert "before" in first and "Before all 3 of its jumps, more often than chance; never without one" in first
    # no score, no arrows of who leads whom; and the fixed line
    assert p.locator(".wh-section .wc-score, .wh-section .wc-chain, .wh-section .wc-why").count() == 0
    assert "something not recorded may have moved both" in plain(p.locator(".wh-unseen").inner_text())
    # the cursors stand on the stretch: another place is asked about by moving them
    span = S(p, "[s.cursor.t1, s.cursor.t2]")
    assert span[0] < t < span[1] and p.locator(".wh-again").count() == 0
    p.evaluate("window.__sv.setState((s) => ({ cursor: { ...s.cursor, t1: 20, t2: 21 } }))")
    p.locator(".wh-again").click()
    p.wait_for_selector(".wh-none[data-none='none']", timeout=30000)
    assert "There is no jump in Roll here." in plain(p.locator(".wh-none").inner_text()) and p.locator(".wh-row").count() == 0
    # ... and its nearest one is offered
    p.locator(".wh-nearest").click()
    p.wait_for_selector(".wh-jump", timeout=30000)


def test_between_two_cursors_about_the_line_and_in_hebrew(heavy):
    p = heavy
    p.evaluate("window.__sv.setState((s) => ({ cursor: { ...s.cursor, on: true, dual: true, t1: 38, t2: 39.3 } }))")
    right_click_at(p, 38.44)
    assert p.locator(".menu.ctx button", has_text="Why did Roll jump here?").count() == 1
    p.locator(".menu.ctx button", has_text="Why did Roll jump here?").click()
    answered(p)
    assert S(p, "[s.whatChanged.a, s.whatChanged.b]") == [38, 39.3]
    # the other jumps, to go to
    p.locator(".wh-jumps button").nth(1).click()
    p.wait_for_function("Math.abs(Number(document.querySelector('.wh-jump')?.dataset.t) - 63.4) < 0.2", timeout=30000)
    set_language(p, "he")
    p.wait_for_function("document.querySelector('.wh-section h3')?.innerText.includes('קפץ כאן')")
    assert "יותר מאשר במקרה" in plain(p.locator(".wh-group[data-group=before] .wh-row").first.inner_text())
    assert p.errors == []


def test_with_no_signal_chosen_it_is_what_it_was(heavy):
    p = heavy
    asked = []
    p.on("request", lambda r: asked.append(r.url.rsplit("/", 1)[1]) if "/api/firstchange" in r.url or "/api/jumphere" in r.url else None)
    p.evaluate("window.__sv.setState((s) => ({ cursor: { ...s.cursor, on: true, dual: true, t1: 38, t2: 39.3 } }))")
    right_click_at(p, 38.44)
    p.locator(".menu.ctx button", has_text="What changed?").click()
    p.wait_for_selector(".wc-verdict", timeout=30000)
    assert p.locator(".wh-section").count() == 0 and p.locator(".wc-score").count() > 0 and set(asked) == {"firstchange"}
