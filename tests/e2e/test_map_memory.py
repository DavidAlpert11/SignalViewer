"""2026-11-16 (Out of Memory and "Fragment shader failed to compile" on the owner's PC): a closed map gives its
WebGL context back, opening and closing a map many times keeps the page's memory flat, and a failed render of
the 3D view falls back to its light mode, then to the still picture - never Cesium's dead dialog.

    python -m pytest tests/e2e/test_map_memory.py -q
Measured with tools/measure_maps.py (its probe counts the contexts and widgets in the page).
"""
import os
import sys
import time

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import empty_start  # noqa: E402
from test_features import env, open_example  # noqa: E402,F401

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
from heap_holders import holders  # noqa: E402
from measure_maps import HARDWARE_GL, PROBE  # noqa: E402

# what is asked of the server and not answered yet (its long poll aside); `__svLate`: the answers an opening goes on from come so many ms later
ASKED = """(() => { const f = window.fetch; window.__svAsked = 0; window.__svAskedAt = 0; window.__svLate = 0;
  window.fetch = async (...a) => { const u = new URL(a[0] instanceof Request ? a[0].url : a[0], location.href).pathname; if (u === '/api/push/events') return f(...a);
    window.__svAsked++;
    try { if (window.__svLate && /^\\/api\\/(terrain\\/online|objects\\/drawn|sparks|data|outcomes|track_heights|runs\\/.+\\/(overview|line|moving))$/.test(u)) await new Promise((r) => setTimeout(r, window.__svLate)); return await f(...a); }
    finally { window.__svAsked--; window.__svAskedAt = performance.now(); } }; })();"""

DRAW_BUDGET_S = 90          # software WebGL on a busy CI machine; ~2-5 s here, 1-2 s with a graphics card


def _page(env, gl_browser, full):
    ctx = gl_browser.new_context(viewport={"width": 1440, "height": 900}, locale="en-US")
    ctx.add_init_script(PROBE)
    ctx.add_init_script(ASKED)
    if full:
        ctx.add_init_script(HARDWARE_GL)
    for f in ("autosave.json", "ui_settings.json"):
        p = os.path.join(env["home"], ".signalviewer", f)
        if os.path.exists(p):
            os.remove(p)
    empty_start(env["home"])
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(env["url"])
    pg.wait_for_selector(".ex-card")
    return ctx, pg, errors


def _close_files(pg):
    pg.evaluate("""async () => { for (const r of await (await fetch('/api/runs')).json())
      if (r.format !== 'derived') await fetch('/api/runs/' + r.id, { method: 'DELETE' });
      window.__sv.setState({ runs: [] }); }""")
    # never wait_for_selector here: it hands back the element, and each handle kept a whole closed start screen alive (0.3 MB
    # of the measured rise was the test's own - a heap snapshot's "DevTools console" root)
    pg.wait_for_function("!!document.querySelector('.ex-card')")


def _open_map(pg, ex):
    t0 = time.time()
    open_example(pg, ex)
    pg.wait_for_function("() => { const g = window.__svGlobe; return !!g && !g.widget.isDestroyed() && g.widget.scene.globe.tilesLoaded; }",
                         timeout=DRAW_BUDGET_S * 1000, polling=200)
    return time.time() - t0


def _whole(pg):
    """The opening came to its end: everything it asked for is answered and nothing more was asked for a second (one answer asks the next)."""
    pg.wait_for_function("""() => { const s = window.__sv.state(); return s.busy === 0 && !s.starting && !document.querySelector('.job')
      && window.__svAsked === 0 && performance.now() - window.__svAskedAt > 1000 && window.__svGlobe.widget.scene.globe.tilesLoaded; }""", timeout=DRAW_BUDGET_S * 1000, polling=200)


def _heap_mb(cdp):
    cdp.send("HeapProfiler.collectGarbage")
    return next(m["value"] for m in cdp.send("Performance.getMetrics")["metrics"] if m["name"] == "JSHeapUsedSize") / 2**20


@pytest.mark.parametrize("full", [False, True], ids=["light", "full"])
def test_opening_and_closing_a_map_keeps_memory_flat(env, gl_browser, full):
    """Six openings of the maps: each closed map's WebGL context is lost at once (before the fix every one stayed
    alive until the browser's limit of 16 - ~50 MB each in software, framebuffers and shadow maps on a GPU)."""
    ctx, pg, errors = _page(env, gl_browser, full)
    cdp = ctx.new_cdp_session(pg)
    cdp.send("Performance.enable")
    heaps = []
    # the third is closed before its vehicles' models came (2027-01-01, red once on GitHub): what Cesium keeps of the last map with a model
    # and of the last map drawn are two then, and a third one - the day's first, by what the browser keeps of its camera - was one too many
    late: list = []
    pg.route("**/models/*.glb", lambda r: late.append(r) if i == 2 else r.continue_())
    # EX: two examples that open on a map - the CAN bus' drive (Help -> Examples) and the flight log's card
    for i, ex in enumerate(["canBus", "ardupilot", "canBus", "ardupilot", "canBus", "ardupilot"]):
        # what the others are measured against is an example opened to its end: the ground alone stood first on a slow machine, the map was
        # closed before the rest was ever drawn, and that rest (its programs' text, compiled code) came in a later opening as a rise of 9 MB.
        # Forced here - the first two are answered late - and the rest are closed as soon as their ground stands
        pg.evaluate("(ms) => { window.__svLate = ms; }", 6000 if i < 2 else 0)
        took = _open_map(pg, ex)
        assert took < DRAW_BUDGET_S
        on = pg.evaluate("window.__svProbe()")
        # one view; its postRender listeners do not pile up (4 since FI 5b: the names of the map follow the camera; 5: the scale, seen from above;
        # one more in the full mode since MAP-1: how fast the pictures come, globe/ease.ts)
        assert on["widgets"] == 1 and on["post"] <= (6 if full else 5), on
        if full and i == 0:
            assert pg.evaluate("window.__svGlobe.widget.scene.globe.enableLighting")   # the full mode really ran
        if i < 2:
            _whole(pg)
        _close_files(pg)
        assert bool(late) == (i == 2), i                            # (the moment really came)
        while late:
            late.pop().continue_()
        heaps.append(_heap_mb(cdp))
        after = pg.evaluate("window.__svProbe()")
        assert after["widgets"] == 0 and after["gl"] == 0, after    # no context left alive once the map is closed
        # ... nor kept, though lost, by a cache or a timer (a grid's index buffers, the 20 s wait for the ground): the last
        # one or two only - Cesium's own scratch objects, the browser
        # (the landscape's tiles that were on their way are drawn to the end by the server: what waits for them goes with the last)
        end = time.time() + 90
        while pg.evaluate("window.__svProbe()")["glHeld"] > 2 and time.time() < end:
            pg.wait_for_timeout(500)
            _heap_mb(cdp)
        held = pg.evaluate("window.__svProbe()")["glHeld"]
        assert held <= 2, "\n".join([f"opening {i}: {held} closed maps still held, by", *holders(cdp)])
    # the JS heap flat after the first opening. What still rises (1.5 - 3 MB, falling off) is compiled code and the browser's
    # record of the page's requests; it was 4 - 15 while a closed map was held for 20 s by a timer
    assert heaps[-1] - heaps[1] < 8, heaps                          # the JS heap flat after the first opening
    assert not errors, errors
    ctx.close()


BREAK_RENDER = """() => { const w = window.__svGlobe.widget;     // a primitive whose update throws: Cesium's render fails
  w.scene.primitives.add({ update() { throw new Error('Fragment shader failed to compile (test)'); }, isDestroyed: () => false, destroy() {} });
  w.scene.requestRender(); }"""


def test_a_failed_render_falls_back_to_light_then_the_picture(env, gl_browser):
    """Full mode fails -> the 3D view is made again in the light mode (the badge says so); the light mode fails ->
    the still picture with its reason. Cesium's error panel is never shown, the old view's context is lost."""
    ctx, pg, errors = _page(env, gl_browser, True)
    _open_map(pg, "canBus")
    assert pg.evaluate("window.__svGlobe.widget.scene.globe.enableLighting")          # full mode
    pg.evaluate(BREAK_RENDER)
    pg.wait_for_function("() => { const g = window.__svGlobe; return !!g && !g.widget.isDestroyed() && !g.widget.scene.globe.enableLighting; }",
                         timeout=DRAW_BUDGET_S * 1000)
    pg.wait_for_selector(".globe3d.light-mode")
    assert pg.locator(".cesium-widget-errorPanel").count() == 0
    assert pg.evaluate("window.__svProbe()")["widgets"] == 1
    pg.evaluate(BREAK_RENDER)
    pg.wait_for_selector(".map-still-why", timeout=30000)
    pg.wait_for_function("document.querySelector('.map-still img')?.naturalWidth > 0", timeout=60000)
    assert pg.locator(".cesium-widget-errorPanel").count() == 0
    assert pg.evaluate("window.__svProbe()")["gl"] == 0                               # both 3D views' contexts given back
    assert not errors, errors
    ctx.close()
