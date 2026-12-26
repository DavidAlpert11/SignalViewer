/* FI 5b: what the 3D map draws over the offline map and the satellite photos - country
   borders (in the map's tiles, geoMap.strokeBorders: they lie on the terrain by
   themselves) and the names of countries and places (labels, by the camera's distance, in the UI's language; the
   few on screen are made, the rest do not exist).
   Two ways for the borders. Over the offline map they are drawn INTO its tiles (mapWithBorders): one layer as
   before, so the globe pays nothing per frame - a layer of their own cost the light mode (no graphics card) 40 %
   of its frame rate (6 against 10.5 frames a second, measured). Over a photo they are a layer of their own
   (borderProvider): the photo's tiles come and fail by themselves. */
import type { Country } from "../worldCountries";
import { visualOrder } from "../mapObjects";
import { BORDER_TILE, borderRings, borderRuns, landBorders, borderTile, borderTileStats, borderWidth, countryShown, strokeBorders, placeMaxRank, placeShown, type MapInk, type Place } from "./geoMap";
import type { C } from "./globe3dParts";

type Widget = import("cesium").CesiumWidget;

/** The border tiles as a Cesium imagery provider (nothing is fetched: each tile is drawn when asked for).
 *  `thin`: the line's width against a full one (geoMap.borderTile). */
export function borderProvider(cz: C, countries: Country[], ink: MapInk, thin = 1): import("cesium").ImageryProvider {
  const tilingScheme = new cz.WebMercatorTilingScheme();
  const provider = {
    tilingScheme, rectangle: tilingScheme.rectangle, tileWidth: BORDER_TILE, tileHeight: BORDER_TILE, minimumLevel: 0,
    // (the data is good to ~3 km; finer levels only keep the line thin when the camera is near)
    maximumLevel: 18, tileDiscardPolicy: undefined, errorEvent: new cz.Event(), credit: undefined, proxy: undefined, hasAlphaChannel: true,
    getTileCredits: () => [],
    requestImage: (x: number, y: number, level: number) => Promise.resolve(borderTile(countries, level, x, y, ink, thin)),
    pickFeatures: () => undefined,
  };
  return provider as unknown as import("cesium").ImageryProvider;
}

const loadImage = (url: string) => new Promise<HTMLImageElement>((ok, fail) => {
  const img = new Image();
  img.onload = () => ok(img); img.onerror = () => fail(new Error(`map tile ${url}`));
  img.src = url;
});

/** The offline map's tiles with the borders drawn into them. A tile no border crosses is the map's own picture,
 *  untouched. Past the map's last level (`mapMax`) only the tiles a border crosses are made - the map's last tile
 *  enlarged, the line drawn thin over it; the others are left to the globe, which enlarges the last tile itself
 *  (as it did before) - so near the ground the line stays a line and nothing else costs anything.
 *  `from`: no line in the tiles below this level. */
export function mapWithBorders(cz: C, url: (z: number, x: number, y: number) => string, mapMax: number, credit: string,
  countries: Country[], ink: MapInk, thin = 1, from = 0): import("cesium").ImageryProvider {
  const tilingScheme = new cz.WebMercatorTilingScheme();
  const rings = mapMax > 16 ? landBorders(countries) : borderRings(countries);     // (the landscape has its own shore)
  const SKIP = document.createElement("canvas");               // "no tile of ours here": the globe uses the level above
  const parents = new Map<string, Promise<HTMLImageElement>>();   // the last-level tiles being enlarged (a few are shared by many)
  const parent = (z: number, x: number, y: number) => {
    const k = `${z}/${x}/${y}`;
    let p = parents.get(k);
    if (p) { parents.delete(k); parents.set(k, p); return p; }
    p = loadImage(url(z, x, y));
    parents.set(k, p);
    if (parents.size > 24) parents.delete(parents.keys().next().value!);
    return p;
  };
  const provider = {
    tilingScheme, rectangle: tilingScheme.rectangle, tileWidth: BORDER_TILE, tileHeight: BORDER_TILE, minimumLevel: 0, maximumLevel: Math.max(18, mapMax),
    tileDiscardPolicy: { isReady: () => true, shouldDiscardImage: (img: unknown) => img === SKIP },
    errorEvent: new cz.Event(), credit: new cz.Credit(credit), proxy: undefined, hasAlphaChannel: false,
    getTileCredits: () => [],
    pickFeatures: () => undefined,
    requestImage: async (x: number, y: number, level: number) => {
      const n = 2 ** level, scale = BORDER_TILE * n;
      // (from near the ground the line - good to some kilometres - would be a band across a field: not on a map drawn that close)
      const crossed = level >= from && !(mapMax > 16 && level > 15) && borderRuns(rings, x / n, y / n, scale, BORDER_TILE, BORDER_TILE, borderWidth(level) + 4).length > 0;
      borderTileStats.drawn++;
      if (!crossed) { borderTileStats.empty++; return level > mapMax ? SKIP : loadImage(url(level, x, y)); }
      const up = Math.max(0, level - mapMax), f = 2 ** up;
      const img = await (up ? parent(mapMax, Math.floor(x / f), Math.floor(y / f)) : loadImage(url(level, x, y)));
      const t0 = performance.now();
      // (as many pixels as the picture has: a sharp tile stays sharp under its border)
      const px = Math.max(BORDER_TILE, img.width), c = Object.assign(document.createElement("canvas"), { width: px, height: px });
      const ctx = c.getContext("2d")!;
      ctx.scale(px / BORDER_TILE, px / BORDER_TILE);
      const sw = img.width / f, sh = img.height / f;
      ctx.drawImage(img, (x % f) * sw, (y % f) * sh, sw, sh, 0, 0, BORDER_TILE, BORDER_TILE);
      strokeBorders(ctx, rings, x / n, y / n, scale, BORDER_TILE, BORDER_TILE, level, ink, thin);
      const ms = performance.now() - t0;
      borderTileStats.ms += ms; if (ms > borderTileStats.maxMs) borderTileStats.maxMs = ms;
      return c;
    },
  };
  return provider as unknown as import("cesium").ImageryProvider;
}

export interface Rect { x: number; y: number; w: number; h: number }
interface NamesInput {
  countries: Country[]; places: Place[]; lang: string; ink: MapInk; family: string;
  /** the most names at once (each is a few textured squares a frame: fewer in the light mode) */
  max: number;
  /** what the names must not cover: the objects' own labels, the events, the user's places (screen boxes) */
  taken: () => Rect[];
  /** the map itself is on screen: before it, no names (they stood on nothing) */
  ready: () => boolean;
  /** for the tests: the names on screen after each pass, and what the pass cost */
  onShown?: (names: string[], zoom: number, ms: number, towns: number) => void;
}

const R_EARTH = 6371008;

/** The zoom of a flat map that would show the ground at the middle of the screen at this size, and the camera's
 *  distance to that ground. */
function globeZoom(cz: C, w: Widget): { z: number; dist: number } {
  const cv = w.scene.canvas, cam = w.camera;
  const mid = cam.pickEllipsoid(new cz.Cartesian2(cv.clientWidth / 2, cv.clientHeight / 2));
  const dist = mid ? cz.Cartesian3.distance(cam.positionWC, mid) : Math.max(1, cam.positionCartographic.height);
  const lat = mid ? cz.Cartographic.fromCartesian(mid).latitude : cam.positionCartographic.latitude;
  const fovy = (cam.frustum as import("cesium").PerspectiveFrustum).fovy ?? 1;
  const mpp = (dist * 2 * Math.tan(fovy / 2)) / Math.max(1, cv.clientHeight);
  return { z: Math.log2((156543.03392 * Math.max(0.05, Math.cos(lat))) / Math.max(1e-6, mpp)), dist };
}

/** The names over the globe: made / removed a few times a second after the camera moved. Returns the stop. */
export function globeNames(cz: C, w: Widget, inp: NamesInput): () => void {
  const labels = w.scene.primitives.add(new cz.LabelCollection()) as import("cesium").LabelCollection;
  const dots = w.scene.primitives.add(new cz.PointPrimitiveCollection()) as import("cesium").PointPrimitiveCollection;
  // under the objects' labels and the tracks' own (those collections are made again later: they stay above)
  w.scene.primitives.lowerToBottom(labels); w.scene.primitives.lowerToBottom(dots);
  const he = inp.lang === "he";
  const fill = cz.Color.fromCssColorString(inp.ink.name), halo = cz.Color.fromCssColorString(inp.ink.nameHalo).withAlpha(1);
  const countryFill = cz.Color.fromCssColorString(inp.ink.country);
  const fonts = { big: `600 12px ${inp.family}`, small: `600 11px ${inp.family}`, country: `600 11px ${inp.family}` };
  const measure = document.createElement("canvas").getContext("2d");
  const widths = new Map<string, number>();
  const widthOf = (font: string, text: string) => {
    const k = font.slice(0, 8) + text;
    let v = widths.get(k);
    if (v === undefined) { if (measure) { measure.font = font; v = measure.measureText(text).width; } else v = text.length * 6.4; widths.set(k, v); }
    return v;
  };
  // candidates in the order they are placed: places by importance, then the countries
  interface Cand { key: string; text: string; font: string; lon: number; lat: number; place: Place | null; country: Country | null; pos: import("cesium").Cartesian3 | null }
  const cands: Cand[] = [];
  for (const p of [...inp.places].sort((a, b) => a.r - b.r)) {
    const name = he && p.h ? p.h : p.n;
    if (name) cands.push({ key: `p${p.x},${p.y},${name}`, text: p.a ? "✈ " + name : name, font: p.r <= 3 ? fonts.big : fonts.small, lon: p.x, lat: p.y, place: p, country: null, pos: null });
  }
  for (const c of [...inp.countries].sort((a, b) => a.r - b.r)) {
    const name = he && c.h ? c.h : c.n;
    if (name) cands.push({ key: `c${name}`, text: name, font: fonts.country, lon: c.x, lat: c.y, place: null, country: c, pos: null });
  }
  const live = new Map<string, { label: import("cesium").Label; dot: import("cesium").PointPrimitive | null }>();
  const scratch = new cz.Cartographic(), toCam = new cz.Cartesian3(), win = new cz.Cartesian2();

  const pass = () => {
    if (w.isDestroyed()) return;
    const t0 = performance.now();
    const cv = w.scene.canvas, W = cv.clientWidth, H = cv.clientHeight, cam = w.camera.positionWC;
    const { z, dist } = globeZoom(cz, w);
    const boxes: Rect[] = inp.taken().filter((b) => Number.isFinite(b.x) && Number.isFinite(b.y));
    const free = (b: Rect) => !boxes.some((k) => b.x < k.x + k.w && k.x < b.x + b.w && b.y < k.y + k.h && k.y < b.y + b.h);
    const want = new Map<string, { c: Cand; pos: import("cesium").Cartesian3 }>();
    const horizon = R_EARTH * R_EARTH, maxRank = placeMaxRank(z);
    for (const c of cands) {
      if (want.size >= inp.max) break;
      if (c.place ? c.place.r > maxRank : !countryShown(c.country!, z)) continue;           // (z: the nearest ground)
      const p0 = (c.pos ??= cz.Cartesian3.fromDegrees(c.lon, c.lat, 0));
      if (cz.Cartesian3.dot(p0, cam) < horizon) continue;                    // behind the earth's edge
      // a tilted view shows far ground small: each name is judged by the scale of its own place (else the horizon
      // fills with names), and not at all where the ground is seen nearly edge-on
      const far = cz.Cartesian3.subtract(cam, p0, toCam), d = cz.Cartesian3.magnitude(far);
      if (cz.Cartesian3.dot(far, p0) / (d * cz.Cartesian3.magnitude(p0)) < 0.3) continue;
      const zc = Math.min(z, z + Math.log2(dist / Math.max(1, d)));
      if (c.place ? !placeShown(c.place, zc) : !countryShown(c.country!, zc)) continue;
      const s = cz.SceneTransforms.worldToWindowCoordinates(w.scene, p0, win);
      if (!s || s.x < -40 || s.x > W + 40 || s.y < -10 || s.y > H + 10) continue;
      const tw = widthOf(c.font, c.text) + 8;
      const box = c.place ? { x: s.x + 4, y: s.y - 8, w: tw, h: 16 } : { x: s.x - tw / 2, y: s.y - 7, w: tw, h: 14 };
      if (!free(box)) continue;
      boxes.push(box);
      // near the ground the name stands on the ground (else it slides off its place as the camera tilts); asked
      // only for the names that are shown - the ground's height is a search in the loaded tiles
      let pos = p0;
      if (z >= 7) {
        scratch.longitude = (c.lon * Math.PI) / 180; scratch.latitude = (c.lat * Math.PI) / 180; scratch.height = 0;
        const g = w.scene.globe.getHeight(scratch);
        if (g !== undefined && Number.isFinite(g) && g > 1) pos = cz.Cartesian3.fromDegrees(c.lon, c.lat, g);
      }
      want.set(c.key, { c, pos });
    }
    let changed = false;
    for (const [k, v] of live) if (!want.has(k)) { labels.remove(v.label); if (v.dot) dots.remove(v.dot); live.delete(k); changed = true; }
    for (const [k, { c, pos }] of want) {
      const have = live.get(k);
      if (have) {
        if (!cz.Cartesian3.equalsEpsilon(have.label.position, pos, 0, 0.5)) { have.label.position = pos; if (have.dot) have.dot.position = pos; changed = true; }
        continue;
      }
      const label = labels.add({ position: pos, text: visualOrder(c.text), font: c.font, fillColor: c.place ? fill : countryFill, outlineColor: halo, outlineWidth: 2.5,
        style: cz.LabelStyle.FILL_AND_OUTLINE, verticalOrigin: cz.VerticalOrigin.CENTER,
        horizontalOrigin: c.place ? cz.HorizontalOrigin.LEFT : cz.HorizontalOrigin.CENTER, pixelOffset: new cz.Cartesian2(c.place ? 6 : 0, 0),
        disableDepthTestDistance: Number.POSITIVE_INFINITY });
      const dot = c.place && !c.place.a ? dots.add({ position: pos, pixelSize: c.place.r <= 3 ? 5 : 4, color: fill, outlineColor: halo, outlineWidth: 1,
        disableDepthTestDistance: Number.POSITIVE_INFINITY }) : null;
      live.set(k, { label, dot });
      changed = true;
    }
    inp.onShown?.([...want.values()].map((v) => v.c.text), z, performance.now() - t0, [...want.values()].filter((v) => v.c.place).length);
    if (changed) w.scene.requestRender();
  };

  // after a frame, when the camera is not where the last pass saw it - at most ~5 times a second, and once more
  // when it comes to rest
  let last = 0, timer = 0, seen = new cz.Matrix4();
  const check = () => {
    if (!inp.ready()) return;
    if (cz.Matrix4.equalsEpsilon(w.camera.viewMatrix, seen, 1e-9) && last) return;
    const now = performance.now();
    if (now - last < 200) { if (!timer) timer = window.setTimeout(() => { timer = 0; check(); }, 210 - (now - last)); return; }
    last = now; seen = cz.Matrix4.clone(w.camera.viewMatrix, seen);
    pass();
  };
  const off = w.scene.postRender.addEventListener(check);
  // the ground's heights and the tiles arrive after the camera stopped: look again while the globe loads
  const offTiles = w.scene.globe.tileLoadProgressEvent.addEventListener((n: number) => { if (n === 0) { last = 0; w.scene.requestRender(); } });
  check();
  w.scene.requestRender();
  return () => {
    off(); offTiles(); window.clearTimeout(timer);
    if (w.isDestroyed()) return;
    w.scene.primitives.remove(labels); w.scene.primitives.remove(dots);
    w.scene.requestRender();
  };
}
