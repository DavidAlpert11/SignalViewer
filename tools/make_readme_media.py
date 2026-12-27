"""
Screenshots for the README and the docs (docs/images), made from the app itself:
it starts Signal Viewer on the example files with an empty home folder, drives it with Playwright
and takes the shots. Run it before a release so the pictures show the current interface.

    python tools/make_readme_media.py                 # everything
    python tools/make_readme_media.py --only 01 14    # names starting with these
    python tools/make_readme_media.py --only examples # W1 / W2: the welcome screen's card pictures
    SV_CHROMIUM=/path/to/chrome python tools/make_readme_media.py

Needs: playwright (+ a Chromium). The README's short films (45, 46: GIF, made frame by frame) need ffmpeg too;
the long films are made by make_demo_video.py / make_training_video.py.
Not made here (kept from a real screen): 06_3d_terrain.png - a headless browser draws the 3D view
on software WebGL. The map scenes (05 28 31 44 46 54 63) use Esri's satellite photos (FI 16, owner 2026-12-10: the
pictures look better on them; SV_README_MAP=osm / offline for another layer) and the terrain: run them on a computer
with the internet (`--only 05 28 31 44 46 54`, then tools/make_social_preview.py), else the map is empty.
Every picture is in the dark theme (owner, 1.22.0).
"""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tests", "e2e"))
from columns_ui import limit, optimize, part      # noqa: E402  - the ways of the Columns screen

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
README_MAP = os.environ.get("SV_README_MAP", "satellite")     # FI 16: the map layer of the README's map pictures
IMAGES = os.path.join(ROOT, "docs", "images")
MEDIA = os.path.join(ROOT, "docs", "media")          # the films (make_demo_video.py)
W, H = 1600, 900


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class App:
    """The app on a free port, with its own empty home (no autosave, no recent files)."""

    def __init__(self):
        self.home = tempfile.mkdtemp(prefix="sv-media-home-")
        self.data = tempfile.mkdtemp(prefix="sv-media-data-")
        for f in os.listdir(os.path.join(ROOT, "examples")):          # the examples' folders too (investigate/, sweeps/...)
            src = os.path.join(ROOT, "examples", f)
            (shutil.copytree(src, os.path.join(self.data, f)) if os.path.isdir(src) else shutil.copy(src, self.data))
        # a flight log with findings for the health check (vibration, EKF, errors)
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_test_bin.py"), os.path.join(self.data, "flight.bin"),
                        "--seconds", "120"], check=True, capture_output=True)
        self.port = free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        env = {**os.environ, "HOME": self.home, "USERPROFILE": self.home, "SV_EXAMPLES": self.data}
        self.proc = subprocess.Popen([sys.executable, os.path.join(ROOT, "run.py"), "--port", str(self.port), "--no-open"],
                                     cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(240):
            try:
                urllib.request.urlopen(self.url, timeout=1)
                return
            except Exception:
                time.sleep(0.5)
        raise RuntimeError("the app did not start")

    def path(self, name):
        return os.path.join(self.data, name)

    def close(self):
        self.proc.terminate()
        shutil.rmtree(self.home, ignore_errors=True)
        shutil.rmtree(self.data, ignore_errors=True)


# ----------------------------------------------------------------------------- helpers
def reset(app):
    """Every scene starts clean: close the files earlier scenes opened (one server for all)."""
    try:                                           # a MAVLink link an earlier scene left running
        urllib.request.urlopen(urllib.request.Request(app.url + "/api/mavlink/stop", data=b"{}", method="POST",
                                                      headers={"Content-Type": "application/json"}))
    except Exception:
        pass
    runs = json.loads(urllib.request.urlopen(app.url + "/api/runs").read())
    for r in runs:
        if r.get("format") != "derived":
            urllib.request.urlopen(urllib.request.Request(f"{app.url}/api/runs/{r['id']}", method="DELETE"))
        else:                                      # signals an earlier scene made (the hero's Δ Roll) are not this one's
            for s in r.get("signals", []):
                urllib.request.urlopen(urllib.request.Request(
                    f"{app.url}/api/derived/{urllib.parse.quote(s['id'].split('/', 1)[1])}", method="DELETE"))
    for name in ("autosave.json", "ui_settings.json", "sweep_autosave.json", "recent.json"):   # settings too (1.8: kept in the app folder) -
        try:                                             # the Hebrew scene must not leave the next ones in Hebrew
            os.remove(os.path.join(app.home, ".signalviewer", name))
        except OSError:                                  # (recent files: a picture shows the welcome as a new user sees it)
            pass


def page(browser, app, dark=True, scale=1):   # owner (1.22.0): every picture in the dark theme
    reset(app)
    ctx = browser.new_context(viewport={"width": W, "height": H}, color_scheme="dark" if dark else "light", device_scale_factor=scale)
    pg = ctx.new_page()
    pg.goto(app.url)
    pg.wait_for_selector(".app")
    pg.wait_for_timeout(400)
    return ctx, pg


def S(pg, expr):
    return pg.evaluate(f"(() => {{ const s = window.__sv.state(); return {expr}; }})()")


def open_api(pg, app, *names):
    """Open files the quick way (no dialog): the open endpoint, then the run list into the UI."""
    paths = [app.path(n) for n in names]
    pg.evaluate("""async (paths) => {
      await fetch('/api/files/open', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({paths})});
      const runs = await (await fetch('/api/runs')).json();
      window.__sv.setState({ runs });
    }""", paths)
    pg.wait_for_selector(".run-head")              # (a log's groups start closed: no signal row may show)
    pg.wait_for_timeout(300)


def open_dialog(pg, app, *names, slow=False):
    """Open files the way a user does: Ctrl+O, the folder, the files, Open."""
    pg.keyboard.press("Control+o")
    pg.wait_for_function("document.querySelector('.crumbs input') && document.querySelector('.crumbs input').value !== ''")
    pg.fill(".crumbs input", app.data)
    pg.press(".crumbs input", "Enter")
    pg.wait_for_timeout(500 if slow else 200)
    for i, n in enumerate(names):
        pg.locator(".dialog .dialog-body .fs-row", has_text=n).first.click(modifiers=["Control"] if i else [])
        pg.wait_for_timeout(300 if slow else 50)
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function(f"window.__sv.state().runs.filter(r => r.format !== 'derived').length >= {len(names)}")
    pg.wait_for_timeout(600)


def sig(pg, name, nth=0):
    return pg.locator(".sig", has_text=name).nth(nth)


def layout(pg, r, c):
    pg.click(".stage-bar .layout-btn")
    pg.click(f"[aria-label='Layout {r} × {c}']")
    pg.wait_for_timeout(200)


def select_plot(pg, k):
    pg.keyboard.press(str(k))
    pg.wait_for_timeout(80)


def apply_template(pg, tid):
    pg.evaluate(f"window.__sv.setState({{ templatesOpen: true, templatesSelect: {json.dumps(tid)} }})")
    btn = pg.locator(".tpl-actions .btn.primary")
    btn.wait_for()
    pg.wait_for_function("!document.querySelector('.tpl-actions .btn.primary').disabled")
    btn.click()
    pg.wait_for_function("!document.querySelector('.tpl-details')")
    pg.wait_for_timeout(1500)


def cursors(pg, t1, t2):
    pg.evaluate(f"window.__sv.setState({{ cursor: {{ on: true, dual: true, t1: {t1}, t2: {t2}, active: 1 }} }})")
    pg.wait_for_timeout(500)


def menu_item(pg, label, click=True):
    """A row of the open menu, also one inside one of its submenus (DS2: a menu is groups with a dozen top rows, the
    rest a hover away) - the submenus are opened one by one until the row shows (as tests/e2e menu_item)."""
    pg.locator(".menu.ctx").first.wait_for()
    rows = pg.locator(".menu.ctx button", has_text=label)
    if not rows.count():
        openers = pg.locator(".menu.ctx:not(.sub) .menu-subwrap > button[aria-haspopup=menu]")
        for i in range(openers.count()):
            openers.nth(i).hover()
            try:
                pg.locator(".menu.ctx.sub button", has_text=label).first.wait_for(timeout=600)
                break
            except Exception:
                continue
    if click:
        rows.first.click()
    return rows.first


def no_toasts(pg):
    pg.evaluate("document.querySelectorAll('.toast button[aria-label]').forEach(b => b.click())")
    pg.wait_for_timeout(200)


# a headless browser draws 3D on software WebGL: its "reduced quality" badge and the camera's one-line help
# are true on screen but not what the pictures are about
SHOT_HIDE = ".globe3d-light, .g3-cam-hint { display: none !important; }"


MAP_THERE = """() => { const h = [...document.querySelectorAll('.globe3d-host')].filter((x) => x.getClientRects().length);
  if (!h.length) return true;
  const w = window.__svGlobe && window.__svGlobe.widget; if (!w || w.isDestroyed() || h.some((x) => x.classList.contains('arriving'))) return false;
  w.scene.requestRender();
  for (let i = 0; i < w.imageryLayers.length; i++) if (w.imageryLayers.get(i).alpha < 1) return false;
  const g = w.scene.globe; window.__mapNow = { show: g.show, loaded: g.tilesLoaded, drawn: g._surface._tilesToRender.length, layers: w.imageryLayers.length };
  return g.show && g.tilesLoaded && g._surface._tilesToRender.length > 0; }"""        # (loaded with nothing drawn: an empty ground, seen behind a dialog)


def map_there(pg):
    """The owner (2026-12-09, 2026-12-26): a map is photographed only when it is all there - its ground seen, every tile of this view drawn, and
    still so a moment later (a tile that comes asks for finer ones). No picture at all is better than an empty map: this raises. No map: nothing to wait for."""
    left = time.time() + 300
    for _ in range(4):                                             # four looks in a row, half a second apart
        pg.wait_for_function(MAP_THERE, timeout=max(1.0, left - time.time()) * 1000, polling=250)
        pg.wait_for_timeout(500)
    pg.wait_for_function(MAP_THERE, timeout=60000, polling=250)


def shot(pg, name):
    no_toasts(pg)
    pg.add_style_tag(content=SHOT_HIDE)
    pg.mouse.move(W - 5, H - 5)
    pg.wait_for_timeout(300)
    map_there(pg)
    path = os.path.join(IMAGES, name + ".png")
    pg.screenshot(path=path)
    print("image", os.path.relpath(path, ROOT))




def sweeps_fresh(pg):
    """The Sweeps area with no study open (the studies are kept from the last scene)."""
    pg.locator(".areas .area-btn", has_text="Sweeps").click()
    pg.wait_for_selector(".sw-welcome, .sw-study-wrap")
    if pg.locator(".sw-pills .sw-tbl-pill .x").count():                  # Clear > Everything (1.20)
        pg.locator(".topbar .file-menu-btn").click()                     # CC2: File ▾ → Clear ▸ → Everything
        pg.locator(".menu.ctx button", has_text="Clear").first.hover()
        pg.locator(".menu.ctx button", has_text="Everything").click()
        pg.locator(".dialog-foot .btn").last.click()
    pg.wait_for_selector(".sw-welcome")
    no_toasts(pg)


def img_25_sweeps_data(b, app):
    """Sweeps / Data: the example's two sweeps as two tables and a third, merged with a source column;
    the merge box and Continue with in the side panel, the merged table's parallel plot."""
    ctx, pg = page(b, app)
    sweeps_fresh(pg)
    pg.locator(".sw-examples").click(); pg.locator(".menu.ctx button", has_text="two sweeps, merged").click()
    pg.wait_for_function("document.querySelectorAll('.tp-chip').length === 2")
    pg.locator(".sw-line-per [data-tab=runs]").click()
    pg.wait_for_selector(".pp canvas"); pg.locator(".pp-axis-name", has_text="_source").first.click()
    pg.locator(".sw-axis-menu button", has_text="Colour the lines by this").click(); pg.keyboard.press("Escape")
    pg.wait_for_timeout(600)
    shot(pg, "25_sweeps_data"); ctx.close()


def img_26_sweeps_split(b, app):
    """Sweeps / Results split by payload: one value of the condition, the best set per value."""
    ctx, pg = page(b, app)
    sweeps_fresh(pg)
    pg.locator(".sw-examples").click(); pg.locator(".menu.ctx button", has_text="Try an example").click()
    pg.wait_for_selector(".sw-steps")
    pg.locator(".sw-step-btn[data-step='roles']").click()
    part(pg, "scenarios")
    card = pg.locator(".sw-cond-card", has_text="scenario_payload_kg")
    card.locator("summary").click(); card.locator(".sw-split-toggle input").check()
    pg.locator(".sw-step-btn[data-step='roles']").click()
    for col, v in (("roll_error_deg", 5), ("overshoot_pct", 15)):
        limit(pg, col, "<=", v)
        pg.locator(f".sw-goal-table tr[data-col='{col}'] .sw-limit-met").first.wait_for()
    optimize(pg, "energy_wh", "min")
    pg.locator(".sw-step-btn[data-step='results']").click()
    bar = pg.locator(".sw-split-bar"); bar.wait_for()
    bar.locator(".sw-pill").nth(2).click()
    bar.locator(".linklike", has_text="Best combination per value").click()
    pg.wait_for_selector(".sw-split-table tbody tr"); pg.wait_for_timeout(800)
    shot(pg, "26_sweeps_split"); ctx.close()


# ----------------------------------------------------------------------------- scenes
def overview(pg, app):
    open_api(pg, app, "run_012.csv")
    layout(pg, 2, 2)
    for k, n in ((1, "Speed"), (2, "RPM"), (3, "Throttle"), (4, "EngineTemp")):
        select_plot(pg, k); sig(pg, n).click(); pg.wait_for_timeout(150)
    sig(pg, "DriveMode").click()                              # a text signal into plot 4: a state lane
    cursors(pg, 18, 34)
    pg.evaluate("window.__sv.setState({ inspectorOpen: true })")
    pg.wait_for_timeout(600)


def img_01_overview(b, app):
    ctx, pg = page(b, app); overview(pg, app); shot(pg, "01_overview"); ctx.close()


def img_02_dark_theme(b, app):
    ctx, pg = page(b, app, dark=True); overview(pg, app); shot(pg, "02_dark_theme"); ctx.close()


def compare_view(pg, app):
    open_api(pg, app, "run_012.csv", "run_013.csv", "run_014.csv")
    pg.click("[aria-label='Compare runs']")
    pg.wait_for_selector(".sim-row", timeout=30000)
    pg.wait_for_timeout(500)
    pg.locator(".sim-row").first.click()
    pg.wait_for_timeout(1200)


def img_03_compare_runs(b, app):
    ctx, pg = page(b, app); compare_view(pg, app); shot(pg, "03_compare_runs"); ctx.close()


def img_04_comparison_table(b, app):
    ctx, pg = page(b, app); compare_view(pg, app)
    pg.locator(".cmp-panel button", has_text="Table of all signals").first.click()
    pg.wait_for_selector(".cmp-dialog"); pg.wait_for_timeout(800)
    shot(pg, "04_comparison_table"); ctx.close()


def img_05_map_and_3d(b, app):
    ctx, pg = page(b, app); open_api(pg, app, "uav_flight.csv")
    apply_template(pg, "bi-position")
    pg.evaluate("b => window.__sv.setState({ geoBase: b })", README_MAP)   # the satellite photos (needs the internet)
    cursors(pg, 160, 160); pg.wait_for_timeout(8000)               # the terrain and the map tiles load
    for _ in range(2):              # until the 3D's tiles are refined (a fixed wait left them blurred on software WebGL)
        pg.wait_for_function("!!window.__svGlobe && window.__svGlobe.widget.scene.globe.tilesLoaded", timeout=60000)
        pg.wait_for_timeout(1500)
    shot(pg, "05_map_and_3d"); ctx.close()


# 06_3d_terrain.png is not made here: in a headless browser the 3D view runs on software WebGL and
# its camera cannot be placed reliably; that picture is kept from a real screen.


def img_07_ardupilot_attitude(b, app):
    ctx, pg = page(b, app); open_api(pg, app, "flight.bin")
    apply_template(pg, "bi-ap-attitude"); cursors(pg, 30, 30)
    shot(pg, "07_ardupilot_attitude"); ctx.close()


def img_08_vibration_spectrogram(b, app):
    ctx, pg = page(b, app); open_api(pg, app, "flight.bin")
    apply_template(pg, "bi-ap-vibration"); pg.wait_for_timeout(1500)
    shot(pg, "08_vibration_spectrogram"); ctx.close()


def log_panel(pg, app, tab):
    open_api(pg, app, "flight.bin")
    apply_template(pg, "bi-ap-vibration")
    pg.evaluate("window.__sv.setState({ panel: 'log', startCard: null })")
    pg.wait_for_selector(".log-panel, .health, [role='tab']")
    ids = {"Health": "health", "Events": "events", "Parameters": "params", "File": "file"}       # D7: the Checks view's tabs
    pg.locator(f"[role='tab'][data-tab='{ids.get(tab, tab)}']").first.click()
    pg.wait_for_timeout(1200)


def img_09_health_check(b, app):
    ctx, pg = page(b, app); log_panel(pg, app, "Health"); shot(pg, "09_health_check"); ctx.close()


def img_10_log_events(b, app):
    ctx, pg = page(b, app); log_panel(pg, app, "Events"); shot(pg, "10_log_events"); ctx.close()


def img_11_formula_editor(b, app):
    ctx, pg = page(b, app); open_api(pg, app, "run_012.csv")
    sig(pg, "Speed").click(); sig(pg, "RPM").click()
    pg.click("[aria-label='Create signals']")
    pg.locator(".analysis select.kind-select").select_option("fx")
    box = pg.locator(".analysis .fx-input textarea, .analysis .fx-input input, .analysis textarea").first
    box.click(); box.type("2*Speed - RP", delay=40)
    pg.wait_for_timeout(900)
    shot(pg, "11_formula_editor"); ctx.close()


def img_12_hebrew_rtl(b, app):
    ctx, pg = page(b, app); overview(pg, app)
    pg.evaluate("window.__sv.setState({ lang: 'he' })"); pg.wait_for_timeout(800)   # (CC1: in Settings)
    shot(pg, "12_hebrew_rtl"); ctx.close()


def img_13_template_library(b, app):
    ctx, pg = page(b, app); open_api(pg, app, "flight.bin")
    pg.evaluate("window.__sv.setState({ startCard: null, templatesOpen: true, templatesSelect: 'bi-ap-review' })")
    pg.wait_for_selector(".tpl-details"); pg.wait_for_function("!document.querySelector('.tpl-actions .btn.primary').disabled")
    pg.wait_for_timeout(600)
    shot(pg, "13_template_library"); ctx.close()


def img_14_smart_start(b, app):
    ctx, pg = page(b, app); open_dialog(pg, app, "flight.bin")
    pg.wait_for_selector(".start-card", timeout=20000); pg.wait_for_timeout(600)
    shot(pg, "14_smart_start"); ctx.close()


def img_15_segment_compare(b, app):
    ctx, pg = page(b, app); open_api(pg, app, "run_012.csv", "run_013.csv", "run_014.csv")
    pg.click("[aria-label='Compare runs']")
    pg.locator(".cmp-panel .seg.wide button", has_text="Segment").click()
    pg.locator(".seg-pick label:has-text('State signal') select").select_option("Gear")
    pg.wait_for_timeout(500)
    vals = pg.locator(".seg-pick label:has-text('Value') select option").all_inner_texts()
    pg.locator(".seg-pick label:has-text('Value') select").select_option(label=vals[min(3, len(vals) - 1)])
    pg.wait_for_selector(".sim-row", timeout=30000); pg.wait_for_timeout(600)
    pg.locator(".sim-row", has_text="Speed").first.click(); pg.wait_for_timeout(1500)
    shot(pg, "15_segment_compare"); ctx.close()


def fake_vehicle(port, stop):
    """An ArduCopter on UDP that circles and climbs: HEARTBEAT, ATTITUDE, GLOBAL_POSITION_INT, VFR_HUD."""
    import math
    from pymavlink.dialects.v20 import ardupilotmega as mavlink
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    mav = mavlink.MAVLink(None, srcSystem=1, srcComponent=1)
    t0, k = time.time(), 0
    while not stop.is_set():
        a = time.time() - t0
        ms = int(a * 1000)
        if k % 10 == 0:
            s.sendto(mav.heartbeat_encode(2, 3, 81 | 128, 4, 4).pack(mav), ("127.0.0.1", port))
        s.sendto(mav.attitude_encode(ms, 0.25 * math.sin(a * 0.9), 0.12 * math.cos(a * 1.3), (a * 0.4) % 6.28, 0, 0, 0).pack(mav), ("127.0.0.1", port))
        s.sendto(mav.global_position_int_encode(ms, int((32.8 + 0.0008 * math.sin(a * 0.2)) * 1e7), int((35.6 + 0.0008 * math.cos(a * 0.2)) * 1e7),
                                                int((60 + 2 * a) * 1000), int((20 + 2 * a) * 1000), 0, 0, 0, 0).pack(mav), ("127.0.0.1", port))
        s.sendto(mav.vfr_hud_encode(8 + math.sin(a), 8 + math.sin(a), int(a * 23) % 360, 55, 20 + 2 * a, 1.5).pack(mav), ("127.0.0.1", port))
        k += 1
        time.sleep(0.05)
    s.close()


def live_mavlink(pg, app, seconds=8.0):
    port = free_port()
    pg.locator(".topbar .file-menu-btn").click(); pg.locator(".menu.ctx button", has_text="Live links and settings").click()
    pg.wait_for_timeout(300)
    pg.locator(".link-structure").select_option("mav"); pg.locator(".link-conn").fill(f"udpin:127.0.0.1:{port}")
    pg.get_by_role("button", name="Connect and record").click()
    stop = threading.Event()
    th = threading.Thread(target=fake_vehicle, args=(port, stop), daemon=True); th.start()
    pg.wait_for_function("window.__sv.state().runs.some(r => r.format === 'tlog')", timeout=20000)
    pg.keyboard.press("Escape"); pg.mouse.click(W // 2, H - 30)
    layout(pg, 2, 1)
    select_plot(pg, 1); sig(pg, "ATTITUDE.roll").click(); sig(pg, "ATTITUDE.pitch").click()
    select_plot(pg, 2); sig(pg, "VFR_HUD.alt").click()
    pg.evaluate("window.__sv.setState({ follow: 30 })")
    pg.wait_for_timeout(int(seconds * 1000))
    return stop


def img_16_live_mavlink(b, app):
    ctx, pg = page(b, app); stop = live_mavlink(pg, app)
    pg.click(".mav-pill"); pg.wait_for_timeout(600)
    shot(pg, "16_live_mavlink"); stop.set(); ctx.close()


def img_17_fft_motor_orders(b, app):
    import numpy as np
    t = np.arange(0, 6, 0.001)
    acc = (np.sin(2 * np.pi * 95 * t) + 0.45 * np.sin(2 * np.pi * 190 * t) + 0.2 * np.sin(2 * np.pi * 285 * t)
           + 0.3 * np.random.default_rng(1).standard_normal(len(t)))
    np.savetxt(app.path("motor.csv"), np.column_stack([t, 5700 + 30 * np.sin(t), acc]), delimiter=",",
               header="Time,ESC.RPM,IMU.AccZ [m/s/s]", comments="", fmt="%.6g")
    ctx, pg = page(b, app); open_api(pg, app, "motor.csv")
    sig(pg, "IMU.AccZ").click()
    pg.wait_for_selector(".plot .u-over")
    pg.locator(".plot .mode-btn").first.click(); pg.locator(".menu.ctx button", has_text="FFT").first.click()
    pg.wait_for_selector(".plot select[aria-label='Motor orders']")
    pg.locator(".plot select[aria-label='Motor orders']").select_option(label="ESC.RPM")
    pg.locator(".plot select[aria-label='Propeller blades']").select_option("2")
    pg.wait_for_timeout(1200)
    shot(pg, "17_fft_motor_orders"); ctx.close()


def img_23_sweeps_goal(b, app):
    """Sweeps: the example's goal as one table (roll error <= 5 and overshoot <= 15 in every scenario,
    kp_roll at most 0.25, the least energy) - the count and the best set beside it."""
    ctx, pg = page(b, app)
    pg.locator(".areas .area-btn", has_text="Sweeps").click()
    pg.locator(".sw-examples").click(); pg.locator(".menu.ctx button", has_text="Try an example").click()
    pg.wait_for_selector(".sw-steps")
    pg.locator(".sw-step-btn[data-step='roles']").click()
    for col, v in (("roll_error_deg", 5), ("overshoot_pct", 15), ("kp_roll", 0.25)):
        limit(pg, col, "<=", v)
        pg.locator(f".sw-goal-table tr[data-col='{col}'] .sw-limit-met").first.wait_for()
    optimize(pg, "energy_wh", "min")
    pg.wait_for_selector(".ec-head .sw-best-line:has-text('best energy_wh')"); pg.wait_for_timeout(600)
    shot(pg, "23_sweeps_goal"); ctx.close()


def img_18_frames(b, app):
    ctx, pg = page(b, app); open_api(pg, app, "uav_flight.csv")
    pg.get_by_placeholder("Search signals").fill("GPS.Alt")          # D2: the list groups by prefix
    sig(pg, "Alt").click()
    pg.click("[aria-label='Create signals']")
    pg.locator(".analysis select.kind-select").select_option("frame"); pg.wait_for_timeout(400)
    pg.locator(".seg.wide button", has_text="A plot per axis").click()
    pg.get_by_role("button", name="Preview", exact=True).click()
    pg.wait_for_selector(".pv-plot canvas", timeout=20000); pg.wait_for_timeout(1200)
    shot(pg, "18_frames"); ctx.close()






# ----------------------------------------------------------------------------- 1.20 (the owner's notes)
def _many_signals(pg, app, n=30):
    """copter_flight.bin with n of its signals in one plot (an investigation)."""
    open_api(pg, app, "copter_flight.bin")
    pg.evaluate("""(n) => { const st = window.__sv.state(); const r = st.runs[0];
      const ids = r.signals.map((x) => x.id).filter((id) => /[/](ATT|RATE|IMU|VIBE|CTUN|RCOU)/.test(id)).slice(0, n);
      const pal = ['#1F6FC5','#D55E00','#00936B','#8E5CD9','#3C9BD4','#C98600','#A03582','#1C7142','#BA2604','#791AF9'];   // the app's TRACE_COLORS
      st.commit((ws) => { ws.tabs[0].plots[0].signals = ids.map((id, i) => ({ sig: id, color: pal[i % 10], width: 2, scale: 1, offset: 0 })); return ws; }); }""", n)
    pg.wait_for_selector(".legend-side .lrow"); pg.wait_for_timeout(1200)


def img_27_legend_side(b, app):
    """30 signals in one plot: the legend in a column beside it, the values aligned, one line in front."""
    ctx, pg = page(b, app)
    _many_signals(pg, app)
    pg.evaluate("window.__sv.setState({ cursor: { on: true, dual: false, t1: 150, t2: null } })"); pg.wait_for_timeout(800)
    pg.locator(".legend-side .lrow").nth(1).hover(); pg.wait_for_timeout(400)
    no_toasts(pg)
    path = os.path.join(IMAGES, "27_legend_side.png"); pg.screenshot(path=path); print("image", os.path.relpath(path, ROOT))
    ctx.close()


def img_28_map_by_mode(b, app):
    """The copter's track on the map coloured by its flight mode, with the key."""
    ctx, pg = page(b, app)
    open_api(pg, app, "copter_flight.bin")
    rid = S(pg, "s.runs[0].id")
    obj = {"id": "o1", "name": "Copter", "kind": "drone", "color": "#E5677A", "lat": f"{rid}/GPS[0].Lat [deg]",
           "lon": f"{rid}/GPS[0].Lng [deg]", "alt": f"{rid}/GPS[0].Alt [m]", "trail": True, "trackColor": "state", "colorSig": f"{rid}/MODE.Mode"}
    pg.evaluate("""(o) => window.__sv.state().commit((ws) => { const p = ws.tabs[0].plots[0];
        p.mode = 'geo'; p.xSignal = o.lon; p.signals = [{sig: o.lat, color: '#3D8BFD', width: 1.5, scale: 1, offset: 0}]; p.objects = [o]; return ws; })""", obj)
    pg.evaluate("b => window.__sv.setState({ geoBase: b })", README_MAP)   # the satellite photos (needs the internet)
    pg.wait_for_selector(".track-key", timeout=30000); pg.wait_for_timeout(2500)
    pg.locator(".plot").first.hover()                         # the map's bar shows on the map in use
    pg.locator(".geo-fit").first.click()                      # framed on the whole track (a short copter flight)
    pg.wait_for_timeout(1500)
    if pg.evaluate("!!window.__svGlobe"):
        pg.wait_for_function("window.__svGlobe.widget.scene.globe.tilesLoaded", timeout=60000)
    pg.mouse.move(5, H - 5); pg.wait_for_timeout(2500)
    shot(pg, "28_map_by_mode"); ctx.close()


def img_00_hero(b, app):
    """1.23: the README's first picture - judging a flight against its simulation (the release's main
    flow), dark, at 2x: the model (the golden run, ★) and the flight overlaid in four plots, Compare's
    verdict (2 of 7 signals outside the tolerances file the command line reads) and the worst failure's
    difference over time with its band. Offline (no map tiles). The flight / map / 3D picture of
    1.22 is 31_flight_map_3d (img_31_flight_map_3d, needs the internet for its map)."""
    reset(app)
    ctx = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=2, color_scheme="dark")
    pg = ctx.new_page()
    pg.goto(app.url); pg.wait_for_selector(".app"); pg.wait_for_timeout(400)
    pg.evaluate("window.__sv.setState({ theme: 'dark' })")
    sim, flight = app.path("sim_vs_flight/sim_attitude_doublets.mat"), app.path("sim_vs_flight/flight_attitude_doublets.bin")
    open_api(pg, app, "sim_vs_flight/sim_attitude_doublets.mat", "sim_vs_flight/flight_attitude_doublets.bin")
    ids = pg.evaluate("""async ([sim, flight, tol]) => {
      const runs = await (await fetch('/api/runs')).json();
      const s = runs.find((r) => r.path === sim), f = runs.find((r) => r.path === flight);
      await fetch('/api/runs/' + f.id, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ timeOffset: -104.369 }) });
      const t = await (await fetch('/api/compare/tolerances/load', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path: tol }) })).json();
      window.__sv.setState({ runs: await (await fetch('/api/runs')).json(), compareTol: t.tolerances, startCard: null });
      return [s.id, f.id]; }""", [sim, flight, app.path("sim_vs_flight/tolerances.json")])
    # the differences (flight - model), with the tolerance (3 deg) as their limits: where it fails shows
    ids += pg.evaluate("""async ([s, f]) => { const made = [];
      for (const [a, b, n] of [['ATT.Roll [deg]', 'ATT.Roll', 'Δ Roll'], ['ATT.Pitch [deg]', 'ATT.Pitch', 'Δ Pitch']]) {
        const r = await (await fetch('/api/derived', { method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ op: 'sub', sources: [`${f}/${a}`, `${s}/${b}`], params: { alignment: 'linear', pinned: [1] }, name: n }) })).json();
        window.__sv.setState({ runs: r.runs }); made.push(r.id); }
      return made; }""", ids)
    pg.evaluate("""([s, f, dr, dp]) => window.__sv.state().commit((ws) => {
      const tab = ws.tabs[0];
      const pair = (id, title, a, b) => ({ id, title, signals: [
        { sig: `${s}/${a}`, color: '#58A6FF', width: 4, scale: 1, offset: 0, dash: false, label: 'Model ★' },
        { sig: `${f}/${b}`, color: '#F2A33A', width: 1.5, scale: 1, offset: 0, label: 'Flight' }] });
      const diff = (id, title, sig, color) => ({ id, title, signals: [{ sig, color, width: 1.25, scale: 1, offset: 0, limits: { lo: -3, hi: 3 } }] });
      tab.name = 'Model vs flight';
      tab.plots = [pair('h-roll', 'Roll (deg)', 'ATT.Roll', 'ATT.Roll [deg]'), pair('h-pitch', 'Pitch (deg)', 'ATT.Pitch', 'ATT.Pitch [deg]'),
                   diff('h-droll', 'Roll: flight − model, tolerance ±3', dr, '#FF7B72'), diff('h-dpitch', 'Pitch: flight − model, tolerance ±3', dp, '#56D364')];
      tab.rows = 2; tab.cols = 2; tab.linkX = true; tab.active = 2;
      return ws; })""", ids)
    pg.evaluate("() => { const t = window.__sv.state().ws.tabs[0]; window.__sv.setState({ ranges: { [t.id]: [0, 95] } }); }")
    if pg.locator(".ov-head .ov-hide").count():                     # the overview strip: room for the plots
        pg.locator(".ov-head .ov-hide").first.click(force=True)
    pg.click("[aria-label='Compare runs']")
    pg.wait_for_selector(".judge-verdict li", timeout=60000)
    pg.locator(".golden-mark input").check()                        # the model is the golden run
    pg.locator(".cmp-panel").evaluate("e => e.scrollTop = 0")
    # the cursor on the worst place: the flight's roll 6.1 deg from the model's at 31.17 s (outside +-3)
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: false, t1: 31.171, t2: null, active: 1 } })")
    pg.wait_for_timeout(2500)
    shot(pg, "00_hero"); ctx.close()


def _zoom_globe_to_track(pg, steps=2):
    """The 3D map brought closer to its track: the wheel zooms toward the mouse, so it points at the middle of the
    track (projected from the scene's track lines), not at the plot's middle. The tiles are loaded first."""
    pg.wait_for_function("!!window.__svGlobe && window.__svGlobe.widget.scene.globe.tilesLoaded", timeout=60000)
    xy = pg.evaluate("""() => { const { widget: w, Cesium: C } = window.__svGlobe; const pts = [];
      const walk = (c) => { for (let i = 0; i < c.length; i++) { const p = c.get(i);
        if (p instanceof C.PolylineCollection) for (let j = 0; j < p.length; j++) pts.push(...p.get(j).positions);
        else if (p instanceof C.PrimitiveCollection) walk(p); } };
      walk(w.scene.primitives);
      if (!pts.length) return null;
      const s = C.SceneTransforms.worldToWindowCoordinates(w.scene, C.BoundingSphere.fromPoints(pts).center);
      const r = w.canvas.getBoundingClientRect();
      return s ? { x: r.left + s.x, y: r.top + s.y } : null; }""")
    g = pg.locator(".plot:has(.globe3d)").locator("canvas").first.bounding_box()
    pg.mouse.move(*((xy["x"], xy["y"]) if xy else (g["x"] + g["width"] / 2, g["y"] + g["height"] * 0.55)))
    for _ in range(steps):
        pg.mouse.wheel(0, -240); pg.wait_for_timeout(200)


def img_31_flight_map_3d(b, app):
    """M1 (1.22's first picture): one window, 2 x 2, dark, at 2x: the map (drawn in 3D since 1.28) with the track
    coloured by the flight mode and the vehicle at the cursor; altitude and Roll desired vs actual with
    the mode lane; the vibration behind the health check's finding - the cursor at the vibration
    (~140 s of the ArduPilot example), the findings docked beside the timeline. No signal list, no
    popups. tools/make_social_preview.py crops docs/images/social-preview.png from it."""
    reset(app)
    ctx = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=2, color_scheme="dark")
    pg = ctx.new_page()
    pg.goto(app.url); pg.wait_for_selector(".app"); pg.wait_for_timeout(400)
    pg.evaluate("window.__sv.setState({ theme: 'dark' })")
    pg.locator(".ex-card[data-example='ardupilot']").click()                  # as a user starts: the example
    # (EX: it opens on its own layout - a template's start card has no findings dock to wait for)
    pg.wait_for_function("window.__sv.state().busy === 0 && window.__sv.state().runs.some((r) => r.format === 'bin')", timeout=60000)
    pg.wait_for_function("window.__sv.state().ws.tabs.some((t) => t.name === 'Flight')")
    rid = S(pg, "s.runs.find((r) => r.format === 'bin').id")
    pg.evaluate("""(rid) => window.__sv.state().commit((ws) => {
      const tab = ws.tabs.find((t) => t.name === 'Flight');
      const sig = (n) => `${rid}/${n}`;
      const line = (n, color, width = 1.5) => ({ sig: sig(n), color, width, scale: 1, offset: 0 });
      for (const p of tab.plots) {
        for (const o of p.objects || []) { o.trackColor = 'state'; o.colorSig = sig('MODE.Mode'); o.trail = true; }
        if (p.mode === '3d') { p.showReadout = false; p.showEvents = false; p.followObject = null; }   // General camera: the whole track
      }
      tab.rows = 2; tab.cols = 2; tab.rowSizes = [1.3, 1]; tab.linkX = true;   // the map over 320 px: its key, not a chip
      tab.sharedStates = [sig('MODE.Mode')];
      tab.plots.push(                                   // 1.28: the tab has one map (its cameras cover 3D)
        { id: 'hero-alt', title: 'Altitude', signals: [line('CTUN.DAlt [m]', '#8FA3B8', 1.25), line('CTUN.Alt [m]', '#58A6FF', 1.75)] },
        { id: 'hero-roll', title: 'Roll', signals: [line('ATT.DesRoll [deg]', '#8FA3B8', 1.25), line('ATT.Roll [deg]', '#F2A33A', 1.75)] },
        { id: 'hero-vibe', title: 'Vibration', signals: [line('VIBE[0].VibeX [m/s/s]', '#4C9AFF'), line('VIBE[0].VibeY [m/s/s]', '#3FB950'),
          line('VIBE[0].VibeZ [m/s/s]', '#E5534B')] });
      ws.activeTab = tab.id; tab.active = 2;
      tab.plots = [tab.plots[0], tab.plots[tab.plots.length - 3], tab.plots[tab.plots.length - 2], tab.plots[tab.plots.length - 1]];
      return ws; })""", rid)
    # the map on the satellite photos (FI 16; before it OpenStreetMap's colours - the owner: more inviting than the dark
    # automatic one) (1.23: SV_HERO_MAP=auto - the offline map, on a computer without the internet)
    # demoGuide: null - the example's step line (RV5) takes the height that keeps the map out of the small-pane cards
    pg.evaluate("b => window.__sv.setState({ panel: null, startCard: { ...window.__sv.state().startCard }, findingsOpen: false, demoGuide: null, geoBase: b })",
                os.environ.get("SV_HERO_MAP", README_MAP))
    cursors(pg, 140.4, 140.4)
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, dual: false, t2: null } })")
    try:
        pg.wait_for_selector(".track-key", timeout=30000)
    except Exception:
        pg.screenshot(path=os.environ.get("SV_DEBUG_SHOT", "/tmp/sv31.png")); raise
    pg.wait_for_timeout(4000)
    # the 3D as the owner's example (2026-11-07): General camera, the whole track at an angle (the
    # default view looks down ~35 deg), brought closer with the wheel so the track fills the plot. The
    # wheel zooms toward the mouse, so it points at the middle of the track (projected from the scene's
    # track lines), not at the plot's middle - else the track drifts out of the view (and 3 steps
    # at the plot's middle went down into the ground). The tiles are loaded first.
    _zoom_globe_to_track(pg, steps=0)        # FI 2: the map opens framed on the whole track - a wheel step cut it
    pg.mouse.move(5, H - 5)
    pg.add_style_tag(content=".globe3d-bar { display: none !important }")      # a clean picture (the 3D's bar is in 28)
    for _ in range(2):                        # the photos at full detail (owner: let them load)
        pg.wait_for_function("window.__svGlobe.widget.scene.globe.tilesLoaded", timeout=180000)
        pg.wait_for_timeout(int(os.environ.get("SV_SAT_WAIT", "8000")))
    shot(pg, "31_flight_map_3d"); ctx.close()


def img_44_satellite_flight(b, app):
    """RD2: the still (see _satellite)."""
    ctx, pg = _satellite(b, app, 2)
    shot(pg, "44_satellite_flight"); ctx.close()


def _satellite(b, app, scale, zoom=None):
    """RD2 (owner, 2026-11-17): the README's map picture - the ArduPilot example over the satellite photos in 3D,
    on the real terrain, the tiles all loaded; the cursor in the middle of the track (the vehicle there) and,
    under the map on the same time, altitude and roll (desired vs actual) with the flight modes. Needs the
    internet (Esri's photos, the AWS terrain); without it the map is empty."""
    reset(app)
    ctx = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=scale, color_scheme="dark")
    pg = ctx.new_page()
    pg.goto(app.url); pg.wait_for_selector(".app"); pg.wait_for_timeout(400)
    pg.evaluate("window.__sv.setState({ theme: 'dark' })")
    pg.locator(".ex-card[data-example='ardupilot']").click()
    pg.wait_for_function("window.__sv.state().busy === 0 && window.__sv.state().runs.some((r) => r.format === 'bin')", timeout=60000)
    pg.wait_for_function("window.__sv.state().ws.tabs.some((t) => t.name === 'Flight')")
    rid = S(pg, "s.runs.find((r) => r.format === 'bin').id")
    pg.evaluate("""(rid) => window.__sv.state().commit((ws) => {
      const tab = ws.tabs.find((t) => t.name === 'Flight');
      const sig = (n) => `${rid}/${n}`;
      const line = (n, color, width = 1.5) => ({ sig: sig(n), color, width, scale: 1, offset: 0 });
      const map = tab.plots[0];
      for (const o of map.objects || []) { o.trackColor = 'state'; o.colorSig = sig('MODE.Mode'); o.trail = true; }
      if (map.mode === '3d') { map.showReadout = false; map.showEvents = false; map.followObject = null; }
      tab.plots = [map,
        { id: 'sat-alt', title: 'Altitude', signals: [line('CTUN.DAlt [m]', '#8FA3B8', 1.25), line('CTUN.Alt [m]', '#58A6FF', 1.75)] },
        { id: 'sat-roll', title: 'Roll', signals: [line('ATT.DesRoll [deg]', '#8FA3B8', 1.25), line('ATT.Roll [deg]', '#F2A33A', 1.75)] }];
      tab.rows = 3; tab.cols = 1; tab.rowSizes = [2.8, 1, 1]; tab.linkX = true;
      tab.sharedStates = [sig('MODE.Mode')];
      ws.activeTab = tab.id; tab.active = 1;
      return ws; })""", rid)
    pg.evaluate("() => window.__sv.setState({ panel: null, startCard: null, findingsOpen: false, geoBase: 'satellite' })")
    cursors(pg, 140.4, 140.4)
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, dual: false, t2: null } })")
    no_toasts(pg)
    pg.wait_for_function("!!window.__svGlobe && window.__svGlobe.widget.scene.globe.tilesLoaded", timeout=120000)
    xy = pg.evaluate("""() => { const { widget: w, Cesium: C } = window.__svGlobe; const pts = [];
      const walk = (c) => { for (let i = 0; i < c.length; i++) { const p = c.get(i);
        if (p instanceof C.PolylineCollection) for (let j = 0; j < p.length; j++) pts.push(...p.get(j).positions);
        else if (p instanceof C.PrimitiveCollection) walk(p); } };
      walk(w.scene.primitives);
      if (!pts.length) return null;
      const s = C.SceneTransforms.worldToWindowCoordinates(w.scene, C.BoundingSphere.fromPoints(pts).center);
      const r = w.canvas.getBoundingClientRect();
      return s ? { x: r.left + s.x, y: r.top + s.y } : null; }""")
    g = pg.locator(".plot:has(.globe3d)").locator("canvas").first.bounding_box()
    pg.mouse.move(*((xy["x"], xy["y"]) if xy else (g["x"] + g["width"] / 2, g["y"] + g["height"] * 0.55)))
    for _ in range(zoom if zoom is not None else int(os.environ.get("SV_SAT_ZOOM", "1"))):
        pg.mouse.wheel(0, -240 if zoom is None else -140); pg.wait_for_timeout(200)
    pg.mouse.move(5, H - 5)
    # a clean picture: the photo uncovered (the 3D bar, the vehicle's numbers box and the demo's line hidden)
    pg.add_style_tag(content=".globe3d-bar, .globe3d-readout, .demo-guide { display: none !important }")
    # the photos at full detail: wait until the globe has every tile, then a little longer
    pg.wait_for_timeout(3000)
    pg.wait_for_function("window.__svGlobe.widget.scene.globe.tilesLoaded", timeout=180000)
    pg.wait_for_timeout(int(os.environ.get("SV_SAT_WAIT", "15000")))
    return ctx, pg


# ----------------------------------------------------------------------------- RD3: short films for the README
def film(frames, name, fps=10, width=1200):
    """Frames (PNG files, in order) -> docs/images/<name>.gif: one palette for the whole film (no flicker),
    a pause on the last frame. ffmpeg needed."""
    d = os.path.dirname(frames[0])
    for i, f in enumerate(frames):
        os.replace(f, os.path.join(d, f"f{i:04d}.png"))
    for k in range(fps * 2):                                    # hold the end two seconds
        shutil.copy(os.path.join(d, f"f{len(frames) - 1:04d}.png"), os.path.join(d, f"f{len(frames) + k:04d}.png"))
    out = os.path.join(IMAGES, name + ".gif")
    vf = (f"scale={width}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=256:stats_mode=full[p];"
          f"[b][p]paletteuse=dither=sierra2_4a")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", os.path.join(d, "f%04d.png"),
                    "-vf", vf, "-loop", "0", out], check=True)
    shutil.rmtree(d, ignore_errors=True)
    print("film", os.path.relpath(out, ROOT), f"{os.path.getsize(out) // 1024} KB")


def frame(pg, d, frames):
    path = os.path.join(d, f"raw{len(frames):04d}.png")
    map_there(pg); pg.screenshot(path=path); frames.append(path)


def img_46_satellite_replay(b, app):
    """RD3: the satellite picture as a film - the cursor runs through the flight: the vehicle moves along its
    track on the photos while the cursor moves in altitude and roll."""
    ctx, pg = _satellite(b, app, 1, zoom=1)        # at 1x a full wheel step comes closer than at 2x: a smaller one
    pg.add_style_tag(content=SHOT_HIDE)
    d, frames = tempfile.mkdtemp(prefix="sv-film-"), []
    t = 30.0
    while t <= 232:
        pg.evaluate("t => window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: false, t1: t, t2: null } })", t)
        pg.wait_for_timeout(180)
        frame(pg, d, frames); t += 2.5
    film(frames, "46_satellite_replay")
    ctx.close()


def img_45_sweeps_filter(b, app):
    """RD3: Sweeps as a film - All runs with every run shown (Show: All), then a filter narrows energy, then roll
    error: the lines kept, the count above the plot (810 -> about 60) and the table follow every step."""
    ctx, pg = page(b, app)
    _table_runs(pg)
    pg.add_style_tag(content=SHOT_HIDE); pg.mouse.move(W - 5, H - 5)
    d, frames = tempfile.mkdtemp(prefix="sv-film-"), []

    def step(col, hi):
        pg.evaluate("([c, hi]) => window.__svSweeps.filter(c, { kind: 'ranges', ranges: [[0, hi]] })", [col, hi])
        pg.wait_for_function("window.__svSweeps.idle()", timeout=30000); pg.wait_for_timeout(250)
        frame(pg, d, frames)
    for _ in range(4):
        frame(pg, d, frames)                                     # the whole table first
    for hi in (110, 85, 65, 55, 50, 47, 45, 43):
        step("energy_wh", hi)
    frame(pg, d, frames)
    for hi in (4.5, 4, 3.5, 3.2, 3, 2.8, 2.6):
        step("roll_error_deg", hi)
    film(frames, "45_sweeps_filter", fps=3)
    ctx.close()


def _pareto(pg):
    pg.locator(".areas .area-btn", has_text="Sweeps").click()
    pg.locator(".sw-examples").click(); pg.locator(".menu.ctx button", has_text="Try an example").click()
    pg.wait_for_selector(".sw-steps")
    pg.locator(".sw-step-btn[data-step='roles']").click(); pg.wait_for_timeout(500)
    optimize(pg, "energy_wh", "min"); pg.wait_for_timeout(700)
    optimize(pg, "roll_error_deg", "min"); pg.wait_for_timeout(700)
    pg.locator(".sw-rankby select").select_option("pareto"); pg.wait_for_timeout(900)


def img_30_sweeps_pareto(b, app):
    """Sweeps: two objectives - the Pareto front, the balanced set starred."""
    ctx, pg = page(b, app)
    _pareto(pg)
    pg.locator(".sw-rankby .btn").click(); pg.wait_for_timeout(1500)
    shot(pg, "30_sweeps_pareto"); ctx.close()





# ----------------------------------------------------------------------------- 1.28: the tutorials' pictures
# the examples off the welcome screen (FR11), by their label in Help -> Examples
# CC16: the welcome's six are the simulation examples (+ Investigate, the ArduPilot log); the rest via Help -> Examples
MENU_LABEL = {"servoStep": "a simulation against its requirements", "gncEndToEnd": "guidance, control and navigation - end to end",
              "bridgeInspection": "a bridge inspection - simulation and field test",
              "ballistics": "exterior ballistics - a model against a firing", "engineMap": "an engine on a dyno",
              "serialLink": "a serial link, from bytes to signals", "gpsNmea": "a GPS receiver under a bridge",
              "canBus": "a CAN bus with its DBC", "sweepTable": "the settings that meet the limits in every scenario",
              "folderOfFlights": "a folder of recordings, a row each", "smartSweepDemo": "a smart sweep on your PC"}


def _example(pg, ex, ready, settle=1200):
    """Open a welcome-screen example as a new user does, and wait until it is drawn."""
    pg.wait_for_selector(".ex-card")                                    # the cards come with the list of examples
    if ex not in MENU_LABEL:
        pg.locator(f".ex-card[data-example='{ex}']").first.click()
    else:                                         # FR11: not one of the six cards - Help -> Examples
        pg.locator(".topbar .menubar-btn", has_text="Help").click()
        pg.locator(".menu.ctx button", has_text="Examples").click()
        pg.locator(".menu.ctx.sub button", has_text=MENU_LABEL[ex]).click()
    pg.wait_for_selector(ready, timeout=120000)
    pg.wait_for_function("window.__sv.state().busy === 0 && !document.querySelector('.job')", timeout=120000)
    pg.wait_for_timeout(settle)
    no_toasts(pg)


def img_20_sim_vs_flight(b, app):
    """docs/sim-vs-flight.md, steps 1-4 on the example (20 before, 21 Align time, 22 aligned, 23 the roll
    doublet up close, 24 Compare's ranking) - one session, as the tutorial goes."""
    ctx, pg = page(b, app)
    _example(pg, "simVsFlight", ".grid canvas", 2500)
    shot(pg, "20_sim_vs_flight_before")
    # the tutorial does the steps by hand: the example's line (it would keep offering *Align time*) is closed
    pg.evaluate("() => document.querySelector('.demo-guide button[aria-label]')?.click()")
    pg.locator(".run-head").filter(has_text="flight_attitude").first.click(button="right")
    menu_item(pg, "Align time with another file")
    pg.wait_for_selector("text=Signal correlation", timeout=60000); pg.wait_for_timeout(2500)
    shot(pg, "21_sim_vs_flight_align")
    pg.get_by_role("button", name="Apply", exact=True).first.click()
    pg.wait_for_function("window.__sv.state().runs.some((r) => Math.abs((r.timeOffset || 0) + 104.369) < 0.05)", timeout=30000)
    pg.wait_for_timeout(2000); no_toasts(pg)
    shot(pg, "22_sim_vs_flight_aligned")
    pg.evaluate("() => { const t = window.__sv.state().ws.tabs.find((x) => x.id === window.__sv.state().ws.activeTab); window.__sv.setState({ ranges: { [t.id]: [24, 40] } }); }")
    pg.wait_for_timeout(2000)
    shot(pg, "23_sim_vs_flight_overshoot")
    pg.evaluate("() => { const t = window.__sv.state().ws.tabs.find((x) => x.id === window.__sv.state().ws.activeTab); window.__sv.setState({ ranges: {} }); }")
    pg.click("[aria-label='Compare runs']")
    pg.wait_for_selector(".sim-row", timeout=60000); pg.wait_for_timeout(2000)
    shot(pg, "24_sim_vs_flight_compare"); ctx.close()


def img_32_replay(b, app):
    """32: a replay page in the browser (Report > Send it as one page); 33: the app as it was sent - two cursors
    with Δ in every chip, the plots' window on the timeline (RE1: then the report screen's HTML makes the page)."""
    ctx, pg = page(b, app)
    open_dialog(pg, app, "run_012.csv", "run_013.csv", "run_014.csv")   # EX: the three car runs are files, not an example
    pg.locator(".plot-empty-start .tpl-chips .chipbtn", has_text="Compare open files").click(timeout=30000)   # the empty plot's offer
    pg.wait_for_function("window.__sv.state().ws.tabs.some((t) => t.plots.some((p) => p.signals.length === 3))", timeout=30000)
    pg.wait_for_selector(".grid canvas"); pg.wait_for_timeout(1500); no_toasts(pg)
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 18, t2: 31, active: 2 } })")
    shot(pg, "33_send_replay_delta")
    pg.click(".areas button[data-area=report]")
    pg.wait_for_selector(".rd .replay-make", timeout=30000); pg.wait_for_timeout(1500)
    pg.locator(".replay-make").click()
    pg.wait_for_function("document.querySelector('.crumbs input') && document.querySelector('.crumbs input').value !== ''")
    pg.fill(".crumbs input", app.data); pg.press(".crumbs input", "Enter")
    pg.wait_for_function(f"document.querySelector('.crumbs input').value === {json.dumps(app.data)}")
    pg.fill(".savename input", "car-replay.html"); pg.click(".dialog-foot .btn.primary")
    path = app.path("car-replay.html")
    for _ in range(120):
        if os.path.exists(path) and os.path.getsize(path) > 10000:
            break
        pg.wait_for_timeout(500)
    rp = ctx.new_page()
    rp.goto("file://" + path, wait_until="domcontentloaded")
    rp.wait_for_function("window.__replay && document.querySelectorAll('.plot .u-over').length > 0", timeout=60000)
    rp.wait_for_timeout(1500)
    rp.screenshot(path=os.path.join(IMAGES, "32_replay_page.png")); print("image docs/images/32_replay_page.png")
    ctx.close()


def img_39_smart_sweep_demo(b, app):
    """The smart-sweep demo after three rounds: the next runs converge on the full grid's optimum."""
    ctx, pg = page(b, app)
    _help_example(pg, MENU_LABEL["smartSweepDemo"])                     # EX: no longer a welcome card
    pg.wait_for_selector(".dm-strip", timeout=60000)
    if pg.locator(".dm-reset").is_enabled():
        pg.locator(".dm-reset").click()
        pg.wait_for_function("document.querySelector('.dm-strip').dataset.round === '0'")
    for k in (1, 2, 3):
        pg.locator(".dm-next").click()
        pg.wait_for_function(f"document.querySelector('.dm-chart')?.dataset.points === '{k}' && "
                             "document.querySelector('[data-shot=demo]').dataset.settled === '1'", timeout=300000)
    pg.wait_for_timeout(1500)
    shot(pg, "39_smart_sweep_demo"); ctx.close()


def img_40_common_gains(b, app):
    """One set of gains for three drones: the shared answer, why the others fail."""
    ctx, pg = page(b, app)
    # EX: the three drones' study is the last step of *a smart sweep on your PC* - here its file is opened
    pg.evaluate("p => window.__svRequestStudy(p)", app.path(os.path.join("drones", "drones.svstudy.json")))
    pg.wait_for_selector("[data-shot][data-settled='1']", timeout=120000)
    pg.wait_for_function("window.__sv.state().busy === 0 && !document.querySelector('.job')", timeout=120000)
    pg.wait_for_timeout(2000); no_toasts(pg)
    shot(pg, "40_common_gains"); ctx.close()


def _table_runs(pg):
    """The tuning table on *Data*, a line per run (1.63: a table opens on its answer, Results)."""
    _example(pg, "sweepTable", ".sw-step-btn[data-flow=data]", 1500)
    pg.locator(".sw-step-btn[data-flow=data]").click()
    pg.wait_for_selector(".pp canvas", timeout=60000)
    if pg.locator(".sw-line-per [data-tab=runs]").count():           # (a table of combinations opens with a line for each of them)
        pg.locator(".sw-line-per [data-tab=runs]").click()
    pg.wait_for_function("window.__svSweeps.idle()", timeout=60000); pg.wait_for_timeout(1500)


def img_41_sweeps_all_runs(b, app):
    """The sweep table's results: All runs - a line per run across the parameters, each scenario and the outputs."""
    ctx, pg = page(b, app)
    _table_runs(pg)
    shot(pg, "41_sweeps_all_runs"); ctx.close()


def _what_changed(pg):
    """The Investigate example with the first step of its line done: the heavy run's tab, the two cursors around the
    roll's first jump, What changed? asked."""
    _example(pg, "investigate", ".grid canvas", 1500)
    _demo_steps(pg, "investigate", 1)
    pg.wait_for_selector(".wc-section", timeout=60000); pg.wait_for_timeout(2000)
    pg.evaluate("() => document.querySelector('.demo-guide button[aria-label]')?.click()")     # the answer, without the line
    pg.wait_for_timeout(400)


def img_42_report_process(b, app):
    """RE1: the report written beside its live page - it opens with The process in brief, a value of every sample
    in the text, the roll plot."""
    ctx, pg = page(b, app)
    _what_changed(pg)
    pg.click(".areas button[data-area=report]")
    pg.wait_for_selector(".rd .rd-text", timeout=30000)
    pg.locator(".rd-text").fill("# Heavy payload: the roll in gusts\n\nThe roll peaked at **{{ max({heavy_payload.csv:Roll}) :.1f }}°** at "
                                "{{ tmax({heavy_payload.csv:Roll}) :.1f }} s; motor 3 reached {{ max({heavy_payload.csv:Motor3}) :.0f }}.\n\n[[process]]\n\n[[tab1]]\n")
    pg.wait_for_function("(window.__sv.state().reportPreviewHtml || '').includes('Heavy payload')", timeout=60000)
    pg.wait_for_timeout(2500)
    shot(pg, "42_report_process"); ctx.close()


def img_43_what_changed(b, app):
    """What changed first around the roll error: every signal that left its usual range, in time order."""
    ctx, pg = page(b, app)
    _what_changed(pg)
    shot(pg, "43_what_changed"); ctx.close()


def img_47_what_changed_film(b, app):
    """RD4: What changed? as a film - the Investigate example, two cursors put around the roll's first jump, the
    question asked, and the answer: the signals that left their usual range in time order, who led whom."""
    ctx, pg = page(b, app)
    _example(pg, "investigate", ".grid canvas", 1500)
    pg.locator(".sig").filter(has=pg.get_by_text("Roll", exact=True)).first.click()
    pg.wait_for_timeout(800)
    # time 25-55 s: the roll's first jump wide enough to see the cursors pulled across it
    pg.evaluate("() => { const t = window.__sv.state().ws.tabs[0]; window.__sv.setState({ ranges: { [t.id]: [25, 55] } }); }")
    pg.wait_for_timeout(800)
    pg.add_style_tag(content=SHOT_HIDE); pg.mouse.move(W - 5, H - 5)
    d, frames = tempfile.mkdtemp(prefix="sv-film-"), []
    for _ in range(4):
        frame(pg, d, frames)                                      # the two runs, the roll's jump
    for t2 in (38.46, 38.62, 38.78, 38.94, 39.1, 39.24):          # the second cursor pulled across the jump
        pg.evaluate("t2 => window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 38.46, t2, active: 2 } })", t2)
        pg.wait_for_timeout(250); frame(pg, d, frames)
    pg.locator(".plot.active .plot-body").first.click(button="right", position={"x": 300, "y": 80})   # CC4: right-click
    item = menu_item(pg, "What changed?", click=False)
    btn = item.bounding_box()
    if btn and 0 <= btn["y"] and btn["y"] + btn["height"] <= H:
        pg.mouse.move(btn["x"] + btn["width"] / 2, btn["y"] + btn["height"] / 2); pg.wait_for_timeout(300)
        frame(pg, d, frames); frame(pg, d, frames)                # the question, under the pointer
        item.click()
    else:                                                         # (1.58: the plot's menu is taller than the window and
        item.evaluate("e => e.click()")                           # opens above it - DS2 reorders the menus)
    pg.wait_for_selector(".wc-section", timeout=60000); pg.wait_for_timeout(2000)
    pg.mouse.move(W - 5, H - 5); pg.wait_for_timeout(300)
    frame(pg, d, frames)
    film(frames, "47_what_changed", fps=3)
    ctx.close()


# ----------------------------------------------------------------------------- W2: the example cards' pictures
# (SV_EX_PICS: another folder - frontend/public is one of the UI's sources, a file written there makes the next
# `python run.py` build the UI again; e2e running at that moment would wait for it)
EX_PICS = os.environ.get("SV_EX_PICS") or os.path.join(ROOT, "frontend", "public", "examples")
EX_W, EX_H, EX_MAX_BYTES = 480, 270, 40_000
# what is hidden while the picture is taken: every text of the interface, so a picture serves both languages
EX_NO_TEXT = """.plot-head, .legend, .plot-title, .mode-bar, .plot-mode, .stage-bar, .toasts, .start-card, .tpl-strip, .plot-empty,
  .u-legend, .readout, .cursor-bar, .tl, .map-bar, .relation, .sw-shot-text, .geo-readout, .globe3d-readout,
  .g3-readout, .g3-cam-hint, .g3-seg-label, .globe3d-light, .map-layers, .map-dock { visibility: hidden !important; }"""


EX_DECISION = "iframe.sw-decision"


def _ex_ready(pg, ex):
    """The example's view has settled: nothing loading, the plots (or the study's view) drawn."""
    pg.wait_for_function("window.__sv.state().busy === 0 && !document.querySelector('.job')", timeout=60000)
    if ex.get("open") == "study":                      # the Sweeps panel marks its picture area when its answer is in
        # a guided example opens on its first step (no runs yet): the card shows what it ends with - Show the result
        pg.wait_for_timeout(2000)
        if pg.locator(".demo-finish").count():
            pg.locator(".demo-finish").click()
            pg.wait_for_timeout(1500)
            pg.wait_for_function("window.__sv.state().busy === 0 && !document.querySelector('.job')", timeout=120000)
            # its result a study's chart (the smart sweep), or its table of runs - then the table's parallel plot
            pg.wait_for_function("document.querySelector(\"[data-shot='study'][data-settled='1']\") || document.querySelector('.sw-raw tbody tr, .sw-sets-table tbody tr')", timeout=180000)
            if not pg.locator("[data-shot='study']").count():
                pg.locator(".sw-step-btn[data-flow=data]").click()
                pg.wait_for_selector(".pp canvas", timeout=60000); pg.wait_for_function("window.__svSweeps.idle()", timeout=60000)
        else:
            pg.wait_for_selector("[data-shot][data-settled='1']", timeout=120000)
    elif ex.get("open") == "sweep":                    # the table and its question: the results' parallel plot, or -
        # a study that opens on Decide (working assumptions) - its decision page with the offers in
        pg.wait_for_selector(f".sw-step-btn.on, {EX_DECISION}", state="attached", timeout=120000); pg.wait_for_timeout(1500)
        if not pg.locator(f".pp canvas, {EX_DECISION}").count():          # (1.63: it opens on Results; the picture is of its lines)
            pg.locator(".sw-step-btn[data-flow=data]").click()
        pg.wait_for_selector(f".pp canvas, {EX_DECISION}", state="attached", timeout=120000); pg.wait_for_function("window.__svSweeps.idle()", timeout=60000)
        if pg.locator(EX_DECISION).count():
            pg.wait_for_function("document.querySelector('iframe.sw-decision')?.contentDocument?.querySelector('#props .prop')", timeout=120000)
    elif ex.get("open") == "summary":                  # FL1: the folder summed up, a row per recording in Sweeps
        pg.wait_for_selector(".sw-raw tbody tr:nth-child(10)", timeout=120000)
        # its parallel plot is over the table: a line per recording
        pg.wait_for_selector(".pp canvas", timeout=60000); pg.wait_for_function("window.__svSweeps.idle()", timeout=60000)
    else:
        pg.wait_for_function("window.__sv.state().ws.tabs.some((t) => t.plots.some((p) => p.signals.length || (p.objects || []).length))", timeout=60000)
        pg.wait_for_selector(".grid canvas, .grid svg", timeout=30000)
    pg.evaluate("n => new Promise((r) => { const f = (k) => (k ? requestAnimationFrame(() => f(k - 1)) : r(true)); f(n); })", 6)
    pg.wait_for_timeout(600)                               # the first draw-in (W13.2) is done


def _ex_save(png: bytes, path: str) -> int:
    """The shot cropped to 16:9 around its centre, 480 x 270, WebP within 40 kB (lower quality if needed)."""
    import io
    from PIL import Image
    im = Image.open(io.BytesIO(png)).convert("RGB")
    w, h = im.size
    if w / h > 16 / 9:
        nw = int(h * 16 / 9)
        im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:
        nh = int(w * 9 / 16)
        im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    im = im.resize((EX_W, EX_H), Image.LANCZOS)
    for q in (80, 72, 64, 56, 48, 40):
        buf = io.BytesIO()
        im.save(buf, "WEBP", quality=q, method=6)
        if buf.tell() <= EX_MAX_BYTES:
            break
    with open(path, "wb") as f:
        f.write(buf.getvalue())
    return buf.tell()


def _welcome_recent(pg, app):
    """SX11: a returning user's recent list beside the examples - seven of the example files (five shown, "2 more")."""
    names = [f for f in sorted(os.listdir(app.data)) if os.path.isfile(app.path(f)) and not f.startswith(".")][:7]
    pg.evaluate("r => window.__sv.setState({ recent: r })",
                [{"path": app.path(n), "name": n, "folder": app.data, "kind": "file", "exists": True} for n in names])


def _welcome_pictures(pg):
    pg.wait_for_selector(".ex-card img", timeout=30000)
    pg.evaluate("Promise.all([...document.querySelectorAll('.ex-card img')].map((i) => i.complete ? 1 : new Promise((r) => { i.onload = i.onerror = r; })))")
    pg.wait_for_timeout(600)


def img_38_welcome_cards(b, app):
    """SX11: the welcome screen - the three ways into Sweeps and the six examples to start with in front, the
    recent files beside them."""
    ctx, pg = page(b, app)
    _welcome_pictures(pg)
    _welcome_recent(pg, app); pg.wait_for_selector(".recent-more")
    shot(pg, "38_welcome_cards"); ctx.close()


def img_69_welcome_gallery(b, app):
    """SX11: the welcome's gallery by area - every example (All), the recent list beside it."""
    ctx, pg = page(b, app)
    _welcome_pictures(pg)
    _welcome_recent(pg, app)
    pg.click(".ex-filter[data-area='all']")
    pg.wait_for_function("document.querySelectorAll('.examples-line .ex-card').length >= 18")
    pg.wait_for_timeout(400)
    shot(pg, "69_welcome_gallery"); ctx.close()


def img_examples(browser, app):
    """W2: the welcome screen's card pictures (frontend/public/examples/<id>.<theme>.webp), made by opening each
    example as a new user would, in both themes - the plot or map area (a study: its panel's picture area)
    only, no interface text. Run it before a release, with the README pictures (Releasing step 1)."""
    os.makedirs(EX_PICS, exist_ok=True)
    sets = json.loads(urllib.request.urlopen(app.url + "/api/examples").read())
    only = [x for x in os.environ.get("SV_EX_ONLY", "").split(",") if x]          # e.g. SV_EX_ONLY=car,sweepTable
    # owner, 2026-12-14: every card of the gallery has its picture (All shows them; the six of *Start here* first)
    # every example of the list: the gallery shows each as a card under All (MENU_LABEL names those Help -> Examples
    # opens too - they are cards as well since SX11; one with no card is skipped below)
    for ex in [x for x in sets if not only or x["id"] in only]:
        for theme in os.environ.get("SV_EX_THEMES", "dark,light").split(","):     # SV_EX_THEMES=light: one theme again
            ctx, pg = page(browser, app, dark=theme == "dark", scale=2)
            try:
                # maps: the built-in basemap while it opens (SV_CARD_MAP=offline, no internet: it stays)
                pg.evaluate(f"window.__sv.setState({{ theme: '{theme}', geoBase: 'offline' }})")
                pg.wait_for_selector(".ex-card")
                if pg.locator(".ex-filter[data-area=all]").count():
                    pg.locator(".ex-filter[data-area=all]").click()          # every card, not only the six of Start here
                if not pg.locator(f".ex-card[data-example='{ex['id']}']").count():      # a Help -> Examples one: no card
                    continue
                pg.locator(f".ex-card[data-example='{ex['id']}']").click()
                _ex_ready(pg, ex)
                if pg.locator(".globe3d").count():              # UR2: a map card - the track filling its plot
                    # the owner (2026-11-29): a clear map, the satellite picture (SV_CARD_MAP=offline
                    # without the internet), every tile loaded after the zoom, then a moment for the finest ones
                    pg.evaluate("b => window.__sv.setState({ geoBase: b })", os.environ.get("SV_CARD_MAP", "satellite"))
                    # the log's events are words drawn in the globe itself (no CSS hides them): off for the card
                    pg.evaluate("(() => { const ws = window.__sv.state().ws; window.__sv.setState({ ws: { ...ws, tabs: ws.tabs.map((t) => ({ ...t, plots: t.plots.map((p) => (p.mode === 'geo' || p.mode === '3d' ? { ...p, showEvents: false } : p)) })) } }); })()")
                    # the owner (2026-12-14): the whole track on the satellite photo - the map opens framed on it
                    # (FI 2), a wheel step cut it off
                    _zoom_globe_to_track(pg, steps=0)
                    pg.mouse.move(W - 5, 5)
                    pg.wait_for_timeout(1500)
                    pg.wait_for_function("window.__svGlobe.widget.scene.globe.tilesLoaded", timeout=90000)
                    pg.wait_for_timeout(6000)
                # texts drawn inside the plots and the map (the log's event names, object names): off for the picture
                pg.evaluate("(() => { const s = window.__sv.state(); window.__sv.setState({ logMarkers: 'off', mapPrefs: { ...s.mapPrefs, names: 'hidden' } }); })()")
                pg.evaluate("n => new Promise((r) => { const f = (k) => (k ? requestAnimationFrame(() => f(k - 1)) : r(true)); f(n); })", 6)
                pg.wait_for_timeout(400)
                pg.add_style_tag(content=EX_NO_TEXT)
                no_toasts(pg)
                pg.mouse.move(W - 5, 5)
                # a study: its shared-values chart (the values tried, which hold, the best) - no table, no words
                if pg.locator(EX_DECISION).count():
                    # the decision page as it opens: from its offers down (the recommendation, the compromise, the
                    # decision needed), 16:9 of its width - its words are the page's own, too small to read on a card
                    offers = pg.frame_locator(EX_DECISION).locator("#props")
                    offers.evaluate("e => e.scrollIntoView({ block: 'start' })")
                    pg.evaluate("document.querySelector('iframe.sw-decision').scrollIntoView({ block: 'start' })")
                    offers.evaluate("e => e.scrollIntoView({ block: 'start' })")
                    pg.wait_for_timeout(600)
                    box = offers.bounding_box()
                    png = pg.screenshot(clip={"x": box["x"], "y": box["y"], "width": box["width"], "height": box["width"] * 9 / 16})
                else:
                    area = {"study": "[data-shot] .cp-space-svg", "sweep": ".pp", "summary": ".pp"}.get(ex.get("open", ""), ".grid")
                    if ex.get("open") == "study" and not pg.locator(area).count():      # a study's result as its table's plot
                        area = ".pp"
                    png = pg.locator(area).first.screenshot()
                size = _ex_save(png, os.path.join(EX_PICS, f"{ex['id']}.{theme}.webp"))
                print("example picture", ex["id"], theme, f"{size / 1000:.1f} kB")
            except Exception as e:                          # one card failing must not stop the others
                print("FAILED example", ex["id"], theme, "-", str(e)[:300])
            finally:
                ctx.close()


def _report_parts(pg, app, he=False):
    """RE2: the two demo recordings open, the Report screen, the automatic report made of ready-made parts."""
    if he:
        pg.evaluate("() => window.__sv.setState({ lang: 'he' })")
    open_api(pg, app, "report_demo/mission_ref.csv", "report_demo/mission_gust.csv")
    pg.click(".areas button[data-area=report]")
    pg.wait_for_selector(".rd-parts .rd-cat-tracking", timeout=30000)
    pg.locator(".rd-ready .rd-lib-item").first.click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('[[differences]]')", timeout=20000)
    pg.wait_for_function("(window.__sv.state().reportPreviewHtml || '').includes('class=\"plot')", timeout=90000)
    pg.wait_for_timeout(3000)


def _preview_to(pg, text):
    """Scroll the live preview to the first heading / paragraph that has this text."""
    fr = next(f for f in pg.frames if f != pg.main_frame)
    fr.evaluate("""t => { const el = [...document.querySelectorAll('h1,h2,h3,p,strong')].find(e => e.textContent.includes(t));
      if (el) el.scrollIntoView({ block: 'start' }); }""", text)
    pg.wait_for_timeout(1500)


def img_48_report_parts(b, app):
    """RE2: the ready-made parts beside the text - ready reports, parts by category (commanded vs actual, navigation
    with the guessed reference, the scenario, comparing files) - and the automatic report's What to look at."""
    ctx, pg = page(b, app)
    _report_parts(pg, app)
    _preview_to(pg, "What to look at")
    shot(pg, "48_report_parts"); ctx.close()


def img_49_report_differences(b, app):
    """RE2: two runs of the same mission compared - the central region of the change, the first to diverge, the
    signals ranked, each zoomed on its own region."""
    ctx, pg = page(b, app)
    _report_parts(pg, app)
    pg.click(".rd-head .seg button:nth-child(3)")          # Preview: the page at the screen's width
    pg.wait_for_timeout(2500)
    _preview_to(pg, "The central region of the change")
    shot(pg, "49_report_differences"); ctx.close()


def img_66_report_runs(b, app):
    """1.50: several runs - a result with a rule names the different runs, and what else is different in exactly
    those runs (ten flights: the vibration above 20 in three of them)."""
    import glob
    ctx, pg = page(b, app)
    names = sorted(os.path.basename(f) for f in glob.glob(os.path.join(ROOT, "examples", "folder_of_flights", "*.bin")))
    open_api(pg, app, *("folder_of_flights/" + n for n in names))
    pg.click(".areas button[data-area=report]")
    pg.wait_for_selector(".rd-parts .rd-cat-compare", timeout=60000)
    pg.evaluate("""() => window.__sv.state().commit(w => { w.report = { title: '', intro: '', summary: '', lang: 'en', theme: 'light', scope: 'tab', ...(w.report ?? {}),
      doc: { v: 1, text: '# Ten flights\\n\\n[[summary]]\\n\\n## Vibration above 20\\n\\n[[runs mean VIBE[0].VibeZ > 20 | pattern {vehicle}_{date}]]\\n' } }; return w; })""")
    pg.wait_for_function("(window.__sv.state().reportPreviewHtml || '').includes('The different runs')", timeout=120000)
    pg.click(".rd-head .seg button:nth-child(3)")          # Preview: the page at the screen's width
    pg.wait_for_timeout(2500)
    _preview_to(pg, "Vibration above 20")
    shot(pg, "66_report_runs"); ctx.close()


def img_51_report_map(b, app):
    """RE2: the trajectory part - both runs' tracks on the map; then navigation errors one plot per axis."""
    ctx, pg = page(b, app)
    _report_parts(pg, app)
    pg.click(".rd-head .seg button:nth-child(3)")
    pg.wait_for_timeout(2500)
    _preview_to(pg, "The tracks on the map")
    pg.wait_for_timeout(3000)
    shot(pg, "51_report_map"); ctx.close()


def img_57_report_latex(b, app):
    """RE3: the automatic report turned into a LaTeX document (Written in -> LaTeX): the source beside the PDF this
    computer's TeX made - the plots as figures, the parts as sections and tables. Needs a LaTeX installed."""
    ctx, pg = page(b, app)
    _report_parts(pg, app)
    pg.locator(".rd-options").click(); pg.locator(".menu.ctx button", has_text="Source").hover()   # CC8: in ⚙
    pg.locator(".menu.ctx.sub button", has_text="LaTeX").click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('\\\\documentclass')", timeout=30000)
    pg.wait_for_selector(".rd-pdf-frame", timeout=180000)
    # the text from \\begin{document} (the parts as references), beside the PDF (a Chromium with its PDF view: SV_CHROMIUM)
    pg.evaluate("() => { const e = document.querySelector('.rd-text'); const i = e.value.indexOf('\\\\begin{document}'); e.scrollTop = e.scrollHeight * i / e.value.length - 20; }")
    pg.evaluate("() => { for (const t of [...document.querySelectorAll('.toast button[aria-label]')]) t.click(); }")
    pg.wait_for_timeout(4000)
    shot(pg, "57_report_latex"); ctx.close()


def img_50_report_parts_hebrew(b, app):
    """RE2: the same automatic report in Hebrew (the report's language follows the app's)."""
    ctx, pg = page(b, app)
    _report_parts(pg, app, he=True)
    _preview_to(pg, "פקודה / ביצוע")
    shot(pg, "50_report_parts_hebrew"); ctx.close()


def _help_example(pg, text):
    pg.locator(".topbar .menubar-btn", has_text="Help").click()
    pg.locator(".menu.ctx button", has_text="Examples").click()
    pg.locator(".menu.ctx.sub button", has_text=text).click()


def img_67_sweeps_welcome(b, app):
    """EV0a (1.52): the Sweeps welcome - Continue · I have results · Run from the app, each with its Examples."""
    ctx, pg = page(b, app)
    sweeps_fresh(pg); pg.wait_for_timeout(400)
    shot(pg, "67_sweeps_welcome"); ctx.close()


def img_68_sweeps_envelope(b, app):
    """EV0c / EV1 (1.52): the envelope typed in Columns (the example's PID study) - the values as in MATLAB, the
    runs in the envelope counted, linked parameters and the conditions on the inputs beside it."""
    ctx, pg = page(b, app)
    _help_example(pg, "an envelope run round after round")
    pg.wait_for_function("(window.__svStudy.state().path || '').endsWith('pid.svstudy.json')", timeout=60000)
    pg.locator(".sw-step-btn[data-flow='columns']").click()
    pg.wait_for_selector(".sw-step-btn[data-flow='columns'].on"); pg.wait_for_timeout(1500)
    no_toasts(pg)
    shot(pg, "68_sweeps_envelope"); ctx.close()


def img_70_sweeps_case(b, app):
    """SX8 (1.53): Run from the app - Try it with an example: a guided case after its round 1, its checklist above the
    steps (two lines ticked), the best set in Results."""
    ctx, pg = page(b, app)
    sweeps_fresh(pg)
    pg.locator(".sw-cases-open").click()
    pg.locator(".sw-case-pick[data-case=one_at_a_time]").click()
    pg.wait_for_selector(".sw-case[data-case=one_at_a_time] .cs-send")
    pg.locator(".cs-send").click()
    pg.wait_for_selector(".sw-case li[data-step='1'].done", timeout=120000)
    pg.locator(".cs-results").click()
    pg.wait_for_selector(".sw-flow[data-flow=results] [data-testid=sw-best]", timeout=60000); pg.wait_for_timeout(1500)
    no_toasts(pg)
    shot(pg, "70_sweeps_case"); ctx.close()


def _demo_steps(pg, ex, n):
    """The example's guide line (demoGuide.ts) taken `n` steps on: its button pressed, the line on the next step."""
    for k in range(1, n + 1):
        pg.wait_for_selector(f".demo-guide[data-demo={ex}][data-step='{k}'] .demo-next:not([disabled])", timeout=120000)
        pg.locator(".demo-guide .demo-next").click()
    pg.wait_for_selector(f".demo-guide[data-demo={ex}]:not([data-step='{n}'])", timeout=120000)   # the step's work is done


def _finish_demo(pg):
    """A step-by-step example (demoGuide.ts) taken to its end at once: its line's *Show the result*."""
    pg.wait_for_selector(".demo-guide .demo-finish", timeout=60000)
    pg.locator(".demo-guide .demo-finish").click()


def img_52_messages_recording(b, app):
    """MSG2: Help -> Examples -> a serial link, from bytes to signals, two steps of its line on - the link's two
    directions decoded by their structures (MSB / LSB first, 32-bit, float, bits, scales) into recordings of their own,
    plotted one plot per message."""
    ctx, pg = page(b, app)
    _help_example(pg, MENU_LABEL["serialLink"])
    _demo_steps(pg, "serialLink", 2)
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.name === 'rx_byte - messages')", timeout=60000)
    pg.evaluate("() => document.querySelector('.demo-guide button[aria-label]')?.click()")     # the picture is the recordings' plots
    pg.wait_for_timeout(1500)
    pg.evaluate("() => { for (const t of [...document.querySelectorAll('.toast button[aria-label]')]) t.click(); }")
    pg.wait_for_timeout(2500)
    shot(pg, "52_messages_recording"); ctx.close()


def _wide_panel(pg, w=640):
    """The side panel dragged wider by its edge (the structure's fields table wants room). Messages opens as a page on the
    whole stage (components/rail.ts) - nothing to drag then."""
    if not pg.locator(".main > .resizer").count():
        return
    r = pg.locator(".main > .resizer").first.bounding_box()
    pg.mouse.move(r["x"] + r["width"] / 2, r["y"] + 200)
    pg.mouse.down()
    pg.mouse.move(64 + w, r["y"] + 200, steps=8)
    pg.mouse.up()
    pg.wait_for_timeout(300)


def img_53_messages_structure(b, app):
    """MSG2 / MSG3: the Messages panel on a sensor board's bytes -> Propose a structure: the header, length, type,
    checksum and footer found, each message's fields guessed (16-bit LSB / MSB first, signed, 32-bit) - a form to
    correct, or JSON."""
    ctx, pg = page(b, app)
    open_api(pg, app, "serial_link/sensor_uart.csv")
    pg.locator(".sig", has_text="sensor_byte").first.click(button="right")
    menu_item(pg, "Decode as messages")
    pg.wait_for_selector(".msgp-stream.open .msgp-edit")
    _wide_panel(pg)
    pg.locator(".msgp-stream.open .msg-propose").click()
    pg.wait_for_selector(".msgp-stream.open .msg-struct .msg-msg")
    pg.evaluate("() => document.querySelector('.msgp-stream.open .msg-structure').scrollIntoView({ block: 'start' })")
    pg.wait_for_timeout(1200)
    shot(pg, "53_messages_structure"); ctx.close()


def img_55_messages_panel(b, app):
    """MSG3: the Messages panel - the byte streams of a serial link with their types and rates, a flight log's
    message types (fields, count, rate), the structure library."""
    ctx, pg = page(b, app)
    open_api(pg, app, "serial_link/link_tx_rx.csv", "copter_flight.bin")
    pg.locator(".rail button[aria-label='Messages']").click()
    pg.wait_for_selector(".msgp-stream .msgp-types .chip-s", timeout=60000)
    _wide_panel(pg, 520)
    pg.wait_for_selector(".msgp-log")
    if not pg.locator(".msgp-log[open]").count():
        pg.locator(".msgp-log summary").first.click()
    pg.locator(".msgp-log tbody tr", has=pg.locator("td", has_text="ATT")).first.click()
    pg.wait_for_timeout(2500)
    pg.evaluate("() => { for (const t of [...document.querySelectorAll('.toast button[aria-label]')]) t.click(); }")
    pg.wait_for_timeout(800)
    shot(pg, "55_messages_panel"); ctx.close()


def img_56_messages_steps(b, app):
    """MSG4: the Messages panel's steps on a raw byte signal - the repeating patterns (the header first), the first
    messages byte by byte coloured by role, the values of each message in step 3."""
    ctx, pg = page(b, app)
    open_api(pg, app, "serial_link/link_tx_rx.csv")
    pg.locator(".rail button[aria-label='Messages']").click()
    pg.wait_for_selector(".msgp-stream[data-key$='/rx_byte'] .msgp-stream-head", timeout=60000)
    _wide_panel(pg, 720)
    pg.locator(".msgp-stream[data-key$='/rx_byte'] .msgp-stream-head").click()
    pg.wait_for_selector(".msgp-stream.open .bv-frame .bv-b.role-header", timeout=60000)
    pg.wait_for_selector(".msgp-stream.open .msg-values-t", timeout=60000)
    pg.evaluate("() => { for (const t of [...document.querySelectorAll('.toast button[aria-label]')]) t.click(); }")
    pg.locator(".msgp-stream.open .msg-step-2").scroll_into_view_if_needed()
    pg.evaluate("() => document.querySelector('.msgp-stream.open .msg-step-2').scrollIntoView({block: 'start'})")
    pg.wait_for_timeout(800)
    shot(pg, "56_messages_steps"); ctx.close()


def img_54_gps_nmea(b, app):
    """MSG2: a GPS receiver's raw NMEA opened as a recording: the track on the map, the fix status as a lane."""
    ctx, pg = page(b, app)
    _help_example(pg, MENU_LABEL["gpsNmea"])                 # EX: it opens on its layout, the drive on the map first
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.plots.some(p => (p.mode === 'geo' || p.mode === '3d') && (p.objects || []).length))", timeout=60000)
    pg.evaluate("() => { const st = window.__sv.state(); const tb = st.ws.tabs.find(t => t.plots.some(p => p.mode === 'geo' || p.mode === '3d')); window.__sv.setState({ ws: { ...st.ws, activeTab: tb.id } }); }")
    pg.evaluate("b => window.__sv.setState({ geoBase: b })", README_MAP)   # FI 16: the drive on the satellite photos
    pg.wait_for_timeout(1500)
    pg.evaluate("() => { for (const t of [...document.querySelectorAll('.toast button[aria-label]')]) t.click(); }")
    pg.wait_for_timeout(3500)
    if pg.evaluate("!!window.__svGlobe"):           # the photos at full detail (owner: let them load) - as _satellite
        _zoom_globe_to_track(pg, steps=1)            # a step towards the drive: the city's finer photos
        pg.mouse.move(5, 5)
        for _ in range(2):
            pg.wait_for_function("window.__svGlobe.widget.scene.globe.tilesLoaded", timeout=180000)
            pg.wait_for_timeout(int(os.environ.get("SV_SAT_WAIT", "15000")))
    shot(pg, "54_gps_nmea"); ctx.close()


def img_58_channel(b, app):
    """CH (1.39): a link as one channel (EX: the third step of *a serial link, from bytes to signals*) - on the Messages
    page: every anomaly by kind and whose it is (the link's, likely the sniffer's, no effect seen) on its time strip, and
    the next day's recording compared by itself."""
    ctx, pg = page(b, app)
    _help_example(pg, MENU_LABEL["serialLink"])
    _demo_steps(pg, "serialLink", 3)
    pg.wait_for_selector(".ch-compare-t tr[data-file='link_tx_rx_day2.csv']", timeout=60000)
    pg.evaluate("() => document.querySelector('.demo-guide button[aria-label]')?.click()")
    pg.evaluate("() => document.querySelector('.ch-fold').scrollIntoView({block: 'start'})")   # UR19: after the steps
    pg.wait_for_timeout(1200)
    shot(pg, "58_channel"); ctx.close()


def img_59_engine_map(b, app):
    """TB6 (1.43): Help -> Examples -> an engine on a dyno - its map as contours over RPM x throttle, beside each other
    (the README's *The shape of the data*); then its Spread tab - the histograms."""
    ctx, pg = page(b, app)
    _help_example(pg, MENU_LABEL["engineMap"])
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.plots.some(p => p.mode === 'contour'))", timeout=60000)
    pg.wait_for_selector(".contour-wrap canvas", timeout=30000)
    pg.evaluate("() => document.querySelector('.demo-guide button[aria-label]')?.click()")
    pg.wait_for_timeout(1500)
    shot(pg, "59_engine_map")
    pg.locator(".tabs .tab", has_text="Spread").first.click()
    pg.wait_for_selector(".hist-canvas[data-bins]", timeout=30000)
    pg.wait_for_timeout(1200)
    shot(pg, "59_engine_spread"); ctx.close()



def img_60_decision_page(b, app):
    """TR14 (1.47), TR23: the decision page of the example study (examples/sweeps/mission_assumptions_report.html) - the
    offers (best result, compromise, safest), the decision needed and *What it would take* - as a manager opens it."""
    ctx = b.new_context(viewport={"width": W, "height": H}, color_scheme="dark")
    pg = ctx.new_page()
    pg.goto("file://" + os.path.join(ROOT, "examples", "sweeps", "mission_assumptions_report.html"))
    pg.wait_for_selector("iframe.sv-dec")                     # TR16b: the report's page, the decision live in it
    pg.wait_for_function("parseInt(document.querySelector('iframe.sv-dec').style.height) > 1000")
    pg.evaluate("document.querySelector('iframe.sv-dec').scrollIntoView()")
    pg.wait_for_timeout(400)
    path = os.path.join(IMAGES, "60_decision_page.png")
    pg.screenshot(path=path)
    print("image", os.path.relpath(path, ROOT)); ctx.close()

def img_61_gnc_end_to_end(b, app):
    """N13 / N16 (owner, 2026-12-08): the chain end to end - the example from Help -> Examples, its "end to end" chip:
    every stage checked on its own and a tab per stage, named with its status mark; the Control tab - each loop's
    response with its command dashed, the modes over them, ctrl.q's ringing marked an error - and the Events list the
    app wrote by itself beside it."""
    ctx, pg = page(b, app)
    pg.locator(".topbar .menubar-btn", has_text="Help").click()
    pg.locator(".menu.ctx button", has_text="Examples").click()
    pg.locator(".menu.ctx.sub button", has_text="guidance, control and navigation - end to end").click()
    chip = pg.locator(".found-chip.found-gnc")
    for _ in range(300):                                      # RW-1.12: more than two chips are folded into "n ▸"
        if chip.count() and chip.is_visible(): break
        fold = pg.locator(".found-bar .found-fold[aria-expanded='false']")
        if fold.count(): fold.first.click()
        pg.wait_for_timeout(200)
    chip.wait_for(timeout=60000)
    chip.click()
    pg.wait_for_function("['Guidance', 'Control', 'Mixer', 'Navigation check'].every(n => window.__sv.state().ws.tabs.some(t => t.name.endsWith(n)))", timeout=60000)
    pg.evaluate("""() => { const s = window.__sv.state(); const t = s.ws.tabs.find((t) => t.name.endsWith(' Control'));
      window.__sv.setState({ ws: { ...s.ws, activeTab: t.id }, panel: 'log' }); }""")
    pg.locator(".log-tabs [data-tab='events']").click()
    pg.locator(".log-list .log-row").first.wait_for(timeout=60000)
    pg.wait_for_timeout(2500)
    shot(pg, "61_gnc_end_to_end"); ctx.close()


def img_64_chain_report(b, app):
    """N16 (owner, 2026-12-08: "an orderly end-to-end report with a table at the end - which part has errors or
    limitations"): the ready report *End to end* on the example - a section per stage, then the final table and its
    verdict, beside the library's *The chain end to end*."""
    ctx, pg = page(b, app); open_api(pg, app, "gnc_end_to_end/mission_run.csv")
    pg.click(".areas button[data-area=report]")
    pg.wait_for_selector(".rd-parts .rd-cat-chain", timeout=60000)
    pg.locator(".rd-ready .rd-lib-item", has_text="End to end").click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('[[chain table]]')", timeout=30000)
    pg.wait_for_function("(window.__sv.state().reportPreviewHtml || '').includes('Which part is off or limited')", timeout=180000)
    pg.click(".rd-head .seg button:nth-child(3)")          # Preview: the page at the screen's width
    pg.wait_for_timeout(2500)
    _preview_to(pg, "Which part is off or limited")
    shot(pg, "64_chain_report"); ctx.close()


def img_65_fall_shadow(b, app):
    """N16b (owner, 2026-12-09: "the log was cut - complete the flight to the crash"; "a shadow track: what would happen if
    a ballistic flight began now"): the end-to-end example ends in the air - End to end continues it to the ground (the red
    track); the map's *Where it would land if it fell now* adds the moving impact point, the cursor at 150 s."""
    ctx, pg = page(b, app)
    pg.locator(".topbar .menubar-btn", has_text="Help").click()
    pg.locator(".menu.ctx button", has_text="Examples").click()
    pg.locator(".menu.ctx.sub button", has_text="guidance, control and navigation - end to end").click()
    chip = pg.locator(".found-chip.found-gnc")
    for _ in range(300):                                      # RW-1.12: more than two chips are folded into "n ▸"
        if chip.count() and chip.is_visible(): break
        fold = pg.locator(".found-bar .found-fold[aria-expanded='false']")
        if fold.count(): fold.first.click()
        pg.wait_for_timeout(200)
    chip.click()
    # (1.63: the fall is drawn only when asked - the map's Tools)
    pg.wait_for_function("Object.keys(window.__sv.state().chainOf).length && document.querySelector('.run-answer') && window.__sv.state().busy === 0 && !document.querySelector('.job')", timeout=150000)
    pg.wait_for_timeout(1500)
    pg.evaluate("(() => { const s = window.__sv.state(); window.__sv.setState({ ws: { ...s.ws, activeTab: s.ws.tabs[0].id } }); })()")
    pg.locator(".map-more-btn").first.click(timeout=90000)
    pg.locator(".map-more-pop .map-fall").click()
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.plots.some(p => (p.objects || []).some(o => o.name === '6dof · to the ground' && !o.hidden)))", timeout=90000)
    pg.keyboard.press("Escape")
    pg.evaluate("""() => { const s = window.__sv.state(); const t = s.ws.tabs.find((t) => t.plots.some(p => p.mode === 'geo' || p.mode === '3d'));
      window.__sv.setState({ ws: { ...s.ws, activeTab: t.id }, cursor: { ...s.cursor, on: true, t1: 150 }, panel: null }); }""")
    pg.locator(".plot").filter(has=pg.locator(".plot-more")).first.locator(".plot-more").click()
    menu_item(pg, "Where it would land if it fell now")
    d = pg.locator(".dialog.small"); d.locator(".prompt-many").wait_for(); d.locator(".btn.primary").click()     # which tracks: all
    d.locator("input:not([type=checkbox])").wait_for(); d.locator(".btn.primary").click()                        # no drag
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.plots.some(p => (p.objects || []).some(o => o.aim === 'impact')))", timeout=60000)
    pg.evaluate("""() => { const s = window.__sv.state(); const t = s.ws.tabs.find((t) => t.plots.some(p => (p.objects || []).some(o => o.aim === 'impact')));
      window.__sv.setState({ ws: { ...s.ws, activeTab: t.id } }); }""")
    pg.evaluate("window.__sv.setState({ soloPlot: true })")          # the map alone: the falls are small beside three plots
    pg.wait_for_timeout(1500); pg.keyboard.press("Space"); pg.wait_for_timeout(3500)
    shot(pg, "65_fall_shadow"); ctx.close()


def img_62_folder_table(b, app):
    """R1 (owner, 2026-12-08): a folder of recordings as one table - a row per flight, the same measures in each, the
    vehicle and date from the names; two rows ticked, ready to open together in Recordings."""
    ctx, pg = page(b, app)
    pg.locator(".topbar .menubar-btn", has_text="Help").click()
    pg.locator(".menu.ctx button", has_text="Examples").click()
    pg.locator(".menu.ctx.sub button", has_text="a folder of recordings").click()
    pg.wait_for_function("window.__sv.state().area === 'sweeps'", timeout=60000)
    rows = pg.locator(".sw-raw tbody tr")
    rows.nth(9).wait_for(timeout=60000)
    rows.nth(0).locator("input[type=checkbox]").check()
    rows.nth(5).locator("input[type=checkbox]").check()
    pg.wait_for_timeout(1500)
    shot(pg, "62_folder_table"); ctx.close()


def img_63_imu_track(b, app):
    """R1 (owner, 2026-12-08): IMU -> track on the end-to-end example - its IMU integrated twice: alone (dead
    reckoning: it drifts, here mostly in height) and corrected by the GPS (a Kalman filter: it stays on the truth),
    both beside the file's own 6-DOF truth, on satellite photos, with the altitudes under the map. Needs the internet
    (Esri's photos): without it the map is empty - SV_SAT_WAIT (ms, default 15000) is how long it waits for them."""
    ctx, pg = page(b, app); open_api(pg, app, "gnc_end_to_end/mission_run.csv")
    pg.evaluate("window.__sv.setState({ startCard: null, geoBase: 'satellite' })")
    pg.click("[aria-label='Create signals']")
    pg.locator(".analysis select.kind-select").select_option("ins")
    sec = pg.locator(".ins-section"); sec.wait_for(); pg.wait_for_timeout(500)

    def solve(name, aid, first):
        sec.locator("select[aria-label='Aiding']").select_option(aid)
        for k, v in (("North", "13.055"), ("East", "7.537"), ("Down", "-3.0")):    # the 6-DOF's first velocity
            sec.locator(f"input[aria-label='Starting velocity {k} (m/s)']").fill(v)
        sec.locator("input[aria-label='Solution name']").fill(name)
        if not first:
            sec.locator(".afield:has-text('Show on') select").select_option(index=0)    # the map the first one made
        ref = sec.locator("input.ins-ref")
        if ref.count() and ref.is_checked() != first:
            ref.click()
        sec.locator("button.ins-create").click()
        pg.wait_for_function(f"window.__sv.state().ws.tabs.some(t => t.plots.some(p => (p.objects || []).some(o => String(o.lat).includes('{name}'))))", timeout=180000)
    solve("imu_alone", "none", True)
    solve("imu_gps", "gps", False)
    pg.evaluate("""() => window.__sv.state().commit((ws) => {
      const col = { '6dof': '#E6EDF3', imu_alone: '#F2A33A', imu_gps: '#3FB950' };
      const tab = ws.tabs.find((t) => t.plots.some((p) => (p.objects || []).some((o) => String(o.lat).includes('imu_gps'))));
      const map = tab.plots.find((p) => (p.objects || []).length);
      map.tail = 0;
      for (const o of map.objects) { o.trail = true; o.trackColor = 'object';
        const k = Object.keys(col).find((k) => String(o.lat).includes(k)); if (k) o.color = col[k]; }
      const truth = map.objects.find((o) => String(o.lat).endsWith('6dof.lat'));
      const line = (sig, color) => ({ sig, color, width: 1.75, scale: 1, offset: 0 });
      tab.plots = [map, { id: 'imu-alt', title: 'Altitude: the truth, the IMU alone, the IMU with the GPS', signals: [
        line(truth.lat.replace('6dof.lat', '6dof.alt'), col['6dof']),
        line('derived/imu_alone_pos_lla.alt', col.imu_alone), line('derived/imu_gps_pos_lla.alt', col.imu_gps)] }];
      tab.rows = 2; tab.cols = 1; tab.rowSizes = [2.2, 1]; tab.linkX = true; ws.activeTab = tab.id;
      return ws; })""")
    pg.evaluate("window.__sv.setState({ panel: null })")
    cursors(pg, 239, 239)
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, dual: false, t2: null } })")
    no_toasts(pg)
    pg.wait_for_timeout(1000)
    pg.locator(".plot .geo-fit").first.click()
    pg.wait_for_timeout(1500)
    g = pg.locator(".plot:has(.globe3d)").locator("canvas").first.bounding_box()
    pg.mouse.move(g["x"] + g["width"] / 2, g["y"] + g["height"] / 2)
    pg.mouse.wheel(0, 300)                                      # a step back: the whole mission in the frame
    pg.mouse.move(5, H - 5)
    pg.add_style_tag(content=".globe3d-readout, .demo-guide { display: none !important }")
    pg.wait_for_timeout(3000)
    pg.wait_for_function("!window.__svGlobe || window.__svGlobe.widget.scene.globe.tilesLoaded", timeout=180000)
    pg.wait_for_timeout(int(os.environ.get("SV_SAT_WAIT", "15000")))
    shot(pg, "63_imu_track"); ctx.close()


# ----------------------------------------------------------------------------- 1.58.0 (PIC): what the round changed on screen
def img_71_join_files(b, app):
    """RG (GUIDE "One flight in several files"): two simulations of five files each (examples/gnc_split - the 6-DOF,
    the sensors, the navigation, the guidance, the control) opened as a user does; the offer taken (Join): two
    recordings, each one tag and one colour, its files folded under it - and one recording's plots draw from four of
    its files at once (truth, baro, navigation and the guidance's command in one plot)."""
    ctx, pg = page(b, app)
    files = [f"{s}_{p}.csv" for s in ("nominal", "faults") for p in ("6dof", "sensors", "nav", "guidance", "control")]
    pg.keyboard.press("Control+o")
    pg.wait_for_function("document.querySelector('.crumbs input') && document.querySelector('.crumbs input').value !== ''")
    pg.fill(".crumbs input", app.path("gnc_split")); pg.press(".crumbs input", "Enter"); pg.wait_for_timeout(500)
    for i, n in enumerate(files):
        pg.locator(".dialog .dialog-body .fs-row", has_text=n).first.click(modifiers=["Control"] if i else [])
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("window.__sv.state().runs.filter(r => r.format !== 'derived').length >= 10", timeout=60000)
    toast = pg.locator(".toast", has_text="look like they go together")      # IV4: the offer is a question
    toast.wait_for(timeout=40000)
    toast.locator("button", has_text="Each one recording").first.click()
    pg.wait_for_function("window.__sv.state().runs.filter(r => r.format === 'group').length === 2", timeout=30000)
    pg.wait_for_timeout(1000)
    # (1.63: files open drawn - the scene's own plots start on an empty tab)
    pg.evaluate("window.__sv.state().commit((ws) => ({ ...ws, tabs: [{ ...ws.tabs[0], plots: ws.tabs[0].plots.map((p) => ({ ...p, title: '', signals: [] })) }], activeTab: ws.tabs[0].id }))")
    layout(pg, 3, 1)
    gid = S(pg, "s.runs.find(r => r.format === 'group' && r.name === 'nominal').id")
    search = pg.locator("input[aria-label='Search signals']").first
    for k, names in ((1, ["6dof.alt", "baro.alt", "ins.alt", "gdn.alt_cmd"]), (2, ["ctrl.roll_cmd", "6dof.att.roll"]),
                     (3, ["gdn.speed_cmd", "airspeed.ias"])):
        select_plot(pg, k)                                         # the signals ticked in the list, Plot the N selected
        ids = [f"{gid}/{n}" for n in names]
        pg.evaluate("ids => window.__sv.setState({ listSel: ids, listSelUsed: false })", ids)
        search.fill(names[0]); pg.wait_for_timeout(400)            # (a closed group's rows are not on screen)
        pg.locator(".sig-wrap:has(.sig-pick:checked) .sig").first.click(button="right")
        menu_item(pg, f"Plot the {len(ids)} selected")
        pg.wait_for_function(f"window.__sv.state().ws.tabs[0].plots[{k - 1}].signals.length === {len(ids)}")
        pg.evaluate("window.__sv.setState({ listSel: [] })")
    search.fill(""); pg.wait_for_timeout(500)
    pg.locator(".rg-parts.closed").first.click()                  # the joined recording's files listed under it
    pg.wait_for_selector(".run-head.rg-part")
    for _ in range(60):                                            # ... each folded, and the signals' groups folded
        open_row = pg.locator(".run-head.rg-part:not(.closed), .grp-head:not(.closed):not(.rg-parts)")
        if not open_row.count():
            break
        open_row.first.click(); pg.wait_for_timeout(150)
    pg.evaluate("""() => { let e = document.querySelector('.run-head'); while (e && e.scrollHeight <= e.clientHeight + 2) e = e.parentElement;
                           if (e) e.scrollTop = 0; }""")              # the list from its top
    pg.wait_for_function("window.__sv.state().busy === 0 && !document.querySelector('.job')", timeout=60000)
    pg.wait_for_timeout(1500)
    shot(pg, "71_join_files"); ctx.close()


def img_72_highlight_recording(b, app):
    """MR3: two recordings in one plot - coloured by recording, a line style per signal (top); below, the same lines
    with *Highlight one recording* on B: B in its colour and wider, A thin and grey."""
    ctx, pg = page(b, app); open_api(pg, app, "run_012.csv", "run_013.csv")
    pg.evaluate("window.__sv.setState({ linkRuns: false })")
    layout(pg, 2, 1)
    for k in (1, 2):
        select_plot(pg, k)
        for n in ("Speed", "Throttle"):
            for r in (0, 1):
                sig(pg, n, r).click(); pg.wait_for_timeout(120)
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots.every(p => p.signals.length === 4)")
    pg.locator(".plot").nth(1).locator(".plot-more").click()
    pg.locator(".menu.ctx button[data-cmd='plot-view']").hover()           # DS2: View ▸ - Highlight one recording
    pg.locator(".menu.ctx.sub .menu-head", has_text="Highlight one recording").wait_for()
    pg.locator(".menu.ctx.sub button", has_text="B · ").first.click()
    pg.wait_for_function("Object.keys(window.__sv.state().highlightRec).length === 1")
    cursors(pg, 18, 34)
    pg.wait_for_timeout(800)
    shot(pg, "72_highlight_recording"); ctx.close()


def img_73_updates(b, app):
    """UP3 / UP4: an installed copy (the test-only env of tests/e2e/test_updates.py: nothing leaves the machine) with a
    newer Setup in its updates folder - the notice (Update now / Later / Skip this version) and Settings ▸ Updates,
    opened from the version in the top row."""
    home = tempfile.mkdtemp(prefix="sv-media-upd-")
    folder = os.path.join(home, "lab-share", "SignalViewer", "updates")       # (a network share's folder, here)
    os.makedirs(folder)
    ver = json.loads(urllib.request.urlopen(app.url + "/api/diagnostics").read())["version"]
    major, minor, _ = (int(x) for x in ver.split(".")[:3])
    new = f"{major}.{minor + 1}.0"                                     # the next version, as the share would hold it
    with open(os.path.join(folder, f"SignalViewer-Setup-{new}.exe"), "wb") as f:
        f.write(b"MZ" + b"\0" * 4096)
    os.makedirs(os.path.join(home, ".signalviewer"))
    with open(os.path.join(home, ".signalviewer", "ui_settings.json"), "w") as f:
        json.dump({"updatesMode": "folder", "updatesFolder": folder, "updatesAsked": True}, f)
    port = free_port()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("SV_UPDATES", "SV_NO_UPDATES", "SV_OFFLINE"))}
    env.update(HOME=home, USERPROFILE=home, SV_UPDATES_KIND="windows-x64-installer", SV_UPDATES_DIR=folder,
               SV_UPDATES_SETTLE="0", SV_UPDATES_NO_APPLY="1", SV_UPDATES_DELAY="0")
    proc = subprocess.Popen([sys.executable, os.path.join(ROOT, "run.py"), "--port", str(port), "--no-open"],
                            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(240):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}", timeout=1)
                break
            except Exception:
                time.sleep(0.5)
        ctx = b.new_context(viewport={"width": W, "height": H}, color_scheme="dark")
        pg = ctx.new_page()
        pg.goto(f"http://127.0.0.1:{port}")
        pg.wait_for_selector(".app")
        pg.locator(f".upg-notice[data-version='{new}']").wait_for(timeout=30000)
        pg.locator(".topbar .app-version").click()
        pg.locator(".dialog.settings .upg-check-now").click()
        pg.wait_for_selector(f".dialog.settings .upg-check-result:has-text('{new}')", timeout=15000)
        # the section at the top, the folder's end in sight
        pg.evaluate("""() => {
            window.__sv.setState({ settingsSection: "updates" });
            document.querySelectorAll('.dialog.settings input[type=text], .dialog.settings input:not([type])').forEach(
                (e) => { if (e.value.includes('updates')) e.scrollLeft = e.scrollWidth; });
        }""")
        pg.wait_for_timeout(800)
        pg.add_style_tag(content=SHOT_HIDE)
        pg.mouse.move(W - 5, H - 5)
        pg.wait_for_timeout(300)
        path = os.path.join(IMAGES, "73_updates.png")             # (not shot(): the notice is a toast-like part of the picture)
        pg.screenshot(path=path)
        print("image", os.path.relpath(path, ROOT))
        ctx.close()
    finally:
        proc.terminate()
        shutil.rmtree(home, ignore_errors=True)


def _two_chips(pg, app):
    open_api(pg, app, "run_012.csv")
    select_plot(pg, 1); sig(pg, "Speed").click(); pg.wait_for_timeout(150); sig(pg, "Throttle").click()
    chips = pg.locator(".plot").first.locator(".chip")
    chips.nth(1).wait_for()
    return chips


def img_74_selection_bar(b, app):
    """DS1: two lines selected (Ctrl+click their chips) - the plot bar shows "2 lines selected · Speed − RPM ·
    Operations ▾ · ×", its Operations menu open (the same items as the right-click). Shows a menu (DS2 may change it)."""
    ctx, pg = page(b, app); chips = _two_chips(pg, app)
    cursors(pg, 18, 34)
    chips.nth(0).click(); chips.nth(1).click(modifiers=["Control"])
    pg.locator(".stage-sel").wait_for()
    no_toasts(pg)
    pg.evaluate("window.__sv.setState({ inspectorOpen: false })")    # the plot wide; the bar is the picture
    pg.wait_for_timeout(300)
    pg.locator(".stage-sel .stage-sel-ops").click()
    pg.locator(".menu.ctx").first.wait_for()
    pg.wait_for_timeout(400)
    pg.add_style_tag(content=SHOT_HIDE)
    path = os.path.join(IMAGES, "74_selection_bar.png")           # the mouse stays: moving it may close a submenu
    map_there(pg); pg.screenshot(path=path); print("image", os.path.relpath(path, ROOT))
    ctx.close()


def _anc_file(path):
    """tests/e2e/test_fx_quick_ops.py's attitude data - the attitude as Euler angles (ATT, deg) and as a quaternion
    (XKQ.Q1..Q4, scalar first as ArduPilot logs it) - with an error in the Euler angles (a slow drift and a bias, as a
    second estimator would have), so the comparison has something to show."""
    import numpy as np
    t = np.arange(0, 60, 0.02)
    roll, pitch, yaw = 20 * np.sin(0.5 * t), 10 * np.sin(0.3 * t + 1), 60 * np.sin(0.05 * t)
    r, p, y = (np.radians(v) / 2 for v in (roll, pitch, yaw))
    cr, sr, cp, sp, cy, sy = np.cos(r), np.sin(r), np.cos(p), np.sin(p), np.cos(y), np.sin(y)
    q = (cr * cp * cy + sr * sp * sy, sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy)
    rng = np.random.default_rng(3)
    err = lambda a, f, ph: a * np.sin(f * t + ph) + 0.04 * rng.normal(size=len(t))   # noqa: E731
    cols = {"Time": t, "ATT.Roll": roll + 0.8 + err(1.2, 0.11, 0), "ATT.Pitch": pitch + err(0.9, 0.07, 1),
            "ATT.Yaw": yaw + 0.03 * t + err(0.6, 0.05, 2), "XKQ.Q1": q[0], "XKQ.Q2": q[1], "XKQ.Q3": q[2], "XKQ.Q4": q[3]}
    with open(path, "wb") as f:
        f.write((",".join(cols) + "\n" + "".join(",".join(f"{c[i]:.6f}" for c in cols.values()) + "\n" for i in range(len(t)))).encode())


def _frf_file(path):
    """A rate loop: the command (broadband noise) and the rate that follows it - second order, 6 Hz, damping 0.35,
    10 ms late, a little sensor noise."""
    import numpy as np
    from scipy import signal as sps
    fs = 200.0
    t = np.arange(0, 120, 1 / fs)
    rng = np.random.default_rng(5)
    u = sps.lfilter(*sps.butter(4, 60 / (fs / 2)), rng.normal(size=len(t)))
    wn, z = 2 * np.pi * 6.0, 0.35
    num, den = sps.bilinear([wn ** 2], [1, 2 * z * wn, wn ** 2], fs)
    yv = np.roll(sps.lfilter(num, den, u), int(0.01 * fs)) + 0.001 * rng.normal(size=len(t))
    with open(path, "wb") as f:
        f.write(("Time,RateCmd,Rate\n" + "".join(f"{t[i]:.4f},{u[i]:.5f},{yv[i]:.5f}\n" for i in range(len(t)))).encode())


def _pick_and_menu(pg, app, run, names):
    """Signals selected in the file list (their ticks), right-click on the first: its menu."""
    rid = S(pg, f"s.runs.find(r => r.name === {json.dumps(run)}).id")
    pg.evaluate("ids => window.__sv.setState({ listSel: ids, listSelUsed: false })", [f"{rid}/{n}" for n in names])
    pg.locator(".sig-wrap:has(.sig-pick:checked) .sig").first.click(button="right")
    pg.locator(".menu.ctx").first.wait_for()


def img_75_compare_attitudes(b, app):
    """ANC: a quaternion (XKQ) and Euler angles (ATT) selected together -> Compare attitudes: the error angle, the
    rotation vector, the Euler differences and both Euler sets, in a new tab."""
    _anc_file(app.path("attitudes.csv"))
    ctx, pg = page(b, app); open_api(pg, app, "attitudes.csv")
    _pick_and_menu(pg, app, "attitudes.csv", ["XKQ.Q1", "XKQ.Q2", "XKQ.Q3", "XKQ.Q4", "ATT.Roll", "ATT.Pitch", "ATT.Yaw"])
    menu_item(pg, "Compare attitudes")
    pg.wait_for_function("window.__sv.state().ws.tabs.length === 2 && window.__sv.state().ws.tabs.find(t => t.id === "
                         "window.__sv.state().ws.activeTab).plots.length === 5", timeout=30000)
    pg.evaluate("window.__sv.setState({ listSel: [] })")
    pg.wait_for_timeout(2500)
    shot(pg, "75_compare_attitudes"); ctx.close()


def img_76_frequency_response(b, app):
    """ANC: two signals -> Frequency response RateCmd → Rate: gain (dB), phase (deg) and coherence on log frequency."""
    _frf_file(app.path("rate_loop.csv"))
    ctx, pg = page(b, app); open_api(pg, app, "rate_loop.csv")
    _pick_and_menu(pg, app, "rate_loop.csv", ["RateCmd", "Rate"])
    menu_item(pg, "Frequency response")
    pg.wait_for_function("window.__sv.state().ws.tabs.length === 2", timeout=20000)
    pg.wait_for_function("document.querySelectorAll('.frf-canvas[data-frf=ok]').length === 3", timeout=30000)
    pg.evaluate("window.__sv.setState({ listSel: [] })")
    pg.wait_for_timeout(1200)
    shot(pg, "76_frequency_response"); ctx.close()


def img_77_ctrl_k_commands(b, app):
    """DS1: Ctrl+K finds what you want to do - "difference" with nothing selected yet: the commands first, greyed
    with what they need (select two signals), then the signals."""
    ctx, pg = page(b, app); _two_chips(pg, app)
    pg.evaluate("window.__sv.setState({ inspectorOpen: false })")
    no_toasts(pg)
    pg.wait_for_function("window.__sv.state().heLoaded === true", timeout=20000)
    pg.keyboard.press("Control+k")
    pg.fill(".palette-input", "difference")
    pg.wait_for_function("document.querySelectorAll('.pal-item').length > 0")
    pg.wait_for_timeout(500)
    pg.add_style_tag(content=SHOT_HIDE)
    path = os.path.join(IMAGES, "77_ctrl_k_commands.png")
    map_there(pg); pg.screenshot(path=path); print("image", os.path.relpath(path, ROOT))
    ctx.close()


def img_78_how_do_i(b, app):
    """DS1: Help ▸ How do I…? - about thirty tasks step by step, each with *Do it*."""
    ctx, pg = page(b, app); open_api(pg, app, "run_012.csv")
    pg.locator(".topbar .menubar-btn", has_text="Help").click()
    pg.locator(".menu.ctx button[data-cmd='caps']").click()          # FD-1: one Help row for the dialog; its How do I…? tab
    pg.locator(".dialog.caps .caps-tab-how").click()
    pg.locator(".dialog.caps .caps-tab-how[aria-selected=true]").wait_for()
    pg.wait_for_function("document.querySelectorAll('.dialog.caps .how-item').length >= 30")
    pg.wait_for_timeout(500)
    shot(pg, "78_how_do_i"); ctx.close()


def img_79_chip_menu(b, app):
    """DS2 (GUIDE "The menus."): a line's chip right-clicked - groups with headings (Find, This line, Place, Change),
    at most a dozen rows, the rest a hover away: *Find ▸* open beside it. Shows a menu (redo when the menus change)."""
    ctx, pg = page(b, app); open_api(pg, app, "run_012.csv", "run_013.csv")
    layout(pg, 2, 1)
    select_plot(pg, 1); sig(pg, "Speed", 0).click(); pg.wait_for_timeout(150); sig(pg, "Throttle", 0).click()
    select_plot(pg, 2); sig(pg, "RPM", 0).click()
    cursors(pg, 18, 34)
    pg.evaluate("window.__sv.setState({ inspectorOpen: false })")
    no_toasts(pg)
    chip = pg.locator(".plot").first.locator(".chip").first
    chip.wait_for(); pg.wait_for_timeout(600)
    chip.click(button="right")
    pg.locator(".menu.ctx").first.wait_for()
    pg.locator(".menu.ctx:not(.sub) .menu-subwrap > button[aria-haspopup=menu]").first.hover()     # Find ▸
    pg.locator(".menu.ctx.sub").first.wait_for()
    pg.wait_for_timeout(500)
    pg.add_style_tag(content=SHOT_HIDE)
    path = os.path.join(IMAGES, "79_chip_menu.png")              # the mouse stays on the submenu's row
    map_there(pg); pg.screenshot(path=path); print("image", os.path.relpath(path, ROOT))
    ctx.close()


def _parted(pg, app, a, b, timeout=120000):
    """IV (docs/two-runs.md): two runs of one system opened, Investigate ▸ *Where two runs parted* asked with no
    cursors (its defaults: A the first, the whole run, every signal both have), waited for until the answer is in."""
    open_api(pg, app, a, b)
    pg.evaluate("window.__sv.setState({ panel: 'investigate', panelChosen: true, cursor: { ...window.__sv.state().cursor, on: false, dual: false, t1: null, t2: null } })")
    pg.click(".investigate .inv-wc[data-mode='parted']")
    pg.wait_for_selector(".pv-section")
    pg.wait_for_function("""(() => { const s = document.querySelector('.pv-section');
      return s && s.dataset.busy === '0' && s.dataset.n !== '' && window.__sv.state().busy === 0; })()""", timeout=timeout)
    pg.wait_for_timeout(1200)


def img_80_parted_pump(b, app):
    """IV5 (docs/two-runs.md): the pump simulated twice, the motor's torque constant 10 % higher in B - Where they
    parted with no cursors: where to look first, what differs in the inputs (param.kt), the short account, the heat
    map (every sample) and the ranking, earliest first, each with what it follows."""
    ctx, pg = page(b, app)
    _parted(pg, app, "param_change/pump_kt050.csv", "param_change/pump_kt055.csv")
    shot(pg, "80_parted_pump"); ctx.close()


def img_81_parted_story(b, app):
    """IV9 (docs/two-runs.md): two runs of one simulated vehicle, one goes wrong step by step (examples/nav_fault) -
    *What happened, in order*: the partings and the events on the way (stopped tracking, a switch, the singular
    angles, a limit, the cascade, the run ending early), above the heat map with the account's ticks."""
    ctx, pg = page(b, app)
    _parted(pg, app, "nav_fault/ref.csv", "nav_fault/fault.csv")
    shot(pg, "81_parted_story"); ctx.close()


def img_82_parted_story_he(b, app):
    """IV9 (docs/two-runs.he.md): the same account in Hebrew, right to left."""
    ctx, pg = page(b, app)
    pg.evaluate("window.__sv.setState({ lang: 'he' })"); pg.wait_for_timeout(500)
    _parted(pg, app, "nav_fault/ref.csv", "nav_fault/fault.csv")
    shot(pg, "82_parted_story_he"); ctx.close()


def img_83_cases(b, app):
    """IV6 (docs/two-runs.md "Cases"): the question kept as a case in the Investigate panel - its notes, a conclusion
    in the user's words and a status, beside the answer."""
    ctx, pg = page(b, app)
    _parted(pg, app, "param_change/pump_kt050.csv", "param_change/pump_kt055.csv")
    pg.wait_for_function("(window.__sv.state().ws.cases || []).length === 1", timeout=30000)
    row = pg.locator(".cs-row").first
    row.locator(".cs-notes").wait_for()
    row.locator(".cs-notes").fill("B: the motor's torque constant raised from 0.050 to 0.055")
    row.locator(".cs-conclusion").click()
    row.locator(".cs-conclusion").fill("The torque parted first; speed, flow, pressure and level follow it in that order.")
    row.locator(".cs-conclusion").press("Enter")
    row.locator(".cs-status").select_option("explained")
    pg.wait_for_function("window.__sv.state().ws.cases[0].status === 'explained' && !!window.__sv.state().ws.cases[0].conclusion")
    pg.wait_for_timeout(600)
    no_toasts(pg)
    row.locator(".cs-more").click()
    menu_item(pg, "Add to the report", click=False).hover()
    pg.locator(".menu.ctx.sub").first.wait_for()
    pg.wait_for_timeout(500)
    pg.add_style_tag(content=SHOT_HIDE)
    path = os.path.join(IMAGES, "83_cases.png")                  # the mouse stays on the menu's row
    map_there(pg); pg.screenshot(path=path); print("image", os.path.relpath(path, ROOT))
    ctx.close()


def img_84_join_question(b, app):
    """IV4 (docs/two-runs.md): files that look like they go together opened the way a user does (one simulation's five
    files, examples/gnc_split) - the question *One recording, in parts…* or *Runs of one system* (the message itself is
    the picture: no shot(), which closes messages)."""
    ctx, pg = page(b, app)
    pg.keyboard.press("Control+o")
    pg.wait_for_function("document.querySelector('.crumbs input') && document.querySelector('.crumbs input').value !== ''")
    pg.fill(".crumbs input", app.path("gnc_split")); pg.press(".crumbs input", "Enter"); pg.wait_for_timeout(500)
    for i, n in enumerate(f"nominal_{p}.csv" for p in ("6dof", "sensors", "nav", "guidance", "control")):
        pg.locator(".dialog .dialog-body .fs-row", has_text=n).first.click(modifiers=["Control"] if i else [])
    pg.click(".dialog-foot .btn.primary")
    pg.locator(".toast", has_text="look like they go together").wait_for(timeout=40000)
    pg.wait_for_timeout(1000)
    pg.add_style_tag(content=SHOT_HIDE); pg.mouse.move(W - 5, H - 5); pg.wait_for_timeout(300)
    path = os.path.join(IMAGES, "84_join_question.png")
    map_there(pg); pg.screenshot(path=path); print("image", os.path.relpath(path, ROOT))
    ctx.close()


def img_85_made_signal_steps(b, app):
    """IV1 / IV3 (docs/two-runs.md): Euler angles made from each run's quaternion (Link operations: made for B too, the
    names end with the recording's letter), then the roll changed in place - a low-pass and an offset, two steps on top
    of how it is made; the Inspector lists them, with *Remove the last step*."""
    ctx, pg = page(b, app)
    open_api(pg, app, "nav_fault/ref.csv", "nav_fault/fault.csv")
    pg.evaluate("window.__sv.setState({ linkRuns: false, linkEdits: true })")
    rid = S(pg, "s.runs.find(r => r.name === 'ref.csv').id")
    ids = [f"{rid}/true.q{c}" for c in "wxyz"]
    pg.evaluate("ids => window.__sv.setState({ listSel: ids, listSelUsed: false })", ids)
    pg.locator(".sig-wrap:has(.sig-pick:checked) .sig").first.click(button="right")
    menu_item(pg, "Plot the 4 selected")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 4")
    pg.evaluate("window.__sv.setState({ listSel: [] })")
    chips = pg.locator(".plot").first.locator(".chip")
    chips.nth(0).locator(".nm").click()
    for i in (1, 2, 3):
        chips.nth(i).locator(".nm").click(modifiers=["Control"])
    pg.wait_for_function("new Set(window.__sv.state().multi.map(m => m.sig)).size === 4")
    chips.nth(0).click(button="right")
    menu_item(pg, "Euler angles (3-2-1)")
    pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).length >= 3", timeout=30000)
    roll = S(pg, "s.runs.find(r => r.format === 'derived').signals.find(x => x.name.includes('roll') && !x.name.includes('(')).id")
    for op, fields, n in (("lowpass", {"Cut-off (Hz)": 2}, 1), ("affine", {"k": 1, "c": 5}, 2)):
        pg.evaluate("id => window.__sv.setState({ analysisSeed: [id], panel: 'analysis' })", roll)
        panel = pg.locator(".analysis")
        panel.locator("label.afield:not(.kind-field)", has_text="Operation").locator("select").select_option(op)
        panel.locator(".seg button", has_text="Change this signal").click()
        for label, v in fields.items():
            panel.locator(f"input[aria-label='{label}']").fill(str(v))
        panel.get_by_role("button", name="Apply the change").click()
        pg.wait_for_function("([id, n]) => { const t = window.__sv.state().runs.flatMap(r => r.signals).find(s => s.id === id)?.transform;"
                             " return !!t && (t.steps || [t]).length === n; }", arg=[roll, n], timeout=15000)
    pg.evaluate("() => window.__sv.setState({ panel: null, multi: [], inspectorOpen: true })")
    pg.wait_for_timeout(800)
    sigs = S(pg, "s.ws.tabs[0].plots[0].signals.map(x => x.sig)")
    chips.nth(sigs.index(roll)).locator(".nm").click()
    pg.wait_for_selector(".fx-section")
    pg.evaluate("document.querySelector('.fx-section').scrollIntoView({ block: 'end' })")
    pg.wait_for_timeout(1000)
    shot(pg, "85_made_signal_steps"); ctx.close()


def _look_at(pg, back, aside, up):
    """The camera on the object it follows, from so many metres behind it, to its right and above (its frame: east, north, up)."""
    pg.evaluate("""([e, n, u]) => { const { widget: w, Cesium: C } = window.__svGlobe, c = w.camera, V = C.Cartesian3;
      c.position = new V(e, n, u); V.negate(V.normalize(c.position, new V()), c.direction);
      V.normalize(V.cross(c.direction, V.UNIT_Z, c.right), c.right); V.cross(c.right, c.direction, c.up); w.scene.requestRender(); }""", [aside, back, up])
    pg.wait_for_timeout(1500)
    map_there(pg)


def img_86_vehicle_near(b, app):
    """The owner, 2026-12-26: the vehicles as they are - the quadrotor of the ArduPilot example looked at from two metres, its rotors, its camera
    and its colour, over the satellite photos. Needs the internet."""
    ctx, pg = _satellite(b, app, 1)
    pg.evaluate("""() => window.__sv.state().commit((ws) => { const tab = ws.tabs.find((t) => t.id === ws.activeTab), map = tab.plots[0];
      tab.plots = [map]; tab.rows = 1; tab.cols = 1; tab.active = 0; map.followObject = map.objects[0].id; map.display = false; return ws; })""")
    pg.wait_for_timeout(2500)
    _look_at(pg, -1.35, 1.0, 0.75)
    shot(pg, "86_vehicle_near"); ctx.close()


def img_87_platforms(b, app):
    """The kinds of a vehicle, each its own 3D model in the object's colour (the object's window on a map)."""
    ctx, pg = _satellite(b, app, 1)
    pg.evaluate("() => { const s = window.__sv.state(), p = s.ws.tabs.find((t) => t.id === s.ws.activeTab).plots[0]; window.__sv.setState({ objectDialog: { plotId: p.id, objectId: p.objects[0].id } }); }")
    pg.wait_for_selector(".obj-dialog .obj-kind img"); pg.evaluate("document.activeElement.blur()")
    shot(pg, "87_platforms"); ctx.close()


def img_90_flight_numbers(b, app):
    """PT-1 / FD-1: what became of each waypoint and how the recording ended, and the flight's numbers at the cursor (the end-to-end example)."""
    reset(app)
    ctx = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=2, color_scheme="dark")
    pg = ctx.new_page()
    pg.goto(app.url); pg.wait_for_selector(".app"); pg.wait_for_timeout(400)
    pg.evaluate("window.__sv.setState({ theme: 'dark' })")
    rid = open_api(pg, app, os.path.join(ROOT, "examples", "gnc_end_to_end", "mission_run.csv"))
    pg.evaluate("""() => window.__sv.state().commit((ws) => { const r = window.__sv.state().runs.find((x) => x.name === 'mission_run.csv').id, s = (n) => `${r}/${n}`, tab = ws.tabs[0], p = tab.plots[0];
      tab.plots = [p]; tab.rows = tab.cols = 1;
      Object.assign(p, { mode: '3d', title: 'What became of each point', signals: [], flightData: true, relHidden: true, primaryObject: 'uav', objects: [
        { id: 'uav', name: 'uav', kind: 'uav', color: '#4f9cff', lat: s('6dof.lat'), lon: s('6dof.lon'), alt: s('6dof.alt'), roll: s('6dof.att.roll'), pitch: s('6dof.att.pitch'), yaw: s('6dof.att.yaw'), altRef: 'home' },
        { id: 'wp', name: 'waypoints', kind: 'target', color: '#8b6cff', lat: s('wp.lat'), lon: s('wp.lon'), aim: 'waypoint' }] });
      return ws; })""")
    pg.evaluate("window.__sv.setState({ panel: null, startCard: null, findingsOpen: false, geoBase: 'satellite' })")
    pg.wait_for_function("((window.__svOutcomes || {}).tags || []).some((g) => g.label.text.includes('✓'))", timeout=120000)
    pg.wait_for_selector(".fd-rows [data-fd=mach]", timeout=60000); pg.wait_for_timeout(3000)
    shot(pg, "90_flight_numbers"); ctx.close()


def _settings(b, app, section, name):
    ctx, pg = page(b, app)
    open_api(pg, app, "run_012.csv")
    pg.evaluate("s => window.__sv.setState({ settingsOpen: true, settingsSection: s, startCard: null })", section)
    pg.locator(f".dialog.settings [data-sec='{section}']").wait_for(); pg.evaluate("document.activeElement.blur()")
    shot(pg, name); ctx.close()


def img_88_settings(b, app):
    """Settings: the sections at the side, one at a time; the limits of the automatic checks in closed groups."""
    _settings(b, app, "auto", "88_settings")


def img_89_keys(b, app):
    """KB-2: Settings ▸ Keyboard - the ready sets, each command and its key."""
    _settings(b, app, "keys", "89_keys")


SCENES = [(n, f) for n, f in sorted(globals().items()) if n.startswith("img_")]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--only", nargs="*", help="scene names (or their number) to make, e.g. 01 14")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    os.makedirs(IMAGES, exist_ok=True)
    app = App()
    try:
        with sync_playwright() as p:
            exe = os.environ.get("SV_CHROMIUM")
            b = p.chromium.launch(**({"executable_path": exe} if exe else {}), args=["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
            for name, fn in SCENES:
                short = name.split("_", 1)[1]
                if a.only and not any(short.startswith(o) or name.startswith(o) for o in a.only):
                    continue
                try:
                    fn(b, app)
                except Exception as e:                          # one scene failing must not stop the others
                    print("FAILED", name, "-", str(e)[:600])
            b.close()
    finally:
        app.close()


if __name__ == "__main__":
    main()
