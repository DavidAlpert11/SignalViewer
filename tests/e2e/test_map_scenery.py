"""MAP M7 on the screen: the landscape's houses, trees and bridges round the track. THE LIMITS, written before the code (2027-01-01) from
docs/dev/briefs/MAP_2_0.md (*The budget*); not loosened after a result. Pictures a second are measured by tools/measure_scenery.py.

    SV_CHROMIUM=/opt/pw-browsers/chromium python -m pytest tests/e2e/test_map_scenery.py -q"""
import base64
import json
import math
import os
import struct
import sys

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import MAP_LABELS, env  # noqa: E402,F401
from test_map_memory import DRAW_BUDGET_S, _close_files, _heap_mb, _page, _whole  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
from measure_scenery import flight, open_map  # noqa: E402

MAX_MB, MAX_THINGS = 60, 20_000
SEEN = "window.__svScenery && Object.values(window.__svScenery)[0]"
M = 111_320.0
LINE = {"en": "Illustrated ground: houses, streets, fields, trees are not real", "he": "קרקע מאוירת: הבתים, הרחובות, השדות והעצים אינם אמיתיים"}


def _open(pg, path, base="land"):
    return open_map(pg, path, base, DRAW_BUDGET_S)


# where each model is that is drawn: its own corner (m from its middle), as Cesium has it
DRAWN = """(() => { const { widget: w, Cesium: C } = window.__svGlobe, out = []; for (let i = 0; i < w.scene.primitives.length; i++) { const m = w.scene.primitives.get(i);
  if (m instanceof C.Model && m.boundingSphere.radius > 100) { const g = m.sceneGraph ?? m._sceneGraph, t = g._runtimeNodes[0].transform; out.push([t[12], t[13], t[14]].map((v) => Math.round(v * 100) / 100).join()); } } return out; })()"""


def _stands(pg):
    pg.wait_for_function(f"() => {{ const s = {SEEN}; return !!s && s.settled && s.things > 0; }}", timeout=DRAW_BUDGET_S * 1000, polling=200)
    return pg.evaluate(SEEN)


@pytest.fixture(scope="module")
def town(tmp_path_factory):
    return flight(tmp_path_factory.mktemp("places") / "town.csv", 35.68, 139.75)


@pytest.mark.parametrize("full", [False, True], ids=["light", "full"])
def test_it_stands_within_the_budget_says_what_it_is_and_is_given_back(env, gl_browser, town, full):
    ctx, pg, errors = _page(env, gl_browser, full)
    out = []                                         # nothing is asked of anybody but this computer
    sent = []                                        # the corner of each tile's things, as the server sent them
    pg.on("response", lambda r: sent.append(",".join(f"{round(float(v), 2):g}" for v in _mesh(r.body())[1])) if r.url.endswith("/api/scenery") and r.status == 200 else None)
    pg.on("request", lambda r: out.append(r.url) if r.url.startswith("http") and "//127.0.0.1" not in r.url else None)
    cdp = ctx.new_cdp_session(pg)
    cdp.send("Performance.enable")
    _open(pg, town, "offline")
    _whole(pg)
    assert not pg.evaluate(f"!!({SEEN})")                                  # the calm ground has none of it
    before = _heap_mb(cdp)
    pg.evaluate("window.__sv.setState({ geoBase: 'land' })")
    got = _stands(pg)
    assert got["things"] <= MAX_THINGS, got
    assert got["bytes"] / 2**20 + _heap_mb(cdp) - before < MAX_MB, got
    drawn = pg.evaluate(DRAWN)                       # every tile stands with its own things, where they were sent for (each had the first one's, once)
    assert len(drawn) > 3 and len(set(drawn)) == len(drawn) and set(drawn) <= set(sent), (drawn, sent)
    assert LINE["en"] in pg.locator(".ground-note").inner_text()
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    pg.wait_for_function("(x) => document.querySelector('.ground-note')?.textContent.includes(x)", arg=LINE["he"])
    pg.evaluate("window.__sv.setState({ lang: 'en', geoBase: 'offline' })")
    pg.wait_for_function(f"!({SEEN})", timeout=30000)                      # one press, and it is gone
    pg.evaluate("window.__sv.setState({ geoBase: 'land' })")
    _stands(pg)
    _close_files(pg)
    assert pg.evaluate("window.__svProbe()")["gl"] == 0 and not pg.evaluate(f"!!({SEEN})")
    assert not errors and not out, (errors, out)
    ctx.close()


def test_the_flight_never_waits_for_it_and_no_answer_changes(env, gl_browser, town):
    """The order, forced: every answer with things is held back, and the whole map with its track stands without them. And what the map says of
    the flight (its heights, its line, its readout) is letter for letter the same with and without them."""
    ctx, pg, errors = _page(env, gl_browser, False)
    held, free = [], []
    pg.route("**/api/scenery", lambda r: (r.continue_() if free else held.append(r)))
    said = f"""() => JSON.stringify([document.querySelector('.globe3d-readout').textContent, document.querySelector('.ground-note').textContent, {MAP_LABELS}])"""
    with pg.expect_request("**/api/scenery", timeout=DRAW_BUDGET_S * 1000):
        _open(pg, town)
    _whole_but_held(pg)
    assert held and not pg.evaluate(f"({SEEN})?.things")
    without = pg.evaluate(said)
    free.append(1)
    for r in held:
        r.continue_()
    _stands(pg)
    assert pg.evaluate(said) == without
    _close_files(pg)
    assert not errors, errors
    ctx.close()


def _whole_but_held(pg):
    pg.wait_for_function("() => { const s = window.__sv.state(); return s.busy === 0 && window.__svGlobe.widget.scene.globe.tilesLoaded; }", timeout=DRAW_BUDGET_S * 1000, polling=200)


def _mesh(body):
    """(an answer's head, where its mesh's box begins, its corners: metres from its middle)"""
    n = struct.unpack("<I", body[12:16])[0]
    doc, blob = json.loads(body[20:20 + n]), body[28 + n:]
    a, v = doc["accessors"][0], doc["bufferViews"][0]
    q = np.frombuffer(blob, "<u2", a["count"] * 4, v["byteOffset"]).reshape(-1, 4)[:, :3]
    m = np.array(doc["nodes"][0]["matrix"]).reshape(4, 4).T
    return doc["extras"], m[:3, 3], q @ m[:3, :3].T + m[:3, 3]


def _corners(body):
    """Where the things of an answer are: lon, lat of each corner of its mesh."""
    at, _o, p = _mesh(body)
    return np.column_stack([at["lon"] + p[:, 0] / (M * math.cos(math.radians(at["lat"]))), at["lat"] + p[:, 1] / M])


def test_the_strip_follows_a_track_as_it_grows(env, gl_browser, tmp_path):
    """A live flight goes where houses stood: none of them is ever drawn within 30 m of what is known of the track - not for one picture, also
    while the answer that clears the way is held back. The track grows by the page's own way: its data is read again, and there is more of it."""
    lat, lon = 35.68, 139.75
    k = M * np.cos(np.radians(lat))
    ctx, pg, errors = _page(env, gl_browser, False)
    answers, steps = [], {"n": 0}                    # each answer in the order it was asked for (the page numbers them the same way)

    def scenery(r):
        at = len(answers)
        answers.append(None)
        if steps.get("hold"):
            held.append((at, r))
            return
        give(at, r)

    def give(at, r):
        got = r.fetch()
        answers[at] = _corners(got.body()) if got.status == 200 else np.zeros((0, 2))
        r.fulfill(response=got)
    held = []

    def track(r):
        got = r.fetch()
        d, n = got.json(), steps["n"]
        for c, v in d.items():                       # 20 m further east each, at 60 m (every column: base64 of float64)
            if c in ("t", "lat", "lon", "alt", "yaw", "course", "pitch", "roll", "ground") and isinstance(v, str):
                a = np.frombuffer(base64.b64decode(v), "<f8")
                more = {"t": a[-1] + 1 + np.arange(n), "lon": a[-1] + 20 / k * (1 + np.arange(n)), "alt": np.full(n, 60.0)}.get(c, np.full(n, a[-1]))
                d[c] = base64.b64encode(np.append(a, more).tobytes()).decode()
        d["n"] += n
        r.fulfill(response=got, json=d)
    pg.route("**/api/scenery", scenery)
    pg.route("**/api/object_track", track)
    _open(pg, flight(tmp_path / "short.csv", lat, lon, n=300, r=40.0))
    _stands(pg)
    pg.evaluate("""() => { const w = window.__svGlobe.widget, seen = window.__svSeen = {}; w.scene.postRender.addEventListener(() => {
      const s = Object.values(window.__svScenery ?? {})[0]; if (s) seen[JSON.stringify([s.way(), s.shown()])] = 1; }); }""")
    grow = lambda n: (steps.update(n=n), pg.evaluate("window.__sv.setState({ dataVersion: window.__sv.state().dataVersion + 1 })"),      # noqa: E731
                      pg.wait_for_function("(n) => Object.keys(window.__svSeen).some((q) => JSON.parse(q)[0] > n - 0.00001)", arg=lon + 20 * n / k, timeout=60000))       # (a picture with it)
    grow(3)
    pg.wait_for_function("(n) => Object.keys(window.__svSeen).some((q) => JSON.parse(q)[0] > n - 0.00001 && JSON.parse(q)[1].length)", arg=lon + 60 / k, timeout=60000)
    _stands(pg)
    steps["hold"] = True                             # the answer that clears the way does not come
    grow(40)
    pg.evaluate("""async () => { const s = window.__svGlobe.widget.scene; for (let i = 0; i < 5; i++) await new Promise((r) => { const off = s.postRender.addEventListener(() => { off(); r(); }); s.requestRender(); }); }""")
    assert held                                      # (five more pictures while it is held: nothing may appear)
    steps["hold"] = False
    for at, r in held:
        give(at, r)
    _stands(pg)
    pg.wait_for_function("(n) => Object.keys(window.__svSeen).some((q) => JSON.parse(q)[0] > n - 0.00001 && JSON.parse(q)[1].length)", arg=lon + 800 / k, timeout=60000)
    seen = [json.loads(q) for q in pg.evaluate("Object.keys(window.__svSeen)")]
    assert len({q[0] for q in seen}) >= 2 and any(q[1] for q in seen)
    near = 1e9
    for end, shown in seen:                          # the track drawn then: a small round, and east of it to `end`
        for seq in shown:
            p = answers[seq - 1]
            if not len(p):
                continue
            x, y = (p[:, 0] - lon) * k, (p[:, 1] - lat) * M
            far = max(0.0, (end - lon) * k)
            near = min(near, float(np.hypot(np.maximum(0, np.maximum(-x, x - far)), y).min()))
    assert near >= 30, near
    _close_files(pg)
    assert not errors, errors
    ctx.close()


def test_a_long_flight_has_it_only_near_the_part_on_screen(env, gl_browser, tmp_path):
    """100 km over towns: from afar nothing stands; near a place of it, what is round that place, within the budget."""
    n = 2000
    w = np.linspace(0, 1, n)
    lat, lon = 35.68 + 0.05 * w, 139.0 + 1.1 * w
    path = tmp_path / "long.csv"
    path.write_text("Time,Lat,Lon,RelAlt\n" + "".join(f"{i},{a:.6f},{b:.6f},{400 * min(1, 10 * v, 10 * (1 - v)):.1f}\n" for i, (a, b, v) in enumerate(zip(lat, lon, w))))
    ctx, pg, errors = _page(env, gl_browser, False)
    _open(pg, str(path))
    pg.wait_for_function(f"({SEEN})?.settled", timeout=DRAW_BUDGET_S * 1000)
    assert pg.evaluate(f"({SEEN}).things") == 0
    for at in (0.68, 0.75):                          # over Tokyo, and on
        pg.evaluate("""([la, lo]) => { const { widget: w, Cesium: C } = window.__svGlobe;
          w.camera.lookAt(C.Cartesian3.fromDegrees(lo, la, 0), new C.HeadingPitchRange(0, -0.6, 1500)); w.camera.lookAtTransform(C.Matrix4.IDENTITY); w.scene.requestRender(); }""", [35.68 + 0.05 * at, 139.0 + 1.1 * at])
        pg.wait_for_function(f"([lo]) => {{ const s = {SEEN}; return s.settled && s.things > 200 && Math.abs(s.at[1] - lo) < 0.03; }}", arg=[139.0 + 1.1 * at], timeout=DRAW_BUDGET_S * 1000)
        assert pg.evaluate(f"({SEEN}).things") <= MAX_THINGS
    _close_files(pg)
    assert not errors, errors
    ctx.close()
