"""H (2026-12-25; five people who saw only the screen, three advisers): a control stands on the screen when it works on the
data open now or is needed in the first minute; the rest comes with its data, or is in a fold and Ctrl+K. Nothing is gone.
A budget per first screen (tools/drive.py count()), so the load does not come back: over it, fold something - do not raise it.

    python -m pytest tests/e2e/test_fewer_controls.py -q
"""
import os
import sys
import time

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, file_menu, open_files, pg, settled  # noqa: E402,F401
from test_three_loggers import rig  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
from drive import COUNT  # noqa: E402

FLIGHT = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "gnc_end_to_end", "mission_run.csv")
RAIL = "[...document.querySelectorAll('nav.rail button')].map((b) => b.getAttribute('aria-label'))"
# a number or a symbol that stands alone says what it is: on itself or on what holds it
MUTE = r"""() => { const vis = (e) => { const r = e.getBoundingClientRect(); return e.checkVisibility({ visibilityProperty: true, opacityProperty: true }) && r.width > 2 && r.height > 2 && r.top < innerHeight; };
  const says = (e) => { for (let x = e; x && x !== document.body; x = x.parentElement) if (x.title || x.getAttribute('aria-label')) return true; return false; };
  const out = []; for (const root of document.querySelectorAll('.topbar, .rail, .side, .stage-bar, .timeline, .inspector, footer.status')) {
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); let n;
    while ((n = w.nextNode())) { const t = n.data.trim(), e = n.parentElement; if (t && !/\p{L}{2}/u.test(t) && t.length < 12 && e.tagName !== 'OPTION' && vis(e) && !says(e)) out.push(`${root.className}: ${t}`); }
    for (const b of root.querySelectorAll('button')) if (vis(b) && !/\p{L}{2}/u.test(b.innerText) && !says(b)) out.push(`${root.className} button: ${b.className}`); }
  return out; }"""


def pump(d):
    t = np.arange(0, 600, 0.5)
    r = np.random.default_rng(3)
    np.savetxt(os.path.join(d, "bench.csv"), np.c_[t, 6 + r.normal(0, .02, t.size), 40 + r.normal(0, .3, t.size), 38 + t / 200 + r.normal(0, .1, t.size)],
               delimiter=",", header="time,Pressure [bar],Flow [l/min],Temp [C]", comments="", fmt="%.4f")


def count(pg, most, words):
    got = pg.evaluate(COUNT, None)
    top = pg.evaluate(COUNT, ".topbar")["controls"]
    assert got["controls"] <= most and got["words"] <= words, (got["controls"], got["words"], got["names"], pg.evaluate("document.body.innerText")[-600:])
    assert pg.evaluate(MUTE) == []
    return top


def opened(pg, *names):
    pg.keyboard.press("Control+o")
    from test_features import goto_folder
    goto_folder(pg, pg.env["data"])
    for i, n in enumerate(names):
        pg.locator(".dialog .dialog-body .fs-row", has_text=n).first.click(modifiers=["Control"] if i else [])
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function(f"window.__sv.state().runs.filter(r => r.format !== 'derived').length >= {len(names)}", timeout=60000)
    settled(pg)
    pg.wait_for_timeout(2500)           # guards "nothing more comes" (finds, a view): a budget counted too early passes by itself


def test_no_file(pg):
    pg.wait_for_selector(".ex-card:nth-child(6)")
    pg.wait_for_selector("#sv-splash", state="detached")              # (its own words lie under the page for a moment)
    pg.wait_for_function("!document.querySelector('.restore-veil, .toast')")
    top = count(pg, 27, 235)
    assert top <= 9 and pg.evaluate(RAIL) == ["Data"]
    # what a person with no file may look for: data that arrives now, bytes
    pg.locator(".live-path").click()
    pg.wait_for_function("window.__sv.state().liveMenuOpen === true")
    pg.evaluate("window.__sv.setState({ liveMenuOpen: false, startOpen: true })")
    pg.locator(".messages-path").click()
    pg.wait_for_selector("nav.rail button[aria-label='Messages'].on")


def test_one_file_with_no_position(pg):
    pump(pg.env["data"])
    opened(pg, "bench.csv")
    top = count(pg, 62, 110)
    assert top <= 12, top
    assert pg.evaluate(RAIL) == ["Data", "Create signals", "Compare runs", "Investigate", "Checks"]
    # the three that left the row are in File, and work
    file_menu(pg, "Clear", "This tab's plots")
    pg.wait_for_function("window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots.every(p => !p.signals.length)")
    file_menu(pg, "Live: follow")
    pg.wait_for_selector(".live-btn.on")                              # what is on is seen, and stopped there
    pg.click(".live-btn")
    pg.wait_for_selector(".live-btn", state="detached")
    # Investigate: conditions; what asks about several runs waits for them
    pg.click("nav.rail button[aria-label='Investigate']")
    pg.wait_for_selector(".cond-new")
    assert pg.locator(".cond-matrix, .cs-list").count() == 0
    # the file saved again on the disk: Refresh comes, says which, and goes when used
    p = os.path.join(pg.env["data"], "bench.csv")
    os.utime(p, (time.time() + 5, time.time() + 5))
    b = pg.locator(".topbar .refresh-btn")
    b.wait_for(timeout=15000)
    assert "bench.csv was saved again" in b.get_attribute("title")
    b.click()
    b.wait_for(state="detached", timeout=20000)


def test_a_flight(pg):
    import shutil
    shutil.copy(FLIGHT, os.path.join(pg.env["data"], "flight_x.csv"))
    opened(pg, "flight_x.csv")
    pg.wait_for_timeout(9000)                                              # guards "nothing more comes": no check starts by itself
    assert count(pg, 98, 175) <= 12
    pg.click("nav.rail button[aria-label='Checks']")
    pg.locator("[data-tab=file]").click()
    pg.locator("details.file-sec summary", has_text="Instruments").wait_for()          # an attitude is recognised


def test_three_files(pg):
    rig(pg.env["data"])
    opened(pg, "ctrl3.csv", "daq3.csv", "fuel3.csv")
    assert count(pg, 66, 145) <= 12
    assert pg.locator(".link-toggle, .link-edits").count() == 0       # no name is in two of them: nothing to link
    pg.click("nav.rail button[aria-label='Investigate']")
    pg.wait_for_selector(".cond-matrix")
    assert pg.locator(".cs-list").count() == 1


def _run(pg, words, entry):
    pg.keyboard.press("Control+k")
    pg.fill(".palette-input", words)
    pg.locator(".pal-item", has_text=entry).first.click()


def test_what_was_folded_is_found_by_name_and_stays_once_asked_for(pg):
    pump(pg.env["data"])
    opened(pg, "bench.csv")
    if not S(pg, "s.ws.tabs[0].plots[0].signals.length"):
        pg.locator(".sig", has_text="Pressure").click()
        pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    pid = S(pg, "s.ws.tabs[0].plots[0].id")
    pg.evaluate("""(id) => { const s = window.__sv.state(), p = s.ws.tabs[0].plots[0];
      window.__sv.setState({ inspectorOpen: true, selected: { plotId: id, sig: p.signals[0].sig }, cursor: { ...s.cursor, on: true, dual: true, t1: 100, t2: 300, active: 1 } }); }""", pid)
    insp = pg.locator(".inspector")
    insp.locator("table.stats").wait_for()
    assert "RMS" in (insp.locator("table.stats td[data-l]").evaluate_all("e => e.map(x => x.dataset.l).join(' ')"))
    # noise makes no step, and is no state: neither is offered; the two rates are behind their name
    assert insp.locator(".si-toggle").count() == 0 and insp.get_by_role("button", name="State lane").count() == 0
    assert insp.locator(".ana-freq").count() == 0 and "Δ/ΔT" not in insp.inner_text()
    insp.locator(".ana-rates").click()
    assert "0.005" in insp.locator(".ana-freq").inner_text() and "Δ/ΔT" in insp.inner_text()
    pg.locator(".plot.active .plot-more").first.click()
    first = pg.locator(".menu.ctx:not(.sub) > .menu-group button, .menu.ctx:not(.sub) > button").all_inner_texts()[:4]
    assert any("Where else" in x for x in first), first
    pg.locator(".menu.ctx button", has_text="Analyse the span").hover()
    pg.locator(".menu.ctx.sub button", has_text="Spectrum").wait_for()
    pg.keyboard.press("Escape"); pg.keyboard.press("Escape")
    _run(pg, "step response", "Step response")
    insp.locator(".si-toggle").wait_for()
    _run(pg, "instruments", "Instruments")
    pg.locator("details.file-sec[open] summary", has_text="Instruments").wait_for()
    _run(pg, "cases", "Investigation cases")
    pg.wait_for_selector(".cs-list")
    _run(pg, "runs matrix", "Runs matrix")
    pg.wait_for_selector(".mx-dialog")


def test_a_step_brings_its_tools(pg):
    t = np.arange(0, 60, 0.05)
    np.savetxt(os.path.join(pg.env["data"], "valve.csv"), np.c_[t, np.where(t > 20, 1 - np.exp(-np.clip(t - 20, 0, None) / .3), 0)], delimiter=",", header="time,Valve", comments="", fmt="%.5f")
    open_files(pg, "valve.csv")
    pg.locator(".sig", has_text="Valve").click()
    pg.wait_for_function("Object.values(window.__sv.state().steps).some(Boolean)")
    pg.locator(".plot .mode-btn, .plot [aria-haspopup=menu]", has_text="Time").first.click()
    pg.locator(".menu.ctx button", has_text="Step response").wait_for()
