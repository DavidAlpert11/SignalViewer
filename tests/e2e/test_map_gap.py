"""The largest gap between navigation and truth, from the first look at the whole track (MAP M4, 2027-01-01: at that zoom a gap of 6 m is under a pixel).

    python -m pytest tests/e2e/test_map_gap.py -q
"""
import os
import re
import shutil

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from conftest import until  # noqa: E402
from test_features import MAP_LABELS, S, camera_rests, env, file_menu, frames, open_files, pg, save_as, set_language  # noqa: E402,F401
from test_open_drawn import EX, _drawn  # noqa: E402

GAP = ".ground-note .strong"
WORDS = "(document.querySelector('.ground-note')?.textContent.replace(/[\\u2066-\\u2069]/g, '') ?? '')"
OVER = """(() => { const a = document.querySelector('.ground-note').getBoundingClientRect(), box = [...document.querySelectorAll('.map-dock > *, .globe3d-credits a')].map((e) => e.getBoundingClientRect()).filter((r) => r.width);
  return { rows: a.height, over: box.filter((b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom).length }; })()"""


def _two(path):
    """Two vehicles 2 km apart in one recording: lead.nav 30 m off its truth, wing.nav 4 m off its own."""
    t, M = np.arange(0, 300, 0.5), 111_194.93
    n, e, c = 300 * np.sin(t / 20), 300 * np.cos(t / 20), {"Time": t}
    for k, (who, size) in enumerate((("lead", 30.0), ("wing", 4.0))):
        for kind, off in (("truth", 0), ("nav", size * np.exp(-((t - 150 - 40 * k) / 12) ** 2))):
            c.update({f"{who}.{kind}.lat [deg]": 32 + (n + 2000 * k + off) / M, f"{who}.{kind}.lon [deg]": 35 + e / M, f"{who}.{kind}.alt [m]": 300 + 0 * t})
    np.savetxt(path, np.c_[tuple(c.values())], delimiter=",", header=",".join(c), comments="", fmt="%.9f")


def test_the_gap_is_said_at_the_first_look_and_a_press_goes_there(pg):
    shutil.copy(EX, os.path.join(pg.env["data"], "flown.csv"))
    _drawn(pg, "full")
    open_files(pg, "flown.csv", clear=False)
    until(pg, 120000, said=f"{WORDS}.startsWith('Largest gap: ins 25.8 m from 6dof, at 199.9 s')", other=f"{WORDS}.includes('at 199.9 s · ekf 10.3 m')")
    # the number of the run's own line, which is the report's
    until(pg, 60000, run="Object.values(window.__sv.state().chainOf)[0]?.res.answer?.nav.length === 2")
    n = S(pg, "Object.values(s.chainOf)[0].res.answer.nav[0]")
    assert (n["name"], round(n["max"], 1), round(n["t"], 1)) == ("ins", 25.8, 199.9)
    # where the solutions went on with no receiver, as the recording says: once in words, on both tracks
    until(pg, 30000, lost=f"{MAP_LABELS}.filter((x) => x.includes('no GNSS')).length === 1")

    # the saved picture says it too, in rows that fit it (sky.ts)
    pg.evaluate("""() => { window.__words = []; const f = CanvasRenderingContext2D.prototype.fillText; CanvasRenderingContext2D.prototype.fillText = function (t, ...a) { window.__words.push(String(t)); return f.call(this, t, ...a); }; }""")
    plot = pg.locator(".plot", has=pg.locator(".globe3d")).first
    plot.locator(".plot-more").click()
    pg.locator(".menu.ctx button", has_text="Save / export").hover()
    pg.locator(".menu.ctx.sub button", has_text="(PNG)").first.click()
    pg.locator(".dialog").wait_for()
    save_as(pg, "gap.png")
    until(pg, 30000, written="window.__sv.state().toasts.some((x) => x.text.includes('gap.png'))", said="window.__words.some((x) => x.replace(/[\\u2066-\\u2069]/g, '').includes('ins 25.8 m from 6dof, at 199.9 s'))")
    camera_rests(pg)
    pg.locator(GAP).first.click()
    until(pg, 20000, time="Math.abs(window.__sv.state().cursor.t1 - 199.9) < 0.06 && window.__sv.state().cursor.on")
    camera_rests(pg)
    apart = pg.evaluate("""(() => { const { widget: w, Cesium: C } = window.__svGlobe, at = []; for (let i = 0; i < w.scene.primitives.length; i++) { const m = w.scene.primitives.get(i);
      if (m instanceof C.Model && m.show && m.ready) { const s = C.SceneTransforms.worldToWindowCoordinates(w.scene, C.Matrix4.getTranslation(m.modelMatrix, new C.Cartesian3())); if (s) at.push([m.id, s.x, s.y]); } }
      const o = window.__sv.state().ws.tabs.flatMap((t) => t.plots).find((p) => p.mode === '3d').objects, by = (n) => at.find((a) => a[0] === o.find((x) => x.name === n).id);
      const a = by('6dof'), b = by('ins'), q = w.canvas; return [Math.hypot(a[1] - b[1], a[2] - b[2]), a[1] > 0 && b[1] > 0 && a[1] < q.clientWidth && b[1] < q.clientWidth && a[2] > 0 && b[2] > 0 && a[2] < q.clientHeight && b[2] < q.clientHeight]; })()""")
    assert apart[0] > 30 and apart[1], apart                                       # the two are seen apart, both in the picture

    # a narrow map: one row, clear of the boxes; what does not fit is counted, and a key opens it
    pg.set_viewport_size({"width": 900, "height": 600})
    for lang, first, more in (("en", "Largest gap: ins 25.8 m from 6dof", "more notes about this map"), ("he", "הפער הגדול ביותר: ins 25.8 מ׳ מ־6dof", "הערות על המפה הזאת")):
        set_language(pg, lang)
        until(pg, 30000, said=f"{WORDS}.startsWith({first!r})", one_row=f"{OVER}.rows <= 26 && {OVER}.over === 0", counted="/^\\+\\d$/.test(document.querySelector('.note-more')?.textContent)")
        b = pg.locator(".note-more")
        n, box = int(b.inner_text()[1:]), b.bounding_box()
        assert more in b.get_attribute("aria-label") and str(n) in b.get_attribute("aria-label") and min(box["width"], box["height"]) >= 24
        b.focus(); pg.keyboard.press("Enter")
        assert pg.locator(".ground-more li").count() == n and b.get_attribute("aria-expanded") == "true"
        pg.keyboard.press("Tab")                                     # (what it opened comes after it)
        assert pg.evaluate("!document.querySelector('.ground-more button') || !!document.activeElement.closest('.ground-more')")
        assert pg.evaluate("document.querySelector('.note-more').compareDocumentPosition(document.querySelector('.ground-more')) & Node.DOCUMENT_POSITION_FOLLOWING")
        pg.keyboard.press("Escape")
        assert pg.locator(".ground-more").count() == 0
    set_language(pg, "en")
    pg.set_viewport_size({"width": 1440, "height": 900})

    # another reference: what was said of the old pair is not said while the answer is on its way
    until(pg, 30000, back=f"{WORDS}.startsWith('Largest gap: ins 25.8')")
    held = []
    pg.route("**/api/track_gaps", held.append)
    pg.evaluate("""(() => { window.__said = []; new MutationObserver(() => window.__said.push(document.querySelector('.ground-note .strong')?.textContent ?? '')).observe(document.querySelector('.globe3d'), { subtree: true, childList: true, characterData: true });
      const s = window.__sv.state(); s.commit((ws) => { const p = ws.tabs.flatMap((t) => t.plots).find((p) => p.mode === '3d'); p.objects = p.objects.filter((o) => o.name !== 'ins'); return ws; }); })()""")
    until(pg, 30000, silent=f"!{WORDS}.includes('gap')")                              # (the answer is held: nothing is said)
    for _ in range(200):
        if held:
            break
        frames(pg)
    for r in held:
        r.continue_()
    pg.unroute("**/api/track_gaps")
    until(pg, 30000, other=f"{WORDS}.startsWith('Largest gap: ekf 10.3 m from 6dof, at 117 s')")
    assert not [x for x in pg.evaluate("window.__said") if "ins" in x]
    # a picture for others has no distances; one track alone has no line
    pg.evaluate("window.__sv.state().commit((ws) => { ws.tabs.flatMap((t) => t.plots).find((p) => p.mode === '3d').clean = true; return ws; })")
    until(pg, 20000, clean=f"!{WORDS}.includes('gap')")
    pg.evaluate("window.__sv.state().commit((ws) => { const p = ws.tabs.flatMap((t) => t.plots).find((p) => p.mode === '3d'); delete p.clean; p.objects = p.objects.filter((o) => o.name !== 'ekf'); return ws; })")
    camera_rests(pg); frames(pg)
    assert "gap" not in pg.evaluate(WORDS)


def _growing(path, rows):
    t, M = np.arange(0, 400, 0.1), 111_194.93
    n, e = 300 * np.sin(t / 20), 300 * np.cos(t / 20)
    a = np.c_[t, 32 + n / M, 35 + e / M, 32 + (n + 0.05 * t + 0.5) / M, 35 + e / M]
    lines = [",".join("%.9f" % v for v in r) + "\n" for r in a]
    with open(path, "w") as f:
        f.write("Time,truth.lat [deg],truth.lon [deg],nav.lat [deg],nav.lon [deg]\n")
        f.writelines(lines[:rows])
    return lines


SPY = """(() => { window.__asked = 0; window.__told = []; window.__said = []; const f = window.fetch; window.fetch = (u, ...a) => { if (String(u).includes('track_gaps')) window.__asked++; return f(u, ...a); };
  const look = () => { for (const [list, sel] of [[window.__told, '.map-told'], [window.__said, '.ground-note .strong']]) { const x = (document.querySelector(sel)?.textContent ?? '').replace(/[\u2066-\u2069]/g, ''); if (list.at(-1) !== x) list.push(x); } };
  look(); new MutationObserver(look).observe(document.body, { subtree: true, childList: true, characterData: true }); })()"""
METRES = "Number(%s.match(/nav ([\\d.]+) m/)?.[1] ?? 0)" % WORDS


def test_while_a_recording_comes_in_the_line_follows_and_new_data_does_not_put_it_out(pg):
    path = os.path.join(pg.env["data"], "grow.csv")
    lines = _growing(path, 1500)
    _drawn(pg, "full")
    pg.evaluate(SPY)
    open_files(pg, "grow.csv", clear=False)
    until(pg, 60000, said=f"{METRES} > 7.5")                                      # (0.5 m and 5 cm more each second: 8 at 150 s)
    camera_rests(pg)
    # new data, the same question: the line stays until the new answer is here
    pg.evaluate("window.__said = []")
    n = pg.evaluate("window.__asked")
    pg.evaluate("window.__sv.setState({ dataVersion: window.__sv.state().dataVersion + 1 })")
    until(pg, 30000, asked=f"window.__asked > {n}")
    frames(pg)
    assert "" not in pg.evaluate("window.__said")
    file_menu(pg, "Live: follow")
    pg.wait_for_function("window.__sv.state().streaming", timeout=20000)
    n, was, i = pg.evaluate("window.__asked"), pg.evaluate(METRES), 1500
    with open(path, "a") as f:                                                    # it never rests: the next two seconds of the flight are there as soon as the last were read
        for _ in range(60):
            f.writelines(lines[i:i + 20]); f.flush()
            i += 20
            pg.wait_for_function("(n) => window.__sv.state().runs[0].samples >= n", arg=i, timeout=20000)
            asked = pg.evaluate("window.__asked") - n
            if asked >= 3 and pg.evaluate(METRES) > was + 1:
                break
    assert asked >= 3 and pg.evaluate(METRES) > was + 1, (asked, was, pg.evaluate(METRES))
    assert "" not in pg.evaluate("window.__said")
    told = [x for x in pg.evaluate("window.__told") if x]
    assert len(told) == 1 and "nav" in told[0], told                              # who does not see it was told once


def test_two_vehicles_in_one_recording_each_with_its_own_truth(pg):
    _two(os.path.join(pg.env["data"], "pair.csv"))
    _drawn(pg, "full")
    open_files(pg, "pair.csv", clear=False)
    until(pg, 120000, lead=f"{WORDS}.startsWith('Largest gap: lead.nav 29.') || {WORDS}.startsWith('Largest gap: lead.nav 30')", wing=f"/wing.nav (4|3.99) m from wing.truth/.test({WORDS})")
    head = pg.locator(".run-answer").inner_text()
    assert not re.search(r"\b(19|20)\d\d(\.\d)? m\b", head) and "wing.truth" in head, head
