"""The story of what stands open: a right-click menu, the map's Tools and its layers, the small lists of the bars and a menu inside a dialog
close at a press anywhere outside them and with Esc - on the 3D map too (it swallows the browser's mousedown) - and the press goes on to the
map as it always did, and nothing more (MENU-1; owner, 2026-12-27: "right-click on the map does not close when you just click on the map").

    python -m pytest tests/e2e/test_story_menus_close.py -q             (how a story is built: stories.py)
"""
import pytest

pytest.importorskip("playwright.sync_api")
from stories import Story, env, pg  # noqa: E402,F401
from test_features import S, open_files, sig  # noqa: E402
from test_map_outcomes import _flight  # noqa: E402
from test_no_flat_map import _objects, gl  # noqa: E402,F401

CAM = "(() => { const c = window.__svGlobe.widget.camera; return [c.position.x, c.position.y, c.position.z, c.heading, c.pitch].map((v) => +v.toFixed(3)).join(); })()"


def test_what_stands_open_closes_at_a_press_outside(gl, subtests):             # noqa: F811
    story, pg = Story(gl, subtests), gl                                        # noqa: F811
    menu, tools, layers = ".menu.ctx", ".map-more-pop", ".map-layers-pop"
    opens = {menu: lambda x, y: pg.mouse.click(x, y, button="right"), tools: lambda x, y: pg.locator(".map-more-btn").click(),
             layers: lambda x, y: pg.locator(".map-layers-btn").click()}
    gone = lambda pop: pg.locator(pop).first.wait_for(state="detached", timeout=3000)       # noqa: E731

    def globe():
        _flight(pg.env, "menus.csv")
        open_files(pg, "menus.csv")
        _objects(pg, "menus", {"uav": {"lat": "uav.lat", "lon": "uav.lon", "alt": "uav.alt", "kind": "uav"}})
        pg.wait_for_timeout(3000)                                              # (the camera's way to the track is over)
    story.opens("the 3D map", globe)

    def place():
        """The lower half of the map, to the start side: nothing of the three opens over it."""
        b = pg.locator(".globe3d-host").bounding_box()
        return b["x"] + b["width"] * 0.3, b["y"] + b["height"] * 0.8

    def press(how, x, y):
        pg.mouse.move(x, y)
        if how == "a click":
            pg.mouse.click(x, y)
        elif how == "a drag":
            pg.mouse.down(); pg.mouse.move(x + 60, y - 20, steps=4); pg.mouse.up()
        elif how == "the wheel":
            pg.mouse.wheel(0, -200)
        else:
            pg.keyboard.press("Escape")

    def closes(pop, how):
        x, y = place()
        opens[pop](x + 200, y - 250)                                           # opened well above the press: the menu itself is not under it
        pg.locator(pop).first.wait_for()
        cam, ws = pg.evaluate(CAM), S(pg, "JSON.stringify(s.ws)")
        press(how, x, y)
        gone(pop)
        if how in ("a click", "Esc"):                                          # closing it moves nothing and chooses nothing
            assert pg.evaluate(CAM) == cam and S(pg, "JSON.stringify(s.ws)") == ws
        elif how == "a drag":                                                  # the drag is the map's, as with nothing open
            pg.wait_for_function(f"({CAM}) !== '{cam}'", timeout=15000)
        pg.wait_for_timeout(600)
    for pop, name in ((menu, "the right-click menu"), (tools, "Tools"), (layers, "the layers")):
        for how in ("a click", "a drag", "the wheel", "Esc"):
            story.check(f"{name}: {how} on the map closes it")(lambda pop=pop, how=how: closes(pop, how))

    @story.check("a press inside leaves it, its own button closes it, the wheel scrolls it, one is open at a time")
    def _():
        for pop in (tools, layers):
            opens[pop](0, 0)
            box = pg.locator(pop).first
            box.wait_for()
            b = box.bounding_box()
            pg.mouse.click(b["x"] + 3, b["y"] + 3)                             # its edge: nothing is there
            pg.wait_for_timeout(200)
            assert box.count() == 1, pop
            opens[pop](0, 0)                                                   # closed, not closed and opened again
            pg.wait_for_timeout(300)
            assert pg.locator(pop).count() == 0, pop
        opens[layers](0, 0)
        pg.locator(layers).hover()
        pg.mouse.wheel(0, 100)
        pg.wait_for_timeout(300)
        assert pg.locator(layers).count() == 1
        opens[tools](0, 0)
        pg.locator(tools).wait_for()
        assert pg.locator(layers).count() == 0

    def plot():
        open_files(pg, "run_a.csv")
        sig(pg, "Speed", 0).click()
    story.opens("a plot", plot)

    def away():
        b = pg.locator(".plot").first.bounding_box()
        pg.mouse.click(b["x"] + b["width"] * 0.6, b["y"] + b["height"] * 0.8)

    @story.check("the layouts: closed by their button, by a press beside, by Esc")
    def _():
        btn, box = pg.locator(".layout-btn"), pg.locator(".gridpick")
        btn.click(); box.wait_for()
        btn.click()
        pg.wait_for_timeout(200)
        assert box.count() == 0                                                # not closed by the press and opened by the click
        for close in (away, lambda: pg.keyboard.press("Escape")):
            btn.click(); box.wait_for()
            close()
            box.wait_for(state="detached")

    @story.check("the live links: a press inside leaves them, beside closes them")
    def _():
        pg.evaluate("window.__sv.setState({ liveMenuOpen: true })")
        live = pg.locator(".live-pop")
        live.wait_for()
        live.locator("h3").first.click()
        assert live.count() == 1
        away()
        live.wait_for(state="detached")

    @story.check("a menu inside a dialog: a press in the dialog and Esc close the menu, never the dialog")
    def _():
        pg.evaluate("window.__sv.setState({ settingsOpen: true })")
        dlg = pg.locator(".dialog.settings")
        dlg.wait_for()
        for close in (lambda: dlg.locator(".dialog-head").click(), lambda: pg.keyboard.press("Escape")):
            pg.evaluate("window.__sv.setState({ menu: { x: 500, y: 300, items: [{ label: 'One', run: () => {} }] } })")
            pg.locator(menu).wait_for()
            close()
            gone(menu)
            assert dlg.count() == 1
