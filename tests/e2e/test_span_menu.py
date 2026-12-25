"""ANB (owner, 2026-12-16: "everything an analyst who sees a phenomenon needs"): the span between the two cursors
reaches what the app has - its spectrum, step numbers, Compare over it -, a tab opens on the same time window
(Link X ▾ → …and every tab), and a chip adds the same signal from another recording beside it."""
import json

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, menu_item, open_files, pg, sig, span_action  # noqa: E402,F401

PLOT0 = "window.__sv.state().ws.tabs[0].plots"


def _span(pg, a, b):
    pg.evaluate(f"window.__sv.setState({{ cursor: {{ on: true, dual: true, t1: {a}, t2: {b}, active: 1 }} }})")


def _one_line(pg, name="Speed", run=0):
    sig(pg, name, run).click()
    pg.wait_for_function(f"{PLOT0}.some((p) => p.signals.length)")


def test_spectrum_of_the_span_opens_an_fft_plot_over_the_cursors(pg):
    open_files(pg, "run_a.csv")
    _one_line(pg)
    asked = []
    pg.on("request", lambda r: asked.append(json.loads(r.post_data or "{}")) if "/api/fft" in r.url else None)
    _span(pg, 4, 12)
    span_action(pg, "Spectrum of the plot's lines")
    pg.wait_for_function(f"{PLOT0}.some((p) => p.mode === 'fft' && p.signals.some((x) => x.sig.endsWith('/Speed')))")
    pg.wait_for_function("document.querySelectorAll('.plot').length === 2")
    pg.wait_for_function("document.querySelector('.plot.active canvas') !== null")
    pg.wait_for_timeout(600)                                        # (the chart asks after its short wait)
    assert any(b.get("t0") == 4 and b.get("t1") == 12 for b in asked), asked


def test_step_response_numbers_open_the_inspector_unfolded(pg):
    open_files(pg, "run_a.csv")
    _one_line(pg)
    _span(pg, 3, 9)
    span_action(pg, "Step-response numbers")
    pg.wait_for_selector(".step-info .si-toggle[aria-expanded='true']")
    assert S(pg, "s.selected && s.selected.sig.endsWith('/Speed') && s.inspectorOpen")


def test_zoom_to_the_span(pg):
    open_files(pg, "run_a.csv")
    _one_line(pg)
    _span(pg, 3, 9)
    span_action(pg, "Zoom to the span")
    pg.wait_for_function("(() => { const s = window.__sv.state(); const r = s.ranges[s.ws.tabs[0].id]; return r && r[0] === 3 && r[1] === 9; })()")


def _detail(pg):
    pg.locator(".sim-row", has_text="Speed").first.click()
    pg.wait_for_selector("table.cmp2 tbody")
    return pg.locator("table.cmp2").inner_text()


def test_compare_between_the_cursors_differs_from_the_whole(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    pg.evaluate("window.__sv.setState({ linkRuns: false })")
    _one_line(pg)
    _span(pg, 0, 3)
    span_action(pg, "Compare the recordings here")                 # Compare opens over the span
    pg.wait_for_selector(".cmp-over-span.on")
    pg.wait_for_selector(".sim-row", timeout=30000)
    asked = []
    pg.on("request", lambda r: asked.append(json.loads(r.post_data or "{}")) if r.url.endswith("/api/compare") else None)
    span_text = _detail(pg)
    assert any(b.get("windows") and all(w == [0, 3] for w in b["windows"].values()) for b in asked), asked
    pg.locator("[aria-label='Compare over'] .cmp-over-whole").click()
    pg.wait_for_function("!document.querySelector('.cmp-over-span.on')")
    pg.wait_for_function(f"document.querySelector('table.cmp2') === null || document.querySelector('table.cmp2').innerText !== {json.dumps(span_text)}",
                         timeout=30000)
    pg.wait_for_selector(".sim-row", timeout=30000)
    whole_text = _detail(pg)
    assert whole_text != span_text                                  # another RMS over the whole runs


def _two_tabs(pg):
    """Tab 1: A's Speed; tab 2: B's Speed (as *On which recordings?* makes Attitude · A / Attitude · B)."""
    open_files(pg, "run_a.csv", "run_b.csv")
    pg.evaluate("window.__sv.setState({ linkRuns: false })")
    _one_line(pg, "Speed", 0)
    pg.click("[aria-label='New tab']")
    pg.wait_for_function("window.__sv.state().ws.tabs.length === 2")
    sig(pg, "Speed", 1).click()
    pg.wait_for_function("window.__sv.state().ws.tabs[1].plots[0].signals.length === 1")
    pg.keyboard.press("Control+PageUp")
    pg.wait_for_function("(() => { const s = window.__sv.state(); return s.ws.activeTab === s.ws.tabs[0].id; })()")
    pg.evaluate("(() => { const s = window.__sv.state(); window.__sv.setState({ ranges: { ...s.ranges, [s.ws.tabs[0].id]: [6, 11] } }); })()")
    _span(pg, 7, 9)


WIN2 = "window.__sv.state().ranges[window.__sv.state().ws.tabs[1].id]"


def test_every_tab_keeps_the_window_and_the_cursors_when_on(pg):
    _two_tabs(pg)
    pg.locator(".link-x-more, .stage-more").first.click()                      # H: one plot a tab - in ⋯
    menu_item(pg, "…and every tab")
    pg.wait_for_function("window.__sv.state().linkXTabs === true")
    pg.keyboard.press("Control+PageDown")
    pg.wait_for_function(f"(() => {{ const r = {WIN2}; return r && r[0] === 6 && r[1] === 11; }})()")
    assert S(pg, "s.cursor.on && s.cursor.dual && s.cursor.t1 === 7 && s.cursor.t2 === 9")


def test_without_the_flag_a_tab_keeps_its_own_window(pg):
    _two_tabs(pg)
    pg.keyboard.press("Control+PageDown")
    pg.wait_for_function("(() => { const s = window.__sv.state(); return s.ws.activeTab === s.ws.tabs[1].id; })()")
    assert S(pg, f"!{WIN2.replace('window.__sv.state()', 's')}")      # as today: B's tab on its own (whole) window
    assert S(pg, "s.cursor.on && s.cursor.dual && s.cursor.t1 === 7 && s.cursor.t2 === 9")   # the cursors are the app's


def test_add_the_same_signal_from_b_colours_by_recording_one_undo(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    pg.evaluate("window.__sv.setState({ linkRuns: false })")
    _one_line(pg, "Speed", 0)
    pg.locator(".plot .chip", has_text="Speed").first.click(button="right")
    pg.locator(".menu.ctx button", has_text="Add the same signal from").first.hover()
    pg.locator(".menu.ctx.sub button", has_text="run_b").first.click()
    pg.wait_for_function(f"{PLOT0}[0].signals.length === 2")
    lines = S(pg, "s.ws.tabs[0].plots[0].signals.map((x) => ({ sig: x.sig, color: x.color.toUpperCase() }))")
    cols = S(pg, "Object.fromEntries(s.runs.filter((r) => r.format !== 'derived').map((r) => [r.id, r.color.toUpperCase()]))")
    assert [x["sig"].split("/", 1)[1] for x in lines] == ["Speed", "Speed"]
    assert all(x["color"] == cols[x["sig"].split("/")[0]] for x in lines)    # coloured by recording
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"{PLOT0}[0].signals.length === 1")                # one Undo
