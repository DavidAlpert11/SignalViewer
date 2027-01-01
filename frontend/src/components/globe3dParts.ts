/* CC22: the 3D view's parts that are not its React life cycle (from Globe3D.tsx): loading Cesium (once, offline),
   telling a software-drawn WebGL, giving a closed view's graphics memory back, an object's height and rates along its
   track, and the camera's constants. */
import type { MapObject } from "../store";
import { groundDistance, type ObjTrack } from "../mapObjects";
import { quantity } from "../i18n/held";

export type C = typeof import("cesium");
let cesiumP: Promise<C> | null = null;
let cesiumNow: C | null = null;                 // (loaded: the clean-up of a view needs it at once)
/** Cesium once loaded (null before): a view's clean-up needs it at once, not after a promise. */
export const cesiumLoaded = () => cesiumNow;
export const loadCesium = () => (cesiumP ??= (async () => {
  (window as unknown as { CESIUM_BASE_URL: string }).CESIUM_BASE_URL = "/cesium/";
  const m = await import("cesium");
  m.Ion.defaultAccessToken = "";
  // the browser has six connections to the app: with the ground's tiles on all of them, whatever else was asked waited behind them
  // (and a closed map leaves these few to finish, not dozens)
  const at = new URL(window.location.href);
  m.RequestScheduler.requestsByServer[`${at.hostname}:${at.port || (at.protocol === "https:" ? 443 : 80)}`] = 4;
  cesiumNow = m;
  return m;
})());

/** WebGL drawn by the processor (no graphics acceleration: virtual machines, remote desktop, blocked
 *  drivers). There every full-screen pass is expensive, so the 3D view uses lighter settings - one
 *  sample per pixel instead of 4 (3x the frame rate measured) and less terrain detail. */
export function softwareWebGL(): boolean {
  try {
    const gl = document.createElement("canvas").getContext("webgl");
    if (!gl) return false;
    const ext = gl.getExtension("WEBGL_debug_renderer_info");
    const name = String(ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER));
    gl.getExtension("WEBGL_lose_context")?.loseContext();
    return /swiftshader|llvmpipe|softpipe|basic render|software|gdi generic/i.test(name);
  } catch { return false; }
}

/** Destroy a 3D view and give its graphics memory back at once. CesiumWidget.destroy frees the view's GPU
 *  objects but not its WebGL context: Cesium keeps the terrain grid's index buffers in a static cache keyed by
 *  context (TerrainProvider's regular-grid indices, `indexBuffers[context.id]`), which held every closed view's
 *  context - its canvas, framebuffers, MSAA and shadow maps - until the browser dropped the oldest of 16. */
export function releaseWidget(Cz: C, w: import("cesium").CesiumWidget) {
  const canvas = w.canvas;
  const id = (w.scene as unknown as { context?: { id?: string } }).context?.id;
  w.destroy();
  if (id !== undefined) {
    const T = Cz.TerrainProvider as unknown as Record<"getRegularGridIndices" | "getRegularGridIndicesAndEdgeIndices" |
      "getRegularGridAndSkirtIndicesAndEdgeIndices", (w: number, h: number) => object>;
    // the grids in the cache: our terrain tiles', and the 9 x 9 Cesium fills a tile with until its own comes
    for (const n of [TERRAIN_SIZE, 9]) for (const got of [T.getRegularGridIndices(n, n), T.getRegularGridIndicesAndEdgeIndices(n, n), T.getRegularGridAndSkirtIndicesAndEdgeIndices(n, n)]) {
      const ix = "indices" in got ? got.indices : got;
      const bufs = (ix as unknown as { indexBuffers?: Record<string, unknown> }).indexBuffers;
      if (bufs) delete bufs[id];
    }
  }
  // the context itself: lost now, not when the garbage collector or the browser's limit gets to it
  const gl = (canvas.getContext("webgl2") ?? canvas.getContext("webgl")) as WebGLRenderingContext | null;
  gl?.getExtension("WEBGL_lose_context")?.loseContext();
  canvas.width = canvas.height = 0;
}

/** No ground on Earth is as low (the Dead Sea's shore is at -430 m): the drawn terrain says less only while the whole world's one
 *  tile stands in for its own - its flat faces, hundreds of kilometres long, cut 2.7 km under the sea level. */
export const LOWEST_GROUND = -500;
/** The height of the terrain as it is DRAWN there (m) - what stands on it stands on this; undefined while it is not there yet. */
export function terrainAt(cz: typeof import("cesium"), w: import("cesium").CesiumWidget, lat: number, lon: number): number | undefined {
  const g = w.scene.globe.getHeight(cz.Cartographic.fromDegrees(lon, lat));
  return g !== undefined && g > LOWEST_GROUND ? g : undefined;
}

/** A tile whose own heights have not come yet is looked for between the lowest and the highest of a coarser one, and out of the picture there it is never
 *  asked for. The coarse ones know no ground below the sea: over the Sea of Galilee or the Dead Sea a low camera saw no ground at all, and nothing
 *  more was loading (2026-12-26). So the coarse levels say the ground may be as low as it is anywhere; from level 13 (75 m apart) they know. */
export function lowGround(terrain: import("cesium").TerrainProvider): void {
  type Mesh = { minimumHeight: number }; type Data = { createMesh: (o: unknown) => Promise<Mesh> | undefined };
  const ask = terrain.requestTileGeometry.bind(terrain) as unknown as (x: number, y: number, level: number, r?: unknown) => Promise<Data> | undefined;
  terrain.requestTileGeometry = ((x: number, y: number, level: number, r?: unknown) => level > 12 ? ask(x, y, level, r) : ask(x, y, level, r)?.then((data) => {
    const make = data?.createMesh?.bind(data);
    if (make) data.createMesh = (o) => make(o)?.then((m) => { m.minimumHeight = Math.min(m.minimumHeight, LOWEST_GROUND); return m; });
    return data;
  })) as unknown as typeof terrain.requestTileGeometry;
}

export const TERRAIN_SIZE = 65;                        // heights per terrain tile side (CustomHeightmapTerrainProvider)
export const TRACK_POINTS = 3000;                      // drawn track: at most this many points per object
export type Track3 = ObjTrack & { alt: Float32Array | null; pitch: Float32Array | null; roll: Float32Array | null; ground: Float32Array | null; groundStep?: number | null };

/** Ground heights further apart than this (m) cannot show a hill under a track: what is read over them says so (basemap.COARSE_M). */
export const COARSE_M = 1000;
export const isCoarse = (step: number | null | undefined): step is number => (step ?? 0) > COARSE_M;
/** A spacing in words, as the server writes it: 139 m, 3.7 km, 11 km. */
export const stepWords = (m: number, lang = "en") => (m < 1000 ? quantity(String(Math.round(m)), "m", lang) : quantity(m < 9500 ? (m / 1000).toFixed(1) : String(Math.round(m / 1000)), "km", lang));

/** Height above sea level of an object at sample i (its altitude signal, by its reference; without
 *  one, on the ground / the sea: a little over it, but where something comes down - on it). */
export function heightAt(o: MapObject, tr: Track3, i: number): number {
  const g = tr.ground ? tr.ground[i] : 0;
  const ground = Number.isFinite(g) ? g : 0;
  if (!tr.alt) return ground + (o.aim === "impact" || o.kind === "ship" ? 0 : o.kind === "vehicle" ? 0.5 : 2);
  const a = tr.alt[i];
  if (!Number.isFinite(a)) return NaN;
  if (o.altRef === "agl") return ground + a;
  if (o.altRef === "home") {
    let i0 = 0;
    while (i0 < tr.alt.length && !Number.isFinite(tr.alt[i0])) i0++;
    const g0 = tr.ground && Number.isFinite(tr.ground[i0]) ? tr.ground[i0] : 0;
    return g0 + a;
  }
  return a;
}

/** The heights of a point aimed at that has none of its own, into `hs`: for each place it held, the vehicle's (`o`, `tr`) where it passed nearest. */
export function passHeights(o: MapObject, tr: Track3, aim: Pick<Track3, "t" | "lat" | "lon">, hs: Float64Array): void {
  let at = NaN, on = NaN, h = NaN;
  for (let i = 0; i < aim.t.length; i++) {
    if (aim.lat[i] !== at || aim.lon[i] !== on) {
      at = aim.lat[i]; on = aim.lon[i];
      const k = Math.cos((at * Math.PI) / 180);
      let best = Infinity, b = -1;
      for (let j = 0; j < tr.t.length; j++) {
        const d = (tr.lat[j] - at) ** 2 + ((tr.lon[j] - on) * k) ** 2;
        if (d < best && Number.isFinite(heightAt(o, tr, j))) { best = d; b = j; }
      }
      h = b < 0 ? NaN : heightAt(o, tr, b);
    }
    if (Number.isFinite(h)) hs[i] = h;
  }
}

/** Where a mark of the recording stands: at the height its object is drawn at (its heights may be above the ground where it began, not
 *  above the sea). null: as it is written. `base`: the ground where the first of them began - for a point that is not on the track. */
export function markHeight(alt: number | null, t: number | null, objects: MapObject[], tracks: Record<string, Track3>, aim: boolean): number | null {
  if (alt === null) return null;
  const o = objects.find((x) => tracks[x.id]?.alt && x.altRef === "home") ?? objects.find((x) => tracks[x.id]);
  const tr = o && tracks[o.id];
  if (!o || !tr) return alt;
  if (!aim && t !== null && tr.t.length) {
    let i = 0;
    for (let k = 1; k < tr.t.length; k++) if (Math.abs(tr.t[k] - t) < Math.abs(tr.t[i] - t)) i = k;
    const h = heightAt(o, tr, i);
    if (Number.isFinite(h)) return h;
  }
  if (o.altRef !== "home" || !tr.alt) return alt;
  let i0 = 0;
  while (i0 < tr.alt.length && !Number.isFinite(tr.alt[i0])) i0++;
  return alt + (tr.ground && Number.isFinite(tr.ground[i0]) ? tr.ground[i0] : 0);
}

/** An object's values at the time (for the data box and the relations). */
export interface ObjState { id: string; name: string; color: string; /** as recorded: every number is of this place */ pos: import("cesium").Cartesian3;
  /** where it is in the picture, on a smooth curve between the samples (smoothPath.ts): what is drawn of it, and the camera */ drawn: import("cesium").Cartesian3; lat: number; lon: number; /** above the sea */ alt: number;
  /** as it was recorded (null: no height was), and above what */ rec: number | null; ref: NonNullable<MapObject["altRef"]>;
  agl: number | null; /** how far apart the ground heights behind `agl` are, where that is coarse */ coarse: number | null; hdg: number | null; pitch: number | null; roll: number | null; gs: number | null; vs: number | null }
export interface Readout { primary: ObjState; /** the compared object, and the moment shown (null: the end) */ second: ObjState | null; at: number | null; rel: { name: string; color: string; horiz: number; dz: number; slant: number; brg: number;
  closure: number | null; aspect: number | null; side: "L" | "R" | null }[] }

/** Ground speed and climb rate (m/s) over about a second around t. */
export function ratesAt(o: MapObject, tr: Track3, t: number): { gs: number | null; vs: number | null } {
  const n = tr.t.length;
  const at = (x: number) => { let lo = 0, hi = n - 1; while (hi - lo > 1) { const k = (lo + hi) >> 1; if (tr.t[k] <= x) lo = k; else hi = k; } return lo; };
  let i0 = at(t - 0.5), i1 = Math.min(n - 1, at(t + 0.5) + 1);
  if (i1 <= i0) { i0 = Math.max(0, i0 - 1); i1 = Math.min(n - 1, i0 + 1); }
  const dt = tr.t[i1] - tr.t[i0];
  if (!(dt > 0)) return { gs: null, vs: null };
  const d = groundDistance(tr.lat[i0], tr.lon[i0], tr.lat[i1], tr.lon[i1]);
  const dh = tr.alt ? heightAt(o, tr, i1) - heightAt(o, tr, i0) : NaN;
  return { gs: Number.isFinite(d) ? d / dt : null, vs: Number.isFinite(dh) ? dh / dt : null };
}

export const SIT_M = 15;                               // On the object: nearer than this, the camera sits on it (its model hidden)
export const FLY_MS = 1200;                            // P9: every camera change flies (~1.2 s, eased)
export const reducedMotion = () => { try { return window.matchMedia("(prefers-reduced-motion: reduce)").matches; } catch { return false; } };


/** FI 2: how far the camera stands to see a sphere of `radius` m whole in a view of w x h px - the view's angle is 60°
 *  across its wider side (Cesium's rule), the narrower side's is smaller; 15 % room around it, at least 300 m. */
export function fitRange(radius: number, w: number, h: number, least = 800): number {
  const fov = (60 * Math.PI) / 180, aspect = w > 0 && h > 0 ? w / h : 1;
  const narrow = aspect >= 1 ? 2 * Math.atan(Math.tan(fov / 2) / aspect) : 2 * Math.atan(Math.tan(fov / 2) * aspect);
  return Math.max((1.15 * radius) / Math.sin(narrow / 2), least);   // a still object: the ground around it in view, not the camera on it
}

/** A model's least size on the screen, times the object's size setting: over the whole track - and with the camera on it, where
 *  its surfaces, rotors and wheels are to be seen moving. */
export const MODEL_PX = 4.2, MODEL_PX_NEAR = 6;

/** How long a line of [longitude, latitude, height] is from end to farthest, in metres. */
export function spanOf(points: [number, number, number][]): number {
  return Math.max(1, ...points.map((p) => Math.hypot(groundDistance(points[0][1], points[0][0], p[1], p[0]), p[2] - points[0][2])));
}

/** How much of the whole body takes the object's colour, by the size it is drawn at (`px`: across its sphere on the screen - the
 *  body itself is about half of that): all of it under 60 (a white airliner of 20 px is lost on a light map), none over 120 - a vehicle on a map is
 *  109 at least: it is seen as it is, its edge and accents in the colour (until 1.62 up to 260: a blot of one colour, owner 2026-12-26),
 *  between them it blends - no jump while zooming. The report has the same rule (svcore/scenesize.py whole_tint). */
export function wholeTint(px: number): number {
  const k = Math.min(1, Math.max(0, (120 - px) / (120 - 60)));
  return k * k * (3 - 2 * k);
}

/** The object's colour on the model's accent parts alone (tools/model_kit.py: the material "accent"): a shader sees no names, so it
 *  is known by the ratio of its colour, which no other material comes near; its contact shadow is kept. The rest looks as it is near, and takes the colour from far (`u_all`: wholeTint). */
export const ACCENT: readonly [number, number, number] = [0.95, 0.42, 0.06];
/** The light of the sky and of the ground: what faces up is lit by the sky also with the sun low or behind, what faces down a little. Without it
 *  a white wing is grey, a blue tail is not the blue of its track, and a dark drone is a black shape. */
const SKY = 0.8, EARTH = 0.3;
export function bodyTint(cz: C, css: string): import("cesium").CustomShader {
  const c = cz.Color.fromCssColorString(css), lin = (v: number) => v ** 2.2, [r, g, b] = ACCENT;
  return new cz.CustomShader({
    uniforms: { u_all: { type: cz.UniformType.FLOAT, value: 1 }, u_tint: { type: cz.UniformType.VEC3, value: new cz.Cartesian3(lin(c.red), lin(c.green), lin(c.blue)) } },
    fragmentShaderText: `void fragmentMain(FragmentInput fsInput, inout czm_modelMaterial material) { vec3 c = material.diffuse; float r = max(c.r, 0.0001);
      if (abs(c.g / r - ${(g / r).toFixed(4)}) < 0.05 && abs(c.b / r - ${(b / r).toFixed(4)}) < 0.05) material.diffuse = u_tint * r / ${r.toFixed(3)};
      else material.diffuse = mix(material.diffuse, u_tint * (0.45 + 0.55 * max(c.r, max(c.g, c.b))), u_all);
      vec3 up = normalize(czm_viewRotation * normalize(fsInput.attributes.positionWC)), n = normalize(material.normalEC), v = normalize(-fsInput.attributes.positionEC);
      float sky = 0.5 + 0.5 * dot(n, up), edge = pow(1.0 - max(0.0, dot(n, v)), 3.0);
      material.emissive += material.diffuse * mix(${EARTH.toFixed(2)}, ${SKY.toFixed(2)}, sky) + vec3(0.10) * edge * sky; }`,
  });
}

/** WA-14: turn a model's named parts about their hinges. A node keeps where it is (its first matrix) - only its turn changes. */
const ownMatrix = new WeakMap<object, import("cesium").Matrix4>();
export function turnParts(cz: C, model: import("cesium").Model, parts: { node: string; axis: "x" | "y" | "z"; deg: number }[]): void {
  const axes = { x: cz.Cartesian3.UNIT_X, y: cz.Cartesian3.UNIT_Y, z: cz.Cartesian3.UNIT_Z };
  const turn = new Map<string, import("cesium").Quaternion>();
  for (const p of parts) {
    const q = cz.Quaternion.fromAxisAngle(axes[p.axis], cz.Math.toRadians(p.deg % 360)), old = turn.get(p.node);
    turn.set(p.node, old ? cz.Quaternion.multiply(old, q, new cz.Quaternion()) : q);
  }
  for (const [name, q] of turn) {
    const node = model.getNode(name);
    if (!node) continue;
    let own = ownMatrix.get(node);
    if (!own) { own = cz.Matrix4.clone(node.matrix); ownMatrix.set(node, own); }
    node.matrix = cz.Matrix4.multiplyByMatrix3(own, cz.Matrix3.fromQuaternion(q), new cz.Matrix4());
  }
}

/** A track's line with a light edge round it - on asphalt, a dark sea or a pale roof it is read the same. `dash`: [drawn, of] pixels - a
 *  receiver's points, a navigation solution dashed: these lie on one thin light line, with no edge round each (a chain of rings hid the
 *  vehicle and read as data points). `over`: beside a solid track - no light line, the track under it is seen between the dashes. */
export const HALO = 1.5;
const TRACK = "SvTrack", HIDDEN = "SvTrackHidden", tracked = new WeakSet<object>();
export function trackMaterial(cz: C, color: import("cesium").Color, width: number, dash?: [number, number], over = false): import("cesium").Material {
  const uniforms = { color, halo: cz.Color.WHITE.withAlpha(0.85), core: width / 2, edge: dash ? 0 : HALO, thin: over ? 0 : 0.9,
    dash: new cz.Cartesian2(...(dash ?? [1, 0])) };
  // (one type by name: without one Cesium keeps a new type for every line there ever was. It keeps the first material of a type for ever,
  // and one that was drawn holds its map's whole context: the first is never drawn)
  if (!tracked.has(cz)) { tracked.add(cz); nameTrack(cz, uniforms); }
  return cz.Material.fromType(TRACK, uniforms);
}
/** The line of what the ground hides, faint: dashed where the track does not fit it (`under`), plain and thinner where a hill only stands before
 *  it. Drawn as if it were solid (Cesium draws what is see-through last: it was seen over the vehicle). */
export function hiddenMaterial(cz: C, color: import("cesium").Color, width: number, under: boolean): import("cesium").Material {
  const m = trackMaterial(cz, color, width, under ? [7, 13] : [1, 1], true);
  const of = cz.Material.fromType(HIDDEN, { ...m.uniforms, color, halo: cz.Color.WHITE.withAlpha(0.6) });
  of.translucent = false;
  return of;
}
function nameTrack(cz: C, uniforms: object) {
  for (const type of [TRACK, HIDDEN]) new cz.Material({ translucent: type === TRACK, fabric: { type, uniforms: { ...uniforms },
    source: `
in float v_polylineAngle;
in float v_width;
czm_material czm_getMaterial(czm_materialInput materialInput) {
  czm_material m = czm_getDefaultMaterial(materialInput);
  float from = abs(materialInput.st.t - 0.5) * v_width / czm_pixelRatio;      // pixels from the line's middle
  bool drawn = true;
  if (dash.y > 0.0) {
    float c = cos(v_polylineAngle), s = sin(v_polylineAngle);
    drawn = mod((c * gl_FragCoord.x - s * gl_FragCoord.y) / czm_pixelRatio, dash.y) <= dash.x;
  }
  bool body = drawn && from <= core;
  if (!body && from > (dash.y > 0.0 ? thin : core + edge)) discard;
  vec4 q = body ? color : vec4(mix(color.rgb, halo.rgb, dash.y > 0.0 ? 1.0 : clamp((from - core) * 2.0, 0.0, 1.0)), halo.a * color.a);
  m.diffuse = vec3(0.0);
  m.emission = czm_gammaCorrect(q.rgb);
  m.alpha = q.a;
  return m;
}` } });
}
