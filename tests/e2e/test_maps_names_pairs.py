"""MT1-MT6 (owner, 2026-12-08): the map's own trail, every file's objects in one click, objects by posx / posy / posz
built from Help ▸ Name your signals, signal fields typed into, and vx / vy / vz with vx1 / vy1 / vz1 in pairs.

    python -m pytest tests/e2e/test_maps_names_pairs.py -q
"""
import os

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, found_chip, open_files, pg  # noqa: E402,F401


def _flight(path, lat0, prefix="uav"):
    t = np.arange(0, 60, 0.5)
    with open(path, "w") as f:
        f.write(f"time,{prefix}.lat,{prefix}.lon,{prefix}.alt,{prefix}.att.roll,{prefix}.att.pitch,{prefix}.att.yaw\n")
        for x in t:
            f.write(f"{x:.1f},{lat0 + 1e-4 * x:.7f},{35.0 + 1e-4 * x:.7f},{100 + x:.1f},0,0,{(x * 3) % 360:.1f}\n")


MAP = "window.__sv.state().ws.tabs.flatMap(t => t.plots).find(p => p.mode === 'geo' || p.mode === '3d')"


def test_every_files_objects_at_once_and_the_maps_own_trail(pg):
    _flight(os.path.join(pg.env["data"], "mt_a.csv"), 32.0)
    _flight(os.path.join(pg.env["data"], "mt_b.csv"), 32.01)
    open_files(pg, "mt_a.csv", "mt_b.csv")
    # MT2: the Found line offers the objects of both files, each named with its file
    btn = pg.locator(".obj-suggest-all-files")
    btn.wait_for()
    assert "all 2 files (2)" in btn.inner_text()
    btn.click()
    pg.wait_for_function(f"(({MAP})?.objects ?? []).length === 2")
    names = sorted(o["name"] for o in S(pg, f"({MAP}).objects"))
    assert names[0].startswith("uav · mt_a") and names[1].startswith("uav · mt_b"), names
    assert pg.locator(".obj-add-all-files").count() == 0                     # nothing left to offer on the map
    # the trail under the timeline (owner, 2026-12-08: as Tacview's row under the time slider; 2026-12-09: the slider
    # always there, *Whole track* beside it) - to begin with the whole track
    assert pg.locator(".map-bar .map-tail-range").count() == 0               # no longer on the map's bar
    whole = pg.locator(".timeline .tl-trail-all")
    rng = pg.locator(".timeline .tl-trail-range")
    assert whole.get_attribute("aria-pressed") == "true" and rng.is_visible()
    assert pg.evaluate(f"({MAP}).tail === undefined")
    whole.click()                                                             # off: from the start up to the object
    pg.wait_for_function(f"({MAP}).tail === 0")
    assert whole.get_attribute("aria-pressed") == "false"
    rng.fill("0")                                                             # the left end: no trail (saved when let go)
    rng.blur()
    pg.wait_for_function(f"({MAP}).tail === -1")
    assert "No trail - the object alone" in pg.locator(".timeline .tl-trail").inner_text()
    sec = pg.locator(".timeline .tl-trail-sec")
    sec.fill("5")                                                             # the last 5 s, typed
    sec.press("Enter")
    pg.wait_for_function(f"({MAP}).tail === 5")
    pg.locator(".timeline .tl-trail-ghost input").check()
    pg.wait_for_function(f"({MAP}).tailGhost === true")
    # OR-D4: at 1366 with the side panel open the row stays one line (*The rest faint* broke onto a line of its own)
    pg.set_viewport_size({"width": 1366, "height": 768})
    pg.wait_for_timeout(300)
    tops = pg.evaluate("[...document.querySelector('.timeline .tl-trail').children].map(e => Math.round(e.getBoundingClientRect().top + e.getBoundingClientRect().height / 2))")
    assert max(tops) - min(tops) <= 4, tops
    pg.set_viewport_size({"width": 1440, "height": 900})
    whole.click()                                                             # the whole track again; the slider stays
    pg.wait_for_function(f"({MAP}).tail === undefined && ({MAP}).tailGhost === undefined")
    assert rng.is_visible() and whole.get_attribute("aria-pressed") == "true"
    rng.fill("0")                                                             # moving the slider leaves Whole track
    rng.blur()
    pg.wait_for_function(f"({MAP}).tail === -1")
    assert whole.get_attribute("aria-pressed") == "false"


def test_name_your_signals_builds_a_recording_with_posx(pg):
    pg.evaluate("window.__sv.setState({ namingOpen: true })")
    dlg = pg.locator(".dialog.naming")
    dlg.wait_for()
    for part in ("pairs", "states", "copies", "effort", "truthnav"):         # only the objects, by posx / posy / posz
        dlg.locator(f".naming-{part} .naming-pick").uncheck()
    dlg.locator(".naming-position").select_option("xyz")
    header = dlg.locator(".naming-header").inner_text()
    assert header == "time, 6dof.posx, 6dof.posy, 6dof.posz, 6dof.att.roll, 6dof.att.pitch, 6dof.att.yaw, origin.lat, origin.lon, origin.alt", header
    dlg.locator(".naming-make").click()
    pg.wait_for_function("window.__sv.state().runs.some(r => r.name.startsWith('my_recording_objects_xyz'))", timeout=20000)
    # MT3: found as an object (NED assumed, its origin found), offered in the Found line
    line = pg.locator(".found-objects")
    line.wait_for()
    assert "6dof" in line.inner_text()


def test_typing_on_a_signal_field_and_pairs_by_one_difference(pg):
    t = np.arange(0, 10, 0.1)
    with open(os.path.join(pg.env["data"], "mt_v.csv"), "w") as f:
        f.write("time,vx,vy,vz,vx1,vy1,vz1\n")
        for x in t:
            f.write(f"{x:.1f},{x:.2f},{2 * x:.2f},{3 * x:.2f},{x + 1:.2f},{2 * x + 1:.2f},{3 * x + 1:.2f}\n")
    open_files(pg, "mt_v.csv")
    ids = pg.evaluate("() => window.__sv.state().runs.find(r => r.name === 'mt_v.csv').signals.map(s => s.id)")
    by = {i.split("/", 1)[1]: i for i in ids}
    # MT5: a field of Create signals takes the letters typed on it - no click first
    pg.click("[aria-label='Create signals']")
    field = pg.locator(".analysis .afield:has(span:text-is('Signal')) .picker-btn")
    field.focus()
    pg.keyboard.type("vz1")
    pg.wait_for_selector(".picker-pop")
    pg.keyboard.press("Enter")
    assert field.inner_text().startswith("vz1")
    pg.keyboard.press("Escape")
    # MT6: chosen in the list's order (vx, vx1, vy ...): one difference pairs them, the first chosen on the A side
    pg.evaluate("ids => window.__sv.setState({ listSel: ids })", [by[n] for n in ("vx", "vx1", "vy", "vy1", "vz", "vz1")])
    pg.keyboard.press("Control+k")
    pg.keyboard.type("Differences in pairs")
    item = pg.locator(".pal-item").first
    assert "v* − v*1 (3 pairs)" in item.inner_text(), item.inner_text()
    pg.keyboard.press("Enter")
    pg.wait_for_function("() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).length === 3")
    names = sorted(pg.evaluate("() => window.__sv.state().runs.find(r => r.format === 'derived').signals.map(s => s.name)"))
    assert names == ["v − v1.x", "v − v1.y", "v − v1.z"], names


def test_angles_from_a_quaternion(pg):
    """N3: a quaternion with no angles of its own - the Found line's chip makes roll / pitch / yaw (formulas)"""
    import math
    t = np.arange(0, 20, 0.1)
    with open(os.path.join(pg.env["data"], "mt_q.csv"), "w") as f:
        f.write("time,ahrs.qw,ahrs.qx,ahrs.qy,ahrs.qz\n")
        for x in t:
            y = math.radians(3 * x) / 2                                       # a turn: yaw 3 deg/s
            f.write(f"{x:.1f},{math.cos(y):.6f},0,0,{math.sin(y):.6f}\n")
    open_files(pg, "mt_q.csv")
    found_chip(pg, "angles").click()
    pg.wait_for_function("() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).length === 3")
    names = sorted(pg.evaluate("() => window.__sv.state().runs.find(r => r.format === 'derived').signals.map(s => s.name)"))
    assert names == ["ahrs euler.pitch", "ahrs euler.roll", "ahrs euler.yaw"], names


def test_end_to_end_recording_its_layers_and_its_events(pg):
    """N9 / N8: Name your signals ▸ An end-to-end recording ▸ Make it - *End to end* opens a tab per layer and the
    navigation's checks; the Checks panel lists the events the file gave by itself (also for a CSV)"""
    pg.evaluate("window.__sv.setState({ namingOpen: true })")
    dlg = pg.locator(".dialog.naming")
    dlg.wait_for()
    dlg.locator(".naming-end-to-end").click()
    assert "gdn.course_cmd" in dlg.locator(".naming-header").inner_text() and "imu.gyro_z" in dlg.locator(".naming-header").inner_text()
    dlg.locator(".naming-make").click()
    pg.wait_for_function("window.__sv.state().runs.some(r => r.name.startsWith('my_recording_'))", timeout=20000)
    chip = found_chip(pg, "gnc")
    chip.click()
    # N16: a tab per stage of the chain, each named with its status mark ("✖ Guidance")
    pg.wait_for_function("['Physics model', 'Sensors', 'Guidance', 'Control', 'Actuators (servos)', 'Mixer', 'Navigation check'].every(n => window.__sv.state().ws.tabs.some(t => t.name === n || t.name.endsWith(' ' + n)))", timeout=30000)
    # the navigation's checks: three residuals, each with its limit
    lims = pg.evaluate("window.__sv.state().ws.tabs.find(t => t.name.endsWith('Navigation check')).plots.filter(p => !/^(How far|Height of)/.test(p.title)).map(p => p.signals[0].limits.hi)")
    assert lims == [2, 2, 5], lims
    pg.locator(".toast", has_text="The recording was checked").wait_for(timeout=30000)
    pg.evaluate("window.__sv.setState({ panel: 'log' })")
    pg.locator(".log-tabs [data-tab='events']").click()
    pg.locator(".log-list .log-row").first.wait_for(timeout=20000)
    kinds = pg.locator(".log-chips .chipbtn").all_inner_texts()
    assert any(k.startswith("States") for k in kinds) and any(k.startswith("Command steps") for k in kinds), kinds


def test_points_aimed_at_are_points_not_tracks(pg):
    """N10: wp.* and target.* are points aimed at - their values hold between steps, so they go on the map as points"""
    pg.evaluate("window.__sv.setState({ namingOpen: true })")
    dlg = pg.locator(".dialog.naming")
    dlg.wait_for()
    dlg.locator(".naming-none").click()
    dlg.locator(".naming-aim .naming-pick").check()
    dlg.locator(".naming-objects .naming-pick").check()
    dlg.locator(".naming-make").click()
    pg.wait_for_function("window.__sv.state().runs.some(r => r.name.startsWith('my_recording_aim_objects'))", timeout=20000)
    pg.locator(".obj-suggest-add").click()
    pg.wait_for_function(f"(({MAP})?.objects ?? []).length === 3")
    look = {o["name"]: o.get("aim") for o in S(pg, f"({MAP}).objects")}
    assert look == {"6dof": None, "wp": "waypoint", "target": "target"}, look


def test_attitudes_in_one_place(pg):
    """N11: a map's objects in the attitude view - one centre, each turned by its angles, their differences in a box"""
    pg.evaluate("window.__sv.setState({ namingOpen: true })")
    dlg = pg.locator(".dialog.naming")
    dlg.wait_for()
    dlg.locator(".naming-none").click()
    dlg.locator(".naming-truthnav .naming-pick").check()
    dlg.locator(".naming-make").click()
    pg.wait_for_function("window.__sv.state().runs.some(r => r.name.startsWith('my_recording_truthnav'))", timeout=20000)
    pg.locator(".obj-suggest-add").click()
    pg.wait_for_function(f"(({MAP})?.objects ?? []).length === 2")
    pg.locator(".plot").first.locator(".plot-more").click()
    pg.get_by_text("Attitudes in one place").first.click()
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.plots.some(p => p.mode === 'att' && p.objects.length === 2))")
    pg.evaluate("window.__sv.setState(s => ({ cursor: { ...s.cursor, on: true, t1: 150 } }))")
    pg.wait_for_function("(window.__svAttitude || []).length === 2 && window.__svAttitude.every(a => typeof a.roll === 'number' && typeof a.yaw === 'number')", timeout=20000)
    rows = pg.locator(".att-table tbody tr")
    assert rows.count() == 2
    assert "°" in rows.nth(1).inner_text()
    pg.locator(".att-relative").check()
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.plots.some(p => p.mode === 'att' && p.attRelative))")
    pg.locator(".att-view-side").click()
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.plots.some(p => p.mode === 'att' && p.attAz === 270))")
    if os.environ.get("SV_SHOTS"):
        pg.screenshot(path=os.path.join(os.environ["SV_SHOTS"], "attitude.png"))
    # owner, 2026-12-09: an attitude view opened on its own offers the objects already set on the map, and draws each
    # object as its own kind (changing the icon changes the model)
    ATT = "window.__sv.state().ws.tabs.flatMap(t => t.plots).filter(p => p.mode === 'att')"
    assert pg.locator(".att-use-map").count() == 0                           # this one has them all
    pg.evaluate("""() => { const st = window.__sv.state(); st.commit(ws => { const tab = ws.tabs.find(t => t.plots.some(p => p.mode === 'att'));
        tab.plots.push({ id: 'att-own', title: '', signals: [], mode: 'att' }); tab.cols += 1; return ws; }); }""")
    btn = pg.locator(".att-use-map")
    btn.wait_for()
    assert "(2)" in btn.inner_text()
    btn.click()
    pg.wait_for_function(f"({ATT}).length === 2 && ({ATT}).every(p => (p.objects ?? []).length === 2)")
    assert pg.locator(".att-use-map").count() == 0
    pg.evaluate("""() => { const st = window.__sv.state(); st.commit(ws => { ws.tabs.flatMap(t => t.plots).find(p => p.id === 'att-own').objects[0].kind = 'missile'; return ws; }); }""")
    pg.wait_for_function("(window.__svAttitude || []).some(a => a.kind === 'missile')", timeout=20000)


def test_the_end_to_end_example_and_its_faults(pg):
    """N13: Help ▸ Examples ▸ guidance, control and navigation - End to end opens the layers; the events have
    the faults planted in it (svcore/example_data make_automations_example.build): the pitch rate that oscillates, the INS's. In
    MANUAL the pilot is on the surfaces and no roll command is recorded (GN8): no loop is said to be out of control there"""
    from test_features import open_example
    open_example(pg, "gncEndToEnd")
    chip = found_chip(pg, "gnc")
    chip.click()
    # N16: a tab per stage of the chain, each named with its status mark ("✖ Guidance")
    pg.wait_for_function("['Physics model', 'Sensors', 'Guidance', 'Control', 'Actuators (servos)', 'Mixer', 'Navigation check'].every(n => window.__sv.state().ws.tabs.some(t => t.name === n || t.name.endsWith(' ' + n)))", timeout=90000)
    pg.evaluate("window.__sv.setState({ panel: 'log' })")
    pg.locator(".log-tabs [data-tab='events']").click()
    pg.locator(".log-list .log-row").first.wait_for(timeout=90000)
    text = " | ".join(pg.locator(".log-list .log-row").all_inner_texts())
    assert "ctrl.q not following ctrl.q_cmd in TURN" in text and "ctrl.roll in MANUAL" not in text, text[:2000]
    assert "the velocity changes as the IMU did not feel" in text and "m apart for" in text, text[:2000]


def test_where_it_would_land_asks_which_objects_and_stays_on_the_map(pg):
    """owner, 2026-12-09: a map with several tracks (the physical model, the GPS...) - *Where it would land if it fell
    now* (the map's one command of this kind) asks which of them, a box per object; one unticked gets no impact point;
    nothing but the map changes (no extra tab or plot)."""
    pg.evaluate("window.__sv.setState({ namingOpen: true })")
    dlg = pg.locator(".dialog.naming")
    dlg.wait_for()
    dlg.locator(".naming-none").click()
    dlg.locator(".naming-truthnav .naming-pick").check()
    dlg.locator(".naming-make").click()
    pg.wait_for_function("window.__sv.state().runs.some(r => r.name.startsWith('my_recording_truthnav'))", timeout=20000)
    pg.locator(".obj-suggest-add").click()
    pg.wait_for_function(f"(({MAP})?.objects ?? []).length === 2")
    names = [o["name"] for o in S(pg, f"({MAP}).objects")]
    tabs = S(pg, "window.__sv.state().ws.tabs.map(t => t.plots.length)")
    pg.locator(".plot").first.locator(".plot-more").click()
    assert pg.get_by_text("Continue to the ground").count() == 0
    pg.get_by_text("Where it would land if it fell now").first.click()
    boxes = pg.locator(".dialog.small .prompt-many input")
    boxes.first.wait_for()
    assert boxes.count() == 2 and all(boxes.nth(i).is_checked() for i in range(2))
    boxes.nth(1).uncheck()
    if os.environ.get("SV_SHOTS"):
        pg.screenshot(path=os.path.join(os.environ["SV_SHOTS"], "fall_which.png"))
    ok = pg.locator(".dialog.small .btn.primary")
    ok.click()                                                               # which objects
    pg.locator(".dialog.small input:not([type=checkbox])").wait_for()
    ok.click()                                                               # no ballistic coefficient
    pg.wait_for_function(f"(({MAP})?.objects ?? []).length === 3", timeout=30000)
    added = S(pg, f"({MAP}).objects")[2]
    assert "-shadow-" in added["id"] and added["aim"] == "impact" and names[0] in added["name"] and names[1] not in added["name"], added
    assert S(pg, "window.__sv.state().ws.tabs.map(t => t.plots.length)") == tabs
    if os.environ.get("SV_SHOTS"):
        pg.screenshot(path=os.path.join(os.environ["SV_SHOTS"], "trail_row.png"))


def _two_bodies(path, lat0):
    """a file with two falling tracks (one named for no class: "other") and a fixed target point"""
    t = np.arange(0, 40, 0.5)
    with open(path, "w") as f:
        f.write("time,uav.lat,uav.lon,uav.alt,probe.lat,probe.lon,probe.alt,target.lat,target.lon,target.alt\n")
        for x in t:
            f.write(f"{x:.1f},{lat0 + 1e-4 * x:.7f},{35.0 + 1e-4 * x:.7f},{900 - 5 * x:.1f},"
                    f"{lat0 + 2e-4 * x:.7f},{35.01 + 1e-4 * x:.7f},{1200 - 8 * x:.1f},{lat0 + 0.01:.7f},35.02,0\n")


def test_where_it_would_land_offers_every_files_tracks_and_one_undo_takes_them_away(pg):
    """FI 5c (owner, 2026-12-10: "it offers only two objects to continue, not all the objects"): four tracks of two
    files on one map - all four offered and ticked (the class "other" no longer leaves a track out), a marked point
    listed greyed with its reason, "All" one click; the points come in one commit (one Ctrl+Z takes all of them off the
    map) and the message's Undo takes the made signals away too."""
    _two_bodies(os.path.join(pg.env["data"], "fi_a.csv"), 32.0)
    _two_bodies(os.path.join(pg.env["data"], "fi_b.csv"), 32.05)
    open_files(pg, "fi_a.csv", "fi_b.csv")
    btn = pg.locator(".obj-suggest-all-files")
    btn.wait_for()
    btn.click()
    pg.wait_for_function(f"(({MAP})?.objects ?? []).filter(o => !o.aim).length === 4", timeout=20000)
    before = S(pg, f"({MAP}).objects.length")
    tracks = S(pg, f"({MAP}).objects.filter(o => !o.aim).map(o => o.id)")
    derived0 = S(pg, "(s.runs.find(r => r.format === 'derived')?.signals ?? []).length")
    pg.locator(".plot").filter(has=pg.locator(".plot-more")).first.locator(".plot-more").click()
    pg.get_by_text("Where it would land if it fell now").first.click()
    dlg = pg.locator(".dialog.small")
    dlg.locator(".prompt-many").wait_for()
    boxes = dlg.locator(".prompt-many input")
    assert boxes.count() == before                                           # every object of the map listed
    on = dlg.locator(".prompt-many input:not([disabled])")
    assert on.count() == 4 and all(on.nth(i).is_checked() for i in range(4))
    if before > 4:                                                            # a marked point: greyed, with why
        off = dlg.locator(".prompt-many .acheck.off")
        assert off.count() == before - 4 and "a marked point" in off.first.inner_text()
    every = dlg.locator(".prompt-many-all")
    assert every.inner_text() == "None"
    every.click()                                                             # none
    assert not any(on.nth(i).is_checked() for i in range(4))
    assert every.inner_text() == "All (4)"
    every.click()                                                             # all: one click
    assert all(on.nth(i).is_checked() for i in range(4))
    dlg.locator(".btn.primary").click()
    pg.locator(".dialog.small input:not([type=checkbox])").wait_for()
    pg.locator(".dialog.small .btn.primary").click()                         # the drag estimated from each track
    pg.wait_for_function(f"({MAP}).objects.length === {before + 4}", timeout=60000)
    added = S(pg, f"({MAP}).objects.slice({before})")
    assert sorted(o["id"].split("-shadow-")[0] for o in added) == sorted(tracks)
    assert all(o["aim"] == "impact" for o in added)
    # each belongs to its own object: its line from it, its colour, dashed (all were red, their lines from the reference: 2026-12-27)
    own = {o["id"]: o for o in S(pg, f"({MAP}).objects")}
    assert all(o["aimFrom"] == o["id"].split("-shadow-")[0] and o["color"] == own[o["aimFrom"]]["color"] and o["track"] == "dash" for o in added)
    assert S(pg, "s.runs.find(r => r.format === 'derived').signals.length") == derived0 + 8
    pg.evaluate("document.activeElement && document.activeElement.blur()")
    pg.keyboard.press("Control+z")                                            # one step: all four points off the map
    pg.wait_for_function(f"({MAP}).objects.length === {before}")
    pg.keyboard.press("Control+y")
    pg.wait_for_function(f"({MAP}).objects.length === {before + 4}")
    pg.locator(".toast", has_text="where each would land").locator("button", has_text="Undo").click()
    pg.wait_for_function(f"({MAP}).objects.length === {before}", timeout=20000)
    pg.wait_for_function(f"(window.__sv.state().runs.find(r => r.format === 'derived')?.signals ?? []).length === {derived0}", timeout=20000)
