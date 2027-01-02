"""MAP M7 on the screen: the landscape's houses, trees and bridges round the track. THE LIMITS, written before the code (2027-01-01) from
docs/dev/briefs/MAP_2_0.md (*The budget*); not loosened after a result. Pictures a second are measured by tools/measure_scenery.py.

    SV_CHROMIUM=/opt/pw-browsers/chromium python -m pytest tests/e2e/test_map_scenery.py -q"""
import base64
import json
import math
import os
import struct
import sys
import urllib.request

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
LINE = {"en": "Illustrated ground: houses, bridges, streets, fields, trees are not real", "he": "קרקע מאוירת: הבתים, הגשרים, הרחובות, השדות והעצים אינם אמיתיים"}


def _open(pg, path, base="land"):
    return open_map(pg, path, base, DRAW_BUDGET_S)


@pytest.fixture(autouse=True)
def start_clean(env, gl_browser):
    """Each test from nothing open: one that failed left its page and its recordings there, and the three after it waited for a start screen that never came."""
    for ctx in list(gl_browser.contexts):
        ctx.close()
    for r in json.load(urllib.request.urlopen(env["url"] + "/api/runs", timeout=60)):
        if r["format"] != "derived":
            urllib.request.urlopen(urllib.request.Request(f"{env['url']}/api/runs/{r['id']}", method="DELETE"), timeout=60).close()


# where each model is that is drawn: its own corner (m from its middle), as Cesium has it. (Of a model that is not ready yet it can say nothing: READY first)
DRAWN = """(() => { const { widget: w, Cesium: C } = window.__svGlobe, out = []; for (let i = 0; i < w.scene.primitives.length; i++) { const m = w.scene.primitives.get(i);
  if (m instanceof C.Model && m.boundingSphere.radius > 100) { const g = m.sceneGraph ?? m._sceneGraph, t = g._runtimeNodes[0].transform; out.push([t[12], t[13], t[14]].map((v) => Math.round(v * 100) / 100).join()); } } return out; })()"""


# ... and of every other model (the vehicle's own comes by itself): nothing that is on its way is half there
READY = "(() => { const { widget: w, Cesium: C } = window.__svGlobe; for (let i = 0; i < w.scene.primitives.length; i++) { const m = w.scene.primitives.get(i); if (m instanceof C.Model && !m.ready) return false; } return true; })()"


def _stands(pg):
    """The end: all that was asked for came, and is drawn."""
    pg.wait_for_function(f"() => {{ const s = {SEEN}; return !!s && s.settled && s.things > 0 && {READY}; }}", timeout=DRAW_BUDGET_S * 1000, polling=200)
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


def test_it_is_said_to_be_there_when_it_is_drawn_not_when_it_came(env, gl_browser, town):
    """The order, forced: every answer came and no model may get ready. (Red once on GitHub, 2027-01-01: it said so too early, and a model that is not
    ready was asked where it is.)"""
    ctx, pg, errors = _page(env, gl_browser, False)
    _open(pg, town, "offline")
    _whole(pg)
    pg.evaluate("""() => { const p = window.__svGlobe.Cesium.Model.prototype, go = p.update; window.__svHold = true;
      p.update = function (f) { if (!window.__svHold || this.ready) return go.call(this, f); }; }""")
    pg.evaluate("window.__sv.setState({ geoBase: 'land' })")
    pg.wait_for_function(f"({SEEN})?.things > 0 && ({SEEN}).shown().length > 3 && !window.__svAsked", timeout=DRAW_BUDGET_S * 1000, polling=200)
    _frames(pg, 5)
    assert not pg.evaluate(f"({SEEN}).settled") and not pg.evaluate(READY)
    pg.evaluate("window.__svHold = false")
    _frames(pg, 1)
    _stands(pg)
    assert len(pg.evaluate(DRAWN)) > 3
    _close_files(pg)
    assert not errors, errors
    ctx.close()


def _frames(pg, n):
    """So many more pictures."""
    pg.evaluate("""async (n) => { const s = window.__svGlobe.widget.scene; for (let i = 0; i < n; i++) await new Promise((r) => { const off = s.postRender.addEventListener(() => { off(); r(); }); s.requestRender(); }); }""", n)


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
    _frames(pg, 5)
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


def _place(pg, places):
    pg.evaluate("(p) => { const ws = structuredClone(window.__sv.state().ws); ws.places = p; window.__sv.setState({ ws }); }", places)


def test_a_place_put_on_the_open_map_is_kept_clear_and_what_stood_there_comes_back(env, gl_browser, town):
    """Added, moved and deleted while the map is open: each time the ground round it is clear at the end, and with it gone all is as it was."""
    lat, lon = 35.68, 139.75
    k = M * np.cos(np.radians(lat))
    ctx, pg, errors = _page(env, gl_browser, False)
    answers = []                                     # by the number of its request, as the page counts them

    def scenery(r):
        at = len(answers)
        answers.append(np.zeros((0, 2)))
        got = r.fetch()
        if got.status == 200:
            answers[at] = _corners(got.body())
        r.fulfill(response=got)
    pg.route("**/api/scenery", scenery)
    near = lambda q: min((float(np.hypot((answers[n - 1][:, 0] - q[1]) * k, (answers[n - 1][:, 1] - q[0]) * M).min()) for n in pg.evaluate(f"({SEEN}).shown()") if len(answers[n - 1])), default=1e9)      # noqa: E731
    _open(pg, town)
    before = _stands(pg)["things"]
    c = np.vstack(answers)                           # two things that stand, clear of the track and of each other
    far = np.hypot((c[:, 0] - lon) * k - 350, (c[:, 1] - lat) * M)                       # (the flight is a round of 350 m, 350 m east)
    c = c[(far > 450) & (far < 700)]
    one = c[0]
    two = c[np.argmax(np.hypot((c[:, 0] - one[0]) * k, (c[:, 1] - one[1]) * M))]
    one, two = (float(one[1]), float(one[0])), (float(two[1]), float(two[0]))
    assert near(one) < 1 and near(two) < 1
    mast = {"id": "pp", "name": "Mast", "kind": "point", "color": "#d29922"}

    def after(places, clear):
        n = len(answers)
        _place(pg, places)
        pg.wait_for_function(f"(n) => ({SEEN}).seq > n", arg=n, timeout=30000)
        got = _stands(pg)
        for q, is_clear in clear:
            assert (near(q) >= 30) if is_clear else (near(q) < 1), (places, q, near(q))
        return got["things"]
    after([{**mast, "lat": one[0], "lon": one[1]}], [(one, True), (two, False)])
    after([{**mast, "lat": two[0], "lon": two[1]}], [(one, False), (two, True)])
    assert after([], [(one, False), (two, False)]) == before
    _close_files(pg)
    assert not errors, errors
    ctx.close()


def test_a_live_track_leaves_the_tiles_it_does_not_touch_alone(env, gl_browser, tmp_path):
    """Ten steps of 20 m: before, every tile was asked for and replaced at each of them."""
    lat, lon = 35.68, 139.75
    k = M * np.cos(np.radians(lat))
    ctx, pg, errors = _page(env, gl_browser, False)
    asked, steps = [], {"n": 0}

    def track(r):
        got = r.fetch()
        d, n = got.json(), steps["n"]
        for c, v in d.items():
            if c in ("t", "lat", "lon", "alt", "yaw", "course", "pitch", "roll", "ground") and isinstance(v, str):
                a = np.frombuffer(base64.b64decode(v), "<f8")
                more = {"t": a[-1] + 1 + np.arange(n), "lon": a[-1] + 20 / k * (1 + np.arange(n)), "alt": np.full(n, 60.0)}.get(c, np.full(n, a[-1]))
                d[c] = base64.b64encode(np.append(a, more).tobytes()).decode()
        d["n"] += n
        r.fulfill(response=got, json=d)
    pg.route("**/api/object_track", track)
    pg.on("request", lambda r: asked.append(r.url) if r.url.endswith("/api/scenery") else None)
    _open(pg, flight(tmp_path / "short.csv", lat, lon, n=300, r=40.0))
    _stands(pg)
    tiles, per = len(pg.evaluate(f"({SEEN}).shown()")), []
    assert tiles >= 6
    for n in range(1, 11):
        steps["n"], was, had = n, len(asked), set(pg.evaluate(f"({SEEN}).shown()"))
        pg.evaluate("window.__sv.setState({ dataVersion: window.__sv.state().dataVersion + 1 })")
        pg.wait_for_function(f"(x) => ({SEEN}).way() > x", arg=lon + 20 * n / k - 1e-5, timeout=60000)
        _stands(pg)
        per.append(len(asked) - was)
        assert len(had & set(pg.evaluate(f"({SEEN}).shown()"))) >= len(had) - per[-1]                       # (what was not asked for again is the same model)
    print("asked for at each step:", per, "of", tiles)
    assert sum(per[1:]) / 9 <= tiles / 4, (per, tiles)                                # (the first: the track turns out to be a live one)
    _close_files(pg)
    assert not errors, errors
    ctx.close()


# ------------------------------------------------------------------ a bridge stands whole or not at all
def _bridge(lat, lon):
    """The bridge over more than one tile that is nearest to a place: (its tiles, the four corners of each of its pieces, its middle, its way: east, north)."""
    sys.path.append(os.path.join(os.path.dirname(__file__), "..", "..", "backend"))
    from app import scenery
    found = {}
    for xy in scenery.tiles_round(lat, lon, 900):
        t = scenery.stand(*xy)
        for i in np.flatnonzero(t.names() == "bridge"):
            found.setdefault(tuple(t.span[i]), []).append((xy, scenery.corners(t[i:i + 1])[0]))
    k = math.cos(math.radians(lat))
    far = lambda ps: min(math.hypot((c.mean(0)[0] - lon) * k, c.mean(0)[1] - lat) for _xy, c in ps)      # noqa: E731
    e, ps = min(((e, ps) for e, ps in found.items() if len({xy for xy, _c in ps}) > 1), key=lambda b: far(b[1]))
    way = np.array([(e[2] - e[0]) * k, e[3] - e[1]])
    return sorted({xy for xy, _c in ps}), np.array([c for _xy, c in ps]), ((e[1] + e[3]) / 2, (e[0] + e[2]) / 2), way / np.hypot(*way)


def _pieces_in(body, pieces):
    """Which of a bridge's pieces an answer has: each by the four corners of its deck, to half a metre."""
    from app import scenery
    from scipy.spatial import cKDTree
    at, _o, p = _mesh(body)
    want = (pieces.reshape(-1, 2) - (at["lon"], at["lat"])) * scenery._frame(at["lat"], at["lon"])
    return frozenset(np.flatnonzero((cKDTree(p[:, :2]).query(want)[0] < 0.5).reshape(-1, 4).all(1)).tolist())


def _small(pg):
    """The ground blank and a picture of a sixteenth of the pixels, for a test of which tiles are asked for and what they hold: drawn by software, the
    ground's tiles and the pixels are most of a minute. The camera and the window stay as they are, and so the things' tiles that are asked for."""
    pg.route("**/api/tiles/offline_land/**", lambda r: r.fulfill(content_type="image/png", body=BLANK))
    pg.evaluate("setInterval(() => { const g = window.__svGlobe; if (g && !g.widget.isDestroyed()) g.widget.resolutionScale = 0.25; }, 50)")


class _Live:
    """A low live flight that comes to a bridge and goes along it, `aside` metres from it, a place each 20 m: its page, each picture drawn (the tiles in it),
    and the answers of the bridge's tiles, which are given back when and in the order the test says. Only what a bridge is proven by is made and drawn:
    every other tile answers at once that nothing stands there, the ground is blank, and a picture has a sixteenth of the pixels (drawn by software, the
    pixels, the ground's tiles and the houses were most of each test's minute)."""

    def __init__(self, pg, tmp_path, at, back=False, aside=60.0, high=8.0):
        self.tiles, self.pieces, self.mid, e = _bridge(*at)
        e = -e if back else e
        k = M * math.cos(math.radians(self.mid[0]))
        long = np.hypot(*((self.pieces[:, :, ::-1].reshape(-1, 2) - self.mid) * (M, k)).T).max()
        # (it begins 220 m before the bridge: past 158 m one may stand beside a flight that is low; past 700 m, in the light mode, none does)
        go = np.arange(-long - 400, long + 300, 20.0)[:, None] * e + aside * np.array([-e[1], e[0]])
        self.path = np.column_stack([self.mid[0] + go[:, 1] / M, self.mid[1] + go[:, 0] / k, np.full(len(go), high)])
        self.pg, self.n, self.held, self.has, self.asked, self.fails = pg, 10, [], [], [], set()
        _small(pg)
        pg.route("**/api/scenery", self._scenery)
        pg.route("**/api/object_track", self._track)
        path = tmp_path / "live.csv"
        path.write_text("Time,Lat,Lon,RelAlt\n" + "".join(f"{i},{a:.7f},{b:.7f},{h}\n" for i, (a, b, h) in enumerate(self.path[:self.n])))
        _open(pg, str(path))
        pg.evaluate("""() => { window.__svSeen = []; window.__svGlobe.widget.scene.postRender.addEventListener(() => {
          const s = Object.values(window.__svScenery ?? {})[0], q = s ? JSON.stringify(s.shown()) : '[]'; if (window.__svSeen.at(-1) !== q) window.__svSeen.push(q); }); }""")
        _look(pg, *self.mid)

    def _track(self, r):
        got = r.fetch()
        d, more = got.json(), self.path[10:self.n]
        for c, v in d.items():                           # (every column: base64 of float64)
            if c in ("t", "lat", "lon", "alt", "yaw", "course", "pitch", "roll", "ground") and isinstance(v, str):
                a = np.frombuffer(base64.b64decode(v), "<f8")
                new = {"t": a[-1] + 1 + np.arange(len(more)), "lat": more[:, 0], "lon": more[:, 1], "alt": more[:, 2]}.get(c, np.full(len(more), a[-1]))
                d[c] = base64.b64encode(np.append(a, new).astype("<f8").tobytes()).decode()
        d["n"] += len(more)
        r.fulfill(response=got, json=d)

    def _scenery(self, r):
        b = r.request.post_data_json
        self.has.append(frozenset())                     # (by the number of its request, as the page counts them)
        self.asked.append((b["x"], b["y"]))
        if self.asked[-1] in self.tiles:
            self.held.append((len(self.has) - 1, r))
        else:
            r.fulfill(status=204)                        # (only the tiles a bridge lies over can have a part of it)

    def give(self, i):
        at, r = self.held.pop(i)
        if self.asked[at] in self.fails:
            r.abort()
            return
        got = r.fetch()
        if got.status == 200:
            self.has[at] = _pieces_in(got.body(), self.pieces)
        r.fulfill(response=got)

    def step(self, n=1):
        self.n = min(len(self.path), self.n + n)
        self.pg.evaluate("window.__sv.setState({ dataVersion: window.__sv.state().dataVersion + 1 })")
        self.pg.wait_for_function(f"(x) => Math.abs(({SEEN}).way() - x) < 1e-6", arg=float(self.path[self.n - 1, 1]), timeout=60000)

    def rest(self, last=None):
        """Until all is answered and drawn; held answers are given one by one, two pictures between them, that of the tile `last` after all others."""
        for _ in range(2000):
            if self.held:
                self.give(min(range(len(self.held)), key=lambda i: (self.asked[self.held[i][0]] == last, i)))
                _frames(self.pg, 2)
            elif self.pg.evaluate(f"({SEEN})?.settled && {READY}"):
                return
            else:
                _frames(self.pg, 1)
        raise AssertionError("it never came to rest")

    def drawn(self):
        """How many pieces of the bridge each picture had, those that follow each other and are alike once."""
        out = []
        for q in self.pg.evaluate("window.__svSeen"):
            n = len(frozenset().union(*(self.has[i - 1] for i in json.loads(q))))
            if not out or out[-1] != n:
                out.append(n)
        return out


# one over two tiles, and one over three: (near it; how many tiles), and which of its tiles' answers comes after all the others. Each bridge, each order
# once: what each tile says in every combination is backend/tests/test_scenery.py (a_bridge_is_whole_whatever_each_tile_was_told), on the same bridges
BRIDGES = [pytest.param((38.640684, -90.200215), 2, 0, id="two tiles, first tile last"), pytest.param((29.93580, -90.06730), 3, -1, id="three tiles, last tile last")]
BLANK = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkaPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")


@pytest.mark.parametrize("at,over,last", BRIDGES)
def test_a_bridge_is_never_half_there_beside_a_live_flight(env, gl_browser, tmp_path, at, over, last):
    """THE KNOWN ANSWER, before the code: every picture, from the first to the last, has all of its pieces or none. The order is forced: no answer comes
    but one by one, with pictures between them, and that of one of its tiles after all the others; then that tile's answers fail."""
    ctx, pg, errors = _page(env, gl_browser, False)
    live = _Live(pg, tmp_path, at)
    assert len(live.tiles) == over
    live.rest(live.tiles[last])
    assert live.drawn()[-1] == len(live.pieces)          # it stands: the flight is 220 m off
    while live.n < len(live.path):
        live.step(6)
        live.rest(live.tiles[last])
    assert live.drawn()[-1] == 0                         # the flight went along it at 8 m: it is gone
    live.fails.add(live.tiles[last])
    _place(pg, [{"id": "pp", "name": "Mast", "kind": "point", "color": "#d29922", "lat": live.mid[0], "lon": live.mid[1]}])
    _frames(pg, 2)
    live.rest(live.tiles[last])
    assert set(live.drawn()) == {0, len(live.pieces)}, live.drawn()
    _close_files(pg)
    assert not errors, errors
    ctx.close()


@pytest.mark.parametrize("at,over,last", BRIDGES)
def test_a_place_put_beside_a_bridge_takes_all_of_it_at_once(env, gl_browser, tmp_path, at, over, last):
    """Put on one end of it, moved to the other, moved away - each while the answers are held: never a part of it, and none of it from the first picture
    with the place there; and with a tile that fails from the start, all of it or nothing."""
    ctx, pg, errors = _page(env, gl_browser, False)
    live = _Live(pg, tmp_path, at, high=60.0)
    assert len(live.tiles) == over
    live.rest(live.tiles[last])
    whole = len(live.pieces)
    assert live.drawn()[-1] == whole
    ends = [live.pieces[i].mean(0) for i in (np.argmin(live.pieces.mean(1)[:, 0]), np.argmax(live.pieces.mean(1)[:, 0]))]
    mast = {"id": "pp", "name": "Mast", "kind": "point", "color": "#d29922"}
    for lon, lat in ends:
        _place(pg, [{**mast, "lat": float(lat), "lon": float(lon)}])
        pg.wait_for_function(f"({SEEN}).settled === false", timeout=60000)
        _frames(pg, 2)
        assert live.drawn()[-1] == 0                     # (no answer came yet)
        live.rest(live.tiles[last])
        assert live.drawn()[-1] == 0
    _place(pg, [])
    pg.wait_for_function(f"({SEEN}).settled === false", timeout=60000)
    live.rest(live.tiles[last])
    assert live.drawn()[-1] == whole
    assert set(live.drawn()) == {0, whole}, live.drawn()
    _close_files(pg)
    assert not errors, errors
    ctx.close()


def _look(pg, lat, lon):
    pg.evaluate("""([la, lo]) => { const { widget: w, Cesium: C } = window.__svGlobe;
      w.camera.lookAt(C.Cartesian3.fromDegrees(lo, la, 0), new C.HeadingPitchRange(0, -0.6, 1500)); w.camera.lookAtTransform(C.Matrix4.IDENTITY); w.scene.requestRender(); }""", [lat, lon])


def test_after_a_place_with_too_many_the_next_one_has_all_of_its_own(env, gl_browser, tmp_path):
    """A place where more would stand than the page may hold (each tile there is made to say it has 5,000) gets a share; elsewhere all of them stand again;
    and where the camera rests nothing is asked for again and again."""
    n = 2000
    w = np.linspace(0, 1, n)
    lat, lon = 35.68 + 0.05 * w, 139.0 + 1.1 * w
    path = tmp_path / "long.csv"
    path.write_text("Time,Lat,Lon,RelAlt\n" + "".join(f"{i},{a:.6f},{b:.6f},{400 * min(1, 10 * v, 10 * (1 - v)):.1f}\n" for i, (a, b, v) in enumerate(zip(lat, lon, w))))
    ctx, pg, errors = _page(env, gl_browser, False)
    asked, dense = [], 139.0 + 1.1 * 0.72            # (west of it)

    def scenery(r):
        b = r.request.post_data_json
        at = (b["x"] + 0.5) / 2 ** 15 * 360 - 180
        asked.append((at, b["thin"]))
        got = r.fetch()
        if got.status != 200 or at > dense:
            r.fulfill(response=got)
            return
        body = got.body()
        m = struct.unpack("<I", body[12:16])[0]
        doc = json.loads(body[20:20 + m])
        doc["extras"]["things"] = int(5000 * b["thin"])
        j = json.dumps(doc, separators=(",", ":")).encode()
        j += b" " * (-len(j) % 4)
        rest = body[20 + m:]
        r.fulfill(status=200, content_type="model/gltf-binary", body=body[:8] + struct.pack("<II", 20 + len(j) + len(rest), len(j)) + body[16:20] + j + rest)
    pg.route("**/api/scenery", scenery)
    _small(pg)
    _open(pg, str(path))
    wait = lambda at: (pg.wait_for_function(f"([lo]) => {{ const s = {SEEN}; return s.settled && s.things > 200 && Math.abs(s.at[1] - lo) < 0.03; }}", arg=[139.0 + 1.1 * at], timeout=DRAW_BUDGET_S * 1000))      # noqa: E731
    _look(pg, 35.68 + 0.05 * 0.68, 139.0 + 1.1 * 0.68)
    wait(0.68)
    assert min(t for _a, t in asked) < 1 and pg.evaluate(f"({SEEN}).things") <= 12_000
    here = len(asked)
    _frames(pg, 20)
    assert len(asked) == here                        # (at rest: nothing more)
    _look(pg, 35.68 + 0.05 * 0.76, 139.0 + 1.1 * 0.76)
    wait(0.76)
    last = {a: t for a, t in asked[here:] if a > dense}
    assert last and set(last.values()) == {1}, last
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
    _small(pg)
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
