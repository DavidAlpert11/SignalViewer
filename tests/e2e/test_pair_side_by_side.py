"""PAIR-1 (owner, 2026-12-27, as Tacview): one object until a second is chosen; then the two side by side with the difference between them, in one
box - the reference's own box gives way; taken off again with None. A recorded number and the track that disagree are marked."""
import os

import numpy as np

from test_features import env, open_files  # noqa: F401
from test_no_flat_map import _objects, gl  # noqa: F401


def _two(gl, env):                                                            # noqa: F811
    t = np.arange(0, 60, 0.2)
    m = 1 / 110540
    np.savetxt(os.path.join(env["data"], "two.csv"), np.c_[t, 32 + t * 50 * m, 35 + 0 * t, 500 + 0 * t, 0 * t, 0 * t, 0 * t, 32.02 - t * 40 * m, 35 + 0 * t, 540 + 0 * t, 180 + 0 * t, 0 * t, 10 + 0 * t, 9 + 0 * t],
               delimiter=",", fmt="%.8f", comments="", header="time,a.lat,a.lon,a.alt,a.yaw [deg],a.pitch [deg],a.roll [deg],b.lat,b.lon,b.alt,b.yaw [deg],b.pitch [deg],b.roll [deg],a.AoA")
    open_files(gl, "two.csv")
    o = lambda n, c: {"lat": f"{n}.lat", "lon": f"{n}.lon", "alt": f"{n}.alt", "color": c}     # noqa: E731
    _objects(gl, "two", {"a": o("a", "#4f9cff"), "b": o("b", "#ff9f43")})
    gl.evaluate("""() => { const s = window.__sv.state(), r = s.runs[0].id, ws = structuredClone(s.ws);
      for (const o of ws.tabs[0].plots[0].objects) Object.assign(o, { roll: `${r}/${o.id}.roll [deg]`, pitch: `${r}/${o.id}.pitch [deg]`, yaw: `${r}/${o.id}.yaw [deg]` });
      window.__sv.setState({ ws, cursor: { ...s.cursor, on: true, t1: 10 } }); }""")


def test_one_object_until_a_second_is_chosen_then_side_by_side(gl, env):      # noqa: F811
    _two(gl, env)
    gl.wait_for_selector(".rel-cmp select")
    assert gl.locator(".globe3d-readout").count() == 1 and gl.locator(".pair-table, .rel-body, .rel-ref").count() == 0
    assert gl.locator(".rel-cmp select").input_value() == ""
    gl.select_option(".rel-cmp select", "b")
    gl.wait_for_selector(".pair-table")
    cells = lambda k: [x.strip() for x in gl.locator(f"[data-pair={k}] td").all_inner_texts()]      # noqa: E731
    gl.wait_for_function("document.querySelector('[data-pair=globeAlt] .pair-d').innerText === '+40.0'")
    gl.wait_for_function("['g3Hdg', 'g3Roll', 'g3Gs'].every(k => document.querySelectorAll(`[data-pair=${k}] td`).length === 3) && document.querySelector('[data-pair=g3Roll] .pair-d').innerText === '+10.0'")
    assert cells("globeAlt") == ["500.0 m", "+40.0", "540.0 m"] and cells("g3Hdg")[0] == "0.0°" and cells("g3Hdg")[2] == "180.0°" and cells("g3Roll")[1] == "+10.0"
    assert cells("g3Gs")[0].startswith("50.") and cells("g3Gs")[2].startswith("40.")
    top = gl.locator(".pair-top").inner_text()
    assert "\n90." in top and gl.locator(".globe3d-readout").count() == 0  # said once
    # the flight's numbers of both; the recorded angle that the track does not give is marked
    gl.locator(".pair-table .fd-toggle").click()
    gl.wait_for_selector("[data-pair=alpha]", timeout=30000)
    # each side's numbers are an answer of their own, and the row is there with the first: both are waited for
    gl.wait_for_function("[...document.querySelectorAll('[data-pair=alpha] td')].every(td => td.innerText.trim() !== '–')", timeout=30000)
    assert "≠" in cells("alpha")[0] and "≈" not in cells("alpha")[0] and cells("alpha")[1].startswith("≈") and "≈" in cells("alpha")[2]
    assert gl.evaluate("document.querySelector('.rel-panel').scrollWidth <= document.querySelector('.rel-panel').clientWidth + 1")
    # the list, and back
    gl.locator(".rel-view").click()
    gl.wait_for_selector(".rel-body")
    assert gl.locator(".globe3d-readout").count() == 1
    gl.locator(".rel-view").click()
    gl.wait_for_selector(".pair-table")
    # None: one object again, and Undo brings the pair back
    gl.select_option(".rel-cmp select", "")
    gl.wait_for_selector(".globe3d-readout")
    assert gl.locator(".pair-table").count() == 0
    gl.evaluate("window.__sv.state().undo()")
    gl.wait_for_selector(".pair-table")


def test_a_name_plots_it_for_both(gl, env):                                   # noqa: F811
    _two(gl, env)
    gl.select_option(".rel-cmp select", "b")
    gl.locator("[data-pair=globeAlt] .fd-plot").click()
    gl.wait_for_function("window.__sv.state().ws.tabs[0].plots.some((p) => p.signals.length === 2 && p.signals.every((s) => /[ab]\\.alt$/.test(s.sig)))")
    gl.wait_for_function("[...document.querySelectorAll('.dock-chip-label')].some((x) => /^a · .*m · b$/.test(x.innerText.replace(/[\\u2066-\\u2069]/g, '')))", timeout=20000)      # the small map: one line
