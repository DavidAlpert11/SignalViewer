"""The files of this folder, made by Signal Viewer 1.62.0 itself - a session and a user template with flat maps, and the
settings file with *Map drawing: Always flat* - for test_no_flat_map.py. Run once; the files are kept in git. Again:

    mkdir ../sv162 && git archive v1.62.0 | tar -x -C ../sv162
    (cd ../sv162/frontend && npm ci && npm run build)
    cp tests/e2e/data/compat162/make_fixtures.py ../sv162/tests/e2e/test_make_compat162.py
    cd ../sv162 && SV162_OUT=<this folder> python -m pytest tests/e2e/test_make_compat162.py
"""
import os
import shutil

from test_features import S, env, goto_folder, menu_item, pg, save_as, settled, sig  # noqa: F401

OUT = os.environ["SV162_OUT"]


def test_make(pg):
    pg.keyboard.press("Control+o")
    goto_folder(pg, os.path.join(OUT, "data"))
    pg.locator(".dialog .dialog-body .fs-row", has_text="rec_a").first.click()
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("window.__sv.state().runs.length > 0")
    settled(pg)
    # one plot: longitude and latitude chosen as a Map in the type menu - the flat map with no object
    pg.evaluate("window.__sv.setState({ ws: { tabs: [{ id: 't1', name: 'Maps', rows: 1, cols: 2, active: 0, linkX: true,"
                " plots: [{ id: 'p1', title: '', signals: [] }, { id: 'p2', title: '', signals: [] }] }], activeTab: 't1' } })")
    sig(pg, "Lat").click()
    sig(pg, "Lon").click()
    pg.locator(".plot .mode-btn").first.click()
    pg.locator(".menu.ctx button", has_text="Map").first.click()
    # the other: a map with an object (as a template of 1.62 makes it), its heading up
    pg.evaluate("""(() => { const s = window.__sv.state(), r = s.runs[0].id, ws = structuredClone(s.ws), p = ws.tabs[0].plots[1];
        Object.assign(p, { mode: 'geo', title: 'Car', mapUp: 'track', camera: 'top', objects: [{ id: 'o1', name: 'Car', kind: 'vehicle', color: '#D55E00',
          lat: r + '/Lat', lon: r + '/Lon', alt: r + '/Alt', yaw: r + '/Yaw' }] });
        window.__sv.setState({ ws }); })()""")
    # Settings > Map and objects > Map drawing: Always flat
    pg.keyboard.press("Control+,")
    pg.locator(".set-row", has_text="Map drawing").locator("button", has_text="Always flat").click()
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(1500)
    pg.wait_for_selector(".plot-canvas.geo canvas")
    pg.screenshot(path=os.environ.get("SV162_SHOT") or os.path.join(pg.env["out"], "v162.png"))
    pg.keyboard.press("Control+s")
    save_as(pg, "flat_map", OUT)
    pg.wait_for_timeout(2000)
    kept = [os.path.join(r, f) for r, _, fs in os.walk(pg.env["home"]) for f in fs
            if f.endswith(".json") and "sv3.map.drawing" in open(os.path.join(r, f), encoding="utf-8").read()]
    shutil.copy(kept[0], os.path.join(OUT, "ui_settings.json"))
    assert os.path.isfile(os.path.join(OUT, "flat_map.svsession")) and os.path.isfile(os.path.join(OUT, "ui_settings.json"))
