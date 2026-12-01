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
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots.some(p => p.mode === 'geo' && (p.objects || []).some(o => o.lat === 'derived/ins_pos_lla.lat'))")
    names = pg.evaluate("window.__sv.state().runs.find(r => r.format === 'derived').signals.map(s => s.name)")
    for n in ("ins_pos_ned.N", "ins_pos_ned.E", "ins_pos_ned.D", "ins_vel_body.X", "ins_pos_lla.lat", "ins_pos_lla.alt"):
        assert n in names
