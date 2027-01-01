"""SX1 (owner, 2026-12-13: "with Run from the app the Goal step is cut - only half of it is seen"): every step of
every path into Sweeps is wholly reachable - each control of the step can be scrolled into view and takes a click
there (nothing clipped by a fixed width or a hidden overflow), at 1280x800, in English and in Hebrew. The cause was a
720 px cap on the Goal step of a study with no table open (study.css)."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, frames, pg, set_language, open_example  # noqa: E402,F401
from test_sweeps_workspace import _to_sweeps  # noqa: E402

STEPS = ("data", "columns", "results", "next")

# every visible control of the step: scrolled into view (centred, clear of sticky headers), the point at its centre
# must be on it - and inside the window. Returns the ones that are not (their text / label and why).
UNREACHABLE = """() => {
  const bad = [];
  const flow = document.querySelector('.sw-flow');
  const els = [...flow.querySelectorAll('button, input, select, textarea, summary')]
    .filter((e) => !e.closest('.sw-flow-nav, .flow-nav, .notices, .demo-guide') && e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden'
      // a folded part inside a folded part (Table tools ▸ Correct one cell): not rendered at all
      && (!e.checkVisibility || e.checkVisibility())
      // inside a folded part: not shown (its summary is checked)
      && !(e.parentElement && e.parentElement.closest('details:not([open])') && !(e.tagName === 'SUMMARY' && e.parentElement === e.parentElement.closest('details:not([open])'))));
  for (const e of els) {
    e.scrollIntoView({ block: 'center', inline: 'center' });
    const r = e.getBoundingClientRect();
    const x = r.left + Math.min(r.width / 2, 8), y = r.top + r.height / 2;
    const name = (e.getAttribute('aria-label') || e.textContent || e.className || e.tagName).trim().slice(0, 40);
    if (x < 0 || y < 0 || x > innerWidth || y > innerHeight) { bad.push(name + ' (outside the window)'); continue; }
    const hit = document.elementFromPoint(x, y);
    if (!hit || !(e === hit || e.contains(hit) || hit.contains(e) || (e.labels && [...e.labels].some((l) => l.contains(hit)))))
      bad.push(name + ' (covered by ' + (hit ? hit.className || hit.tagName : 'nothing') + ')');
  }
  return bad;
}"""


def _check_steps(pg, path):
    out = {}
    for step in STEPS:
        if not pg.locator(f".sw-step-btn[data-flow={step}]").count():        # a ready table has no Run until it is asked for
            continue
        pg.locator(f".sw-step-btn[data-flow={step}]").click()
        pg.wait_for_selector(f".sw-flow[data-flow={step}]")
        pg.wait_for_timeout(600)
        bad = pg.evaluate(UNREACHABLE)
        if bad:
            out[step] = bad
            if os.environ.get("SV_REACH_SHOTS"):
                pg.screenshot(path=os.path.join(os.environ["SV_REACH_SHOTS"], f"{path.replace(' ', '_')}_{step}.png"))
    assert not out, f"{path}: controls not reachable: {out}"


@pytest.mark.parametrize("lang", ["en", "he"])
def test_run_from_the_app_every_step_reachable(pg, lang):
    pg.set_viewport_size({"width": 1280, "height": 800})
    # Run from the app: the envelope example (a study with no table open until round 1)
    open_example(pg, "runEnvelope")
    pg.wait_for_function("(window.__svStudy.state().path || '').endsWith('pid.svstudy.json')", timeout=30000)
    if lang == "he":
        set_language(pg, "he")
    pg.locator(".sw-step-btn[data-flow=columns]").click()
    pg.wait_for_selector(".pl-cols")
    # the Goal table: its last column (what to optimise) is wholly in the window, beside the side panel
    box = pg.locator(".pl-cols tr[data-col='energy'] .gw-inline").bounding_box()
    assert box and box["x"] >= 0 and box["x"] + box["width"] <= 1280
    # ... and seen without scrolling the table sideways (the 720 px cap cut its last columns)
    assert pg.evaluate("(() => { const w = document.querySelector('.pl-cols').closest('.sw-table-wrap'); return w.scrollWidth <= w.clientWidth + 1; })()")
    _check_steps(pg, "run from the app")


def test_start_from_nothing_every_step_reachable(pg):
    pg.set_viewport_size({"width": 1280, "height": 800})
    _to_sweeps(pg)
    pg.locator(".sw-start-nothing").click()
    pg.wait_for_selector("[data-part=setup]")
    _check_steps(pg, "start from nothing")


def test_i_have_results_every_step_reachable(pg):
    pg.set_viewport_size({"width": 1280, "height": 800})
    open_example(pg, "sweepTable")
    pg.wait_for_selector(".sw-study-wrap", timeout=30000)
    pg.wait_for_function("!!window.__svSweeps", timeout=30000)
    _check_steps(pg, "I have results")


def test_an_examples_line_that_comes_while_settings_is_open_leaves_it_the_keyboard(pg):
    """The line of a guided example comes once its study has opened, and took the focus to its button: with Settings open by then, Escape closed the
    line and Settings stayed. The study is held until a language was pressed there."""
    held = []
    pg.route("**/api/sweeps/study/open", held.append)
    with pg.expect_request("**/api/sweeps/study/open"):
        open_example(pg, "runEnvelope")
    pg.click(".topbar [aria-label='Settings']")
    pg.locator(".dialog.settings [role='radio']", has_text="English").click()
    pg.wait_for_function("document.activeElement.closest('.dialog.settings')")
    assert pg.locator(".demo-guide").count() == 0
    held.pop().continue_()
    pg.wait_for_selector(".demo-guide")
    frames(pg)                                                                                    # (what is done after it is drawn)
    assert pg.evaluate("!!document.activeElement.closest('.dialog.settings')")
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".dialog.settings", state="detached")
    assert pg.locator(".demo-guide").count() == 1
