"""Nothing is drawn that was not measured (a receiver without a fix for 20 s): no line and no value there in a plot of the
app, no track and no vehicle on the map, no line and no value on the report's own page."""
import json
import math
import os
import subprocess
import sys
import urllib.request

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import empty_start  # noqa: E402
from test_features import env, pg  # noqa: E402,F401
from test_globe3d import AT_OBJECT  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _file(folder, lone=False):
    """A table of 50 Hz with a 5 Hz receiver in it, without a fix from 40 to 60 s (`lone`: but for one, at 50 s)."""
    rows = ["time,phys.lat,phys.lon,phys.alt,gnss.lat,gnss.lon,gnss.alt"]
    for i in range(5000):
        x = i * 0.02
        lat, lon, alt = 47 + x * 1e-4, 8 + 1e-3 * math.sin(x / 30), 500 + 30 * math.sin(x / 5)
        g = f"{lat + 1e-6 * (i % 7):.7f},{lon:.7f},{alt + 0.1 * (i % 5):.2f}" if i % 10 == 0 and (not 40 < x < 60 or lone and i == 2500) else ",,"
        rows.append(f"{x:.2f},{lat:.7f},{lon:.7f},{alt:.2f},{g}")
    p = os.path.join(folder, "receiver.csv")
    with open(p, "w") as f:
        f.write("\n".join(rows) + "\n")
    return p


# the pixels of one colour in the plot between two times
INK = """([rgb, a, b]) => { const u = document.querySelector('.u-wrap'), cv = u.querySelector('canvas'), o = u.querySelector('.u-over').getBoundingClientRect(),
  r = cv.getBoundingClientRect(), k = cv.width / r.width, x = (t) => Math.round((o.left - r.left + o.width * t) * k), y0 = Math.round((o.top - r.top) * k);
  const d = cv.getContext('2d').getImageData(x(a), y0, x(b) - x(a), Math.round(o.height * k)).data; let n = 0;
  for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 100 && Math.abs(d[i] - rgb[0]) + Math.abs(d[i + 1] - rgb[1]) + Math.abs(d[i + 2] - rgb[2]) < 60) n++;
  return n; }"""


def _open(pg, path):
    urllib.request.urlopen(urllib.request.Request(pg.env["url"] + "/api/files/open", json.dumps({"paths": [path]}).encode(), {"Content-Type": "application/json"}))
    pg.evaluate("fetch('/api/runs').then(r => r.json()).then(runs => window.__sv.setState({ runs }))")
    pg.wait_for_selector(".sig")
    return pg.evaluate("window.__sv.state().runs.find((r) => r.format !== 'derived').id")


def _plot(pg, rid):
    pg.evaluate(f"""window.__sv.setState({{ cursor: {{ ...window.__sv.state().cursor, on: true, t1: 45 }}, ws: (() => {{ const ws = structuredClone(window.__sv.state().ws);
      const p = ws.tabs[0].plots[0], s = (n, color) => ({{ sig: '{rid}/' + n, color, width: 2, scale: 1, offset: 0 }});
      p.mode = 'time'; p.signals = [s('gnss.alt', '#ff0000'), s('phys.alt', '#0000ff')]; return ws; }})() }})""")
    pg.wait_for_function("document.querySelector('.u-wrap canvas') && (%s)([[0, 0, 255], 0.45, 0.55]) > 50" % INK, timeout=20000)


def test_a_plot_of_the_app_has_no_line_and_no_value_there(pg, tmp_path):
    rid = _open(pg, _file(str(tmp_path)))
    _plot(pg, rid)
    # (the time axis is the recording's 0 .. 100 s: the hole is its fifth from 0.4 to 0.6)
    assert pg.evaluate(INK, [[255, 0, 0], 0.43, 0.57]) == 0, "a line is drawn where the receiver gave nothing"
    assert pg.evaluate(INK, [[255, 0, 0], 0.1, 0.3]) > 50
    got = pg.evaluate(f"""fetch('/api/cursor', {{ method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify({{ signals: ['{rid}/gnss.alt', '{rid}/phys.alt'], t: 50 }}) }}).then((r) => r.json())""")["values"]
    assert got[f"{rid}/gnss.alt"] is None and got[f"{rid}/phys.alt"] is not None


def test_a_sample_alone_in_the_gap_is_a_dot_in_the_plot(pg, tmp_path):
    rid = _open(pg, _file(str(tmp_path), lone=True))
    _plot(pg, rid)
    assert pg.evaluate(INK, [[255, 0, 0], 0.49, 0.51]) > 6, "the one sample there was is not drawn"
    assert pg.evaluate(INK, [[255, 0, 0], 0.43, 0.48]) == pg.evaluate(INK, [[255, 0, 0], 0.52, 0.57]) == 0


LONE = """(() => { const { widget: w, Cesium: C } = window.__svGlobe; let n = 0;
  for (let i = 0; i < w.scene.primitives.length; i++) { const c = w.scene.primitives.get(i); if (c instanceof C.LabelCollection) for (let j = 0; j < c.length; j++) if (c.get(j).show && c.get(j).text === '●') n++; }
  return n; })()"""


@pytest.mark.parametrize("lone", [False, True])
def test_the_map_has_no_track_and_no_vehicle_there(env, gl_browser, tmp_path, lone):
    ctx = gl_browser.new_context(viewport={"width": 1200, "height": 800}, locale="en-US")
    page = ctx.new_page()
    page.env = env
    try:
        for r in json.loads(urllib.request.urlopen(env["url"] + "/api/runs").read()):
            urllib.request.urlopen(urllib.request.Request(env["url"] + f"/api/runs/{r['id']}", method="DELETE"))
        for f in ("autosave.json", "ui_settings.json"):       # (each case a new user: the work of the case before came back, with its file of the same name)
            if os.path.exists(os.path.join(env["home"], ".signalviewer", f)):
                os.remove(os.path.join(env["home"], ".signalviewer", f))
        empty_start(env["home"])
        page.goto(env["url"])
        page.wait_for_selector(".app")
        rid = _open(page, _file(str(tmp_path), lone))
        assert page.evaluate("window.__sv.state().runs.filter((r) => r.format !== 'derived').length") == 1
        page.evaluate(f"""window.__sv.setState({{ geoBase: 'offline', cursor: {{ ...window.__sv.state().cursor, on: true, t1: 20 }},
          ws: (() => {{ const ws = structuredClone(window.__sv.state().ws), p = ws.tabs[0].plots[0]; p.mode = '3d';
          p.objects = [{{ id: 'g', name: 'G', kind: 'drone', color: '#ff3030', lat: '{rid}/gnss.lat', lon: '{rid}/gnss.lon', alt: '{rid}/gnss.alt' }}]; return ws; }})() }})""")
        page.wait_for_function("!!window.__svGlobe", timeout=90000)
        page.wait_for_function(f"{AT_OBJECT}.model", timeout=60000)
        longest = """(() => { const { widget: w, Cesium: C } = window.__svGlobe; let most = 0;
          for (let i = 0; i < w.scene.primitives.length; i++) { const c = w.scene.primitives.get(i); if (c instanceof C.PolylineCollection)
            for (let j = 0; j < c.length; j++) { const l = c.get(j); if (l.positions.length > 40) for (let k = 1; k < l.positions.length; k++) most = Math.max(most, C.Cartesian3.distance(l.positions[k - 1], l.positions[k])); } }
          return most; })()"""
        page.wait_for_function(f"{longest} > 0", timeout=30000)
        assert page.evaluate(longest) < 60, "the track is joined across the hole (over 200 m)"
        page.wait_for_function(f"{LONE} === {int(lone)}", timeout=10000)          # the one fix there was: a dot
        page.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, t1: 45 } })")
        page.wait_for_function(f"!{AT_OBJECT}.model", timeout=20000)
        page.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, t1: 70 } })")
        page.wait_for_function(f"{AT_OBJECT}.model", timeout=20000)
    finally:
        ctx.close()


@pytest.mark.parametrize("lone", [False, True])
def test_the_reports_page_has_no_line_and_no_value_there(browser, tmp_path, lone):
    out = str(tmp_path / "r.html")
    subprocess.run([sys.executable, "-m", "signalviewer.cli", "report", "--auto", _file(str(tmp_path), lone), "--lang", "en", "--out", out], cwd=os.path.join(ROOT, "backend"),
                   env={**os.environ, "HOME": str(tmp_path)}, check=True, capture_output=True, timeout=240)
    page = browser.new_page()
    page.goto("file://" + out)
    page.wait_for_function("window.__svPage && window.__svPage.plots().length > 0")
    got = page.evaluate("""() => { const out = [];
      for (const p of window.__svPage.plots()) p.spec.signals.forEach((s, k) => { if (!/^gnss\\.(lat|lon|alt)$/.test(s.name) || p.spec.mode !== 'time') return;
        const xs = p.u.data[0], ys = p.u.data[k + 1]; let inside = 0;
        xs.forEach((x, i) => { if (x > 40.01 && x < 59.99 && Math.abs(x - 50) > 1e-3 && ys[i] !== null) inside++; });       // undefined there: the line goes on across it
        p.cursor = 45; p.renderLegend();
        out.push([s.name, inside, p.legend.querySelectorAll('.chip')[k].querySelector('.val').textContent,
          (p.u.series[k + 1].points.filter(p.u, k + 1) || []).map((i) => Math.round(xs[i] * 100) / 100)]); });
      return out; }""")
    assert got and all(n == 0 and v == "—" and dots == ([50] if lone else []) for _, n, v, dots in got), got
    scene = next((f for f in page.frames if f != page.main_frame and f.evaluate("typeof D !== 'undefined' && !!D.objects")), None)
    assert scene and scene.evaluate("D.objects.find((o) => o.name === 'gnss').cuts.length") == (2 if lone else 1)
    page.close()
