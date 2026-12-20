"""MR1 - MR4 (owner, 2026-12-16): colours with several recordings open. Lines of ONE recording are coloured by the
signal's NAME (the same colour in every plot); TWO OR MORE recordings in a plot: each its recording's colour and each
signal a line style; a plot that changes rule says so (with Undo); many recordings: *Highlight one recording*; new
lines are 2 wide."""
import json
import os

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, _csv, env, frames, open_files, pg, save_as, settled, sig  # noqa: E402,F401

LINES = "window.__sv.state().ws.tabs[0].plots.flatMap((p) => p.signals)"


def _two_files(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    pg.evaluate("window.__sv.setState({ linkRuns: false })")        # one file's signal at a time


def _plot(pg, i=0):
    return S(pg, f"s.ws.tabs[0].plots[{i}].signals.map((x) => ({{ sig: x.sig, color: x.color.toUpperCase(), autoStyle: x.autoStyle ?? null }}))")


def _run_colours(pg):
    return S(pg, "Object.fromEntries(s.runs.filter((r) => r.format !== 'derived').map((r) => [r.id, r.color.toUpperCase()]))")


def test_mr1_the_same_signal_of_a_and_b_in_two_plots_has_one_colour(pg):
    _two_files(pg)
    sig(pg, "Speed", 0).click()
    pg.wait_for_function(f"{LINES}.length === 1")
    pg.locator(".sig", has_text="Speed").nth(1).click(button="right")
    pg.locator(".menu.ctx button", has_text="Add to a new plot").first.click()    # B's Speed in a plot of its own
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots.filter((p) => p.signals.length).length === 2")
    a, b = [p for p in S(pg, "s.ws.tabs[0].plots.map((p) => p.signals.map((x) => x.color))") if p]
    assert a == b                                                            # one name, one colour - whichever recording
    assert S(pg, "s.ws.nameColors && Object.keys(s.ws.nameColors).includes('Speed')")


def test_mr2_a_plot_gains_and_loses_a_second_recording(pg):
    _two_files(pg)
    sig(pg, "Speed", 0).click()
    sig(pg, "RPM", 0).click()
    pg.wait_for_function(f"{LINES}.length === 2")
    by_name = _plot(pg)
    assert by_name[0]["color"] != by_name[1]["color"] and all(x["autoStyle"] is None for x in by_name)
    sig(pg, "Speed", 1).click()                                              # B's Speed joins: coloured by recording
    pg.wait_for_function(f"{LINES}.length === 3")
    pg.wait_for_selector(".toast:has-text('Coloured by recording')")
    col = _run_colours(pg)
    lines = _plot(pg)
    assert all(x["color"] == col[x["sig"].split("/")[0]] for x in lines)
    assert {x["sig"].split("/", 1)[1]: x["autoStyle"] for x in lines} == {"Speed": "solid", "RPM": "dot"}
    pg.wait_for_selector(".plot .legend .sw.ls-dot")                       # the legend's swatch shows the style
    pg.locator(".toast:has-text('Coloured by recording') button", has_text="Undo").click()
    pg.wait_for_function(f"{LINES}.length === 2")                           # one Undo: the line and the recolouring
    assert _plot(pg) == by_name
    sig(pg, "Speed", 1).click()
    pg.wait_for_function(f"{LINES}.length === 3")
    pg.locator(".plot .chip", has_text="Speed").nth(1).locator(".rm").click()    # the last line of B leaves
    pg.wait_for_function(f"{LINES}.length === 2")
    pg.wait_for_selector(".toast:has-text('Coloured by signal')")
    assert _plot(pg) == by_name


def test_mr2_four_lines_two_signals_of_two_recordings(pg):
    _two_files(pg)
    for name in ("Speed", "RPM"):
        for k in (0, 1):
            sig(pg, name, k).click()
    pg.wait_for_function(f"{LINES}.length === 4")
    col = _run_colours(pg)
    lines = _plot(pg)
    assert all(x["color"] == col[x["sig"].split("/")[0]] for x in lines)
    styles = {x["sig"].split("/", 1)[1]: x["autoStyle"] for x in lines}
    assert styles == {"Speed": "solid", "RPM": "dot"} and "dash" not in styles.values()


def test_mr2_compare_plots_each_recording_in_its_colour(pg):
    _two_files(pg)
    pg.click("[aria-label='Compare runs']")
    pg.wait_for_selector(".sim-row", timeout=30000)
    pg.locator(".sim-row", has_text="Speed").first.click()                  # the signal of every recording in one plot
    found = "window.__sv.state().ws.tabs.flatMap((t) => t.plots).find((p) => p.signals.length >= 2 && p.signals.every((x) => x.sig.endsWith('/Speed')))"
    pg.wait_for_function(f"!!{found}", timeout=20000)
    col = _run_colours(pg)
    lines = pg.evaluate(f"{found}.signals.map((x) => [x.sig, x.color.toUpperCase(), x.autoStyle])")
    assert all(c == col[sid.split("/")[0]] for sid, c, _ in lines)
    assert {st for _, _, st in lines} == {"solid"}                          # one name: one style


def _session_json(path):
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    return doc, (doc.get("state") if isinstance(doc.get("state"), dict) else doc)


def test_mr1_an_old_session_opens_with_its_colours(pg):
    """A session saved before MR1 (no name map, the old palettes) opens with every line and recording as it was."""
    _two_files(pg)
    sig(pg, "Speed", 0).click()
    sig(pg, "RPM", 0).click()
    pg.wait_for_function(f"{LINES}.length === 2")
    pg.keyboard.press("Control+s"); save_as(pg, "old_colours")
    pg.wait_for_selector(".toast:has-text('old_colours')")
    path = os.path.join(pg.env["out"], "old_colours.svsession")
    doc, st = _session_json(path)
    old_lines, old_runs = ["#CC79A7", "#E69F00"], ["#3D8BFD", "#E5677A"]        # 26.U2's and T46's colours
    st["ws"].pop("nameColors", None)
    for x, c in zip(st["ws"]["tabs"][0]["plots"][0]["signals"], old_lines):
        x["color"] = c
        x.pop("colorSet", None); x.pop("autoStyle", None)
    for r, c in zip(st["runs"], old_runs):
        r["color"] = c
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f)
    pg.keyboard.press("Control+Shift+O")
    from test_features import goto_folder
    goto_folder(pg, pg.env["out"])
    pg.locator(".dialog .dialog-body .fs-row", has_text="old_colours.svsession").click(); pg.click(".dialog-foot .btn.primary")
    if pg.locator(".dialog .btn", has_text="Open anyway").count():
        pg.locator(".dialog .btn", has_text="Open anyway").click()
    pg.wait_for_function(f"JSON.stringify({LINES}.map((x) => x.color.toUpperCase())) === '{json.dumps(old_lines, separators=(',', ':'))}'", timeout=20000)
    settled(pg)
    assert sorted(_run_colours(pg).values()) == sorted(old_runs)


def test_mr3_eight_recordings_and_highlight_one(pg):
    t = np.arange(0, 10, 0.05)
    names = [f"rec_{k}.csv" for k in range(8)]
    for k, n in enumerate(names):
        _csv(os.path.join(pg.env["data"], n), ["Time", "Alt"], [t, 100 + k * 3 + np.sin(t + k)])
    open_files(pg, *names)
    pg.evaluate("window.__sv.setState({ linkRuns: false })")
    for k in range(8):
        sig(pg, "Alt", k).click()
    pg.wait_for_function(f"{LINES}.length === 8")
    colours = [x["color"] for x in _plot(pg)]
    assert len(set(colours)) == 8                                            # 8 recordings, 8 colours (the palette has 10)
    assert S(pg, "new Set(s.runs.filter((r) => r.format !== 'derived').map((r) => r.tag)).size") == 8
    # DS2: a group of the plot's View ▸ (and of a line's Display ▸)
    pg.locator(".plot").first.locator(".plot-more").click()
    pg.locator(".menu.ctx button[data-cmd='plot-view']").hover()
    pg.locator(".menu.ctx.sub .menu-head", has_text="Highlight one recording").wait_for()
    tag_c = S(pg, "s.runs.find((r) => r.name === 'rec_2.csv').tag")
    pg.locator(".menu.ctx.sub button", has_text=f"{tag_c} · ").first.click()
    rid = S(pg, "s.runs.find((r) => r.name === 'rec_2.csv').id")
    pg.wait_for_function(f"Object.values(window.__sv.state().highlightRec)[0] === '{rid}'")
    frames(pg, 3)
    pg.locator(".plot").first.locator(".plot-more").click()
    pg.locator(".menu.ctx button[data-cmd='plot-view']").hover()
    assert pg.locator(".menu.ctx.sub button", has_text="Envelope of the recordings").count() == 1   # three or more: the env view
    pg.locator(".menu.ctx.sub button", has_text="None - every").click()
    pg.wait_for_function("Object.keys(window.__sv.state().highlightRec).length === 0")
    # also from the legend's right-click on a line (MRi)
    pg.locator(".plot").first.locator(".chip").nth(4).click(button="right")
    pg.locator(".menu.ctx button[data-cmd='line-display']").hover()
    pg.locator(".menu.ctx.sub button", has_text=f"{tag_c} · ").first.click()
    pg.wait_for_function(f"Object.values(window.__sv.state().highlightRec)[0] === '{rid}'")


def test_mr4_a_new_line_is_two_wide_and_drawn_so(pg):
    """MR4: the default width is 2 and every line is drawn at it - a smooth one stroked, a dense one by the fast path
    (MRi: its pixel columns filled at the line's width; it was 1 device px, "the lines were thin")."""
    open_files(pg, "geo.csv")                                                # 300 samples: not dense
    sig(pg, "Lat").click()
    pg.wait_for_function(f"{LINES}.length === 1")
    assert S(pg, f"{LINES.replace('window.__sv.state()', 's')}[0].width") == 2
    settled(pg); frames(pg, 3)
    pg.wait_for_selector(".plot canvas")      # after another test's two files the plot's canvas may come a frame later
    # the drawn stroke: count the rows of the line's colour in one column of the canvas, in the plot's middle
    thick = pg.evaluate("""() => { const c = document.querySelector('.plot canvas'); const g = c.getContext('2d');
      const col = Math.floor(c.width / 2); const d = g.getImageData(col, 0, 1, c.height).data; let n = 0, best = 0;
      for (let i = 0; i < c.height; i++) { const a = d[i * 4 + 3], r = d[i * 4], gg = d[i * 4 + 1], b = d[i * 4 + 2];
        const ink = a > 0 && Math.max(r, gg, b) - Math.min(r, gg, b) > 60; n = ink ? n + 1 : 0; best = Math.max(best, n); }
      return best / (window.devicePixelRatio || 1); }""")
    assert thick >= 1.5, thick


# the thinnest column of a line in the plot's canvas, in CSS px: per pixel column, the coverage (alpha) of the line's
# coloured pixels summed; the least over the inner columns that hold ink (a dense line's columns are at least its width)
THINNEST = """() => { const c = document.querySelector('.plot canvas'); const g = c.getContext('2d');
  const d = g.getImageData(0, 0, c.width, c.height).data; let least = Infinity;
  for (let x = Math.floor(c.width * 0.15); x < c.width * 0.85; x++) { let sum = 0;
    for (let y = 0; y < c.height; y++) { const i = (y * c.width + x) * 4, a = d[i + 3];
      if (a > 0 && Math.max(d[i], d[i + 1], d[i + 2]) - Math.min(d[i], d[i + 1], d[i + 2]) > 60) sum += a / 255; }
    if (sum > 0.3) least = Math.min(least, sum); }
  return least / (window.devicePixelRatio || 1); }"""


def test_mri_a_dense_line_is_drawn_at_its_width(pg):
    """MRi: a dense line (3000 samples) at the default width 2 is about 2 px thick in every column, not 1 device px;
    a wider one thicker (the fast path fills each pixel column's min-max at the line's width)."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_function(f"{LINES}.length === 1")
    pg.wait_for_selector(".plot canvas")
    settled(pg); frames(pg, 3)
    pg.wait_for_function("!document.querySelector('.draw-in')")              # the first draw's animation is over
    thin = pg.evaluate(THINNEST)
    assert thin >= 1.6, thin
    pg.evaluate("""() => { const s = window.__sv.state(); const ws = structuredClone(s.ws);
      ws.tabs[0].plots[0].signals[0].width = 5; window.__sv.setState({ ws }); }""")
    pg.wait_for_function(f"{LINES}[0].width === 5")
    settled(pg); frames(pg, 3)
    assert pg.evaluate(THINNEST) >= 4, "a dense line 5 wide must be drawn about 5 px thick"
