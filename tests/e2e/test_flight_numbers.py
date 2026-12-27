"""FD-1 (owner, 2026-12-26): the flight's numbers under the map's data box - closed until pressed, a recorded value as it is, a worked out one
with ≈ and from what, following the cursor, kept with the plot."""
import os
import shutil

from test_features import env, open_files  # noqa: F401
from test_no_flat_map import _objects, gl  # noqa: F401

EX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "examples", "gnc_end_to_end", "mission_run.csv")


def test_the_flights_numbers(gl, env):                                        # noqa: F811
    shutil.copy(EX, os.path.join(env["data"], "mission.csv"))
    open_files(gl, "mission.csv")
    _objects(gl, "mission", {"sim": {"lat": "6dof.lat", "lon": "6dof.lon", "alt": "6dof.alt", "kind": "aircraft", "color": "#2f7de1", "altRef": "home"}}, primaryObject="sim")
    gl.evaluate("""() => { const s = window.__sv.state(), r = s.runs[0].id, ws = structuredClone(s.ws), o = ws.tabs[0].plots[0].objects[0];
      Object.assign(o, { roll: r + '/6dof.att.roll', pitch: r + '/6dof.att.pitch', yaw: r + '/6dof.att.yaw' });
      window.__sv.setState({ ws, cursor: { ...s.cursor, on: true, t1: 50 } }); }""")
    gl.wait_for_selector(".fd-toggle", timeout=60000)
    assert gl.locator(".fd-rows").count() == 0                                # nothing more on the screen until it is asked for
    gl.locator(".fd-toggle").click()
    gl.wait_for_selector(".fd-rows [data-fd=mach]", timeout=60000)
    text = lambda k: gl.locator(f"[data-fd={k}] dd").inner_text()             # noqa: E731
    assert "≈" not in text("alpha") and "≈" not in text("nz")                 # the recording's own
    assert "6dof.alpha" in gl.locator("[data-fd=alpha]").get_attribute("title")
    assert text("mach").startswith("≈") and text("fpa").startswith("≈") and "wind" in gl.locator("[data-fd=mach]").get_attribute("title")
    was = text("alpha")
    gl.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, t1: 5 } })")
    gl.wait_for_function("(w) => document.querySelector('[data-fd=alpha] dd').innerText !== w", arg=was, timeout=10000)
    assert gl.evaluate("window.__sv.state().ws.tabs[0].plots[0].flightData") is True
    # a press on a name plots it: the recorded one itself, a worked out one as a signal made for it
    gl.locator("[data-fd=alpha] .fd-plot").click()
    gl.wait_for_function("window.__sv.state().ws.tabs[0].plots.some((p) => p.signals.some((s) => s.sig.endsWith('/6dof.alpha')))", timeout=20000)
    # (beside a new plot the map is small, its box folded to a chip: the map alone again)
    gl.evaluate("() => window.__sv.state().commit((ws) => { ws.tabs[0].plots.length = 1; ws.tabs[0].rows = ws.tabs[0].cols = 1; return ws; })")
    gl.locator("[data-fd=mach] .fd-plot").click(timeout=20000)
    gl.wait_for_function("window.__sv.state().ws.tabs[0].plots.some((p) => p.signals.some((s) => s.sig === 'derived/sim.mach'))", timeout=20000)
    if os.environ.get("SV_SHOTS"):
        gl.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, t1: 100 }, theme: 'dark' })")
        gl.wait_for_timeout(5000); gl.screenshot(path=os.path.join(os.environ["SV_SHOTS"], "numbers.png"))
        gl.evaluate("window.__sv.setState({ lang: 'he' })"); gl.wait_for_timeout(3000); gl.screenshot(path=os.path.join(os.environ["SV_SHOTS"], "numbers_he.png"))
