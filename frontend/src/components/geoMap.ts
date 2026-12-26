/* CC22: the map's own parts that know nothing of React: the Web-Mercator projection, and the offline map's country borders
   and place names (loaded once). */
import type { Country } from "../worldCountries";

/* --------------------------------------------------------------- projection */
const LAT_MAX = 85.05112878;
export const mx = (lon: number) => (lon + 180) / 360;
export const my = (lat: number) => {
  const s = Math.sin((Math.max(-LAT_MAX, Math.min(LAT_MAX, lat)) * Math.PI) / 180);
  return 0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI);
};

let countriesP: Promise<Country[]> | null = null;
export const loadCountries = () => (countriesP ??= import("../worldCountries").then((m) => m.COUNTRIES));
/** Place / airport names for the offline map (x lon, y lat, n English, h Hebrew, r rank: 1 = most important). */
export interface Place { x: number; y: number; n: string; h: string; r: number; a?: number }
let placesP: Promise<Place[]> | null = null;
export const loadPlaces = () => (placesP ??= fetch("/api/basemap/places").then((r) => r.json()).then((d) => d.places as Place[]).catch(() => []));

/* --------------------------------------------------------------- country borders (FI 5b) */
/** A country's ring in Web-Mercator world units (0..1), with its box. */
export interface BorderRing { x0: number; y0: number; x1: number; y1: number; pts: Float64Array; line?: boolean }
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

const NEAR = 0.08 / 360;                                     // how far the simplified lines of two neighbours part (0.08 degrees)
const linesOf = new WeakMap<Country[], BorderRing[]>();
/** The borders between two countries only: their outline along a sea is left out - on a ground that has its own shore, finer than
 *  these outlines, a dashed line cut across every bay and island. */
export function landBorders(countries: Country[]): BorderRing[] {
  let out = linesOf.get(countries);
  if (out) return out;
  out = [];
  const rings = borderRings(countries), of: number[] = [];
  countries.forEach((c, i) => c.p.forEach(() => of.push(i)));
  const beside = (x: number, y: number, me: number) => rings.some((r, k) => {
    if (of[k] === me || x < r.x0 - NEAR || x > r.x1 + NEAR || y < r.y0 - NEAR || y > r.y1 + NEAR) return false;
    const p = r.pts;
    for (let i = 0; i < p.length; i += 2) {
      const j = i + 2 < p.length ? i + 2 : 0, dx = p[j] - p[i], dy = p[j + 1] - p[i + 1], l = dx * dx + dy * dy;
      const t = l ? Math.max(0, Math.min(1, ((x - p[i]) * dx + (y - p[i + 1]) * dy) / l)) : 0;
      if (Math.hypot(x - p[i] - t * dx, y - p[i + 1] - t * dy) < NEAR) return true;
    }
    return false;
  });
  rings.forEach((r, k) => {
    const p = r.pts, n = p.length / 2;
    let cur: number[] = [];
    const end = () => {
      if (cur.length > 2) {
        const xs = cur.filter((_, i) => i % 2 === 0), ys = cur.filter((_, i) => i % 2 === 1);
        out!.push({ x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys), pts: Float64Array.from(cur), line: true });
      }
      cur = [];
    };
    let was = false;
    for (let i = 0; i <= n; i++) {                           // (once round, and back to the first point)
      const x = p[2 * (i % n)], y = p[2 * (i % n) + 1], here = beside(x, y, of[k]);
      if (here && was && !beside((x + cur[cur.length - 2]) / 2, (y + cur[cur.length - 1]) / 2, of[k])) end();     // (a long way by sea)
      if (here) cur.push(x, y); else end();
      was = here;
    }
    end();
  });
  linesOf.set(countries, out);
  return out;
}

/** The border's width (pixels) at a zoom: thin over the whole world, 2 px from a country's scale. */
export const borderWidth = (z: number) => (z < 3 ? 0.8 : z < 4 ? 1.1 : z < 7 ? 1.5 : 2);
export const BORDER_DASH = [7, 3];                         // dashed, so it is not taken for a road
const DASH_LEN = BORDER_DASH[0] + BORDER_DASH[1];

/** A piece of a border inside the picture: pixels [x0, y0, x1, y1, ...] and how far along its ring it starts
 *  (the dash pattern's phase - so a line cut by a tile's edge goes on in the next tile with no jump). */
interface BorderRun { off: number; pts: number[] }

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
      if (i === n && (closed || r.line)) break;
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
   picture's - the globe shows a tile larger than it is (2 to 4 times in the light mode), and the line with it. */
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
/** The town nearest to a place, and how far (metres): said where no town is in the picture - a flight in open country is somewhere too. */
export function nearestTown(places: Place[], lat: number, lon: number): { place: Place; m: number } | null {
  let best: { place: Place; m: number } | null = null;
  const k = Math.cos((lat * Math.PI) / 180);
  for (const p of places) {
    if (p.a) continue;
    const m = 111320 * Math.hypot(p.y - lat, (((p.x - lon + 540) % 360) - 180) * k);
    if (m < 200e3 && (!best || m < best.m)) best = { place: p, m };
  }
  return best;
}
export const placeShown = (p: Place, z: number) => z >= 3 && p.r <= placeMaxRank(z) && (!p.a || z >= 8);
export const countryShown = (c: Country, z: number) => c.r <= z + 2.5 && z < 9;

