/* INS-L: what the 3D map draws at a size of its own - a vehicle's model, the pole of a point - follows the size of the
   scene it is in, so a 30 m site is not under a 15 m aeroplane and 30 m poles. The report's scene has the same rule
   (backend/svcore/scenesize.py; shared cases: tests/data/scene_size_cases.json). Pure. */
import type { Place } from "./store/model";

const M_DEG = 111_194.9;
/** A place belongs to the scene of the tracks when it is this near to them (m); a scene larger than this needs no rule. */
const NEAR = 300;
const POLE_MOST = 30;

type Pt = [lat: number, lon: number, alt?: number | null];
interface Box { la0: number; la1: number; lo0: number; lo1: number; h0: number; h1: number }
const EMPTY: Box = { la0: Infinity, la1: -Infinity, lo0: Infinity, lo1: -Infinity, h0: Infinity, h1: -Infinity };
function grow(b: Box, [la, lo, h]: Pt): void {
  if (!Number.isFinite(la) || !Number.isFinite(lo)) return;
  b.la0 = Math.min(b.la0, la); b.la1 = Math.max(b.la1, la); b.lo0 = Math.min(b.lo0, lo); b.lo1 = Math.max(b.lo1, lo);
  if (typeof h === "number" && Number.isFinite(h)) { b.h0 = Math.min(b.h0, h); b.h1 = Math.max(b.h1, h); }
}
const cosOf = (b: Box) => Math.cos((((b.la0 + b.la1) / 2) * Math.PI) / 180);
const diagonal = (b: Box) => (b.la1 < b.la0 ? 0 : Math.hypot((b.la1 - b.la0) * M_DEG, (b.lo1 - b.lo0) * M_DEG * cosOf(b), b.h1 > b.h0 ? b.h1 - b.h0 : 0));
const away = (b: Box, [la, lo]: Pt) => Math.hypot(Math.max(b.la0 - la, la - b.la1, 0) * M_DEG, Math.max(b.lo0 - lo, lo - b.lo1, 0) * M_DEG * cosOf(b));
const corners = (p: Pick<Place, "lat" | "lon" | "alt" | "top" | "points">): Pt[] => [...(p.points?.length ? p.points.map(([a, b]): Pt => [a, b, p.alt]) : [[p.lat, p.lon, p.alt] as Pt]), ...(p.top !== undefined ? [[p.points?.[0]?.[0] ?? p.lat, p.points?.[0]?.[1] ?? p.lon, p.top] as Pt] : [])];

/** The size of a scene (m, corner to corner): its tracks with the places beside them; with no track, its places. `near`: is
 *  this place part of it. */
export function sceneOf(tracks: { lat: ArrayLike<number>; lon: ArrayLike<number>; alt?: ArrayLike<number> | null }[], places: Pick<Place, "lat" | "lon" | "alt" | "top" | "points">[]) {
  const tr = { ...EMPTY };
  for (const t of tracks) for (let i = 0; i < t.lat.length; i++) grow(tr, [t.lat[i], t.lon[i], t.alt?.[i]]);
  const flown = tr.la1 >= tr.la0;
  const near = (p: (typeof places)[number]) => !flown || corners(p).some((c) => away(tr, c) <= NEAR);
  const all = { ...tr };
  for (const p of places) if (near(p)) for (const c of corners(p)) grow(all, c);
  return { size: diagonal(all), near };
}

/** How tall a point's pole stands: a tenth of the scene, 30 m at the most (and with nothing to measure by). */
export const poleOf = (size: number): number => (size > 0 ? Math.min(POLE_MOST, Math.max(0.5, size / 10)) : POLE_MOST);

/** A track that stays on one point for the whole recording (within a metre): what stands there is a structure, not a vehicle
 *  (the report's scene asks the same: scenesize.py stands_still). */
const stills = new WeakMap<object, boolean>();
export function standsStill(t: { lat: ArrayLike<number>; lon: ArrayLike<number>; alt?: ArrayLike<number> | null }): boolean {
  let is = stills.get(t);
  if (is === undefined) stills.set(t, is = sceneOf([t], []).size < 1);
  return is;
}

/** The width (px) of the ring around a model of half size `reach` (m) that is at least `least` px on the screen, at `pxPerM`: clear of
 *  the model; null when the model fills the view - it needs no ring. */
export function ringSize(reach: number, least: number, pxPerM: number, side: number): number | null {
  const px = Math.max(26, 2 * reach * pxPerM, least) + 14;
  return px > 0.6 * side ? null : Math.round(px);
}

/** A vehicle's half size (m): as stated; else its model's own, never more than a fortieth of the scene (a model a twentieth of it across). */
export const reachOf = (own: number, size: number, stated?: number | null): number => (stated ? stated : size > 0 ? Math.min(own, size / 40) : own);

/** How large (px, across) a vehicle is drawn: `base` - large enough to be seen - unless something else than itself is nearer to it on the
 *  screen than that (`gap`, px): then it shrinks towards its true size, so that the gap between them is what is seen (no gap to see: as if alone). */
export const drawnPx = (base: number, truePx: number, gap: number): number => gap < 3 ? Math.max(truePx, base) : Math.max(truePx, Math.min(base, Math.max(14, 0.7 * gap)));
/** The gap (px) of vehicle `id` on the screen: from any of its sources (`one`: the pairs `a|b` that are one vehicle) to the nearest thing that is not
 *  one of them - so all of its sources are drawn at one size. */
export function gapOf(id: string, at: Map<string, { x: number; y: number }>, one: ReadonlySet<string>): number {
  const mine = [...at.keys()].filter((k) => k === id || one.has(`${id}|${k}`));
  let gap = Infinity;
  for (const [k, p] of at) if (!mine.includes(k)) for (const q of mine) { const o = at.get(q)!; gap = Math.min(gap, Math.hypot(p.x - o.x, p.y - o.y)); }
  return gap;
}
/** Drawn larger than it is: the picture says "not to scale". */
export const isLarger = (px: number, truePx: number): boolean => px > 1.15 * truePx;
