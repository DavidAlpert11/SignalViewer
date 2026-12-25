"""M34 FR3: the two cursors' labels sit in the time axis' margin, not on the curves; a double-click on a signal in
the list plots it once (it used to add and remove)."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg, sig  # noqa: E402,F401

# every time plot: the label boxes its cursor layer drew (page px) and its plot area
BOXES = """() => [...document.querySelectorAll('.plot')].map((p) => {
  const layer = p.querySelector('.u-cursor-layer'), over = p.querySelector('.u-over');
  if (!layer || !over || !layer.dataset.flags) return null;
  const l = layer.getBoundingClientRect(), o = over.getBoundingClientRect();
  return { over: [o.left, o.top, o.right, o.bottom],
           flags: JSON.parse(layer.dataset.flags).map(([x, y, w, h]) => [l.left + x, l.top + y, l.left + x + w, l.top + y + h]) };
}).filter(Boolean)"""


def overlap(a, b):
    return min(a[2], b[2]) - max(a[0], b[0]) > 0.5 and min(a[3], b[3]) - max(a[1], b[1]) > 0.5


def test_the_cursors_labels_are_off_the_plot_area(pg):
    pg.locator(".ex-card[data-example='investigate']").click()
    pg.wait_for_selector(".demo-guide[data-demo='investigate'] .btn.primary", timeout=30000)
    pg.click(".demo-guide .btn.primary")                               # What changed?: the heavy run's tab, the cursors on the first gust
    pg.wait_for_function("window.__sv.state().cursor.dual")
    pg.evaluate("window.__sv.setState({ panel: null })")               # What changed? is a page over the plots: back to them
    pg.wait_for_function("document.querySelectorAll('.plot .u-cursor-layer').length >= 3")
    pg.wait_for_function("[...document.querySelectorAll('.plot .u-cursor-layer')].every((c) => c.dataset.flags && JSON.parse(c.dataset.flags).length === 2)")
    plots = pg.evaluate(BOXES)
    assert len(plots) >= 3
    for p in plots:
        one, two = p["flags"]
        assert not overlap(one, p["over"]) and not overlap(two, p["over"]), p     # not on the data at all
        assert one[1] >= p["over"][3] - 0.5 and two[1] >= p["over"][3] - 0.5       # under the plot, in the axis' margin
        assert not overlap(one, two)                                              # and not on one another
        assert one[2] <= two[0] + 0.5                                             # each on the outer side of its line


def test_one_cursor_label_is_in_the_margin_too(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_selector(".plot .u-over")
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: false, t1: 12, active: 1 } })")
    pg.wait_for_function("(() => { const c = document.querySelector('.plot .u-cursor-layer'); return c && c.dataset.flags && JSON.parse(c.dataset.flags).length === 1; })()")
    p = pg.evaluate(BOXES)[0]
    assert not overlap(p["flags"][0], p["over"])
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: false } })")   # off: no label left behind
    pg.wait_for_function("!document.querySelector('.plot .u-cursor-layer').dataset.flags")


def test_a_double_click_plots_a_signal_once(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").dblclick()
    pg.wait_for_selector(".plot .chip")
    pg.wait_for_timeout(300)
    assert pg.locator(".plot .chip").count() == 1                      # exactly one new chip (it added and removed)
    assert S(pg, "s.ws.tabs[0].plots[0].signals.length") == 1
    sig(pg, "RPM").click()                                             # a single click: as before - adds...
    pg.wait_for_function("document.querySelectorAll('.plot .chip').length === 2")
    pg.wait_for_timeout(450)                                           # (not the second click of a double-click)
    sig(pg, "RPM").click()                                             # ... and a second single click removes
    pg.wait_for_function("document.querySelectorAll('.plot .chip').length === 1")
    pg.wait_for_timeout(450)
    sig(pg, "Speed").dblclick()                                        # on a plotted signal: it stays plotted
    pg.wait_for_timeout(300)
    assert [c.strip() for c in pg.locator(".plot .chip .nm").all_inner_texts()] == ["Speed"]


def test_ana_max_link_typed_t1_and_backspace_after_a_jump(pg):
    """ANA F5 / B2 / B3 / F6: the statistics' max is a link that puts the cursor where the max is (and brings it into
    view); a typed T1 outside the view is scrolled into view; Backspace after ] returns to the zoom before; 1/ΔT."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_selector(".plot .u-over")
    pg.evaluate("window.__sv.setState({ inspectorOpen: true })")
    key = pg.evaluate("(() => { const s = window.__sv.state(); const tb = s.ws.tabs.find(t => t.id === s.ws.activeTab); return tb.linkX ? tb.id : tb.plots[0].id; })()")
    # the whole run in view: the max (about 38, on the plateau 8 .. 18 s) is a link
    pg.locator(".inspector table.stats .stats-max").wait_for()
    pg.locator(".inspector table.stats .stats-max").click()
    pg.wait_for_function("window.__sv.state().cursor.on && window.__sv.state().cursor.t1 > 6 && window.__sv.state().cursor.t1 < 20")
    t_max = S(pg, "s.cursor.t1")
    # zoom far from it, then the min link brings its time into view (keeping the zoom width)
    pg.evaluate(f"window.__sv.setState({{ ranges: {{ ...window.__sv.state().ranges, ['{key}']: [24, 26] }} }})")
    pg.wait_for_function(f"(window.__sv.state().ranges['{key}'] || [0])[0] === 24")
    pg.locator(".inspector table.stats .stats-min").click()
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); const r = s.ranges['{key}']; return r && s.cursor.t1 >= r[0] && s.cursor.t1 <= r[1] && Math.abs(r[1] - r[0] - 2) < 1e-6; }})()")
    assert S(pg, "s.cursor.t1") != t_max
    # B2: a typed T1 outside the view is brought into view
    pg.evaluate(f"window.__sv.setState({{ ranges: {{ ...window.__sv.state().ranges, ['{key}']: [24, 26] }} }})")
    pg.locator(".inspector .ctime input").first.fill("10")
    pg.keyboard.press("Enter")
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); const r = s.ranges['{key}']; return s.cursor.t1 === 10 && r[0] <= 10 && r[1] >= 10; }})()")
    # B3: Backspace returns to the view before the jump
    pg.locator(".plot .u-over").first.hover()
    pg.keyboard.press("Backspace")
    pg.wait_for_function(f"(window.__sv.state().ranges['{key}'] || [0])[0] === 24")
    # F6: 1/ΔT beside ΔT
    pg.evaluate("window.__sv.setState({ cursor: { on: true, dual: true, t1: 10, t2: 10.25, active: 1 } })")
    pg.locator(".inspector .ana-rates").click()                              # H: behind their name
    pg.wait_for_selector(".inspector .ana-freq")
    assert "4" in pg.locator(".inspector .ana-freq .num").inner_text() and "Hz" in pg.locator(".inspector .ana-freq").inner_text()
    pg.click(".inspector .ana-copy-cursor")
    clip = pg.evaluate("navigator.clipboard.readText()")
    assert clip.splitlines()[0] == "\tT1\tT2\tΔ\tΔ/ΔT" and clip.splitlines()[1].startswith("t\t10\t10.25") and "Speed" in clip
    pg.click(".inspector .ana-copy-stats")
    clip = pg.evaluate("navigator.clipboard.readText()")
    assert clip.startswith("signal\tmin") and "t_max" in clip.splitlines()[0]


def test_ana_go_to_time_from_the_palette(pg):
    """ANA F12: a time typed in Ctrl+K offers Go to t = … - the cursor there, in view."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_selector(".plot .u-over")
    pg.keyboard.press("Control+k")
    pg.fill(".palette-input", "0:12.5")
    pg.wait_for_selector(".pal-item[data-cmd='goto-t']")
    assert "12.5" in pg.locator(".pal-item[data-cmd='goto-t']").inner_text()
    pg.keyboard.press("Enter")
    pg.wait_for_function("window.__sv.state().cursor.on && window.__sv.state().cursor.t1 === 12.5")
