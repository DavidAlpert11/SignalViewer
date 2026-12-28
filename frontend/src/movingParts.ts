/* WA-14: the parts of a vehicle that move on the map - which objects have them, and how far each part is turned at a time.
   The angles are the server's (backend/svcore/moving.py), the same ones the report's scene turns by. */
import { recordingOf } from "./mapObjects";
import type { MovingParts } from "./api";
import type { MapObject, ObjectKind } from "./store/model";
import NAMES from "../../backend/svcore/object_names.json";


type Runs = Parameters<typeof recordingOf>[1];

/** The recording's own vehicle: an object with an attitude, or the only one of its recording (a car's GPS); else null. */
export function movingRun(o: MapObject, all: MapObject[], runs: Runs = []): string | null {
  const run = recordingOf(o.lat, runs);
  if (!run || o.aim) return null;
  const alone = all.filter((x) => !x.aim && recordingOf(x.lat, runs) === run).length === 1;
  return o.roll || o.pitch || o.yaw || o.qw || alone ? run : null;
}

/** The model an object is drawn with: the kind it was set to - and while it is the default "aircraft" (nobody's choice), what
 *  its recording's names suggest (`kindSet`: an aircraft chosen in the object's dialog stays one). Not written into the object: a kind there declares the platform its checks judge by. */
/** An object named a target (target, tgt, Target.ned, מטרה): it is what the vehicle flies at, not one of its kind (backend sites.py `is_target`). */
export const isTarget = (name: string | undefined): boolean => /(^|[^a-z])(target|tgt)([^a-z]|$)|מטרה/i.test((name ?? "").replace(/([a-z])([A-Z])/g, "$1 $2"));

/** What an object's own name says it is (car1, Boat.ned, הרכב): a car is not drawn as an aircraft (backend sites.py `named_kind`, one table). */
export function namedKind(name: string | undefined): "target" | "vehicle" | "ship" | null {
  if (isTarget(name)) return "target";
  const words = ((name ?? "").replace(/([a-z])([A-Z])/g, "$1 $2").toLowerCase().match(/[a-z]+|[א-ת]+/g) ?? []).flatMap((w) => [w, w.replace(/^ה/, "")]);
  return (["vehicle", "ship"] as const).find((k) => words.some((w) => NAMES.kind_words[k].includes(w))) ?? null;
}

export function shownKind(o: Pick<MapObject, "kind" | "kindSet" | "lat"> & { name?: string }, runs: { id: string; vehicle?: string; signals?: { id: string; sources?: string[] }[] }[]): ObjectKind {
  if (o.kind !== "aircraft" || o.kindSet) return o.kind;
  const said = namedKind(o.name);
  if (said) return said;
  return (runs.find((r) => r.id === recordingOf(o.lat, runs.map((x) => ({ id: x.id, signals: x.signals ?? [] }))))?.vehicle as ObjectKind | undefined) ?? "aircraft";
}

/** INS-L: a vehicle's half size on the map (m) when the site file beside its recording gives it; else undefined (reachOf). */
export const statedReach = (o: Pick<MapObject, "lat">, runs: (Runs[number] & { vehicleReach?: number })[]): number | undefined =>
  runs.find((r) => r.id === recordingOf(o.lat, runs))?.vehicleReach;

/** Each part's angle at `t`, between the samples; held at the ends. */
export function anglesAt(m: MovingParts, t: number): { node: string; axis: "x" | "y" | "z"; deg: number }[] {
  return m.parts.map((p) => {
    const n = p.deg.length, x = n < 2 || !(m.t1 > m.t0) ? 0 : Math.min(n - 1, Math.max(0, ((t - m.t0) / (m.t1 - m.t0)) * (n - 1))), k = Math.min(Math.floor(x), Math.max(0, n - 2));
    const a = p.deg[k] ?? 0, b = p.deg[k + 1] ?? a;
    return { node: p.node, axis: p.axis, deg: a + (b - a) * (x - k) };
  });
}
