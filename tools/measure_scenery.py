"""The landscape with what stands on it by rule (MAP M7, app/scenery.py): pictures of eight unlike places, and what it costs.

    python tools/measure_scenery.py pictures OUT [--only desert,coast] [--dark]     before / after, free, from above, from the side (1100 x 700)
    python tools/measure_scenery.py speed [--full] [--only "dense city"]            things, memory, the first picture, pictures a second: without and with

SV_CHROMIUM=/path/to/chromium: the browser (else Playwright's own). Drawing is by software unless the browser has a graphics card: `--full` makes
the app take its full mode then too. Every recording is made here (a small flight at each place); nothing is fetched.
"""
import argparse
import json
import math
import os
import shutil
import sys
import tempfile
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
M = 111_320.0
# unlike places on every continent; the code knows none of them
PLACES = {"dense city": (35.68, 139.75), "small town": (38.84, -97.61), "desert": (26.5, 8.0), "wet forest": (-3.2, -60.2),
          "high mountains": (27.72, 86.72), "farm land": (48.1, 1.7), "coast": (-33.75, 151.29), "snow": (-75.0, 20.0), "sea": (-75.0, -60.0)}
SEEN = "window.__svScenery && Object.values(window.__svScenery)[0]"
# without what stands: the page's request for it is answered *nothing there*
VIEWS = {"free": ".g3-cam-free", "above": ".g3-cam-above", "side": ".g3-cam-side"}


def flight(path, lat, lon, high=60.0, n=600, r=350.0):
    """A small recording: takes off, a round at `high` metres, and lands where it began (heights above its start)."""
    w = np.linspace(0, 2 * np.pi, n)
    alt = high * np.clip(np.minimum(np.arange(n), np.arange(n)[::-1]) / (n / 6), 0, 1)
    la, lo = lat + r * np.sin(w) / M, lon + r * (1 - np.cos(w)) / (M * math.cos(math.radians(lat)))
    with open(path, "w") as f:
        f.write("Time,Lat,Lon,RelAlt\n" + "".join(f"{i * 0.2:.1f},{a:.7f},{b:.7f},{h:.2f}\n" for i, (a, b, h) in enumerate(zip(la, lo, alt))))
    return str(path)


def open_map(pg, path, base="land", seconds=180):
    """The recording on a map of its own, on this ground; back once the ground is there. Returns how long it took."""
    t0 = time.time()
    pg.evaluate("(b) => window.__sv.setState({ geoBase: b })", base)
    pg.evaluate("""async (p) => { const j = async (u, o) => (await fetch(u, o)).json();
      await j('/api/files/open', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ paths: [p] }) });
      let runs = []; for (let i = 0; i < 100 && !runs.some((r) => r.format !== 'derived'); i++) { runs = await j('/api/runs'); await new Promise((r) => setTimeout(r, 100)); }
      const id = runs.filter((r) => r.format !== 'derived').at(-1).id, ws = structuredClone(window.__sv.state().ws), p0 = ws.tabs[0].plots[0];
      Object.assign(p0, { mode: '3d', signals: [], objects: [{ id: 'o1', name: 'UAV', kind: 'drone', kindSet: true, color: '#d9480f', lat: id + '/Lat', lon: id + '/Lon', alt: id + '/RelAlt', altRef: 'home', trail: true }] });
      window.__sv.setState({ runs, ws }); }""", path)
    pg.wait_for_function("() => { const g = window.__svGlobe; return !!g && !g.widget.isDestroyed() && g.widget.scene.globe.tilesLoaded && !!document.querySelector('.globe3d-host:not(.arriving)'); }",
                         timeout=seconds * 1000, polling=100)
    return time.time() - t0


def settled(pg, seconds=180):
    pg.wait_for_function(f"() => {{ const s = {SEEN}; return !s || s.settled; }}", timeout=seconds * 1000, polling=100)
    try:                                                 # (drawn by software in the full mode the far hills take minutes: what is there is enough)
        pg.wait_for_function("window.__svGlobe.widget.scene.globe.tilesLoaded", timeout=seconds * 1000, polling=200)
    except Exception as e:
        if "Timeout" not in str(e):
            raise
    return pg.evaluate(f"(() => {{ const s = {SEEN}; return s ? {{ things: s.things, bytes: s.bytes, kinds: s.kinds }} : null; }})()")


def frames(pg, seconds=8):
    """Pictures a second while the camera goes round the track."""
    return pg.evaluate("""async (sec) => { const { widget: w, Cesium: C } = window.__svGlobe; let n = 0; const t0 = performance.now();
      const ray = w.camera.getPickRay(new C.Cartesian2(w.canvas.clientWidth / 2, w.canvas.clientHeight / 2)), at = w.scene.globe.pick(ray, w.scene) ?? C.Cartesian3.clone(w.camera.positionWC);
      const r = Math.max(50, C.Cartesian3.distance(at, w.camera.positionWC)), p = w.camera.pitch, h0 = w.camera.heading;
      while (performance.now() - t0 < sec * 1000) { w.camera.lookAt(at, new C.HeadingPitchRange(h0 + n * 0.01, p, r)); w.camera.lookAtTransform(C.Matrix4.IDENTITY); w.render(); n++; await new Promise((k) => setTimeout(k, 0)); }
      return n / ((performance.now() - t0) / 1000); }""", seconds)


def browser(p, full, url, dark=False):
    from measure_maps import HARDWARE_GL, PROBE, SOFT_GL
    b = p.chromium.launch(executable_path=os.environ.get("SV_CHROMIUM") or None, args=SOFT_GL)
    ctx = b.new_context(viewport={"width": 1500, "height": 860}, locale="en-US", color_scheme="dark" if dark else "light")
    ctx.add_init_script(PROBE)
    if full:
        ctx.add_init_script(HARDWARE_GL)
    pg = ctx.new_page()
    pg.goto(url)
    pg.wait_for_function("!!window.__sv")
    pg.evaluate("(t) => window.__sv.setState({ theme: t })", "dark" if dark else "light")
    return b, pg


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("pictures", "speed"))
    ap.add_argument("out", nargs="?", default=".")
    ap.add_argument("--only", default="")
    ap.add_argument("--dark", action="store_true")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--after", action="store_true", help="no pictures of before")
    a = ap.parse_args()
    from measure_maps import Server
    from playwright.sync_api import sync_playwright
    names = [n for n in PLACES if not a.only or n in a.only.split(",")]
    os.makedirs(a.out, exist_ok=True)
    home = tempfile.mkdtemp()
    srv = Server(ROOT)
    rows = []
    try:
        with sync_playwright() as p:
            for name in names:
                path = flight(os.path.join(home, name.replace(" ", "_") + ".csv"), *PLACES[name])
                for after in (False, True):
                    if a.after and not after:
                        continue
                    b, pg = browser(p, a.full, srv.url, a.dark)
                    if not after:
                        pg.route("**/api/scenery", lambda r: r.fulfill(status=204))
                    cdp = pg.context.new_cdp_session(pg)
                    cdp.send("Performance.enable")
                    first = open_map(pg, path)
                    t1 = time.time()
                    got = settled(pg)
                    more = time.time() - t1
                    cdp.send("HeapProfiler.collectGarbage")
                    heap = next(m["value"] for m in cdp.send("Performance.getMetrics")["metrics"] if m["name"] == "JSHeapUsedSize") / 2**20
                    if a.what == "speed":
                        row = {"place": name, "with": after, "first s": round(first, 1), "then s": round(more, 1), "heap MB": round(heap, 1), "things": (got or {}).get("things", 0), "sent MB": round((got or {}).get("bytes", 0) / 2**20, 2),
                               "pictures/s": round(frames(pg), 2), "server MB": round(srv.rss() or 0)}
                        rows.append(row)
                        print(json.dumps(row), flush=True)
                    else:
                        for view, press in VIEWS.items():
                            pg.click(press)
                            for _ in range(3):           # (the ground comes in steps: nothing more is asked for between one look and the next)
                                pg.wait_for_timeout(2500)
                                settled(pg)
                            f = os.path.join(a.out, f"{name.replace(' ', '_')}-{view}-{'dark' if a.dark else 'light'}-{'after' if after else 'before'}.png")
                            pg.locator(".globe3d").screenshot(path=f)
                        print(name, after, got and got["kinds"], flush=True)
                    pg.evaluate("""async () => { for (const r of await (await fetch('/api/runs')).json()) if (r.format !== 'derived') await fetch('/api/runs/' + r.id, { method: 'DELETE' }); }""")
                    b.close()
    finally:
        srv.close()
        shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    main()
