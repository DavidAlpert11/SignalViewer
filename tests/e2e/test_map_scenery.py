"""MAP M7 on the screen: the landscape's houses, trees and bridges round the track. THE LIMITS, written before the code (2027-01-01) from
docs/dev/briefs/MAP_2_0.md (*The budget*); not loosened after a result. Pictures a second are measured by tools/measure_scenery.py.

    SV_CHROMIUM=/opt/pw-browsers/chromium python -m pytest tests/e2e/test_map_scenery.py -q"""
import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env  # noqa: E402,F401
from test_map_memory import DRAW_BUDGET_S, _close_files, _heap_mb, _page, _whole  # noqa: E402

MAX_MB, MAX_THINGS = 60, 20_000
SEEN = "window.__svScenery && Object.values(window.__svScenery)[0]"
M = 111_320.0
LINE = {"en": "Illustrated ground: houses, streets, fields, trees are not real", "he": "קרקע מאוירת: הבתים, הרחובות, השדות והעצים אינם אמיתיים"}


def _flight(path, lat, lon, high=60.0, n=600, r=350.0, t0=0.0):
    """A small recording: takes off, a round at `high` metres, and lands where it began (heights above its start)."""
    w = np.linspace(0, 2 * np.pi, n)
    alt = high * np.clip(np.minimum(np.arange(n), np.arange(n)[::-1]) / (n / 6), 0, 1)
    la, lo = lat + r * np.sin(w) / M, lon + r * (1 - np.cos(w)) / (M * np.cos(np.radians(lat)))
    with open(path, "w") as f:
        f.write("Time,Lat,Lon,RelAlt\n" + "".join(f"{t0 + i * 0.2:.1f},{a:.7f},{b:.7f},{h:.2f}\n" for i, (a, b, h) in enumerate(zip(la, lo, alt))))
    return str(path)


def _open(pg, path, base="land"):
    """The recording on a map of its own."""
    pg.evaluate("(b) => window.__sv.setState({ geoBase: b })", base)
    pg.evaluate("""async (p) => { const r = await (await fetch('/api/files/open', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ paths: [p] }) })).json();
      await window.__sv.setState({ runs: await (await fetch('/api/runs')).json() });
      const id = (await (await fetch('/api/runs')).json()).at(-1).id, ws = structuredClone(window.__sv.state().ws), p0 = ws.tabs.find((t) => t.id === ws.activeTab)?.plots[0] ?? ws.tabs[0].plots[0];
      Object.assign(p0, { mode: '3d', signals: [], objects: [{ id: 'o1', name: 'UAV', kind: 'drone', kindSet: true, color: '#d9480f', lat: id + '/Lat', lon: id + '/Lon', alt: id + '/RelAlt', altRef: 'home', trail: true }] });
      window.__sv.setState({ ws }); }""", path)
    pg.wait_for_function("() => { const g = window.__svGlobe; return !!g && !g.widget.isDestroyed() && g.widget.scene.globe.tilesLoaded && document.querySelector('.globe3d-host:not(.arriving)'); }",
                         timeout=DRAW_BUDGET_S * 1000, polling=200)


def _stands(pg):
    pg.wait_for_function(f"() => {{ const s = {SEEN}; return !!s && s.settled && s.things > 0; }}", timeout=DRAW_BUDGET_S * 1000, polling=200)
    return pg.evaluate(SEEN)


@pytest.fixture(scope="module")
def town(tmp_path_factory):
    return _flight(tmp_path_factory.mktemp("places") / "town.csv", 35.68, 139.75)


@pytest.mark.parametrize("full", [False, True], ids=["light", "full"])
def test_it_stands_within_the_budget_says_what_it_is_and_is_given_back(env, gl_browser, town, full):
    ctx, pg, errors = _page(env, gl_browser, full)
    out = []                                         # nothing is asked of anybody but this computer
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
    said = """() => { const s = window.__sv.state(); return JSON.stringify([document.querySelector('.g3-readout, .map-readout')?.textContent ?? '', document.querySelector('.ground-note')?.textContent ?? '',
      [...window.__svGlobe.widget.scene.primitives._primitives].filter((p) => p._labels).flatMap((p) => p._labels.map((l) => l.text)).sort()]); }"""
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
    assert not errors, errors
    ctx.close()


def _whole_but_held(pg):
    pg.wait_for_function("() => { const s = window.__sv.state(); return s.busy === 0 && window.__svGlobe.widget.scene.globe.tilesLoaded; }", timeout=DRAW_BUDGET_S * 1000, polling=200)


def test_the_strip_follows_a_track_as_it_grows(env, gl_browser, tmp_path):
    """A live flight goes where houses stood: none of them is ever drawn within 30 m of what is known of the track - not for one picture, also
    while the answer that clears the way is held back."""
    lat, lon = 35.68, 139.75
    k = M * np.cos(np.radians(lat))
    ctx, pg, errors = _page(env, gl_browser, False)
    short = _flight(tmp_path / "short.csv", lat, lon, n=300, r=40.0)
    _open(pg, short)
    _stands(pg)
    # every picture from now on is looked at: is anything drawn that stands within 30 m of the track drawn with it
    pg.evaluate("""() => { const w = window.__svGlobe.widget; window.__svTooNear = 0; window.__svLooked = 0;
      w.scene.postRender.addEventListener(() => { const s = Object.values(window.__svScenery ?? {})[0]; if (s?.nearest) { window.__svLooked++; if (s.nearest() < 30) window.__svTooNear++; } }); }""")
    hold = []
    pg.route("**/api/scenery", lambda r: hold.append(r))
    pg.evaluate("""([la, lo, k]) => { const s = window.__svScenery; const o = Object.values(s)[0]; o.grow(Array.from({ length: 40 }, (_, i) => [la, lo + (i * 20) / k, 60])); }""", [lat, lon, k])
    pg.wait_for_function("window.__svLooked > 3", timeout=60000)
    assert pg.evaluate("window.__svTooNear") == 0
    pg.unroute("**/api/scenery")
    for r in hold:
        r.continue_()
    _stands(pg)
    assert pg.evaluate("window.__svTooNear") == 0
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
    assert not errors, errors
    ctx.close()
