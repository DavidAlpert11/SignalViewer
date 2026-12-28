"""MENU-1 (owner, 2026-12-27: "right-click on the map does not close when you just click on the map, only with Esc"): a right-click menu, the map's
Tools and its Map layers close at a press anywhere outside them - on the 3D map too (Cesium swallows the browser's mousedown): a click, a drag,
the wheel - and with Esc. The press goes on to the map as it always did, and nothing more."""
import os

import pytest

from test_features import S, env, goto_folder, open_files, pg, save_as, sig  # noqa: F401
from test_map_outcomes import _flight
from test_no_flat_map import _objects, gl  # noqa: F401

SHOTS = os.environ.get("SV_SHOTS")
CAM = "(() => { const c = window.__svGlobe.widget.camera; return [c.position.x, c.position.y, c.position.z, c.heading, c.pitch].map((v) => +v.toFixed(3)).join(); })()"
OPEN = {
    "menu": (".menu.ctx", lambda pg, x, y: pg.mouse.click(x, y, button="right")),
    "tools": (".map-more-pop", lambda pg, x, y: pg.locator(".map-more-btn").click()),
    "layers": (".map-layers-pop", lambda pg, x, y: pg.locator(".map-layers-btn").click()),
}


@pytest.fixture()
def globe(gl, env):                                                            # noqa: F811
    _flight(env, "menus.csv")
    open_files(gl, "menus.csv")
    _objects(gl, "menus", {"uav": {"lat": "uav.lat", "lon": "uav.lon", "alt": "uav.alt", "kind": "uav"}})
    gl.wait_for_timeout(3000)                                                  # (the camera's way to the track is over)
    b = gl.locator(".globe3d-host").bounding_box()
    # the lower half of the map, to the start side: nothing of the three opens over it
    return gl, b["x"] + b["width"] * 0.3, b["y"] + b["height"] * 0.8


def _press(gl, how, x, y):                                                     # noqa: F811
    gl.mouse.move(x, y)
    if how == "click":
        gl.mouse.click(x, y)
    elif how == "drag":
        gl.mouse.down(); gl.mouse.move(x + 60, y - 20, steps=4); gl.mouse.up()
    elif how == "wheel":
        gl.mouse.wheel(0, -200)
    else:
        gl.keyboard.press("Escape")


@pytest.mark.parametrize("what", list(OPEN))
def test_a_press_on_the_map_closes_it(globe, what):
    gl, x, y = globe                                                           # noqa: F811
    pop, opens = OPEN[what]
    left_open = []
    for how in ("click", "drag", "wheel", "Escape"):
        # opened well above the press: the menu itself is not under it
        opens(gl, x + 200, y - 250)
        gl.locator(pop).first.wait_for()
        if SHOTS and how == "click":
            gl.screenshot(path=os.path.join(SHOTS, f"close_{what}_open.png"))
        cam, objs = gl.evaluate(CAM), S(gl, "JSON.stringify(s.ws)")
        _press(gl, how, x, y)
        try:
            gl.locator(pop).first.wait_for(state="detached", timeout=3000)
        except Exception:                                                      # noqa: BLE001
            left_open.append(how)
            gl.keyboard.press("Escape")
            gl.locator(pop).first.wait_for(state="detached")
        if how in ("click", "Escape"):                                         # closing it moves nothing and chooses nothing
            assert gl.evaluate(CAM) == cam and S(gl, "JSON.stringify(s.ws)") == objs, how
        elif how == "drag":                                                    # the drag is the map's, as with nothing open
            gl.wait_for_function(f"({CAM}) !== '{cam}'", timeout=15000)
        gl.wait_for_timeout(600)
    assert left_open == []


def test_a_press_inside_leaves_it_and_its_button_closes_it(globe):
    gl, x, y = globe                                                           # noqa: F811
    for what in ("tools", "layers"):
        pop, opens = OPEN[what]
        opens(gl, x, y)
        box = gl.locator(pop).first
        box.wait_for()
        b = box.bounding_box()
        gl.mouse.click(b["x"] + 3, b["y"] + 3)                                 # its edge: nothing is there
        gl.wait_for_timeout(200)
        assert box.count() == 1, what
        opens(gl, x, y)                                                        # its own button: closed, not closed and opened again
        gl.wait_for_timeout(300)
        assert gl.locator(pop).count() == 0, what
    # the wheel inside a list scrolls it
    OPEN["layers"][1](gl, x, y)
    gl.locator(".map-layers-pop").hover()
    gl.mouse.wheel(0, 100)
    gl.wait_for_timeout(300)
    assert gl.locator(".map-layers-pop").count() == 1
    # one at a time: Tools closes the layers, and Esc closes what is left
    gl.locator(".map-more-btn").click()
    gl.locator(".map-more-pop").wait_for()
    assert gl.locator(".map-layers-pop").count() == 0


def test_the_other_lists_close_by_the_same_press(pg):                          # noqa: F811
    """What closed on the browser's mousedown closes on the press now: beside it, not inside it, and its own button shuts it."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed", 0).click()
    b = pg.locator(".plot").first.bounding_box()
    away = (b["x"] + b["width"] * 0.6, b["y"] + b["height"] * 0.8)
    btn, box = pg.locator(".layout-btn"), pg.locator(".gridpick")
    btn.click(); box.wait_for()
    btn.click()
    pg.wait_for_timeout(200)
    assert box.count() == 0                                                    # not closed by the press and opened by the click
    btn.click(); box.wait_for()
    pg.mouse.click(*away)
    box.wait_for(state="detached")
    btn.click(); box.wait_for()
    pg.keyboard.press("Escape")
    box.wait_for(state="detached")
    pg.evaluate("window.__sv.setState({ liveMenuOpen: true })")
    live = pg.locator(".live-pop")
    live.wait_for()
    live.locator("h3").first.click()
    assert live.count() == 1
    pg.mouse.click(*away)
    live.wait_for(state="detached")
    # a menu inside a dialog: a press in the dialog closes the menu, never the dialog; so does Esc
    pg.evaluate("window.__sv.setState({ settingsOpen: true })")
    dlg = pg.locator(".dialog.settings")
    dlg.wait_for()
    for close in (lambda: dlg.locator(".dialog-head").click(), lambda: pg.keyboard.press("Escape")):
        pg.evaluate("window.__sv.setState({ menu: { x: 500, y: 300, items: [{ label: 'One', run: () => {} }] } })")
        pg.locator(".menu.ctx").wait_for()
        close()
        pg.locator(".menu.ctx").wait_for(state="detached")
        assert dlg.count() == 1
