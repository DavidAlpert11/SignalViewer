/* 3D models at a place (OBJ / STL / glTF): the model fields with their defaults, the cache of the meshes the backend
   builds (/api/mesh) and a hook that re-renders a map when one arrives. Shared by the 3D map (draws the
   triangles) and the 2D map (draws the footprint). Pure helpers first: they are what the tests check. */
import { useSyncExternalStore } from "react";
import { api, type MeshData } from "./api";
import { useApp, type Place, type PlaceModel } from "./store";

export const MODEL_EXTS = [".obj", ".stl", ".gltf", ".glb"];

/** The up axis when none is chosen: glTF is y up by its standard, OBJ / STL z up (svcore/mesh.default_up). */
export const defaultUp = (file: string): "y" | "z" => (/\.(gltf|glb)$/i.test(file) ? "y" : "z");

/** The model with every default filled in. */
export const modelFields = (m: PlaceModel): Required<PlaceModel> => ({ file: m.file, heading: m.heading ?? 0, scale: m.scale ?? 1, up: m.up ?? defaultUp(m.file) });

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

export type MeshState = { status: "loading" } | { status: "ready"; mesh: MeshData } | { status: "error"; message: string };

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

/** Forget the cache (tests; a file changed on disk). */
export function clearMeshes() { cache.clear(); bump(); }

/** A number that changes whenever a mesh arrived or failed - part of the key of what a map draws. */
export function useMeshVersion(): number {
  return useSyncExternalStore((l) => { listeners.add(l); return () => { listeners.delete(l); }; }, () => version);
}
