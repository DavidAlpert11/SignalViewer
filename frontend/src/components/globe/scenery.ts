/* MAP M7: what stands on the landscape by rule - houses, trees, bridges (app/scenery.py makes each tile of them as one glTF, from the place alone,
   and takes away what is near a track). Here they are only asked for, near the part of the track that is on the screen, the nearest first, after
   the map has arrived: the flight never waits for them. Nothing in the app reads them. Given back with the map, and when another ground is chosen. */
import { useEffect, useMemo, useRef, useState } from "react";
import type { SceneryBody } from "../../api.gen";
import type { TrackColors } from "../../mapObjects";
import { useApp, type MapObject } from "../../store";
import { HALO, heightAt, type C, type Track3 } from "../globe3dParts";
import { answered, follow, metres, tell, tilesNear, wayOf, type Eye, type Lead, type Span, type Tile, type Told, type Way } from "./sceneryWay";
import type { GlobeView } from "./view";

let nth = 0;
const REACH_M = 2000, SEEN_M = 4500, MOST = 20_000;     // how far from the track they stand, and from the camera they are seen; how many at once
const LIGHT_REACH_M = 700, LIGHT_SEEN_M = 2500, LIGHT_MOST = 12_000;
const LANES = 3, AHEAD_M = 1200, THINNEST = 0.25;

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

interface Extras { lat: number; lon: number; things: number; /** its bridges, whole */ spans?: Span[] }
interface Stood { told: Told; seq: number; model: import("cesium").Model | null; is: Extras | null; bytes: number; /** near enough, and more than may stand at once */ left: number; /** the share it was asked with */ thin: number }
interface Hook { /** nothing more is on its way for where the camera is, and what came is drawn */ settled: boolean; things: number; left: number; bytes: number; at: [number, number] | null; kinds: Record<string, number>; /** each tile drawn now: the number of its request */ shown: () => number[]; /** the longitude its way ends at */ way: () => number; seq: number }
const hooks = () => ((window as unknown as { __svScenery?: Record<string, Hook> }).__svScenery ??= {});     // for tests

/** All of it for one map: what is wanted where the camera is, asked for a few tiles at a time, and taken away when it is no longer near. */
class Scenery {
  private stood = new Map<string, Stood>();
  private asked = new Map<string, Told>();
  private thin = 1;                                     // the share of them that may stand here ...
  private thinAt = { lat: NaN, lon: NaN };              // ... and where the camera was when it was found
  private tight = false;
  private stop = new AbortController();
  private was: Required<Eye> = { lat: NaN, lon: NaN, up: NaN, heading: NaN, ahead: NaN };
  private offs: (() => void)[] = [];
  private seq = 0;
  private grown = false;                                // a track has grown since the map was made: it is a live one
  private ends: End[] = [];
  private shader: import("cesium").CustomShader;
  private cz: C;
  private w: import("cesium").CesiumWidget;
  private view: GlobeView;
  private look: { light: boolean; dark: boolean; east: boolean };
  private way: Way;
  private id: string;
  private onAny: (any: boolean) => void;
  constructor(view: GlobeView, w: import("cesium").CesiumWidget, cz: C, look: { light: boolean; dark: boolean; east: boolean }, way: Way, ends: End[], onAny: (any: boolean) => void) {
    const id = view.plot.id;
    this.view = view; this.w = w; this.cz = cz; this.look = look; this.way = way; this.ends = ends; this.id = id; this.onAny = onAny;
    hooks()[id] = { way: () => this.way.lon[this.way.lon.length - 1], settled: false, things: 0, left: 0, bytes: 0, at: null, kinds: {}, seq: 0, shown: () => [...this.stood.values()].filter((s) => s.model?.show).map((s) => s.seq) };
    this.shader = holes(cz, !look.light);
    this.offs.push(w.scene.preRender.addEventListener(() => this.before()));
    this.plan();
  }

  private get far() { return this.look.light ? { reach: LIGHT_REACH_M, seen: LIGHT_SEEN_M, most: LIGHT_MOST } : { reach: REACH_M, seen: SEEN_M, most: MOST }; }

  /** Room for what each live vehicle flies until the next answer. */
  private get lead(): Lead[] { return this.grown ? this.ends : []; }

  /** The track, and the places a person put on the map, as they are now. What may stand too near is not drawn for one more picture. */
  follow(way: Way, ends: End[]) {
    if (way === this.way) return;
    this.grown ||= ends.some((e) => this.ends.some((q) => q.id === e.id && e.t > q.t));
    this.ends = ends;
    follow([...this.asked.values(), ...[...this.stood.values()].map((s) => s.told)], this.way, way, this.lead, this.far.reach);
    this.way = way;
    for (const s of this.stood.values()) if (s.model && s.told.open) s.model.show = false;
    this.plan();
  }

  private before() {
    const { cz, w } = this, at = this.eye();
    if (!(metres(at, this.was) < 60 && Math.abs(at.up - this.was.up) < 60 && Math.abs(at.ahead - this.was.ahead) < 200 && Math.cos(at.heading - this.was.heading) > 0.94)) this.plan();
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
    // (fewer where too many would stand; at another place, out of sight of that one, all of them again)
    if (this.thin < 1 && metres(at, this.thinAt) > seen) this.thin = 1;
    const want = tilesNear(this.way, at, reach, seen), keys = new Set(want.map((t) => `${t.x},${t.y}`));
    // (kept a little longer than it is asked for: a camera that goes to and fro does not load it again and again)
    const keep = new Set(tilesNear(this.way, { lat: at.lat, lon: at.lon, up: at.up }, reach, seen * 1.3).map((t) => `${t.x},${t.y}`));
    for (const [k, s] of this.stood) if (!keys.has(k) && !keep.has(k)) { this.take(s); this.stood.delete(k); }
    const hook = hooks()[this.id];
    if (hook) hook.at = want.length ? [want[0].lat, want[0].lon] : null;
    this.next(want);
  }

  /** What is wanted and not there, or is no longer as it should be: the nearest first, a few at a time (each answer plans again). */
  private next(want: Tile[]) {
    const { most, reach } = this.far, key = (t: Tile) => `${t.x},${t.y}`, wanted = new Set(want.map(key));
    if (this.tight || this.count() > 0.8 * most) for (const [k, s] of this.stood) if (!wanted.has(k)) { this.take(s); this.stood.delete(k); }      // (room for what is seen)
    this.tight = false;
    // (those with more than their share first: they make the room)
    const more = (t: Tile) => (this.stood.get(key(t))?.thin ?? 0) > this.thin;
    for (const tile of this.thin < 1 ? [...want.filter(more), ...want.filter((t) => !more(t))] : want) {
      const k = key(tile), old = this.stood.get(k);
      if (this.asked.size >= LANES) break;
      if (this.asked.has(k) || (old && !old.told.stale && old.thin === this.thin) || (!old && this.count() >= most)) continue;                  // (the farthest are left out)
      const { told, part } = tell(this.way, tile, this.lead, reach);
      this.asked.set(k, told);
      void this.one(k, told, { x: tile.x, y: tile.y, ...part, apart: this.way.apart, thin: this.thin, ...this.look }, ++this.seq);
    }
    this.say();
  }

  private async one(key: string, told: Told, body: SceneryBody, seq: number) {
    const got = await this.ask(JSON.stringify(body), told), thin = body.thin ?? 1;
    this.asked.delete(key);
    if (this.stop.signal.aborted || this.w.isDestroyed()) { got?.model.destroy(); return; }
    const old = this.stood.get(key), room = !got || this.count() - (old?.is?.things ?? 0) + got.is.things <= this.far.most;
    if (got && !room) {
      got.model.destroy();
      // more than may stand at once: fewer everywhere, not none past an edge (once those that have more than this share are asked for again).
      // What stood here stands until then
      const wait = thin > this.thin || [...this.stood.values()].some((s) => s.model && s.thin > this.thin);
      if (!wait && this.thin > THINNEST) { this.thin *= 0.75; this.thinAt = { lat: this.was.lat, lon: this.was.lon }; }
      if (wait || this.thin > THINNEST) { this.tight = true; this.plan(); return; }
    }
    if (old) this.take(old);
    answered(told, got?.is.spans ?? []);
    if (got && room) {
      this.w.scene.primitives.add(got.model, 0);
      got.model.show = !told.open;                      // (the track went on while this was made)
      got.model.readyEvent.addEventListener(() => this.say());
    }
    this.stood.set(key, { told, seq, model: room ? got?.model ?? null : null, is: room ? got?.is ?? null : null, bytes: room ? got?.bytes ?? 0 : 0, left: room ? 0 : got!.is.things, thin });
    this.w.scene.requestRender();
    this.plan();
  }
  private count() { let n = 0; for (const s of this.stood.values()) n += s.is?.things ?? 0; return n; }

  private async ask(body: string, told: Told): Promise<{ model: import("cesium").Model; is: Extras; bytes: number } | null> {
    const { cz } = this;
    try {
      const r = await fetch("/api/scenery", { method: "POST", headers: { "Content-Type": "application/json" }, body, signal: this.stop.signal });
      told.away = r.headers.get("X-Bridge-Away") === "1";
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

  private say() {
    const hook = hooks()[this.id], all = [...this.stood.values()], settled = !this.asked.size && all.every((s) => !s.model || s.model.ready);
    if (!hook) return;
    const kinds: Record<string, number> = {};
    for (const s of all) for (const [k, v] of Object.entries(s.is ?? {})) if (typeof v === "number" && k !== "lat" && k !== "lon" && k !== "things") kinds[k] = (kinds[k] ?? 0) + v;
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

/** Where each track ends, and when; for a live one: half way down to the ground from there (it may descend before the next answer). */
interface End extends Lead { id: string; t: number }
const endsOf = (objects: MapObject[], tracks: Record<string, Track3>): End[] => objects.flatMap((o) => {
  const tr = tracks[o.id];
  if (!tr || o.aim) return [];
  for (let i = tr.t.length - 1; i >= 0; i--) if (Number.isFinite(tr.lat[i]) && Number.isFinite(tr.lon[i])) { const h = heightAt(o, tr, i), g = tr.ground?.[i] ?? NaN; return [{ id: o.id, t: tr.t[i], lat: tr.lat[i], lon: tr.lon[i], alt: g + (h - g) / 2, h }]; }
  return [];
});

export function useScenery(view: GlobeView, { on, east, colors, placesKey }: { on: boolean; east: boolean; colors: Record<string, TrackColors>; placesKey: string }) {
  const { cz, widgetRef, scene3, live, plot, objects, tracks, objKey, objLook, lightMode } = view;
  const dark = useApp((s) => s.theme) === "dark", tw = useApp((s) => s.mapPrefs.trackWidth);
  const [any, setAny] = useState(false), made = useRef<Scenery | null>(null);
  const way = useMemo(() => (on ? wayOf(objects.flatMap((o) => { const tr = tracks[o.id]; return tr ? [{ tr, height: (i: number) => heightAt(o, tr, i) }] : []; }),
    live.places.flatMap((p) => [{ lat: p.lat, lon: p.lon }, ...(p.points ?? []).map(([lat, lon]) => ({ lat, lon }))])) : null),
  // eslint-disable-next-line react-hooks/exhaustive-deps
  [on, tracks, objKey, objLook, placesKey]);
  const wayNow = useRef(way);
  wayNow.current = way;
  const some = !!way?.lat.length;                       // (a file with no position has none of it)
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w || !on || !some || !wayNow.current) return;
    const s = made.current = new Scenery(view, w, cz, { light: lightMode, dark, east }, wayNow.current, endsOf(objects, tracks), setAny);
    return () => { made.current = null; s.close(); setAny(false); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, on, some, lightMode, dark, east, plot.id]);
  useEffect(() => { if (way) made.current?.follow(way, endsOf(objects, tracks)); }, [way]);      // eslint-disable-line react-hooks/exhaustive-deps

  /* what stands in front of a track lets it show through: the track drawn once more, faint, only where something is nearer */
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w || !any || scene3.current.behind) return;            // (the tracks show through the ground and these houses already: hidden.ts)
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
