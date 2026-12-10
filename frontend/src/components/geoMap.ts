/* CC22: the map's own parts that know nothing of React (from GeoChart.tsx): the Web-Mercator projection, fitting a
   view to tracks, the tiles shared by every map (fetched through the app, an LRU cache), the attributions, and the
   offline map's country borders and place names (loaded once). */
import type { Country } from "../worldCountries";

export interface Track { id: string; lon: Float64Array; lat: Float64Array; t: Float64Array }
/** cx, cy: map centre in Web-Mercator world units (0..1); z: zoom (256 * 2^z pixels across the world). */
export interface View { cx: number; cy: number; z: number }

/* The offline map: tiles the app draws itself from bundled data (terrain, water, roads), so a map
   works on a machine with no internet; also what fills in for an online tile that cannot be had. */
export const OFFLINE_MAXZ = 14;
export const offlineSrc = (dark: boolean) => (dark ? "offline_topo_dark" : "offline_topo");
export const OVERLAY: Record<string, string> = { light: "light_ref", dark: "dark_ref" };    // labels, drawn over the map
const ESRI_ATT = "Esri, HERE, Garmin, © OpenStreetMap contributors, GIS User Community";
export const ATTRIB: Record<string, string> = {
  osm: "© OpenStreetMap contributors", esri: ESRI_ATT, light: ESRI_ATT, dark: ESRI_ATT,
  satellite: "Tiles © Esri — Esri, Maxar, Earthstar Geographics, GIS User Community",
  satroads: "Tiles © Esri — Esri, Maxar, Earthstar Geographics, HERE, Garmin, © OpenStreetMap contributors, GIS User Community",
  topo: "© OpenStreetMap contributors, SRTM | © OpenTopoMap (CC-BY-SA)",
  offline: "Natural Earth · Terrain Tiles (Mapzen: SRTM, GMTED2010, ETOPO1) · © OpenStreetMap contributors",
};

/* --------------------------------------------------------------- projection */
const LAT_MAX = 85.05112878;
export const mx = (lon: number) => (lon + 180) / 360;
export const my = (lat: number) => {
  const s = Math.sin((Math.max(-LAT_MAX, Math.min(LAT_MAX, lat)) * Math.PI) / 180);
  return 0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI);
};
export const lonOf = (x: number) => x * 360 - 180;
export const latOf = (y: number) => (Math.atan(Math.sinh(Math.PI * (1 - 2 * y))) * 180) / Math.PI;

/** Longitudes given as 0..360 are shown as -180..180, like the map. */
export function normLon(lon: Float64Array): Float64Array {
  let lo = Infinity, hi = -Infinity;
  for (const v of lon) if (Number.isFinite(v)) { if (v < lo) lo = v; if (v > hi) hi = v; }
  if (lo >= 0 && hi > 180 && hi <= 360) return Float64Array.from(lon, (v) => (v > 180 ? v - 360 : v));
  return lon;
}

export const HINT_PREF = "mapHintSeen";
export const reducedMotion = () => { try { return window.matchMedia("(prefers-reduced-motion: reduce)").matches; } catch { return false; } };

export function fitView(tracks: Track[], w: number, h: number): View | null {
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const t of tracks) for (let i = 0; i < t.lon.length; i++) {
    const a = t.lon[i], b = t.lat[i];
    if (!Number.isFinite(a) || !Number.isFinite(b) || Math.abs(b) > 90 || Math.abs(a) > 360) continue;
    const X = mx(a), Y = my(b);
    if (X < x0) x0 = X; if (X > x1) x1 = X; if (Y < y0) y0 = Y; if (Y > y1) y1 = Y;
  }
  if (!Number.isFinite(x0)) return null;
  const dx = Math.max(x1 - x0, 2e-9) * 1.25, dy = Math.max(y1 - y0, 2e-9) * 1.25;
  const z = Math.log2(Math.min(w / dx, h / dy) / 256);
  return { cx: (x0 + x1) / 2, cy: (y0 + y1) / 2, z: Math.max(1, Math.min(21, z)) };
}

/* --------------------------------------------------------------- tiles (shared by every map) */
const tileCache = new Map<string, HTMLImageElement | "failed">();
const loading = new Set<string>();
let listeners: (() => void)[] = [];
/** Called whenever a tile arrives or fails (every map redraws); returns the unsubscribe. */
export function onTile(f: () => void): () => void {
  listeners.push(f);
  return () => { listeners = listeners.filter((g) => g !== f); };
}
/** A tile already asked for: its picture, "failed", or undefined (not yet). */
export const tileState = (key: string) => tileCache.get(key);
export function getTile(src: string, z: number, x: number, y: number): HTMLImageElement | null {
  const key = `${src}/${z}/${x}/${y}`;
  const hit = tileCache.get(key);
  if (hit === "failed") return null;
  if (hit) { tileCache.delete(key); tileCache.set(key, hit); return hit; }          // LRU order
  if (!loading.has(key) && loading.size < 24) {
    loading.add(key);
    const img = new Image();
    img.onload = () => { loading.delete(key); tileCache.set(key, img); trim(); listeners.forEach((f) => f()); };
    img.onerror = () => { loading.delete(key); tileCache.set(key, "failed"); listeners.forEach((f) => f()); };
    img.src = `/api/tiles/${key}`;
  }
  return null;
}
function trim() {
  while (tileCache.size > 800) tileCache.delete(tileCache.keys().next().value!);
}

let countriesP: Promise<Country[]> | null = null;
export const loadCountries = () => (countriesP ??= import("../worldCountries").then((m) => m.COUNTRIES));
/** Place / airport names for the offline map (x lon, y lat, n English, h Hebrew, r rank: 1 = most important). */
export interface Place { x: number; y: number; n: string; h: string; r: number; a?: number }
let placesP: Promise<Place[]> | null = null;
export const loadPlaces = () => (placesP ??= fetch("/api/basemap/places").then((r) => r.json()).then((d) => d.places as Place[]).catch(() => []));

/* --------------------------------------------------------------- country borders (FI 5b: one line for the flat map and the globe) */
/** A country's ring in Web-Mercator world units (0..1), with its box. */
export interface BorderRing { x0: number; y0: number; x1: number; y1: number; pts: Float64Array }
const ringsOf = new WeakMap<Country[], BorderRing[]>();
/** Every ring of the countries, projected once. */
export function borderRings(countries: Country[]): BorderRing[] {
  let rings = ringsOf.get(countries);
  if (rings) return rings;
  rings = [];
  for (const c of countries) for (const poly of c.p) {
    const pts = new Float64Array(poly.length);
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (let i = 0; i < poly.length; i += 2) {
      const X = mx(poly[i] / 100), Y = my(poly[i + 1] / 100);
      pts[i] = X; pts[i + 1] = Y;
      if (X < x0) x0 = X; if (X > x1) x1 = X; if (Y < y0) y0 = Y; if (Y > y1) y1 = Y;
    }
    rings.push({ x0, y0, x1, y1, pts });
  }
  ringsOf.set(countries, rings);
  return rings;
}

/** The border's width (pixels) at a zoom: thin over the whole world, 2 px from a country's scale. */
export const borderWidth = (z: number) => (z < 3 ? 0.8 : z < 4 ? 1.1 : z < 7 ? 1.5 : 2);
export const BORDER_DASH = [7, 3];                         // dashed, so it is not taken for a road
const DASH_LEN = BORDER_DASH[0] + BORDER_DASH[1];

/** A piece of a border inside the picture: pixels [x0, y0, x1, y1, ...] and how far along its ring it starts
 *  (the dash pattern's phase - so a line cut by a tile's edge goes on in the next tile with no jump). */
export interface BorderRun { off: number; pts: number[] }

/** The borders' pieces that cross a picture of w x h pixels whose top-left corner is the world point (ox, oy) at
 *  `scale` pixels per world; each segment is clipped to the picture (+ pad), so the numbers stay small at any zoom. */
export function borderRuns(rings: BorderRing[], ox: number, oy: number, scale: number, w: number, h: number, pad = 4): BorderRun[] {
  const runs: BorderRun[] = [];
  const lo = -pad, hiX = w + pad, hiY = h + pad;
  for (const r of rings) {
    if ((r.x1 - ox) * scale < lo || (r.x0 - ox) * scale > hiX || (r.y1 - oy) * scale < lo || (r.y0 - oy) * scale > hiY) continue;
    const p = r.pts, n = p.length;
    const closed = p[0] === p[n - 2] && p[1] === p[n - 1];
    let cum = 0, cur: BorderRun | null = null;
    let ax = (p[0] - ox) * scale, ay = (p[1] - oy) * scale;
    for (let i = 2; i <= n; i += 2) {
      if (i === n && closed) break;
      const j = i === n ? 0 : i;                              // (a ring left open in the data is closed here)
      const bx = (p[j] - ox) * scale, by = (p[j + 1] - oy) * scale;
      const dx = bx - ax, dy = by - ay, len = Math.hypot(dx, dy);
      // Liang-Barsky: the part of a..b inside the picture
      let t0 = 0, t1 = 1, inside = len > 0;
      const edges = [-dx, ax - lo, dx, hiX - ax, -dy, ay - lo, dy, hiY - ay];
      for (let e = 0; e < 8 && inside; e += 2) {
        const pp = edges[e], q = edges[e + 1];
        if (pp === 0) { if (q < 0) inside = false; continue; }
        const t = q / pp;
        if (pp < 0) { if (t > t1) inside = false; else if (t > t0) t0 = t; }
        else if (t < t0) inside = false; else if (t < t1) t1 = t;
      }
      if (!inside) cur = null;
      else {
        const ex = ax + dx * t1, ey = ay + dy * t1;
        if (cur && t0 === 0) cur.pts.push(ex, ey);
        else { cur = { off: (cum + t0 * len) % DASH_LEN, pts: [ax + dx * t0, ay + dy * t0, ex, ey] }; runs.push(cur); }
        if (t1 < 1) cur = null;
      }
      cum += len; ax = bx; ay = by;
    }
  }
  return runs;
}

/** The colours of what the app draws over a map (index.css: --map-*, both themes; over a photo the light set). */
export interface MapInk { border: string; halo: string; name: string; nameHalo: string; country: string }
export function mapInk(onPhoto: boolean): MapInk {
  const css = getComputedStyle(document.documentElement);
  const v = (k: string) => css.getPropertyValue(`--map-${onPhoto ? "photo-" : ""}${k}`).trim();
  return { border: v("border"), halo: v("border-halo"), name: v("name"), nameHalo: v("name-halo"), country: v("country") };
}

type Ctx2D = Pick<CanvasRenderingContext2D, "beginPath" | "moveTo" | "lineTo" | "stroke" | "setLineDash" | "lineWidth" | "strokeStyle" | "lineDashOffset" | "lineJoin">;
/** Country borders as the app draws them: a halo under each (so it reads on any land; not over the whole world -
 *  too busy), then the dashed line. Returns the number of pieces drawn (0: nothing of a border in this picture). */
export function strokeBorders(ctx: Ctx2D, rings: BorderRing[], ox: number, oy: number, scale: number, w: number, h: number, z: number,
  ink: Pick<MapInk, "border" | "halo">, thin = 1): number {
  const lw = borderWidth(z) * thin;
  const runs = borderRuns(rings, ox, oy, scale, w, h, lw + 4);
  if (!runs.length) return 0;
  const trace = (r: BorderRun) => { ctx.moveTo(r.pts[0], r.pts[1]); for (let i = 2; i < r.pts.length; i += 2) ctx.lineTo(r.pts[i], r.pts[i + 1]); };
  ctx.lineJoin = "round";
  if (z >= 3) {
    ctx.setLineDash([]); ctx.lineWidth = lw + 2.2 * thin; ctx.strokeStyle = ink.halo;
    ctx.beginPath(); for (const r of runs) trace(r); ctx.stroke();
  }
  ctx.setLineDash(BORDER_DASH); ctx.lineWidth = lw; ctx.strokeStyle = ink.border;
  for (const r of runs) { ctx.lineDashOffset = r.off; ctx.beginPath(); trace(r); ctx.stroke(); }
  ctx.setLineDash([]); ctx.lineDashOffset = 0;
  return runs.length;
}

/* The globe's border tiles (256 px, Web-Mercator z / x / y), drawn here. A tile with no border in it - most of
   them from a town's scale on - is one shared 1-pixel picture; the last 64 drawn are kept (16 MB of pixels: the
   globe asks again for a tile when the switch or the layer under it changes). `thin`: the line's width against the
   flat map's - the globe shows a tile larger than it is (2 to 4 times in the light mode), and the line with it. */
export const BORDER_TILE = 256;
const TILE_KEEP = 64;
const borderTiles = new Map<string, HTMLCanvasElement>();
let emptyTile: HTMLCanvasElement | null = null;
/** For measuring (and the tests): tiles drawn, the empty ones among them, served from the kept ones, time spent drawing. */
export const borderTileStats = { drawn: 0, empty: 0, kept: 0, ms: 0, maxMs: 0 };
export function borderTile(countries: Country[], z: number, x: number, y: number, ink: Pick<MapInk, "border" | "halo">, thin = 1): HTMLCanvasElement {
  const key = `${ink.border}|${ink.halo}|${thin}|${z}/${x}/${y}`;
  const hit = borderTiles.get(key);
  if (hit) { borderTiles.delete(key); borderTiles.set(key, hit); borderTileStats.kept++; return hit; }
  const t0 = performance.now();
  const n = 2 ** z, scale = BORDER_TILE * n;
  const rings = borderRings(countries);
  let c: HTMLCanvasElement;
  if (!borderRuns(rings, x / n, y / n, scale, BORDER_TILE, BORDER_TILE, borderWidth(z) + 4).length) {
    c = emptyTile ??= Object.assign(document.createElement("canvas"), { width: 1, height: 1 });
    borderTileStats.empty++;
  } else {
    c = Object.assign(document.createElement("canvas"), { width: BORDER_TILE, height: BORDER_TILE });
    strokeBorders(c.getContext("2d")!, rings, x / n, y / n, scale, BORDER_TILE, BORDER_TILE, z, ink, thin);
    borderTiles.set(key, c);
    if (borderTiles.size > TILE_KEEP) borderTiles.delete(borderTiles.keys().next().value!);
  }
  const ms = performance.now() - t0;
  borderTileStats.drawn++; borderTileStats.ms += ms; if (ms > borderTileStats.maxMs) borderTileStats.maxMs = ms;
  return c;
}

/* --------------------------------------------------------------- names (one rule for both maps: which names at which zoom) */
/** Places by importance, more as you zoom in: cities first; towns from zoom ~9; villages only from zoom 11. */
export const placeMaxRank = (z: number) => (z < 4 ? 2 : z < 5 ? 3 : z < 6 ? 4 : z < 9 ? 5 : z < 11 ? 6 : z < 12 ? 8 : 9);
export const placeShown = (p: Place, z: number) => z >= 3 && p.r <= placeMaxRank(z) && (!p.a || z >= 8);
export const countryShown = (c: Country, z: number) => c.r <= z + 2.5 && z < 9;

