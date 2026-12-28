"""Investigation step 4 on the Investigate demo (examples/investigate, a known answer): what changed
first around the roll error, and the lag between motor 3 and the roll.

    python -m pytest tests/e2e/test_what_changed.py -q
"""
import os
import shutil

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from test_features import S, span_action, toast_text, env, open_files, pg, sig  # noqa: E402,F401

DEMO = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "investigate")


@pytest.fixture(autouse=True)
def _demo(pg):
    for f in ("heavy_payload.csv", "light_payload.csv"):
        dst = os.path.join(pg.env["data"], f)
        if not os.path.exists(dst):
            shutil.copy(os.path.join(DEMO, f), dst)
    yield


def _all_open(pg, order="time"):
    """Q130: the list is clusters, only the likeliest open: by time and every cluster open, so the rows
    read as the time-ordered list they were (names grouped by prefix are opened too)."""
    pg.select_option(".wc-order", order)
    for _ in range(60):
        closed = pg.locator(".wc-chead[aria-expanded='false'], .wc-ptoggle[aria-expanded='false']")
        if not closed.count():
            break
        closed.first.click()
    pg.wait_for_selector(".wc-row")


def _around_first_error(pg):
    open_files(pg, "heavy_payload.csv")
    pg.locator(".sig").filter(has=pg.get_by_text("Roll", exact=True)).first.click()   # Roll, not DesRoll
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.some(x => x.sig.endsWith('/Roll'))")
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 38.46, t2: 39.24, active: 1 } })")
    span_action(pg, "What changed?")
    pg.wait_for_selector(".wc-section")
    pg.select_option(".wc-scope", "all")
    pg.wait_for_selector(".wc-chead")
    _all_open(pg)


def test_what_changed_first_finds_the_built_order(pg):
    _around_first_error(pg)
    names = [n.strip() for n in pg.locator(".wc-row .wc-name").all_inner_texts()]
    assert names[0] == "Wind" and names[1] == "Vibe_Z"
    assert names.index("Motor3") < names.index("Roll")
    assert "not proof of cause" in pg.inner_text(".wc-how summary")                  # the caveat stays in sight (review: notes folded)
    pg.click(".wc-how summary")
    assert "not proof of cause" in pg.inner_text(".wc-warn")
    assert S(pg, "Object.keys(s.changeMarks || {}).length") >= 4           # the dashed lines
    pg.locator(".wc-head .iconbtn").click()                                 # closing takes them away
    pg.wait_for_function("window.__sv.state().changeMarks === null")


def test_lag_motor3_to_roll_and_show_aligned(pg):
    _around_first_error(pg)
    pg.locator(".wc-row", has_text="Motor3").locator("input[type=checkbox]").check()
    pg.locator(".wc-row", has_text="Roll").first.locator("input[type=checkbox]").check()
    pg.click(".wc-lag")
    pg.wait_for_selector(".wc-lag-out p")
    text = pg.inner_text(".wc-lag-out p")
    assert "follows Motor3 by" in text
    ms = float(text.split("by ")[1].split(" ms")[0])
    assert 80 <= ms <= 180
    pg.click(".wc-align")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.some(x => x.sig.endsWith('/Roll') && x.tOffset < 0)")
    assert S(pg, "s.ws.tabs[0].plots[0].signals.some(x => x.sig.endsWith('/Motor3'))")


def _both_runs_around_the_error(pg):
    open_files(pg, "heavy_payload.csv", "light_payload.csv")
    pg.locator(".sig").filter(has=pg.get_by_text("Roll", exact=True)).first.click()
    pg.locator(".sig").filter(has=pg.get_by_text("Roll", exact=True)).nth(1).click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 2")
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 38.46, t2: 39.24, active: 1 } })")
    span_action(pg, "What changed?")
    pg.wait_for_selector(".wc-chead")
    _all_open(pg)


def test_by_default_every_signal_of_the_events_recording_and_no_other_rows(pg):
    """MR7: without choosing anything - all of heavy_payload's signals (Wind is not on any plot), only that recording,
    named in the header; no row of the light run (it is its own recording: never mixed into the ranking)."""
    _both_runs_around_the_error(pg)
    assert pg.input_value(".wc-scope") == "file"
    rec = pg.locator(".wc-rec option:checked").inner_text()
    assert "heavy_payload" in rec and "(the event is here)" in rec
    heavy = S(pg, "s.runs.find(r => r.name === 'heavy_payload.csv').id")
    assert pg.get_attribute(".wc-header", "data-rec") == heavy
    n = S(pg, "s.runs.find(r => r.name === 'heavy_payload.csv').signals.length")
    assert pg.inner_text(".wc-header").startswith(f"{n} signals of ")
    names = [x.strip() for x in pg.locator(".wc-row .wc-name").all_inner_texts()]
    assert names[0] == "Wind" and names.index("Motor3") < names.index("Roll") and len(names) == len(set(names))
    assert all(k.startswith(heavy + "/") for k in S(pg, "Object.keys(s.changeMarks || {})"))
    assert pg.locator(".wc-cmpcol").count() == 0 and pg.locator(".wc-other").count() == 0


def test_compare_with_the_other_run_its_own_column_lined_up_and_remembered(pg):
    """MR7: Compare with B - the same analysis on the light run against its own usual level, as its own column: Roll did
    not change there, the gusts are in both. The ranking stays heavy's alone; the header says what was compared; the
    choice is kept for the next span while the section stays open, and forgotten when it closes."""
    _both_runs_around_the_error(pg)
    before = [x.strip() for x in pg.locator(".wc-row .wc-name").all_inner_texts()]
    light = S(pg, "s.runs.find(r => r.name === 'light_payload.csv').id")
    pg.select_option(".wc-cmp", light)
    pg.wait_for_selector(".wc-cmpcol")
    assert "compared with" in pg.inner_text(".wc-header") and "from the start" in pg.inner_text(".wc-header")
    assert pg.get_attribute(".wc-header", "data-cmp") == light
    assert [x.strip() for x in pg.locator(".wc-row .wc-name").all_inner_texts()] == before        # not mixed in
    roll = pg.locator(".wc-row").filter(has=pg.locator(".wc-name", has_text="Roll")).first
    assert roll.locator(".wc-cmpcol").get_attribute("data-status") == "same"
    wind = pg.locator(".wc-row").filter(has=pg.locator(".wc-name", has_text="Wind")).first
    assert wind.locator(".wc-cmpcol").get_attribute("data-status") == "changed"   # the gusts are in both runs
    # from a state's start: the Mode both have
    pg.select_option(".wc-lineup", "state")
    pg.wait_for_selector(".wc-state")
    assert pg.input_value(".wc-state") == "Mode"
    pg.wait_for_function("/from the start of/.test(document.querySelector('.wc-header').textContent)")
    # a second span keeps the comparison; closing forgets it
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, t1: 62.5, t2: 63.5 } })")
    pg.click(".inv-wc")
    pg.wait_for_function("window.__sv.state().whatChanged.a === 62.5")
    # here the event is in the light run (its own recording is looked at, nothing to compare it with): back to heavy
    pg.wait_for_function(f"document.querySelector('.wc-rec') && document.querySelector('.wc-rec').value === '{light}'")
    pg.select_option(".wc-rec", S(pg, "s.runs.find(r => r.name === 'heavy_payload.csv').id"))
    pg.wait_for_function(f"document.querySelector('.wc-cmp') && document.querySelector('.wc-cmp').value === '{light}'")
    assert pg.input_value(".wc-lineup") == "state"
    pg.locator(".wc-head .iconbtn").click()
    pg.wait_for_function("window.__sv.state().whatChanged === null")
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, t1: 38.46, t2: 39.24 } })")
    span_action(pg, "What changed?")
    pg.wait_for_selector(".wc-chead")
    assert pg.input_value(".wc-cmp") == "" and pg.locator(".wc-cmpcol").count() == 0


def test_find_similar_takes_the_signal_that_changed_not_the_active_plots(pg):
    from test_features import set_layout
    open_files(pg, "heavy_payload.csv")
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


def test_a_long_list_filter_take_out_close_a_group(pg):
    """A flight log gives dozens of rows: a filter, rows and whole groups taken out (their dashed
    lines go too), a group closed - and everything brought back."""
    _around_first_error(pg)
    total = pg.locator(".wc-row").count()
    marks = S(pg, "Object.keys(s.changeMarks || {}).length")
    pg.fill(".wc-filter", "motor")
    pg.wait_for_function("[...document.querySelectorAll('.wc-row .wc-name')].every(n => /Motor/.test(n.textContent))")
    assert pg.locator(".wc-row").count() >= 2 and S(pg, "Object.keys(s.changeMarks || {}).length") == pg.locator(".wc-row").count()
    pg.fill(".wc-filter", "")
    pg.wait_for_function(f"document.querySelectorAll('.wc-row').length === {total}")
    pg.locator(".wc-row").filter(has=pg.locator(".wc-name", has_text="Wind")).first.locator(".wc-hide").click(force=True)
    pg.wait_for_function(f"document.querySelectorAll('.wc-row').length === {total - 1}")
    assert S(pg, "Object.keys(s.changeMarks || {}).length") == marks - 1
    head = pg.locator(".wc-cluster").first                                  # a cluster: closed, then taken out
    n = int(head.get_attribute("data-n"))
    head.locator(".wc-chead").click()
    pg.wait_for_function(f"document.querySelectorAll('.wc-row').length === {total - 1 - n}")
    head.locator(".wc-ghide").click()
    pg.wait_for_selector(".wc-unhide")
    pg.click(".wc-unhide")
    _all_open(pg)
    pg.wait_for_function(f"document.querySelectorAll('.wc-row').length >= {total - n}")
    assert S(pg, "Object.keys(s.changeMarks || {}).length") == marks


def test_a_click_on_a_candidate_opens_it_in_a_plot_of_its_own(pg):
    """Not squeezed into the active plot (Motor3 at 2000 beside a roll of 2 degrees): its own plot;
    Ctrl+click still adds it to the active one."""
    _around_first_error(pg)
    before = S(pg, "s.ws.tabs[0].plots.length")
    pg.locator(".wc-row .wc-name", has_text="Motor3").first.click()
    pg.wait_for_function(f"window.__sv.state().ws.tabs[0].plots.filter(p => p.signals.length).length === {before + 1}")
    p = S(pg, "s.ws.tabs[0].plots[s.ws.tabs[0].active].signals.map(x => x.sig.split('/')[1])")
    assert p == ["Motor3"]
    pg.locator(".wc-row .wc-name", has_text="Wind").first.click(modifiers=["Control"])
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[window.__sv.state().ws.tabs[0].active].signals.some(x => x.sig.endsWith('/Wind'))")
    assert S(pg, "s.ws.tabs[0].plots[s.ws.tabs[0].active].signals.length") == 2


def test_steps_so_far_grouped_by_kind_ticked_a_group_at_a_time(pg):
    from conditions_common import _new
    _around_first_error(pg)                                                 # a "what changed first" step
    pg.locator(".wc-head .iconbtn").click()
    _new(pg, "Roll error", "abs(Roll - DesRoll) > 5")
    pg.click(".cond-save")
    pg.wait_for_function("window.__sv.state().journal.length >= 2")
    pg.click(".jr-toggle")
    pg.wait_for_selector(".jr-group")
    kinds = pg.locator(".jr-group").evaluate_all("gs => gs.map(g => g.dataset.kind)")
    assert kinds == ["condition", "changed"]
    pg.locator(".jr-group[data-kind='changed'] .jr-ghead input").uncheck()  # the whole group out of the report
    pg.wait_for_function("window.__sv.state().journal.filter(j => j.kind === 'changed').every(j => !j.include)")
    assert S(pg, "s.journal.filter(j => j.kind === 'condition').every(j => j.include)")
    pg.locator(".jr-group[data-kind='condition'] .jr-gtoggle").click()     # closed: its steps hidden, still in
    assert pg.locator(".jr-group[data-kind='condition'] .jr-list").count() == 0
    pg.locator(".jr-group[data-kind='changed'] .jr-gremove").click()        # removed
    pg.wait_for_function("!window.__sv.state().journal.some(j => j.kind === 'changed')")


def test_a_long_span_reads_the_usual_level_inside_the_data_and_an_early_one_says_there_is_no_room(pg):
    open_files(pg, "heavy_payload.csv")
    pg.locator(".sig").filter(has=pg.get_by_text("Roll", exact=True)).first.click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 20, t2: 45, active: 1 } })")
    span_action(pg, "What changed?")
    pg.wait_for_selector(".wc-cluster")                              # the first gust is found
    assert "-" not in pg.inner_text(".wc-section .hint").split("read from")[1].split("–")[0]
    pg.locator(".wc-head .iconbtn").click()
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 0, t2: 1, active: 1 } })")
    span_action(pg, "What changed?")
    pg.wait_for_selector(".wc-noroom")
    assert pg.locator(".wc-row").count() == 0


def test_clusters_likeliest_first_a_plot_beside_each_and_a_tab(pg):
    """Q130-Q132: around the roll error the changes come as clusters, closed to one line each, the
    likeliest open; its plot has a line per signal; Open as a tab makes those signals' plots around the
    span; the keyboard walks the clusters; Add to the investigation writes a journal step."""
    open_files(pg, "heavy_payload.csv", "light_payload.csv")
    pg.locator(".sig").filter(has=pg.get_by_text("Roll", exact=True)).first.click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 38.46, t2: 39.24, active: 1 } })")
    span_action(pg, "What changed?")
    pg.wait_for_selector(".wc-cluster.open .wc-cplot svg")
    assert pg.locator(".wc-cluster").count() >= 2
    assert pg.locator(".wc-cluster.open").count() == 1
    first = pg.locator(".wc-cluster").first
    assert "Wind" in first.locator(".wc-chead").inner_text()                # the gust: likeliest, though both runs have it
    n = int(first.get_attribute("data-n"))
    assert int(first.locator(".wc-cplot svg").get_attribute("data-lines")) == n
    assert first.locator(".wc-why").first.get_attribute("title").count("\n") >= 5   # its parts
    # the keyboard: down to the next cluster, open it, Enter plots it
    first.locator(".wc-chead").focus()
    pg.keyboard.press("ArrowDown"); pg.keyboard.press("ArrowRight")
    pg.wait_for_function("document.querySelectorAll('.wc-cluster.open').length === 2")
    tabs = S(pg, "s.ws.tabs.length")
    first.locator(".wc-open-tab").click()
    pg.wait_for_function(f"window.__sv.state().ws.tabs.length === {tabs + 1}")
    assert S(pg, "s.ws.tabs[s.ws.tabs.length - 1].plots.length") == n
    assert S(pg, "s.ws.tabs[s.ws.tabs.length - 1].plots[0].signals[0].sig").endswith("/Wind")
    assert S(pg, "s.cursor.t1") == 38.46 and S(pg, "s.cursor.t2") == 39.24        # the span
    r = S(pg, "Object.values(s.ranges).slice(-1)[0]")
    assert r[0] < 38.0 and r[1] > 39.24                                        # from before the gust
    # the section drawn anew beside the plots asks nothing again: the same likeliest cluster, one journal line
    assert "Wind" in pg.locator(".wc-cluster").first.locator(".wc-chead").inner_text()
    assert S(pg, "s.journal.filter(j => j.text.startsWith('What changed around')).length") == 1
    journal = S(pg, "s.journal.length")
    first.locator(".wc-keep").click()
    pg.wait_for_function(f"window.__sv.state().journal.length === {journal + 1}")
    assert "Changes together" in S(pg, "s.journal[s.journal.length - 1].text")


def test_a_flight_log_leaves_out_the_clocks_and_constants_and_counts_them(pg):
    """Q133: in an ArduPilot .bin the GPS time and the constant signals tell nothing: out of the list,
    counted, and back on request; names grouped by their message (ATT.*)."""
    dst = os.path.join(pg.env["data"], "copter_flight.bin")
    if not os.path.exists(dst):
        shutil.copy(os.path.join(DEMO, "..", "copter_flight.bin"), dst)
    open_files(pg, "copter_flight.bin")
    pg.evaluate("""() => { const s = window.__sv.state(); const ws = structuredClone(s.ws);
        const id = s.runs.find(r => r.format !== 'derived').signals.find(x => x.id.endsWith('/ATT.Roll [deg]')).id;
        ws.tabs[0].plots[0].signals.push({ sig: id, color: '#3D8BFD', width: 1.5, scale: 1, offset: 0 });
        window.__sv.setState({ ws }); }""")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 120, t2: 121, active: 1 } })")
    span_action(pg, "What changed?")
    pg.wait_for_selector(".wc-skipped")
    text = pg.inner_text(".wc-skipped")
    assert "counters / clocks 1" in text and "constant" in text
    _all_open(pg)
    names = [n.strip() for n in pg.locator(".wc-row .wc-name").all_inner_texts()]
    assert "GPS[0].GMS [s]" not in names
    pg.click(".wc-skipped")
    pg.wait_for_selector(".wc-skiplist li")
    assert "GPS[0].GMS [s]" in pg.inner_text(".wc-skiplist")


def test_who_leads_whom_above_the_clusters(pg):
    """Q134: on the demo the chain says Motor3 leads Roll (the built delay, 80-180 ms) and Wind leads
    the others; a click on a node opens its cluster."""
    open_files(pg, "heavy_payload.csv", "light_payload.csv")
    pg.locator(".sig").filter(has=pg.get_by_text("Roll", exact=True)).first.click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 38.46, t2: 39.24, active: 1 } })")
    span_action(pg, "What changed?")
    pg.wait_for_selector(".wc-chain-list li")
    lines = [plain(x) for x in pg.locator(".wc-chain-list li").all_inner_texts()]
    m3 = next(x for x in lines if x.startswith("Motor3 leads Roll by "))
    s = float(m3.split(" by ")[1].split(" s")[0])
    assert 0.08 <= s <= 0.18 and "causes" not in " ".join(lines)
    assert any(x.startswith("Wind leads ") for x in lines)
    before = pg.locator(".wc-cluster.open").count()
    pg.locator(".wc-chain-node").nth(2).click()                    # Motor3's node: its cluster opens
    pg.wait_for_function(f"document.querySelectorAll('.wc-cluster.open').length === {before + 1}")
    assert pg.locator(".wc-cluster.open .wc-chead", has_text="Motor3").count() == 1


def test_another_span_keeps_the_first_one_to_open_again_or_remove(pg):
    """Owner, 2026-11-23: another What changed without losing the first, and a way to take one away. IV6: each span
    asked is a case in the list - a click shows it again (no new case), its ⋯ ▸ Delete takes it off (one Undo); ✕ on
    the one shown closes it."""
    _around_first_error(pg)
    pg.wait_for_function("(window.__sv.state().ws.cases || []).length === 1", timeout=30000)
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, t1: 62.5, t2: 63.5 } })")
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
    pg.locator(".wc-head .iconbtn").click()
    pg.wait_for_function("window.__sv.state().whatChanged === null")


def test_the_counts_add_up_and_the_first_change_has_its_time(pg):
    """Review 2026-11-25 (C5): "5 signals changed", the filter "6 of 6", "7 did not change", "2 left out" for a file
    of 13 - the counts did not add up. Now one line: every signal asked about in exactly one group, the headline and
    the filter counting the same; the first change at its time on the plots' clock and from the span's start."""
    open_files(pg, "heavy_payload.csv")
    pg.locator(".sig").filter(has=pg.get_by_text("Roll", exact=True)).first.click()
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 38.46, t2: 39.24, active: 1 } })")
    span_action(pg, "What changed?")
    pg.wait_for_selector(".wc-section .wc-tally")
    assert pg.inner_text(".wc-head h3") .startswith("What changed between 38.")            # the action, and its stretch (NC-4)
    tally = pg.locator(".wc-tally")
    n = {k: int(tally.get_attribute(f"data-{k}")) for k in ("total", "changed", "same", "left", "nodata")}
    assert n["total"] == n["changed"] + n["same"] + n["left"] + n["nodata"]
    assert n["total"] == S(pg, "s.runs.find(r => r.name === 'heavy_payload.csv').signals.length")   # the scope's (13)
    assert tally.inner_text().startswith(f"{n['total']} signals: {n['changed']} changed")
    summary = pg.inner_text(".wc-sum")
    assert summary.startswith(f"{n['changed']} signals changed") and "Wind at 38.0" in summary and "from the span's start" in summary
    assert pg.inner_text(".wc-count") == f"{n['changed']} of {n['changed']}"
    assert not any(" 1 signals" in h for h in pg.locator(".wc-chead").all_inner_texts())
    # round 2: the chart has a bar per changed signal but the event's own, and says so
    bars = int(pg.locator(".wc-onsets").get_attribute("data-rows"))
    if bars < n["changed"]:
        assert "the event's own signal" in pg.inner_text(".wc-onsets-event")


def _split_flight(pg):
    """heavy_payload as one flight in two files of one folder: the attitude and the motors (the same clock)."""
    import csv
    with open(os.path.join(DEMO, "heavy_payload.csv"), newline="") as f:
        rows = list(csv.reader(f))
    head = rows[0]
    parts = {"flight7_att.csv": ["Time", "Mode", "Alt", "DesRoll", "Roll", "Pitch"],
             "flight7_motors.csv": ["Time", "Motor1", "Motor2", "Motor3", "Motor4", "Vibe_Z", "Wind", "Battery_V", "Payload_kg"]}
    for name, cols in parts.items():
        idx = [head.index(c) for c in cols]
        with open(os.path.join(pg.env["data"], name), "w", newline="") as f:
            csv.writer(f).writerows([[r[i] for i in idx] for r in rows])


def test_runs_of_one_system_leave_what_changed_on_its_file(pg):
    """IV4: the hint's question answered *Runs of one system*: nothing joined, What changed stays on the file it was on,
    the hint goes and is not offered again."""
    _split_flight(pg)
    open_files(pg, "flight7_att.csv", "flight7_motors.csv")
    pg.locator(".sig").filter(has=pg.get_by_text("Roll", exact=True)).first.click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 38.46, t2: 39.24, active: 1 } })")
    span_action(pg, "What changed?")
    att = S(pg, "s.runs.find(r => r.name === 'flight7_att.csv').id")
    pg.wait_for_function(f"document.querySelector('.wc-header')?.dataset.rec === '{att}'", timeout=30000)
    pg.wait_for_selector(".wc-join", timeout=20000)
    pg.click(".wc-join-btn")
    pg.locator(".toast", has_text="look like they go together").locator("button", has_text="Runs of one system").click()
    pg.locator(".toast", has_text="Nothing joined").wait_for()
    assert S(pg, "s.runs.some(r => r.format === 'group')") is False
    assert len(S(pg, "s.ws.notJoined || []")) == 1
    pg.wait_for_timeout(1500)
    assert pg.get_attribute(".wc-header", "data-rec") == att                  # still on its file
    assert pg.locator(".wc-join").count() == 0


def test_two_files_of_one_flight_are_offered_to_join_then_one_ranking(pg):
    """MR7 + section 4: the attitude file alone gives a partial answer (Wind is in the other file) - the section says
    the two look like one flight and offers Join; joined, one ranking of the whole flight, Wind first and Roll in it."""
    _split_flight(pg)
    open_files(pg, "flight7_att.csv", "flight7_motors.csv")
    pg.locator(".sig").filter(has=pg.get_by_text("Roll", exact=True)).first.click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 38.46, t2: 39.24, active: 1 } })")
    span_action(pg, "What changed?")
    pg.wait_for_selector(".wc-header")
    att = S(pg, "s.runs.find(r => r.name === 'flight7_att.csv').id")
    assert pg.get_attribute(".wc-header", "data-rec") == att
    pg.wait_for_selector(".wc-join", timeout=20000)
    assert "flight7_motors" in pg.inner_text(".wc-join")
    _all_open(pg)
    assert "Wind" not in [x.strip() for x in pg.locator(".wc-row .wc-name").all_inner_texts()]
    pg.click(".wc-join-btn")
    pg.locator(".toast", has_text="look like they go together").locator("button", has_text="One recording, in parts").click()   # IV4
    pg.locator("[data-testid=join-go]").click()
    pg.wait_for_function("window.__sv.state().runs.some(r => r.format === 'group')", timeout=30000)
    gid = S(pg, "s.runs.find(r => r.format === 'group').id")
    pg.wait_for_function(f"document.querySelector('.wc-header') && document.querySelector('.wc-header').dataset.rec === '{gid}'", timeout=30000)
    assert pg.locator(".wc-join").count() == 0
    n = S(pg, f"s.runs.find(r => r.id === '{gid}').signals.length")
    assert n == 13 and pg.inner_text(".wc-header").startswith("13 signals of ")
    pg.wait_for_selector(".wc-chead")
    _all_open(pg)
    names = [x.strip() for x in pg.locator(".wc-row .wc-name").all_inner_texts()]
    assert names[0] == "Wind" and "Roll" in names and names.index("Motor3") < names.index("Roll")
    assert len(names) == len(set(names))                                               # one ranking, each signal once
    assert all(k.startswith(gid + "/") for k in S(pg, "Object.keys(s.changeMarks || {})"))


def test_rp158_the_answer_goes_into_the_report(pg):
    """RP (1.58): What changed?'s answer into the report (it had no way there). IV7b: the answer is a case - its *Add
    to report* goes in as it is now (frozen: the [[changed]] part built once) or computed again each time (live)."""
    _around_first_error(pg)
    first = pg.locator(".wc-row .wc-name").first.inner_text().strip()
    pg.wait_for_function("(window.__sv.state().ws.cases || []).length === 1", timeout=30000)
    pg.locator(".wc-report").click()
    pg.locator(".menu.ctx button", has_text="As it is now (frozen)").click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('Frozen on')", timeout=60000)
    text = S(pg, "s.ws.report.doc.text")
    assert "## What changed in" in text and "38.46" in text and first in text
    pg.locator(".wc-report").click()
    pg.locator(".menu.ctx button", has_text="Computed again each time (live)").click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('| from 38.46, to 39.24]]')")


def _why(pg):
    return pg.get_attribute(".investigate .inv-wc", "data-why")


def test_iv2_one_what_changed_button_in_every_state_greyed_with_why(pg):
    """IV2: one *What changed?* in the Investigate panel's head, in every state - greyed with what to do first (two
    cursors, a time plot, a span not shown yet); on the whole stage *Back to the plots* keeps the answer beside them, the
    cursors are moved there, and the same button asks about the new span."""
    open_files(pg, "heavy_payload.csv")
    pg.locator(".sig").filter(has=pg.get_by_text("Roll", exact=True)).first.click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.some(x => x.sig.endsWith('/Roll'))")
    pg.evaluate("window.__sv.setState({ panel: 'investigate', panelChosen: true, cursor: { on: false, dual: false, t1: null, t2: null } })")
    pg.wait_for_selector(".investigate .inv-wc")
    assert _why(pg) == "wcWhyCursors" and pg.get_attribute(".investigate .inv-wc", "aria-disabled") == "true"
    assert "two cursors" in pg.inner_text(".inv-wc-why")                   # the reason in words, not only on hover
    pg.click(".investigate .inv-wc", force=True)                            # greyed: says why, opens nothing
    assert "two cursors" in toast_text(pg)
    assert S(pg, "s.whatChanged") is None
    # the cursors are times: a tab with no time plot cannot take them
    pg.evaluate("""(() => { const s = window.__sv.state(); const ws = structuredClone(s.ws);
      ws.tabs.find(t => t.id === ws.activeTab).plots.forEach(p => p.mode = 'xy'); window.__sv.setState({ ws }); })()""")
    pg.wait_for_function("document.querySelector('.investigate .inv-wc').dataset.why === 'wcWhyNotTime'")
    pg.evaluate("""(() => { const s = window.__sv.state(); const ws = structuredClone(s.ws);
      ws.tabs.find(t => t.id === ws.activeTab).plots.forEach(p => delete p.mode); window.__sv.setState({ ws }); })()""")
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 38.46, t2: 39.24, active: 1 } })")
    pg.wait_for_function("document.querySelector('.investigate .inv-wc').dataset.why === ''")
    pg.click(".investigate .inv-wc")
    pg.wait_for_function("window.__sv.state().whatChanged && window.__sv.state().whatChanged.a === 38.46")
    pg.wait_for_selector(".page.investigate .wc-section")                   # the answer on the whole stage
    assert _why(pg) == "wcWhyShown" and pg.locator(".inv-wc-why").count() == 0
    pg.click(".wc-back")                                                    # back to the plots, the answer kept beside
    pg.wait_for_selector(".side.investigate .wc-section")
    assert pg.locator(".plot").count() >= 1 and S(pg, "s.whatChanged.a") == 38.46 and pg.locator(".wc-back").count() == 0
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, t1: 62.5, t2: 63.5 } })")
    pg.wait_for_function("document.querySelector('.investigate .inv-wc').dataset.why === ''")
    pg.click(".investigate .inv-wc")
    pg.wait_for_function("window.__sv.state().whatChanged.a === 62.5")
    pg.wait_for_selector(".page.investigate .wc-section")                   # a new answer: on the whole stage again
    pg.locator(".wc-head .wc-close").click()
    pg.wait_for_function("window.__sv.state().whatChanged === null")
    assert _why(pg) == "" and pg.locator(".investigate .inv-wc").is_visible()


def test_iv2_one_file_of_a_joined_recording(pg):
    """IV2: two files joined into one recording; What changed? looks at the file the event is in by default - that file's
    signals only, the line above the list naming it - may look at the whole recording, and may compare with the other
    file of the same joined recording. The joined recording stays as it is (the choice is local)."""
    _split_flight(pg)
    open_files(pg, "flight7_att.csv", "flight7_motors.csv")
    pg.locator(".sig").filter(has=pg.get_by_text("Roll", exact=True)).first.click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 38.46, t2: 39.24, active: 1 } })")
    span_action(pg, "What changed?")
    pg.wait_for_selector(".wc-join", timeout=20000)
    pg.click(".wc-join-btn")
    # IV4: the Join offer asks - one recording, in parts: the Join dialog with both files ticked
    pg.locator(".toast", has_text="look like they go together").locator("button", has_text="One recording, in parts").click()
    pg.locator("[data-testid=join-go]").click()
    pg.wait_for_function("window.__sv.state().runs.some(r => r.format === 'group')", timeout=30000)
    gid = S(pg, "s.runs.find(r => r.format === 'group').id")
    att = S(pg, "s.runs.find(r => r.name === 'flight7_att.csv').id")
    mot = S(pg, "s.runs.find(r => r.name === 'flight7_motors.csv').id")
    pg.wait_for_function(f"document.querySelector('.wc-header') && document.querySelector('.wc-header').dataset.rec === '{gid}'", timeout=30000)
    groups = S(pg, f"s.runs.find(r => r.id === '{gid}').group.members")
    # a new What changed: by default the FILE the event is in
    pg.locator(".wc-head .wc-close").click()
    pg.wait_for_function("window.__sv.state().whatChanged === null")
    pg.click(".investigate .inv-wc")
    pg.wait_for_function(f"document.querySelector('.wc-header') && document.querySelector('.wc-header').dataset.rec === '{att}'", timeout=30000)
    opts = pg.locator(".wc-rec option").evaluate_all("os => os.map(o => [o.value, o.dataset.of, o.textContent])")
    assert [o[0] for o in opts] == [gid, att, mot] and [o[1] for o in opts] == ["", gid, gid]
    assert "whole recording" in opts[0][2] and "(the event is here)" in opts[1][2]
    assert pg.get_attribute(".wc-files", "data-files") == att and "flight7_att.csv" in pg.inner_text(".wc-files")
    assert "of this file" in pg.locator(".wc-scope option:checked").inner_text()
    pg.wait_for_selector(".wc-chead")
    _all_open(pg)
    cols = {"Mode", "Alt", "DesRoll", "Roll", "Pitch"}
    names = [x.strip() for x in pg.locator(".wc-row .wc-name").all_inner_texts()]
    assert names and set(names) <= cols and "Wind" not in names                    # that file's signals only
    n = int(pg.get_attribute(".wc-tally", "data-total"))
    assert n == S(pg, f"s.runs.find(r => r.id === '{att}').signals.length")
    assert all(k.startswith(att + "/") or k.startswith(gid + "/") for k in S(pg, "Object.keys(s.changeMarks || {})"))
    # compare with the other file of the same joined recording
    assert S(pg, "[...document.querySelectorAll('.wc-cmp option')].map(o => o.value)") == ["", mot]
    pg.select_option(".wc-cmp", mot)
    pg.wait_for_selector(".wc-cmpcol")
    assert pg.get_attribute(".wc-files", "data-files") == f"{att}|{mot}"
    # the whole recording: every file again
    pg.select_option(".wc-rec", gid)
    pg.wait_for_function(f"document.querySelector('.wc-header')?.dataset.rec === '{gid}'", timeout=30000)
    assert pg.get_attribute(".wc-files", "data-files") == f"{att}|{mot}" and pg.locator(".wc-cmp").count() == 0   # nothing apart from it to compare with
    pg.wait_for_function("document.querySelector('.wc-tally') && document.querySelector('.wc-tally').dataset.total === '13'", timeout=30000)
    # the links and the groups were not touched
    assert S(pg, f"s.runs.find(r => r.id === '{gid}').group.members") == groups
