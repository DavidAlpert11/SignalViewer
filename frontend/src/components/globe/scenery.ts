/* MAP M7: what stands on the landscape by rule - houses, trees, bridges (app/scenery.py makes each tile of them as one glTF, from the place alone,
   and takes away what is near a track). Here they are only asked for, near the part of the track that is on the screen, the nearest first, after
   the map has arrived: the flight never waits for them. Nothing in the app reads them. Given back with the map, and when another ground is chosen. */
import { useEffect, useMemo, useRef, useState } from "react";
import type { SceneryBody } from "../../api.gen";
import type { TrackColors } from "../../mapObjects";
import { useApp, type MapObject } from "../../store";
import { HALO, heightAt, type C, type Track3 } from "../globe3dParts";
import type { GlobeView } from "./view";

let nth = 0;
const LEVEL = 15, M = 111_320;                          // (the tiles of things: scenery.LEVEL)
const REACH_M = 2000, SEEN_M = 4500, MOST = 20_000;     // how far from the track they stand, and from the camera they are seen; how many at once
const LIGHT_REACH_M = 700, LIGHT_SEEN_M = 2500, LIGHT_MOST = 12_000;
const AWAY_M = 750, LEAD_M = 100;                       // a place of the track says nothing of what is further off; how far a live vehicle may get until the next answer
const APART_M = 2, FAR_M = 200, PLACES = 40_000, LANES = 3, AHEAD_M = 1200, THINNEST = 0.25;

/** The places of the tracks, near enough to each other that none of a track is further than `apart` from one of them, or from the line between two
 *  that follow each other (never far apart: a tile is told of the ones near it): each with the lowest height of those it stands for. NaN: a hole, or between two tracks. */
export interface Way { lat: number[]; lon: number[]; alt: number[]; apart: number }
export function wayOf(tracks: { tr: { [k in "t" | "lat" | "lon"]: ArrayLike<number> }; height: (i: number) => number }[], marks: { lat: number; lon: number }[] = []): Way {
  const lat: number[] = [], lon: number[] = [], alt: number[] = [];
  const put = (a: number, o: number, h: number) => { lat.push(a); lon.push(o); alt.push(h); };
  const gap = () => { if (lat.length && !Number.isNaN(lat[lat.length - 1])) put(NaN, NaN, NaN); };
  const off = (a: number, o: number, b: number, q: number) => Math.hypot(a - b, turned(o - q) * Math.cos((a * Math.PI) / 180)) * M;
  let long = 0;
  for (const { tr } of tracks) for (let i = 1; i < tr.t.length; i++) long += off(tr.lat[i], tr.lon[i], tr.lat[i - 1], tr.lon[i - 1]) || 0;
  const apart = Math.max(APART_M, long / PLACES);
  for (const { tr, height } of tracks) {
    gap();
    for (let i = 0; i < tr.t.length; i++) {
      const a = tr.lat[i], o = tr.lon[i], h = height(i), n = lat.length - 1;
      if (!Number.isFinite(a) || !Number.isFinite(o)) { gap(); continue; }
      const d = n >= 0 ? off(a, o, lat[n], lon[n]) : NaN;
      if (d < apart) { if (!(h >= alt[n])) alt[n] = h; continue; }                      // (a height not known is the lowest)
      const more = Math.ceil(d / Math.max(FAR_M, apart)) || 1, [a0, o0, h0] = n >= 0 ? [lat[n], lon[n], alt[n]] : [a, o, h];
      for (let j = 1; j < more; j++) put(a0 + ((a - a0) * j) / more, o0 + (turned(o - o0) * j) / more, h0 + ((h - h0) * j) / more);
      put(a, o, h);
    }
  }
  // what a person put on the map keeps its 30 m too; its height is no flight's
  if (lat.length) for (const p of marks) if (Number.isFinite(p.lat) && Number.isFinite(p.lon)) { gap(); put(p.lat, p.lon, 1e5); }
  return { lat, lon, alt, apart };
}
const turned = (d: number) => ((((d + 180) % 360) + 360) % 360) - 180;       // (over the 180th meridian the short way)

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
  Math.hypot(Math.max(0, Math.abs(turned(lon - t.lon)) * M * Math.cos((t.lat * Math.PI) / 180) - t.half), Math.max(0, Math.abs(lat - t.lat) * M - t.half));

/** Where the camera is, `up` metres over the ground; and the ground in the middle of the picture, `ahead` metres off on `heading` (rad). */
export interface Eye { lat: number; lon: number; up: number; heading?: number; ahead?: number }
/** The tiles with a place within `reach` of the track and `seen` of the camera, those in the middle of the picture first; none behind a camera that
 *  looks ahead. */
export function tilesNear(way: Way, at: Eye, reach: number, seen: number): Tile[] {
  if (at.up >= seen || Math.abs(at.lat) > 85) return [];
  const side = Math.sqrt(seen * seen - at.up * at.up), one = tileOf(0, Math.floor(rowOf(at.lat))).half * 2, r = Math.min(40, Math.ceil(side / one)), cx = Math.floor(((at.lon + 180) / 360) * N), cy = Math.floor(rowOf(at.lat));
  const near: [number, number][] = [];                  // the places of the way that can matter here
  for (let i = 0; i < way.lat.length; i++) if (Math.hypot(way.lat[i] - at.lat, turned(way.lon[i] - at.lon) * Math.cos((at.lat * Math.PI) / 180)) * M < side + reach) near.push([way.lat[i], way.lon[i]]);
  if (!near.length) return [];
  const out: { t: Tile; d: number }[] = [], ahead = at.ahead ?? 0, e = Math.sin(at.heading ?? 0), n = Math.cos(at.heading ?? 0), k = Math.cos((at.lat * Math.PI) / 180);
  for (let y = Math.max(0, cy - r); y <= Math.min(N - 1, cy + r); y++) for (let x = cx - r; x <= cx + r; x++) {
    const t = tileOf(x, y), d = toTile(t, at.lat, at.lon);
    const dx = turned(t.lon - at.lon) * k * M, dy = (t.lat - at.lat) * M;
    if (ahead > at.up && dx * e + dy * n < -1.5 * t.half) continue;
    if (d <= side && near.some(([a, o]) => toTile(t, a, o) <= reach)) out.push({ t, d: Math.hypot(dx - ahead * e, dy - ahead * n) });
  }
  return out.sort((a, b) => a.d - b.d).map((o) => o.t);
}

/** The part of the way that a tile must be told of, as the server takes it. */
export function partFor(way: Way, t: Tile, reach: number): Pick<SceneryBody, "lat" | "lon" | "alt"> {
  const lat: (number | null)[] = [], lon: (number | null)[] = [], alt: (number | null)[] = [];
  let cut = true;
  for (let i = 0; i < way.lat.length; i++) {
    if (!(toTile(t, way.lat[i], way.lon[i]) <= reach)) { cut = true; continue; }
    if (cut && lat.length) { lat.push(null); lon.push(null); alt.push(null); }
    // (a line that comes in from outside is told from the place before it)
    if (cut && i && Number.isFinite(way.lat[i - 1])) put(i - 1);
    put(i);
    cut = false;
    if (i + 1 < way.lat.length && Number.isFinite(way.lat[i + 1]) && !(toTile(t, way.lat[i + 1], way.lon[i + 1]) <= reach)) put(i + 1);
  }
  function put(i: number) { lat.push(Math.round(way.lat[i] * 1e7) / 1e7); lon.push(Math.round(way.lon[i] * 1e7) / 1e7); alt.push(Number.isFinite(way.alt[i]) ? Math.round(way.alt[i] * 10) / 10 : null); }
  return { lat, lon, alt };
}

/** The places of `now` that an answer made for `was` does not keep clear: new ones, but for those a live vehicle was given room for (`lead`). */
export function uncleared(was: Way, lead: { lat: number; lon: number; alt: number }[], now: Way): { lat: number; lon: number }[] {
  const key = (w: Way, i: number) => `${w.lat[i].toFixed(6)},${w.lon[i].toFixed(6)}`, had = new Map<string, number>(), out: { lat: number; lon: number }[] = [];
  for (let i = 0; i < was.lat.length; i++) if (!Number.isNaN(was.lat[i])) { const k = key(was, i); had.set(k, Math.min(had.get(k) ?? Infinity, Number.isFinite(was.alt[i]) ? was.alt[i] : -Infinity)); }
  for (let i = 0; i < now.lat.length; i++) {
    const a = now.lat[i], o = now.lon[i], h = Number.isFinite(now.alt[i]) ? now.alt[i] : -Infinity;
    if (Number.isNaN(a) || h >= (had.get(key(now, i)) ?? Infinity) - 0.5) continue;
    if (!lead.some((l) => h >= l.alt && Math.hypot(a - l.lat, turned(o - l.lon) * Math.cos((a * Math.PI) / 180)) * M <= LEAD_M)) out.push({ lat: a, lon: o });
  }
  return out;
}

/** A building that stands before a vehicle has a round hole there, soft at its edge: u_v = where the vehicle is in the picture (px), its distance
 *  (m) and the hole's radius (px). */
const VEHICLES = 4;                                     // (each costs the shader a little: the first ones)
// with a graphics card: a wall has floors and windows, as faint as a pixel's share of them (nothing flickers from afar)
const WALL = `vec3 n = normalize(cross(dFdx(fsInput.attributes.positionMC), dFdy(fsInput.attributes.positionMC)));
  if (abs(n.z) < 0.3) {
    vec2 at = vec2(dot(fsInput.attributes.positionMC.xy, normalize(vec2(-n.y, n.x))) / 2.9, fsInput.attributes.positionMC.z / 3.1), wide = fwidth(at), in_ = abs(fract(at) - 0.5);
    float pane = (1.0 - smoothstep(0.24 - wide.x, 0.24 + wide.x, in_.x)) * (1.0 - smoothstep(0.22 - wide.y, 0.22 + wide.y, in_.y));
    material.diffuse *= 1.0 - 0.34 * pane * (1.0 - smoothstep(0.25, 0.9, max(wide.x, wide.y)));
  }`;
function holes(cz: C, walls: boolean) {
  const names = Array.from({ length: VEHICLES }, (_, i) => `u_v${i}`);
  return new cz.CustomShader({
    uniforms: Object.fromEntries(names.map((n) => [n, { type: cz.UniformType.VEC4, value: new cz.Cartesian4(0, 0, -1, 1) }])),
    fragmentShaderText: `float svOpen(vec4 v, float d) { return d < v.z ? 1.0 - smoothstep(0.75, 1.15, distance(gl_FragCoord.xy, v.xy) / v.w) : 0.0; }
void fragmentMain(FragmentInput fsInput, inout czm_modelMaterial material) {
  float d = length(fsInput.attributes.positionEC), open = ${names.map((n) => `svOpen(${n}, d)`).reduce((a, b) => `max(${a}, ${b})`)};
  if (open > fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))))) discard;
  ${walls ? WALL : ""}
}`,
  });
}

interface Extras { lat: number; lon: number; things: number; [kind: string]: number }
interface Stood { tile: Tile; /** what it was asked with */ ask: string; way: Way; lead: { lat: number; lon: number; alt: number }[]; seq: number; model: import("cesium").Model | null; is: Extras | null; bytes: number; /** near enough, and more than may stand at once */ left: number; /** the share it was asked with */ thin: number }
interface Hook { /** nothing more is on its way for where the camera is */ settled: boolean; things: number; left: number; bytes: number; at: [number, number] | null; kinds: Record<string, number>; /** each tile drawn now: the number of its request */ shown: () => number[]; /** the longitude its way ends at */ way: () => number; seq: number }
const hooks = () => ((window as unknown as { __svScenery?: Record<string, Hook> }).__svScenery ??= {});     // for tests

/** All of it for one map: what is wanted where the camera is, asked for a few tiles at a time, and taken away when it is no longer near. */
class Scenery {
  private stood = new Map<string, Stood>();
  private asked = new Set<string>();
  private thin = 1;
  private stop = new AbortController();
  private was: Required<Eye> = { lat: NaN, lon: NaN, up: NaN, heading: NaN, ahead: NaN };
  private offs: (() => void)[] = [];
  private seq = 0;
  private grown = false;                                // the track has grown since the map was made: it is a live one
  private lead: { lat: number; lon: number; alt: number }[] = [];
  private shader: import("cesium").CustomShader;
  private cz: C;
  private w: import("cesium").CesiumWidget;
  private view: GlobeView;
  private look: { light: boolean; dark: boolean; east: boolean };
  private way: Way;
  private id: string;
  private onAny: (any: boolean) => void;
  constructor(view: GlobeView, w: import("cesium").CesiumWidget, cz: C, look: { light: boolean; dark: boolean; east: boolean }, way: Way, onAny: (any: boolean) => void) {
    const id = view.plot.id;
    this.view = view; this.w = w; this.cz = cz; this.look = look; this.way = way; this.id = id; this.onAny = onAny;
    hooks()[id] = { way: () => this.way.lon[this.way.lon.length - 1], settled: false, things: 0, left: 0, bytes: 0, at: null, kinds: {}, seq: 0, shown: () => [...this.stood.values()].filter((s) => s.model?.show).map((s) => s.seq) };
    this.shader = holes(cz, !look.light);
    this.offs.push(w.scene.preRender.addEventListener(() => this.before()));
    this.plan();
  }

  private get far() { return this.look.light ? { reach: LIGHT_REACH_M, seen: LIGHT_SEEN_M, most: LIGHT_MOST } : { reach: REACH_M, seen: SEEN_M, most: MOST }; }

  /** The track as it is now. What an answer already drawn does not keep clear of is not drawn for one more picture. */
  follow(way: Way, ends: { lat: number; lon: number; alt: number }[]) {
    if (way === this.way) return;
    const fresh = uncleared(this.way, [], way);
    this.grown ||= fresh.length > 0;
    this.way = way;
    this.lead = this.grown ? ends : [];
    for (const s of this.stood.values()) {
      if (!s.model) continue;
      const open = uncleared(s.way, s.lead, way);
      if (open.some((p) => toTile(s.tile, p.lat, p.lon) < AWAY_M)) s.model.show = false;
    }
    this.plan();
  }

  private before() {
    const { cz, w } = this, at = this.eye();
    if (!(Math.hypot(at.lat - this.was.lat, turned(at.lon - this.was.lon)) * M < 60 && Math.abs(at.up - this.was.up) < 60 && Math.abs(at.ahead - this.was.ahead) < 200 && Math.cos(at.heading - this.was.heading) > 0.94)) this.plan();
    // the vehicles are seen through what stands before them
    const px = w.scene.drawingBufferHeight / Math.max(1, w.canvas.clientHeight), seen = [...this.view.scene3.current.models.values()].filter((v) => v.show && v.ready);
    const win = new cz.Cartesian2(), on = new cz.Cartesian3();
    for (let i = 0; i < VEHICLES; i++) {
      const v = seen[i], p = v && cz.SceneTransforms.worldToDrawingBufferCoordinates(w.scene, cz.Matrix4.getTranslation(v.modelMatrix, on), win);
      if (!v || !p) { this.shader.setUniform(`u_v${i}`, new cz.Cartesian4(0, 0, -1, 1)); continue; }
      const far = cz.Cartesian3.distance(w.camera.positionWC, on), r = v.boundingSphere.radius;
      const wide = Math.max(v.minimumPixelSize * px * 0.6, (r / Math.max(1e-6, w.camera.getPixelSize(v.boundingSphere, w.scene.drawingBufferWidth, w.scene.drawingBufferHeight))) || 0);
      this.shader.setUniform(`u_v${i}`, new cz.Cartesian4(p.x, w.scene.drawingBufferHeight - p.y, far - Math.min(far * 0.05, 5), wide));
    }
  }

  /** Where the camera is, and how high over the ground there is now (the first tiles of it may be kilometres off). */
  private eye(): Required<Eye> {
    const { cz, w } = this, c = w.camera.positionCartographic;
    const up = Math.max(0, c.height - (w.scene.globe.getHeight(c) ?? 0)), down = -w.camera.pitch;
    return { lat: cz.Math.toDegrees(c.latitude), lon: cz.Math.toDegrees(c.longitude), up, heading: down > 1.5 ? 0 : w.camera.heading, ahead: down > 0.05 ? Math.min(AHEAD_M, up / Math.tan(down)) : AHEAD_M };
  }

  private plan() {
    const { reach, seen } = this.far, at = this.was = this.eye();
    const want = tilesNear(this.way, at, reach, seen), keys = new Set(want.map((t) => `${t.x},${t.y}`));
    // (kept a little longer than it is asked for: a camera that goes to and fro does not load it again and again)
    const keep = new Set(tilesNear(this.way, { lat: at.lat, lon: at.lon, up: at.up }, reach, seen * 1.3).map((t) => `${t.x},${t.y}`));
    for (const [k, s] of this.stood) if (!keys.has(k) && !keep.has(k)) { this.take(s); this.stood.delete(k); }
    const hook = hooks()[this.id];
    if (hook) hook.at = want.length ? [want[0].lat, want[0].lon] : null;
    this.next(want);
  }

  /** What is wanted and not there, the nearest first, a few at a time (each answer plans again). */
  private next(want: Tile[]) {
    const { most, reach } = this.far, wanted = new Set(want.map((t) => `${t.x},${t.y}`));
    if (this.count() > 0.8 * most) for (const [k, s] of this.stood) if (!wanted.has(k)) { this.take(s); this.stood.delete(k); }      // (room for what is seen)
    for (const tile of want) {
      const key = `${tile.x},${tile.y}`, old = this.stood.get(key), { lead, way } = this;
      if (this.asked.has(key)) continue;
      const body: SceneryBody = { x: tile.x, y: tile.y, ...this.withLead(partFor(way, tile, reach + 100), lead, tile), apart: way.apart, thin: this.thin, ...this.look };
      const ask = JSON.stringify(body);
      if (old?.ask === ask) { if (old.model && !old.model.show) { old.model.show = true; this.w.scene.requestRender(); } old.way = way; old.lead = lead; continue; }
      if (this.asked.size >= LANES || (!old && this.count() >= most)) break;                                 // (the farthest are left out)
      this.asked.add(key);
      void this.one(tile, key, ask, way, lead, ++this.seq, this.thin);
    }
    this.say(!this.asked.size);
  }

  private async one(tile: Tile, key: string, ask: string, way: Way, lead: Stood["lead"], seq: number, thin: number) {
    const got = await this.ask(ask);
    this.asked.delete(key);
    if (this.stop.signal.aborted || this.w.isDestroyed()) { got?.model.destroy(); return; }
    const old = this.stood.get(key);
    if (old) this.take(old);
    this.stood.delete(key);
    const room = !got || this.count() + got.is.things <= this.far.most;
    if (got && !room) {
      got.model.destroy();
      // more than may stand at once: fewer everywhere, not none past an edge (once all there is was asked for with the last share)
      const stale = thin !== this.thin || [...this.stood.values()].some((s) => s.thin !== this.thin);
      if (!stale && this.thin > THINNEST) this.thin *= 0.75;
      if (stale || this.thin > THINNEST) { this.plan(); return; }
    }
    if (got && room) {
      this.w.scene.primitives.add(got.model, 0);
      // (the track went on while this was made)
      if (uncleared(way, lead, this.way).some((p) => toTile(tile, p.lat, p.lon) < AWAY_M)) got.model.show = false;
    }
    this.stood.set(key, { tile, ask, way, lead, seq, model: room ? got?.model ?? null : null, is: room ? got?.is ?? null : null, bytes: room ? got?.bytes ?? 0 : 0, left: room ? 0 : got!.is.things, thin });
    this.w.scene.requestRender();
    this.plan();
  }
  private count() { let n = 0; for (const s of this.stood.values()) n += s.is?.things ?? 0; return n; }

  /** Room round a live vehicle for what it flies until the next answer. */
  private withLead(part: Pick<SceneryBody, "lat" | "lon" | "alt">, lead: Stood["lead"], t: Tile) {
    for (const l of lead) if (toTile(t, l.lat, l.lon) <= AWAY_M + LEAD_M) for (const [r, n] of [[0, 1], [LEAD_M / 2, 8], [LEAD_M, 16]]) for (let i = 0; i < n; i++) {
      const b = (2 * Math.PI * i) / n;
      part.lat.push(null, l.lat + (r * Math.sin(b)) / M);
      part.lon.push(null, l.lon + (r * Math.cos(b)) / M / Math.cos((l.lat * Math.PI) / 180));
      part.alt.push(null, Number.isFinite(l.alt) ? l.alt : null);
    }
    return part;
  }

  private async ask(body: string): Promise<{ model: import("cesium").Model; is: Extras; bytes: number } | null> {
    const { cz } = this;
    try {
      const r = await fetch("/api/scenery", { method: "POST", headers: { "Content-Type": "application/json" }, body, signal: this.stop.signal });
      if (!r.ok || r.status === 204) return null;         // nothing stands there
      const glb = new Uint8Array(await r.arrayBuffer());
      const is = (JSON.parse(new TextDecoder().decode(glb.subarray(20, 20 + new DataView(glb.buffer).getUint32(12, true)))) as { extras: Extras }).extras;
      // (a path of its own each: Cesium keeps what it read by it, and two with none were one - every tile stood with the first one's houses)
      const model = await cz.Model.fromGltfAsync({ basePath: `/scenery/${this.id}/${nth++}/`, customShader: this.shader, gltf: glb, modelMatrix: cz.Transforms.eastNorthUpToFixedFrame(cz.Cartesian3.fromDegrees(is.lon, is.lat, 0)),
        upAxis: cz.Axis.Z, forwardAxis: cz.Axis.X, allowPicking: false, shadows: cz.ShadowMode.DISABLED, incrementallyLoadTextures: false } as unknown as Parameters<typeof cz.Model.fromGltfAsync>[0]);
      return { model, is, bytes: glb.byteLength };
    } catch { return null; }                              // closed meanwhile, or it cannot be drawn here: the landscape is as it was
  }

  private take(s: Stood) { if (s.model && !this.w.isDestroyed()) { this.w.scene.primitives.remove(s.model); this.w.scene.requestRender(); } s.model = null; }

  private say(settled: boolean) {
    const hook = hooks()[this.id], all = [...this.stood.values()];
    if (!hook) return;
    const kinds: Record<string, number> = {};
    for (const s of all) for (const [k, v] of Object.entries(s.is ?? {})) if (k !== "lat" && k !== "lon" && k !== "things") kinds[k] = (kinds[k] ?? 0) + v;
    Object.assign(hook, { settled, kinds, things: this.count(), left: all.reduce((a, s) => a + s.left, 0), bytes: all.reduce((a, s) => a + s.bytes, 0), seq: this.seq });
    this.onAny(hook.things > 0);
  }

  close() {
    this.stop.abort();
    for (const f of this.offs) f();
    for (const s of this.stood.values()) this.take(s);
    this.stood.clear();
    delete hooks()[this.id];
  }
}

/** Where each track ends, for a live one: half way down to the ground from there (it may descend before the next answer). */
const endsOf = (objects: MapObject[], tracks: Record<string, Track3>) => objects.flatMap((o) => {
  const tr = tracks[o.id];
  if (!tr || o.aim) return [];
  for (let i = tr.t.length - 1; i >= 0; i--) if (Number.isFinite(tr.lat[i]) && Number.isFinite(tr.lon[i])) { const h = heightAt(o, tr, i), g = tr.ground?.[i] ?? NaN; return [{ lat: tr.lat[i], lon: tr.lon[i], alt: g + (h - g) / 2 }]; }
  return [];
});

export function useScenery(view: GlobeView, { on, east, colors }: { on: boolean; east: boolean; colors: Record<string, TrackColors> }) {
  const { cz, widgetRef, scene3, live, plot, objects, tracks, objKey, objLook, lightMode } = view;
  const dark = useApp((s) => s.theme) === "dark", tw = useApp((s) => s.mapPrefs.trackWidth);
  const [any, setAny] = useState(false), made = useRef<Scenery | null>(null);
  const way = useMemo(() => (on ? wayOf(objects.flatMap((o) => { const tr = tracks[o.id]; return tr ? [{ tr, height: (i: number) => heightAt(o, tr, i) }] : []; }),
    live.places.flatMap((p) => [{ lat: p.lat, lon: p.lon }, ...(p.points ?? []).map(([lat, lon]) => ({ lat, lon }))])) : null),
  // eslint-disable-next-line react-hooks/exhaustive-deps
  [on, tracks, objKey, objLook]);
  const wayNow = useRef(way);
  wayNow.current = way;
  const some = !!way?.lat.length;                       // (a file with no position has none of it)
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w || !on || !some || !wayNow.current) return;
    const s = made.current = new Scenery(view, w, cz, { light: lightMode, dark, east }, wayNow.current, setAny);
    return () => { made.current = null; s.close(); setAny(false); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, on, some, lightMode, dark, east, plot.id]);
  useEffect(() => { if (way) made.current?.follow(way, endsOf(objects, tracks)); }, [way]);      // eslint-disable-line react-hooks/exhaustive-deps

  /* what stands in front of a track lets it show through: the track drawn once more, faint, only where something is nearer */
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w || !any) return;
    const made: { line: import("cesium").Primitive; of: string }[] = [];
    for (const o of objects) {
      const d = scene3.current.drawn.get(o.id);
      if (!d || o.aim || o.trail === false || d.pos.length < 2) continue;
      const at = d.idx.map((i) => colors[o.id]?.at[i] ?? o.color), runs = [] as [number, number][];
      for (let a = 0, i = 1; i <= at.length; i++) if (i === at.length || at[i] !== at[a] || d.cuts.has(i - 1)) { runs.push([a, d.cuts.has(i - 1) ? i : Math.min(at.length, i + 1)]); a = i; }
      // (its light edge under it, as the track's own)
      const drawn = runs.filter(([a, b]) => b - a > 1 && d.pos.slice(a, b).some((p) => !cz.Cartesian3.equals(p, d.pos[a])));
      const geometryInstances = [true, false].flatMap((edge) => drawn.map(([a, b]) => new cz.GeometryInstance({
        geometry: new cz.PolylineGeometry({ positions: d.pos.slice(a, b), width: edge ? tw + 2 * HALO : tw, arcType: cz.ArcType.NONE, vertexFormat: cz.PolylineColorAppearance.VERTEX_FORMAT }),
        attributes: { color: cz.ColorGeometryInstanceAttribute.fromColor(edge ? cz.Color.WHITE.withAlpha(0.35) : cz.Color.fromCssColorString(at[a] ?? o.color).withAlpha(0.6)) } })));
      if (!geometryInstances.length) continue;
      // drawn right after the buildings and before everything else (as if it were solid: Cesium draws what is see-through last), so that only
      // they and the ground can stand before it - it was seen over the vehicle and the marks
      const appearance = new cz.PolylineColorAppearance({ translucent: false });
      appearance.getRenderState = () => ({ depthTest: { enabled: true, func: cz.DepthFunction.GREATER }, depthMask: false, blending: cz.BlendingState.ALPHA_BLEND });
      made.push({ of: o.id, line: w.scene.primitives.add(new cz.Primitive({ geometryInstances, asynchronous: false, allowPicking: false, appearance }), 1) as import("cesium").Primitive });
    }
    // (only the part of a track that is drawn now: a playback hides what is still to come)
    const off = w.scene.preRender.addEventListener(() => { for (const m of made) { const d = scene3.current.drawn.get(m.of); m.line.show = !d?.full || (d.full.show && !d.part?.show); } });
    w.scene.requestRender();
    return () => { off(); if (!w.isDestroyed()) { for (const m of made) w.scene.primitives.remove(m.line); w.scene.requestRender(); } };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, any, tracks, objLook, colors, tw]);
}
