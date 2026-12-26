"""A shot in local metres that misses its target by 87 m (two people, 2026-12-26: "three overlapping giants", and nothing said why there is no
ground): the map opens on the miss, says what is not to scale, and the story begins with it.

    python -m pytest tests/e2e/test_map_miss.py -q
"""
import os
import sys

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("playwright.sync_api")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "recordings"))
import sim  # noqa: E402
from test_features import env, open_files, pg  # noqa: E402,F401
from test_open_drawn import _drawn  # noqa: E402


def _shot(path):
    m, _ = sim.missile(fault=("fin2", 12.4))
    c = {"Time [s]": m["t"], "Physics.pitch [deg]": np.degrees(m["pitch"]), "Physics.yaw [deg]": np.degrees(m["yaw"]), "Physics.Mach [-]": m["mach"],
         "Guidance.range [m]": m["range"], "Guidance.closing_speed [m/s]": m["vc"]}
    for name, (n, e, h) in {"Physics": ("n", "e", "h"), "Navigation": ("n", "e", "h"), "Target": ("tn", "te", "th")}.items():
        c.update({f"{name}.ned.x [m]": m[n] + (.2 if name == "Navigation" else 0), f"{name}.ned.y [m]": m[e], f"{name}.ned.z [m]": -m[h]})
    for j in "1234":
        c.update({f"Fins.fin{j}_cmd [deg]": m[f"f{j}_c"], f"Fins.fin{j} [deg]": m[f"f{j}"]})
    pd.DataFrame(c).to_csv(path, index=False, float_format="%.5f")


def test_the_map_opens_on_the_miss(pg):
    _shot(os.path.join(pg.env["data"], "shot.csv"))
    _drawn(pg, "short")
    open_files(pg, "shot.csv", clear=False)
    pg.wait_for_function("window.__sv.state().runMark?.mark.target && window.__sv.state().cursor.on", timeout=90000)
    assert abs(pg.evaluate("window.__sv.state().cursor.t1") - 13.7) < 0.3
    pg.wait_for_function("document.querySelector('.ground-note')?.innerText.includes('Vehicles not to scale')", timeout=60000)
    # on the screen: the two are apart by more than they are drawn, both in the picture
    apart = """(() => { const { widget: w, Cesium: C } = window.__svGlobe, o = window.__sv.state().ws.tabs.flatMap((t) => t.plots).find((p) => p.mode === '3d').objects, at = {};
      for (let i = 0; i < w.scene.primitives.length; i++) { const m = w.scene.primitives.get(i); if (m instanceof C.Model && m.show && m.ready) { const s = C.SceneTransforms.worldToWindowCoordinates(w.scene, m.boundingSphere.center);
        at[o.find((x) => x.id === m.id).name] = [s.x, s.y, m.minimumPixelSize]; } }
      const a = at.Physics, b = at.Target; if (!a || !b) return null;
      return { gap: Math.hypot(a[0] - b[0], a[1] - b[1]), px: [a[2], b[2]], inside: [a, b].every((q) => q[0] > 0 && q[1] > 0 && q[0] < w.canvas.clientWidth && q[1] < w.canvas.clientHeight) }; })()"""
    pg.wait_for_function(f"(() => {{ const q = {apart}; return q && q.gap > 60 && q.inside && q.px.every((p) => p <= 0.75 * q.gap); }})()", timeout=30000)
    # no ground to choose, and why
    pg.locator(".map-layers-btn").click()
    pop = pg.locator(".map-layers-pop")
    assert "No ground: the place of this recording is not known" in pop.inner_text() and "Offline. Online maps: off" in pop.inner_text()
    assert pop.locator(".ml-pick:not([disabled])").count() == 0
    pg.keyboard.press("Escape")
    # the story: the first finding first, its arrows answer
    pg.locator(".map-story").first.click()
    card = pg.locator(".map-story-card")
    card.wait_for(timeout=30000)
    assert "Target was missed by" in card.inner_text()
    card.locator("button").last.click()
    pg.wait_for_function("window.__svStory.index === 1", timeout=5000)
