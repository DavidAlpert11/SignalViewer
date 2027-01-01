/* WA-7: the reference's track read in space, as plain lines of longitude, latitude, height (Globe3D.tsx draws them, on any
   graphics): its shadow on the ground, a curtain of verticals between the two, and the vehicle's outline along it with
   its heading, pitch and roll. Pure (relief.test.ts). The heights are true: nothing is stretched. */
import type { MapObject } from "./store/model";
import { fitRange, heightAt, type Track3 } from "./components/globe3dParts";
import { groundDistance } from "./mapObjects";

export interface ReliefLine { kind: "ground" | "drop" | "craft"; points: [number, number, number][];
  /** of a line on the ground: the track over each of its points (what hangs between the two is the curtain) */ top?: number[] }
const DROPS = 60, CRAFT = 8, M_DEG = 111_194.9;

/** The outline of a craft, forward / right / up, its half length 1: a nose, two wing tips, a fin. */
const OUTLINE: [number, number, number][][] = [[[1, 0, 0], [-0.8, 0.8, 0], [-0.4, 0, 0], [-0.8, -0.8, 0], [1, 0, 0]], [[-0.4, 0, 0], [-0.9, 0, 0.45], [-0.8, 0, 0]]];

export function reliefLines(o: MapObject, tr: Track3, unit: "auto" | "deg" | "rad" = "auto"): ReliefLine[] {
  const n = tr.t.length;
  const at: { i: number; s: number; h: number; g: number; part: number }[] = [];
  let s = 0, last = -1, part = 0;
  for (let i = 0; i < n; i++) {                        // every sample with a place, and how far along the way it is
    const h = heightAt(o, tr, i);
    if (!Number.isFinite(tr.lat[i]) || !Number.isFinite(tr.lon[i]) || !Number.isFinite(h)) { part++; continue; }
    if (last >= 0) s += groundDistance(tr.lat[last], tr.lon[last], tr.lat[i], tr.lon[i]);
    const g = tr.ground ? tr.ground[i] : 0;
    at.push({ i, s, h, g: Number.isFinite(g) ? g : 0, part });
    last = i;
  }
  if (at.length < 2 || !(s > 0)) return [];
  const every = (k: number) => {                        // k places evenly along the way, not in time (a hover is one place)
    const out: typeof at = [];
    let j = 0;
    for (let q = 0; q < k; q++) { const want = ((q + 0.5) / k) * s; while (j < at.length - 1 && at[j].s < want) j++; if (out.at(-1) !== at[j]) out.push(at[j]); }
    return out;
  };
  const P = (a: (typeof at)[number], h: number): [number, number, number] => [tr.lon[a.i], tr.lat[a.i], h];
  // on the ground, or a little over it where the vehicle is under the ground known here: never a line under the map
  const low = (a: (typeof at)[number]) => Math.min(a.g + 1, a.h);
  const out: ReliefLine[] = [], shadow = every(600);
  for (let a = 0, b = 1; a < shadow.length; a = b++) {    // a line for each stretch it has a place in: none across a hole
    while (b < shadow.length && shadow[b].part === shadow[a].part) b++;
    if (b - a > 1) out.push({ kind: "ground", points: shadow.slice(a, b).map((x) => P(x, low(x))), top: shadow.slice(a, b).map((x) => x.h) });
  }
  for (const a of every(DROPS)) if (a.h - low(a) > 1) out.push({ kind: "drop", points: [P(a, a.h), P(a, low(a))] });
  if (!tr.yaw) return out;                             // (never from the course: an attitude nobody recorded)
  let la0 = Infinity, la1 = -Infinity, lo0 = Infinity, lo1 = -Infinity;
  for (const a of at) { la0 = Math.min(la0, tr.lat[a.i]); la1 = Math.max(la1, tr.lat[a.i]); lo0 = Math.min(lo0, tr.lon[a.i]); lo1 = Math.max(lo1, tr.lon[a.i]); }
  const size = Math.max(1, groundDistance(la0, lo0, la1, lo1) * 0.011);         // small: the way it stood, not a second vehicle over the model
  const rad = (v: Float32Array | null | undefined, u: string | undefined, i: number, none: number) => {
    const x = v ? v[i] : NaN;
    return !Number.isFinite(x) ? none : unit === "rad" || (unit === "auto" && u === "rad") ? x : (x * Math.PI) / 180;
  };
  for (const a of every(CRAFT)) {
    const y = rad(tr.yaw, tr.units.yaw, a.i, NaN), p = rad(tr.pitch, tr.units.pitch, a.i, 0), r = rad(tr.roll, tr.units.roll, a.i, 0);
    if (!Number.isFinite(y)) continue;
    const mLon = M_DEG * Math.cos((tr.lat[a.i] * Math.PI) / 180);
    for (const part of OUTLINE) out.push({ kind: "craft", points: part.map(([f, right, up]) => {
      const r1 = right * Math.cos(r) + up * Math.sin(r), u1 = -right * Math.sin(r) + up * Math.cos(r);   // roll right: the right wing down
      const f2 = f * Math.cos(p) - u1 * Math.sin(p), u2 = f * Math.sin(p) + u1 * Math.cos(p);             // pitch up: the nose up
      const e = f2 * Math.sin(y) + r1 * Math.cos(y), nn = f2 * Math.cos(y) - r1 * Math.sin(y);
      return [tr.lon[a.i] + (e * size) / mLon, tr.lat[a.i] + (nn * size) / M_DEG, a.h + u2 * size];
    }) });
  }
  return out;
}

/** The heading (radians) a camera looks in to see a track from its side: across the line it is longest along, the one of
 *  the two that looks more to the north (the map keeps its usual sense). */
export function sideOf(tr: Pick<Track3, "lat" | "lon">): number | null {
  let n = 0, mx = 0, my = 0;
  const each = (f: (x: number, y: number) => void) => { for (let i = 0; i < tr.lat.length; i++) if (Number.isFinite(tr.lat[i]) && Number.isFinite(tr.lon[i])) f(tr.lon[i], tr.lat[i]); };
  each((x, y) => { n++; mx += x; my += y; });
  if (n < 2) return null;
  mx /= n; my /= n;
  const c = Math.cos((my * Math.PI) / 180);
  let xx = 0, yy = 0, xy = 0;
  each((x, y) => { const e = (x - mx) * c, d = y - my; xx += e * e; yy += d * d; xy += e * d; });
  if (!(xx + yy > 0)) return null;
  const along = 0.5 * Math.atan2(2 * xy, xx - yy);                // from east, counter-clockwise: the longest direction
  const look = Math.PI / 2 - along + Math.PI / 2;                  // its bearing + 90 degrees
  return Math.cos(look) >= -1e-9 ? look : look + Math.PI;
}

/** How deep a track is as the camera looks along `look` (radians): 0 a line across the view, 1 as deep as it is long (a loop). */
export function depthOf(tr: Pick<Track3, "lat" | "lon">, look: number): number {
  let la0 = Infinity, la1 = -Infinity, lo0 = Infinity, lo1 = -Infinity;
  const each = (f: (x: number, y: number) => void) => { for (let i = 0; i < tr.lat.length; i++) if (Number.isFinite(tr.lat[i]) && Number.isFinite(tr.lon[i])) f(tr.lon[i], tr.lat[i]); };
  each((x, y) => { la0 = Math.min(la0, y); la1 = Math.max(la1, y); lo0 = Math.min(lo0, x); lo1 = Math.max(lo1, x); });
  const my = (la0 + la1) / 2, mx = (lo0 + lo1) / 2, c = Math.cos((my * Math.PI) / 180);
  let deep = 0, far = 0;
  each((x, y) => { const e = (x - mx) * c, n = y - my; deep = Math.max(deep, Math.abs(e * Math.sin(look) + n * Math.cos(look))); far = Math.max(far, Math.hypot(e, n)); });
  return far > 0 ? deep / far : 0;
}

/** How far the camera stands to see a track of half length `radius` from its side: its length across the wider angle of the
 *  view (fitRange fits a sphere, which leaves a long track a third of the screen); a square, tall view as fitRange.
 *  `depth` (depthOf): a loop's near side, seen from 24° above, must not fall under the lower edge. */
export function sideRange(radius: number, w: number, h: number, depth = 0): number {
  const whole = fitRange(radius, w, h);
  if (!(w > 1.4 * h)) return whole;
  return Math.min(whole, Math.max((1.3 * radius) / Math.tan(Math.PI / 6), 1.2 * depth * radius * (0.91 + (0.41 * w) / (h * Math.tan(Math.PI / 6))), 45));
}
