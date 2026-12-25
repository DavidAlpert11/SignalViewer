/* 3D models at a place (OBJ / STL / glTF): the model fields with their defaults, the cache of the meshes the backend
   builds (/api/mesh) and a hook that re-renders the map when one arrives. Pure helpers first: they are what the tests check. */
import { useEffect, useState, useSyncExternalStore } from "react";
import { api, type MeshData } from "./api";
import { pickPath, useApp, type Place, type PlaceModel } from "./store";
import { translate } from "./i18n";
import { mapLook } from "./globeBridge";
import { recordingOf } from "./mapObjects";

const MODEL_EXTS = [".obj", ".stl", ".gltf", ".glb"];

/** The up axis when none is chosen: glTF is y up by its standard, OBJ / STL z up (svcore/mesh.default_up). */
const defaultUp = (file: string): "y" | "z" => (/\.(gltf|glb)$/i.test(file) ? "y" : "z");

/** The model with every default filled in. */
export const modelFields = (m: PlaceModel): Required<Omit<PlaceModel, "site" | "clearance">> => ({ file: m.file, heading: m.heading ?? 0, scale: m.scale ?? 1, up: m.up ?? defaultUp(m.file) });

/** The file's name without its folder (either separator) - the place's default name is this without the extension. */
export const modelFileName = (file: string): string => file.replace(/^.*[\\/]/, "");
export const modelDefaultName = (file: string): string => modelFileName(file).replace(/\.[^.]*$/, "");

/** The cache key: a mesh is built again when the file, how it is turned / scaled or where its origin is changes
 *  (the outline's lat / lon depend on the origin). */
export function modelKey(p: Pick<Place, "lat" | "lon" | "alt" | "model">): string | null {
  if (!p.model) return null;
  const m = modelFields(p.model);
  return JSON.stringify([m.file, m.heading, m.scale, m.up, p.lat, p.lon, p.alt ?? null]);
}

/** INS-L: metres east / north of an origin, and back - by the Earth's own radii there, as a recording's local metres are placed
 *  (svcore/site.py _radii). */
type LLA = readonly [number, number, number];
const perDegree = (o: LLA): [number, number] => {
  const e2 = 6.69437999014e-3, la = (o[0] * Math.PI) / 180, s2 = 1 - e2 * Math.sin(la) ** 2;
  return [((6378137 / Math.sqrt(s2) + o[2]) * Math.cos(la) * Math.PI) / 180, (((6378137 * (1 - e2)) / s2 ** 1.5 + o[2]) * Math.PI) / 180];
};
export const metresFrom = (o: LLA, lat: number, lon: number): [east: number, north: number] => { const [e, n] = perDegree(o); return [(lon - o[1]) * e, (lat - o[0]) * n]; };
export const atMetres = (o: LLA, east: number, north: number): { lat: number; lon: number } => { const [e, n] = perDegree(o); return { lat: o[0] + north / n, lon: o[1] + east / e }; };

/** Where the local metres of the recordings on this map start, when a site file beside one of them says. */
export function originOnMap(plotId?: string): { at: [number, number, number]; via: string } | null {
  const { ws, runs } = useApp.getState();
  for (const o of ws.tabs.flatMap((tb) => tb.plots).find((p) => p.id === plotId)?.objects ?? []) {
    const r = runs.find((x) => x.id === recordingOf(o.lat, runs));
    if (r?.siteOrigin) return r.siteOrigin;
  }
  return null;
}

/** Where a new place starts: at the origin of the map's recordings when they are in local metres, else in the middle of the view. */
export function placeStart(plotId: string): Partial<Pick<Place, "lat" | "lon" | "alt">> {
  const o = originOnMap(plotId);
  return o ? { lat: o.at[0], lon: o.at[1], alt: o.at[2] } : mapLook.get(plotId)?.() ?? {};
}

/** The app's file browser, then the place's dialog with the file in it. `chosen`: a file was picked; `was`: what is known of the place. */
export async function addModelPlace(plotId: string, chosen?: () => void, was?: Partial<Place>): Promise<void> {
  const file = await pickModelFile();
  if (!file) return;
  chosen?.();
  useApp.setState({ placeEdit: { plotId, place: { kind: "point", ...placeStart(plotId), ...was, name: modelDefaultName(file), model: { file } } } });
}

/** The file as the backend reads it, at scale 1 and turned by `heading`; or why it cannot be read. */
export function useModelFile(file: string, up: "y" | "z", heading = 0): MeshData | { error: string } | null {
  const [got, setGot] = useState<MeshData | { error: string } | null>(null);
  useEffect(() => {
    if (!file) return;
    let live = true;
    api.mesh({ file, heading, scale: 1, up }, 0, 0, 0).then((m) => { if (live) setGot(m); }, (e: unknown) => { if (live) setGot({ error: String((e as Error).message ?? e) }); });
    return () => { live = false; };
  }, [file, up, heading]);
  return got;
}
/** A mesh with a normal for each corner of each triangle: faces that meet at less than `crease` degrees share it (a round tank looks
 *  round), at more they keep their own (a building has walls and a roof). By shared points alone a box was lit as a pillow. The way a
 *  file winds its faces is not relied on. */
export function creased(vertices: ArrayLike<number>, indices: ArrayLike<number>, crease = 40): { positions: Float64Array; normals: Float32Array } {
  const n = indices.length, face = new Float64Array(n), at = new Map<string, number[]>(), key = (i: number) => `${vertices[3 * i]},${vertices[3 * i + 1]},${vertices[3 * i + 2]}`;
  const positions = new Float64Array(3 * n), normals = new Float32Array(3 * n), cos = Math.cos((crease * Math.PI) / 180);
  for (let t = 0; t + 2 < n; t += 3) {
    const [a, b, c] = [indices[t], indices[t + 1], indices[t + 2]].map((i) => [vertices[3 * i], vertices[3 * i + 1], vertices[3 * i + 2]]);
    const u = b.map((v, k) => v - a[k]), w = c.map((v, k) => v - a[k]);
    const m = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]];      // (as long as twice its area: a large face counts for more)
    face.set(m, t);
    for (let k = 0; k < 3; k++) { const q = key(indices[t + k]), l = at.get(q); if (l) l.push(t); else at.set(q, [t]); }
  }
  const len = (t: number) => Math.hypot(face[t], face[t + 1], face[t + 2]);
  for (let t = 0; t + 2 < n; t += 3) for (let k = 0; k < 3; k++) {
    const i = indices[t + k], mine = len(t) || 1, sum = [0, 0, 0];
    for (const o of at.get(key(i))!) {
      const d = (face[t] * face[o] + face[t + 1] * face[o + 1] + face[t + 2] * face[o + 2]) / (mine * (len(o) || 1));
      if (Math.abs(d) >= cos) for (let j = 0; j < 3; j++) sum[j] += Math.sign(d) * face[o + j];
    }
    const l = Math.hypot(...sum) || 1;
    for (let j = 0; j < 3; j++) { positions[3 * (t + k) + j] = vertices[3 * i + j]; normals[3 * (t + k) + j] = sum[j] / l || (j === 2 && l === 1 && !sum[0] && !sum[1] ? 1 : 0); }
  }
  return { positions, normals };
}
const MOST_CREASED = 200_000;                      // triangles: a larger file is lit by its shared points
/** ... or null for a file too large for it. */
export const cornerNormals = (m: MeshData, start: number, count: number) => (m.indices.length / 3 > MOST_CREASED ? null : creased(m.vertices, m.indices.slice(start, start + count)));

/** metres to the east, north and up at scale 1 */
export const sizeOf = (m: MeshData): number[] => m.bounds.max.map((v, k) => v - m.bounds.min[k]);
/** The app's file browser for a 3D file. */
export const pickModelFile = () => pickPath({ mode: "open", title: translate(useApp.getState().lang, "plModelPick"), exts: MODEL_EXTS });
/** How far to stand from a model to see it whole. */
export const modelRange = (m: MeshData): number => Math.max(5, 1.6 * Math.hypot(...m.bounds.max.map((v, k) => v - m.bounds.min[k])));

type MeshState = { status: "loading" } | { status: "ready"; mesh: MeshData } | { status: "error"; message: string };

const cache = new Map<string, MeshState>();
let version = 0;
const listeners = new Set<() => void>();
const bump = () => { version++; listeners.forEach((l) => l()); };

/** What is known of this place's mesh now (null: it has no model, or its fetch was not asked for yet). */
export function meshOf(p: Pick<Place, "lat" | "lon" | "alt" | "model">): MeshState | null {
  const k = modelKey(p);
  return k ? cache.get(k) ?? null : null;
}

/** Ask for the mesh once per key; a failure is kept (one toast, no retry on every render) until the key changes. */
export function requestMesh(p: Pick<Place, "name" | "lat" | "lon" | "alt" | "model">): MeshState | null {
  const k = modelKey(p);
  if (!k || !p.model) return null;
  const have = cache.get(k);
  if (have) return have;
  cache.set(k, { status: "loading" });
  void api.mesh(modelFields(p.model), p.lat, p.lon, p.alt).then(
    (mesh) => { cache.set(k, { status: "ready", mesh }); bump(); },
    (e: unknown) => {
      const message = String((e as Error).message ?? e);
      cache.set(k, { status: "error", message });
      useApp.getState().toast({ kind: "error", text: `${p.name}: ${message}` });
      bump();
    });
  return cache.get(k)!;
}

/** A number that changes whenever a mesh arrived or failed - part of the key of what a map draws. */
export function useMeshVersion(): number {
  return useSyncExternalStore((l) => { listeners.add(l); return () => { listeners.delete(l); }; }, () => version);
}
