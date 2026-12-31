"""The story of Where they parted: two runs, and where they stopped being alike - which signal first, what differs in their inputs, the
account of what happened in order, over which stretch and against which reference; plots, notes and Undo. On the example pairs
(examples/param_change: one pump model, only the motor's kt changed; examples/nav_fault: in one run things go wrong step by step), a needle
and planted events.

    python -m pytest tests/e2e/test_story_where_parted.py -q            (how a story is built: stories.py)
"""
import os
import shutil
import sys

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from stories import env, pg, story  # noqa: E402,F401
from test_features import ROOT, S, ask, clear_everything, open_example, open_files, sig  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "backend", "tests"))
from test_planted_events import runs  # noqa: E402

EX = os.path.join(ROOT, "examples")
PUMPS = ("pump_kt050.csv", "pump_kt055.csv")
ORDER = ["motor.torque [N*m]", "shaft.speed [rad/s]", "pump.flow [l/min]", "line.pressure [bar]", "tank.level [m]"]
ANSWERED = """(() => { const s = document.querySelector('.pv-section');
  return s && s.dataset.busy === '0' && s.dataset.n !== '' && window.__sv.state().busy === 0; })()"""
DRAWN = "document.querySelector('.pv-canvas')?.dataset.drawn === '1'"


def _answered(pg, timeout=60000):                                              # noqa: F811
    """The answer is in for the settings on screen: nothing asked, nothing loading, a count shown."""
    pg.wait_for_function(ANSWERED, timeout=timeout)


def _parted(pg, *files):                                                       # noqa: F811
    """Two files open and asked where they parted, by the one button, without cursors."""
    open_files(pg, *files)
    pg.evaluate("window.__sv.setState({ panel: 'investigate', panelChosen: true, cursor: { ...window.__sv.state().cursor, on: false, dual: false, t1: null, t2: null } })")
    pg.click(".investigate .inv-wc[data-mode='parted']")
    pg.wait_for_selector(".pv-section")
    _answered(pg, timeout=120000)


def write(folder, name, cols):
    rows = [",".join(cols)] + [",".join("%.6g" % v for v in r) for r in zip(*cols.values())]
    with open(os.path.join(folder, name), "wb") as f:
        f.write(("\n".join(rows) + "\n").encode("utf-8"))


def needle_pair(folder, n=200_000, at=123_457, width=5):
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


def test_where_two_runs_parted(story):                                         # noqa: F811
    pg = story.pg                                                              # noqa: F811
    data = pg.env["data"]
    for sub, f in (("nav_fault", "ref.csv"), ("nav_fault", "fault.csv"), ("gnc_split", "faults_6dof.csv"), ("gnc_split", "faults_control.csv"), *(("param_change", p) for p in PUMPS)):
        shutil.copy(os.path.join(EX, sub, f), data)
    shutil.copy(os.path.join(data, PUMPS[0]), os.path.join(data, "pump_copy.csv"))

    names = lambda: [x.strip() for x in pg.locator(".pv-row .pv-name").all_inner_texts()]         # noqa: E731
    kinds = lambda: pg.locator(".pv-story .pv-line-ev").evaluate_all("els => els.map((e) => e.dataset.kind)")       # noqa: E731
    lines = lambda: [plain(x) for x in pg.locator(".pv-story .pv-ev-text").all_inner_texts()]     # noqa: E731
    says = lambda js: (pg.wait_for_function(f"window.__sv.state().parted.settings.{js}"), _answered(pg, 120000))      # noqa: E731
    tabs = lambda n: pg.wait_for_function(f"window.__sv.state().ws.tabs.length === {n}", timeout=60000)               # noqa: E731
    cursors = lambda js: pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, %s, active: 1 } })" % js)     # noqa: E731
    active = "s.ws.tabs.find(t => t.id === s.ws.activeTab).plots"

    # ------------------------------------------------------------ the pump, one parameter changed
    story.opens("the pumps", lambda: _parted(pg, *PUMPS), ready=ANSWERED)

    @story.check("they part in the model's order, with no cursors; the changed input above it")
    def _():
        a, b = S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => r.id)")
        assert S(pg, "s.parted.settings.a") == [a] and S(pg, "s.parted.settings.b") == [b]      # A the first, B the second
        assert S(pg, "s.parted.settings.range") == "whole" and S(pg, "s.cursor.on") is False
        assert names() == ORDER                                                        # torque first
        assert pg.locator(".pv-row").first.get_attribute("data-t") == "3"
        row = pg.locator(".pv-const tr[data-name='param.kt [N*m/A]']")
        assert row.count() == 1 and "0.05" in row.inner_text() and "0.055" in row.inner_text()
        assert pg.locator(".pv-inputs").evaluate("(el) => !!(el.compareDocumentPosition(document.querySelector('.pv-rank')) & Node.DOCUMENT_POSITION_FOLLOWING)")
        assert "candidate, not a cause" in pg.inner_text(".pv-caveat")
        assert pg.locator(".pv-same summary").inner_text().startswith("The same (2)")
        assert any("Where" in j and "parted" in j for j in S(pg, "s.journal.map(j => j.text)"))
        story.shot("parted")

    @story.check("a row says when, against which noise and whom it follows; a tie holds its rows' times")
    def _():
        speed = pg.locator(".pv-row[data-name='shaft.speed [rad/s]']")
        assert "between" in speed.locator(".pv-when").inner_text() and "its noise" in speed.locator(".pv-from").inner_text()
        follows = plain(speed.locator(".pv-follows").inner_text())
        assert "follows motor.torque [N*m] (same shape" in follows and "behind" in follows               # a shape's lag, not a gap
        assert "precision" in pg.locator(".pv-row").first.locator(".pv-from").inner_text()
        assert pg.locator(".pv-tie").count() >= 1
        assert pg.locator(".pv-tie").first.inner_text().startswith("Together, 2.46 – 4.22 s")

    @story.check("the heat map: a row for each signal in the ranking's order, a column for each pixel")
    def _():
        pg.wait_for_function(DRAWN)
        cv = pg.locator(".pv-canvas")
        assert cv.get_attribute("data-names").split("|") == ORDER
        assert int(cv.get_attribute("data-cols")) == pg.evaluate("Math.round(document.querySelector('.pv-canvas').getBoundingClientRect().width * devicePixelRatio)")

    @story.check("the account of so small a change is short")
    def _():
        k = kinds()
        assert len(k) == 2 and "cascade" not in k, k

    @story.check("between the cursors: what was apart already is said, never that the runs are the same")
    def _():
        cursors("on: true, dual: true, t1: 10, t2: 30")
        pg.select_option(".pv-range", "span")
        says("t0 === 10")
        assert pg.locator(".pv-row").count() == 0
        assert [x.get_attribute("data-name") for x in pg.locator(".pv-already li").all()] == ORDER
        head = pg.inner_text(".pv-look")
        assert "same" not in head and "Nothing new parted: 5 signals were already apart at the start." in head
        cursors("on: false, dual: false, t1: null, t2: null")                           # nobody marked a moment: the first cursor of a span is none
        pg.select_option(".pv-range", "event")
        pg.wait_for_selector(".pv-why")

    @story.check("up to a marked moment: none marked, by the cursor, by a press on the heat map")
    def _():
        pg.select_option(".pv-range", "event")
        pg.wait_for_selector(".pv-why")                                                # no stale count, no heat map to press
        assert "type it, or place cursor 1" in pg.inner_text(".pv-why") and "heat map" not in pg.inner_text(".pv-section")
        assert pg.locator(".pv-count").count() == 0
        cursors("on: true, dual: false, t1: 5, t2: null")
        pg.click(".pv-event-cursor")
        says("event === 5")
        assert names() == ORDER[:3]                                                    # three had parted by then
        assert "at the moment" in pg.locator(".pv-row").first.locator(".pv-size").inner_text()
        box = pg.locator(".pv-canvas").bounding_box()
        pg.locator(".pv-canvas").click(position={"x": box["width"] * 0.5, "y": 3})     # the middle of 0..5 s (scrolled to)
        pg.wait_for_function("Math.abs(window.__sv.state().parted.settings.event - 2.5) < 0.1")
        _answered(pg)
        assert names() == []                                                           # nothing had parted by 2.5 s

    @story.check("up to a marked moment with cursor 1 in place: that moment, at once")
    def _():
        cursors("on: true, dual: false, t1: 5, t2: null")
        pg.select_option(".pv-range", "event")
        says("event === 5")
        assert names() == ORDER[:3]

    @story.check("Swap: a file keeps its letter, the same facts are said, the inputs stand under their headers")
    def _():
        texts = lambda: [plain(x) for x in [pg.inner_text(".pv-story-hint")] + pg.locator(".pv-story .pv-ev-text").all_inner_texts() + pg.locator(".pv-look-line").all_inner_texts()]     # noqa: E731
        before = texts()
        pg.click(".pv-swap")
        says("reference === 'B'")
        after = texts()
        assert after[0] == before[0] == "A is the reference - an order of events, never a cause"
        assert "motor.torque steps to 1.1 in B, where A steps to 1 - the first parting" in before
        assert "motor.torque steps to 1 in A, where B steps to 1.1 - the first parting" in after
        assert [x for x in after if "shaft.speed parted" in x] == [x for x in before if "shaft.speed parted" in x]
        assert pg.locator(".pv-row").first.locator(".pv-size").inner_text().startswith("↑ B above A")   # the same fact as "A below B"
        assert pg.inner_text(".pv-table thead").count("B − A") == 1                             # its difference, by the tags
        chosen = lambda c: pg.locator(c).evaluate("e => e.options[e.selectedIndex].text")       # noqa: E731
        assert chosen(".pv-ref") == chosen(".pv-b") and "pump_kt050" in chosen(".pv-ref")       # the same file, the same words
        assert pg.inner_text(".pv-field:has(.pv-ref) > span") == "The reference run"
        head = pg.locator(".pv-const th").nth(1).bounding_box()
        cell = pg.locator(".pv-const tbody td").nth(1).bounding_box()
        assert abs((head["x"] + head["width"]) - (cell["x"] + cell["width"])) < 2  # a value ends where its header ends

    @story.check("small differences ignored: the count follows, and back")
    def _():
        n = lambda: pg.get_attribute(".pv-count", "data-n")                            # noqa: E731
        assert n() == "5"
        pg.fill(".pv-floor", "10")                                             # under 10 % of the range
        says("floor === 0.1")
        assert n() == "2"
        assert "your setting" in pg.locator(".pv-row").first.locator(".pv-from").inner_text()
        pg.fill(".pv-floor", "")
        says("floor === 0")
        assert n() == "5"

    @story.check("a row plots A, B and their difference around the parting, one Undo takes it away; the first N")
    def _():
        n = S(pg, "s.ws.tabs.length")
        pg.locator(".pv-row .pv-name").first.click()
        tabs(n + 1)
        a, b = S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => r.id)")
        plots = S(pg, f"{active}.map(p => p.signals.map(x => x.sig))")
        assert plots[0] == [f"{a}/motor.torque [N*m]", f"{b}/motor.torque [N*m]"]
        assert len(plots[1]) == 1 and plots[1][0].startswith("derived/")
        assert S(pg, "s.cursor.on") and S(pg, "s.cursor.t1") == 3                 # a cursor on the parting
        lo, hi = S(pg, "Object.values(s.ranges).slice(-1)[0]")
        assert lo < 3 < hi and hi - lo < 10                                    # zoomed around it
        assert pg.locator(".side.investigate .pv-section").count() == 1          # the answer beside the plots
        pg.locator(".plot").first.click()
        pg.keyboard.press("Control+z")
        tabs(n)
        pg.click(".pv-plot-top")
        tabs(n + 1)
        assert S(pg, f"{active}.length") == 5

    @story.check("kept as a case: opened again after the other mode")
    def _():
        cursors("on: true, dual: true, t1: 10, t2: 12")
        pg.click(".wc-mode-span")                                              # the other mode, chosen inside
        pg.wait_for_function("window.__sv.state().whatChanged && window.__sv.state().parted === null")
        pg.click(".cs-row[data-kind='divergence'] .cs-name")
        pg.wait_for_function("window.__sv.state().parted !== null && window.__sv.state().whatChanged === null")
        _answered(pg)
        assert names() == ORDER

    @story.check("Hebrew: the table turns, time does not; dark: the heat map is drawn on the dark ground")
    def _():
        pg.evaluate("window.__sv.setState({ lang: 'he' })")
        pg.wait_for_function("document.documentElement.dir === 'rtl' && /[\\u0590-\\u05FF]/.test(document.querySelector('.pv-caveat')?.innerText || '')")      # (Hebrew: its own chunk)
        _answered(pg)
        pg.wait_for_function(DRAWN)
        direction = lambda c: pg.evaluate("c => getComputedStyle(document.querySelector(c)).direction", c)       # noqa: E731
        assert direction(".pv-heat") == "ltr" and direction(".pv-table") == "rtl"
        assert "מועמד" in pg.inner_text(".pv-caveat")
        story.shot("parted_he")
        pg.evaluate("window.__sv.setState({ lang: 'en', theme: 'dark' })")
        pg.wait_for_function("document.documentElement.dir !== 'rtl'")
        pg.wait_for_function("""(() => { const cv = document.querySelector('.pv-canvas'); const d = cv.getContext('2d').getImageData(0, cv.height - 2, 1, 1).data;
          return d[3] > 0 && d[0] + d[1] + d[2] < 3 * 128; })()""", timeout=5000)
        story.shot("parted_dark")

    @story.check("Ctrl+K finds it by what a person types")
    def _():
        pg.evaluate("window.__sv.setState({ parted: null, panel: 'data' })")
        pg.wait_for_selector(".pv-section", state="detached")
        pg.keyboard.press("Control+k"); pg.fill(".palette-input", "where did the runs part"); pg.keyboard.press("Enter")
        pg.wait_for_selector(".pv-section")
        _answered(pg)
        assert names() == ORDER

    @story.check("a question that will take long is said before it is asked")
    def _():
        pg.evaluate("window.__sv.setState({ parted: null, panel: 'data' })")
        sig(pg, "pump.flow").click()                                                    # one signal on a plot
        pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.plots.some(p => p.signals.length))")
        pg.evaluate("""window.__sv.setState({ runs: window.__sv.state().runs.map(r => ({ ...r, samples: 500000000 })), panel: 'investigate', panelChosen: true,
            cursor: { ...window.__sv.state().cursor, on: false, dual: false, t1: null, t2: null } })""")
        pg.click(".investigate .inv-wc[data-mode='parted']")
        pg.wait_for_selector(".pv-section .pv-long")
        text = pg.inner_text(".pv-long")
        assert "min" in text and "500,000,000" in text, text
        pg.wait_for_timeout(500)
        assert pg.get_attribute(".pv-section", "data-busy") == "0" and pg.get_attribute(".pv-section", "data-n") == ""   # nothing asked
        plots = pg.locator(".pv-long-plots")
        assert plots.is_enabled() and "(1)" in plots.inner_text()
        plots.click()                                                                   # the plots' signals first: one press
        _answered(pg)
        assert S(pg, "s.parted.settings.scope") == "plots" and pg.locator(".pv-long").count() == 0
        pg.select_option(".pv-scope", "all")                                            # back to all: said again, not asked
        pg.wait_for_selector(".pv-section .pv-long")
        pg.click(".pv-long-all")
        _answered(pg)
        assert pg.locator(".pv-long").count() == 0 and names() == ORDER

    # ------------------------------------------------------------ how one gets there from two files just opened
    story.opens("two runs just opened", lambda: open_files(pg, *PUMPS, clear=False), ready="document.querySelector('.start-next .start-next2')")

    @story.check("the card after opening asks where they parted")
    def _():
        link = pg.locator(".start-next .start-next2")
        assert link.inner_text() == "where did they part?"
        link.click()
        pg.wait_for_selector(".pv-section")
        _answered(pg)
        assert names() == ORDER

    @story.check("a pair opened again together gives one message, not one for each file")
    def _():
        same = "the last file with the same signals"
        pg.wait_for_function("fetch('/api/runs/' + window.__sv.state().runs[0].id + '/history').then(r => r.ok)")
        clear_everything(pg)
        open_files(pg, *PUMPS, clear=False)
        ask(pg)                                                                 # "since the last one" is asked for
        pg.locator(".toast", has_text=same).first.wait_for(timeout=20000)
        pg.wait_for_timeout(1500)                                               # the second file's answer would be in by now
        assert S(pg, f"s.toasts.filter(t => (t.text || '').includes('{same}')).length") == 1

    @story.check("a file like the last one: the message offers Compare, and Compare leads to where they parted")
    def _():
        clear_everything(pg)
        open_files(pg, PUMPS[0])
        pg.wait_for_function("fetch('/api/runs/' + window.__sv.state().runs[0].id + '/history').then(r => r.ok)")
        pg.evaluate("window.__sv.setState({ toasts: [] })")
        open_files(pg, PUMPS[1], clear=False)
        ask(pg)
        toast = pg.locator(".toast", has_text=f"{PUMPS[1]} against").filter(has_text="the last file with the same signals")     # (asking brings the first file's too)
        toast.wait_for(timeout=20000)
        assert toast.locator("button", has_text="Where they parted").count() == 0        # US-1: one button
        toast.locator("button", has_text="Compare").click()
        pg.locator(".cmp-panel .cmp-parted-link").click()
        pg.wait_for_selector(".pv-section")
        _answered(pg)
        got = S(pg, "[...s.parted.settings.a, ...s.parted.settings.b].map(id => s.runs.find(r => r.id === id).name)")
        assert set(PUMPS) <= set(got), got

    # ------------------------------------------------------------ a run where things go wrong step by step
    story.opens("a flight that went wrong", lambda: _parted(pg, "ref.csv", "fault.csv"), ready=ANSWERED)

    @story.check("where to look first, then the account in time order")
    def _():
        look = pg.locator(".pv-look .pv-look-line").all_inner_texts()
        assert len(look) == 2 and "came first" in look[0] and "The first thing B did that A never did" in look[1]
        order = pg.evaluate("""[...document.querySelectorAll('.pv-look, .pv-inputs, .pv-story, .pv-heat, .pv-rank')].map(e => e.className.split(' ').find(c => c.startsWith('pv-') && c !== 'pv-answer'))""")
        assert order == ["pv-look", "pv-inputs", "pv-story", "pv-heat", "pv-rank"], order
        k, texts = kinds(), lines()
        assert k[0] == "parted"
        seq = ["relation", "state", "singular", "limit", "cascade", "ends"]
        assert [x for x in seq if x in k] == seq and [k.index(x) for x in seq] == sorted(k.index(x) for x in seq), k
        assert " in B from here, where A has " in texts[k.index("state")]           # both values
        assert "the angles are singular" in texts[k.index("singular")]
        assert texts[-1].startswith("B ends here")
        assert pg.locator(".pv-story .pv-left").count() == 1                       # what the cascade's partings hold
        story.shot("nav_fault")

    @story.check("the full story on demand; its lines are ticks on the heat map")
    def _():
        brief = len(kinds())
        count = lambda js: pg.wait_for_function(f"document.querySelectorAll('.pv-story .pv-line-ev').length {js}")       # noqa: E731
        pg.click(".pv-all")
        count(f"> {brief}")
        assert pg.locator(".pv-story .pv-line-ev.full").count() > 0
        pg.click(".pv-all")
        count(f"=== {brief}")
        assert pg.locator(".pv-evtick").count() == brief
        pg.locator(".pv-line-ev").nth(1).hover()
        assert pg.locator(".pv-evtick.hot").count() == 1

    @story.check("the ranking's notes: an artefact of the angles, what came after the cascade, an angle with no plot")
    def _():
        assert pg.locator(".pv-row .pv-note", has_text="artefact of the angles").count() >= 1
        assert pg.locator(".pv-row .pv-note", has_text="after the cascade").count() >= 1
        assert pg.locator(".pv-row .pv-pseudo").count() == 1
        assert "between" in pg.locator(".pv-row[data-name='air.speed [m/s]'] .pv-when").inner_text()
        assert pg.locator(".pv-row .pv-thr").count() > 0

    @story.check("a line of the account opens its signals at its time: as many plots as fit, all by one press")
    def _():
        pg.set_viewport_size({"width": 1280, "height": 720})                  # a laptop: the plots must stay readable
        n = S(pg, "s.ws.tabs.length")
        line = pg.locator(".pv-line-ev[data-kind='relation']")
        t = float(line.get_attribute("data-t"))
        line.locator(".pv-ev").click()
        tabs(n + 1)
        assert abs(S(pg, "s.cursor.t1") - t) < 1e-9 and S(pg, "s.cursor.on")
        plots = S(pg, f"{active}.map(p => p.signals.map(x => x.sig.split('/').slice(1).join('/')))")
        # a relation's pair in ONE plot (the two that stopped tracking each other, A and B of each), and no "Coloured by
        # recording" notice for plots the app built whole
        assert ["nav.q [deg/s]", "nav.q [deg/s]", "true.q [deg/s]", "true.q [deg/s]"] in plots
        fit = max(2, (720 - 300) // 140)
        assert len(plots) <= fit
        more = pg.locator(".toast", has_text="plots shown")
        more.wait_for()
        assert S(pg, "s.toasts.filter(t => (t.text || '').startsWith('Coloured by')).length") == 0
        more.locator("button", has_text="Show all").click()
        tabs(n + 2)
        assert S(pg, f"{active}.length") > fit
        for left in (n + 1, n):
            pg.locator(".plot").first.click()
            pg.keyboard.press("Control+z")
            tabs(left)

    @story.check("the other run as the reference; Swap keeps the same run the reference")
    def _():
        pg.select_option(".pv-ref", "B")
        says("reference === 'B'")
        assert "B is the reference" in pg.inner_text(".pv-story-hint")
        assert any("A ends here" in x or "did that B never did" in x for x in lines() + pg.locator(".pv-look-line").all_inner_texts())
        pg.click(".pv-swap")
        says("reference === 'A'")
        a = S(pg, "s.parted.settings.a[0]")
        assert S(pg, f"s.runs.find(r => r.id === '{a}').name") == "fault.csv"

    @story.check("the account in Hebrew: right to left, names and numbers kept whole")
    def _():
        pg.evaluate("window.__sv.setState({ lang: 'he' })")
        pg.wait_for_function("document.documentElement.dir === 'rtl' && /[\\u0590-\\u05FF]/.test(document.querySelector('.pv-story h4')?.innerText || '')")
        _answered(pg, timeout=120000)
        assert pg.evaluate("getComputedStyle(document.querySelector('.pv-story-list')).direction") == "rtl"
        assert pg.evaluate("getComputedStyle(document.querySelector('.pv-heat')).direction") == "ltr"
        text = pg.locator(".pv-story .pv-ev-text").first.inner_text()
        assert "\u2068" in text or "\u2066" in text
        story.shot("nav_fault_he")

    # ------------------------------------------------------------ pairs of another kind
    story.opens("two copies of one run", lambda: _parted(pg, PUMPS[0], "pump_copy.csv"), ready=ANSWERED)

    @story.check("nothing parted: it says so, with no account")
    def _():
        assert pg.locator(".pv-story").count() == 0
        assert pg.get_attribute(".pv-look", "data-same") == "1" and "No signal left its own noise." in pg.inner_text(".pv-look")

    at = needle_pair(data)
    story.opens("one short spike in a long run", lambda: _parted(pg, "needle_a.csv", "needle_b.csv"), ready=ANSWERED)

    @story.check("the needle is ranked and drawn")
    def _():
        assert names() == ["level"]
        assert abs(float(pg.locator(".pv-row").first.get_attribute("data-t")) - at) < 0.02
        pg.wait_for_function(DRAWN)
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

    def planted():
        for name, df in (("runA.csv", runs(1, 0, 1)), ("runB.csv", runs(2, 1, 1))):
            df.to_csv(os.path.join(data, name), index=False)
        _parted(pg, "runA.csv", "runB.csv")
    story.opens("planted partings", planted, ready=ANSWERED)

    @story.check("the order told in words, each parting a bar on one axis, a slow one said to be vague")
    def _():
        text = plain(pg.locator(".pv-section").inner_text())
        assert pg.get_attribute(".pv-section", "data-n") == "3"
        assert "cause came first" in text and "slow is known only to between 12 and 28 s: it may have been earlier" in text and "Followed by effect" in text
        assert pg.locator(".pv-tie").count() == 0
        bar = lambda n: [float(pg.locator(f".pv-row[data-name='{n}'] .pv-lane").get_attribute(k)) for k in ("data-from", "data-to")]       # noqa: E731
        assert bar("cause")[1] < bar("effect")[0]                       # two bars apart: their order is known
        assert bar("slow") == [0, 100] and pg.locator(".pv-row[data-name='slow'] .pv-lane.vague").count() == 1

    story.opens("a pump and a vehicle", lambda: _parted(pg, PUMPS[0], "ref.csv"), ready=ANSWERED)

    @story.check("few names in common: said first, before any answer")
    def _():
        few = pg.locator(".pv-few")
        assert few.count() == 1 and "share only 1 signal name (A has 9, B has 31)" in few.inner_text()
        assert few.evaluate("(el) => !!(el.compareDocumentPosition(document.querySelector('.pv-look')) & Node.DOCUMENT_POSITION_FOLLOWING)")

    def unlike():
        t = np.round(np.arange(0, 10, 0.1), 6)
        write(data, "u_a.csv", {"time": t, "ATT.Roll": np.sin(t), "Speed [km/h]": 3.6 * t, "RMC.date [d]": 0 * t + 9839, "x": np.cos(t)})
        write(data, "u_b.csv", {"time": t, "ATT.Roll [deg]": np.sin(t), "Speed [m/s]": t, "RMC.date [d]": 0 * t + 9635, "x": np.cos(t) + 2.0 * (t >= 5)})
        _parted(pg, "u_a.csv", "u_b.csv")
    story.opens("names written otherwise", unlike, ready=ANSWERED)

    @story.check("what was paired and what was not is said as the command line says it, in Hebrew too")
    def _():
        only = pg.inner_text(".pv-inputs .pv-only")
        assert "paired apart from a unit or separator in the name: 1" in only and "not compared, their units differ: 1" in only, only
        assert "RMC.date [d] 9839 / 9635" in plain(pg.inner_text(".pv-inputs .pv-stamps"))
        pg.click(".pv-only-toggle")
        assert pg.inner_text(".pv-only-list .pv-paired").endswith("ATT.Roll = ATT.Roll [deg]")
        assert pg.inner_text(".pv-only-list .pv-units").endswith("Speed [km/h] / Speed [m/s]")
        pg.evaluate("window.__sv.setState({ lang: 'he' })")
        pg.wait_for_function("/[\\u0590-\\u05FF]/.test(document.querySelector('.pv-inputs .pv-only')?.innerText || '')")
        assert "הותאמו למרות יחידה או מפריד בשם: 1" in pg.inner_text(".pv-inputs .pv-only")
        assert pg.evaluate("getComputedStyle(document.querySelector('.pv-only-list .pv-paired')).direction") == "rtl"
        assert pg.evaluate("getComputedStyle(document.querySelector('.pv-only-list .pv-paired bdi')).direction") == "ltr"

    # ------------------------------------------------------------ the parts of one recording are not two runs
    story.opens("two files of one simulation", lambda: open_files(pg, "faults_6dof.csv", "faults_control.csv", clear=False), ready="document.querySelector('.start-next')")

    @story.check("the parts of one recording are not offered as two runs, joined or not")
    def _():
        assert pg.locator(".start-next .start-next2").count() == 0

    def join():
        pg.locator(".toast", has_text="look like they go together").locator("button", has_text="One recording, in parts").click()
        pg.locator("[data-testid=join-go]").click()
        pg.wait_for_function("window.__sv.state().runs.some(r => r.format === 'group')", timeout=30000)
        pg.evaluate("window.__sv.setState({ panel: 'investigate', panelChosen: true, cursor: { ...window.__sv.state().cursor, on: false, dual: false, t1: null, t2: null } })")
        pg.wait_for_selector(".investigate .inv-wc")
    story.opens("joined", lambda: (open_files(pg, "faults_6dof.csv", "faults_control.csv", clear=False), join()))

    @story.check("the button asks for a second run; one part compared with the other says it has none of the signals")
    def _():
        btn = pg.locator(".investigate .inv-wc")
        assert btn.get_attribute("data-mode") == "" and btn.get_attribute("aria-disabled") == "true"
        assert "open a second run" in btn.get_attribute("title")
        roll = S(pg, "s.runs.find(r => r.format === 'group').signals.find(x => x.name === '6dof.att.roll').id")
        pg.evaluate("id => window.__sv.state().commit((ws) => { const t = ws.tabs.find((x) => x.id === ws.activeTab); t.plots[0].signals = [{ sig: id }]; return ws; })", roll)
        cursors("on: true, dual: true, t1: 100, t2: 140")
        pg.wait_for_function("document.querySelector('.investigate .inv-wc')?.dataset.mode === 'span'")
        btn.click()
        pg.wait_for_selector(".wc-section .wc-cmp")
        pg.select_option(".wc-rec", S(pg, "s.runs.find(r => r.name === 'faults_6dof.csv').id"))
        pg.wait_for_selector(".wc-chead", timeout=30000)
        pg.select_option(".wc-cmp", S(pg, "s.runs.find(r => r.name === 'faults_control.csv').id"))
        pg.wait_for_selector(".wc-cmp-noshared", timeout=30000)
        assert "has none of these signals" in pg.inner_text(".wc-cmp-noshared")

    # ------------------------------------------------------------ the examples and their guided line
    def example(ex):
        open_example(pg, ex)
        pg.wait_for_selector(f".demo-guide[data-demo='{ex}'] .demo-next", timeout=30000)

    def guided():
        pg.click(".demo-guide .demo-next")
        pg.wait_for_selector(".pv-section")
        _answered(pg, timeout=120000)
        n = S(pg, "s.ws.tabs.length")
        got = names(), len(kinds())
        pg.click(".demo-guide .demo-next")
        tabs(n + 1)
        return got
    story.opens("the example of the pumps", lambda: example("paramChange"))

    @story.check("its line asks which parted first, then plots the first and the difference")
    def _():
        assert guided()[0] == ORDER
        assert S(pg, f"{active}[1].signals[0].sig").startswith("derived/")

    story.opens("the example that went wrong", lambda: example("navFault"))

    @story.check("its line opens the account, then plots the first thing B did that A never did")
    def _():
        assert guided()[1] > 2                                                  # the account was there
        assert S(pg, "s.parted.settings.reference || 'A'") == "A"
        assert S(pg, "s.runs.find(r => r.id === s.parted.settings.a[0]).name") == "ref.csv"
        assert S(pg, "s.cursor.on") and abs(S(pg, "s.cursor.t1") - 8.02) < 0.01
