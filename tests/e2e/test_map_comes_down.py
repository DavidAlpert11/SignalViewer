"""IMP-1 / IMP-2 (owner, 2026-12-27): where something comes down is on the ground - a level flight at 700 m from the Carmel (440 m) over the
valley (40 m), on the map and in the report's 3D page.

    python -m pytest tests/e2e/test_map_comes_down.py -q
"""
import json
import os
import urllib.request

import numpy as np
import pytest

from test_features import env, open_files  # noqa: F401
from test_map_places_story_export import _post
from test_no_flat_map import _objects, gl  # noqa: F401

SHOTS = os.environ.get("SV_SHOTS")
# every ✕ on the map: its height, and the height of the ground drawn there
CROSSES = """(() => { const { widget: w, Cesium: C } = window.__svGlobe, out = []; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
  if (p instanceof C.LabelCollection) for (let k = 0; k < p.length; k++) if (p.get(k).text === '✕' && p.get(k).show) { const c = C.Cartographic.fromCartesian(p.get(k).position);
    out.push([c.height, w.scene.globe.getHeight(c) ?? null]); } } return out; })()"""


def _carmel(env, name="carmel.csv"):                                          # noqa: F811
    t = np.arange(0, 180, 0.2)
    np.savetxt(os.path.join(env["data"], name), np.c_[t, 32.72 - 0.10 * t / 180, 35.05 + 0.12 * t / 180, 700 + 0 * t], delimiter=",", fmt="%.8f",
               header="time,uav.lat,uav.lon,uav.alt", comments="")
    return name


def _fell_now(env, rid):                                                      # noqa: F811
    """the points of the command as it was until 1.64, kept in saved sessions: two made signals and an object"""
    src = [f"{rid}/uav.{k}" for k in ("lat", "lon", "alt")]
    lat, lon = (_post(env, "/api/derived", {"op": "ballistic", "sources": src, "params": {"out": f"impact_{k}", "group": "shadow"}, "name": f"shadow.{k}"})["id"] for k in ("lat", "lon"))
    return {"id": "uav-shadow-1", "name": "uav · lands if it fell now", "kind": "uav", "color": "#e5484d", "lat": lat, "lon": lon, "alt": None, "track": "dash", "aim": "impact", "aimFrom": "uav"}


def _run_id(env, name):                                                       # noqa: F811
    return next(x for x in json.loads(urllib.request.urlopen(env["url"] + "/api/runs").read()) if x["name"] == name)["id"]


def _at(gl, t):                                                               # noqa: F811
    gl.evaluate("(t) => window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, t1: t } })", t)


def test_a_point_of_a_saved_session_stands_on_the_ground(gl, env):            # noqa: F811
    open_files(gl, _carmel(env))
    shadow = _fell_now(env, _run_id(env, "carmel.csv"))
    gl.evaluate("fetch('/api/runs').then((r) => r.json()).then((runs) => window.__sv.setState({ runs }))")
    _objects(gl, "carmel.csv", {"uav": {"lat": "uav.lat", "lon": "uav.lon", "alt": "uav.alt", "kind": "uav", "color": "#2f7de1"}}, primaryObject="uav")
    gl.evaluate("""(o) => { const ws = structuredClone(window.__sv.state().ws); ws.tabs[0].plots[0].objects.push(o); window.__sv.setState({ ws }); }""", shadow)
    for t, ground in ((20, 440), (150, 40)):                                  # over the Carmel; over the valley
        _at(gl, t)
        gl.wait_for_function(f"{CROSSES}.length === 1 && {CROSSES}[0][1] !== null && window.__svGlobe.widget.scene.globe.tilesLoaded && Math.abs({CROSSES}[0][0] - {CROSSES}[0][1]) < 12", timeout=90000)
        assert abs(gl.evaluate(CROSSES)[0][0] - ground) < 60


def test_the_reports_page_has_it_where_it_is_now(env, tmp_path, gl_browser):  # noqa: F811
    _post(env, "/api/files/open", {"paths": [os.path.join(env["data"], _carmel(env, "page.csv"))]})
    r = _run_id(env, "page.csv")
    objs = [{"id": "uav", "name": "uav", "kind": "uav", "color": "#2f7de1", "lat": f"{r}/uav.lat", "lon": f"{r}/uav.lon", "alt": f"{r}/uav.alt"}, _fell_now(env, r)]
    path = str(tmp_path / "o.html")
    _post(env, "/api/export/image", {"path": path, "format": "html", "theme": "light", "plot": {"mode": "3d", "title": "x", "signals": [],
          "geo": {"objects": objs, "base": "offline", "primary": "uav", "cursor": 90}, "scene": {"objects": objs, "primary": "uav", "cursor": 90}}})
    page = gl_browser.new_context(viewport={"width": 1300, "height": 800}).new_page()
    page.goto("file://" + path)
    said = "[...document.querySelectorAll('#labels .aimn')].map((d) => [d.textContent, parseFloat(d.style.left)])"
    page.wait_for_function(f"window.__scene && window.__scene.state.gl && {said}.length", timeout=60000)
    at = page.evaluate(said)
    assert [x[0] for x in at] == ["✕"], at                                     # (it stopped at its sixtieth place, with 59 numbers behind it)
    page.evaluate("(() => { const s = document.querySelector('input[type=range]'); s.value = 150; s.dispatchEvent(new Event('input')); })()")
    page.wait_for_function(f"Math.abs({said}[0][1] - {at[0][1]}) > 60", timeout=20000)
    page.context.close()
