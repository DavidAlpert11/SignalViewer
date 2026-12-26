"""Create signals > IMU -> track: the accelerometers, attitude and GPS are found by their names, the initial
conditions are fields, and the computed track is put on a new map as an object."""
import math
import os

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, open_files, pg  # noqa: E402,F401


def _drive(path):
    """A car round a 40 m circle at 20 Hz for 60 s: IMU (FRD specific force), its attitude, its GPS."""
    t = np.arange(0, 60, 0.05)
    w = 2 * math.pi / 30
    r, g = 40.0, 9.7949
    th = w * t
    a = np.vstack([-r * w * w * np.sin(th), r * w * w * np.cos(th), -g + 0 * t])
    c, s = np.cos(th), np.sin(th)
    f = np.vstack([c * a[0] + s * a[1], -s * a[0] + c * a[1], a[2]])
    lat = 32.0 + (r * np.sin(th)) / 111_000
    lon = 34.8 + (r * (1 - np.cos(th))) / (111_000 * math.cos(math.radians(32)))
    cols = [t, *f, 0 * t, 0 * t, np.degrees(th), lat, lon, 50 + 0 * t]
    np.savetxt(path, np.column_stack(cols), delimiter=",", comments="", fmt="%.9g",
               header="Time,IMU.AccX,IMU.AccY,IMU.AccZ,ATT.Roll,ATT.Pitch,ATT.Yaw,GPS.Lat,GPS.Lng,GPS.Alt")


def test_imu_track_on_a_new_map(pg):
    _drive(os.path.join(pg.env["data"], "drive.csv"))
    open_files(pg, "drive.csv")
    pg.click("[aria-label='Create signals']")
    pg.locator(".analysis select.kind-select").select_option("ins")
    sec = pg.locator(".ins-section")
    sec.wait_for()
    pickers = sec.locator(".picker-btn")
    assert pickers.nth(0).inner_text().startswith("IMU.AccX")               # found by the names
    assert pickers.nth(3).inner_text().startswith("ATT.Roll")
    assert sec.locator("select[aria-label='Aiding']").input_value() == "gps"
    assert pickers.nth(6).inner_text().startswith("GPS.Lat")
    # the initial conditions: the car is already moving north at r * w
    v = 40 * 2 * math.pi / 30
    sec.locator("input[aria-label='Starting velocity North (m/s)']").fill(f"{v:.4f}")
    sec.locator(".afield:has-text('Velocity in') select").select_option("body")
    sec.locator("button.ins-create").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots.some(p => p.mode === '3d' && (p.objects || []).some(o => o.lat === 'derived/ins_gps_pos_lla.lat'))")
    names = pg.evaluate("window.__sv.state().runs.find(r => r.format === 'derived').signals.map(s => s.name)")
    for n in ("ins_gps_pos_ned.N", "ins_gps_pos_ned.E", "ins_gps_pos_ned.D", "ins_gps_vel_body.X", "ins_gps_pos_lla.lat", "ins_gps_pos_lla.alt"):
        assert n in names


def test_simulation_acceleration_with_stops(pg):
    """A simulation's own acceleration in NED (no gravity, no attitude): found as such, the stops held at zero."""
    hz = 50
    one = np.r_[np.zeros(3 * hz), np.full(5 * hz, 2.0), np.zeros(4 * hz), np.full(5 * hz, -2.0)]
    an = np.r_[np.tile(one, 2), np.zeros(3 * hz)] + 0.05
    t = np.arange(len(an)) / hz
    np.savetxt(os.path.join(pg.env["data"], "sim.csv"), np.column_stack([t, an, 0 * t, 0 * t]), delimiter=",",
               comments="", fmt="%.9g", header="time,acc_n,acc_e,acc_d")
    open_files(pg, "sim.csv")
    pg.click("[aria-label='Create signals']")
    pg.locator(".analysis select.kind-select").select_option("ins")
    sec = pg.locator(".ins-section")
    sec.wait_for()
    sec.locator(".afield:has-text('Axes') select").select_option("ned")
    assert sec.locator("text=Roll / pitch / yaw").count() == 0                   # no attitude for NED
    for i, name in enumerate(("acc_n", "acc_e", "acc_d")):
        sec.locator(".picker-btn").nth(i).click()
        pg.click(f".picker-list [role=option]:has-text('{name}')")
    sec.locator("input.ins-zupt").check()
    sec.locator("button.ins-create").click()
    pg.wait_for_selector(".toast:has-text('IMU track made')")
    text = pg.inner_text(".toast:has-text('IMU track made')")
    assert "acceleration without gravity" in text and "3 stops" in text
    pg.wait_for_function("window.__sv.state().runs.some(r => r.format === 'derived' && r.signals.some(s => s.name === 'ins_imu_only_pos_ned.N'))")


def test_six_dof_from_gyros_and_accelerometers(pg):
    """6DOF: a file with gyros, accelerometers and a GPS but no attitude - the gyros are chosen by themselves, the
    attitude is made from them and turns the object on the map."""
    t = np.arange(0, 60, 0.01)
    w = 2 * math.pi / 30
    r, g = 40.0, 9.7949
    th = w * t
    a = np.vstack([-r * w * w * np.sin(th), r * w * w * np.cos(th), -g + 0 * t])
    c, s = np.cos(th), np.sin(th)
    f = np.vstack([c * a[0] + s * a[1], -s * a[0] + c * a[1], a[2]])
    lat = 32.0 + (r * np.sin(th)) / 111_000
    lon = 34.8 + (r * (1 - np.cos(th))) / (111_000 * math.cos(math.radians(32)))
    np.savetxt(os.path.join(pg.env["data"], "sixdof.csv"), np.column_stack([t, *f, 0 * t, 0 * t, w + 0 * t, lat, lon, 50 + 0 * t]),
               delimiter=",", comments="", fmt="%.9g",
               header="Time,IMU.AccX,IMU.AccY,IMU.AccZ,IMU.GyrX,IMU.GyrY,IMU.GyrZ,GPS.Lat,GPS.Lng,GPS.Alt")
    open_files(pg, "sixdof.csv")
    pg.click("[aria-label='Create signals']")
    pg.locator(".analysis select.kind-select").select_option("ins")
    sec = pg.locator(".ins-section")
    sec.wait_for()
    assert "on" in sec.locator("button:has-text('Gyros - 6DOF')").get_attribute("class")
    assert sec.locator(".picker-btn").nth(3).inner_text().startswith("IMU.GyrX")
    sec.locator("input[aria-label='Starting velocity North (m/s)']").fill(f"{r * w:.4f}")
    sec.locator("input[aria-label='Starting roll (°)']").fill("0")
    sec.locator("input[aria-label='Starting pitch (°)']").fill("0")
    sec.locator("button.ins-create").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots.some(p => (p.objects || []).some(o => o.yaw === 'derived/ins_gps_15st_att.yaw'))")
    # the file's own GPS went on the map as the reference; the same once more without the GPS, started at it
    objs = "window.__sv.state().ws.tabs[0].plots.find(p => p.mode === 'geo' || p.mode === '3d').objects"
    assert pg.evaluate(f"{objs}.length") == 2
    pg.locator(".toast button:has-text('Compare')").first.wait_for()
    sec.locator("select[aria-label='Aiding']").select_option("none")
    assert sec.locator(".afield:has-text('Starting point') select").input_value() == "gps"
    sec.locator(".afield:has-text('Show on') select").select_option(index=0)                # the map made above
    sec.locator("button.ins-create").click()
    pg.wait_for_function(f"{objs}.length === 3 && {objs}.some(o => o.name === 'ins_imu_only')")
    pg.locator(".toast:has-text('IMU track made') button:has-text('Compare')").last.click()
    pg.wait_for_function("!!window.__sv.state().compareDialog")
    # the reference is the file's own (here its GPS), the newest solution compared with it
    pair = pg.evaluate("(() => { const p = window.__sv.state().ws.tabs[0].plots.find(p => p.mode === 'geo' || p.mode === '3d'); return [p.objects.find(o => o.id === p.primaryObject).name, p.objects.find(o => o.id === (p.relatedObjects || [])[0]).name]; })()")
    assert pair == ["GPS", "ins_imu_only"], pair


def test_gyros_never_hidden_and_a_solution_is_offered_as_an_object(pg):
    """TB7: a file with logged angles AND gyros says it has gyros (one click takes them); NED / ENU axes say why there is
    no attitude and lead back to the gyros. TB8: a solution computed without a map is offered by *Add an object* -
    its position on Earth made when it is added."""
    path = os.path.join(pg.env["data"], "drive_gyro.csv")
    _drive(path)
    rows = np.loadtxt(path, delimiter=",", skiprows=1)
    w = 2 * math.pi / 30
    gyro = np.column_stack([0 * rows[:, 0], 0 * rows[:, 0], w + 0 * rows[:, 0]])
    np.savetxt(path, np.column_stack([rows[:, :4], gyro, rows[:, 4:]]), delimiter=",", comments="", fmt="%.9g",
               header="Time,IMU.AccX,IMU.AccY,IMU.AccZ,IMU.GyrX,IMU.GyrY,IMU.GyrZ,ATT.Roll,ATT.Pitch,ATT.Yaw,GPS.Lat,GPS.Lng,GPS.Alt")
    open_files(pg, "drive_gyro.csv")
    pg.click("[aria-label='Create signals']")
    pg.locator(".analysis select.kind-select").select_option("ins")
    sec = pg.locator(".ins-section")
    sec.wait_for()
    assert "This file has gyros too" in sec.locator(".ins-has-gyros").inner_text()        # the angles chosen, the gyros said
    sec.locator(".afield:has-text('Axes') select").select_option("ned")
    assert "need no attitude" in sec.locator(".ins-no-att").inner_text()                   # NED: why, and the way back
    sec.locator(".ins-to-body").click()
    assert "on" in sec.locator("button:has-text('Gyros - 6DOF')").get_attribute("class")
    assert sec.locator(".picker-btn").nth(3).inner_text().startswith("IMU.GyrX")
    # a solution in NED only, not on a map
    sec.locator("input[aria-label='Starting velocity North (m/s)']").fill(f"{40 * w:.4f}")
    sec.locator(".acheck:has-text('Put the track on a map') input").uncheck()
    sec.locator("button.ins-create").click()
    pg.wait_for_selector(".toast:has-text('IMU track made')")
    sol = pg.evaluate("window.__sv.state().runs.find(r => r.format === 'derived').signals.find(s => s.op === 'ins').params.group.replace(/_pos_ned$/, '')")
    # Add an object on a new map: the solution is offered beside the file's GPS, and added with its position made
    pid = pg.evaluate("""() => { const st = window.__sv.state(); let id = 'pmap';
        st.commit((ws) => { ws.tabs[0].plots.push({ id, title: '', mode: 'geo', signals: [] }); return ws; }); return id; }""")
    pg.evaluate(f"window.__sv.setState({{ objectDialog: {{ plotId: '{pid}', objectId: null }} }})")
    row = pg.locator(f".obj-found-row[data-key$='|ins:{sol}']")
    row.wait_for()
    pg.locator(".obj-found-row .obj-found-check").evaluate_all("els => els.forEach(e => { if (e.checked) e.click(); })")
    row.locator(".obj-found-check").check()
    pg.locator(".obj-add-sel, .obj-add-all").first.click()
    pg.wait_for_function(f"window.__sv.state().ws.tabs[0].plots.find(p => p.id === '{pid}').objects?.some(o => o.name === '{sol}' && o.lat === 'derived/{sol}_pos_lla.lat')")
