"""The owner, 2026-12-27: the attitude view shows the map's own vehicles - the same model, kind and colour, and one look in both; a fall that was
worked out has no angles and is not there."""
import os

from test_features import env, open_files  # noqa: F401
from test_no_flat_map import gl  # noqa: F401
from test_pair_side_by_side import _two

SHOWN = "(window.__svAttitude || []).map((x) => [x.id, x.kind, x.solid])"


def test_the_maps_vehicles_in_the_attitude_view(gl, env):                    # noqa: F811
    _two(gl, env)
    gl.evaluate("""() => { const st = window.__sv.state(); st.commit((ws) => { const p = ws.tabs[0].plots[0], a = p.objects[0];
        a.kind = 'aircraft'; p.objects[1].kind = 'drone'; p.objects[1].kindSet = true;
        p.objects.push({ ...a, id: 'a-fall-1', name: 'a to the ground', roll: null, pitch: null, yaw: null }); return ws; }); }""")
    gl.locator(".plot .plot-more").first.click()
    gl.get_by_text("Attitudes in one place").first.click()
    gl.wait_for_selector(".att-view")
    gl.wait_for_function(f"JSON.stringify({SHOWN}) === JSON.stringify([['a', 'aircraft', true], ['b', 'drone', true]])", timeout=30000)
    painted = "(() => { const c = document.querySelector('.att-gl'), g = c.getContext('webgl2'), b = new Uint8Array(c.width * c.height * 4); g.readPixels(0, 0, c.width, c.height, g.RGBA, g.UNSIGNED_BYTE, b); let n = 0; for (let i = 3; i < b.length; i += 4) if (b[i]) n++; return n / (c.width * c.height); })()"
    assert gl.evaluate(painted) > 0.02
    assert gl.locator(".att-use-map").count() == 0                           # the fall is not offered either
    # one look in both: changed on the map, it is changed here
    gl.evaluate("""() => { const s = window.__sv.state(), p = s.ws.tabs[0].plots[0]; window.__sv.setState({ objectDialog: { plotId: p.id, objectId: 'b' } }); }""")
    gl.locator(".obj-dialog .obj-kind", has_text="Missile").click()
    gl.locator(".obj-dialog .btn.primary").click()
    gl.wait_for_function(f"JSON.stringify({SHOWN}[1]) === JSON.stringify(['b', 'missile', true])", timeout=30000)
    if os.environ.get("SV_SHOTS"):
        gl.wait_for_timeout(1500); gl.screenshot(path=os.path.join(os.environ["SV_SHOTS"], "attitude.png"))


def test_with_no_webgl_2_the_outlines_stay(gl, env):                         # noqa: F811
    gl.evaluate("() => { const f = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (k, ...a) { return k === 'webgl2' && this.classList.contains('att-gl') ? null : f.call(this, k, ...a); }; }")
    _two(gl, env)
    gl.evaluate("() => window.__sv.state().commit((ws) => { ws.tabs[0].plots[0].mode = 'att'; return ws; })")
    gl.wait_for_function(f"{SHOWN}.length === 2 && {SHOWN}.every((x) => !x[2])", timeout=30000)
    gl.wait_for_selector(".att-table")
