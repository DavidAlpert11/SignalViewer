"""A track never disappears on the map without a word (M3, 2027-01-01): the report's example, whose heights begin at 0 where the ground is 34 m. What does not fit
the ground is dashed and said, a press goes to the worst place; what a hill only stands before is a thin plain line; the picture and the other language say it too.

    python -m pytest tests/e2e/test_map_under_ground.py -q
"""
import os
import re

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain, until  # noqa: E402
from test_features import camera_rests, env, frames, map_drawn, pg, save_as, set_language  # noqa: E402,F401

DEMO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "report_demo", "mission_ref.csv"))
# the lines the ground hides, as they are drawn now: how many points of each, dashed or plain, and how each is tested against what stands there
HIDDEN = """(() => { const { widget: w, Cesium: C } = window.__svGlobe, out = []; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
  if (p instanceof C.PolylineCollection) for (let k = 0; k < p.length; k++) { const L = p.get(k); if (L.material.type !== 'SvTrack' || L.material.translucent !== false || !L.show) continue;
    out.push({ dashed: L.material.uniforms.dash.y > 1, n: L.positions.length, func: p._opaqueRS.depthTest.func, mask: p._opaqueRS.depthMask, colour: L.material.uniforms.color.toCssHexString().slice(0, 7), at: i }); } } return out; })()"""
DASHED, THIN = f"{HIDDEN}.filter((x) => x.dashed)", f"{HIDDEN}.filter((x) => !x.dashed)"
LINE = re.compile(r"(\\d+) % of sim is under the ground we know \\(a grid of 139 m\\), by up to (\\d+) m".replace("\\\\", "\\"))


@pytest.fixture()
def demo(pg):
    pg.evaluate("""async (f) => { await fetch('/api/files/open', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ paths: [f] }) }); }""", DEMO)
    pg.reload()
    pg.wait_for_function("window.__sv?.state().runs.some((r) => r.name === 'mission_ref.csv')", timeout=30000)
    pg.evaluate("""() => { const s = window.__sv.state(), r = s.runs.find((x) => x.name === 'mission_ref.csv').id, ws = structuredClone(s.ws), p = ws.tabs[0].plots[0];
      const id = (k) => s.runs.find((x) => x.id === r).signals.find((x) => x.id.startsWith(`${r}/sim.${k}`)).id;
      Object.assign(p, { mode: '3d', signals: [], relHidden: true, objects: [{ id: 'o', name: 'sim', kind: 'uav', kindSet: true, color: '#1F6FC5', lat: id('lat'), lon: id('lon'), alt: id('alt') }], primaryObject: 'o' });
      window.__sv.setState({ ws }); }""")
    map_drawn(pg, "sim")
    return pg


def test_what_the_ground_hides_is_drawn_and_what_does_not_fit_is_said(demo):
    pg, line = demo, demo.locator(".ground-under")
    line.wait_for(timeout=60000)
    share, by = (int(x) for x in LINE.fullmatch(plain(line.inner_text())).groups())
    assert 15 <= share <= 21 and 32 <= by <= 36
    until(pg, 60000, dashed=f"{DASHED}.length === 1", thin=f"{THIN}.length >= 1")
    (dash,), thin = pg.evaluate(DASHED), pg.evaluate(THIN)
    # before everything but the ground, with no depth of their own: dashed whatever stands there (519: always), plain only behind something (516: greater)
    assert dash["func"] == 519 and {x["func"] for x in thin} == {516} and not any(x["mask"] for x in [dash, *thin])
    assert {x["colour"] for x in [dash, *thin]} == {"#1f6fc5"}
    first = pg.evaluate("""(() => { const { widget: w, Cesium: C } = window.__svGlobe; for (let i = 0; ; i++) { const p = w.scene.primitives.get(i);
      if (p instanceof C.Model || (p instanceof C.PolylineCollection && p.length && p.get(0).material.type === 'SvTrack' && p.get(0).material.translucent !== false)) return i; } })()""")
    assert max(x["at"] for x in [dash, *thin]) < first                           # (nor the vehicle, nor the track itself, hides it)

    # a press: to the worst place
    line.click()
    camera_rests(pg)
    far = pg.evaluate("""() => { const { widget: w, Cesium: C } = window.__svGlobe, c = w.camera.positionCartographic; return [C.Math.toDegrees(c.latitude), C.Math.toDegrees(c.longitude), c.height]; }""")
    assert abs(far[0] - 32.107) < 0.02 and abs(far[1] - 34.805) < 0.02 and far[2] < 1500

    # from above too, and as much of it as a playback shows: at 100 s nothing of the end is there, at 290 s it is
    pg.locator(".g3-cam-above").click()
    camera_rests(pg)
    assert len(pg.evaluate(DASHED)) == 1
    pg.evaluate("window.__sv.setState((s) => { const ws = structuredClone(s.ws); ws.tabs[0].plots[0].tail = 1e9; return { ws, cursor: { ...s.cursor, on: true, t1: 100 } }; })")
    until(pg, 20000, not_yet=f"{DASHED}.length === 0", some=f"{THIN}.length >= 1")
    pg.evaluate("window.__sv.setState((s) => ({ cursor: { ...s.cursor, t1: 270 } }))")
    until(pg, 20000, some=f"{DASHED}.length === 1")
    some = pg.evaluate(DASHED)[0]["n"]
    pg.evaluate("window.__sv.setState((s) => ({ cursor: { ...s.cursor, t1: 299 } }))")
    until(pg, 20000, more=f"{DASHED}[0]?.n > {some}")

    # coloured by a state: each dash in its own colour
    pg.evaluate("""window.__sv.setState((s) => { const ws = structuredClone(s.ws), o = ws.tabs[0].plots[0].objects[0]; o.trackColor = 'state'; o.colorSig = o.lat.replace(/sim\\.lat.*/, 'mission.phase');
      delete ws.tabs[0].plots[0].tail; return { ws, cursor: { ...s.cursor, on: false } }; })""")
    until(pg, 60000, coloured=f"new Set({DASHED}.map((x) => x.colour)).size >= 2", none_of_it=f"!{DASHED}.some((x) => x.colour === '#1f6fc5')")

    set_language(pg, "he")
    line.wait_for()
    assert re.fullmatch(r"\\d+% מ־sim מתחת לקרקע שידועה לנו \\(רשת של 139 מ׳\\), עד \\d+ מ׳".replace("\\\\", "\\"), plain(line.inner_text())), line.inner_text()


def test_the_saved_picture_says_it_and_a_cesium_without_the_field_draws_as_before(demo):
    pg = demo
    pg.locator(".ground-under").wait_for(timeout=60000)
    # the picture's own words (sky.ts withSky writes them on the canvas that is saved)
    pg.evaluate("""() => { window.__words = []; const f = CanvasRenderingContext2D.prototype.fillText; CanvasRenderingContext2D.prototype.fillText = function (t, ...a) { window.__words.push(String(t)); return f.call(this, t, ...a); }; }""")
    plot = pg.locator(".plot", has=pg.locator(".globe3d")).first
    plot.locator(".plot-more").click()
    pg.locator(".menu.ctx button", has_text="Save / export").hover()
    pg.locator(".menu.ctx.sub button", has_text="(PNG)").first.click()
    save = pg.locator(".dialog")
    save.wait_for()
    save_as(pg, "under.png")
    until(pg, 30000, written="window.__sv.state().toasts.some((x) => x.text.includes('under.png'))")
    assert os.path.getsize(os.path.join(pg.env["out"], "under.png")) > 20_000
    assert any("under the ground we know" in plain(x) for x in pg.evaluate("window.__words")), pg.evaluate("window.__words")[-5:]

    # a later Cesium whose lines no longer take a render state of ours: no faint lines, the whole track as before, and nothing throws (pg: no page error)
    until(pg, 30000, drawn=f"{DASHED}.length === 1")
    pg.evaluate("""() => { const P = window.__svGlobe.Cesium.PolylineCollection.prototype; Object.defineProperty(P, '_opaqueRS', { configurable: true, get() { return undefined; }, set() {} });
      window.__sv.setState((s) => { const ws = structuredClone(s.ws); ws.tabs[0].plots[0].objects[0].name = 'again'; return { ws }; }); }""")
    map_drawn(pg, "again")
    until(pg, 30000, none=f"{HIDDEN}.length === 0", whole="""(() => { const { widget: w, Cesium: C } = window.__svGlobe; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
      if (p instanceof C.PolylineCollection) for (let k = 0; k < p.length; k++) if (p.get(k).material.type === 'SvTrack' && p.get(k).show && p.get(k).positions.length > 50) return true; } return false; })()""")
    assert pg.locator(".ground-under").count() == 1                                  # it is still said


def test_in_a_live_recording_what_was_said_of_other_heights_is_forgotten(demo):
    pg, line = demo, demo.locator(".ground-under")
    line.wait_for(timeout=60000)
    held = []
    pg.route("**/api/track_heights", lambda r: held.append(r))                    # (the answers wait until they are let go: the order is ours)
    asked = lambda r: r.url.endswith("/api/track_heights") and r.post_data_json["objects"][0]["altRef"] == "agl"          # noqa: E731
    with pg.expect_request(asked, timeout=20000):
        pg.evaluate("window.__sv.setState({ streaming: true, liveLastData: Date.now() })")
        pg.evaluate("window.__sv.setState((s) => { const ws = structuredClone(s.ws); ws.tabs[0].plots[0].objects[0].altRef = 'agl'; return { ws }; })")
        line.wait_for(state="detached", timeout=10000)                            # at once: not after the answer, which waits for the recording to rest
    with pg.expect_request(asked, timeout=20000):                                 # once more when it has ended
        pg.evaluate("window.__sv.setState({ streaming: false })")
    frames(pg)
    assert line.count() == 0                                                      # no answer yet: what was said of the other heights does not come back
    with pg.expect_response("**/api/track_heights", timeout=20000):
        for r in held:
            r.continue_()
        pg.unroute("**/api/track_heights")
    until(pg, 20000, no_dash=f"{DASHED}.length === 0")
    assert line.count() == 0
