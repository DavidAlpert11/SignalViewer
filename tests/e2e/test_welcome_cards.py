"""W1 (2026-11-13): the welcome screen's example cards show a picture (per theme, language-neutral), the title
and line under it; 3 columns on a wide window, 2 at 1280, 1 on a narrow one; a missing picture falls back to the
icon card; the pictures are files (not inlined), loaded lazily, their place reserved.
EX (2026-12-09): six cards, one per area of the app; Help -> Examples holds every example in six groups; an
example of recordings opens on its own layout (tabs, objects, the written report) and its line leads through the
work in two to four steps, ending in the report.
SX11 (2026-12-13): examples in front - the gallery by area in the main column (six to start with, all, or one
area's), the recent list beside it: five, the rest behind "more".
FD-1 (2026-12-22): the generic card first (a pump on a test bench), Signals before Flight logs; the ways into Sweeps
are one line of links under the examples, Continue only when a study was left there; Name your signals under them."""
import json

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import edit_report, S, env, pg, open_example  # noqa: E402,F401
from test_report_doc import preview_has  # noqa: E402


# EX: the six cards (frontend/src/exampleTasks.ts FEATURED) and Help -> Examples (EXAMPLE_TASKS; the groups' order is
# the server's EXAMPLE_SETS), by the labels in i18n/welcome.ts
CARDS = ["bench", "ardupilot", "simVsFlight", "investigate", "reportDemo", "sweepAssumptions"]
MENU = [("First look", ["a flight log, start to finish", "a pump on a test bench"]),
        ("A model against its requirements and reality", ["a simulation against its requirements",
                                                          "homework - a second-order step, simulated and measured",
                                                          "a model against its flight",
                                                          "guidance, control and navigation - end to end",
                                                          "one simulation in five files, three scenarios",
                                                          "a bridge inspection - simulation and field test",
                                                          "exterior ballistics - a model against a firing (lecture)"]),
        ("Find what went wrong", ["a fault in one of three flights", "an engine on a dyno", "two runs, one parameter changed - where did they part?",
                                  "two runs, one went wrong - the account of how they parted"]),
        ("Bytes, messages and buses", ["a serial link, from bytes to signals", "a GPS receiver under a bridge", "a CAN bus with its DBC"]),
        ("Reports", ["a report and its template"]),
        ("Many runs (Sweeps)", ["the settings that meet the limits in every scenario", "a tuning and its working assumptions",
                                "a folder of recordings, a row each", "a smart sweep on your PC", "an envelope run round after round"])]


def _cols(pg):
    return pg.evaluate("getComputedStyle(document.querySelector('.examples-line')).gridTemplateColumns.split(' ').length")


def _pictures_loaded(pg):
    pg.wait_for_function("""[...document.querySelectorAll('.ex-card.pic img')].every((i) => i.complete && i.naturalWidth === 480)""")


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_cards_show_their_picture_in_each_theme(pg, theme):
    pg.evaluate(f"window.__sv.setState({{ theme: '{theme}' }})")
    pg.wait_for_selector(".ex-card.pic img")
    srcs = pg.eval_on_selector_all(".ex-card.pic img", "els => els.map((e) => e.getAttribute('src'))")
    assert [s.split("/")[1].split(".")[0] for s in srcs] == CARDS, srcs      # every card has its picture
    assert srcs and all(s.startswith("examples/") and s.endswith(f".{theme}.webp") for s in srcs)   # files, not data: URIs
    for img in pg.locator(".ex-card.pic img").all():
        img.scroll_into_view_if_needed()
    _pictures_loaded(pg)
    assert all(pg.eval_on_selector_all(".ex-card.pic img", "els => els.map((e) => e.loading === 'lazy' && !!e.alt)"))
    # owner, 2026-12-14: every card of the gallery has its picture, not only the six of Start here
    pg.click(".ex-filter[data-area='all']")
    pg.wait_for_function("document.querySelectorAll('.examples-line .ex-card').length === 22")
    for img in pg.locator(".ex-card.pic img").all():
        img.scroll_into_view_if_needed()
    pg.wait_for_function("document.querySelectorAll('.examples-line .ex-card.pic img').length === 22")
    _pictures_loaded(pg)
    # the title stays real text in the button (the other e2e files click the cards by it)
    assert pg.locator(".examples-line button", has_text="a fault in one of three flights").count() == 1


def test_columns_follow_the_window(pg):
    """SX11: three across beside the recent list, the list under them below 1100 px, two below 900, one below 720."""
    pg.set_viewport_size({"width": 1920, "height": 1080})
    pg.wait_for_selector(".ex-card.pic")
    assert _cols(pg) == 3
    pg.set_viewport_size({"width": 1280, "height": 900})
    pg.wait_for_function("getComputedStyle(document.querySelector('.examples-line')).gridTemplateColumns.split(' ').length === 3")
    side, main = pg.locator(".welcome-side").bounding_box(), pg.locator(".welcome-main").bounding_box()
    assert side["x"] > main["x"] + main["width"] - 1                   # the list beside the examples
    pg.set_viewport_size({"width": 1000, "height": 720})
    pg.wait_for_function("document.querySelector('.welcome-side').getBoundingClientRect().top > document.querySelector('.examples-line').getBoundingClientRect().bottom")
    pg.set_viewport_size({"width": 850, "height": 720})
    pg.wait_for_function("getComputedStyle(document.querySelector('.examples-line')).gridTemplateColumns.split(' ').length === 2")
    pg.set_viewport_size({"width": 600, "height": 720})
    pg.wait_for_function("getComputedStyle(document.querySelector('.examples-line')).gridTemplateColumns.split(' ').length === 1")


def test_the_gallery_by_area(pg):
    """SX11: *Start here* (the six) first; *All* every example, the six first; an area its own; a card opens its
    example from any filter."""
    pg.wait_for_selector(".ex-filter[data-area='featured'][aria-pressed='true']")
    assert pg.locator(".examples-line .ex-card").count() == 6
    names = "els => els.map((e) => e.dataset.area)"
    assert pg.locator(".ex-filter").evaluate_all(names) == ["featured", "all"]                  # H: six cards need no seven filters
    pg.click(".ex-filter[data-area='all']")
    pg.wait_for_function("document.querySelectorAll('.examples-line .ex-card').length === 22")
    areas = pg.locator(".ex-filter").evaluate_all(names)
    assert areas == ["featured", "all", "signals", "flight", "messages", "sweeps", "reports"], areas
    cards = pg.locator(".examples-line .ex-card").evaluate_all("els => els.map((c) => c.dataset.example)")
    assert cards[:6] == CARDS and len(set(cards)) == 22
    pg.click(".ex-filter[data-area='messages']")
    pg.wait_for_function("document.querySelectorAll('.examples-line .ex-card').length === 3")
    assert pg.locator(".examples-line .ex-card").evaluate_all("els => els.map((c) => c.dataset.example)") == ["serialLink", "gpsNmea", "canBus"]
    # owner, 2026-12-14: every card has its picture (the icon only when one fails to load - see the 404 test)
    pg.wait_for_function("document.querySelectorAll('.examples-line .ex-card.pic img').length === 3")
    assert "3" in pg.locator(".ex-filter[data-area='messages']").inner_text()
    pg.click(".ex-filter[data-area='sweeps']")
    pg.locator(".ex-card[data-example='sweepTable']").click()
    pg.wait_for_function("window.__sv.state().area === 'sweeps'")
    pg.wait_for_function("window.__svSweeps.idle() && window.__svSweeps.doc()?.view.step === 'results'")


def test_the_three_ways_into_sweeps(pg):
    """SX11: Run my program opens Sweeps' start screen (H1); I have results opens the picker
    there. FD-1: one line of links under the examples (and under them Name your signals); Continue is offered only
    when Sweeps has a study to continue."""
    pg.wait_for_selector(".sweeps-path")
    left = pg.evaluate("fetch('/api/sweep/autosave').then((r) => r.json()).then((d) => !!d.state && (!!d.state.studyFile || (d.state.studies || []).length > 0))")
    want = (["continue"] if left else []) + ["have", "run"]
    pg.wait_for_function(f"JSON.stringify([...document.querySelectorAll('.sweeps-path')].map((e) => e.dataset.path)) === '{json.dumps(want, separators=(',', ':'))}'")
    below = pg.evaluate("""(() => { const y = (s) => document.querySelector(s).getBoundingClientRect().top;
      return y('.welcome-sweeps') > y('.examples-line') && y('.welcome-main .know-naming') > y('.examples-line'); })()""")
    assert below                                                       # the examples come first
    assert pg.locator(".welcome-side .know-naming").count() == 0 and pg.locator(".welcome-side .know-caps").count() == 1
    assert pg.locator(".ex-filter").evaluate_all("els => els.map((e) => e.dataset.area)") == ["featured", "all"]
    pg.click(".sweeps-path[data-path='run']")
    pg.wait_for_function("window.__sv.state().area === 'sweeps'")
    pg.wait_for_selector(".sw-welcome .ss-line")                       # H1: where a line that works is pasted
    pg.evaluate("window.__sv.setState({ area: 'recordings' })")
    pg.click(".sweeps-path[data-path='have']")
    pg.wait_for_function("window.__sv.state().area === 'sweeps'")
    pg.wait_for_selector(".dialog")                                   # the picker: a file or a folder
    pg.keyboard.press("Escape")


def test_recent_is_five_then_more(pg):
    """SX11: files and sessions in one list, five shown; *N more* shows the rest, *Fewer* folds them again."""
    items = [{"path": f"/data/run_{i}.csv", "name": f"run_{i}.csv", "folder": "/data", "kind": "file", "exists": True} for i in range(6)]
    items.append({"path": "/data/s.svsession", "name": "s.svsession", "folder": "/data", "kind": "session", "exists": True})
    pg.wait_for_selector(".ex-card")
    pg.evaluate("r => window.__sv.setState({ recent: r })", items)
    pg.wait_for_function("document.querySelectorAll('.recent-row').length === 5")
    more = pg.locator(".recent-more")
    assert more.inner_text().strip() == "2 more"
    more.click()
    pg.wait_for_function("document.querySelectorAll('.recent-row').length === 7")
    assert pg.locator(".recent-row[data-kind='session'] [aria-label='With new files…']").count() == 1
    pg.click(".recent-more")
    pg.wait_for_function("document.querySelectorAll('.recent-row').length === 5")


def test_hebrew_is_mirrored_and_pictures_stay(pg):
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    pg.wait_for_function("document.documentElement.dir === 'rtl'")
    first = pg.locator(".ex-card").first.bounding_box()
    second = pg.locator(".ex-card").nth(1).bounding_box()
    assert first["x"] > second["x"]                                    # the first card on the right
    assert pg.locator(".ex-card").count() == 6
    # the Hebrew words arrive with their own chunk (UR23): wait for the end state, the pictures named in Hebrew
    pg.wait_for_function("[...document.querySelectorAll('.ex-card.pic img')].every((e) => /[\\u0590-\\u05FF]/.test(e.alt))")


def test_a_missing_picture_falls_back_to_the_icon_card(pg):
    pg.route("**/examples/investigate.*.webp", lambda r: r.fulfill(status=404, body=""))
    pg.reload()
    pg.wait_for_selector(".ex-card[data-example='investigate']")
    pg.wait_for_selector(".ex-card[data-example='investigate'].tile .ex-tile svg")
    assert pg.locator(".ex-card[data-example='ardupilot'].pic img").count() == 1


def test_the_picture_space_is_reserved(pg):
    pg.wait_for_selector(".ex-card.pic .ex-pic")
    h = pg.eval_on_selector(".ex-card.pic .ex-pic", "e => { const r = e.getBoundingClientRect(); return r.height / r.width; }")
    assert abs(h - 9 / 16) < 0.02


def _examples_menu(pg, help_="Help", examples="Examples"):
    pg.locator(".topbar .menubar-btn", has_text=help_).click()
    pg.locator(".menu.ctx button", has_text=examples).click()
    pg.wait_for_selector(".menu.ctx.sub button")
    # FI 14: each group a role=group named by its title (a screen reader says it), its items under it
    return pg.locator(".menu.ctx.sub .menu-group").evaluate_all("""els => els.map((g) => [document.getElementById(g.getAttribute('aria-labelledby')).innerText.trim(),
      [...g.querySelectorAll('button')].map((b) => b.innerText.trim())])""")


def test_every_area_has_its_demo(pg):
    """EX (owner, 2026-12-09: orderly examples by the app's abilities): six cards in one grid, one per area; every
    example in Help -> Examples - under six headings (disabled), the cards' own among them, in the
    order of the work: a first look, a model, a fault, bytes, reports, many runs. The sweep example opens the table
    with its question answered."""
    pg.wait_for_selector(".examples-line .ex-card")
    cards = pg.locator(".examples-line .ex-card").evaluate_all("els => els.map((c) => c.dataset.example)")
    assert cards == CARDS, cards
    titles = [x.strip().lower() for x in pg.locator(".examples-line .ex-card .ex-title").all_inner_texts()]   # (shown with a capital)
    assert titles == ["a pump on a test bench", "a flight log, start to finish", "a model against its flight",
                      "a fault in one of three flights", "a report and its template", "a tuning and its working assumptions"], titles
    assert pg.locator(".examples-group").count() == 0                     # one level: no groups to read
    pg.click(".ex-filter[data-area='all']")
    assert "Help ▸ Examples" in pg.locator(".examples-more").inner_text()
    groups = [(h, xs) for h, xs in _examples_menu(pg)]
    assert groups == MENU, groups
    assert sum(len(g[1]) for g in groups) == 22 and len(groups) == 6
    pg.keyboard.press("Escape")
    open_example(pg, "sweepTable")
    pg.wait_for_function("window.__sv.state().area === 'sweeps'")
    pg.wait_for_selector(".sw-step-btn[data-step='results']")
    pg.wait_for_function("window.__svSweeps.idle() && window.__svSweeps.doc()?.view.step === 'results'")
    pg.locator(".ck-line", has_text="at most").wait_for()                   # the question came with it
    pg.wait_for_selector(".demo-guide[data-demo='sweepTable'] .demo-next:has-text('Decide')")


def test_the_examples_menu_by_keyboard(pg):
    """FI 14: Help -> Examples with the keyboard: the menu opens with its first item focused, the arrows move (the
    group titles are passed), the arrow into the submenu focuses its first example, back returns to Examples, Enter
    opens one; the guide line's button then has the keyboard (Enter runs the step) and Esc closes the line."""
    pg.wait_for_selector(".examples-line .ex-card")
    pg.locator(".topbar .menubar-btn", has_text="Help").click()
    pg.wait_for_function("document.activeElement?.closest('.menu.ctx') && document.activeElement.getAttribute('role') === 'menuitem'")
    focused = "document.activeElement?.innerText.replace('›', '').trim()"          # (a submenu's item ends with its arrow)
    for _ in range(12):
        if pg.evaluate(focused) == "Examples":
            break
        pg.keyboard.press("ArrowDown")
    assert pg.evaluate(focused) == "Examples"
    pg.keyboard.press("ArrowRight")
    pg.wait_for_function(f"{focused} === 'a flight log, start to finish'")
    pg.keyboard.press("ArrowDown"); pg.keyboard.press("ArrowDown")        # past "First look"'s last item and the next title
    assert pg.evaluate(focused) == "a simulation against its requirements"
    pg.keyboard.press("End")
    assert pg.evaluate(focused) == MENU[-1][1][-1]
    pg.keyboard.press("ArrowLeft")
    pg.wait_for_function(f"{focused} === 'Examples' && !document.querySelector('.menu.ctx.sub')")
    pg.keyboard.press("ArrowRight")
    pg.wait_for_function(f"{focused} === 'a flight log, start to finish'")
    pg.keyboard.press("ArrowDown")
    pg.keyboard.press("Enter")                                             # a pump on a test bench
    pg.wait_for_selector(".demo-guide[data-demo='bench'] .demo-next", timeout=30000)
    pg.wait_for_function("document.activeElement?.classList.contains('demo-next')", timeout=10000)
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".demo-guide", state="detached")


def test_the_examples_menu_in_hebrew(pg):
    """The same menu in Hebrew: twenty-two entries under six headings, every one in Hebrew words; an entry opens its
    example with its line (in Hebrew)."""
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    pg.wait_for_function("document.documentElement.dir === 'rtl'")
    pg.wait_for_function("/[\\u0590-\\u05FF]/.test(document.querySelector('.examples-line .ex-card .ex-title')?.innerText || '')")
    groups = _examples_menu(pg, "עזרה", "דוגמאות")
    texts = [h for h, _ in groups] + [x for _, xs in groups for x in xs]
    assert len(groups) == 6 and len(texts) == 28, groups
    import re
    assert all(re.search("[֐-׿]", text) for text in texts), texts
    assert len(set(texts)) == 28                                           # no two alike
    pg.wait_for_function("(() => { const r = document.querySelector('.menu.ctx.sub').getBoundingClientRect(); return r.y >= 0 && r.bottom <= 900 && r.x >= 0; })()")      # the whole list on screen
    pg.locator(".menu.ctx.sub button").nth(15).click()                     # the CAN bus (the sixteenth entry)
    pg.wait_for_selector(".demo-guide[data-demo='canBus'] .demo-next", timeout=30000)
    assert re.search("[֐-׿]", pg.locator(".demo-guide .demo-text").inner_text())
    assert S(pg, "s.ws.tabs.length") == 4 and re.search("[֐-׿]", S(pg, "s.ws.tabs[0].name"))   # its Hebrew layout
    assert re.search("[֐-׿]", S(pg, "s.ws.report.doc.text.split('\\n')[0]"))


def test_the_start_page_opens_over_open_files(pg):
    """Owner (2026-11-16): after one example was open there was no way back to the others. The brand (and Ctrl+K)
    opens the start page over the open files; Back returns to them; an example opened from it replaces the page."""
    open_example(pg, "investigate")
    pg.wait_for_function("window.__sv.state().runs.length > 0")
    pg.wait_for_selector(".ex-card", state="detached")
    pg.click(".topbar .brand")
    pg.wait_for_selector(".ex-card[data-example='ardupilot']")
    pg.click(".welcome-back")
    pg.wait_for_selector(".ex-card", state="detached")
    assert pg.evaluate("window.__sv.state().runs.length") > 0          # the files stayed open
    pg.click(".topbar .brand")
    open_example(pg, "bench")
    pg.wait_for_selector(".ex-card", state="detached")
    pg.wait_for_function("window.__sv.state().startOpen === false")
    pg.wait_for_selector(".demo-guide[data-demo='bench'] .demo-next", timeout=30000)   # the example itself, in place of the page


def _open_demo(pg, ex):
    open_example(pg, ex)
    pg.wait_for_selector(f".demo-guide[data-demo='{ex}'] .demo-next", timeout=30000)


def _close_all(pg):
    pg.evaluate("""async () => { for (const r of await (await fetch('/api/runs')).json())
      if (r.format !== 'derived') await fetch('/api/runs/' + r.id, { method: 'DELETE' });
      window.__sv.setState({ runs: [] }); }""")
    pg.wait_for_selector(".ex-card[data-example='ardupilot']")


LAYOUT = """(() => { const s = window.__sv.state(), at = s.ws.tabs.find((t) => t.id === s.ws.activeTab);
  return { files: s.runs.filter((r) => r.format !== 'derived').map((r) => r.name), tabs: s.ws.tabs.map((t) => t.name), on: at.name,
           modes: at.plots.map((p) => p.mode || 'time'), report: (s.ws.report?.doc?.text || '').split(String.fromCharCode(10))[0],
           steps: document.querySelector('.demo-guide .demo-count')?.dataset.count, next: document.querySelector('.demo-guide .demo-next')?.innerText }; })()"""

# what each example of recordings opens on: its files, its tabs (the first on screen, with these plots), the title of
# its written report, the number of its steps and the first one's button
LAYOUTS = {
    "ardupilot": (["copter_flight.bin"], ["Flight", "3D", "Attitude", "Health"], ["3d", "time", "time", "time"],
                  "# A flight log, start to finish", "1/3", "Play"),
    "bench": (["pump_run_08.parquet"], ["Requirements", "One cause", "Pump curve"], None, None, "1/3", "Open Checks"),
    "servoStep": (["servo_step.mat", "process_plant.h5"], ["Step response", "Drive current", "Process: set point", "Process: disturbance"],
                  ["time", "time"], "# A simulation against its requirements", "1/3", "Open Checks"),
    "homework": (["step_sim.mat", "step_measured.csv"], ["Step response", "Simulation", "Measurement"], ["time"],
                 "# Homework: a second-order step", "1/3", "Show the step's numbers"),
    "simVsFlight": (["sim_attitude_doublets.mat", "flight_attitude_doublets.bin"],
                    ["Two clocks", "Roll doublets", "Pitch doublets", "Flight only: vibration"], ["time", "time", "time"], None, "1/3", "Align time"),
    "gncEndToEnd": (["mission_run.csv"], ["The flight", "Guidance and control", "Navigation and sensors", "6-DOF and mixer"],
                    ["3d", "att", "time", "time"], "# An autopilot's recording, checked end to end", "1/3", "Open Checks"),
    "bridgeInspection": (["sim_run.csv", "field_test.csv"],
                         ["The mission", "Navigation under the deck", "The model against the vehicle", "Camera and battery"],
                         ["3d", "geo", "time", "time"], "# A bridge inspection: the simulation and the field test", "1/3", "Show the bridge"),
    "ballistics": (["vacuum.csv", "model_nominal.csv", "radar_track.csv", "model_with_met.csv"],
                   ["Trajectory", "Side view", "Speed and drag", "Model vs measured", "Model checks"], None,
                   "# Exterior ballistics: a model checked against a firing", "1/2", "Play"),
    "investigate": (["heavy_payload.csv", "light_payload.csv", "heavy_payload_new_props.csv"], ["Three runs", "The chain (heavy run)", "The fix"],
                    ["time", "time", "time"], "# Find what went wrong: the roll in the gusts", "1/3", "What changed?"),
    "engineMap": (["dyno_sweep.csv", "runup_vibration.csv"], ["Engine map", "Run-up", "Spectrum and envelope", "Spread"],
                  ["contour"] * 4, "# An engine on a dyno: its map, and what its vibration says", "1/3", "Show the run-up"),
    "serialLink": (["link_tx_rx.csv", "link_mixed.csv", "sensor_uart.csv", "power_uart.csv", "link_tx_rx_day2.csv"],
                   ["The link's bytes", "Both ways in one signal", "Two more devices", "The next day"], ["time", "hist", "time", "hist"],
                   "# A serial link, from bytes to signals", "1/4", "Find the messages"),
    "gpsNmea": (["city_drive.nmea", "city_drive_uart.csv"], ["The drive", "Under the bridge", "Speed and course", "The serial port"],
                ["3d", "time", "time", "time"], "# A GPS receiver under a bridge", "1/3", "Check the receiver"),
    "canBus": (["vehicle.log"], ["The drive", "Wheels and brakes", "Powertrain", "Battery and temperatures"], ["3d", "time", "time", "time"],
               "# A vehicle's CAN bus, decoded with its DBC", "1/3", "Check the vehicle"),
    "reportDemo": (["mission_ref.csv", "mission_gust.csv"], ["Two runs", "Track", "Navigation in the gust", "Requirements"],
                   ["time", "time", "time"], "# Test mission: two runs, one report", "1/3", "Open the report"),
}


@pytest.mark.parametrize("ex", list(LAYOUTS))
def test_an_example_opens_on_its_own_layout(pg, ex):
    """EX: each of the fourteen examples of recordings opens its files with its own template - its tabs (and nothing
    else: no empty "Tab 1", no view made for another format), the first one on screen, the report written - and its
    line says the first step. Nothing is done before a click: no panel over the plots, no cursor, nothing playing."""
    files, tabs, modes, report, steps, nxt = LAYOUTS[ex]
    _open_demo(pg, ex)
    pg.wait_for_function("n => window.__sv.state().ws.tabs.length === n && !!window.__sv.state().ws.report?.doc?.text", arg=len(tabs), timeout=30000)
    got = pg.evaluate(LAYOUT)
    assert (got["files"], got["tabs"], got["on"], got["steps"], got["next"]) == (files, tabs, tabs[0], steps, nxt), got
    if modes:
        assert got["modes"] == modes, got
    assert got["report"].startswith("# ") and (report is None or got["report"] == report), got
    assert S(pg, "[s.panel === 'report', s.playing, s.cursor.dual, !!s.whatChanged, (s.ws.messageStreams || []).length]") == [False, False, False, False, 0]
    # every tab has something drawn: a signal or an object in each of its plots
    empty = S(pg, "s.ws.tabs.flatMap((t) => t.plots.filter((p) => !p.signals.length && !(p.objects || []).length).map((p) => t.name + ' / ' + (p.title || p.id)))")
    assert not empty, empty
    pg.click(".demo-guide button[aria-label='Close']")                  # the line goes when closed; the layout stays
    assert pg.locator(".demo-guide").count() == 0 and S(pg, "s.ws.tabs.length") == len(tabs)


def _next(pg, label):
    """The line's button, by its words - pressed."""
    btn = pg.locator(".demo-guide .demo-next")
    assert btn.inner_text() == label, btn.inner_text()
    btn.click()


def _report_filled(pg, *parts):
    """The example ends on the Report's page, the line's last text there, the written report filled from the data:
    these values / words in the page, no reference left unfilled."""
    pg.wait_for_function("window.__sv.state().panel === 'report'")
    pg.wait_for_selector(".rd .demo-guide[data-step='done']", timeout=30000)
    preview_has(pg, *parts)
    html = S(pg, "s.reportPreviewHtml")
    assert 'class="field-err"' not in html and 'class="plot"' in html
    assert pg.locator(".rd .rd-problems").count() == 0 and pg.locator(".rd", has_text="cannot be filled").count() == 0


def val(v):
    return f">{v}</span>"                                                # a computed value in the report's page


def test_the_chain_end_to_end_its_events_its_fall_then_its_report(pg):
    """gncEndToEnd: the path, the attitude view and two loops; Checks, the truth's track continued to the ground on
    the example's own map (a derived track, one object more), the written report with the final table."""
    _open_demo(pg, "gncEndToEnd")
    objs = S(pg, "s.ws.tabs[0].plots[0].objects.map((o) => o.cls || o.aim)")
    assert objs == ["truth", "navigation", "receiver", "waypoint", "target"], objs
    _next(pg, "Open Checks")
    pg.wait_for_function("window.__sv.state().panel === 'log'")
    pg.wait_for_selector(".demo-guide[data-step='2'] .demo-next")
    _next(pg, "Continue to the ground")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].objects.some((o) => o.name === '6dof · to the ground')", timeout=60000)
    assert S(pg, "[s.panel, s.ws.tabs.length, s.ws.activeTab === s.ws.tabs[0].id]") == ["data", 4, True]
    pg.wait_for_selector(".demo-guide[data-step='3'] .demo-next")
    _next(pg, "Open the report")
    _report_filled(pg, "7 off", "2 different command chains", "ends in the air", "a V-tail mixer")


def test_the_bridge_inspection_its_site_played_then_its_report(pg):
    """bridgeInspection: the simulated path, the path flown and what the vehicle believed on two maps; the site file's
    bodies, points and 3D model as places (once), Play, the written report with the mission and the model against reality."""
    _open_demo(pg, "bridgeInspection")
    assert S(pg, "(s.ws.places || []).length") == 0
    _next(pg, "Show the bridge")
    pg.wait_for_function("(window.__sv.state().ws.places || []).length === 38", timeout=60000)
    assert S(pg, "s.ws.places.filter((p) => p.model).map((p) => p.name)") == ["Bridge (model)"]
    pg.wait_for_selector(".demo-guide[data-step='2'] .demo-next")
    _next(pg, "Play")
    pg.wait_for_function("window.__sv.state().playing")
    pg.wait_for_selector(".demo-guide[data-step='3'] .demo-next")
    _next(pg, "Open the report")
    pg.wait_for_function("window.__sv.state().panel === 'report' && !window.__sv.state().playing")
    _report_filled(pg, "only 28 of 32 points inspected", "believes it inspected", "What to check in the model", "Factor on the model")
    assert S(pg, "[s.ws.places.length, s.ws.tabs.length]") == [38, 4]


def test_the_flight_log_plays_then_checks_then_its_report(pg):
    """ardupilot: the track coloured by the flight mode beside three plots; Play, the health check (the playing
    stops), the report with the flight's numbers."""
    _open_demo(pg, "ardupilot")
    fl = pg.evaluate("(() => { const s = window.__sv.state(); const t = s.ws.tabs.find((x) => x.id === s.ws.activeTab);"
                     " return [t.name, t.linkX, t.plots.map((p) => p.mode), t.plots[0].objects[0].trackColor]; })()")
    assert fl == ["Flight", True, ["3d", "time", "time", "time"], "state"], fl
    assert S(pg, "s.ws.tabs.map((t) => t.plots[0].mode)") == ["3d", "3d", "att", "time"]
    _next(pg, "Play")
    pg.wait_for_function("window.__sv.state().playing")
    pg.wait_for_selector(".demo-guide[data-step='2'] .demo-next")
    t1 = S(pg, "s.cursor.t1")
    pg.wait_for_function("t => window.__sv.state().cursor.t1 > t", arg=t1)                # the cursor really moves
    _next(pg, "Open Checks")
    pg.wait_for_function("window.__sv.state().panel === 'log' && !window.__sv.state().playing")
    pg.wait_for_selector("aside.log-panel .checks[data-checks-ready='1'], .page.log-panel .checks[data-checks-ready='1']", timeout=60000)
    pg.wait_for_selector(".demo-guide[data-step='3'] .demo-next")
    _next(pg, "Open the report")
    _report_filled(pg, "climbed to", val("40.5"), "most time in AUTO")


def test_a_step_done_by_hand_moves_the_line_on(pg):
    """Review 2026-11-24 (#4): the line never offers what is already done - the flight played from the timeline, Checks
    opened from the rail, the Report from the areas: each moves the ArduPilot example's line on as its own button
    would, to its last text on the Report's page."""
    _open_demo(pg, "ardupilot")
    assert pg.locator(".demo-guide .demo-next").inner_text() == "Play"
    pg.click(".tl-play")
    pg.wait_for_selector(".demo-guide[data-step='2'] .demo-next:has-text('Open Checks')")
    pg.click(".tl-play")                                             # stopped by hand: the line does not go back
    pg.click("nav.rail button[aria-label='Checks']")
    pg.wait_for_selector(".demo-guide[data-step='3'] .demo-next:has-text('Open the report')")
    assert pg.locator("button", has_text="Open Checks").count() == 0
    pg.click("nav.areas button[data-area=report]")                   # the Report opened by hand: the written report, the last line
    pg.wait_for_selector(".rd .demo-guide[data-step='done']")
    assert S(pg, "s.ws.report.doc.text").startswith("# A flight log, start to finish")     # not replaced by an automatic one


def test_the_bench_run_is_judged_then_gets_its_efficiency(pg):
    """bench: the five requirements' verdict (two fail), the efficiency made by a formula (a derived signal, a tab of
    its own), the report - its numbers on every sample."""
    _open_demo(pg, "bench")
    assert S(pg, "s.runs[0].format") == "parquet"
    _next(pg, "Open Checks")
    panel = pg.locator("aside.log-panel")
    panel.locator("[data-checks-file]").wait_for(timeout=30000)
    pg.wait_for_function("document.querySelectorAll('aside.log-panel .card[data-status]').length >= 5", timeout=30000)
    assert (panel.locator(".card[data-status='fail']").count(), panel.locator(".card[data-status='pass']").count()) == (2, 3)
    assert not S(pg, "s.runs.some((r) => r.signals.some((x) => x.name === 'Efficiency [%]'))")     # not in the file
    _next(pg, "Make the efficiency")
    pg.wait_for_function("window.__sv.state().runs.some((r) => r.format === 'derived' && r.signals.some((x) => x.name === 'Efficiency [%]'))", timeout=30000)
    pg.wait_for_selector(".demo-guide[data-step='3'] .demo-next")
    tab = S(pg, "(() => { const t = s.ws.tabs.find((x) => x.id === s.ws.activeTab); return [s.ws.tabs.length, t.name, t.plots.map((p) => p.signals.length)]; })()")
    assert tab == [4, "Efficiency", [1, 2]], tab
    _next(pg, "Open the report")
    # the flow early and late in the steady hold; the efficiency's fall (the report's own formula, on every sample)
    _report_filled(pg, val("121.8"), val("109.7"), val("56.8"), val("46.8"))
    # [[requirements]]: the verdict of the five requirements, from the requirements file beside the run
    preview_has(pg, "5 requirements", "pump_run_08.checks.json")


def test_the_model_is_aligned_with_its_flight_then_compared(pg):
    """simVsFlight: two clocks 104.37 s apart; Align time lays the flight on the simulation, Compare ranks the
    signals, the report says where they part - on the aligned clock."""
    _open_demo(pg, "simVsFlight")
    assert S(pg, "s.runs.map((r) => r.timeOffset || 0)") == [0, 0]
    _next(pg, "Align time")
    pg.wait_for_function("window.__sv.state().runs.some((r) => Math.abs((r.timeOffset || 0) + 104.37) < 0.05)", timeout=30000)
    pg.locator(".demo-guide[data-step='2']", has_text="Aligned").wait_for()
    _next(pg, "Rank the differences")
    pg.wait_for_function("window.__sv.state().panel === 'compare'")
    pg.wait_for_selector(".demo-guide[data-step='3'] .demo-next")
    _next(pg, "Open the report")
    _report_filled(pg, "at a shift of", "104.37", "10 signals</strong> in both", "The central region of the change", "ATT.Yaw came first")


def test_the_fault_is_found_in_the_heavy_run(pg):
    """investigate: What changed? on the heavy run's own tab, between two cursors around the first gust; the Runs
    matrix counts the layout's conditions in each run; the report."""
    _open_demo(pg, "investigate")
    assert len(S(pg, "s.ws.conditions || []")) >= 2                    # the layout brought its conditions
    _next(pg, "What changed?")
    pg.wait_for_function("!!window.__sv.state().whatChanged")
    c = S(pg, "s.cursor")
    assert c["on"] and c["dual"] and (c["t1"], c["t2"]) == (38.4, 39.3)
    on = S(pg, "(() => { const t = s.ws.tabs.find((x) => x.id === s.ws.activeTab); return [t.name, [...new Set(t.plots.flatMap((p) => p.signals.map((x) => x.sig.split('/')[0])))].length]; })()")
    assert on == ["The chain (heavy run)", 1], on                      # the heavy run alone
    pg.locator(".wc-section .wc-sum, .wc-section .wc-name").first.wait_for(timeout=30000)   # its answer on screen
    pg.wait_for_selector(".demo-guide[data-step='2'] .demo-next")
    _next(pg, "Runs matrix")
    rows = pg.locator(".mx-dialog .mx-table tbody tr")
    pg.wait_for_function("document.querySelectorAll('.mx-dialog .mx-table tbody tr').length === 3", timeout=30000)
    cells = rows.evaluate_all("trs => trs.map((r) => [...r.cells].map((c) => c.innerText.trim()))")
    by = {r[0].split("\n")[0]: r[1:] for r in cells}
    heavy = next(v for k, v in by.items() if "heavy_payload.csv" in k)
    others = [v for k, v in by.items() if "heavy_payload.csv" not in k]
    assert "3" in heavy and all("3" not in v and "0" in v for v in others), cells      # 3, 0, 0: only the heavy run
    pg.wait_for_function("window.__sv.state().demoGuide?.step === 2")
    pg.keyboard.press("Escape")                                        # the matrix is a dialog: read, then closed
    pg.wait_for_selector(".mx-dialog", state="detached")
    _next(pg, "Open the report")
    _report_filled(pg, val("16.3"), val("2000"), val("1885"), "commanded / measured pairs")


def test_the_serial_link_goes_from_bytes_to_its_report(pg):
    """serialLink: five recordings of bytes. Messages splits the link recorded as one signal; the structure files
    name the fields and each direction becomes a recording; the two directions as one channel (the next day beside
    it); the link's report."""
    _open_demo(pg, "serialLink")
    assert not S(pg, "s.runs.some((r) => r.name.endsWith(' - messages'))")
    _next(pg, "Find the messages")
    pg.wait_for_selector(".stage-panel .page.messages .msgp-current .msgp-edit", timeout=30000)   # Messages as a page
    mixed = S(pg, "s.runs.find((r) => r.name === 'link_mixed.csv').signals.find((x) => x.name === 'byte').id")
    assert pg.locator(".page.messages .msgp-current").get_attribute("data-key") == mixed    # the link recorded as one signal
    pg.wait_for_selector(".page.messages .demo-guide[data-step='2'] .demo-next")                # the line follows
    _next(pg, "Name the fields")
    pg.wait_for_function("['tx_byte - messages', 'rx_byte - messages'].every((n) => window.__sv.state().runs.some((r) => r.name === n))", timeout=60000)
    pg.wait_for_selector(".demo-guide[data-step='3'] .demo-next", timeout=30000)
    sigs = S(pg, "s.runs.find((r) => r.name === 'rx_byte - messages').signals.map((x) => x.name)")
    assert "ATTITUDE.roll [deg]" in sigs and "STATUS.mode" in sigs, sigs
    st = S(pg, "s.ws.messageStreams.map((m) => [m.carries, Object.keys(m.structures || {}).sort()])")
    assert st == [["pair", ["RX", "TX"]]], st
    # MS-T: and the RX timing as histograms, what each shows in its title
    titles = S(pg, "s.ws.tabs.find(t => t.name.startsWith('Timing')).plots.map(p => p.title)")
    assert any("ATTITUDE" in x and "every 20 ms" in x and "messages missing" in x for x in titles), titles
    _next(pg, "Make one channel")
    view = pg.locator(".ch-view[data-total]")
    view.first.wait_for(timeout=60000)
    assert int(view.first.get_attribute("data-total")) > 0              # the anomalies counted (RX silent at 18 s)
    pg.locator(".ch-compare-t tr[data-file='link_tx_rx_day2.csv']").wait_for(timeout=60000)    # the next day beside it
    pg.wait_for_selector(".demo-guide[data-step='4'] .demo-next")
    _next(pg, "Open the report")
    _report_filled(pg, "fixed AA 55", "fixed EB 90", "requests and replies", "1,830 messages found: 1,827 good")   # MSG-1: one count, the broken one in it


def test_the_can_bus_fault_is_shown_between_two_cursors(pg):
    """canBus: the candump log decoded by its DBC (29 named signals); the requirements (two fail at 95 s); the
    moment itself on the wheels' tab between two cursors, the plots on 90 - 130 s; the report."""
    _open_demo(pg, "canBus")
    assert S(pg, "s.runs[0].signals.length") == 29
    _next(pg, "Check the vehicle")
    panel = pg.locator("aside.log-panel")
    pg.wait_for_function("document.querySelectorAll('aside.log-panel .card[data-status=fail]').length === 2", timeout=30000)
    assert "wheel" in " ".join(panel.locator(".card[data-status='fail']").all_inner_texts()).lower()
    pg.wait_for_selector(".demo-guide[data-step='2'] .demo-next")
    _next(pg, "Show the fault")
    pg.wait_for_selector(".demo-guide[data-step='3'] .demo-next")
    got = S(pg, "(() => { const t = s.ws.tabs.find((x) => x.id === s.ws.activeTab); return [t.name, s.panel, s.cursor.on && s.cursor.dual, s.cursor.t1, s.cursor.t2]; })()")
    assert got == ["Wheels and brakes", None, True, 94.5, 96.5], got
    pg.wait_for_function("""(() => { const us = [...document.querySelectorAll('.grid .plot .u-over')]; return us.length >= 2; })()""")
    assert S(pg, "Object.values(s.ranges || {}).filter((r) => r && r[0] === 90 && r[1] === 130).length") >= 1
    _next(pg, "Open the report")
    _report_filled(pg, val("8,000"), val("1,585"), "Front wheel speeds agree within 5 km/h")
    # the drive's length by its GPS (the wheels' speed gives the same). It was also a line of *What to look at*, the seven
    # worst findings: since what stands out is found (WA-8), the wheel's drop at 95 s is one of them, in its place
    pg.wait_for_function("""(() => { const d = new DOMParser().parseFromString(window.__sv.state().reportPreviewHtml, 'text/html');
      return [...d.querySelectorAll('tr')].some((r) => /^Distance travelled\\s*2\\.06 km/.test(r.textContent.trim())); })()""", timeout=30000)
    preview_has(pg, "gone and back at 95.0 s")


def test_the_report_is_read_kept_as_a_template_and_takes_a_sweeps_table(pg):
    """reportDemo (RT1): two runs and their written report; read it, keep it as the user's template (Ready reports ★),
    then a Sweeps table's answer joins it - [[sweep drone_tuning]] live beside the other parts."""
    _open_demo(pg, "reportDemo")
    doc = S(pg, "s.ws.report.doc.text")
    assert "[[sweep" not in doc
    _next(pg, "Open the report")
    pg.wait_for_selector(".rd .demo-guide[data-step='2'] .demo-next")
    edit_report(pg)                                                     # read first; the library is beside the editor
    preview_has(pg, "The mission and its verdict", "What changed between the runs", 'class="plot"')
    _next(pg, "Keep as my template…")
    pg.locator(".dialog input").fill("My mission")
    pg.locator(".dialog .btn.primary").click()
    pg.wait_for_selector(".rd .demo-guide[data-step='3'] .demo-next")
    pg.wait_for_selector(".rd-mine .rd-lib-item:has-text('My mission')")
    _next(pg, "Add the Sweeps table")
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('[[sweep drone_tuning]]')", timeout=60000)
    assert S(pg, "s.ws.report.doc.text").startswith(doc.rstrip()[:200])   # the written report kept, the table added to it
    _report_filled(pg, "The mission and its verdict", "kp_roll", "drone_tuning")
    preview_has(pg, "Bank angle at most 25 deg")                       # [[requirements]]: the verdict by the files beside the runs


def test_show_the_result_does_every_step_left(pg):
    """UX5.4: *Show the result* does what is left at once - from the first step (the model against its flight: aligned,
    compared, the report) and from the middle (the CAN bus after its Checks)."""
    _open_demo(pg, "simVsFlight")
    assert pg.locator(".demo-guide .demo-count").get_attribute("data-count") == "1/3"
    pg.click(".demo-guide .demo-finish")
    pg.wait_for_selector(".rd .demo-guide[data-step='done']", timeout=60000)
    assert S(pg, "s.runs.some((r) => Math.abs((r.timeOffset || 0) + 104.37) < 0.05)")
    pg.evaluate("window.__sv.setState({ panel: null })")
    pg.wait_for_function("!window.__sv.state().demoGuide")             # review C6: the last line goes once its page is left
    _close_all(pg)
    _open_demo(pg, "canBus")
    pg.click(".demo-guide .demo-next")
    pg.wait_for_selector(".demo-guide[data-step='2'] .demo-finish")
    pg.click(".demo-guide .demo-finish")
    pg.wait_for_selector(".rd .demo-guide[data-step='done']", timeout=60000)
    assert S(pg, "[s.cursor.t1, s.cursor.t2]") == [94.5, 96.5]
    assert pg.locator(".rd .demo-guide .demo-next, .rd .demo-guide .demo-finish").count() == 0     # nothing left to offer


def test_the_simulation_example_is_judged_by_the_files_beside_it(pg):
    """CC16 / EX: the Simulink servo opens with its layout; Checks judges it by servo_step.checks.json beside it - the
    verdict CI gives: the overshoot fails, the rest pass, the signals named as the model names them; the second step
    shows the process model (HDF5) on its own tab, judged by its own requirements; then the report."""
    _open_demo(pg, "servoStep")
    _next(pg, "Open Checks")
    pg.wait_for_function("window.__sv.state().panel === 'log'", timeout=30000)
    panel = pg.locator("aside.log-panel")
    panel.locator("[data-checks-file='servo_step.checks.json']").wait_for(timeout=30000)
    assert panel.locator(".card[data-status='fail']").count() == 1
    assert panel.locator(".card[data-status='fail'][data-check='Overshoot at most 8 %']").count() == 1
    assert panel.locator(".card[data-status='pass']").count() == 5
    assert "overshoot" in panel.locator(".card[data-status='fail'] .card-meta").inner_text()
    names = pg.evaluate("window.__sv.state().runs[0].signals.map((s) => s.name)")
    assert {"plant.pos", "cmd.pos_cmd", "drive.current"} <= set(names), names
    pg.wait_for_selector(".demo-guide[data-step='2'] .demo-next")
    _next(pg, "Show the HDF5 file")
    pg.wait_for_selector(".demo-guide[data-step='3'] .demo-next")
    tank = S(pg, "s.runs.find((r) => r.format === 'hdf5').id")
    got = S(pg, "(() => { const t = s.ws.tabs.find((x) => x.id === s.ws.activeTab); return [t.name, [...new Set(t.plots.flatMap((p) => p.signals.map((x) => x.sig.split('/')[0])))]]; })()")
    assert got == ["Process: set point", [tank]], got
    panel.locator("[data-checks-file='process_plant.checks.json']").wait_for(timeout=30000)      # the tank's own requirements
    assert panel.locator(".card[data-status='fail']").count() >= 1
    _next(pg, "Open the report")
    _report_filled(pg, val("10.8"))                                     # the overshoot, in per cent


def test_the_homework_example_shows_the_step_numbers_compares_and_reports(pg):
    """RL / student review N2: the homework - a second-order step simulated (.mat) and measured (CSV) - opens on the
    step; its line selects the measured y and opens the Inspector's Step response (the step found by the command u
    beside it, the overshoot about 21 % of its own final value), then Compare, then the two-page report: the verdict
    of checks.json for both files and the values computed from the data."""
    _open_demo(pg, "homework")
    _next(pg, "Show the step's numbers")
    pg.wait_for_selector(".step-info .si-table tr[data-k='overshoot']", timeout=30000)
    meas = S(pg, "s.demoGuide.runs[1]")
    assert S(pg, "[s.inspectorOpen, s.selected?.sig]") == [True, f"{meas}/y"]
    over = pg.locator(".si-table tr[data-k='overshoot'] td").inner_text()
    assert over.startswith("20.") or over.startswith("21."), over
    assert "u" in pg.locator(".si-table tr[data-k='stepAt'] td").inner_text()          # found by the command beside y
    pg.wait_for_selector(".demo-guide[data-step='2'] .demo-next")
    _next(pg, "Rank the differences")
    pg.wait_for_function("window.__sv.state().panel === 'compare'", timeout=30000)
    pg.wait_for_selector(".demo-guide[data-step='3'] .demo-next")
    _next(pg, "Open the report")
    _report_filled(pg, val("1.202"), "step_measured.csv", "Settles within 2 % in 1.5 s")


def test_the_ballistics_lecture_opens_with_its_layout_and_report(pg):
    """BL: the lecture example opens its four recordings with its own template - five tabs (the map with the four
    flights as missiles and the three points aimed at, the side view as X-Y), the written report set - then its line:
    play, then the report."""
    _open_demo(pg, "ballistics")
    pg.wait_for_function("window.__sv.state().runs.length === 4 && window.__sv.state().ws.tabs.length === 5", timeout=30000)
    got = pg.evaluate("""(() => { const s = window.__sv.state(), t = s.ws.tabs;
      return { names: t.map((x) => x.name), map: t[0].plots[0].mode, kinds: [...new Set(t[0].plots[0].objects.map((o) => o.kind))],
        aims: t[0].plots[0].objects.filter((o) => o.aim).map((o) => o.aim), side: t[1].plots.map((p) => p.mode),
        report: (s.ws.report?.doc?.text || '').split(String.fromCharCode(10))[0] }; })()""")
    assert got == {"names": ["Trajectory", "Side view", "Speed and drag", "Model vs measured", "Model checks"], "map": "3d",
                   "kinds": ["missile"], "aims": ["target", "impact", "impact"], "side": ["xy"] * 4,
                   "report": "# Exterior ballistics: a model checked against a firing"}, got
    pg.click(".demo-guide .demo-next")                                  # Play
    pg.wait_for_selector(".demo-guide[data-step='2'] .demo-next")
    pg.click(".demo-guide .demo-next")                                  # Open the report
    pg.wait_for_function("window.__sv.state().panel === 'report'")
    pg.wait_for_selector(".rd .demo-guide[data-step='done']")
    pg.frame_locator(".rd .rd-frame").get_by_text("22,173").first.wait_for(timeout=60000)   # its values computed (the model's range)
    assert pg.locator(".rd", has_text="cannot be filled").count() == 0


@pytest.mark.parametrize("lang,theme", [("en", "dark"), ("he", "light")])
def test_a_short_window_shows_both_rows_and_the_hint(pg, lang, theme):
    """R48-F6: at 1280 x 720 the six cards (two rows of three) and the "More examples" line are on screen at once."""
    pg.set_viewport_size({"width": 1280, "height": 720})
    pg.evaluate(f"window.__sv.setState({{ theme: '{theme}', lang: '{lang}' }})")
    pg.wait_for_selector(".ex-card.pic img")
    assert _cols(pg) == 3
    pg.wait_for_function("document.querySelector('.examples-line').getBoundingClientRect().bottom > 0")
    r = pg.evaluate("""() => { const q = (s) => document.querySelector(s).getBoundingClientRect(); const cards = [...document.querySelectorAll('.ex-card')];
      const fold = document.querySelector('.status')?.getBoundingClientRect().top ?? innerHeight;
      return { cards: cards.length, block: q('.examples-line').bottom - q('.examples-title').top, hint: q('.examples-line').bottom, fold,
               recents: document.querySelectorAll('.recent, .last-work').length }; }""")
    assert r["cards"] == 6 and r["block"] <= 450, r              # the examples' own block: two rows and the line
    if not r["recents"]:                                         # a first start (no recent files above them): all of it fits
        assert r["hint"] <= r["fold"], r


def test_the_sweeps_filter_offers_the_guided_cases(pg):
    """SX8 / SX11: under the gallery's Sweeps filter, the guided cases of Run from the app by group; a click opens the
    case fresh in Sweeps with its checklist."""
    pg.click(".ex-filter[data-area='all']")
    pg.wait_for_selector(".ex-filter[data-area='sweeps']")
    assert pg.locator(".ex-cases").count() == 0                       # only with the Sweeps filter
    pg.click(".ex-filter[data-area='sweeps']")
    pg.wait_for_selector(".ex-case[data-case='one_at_a_time']")
    assert pg.locator(".ex-case").count() == 17 and pg.locator(".ex-cases-row").count() == 4
    pg.click(".ex-case[data-case='one_at_a_time']")
    pg.wait_for_function("window.__sv.state().area === 'sweeps'")
    pg.wait_for_selector(".sw-case[data-case='one_at_a_time']", timeout=60000)
