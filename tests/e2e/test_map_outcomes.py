"""PT-1 (owner, 2026-12-26): on the map each point says what became of it, from the moment it happened; a recording cut in the air says so,
one that hit the ground has its mark - and a landing has neither."""
import os

import numpy as np
import pytest

from test_features import env, open_files  # noqa: F401
from test_no_flat_map import _objects, gl  # noqa: F401

SHOTS = os.environ.get("SV_SHOTS")
TAGS = "((window.__svOutcomes || {}).tags || []).filter((g) => g.label.show).map((g) => g.label.text.replace(/[\\u2066-\\u2069]/g, ''))"
ENDS = "((window.__svOutcomes || {}).ends || []).filter((e) => e.label.show).map((e) => e.label.text)"


def _flight(env, name, down=2.0, cut=None, rest=8.0):
    """north at 20 m/s, 100 m up; waypoints: one on the way, one 300 m aside, one at the end; down at `down` m/s"""
    t = np.arange(0, 20 + 60 + 100 / down + rest, 0.2)
    h = np.interp(t, [0, 20, 80, 80 + 100 / down], [0, 100, 100, 0])
    lat = 32.0 + np.cumsum(np.where(h > 0.01, 20.0, 0.0)) * 0.2 / 110540
    at = lambda s: lat[np.searchsorted(t, s)]                                 # noqa: E731
    wla = np.where(t < 30, at(30), np.where(t < 60, at(60), at(80)))
    wlo = np.where((t >= 30) & (t < 60), 34.5 + 300 / 94400, 34.5)
    k = t <= (cut or t[-1])
    np.savetxt(os.path.join(env["data"], name), np.c_[t, lat, 34.5 + 0 * t, h, wla, wlo][k], delimiter=",", fmt="%.8f",
               header="time,uav.lat,uav.lon,uav.alt,wp.lat,wp.lon", comments="")


def _show(gl, env, name, **how):                                              # noqa: F811
    _flight(env, name, **how)
    open_files(gl, name)
    _objects(gl, name, {"uav": {"lat": "uav.lat", "lon": "uav.lon", "alt": "uav.alt", "kind": "uav", "color": "#2f7de1", "altRef": "home"},
                        "wp": {"lat": "wp.lat", "lon": "wp.lon", "aim": "waypoint", "color": "#7c4dff"}}, primaryObject="uav")


def test_each_waypoint_says_what_became_of_it_as_the_time_passes(gl, env):    # noqa: F811
    _show(gl, env, "landed.csv")
    gl.wait_for_function(f"({TAGS}).join('|').includes('1 ✓') && ({TAGS}).some((x) => /^2 · 300\\s*m$/.test(x)) && ({TAGS}).some((x) => /⚑ 3 ✓/.test(x))", timeout=60000)
    assert gl.evaluate(ENDS) == []                                            # a landing is no event
    gl.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, t1: 40 } })")
    gl.wait_for_function(f"({TAGS}).sort().join('|') === '1 ✓|2|3'", timeout=20000)   # the two that are ahead: their numbers alone
    if SHOTS:
        gl.wait_for_timeout(3000); gl.screenshot(path=os.path.join(SHOTS, "outcomes_on_the_way.png"))


@pytest.mark.parametrize("down, cut, says, not_says", [(40.0, None, "Hit the ground at ", "ends"), (2.0, 100.0, "ends here, ", "Hit")])
def test_how_it_ended(gl, env, down, cut, says, not_says):                    # noqa: F811
    _show(gl, env, f"end_{int(down)}.csv", down=down, cut=cut)
    gl.wait_for_function(f"({ENDS}).length === 1", timeout=60000)
    text = gl.evaluate(ENDS)[0]
    assert says in text and not_says not in text, text
    gl.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, t1: 30 } })")
    gl.wait_for_function(f"({ENDS}).length === 0", timeout=20000)             # not before it happened
    if SHOTS:
        gl.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: false } })")
        gl.wait_for_timeout(4000); gl.screenshot(path=os.path.join(SHOTS, f"outcomes_end_{int(down)}.png"))


def test_the_reports_page_says_the_same(env, tmp_path, gl_browser):           # noqa: F811
    from test_map_places_story_export import _post
    _flight(env, "report_end.csv", down=40.0)
    _post(env, "/api/files/open", {"paths": [os.path.join(env["data"], "report_end.csv")]})
    import json
    import urllib.request
    r = next(x for x in json.loads(urllib.request.urlopen(env["url"] + "/api/runs").read()) if x["name"] == "report_end.csv")["id"]
    objs = [{"name": "uav", "kind": "uav", "color": "#2f7de1", "lat": f"{r}/uav.lat", "lon": f"{r}/uav.lon", "alt": f"{r}/uav.alt"},
            {"name": "wp", "kind": "target", "color": "#7c4dff", "lat": f"{r}/wp.lat", "lon": f"{r}/wp.lon", "aim": "waypoint"}]
    path = str(tmp_path / "o.html")
    _post(env, "/api/export/image", {"path": path, "format": "html", "theme": "light", "plot": {"mode": "3d", "title": "x", "signals": [],
          "geo": {"objects": objs, "base": "offline", "primary": "uav"}, "scene": {"objects": objs, "primary": "uav"}}})
    page = gl_browser.new_context(viewport={"width": 1300, "height": 800}).new_page()
    page.goto("file://" + path)
    said = "[...document.querySelectorAll('#labels .aimn.done')].map((d) => d.textContent).join('|')"
    page.wait_for_function(f"window.__scene && window.__scene.state.gl && {said}.includes('Hit the ground')", timeout=60000)
    text = page.evaluate(said)
    assert "1 ✓" in text and "2 · 300" in text and "⚑ 3 ✓" in text and page.locator(".endm.impact").count() == 1, text
    if SHOTS:
        page.wait_for_timeout(1500); page.screenshot(path=os.path.join(SHOTS, "outcomes_report.png"))
    page.context.close()
