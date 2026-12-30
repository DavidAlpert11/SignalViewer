"""WA-5 (owner, 2026-12-24: "I run. First of all I see the map on its own ..."): a file opens drawn - a run with its
navigation and control on the map, then the stages in the order he checks them; another file as a quick look; Settings
brings the empty plot back.

    python -m pytest tests/e2e/test_open_drawn.py -q
"""
import os
import shutil

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from conftest import settings_section  # noqa: E402
from conftest import plain  # noqa: E402
from test_features import S, env, open_files, pg  # noqa: E402,F401
from test_align_once import _run  # noqa: E402

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "gnc_end_to_end", "mission_run.csv")


@pytest.fixture()
def drawn(pg):
    yield _drawn(pg, "full")


def _drawn(pg, line):
    pg.evaluate("(line) => fetch('/api/settings', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({changes: {'sv3.openView': 'drawn', runLineAs: line}})})", line)          # (the whole line: what it says)
    pg.wait_for_timeout(300)
    pg.reload()
    pg.wait_for_selector(".app")
    return pg


@pytest.mark.parametrize("model", ["6dof", "sixdof"])
def test_a_run_opens_on_the_map_and_its_stages_follow_the_check(drawn, model):
    pg = drawn
    head, rest = open(EX, encoding="utf-8").read().split("\n", 1)
    with open(os.path.join(pg.env["data"], f"run_{model}.csv"), "w", encoding="utf-8") as f:
        f.write(head.replace("6dof.", model + ".") + "\n" + rest)
    open_files(pg, f"run_{model}.csv", clear=False)
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.name.includes('Physics model'))", timeout=150000)
    pg.wait_for_function("(() => { const s = window.__sv.state(); return s.ws.tabs.find(t => t.id === s.ws.activeTab).name === 'Map'; })()", timeout=150000)
    names = [n.lstrip("✔✖◐?– ") for n in S(pg, "s.ws.tabs.map(t => t.name)")]
    assert names[:5] == ["Map", "Navigation check", "Sensors", "Guidance", "Control"] and names[-1] == "Physics model", names
    objs = S(pg, "s.ws.tabs[0].plots.flatMap(p => (p.objects || []).map(o => o.name))")
    assert {model, "ins", "ekf", "wp", "target"} <= set(objs) and "gps" not in objs, objs
    plot = S(pg, "s.ws.tabs[0].plots.find(p => p.objects?.length)")
    by = {o["id"]: o["name"] for o in plot["objects"]}
    # WA-6: the bottom line over the map - the largest text; the black button goes on by what was found
    pg.locator(".run-answer[data-step=map]").wait_for(timeout=30000)
    said = plain(pg.locator(".run-answer").inner_text())
    assert "ends 12 m from the target, still closing" in said and "Waypoint 3 was passed 150 m away, at 139.9 s" in said and "ins was off by up to 25.8 m horizontally, at 199.9 s" in said, said
    assert "guidance itself recorded 2.5 m to it at that moment" in said, said
    assert pg.evaluate("parseFloat(getComputedStyle(document.querySelector('.ra-head')).fontSize)") >= 23
    pg.locator(".ra-next", has_text="navigation").click()
    pg.locator(".run-answer[data-step=navigation]").wait_for()
    assert (by.get(plot.get("primaryObject")), by.get((plot.get("relatedObjects") or [None])[0])) == (model, "ins"), plot


def test_the_reports_map_is_the_app_s_and_says_the_same_as_the_line_over_it(drawn):
    """An engineer cleaned his map - from above, no events, a target hidden - and the report drew another one."""
    pg = drawn
    with open(EX, encoding="utf-8") as f, open(os.path.join(pg.env["data"], "own_map.csv"), "w", encoding="utf-8") as g:
        g.write(f.read())
    open_files(pg, "own_map.csv", clear=False)
    pg.locator(".run-answer[data-step=map]").wait_for(timeout=60000)
    head = plain(pg.locator(".ra-head").inner_text())
    pg.evaluate("""(() => { const s = window.__sv.state(), ws = structuredClone(s.ws), p = ws.tabs[0].plots.find((x) => x.objects?.length);
      p.showEvents = false; p.curtain = false; p.objects = p.objects.map((o) => o.name === 'target' ? { ...o, hidden: true } : { ...o, color: '#123456' });
      window.__sv.setState({ ws }); })()""")
    rid = S(pg, "s.runs.find((r) => r.name === 'own_map.csv').id")
    seen = []
    pg.on("request", lambda r: seen.append(r.post_data_json) if "/api/report/preview" in r.url and r.method == "POST" else None)
    pg.get_by_role("tab", name="Report").or_(pg.get_by_role("button", name="Report", exact=True)).first.click()
    pg.click(".rd-start-auto-go")
    page = pg.frame_locator("iframe.rd-frame")
    page.locator(".doc.front ol li").first.wait_for(timeout=90000)
    first = plain(page.locator(".doc.front ol li").first.inner_text())
    assert first.split(" details")[0].strip() in head, (first, head)            # one answer: the line over the map, the report's first sentence
    item = next(i for b in reversed(seen) for i in b["items"] if i.get("part") == "trajectory")
    own = item["appMaps"][rid]
    assert own["scene"]["events"] is False and own["scene"]["curtain"] is False, own["scene"]
    assert {o["name"]: o.get("hidden") for o in own["scene"]["objects"]}["target"] is True
    scene = page.locator("iframe.mapframe").first.get_attribute("srcdoc")
    assert "#123456" in scene and "Write here" not in page.locator("body").inner_text()


def test_any_recording_says_what_stands_out_and_shows_it(drawn):
    """WA-8: nothing about this file is known to the app - a level lost for a second is found, said and shown."""
    pg = drawn
    r = np.random.default_rng(9)
    t = np.arange(0, 200, 0.05)
    p = 6 + r.normal(0, 0.02, t.size)
    p[(t > 130) & (t < 131.5)] -= 2
    np.savetxt(os.path.join(pg.env["data"], "any_rig.csv"), np.c_[t, r.normal(0, 1, t.size), np.cumsum(r.normal(0, 0.1, t.size)), p], delimiter=",", header="time,q1,q2,line_7", comments="", fmt="%.4f")
    open_files(pg, "any_rig.csv", clear=False)
    pg.locator(".run-answer[data-step=look]").wait_for(timeout=30000)
    said = plain(pg.locator(".run-answer").inner_text())
    assert "line_7 went from " in said and "s and came back, at 130" in said and "Looked at 3 of 3 signals" in said, said
    pg.locator(".ra-next").click()
    pg.wait_for_function("(() => { const s = window.__sv.state(), c = s.cursor; return c.on && Math.abs(c.t1 - 130) < 0.2; })()")
    assert S(pg, "s.ws.tabs.find(t => t.id === s.ws.activeTab).plots.some(p => p.signals.some(x => x.sig.endsWith('/line_7')))")


def test_another_file_opens_as_a_quick_look_and_settings_bring_the_empty_plot_back(drawn):
    pg = drawn
    _run(os.path.join(pg.env["data"], "plain.csv"), 0.0, 0.05, 0.0)
    open_files(pg, "plain.csv", clear=False)
    pg.wait_for_function("window.__sv.state().ws.tabs.flatMap(t => t.plots).some(p => p.signals.length)", timeout=30000)
    pg.locator(".topbar button[aria-label='Settings'], .topbar button[title^='Settings']").first.click()
    settings_section(pg, "work")
    pg.locator(".set-open-view button", has_text="Empty plot").click()
    pg.wait_for_timeout(1200)
    assert pg.evaluate("fetch('/api/settings').then(r => r.json()).then(r => r.settings['sv3.openView'])") == "empty"


def test_what_the_navigation_is_compared_with_is_said_and_can_be_changed(drawn):
    """Several solutions of one vehicle and no truth: the map opens with the receiver as the reference, the one that drifts is
    named; a press compares with another - on the map and in the recording's names file - and back."""
    pg = drawn
    t = np.arange(0, 200, 0.1)
    n, e = 15 * t, 300 * np.sin(t / 40)
    r = np.random.default_rng(5)
    cols = {"time": t, "baro.alt": 100 + 0 * t, "ctrl.roll_cmd": np.sin(t), "ctrl.roll": np.sin(t - 0.1), "gdn.alt_cmd": 100 + 0 * t, "gdn.alt": 100 + r.normal(0, .1, t.size)}
    for name, north, east in (("gps", n + r.normal(0, 1.5, t.size), e + r.normal(0, 1.5, t.size)), ("ekf1", n, e), ("ekf2", n + np.where(t > 90, (t - 90) * 0.4, 0), e), ("ins", n + 0.5, e)):
        cols.update({f"{name}.lat": 32 + north / 111194.9, f"{name}.lon": 35 + east / 94300, f"{name}.alt": 100 + 0 * t})
    path = os.path.join(pg.env["data"], "three_filters.csv")
    names = path[:-4] + ".names.json"
    if os.path.exists(names):
        os.remove(names)
    np.savetxt(path, np.column_stack(list(cols.values())), delimiter=",", header=",".join(cols), comments="", fmt="%.8f")
    open_files(pg, "three_filters.csv", clear=False)
    bar = pg.locator(".run-answer[data-step=map]")
    bar.locator(".ra-head", has_text="ekf2").wait_for(timeout=60000)
    said = plain(bar.inner_text())
    assert "from gps" in said and "not the truth: it has an error of its own" in said and "the other solutions: " in said and "ekf1 up to" in said and "for 0.1 s" not in said, said
    pick = bar.locator(".ra-against")
    assert pick.input_value() == "gps" and pick.locator("option").all_inner_texts() == ["gps", "ekf1", "ekf2", "ins"]
    pair = "(() => { const p = s.ws.tabs[0].plots.find(p => p.objects?.length), by = Object.fromEntries(p.objects.map(o => [o.id, o.name])); return [by[p.primaryObject], by[p.relatedObjects?.[0]]]; })()"
    assert S(pg, pair) == ["gps", "ekf2"]                      # the receiver is on the map, and the gap is measured from it
    pick.select_option("ekf1")
    bar.locator(".ra-lead", has_text="as chosen").wait_for(timeout=120000)
    assert os.path.exists(names) and S(pg, "s.runs.find(r => r.name === 'three_filters.csv').names.reference") == "ekf1"
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); return {pair}[0] === 'ekf1'; }})()", timeout=10000)
    bar.locator(".ra-against").select_option(label="the usual choice")
    bar.locator(".ra-lead", has_text="error of its own").wait_for(timeout=120000)
    assert not os.path.exists(names)


def test_the_first_departure_is_marked_on_the_map_and_one_press_goes_to_it(drawn):
    """The short line says waypoint 3 and the map had it as every other: the mark is the report's (app/departure_marks.py)."""
    pg = drawn
    with open(EX, encoding="utf-8") as f, open(os.path.join(pg.env["data"], "marked.csv"), "w", encoding="utf-8") as g:
        g.write(f.read())
    open_files(pg, "marked.csv", clear=False)
    badge = pg.locator(".run-answer[data-step=map] .ra-mark")
    badge.wait_for(timeout=60000)
    marks = """(() => { const { widget: w, Cesium: C } = window.__svGlobe ?? {}, out = []; if (!w) return out; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
      if (p instanceof C.BillboardCollection) for (let k = 0; k < p.length; k++) if (String(p.get(k).id).startsWith('run-mark-')) out.push(p.get(k).id); } return out; })()"""
    pg.wait_for_function(f"{marks}.length === 1", timeout=60000)
    assert badge.inner_text() == "1" and pg.evaluate(marks) == ["run-mark-1"] and "waypoint 3" in plain(badge.get_attribute("title"))
    if os.environ.get("SV_SHOT"):
        pg.wait_for_function("window.__svGlobe.widget.scene.globe.tilesLoaded", timeout=60000)
        pg.wait_for_timeout(9000)
    if os.environ.get("SV_SHOT"):
        pg.screenshot(path=os.path.join(os.environ["SV_SHOT"], "map_mark.png"))
    badge.click()
    pg.wait_for_function("window.__svFly && Math.abs(window.__sv.state().cursor.t1 - 139.9) < 0.3", timeout=20000)
    m = S(pg, "s.runMark.mark")
    assert pg.evaluate("[window.__svFly.lat, window.__svFly.lon]") == [m["lat"], m["lon"]]
    if os.environ.get("SV_SHOT"):
        pg.wait_for_timeout(9000)
    if os.environ.get("SV_SHOT"):
        pg.screenshot(path=os.path.join(os.environ["SV_SHOT"], "map_mark_near.png"))
    pg.locator(".run-answer .ra-close").click()                                  # the line taken off this tab: its mark too
    pg.wait_for_function(f"{marks}.length === 0", timeout=20000)


def test_objects_in_metres_with_a_known_start_open_on_the_map(drawn):
    """Four vehicles in local frames and where they start: it opened on four plots of plain numbers, the map a press on *Add all* away."""
    pg = drawn
    with open(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "local_frames.csv"), encoding="utf-8") as f, open(os.path.join(pg.env["data"], "frames.csv"), "w", encoding="utf-8") as g:
        g.write(f.read())
    open_files(pg, "frames.csv", clear=False)
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots.some(p => p.mode === '3d' && p.objects?.length === 4)", timeout=60000)
    assert S(pg, "s.ws.tabs.length") == 1 and S(pg, "s.ws.tabs[0].name") == "Position"


def _run_file(pg):
    shutil.copy(EX, os.path.join(pg.env["data"], "mission_run.csv"))
    open_files(pg, "mission_run.csv", clear=False)


def test_the_map_is_there_while_the_run_is_still_being_checked(drawn):
    """2.0: the picture never waits for the check, and the screen says that it is on its way; the answer is put on the same map."""
    pg = drawn
    held = []
    hold = [True]
    pg.route("**/api/chain", lambda r: held.append(r) if hold[0] else r.continue_())
    _run_file(pg)
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.check === 'map' && t.plots.some(p => (p.objects || []).length >= 3))", timeout=15000)
    pg.locator(".ra-wait").wait_for()
    assert held and S(pg, "Object.keys(s.chainOf).length") == 0
    before = S(pg, "s.ws.tabs[0].plots[0].objects.map(o => o.id)")
    hold[0] = False
    for r in held:
        r.continue_()
    pg.locator(".run-answer").wait_for(timeout=60000)
    pg.wait_for_function("window.__sv.state().ws.tabs.length > 4", timeout=60000)
    assert pg.locator(".ra-wait").count() == 0
    assert S(pg, "s.ws.tabs[0].plots[0].objects.map(o => o.id)")[:len(before)] == before      # the same map, nothing drawn twice
    assert S(pg, "s.ws.tabs.filter(t => t.check === 'map').length") == 1


def test_only_a_view_that_fits_leaves_other_files_on_the_empty_plot(drawn):
    pg = drawn
    pg.evaluate("fetch('/api/settings', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({changes: {'sv3.openView': 'fit'}})})")
    pg.wait_for_timeout(300)
    pg.reload()
    pg.wait_for_selector(".app")
    _run(os.path.join(pg.env["data"], "plain.csv"), 0.0, 0.05, 0.0)
    open_files(pg, "plain.csv", clear=False)
    pg.locator("[data-testid=chip-auto-report]").wait_for(timeout=20000)              # the empty plot, with its suggestions
    assert not S(pg, "s.ws.tabs.flatMap(t => t.plots).some(p => p.signals.length)")
    _run_file(pg)                                                                       # a run with its chain does have a view
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.check === 'map')", timeout=60000)


def test_a_pasted_path_opens_its_file_at_once(drawn):
    """Enter right after the paste (the suggestions had not come yet) said "Folder not found"; so did the quotes of Windows' *Copy as path*."""
    pg = drawn
    p = os.path.join(pg.env["data"], "pasted run.csv")
    _run(p, 0.0, 0.05, 0.0)
    pg.evaluate("window.__sv.setState({ browserOpen: true })")
    box = pg.locator(".dialog input").first
    box.wait_for()
    box.fill(f'"{p}"')
    box.press("Enter")
    pg.wait_for_function("window.__sv.state().runs.some(r => r.name.startsWith('pasted run'))", timeout=20000)
