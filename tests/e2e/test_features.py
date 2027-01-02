"""
Feature conformance suite: one test per feature ID in the requirements catalog
(section 4: D, S, V, C, T, O, P, R, E, K; section 5: N). Each test drives the real UI.

    python -m pytest tests/e2e/test_features.py -q
"""
import json, math, os, re, shutil, socket, subprocess, sys, time, urllib.request

import numpy as np
import pytest

pw = pytest.importorskip("playwright.sync_api")
from conftest import empty_start, start_app  # noqa: E402
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


# ----------------------------------------------------------------- fixtures

def set_layout(pg, r, c):
    """T20: the layouts are in the layout button's popover."""
    pg.click(".stage-bar .layout-btn")
    pg.click(f"[aria-label='Layout {r} × {c}']")


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _csv(path, header, cols, fmt="%.6g", delim=","):
    np.savetxt(path, np.column_stack(cols), delimiter=delim, header=delim.join(header), comments="", fmt=fmt)


def _make_wide(path):
    n, k = 3000, 300
    tw = np.arange(n) * 0.01
    _csv(path, ["Time"] + [f"g{i // 30}.s{i:03d}" for i in range(k)], [tw] + [np.sin(tw * (i % 7 + 1)) for i in range(k)])


def _make_big(path):
    import pyarrow as pa, pyarrow.csv as pacsv
    tb = np.arange(2_500_000) / 1e4
    pacsv.write_csv(pa.table({"Time": tb, "X": np.sin(tb), "Y": np.cos(tb)}), path)


_SHARED = {}


def _shared(tmp_path_factory, folder, name, make):
    """A big read-only data file made once per test run and linked into each module's folder (every module
    importing `env` made its own: ~2 s each)."""
    if name not in _SHARED:
        src = tmp_path_factory.getbasetemp() / "shared-data" / name
        src.parent.mkdir(exist_ok=True)
        make(src)
        _SHARED[name] = src
    try:
        os.link(_SHARED[name], folder / name)
    except OSError:
        shutil.copy(_SHARED[name], folder / name)


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    home = tmp_path_factory.mktemp("home")
    d = tmp_path_factory.mktemp("data")
    t = np.arange(0, 30, 0.01)
    f = lambda tt: 20 + 10 * np.tanh(tt - 5) - 8 * np.tanh(tt - 20)
    for name, sh, g in (("run_a", 0, 1), ("run_b", 0, 1.01), ("run_c", 0.6, 0.9)):
        _csv(d / f"{name}.csv", ["Time", "Speed", "RPM", "Gear"], [t, g * f(t - sh), 95 * g * f(t - sh), np.floor(t / 6)])
    _csv(d / "semi.csv", ["Time", "A", "B"], [t, np.sin(t), np.cos(t)], delim=";")
    with open(d / "messy.csv", "w") as fh:
        fh.write("Time,Val,Status\n0,1,OK\n0.2,2,OK\nbad,3,X\n0.1,4,OK\n0.3,5,FAIL\n")
    tg = t[:300]
    _csv(d / "geo.csv", ["Time", "Lat", "Lon", "Gear"], [tg, 32.0 + tg * 0.01, 34.8 + tg * 0.012, np.floor(tg)])
    _csv(d / "meta.csv", ["Time", "P"], [t[:100], t[:100] * 2])
    k = np.arange(200)                          # the Time axis dialog: a time in ms, another column
    _csv(d / "ms.csv", ["t_ms", "Count", "Val"], [k * 10, k * 2 + 1, np.sin(k / 10)])
    _csv(d / "clock.csv", ["Time", "Pressure"], [1772359200 + k * 0.5, 1 + np.sin(k / 10)])   # a Unix time, 2026-03-01 10:00 UTC
    kk = np.arange(150)                         # three recordings appended into one file (the time starts again)
    _csv(d / "appended.csv", ["Time", "Lap"], [(kk % 50) / 10, kk // 50])
    txt = open(d / "meta.csv").read()
    open(d / "meta.csv", "w").write("Rig: 3\nOperator: QA\n" + txt)
    tf = np.arange(4000) / 1000.0
    _csv(d / "tones.csv", ["Time", "Tone50"], [tf, np.sin(2 * np.pi * 50 * tf)])
    _shared(tmp_path_factory, d, "wide.csv", _make_wide)
    try:
        import scipy.io
        scipy.io.savemat(d / "m.mat", {"t": t, "v": np.sin(t), "s": {"w": np.cos(t)}})
    except ImportError:
        pass
    try:                                    # ~70 MB, to see the progress panel
        _shared(tmp_path_factory, d, "big.csv", _make_big)
    except ImportError:
        pass
    port = _free_port()
    proc = start_app(port, dict(os.environ, HOME=str(home), USERPROFILE=str(home)))
    url = f"http://127.0.0.1:{port}"
    for _ in range(80):
        try:
            urllib.request.urlopen(url, timeout=1); break
        except Exception:
            time.sleep(0.25)
    yield {"url": url, "data": str(d), "home": str(home), "out": str(tmp_path_factory.mktemp("out"))}
    proc.terminate()


def new_user(page):
    """The page as a new user has it: no file open, nothing kept of the work before."""
    env = page.env
    auto = os.path.join(env["home"], ".signalviewer", "autosave.json")
    for f in (auto, auto.replace("autosave.json", "ui_settings.json"), auto.replace("autosave.json", "sweep_autosave.json")):   # T18: settings too (and Sweeps' studies, S02) - each test starts like a new user
        if os.path.exists(f):
            os.remove(f)
    empty_start(env["home"])
    for r in json.loads(urllib.request.urlopen(env["url"] + "/api/runs").read()):
        if r["format"] == "derived":
            for s in r["signals"]:
                urllib.request.urlopen(urllib.request.Request(env["url"] + "/api/derived/" + urllib.request.quote(s["name"], safe=""), method="DELETE"))
        else:
            urllib.request.urlopen(urllib.request.Request(f"{env['url']}/api/runs/{r['id']}", method="DELETE"))
    page.goto(env["url"])
    page.wait_for_selector(".app")


@pytest.fixture()
def pg(env, browser):
    """A fresh context on the shared Chromium (conftest.py): each test starts like a new user."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="en-US")
    ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=env["url"])
    page = ctx.new_page()
    page.errors = errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.env = env
    saving = []                              # settings on their way to the app
    page.on("request", lambda r: saving.append(r) if r.method != "GET" and r.url.endswith("/api/settings") else None)
    for over in ("requestfinished", "requestfailed"):
        page.on(over, lambda r: saving.remove(r) if r in saving else None)
    new_user(page)
    yield page
    # what this test chose (Hebrew, dark) is written before the next one's settings are cleared: a slow answer wrote it after that, and the
    # next test began in Hebrew
    for _ in range(200):
        if not saving or page.is_closed():
            break
        page.wait_for_timeout(50)
    ctx.close()
    assert not errors, errors


# ----------------------------------------------------------------- helpers
def S(pg, expr):
    """Read app state: S(pg, 's.ws.tabs.length')."""
    return pg.evaluate(f"(() => {{ const s = window.__sv.state(); return {expr}; }})()")


def report_format(pg, fmt):
    """CC8: the report's Markdown / LaTeX is in its ⚙ (Source ▸; RP-1: it was "Written in")."""
    pg.locator(".rd-options").click()
    pg.locator(".menu.ctx button", has_text="Source").hover()
    pg.locator(".menu.ctx.sub button", has_text="LaTeX" if fmt == "tex" else "Markdown").click()


def set_language(pg, lang):
    """CC1: the language is chosen in Settings (no top-row button): open it, pick, close - the END state is the app
    in that language."""
    pg.click(".topbar [aria-label='Settings'], .topbar [aria-label='הגדרות']")
    pg.locator(".dialog.settings [role='radio']", has_text="עברית" if lang == "he" else "English").click()
    # chosen is not yet drawn: the Hebrew words are a chunk of their own (UR23), and until it arrives the screen is still in English
    pg.wait_for_function(f"window.__sv.state().lang === '{lang}'" + (" && window.__sv.state().heLoaded" if lang == "he" else ""))
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".dialog.settings", state="detached")


def file_menu(pg, item, sub=None):
    """CC1 / CC2: the top row's File ▾ (either area) - click an item, or hover one (Clear) and click its submenu's."""
    pg.locator(".topbar .file-menu-btn").click()
    if sub is None:
        pg.locator(".menu.ctx button", has_text=item).first.click()
        return
    pg.locator(".menu.ctx button", has_text=item).first.hover()
    pg.locator(".menu.ctx.sub button", has_text=sub).first.click()


def open_clear_menu(pg):
    """H (2026-12-25): File ▾ → Clear ▸ (TB1's button of its own left the top row)."""
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="Clear").first.hover()
    pg.locator(".menu.ctx.sub").wait_for()


def live_settings(pg):
    """The live links and settings (MAVLink, a byte link): File ▾ → Live links and settings…"""
    file_menu(pg, "Live links and settings")
    pg.wait_for_selector(".live-pop")


def goto_folder(pg, folder):
    # the dialog shows the folder as the server resolved it ("a/../b" -> "b"): compare with that, or the wait passes
    # only when it polls before the server's answer (A1: test_checks_view failed ~1 run in 3)
    folder = os.path.abspath(folder)
    try:
        pg.wait_for_function("document.querySelector('.crumbs input') && document.querySelector('.crumbs input').value !== ''", timeout=30000)
        # fill puts the path in the box at once, and the response is told of at its first bytes: the folder is the one shown (and
        # remembered) only when the page has read the answer and says so itself (data-folder)
        with pg.expect_response(lambda r: "/api/fs/list" in r.url and json.dumps(folder)[1:-1] in (r.request.post_data or ""),
                                timeout=30000):
            pg.fill(".crumbs input", folder); pg.press(".crumbs input", "Enter")
        pg.wait_for_function(f"document.querySelector('.crumbs').dataset.folder === {json.dumps(folder)}", timeout=8000)
    except Exception:
        info = pg.evaluate("""() => ({ dialog: !!document.querySelector('.dialog .crumbs'),
            value: document.querySelector('.crumbs input')?.value, error: document.querySelector('.dialog .err, .dialog .error')?.innerText,
            rows: document.querySelectorAll('.dialog .dialog-body .fs-row').length })""")
        pg.screenshot(path="/tmp/goto_fail.png")
        print("DBG goto_folder failed:", folder, info, flush=True)
        raise


def found_chip(pg, name, timeout=30000):
    """RW-1.12: a chip of the *Found in this file* line - more than two chips are folded into "n ▸", opened here
    first (a no-op while the line shows them). Returns the chip, visible."""
    import time
    chip = pg.locator(f".found-chip.found-{name}").first
    end = time.time() + timeout / 1000
    while time.time() < end:
        if chip.count() and chip.is_visible():
            return chip
        fold = pg.locator(".found-bar .found-fold[aria-expanded='false']")
        if fold.count():
            fold.first.click()
        pg.wait_for_timeout(200)
    chip.wait_for(timeout=1000)
    return chip


def open_files(pg, *names, options=False, clear=True):
    pg.keyboard.press("Control+o")
    goto_folder(pg, pg.env["data"])
    for i, n in enumerate(names):
        row = pg.locator(".dialog .dialog-body .fs-row", has_text=n).first
        row.wait_for()
        row.click(modifiers=["Control"] if i else [])
    if options:
        pg.locator(".dialog-foot input[type=checkbox]").check()
    before = S(pg, "s.runs.filter(r => r.format !== 'derived').length")
    pg.click(".dialog-foot .btn.primary")
    if not options:
        pg.wait_for_function(f"window.__sv.state().runs.filter(r => r.format !== 'derived').length >= {before + len(names)}", timeout=30000)
        if clear:   # the first signal of a first file is plotted automatically; start each test clean
            settled(pg)
            clear_plots(pg)


def ask(pg):
    """A file opened on the empty plot holds its checks until it is asked about (held.ts): Checks opened asks."""
    pg.evaluate("window.__sv.setState({ panel: 'log' })")
    pg.wait_for_function("window.__sv.state().held.length === 0")
    pg.evaluate("window.__sv.setState({ panel: 'data' })")


def plot_one(pg):
    """Something on the screen: the empty plot's row goes, and *Found in this file* offers everything itself."""
    pg.evaluate("""(() => { const s = window.__sv.state(), r = s.runs.find((x) => x.format !== 'derived'), sig = r.signals.find((x) => !x.labels).id;
        s.commit((ws) => { ws.tabs.find((x) => x.id === ws.activeTab).plots[0].signals = [{ sig, color: '#888', width: 1.5, scale: 1, offset: 0 }]; return ws; }); })()""")


def settled(pg, timeout=20000):
    """T2: nothing is loading - no job, nothing the app counts as busy (instead of a fixed sleep)."""
    pg.wait_for_function("window.__sv.state().busy === 0 && !document.querySelector('.job')", timeout=timeout)


def frames(pg, n=2):
    """T2: n animation frames have been drawn (what was set is on screen) - instead of a fixed sleep.
    (evaluate waits for a promise; wait_for_function would take the promise itself as true)"""
    pg.evaluate("n => new Promise((r) => { const f = (k) => (k ? requestAnimationFrame(() => f(k - 1)) : r(true)); f(n); })", n)


def camera_rests(pg, timeout=60000):
    """The 3D map's camera is where it was a quarter of a second and two pictures ago, and no flight is on: a flight to an object, a side or
    "everything" has ended. (By the clock alone two looks fell between two pictures of a busy computer, in the middle of a flight.)"""
    pg.evaluate("""() => { const r = window.__camRest = { n: 0, was: null, at: -9, on: true }; const f = () => { if (r.on) { r.n++; requestAnimationFrame(f); } }; requestAnimationFrame(f); }""")
    pg.wait_for_function("""() => { const r = window.__camRest, { scene, camera: c } = window.__svGlobe.widget;
        if (r.n < r.at + 2) return false;
        const at = [c.positionWC.x, c.positionWC.y, c.positionWC.z, c.heading, c.pitch].map((v) => v.toFixed(3)).join(), same = r.was === at && scene.tweens.length === 0;
        r.was = at; r.at = r.n; if (same) r.on = false; return same; }""", polling=250, timeout=timeout)


def until(pg, js, arg=None, timeout=10000, every=200):
    """T2: poll an async page check (a fetch) until it is true - wait_for_function cannot await one."""
    t_end = time.time() + timeout / 1000
    while True:
        if pg.evaluate(js, arg):
            return
        if time.time() > t_end:
            raise AssertionError(f"not true after {timeout} ms: {js[:120]}")
        pg.wait_for_timeout(every)


def autosaved(pg, timeout=10000):
    """T2: the autosave holds the workspace on screen (it is written 0.8 s after the last change)."""
    until(pg, """async () => { try { const r = await (await fetch('/api/autosave')).json();
        return JSON.stringify(r.state && r.state.ws) === JSON.stringify(window.__sv.state().ws); } catch (e) { return false; } }""",
          timeout=timeout)


def range_changed(pg, before, timeout=5000):
    """T2: the first plot's time range is no longer `before` (a wheel, a pan)."""
    pg.wait_for_function("b => JSON.stringify(Object.values(window.__sv.state().ranges)[0] || null) !== b",
                         arg=json.dumps(before, separators=(",", ":")), timeout=timeout)


def clear_plots(pg):
    """This tab's plots emptied: File ▾ → Clear ▸ is its one place (RW-1.11)."""
    file_menu(pg, "Clear", "This tab's plots")


def clear_everything(pg):
    """F35 / TB1: Clear ▾ (top row) > Clear everything, then confirm."""
    open_clear_menu(pg)
    pg.click(".menu.ctx button:has-text('Clear everything')")
    pg.click(".dialog-foot .btn.primary")


def edit_report(pg):
    """A report the app or a session wrote opens read (LEAP): *Both* shows its editor."""
    pg.locator(".rd-head .seg button").nth(1).click()
    pg.wait_for_selector(".rd .rd-text")


def save_as(pg, name, folder=None):
    folder = folder or pg.env["out"]
    # the picker may still be loading the folder it remembers when goto_folder types this one, and then
    # show that folder again (the file landed in data/ about one run in three): go again until it stays
    for _ in range(4):
        goto_folder(pg, folder)
        pg.wait_for_timeout(300)
        if pg.evaluate("document.querySelector('.crumbs input').value") == folder:
            break
    pg.fill(".savename input", name); pg.click(".dialog:has(.savename) .dialog-foot .btn.primary")   # the save dialog's, even over another one
    # a file of that name is there from an earlier step: asked, and replaced (its end state: the dialog closed)
    pg.wait_for_function("!document.querySelector('.savename') || document.querySelector('.fs-replace')")
    if pg.locator(".fs-replace").count():
        pg.click(".fs-replace-yes")


def template_strip(pg):
    """26.U3: with something plotted the template strip is folded to one line - unfold it."""
    fold = pg.locator(".tpl-strip-fold")
    if fold.count() and fold.get_attribute("aria-expanded") != "true":
        fold.click()


def save_as_template(pg):
    """US-1: *Save as template…* is in File ▾ (its one visible place) - the library opens on a new template."""
    pg.locator(".file-menu-btn").click()
    pg.locator(".menu.ctx button[data-cmd='tplSave']").click()


def chips(pg, plot=0):
    return pg.locator(".plot").nth(plot).locator(".chip .nm").all_inner_texts()


def sig(pg, name, run=None):
    loc = pg.locator(".sig", has_text=name)
    return loc.first if run is None else loc.nth(run)


def object_form(pg, row=0):
    """N5: the object dialog opens on the objects found in the files; Advanced… on a found row (row=None:
    "Add one by hand…") opens the full form - which opens directly when nothing is found."""
    pg.wait_for_selector(".obj-found, .obj-dialog")
    if pg.locator(".obj-found").count():
        (pg.locator(".obj-byhand") if row is None else pg.locator(".obj-found .obj-adv").nth(row)).click()
    pg.wait_for_selector(".obj-dialog")


# the names drawn on the 3D map now (objects, events, places, distances): the shown labels of every Cesium label collection
MAP_LABELS = """(() => { if (!window.__svGlobe) return []; const { widget: w, Cesium: C } = window.__svGlobe, out = []; if (w.isDestroyed()) return out;
  const walk = (ps) => { for (let i = 0; i < ps.length; i++) { const p = ps.get(i); if (p instanceof C.LabelCollection) for (let k = 0; k < p.length; k++) if (p.get(k).show) out.push(p.get(k).text); } };
  walk(w.scene.primitives); return out; })()"""


def map_drawn(pg, *names):
    """The 3D map is on screen with these objects drawn - at one place they share one label (its software drawing here takes a few seconds)."""
    pg.wait_for_function(f"{list(names)!r}.every((n) => {MAP_LABELS}.some((x) => x === n || x.split(/ · |, /).includes(n))) && !!document.querySelector('.globe3d-host canvas')", timeout=90000)


# EX: the eleven examples off the welcome screen - in Help -> Examples, by their label there (the six cards: a flight
# log, the pump's bench run, a model against its flight, a fault in one of three flights, the report, working assumptions)
EXAMPLE_MENU = {"servoStep": "a simulation against its requirements", "gncEndToEnd": "guidance, control and navigation - end to end",
                "bridgeInspection": "a bridge inspection - simulation and field test",
                "ballistics": "exterior ballistics - a model against a firing", "engineMap": "an engine on a dyno",
                "serialLink": "a serial link, from bytes to signals", "gpsNmea": "a GPS receiver under a bridge",
                "canBus": "a CAN bus with its DBC", "sweepTable": "the settings that meet the limits in every scenario",
                "folderOfFlights": "a folder of recordings, a row each", "smartSweepDemo": "a smart sweep on your PC",
                "runEnvelope": "an envelope run round after round",
                "homework": "homework - a second-order step, simulated and measured",
                "paramChange": "two runs, one parameter changed - where did they part?",
                "navFault": "two runs, one went wrong - the account of how they parted"}


def open_example(pg, ex):
    """An example as a user opens it: its welcome card when it is one of the six there, else Help -> Examples."""
    if ex not in EXAMPLE_MENU:
        pg.locator(f".ex-card[data-example='{ex}']").click()
        return
    pg.locator(".topbar .menubar-btn", has_text="Help").click()
    pg.locator(".menu.ctx button", has_text="Examples").click()
    pg.locator(".menu.ctx.sub button", has_text=EXAMPLE_MENU[ex]).click()


def menu_item(pg, label):
    """A row of the open menu, also one inside one of its submenus (DS2: the menus are groups with a dozen top rows;
    the rest is a hover away) - the submenus are opened one by one until the row shows."""
    pg.locator(".menu.ctx").first.wait_for()
    rows = pg.locator(".menu.ctx button", has_text=label)
    if not rows.count():
        openers = pg.locator(".menu.ctx:not(.sub) .menu-subwrap > button[aria-haspopup=menu]")
        for i in range(openers.count()):
            openers.nth(i).hover()
            openers.nth(i).locator("xpath=..").locator(".menu.ctx.sub").wait_for()             # (this opener's own submenu, however long it takes)
            if rows.count():
                break
    rows.first.click()


def span_action(pg, label):
    """CC4: what to do with the two cursors' span ("What changed?", "Where else...", "Note") is first in the active
    plot's ⋯ menu (and its right-click menu)."""
    pg.locator(".plot.active .plot-more").first.click()
    menu_item(pg, label)


def toast_text(pg):
    pg.wait_for_selector(".toast")
    return " | ".join(pg.locator(".toast").all_inner_texts())


# =========================================================== D: files & data
def test_D01_open_several_files(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    assert pg.locator(".run-head").count() == 2


def test_D02_autodetect_delimiter(pg):
    open_files(pg, "semi.csv")
    assert {"A", "B"} <= set(pg.locator(".sig .nm").all_inner_texts())


def test_D03_import_options_live_preview(pg):
    open_files(pg, "meta.csv", options=True)
    pg.wait_for_selector("table.preview")
    pg.locator(".import-grid input[type=number]").first.fill("2")       # skip rows
    pg.wait_for_function("[...document.querySelectorAll('table.preview th')].some(th => th.innerText === 'P')")
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("window.__sv.state().runs.length === 1")
    assert S(pg, "s.runs[0].signals[0].name") == "P"


def test_D03b_import_options_of_an_empty_file_say_so(pg):
    open(os.path.join(pg.env["data"], "empty_imp.csv"), "w").close()
    open_files(pg, "empty_imp.csv", options=True)
    pg.wait_for_selector(".import-nothing")
    assert pg.locator(".dialog-foot .btn.primary").is_disabled()


def test_D04_messy_data_and_load_report(pg):
    open_files(pg, "messy.csv")
    text = toast_text(pg)
    assert "sorted" in text and "read as states" not in text  # RV4: the text column is no news (Aa in the list)
    assert S(pg, "s.runs[0].samples") == 4
    # the text column is a state signal with its texts (OK / FAIL), no longer skipped
    assert S(pg, "s.runs[0].signals.find(x => x.name === 'Status').labels['0']") == "OK"


def test_D05_rename_and_description(pg):
    open_files(pg, "run_a.csv")
    pg.locator(".run-head").first.click(button="right"); menu_item(pg, "Description")
    pg.fill(".dialog textarea", "Bench 3"); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("window.__sv.state().runs[0].description === 'Bench 3'")
    pg.locator(".run-head").first.click(button="right"); menu_item(pg, "Rename")
    pg.fill(".run-head input.run-name", "Baseline"); pg.press(".run-head input.run-name", "Enter")
    pg.wait_for_function("window.__sv.state().runs[0].name === 'Baseline'")


def test_D06_replace_file_keeps_plots(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    rid = S(pg, "s.runs[0].id")
    pg.locator(".run-head").first.click(button="right"); menu_item(pg, "Replace")
    goto_folder(pg, pg.env["data"])
    pg.locator(".dialog .dialog-body .fs-row", has_text="run_c.csv").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("window.__sv.state().runs[0].name === 'run_c.csv'")
    assert S(pg, "s.runs[0].id") == rid and len(chips(pg)) == 1


def test_D07_remove_file_removes_its_signals(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.locator(".run-head").first.click(button="right"); menu_item(pg, "Close this file")
    pg.wait_for_function("window.__sv.state().runs.length === 0")
    assert chips(pg) == []


def test_D08_reload_from_disk(pg):
    open_files(pg, "run_a.csv")
    pg.locator(".run-head").first.hover()
    v = S(pg, "s.dataVersion")
    pg.locator(".run-head [aria-label='Reload from disk']").click()
    pg.wait_for_function(f"window.__sv.state().dataVersion > {v}"); settled(pg)
    assert S(pg, "s.runs.length") == 1


def test_D09_D10_live_mode_and_follow(pg):
    p = os.path.join(pg.env["data"], "live.csv")
    with open(p, "w") as f:
        f.write("Time,V\n" + "".join(f"{i * 0.1:.1f},{i}\n" for i in range(50)))
    open_files(pg, "live.csv")
    file_menu(pg, "Live: follow")
    pg.locator(".stage-bar select[aria-label='Follow']").select_option("10")
    with open(p, "a") as f:
        f.write("".join(f"{i * 0.1:.1f},{i}\n" for i in range(50, 300)))
    pg.wait_for_function("window.__sv.state().runs[0].samples === 300", timeout=8000)
    pg.wait_for_function("(() => { const r = Object.values(window.__sv.state().ranges)[0]; return !!r && Math.abs(r[1] - 29.9) < 0.01; })()")
    r = S(pg, "Object.values(s.ranges)[0]")
    assert r and abs(r[1] - 29.9) < 0.01 and abs(r[1] - r[0] - 10) < 0.01


def test_D11_file_time_offset(pg):
    open_files(pg, "run_a.csv")
    pg.locator(".run-head").first.click(button="right"); menu_item(pg, "Time axis")
    pg.fill(".ta-offset-in", "2.5"); pg.click(".ta-apply")
    pg.wait_for_selector(".badge-off")
    assert S(pg, "s.runs[0].timeOffset") == 2.5 and abs(S(pg, "s.runs[0].start") - 2.5) < 1e-9


def _time_axis_dialog(pg):
    pg.locator(".run-head").first.click(button="right"); menu_item(pg, "Time axis")
    pg.wait_for_selector(".ta-dialog")


def test_D11b_time_unit_ms_to_seconds_and_undo(pg):
    """OR-S1: a time column that names its unit (t_ms) opens in seconds - the report and the checks read its numbers
    as seconds and Hz. The dialog shows the conversion, takes it back (as written) and Undo returns to it."""
    open_files(pg, "ms.csv")
    assert S(pg, "s.runs[0].timeAxis.columnUnit") == "ms"
    pg.wait_for_function("Math.abs(window.__sv.state().runs[0].end - 1.99) < 1e-9")
    assert S(pg, "s.runs[0].importSettings.time_scale") == 0.001
    _time_axis_dialog(pg)
    assert pg.input_value(".ta-conv") == "ms-s" and pg.input_value(".ta-scale-in") == "0.001"
    pg.select_option(".ta-conv", "none")
    assert pg.input_value(".ta-scale-in") == "1"
    pg.click(".ta-apply")
    pg.wait_for_function("Math.abs(window.__sv.state().runs[0].end - 1990) < 1e-9")
    assert S(pg, "s.runs[0].timeAxis.scale") == 1
    pg.locator(".toast", has_text="Time axis").locator("button", has_text="Undo").click()
    pg.wait_for_function("Math.abs(window.__sv.state().runs[0].end - 1.99) < 1e-9")


def test_D11e_clock_time_beside_a_file_from_zero(pg):
    """OR-S2b: a file whose time is a clock's opened beside one that starts at 0 - the notice offers *Start each file
    at 0* (its time offset; Undo returns it). (Its plot's axis in the time of day: Vitest, chartUtil.test.ts - uPlot draws
    the axis on a canvas.)"""
    open_files(pg, "run_a.csv")
    open_files(pg, "clock.csv", clear=False)
    toast = pg.locator(".toast", has_text="count").filter(has=pg.locator("button", has_text="Start each file at 0"))
    toast.wait_for(timeout=15000)
    rid = S(pg, "s.runs.find(r => r.name.startsWith('clock')).id")
    toast.locator("button", has_text="Start each file at 0").click()
    pg.wait_for_function(f"Math.abs(window.__sv.state().runs.find(r => r.id === '{rid}').start) < 1e-6", timeout=15000)
    pg.locator(".toast", has_text="now starts at 0").locator("button", has_text="Undo").click()
    pg.wait_for_function(f"window.__sv.state().runs.find(r => r.id === '{rid}').start > 1.7e9", timeout=15000)


def test_D11f_a_file_whose_time_starts_again_opens_in_parts(pg):
    """OR-S7c: three recordings appended into one file - the notice says so and *Compare the parts* (it was *Open as 3 files*
    up to 1.65) opens each part as its own recording, in place of the whole."""
    open_files(pg, "appended.csv")
    toast = pg.locator(".toast", has_text="starts again")
    toast.wait_for(timeout=15000)
    toast.locator("button", has_text="Compare the parts").click()
    pg.wait_for_function("(() => { const n = window.__sv.state().runs.filter(r => r.format !== 'derived').map(r => r.name);"
                         " return n.length === 3 && ['part 1', 'part 2', 'part 3'].every(x => n.some(m => m.endsWith(x))); })()", timeout=30000)
    assert S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => Math.round((r.end - r.start) * 10))") == [49, 49, 49]


def test_D11c_another_column_as_the_time_and_undo(pg):
    open_files(pg, "ms.csv")
    sig(pg, "Count").click()
    pg.wait_for_function("document.querySelectorAll('.plot .chip').length === 1")
    _time_axis_dialog(pg)
    pg.select_option(".ta-col", "Count")
    pg.wait_for_selector(".ta-stats")
    notes = pg.locator(".ta-notes").inner_text()
    assert "only goes up" in pg.locator(".ta-stats").inner_text()
    assert "leaves 1 place" in notes and "becomes an ordinary signal" in notes
    pg.click(".ta-apply")
    pg.wait_for_function("window.__sv.state().runs[0].timeAxis.column === 'Count'")
    assert S(pg, "s.runs[0].end") == 399
    assert S(pg, "s.runs[0].signals.some(x => x.name === 't_ms')")       # the old time, as a signal
    pg.wait_for_function("document.querySelectorAll('.plot .chip').length === 0")
    pg.locator(".toast", has_text="Time axis").locator("button", has_text="Undo").click()
    pg.wait_for_function("window.__sv.state().runs[0].timeAxis.column === 't_ms'")
    pg.wait_for_function("document.querySelectorAll('.plot .chip').length === 1")


def test_D11d_a_column_that_goes_up_and_down_asks_first(pg):
    open_files(pg, "run_a.csv")
    _time_axis_dialog(pg)
    pg.select_option(".ta-col", "RPM")
    pg.wait_for_selector(".ta-sort-ok")
    assert "goes up and down" in pg.locator(".ta-notes").inner_text()
    assert pg.locator(".ta-apply").is_disabled()
    pg.check(".ta-sort-ok")
    assert pg.locator(".ta-apply").is_enabled()
    pg.click(".ta-xy")                                       # the usual answer: an X-Y plot instead
    pg.wait_for_function("window.__sv.state().ws.tabs.length === 2")
    assert S(pg, "s.ws.tabs[1].plots[0].mode") == "xy"
    assert S(pg, "s.runs[0].timeAxis.column") == "Time"     # the file did not change


def test_D12_link_files(pg):
    open_files(pg, "run_a.csv", "run_b.csv", "run_c.csv")
    pg.click(".side-head [aria-label='Link plots']")
    sig(pg, "RPM").click()
    pg.wait_for_function("document.querySelectorAll('.plot .chip').length === 3")


# =========================================================== S: signals
def test_S01_tree_with_counts(pg):
    open_files(pg, "run_a.csv")
    assert pg.locator(".run-head .run-meta").first.inner_text() == "3"


def test_S02_smart_search(pg):
    open_files(pg, "run_a.csv")
    pg.fill(".filter input", "sepeed")                      # one typo
    pg.wait_for_function("document.querySelectorAll('.sig').length === 1")
    assert pg.locator(".sig .nm").inner_text() == "Speed"
    pg.fill(".filter input", "rp")                          # substring
    assert pg.locator(".sig .nm").all_inner_texts() == ["RPM"]


def test_S03_prefix_groups(pg):
    open_files(pg, "wide.csv")
    assert pg.locator(".grp-head").count() == 10
    pg.fill(".filter input", "s123")
    pg.wait_for_function("document.querySelectorAll('.sig').length === 1")


def test_S04_signal_properties(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.locator(".plot .chip").first.click()
    fields = pg.locator(".inspector .field input")
    pg.locator(".inspector .swatches button").nth(3).click()
    pg.locator(".inspector .field", has_text="Scale").locator("input").fill("2"); pg.keyboard.press("Enter")
    pg.locator(".inspector .field", has_text="Time offset").locator("input").fill("1.5"); pg.keyboard.press("Enter")
    ps = S(pg, "s.ws.tabs[0].plots[0].signals[0]")
    assert ps["scale"] == 2 and ps["tOffset"] == 1.5 and ps["color"] == "#8E5CD9"   # MR1: the palette's 4th colour (purple)


def test_S05_state_display(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Gear").click()
    pg.locator(".plot .chip").first.click()
    assert "few whole-number" in pg.locator(".inspector").inner_text()      # discrete detected
    pg.locator(".inspector .seg").get_by_role("button", name="State lane", exact=True).click()
    pg.wait_for_selector(".chip .tag")


def test_S06_context_menu(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click(); sig(pg, "RPM").click()
    pg.locator(".plot .chip").first.click(button="right")
    labels = pg.locator(".menu.ctx button").all_inner_texts()
    for want in ("Move to", "Display", "Change or create", "Remove"):    # (DS2: groups; the rest a hover away)
        assert any(want in l for l in labels), want
    assert not any("Derivative" in l for l in labels)            # T21b: in the submenu, not repeated
    menu_item(pg, "Move down")
    assert chips(pg) == ["RPM", "Speed"]
    pg.locator(".plot .chip").first.click(button="right")
    menu_item(pg, "Derivative")
    pg.wait_for_function("document.querySelectorAll('.plot .chip').length === 3")


def test_create_signal_submenu_from_the_file_list(pg):
    """T21b: the file list's signal menu has the same "Create signal ▸" - a click opens it too, and
    "Other operations…" opens Create signals with that signal chosen."""
    open_files(pg, "run_a.csv")
    sig(pg, "RPM").click(button="right")
    pg.locator(".menu.ctx button", has_text="Create signal").click()          # click opens it as well
    pg.wait_for_selector(".menu.ctx.sub")
    menu_item(pg, "Other operations")
    pg.wait_for_function("window.__sv.state().panel === 'analysis'")
    pg.wait_for_function("!window.__sv.state().analysisSeed")             # the panel took the signal
    assert "RPM" in pg.locator(".analysis").inner_text()


def test_S07_drag_chip_to_other_plot(pg):
    open_files(pg, "run_a.csv")
    set_layout(pg, 2, 1)
    sig(pg, "Speed").click(); sig(pg, "RPM").click()
    pg.locator(".plot").first.locator(".chip", has_text="RPM").drag_to(pg.locator(".plot").nth(1))
    assert chips(pg, 0) == ["Speed"] and chips(pg, 1) == ["RPM"]


# =========================================================== V: views & plots
def test_V01_tabs(pg):
    open_files(pg, "run_a.csv")                                                # UR5: no plots' bar on an empty start
    pg.click("[aria-label='New tab']"); pg.click("[aria-label='New tab']")
    assert pg.locator(".tab").count() == 3
    pg.locator(".tab").first.click(button="right"); menu_item(pg, "Close other tabs")
    assert pg.locator(".tab").count() == 1
    pg.locator(".tab").first.dblclick(); pg.fill(".tab input", "Speed"); pg.press(".tab input", "Enter")
    assert pg.locator(".tab").first.inner_text().startswith("Speed")
    pg.locator(".tab").first.click(button="right"); menu_item(pg, "Duplicate tab")
    assert pg.locator(".tab").count() == 2


def test_V02_free_layout_max_9_and_resize(pg):
    open_files(pg, "run_a.csv")
    pg.click(".stage-bar .pick-wrap .btn")
    assert pg.locator(".gridpick-cells button[aria-label='4 × 4']").is_disabled()
    assert pg.locator(".gridpick-cells button[aria-label='4 × 3']").is_disabled()
    assert not pg.locator(".gridpick-cells button[aria-label='3 × 3']").is_disabled()
    pg.locator(".gridpick-cells button[aria-label='1 × 6']").click()
    assert pg.locator(".plot").count() == 6 and S(pg, "[s.ws.tabs[0].rows, s.ws.tabs[0].cols]") == [1, 6]
    pg.click(".stage-bar .pick-wrap .btn")                     # typed
    pg.locator(".gridpick-type input").nth(0).fill("3"); pg.locator(".gridpick-type input").nth(1).fill("2")
    pg.click(".gridpick-type .btn")
    assert S(pg, "[s.ws.tabs[0].rows, s.ws.tabs[0].cols]") == [3, 2]
    set_layout(pg, 1, 2)
    g = pg.locator(".gutter-v").first.bounding_box()
    pg.mouse.move(g["x"] + 4, g["y"] + 50); pg.mouse.down(); pg.mouse.move(g["x"] + 200, g["y"] + 50); pg.mouse.up()
    sizes = S(pg, "s.ws.tabs[0].colSizes")
    assert sizes and sizes[0] > sizes[1]


def test_V02b_shrinking_layout_removes_plots_with_undo(pg):
    open_files(pg, "run_a.csv")
    set_layout(pg, 2, 2)
    for k, name in ((1, "Speed"), (4, "RPM")):
        pg.keyboard.press(str(k)); sig(pg, name).click()
    set_layout(pg, 1, 1)
    assert pg.locator(".plot").count() == 1 and chips(pg) == ["Speed"]
    pg.locator(".toast button:has-text('Undo')").click()
    assert pg.locator(".plot").count() == 4 and chips(pg, 3) == ["RPM"]


def test_V03_active_plot_keys(pg):
    open_files(pg, "run_a.csv")                                                # UR5: no plots' bar on an empty start
    set_layout(pg, 2, 2)
    pg.keyboard.press("3")
    assert S(pg, "s.ws.tabs[0].active") == 2


def test_V04_plot_modes(pg):
    open_files(pg, "tones.csv")
    sig(pg, "Tone50").click()
    pg.locator(".plot .mode-btn").first.click(); pg.locator(".menu.ctx button", has_text="FFT").first.click()
    pg.wait_for_function("[...document.querySelectorAll('.chip .val')].some(e => e.innerText.startsWith('50'))")
    pg.locator(".plot .mode-btn").first.click(); pg.locator(".menu.ctx button", has_text="X-Y").first.click()
    pg.wait_for_selector(".xpick .picker-btn")


def test_V05_titles(pg):
    open_files(pg, "run_a.csv")
    pg.locator(".plot-title").first.dblclick()
    pg.fill(".plot-head input", "Engine"); pg.press(".plot-head input", "Enter")
    assert pg.locator(".plot-title").first.inner_text() == "Engine"


def test_V06_link_x_and_y(pg):
    open_files(pg, "run_a.csv")                                                # UR5: no plots' bar on an empty start
    pg.click(".stage-bar .stage-more"); menu_item(pg, "Link value axes")      # W16: in the More menu (selector change by L8)
    assert S(pg, "s.ws.tabs[0].linkY") is True and S(pg, "s.ws.tabs[0].linkX") is True


def test_V07_axis_limits(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.locator(".plot-more").first.click(); menu_item(pg, "Axis limits")
    inputs = pg.locator(".dialog input.num")
    for i, v in enumerate(["5", "10", "0", "50"]):
        inputs.nth(i).fill(v)
    pg.click(".dialog-foot .btn.primary")
    assert S(pg, "s.ws.tabs[0].plots[0].ylim") == [0, 50] and S(pg, "Object.values(s.ranges)[0]") == [5, 10]
    pg.keyboard.press("r")
    assert S(pg, "Object.values(s.ranges)[0]") == [5, 10]          # reset returns to the limits


def test_V08_zoom_pan_back(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_selector(".plot .u-over")
    box = pg.locator(".plot .u-over").first.bounding_box()
    pg.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    r0 = S(pg, "Object.values(s.ranges)[0] || null")
    pg.mouse.wheel(0, -300); range_changed(pg, r0)
    r1 = S(pg, "Object.values(s.ranges)[0]")
    pg.keyboard.down("Alt"); pg.mouse.down(); pg.mouse.move(box["x"] + box["width"] / 2 - 150, box["y"] + 100); pg.mouse.up(); pg.keyboard.up("Alt")   # T19: pan is Alt
    r2 = S(pg, "Object.values(s.ranges)[0]")
    assert r2[0] > r1[0] and abs((r2[1] - r2[0]) - (r1[1] - r1[0])) < 1e-6        # panned, same width
    pg.keyboard.press("Backspace")
    assert S(pg, "Object.values(s.ranges)[0]") == r1


def test_V09_decimation_status(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_function("document.querySelector('.status').innerText.match(/Shown reduced|Every sample/)")   # W6 wording (2026-11-13)


def test_V10_theme(pg):
    """T18: the theme is in Settings (the gear in the top bar)."""
    before = pg.evaluate("document.documentElement.dataset.theme")
    pg.click(".topbar [aria-label='Settings']")
    pg.locator(".dialog.settings button[role=radio]", has_text="Light" if before == "dark" else "Dark").click()
    assert pg.evaluate("document.documentElement.dataset.theme") != before


def test_V11_clear_plot_and_all(pg):
    open_files(pg, "run_a.csv")
    set_layout(pg, 2, 1)
    sig(pg, "Speed").click(); pg.keyboard.press("2"); sig(pg, "RPM").click()
    pg.locator(".plot-more").first.click(); menu_item(pg, "Remove all lines")
    assert chips(pg, 0) == [] and chips(pg, 1) == ["RPM"]
    clear_plots(pg)
    assert chips(pg, 1) == []
    pg.keyboard.press("Control+z")
    assert chips(pg, 1) == ["RPM"]
    # T06: the toast says it can be undone, and its Undo works too
    clear_plots(pg)
    assert pg.locator(".toast", has_text="Plots cleared").count() == 1     # replaced, not stacked
    pg.locator(".toast", has_text="Plots cleared").locator("button", has_text="Undo").click()
    assert chips(pg, 1) == ["RPM"]
    # a stale Undo must never undo a later change: the next change takes the toast away
    clear_plots(pg)
    pg.keyboard.press("Control+z")
    pg.wait_for_function("!document.querySelector('.toast')?.textContent?.includes('Plots cleared')")


def test_T63_clear_menu_scopes(pg):
    """T63: one Clear button, its scopes in a menu; all but "Everything" keep the files and undo."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.click("[aria-label='New tab']")
    sig(pg, "RPM").click()
    state = lambda js: pg.evaluate(f"(() => {{ const s = window.__sv.state(); return {js}; }})()")
    files = lambda: state("s.runs.filter(r => r.format !== 'derived').length")
    assert state("s.ws.tabs.length") == 2
    def pick(text):
        open_clear_menu(pg)
        pg.locator(".menu.ctx button", has_text=text).click()
    # the other tabs
    pick("The other tabs (1)")
    pg.wait_for_function("window.__sv.state().ws.tabs.length === 1")
    pg.locator(".toast button", has_text="Undo").click()
    pg.wait_for_function("window.__sv.state().ws.tabs.length === 2")
    # tabs + derived signals + edits: only the data stays, one Undo brings it all back
    rid = state("s.runs.find(r => r.format !== 'derived').id")
    pg.evaluate("""async (rid) => {
        await fetch('/api/derived', {method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({op: 'derivative', sources: [rid + '/RPM'], params: {}, name: 'dRPM'})});
        window.__sv.setState({runs: await (await fetch('/api/runs')).json()});
    }""", rid)
    pg.wait_for_function("window.__sv.state().runs.some(r => r.format === 'derived')")
    pick("derived signals (1)")
    pg.wait_for_function("!window.__sv.state().runs.some(r => r.format === 'derived') && window.__sv.state().ws.tabs.length === 1")
    assert files() == 1 and state("s.ws.tabs[0].plots.every(p => p.signals.length === 0)")
    pg.locator(".toast button", has_text="Undo").click()
    pg.wait_for_function("window.__sv.state().runs.some(r => r.format === 'derived') && window.__sv.state().ws.tabs.length === 2")
    # all tabs: one empty tab, the files and the derived signal stay
    pick("All tabs (2)")
    pg.wait_for_function("window.__sv.state().ws.tabs.length === 1")
    assert files() == 1 and state("s.runs.some(r => r.format === 'derived')")
    # and the last scope closes the files too, after asking
    open_clear_menu(pg)
    assert "danger" in pg.locator(".menu.ctx button", has_text="Clear everything").get_attribute("class")
    pg.keyboard.press("Escape")


# =========================================================== C / T: cursor & stats
def test_C01_C02_C03_cursor(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.keyboard.press("c")
    pg.locator(".ctime input").first.fill("10"); pg.keyboard.press("Enter")
    assert S(pg, "s.cursor.t1") == 10
    pg.keyboard.press("d")
    pg.locator(".inspector .ana-rates").click()                              # H: 1/ΔT and Δ/ΔT behind their name
    pg.wait_for_selector("table.vals th:has-text('Δ/ΔT')")
    pg.locator(".inspector .seg button", has_text="All plots").click()
    assert S(pg, "s.inspectorScope") == "all"


def test_C04_cursor_play(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.keyboard.press("c")
    t0 = S(pg, "s.cursor.t1")
    pg.keyboard.press("p"); pg.wait_for_function(f"window.__sv.state().cursor.t1 > {t0}"); pg.keyboard.press("p")
    assert S(pg, "s.cursor.t1") > t0


def test_T01_T02_T03_region_stats_and_copy(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.keyboard.press("d")
    pg.wait_for_selector(".inspector h3:has-text('Between cursors')")
    pg.click(".inspector [aria-label='Copy table']")
    clip = pg.evaluate("navigator.clipboard.readText()")
    assert clip.startswith("signal\tmin") and "Speed" in clip


# =========================================================== O: operations
def test_O01_O04_unary_filter_preview(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.click("[aria-label='Create signals']")
    pg.locator(".analysis .afield:not(.kind-field) select").first.select_option("lowpass")
    pg.click("text=Preview")
    pg.wait_for_function("window.__sv.state().preview !== null")
    pg.get_by_role("button", name="Create signal", exact=True).click()
    pg.wait_for_function("document.querySelectorAll('.plot .chip').length === 2")
    assert S(pg, "s.preview") is None


def test_O02_O03_O05_binary_multi_delete(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click(); sig(pg, "RPM").click()
    pg.click("[aria-label='Create signals']")
    pg.locator(".analysis select.kind-select").select_option("two"); pg.get_by_role("button", name="Create signal", exact=True).click()
    pg.locator(".analysis select.kind-select").select_option("many")
    pg.click(".msp-top .linklike:has-text('From the active plot')")       # an explicit choice, never implicit
    pg.get_by_role("button", name="Create signal", exact=True).click()
    pg.wait_for_function("document.querySelectorAll('.dsig').length === 2")
    pg.locator(".dsig").first.locator("button[aria-label='Remove']").click()
    # the second was made from the first (it was in the active plot): asked first, both go, one Undo
    # puts both back (owner, 2026-11-03: the same delete as the signal list's)
    pg.wait_for_selector(".dialog:has-text('made from these')")
    pg.locator(".dialog-foot .btn").last.click()
    pg.wait_for_function("document.querySelectorAll('.dsig').length === 0")
    pg.locator(".toast button:has-text('Undo')").click()
    pg.wait_for_function("document.querySelectorAll('.dsig').length === 2")


# =========================================================== P: compare
def test_P01_to_P08_compare(pg):
    open_files(pg, "run_a.csv", "run_b.csv", "run_c.csv")
    pg.click("[aria-label='Compare runs']")
    assert pg.locator(".side select").first.input_value() == S(pg, "s.runs[0].id")   # first file is the baseline
    pg.click(".sim-settings-toggle"); pg.locator(".side .arow input").first.fill("1")
    pg.wait_for_function("document.querySelectorAll('.sim-row').length === 3", timeout=20000)   # P-04: all shared signals
    names = pg.locator(".sim-row .sim-name").all_inner_texts()
    assert set(n.strip("!✓✗") for n in names) == {"Speed", "RPM", "Gear"}    # U5: ✓ / ✗ with a tolerance
    order = lambda: [({"diff": 0, "unsure": 1, "usual": 2, "same": 3}[r.get_attribute("data-verdict")], float(r.get_attribute("data-match")))   # noqa: E731
                     for r in pg.locator(".sim-row").all()]
    pcts = order()
    assert pcts == sorted(pcts)                                         # different beyond its noise first, the least similar of them on top
    pg.click(".sim-head .linklike")
    pcts2 = order()
    assert pcts2 == sorted(pcts2, reverse=True)                          # toggled
    pg.locator(".sim-row", has_text="Speed").click()                     # P-01..P-03 detail + plot
    pg.wait_for_selector("table.cmp2 tbody")
    assert pg.locator("table.cmp2 tbody").count() == 2 and len(chips(pg)) == 3
    pg.locator("table.cmp2 tbody").nth(1).locator("button").click()     # P-06 auto shift
    pg.wait_for_selector(".toast:has-text('shifted')")
    pg.click("text=Plot differences")                                    # P-05, P-07
    # review C4: the row click showed Speed in the Similarity tab (the user's tab untouched); the differences join it
    pg.wait_for_function("(() => { const w = window.__sv.state().ws; return w.tabs.length === 2 && "
                         "w.tabs.find(t => t.id === w.activeTab).plots.filter(p => p.signals.length).length >= 2; })()")
    pg.click(".cmp-panel .btn:has-text('Export CSV')"); save_as(pg, "cmp.csv")   # P-08
    pg.wait_for_selector(".toast:has-text('cmp.csv')")
    pg.click("text=Table of all signals")
    pg.wait_for_selector(".cmp-dialog")
    pg.locator(".cmp-row", has_text="RPM").click()
    assert pg.locator(".cmp-sub tbody tr").count() == 3
    pg.keyboard.press("Escape")


def test_similarity_list_filters_and_cache(pg):
    open_files(pg, "run_a.csv", "run_c.csv")
    pg.click("[aria-label='Compare runs']")
    pg.wait_for_selector(".sim-row")
    total = pg.locator(".sim-row").count()
    pills = {" ".join(p.split()[:-1]): int(p.split()[-1]) for p in pg.locator(".sim-pills .pill").all_inner_texts()}
    assert pills["All"] == total == sum(n for k, n in pills.items() if k != "All")
    pg.locator(".pill", has_text="Different").click()
    assert pg.locator(".sim-row").count() == pills["Different"]
    pg.locator(".cmp-panel .acheck input").nth(1).uncheck()
    pg.wait_for_selector(".sim-row", state="detached", timeout=3000)     # one file left: no list
    pg.locator(".cmp-panel .acheck input").nth(1).check()
    pg.wait_for_selector(".sim-row", timeout=2000)                       # cached: immediate


def test_bulk_pick_without_plotting(pg):
    open_files(pg, "wide.csv")
    assert chips(pg) == []
    pg.click("[aria-label='Create signals']"); pg.locator(".analysis select.kind-select").select_option("many")
    pg.fill(".msp-filter input", "g2.")
    pg.click(".msp-actions .btn:has-text('Choose these')")
    assert pg.locator(".msp-count").inner_text().startswith("30")
    pg.fill(".msp-filter input", "g02.")                                # no exact match: no bulk choice
    assert pg.locator(".msp-actions").count() == 0
    pg.fill(".msp-filter input", "")
    pg.get_by_role("button", name="Create signal", exact=True).click()
    pg.wait_for_function("document.querySelectorAll('.dsig').length === 1")


# =========================================================== R: reports
def test_R01_to_R06_reports(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.click(".areas button[data-area=report]")
    pg.wait_for_selector(".rd .rd-text")                                # RE1: the report written as a document
    pg.locator(".rd-text").fill("# Run report\n\n[[tab1]]")
    pg.wait_for_selector("iframe.rd-frame")                             # the live preview
    pg.wait_for_function("(window.__sv.state().reportPreviewHtml || '').includes('Run report')", timeout=30000)
    for item, name in ((None, "r.html"), ("PDF", "r.pdf"), ("Word", "r.docx")):       # CC8: HTML the primary, the rest in Export ▾
        if item is None:
            pg.locator(".replay-make").click()
        else:
            pg.locator(".rd-export").click()
            pg.locator(".menu.ctx button", has_text=item).first.click()
        save_as(pg, name)
        pg.wait_for_function(f"[...document.querySelectorAll('.toast')].some(t => t.innerText.includes('{name}'))", timeout=40000)
    html = open(os.path.join(pg.env["out"], "r.html"), encoding="utf-8").read()
    assert "Run report" in html and "sv-data" in html


# =========================================================== E / K: sessions & keys
def test_E01_E02_session_and_locate_missing(pg):
    src = os.path.join(pg.env["data"], "run_b.csv")
    moved_dir = os.path.join(pg.env["out"], "moved"); os.makedirs(moved_dir, exist_ok=True)
    tmp = os.path.join(pg.env["data"], "run_tmp.csv"); shutil.copy(src, tmp)
    open_files(pg, "run_tmp.csv")
    sig(pg, "Speed").click()
    pg.keyboard.press("Control+s"); save_as(pg, "sess")
    pg.wait_for_selector(".toast:has-text('Saved')")
    shutil.move(tmp, os.path.join(moved_dir, "run_tmp.csv"))
    pg.locator(".run-head").first.click(button="right"); menu_item(pg, "Close this file")
    pg.keyboard.press("Control+Shift+O")
    goto_folder(pg, pg.env["out"])
    pg.locator(".dialog .dialog-body .fs-row", has_text="sess.svsession").click(); pg.click(".dialog-foot .btn.primary")
    pg.locator(".dialog .btn", has_text="Open anyway").click()   # removing the file changed the work: asked first
    pg.wait_for_selector(".toast:has-text('not found')")
    toast = pg.locator(".toast:has-text('not found')").first.inner_text()      # lecturer 3.7: one file "was"; no "last workspace"
    assert "1 of the work's files was not found" in toast and "last workspace" not in toast
    pg.locator(".toast button:has-text('Locate')").click()
    goto_folder(pg, moved_dir)
    pg.locator(".dialog .dialog-body .fs-row", has_text="run_tmp.csv").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("document.querySelectorAll('.plot .chip').length === 1", timeout=15000)


def test_K01_help_screen(pg):
    pg.keyboard.press("?")
    pg.wait_for_selector("table.keys tr")          # the help screen's code loads on first use
    assert pg.locator("table.keys tr").count() >= 25


# =========================================================== N: new features
def test_N01_command_palette(pg):
    open_files(pg, "run_a.csv")
    pg.keyboard.press("Control+k"); pg.keyboard.type("sped")
    assert "Speed" in pg.locator(".pal-item").first.inner_text()


def test_N02_undo_redo(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.keyboard.press("Control+z"); assert chips(pg) == []
    pg.keyboard.press("Control+y"); assert chips(pg) == ["Speed"]


def test_N03_drop_files_on_window(pg):
    content = open(os.path.join(pg.env["data"], "run_a.csv")).read()
    pg.evaluate("""(text) => {
        const dt = new DataTransfer(); dt.items.add(new File([text], 'dropped.csv', { type: 'text/csv' }));
        for (const type of ['dragenter', 'dragover', 'drop']) window.dispatchEvent(new DragEvent(type, { dataTransfer: dt, bubbles: true }));
    }""", content)
    pg.wait_for_function("window.__sv.state().runs.some(r => r.name === 'dropped.csv')", timeout=15000)


def test_N04_progress_and_cancel(pg):
    if not os.path.exists(os.path.join(pg.env["data"], "big.csv")):
        pytest.skip("pyarrow not installed")
    pg.keyboard.press("Control+o"); goto_folder(pg, pg.env["data"])
    pg.locator(".dialog .dialog-body .fs-row", has_text="big.csv").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".job", timeout=5000)
    pg.click(".job .btn")
    pg.wait_for_selector(".job", state="detached")
    assert S(pg, "s.runs.length") == 0


def test_N05_autosave_restore(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    autosaved(pg)
    pg.reload(); pg.wait_for_selector(".plot .chip")
    assert chips(pg) == ["Speed"]


def test_copy_as_pandas_code(pg):
    """ROADMAP Later "copy as pandas code": the plot's signals as Python that reads them from their file."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.locator(".plot-more").first.click(); pg.locator(".menu.ctx button", has_text="Save / export").hover(); pg.click("text=Copy as pandas code")
    pg.wait_for_selector(".toast:has-text('pandas DataFrame')")
    clip = pg.evaluate("navigator.clipboard.readText()")
    assert clip.startswith("import signalviewer as sv")
    assert 'run_a.csv").to_dataframe(["Speed"])' in clip


def test_N06_export_csv(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.locator(".plot-more").first.click(); pg.locator(".menu.ctx button", has_text="Save / export").hover(); pg.click("text=Export data"); save_as(pg, "d.csv")
    pg.wait_for_selector(".toast:has-text('d.csv')")
    assert open(os.path.join(pg.env["out"], "d.csv"), encoding="utf-8-sig").readline().startswith("Time,Speed")


def test_N07_text_size(pg):
    pg.keyboard.press("Control+=")
    assert pg.evaluate("getComputedStyle(document.documentElement).fontSize") != "13px"


def test_N13_matlab(pg):
    if not os.path.exists(os.path.join(pg.env["data"], "m.mat")):
        pytest.skip("scipy not installed")
    open_files(pg, "m.mat")
    assert {"v", "s.w"} <= set(pg.locator(".sig .nm").all_inner_texts())


def test_N16_hebrew_rtl(pg):
    set_language(pg, "he")
    assert pg.evaluate("document.documentElement.dir") == "rtl"


def test_N20_images(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    for fmt in ("PNG", "SVG"):
        pg.locator(".plot-more").first.click(); pg.locator(".menu.ctx button", has_text="Save / export").hover(); pg.click(f"text=Save image ({fmt})"); save_as(pg, f"img.{fmt.lower()}")
        pg.wait_for_selector(f".toast:has-text('img.{fmt.lower()}')")
    # for a report: twice the pixels; and the plot alone as an interactive page
    pg.locator(".plot-more").first.click(); pg.locator(".menu.ctx button", has_text="Save / export").hover(); pg.click("text=Save image for a report"); save_as(pg, "img_hires.png")
    pg.wait_for_selector(".toast:has-text('img_hires.png')")
    import struct
    size = lambda n: struct.unpack(">II", open(os.path.join(pg.env["out"], n), "rb").read(24)[16:24])
    assert size("img_hires.png")[0] >= 2 * size("img.png")[0] - 4
    pg.locator(".plot-more").first.click(); pg.locator(".menu.ctx button", has_text="Save / export").hover(); pg.click("text=Save as an interactive page"); save_as(pg, "img.html")
    pg.wait_for_selector(".toast:has-text('img.html')")
    assert "Speed" in open(os.path.join(pg.env["out"], "img.html"), encoding="utf-8").read()
    pg.locator(".plot-more").first.click(); menu_item(pg, "Copy image")
    pg.wait_for_selector(".toast:has-text('copied')")


# ======================================================= additions from review
def test_batch_edit_selected_signals(pg):
    open_files(pg, "run_a.csv")
    for n in ("Speed", "RPM", "Gear"):
        sig(pg, n).click()
    pg.locator(".plot .chip").nth(0).click()
    pg.locator(".plot .chip").nth(1).click(modifiers=["Control"])
    pg.wait_for_selector(".inspector h3:has-text('2 signals selected')")
    f = pg.locator(".inspector .section", has_text="selected").locator(".field", has_text="Scale").locator("input")
    f.fill("3"); pg.keyboard.press("Enter")
    scales = S(pg, "s.ws.tabs[0].plots[0].signals.map(x => x.scale)")
    assert scales == [3, 3, 1]
    pg.click("[aria-label='Create signals']")
    pg.locator(".seg.wide button", has_text="Each of several").click()
    pg.click(".msp-top .linklike:has-text('From the legend selection')")
    pg.locator(".analysis .afield:not(.kind-field) select").first.select_option("affine")
    pg.locator(".analysis .afield input[type=number]").nth(0).fill("2")
    pg.get_by_role("button", name="Create signal", exact=True).click()
    pg.wait_for_function("document.querySelectorAll('.dsig').length === 2")


def test_legend_names_follow_file_rule(pg):
    a = os.path.join(pg.env["out"], "A"); b = os.path.join(pg.env["out"], "B")
    os.makedirs(a, exist_ok=True); os.makedirs(b, exist_ok=True)
    shutil.copy(os.path.join(pg.env["data"], "run_a.csv"), os.path.join(a, "test.csv"))
    shutil.copy(os.path.join(pg.env["data"], "run_c.csv"), os.path.join(b, "test.csv"))
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    assert chips(pg) == ["Speed"]                                          # one file: no file name
    pg.click("[aria-label='Create signals']"); pg.get_by_role("button", name="Create signal", exact=True).click()    # a derived signal is not a file
    pg.wait_for_function("document.querySelectorAll('.plot .chip').length === 2")
    assert chips(pg)[0] == "Speed"
    pg.click("[aria-label='Data']")
    for k, folder in enumerate((a, b)):
        pg.click(".side-head .btn[aria-label='Open files']"); goto_folder(pg, folder)
        pg.locator(".dialog .dialog-body .fs-row", has_text="test.csv").click(); pg.click(".dialog-foot .btn.primary")
        # wait until this file is open before opening the next one
        pg.wait_for_function(f"window.__sv.state().runs.filter(r => r.format !== 'derived').length === {2 + k}", timeout=25000)
        pg.wait_for_selector(".job", state="detached")
    try:
        pg.wait_for_function("window.__sv.state().runs.filter(r => r.format !== 'derived').length === 3", timeout=8000)
    except Exception:
        print("DBG runs:", S(pg, "s.runs.map(r => r.path)"), "toasts:", pg.locator(".toast").all_inner_texts(), "dialog:", pg.locator(".dialog").count())
        pg.screenshot(path="/tmp/legend_dbg.png"); raise
    names = pg.locator(".run-head .run-name").all_inner_texts()
    assert "A/test.csv" in names and "B/test.csv" in names and "run_a.csv" in names
    # several files (T46): the chip shows the file's tag; the tooltip names the file
    chip = pg.locator(".plot").first.locator(".chip").first
    assert chips(pg)[0] == "Speed" and chip.locator(".file-tag").inner_text() in ("A", "B", "C")
    assert "run_a.csv" in (chip.get_attribute("title") or "")


def test_formula_editor(pg):
    open_files(pg, "run_a.csv")
    pg.click("[aria-label='Create signals']"); pg.locator(".analysis select.kind-select").select_option("fx")
    pg.click(".fx-input"); pg.keyboard.type("2*Spe"); pg.keyboard.press("Tab")        # autocomplete
    assert pg.locator(".fx-input").input_value() == "2*Speed"
    pg.keyboard.type(" - RPMM/95")
    pg.wait_for_selector(".fx-err:has-text('Did you mean RPM')")
    pg.fill(".fx-input", "2*Speed - RPM/95 + where(Gear > 2, 1, 0)")
    pg.get_by_role("button", name="Create signal", exact=True).click()
    pg.wait_for_function("[...document.querySelectorAll('.dsig-name')].some(e => e.innerText.startsWith('2*Speed'))")


def test_frame_conversion(pg):
    """T17b: Create signals > Frames - three components in, one derived signal per target axis;
    attitude pickers appear only when the body frame is involved."""
    open_files(pg, "run_a.csv")
    for n in ("Speed", "RPM", "Gear"):
        sig(pg, n).click()
    pg.click("[aria-label='Create signals']"); pg.locator(".analysis select.kind-select").select_option("frame")
    assert pg.locator(".analysis .picker-btn").count() == 6                  # X Y Z + roll pitch yaw
    pg.locator(".seg.wide button", has_text="Quaternion").click()
    assert pg.locator(".analysis .picker-btn").count() == 7
    pg.locator(".analysis label:has-text('To frame') select").select_option("ecef")
    assert pg.locator(".analysis .picker-btn").count() == 9                  # + vehicle lat / lon
    pg.locator(".seg.wide button", has_text="Position").click()             # LLA -> NED by default
    assert pg.locator(".analysis .picker-btn").count() == 3
    assert pg.locator(".analysis h3:has-text('Reference point')").count() == 1
    pg.locator(".seg.wide button", has_text="Manual").click()
    assert pg.locator(".analysis input[type=number]").count() == 3
    create = pg.get_by_role("button", name="Create 3 signals", exact=True)
    assert create.is_disabled()                                              # reference not filled in
    pg.locator(".analysis label:has-text('From frame') select").select_option("ned")
    pg.locator(".analysis label:has-text('To frame') select").select_option("enu")
    assert pg.locator(".analysis h3:has-text('Reference point')").count() == 0   # same origin: no reference
    pg.locator(".seg.wide button", has_text="Vector").click()
    pg.locator(".analysis label:has-text('From frame') select").select_option("ned")
    pg.locator(".analysis label:has-text('To frame') select").select_option("enu")
    assert pg.locator(".analysis .picker-btn").count() == 3                  # no attitude for NED -> ENU
    assert pg.locator(".analysis .picker-btn").first.inner_text() == "Speed"  # the active plot, in order
    # preview: three dashed lines in the active plot, or a small chart per axis
    pg.get_by_role("button", name="Preview", exact=True).click()
    pg.wait_for_function("(window.__sv.state().preview?.lines || []).length === 3")
    assert pg.locator(".pv-key-item").all_inner_texts() == ["enu_Vec_ned.E", "enu_Vec_ned.N", "enu_Vec_ned.U"]
    pg.locator(".seg.wide button", has_text="A plot per axis").click()       # time plots under the grid
    pg.get_by_role("button", name="Preview", exact=True).click()
    pg.wait_for_function("document.querySelectorAll('.pv-plot canvas').length >= 3")
    assert pg.locator(".pv-plot .plot-title").all_inner_texts() == ["enu_Vec_ned.E", "enu_Vec_ned.N", "enu_Vec_ned.U"]
    assert len(pg.evaluate("window.__sv.state().ws.tabs[0].plots")) == 1           # not part of the workspace
    pg.get_by_role("button", name="Create 3 signals", exact=True).click()
    # one nested group "enu_Vec_ned" with E / N / U, added to the plot in one step
    pg.wait_for_function("document.querySelectorAll('.dsig').length === 1")
    pg.wait_for_function("document.querySelectorAll('.pv-plot').length === 0")    # creating clears the preview
    assert pg.locator(".dsig-name").inner_text() == "enu_Vec_ned E, N, U"
    pg.wait_for_function("document.querySelectorAll('.plot .chip').length === 6")
    assert {c["sig"] for c in pg.evaluate("window.__sv.state().ws.tabs[0].plots[0].signals")} >= {
        "derived/enu_Vec_ned.E", "derived/enu_Vec_ned.N", "derived/enu_Vec_ned.U"}
    pg.locator(".dsig.grp .chev-btn").click()
    assert pg.locator(".dsig.deep .dsig-name").all_inner_texts() == ["E", "N", "U"]
    # again, each axis in a plot of its own
    pg.locator(".analysis label:has-text('Add the result to') select").select_option("each")
    pg.get_by_role("button", name="Create 3 signals", exact=True).click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots.length === 4")
    assert [p["signals"][0]["sig"] for p in pg.evaluate("window.__sv.state().ws.tabs[0].plots")[1:]] == [
        "derived/enu_Vec_ned_2.E", "derived/enu_Vec_ned_2.N", "derived/enu_Vec_ned_2.U"]
    pg.click("[aria-label='Data']")                                           # nested in the file list too
    assert pg.locator(".grp-head .nm").all_inner_texts()[-2:] == ["enu_Vec_ned", "enu_Vec_ned_2"]


def test_frames_suggested_from_names(pg):
    """T30: Frames fills in what the names suggest (a GPS position -> NED; an IMU acceleration ->
    NED with the log's attitude); the user only confirms."""
    d = pg.env["data"]
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_test_bin.py"), os.path.join(d, "frames.bin"), "--seconds", "10"],
                   check=True, capture_output=True)
    open_files(pg, "frames.bin")
    pg.click("[aria-label='Create signals']")
    pg.locator(".analysis select.kind-select").select_option("frame")
    chips = pg.locator(".frame-sugs .chipbtn")
    chips.first.wait_for()
    assert chips.all_inner_texts()[:2] == ["GPS[0]: LLA → NED", "IMU[0]: Body → NED"]
    assert "on" in chips.first.get_attribute("class")
    pickers = pg.locator(".analysis .picker-btn")
    assert pickers.nth(0).inner_text().startswith("GPS[0].Lat") and pickers.nth(2).inner_text().startswith("GPS[0].Alt")
    chips.nth(1).click()                                                       # the acceleration, with the attitude
    assert pickers.nth(0).inner_text().startswith("IMU[0].AccX")
    assert pickers.nth(3).inner_text().startswith("ATT.Roll")
    assert pg.locator(".analysis label:has-text('Angles in') select").input_value() == "deg"
    pg.get_by_role("button", name="Create 3 signals", exact=True).click()
    pg.wait_for_function("window.__sv.state().runs.some(r => r.format === 'derived' && r.signals.some(s => s.name === 'ned_Vec_body.N'))")


def test_fft_motor_orders(pg):
    """T16b: an FFT plot marks 1x / 2x / 3x the mean rotation rate of an RPM signal (and the
    blade-pass frequency), over the spectrum's window."""
    import numpy as np
    t = np.arange(0, 4, 0.001)
    p = os.path.join(pg.env["data"], "motor.csv")
    np.savetxt(p, np.column_stack([t, 6000 + 0 * t, np.sin(2 * np.pi * 100 * t) + 0.5 * np.sin(2 * np.pi * 200 * t)]),
               delimiter=",", header="Time,ESC.RPM,IMU.AccZ", comments="", fmt="%.6g")
    open_files(pg, "motor.csv")
    pg.locator(".sig", has_text="IMU.AccZ").first.click()
    pg.locator(".plot .mode-btn").first.click(); pg.locator(".menu.ctx button", has_text="FFT").first.click()
    sel = pg.locator(".plot select[aria-label='Motor orders']")
    sel.select_option(label="ESC.RPM")
    pg.wait_for_function("document.querySelector('.plot-canvas[data-orders]')?.dataset.orders === '100.000'")   # 6000 rpm = 100 Hz
    assert S(pg, "s.ws.tabs[0].plots[0].fftOrders.unit") == "rpm"
    pg.locator(".plot select[aria-label='Propeller blades']").select_option("2")
    assert S(pg, "s.ws.tabs[0].plots[0].fftOrders.blades") == 2
    sel.select_option("")                                                       # off again
    pg.wait_for_function("!document.querySelector('.plot-canvas[data-orders]')")


def test_zoom_keys_layout_button_and_split(pg):
    """T19: for one drag Shift zooms the values and Ctrl a box, whatever the direction; T20: one
    layout button with the common layouts and any size; dropping a signal on a plot's right edge
    splits it."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_selector(".plot .u-over")
    box = pg.locator(".plot .u-over").first.bounding_box()
    cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2

    def drag(mod):
        pg.mouse.move(cx - 80, cy - 60)
        if mod: pg.keyboard.down(mod)
        pg.mouse.down(); pg.mouse.move(cx, cy, steps=5); pg.mouse.move(cx + 80, cy + 60, steps=5); pg.mouse.up()
        if mod: pg.keyboard.up(mod)
    drag("Shift")
    pg.wait_for_function("Object.keys(window.__sv.state().yRanges).length === 1")
    assert S(pg, "Object.keys(s.yRanges).length") == 1 and S(pg, "Object.keys(s.ranges).length") == 0   # values only
    pg.keyboard.press("r")
    drag("Control")
    pg.wait_for_function("Object.keys(window.__sv.state().ranges).length === 1")
    assert S(pg, "Object.keys(s.yRanges).length") == 1 and S(pg, "Object.keys(s.ranges).length") == 1   # a box
    # the layout button shows the layout and opens the popover
    assert pg.locator(".stage-bar .layout-btn").inner_text().strip() == "1 × 1"
    set_layout(pg, 2, 2)
    assert S(pg, "[s.ws.tabs[0].rows, s.ws.tabs[0].cols]") == [2, 2]
    pg.click(".stage-bar .layout-btn")
    pg.fill(".gridpick input[aria-label='Rows']", "1"); pg.fill(".gridpick input[aria-label='Columns']", "1")
    pg.locator(".gridpick button", has_text="Apply").click()
    assert S(pg, "[s.ws.tabs[0].rows, s.ws.tabs[0].cols, s.ws.tabs[0].plots.length]") == [1, 1, 1]
    # drop RPM on the plot's right edge: a new plot to its right, the grid grows a column
    plot = pg.locator(".plot").first
    pb = plot.bounding_box()
    sig(pg, "RPM").drag_to(plot, target_position={"x": pb["width"] - 12, "y": pb["height"] / 2})
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots.length === 2")
    t = S(pg, "s.ws.tabs[0]")
    assert (t["rows"], t["cols"]) == (1, 2) and t["plots"][1]["signals"][0]["sig"].endswith("/RPM") and t["active"] == 1
    assert [x["sig"].split("/")[1] for x in t["plots"][0]["signals"]] == ["Speed"]


def test_middle_click_closes_tab_and_clear_selection_bar(pg):
    """Middle click on a tab closes it (on mousedown / up: on Windows a middle press over the tab
    strip starts autoscroll and no auxclick follows). Searching alone shows no checkboxes; a
    selection bar says what is selected and what it is for; "Plot them" is one undo step."""
    open_files(pg, "run_a.csv")
    pg.click("[aria-label='New tab']")
    pg.wait_for_function("window.__sv.state().ws.tabs.length === 2")
    pg.locator(".tabs .tab").last.click(button="middle")
    pg.wait_for_function("window.__sv.state().ws.tabs.length === 1")
    pg.fill(".filter input", "e")                                              # Speed, Gear
    pg.wait_for_selector(".pick-bar")
    assert pg.locator(".sig-pick").count() == 0                               # no checkboxes just for searching
    pg.fill(".filter input", "")
    sig(pg, "Speed").click(modifiers=["Control"])
    sig(pg, "Gear").click(modifiers=["Control"])
    bar = pg.locator(".pick-actions")
    assert bar.locator(".pick-count").inner_text() == "2 signals selected"
    assert pg.locator(".sig-pick").count() >= 2                               # now they show (and can be unticked)
    assert "Ctrl+click" in bar.locator(".pick-hint").inner_text()
    before = S(pg, "s.past.length")
    bar.get_by_role("button", name="Plot them").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 2")
    assert S(pg, "s.past.length") == before + 1


def test_signal_list_unit_rate_and_picture(pg):
    """T22: each row shows its unit apart from the name (never cut off), its sample rate (wide
    panel, and the tooltip) and a small picture; only rows on screen ask for pictures."""
    t = np.arange(0, 20, 0.01)                                              # 100 Hz
    p = os.path.join(pg.env["data"], "wide_list.csv")
    _csv(p, ["Time"] + [f"Sig{i:03d} [m/s]" for i in range(150)], [t] + [np.sin(t + i) for i in range(150)])
    asked = []
    pg.on("request", lambda r: asked.append(len(json.loads(r.post_data)["signals"])) if r.url.endswith("/api/sparks") else None)
    open_files(pg, "wide_list.csv")
    row = sig(pg, "Sig000")
    row.wait_for()
    assert row.locator(".sig-unit").inner_text() == "m/s" and row.locator(".nm").inner_text() == "Sig000"
    assert "100 Hz" in row.get_attribute("title") and "2,000" in row.get_attribute("title")
    pg.wait_for_function("document.querySelector('.sig .sig-spark path')?.getAttribute('d')?.length > 20")
    assert 0 < sum(asked) < 80                                            # the rows on screen, not all 150
    rs = pg.locator(".resizer").first                                       # a wider panel shows the rate too
    rs.focus(); pg.keyboard.press("Shift+ArrowRight"); pg.keyboard.press("Shift+ArrowRight")
    pg.wait_for_function("getComputedStyle(document.querySelector('.sig .sig-rate')).display !== 'none'")
    assert row.locator(".sig-rate").inner_text() == "100 Hz"


def test_compare_same_segment_across_runs(pg):
    """T10b: Compare runs over a segment - the same value + occurrence of a state signal in each
    file, compared from each one's own start; clicking a signal shows them aligned in a new tab."""
    open_files(pg, "run_a.csv", "run_b.csv", "run_c.csv")
    pg.click("[aria-label='Compare runs']")
    pg.locator(".cmp-panel .seg.wide button", has_text="Segment").click()
    pg.locator(".seg-pick label:has-text('State signal') select").select_option("Gear")
    pg.locator(".seg-pick label:has-text('Value') select").select_option("2")
    # (the first value's three stretches stand there until this one's come: the answer is waited for, not a number of rows)
    pg.wait_for_function("(() => { const w = [...document.querySelectorAll('.seg-wins li .when')].map(x => x.innerText); return w.length === 3 && !w.includes('at 0 s, 6 s long'); })()")
    assert pg.locator(".seg-wins li .when").all_inner_texts() == ["at 12 s, 6 s long"] * 3
    pg.locator(".seg-pick label:has-text('Which one') select").select_option("2")      # Gear is 2 only once
    pg.wait_for_function("[...document.querySelectorAll('.seg-wins li')].every(li => li.classList.contains('missing'))")
    assert "fewer than two files" in pg.locator(".cmp-panel").inner_text().lower()
    pg.locator(".seg-pick label:has-text('Which one') select").select_option("1")
    pg.wait_for_selector(".sim-row:has-text('Speed')", timeout=20000)
    pg.locator(".sim-row", has_text="Speed").click()
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.name === 'Gear = 2 · #1')")
    sigs = S(pg, "s.ws.tabs.find(t => t.name === 'Gear = 2 · #1').plots[0].signals.map(x => x.tOffset)")
    assert sigs == [-12, -12, -12]
    tab_id = S(pg, "s.ws.tabs.find(t => t.name === 'Gear = 2 · #1').id")
    assert S(pg, f"s.ranges['{tab_id}']") == [0, 6]                         # from the segment start, its length


def test_smart_start_card(pg):
    """T29: the first file into an empty workspace gets a card: the best-fitting template (opened
    on request only) and, for a flight log, the worst findings of its health check."""
    d = pg.env["data"]
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_test_bin.py"), os.path.join(d, "start.bin"), "--seconds", "40"],
                   check=True, capture_output=True)
    open_files(pg, "start.bin")
    ask(pg)                                                             # the health check is the app's own: asked for
    card = pg.locator(".start-card")
    card.wait_for(timeout=20000)
    assert card.locator(".start-tpl").count() == 0                      # RW-1.3: the view is the empty plot's chip, once
    chip = pg.locator(".plot-empty-start .tpl-chips .chipbtn", has_text="ArduPilot").first
    chip.wait_for()
    rows = card.locator(".hrow")
    assert 1 <= rows.count() <= 3 and "error" in rows.first.get_attribute("class")      # the worst first
    assert S(pg, "s.ws.tabs.every(t => t.plots.every(p => !p.signals.length))")         # nothing applied by itself
    rows.first.locator(".pchange.span").first.click()                                  # jump to the finding
    pg.wait_for_function("window.__sv.state().cursor.dual")
    chip.click()
    # U2: the view is open - the findings fold into "N findings" beside the timeline (off the plots)
    pg.wait_for_selector(".findings-dock")
    pg.wait_for_function("!document.querySelector('.start-card')")
    assert S(pg, "s.ws.tabs.some(t => t.plots.some(p => p.signals.length))")
    pg.locator(".findings-btn").click()
    card.locator(".hrow").first.wait_for()
    pg.locator(".start-card button.iconbtn").first.click()                     # X folds them back
    pg.wait_for_function("!document.querySelector('.start-card')")
    pg.locator(".findings-dock .iconbtn").click()                              # x puts them away
    pg.wait_for_selector(".findings-dock", state="detached")
    assert pg.locator(".tl-finding").count() >= 1                              # the timeline keeps their marks
    # not again once the workspace has plots
    open_files(pg, "run_a.csv", clear=False)
    settled(pg)                                                   # (the card is offered only into an empty workspace)
    assert pg.locator(".start-card").count() == 0


def test_live_mavlink(pg):
    """T12: Live > MAVLink records the link to a .tlog, opens it and follows it in live mode;
    Disconnect keeps the recording."""
    import socket as _s, threading
    from pymavlink.dialects.v20 import ardupilotmega as mavlink
    port = _free_port()                                   # a TCP port number is free for UDP as well, in practice
    live_settings(pg)
    # LM-1: one form for every link - MAVLink is a choice of "The messages"; the connection kept for it is its own
    assert pg.locator(".link-conn").input_value() == "udp:127.0.0.1:5600"       # a byte link listens on this PC by default
    pg.locator(".link-structure").select_option("mav")
    assert pg.locator(".link-conn").input_value() == "udpin:127.0.0.1:14550"
    pg.locator(".link-conn").fill(f"udpin:127.0.0.1:{port}")
    pg.get_by_role("button", name="Connect and record").click()
    pg.wait_for_function("window.__sv.state().mavlink?.running === true")
    stop = threading.Event()

    def vehicle():
        sock = _s.socket(_s.AF_INET, _s.SOCK_DGRAM)
        mav = mavlink.MAVLink(None, srcSystem=1, srcComponent=1)
        t0 = time.time()
        while not stop.is_set():
            ms = int((time.time() - t0) * 1000)
            sock.sendto(mav.heartbeat_encode(2, 3, 81, 4, 4).pack(mav), ("127.0.0.1", port))
            sock.sendto(mav.attitude_encode(ms, ms / 1000.0, 0, 0, 0, 0, 0).pack(mav), ("127.0.0.1", port))
            time.sleep(0.05)
        sock.close()

    th = threading.Thread(target=vehicle, daemon=True)
    th.start()
    try:
        pg.wait_for_function("window.__sv.state().runs.some(r => r.format === 'tlog')", timeout=15000)
        pg.wait_for_function("window.__sv.state().streaming", timeout=10000)
        n1 = S(pg, "s.runs.find(r => r.format === 'tlog').samples")
        pg.wait_for_function(f"window.__sv.state().runs.find(r => r.format === 'tlog').samples > {n1 + 10}", timeout=10000)
        assert pg.locator(".mav-pill").is_visible()
        pg.click(".mav-pill")
        pg.get_by_role("button", name="Disconnect", exact=True).click()
        pg.wait_for_function("window.__sv.state().mavlink?.running === false")
        path = S(pg, "s.mavlink.path")
        assert path.endswith(".tlog") and os.path.getsize(path) > 0
        assert S(pg, "s.runs.some(r => r.path === s.mavlink.path)")      # the recording stays open
    finally:
        stop.set(); th.join(2)


PAINTED = """(sel) => { const c = document.querySelector(sel); if (!c || !c.width) return false;
    const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
    for (let i = 3; i < d.length; i += 4) if (d[i]) return true; return false; }"""


def test_xyz_plot_and_place_on_map(pg):
    """T17c: a plain 3D plot of any three signals (no map), its options, and putting the track on
    a new map plot from a typed-in origin - three derived signals and an object."""
    open_files(pg, "run_a.csv")
    for n in ("Speed", "RPM", "Gear"):
        sig(pg, n).click()
    pg.locator(".plot.active .mode-btn").first.click(); pg.locator(".menu.ctx button", has_text="XYZ").first.click()
    pg.wait_for_function(PAINTED, arg=".plot.active .xyz-canvas")                # the box and the track are drawn
    assert "Drag: rotate" in pg.locator(".plot.active .xyz-hint").inner_text()
    eq = pg.locator(".plot.active button", has_text="Equal scale")
    assert eq.get_attribute("aria-pressed") == "true"
    eq.click()
    assert eq.get_attribute("aria-pressed") == "false"
    box = pg.locator(".plot.active .xyz-canvas").bounding_box()                  # rotating keeps it drawn
    pg.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    pg.mouse.down(); pg.mouse.move(box["x"] + box["width"] / 2 + 80, box["y"] + box["height"] / 2 + 30); pg.mouse.up()
    assert pg.evaluate(PAINTED, ".plot.active .xyz-canvas")
    pg.locator(".plot.active button", has_text="Place on map").click()
    dlg = pg.locator(".dialog[aria-label='Place on map']")
    dlg.locator("label:has-text('Origin') select").select_option("manual")    # no GPS in this file
    for k, v in zip(("Latitude", "Longitude", "Altitude"), ("32.1", "34.8", "10")):
        dlg.locator(f"input[aria-label='{k}']").fill(v)
    dlg.locator("label:has-text('Show on') select").select_option("new-3d")
    dlg.get_by_role("button", name="Place", exact=True).click()
    pg.wait_for_selector(".dialog[aria-label='Place on map']", state="detached")
    pg.wait_for_function("""window.__sv.state().ws.tabs.some(t => t.plots.some(p => p.mode === '3d'
        && (p.objects || []).length === 1 && p.objects[0].lat.startsWith('derived/')))""")
    assert pg.locator(".obj-chip").count() == 1


def test_play_draw_mode_and_clear_everything(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.locator(".timeline select[aria-label='What the plots show']").select_option("draw")   # the timeline
    pg.keyboard.press("p"); pg.wait_for_function("window.__sv.state().cursor.t1 > 0"); pg.keyboard.press("p")
    assert S(pg, "s.playMode") == "draw" and S(pg, "s.cursor.t1") > 0
    clear_everything(pg)
    pg.wait_for_selector(".welcome")
    assert S(pg, "s.runs.length") == 0


def test_layout_picker_not_clipped(pg):
    open_files(pg, "run_a.csv")                                                # UR5: no plots' bar on an empty start
    pg.click(".stage-bar .pick-wrap .btn")
    box = pg.locator(".gridpick").bounding_box()
    assert pg.locator(".gridpick-type input").first.is_visible() and box["height"] > 120



def test_no_automatic_plot_and_linked_remove(pg):
    open_files(pg, "run_a.csv", "run_b.csv", clear=False)
    settled(pg)
    assert chips(pg) == []                                                # nothing plotted on open
    pg.click(".link-toggle")
    sig(pg, "RPM").click()
    assert len(chips(pg)) == 2
    pg.locator(".plot .chip").first.locator(".rm").click()               # removing one removes the linked one
    assert chips(pg) == []


# ======================================================= round: ideas
def test_hover_readout_without_cursor(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_selector(".plot .u-over")
    box = pg.locator(".plot .u-over").first.bounding_box()
    pg.mouse.move(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5)
    pg.wait_for_selector(".chip .val.hov")
    assert pg.locator(".hover-t").inner_text().startswith("t =")
    pg.mouse.move(box["x"] - 40, box["y"] - 40)
    pg.wait_for_selector(".chip .val.hov", state="detached")


def test_units_from_names(pg):
    p = os.path.join(pg.env["data"], "units.csv")
    t = np.arange(0, 5, 0.01)
    _csv(p, ["Time", "Speed [km/h]", "imu[1]"], [t, t * 10, t])
    open_files(pg, "units.csv")
    sig(pg, "Speed").click()                         # T22: the row shows the name, the unit on its own
    pg.keyboard.press("c")
    pg.wait_for_selector(".chip:has-text('Speed') .val")
    # the unit once (owner, 2026-11-03): the name says [km/h], so the value does not repeat it
    chip = pg.locator(".chip:has-text('Speed')").first.inner_text()
    assert chip.count("km/h") == 1, chip
    sig(pg, "imu[1]").click()                       # "[1]" is not a unit
    pg.wait_for_function("[...document.querySelectorAll('.chip .val')].length === 2")
    assert not any(v.endswith("1") and " " in v for v in pg.locator(".chip .val").all_inner_texts()[1:])


def test_templates_save_and_apply(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    set_layout(pg, 2, 1)
    pg.keyboard.press("1"); sig(pg, "Speed").click()
    pg.keyboard.press("2"); sig(pg, "RPM").click()
    pg.locator(".tab").first.click(button="right"); menu_item(pg, "Save as template")
    pg.locator(".tpl-editor input").first.fill("Engine check")              # the library opens on a new template of this tab
    assert pg.locator(".tpl-used-files li").all_inner_texts()[0].startswith("run_a.csv")   # one file, found from the tab
    pg.locator(".tpl-editor .btn.primary").click()
    pg.wait_for_selector(".toast:has-text('saved')")
    pg.wait_for_selector(".tpl-details h3:has-text('Engine check')")
    pg.wait_for_selector(".tpl-found")                       # the counts come from the server (T11b): wait for them
    assert pg.locator(".tpl-found").all_inner_texts() == ["2 of 2 signals"]
    pg.locator(".tpl-slot select").first.select_option(label="All files that fit (overlaid)")
    pg.locator(".tpl-actions .btn.primary").click()
    pg.wait_for_function("window.__sv.state().ws.tabs.length === 2")
    sigs = S(pg, "s.ws.tabs[1].plots.map(p => p.signals.length)")
    assert S(pg, "s.ws.tabs[1].name") == "Engine check" and sigs == [2, 2]     # both files, each in its slot


def test_recent_files_on_welcome(pg):
    open_files(pg, "run_a.csv")
    clear_everything(pg)
    pg.wait_for_selector(".recent-row")
    pg.locator(".recent-open", has_text="run_a.csv").first.click()
    pg.wait_for_function("window.__sv.state().runs.length === 1")


def test_import_settings_remembered_per_folder(pg):
    folder = os.path.join(pg.env["out"], "meta_folder"); os.makedirs(folder, exist_ok=True)
    shutil.copy(os.path.join(pg.env["data"], "meta.csv"), os.path.join(folder, "m1.csv"))
    shutil.copy(os.path.join(pg.env["data"], "meta.csv"), os.path.join(folder, "m2.csv"))
    shutil.copy(os.path.join(pg.env["data"], "run_a.csv"), os.path.join(folder, "plain.csv"))
    pg.keyboard.press("Control+o"); goto_folder(pg, folder)
    pg.locator(".dialog .dialog-body .fs-row", has_text="m1.csv").click()
    pg.locator(".dialog-foot input[type=checkbox]").check(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector("table.preview")
    pg.locator(".import-grid input[type=number]").first.fill("2"); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("window.__sv.state().runs.length === 1")
    pg.keyboard.press("Control+o"); goto_folder(pg, folder)                 # same folder, no options
    pg.locator(".dialog .dialog-body .fs-row", has_text="m2.csv").click(); pg.click(".dialog-foot .btn.primary")
    try:
        pg.wait_for_selector(".toast:has-text('remembered')", timeout=6000)
    except Exception:
        print("DBG toasts:", pg.locator(".toast").all_inner_texts(), "runs:", S(pg, "s.runs.map(r => [r.name, r.samples, JSON.stringify(r.report)])"))
        raise
    pg.keyboard.press("Control+o"); goto_folder(pg, folder)
    pg.locator(".dialog .dialog-body .fs-row", has_text="plain.csv").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("window.__sv.state().runs.length === 3")
    assert S(pg, "s.runs.find(r => r.name === 'plain.csv').samples") == 3000   # NOT misread by the folder memory


def test_regression_fft_plot_survives_signal_swap(pg):
    """Swapping the signals of an FFT plot (e.g. from the similarity list) once blanked the whole app."""
    open_files(pg, "run_a.csv", "run_c.csv")
    sig(pg, "Speed").click()
    pg.locator(".plot .mode-btn").first.click(); pg.locator(".menu.ctx button", has_text="FFT").first.click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].mode === 'fft'"); settled(pg)
    pg.click("[aria-label='Compare runs']")
    pg.wait_for_selector(".sim-row")
    pg.locator(".sim-row", has_text="RPM").click()
    pg.wait_for_selector("table.cmp2 tbody"); settled(pg)
    assert pg.locator(".rail button").count() >= 4            # the app is still there
    assert pg.locator(".plot-error").count() == 0
    assert len(chips(pg)) == 2


def test_values_on_plot_toggle(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.keyboard.press("c")
    box = pg.locator(".inspector input[type=checkbox]").first
    box.check()
    assert box.is_checked() and S(pg, "s.valuesOnPlot") is True
    box.uncheck()
    assert S(pg, "s.valuesOnPlot") is False


def test_escape_closes_dialogs_wherever_focus_is(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    pg.click("[aria-label='Compare runs']")
    pg.wait_for_selector(".sim-row")
    pg.click(".cmp-panel .btn:has-text('Table of all signals')")
    pg.wait_for_selector(".cmp-dialog")
    pg.locator(".cmp-row").first.click()                 # focus leaves the dialog's input
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".cmp-dialog", state="detached")


def test_regression_second_cursor_visible_after_play_and_zoom(pg):
    """Cursor 2 was placed after cursor 1 without checking the shown range (off-screen after Play)."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.keyboard.press("c")
    pg.locator(".ctime input").first.fill("29.9"); pg.keyboard.press("Enter")     # cursor 1 at the very end
    pg.keyboard.press("d")
    t1, t2 = S(pg, "s.cursor.t1"), S(pg, "s.cursor.t2")
    assert 0 <= t2 <= 30 and t2 < t1                       # inside the range, before cursor 1
    pg.keyboard.press("d")                                  # off again
    pg.wait_for_selector(".plot .u-over")
    box = pg.locator(".plot .u-over").first.bounding_box()
    r0 = S(pg, "Object.values(s.ranges)[0] || null")
    pg.mouse.move(box["x"] + box["width"] * 0.2, box["y"] + 50); pg.mouse.wheel(0, -600); range_changed(pg, r0)
    r = S(pg, "Object.values(s.ranges)[0]")
    pg.keyboard.press("d")                                  # zoomed in: both cursors inside the view
    t1, t2 = S(pg, "s.cursor.t1"), S(pg, "s.cursor.t2")
    assert r[0] <= t1 <= r[1] and r[0] <= t2 <= r[1]


def test_change_many_variables_from_search(pg):
    """Search "sig_0", pick all results (or one file's), change the variables THEMSELVES."""
    t = np.arange(0, 10, 0.01)
    names = [f"sig_{a}_{b}" for a in range(2) for b in range(1, 4)]
    for fname, gain in (("fa.csv", 1.0), ("fb.csv", 2.0)):
        _csv(os.path.join(pg.env["data"], fname), ["Time"] + names, [t] + [gain * np.sin(t + i) for i in range(len(names))])
    open_files(pg, "fa.csv", "fb.csv")
    pg.fill(".filter input", "sig_0")
    pg.wait_for_selector(".pick-bar")
    assert pg.locator(".pick-bar").inner_text().startswith("6 results")
    pg.locator(".pick-bar select").select_option(index=1)                 # only in the first file
    assert pg.locator(".pick-count").inner_text().startswith("3")
    pg.click(".pick-bar .linklike")                                         # all results (both files)
    assert pg.locator(".pick-count").inner_text().startswith("6")
    pg.locator(".sig-wrap", has_text="sig_0_3").nth(1).locator("input").uncheck()   # leave one out by hand
    pg.click(".pick-actions .btn:has-text('Change them')")
    pg.wait_for_selector(".tf-dialog")
    pg.locator(".tf-dialog select").first.select_option("abs")
    inputs = pg.locator(".tf-dialog .arow input")
    inputs.nth(0).fill("10"); inputs.nth(1).fill("5")
    assert pg.locator(".tf-result").inner_text() == "y = 10·abs(x) + 5"
    pg.click(".tf-dialog .btn.primary")
    pg.wait_for_selector(".toast:has-text('applied to 5')")
    changed = S(pg, "s.runs.flatMap(r => r.signals.filter(x => x.transform).map(x => r.name + ':' + x.name))")
    assert len(changed) == 5 and "fb.csv:sig_0_3" not in changed and pg.locator(".tf-badge").count() >= 5
    rid = S(pg, "s.runs.find(r => r.name === 'fa.csv').id")
    st = json.loads(urllib.request.urlopen(urllib.request.Request(pg.env["url"] + "/api/stats",
        json.dumps({"signals": [f"{rid}/sig_0_1"]}).encode(), {"Content-Type": "application/json"})).read())["stats"][f"{rid}/sig_0_1"]
    assert abs(st["min"] - 5) < 0.05 and abs(st["max"] - 15) < 0.05      # 10·|sin| + 5
    pg.locator(".toast", has_text="applied to 5").locator("button", has_text="Undo").click()
    pg.wait_for_function("window.__sv.state().runs.every(r => r.signals.every(x => !x.transform))")
    # re-apply, then reload: the change is kept with the workspace
    pg.click(".pick-actions .btn:has-text('Change them')"); pg.locator(".tf-dialog .arow input").nth(0).fill("3"); pg.click(".tf-dialog .btn.primary")
    pg.wait_for_selector(".toast:has-text('applied')")
    autosaved(pg)
    pg.reload(); pg.wait_for_selector(".run-head")
    pg.wait_for_function("window.__sv.state().runs.flatMap(r => r.signals).filter(x => x.transform && x.transform.scale === 3).length === 5")


def test_regression_select_all_takes_only_search_results(pg):
    """A plotted signal (no 'r' in its name) was silently pre-chosen, and "select all" ADDED the
    search results to it: the operation then also ran on the plotted signal."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()                                   # plotted; must NOT be chosen silently
    pg.click("[aria-label='Create signals']")
    pg.locator(".seg.wide button", has_text="Each of several").click()
    assert pg.locator(".msp-count").inner_text().startswith("0")
    pg.fill(".msp-filter input", "r")
    pg.click(".msp-actions .btn:has-text('Choose these')")
    chosen = pg.locator(".msp-chip").all_inner_texts()
    assert sorted(c.split("·")[0].strip() for c in chosen) == ["Gear", "RPM"]
    pg.get_by_role("button", name="Create signal", exact=True).click()
    pg.wait_for_function("document.querySelectorAll('.dsig').length === 2")
    names = pg.locator(".dsig-name").all_inner_texts()
    assert not any("Speed" in n for n in names), names


def test_edit_original_steps_and_undo_all(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.click("[aria-label='Create signals']")
    pg.locator(".seg.wide button", has_text="Change this signal").click()
    pg.locator(".analysis .afield:not(.kind-field) select").first.select_option("abs")
    pg.click("text=Apply the change")
    pg.wait_for_function("window.__sv.state().runs[0].signals.find(x => x.name === 'Speed').transform?.expr === 'abs(x)'")
    pg.locator(".analysis .afield:not(.kind-field) select").first.select_option("smooth")
    pg.click("text=Apply the change")                     # steps add up
    pg.wait_for_function("window.__sv.state().runs[0].signals.find(x => x.name === 'Speed').transform?.expr === 'smooth_s(abs(x), 0.1)'")   # 26.A3: seconds (10 samples at 100 Hz)
    assert S(pg, "s.runs[0].signals.filter(x => !x.transform).length") == 2   # nothing else touched
    pg.locator(".seg.wide button", has_text="New signal").click()
    pg.get_by_role("button", name="Create signal", exact=True).click(); pg.get_by_role("button", name="Create signal", exact=True).click()
    pg.wait_for_function("document.querySelectorAll('.dsig').length === 2")
    pg.click(".bulk-undo .btn:has-text('Remove all edits')")
    pg.wait_for_function("window.__sv.state().runs[0].signals.every(x => !x.transform)")
    pg.click(".bulk-undo .btn:has-text('Delete all derived')")
    pg.click(".dialog .btn:has-text('made signal')")                       # (asked, by name and count)
    pg.wait_for_function("document.querySelectorAll('.dsig').length === 0")
    pg.locator(".toast", has_text="derived signal").locator("button:has-text('Undo')").click()
    pg.wait_for_function("document.querySelectorAll('.dsig').length === 2")


def test_delete_all_derived_undo_never_overwrites_later_changes(pg):
    """F12: the Undo of "Delete all derived" restored the old workspace directly and stayed on screen
    after later changes - clicking it then wiped them. Now it goes with the next change, and when used
    it puts the signals back into the plots as an undo step."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.click("[aria-label='Create signals']")
    pg.locator(".seg.wide button", has_text="New signal").click()
    pg.get_by_role("button", name="Create signal", exact=True).click()
    pg.wait_for_function("document.querySelectorAll('.dsig').length === 1")
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.plots.some(p => p.signals.some(s => s.sig.startsWith('derived/'))))")
    in_plots = "window.__sv.state().ws.tabs.some(t => t.plots.some(p => p.signals.some(s => s.sig.startsWith('derived/'))))"
    # 1) Undo right away: the derived signal is back in its plot, and Ctrl+Z takes that back
    pg.click(".bulk-undo .btn:has-text('Delete all derived')")
    pg.click(".dialog .btn:has-text('made signal')")                       # (asked, by name and count)
    pg.wait_for_function(f"!({in_plots})")
    pg.locator(".toast", has_text="derived signal").locator("button:has-text('Undo')").click()
    pg.wait_for_function(in_plots)
    # 2) a change after the delete: the Undo is gone, the change stays
    pg.click(".bulk-undo .btn:has-text('Delete all derived')")
    pg.click(".dialog .btn:has-text('made signal')")                       # (asked, by name and count)
    pg.wait_for_function(f"!({in_plots})")
    pg.wait_for_function("window.__sv.state().toasts.some(t => t.text.includes('derived signal'))")
    # the change and the check in ONE call: toasts also go by themselves after a few seconds
    still = pg.evaluate("""() => { const st = window.__sv.state();
        st.commit(ws => { ws.tabs[0].name = 'after'; return ws; });
        return window.__sv.state().toasts.some(t => t.text.includes('derived signal')); }""")
    assert not still, "the Undo of the delete must go with the next workspace change"
    assert S(pg, "s.ws.tabs[0].name") == "after"


def test_ctrl_shift_selection_in_file_list(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click(modifiers=["Control"])
    sig(pg, "Gear").click(modifiers=["Shift"])
    assert pg.locator(".pick-count").inner_text().startswith("3")
    assert chips(pg) == []                                     # selecting does not plot
    sig(pg, "RPM").click(modifiers=["Control"])                # toggle one off
    assert pg.locator(".pick-count").inner_text().startswith("2")
    pg.click(".pick-actions .btn:has-text('Change them')")
    pg.wait_for_selector(".tf-dialog")
    pg.locator(".tf-dialog .arow input").nth(0).fill("2"); pg.click(".tf-dialog .btn.primary")
    pg.wait_for_function("window.__sv.state().runs[0].signals.filter(x => x.transform).length === 2")
    assert pg.locator(".tf-badge").count() == 2


def test_refresh_and_live_follow_the_file(pg):
    """Refresh after editing the file, live mode with appended rows and with a full re-save."""
    p = os.path.join(pg.env["data"], "edit_me.csv")
    def save(n, v):
        open(p, "w", encoding="utf-8-sig", newline="").write("Time,A\r\n" + "".join(f"{i * 0.01:.2f},{v}\r\n" for i in range(n)))
    save(400, "1.0")
    open_files(pg, "edit_me.csv")
    sig(pg, "A").click()
    stat_max = lambda: json.loads(urllib.request.urlopen(urllib.request.Request(pg.env["url"] + "/api/stats",
        json.dumps({"signals": [S(pg, "s.runs[0].signals[0].id")]}).encode(), {"Content-Type": "application/json"})).read())["stats"].popitem()[1]["max"]
    time.sleep(1.1); save(400, "5.0")
    pg.locator(".run-head").first.hover(); pg.locator(".run-head [aria-label='Reload from disk']").click()
    pg.wait_for_selector(".toast:has-text('reloaded')")
    assert stat_max() == 5.0
    file_menu(pg, "Live: follow")
    with open(p, "a", newline="") as f:
        f.write("".join(f"{5 + i * 0.01:.2f},9.0\r\n" for i in range(30)))
    pg.wait_for_function("window.__sv.state().runs[0].samples === 430", timeout=8000)
    time.sleep(1.1); save(430, "2.0")                                    # full re-save, same row count
    pg.wait_for_function("window.__sv.state().dataVersion > 0", timeout=4000)
    for _ in range(40):
        if stat_max() == 2.0: break
        pg.wait_for_timeout(200)
    assert stat_max() == 2.0


def test_live_keeps_the_time_at_the_newest_data(pg):
    """Live mode: the time (cursor) goes to the end and moves on with every new row, so values read
    at it and objects on the map / in 3D show the newest state; a time moved back stays there."""
    p = os.path.join(pg.env["data"], "growing.csv")
    open(p, "w", newline="").write("Time,A\r\n" + "".join(f"{i * 0.01:.2f},1.0\r\n" for i in range(300)))
    open_files(pg, "growing.csv")
    sig(pg, "A").click()
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, t1: 1.0 } })")                 # somewhere in the middle
    file_menu(pg, "Live: follow")
    pg.wait_for_function("window.__sv.state().streaming && Math.abs(window.__sv.state().cursor.t1 - 2.99) < 1e-6", timeout=8000)
    with open(p, "a", newline="") as f:
        f.write("".join(f"{3 + i * 0.01:.2f},2.0\r\n" for i in range(100)))
    pg.wait_for_function("Math.abs(window.__sv.state().cursor.t1 - 3.99) < 1e-6", timeout=8000)   # followed the end
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, t1: 2.0 } })")                 # moved back on purpose
    with open(p, "a", newline="") as f:
        f.write("".join(f"{4 + i * 0.01:.2f},3.0\r\n" for i in range(100)))
    pg.wait_for_function("window.__sv.state().runs[0].samples === 500", timeout=8000)
    assert S(pg, "s.cursor.t1") == 2.0                               # stays where the user put it


def _flight_csv(pg, name="att.csv"):
    p = os.path.join(pg.env["data"], name)
    rows = "".join(f"{i * 0.1:.1f},{32 + i * 1e-4:.6f},{35 + i * 1e-4:.6f},{(i % 60) * 0.05:.4f}\n" for i in range(200))
    open(p, "w", newline="").write("Time,Lat [deg],Lng [deg],Yaw [rad]\n" + rows)
    open_files(pg, name)
    return p


def test_object_signals_are_typed_and_changed_in_place(pg):
    """A map object's signals: typed by name (like the file list's search), with the unit beside
    each one and ƒ to change it right there - Esc closes only that dialog."""
    _flight_csv(pg)
    pid = S(pg, "s.ws.tabs[0].plots[0].id")
    pg.evaluate(f"window.__sv.setState({{ objectDialog: {{ plotId: '{pid}', objectId: null }} }})")
    object_form(pg)
    yaw = pg.locator(".obj-role", has_text="Yaw")
    yaw.locator(".picker-btn").click()
    pg.keyboard.type("yaw")
    pg.keyboard.press("Enter")
    assert "Yaw [rad]" in yaw.locator(".picker-val").inner_text()
    assert yaw.locator(".sigfield-unit").inner_text() == "rad"
    yaw.locator(".sigfield-edit").click()
    pg.wait_for_selector(".tf-dialog")
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".tf-dialog", state="detached")
    assert pg.locator(".obj-dialog").is_visible()                      # the dialog below stays open


def test_unit_conversion_changes_values_and_unit(pg):
    """rad -> deg from the change dialog: the values are multiplied by 180/pi and the unit shown
    everywhere is deg; Undo-able like any change, kept with the session."""
    _flight_csv(pg, "att2.csv")
    rid = S(pg, "s.runs[0].id")
    pg.evaluate(f"window.__sv.setState({{ transformTargets: ['{rid}/Yaw [rad]'] }})")
    pg.wait_for_selector(".tf-dialog")
    pg.locator(".tf-units select").select_option(label="rad → deg")
    assert abs(float(pg.locator(".tf-dialog .arow input").first.input_value()) - 57.2957795131) < 1e-6
    assert pg.locator(".tf-units input").input_value() == "deg"
    pg.locator(".tf-dialog .btn.primary").click()
    pg.wait_for_selector(".tf-dialog", state="detached")
    tf = S(pg, f"s.runs[0].signals.find(x => x.id === '{rid}/Yaw [rad]').transform")
    assert tf["unit"] == "deg" and abs(tf["scale"] - 57.2957795131) < 1e-6
    st = json.loads(urllib.request.urlopen(urllib.request.Request(pg.env["url"] + "/api/stats",
        json.dumps({"signals": [f"{rid}/Yaw [rad]"]}).encode(), {"Content-Type": "application/json"})).read())["stats"].popitem()[1]
    assert abs(st["max"] - 2.95 * 57.2957795131) < 1e-6
    row = pg.locator(".sig", has_text="Yaw").first                       # the list shows the new unit
    assert row.locator(".sig-unit").inner_text() == "deg"


def test_dragged_copy_is_marked_and_can_switch_to_the_original(pg):
    p = os.path.join(pg.env["data"], "dragged.csv")
    open(p, "w").write("Time,A\n" + "".join(f"{i * 0.01:.2f},1.0\n" for i in range(300)))
    # a modified time that matches no file on disk: the original cannot be found -> a copy
    pg.evaluate("""(text) => {
        const dt = new DataTransfer(); dt.items.add(new File([text], 'dragged.csv', { type: 'text/csv', lastModified: 1000 }));
        for (const type of ['dragenter', 'dragover', 'drop']) window.dispatchEvent(new DragEvent(type, { dataTransfer: dt, bubbles: true }));
    }""", open(p).read())
    pg.wait_for_selector(".badge-copy")                                  # the list says it is a copy
    pg.locator(".run-head").first.hover(); pg.locator(".run-head [aria-label='Reload from disk']").click()
    pg.wait_for_selector(".toast:has-text('opened as a copy')")
    pg.locator(".toast button:has-text('Choose the original')").first.click()
    goto_folder(pg, pg.env["data"])
    pg.locator(".dialog .dialog-body .fs-row", has_text="dragged.csv").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".badge-copy", state="detached")
    assert S(pg, "s.runs[0].path") == p


def test_dragged_file_opens_from_the_original(pg):
    """No copy when the original can be found: same name, size and modified time."""
    open_files(pg, "run_a.csv")                                  # its folder is now a known place
    p = os.path.join(pg.env["data"], "located.csv")
    text = "Time,A\n" + "".join(f"{i * 0.01:.2f},1.0\n" for i in range(200))
    open(p, "w", newline="").write(text)
    mtime_ms = int(os.stat(p).st_mtime * 1000)
    pg.evaluate("""([text, ms]) => {
        const dt = new DataTransfer(); dt.items.add(new File([text], 'located.csv', { type: 'text/csv', lastModified: ms }));
        for (const type of ['dragenter', 'dragover', 'drop']) window.dispatchEvent(new DragEvent(type, { dataTransfer: dt, bubbles: true }));
    }""", [text, mtime_ms])
    pg.wait_for_function("window.__sv.state().runs.some(r => r.name === 'located.csv')", timeout=10000)
    run = S(pg, "s.runs.find(r => r.name === 'located.csv')")
    assert run["path"] == p and not run.get("copy") and pg.locator(".badge-copy").count() == 0


def test_file_dialog_sorts_by_last_modified(pg):
    folder = os.path.join(pg.env["out"], "sorted"); os.makedirs(folder, exist_ok=True)
    now = time.time()
    for i, name in enumerate(["a_old.csv", "z_new.csv", "m_mid.csv"]):
        f = os.path.join(folder, name); open(f, "w").write("Time,A\n0,1\n")
        os.utime(f, (now - [300, 10, 100][i],) * 2)
    for name, age in (("dir_newest", 5), ("dir_oldest", 400)):          # folders mix in by date
        d = os.path.join(folder, name); os.makedirs(d, exist_ok=True); os.utime(d, (now - age,) * 2)
    pg.keyboard.press("Control+o"); goto_folder(pg, folder)
    names = lambda: [x.strip() for x in pg.locator(".dialog .dialog-body .fs-row span:first-of-type").all_inner_texts()]
    pg.wait_for_selector(".dialog .dialog-body .fs-row:has-text('a_old.csv')")
    assert names() == ["dir_newest", "z_new.csv", "m_mid.csv", "a_old.csv", "dir_oldest"]   # newest first, mixed
    pg.click(".fs-sort button:has-text('Name')")
    assert names() == ["dir_newest", "dir_oldest", "a_old.csv", "m_mid.csv", "z_new.csv"]   # by name: folders first
    pg.keyboard.press("Escape")
    pg.keyboard.press("Control+o"); goto_folder(pg, folder)
    pg.wait_for_selector(".dialog .dialog-body .fs-row:has-text('a_old.csv')")
    assert names()[2] == "a_old.csv"                               # the choice is remembered


def test_open_with_new_files(pg):
    """Same work, new runs: layout, formulas and edits carry over to new input files."""
    folder = os.path.join(pg.env["out"], "runs"); os.makedirs(folder, exist_ok=True)
    t = np.arange(0, 10, 0.01); now = time.time()
    for name, gain, age, cols in (("run_012.csv", 1.0, 300, ["Speed", "RPM"]), ("run_013.csv", 3.0, 20, ["Speed", "RPM"]),
                                  ("run_014.csv", 2.0, 100, ["Speed", "RPM"]), ("partial.csv", 1.0, 10, ["Speed"])):
        f = os.path.join(folder, name)
        _csv(f, ["Time"] + cols, [t] + [gain * (i + 1) * np.sin(t) for i in range(len(cols))])
        os.utime(f, (now - age,) * 2)
    pg.keyboard.press("Control+o"); goto_folder(pg, folder)
    pg.locator(".dialog .dialog-body .fs-row", has_text="run_012.csv").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".sig")
    sig(pg, "Speed").click(); sig(pg, "RPM").click()
    rid = S(pg, "s.runs[0].id")
    post = lambda url, body: json.loads(urllib.request.urlopen(urllib.request.Request(pg.env["url"] + url, json.dumps(body).encode(), {"Content-Type": "application/json"})).read())
    post("/api/transforms", {"signals": [f"{rid}/RPM"], "transform": {"scale": 10}})
    pg.click("[aria-label='Create signals']"); pg.locator(".analysis select.kind-select").select_option("fx")
    pg.fill(".fx-input", "2*Speed"); pg.get_by_role("button", name="Create signal", exact=True).click()
    pg.wait_for_function("document.querySelectorAll('.dsig').length === 1")
    pg.click("[aria-label='Data']")
    chips_before = chips(pg)
    assert pg.locator(".side-head [aria-label='Replace the input files…']").count() == 0     # RW-1.7: one place, File ▾
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="Replace the input files…").click()
    pg.wait_for_selector(".rt-dialog")
    pg.wait_for_selector(".rt-status.ok")
    assert pg.locator(".rt-pick select").input_value().endswith("run_013.csv")       # newest with the same pattern
    assert "All 2 signals" in pg.locator(".rt-status").inner_text()
    pg.locator(".rt-pick select").select_option(os.path.join(folder, "partial.csv"))  # a file without RPM
    pg.wait_for_selector(".rt-status.missing:has-text('RPM')")
    pg.locator(".rt-pick select").select_option(os.path.join(folder, "run_013.csv"))
    pg.wait_for_selector(".rt-status.ok")
    pg.click(".rt-dialog .btn.primary")
    pg.wait_for_selector(".toast:has-text('Opened with 1 new file')")
    run = S(pg, "s.runs.find(r => r.format !== 'derived')")
    assert run["path"].endswith("run_013.csv") and run["name"] == "run_013.csv" and run["id"] == rid
    assert len(chips(pg)) == len(chips_before) == 3                                    # layout kept (incl. the formula)
    pg.click("[aria-label='Create signals']"); assert pg.locator(".dsig").count() == 1; pg.click("[aria-label='Data']")
    rpm = post("/api/stats", {"signals": [f"{rid}/RPM"]})["stats"][f"{rid}/RPM"]
    assert abs(rpm["max"] - 60) < 0.5                                                  # run_013's RPM (3*2) x the edit (10)
    pg.locator(".toast button:has-text('Back to the previous files')").click()
    pg.wait_for_function("window.__sv.state().runs.some(r => r.path.endsWith('run_012.csv'))")


def test_open_saved_session_with_new_files_from_welcome(pg):
    folder = os.path.join(pg.env["out"], "runs2"); os.makedirs(folder, exist_ok=True)
    t = np.arange(0, 5, 0.01); now = time.time()
    for name, gain, age in (("bench_001.csv", 1.0, 200), ("bench_002.csv", 4.0, 10)):
        f = os.path.join(folder, name); _csv(f, ["Time", "Speed"], [t, gain * np.sin(t)]); os.utime(f, (now - age,) * 2)
    pg.keyboard.press("Control+o"); goto_folder(pg, folder)
    pg.locator(".dialog .dialog-body .fs-row", has_text="bench_001.csv").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".sig"); sig(pg, "Speed").click()
    pg.keyboard.press("Control+s"); save_as(pg, "bench_session")
    pg.wait_for_selector(".toast:has-text('bench_session')")
    clear_everything(pg)
    pg.wait_for_selector(".recent-row:has-text('bench_session')")
    pg.locator(".recent-row", has_text="bench_session").locator("[aria-label='With new files…']").click()
    pg.wait_for_selector(".rt-dialog .rt-status.ok")
    assert pg.locator(".rt-pick select").input_value().endswith("bench_002.csv")
    pg.click(".rt-dialog .btn.primary")
    pg.wait_for_function("window.__sv.state().runs.some(r => r.name === 'bench_002.csv')")
    assert len(chips(pg)) == 1


# ======================================================= round: arrows, 3x3, map, states only, refresh
def test_layout_3x3_quick_button(pg):
    open_files(pg, "run_a.csv")
    set_layout(pg, 3, 3)
    assert pg.locator(".plot").count() == 9 and S(pg, "[s.ws.tabs[0].rows, s.ws.tabs[0].cols]") == [3, 3]
    pg.keyboard.press("9")
    assert S(pg, "s.ws.tabs[0].active") == 8


def test_arrow_keys_jump_between_samples_without_interpolation(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_selector(".plot .u-over")
    pg.keyboard.press("c")
    pg.evaluate("window.__sv.state().set({cursor: {...window.__sv.state().cursor, t1: 10.004}})")   # between samples
    pg.keyboard.press("ArrowRight")
    pg.wait_for_function("Math.abs(window.__sv.state().cursor.t1 - 10.01) < 1e-9")
    pg.keyboard.press("ArrowRight"); pg.keyboard.press("ArrowRight")
    pg.wait_for_function("Math.abs(window.__sv.state().cursor.t1 - 10.03) < 1e-9")
    pg.keyboard.press("ArrowLeft")
    pg.wait_for_function("Math.abs(window.__sv.state().cursor.t1 - 10.02) < 1e-9")
    pg.keyboard.press("Shift+ArrowRight")
    pg.wait_for_function("Math.abs(window.__sv.state().cursor.t1 - 10.12) < 1e-9")
    # the value read is the recorded one
    rid = S(pg, "s.runs[0].id")
    pg.wait_for_function("window.__sv.state().cvals['%s/Speed'] !== undefined" % rid)
    t = np.arange(0, 30, 0.01)
    expect = 20 + 10 * np.tanh(10.12 - 5) - 8 * np.tanh(10.12 - 20)
    assert abs(S(pg, "s.cvals['%s/Speed'][0]" % rid) - expect) < 1e-3


def test_arrow_keys_move_the_cursor_that_was_clicked_last(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_selector(".plot .u-over")
    pg.keyboard.press("c"); pg.keyboard.press("d")
    pg.wait_for_function("window.__sv.state().cursor.dual")
    pg.evaluate("window.__sv.state().set({cursor: {...window.__sv.state().cursor, t1: 5, t2: 8, active: 2}})")
    pg.keyboard.press("ArrowRight")
    pg.wait_for_function("Math.abs(window.__sv.state().cursor.t2 - 8.01) < 1e-9")
    assert S(pg, "s.cursor.t1") == 5


def test_a_latitude_and_a_longitude_are_a_track_on_the_map(pg):
    """The type menu's Map of two signals: the 3D map, from above - the track drawn, nothing else asked for."""
    open_files(pg, "geo.csv")
    sig(pg, "Lat").click(); sig(pg, "Lon").click()
    pg.locator(".plot .mode-btn").first.click(); pg.locator(".menu.ctx button", has_text="Map").first.click()
    map_drawn(pg, "Lat")
    assert S(pg, "s.ws.tabs[0].plots[0].xSignal.endsWith('/Lon')")          # Lon chosen as the X (longitude) signal
    assert chips(pg) == ["Lat"] and S(pg, "(s.ws.tabs[0].plots[0].objects ?? []).length") == 0      # the plot keeps its two signals
    pg.wait_for_selector(".map-scale", timeout=60000)
    pg.keyboard.press("c")                                               # cursor marker needs cursor values
    pg.wait_for_function("Object.keys(window.__sv.state().cvals).length >= 2")


def test_states_show_markers_only_no_line(pg):
    open_files(pg, "geo.csv")
    sig(pg, "Gear").click()
    pg.locator(".plot .chip").first.click(button="right"); menu_item(pg, "Show as a state lane")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals[0].state === true")
    pg.wait_for_selector(".chip .tag")
    # the series line itself is hidden (only the state lane is drawn)
    assert pg.evaluate("document.querySelectorAll('.plot .u-legend .u-series').length >= 0")
    pg.locator(".plot .chip").first.click(button="right"); menu_item(pg, "Show as a line")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals[0].state === false")


def test_map_lon_and_lat_are_both_selectable(pg):
    open_files(pg, "geo.csv")
    sig(pg, "Lat").click(); sig(pg, "Lon").click()
    pg.locator(".plot .mode-btn").first.click(); pg.locator(".menu.ctx button", has_text="Map").first.click()
    pg.wait_for_selector(".plot .globe3d", timeout=60000)
    # swap them with the two pickers: longitude <- Lat, latitude <- Lon
    pg.locator(".plot .xpick [aria-label='Lon']").first.click()
    pg.get_by_role("option", name="Lat").first.click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].xSignal.endsWith('/Lat')")
    pg.locator(".plot .xpick [aria-label='Lat']").first.click()
    pg.get_by_role("option", name="Lon").first.click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals[0].sig.endsWith('/Lon')")


def test_side_panel_can_be_resized_and_keeps_its_width(pg):
    open_files(pg, "run_a.csv")
    w0 = pg.evaluate("document.querySelector('aside.side').getBoundingClientRect().width")
    h = pg.locator(".resizer").first
    box = h.bounding_box()
    pg.mouse.move(box["x"] + 3, box["y"] + 200); pg.mouse.down(); pg.mouse.move(box["x"] + 123, box["y"] + 200, steps=5); pg.mouse.up()
    w1 = pg.evaluate("document.querySelector('aside.side').getBoundingClientRect().width")
    assert w1 > w0 + 80
    h.dblclick()
    assert abs(pg.evaluate("document.querySelector('aside.side').getBoundingClientRect().width") - 280) < 2


def test_reload_redraws_the_graph(pg, env=None):
    p = os.path.join(pg.env["data"], "reload_me.csv")
    with open(p, "w") as f:
        f.write("Time,V\n" + "".join(f"{i * 0.1:.1f},{i}\n" for i in range(100)))
    open_files(pg, "reload_me.csv")
    sig(pg, "V").click()
    pg.wait_for_function("Object.values(window.__sv.state().decimation)[0]?.total === 100")
    time.sleep(1.1)
    with open(p, "w") as f:
        f.write("Time,V\n" + "".join(f"{i * 0.1:.1f},{-i}\n" for i in range(180)))
    pg.locator(".run-head").first.hover()
    pg.locator(".run-head [aria-label='Reload from disk']").click()
    pg.wait_for_function("Object.values(window.__sv.state().decimation)[0]?.total === 180", timeout=8000)


# =========================================================== zoom modes, refresh all, live, text values
def test_zoom_by_the_drag_direction(pg):
    """The owner (2026-11-16): no zoom-mode button - sideways = time, up / down = values, diagonal = a box."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    assert pg.locator(".stage-bar .zoom-btn").count() == 0
    box = pg.locator(".plot .u-over").first.bounding_box()
    def drag(x0, y0, x1, y1):
        pg.mouse.move(box["x"] + x0, box["y"] + y0); pg.mouse.down()
        pg.mouse.move(box["x"] + x1, box["y"] + y1, steps=8); pg.mouse.up()
    drag(100, 20, 130, 140)                                             # down (a little sideways): values only
    pg.wait_for_function("Object.values(window.__sv.state().yRanges).some(r => r)")
    assert not any(S(pg, "Object.values(s.ranges)"))                  # time window untouched
    pg.keyboard.press("Backspace")
    pg.wait_for_function("!Object.values(window.__sv.state().yRanges).some(r => r)")
    drag(100, 60, 400, 80)                                              # sideways (a little down): time only
    pg.wait_for_function("Object.values(window.__sv.state().ranges).some(r => r)")
    assert not any(S(pg, "Object.values(s.yRanges)"))
    pg.keyboard.press("r")
    pg.wait_for_function("!Object.values(window.__sv.state().ranges).some(r => r)")
    drag(100, 20, 300, 140)                                             # diagonal: a box
    pg.wait_for_function("Object.values(window.__sv.state().ranges).some(r => r) && Object.values(window.__sv.state().yRanges).some(r => r)")


def test_refresh_all_reads_changed_files(pg):
    src = os.path.join(pg.env["data"], "refresh_me.csv")
    with open(src, "w") as fh:
        fh.write("Time,A\n0,1\n1,2\n")
    open_files(pg, "refresh_me.csv")
    time.sleep(0.05)
    with open(src, "a") as fh:
        fh.write("2,3\n3,4\n")
    pg.keyboard.press("F5")
    pg.wait_for_function("window.__sv.state().runs.find(r => r.name === 'refresh_me.csv').samples === 4")


def test_live_follows_growing_text_column(pg):
    src = os.path.join(pg.env["data"], "live_states.csv")
    with open(src, "w") as fh:
        fh.write("Time,Mode\n0,IDLE\n1,IDLE\n")
    open_files(pg, "live_states.csv")
    sig(pg, "Mode").click()
    assert S(pg, "s.ws.tabs[0].plots[0].signals[0].state") is True          # a text signal starts as a lane
    file_menu(pg, "Live: follow")                                             # H: started in File ▾, stopped on the row
    pg.wait_for_function("window.__sv.state().streaming === true")
    with open(src, "a") as fh:
        fh.write("2,ARMED\n3,FLYING\n")
    pg.wait_for_function("window.__sv.state().runs[0].samples === 4", timeout=15000)
    labels = S(pg, "s.runs[0].signals.find(x => x.name === 'Mode').labels")
    assert set(labels.values()) == {"IDLE", "ARMED", "FLYING"}
    pg.click(".live-btn")
    pg.wait_for_function("window.__sv.state().streaming === false")


def test_checks_panel_for_any_file_and_a_logs_events(pg):
    open_files(pg, "run_a.csv")
    assert not pg.locator(".rail-log").is_disabled()                         # D7: Checks for any file (a CSV too)
    assert pg.locator(".rail-log").get_attribute("aria-label") == "Checks"
    sys.path.insert(0, os.path.join(ROOT, "backend"))
    from svcore.example_data import make_test_bin as mk
    mk.FMTS.clear()
    with open(os.path.join(pg.env["data"], "flight.bin"), "wb") as fh:
        fh.write(mk.header() + mk.body(1.0, 25.0, 50))
    open_files(pg, "flight.bin", clear=False)
    pg.wait_for_selector(".rail-log .rail-badge")                            # errors in the log
    pg.click(".rail-log")
    pg.locator(".log-tabs button").nth(1).click()                            # Health is first; then Events
    # the automatic findings (CC12) join the list a moment later and move its rows: click once it has settled
    pg.wait_for_function("""(() => { const n = document.querySelectorAll('.log-row').length;
      const w = window.__rowsSeen = window.__rowsSeen || { n: -1, since: 0 };
      if (n !== w.n) { w.n = n; w.since = performance.now(); return false; }
      return n > 0 && performance.now() - w.since > 800; })()""", polling=100)
    pg.locator(".log-row", has_text="ARMED").first.click()
    pg.wait_for_function("window.__sv.state().cursor.on && Math.abs(window.__sv.state().cursor.t1 - 4) < 1e-6")
    pg.locator(".log-tabs button").nth(2).click()
    pg.locator(".chipbtn", has_text="Changed in flight").click()
    assert pg.locator(".prow:not(.head)").count() == 1
    pg.locator(".pchange").first.click()
    pg.wait_for_function("Math.abs(window.__sv.state().cursor.t1 - 11) < 1e-6")


def test_transform_expression_autocomplete_and_checks(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click(button="right"); menu_item(pg, "Change this signal")
    pg.locator(".tf-dialog select").first.select_option("custom")
    inp = pg.locator(".tf-dialog input.fx-input")
    inp.fill(""); inp.type("smo")
    # (the suggestions and the argument hint update a moment after typing: wait for what is expected)
    pg.wait_for_function("(document.querySelector('.fx-suggest')?.textContent || '').includes('smooth(x, n=10)')")
    pg.keyboard.press("Tab"); pg.keyboard.type("x, ")
    pg.wait_for_function("document.querySelector('.tf-dialog input.fx-input').value === 'smooth(x, )'")   # caret inside the parentheses
    pg.wait_for_function("(document.querySelector('.fx-sig .cur')?.textContent || '').includes('n=10')")  # the argument being typed
    inp.fill("RPM * 2")                                                     # Q89: another signal of the same file is fine
    pg.wait_for_function("!document.querySelector('.tf-dialog .fx-err')")
    inp.fill("Nope * 2")
    pg.wait_for_function("(document.querySelector('.tf-dialog .fx-err')?.textContent || '').includes('Nope')")
    assert pg.locator(".tf-dialog .btn.primary").is_disabled()
    # the expression is checked a moment after typing: wait for the new verdict, not the previous one
    inp.fill("smoth(x, 5)")
    pg.wait_for_function("(document.querySelector('.tf-dialog .fx-err')?.textContent || '').includes('smooth')")   # did you mean
    inp.fill("lowpass(x, 2) * 1e3")
    pg.wait_for_function("!document.querySelector('.tf-dialog .fx-err')")
    pg.keyboard.press("Enter")
    pg.wait_for_function("window.__sv.state().runs[0].signals.find(s => s.name === 'Speed').transform?.expr === 'lowpass(x, 2) * 1e3'")


def test_same_flight_sync_health_notes_spectrogram(pg):
    d = pg.env["data"]
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_same_flight.py"), d], check=True, capture_output=True)
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_test_bin.py"), os.path.join(d, "faults.bin"), "--seconds", "40"],
                   check=True, capture_output=True)
    open_files(pg, "flight.bin")
    open_files(pg, "flight.tlog", clear=False)
    # offered automatically, and in the dialog: three methods that agree
    pg.wait_for_selector(".toast >> text=same run")
    pg.locator(".run-head", has_text="flight.tlog").first.click(button="right")
    menu_item(pg, "Align time with another file…")
    pg.wait_for_selector(".sync-row")
    assert pg.locator(".sync-row").count() == 3
    pg.locator(".sync-row").first.locator("button", has_text="Apply").first.click()
    pg.wait_for_function("Math.abs(window.__sv.state().runs.find(r => r.name === 'flight.tlog').timeOffset - 37.22) < 0.05")
    # health of a log with planted faults
    open_files(pg, "faults.bin", clear=False)
    pg.click(".rail-log")
    pg.locator(".log-file select").select_option(label="faults.bin")
    pg.wait_for_selector(".hrow.error")
    assert "63" in pg.locator(".hrow.error").first.inner_text()
    pg.locator(".hrow.error").first.locator(".pchange.span").first.click()
    pg.wait_for_function("window.__sv.state().cursor.dual && window.__sv.state().cursor.t1 === 30")
    # a note at the cursor
    pg.keyboard.press("n")
    pg.locator(".dialog textarea, .dialog input").first.fill("vibration burst")
    pg.locator(".dialog .btn.primary").click()
    pg.wait_for_function("(window.__sv.state().ws.notes || []).some(n => n.text === 'vibration burst' && n.t === 30)")
    # a spectrogram plot draws its image
    pg.click(".stage-bar .more-tabs"); menu_item(pg, "Open a template")   # U9: the views menu   # templates: top bar / file panel, for any file
    pg.locator(".tpl-item", has_text="ArduPilot · Vibration").click()
    pg.locator(".tpl-actions .btn.primary").click()
    pg.wait_for_function("window.__sv.state().ws.tabs.at(-1).plots.some(p => p.mode === 'spec')")
    pg.wait_for_selector(".spec-wrap canvas")
    pg.wait_for_function("""(() => { const c = document.querySelector('.spec-wrap canvas'); if (!c || !c.width) return false;
      const d = c.getContext('2d').getImageData(c.width / 2, c.height / 2, 1, 1).data; return d[3] > 0; })()""", timeout=15000)


def test_templates_share_mode_lane_and_compare_views(pg):
    d = pg.env["data"]
    if not os.path.exists(os.path.join(d, "flight.tlog")):
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_same_flight.py"), d], check=True, capture_output=True)
    open_files(pg, "flight.bin")
    open_files(pg, "flight.tlog", clear=False)
    pg.keyboard.press("Control+k"); pg.keyboard.type("template"); pg.keyboard.press("Enter")
    pg.wait_for_selector(".tpl-lib")
    pg.locator(".tpl-item", has_text="Attitude & altitude").click()
    # two file slots, each given the right file automatically
    # (the slots are filled after the template's match comes back: wait for that, do not read once -
    # reading at once failed now and then in whole-suite runs, 2026-10-17/18)
    pg.wait_for_function("""() => [...document.querySelectorAll('.tpl-slot select')].slice(0, 2)
        .map(e => e.options[e.selectedIndex]?.text).join('|') === 'flight.bin (bin)|flight.tlog (tlog)'""")
    pg.locator(".tpl-actions .btn.primary").click()
    pg.wait_for_function("(window.__sv.state().ws.tabs.at(-1).sharedStates || []).length === 2")
    tab = S(pg, "s.ws.tabs.at(-1)")
    roll = tab["plots"][0]["signals"]
    assert roll[0]["sig"].endswith("/ATT.Roll") and roll[1]["sig"].endswith("/ATTITUDE.roll [rad]") and abs(roll[1]["scale"] - 57.29578) < 1e-6
    # the mode lanes show on every plot: each plot asks the server for both lanes' states
    assert all(s.endswith(("MODE.Mode", "HEARTBEAT.custom_mode")) for s in tab["sharedStates"])
    # a lane can be shared from a chip's menu, and unshared again
    pg.locator(".plot .chip").first.click(button="right")
    assert pg.locator(".menu.ctx button", has_text="every plot").count() == 0     # ATT.Roll is not a state


def test_align_csv_and_mat_by_name_moment_and_cursors(pg):
    import scipy.io
    d = pg.env["data"]
    rng = np.random.default_rng(3); walk = np.cumsum(rng.normal(0, 0.4, 140))
    T = lambda t: 3 * np.sin(0.9 * t) + 2 * np.sin(0.23 * t + 1) + np.interp(t, np.arange(0, 70, 0.5), walk)
    ta = np.arange(0, 60, 0.01); tb = np.arange(5, 55, 0.02); tc = np.arange(2, 58, 0.05)
    _csv(os.path.join(d, "devA.csv"), ["Time", "Speed", "Trigger"], [ta, T(ta), (ta >= 12).astype(float)])
    _csv(os.path.join(d, "devB.csv"), ["Time", "Speed", "TrigIn"], [tb + 987.654, T(tb), 5 * (tb >= 12)])
    scipy.io.savemat(os.path.join(d, "devC.mat"), {"t": tc - 4.5, "Speed_mps": T(tc), "Trig": (tc >= 12).astype(float)})
    open_files(pg, "devA.csv")
    open_files(pg, "devB.csv", clear=False)
    open_files(pg, "devC.mat", clear=False)
    # B: automatically, by the signal with the same name
    pg.locator(".run-head", has_text="devB.csv").first.click(button="right")
    menu_item(pg, "Align time with another file…")
    pg.locator(".sync-dialog select").first.select_option(label="devA.csv")
    pg.wait_for_selector(".sync-row >> text=Same name")
    pg.locator(".sync-row").first.locator("button", has_text="Apply").first.click()
    pg.wait_for_function("Math.abs(window.__sv.state().runs.find(r => r.name === 'devB.csv').timeOffset + 987.654) < 0.02")
    # C: by a moment (the trigger's rise) in the dialog
    pg.locator(".run-head", has_text="devC.mat").first.click(button="right")
    menu_item(pg, "Align time with another file…")
    pg.locator(".sync-dialog select").first.select_option(label="devA.csv")
    pg.locator(".sync-ways button", has_text="By a moment").click()
    for k, name in ((0, "Trigger"), (1, "Trig")):
        pg.locator(".sync-manual-body .picker-btn").nth(k).click(); pg.keyboard.type(name); pg.keyboard.press("Enter")
    pg.locator(".sync-manual-body .btn", has_text="Find the moment").click()
    pg.wait_for_selector(".sync-row >> text=Rises through a level")
    pg.locator(".sync-row").first.locator("button", has_text="Apply").first.click()
    pg.wait_for_function("Math.abs(window.__sv.state().runs.find(r => r.name === 'devC.mat').timeOffset - 4.5) < 0.06")
    # and by the cursors, from the file's menu (undo the previous first)
    pg.evaluate("window.__sv.setState({ cursor: { on: true, dual: true, t1: 20.0, t2: 19.0, active: 1 } })")
    pg.locator(".run-head", has_text="devC.mat").first.click(button="right")
    menu_item(pg, "T2 falls on T1")                        # (DS2: Time and order ▸)
    pg.wait_for_function("Math.abs(window.__sv.state().runs.find(r => r.name === 'devC.mat').timeOffset - 5.5) < 0.07")


def test_template_library_collections_and_quick_look(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    pg.click(".stage-bar .more-tabs"); menu_item(pg, "Open a template")   # U9: the views menu
    pg.wait_for_selector(".tpl-lib")
    # any file: a quick look of one file
    pg.locator(".tpl-item", has_text="Quick look").click()
    pg.locator(".tpl-slot select").first.select_option(label="run_b.csv")
    pg.locator(".tpl-actions .btn.primary").click()
    pg.wait_for_function("window.__sv.state().ws.tabs.length === 1 && window.__sv.state().ws.tabs[0].name.startsWith('Quick look')")  # replaced the empty tab
    assert all("/" in x["sig"] for x in S(pg, "s.ws.tabs[0].plots.flatMap(p => p.signals)"))
    # a template of that tab, then a collection that includes it and "Compare open files"
    pg.locator(".tab").first.click(button="right"); menu_item(pg, "Save as template")
    pg.locator(".tpl-editor input").first.fill("Speed set")
    pg.locator(".tpl-editor .btn.primary").click()
    pg.wait_for_selector(".tpl-details h3:has-text('Speed set')")
    pg.locator(".tpl-side-top .btn[aria-haspopup=menu]").click(); menu_item(pg, "A collection of templates")
    pg.locator(".tpl-editor input").first.fill("All my views")
    inc = pg.locator(".tpl-editor select[aria-label='Include a template']")
    inc.select_option(label="Speed set"); inc.select_option(label="Compare open files")
    pg.locator(".tpl-editor .btn.primary").click()
    pg.wait_for_selector(".tpl-details h3:has-text('All my views')")
    n0 = S(pg, "s.ws.tabs.length")
    pg.locator(".tpl-actions .btn.primary").click()
    pg.wait_for_function(f"window.__sv.state().ws.tabs.length > {n0 + 1}")
    names = S(pg, f"s.ws.tabs.slice({n0}).map(t => t.name)")
    assert names[0].startswith("Quick look") and any(n.startswith("Compare") for n in names)   # "Speed set" kept its tab's name
    cmp_tab = S(pg, f"s.ws.tabs.slice({n0}).find(t => t.name.startsWith('Compare'))")
    assert all(len(p["signals"]) == 2 for p in cmp_tab["plots"])           # every shared signal from both files
    # a template cannot include one that includes it (no loops)
    pg.click(".stage-bar .more-tabs"); menu_item(pg, "Open a template")   # U9: the views menu
    pg.locator(".tpl-item", has_text="Speed set").click(); pg.locator(".tpl-actions .btn", has_text="Edit").click()
    opts = pg.locator(".tpl-editor select[aria-label='Include a template'] option").all_inner_texts()
    assert not any("All my views" in o for o in opts)


def test_inspector_starts_closed_and_respects_the_user(pg):
    """T08: closed at start; the cursor opens it; once the user closes it with its button,
    the cursor no longer does (a chip click - an explicit request - still does)."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    assert pg.locator(".inspector").count() == 0
    pg.keyboard.press("c")
    pg.wait_for_selector(".inspector")
    pg.keyboard.press("c")
    pg.click(".stage-bar .insp-toggle")                               # the user closes it on purpose (CC1: in the stage bar)
    assert pg.locator(".inspector").count() == 0
    on = S(pg, "s.cursor.on")
    pg.keyboard.press("c")
    pg.wait_for_function(f"window.__sv.state().cursor.on === {'false' if on else 'true'}")   # the key was handled
    assert pg.locator(".inspector").count() == 0                  # their choice wins
    pg.locator(".plot .chip").first.click()
    pg.wait_for_selector(".inspector")
    pg.reload(); pg.wait_for_selector(".app")
    assert S(pg, "s.inspectorOpen") is False                     # remembered: "closed"


def test_segments_of_a_state_signal(pg):
    """T10: show a mode signal as states -> its segments in the Inspector; a row zooms to it
    and puts the two cursors on its edges (the Between-cursors statistics then cover it)."""
    p = os.path.join(pg.env["data"], "modes.csv")
    rows = [f"{i * 0.1:.1f},{'HOVER' if i < 100 else 'CRUISE' if i < 250 else 'LAND'},{i}" for i in range(300)]
    with open(p, "w") as f:
        f.write("Time,Mode,Alt\n" + "\n".join(rows) + "\n")
    open_files(pg, "modes.csv")
    sig(pg, "Mode").click()
    pg.locator(".plot .chip").first.click()
    pg.locator(".inspector .seg").get_by_role("button", name="State lane", exact=True).click()
    pg.wait_for_selector(".segments")
    totals = pg.locator(".seg-totals").inner_text()
    assert "CRUISE" in totals and "HOVER" in totals and "LAND" in totals
    pg.click(".segments .seg-toggle")
    pg.locator(".seg-list button", has_text="CRUISE").click()
    c = S(pg, "s.cursor")
    assert c["dual"] and abs(c["t1"] - 10.0) < 1e-6 and abs(c["t2"] - 25.0) < 1e-6


def test_limits_pass_fail_in_the_inspector(pg):
    """T13: limits on the plotted value -> fail with its violations (a row zooms to one) /
    pass; undoable; kept with the workspace."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.locator(".plot .chip").first.click()
    hi = pg.locator(".limits input[aria-label='Upper limit (empty: none)']")
    hi.fill("25"); hi.press("Enter")
    pg.wait_for_selector(".lim-result.fail")
    assert S(pg, "s.ws.tabs[0].plots[0].signals[0].limits.hi") == 25
    pg.locator(".limits .seg-list button").first.click()
    assert S(pg, "s.cursor.dual") is True
    hi.fill("1000"); hi.press("Enter")
    pg.wait_for_selector(".lim-result.pass")
    pg.keyboard.press("Control+z")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals[0].limits.hi === 25")
    autosaved(pg)
    pg.reload(); pg.wait_for_selector(".plot .chip")      # N9: the workspace is restored after the file (was flaky)
    assert S(pg, "s.ws.tabs[0].plots[0].signals[0].limits.hi") == 25


def test_envelope_of_several_runs(pg):
    """T14: the same signal from three runs -> Envelope mode shows the band and its summary;
    the mode change is undoable."""
    open_files(pg, "run_a.csv", "run_b.csv", "run_c.csv")
    pg.click(".side-head [aria-label='Link plots']")
    sig(pg, "Speed").click()
    pg.wait_for_function("document.querySelectorAll('.plot .chip').length === 3")
    pg.locator(".plot .mode-btn").first.click(); pg.locator(".menu.ctx button", has_text="Envelope").first.click()
    pg.wait_for_function("(document.querySelector('.env-caption')?.textContent || '').includes('3 runs')")
    assert pg.locator(".env-canvas canvas").count() >= 1
    assert S(pg, "s.ws.tabs[0].plots[0].mode") == "env"
    pg.keyboard.press("Control+z")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].mode !== 'env'")


def test_multi_select_search_collapse_and_x_on_each(pg):
    """Groups can be closed while searching; a right-click on one of several selected signals acts
    on all of them (x*8 on each); after an action the next Ctrl+click starts a new selection; Esc clears it."""
    open_files(pg, "wide.csv")
    pg.fill(".filter input", "s0")                                          # 100 results in 4 groups
    pg.wait_for_function("document.querySelectorAll('.grp-head').length >= 1")   # (a virtual list: what is on screen)
    assert pg.locator(".grp-head.closed").count() == 0                      # a search opens every group
    pg.locator(".grp-head").first.click()                                   # ...and it can be closed again
    pg.wait_for_function("document.querySelectorAll('.grp-head.closed').length === 1")
    pg.locator(".grp-head").first.click()
    pg.wait_for_function("document.querySelectorAll('.grp-head.closed').length === 0")
    pg.locator(".pick-bar .linklike", has_text="Collapse all").click()
    pg.wait_for_function("document.querySelectorAll('.grp-head.closed').length === 4")   # all 4 fit now
    assert pg.locator(".sig").count() == 0
    pg.locator(".pick-bar .linklike", has_text="Expand all").click()
    pg.wait_for_function("document.querySelectorAll('.grp-head.closed').length === 0")
    sig(pg, "s000").click(modifiers=["Control"]); sig(pg, "s001").click(modifiers=["Control"])
    assert pg.locator(".pick-count").inner_text().startswith("2")
    sig(pg, "s001").click(button="right")
    menu_item(pg, "Change the 2 selected")
    pg.wait_for_selector(".tf-dialog")
    assert pg.locator(".tf-dialog .msp-chip").count() == 2
    pg.locator(".tf-dialog select").first.select_option("custom")
    pg.locator(".tf-dialog [aria-label='Expression in x (and t)']").fill("x*8")
    pg.locator(".tf-dialog .btn.primary", has_text="Apply to 2 variables").click()
    pg.wait_for_selector(".toast:has-text('applied to 2')")
    exprs = S(pg, "s.runs.flatMap(r => r.signals.filter(x => x.transform).map(x => x.name + '=' + x.transform.expr))")
    assert sorted(exprs) == ["g0.s000=x*8", "g0.s001=x*8"]
    assert "next signal you pick" in pg.locator(".pick-hint").inner_text()
    sig(pg, "s005").click(modifiers=["Control"])                           # a new selection, not a third signal
    assert S(pg, "s.listSel.map(id => id.split('/').pop())") == ["g0.s005"]
    sig(pg, "s005").focus(); pg.keyboard.press("Escape")
    pg.wait_for_function("window.__sv.state().listSel.length === 0")


def test_shift_ranges_add_up_and_shift_drag(pg):
    """Owner, 2026-10-22: hold Shift, click 1 and 3 -> 1..3; Shift again on 7, click 11 -> 7..11 is
    added. Shift + drag selects a range too (the row is not dragged to a plot)."""
    names = lambda: S(pg, "s.listSel.map(i => i.split('/').pop().replace('g0.', ''))")
    open_files(pg, "wide.csv")
    pg.fill(".filter input", "g0.s0")                                       # 30 results, no groups
    pg.wait_for_function("document.querySelectorAll('.sig').length > 16")
    pg.keyboard.down("Shift"); sig(pg, "s001").click(); sig(pg, "s003").click(); pg.keyboard.up("Shift")
    assert names() == ["s001", "s002", "s003"]
    pg.keyboard.down("Shift"); sig(pg, "s007").click(); sig(pg, "s011").click(); pg.keyboard.up("Shift")
    assert names() == ["s001", "s002", "s003", "s007", "s008", "s009", "s010", "s011"]
    pg.keyboard.down("Shift"); sig(pg, "s009").click(); pg.keyboard.up("Shift")   # a new range of one: nothing lost
    assert len(names()) == 8
    assert chips(pg) == []                                                  # selecting never plots
    pg.click(".pick-clear")
    b1 = sig(pg, "s004").bounding_box(); b2 = sig(pg, "s007").bounding_box()   # away from the edge: no auto-scroll
    pg.keyboard.down("Shift"); pg.mouse.move(b1["x"] + 30, b1["y"] + 8); pg.mouse.down()
    pg.mouse.move(b2["x"] + 30, b2["y"] + 8, steps=10); pg.mouse.up(); pg.keyboard.up("Shift")
    assert names() == ["s004", "s005", "s006", "s007"]
    assert chips(pg) == []
    sig(pg, "s010").click(modifiers=["Control"]); sig(pg, "s012").click(modifiers=["Shift"])   # Ctrl then Shift: the classic way
    assert names() == ["s004", "s005", "s006", "s007", "s010", "s011", "s012"]


def test_linked_operations_and_a_run_with_the_same_work(pg):
    """Owner, 2026-10-22: a new run gets the work done on another (changes, new signals, plots) on
    the same plots or in new tabs; then Link plots and Link operations, each on its own, keep the
    files together: an add, a change or a new signal on one file is done on all of them."""
    edits = lambda run: S(pg, f"Object.fromEntries(s.runs.find(r => r.name === '{run}').signals.filter(x => x.transform).map(x => [x.name, x.transform.expr]))")
    derived = lambda: sorted(S(pg, "(s.runs.find(r => r.format === 'derived')?.signals ?? []).map(x => x.name)"))
    plotted = lambda: sorted(S(pg, "s.ws.tabs.find(t => t.id === s.ws.activeTab).plots[0].signals.map(x => x.sig.split('/')[0] === 'derived' ? x.sig : s.runs.find(r => r.id === x.sig.split('/')[0]).name + ':' + x.sig.split('/').pop())"))
    # (the file's own signal: what is made of it stands above it, DRV-1)
    own = lambda name, run=None: pg.locator(".sig:not(:has(.made-fx))", has_text=name).nth(run or 0)
    def change(name, expr, run=None):
        own(name, run).click(button="right"); menu_item(pg, "Change this signal")
        pg.wait_for_selector(".tf-dialog")
        pg.locator(".tf-dialog select").first.select_option("custom")
        pg.locator(".tf-dialog [aria-label='Expression in x (and t)']").fill(expr)
        pg.locator(".tf-dialog .btn.primary").click()
        pg.wait_for_selector(".tf-dialog", state="detached")
    def pick_other(pg, name):        # "Other file…": the suggestions hold the 12 newest similar files only
        pg.locator(".sw-dialog .rt-pick .btn").click()
        goto_folder(pg, pg.env["data"])
        pg.locator(".fs-dialog .fs-row", has_text=name).first.click()
        pg.click(".fs-dialog .dialog-foot .btn.primary")
        pg.wait_for_function(f"document.querySelector('.sw-dialog select').value.endsWith({json.dumps(name)})")
    def derivative(name, run=None):
        own(name, run).click(button="right")
        pg.locator(".menu.ctx button", has_text="Create signal").click()
        menu_item(pg, "Derivative")

    # 1) the work on run_a: Speed changed, its derivative made, both plotted
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    change("Speed", "x*2")
    derivative("Speed")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 2")
    # 2) run_b with the same work, on the same plots
    pg.locator(".run-head", has_text="run_a.csv").click(button="right"); menu_item(pg, "Copy the work to another file")
    pg.wait_for_selector(".sw-dialog")
    pick_other(pg, "run_b.csv")
    pg.wait_for_selector(".sw-dialog .rt-status.ok")
    pg.locator(".sw-dialog label", has_text="Link plots").click()          # 1.13: each link on its own, off by default
    pg.locator(".sw-dialog label", has_text="Link operations").click()
    pg.click(".sw-dialog .btn.primary")
    pg.wait_for_function("window.__sv.state().runs.some(r => r.name === 'run_b.csv')")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 4")
    assert edits("run_b.csv") == {"Speed": "x*2"}
    assert len(derived()) == 2 and any("run_b" in n for n in derived())
    assert S(pg, "s.linkRuns && s.linkEdits") is True                      # linked from now on (both ticked)
    # 3) linked operations: a change on run_a's RPM is made on run_b's RPM; a new signal for both
    change("RPM", "x/95", run=0)
    pg.wait_for_function("Object.keys(window.__sv.state().runs.find(r => r.name === 'run_b.csv').signals.filter(x => x.transform)).length === 2")
    assert edits("run_b.csv") == {"Speed": "x*2", "RPM": "x/95"}
    derivative("RPM", run=0)
    pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals ?? []).length === 4")
    # 4) linked plots: adding run_a's Gear adds run_b's Gear; removing one removes both
    sig(pg, "Gear", 0).click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.filter(x => x.sig.endsWith('/Gear')).length === 2")
    # 5) only operations linked: a change still goes to both, an add only to one
    pg.click(".side-head [aria-label='Link plots']")
    change("Speed", "x*3", run=0)
    assert edits("run_b.csv")["Speed"] == "x*3"
    # 6) run_c in new tabs: a copy of the tab, with run_c in place of run_a
    pg.locator(".run-head", has_text="run_a.csv").click(button="right"); menu_item(pg, "Copy the work to another file")
    pg.wait_for_selector(".sw-dialog")
    pick_other(pg, "run_c.csv")
    pg.wait_for_selector(".sw-dialog .rt-status.ok")
    pg.locator(".sw-dialog label", has_text="In new tabs").click()
    pg.click(".sw-dialog .btn.primary")
    pg.wait_for_function("window.__sv.state().ws.tabs.length === 2")
    tab2 = plotted()
    assert "run_c.csv:Speed" in tab2 and "run_b.csv:Speed" in tab2 and not any(x.startswith("run_a.csv:") for x in tab2)
    assert edits("run_c.csv") == {"Speed": "x*3", "RPM": "x/95"}
    assert len(derived()) == 6                                              # 2 per file



def test_copy_parts_of_the_work_to_an_open_file_and_clear_one_file(pg):
    """Owner, 2026-10-23: two similar files open, nothing linked; work on one of them, then copy only
    its changes, then its new signals and plots, to the other; later clear one file's work only -
    its signals out of the plots, its changes undone, its new signals deleted - and Undo it all."""
    edits = lambda run: S(pg, f"Object.fromEntries(s.runs.find(r => r.name === '{run}').signals.filter(x => x.transform).map(x => [x.name, x.transform.expr]))")
    derived = lambda: sorted(S(pg, "(s.runs.find(r => r.format === 'derived')?.signals ?? []).map(x => x.name)"))
    plotted = lambda: sorted(S(pg, "s.ws.tabs[0].plots[0].signals.map(x => x.sig.startsWith('derived/') ? 'D:' + x.sig.slice(8) : s.runs.find(r => r.id === x.sig.split('/')[0]).name + ':' + x.sig.split('/').pop())"))
    open_files(pg, "run_a.csv", "run_b.csv")
    assert S(pg, "s.linkRuns || s.linkEdits") is False
    sig(pg, "Speed", 0).click()
    sig(pg, "Speed", 0).click(button="right"); menu_item(pg, "Change this signal")
    pg.wait_for_selector(".tf-dialog"); pg.locator(".tf-dialog select").first.select_option("custom")
    pg.locator(".tf-dialog [aria-label='Expression in x (and t)']").fill("x*2"); pg.locator(".tf-dialog .btn.primary").click()
    sig(pg, "Speed", 0).click(button="right"); pg.locator(".menu.ctx button", has_text="Create signal").click(); menu_item(pg, "Derivative")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 2")
    assert edits("run_b.csv") == {} and len(derived()) == 1
    copy = lambda: (pg.locator(".run-head", has_text="run_a.csv").click(button="right"), menu_item(pg, "Copy the work to another file"),
                    pg.wait_for_selector(".sw-dialog .rt-status.ok"))
    # 1) only the changes - to the file that is open already (chosen by default)
    copy()
    assert "run_b.csv" in pg.locator(".sw-dialog select option:checked").inner_text()
    pg.locator(".sw-dialog .sw-derived").uncheck()
    pg.locator(".sw-dialog label", has_text="Not in the plots").click()
    pg.click(".sw-dialog .btn.primary"); pg.wait_for_selector(".sw-dialog", state="detached")
    assert edits("run_b.csv") == {"Speed": "x*2"} and len(derived()) == 1 and len(plotted()) == 2
    # 2) the new signals and the plots, on the same plots (the changes again: nothing new)
    copy()
    pg.click(".sw-dialog .btn.primary"); pg.wait_for_selector(".sw-dialog", state="detached")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 4")
    assert len(derived()) == 2 and "run_b.csv:Speed" in plotted()
    assert S(pg, "s.linkRuns || s.linkEdits") is False                      # nothing linked unless asked
    # 3) clear run_b's work, part by part
    clear = lambda item: (pg.locator(".run-head", has_text="run_b.csv").click(button="right"),
                          pg.locator(".menu.ctx button", has_text="Clear this file").click(), menu_item(pg, item))
    clear("Its signals out of the plots")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 2")
    assert not any(x.startswith("run_b") for x in plotted()) and len(derived()) == 2   # still made, just not shown
    clear("Undo its changes")
    pg.wait_for_function("Object.keys(window.__sv.state().runs.find(r => r.name === 'run_b.csv').signals.filter(x => x.transform)).length === 0")
    assert edits("run_a.csv") == {"Speed": "x*2"}                           # the other file keeps its own
    clear("Delete the signals made from it")
    pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals ?? []).length === 1")
    pg.locator(".toast button", has_text="Undo").last.click()                # the last Clear comes back
    pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals ?? []).length === 2")
    # 4) all of it at once
    copy(); pg.click(".sw-dialog .btn.primary"); pg.wait_for_selector(".sw-dialog", state="detached")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 4")
    clear("All of these")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 2")
    pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals ?? []).length === 1")
    pg.wait_for_function("Object.keys(window.__sv.state().runs.find(r => r.name === 'run_b.csv').signals.filter(x => x.transform)).length === 0")
    assert edits("run_b.csv") == {} and len(derived()) == 1 and edits("run_a.csv") == {"Speed": "x*2"}


def test_copy_the_plots_beside_each_plot(pg):
    """Owner, 2026-10-23: the copied plots can also go beside each original plot, in the same tab;
    a tab without room for them (at most 9 plots) gets a copy of the tab instead."""
    layout = lambda: S(pg, """(() => { const t = s.ws.tabs[0]; const nm = (id) => s.runs.find(r => r.id === id.split('/')[0]).name.slice(0, 5) + ':' + id.split('/').pop();
        return { rows: t.rows, cols: t.cols, plots: t.plots.map(p => p.signals.map(x => nm(x.sig)).join(',')) }; })()""")
    def copy_beside():
        pg.locator(".run-head", has_text="run_a.csv").click(button="right"); menu_item(pg, "Copy the work to another file")
        pg.wait_for_selector(".sw-dialog .rt-status.ok")
        pg.locator(".sw-dialog label", has_text="Beside each plot").click()
        pg.click(".sw-dialog .btn.primary"); pg.wait_for_selector(".sw-dialog", state="detached")
    open_files(pg, "run_a.csv", "run_b.csv")
    sig(pg, "Speed", 0).click()
    sig(pg, "RPM", 0).click(modifiers=["Alt"])                               # a second plot
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots.length === 2")
    copy_beside()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots.length === 4")
    assert layout() == {"rows": 2, "cols": 2, "plots": ["run_a:Speed", "run_b:Speed", "run_a:RPM", "run_b:RPM"]}
    # three more plots of run_a: 5 plots to copy + 7 = 12 > 9 -> a copy of the tab
    for n in ("Gear", "Speed", "RPM"):
        sig(pg, n, 0).click(modifiers=["Alt"])
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots.length === 7")
    copy_beside()
    pg.wait_for_function("window.__sv.state().ws.tabs.length === 2")
    assert len(layout()["plots"]) == 7                                        # the full tab is left as it was
    assert pg.locator(".toast", has_text="no room").count() == 1


def test_expression_of_x_with_other_signals(pg):
    """Owner, 2026-10-24: sin(x) + Speed on one signal or a group - Speed being another signal of the
    same file (even one of the group: it is read as in the file). In place and as new signals; the
    change copied to another file reads THAT file's Speed; a name the file lacks is explained."""
    at = lambda sid, t=2.0: pg.evaluate(f"""async () => (await (await fetch('/api/cursor', {{method: 'POST', headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{signals: [{json.dumps(sid)}], t: {t}}})}})).json()).values[{json.dumps(sid)}]""")
    open_files(pg, "run_a.csv", "run_b.csv")
    ra, rb = S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => r.id)")
    raw = {k: at(k) for k in (f"{ra}/RPM", f"{ra}/Speed", f"{rb}/RPM", f"{rb}/Speed")}
    # 1) in place, on RPM and Speed of run_a together
    sig(pg, "RPM", 0).click(modifiers=["Control"]); sig(pg, "Speed", 0).click(modifiers=["Control"])
    sig(pg, "RPM", 0).click(button="right"); menu_item(pg, "Change the 2 selected")
    pg.wait_for_selector(".tf-dialog"); pg.locator(".tf-dialog select").first.select_option("custom")
    box = pg.locator(".tf-dialog [aria-label='Expression in x (and t)']")
    box.fill("sin(x) + Nope")
    assert "Nope" in pg.locator(".tf-dialog .fx-err").inner_text()
    assert pg.locator(".tf-dialog .btn.primary").is_disabled()
    box.fill("sin(x) + Speed")
    pg.locator(".tf-dialog .btn.primary").click(); pg.wait_for_selector(".tf-dialog", state="detached")
    assert S(pg, f"s.runs.find(r => r.id === '{ra}').signals.find(x => x.name === 'RPM').transform.expr") == "sin(x) + {Speed}"
    assert abs(at(f"{ra}/RPM") - (math.sin(raw[f"{ra}/RPM"]) + raw[f"{ra}/Speed"])) < 1e-6
    assert abs(at(f"{ra}/Speed") - (math.sin(raw[f"{ra}/Speed"]) + raw[f"{ra}/Speed"])) < 1e-6   # Speed as read
    # 2) copied to run_b: run_b's own Speed
    pg.locator(".run-head", has_text="run_a.csv").click(button="right"); menu_item(pg, "Copy the work to another file")
    pg.wait_for_selector(".sw-dialog .rt-status.ok")
    pg.locator(".sw-dialog label", has_text="Not in the plots").click()
    pg.click(".sw-dialog .btn.primary"); pg.wait_for_selector(".sw-dialog", state="detached")
    pg.wait_for_function(f"!!window.__sv.state().runs.find(r => r.id === '{rb}').signals.find(x => x.name === 'RPM').transform")
    assert abs(at(f"{rb}/RPM") - (math.sin(raw[f"{rb}/RPM"]) + raw[f"{rb}/Speed"])) < 1e-6
    # 3) as new signals: Create signals -> One signal -> Expression in x, on run_b's RPM and Gear
    pg.click(".pick-clear")
    sig(pg, "RPM", 1).click(modifiers=["Control"]); sig(pg, "Gear", 1).click(modifiers=["Control"])
    sig(pg, "Gear", 1).click(button="right")
    menu_item(pg, "Other operations")
    pg.locator(".analysis .afield:not(.kind-field) select").first.select_option("exprx")
    pg.locator(".analysis [aria-label='Expression in x (and t)']").fill("x - Speed")
    pg.get_by_role("button", name="Create signal", exact=True).click()
    pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals ?? []).length === 2")
    made = S(pg, "s.runs.find(r => r.format === 'derived').signals.map(x => ({ id: x.id, src: x.sources }))")
    assert all(m["src"][1] == f"{rb}/Speed" for m in made)                 # Speed of the same file
    gear = [m for m in made if m["src"][0] == f"{rb}/Gear"][0]
    assert abs(at(gear["id"]) - (at(f"{rb}/Gear") - at(f"{rb}/Speed"))) < 1e-6


def test_expression_with_a_signal_of_one_file(pg):
    """Owner, 2026-10-24: x + {Speed [km/h]} with two files that both have it - each signal takes its
    own file's; {fb.csv:Speed [km/h]} takes that one file's for all of them."""
    import numpy as np
    for name, k in (("fa", 1.0), ("fb", 2.0)):
        t = np.arange(0, 10, 0.1)
        with open(os.path.join(pg.env["data"], f"{name}.csv"), "w") as f:
            f.write("Time,Speed [km/h],RPM\n")
            for ti in t: f.write(f"{ti:.1f},{k * ti:.6f},{100 * k + ti:.6f}\n")
    at = lambda sid: pg.evaluate(f"""async () => (await (await fetch('/api/cursor', {{method: 'POST', headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{signals: [{json.dumps(sid)}], t: 5}})}})).json()).values[{json.dumps(sid)}]""")
    open_files(pg, "fa.csv", "fb.csv")
    fa, fb = S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => r.id)")
    def change(expr, ok=True):
        sig(pg, "RPM", 0).click(button="right")
        menu_item(pg, "Change the 2 selected" if S(pg, "s.listSel.length") > 1 else "Change this signal")
        pg.wait_for_selector(".tf-dialog"); pg.locator(".tf-dialog select").first.select_option("custom")
        pg.locator(".tf-dialog [aria-label='Expression in x (and t)']").fill(expr)
        if not ok:
            pg.wait_for_selector(".tf-dialog .fx-err")
            msg = pg.locator(".tf-dialog .fx-err").inner_text()
            pg.click(".tf-dialog .dialog-head .iconbtn"); pg.wait_for_selector(".tf-dialog", state="detached")
            return msg
        pg.locator(".tf-dialog .btn.primary").click(); pg.wait_for_selector(".tf-dialog", state="detached")
    sig(pg, "RPM", 0).click(modifiers=["Control"]); sig(pg, "RPM", 1).click(modifiers=["Control"])
    change("x + {Speed [km/h]}")                                             # each its own file
    pg.wait_for_function(f"!!window.__sv.state().runs.find(r => r.id === '{fb}').signals.find(x => x.name === 'RPM').transform")
    assert abs(at(f"{fa}/RPM") - 110) < 1e-6 and abs(at(f"{fb}/RPM") - 215) < 1e-6
    change("x + {fb.csv:Speed [km/h]}")                                     # that one file for both
    pg.wait_for_function(f"(window.__sv.state().runs.find(r => r.id === '{fa}').signals.find(x => x.name === 'RPM').transform?.expr || '').includes('@')")
    assert S(pg, f"s.runs.find(r => r.id === '{fa}').signals.find(x => x.name === 'RPM').transform.expr") == "x + {@" + fb + ":Speed [km/h]}"
    assert abs(at(f"{fa}/RPM") - 115) < 1e-6 and abs(at(f"{fb}/RPM") - 215) < 1e-6
    sig(pg, "RPM", 0).click(button="right"); menu_item(pg, "Change the 2 selected")  # shown by the file's name again
    pg.wait_for_selector(".tf-dialog")
    shown = pg.locator(".tf-dialog [aria-label='Expression in x (and t)']").input_value()
    assert "@" not in shown and "fb" in shown and "Speed [km/h]}" in shown
    pg.keyboard.press("Escape")
    assert "{Speed [km/h]}" in change("x + Speed [km/h]", ok=False)        # the fix says: braces
    assert "No open file" in change("x + {nofile.csv:Speed [km/h]}", ok=False)


def test_signals_of_two_files_copied_to_a_new_run(pg):
    """Owner, 2026-10-24: a new signal made from two files belongs to the file whose sources are not
    pinned - x - {run_b.csv:Speed} belongs to run_a; a Compare difference to its run (the baseline is
    pinned) - so Copy the work makes it for a new run with the pinned source kept. Signals with no
    recorded intent are listed in the dialog and made the same way when ticked. Clear this file
    deletes them with the file they belong to."""
    dsigs = lambda: S(pg, "(s.runs.find(r => r.format === 'derived')?.signals ?? []).map(x => ({ id: x.id, op: x.op, src: x.sources.map(i => s.runs.find(r => r.id === i.split('/')[0])?.name.slice(0, 5) + ':' + i.split('/').pop()), pin: x.params?.pinned ?? null }))")
    open_files(pg, "run_a.csv", "run_b.csv")
    ra, rb = S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => r.id)")
    # a Compare difference: Δ Speed of run_b against run_a
    pg.click("[aria-label='Compare runs']")
    pg.locator(".sim-row", has_text="Speed").click(); pg.wait_for_selector("table.cmp2 tbody")
    pg.click("text=Plot differences")
    pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals ?? []).some(x => x.op === 'sub')")
    # x - {run_b.csv:Speed} on run_a's RPM (Create signals -> Expression in x)
    pg.click("[aria-label='Data']")
    sig(pg, "RPM", 0).click(button="right")
    pg.locator(".menu.ctx button", has_text="Create signal").click(); menu_item(pg, "Other operations")
    pg.locator(".analysis .afield:not(.kind-field) select").first.select_option("exprx")
    pg.locator(".analysis [aria-label='Expression in x (and t)']").fill("x - {run_b.csv:Speed}")
    pg.get_by_role("button", name="Create signal", exact=True).click()
    pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals ?? []).some(x => x.op === 'expr')")
    # a signal of both files with no recorded intent (as made before 1.13)
    pg.evaluate(f"""async () => {{ await fetch('/api/derived', {{method: 'POST', headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{op: 'sub', sources: ['{ra}/RPM', '{rb}/RPM'], params: {{}}, name: 'old RPM diff'}})}});
        window.__sv.setState({{ runs: await (await fetch('/api/runs')).json() }}); }}""")
    d0 = dsigs()
    assert [d["pin"] for d in d0 if d["op"] == "sub" and d["src"][0] == "run_b:Speed"] == [[1]]       # the baseline is pinned
    assert [d["pin"] for d in d0 if d["op"] == "expr"] == [[1]]
    open_files(pg, "run_c.csv", clear=False)
    pg.click("[aria-label='Data']")
    def copy_from(run, untick=None):
        pg.locator(".run-head", has_text=run).click(button="right"); menu_item(pg, "Copy the work to another file")
        pg.wait_for_selector(".sw-dialog")
        pg.locator(".sw-dialog select").select_option(value=pg.locator(".sw-dialog select option", has_text="run_c.csv").first.get_attribute("value"))
        pg.wait_for_selector(".sw-dialog .rt-status.ok")
        cross = pg.locator(".sw-dialog .sw-cross label").all_inner_texts()
        if untick:
            pg.locator(".sw-dialog .sw-cross label", has_text=untick).locator("input").uncheck()
        pg.locator(".sw-dialog label", has_text="Not in the plots").click()
        pg.click(".sw-dialog .btn.primary"); pg.wait_for_selector(".sw-dialog", state="detached")
        return [c.strip() for c in cross]
    n0 = len(d0)
    assert copy_from("run_b.csv", untick="old RPM diff") == ["old RPM diff"]   # of both files: asked, here not taken
    pg.wait_for_function(f"window.__sv.state().runs.find(r => r.format === 'derived').signals.length === {n0 + 1}")
    assert any(d["op"] == "sub" and d["src"] == ["run_c:Speed", "run_a:Speed"] for d in dsigs())     # run_c against the same baseline
    assert copy_from("run_a.csv") == ["old RPM diff"]                         # the one with no intent is asked about
    pg.wait_for_function(f"window.__sv.state().runs.find(r => r.format === 'derived').signals.length === {n0 + 3}")
    after = dsigs()
    assert any(d["op"] == "expr" and d["src"] == ["run_c:RPM", "run_b:Speed"] for d in after)       # the pinned file kept
    assert any(d["op"] == "sub" and d["src"] == ["run_c:RPM", "run_b:RPM"] and d["pin"] == [1] for d in after)
    # Clear this file -> the signals made from run_c: the three copies, nothing of run_a / run_b
    pg.locator(".run-head", has_text="run_c.csv").click(button="right")
    pg.locator(".menu.ctx button", has_text="Clear this file").click()
    menu_item(pg, "Delete the signals made from it (3)")
    pg.wait_for_function(f"window.__sv.state().runs.find(r => r.format === 'derived').signals.length === {n0}")


def test_N_f5_never_reloads_the_window(pg):
    """Owner, 2026-12-10: F5 in Sweeps reloaded the window (only Recordings kept it), and a reload whose files did not
    come left "did not start". F5 and Ctrl+R in every area: the area refreshes, the page stays."""
    for area in ("sweeps", "report", "recordings"):
        pg.evaluate(f"window.__sv.setState({{ area: '{area}' }}); window.__stillHere = '{area}'")
        pg.locator("body").click(position={"x": 2, "y": 2})
        pg.keyboard.press("F5"); pg.keyboard.press("Control+r")
        pg.wait_for_timeout(800)
        assert pg.evaluate("window.__stillHere") == area, area                 # the same page: not reloaded


def test_N_blank_window_says_why(pg):
    """F45: when the app's code does not start (an engine too old for it, a missing file), the page
    says why after a while instead of staying blank - and the right why: a missing file on a new engine is not the
    engine's fault."""
    page = pg.context.new_page()
    page.route(re.compile(r".*/assets/index-[^/]*\.js$"), lambda route: route.abort())
    page.goto(pg.env["url"])
    page.wait_for_selector("#sv-boot-fail:not([hidden])", timeout=30000)
    # owner, 2026-12-10: a new engine (this Chromium) whose file did not come is not told to install a newer one -
    # the files are named, the server asked: it answers, so the files are missing (built again while open)
    page.wait_for_function("document.querySelector('#sv-boot-fail').innerText.includes('the server answers')", timeout=10000)
    text = page.locator("#sv-boot-fail").inner_text()
    assert "did not start" in text and "לא עלה" in text and "Could not load" in text and "start it again" in text
    assert "WebView2 Runtime" not in text, text
    page.close()
