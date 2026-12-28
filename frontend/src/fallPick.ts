/* FI 5c (owner, 2026-12-10: "it offers only two objects to continue, not all the objects"): which of a map's objects
   *Where it would come down* is asked for, and why not for the others - said for each when there is none.
   The old rule also dropped every track classed "other" (a name with no truth / navigation / receiver word: the
   ballistics example's `met` and `vacuum`, a simulation run), so only two of its seven objects were offered. */
import { shownKind } from "./movingParts";
import type { MapObject } from "./store/model";

/** why an object cannot be continued: a marked point (target / waypoint / impact), no altitude signal, a prediction
 *  made by this command (or *to the ground*) itself, its file is not open (its signals are not there), or it goes on the ground (a car, a ship) */
type FallReason = "aim" | "noAlt" | "prediction" | "missing" | "ground";
interface FallChoice { o: MapObject; label: string; reason: FallReason | null }

export const isPrediction = (o: MapObject) => o.id.includes("-fall-") || o.id.includes("-shadow-");

/** The map's objects in its own order, each with its label (its file's name beside it when two share a name) and
 *  the reason it cannot be continued (null: it can). */
export function fallChoices(objs: MapObject[], runs: { id: string; name: string; signals: { id: string }[] }[]): FallChoice[] {
  const have = new Set(runs.flatMap((r) => r.signals.map((s) => s.id)));
  const fileOf = (id: string) => runs.find((r) => id.startsWith(`${r.id}/`))?.name ?? "";
  const count = new Map<string, number>();
  for (const o of objs) count.set(o.name, (count.get(o.name) ?? 0) + 1);
  return objs.map((o) => {
    const file = fileOf(o.lat);
    const label = (count.get(o.name) ?? 0) > 1 && file ? `${o.name} · ${file}` : o.name;
    const reason: FallReason | null = isPrediction(o) ? "prediction" : o.aim ? "aim" : !o.alt ? "noAlt"
      : ![o.lat, o.lon, o.alt].every((id) => have.has(id)) ? "missing" : null;
    return { o, label, reason };
  });
}

/** ... and for *Where it would come down*: a car and a ship are there already. */
export const comesDownChoices = (objs: MapObject[], runs: Parameters<typeof fallChoices>[1]): FallChoice[] =>
  fallChoices(objs, runs).map((c) => (!c.reason && ["vehicle", "ship"].includes(shownKind(c.o, runs)) ? { ...c, reason: "ground" as const } : c));
