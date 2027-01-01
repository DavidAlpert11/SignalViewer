/* MAP M6 (a trial): what really stands there - the buildings, masts, woods and bridges round the tracks (app/stands.py). The server makes
   one glTF of them; here it is only loaded, after the map has arrived: the flight never waits for it. Given back with the map. */
import { useEffect, useState } from "react";
import type { TrackColors } from "../../mapObjects";
import { isPhotoBase } from "../../mapBase";
import { useApp } from "../../store";
import { HALO, type C } from "../globe3dParts";
import type { GlobeView } from "./view";

const APART_M = 25, MOST = 8000;                        // a place of the track every 25 m (corners cut by more lost a fifth of the buildings near a small flight)
const CREDIT = "Buildings © OpenStreetMap contributors, Microsoft (ODbL), by Overture Maps";
export interface Stands { buildings: number; known: number; masts: number; bridges: number; trees: number; things: number; left: number }
interface Hook extends Partial<Stands> { ready: boolean; bytes?: number }
const hooks = () => ((window as unknown as { __svStands?: Record<string, Hook> }).__svStands ??= {});     // for tests

const VEHICLES = 4;                                     // (each costs the shader a little: the first ones)
/** A building that stands before a vehicle has a round hole there, soft at its edge: u_v = where the vehicle is in the picture (px), its distance
 *  (m) and the hole's radius (px). */
function holes(cz: C) {
  const names = Array.from({ length: VEHICLES }, (_, i) => `u_v${i}`);
  return new cz.CustomShader({
    uniforms: Object.fromEntries(names.map((n) => [n, { type: cz.UniformType.VEC4, value: new cz.Cartesian4(0, 0, -1, 1) }])),
    fragmentShaderText: `float svOpen(vec4 v, float d) { return d < v.z ? 1.0 - smoothstep(0.75, 1.15, distance(gl_FragCoord.xy, v.xy) / v.w) : 0.0; }
void fragmentMain(FragmentInput fsInput, inout czm_modelMaterial material) {
  float d = length(fsInput.attributes.positionEC), open = ${names.map((n) => `svOpen(${n}, d)`).reduce((a, b) => `max(${a}, ${b})`)};
  if (open > fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))))) discard;
}`,
  });
}

/** The places of the tracks, no closer together than APART_M (further on a track so long that they would be more than MOST), with one empty between two tracks and where one has a hole. */
export function placesOf(tracks: Record<string, { lat: ArrayLike<number>; lon: ArrayLike<number> }>): { lat: (number | null)[]; lon: (number | null)[] } {
  const lat: (number | null)[] = [], lon: (number | null)[] = [];
  const put = (a: number, o: number) => { lat.push(Math.round(a * 1e5) / 1e5); lon.push(Math.round(o * 1e5) / 1e5); };
  const gap = () => { if (lat.length && lat[lat.length - 1] !== null) { lat.push(null); lon.push(null); } };
  const step = (t: { lat: ArrayLike<number>; lon: ArrayLike<number> }, i: number) => Math.hypot(t.lat[i] - t.lat[i - 1], (t.lon[i] - t.lon[i - 1]) * Math.cos((t.lat[i] * Math.PI) / 180)) * 111_320 || 0;
  let long = 0;
  for (const t of Object.values(tracks)) for (let i = 1; i < t.lat.length; i++) long += step(t, i);
  const apart = Math.max(APART_M, long / MOST);
  for (const t of Object.values(tracks)) {
    gap();
    let la = NaN, lo = NaN, last = -1;                   // the place put last, and the last one seen
    const end = () => { if (last >= 0 && (t.lat[last] !== la || t.lon[last] !== lo)) put(t.lat[last], t.lon[last]); last = -1; la = NaN; };
    for (let i = 0; i < t.lat.length; i++) {
      const a = t.lat[i], o = t.lon[i];
      if (!Number.isFinite(a) || !Number.isFinite(o)) { end(); gap(); continue; }
      if (!(Math.hypot(a - la, (o - lo) * Math.cos((a * Math.PI) / 180)) * 111_320 < apart)) { put(a, o); la = a; lo = o; }
      last = i;
    }
    end();
  }
  return { lat, lon };
}

export function useStands({ cz, widgetRef, scene3, plot, objects, tracks, objLook, lightMode }: GlobeView, { base, arrived, colors }: { base: string; arrived: boolean; colors: Record<string, TrackColors> }): Stands | null {
  const dark = useApp((s) => s.theme) === "dark", tw = useApp((s) => s.mapPrefs.trackWidth);
  const [there, setThere] = useState<Stands | null>(null);
  // a photo has its own houses, and the landscape's are drawn by rule: real ones among them would be taken for more of the same
  const on = arrived && plot.ground !== "grid" && base !== "land" && !isPhotoBase(base);
  const ask = on ? JSON.stringify(placesOf(tracks)) : "";
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w || !ask || ask === '{"lat":[],"lon":[]}') return;
    const stop = new AbortController(), hook: Hook = hooks()[plot.id] = { ready: false };
    let model: import("cesium").Model | null = null, offHoles = () => {};
    void (async () => {
      try {
        const r = await fetch("/api/stands", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...JSON.parse(ask), light: lightMode, dark }), signal: stop.signal });
        if (!r.ok || r.status === 204) return;            // nothing is known there (or an older server): the map is as it was
        const glb = new Uint8Array(await r.arrayBuffer());
        const head = JSON.parse(new TextDecoder().decode(glb.subarray(20, 20 + new DataView(glb.buffer).getUint32(12, true)))) as { extras: Stands & { lat: number; lon: number } };
        if (stop.signal.aborted || w.isDestroyed()) return;
        const shader = holes(cz);
        const m = await cz.Model.fromGltfAsync({ customShader: shader, gltf: glb, modelMatrix: cz.Transforms.eastNorthUpToFixedFrame(cz.Cartesian3.fromDegrees(head.extras.lon, head.extras.lat, 0)),
          upAxis: cz.Axis.Z, forwardAxis: cz.Axis.X, allowPicking: false, shadows: cz.ShadowMode.DISABLED, credit: new cz.Credit(CREDIT), incrementallyLoadTextures: false } as unknown as Parameters<typeof cz.Model.fromGltfAsync>[0]);
        if (stop.signal.aborted || w.isDestroyed()) { m.destroy(); return; }
        model = w.scene.primitives.add(m, 0) as import("cesium").Model;
        const win = new cz.Cartesian2(), none = new cz.Cartesian4(0, 0, -1, 1), at = new cz.Cartesian3();
        offHoles = w.scene.preRender.addEventListener(() => {
          const px = w.scene.drawingBufferHeight / Math.max(1, w.canvas.clientHeight), seen = [...scene3.current.models.values()].filter((v) => v.show && v.ready);
          for (let i = 0; i < VEHICLES; i++) {
            const v = seen[i], p = v && cz.SceneTransforms.worldToDrawingBufferCoordinates(w.scene, cz.Matrix4.getTranslation(v.modelMatrix, at), win);
            if (!v || !p) { shader.setUniform(`u_v${i}`, none); continue; }
            const far = cz.Cartesian3.distance(w.camera.positionWC, at), r = v.boundingSphere.radius;
            const wide = Math.max(v.minimumPixelSize * px * 0.6, (r / Math.max(1, w.camera.getPixelSize(v.boundingSphere, w.scene.drawingBufferWidth, w.scene.drawingBufferHeight))) || 0);
            shader.setUniform(`u_v${i}`, new cz.Cartesian4(p.x, w.scene.drawingBufferHeight - p.y, far - Math.min(far * 0.05, 5), wide));
          }
        });
        m.readyEvent.addEventListener(() => {
          const st = (m as unknown as { statistics?: { geometryByteLength: number } }).statistics;
          Object.assign(hook, head.extras, { ready: true, bytes: (st?.geometryByteLength ?? 0) });
          setThere(head.extras);
          w.scene.requestRender();
        });
        w.scene.requestRender();
      } catch { /* closed meanwhile, or it cannot be drawn here: the map is as it was */ }
    })();
    return () => {
      stop.abort();
      offHoles();
      setThere(null);
      delete hooks()[plot.id];
      if (model && !w.isDestroyed()) { w.scene.primitives.remove(model); w.scene.requestRender(); }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, ask, lightMode, dark]);

  /* a building in front of a track lets it show through: the track drawn once more, faint, only where something is nearer */
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w || !there) return;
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
  }, [cz, there, tracks, objLook, colors, tw]);
  return there;
}
