/* MAP M7: what the made-up landscape is told of the flight (globe/scenery.ts asks, app/scenery.py keeps clear of it): the places of the tracks, the tiles
   near them, the part of the way each tile is told, and what a tile already drawn has to do with a place that is new. Numbers only, no map. */
import type { SceneryBody } from "../../api.gen";
import { trackPoints } from "../../thin";
import { TRACK_POINTS } from "../globe3dParts";

const LEVEL = 15, M = 111_320;                          // (the tiles of things: scenery.LEVEL)
export const LEAD_M = 100;                              // how far a live vehicle may get until the next answer
const CLOSE_M = 200;                                    // the contract's 150 m, half a building, and a step of the track: a place further from a tile breaks nothing on it
const SPAN_M = 700;                                     // how far a bridge goes out of the tile that draws all of it: the farthest found in the world is 387
const APART_M = 2, STEP = 1.25, FAR_M = 200, PLACES = 40_000, LINE_M = 1;
// The room round a live vehicle, as lines round it (how far, in how many corners). A thing within 30 m of any place in the room is within 30 m of one of them:
// the outer one is nowhere nearer than LEAD_M, its corners 102 m, so it has what is from 72 to 130 m off; the inner one (46 - 50 m) from 20 to 76; its middle the rest
const ROOM: [number, number][] = [[0, 1], [LEAD_M / 2, 8], [LEAD_M / Math.cos(Math.PI / 16), 16]];
const MARK_M = 1e5;                                     // the height of what a person put on the map: no flight's

/** The places of the tracks, near enough to each other that none of a track is further than `apart` from one of them, or from the line between two
 *  that follow each other (never far apart: a tile is told of the ones near it): each with the lowest height of those it stands for. NaN: a hole, or between two tracks. */
export interface Way { lat: number[]; lon: number[]; alt: number[]; apart: number }
type Line = { tr: { [k in "t" | "lat" | "lon"]: ArrayLike<number> }; height: (i: number) => number };
const turned = (d: number) => (d >= -180 && d < 180 ? d : ((((d + 180) % 360) + 360) % 360) - 180);       // (over the 180th meridian the short way)
const long2 = (x: number, y: number) => Math.sqrt(x * x + y * y);                // (Math.hypot is ten times as slow, and this is asked a million times)
const off = (a: number, o: number, b: number, q: number) => long2(a - b, turned(o - q) * Math.cos((a * Math.PI) / 180)) * M;

export function wayOf(tracks: Line[], marks: { lat: number; lon: number }[] = []): Way {
  const lat: number[] = [], lon: number[] = [], alt: number[] = [];
  const put = (a: number, o: number, h: number) => { lat.push(a); lon.push(o); alt.push(h); };
  const gap = () => { if (lat.length && !Number.isNaN(lat[lat.length - 1])) put(NaN, NaN, NaN); };
  let long = 0;
  for (const { tr } of tracks) for (let i = 1; i < tr.t.length; i++) long += off(tr.lat[i], tr.lon[i], tr.lat[i - 1], tr.lon[i - 1]) || 0;
  // (in steps: a track that grows a little is told by the same places as before, and what was made for them still holds)
  const apart = APART_M * STEP ** Math.max(0, Math.ceil(Math.log(long / PLACES / APART_M) / Math.log(STEP)));
  const walk = (n: number, at: (i: number) => [number, number, number]) => {
    gap();
    for (let i = 0; i < n; i++) {
      const [a, o, h] = at(i), m = lat.length - 1;
      if (!Number.isFinite(a) || !Number.isFinite(o)) { gap(); continue; }
      const d = m >= 0 ? off(a, o, lat[m], lon[m]) : NaN;
      if (d < apart) { if (!Number.isNaN(alt[m]) && !(h >= alt[m])) alt[m] = h; continue; }         // (a height not known is the lowest, whatever comes after it)
      const more = Math.ceil(d / Math.max(FAR_M, apart)) || 1, [a0, o0, h0] = m >= 0 ? [lat[m], lon[m], alt[m]] : [a, o, h];
      for (let j = 1; j < more; j++) put(a0 + ((a - a0) * j) / more, o0 + (turned(o - o0) * j) / more, h0 + ((h - h0) * j) / more);
      put(a, o, h);
    }
  };
  for (const { tr, height } of tracks) walk(tr.t.length, (i) => [tr.lat[i], tr.lon[i], height(i)]);
  // a track of more places than are drawn: the line on the map goes straight between the ones that are, and that line is kept clear too
  let cut = false;
  for (const one of tracks) if (one.tr.t.length > TRACK_POINTS) { cut = true; for (const run of shortCuts(one)) walk(run.length, (i) => [one.tr.lat[run[i]], one.tr.lon[run[i]], one.height(run[i])]); }
  // what a person put on the map keeps its 30 m too; its height is no flight's
  if (lat.length) for (const p of marks) if (Number.isFinite(p.lat) && Number.isFinite(p.lon)) { gap(); put(p.lat, p.lon, MARK_M); }
  return { lat, lon, alt, apart: apart + (cut ? LINE_M : 0) };
}

/** The stretches of a track's drawn line (globe/lines.ts) that are more than LINE_M beside the places between their ends, or so much under them: its samples. */
function shortCuts({ tr, height }: Line): number[][] {
  const n = tr.t.length, hs = Float64Array.from({ length: n }, (_, i) => height(i)), { keep, cuts } = trackPoints([tr.lat, tr.lon, hs], n, TRACK_POINTS), out: number[][] = [];
  for (let j = 1; j < keep.length; j++) {
    const a = keep[j - 1], b = keep[j];
    if (b - a < 2 || cuts.has(j - 1)) continue;
    const k = Math.cos((tr.lat[a] * Math.PI) / 180), ex = turned(tr.lon[b] - tr.lon[a]) * k * M, ey = (tr.lat[b] - tr.lat[a]) * M, L = ex * ex + ey * ey;
    for (let i = a + 1; i < b; i++) {
      const x = turned(tr.lon[i] - tr.lon[a]) * k * M, y = (tr.lat[i] - tr.lat[a]) * M, f = L ? Math.max(0, Math.min(1, (x * ex + y * ey) / L)) : 0;
      if (long2(x - f * ex, y - f * ey) <= LINE_M && hs[i] - (hs[a] + f * (hs[b] - hs[a])) <= LINE_M) continue;
      const last = out.at(-1);
      if (last?.at(-1) === a) last.push(b); else out.push([a, b]);
      break;
    }
  }
  return out;
}

/** A way in runs of places that follow each other, each with the box it is in: most of a long way is left out at one look. */
interface Run { from: number; to: number; s: number; n: number; /** its box goes `w` to `e` degrees of this longitude */ lon: number; w: number; e: number }
const runs = new WeakMap<Way, Run[]>(), RUN = 32;
function runsOf(way: Way): Run[] {
  const had = runs.get(way);
  if (had) return had;
  const out: Run[] = [];
  for (let from = 0; from < way.lat.length; from += RUN) {
    const r: Run = { from, to: Math.min(way.lat.length, from + RUN), s: Infinity, n: -Infinity, lon: NaN, w: Infinity, e: -Infinity };
    for (let i = from; i < r.to; i++) {
      const a = way.lat[i];
      if (Number.isNaN(a)) continue;
      if (Number.isNaN(r.lon)) r.lon = way.lon[i];
      const d = turned(way.lon[i] - r.lon);
      if (a < r.s) r.s = a;
      if (a > r.n) r.n = a;
      if (d < r.w) r.w = d;
      if (d > r.e) r.e = d;
    }
    if (!Number.isNaN(r.lon)) out.push(r);
  }
  runs.set(way, out);
  return out;
}
/** No place of the run is nearer (m) to this one than this; `half`: to a square round it. `k`: metres to a degree of longitude. */
function runOff(r: Run, lat: number, lon: number, k: number, half = 0): number {
  const c = turned(lon - r.lon), dx = c < r.w ? r.w - c : c > r.e ? c - r.e : 0, dy = lat < r.s ? r.s - lat : lat > r.n ? lat - r.n : 0;
  return long2(Math.max(0, Math.min(dx, 360 - (r.e - r.w) - dx) * k - half), Math.max(0, dy * M - half));
}
/** Metres to the nearest place of a way; Infinity: none within `reach`. */
function nearest(way: Way, lat: number, lon: number, reach: number): number {
  const k = Math.cos((lat * Math.PI) / 180) * M;
  let best = reach, got = Infinity;
  for (const r of runsOf(way)) {
    if (runOff(r, lat, lon, k) > best) continue;
    for (let i = r.from; i < r.to; i++) {
      const d = long2((way.lat[i] - lat) * M, turned(way.lon[i] - lon) * k);
      if (d <= best) best = got = d;
    }
  }
  return got;
}
/** Asks whether a way has a place within `reach` of one that is no higher. Those asked for one after the other mostly lie so: the run that had the last is looked at first. */
function beside(way: Way, reach: number): (p: Place) => boolean {
  const rs = runsOf(way);
  let last = 0;
  return (p) => {
    const k = Math.cos((p.lat * Math.PI) / 180) * M, has = (r: Run) => {
      if (runOff(r, p.lat, p.lon, k) > reach) return false;
      for (let i = r.from; i < r.to; i++) if (long2((way.lat[i] - p.lat) * M, turned(way.lon[i] - p.lon) * k) <= reach && low(way.alt[i]) <= p.alt + 0.5) return true;
      return false;
    };
    for (let i = Math.max(0, last - 1); i < Math.min(rs.length, last + 3); i++) if (has(rs[i])) { last = i; return true; }
    const at = rs.findIndex(has);
    if (at >= 0) last = at;
    return at >= 0;
  };
}

export const metres = (p: { lat: number; lon: number }, q: { lat: number; lon: number }) => off(p.lat, p.lon, q.lat, q.lon);

export interface Tile { x: number; y: number; /** its middle */ lat: number; lon: number; /** half its side, m */ half: number }
const N = 2 ** LEVEL;
const latOf = (y: number) => (Math.atan(Math.sinh(Math.PI * (1 - (2 * y) / N))) * 180) / Math.PI;
const rowOf = (lat: number) => ((1 - Math.asinh(Math.tan((Math.max(-85, Math.min(85, lat)) * Math.PI) / 180)) / Math.PI) / 2) * N;
export function tileOf(x: number, y: number): Tile {
  const lat = latOf(y + 0.5);
  return { x: ((x % N) + N) % N, y, lat, lon: turned(((x + 0.5) / N) * 360 - 180), half: ((180 * M) / N) * Math.cos((lat * Math.PI) / 180) };
}
/** Metres from a place to the nearest edge of a tile (0 inside it). */
export const toTile = (t: Tile, lat: number, lon: number) =>
  long2(Math.max(0, Math.abs(turned(lon - t.lon)) * (t.half * N) / 180 - t.half), Math.max(0, Math.abs(lat - t.lat) * M - t.half));
/** Is any place of these runs within `reach` of the tile? */
const passes = (way: Way, rs: Run[], t: Tile, reach: number) => rs.some((r) => {
  if (runOff(r, t.lat, t.lon, (t.half * N) / 180, t.half) > reach) return false;
  for (let i = r.from; i < r.to; i++) if (toTile(t, way.lat[i], way.lon[i]) <= reach) return true;
  return false;
});

/** Where the camera is, `up` metres over the ground; and the ground in the middle of the picture, `ahead` metres off on `heading` (rad). */
export interface Eye { lat: number; lon: number; up: number; heading?: number; ahead?: number }
/** The tiles with a place within `reach` of the track and `seen` of the camera, those in the middle of the picture first; none behind a camera that
 *  looks ahead. */
export function tilesNear(way: Way, at: Eye, reach: number, seen: number): Tile[] {
  if (at.up >= seen || Math.abs(at.lat) > 85) return [];
  const side = Math.sqrt(seen * seen - at.up * at.up), one = tileOf(0, Math.floor(rowOf(at.lat))).half * 2, r = Math.min(40, Math.ceil(side / one)), cx = Math.floor(((at.lon + 180) / 360) * N), cy = Math.floor(rowOf(at.lat));
  const k = Math.cos((at.lat * Math.PI) / 180), near = runsOf(way).filter((q) => runOff(q, at.lat, at.lon, k * M) <= side + reach + 2 * one);        // the parts of the way that can matter here
  if (!near.length) return [];
  const out: { t: Tile; d: number }[] = [], ahead = at.ahead ?? 0, e = Math.sin(at.heading ?? 0), n = Math.cos(at.heading ?? 0);
  for (let y = Math.max(0, cy - r); y <= Math.min(N - 1, cy + r); y++) for (let x = cx - r; x <= cx + r; x++) {
    const t = tileOf(x, y), d = toTile(t, at.lat, at.lon);
    const dx = turned(t.lon - at.lon) * k * M, dy = (t.lat - at.lat) * M;
    if (ahead > at.up && dx * e + dy * n < -1.5 * t.half) continue;
    if (d <= side && passes(way, near, t, reach)) out.push({ t, d: long2(dx - ahead * e, dy - ahead * n) });
  }
  return out.sort((a, b) => a.d - b.d).map((o) => o.t);
}

/** The part of the way that a tile must be told of, as the server takes it. */
export function partFor(way: Way, t: Tile, reach: number): Pick<SceneryBody, "lat" | "lon" | "alt"> {
  const lat: (number | null)[] = [], lon: (number | null)[] = [], alt: (number | null)[] = [];
  const put = (i: number) => { lat.push(Math.round(way.lat[i] * 1e7) / 1e7); lon.push(Math.round(way.lon[i] * 1e7) / 1e7); alt.push(Number.isFinite(way.alt[i]) ? Math.round(way.alt[i] * 10) / 10 : null); };
  let last = -2;                                        // the place told before
  for (const r of runsOf(way)) {
    if (runOff(r, t.lat, t.lon, (t.half * N) / 180, t.half) > reach) continue;
    for (let i = r.from; i < r.to; i++) {
      if (!(toTile(t, way.lat[i], way.lon[i]) <= reach)) continue;
      // (a line that comes in from outside, or goes out, is told to the place past it)
      const from = last !== i - 1 && i && Number.isFinite(way.lat[i - 1]) ? i - 1 : i;
      if (last < from - 1 && lat.length) { lat.push(null); lon.push(null); alt.push(null); }
      for (let j = Math.max(from, last + 1); j <= i; j++) put(j);
      last = i;
      if (i + 1 < way.lat.length && Number.isFinite(way.lat[i + 1]) && !(toTile(t, way.lat[i + 1], way.lon[i + 1]) <= reach)) put(last = i + 1);
    }
  }
  return { lat, lon, alt };
}

/** Where a live vehicle is, and how low it may come there (`alt`) within LEAD_M before the next answer; `h`: its height when this was worked out. */
export interface Lead { lat: number; lon: number; alt: number; h?: number }
/** A place of a way, and the one before it that its line comes from (itself: none); a height that is not known is the lowest. */
interface Place { lat: number; lon: number; alt: number; from: { lat: number; lon: number; alt: number } }
const low = (h: number) => (Number.isFinite(h) ? h : -Infinity);
const inLead = (l: Lead, p: { lat: number; lon: number; alt: number }) => (p.alt >= l.alt || (Number.isNaN(l.alt) && p.alt === -Infinity)) && off(p.lat, p.lon, l.lat, l.lon) <= LEAD_M;
const given = (lead: Lead[], p: Place) => lead.some((l) => inLead(l, p) && inLead(l, p.from));

/** The places of `now` that an answer made for `was` does not keep clear: new ones, lower ones and new lines between old ones, but for those a live vehicle
 *  was given room for (`lead`). A way mostly grows at its end: what is the same at both ends of the two is passed over, and only the rest is looked up. */
export function uncleared(was: Way, lead: Lead[], now: Way): Place[] {
  const a = was, b = now, n = a.lat.length, m = b.lat.length, out: Place[] = [], known = b.apart <= a.apart;     // (told more loosely than before: nothing of it holds)
  const same = (i: number, j: number) => (a.lat[i] === b.lat[j] && a.lon[i] === b.lon[j] && !(low(b.alt[j]) < low(a.alt[i]) - 0.5)) || (Number.isNaN(a.lat[i]) && Number.isNaN(b.lat[j]));
  let s = 0, e = 0;
  if (known) { while (s < n && s < m && same(s, s)) s++; while (e < n - s && e < m - s && same(n - 1 - e, m - 1 - e)) e++; }
  // (the first place of the same end has another one before it now)
  if (e && e < m && !(s === m - e && s === n - e)) e--;
  const size = 2 ** Math.ceil(Math.log2(2 * (n - e - s) + 2)), head = new Int32Array(size).fill(-1), next = new Int32Array(Math.max(0, n - e - s));
  const slot = (x: number, y: number) => (Math.imul(Math.round(x * 1e6), 73856093) ^ Math.imul(Math.round(y * 1e6), 19349663)) & (size - 1);
  if (known) for (let i = s; i < n - e; i++) if (!Number.isNaN(a.lat[i])) { const k = slot(a.lat[i], a.lon[i]); next[i - s] = head[k]; head[k] = i; }
  for (let j = s; j < m - e; j++) {
    if (Number.isNaN(b.lat[j])) continue;
    const first = !j || Number.isNaN(b.lat[j - 1]);
    let held = false;
    for (let i = head[slot(b.lat[j], b.lon[j])]; i >= 0 && !held; i = next[i - s]) held = same(i, j) && (first || (i > 0 && same(i - 1, j - 1)));
    if (held) continue;
    const q = first ? j : j - 1, p = { lat: b.lat[j], lon: b.lon[j], alt: low(b.alt[j]), from: { lat: b.lat[q], lon: b.lon[q], alt: low(b.alt[q]) } };
    if (!given(lead, p)) out.push(p);
  }
  return out;
}

/** A bridge: the middle of its box (lat, lon), and half of it to the north and to the east, m (scenery._boxes_of). */
export type Span = [lat: number, lon: number, north: number, east: number];
const toSpan = ([lat, lon, n, e]: Span, p: { lat: number; lon: number }) =>
  long2(Math.max(0, Math.abs(turned(p.lon - lon)) * Math.cos((lat * Math.PI) / 180) * M - e), Math.max(0, Math.abs(p.lat - lat) * M - n));
const besideOne = (spans: Span[], p: Place, within: number) => spans.some((s) => Math.min(toSpan(s, p), toSpan(s, p.from)) <= within);

/** What a tile was asked with, and what the track did since. */
export interface Told {
  tile: Tile; lead: Lead[]; /** what may stand on it at most is set by this: half a height of the track, and 2 cm more with each metre from it (scenery.RISE) */ low: number; /** how far the track was from places of the tile (fewer stand the farther it is) */ near: number[];
  /** where the bridges are that it draws (each whole, out of the tile too); null: not answered yet, perhaps there is one */ spans: Span[] | null;
  /** a bridge of its own does not stand, by the track or by the room given to a vehicle */ away: boolean;
  /** the places that came while it was not answered, and how near to one a bridge may not be seen */ since: { p: Place; within: number }[];
  /** to be asked for again */ stale: boolean; /** it may stand where the track is now: not to be seen */ open: boolean;
}
const room = (alt: number, d: number) => alt / 2 + 0.02 * d;
const spots = (t: Tile) => [-0.7, 0, 0.7].flatMap((y) => [-0.7, 0, 0.7].map((x) => ({ lat: t.lat + (y * t.half) / M, lon: turned(t.lon + (x * 180) / N) })));
/** A live vehicle's room matters to this tile, or to a bridge it draws. */
const roomNear = (t: Tile, l: Lead) => toTile(t, l.lat, l.lon) <= SPAN_M + CLOSE_M + LEAD_M;
export function tell(way: Way, tile: Tile, lead: Lead[], reach: number): { told: Told; part: Pick<SceneryBody, "lat" | "lon" | "alt"> } {
  // (past `reach` nothing stands; but a bridge goes on into the next tile, and is drawn by this one alone)
  const part = partFor(way, tile, reach + SPAN_M);
  let lowest = Infinity;
  part.alt.forEach((h, i) => { if (part.lat[i] !== null) lowest = Math.min(lowest, room(h ?? -Infinity, toTile(tile, part.lat[i]!, part.lon[i]!))); });
  for (const l of lead) if (roomNear(tile, l)) for (const [r, n] of ROOM) {
    part.lat.push(null); part.lon.push(null); part.alt.push(null);
    for (let i = 0; i <= (n > 1 ? n : 0); i++) {        // (a line that closes)
      const b = (2 * Math.PI * i) / n;
      part.lat.push(l.lat + (r * Math.sin(b)) / M);
      part.lon.push(l.lon + (r * Math.cos(b)) / M / Math.cos((l.lat * Math.PI) / 180));
      part.alt.push(Number.isFinite(l.alt) ? l.alt : null);
    }
  }
  return { part, told: { tile, lead, low: lowest, near: spots(tile).map((p) => nearest(way, p.lat, p.lon, reach + 2 * tile.half)), spans: null, away: false, since: [], stale: false, open: false } };
}
/** Its answer came, with these bridges: one that is beside a place the track went to meanwhile is not to be seen (it was marked to be asked for again then). */
export function answered(t: Told, spans: Span[]): void {
  t.spans = spans;
  t.open ||= t.since.some(({ p, within }) => besideOne(spans, p, within));
  t.since = [];
}

/** The way is `now`, no longer `was`: which tiles have to be asked for again, and which may not be seen until then. The two ways are compared once, and each
 *  tile asked only of what differs. Asked again: a tile where the contract is broken (not seen from now on), one whose live vehicle has used half its room,
 *  one with a bridge near a new place (not seen either when the place is beside the bridge, wherever that goes), one the track came much nearer to or flies much lower by, one beside a place that is gone, and one without its bridge when the live vehicle is well past. */
export function follow(tiles: Iterable<Told>, was: Way, now: Way, ends: Lead[], reach: number): void {
  const fresh = uncleared(was, [], now), gone = uncleared(now, [], was), left = new Map<Place, boolean>(), kept = beside(now, 60);
  const close = CLOSE_M + now.apart;
  for (const t of tiles) {
    const { tile } = t, at = spots(tile);
    if (t.open && t.stale) continue;
    const k = (tile.half * N) / 180;
    for (const p of fresh) {
      const half = off(p.lat, p.lon, p.from.lat, p.from.lon) / 2, d = Math.min(toTile(tile, p.lat, p.lon), toTile(tile, p.from.lat, p.from.lon));
      if (d > reach + 2 * tile.half) continue;
      if (d <= (!t.spans || t.spans.length ? SPAN_M : 0) + close + half && !given(t.lead, p)) {
        t.stale = true;
        if (d <= close + half || (t.spans && besideOne(t.spans, p, close + half))) { t.open = true; break; }
        if (!t.spans) t.since.push({ p, within: close + half });
      }
      if (!t.stale) t.stale = room(p.alt, d) < t.low - 10 || at.some((s, i) => long2((s.lat - p.lat) * M, turned(s.lon - p.lon) * k) < 0.7 * Math.min(t.near[i], reach + 2 * tile.half) - 20);
    }
    if (t.stale) continue;
    // (a bridge that the room of a vehicle took away, and the vehicle is well past: once more, with no room in it)
    t.stale = (t.away && t.lead.some((l) => roomNear(tile, l)) && !ends.some((e) => roomNear(tile, e))) || ends.some((e) => toTile(tile, e.lat, e.lon) <= close + LEAD_M && !t.lead.some((l) => off(e.lat, e.lon, l.lat, l.lon) <= LEAD_M / 2 && !((e.h ?? NaN) - l.alt < ((l.h ?? NaN) - l.alt) / 2)))
      || gone.some((p) => {
        if (toTile(tile, p.lat, p.lon) > Math.max(reach, SPAN_M + close)) return false;       // (a bridge may stand again, also at its far end)
        // (a track thinned anew goes by other places of the same line: nothing is gone)
        if (!left.has(p)) left.set(p, p.alt === MARK_M || !kept(p));
        return left.get(p)!;
      });
  }
}

