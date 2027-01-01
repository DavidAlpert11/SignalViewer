"""N16: the guidance-navigation-control chain end to end - the example's *End to end* find opens a tab per stage, each
element titled with its status; the toast opens the ready report *End to end*, whose final table
names each planted fault in its stage; Settings carry the chain's bounds; Name your signals builds such a recording.

    python -m pytest tests/e2e/test_chain.py -q
"""
import time

import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import Error as pg_error  # noqa: E402
from test_features import edit_report, S, env, found_chip, open_example, pg  # noqa: E402,F401
from test_report_doc import preview_has  # noqa: E402


def no_written_report(pg):
    """EX: the example opens with a written report of its own, and a ready report never takes a written one's place -
    these tests are about the ready report *End to end*, so the example's is put aside first."""
    pg.wait_for_function("!!window.__sv.state().ws.report?.doc?.text", timeout=30000)
    pg.evaluate("window.__sv.state().commit(ws => { const { doc, ...rest } = ws.report; ws.report = rest; return ws; })")


def test_end_to_end_tabs_and_the_report_with_its_final_table(pg):
    open_example(pg, "gncEndToEnd")
    no_written_report(pg)
    chip = found_chip(pg, "gnc")
    assert "7 stages" in chip.inner_text()
    chip.click()
    # a tab per stage, named with its status mark; the model's data has no time plot (it is in the report)
    pg.wait_for_function("['✖ Physics model', '✖ Sensors', '✖ Guidance', '✖ Control', '✔ Actuators (servos)', '◐ Mixer']"
                         ".every(n => window.__sv.state().ws.tabs.some(t => t.name === n))", timeout=150000)
    # WA-5: in the order a run is checked - the map first and on screen, the model's own soundness last
    pg.wait_for_function("(() => { const s = window.__sv.state(); return s.ws.tabs.find(t => t.id === s.ws.activeTab).name === 'Map'; })()", timeout=150000)
    order = S(pg, "s.ws.tabs.map(t => t.name)")
    at = [order.index(n) for n in ("Map", "✖ Navigation check", "✖ Sensors", "✖ Guidance", "✖ Control", "✖ Physics model")]
    assert at == sorted(at), order
    titles = S(pg, "s.ws.tabs.find(t => t.name === '✖ Control').plots.map(p => p.title)")
    assert "✖ ctrl.q · rate" in titles and "✔ ctrl.p · rate" in titles, titles
    # the command dashed under its response, the mode a lane over the plots
    q = S(pg, "s.ws.tabs.find(t => t.name === '✖ Control').plots.find(p => p.title.includes('ctrl.q'))")
    assert [x["sig"].split("/", 1)[1] for x in q["signals"]] == ["ctrl.q", "ctrl.q_cmd"] and q["signals"][1].get("lineStyle") == "dash"
    assert S(pg, "s.ws.tabs.find(t => t.name === '✖ Control').sharedStates[0]").endswith("/mode")
    # (the message stays 4 s: read and pressed in one go, or a busy machine finds it gone)
    said = pg.wait_for_function("""() => { const x = [...document.querySelectorAll('.toast')].find(e => e.innerText.includes('The recording was checked'));
        const b = x && [...x.querySelectorAll('button')].find(e => e.innerText.includes('The report with the final table')); if (!b) return null; const said = x.innerText; b.click(); return said; }""", timeout=150000).json_value()
    assert "errors" not in said, said                                      # what was found is said over the tabs, from one list
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('[[chain table]]')", timeout=20000)
    text = S(pg, "s.ws.report.doc.text")
    assert text.index("[[chain navigation]]") < text.index("[[chain mixer]]") < text.index("[[chain sixdof]]") < text.index("[[chain table]]")      # WA-13: the 6-DOF last
    preview_has(pg, "Which part is off or limited - observations", "Observed: 7 off", "Cnβ &gt; 0", "bias 8.00",
                "waypoint 3 passed 150 m away", "a V-tail mixer", "moves at most 30.0/s", "2 different command chains",
                timeout=90000)                              # End to end's first preview takes ~40 s; under load more

    # AF2: the icon chosen on the map judges the chain - End to end sends its kind, as [[profile X]] does in a report
    assert S(pg, "s.ws.tabs.flatMap(t => t.plots.flatMap(p => p.objects || [])).length") > 0
    pg.evaluate("window.__sv.state().commit(ws => { ws.tabs.forEach(t => t.plots.forEach(p => (p.objects || []).forEach(o => { o.kind = 'drone'; }))); return ws; })")
    pg.locator(".areas button[data-area=report]").click()          # Report again: back to the plots
    pg.evaluate("window.__sv.setState({ foundDone: [], panel: 'data' })")   # the used chip offered again, in the Data panel
    with pg.expect_request(lambda r: r.url.endswith("/api/chain") and '"profile":"drone"' in (r.post_data or "")):
        found_chip(pg, "gnc").click()

def test_settings_have_the_chains_bounds_and_the_guide_its_rows(pg):
    pg.locator(".topbar .menubar-btn", has_text="Help").click()
    pg.locator(".menu.ctx button[data-cmd='naming']", has_text="Name your signals").first.click()
    pg.locator(".dialog.naming").wait_for()
    for r in ("sixdof", "sensors", "loops", "rates", "servos", "mixer"):
        assert pg.locator(f".naming-row.naming-{r}").count() == 1, r
    pg.locator(".naming-end-to-end").click()
    head = pg.locator(".dialog.naming pre.naming-header").inner_text()
    assert "gdn.spd_weight" in head and "mix.thrust" in head and "6dof.alpha" in head, head[:400]
    pg.keyboard.press("Escape")
    assert S(pg, "s.autoEvents.wpRadius") == 50 and S(pg, "s.autoEvents.alphaMax") == 20


def _answer(pg, value):
    d = pg.locator(".dialog.small")
    d.wait_for()
    d.locator("input, textarea").first.fill(value)
    d.locator(".btn.primary").click()
    pg.wait_for_function("!window.__sv.state().promptDialog")


def test_a_person_who_went_to_another_tab_meanwhile_is_not_brought_back(pg):
    """Found by GitHub's slow machines (2026-12-28): the check's tabs were still being made, a person went to the recording's own map, and was thrown to *Map*."""
    open_example(pg, "gncEndToEnd")

    def late(route):
        time.sleep(0.4)
        route.continue_()
    pg.route("**/api/derived", late)                                       # each made signal a little later
    found_chip(pg, "gnc").click()
    pg.wait_for_function("window.__sv.state().ws.tabs.some((t) => t.check === 'map')", timeout=150000)
    own = S(pg, "s.ws.tabs[0].id")
    assert not S(pg, "s.ws.tabs.some((t) => t.check === 'navigation')")
    pg.evaluate("(() => { const s = window.__sv.state(); window.__sv.setState({ ws: { ...s.ws, activeTab: s.ws.tabs[0].id } }); })()")
    pg.wait_for_function("(() => { const s = window.__sv.state(); return ['navigation', 'sensors', 'control'].every((c) => s.ws.tabs.some((t) => t.check === c)) && s.busy === 0; })()", timeout=90000)
    pg.wait_for_timeout(1000)
    assert S(pg, "s.ws.activeTab") == own


def test_a_chip_pressed_before_the_examples_views_are_there_draws_after_them(pg):
    """On a slow computer the chip is there before the example's own tabs: the map drawn early went into the view they replaced - every
    object twice on the example's map, and no *Map*."""
    held = []
    pg.route("**/api/templates/bind", lambda r: held.append(r))
    open_example(pg, "gncEndToEnd")
    pg.locator(".empty-map, .found-chip.found-gnc").first.click()      # (the example still lays out: offered in the empty plot)
    pg.wait_for_timeout(1500)
    assert held and not S(pg, "s.ws.tabs.some(t => t.plots.some(p => p.objects?.length))")
    for r in held:
        r.continue_()
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.check === 'map' && t.plots.some(p => p.objects?.length))", timeout=150000)
    twice = "s.ws.tabs.flatMap(t => t.plots).filter(p => p.objects?.length && new Set(p.objects.map(o => o.lat)).size < p.objects.length).length"
    assert S(pg, twice) == 0


def test_the_fall_to_the_ground_the_shadow_impact_and_marked_findings(pg):
    """N16b / N16c: the example ends in the air - End to end does not draw its fall by itself, Tools does when asked; the map's ⋯ ▸
    *Where it would come down* draws its points, which move with the time; an event marked ☆ is a
    finding the ready report lists; the report's panels are sized by dragging the lines between them"""
    open_example(pg, "gncEndToEnd")
    found_chip(pg, "gnc").click()
    pg.wait_for_function("Object.keys(window.__sv.state().chainOf).length && document.querySelector('.run-answer') && window.__sv.state().busy === 0 && !document.querySelector('.job')", timeout=150000)
    pg.wait_for_timeout(1500)
    shown = "s.ws.tabs.flatMap(t => t.plots).flatMap(p => p.objects || []).map(o => o.name)"
    assert not any("ground" in n for n in S(pg, shown))                    # a prediction nobody recorded: neither drawn nor listed
    assert not S(pg, "s.runs.some(r => r.format === 'derived' && r.signals.some(x => x.name.includes('fall.')))")
    pg.evaluate("(() => { const s = window.__sv.state(); window.__sv.setState({ ws: { ...s.ws, activeTab: s.ws.tabs[0].id } }); })()")     # the example's own map has the truth
    pg.wait_for_selector(".plot.active .map-more-btn, .map-more-btn", timeout=90000)
    for left in (2, 1, 0):                              # (the tab was just changed: the menu may open on the map that is leaving, and go with it)
        if not pg.locator(".map-more-pop").count():
            pg.locator(".map-more-btn").first.click()
        try:
            pg.locator(".map-more-pop .map-fall").click(timeout=30000)
            break
        except pg_error:
            if not left:
                raise
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.plots.some(p => (p.objects || []).some(o => o.name === '6dof · to the ground' && !o.hidden)))", timeout=60000)
    pg.locator(".map-more-pop .map-fall").wait_for(state="detached")
    pg.keyboard.press("Escape")
    fall = S(pg, "s.runs.find(r => r.format === 'derived').signals.filter(x => x.name.includes('fall.')).map(x => x.name)")
    assert any(n.endswith(".alt") for n in fall), fall
    # from the cursor, and the shadow
    tab = S(pg, "s.ws.tabs.findIndex(t => t.plots.some(p => p.mode === 'geo' || p.mode === '3d'))")
    pg.evaluate(f"window.__sv.setState(s => ({{ ws: {{ ...s.ws, activeTab: s.ws.tabs[{tab}].id }}, cursor: {{ ...s.cursor, on: true, t1: 120 }} }}))")
    plot = pg.locator(".plot").filter(has=pg.locator(".plot-more")).first
    plot.locator(".plot-more").click()
    pg.get_by_text("Where it would come down, from now").first.click()
    pg.wait_for_function("(window.__svComesDown || []).some((x) => x.k >= 0 && x.cross.show)", timeout=60000)
    pg.locator(".map-dock", has_text="Where it would come down").first.wait_for(timeout=10000)      # (a chip on a small map)
    assert not S(pg, "s.ws.tabs.some(t => t.name === 'If it fell now')")       # on the map only: no plot of its own
    # an event marked as a finding, then the ready report lists it
    pg.evaluate("window.__sv.setState({ panel: 'log' })")
    pg.locator(".log-tabs [data-tab='events']").click()
    pg.locator(".log-list .log-mark").first.wait_for(timeout=30000)
    before = S(pg, "(s.ws.notes || []).length")
    pg.locator(".log-list .log-mark").first.click()
    pg.wait_for_function("n => (window.__sv.state().ws.notes || []).length === n + 1 && window.__sv.state().ws.notes.at(-1).status === 'open'", arg=before)
    pg.locator(".log-mark-all").click()
    pg.wait_for_function("n => (window.__sv.state().ws.notes || []).length > n + 1", arg=before)
    pg.locator(".areas button[data-area=report]").click()
    edit_report(pg)                                                  # the example wrote a report: read first, the library beside the editor
    pg.wait_for_selector(".rd-parts .rd-cat-chain", timeout=60000)
    pg.locator(".rd-ready .rd-lib-item", has_text="End to end").click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('[[findings]]')", timeout=20000)
    preview_has(pg, "The events marked as findings", "the recording ends in the air at 240", timeout=120000)
    # the panels: drag the line between the library and the text
    body = pg.locator(".rd-body")
    lib0 = pg.locator(".rd-lib").bounding_box()["width"]
    line = pg.locator(".rd-split-lib").bounding_box()
    pg.mouse.move(line["x"] + 3, line["y"] + 200); pg.mouse.down(); pg.mouse.move(line["x"] + 120, line["y"] + 200, steps=5); pg.mouse.up()
    assert pg.locator(".rd-lib").bounding_box()["width"] == pytest.approx(lib0 + 117, abs=8)
    pg.locator(".rd-split-ed").focus()
    pg.keyboard.press("ArrowRight")
    assert "fr" in (body.get_attribute("style") or "")
    pg.locator(".rd-split-lib").dblclick()
    assert pg.locator(".rd-lib").bounding_box()["width"] == pytest.approx(lib0, abs=3)


def test_an_inspection_mission_the_structure_on_the_map_and_the_mission_in_the_report(pg):
    """IN1-IN4: the bridge example - End to end adds the site file's bodies and points to the maps (once), the ready
    report has the Mission stage and, with the simulation and the test open, The model against reality."""
    open_example(pg, "bridgeInspection")
    no_written_report(pg)
    chip = found_chip(pg, "gnc")
    chip.click()
    pg.wait_for_function("(window.__sv.state().ws.places || []).length === 38", timeout=150000)
    places = S(pg, "s.ws.places")
    bodies = [p for p in places if p["kind"] == "area"]
    assert sorted(b["name"] for b in bodies) == ["Deck", "East abutment", "Pier 1", "Pier 2", "West abutment"]
    assert all(b.get("hidden") for b in bodies)                    # IN9: the site's 3D model is what is drawn; the bodies are the checks'
    model = next(p for p in places if p.get("model"))
    assert model["name"] == "Bridge (model)" and model["model"]["file"].endswith("bridge.obj")
    deck = next(b for b in bodies if b["name"] == "Deck")
    assert deck["top"] == 30 and deck["alt"] == 28 and "alt" not in next(b for b in bodies if b["name"] == "Pier 1")
    assert sum(1 for p in places if p["kind"] == "point" and p.get("icon") == "camera") == 32
    toast = pg.locator(".toast", has_text="The recording was checked").first
    toast.wait_for(timeout=150000)
    # IN6: the mission's coverage and clearance as signals, in a tab of their own, the coverage with its limit
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.name.startsWith('Mission'))", timeout=20000)
    mt = S(pg, "s.ws.tabs.find(t => t.name.startsWith('Mission'))")
    sigs = [x["sig"] for p in mt["plots"] for x in p["signals"]]
    assert any(x.endswith("mission.coverage") for x in sigs) and any(x.endswith("mission.clearance") for x in sigs)
    cov = next(x for p in mt["plots"] for x in p["signals"] if x["sig"].endswith("mission.coverage"))
    assert cov["limits"]["lo"] == 90
    toast.locator("button", has_text="The report with the final table").click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('[[chain mission | of ')", timeout=20000)
    text = S(pg, "s.ws.report.doc.text")
    # RG8: two recordings (the simulation, the test) - each its own section with its stages, then their comparison and
    # the model against reality
    import re
    first = re.search(r"\[\[chain mission \| of ([^\]]+)\]\]", text).group(1)
    order = ["[[chain mixer | of %s]]" % first, "[[chain mission | of %s]]" % first, "[[chain table | of %s]]" % first,
             "[[chain scenarios", "[[chain fidelity", "[[chain identify"]
    assert [text.index(x) for x in order] == sorted(text.index(x) for x in order), text[:600]
    preview_has(pg, "points to inspect", "believes it inspected", "is taken as the model", "What to check in the model", "Factor on the model", "How the stages were checked", "The structure and the path in 3D",
                timeout=90000)   # End to end's first preview takes ~40 s with its marked events (GN10); under load more
    assert len(S(pg, "s.ws.places")) == 38
    # the structure extruded on the 3D map End to end made (its tab chosen once End to end has finished opening tabs)
    pg.evaluate("window.__sv.setState(s => ({ panel: 'data', ws: { ...s.ws, activeTab: s.ws.tabs.filter(t => t.name === 'Map').pop().id } }))")
    pg.wait_for_function("(window.__svModelsDrawn || []).includes('Bridge (model)')", timeout=150000)
    assert pg.evaluate("window.__svBodiesDrawn") == []             # hidden: inside the model
    # the bodies shown again (their eye in the Places panel): extruded beside the model
    pg.evaluate("window.__sv.setState(s => ({ ws: { ...s.ws, places: s.ws.places.map(p => ({ ...p, hidden: false })) } }))")
    pg.wait_for_function("(window.__svBodiesDrawn || []).includes('Deck')", timeout=60000)
    assert sorted(pg.evaluate("window.__svBodiesDrawn")) == ["Deck", "East abutment", "Pier 1", "Pier 2", "West abutment"]
