/* A person's own 3D file (OBJ, STL, glTF) as the model of a vehicle that moves: read by the backend as a placed model is, handed
   back as a .glb with the conventions of the app's own (backend/svcore/vehicle_model.py). Here: which axis of the file is its
   front, and the file for the map - or why it cannot be drawn. */
import { api } from "./api";
import { modelFields } from "./placeModel";
import { recordingOf } from "./mapObjects";
import { translate } from "./i18n";
import { useApp, type MapObject, type PlaceModel } from "./store";

/** The axis of the file that is the vehicle's front -> the turn (degrees clockwise from above) that brings it to the north, for each
 *  axis up (svcore/mesh.place: z up - x east, y north; y up - x east, -z north). */
const TURN = { z: { "+X": 270, "-X": 90, "+Y": 0, "-Y": 180 }, y: { "+X": 270, "-X": 90, "+Z": 180, "-Z": 0 } } as const;
export type Front = "+X" | "-X" | "+Y" | "-Y" | "+Z" | "-Z";
export const frontsOf = (up: "y" | "z") => Object.keys(TURN[up]) as Front[];
export const turnOf = (up: "y" | "z", front: Front): number => (TURN[up] as Partial<Record<Front, number>>)[front] ?? TURN[up]["+X"];
export const frontOf = (up: "y" | "z", heading: number): Front | null => frontsOf(up).find((k) => turnOf(up, k) === ((heading % 360) + 360) % 360) ?? null;
/** What a file just picked is taken to be: z up and x forward, as an engineer's file; a glTF by its standard, y up and z forward. */
export function newVehicleModel(file: string): Required<Pick<PlaceModel, "file" | "heading" | "scale" | "up">> {
  const m = modelFields({ file });
  return { ...m, heading: turnOf(m.up, m.up === "y" ? "+Z" : "+X") };
}

const said = new Set<string>();
/** The object's own file as a .glb (an address in this page, let go by who asked) and the parts of it that can turn; null: it cannot be read - said once for each file. */
export async function ownGlb(o: Pick<MapObject, "name" | "lat" | "model">): Promise<{ url: string; parts: string[] } | null> {
  if (!o.model) return null;
  const st = useApp.getState(), m = modelFields(o.model), run = recordingOf(o.lat, st.runs);
  try {
    const [glb, info] = await Promise.all([api.vehicleGlb(m, run), api.vehicleModel(m, run)]);
    said.delete(m.file);
    return { url: URL.createObjectURL(new Blob([glb], { type: "model/gltf-binary" })), parts: info.parts };
  } catch (e) {
    if (!said.has(m.file)) {
      said.add(m.file);
      st.toast({ kind: "error", text: translate(st.lang, "objOwnGone", { name: o.name, why: String((e as Error).message ?? e) }) });
    }
    return null;
  }
}
