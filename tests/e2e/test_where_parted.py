"""IV5: Where did the runs part - What changed's second mode, on the example pair (examples/param_change: one pump model
run twice, only the motor's torque constant kt changed) and on a needle (one short spike of difference in a long run).

    python -m pytest tests/e2e/test_where_parted.py -q
"""
import os
import re
import shutil

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg, settled, sig  # noqa: E402,F401

PAIR = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "param_change")
FILES = ("pump_kt050.csv", "pump_kt055.csv")
ORDER = ["motor.torque [N*m]", "shaft.speed [rad/s]", "pump.flow [l/min]", "line.pressure [bar]", "tank.level [m]"]
SHOTS = "/tmp/iv5s"


@pytest.fixture(autouse=True)
def _pair(pg):
    for f in FILES:
        dst = os.path.join(pg.env["data"], f)
        if not os.path.exists(dst):
            shutil.copy(os.path.join(PAIR, f), dst)
    yield


def _answered(pg, timeout=60000):
    """The answer is in for the settings on screen: nothing asked, nothing loading, a count shown."""
    pg.wait_for_function("""(() => { const s = document.querySelector('.pv-section');
      return s && s.dataset.busy === '0' && s.dataset.n !== '' && window.__sv.state().busy === 0; })()""", timeout=timeout)


def _names(pg):
    return [x.strip() for x in pg.locator(".pv-row .pv-name").all_inner_texts()]


def _open_pair(pg):
    open_files(pg, *FILES)
    pg.evaluate("window.__sv.setState({ panel: 'investigate', panelChosen: true, cursor: { ...window.__sv.state().cursor, on: false, dual: false, t1: null, t2: null } })")
    pg.wait_for_selector(".investigate .inv-wc[data-mode='parted']")
    assert pg.get_attribute(".investigate .inv-wc", "aria-disabled") is None     # no cursors, still one click
    pg.click(".investigate .inv-wc")
    pg.wait_for_selector(".pv-section")
    _answered(pg)


def test_the_example_pair_parts_in_the_models_order_with_no_cursors(pg):
    _open_pair(pg)
    a, b = S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => r.id)")
    assert S(pg, "s.parted.settings.a") == [a] and S(pg, "s.parted.settings.b") == [b]      # A the first, B the second
    assert S(pg, "s.parted.settings.range") == "whole" and S(pg, "s.cursor.on") is False
    assert _names(pg) == ORDER                                                     # torque first, the model's order
    assert pg.locator(".pv-row").first.get_attribute("data-t") == "3"
    # what differs in the inputs, above the ranking
    row = pg.locator(".pv-const tr[data-name='param.kt [N*m/A]']")
    assert row.count() == 1 and "0.05" in row.inner_text() and "0.055" in row.inner_text()
    assert pg.locator(".pv-inputs").evaluate("(el) => !!(el.compareDocumentPosition(document.querySelector('.pv-rank')) & Node.DOCUMENT_POSITION_FOLLOWING)")
    # the caveat; the words of a row; ties shown as blocks
    assert "candidate, not a cause" in pg.inner_text(".pv-caveat")
    speed = pg.locator(".pv-row[data-name='shaft.speed [rad/s]']")
    assert "between" in speed.locator(".pv-when").inner_text() and "its noise" in speed.locator(".pv-from").inner_text()
    follows = speed.locator(".pv-follows").inner_text().replace("\u2068", "").replace("\u2069", "")
    assert "follows motor.torque [N*m] (same shape" in follows and "behind" in follows               # a shape's lag, not a gap
    assert "precision" in pg.locator(".pv-row").first.locator(".pv-from").inner_text()
    assert pg.locator(".pv-tie").count() >= 1
    # a tie's window holds its rows' own (it said "3 – 3.66 s" above a row "between 2.46 and 4.22 s")
    assert pg.locator(".pv-tie").first.inner_text().startswith("Together, 2.46 – 4.22 s")
    # the heat map: a row per ranked signal in the ranking's order, one column per device pixel drawn
    cv = pg.locator(".pv-canvas")
    pg.wait_for_function("document.querySelector('.pv-canvas')?.dataset.drawn === '1'")
    assert cv.get_attribute("data-names").split("|") == ORDER
    assert int(cv.get_attribute("data-cols")) == pg.evaluate("Math.round(document.querySelector('.pv-canvas').getBoundingClientRect().width * devicePixelRatio)")
    assert pg.locator(".pv-same summary").inner_text().startswith("The same (2)")
    # the journal and the Ctrl+K entry
    assert any("Where" in j and "parted" in j for j in S(pg, "s.journal.map(j => j.text)"))
    os.makedirs(SHOTS, exist_ok=True)
    pg.screenshot(path=f"{SHOTS}/parted_en_light.png", full_page=True)


def test_span_and_event_ranges(pg):
    _open_pair(pg)
    # between the cursors: everything had parted before 10 s - listed as already different, none ranked
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 10, t2: 30, active: 1 } })")
    pg.select_option(".pv-range", "span")
    pg.wait_for_function("window.__sv.state().parted.settings.t0 === 10")
    _answered(pg)
    assert pg.locator(".pv-row").count() == 0
    assert [x.get_attribute("data-name") for x in pg.locator(".pv-already li").all()] == ORDER
    # the sceptical pass: never "the runs are the same" over a span where every signal was already apart
    head = pg.inner_text(".pv-look")
    assert "same" not in head and "Nothing parted anew between 10 and 30 s - 5 signals were already different" in head
    # up to a marked moment with none marked yet: no stale count, no heat map to click - say what to do
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: false, dual: false, t1: null, t2: null } })")
    pg.select_option(".pv-range", "event")
    pg.wait_for_selector(".pv-why")
    assert "type it, or place cursor 1" in pg.inner_text(".pv-why") and "heat map" not in pg.inner_text(".pv-section")
    assert pg.locator(".pv-count").count() == 0
    # up to a marked moment: cursor 1 at 5 s - three had parted by then
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: false, t1: 5, t2: null, active: 1 } })")
    pg.select_option(".pv-range", "event")
    pg.click(".pv-event-cursor")
    pg.wait_for_function("window.__sv.state().parted.settings.event === 5")
    _answered(pg)
    assert _names(pg) == ORDER[:3]
    assert "at the moment" in pg.locator(".pv-row").first.locator(".pv-size").inner_text()
    # a click on the heat map marks another moment
    box = pg.locator(".pv-canvas").bounding_box()
    pg.locator(".pv-canvas").click(position={"x": box["width"] * 0.5, "y": 3})     # the middle of 0..5 s (scrolled to)
    pg.wait_for_function("Math.abs(window.__sv.state().parted.settings.event - 2.5) < 0.1")
    _answered(pg)
    assert _names(pg) == []                                                # nothing had parted by 2.5 s


def test_swap_names_each_file_by_one_letter_and_the_inputs_line_up(pg):
    """The sceptical pass: after Swap the reference select said "B · pump_kt050.csv" beside Run B's "A · pump_kt050.csv"
    (a role letter beside the recording's tag); the inputs' A / B headers sat centred over end-aligned values."""
    _open_pair(pg)
    texts = lambda: [pg.inner_text(".pv-story-hint")] + pg.locator(".pv-story .pv-ev-text").all_inner_texts() + pg.locator(".pv-look-line").all_inner_texts()
    before = texts()
    pg.click(".pv-swap")
    pg.wait_for_function("window.__sv.state().parted.settings.reference === 'B'")
    _answered(pg)
    # finding 21 (decided): the account names the runs by the recordings' tags - after Swap pump_kt055 is still B and
    # the reference still A; the same facts (which run a sentence starts with may change, never a letter's file)
    plain = lambda xs: [x.replace("\u2068", "").replace("\u2069", "").replace("\u2066", "") for x in xs]
    after = plain(texts())
    assert after[0] == plain(before)[0] == "A is the reference - an order of events, never a cause"
    assert "motor.torque steps to 1.1 in B, where A steps to 1 - the first parting" in plain(before)
    assert "motor.torque steps to 1 in A, where B steps to 1.1 - the first parting" in after
    assert [x for x in after if "shaft.speed parted" in x] == [x for x in plain(before) if "shaft.speed parted" in x]
    assert pg.locator(".pv-row").first.locator(".pv-size").inner_text().startswith("↑ B above A")   # the same fact as "A below B"
    assert pg.inner_text(".pv-table thead") .count("B − A") == 1                            # its difference, by the tags
    ref = pg.locator(".pv-ref").evaluate("e => e.options[e.selectedIndex].text")
    run_b = pg.locator(".pv-b").evaluate("e => e.options[e.selectedIndex].text")
    assert ref == run_b and "pump_kt050" in ref                            # the same file, the same words
    assert pg.inner_text(".pv-field:has(.pv-ref) > span") == "The reference run"
    head = pg.locator(".pv-const th").nth(1).bounding_box()
    cell = pg.locator(".pv-const tbody td").nth(1).bounding_box()
    assert abs((head["x"] + head["width"]) - (cell["x"] + cell["width"])) < 2  # a value ends where its header ends


def test_sensitivity_changes_the_count(pg):
    _open_pair(pg)
    assert pg.get_attribute(".pv-count", "data-n") == "5"
    pg.fill(".pv-floor", "10")                                             # ignore differences under 10 % of the range
    pg.wait_for_function("window.__sv.state().parted.settings.floor === 0.1")
    _answered(pg)
    assert pg.get_attribute(".pv-count", "data-n") == "2"
    assert "your setting" in pg.locator(".pv-row").first.locator(".pv-from").inner_text()
    pg.fill(".pv-floor", "")                                               # off again
    pg.wait_for_function("window.__sv.state().parted.settings.floor === 0")
    _answered(pg)
    assert pg.get_attribute(".pv-count", "data-n") == "5"


def test_a_row_plots_a_b_and_the_difference_with_one_undo(pg):
    _open_pair(pg)
    tabs = S(pg, "s.ws.tabs.length")
    pg.locator(".pv-row .pv-name").first.click()
    pg.wait_for_function(f"window.__sv.state().ws.tabs.length === {tabs + 1}")
    a, b = S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => r.id)")
    plots = S(pg, "s.ws.tabs.find(t => t.id === s.ws.activeTab).plots.map(p => p.signals.map(x => x.sig))")
    assert plots[0] == [f"{a}/motor.torque [N*m]", f"{b}/motor.torque [N*m]"]
    assert len(plots[1]) == 1 and plots[1][0].startswith("derived/")
    assert S(pg, "s.cursor.on") and S(pg, "s.cursor.t1") == 3                 # a cursor on the parting
    lo, hi = S(pg, "Object.values(s.ranges).slice(-1)[0]")
    assert lo < 3 < hi and hi - lo < 10                                    # zoomed around it
    assert pg.locator(".side.investigate .pv-section").count() == 1          # the answer beside the plots
    pg.locator(".plot").first.click()
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"window.__sv.state().ws.tabs.length === {tabs}")  # one Undo takes the tab away
    # Plot the first N
    pg.click(".pv-plot-top")
    pg.wait_for_function(f"window.__sv.state().ws.tabs.length === {tabs + 1}")
    assert S(pg, "s.ws.tabs.find(t => t.id === s.ws.activeTab).plots.length") == 5


def test_the_earlier_list_keeps_the_runs_compared(pg):
    _open_pair(pg)
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 10, t2: 12, active: 1 } })")
    pg.click(".wc-mode-span")                                              # the other mode, chosen inside
    pg.wait_for_function("window.__sv.state().whatChanged && window.__sv.state().parted === null")
    pg.wait_for_selector(".cs-row[data-kind='divergence']")                 # IV6: kept as a case
    pg.click(".cs-row[data-kind='divergence'] .cs-name")
    pg.wait_for_function("window.__sv.state().parted !== null && window.__sv.state().whatChanged === null")
    _answered(pg)
    assert _names(pg) == ORDER


def test_hebrew_and_dark_theme(pg):
    _open_pair(pg)
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    pg.wait_for_function("document.documentElement.dir === 'rtl'")
    pg.wait_for_function("/[\\u0590-\\u05FF]/.test(document.querySelector('.pv-caveat')?.innerText || '')")      # (Hebrew: its own chunk)
    _answered(pg)
    pg.wait_for_function("document.querySelector('.pv-canvas')?.dataset.drawn === '1'")
    assert pg.evaluate("getComputedStyle(document.querySelector('.pv-heat')).direction") == "ltr"     # time left to right
    assert pg.evaluate("getComputedStyle(document.querySelector('.pv-table')).direction") == "rtl"    # the table mirrors
    assert "מועמד" in pg.inner_text(".pv-caveat")
    os.makedirs(SHOTS, exist_ok=True)
    pg.screenshot(path=f"{SHOTS}/parted_he.png", full_page=True)
    pg.evaluate("window.__sv.setState({ lang: 'en', theme: 'dark' })")
    pg.wait_for_function("document.documentElement.dir !== 'rtl'")
    pg.wait_for_timeout(500)
    # the canvas is drawn again in the dark theme's background
    bg = pg.evaluate("""(() => { const cv = document.querySelector('.pv-canvas'); const d = cv.getContext('2d').getImageData(0, cv.height - 2, 1, 1).data;
      return [d[0], d[1], d[2]]; })()""")
    assert sum(bg) < 3 * 128, bg
    pg.screenshot(path=f"{SHOTS}/parted_dark.png", full_page=True)


def _needle_pair(folder, n=200_000, at=123_457, width=5):
    """Two long runs of one smooth signal, written alike - B has one short spike (a few samples) far into it."""
    t = np.arange(n) * 0.01
    y = np.round(np.sin(t / 37.0) * 10, 4)          # resting on a round 10.0000 at its peaks (the resolution read from it)
    yb = y.copy()
    yb[at:at + width] += 1.0
    for name, v in (("needle_a.csv", y), ("needle_b.csv", yb)):
        with open(os.path.join(folder, name), "w", newline="") as f:
            f.write("time,level,flat\n")
            f.write("\n".join(f"{t[i]:.2f},{v[i]:.4f},{y[i]:.4f}" for i in range(n)))
            f.write("\n")
    return t[at]


def test_the_needle_is_ranked_and_drawn(pg):
    at = _needle_pair(pg.env["data"])
    open_files(pg, "needle_a.csv", "needle_b.csv")
    settled(pg, timeout=60000)
    pg.evaluate("window.__sv.setState({ panel: 'investigate', panelChosen: true, cursor: { ...window.__sv.state().cursor, on: false, dual: false, t1: null, t2: null } })")
    pg.click(".investigate .inv-wc[data-mode='parted']")
    pg.wait_for_selector(".pv-section")
    _answered(pg, timeout=120000)
    assert _names(pg) == ["level"]
    assert abs(float(pg.locator(".pv-row").first.get_attribute("data-t")) - at) < 0.02
    pg.wait_for_function("document.querySelector('.pv-canvas')?.dataset.drawn === '1'")
    # the spike's column (0.05 s of 2000 s - far under a pixel) is drawn in the row's lower part (the tick is on top);
    # the rest of the row stays the background
    got = pg.evaluate("""(at) => {
      const cv = document.querySelector('.pv-canvas'), t0 = +cv.dataset.t0, t1 = +cv.dataset.t1, C = cv.width, H = cv.height;
      const x = Math.min(C - 1, Math.floor((at - t0) / (t1 - t0) * C)), y = H - 2;
      const px = (cx) => [...cv.getContext('2d').getImageData(cx, y, 1, 1).data.slice(0, 3)];
      const near = [x - 1, x, x + 1].filter((c) => c >= 0 && c < C).map(px);
      return { near, far: px(Math.floor(C * 0.1)), far2: px(Math.floor(C * 0.9)) };
    }""", at)
    same = lambda p, q: sum(abs(i - j) for i, j in zip(p, q)) < 6       # noqa: E731
    assert same(got["far"], got["far2"]), got
    assert any(not same(p, got["far"]) for p in got["near"]), got


def test_ctrl_k_finds_it(pg):
    """DS1: no hidden ability - Ctrl+K finds *Where did the two runs part?* by what a user types."""
    open_files(pg, *FILES)
    pg.keyboard.press("Control+k"); pg.fill(".palette-input", "where did the runs part"); pg.keyboard.press("Enter")
    pg.wait_for_selector(".pv-section")
    _answered(pg)
    assert _names(pg) == ORDER


def test_the_example_and_its_guided_line(pg):
    """Help ▸ Examples ▸ two runs, one parameter changed: its line asks which signal parted first (What changed's second
    mode on the two runs), then puts the first on the plots (A, B, A − B)."""
    from test_features import open_example
    open_example(pg, "paramChange")
    pg.wait_for_selector(".demo-guide[data-demo='paramChange'] .demo-next", timeout=30000)
    pg.click(".demo-guide .demo-next")
    pg.wait_for_selector(".pv-section")
    _answered(pg)
    assert _names(pg) == ORDER
    tabs = S(pg, "s.ws.tabs.length")
    pg.click(".demo-guide .demo-next")
    pg.wait_for_function(f"window.__sv.state().ws.tabs.length === {tabs + 1}", timeout=30000)
    assert S(pg, "s.ws.tabs.find(t => t.id === s.ws.activeTab).plots[1].signals[0].sig").startswith("derived/")


def test_the_opened_card_offers_where_they_parted(pg):
    """The sceptical pass: two runs with the same signals get no Join question, and a first opening has no 'since last'
    message - the card after opening named only Compare. It now asks 'where did they part?' beside it."""
    open_files(pg, *FILES, clear=False)
    link = pg.locator(".start-next .start-next2")
    link.wait_for()
    assert link.inner_text() == "where did they part?"
    link.click()
    pg.wait_for_selector(".pv-section")
    _answered(pg)
    assert _names(pg) == ORDER


def test_a_long_first_question_is_said_before_it_starts(pg):
    """IV perf: when every signal of the two runs would take long the first time (by the sizes and a measured rate - the
    files are made to look huge here), the screen says so BEFORE asking and offers the plots' signals first; comparing
    all of them is one click, and the answer is the usual one."""
    open_files(pg, *FILES)
    sig(pg, "pump.flow").click()                                                    # one signal on a plot
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.plots.some(p => p.signals.length))")
    pg.evaluate("window.__sv.setState({ runs: window.__sv.state().runs.map(r => ({ ...r, samples: 500000000 })), panel: 'investigate', "
                "panelChosen: true, cursor: { ...window.__sv.state().cursor, on: false, dual: false, t1: null, t2: null } })")
    pg.wait_for_selector(".investigate .inv-wc[data-mode='parted']")
    pg.click(".investigate .inv-wc")
    pg.wait_for_selector(".pv-section .pv-long")
    text = pg.inner_text(".pv-long")
    assert "min" in text and "500,000,000" in text, text                            # how long, said before it starts
    pg.wait_for_timeout(500)
    assert pg.get_attribute(".pv-section", "data-busy") == "0" and pg.get_attribute(".pv-section", "data-n") == ""   # nothing asked
    plots = pg.locator(".pv-long-plots")
    assert plots.is_enabled() and "(1)" in plots.inner_text()
    plots.click()                                                                   # the plots' signals first: one click
    _answered(pg)
    assert S(pg, "s.parted.settings.scope") == "plots" and pg.locator(".pv-long").count() == 0
    pg.select_option(".pv-scope", "all")                                            # back to all: said again, not asked
    pg.wait_for_selector(".pv-section .pv-long")
    pg.click(".pv-long-all")
    _answered(pg)
    assert pg.locator(".pv-long").count() == 0 and _names(pg) == ORDER


def test_two_recordings_sharing_few_names_are_told_first(pg):
    """Finding 22 (decided): a pump and a vehicle (one name in common) are still compared, but the answer says first
    that they may not be runs of one system."""
    shutil.copy(os.path.join(PAIR, "..", "nav_fault", "ref.csv"), os.path.join(pg.env["data"], "ref.csv"))
    open_files(pg, FILES[0], "ref.csv")
    pg.evaluate("window.__sv.setState({ panel: 'investigate', panelChosen: true, cursor: { ...window.__sv.state().cursor, on: false, dual: false, t1: null, t2: null } })")
    pg.click(".investigate .inv-wc[data-mode='parted']")
    pg.wait_for_selector(".pv-section")
    _answered(pg)
    few = pg.locator(".pv-few")
    assert few.count() == 1 and "share only 1 signal name (A has 9, B has 31)" in few.inner_text()
    assert few.evaluate("(el) => !!(el.compareDocumentPosition(document.querySelector('.pv-look')) & Node.DOCUMENT_POSITION_FOLLOWING)")


def test_the_parts_of_one_recording_are_not_offered_as_two_runs(pg):
    """The sceptical pass (journey 3): a 6-DOF file and a control file of one simulation, joined - the card after
    opening offered "where did they part?", and with no cursors the Investigate button opened *Where two runs parted*
    on the two parts and was refused (no common name). Parts are not runs: neither is offered."""
    for f in ("faults_6dof.csv", "faults_control.csv"):
        shutil.copy(os.path.join(PAIR, "..", "gnc_split", f), os.path.join(pg.env["data"], f))
    open_files(pg, "faults_6dof.csv", "faults_control.csv", clear=False)
    pg.locator(".start-next").wait_for()
    assert pg.locator(".start-next .start-next2").count() == 0
    pg.locator(".toast", has_text="look like they go together").locator("button", has_text="One recording, in parts").click()
    pg.locator("[data-testid=join-go]").click()
    pg.wait_for_function("window.__sv.state().runs.some(r => r.format === 'group')", timeout=30000)
    pg.evaluate("window.__sv.setState({ panel: 'investigate', panelChosen: true, cursor: { ...window.__sv.state().cursor, on: false, dual: false, t1: null, t2: null } })")
    btn = pg.locator(".investigate .inv-wc")
    btn.wait_for()
    assert btn.get_attribute("data-mode") == "" and btn.get_attribute("aria-disabled") == "true"
    assert "open a second run" in btn.get_attribute("title")
    # What changed on one part, compared with the other part: it has none of these signals - said, not a silent column
    roll = S(pg, "s.runs.find(r => r.format === 'group').signals.find(x => x.name === '6dof.att.roll').id")
    pg.evaluate("id => window.__sv.state().commit((ws) => { const t = ws.tabs.find((x) => x.id === ws.activeTab); t.plots[0].signals = [{ sig: id }]; return ws; })", roll)
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 100, t2: 140, active: 1 } })")
    pg.wait_for_function("document.querySelector('.investigate .inv-wc')?.dataset.mode === 'span'")
    pg.click(".investigate .inv-wc")
    pg.wait_for_selector(".wc-section .wc-cmp")
    six = S(pg, "s.runs.find(r => r.name === 'faults_6dof.csv').id")
    ctl = S(pg, "s.runs.find(r => r.name === 'faults_control.csv').id")
    pg.select_option(".wc-rec", six)
    pg.wait_for_selector(".wc-chead", timeout=30000)
    pg.select_option(".wc-cmp", ctl)
    pg.wait_for_selector(".wc-cmp-noshared", timeout=30000)
    assert "has none of these signals" in pg.inner_text(".wc-cmp-noshared")


def test_the_names_not_matched_one_to_one_are_said_as_the_cli_says_them(pg):
    """pairedAs, unitsDiffer and stampsDiffer under *What differs between the runs* - the CLI's lines, the same quiet
    toggle as *only in A / B*; in Hebrew too (right to left, the names left to right)."""
    t = np.round(np.arange(0, 10, 0.1), 6)

    def write(name, cols):
        rows = [",".join(cols)] + [",".join("%.6g" % cols[c][i] for c in cols) for i in range(len(t))]
        with open(os.path.join(pg.env["data"], name), "wb") as f:
            f.write(("\n".join(rows) + "\n").encode("utf-8"))
    write("u_a.csv", {"time": t, "ATT.Roll": np.sin(t), "Speed [km/h]": 3.6 * t, "RMC.date [d]": 0 * t + 9839, "x": np.cos(t)})
    write("u_b.csv", {"time": t, "ATT.Roll [deg]": np.sin(t), "Speed [m/s]": t, "RMC.date [d]": 0 * t + 9635,
                      "x": np.cos(t) + 2.0 * (t >= 5)})
    open_files(pg, "u_a.csv", "u_b.csv")
    pg.evaluate("window.__sv.setState({ panel: 'investigate', panelChosen: true, cursor: { ...window.__sv.state().cursor, on: false, dual: false, t1: null, t2: null } })")
    pg.click(".investigate .inv-wc[data-mode='parted']")
    pg.wait_for_selector(".pv-section")
    _answered(pg)
    only = pg.inner_text(".pv-inputs .pv-only")
    assert "paired apart from a unit or separator in the name: 1" in only and "not compared, their units differ: 1" in only, only
    assert "RMC.date [d] 9839 / 9635" in re.sub("[\u2066-\u2069]", "", pg.inner_text(".pv-inputs .pv-stamps"))
    pg.click(".pv-only-toggle")
    assert pg.inner_text(".pv-only-list .pv-paired").endswith("ATT.Roll = ATT.Roll [deg]")
    assert pg.inner_text(".pv-only-list .pv-units").endswith("Speed [km/h] / Speed [m/s]")
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    pg.wait_for_function("/[\\u0590-\\u05FF]/.test(document.querySelector('.pv-inputs .pv-only')?.innerText || '')")
    assert "הותאמו למרות יחידה או מפריד בשם: 1" in pg.inner_text(".pv-inputs .pv-only")
    assert pg.evaluate("getComputedStyle(document.querySelector('.pv-only-list .pv-paired')).direction") == "rtl"
    assert pg.evaluate("getComputedStyle(document.querySelector('.pv-only-list .pv-paired bdi')).direction") == "ltr"
    os.makedirs(SHOTS, exist_ok=True)
    pg.locator(".pv-inputs").screenshot(path=f"{SHOTS}/parted_names_he.png")
