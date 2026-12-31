"""The story of What changed: a stretch between two cursors, and what every signal did there - in which order, how likely together, against
another run, in the joined files of one flight; kept, taken out, plotted, put in the report. On examples/investigate (a known answer: a gust,
then motor 3 lags, then the roll) and on planted events (backend/tests/test_planted_events.py).

    python -m pytest tests/e2e/test_story_what_changed.py -q            (how a story is built: stories.py)
"""
import csv
import os
import shutil
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from conditions_common import _new  # noqa: E402
from conftest import plain  # noqa: E402
from stories import env, pg, story  # noqa: E402,F401
from test_features import ROOT, S, ask as ask_checks, open_files, set_layout, span_action, toast_text  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "backend", "tests"))
from test_planted_events import planted  # noqa: E402

DEMO = os.path.join(ROOT, "examples", "investigate")
ASKS = ("/api/firstchange", "/api/condition/suggest")                          # what the section asks the server
COUNTED = "document.querySelector('.wc-section .wc-chead') && window.__sv.state().busy === 0"


def cursors(pg, t1, t2):                                                       # noqa: F811
    pg.evaluate("([t1, t2]) => window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1, t2, active: 1 } })", [t1, t2])


def split_flight(folder):
    """heavy_payload as one flight in two files of one folder: the attitude and the motors (the same clock)."""
    with open(os.path.join(DEMO, "heavy_payload.csv"), newline="") as f:
        rows = list(csv.reader(f))
    parts = {"flight7_att.csv": ["Time", "Mode", "Alt", "DesRoll", "Roll", "Pitch"],
             "flight7_motors.csv": ["Time", "Motor1", "Motor2", "Motor3", "Motor4", "Vibe_Z", "Wind", "Battery_V", "Payload_kg"]}
    for name, cols in parts.items():
        idx = [rows[0].index(c) for c in cols]
        with open(os.path.join(folder, name), "w", newline="") as f:
            csv.writer(f).writerows([[r[i] for i in idx] for r in rows])


def test_what_changed_between_the_cursors(story):                              # noqa: F811
    pg = story.pg                                                              # noqa: F811
    data = pg.env["data"]
    for f in ("heavy_payload.csv", "light_payload.csv"):
        shutil.copy(os.path.join(DEMO, f), data)

    def rolls(n=1):
        """Roll (not DesRoll) of the first n files, by a press in the list, on the first plot."""
        for i in range(n):
            pg.locator(".sig").filter(has=pg.get_by_text("Roll", exact=True)).nth(i).click()
            pg.wait_for_function(f"window.__sv.state().ws.tabs[0].plots[0].signals.length === {i + 1}")

    def ask(t1=38.46, t2=39.24):
        cursors(pg, t1, t2)
        span_action(pg, "What changed?")
        pg.wait_for_selector(".wc-section")

    def all_open():
        """Q130: only the likeliest cluster is open: by time, and all open, the rows are the time-ordered list."""
        pg.select_option(".wc-order", "time")
        pg.wait_for_selector(".wc-chead")
        for _i in range(60):
            closed = pg.locator(".wc-chead[aria-expanded='false'], .wc-ptoggle[aria-expanded='false']")
            if not closed.count():
                break
            closed.first.click()
        pg.wait_for_selector(".wc-row")

    def close():
        pg.locator(".wc-head .wc-close").click()
        pg.wait_for_function("window.__sv.state().whatChanged === null")
    names = lambda: [n.strip() for n in pg.locator(".wc-row .wc-name").all_inner_texts()]          # noqa: E731
    named = lambda n: pg.locator(".wc-row").filter(has=pg.locator(".wc-name", has_text=n)).first   # noqa: E731
    marks = lambda: len(S(pg, "Object.keys(s.changeMarks || {})"))                                 # noqa: E731
    run = lambda n: S(pg, f"s.runs.find(r => r.name === '{n}').id")                                # noqa: E731

    # ------------------------------------------------------------ one recording, asked around its first roll error
    def around():
        open_files(pg, "heavy_payload.csv")
        rolls()
        ask()
    story.opens("around the error", around, ready=COUNTED)

    @story.check("the order the example was built with, never a cause; the lines go when it is closed")
    def _():
        all_open()
        got = names()
        assert got[0] == "Wind" and got[1] == "Vibe_Z"
        assert got.index("Motor3") < got.index("Roll")
        assert "not proof of cause" in pg.inner_text(".wc-how summary")                  # the caveat stays in sight (review: notes folded)
        pg.click(".wc-how summary")
        assert "not proof of cause" in pg.inner_text(".wc-warn")
        assert marks() >= 4                                                              # the dashed lines
        pg.locator(".wc-head .iconbtn").click()
        pg.wait_for_function("window.__sv.state().changeMarks === null")

    @story.check("how much the roll lags motor 3, and the two shown aligned")
    def _():
        all_open()
        for n in ("Motor3", "Roll"):
            pg.locator(".wc-row", has_text=n).first.locator("input[type=checkbox]").check()
        pg.click(".wc-lag")
        pg.wait_for_selector(".wc-lag-out p")
        text = pg.inner_text(".wc-lag-out p")
        assert "follows Motor3 by" in text
        assert 80 <= float(text.split("by ")[1].split(" ms")[0]) <= 180
        pg.click(".wc-align")
        pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.some(x => x.sig.endsWith('/Roll') && x.tOffset < 0)")
        assert S(pg, "s.ws.tabs[0].plots[0].signals.some(x => x.sig.endsWith('/Motor3'))")

    @story.check("the counts add up, and the first change has its time")
    def _():
        assert pg.inner_text(".wc-head h3").startswith("What changed between 38.")            # the action, and its stretch (NC-4)
        tally = pg.locator(".wc-tally")
        n = {k: int(tally.get_attribute(f"data-{k}")) for k in ("total", "changed", "same", "left", "nodata")}
        assert n["total"] == n["changed"] + n["same"] + n["left"] + n["nodata"]
        assert n["total"] == S(pg, "s.runs.find(r => r.name === 'heavy_payload.csv').signals.length")   # the scope's (13)
        assert tally.inner_text().startswith(f"{n['total']} signals: {n['changed']} changed")
        summary = pg.inner_text(".wc-sum")
        assert summary.startswith(f"{n['changed']} signals changed") and "Wind at 38.0" in summary and "from the span's start" in summary
        assert pg.inner_text(".wc-count") == f"{n['changed']} of {n['changed']}"
        assert not any(" 1 signals" in h for h in pg.locator(".wc-chead").all_inner_texts())
        # the chart has a bar per changed signal but the event's own, and says so
        if int(pg.locator(".wc-onsets").get_attribute("data-rows")) < n["changed"]:
            assert "the event's own signal" in pg.inner_text(".wc-onsets-event")

    @story.check("a long list: a filter, a row and a whole group taken out and brought back")
    def _():
        all_open()
        total, lines = pg.locator(".wc-row").count(), marks()
        shown = lambda n: pg.wait_for_function(f"document.querySelectorAll('.wc-row').length {n}")         # noqa: E731
        pg.fill(".wc-filter", "motor")
        pg.wait_for_function("[...document.querySelectorAll('.wc-row .wc-name')].every(n => /Motor/.test(n.textContent))")
        assert pg.locator(".wc-row").count() >= 2 and marks() == pg.locator(".wc-row").count()
        pg.fill(".wc-filter", "")
        shown(f"=== {total}")
        named("Wind").locator(".wc-hide").click(force=True)
        shown(f"=== {total - 1}")
        assert marks() == lines - 1
        head = pg.locator(".wc-cluster").first                                  # a cluster: closed, then taken out
        n = int(head.get_attribute("data-n"))
        head.locator(".wc-chead").click()
        shown(f"=== {total - 1 - n}")
        head.locator(".wc-ghide").click()
        pg.click(".wc-unhide")
        all_open()
        shown(f">= {total - n}")
        assert marks() == lines

    @story.check("a press on a candidate opens it in a plot of its own, Ctrl adds to the active one")
    def _():
        all_open()
        active = "s.ws.tabs[0].plots[s.ws.tabs[0].active].signals"
        before = S(pg, "s.ws.tabs[0].plots.length")
        pg.locator(".wc-row .wc-name", has_text="Motor3").first.click()
        pg.wait_for_function(f"window.__sv.state().ws.tabs[0].plots.filter(p => p.signals.length).length === {before + 1}")
        assert S(pg, f"{active}.map(x => x.sig.split('/')[1])") == ["Motor3"]
        pg.locator(".wc-row .wc-name", has_text="Wind").first.click(modifiers=["Control"])
        pg.wait_for_function("(() => { const s = window.__sv.state(); return " + active + ".some(x => x.sig.endsWith('/Wind')); })()")
        assert S(pg, f"{active}.length") == 2

    @story.check("the steps so far, grouped by kind, a group ticked, closed and removed at a time")
    def _():
        pg.wait_for_function("window.__sv.state().journal.length === 1")
        close()
        _new(pg, "Roll error", "abs(Roll - DesRoll) > 5")
        pg.click(".cond-save")
        pg.wait_for_function("window.__sv.state().journal.length >= 2")
        pg.click(".jr-toggle")
        pg.wait_for_selector(".jr-group")
        assert pg.locator(".jr-group").evaluate_all("gs => gs.map(g => g.dataset.kind)") == ["condition", "changed"]
        pg.locator(".jr-group[data-kind='changed'] .jr-ghead input").uncheck()  # the whole group out of the report
        pg.wait_for_function("window.__sv.state().journal.filter(j => j.kind === 'changed').every(j => !j.include)")
        assert S(pg, "s.journal.filter(j => j.kind === 'condition').every(j => j.include)")
        pg.locator(".jr-group[data-kind='condition'] .jr-gtoggle").click()     # closed: its steps hidden, still in
        assert pg.locator(".jr-group[data-kind='condition'] .jr-list").count() == 0
        pg.locator(".jr-group[data-kind='changed'] .jr-gremove").click()
        pg.wait_for_function("!window.__sv.state().journal.some(j => j.kind === 'changed')")

    @story.check("another span keeps the first one, to open again or delete")
    def _():
        pg.wait_for_function("(window.__sv.state().ws.cases || []).length === 1", timeout=30000)
        cursors(pg, 62.5, 63.5)
        pg.click(".inv-wc")
        pg.wait_for_function("window.__sv.state().whatChanged.a === 62.5 && (window.__sv.state().ws.cases || []).length === 2", timeout=30000)
        first = S(pg, "s.ws.cases[0].id")
        assert S(pg, "s.ws.cases[0].settings.a") == 38.46
        pg.click(f".cs-row[data-id='{first}'] .cs-name")                       # the first again; the second kept
        pg.wait_for_function(f"window.__sv.state().whatChanged.a === 38.46 && window.__sv.state().caseOpen === '{first}'", timeout=30000)
        pg.wait_for_selector(".cs-notice[data-differs='0']", timeout=30000)     # asked again: the same answer as kept
        assert S(pg, "s.ws.cases.length") == 2
        pg.click(f".cs-row[data-id='{first}'] .cs-more")
        pg.locator(".menu.ctx button", has_text="Delete this case").click()
        pg.wait_for_function("window.__sv.state().ws.cases.length === 1")
        close()

    @story.check("the answer goes into the report, frozen or computed again each time")
    def _():
        all_open()
        first = names()[0]
        pg.wait_for_function("(window.__sv.state().ws.cases || []).length === 1", timeout=30000)
        says = lambda x: pg.wait_for_function(f"(window.__sv.state().ws.report?.doc?.text || '').includes('{x}')", timeout=60000)       # noqa: E731
        pg.locator(".wc-report").click()
        pg.locator(".menu.ctx button", has_text="As it is now (frozen)").click()
        says("Frozen on")
        text = S(pg, "s.ws.report.doc.text")
        assert "## What changed in" in text and "38.46" in text and first in text
        pg.locator(".wc-report").click()
        pg.locator(".menu.ctx button", has_text="Computed again each time (live)").click()
        says("| from 38.46, to 39.24]]")

    @story.check("Find similar takes the signal that changed, not the active plot's")
    def _():
        close()
        pg.evaluate("window.__sv.state().commit(w => { w.tabs[0].plots[0].signals = []; return w; }); window.__sv.setState({ panel: 'data', cursor: { on: false, dual: false, t1: null, t2: null } })")
        ask_checks(pg)                                                          # the strip's flags are the app's own search
        set_layout(pg, 2, 1)
        for i, n in ((0, "Alt"), (1, "Roll")):
            pg.locator(".plot").nth(i).click(position={"x": 200, "y": 10})
            pg.locator(".sig").filter(has=pg.get_by_text(n, exact=True)).first.click()
            pg.wait_for_function(f"window.__sv.state().ws.tabs[0].plots[{i}].signals.some(x => x.sig.endsWith('/{n}'))")
        pg.locator(".plot").nth(0).click(position={"x": 200, "y": 10})            # Alt's plot is the active one
        pg.wait_for_function("window.__sv.state().ws.tabs[0].active === 0")
        pg.locator(".ov-flag").first.click()                                   # the first flag: cursors around it, zoomed
        pg.wait_for_function("window.__sv.state().cursor.dual && window.__sv.state().cursor.t2 !== null")
        assert S(pg, "s.ws.tabs[0].active") == 0 and S(pg, "s.ws.tabs[0].plots[0].signals.map(x => x.sig.split('/')[1])") == ["Alt"]
        span_action(pg, "Find similar")
        pg.wait_for_selector(".cond-editor")
        pg.wait_for_function("/^Roll > /.test(document.querySelector(\".cond-editor [aria-label='When']\").value || document.querySelector(\".cond-editor [aria-label='When']\").textContent)")
        pg.wait_for_function("/3 stretches/.test(document.querySelector('.cond-preview').textContent)")

    @story.check("a long span reads the usual level inside the data, an early one says there is no room")
    def _():
        close()
        ask(20, 45)
        pg.wait_for_selector(".wc-cluster")                              # the first gust is found
        assert "-" not in pg.inner_text(".wc-section .hint").split("read from")[1].split("–")[0]
        close()
        ask(0, 1)
        pg.wait_for_selector(".wc-noroom")
        assert pg.locator(".wc-row").count() == 0

    @story.check("one What changed button in every state, greyed with what to do first")
    def _():
        close()
        btn = ".investigate .inv-wc"
        why = lambda: pg.get_attribute(btn, "data-why")                          # noqa: E731
        is_why = lambda w: pg.wait_for_function(f"document.querySelector('{btn}').dataset.why === '{w}'")       # noqa: E731
        plots = lambda js: pg.evaluate("(() => { const ws = structuredClone(window.__sv.state().ws); ws.tabs.find(t => t.id === ws.activeTab).plots.forEach(p => { %s }); window.__sv.setState({ ws }); })()" % js)      # noqa: E731
        pg.evaluate("window.__sv.setState({ panel: 'investigate', panelChosen: true, cursor: { on: false, dual: false, t1: null, t2: null } })")
        is_why("wcWhyCursors")
        assert pg.get_attribute(btn, "aria-disabled") == "true"
        assert "two cursors" in pg.inner_text(".inv-wc-why")                   # the reason in words, not only on hover
        pg.click(btn, force=True)                                              # greyed: says why, opens nothing
        assert "two cursors" in toast_text(pg)
        assert S(pg, "s.whatChanged") is None
        plots("p.mode = 'xy'")                                                 # the cursors are times: a tab with no time plot cannot take them
        is_why("wcWhyNotTime")
        plots("delete p.mode")
        cursors(pg, 38.46, 39.24)
        is_why("")
        pg.click(btn)
        pg.wait_for_function("window.__sv.state().whatChanged && window.__sv.state().whatChanged.a === 38.46")
        pg.wait_for_selector(".page.investigate .wc-section")                   # the answer on the whole stage
        assert why() == "wcWhyShown" and pg.locator(".inv-wc-why").count() == 0
        pg.click(".wc-back")                                                    # back to the plots, the answer kept beside
        pg.wait_for_selector(".side.investigate .wc-section")
        assert pg.locator(".plot").count() >= 1 and S(pg, "s.whatChanged.a") == 38.46 and pg.locator(".wc-back").count() == 0
        cursors(pg, 62.5, 63.5)
        is_why("")
        pg.click(btn)
        pg.wait_for_function("window.__sv.state().whatChanged.a === 62.5")
        pg.wait_for_selector(".page.investigate .wc-section")                   # a new answer: on the whole stage again
        close()
        assert why() == "" and pg.locator(btn).is_visible()

    # ------------------------------------------------------------ two runs open, the event in the first
    def two():
        open_files(pg, "heavy_payload.csv", "light_payload.csv")
        rolls()
        ask()
    story.opens("two runs", two, ready=COUNTED)

    def both():
        """The other run's Roll on the plot too, then asked."""
        close()
        pg.evaluate("window.__sv.setState({ panel: 'data' })")
        pg.locator(".sig").filter(has=pg.get_by_text("Roll", exact=True)).nth(1).click()
        pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 2")
        ask()
        pg.wait_for_selector(".wc-chead")
        all_open()

    @story.check("by default every signal of the event's recording, and no row of another")
    def _():
        both()
        assert pg.input_value(".wc-scope") == "file"
        rec = pg.locator(".wc-rec option:checked").inner_text()
        assert "heavy_payload" in rec and "(the event is here)" in rec
        heavy = run("heavy_payload.csv")
        assert pg.get_attribute(".wc-header", "data-rec") == heavy
        n = S(pg, "s.runs.find(r => r.name === 'heavy_payload.csv').signals.length")
        assert pg.inner_text(".wc-header").startswith(f"{n} signals of ")
        got = names()
        assert got[0] == "Wind" and got.index("Motor3") < got.index("Roll") and len(got) == len(set(got))
        assert all(k.startswith(heavy + "/") for k in S(pg, "Object.keys(s.changeMarks || {})"))
        assert pg.locator(".wc-cmpcol").count() == 0 and pg.locator(".wc-other").count() == 0

    @story.check("compared with the other run: a column of its own, lined up, remembered for the next span, forgotten when closed")
    def _():
        both()
        before, light = names(), run("light_payload.csv")
        pg.select_option(".wc-cmp", light)
        pg.wait_for_selector(".wc-cmpcol")
        assert "compared with" in pg.inner_text(".wc-header") and "from the start" in pg.inner_text(".wc-header")
        assert pg.get_attribute(".wc-header", "data-cmp") == light
        assert names() == before                                                       # not mixed in
        assert named("Roll").locator(".wc-cmpcol").get_attribute("data-status") == "same"
        assert named("Wind").locator(".wc-cmpcol").get_attribute("data-status") == "changed"   # the gusts are in both runs
        pg.select_option(".wc-lineup", "state")                                        # from a state's start: the Mode both have
        pg.wait_for_selector(".wc-state")
        assert pg.input_value(".wc-state") == "Mode"
        pg.wait_for_function("/from the start of/.test(document.querySelector('.wc-header').textContent)")
        cursors(pg, 62.5, 63.5)
        pg.click(".inv-wc")
        pg.wait_for_function("window.__sv.state().whatChanged.a === 62.5")
        # here the event is in the light run (its own recording is looked at, nothing to compare it with): back to heavy
        value = lambda sel, v: pg.wait_for_function(f"document.querySelector('{sel}') && document.querySelector('{sel}').value === '{v}'")       # noqa: E731
        value(".wc-rec", light)
        pg.select_option(".wc-rec", run("heavy_payload.csv"))
        value(".wc-cmp", light)
        assert pg.input_value(".wc-lineup") == "state"
        close()
        ask()
        pg.wait_for_selector(".wc-chead")
        assert pg.input_value(".wc-cmp") == "" and pg.locator(".wc-cmpcol").count() == 0

    @story.check("another recording asked about: the first one's answer is not shown as its own meanwhile")
    def _():
        held = []
        pg.route("**" + ASKS[0], held.append)
        with pg.expect_request("**" + ASKS[0]):
            pg.select_option(".wc-rec", run("light_payload.csv"))
        for x in (".wc-tally", ".wc-cluster"):
            pg.locator(x).first.wait_for(state="detached", timeout=5000)
        for r in held:
            r.continue_()
        pg.unroute("**" + ASKS[0])
        pg.wait_for_selector(".wc-tally")

    @story.check("the likeliest cluster first and open, a plot beside it, a tab of its own, the investigation")
    def _():
        pg.wait_for_selector(".wc-cluster.open .wc-cplot svg")
        assert pg.locator(".wc-cluster").count() >= 2
        assert pg.locator(".wc-cluster.open").count() == 1
        first = pg.locator(".wc-cluster").first
        assert "Wind" in first.locator(".wc-chead").inner_text()                # the gust: likeliest, though both runs have it
        n = int(first.get_attribute("data-n"))
        assert int(first.locator(".wc-cplot svg").get_attribute("data-lines")) == n
        assert first.locator(".wc-why").first.get_attribute("title").count("\n") >= 5   # its parts
        first.locator(".wc-chead").focus()                                      # the keyboard: down to the next cluster, open it
        pg.keyboard.press("ArrowDown"); pg.keyboard.press("ArrowRight")
        pg.wait_for_function("document.querySelectorAll('.wc-cluster.open').length === 2")
        tabs, asked = S(pg, "s.ws.tabs.length"), []
        note = lambda r: asked.append(r.url) if r.url.endswith(ASKS) else None         # noqa: E731
        pg.on("request", note)
        first.locator(".wc-open-tab").click()
        pg.wait_for_function(f"window.__sv.state().ws.tabs.length === {tabs + 1}")
        assert S(pg, "s.ws.tabs[s.ws.tabs.length - 1].plots.length") == n
        assert S(pg, "s.ws.tabs[s.ws.tabs.length - 1].plots[0].signals[0].sig").endswith("/Wind")
        assert S(pg, "s.cursor.t1") == 38.46 and S(pg, "s.cursor.t2") == 39.24        # the span
        r = S(pg, "Object.values(s.ranges).slice(-1)[0]")
        assert r[0] < 38.0 and r[1] > 39.24                                        # from before the gust
        # the section drawn anew beside the plots asks nothing again: the same likeliest cluster, one journal line
        pg.wait_for_selector(".side.investigate .wc-chead")
        pg.remove_listener("request", note)
        assert asked == []
        assert "Wind" in pg.locator(".wc-cluster").first.locator(".wc-chead").inner_text()
        assert S(pg, "s.journal.filter(j => j.text.startsWith('What changed around')).length") == 1
        journal = S(pg, "s.journal.length")
        first.locator(".wc-keep").click()
        pg.wait_for_function(f"window.__sv.state().journal.length === {journal + 1}")
        assert "Changes together" in S(pg, "s.journal[s.journal.length - 1].text")

    @story.check("who leads whom above the clusters, a press opens the leader's")
    def _():
        pg.wait_for_selector(".wc-chain-list li")
        lines = [plain(x) for x in pg.locator(".wc-chain-list li").all_inner_texts()]
        m3 = next(x for x in lines if x.startswith("Motor3 leads Roll by "))
        assert 0.08 <= float(m3.split(" by ")[1].split(" s")[0]) <= 0.18 and "causes" not in " ".join(lines)
        assert any(x.startswith("Wind leads ") for x in lines)
        before = pg.locator(".wc-cluster.open").count()
        pg.locator(".wc-chain-node").nth(2).click()                    # Motor3's node
        pg.wait_for_function(f"document.querySelectorAll('.wc-cluster.open').length === {before + 1}")
        assert pg.locator(".wc-cluster.open .wc-chead", has_text="Motor3").count() == 1

    # ------------------------------------------------------------ one flight in two files, before and after they are joined
    def split():
        split_flight(data)
        open_files(pg, "flight7_att.csv", "flight7_motors.csv")
        rolls()
        ask()
    story.opens("a flight in two files", split, ready="document.querySelector('.wc-section .wc-join')")
    rec = lambda i: pg.wait_for_function(f"document.querySelector('.wc-header')?.dataset.rec === '{i}'", timeout=30000)       # noqa: E731
    together = lambda what: pg.locator(".toast", has_text="look like they go together").locator("button", has_text=what).click()       # noqa: E731

    @story.check("Runs of one system: nothing joined, the answer stays on its file, not offered again")
    def _():
        att = run("flight7_att.csv")
        rec(att)
        pg.click(".wc-join-btn")
        together("Runs of one system")
        pg.locator(".toast", has_text="Nothing joined").wait_for()
        assert S(pg, "s.runs.some(r => r.format === 'group')") is False
        assert len(S(pg, "s.ws.notJoined || []")) == 1
        pg.wait_for_timeout(1500)
        assert pg.get_attribute(".wc-header", "data-rec") == att
        assert pg.locator(".wc-join").count() == 0

    @story.check("one file alone is a partial answer, and says which file goes with it")
    def _():
        rec(run("flight7_att.csv"))
        assert "flight7_motors" in pg.inner_text(".wc-join")
        all_open()
        assert "Wind" not in names()

    def join():
        pg.click(".wc-join-btn")
        together("One recording, in parts")
        pg.locator("[data-testid=join-go]").click()
        pg.wait_for_function("window.__sv.state().runs.some(r => r.format === 'group')", timeout=30000)
        rec(S(pg, "s.runs.find(r => r.format === 'group').id"))
    story.opens("the two files joined", join, ready=COUNTED, more=True)

    @story.check("one ranking of the whole flight, each signal once")
    def _():
        gid = S(pg, "s.runs.find(r => r.format === 'group').id")
        assert pg.get_attribute(".wc-header", "data-rec") == gid
        assert pg.locator(".wc-join").count() == 0
        assert S(pg, f"s.runs.find(r => r.id === '{gid}').signals.length") == 13 and pg.inner_text(".wc-header").startswith("13 signals of ")
        all_open()
        got = names()
        assert got[0] == "Wind" and "Roll" in got and got.index("Motor3") < got.index("Roll")
        assert len(got) == len(set(got))
        assert all(k.startswith(gid + "/") for k in S(pg, "Object.keys(s.changeMarks || {})"))

    @story.check("a new question looks at the event's file, compares with the other, or takes the whole recording")
    def _():
        gid, att, mot = S(pg, "s.runs.find(r => r.format === 'group').id"), run("flight7_att.csv"), run("flight7_motors.csv")
        members = f"s.runs.find(r => r.id === '{gid}').group.members"
        groups = S(pg, members)
        close()
        pg.click(".investigate .inv-wc")
        rec(att)
        opts = pg.locator(".wc-rec option").evaluate_all("os => os.map(o => [o.value, o.dataset.of, o.textContent])")
        assert [o[0] for o in opts] == [gid, att, mot] and [o[1] for o in opts] == ["", gid, gid]
        assert "whole recording" in opts[0][2] and "(the event is here)" in opts[1][2]
        assert pg.get_attribute(".wc-files", "data-files") == att and "flight7_att.csv" in pg.inner_text(".wc-files")
        assert "of this file" in pg.locator(".wc-scope option:checked").inner_text()
        pg.wait_for_selector(".wc-chead")
        all_open()
        got = names()
        assert got and set(got) <= {"Mode", "Alt", "DesRoll", "Roll", "Pitch"}                    # that file's signals only
        assert int(pg.get_attribute(".wc-tally", "data-total")) == S(pg, f"s.runs.find(r => r.id === '{att}').signals.length")
        assert all(k.startswith(att + "/") or k.startswith(gid + "/") for k in S(pg, "Object.keys(s.changeMarks || {})"))
        assert S(pg, "[...document.querySelectorAll('.wc-cmp option')].map(o => o.value)") == ["", mot]
        pg.select_option(".wc-cmp", mot)
        pg.wait_for_selector(".wc-cmpcol")
        assert pg.get_attribute(".wc-files", "data-files") == f"{att}|{mot}"
        pg.select_option(".wc-rec", gid)                                        # the whole recording: every file again
        rec(gid)
        assert pg.get_attribute(".wc-files", "data-files") == f"{att}|{mot}" and pg.locator(".wc-cmp").count() == 0   # nothing apart from it to compare with
        pg.wait_for_function("document.querySelector('.wc-tally') && document.querySelector('.wc-tally').dataset.total === '13'", timeout=30000)
        assert S(pg, members) == groups                                         # the links and the groups were not touched

    # ------------------------------------------------------------ a flight log
    def log():
        shutil.copy(os.path.join(ROOT, "examples", "copter_flight.bin"), data)
        open_files(pg, "copter_flight.bin")
        pg.evaluate("""() => { const s = window.__sv.state(); const ws = structuredClone(s.ws);
            const id = s.runs.find(r => r.format !== 'derived').signals.find(x => x.id.endsWith('/ATT.Roll [deg]')).id;
            ws.tabs[0].plots[0].signals.push({ sig: id, color: '#3D8BFD', width: 1.5, scale: 1, offset: 0 });
            window.__sv.setState({ ws }); }""")
        pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
        ask(120, 121)
    story.opens("a flight log", log, ready=COUNTED)

    @story.check("the clocks and the constants are left out, counted, and shown when asked")
    def _():
        text = pg.inner_text(".wc-skipped")
        assert "counters / clocks 1" in text and "constant" in text
        all_open()
        assert "GPS[0].GMS [s]" not in names()
        pg.click(".wc-skipped")
        pg.wait_for_selector(".wc-skiplist li")
        assert "GPS[0].GMS [s]" in pg.inner_text(".wc-skiplist")

    # ------------------------------------------------------------ planted events
    def events():
        planted().to_csv(os.path.join(data, "planted.csv"), index=False)
        open_files(pg, "planted.csv")
        pg.locator(".sig", has_text="step").first.click()
        ask(29.5, 33)
        pg.select_option(".wc-scope", "all")
    story.opens("planted events", events, ready=COUNTED)

    @story.check("what each signal did, in words, beside its picture; a swing that went on is not among them")
    def _():
        all_open()
        rows = pg.locator(".wc-row").all()
        said = {r.locator(".wc-name").inner_text().strip(): plain(r.locator(".wc-what").inner_text()) for r in rows}
        assert set(said) == {"vibration", "small_shake", "climb_faster", "frozen", "step", "slow_step"}, said        # not the swing, not the climb
        assert "shakes more 2.1×" in said["small_shake"] and "climbs faster" in said["climb_faster"] and "froze still for 2.7 s" in said["frozen"] and "rose 23×" in said["step"]
        for r in rows:                                                          # the words stand beside the small picture and the time, not over them
            spark, what, rel = (r.locator(c).bounding_box() for c in (".wc-spark", ".wc-what", ".wc-rel"))
            assert spark["x"] + spark["width"] <= what["x"] + 1 and what["x"] + what["width"] <= rel["x"] + 1
        assert "2 did not change" in pg.locator(".wc-section").inner_text()
        story.shot("what_changed")
        pg.evaluate("window.__sv.setState({ lang: 'he' })")
        pg.wait_for_function("[...document.querySelectorAll('.wc-what')].some(e => e.textContent.includes('קפא'))")
        story.shot("what_changed_he")
